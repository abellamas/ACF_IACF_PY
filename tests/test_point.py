"""Pruebas de la capa del plan (point.py, spectrum.py, wphi0_levels) con señales sintéticas de resultado conocido.

Son las verificaciones que el plan de investigación (sección 5) promete para el programa de cálculo.
"""
import numpy as np
import pytest

from acfiacf.acf_factors import wphi0, wphi0_levels
from acfiacf.point import (adaptive_window, analyze_point, compare_durations, rms_at, sensitivity_from_calibrator,
                           spl_db, summarize, summarize_series)
from acfiacf.spectrum import spectral_centroid

FS = 48000
DUR = 5.5  # 2T = 2 s más tmax = 0.2 s y paso 0,5 s -> 7 cuadros


def _t():
    return np.arange(int(DUR * FS)) / FS


def _analyze(stereo, **kw):
    return analyze_point(stereo, FS, int_s=2.0, step=0.5, **kw)


def _rng(seed=1):
    return np.random.default_rng(seed)


def test_tono_puro_1khz_tau1_1ms_y_phi1_cerca_de_1():
    tono = 0.3 * np.sin(2 * np.pi * 1000 * _t())
    r = _analyze(np.column_stack((tono, tono)))
    for oido in ("L", "R"):
        assert np.median(r["ears"][oido]["tau1_ms"]) == pytest.approx(1.0, abs=0.05)
        assert np.median(r["ears"][oido]["phi1"]) > 0.95


def test_ruido_blanco_phi1_bajo_y_taue_corto():
    ruido = _rng().standard_normal(int(DUR * FS)) * 0.1
    r = _analyze(np.column_stack((ruido, ruido)))
    assert np.median(r["ears"]["L"]["phi1"]) < 0.3
    assert np.median(r["ears"]["L"]["taue_ms"]) < 1.0


def test_misma_senal_en_los_dos_oidos_iacc_1_y_tau_iacc_0():
    ruido = _rng(2).standard_normal(int(DUR * FS)) * 0.1
    r = _analyze(np.column_stack((ruido, ruido)))
    assert np.all(r["iacf"]["iacc"] > 0.99)
    assert np.all(r["iacf"]["tau_iacc_ms"] == 0)


@pytest.mark.parametrize("canal_retrasado, signo", [(1, -1), (0, +1)])
def test_oido_retrasado_0_5_ms_da_tau_iacc_de_0_5_ms_en_valor_absoluto(canal_retrasado, signo):
    ruido = _rng(3).standard_normal(int(DUR * FS) + 24) * 0.1
    base, retrasado = ruido[24:], ruido[:-24]  # 24 muestras = 0,5 ms a 48 kHz
    st = np.column_stack((base, retrasado)) if canal_retrasado == 1 else np.column_stack((retrasado, base))
    r = _analyze(st)
    # Convención del paquete (la de Sato): tau_IACC < 0 si el derecho se retarda
    assert np.median(r["iacf"]["tau_iacc_ms"]) == pytest.approx(0.5 * signo, abs=0.03)
    assert np.median(r["iacf"]["iacc"]) > 0.95


def test_ruido_independiente_en_cada_oido_iacc_cerca_de_0():
    g = _rng(4)
    st = g.standard_normal((int(DUR * FS), 2)) * 0.1
    r = _analyze(st)
    assert np.max(r["iacf"]["iacc"]) < 0.1


def test_resumen_rango_y_p90_menos_p10():
    v = np.arange(1, 12)  # 1..11
    s = summarize(np.concatenate((v, [np.nan])))
    assert (s["n"], s["min"], s["max"], s["range"]) == (11, 1, 11, 10)
    assert (s["p10"], s["p90"], s["p90_p10"], s["median"]) == (2.0, 10.0, 8.0, 6.0)
    assert np.isnan(summarize([np.nan])["range"])


def test_resumen_con_corte_en_el_tiempo():
    t = np.arange(10.0)
    s = summarize_series({"a": np.arange(10.0), "time_s": t}, t=t, t_max=4)
    assert s["a"]["max"] == 4 and s["a"]["n"] == 5 and "time_s" not in s


def test_ventana_adaptativa_30_veces_taue_min_con_tope_y_piso():
    assert adaptive_window(20) == pytest.approx(0.6)
    assert adaptive_window(1) == 0.05      # piso
    assert adaptive_window(500) == 5.0     # tope: presente psicológico


def test_ventana_adaptativa_en_el_pipeline_cambia_ventana_y_paso():
    g = _rng(5)
    x = np.convolve(g.standard_normal(int(DUR * FS)), np.ones(40) / 40, mode="same") * 0.5  # ruido pasabajos
    r = _analyze(np.column_stack((x, x)), adaptive=True)
    w = r["window"]
    assert w["adaptive"] and w["int_s"] == pytest.approx(adaptive_window(w["taue_min_ms"]))
    assert w["step_s"] == pytest.approx(0.25 * w["int_s"])
    assert w["int_s"] != 2.0


def test_compare_durations_el_corte_usa_menos_cuadros():
    ruido = _rng(6).standard_normal(int(DUR * FS)) * 0.1
    r = _analyze(np.column_stack((ruido, ruido)))
    c = compare_durations(r, t_max=1.0)
    assert c["corto"]["L"]["tau1_ms"]["n"] < c["completo"]["L"]["tau1_ms"]["n"]


def test_calibracion_con_calibrador_de_94_db():
    t = np.arange(FS * 3) / FS
    cal = 0.1 * np.sin(2 * np.pi * 1000 * t) + 0.002 * _rng(7).standard_normal(t.size)
    k = sensitivity_from_calibrator(cal, FS)
    assert rms_at(cal * k, FS) == pytest.approx(20e-6 * 10 ** (94 / 20), rel=1e-6)
    assert spl_db(cal * k) == pytest.approx(94.0, abs=0.05)


def test_centroide_espectral():
    t = np.arange(FS * 2) / FS
    assert spectral_centroid(np.sin(2 * np.pi * 1000 * t), FS, 2.0) == pytest.approx(1000, abs=20)
    ruido = _rng(8).standard_normal(FS * 2)
    assert spectral_centroid(ruido, FS, 2.0) == pytest.approx(FS / 4, rel=0.05)


def test_anchos_a_varios_niveles_son_decrecientes_y_el_05_coincide_con_wphi0():
    x = np.convolve(_rng(9).standard_normal(FS), np.ones(30) / 30, mode="same")
    lags = 2000
    phi = np.array([np.dot(x[: FS - lags], x[j : j + FS - lags]) for j in range(lags)])
    phi = phi / phi[0]
    w = wphi0_levels(phi, FS)
    assert np.all(np.diff(w) <= 1e-12)
    assert w[4] == pytest.approx(wphi0(phi, FS, 0.5) * 1000)


def test_masd():
    from acfiacf.point import masd
    assert masd([1, 1, 1, 5, 5, 5], min_pairs=1) == pytest.approx(0.8)
    assert masd([1, 5, 1, 5, 1, 5], min_pairs=1) == 4
    assert masd([3.0] * 20) == 0
    assert np.isnan(masd([1, 5, 1, 5, 1, 5]))  # menos de 10 pares
    # el hueco no se saltea: pares (1,2), (2,nan) x, (nan,9) x, (9,10) -> |1| y |1|
    assert masd([1, 2, np.nan, 9, 10], min_pairs=1) == 1
    s = summarize(np.arange(30.0))
    assert s["masd"] == 1.0
