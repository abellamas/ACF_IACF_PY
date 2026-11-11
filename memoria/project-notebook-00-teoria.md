---
name: project-notebook-00-teoria
description: Estado y convenciones del notebook 00_Teoria.ipynb (secciones 1 a 10, ACF largo plazo y primera ventana móvil), reconstruido el 24/10/2026
metadata:
  type: project
---

`notebooks/00_Teoria.ipynb` en `C:\Users\abell\Documents\UNTREF\2026 2C\Paisaje Sonoro\code\ACF_IACF_PY` (rama `fork-acf-iacf`). El 24/10/2026 se perdió parte del trabajo de Abel (ver [[feedback-guardar-y-commitear]]) y se reconstruyó, así que los textos de las secciones 9 y 10 y la tabla de símbolos son de Claude y pueden diferir de lo que Abel había escrito.

**Secciones.** 1 definición, 2 ejemplo con x = [1, 2, 3, 4], 3 solo n ≥ 0, 4 remover DC offset, 5 modos full / valid / same, 6 con scipy, 7 normalizada, 8 en dB, 9 ACF de largo plazo (Long Term) con la señal repetida a 92 muestras, 10 ACF corrida (una sola ventana por ahora).

**Convenciones que pidió Abel.**
- `n` = índice de muestra, `m` = retardo (desplazamiento) en muestras. R_xx[m] = Σ x[n] x[n+m].
- `s` = muestra central de la ventana (running step, como Soeta), `T` = mitad de la ventana, `2T` = duración. Ventana n = s−T … s+T−1.
- Gráficos con `stem`, ejes rotulados, título y grilla. En dB las líneas parten desde el piso del gráfico (`bottom=-30` o `-40`) y se grafica 10·log10|φ|.
- La sección 9 lleva la integral de largo plazo Φ(τ) = lim 1/2T ∫ x(t) x(t+τ) dt, su pasaje a sumatoria (fs se cancela, Φ[m] ≈ R_xx[m]/N) y la explicación de que una señal periódica diverge sin el promedio y que con N finito los picos bajan como (N−m)/N.
- La sección 10 sigue la ec. 3.2 y 3.3 de Soeta. La copia desplazada x[n+m] sale de la ventana y se normaliza por la media geométrica Φ[0; s, T] · Φ[0; s+m, T]. Verificado a mano para m = 0, 1, 2, 4 (φ = 1, −0,131, −0,60, 1).

**Pendiente de la clase.** Mover s para armar la ACF corrida completa y el correlograma, y recién después τ1, φ1, Wφ(0), τe. Abell preguntó si τe se calcula sobre la long term. En Soeta cap. 3 se saca de la ACF corrida y de ahí sale (τe)min. No se leyó si Ando 1998 lo hace sobre toda la señal.

**Detalle técnico.** El notebook se regenera y ejecuta con nbformat y nbclient del `.venv`. Si está abierto en VS Code hay que cerrarlo sin guardar antes de reabrirlo para que no pise el archivo. Ver [[project-sato-acf-resta-media-y-taumax]] y [[project-acf-concepto-notacion]].
