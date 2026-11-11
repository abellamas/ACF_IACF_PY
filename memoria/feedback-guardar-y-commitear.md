---
name: feedback-guardar-y-commitear
description: Pérdida de trabajo del 23 al 24/10/2026 en 00_Teoria.ipynb por no guardar ni commitear; guardar y commitear seguido, y que los commits y pushes los decide Abel
metadata:
  type: feedback
---

El 24/10/2026 Abel reabrió VS Code y perdió lo escrito en `00_Teoria.ipynb` después del 23/10 a las 12:51 (secciones, gráficos corregidos, la señal de 92 muestras). El historial de VS Code no tiene guardados posteriores, el commit de las 03:26 del 24/10 contiene la versión de las 12:51, y no hay otra copia en C:, en el Drive ni en la papelera. No se pudo recuperar. Se reconstruyó con lo que Abel recordaba ([[project-notebook-00-teoria]]).

Su configuración de VS Code ya tiene `files.autoSave` en `afterDelay`. La causa probable es que el texto de una celda en edición no llegó al archivo, o que trabajó en otra copia. No se confirmó.

**Why:** a Abel le afectó mucho perder horas de trabajo.
**How to apply:**
- Al terminar un bloque de cambios en un notebook, recordarle guardar con Ctrl+S y commitear, aunque sea un commit chico.
- Al regenerar o ejecutar un notebook por script, avisarle que cierre el archivo en VS Code sin guardar y lo reabra.
- No commitear ni pushear por cuenta propia. Los commits van en participio y los dicta Abel, y el push necesita su OK explícito. La rama `fork-acf-iacf` no tiene remoto, un push sería `git push -u origin fork-acf-iacf`.
- Sugerirle `"files.hotExit": "onExitAndWindowClose"` en VS Code.
- Ver [[feedback-estilo-explicaciones]] para el resto de cómo trabajar sus notebooks.
