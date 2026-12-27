"""Page 1: Dashboard — displays real SQLite counts and primary forensic actions."""

from __future__ import annotations

import sqlite3
import subprocess

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pathlib import Path

from backend.core.config import DB_PATH
from utils.formatters import format_bytes
from frontend.components.widgets import (
    ActionHeroCard,
    CardFrame,
    InfoBanner,
    PageHeader,
    StatCard,
)


def _fetch_counts() -> tuple[int, int, int, list[tuple[str, str, str, str]]]:
    if not DB_PATH.exists():
        return 0, 0, 0, []
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cases = conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
            images = conn.execute("SELECT COUNT(*) FROM forensic_images").fetchone()[0]
            rows = conn.execute(
                "SELECT destination_path FROM recovered_files WHERE destination_path IS NOT NULL"
            ).fetchall()
            recovered = 0
            for (dest,) in rows:
                dest_str = str(dest)
                if "data\\cache" in dest_str.lower() or "data/cache" in dest_str.lower():
                    continue
                if Path(dest_str).is_file():
                    recovered += 1
            logs = conn.execute(
                "SELECT timestamp, COALESCE(case_id, '—'), action, COALESCE(details, '') "
                "FROM audit_logs ORDER BY id DESC LIMIT 10"
            ).fetchall()
            return int(cases), int(images), int(recovered), logs
    except sqlite3.Error:
        return 0, 0, 0, []


class DashboardPage(QWidget):
    """Main landing page highlighting primary forensic workflows with real DB metrics."""

    navigate_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 24)
        root.setSpacing(18)

        root.addWidget(
            PageHeader(
                "Forensic Operations Dashboard",
                "Unified acquisition, analysis, and deleted file recovery workspace.",
            )
        )

        root.addWidget(
            InfoBanner(
                "Read-Only Evidence Policy",
                "Source storage devices are opened strictly in read-only mode. "
                "All metrics below come directly from your local SQLite case database.",
                kind="safety",
            )
        )

        hero_row = QHBoxLayout()
        hero_row.setSpacing(18)
        hero_row.addWidget(
            ActionHeroCard(
                "Create Image",
                "Acquire bit-stream forensic images from real connected storage devices "
                "with MD5/SHA-1/SHA-256 hash verification.",
                "Open Create Forensic Image",
                "image",
                lambda: self.navigate_requested.emit("create_image"),
            ),
            1,
        )
        hero_row.addWidget(
            ActionHeroCard(
                "Analyse Image",
                "Load forensic images to inspect partitions, file systems, metadata, "
                "and evidence artifacts.",
                "Open Analyse Forensic Image",
                "analyse",
                lambda: self.navigate_requested.emit("analyse_image"),
            ),
            1,
        )
        root.addLayout(hero_row)

        cases_cnt, images_cnt, rec_cnt, logs = _fetch_counts()
        stats_grid = QGridLayout()
        stats_grid.setSpacing(14)

        cases_card = StatCard("Cases", str(cases_cnt), "Click to view cases & images", "history")
        cases_card.setCursor(Qt.CursorShape.PointingHandCursor)
        cases_card.setToolTip("Click to view all cases and where their images are stored")
        cases_card.mousePressEvent = lambda e: self._show_cases_dialog()
        stats_grid.addWidget(cases_card, 0, 0)

        images_card = StatCard("Forensic Images", str(images_cnt), "Click to view storage paths", "image")
        images_card.setCursor(Qt.CursorShape.PointingHandCursor)
        images_card.setToolTip("Click to view all forensic images and open their folders")
        images_card.mousePressEvent = lambda e: self._show_images_dialog()
        stats_grid.addWidget(images_card, 0, 1)

        stats_grid.addWidget(StatCard("Recovered Files", str(rec_cnt), "Exported to laptop", "recovered"), 0, 2)
        stats_grid.addWidget(StatCard("Disk Access Mode", "Read-Only", "Destructive ops blocked", "lock"), 0, 3)
        root.addLayout(stats_grid)

        shortcuts_card = CardFrame()
        s_title = QLabel("Quick Modules")
        s_title.setObjectName("SectionTitle")
        shortcuts_card.body_layout.addWidget(s_title)
        s_row = QHBoxLayout()
        s_row.setSpacing(10)
        for key, label in [
            ("direct_recovery", "Direct Data Recovery"),
            ("file_explorer", "File Explorer & Preview"),
            ("recovered_files", "Recovered Files"),
            ("reports", "Forensic Reports"),
        ]:
            btn = QPushButton(label)
            btn.setObjectName("SecondaryButton")
            btn.clicked.connect(lambda checked, k=key: self.navigate_requested.emit(k))
            s_row.addWidget(btn)
        s_row.addStretch()
        shortcuts_card.body_layout.addLayout(s_row)
        root.addWidget(shortcuts_card)

        activity_card = CardFrame()
        a_title = QLabel("Recent Audit Activity")
        a_title.setObjectName("SectionTitle")
        activity_card.body_layout.addWidget(a_title)

        table = QTableWidget(len(logs), 4)
        table.setHorizontalHeaderLabels(["Timestamp", "Case ID", "Action", "Details"])
        table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().setVisible(False)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setMaximumHeight(220)
        for r, (ts, case_id, action, details) in enumerate(logs):
            table.setItem(r, 0, QTableWidgetItem(str(ts)))
            table.setItem(r, 1, QTableWidgetItem(str(case_id)))
            table.setItem(r, 2, QTableWidgetItem(str(action)))
            table.setItem(r, 3, QTableWidgetItem(str(details)))
        activity_card.body_layout.addWidget(table)

        if not logs:
            empty = QLabel("No audit activity recorded yet.")
            empty.setObjectName("MutedLabel")
            activity_card.body_layout.addWidget(empty)

        root.addWidget(activity_card)

        footer_lbl = QLabel("FORENSIC v1.0.0  •  Developed by Nikhil Nayak  •  Copyright © 2026 Nikhil Nayak. All rights reserved.")
        footer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer_lbl.setStyleSheet("color: #6E7681; font-size: 11px; padding-top: 4px;")
        root.addWidget(footer_lbl)
        root.addStretch()

    def _show_cases_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Cases & Linked Forensic Images")
        dlg.resize(980, 420)
        dlg.setStyleSheet("background-color: #0D1117; color: #E6EDF3;")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        hdr = QLabel("All Cases — Which Case Owns Which Image & Where It Is Stored")
        hdr.setStyleSheet("font-size: 14px; font-weight: 700; color: #F0F6FC;")
        lay.addWidget(hdr)

        rows: list[tuple] = []
        if DB_PATH.exists():
            try:
                with sqlite3.connect(DB_PATH) as conn:
                    rows = conn.execute(
                        """
                        SELECT c.id, c.name, c.examiner, c.status, c.created_at,
                               COALESCE(i.image_path, '—'), COALESCE(i.size_bytes, 0)
                        FROM cases c
                        LEFT JOIN forensic_images i ON i.case_id = c.id
                        ORDER BY c.created_at DESC
                        """
                    ).fetchall()
            except sqlite3.Error:
                rows = []

        tbl = QTableWidget(len(rows), 6)
        tbl.setHorizontalHeaderLabels(["Case ID", "Case Name", "Examiner", "Status", "Image Size", "Image Path (Exists)"])
        tbl.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        tbl.verticalHeader().setVisible(False)
        tbl.setAlternatingRowColors(True)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        for r, (cid, name, examiner, status, _created, img_path, sz) in enumerate(rows):
            exists_lbl = ""
            if img_path and img_path != "—":
                exists_lbl = "  [FOUND]" if Path(str(img_path)).is_file() else "  [MISSING]"
            tbl.setItem(r, 0, QTableWidgetItem(str(cid)))
            tbl.setItem(r, 1, QTableWidgetItem(str(name or "—")))
            tbl.setItem(r, 2, QTableWidgetItem(str(examiner or "—")))
            tbl.setItem(r, 3, QTableWidgetItem(str(status or "—")))
            tbl.setItem(r, 4, QTableWidgetItem(format_bytes(int(sz or 0)) if sz else "—"))
            tbl.setItem(r, 5, QTableWidgetItem(f"{img_path}{exists_lbl}"))
        lay.addWidget(tbl, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        open_btn = QPushButton("Open Selected Image Folder")
        open_btn.setObjectName("SecondaryButton")

        def _open_selected() -> None:
            sel = tbl.currentRow()
            if sel < 0:
                return
            img_path = str(rows[sel][5] or "")
            if img_path and img_path != "—" and Path(img_path).exists():
                subprocess.Popen(["explorer", "/select,", str(Path(img_path))])

        open_btn.clicked.connect(_open_selected)
        del_btn = QPushButton("Delete Selected Record")
        del_btn.setObjectName("DangerOutlineButton")

        def _delete_selected_image() -> None:
            sel = tbl.currentRow()
            if sel < 0:
                return
            cid = str(rows[sel][0] or "")
            img_path = str(rows[sel][5] or "")
            reply = QMessageBox.question(
                dlg,
                "Delete Image Record",
                f"Remove forensic image record for case '{cid}' from the database?\n\n(The actual .dd file on disk will NOT be deleted.)",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute(
                    "DELETE FROM forensic_images WHERE case_id = ? AND image_path = ?",
                    (cid, img_path),
                )
            tbl.removeRow(sel)
            rows.pop(sel)

        del_btn.clicked.connect(_delete_selected_image)
        close_btn = QPushButton("Close")
        close_btn.setObjectName("PrimaryButton")
        close_btn.clicked.connect(dlg.accept)
        btn_row.addWidget(del_btn)
        btn_row.addWidget(open_btn)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)
        dlg.exec()

    def _show_images_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Forensic Images — Storage Locations & Verification")
        dlg.resize(1020, 420)
        dlg.setStyleSheet("background-color: #0D1117; color: #E6EDF3;")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        hdr = QLabel("All Recorded Forensic Images")
        hdr.setStyleSheet("font-size: 14px; font-weight: 700; color: #F0F6FC;")
        lay.addWidget(hdr)

        rows: list[tuple] = []
        if DB_PATH.exists():
            try:
                with sqlite3.connect(DB_PATH) as conn:
                    rows = conn.execute(
                        """
                        SELECT case_id, source_device, image_format, size_bytes, verified, image_path, created_at
                        FROM forensic_images
                        ORDER BY created_at DESC
                        """
                    ).fetchall()
            except sqlite3.Error:
                rows = []

        tbl = QTableWidget(len(rows), 6)
        tbl.setHorizontalHeaderLabels(["Case ID", "Source Device", "Format", "Size", "Verified", "Stored Path (Exists)"])
        tbl.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        tbl.verticalHeader().setVisible(False)
        tbl.setAlternatingRowColors(True)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        for r, (cid, src_dev, fmt, sz, verified, img_path, _created) in enumerate(rows):
            exists_lbl = "  [FOUND]" if img_path and Path(str(img_path)).is_file() else "  [MISSING]"
            tbl.setItem(r, 0, QTableWidgetItem(str(cid or "—")))
            tbl.setItem(r, 1, QTableWidgetItem(str(src_dev or "—")))
            tbl.setItem(r, 2, QTableWidgetItem(str(fmt or "—")))
            tbl.setItem(r, 3, QTableWidgetItem(format_bytes(int(sz or 0))))
            tbl.setItem(r, 4, QTableWidgetItem("Yes" if verified else "No"))
            tbl.setItem(r, 5, QTableWidgetItem(f"{img_path}{exists_lbl}"))
        lay.addWidget(tbl, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        open_btn = QPushButton("Open Selected Folder")
        open_btn.setObjectName("SecondaryButton")

        def _open_selected() -> None:
            sel = tbl.currentRow()
            if sel < 0:
                return
            img_path = str(rows[sel][5] or "")
            if img_path and Path(img_path).exists():
                subprocess.Popen(["explorer", "/select,", str(Path(img_path))])

        open_btn.clicked.connect(_open_selected)
        del_btn = QPushButton("Delete Selected Record")
        del_btn.setObjectName("DangerOutlineButton")

        def _delete_selected_image() -> None:
            sel = tbl.currentRow()
            if sel < 0:
                return
            cid = str(rows[sel][0] or "")
            img_path = str(rows[sel][5] or "")
            reply = QMessageBox.question(
                dlg,
                "Delete Image Record",
                f"Remove forensic image record for case '{cid}' from the database?\n\n(The actual .dd file on disk will NOT be deleted.)",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute(
                    "DELETE FROM forensic_images WHERE case_id = ? AND image_path = ?",
                    (cid, img_path),
                )
            tbl.removeRow(sel)
            rows.pop(sel)

        del_btn.clicked.connect(_delete_selected_image)
        close_btn = QPushButton("Close")
        close_btn.setObjectName("PrimaryButton")
        close_btn.clicked.connect(dlg.accept)
        btn_row.addWidget(del_btn)
        btn_row.addWidget(open_btn)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)
        dlg.exec()
