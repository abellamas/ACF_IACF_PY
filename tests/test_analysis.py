"""Pruebas de analysis.py y eq.py: señales de resultado conocido a través del programa completo, y grabaciones reales contra MATLAB."""
import csv
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import soundfile as sf

from acfiacf.acf_factors import running_acf_parameters, tau_e, peak_after_first_zero
from acfiacf.analysis import (AnalysisConfig, Calibration, Cancelled, analyze_recording, summary_rows, write_excel,
                              write_series_csv, write_summary_csv, write_wide_csv)
from acfiacf.eq import apply_eq, correction_db, design_fir, load_curves
from acfiacf.iacf import running_iacf_parameters
from acfiacf.point import rms_at, summarize, taue_min_ms

FS = 48000
REF = Path(__file__).resolve().parent / "referencia_matlab" / "reales"
# Las grabaciones están en el Drive (no en el repo): sin el Drive, estas pruebas se saltean.
GRABACIONES = Path("G:/.shortcut-targets-by-id/1f25u987B7M4J1BEM_UStuEGxQ0vf4ZeF/UNTREF/2026 2C/Paisaje sonoro/06_MEDICIONES/"
                   "3_medicion_31_oct_parque_los_andes/grabaciones")


def _wav(tmp_path, stereo, fs=FS, name="s.wav"):
    p = tmp_path / name
    sf.write(p, stereo, fs, subtype="PCM_24")
    return p


def _cfg(**kw):
    base = dict(int_s=0.5, step_s=0.25, tmax_s=0.2)
    base.update(kw)
    return AnalysisConfig(**base)


def _ruido(seed, n):
    return np.random.default_rng(seed).standard_normal(n) * 0.1


def test_tono_1khz_en_los_dos_oidos(tmp_path):
    t = np.arange(FS * 3) / FS
    tono = 0.2 * np.sin(2 * np.pi * 1000 * t)
    r = analyze_recording(_wav(tmp_path, np.column_stack((tono, tono))), _cfg())
    wr = r.by_weighting["A"]
    for ear in "LR":
        assert wr.summary[ear]["tau1_ms"]["median"] == pytest.approx(1.0, abs=0.03)
        assert wr.summary[ear]["phi1"]["median"] > 0.99
    assert wr.summary["IACF"]["iacc"]["median"] > 0.99
    assert wr.summary["IACF"]["tau_iacc_ms"]["range"] == 0


def test_oido_derecho_retrasado_05_ms(tmp_path):
    x = _ruido(1, FS * 3 + 24)
    r = analyze_recording(_wav(tmp_path, np.column_stack((x[24:], x[:-24]))), _cfg())
    # Convención de Sato: tau_IACC < 0 si se retarda el derecho. El libro de Soeta (Fig. 3.12) usa el signo contrario.
    assert r.by_weighting["A"].summary["IACF"]["tau_iacc_ms"]["median"] == pytest.approx(-0.5, abs=0.03)


def test_ruido_independiente_iacc_bajo(tmp_path):
    g = np.random.default_rng(2)
    r = analyze_recording(_wav(tmp_path, g.standard_normal((FS * 3, 2)) * 0.1), _cfg())
    assert r.by_weighting["A"].summary["IACF"]["iacc"]["max"] < 0.1


def test_igual_que_las_funciones_validadas_contra_matlab(tmp_path):
    """Las series de analysis.py son las mismas que las de running_*_parameters, que se comparan con MATLAB."""
    x = np.column_stack((_ruido(3, FS * 3), _ruido(4, FS * 3)))
    x = np.convolve(x[:, 0], np.ones(20) / 20, "same"), np.convolve(x[:, 1], np.ones(35) / 35, "same")
    x = np.column_stack(x)
    r = analyze_recording(_wav(tmp_path, x), _cfg(demean="frame", width_method="matlab"))
    leido, _ = sf.read(tmp_path / "s.wav", dtype="float64")
    a = running_acf_parameters(leido[:, 0], FS, int_s=0.5, tmax=0.2, step=0.25)
    s = r.by_weighting["A"].acf["L"]
    for key in ("phi0_db", "tau1_ms", "phi1", "wphi0_ms", "taue_ms", "taue_R", "delta_ms", "taue_kato_ms"):
        assert np.allclose(a[key], s[key], equal_nan=True), key
    i = running_iacf_parameters(leido, FS, int_s=0.5, step=0.25, width_method="matlab")
    for key in ("iacc", "tau_iacc_ms", "wiacc_ms"):
        assert np.allclose(i[key], r.by_weighting["A"].iacf[key], equal_nan=True), key


def test_el_resumen_es_el_de_las_series(tmp_path):
    x = np.column_stack((_ruido(5, FS * 3), _ruido(6, FS * 3)))
    wr = analyze_recording(_wav(tmp_path, x), _cfg()).by_weighting["A"]
    v = wr.acf["L"]["phi1"]
    s = wr.summary["L"]["phi1"]
    assert s["range"] == pytest.approx(v.max() - v.min())
    assert s["p90_p10"] == pytest.approx(np.percentile(v, 90) - np.percentile(v, 10))
    assert s["mean"] == pytest.approx(v.mean()) and s["median"] == pytest.approx(np.median(v))
    assert s["std"] == pytest.approx(np.std(v, ddof=1)) and s["n"] == v.size
    lr = wr.summary["LR"]["phi1"]["range"]
    assert lr == pytest.approx((wr.summary["L"]["phi1"]["range"] + wr.summary["R"]["phi1"]["range"]) / 2)


def test_resumen_a_mano():
    s = summarize([1.0, 2.0, 3.0, 4.0, np.nan])
    assert s["n"] == 4 and s["mean"] == 2.5 and s["median"] == 2.5 and s["range"] == 3
    assert s["std"] == pytest.approx(np.sqrt(5 / 3))
    assert s["p10"] == pytest.approx(1.3) and s["p90"] == pytest.approx(3.7) and s["p90_p10"] == pytest.approx(2.4)


def test_cantidad_de_cuadros_y_ejes(tmp_path):
    x = np.column_stack((_ruido(7, FS * 5), _ruido(8, FS * 5)))
    r = analyze_recording(_wav(tmp_path, x), AnalysisConfig(int_s=1.0, step_s=0.5, tmax_s=0.2, start_s=1.0, duration_s=3.0))
    s = r.by_weighting["A"].acf["L"]
    # (3 - 1 - 0,2) / 0,5 = 3,6 -> 4 cuadros; start_s es el comienzo dentro del tramo y s_s el centro
    assert s["start_s"].size == 4
    assert np.allclose(s["start_s"], [0, 0.5, 1.0, 1.5]) and np.allclose(s["s_s"], [0.5, 1.0, 1.5, 2.0])
    assert r.segment_s == (1.0, 4.0)


def test_calibracion_y_nivel_binaural(tmp_path):
    t = np.arange(FS * 4) / FS
    a_l, a_r = 0.1, 0.05
    cal = _wav(tmp_path, np.column_stack((a_l * np.sin(2 * np.pi * 1000 * t), a_r * np.sin(2 * np.pi * 1000 * t))), name="cal.wav")
    c = Calibration.from_files(cal)
    r = analyze_recording(cal, _cfg(), calibration=c)
    wr = r.by_weighting["A"]  # el filtro A vale 0 dB en 1 kHz: el tono del calibrador tiene que dar 94 dB en los dos oídos
    assert wr.leq_db["L"] == pytest.approx(94, abs=0.05) and wr.leq_db["R"] == pytest.approx(94, abs=0.05)
    assert wr.summary["IACF"]["ll_db"]["median"] == pytest.approx(94, abs=0.05)
    assert wr.summary["L"]["level_db"]["median"] == pytest.approx(94, abs=0.05)
    assert r.level_unit == "dB"


def test_sin_calibrar_el_nivel_es_dbfs(tmp_path):
    t = np.arange(FS * 3) / FS
    x = 0.5 * np.sin(2 * np.pi * 1000 * t)
    r = analyze_recording(_wav(tmp_path, np.column_stack((x, x))), _cfg())
    assert r.level_unit == "dBFS"
    assert r.by_weighting["A"].leq_db["L"] == pytest.approx(20 * np.log10(0.5 / np.sqrt(2)), abs=0.05)


def test_rms_at_con_calibrador_y_reloj_corridos():
    """Un tono apenas corrido de 1 kHz no pierde nivel en un registro largo; el ruido de fondo no cuenta."""
    t = np.arange(FS * 30) / FS
    tono = 0.1 * np.sin(2 * np.pi * 1000.37 * t) + 0.01 * np.random.default_rng(9).standard_normal(t.size)
    assert rms_at(tono, FS) == pytest.approx(0.1 / np.sqrt(2), rel=1e-3)


def test_a_y_z_a_la_vez_y_ruido_rosa_baja_con_a(tmp_path):
    x = np.convolve(_ruido(10, FS * 3), np.ones(200) / 200, "same")  # casi todo en graves: A lo atenúa mucho
    r = analyze_recording(_wav(tmp_path, np.column_stack((x, x))), _cfg(weightings=("A", "Z")))
    assert set(r.by_weighting) == {"A", "Z"}
    assert r.by_weighting["A"].leq_db["L"] < r.by_weighting["Z"].leq_db["L"] - 10


def test_criterio_de_regresion_como_calculatetaue():
    """El criterio de regresión es el máximo después del primer cruce, sin límite de maxtau1 (calculatetaue.m)."""
    fs = 10000
    tau = np.arange(int(0.2 * fs)) / fs
    phi = np.exp(-tau / 0.003)
    phi[int(0.004 * fs) :] = -0.01
    phi[int(0.1 * fs)] = 0.4  # pico tardío, más allá de los 20 ms de maxtau1
    assert peak_after_first_zero(phi, fs) == pytest.approx(0.4)  # el phi1 de tau1_phi1 no vería ese pico
    phi2 = phi.copy()
    phi2[int(0.1 * fs)] = 0.05
    assert tau_e(phi2, fs).delta == 0  # sin picos sobre 0,1: tau_e es el primer retardo con phi < 0,1
    assert tau_e(phi2, fs).taue == pytest.approx(0.0, abs=0.004)


def test_taue_min_filtrado_por_r():
    s = {"L": {"taue_ms": np.array([0.1, 5.0, 9.0]), "taue_R": np.array([0.0, 0.9, 0.5])}}
    assert taue_min_ms(s) == 0.1
    assert taue_min_ms(s, r_min=0.85) == 5.0


def test_cancelar(tmp_path):
    x = np.column_stack((_ruido(11, FS * 3), _ruido(12, FS * 3)))
    with pytest.raises(Cancelled):
        analyze_recording(_wav(tmp_path, x), _cfg(), cancel=lambda: True)


def test_tramo_corto_avisa(tmp_path):
    x = np.column_stack((_ruido(13, FS // 4), _ruido(14, FS // 4)))
    with pytest.raises(ValueError, match="2T"):
        analyze_recording(_wav(tmp_path, x), _cfg())


def test_exportacion(tmp_path):
    x = np.column_stack((_ruido(15, FS * 3), _ruido(16, FS * 3)))
    r = analyze_recording(_wav(tmp_path, x), _cfg(weightings=("A", "Z")), place="Mesitas")
    write_summary_csv([r], tmp_path / "largo.csv")
    write_wide_csv([r], tmp_path / "ancho.csv")
    paths = write_series_csv(r, tmp_path / "series")
    largo = pd.read_csv(tmp_path / "largo.csv", encoding="utf-8-sig")
    assert set(largo.ponderacion) == {"A", "Z"} and set(largo.canal) == {"L", "R", "LR", "IACF"}
    fila = largo[(largo.ponderacion == "A") & (largo.canal == "IACF") & (largo.parametro == "iacc")].iloc[0]
    assert fila.range == pytest.approx(r.by_weighting["A"].summary["IACF"]["iacc"]["range"], rel=1e-4)
    ancho = pd.read_csv(tmp_path / "ancho.csv", encoding="utf-8-sig")
    assert len(ancho) == 1 and "A_IACF_tau_iacc_ms_p90_p10" in ancho.columns and ancho.lugar[0] == "Mesitas"
    assert len(paths) == 2 and "L_tau1_ms" in pd.read_csv(paths[0], encoding="utf-8-sig").columns
    assert len(summary_rows(r)) == 2 * (3 * 15 + 4)


def test_mono_igual_al_oido_izquierdo_de_un_estereo(tmp_path):
    """La ACF de un archivo mono es la misma que la del oído izquierdo de un estéreo con esa señal."""
    x = np.convolve(_ruido(30, FS * 3), np.ones(30) / 30, "same")
    otro = np.convolve(_ruido(31, FS * 3), np.ones(30) / 30, "same")
    pm = tmp_path / "mono.wav"
    sf.write(pm, x, FS, subtype="PCM_24")
    ps = _wav(tmp_path, np.column_stack((x, otro)))
    cfg = _cfg(weightings=("A", "Z"))
    mono, est = analyze_recording(pm, cfg), analyze_recording(ps, cfg)
    assert mono.mono and mono.ears == ("M",) and not est.mono
    for w in ("A", "Z"):
        a, b = mono.by_weighting[w], est.by_weighting[w]
        assert a.iacf is None and a.iacf_matrix is None and "IACF" not in a.summary and "LR" not in a.summary
        assert "IACF" not in a.long_term and set(a.leq_db) == {"M"}
        for key in ("level_db", "tau1_ms", "phi1", "wphi0_ms", "taue_ms", "taue_R", "taue_kato_ms"):
            assert np.array_equal(a.acf["M"][key], b.acf["L"][key], equal_nan=True), key
        assert a.summary["M"]["phi1"] == b.summary["L"]["phi1"]
        assert a.leq_db["M"] == pytest.approx(b.leq_db["L"])
        assert a.long_term["M"] == pytest.approx(b.long_term["L"], nan_ok=True)
        assert np.array_equal(a.nacf["M"], b.nacf["L"], equal_nan=True)


def test_mono_calibracion_y_exportacion(tmp_path):
    from openpyxl import load_workbook

    t = np.arange(FS * 4) / FS
    tono = 0.1 * np.sin(2 * np.pi * 1000 * t)
    pm = tmp_path / "tono.wav"
    sf.write(pm, tono, FS, subtype="PCM_24")
    c = Calibration.from_files(pm)  # tono mono: la misma sensibilidad para los dos canales
    assert c.sens_l == c.sens_r
    r = analyze_recording(pm, _cfg(), calibration=c, place="Prueba")
    assert r.by_weighting["A"].leq_db["M"] == pytest.approx(94, abs=0.05) and not r.warnings
    # calibración de dos canales distintos sobre una grabación mono: se avisa cuál se usó
    r2 = analyze_recording(pm, _cfg(), calibration=Calibration(1.0, 2.0))
    assert any("canal izquierdo" in w for w in r2.warnings)

    write_summary_csv([r], tmp_path / "largo.csv")
    write_wide_csv([r], tmp_path / "ancho.csv")
    paths = write_series_csv(r, tmp_path / "series")
    write_excel([r], tmp_path / "r.xlsx")
    largo = pd.read_csv(tmp_path / "largo.csv", encoding="utf-8-sig")
    assert set(largo.canal) == {"M"} and len(largo) == len(summary_rows(r)) == 15
    ancho = pd.read_csv(tmp_path / "ancho.csv", encoding="utf-8-sig")
    assert "A_M_tau1_ms_range" in ancho.columns and not any("IACF" in c for c in ancho.columns)
    serie = pd.read_csv(paths[0], encoding="utf-8-sig")
    assert "M_phi1" in serie.columns and not any(c.startswith("IACF") or c.startswith("L_") for c in serie.columns)
    assert load_workbook(tmp_path / "r.xlsx").sheetnames == ["Resumen", "Por medición", "Datos", "tono A"]


def test_mas_de_dos_canales_se_rechaza(tmp_path):
    p = tmp_path / "tres.wav"
    sf.write(p, np.zeros((FS, 3)), FS, subtype="PCM_16")
    with pytest.raises(ValueError, match="3 canales"):
        analyze_recording(p, _cfg())


def test_metodo_de_taue_elegible(tmp_path):
    x = np.column_stack((_ruido(20, FS * 3), _ruido(21, FS * 3)))
    x = np.column_stack((np.convolve(x[:, 0], np.ones(40) / 40, "same"), np.convolve(x[:, 1], np.ones(40) / 40, "same")))
    p = _wav(tmp_path, x)
    sato = analyze_recording(p, _cfg(weightings=("Z",))).by_weighting["Z"].acf["L"]
    kato = analyze_recording(p, _cfg(weightings=("Z",), taue_method="kato")).by_weighting["Z"]
    s = kato.acf["L"]
    assert np.array_equal(sato["taue_ms"], sato["taue_sato_ms"])  # por defecto, el método validado contra MATLAB
    assert np.array_equal(s["taue_sato_ms"], sato["taue_sato_ms"])  # Sato sigue disponible con el otro método elegido
    esperado = np.where(np.isfinite(s["taue_kato_ms"]), s["taue_kato_ms"], s["taue_cross_ms"])
    assert np.array_equal(s["taue_ms"], esperado) and np.all(np.isfinite(s["taue_ms"]))
    assert kato.summary["L"]["taue_ms"]["median"] == pytest.approx(np.median(esperado))
    with pytest.raises(ValueError, match="método"):
        analyze_recording(p, _cfg(taue_method="otro"))


def test_exportacion_excel_con_numeros_reales(tmp_path):
    from openpyxl import load_workbook

    x = np.column_stack((_ruido(18, FS * 3), _ruido(19, FS * 3)))
    r = analyze_recording(_wav(tmp_path, x), _cfg(weightings=("A", "Z")), place="Mesitas")
    path = tmp_path / "resultados.xlsx"
    write_excel([r], path)
    book = load_workbook(path, data_only=True)
    assert book.sheetnames == ["Resumen", "Por medición", "Datos", "s A", "s Z"]
    filas = list(book["Resumen"].iter_rows(values_only=True))
    col = {name: i for i, name in enumerate(filas[0])}
    fila = next(f for f in filas[1:] if f[col["ponderacion"]] == "A" and f[col["canal"]] == "IACF" and f[col["parametro"]] == "iacc")
    assert isinstance(fila[col["range"]], float)  # número y no texto: Excel no depende de la coma o el punto regional
    assert fila[col["range"]] == pytest.approx(r.by_weighting["A"].summary["IACF"]["iacc"]["range"])
    assert len(filas) == 1 + 2 * (3 * 15 + 4)
    series = list(book["s A"].iter_rows(values_only=True))
    col = {name: i for i, name in enumerate(series[0])}
    s = r.by_weighting["A"].acf["L"]["phi1"]
    assert [f[col["L_phi1"]] for f in series[1 : s.size + 1]] == pytest.approx(list(s))
    assert any(f[1] == "tramo_fin_s" and f[2] == pytest.approx(3.0) for f in book["Datos"].iter_rows(values_only=True))
    write_excel([r], tmp_path / "sin_series.xlsx", include_series=False)
    assert load_workbook(tmp_path / "sin_series.xlsx").sheetnames == ["Resumen", "Por medición", "Datos"]


# --- ecualización de los DPA --------------------------------------------------------------------

@pytest.mark.parametrize("fs", [44100, 48000])
def test_fir_de_los_dpa_corrige_la_curva(fs):
    h = design_fir(fs)
    w = np.linspace(500, min(16000, fs / 2 - 500), 400)
    resp = 20 * np.log10(np.abs(np.array([np.sum(h * np.exp(-2j * np.pi * f * np.arange(h.size) / fs)) for f in w])))
    objetivo = correction_db(w)
    assert np.max(np.abs(resp - objetivo)) < 0.5  # dB
    assert 20 * np.log10(abs(np.sum(h * np.exp(-2j * np.pi * 1000 * np.arange(h.size) / fs)))) == pytest.approx(0, abs=1e-6)


def test_el_realce_medido_es_de_unos_10_db_y_se_compensa():
    f, c = load_curves()
    assert correction_db(np.array([11500.0]))[0] == pytest.approx(-10, abs=2.0)
    assert abs(correction_db(np.array([100.0]))[0]) < 1e-9  # abajo de la transición no se toca
    assert c.size == 463


def test_fir_no_agrega_diferencia_interaural():
    x = _ruido(17, FS * 2)
    st = apply_eq(np.column_stack((x, x)), FS)
    assert np.array_equal(st[:, 0], st[:, 1]) and st.shape == (x.size, 2)


def test_eq_no_mueve_la_calibracion(tmp_path):
    t = np.arange(FS * 4) / FS
    x = 0.1 * np.sin(2 * np.pi * 1000 * t)
    p = _wav(tmp_path, np.column_stack((x, x)))
    c = Calibration.from_files(p)
    r = analyze_recording(p, _cfg(eq_dpa=True), calibration=c)
    assert r.by_weighting["A"].leq_db["L"] == pytest.approx(94, abs=0.05)


# --- grabaciones reales contra el MATLAB de Sato --------------------------------------------------

@pytest.mark.skipif(not GRABACIONES.exists(), reason="sin las grabaciones del Drive")
@pytest.mark.parametrize("nombre", ["STE-001", "STE-007"])
def test_grabacion_real_contra_matlab(tmp_path, nombre):
    """60 s de grabación real, 2T = 2 s, paso 0,1 s, media por cuadro como Sato (ver docs/validacion_MATLAB.md)."""
    x, fs = sf.read(GRABACIONES / f"{nombre}.wav", always_2d=True, dtype="int16")
    p = tmp_path / "recorte.wav"
    sf.write(p, x[: 60 * fs], fs, subtype="PCM_16")
    r = analyze_recording(p, AnalysisConfig(weightings=("A", "Z"), demean="frame", width_method="matlab", taue_paper_filter=False, taue_fine_deltas=False))  # τe como calculatetaue.m
    for w, pond in (("A", 1), ("Z", 0)):
        wr = r.by_weighting[w]
        for ear in "LR":
            ml = pd.read_csv(REF / f"{nombre}_{ear}_{pond}_ML.csv")
            s = wr.acf[ear]
            assert len(ml) == s["tau1_ms"].size
            assert np.max(np.abs(ml.phi0_db - s["phi0_db"])) < 1e-6
            assert np.max(np.abs(ml.tau1_ms - s["tau1_ms"])) <= 1000 / fs + 1e-9  # a lo sumo una muestra
            assert np.max(np.abs(ml.phi1 - s["phi1"])) < 2e-3
            assert np.max(np.abs(ml.wphi0_ms - s["wphi0_ms"])) < 2e-3
            assert np.sum((ml.taue_R == 0) != (s["taue_R"] == 0)) == 0  # los mismos cuadros van a la definición directa
            d_ml, d_py = np.round(ml.delta_s.values * 1000), np.round(s["delta_ms"])
            assert np.sum(d_ml != d_py) <= 2
            igual = (ml.taue_R.values > 0) & (d_ml == d_py)
            rel = np.abs(ml.taue_raw.values[igual] - s["taue_ms"][igual]) / np.abs(s["taue_ms"][igual])
            if igual.any():
                assert np.median(rel) < 1e-3
            directo = ml.taue_R.values == 0
            assert np.allclose(ml.taue_raw.values[directo] * 1000, s["taue_ms"][directo], rtol=1e-9)  # MATLAB: segundos
        ml = pd.read_csv(REF / f"{nombre}_IACF_{pond}_ML.csv")
        i = wr.iacf
        k = i["iacc"].size
        assert np.max(np.abs(ml.iacc.values[:k] - i["iacc"])) < 5e-3
        assert np.mean(np.abs(ml.tau_iacc_ms.values[:k] - i["tau_iacc_ms"]) > 1e-6) < 0.07


@pytest.mark.parametrize("demean", ["frame", "global"])
@pytest.mark.parametrize("int_s", [0.5, 2.0])
def test_acf_series_por_bloques_igual_a_la_fft_de_cada_ventana(demean, int_s):
    """El camino rápido (suma de bloques de un paso) da la misma serie que frame_nacf cuadro por cuadro."""
    from acfiacf.analysis import _acf_series
    fs = 16000
    rng = np.random.default_rng(3)
    y = np.convolve(rng.standard_normal(fs * 8), np.ones(20) / 20, "same") + 0.05
    y[fs * 3 : fs * 4] = 0  # un tramo en silencio: cuadros sin valor en los dos caminos
    c = AnalysisConfig(int_s=int_s, tmax_s=min(0.2, int_s / 5), demean=demean)
    lento, nl, _, _ = _acf_series(y, fs, c, 1.0, None, None, fast=False)
    rapido, nr, _, _ = _acf_series(y, fs, c, 1.0, None, None, fast=True)
    for key in ("level_db", "tau1_ms", "phi1", "wphi0_ms", "taue_ms", "taue_R"):
        assert np.array_equal(np.isnan(lento[key]), np.isnan(rapido[key])), key
        assert np.allclose(lento[key], rapido[key], atol=1e-5, equal_nan=True), key
    assert np.allclose(nl, nr, atol=1e-5, equal_nan=True)



def test_ponderacion_c(tmp_path):
    """La ponderación C da 0 dB a 1 kHz y los valores de la IEC 61672-1 en graves y medios, y el análisis la acepta."""
    from scipy.signal import sosfreqz
    from acfiacf.filters import c_weighting_sos
    freqs = [20, 63, 100, 1000]
    _, h = sosfreqz(c_weighting_sos(48000), worN=freqs, fs=48000)
    assert np.allclose(20 * np.log10(np.abs(h)), [-6.2, -0.8, -0.3, 0.0], atol=0.05)
    t = np.arange(FS * 6) / FS
    tono = 0.1 * np.sin(2 * np.pi * 50 * t) + 0.001 * np.random.default_rng(7).standard_normal(t.size)  # un grave de 50 Hz
    r = analyze_recording(_wav(tmp_path, np.column_stack((tono, tono))), _cfg(weightings=("A", "C", "Z")))
    assert list(r.by_weighting) == ["A", "C", "Z"]
    lc, la = r.by_weighting["C"].leq_db["L"], r.by_weighting["A"].leq_db["L"]
    assert lc - la > 20  # en 50 Hz la A atenúa unos 30 dB y la C menos de 1.5


def test_resumen_con_el_formato_de_la_tesis(tmp_path):
    """CSV con las 50 columnas del archivo 9, la IACF siempre en las mediciones estéreo y el nombre con cómo se analizó."""
    import csv
    from acfiacf.analysis import resumen_filename, write_resumen
    rng = np.random.default_rng(5)
    x = rng.standard_normal((FS * 6, 2)) * 0.1
    r = analyze_recording(_wav(tmp_path, x), _cfg())
    out = tmp_path / "r.csv"
    write_resumen([r], out, ("L", "R"))
    with open(out, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f))
    head = filas[0]
    params = ["LAeq", "tau1", "phi1", "wphi0", "taue_sato", "taue_R", "R", "delta_t", "ll_db", "iacc", "tau_iacc", "wiacc"]
    assert head == ["medicion", "canal"] + [f"{p}_{s}" for p in params for s in ("mean", "median", "range", "p90_p10", "masd")]
    assert [f[1] for f in filas[1:]] == ["L e IACF", "R e IACF"]
    assert filas[1][head.index("iacc_median")] == filas[2][head.index("iacc_median")]
    nombre = resumen_filename([r], ("L", "R"))
    assert nombre == "ando_2T_0_5s_step_250ms_taumax_200ms_pond_A_sin_filtro_L_R_tauE_iterativo_todos_iterativo_R_Rmin.csv"
    assert resumen_filename([replace(r, config=replace(r.config, int_s=2.0, step_s=0.1, eq_dpa=True))], ("L",)) ==         "ando_2T_2s_step_100ms_taumax_200ms_pond_A_filtro_DPA_L_tauE_iterativo_todos_iterativo_R_Rmin.csv"


def test_resumen_maximo_entre_los_dos_oidos(tmp_path):
    """Con MAX cada valor es el mayor de L y R."""
    import csv
    from acfiacf.analysis import write_resumen
    x = np.random.default_rng(9).standard_normal((FS * 6, 2)) * np.array([0.1, 0.3])  # R más fuerte que L
    r = analyze_recording(_wav(tmp_path, x), _cfg())
    out = tmp_path / "m.csv"
    write_resumen([r], out, ("L", "R", "MAX"))
    with open(out, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f))
    head = filas[0]
    por_canal = {f[1]: f for f in filas[1:]}
    assert list(por_canal) == ["L e IACF", "R e IACF", "Máximo entre L y R e IACF"]
    for col in ("LAeq_median", "tau1_median", "taue_sato_p90_p10", "wphi0_range"):
        i = head.index(col)
        a, b, m = (float(por_canal[c][i]) for c in por_canal)
        assert m == max(a, b)


def test_resumen_elige_metodos_de_taue(tmp_path):
    import csv
    from acfiacf.analysis import resumen_filename, write_resumen
    r = analyze_recording(_wav(tmp_path, np.random.default_rng(3).standard_normal((FS * 6, 2)) * 0.1), _cfg())
    out = tmp_path / "t.csv"
    write_resumen([r], out, ("L",), ("directo", "kato"))
    head = next(csv.reader(open(out, encoding="utf-8-sig", newline="")))
    assert "taue_directo_masd" in head and "taue_kato_median" in head
    assert not any(c.startswith(("taue_sato", "taue_R", "R_", "delta_t")) for c in head)
    assert resumen_filename([r], ("L",), ("kato", "directo")).endswith("_L_tauE_directo_kato.csv")
