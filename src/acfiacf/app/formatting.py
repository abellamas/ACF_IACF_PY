"""Cómo se leen y se muestran los números: coma decimal, cifras por parámetro, nombres y definiciones."""
import math
from dataclasses import dataclass

from acfiacf.analysis import ACF_PARAMS, IACF_PARAMS

MINUS = "−"
EMPTY = "—"

# Cifras decimales de cada parámetro en las tablas. El nivel no gana nada con más de una cifra; τ1 y τe tienen la resolución
# de una muestra (0,02 ms a 44,1 kHz); Wφ(0), τIACC y WIACC son más finos, y por eso llevan tres.
DECIMALS = {
    "level_db": 1, "ll_db": 1, "tau1_ms": 2, "phi1": 3, "wphi0_ms": 3, "taue_ms": 2, "taue_sato_ms": 2, "taue_reg_ms": 2, "taue_cross_ms": 2,
    "taue_kato_ms": 2, "taue_kato_full_ms": 2, "iacc": 3, "tau_iacc_ms": 3, "wiacc_ms": 3,
}
LOG_PARAMS = ("taue_ms", "taue_sato_ms", "taue_reg_ms", "taue_cross_ms", "taue_kato_ms", "taue_kato_full_ms")

STAT_LABELS = {
    "n": "n", "mean": "Media", "median": "Mediana", "std": "Desvío", "min": "Mín", "max": "Máx", "range": "Rango",
    "p10": "P10", "p90": "P90", "p90_p10": "P90" + MINUS + "P10", "masd": "MASD",
}
STAT_TIPS = {
    "n": "Ventanas con valor válido. En el promedio L y R es la media de los dos oídos.",
    "mean": "Media de la serie",
    "median": "Mediana de la serie",
    "std": "Desvío estándar muestral",
    "min": "Mínimo de la serie",
    "max": "Máximo de la serie",
    "range": "Máximo menos mínimo",
    "p10": "Percentil 10 común: el 10 % de las ventanas queda por debajo",
    "p90": "Percentil 90 común: el 90 % de las ventanas queda por debajo",
    "p90_p10": "Diferencia entre los percentiles 90 y 10 (Hermida 2019)",
    "masd": "Diferencia sucesiva media absoluta: cuánto cambia en promedio el valor de una ventana a la siguiente. Usa sólo pares consecutivos con valor; vacía con menos de 10 pares",
}
GROUPS = (("M", "ACF, canal único"), ("L", "ACF, oído izquierdo"), ("R", "ACF, oído derecho"), ("LR", "ACF, promedio L y R"), ("MAX", "ACF, máximo entre L y R"), ("IACF", "IACF"))
GROUP_LABELS = dict(GROUPS)
GROUP_SHORT = {"M": "Mono", "L": "L", "R": "R", "LR": "L y R", "MAX": "Máx L y R", "IACF": "IACF"}


@dataclass(frozen=True)
class Param:
    key: str
    symbol: str
    unit: str
    description: str
    decimals: int


PARAMS = {key: Param(key, symbol, unit, description, DECIMALS.get(key, 3))
          for key, symbol, unit, description in (*ACF_PARAMS, *IACF_PARAMS)}
ACF_KEYS = tuple(p[0] for p in ACF_PARAMS)
IACF_KEYS = tuple(p[0] for p in IACF_PARAMS)


def is_finite(v):
    try:
        return v is not None and math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def fmt_number(v, decimals=2):
    """Número para mostrar: coma decimal, signo menos tipográfico y raya si no hay valor."""
    if not is_finite(v):
        return EMPTY
    s = f"{float(v):.{decimals}f}"
    if float(s) == 0:
        s = s.lstrip("-")
    return s.replace(".", ",").replace("-", MINUS)


def fmt_param(key, v):
    return fmt_number(v, PARAMS[key].decimals if key in PARAMS else 3)


def fmt_stat(key, stat, v):
    if stat == "n":
        if not is_finite(v):
            return EMPTY
        return f"{int(round(v))}" if abs(v - round(v)) < 1e-9 else fmt_number(v, 1)
    return fmt_param(key, v)


def fmt_window(seconds):
    """Duración de una ventana: en ms si es menor que 1 s, para que no se lea 0,00 s."""
    if not is_finite(seconds):
        return EMPTY
    return f"{fmt_number(seconds * 1000, 1)} ms" if abs(seconds) < 1 else f"{fmt_number(seconds, 2)} s"


def fmt_input(v):
    """Número para un campo editable: sin ceros de más."""
    if v is None:
        return ""
    return f"{float(v):.6g}".replace(".", ",").replace("-", MINUS)


def fmt_compact(v, max_decimals=3):
    """Número con coma decimal y sin ceros finales."""
    if not is_finite(v):
        return EMPTY
    s = f"{float(v):.{max_decimals}f}".rstrip("0").rstrip(".")
    return s.replace(".", ",").replace("-", MINUS)


def parse_number(text):
    """Convierte lo que escribió el usuario. Acepta coma o punto decimal. Levanta ValueError si no es un número."""
    t = str(text).strip().replace(MINUS, "-").replace(" ", "").replace(" ", "")
    if not t or "_" in t or t.count(",") + t.count(".") > 1:
        raise ValueError(text)
    v = float(t.replace(",", "."))
    if not math.isfinite(v):
        raise ValueError(text)
    return v


def unit_of(key, result):
    """Unidad de un parámetro: el nivel se muestra en dB o en dBFS según haya calibración."""
    unit = PARAMS[key].unit
    return result.level_unit if unit == "dB" and result is not None else unit


def axis_title(symbol, unit):
    return f"{symbol} [{unit}]" if unit else symbol


def leq_name(weighting, channel=None):
    name = f"L{weighting}eq"
    return name if channel is None else f"{name} {channel}"


def format_time(recorded_at):
    """Fecha del chunk bext ('2026-10-31 15:25:10') como la leemos acá."""
    t = (recorded_at or "").strip()
    if len(t) >= 10 and t[4] in "-:/" and t[7] in "-:/":
        return f"{t[8:10]}/{t[5:7]}/{t[:4]}{t[10:]}"
    return t


def format_subtype(subtype):
    names = {"PCM_16": "PCM 16 bits", "PCM_24": "PCM 24 bits", "PCM_32": "PCM 32 bits", "PCM_U8": "PCM 8 bits",
             "FLOAT": "coma flotante 32 bits", "DOUBLE": "coma flotante 64 bits"}
    return names.get(subtype, subtype)
