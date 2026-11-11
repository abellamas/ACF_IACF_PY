---
name: project-acf-iacf-py-estado
description: Estado del repo ACF_IACF_PY (paquete acfiacf, tests, notebooks, estímulos, docs) al 2026-10-15
metadata:
  type: project
---

Repo local `C:\Users\abell\Documents\UNTREF\2026 2C\ACF_IACF_PY` (commit b6d1a20; remoto privado GitHub abellamas/ACF_IACF_PY, con los 20 WAV incluidos). Python 3.14 vía `py`, venv en `.venv` (numpy 2.5, scipy 1.18, matplotlib, soundfile, pytest, jupyter, pandas). Se activa con `.venv\Scripts\activate`; kernel de Jupyter "python3" registrado en el perfil del usuario apuntando a ese venv.

**Contenido**
- `src/acfiacf/`: `filters` (A-weighting SOS), `correlogram` (frame_nacf, running_nacf), `acf_factors` (tau1_phi1, wphi0, tau_e iterativo, running_acf_parameters), `iacf` (frame_iacf, iacf_factors con width_method interp|sato, running_iacf_parameters, rmse, lsd_percent), `stimuli`, `theory`, `reference` (corre ACF.py e IACF de Sato por exec con el diálogo parchado en memoria; solo lectura de Sato).
- `tests/`: 31 tests (pytest, ~5 s): validan vs teoría y vs scripts de Sato.
- `notebooks/01_ACF_validacion.ipynb` y `02_IACF_validacion.ipynb`: paso a paso en español con ecuaciones, ya ejecutados. Se generan con scripts constructores (nbformat) que viven en el scratchpad de la sesión (no en el repo).
- `data/estimulos/`: 20 WAV (13 `acf_*`, 7 `iacf_*`) generados con `scripts/generar_estimulos.py` (semillas fijas; WAV versionados en el repo privado).
- `docs/ACF_Sato_linea_a_linea.md` y `docs/acfiacf_ACF_linea_a_linea.md`: explicación de cada línea (pedido del usuario). Falta la guía línea a línea de IACF/stimuli/theory/reference.

**Resultados de validación:** ACF 23/23 y IACF 13/13 comparaciones dentro de tolerancia. τe es estadístico: el algoritmo es exacto sobre la ACF teórica; una sola realización puede desviarse (el WAV `acf_resonador_f0_500Hz_taue20ms.wav`, seed 7, da ~33 ms vs 20, cola ~0.3 %; se dejó así a propósito y se documentó). La batería usa la mediana de 100 realizaciones.

**Pendiente / no validado:** valores publicados de Ando/Sato con señales reales (música, grabaciones binaurales); otras fs y WAV de 24 bits; guía línea a línea del IACF; primer commit.

**Why:** el usuario pidió notebooks separados ACF/IACF paso a paso con estímulos en carpeta, para validar el software con los trabajos de Ando y Sato.
**How to apply:** continuar desde acá; no tocar la carpeta de Sato ([[feedback-sato-solo-lectura]]). Ver bugs de Sato en [[project-codigo-acf-iacf]]; verificados contra MATLAB en docs/validacion_MATLAB.md.

**2026-10-16 (sin commitear aún):** `notebooks/03_ACF_tabla_y_graficos.ipynb` (cargar un audio → tabla de factores + gráficos + CSV en `resultados/`), `src/acfiacf/audio.py` (load_audio con soundfile: cualquier fs/bits, normaliza a ±1; opción `sato_int16_scale`), `tests/test_audio.py`, `scripts/construir_notebook_audio.py` (regenera el 03). 53 tests pasan. Sato lee con `wavfile.read` (enteros crudos): su Φ(0) depende del formato; los demás factores no. Las diferencias con Sato halladas son contra los ports Python (ejecutados), no MATLAB (solo leído).

**2026-10-16 (tarde):** el notebook 03 apunta a `data/estimulo_fausto/IRN_base2_pert32.wav` (2 s, evento ~0,9–1,1 s: φ1 0,67→0,97; τ1≈1 ms; peine de armónicos cada 1 kHz). Config ajustada a ese audio (2T=50 ms, paso 10 ms, τmax 100 ms, gráficos 25 ms). El τe de Sato (iterativo) no sirve ahí (ACF se apaga en pocos ms; ajusta ventanas 3–50 ms = piso de ruido). Agregué `tau_e_kato` (columna `taue_kato_ms`): método de Kato et al. 2006 (J. Temporal Des. Arch. Environ. 6(1) p.38 + Apéndice C; PDF `kato2006.pdf` en la carpeta de Sato, es escaneo sin texto → se leyó renderizando con pymupdf). Ojo: τe = φ cae a 0,1 (−10 dB), NO 0,316. Sato&Wu 2011 describe 3 métodos: Ando 1989 (Δτ fijo 5 ms, τmax 50), Kato 2006 (Δτ=τ1, picos hasta −5 dB, ≤50 ms), iterativo (el de Sato). No confundir: dije "Ando" por error y se corrigió. Si el editor tiene el .ipynb abierto puede pisar la versión regenerada (pasó una vez).

**2026-10-16 (noche): MATLAB R2026b instalado** (`C:\Program Files\MATLAB\R2026b\bin\matlab.exe`, licencia trial, con Signal Processing Toolbox). Se corrió el MATLAB de Sato sin GUI (`scripts/matlab/`, solo lectura de su carpeta vía env `ACFIACF_SATO_DIR`; shadow de waitbar.m propio). Resultados guardados en `tests/referencia_matlab/`, test `tests/test_matlab_reference.py` (83 tests pasan, 4 se saltean sin Sato). Φ0/τ1/φ1/Wφ0 coinciden con MATLAB; informe completo en `docs/validacion_MATLAB.md`. Hallazgos: audioread normaliza ±1 (MATLAB no es 16 bits fijo; el port Python sí depende del formato); tau_max≥0,2 s obligatorio para τe en MATLAB; τe de respaldo en segundos TAMBIÉN en MATLAB; el port Python de IACF tiene un desfase de 1 muestra en W_IACC que MATLAB no tiene (nuevo `width_method="matlab"`); regression_points ahora usa floor como regpoints.m. Sin commitear.

**2026-10-16 (cierre):** carpeta de prueba `...\2026 2C\ACF_IACF\prueba_matlab` (fuera del repo) con 2 WAV para las GUIs. Todo sigue SIN COMMITEAR en ACF_IACF_PY; el ZIP para Fausto (`ACF_IACF_PY.zip`) está desactualizado (regenerar). Pendiente: comparar GUIs de Sato vs CSV de referencia ([[project-sato-gui-matlab]]), commit/push, guía línea a línea de IACF/stimuli/theory/reference, borrar `004_kato.pdf.crdownload` de la carpeta de Sato (lo hace el usuario). El usuario además pidió cómo evitar que la PC se suspenda (powercfg o Configuración) — ya respondido.

**2026-10-22:** `notebooks/04_paso_a_paso.ipynb` (nuevo, sin commitear; el script generador se borró, se edita a mano o con nbformat): paso 1 cargar audio (`load_audio`), paso 2 amplitud vs tiempo, paso 3 NACF de una ventana en dB (`frame_nacf`, 10·log10|φ|, ylim −30..0), paso 4 (τe)min con `running_acf_parameters`. El usuario edita la config: hoy INICIO_S=0, INT_S=1,8, TAU_MAX=0,2. Pidió que fuera mínimo: [[feedback-estilo-explicaciones]]. No se tocó README. Lo explicado y las referencias de libros están en [[project-acf-concepto-notacion]]. Sigue todo sin commitear y el ZIP para Fausto desactualizado.

**2026-10-24 a 11-05.** El repo se movió y se clonó en `...\Paisaje Sonoro\code\ACF_IACF_PY`, rama `fork-acf-iacf`. El notebook 04 pasó a llamarse `04_procesamiento_ACF.ipynb` y se agregó `00_Teoria.ipynb` (ver [[project-notebook-00-teoria]]). Se agregaron `point.py`, `spectrum.py`, `scripts/analizar_punto.py` y `docs/inventario_MATLAB_Python.md`. Ver [[feedback-guardar-y-commitear]].
