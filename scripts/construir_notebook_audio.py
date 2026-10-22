"""Genera notebooks/03_ACF_tabla_y_graficos.ipynb (notebook de uso: cargar un audio -> tabla + gráficos)."""
import sys
from pathlib import Path

import nbformat as nbf

out = Path(sys.argv[1] if len(sys.argv) > 1 else "notebooks/03_ACF_tabla_y_graficos.ipynb")
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip("\n")))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip("\n")))

md(r"""
# 03 · Factores de la ACF de un audio: tabla y gráficos

Cargá un WAV en la **celda de configuración**, ejecutá todo (*Run All*) y obtenés:

1. una **tabla** con todos los factores derivados de la ACF en cada cuadro del correlograma corrido,
2. un **resumen estadístico** (media, mediana, desvío, mín., máx.),
3. los **gráficos**: forma de onda, correlograma, evolución temporal de los factores y el detalle de un cuadro.

La frecuencia de muestreo y la profundidad de bits se leen del archivo (16, 24 o 32 bits entero, o float);
no hay nada fijo en 44,1 kHz ni en 16 bits.

**Factores** (Ando; Sato & Wu 2011), calculados en cada cuadro de duración $2T + \tau_{\max}$:

| Factor | Definición |
|---|---|
| $\Phi(0)$ | $10\log_{10}\sum_{n} x^2[n]$ sobre la ventana $2T$ (filtro A opcional) |
| $\tau_1,\ \phi_1$ | retardo y amplitud del primer pico de $\phi(\tau)$ |
| $W_{\phi(0)}$ | ancho de $\phi(\tau)$ en $\tau=0$ al nivel 0,5: $2\,\tau_{0{,}5}$ |
| $\tau_e$ | retardo en que la envolvente cae a $-10$ dB (regresión sobre los máximos de $10\log_{10}|\phi|$) |

con $\phi(\tau)=\dfrac{\Phi(\tau)}{\sqrt{\Phi(0;t)\,\Phi(0;t+\tau)}}$.
""")

md("## 1 · Configuración (editá esta celda)")
code(r"""
# ------------------------------------------------------------------ ENTRADA
RUTA_AUDIO = "../data/estimulo_fausto/IRN_base2_pert32.wav"   # <- tu archivo .wav (o .flac, .aiff...)
CANAL = 0              # 0 = izquierdo, 1 = derecho, "mean" = promedio de canales

# ------------------------------------------------------------------ PARÁMETROS DE ANÁLISIS
INT_S = 0.05           # 2T, duración de la ventana de integración [s]
TAU_MAX = 0.2           # retardo máximo de la ACF [s]. Para tau_e (Sato) hacen falta 0,2 s: con menos, el MATLAB de Sato falla
PASO = 0.01            # avance entre cuadros [s] (correlograma corrido)
FILTRO_A = True        # ponderación A antes de la ACF (como Sato)
TAU1_MIN, TAU1_MAX = 0.0, 0.02   # rango de búsqueda de tau1 [s]
NIVEL_W = 0.5          # nivel para W_phi(0)
REFINAR_PICO = True    # True: interpola tau1/phi1 con una parábola (sub-muestra)

# ------------------------------------------------------------------ ESPECTROGRAMA (toda la duración de la señal)
VENTANA_ESPEC_MS = 50  # duración de la ventana de Hann [ms] (se adapta a fs); más larga = más resolución en frecuencia
SOLAPE_ESPEC = 0.75    # fracción de solape entre ventanas
F_MAX_ESPEC = 8000     # frecuencia máxima a mostrar [Hz]; None = fs/2
ESCALA_F_LOG = False   # True: eje de frecuencia logarítmico
RANGO_DB_ESPEC = 60    # rango dinámico mostrado [dB] bajo el máximo

# ------------------------------------------------------------------ GRÁFICOS DE LA ACF
TAU_MAX_GRAF_MS = 25   # retardo máximo mostrado en el correlograma y en el detalle de φ(τ) [ms]
CLIM_CORRELOGRAMA = 0.6   # el color satura en ±este valor (1 = escala completa); menor = se ven mejor las crestas débiles
CUADROS_DETALLE = [50, 95]   # cuadros a mostrar en detalle (índices de la tabla); ver sección 4.6

# ------------------------------------------------------------------ ESCALA DE Phi(0)
# False -> Phi(0) calculado con la señal normalizada a ±1 (igual para 16, 24, 32 bits o float)
# True  -> Phi(0) en las unidades del script de Sato con un WAV de 16 bits (suma de enteros^2): +90,31 dB
ESCALA_SATO_INT16 = False

CARPETA_SALIDA = "../resultados"   # acá se guarda el CSV
""")

md("## 2 · Carga del audio")
code(r"""
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from pathlib import Path
from IPython.display import display
from acfiacf.audio import load_audio
from acfiacf.correlogram import running_nacf
from acfiacf.filters import a_weighting
from acfiacf.acf_factors import running_acf_parameters, regression_points

x, fs, info = load_audio(RUTA_AUDIO, channel=CANAL, sato_int16_scale=ESCALA_SATO_INT16)
bits = f"{info.bits} bits" if info.bits else f"{info.subtype} (coma flotante)"
print(f"Archivo : {Path(info.path).name}")
print(f"fs      : {fs} Hz  ·  formato: {bits}  ·  canales en el archivo: {info.channels}  ·  canal usado: {CANAL}")
print(f"Duración: {info.duration_s:.2f} s  ·  pico normalizado: {info.peak:.3f}")
need = INT_S + TAU_MAX
assert len(x) / fs >= need, f"el audio dura {len(x)/fs:.2f} s y hace falta al menos {need:.2f} s (INT_S + TAU_MAX)"
""")

md(r"""
## 3 · Cálculo y tabla

Un cuadro por fila. Los tiempos están en **ms**, igual que la planilla de Sato; `time_s` es el inicio del cuadro.
`taue_R` es el coeficiente de correlación de la regresión (se acepta si $R>0{,}85$); `taue_R = 0` indica que no hubo
regresión válida y $\tau_e$ es el primer retardo con $\phi<0{,}1$ (cuadros sin correlación, p. ej. ruido).

**Dos formas de calcular $\tau_e$** (las dos ajustan una recta, en dB, a los picos de la ACF y la extrapolan a $-10$ dB):

- `taue_ms` = **método iterativo de Sato & Wu (2011)**, el del software de Sato. Los picos se toman en ventanas de
  3 a 50 ms y el ajuste cubre hasta ~100 ms o más.
- `taue_kato_ms` = **método de Kato et al. (2006)** (*J. Temporal Des. Arch. Environ.* 6(1), p. 38 y Apéndice C), leído del
  paper original. Los picos se toman una vez por período $\tau_1$, entre 0 y 50 ms y solo mientras estén por encima de
  $-5$ dB (la "parte inicial" de la ACF). `taue_kato_n` es la cantidad de puntos usados (mínimo 2). **No es parte del
  software de Sato** y mi implementación no está validada contra los valores de ese trabajo (que usa voces cantadas).
  Decisiones mías: tomo el "primer pico mayor" como el de $\tau=0$ (0 dB, como se ve en su Fig. C1) y el pico de cada
  período como el máximo de $\phi$ en $k\tau_1\pm\tau_1/2$.
""")
code(r"""
res = running_acf_parameters(x, fs, int_s=INT_S, tmax=TAU_MAX, step=PASO, a_weight=FILTRO_A,
                             mintau1=TAU1_MIN, maxtau1=TAU1_MAX, wphi_level=NIVEL_W, refine=REFINAR_PICO)
cols = ["time_s", "phi0_db", "tau1_ms", "phi1", "wphi0_ms", "taue_ms", "taue_R", "delta_ms", "taue_kato_ms", "taue_kato_n"]
tabla = pd.DataFrame({c: res[c] for c in cols})
tabla.index.name = "cuadro"
pd.set_option("display.float_format", lambda v: f"{v:,.4f}")
display(tabla)
""")

md("### Resumen estadístico")
code(r"""
resumen = tabla.drop(columns=["time_s", "delta_ms"]).agg(["mean", "median", "std", "min", "max"]).T
display(resumen)
print(f"{len(tabla)} cuadros; τe obtenido por regresión en {(tabla['taue_R'] > 0).sum()}.")
""")

md("## 4 · Gráficos")
md("### 4.1 Forma de onda")
code(r"""
t = np.arange(len(x)) / fs
fig, ax = plt.subplots(figsize=(11, 2.8))
ax.plot(t, x, lw=0.4)
ax.set(xlabel="tiempo [s]", ylabel="amplitud", title=f"Forma de onda ({Path(info.path).name})", xlim=(0, t[-1]))
ax.grid(alpha=0.3); fig.tight_layout(); plt.show()
""")

md(r"""
### 4.2 Espectrograma (toda la señal)

$$S(f,t)=\Big|\sum_{n} x[n+m]\,w[n]\,e^{-j2\pi f n/f_s}\Big|^2,\qquad L_S=10\log_{10}S$$

con $w$ una ventana de Hann de `VENTANA_ESPEC_MS`. La ventana se convierte a muestras con la $f_s$ del archivo, así que funciona
con cualquier frecuencia de muestreo. Resolución en frecuencia $\Delta f\approx 1/T_w$ y en tiempo $\approx T_w$ (compromiso tiempo-frecuencia).
El eje de tiempo coincide con el de la forma de onda y abarca toda la duración del archivo.
""")
code(r"""
from scipy.signal import spectrogram
nper = int(round(VENTANA_ESPEC_MS / 1000 * fs))
nper = min(nper, len(x))
f_s, t_s, Sxx = spectrogram(x, fs=fs, window="hann", nperseg=nper, noverlap=int(nper * SOLAPE_ESPEC), mode="psd")
L = 10 * np.log10(np.maximum(Sxx, 1e-20))
vmax = L.max()
fig, ax = plt.subplots(figsize=(11, 4))
im = ax.pcolormesh(t_s, f_s, L, shading="auto", cmap="magma", vmin=vmax - RANGO_DB_ESPEC, vmax=vmax)
fmax = F_MAX_ESPEC or fs / 2
if ESCALA_F_LOG:
    ax.set_yscale("log"); ax.set_ylim(max(20, f_s[1]), fmax)
else:
    ax.set_ylim(0, fmax)
ax.set(xlabel="tiempo [s]", ylabel="frecuencia [Hz]", xlim=(0, len(x) / fs),
       title=f"Espectrograma (ventana {nper / fs * 1000:.1f} ms, Δf ≈ {fs / nper:.1f} Hz, toda la señal de {len(x) / fs:.1f} s)")
fig.colorbar(im, label="densidad espectral de potencia [dB]"); fig.tight_layout(); plt.show()
""")

md(r"""
### 4.3 Correlograma corrido

Cada columna es $\phi(\tau)$ de un cuadro; el color es su valor (1 = idéntica a sí misma, 0 = sin correlación).
Las crestas horizontales en $\tau_1, 2\tau_1,\dots$ indican una altura tonal estable.
""")
code(r"""
y = a_weighting(x, fs) if FILTRO_A else x
cg = running_nacf(y, fs, int_s=INT_S, tmax=TAU_MAX, step=PASO)
fig, ax = plt.subplots(figsize=(11, 4))
t_ext = [cg.t[0], cg.t[-1] + PASO, 0, TAU_MAX * 1000]
im = ax.imshow(cg.phi.T, aspect="auto", origin="lower", extent=t_ext, cmap="RdBu_r", vmin=-CLIM_CORRELOGRAMA, vmax=CLIM_CORRELOGRAMA)
ax.set(xlabel="inicio del cuadro [s]", ylabel="retardo τ [ms]", ylim=(0, TAU_MAX_GRAF_MS), title="Correlograma corrido φ(τ)")
fig.colorbar(im, label="φ(τ)"); fig.tight_layout(); plt.show()
""")

md("### 4.4 Evolución temporal de los factores")
code(r"""
fig, axs = plt.subplots(6, 1, figsize=(11, 13), sharex=True)
tt = tabla["time_s"]
series = [("phi0_db", "Φ(0) = 10·log₁₀Σx² [dB]" + (" (escala int16 Sato)" if ESCALA_SATO_INT16 else " (x en ±1)")),
          ("tau1_ms", "τ₁ [ms]"), ("phi1", "φ₁"), ("wphi0_ms", "W_φ(0) [ms]"), ("taue_ms", "τₑ método Sato [ms]")]
for ax, (c, lab) in zip(axs, series):
    ax.plot(tt, tabla[c], "o-", ms=3, lw=1)
    ax.set_ylabel(lab); ax.grid(alpha=0.3)
ax_sato, ax_kato = axs[4], axs[5]
bajo = tabla["taue_R"] <= 0
if bajo.any():
    ax_sato.plot(tt[bajo], tabla["taue_ms"][bajo], "rx", label="sin regresión (φ<0,1)")
    ax_sato.legend(fontsize=8)
pos = tabla["taue_ms"][tabla["taue_ms"] > 0]
if len(pos) and pos.max() / pos.min() > 50:   # τe con mucha dispersión (cuadros sin regresión): escala logarítmica
    ax_sato.set_yscale("log")
ax_kato.plot(tt, tabla["taue_kato_ms"], "s-", ms=3, lw=1, color="tab:green")
ax_kato.set_ylabel("τₑ método Kato [ms]"); ax_kato.grid(alpha=0.3)
ax_kato.set_xlabel("inicio del cuadro [s]")
axs[0].set_title("Factores de la ACF cuadro a cuadro")
fig.tight_layout(); plt.show()
""")

md("### 4.5 ACF promedio y distribución de los factores")
code(r"""
fig = plt.figure(figsize=(12, 3.6))
gs = fig.add_gridspec(1, 5, width_ratios=[3, 1, 1, 1, 1])
ax = fig.add_subplot(gs[0])
ax.plot(cg.tau * 1000, cg.phi.mean(axis=0), label="promedio de cuadros")
ax.fill_between(cg.tau * 1000, cg.phi.min(axis=0), cg.phi.max(axis=0), alpha=0.2, label="mín–máx")
ax.set(xlabel="τ [ms]", ylabel="φ(τ)", title="ACF normalizada", xlim=(0, TAU_MAX_GRAF_MS)); ax.legend(fontsize=8); ax.grid(alpha=0.3)
for k, (c, lab) in enumerate([("tau1_ms", "τ₁ [ms]"), ("phi1", "φ₁"), ("wphi0_ms", "W_φ(0) [ms]"), ("taue_ms", "τₑ [ms]")], start=1):
    ax = fig.add_subplot(gs[k])
    ax.boxplot(tabla[c].dropna(), widths=0.6); ax.set_xticks([]); ax.set_title(lab, fontsize=10); ax.grid(alpha=0.3)
    if c == "taue_ms": ax.set_yscale("log")
fig.suptitle("ACF promedio y dispersión de los factores entre cuadros", y=1.0)
fig.tight_layout(); plt.show()
""")

md(r"""
### 4.6 Detalle de cuadros

Elegí los cuadros en `CUADROS_DETALLE`. Para cada uno se muestra $\phi(\tau)$ con $\tau_1,\phi_1$ y $W_{\phi(0)}$, y la envolvente
en dB con los máximos locales usados en la regresión y la recta extrapolada hasta $-10$ dB, cuya intersección es $\tau_e$
(si hubo regresión; si no, se marca el retardo de respaldo en que $\phi<0{,}1$).
""")
code(r"""
for CUADRO in CUADROS_DETALLE:
    f = tabla.loc[CUADRO]
    phi = cg.phi[CUADRO]; tau_ms = cg.tau * 1000
    fig, axs = plt.subplots(1, 2, figsize=(12, 3.8))

    ax = axs[0]
    ax.plot(tau_ms, phi, lw=1)
    ax.plot(f.tau1_ms, f.phi1, "ro", label=f"τ₁={f.tau1_ms:.3f} ms, φ₁={f.phi1:.3f}")
    ax.hlines(NIVEL_W, 0, f.wphi0_ms / 2, colors="g", lw=2, label=f"W_φ(0)/2={f.wphi0_ms / 2:.3f} ms")
    ax.set(xlabel="τ [ms]", ylabel="φ(τ)", title=f"Cuadro {CUADRO} (inicio {f.time_s:.2f} s, ventana {INT_S * 1000:g} ms)",
           xlim=(0, min(TAU_MAX_GRAF_MS, tau_ms[-1])))
    ax.legend(); ax.grid(alpha=0.3)

    ax = axs[1]
    lg = 10 * np.log10(np.maximum(np.abs(phi), 1e-12))
    ax.plot(tau_ms, lg, lw=0.6, color="0.6", label="10·log₁₀|φ|")
    if f.taue_R > 0:
        d = f.delta_ms / 1000
        n_win = 9 if f.delta_ms <= 20 else {30: 5, 40: 4, 50: 3}[int(round(f.delta_ms))]
        tp, vp = regression_points(lg, fs, d, n_win)
        a, b = np.polyfit(tp, vp, 1)
        ax.plot(tp * 1000, vp, "ko", ms=4, label=f"máximos (Δ={f.delta_ms:.0f} ms, R={f.taue_R:.3f})")
        tx = np.array([0, min(f.taue_ms * 1.1, tau_ms[-1])]) / 1000
        ax.plot(tx * 1000, a * tx + b, "r-", label="regresión")
    ax.axhline(-10, color="b", ls="--", lw=0.8)
    ax.axvline(f.taue_ms, color="b", ls=":", label=f"τₑ={f.taue_ms:.2f} ms" + ("" if f.taue_R > 0 else " (respaldo)"))
    ax.set(xlabel="τ [ms]", ylabel="dB", title="Envolvente y τₑ", ylim=(-40, 3), xlim=(0, tau_ms[-1]))
    ax.legend(fontsize=8); ax.grid(alpha=0.3)
    fig.tight_layout(); plt.show()
""")

md("## 5 · Guardar la tabla")
code(r"""
Path(CARPETA_SALIDA).mkdir(parents=True, exist_ok=True)
base = Path(CARPETA_SALIDA) / (Path(info.path).stem + "_acf")
tabla.to_csv(base.with_suffix(".csv"), float_format="%.6g")
resumen.to_csv(str(base) + "_resumen.csv", float_format="%.6g")
print("Guardado:", base.with_suffix(".csv").resolve())
# Excel (opcional, requiere openpyxl):  tabla.to_excel(base.with_suffix(".xlsx"))
""")

md(r"""
## Notas

- **Bits y escala.** La señal se normaliza a $[-1,1)$ sea cual sea el formato, así que $\Phi(0)=10\log_{10}\sum x^2$ no depende de los bits. Con `ESCALA_SATO_INT16 = True`
  se reproduce la escala de Sato para un WAV de 16 bits ($\Phi(0)$ + 90,31 dB). Sato lee los enteros crudos del archivo
  (`scipy.io.wavfile.read`), así que su $\Phi(0)$ cambia con el formato; acá no. $\tau_1$, $\phi_1$, $W_{\phi(0)}$ y $\tau_e$
  no dependen de la escala.
- **$\tau_e$ es estadístico.** Con cuadros de pocos segundos puede fluctuar bastante entre cuadros; mirá la mediana
  (ver notebook 01, sección 10).
- **Resolución.** $\tau_1$ y $W_{\phi(0)}$ tienen resolución de $1/f_s$. Con `REFINAR_PICO = True` $\tau_1$ se interpola.
- **Calibración.** $\Phi(0)$ es relativo al archivo. Para dB SPL hace falta la calibración del registro, que no está acá.
""")

nb = nbf.v4.new_notebook(cells=cells)
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, out)
print("escrito", out)
