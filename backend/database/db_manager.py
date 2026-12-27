"""SQLite database manager for local forensic case management.

Phase 1 initializes the database schema cleanly and provides read-only stub
methods. Full CRUD persistence will be connected to UI workflows in Phase 2.
"""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path

from backend.core.config import DB_PATH


class DatabaseManager:
    """Manages local SQLite storage for forensic cases, images, and logs."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or DB_PATH

    def initialize_schema(self) -> None:
        """Create core tables if they do not already exist."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    examiner TEXT NOT NULL,
                    description TEXT,
                    status TEXT NOT NULL DEFAULT 'Open',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS forensic_images (
                    id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    source_device TEXT NOT NULL,
                    image_path TEXT NOT NULL,
                    image_format TEXT NOT NULL,
                    compression_level TEXT,
                    md5_hash TEXT,
                    sha256_hash TEXT,
                    verified INTEGER NOT NULL DEFAULT 0,
                    size_bytes INTEGER,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (case_id) REFERENCES cases(id)
                );

                CREATE TABLE IF NOT EXISTS recovered_files (
                    id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    original_path TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    file_type TEXT,
                    size_bytes INTEGER,
                    status TEXT NOT NULL,
                    destination_path TEXT,
                    sha256_hash TEXT,
                    recovered_at TEXT NOT NULL,
                    FOREIGN KEY (case_id) REFERENCES cases(id)
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT,
                    action TEXT NOT NULL,
                    details TEXT,
                    timestamp TEXT NOT NULL
                );
                """
            )
