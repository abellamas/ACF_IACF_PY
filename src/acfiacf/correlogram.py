"""ACF normalizada y correlograma corrido (r-ACF), según Ando / Sato.

Definición (Sato & Wu 2011, ec. 1 y 2), para una ventana rectangular de duración 2T:

ACF (Función de autocorrelación sin normalizar):

    Phi(tau; t, T) = 1/(2T) * integral_0^{2T} p(s) p(s+tau) ds

NACF (Función de autocorrelación normalizada)    
    phi(tau; t, T) = Phi(tau; t, T) / sqrt( Phi(0; t, T) * Phi(0; t+tau, T) )

Acá todo se hace con sumas (sin el factor 1/2T, que se simplifica en el cociente).
Phi(0; t+tau, T) es la energía de la señal en la ventana *desplazada* tau.
"""
from dataclasses import dataclass

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft


def frame_nacf(frame, fs, int_s, tmax, remove_mean=True):
    """ACF normalizada de un cuadro, por FFT (teorema de Wiener-Khinchin).

    `frame` debe tener al menos N + K muestras, con N = round(int_s*fs) y K = round(tmax*fs).
    Devuelve (phi, r0): phi con K valores (retardos 0..K-1 muestras) y r0 = Phi(0) sin
    el factor 1/2T (suma de cuadrados en la ventana de integración).
    remove_mean=True resta la media del cuadro, como Sato. Con False se usa la señal tal cual,
    para cuando la media ya se restó una sola vez a toda la señal.
    """
    n = int(round(int_s * fs)) # Muestras de la ventana
    k = int(round(tmax * fs)) # Muestras de retardo máximo
    x = np.asarray(frame[: n + k], dtype=float)
    if x.size < n + k:
        raise ValueError("el cuadro es más corto que int + tmax")
    if remove_mean:
        x = x - x.mean()

    nfft = next_fast_len(n + k)
    a = rfft(x[:n], nfft)  # copia truncada a la ventana de integración
    b = rfft(x, nfft)  # copia completa (ventana + retardo máximo)
    r = irfft(np.conj(a) * b, nfft)[:k]  # r[j] = sum_n x[n] x[n+j], n < N

    c = np.concatenate(([0.0], np.cumsum(x**2)))
    e = c[n : n + k] - c[:k]  # e[j] = sum_{n<N} x[n+j]^2  (= Phi(0; t+tau))
    r0 = r[0]
    if not np.isfinite(r0) or r0 <= 1e-30:
        return np.full(k, np.nan), 0.0
    return r / np.sqrt(r0 * e), r0


def direct_nacf(frame, fs, int_s, tmax):
    """Lo mismo que frame_nacf pero con la definición directa (lenta). Sirve para verificar."""
    n = int(round(int_s * fs))
    k = int(round(tmax * fs))
    x = np.asarray(frame[: n + k], dtype=float)
    x = x - x.mean()
    r = np.array([np.dot(x[:n], x[j : j + n]) for j in range(k)])
    e = np.array([np.dot(x[j : j + n], x[j : j + n]) for j in range(k)])
    return r / np.sqrt(r[0] * e), r[0]


@dataclass
class RunningACF:
    """Resultado del correlograma corrido."""

    t: np.ndarray  # instante de inicio de cada cuadro [s], forma (n_frames,)
    tau: np.ndarray  # retardos [s], forma (K,)
    phi: np.ndarray  # ACF normalizada, forma (n_frames, K)
    r0: np.ndarray  # Phi(0) (suma de cuadrados), forma (n_frames,)
    fs: float


def running_nacf(x, fs, int_s=1.0, tmax=0.2, step=0.1):
    """Correlograma corrido: un cuadro de duración int_s + tmax cada `step` segundos.

    Solo se usan cuadros completos (igual que ACF.py de Sato).
    """
    x = np.asarray(x, dtype=float)
    n = int(round(int_s * fs))
    k = int(round(tmax * fs))
    hop = int(round(step * fs))
    length = n + k
    n_frames = 1 + (len(x) - length) // hop if len(x) >= length else 0
    if n_frames < 1:
        raise ValueError("la señal es más corta que int + tmax")
    phi = np.empty((n_frames, k))
    r0 = np.empty(n_frames)
    for i in range(n_frames):
        start = i * hop
        phi[i], r0[i] = frame_nacf(x[start : start + length], fs, int_s, tmax)
    t = np.arange(n_frames) * hop / fs
    tau = np.arange(k) / fs
    return RunningACF(t=t, tau=tau, phi=phi, r0=r0, fs=fs)
