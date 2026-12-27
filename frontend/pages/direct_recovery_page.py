"""Page 4: Direct Data Recovery — real device selector with clean empty file table."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from backend.device_monitor import DeviceScanWorker
from backend.disk_detector import StorageDevice
from backend.exceptions import SafetyViolationError
from backend.safety_validator import validate_destination_not_on_source
from frontend.components.widgets import CardFrame, InfoBanner, PageHeader
from utils.logger import get_logger

logger = get_logger("ui.direct_recovery")


class DirectRecoveryPage(QWidget):
    """Recovery UI with real connected storage device selection and safety validation."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._devices: list[StorageDevice] = []
        self._scan_worker: DeviceScanWorker | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 24)
        root.setSpacing(14)

        root.addWidget(
            PageHeader(
                "Direct Data Recovery",
                "Select a connected storage device and a separate recovery destination.",
            )
        )
        root.addWidget(
            InfoBanner(
                "Separate Physical Drive Required",
                "Recovered files must always be written to a separate physical storage device.",
                kind="warning",
            )
        )

        filter_card = CardFrame(padding=12)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.source_combo = QComboBox()
        self.source_combo.setMinimumWidth(260)
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setObjectName("SecondaryButton")
        self.refresh_btn.clicked.connect(self.refresh_devices)

        self.status_filter = QComboBox()
        self.status_filter.addItems(["All Files", "Deleted Only", "Existing Only"])
        self.type_filter = QComboBox()
        self.type_filter.addItems(["All Types", "Document", "Image", "Archive", "Log/Data", "Database", "Media"])
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search filename or path...")

        toolbar.addWidget(QLabel("Source:"))
        toolbar.addWidget(self.source_combo)
        toolbar.addWidget(self.refresh_btn)
        toolbar.addWidget(self.status_filter)
        toolbar.addWidget(self.type_filter)
        toolbar.addWidget(self.search_input, 1)
        filter_card.body_layout.addLayout(toolbar)
        root.addWidget(filter_card)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Select", "File Name", "Type", "Size", "Status", "Recovery Chance"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 60)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        splitter.addWidget(self.table)

        preview_card = CardFrame(padding=14)
        p_title = QLabel("File Preview")
        p_title.setObjectName("SectionTitle")
        self.preview_meta = QLabel("No scan results loaded.")
        self.preview_meta.setObjectName("MutedLabel")
        self.preview_meta.setWordWrap(True)
        self.preview_text = QPlainTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setPlaceholderText("Select a scanned file to preview its content.")
        self.preview_text.setStyleSheet('font-family: "Consolas", monospace; font-size: 12px;')
        preview_card.body_layout.addWidget(p_title)
        preview_card.body_layout.addWidget(self.preview_meta)
        preview_card.body_layout.addWidget(self.preview_text, 1)
        splitter.addWidget(preview_card)
        splitter.setSizes([660, 360])
        root.addWidget(splitter, 1)

        dest_card = CardFrame(padding=12)
        d_row = QHBoxLayout()
        d_row.setSpacing(10)
        d_row.addWidget(QLabel("Recovery Destination (Separate Drive):"))
        self.dest_input = QLineEdit()
        self.dest_input.setPlaceholderText("Select destination folder on a separate physical drive...")
        browse_btn = QPushButton("Browse...")
        browse_btn.setObjectName("SecondaryButton")
        browse_btn.clicked.connect(self._browse_dest)
        recover_btn = QPushButton("Validate Destination")
        recover_btn.setObjectName("PrimaryButton")
        recover_btn.clicked.connect(self._on_validate_destination)
        d_row.addWidget(self.dest_input, 1)
        d_row.addWidget(browse_btn)
        d_row.addWidget(recover_btn)
        dest_card.body_layout.addLayout(d_row)
        root.addWidget(dest_card)

        self.refresh_devices()

    def refresh_devices(self) -> None:
        if self._scan_worker and self._scan_worker.isRunning():
            return
        self.refresh_btn.setEnabled(False)
        self.source_combo.clear()
        self.source_combo.addItem("Detecting devices...")
        self._scan_worker = DeviceScanWorker(self)
        self._scan_worker.devices_loaded.connect(self.apply_devices)
        self._scan_worker.scan_failed.connect(self._on_scan_error)
        self._scan_worker.finished.connect(lambda: self.refresh_btn.setEnabled(True))
        self._scan_worker.start()

    def apply_devices(self, devices: list[StorageDevice]) -> None:
        self._devices = list(devices)
        self.source_combo.clear()
        if not self._devices:
            self.source_combo.addItem("No storage devices detected")
            return
        for dev in self._devices:
            label = f"PhysicalDrive{dev.physical_drive_number} — {dev.device_name} ({dev.capacity_display})"
            self.source_combo.addItem(label, dev)

    def _on_scan_error(self, message: str) -> None:
        self.source_combo.clear()
        self.source_combo.addItem("Error detecting devices")
        logger.error("DirectRecoveryPage device scan error: %s", message)

    def _browse_dest(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Recovery Destination (Separate Drive)")
        if folder:
            self.dest_input.setText(folder)

    def _on_validate_destination(self) -> None:
        dev = self.source_combo.currentData()
        dest = self.dest_input.text().strip()
        if not isinstance(dev, StorageDevice):
            QMessageBox.warning(self, "No Device Selected", "Please select a detected source storage device.")
            return
        if not dest:
            QMessageBox.warning(self, "Destination Required", "Select a recovery destination folder on a separate physical drive.")
            return
        try:
            validate_destination_not_on_source(dev, dest)
        except SafetyViolationError as exc:
            QMessageBox.critical(self, "Safety Violation", str(exc))
            return

        QMessageBox.information(
            self,
            "Destination Validated",
            f"Source: {dev.device_path} ({dev.device_name})\n"
            f"Destination: {dest}\n\n"
            "Safety check passed (separate drive).",
        )
