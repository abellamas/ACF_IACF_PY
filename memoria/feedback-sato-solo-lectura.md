---
name: feedback-sato-solo-lectura
description: La carpeta con el software de Sato (ahora en Drive, Software Sato) es solo lectura salvo que el usuario pida mover algo; trabajo nuevo en ACF_IACF_PY
metadata:
  type: feedback
---

El software de Sato está ahora en `G:\.shortcut-targets-by-id\1f25u987B7M4J1BEM_UStuEGxQ0vf4ZeF\UNTREF\2026 2C\Paisaje sonoro\04_ACF_IACF\Software Sato\` (subcarpeta `ACF_IACF\` = set original con iacf/ y subfolder/ y los PDFs; es idéntico a la copia local vieja en `C:\Users\abell\Documents\UNTREF\2026 2C\ACF_IACF`). Se mantiene intacto: solo leer, jamás editar ni borrar ni sobrescribir. Mover/ordenar archivos ahí solo si el usuario lo pide explícitamente (el 2026-10-15 pidió mover los .py nuevos a `Software Sato\ACF_IACF`). No copiar su contenido dentro del repo nuevo.

El trabajo nuevo vive en `C:\Users\abell\Documents\UNTREF\2026 2C\ACF_IACF_PY` (paquete `acfiacf` con `pyproject.toml`, `src/`, `tests/`, `notebooks/`, `data/`, `.venv`, git local). Notebooks paso a paso en Jupyter; la lógica va en `src/` y los notebooks la importan. Tests con señales sintéticas de resultado conocido.

**Why:** el usuario quiere preservar el original de Sato como referencia.
**How to apply:** antes de cualquier escritura, verificar que la ruta destino NO esté dentro de `Software Sato`, salvo pedido explícito. Nunca sobrescribir un archivo existente ahí sin preguntar. Ver [[project-codigo-acf-iacf]] y [[user-matlab-novato]].
