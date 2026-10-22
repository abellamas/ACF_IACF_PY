"""load_audio + factores de la ACF no dependen de los bits ni de fs (salvo la cuantización)."""
import numpy as np
import pytest
import soundfile as sf

from acfiacf.acf_factors import running_acf_parameters
from acfiacf.audio import load_audio


def _tono(fs, f0=500.0, dur=3.0, amp=0.3):
    t = np.arange(int(dur * fs)) / fs
    return amp * np.sin(2 * np.pi * f0 * t)


@pytest.mark.parametrize("fs", [8000, 22050, 44100, 48000, 96000])
@pytest.mark.parametrize("subtype,bits", [("PCM_16", 16), ("PCM_24", 24), ("PCM_32", 32), ("FLOAT", None)])
def test_formatos(tmp_path, fs, subtype, bits):
    p = tmp_path / "t.wav"
    sf.write(p, _tono(fs), fs, subtype=subtype)
    x, fs_leido, info = load_audio(p)
    assert fs_leido == fs and info.bits == bits
    assert abs(info.peak - 0.3) < 1e-3
    r = running_acf_parameters(x, fs, int_s=1.0, tmax=0.1, step=0.5, a_weight=False)
    # seno de 500 Hz: tau1 = 2 ms, phi1 ~ 1 (resolución de una muestra: 1/fs)
    assert np.allclose(r["tau1_ms"], 2.0, atol=1000 / fs + 1e-6)
    assert np.all(r["phi1"] > 0.99)
    # Phi(0) en dB re fondo de escala: sum(x^2) en 1 s = 0.3^2/2*fs
    assert np.allclose(r["phi0_db"], 10 * np.log10(0.3**2 / 2 * fs), atol=0.05)


def test_escala_sato(tmp_path):
    p = tmp_path / "t.wav"
    sf.write(p, _tono(44100), 44100, subtype="PCM_24")
    x0, fs, _ = load_audio(p)
    x1, _, _ = load_audio(p, sato_int16_scale=True)
    a = running_acf_parameters(x0, fs, tmax=0.1, step=0.5, a_weight=False)["phi0_db"]
    b = running_acf_parameters(x1, fs, tmax=0.1, step=0.5, a_weight=False)["phi0_db"]
    assert np.allclose(b - a, 20 * np.log10(32768))


def test_estereo_canal_y_mean(tmp_path):
    fs = 44100
    s = np.stack([_tono(fs, 500), _tono(fs, 1000)], axis=1)
    p = tmp_path / "e.wav"
    sf.write(p, s, fs)
    assert np.allclose(load_audio(p, channel=1)[0], s[:, 1], atol=1e-4)
    assert np.allclose(load_audio(p, channel="mean")[0], s.mean(axis=1), atol=1e-4)
