"""Validación de la ACF con estímulos de resultado teórico conocido (y contra el ACF.py de Sato)."""
import numpy as np
import pytest

from acfiacf import reference as ref
from acfiacf import stimuli as st
from acfiacf import theory as th
from acfiacf.acf_factors import running_acf_parameters, tau1_phi1, tau_e, wphi0
from acfiacf.correlogram import direct_nacf, frame_nacf
from acfiacf.filters import a_weighting_response_db

FS = 44100


def nacf(x, int_s=1.0, tmax=0.2):
    return frame_nacf(x, FS, int_s, tmax)[0]


def test_filtro_A_ganancias():
    g = a_weighting_response_db([100, 1000], FS)
    assert abs(g[1]) < 0.05  # 0 dB a 1 kHz
    assert abs(g[0] - (-19.1)) < 0.2  # valor normalizado a 100 Hz


def test_fft_igual_a_definicion_directa():
    x = st.white_noise(0.4, 8000, seed=3)
    a, ra = frame_nacf(x, 8000, 0.2, 0.05)
    b, rb = direct_nacf(x, 8000, 0.2, 0.05)
    assert np.max(np.abs(a - b)) < 1e-10
    assert ra == pytest.approx(rb)


@pytest.mark.parametrize("f", [125, 500, 2000])
def test_seno(f):
    phi = nacf(st.sine(f, 2.0, FS))
    tau1, phi1 = tau1_phi1(phi, FS, refine=True)
    assert tau1 == pytest.approx(th.sine_tau1(f), rel=1e-3)
    assert phi1 > 0.999
    assert wphi0(phi, FS) == pytest.approx(th.sine_wphi0(f), rel=0.02)


def test_tono_complejo_fundamental_ausente():
    phi = nacf(st.complex_tone(200, range(3, 9), 2.0, FS))
    tau1, phi1 = tau1_phi1(phi, FS)
    assert tau1 == pytest.approx(1 / 200, abs=1e-4)  # el pitch virtual es f0, aunque f0 no esté
    assert phi1 > 0.9


def test_ruido_blanco_sin_periodicidad():
    phi = nacf(st.white_noise(2.0, FS))
    _, phi1 = tau1_phi1(phi, FS)
    assert phi1 < 0.1
    assert tau_e(phi, FS, phi1).taue < 1e-3  # sin correlación: tau_e ~ una muestra


@pytest.mark.parametrize("fc", [500, 1000, 2000])
def test_ruido_pasabajos_wphi0(fc):
    phi = nacf(st.lowpass_noise(fc, 4.0, FS, seed=2), int_s=3.0)
    assert wphi0(phi, FS) == pytest.approx(th.lowpass_wphi0(fc), rel=0.06)


def test_ruido_pasabanda_phi1():
    phi = nacf(st.bandpass_noise(1000, 200, 4.0, FS, seed=5), int_s=3.0)
    tau1, phi1 = tau1_phi1(phi, FS)
    assert tau1 == pytest.approx(1e-3, abs=1e-4)
    assert phi1 == pytest.approx(th.bandpass_phi1(1000, 200), abs=0.04)


def test_ruido_rizado():
    phi = nacf(st.rippled_noise(0.004, 1.0, 3.0, FS, seed=6), int_s=2.0)
    tau1, phi1 = tau1_phi1(phi, FS)
    assert tau1 == pytest.approx(0.004, abs=1e-4)
    assert phi1 == pytest.approx(th.rippled_phi1(1.0), abs=0.04)


@pytest.mark.parametrize("f0,te", [(500, 0.02), (500, 0.05), (1000, 0.01), (300, 0.1)])
def test_taue_sobre_acf_exacta(f0, te):
    """El algoritmo, sin ruido de estimación: debe recuperar el tau_e teórico."""
    ex = th.resonator_acf(f0, te, FS, 8820)
    _, p1 = tau1_phi1(ex, FS)
    r = tau_e(ex, FS, p1)
    assert r.taue == pytest.approx(te, rel=2e-3)
    assert r.r > 0.99


def test_taue_primera_ventana():
    """skip_first=False agrega el origen (0 s, 0 dB) como un punto más de la regresión de Sato."""
    from acfiacf.acf_factors import regression_points

    ex = th.resonator_acf(500, 0.02, FS, 8820)
    lg = 10 * np.log10(np.maximum(np.abs(ex), 1e-12))
    t_sin, _ = regression_points(lg, FS, 0.005, 9)
    t_con, v_con = regression_points(lg, FS, 0.005, 9, skip_first=False)
    assert len(t_con) == len(t_sin) + 1 and t_con[0] == 0 and v_con[0] == 0
    assert tau_e(ex, FS, skip_first=False).taue == pytest.approx(0.02, rel=2e-3)  # una sola pendiente: da lo mismo
    # Caída rápida y después picos lentos: el origen es un punto entre diez y la recta sigue en los picos lentos,
    # así que tau_e casi no cambia (60,2 a 61,2 ms) y R baja. Incluir la primera ventana no lo convierte en Kato.
    dos = 0.6 * th.resonator_acf(1500, 0.003, FS, 8820) + 0.4 * th.resonator_acf(60, 0.1, FS, 8820)
    sin, con = tau_e(dos, FS), tau_e(dos, FS, skip_first=False)
    assert sin.taue == pytest.approx(0.0602, rel=0.01)
    assert con.taue == pytest.approx(sin.taue, rel=0.05) and con.r < sin.r


def test_taue_sobre_senal_resonador():
    """Con ruido de estimación el valor fluctúa: la mediana de varias realizaciones sí es fiable."""
    vals = []
    for seed in range(5):
        phi = nacf(st.resonator_noise(500, 0.02, 12.0, FS, seed=seed), int_s=10.0)
        _, p1 = tau1_phi1(phi, FS)
        vals.append(tau_e(phi, FS, p1).taue)
    assert np.median(vals) == pytest.approx(0.02, rel=0.15)


@pytest.mark.skipif(not ref.sato_available(), reason="no se encuentra la carpeta de Sato")
@pytest.mark.parametrize(
    "x",
    [st.sine(500, 3.0, FS), st.lowpass_noise(1000, 3.0, FS), st.resonator_noise(500, 0.03, 3.0, FS)],
    ids=["seno", "pasabajos", "resonador"],
)
def test_coincide_con_script_de_sato(x):
    sato = ref.run_sato_acf(x, FS)
    mine = running_acf_parameters(x, FS)
    k = min(len(sato), len(mine["tau1_ms"]))
    assert len(sato) == len(mine["tau1_ms"])
    assert np.max(np.abs(mine["phi0_db"][:k] - sato[:k, 1])) < 1e-3
    assert np.max(np.abs(mine["tau1_ms"][:k] - sato[:k, 2])) < 1e-3
    assert np.max(np.abs(mine["phi1"][:k] - sato[:k, 3])) < 1e-3
    assert np.max(np.abs(mine["wphi0_ms"][:k] - sato[:k, 4])) < 1e-3


def test_tau_e_kato_exponencial():
    """ACF teórica exp(-tau/a)*cos(2 pi f0 tau): la envolvente cruza 0,1 (-10 dB) en tau = a*ln(10)."""
    from acfiacf.acf_factors import tau_e_kato

    fs, f0, te = 44100, 500.0, 0.020  # envolvente 10log10 exp(-tau/a) = -10 dB en tau = a*ln(10)
    a = te / np.log(10)
    tau = np.arange(int(0.2 * fs)) / fs
    phi = np.exp(-tau / a) * np.cos(2 * np.pi * f0 * tau)
    t, n = tau_e_kato(phi, fs)  # τ1 lo busca el método (Sato y Wu 2011)
    assert n >= 3
    assert abs(t - te) / te < 0.03


def test_filtro_del_paper_en_delta_largo():
    """Sato y Wu (2011, p. 435): con Δτ ≥ 20 ms los tres primeros picos entran siempre y los siguientes sólo sobre el límite."""
    from acfiacf.acf_factors import regression_points

    fs = 1000
    lg = np.full(200, -30.0)
    for k, v in enumerate((-2, -4, -6, -8, -20, -3, -25, -4, -30), start=1):
        lg[k * 20 + 5] = v
    t_all, _ = regression_points(lg, fs, 0.02, 9)
    t_f, v_f = regression_points(lg, fs, 0.02, 9, floor_db=-7.0)
    assert len(t_all) == 9 and list(v_f) == [-2, -4, -6, -3, -4]  # los tres primeros siempre, después sólo > −7 dB
