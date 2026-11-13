"""Controles chicos que se repiten en toda la interfaz."""
import html

from PyQt6.QtCore import QEvent, QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QButtonGroup, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QToolTip,
                             QWidget)

from . import theme
from .formatting import fmt_input, parse_number


def label(text="", name=None, tooltip=None):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    if tooltip:
        w.setToolTip(tooltip)
    return w


def section_title(text):
    return label(text, "sectionTitle")


def vline():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.VLine)
    line.setFixedWidth(1)
    line.setStyleSheet(f"QFrame {{ background: {theme.LINE}; border: none; }}")
    return line


def hline():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFixedHeight(1)
    line.setStyleSheet(f"QFrame {{ background: {theme.LINE}; border: none; }}")
    return line


class NumberEdit(QLineEdit):
    """Campo numérico. Acepta coma o punto decimal y siempre muestra coma."""

    def __init__(self, value=None, width=None, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if width:
            self.setFixedWidth(width)
        self.setProperty("error", False)
        self.textEdited.connect(lambda _: self.set_error(False))
        self.editingFinished.connect(self._normalize)
        if value is not None:
            self.set_value(value)

    def set_value(self, value):
        self.setText(fmt_input(value))
        self.set_error(False)

    def value(self):
        """El número escrito. Levanta ValueError si no se entiende."""
        return parse_number(self.text())

    def _normalize(self):
        try:
            self.setText(fmt_input(self.value()))
        except ValueError:
            if self.text().strip():
                self.set_error(True)

    def set_error(self, error, message=None):
        if self.property("error") != error:
            self.setProperty("error", error)
            self.style().unpolish(self)
            self.style().polish(self)
        if message is not None or not error:
            self.setToolTip(message or "")


class Segmented(QWidget):
    """Grupo de botones excluyentes pegados, para elegir entre pocas opciones."""

    changed = pyqtSignal(str)

    def __init__(self, options, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons = {}
        for i, (key, text) in enumerate(options):
            b = QPushButton(text)
            b.setObjectName("segment")
            b.setCheckable(True)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            if i:
                b.setStyleSheet("margin-left: -1px;")
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self._group.addButton(b)
            self._buttons[key] = b
            layout.addWidget(b)
        next(iter(self._buttons.values())).setChecked(True)

    def value(self):
        for key, b in self._buttons.items():
            if b.isChecked():
                return key
        return None

    def set_value(self, key, emit=False):
        b = self._buttons.get(key)
        if b is not None and not b.isChecked():
            b.setChecked(True)
            if emit:
                self.changed.emit(key)

    def set_available(self, keys):
        for key, b in self._buttons.items():
            b.setEnabled(key in keys)

    def button(self, key):
        return self._buttons[key]


class WrappedToolTips(QObject):
    """Filtro de la aplicación: los carteles largos salen con ancho fijo y crecen hacia abajo.

    Toma el texto del widget, o de la celda o el encabezado bajo el cursor en las tablas, y si es texto plano largo lo
    muestra como texto enriquecido dentro de una tabla de ancho fijo, que Qt corta en renglones.
    """

    WIDTH = 340
    MIN_CHARS = 60

    def eventFilter(self, obj, event):
        if event.type() != QEvent.Type.ToolTip:
            return False
        text = ""
        view = obj.parent() if isinstance(obj.parent(), QAbstractItemView) and obj is obj.parent().viewport() else None
        if isinstance(view, QHeaderView):
            section = view.logicalIndexAt(event.pos())
            if section >= 0 and view.model() is not None:
                text = view.model().headerData(section, view.orientation(), Qt.ItemDataRole.ToolTipRole) or ""
        elif view is not None:
            index = view.indexAt(event.pos())
            text = index.data(Qt.ItemDataRole.ToolTipRole) if index.isValid() else ""
        elif isinstance(obj, QWidget):
            text = obj.toolTip()
        text = str(text or "")
        if len(text) < self.MIN_CHARS or text.lstrip().startswith("<"):
            return False
        body = html.escape(text).replace("\n", "<br>")
        QToolTip.showText(event.globalPos(), f"<table width={self.WIDTH}><tr><td>{body}</td></tr></table>", obj)
        return True
