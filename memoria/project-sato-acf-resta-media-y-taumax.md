---
name: project-sato-acf-resta-media-y-taumax
description: Lo verificado leyendo ACF.py de Sato sobre τmax, el segmento, el normalizador y la resta de la media por segmento; criterio de Abel y comparación pendiente
metadata:
  type: project
---

Leído el 24/10/2026 en `Software Sato\ACF_IACF\ACF.py` (solo lectura, no se ejecutó en esa consulta).

**Coincide con Soeta ec. 3.2 y 3.3.**
- Cada ventana carga un segmento de `dl = (int_val + tmax) * fs` muestras, con `int_val` = 2T. La copia desplazada puede salir de la ventana hasta τmax. Los valores por defecto son int_val 1 s, runstep 0,1 s, tmax 0,2 s, maxtau1 0,02 s.
- El numerador pone `dat2` en cero después de `int_val` y correlaciona por FFT sin recorte circular, porque m < tmax. El normalizador arranca con la energía de la ventana y va quitando `dat[lag]²` y sumando `dat[int_val+lag]²`, o sea la media geométrica de las energías en s y en s+τ.
- Filtro A antes de todo.
- τmax en sí solo define hasta qué retardo se calcula. Los valores de φ en cada retardo no dependen de él, salvo por lo siguiente.

**Lo discutible.** Resta la media de cada segmento de 2T + τmax (`dat[:, i] - np.mean(dat[:, i])`), no la de toda la señal. Soeta no menciona esa resta. Hace que φ dependa un poco de τmax y de la ventana. Con el filtro A delante el efecto debería ser chico, pero no se midió.

**Criterio de Abel.** Restar la media una sola vez a toda la señal y recién después recortar ventanas. Claude coincide (más coherente con la definición, sin dependencia de la ventana).

**Pendiente.** Cuando se arme el código del paquete, comparar las dos formas de restar la media contra Sato y medir la diferencia. Otras limitaciones del programa de Sato están en [[project-codigo-acf-iacf]]. No tocar su carpeta ([[feedback-sato-solo-lectura]]).
