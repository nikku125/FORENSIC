"""Dedicated Live Analysis Results page with Windows Explorer-style thumbnail gallery."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from backend.file_preview import preview_file
from backend.metadata_extractor import DiscoveredFile
from frontend.components.icons import make_icon
from utils.formatters import format_bytes
from utils.safe_paths import resolve_safe_output_path

_PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif"}
_VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".mpeg", ".3gp"}
_DOC_EXTS = {".doc", ".docx", ".txt", ".rtf", ".xls", ".xlsx", ".ppt", ".pptx"}
_AUDIO_EXTS = {".mp3", ".wav", ".aac", ".flac", ".ogg"}
_ARCHIVE_EXTS = {".zip", ".rar", ".7z", ".tar", ".gz"}

_THUMB_SIZES = {
    "Small": 72,
    "Medium": 112,
    "Large": 156,
    "Extra Large": 210,
}


def _category_tab(f: DiscoveredFile) -> str:
    ext = (f.extension or Path(f.name).suffix).lower()
    cat = f.category.lower()
    if ext in _PHOTO_EXTS or cat in ("image", "images"):
        return "Photos"
    if ext in _VIDEO_EXTS or cat in ("video", "videos"):
        return "Videos"
    if ext == ".pdf":
        return "PDF"
    if ext in _DOC_EXTS or cat in ("document", "documents"):
        return "Documents"
    if ext in _AUDIO_EXTS or cat == "audio":
        return "Audio"
    if ext in _ARCHIVE_EXTS or cat in ("archive", "archives"):
        return "ZIP / Archives"
    return "Others"


def _make_item_icon(f: DiscoveredFile, thumb_size: int) -> QIcon:
    """Return an actual photo thumbnail for decodable images, or a crisp icon otherwise."""
    p = Path(f.path)
    ext = (f.extension or p.suffix).lower()
    if ext in _PHOTO_EXTS and p.exists() and p.is_file():
        pix = QPixmap(str(p))
        if not pix.isNull():
            scaled = pix.scaled(
                thumb_size,
                thumb_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            return QIcon(scaled)
    if ext in _VIDEO_EXTS:
        return make_icon("explorer", "#38BDF8", min(thumb_size, 64))
    if ext == ".pdf":
        return make_icon("reports", "#F87171", min(thumb_size, 64))
    if ext in _ARCHIVE_EXTS:
        return make_icon("image", "#FBBF24", min(thumb_size, 64))
    if ext in _AUDIO_EXTS:
        return make_icon("recovered", "#A78BFA", min(thumb_size, 64))
    return make_icon("reports", "#9BA7B4", min(thumb_size, 64))


class LiveAnalysisPage(QWidget):
    """Dedicated page displaying live scanning dashboard + Explorer-style thumbnail gallery."""

    back_requested = Signal()
    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._all_files: list[DiscoveredFile] = []
        self._selected_paths: set[str] = set()
        self._active_category = "All Data"
        self._category_buttons: dict[str, QPushButton] = {}
        self._thumb_size = _THUMB_SIZES["Large"]

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        # 1. Compact live scanning dashboard
        dash = QFrame()
        dash.setObjectName("Card")
        d_layout = QVBoxLayout(dash)
        d_layout.setContentsMargins(14, 10, 14, 10)
        d_layout.setSpacing(6)

        top_row = QHBoxLayout()
        self.back_btn = QPushButton("← Back")
        self.back_btn.setObjectName("SecondaryButton")
        self.back_btn.clicked.connect(self._on_back_clicked)
        self.mode_lbl = QLabel("Live Analysis Results — Idle")
        self.mode_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #E6EDF3;")
        self.stats_lbl = QLabel("0 files discovered")
        self.stats_lbl.setObjectName("MutedLabel")
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("DangerOutlineButton")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_clicked)
        top_row.addWidget(self.back_btn)
        top_row.addWidget(self.mode_lbl)
        top_row.addStretch()
        top_row.addWidget(self.stats_lbl)
        top_row.addWidget(self.cancel_btn)
        d_layout.addLayout(top_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        d_layout.addWidget(self.progress_bar)
        root.addWidget(dash)

        # 2. Horizontal category filter tabs with live counts
        cat_row = QHBoxLayout()
        cat_row.setSpacing(6)
        self._cat_group = QButtonGroup(self)
        self._cat_group.setExclusive(True)
        for cat in ("All Data", "Photos", "Videos", "PDF", "Documents", "Audio", "ZIP / Archives", "Others"):
            btn = QPushButton(f"{cat} (0)")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setChecked(cat == "All Data")
            btn.clicked.connect(lambda checked, c=cat: self._set_category(c))
            self._cat_group.addButton(btn)
            self._category_buttons[cat] = btn
            cat_row.addWidget(btn)
        cat_row.addStretch()
        root.addLayout(cat_row)

        # 3. Search & Thumbnail Size bar
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search discovered files...")
        self.search_input.textChanged.connect(self._rebuild_gallery)
        ctrl_row.addWidget(self.search_input, 1)

        ctrl_row.addWidget(QLabel("Thumbnail Size:"))
        self.size_combo = QComboBox()
        self.size_combo.addItems(list(_THUMB_SIZES.keys()))
        self.size_combo.setCurrentText("Large")
        self.size_combo.currentTextChanged.connect(self._on_size_changed)
        ctrl_row.addWidget(self.size_combo)
        root.addLayout(ctrl_row)

        # 4. Large Windows Explorer-style thumbnail gallery
        self.gallery = QListWidget()
        self.gallery.setViewMode(QListWidget.ViewMode.IconMode)
        self.gallery.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.gallery.setMovement(QListWidget.Movement.Static)
        self.gallery.setSpacing(14)
        self.gallery.setWordWrap(True)
        self.gallery.setStyleSheet(
            "QListWidget { background-color: #0D1117; border: 1px solid #2A313C; border-radius: 8px; }"
            "QListWidget::item { background-color: #161B22; border: 1px solid #2A313C; border-radius: 8px; padding: 8px; color: #E6EDF3; }"
            "QListWidget::item:selected { border: 1px solid #10B981; background-color: rgba(16,185,129,0.16); }"
        )
        self._apply_thumb_size()
        self.gallery.itemChanged.connect(self._on_item_checked)
        self.gallery.itemDoubleClicked.connect(self._on_item_double_clicked)
        root.addWidget(self.gallery, 1)

        # 5. Fixed bottom recovery toolbar
        bar = QFrame()
        bar.setObjectName("Card")
        b_layout = QHBoxLayout(bar)
        b_layout.setContentsMargins(14, 10, 14, 10)
        b_layout.setSpacing(10)

        self.selection_lbl = QLabel("0 selected (0 B)")
        self.selection_lbl.setStyleSheet("font-weight: 600; color: #E6EDF3;")
        sel_all_btn = QPushButton("Select All")
        sel_all_btn.setObjectName("SecondaryButton")
        sel_all_btn.clicked.connect(self._select_all_visible)
        desel_btn = QPushButton("Deselect All")
        desel_btn.setObjectName("SecondaryButton")
        desel_btn.clicked.connect(self._deselect_all)
        prev_btn = QPushButton("Preview Selected")
        prev_btn.setObjectName("SecondaryButton")
        prev_btn.clicked.connect(self._preview_current)
        rec_btn = QPushButton("Recover Selected Files")
        rec_btn.setObjectName("PrimaryButton")
        rec_btn.clicked.connect(self._recover_selected)

        b_layout.addWidget(self.selection_lbl)
        b_layout.addStretch()
        b_layout.addWidget(sel_all_btn)
        b_layout.addWidget(desel_btn)
        b_layout.addWidget(prev_btn)
        b_layout.addWidget(rec_btn)
        root.addWidget(bar)

    def _cleanup_staging_cache(self) -> None:
        """Delete temporary carved files from data/cache/deep_scan_latest without touching exported files."""
        cache_dir = Path(__file__).resolve().parents[2] / "data" / "cache" / "deep_scan_latest"
        if not cache_dir.exists():
            return
        for item in cache_dir.iterdir():
            try:
                if item.is_file() or item.is_symlink():
                    item.unlink(missing_ok=True)
                elif item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
            except OSError:
                pass

    def _on_back_clicked(self) -> None:
        if self.cancel_btn.isEnabled():
            self.cancel_btn.setEnabled(False)
            self.progress_bar.setVisible(False)
            self.cancel_requested.emit()
        self._cleanup_staging_cache()
        self._all_files.clear()
        self._selected_paths.clear()
        self.gallery.clear()
        self.back_requested.emit()

    def _on_cancel_clicked(self) -> None:
        self.cancel_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
        self.progress_bar.setValue(0)
        self.mode_lbl.setText("Live Analysis Results — Cancelled")
        self.stats_lbl.setText(f"Scan cancelled — {len(self._all_files)} file(s) discovered")
        self.cancel_requested.emit()

    def start_session(self, mode_label: str) -> None:
        self._all_files.clear()
        self._selected_paths.clear()
        self.mode_lbl.setText(f"Live Analysis Results — {mode_label}")
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self.stats_lbl.setText("Starting scan...")
        self.cancel_btn.setEnabled(True)
        self._update_counts()
        self._rebuild_gallery()

    def update_progress(self, pct: int, text: str) -> None:
        if not self.progress_bar.isVisible():
            return
        self.progress_bar.setValue(max(0, min(100, pct)))
        self.stats_lbl.setText(text)

    def finish_session(self, status_text: str) -> None:
        self.cancel_btn.setEnabled(False)
        self.mode_lbl.setText(f"Live Analysis Results — {status_text}")
        if "cancel" in status_text.lower():
            self.progress_bar.setVisible(False)
            self.progress_bar.setValue(0)
        elif "Complete" in status_text:
            self.progress_bar.setValue(100)

    def add_discovered_file(self, f: DiscoveredFile) -> None:
        self._all_files.append(f)
        self._update_counts()
        if self._matches(f):
            self._append_gallery_item(f)

    def load_files(self, files: list[DiscoveredFile], label: str = "Loaded Results") -> None:
        self._all_files = list(files)
        self._selected_paths.clear()
        self.mode_lbl.setText(f"Live Analysis Results — {label}")
        self.stats_lbl.setText(f"{len(self._all_files)} file(s)")
        self.progress_bar.setValue(100)
        self.cancel_btn.setEnabled(False)
        self._update_counts()
        self._rebuild_gallery()

    def _apply_thumb_size(self) -> None:
        s = self._thumb_size
        self.gallery.setIconSize(QSize(s, s))
        self.gallery.setGridSize(QSize(s + 38, s + 58))

    def _on_size_changed(self, label: str) -> None:
        self._thumb_size = _THUMB_SIZES.get(label, 156)
        self._apply_thumb_size()
        self._rebuild_gallery()

    def _set_category(self, cat: str) -> None:
        self._active_category = cat
        self._rebuild_gallery()

    def _matches(self, f: DiscoveredFile) -> bool:
        if self._active_category != "All Data" and _category_tab(f) != self._active_category:
            return False
        q = self.search_input.text().strip().lower()
        if q and q not in f.name.lower() and q not in f.path.lower():
            return False
        return True

    def _update_counts(self) -> None:
        counts = {k: 0 for k in self._category_buttons}
        for f in self._all_files:
            counts["All Data"] += 1
            counts[_category_tab(f)] += 1
        for k, btn in self._category_buttons.items():
            btn.setText(f"{k} ({counts.get(k, 0)})")

    def _append_gallery_item(self, f: DiscoveredFile) -> None:
        item = QListWidgetItem(f"{f.name}\n{format_bytes(f.size_bytes)}")
        item.setIcon(_make_item_icon(f, self._thumb_size))
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked if f.path in self._selected_paths else Qt.CheckState.Unchecked)
        item.setData(Qt.ItemDataRole.UserRole, f)
        self.gallery.addItem(item)

    def _rebuild_gallery(self) -> None:
        self.gallery.blockSignals(True)
        self.gallery.clear()
        for f in self._all_files:
            if self._matches(f):
                self._append_gallery_item(f)
        self.gallery.blockSignals(False)
        self._update_selection_label()

    def _on_item_checked(self, item: QListWidgetItem) -> None:
        f = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(f, DiscoveredFile):
            if item.checkState() == Qt.CheckState.Checked:
                self._selected_paths.add(f.path)
            else:
                self._selected_paths.discard(f.path)
            self._update_selection_label()

    def _update_selection_label(self) -> None:
        total_bytes = sum(f.size_bytes for f in self._all_files if f.path in self._selected_paths)
        self.selection_lbl.setText(f"{len(self._selected_paths)} selected ({format_bytes(total_bytes)})")

    def _select_all_visible(self) -> None:
        self.gallery.blockSignals(True)
        for i in range(self.gallery.count()):
            item = self.gallery.item(i)
            item.setCheckState(Qt.CheckState.Checked)
            f = item.data(Qt.ItemDataRole.UserRole)
            if isinstance(f, DiscoveredFile):
                self._selected_paths.add(f.path)
        self.gallery.blockSignals(False)
        self._update_selection_label()

    def _deselect_all(self) -> None:
        self._selected_paths.clear()
        self.gallery.blockSignals(True)
        for i in range(self.gallery.count()):
            self.gallery.item(i).setCheckState(Qt.CheckState.Unchecked)
        self.gallery.blockSignals(False)
        self._update_selection_label()

    def _preview_current(self) -> None:
        item = self.gallery.currentItem()
        if item:
            self._on_item_double_clicked(item)

    def _on_item_double_clicked(self, item: QListWidgetItem) -> None:
        f = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(f, DiscoveredFile):
            return
        p = Path(f.path)
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Preview — {f.name}")
        dlg.resize(700, 560)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(f"{f.name}  |  {format_bytes(f.size_bytes)}  |  {f.status}  |  {f.inode}"))
        if p.exists() and p.is_file() and p.suffix.lower() in _PHOTO_EXTS:
            lbl = QLabel()
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("background-color: #0D1117; border: 1px solid #2A313C;")
            pix = QPixmap(str(p))
            if not pix.isNull():
                lbl.setPixmap(pix.scaled(640, 440, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            else:
                lbl.setText("Image could not be decoded.")
            lay.addWidget(lbl, 1)
        elif p.exists() and p.is_file():
            view = QPlainTextEdit()
            view.setReadOnly(True)
            view.setStyleSheet('font-family: "Consolas", monospace; font-size: 12px;')
            try:
                view.setPlainText(preview_file(p, mode="hex", max_bytes=4096).content)
            except OSError as exc:
                view.setPlainText(str(exc))
            lay.addWidget(view, 1)
        else:
            lay.addWidget(QLabel("File is not cached on disk yet."))
        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecondaryButton")
        close_btn.clicked.connect(dlg.reject)
        lay.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignRight)
        dlg.exec()

    def _recover_selected(self) -> None:
        selected = [f for f in self._all_files if f.path in self._selected_paths]
        if not selected:
            QMessageBox.warning(self, "No Files Selected", "Check one or more files in the gallery first.")
            return
        dest = QFileDialog.getExistingDirectory(self, "Select Recovery Destination Folder (Separate Drive)")
        if not dest:
            return
        exported = 0
        for f in selected:
            src = Path(f.path)
            if src.exists() and src.is_file():
                out = resolve_safe_output_path(dest, f.name, rename_on_conflict=True)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, out)
                exported += 1
        msg = QMessageBox(self)
        msg.setWindowTitle("Recovery Complete")
        msg.setText(f"Exported {exported} selected file(s) to:\n{dest}")
        open_btn = msg.addButton("Open Recovery Folder", QMessageBox.ButtonRole.ActionRole)
        msg.addButton("Close", QMessageBox.ButtonRole.AcceptRole)
        msg.exec()
        if msg.clickedButton() == open_btn:
            os.startfile(dest)
