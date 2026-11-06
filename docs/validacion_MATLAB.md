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

## Validación con grabaciones reales (6/11/2026)

Se corrió el MATLAB de Sato sobre 60 s de `STE-001` (Mesitas) y `STE-007` (Calistenia), de la medición del 31/10 en Parque Los
Andes: 2T = 2 s, paso 0,1 s, τmax 0,2 s, ponderaciones A y Z, oídos L y R (579 cuadros de ACF por caso). Los resultados están en
`tests/referencia_matlab/reales/` y `tests/test_analysis.py` los compara con `analysis.analyze_recording` si las grabaciones del
Drive están disponibles.

| Factor | Diferencia máxima con MATLAB |
|---|---|
| Φ(0) | < 6e-8 dB |
| τ1 | 1 muestra (0,023 ms), en muy pocos cuadros |
| φ1 | < 9e-4 |
| Wφ(0) | < 1,4e-3 ms |
| τe, cuadros directos (R = 0) | los mismos cuadros en los 8 casos; idéntico (1e-13 ms) una vez que MATLAB está en ms |
| τe, Δ elegido | igual en 4631 de 4632 cuadros (el restante es un empate justo en R = 0,85) |
| τe, regresión con igual Δ | diferencia relativa mediana 2e-5 a 2e-4; máximo 24 % |
| IACC | < 4,5e-3 |
| τIACC | distinto en 3 a 34 de 580 cuadros; hasta 0,45 ms |
| WIACC | distinto en 7 a 103 de 580 cuadros; hasta 0,2 ms |

τIACC y WIACC difieren por la ventana de ±1 ms de MATLAB, corrida una muestra, y por el truncado de la copia desplazada, que baja
apenas a IACC y puede cambiar el pico cuando hay dos casi iguales. La cuenta de este paquete suma los N productos de la definición.

### Hallazgos de esta etapa

1. **Error corregido en τe.** `calculatetaue.m` decide si hace regresión con el máximo de φ desde el primer cruce por cero hasta τmax,
   no con el φ1 de `acffactor1.m` (hasta 20 ms y con ponderado exponencial). Este paquete usaba φ1. Con estímulos sintéticos no se
   notaba, pero con la grabación real en ponderación Z daba 401 cuadros sin regresión donde MATLAB da 0.
2. **Los cuadros con R = 0 son válidos.** Si φ queda bajo 0,1 después del primer cruce, τe es el primer retardo con φ < 0,1, que es la
   definición directa. En ponderación A es lo más común en estas grabaciones: de 45 % a 91 % de los cuadros, según la grabación y el oído. No conviene descartarlos, porque
   dejaría afuera justo los momentos sin eventos.
3. **Calibración.** La detección a 1000 Hz exactos perdía 0,15 dB con el `STE-000` de 53 s, porque el tono o el reloj de la grabación están
   apenas corridos. `rms_at` ahora busca la frecuencia exacta del tono.
4. **Resta de la media.** Restarla una vez a toda la señal o en cada cuadro casi no cambia nada: φ1 < 1,1e-4, τ1 igual, τe con diferencia
   relativa mediana de 1e-5 (hasta 24 % en cuadros inestables de ponderación Z). La aplicación usa por defecto una sola vez a toda la señal.
5. **Soeta (2015) y el software difieren en tres detalles de la IACF.**
   - **Normalización (ec. 3.7).** El libro usa Φrr(0; s+τ, T) y Sato la energía de la ventana sin correr. Con 2T = 2 s no importa (IACC
     hasta 1,3e-3). Con 2T = 30 ms sí: IACC hasta 0,08, y τIACC cambia en 13 de 600 cuadros en A y en 209 de 600 en Z.
   - **IACC (ec. 3.9).** El libro pide |φ|máx y Sato el máximo con signo. En `STE-007` A, el mínimo supera al máximo en módulo en 7 de 580 cuadros.
   - **Signo de τIACC (Fig. 3.12).** En Sato, τIACC < 0 si se retarda el oído derecho, y en el libro al revés. No afecta a rango ni a P90 − P10.
   Este paquete sigue al software de Sato en los tres.

### Comparación con los valores publicados por Hermida (2019, tablas 2-3, 2-4, 2-7 y 2-8)

Hermida usa ventana de 2 s y paso de 100 ms, en otras ciudades, así que esto es un control de orden de magnitud.

| Factor | Hermida | STE-001, 002, 003 y 007 (60 s, promedio L y R en ACF) |
|---|---|---|
| IACC mediana, A | 0,10 a 0,39 | 0,19 a 0,24 |
| IACC, Z | mínimos y máximos de 0,22 a 0,97 | medianas de 0,84 a 0,89 |
| τIACC rango, A | 0,03 a 1,75 ms | 1,00 a 1,72 ms |
| τe mediana, A | 1,0 a 2,1 ms | Sato 0,15 a 1,71 ms; Kato 0,68 a 2,75 ms |
| τe máximo, A | 1,2 a 42 ms | Sato 28 a 323 ms; Kato 0,69 a 77 ms |
| τe mediana, Z | 2,2 a 11 ms | Sato 39 a 152 ms; Kato 6,4 a 9,8 ms |
| τe máximo, Z | 8 a 46 ms | Sato 1224 a 12184 ms; Kato 38 a 88 ms |

Los factores de la IACF caen dentro de lo publicado. **τe no**: con el método iterativo de Sato en ponderación Z sale de 10 a 100 veces más
grande, porque la regresión ajusta el piso de la ACF, casi plano, y extrapola muy lejos. El método de Kato se acerca a Hermida, pero
sólo da valor en parte de los cuadros (5 a 226 de 579). Hermida cita a Sato y Wu (2011) sin decir cuál de sus tres métodos usó, y eso no se
pudo averiguar. Las grabaciones de este estudio son además en las orejas y al aire libre, con mucho contenido grave.

**Consecuencia.** El estadístico de τe depende fuertemente del método y de qué cuadros entran. La aplicación informa las tres variantes y
sus conteos. La elección queda abierta y hay que justificarla en el plan.

## Ecualización de los DPA 4060

`eq.py` reimplementa lo decidido el 17/10 porque el script original está en otra PC y no se pudo comparar con él. El FIR sigue la
corrección a menos de 0,5 dB entre 500 Hz y 16 kHz y vale 0 dB en 1 kHz. Con `STE-001` (A), cambia LAeq en −0,3 a −0,6 dB, IACC
mediana de 0,186 a 0,196 y P90 − P10 de τe de 1,7 a 4,3 ms.

## Lo que NO cubre

- La GUI de Sato (gráficos, exportación a Excel), que no se ejecutó con estos datos; solo el cálculo.
- No hay valores publicados de Ando o Sato con estas mismas grabaciones. Tampoco se compararon los niveles calibrados con el sonómetro,
  porque `sonometro\` todavía está vacía.
- `STE-000` (calibración) está en 48 kHz y 24 bits, y las grabaciones en 44,1 kHz y 16 bits. El nivel en dBFS no depende de eso, pero
  hay que confirmar que la ganancia de la grabadora fue la misma.
- `elcfilter.m` (filtro ELC) no se probó: este paquete solo implementa el filtro A.
- `spectral_centroid` no se comparó con `spcentroid.m`.
- `tau_e_kato` (método de Kato, ver README/notebook 03) **no existe en MATLAB**; no tiene referencia en este software.
