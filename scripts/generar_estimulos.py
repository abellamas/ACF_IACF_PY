"""Genera los WAV de prueba en data/estimulos/ (reproducibles: semillas fijas).

Uso:  python scripts/generar_estimulos.py
"""
from pathlib import Path

from acfiacf import stimuli as st

FS = 44100
DUR = 10.0
OUT = Path(__file__).resolve().parents[1] / "data" / "estimulos"

MONO = {
    "acf_seno_125Hz": lambda: st.sine(125, DUR, FS),
    "acf_seno_500Hz": lambda: st.sine(500, DUR, FS),
    "acf_seno_2000Hz": lambda: st.sine(2000, DUR, FS),
    "acf_tono_complejo_f0_200Hz_armonicos_3a8": lambda: st.complex_tone(200, range(3, 9), DUR, FS),
    "acf_ruido_blanco": lambda: st.white_noise(DUR, FS, seed=1),
    "acf_ruido_pasabajos_fc500Hz": lambda: st.lowpass_noise(500, DUR, FS, seed=2),
    "acf_ruido_pasabajos_fc1000Hz": lambda: st.lowpass_noise(1000, DUR, FS, seed=3),
    "acf_ruido_pasabajos_fc2000Hz": lambda: st.lowpass_noise(2000, DUR, FS, seed=4),
    "acf_ruido_pasabanda_f0_1000Hz_bw200Hz": lambda: st.bandpass_noise(1000, 200, DUR, FS, seed=5),
    "acf_ruido_rizado_retardo4ms_ganancia1": lambda: st.rippled_noise(0.004, 1.0, DUR, FS, seed=6),
    "acf_resonador_f0_500Hz_taue20ms": lambda: st.resonator_noise(500, 0.020, DUR, FS, seed=7),
    "acf_resonador_f0_500Hz_taue50ms": lambda: st.resonator_noise(500, 0.050, DUR, FS, seed=8),
    "acf_tren_pulsos_periodo5ms": lambda: st.pulse_train(0.005, DUR, FS),
}

STEREO = {
    "iacf_ruido_identico_L_igual_R": lambda: st.interaural_delay(st.white_noise(DUR, FS, seed=11), 0.0, FS),
    "iacf_ruido_retardo_R_0.5ms": lambda: st.interaural_delay(st.white_noise(DUR, FS, seed=12), 0.0005, FS),
    "iacf_ruido_retardo_L_0.5ms": lambda: st.interaural_delay(st.white_noise(DUR, FS, seed=13), -0.0005, FS),
    "iacf_ruido_independiente": lambda: st.binaural_independent_noise(DUR, FS, seed=14),
    "iacf_ruido_correlacion_rho0.5": lambda: st.binaural_partial_noise(0.5, DUR, FS, seed=15),
    "iacf_ruido_pasabajos_fc500Hz_L_igual_R": lambda: st.interaural_delay(st.lowpass_noise(500, DUR, FS, seed=16), 0.0, FS),
    "iacf_seno_500Hz_retardo_R_0.3ms": lambda: st.interaural_delay(st.sine(500, DUR, FS), 0.0003, FS),
}


def main():
    for name, build in {**MONO, **STEREO}.items():
        p = st.save_wav(OUT / f"{name}.wav", build(), FS)
        print("OK", p.name)


if __name__ == "__main__":
    main()
