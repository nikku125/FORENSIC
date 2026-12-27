"""Entrypoint for FORENSIC — All-in-One Digital Forensics and Data Recovery Tool."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from backend.core.config import APP_NAME, APP_TITLE
from backend.database.db_manager import DatabaseManager
from frontend.components.splash_screen import ForensicSplashScreen
from frontend.main_window import MainWindow
from frontend.theme.stylesheet import DARK_STYLESHEET

APP_ICON_PATH = Path(__file__).resolve().parent / "frontend" / "assets" / "forensic_logo.ico"


def main() -> int:
    # Set explicit Windows AppUserModelID so the taskbar displays our custom icon instead of Python's.
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("forensic.desktop.suite.v1")
    except Exception:  # noqa: BLE001
        pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_TITLE)
    if APP_ICON_PATH.exists():
        app.setWindowIcon(QIcon(str(APP_ICON_PATH)))
    app.setStyleSheet(DARK_STYLESHEET)

    splash = ForensicSplashScreen()
    splash.show()
    app.processEvents()

    # Initialize local SQLite schema safely (no disk scanning or destructive operations).
    db = DatabaseManager()
    db.initialize_schema()

    window = MainWindow()

    def _show_main() -> None:
        window.show()
        splash.finish(window)

    splash.run_startup_sequence(_show_main)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
