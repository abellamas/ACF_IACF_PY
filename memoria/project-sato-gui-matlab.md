---
name: project-sato-gui-matlab
description: Cómo probar las GUIs de Sato (acfGUI, acftaue_GUI, iacf_GUI) en MATLAB, parámetros para el IRN y bugs encontrados
metadata:
  type: project
---

**Estado 2026-10-16:** el usuario abrió `acfGUI` y la calculó (anduvo; solo avisos "Matrix is close to singular" de `bilinear`, inofensivos, ya documentados). Faltaba comparar sus gráficos/valores con `tests/referencia_matlab/IRN_tmax200_ML.csv`, probar `acftaue_GUI` con éxito e `iacf_GUI`. No se cambió el tema oscuro todavía confirmado (se le explicó Settings → Colors → Light).

**Receta (en la Ventana de comandos de MATLAB):**
```
sato = '<...>\Software Sato\ACF_IACF'; addpath(genpath(sato))
cd('C:\Users\abell\Documents\UNTREF\2026 2C\ACF_IACF\prueba_matlab')   % carpeta con copias de los WAV (IRN_base2_pert32.wav y acf_resonador_f0_500Hz_taue20ms.wav)
acfGUI    % o acftaue_GUI / iacf_GUI
```
- Hay que hacer `cd` ANTES de abrir la GUI y elegir el WAV de esa misma carpeta: la GUI hace `audioread(fname)` con solo el nombre (sin carpeta) → "filename not found" si el WAV está en otra. (Pasó varias veces; el `cd` no se había aplicado.)
- No poner `scripts/matlab` en el path (su waitbar.m mudo taparía el real).
- Las GUIs escriben `acf_iniparam.txt` / `acftaue_iniparam.txt` en la carpeta actual (por eso trabajar en `prueba_matlab`, no en Sato ni en el repo). `acfGUI` usa por defecto 2T=1 s, paso 0,1, τmax 0,05 → se ve "roto"/borroso con el IRN.
- **Parámetros para el IRN:** 2T=0,05 s, paso=0,01 s, τmax=0,2 (fijo en acftaue_GUI), τ1 máx 0,02 / mín 0, Wφ(0)=0,5, filtro A. Enter en cada campo.

**Bugs de Sato encontrados en las GUIs:**
- `acftaue_GUI.m` (~l.170-185): `taumax` solo se asigna si `Delta ~= 0`; si el primer cuadro tiene Delta=0 → "Unrecognized function or variable 'taumax'". Con el IRN, 2T=0,05, paso 0,01/0,05 el primer cuadro da Delta=0,003 (no falla); el usuario lo vio fallar con otros valores/archivo (no se supo cuáles). Se ofreció preparar una copia corregida en carpeta de prueba (pendiente su respuesta).
- `acfGUI`: eje del correlograma rotulado "Delay time [s]" pero está en ms; time = inicio de ventana (por eso el eje llega a ~0,9 con 2T=1 s).
- El τe de Sato no es apto para este IRN (valores sin patrón).

Conceptos explicados al usuario: correlograma = tiempo × retardo × color φ(τ); τ1 (primer pico) ≠ τe (duración efectiva, φ cae a 0,1) ≠ τmax (parámetro); 2T = largo de ventana, running step = desplazamiento.

**How to apply:** retomar con la comparación GUI vs CSV; ofrecer copia corregida de acftaue_GUI; ver [[user-matlab-novato]] y [[feedback-sato-solo-lectura]].

**2026-10-20 a 22 (actualización):**
- Se hizo una **copia corregida de `acftaue_GUI`** (`.m` y `.fig`) en `...\ACF_IACF\prueba_matlab\` (el original de Sato intacto): eje vertical de τe automático (el original lo fija en [1 o 10, 1000] ms) y `taumax = 0.2` inicializado (arregla el error de `taumax`). MATLAB usa primero la carpeta actual, así que hay que hacer `cd` a `prueba_matlab` después del `addpath`; `which acftaue_GUI` debe mostrar esa carpeta. Sin probar con la GUI por parte del usuario (solo se chequeó sintaxis con checkcode).
- Al cerrar MATLAB se pierde el `addpath`: repetir `addpath(genpath(sato))` y el `cd` (o guardar un script `iniciar.m` en `prueba_matlab`).
- `prueba_matlab` ahora tiene los 20 WAV sintéticos + IRN + cello_dunning_kruger.wav (49 s) + drums_theblackcrown.wav (34 s) + ps_punto1_16_10_2026.wav (181 s, estéreo, 48 kHz).
- **El software NO calcula ni muestra (τe)min** (ni percentiles): el Excel de acftaue_GUI trae Time, taue[ms], R, Delta, tau_max[ms], intACF. Se saca a mano excluyendo los cuadros con R=0 (ahí τe viene en segundos).
- En acftaue_GUI, `Delta` = ancho de tramo de la regresión de τe (3–50 ms, el método iterativo elige el de mejor R); el running step es el campo `editstep`. `editint` = 2T; τmax fijo 0,2 s.
- Error "Array indices must be positive integers" en `correlogram.m` (ncol ≤ 0): pasa si 2T + τmax > duración del audio; hipótesis (no confirmada) de coma decimal: `str2double('0,05')` da 5 → escribir con punto.
- Con el IRN, 2T=1,8 y τmax=0,2 entra un solo cuadro y sin regresión (R=0, τe=0,136 ms de respaldo): no hay (τe)min.
