"""Complete production Settings page with persistent JSON config and live diagnostics."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QVBoxLayout,
    QWidget,
)

from backend.core.config import (
    APP_NAME,
    APP_PLATFORM,
    APP_PUBLISHER,
    APP_SUBTITLE,
    APP_VERSION,
    CACHE_DIR,
    DB_PATH,
    DEFAULT_IMAGES_DIR,
    DEFAULT_RECOVERY_DIR,
    LOGS_DIR,
    SETTINGS_FILE,
    UPDATE_MANIFEST_URL,
    USER_DATA_DIR,
    get_resource_path,
)
from backend.dependency_checker import check_all_dependencies
from frontend.components.widgets import CardFrame, InfoBanner, PageHeader
from utils.formatters import format_bytes


def _default_prefs() -> dict:
    return {
        "theme": "Obsidian Emerald (Dark)",
        "language": "English",
        "confirm_close_active": True,
        "default_images_dir": str(DEFAULT_IMAGES_DIR),
        "default_recovery_dir": str(DEFAULT_RECOVERY_DIR),
        "auto_cleanup_cache": True,
        "performance_mode": "Balanced",
        "thumbnail_quality": "Medium",
        "lazy_thumbnails": True,
        "default_scan_mode": "Deep Scan",
        "validate_recovered_files": True,
        "default_hash": "SHA-256",
        "verify_after_acquisition": True,
        "audit_logging": True,
        "auto_check_updates": False,
    }


def _load_prefs() -> dict:
    prefs = _default_prefs()
    if SETTINGS_FILE.is_file():
        try:
            loaded = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                prefs.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass
    return prefs


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for p in path.rglob("*"):
        try:
            if p.is_file():
                total += p.stat().st_size
        except OSError:
            pass
    return total


class SettingsPage(QWidget):
    """Production Settings page separated into clean tabs with real persistence."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._prefs = _load_prefs()

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 24)
        root.setSpacing(14)

        root.addWidget(
            PageHeader(
                "Settings",
                "Configure storage, performance, forensic engines, security policies, and updates.",
            )
        )

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_general_tab(), "General")
        self.tabs.addTab(self._build_storage_tab(), "Storage & Cache")
        self.tabs.addTab(self._build_performance_tab(), "Performance")
        self.tabs.addTab(self._build_engines_tab(), "Forensic Engines")
        self.tabs.addTab(self._build_security_tab(), "Security & Privacy")
        self.tabs.addTab(self._build_updates_tab(), "Updates")
        self.tabs.addTab(self._build_help_about_tab(), "Help & About")
        root.addWidget(self.tabs, 1)

        btn_row = QHBoxLayout()
        restore_btn = QPushButton("Restore Defaults")
        restore_btn.setObjectName("SecondaryButton")
        restore_btn.clicked.connect(self._restore_defaults)
        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._save_settings)
        btn_row.addWidget(restore_btn)
        btn_row.addStretch()
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        card = CardFrame()
        form = QFormLayout()
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Obsidian Emerald (Dark)"])
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["English"])
        self.confirm_close_chk = QCheckBox("Confirm before closing during active acquisition or scan")
        self.confirm_close_chk.setChecked(bool(self._prefs["confirm_close_active"]))
        form.addRow("UI Theme:", self.theme_combo)
        form.addRow("Language:", self.lang_combo)
        card.body_layout.addLayout(form)
        card.body_layout.addWidget(self.confirm_close_chk)
        lay.addWidget(card)
        lay.addStretch()
        return w

    def _build_storage_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        card = CardFrame()
        form = QFormLayout()

        self.db_lbl = QLineEdit(str(DB_PATH))
        self.db_lbl.setReadOnly(True)

        self.img_dir_input = QLineEdit(str(self._prefs["default_images_dir"]))
        img_btn = QPushButton("Browse...")
        img_btn.setObjectName("SecondaryButton")
        img_btn.clicked.connect(lambda: self._browse_dir(self.img_dir_input))
        img_row = QHBoxLayout()
        img_row.addWidget(self.img_dir_input, 1)
        img_row.addWidget(img_btn)

        self.rec_dir_input = QLineEdit(str(self._prefs["default_recovery_dir"]))
        rec_btn = QPushButton("Browse...")
        rec_btn.setObjectName("SecondaryButton")
        rec_btn.clicked.connect(lambda: self._browse_dir(self.rec_dir_input))
        rec_row = QHBoxLayout()
        rec_row.addWidget(self.rec_dir_input, 1)
        rec_row.addWidget(rec_btn)

        cache_bytes = _dir_size_bytes(CACHE_DIR)
        try:
            free_bytes = shutil.disk_usage(USER_DATA_DIR).free
        except OSError:
            free_bytes = 0
        self.cache_lbl = QLabel(f"{format_bytes(cache_bytes)}  |  Free space: {format_bytes(free_bytes)}")

        form.addRow("SQLite Case Database:", self.db_lbl)
        form.addRow("Default Forensic Image Folder:", img_row)
        form.addRow("Default Recovery Folder:", rec_row)
        form.addRow("Temporary Cache:", self.cache_lbl)
        card.body_layout.addLayout(form)

        self.auto_clean_chk = QCheckBox("Automatically clean temporary staging cache after leaving analysis")
        self.auto_clean_chk.setChecked(bool(self._prefs["auto_cleanup_cache"]))
        card.body_layout.addWidget(self.auto_clean_chk)

        act_row = QHBoxLayout()
        open_data_btn = QPushButton("Open App Data Folder")
        open_data_btn.setObjectName("SecondaryButton")
        open_data_btn.clicked.connect(lambda: self._open_dir(USER_DATA_DIR))
        open_logs_btn = QPushButton("Open Logs Folder")
        open_logs_btn.setObjectName("SecondaryButton")
        open_logs_btn.clicked.connect(lambda: self._open_dir(LOGS_DIR))
        clear_cache_btn = QPushButton("Clear Temporary Cache")
        clear_cache_btn.setObjectName("DangerOutlineButton")
        clear_cache_btn.clicked.connect(self._clear_cache)
        act_row.addWidget(open_data_btn)
        act_row.addWidget(open_logs_btn)
        act_row.addWidget(clear_cache_btn)
        act_row.addStretch()
        card.body_layout.addLayout(act_row)

        lay.addWidget(card)
        lay.addStretch()
        return w

    def _build_performance_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        card = CardFrame()
        form = QFormLayout()
        self.perf_combo = QComboBox()
        self.perf_combo.addItems(["Automatic", "Balanced", "Low-Memory"])
        self.perf_combo.setCurrentText(str(self._prefs["performance_mode"]))
        self.thumb_combo = QComboBox()
        self.thumb_combo.addItems(["Small", "Medium", "Large"])
        self.thumb_combo.setCurrentText(str(self._prefs["thumbnail_quality"]))
        self.scan_mode_combo = QComboBox()
        self.scan_mode_combo.addItems(["Quick Scan", "Detailed Scan", "Deep Scan"])
        self.scan_mode_combo.setCurrentText(str(self._prefs["default_scan_mode"]))
        form.addRow("Performance Mode:", self.perf_combo)
        form.addRow("Thumbnail Quality:", self.thumb_combo)
        form.addRow("Default Scan Mode:", self.scan_mode_combo)
        card.body_layout.addLayout(form)

        self.lazy_chk = QCheckBox("Enable lazy thumbnail loading for large galleries")
        self.lazy_chk.setChecked(bool(self._prefs["lazy_thumbnails"]))
        self.validate_chk = QCheckBox("Validate recovered file headers and structures")
        self.validate_chk.setChecked(bool(self._prefs["validate_recovered_files"]))
        card.body_layout.addWidget(self.lazy_chk)
        card.body_layout.addWidget(self.validate_chk)
        lay.addWidget(card)
        lay.addStretch()
        return w

    def _build_engines_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        card = CardFrame()
        hdr_row = QHBoxLayout()
        hdr_row.addWidget(QLabel("Installed Forensic Engines & Dependencies"))
        hdr_row.addStretch()
        run_btn = QPushButton("Run Diagnostics")
        run_btn.setObjectName("PrimaryButton")
        run_btn.clicked.connect(self._run_diagnostics)
        hdr_row.addWidget(run_btn)
        card.body_layout.addLayout(hdr_row)

        self.diag_table = QTableWidget(0, 4)
        self.diag_table.setHorizontalHeaderLabels(["Component", "Type", "Status", "Purpose"])
        self.diag_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.diag_table.verticalHeader().setVisible(False)
        self.diag_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        card.body_layout.addWidget(self.diag_table, 1)
        lay.addWidget(card, 1)
        self._run_diagnostics()
        return w

    def _run_diagnostics(self) -> None:
        deps = check_all_dependencies()
        rows = [(d.name, d.kind, "Available" if d.available else "Missing", d.purpose) for d in deps]
        rows.append(("sqlite3", "Builtin", sqlite3.sqlite_version, "Local SQLite case database"))
        self.diag_table.setRowCount(len(rows))
        for r, (name, kind, status, purpose) in enumerate(rows):
            self.diag_table.setItem(r, 0, QTableWidgetItem(name))
            self.diag_table.setItem(r, 1, QTableWidgetItem(kind))
            self.diag_table.setItem(r, 2, QTableWidgetItem(status))
            self.diag_table.setItem(r, 3, QTableWidgetItem(purpose))

    def _build_security_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(
            InfoBanner(
                "Locked Read-Only Evidence Policy",
                "Original evidence protection is enforced permanently and cannot be disabled. "
                "FORENSIC performs 100% local processing with telemetry disabled.",
                kind="safety",
            )
        )
        card = CardFrame()
        for text in (
            "Enforce strictly read-only source disk access (Locked)",
            "Block recovery output onto the original evidence device (Locked)",
            "Disable all telemetry and external data uploads (Locked)",
        ):
            chk = QCheckBox(text)
            chk.setChecked(True)
            chk.setEnabled(False)
            card.body_layout.addWidget(chk)

        form = QFormLayout()
        self.hash_combo = QComboBox()
        self.hash_combo.addItems(["SHA-256", "SHA-256 + MD5", "SHA-256 + SHA-1 + MD5"])
        self.hash_combo.setCurrentText(str(self._prefs["default_hash"]))
        form.addRow("Default Hash Algorithm:", self.hash_combo)
        card.body_layout.addLayout(form)

        self.verify_chk = QCheckBox("Verify image integrity automatically after acquisition")
        self.verify_chk.setChecked(bool(self._prefs["verify_after_acquisition"]))
        self.audit_chk = QCheckBox("Enable local SQLite audit logging")
        self.audit_chk.setChecked(bool(self._prefs["audit_logging"]))
        card.body_layout.addWidget(self.verify_chk)
        card.body_layout.addWidget(self.audit_chk)
        lay.addWidget(card)
        lay.addStretch()
        return w

    def _build_updates_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        card = CardFrame()
        card.body_layout.addWidget(QLabel(f"Installed Version: {APP_NAME} v{APP_VERSION} ({APP_PLATFORM})"))
        status_text = (
            f"Update Server: {UPDATE_MANIFEST_URL}"
            if UPDATE_MANIFEST_URL
            else "Update Server: Not configured yet (official website release pending)."
        )
        self.update_status_lbl = QLabel(status_text)
        self.update_status_lbl.setObjectName("MutedLabel")
        card.body_layout.addWidget(self.update_status_lbl)

        self.auto_update_chk = QCheckBox("Check for updates automatically when online")
        self.auto_update_chk.setChecked(bool(self._prefs["auto_check_updates"]))
        self.auto_update_chk.setEnabled(bool(UPDATE_MANIFEST_URL))
        card.body_layout.addWidget(self.auto_update_chk)

        chk_btn = QPushButton("Check for Updates")
        chk_btn.setObjectName("SecondaryButton")
        chk_btn.clicked.connect(self._check_updates)
        card.body_layout.addWidget(chk_btn, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(card)
        lay.addStretch()
        return w

    def _check_updates(self) -> None:
        if not UPDATE_MANIFEST_URL:
            QMessageBox.information(
                self,
                "Update Server Not Configured",
                f"You are running {APP_NAME} v{APP_VERSION}.\n\n"
                "Automatic online updates are not configured yet until the official website is published.",
            )
            return
        QMessageBox.information(self, "Updates", f"Checking {UPDATE_MANIFEST_URL} is ready once hosted.")

    def _build_help_about_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        help_card = CardFrame()
        h_row = QHBoxLayout()
        manual_btn = QPushButton("Open User Manual (PDF)")
        manual_btn.setObjectName("PrimaryButton")
        manual_btn.clicked.connect(self._open_manual)
        h_row.addWidget(manual_btn)
        h_row.addStretch()
        help_card.body_layout.addLayout(h_row)
        lay.addWidget(help_card)

        about_card = CardFrame()
        about_lbl = QLabel(
            f"<b>{APP_NAME}</b><br>{APP_SUBTITLE}<br><br>"
            f"<b>Version:</b> {APP_VERSION}<br>"
            f"<b>Developer:</b> {APP_PUBLISHER}<br>"
            f"<b>Platform:</b> {APP_PLATFORM}<br><br>"
            "<b>Third-Party Technologies:</b> Python, PySide6 (LGPL), The Sleuth Kit / pytsk3 (CPL/Apache), "
            "libewf (LGPL), Pillow, pypdf, psutil, SQLite."
        )
        about_lbl.setWordWrap(True)
        about_card.body_layout.addWidget(about_lbl)
        lay.addWidget(about_card)
        lay.addStretch()
        return w

    def _open_manual(self) -> None:
        manual = get_resource_path("FORENSIC_User_Manual.pdf")
        if manual.is_file():
            os.startfile(str(manual))
        else:
            QMessageBox.warning(self, "Manual Not Found", f"User manual PDF not found:\n{manual}")

    def _browse_dir(self, target: QLineEdit) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Folder", target.text())
        if folder:
            target.setText(folder)

    def _open_dir(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(str(path))

    def _clear_cache(self) -> None:
        reply = QMessageBox.question(
            self,
            "Clear Temporary Cache",
            f"Delete temporary cache files inside:\n{CACHE_DIR}\n\n"
            "(Your forensic images and exported recovered files will NOT be touched.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        if CACHE_DIR.exists():
            for item in CACHE_DIR.iterdir():
                try:
                    if item.is_file() or item.is_symlink():
                        item.unlink(missing_ok=True)
                    elif item.is_dir():
                        shutil.rmtree(item, ignore_errors=True)
                except OSError:
                    pass
        try:
            free_bytes = shutil.disk_usage(USER_DATA_DIR).free
        except OSError:
            free_bytes = 0
        self.cache_lbl.setText(f"0 B  |  Free space: {format_bytes(free_bytes)}")
        QMessageBox.information(self, "Cache Cleared", "Temporary cache has been cleared.")

    def _restore_defaults(self) -> None:
        self._prefs = _default_prefs()
        self.img_dir_input.setText(self._prefs["default_images_dir"])
        self.rec_dir_input.setText(self._prefs["default_recovery_dir"])
        self.auto_clean_chk.setChecked(True)
        self.confirm_close_chk.setChecked(True)
        self.perf_combo.setCurrentText("Balanced")
        self.thumb_combo.setCurrentText("Medium")
        self.scan_mode_combo.setCurrentText("Deep Scan")
        self.lazy_chk.setChecked(True)
        self.validate_chk.setChecked(True)
        self.hash_combo.setCurrentText("SHA-256")
        self.verify_chk.setChecked(True)
        self.audit_chk.setChecked(True)

    def _save_settings(self) -> None:
        data = {
            "theme": self.theme_combo.currentText(),
            "language": self.lang_combo.currentText(),
            "confirm_close_active": self.confirm_close_chk.isChecked(),
            "default_images_dir": self.img_dir_input.text().strip(),
            "default_recovery_dir": self.rec_dir_input.text().strip(),
            "auto_cleanup_cache": self.auto_clean_chk.isChecked(),
            "performance_mode": self.perf_combo.currentText(),
            "thumbnail_quality": self.thumb_combo.currentText(),
            "lazy_thumbnails": self.lazy_chk.isChecked(),
            "default_scan_mode": self.scan_mode_combo.currentText(),
            "validate_recovered_files": self.validate_chk.isChecked(),
            "default_hash": self.hash_combo.currentText(),
            "verify_after_acquisition": self.verify_chk.isChecked(),
            "audit_logging": self.audit_chk.isChecked(),
            "auto_check_updates": self.auto_update_chk.isChecked(),
        }
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        QMessageBox.information(self, "Settings Saved", f"Preferences saved to:\n{SETTINGS_FILE}")
