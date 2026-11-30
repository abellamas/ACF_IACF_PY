"""Análisis completo de una grabación binaural: todos los factores de la ACF y de la IACF, con su variabilidad.

Es la capa que usa la aplicación (`acfiacf.app`). No depende de Qt. Reúne las funciones ya validadas contra el MATLAB de
Sato (frame_nacf, tau1_phi1, wphi0, tau_e, frame_iacf, iacf_factors) y agrega lo que hace falta para una medición:

    WAV -> calibración -> EQ opcional de los DPA -> ponderación A o Z -> resta de la media -> tramo a analizar ->
    cuadros móviles -> series de cada factor -> resumen (rango, P90 - P10, ...) -> CSV

Notación de Soeta (2015, ec. 3.2 y 3.3): `s` es el centro de la ventana y 2T su duración. Cada serie trae `start_s`, el
comienzo de la ventana, que es lo que muestra el software de Sato, y `s_s`, el centro.
"""
import csv
from dataclasses import replace, asdict, dataclass, field
from pathlib import Path

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.signal import butter, hilbert, sosfiltfilt
import soundfile as sf

from .acf_factors import FINE_DELTAS, SATO_DELTAS, first_below, tau1_phi1, tau_e, tau_e_kato, wphi0
from .correlogram import frame_nacf
from .eq import apply_eq
from .filters import apply_weighting
from .iacf import frame_iacf, iacf_factors
from .point import P_REF, adaptive_window, sensitivity_from_calibrator, summarize

EARS = ("L", "R")
MONO = "M"  # clave del único canal de una grabación mono
STATS = ("n", "mean", "median", "std", "min", "max", "range", "p10", "p90", "p90_p10", "masd")

# Parámetros del resumen: clave, símbolo para mostrar, unidad y descripción.
ACF_PARAMS = (
    ("level_db", "L", "dB", "Nivel de la ventana"),
    ("tau1_ms", "τ1", "ms", "Retardo del primer pico mayor"),
    ("phi1", "φ1", "", "Amplitud del primer pico mayor"),
    ("wphi0_ms", "Wφ(0)", "ms", "Ancho del pico en el origen"),
    ("taue_ms", "τe", "ms", "Duración efectiva con el método elegido, todas las ventanas"),
    ("taue_sato_ms", "τe Sato", "ms", "Método iterativo de Sato y Wu (2011), todas las ventanas"),
    ("taue_reg_ms", "τe Sato (R ≥ Rmín)", "ms", "Método de Sato y Wu, sólo regresiones con R ≥ Rmín"),
    ("taue_cross_ms", "τe directo", "ms", "Primer retardo con φ < 0,1 (definición directa)"),
    ("taue_kato_ms", "τe Kato", "ms", "Método de Kato (Kato et al. 2006; Sato y Wu 2011), picos entre φ1 y φ1 − 5 dB hasta 100 ms; sin referencia de MATLAB"),
    ("taue_kato_full_ms", "τe Kato + directo", "ms", "Kato y, en las ventanas sin recta de Kato, la definición directa (combinación propia, sin fuente)"),
    ("taue_sato_R", "R de Sato", "", "Alineación de los picos en la recta de Sato y Wu (2011), sólo ventanas con regresión; R ≥ 0,85 es una recta buena"),
    ("taue_kato_R", "R de Kato", "", "Alineación de los picos en la recta de Kato, sólo ventanas con valor; con dos puntos vale 1 siempre"),
    ("taue_reg_R", "R de Sato (R ≥ Rmín)", "", "R de Sato y Wu, sólo regresiones con R ≥ Rmín"),
    ("taue_delta_ms", "Δτ de Sato", "ms", "Ancho del intervalo Δτ de la recta elegida por Sato y Wu, sólo ventanas con regresión"),
    ("taue_reg_delta_ms", "Δτ de Sato (R ≥ Rmín)", "ms", "Δτ de Sato y Wu, sólo regresiones con R ≥ Rmín"),
)
IACF_PARAMS = (
    ("ll_db", "LL", "dB", "Nivel binaural de la ventana"),
    ("iacc", "IACC", "", "Máximo de la IACF dentro de ±1 ms"),
    ("tau_iacc_ms", "τIACC", "ms", "Retardo del máximo de la IACF"),
    ("wiacc_ms", "WIACC", "ms", "Ancho del pico a 0,9·IACC"),
)


class Cancelled(Exception):
    """El usuario canceló el análisis."""


@dataclass
class AnalysisConfig:
    """Parámetros de cálculo. Los valores por defecto son los de Ando (1998) y Hermida (2019): 2 s y 100 ms."""

    int_s: float = 2.0  # 2T de la ACF [s]
    step_s: float = 0.1  # paso de la ACF [s]
    tmax_s: float = 0.2  # retardo máximo de la ACF [s]; tau_e necesita 0,2 s
    iacf_int_s: float | None = None  # 2T de la IACF [s]; None = el de la ACF
    iacf_step_s: float | None = None  # paso de la IACF [s]; None = el de la ACF
    weightings: tuple = ("A",)  # "A", "C" y/o "Z"
    start_s: float = 0.0  # comienzo del tramo a analizar [s]
    duration_s: float | None = None  # duración del tramo [s]; None = hasta el final
    mintau1_s: float = 0.0
    maxtau1_s: float = 0.02
    wphi_level: float = 0.5
    max_iad_s: float = 1e-3  # retardo interaural máximo
    width_method: str = "interp"  # "matlab" (iacffactor.m, sin interpolar) o "interp"
    demean: str = "frame"  # "global": una vez a toda la señal; "frame": en cada cuadro, como Sato
    eq_dpa: bool = False  # aplicar el FIR de los DPA 4060
    r_min: float = 0.85  # R mínimo para contar una regresión de tau_e como buena (Sato y Wu 2011)
    taue_method: str = "sato"  # "sato": iterativo de Sato y Wu (2011); "kato": Kato et al. (2006) con respaldo directo
    taue_paper_filter: bool = True  # Delta >= 20 ms: tras los tres primeros picos, sólo los que superan phi(tau1) - 5 dB (Sato y Wu 2011, p. 435); calculatetaue.m no lo hace
    taue_fine_deltas: bool = True  # siempre True en la app: Delta del paso 1 = 0,5; 1; 2 … 10 ms (variante propia, no está en Sato); False sólo para comparar con calculatetaue.m
    taue_first_window: bool = False  # True: la regresión de Sato incluye la primera ventana Delta (el origen); False: la omite, como Sato
    store_tau_ms: float = 200.0  # retardos que se guardan de cada NACF para los gráficos; 200 ms para ver todos los puntos de la regresión de tau_e
    store_frames: int = 600  # cuadros que se guardan como máximo para los gráficos


@dataclass
class Calibration:
    """Sensibilidad de cada canal en Pa por unidad del WAV. None = sin calibrar (niveles en dBFS)."""

    sens_l: float
    sens_r: float
    level_db: float = 94.0
    source_l: str = ""
    source_r: str = ""

    def sens(self, ear):
        return self.sens_l if ear == "L" else self.sens_r

    @classmethod
    def from_files(cls, path_l, path_r=None, level_db=94.0, f=1000.0):
        """Calibración con el tono del calibrador: canal 0 de path_l para L y canal 1 de path_r para R.

        Si la grabación tiene el tono en un solo archivo con los dos canales, se pasa sólo path_l. Un archivo mono usa su
        único canal, así que con un tono mono la sensibilidad de L y R es la misma.
        """
        path_r = path_r or path_l
        xl, fs_l = sf.read(path_l, always_2d=True, dtype="float64")
        xr, fs_r = sf.read(path_r, always_2d=True, dtype="float64")
        return cls(sensitivity_from_calibrator(xl[:, 0], fs_l, level_db, f),
                   sensitivity_from_calibrator(xr[:, min(1, xr.shape[1] - 1)], fs_r, level_db, f), level_db, str(path_l), str(path_r))


@dataclass
class WeightedResult:
    """Resultados de una ponderación."""

    weighting: str
    acf: dict  # {"L": {serie: array}, "R": {...}}; en mono, {"M": {...}}
    iacf: dict | None  # {serie: array}; None en mono, donde la IACF no existe
    summary: dict  # {"L": {param: stats}, "R": {...}, "LR": promedio de L y R, "MAX": mayor de L y R, "IACF": {...}}; en mono, {"M": {...}}
    counts: dict  # {"L": {"frames", "regression", "good", "direct"}, "R": {...}, "MAX": ventanas del oído con mayor τe}; en mono, {"M": {...}}
    taue_min: dict  # {"all_ms", "good_ms", "2T_all_s", "2T_good_s"}
    leq_db: dict  # {"L", "R", "LR", "MAX"}: nivel equivalente del tramo; en mono, {"M"}
    long_term: dict  # factores con una sola ventana sobre todo el tramo
    nacf: dict  # {"L": matriz float32 (cuadros guardados, retardos), "R": ...}
    nacf_frames: np.ndarray  # índices de los cuadros guardados
    tau_ms: np.ndarray  # eje de retardos de nacf
    iacf_matrix: np.ndarray | None  # matriz float32 (cuadros guardados, retardos); None en mono
    iacf_frames: np.ndarray | None
    iacf_tau_ms: np.ndarray | None


@dataclass
class Result:
    """Resultados de una grabación."""

    path: str
    name: str
    place: str
    fs: int
    duration_s: float  # duración del archivo
    segment_s: tuple  # (inicio, fin) del tramo analizado
    subtype: str
    recorded_at: str  # fecha y hora del chunk bext, si hay
    config: AnalysisConfig
    calibrated: bool
    level_unit: str  # "dB" o "dBFS"
    envelope_t: np.ndarray  # eje de tiempo de la envolvente [s]
    envelope: dict  # {"L": (−envolvente, envolvente) de Hilbert suavizada a 20 Hz, "R": (...)} en Pa o en unidades del WAV; en mono, {"M": (...)}
    by_weighting: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    ears: tuple = EARS  # canales analizados: ("L", "R") o, en mono, ("M",)

    @property
    def mono(self):
        return self.ears == (MONO,)


def recording_time(path):
    """Fecha y hora de inicio de la grabación según el chunk bext del WAV, o cadena vacía si no lo tiene."""
    try:
        with open(path, "rb") as h:
            head = h.read(1 << 16)
        i = head.find(b"bext")
        if i < 0:
            return ""
        d = head[i + 8 :]
        return (d[320:330] + b" " + d[330:338]).decode("latin1").strip()
    except OSError:
        return ""


def _frame_starts(n_samples, length, hop):
    if n_samples < length:
        return np.empty(0, dtype=int)
    return np.arange(0, n_samples - length + 1, hop, dtype=int)


def _stored(n, maximum):
    return np.unique(np.linspace(0, n - 1, maximum).round().astype(int)) if n > maximum else np.arange(n)


def _level(energy_sum, n, unit_ref):
    """Nivel [dB] del valor cuadrático medio. unit_ref = P_REF con calibración, 1 sin calibrar (dBFS)."""
    mean_sq = energy_sum / n
    return 10 * np.log10(mean_sq / unit_ref**2) if mean_sq > 0 else np.nan


def _phi_from_blocks(r, cy, cq, s, n, k, remove):
    """NACF de un cuadro a partir de la suma de bloques r (sin normalizar) y de las sumas acumuladas de y e y².

    Con remove se resta la media del cuadro (n + k muestras), como frame_nacf: r' = r - mu (Sa + Sb) + n mu², con
    Sa la suma de la ventana y Sb[j] la de la ventana desplazada j; y lo mismo para la energía.
    """
    e = cq[s + n : s + n + k] - cq[s : s + k]
    if remove:
        mu = (cy[s + n + k] - cy[s]) / (n + k)
        sa = cy[s + n] - cy[s]
        sb = cy[s + n : s + n + k] - cy[s : s + k]
        r = r - mu * (sa + sb) + n * mu * mu
        e = e - 2 * mu * sb + n * mu * mu
    r0 = r[0]
    if not np.isfinite(r0) or r0 <= 1e-30:
        return np.full(k, np.nan), 0.0
    return r / np.sqrt(r0 * e), r0


def block_corr(y, hop, k, cancel=None):
    """Correlación de cada bloque de `hop` muestras: b[i, j] = sum_{m en el bloque i} y[m] y[m+j], j < k.

    La ACF sin normalizar de una ventana de n = B·hop muestras es la suma de B bloques consecutivos, así que con estos
    bloques (una FFT chica por bloque) se arma la ACF de cualquier 2T múltiplo de hop sin repetir la FFT de la ventana entera.
    """
    nb = (y.size - k) // hop
    nfft = next_fast_len(hop + k)
    out = np.empty((max(nb, 0), k))
    for b0 in range(0, nb, 64):
        if cancel and cancel():
            raise Cancelled
        b1 = min(nb, b0 + 64)
        seg = y[np.arange(b0, b1)[:, None] * hop + np.arange(hop + k)[None, :]]
        out[b0:b1] = irfft(np.conj(rfft(seg[:, :hop], nfft, axis=1)) * rfft(seg, nfft, axis=1), nfft, axis=1)[:, :k]
    return out


def _acf_series(y, fs, cfg, ref, progress, cancel, blocks=None, fast=True):
    """Series de la ACF de un canal (y ya filtrado). Devuelve (series, matriz guardada, índices, eje de retardos [ms]).

    Con fast (por defecto) y 2T múltiplo del paso, la ACF de cada cuadro sale de sumar bloques de un paso (`block_corr`),
    con el mismo resultado que frame_nacf. `blocks` permite reutilizar los bloques entre varios 2T.
    """
    n = int(round(cfg.int_s * fs))
    k = int(round(cfg.tmax_s * fs))
    hop = int(round(cfg.step_s * fs))
    starts = _frame_starts(y.size, n + k, hop)
    if starts.size == 0:
        raise ValueError(f"el tramo dura {y.size / fs:.2f} s y hace falta al menos {cfg.int_s + cfg.tmax_s:.2f} s (2T + τmax)")
    fast = fast and hop > 0 and n % hop == 0
    if fast:
        B = n // hop
        if blocks is None or blocks.shape[0] < starts.size + B - 1 or blocks.shape[1] < k:
            blocks = block_corr(y, hop, k, cancel)
        cum = np.concatenate((np.zeros((1, k)), np.cumsum(blocks[: starts.size + B - 1, :k], axis=0)))
        cy = np.concatenate(([0.0], np.cumsum(y)))
        cq = np.concatenate(([0.0], np.cumsum(y**2)))
    keys = ("level_db", "phi0_db", "tau1_ms", "phi1", "wphi0_ms", "taue_ms", "taue_R", "delta_ms", "taue_slope", "taue_intercept",
            "taue_cross_ms", "taue_kato_ms", "taue_kato_R")
    out = {key: np.full(starts.size, np.nan) for key in keys}
    keep = _stored(starts.size, cfg.store_frames)
    keep_set = {int(v): i for i, v in enumerate(keep)}
    n_tau = min(k, int(round(cfg.store_tau_ms * 1e-3 * fs)))
    stored = np.empty((keep.size, n_tau), dtype=np.float32)
    remove = cfg.demean == "frame"
    for i, s in enumerate(starts):
        if cancel and cancel():
            raise Cancelled
        if fast:
            phi, r0 = _phi_from_blocks(cum[i + B] - cum[i], cy, cq, s, n, k, remove)
        else:
            phi, r0 = frame_nacf(y[s : s + n + k], fs, cfg.int_s, cfg.tmax_s, remove_mean=remove)
        out["phi0_db"][i] = 10 * np.log10(r0) if r0 > 0 else np.nan
        out["level_db"][i] = _level(r0, n, ref)
        t1, p1 = tau1_phi1(phi, fs, cfg.mintau1_s, cfg.maxtau1_s)
        out["tau1_ms"][i], out["phi1"][i] = t1 * 1000, p1
        out["wphi0_ms"][i] = wphi0(phi, fs, cfg.wphi_level) * 1000
        te = tau_e(phi, fs, skip_first=not cfg.taue_first_window, paper_filter=cfg.taue_paper_filter,
                   deltas_ms=FINE_DELTAS if cfg.taue_fine_deltas else SATO_DELTAS,
                   reach_db=-5.0 if cfg.taue_fine_deltas else None)
        out["taue_ms"][i], out["taue_R"][i], out["delta_ms"][i] = te.taue * 1000, te.r, te.delta * 1000
        out["taue_slope"][i], out["taue_intercept"][i] = te.slope, te.intercept
        out["taue_cross_ms"][i] = first_below(phi, fs) * 1000
        tk, _, rk = tau_e_kato(phi, fs, return_r=True)
        out["taue_kato_ms"][i], out["taue_kato_R"][i] = tk * 1000, rk if np.isfinite(tk) else np.nan
        if i in keep_set:
            stored[keep_set[i]] = phi[:n_tau]
        if progress and (i % 16 == 0 or i == starts.size - 1):
            progress((i + 1) / starts.size)
    out["taue_sato_ms"] = out["taue_ms"].copy()
    out["taue_sato_R"] = np.where(out["taue_R"] > 0, out["taue_R"], np.nan)  # R = 0 marca los cuadros sin regresión
    out["taue_reg_ms"] = np.where(out["taue_R"] >= cfg.r_min, out["taue_sato_ms"], np.nan)
    out["taue_reg_R"] = np.where(out["taue_R"] >= cfg.r_min, out["taue_R"], np.nan)
    out["taue_delta_ms"] = np.where(out["taue_R"] > 0, out["delta_ms"], np.nan)  # Δτ de la recta de Sato; sin valor en los directos
    out["taue_reg_delta_ms"] = np.where(out["taue_R"] >= cfg.r_min, out["delta_ms"], np.nan)
    out["taue_kato_full_ms"] = np.where(np.isfinite(out["taue_kato_ms"]), out["taue_kato_ms"], out["taue_cross_ms"])
    if cfg.taue_method == "kato":
        out["taue_ms"] = out["taue_kato_full_ms"].copy()
    elif cfg.taue_method != "sato":
        raise ValueError(f"método de τe desconocido: {cfg.taue_method}")
    out["start_s"] = starts / fs
    out["s_s"] = starts / fs + cfg.int_s / 2
    return out, stored, keep, np.arange(n_tau) / fs * 1000


def _iacf_series(yl, yr, fs, cfg, ref_l, ref_r, progress, cancel):
    """Series de la IACF. La energía de cada oído se refiere a su canal (yl e yr ya están en Pa si hay calibración)."""
    int_s = cfg.iacf_int_s or cfg.int_s
    step = cfg.iacf_step_s or cfg.step_s
    n = int(round(int_s * fs))
    m = int(round(0.01 * fs))
    hop = int(round(step * fs))
    length = n + m + 1
    starts = _frame_starts(yl.size, length, hop)
    if starts.size == 0:
        raise ValueError(f"el tramo dura {yl.size / fs:.2f} s y hace falta al menos {int_s + 0.01:.2f} s para la IACF")
    out = {key: np.full(starts.size, np.nan) for key in ("iacc", "tau_iacc_ms", "wiacc_ms", "ll_db", "iacf_min")}
    keep = _stored(starts.size, cfg.store_frames)
    keep_set = {int(v): i for i, v in enumerate(keep)}
    stored = np.full((keep.size, 2 * m + 1), np.nan, dtype=np.float32)  # un cuadro en silencio queda sin valores
    remove = cfg.demean == "frame"
    tau = None
    for i, s in enumerate(starts):
        if cancel and cancel():
            raise Cancelled
        wl, wr = yl[s : s + length], yr[s : s + length]
        tau, phi = frame_iacf(wl, wr, fs, int_s, remove_mean=remove)
        if np.all(np.isnan(phi)):
            continue
        iacc, t, w = iacf_factors(tau, phi, cfg.max_iad_s, width_method=cfg.width_method)
        out["iacc"][i], out["tau_iacc_ms"][i], out["wiacc_ms"][i] = iacc, t * 1000, w * 1000
        # Mínimo dentro de +-1 ms: la ec. 3.9 de Soeta pide |phi|max y Sato usa el máximo con signo; así se ve si difieren.
        inside = np.abs(tau) <= cfg.max_iad_s + 0.5 / fs
        out["iacf_min"][i] = float(np.min(phi[inside]))
        el = wl[:n] - wl[:n].mean() if remove else wl[:n]
        er = wr[:n] - wr[:n].mean() if remove else wr[:n]
        # Nivel binaural (Soeta, ec. 3.4): media geométrica de las energías de los dos oídos
        out["ll_db"][i] = 0.5 * (_level(np.dot(el, el), n, ref_l) + _level(np.dot(er, er), n, ref_r))
        if i in keep_set:
            stored[keep_set[i]] = phi
        if progress and (i % 16 == 0 or i == starts.size - 1):
            progress((i + 1) / starts.size)
    out["start_s"] = starts / fs
    out["s_s"] = starts / fs + int_s / 2
    return out, stored, keep, tau * 1000


def _long_term(y, fs, cfg, remove):
    """Factores de la ACF con una sola ventana que abarca todo el tramo."""
    k = int(round(cfg.tmax_s * fs))
    int_s = (y.size - k) / fs
    if int_s <= 0:
        return dict(tau1_ms=np.nan, phi1=np.nan, wphi0_ms=np.nan, taue_ms=np.nan, taue_R=np.nan)
    phi, _ = frame_nacf(y, fs, int_s, cfg.tmax_s, remove_mean=remove)
    t1, p1 = tau1_phi1(phi, fs, cfg.mintau1_s, cfg.maxtau1_s)
    te = tau_e(phi, fs, skip_first=not cfg.taue_first_window, paper_filter=cfg.taue_paper_filter,
                   deltas_ms=FINE_DELTAS if cfg.taue_fine_deltas else SATO_DELTAS,
                   reach_db=-5.0 if cfg.taue_fine_deltas else None)
    return dict(tau1_ms=t1 * 1000, phi1=p1, wphi0_ms=wphi0(phi, fs, cfg.wphi_level) * 1000, taue_ms=te.taue * 1000, taue_R=te.r)


def analyze_recording(path, cfg=None, calibration=None, place="", progress=None, cancel=None):
    """Analiza un WAV: en estéreo, canal 0 = oído izquierdo y canal 1 = derecho, con ACF e IACF; en mono, sólo ACF.

    progress(fracción 0..1, texto) se llama durante el cálculo; cancel() devuelve True para interrumpir (levanta Cancelled).
    """
    cfg = cfg or AnalysisConfig()
    path = str(path)
    info = sf.info(path)
    data, fs = sf.read(path, always_2d=True, dtype="float64")
    if data.shape[1] > 2:
        raise ValueError(f"{Path(path).name} tiene {data.shape[1]} canales: se aceptan grabaciones mono o estéreo")
    mono = data.shape[1] == 1
    ears = (MONO,) if mono else EARS
    warnings = []
    peak = np.max(np.abs(data), axis=0)
    if np.any(peak >= 0.999):
        warnings.append("La señal llega al fondo de escala en algún canal: puede estar saturada.")
    if calibration:
        if mono and calibration.sens_l != calibration.sens_r:
            warnings.append("Grabación mono con calibración de dos canales: se usó la sensibilidad del canal izquierdo.")
        data = data * (calibration.sens_l if mono else np.array([calibration.sens_l, calibration.sens_r]))
    if cfg.eq_dpa:
        data = apply_eq(data, fs)

    i0 = int(round(cfg.start_s * fs))
    i1 = data.shape[0] if cfg.duration_s is None else min(data.shape[0], i0 + int(round(cfg.duration_s * fs)))
    if i0 >= i1:
        raise ValueError("el tramo a analizar está fuera del archivo")
    if cfg.duration_s is not None and (i1 - i0) < int(round(cfg.duration_s * fs)):
        warnings.append(f"El archivo termina antes: se analizan {(i1 - i0) / fs:.1f} s en lugar de {cfg.duration_s:g} s.")

    bins = min(1500, i1 - i0)  # ponytail: 1500 intervalos alcanzan para ver la envolvente; más resolución no aporta
    edges = np.linspace(i0, i1, bins + 1).astype(int)
    counts = np.diff(edges)
    env = {}
    for j, ear in enumerate(ears):
        mag = np.abs(hilbert(data[i0:i1, j]))  # envolvente de Hilbert: módulo de la señal analítica
        mag = sosfiltfilt(butter(2, 20, fs=fs, output="sos"), mag)  # suavizada a 20 Hz: línea continua, como en un editor de audio
        hi = np.maximum(np.add.reduceat(mag, edges[:-1] - i0) / counts, 0)
        env[ear] = ((-hi).astype(np.float32), hi.astype(np.float32))  # espejada arriba y abajo

    result = Result(path=path, name=Path(path).stem, place=place, fs=int(fs), duration_s=data.shape[0] / fs,
                    segment_s=(i0 / fs, i1 / fs), subtype=info.subtype, recorded_at=recording_time(path), config=cfg,
                    calibrated=calibration is not None, level_unit="dB" if calibration else "dBFS",
                    envelope_t=edges[:-1] / fs, envelope=env, warnings=warnings, ears=ears)

    ref = P_REF if calibration else 1.0
    steps = len(cfg.weightings)
    for w_i, weighting in enumerate(cfg.weightings):
        def report(stage, base, span, label):
            def f(frac):
                if progress:
                    progress((w_i + base + span * frac) / steps, f"Ponderación {weighting} · {label}")
            return f

        y = apply_weighting(data, fs, weighting)
        if cfg.demean == "global":
            y = y - y.mean(axis=0)  # una sola vez, sobre toda la señal, antes de recortar ventanas
        seg = y[i0:i1]

        acf, nacf = {}, {}
        frames = tau_ms = None
        for j, ear in enumerate(ears):
            stage = report("acf", 0.0, 1.0, "ACF") if mono else report("acf", 0.3 * j, 0.3, f"ACF oído {ear}")
            acf[ear], nacf[ear], frames, tau_ms = _acf_series(seg[:, j], fs, cfg, ref, stage, cancel)
        iacf = imat = iframes = itau = None
        if not mono:  # la IACF compara los dos oídos: con un solo canal no existe
            iacf, imat, iframes, itau = _iacf_series(seg[:, 0], seg[:, 1], fs, cfg, ref, ref, report("iacf", 0.6, 0.4, "IACF"), cancel)

        counts, summary = {}, {ear: {} for ear in ears}
        for ear in ears:
            s = acf[ear]
            counts[ear] = {"frames": int(s["taue_R"].size), "regression": int(np.sum(s["taue_R"] > 0)),
                           "good": int(np.sum(s["taue_R"] >= cfg.r_min)), "direct": int(np.sum(s["taue_R"] == 0))}
            for key, *_ in ACF_PARAMS:
                summary[ear][key] = summarize(s[key])
        if not mono:
            # MAX: en cada ventana vale la del oído con mayor τe; se cuenta con qué método salió esa ventana
            sl, sr = acf["L"], acf["R"]
            n = min(sl["taue_ms"].size, sr["taue_ms"].size)
            pick_l = np.nan_to_num(sl["taue_ms"][:n], nan=-1) >= np.nan_to_num(sr["taue_ms"][:n], nan=-1)
            r = np.where(pick_l, sl["taue_R"][:n], sr["taue_R"][:n])
            counts["MAX"] = {"frames": int(n), "regression": int(np.sum(r > 0)),
                             "good": int(np.sum(r >= cfg.r_min)), "direct": int(np.sum(r == 0))}
            summary["LR"], summary["IACF"] = {}, {}
            for key, *_ in ACF_PARAMS:  # promedio de los dos oídos de cada estadístico
                summary["LR"][key] = {st: float(np.nanmean([summary["L"][key][st], summary["R"][key][st]]))
                                      if np.isfinite([summary["L"][key][st], summary["R"][key][st]]).any() else np.nan for st in STATS}
            summary["MAX"] = {key: _mayor(summary["L"][key], summary["R"][key]) for key, *_ in ACF_PARAMS}  # el mayor de L y R en cada estadístico
            for key, *_ in IACF_PARAMS:
                summary["IACF"][key] = summarize(iacf[key])

        def minimum(selector):
            vals = np.concatenate([selector(acf[ear]) for ear in ears])
            vals = vals[np.isfinite(vals) & (vals > 0)]
            return float(vals.min()) if vals.size else np.nan

        all_min = minimum(lambda s: s["taue_ms"])
        good_min = minimum(lambda s: s["taue_reg_ms"])
        taue_min = {"all_ms": all_min, "good_ms": good_min,
                    "2T_all_s": 30 * all_min / 1000 if np.isfinite(all_min) else np.nan,
                    "2T_good_s": 30 * good_min / 1000 if np.isfinite(good_min) else np.nan}

        n_seg = i1 - i0
        leq = {ear: _level(float(np.dot(seg[:, j], seg[:, j])), n_seg, ref) for j, ear in enumerate(ears)}
        if not mono:
            leq["LR"] = 0.5 * (leq["L"] + leq["R"])
            leq["MAX"] = max(leq["L"], leq["R"])

        remove = cfg.demean == "frame"
        long_term = {ear: _long_term(seg[:, j], fs, cfg, remove) for j, ear in enumerate(ears)}
        m = int(round(0.01 * fs))
        int_lt = (n_seg - m - 1) / fs
        if int_lt > 0 and not mono:
            lt_tau, lt_phi = frame_iacf(seg[:, 0], seg[:, 1], fs, int_lt, remove_mean=remove)
            c, t, wd = iacf_factors(lt_tau, lt_phi, cfg.max_iad_s, width_method=cfg.width_method)
            long_term["IACF"] = dict(iacc=c, tau_iacc_ms=t * 1000, wiacc_ms=wd * 1000)

        result.by_weighting[weighting] = WeightedResult(
            weighting=weighting, acf=acf, iacf=iacf, summary=summary, counts=counts, taue_min=taue_min, leq_db=leq,
            long_term=long_term, nacf=nacf, nacf_frames=frames, tau_ms=tau_ms, iacf_matrix=imat, iacf_frames=iframes,
            iacf_tau_ms=itau)
    if progress:
        progress(1.0, "Listo")
    return result


def block_bootstrap_ci(values, block, n_boot=1000, level=0.95, seed=0):
    """Intervalo de confianza de la mediana por bootstrap de bloques móviles (Künsch 1989).

    Las ventanas vecinas comparten audio y no son independientes: se remuestrean tramos de `block` valores seguidos.
    Devuelve (inferior, superior); nan si hay menos de tres bloques (tramos de 2T sin solapar) de datos.
    """
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    n = v.size
    block = int(max(1, block))
    if n < 2 or n < 3 * block:  # menos de tres tramos independientes: no hay con qué estimar la variación
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    starts = np.arange(n - block + 1)
    k = int(np.ceil(n / block))
    meds = np.empty(n_boot)
    for b in range(n_boot):
        idx = (rng.choice(starts, k)[:, None] + np.arange(block)).ravel()[:n]
        meds[b] = np.median(v[idx])
    a = (1 - level) / 2
    return float(np.quantile(meds, a)), float(np.quantile(meds, 1 - a))


SEARCH_TMAX_S = 0.2  # tope de τmax en Buscar 2T: los 200 ms que necesita la regresión de τe
WINDOW_GRID = tuple(round(0.1 * i, 1) for i in range(1, 11)) + tuple(1.0 + 0.5 * i for i in range(1, 9))  # 0,1 a 1 s de a 0,1; 1,5 a 5 s de a 0,5


MAX_HALF_CI = 0.10  # precisión: la mitad del IC 95 % no pasa el 10 % de la mediana
MAX_BIAS = 0.10  # sesgo: la mediana con R >= Rmín no se aleja más del 10 % de la mediana con todas las ventanas


def search_window(path, cfg, grid=WINDOW_GRID, progress=None, cancel=None, ahead=2):
    """Prueba cada 2T de grid y devuelve (filas, recomendada). Criterio propio, no está en la bibliografía.

    Un 2T "cumple" si (1) la mitad de su IC 95 % de la mediana de τe (bootstrap de bloques) no pasa MAX_HALF_CI de la
    mediana (precisión), (2) la mediana con R >= Rmín no se aleja más de MAX_BIAS de la mediana con todas las ventanas
    (sin sesgo) y (3) es estable: su IC se solapa con los de los `ahead` 2T siguientes. El porcentaje de ventanas con
    R >= Rmín se informa pero no es condición. Recomendada: el primer 2T que cumple y cuyo 2T siguiente también cumple, para no
    quedar justo en el borde de la zona estable. None si ninguno.

    En estéreo analiza los dos oídos y el 2T cumple si alguno llega; en mono, el único canal. Usa la primera ponderación
    de cfg. τmax se adapta a 2T/5, con tope fijo de 200 ms (no depende del τmax de la cinta).
    """
    data, fs = sf.read(str(path), always_2d=True, dtype="float64")
    i0 = int(round(cfg.start_s * fs))
    i1 = data.shape[0] if cfg.duration_s is None else min(data.shape[0], i0 + int(round(cfg.duration_s * fs)))
    names = ("L", "R") if data.shape[1] == 2 else ("M",)
    segs = []
    for j in range(len(names)):
        y = apply_weighting(data[:, j], fs, cfg.weightings[0])
        if cfg.demean == "global":
            y = y - y.mean()
        segs.append(y[i0:i1])
    hop = int(round(cfg.step_s * fs))
    shared = [block_corr(seg, hop, int(round(SEARCH_TMAX_S * fs)), cancel) if hop > 0 else None for seg in segs]  # una vez para todos los 2T
    rows = []
    total = len(grid) * len(names)
    for i, w in enumerate(grid):
        c = replace(cfg, int_s=w, tmax_s=min(SEARCH_TMAX_S, w / 5))  # τmax = 2T/5, con tope fijo de 200 ms
        row = dict(int_s=w, tmax_ms=c.tmax_s * 1000)
        try:
            for j, (name, seg) in enumerate(zip(names, segs)):
                k = i * len(names) + j
                step = (lambda f, k=k, w=w, name=name: progress((k + f) / total, f"2T = {w:g} s · {name}")) if progress else (lambda f: None)
                series = _acf_series(seg, fs, c, 1.0, step, cancel, blocks=shared[j])[0]
                R = np.asarray(series["taue_R"], float)
                good = R >= cfg.r_min
                te_all = np.asarray(series["taue_ms"], float)
                te = te_all[good]
                row[f"good_{name}"] = 100.0 * good.mean() if R.size else np.nan
                row[f"n_{name}"], row[f"ngood_{name}"] = int(R.size), int(good.sum())
                row[f"taue_{name}"] = float(np.median(te)) if te.size else np.nan
                row[f"values_{name}"] = te  # τe de las ventanas buenas, en orden temporal, para el bootstrap
                row[f"stats_{name}"] = dict(  # τe de las ventanas buenas y de todas, para ver estabilidad
                    med_good=float(np.median(te)) if te.size else np.nan, mean_good=float(np.mean(te)) if te.size else np.nan,
                    med_all=float(np.nanmedian(te_all)) if te_all.size else np.nan, mean_all=float(np.nanmean(te_all)) if te_all.size else np.nan)
        except ValueError:  # el tramo es más corto que 2T + τmax
            break
        best = max(names, key=lambda n: row[f"good_{n}"])
        row.update(good_pct=row[f"good_{best}"], best=best, taue_median_ms=row[f"taue_{best}"], **row[f"stats_{best}"])
        block = int(round(w / cfg.step_s))  # ventanas que caben en un 2T: las que comparten audio
        row["n"], row["n_good"] = row[f"n_{best}"], row[f"ngood_{best}"]
        row["n_blocks"] = row["n_good"] / max(block, 1)  # tramos de 2T sin solapamiento: la información independiente
        row["ci_low"], row["ci_high"] = block_bootstrap_ci(row[f"values_{best}"], block)
        v = np.asarray(row[f"values_{best}"], float)
        if v.size:  # caja: P25, P75 y bigotes hasta el último valor dentro de 1,5 rangos intercuartiles
            q1, q3 = np.percentile(v, [25, 75])
            inside = v[(v >= q1 - 1.5 * (q3 - q1)) & (v <= q3 + 1.5 * (q3 - q1))]
            row.update(p25=float(q1), p75=float(q3), whisk_low=float(inside.min()), whisk_high=float(inside.max()))
        else:
            row.update(p25=np.nan, p75=np.nan, whisk_low=np.nan, whisk_high=np.nan)
        prev = rows[-1]["med_good"] if rows else np.nan  # cambio de la mediana respecto del 2T anterior
        row["change_pct"] = 100.0 * (row["med_good"] - prev) / prev if np.isfinite(prev) and prev else np.nan
        rows.append(row)
    for i, r in enumerate(rows):  # estable: su intervalo se solapa con los de los 2T siguientes
        nxt = rows[i + 1:i + 1 + ahead]
        r["stable"] = bool(nxt) and np.isfinite(r["ci_low"]) and all(
            np.isfinite(o["ci_low"]) and o["ci_low"] <= r["ci_high"] and r["ci_low"] <= o["ci_high"] for o in nxt)
        med = r["med_good"]
        r["half_ci_pct"] = 100 * (r["ci_high"] - r["ci_low"]) / 2 / med if np.isfinite(med) and med else np.nan
        r["bias_pct"] = 100 * (med - r["med_all"]) / r["med_all"] if np.isfinite(med) and r["med_all"] else np.nan
        r["meets"] = bool(r["half_ci_pct"] <= 100 * MAX_HALF_CI and abs(r["bias_pct"]) <= 100 * MAX_BIAS and r["stable"])
    chosen = next((r for i, r in enumerate(rows) if r["meets"] and i + 1 < len(rows) and rows[i + 1]["meets"]), None)
    return rows, chosen


def recommended_window(taue_min_ms, k=30.0):
    """(2T)r de Soeta (2015, ec. 3.6), acotada como en point.adaptive_window."""
    return adaptive_window(taue_min_ms, k)


# --- tablas y exportación ---------------------------------------------------------------------

def summary_rows(result):
    """Filas del resumen: una por grabación, ponderación, canal y parámetro, con todos los estadísticos."""
    rows = []
    if result.mono:
        groups = ((MONO, "ACF, canal único", ACF_PARAMS),)
    else:
        groups = (("L", "ACF, oído izquierdo", ACF_PARAMS), ("R", "ACF, oído derecho", ACF_PARAMS),
                  ("LR", "ACF, promedio L y R", ACF_PARAMS), ("IACF", "IACF", IACF_PARAMS))
    for weighting, wr in result.by_weighting.items():
        for group, label, params in groups:
            for key, symbol, unit, _ in params:
                stats = wr.summary[group][key]
                u = result.level_unit if unit == "dB" else unit
                rows.append(dict(medicion=result.name, lugar=result.place, ponderacion=weighting, canal=group, grupo=label,
                                 parametro=key, simbolo=symbol, unidad=u, **{st: stats[st] for st in STATS}))
    return rows


def write_summary_csv(results, path):
    """Resumen en formato largo: una fila por medición, ponderación, canal y parámetro."""
    rows = [row for r in results for row in summary_rows(r)]
    if not rows:
        raise ValueError("no hay resultados para exportar")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for row in rows:
            w.writerow({k: _fmt(v) for k, v in row.items()})


def _wide_table(results):
    """Tabla ancha: (columnas, registros), una fila por medición. Columna: ponderación_canal_parámetro_estadístico."""
    records, columns = [], ["medicion", "lugar", "archivo", "inicio_s", "fin_s"]
    for r in results:
        rec = dict(medicion=r.name, lugar=r.place, archivo=Path(r.path).name, inicio_s=r.segment_s[0], fin_s=r.segment_s[1])
        for row in summary_rows(r):
            for st in STATS:
                col = f"{row['ponderacion']}_{row['canal']}_{row['parametro']}_{st}"
                rec[col] = row[st]
                if col not in columns:
                    columns.append(col)
        for weighting, wr in r.by_weighting.items():
            for k, v in wr.leq_db.items():
                col = f"{weighting}_{k}_Leq"
                rec[col] = v
                if col not in columns:
                    columns.append(col)
            for k, v in wr.taue_min.items():
                col = f"{weighting}_taue_min_{k}"
                rec[col] = v
                if col not in columns:
                    columns.append(col)
        records.append(rec)
    return columns, records


# Resumen por medición (formato del archivo 9_resultados_acf_iacf_izquierdo.xlsx): una hoja, una fila por medición y canal.
RESUMEN_STATS = ("mean", "median", "range", "p90_p10", "masd")
RESUMEN_BASE = (("LEQ", "level_db"), ("tau1", "tau1_ms"), ("phi1", "phi1"), ("wphi0", "wphi0_ms"))
# métodos de τe del resumen: clave -> (texto, columnas (nombre, serie)); R usa sólo las regresiones con R >= Rmín y trae además R y Δτ
METODOS_TAUE = {
    "sato": ("Iterativo (todas las ventanas)", (("taue_sato", "taue_sato_ms"),)),
    "R": ("Iterativo con R ≥ Rmín", (("taue_R", "taue_reg_ms"), ("R", "taue_reg_R"), ("delta_t", "taue_reg_delta_ms"))),
    "directo": ("Directo (primer retardo con φ < 0,1)", (("taue_directo", "taue_cross_ms"),)),
    "kato": ("Kato", (("taue_kato", "taue_kato_ms"),)),
    "kato_directo": ("Kato + directo", (("taue_kato_directo", "taue_kato_full_ms"),)),
}
TAUE_PREDETERMINADOS = ("sato", "R")


def resumen_acf(metodos=TAUE_PREDETERMINADOS):
    """Columnas de la ACF del resumen: nivel, τ1, φ1, Wφ(0) y los métodos de τe elegidos, en el orden de METODOS_TAUE."""
    return RESUMEN_BASE + tuple(c for m, (_, cols) in METODOS_TAUE.items() if m in metodos for c in cols)
RESUMEN_IACF = (("ll_db", "ll_db"), ("iacc", "iacc"), ("tau_iacc", "tau_iacc_ms"), ("wiacc", "wiacc_ms"))
RESUMEN_CANALES = (("L", "L e IACF"), ("R", "R e IACF"), ("LR", "Promedio L y R e IACF"), ("MAX", "Máximo entre L y R e IACF"))


def _mayor(a, b):
    """Estadísticos de dos oídos reunidos tomando, en cada uno, el mayor de los dos (el que no es NaN si el otro lo es)."""
    return {st: float(np.nanmax([a[st], b[st]])) if np.isfinite([a[st], b[st]]).any() else np.nan for st in a}


def _num(x):
    """2 -> "2", 0.5 -> "0_5", 0.1 -> "0_1": un número para un nombre de archivo."""
    return f"{x:g}".replace(".", "_")


def resumen_filename(results, channels=("L",), taue=TAUE_PREDETERMINADOS):
    """Nombre del CSV del resumen, con cómo se analizó. Ejemplo ando_2T_2s_step_100ms_taumax_200ms_pond_A_filtro_DPA_L.csv

    Toma la ventana, el paso, τmax, la ponderación y el filtro DPA de las mediciones; si no son iguales en todas, escribe "varios".
    """
    def uno(valores, texto):
        valores = {texto(v) for v in valores}
        return valores.pop() if len(valores) == 1 else "varios"

    cfgs = [r.config for r in results]
    ints = uno([c.int_s for c in cfgs], lambda v: f"{_num(v)}s")
    step = uno([c.step_s for c in cfgs], lambda v: f"{_num(round(v * 1000, 3))}ms")
    tmax = uno([c.tmax_s for c in cfgs], lambda v: f"{_num(round(v * 1000, 3))}ms")
    pond = uno([c.weightings for c in cfgs], lambda v: "".join(v))
    dpa = uno([c.eq_dpa for c in cfgs], lambda v: "filtro_DPA" if v else "sin_filtro")
    nombres = {"L": "L", "R": "R", "LR": "prom", "MAX": "max"}
    canales = "_".join(nombres[c] for c in ("L", "R", "LR", "MAX") if c in channels)
    nombres_taue = {"sato": "iterativo_todos", "R": "iterativo_R_Rmin"}  # los demás van con su clave
    metodos = "_".join(nombres_taue.get(m, m) for m in METODOS_TAUE if m in taue)
    return f"ando_2T_{ints}_step_{step}_taumax_{tmax}_pond_{pond}_{dpa}_{canales}_tauE_{metodos}.csv"


def write_resumen(results, path, canales=("L",), taue=TAUE_PREDETERMINADOS):
    """CSV con el formato de la tesis: una fila por medición y canal, y por cada parámetro su media, mediana, rango y P90 - P10.

    Columnas: medicion, canal y los parámetros. Una fila por medición y por canal de `canales` ("L", "R", "LR" el promedio de los
    dos oídos y/o "MAX" el mayor de L y R en cada valor). La IACF va siempre en las mediciones estéreo, repetida en cada fila;
    en una medición mono hay una sola fila con el canal único y la IACF vacía. Con más de una ponderación se agrega una fila
    por cada una, con la ponderación en el canal. Coma como separador y punto decimal, con BOM para que Excel lea los acentos.
    """
    if not results:
        raise ValueError("no hay resultados para exportar")
    if not any(c in dict(RESUMEN_CANALES) for c in canales):
        raise ValueError("elegí al menos un canal")
    names = dict(RESUMEN_CANALES)
    rows, first = [], results[0].by_weighting
    for r in results:
        for weighting, wr in r.by_weighting.items():
            leq = f"L{weighting}eq"
            suffix = f" (ponderación {weighting})" if len(r.by_weighting) > 1 else ""
            groups = [(MONO, "Mono")] if r.mono else [(c, names[c]) for c in canales if c in names]
            for group, label in groups:
                row = {"medicion": r.name, "canal": label + suffix}
                for col, key in resumen_acf(taue):
                    stats = wr.summary[group][key]
                    row.update({f"{leq if col == 'LEQ' else col}_{st}": stats[st] for st in RESUMEN_STATS})
                for col, key in RESUMEN_IACF:
                    stats = None if r.mono else wr.summary["IACF"][key]
                    row.update({f"{col}_{st}": None if stats is None else stats[st] for st in RESUMEN_STATS})
                rows.append(row)
    columns = list(rows[0].keys())
    for row in rows:  # con varias ponderaciones el nombre del nivel cambia (LAeq, LZeq): se unen las columnas
        for c in row:
            if c not in columns:
                columns.append(c)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(columns)
        for row in rows:
            w.writerow([_fmt(row.get(c)) if row.get(c) is not None else "" for c in columns])


def write_wide_csv(results, path):
    """Resumen en formato ancho, una fila por medición (para JASP)."""
    columns, records = _wide_table(results)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        for rec in records:
            w.writerow({k: _fmt(v) for k, v in rec.items()})


def _series_table(wr):
    """Series ventana por ventana de una ponderación: (columnas, arrays por columna)."""
    n = max(*(s["s_s"].size for s in wr.acf.values()), wr.iacf["s_s"].size if wr.iacf else 0)
    columns, data = ["ventana"], [np.arange(n)]
    for ear in wr.acf:
        for key in ("start_s", "s_s", "level_db", "phi0_db", "tau1_ms", "phi1", "wphi0_ms", "taue_ms", "taue_sato_ms", "taue_R",
                    "delta_ms", "taue_cross_ms", "taue_kato_ms", "taue_kato_R", "taue_kato_full_ms"):
            columns.append(f"{ear}_{key}")
            data.append(_pad(wr.acf[ear][key], n))
    if wr.iacf:
        for key in ("start_s", "s_s", "ll_db", "iacc", "tau_iacc_ms", "wiacc_ms"):
            columns.append(f"IACF_{key}")
            data.append(_pad(wr.iacf[key], n))
    return columns, data


def write_series_csv(result, folder):
    """Series ventana por ventana de una grabación: un CSV por ponderación. Devuelve las rutas."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for weighting, wr in result.by_weighting.items():
        path = folder / f"{result.name}_{weighting}_series.csv"
        columns, data = _series_table(wr)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(columns)
            for row in zip(*data):
                w.writerow([_fmt(v) for v in row])
        paths.append(path)
    return paths


def write_excel(results, path, include_series=True):
    """Libro de Excel (.xlsx) con los números como números.

    Hojas: "Resumen" (una fila por medición, ponderación, canal y parámetro), "Por medición" (una fila por medición,
    para JASP), "Datos" (archivo, tramo, parámetros de cálculo, niveles y conteos de tau_e) y, con include_series, una hoja de
    series ventana por ventana por medición y ponderación.
    """
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    if not results:
        raise ValueError("no hay resultados para exportar")
    book = Workbook(write_only=True)
    head_font = Font(name="Segoe UI", bold=True, size=10)
    body_font = Font(name="Segoe UI", size=10)
    head_fill = PatternFill("solid", fgColor="E8E8E5")

    def add_sheet(title, columns, rows, widths=None):
        ws = book.create_sheet(title)
        ws.freeze_panes = "A2"
        for i, col in enumerate(columns):
            letter = get_column_letter(i + 1)
            ws.column_dimensions[letter].width = widths[i] if widths else max(11, min(30, len(str(col)) + 2))
        header = []
        for col in columns:
            cell = WriteOnlyCell(ws, value=col)
            cell.font, cell.fill = head_font, head_fill
            cell.alignment = Alignment(vertical="center")
            header.append(cell)
        ws.append(header)
        for row in rows:
            cells = []
            for value in row:
                cell = WriteOnlyCell(ws, value=_excel_value(value))
                cell.font = body_font
                if isinstance(cell.value, float):
                    cell.number_format = "0.000"
                cells.append(cell)
            ws.append(cells)
        return ws

    rows = [row for r in results for row in summary_rows(r)]
    columns = list(rows[0].keys())
    add_sheet("Resumen", columns, ([row[c] for c in columns] for row in rows))

    columns, records = _wide_table(results)
    add_sheet("Por medición", columns, ([rec.get(c) for c in columns] for rec in records))

    add_sheet("Datos", ["medicion", "dato", "valor"], _data_rows(results), widths=[18, 34, 46])

    if include_series:
        used = set()
        for r in results:
            for weighting, wr in r.by_weighting.items():
                columns, data = _series_table(wr)
                add_sheet(_sheet_name(f"{r.name} {weighting}", used), columns, zip(*data))
    book.save(path)


def _data_rows(results):
    """Filas de la hoja de datos: lo necesario para saber de dónde sale cada resultado."""
    rows = []
    for r in results:
        base = [("archivo", Path(r.path).name), ("lugar", r.place), ("grabado", r.recorded_at), ("fs_Hz", r.fs),
                ("formato", r.subtype), ("canales", "mono" if r.mono else "estéreo"), ("duracion_archivo_s", r.duration_s), ("tramo_inicio_s", r.segment_s[0]),
                ("tramo_fin_s", r.segment_s[1]), ("calibrada", "sí" if r.calibrated else "no"), ("unidad_nivel", r.level_unit)]
        base += [(k, str(v)) if isinstance(v, (tuple, type(None))) else (k, v) for k, v in asdict(r.config).items()]
        for weighting, wr in r.by_weighting.items():
            base += [(f"{weighting}_Leq_{k}", v) for k, v in wr.leq_db.items()]
            base += [(f"{weighting}_taue_min_{k}", v) for k, v in wr.taue_min.items()]
            for ear in wr.counts:
                base += [(f"{weighting}_{ear}_ventanas_{k}", v) for k, v in wr.counts[ear].items()]
        base += [("aviso", w) for w in r.warnings]
        rows += [(r.name, k, v) for k, v in base]
    return rows


def _sheet_name(name, used):
    """Nombre de hoja válido en Excel: sin caracteres prohibidos, hasta 31 caracteres y sin repetir."""
    clean = "".join("_" if c in "[]:*?/\\" else c for c in name)[:31]
    candidate, i = clean, 2
    while candidate.lower() in used:
        suffix = f" {i}"
        candidate = clean[: 31 - len(suffix)] + suffix
        i += 1
    used.add(candidate.lower())
    return candidate


def _excel_value(v):
    """Números como números de Python; NaN e infinitos quedan como celda vacía."""
    if isinstance(v, (np.floating, float)):
        return float(v) if np.isfinite(v) else None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def config_dict(cfg):
    return asdict(cfg)


def _pad(v, n):
    return np.concatenate((v, np.full(n - v.size, np.nan))) if v.size < n else v


def _fmt(v):
    if isinstance(v, (float, np.floating)):
        return "" if not np.isfinite(v) else f"{float(v):.6g}"
    return v
