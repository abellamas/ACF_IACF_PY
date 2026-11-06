"""Hilos de trabajo: el análisis de las grabaciones y la medición del tono de calibración. La interfaz nunca calcula."""
import re
import threading
import time
from dataclasses import dataclass

import soundfile as sf
from PyQt6.QtCore import QThread, pyqtSignal

from acfiacf.analysis import AnalysisConfig, Calibration, Cancelled, analyze_recording


@dataclass
class Job:
    id: int
    name: str
    path: str
    place: str
    config: AnalysisConfig


def friendly_error(exc):
    """Mensaje de un error para mostrarle al usuario, en una línea."""
    if isinstance(exc, FileNotFoundError):
        return "No se encontró el archivo."
    if isinstance(exc, sf.LibsndfileError):
        return "No se pudo leer el archivo: no parece un WAV válido o no está disponible."
    if isinstance(exc, MemoryError):
        return "No alcanza la memoria para este análisis. Probá con un tramo más corto."
    if isinstance(exc, OSError):
        return f"No se pudo leer el archivo ({exc.strerror or exc})."
    text = re.sub(r"(\d)\.(\d)", r"\1,\2", str(exc)).strip()  # los mensajes de analysis.py traen punto decimal
    if isinstance(exc, ValueError) and text:
        return text[0].upper() + text[1:] + ("" if text.endswith(".") else ".")
    return f"{type(exc).__name__}: {text}"


class AnalysisWorker(QThread):
    """Analiza una lista de grabaciones, una por vez. Un error en una no detiene las siguientes."""

    job_started = pyqtSignal(int)
    job_done = pyqtSignal(int, object)
    job_failed = pyqtSignal(int, str)
    job_cancelled = pyqtSignal(int)
    progress_changed = pyqtSignal(float, str)
    all_done = pyqtSignal(bool)  # True si se canceló

    def __init__(self, jobs, calibration=None, parent=None):
        super().__init__(parent)
        self.jobs = list(jobs)
        self.calibration = calibration
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        total = len(self.jobs)
        cancelled = False
        for index, job in enumerate(self.jobs):
            if self._cancel.is_set():
                cancelled = True
                break
            self.job_started.emit(job.id)
            prefix = f"{job.name} ({index + 1} de {total})"
            self.progress_changed.emit(index / total, f"{prefix} · Leyendo y filtrando")
            last = {"t": 0.0, "text": ""}

            def progress(fraction, text, index=index, prefix=prefix, last=last):
                now = time.monotonic()
                if text == last["text"] and now - last["t"] < 0.05:
                    return
                last.update(t=now, text=text)
                self.progress_changed.emit((index + fraction) / total, f"{prefix} · {text}")

            try:
                result = analyze_recording(job.path, job.config, self.calibration, job.place, progress, self._cancel.is_set)
            except Cancelled:
                self.job_cancelled.emit(job.id)
                cancelled = True
                break
            except Exception as exc:  # una excepción sin atrapar dentro de un QThread cerraría el programa
                self.job_failed.emit(job.id, friendly_error(exc))
                continue
            self.job_done.emit(job.id, result)
        self.all_done.emit(cancelled)


class CalibrationWorker(QThread):
    """Mide el tono del calibrador. Con registros largos tarda unos segundos, así que no corre en la interfaz."""

    done = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, path_l, path_r, level_db, parent=None):
        super().__init__(parent)
        self.path_l, self.path_r, self.level_db = path_l, path_r, level_db

    def run(self):
        try:
            calibration = Calibration.from_files(self.path_l, self.path_r or None, self.level_db)
        except Exception as exc:
            self.failed.emit(friendly_error(exc))
            return
        self.done.emit(calibration)
