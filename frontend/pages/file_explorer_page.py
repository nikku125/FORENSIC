"""Page 5: File Explorer and Preview — automatically populated from real analysis results."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSplitter,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from backend.file_preview import preview_file
from backend.forensic_analyser import AnalysisSummary
from backend.metadata_extractor import DiscoveredFile
from frontend.components.widgets import CardFrame, PageHeader
from utils.formatters import format_bytes


class FileExplorerPage(QWidget):
    """Directory tree explorer with metadata and preview tabs populated from real TSK scans."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._files: list[DiscoveredFile] = []
        self._image_name = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 24)
        root.setSpacing(14)

        root.addWidget(
            PageHeader(
                "File Explorer & Preview",
                "Navigate discovered existing and deleted files from real forensic analysis.",
            )
        )

        bar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter tree items by name or path...")
        self.search_input.textChanged.connect(self._build_tree)
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", "Existing", "Deleted"])
        self.status_filter.currentTextChanged.connect(self._build_tree)
        bar.addWidget(self.search_input, 1)
        bar.addWidget(self.status_filter)
        root.addLayout(bar)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Name", "Category", "Size", "Status"])
        self.tree.setColumnWidth(0, 260)
        self.tree.currentItemChanged.connect(self._on_item_selected)
        splitter.addWidget(self.tree)

        preview_card = CardFrame(padding=12)
        self.header_lbl = QLabel("No image or scan loaded")
        self.header_lbl.setObjectName("SectionTitle")
        preview_card.body_layout.addWidget(self.header_lbl)

        self.tabs = QTabWidget()
        self.image_preview_lbl = QLabel("Select a photo file to preview it here.")
        self.image_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_preview_lbl.setStyleSheet("background-color: #0D1117; color: #6E7B8B; padding: 12px;")
        self.meta_view = QPlainTextEdit()
        self.meta_view.setReadOnly(True)
        self.meta_view.setPlaceholderText("Run 'Start Analysis' or 'Import Existing Scan Results' to load files.")
        self.text_view = QPlainTextEdit()
        self.text_view.setReadOnly(True)
        self.text_view.setStyleSheet('font-family: "Consolas", monospace; font-size: 12px;')
        self.hex_view = QPlainTextEdit()
        self.hex_view.setReadOnly(True)
        self.hex_view.setStyleSheet('font-family: "Consolas", monospace; font-size: 12px;')

        self.tabs.addTab(self.image_preview_lbl, "Photo Preview")
        self.tabs.addTab(self.meta_view, "File Metadata")
        self.tabs.addTab(self.text_view, "Text Preview")
        self.tabs.addTab(self.hex_view, "Hex View")
        preview_card.body_layout.addWidget(self.tabs, 1)
        splitter.addWidget(preview_card)
        splitter.setSizes([520, 500])
        root.addWidget(splitter, 1)

    def load_analysis_results(self, summary: AnalysisSummary) -> None:
        self._image_name = Path(summary.image_path).name
        self._files = list(summary.discovered_files)
        self.header_lbl.setText(f"{self._image_name} — {len(self._files)} file record(s)")
        self._build_tree()

    def _build_tree(self) -> None:
        self.tree.clear()
        if not self._image_name:
            return
        query = self.search_input.text().strip().lower()
        status = self.status_filter.currentText()

        root_node = QTreeWidgetItem([self._image_name, "Image", "—", "Read-Only"])
        existing_node = QTreeWidgetItem(["Existing Files", "Folder", "—", "Allocated"])
        deleted_node = QTreeWidgetItem(["Deleted Files", "Folder", "—", "Unallocated"])

        for f in self._files:
            if status != "All" and f.status != status:
                continue
            if query and query not in f.name.lower() and query not in f.path.lower():
                continue
            item = QTreeWidgetItem([f.name, f.category, format_bytes(f.size_bytes), f.status])
            item.setData(0, Qt.ItemDataRole.UserRole, f)
            if f.status == "Deleted":
                deleted_node.addChild(item)
            else:
                existing_node.addChild(item)

        root_node.addChild(existing_node)
        root_node.addChild(deleted_node)
        self.tree.addTopLevelItem(root_node)
        self.tree.expandAll()

    def _on_item_selected(self, current: QTreeWidgetItem | None, _prev: QTreeWidgetItem | None) -> None:
        if not current:
            return
        f = current.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(f, DiscoveredFile):
            return
        self.header_lbl.setText(f"{f.name} ({f.status})")
        self.meta_view.setPlainText(
            f"Name:                {f.name}\n"
            f"Path:                {f.path}\n"
            f"File System:         {f.file_system}\n"
            f"Partition:           {f.partition_number}\n"
            f"Inode / Meta Addr:   {f.inode}\n"
            f"Category:            {f.category} ({f.extension or 'none'})\n"
            f"Size:                {format_bytes(f.size_bytes)} ({f.size_bytes:,} bytes)\n"
            f"Status:              {f.status}\n"
            f"Created (UTC):       {f.created_at or 'Unknown'}\n"
            f"Modified (UTC):      {f.modified_at or 'Unknown'}\n"
            f"Accessed (UTC):      {f.accessed_at or 'Unknown'}\n"
            f"Recovery Assessment: {f.recovery_status}\n"
            f"Assessment Reason:   {f.recovery_reason}"
        )

        # Load real preview if the file exists locally (cached carved or imported file)
        p = Path(f.path)
        if p.exists() and p.is_file():
            ext = p.suffix.lower()
            if ext in (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"):
                pix = QPixmap(str(p))
                if not pix.isNull():
                    self.image_preview_lbl.setPixmap(
                        pix.scaled(420, 420, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    )
                    self.tabs.setCurrentWidget(self.image_preview_lbl)
                else:
                    self.image_preview_lbl.clear()
                    self.image_preview_lbl.setText("Image could not be decoded (possibly corrupted).")
            else:
                self.image_preview_lbl.clear()
                self.image_preview_lbl.setText(f"No inline image preview for '{ext or 'file'}'.")
            try:
                self.text_view.setPlainText(preview_file(p, mode="text", max_bytes=16384).content)
                self.hex_view.setPlainText(preview_file(p, mode="hex", max_bytes=4096).content)
            except OSError as exc:
                self.text_view.setPlainText(f"Unable to read preview: {exc}")
                self.hex_view.clear()
        else:
            self.image_preview_lbl.clear()
            self.image_preview_lbl.setText("Preview available after file extraction or import.")
            self.text_view.clear()
            self.hex_view.clear()
