"""Pestañas de tablas: Resumen (datos clave, tabla de estadísticos, serie e histograma) y Comparar."""
import json
import math

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QGridLayout, QHBoxLayout, QHeaderView, QPushButton, QSplitter, QTableWidget,
                             QTableWidgetItem, QTabWidget, QStackedWidget, QVBoxLayout, QWidget)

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
SHOWN_STATS = tuple(s for s in STATS if s != "n")  # las ventanas válidas ya están en "Ventanas de τe"
BASE_KEYS = ("level_db", "tau1_ms", "phi1", "wphi0_ms")
# fila de la solapa τe: parámetro, nombre del método, R de su regresión y Δτ de Sato (None si no corresponde)
TAUE_ROWS = (("taue_reg_ms", "Iterativo (R ≥ Rmín)", "taue_reg_R", "taue_reg_delta_ms"), ("taue_sato_ms", "Iterativo", "taue_sato_R", "taue_delta_ms"),
             ("taue_cross_ms", "Directo", None, None), ("taue_kato_ms", "Kato", "taue_kato_R", None),
             ("taue_kato_full_ms", "Kato + directo", None, None))


class KeyData(QWidget):
    """Bloque compacto con los datos clave de una medición: niveles, ventanas de τe y (τe)min. El largo término está en Ver > Long Term."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.values = {}
        self.row_labels = {}
        self.extras = []  # encabezados, etiqueta y valores de la IACF de largo término: en mono no van
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(8, 6, 8, 6)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(6)

        levels, self.level_title = self._block("LAeq [dB]", ("L", "R", "Binaural"), ("",), "leq",
                                               row_tips={"Binaural": "Media geométrica de las energías de los dos oídos (Soeta, ec. 3.4)"},
                                               corner=True)
        counts, self.count_title = self._block("Ventanas de τe", ("L", "R", "Máx L y R"), ("Regresión", "R ≥ Rmín", "Directos"), "counts",
                                               row_tips={"Máx L y R": "En cada ventana vale la del oído con mayor τe; se cuenta con el método de ese oído"},
                                               col_tips={"Regresión": "Ventanas en que τe salió de la recta de regresión",
                                                         "R ≥ Rmín": "Regresiones con R mayor o igual a Rmín",
                                                         "Directos": "Ventanas sin regresión: τe es el primer retardo con φ < 0,1"})
        minima, self.min_title = self._block("(τe)min", ("Todos", "R ≥ Rmín"), ("(τe)min [ms]", "(2T)r"), "taue_min",
                                             col_tips={"(τe)min [ms]": "Menor τe de los dos oídos",
                                                       "(2T)r": "Ventana recomendada: 30·(τe)min (Soeta 2015, ec. 3.6)"})
        self.level_title.setToolTip("Nivel equivalente de todo el tramo")
        self.blocks = (levels, counts, minima)
        for i, block in enumerate(self.blocks):  # tres columnas del mismo ancho, en una sola fila
            if i:
                self.grid.addWidget(vline(), 0, 2 * i - 1)
            self.grid.addWidget(block, 0, 2 * i)
            self.grid.setColumnStretch(2 * i, 1)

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
        for prefix in ("leq", "counts"):
            self.row_labels[(prefix, "L")].setText("Mono" if mono else "L")
            self._show_row(prefix, "R", not mono)
        self._show_row("counts", "Máx L y R", not mono)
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
        for row, ear in rows + (() if result.mono else (("Máx L y R", "MAX"),)):
            c = wr.counts[ear]
            for col, key in (("Regresión", "regression"), ("R ≥ Rmín", "good"), ("Directos", "direct")):
                self._set(("counts", row, col), str(c[key]))
        self.count_title.setText(f"Ventanas de τe · {wr.counts[rows[0][1]]['frames']} en total")
        r_text = f"R ≥ {fmt_number(result.config.r_min, 2)}"
        self.count_title.setToolTip(f"Rmín = {fmt_number(result.config.r_min, 2)}")
        tm = wr.taue_min
        self._set(("taue_min", "Todos", "(τe)min [ms]"), fmt_number(tm["all_ms"], 2))
        self._set(("taue_min", "Todos", "(2T)r"), fmt_window(tm["2T_all_s"]))
        self._set(("taue_min", "R ≥ Rmín", "(τe)min [ms]"), fmt_number(tm["good_ms"], 2))
        self._set(("taue_min", "R ≥ Rmín", "(2T)r"), fmt_window(tm["2T_good_s"]))
        self.min_title.setToolTip(f"Con R ≥ Rmín: {r_text}")


class SummaryTable(QTableWidget):
    """Una fila por parámetro, agrupadas por canal. Las filas de grupo no se seleccionan.

    rows: (clave, nombre, clave del R o None). Con algún R se agrega la columna "R medio"."""

    parameter_selected = pyqtSignal(str, str)  # grupo, parámetro

    def __init__(self, rows, first="Parámetro", iacf=True, parent=None):
        super().__init__(parent)
        self.rows, self.iacf = rows, iacf
        self.has_r = any(r[2] for r in rows)
        self.COLUMNS = (first, "Unidad", *SHOWN_STATS, *(("R medio", "Δτ med. [ms]") if self.has_r else ()))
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
            item.setTextAlignment(LEFT if col < 2 else Qt.AlignmentFlag.AlignCenter)
            item.setToolTip(STAT_TIPS.get(name, ""))
            self.setHorizontalHeaderItem(col, item)
        h = self.horizontalHeader()
        h.setHighlightSections(False)
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(0, 146)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(1, 54)
        for col in range(2, len(self.COLUMNS)):
            h.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        fm = h.fontMetrics()  # ninguna columna más angosta que su título, así no se recorta ni se pisa
        widest = max(fm.horizontalAdvance(STAT_LABELS.get(n, n)) for n in self.COLUMNS[2:]) + 18
        h.setMinimumSectionSize(widest)

    def _build_rows(self):
        bold = theme.base_font(theme.FONT_HEADER_PT, QFont.Weight.DemiBold)
        row = 0
        for group, title in GROUPS:
            if group == "IACF" and not self.iacf:
                continue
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
            for key, text, *_ in (tuple((k, PARAMS[k].symbol) for k in IACF_KEYS) if group == "IACF" else self.rows):
                self.insertRow(row)
                param = PARAMS[key]
                name = QTableWidgetItem(text)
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

    def show_only(self, group):
        """Deja visible sólo un grupo (canal), así la tabla entra sin deslizar. None muestra todos los presentes."""
        for g, rows in self.group_rows.items():
            hidden = g not in self._present or (group is not None and g != group)
            # Qt sigue pintando un renglón oculto si tiene celdas unidas: el título del grupo se une sólo cuando se ve
            self.setSpan(rows[0], 0, 1, 1 if hidden else len(self.COLUMNS))
            for row in rows:
                self.setRowHidden(row, hidden)

    def set_data(self, result, wr):
        self._present = set(wr.summary)
        for group, rows in self.group_rows.items():  # sólo los grupos de esta medición: mono o estéreo
            for row in rows:
                self.setRowHidden(row, group not in wr.summary)
        for (group, key), row in self.row_of.items():
            if group not in wr.summary:
                continue
            stats = wr.summary[group][key]
            self.item(row, 1).setText(unit_of(key, result))
            for col, stat in enumerate(SHOWN_STATS, start=2):
                item = self.item(row, col)
                value = stats.get(stat, math.nan)  # las sesiones guardadas antes de la MASD no la traen
                item.setText(fmt_stat(key, stat, value))
                item.setData(RAW, value)
            if self.has_r:
                extra = {r[0]: r[2:] for r in self.rows}.get(key, (None, None))
                for offset, (k, stat, dec) in enumerate(zip(extra, ("mean", "median"), (3, 1))):
                    value = wr.summary[group][k][stat] if k else math.nan
                    item = self.item(row, len(self.COLUMNS) - 2 + offset)
                    item.setText(fmt_number(value, dec))
                    item.setData(RAW, value)
            if key == "taue_reg_ms":
                self.item(row, 0).setText(f"Iterativo (R ≥ {fmt_number(result.config.r_min, 2)})")

    def cell_text(self, group, key, stat):
        return self.item(self.row_of[(group, key)], SHOWN_STATS.index(stat) + 2).text()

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
        self.table = SummaryTable(tuple((k, PARAMS[k].symbol, None, None) for k in BASE_KEYS))
        self.taue_table = SummaryTable(TAUE_ROWS, first="Método", iacf=False)
        for t in (self.table, self.taue_table):
            t.parameter_selected.connect(self._selected)
        self.table_tabs = QTabWidget()
        self.table_tabs.addTab(self.table, "Parámetros")
        self.table_tabs.addTab(self.taue_table, "τe")
        self.series = SeriesHistogram()

        bottom = self.bottom = QWidget()
        bottom_layout = QVBoxLayout(bottom)
        bottom_layout.setContentsMargins(8, 6, 8, 4)
        bottom_layout.addWidget(self.series)

        table_box = self.table_box = QWidget()
        table_layout = QVBoxLayout(table_box)
        table_layout.setContentsMargins(8, 0, 8, 6)
        self.long_table = QTableWidget()
        self.long_table.verticalHeader().setVisible(False)
        self.long_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.long_table.setShowGrid(False)
        self.long_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.view = "L"
        self.stack = QStackedWidget()
        self.stack.addWidget(self.table_tabs)
        self.stack.addWidget(self.long_table)
        table_layout.addWidget(self.stack)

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
        show_row = QHBoxLayout()
        show_row.setContentsMargins(8, 4, 8, 0)
        show_row.addStretch(1)
        show_row.addWidget(label("Mostrar", "secondary"))
        self.show_buttons = {}
        for key, text in (("key", "Indicadores"), ("table", "Tabla"), ("series", "Serie"), ("hist", "Histograma")):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setChecked(True)
            b.setToolTip(f"Mostrar u ocultar {text.lower()}")
            b.toggled.connect(self._update_parts)
            show_row.addWidget(b)
            self.show_buttons[key] = b
        layout.addLayout(show_row)
        layout.addWidget(self.key_data)
        layout.addWidget(self.splitter, 1)

    LONG_COLS = (("tau1_ms", "τ1 [ms]"), ("phi1", "φ1"), ("wphi0_ms", "Wφ(0) [ms]"), ("taue_ms", "τe [ms]"),
                 ("iacc", "IACC"), ("tau_iacc_ms", "τIACC [ms]"), ("wiacc_ms", "WIACC [ms]"))

    def _fill_long(self, result, wr):
        """Factores de largo término: un valor por canal, sobre todo el tramo."""
        lt = wr.long_term
        rows = [(GROUP_SHORT.get(e, e), lt.get(e) or {}) for e in result.ears]
        if lt.get("IACF"):
            rows.append(("IACF", lt["IACF"]))
        self.long_table.clear()
        self.long_table.setColumnCount(len(self.LONG_COLS) + 1)
        self.long_table.setRowCount(len(rows))
        self.long_table.setHorizontalHeaderLabels(["Canal", *(h for _, h in self.LONG_COLS)])
        for r, (name, vals) in enumerate(rows):
            self.long_table.setItem(r, 0, TextItem(name))
            for c, (key, _) in enumerate(self.LONG_COLS, start=1):
                v = vals.get(key)
                self.long_table.setItem(r, c, NumericItem(fmt_param(key, v), v))

    def set_view(self, view):
        """Canal que muestran las tablas: L, R, LR, IACF o LT (largo término)."""
        self.view = view
        if self.wr is None:
            return
        long_term = view == "LT"
        self.stack.setCurrentIndex(1 if long_term else 0)
        if long_term:
            return
        group = self.result.ears[0] if self.result.mono else view
        for t in (self.table, self.taue_table):
            t.show_only(group)
        self.table_tabs.setTabEnabled(1, group != "IACF")
        if group == "IACF":
            self.table_tabs.setCurrentIndex(0)
        if self.current[0] != group and group in self.wr.summary:
            key = self.current[1] if self.current[1] in self.wr.summary[group] else next(iter(self.wr.summary[group]))
            self.current = (group, key)
            self.table.select(group, key)
            self.series.show_parameter(self.result, self.wr, group, key)

    def set_data(self, result, wr):
        self.result, self.wr = result, wr
        self.key_data.set_data(result, wr)
        self.table.set_data(result, wr)
        self.taue_table.set_data(result, wr)
        self._fill_long(result, wr)
        group, key = self.current
        if group not in wr.summary:  # se pasó de una medición estéreo a una mono, o al revés
            group = result.ears[0]
            key = key if key in wr.summary[group] else "level_db"
            self.current = (group, key)
        for t in (self.table, self.taue_table):
            t.blockSignals(True)
            t.select(group, key)
            t.blockSignals(False)
        self.series.show_parameter(result, wr, group, key)
        self.set_view(self.view)

    def _update_parts(self, _=None):
        """Cada parte del resumen se oculta o se vuelve a mostrar con su botón."""
        on = {k: b.isChecked() for k, b in self.show_buttons.items()}
        self.key_data.setVisible(on["key"])
        self.table_box.setVisible(on["table"])
        for plot, visible in ((self.series.series, on["series"]), (self.series.hist, on["hist"])):
            plot.setVisible(visible)
            plot.setMaximumWidth(16777215 if visible else 0)
        self.bottom.setVisible(on["series"] or on["hist"])

    def showEvent(self, event):
        super().showEvent(event)
        if not self._sized:  # al abrir, más lugar para la tabla que para la serie
            self._sized = True
            total = sum(self.splitter.sizes())
            self.splitter.setSizes([int(total * 0.4), total - int(total * 0.4)])  # con un solo canal la tabla entra en menos alto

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
        for key, text in (("L", "L"), ("R", "R"), ("LR", "L y R"), ("MAX", "Máx L y R")):
            self.channel.addItem(text, key)
        self.channel.setCurrentIndex(2)
        self.weighting = QComboBox()
        self.weighting.addItem("A", "A")
        self.weighting.addItem("C", "C")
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
        if result.mono and channel in ("L", "R", "LR", "MAX"):  # en las columnas de ACF, una medición mono muestra su único canal
            channel = "M"
        if col["param"] == "leq":
            return wr.leq_db.get(channel, float("nan"))
        if channel not in wr.summary:  # la IACF de una medición mono
            return float("nan")
        return wr.summary[channel][col["param"]].get(col["stat"], float("nan"))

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
            if isinstance(c, dict) and c.get("weighting") in ("A", "C", "Z") and (c.get("param") == "leq" or c.get("param") in PARAMS):
                valid.append({k: c.get(k, "") for k in ("param", "stat", "channel", "weighting")})
        if valid:
            self.columns = valid
            self._rebuild()
