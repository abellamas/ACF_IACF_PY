"""Sesión de trabajo (.ando): lo analizado y cómo se analizó, para volver a abrirlo sin recalcular.

Un archivo .ando es un pickle comprimido con gzip, con una marca al principio. Guarda la lista de grabaciones (ruta, lugar, tramo y 2T de
cada una), los parámetros de cálculo, la calibración y los resultados completos (series, resúmenes y matrices para los gráficos).
Para no ejecutar código ajeno al abrir un archivo, el lector sólo acepta las clases de resultados y los tipos de numpy que hacen falta.
"""
import gzip
import io
import pickle
from pathlib import Path

MAGIC = b"ANDOSESION\x01"
EXTENSION = ".ando"
_PERMITIDOS = {
    ("acfiacf.analysis", "AnalysisConfig"), ("acfiacf.analysis", "Calibration"), ("acfiacf.analysis", "Result"),
    ("acfiacf.analysis", "WeightedResult"), ("numpy", "dtype"), ("numpy", "ndarray"),
    ("numpy._core.multiarray", "_reconstruct"), ("numpy._core.multiarray", "scalar"),
    ("numpy._core.numeric", "_frombuffer"), ("numpy.core.numeric", "_frombuffer"),
    ("numpy.core.multiarray", "_reconstruct"), ("numpy.core.multiarray", "scalar"),  # numpy 1.x
}


class SesionInvalida(ValueError):
    """El archivo no es una sesión .ando válida o es de una versión que esta aplicación no entiende."""


class _Lector(pickle.Unpickler):
    def find_class(self, module, name):
        if (module, name) not in _PERMITIDOS:
            raise SesionInvalida(f"el archivo contiene algo que no es de una sesión ({module}.{name})")
        return super().find_class(module, name)


def guardar(path, estado):
    """Escribe `estado` (un dict) en `path`. Se escribe a un archivo temporal y se renombra, para no dejar a medias una sesión anterior."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(MAGIC)
        with gzip.GzipFile(fileobj=f, mode="wb", compresslevel=3) as z:
            pickle.dump(estado, z, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)
    return path


def abrir(path):
    """Lee una sesión. Devuelve el dict que se guardó."""
    with open(path, "rb") as f:
        if f.read(len(MAGIC)) != MAGIC:
            raise SesionInvalida("no es un archivo de sesión .ando")
        with gzip.GzipFile(fileobj=f, mode="rb") as z:
            try:
                return _Lector(io.BufferedReader(z)).load()
            except (pickle.UnpicklingError, EOFError, gzip.BadGzipFile) as exc:
                raise SesionInvalida(f"el archivo está dañado ({exc})") from exc
