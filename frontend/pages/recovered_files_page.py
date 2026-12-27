"""Page 6: Recovered Files — backed by real SQLite `recovered_files` table."""

from __future__ import annotations

import sqlite3

from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from backend.core.config import DB_PATH
from frontend.components.widgets import CardFrame, PageHeader
from utils.formatters import format_bytes


class RecoveredFilesPage(QWidget):
    """Displays real recovered evidence records stored in SQLite."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 24)
        root.setSpacing(16)

        root.addWidget(
            PageHeader(
                "Recovered Files",
                "Review exported files, separate-drive destinations, and SHA-256 verification status.",
            )
        )

        card = CardFrame()
        top_row = QHBoxLayout()
        self.title_lbl = QLabel("Exported Items (0)")
        self.title_lbl.setObjectName("SectionTitle")
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setObjectName("SecondaryButton")
        refresh_btn.clicked.connect(self.load_records)
        top_row.addWidget(self.title_lbl)
        top_row.addStretch()
        top_row.addWidget(refresh_btn)
        card.body_layout.addLayout(top_row)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["File Name", "Type", "Size", "Status", "Destination Path", "SHA-256"]
        )
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        card.body_layout.addWidget(self.table)

        self.empty_lbl = QLabel("No recovered files recorded in the local database yet.")
        self.empty_lbl.setObjectName("MutedLabel")
        card.body_layout.addWidget(self.empty_lbl)

        root.addWidget(card)
        root.addStretch()
        self.load_records()

    def load_records(self) -> None:
        rows = []
        if DB_PATH.exists():
            try:
                with sqlite3.connect(DB_PATH) as conn:
                    rows = conn.execute(
                        "SELECT file_name, COALESCE(file_type, 'Unknown'), size_bytes, status, "
                        "COALESCE(destination_path, ''), COALESCE(sha256_hash, '') "
                        "FROM recovered_files ORDER BY recovered_at DESC"
                    ).fetchall()
            except sqlite3.Error:
                rows = []

        self.title_lbl.setText(f"Exported Items ({len(rows)})")
        self.table.setRowCount(len(rows))
        self.empty_lbl.setVisible(len(rows) == 0)
        for r, (name, ftype, size_b, status, dest, sha) in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(str(name)))
            self.table.setItem(r, 1, QTableWidgetItem(str(ftype)))
            self.table.setItem(r, 2, QTableWidgetItem(format_bytes(size_b)))
            self.table.setItem(r, 3, QTableWidgetItem(str(status)))
            self.table.setItem(r, 4, QTableWidgetItem(str(dest)))
            self.table.setItem(r, 5, QTableWidgetItem(str(sha)))
