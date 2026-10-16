"""Ejecuta los scripts originales de Sato (ACF.py / IACF_RMSE_%LSD.py) como referencia.

Los scripts piden el archivo con un diálogo de tkinter. Acá se lee el código fuente de Sato
(SOLO LECTURA), se reemplaza en memoria el diálogo por una ruta fija y se ejecuta con
`exec`. El archivo de Sato nunca se modifica; el WAV y las planillas que el script escribe
quedan en un directorio temporal.
"""
import os
import re
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile

DEFAULT_SATO_DIR = Path(
    os.environ.get(
        "ACFIACF_SATO_DIR",
        r"G:\.shortcut-targets-by-id\1f25u987B7M4J1BEM_UStuEGxQ0vf4ZeF\UNTREF\2026 2C"
        r"\Paisaje sonoro\04_ACF_IACF\Software Sato\ACF_IACF",
    )
)
SATO_ACF = DEFAULT_SATO_DIR / "ACF.py"
SATO_IACF = DEFAULT_SATO_DIR / "IACF_RMSE_%LSD.py"


def sato_available():
    return SATO_ACF.exists() and SATO_IACF.exists()


def _run(script, x, fs):
    x = np.asarray(x, float)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "estimulo.wav"
        wavfile.write(wav, int(fs), np.round(np.clip(x, -1, 1) * 32767).astype(np.int16))
        src = Path(script).read_text(encoding="utf-8")
        src = re.sub(r"^import tkinter as tk\s*$", "", src, flags=re.M)
        src = re.sub(r"^from tkinter import filedialog\s*$", "", src, flags=re.M)
        src = re.sub(r"^root\s*=\s*tk\.Tk\(\)\s*$", "", src, flags=re.M)
        src = re.sub(r"^root\.withdraw\(\)\s*$", "", src, flags=re.M)
        src = re.sub(r"^file_path\s*=\s*filedialog\.askopenfilename\(.*\)\s*$", "file_path = __WAV__", src, flags=re.M)
        if "__WAV__" not in src:
            raise RuntimeError("no se pudo parchar el diálogo de archivo del script de Sato")
        ns = {"__WAV__": str(wav), "__name__": "sato_reference"}
        exec(compile(src, str(script), "exec"), ns)
        return ns


def run_sato_acf(x, fs):
    """Corre ACF.py de Sato sobre x (mono). Devuelve RunningFactor (n_frames x 7 u 8):
    time[s], Phi(0)[dB], tau1[ms], phi1, WPhi(0)[ms], taue[ms], Corr (, Delta[ms])."""
    return _run(SATO_ACF, x, fs)["RunningFactor"]


def run_sato_iacf(stereo, fs):
    """Corre IACF_RMSE_%LSD.py de Sato sobre un estéreo (n,2). Devuelve RunningFactor (n_frames x 4):
    [columna de tiempo (¡ver nota!), IACC, tauIACC[ms], WIACC[ms]].

    Nota: en el script de Sato la primera columna es z*runstep, pero `runstep` se reasigna al número
    de cuadros (línea 79), así que NO es el tiempo en segundos. Se ignora; el tiempo es z*paso.
    """
    return _run(SATO_IACF, stereo, fs)["RunningFactor"]
