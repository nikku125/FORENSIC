"""Page 7: Case History — backed by real SQLite `cases` table."""

from __future__ import annotations

import sqlite3

from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from backend.core.config import DB_PATH
from frontend.components.widgets import CardFrame, PageHeader


class CaseHistoryPage(QWidget):
    """Displays real forensic cases stored in the local SQLite database."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 24)
        root.setSpacing(16)

        root.addWidget(
            PageHeader(
                "Case History",
                "View local SQLite forensic cases, examiners, statuses, and timestamps.",
            )
        )

        card = CardFrame()
        bar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by case ID, name, or examiner...")
        self.search_input.textChanged.connect(self._populate)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setObjectName("SecondaryButton")
        refresh_btn.clicked.connect(self.load_cases)
        bar.addWidget(self.search_input, 1)
        bar.addWidget(refresh_btn)
        card.body_layout.addLayout(bar)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Case ID", "Case Name", "Examiner", "Description", "Status", "Last Updated"]
        )
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        card.body_layout.addWidget(self.table)

        self.empty_lbl = QLabel("No cases recorded yet. Complete a forensic acquisition to create a case entry.")
        self.empty_lbl.setObjectName("MutedLabel")
        card.body_layout.addWidget(self.empty_lbl)

        root.addWidget(card)
        root.addStretch()

        self._all_rows: list[tuple] = []
        self.load_cases()

    def load_cases(self) -> None:
        self._all_rows = []
        if DB_PATH.exists():
            try:
                with sqlite3.connect(DB_PATH) as conn:
                    self._all_rows = conn.execute(
                        "SELECT id, name, examiner, COALESCE(description, ''), status, updated_at "
                        "FROM cases ORDER BY updated_at DESC"
                    ).fetchall()
            except sqlite3.Error:
                self._all_rows = []
        self._populate()

    def _populate(self) -> None:
        q = self.search_input.text().strip().lower()
        rows = [
            r for r in self._all_rows
            if not q or q in str(r[0]).lower() or q in str(r[1]).lower() or q in str(r[2]).lower()
        ]
        self.table.setRowCount(len(rows))
        self.empty_lbl.setVisible(len(rows) == 0)
        for r, (cid, name, examiner, desc, status, updated) in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(str(cid)))
            self.table.setItem(r, 1, QTableWidgetItem(str(name)))
            self.table.setItem(r, 2, QTableWidgetItem(str(examiner)))
            self.table.setItem(r, 3, QTableWidgetItem(str(desc)))
            self.table.setItem(r, 4, QTableWidgetItem(str(status)))
            self.table.setItem(r, 5, QTableWidgetItem(str(updated)))
