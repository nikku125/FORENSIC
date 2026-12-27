"""Page 2: Create Forensic Image — connected to real Phase 3 acquisition & verification engine."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from backend.acquisition_worker import AcquisitionWorker
from backend.case_manager import CaseMetadata
from backend.device_monitor import DeviceScanWorker
from backend.disk_detector import StorageDevice
from backend.e01_image_writer import check_e01_availability
from backend.exceptions import SafetyViolationError
from backend.image_creator import AcquisitionReport, AcquisitionRequest
from backend.safety_validator import (
    HARDWARE_BLOCKER_DISCLAIMER,
    get_system_disk_warning,
    validate_destination_not_on_source,
)
from frontend.components.widgets import (
    CardFrame,
    InfoBanner,
    PageHeader,
    ProgressCard,
)
from utils.formatters import format_bytes
from utils.logger import get_logger
from utils.progress_tracker import ProgressSnapshot, format_duration

logger = get_logger("ui.create_image")


class CreateImagePage(QWidget):
    """Real storage device selection + sector-by-sector forensic imaging UI."""

    analyse_image_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._devices: list[StorageDevice] = []
        self._selected_device: StorageDevice | None = None
        self._scan_worker: DeviceScanWorker | None = None
        self._acq_worker: AcquisitionWorker | None = None
        self._last_report: AcquisitionReport | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 24)
        root.setSpacing(16)

        root.addWidget(
            PageHeader(
                "Create Forensic Image",
                "Real sector-by-sector acquisition with MD5/SHA-1/SHA-256 verification and safety validation.",
                badge_text="PHASE 3 • IMAGING ENGINE",
            )
        )
        root.addWidget(
            InfoBanner(
                "Software Read-Only Policy",
                HARDWARE_BLOCKER_DISCLAIMER,
                kind="safety",
            )
        )

        # Device Selection Card
        devices_card = CardFrame()
        header_row = QHBoxLayout()
        src_title = QLabel("1. Connected Physical Storage Devices")
        src_title.setObjectName("SectionTitle")
        self.scan_status_lbl = QLabel("Ready to scan")
        self.scan_status_lbl.setObjectName("MutedLabel")
        self.refresh_btn = QPushButton("Refresh Devices")
        self.refresh_btn.setObjectName("SecondaryButton")
        self.refresh_btn.clicked.connect(self.refresh_devices)
        header_row.addWidget(src_title)
        header_row.addStretch()
        header_row.addWidget(self.scan_status_lbl)
        header_row.addWidget(self.refresh_btn)
        devices_card.body_layout.addLayout(header_row)

        self.devices_table = QTableWidget(0, 8)
        self.devices_table.setHorizontalHeaderLabels(
            [
                "Drive",
                "Device Name",
                "Letters",
                "Capacity",
                "Bus",
                "Partition Style",
                "File System",
                "System Disk",
            ]
        )
        self.devices_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.devices_table.verticalHeader().setVisible(False)
        self.devices_table.setAlternatingRowColors(True)
        self.devices_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.devices_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.devices_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.devices_table.setMinimumHeight(165)
        self.devices_table.itemSelectionChanged.connect(self._on_device_selected)
        devices_card.body_layout.addWidget(self.devices_table)

        self.empty_label = QLabel("No physical storage devices detected. Click 'Refresh Devices' to retry.")
        self.empty_label.setObjectName("MutedLabel")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setVisible(False)
        devices_card.body_layout.addWidget(self.empty_label)

        self.details_label = QLabel("Select a storage device above to view full hardware and partition details.")
        self.details_label.setStyleSheet(
            "background-color: #0A1222; border: 1px solid #1E3050; border-radius: 6px; "
            "padding: 10px 12px; color: #C6D6EE; font-size: 12px;"
        )
        self.details_label.setWordWrap(True)
        devices_card.body_layout.addWidget(self.details_label)

        self.sys_warning_banner = InfoBanner(
            "System Disk Selected",
            "Caution: Live system disks may change during acquisition. Never save the image onto this disk.",
            kind="warning",
        )
        self.sys_warning_banner.setVisible(False)
        devices_card.body_layout.addWidget(self.sys_warning_banner)
        root.addWidget(devices_card)

        # Config Grid
        grid = QGridLayout()
        grid.setSpacing(16)

        dest_card = CardFrame()
        dest_title = QLabel("2. Destination & Optional Case Info")
        dest_title.setObjectName("SectionTitle")
        dest_card.body_layout.addWidget(dest_title)

        dest_row = QHBoxLayout()
        self.dest_input = QLineEdit()
        self.dest_input.setPlaceholderText("Select destination folder on a separate physical drive...")
        browse_btn = QPushButton("Browse...")
        browse_btn.setObjectName("SecondaryButton")
        browse_btn.clicked.connect(self._browse_destination)
        dest_row.addWidget(self.dest_input, 1)
        dest_row.addWidget(browse_btn)
        dest_card.body_layout.addLayout(dest_row)

        form = QFormLayout()
        form.setSpacing(8)
        self.filename_input = QLineEdit("evidence_image")
        self.case_input = QLineEdit()
        self.case_input.setPlaceholderText("Optional (e.g., CASE-2026-001)")
        self.evidence_input = QLineEdit()
        self.evidence_input.setPlaceholderText("Optional (e.g., EVD-001)")
        self.examiner_input = QLineEdit()
        self.examiner_input.setPlaceholderText("Optional examiner name")
        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Optional description")
        form.addRow("Image Filename:", self.filename_input)
        form.addRow("Case Number:", self.case_input)
        form.addRow("Evidence ID:", self.evidence_input)
        form.addRow("Examiner:", self.examiner_input)
        form.addRow("Description:", self.desc_input)
        dest_card.body_layout.addLayout(form)
        grid.addWidget(dest_card, 0, 0)

        options_card = CardFrame()
        fmt_title = QLabel("3. Image Format, Options & Hashing")
        fmt_title.setObjectName("SectionTitle")
        options_card.body_layout.addWidget(fmt_title)

        fmt_row = QHBoxLayout()
        self.dd_radio = QRadioButton("RAW (.dd)")
        self.dd_radio.setChecked(True)
        self.img_radio = QRadioButton("RAW (.img)")
        self.e01_radio = QRadioButton("E01 (EnCase)")
        for r in (self.dd_radio, self.img_radio, self.e01_radio):
            r.toggled.connect(self._on_format_changed)
            fmt_row.addWidget(r)
        fmt_row.addStretch()
        options_card.body_layout.addLayout(fmt_row)

        e01_status = check_e01_availability()
        self.e01_note = QLabel(e01_status.detail)
        self.e01_note.setObjectName("MutedLabel")
        self.e01_note.setWordWrap(True)
        options_card.body_layout.addWidget(self.e01_note)

        comp_form = QFormLayout()
        self.comp_combo = QComboBox()
        self.comp_combo.addItems(["Fast", "None", "Balanced", "Best"])
        comp_form.addRow("E01 Compression:", self.comp_combo)
        options_card.body_layout.addLayout(comp_form)

        self.md5_chk = QCheckBox("Calculate MD5 hash")
        self.sha1_chk = QCheckBox("Calculate SHA-1 hash")
        self.sha256_chk = QCheckBox("Calculate SHA-256 hash (Default)")
        self.sha256_chk.setChecked(True)
        self.verify_after_chk = QCheckBox("Verify image integrity after creation")
        self.verify_after_chk.setChecked(True)
        for w in (self.md5_chk, self.sha1_chk, self.sha256_chk, self.verify_after_chk):
            options_card.body_layout.addWidget(w)

        grid.addWidget(options_card, 0, 1)
        root.addLayout(grid)

        # Action Buttons
        action_row = QHBoxLayout()
        self.start_btn = QPushButton("Start Imaging")
        self.start_btn.setObjectName("PrimaryButton")
        self.start_btn.clicked.connect(self._on_start_imaging)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("DangerOutlineButton")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_imaging)

        self.open_dest_btn = QPushButton("Open Destination Folder")
        self.open_dest_btn.setObjectName("SecondaryButton")
        self.open_dest_btn.clicked.connect(self._open_destination_folder)

        action_row.addWidget(self.start_btn)
        action_row.addWidget(self.cancel_btn)
        action_row.addWidget(self.open_dest_btn)
        action_row.addStretch()
        root.addLayout(action_row)

        self.progress_card = ProgressCard("Acquisition & Verification Progress", "Idle")
        root.addWidget(self.progress_card)

        self._on_format_changed()
        root.addStretch()
        self.refresh_devices()

    def _selected_format(self) -> str:
        if self.e01_radio.isChecked():
            return "E01"
        if self.img_radio.isChecked():
            return "IMG"
        return "DD"

    def _on_format_changed(self) -> None:
        is_e01 = self.e01_radio.isChecked()
        self.comp_combo.setEnabled(is_e01)

    def refresh_devices(self) -> None:
        if self._scan_worker and self._scan_worker.isRunning():
            return
        self.refresh_btn.setEnabled(False)
        self.scan_status_lbl.setText("Detecting physical storage devices...")
        self._scan_worker = DeviceScanWorker(self)
        self._scan_worker.devices_loaded.connect(self.apply_devices)
        self._scan_worker.scan_failed.connect(self._on_scan_error)
        self._scan_worker.finished.connect(lambda: self.refresh_btn.setEnabled(True))
        self._scan_worker.start()

    def apply_devices(self, devices: list[StorageDevice]) -> None:
        prev_num = self._selected_device.physical_drive_number if self._selected_device else None
        self._devices = list(devices)
        self.devices_table.setRowCount(len(self._devices))

        if not self._devices:
            self.empty_label.setVisible(True)
            self.scan_status_lbl.setText("0 devices found")
            self._selected_device = None
            self.sys_warning_banner.setVisible(False)
            self.details_label.setText("No storage devices currently detected.")
            return

        self.empty_label.setVisible(False)
        self.scan_status_lbl.setText(f"{len(self._devices)} device(s) detected")

        row_to_select = 0
        for row, dev in enumerate(self._devices):
            if prev_num is not None and dev.physical_drive_number == prev_num:
                row_to_select = row
            self.devices_table.setItem(row, 0, QTableWidgetItem(f"PhysicalDrive{dev.physical_drive_number}"))
            self.devices_table.setItem(row, 1, QTableWidgetItem(dev.device_name))
            self.devices_table.setItem(row, 2, QTableWidgetItem(dev.drive_letters_display))
            self.devices_table.setItem(row, 3, QTableWidgetItem(dev.capacity_display))
            self.devices_table.setItem(row, 4, QTableWidgetItem(dev.connection_type))
            self.devices_table.setItem(row, 5, QTableWidgetItem(dev.partition_style))
            self.devices_table.setItem(row, 6, QTableWidgetItem(dev.file_systems_display))
            self.devices_table.setItem(row, 7, QTableWidgetItem("YES (System)" if (dev.is_system_disk or dev.is_boot_disk) else "No"))

        self.devices_table.selectRow(row_to_select)

    def _on_scan_error(self, message: str) -> None:
        self.scan_status_lbl.setText("Detection error")
        self.details_label.setText(f"Error detecting devices: {message}")
        logger.error("CreateImagePage device scan error: %s", message)

    def _on_device_selected(self) -> None:
        rows = self.devices_table.selectionModel().selectedRows()
        if not rows:
            self._selected_device = None
            self.sys_warning_banner.setVisible(False)
            return
        idx = rows[0].row()
        if not (0 <= idx < len(self._devices)):
            return
        dev = self._devices[idx]
        self._selected_device = dev

        part_lines = [
            f"P{p.partition_number}: {p.drive_letter} | {p.file_system} | Size: {p.size_display} | Used: {p.used_display} | Free: {p.free_display}"
            for p in dev.partitions
        ]
        part_summary = "\n  ".join(part_lines) if part_lines else "No partitions reported"
        self.details_label.setText(
            f"Device Path: {dev.device_path}   |   Estimated Destination Needed: {dev.capacity_display}\n"
            f"Manufacturer: {dev.manufacturer}   |   Model: {dev.model}   |   Serial: {dev.serial_number}\n"
            f"Logical Sector Size: {dev.logical_sector_size or 'Unknown'} bytes   |   Partition Style: {dev.partition_style}\n"
            f"Partitions:\n  {part_summary}"
        )
        self.sys_warning_banner.setVisible(get_system_disk_warning(dev) is not None)

    def _browse_destination(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Forensic Image Destination Folder")
        if folder:
            self.dest_input.setText(folder)

    def _open_destination_folder(self) -> None:
        dest = self.dest_input.text().strip()
        if dest and Path(dest).exists():
            os.startfile(dest)
        else:
            QMessageBox.information(self, "Folder Not Found", "Select an existing destination folder first.")

    def _on_start_imaging(self) -> None:
        if not self._selected_device:
            QMessageBox.warning(self, "No Device Selected", "Please select a physical storage device.")
            return
        dest = self.dest_input.text().strip()
        filename = self.filename_input.text().strip()
        if not dest or not filename:
            QMessageBox.warning(self, "Missing Information", "Please specify both a destination folder and image filename.")
            return

        try:
            validate_destination_not_on_source(self._selected_device, dest)
        except SafetyViolationError as exc:
            QMessageBox.critical(self, "Safety Violation", str(exc))
            return

        fmt = self._selected_format()
        warning = get_system_disk_warning(self._selected_device)
        warn_text = f"\n\nWARNING: {warning}" if warning else ""
        reply = QMessageBox.question(
            self,
            "Confirm Read-Only Acquisition",
            f"Start genuine sector-by-sector {fmt} acquisition?\n\n"
            f"Source: {self._selected_device.device_path} ({self._selected_device.device_name})\n"
            f"Size: {self._selected_device.capacity_display}\n"
            f"Destination: {dest}{warn_text}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        request = AcquisitionRequest(
            source_path=self._selected_device.device_path,
            source_label=f"{self._selected_device.device_path} ({self._selected_device.device_name})",
            source_capacity_bytes=self._selected_device.capacity_bytes or 0,
            destination_dir=dest,
            image_filename=filename,
            image_format=fmt,
            compression=self.comp_combo.currentText().lower(),
            use_md5=self.md5_chk.isChecked(),
            use_sha1=self.sha1_chk.isChecked(),
            use_sha256=self.sha256_chk.isChecked(),
            verify_after=self.verify_after_chk.isChecked(),
            case_meta=CaseMetadata(
                case_number=self.case_input.text().strip(),
                evidence_number=self.evidence_input.text().strip(),
                examiner=self.examiner_input.text().strip(),
                description=self.desc_input.text().strip(),
            ),
        )

        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress_card.set_progress(0, "Starting...", "Preparing read-only handle...")

        self._acq_worker = AcquisitionWorker(request, self)
        self._acq_worker.progress_updated.connect(self._on_progress)
        self._acq_worker.acquisition_finished.connect(self._on_finished)
        self._acq_worker.acquisition_failed.connect(self._on_failed)
        self._acq_worker.start()

    def _on_cancel_imaging(self) -> None:
        if self._acq_worker and self._acq_worker.isRunning():
            self._acq_worker.cancel()
            self.cancel_btn.setEnabled(False)
            self.progress_card.status_label.setText("Cancelling...")

    def _on_progress(self, snap: ProgressSnapshot) -> None:
        detail = (
            f"{snap.operation}  |  {format_bytes(snap.bytes_processed)} / {format_bytes(snap.total_bytes)}  |  "
            f"{snap.speed_mb_s:.2f} MB/s  |  Elapsed: {format_duration(snap.elapsed_seconds)}  |  "
            f"ETA: {format_duration(snap.eta_seconds)}  |  Read Errors: {snap.read_errors}"
        )
        pct_rounded = round(snap.percent)
        self.progress_card.set_progress(pct_rounded, f"{pct_rounded}%", detail)

    def _on_finished(self, report: AcquisitionReport) -> None:
        self._last_report = report
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

        status_text = (
            "COMPLETE & VERIFIED"
            if (report.completed and report.verification and report.verification.verified)
            else ("COMPLETE (UNVERIFIED)" if report.completed else ("CANCELLED / INCOMPLETE" if report.cancelled else "INCOMPLETE"))
        )
        self.progress_card.set_progress(
            100 if report.completed else self.progress_card.progress_bar.value(),
            status_text,
            f"Image: {report.image_path}  |  Duration: {report.duration_seconds:.1f}s  |  Read Errors: {len(report.read_errors)}",
        )

        msg = QMessageBox(self)
        msg.setWindowTitle("Acquisition Summary")
        hash_lines = "\n".join(f"  {k}: {v}" for k, v in report.acquisition_hashes.as_dict().items())
        msg.setText(
            f"Status: {status_text}\n"
            f"Image: {report.image_path}\n"
            f"Size: {format_bytes(report.image_size_bytes)}\n"
            f"Read Errors: {len(report.read_errors)}\n"
            f"Report: {report.report_txt_path}\n\n"
            f"Acquisition Hashes:\n{hash_lines}"
        )
        analyse_btn = msg.addButton("Analyse This Image", QMessageBox.ButtonRole.ActionRole)
        open_btn = msg.addButton("Open Image Location", QMessageBox.ButtonRole.ActionRole)
        msg.addButton("Close", QMessageBox.ButtonRole.AcceptRole)
        msg.exec()

        clicked = msg.clickedButton()
        if clicked == analyse_btn and report.completed:
            self.analyse_image_requested.emit(report.image_path)
        elif clicked == open_btn:
            parent = Path(report.image_path).parent
            if parent.exists():
                os.startfile(str(parent))

    def _on_failed(self, error_message: str) -> None:
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress_card.set_progress(0, "Failed", error_message)
        QMessageBox.critical(self, "Acquisition Failed", error_message)
