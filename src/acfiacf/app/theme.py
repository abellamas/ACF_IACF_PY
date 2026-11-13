"""Apariencia de la aplicación: colores, fuente, paleta de Qt y hoja de estilos. Todo lo visual se define acá."""
import tempfile
from pathlib import Path

from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import QApplication, QStyleFactory

FONT_FAMILY = "Segoe UI"
FONT_FALLBACKS = ["Segoe UI", "Noto Sans", "Helvetica Neue", "Arial"]
FONT_PT = 10
FONT_HEADER_PT = 9.5
FONT_SMALL_PT = 9

BG = "#F5F5F3"
SURFACE = "#FFFFFF"
SURFACE_ALT = "#EFEFEC"
TEXT = "#1E1E1E"
TEXT_2 = "#5F5F5F"
TEXT_DISABLED = "#9A9A97"
LINE = "#D5D5D2"
LINE_SOFT = "#E9E9E6"
ACCENT = "#2F5573"
ACCENT_DARK = "#264660"
ACCENT_DISABLED = "#AEBAC4"
SELECTION = "#D8E1E8"
WARNING = "#8A4B30"
ERROR = "#9A3324"

# Datos
CURVE = "#2B2B2B"
CURVE_2 = "#8C8C88"
EAR_L = "#2F5573"
EAR_R = "#A1563A"
FIT = "#4F7A3A"  # máximos que entran en la regresión de τe
AXIS = "#3C3C3C"
GRID_ALPHA = 0.10
HIST_FILL = "#C9C9C5"
BAND_FILL = (47, 85, 115, 26)


def base_font(point_size=FONT_PT, weight=None):
    font = QFont(FONT_FAMILY)
    font.setFamilies(FONT_FALLBACKS)
    font.setPointSizeF(point_size)
    if weight is not None:
        font.setWeight(weight)
    return font


def _assets():
    """Flechas y tilde de los controles, escritas como SVG en una carpeta temporal para poder referirlas desde la hoja de estilos."""
    folder = Path(tempfile.gettempdir()) / "acfiacf_theme"
    folder.mkdir(parents=True, exist_ok=True)
    arrow = ('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="6" viewBox="0 0 10 6">'
             '<path d="M1 1 L5 5 L9 1" fill="none" stroke="{c}" stroke-width="1.4"/></svg>')
    check = ('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12">'
             '<path d="M2.2 6.4 L5 9 L9.8 3.2" fill="none" stroke="{c}" stroke-width="1.6"/></svg>')
    files = {"arrow.svg": arrow.format(c=TEXT_2), "arrow_off.svg": arrow.format(c=TEXT_DISABLED),
             "check.svg": check.format(c=SURFACE), "check_off.svg": check.format(c=TEXT_DISABLED)}
    paths = {}
    for name, content in files.items():
        path = folder / name
        try:
            path.write_text(content, encoding="utf-8")
        except OSError:
            pass  # otra instancia lo tiene abierto: el contenido es el mismo
        paths[name.removesuffix(".svg")] = path.as_posix()
    return paths


def stylesheet():
    a = _assets()
    return f"""
    QWidget {{ color: {TEXT}; }}
    QMainWindow, QDialog {{ background: {BG}; }}
    QWidget#leftContent, QWidget#actionBar, QWidget#selectorBar {{ background: {BG}; }}
    QWidget#emptyPage, QWidget#tabPage {{ background: {SURFACE}; }}

    QToolTip {{ background: {SURFACE}; color: {TEXT}; border: 1px solid {LINE}; padding: 3px 5px; }}

    QLabel#sectionTitle {{ font-weight: 600; padding-bottom: 3px; border-bottom: 1px solid {LINE}; }}
    QLabel#secondary, QLabel#hint {{ color: {TEXT_2}; }}
    QLabel#strong {{ font-weight: 600; }}
    QLabel#blockTitle {{ font-weight: 600; font-size: {FONT_HEADER_PT}pt; }}
    QLabel#colHead {{ color: {TEXT_2}; font-size: {FONT_SMALL_PT}pt; }}
    QLabel#plotTitle {{ font-weight: 600; }}
    QLabel#caption {{ color: {TEXT_2}; font-size: {FONT_SMALL_PT}pt; }}
    QLabel#errorText {{ color: {ERROR}; }}
    QLabel#warningStrip {{ color: {WARNING}; background: {SURFACE}; border: none; border-bottom: 1px solid {LINE}; padding: 3px 8px; }}
    QLabel#emptyText {{ color: {TEXT_2}; }}
    QLabel#emptyError {{ color: {ERROR}; }}

    QLineEdit {{ background: {SURFACE}; border: 1px solid {LINE}; padding: 0 5px; min-height: 26px;
                 selection-background-color: {ACCENT}; selection-color: {SURFACE}; }}
    QLineEdit:focus {{ border-color: {ACCENT}; }}
    QLineEdit:disabled {{ background: {SURFACE_ALT}; color: {TEXT_DISABLED}; }}
    QLineEdit:read-only {{ background: {SURFACE_ALT}; color: {TEXT_2}; }}
    QLineEdit[error="true"] {{ border-color: {ERROR}; }}
    QTableWidget QLineEdit {{ min-height: 0; padding: 0 3px; border: 1px solid {ACCENT}; }}

    QPushButton {{ background: {SURFACE}; border: 1px solid {LINE}; padding: 0 10px; min-height: 26px; }}
    QPushButton:hover {{ border-color: #A8A8A4; }}
    QPushButton:pressed {{ background: {SURFACE_ALT}; }}
    QPushButton:focus {{ border-color: {ACCENT}; }}
    QPushButton:disabled {{ color: {TEXT_DISABLED}; background: {SURFACE_ALT}; }}
    QPushButton::menu-indicator {{ image: url("{a['arrow']}"); width: 10px; height: 6px;
                                   subcontrol-position: right center; subcontrol-origin: padding; right: 6px; }}
    QPushButton#menuButton {{ padding-right: 22px; }}
    QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: {SURFACE}; font-weight: 600; min-height: 28px; }}
    QPushButton#primary:hover {{ background: {ACCENT_DARK}; border-color: {ACCENT_DARK}; }}
    QPushButton#primary:pressed {{ background: {ACCENT_DARK}; }}
    QPushButton#primary:disabled {{ background: {ACCENT_DISABLED}; border-color: {ACCENT_DISABLED}; color: {SURFACE}; }}
    QPushButton#segment {{ padding: 0 9px; }}
    QPushButton#segment:checked {{ background: {ACCENT}; border-color: {ACCENT}; color: {SURFACE}; }}
    QPushButton#segment:disabled {{ background: {SURFACE_ALT}; color: {TEXT_DISABLED}; border-color: {LINE}; }}

    QToolButton#disclosure {{ border: none; background: transparent; font-weight: 600; padding: 2px 0; }}

    QComboBox {{ background: {SURFACE}; border: 1px solid {LINE}; padding: 0 22px 0 5px; min-height: 26px; }}
    QComboBox:hover {{ border-color: #A8A8A4; }}
    QComboBox:focus {{ border-color: {ACCENT}; }}
    QComboBox:disabled {{ background: {SURFACE_ALT}; color: {TEXT_DISABLED}; }}
    QComboBox::drop-down {{ border: none; width: 20px; }}
    QComboBox::down-arrow {{ image: url("{a['arrow']}"); width: 10px; height: 6px; }}
    QComboBox::down-arrow:disabled {{ image: url("{a['arrow_off']}"); }}
    QComboBox QAbstractItemView {{ background: {SURFACE}; border: 1px solid {LINE}; outline: 0;
                                   selection-background-color: {SELECTION}; selection-color: {TEXT}; }}

    QCheckBox {{ spacing: 6px; min-height: 22px; }}
    QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid #A8A8A4; background: {SURFACE}; }}
    QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
    QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url("{a['check']}"); }}
    QCheckBox::indicator:disabled {{ background: {SURFACE_ALT}; border-color: {LINE}; }}
    QCheckBox::indicator:checked:disabled {{ image: url("{a['check_off']}"); }}
    QCheckBox:disabled {{ color: {TEXT_DISABLED}; }}

    QTableWidget {{ background: {SURFACE}; border: 1px solid {LINE}; gridline-color: {LINE_SOFT}; outline: 0;
                    selection-background-color: {SELECTION}; selection-color: {TEXT}; }}
    QTableWidget::item {{ padding: 0 6px; border: none; }}
    QTableWidget::item:selected {{ background: {SELECTION}; color: {TEXT}; }}
    QHeaderView {{ background: {BG}; }}
    QHeaderView::section {{ background: {BG}; color: {TEXT}; border: none; border-right: 1px solid {LINE};
                            border-bottom: 1px solid {LINE}; padding: 3px 3px; font-weight: 600; font-size: {FONT_HEADER_PT}pt; }}
    QHeaderView::section:last {{ border-right: none; }}
    QTableCornerButton::section {{ background: {BG}; border: none; }}

    QTabWidget::pane {{ border: 1px solid {LINE}; background: {SURFACE}; top: -1px; }}
    QTabBar {{ background: transparent; }}
    QTabBar::tab {{ background: {BG}; color: {TEXT_2}; border: 1px solid {LINE}; padding: 4px 14px; min-height: 20px;
                    margin-right: -1px; }}
    QTabBar::tab:hover {{ color: {TEXT}; }}
    QTabBar::tab:selected {{ background: {SURFACE}; color: {TEXT}; font-weight: 600; border-bottom-color: {SURFACE}; }}

    QProgressBar {{ background: {SURFACE}; border: 1px solid {LINE}; max-height: 6px; min-height: 6px; }}
    QProgressBar::chunk {{ background: {ACCENT}; }}

    QSplitter::handle {{ background: {LINE}; }}
    QSplitter::handle:horizontal {{ width: 1px; }}
    QSplitter::handle:vertical {{ height: 1px; }}

    QScrollArea {{ border: none; background: {BG}; }}
    QScrollBar:vertical {{ background: {BG}; width: 11px; margin: 0; border-left: 1px solid {LINE_SOFT}; }}
    QScrollBar:horizontal {{ background: {BG}; height: 11px; margin: 0; border-top: 1px solid {LINE_SOFT}; }}
    QScrollBar::handle {{ background: #C2C2BE; min-height: 24px; min-width: 24px; }}
    QScrollBar::handle:hover {{ background: #A8A8A4; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QSlider {{ min-height: 22px; }}
    QSlider::groove:horizontal {{ background: {LINE}; height: 2px; }}
    QSlider::handle:horizontal {{ background: {ACCENT}; width: 8px; margin: -8px 0; }}
    QSlider::handle:horizontal:disabled {{ background: {ACCENT_DISABLED}; }}

    QMenuBar {{ background: {BG}; border-bottom: 1px solid {LINE}; }}
    QMenuBar::item {{ background: transparent; padding: 4px 9px; }}
    QMenuBar::item:selected {{ background: {SELECTION}; }}
    QMenu {{ background: {SURFACE}; border: 1px solid {LINE}; padding: 3px 0; }}
    QMenu::item {{ padding: 5px 24px 5px 12px; }}
    QMenu::item:selected {{ background: {SELECTION}; color: {TEXT}; }}
    QMenu::item:disabled {{ color: {TEXT_DISABLED}; }}
    QMenu::separator {{ height: 1px; background: {LINE}; margin: 3px 0; }}

    QStatusBar {{ background: {BG}; border-top: 1px solid {LINE}; min-height: 24px; }}
    QStatusBar::item {{ border: none; }}
    QStatusBar QLabel {{ color: {TEXT_2}; padding: 0 8px; }}

    QTextBrowser {{ background: {SURFACE}; border: 1px solid {LINE}; }}
    """


def apply(app: QApplication):
    app.setStyle(QStyleFactory.create("Fusion"))
    app.setFont(base_font())
    p = QPalette()
    roles = {
        QPalette.ColorRole.Window: BG,
        QPalette.ColorRole.WindowText: TEXT,
        QPalette.ColorRole.Base: SURFACE,
        QPalette.ColorRole.AlternateBase: BG,
        QPalette.ColorRole.Text: TEXT,
        QPalette.ColorRole.Button: SURFACE,
        QPalette.ColorRole.ButtonText: TEXT,
        QPalette.ColorRole.BrightText: SURFACE,
        QPalette.ColorRole.Highlight: ACCENT,
        QPalette.ColorRole.HighlightedText: SURFACE,
        QPalette.ColorRole.ToolTipBase: SURFACE,
        QPalette.ColorRole.ToolTipText: TEXT,
        QPalette.ColorRole.PlaceholderText: TEXT_DISABLED,
        QPalette.ColorRole.Link: ACCENT,
    }
    for role, color in roles.items():
        p.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor(TEXT_DISABLED))
    app.setPalette(p)
    app.setStyleSheet(stylesheet())
