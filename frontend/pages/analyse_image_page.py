"""Page 3: Analyse Forensic Image — wired to real Phase 4 analysis backend."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from backend.analysis_worker import AnalysisWorker
from backend.core.config import DATA_DIR
from backend.file_classifier import classify_file
from backend.file_preview import preview_file
from backend.filesystem_analyser import (
    check_tsk_availability,
    extract_file_by_inode,
    is_system_metadata_entry,
)
from utils.safe_paths import resolve_safe_output_path
from backend.forensic_analyser import AnalysisSummary
from backend.metadata_extractor import DiscoveredFile
from backend.partition_detector import PartitionInfo
from backend.recovery_engine import RecoveryRunSummary
from backend.recovery_worker import RecoveryWorker
from frontend.components.widgets import (
    CardFrame,
    InfoBanner,
    PageHeader,
    ProgressCard,
)
from utils.formatters import format_bytes


class _InodeRecoveryWorker(QThread):
    # Use `object` so >2 GB (64-bit) file sizes never overflow Qt's 32-bit C int.
    progress = Signal(object, object)
    done = Signal(str, object, str)
    failed = Signal(str)

    def __init__(self, image_path: str, offset: int, inode: int, dest_dir: str, filename: str, parent=None) -> None:
        super().__init__(parent)
        self._image_path = image_path
        self._offset = offset
        self._inode = inode
        self._dest_dir = dest_dir
        self._filename = filename
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        try:
            out_path, written, sha = extract_file_by_inode(
                self._image_path,
                self._offset,
                self._inode,
                self._dest_dir,
                self._filename,
                progress_cb=self.progress.emit,
                cancel_check=lambda: self._cancel,
            )
            self.done.emit(out_path, written, sha)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class AnalyseImagePage(QWidget):
    """Forensic image selection, scan mode, real MBR/GPT partition table, and discovered files."""

    analysis_started = Signal(str)  # mode_label
    live_progress = Signal(int, str)  # pct, status_text
    live_file_discovered = Signal(object)  # DiscoveredFile
    analysis_completed = Signal(object)  # AnalysisSummary

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._worker: AnalysisWorker | None = None
        self._carve_worker: RecoveryWorker | None = None
        self._recovery_worker: _InodeRecoveryWorker | None = None
        self._discovered_files: list[DiscoveredFile] = []
        self._displayed_files: list[DiscoveredFile] = []
        self._partitions: list[PartitionInfo] = []
        self._active_category: str = "All Data"
        self._category_buttons: dict[str, QPushButton] = {}
        self._current_image_path: str = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 24)
        root.setSpacing(16)

        root.addWidget(
            PageHeader(
                "Analyse Forensic Image",
                "Inspect RAW (.dd/.img) or E01 images for partitions, file systems, and deleted entries.",
            )
        )

        tsk = check_tsk_availability()
        if not tsk.available:
            root.addWidget(
                InfoBanner(
                    "TSK Engine Not Installed",
                    tsk.detail,
                    kind="demo",
                )
            )

        top_grid = QGridLayout()
        top_grid.setSpacing(16)

        img_card = CardFrame()
        t1 = QLabel("1. Select Forensic Image")
        t1.setObjectName("SectionTitle")
        img_card.body_layout.addWidget(t1)

        path_row = QHBoxLayout()
        self.img_path_input = QLineEdit()
        self.img_path_input.setPlaceholderText("Browse for a forensic image file (*.dd, *.img, *.raw, *.E01)...")
        browse_btn = QPushButton("Browse Image...")
        browse_btn.setObjectName("SecondaryButton")
        browse_btn.clicked.connect(self._browse_image)
        path_row.addWidget(self.img_path_input, 1)
        path_row.addWidget(browse_btn)
        img_card.body_layout.addLayout(path_row)

        self.img_info_lbl = QLabel("No image selected.")
        self.img_info_lbl.setObjectName("MutedLabel")
        self.img_info_lbl.setWordWrap(True)
        img_card.body_layout.addWidget(self.img_info_lbl)
        img_card.body_layout.addStretch()
        top_grid.addWidget(img_card, 0, 0)

        scan_card = CardFrame()
        t2 = QLabel("2. Scan Mode")
        t2.setObjectName("SectionTitle")
        scan_card.body_layout.addWidget(t2)

        self.deep_radio = QRadioButton("Deep Scan — signature-based carving for old deleted JPG/PNG/PDF/ZIP/DOCX/MP3/WAV")
        self.deep_radio.setChecked(True)
        scan_card.body_layout.addWidget(self.deep_radio)
        scan_card.body_layout.addStretch()
        top_grid.addWidget(scan_card, 0, 1)
        root.addLayout(top_grid)

        action_row = QHBoxLayout()
        self.start_btn = QPushButton("Start Analysis")
        self.start_btn.setObjectName("PrimaryButton")
        self.start_btn.clicked.connect(self._on_start_analysis)
        self.cancel_btn = QPushButton("Cancel Analysis")
        self.cancel_btn.setObjectName("DangerOutlineButton")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_analysis)
        action_row.addWidget(self.start_btn)
        action_row.addWidget(self.cancel_btn)
        action_row.addStretch()
        root.addLayout(action_row)

        self.progress_card = ProgressCard("Analysis Progress", "Idle")
        root.addWidget(self.progress_card)

        part_card = CardFrame()
        self.part_title_lbl = QLabel("3. Detected Partitions (0)")
        self.part_title_lbl.setObjectName("SectionTitle")
        part_card.body_layout.addWidget(self.part_title_lbl)

        self.part_table = QTableWidget(0, 7)
        self.part_table.setHorizontalHeaderLabels(
            ["#", "Label", "Type", "File System", "Start Sector", "End Sector", "Size"]
        )
        self.part_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.part_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.part_table.verticalHeader().setVisible(False)
        self.part_table.setAlternatingRowColors(True)
        self.part_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.part_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        part_card.body_layout.addWidget(self.part_table)

        self.status_note = QLabel("Select a forensic image and click 'Start Analysis' to detect partitions and files.")
        self.status_note.setObjectName("MutedLabel")
        self.status_note.setWordWrap(True)
        part_card.body_layout.addWidget(self.status_note)
        root.addWidget(part_card)

        # Discovered Files Summary & Table
        files_card = CardFrame()
        f_header = QHBoxLayout()
        self.files_title_lbl = QLabel("4. Discovered Files (0 total  •  0 existing  •  0 deleted)")
        self.files_title_lbl.setObjectName("SectionTitle")
        self.show_sys_chk = QCheckBox("Show System & Metadata Files")
        self.show_sys_chk.setChecked(False)
        self.show_sys_chk.toggled.connect(self._populate_files_table)
        self.file_filter_combo = QComboBox()
        self.file_filter_combo.addItems(["All Files", "Existing Only", "Deleted Only"])
        self.file_filter_combo.currentTextChanged.connect(self._populate_files_table)
        self.view_btn = QPushButton("View Selected")
        self.view_btn.setObjectName("SecondaryButton")
        self.view_btn.clicked.connect(self._on_view_selected)
        self.recover_btn = QPushButton("Recover Selected File")
        self.recover_btn.setObjectName("PrimaryButton")
        self.recover_btn.clicked.connect(self._on_recover_selected)
        self.import_btn = QPushButton("Import Existing Scan Results")
        self.import_btn.setObjectName("SecondaryButton")
        self.import_btn.clicked.connect(self._on_import_existing)
        f_header.addWidget(self.files_title_lbl)
        f_header.addStretch()
        f_header.addWidget(self.show_sys_chk)
        f_header.addWidget(self.file_filter_combo)
        f_header.addWidget(self.import_btn)
        f_header.addWidget(self.view_btn)
        f_header.addWidget(self.recover_btn)
        files_card.body_layout.addLayout(f_header)

        # Horizontal category filter tabs with live counts
        cat_bar = QHBoxLayout()
        cat_bar.setSpacing(6)
        self._cat_group = QButtonGroup(self)
        self._cat_group.setExclusive(True)
        for cat in ("All Data", "Photos", "Videos", "PDF", "Documents", "Audio", "ZIP / Archives", "Others"):
            btn = QPushButton(f"{cat} (0)")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setChecked(cat == "All Data")
            btn.clicked.connect(lambda checked, c=cat: self._set_category_filter(c))
            self._cat_group.addButton(btn)
            self._category_buttons[cat] = btn
            cat_bar.addWidget(btn)
        cat_bar.addStretch()
        files_card.body_layout.addLayout(cat_bar)

        self.files_table = QTableWidget(0, 7)
        self.files_table.setHorizontalHeaderLabels(
            ["Name", "Path", "Category", "Size", "Status", "Inode", "Recovery Assessment"]
        )
        self.files_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.files_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.files_table.verticalHeader().setVisible(False)
        self.files_table.setAlternatingRowColors(True)
        self.files_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.files_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.files_table.setMinimumHeight(240)
        self.files_table.cellDoubleClicked.connect(lambda _r, _c: self._on_view_selected())
        files_card.body_layout.addWidget(self.files_table)
        root.addWidget(files_card)

        root.addStretch()

    def _browse_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Forensic Image",
            "",
            "Forensic Images (*.E01 *.e01 *.dd *.raw *.img);;All Files (*.*)",
        )
        if path:
            self.img_path_input.setText(path)
            self.img_info_lbl.setText(f"Selected: {path}")

    def _on_start_analysis(self) -> None:
        path = self.img_path_input.text().strip()
        if not path:
            QMessageBox.warning(self, "No Image Selected", "Please select a forensic image file first.")
            return

        if self.deep_radio.isChecked():
            # Use internal app-managed cache workspace instead of asking for final recovery folder.
            cache_dir = DATA_DIR / "cache" / "deep_scan_latest"
            cache_dir.mkdir(parents=True, exist_ok=True)
            self.start_btn.setEnabled(False)
            self.cancel_btn.setEnabled(True)
            self.progress_card.set_progress(0, "Deep Scanning...", "Scanning image into internal cache workspace...")
            self._discovered_files = []
            self._populate_files_table()
            self._carve_worker = RecoveryWorker(path, str(cache_dir), mode="Deep Scan", parent=self)
            self._carve_worker.progress_updated.connect(self._on_carve_progress)
            self._carve_worker.file_discovered.connect(self._on_file_discovered)
            self._carve_worker.recovery_finished.connect(self._on_carve_finished)
            self._carve_worker.recovery_failed.connect(self._on_failed)
            self._carve_worker.start()
            self.analysis_started.emit("Deep Scan")
            return

        mode = "Detailed Scan" if self.detailed_radio.isChecked() else "Quick Scan"
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress_card.progress_bar.setRange(0, 0)  # Indeterminate until total known
        self.progress_card.status_label.setText("Analysing...")
        self.progress_card.detail_label.setText(f"Mode: {mode}")

        self._worker = AnalysisWorker(path, scan_mode=mode, parent=self)
        self._worker.stage_updated.connect(lambda msg: self.progress_card.detail_label.setText(msg))
        self._worker.stage_updated.connect(lambda msg: self.live_progress.emit(0, msg))
        self._worker.analysis_finished.connect(self._on_finished)
        self._worker.analysis_failed.connect(self._on_failed)
        self._worker.start()
        self.analysis_started.emit(mode)

    def _on_cancel_analysis(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self.cancel_btn.setEnabled(False)
        if self._carve_worker and self._carve_worker.isRunning():
            self._carve_cancelled = True
            self._carve_worker.cancel()
            self.cancel_btn.setEnabled(False)

    def _on_carve_progress(self, done: int, total: int, found: int) -> None:
        pct = max(0, min(100, round((done / total) * 100))) if total > 0 else 0
        text = f"Deep Scan carved {found} file(s)  |  Scanned {format_bytes(done)} / {format_bytes(total)}"
        self.progress_card.set_progress(pct, f"{pct}%", text)
        self.live_progress.emit(pct, text)

    def _on_carve_finished(self, summary: RecoveryRunSummary) -> None:
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        was_cancelled = getattr(self, "_carve_cancelled", False)
        self._carve_cancelled = False
        if was_cancelled:
            self.progress_card.set_progress(
                0,
                "Deep Scan Cancelled",
                f"Cancelled after carving {len(summary.records)} file(s).",
            )
            self.status_note.setText(f"Deep Scan cancelled ({len(summary.records)} file(s) found before cancel).")
            return
        self.progress_card.set_progress(
            100,
            "Deep Scan Complete",
            f"Carved {len(summary.records)} file(s) in {summary.duration_seconds:.1f}s → {summary.destination}",
        )
        # Populate the Discovered Files table with all carved files
        self._discovered_files = [
            DiscoveredFile(
                name=r.filename,
                path=r.output_path,
                extension=r.extension,
                category=r.category,
                size_bytes=r.size_bytes,
                file_system="Carved",
                partition_number=0,
                inode=f"offset:{r.source_offset_bytes}",
                status="Carved",
                created_at=None,
                modified_at=None,
                accessed_at=None,
                recovery_status=r.validation_status,
                recovery_reason=r.validation_detail,
            )
            for r in summary.records
        ]
        self.files_title_lbl.setText(f"4. Discovered Files ({len(summary.records)} carved)")
        self.status_note.setText(
            f"Deep Scan carved {len(summary.records)} file(s) into '{summary.destination}' "
            f"(engine: custom Python signature carver)."
        )
        self._populate_files_table()

        msg = QMessageBox(self)
        msg.setWindowTitle("Deep Scan Complete")
        msg.setText(
            f"Carved {len(summary.records)} file(s) into:\n{summary.destination}\n\n"
            f"Duration: {summary.duration_seconds:.1f}s\n"
            f"Report: {summary.report_txt}"
        )
        open_btn = msg.addButton("Open Recovery Folder", QMessageBox.ButtonRole.ActionRole)
        msg.addButton("Close", QMessageBox.ButtonRole.AcceptRole)
        msg.exec()
        if msg.clickedButton() == open_btn:
            os.startfile(summary.destination)

    def _on_finished(self, summary: AnalysisSummary) -> None:
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress_card.progress_bar.setRange(0, 100)
        self.progress_card.progress_bar.setValue(100 if "Completed" in summary.status else 0)
        self.progress_card.status_label.setText(summary.status)
        self.progress_card.detail_label.setText(
            f"Format: {summary.image_format}  |  Scheme: {summary.partition_scheme}  |  "
            f"Partitions: {len(summary.partitions)}  |  Duration: {summary.duration_seconds:.2f}s"
        )
        self.img_info_lbl.setText(
            f"Format: {summary.image_format}  |  Size: {format_bytes(summary.image_size_bytes)}  |  "
            f"Partition Scheme: {summary.partition_scheme}"
        )

        self.part_title_lbl.setText(f"3. Detected Partitions ({len(summary.partitions)})")
        self.part_table.setRowCount(len(summary.partitions))
        for r, p in enumerate(summary.partitions):
            self.part_table.setItem(r, 0, QTableWidgetItem(str(p.partition_number)))
            self.part_table.setItem(r, 1, QTableWidgetItem(p.label))
            self.part_table.setItem(r, 2, QTableWidgetItem(p.partition_type))
            self.part_table.setItem(r, 3, QTableWidgetItem(p.file_system))
            self.part_table.setItem(r, 4, QTableWidgetItem(str(p.start_sector if p.start_sector is not None else "—")))
            self.part_table.setItem(r, 5, QTableWidgetItem(str(p.end_sector if p.end_sector is not None else "—")))
            self.part_table.setItem(r, 6, QTableWidgetItem(p.size_display))

        self._current_image_path = summary.image_path
        self._partitions = list(summary.partitions)
        self._discovered_files = list(summary.discovered_files)
        personal_existing = sum(
            1 for f in self._discovered_files if f.status == "Existing" and not is_system_metadata_entry(f.name, f.path)
        )
        deleted_cnt = sum(1 for f in self._discovered_files if f.status == "Deleted")
        sys_cnt = sum(1 for f in self._discovered_files if is_system_metadata_entry(f.name, f.path))
        self.files_title_lbl.setText(
            f"4. Discovered Files ({personal_existing} personal  •  {deleted_cnt} deleted  •  {sys_cnt} system/meta)"
        )
        self._populate_files_table()

        if summary.warnings:
            self.status_note.setText("Note: " + " | ".join(summary.warnings))
        elif not self._discovered_files:
            self.status_note.setText(
                f"Analysis finished ({summary.status}) in {summary.duration_seconds:.2f}s. "
                "No file records were returned from the partition."
            )
        else:
            self.status_note.setText(
                f"Analysis finished ({summary.status}) in {summary.duration_seconds:.2f}s — "
                f"found {len(self._discovered_files)} file record(s) ({deleted_cnt} deleted)."
            )

        self.analysis_completed.emit(summary)

    def _on_file_discovered(self, r) -> None:
        """Append a newly carved file live to the table while Deep Scan is still running."""
        f = DiscoveredFile(
            name=r.filename,
            path=r.output_path,
            extension=r.extension,
            category=r.category,
            size_bytes=r.size_bytes,
            file_system="Carved",
            partition_number=0,
            inode=f"offset:{r.source_offset_bytes}",
            status="Carved",
            created_at=None,
            modified_at=None,
            accessed_at=None,
            recovery_status=r.validation_status,
            recovery_reason=r.validation_detail,
        )
        self._discovered_files.append(f)
        self.live_file_discovered.emit(f)
        self.files_title_lbl.setText(f"4. Discovered Files ({len(self._discovered_files)} carved — scanning...)")
        self._update_category_counts()
        if self._matches_filters(f):
            row = self.files_table.rowCount()
            self.files_table.insertRow(row)
            self._displayed_files.append(f)
            self.files_table.setItem(row, 0, QTableWidgetItem(f.name))
            self.files_table.setItem(row, 1, QTableWidgetItem(f.path))
            self.files_table.setItem(row, 2, QTableWidgetItem(f.category))
            self.files_table.setItem(row, 3, QTableWidgetItem(format_bytes(f.size_bytes)))
            self.files_table.setItem(row, 4, QTableWidgetItem(f.status))
            self.files_table.setItem(row, 5, QTableWidgetItem(f.inode))
            self.files_table.setItem(row, 6, QTableWidgetItem(f.recovery_status))

    def _map_category_tab(self, f: DiscoveredFile) -> str:
        ext = (f.extension or Path(f.name).suffix).lower()
        cat = f.category.lower()
        if ext in (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif") or cat in ("image", "images"):
            return "Photos"
        if ext in (".mp4", ".mkv", ".avi", ".mov", ".mpeg", ".3gp") or cat in ("video", "videos"):
            return "Videos"
        if ext == ".pdf":
            return "PDF"
        if ext in (".doc", ".docx", ".txt", ".rtf", ".xls", ".xlsx", ".ppt", ".pptx") or cat in ("document", "documents"):
            return "Documents"
        if ext in (".mp3", ".wav", ".aac", ".flac", ".ogg") or cat == "audio":
            return "Audio"
        if ext in (".zip", ".rar", ".7z", ".tar", ".gz") or cat in ("archive", "archives"):
            return "ZIP / Archives"
        return "Others"

    def _set_category_filter(self, category: str) -> None:
        self._active_category = category
        self._populate_files_table()

    def _update_category_counts(self) -> None:
        show_sys = self.show_sys_chk.isChecked()
        counts = {k: 0 for k in self._category_buttons}
        for f in self._discovered_files:
            if not show_sys and is_system_metadata_entry(f.name, f.path):
                continue
            counts["All Data"] += 1
            counts[self._map_category_tab(f)] += 1
        for k, btn in self._category_buttons.items():
            btn.setText(f"{k} ({counts.get(k, 0)})")

    def _matches_filters(self, f: DiscoveredFile) -> bool:
        if not self.show_sys_chk.isChecked() and is_system_metadata_entry(f.name, f.path):
            return False
        if self._active_category != "All Data" and self._map_category_tab(f) != self._active_category:
            return False
        flt = self.file_filter_combo.currentText()
        if flt == "Existing Only" and f.status != "Existing":
            return False
        if flt == "Deleted Only" and f.status not in ("Deleted", "Carved"):
            return False
        return True

    def _populate_files_table(self) -> None:
        self._update_category_counts()
        rows = [f for f in self._discovered_files if self._matches_filters(f)]
        self._displayed_files = rows
        self.files_table.setRowCount(len(rows))
        for r, f in enumerate(rows):
            self.files_table.setItem(r, 0, QTableWidgetItem(f.name))
            self.files_table.setItem(r, 1, QTableWidgetItem(f.path))
            self.files_table.setItem(r, 2, QTableWidgetItem(f.category))
            self.files_table.setItem(r, 3, QTableWidgetItem(format_bytes(f.size_bytes)))
            self.files_table.setItem(r, 4, QTableWidgetItem(f.status))
            self.files_table.setItem(r, 5, QTableWidgetItem(f.inode))
            self.files_table.setItem(r, 6, QTableWidgetItem(f.recovery_status))

    def _on_view_selected(self) -> None:
        row = self.files_table.currentRow()
        if not (0 <= row < len(self._displayed_files)):
            QMessageBox.warning(self, "No File Selected", "Select a file from the Discovered Files table first.")
            return
        f = self._displayed_files[row]
        p = Path(f.path)

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Preview — {f.name}")
        dlg.resize(680, 560)
        layout = QVBoxLayout(dlg)
        layout.setSpacing(10)

        meta = QLabel(
            f"<b>{f.name}</b>  |  Size: {format_bytes(f.size_bytes)}  |  "
            f"Status: {f.status}  |  {f.recovery_status}<br/>"
            f"<span style='color:#9BA7B4;'>Source/Ref: {f.inode}</span>"
        )
        meta.setTextFormat(Qt.TextFormat.RichText)
        meta.setWordWrap(True)
        layout.addWidget(meta)

        if p.exists() and p.is_file():
            ext = p.suffix.lower()
            if ext in (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"):
                img_lbl = QLabel()
                img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                img_lbl.setStyleSheet("background-color: #0D1117; border: 1px solid #2A313C; border-radius: 6px;")
                pix = QPixmap(str(p))
                if not pix.isNull():
                    img_lbl.setPixmap(
                        pix.scaled(620, 420, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    )
                else:
                    img_lbl.setText("Image could not be decoded.")
                layout.addWidget(img_lbl, 1)
            else:
                viewer = QPlainTextEdit()
                viewer.setReadOnly(True)
                viewer.setStyleSheet('font-family: "Consolas", monospace; font-size: 12px;')
                try:
                    viewer.setPlainText(preview_file(p, mode="hex", max_bytes=4096).content)
                except OSError as exc:
                    viewer.setPlainText(f"Unable to read file preview: {exc}")
                layout.addWidget(viewer, 1)
        else:
            info = QLabel("File is not yet extracted on disk. Click 'Recover This File' to extract it.")
            info.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(info, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        rec_btn = QPushButton("Recover This File")
        rec_btn.setObjectName("PrimaryButton")
        rec_btn.clicked.connect(lambda: (dlg.accept(), self._on_recover_selected()))
        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecondaryButton")
        close_btn.clicked.connect(dlg.reject)
        btn_row.addWidget(rec_btn)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)
        dlg.exec()

    def _on_import_existing(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select Existing Scan Folder (e.g., 416 Carved Items)"
        )
        if not folder:
            return
        src_dir = Path(folder)
        imported: list[DiscoveredFile] = []
        for p in sorted(src_dir.iterdir()):
            if not p.is_file():
                continue
            category, _ = classify_file(p.name)
            st = p.stat()
            imported.append(
                DiscoveredFile(
                    name=p.name,
                    path=str(p),
                    extension=p.suffix.lower(),
                    category=category,
                    size_bytes=st.st_size,
                    file_system="Imported",
                    partition_number=0,
                    inode="unknown (imported)",
                    status="Carved",
                    created_at=None,
                    modified_at=None,
                    accessed_at=None,
                    recovery_status="Imported — click File Explorer to preview",
                    recovery_reason="Externally imported scan result (original offset unavailable).",
                )
            )
        self._discovered_files = imported
        self.files_title_lbl.setText(f"4. Discovered Files ({len(imported)} imported)")
        self.status_note.setText(f"Imported {len(imported)} item(s) from '{src_dir}' without modifying them.")
        self._populate_files_table()
        # Forward to File Explorer & Preview for immediate image/text/hex preview
        self.analysis_completed.emit(
            AnalysisSummary(
                run_id="IMPORTED",
                image_path=str(src_dir),
                image_format="IMPORT",
                image_size_bytes=sum(f.size_bytes for f in imported),
                partition_scheme="Imported Folder",
                partitions=self._partitions,
                discovered_files=imported,
                scan_mode="Imported Scan Results",
                status="Completed",
                duration_seconds=0.0,
            )
        )

    def _on_recover_selected(self) -> None:
        row = self.files_table.currentRow()
        if not (0 <= row < len(self._displayed_files)):
            QMessageBox.warning(self, "No File Selected", "Select a file from the Discovered Files table first.")
            return
        f = self._displayed_files[row]
        dest = QFileDialog.getExistingDirectory(self, "Select Recovery Destination Folder (Separate Drive)")
        if not dest:
            return

        # If this is an imported or cached carved file already on disk, copy only this selected file safely.
        src_file = Path(f.path)
        if f.status == "Carved" and src_file.exists() and src_file.is_file():
            out_path = resolve_safe_output_path(dest, f.name, rename_on_conflict=True)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, out_path)
            self.progress_card.set_progress(100, "Recovered", f"Exported {f.name} → {out_path}")
            QMessageBox.information(self, "File Recovered", f"Saved selected file to:\n{out_path}")
            return

        part = next((p for p in self._partitions if p.partition_number == f.partition_number), None)
        if not part or part.offset_bytes is None:
            QMessageBox.warning(self, "Partition Offset Missing", "Could not determine partition offset for this file.")
            return

        self.recover_btn.setEnabled(False)
        self.progress_card.set_progress(0, "Recovering...", f"Extracting {f.name} (inode {f.inode})...")
        self._recovery_worker = _InodeRecoveryWorker(
            self._current_image_path, part.offset_bytes, int(f.inode), dest, f.name, self
        )
        self._recovery_worker.progress.connect(
            lambda done, total: self.progress_card.set_progress(
                round((done / total) * 100) if total else 0,
                f"{round((done / total) * 100) if total else 0}%",
                f"Recovered {format_bytes(done)} / {format_bytes(total)} — {f.name}",
            )
        )
        self._recovery_worker.done.connect(self._on_recovery_done)
        self._recovery_worker.failed.connect(self._on_recovery_failed)
        self._recovery_worker.start()

    def _on_recovery_done(self, out_path: str, written: int, sha: str) -> None:
        self.recover_btn.setEnabled(True)
        self.progress_card.set_progress(100, "Recovered", f"Saved {format_bytes(written)} → {out_path}")
        msg = QMessageBox(self)
        msg.setWindowTitle("File Recovery Complete")
        msg.setText(
            f"Recovered: {out_path}\n"
            f"Bytes Written: {format_bytes(written)} ({written:,} bytes)\n"
            f"SHA-256: {sha}"
        )
        open_btn = msg.addButton("Open Recovery Folder", QMessageBox.ButtonRole.ActionRole)
        msg.addButton("Close", QMessageBox.ButtonRole.AcceptRole)
        msg.exec()
        if msg.clickedButton() == open_btn:
            os.startfile(str(Path(out_path).parent))

    def _on_recovery_failed(self, err: str) -> None:
        self.recover_btn.setEnabled(True)
        self.progress_card.set_progress(0, "Recovery Failed", err)
        QMessageBox.critical(self, "Recovery Failed", err)

    def _on_failed(self, err: str) -> None:
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress_card.progress_bar.setRange(0, 100)
        self.progress_card.progress_bar.setValue(0)
        self.progress_card.status_label.setText("Failed")
        self.progress_card.detail_label.setText(err)
        QMessageBox.critical(self, "Analysis Failed", err)
