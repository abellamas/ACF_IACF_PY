"""Ventana principal: une el panel de entrada con las pestañas de resultados."""
import json

import numpy as np
import pyqtgraph as pg
import time
from dataclasses import asdict, replace
from pathlib import Path

from PyQt6.QtCore import QSettings, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QDialogButtonBox, QHeaderView, QAbstractItemView, QTableWidgetItem, QTableWidget, QApplication, QProgressDialog, QToolButton, QToolBar, QCheckBox, QComboBox, QGridLayout, QDialog, QDockWidget, QFileDialog, QLabel, QSizePolicy, QHBoxLayout, QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton, QScrollArea,
                             QSplitter, QStackedWidget, QTabWidget, QVBoxLayout, QWidget)

from acfiacf import session
from acfiacf.analysis import METODOS_TAUE, TAUE_PREDETERMINADOS, resumen_filename, write_excel, write_resumen, write_series_csv, write_summary_csv, write_wide_csv

from . import theme
from .formatting import fmt_compact, fmt_number, format_subtype, format_time
from .help_dialog import DefinitionsDialog
from .panels import (STATE_CANCELLED, STATE_DONE, STATE_ERROR, STATE_PENDING, STATE_QUEUED, STATE_RUNNING, CalibrationPanel, ParametersPanel,
                     Recording, RecordingsPanel)
from .plots import AcfView, IacfView, SignalView
from .tables import CompareTab, SummaryTab
from .widgets import vline, Segmented, label
from .worker import AnalysisWorker, Job

WAV_FILTER = "Audio WAV (*.wav *.WAV);;Todos los archivos (*)"
TAB_SUMMARY, TAB_SIGNAL, TAB_ACF, TAB_IACF, TAB_COMPARE = range(5)


class ChannelDialog(QDialog):
    """Qué canales de la ACF van al resumen por medición. La IACF va siempre que la grabación sea estéreo."""

    def __init__(self, parent, selected, taue=TAUE_PREDETERMINADOS):
        super().__init__(parent)
        self.setWindowTitle("Exportar resumen por medición")
        v = QVBoxLayout(self)
        v.addWidget(QLabel("¿Qué canales de la ACF querés en el archivo? Con L y R tildados salen los dos oídos."))
        self.boxes = {}
        for key, text in (("L", "Oído izquierdo (L)"), ("R", "Oído derecho (R)"), ("LR", "Promedio de L y R"),
                          ("MAX", "Máximo entre L y R, en cada valor")):
            box = QCheckBox(text)
            box.setChecked(key in selected)
            box.stateChanged.connect(self._update_ok)
            self.boxes[key] = box
            v.addWidget(box)
        v.addWidget(QLabel("La IACF se incluye siempre en las grabaciones estéreo.\nCon más de un canal hay una fila por medición y por canal."))
        v.addWidget(QLabel("¿Qué métodos de τe querés? Cada uno agrega sus columnas."))
        self.taue_boxes = {}
        for key, (text, _) in METODOS_TAUE.items():
            box = QCheckBox(text)
            box.setChecked(key in taue)
            box.stateChanged.connect(self._update_ok)
            self.taue_boxes[key] = box
            v.addWidget(box)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        v.addWidget(self.buttons)
        self._update_ok()

    def _update_ok(self):
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(bool(self.channels()) and bool(self.taue()))

    def channels(self):
        return tuple(k for k, b in self.boxes.items() if b.isChecked())

    def taue(self):
        return tuple(k for k, b in self.taue_boxes.items() if b.isChecked())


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
        central = QWidget()
        c = QVBoxLayout(central)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(0)
        self._build_ribbon()
        self.ribbon = QToolBar("Cinta")  # como barra de herramientas ocupa todo el ancho, encima del panel de audios
        self.ribbon.setObjectName("ribbon")
        self.ribbon.setMovable(False)
        self.ribbon.setFloatable(False)
        self.ribbon.toggleViewAction().setEnabled(False)
        self.ribbon.addWidget(self.top_bar)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.ribbon)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self.show_dock_button)
        body.addWidget(self.right, 1)
        c.addLayout(body, 1)
        self.setCentralWidget(central)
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

        dock_content = QWidget()
        dv = QVBoxLayout(dock_content)
        dv.setContentsMargins(8, 8, 8, 8)
        dv.setSpacing(14)
        dv.addWidget(self.recordings)
        dv.addWidget(self.calibration)
        dv.addStretch(1)
        self.recordings_dock = QDockWidget("Carga de audios", self)
        self.recordings_dock.setObjectName("recordingsDock")
        self.recordings_dock.setWidget(dock_content)
        self.recordings_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea)
        self.recordings_dock.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        title = QWidget()  # título propio: «  para ocultar, en vez de la cruz
        th = QHBoxLayout(title)
        th.setContentsMargins(8, 4, 4, 4)
        th.addWidget(label("Carga de audios", "strong"))
        th.addStretch(1)
        hide = QToolButton()
        hide.setText("«")
        hide.setAutoRaise(True)
        hide.setToolTip("Ocultar el panel")
        hide.setStyleSheet("QToolButton { font-size: 18px; font-weight: bold; padding: 0 6px; }")
        hide.clicked.connect(lambda: self.recordings_dock.hide())
        th.addWidget(hide)
        self.recordings_dock.setTitleBarWidget(title)
        self.show_dock_button = QToolButton()  # pestañita » al costado para volver a mostrarlo
        self.show_dock_button.setText("»")
        self.show_dock_button.setAutoRaise(True)
        self.show_dock_button.setToolTip("Mostrar el panel Carga de audios")
        self.show_dock_button.setFixedWidth(22)
        self.show_dock_button.setStyleSheet("QToolButton { font-size: 18px; font-weight: bold; border-right: 1px solid #555; }")
        self.show_dock_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.show_dock_button.clicked.connect(lambda: self.recordings_dock.show())
        self.show_dock_button.hide()
        self.recordings_dock.visibilityChanged.connect(lambda v: self.show_dock_button.setVisible(not v and not self.isFullScreen()))
        self.recordings_dock.setMinimumWidth(380)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.recordings_dock)
        self.parameters_dialog = self._dialog("Parámetros avanzados", (self.parameters,), 420)
        self.recordings_button = QPushButton("Carga de audios…")
        self.recordings_button.setToolTip("Agregar, quitar y duplicar audios, fijar el tramo y la calibración (Ctrl+O agrega archivos)")
        self.recordings_button.setToolTip(self.recordings_button.toolTip() + ". El botón muestra u oculta el panel.")
        self.recordings_button.clicked.connect(lambda: self.recordings_dock.setVisible(not self.recordings_dock.isVisible()))
        self.parameters_button = QPushButton("Avanzado…")
        self.parameters_button.setToolTip("IACF con su propia ventana, FIR de los DPA, búsqueda de τ1, nivel de Wφ(0) y valores por defecto")
        self.parameters_button.clicked.connect(self.parameters_dialog.show)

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

        self.top_bar = QWidget()
        self.top_bar.setObjectName("topBar")
        t = QHBoxLayout(self.top_bar)
        t.setContentsMargins(8, 6, 8, 6)
        t.setSpacing(6)
        self.top_layout = t  # la cinta se completa en _build_ribbon, cuando ya existe el selector de medición
        t.addStretch(1)
        t.addWidget(self.message_label, 1)
        t.addWidget(self.analyze_button)
        self._analyze_index = t.count() - 1  # Buscar 2T se agrega al lado en _build_ribbon
        t.addWidget(self.cancel_button)
        self.progress.setVisible(False)
        self.progress.setMaximumWidth(160)
        self.stage_label.setVisible(False)
        self.stage_label.setWordWrap(False)
        self.top_bar.setStyleSheet("QWidget#topBar { border-bottom: 1px solid #D5D5D2; }")

        self.recordings.message.connect(self._show_message)
        self.recordings.changed.connect(self._update_actions)
        self.recordings.selection_changed.connect(self._update_actions)
        self.recordings.removed.connect(self._recordings_removed)
        self.recordings.place_edited.connect(self._place_edited)
        self.recordings.add_requested.connect(self.ask_add_files)
        self.recordings.import_requested.connect(self.ask_import_list)
        self.calibration.file_requested.connect(self.ask_calibration_file)

    def _dialog(self, title, widgets, width):
        """Ventana aparte, no modal: los paneles viven ahí y conservan su estado al cerrarla."""
        d = QDialog(self)
        d.setWindowTitle(title)
        d.setMinimumWidth(width)
        v = QVBoxLayout(d)
        v.setSpacing(14)
        for w in widgets:
            v.addWidget(w)
        v.addStretch(1)
        close = QPushButton("Cerrar")
        close.clicked.connect(d.close)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        v.addLayout(row)
        return d

    def _build_ribbon(self):
        """Cinta de arriba armada como grilla: fila 0 títulos de grupo, fila 1 rótulos de campo, fila 2 controles."""
        p = self.parameters
        for edit in (p.int_s, p.step_s, p.tmax_ms):
            edit.setFixedWidth(64)
        self.recordings_button.setMinimumHeight(28)
        self.parameters_button.setMinimumHeight(28)
        self.measurement.setMinimumWidth(260)
        self.view = Segmented((("L", "L"), ("R", "R"), ("LR", "L y R"), ("MAX", "Máx L y R"), ("IACF", "IACF"), ("LT", "Long Term")))
        self.view.setToolTip("Canal de las tablas del resumen y oído de la pestaña ACF. Long Term: un valor por canal sobre todo el tramo.")
        self.view.changed.connect(self._view_changed)
        self.view.setMinimumWidth(290)
        for b in self.view._buttons.values():
            b.setMinimumWidth(46)
        self.search_button = QPushButton("Buscar 2T…")
        self.search_button.setToolTip("Prueba 2T de 0,1 a 5 s en el audio seleccionado y propone el más chico con al menos 85 % de "
                                      "ventanas con R ≥ Rmín (criterio propio)")
        self.search_button.clicked.connect(self.search_window)
        self.search_button.setMinimumHeight(28)
        self.weight_combo = QComboBox()
        self.weight_combo.addItem("A", "A")
        self.weight_combo.addItem("C", "C")
        self.weight_combo.addItem("Z", "Z")
        self.weight_combo.setToolTip("Ponderación en frecuencia antes de calcular la ACF y la IACF")
        self.weight_combo.currentIndexChanged.connect(self._weight_chosen)
        for box in (p.weight_a, p.weight_c, p.weight_z):  # las casillas del panel quedan ocultas y siguen al desplegable
            box.hide()
            box.toggled.connect(self._sync_weight_combo)
        for lab in p.findChildren(QLabel):
            if lab.text() in ("ACF", "Ponderación"):
                lab.hide()

        grid_w = QWidget()
        g = QGridLayout(grid_w)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(2)
        top = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom
        # (título, [(rótulo, control), ...]); cada control ocupa una columna
        groups = [("Audios", [("Medición", self.measurement)]),  # el panel Carga de audios se muestra y oculta con las pestañas « y »
                  ("Ver", [("Canal", self.view)]),
                  ("ACF", [("2T [s]", p.int_s), ("Paso [s]", p.step_s), ("τmax [ms]", p.tmax_ms)]),
                  ("Ponderación", [("Filtro", self.weight_combo)]),
                  ("Opciones", [("Más parámetros", self.parameters_button)])]
        col = 0
        for i, (title, fields) in enumerate(groups):
            if i:
                g.addWidget(vline(), 0, col, 3, 1)
                g.setColumnMinimumWidth(col, 12)
                col += 1
            g.addWidget(label(title, "strong"), 0, col, 1, len(fields), top)
            for sub, widget in fields:
                if sub:
                    g.addWidget(label(sub, "secondary"), 1, col, top)
                g.addWidget(widget, 2, col, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                col += 1
        grid_w.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)  # que no se aprieten las columnas
        self.top_layout.insertWidget(self.top_layout.indexOf(self.analyze_button), self.search_button)  # al lado de Analizar
        self.top_layout.insertWidget(0, grid_w)
        self.top_layout.setAlignment(grid_w, Qt.AlignmentFlag.AlignVCenter)

    def search_window(self):
        """Busca el 2T en los audios seleccionados en Carga de audios (o en todos) y propone uno común."""
        from acfiacf.analysis import Cancelled, search_window
        config, errors, _ = self.parameters.read_config()
        ids = self.recordings.selected_ids() or [r.id for r in self.recordings.recordings]
        if errors or not ids:
            self._show_message(" ".join(errors) or "Agregá un audio en Carga de audios para buscar el 2T.")
            return
        recs = [self.recordings.by_id(i) for i in ids]
        dlg = QProgressDialog("Probando ventanas…", "Cancelar", 0, 1000, self)
        dlg.setWindowTitle("Buscar 2T")
        dlg.setMinimumDuration(0)
        dlg.setWindowModality(Qt.WindowModality.ApplicationModal)  # mientras busca sólo se puede cancelar
        dlg.setValue(0)
        dlg.show()  # que se vea enseguida: el primer 2T tarda varios segundos
        self.statusBar().showMessage(f"Buscando 2T en {len(recs)} audio(s)…")
        QApplication.processEvents()
        results, canceled = [], False
        try:
            for k, rec in enumerate(recs):
                cfg = replace(config, start_s=rec.start_s, duration_s=rec.duration_s)

                def progress(frac, text, k=k, rec=rec):
                    dlg.setValue(int((k + frac) / len(recs) * 1000))
                    dlg.setLabelText(f"Audio {k + 1} de {len(recs)}: {rec.name} · {text}")
                    QApplication.processEvents()

                rows, chosen = search_window(rec.path, cfg, progress=progress, cancel=dlg.wasCanceled)
                results.append((rec.name, rows, chosen))
                if dlg.wasCanceled():  # se lee antes de cerrar: cerrar un QProgressDialog lo marca como cancelado
                    canceled = True
                    break
        except Cancelled:
            canceled = True
        finally:
            dlg.reset()
            dlg.hide()
            self.statusBar().clearMessage()
        if canceled:
            return
        self._show_window_choice(results, config)

    @staticmethod
    def _common_window(results):
        """El 2T más chico que cumple todas las condiciones en todos los audios, o None."""
        grids = [{r["int_s"]: r for r in rows} for _, rows, _ in results]
        for w in sorted(set.intersection(*(set(g) for g in grids))):
            if all(g[w]["meets"] for g in grids):
                return w
        return None

    def _results_table(self, heads, rows_cells, bold_row=None):
        """Tabla de sólo lectura con encabezados que entran enteros (dos renglones) y desplazamiento horizontal."""
        table = QTableWidget(len(rows_cells), len(heads))
        table.setHorizontalHeaderLabels(heads)
        table.verticalHeader().setVisible(False)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setWordWrap(False)
        for i, cells in enumerate(rows_cells):
            for j, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if i == bold_row:
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                table.setItem(i, j, item)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)  # cada columna tan ancha como su título y sus valores
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        return table

    def _audio_panel(self, rows, chosen, cfg):
        """Gráficos y tabla de un audio. Devuelve (widget, tabla)."""
        from .plots import add_plot, new_layout
        w = QWidget()
        v = QVBoxLayout(w)
        if chosen is not None:
            v.addWidget(label(f"2T recomendado para este audio: {fmt_compact(chosen['int_s'], 1)} s  ·  {fmt_number(chosen['good_pct'], 1)} % "
                              f"de ventanas con R ≥ Rmín en {chosen['best']}  ·  τe mediana {fmt_number(chosen['med_good'], 2)} ms "
                              f"(IC 95 % {fmt_number(chosen['ci_low'], 2)} a {fmt_number(chosen['ci_high'], 2)} ms)", "strong"))
        else:
            v.addWidget(label("En este audio ningún 2T cumple todas las condiciones.", "errorText"))
        glw = new_layout()
        plot = add_plot(glw, 0, 0, x_label="2T [s]", y_label="τe mediana, R ≥ Rmín [ms]")
        ok = [r for r in rows if np.isfinite(r["med_good"])]
        xs = np.array([r["int_s"] for r in ok])
        ys = np.array([r["med_good"] for r in ok])
        lo = np.array([r["med_good"] - r["ci_low"] if np.isfinite(r["ci_low"]) else 0 for r in ok])
        hi = np.array([r["ci_high"] - r["med_good"] if np.isfinite(r["ci_high"]) else 0 for r in ok])
        plot.addItem(pg.ErrorBarItem(x=xs, y=ys, bottom=lo, top=hi, beam=0.04, pen=pg.mkPen(theme.TEXT_2, width=1)))
        plot.plot(xs, ys, pen=pg.mkPen(theme.CURVE, width=1), symbol="o", symbolSize=6, symbolBrush=theme.CURVE, symbolPen=None)
        box = add_plot(glw, 0, 1, x_label="2T [s]", y_label="τe por ventana, R ≥ Rmín [ms]")
        box.setXLink(plot)
        boxed = [r for r in ok if np.isfinite(r["p25"])]
        if boxed:
            bx = np.array([r["int_s"] for r in boxed])
            q1 = np.array([r["p25"] for r in boxed])
            q3 = np.array([r["p75"] for r in boxed])
            med = np.array([r["med_good"] for r in boxed])
            box.addItem(pg.ErrorBarItem(x=bx, y=med, bottom=med - np.array([r["whisk_low"] for r in boxed]),
                                        top=np.array([r["whisk_high"] for r in boxed]) - med, beam=0.03, pen=pg.mkPen(theme.TEXT_2)))
            fill = QColor(theme.CURVE)
            fill.setAlpha(70)  # caja translúcida, así se ve la mediana encima
            box.addItem(pg.BarGraphItem(x=bx, y0=q1, height=q3 - q1, width=0.07, brush=fill, pen=pg.mkPen(theme.CURVE, width=1.2)))
            box.addItem(pg.ErrorBarItem(x=bx, y=med, height=0, width=0.07, pen=pg.mkPen("#E69F00", width=3)))  # mediana
        if chosen is not None:
            for pl in (plot, box):
                pl.addItem(pg.InfiniteLine(chosen["int_s"], angle=90, pen=pg.mkPen(theme.ACCENT, width=1.5, style=Qt.PenStyle.DashLine)))
        glw.setMinimumHeight(260)
        v.addWidget(label("Izquierda: mediana con su intervalo de confianza del 95 % (precisión). Derecha: diagrama de caja de los τe de "
                          "las ventanas (caja de P25 a P75, línea naranja en la mediana, bigotes hasta 1,5 rangos intercuartiles).", "secondary"))
        v.addWidget(glw, 1)
        names = [n for n in ("L", "R", "M") if rows and f"good_{n}" in rows[0]]
        heads = ["2T\n[s]", "τmax\n[ms]", *(f"R ≥ Rmín\n{n} [%]" for n in names), "Canal", "Ventanas", "Ventanas\nR ≥ Rmín",
                 "Tramos sin\nsolapar ≈", "τe mediana\nR ≥ Rmín [ms]", "IC 95 %\n[ms]", "Mitad del\nIC [%]", "Sesgo\n[%]",
                 "Estable", "Cumple", "P25 a P75\n[ms]",
                 "τe media\nR ≥ Rmín [ms]", "τe mediana\ntodas [ms]", "τe media\ntodas [ms]", "Cambio de la\nmediana [%]"]
        cells = [(fmt_compact(r["int_s"], 1), fmt_number(r["tmax_ms"], 0), *(fmt_number(r[f"good_{n}"], 1) for n in names),
                  r["best"], str(r["n"]), str(r["n_good"]), fmt_number(r["n_blocks"], 0), fmt_number(r["med_good"], 2),
                  f"{fmt_number(r['ci_low'], 2)} a {fmt_number(r['ci_high'], 2)}", fmt_number(r["half_ci_pct"], 1),
                  fmt_number(r["bias_pct"], 1), "sí" if r["stable"] else "no", "sí" if r["meets"] else "no",
                  f"{fmt_number(r['p25'], 2)} a {fmt_number(r['p75'], 2)}", fmt_number(r["mean_good"], 2), fmt_number(r["med_all"], 2),
                  fmt_number(r["mean_all"], 2), fmt_number(r["change_pct"], 1)) for r in rows]
        table = self._results_table(heads, cells, rows.index(chosen) if chosen is not None else None)
        if chosen is not None:
            table.selectRow(rows.index(chosen))
        v.addWidget(table, 1)
        return w, table

    def _show_window_choice(self, results, cfg):
        from .plots import add_plot, new_layout
        d = QDialog(self)
        d.setWindowTitle("Buscar 2T" + (f" en {results[0][0]}" if len(results) == 1 else f" en {len(results)} audios"))
        v = QVBoxLayout(d)
        rule = label("Un 2T cumple si la mitad del IC 95 % de la mediana de τe (bootstrap de bloques) no pasa el 10 % de la mediana "
                     f"(precisión), si la mediana con R ≥ {fmt_number(cfg.r_min, 2)} no se aleja más del 10 % de la de todas las ventanas "
                     "(sin sesgo) y si su IC se solapa con los de los dos 2T siguientes (estable). El porcentaje de ventanas con R ≥ Rmín "
                     "se informa, pero no es condición. "
                     "Recomendado: el primero que cumple y cuyo siguiente también cumple, para no quedar en el borde. Con varios audios, "
                     "el común es el más chico que cumple en todos. Criterio propio. Ponderación "
                     f"{cfg.weightings[0]}, τmax = 2T/5 hasta 200 ms. Tramos sin solapar: cuántos 2T independientes hay entre las ventanas buenas.",
                     "secondary")
        rule.setWordWrap(True)
        v.addWidget(rule)
        tabs = QTabWidget()
        common = self._common_window(results)
        tables = {}
        if len(results) > 1:
            summary = QWidget()
            sv = QVBoxLayout(summary)
            if common is not None:
                sv.addWidget(label(f"2T común recomendado: {fmt_compact(common, 1)} s", "strong"))
            else:
                sv.addWidget(label("Ningún 2T cumple todas las condiciones en todos los audios: mirá cada audio y elegí.", "errorText"))
            glw = new_layout()
            plot = add_plot(glw, 0, 0, x_label="2T [s]", y_label="τe mediana, R ≥ Rmín [ms]")
            plot.addLegend(offset=(-10, 10))
            palette = ("#4C72B0", "#DD8452", "#55A868", "#C44E52", "#8172B3", "#937860", "#DA8BC3", "#8C8C8C", "#CCB974", "#64B5CD")
            for k, (name, rows, _) in enumerate(results):
                ok = [r for r in rows if np.isfinite(r["med_good"])]
                c = palette[k % len(palette)]
                plot.plot([r["int_s"] for r in ok], [r["med_good"] for r in ok], pen=pg.mkPen(c, width=1.2), symbol="o", symbolSize=5,
                          symbolBrush=c, symbolPen=None, name=name)
            if common is not None:
                plot.addItem(pg.InfiniteLine(common, angle=90, pen=pg.mkPen(theme.ACCENT, width=1.5, style=Qt.PenStyle.DashLine)))
            glw.setMinimumHeight(260)
            sv.addWidget(glw, 1)
            heads = ["Audio", "2T propio\n[s]", "R ≥ Rmín con\nel común [%]", "τe mediana con\nel común [ms]", "IC 95 % con\nel común [ms]", "Estable con\nel común"]
            cells = []
            for name, rows, chosen in results:
                r = next((x for x in rows if common is not None and x["int_s"] == common), None)
                cells.append((name, fmt_compact(chosen["int_s"], 1) if chosen else "—",
                              fmt_number(r["good_pct"], 1) if r else "—", fmt_number(r["med_good"], 2) if r else "—",
                              f"{fmt_number(r['ci_low'], 2)} a {fmt_number(r['ci_high'], 2)}" if r else "—",
                              ("sí" if r["stable"] else "no") if r else "—"))
            sv.addWidget(self._results_table(heads, cells), 1)
            tabs.addTab(summary, "Todos")
        for name, rows, chosen in results:
            panel, table = self._audio_panel(rows, chosen, cfg)
            tables[tabs.addTab(panel, name)] = (table, rows)
        v.addWidget(tabs, 1)
        use = QPushButton("Usar el 2T común" if len(results) > 1 else "Usar el 2T seleccionado")
        close = QPushButton("Cerrar")
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(use)
        row.addWidget(close)
        v.addLayout(row)

        def tab_changed(i):
            use.setText("Usar el 2T común" if i not in tables else "Usar el 2T seleccionado")

        def apply():
            i = tabs.currentIndex()
            if i in tables:
                table, rows = tables[i]
                sel = table.selectionModel().selectedRows()
                value = rows[sel[0].row()]["int_s"] if sel else None
            else:
                value = common
            if value is not None:
                self.parameters.int_s.setText(fmt_compact(value, 1))
                d.accept()

        tabs.currentChanged.connect(tab_changed)
        use.clicked.connect(apply)
        close.clicked.connect(d.reject)
        d.resize(1450, 900)
        d.exec()

    _weight_busy = False  # mientras el desplegable cambia las casillas, ellas no lo vuelven a cambiar a él

    def _weight_chosen(self, _=None):
        if self._weight_busy:
            return
        self._weight_busy = True
        try:
            w = self.weight_combo.currentData()
            self.parameters.weight_a.setChecked(w == "A")
            self.parameters.weight_c.setChecked(w == "C")
            self.parameters.weight_z.setChecked(w == "Z")
        finally:
            self._weight_busy = False

    def _sync_weight_combo(self, _=None):
        """Si las casillas cambian (valores por defecto o sesión guardada), el desplegable las sigue; una sola ponderación."""
        if self._weight_busy:
            return
        p = self.parameters
        boxes = {"A": p.weight_a, "C": p.weight_c, "Z": p.weight_z}
        checked = [k for k, b in boxes.items() if b.isChecked()]
        w = checked[0] if len(checked) == 1 else "A"
        self.weight_combo.blockSignals(True)
        self.weight_combo.setCurrentIndex(self.weight_combo.findData(w))
        self.weight_combo.blockSignals(False)
        if len(checked) != 1:
            self._weight_chosen()

    def _build_right(self):
        self.measurement = QComboBox()
        self.measurement.setMinimumWidth(260)
        self.measurement.setMaximumWidth(520)
        self.measurement.currentIndexChanged.connect(self._selection_changed)
        self.weighting = Segmented((("A", "A"), ("C", "C"), ("Z", "Z")))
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
        self.measurement_label = label("Medición")  # ponytail: queda sin mostrar; el selector está en la cinta
        row.addWidget(label("Ponderación"))
        row.addWidget(self.weighting)
        row.addSpacing(10)
        self.ear_label = label("Oído")  # ponytail: ocultos; el canal se elige en la cinta (self.view) y los sincroniza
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
        corner = QWidget()
        corner_layout = QHBoxLayout(corner)
        corner_layout.setContentsMargins(0, 0, 4, 0)
        self.full_button = QPushButton("Pantalla completa")
        self.full_button.setToolTip("Muestra sólo los gráficos, sin la barra de arriba (F11). Esc para volver.")
        self.full_button.clicked.connect(self.toggle_full_screen)
        save_button = QPushButton("Guardar gráfico")
        save_button.setToolTip("Guarda como PNG el gráfico que se ve (Ctrl+Mayús+S)")
        save_button.clicked.connect(self.ask_export_png)
        corner_layout.addWidget(self.full_button)
        corner_layout.addWidget(save_button)
        self.tabs.setCornerWidget(corner, Qt.Corner.TopRightCorner)
        QShortcut(QKeySequence("F11"), self, self.toggle_full_screen)
        QShortcut(QKeySequence("Esc"), self, lambda: self.isFullScreen() and self.toggle_full_screen())

        self.empty_text = label("Agregá audios en el panel Carga de audios y presioná Analizar.", "emptyText")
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
        self.save_session_action = act("&Guardar sesión…", self.ask_save_session, QKeySequence("Ctrl+S"),
                                       "Guarda las grabaciones, los parámetros y todos los resultados en un archivo .ando")
        self.open_session_action = act("A&brir sesión…", self.ask_open_session, QKeySequence("Ctrl+Shift+O"),
                                       "Abre un archivo .ando con los resultados ya calculados, sin recalcular")
        file_menu.addAction(self.save_session_action)
        file_menu.addAction(self.open_session_action)
        file_menu.addSeparator()

        self.export_actions = [
            act("Resumen por &medición…", self.ask_export_resumen, QKeySequence("Ctrl+Shift+R"),
                "CSV con una fila por medición y canal: media, mediana, rango y P90 - P10 de cada parámetro. El nombre dice cómo se analizó"),
            act("Libro de E&xcel completo (todos los estadísticos y series)…", self.ask_export_excel, QKeySequence("Ctrl+Shift+X")),
            act("&Resumen largo…", self.ask_export_summary, QKeySequence("Ctrl+E")),
            act("Resumen &ancho para JASP…", self.ask_export_wide, QKeySequence("Ctrl+Shift+E")),
            act("&Series ventana a ventana…", self.ask_export_series),
            act("&Gráfico visible (PNG)…", self.ask_export_png, QKeySequence("Ctrl+Shift+S")),
        ]
        export_menu = QMenu("&Exportar", self)
        for action in self.export_actions:
            export_menu.addAction(action)
        file_menu.addMenu(export_menu)
        file_menu.addSeparator()
        file_menu.addAction(act("&Salir", self.close, QKeySequence("Ctrl+Q")))

        button_menu = QMenu(self)
        button_menu.addAction(self.export_actions[0])  # el resumen por medición; el resto, en otro submenú
        button_menu.addSeparator()
        others = button_menu.addMenu("Otros formatos")
        for action in self.export_actions[1:]:
            others.addAction(action)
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
        self.statusBar().addPermanentWidget(self.stage_label)  # el avance del análisis va abajo a la derecha
        self.statusBar().addPermanentWidget(self.progress)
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
        self._sync_weight_combo()

    def save_settings(self):
        s = self.settings
        s.setValue("parameters", json.dumps(self.parameters.state()))
        s.setValue("calibration", json.dumps(self.calibration.state()))
        s.setValue("compare_columns", self.compare_tab.state())
        s.setValue("geometry", self.saveGeometry())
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
            jobs.append(Job(rec.id, rec.name, rec.path, rec.place, replace(config, start_s=rec.start_s, duration_s=rec.duration_s,
                                                                          **({} if rec.int_s is None else {"int_s": rec.int_s}))))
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
        for w in (self.recordings, self.calibration, self.parameters):
            w.setEnabled(not running)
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
        self.view.set_available(("L", "LT") if mono else ("L", "R", "LR", "MAX", "IACF", "LT"))
        if mono and self.view.value() not in ("L", "LT"):
            self.view.set_value("L", emit=True)
        self._update_ear_enabled()

    def _view_changed(self, view):
        self.summary_tab.set_view(view)
        if view in ("L", "R") and view != self.ear.value():
            self.ear.set_value(view)
            self._dirty.add(TAB_ACF)
            self._refresh_tab()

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
            self.empty_text.setText("Agregá audios en el panel Carga de audios y presioná Analizar.")
        if not has and self.worker is not None:
            self.empty_text.setObjectName("emptyText")
            self.empty_text.style().unpolish(self.empty_text)
            self.empty_text.style().polish(self.empty_text)
            self.empty_text.setText("Analizando…")

    def _update_actions(self):
        running = self.worker is not None
        count = len(self.recordings.recordings)
        selected = len(self.recordings.selected_ids())
        self.recordings_button.setText(f"Carga de audios ({count})…" if count else "Carga de audios…")
        self.analyze_button.setEnabled(not running and count > 0)
        self.analyze_action.setEnabled(not running and count > 0)
        self.cancel_action.setEnabled(running)
        self.analyze_button.setText("Analizar")
        has_results = bool(self.results)
        for action in self.export_actions:
            action.setEnabled(has_results)
        self.export_button.setEnabled(has_results)
        self.save_session_action.setEnabled(not running and count > 0)
        self.open_session_action.setEnabled(not running)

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
            parts.append(f"{n_acf} ventanas · Mono, sólo ACF")
        else:
            n_iacf = wr.iacf["s_s"].size
            parts.append(f"{n_acf} ventanas" if n_acf == n_iacf else f"{n_acf} ventanas de ACF, {n_iacf} de IACF")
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

    def ask_export_resumen(self):
        saved = self.settings.value("resumen_canales", "L")
        saved_taue = [k for k in str(self.settings.value("resumen_taue", ",".join(TAUE_PREDETERMINADOS))).split(",") if k in METODOS_TAUE]
        dialog = ChannelDialog(self, [k for k in str(saved).split(",") if k] or ["L"], saved_taue or TAUE_PREDETERMINADOS)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        channels, taue = dialog.channels(), dialog.taue()
        self.settings.setValue("resumen_canales", ",".join(channels))
        self.settings.setValue("resumen_taue", ",".join(taue))
        path = self._save_name("export", "Exportar resumen por medición", resumen_filename(self._all_results(), channels, taue), "CSV (*.csv)")
        if path and self._exporting(self.export_resumen, path, channels, taue):
            self._note(f"Resumen por medición guardado en {path}.")

    def export_resumen(self, path, channels=("L",), taue=TAUE_PREDETERMINADOS):
        write_resumen(self._all_results(), path, channels, taue)
        return path

    # --- sesión .ando --------------------------------------------------------------------------

    def session_state(self):
        recordings = []
        for rec in self.recordings.recordings:
            d = asdict(rec)
            if rec.id not in self.results:  # lo que estaba en cola o corriendo vuelve como pendiente
                d["state"], d["detail"] = STATE_PENDING, ""
            recordings.append(d)
        return dict(version=1, parameters=self.parameters.state(), calibration=self.calibration.state(),
                    calibrated=self.calibration.calibration, recordings=recordings, next_id=self.recordings._next_id,
                    results=dict(self.results))

    def ask_save_session(self):
        path = self._save_name("session", "Guardar sesión", "sesion.ando", "Sesión ACF / IACF (*.ando)")
        if not path:
            return
        if not path.lower().endswith(session.EXTENSION):
            path += session.EXTENSION
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            out = self._exporting(session.guardar, path, self.session_state())
        finally:
            QApplication.restoreOverrideCursor()
        if out:
            self._note(f"Sesión guardada en {path}.")

    def ask_open_session(self):
        if self.worker is not None:
            return
        if self.recordings.recordings and QMessageBox.question(
                self, "Abrir sesión", "Se reemplazan las grabaciones y los resultados actuales. ¿Seguir?") != QMessageBox.StandardButton.Yes:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Abrir sesión", self._folder("session") or self._folder("export"),
                                              "Sesión ACF / IACF (*.ando);;Todos los archivos (*)")
        if not path:
            return
        self._remember_folder("session", path)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.apply_session(session.abrir(path))
        except (OSError, KeyError, TypeError, session.SesionInvalida) as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Abrir sesión", f"No se pudo abrir la sesión: {exc}")
            return
        QApplication.restoreOverrideCursor()
        self._note(f"Sesión abierta desde {path}.")

    def apply_session(self, state):
        if state.get("version") != 1:
            raise session.SesionInvalida("es una sesión de otra versión de la aplicación")
        self.parameters.restore(state["parameters"])
        self.calibration.restore(state["calibration"])
        self.calibration.show_calibration(state.get("calibrated"))
        records = [Recording(**d) for d in state["recordings"]]
        self.recordings.replace_all(records, state["next_id"])
        ids = {r.id for r in records}
        self.results = {i: r for i, r in state["results"].items() if i in ids}
        self._last_errors = []
        self._show_message("")
        self._refresh_measurements(select=next(iter(self.results), None))
        self._show_results_page()
        self._update_actions()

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
        folder = QFileDialog.getExistingDirectory(self, "Carpeta para las series ventana a ventana", self._folder("export"))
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

    def toggle_full_screen(self):
        """Pantalla completa sólo con las pestañas: oculta la lista de grabaciones y los parámetros."""
        full = not self.isFullScreen()
        self.ribbon.setVisible(not full)
        if full:
            self._dock_was_visible = self.recordings_dock.isVisible()
            self.recordings_dock.hide()
        elif getattr(self, "_dock_was_visible", True):
            self.recordings_dock.show()
        if full:
            self._was_maximized = self.isMaximized()
            self.showFullScreen()
        else:
            self.showMaximized() if getattr(self, "_was_maximized", False) else self.showNormal()
        self.full_button.setText("Salir de pantalla completa" if full else "Pantalla completa")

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
