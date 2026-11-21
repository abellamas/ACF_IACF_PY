"""Panel izquierdo: grabaciones, calibración y parámetros."""
import csv
import math
import os
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QHeaderView, QLineEdit,
                             QPushButton, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

from acfiacf.analysis import AnalysisConfig
from acfiacf.point import P_REF

from . import theme
from .formatting import fmt_compact, fmt_input, fmt_number, parse_number
from .widgets import NumberEdit, Segmented, label, section_title
from .worker import CalibrationWorker

STATE_PENDING = "Pendiente"
STATE_QUEUED = "En cola"
STATE_RUNNING = "En curso"
STATE_DONE = "Lista"
STATE_ERROR = "Error"
STATE_CANCELLED = "Cancelada"

COL_FILE, COL_PLACE, COL_START, COL_DURATION, COL_INT, COL_STATE = range(6)
NO_DURATION = "—"


@dataclass
class Recording:
    id: int
    path: str
    place: str = ""
    start_s: float = 0.0
    duration_s: float | None = None
    note: str = ""
    sonometer: str = ""
    state: str = STATE_PENDING
    detail: str = ""
    int_s: float | None = None  # 2T propio de esta fila; None usa el de los parámetros

    @property
    def name(self):
        stem = Path(self.path).stem
        return stem if self.int_s is None else f"{stem} (2T {fmt_input(self.int_s)} s)"


class _NumberDelegate(QStyledItemDelegate):
    """Editor de las celdas numéricas: alineado a la derecha, como el número que reemplaza."""

    def createEditor(self, parent, option, index):
        editor = QLineEdit(parent)
        editor.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return editor


class RecordingsPanel(QWidget):
    """Tabla de grabaciones. Inicio, Duración y Lugar se editan directamente en la celda."""

    changed = pyqtSignal()
    selection_changed = pyqtSignal()
    removed = pyqtSignal(list)
    place_edited = pyqtSignal(int, str)
    message = pyqtSignal(str)
    add_requested = pyqtSignal()
    import_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.recordings = []
        self._next_id = 1

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Archivo", "Lugar", "Inicio\n[s]", "Duración\n[s]", "2T\n[s]", "Estado"])
        self.table.setObjectName("recordings")
        tips = {COL_START: "Comienzo del tramo a analizar, en segundos desde el inicio del archivo",
                COL_DURATION: "Duración del tramo en segundos. Con la raya se analiza hasta el final del archivo.",
                COL_INT: "2T propio de esta fila. Con la raya usa el 2T de los parámetros. Sirve para analizar el mismo archivo con dos ventanas (botón Duplicar)."}
        for col, tip in tips.items():
            self.table.horizontalHeaderItem(col).setToolTip(tip)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_FILE, QHeaderView.ResizeMode.Stretch)
        for col, width in ((COL_PLACE, 74), (COL_START, 46), (COL_DURATION, 70), (COL_INT, 40), (COL_STATE, 66)):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)
            self.table.setColumnWidth(col, width)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        for col in (COL_START, COL_DURATION, COL_INT):
            self.table.horizontalHeaderItem(col).setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItemDelegateForColumn(col, _NumberDelegate(self.table))
        header.setHighlightSections(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
                                   | QAbstractItemView.EditTrigger.AnyKeyPressed)
        self.table.setShowGrid(False)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.table.setMinimumHeight(148)
        self.table.setMaximumHeight(204)
        self.table.itemChanged.connect(self._item_changed)
        self.table.itemSelectionChanged.connect(self.selection_changed)

        self.add_button = QPushButton("Agregar…")
        self.add_button.setToolTip("Agregar archivos WAV mono o estéreo (Ctrl+O). En mono se calcula sólo la ACF. También se pueden arrastrar sobre la ventana.")
        self.add_button.clicked.connect(self.add_requested)
        self.remove_button = QPushButton("Quitar")
        self.remove_button.setToolTip("Quitar de la lista las grabaciones seleccionadas (Supr)")
        self.remove_button.clicked.connect(self.remove_selected)
        self.remove_button.setEnabled(False)
        self.duplicate_button = QPushButton("Duplicar")
        self.duplicate_button.setToolTip("Copia las filas seleccionadas para analizar el mismo archivo con otro 2T: escribilo en la columna 2T de la copia")
        self.duplicate_button.clicked.connect(self.duplicate_selected)
        self.duplicate_button.setEnabled(False)
        self.import_button = QPushButton("Importar lista…")
        self.import_button.setToolTip("Leer un CSV con columnas archivo, lugar, sonometro, inicio_s, duracion_s y nota (Ctrl+I)")
        self.import_button.clicked.connect(self.import_requested)
        self.table.itemSelectionChanged.connect(lambda: self.remove_button.setEnabled(bool(self.selected_ids())))
        self.table.itemSelectionChanged.connect(lambda: self.duplicate_button.setEnabled(bool(self.selected_ids())))

        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        buttons.addWidget(self.add_button)
        buttons.addWidget(self.remove_button)
        buttons.addWidget(self.duplicate_button)
        buttons.addStretch(1)
        buttons.addWidget(self.import_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(section_title("Audios"))
        layout.addWidget(self.table)
        layout.addLayout(buttons)

    # --- datos ---------------------------------------------------------------------------------

    def add(self, path, place="", start_s=0.0, duration_s=None, note="", sonometer=""):
        """Agrega una grabación. Devuelve None si el archivo ya estaba en la lista."""
        key = os.path.normcase(os.path.normpath(str(path)))
        if any(os.path.normcase(os.path.normpath(r.path)) == key for r in self.recordings):
            return None
        rec = Recording(self._next_id, str(path), place, start_s, duration_s, note, sonometer)
        self._next_id += 1
        self.recordings.append(rec)
        self._append_row(rec)
        self.changed.emit()
        return rec

    def duplicate_selected(self):
        """Copia de cada fila seleccionada, con el mismo archivo y tramo; el 2T se elige en la copia."""
        for rec_id in self.selected_ids():
            r = self.by_id(rec_id)
            rec = Recording(self._next_id, r.path, r.place, r.start_s, r.duration_s, r.note, r.sonometer, int_s=r.int_s)
            self._next_id += 1
            self.recordings.append(rec)
            self._append_row(rec)
        self.changed.emit()
        self.message.emit("Copia agregada al final de la lista: escribí su 2T en la columna 2T.")

    def import_csv(self, csv_path, folder):
        """Lee la lista. Devuelve (agregadas, ya estaban, nombres que no están en la carpeta, filas con errores)."""
        for encoding in ("utf-8-sig", "latin-1"):
            try:
                with open(csv_path, newline="", encoding=encoding) as f:
                    text = f.read()
                break
            except UnicodeDecodeError:
                continue
        first = text.splitlines()[0] if text else ""
        reader = csv.DictReader(text.splitlines(), delimiter=";" if first.count(";") > first.count(",") else ",")
        if "archivo" not in (reader.fieldnames or []):
            raise ValueError("el CSV no tiene la columna «archivo»")
        added, repeated, missing, bad = [], [], [], []
        for row in reader:
            name = (row.get("archivo") or "").strip()
            if not name:
                continue
            path = Path(folder) / name
            if not path.is_file():
                missing.append(name)
                continue
            try:
                start = parse_number(row["inicio_s"]) if (row.get("inicio_s") or "").strip() else 0.0
                duration = parse_number(row["duracion_s"]) if (row.get("duracion_s") or "").strip() else None
            except ValueError:
                bad.append(name)
                continue
            rec = self.add(path, (row.get("lugar") or "").strip(), start, duration, (row.get("nota") or "").strip(),
                           (row.get("sonometro") or "").strip())
            (added if rec else repeated).append(name)
        return added, repeated, missing, bad

    def replace_all(self, records, next_id):
        """Reemplaza la lista por `records` (objetos Recording), por ejemplo al abrir una sesión."""
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self.table.blockSignals(False)
        self.recordings = []
        self._next_id = next_id
        for rec in records:
            self.recordings.append(rec)
            self._append_row(rec)
        self.changed.emit()

    def by_id(self, rec_id):
        return next((r for r in self.recordings if r.id == rec_id), None)

    def selected_ids(self):
        rows = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
        return [self.recordings[row].id for row in rows if row < len(self.recordings)]

    def remove_selected(self):
        ids = self.selected_ids()
        if not ids:
            return
        for row in sorted({i.row() for i in self.table.selectionModel().selectedRows()}, reverse=True):
            self.table.removeRow(row)
            del self.recordings[row]
        self.removed.emit(ids)
        self.changed.emit()

    def set_state(self, rec_id, state, detail=""):
        rec = self.by_id(rec_id)
        if rec is None:
            return
        rec.state, rec.detail = state, detail
        self._show_state(self.recordings.index(rec))

    # --- tabla ---------------------------------------------------------------------------------

    def _append_row(self, rec):
        row = self.table.rowCount()
        self.table.blockSignals(True)
        self.table.insertRow(row)
        file_item = QTableWidgetItem(rec.name)
        file_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        tip = rec.path
        if rec.sonometer:
            tip += f"\nSonómetro: {rec.sonometer}"
        if rec.note:
            tip += f"\nNota: {rec.note}"
        file_item.setToolTip(tip)
        self.table.setItem(row, COL_FILE, file_item)
        self.table.setItem(row, COL_PLACE, QTableWidgetItem(rec.place))
        for col, text in ((COL_START, fmt_input(rec.start_s)), (COL_DURATION, self._duration_text(rec.duration_s)),
                          (COL_INT, self._duration_text(rec.int_s))):
            item = QTableWidgetItem(text)
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, col, item)
        state_item = QTableWidgetItem(rec.state)
        state_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self.table.setItem(row, COL_STATE, state_item)
        self.table.blockSignals(False)
        self._show_state(row)

    @staticmethod
    def _duration_text(duration):
        return NO_DURATION if duration is None else fmt_input(duration)

    def _show_state(self, row):
        rec = self.recordings[row]
        item = self.table.item(row, COL_STATE)
        self.table.blockSignals(True)
        item.setText(rec.state)
        item.setToolTip(rec.detail)
        color = {STATE_ERROR: theme.ERROR, STATE_DONE: theme.TEXT, STATE_RUNNING: theme.ACCENT}.get(rec.state, theme.TEXT_2)
        item.setForeground(QColor(color))
        self.table.blockSignals(False)

    def _item_changed(self, item):
        row, col = item.row(), item.column()
        rec = self.recordings[row]
        if col == COL_PLACE:
            rec.place = item.text().strip()
            self.place_edited.emit(rec.id, rec.place)
            return
        text = item.text().strip()
        self.table.blockSignals(True)
        try:
            if col == COL_START:
                value = parse_number(text) if text else 0.0
                if value < 0:
                    raise ValueError(text)
                changed = value != rec.start_s
                rec.start_s = value
                item.setText(fmt_input(value))
            elif col == COL_DURATION:
                value = None if text in ("", NO_DURATION, "-") else parse_number(text)
                if value is not None and value <= 0:
                    raise ValueError(text)
                changed = value != rec.duration_s
                rec.duration_s = value
                item.setText(self._duration_text(value))
            elif col == COL_INT:
                value = None if text in ("", NO_DURATION, "-") else parse_number(text)
                if value is not None and value <= 0:
                    raise ValueError(text)
                changed = value != rec.int_s
                rec.int_s = value
                item.setText(self._duration_text(value))
                self.table.item(row, COL_FILE).setText(rec.name)
            else:
                return
        except ValueError:
            if col == COL_INT:
                item.setText(self._duration_text(rec.int_s))
                self.message.emit("2T: escribí los segundos con un número mayor que 0, o dejalo vacío para usar el de los parámetros.")
            elif col == COL_START:
                item.setText(fmt_input(rec.start_s))
                self.message.emit("Inicio: escribí los segundos con un número mayor o igual a 0, por ejemplo 12,5.")
            else:
                item.setText(self._duration_text(rec.duration_s))
                self.message.emit("Duración: escribí los segundos con un número mayor que 0, o dejala vacía para llegar al final del archivo.")
            changed = False
        finally:
            self.table.blockSignals(False)
        if changed and rec.state in (STATE_DONE, STATE_ERROR, STATE_CANCELLED):
            self.set_state(rec.id, STATE_PENDING, "El tramo cambió desde el último análisis.")


class CalibrationPanel(QWidget):
    """Tono del calibrador en un archivo con los dos canales, o en dos archivos."""

    calibration_changed = pyqtSignal(object)
    file_requested = pyqtSignal(str)  # "L" o "R"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.calibration = None
        self._worker = None

        self.state_label = label("Sin calibrar, niveles en dBFS", "strong")
        self.state_label.setWordWrap(True)
        self.detail_label = label("", "secondary")
        self.detail_label.setWordWrap(True)
        self.detail_label.setVisible(False)

        self.mode = Segmented((("one", "Un archivo"), ("two", "Dos archivos")))
        self.mode.setToolTip("Un archivo con el tono en los dos canales, o dos archivos: L en el canal 0 del primero y R en el canal 1 del segundo")
        self.mode.changed.connect(self._mode_changed)

        self.file_l = QLineEdit()
        self.file_l.setReadOnly(True)
        self.file_l.setPlaceholderText("Sin elegir")
        self.file_r = QLineEdit()
        self.file_r.setReadOnly(True)
        self.file_r.setPlaceholderText("Sin elegir")
        self.path_l, self.path_r = "", ""
        self.choose_l = QPushButton("Elegir…")
        self.choose_l.clicked.connect(lambda: self.file_requested.emit("L"))
        self.choose_r = QPushButton("Elegir…")
        self.choose_r.clicked.connect(lambda: self.file_requested.emit("R"))
        self.label_l = label("Tono")
        self.label_r = label("Tono R")

        self.level = NumberEdit(94.0, width=64)
        self.level.setToolTip("Nivel del calibrador en dB re 20 µPa, a 1 kHz")
        self.measure_button = QPushButton("Medir")
        self.measure_button.setToolTip("Medir el tono en los archivos elegidos")
        self.measure_button.clicked.connect(self.measure)
        self.clear_button = QPushButton("Quitar")
        self.clear_button.setToolTip("Volver a niveles sin calibrar")
        self.clear_button.clicked.connect(self.clear)
        self.clear_button.setEnabled(False)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(1, 1)
        grid.addWidget(label("Archivos"), 0, 0)
        grid.addWidget(self.mode, 0, 1, 1, 2)
        grid.addWidget(self.label_l, 1, 0)
        grid.addWidget(self.file_l, 1, 1)
        grid.addWidget(self.choose_l, 1, 2)
        grid.addWidget(self.label_r, 2, 0)
        grid.addWidget(self.file_r, 2, 1)
        grid.addWidget(self.choose_r, 2, 2)
        grid.addWidget(label("Nivel [dB]"), 3, 0)
        level_row = QHBoxLayout()
        level_row.setSpacing(4)
        level_row.addWidget(self.level)
        level_row.addStretch(1)
        level_row.addWidget(self.measure_button)
        level_row.addWidget(self.clear_button)
        grid.addLayout(level_row, 3, 1, 1, 2)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(section_title("Calibración"))
        layout.addWidget(self.state_label)
        layout.addWidget(self.detail_label)
        layout.addLayout(grid)
        self._mode_changed("one")
        self._update_buttons()

    def _mode_changed(self, mode):
        two = mode == "two"
        self.label_l.setText("Tono L" if two else "Tono")
        for w in (self.label_r, self.file_r, self.choose_r):
            w.setVisible(two)
        self._update_buttons()

    def _update_buttons(self):
        ready = bool(self.path_l) and (self.mode.value() == "one" or bool(self.path_r))
        self.measure_button.setEnabled(ready and self._worker is None)

    def set_file(self, which, path):
        """Asigna el archivo del tono y lo mide si ya está todo elegido."""
        if which == "L":
            self.path_l = str(path)
            self.file_l.setText(Path(path).name if path else "")
            self.file_l.setToolTip(str(path))
        else:
            self.path_r = str(path)
            self.file_r.setText(Path(path).name if path else "")
            self.file_r.setToolTip(str(path))
        self._update_buttons()
        if self.measure_button.isEnabled():
            self.measure()

    def measure(self):
        try:
            level = self.level.value()
            if not 40 <= level <= 170:
                raise ValueError
        except ValueError:
            self.level.set_error(True, "Escribí el nivel del calibrador en dB, por ejemplo 94.")
            self._show_error("Revisá el nivel del calibrador: tiene que ser un número en dB, por ejemplo 94.")
            return
        if self._worker is not None:
            return
        self.state_label.setText("Midiendo el tono…")
        self.state_label.setObjectName("strong")
        self._repolish(self.state_label)
        self.detail_label.setVisible(False)
        path_r = self.path_r if self.mode.value() == "two" else ""
        self._worker = CalibrationWorker(self.path_l, path_r, level, self)
        self._worker.done.connect(self._measured)
        self._worker.failed.connect(self._failed)
        self._worker.finished.connect(self._worker_finished)
        self._update_buttons()
        self._worker.start()

    def _worker_finished(self):
        self._worker.deleteLater()
        self._worker = None
        self._update_buttons()

    @staticmethod
    def _repolish(w):
        w.style().unpolish(w)
        w.style().polish(w)

    @staticmethod
    def tone_dbfs(calibration, ear):
        """Nivel del tono en el WAV, en dBFS (valor eficaz respecto de 1), a partir de la sensibilidad medida."""
        p = P_REF * 10 ** (calibration.level_db / 20)
        return 20 * math.log10(p / calibration.sens(ear))

    def _measured(self, calibration):
        self.calibration = calibration
        l_db, r_db = self.tone_dbfs(calibration, "L"), self.tone_dbfs(calibration, "R")
        self.state_label.setText(f"L {fmt_number(l_db, 2)} dBFS · R {fmt_number(r_db, 2)} dBFS")
        self.detail_label.setText(f"Tono de {fmt_compact(calibration.level_db, 1)} dB. Los niveles salen en dB re 20 µPa.")
        self.detail_label.setVisible(True)
        self.state_label.setToolTip(f"Sensibilidad: L {calibration.sens_l:.5g} Pa, R {calibration.sens_r:.5g} Pa por unidad del WAV".replace(".", ","))
        self.clear_button.setEnabled(True)
        self.calibration_changed.emit(calibration)

    def show_calibration(self, calibration):
        """Muestra una calibración ya medida (por ejemplo al abrir una sesión) o, con None, la deja sin calibrar."""
        self._measured(calibration) if calibration is not None else self.clear()

    def _failed(self, message):
        self.calibration = None
        self._show_error(message)
        self.calibration_changed.emit(None)

    def _show_error(self, message):
        self.state_label.setText("Sin calibrar, niveles en dBFS")
        self.detail_label.setText(message)
        self.detail_label.setObjectName("errorText")
        self._repolish(self.detail_label)
        self.detail_label.setVisible(True)

    def clear(self):
        self.calibration = None
        self.state_label.setText("Sin calibrar, niveles en dBFS")
        self.state_label.setToolTip("")
        self.detail_label.setObjectName("secondary")
        self._repolish(self.detail_label)
        self.detail_label.setVisible(False)
        self.clear_button.setEnabled(False)
        self.calibration_changed.emit(None)

    def wait(self):
        if self._worker is not None:
            self._worker.wait(30000)

    def state(self):
        return dict(mode=self.mode.value(), path_l=self.path_l, path_r=self.path_r, level=self.level.text())

    def restore(self, state):
        """Vuelve a poner los archivos y el nivel, sin medir: el estado sigue sin calibrar hasta presionar Medir."""
        self.mode.set_value(state.get("mode") or "one")
        self._mode_changed(self.mode.value())
        if state.get("level"):
            self.level.setText(str(state["level"]))
        for which, key, edit in (("L", "path_l", self.file_l), ("R", "path_r", self.file_r)):
            path = state.get(key) or ""
            if which == "L":
                self.path_l = path
            else:
                self.path_r = path
            edit.setText(Path(path).name if path else "")
            edit.setToolTip(path)
        self._update_buttons()


class ParametersPanel(QWidget):
    """Parámetros de cálculo. Lee y valida todo en `read_config`."""

    def __init__(self, parent=None):
        super().__init__(parent)
        d = AnalysisConfig()
        self.defaults = d

        self.int_s = NumberEdit(d.int_s)
        self.int_s.setToolTip("Duración de la ventana de integración de la ACF")
        self.step_s = NumberEdit(d.step_s)
        self.step_s.setToolTip("Desplazamiento entre ventanas de la ACF")
        self.tmax_ms = NumberEdit(d.tmax_s * 1000)
        self.tmax_ms.setToolTip("Retardo máximo de la ACF. La regresión de τe usa hasta 200 ms.")
        self.iacf_int_s = NumberEdit(d.int_s)
        self.iacf_int_s.setToolTip("Duración de la ventana de integración de la IACF")
        self.iacf_step_s = NumberEdit(d.step_s)
        self.iacf_step_s.setToolTip("Desplazamiento entre ventanas de la IACF")
        self.iacf_same = QCheckBox("Igual que ACF")
        self.iacf_same.setChecked(True)
        self.iacf_same.toggled.connect(self._iacf_toggled)
        self.int_s.textChanged.connect(self._mirror_iacf)
        self.step_s.textChanged.connect(self._mirror_iacf)

        self.weight_a = QCheckBox("A")
        self.weight_a.setChecked("A" in d.weightings)
        self.weight_c = QCheckBox("C")
        self.weight_c.setChecked("C" in d.weightings)
        self.weight_z = QCheckBox("Z")
        self.weight_z.setChecked("Z" in d.weightings)
        self.eq_dpa = QCheckBox("FIR de los DPA 4060")
        self.eq_dpa.setChecked(d.eq_dpa)
        self.eq_dpa.setToolTip("Filtro de fase mínima promedio de los dos micrófonos. Vale 0 dB en 1 kHz, así que no mueve la calibración.")
        self.r_min = NumberEdit(d.r_min)
        self.r_min.setToolTip("R mínimo para contar una regresión de τe como buena (Sato y Wu 2011)")
        self.taue_paper = QCheckBox("Descartar picos bajo φ1 − 5 dB (Δτ ≥ 20 ms)")
        self.taue_paper.setChecked(d.taue_paper_filter)
        self.taue_paper.setToolTip("Regla de Sato y Wu (2011, p. 435, paso 3): con Δτ de 20 a 50 ms entran siempre los tres primeros "
                                   "picos y los siguientes sólo si superan la amplitud en τ1 menos 5 dB. calculatetaue.m no la aplica: "
                                   "destildado es el método validado contra MATLAB.")
        self.taue_first = QCheckBox("Tomar el primer Δτ")
        self.taue_first.setChecked(d.taue_first_window)
        self.taue_first.setToolTip("Sólo cambia el método de Sato y Wu. Sin tildar, la regresión omite el intervalo de 0 a Δτ, como Sato "
                                   "(2011, p. 434). Tildado, entra también el origen (τ = 0, 0 dB), como en la regla de 0 a −5 dB de "
                                   "Ando (1998) y Soeta (2015). Tildado deja de ser el método validado contra MATLAB.")

        self.mintau1_ms = NumberEdit(d.mintau1_s * 1000)
        self.mintau1_ms.setToolTip("Comienzo de la búsqueda del primer pico mayor. Se busca además después del primer cruce por cero.")
        self.maxtau1_ms = NumberEdit(d.maxtau1_s * 1000)
        self.maxtau1_ms.setToolTip("Fin de la búsqueda del primer pico mayor")
        self.wphi_level = NumberEdit(d.wphi_level)
        self.wphi_level.setToolTip("Nivel de φ al que se mide Wφ(0). Por defecto 0,5.")

        matrix = QGridLayout()
        matrix.setContentsMargins(0, 0, 0, 0)
        matrix.setHorizontalSpacing(6)
        matrix.setVerticalSpacing(4)
        matrix.setColumnMinimumWidth(0, 36)
        for col in (1, 2, 3):
            matrix.setColumnStretch(col, 1)
        for col, text in ((1, "2T [s]"), (2, "Paso [s]"), (3, "τmax [ms]")):
            head = label(text, "colHead")
            head.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            matrix.addWidget(head, 0, col)
        matrix.addWidget(label("ACF"), 1, 0)
        matrix.addWidget(self.int_s, 1, 1)
        matrix.addWidget(self.step_s, 1, 2)
        matrix.addWidget(self.tmax_ms, 1, 3)
        matrix.addWidget(label("IACF"), 2, 0)
        matrix.addWidget(self.iacf_int_s, 2, 1)
        matrix.addWidget(self.iacf_step_s, 2, 2)
        matrix.addWidget(self.iacf_same, 2, 3)

        weights = QHBoxLayout()
        weights.setSpacing(16)
        weights.addWidget(self.weight_a)
        weights.addWidget(self.weight_c)
        weights.addWidget(self.weight_z)
        weights.addStretch(1)

        form = QGridLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(4)
        form.setColumnStretch(1, 1)
        form.setColumnMinimumWidth(0, 84)
        form.addWidget(label("Ponderación"), 0, 0)
        form.addLayout(weights, 0, 1)
        form.addWidget(label("EQ"), 1, 0)
        form.addWidget(self.eq_dpa, 1, 1)
        form.addWidget(label("Rmín"), 3, 0)
        r_row = QHBoxLayout()
        self.r_min.setFixedWidth(64)
        r_row.addWidget(self.r_min)
        r_row.addStretch(1)
        form.addLayout(r_row, 3, 1)
        form.addWidget(label("τe Sato"), 4, 0)
        form.addWidget(self.taue_first, 4, 1)
        form.addWidget(self.taue_paper, 5, 1)

        self.advanced_toggle = QToolButton()
        self.advanced_toggle.setObjectName("disclosure")
        self.advanced_toggle.setText("Avanzado")
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.advanced_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.advanced_toggle.toggled.connect(self._toggle_advanced)
        self.reset_button = QPushButton("Valores por defecto")
        self.reset_button.setToolTip("Volver a los valores de AnalysisConfig: 2T = 2 s, paso = 0,1 s (Ando 1998, Hermida 2019)")
        self.reset_button.clicked.connect(self.reset)

        self.advanced = QWidget()
        adv = QGridLayout(self.advanced)
        adv.setContentsMargins(0, 0, 0, 0)
        adv.setHorizontalSpacing(8)
        adv.setVerticalSpacing(4)
        adv.setColumnStretch(1, 1)
        adv.setColumnMinimumWidth(0, 84)
        for row, (text, widget) in enumerate((("τ1 mín [ms]", self.mintau1_ms), ("τ1 máx [ms]", self.maxtau1_ms),
                                              ("Nivel de Wφ(0)", self.wphi_level))):
            widget.setFixedWidth(64)
            adv.addWidget(label(text), row, 0)
            box = QHBoxLayout()
            box.addWidget(widget)
            box.addStretch(1)
            adv.addLayout(box, row, 1)
        adv_reset = QHBoxLayout()
        adv_reset.addStretch(1)
        adv_reset.addWidget(self.reset_button)
        adv.addLayout(adv_reset, 4, 0, 1, 2)
        self.advanced.setVisible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(section_title("Parámetros"))
        layout.addLayout(matrix)
        layout.addLayout(form)
        layout.addWidget(self.advanced_toggle, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.advanced)
        self._iacf_toggled(True)

    # --- comportamiento ------------------------------------------------------------------------

    def _toggle_advanced(self, show):
        self.advanced.setVisible(show)
        self.advanced_toggle.setArrowType(Qt.ArrowType.DownArrow if show else Qt.ArrowType.RightArrow)

    def _iacf_toggled(self, same):
        self.iacf_int_s.setEnabled(not same)
        self.iacf_step_s.setEnabled(not same)
        self._mirror_iacf()

    def _mirror_iacf(self):
        if self.iacf_same.isChecked():
            self.iacf_int_s.setText(self.int_s.text())
            self.iacf_step_s.setText(self.step_s.text())

    def reset(self):
        d = self.defaults
        self.int_s.set_value(d.int_s)
        self.step_s.set_value(d.step_s)
        self.tmax_ms.set_value(d.tmax_s * 1000)
        self.iacf_same.setChecked(True)
        self.weight_a.setChecked("A" in d.weightings)
        self.weight_c.setChecked("C" in d.weightings)
        self.weight_z.setChecked("Z" in d.weightings)
        self.eq_dpa.setChecked(d.eq_dpa)
        self.r_min.set_value(d.r_min)
        self.taue_first.setChecked(d.taue_first_window)
        self.taue_paper.setChecked(d.taue_paper_filter)
        self.mintau1_ms.set_value(d.mintau1_s * 1000)
        self.maxtau1_ms.set_value(d.maxtau1_s * 1000)
        self.wphi_level.set_value(d.wphi_level)

    def read_config(self):
        """Devuelve (config, errores, avisos). Con errores, config es None y los campos quedan marcados."""
        errors, hints = [], []
        fields = (self.int_s, self.step_s, self.tmax_ms, self.iacf_int_s, self.iacf_step_s, self.r_min, self.mintau1_ms,
                  self.maxtau1_ms, self.wphi_level)
        for f in fields:
            f.set_error(False)

        def number(field, name):
            try:
                return field.value()
            except ValueError:
                message = f"{name}: «{field.text().strip()}» no es un número." if field.text().strip() else f"{name}: falta el valor."
                field.set_error(True, message)
                errors.append(message)
                return None

        def check(field, ok, message):
            if not ok:
                field.set_error(True, message)
                errors.append(message)

        int_s = number(self.int_s, "2T de ACF")
        step_s = number(self.step_s, "Paso de ACF")
        tmax_ms = number(self.tmax_ms, "τmax")
        same = self.iacf_same.isChecked()
        iacf_int = None if same else number(self.iacf_int_s, "2T de IACF")
        iacf_step = None if same else number(self.iacf_step_s, "Paso de IACF")
        r_min = number(self.r_min, "Rmín")
        min_t1 = number(self.mintau1_ms, "τ1 mín")
        max_t1 = number(self.maxtau1_ms, "τ1 máx")
        level = number(self.wphi_level, "Nivel de Wφ(0)")

        if int_s is not None:
            check(self.int_s, int_s > 0, "2T de ACF tiene que ser mayor que 0.")
        if step_s is not None:
            check(self.step_s, step_s >= 0.001, "Paso de ACF tiene que ser de al menos 0,001 s.")
        if tmax_ms is not None:
            check(self.tmax_ms, tmax_ms > 0, "τmax tiene que ser mayor que 0.")
            if 0 < tmax_ms < 200:
                hints.append("Con τmax menor que 200 ms, la regresión de τe usa menos puntos.")
            if int_s is not None and int_s > 0 and tmax_ms > 0:
                check(self.tmax_ms, tmax_ms / 1000 < int_s, "τmax tiene que ser menor que 2T: la ACF de una ventana no tiene retardos más largos que la ventana.")
        if iacf_int is not None:
            check(self.iacf_int_s, iacf_int > 0, "2T de IACF tiene que ser mayor que 0.")
        if iacf_step is not None:
            check(self.iacf_step_s, iacf_step >= 0.001, "Paso de IACF tiene que ser de al menos 0,001 s.")
        if r_min is not None:
            check(self.r_min, 0 <= r_min <= 1, "Rmín tiene que estar entre 0 y 1.")
        if min_t1 is not None:
            check(self.mintau1_ms, min_t1 >= 0, "τ1 mín no puede ser negativo.")
        if max_t1 is not None:
            check(self.maxtau1_ms, max_t1 > 0, "τ1 máx tiene que ser mayor que 0.")
        if min_t1 is not None and max_t1 is not None and min_t1 >= max_t1:
            check(self.mintau1_ms, False, "τ1 mín tiene que ser menor que τ1 máx.")
        if max_t1 is not None and tmax_ms is not None and max_t1 > tmax_ms > 0:
            check(self.maxtau1_ms, False, "τ1 máx no puede superar τmax.")
        if level is not None:
            check(self.wphi_level, 0 < level < 1, "El nivel de Wφ(0) tiene que estar entre 0 y 1.")
        weightings = tuple(w for w, box in (("A", self.weight_a), ("C", self.weight_c), ("Z", self.weight_z)) if box.isChecked())
        if not weightings:
            errors.append("Elegí al menos una ponderación: A, C o Z.")
        if errors:
            if any(f.property("error") for f in (self.mintau1_ms, self.maxtau1_ms, self.wphi_level)):
                self.advanced_toggle.setChecked(True)
            return None, errors, hints
        config = AnalysisConfig(int_s=int_s, step_s=step_s, tmax_s=tmax_ms / 1000, iacf_int_s=iacf_int, iacf_step_s=iacf_step,
                                weightings=weightings, mintau1_s=min_t1 / 1000, maxtau1_s=max_t1 / 1000, wphi_level=level,
                                eq_dpa=self.eq_dpa.isChecked(), r_min=r_min,
                                taue_first_window=self.taue_first.isChecked(), taue_paper_filter=self.taue_paper.isChecked())
        return config, [], hints

    # --- memoria entre sesiones ----------------------------------------------------------------

    def state(self):
        return dict(int_s=self.int_s.text(), step_s=self.step_s.text(), tmax_ms=self.tmax_ms.text(), iacf_same=self.iacf_same.isChecked(),
                    iacf_int_s=self.iacf_int_s.text(), iacf_step_s=self.iacf_step_s.text(), a=self.weight_a.isChecked(),
                    c=self.weight_c.isChecked(), z=self.weight_z.isChecked(), eq=self.eq_dpa.isChecked(), taue_first=self.taue_first.isChecked(), taue_paper=self.taue_paper.isChecked(), r_min=self.r_min.text(),
                    mintau1=self.mintau1_ms.text(), maxtau1=self.maxtau1_ms.text(), wphi=self.wphi_level.text(), advanced=self.advanced_toggle.isChecked())

    def restore(self, s):
        for key, edit in (("int_s", self.int_s), ("step_s", self.step_s), ("tmax_ms", self.tmax_ms), ("iacf_int_s", self.iacf_int_s),
                          ("iacf_step_s", self.iacf_step_s), ("r_min", self.r_min), ("mintau1", self.mintau1_ms),
                          ("maxtau1", self.maxtau1_ms), ("wphi", self.wphi_level)):
            if s.get(key):
                edit.setText(str(s[key]))
        self.iacf_same.setChecked(bool(s.get("iacf_same", True)))
        self.weight_a.setChecked(bool(s.get("a", True)))
        self.weight_c.setChecked(bool(s.get("c", False)))
        self.weight_z.setChecked(bool(s.get("z", False)))
        self.eq_dpa.setChecked(bool(s.get("eq", False)))
        self.taue_first.setChecked(bool(s.get("taue_first", False)))
        self.taue_paper.setChecked(bool(s.get("taue_paper", True)))
        self.advanced_toggle.setChecked(bool(s.get("advanced", False)))

