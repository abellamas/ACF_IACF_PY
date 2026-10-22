# Inventario: qué del programa de Sato (MATLAB) ya está en Python

Fuente leída, sin modificarla, en `Paisaje Sonoro\ACF_IACF` (`acfGUI.m`, `acftaue_GUI.m`, `iacf\iacf_GUI.m` y `subfolder\*.m`).
Estado al 22/10/2026.

| MATLAB | Qué hace | Python | Estado |
|---|---|---|---|
| `adsgn.m`, `afilter.m` | Ponderación A | `filters.a_weighting` | Ya estaba. Coincide con MATLAB (Φ(0) a 5e-8 dB). |
| `correlogram.m` | ACF normalizada corrida | `correlogram.running_nacf` | Ya estaba. |
| `acffactor1.m` | τ1 y φ1 | `acf_factors.tau1_phi1` | Ya estaba. τ1 idéntico, φ1 a 3e-3. |
| `acffactor2.m` (Wφ(0)) | Ancho al nivel 0,5 | `acf_factors.wphi0` | Ya estaba. |
| `acffactor2.m` ("for research purpose") | Anchos a los niveles 0,1 a 0,9 | `acf_factors.wphi0_levels` | **Portada.** Reusa `wphi0`; el 0,5 coincide con `wphi0`. |
| `calculatetaue.m`, `regpoints.m` | τe por regresión de los máximos (Sato y Wu 2011) | `acf_factors.tau_e` | Ya estaba, con la validación contra MATLAB (588 de 592 cuadros iguales). |
| `calculateiacf.m` | IACF normalizada | `iacf.frame_iacf` | Ya estaba. |
| `iacffactor.m` | IACC, τIACC, WIACC | `iacf.iacf_factors` (con `width_method="matlab"`) | Ya estaba. |
| `spcentroid.m` | Centroide espectral de cada cuadro | `spectrum.spectral_centroid` | **Portada.** Sin MATLAB para comparar (ver abajo). |
| `elcfilter.m` | Filtro ELC (curva de igual sonoridad), alternativa al filtro A | — | **Falta.** No se usa en el plan. |
| `exportXLS*.m` | Exportar a Excel | CSV de `notebooks/03` y de `scripts/analizar_punto.py` | Cubierto con CSV. |
| GUIs (`*.m`, `*.fig`) | Gráficos y botones | Notebooks y `scripts/analizar_punto.py` | No se porta la interfaz. |
| `ACF.py`, `IACF_RMSE_%LSD.py` (Python de Sato) | Ports de abril 2024 | `acfiacf.reference` (los corre como referencia) | Ya estaba. RMSE y %LSD están en `iacf.rmse` y `iacf.lsd_percent`. |

## Lo que se agregó para el plan de investigación (no está en el software de Sato)

| Módulo | Contenido |
|---|---|
| `point.py` | Calibración con el calibrador de 94 dB, resumen de cada serie con el rango y P90 − P10, ventana adaptativa de Soeta (2T = 30 · (τe)min) y `analyze_point`, que corre ACF por oído e IACF juntas. |
| `scripts/analizar_punto.py` | Abre un WAV binaural, calcula todo, compara el primer minuto con el registro completo y deja CSV y gráfico en `resultados/`. |
| `tests/test_point.py` | Las verificaciones sintéticas de la sección 5 del plan, a nivel del programa completo. |

## Qué falta o queda abierto

- **`elcfilter.m`.** Es un FIR por `firpm` con amplitud lineal por tramos (1024 puntos). `scipy.signal.remez` sólo acepta bandas
  de amplitud constante, así que habría que rediseñarlo y no se podría comprobar sin MATLAB. No se hizo porque el plan usa sólo ponderación A.
- **`spcentroid` sin referencia de MATLAB.** Se comprobó con un tono de 1 kHz (centroide 1000 Hz) y con ruido blanco (fs/4).
  Replica los valores por defecto de `pwelch`; la ventana de Hamming de `scipy` es periódica y la de MATLAB puede ser simétrica,
  una diferencia de orden despreciable en un cociente. Conviene compararlo en MATLAB cuando haya acceso.
- **`running_acf_parameters` no calcula el centroide ni los anchos de varios niveles** por cuadro; las funciones sueltas están,
  pero no hay una versión corrida (el plan no los usa).
- **Sin valores publicados** de Ando, Sato o Hermida para comparar con grabaciones reales.
- **El τe iterativo** de Sato se aparta de la teoría en estímulos que decaen en pocos milisegundos (ver `docs/validacion_MATLAB.md`).
  Con la ventana adaptativa puede salir un (τe)min dudoso en ruidos de banda ancha.
