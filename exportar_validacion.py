"""CSV para la validación en JASP: una fila por respuesta, atributos crudos de 1 a 5, sin nombres.

Mismos códigos P01, P02... que analisis_paso_a_paso.ipynb (orden de la primera escucha).
Uso:  python exportar_validacion.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATOS = Path(r"H:\.shortcut-targets-by-id\1f25u987B7M4J1BEM_UStuEGxQ0vf4ZeF\UNTREF\2026 2C\Paisaje sonoro\06_MEDICIONES\01_medicion_31_oct_parque_los_andes")
DEST = Path(r"H:\.shortcut-targets-by-id\1f25u987B7M4J1BEM_UStuEGxQ0vf4ZeF\UNTREF\2026 2C\Paisaje sonoro\07_ESTADISTICA")

d = pd.read_excel(DATOS / "Encuesta Paisaje Sonoro Parque Los Andes_ordenando.xlsx", sheet_name="respuestas")
d = d[d["fecha"].astype(str).str.startswith("2026-10-31") & d["audio"].notna()].copy()

orden = d.groupby("identificacion")["t_inicio_escucha"].min().astype(str).sort_values()
codigo = {p: f"P{i:02d}" for i, p in enumerate(orden.index, 1)}
d["persona"] = d["identificacion"].map(codigo)
n_puntos = d.groupby("persona")["punto"].transform("nunique")
excluidas = pd.read_excel(DATOS / "Encuesta Paisaje Sonoro Parque Los Andes_excluidos.xlsx")
es_paseo = (n_puntos >= 2) | d["persona"].isin(set(excluidas["identificacion"].map(codigo).dropna()))
d["tipo"] = np.where(~es_paseo, "un solo punto", np.where(d["grupo"] == 1, "paseo en grupo", "paseo individual"))
d["metodo"] = np.where(es_paseo, "paseo", "un solo punto")
d["audio"] = d["audio"].str.replace(".wav", "", regex=False)

cols = {"persona": "persona", "metodo": "metodo", "tipo": "tipo", "punto": "punto", "audio": "audio",
        "B2_agradable": "agradable", "B2_estimulante": "estimulante", "B2_con_actividad": "con_actividad",
        "B2_caotico": "caotico", "B2_desagradable": "desagradable", "B2_monotono": "monotono",
        "B2_sin_actividad": "sin_actividad", "B2_calmado": "calmado",
        "P_iso45": "P_iso", "E_iso45": "E_iso", "P_iso_es": "P_castellano", "E_iso_es": "E_castellano",
        "t_B_total_s": "tiempo_respuesta_s"}
out = d[list(cols)].rename(columns=cols).sort_values(["persona", "punto"])
assert "identificacion" not in out.columns and len(out) == 42, len(out)
out.to_csv(DEST / "jasp_validacion_por_respuesta.csv", index=False, encoding="utf-8")
print(len(out), "respuestas ->", DEST / "jasp_validacion_por_respuesta.csv")
