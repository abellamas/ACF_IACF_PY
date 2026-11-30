"""Pruebas de la aplicación sin pantalla: la ventana real, el análisis real por el worker y lo que muestran las tablas."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pandas as pd
import pytest
import soundfile as sf
from PyQt6.QtCore import QEventLoop, QSettings, QTimer
from PyQt6.QtWidgets import QApplication

from acfiacf.app.tables import SHOWN_STATS
from acfiacf.app import theme
from acfiacf.app.formatting import fmt_number, fmt_param, fmt_stat, parse_number
from acfiacf.app.main_window import MainWindow
from acfiacf.app.panels import STATE_CANCELLED, STATE_DONE, STATE_ERROR
from acfiacf.app.plots import setup_pyqtgraph

FS = 16000


@pytest.fixture(scope="session")
def app():
    application = QApplication.instance() or QApplication([])
    theme.apply(application)
    setup_pyqtgraph()
    return application


@pytest.fixture
def window(app, tmp_path):
    w = MainWindow(settings=QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat))
    w.show()
    yield w
    w.close()


def _wav(path, seconds=4.0, seed=1):
    g = np.random.default_rng(seed)
    n = int(seconds * FS)
    t = np.arange(n) / FS
    left = 0.2 * np.sin(2 * np.pi * 500 * t) + 0.03 * g.standard_normal(n)
    right = 0.1 * np.sin(2 * np.pi * 500 * t + 0.5) + 0.03 * g.standard_normal(n)
    sf.write(path, np.column_stack((left, right)), FS, subtype="PCM_16")
    return path


def _params(w, int_s="0,5", step="0,25"):
    w.parameters.int_s.setText(int_s)
    w.parameters.step_s.setText(step)


def _run(w, timeout=120000):
    loop = QEventLoop()
    done = []
    w.analysis_finished.connect(lambda c: (done.append(c), loop.quit()))
    QTimer.singleShot(timeout, loop.quit)
    assert w.start_analysis()
    loop.exec()
    assert done, "el análisis no terminó"
    return done[0]


def test_coma_decimal():
    assert parse_number("0,5") == 0.5 and parse_number("0.5") == 0.5 and parse_number(" −1,25 ") == -1.25
    for bad in ("", "abc", "1,2,3", "1.2,3", "nan", "inf", "1_000"):
        with pytest.raises(ValueError):
            parse_number(bad)
    assert fmt_number(-1.5, 2) == "−1,50" and fmt_number(float("nan")) == "—"


def test_campos_aceptan_coma_y_validan(window):
    _params(window, "1,5", "0.25")
    config, errors, _ = window.parameters.read_config()
    assert not errors and config.int_s == 1.5 and config.step_s == 0.25
    window.parameters.int_s.setText("0")
    window.parameters.r_min.setText("dos")
    config, errors, _ = window.parameters.read_config()
    assert config is None and any("2T de ACF" in e for e in errors) and any("Rmín" in e for e in errors)


def test_analisis_tablas_y_exportacion(window, tmp_path):
    path = _wav(tmp_path / "prueba.wav")
    window.add_files([str(path)])
    _params(window)
    window.parameters.weight_z.setChecked(True)
    assert _run(window) is False
    rec = window.recordings.recordings[0]
    assert rec.state == STATE_DONE
    result = window.results[rec.id]
    wr = result.by_weighting["A"]

    # Resumen: cada celda muestra el valor de Result, con el mismo número guardado en la celda
    table = window.summary_tab.table
    for (group, key), row in table.row_of.items():
        if group == "M":
            assert table.isRowHidden(row)  # el grupo mono no aparece en una medición estéreo
            continue
        for col, stat in enumerate(SHOWN_STATS, start=2):
            item = table.item(row, col)
            value = wr.summary[group][key][stat]
            assert item.text() == fmt_stat(key, stat, value)
            raw = item.data(256)
            assert raw == value or (np.isnan(raw) and np.isnan(value))
    key_data = window.summary_tab.key_data.values
    assert key_data[("leq", "L", "")].text() == fmt_number(wr.leq_db["L"], 1)
    assert key_data[("counts", "R", "Directos")].text() == str(wr.counts["R"]["direct"])
    assert key_data[("taue_min", "Todos", "(τe)min [ms]")].text() == fmt_number(wr.taue_min["all_ms"], 2)

    # la serie y el histograma del parámetro elegido
    table.select("L", "phi1")
    x, y = window.summary_tab.series.curves[0].getOriginalDataset()
    assert np.array_equal(y, wr.acf["L"]["phi1"]) and np.array_equal(x, wr.acf["L"]["s_s"])
    assert window.summary_tab.series.lines["p90"][0].value() == wr.summary["L"]["phi1"]["p90"]

    # las otras pestañas
    window.tabs.setCurrentIndex(1)
    assert np.allclose(window.signal_tab.items["L"][1].getOriginalDataset()[1], result.envelope["L"][1])
    window.tabs.setCurrentIndex(2)
    acf = window.acf_tab
    acf.slider.setValue(1)
    frame = int(wr.nacf_frames[1])
    assert fmt_param("tau1_ms", wr.acf["L"]["tau1_ms"][frame]) in acf.values_label.text()
    acf.mode.set_value("db", emit=True)
    assert np.allclose(acf.detail_curve.getOriginalDataset()[1], 10 * np.log10(np.maximum(np.abs(wr.nacf["L"][1]), 1e-12)))
    window.ear.set_value("R", emit=True)
    assert fmt_param("tau1_ms", wr.acf["R"]["tau1_ms"][frame]) in acf.values_label.text()
    window.tabs.setCurrentIndex(3)
    iacf = window.iacf_tab
    iacf.slider.setValue(0)
    assert fmt_param("iacc", wr.iacf["iacc"][int(wr.iacf_frames[0])]) in iacf.values_label.text()
    window.tabs.setCurrentIndex(4)
    compare = window.compare_tab.table
    assert compare.item(0, 3).text() == fmt_stat("tau1_ms", "median", wr.summary["LR"]["tau1_ms"]["median"])
    assert window.compare_tab.table.isSortingEnabled()

    # exportar
    window.export_summary(tmp_path / "largo.csv")
    window.export_wide(tmp_path / "ancho.csv")
    series = window.export_series(tmp_path / "series")
    window.export_png(tmp_path / "grafico.png")
    largo = pd.read_csv(tmp_path / "largo.csv", encoding="utf-8-sig")
    fila = largo[(largo.ponderacion == "A") & (largo.canal == "IACF") & (largo.parametro == "iacc")].iloc[0]
    assert fila["median"] == pytest.approx(wr.summary["IACF"]["iacc"]["median"], rel=1e-4)
    assert len(pd.read_csv(tmp_path / "ancho.csv", encoding="utf-8-sig")) == 1
    assert len(series) == 1 and all(p.exists() for p in series)
    assert (tmp_path / "grafico.png").stat().st_size > 0
    assert "kHz" in window.status_info.text()


def test_grabacion_mono_sin_iacf_y_mezcla_con_estereo(window, tmp_path):
    mono = tmp_path / "mono.wav"
    t = np.arange(FS * 4) / FS
    sf.write(mono, 0.2 * np.sin(2 * np.pi * 500 * t), FS, subtype="PCM_16")
    stereo = _wav(tmp_path / "estereo.wav")
    window.add_files([str(mono), str(stereo)])
    _params(window)
    assert _run(window) is False
    assert [r.state for r in window.recordings.recordings] == [STATE_DONE, STATE_DONE]
    id_mono, id_stereo = (r.id for r in window.recordings.recordings)
    result = window.results[id_mono]
    wr = result.by_weighting["A"]
    assert result.mono and wr.iacf is None and "IACF" not in wr.summary

    window.measurement.setCurrentIndex(window.measurement.findData(id_mono))
    table = window.summary_tab.table
    assert not window.tabs.isTabEnabled(3) and not window.ear.isEnabled()
    for (group, key), row in table.row_of.items():
        assert table.isRowHidden(row) == (group != "M")
        if group == "M":
            assert table.item(row, 3).text() == fmt_stat(key, "median", wr.summary["M"][key]["median"])
    key_data = window.summary_tab.key_data
    assert key_data.values[("leq", "L", "")].text() == fmt_number(wr.leq_db["M"], 1)
    assert key_data.row_labels[("leq", "L")].text() == "Mono"
    assert key_data.row_labels[("leq", "R")].isHidden() and all(w.isHidden() for w in key_data.extras)
    assert window.summary_tab.current[0] == "M" and "Mono" in window.status_info.text()

    window.tabs.setCurrentIndex(1)
    assert not window.signal_tab.plots["R"].isVisible()
    assert np.allclose(window.signal_tab.items["L"][1].getOriginalDataset()[1], result.envelope["M"][1])
    window.tabs.setCurrentIndex(2)
    window.acf_tab.slider.setValue(0)
    assert fmt_param("tau1_ms", wr.acf["M"]["tau1_ms"][0]) in window.acf_tab.values_label.text()
    window._go_to_tab(3)
    assert window.tabs.currentIndex() == 2  # la pestaña IACF no se abre con una medición mono

    # Comparar: el canal mono en las columnas de ACF, raya en las de IACF
    window.tabs.setCurrentIndex(4)
    compare = window.compare_tab
    row = next(r for r in range(compare.table.rowCount()) if compare.table.item(r, 0).text() == "mono")
    assert compare.table.item(row, 3).text() == fmt_stat("tau1_ms", "median", wr.summary["M"]["tau1_ms"]["median"])
    assert compare.table.item(row, 8).text() == "—"

    # volver a la estéreo restablece todo
    window.tabs.setCurrentIndex(0)
    window.measurement.setCurrentIndex(window.measurement.findData(id_stereo))
    assert window.tabs.isTabEnabled(3) and window.summary_tab.current[0] == "L"
    assert not window.summary_tab.key_data.row_labels[("leq", "R")].isHidden()
    window.tabs.setCurrentIndex(3)
    assert window.iacf_tab.values_label.text()

    # exportar las dos juntas
    window.export_summary(tmp_path / "largo.csv")
    window.export_wide(tmp_path / "ancho.csv")
    window.export_excel(tmp_path / "todo.xlsx")
    assert len(window.export_series(tmp_path / "series")) == 2
    largo = pd.read_csv(tmp_path / "largo.csv", encoding="utf-8-sig")
    assert set(largo[largo.medicion == "mono"].canal) == {"M"}
    assert len(pd.read_csv(tmp_path / "ancho.csv", encoding="utf-8-sig")) == 2


def test_cancelar(window, tmp_path):
    path = _wav(tmp_path / "largo.wav", seconds=30.0)
    window.add_files([str(path)])
    _params(window, "0,5", "0,01")
    window.parameters.weight_z.setChecked(True)
    QTimer.singleShot(150, window.cancel_analysis)
    assert _run(window) is True
    assert window.recordings.recordings[0].state == STATE_CANCELLED
    assert not window.results
    assert window.worker is None and window.analyze_button.isEnabled()


def test_archivo_invalido_no_detiene_la_lista(window, tmp_path):
    bad = tmp_path / "malo.wav"
    bad.write_bytes(b"no es audio")
    good = _wav(tmp_path / "bueno.wav")
    window.add_files([str(bad), str(good)])
    _params(window)
    _run(window)
    states = [r.state for r in window.recordings.recordings]
    assert states == [STATE_ERROR, STATE_DONE]
    assert "malo" in window.message_label.text()


def test_importar_lista_avisa_lo_que_falta(window, tmp_path):
    _wav(tmp_path / "A.wav")
    lista = tmp_path / "lista.csv"
    lista.write_text("archivo,lugar,sonometro,inicio_s,duracion_s,nota\nA.wav,Mesitas,PS2,\"1,5\",60,x\nB.wav,Newbery,,0,60,\n", encoding="utf-8")
    added, _, missing, _ = window.import_list(lista, tmp_path)
    assert added == ["A.wav"] and missing == ["B.wav"]
    rec = window.recordings.recordings[0]
    assert rec.place == "Mesitas" and rec.start_s == 1.5 and rec.duration_s == 60
    assert "B.wav" in window.message_label.text()


def test_calibracion(window, tmp_path):
    t = np.arange(FS * 2) / FS
    tone = np.column_stack((0.1 * np.sin(2 * np.pi * 1000 * t), 0.05 * np.sin(2 * np.pi * 1000 * t)))
    path = tmp_path / "tono.wav"
    sf.write(path, tone, FS, subtype="PCM_24")
    assert "Sin calibrar" in window.calibration.state_label.text()
    loop = QEventLoop()
    window.calibration.calibration_changed.connect(lambda _: loop.quit())
    QTimer.singleShot(30000, loop.quit)
    window.calibration.set_file("L", path)
    loop.exec()
    assert window.calibration.calibration is not None
    assert fmt_number(20 * np.log10(0.1 / np.sqrt(2)), 2) in window.calibration.state_label.text()
    window.calibration.wait()


def test_duplicar_con_otro_2T(window, tmp_path):
    """La copia usa su propio 2T y el resultado lleva ese 2T en el nombre."""
    window.add_files([str(_wav(tmp_path / "a.wav"))])
    _params(window)
    panel = window.recordings
    panel.table.selectRow(0)
    panel.duplicate_selected()
    assert len(panel.recordings) == 2 and panel.recordings[0].path == panel.recordings[1].path
    panel.table.item(1, 4).setText("1")
    assert panel.recordings[1].int_s == 1.0 and panel.recordings[1].name.endswith("(2T 1 s)")
    panel.table.clearSelection()
    assert _run(window) is False
    ints = [window.results[r.id].config.int_s for r in panel.recordings]
    assert ints[1] == 1.0 and ints[0] != 1.0  # el original sigue con el 2T de los parámetros


def test_buscar_2T_muestra_el_resultado(window, tmp_path, monkeypatch):
    """Al terminar la búsqueda tiene que abrirse el diálogo (cerrar la barra de progreso no cuenta como cancelar)."""
    import acfiacf.analysis as an
    window.add_files([str(_wav(tmp_path / "a.wav"))])
    monkeypatch.setattr(an, "search_window", lambda *a, **k: ([], None))
    shown = []
    monkeypatch.setattr(window, "_show_window_choice", lambda *a: shown.append(a))
    window.search_window()
    assert len(shown) == 1


def test_sesion_ando_guarda_y_abre_sin_recalcular(window, app, tmp_path):
    """Guardar y abrir una sesión devuelve las grabaciones, los parámetros y los mismos resultados, sin analizar de nuevo."""
    from acfiacf import session
    path = _wav(tmp_path / "prueba.wav")
    window.add_files([str(path)])
    _params(window)
    window.recordings.table.item(0, 1).setText("Mesitas")
    assert _run(window) is False
    rec = window.recordings.recordings[0]
    original = window.results[rec.id]
    int_s = window.parameters.int_s.text()

    ando = tmp_path / "sesion.ando"
    session.guardar(ando, window.session_state())

    otra = MainWindow(settings=QSettings(str(tmp_path / "otra.ini"), QSettings.Format.IniFormat))
    try:
        otra.apply_session(session.abrir(ando))
        assert otra.worker is None
        assert [r.path for r in otra.recordings.recordings] == [str(path)]
        assert otra.recordings.recordings[0].place == "Mesitas" and otra.recordings.recordings[0].state == STATE_DONE
        assert otra.parameters.int_s.text() == int_s
        copia = otra.results[rec.id]
        assert copia.config == original.config and copia.place == "Mesitas"
        wr, wc = original.by_weighting["A"], copia.by_weighting["A"]
        assert np.array_equal(wr.acf["L"]["taue_ms"], wc.acf["L"]["taue_ms"], equal_nan=True)
        assert np.array_equal(wr.nacf["L"], wc.nacf["L"], equal_nan=True)
        assert otra.measurement.count() == 1
        assert otra.summary_tab.table.rowCount() > 0
    finally:
        otra.close()


def test_sesion_ando_rechaza_archivos_ajenos(tmp_path):
    import pickle
    from acfiacf import session
    mal = tmp_path / "mal.ando"
    mal.write_bytes(b"cualquier cosa")
    with pytest.raises(session.SesionInvalida):
        session.abrir(mal)
    peligroso = tmp_path / "peligroso.ando"  # un pickle que intenta llamar a os.system
    import gzip

    class Malo:
        def __reduce__(self):
            return (os.system, ("echo hola",))
    with open(peligroso, "wb") as f:
        f.write(session.MAGIC)
        with gzip.GzipFile(fileobj=f, mode="wb") as z:
            pickle.dump(Malo(), z)
    with pytest.raises(session.SesionInvalida):
        session.abrir(peligroso)


@pytest.mark.parametrize("letra", ["A", "C", "Z"])
def test_el_desplegable_de_ponderacion_analiza_con_la_elegida(window, tmp_path, letra):
    """Elegir A, C o Z en el desplegable cambia la ponderación del análisis y el nombre del nivel (LAeq, LCeq, LZeq)."""
    window.add_files([str(_wav(tmp_path / "prueba.wav"))])
    _params(window)
    window.weight_combo.setCurrentIndex(window.weight_combo.findData(letra))
    assert window.weight_combo.currentData() == letra
    assert window.parameters.read_config()[0].weightings == (letra,)
    assert _run(window) is False
    assert list(window.results[window.recordings.recordings[0].id].by_weighting) == [letra]
    assert window.summary_tab.key_data.level_title.text().startswith(f"L{letra}eq")
