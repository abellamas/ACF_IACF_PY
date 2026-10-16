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

    Interpolación lineal entre las dos muestras que rodean el cruce (Sato usa PCHIP en
    MATLAB y lineal en Python).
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


def regression_points(lg, fs, delta, n_win):
    """Máximos locales de lg = 10log10|phi| en ventanas de ancho delta.

    Ventanas [i*delta, (i+1)*delta) para i = 1..n_win (la primera, [0, delta), se omite
    como en Sato). Devuelve (taus [s], valores [dB]).
    """
    taus, vals = [], []
    for i in range(1, n_win + 1):
        lo = int(round(i * delta * fs))
        hi = int(round((i + 1) * delta * fs))
        if hi > lg.size or hi <= lo:
            break
        j = lo + int(np.argmax(lg[lo:hi]))
        taus.append(j / fs)
        vals.append(lg[j])
    return np.array(taus), np.array(vals)


def _regression(lg, fs, delta, n_win):
    """Recta de regresión por los máximos locales, extrapolada hasta -10 dB. Devuelve (taue [s], R)."""
    taus, vals = regression_points(lg, fs, delta, n_win)
    if len(taus) < 3:
        return np.nan, np.nan
    slope, intercept = np.polyfit(taus, vals, 1)
    r = -np.corrcoef(taus, vals)[0, 1]
    taue = (-10 - intercept) / slope if slope != 0 else np.nan
    return taue, r


def _first_below(phi, fs, level=0.1):
    idx = np.flatnonzero(phi < level)
    return idx[0] / fs if idx.size else np.nan


def tau_e(phi, fs, phi1):
    """tau_e por el método iterativo de Sato & Wu (2011).

    1. Se prueban Delta = 3..10 ms (9 máximos locales) y se elige el de mayor R.
    2. Si R < 0.85, se prueban Delta = 20, 30, 40 y 50 ms (9, 5, 4 y 3 máximos), quedándose
       con el de mayor R.
    3. Si phi1 <= 0.1, o tau_e < 0, o no se pudo calcular, se toma como tau_e el primer
       retardo en que phi < 0.1 (Delta = 0, R = 0).
    """
    phi = np.asarray(phi, float)
    if not np.isfinite(phi1) or phi1 <= 0.1:
        return TauE(_first_below(phi, fs), 0.0, 0.0)
    lg = 10 * np.log10(np.maximum(np.abs(phi), 1e-12))

    best = TauE(np.nan, -np.inf, 0.0)
    for ms in range(3, 11):
        te, r = _regression(lg, fs, ms / 1000, 9)
        if np.isfinite(r) and r > best.r:
            best = TauE(te, r, ms / 1000)
    for ms, n_win in ((20, 9), (30, 5), (40, 4), (50, 3)):
        if best.r >= 0.85:
            break
        te, r = _regression(lg, fs, ms / 1000, n_win)
        if np.isfinite(r) and r > best.r:
            best = TauE(te, r, ms / 1000)

    if not np.isfinite(best.taue) or best.taue < 0:
        return TauE(_first_below(phi, fs), 0.0, 0.0)
    return best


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
    de Sato: time_s, phi0_db, tau1_ms, phi1, wphi0_ms, taue_ms, taue_R, delta_ms.
    """
    x = np.asarray(x, float)
    if x.ndim == 2:
        x = x[:, 0]
    y = a_weighting(x, fs) if a_weight else x
    cg = running_nacf(y, fs, int_s=int_s, tmax=tmax, step=step)
    n = cg.phi.shape[0]
    out = {k: np.full(n, np.nan) for k in ("phi0_db", "tau1_ms", "phi1", "wphi0_ms", "taue_ms", "taue_R", "delta_ms")}
    for i in range(n):
        phi = cg.phi[i]
        out["phi0_db"][i] = phi0_db(cg.r0[i])
        t1, p1 = tau1_phi1(phi, fs, mintau1, maxtau1, refine=refine)
        out["tau1_ms"][i] = t1 * 1000
        out["phi1"][i] = p1
        out["wphi0_ms"][i] = wphi0(phi, fs, wphi_level) * 1000
        te = tau_e(phi, fs, p1)
        out["taue_ms"][i] = te.taue * 1000
        out["taue_R"][i] = te.r
        out["delta_ms"][i] = te.delta * 1000
    out["time_s"] = cg.t
    return out
