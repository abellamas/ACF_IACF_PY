# ACF_IACF_PY

Análisis de ACF / IACF corrido en Python, con tests y notebooks. Calcula Φ(0), τ1, φ1, Wφ(0), τe (y IACC, τIACC, WIACC para audio binaural) a partir de un archivo de audio, con tabla y gráficos.

## Regla
La carpeta con los materiales de Sato (`ACF_IACF`) es **solo lectura**: nada de este repo escribe ahí.

## Aplicación de escritorio
Calcula todos los factores de la ACF y la IACF de grabaciones binaurales, con su variabilidad (rango, P90 − P10, etc.), y exporta a Excel y CSV. También acepta grabaciones mono, en las que calcula sólo la ACF.
```
pip install -e ".[app]"
python -m acfiacf.app
```
La lista de las grabaciones del 31/10 está en `data/mediciones_31_oct.csv`. Qué se validó y qué queda abierto está en `docs/validacion_MATLAB.md`.

---

## Instalación paso a paso (para Fausto)

Seguí los pasos **en orden**. No te saltees ninguno. Todo se escribe en una terminal: en Windows, abrí **PowerShell** (tecla Windows, escribís `powershell`, Enter). Los comandos van tal cual, sin el signo `>`.

### Paso 1 · Instalar Python
1. Entrá a https://www.python.org/downloads/ y bajá **Python 3.12** (o el más nuevo que ofrezca, pero 3.12 es el más seguro).
2. Ejecutá el instalador. **IMPORTANTE:** en la primera pantalla tildá **"Add python.exe to PATH"** antes de apretar *Install Now*.
3. Cerrá y volvé a abrir PowerShell. Comprobá que anda:
   ```
   python --version
   ```
   Tiene que decir algo como `Python 3.12.x`. Si dice que no encuentra el comando, probá `py --version`; si anda así, usá `py` donde más abajo diga `python`. Si no anda ninguno, reinstalá y fijate de tildar la casilla del PATH.

### Paso 2 · Bajar el proyecto
El repositorio es **privado**: primero Abel te tiene que haber agregado como colaborador en GitHub (https://github.com/abellamas/ACF_IACF_PY). Hay dos formas:

**Opción A (más fácil): ZIP**
1. Entrá a https://github.com/abellamas/ACF_IACF_PY con tu cuenta de GitHub.
2. Botón verde **Code** → **Download ZIP**.
3. Descomprimí el ZIP en una carpeta simple, por ejemplo `C:\Users\TuUsuario\Documents\ACF_IACF_PY` (evitá carpetas dentro de Drive/OneDrive y rutas muy largas).

**Opción B: git** (si ya lo tenés instalado)
```
git clone https://github.com/abellamas/ACF_IACF_PY.git
```
Te va a pedir que inicies sesión en GitHub.

### Paso 3 · Abrir la terminal en la carpeta del proyecto
En PowerShell, andá a la carpeta (cambiá la ruta por la tuya):
```
cd C:\Users\TuUsuario\Documents\ACF_IACF_PY
dir
```
Tenés que ver, entre otros, los archivos `README.md` y `pyproject.toml`. Si no los ves, estás en la carpeta equivocada (a veces el ZIP deja una carpeta adentro de otra: entrá a la de adentro).

### Paso 4 · Crear el entorno virtual
Es una "cajita" de Python solo para este proyecto, para no ensuciar el resto de la compu:
```
python -m venv .venv
```
(Tarda unos segundos y no imprime nada si sale bien.)

### Paso 5 · Activar el entorno
```
.venv\Scripts\activate
```
Si anduvo, la línea de la terminal empieza con `(.venv)`.

> **Si da un error rojo que dice "la ejecución de scripts está deshabilitada":** corré esto una sola vez y volvé a intentar el paso 5:
> ```
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```
> (Respondé `S` o `Y` si pregunta.) Alternativa: abrir la terminal clásica `cmd` en vez de PowerShell y usar el mismo comando.

**Importante:** cada vez que abras una terminal nueva para usar el proyecto, tenés que volver a hacer los pasos 3 y 5 (ir a la carpeta y activar el entorno). La instalación (pasos 4 y 6) se hace **una sola vez**.

### Paso 6 · Instalar el proyecto y sus dependencias
Con el entorno activado (`(.venv)` visible):
```
python -m pip install --upgrade pip
pip install -e ".[dev]"
```
Las **comillas son obligatorias**. Tarda un par de minutos (baja numpy, scipy, matplotlib, jupyter, etc.). Al final tiene que decir `Successfully installed ... acfiacf-0.1.0 ...`.

### Paso 7 · Comprobar que quedó bien
```
pytest
```
Tarda unos 10 segundos. Tiene que terminar con algo como `79 passed, 4 skipped` (los `skipped` son **normales**: son los 4 tests que comparan contra el software de Sato, que vos no tenés). Lo que **no** tiene que aparecer es la palabra `failed` ni `error`.

### Paso 8 · Abrir el notebook y analizar un audio
```
jupyter notebook notebooks
```
Se abre el navegador con una lista de archivos. Abrí **`03_ACF_tabla_y_graficos.ipynb`**.

1. Si pregunta por el *kernel*, elegí **Python 3** (o el que diga `.venv`).
2. Mirá la **primera celda de código** (la de "Configuración"). La línea importante es:
   ```python
   RUTA_AUDIO = "../data/estimulo_fausto/IRN_base2_pert32.wav"
   ```
   Para analizar **otro audio**, cambiá esa ruta por la de tu archivo. La ruta es relativa a la carpeta `notebooks`: si tu WAV está, por ejemplo, en `C:\Users\Fausto\Música\mi_audio.wav`, escribí `r"C:\Users\Fausto\Música\mi_audio.wav"` (con la `r` antes de las comillas y con las barras como están en Windows).
3. Menú **Kernel → Restart & Run All** (o *Run → Run All Cells*). Esperá a que terminen de aparecer los gráficos.
4. Vas a ver: la **tabla** de factores por cuadro, el **resumen estadístico**, forma de onda, espectrograma, correlograma corrido, la evolución de los factores en el tiempo y el detalle de cuadros. El CSV con la tabla se guarda en la carpeta `resultados/`.

El notebook lee solo la frecuencia de muestreo y los bits del archivo (16, 24, 32 bits o float). Los parámetros de análisis (ventana, paso, filtro A, etc.) están todos en la misma celda de configuración, con comentarios al lado de cada uno. Los valores que vienen puestos están pensados para el audio `IRN_base2_pert32`; con otro audio puede que haya que ajustarlos (por ejemplo la ventana `INT_S`).

### Para cerrar y volver otro día
- Para cerrar: en la terminal donde corre Jupyter apretá `Ctrl + C` dos veces.
- Para volver: abrí PowerShell, `cd` a la carpeta del proyecto, `.venv\Scripts\activate` y `jupyter notebook notebooks`.

### Si algo falla
| Síntoma | Qué hacer |
|---|---|
| `python` no se reconoce como comando | Probá `py` en vez de `python`. Si tampoco, reinstalá Python tildando "Add python.exe to PATH". |
| `pip install` falla compilando algo | Estás usando un Python muy nuevo o muy viejo: instalá Python 3.12 y repetí desde el paso 4 (borrá antes la carpeta `.venv`). |
| `jupyter` no se reconoce | No activaste el entorno (paso 5) o no terminó el paso 6. |
| El notebook dice `ModuleNotFoundError: acfiacf` | El notebook está usando otro Python: en el menú **Kernel → Change kernel** elegí el del `.venv`, o cerrá todo, activá el entorno y abrí Jupyter con el comando del paso 8. |
| `FileNotFoundError` con el audio | La ruta de `RUTA_AUDIO` está mal. Revisá la ruta (y la `r` antes de las comillas). |
| `AssertionError: el audio dura ... y hace falta al menos ...` | El audio es más corto que `INT_S + TAU_MAX`. Achicá `INT_S` o `TAU_MAX` en la configuración. |
| Los gráficos no aparecen | Corré todas las celdas en orden desde arriba (*Restart & Run All*). |
| Cualquier otra cosa | Copiá el mensaje de error completo y mandáselo a Abel. |

---

## Otros notebooks
- `01_ACF_validacion.ipynb` y `02_IACF_validacion.ipynb`: validación del cálculo de ACF e IACF paso a paso, con ecuaciones y estímulos sintéticos de resultado conocido. Parte de las comparaciones usa el software de Sato; si no tenés esa carpeta, esas celdas se saltean solas.
- `03_ACF_tabla_y_graficos.ipynb`: el que se usa para analizar un audio propio (ver arriba).

## Estructura
- `src/acfiacf/` — lógica (la usan tests y notebooks)
- `tests/` — señales sintéticas con resultado conocido; `tests/referencia_matlab/` guarda los resultados del software de Sato corrido en MATLAB, contra los que se compara
- `notebooks/` — los tres notebooks de arriba
- `data/estimulos/` — 20 WAV sintéticos de validación; `data/estimulo_fausto/` — audio para el notebook 03
- `scripts/` — generadores (`generar_estimulos.py` regenera los WAV de validación; `construir_notebook_audio.py` regenera el notebook 03); `scripts/matlab/` corre el software de Sato en MATLAB (solo hace falta si tenés MATLAB, ver `docs/validacion_MATLAB.md`)
- `docs/` — explicación línea por línea del código (en español)
- `resultados/` — salida del notebook 03 (no se versiona)

---

## Capa para el plan de investigación (rama `fork-acf-iacf`)

Qué se agregó arriba de lo anterior, sin tocarlo. El inventario completo de lo portado y lo que falta está en `docs/inventario_MATLAB_Python.md`.

- `src/acfiacf/point.py`: `analyze_point(estéreo, fs)` calcula la ACF de cada oído y la IACF con ponderación A, ventana de 2 s y paso de 100 ms por defecto,
  y devuelve cada serie con su resumen (rango y P90 − P10). Con `adaptive=True` usa la ventana de Soeta, 2T = 30 · (τe)min, con paso de 1/4 de 2T.
  También trae la calibración con el calibrador de 94 dB (`sensitivity_from_calibrator`) y `compare_durations` para comparar un tramo corto con el registro completo.
- `src/acfiacf/spectrum.py` (centroide espectral) y `wphi0_levels` en `acf_factors.py`: lo que faltaba portar de `spcentroid.m` y de `acffactor2.m`.
- `scripts/analizar_punto.py`: `python scripts/analizar_punto.py registro.wav --cal-izq cal_izq.wav --cal-der cal_der.wav --adaptativa`
  deja un CSV y un gráfico en `resultados/`.
- `tests/test_point.py`: las comprobaciones de la sección 5 del plan (tono de 1 kHz, ruido blanco, misma señal en los dos oídos, oído retrasado 0,5 ms,
  ruido independiente), el resumen, la ventana adaptativa y la calibración. Corren en unos 30 s con `python -m pytest tests/test_point.py`.

**Decisiones tomadas acá (cambiables).** `width_method="matlab"` por defecto, porque es el programa que se adapta. La ventana adaptativa se acota entre 50 ms y 5 s.
(τe)min es el mínimo de τe de los dos oídos y se usa una sola ventana para los dos oídos y la IACF. Los cuadros son sólo los completos, como en el resto del paquete.

**Límites.** No hay comparación con valores publicados ni con MATLAB para las funciones nuevas (no hay MATLAB en la notebook). `elcfilter.m` no se portó.
