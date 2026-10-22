"""Analiza un registro binaural de un punto de escucha y deja el resumen en CSV y un gráfico.

Uso (desde la carpeta del repositorio, con el entorno activado)
    python scripts/analizar_punto.py RUTA.wav [--cal-izq CAL_IZQ.wav --cal-der CAL_DER.wav]
        [--corto 60] [--adaptativa] [--int 2.0] [--paso 0.1]

Calcula las series móviles de ACF (por oído) e IACF con ponderación A, las resume con el rango y la diferencia
P90 - P10, y compara el primer minuto con el registro completo. Con --adaptativa repite el cálculo del tramo
corto con la ventana de Soeta, 2T = 30 * (tau_e)min. Deja `resultados/<nombre>_resumen.csv` y `.png`.
"""
import argparse
import csv
from pathlib import Path

import matplotlib
import numpy as np
import soundfile as sf

from acfiacf.point import analyze_point, compare_durations, sensitivity_from_calibrator, spl_db

matplotlib.use("Agg")
import matplotlib.pyplot as plt

SERIES = (("L", "tau1_ms"), ("L", "phi1"), ("L", "taue_ms"), ("R", "tau1_ms"), ("R", "phi1"), ("R", "taue_ms"),
          ("iacf", "iacc"), ("iacf", "tau_iacc_ms"), ("iacf", "wiacc_ms"))


def leer(ruta):
    x, fs = sf.read(ruta, always_2d=True, dtype="float64")
    if x.shape[1] != 2:
        raise SystemExit(f"{ruta} no es estéreo")
    return x, fs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wav")
    ap.add_argument("--cal-izq")
    ap.add_argument("--cal-der")
    ap.add_argument("--corto", type=float, default=60.0, help="duración del registro corto [s]")
    ap.add_argument("--adaptativa", action="store_true", help="repite el tramo corto con la ventana adaptativa")
    ap.add_argument("--int", dest="int_s", type=float, default=2.0)
    ap.add_argument("--paso", type=float, default=0.1)
    a = ap.parse_args()

    x, fs = leer(a.wav)
    nombre = Path(a.wav).stem
    sal = Path(__file__).resolve().parent.parent / "resultados"
    sal.mkdir(exist_ok=True)

    if a.cal_izq and a.cal_der:
        k = [sensitivity_from_calibrator(leer(c)[0][:, i], fs) for i, c in enumerate((a.cal_izq, a.cal_der))]
        print(f"Nivel sin ponderar: L {spl_db(x[:, 0] * k[0]):.1f} dB, R {spl_db(x[:, 1] * k[1]):.1f} dB (sólo informativo)")

    print(f"{nombre}: {x.shape[0] / fs:.1f} s a {fs} Hz. Calculando con 2T = {a.int_s} s y paso {a.paso} s...")
    r = analyze_point(x, fs, int_s=a.int_s, step=a.paso)
    # un cuadro de la ACF ocupa 2T + tmax (0,2 s): el último que cabe en el tramo corto empieza en corto - 2T - 0,2
    t_max = a.corto - a.int_s - 0.2
    cmp = compare_durations(r, t_max)

    filas = []
    for grupo, serie in SERIES:
        c, k_ = cmp["completo"][grupo][serie], cmp["corto"][grupo][serie]
        filas.append([grupo, serie, c["n"], c["median"], c["range"], c["p90_p10"], k_["n"], k_["median"], k_["range"], k_["p90_p10"]])
    enc = ["grupo", "serie", "n_completo", "mediana_completo", "rango_completo", "p90_p10_completo",
           f"n_{a.corto:.0f}s", f"mediana_{a.corto:.0f}s", f"rango_{a.corto:.0f}s", f"p90_p10_{a.corto:.0f}s"]
    with open(sal / f"{nombre}_resumen.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(enc)
        w.writerows([[c if not isinstance(c, float) else f"{c:.4g}" for c in fila] for fila in filas])
    print("\n" + "  ".join(f"{h:>16}" for h in enc[:2] + enc[3:6] + enc[7:]))
    for fila in filas:
        print("  ".join(f"{c:>16.4g}" if isinstance(c, float) else f"{c!s:>16}" for c in fila[:2] + fila[3:6] + fila[7:]))

    if a.adaptativa:
        corto = x[: int(a.corto * fs)]
        ra = analyze_point(corto, fs, adaptive=True)
        w_ = ra["window"]
        print(f"\nVentana adaptativa sobre los primeros {a.corto:.0f} s: (tau_e)min = {w_['taue_min_ms']:.2f} ms, "
              f"2T = {w_['int_s'] * 1000:.0f} ms, paso = {w_['step_s'] * 1000:.0f} ms")
        for g, s in (("L", "taue_ms"), ("iacf", "iacc"), ("iacf", "tau_iacc_ms")):
            m = ra["summary"][g][s]
            print(f"  {g}.{s}: mediana {m['median']:.4g}, rango {m['range']:.4g}, P90-P10 {m['p90_p10']:.4g} (n={m['n']})")

    fig, ejes = plt.subplots(3, 3, figsize=(13, 8), sharex=True)
    for ax, (grupo, serie) in zip(ejes.ravel(), SERIES):
        d = r["iacf"] if grupo == "iacf" else r["ears"][grupo]
        ax.plot(d["time_s"], d[serie], lw=0.8)
        ax.axvline(t_max, color="r", ls="--", lw=0.8)
        ax.set_title(f"{grupo} {serie}", fontsize=9)
        ax.grid(alpha=0.3)
    for ax in ejes[-1]:
        ax.set_xlabel("inicio del cuadro [s]")
    fig.suptitle(f"{nombre}, 2T = {a.int_s} s, paso {a.paso} s (línea roja, fin del tramo de {a.corto:.0f} s)")
    fig.tight_layout()
    fig.savefig(sal / f"{nombre}.png", dpi=130)
    print(f"\nResultados en {sal}")


if __name__ == "__main__":
    main()
