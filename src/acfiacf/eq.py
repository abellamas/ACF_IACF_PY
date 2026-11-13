"""Ecualización de los micrófonos DPA 4060: un solo filtro FIR de fase mínima para los dos canales.

Sigue lo decidido el 17/10/2026: se promedian en dB las dos curvas medidas con Smaart (contra un Earthworks M50), se
normalizan a 0 dB en 1 kHz, se corrige desde 500 Hz hacia arriba sin cortar los agudos y con un tope de 12 dB. La fase
mínima se obtiene por el cepstrum real.

Es una reimplementación: el script original (`codigos/EQ_DPA/eq_dpa.py`) está en otra PC y no se comparó con él.

El mismo filtro se aplica a los dos oídos, así que no agrega diferencia interaural (la IACF no cambia por el retardo).
Vale 0 dB en 1 kHz, así que la calibración con el tono de 94 dB sigue valiendo después de ecualizar.
"""
import sys
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve

# en el .exe (PyInstaller) los datos van dentro del ejecutable, en sys._MEIPASS
_BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
CURVES_DIR = _BASE / "data" / "dpa4060"


def load_curves(folder=CURVES_DIR):
    """Lee las curvas de Smaart (.txt). Devuelve (frecuencias [Hz], magnitud promedio en dB)."""
    files = sorted(Path(folder).glob("*.txt"))
    if not files:
        raise FileNotFoundError(f"no hay curvas de los micrófonos en {folder}")
    curves = [np.loadtxt(f, skiprows=2, usecols=(0, 1), encoding="latin1") for f in files]
    freqs = curves[0][:, 0]
    if any(c.shape != curves[0].shape or not np.allclose(c[:, 0], freqs) for c in curves):
        raise ValueError("las curvas de los micrófonos no tienen las mismas frecuencias")
    return freqs, np.mean([c[:, 1] for c in curves], axis=0)


def _smooth_octave(freqs, db, fraction=6):
    """Suavizado en fracción de octava: quita el rizado de la medición sin mover la tendencia."""
    out = np.empty_like(db)
    ratio = 2 ** (0.5 / fraction)
    for i, f in enumerate(freqs):
        out[i] = db[(freqs >= f / ratio) & (freqs <= f * ratio)].mean()
    return out


def correction_db(f, freqs=None, curve_db=None, f_low=500.0, f_fade=250.0, limit_db=12.0):
    """Corrección [dB] en las frecuencias f: 0 hasta f_fade, transición hasta f_low y -curva (normalizada en 1 kHz) arriba."""
    if freqs is None:
        freqs, curve_db = load_curves()
    smooth = _smooth_octave(freqs, curve_db)
    ref = np.interp(np.log10(1000.0), np.log10(freqs), smooth)
    logf = np.log10(np.maximum(np.asarray(f, float), 1.0))
    c = -(np.interp(logf, np.log10(freqs), smooth) - ref)
    fade = np.clip((logf - np.log10(f_fade)) / (np.log10(f_low) - np.log10(f_fade)), 0.0, 1.0)
    return np.clip(c * 0.5 * (1 - np.cos(np.pi * fade)), -limit_db, limit_db)


def design_fir(fs, n_taps=4096, n_fft=2**16, **kw):
    """FIR de fase mínima con la corrección de correction_db, por el cepstrum real. Devuelve los coeficientes."""
    f = np.fft.rfftfreq(n_fft, 1 / fs)
    log_mag = correction_db(f, **kw) * np.log(10) / 20
    cep = np.fft.irfft(log_mag, n_fft)
    fold = np.zeros(n_fft)
    fold[0] = cep[0]
    fold[1 : n_fft // 2] = 2 * cep[1 : n_fft // 2]
    fold[n_fft // 2] = cep[n_fft // 2]
    h = np.fft.irfft(np.exp(np.fft.rfft(fold)), n_fft)[:n_taps]
    fade = np.ones(n_taps)
    tail = n_taps // 8
    fade[-tail:] = 0.5 * (1 + np.cos(np.pi * np.arange(tail) / tail))
    h = h * fade
    # 0 dB exactos en 1 kHz, para no mover la calibración
    gain = np.abs(np.sum(h * np.exp(-2j * np.pi * 1000.0 * np.arange(n_taps) / fs)))
    return h / gain


def apply_eq(x, fs, fir=None):
    """Aplica el FIR a x (a lo largo del eje 0) conservando el largo. La fase mínima deja el retardo casi en cero."""
    h = design_fir(fs) if fir is None else fir
    x = np.asarray(x, float)
    if x.ndim == 1:
        return fftconvolve(x, h, mode="full")[: x.size]
    return np.column_stack([fftconvolve(x[:, i], h, mode="full")[: x.shape[0]] for i in range(x.shape[1])])
