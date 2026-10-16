"""Estímulos de prueba con propiedades de correlación conocidas.

Todas las funciones devuelven señales mono float64 en [-1, 1] aprox. (salvo las binaurales,
que devuelven un array (n, 2) = [izquierdo, derecho]). El ruido es reproducible con `seed`.
"""
from pathlib import Path

import numpy as np
from scipy.io import wavfile


def _t(dur, fs):
    return np.arange(int(round(dur * fs))) / fs


def _rng(seed):
    return np.random.default_rng(seed)


def _normalize(x, peak=0.5):
    return peak * x / np.max(np.abs(x))


def sine(f, dur, fs, amp=0.5):
    """Tono puro. ACF = cos(2 pi f tau)."""
    return amp * np.sin(2 * np.pi * f * _t(dur, fs))


def complex_tone(f0, harmonics, dur, fs, amp=0.5):
    """Suma de armónicos de f0 (con los números de armónico dados; p.ej. 3..8 = fundamental ausente)."""
    t = _t(dur, fs)
    x = sum(np.sin(2 * np.pi * n * f0 * t + 0.7 * n) for n in harmonics)
    return _normalize(x, amp)


def white_noise(dur, fs, seed=0, amp=0.5):
    return _normalize(_rng(seed).standard_normal(int(round(dur * fs))), amp)


def _brickwall_noise(dur, fs, f_lo, f_hi, seed):
    """Ruido gaussiano con espectro rectangular exacto entre f_lo y f_hi (filtrado en frecuencia)."""
    n = int(round(dur * fs))
    spec = np.fft.rfft(_rng(seed).standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / fs)
    spec[(f < f_lo) | (f > f_hi)] = 0
    return np.fft.irfft(spec, n)


def lowpass_noise(fc, dur, fs, seed=0, amp=0.5):
    """Ruido pasa-bajos ideal. ACF = sin(2 pi fc tau) / (2 pi fc tau)."""
    return _normalize(_brickwall_noise(dur, fs, 0, fc, seed), amp)


def bandpass_noise(f0, bw, dur, fs, seed=0, amp=0.5):
    """Ruido pasa-banda ideal de ancho bw centrado en f0. ACF = sinc(bw tau) cos(2 pi f0 tau)."""
    return _normalize(_brickwall_noise(dur, fs, f0 - bw / 2, f0 + bw / 2, seed), amp)


def ar1_noise(a, dur, fs, seed=0, amp=0.5):
    """Ruido blanco filtrado por un polo (x[n] = a x[n-1] + w[n]). ACF = a^|k| (decaimiento exponencial)."""
    from scipy.signal import lfilter

    w = _rng(seed).standard_normal(int(round(dur * fs)))
    return _normalize(lfilter([1.0], [1.0, -a], w), amp)


def ar1_coeff_for_taue(taue, fs):
    """Coeficiente `a` tal que la ACF a^k vale 0.1 (-10 dB) justo en tau = taue."""
    return 10 ** (-1.0 / (taue * fs))


def resonator_coeffs(f0, taue, fs):
    """Polos r e^{±j theta} de un resonador cuya envolvente de ACF vale 0.1 (-10 dB) en `taue`."""
    r = 10 ** (-1.0 / (taue * fs))
    th = 2 * np.pi * f0 / fs
    return np.array([1.0, -2 * r * np.cos(th), r**2]), r, th


def resonator_noise(f0, taue, dur, fs, seed=0, amp=0.5):
    """Ruido blanco por un resonador de 2 polos: ACF oscilante (f0) con envolvente exponencial (taue)."""
    from scipy.signal import lfilter

    a, _, _ = resonator_coeffs(f0, taue, fs)
    w = _rng(seed).standard_normal(int(round(dur * fs)))
    return _normalize(lfilter([1.0], a, w), amp)


def rippled_noise(delay, gain, dur, fs, seed=0, amp=0.5):
    """Ruido + una copia retardada: x[n] = w[n] + gain*w[n-D]. Pico de ACF en D con phi = gain/(1+gain^2)."""
    d = int(round(delay * fs))
    w = _rng(seed).standard_normal(int(round(dur * fs)) + d)
    x = w[d:] + gain * w[:-d]
    return _normalize(x, amp)


def pulse_train(period, dur, fs, amp=0.5):
    """Tren de impulsos con el período dado. ACF con picos de altura ~1 en múltiplos del período."""
    x = np.zeros(int(round(dur * fs)))
    x[:: int(round(period * fs))] = amp
    return x


# --- binaurales -----------------------------------------------------------------------------

def interaural_delay(x, delay, fs):
    """Estéreo a partir de una señal mono con un retardo interaural.

    delay > 0: el canal DERECHO está retardado (R[n] = L[n - d]); la fuente está del lado izquierdo.
    delay < 0: el canal IZQUIERDO está retardado; la fuente está del lado derecho.
    """
    d = int(round(abs(delay) * fs))
    if d == 0:
        return np.column_stack((x, x))
    leading, lagging = x[d:], x[:-d]
    return np.column_stack((leading, lagging)) if delay > 0 else np.column_stack((lagging, leading))


def binaural_independent_noise(dur, fs, seed=0, amp=0.5):
    """Dos ruidos independientes (IACC ~ 0)."""
    return np.column_stack((white_noise(dur, fs, seed, amp), white_noise(dur, fs, seed + 1000, amp)))


def binaural_partial_noise(rho, dur, fs, seed=0, amp=0.5):
    """Ruidos con correlación interaural rho: L = a + b, R = a + c con a común y b, c independientes."""
    n = int(round(dur * fs))
    r = _rng(seed)
    common, nl, nr = r.standard_normal((3, n))
    mix = np.sqrt(rho)
    other = np.sqrt(1 - rho)
    left = mix * common + other * nl
    right = mix * common + other * nr
    return _normalize(np.column_stack((left, right)), amp)


def save_wav(path, x, fs):
    """Guarda float [-1,1] como WAV de 16 bits."""
    x = np.asarray(x)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, int(fs), np.round(np.clip(x, -1, 1) * 32767).astype(np.int16))
    return path
