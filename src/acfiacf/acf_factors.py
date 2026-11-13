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


def regression_points(lg, fs, delta, n_win, skip_first=True, floor_db=None):
    """Máximos locales de lg = 10log10|phi| en ventanas de ancho delta.

    Ventanas [i*delta, (i+1)*delta) para i = 1..n_win (la primera, [0, delta), se omite
    como en Sato). Los límites se truncan con floor, igual que regpoints.m (con round, algún
    máximo del borde cambiaba de ventana). Devuelve (taus [s], valores [dB]).

    skip_first=False agrega la primera ventana, [0, delta). Su máximo es siempre el origen (tau = 0, 0 dB),
    porque phi(0) = 1 es el máximo de la ACF normalizada. Sato y Wu (2011, p. 434) la omiten porque algunos
    cuadros tienen un pico prominente en tau = 0; Ando (1998, p. 12) y Soeta (2015, p. 56) ajustan desde el origen.

    floor_db: los tres primeros máximos (ventanas 1 a 3) entran siempre; los siguientes sólo si superan floor_db. Es la
    regla de Sato y Wu (2011, p. 435, paso 3) para Delta >= 20 ms, con floor_db = 10log10(phi(tau1)) - 5 dB.
    """
    taus, vals = [], []
    for i in range(1 if skip_first else 0, n_win + 1):
        lo = int(np.floor(i * delta * fs))
        hi = int(np.floor((i + 1) * delta * fs))
        if hi > lg.size or hi <= lo:
            break
        j = lo + int(np.argmax(lg[lo:hi]))
        if floor_db is not None and i > 3 and not lg[j] > floor_db:
            continue
        taus.append(j / fs)
        vals.append(lg[j])
    return np.array(taus), np.array(vals)


SATO_DELTAS = tuple(range(3, 11))  # Delta [ms] del paso 1 de Sato y Wu (2011) y calculatetaue.m
FINE_DELTAS = (0.5, *range(1, 11))  # variante propia (no está en Sato): empieza en 0,5 ms para las ACF que caen muy rápido (ponderación A)
LONG_DELTAS = ((20, 9), (30, 5), (40, 4), (50, 3))  # Delta [ms] y ventanas que usa el método iterativo cuando R < 0,85


def paper_floor(phi, fs):
    """Límite de Sato y Wu (2011, p. 435) para Delta >= 20 ms: la amplitud en tau1 (kato_tau1) menos 5 dB [dB]."""
    _, p1 = kato_tau1(phi, fs)
    return 10 * np.log10(p1) - KATO_DB if np.isfinite(p1) and p1 > 0 else None


def sato_points(lg, fs, delta, skip_first=True, floor_db=None):
    """Los máximos que usa tau_e para un Delta [s] dado: 9 ventanas hasta 10 ms y las de LONG_DELTAS para 20 a 50 ms.
    floor_db (ver paper_floor) sólo se aplica con Delta >= 20 ms."""
    n_win = dict(LONG_DELTAS).get(int(round(delta * 1000)), 9)
    return regression_points(lg, fs, delta, n_win, skip_first, floor_db if delta >= 0.0195 else None)


def _regression(lg, fs, delta, n_win, skip_first=True, floor_db=None):
    """Recta de regresión por los máximos locales, extrapolada hasta -10 dB.
    Devuelve (taue [s], R, pendiente, ordenada, punto más bajo [dB])."""
    taus, vals = regression_points(lg, fs, delta, n_win, skip_first, floor_db)
    if len(taus) < 3:
        return np.nan, np.nan, np.nan, np.nan, np.nan
    slope, intercept = np.polyfit(taus, vals, 1)
    r = -np.corrcoef(taus, vals)[0, 1]
    taue = (-10 - intercept) / slope if slope != 0 else np.nan
    return taue, r, slope, intercept, float(np.min(vals))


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


def tau_e(phi, fs, phi1=None, skip_first=True, paper_filter=False, deltas_ms=SATO_DELTAS, reach_db=None):
    """tau_e por el método iterativo de Sato & Wu (2011), como calculatetaue.m.

    1. Se prueban Delta = 3..10 ms (9 máximos locales) y se elige el de mayor R.
    2. Si R < 0.85, se prueban Delta = 20, 30, 40 y 50 ms (9, 5, 4 y 3 máximos), quedándose
       con el de mayor R.
    3. Si el máximo de phi después del primer cruce por cero es <= 0.1, o tau_e < 0, o no se pudo calcular, se toma
       como tau_e el primer retardo en que phi < 0.1 (Delta = 0, R = 0). Esos cuadros no son un error: la correlación ya
       quedó bajo 0.1 y el retardo de la caída es la definición directa de tau_e (el percentil 10 de la envolvente).

    phi1=None usa ese máximo, como MATLAB. Pasar un valor (por ejemplo el phi1 de tau1_phi1) cambia cuándo se hace regresión.
    skip_first=True omite la primera ventana de cada Delta, como Sato; con False entra también el origen (ver
    regression_points). Con False ya no es el método publicado ni el validado contra MATLAB.
    paper_filter=True aplica la regla del paper que calculatetaue.m no tiene: con Delta >= 20 ms, después de los tres
    primeros picos sólo entran los que superan phi(tau1) - 5 dB (Sato y Wu 2011, p. 435, paso 3; ver paper_floor).
    deltas_ms: los Delta del paso 1 (9 ventanas cada uno). SATO_DELTAS es el método publicado; FINE_DELTAS es la variante propia.
    reach_db: un Delta cuenta sólo si su punto más bajo llega a reach_db o más abajo (por ejemplo -5 dB, el tramo inicial de
    Ando 1998 y Soeta 2015), así una recta de puntos muy pegados cerca de 0 dB no gana por tener R alto. Si ningún Delta lo
    cumple, se usa el de mayor R como sin la condición. Variante propia, junto con FINE_DELTAS.
    """
    phi = np.asarray(phi, float)
    if phi1 is None:
        phi1 = peak_after_first_zero(phi, fs)
    if not np.isfinite(phi1) or phi1 <= 0.1:
        return TauE(first_below(phi, fs), 0.0, 0.0)
    lg = 10 * np.log10(np.maximum(np.abs(phi), 1e-12))

    floor_db = paper_floor(phi, fs) if paper_filter else None
    best = any_best = TauE(np.nan, -np.inf, 0.0)

    def consider(ms, n_win, floor):
        nonlocal best, any_best
        te, r, a, b, low = _regression(lg, fs, ms / 1000, n_win, skip_first, floor)
        if not np.isfinite(r):
            return
        if r > any_best.r:
            any_best = TauE(te, r, ms / 1000, a, b)
        if r > best.r and (reach_db is None or low <= reach_db):
            best = TauE(te, r, ms / 1000, a, b)

    for ms in deltas_ms:
        consider(ms, 9, None)
    for ms, n_win in LONG_DELTAS:
        if best.r >= 0.85:
            break
        consider(ms, n_win, floor_db)
    if not np.isfinite(best.taue):
        best = any_best

    if not np.isfinite(best.taue) or best.taue < 0:
        return TauE(first_below(phi, fs), 0.0, 0.0)
    return best


KATO_TAU1_MAX = 0.03  # τ1 del método de Kato: pico mayor entre el primer cruce por cero y 30 ms (Sato y Wu 2011, p. 435)
KATO_TAU_MAX = 0.1  # picos hasta 100 ms (Sato y Wu 2011, p. 435; Kato et al. 2006 usaban 50 ms)
KATO_DB = 5.0  # picos entre φ1 y φ1 − 5 dB (Kato et al. 2006, p. 38; Sato y Wu 2011, p. 435)


def kato_tau1(phi, fs, maxtau=KATO_TAU1_MAX):
    """Período fundamental del método de Kato: retardo del pico máximo entre el primer cruce por cero y maxtau, sin
    ponderar (Sato y Wu 2011, p. 435). No es el τ1 de tau1_phi1, que pondera con exp(−τ/10 ms). (τ1 [s], φ1)."""
    phi = np.asarray(phi, float)
    neg = np.flatnonzero(phi < 0)
    hi = min(int(maxtau * fs), phi.size - 1)
    if neg.size == 0 or hi <= neg[0]:
        return np.nan, np.nan
    j = int(neg[0]) + int(np.argmax(phi[neg[0]:hi]))
    return j / fs, phi[j]


def kato_points(phi, fs, tau1=None, db_range=KATO_DB, tau_max=KATO_TAU_MAX):
    """Los picos que ajusta tau_e_kato. (taus [s], valores [dB]).

    Picos mayores en múltiplos del período fundamental τ1 (el máximo de φ en k·τ1 ± τ1/2), desde el primer pico mayor
    (k = 1, amplitud φ1) mientras estén entre φ1 y φ1 − db_range dB y no pasen de tau_max. Si todos los picos hasta
    tau_max superan ese límite, entran todos. El origen no entra. tau1=None lo calcula con kato_tau1."""
    phi = np.asarray(phi, float)
    if tau1 is None:
        tau1, _ = kato_tau1(phi, fs)
    if not np.isfinite(tau1) or tau1 <= 0:
        return np.array([]), np.array([])
    per = tau1 * fs
    taus, vals = [], []
    floor = None
    k = 1
    while True:
        lo = max(int(round((k - 0.5) * per)), 1)
        hi = int(round((k + 0.5) * per)) + 1
        if hi > phi.size:
            break
        j = lo + int(np.argmax(phi[lo:hi]))
        if j / fs > tau_max or phi[j] <= 0:
            break
        v = 10 * np.log10(phi[j])
        if floor is None:
            floor = v - db_range  # el límite de abajo se mide desde el primer pico mayor, no desde 0 dB
        elif v < floor:
            break
        taus.append(j / fs)
        vals.append(v)
        k += 1
    return np.array(taus), np.array(vals)


def tau_e_kato(phi, fs, tau1=None, db_range=KATO_DB, tau_max=KATO_TAU_MAX, return_r=False):
    """tau_e por el método de Kato, tal como lo describen Kato et al. (2006, p. 38) y Sato y Wu (2011, p. 434-435).

    Recta por mínimos cuadrados a los picos de 10log10|φ| en múltiplos del período fundamental, entre la amplitud del
    primer pico mayor (φ1) y φ1 − 5 dB (ver kato_points); tau_e es donde la recta llega a −10 dB. τ1 hasta 30 ms y picos
    hasta 100 ms, como Sato y Wu. Kato no dice cómo obtiene el período fundamental y usaba 50 ms.

    Decisión mía: el pico de cada período es el máximo de φ en k·τ1 ± τ1/2. Hacen falta >= 2 puntos y pendiente
    negativa; si no, nan. Devuelve (tau_e [s], n_puntos), o (tau_e, n_puntos, R) con return_r, con R = −r como en
    Sato y Wu. Con dos puntos R vale 1 siempre (Sato y Wu lo advierten en la p. 435).
    """
    def out(te, n, r=np.nan):
        return (te, n, r) if return_r else (te, n)

    taus, vals = kato_points(phi, fs, tau1, db_range, tau_max)
    if len(taus) < 2:
        return out(np.nan, len(taus))
    slope, intercept = np.polyfit(taus, vals, 1)
    if slope >= 0:
        return out(np.nan, len(taus))
    return out((-10 - intercept) / slope, len(taus), -np.corrcoef(taus, vals)[0, 1])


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
        ta, na = tau_e_kato(phi, fs)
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
