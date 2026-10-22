"""Lectura de audio independiente de la frecuencia de muestreo y la profundidad de bits.

Sato lee el WAV con scipy.io.wavfile.read, que devuelve los enteros crudos (int16: -32768..32767;
int32 para 24 y 32 bits; float32 para WAV float). Entonces Phi(0) en dB depende del formato del
archivo. Acá se lee con soundfile en float64 normalizado a [-1, 1) para cualquier formato, de modo
que Phi(0) queda en dB re fondo de escala (dBFS) y no depende de los bits. Los demás factores
(tau1, phi1, W_phi(0), tau_e) están normalizados y no dependen de la escala.
"""
from dataclasses import dataclass

import numpy as np
import soundfile as sf

# Cuentas de un WAV de 16 bits a fondo de escala: lo que "ve" el script de Sato.
INT16_FULL_SCALE = 32768.0


@dataclass
class AudioInfo:
    path: str
    fs: int
    channels: int
    subtype: str  # p. ej. PCM_16, PCM_24, FLOAT
    bits: int | None  # None si el formato no es PCM entero (float)
    duration_s: float
    peak: float  # máximo |x| normalizado


def load_audio(path, channel=0, sato_int16_scale=False):
    """Devuelve (x, fs, info). x es mono (float64) del canal `channel`.

    channel: índice del canal (0 = izquierdo), o "mean" para promediar los canales.
    sato_int16_scale: si True, multiplica por 32768 para que Phi(0) salga en las mismas
      unidades que el script de Sato con un WAV de 16 bits.
    """
    meta = sf.info(path)
    data, fs = sf.read(path, dtype="float64", always_2d=True)
    sub = meta.subtype
    bits = int(sub.split("_")[1]) if sub.startswith("PCM_") and sub.split("_")[1].isdigit() else None
    if sub == "PCM_U8":
        bits = 8
    x = data.mean(axis=1) if channel == "mean" else data[:, int(channel)]
    info = AudioInfo(str(path), int(fs), meta.channels, sub, bits, len(x) / fs, float(np.max(np.abs(x))))
    if sato_int16_scale:
        x = x * INT16_FULL_SCALE
    return x, int(fs), info
