# ACF_IACF_PY

Análisis de ACF / IACF corrido en Python, con tests y notebooks.

## Regla
La carpeta con los materiales de Sato (`ACF_IACF`) es **solo lectura**: nada de este repo escribe ahí.

## Uso
```
py -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
pytest
jupyter notebook notebooks
```

## Estructura
- `src/acfiacf/` — lógica (la usan tests y notebooks)
- `tests/` — señales sintéticas con resultado conocido
- `notebooks/` — exploración paso a paso
- `data/` — fuentes sonoras (WAV no versionados)
