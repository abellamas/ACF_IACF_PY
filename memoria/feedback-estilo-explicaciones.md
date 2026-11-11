---
name: feedback-estilo-explicaciones
description: Cómo explicarle ACF/IACF a Abel y cómo trabajar sus notebooks: hacer solo lo pedido, definir cada variable, usar la notación de su libro, preferir gráficos
metadata:
  type: feedback
---

Reglas que salieron de correcciones del usuario (2026-10-20 a 22):

1. **Hacer solo lo pedido.** Pidió el notebook 04 "paso a paso" empezando por levantar el audio y mostrar amplitud vs tiempo; agregué zoom, verificaciones con `wave`/`scipy`, conteo de cruces, README y un script generador, y se quejó ("no hiciste un montón de cosas que no te pedí"). Se dejó mínimo. **How to apply:** un paso = lo que pidió; ofrecer extras en una línea, no hacerlos.
2. **Definir TODAS las variables antes de usarlas** y no cambiar letras sin avisar. Se quejó por `s0` no definida y por pasar de `t` a `s` ("estás explicando re mal"). Dar tabla símbolo / qué es / ejemplo numérico.
3. **Usar la notación de su libro** (Soeta 2015: `t` integra, `s` = running step = centro de la ventana). Ando 1998 y Sato&Wu 2011 usan al revés (`t` posición, `s` integración). Antes de afirmar algo "de Ando/Soeta", buscarlo en los PDFs de `00_BIBLIOGRAFIA\Libros` (se leen con pymupdf; renderizar la página como imagen cuando las ecuaciones salen rotas). Ver [[project-acf-concepto-notacion]].
4. **Le sirven más los gráficos que el texto** ("con el gráfico me quedó todo más claro, no leí lo que pusiste en texto"): figura simple + texto corto. Ejemplos numéricos pequeños (usa A = 1,2,3,2,1) para ser consistente.
5. **Letras:** usar `Rs` (o "paso") para el running step; `Δ`/`Delta` es el ancho de tramo de la regresión de τe en acftaue_GUI.
6. Desde 2026-10-20 trabaja en la **app de escritorio de Claude (pestaña Code)**: renderiza LaTeX y archivos con enlaces; en la terminal no se veían los símbolos. Archivos para que él abra: dentro de `C:\Users\abell\Documents\UNTREF\2026 2C\ACF_IACF`.
7. Si no sé algo del libro, decirlo (no atribuir de memoria): ya hubo errores míos ("Ando" por Kato, umbral de τe).

Relacionadas: [[user-matlab-novato]], [[feedback-sato-solo-lectura]].
