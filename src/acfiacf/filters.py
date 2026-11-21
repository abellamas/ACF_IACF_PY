"""Ponderaciones A y C (IEC 61672) como filtros digitales.

Misma definición analógica que usa Sato (adsgn.m): ceros en s=0 (x4) y polos en
f1, f1, f4, f4, f2, f3, con la ganancia que da 0 dB a 1 kHz. Se pasa a digital con la
transformada bilineal, pero en forma de secciones de segundo orden (SOS), que es
numéricamente más estable que el par (B, A) a frecuencias de muestreo altas.
"""
import numpy as np
from scipy.signal import bilinear_zpk, sosfilt, sosfreqz, zpk2sos

F1, F2, F3, F4 = 20.598997, 107.65265, 737.86223, 12194.217
A1000 = 1.9997  # dB: corrección para que la ganancia sea 0 dB a 1 kHz
C1000 = 0.0619  # dB: lo mismo para la ponderación C


def a_weighting_sos(fs):
    """Secciones SOS del filtro de ponderación A para la frecuencia de muestreo fs."""
    z = np.zeros(4)
    p = -2 * np.pi * np.array([F1, F1, F4, F4, F2, F3])
    k = (2 * np.pi * F4) ** 2 * 10 ** (A1000 / 20)
    zd, pd, kd = bilinear_zpk(z, p, k, fs)
    return zpk2sos(zd, pd, kd)


def a_weighting(x, fs):
    """Aplica la ponderación A a x (a lo largo del eje 0)."""
    return sosfilt(a_weighting_sos(fs), x, axis=0)


def c_weighting_sos(fs):
    """Secciones SOS del filtro de ponderación C: ceros en s=0 (x2) y polos en f1, f1, f4, f4, con 0 dB a 1 kHz."""
    z = np.zeros(2)
    p = -2 * np.pi * np.array([F1, F1, F4, F4])
    k = (2 * np.pi * F4) ** 2 * 10 ** (C1000 / 20)
    zd, pd, kd = bilinear_zpk(z, p, k, fs)
    return zpk2sos(zd, pd, kd)


def c_weighting(x, fs):
    """Aplica la ponderación C a x (a lo largo del eje 0)."""
    return sosfilt(c_weighting_sos(fs), x, axis=0)


def apply_weighting(x, fs, weighting):
    """Ponderación "A", "C" o "Z" (sin filtrar, una copia)."""
    if weighting == "A":
        return a_weighting(x, fs)
    if weighting == "C":
        return c_weighting(x, fs)
    return np.array(x, dtype=float)


def a_weighting_response_db(freqs, fs):
    """Respuesta en magnitud [dB] del filtro digital en las frecuencias dadas [Hz]."""
    _, h = sosfreqz(a_weighting_sos(fs), worN=np.asarray(freqs, float), fs=fs)
    return 20 * np.log10(np.abs(h))
