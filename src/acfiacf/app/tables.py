"""Pestañas de tablas: Resumen (datos clave, tabla de estadísticos, serie e histograma) y Comparar."""
import json
import math

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QGridLayout, QHBoxLayout, QHeaderView, QPushButton, QSplitter, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from acfiacf.analysis import STATS

from . import theme
from .formatting import (ACF_KEYS, GROUPS, GROUP_SHORT, IACF_KEYS, PARAMS, STAT_LABELS, STAT_TIPS, fmt_number, fmt_param, fmt_stat, fmt_window, leq_name,
                         unit_of)
from .plots import SeriesHistogram
from .widgets import label, vline

RAW = Qt.ItemDataRole.UserRole
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
ROW_HEIGHT = 26


class KeyData(QWidget):
    """Bloque compacto con los datos clave de una medición: niveles, cuadros de τe, (τe)min y factores de largo término."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.values = {}
        self.row_labels = {}
        self.extras = []  # encabezados, etiqueta y valores de la IACF de largo término: en mono no van
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(8, 6, 8, 6)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(6)
        self._narrow = None

        levels, self.level_title = self._block("LAeq [dB]", ("L", "R", "Binaural"), ("",), "leq",
                                               row_tips={"Binaural": "Media geométrica de las energías de los dos oídos (Soeta, ec. 3.4)"},
                                               corner=True)
        counts, self.count_title = self._block("Cuadros de τe", ("L", "R"), ("Total", "Regresión", "R ≥ Rmín", "Directos"), "counts",
                                               col_tips={"Total": "Cuadros de ACF analizados",
                                                         "Regresión": "Cuadros en que τe salió de la recta de regresión",
                                                         "R ≥ Rmín": "Regresiones con R mayor o igual a Rmín",
                                                         "Directos": "Cuadros sin regresión: τe es el primer retardo con φ < 0,1"})
        minima, self.min_title = self._block("(τe)min", ("Todos", "R ≥ Rmín"), ("(τe)min [ms]", "(2T)r"), "taue_min",
                                             col_tips={"(τe)min [ms]": "Menor τe de los dos oídos",
                                                       "(2T)r": "Ventana recomendada: 30·(τe)min (Soeta 2015, ec. 3.6)"})
        long_acf, self.long_title = self._block("Largo término", ("L", "R"), ("τ1 [ms]", "φ1", "Wφ(0) [ms]", "τe [ms]"), "long_acf",
                                                col_tips={"τ1 [ms]": PARAMS["tau1_ms"].description, "φ1": PARAMS["phi1"].description,
                                                          "Wφ(0) [ms]": PARAMS["wphi0_ms"].description, "τe [ms]": "τe de una sola ventana sobre todo el tramo"},
                                                extra=(("IACF", ("IACC", "τIACC [ms]", "WIACC [ms]"), "long_iacf"),))
        self.level_title.setToolTip("Nivel equivalente de todo el tramo")
        self.long_title.setToolTip("Factores con una sola ventana que abarca todo el tramo")
        self.blocks = (levels, counts, minima, long_acf)
        self.lines = (vline(), vline(), vline())
        self._arrange(False)

    def _arrange(self, narrow):
        """Los cuatro bloques en una fila o, si no entran, de a dos."""
        if narrow == self._narrow:
            return
        self._narrow = narrow
        for w in (*self.blocks, *self.lines):
            self.grid.removeWidget(w)
        for col in range(9):
            self.grid.setColumnStretch(col, 0)
        if narrow:
            positions = ((0, 0), (0, 2), (1, 0), (1, 2))
            self.grid.addWidget(self.lines[0], 0, 1, 2, 1)
            self.lines[1].setVisible(False)
            self.lines[2].setVisible(False)
            self.grid.setColumnStretch(3, 1)
        else:
            positions = ((0, 0), (0, 2), (0, 4), (0, 6))
            for i, line in enumerate(self.lines):
                self.grid.addWidget(line, 0, 2 * i + 1)
                line.setVisible(True)
            self.grid.setColumnStretch(7, 1)
        for block, (row, col) in zip(self.blocks, positions):
            self.grid.addWidget(block, row, col)

    def resizeEvent(self, event):
        needed = sum(b.sizeHint().width() for b in self.blocks) + 3 * 21 + 16
        self._arrange(event.size().width() < needed)
        super().resizeEvent(event)

    def _block(self, title, rows, cols, prefix, row_tips=None, col_tips=None, corner=False, extra=()):
        row_tips, col_tips = row_tips or {}, col_tips or {}
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(1)
        heading = label(title, "blockTitle")
        grid.addWidget(heading, 0, 0)
        for j, col in enumerate(cols):
            if col:
                head = label(col, "colHead", col_tips.get(col))
                head.setAlignment(RIGHT)
                grid.addWidget(head, 0, j + 1)
        row_index = 1
        for row in rows:
            row_label = label(row, None, row_tips.get(row))
            self.row_labels[(prefix, row)] = row_label
            grid.addWidget(row_label, row_index, 0)
            for j, col in enumerate(cols):
                value = label("—")
                value.setAlignment(RIGHT)
                value.setMinimumWidth(38)
                grid.addWidget(value, row_index, j + 1)
                self.values[(prefix, row, col)] = value
            row_index += 1
        for row, sub_cols, sub_prefix in extra:
            for j, col in enumerate(sub_cols):
                head = label(col, "colHead", PARAMS[{"IACC": "iacc", "τIACC [ms]": "tau_iacc_ms", "WIACC [ms]": "wiacc_ms"}[col]].description)
                head.setAlignment(RIGHT)
                grid.addWidget(head, row_index, j + 1)
                self.extras.append(head)
            row_index += 1
            row_label = label(row)
            grid.addWidget(row_label, row_index, 0)
            self.extras.append(row_label)
            for j, col in enumerate(sub_cols):
                value = label("—")
                value.setAlignment(RIGHT)
                grid.addWidget(value, row_index, j + 1)
                self.values[(sub_prefix, row, col)] = value
                self.extras.append(value)
            row_index += 1
        grid.setRowStretch(row_index, 1)
        return w, heading

    def _set(self, key, text):
        self.values[key].setText(text)

    def _show_row(self, prefix, row, visible):
        self.row_labels[(prefix, row)].setVisible(visible)
        for key, widget in self.values.items():
            if key[0] == prefix and key[1] == row:
                widget.setVisible(visible)

    def _set_channels(self, mono):
        """En mono hay una sola fila por bloque, rotulada Mono, y no hay IACF de largo término."""
        for prefix in ("leq", "counts", "long_acf"):
            self.row_labels[(prefix, "L")].setText("Mono" if mono else "L")
            self._show_row(prefix, "R", not mono)
        self._show_row("leq", "Binaural", not mono)
        for widget in self.extras:
            widget.setVisible(not mono)

    def set_data(self, result, wr):
        self._set_channels(result.mono)
        # (fila del bloque, canal del resultado): en mono, la primera fila muestra el único canal
        rows = (("L", "M"),) if result.mono else (("L", "L"), ("R", "R"))
        self.level_title.setText(f"{leq_name(wr.weighting)} [{result.level_unit}]")
        for row, channel in rows + (() if result.mono else (("Binaural", "LR"),)):
            self._set(("leq", row, ""), fmt_number(wr.leq_db[channel], 1))
        for row, ear in rows:
            c = wr.counts[ear]
            for col, key in (("Total", "frames"), ("Regresión", "regression"), ("R ≥ Rmín", "good"), ("Directos", "direct")):
                self._set(("counts", row, col), str(c[key]))
        self.count_title.setText("Cuadros de τe")
        r_text = f"R ≥ {fmt_number(result.config.r_min, 2)}"
        self.count_title.setToolTip(f"Rmín = {fmt_number(result.config.r_min, 2)}")
        tm = wr.taue_min
        self._set(("taue_min", "Todos", "(τe)min [ms]"), fmt_number(tm["all_ms"], 2))
        self._set(("taue_min", "Todos", "(2T)r"), fmt_window(tm["2T_all_s"]))
        self._set(("taue_min", "R ≥ Rmín", "(τe)min [ms]"), fmt_number(tm["good_ms"], 2))
        self._set(("taue_min", "R ≥ Rmín", "(2T)r"), fmt_window(tm["2T_good_s"]))
        self.min_title.setToolTip(f"Con R ≥ Rmín: {r_text}")
        lt = wr.long_term
        for row, ear in rows:
            self._set(("long_acf", row, "τ1 [ms]"), fmt_param("tau1_ms", lt[ear]["tau1_ms"]))
            self._set(("long_acf", row, "φ1"), fmt_param("phi1", lt[ear]["phi1"]))
            self._set(("long_acf", row, "Wφ(0) [ms]"), fmt_param("wphi0_ms", lt[ear]["wphi0_ms"]))
            self._set(("long_acf", row, "τe [ms]"), fmt_param("taue_ms", lt[ear]["taue_ms"]))
        li = lt.get("IACF") or {}
        self._set(("long_iacf", "IACF", "IACC"), fmt_param("iacc", li.get("iacc")))
        self._set(("long_iacf", "IACF", "τIACC [ms]"), fmt_param("tau_iacc_ms", li.get("tau_iacc_ms")))
        self._set(("long_iacf", "IACF", "WIACC [ms]"), fmt_param("wiacc_ms", li.get("wiacc_ms")))


class SummaryTable(QTableWidget):
    """Una fila por parámetro, agrupadas por canal. Las filas de grupo no se seleccionan."""

    parameter_selected = pyqtSignal(str, str)  # grupo, parámetro

    COLUMNS = ("Parámetro", "Unidad", *STATS)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setColumnCount(len(self.COLUMNS))
        self.row_of = {}
        self.key_of_row = {}
        self.group_rows = {}
        self._build_header()
        self._build_rows()
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.itemSelectionChanged.connect(self._selection)

    def _build_header(self):
        for col, name in enumerate(self.COLUMNS):
            text = STAT_LABELS.get(name, name)
            item = QTableWidgetItem(text)
            item.setTextAlignment(LEFT if col < 2 else RIGHT)
            item.setToolTip(STAT_TIPS.get(name, ""))
            self.setHorizontalHeaderItem(col, item)
        h = self.horizontalHeader()
        h.setHighlightSections(False)
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(0, 146)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(1, 54)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(2, 36)
        for col in range(3, len(self.COLUMNS)):
            h.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        h.setMinimumSectionSize(36)

    def _build_rows(self):
        bold = theme.base_font(theme.FONT_HEADER_PT, QFont.Weight.DemiBold)
        row = 0
        for group, title in GROUPS:
            self.insertRow(row)
            item = QTableWidgetItem(title)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            item.setFont(bold)
            item.setBackground(QColor(theme.BG))
            item.setForeground(QColor(theme.TEXT))
            self.setItem(row, 0, item)
            self.setSpan(row, 0, 1, len(self.COLUMNS))
            self.group_rows[group] = [row]
            row += 1
            for key in (IACF_KEYS if group == "IACF" else ACF_KEYS):
                self.insertRow(row)
                param = PARAMS[key]
                name = QTableWidgetItem(param.symbol)
                name.setToolTip(param.description)
                name.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.setItem(row, 0, name)
                unit = QTableWidgetItem(param.unit)
                unit.setForeground(QColor(theme.TEXT_2))
                unit.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.setItem(row, 1, unit)
                for col in range(2, len(self.COLUMNS)):
                    v = QTableWidgetItem("—")
                    v.setTextAlignment(RIGHT)
                    v.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    self.setItem(row, col, v)
                self.row_of[(group, key)] = row
                self.key_of_row[row] = (group, key)
                self.group_rows[group].append(row)
                row += 1

    def set_data(self, result, wr):
        for group, rows in self.group_rows.items():  # sólo los grupos de esta medición: mono o estéreo
            for row in rows:
                self.setRowHidden(row, group not in wr.summary)
        for (group, key), row in self.row_of.items():
            if group not in wr.summary:
                continue
            stats = wr.summary[group][key]
            self.item(row, 1).setText(unit_of(key, result))
            for col, stat in enumerate(STATS, start=2):
                item = self.item(row, col)
                value = stats[stat]
                item.setText(fmt_stat(key, stat, value))
                item.setData(RAW, value)

    def cell_text(self, group, key, stat):
        return self.item(self.row_of[(group, key)], STATS.index(stat) + 2).text()

    def select(self, group, key):
        row = self.row_of.get((group, key))
        if row is not None:
            self.selectRow(row)

    def _selection(self):
        rows = self.selectionModel().selectedRows()
        if rows:
            key = self.key_of_row.get(rows[0].row())
            if key:
                self.parameter_selected.emit(*key)


class SummaryTab(QWidget):
    """Pestaña principal: datos clave, tabla y, debajo, la variabilidad del parámetro elegido."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("tabPage")
        self.result = self.wr = None
        self.current = ("L", "level_db")
        self._sized = False
        self.key_data = KeyData()
        self.table = SummaryTable()
        self.table.parameter_selected.connect(self._selected)
        self.series = SeriesHistogram()

        bottom = QWidget()
        bottom_layout = QVBoxLayout(bottom)
        bottom_layout.setContentsMargins(8, 6, 8, 4)
        bottom_layout.addWidget(self.series)

        table_box = QWidget()
        table_layout = QVBoxLayout(table_box)
        table_layout.setContentsMargins(8, 0, 8, 6)
        table_layout.addWidget(self.table)

        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.addWidget(table_box)
        self.splitter.addWidget(bottom)
        self.splitter.setStretchFactor(0, 5)
        self.splitter.setStretchFactor(1, 4)
        self.splitter.setChildrenCollapsible(False)
        table_box.setMinimumHeight(120)
        bottom.setMinimumHeight(170)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.key_data)
        layout.addWidget(self.splitter, 1)

    def set_data(self, result, wr):
        self.result, self.wr = result, wr
        self.key_data.set_data(result, wr)
        self.table.set_data(result, wr)
        group, key = self.current
        if group not in wr.summary:  # se pasó de una medición estéreo a una mono, o al revés
            group = result.ears[0]
            key = key if key in wr.summary[group] else "level_db"
            self.current = (group, key)
        self.table.blockSignals(True)
        self.table.select(group, key)
        self.table.blockSignals(False)
        self.series.show_parameter(result, wr, group, key)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._sized:  # al abrir, más lugar para la tabla que para la serie
            self._sized = True
            total = sum(self.splitter.sizes())
            self.splitter.setSizes([int(total * 0.56), total - int(total * 0.56)])

    def _selected(self, group, key):
        self.current = (group, key)
        if self.wr is not None:
            self.series.show_parameter(self.result, self.wr, group, key)

    def reset_view(self):
        self.series.reset_view()


class NumericItem(QTableWidgetItem):
    """Celda que se ordena por su valor; los vacíos quedan siempre al final en orden ascendente."""

    def __init__(self, text, value):
        super().__init__(text)
        self.setData(RAW, value)
        self.setTextAlignment(RIGHT)
        self.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)

    def __lt__(self, other):
        a, b = self.data(RAW), other.data(RAW)
        a_ok = isinstance(a, (int, float)) and math.isfinite(a)
        b_ok = isinstance(b, (int, float)) and math.isfinite(b)
        if a_ok and b_ok:
            return a < b
        return a_ok and not b_ok


class TextItem(QTableWidgetItem):
    def __init__(self, text):
        super().__init__(text)
        self.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)


DEFAULT_COLUMNS = (
    dict(param="leq", stat="", channel="LR", weighting="A"),
    dict(param="tau1_ms", stat="median", channel="LR", weighting="A"),
    dict(param="phi1", stat="median", channel="LR", weighting="A"),
    dict(param="wphi0_ms", stat="median", channel="LR", weighting="A"),
    dict(param="taue_ms", stat="median", channel="LR", weighting="A"),
    dict(param="taue_ms", stat="p90_p10", channel="LR", weighting="A"),
    dict(param="iacc", stat="median", channel="IACF", weighting="A"),
    dict(param="iacc", stat="p90_p10", channel="IACF", weighting="A"),
    dict(param="wiacc_ms", stat="median", channel="IACF", weighting="A"),
)


class CompareTab(QWidget):
    """Una fila por medición y las columnas que se elijan: parámetro, estadístico, canal y ponderación."""

    open_measurement = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("tabPage")
        self.columns = [dict(c) for c in DEFAULT_COLUMNS]
        self.rows = []  # (id, Result)

        self.param = QComboBox()
        self.param.addItem("Leq", "leq")
        for key in (*ACF_KEYS, *IACF_KEYS):
            self.param.addItem(PARAMS[key].symbol, key)
            self.param.setItemData(self.param.count() - 1, PARAMS[key].description, Qt.ItemDataRole.ToolTipRole)
        self.stat = QComboBox()
        for stat in STATS:
            self.stat.addItem(STAT_LABELS[stat], stat)
            self.stat.setItemData(self.stat.count() - 1, STAT_TIPS[stat], Qt.ItemDataRole.ToolTipRole)
        self.stat.setCurrentIndex(STATS.index("median"))
        self.channel = QComboBox()
        for key, text in (("L", "L"), ("R", "R"), ("LR", "L y R")):
            self.channel.addItem(text, key)
        self.channel.setCurrentIndex(2)
        self.weighting = QComboBox()
        self.weighting.addItem("A", "A")
        self.weighting.addItem("Z", "Z")
        self.add_button = QPushButton("Agregar columna")
        self.add_button.clicked.connect(self.add_column)
        self.remove_button = QPushButton("Quitar columna")
        self.remove_button.setToolTip("Quitar la columna de la celda elegida")
        self.remove_button.clicked.connect(self.remove_current_column)
        self.param.currentIndexChanged.connect(self._param_changed)

        row = QHBoxLayout()
        row.setSpacing(4)
        for text, combo in (("Parámetro", self.param), ("Estadístico", self.stat), ("Canal", self.channel), ("Ponderación", self.weighting)):
            row.addWidget(label(text))
            row.addWidget(combo)
            row.addSpacing(6)
        row.addWidget(self.add_button)
        row.addWidget(self.remove_button)
        row.addStretch(1)

        self.table = QTableWidget()
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setSortIndicatorShown(True)
        self.table.cellDoubleClicked.connect(self._double_clicked)
        self.empty = label("", "hint")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        layout.addLayout(row)
        layout.addWidget(self.table, 1)
        self.caption = label("Clic en un encabezado para ordenar. Doble clic en una fila para abrir esa medición en Resumen. "
                             "Una medición mono muestra su único canal en las columnas de ACF y no tiene valores de IACF.", "caption")
        self.caption.setWordWrap(True)
        layout.addWidget(self.caption)
        self._param_changed()
        self._rebuild()

    def _param_changed(self):
        key = self.param.currentData()
        self.stat.setEnabled(key != "leq")
        is_iacf = key in IACF_KEYS
        self.channel.setEnabled(not is_iacf)

    def add_column(self):
        key = self.param.currentData()
        col = dict(param=key, stat="" if key == "leq" else self.stat.currentData(),
                   channel="IACF" if key in IACF_KEYS else self.channel.currentData(), weighting=self.weighting.currentData())
        if col in self.columns:
            return
        self.columns.append(col)
        self._rebuild()

    def remove_current_column(self):
        col = self.table.currentColumn() - 2
        if 0 <= col < len(self.columns):
            del self.columns[col]
            self._rebuild()

    @staticmethod
    def value(result, col):
        wr = result.by_weighting.get(col["weighting"])
        if wr is None:
            return float("nan")
        channel = col["channel"]
        if result.mono and channel in ("L", "R", "LR"):  # en las columnas de ACF, una medición mono muestra su único canal
            channel = "M"
        if col["param"] == "leq":
            return wr.leq_db.get(channel, float("nan"))
        if channel not in wr.summary:  # la IACF de una medición mono
            return float("nan")
        return wr.summary[channel][col["param"]][col["stat"]]

    def _header(self, col, result):
        w = col["weighting"]
        where = f"{w} · {GROUP_SHORT[col['channel']]}"
        if col["param"] == "leq":
            unit = result.level_unit if result is not None else "dB"
            return f"{leq_name(w)} [{unit}]\n{GROUP_SHORT[col['channel']]}", "Nivel equivalente de todo el tramo"
        param = PARAMS[col["param"]]
        unit = unit_of(col["param"], result) if result is not None else param.unit
        title = f"{param.symbol} {STAT_LABELS[col['stat']].lower() if col['stat'] not in ('p10', 'p90', 'p90_p10') else STAT_LABELS[col['stat']]}"
        return f"{title}{f' [{unit}]' if unit else ''}\n{where}", f"{param.description}. {STAT_TIPS[col['stat']]}."

    def set_rows(self, rows):
        self.rows = list(rows)
        self._rebuild()

    def _rebuild(self):
        table = self.table
        table.setSortingEnabled(False)
        sample = self.rows[0][1] if self.rows else None
        table.clear()
        table.setColumnCount(2 + len(self.columns))
        table.setRowCount(len(self.rows))
        headers = [QTableWidgetItem("Medición"), QTableWidgetItem("Lugar")]
        for item in headers:
            item.setTextAlignment(LEFT)
        for col in self.columns:
            text, tip = self._header(col, sample)
            item = QTableWidgetItem(text)
            item.setTextAlignment(RIGHT)
            item.setToolTip(tip)
            headers.append(item)
        for i, item in enumerate(headers):
            table.setHorizontalHeaderItem(i, item)
        for r, (rec_id, result) in enumerate(self.rows):
            name = TextItem(result.name)
            name.setData(RAW, rec_id)
            table.setItem(r, 0, name)
            table.setItem(r, 1, TextItem(result.place))
            for c, col in enumerate(self.columns, start=2):
                value = self.value(result, col)
                if col["param"] == "leq":
                    text = fmt_number(value, 1)
                else:
                    text = fmt_stat(col["param"], col["stat"], value)
                table.setItem(r, c, NumericItem(text, value))
        h = table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        h.setMinimumSectionSize(60)
        table.setColumnWidth(0, 110)
        table.setColumnWidth(1, 90)
        fm = table.fontMetrics()
        for c in range(2, table.columnCount()):
            text = table.horizontalHeaderItem(c).text()
            width = max(fm.horizontalAdvance(line) for line in text.split("\n"))
            table.setColumnWidth(c, max(84, width + 34))
        h.setFixedHeight(44)
        table.setSortingEnabled(True)

    def _double_clicked(self, row, _col):
        item = self.table.item(row, 0)
        if item is not None:
            self.open_measurement.emit(int(item.data(RAW)))

    def state(self):
        return json.dumps(self.columns)

    def restore(self, text):
        try:
            cols = json.loads(text)
        except (TypeError, ValueError):
            return
        valid = []
        for c in cols if isinstance(cols, list) else []:
            if isinstance(c, dict) and c.get("weighting") in ("A", "Z") and (c.get("param") == "leq" or c.get("param") in PARAMS):
                valid.append({k: c.get(k, "") for k in ("param", "stat", "channel", "weighting")})
        if valid:
            self.columns = valid
            self._rebuild()
