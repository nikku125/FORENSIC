"""Main application window combining Sidebar, TopBar, DeviceMonitor, and 9 stacked pages."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from backend.core.config import APP_TITLE
from backend.device_monitor import DeviceMonitor
from backend.permission_manager import is_admin, restart_as_admin
from frontend.components.icons import make_icon
from frontend.components.sidebar import Sidebar
from frontend.components.widgets import StatusBadge, wrap_in_scroll_area
from frontend.pages.analyse_image_page import AnalyseImagePage
from frontend.pages.case_history_page import CaseHistoryPage
from frontend.pages.create_image_page import CreateImagePage
from frontend.pages.dashboard_page import DashboardPage
from frontend.pages.direct_recovery_page import DirectRecoveryPage
from frontend.pages.file_explorer_page import FileExplorerPage
from frontend.pages.live_analysis_page import LiveAnalysisPage
from frontend.pages.recovered_files_page import RecoveredFilesPage
from frontend.pages.reports_page import ReportsPage
from frontend.pages.settings_page import SettingsPage


class MainWindow(QMainWindow):
    """Responsive main window for FORENSIC."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        icon_path = Path(__file__).resolve().parent / "assets" / "forensic_logo.ico"
        self.setWindowIcon(QIcon(str(icon_path)) if icon_path.exists() else make_icon("shield", "#10B981", 32))
        self.resize(1360, 860)
        self.setMinimumSize(1024, 680)

        root_widget = QWidget()
        root_widget.setObjectName("MainCanvas")
        self.setCentralWidget(root_widget)

        outer_layout = QHBoxLayout(root_widget)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        # Left Sidebar
        self.sidebar = Sidebar()
        self.sidebar.page_selected.connect(self.navigate_to)
        outer_layout.addWidget(self.sidebar)

        # Right area: TopBar + Stacked pages
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar.setFixedHeight(52)
        tb_layout = QHBoxLayout(top_bar)
        tb_layout.setContentsMargins(20, 0, 20, 0)
        tb_layout.setSpacing(10)
        self.breadcrumb_lbl = QLabel("FORENSIC / Dashboard")
        self.breadcrumb_lbl.setStyleSheet("color: #94A9C9; font-size: 13px; font-weight: 600;")
        tb_layout.addWidget(self.breadcrumb_lbl)
        tb_layout.addStretch()

        manual_btn = QPushButton("Manual")
        manual_btn.setObjectName("SecondaryButton")
        manual_btn.setToolTip("Open FORENSIC User Manual (PDF)")
        manual_btn.clicked.connect(self._on_open_manual)
        tb_layout.addWidget(manual_btn)

        if is_admin():
            tb_layout.addWidget(StatusBadge("ADMINISTRATOR", "success"))
        else:
            tb_layout.addWidget(StatusBadge("STANDARD USER", "warning"))
            elevate_btn = QPushButton("Restart as Admin")
            elevate_btn.setObjectName("SecondaryButton")
            elevate_btn.clicked.connect(self._on_restart_as_admin)
            tb_layout.addWidget(elevate_btn)

        right_layout.addWidget(top_bar)

        self.stack = QStackedWidget()
        right_layout.addWidget(self.stack, 1)
        outer_layout.addWidget(right_container, 1)

        # Instantiate all 9 pages
        dashboard = DashboardPage()
        dashboard.navigate_requested.connect(self.navigate_to)
        self.create_image_page = CreateImagePage()
        self.analyse_image_page = AnalyseImagePage()
        self.live_analysis_page = LiveAnalysisPage()
        self.file_explorer_page = FileExplorerPage()
        self.direct_recovery_page = DirectRecoveryPage()
        self.create_image_page.analyse_image_requested.connect(self._open_image_in_analysis)
        self.analyse_image_page.analysis_started.connect(
            lambda mode: (
                self.live_analysis_page.start_session(mode),
                self.navigate_to("live_analysis"),
            )
        )
        self.analyse_image_page.live_progress.connect(self.live_analysis_page.update_progress)
        self.analyse_image_page.live_file_discovered.connect(self.live_analysis_page.add_discovered_file)
        self.analyse_image_page.analysis_completed.connect(self.file_explorer_page.load_analysis_results)
        self.analyse_image_page.analysis_completed.connect(
            lambda s: (
                self.live_analysis_page.load_files(s.discovered_files, label=s.scan_mode),
                self.navigate_to("live_analysis"),
            )
        )
        self.live_analysis_page.back_requested.connect(lambda: self.navigate_to("analyse_image"))
        self.live_analysis_page.cancel_requested.connect(self.analyse_image_page._on_cancel_analysis)

        self._page_titles = {
            "dashboard": "Dashboard",
            "create_image": "Create Forensic Image",
            "analyse_image": "Analyse Forensic Image",
            "live_analysis": "Live Analysis Results",
            "direct_recovery": "Direct Data Recovery",
            "file_explorer": "File Explorer & Preview",
            "recovered_files": "Recovered Files",
            "case_history": "Case History",
            "reports": "Forensic Reports",
            "settings": "Settings",
        }

        pages = {
            "dashboard": wrap_in_scroll_area(dashboard),
            "create_image": wrap_in_scroll_area(self.create_image_page),
            "analyse_image": wrap_in_scroll_area(self.analyse_image_page),
            "live_analysis": self.live_analysis_page,
            "direct_recovery": self.direct_recovery_page,
            "file_explorer": self.file_explorer_page,
            "recovered_files": wrap_in_scroll_area(RecoveredFilesPage()),
            "case_history": wrap_in_scroll_area(CaseHistoryPage()),
            "reports": wrap_in_scroll_area(ReportsPage()),
            "settings": wrap_in_scroll_area(SettingsPage()),
        }

        self._page_indices: dict[str, int] = {}
        for key, widget in pages.items():
            idx = self.stack.addWidget(widget)
            self._page_indices[key] = idx

        # Background USB / external device monitor
        self.device_monitor = DeviceMonitor(interval_ms=3500, parent=self)
        self.device_monitor.devices_changed.connect(self.create_image_page.apply_devices)
        self.device_monitor.devices_changed.connect(self.direct_recovery_page.apply_devices)
        self.device_monitor.device_connected.connect(
            lambda name: self.statusBar().showMessage(f"Storage device connected: {name}", 6000)
        )
        self.device_monitor.device_disconnected.connect(
            lambda name: self.statusBar().showMessage(f"Storage device disconnected: {name}", 6000)
        )
        self.device_monitor.start()

        self.statusBar().showMessage(
            "Ready  |  Read-Only Policy Enforced  |  Phase 2 Real Device Detection Active"
        )
        self.navigate_to("dashboard")

    def _on_restart_as_admin(self) -> None:
        reply = QMessageBox.question(
            self,
            "Restart as Administrator",
            "Administrator privileges are required to open physical drives "
            r"(\\.\PhysicalDriveN) in read-only mode."
            "\n\nRestart FORENSIC with Windows UAC elevation now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            if restart_as_admin():
                QApplication.quit()
            else:
                QMessageBox.warning(
                    self,
                    "Elevation Cancelled",
                    "Windows UAC elevation was declined or failed. Continuing in standard user mode.",
                )

    def navigate_to(self, key: str) -> None:
        idx = self._page_indices.get(key)
        if idx is None:
            return
        self.stack.setCurrentIndex(idx)
        self.sidebar.set_active(key)
        title = self._page_titles.get(key, key)
        self.breadcrumb_lbl.setText(f"FORENSIC  /  {title}")

    def _open_image_in_analysis(self, image_path: str) -> None:
        self.analyse_image_page.img_path_input.setText(image_path)
        self.navigate_to("analyse_image")

    def _on_open_manual(self) -> None:
        manual_pdf = Path(__file__).resolve().parent.parent / "FORENSIC_User_Manual.pdf"
        if manual_pdf.is_file():
            os.startfile(str(manual_pdf))
        else:
            QMessageBox.warning(
                self,
                "Manual Not Found",
                f"Could not find the user manual PDF at:\n{manual_pdf}",
            )

    def closeEvent(self, event) -> None:
        self.device_monitor.stop()
        super().closeEvent(event)
