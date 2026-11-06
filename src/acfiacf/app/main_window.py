"""Ventana principal: une el panel de entrada con las pestañas de resultados."""
import json
import time
from dataclasses import replace
from pathlib import Path

from PyQt6.QtCore import QSettings, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton, QScrollArea,
                             QSplitter, QStackedWidget, QTabWidget, QVBoxLayout, QWidget)

from acfiacf.analysis import write_excel, write_series_csv, write_summary_csv, write_wide_csv

from .formatting import fmt_compact, fmt_number, format_subtype, format_time
from .help_dialog import DefinitionsDialog
from .panels import (STATE_CANCELLED, STATE_DONE, STATE_ERROR, STATE_PENDING, STATE_QUEUED, STATE_RUNNING, CalibrationPanel, ParametersPanel,
                     RecordingsPanel)
from .plots import AcfView, IacfView, SignalView
from .tables import CompareTab, SummaryTab
from .widgets import Segmented, label
from .worker import AnalysisWorker, Job

WAV_FILTER = "Audio WAV (*.wav *.WAV);;Todos los archivos (*)"
TAB_SUMMARY, TAB_SIGNAL, TAB_ACF, TAB_IACF, TAB_COMPARE = range(5)


class MainWindow(QMainWindow):
    analysis_finished = pyqtSignal(bool)  # True si se canceló

    def __init__(self, settings=None, parent=None):
        super().__init__(parent)
        self.settings = settings if settings is not None else QSettings("UNTREF", "ACF_IACF")
        self.results = {}  # id de la grabación -> Result
        self.worker = None
        self._started_at = 0.0
        self._last_errors = []
        self._cancelling = False
        self._definitions = None
        self._dirty = set()

        self.setWindowTitle("ACF / IACF")
        self.resize(1360, 860)
        self.setMinimumSize(1100, 700)
        self.setAcceptDrops(True)

        self._build_left()
        self._build_right()
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.left)
        self.splitter.addWidget(self.right)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setSizes([348, 1012])
        self.setCentralWidget(self.splitter)
        self._build_menu()
        self._build_status()
        self._load_settings()
        self._update_actions()
        self._show_results_page()

    # --- construcción --------------------------------------------------------------------------

    def _build_left(self):
        self.recordings = RecordingsPanel()
        self.calibration = CalibrationPanel()
        self.parameters = ParametersPanel()

        content = QWidget()
        content.setObjectName("leftContent")
        v = QVBoxLayout(content)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(14)
        v.addWidget(self.recordings)
        v.addWidget(self.calibration)
        v.addWidget(self.parameters)
        v.addStretch(1)
        self.left_content = content

        scroll = QScrollArea()
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        self.analyze_button = QPushButton("Analizar")
        self.analyze_button.setObjectName("primary")
        self.analyze_button.setToolTip("Analizar las grabaciones seleccionadas o, si no hay selección, todas (F5)")
        self.analyze_button.clicked.connect(self.start_analysis)
        self.cancel_button = QPushButton("Cancelar")
        self.cancel_button.setToolTip("Interrumpir el análisis (Esc)")
        self.cancel_button.clicked.connect(self.cancel_analysis)
        self.cancel_button.setEnabled(False)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.stage_label = label("", "secondary")
        self.stage_label.setWordWrap(True)
        self.message_label = label("", "errorText")
        self.message_label.setWordWrap(True)
        self.message_label.setVisible(False)

        action = QWidget()
        action.setObjectName("actionBar")
        a = QVBoxLayout(action)
        a.setContentsMargins(8, 8, 8, 8)
        a.setSpacing(4)
        a.addWidget(self.message_label)
        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        buttons.addWidget(self.analyze_button, 1)
        buttons.addWidget(self.cancel_button)
        a.addLayout(buttons)
        a.addWidget(self.progress)
        a.addWidget(self.stage_label)
        self.progress.setVisible(False)
        self.stage_label.setVisible(False)
        action.setStyleSheet("QWidget#actionBar { border-top: 1px solid #D5D5D2; }")

        self.left = QWidget()
        self.left.setMinimumWidth(342)
        self.left.setMaximumWidth(620)
        left = QVBoxLayout(self.left)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(0)
        left.addWidget(scroll, 1)
        left.addWidget(action)

        self.recordings.message.connect(self._show_message)
        self.recordings.changed.connect(self._update_actions)
        self.recordings.selection_changed.connect(self._update_actions)
        self.recordings.removed.connect(self._recordings_removed)
        self.recordings.place_edited.connect(self._place_edited)
        self.recordings.add_requested.connect(self.ask_add_files)
        self.recordings.import_requested.connect(self.ask_import_list)
        self.calibration.file_requested.connect(self.ask_calibration_file)

    def _build_right(self):
        self.measurement = QComboBox()
        self.measurement.setMinimumWidth(150)
        self.measurement.setMaximumWidth(260)
        self.measurement.currentIndexChanged.connect(self._selection_changed)
        self.weighting = Segmented((("A", "A"), ("Z", "Z")))
        self.weighting.changed.connect(lambda _: self._selection_changed())
        self.ear = Segmented((("L", "L"), ("R", "R")))
        self.ear.setToolTip("Oído de la pestaña ACF")
        self.ear.changed.connect(lambda _: self._selection_changed())
        self.reset_view_button = QPushButton("Restablecer vista")
        self.reset_view_button.setToolTip("Volver a mostrar todos los datos en los gráficos (Ctrl+0). "
                                          "Rueda del mouse: zoom. Arrastre: desplazar.")
        self.reset_view_button.clicked.connect(self.reset_view)
        self.export_button = QPushButton("Exportar")
        self.export_button.setObjectName("menuButton")

        bar = QWidget()
        bar.setObjectName("selectorBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 8, 8, 8)
        row.setSpacing(6)
        self.measurement_label = label("Medición")
        row.addWidget(self.measurement_label)
        row.addWidget(self.measurement)
        row.addSpacing(10)
        row.addWidget(label("Ponderación"))
        row.addWidget(self.weighting)
        row.addSpacing(10)
        self.ear_label = label("Oído")
        row.addWidget(self.ear_label)
        row.addWidget(self.ear)
        row.addStretch(1)
        row.addWidget(self.reset_view_button)
        row.addWidget(self.export_button)

        self.warning_strip = label("", "warningStrip")
        self.warning_strip.setVisible(False)
        self.warning_strip.setWordWrap(True)

        self.summary_tab = SummaryTab()
        self.signal_tab = SignalView()
        self.signal_tab.setObjectName("tabPage")
        self.acf_tab = AcfView()
        self.acf_tab.setObjectName("tabPage")
        self.iacf_tab = IacfView()
        self.iacf_tab.setObjectName("tabPage")
        self.compare_tab = CompareTab()
        self.compare_tab.open_measurement.connect(self._open_measurement)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        self.tabs.addTab(self.summary_tab, "Resumen")
        self.tabs.addTab(self.signal_tab, "Señal")
        self.tabs.addTab(self.acf_tab, "ACF")
        self.tabs.addTab(self.iacf_tab, "IACF")
        self.tabs.addTab(self.compare_tab, "Comparar")
        self.tabs.currentChanged.connect(self._tab_changed)

        self.empty_text = label("Agregá grabaciones a la lista y presioná Analizar.", "emptyText")
        empty = QWidget()
        empty.setObjectName("emptyPage")
        e = QVBoxLayout(empty)
        e.setContentsMargins(16, 16, 16, 16)
        e.addWidget(self.empty_text)
        e.addStretch(1)

        results = QWidget()
        r = QVBoxLayout(results)
        r.setContentsMargins(0, 0, 0, 0)
        r.setSpacing(0)
        r.addWidget(bar)
        r.addWidget(self.warning_strip)
        tab_box = QWidget()
        tab_layout = QVBoxLayout(tab_box)
        tab_layout.setContentsMargins(8, 0, 8, 8)
        tab_layout.addWidget(self.tabs)
        r.addWidget(tab_box, 1)

        self.pages = QStackedWidget()
        self.pages.addWidget(empty)
        self.pages.addWidget(results)
        self.right = self.pages

    def _build_menu(self):
        bar = self.menuBar()

        def act(text, slot, shortcut=None, tip=None):
            action = QAction(text, self)
            action.triggered.connect(lambda _=False: slot())
            if shortcut is not None:
                action.setShortcut(shortcut)
            if tip:
                action.setToolTip(tip)
            return action

        file_menu = bar.addMenu("&Archivo")
        file_menu.addAction(act("&Agregar grabaciones…", self.ask_add_files, QKeySequence("Ctrl+O")))
        file_menu.addAction(act("&Importar lista…", self.ask_import_list, QKeySequence("Ctrl+I")))
        file_menu.addSeparator()

        self.export_actions = [
            act("Libro de E&xcel…", self.ask_export_excel, QKeySequence("Ctrl+Shift+X")),
            act("&Resumen largo…", self.ask_export_summary, QKeySequence("Ctrl+E")),
            act("Resumen &ancho para JASP…", self.ask_export_wide, QKeySequence("Ctrl+Shift+E")),
            act("&Series cuadro a cuadro…", self.ask_export_series),
            act("&Gráfico visible (PNG)…", self.ask_export_png, QKeySequence("Ctrl+Shift+S")),
        ]
        export_menu = QMenu("&Exportar", self)
        for action in self.export_actions:
            export_menu.addAction(action)
        file_menu.addMenu(export_menu)
        file_menu.addSeparator()
        file_menu.addAction(act("&Salir", self.close, QKeySequence("Ctrl+Q")))

        button_menu = QMenu(self)
        for action in self.export_actions:
            button_menu.addAction(action)
        self.export_button.setMenu(button_menu)

        analysis_menu = bar.addMenu("A&nálisis")
        self.analyze_action = act("&Analizar", self.start_analysis, QKeySequence("F5"))
        self.cancel_action = act("&Cancelar", self.cancel_analysis, QKeySequence("Esc"))
        analysis_menu.addAction(self.analyze_action)
        analysis_menu.addAction(self.cancel_action)

        view_menu = bar.addMenu("&Ver")
        view_menu.addAction(act("&Restablecer vista", self.reset_view, QKeySequence("Ctrl+0")))
        view_menu.addSeparator()
        for i, name in enumerate(("Resumen", "Señal", "ACF", "IACF", "Comparar")):
            view_menu.addAction(act(name, lambda i=i: self._go_to_tab(i), QKeySequence(f"Ctrl+{i + 1}")))

        help_menu = bar.addMenu("A&yuda")
        help_menu.addAction(act("&Definiciones", self.show_definitions, QKeySequence("F1")))
        help_menu.addAction(act("&Acerca de", self.show_about))

        delete = QShortcut(QKeySequence(QKeySequence.StandardKey.Delete), self.recordings.table)
        delete.setContext(Qt.ShortcutContext.WidgetShortcut)
        delete.activated.connect(self.recordings.remove_selected)

    def _build_status(self):
        self.status_info = label("")
        self.statusBar().addPermanentWidget(self.status_info)
        self.statusBar().setSizeGripEnabled(True)

    # --- memoria entre sesiones ----------------------------------------------------------------

    def _load_settings(self):
        s = self.settings
        for key, widget in (("parameters", self.parameters), ("calibration", self.calibration)):
            text = s.value(key)
            if text:
                try:
                    widget.restore(json.loads(text))
                except (TypeError, ValueError):
                    pass
        columns = s.value("compare_columns")
        if columns:
            self.compare_tab.restore(columns)
        geometry = s.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        left_width = s.value("left_width")
        if left_width:
            try:
                total = sum(self.splitter.sizes())
                self.splitter.setSizes([int(left_width), total - int(left_width)])
            except (TypeError, ValueError):
                pass

    def save_settings(self):
        s = self.settings
        s.setValue("parameters", json.dumps(self.parameters.state()))
        s.setValue("calibration", json.dumps(self.calibration.state()))
        s.setValue("compare_columns", self.compare_tab.state())
        s.setValue("geometry", self.saveGeometry())
        s.setValue("left_width", self.splitter.sizes()[0])
        s.sync()

    def _folder(self, key):
        return str(self.settings.value(f"dirs/{key}", "") or "")

    def _remember_folder(self, key, path):
        p = Path(path)
        self.settings.setValue(f"dirs/{key}", str(p if p.is_dir() else p.parent))

    def closeEvent(self, event):
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait(60000)
        self.calibration.wait()
        self.save_settings()
        if self._definitions is not None:
            self._definitions.close()
        super().closeEvent(event)

    # --- agregar grabaciones -------------------------------------------------------------------

    def ask_add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Agregar grabaciones", self._folder("audio"), WAV_FILTER)
        if paths:
            self._remember_folder("audio", paths[0])
            self.add_files(paths)

    def add_files(self, paths):
        added = [p for p in paths if self.recordings.add(p)]
        repeated = len(paths) - len(added)
        if repeated:
            self._note(f"{repeated} ya estaba en la lista." if repeated == 1 else f"{repeated} ya estaban en la lista.")
        return added

    def ask_import_list(self):
        csv_path, _ = QFileDialog.getOpenFileName(self, "Importar lista", self._folder("list"), "Lista CSV (*.csv);;Todos los archivos (*)")
        if not csv_path:
            return
        self._remember_folder("list", csv_path)
        folder = QFileDialog.getExistingDirectory(self, "Carpeta con las grabaciones de la lista", self._folder("audio"))
        if not folder:
            return
        self._remember_folder("audio", folder + "/")
        try:
            added, repeated, missing, bad = self.import_list(csv_path, folder)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Importar lista", f"No se pudo leer la lista: {exc}.")
            return
        if missing or bad:
            lines = [f"Se agregaron {len(added)} grabaciones."]
            if missing:
                lines.append(f"No están en la carpeta ({len(missing)}): " + ", ".join(missing) + ".")
            if bad:
                lines.append(f"Con inicio o duración que no son números ({len(bad)}): " + ", ".join(bad) + ".")
            QMessageBox.warning(self, "Importar lista", "\n\n".join(lines))

    def import_list(self, csv_path, folder):
        """Importa la lista. Devuelve (agregadas, repetidas, faltantes, con errores) y deja un aviso en la barra de estado."""
        added, repeated, missing, bad = self.recordings.import_csv(csv_path, folder)
        text = f"Lista importada: {len(added)} agregadas"
        if repeated:
            text += f", {len(repeated)} ya estaban"
        if missing:
            text += f", {len(missing)} no encontradas"
        if bad:
            text += f", {len(bad)} con errores"
        self._note(text + ".")
        if missing:
            self._show_message(f"No están en la carpeta: {', '.join(missing)}.")
        return added, repeated, missing, bad

    def ask_calibration_file(self, which):
        title = "Archivo con el tono" if self.calibration.mode.value() == "one" else f"Archivo con el tono del oído {which}"
        path, _ = QFileDialog.getOpenFileName(self, title, self._folder("calibration") or self._folder("audio"), WAV_FILTER)
        if path:
            self._remember_folder("calibration", path)
            self.calibration.set_file(which, path)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and any(self._is_wav(u) for u in event.mimeData().urls()):
            event.acceptProposedAction()
            self._note("Soltá los archivos para agregarlos a la lista.")

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if self._is_wav(u)]
        ignored = len(event.mimeData().urls()) - len(paths)
        self.add_files(paths)
        if ignored:
            self._note(f"Se ignoraron {ignored} archivos que no son WAV.")
        event.acceptProposedAction()

    @staticmethod
    def _is_wav(url):
        return url.isLocalFile() and url.toLocalFile().lower().endswith(".wav")

    def _recordings_removed(self, ids):
        for rec_id in ids:
            self.results.pop(rec_id, None)
        self._refresh_measurements()
        self._show_results_page()

    def _place_edited(self, rec_id, place):
        result = self.results.get(rec_id)
        if result is not None:
            result.place = place
            self._refresh_measurements()

    # --- análisis ------------------------------------------------------------------------------

    def start_analysis(self):
        if self.worker is not None:
            return False
        self._show_message("")
        config, errors, hints = self.parameters.read_config()
        if errors:
            self._show_message(" ".join(errors))
            return False
        ids = self.recordings.selected_ids() or [r.id for r in self.recordings.recordings]
        if not ids:
            self._show_message("No hay grabaciones en la lista: agregá al menos una.")
            return False
        jobs = []
        for rec_id in ids:
            rec = self.recordings.by_id(rec_id)
            jobs.append(Job(rec.id, rec.name, rec.path, rec.place, replace(config, start_s=rec.start_s, duration_s=rec.duration_s)))
            self.recordings.set_state(rec.id, STATE_QUEUED)
        self._last_errors = []
        self._cancelling = False
        self._started_at = time.monotonic()
        self.worker = AnalysisWorker(jobs, self.calibration.calibration, self)
        self.worker.job_started.connect(self._job_started)
        self.worker.job_done.connect(self._job_done)
        self.worker.job_failed.connect(self._job_failed)
        self.worker.job_cancelled.connect(self._job_cancelled)
        self.worker.progress_changed.connect(self._progress_changed)
        self.worker.all_done.connect(self._all_done)
        self.worker.finished.connect(self._worker_finished)
        self._job_count = len(jobs)
        self._set_running(True)
        self._stage(0.0, "Comenzando…")
        if hints:
            self._note(" ".join(hints))
        self.worker.start()
        return True

    def cancel_analysis(self):
        if self.worker is None or self._cancelling:
            return
        self._cancelling = True
        self.worker.cancel()
        self.cancel_button.setEnabled(False)
        self.stage_label.setText("Cancelando… termina el paso en curso")

    def _set_running(self, running):
        self.left_content.setEnabled(not running)
        self.progress.setVisible(running)
        self.stage_label.setVisible(running)
        self.cancel_button.setEnabled(running)
        if running:
            self.progress.setValue(0)
        self._update_actions()
        if not self.results:
            self._show_results_page()

    def _stage(self, fraction, text):
        self.progress.setValue(int(fraction * 1000))
        if not self._cancelling:
            self.stage_label.setText(text)

    def _progress_changed(self, fraction, text):
        self._stage(fraction, text)
        if not self.results and self.worker is not None:
            self.empty_text.setText(f"Analizando: {text}")

    def _job_started(self, rec_id):
        self.recordings.set_state(rec_id, STATE_RUNNING)

    def _job_done(self, rec_id, result):
        rec = self.recordings.by_id(rec_id)
        if rec is None:
            return
        self.recordings.set_state(rec_id, STATE_DONE)
        result.place = rec.place
        self.results[rec_id] = result
        self._refresh_measurements(select=rec_id if self.measurement.count() == 0 else None)
        self._show_results_page()

    def _job_failed(self, rec_id, message):
        self.recordings.set_state(rec_id, STATE_ERROR, message)
        rec = self.recordings.by_id(rec_id)
        name = rec.name if rec else str(rec_id)
        self._last_errors.append(f"{name}: {message}")
        if rec_id in self.results:  # el resultado anterior ya no corresponde a lo pedido
            self.results.pop(rec_id)
            self._refresh_measurements()

    def _job_cancelled(self, rec_id):
        self.recordings.set_state(rec_id, STATE_CANCELLED)

    def _all_done(self, cancelled):
        for rec in self.recordings.recordings:
            if rec.state == STATE_QUEUED:
                self.recordings.set_state(rec.id, STATE_PENDING)
        self._finish_message = (cancelled, time.monotonic() - self._started_at)

    def _worker_finished(self):
        cancelled, elapsed = getattr(self, "_finish_message", (False, 0.0))
        self.worker.deleteLater()
        self.worker = None
        self._cancelling = False
        self._set_running(False)
        if self._last_errors:
            count = len(self._last_errors)
            head = "1 grabación con error" if count == 1 else f"{count} grabaciones con error"
            self._show_message(f"{head}. " + " ".join(self._last_errors))
        if cancelled:
            self._note("Análisis cancelado.")
        else:
            self._note(f"Análisis terminado en {fmt_number(elapsed, 1)} s.")
        if not self.results:
            if self._last_errors:
                self.empty_text.setObjectName("emptyError")
                self.empty_text.setText("No se pudo analizar. " + " ".join(self._last_errors))
            else:
                self.empty_text.setObjectName("emptyText")
                self.empty_text.setText("Análisis cancelado. Presioná Analizar para volver a empezar.")
            self.empty_text.setWordWrap(True)
            self.empty_text.style().unpolish(self.empty_text)
            self.empty_text.style().polish(self.empty_text)
        self._show_results_page()
        self.analysis_finished.emit(cancelled)

    # --- selectores y pestañas -----------------------------------------------------------------

    def _ordered_results(self):
        return [(r.id, self.results[r.id]) for r in self.recordings.recordings if r.id in self.results]

    def _refresh_measurements(self, select=None):
        current = self.measurement.currentData() if select is None else select
        self.measurement.blockSignals(True)
        self.measurement.clear()
        for rec_id, result in self._ordered_results():
            text = result.name if not result.place else f"{result.name} · {result.place}"
            self.measurement.addItem(text, rec_id)
        i = self.measurement.findData(current)
        self.measurement.setCurrentIndex(i if i >= 0 else 0)
        self.measurement.blockSignals(False)
        self.compare_tab.set_rows(self._ordered_results())
        self._selection_changed()
        self._update_actions()

    def _open_measurement(self, rec_id):
        i = self.measurement.findData(rec_id)
        if i >= 0:
            self.measurement.setCurrentIndex(i)
            self.tabs.setCurrentIndex(TAB_SUMMARY)

    def current_result(self):
        return self.results.get(self.measurement.currentData())

    def _current_weighted(self):
        result = self.current_result()
        if result is None:
            return None, None
        available = list(result.by_weighting)
        self.weighting.set_available(available)
        if self.weighting.value() not in available:
            self.weighting.set_value(available[0])
        return result, result.by_weighting[self.weighting.value()]

    def _go_to_tab(self, index):
        if self.tabs.isTabEnabled(index):  # la pestaña IACF queda deshabilitada con una medición mono
            self.tabs.setCurrentIndex(index)

    def _apply_channel_mode(self, result):
        """Una medición mono no tiene IACF ni selector de oído."""
        mono = result is not None and result.mono
        if mono and self.tabs.currentIndex() == TAB_IACF:
            self.tabs.setCurrentIndex(TAB_SUMMARY)
        self.tabs.setTabEnabled(TAB_IACF, not mono)
        self.tabs.setTabToolTip(TAB_IACF, "La IACF compara los dos oídos: esta medición es mono." if mono else "")
        self._update_ear_enabled()

    def _update_ear_enabled(self):
        result = self.current_result()
        enabled = self.tabs.currentIndex() == TAB_ACF and not (result is not None and result.mono)
        self.ear.setEnabled(enabled)
        self.ear_label.setEnabled(enabled)

    def _selection_changed(self):
        result, wr = self._current_weighted()
        self._apply_channel_mode(result)
        self._update_status(result)
        self._update_warnings(result)
        if result is None:
            return
        self._dirty = {TAB_SUMMARY, TAB_SIGNAL, TAB_ACF, TAB_IACF}
        self._refresh_tab()

    def _tab_changed(self, index):
        self._update_ear_enabled()
        compare = index == TAB_COMPARE
        self.measurement.setEnabled(not compare)
        self.measurement_label.setEnabled(not compare)
        self.weighting.setEnabled(not compare and index != TAB_SIGNAL)
        self.reset_view_button.setEnabled(not compare)
        self._refresh_tab()

    def _refresh_tab(self):
        """Dibuja sólo la pestaña visible; las demás se actualizan cuando se abren."""
        index = self.tabs.currentIndex()
        if index not in self._dirty:
            return
        result, wr = self._current_weighted()
        if result is None:
            return
        if index == TAB_SUMMARY:
            self.summary_tab.set_data(result, wr)
        elif index == TAB_SIGNAL:
            self.signal_tab.set_result(result)
        elif index == TAB_ACF:
            self.acf_tab.set_data(result, wr, result.ears[0] if result.mono else self.ear.value())
        elif index == TAB_IACF and wr.iacf is not None:
            self.iacf_tab.set_data(result, wr)
        self._dirty.discard(index)

    def reset_view(self):
        tab = self.tabs.currentWidget()
        if hasattr(tab, "reset_view"):
            tab.reset_view()

    def _show_results_page(self):
        has = bool(self.results)
        self.pages.setCurrentIndex(1 if has else 0)
        if not has and self.worker is None and not self._last_errors and not getattr(self, "_finish_message", None):
            self.empty_text.setText("Agregá grabaciones a la lista y presioná Analizar.")
        if not has and self.worker is not None:
            self.empty_text.setObjectName("emptyText")
            self.empty_text.style().unpolish(self.empty_text)
            self.empty_text.style().polish(self.empty_text)
            self.empty_text.setText("Analizando…")

    def _update_actions(self):
        running = self.worker is not None
        count = len(self.recordings.recordings)
        selected = len(self.recordings.selected_ids())
        self.analyze_button.setEnabled(not running and count > 0)
        self.analyze_action.setEnabled(not running and count > 0)
        self.cancel_action.setEnabled(running)
        if selected and selected < count:
            self.analyze_button.setText("Analizar la seleccionada" if selected == 1 else f"Analizar {selected} seleccionadas")
        else:
            self.analyze_button.setText("Analizar")
        has_results = bool(self.results)
        for action in self.export_actions:
            action.setEnabled(has_results)
        self.export_button.setEnabled(has_results)

    def _update_status(self, result):
        if result is None:
            self.status_info.setText("")
            return
        wr = next(iter(result.by_weighting.values()))
        c = result.config
        parts = [f"{fmt_compact(result.fs / 1000, 2)} kHz", format_subtype(result.subtype)]
        when = format_time(result.recorded_at)
        if when:
            parts.append(when)
        a, b = result.segment_s
        parts.append(f"Tramo {fmt_number(a, 1)} a {fmt_number(b, 1)} s")
        n_acf = wr.acf[result.ears[0]]["s_s"].size
        if result.mono:
            parts.append(f"{n_acf} cuadros · Mono, sólo ACF")
        else:
            n_iacf = wr.iacf["s_s"].size
            parts.append(f"{n_acf} cuadros" if n_acf == n_iacf else f"{n_acf} cuadros de ACF, {n_iacf} de IACF")
        parts.append(f"2T {fmt_compact(c.int_s)} s, paso {fmt_compact(c.step_s)} s")
        parts.append("Calibrada" if result.calibrated else "Sin calibrar")
        self.status_info.setText(" · ".join(parts))

    def _update_warnings(self, result):
        warnings = list(result.warnings) if result is not None else []
        self.warning_strip.setText("Aviso: " + " ".join(warnings) if warnings else "")
        self.warning_strip.setVisible(bool(warnings))

    def _note(self, text):
        self.statusBar().showMessage(text, 8000)

    def _show_message(self, text):
        self.message_label.setText(text)
        self.message_label.setToolTip(text)
        self.message_label.setVisible(bool(text))

    # --- exportar ------------------------------------------------------------------------------

    def _all_results(self):
        return [r for _, r in self._ordered_results()]

    def _save_name(self, key, title, name, file_filter):
        start = str(Path(self._folder(key) or self._folder("export")) / name)
        path, _ = QFileDialog.getSaveFileName(self, title, start, file_filter)
        if path:
            self._remember_folder(key, path)
        return path

    def _exporting(self, action, *args):
        try:
            out = action(*args)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Exportar", f"No se pudo escribir el archivo: {exc}")
            return None
        return out

    def ask_export_excel(self):
        path = self._save_name("export", "Exportar libro de Excel", "resultados_acf_iacf.xlsx", "Libro de Excel (*.xlsx)")
        if path and self._exporting(self.export_excel, path):
            self._note(f"Libro de Excel guardado en {path}.")

    def ask_export_summary(self):
        path = self._save_name("export", "Exportar resumen largo", "resumen_largo.csv", "CSV (*.csv)")
        if path and self._exporting(self.export_summary, path):
            self._note(f"Resumen largo guardado en {path}.")

    def ask_export_wide(self):
        path = self._save_name("export", "Exportar resumen ancho para JASP", "resumen_jasp.csv", "CSV (*.csv)")
        if path and self._exporting(self.export_wide, path):
            self._note(f"Resumen ancho guardado en {path}.")

    def ask_export_series(self):
        folder = QFileDialog.getExistingDirectory(self, "Carpeta para las series cuadro a cuadro", self._folder("export"))
        if not folder:
            return
        self._remember_folder("export", folder + "/")
        paths = self._exporting(self.export_series, folder)
        if paths:
            self._note(f"{len(paths)} archivos de series guardados en {folder}.")

    def ask_export_png(self):
        result = self.current_result()
        tab = self.tabs.tabText(self.tabs.currentIndex())
        name = f"{result.name if result else 'grafico'}_{tab}.png".replace("ñ", "n")
        path = self._save_name("png", "Exportar gráfico visible", name, "Imagen PNG (*.png)")
        if path and self._exporting(self.export_png, path):
            self._note(f"Gráfico guardado en {path}.")

    def export_excel(self, path):
        write_excel(self._all_results(), path)
        return path

    def export_summary(self, path):
        write_summary_csv(self._all_results(), path)
        return path

    def export_wide(self, path):
        write_wide_csv(self._all_results(), path)
        return path

    def export_series(self, folder):
        paths = []
        for result in self._all_results():
            paths.extend(write_series_csv(result, folder))
        return paths

    def visible_plot(self):
        """El gráfico que muestra la pestaña actual: en Resumen, la serie con su histograma."""
        tab = self.tabs.currentWidget()
        return tab.series if tab is self.summary_tab else tab

    def export_png(self, path):
        if not self.visible_plot().grab().save(str(path), "PNG"):
            raise OSError(f"no se pudo guardar {path}")
        return path

    # --- ayuda ---------------------------------------------------------------------------------

    def show_definitions(self):
        if self._definitions is None:
            self._definitions = DefinitionsDialog(self)
        self._definitions.show()
        self._definitions.raise_()
        self._definitions.activateWindow()

    def show_about(self):
        QMessageBox.about(self, "Acerca de ACF / IACF",
                          "Factores de la ACF y la IACF (modelo de Ando) de grabaciones binaurales, con su variabilidad temporal.\n\n"
                          "Cálculos validados contra el software de Sato: ver docs/validacion_MATLAB.md.")
