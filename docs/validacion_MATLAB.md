# Validación contra el software de Sato en MATLAB

Se ejecutó el código MATLAB original de Sato (R2026b, con Signal Processing Toolbox) **sin la GUI y sin modificar nada de su carpeta**:
`scripts/matlab/run_acf.m` y `run_iacf.m` repiten el bucle de `acfGUI.m`, `acftaue_GUI.m` e `iacf_GUI.m` y llaman a sus funciones
tal cual (`correlogram.m`, `acffactor1.m`, `acffactor2.m`, `calculatetaue.m` + `regpoints.m`, `calculateiacf.m`, `iacffactor.m`,
`afilter.m`). Estímulos: los 20 WAV de `data/estimulos/` y `IRN_base2_pert32.wav`. Resultados guardados en `tests/referencia_matlab/`;
`tests/test_matlab_reference.py` los compara con este paquete (no hace falta tener MATLAB para correr los tests).

Para regenerarlos: definir `ACFIACF_SATO_DIR` (carpeta `ACF_IACF` de Sato), entrar a `scripts/matlab` y ejecutar
`matlab -batch "correr_validacion"`.

## Resultados (este paquete vs MATLAB)

| Factor | Diferencia máxima | Comentario |
|---|---|---|
| Φ(0) | < 5e-8 dB | `audioread` normaliza a ±1, igual que acá; el filtro A es equivalente |
| τ1 | < 1e-14 ms (idéntico) | |
| φ1 | < 3e-3 (típico 1e-4) | diferencia del filtro A (función de transferencia vs SOS) |
| Wφ(0) | < 1e-3 ms (típico 1e-4) | PCHIP sobre 2 puntos = interpolación lineal |
| τe, Δ elegido | igual en 588 de 592 cuadros con regresión (7 estímulos) | los 4 restantes son casi empates de R |
| τe (regresión, mismo Δ) | diferencia relativa: mediana 1e-4, percentil 95 = 1,5 %, máximo 81 % | 48 de 588 cuadros (8 %) difieren más del 1 %: 39 en el IRN, 7 en el ruido rizado; son regresiones de mala calidad (R mediana 0,53 contra 0,91 en el resto), donde una diferencia mínima de φ mueve mucho τe |
| τe (cuadros de respaldo) | idéntico (1e-14) | MATLAB lo devuelve en **segundos** |
| IACC | < 1.4e-3 | |
| τIACC | idéntico (salvo ruido independiente, ver abajo) | |
| W_IACC | idéntico con `width_method="matlab"` | |

## Hallazgos (verificados ejecutando MATLAB)

1. **audioread normaliza a [-1, 1]** sea cual sea la profundidad de bits: el MATLAB no tiene "16 bits fijos". El script de Python
   de Sato usa `wavfile.read` (enteros crudos) y su Φ(0) sale +90,31 dB más alto con un WAV de 16 bits.
2. **τe necesita `tau_max >= 0,2 s` en MATLAB.** Con 0,1 s, `regpoints.m` da `Index exceeds array bounds` cuando hace falta Δ ≥ 20 ms
   (en el IRN falló en 177 de 186 cuadros). Esta implementación no falla: usa las ventanas que entran.
3. **τe en unidades mezcladas también en MATLAB**: en los cuadros de respaldo (sin regresión), `calculatetaue.m` devuelve
   `acfplot(i,1)` (segundos), mientras que `regpoints.m` devuelve ms (`1000*...`). Esta implementación devuelve siempre ms.
4. **`ACF.py` ≠ MATLAB en un caso**: el `NameError: Delta` con ruido blanco es del script de Python; el MATLAB devuelve Δ = 0, R = 0 sin error.
5. **W_IACC en el script de Python de Sato tiene un desfase de una muestra** que no está en `iacffactor.m`: para picos angostos
   (ruido de banda ancha) el Python da ~0,0001 ms y MATLAB da 2 muestras (0,0454 ms a 44,1 kHz). Con `width_method="matlab"`
   este paquete coincide con MATLAB; `"sato"` reproduce el script de Python.
6. **La columna de tiempo del IACF** está mal solo en el script de Python (`runstep` reasignado); MATLAB usa `(z-1)*step`, correcto.
7. **MATLAB agrega ceros al final** del audio en `iacf_GUI.m` y calcula ~10 cuadros más (los últimos son parciales); acá solo se calculan cuadros completos.
8. **Ruido independiente**: con IACF sin pico claro, el máximo dentro de ±1 ms cae en otra muestra (la ventana de MATLAB está corrida
   una muestra); τIACC y W_IACC no coinciden en ~8 de 90 cuadros. Es inestable por naturaleza (IACC ≈ 0,02).
9. **Aviso numérico de MATLAB**: `bilinear` (en `adsgn.m`) avisa "Matrix is close to singular or badly scaled (RCOND ≈ 3e-31)". El
   filtro resultante coincide con el de este paquete en Φ(0) a 1e-8 dB, o sea que no afecta en la práctica.

## Cambios que salieron de esta comparación

- `regression_points` ahora trunca los límites de ventana con `floor` (igual que `regpoints.m`); con `round` algún máximo del borde caía
  en otra ventana y la diferencia de τe llegaba al 34 %–80 % en varios cuadros.
- Nuevo `width_method="matlab"` en `iacf_factors` / `running_iacf_parameters`.
- Corregido el docstring de `wphi0` (el PCHIP de MATLAB sobre 2 puntos es lineal, no distinto del Python).

## Lo que NO cubre

- No se corrió la GUI (gráficos, exportación a Excel); solo el cálculo.
- No hay señales reales (música, grabaciones binaurales) ni valores publicados de Ando/Sato para comparar.
- `elcfilter.m` (filtro ELC) no se probó: este paquete solo implementa el filtro A.
- El centroide espectral (`spcentroid.m`) no está implementado en este paquete.
- `tau_e_kato` (método de Kato, ver README/notebook 03) **no existe en MATLAB**; no tiene referencia en este software.
