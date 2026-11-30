"""Arma y ejecuta analisis_paso_a_paso.ipynb (no editar el notebook a mano: cambiar acá y volver a correr).

Uso:  python construir_notebook.py
"""
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# Análisis estadístico paso a paso, medición del 31/10/2026

Parque Los Andes. Respuestas de la encuesta (ocho atributos del Método A, nivel de agrado P y nivel de actividad E)
y, más adelante, factores de la ACF y de la IACF de cada audio.

Pasos

1. Preparar los datos.
2. Describir y ver la normalidad (Shapiro-Wilk).
3. Ver si el método de relevamiento influye (paseo frente a un solo punto), como propuso Mariano Girola.
4. Resumir por audio (la media de sus oyentes), como Hermida (2019).
5. Factores de la ACF y de la IACF por audio (pendiente: falta fijar 2T y calcularlos).
6. Correlación de Spearman audio por audio (pendiente, depende del paso 5).
7. Sensibilidad (pendiente, depende del paso 6).

Los participantes se muestran con un código (P01, P02…), nunca con su nombre.
""")

code(r"""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

pd.set_option("display.precision", 3)
pd.set_option("display.width", 160)

DATOS = Path(r"H:\.shortcut-targets-by-id\1f25u987B7M4J1BEM_UStuEGxQ0vf4ZeF\UNTREF\2026 2C\Paisaje sonoro\06_MEDICIONES\01_medicion_31_oct_parque_los_andes")
EXCEL = DATOS / "Encuesta Paisaje Sonoro Parque Los Andes_ordenando.xlsx"
SALIDA = Path.cwd() / "resultados"
SALIDA.mkdir(exist_ok=True)

ATRIB = ["B2_agradable", "B2_estimulante", "B2_con_actividad", "B2_caotico",
         "B2_desagradable", "B2_monotono", "B2_sin_actividad", "B2_calmado"]
NOMBRES = {"B2_agradable": "agradable", "B2_estimulante": "estimulante", "B2_con_actividad": "con actividad",
           "B2_caotico": "caótico", "B2_desagradable": "desagradable", "B2_monotono": "monótono",
           "B2_sin_actividad": "sin actividad", "B2_calmado": "calmado", "P_iso45": "P (agrado)", "E_iso45": "E (actividad)",
           "P_iso_es": "P castellano", "E_iso_es": "E castellano"}
VARS = ATRIB + ["P_iso45", "E_iso45", "P_iso_es", "E_iso_es"]  # P y E con ángulos cada 45° y ajustados al castellano (objetivo 6)
ALFA = 0.05


def ver(df, decimales=3):
    # tabla de pandas con formato: redondeo y valores p <= 0,05 resaltados en las columnas que empiezan con p
    estilo = df.style.format(precision=decimales, na_rep="—")
    cols_p = [c for c in df.columns if str(c).startswith("p") or str(c).startswith("shapiro")]
    if cols_p:
        estilo = estilo.map(lambda v: "background-color: #f6c26b; font-weight: bold"
                            if isinstance(v, (int, float)) and v <= ALFA else "", subset=cols_p)
    return estilo
""")

md("""
## 1. Preparar los datos

Se toman las respuestas del 31/10 con audio asociado (la prueba piloto del 30/10 queda afuera). La respuesta excluida
por incoherencia (dos pares de atributos opuestos con 4 o más) ya no está en el Excel. Cada persona queda en un tipo
de relevamiento.

- **paseo en grupo**: recorrió los tres puntos junto con otras personas.
- **paseo individual**: hizo el mismo recorrido, sola, en otro horario.
- **un solo punto**: respondió sólo en el punto donde estaba.
""")

code(r"""
d = pd.read_excel(EXCEL, sheet_name="respuestas")
d = d[d["fecha"].astype(str).str.startswith("2026-10-31") & d["audio"].notna()].copy()

# código anónimo por persona, en orden de su primera escucha
orden = d.groupby("identificacion")["t_inicio_escucha"].min().astype(str).sort_values()
codigo = {p: f"P{i:02d}" for i, p in enumerate(orden.index, 1)}
d["persona"] = d["identificacion"].map(codigo)

n_puntos = d.groupby("persona")["punto"].transform("nunique")
excluidas = pd.read_excel(DATOS / "Encuesta Paisaje Sonoro Parque Los Andes_excluidos.xlsx")
paseo_con_excluida = set(excluidas["identificacion"].map(codigo).dropna())  # su respuesta excluida era de un paseo
es_paseo = (n_puntos >= 2) | d["persona"].isin(paseo_con_excluida)
d["tipo"] = np.where(~es_paseo, "un solo punto", np.where(d["grupo"] == 1, "paseo en grupo", "paseo individual"))
d["metodo"] = np.where(es_paseo, "paseo", "un solo punto")
d = d.drop(columns=["identificacion"])  # desde acá, sin nombres

tabla1 = pd.crosstab(d["tipo"], d["punto"], margins=True, margins_name="Total")
personas = d.groupby("tipo")["persona"].nunique().rename("personas")
print(f"{len(d)} respuestas de {d['persona'].nunique()} personas")
tabla1.join(personas)
""")

md("""
## 2. Describir y ver la normalidad

Media, mediana y desvío de cada variable por punto. La normalidad se prueba con Shapiro-Wilk en cada punto: si
p > 0,05 no hay evidencia contra la normalidad. Con respuestas de 1 a 5 y 13 a 15 datos por punto se espera que
varias no sean normales, y por eso se usan pruebas no paramétricas cuando corresponde.
""")

code(r"""
desc = (d.groupby("punto")[VARS].agg(["mean", "median", "std"]).T
        .rename(index=NOMBRES, level=0))
ver(desc)
""")

code(r"""
filas = []
for punto, g in d.groupby("punto"):
    for v in VARS:
        x = g[v].dropna()
        W, p = stats.shapiro(x) if x.nunique() > 1 else (np.nan, np.nan)
        filas.append(dict(punto=punto, variable=NOMBRES[v], n=len(x), W=W, p=p, normal=bool(p > ALFA) if np.isfinite(p) else False))
shapiro_puntos = pd.DataFrame(filas)
shapiro_puntos.to_csv(SALIDA / "shapiro_por_punto.csv", index=False)
print(f"{(~shapiro_puntos['normal']).sum()} de {len(shapiro_puntos)} combinaciones punto y variable NO son normales (p ≤ 0,05)")
ver(shapiro_puntos.pivot(index="variable", columns="punto", values="p").loc[[NOMBRES[v] for v in VARS]].add_prefix("p "))
""")

md("""
## 3. ¿Influye el método de relevamiento?

Propuesta de Mariano Girola: comparar con un t-test o con Mann-Whitney las respuestas del paseo (método de la norma)
con las de un solo punto (método improvisado), sobre las mismas preguntas. Si no hay diferencias, se analiza todo junto.

Dos cuidados.

1. **El lugar se mezcla con el método**: las respuestas de un solo punto están casi todas en Mesitas y Newbery. Por
   eso cada respuesta se expresa como su **diferencia con la media de su punto**.
2. **Las respuestas del paseo no son independientes** (cada persona responde en tres puntos). Por eso se promedian
   sus diferencias y queda **un valor por persona**: 11 del paseo y 10 de un solo punto.

Para cada variable: Shapiro-Wilk en cada grupo; si los dos son normales, t-test de Welch (no supone varianzas
iguales); si no, Mann-Whitney. Se informa también el otro test como respaldo, el tamaño del efecto y el p corregido
por Bonferroni (multiplicado por doce, la cantidad de variables), como se vio en clase.
""")

code(r"""
dev = d[["persona", "metodo", "tipo", "punto"]].copy()
for v in VARS:
    dev[v] = d[v] - d.groupby("punto")[v].transform("mean")
por_persona = dev.groupby(["persona", "metodo", "tipo"])[VARS].mean().reset_index()
# el mismo archivo para JASP: una fila por persona, sin nombres, con nombres de columna simples
jasp = por_persona.rename(columns={v: NOMBRES[v].replace(" ", "_").replace("(", "").replace(")", "") for v in VARS})
jasp = jasp.rename(columns={"P_agrado": "P_iso", "E_actividad": "E_iso"})
jasp.to_csv(SALIDA / "jasp_metodo_por_persona.csv", index=False, encoding="utf-8")
por_persona.groupby("metodo").size().rename("personas")
""")

code(r"""
def bonferroni(p):
    # corrección de Bonferroni (vista en clase): cada p se multiplica por la cantidad de pruebas, con tope 1
    p = np.asarray(p, float)
    return np.minimum(1.0, p * len(p))

a = por_persona[por_persona["metodo"] == "paseo"]
b = por_persona[por_persona["metodo"] == "un solo punto"]
filas = []
for v in VARS:
    x, y = a[v].dropna(), b[v].dropna()
    px, py = stats.shapiro(x).pvalue, stats.shapiro(y).pvalue
    t = stats.ttest_ind(x, y, equal_var=False)
    u = stats.mannwhitneyu(x, y, alternative="two-sided")
    normales = px > ALFA and py > ALFA
    d_cohen = (x.mean() - y.mean()) / np.sqrt((x.var(ddof=1) + y.var(ddof=1)) / 2)
    r_rb = 2 * u.statistic / (len(x) * len(y)) - 1  # correlación biserial por rangos: positiva si el paseo responde más alto
    filas.append(dict(variable=NOMBRES[v], n_paseo=len(x), n_un_punto=len(y),
                      shapiro_paseo=px, shapiro_un_punto=py, prueba="Welch" if normales else "Mann-Whitney",
                      p_welch=t.pvalue, p_mw=u.pvalue, p=t.pvalue if normales else u.pvalue,
                      efecto=d_cohen if normales else r_rb, med_paseo=x.median(), med_un_punto=y.median()))
metodo = pd.DataFrame(filas)
metodo["p_bonf"] = bonferroni(metodo["p"])
metodo["diferencia"] = metodo["p_bonf"] <= ALFA
metodo.to_csv(SALIDA / "efecto_metodo.csv", index=False)
ver(metodo)
""")

code(r"""
signif = metodo[metodo["diferencia"]]
sin_corr = metodo[metodo["p"] <= ALFA]
if signif.empty:
    print("Con la corrección de Bonferroni, ninguna variable difiere entre el paseo y un solo punto.")
    print("Según el criterio acordado, se analizan todas las respuestas juntas.")
else:
    print("Difieren con la corrección de Bonferroni:", ", ".join(signif["variable"]))
if not sin_corr.empty:
    print("Sin corregir (p ≤ 0,05):", ", ".join(sin_corr["variable"]), "→ mirar con cuidado.")
print("Ojo: con 11 y 10 personas sólo se detectan diferencias grandes; no detectar una diferencia no prueba que sean iguales.")
""")

md("""
### 3b. Complemento exploratorio: tres tipos de relevamiento

Kruskal-Wallis entre paseo en grupo, paseo individual y un solo punto, con los mismos valores por persona. Con grupos
de 5 a 6 personas tiene muy poca potencia; se informa sólo como exploración.
""")

code(r"""
filas = []
for v in VARS:
    grupos = [g[v].dropna() for _, g in por_persona.groupby("tipo")]
    H, p = stats.kruskal(*grupos)
    filas.append(dict(variable=NOMBRES[v], H=H, p=p, **{f"mediana {t}": g[v].median() for t, g in por_persona.groupby("tipo")}))
tres = pd.DataFrame(filas)
tres["p_bonf"] = bonferroni(tres["p"])
tres.to_csv(SALIDA / "kruskal_tres_tipos.csv", index=False)
ver(tres)
""")

md("""
## 4. Resumen por audio (como Hermida, 2019)

Hermida correlacionó la media de los oyentes de cada lugar con los parámetros de ese lugar (un valor por lugar). Acá
cada audio es un lugar y un momento. Se usan los audios con al menos dos oyentes.
""")

code(r"""
MIN_OYENTES = 2
por_audio = d.groupby(["audio", "punto"]).agg(oyentes=("persona", "nunique"), **{NOMBRES[v]: (v, "mean") for v in VARS}).reset_index()
por_audio["se_usa"] = por_audio["oyentes"] >= MIN_OYENTES
desvios = d.groupby("audio")[["P_iso45", "E_iso45"]].std().rename(columns={"P_iso45": "P desvío", "E_iso45": "E desvío"})
por_audio = por_audio.merge(desvios, on="audio")  # para la cruz de desvío del plano P-E
por_audio.to_csv(SALIDA / "medias_por_audio.csv", index=False)
print(f"{por_audio['se_usa'].sum()} audios con al menos {MIN_OYENTES} oyentes, de {len(por_audio)}")
ver(por_audio, 2)
""")

md("""
## 4b. ¿Los tres puntos se perciben distinto?

- **Friedman**, con las personas que evaluaron los tres puntos (la misma persona en cada punto: medidas repetidas).
- **Kruskal-Wallis**, con todas las respuestas (cada punto como un grupo). Como las personas del paseo aparecen en
  los tres puntos, las respuestas no son del todo independientes, así que se toma como complemento.

Si hay diferencias, los puntos elegidos ofrecen ambientes sonoros distintos, que es lo que busca el diseño.
""")

code(r"""
completos = d.groupby("persona")["punto"].nunique()
completos = completos[completos == 3].index
filas = []
for v in VARS:
    ancho = d[d["persona"].isin(completos)].pivot_table(index="persona", columns="punto", values=v)
    chi, p_f = stats.friedmanchisquare(*[ancho[c] for c in ancho.columns])
    H, p_k = stats.kruskal(*[g[v].dropna() for _, g in d.groupby("punto")])
    filas.append(dict(variable=NOMBRES[v], n_friedman=len(ancho), chi2=chi, p_friedman=p_f, H=H, p_kruskal=p_k,
                      **{f"mediana {c}": d.loc[d["punto"] == c, v].median() for c in sorted(d["punto"].unique())}))
puntos = pd.DataFrame(filas)
puntos["p_friedman_bonf"] = bonferroni(puntos["p_friedman"])
puntos["p_kruskal_bonf"] = bonferroni(puntos["p_kruskal"])
puntos.to_csv(SALIDA / "diferencias_entre_puntos.csv", index=False)
ver(puntos)
""")

md("""
## 4c. Covariables del plan: restauratividad (PRSS) y bienestar (WHO-5)

- **PRSS**: media de los seis ítems (0 a 6) en cada respuesta. ¿Los paisajes más agradables son también los más
  restauradores? Spearman entre P y la PRSS, con un valor por audio (lo principal, datos independientes) y con todas
  las respuestas (descriptivo).
- **WHO-5**: puntaje de 0 a 100 (suma de los cinco ítems por 4), una vez por persona. ¿El bienestar previo se
  relaciona con el agrado? Spearman entre el WHO-5 y la media de P de cada persona.
""")

code(r"""
prss_cols = [c for c in d.columns if c.startswith("B7_")]
d["PRSS"] = d[prss_cols].mean(axis=1)
part = pd.read_excel(EXCEL, sheet_name="participantes")
who_cols = [c for c in part.columns if c.startswith("A9_WHO5_")]
part["WHO5"] = part[who_cols].sum(axis=1, min_count=len(who_cols)) * 4
d = d.merge(part[["codigo", "WHO5"]].drop_duplicates("codigo"), on="codigo", how="left")

audio_prss = d.groupby("audio").agg(oyentes=("persona", "nunique"), P=("P_iso45", "mean"), E=("E_iso45", "mean"), PRSS=("PRSS", "mean"))
audio_prss = audio_prss[audio_prss["oyentes"] >= MIN_OYENTES]
persona = d.groupby("persona").agg(P=("P_iso45", "mean"), E=("E_iso45", "mean"), WHO5=("WHO5", "first")).dropna()

def spearman(x, y, que, nivel):
    ok = x.notna() & y.notna()
    rho, p = stats.spearmanr(x[ok], y[ok])
    return dict(relacion=que, nivel=nivel, n=int(ok.sum()), rho=rho, p=p)

cov = pd.DataFrame([
    spearman(audio_prss["P"], audio_prss["PRSS"], "P y PRSS", "por audio"),
    spearman(audio_prss["E"], audio_prss["PRSS"], "E y PRSS", "por audio"),
    spearman(d["P_iso45"], d["PRSS"], "P y PRSS", "por respuesta (descriptivo)"),
    spearman(persona["WHO5"], persona["P"], "WHO-5 y P", "por persona"),
    spearman(persona["WHO5"], persona["E"], "WHO-5 y E", "por persona"),
])
cov.to_csv(SALIDA / "covariables.csv", index=False)
print(f"WHO-5 de {persona['WHO5'].notna().sum()} personas: mediana {persona['WHO5'].median():.0f} (de 0 a 100)")
ver(cov)
""")

md("""
## 5. Factores de la ACF y de la IACF por audio (pendiente)

Falta (a) fijar el 2T común con *Buscar 2T* sobre todos los audios y (b) calcular con la aplicación ACF/IACF los
factores de cada audio, en el mismo tramo que escucharon los participantes. La aplicación exporta un resumen ancho
para JASP; ese archivo va en `resultados/factores_por_audio.csv`, con una columna `audio` igual a la del Excel.
""")

code(r"""
FACTORES = SALIDA / "factores_por_audio.csv"
if FACTORES.exists():
    factores = pd.read_csv(FACTORES)
    print(factores.shape)
else:
    factores = None
    print("Todavía no está", FACTORES.name, "→ los pasos 6 y 7 quedan pendientes.")
""")

md("""
## 6. Correlación de Spearman audio por audio (pendiente)

Con un valor por audio (n = 9), Spearman entre cada factor y cada atributo, P y E, con su intervalo de confianza por
bootstrap. Con nueve audios sólo se detectan correlaciones fuertes (|ρ| de 0,7 o más): es un análisis exploratorio.
""")

code(r"""
if factores is not None:
    datos = por_audio[por_audio["se_usa"]].merge(factores, on="audio")
    cols_factor = [c for c in factores.columns if c != "audio"]
    filas = []
    for f in cols_factor:
        for v in [NOMBRES[v] for v in VARS]:
            rho, p = stats.spearmanr(datos[f], datos[v])
            filas.append(dict(factor=f, variable=v, rho=rho, p=p, n=len(datos)))
    spearman = pd.DataFrame(filas)
    spearman.to_csv(SALIDA / "spearman_audio.csv", index=False)
    display(spearman.sort_values("p").head(20))
""")

md("""
## 7. Sensibilidad (pendiente)

Repetir el paso 6 sin las respuestas de un solo punto y sin las respuestas marcadas como dudosas en
`estadistica.tex`, y ver si las conclusiones se mantienen.
""")

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
NotebookClient(nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
nbf.write(nb, HERE / "analisis_paso_a_paso.ipynb")
print("ok:", HERE / "analisis_paso_a_paso.ipynb")
