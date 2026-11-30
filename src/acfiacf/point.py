"""Análisis de un punto de escucha para el plan de investigación (Parque Los Andes).

Junta lo que ya hay en el paquete (ACF por oído e IACF, con ponderación A) y agrega lo que pide el plan:

1. Calibración con el tono del calibrador (94 dB, 1 kHz) para pasar el WAV a pascales.
2. Ventana fija de 2 s con paso de 100 ms (Ando 1998, Hermida 2019) o ventana adaptativa de Soeta,
   2T = 30 * (tau_e)min, con paso de 1/4 a 1/2 de 2T.
3. Resumen de cada serie con el rango (máximo menos mínimo) y la diferencia entre los percentiles 90 y 10
   (Hermida 2019), que son las medidas de variabilidad del plan.

Convención de oídos: canal 0 = izquierdo (L), canal 1 = derecho (R).
"""
import numpy as np

from .acf_factors import running_acf_parameters
from .iacf import running_iacf_parameters

P_REF = 20e-6  # Pa
SERIES_ACF = ("tau1_ms", "phi1", "taue_ms")
SERIES_IACF = ("iacc", "tau_iacc_ms", "wiacc_ms")


# --- calibración ------------------------------------------------------------------------------

def rms_at(x, fs, f=1000.0, tolerance=0.03):
    """Valor eficaz del tono cercano a f en x (detección sincrónica), en las unidades de x.

    La frecuencia exacta se busca dentro de f*(1 +- tolerance). En un registro largo el ancho de banda de la detección es
    muy angosto (1/duración): un calibrador o un reloj de grabación corridos unas décimas de hertz harían perder nivel si
    se detectara justo en f, y en cambio el ruido de fondo sigue sin contar.
    """
    x = np.asarray(x, float)
    t = np.arange(x.size) / fs

    def amp(fr):
        return 2 * np.abs(np.sum(x * np.exp(-2j * np.pi * fr * t))) / x.size

    n_fft = 2 ** int(np.ceil(np.log2(4 * x.size)))
    spec = np.abs(np.fft.rfft(x, n_fft))
    freqs = np.fft.rfftfreq(n_fft, 1 / fs)
    band = np.flatnonzero((freqs >= f * (1 - tolerance)) & (freqs <= f * (1 + tolerance)))
    lo, hi = freqs[band[0]], freqs[band[-1]]
    if band.size:
        center = freqs[band[int(np.argmax(spec[band]))]]
        d = freqs[1] - freqs[0]
        lo, hi = center - d, center + d
    golden = (np.sqrt(5) - 1) / 2  # refinamiento por sección áurea alrededor del máximo
    a, b = lo, hi
    for _ in range(25):
        c, e = b - golden * (b - a), a + golden * (b - a)
        if amp(c) > amp(e):
            b = e
        else:
            a = c
    return amp((a + b) / 2) / np.sqrt(2)


def sensitivity_from_calibrator(x_cal, fs, level_db=94.0, f=1000.0):
    """Pa por unidad del WAV, a partir de la grabación del calibrador (94 dB re 20 uPa a 1 kHz = 1,002 Pa eficaces).

    Se usa la componente de f del registro, así el ruido de fondo no cuenta. Si el WAV se ecualizó (FIR de los DPA 4060),
    la ecualización debe valer 0 dB a 1 kHz, como en codigos/EQ_DPA.
    """
    p_ref = P_REF * 10 ** (level_db / 20)
    return p_ref / rms_at(x_cal, fs, f)


def spl_db(x_pa):
    """Nivel de presión sonora (sin ponderar, valor eficaz de toda la señal) en dB re 20 uPa."""
    return 10 * np.log10(np.mean(np.asarray(x_pa, float) ** 2) / P_REF**2)


# --- resumen ----------------------------------------------------------------------------------

def masd(values, min_pairs=10):
    """Diferencia sucesiva media absoluta: promedio de |x_i - x_(i-1)| sobre los pares de ventanas consecutivas con valor en las dos.

    Mide qué tan rápido cambia un factor de una ventana a la siguiente (rango y P90 - P10 no miran el orden). Un hueco (NaN) no
    se saltea: los dos pares que lo tocan no cuentan. Con menos de `min_pairs` pares válidos devuelve NaN.
    """
    v = np.asarray(values, float)
    d = np.abs(np.diff(v))
    d = d[np.isfinite(d)]
    return float(d.mean()) if d.size >= max(min_pairs, 1) else np.nan


def summarize(values):
    """Resumen de una serie: n, media, mediana, desvío, mínimo, máximo, rango, percentiles 10 y 90, P90 - P10 y MASD. Ignora los NaN.

    Son los descriptores de Hermida (2019) más el desvío estándar muestral. P10 y P90 son percentiles comunes (P90 > P10),
    no niveles excedidos como L10 y L90.
    """
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return dict(n=0, mean=np.nan, median=np.nan, std=np.nan, min=np.nan, max=np.nan, range=np.nan,
                    p10=np.nan, p90=np.nan, p90_p10=np.nan, masd=np.nan)
    p10, p90 = np.percentile(v, [10, 90])
    return dict(n=int(v.size), mean=float(v.mean()), median=float(np.median(v)),
                std=float(v.std(ddof=1)) if v.size > 1 else 0.0, min=float(v.min()), max=float(v.max()),
                range=float(v.max() - v.min()), p10=float(p10), p90=float(p90), p90_p10=float(p90 - p10), masd=masd(values))


def summarize_series(series, t=None, t_max=None):
    """Resumen de cada serie de un dict. Con t y t_max se usan sólo los cuadros con t <= t_max (por ejemplo el primer minuto)."""
    out = {}
    for name, v in series.items():
        if name == "time_s":
            continue
        v = np.asarray(v, float)
        if t is not None and t_max is not None:
            v = v[np.asarray(t, float) <= t_max]
        out[name] = summarize(v)
    return out


# --- ventana adaptativa -----------------------------------------------------------------------

def adaptive_window(taue_min_ms, k=30.0, lo=0.05, hi=5.0):
    """2T [s] = k * (tau_e)min (Soeta 2015, ec. 3.6, k = 30), acotada entre lo y hi.

    El tope de 5 s es el límite del "presente psicológico" (Ando 1998). El piso de 50 ms es una decisión de acá: con tau_e
    de pocos milisegundos 2T quedaría de unas decenas de milisegundos, demasiado corto para la regresión de tau_e.
    """
    return float(np.clip(k * taue_min_ms / 1000.0, lo, hi))


def taue_min_ms(series_by_ear, r_min=None):
    """(tau_e)min [ms]: el mínimo de tau_e de los dos oídos.

    Con r_min se usan sólo los cuadros cuya regresión tiene R >= r_min (hace falta la serie "taue_R"). Sin r_min entran
    todos, incluidos los cuadros sin regresión, donde tau_e es el primer retardo con phi < 0.1.
    """
    vals = []
    for s in series_by_ear.values():
        te = np.asarray(s["taue_ms"], float)
        vals.append(te if r_min is None else te[np.asarray(s["taue_R"], float) >= r_min])
    vals = np.concatenate(vals)
    vals = vals[np.isfinite(vals) & (vals > 0)]
    return float(vals.min()) if vals.size else np.nan


# --- pipeline ---------------------------------------------------------------------------------

def _run(stereo, fs, int_s, step, tmax, a_weight, width_method):
    """ACF de cada oído e IACF con la misma ventana. Devuelve (series por oído, serie IACF)."""
    ears = {}
    for name, ch in (("L", 0), ("R", 1)):
        r = running_acf_parameters(stereo[:, ch], fs, int_s=int_s, tmax=tmax, step=step, a_weight=a_weight)
        ears[name] = {k: r[k] for k in (*SERIES_ACF, "time_s")}
    r = running_iacf_parameters(stereo, fs, int_s=int_s, step=step, a_weight=a_weight, width_method=width_method)
    return ears, {k: r[k] for k in (*SERIES_IACF, "time_s")}


def analyze_point(stereo, fs, int_s=2.0, step=0.1, tmax=0.2, adaptive=False, k=30.0, k2=0.25,
                  a_weight=True, width_method="matlab"):
    """Series móviles de ACF (por oído) e IACF de un registro estéreo, con su resumen.

    stereo: arreglo (N, 2) con el oído izquierdo y el derecho. Basta el WAV a escala de fondo (los factores están
      normalizados); para niveles en dB hay que pasarlo a pascales con sensitivity_from_calibrator.
    int_s, step: ventana 2T y paso en segundos (por defecto 2 s y 100 ms, Ando 1998).
    adaptive: si es True, primero se calcula (tau_e)min con la ventana fija, y se repite todo con 2T = k * (tau_e)min
      y paso k2 * 2T (Soeta 2015, k2 entre 1/4 y 1/2).
    width_method: ver iacf_factors. "matlab" reproduce iacffactor.m de Sato, que es el programa que se adapta.

    Devuelve un dict con "window", "ears" (series de L y R), "iacf" y "summary" (resúmenes de cada serie).
    """
    stereo = np.asarray(stereo, float)
    if stereo.ndim != 2 or stereo.shape[1] != 2:
        raise ValueError("se necesita un registro estéreo de forma (N, 2)")
    ears, iacf = _run(stereo, fs, int_s, step, tmax, a_weight, width_method)
    window = dict(int_s=int_s, step_s=step, adaptive=False, taue_min_ms=taue_min_ms(ears))
    if adaptive:
        if not np.isfinite(window["taue_min_ms"]):
            raise ValueError("no hay (tau_e)min: la señal no tiene cuadros válidos para fijar la ventana adaptativa")
        int2 = adaptive_window(window["taue_min_ms"], k)
        window = dict(int_s=int2, step_s=k2 * int2, adaptive=True, taue_min_ms=window["taue_min_ms"], k=k, k2=k2)
        ears, iacf = _run(stereo, fs, window["int_s"], window["step_s"], tmax, a_weight, width_method)
    summary = {"L": summarize_series(ears["L"]), "R": summarize_series(ears["R"]), "iacf": summarize_series(iacf)}
    return dict(window=window, ears=ears, iacf=iacf, summary=summary)


def compare_durations(result, t_max):
    """Resumen de las series con todos los cuadros y sólo con los que terminan antes de t_max (por ejemplo 60 s).

    t_max es el tiempo de INICIO máximo de los cuadros, es decir, duración elegida menos int_s menos tmax para la ACF.
    Devuelve {"completo": ..., "corto": ...} con la misma forma que result["summary"].
    """
    def cut(group):
        return summarize_series(group, t=group["time_s"], t_max=t_max)
    return {
        "completo": result["summary"],
        "corto": {"L": cut(result["ears"]["L"]), "R": cut(result["ears"]["R"]), "iacf": cut(result["iacf"])},
    }
