"""Comparación con el software de Sato en MATLAB (R2026b), sin necesitar MATLAB para correr los tests.

Los CSV de tests/referencia_matlab/ los generó scripts/matlab/correr_validacion.m ejecutando, sin GUI, las
funciones originales de Sato (correlogram.m, acffactor1/2.m, calculatetaue.m/regpoints.m, calculateiacf.m,
iacffactor.m) sobre los estímulos de data/. audioread normaliza a [-1, 1], igual que soundfile.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import soundfile as sf

from acfiacf.acf_factors import running_acf_parameters
from acfiacf.audio import load_audio
from acfiacf.iacf import running_iacf_parameters

DATA = Path(__file__).resolve().parents[1] / "data"
REF = Path(__file__).resolve().parent / "referencia_matlab"

ACF_ESTIMULOS = sorted(p.stem for p in (DATA / "estimulos").glob("acf_*.wav"))
IACF_ESTIMULOS = sorted(p.stem for p in (DATA / "estimulos").glob("iacf_*.wav"))
# estímulos donde tau_e se calcula por regresión sobre una ACF que decae (los demás son tonos puros,
# trenes de pulsos o ruido blanco: la regresión es degenerada y en MATLAB también da valores sin sentido)
TAUE_ESTIMULOS = [
    "acf_resonador_f0_500Hz_taue20ms",
    "acf_resonador_f0_500Hz_taue50ms",
    "acf_ruido_pasabajos_fc500Hz",
    "acf_ruido_pasabajos_fc1000Hz",
    "acf_ruido_pasabanda_f0_1000Hz_bw200Hz",
    "acf_ruido_rizado_retardo4ms_ganancia1",
]


def _acf(nombre):
    if nombre == "IRN_tmax200":
        x, fs, _ = load_audio(DATA / "estimulo_fausto" / "IRN_base2_pert32.wav")
        return x, fs, dict(int_s=0.05, tmax=0.2, step=0.01)
    x, fs, _ = load_audio(DATA / "estimulos" / f"{nombre}.wav")
    return x, fs, dict(int_s=1.0, tmax=0.2, step=0.1)


@pytest.mark.parametrize("nombre", ACF_ESTIMULOS + ["IRN_tmax200"])
def test_acf_factores_vs_matlab(nombre):
    ml = pd.read_csv(REF / f"{nombre}_ML.csv")
    x, fs, kw = _acf(nombre)
    py = running_acf_parameters(x, fs, a_weight=True, **kw)
    assert len(ml) == len(py["time_s"])
    assert np.allclose(ml.time_s, py["time_s"])
    assert np.max(np.abs(ml.phi0_db - py["phi0_db"])) < 1e-6  # dB (misma escala: audioread normaliza a ±1)
    assert np.max(np.abs(ml.tau1_ms - py["tau1_ms"])) < 1e-6
    assert np.max(np.abs(ml.phi1 - py["phi1"])) < 4e-3  # difieren el filtro A (tf vs SOS) y la FFT
    assert np.max(np.abs(ml.wphi0_ms - py["wphi0_ms"])) < 1e-3


@pytest.mark.parametrize("nombre", TAUE_ESTIMULOS + ["IRN_tmax200"])
def test_taue_vs_matlab(nombre):
    ml = pd.read_csv(REF / f"{nombre}_ML.csv")
    x, fs, kw = _acf(nombre)
    py = running_acf_parameters(x, fs, a_weight=True, **kw)
    d_ml = np.round(ml.delta_s.values * 1000)
    d_py = np.round(py["delta_ms"])
    assert (d_ml != d_py).sum() <= 2  # el Delta elegido casi siempre coincide (R casi empatado en el resto)
    reg = (ml.taue_R.values > 0) & (d_ml == d_py)
    rel = np.abs(ml.taue_raw.values[reg] - py["taue_ms"][reg]) / np.abs(py["taue_ms"][reg])
    assert np.median(rel) < 1e-2
    # cuadros de respaldo (sin regresión): MATLAB devuelve tau_e en SEGUNDOS, esta implementación en ms
    fb = (ml.taue_R.values == 0) & (py["taue_R"] == 0)
    assert np.allclose(ml.taue_raw.values[fb] * 1000, py["taue_ms"][fb], rtol=1e-9)


def test_matlab_taue_necesita_tmax_200ms():
    """Con tau_max = 0.1 s, regpoints.m de MATLAB falla (Index exceeds array bounds) cuando necesita Delta >= 20 ms.
    Esta implementación en cambio calcula con las ventanas que entran. Documentado en docs/validacion_MATLAB.md."""
    x, fs, kw = _acf("IRN_tmax200")
    py = running_acf_parameters(x, fs, a_weight=True, int_s=0.05, tmax=0.1, step=0.01)
    assert np.isfinite(py["taue_ms"]).all()


@pytest.mark.parametrize("nombre", IACF_ESTIMULOS)
def test_iacf_vs_matlab(nombre):
    ml = pd.read_csv(REF / f"{nombre}_ML.csv")
    x, fs = sf.read(DATA / "estimulos" / f"{nombre}.wav", dtype="float64", always_2d=True)
    py = running_iacf_parameters(x, fs, width_method="matlab")
    k = len(py["iacc"])  # MATLAB agrega ceros al final y calcula ~10 cuadros más; se comparan los completos
    assert np.allclose(ml.time_s.values[:k], py["time_s"])  # MATLAB sí tiene bien la columna de tiempo
    assert np.max(np.abs(ml.iacc.values[:k] - py["iacc"])) < 2e-3
    if nombre != "iacf_ruido_independiente":  # con IACF ~ruido, el máximo cae en otra muestra (ventana de ±1 ms)
        assert np.max(np.abs(ml.tau_iacc_ms.values[:k] - py["tau_iacc_ms"])) < 1e-6
        assert np.max(np.abs(ml.w_iacc_ms.values[:k] - py["wiacc_ms"])) < 1e-9
