"""Validación de la IACF con estímulos de resultado conocido (y contra el script IACF de Sato)."""
import numpy as np
import pytest

from acfiacf import reference as ref
from acfiacf import stimuli as st
from acfiacf import theory as th
from acfiacf.iacf import (
    direct_iacf,
    frame_iacf,
    iacf_factors,
    lsd_percent,
    rmse,
    running_iacf_parameters,
)

FS = 44100


def factors(stereo, int_s=1.0, **kw):
    tau, phi = frame_iacf(stereo[:, 0], stereo[:, 1], FS, int_s)
    return iacf_factors(tau, phi, **kw)


def test_fft_igual_a_definicion_directa():
    s = st.interaural_delay(st.white_noise(0.5, 8000, seed=1), 0.0005, 8000)
    t1, p1 = frame_iacf(s[:, 0], s[:, 1], 8000, 0.2)
    t2, p2 = direct_iacf(s[:, 0], s[:, 1], 8000, 0.2)
    assert np.max(np.abs(p1 - p2)) < 1e-10


@pytest.mark.parametrize("delay", [0.0005, -0.0005, 0.0003])
def test_retardo_interaural_y_signo(delay):
    s = st.interaural_delay(st.white_noise(2.5, FS, seed=4), delay, FS)
    iacc, tau, _ = factors(s)
    assert iacc > 0.99
    # convención de Sato: canal derecho retardado (delay>0) -> tau_IACC negativo
    assert tau == pytest.approx(-delay, abs=1.5 / FS)


def test_ruido_independiente():
    iacc, _, _ = factors(st.binaural_independent_noise(2.5, FS, seed=5))
    assert iacc < 0.05


def test_correlacion_parcial():
    iacc, _, _ = factors(st.binaural_partial_noise(0.5, 3.0, FS, seed=6), int_s=2.0)
    assert iacc == pytest.approx(0.5, abs=0.04)


def test_la_diferencia_de_nivel_no_cambia_el_iacc():
    n = st.white_noise(2.5, FS, seed=7)
    a = factors(np.column_stack((n, n)))[0]
    b = factors(np.column_stack((n, 0.3 * n)))[0]
    assert a == pytest.approx(b, abs=1e-6)


def test_seno_con_retardo_ancho_del_pico():
    s = st.interaural_delay(st.sine(500, 2.5, FS), 0.0003, FS)
    iacc, tau, w = factors(s)
    assert iacc > 0.999
    assert tau == pytest.approx(-0.0003, abs=1.5 / FS)
    assert w == pytest.approx(th.sine_wiacc(500), rel=0.05)


def test_pasabajos_ancho_del_pico():
    x = st.lowpass_noise(500, 4.0, FS, seed=16)
    iacc, tau, w = factors(np.column_stack((x, x)), int_s=3.0)
    assert iacc > 0.999
    assert abs(tau) < 1.5 / FS
    assert w == pytest.approx(th.lowpass_wiacc(500), rel=0.06)


def test_rmse_y_lsd():
    n = st.white_noise(1.0, FS, seed=8)
    assert rmse(n, n) == 0.0
    assert lsd_percent(n, n) == 0.0
    assert rmse(n, 0.5 * n) > 0
    assert lsd_percent(n, 0.5 * n) > 0


@pytest.mark.skipif(not ref.sato_available(), reason="no se encuentra la carpeta de Sato")
def test_coincide_con_script_de_sato():
    s = st.interaural_delay(st.white_noise(4.0, FS, seed=12), 0.0005, FS)
    sato = ref.run_sato_iacf(s, FS)
    mine = running_iacf_parameters(s, FS)
    k = min(len(sato), len(mine["iacc"]))
    assert k >= 20
    assert np.max(np.abs(mine["iacc"][:k] - sato[:k, 1])) < 2e-3
    assert np.max(np.abs(mine["tau_iacc_ms"][:k] - sato[:k, 2])) < 1.5 / FS * 1000
    # el método de ancho "sato" reproduce el código original (sin interpolar, lado derecho desde una muestra antes del pico)
    mine_w = running_iacf_parameters(s, FS, width_method="sato")
    assert np.max(np.abs(mine_w["wiacc_ms"][:k] - sato[:k, 3])) < 1e-6
