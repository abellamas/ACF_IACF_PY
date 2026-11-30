"""Pasa los resultados del notebook (resultados/*.csv) a tablas LaTeX para estadistica.tex.

Uso:  python generar_latex.py   (después de construir_notebook.py)
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "resultados"
DEST = Path(r"C:\Users\abell\Documents\UNTREF\2026 2C\Paisaje Sonoro\Manuscript-Soundscape\estadistica")


def num(v, dec=3):
    if pd.isna(v):
        return "---"
    if dec == 3 and abs(v) < 0.001:
        return "$<0{,}001$"
    if round(v, dec) == 0:
        v = 0.0  # sin "−0,00"
    return f"{v:.{dec}f}".replace(".", "{,}").replace("-", "$-$")


def tabla(cab, filas, formato, caption, label, nota="", ajustar=False):
    out = [r"\begin{table}[h]", r"\centering\small", r"\begin{tabular}{" + formato + "}", r"\toprule",
           " & ".join(cab) + r" \\", r"\midrule"]
    out += [" & ".join(f) + r" \\" for f in filas]
    out += [r"\bottomrule", r"\end{tabular}"]
    if ajustar:  # tabla ancha: se escala al ancho de la página
        out[2] = r"\resizebox{\linewidth}{!}{" + out[2]
        out[-1] = out[-1] + "}"
    if nota:
        out.append(r"\par\smallskip{\footnotesize " + nota + "}")
    out += [r"\caption{" + caption + "}", r"\label{" + label + "}", r"\end{table}", ""]
    return "\n".join(out)


# Normalidad por punto
sh = pd.read_csv(RES / "shapiro_por_punto.csv")
piv = sh.pivot(index="variable", columns="punto", values="p")
orden = list(dict.fromkeys(sh["variable"]))
puntos = list(piv.columns)
filas = [[v] + [num(piv.loc[v, p]) + ("" if piv.loc[v, p] > 0.05 else "*") for p in puntos] for v in orden]
n_no = int((~sh["normal"]).sum())
normalidad = (f"De las {len(sh)} combinaciones de punto y variable, {n_no} no son normales según Shapiro-Wilk (p $\\leq$ 0{{,}}05), "
              "sobre todo en los atributos, que son respuestas de 1 a 5. Las dimensiones P y E, que combinan los ocho atributos, "
              "son normales en casi todos los puntos. Por eso se usan pruebas no paramétricas o se decide variable por variable.\n\n")
normalidad += tabla(["Variable"] + puntos, filas, "l" + "c" * len(puntos),
                    "Valor p de Shapiro-Wilk por punto (n = 13 a 15). Con * no son normales (p $\\leq$ 0{,}05).", "tab:shapiro")
(DEST / "resultados_normalidad.tex").write_text(normalidad, encoding="utf-8")

# Efecto del método
m = pd.read_csv(RES / "efecto_metodo.csv")
filas = [[r["variable"], num(r["shapiro_paseo"]), num(r["shapiro_un_punto"]), r["prueba"], num(r["p"]), num(r["p_bonf"]),
          num(r["efecto"], 2), num(r["med_paseo"], 2), num(r["med_un_punto"], 2)] for _, r in m.iterrows()]
k = pd.read_csv(RES / "kruskal_tres_tipos.csv")
ninguna = not m["diferencia"].any()
txt = ""
txt += tabla(["Variable", r"SW paseo", r"SW un punto", "Prueba", "p", "p Bonf.", "Efecto", r"Med.\ paseo", r"Med.\ un punto"],
             filas, "lcccccccc", "Efecto del método de relevamiento. SW, valor p de Shapiro-Wilk de cada grupo. Efecto, d de Cohen "
             "(Welch) o correlación biserial por rangos (Mann-Whitney). Medianas de las diferencias con la media del punto.",
             "tab:metodo", ajustar=True)
txt += ("\\textbf{Resultado.} " + ("Ninguna variable difiere entre los dos métodos, ni con la corrección de Bonferroni ni sin ella "
        f"(el p más bajo es {num(m['p'].min())}, en {m.loc[m['p'].idxmin(), 'variable']}). " if ninguna and (m['p'] > 0.05).all()
        else "Revisar las variables con p bajo. ")
        + "Según el criterio acordado se analizan todas las respuestas juntas. Con 11 y 10 personas sólo se detectan "
        "diferencias grandes, así que esto indica que no se observan diferencias, no que los métodos sean equivalentes. "
        f"Como complemento, Kruskal-Wallis entre paseo en grupo, paseo individual y un solo punto tampoco muestra diferencias "
        f"(p entre {num(k['p'].min())} y {num(k['p'].max())}).\n")
(DEST / "resultados_metodo.tex").write_text(txt, encoding="utf-8")

# Medias por audio
a = pd.read_csv(RES / "medias_por_audio.csv")
filas = [[r["audio"].replace(".wav", ""), r["punto"], str(r["oyentes"]), num(r["P (agrado)"], 2), num(r["E (actividad)"], 2),
          "sí" if r["se_usa"] else "no"] for _, r in a.iterrows()]
audio = tabla(["Audio", "Punto", "Oyentes", "P medio", "E medio", "Se usa"], filas, "llcccc",
              "Media de P y E por audio, como Hermida (2019). Se usan los audios con al menos dos oyentes.", "tab:por-audio")
(DEST / "resultados_por_audio.tex").write_text(audio, encoding="utf-8")

# Descriptivos por punto (media, desvío y mediana)
datos = pd.read_excel(r"H:\.shortcut-targets-by-id\1f25u987B7M4J1BEM_UStuEGxQ0vf4ZeF\UNTREF\2026 2C\Paisaje sonoro\06_MEDICIONES"
                      r"\01_medicion_31_oct_parque_los_andes\Encuesta Paisaje Sonoro Parque Los Andes_ordenando.xlsx", sheet_name="respuestas")
datos = datos[datos["fecha"].astype(str).str.startswith("2026-10-31") & datos["audio"].notna()]
VAR = {"B2_agradable": "agradable", "B2_estimulante": "estimulante", "B2_con_actividad": "con actividad", "B2_caotico": "caótico",
       "B2_desagradable": "desagradable", "B2_monotono": "monótono", "B2_sin_actividad": "sin actividad", "B2_calmado": "calmado",
       "P_iso45": "P (agrado)", "E_iso45": "E (actividad)",
           "P_iso_es": "P castellano", "E_iso_es": "E castellano"}
pts = sorted(datos["punto"].unique())
filas = []
for col, nombre in VAR.items():
    dec = 2 if col.endswith("iso45") else 1
    fila = [nombre]
    for p_ in pts:
        x = datos.loc[datos["punto"] == p_, col]
        fila.append(f"{num(x.mean(), dec)} ({num(x.std(), dec)}) / {num(x.median(), dec)}")
    filas.append(fila)
desc = tabla(["Variable"] + [f"{p_} (n = {(datos['punto'] == p_).sum()})" for p_ in pts], filas, "l" + "c" * len(pts),
             "Media (desvío) / mediana de cada variable por punto. Atributos de 1 a 5; P y E de $-1$ a 1.", "tab:descriptivos")
(DEST / "resultados_descriptivos.tex").write_text(desc, encoding="utf-8")

# Kruskal-Wallis con los tres tipos de relevamiento
k3 = pd.read_csv(RES / "kruskal_tres_tipos.csv")
mcols = [c for c in k3.columns if c.startswith("mediana ")]
filas = [[r["variable"], num(r["H"], 2), num(r["p"]), num(r["p_bonf"]), *[num(r[c], 2) for c in mcols]] for _, r in k3.iterrows()]
tres = tabla(["Variable", "H", "p", "p Bonf.", *[c.replace("mediana ", "Med.\\ ") for c in mcols]], filas, "l" + "c" * (3 + len(mcols)),
             "Kruskal-Wallis entre los tres tipos de relevamiento, con un valor por persona (diferencia con la media del punto).",
             "tab:tres-tipos", ajustar=True)
(DEST / "resultados_tres_tipos.tex").write_text(tres, encoding="utf-8")

# Diferencias entre puntos
dp = pd.read_csv(RES / "diferencias_entre_puntos.csv")
med_cols = [c for c in dp.columns if c.startswith("mediana ")]
filas = [[r["variable"], num(r["chi2"], 2), num(r["p_friedman"]), num(r["p_friedman_bonf"]), num(r["H"], 2), num(r["p_kruskal"]),
          *[num(r[c], 2) for c in med_cols]] for _, r in dp.iterrows()]
sig = dp[dp["p_friedman"] <= 0.05]["variable"].tolist()
txt = ""
txt += tabla(["Variable", r"$\chi^2$", "p Friedman", "p Bonf.", "H", "p Kruskal", *[c.replace("mediana ", "Med.\\ ") for c in med_cols]],
             filas, "l" + "c" * (5 + len(med_cols)), "Diferencias entre los tres puntos de escucha.", "tab:puntos", ajustar=True)
txt += (r"\textbf{Resultado.} " + (f"Sin corregir, Friedman da diferencias en {' y '.join(sig)} (Mesitas más agradable y menos "
        "desagradable), pero ninguna se mantiene con la corrección de Bonferroni. " if sig else "Ningún atributo difiere entre puntos. ")
        + "Kruskal-Wallis, con todas las respuestas, no muestra diferencias. Los tres puntos se perciben parecidos en actividad, "
        "y Mesitas tiende a ser algo más agradable.\n")
(DEST / "resultados_puntos.tex").write_text(txt, encoding="utf-8")

# Covariables
cv = pd.read_csv(RES / "covariables.csv")
filas = [[r["relacion"], r["nivel"], str(r["n"]), num(r["rho"], 2), num(r["p"])] for _, r in cv.iterrows()]
txt = ""
txt += tabla(["Relación", "Nivel", "n", r"$\rho$", "p"], filas, "llccc",
             "Correlación de Spearman con las covariables. Por audio, un valor por audio; por persona, la media de cada persona.", "tab:covariables")
g = lambda rel, niv: cv[(cv["relacion"] == rel) & (cv["nivel"].str.startswith(niv))].iloc[0]
pa, pr, wp = g("P y PRSS", "por audio"), g("P y PRSS", "por respuesta"), g("WHO-5 y P", "por persona")
txt += (r"\textbf{Resultado.} Respuesta por respuesta, el agrado y la restauratividad van muy juntos ($\rho$ = " + num(pr["rho"], 2)
        + "), aunque esas respuestas no son independientes. Con un valor por audio la relación sigue siendo positiva ($\\rho$ = "
        + num(pa["rho"], 2) + ", p = " + num(pa["p"]) + ") pero no es significativa con nueve audios. El WHO-5 se relaciona en "
        "forma negativa con el agrado ($\\rho$ = " + num(wp["rho"], 2) + ", p = " + num(wp["p"]) + ", sin corregir): quienes "
        "declararon más bienestar calificaron el parque como menos agradable. Con 21 personas es un resultado a tomar con cautela.\n")
(DEST / "resultados_covariables.tex").write_text(txt, encoding="utf-8")
print("ok")
