"""Gráficos para estadistica.tex y para las presentaciones.

Guarda cada figura en PDF (para LaTeX) y en PNG de 300 dpi (para PowerPoint) en
Manuscript-Soundscape/estadistica/figuras/.
Uso:  python graficos.py   (después de construir_notebook.py)
"""
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd

matplotlib.use("Agg")
HERE = Path(__file__).resolve().parent
RES = HERE / "resultados"
FIG = Path(r"C:\Users\abell\Documents\UNTREF\2026 2C\Paisaje Sonoro\Manuscript-Soundscape\estadistica\figuras")
FIG.mkdir(exist_ok=True)
# posición de cada nombre respecto de su punto (puntos), para que no se pisen
ETIQUETAS = {"STE-002": (-14, -12, "right"), "STE-004": ("flecha", -0.12, 0.68), "STE-007": (4, 15, "left"),
             "STE-001": (-12, -16, "right"), "STE-005": (6, -18, "left"), "STE-008": (14, 6, "left"),
             "STE-006": (10, 8, "left"), "STE-011": (8, -14, "left"), "STE-003": (8, 10, "left"), "STE-010": (8, 8, "left")}
COLORES = {"Calistenia": "#D55E00", "Mesitas": "#0072B2", "Newbery": "#009E73"}  # paleta apta para daltonismo


def guardar(fig, nombre):
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"{nombre}.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)


def plano_pe():
    """Plano agrado-actividad (ISO/TS 12913-3, Axelsson 2010) con un punto por audio."""
    a = pd.read_csv(RES / "medias_por_audio.csv")
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    ax.axhline(0, color="0.6", lw=0.8, ls="--")
    ax.axvline(0, color="0.6", lw=0.8, ls="--")
    lim = 1.0
    # los ocho atributos del SATP en castellano, cada 45°
    for ang, txt in zip(range(0, 360, 45), ["agradable", "estimulante", "con actividad", "caótico",
                                             "desagradable", "monótono", "sin actividad", "calmado"]):
        r = np.deg2rad(ang)
        ax.text(0.8 * np.cos(r), 0.8 * np.sin(r), txt, ha="center", va="center", fontsize=9, color="0.45", style="italic",
                bbox=dict(facecolor="white", edgecolor="none", pad=1))
    for _, f in a.iterrows():
        c = COLORES.get(f["punto"], "k")
        lleno = bool(f["se_usa"])
        if f["oyentes"] > 1:  # cruz con el desvío de los oyentes de ese audio
            ax.errorbar(f["P (agrado)"], f["E (actividad)"], xerr=f["P desvío"], yerr=f["E desvío"], fmt="none",
                        ecolor=c, elinewidth=0.9, alpha=0.45, capsize=2, zorder=2)
        ax.scatter(f["P (agrado)"], f["E (actividad)"], s=70, color=c if lleno else "white",
                   edgecolor=c, linewidth=1.5, zorder=3)
        nombre = f["audio"].replace(".wav", "")
        pos = ETIQUETAS.get(nombre, (7, 5, "left"))
        if pos[0] == "flecha":  # punto muy rodeado: el nombre va aparte, con una línea
            ax.annotate(nombre, (f["P (agrado)"], f["E (actividad)"]), xytext=pos[1:], textcoords="data", fontsize=8,
                        color=c, ha="center", va="center", arrowprops=dict(arrowstyle="-", color=c, lw=0.8))
        else:
            dx, dy, ha = pos
            ax.annotate(nombre, (f["P (agrado)"], f["E (actividad)"]), xytext=(dx, dy), textcoords="offset points",
                        fontsize=8, color=c, ha=ha, va="center")
    for punto, c in COLORES.items():
        ax.scatter([], [], color=c, s=80, label=punto)
    ax.scatter([], [], color="white", edgecolor="0.3", s=80, label="un solo oyente (no se usa)")
    ax.legend(loc="lower left", fontsize=8, frameon=False)
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    ax.set_xlabel("Agrado, $P_{ISO}$")
    ax.set_ylabel("Actividad, $E_{ISO}$")
    ax.set_title("Media de los oyentes de cada audio\n(la cruz marca el desvío entre oyentes)", fontsize=10)
    ax.grid(alpha=0.2)
    coma = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.2f}".replace(".", ",").replace("-", "−"))
    ax.xaxis.set_major_formatter(coma)
    ax.yaxis.set_major_formatter(coma)
    guardar(fig, "plano_PE_por_audio")


if __name__ == "__main__":
    plano_pe()
    print("ok:", FIG)
