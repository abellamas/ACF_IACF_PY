"""IACF (correlación cruzada interaural normalizada) y sus factores: IACC, tau_IACC, W_IACC.

Definición (Ando):  phi_lr(tau) = Phi_lr(tau) / sqrt( Phi_ll(0) * Phi_rr(0) )

Convención de signo (la misma que da el código de Sato, verificada con su script):
    tau > 0  <=>  el canal IZQUIERDO está retardado respecto del derecho (la fuente está a la derecha).
    tau < 0  <=>  el canal DERECHO está retardado (la fuente está a la izquierda).
Se calcula como  phi_lr(tau) = sum_n R[n] * L[n + tau]  (normalizada).
"""
import numpy as np
from scipy.fft import irfft, next_fast_len, rfft

from .filters import a_weighting


def frame_iacf(left, right, fs, int_s, max_lag=0.01, remove_mean=True):
    """IACF normalizada de un cuadro para retardos en [-max_lag, +max_lag].

    left/right deben tener al menos N + m + 1 muestras (N = round(int_s*fs), m = round(max_lag*fs)).
    Devuelve (tau [s], phi) con 2m+1 puntos. remove_mean=False: ver frame_nacf.
    """
    n = int(round(int_s * fs))
    m = int(round(max_lag * fs))
    k = m + 1
    L = np.asarray(left[: n + k], float)
    R = np.asarray(right[: n + k], float)
    if L.size < n + k or R.size < n + k:
        raise ValueError("el cuadro es más corto que int + max_lag")
    if remove_mean:
        L = L - L.mean()
        R = R - R.mean()
    nfft = next_fast_len(n + k)
    fl_t, fr_t = rfft(L[:n], nfft), rfft(R[:n], nfft)
    fl, fr = rfft(L, nfft), rfft(R, nfft)
    pos = irfft(np.conj(fr_t) * fl, nfft)[:k]  # sum R[n] L[n+j]    -> tau = +j
    neg = irfft(np.conj(fl_t) * fr, nfft)[:k]  # sum L[n] R[n+j]    -> tau = -j
    nrm = np.sqrt(np.dot(L[:n], L[:n]) * np.dot(R[:n], R[:n]))
    if nrm <= 1e-30:
        return (np.arange(-m, m + 1) / fs), np.full(2 * m + 1, np.nan)
    phi = np.concatenate((neg[:0:-1], pos)) / nrm
    tau = np.arange(-m, m + 1) / fs
    return tau, phi


def direct_iacf(left, right, fs, int_s, max_lag=0.01):
    """Misma cosa con sumas directas (lenta). Sirve para verificar frame_iacf."""
    n = int(round(int_s * fs))
    m = int(round(max_lag * fs))
    L = np.asarray(left[: n + m + 1], float)
    R = np.asarray(right[: n + m + 1], float)
    L, R = L - L.mean(), R - R.mean()
    nrm = np.sqrt(np.dot(L[:n], L[:n]) * np.dot(R[:n], R[:n]))
    phi = []
    for lag in range(-m, m + 1):
        if lag >= 0:
            phi.append(np.dot(R[:n], L[lag : lag + n]))
        else:
            phi.append(np.dot(L[:n], R[-lag : -lag + n]))
    return np.arange(-m, m + 1) / fs, np.array(phi) / nrm


def iacf_factors(tau, phi, max_delay=1e-3, drop=0.1, width_method="interp"):
    """IACC, tau_IACC y W_IACC de una IACF.

    IACC y tau_IACC: máximo de phi dentro de |tau| <= max_delay.
    W_IACC: ancho del pico a (1 - drop)*IACC (drop = 0.1: "ancho al 10 %").
      width_method="interp": interpolación lineal en los cruces (como describe el paper AES 2014).
      width_method="sato":   reproduce el script de Python de Sato (IACF_RMSE_%LSD.py): sin interpolar, distancia entre la
        primera muestra por debajo del umbral a cada lado. Detalles que se replican: (1) la búsqueda del lado derecho
        arranca UNA muestra antes del pico (ccfplot[t1_lim+index-1:]); (2) el "+-2/fs" que suma está en segundos pero el
        eje de retardos está en ms, o sea que es prácticamente 0. Para picos angostos (ruido de banda ancha) el ancho
        sale ~0. OJO: el iacffactor.m original de MATLAB NO tiene el desfase (1); ver "matlab".
      width_method="matlab": reproduce iacffactor.m (MATLAB original): igual que "sato" pero ambas búsquedas arrancan en
        el pico. Para picos angostos da 2 muestras (2/fs) en vez de ~0. Verificado ejecutando el código de Sato en
        MATLAB R2026b (ver docs/validacion_MATLAB.md).
    Devuelve (IACC, tau_IACC [s], W_IACC [s]).
    """
    tau = np.asarray(tau, float)
    phi = np.asarray(phi, float)
    fs = 1.0 / (tau[1] - tau[0])
    win = np.flatnonzero(np.abs(tau) <= max_delay + 0.5 / fs)
    ip = win[0] + int(np.argmax(phi[win]))
    iacc = phi[ip]
    thr = (1 - drop) * iacc

    below_l = np.flatnonzero(phi[:ip] < thr)
    below_r = np.flatnonzero(phi[ip:] < thr)
    if below_l.size == 0 or below_r.size == 0:
        return iacc, tau[ip], np.nan
    il = int(below_l[-1])  # última muestra a la izquierda del pico bajo el umbral
    ir = ip + int(below_r[0])  # primera muestra a la derecha del pico bajo el umbral
    if width_method == "matlab":
        off = 2 / fs / 1000  # idem: "+-2/fs" en segundos sobre un eje en ms (se replica)
        w = abs((tau[ir] - off) - (tau[il] + off))
    elif width_method == "sato":
        off = 2 / fs / 1000  # el script suma 2/fs a un eje en ms: efecto despreciable (se replica)
        irs = ip - 1 + int(np.flatnonzero(phi[ip - 1 :] < thr)[0])  # el lado derecho arranca una muestra antes del pico
        w = abs((tau[irs] - off) - (tau[il] + off))
    else:
        t_left = tau[il] + (thr - phi[il]) / (phi[il + 1] - phi[il]) / fs
        t_right = tau[ir - 1] + (phi[ir - 1] - thr) / (phi[ir - 1] - phi[ir]) / fs
        w = t_right - t_left
    return iacc, tau[ip], w


def running_iacf_parameters(
    stereo,
    fs,
    int_s=1.0,
    step=0.1,
    max_delay=1e-3,
    a_weight=True,
    width_method="interp",
):
    """Pipeline completo: filtro A (cada canal) -> IACF por cuadro -> IACC, tau_IACC, W_IACC.

    Devuelve un dict de arrays: time_s, iacc, tau_iacc_ms, wiacc_ms.
    """
    x = np.asarray(stereo, float)
    if x.ndim != 2 or x.shape[1] != 2:
        raise ValueError("se necesita una señal de 2 canales [izquierdo, derecho]")
    if a_weight:
        x = np.column_stack((a_weighting(x[:, 0], fs), a_weighting(x[:, 1], fs)))
    n = int(round(int_s * fs))
    m = int(round(0.01 * fs))
    hop = int(round(step * fs))
    length = n + m + 1
    n_frames = 1 + (len(x) - length) // hop if len(x) >= length else 0
    if n_frames < 1:
        raise ValueError("la señal es más corta que int + 10 ms")
    out = {k: np.empty(n_frames) for k in ("iacc", "tau_iacc_ms", "wiacc_ms")}
    for i in range(n_frames):
        s = i * hop
        tau, phi = frame_iacf(x[s : s + length, 0], x[s : s + length, 1], fs, int_s)
        iacc, t, w = iacf_factors(tau, phi, max_delay, width_method=width_method)
        out["iacc"][i], out["tau_iacc_ms"][i], out["wiacc_ms"][i] = iacc, t * 1000, w * 1000
    out["time_s"] = np.arange(n_frames) * hop / fs
    return out


# --- métricas adicionales del script IACF_RMSE_%LSD.py de Sato --------------------------------

def rmse(left, right):
    """Raíz del error cuadrático medio entre los dos canales (requiere canales sincronizados)."""
    d = np.asarray(left, float) - np.asarray(right, float)
    return float(np.sqrt(np.mean(d**2)))


def lsd_percent(left, right, eps=1e-12):
    """%LSD (Marzik et al. 2021 según el script de Sato): sum|log|L| - log|R|| / sum|log|L|| * 100,
    sobre la primera mitad del espectro."""
    sl = np.abs(np.fft.fft(left))
    sr = np.abs(np.fft.fft(right))
    h = len(left) // 2
    ll, lr = np.log10(sl[:h] + eps), np.log10(sr[:h] + eps)
    return float(np.sum(np.abs(ll - lr)) / np.sum(np.abs(ll)) * 100)
