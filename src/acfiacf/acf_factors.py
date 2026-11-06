"""Factores de la ACF (Ando): Phi(0), tau1, phi1, W_phi(0), tau_e.

Todos los tiempos salen en segundos. La implementación sigue lo que hace ACF.py de Sato
(abril 2024); las diferencias menores están anotadas en cada función.
"""
from typing import NamedTuple

import numpy as np

from .correlogram import running_nacf
from .filters import a_weighting


def phi0_db(r0):
    """Phi(0) en dB, igual que Sato: 10*log10(suma de cuadrados en la ventana)."""
    return 10 * np.log10(r0) if r0 > 0 else np.nan


def tau1_phi1(phi, fs, mintau1=0.0, maxtau1=0.02, weight=0.01, refine=False):
    """Retardo y amplitud del primer pico mayor de la ACF normalizada.

    Se busca el máximo de phi(tau)*exp(-tau/weight) entre el primer cruce por cero y
    maxtau1 (el ponderado favorece los picos de retardo corto). Con refine=True se
    interpola el pico con una parábola (sub-muestra).
    Sato usa exp(-(k+1)/(0.01*fs)); acá se usa tau exacto, diferencia despreciable.
    """
    phi = np.asarray(phi, float)
    neg = np.flatnonzero(phi < 0)
    if neg.size == 0:
        return np.nan, np.nan
    tg = max(int(neg[0]), int(mintau1 * fs))
    hi = min(int(maxtau1 * fs), phi.size - 1)
    if hi <= tg:
        return np.nan, np.nan
    tau = np.arange(phi.size) / fs
    seg = phi[tg:hi] * np.exp(-tau[tg:hi] / weight)
    idx = tg + int(np.argmax(seg))
    if refine and 0 < idx < phi.size - 1:
        y0, y1, y2 = phi[idx - 1], phi[idx], phi[idx + 1]
        den = y0 - 2 * y1 + y2
        d = 0.5 * (y0 - y2) / den if den != 0 else 0.0
        return (idx + d) / fs, y1 - 0.25 * (y0 - y2) * d
    return idx / fs, phi[idx]


def wphi0(phi, fs, level=0.5):
    """Ancho de phi(tau) alrededor del origen: 2 * (retardo al que phi cae por debajo de `level`).

    Interpolación lineal entre las dos muestras que rodean el cruce. El MATLAB de Sato usa
    interp1(...,'PCHIP') sobre solo esos dos puntos, que equivale a una recta (verificado en MATLAB).
    """
    phi = np.asarray(phi, float)
    below = np.flatnonzero(phi[1:] < level)
    if below.size == 0:
        return np.nan
    i = int(below[0]) + 1
    frac = (phi[i - 1] - level) / (phi[i - 1] - phi[i])
    return 2 * (i - 1 + frac) / fs


class TauE(NamedTuple):
    taue: float  # [s]
    r: float  # coeficiente de correlación de la regresión (criterio R > 0.85)
    delta: float  # intervalo Delta con el que se hizo la regresión [s]; 0 si no hubo regresión
    slope: float = np.nan  # pendiente de la recta [dB/s]; nan si no hubo regresión
    intercept: float = np.nan  # ordenada al origen de la recta [dB]


def regression_points(lg, fs, delta, n_win):
    """Máximos locales de lg = 10log10|phi| en ventanas de ancho delta.

    Ventanas [i*delta, (i+1)*delta) para i = 1..n_win (la primera, [0, delta), se omite
    como en Sato). Los límites se truncan con floor, igual que regpoints.m (con round, algún
    máximo del borde cambiaba de ventana). Devuelve (taus [s], valores [dB]).
    """
    taus, vals = [], []
    for i in range(1, n_win + 1):
        lo = int(np.floor(i * delta * fs))
        hi = int(np.floor((i + 1) * delta * fs))
        if hi > lg.size or hi <= lo:
            break
        j = lo + int(np.argmax(lg[lo:hi]))
        taus.append(j / fs)
        vals.append(lg[j])
    return np.array(taus), np.array(vals)


def _regression(lg, fs, delta, n_win):
    """Recta de regresión por los máximos locales, extrapolada hasta -10 dB. Devuelve (taue [s], R, pendiente, ordenada)."""
    taus, vals = regression_points(lg, fs, delta, n_win)
    if len(taus) < 3:
        return np.nan, np.nan, np.nan, np.nan
    slope, intercept = np.polyfit(taus, vals, 1)
    r = -np.corrcoef(taus, vals)[0, 1]
    taue = (-10 - intercept) / slope if slope != 0 else np.nan
    return taue, r, slope, intercept


def first_below(phi, fs, level=0.1):
    """Primer retardo [s] en que phi cae por debajo de `level`: la definición directa de tau_e con level = 0.1."""
    idx = np.flatnonzero(np.asarray(phi, float) < level)
    return idx[0] / fs if idx.size else np.nan


def peak_after_first_zero(phi, fs, search=0.05):
    """Máximo de phi desde su primer cruce por cero hasta el final: el criterio de calculatetaue.m para hacer regresión.

    No es el phi1 de tau1_phi1, que se busca sólo hasta maxtau1 y con el ponderado exponencial. El primer cruce se busca
    en los primeros `search` segundos, como en calculatetaue.m. Devuelve nan si no cruza (MATLAB ahí da error).
    """
    phi = np.asarray(phi, float)
    neg = np.flatnonzero(phi[: int(np.floor(search * fs))] < 0)
    return float(np.max(phi[neg[0]:])) if neg.size else np.nan


def tau_e(phi, fs, phi1=None):
    """tau_e por el método iterativo de Sato & Wu (2011), como calculatetaue.m.

    1. Se prueban Delta = 3..10 ms (9 máximos locales) y se elige el de mayor R.
    2. Si R < 0.85, se prueban Delta = 20, 30, 40 y 50 ms (9, 5, 4 y 3 máximos), quedándose
       con el de mayor R.
    3. Si el máximo de phi después del primer cruce por cero es <= 0.1, o tau_e < 0, o no se pudo calcular, se toma
       como tau_e el primer retardo en que phi < 0.1 (Delta = 0, R = 0). Esos cuadros no son un error: la correlación ya
       quedó bajo 0.1 y el retardo de la caída es la definición directa de tau_e (el percentil 10 de la envolvente).

    phi1=None usa ese máximo, como MATLAB. Pasar un valor (por ejemplo el phi1 de tau1_phi1) cambia cuándo se hace regresión.
    """
    phi = np.asarray(phi, float)
    if phi1 is None:
        phi1 = peak_after_first_zero(phi, fs)
    if not np.isfinite(phi1) or phi1 <= 0.1:
        return TauE(first_below(phi, fs), 0.0, 0.0)
    lg = 10 * np.log10(np.maximum(np.abs(phi), 1e-12))

    best = TauE(np.nan, -np.inf, 0.0)
    for ms in range(3, 11):
        te, r, a, b = _regression(lg, fs, ms / 1000, 9)
        if np.isfinite(r) and r > best.r:
            best = TauE(te, r, ms / 1000, a, b)
    for ms, n_win in ((20, 9), (30, 5), (40, 4), (50, 3)):
        if best.r >= 0.85:
            break
        te, r, a, b = _regression(lg, fs, ms / 1000, n_win)
        if np.isfinite(r) and r > best.r:
            best = TauE(te, r, ms / 1000, a, b)

    if not np.isfinite(best.taue) or best.taue < 0:
        return TauE(first_below(phi, fs), 0.0, 0.0)
    return best


def tau_e_kato(phi, fs, tau1, db_fit=-5.0, tau_max=0.05):
    """tau_e por la "parte inicial" de la ACF, según Kato et al. (2006).

    Fuente: Kato, Hirawa, Kawai, Yano & Ando, J. Temporal Des. Arch. Environ. 6(1), 2006, p. 38 y
    Apéndice C (Fig. C1). Una recta por mínimos cuadrados se ajusta a los picos mayores de
    10log10|phi| que están en múltiplos del período fundamental, entre la amplitud del primer pico
    mayor y esa amplitud menos 5 dB, con tau entre 0 y 50 ms; si todos los picos hasta 50 ms están
    por encima de ese piso, se ajustan todos. tau_e es donde la recta llega a -10 dB. No está en el
    software de Sato (Sato & Wu 2011 lo describe como "método de Kato" y lo compara con el iterativo).

    Decisiones mías al implementarlo: el "primer pico mayor" es el de tau = 0 (0 dB; así se ve en la
    Fig. C1), así que el piso es db_fit dB absolutos y el punto (0, 0 dB) entra al ajuste; el pico de
    cada período es el máximo de phi en k*tau1 +- tau1/2. Devuelve (tau_e [s], n_puntos). Hacen falta
    >= 2 puntos y pendiente negativa; si no, (nan, n).
    """
    phi = np.asarray(phi, float)
    if not np.isfinite(tau1) or tau1 <= 0:
        return np.nan, 0
    per = tau1 * fs
    taus, vals = [0.0], [0.0]
    k = 1
    while True:
        lo = int(round((k - 0.5) * per))
        hi = int(round((k + 0.5) * per)) + 1
        if hi > phi.size or lo < 1:
            break
        j = lo + int(np.argmax(phi[lo:hi]))
        if j / fs > tau_max:
            break
        if phi[j] <= 0 or 10 * np.log10(phi[j]) < db_fit:
            break
        taus.append(j / fs)
        vals.append(10 * np.log10(phi[j]))
        k += 1
    if len(taus) < 2:
        return np.nan, len(taus)
    slope, intercept = np.polyfit(taus, vals, 1)
    if slope >= 0:
        return np.nan, len(taus)
    return (-10 - intercept) / slope, len(taus)


def running_acf_parameters(
    x,
    fs,
    int_s=1.0,
    tmax=0.2,
    step=0.1,
    a_weight=True,
    mintau1=0.0,
    maxtau1=0.02,
    wphi_level=0.5,
    refine=False,
):
    """Pipeline completo: filtro A -> correlograma corrido -> factores en cada cuadro.

    Devuelve un dict de arrays (un valor por cuadro). Tiempos en ms, igual que la planilla
    de Sato: time_s, phi0_db, tau1_ms, phi1, wphi0_ms, taue_ms, taue_R, delta_ms; más taue_kato_ms y
    taue_kato_n (tau_e por el decaimiento inicial, ver tau_e_kato).
    """
    x = np.asarray(x, float)
    if x.ndim == 2:
        x = x[:, 0]
    y = a_weighting(x, fs) if a_weight else x
    cg = running_nacf(y, fs, int_s=int_s, tmax=tmax, step=step)
    n = cg.phi.shape[0]
    out = {k: np.full(n, np.nan) for k in ("phi0_db", "tau1_ms", "phi1", "wphi0_ms", "taue_ms", "taue_R", "delta_ms", "taue_kato_ms", "taue_kato_n")}
    for i in range(n):
        phi = cg.phi[i]
        out["phi0_db"][i] = phi0_db(cg.r0[i])
        t1, p1 = tau1_phi1(phi, fs, mintau1, maxtau1, refine=refine)
        out["tau1_ms"][i] = t1 * 1000
        out["phi1"][i] = p1
        out["wphi0_ms"][i] = wphi0(phi, fs, wphi_level) * 1000
        te = tau_e(phi, fs)
        out["taue_ms"][i] = te.taue * 1000
        out["taue_R"][i] = te.r
        out["delta_ms"][i] = te.delta * 1000
        ta, na = tau_e_kato(phi, fs, t1)
        out["taue_kato_ms"][i] = ta * 1000
        out["taue_kato_n"][i] = na
    out["time_s"] = cg.t
    return out


def wphi0_levels(phi, fs, levels=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)):
    """Ancho de phi(tau) alrededor del origen a varios niveles, en ms.

    Es el bloque "for research purpose" de acffactor2.m: para cada nivel, 2 * (retardo al que phi cae
    por debajo de ese nivel) * 1000. acfGUI.m exporta los niveles 0.1 a 0.4 y 0.6 a 0.9 (el 0.5 es Wphi(0)).
    """
    return np.array([wphi0(phi, fs, lv) * 1000 for lv in levels])
