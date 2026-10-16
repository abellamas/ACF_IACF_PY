"""Valores teóricos de los factores para los estímulos de `stimuli.py`.

Cada función devuelve el valor esperado en segundos (o adimensional). Sirven de "verdad de
referencia" para validar la implementación sin necesidad de MATLAB.
"""
import numpy as np
from scipy.optimize import brentq


def _sinc_x(level):
    """x > 0 tal que sin(x)/x = level (0 < level < 1)."""
    return brentq(lambda x: np.sin(x) / x - level, 1e-6, np.pi)


# --- ACF -----------------------------------------------------------------------------------

def sine_tau1(f):
    return 1.0 / f


def sine_wphi0(f):
    """cos(2 pi f tau) = 0.5  ->  tau = 1/(6 f)  ->  W = 1/(3 f)."""
    return 1.0 / (3.0 * f)


def lowpass_wphi0(fc):
    """sinc(2 fc tau) = 0.5 con sin(x)/x = 0.5, x = 2 pi fc tau  ->  W = 2 x / (2 pi fc)."""
    return 2 * _sinc_x(0.5) / (2 * np.pi * fc)


def bandpass_phi1(f0, bw):
    """phi1 ~ sinc(bw * tau1) con tau1 ~ 1/f0 (aproximación válida si bw << f0)."""
    x = np.pi * bw / f0
    return np.sin(x) / x


def rippled_phi1(gain):
    return gain / (1.0 + gain**2)


def ar1_taue(a, fs):
    """a^k = 0.1  ->  k = ln(0.1)/ln(a)."""
    return np.log(0.1) / np.log(a) / fs


def resonator_acf(f0, taue, fs, n_lags):
    """ACF normalizada EXACTA (sin ruido de estimación) del resonador de stimuli.resonator_noise,
    calculada como autocorrelación de su respuesta al impulso."""
    from scipy.signal import lfilter

    from .stimuli import resonator_coeffs

    a, _, _ = resonator_coeffs(f0, taue, fs)
    m = int(fs * taue * 12) + n_lags
    h = lfilter([1.0], a, np.r_[1.0, np.zeros(m - 1)])
    nfft = 1 << int(np.ceil(np.log2(2 * m)))
    spec = np.abs(np.fft.rfft(h, nfft)) ** 2
    acf = np.fft.irfft(spec, nfft)[:n_lags]
    return acf / acf[0]


def resonator_taue_envelope(f0, taue, fs):
    """Retardo en que la envolvente analítica r^k / sin(psi) de la ACF del resonador cruza -10 dB.

    phi(k) = r^k sin(k theta + psi) / sin(psi),  tan(psi) = (1+r^2)/(1-r^2) * tan(theta).
    """
    from .stimuli import resonator_coeffs

    _, r, th = resonator_coeffs(f0, taue, fs)
    psi = np.arctan2((1 + r**2) / (1 - r**2) * np.sin(th), np.cos(th))
    return np.log(0.1 * np.sin(psi)) / np.log(r) / fs


# --- IACF ----------------------------------------------------------------------------------

def lowpass_wiacc(fc, drop=0.1):
    """Ancho a (1-drop)*IACC del pico de sinc(2 fc tau): W = 2 x/(2 pi fc) con sin(x)/x = 1-drop."""
    return 2 * _sinc_x(1.0 - drop) / (2 * np.pi * fc)


def sine_wiacc(f, drop=0.1):
    """cos(2 pi f (tau - d)) = 1-drop  ->  W = 2 acos(1-drop) / (2 pi f)."""
    return 2 * np.arccos(1.0 - drop) / (2 * np.pi * f)
