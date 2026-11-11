---
name: project-codigo-acf-iacf
description: Mapa del software de Sato (MATLAB + ports Python) y comportamientos/bugs verificados ejecutándolo (2026-10-15)
metadata:
  type: project
---

Software de Sato en `...\04_ACF_IACF\Software Sato\ACF_IACF\` (ver [[feedback-sato-solo-lectura]]). Papers AES 2014 y Acústica 2011 incluidos. No es repo git.

**Estructura**
- `acfGUI.m`: ACF corrido → Φ(0), τ1, φ1, Wφ(0), centroide, anchos 0.1–0.9.
- `acftaue_GUI.m`: τe corrido (regresión de picos en dB, extrapola a −10 dB; R>0.85).
- `iacf\iacf_GUI.m`: IACC, τIACC, WIACC (binaural). `iacf\` duplica 5 funciones de `subfolder\` (idénticas).
- Ports Python (scripts con tkinter, sin GUI): `ACF.py` (abril 2024, vigente, 7 columnas), `ACF_old.py` (feb 2024, 8 columnas con Delta; renombrado por el usuario) y `IACF_RMSE_%LSD.py` (abril 2024: IACF + RMSE + %LSD de Marzik 2021). La lógica de los dos ACF es idéntica.

**Comportamientos del código de Sato VERIFICADOS ejecutándolo** (via `acfiacf.reference`):
- ACF.py: ruido blanco puro → `NameError: Delta` (L143-144 son código muerto tras un `break`). Con regresión previa arrastra Delta/corr del cuadro anterior.
- ACF.py: τe sale en **ms** en cuadros con regresión pero en **segundos** en los de respaldo (corr=0), en columna rotulada `taue[ms]`.
- ACF.py: `divide by zero` en L103 (última fila del normalizador en 0; range(1, K-1)). Inocuo para los factores.
- IACF script: columna de tiempo incorrecta (`runstep` reasignado al nº de cuadros en L79 → z*runstep = 0, 28, 56…). IACC/τ/W no se afectan.
- IACF script: W_IACC no interpola; el lado derecho arranca una muestra antes del pico; el "±2/fs" está en segundos sobre un eje en ms (≈0). Ruido blanco → W≈1e-4 ms. Sobreestima el ancho hasta ~2 muestras. `width_method="sato"` en acfiacf lo reproduce exacto.
- IACF script: trunca la copia desplazada → a retardo τ suma N−|τ|fs productos → IACC ≈|τ|/2T menor (5e-4 con 0.5 ms). `data0_R -= mean(data0_L)` es bug pero con filtro A afecta ~2e-8.
- Convención de signo IACF (Sato): τIACC<0 si el canal derecho se retarda (fuente a la izquierda). acfiacf la replica.
- MATLAB `acftaue_GUI.m`: `taumax` indefinido si el primer frame tiene Delta==0; calculatetaue.m: `tg` solo busca 50 ms.

**Why:** el usuario va a trabajar sobre esto en el curso de Paisaje sonoro (UNTREF 2026 2C). Ver [[project-acf-iacf-py-estado]].
**How to apply:** tratar el código de Sato como referencia confiable en usos normales ([[user-matlab-novato]]); estos son casos borde documentados, no motivo para desconfiar en general.
