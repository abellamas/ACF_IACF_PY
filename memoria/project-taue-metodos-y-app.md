---
name: taue-metodos-y-app-acf
description: "Qué se averiguó el 10 y 11/11/2026 sobre cómo calcular τe (Sato, Kato, directo), con citas y números, y los cambios sin commit en la aplicación ACF_IACF_PY"
metadata:
  node_type: memory
  type: project
  originSessionId: dc519784-e615-4c95-ae21-d0e91e5420a7
  modified: 2026-11-11T06:16:59.175Z
---

Trabajo del 10 y 11/11/2026 en `C:\Users\abell\Documents\UNTREF\2026 2C\Paisaje Sonoro\code\ACF_IACF_PY`, rama `fork-acf-iacf` (nunca `main`). El venv se reinstaló el 10/11 con `pip install -e ".[app,dev]"` porque apuntaba a la ruta vieja. La app se abre con `.venv\Scripts\activate` y `python -m acfiacf.app`. 132 tests pasan.

**Lo que dicen las fuentes (leídas, no de memoria).**
- Ando (1998, p. 8 y 12) y Soeta (2015, sec. 3.2, p. 56). τe es el retardo donde la envolvente de la ACF normalizada llega a −10 dB, y se obtiene prolongando la recta ajustada a la parte inicial, entre 0 dB en el origen y −5 dB. Es lo que hace Kato (2006).
- Kitamura, Sato, Shimokura y Ando (2002, ruido de inodoro) usa la regla de 0 a −5 dB. Sato, You y Jeon (2007, heladeras) dibuja la recta desde el origen (Fig. 12b).
- Sato y Wu (2011). Método iterativo para música orquestal (τe de 12 a 4614 ms). Δτ de 3 a 10 ms, se queda con el de mayor R, y si R < 0,85 prueba 20 a 50 ms. Saltea el primer tramo porque algunos cuadros tienen un pico prominente en τ = 0 (p. 434). Dice que el rango de Δτ puede cambiarse para señales más variadas. Concluye que hay que usar regresión de picos.
- Encabezado de `sato/acftaue_GUI.m`. El programa es para música y NO es adecuado para habla, ruido de banda ancha ni sonidos impulsivos, por su τe más corto. Criterio R > 0,85 y revisión manual de cada cuadro. No descarta cuadros solo.
- Las exclusiones de −30 dB del paper de 2011 no están en ningún código.
- Sato (2014, AES) busca τ1 hasta 30 ms. La app usa 20 ms por defecto, falta revisar.

**Números medidos (60 s, oído L, 2T = 2 s, paso 0,1 s).**
- Con filtro A la ACF cae bajo −10 dB en 0,16 ms y no vuelve. Mediana de τe Sato 0,16 ms, porque casi todo es el respaldo directo. Cuadros con regresión, 197 de 579 en STE-003 (179 con R ≥ 0,85) y 167 en STE-007.
- Con Z, mediana Sato 57 ms (STE-003) y 147 ms (STE-007), Kato 6 y 8,5 ms. En Z Sato sigue picos lentos reales de los graves, no "el piso" (eso lo dije mal).
- Incluir la primera ventana en Sato empeora en A (mediana 68,8 y 14,2 ms, rectas falsas entre el origen y el piso). No usarla.
- Resta de la media global o por cuadro casi no cambia nada. Usar global.
- DPA 4060, respuesta en graves −3,5 dB en 50 Hz y −12 dB en 20 Hz. No corregir, informarlo como limitación.

**Postura de Abel.** Hace falta una regresión. El directo solo y "Kato + directo" no le sirven (la combinación no está en ningún trabajo). Última recomendación mía, ponderación A con la fila "τe Sato (R ≥ Rmín)", informando cuántos cuadros tienen valor. Los libros apoyan Kato. Sigue abierta la pregunta para Sato sobre qué usar en ruido urbano.

**Errores míos a no repetir.** Cambié tres veces de recomendación por opinar antes de leer las fuentes. La regla "se queda bajo −10 dB durante W ms" la inventé yo, descartada.

**Cambios en la app, sin commit (7 archivos).**
- Casilla "Incluir la primera ventana Δτ" (`taue_first_window`, por defecto destildada).
- Filas "R de Sato" y "R de Kato" (`taue_sato_R`, `taue_kato_R`), ACF_PARAMS pasó de 10 a 12.
- `kato_points`, `sato_points` y `LONG_DELTAS` en `acf_factors.py`.
- Gráficos sin arrastre (`ZoomViewBox`). Rueda vertical zoom en Y, horizontal o con Mayús zoom en X.
- Eje Y con al menos 4 etiquetas y hasta 3 decimales (`DecimalAxis`).
- Cuadrados verdes (`theme.FIT`) sobre los máximos de la regresión en el detalle de la ACF, con la recta, para Sato y Kato. `store_tau_ms` pasó a 200.

**Pendiente.** Correr los 10 audios asociados, elegir el minuto en los audios largos, que Abel pruebe los gestos en su touchpad, commit cuando él lo diga. Imágenes explicativas en `resultados\explicacion_taue\` (3 casos por 5 imágenes, con `generar.py`, no versionadas).

Ver [[feedback-explicar-paso-a-paso]] y [[asociacion-audios-estado-11-11]].
