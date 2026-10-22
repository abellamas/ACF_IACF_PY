"""Centroide espectral de un cuadro, igual que spcentroid.m de Sato.

spcentroid.m toma el cuadro filtrado (int + tmax), le resta la media, se queda con los primeros
int segundos y calcula el centroide con pwelch en sus valores por defecto:

    y = sum(f(2:end) .* Pxx(2:end)) / sum(Pxx(2:end))

El centroide es el cociente entre dos sumas de la misma densidad espectral, así que no depende de la escala
de pwelch. Los valores por defecto de pwelch son ventana de Hamming de largo fix(N/4.5) (ocho segmentos con
50 % de solapamiento), nfft = max(256, 2^nextpow2(largo)) y sin quitar tendencia.
"""
import numpy as np
from scipy.signal import welch


def spectral_centroid(frame, fs, int_s):
    """Centroide espectral [Hz] de un cuadro (se descarta el bin de 0 Hz, como en MATLAB).

    frame: cuadro ya filtrado (por ejemplo con ponderación A), de al menos int_s*fs muestras.
    """
    n = int(round(int_s * fs))
    x = np.asarray(frame[:n], dtype=float)
    if x.size < n:
        raise ValueError("el cuadro es más corto que int_s")
    x = x - x.mean()
    seg = int(x.size / 4.5)
    nfft = max(256, 2 ** int(np.ceil(np.log2(seg))))
    f, pxx = welch(x, fs=fs, window="hamming", nperseg=seg, noverlap=seg // 2, nfft=nfft, detrend=False)
    f, pxx = f[1:], pxx[1:]
    return float(np.sum(f * pxx) / np.sum(pxx))
