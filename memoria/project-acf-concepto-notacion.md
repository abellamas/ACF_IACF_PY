---
name: project-acf-concepto-notacion
description: Lo que se explicó de la ACF/NACF (definiciones, notación Soeta vs Ando, 2T, paso, solapamiento) con las referencias exactas de los libros; sirve para retomar la clase
metadata:
  type: project
---

Abel (estudiante, Paisaje sonoro) está aprendiendo el concepto paso a paso en `ACF_IACF_PY\notebooks\04_paso_a_paso.ipynb`. Orden seguido (2026-10-20 a 22): correlación (suma de productos) → Pearson → autocorrelación (señal contra sí misma desplazada) → lineal con ceros vs circular → Wiener–Khinchin y convolución con x(−t) → integral continua → ventana 2T → NACF → factores → filtro A → oído izquierdo (ll) → paso y solapamiento.

**Fórmulas (Soeta 2015, *Neurally Based Measurement and Evaluation of Environmental Noise*, sec. 3.2, ec. 3.2 y 3.3, p. 53 del libro):**
- Φ(τ; s, T) = (1/2T) ∫_{s−T}^{s+T} p'(t) p'(t+τ) dt ; φ(τ; s, T) = Φ(τ; s, T) / sqrt( Φ(0; s, T) Φ(0; s+τ, T) ).
- p'(t) = p(t) * s_e(t); s_e = respuesta al impulso de una red de ponderación A. Subíndices ll / rr = oído izquierdo / derecho (IACF = lr).
- `s` = running step = centro de la ventana; `T` = mitad de la ventana (2T = integration interval); τ = retardo. Φ mayúscula = ACF sin normalizar (de ahí sale Φ(0), el nivel); φ minúscula = NACF (sin nivel, φ(0)=1, |φ|≤1).
- Ando 1998 (eq. 3.10/3.11) y Sato&Wu 2011 (eq. 1 y 2): t = posición de la ventana, s = variable de integración.
- Nuestra convención de ventanas: s_k = T + k·Rs, k=0,1,…; la última cumple s ≤ D − T − τmax (D = duración). El software de Sato muestra como tiempo el INICIO de la ventana, (z−1)·runstep, no el centro. IRN (D=2 s, 2T=0,05, Rs=0,01, τmax=0,2): 176 ventanas.
- Solapamiento = (2T − Rs)/2T; Rs<2T hay solapamiento, Rs=2T contiguas, Rs>2T huecos.

**Recomendaciones de los libros (verificadas en los PDF):**
- Soeta sec. 3.3 (p. 59–60, ec. 3.6): (2T)r ≈ 30·(τe)min, con (τe)min = mínimo de τe de la ACF corrida; (2T)r para música 0,5–5 s, vocales 50–100 ms, consonantes 5–10 ms. Se obtuvo de juicios de sonoridad sucesivos (Mouri et al. 2001; 2T de 0,1 a 2 s, intervalo 0,1 s). El paso "no es tan crítico": Rs = K2·(2T)r, K2 entre 1/4 y 1/2.
- Ando 1998 (cap. 3, Tabla 3.1 y p. 12–13): método recomendado: (τe)min = mínimo de ACF cortas móviles con **2T = 2 s y paso 100 ms**; 2T = 0,5–5 s es el "presente psicológico" (Fraisse 1982); (τe)min estable con 2T entre 0,5 y 2,0 s (Fig. 3.6). No encontré justificación del 100 ms ni explicación fisiológica del solapamiento. No leí Mouri&Ando 1998 ni Ando-Okano-Takezoe 1989 (citados), ni los capítulos de MEG de Soeta.
- τmax: no hay regla en los libros; en el software, acfGUI por defecto 0,05 s y acftaue_GUI fijo 0,2 s (para τe hace falta ≥0,2 s o MATLAB falla).

**Ejemplo numérico usado:** A = 1,2,3,2,1. Autocorrelación lineal (con ceros, τ=−4..4): 1,4,10,16,19,16,10,4,1 (= A∗A porque A es simétrico); NACF dividida por R(0): 1; 0,84; 0,53; 0,21; 0,05. Con media restada (como frame_nacf): 1; 0,06; −0,67; −0,11; 0,23. Circular: 19,17,14,14,17.

**Figuras para explicar** (en `C:\Users\abell\Documents\UNTREF\2026 2C\ACF_IACF\`, fuera del repo): `ventana_deslizante.png` (seno 1 Hz, 2T=2 s, Rs=1 s, 4 ventanas) y `correlograma_armado.png` (seno 1→2 Hz: ventanas, curvas φ(τ), correlograma). Los scripts que las generaron estaban en el scratchpad de la sesión y ya no existen: hay que rehacerlos si se quieren modificar.

**Pendiente de la clase:** dibujar la ventana con su copia desplazada τ; seguir con τ1 y φ1 de la NACF; Wφ(0); τe; (τe)min con un audio largo (cello 49 s o batería 34 s en `prueba_matlab`); el IRN no sirve para (τe)min. Ver [[feedback-estilo-explicaciones]] y [[project-acf-iacf-py-estado]].
