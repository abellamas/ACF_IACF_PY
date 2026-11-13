"""Entrada de la aplicación: python -m acfiacf.app"""
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from . import theme
from .main_window import MainWindow
from .plots import setup_pyqtgraph


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setOrganizationName("UNTREF")
    app.setApplicationName("ACF_IACF")
    app.setApplicationDisplayName("ACF / IACF")
    theme.apply(app)
    from .widgets import WrappedToolTips
    app._tooltips = WrappedToolTips(app)  # se guarda para que no lo borre el recolector
    app.installEventFilter(app._tooltips)
    setup_pyqtgraph()
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
