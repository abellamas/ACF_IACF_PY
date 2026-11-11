---
name: project-app-acf-iacf
description: Aplicación PyQt de ACF/IACF y capa analysis.py (6/11/2026), validación con grabaciones reales contra MATLAB y la decisión abierta sobre τe
metadata:
  type: project
---

El 6/11/2026 Abel pidió un programa propio con PyQt para obtener todos los factores de la ACF y la IACF con su variabilidad. Repo `ACF_IACF_PY`, rama `fork-acf-iacf`, en esta PC en `C:\Users\abell\Documents\UNTREF\2026 2C\ACF_IACF_PY`. Commiteado y empujado el 6/11 como `0e900ff` a `origin/fork-acf-iacf` (commits y push los decide Abel, [[feedback-guardar-y-commitear]]). Desde el 7/11 la copia de Sato vive dentro del repo en `sato/`, sin commitear.

**Archivos nuevos.** `src/acfiacf/analysis.py` (pipeline, resumen, CSV largo y ancho), `src/acfiacf/eq.py` (FIR de los DPA, reimplementado porque el script original está en otra PC), `src/acfiacf/app/` (interfaz), `tests/test_analysis.py`, `tests/referencia_matlab/reales/`, `data/dpa4060/`, `data/mediciones_31_oct.csv`. Se abre con `python -m acfiacf.app`. Detalle en `docs/validacion_MATLAB.md`.

**Validado corriendo MATLAB sobre STE-001 y STE-007 (60 s).** ACF y IACF coinciden. Se corrigió un error real, tau_e usaba φ1 para decidir la regresión y `calculatetaue.m` usa el máximo tras el primer cruce (en Z daba 401 cuadros de más sin regresión).

**Corrección a lo que dije antes.** Los cuadros con R = 0 NO hay que descartarlos, son la definición directa de τe (φ < 0,1) y en A son 45 a 91 % de los cuadros. Sólo hay que pasarlos a ms si vienen de MATLAB.

**Decisión abierta de Abel, τe.** Los factores de la IACF caen dentro de Hermida (2019), τe no. Con el método iterativo de Sato en Z sale 10 a 100 veces mayor (mediana 39 a 152 ms contra 2 a 11 ms) porque la regresión ajusta el piso. Kato se acerca pero da valor en pocos cuadros. Hermida cita Sato y Wu (2011) sin decir qué método usó. (τe)min en A da 0,04 a 0,1 ms, así que (2T)r = 30·(τe)min no sirve ahí; en Z da unos 0,4 s.

**Otras decisiones abiertas.** Ponderación A o Z, 2T de la IACF (2 s o 30 ms), elegir el minuto de escucha en los audios de más de un minuto (la lista trae inicio 0), confirmar que la ganancia de STE-000 (48 kHz, 24 bits) fue la misma que la de las grabaciones (44,1 kHz, 16 bits), comparar niveles con PS2 a PS10 cuando estén.

**Rutas.** La memoria [[memory-location]] nombra `Paisaje Sonoro\code\ACF_IACF_PY`, que es de la otra PC. Ver [[project-acf-concepto-notacion]] y [[project-sato-acf-resta-media-y-taumax]] (resta de la media ya medida, casi no cambia nada).

**Cierre del 6/11, 1 am.** La app abre y analiza (20 s de STE-001 y STE-007 por el worker; 60 s sin probar en la app). Exporta .xlsx con `write_excel` y CSV. Tiene selector "Método de τe" (`taue_method`): `sato` por defecto o `kato` (Kato con respaldo directo); las demás variantes se muestran siempre. Doc en `src/acfiacf/app/doc/`. Elegir método sigue siendo decisión de Abel, sin elegirlo sólo porque se acerque a Hermida. Falta probar a mano arrastrar WAV, diálogos, dos archivos de calibración, EQ y la opción Kato en pantalla. Stash en `main` con el nombre del kernel del notebook 04, se puede borrar.

**Mono (6/11).** La app acepta WAV mono a pedido de Abel: sólo ACF, canal `M` (`Result.ears`, `Result.mono`), pestaña IACF deshabilitada y `iacf = None`. Con más de dos canales da error. Con calibración de dos canales distintos usa la del canal izquierdo y avisa.
