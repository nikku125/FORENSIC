"""Indexed SQLite persistence for forensic analysis runs, partitions, and files."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.core.config import DB_PATH
from backend.metadata_extractor import DiscoveredFile
from backend.partition_detector import PartitionInfo


class AnalysisDatabase:
    """Manages local SQLite tables for analysis results with indexes and pagination."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS analysis_runs (
                    id TEXT PRIMARY KEY,
                    image_path TEXT NOT NULL,
                    image_format TEXT NOT NULL,
                    partition_scheme TEXT,
                    scan_mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    total_files INTEGER NOT NULL DEFAULT 0,
                    deleted_files INTEGER NOT NULL DEFAULT 0,
                    started_at TEXT NOT NULL,
                    completed_at TEXT
                );

                CREATE TABLE IF NOT EXISTS analysis_partitions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    partition_number INTEGER NOT NULL,
                    label TEXT,
                    partition_type TEXT,
                    file_system TEXT,
                    start_sector INTEGER,
                    end_sector INTEGER,
                    offset_bytes INTEGER,
                    size_bytes INTEGER,
                    FOREIGN KEY (run_id) REFERENCES analysis_runs(id)
                );

                CREATE TABLE IF NOT EXISTS discovered_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    partition_number INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    path TEXT NOT NULL,
                    extension TEXT,
                    category TEXT,
                    size_bytes INTEGER,
                    file_system TEXT,
                    inode TEXT,
                    status TEXT,
                    created_at TEXT,
                    modified_at TEXT,
                    accessed_at TEXT,
                    recovery_status TEXT,
                    recovery_reason TEXT,
                    FOREIGN KEY (run_id) REFERENCES analysis_runs(id)
                );

                CREATE INDEX IF NOT EXISTS idx_discovered_run ON discovered_files(run_id);
                CREATE INDEX IF NOT EXISTS idx_discovered_status ON discovered_files(status);
                CREATE INDEX IF NOT EXISTS idx_discovered_category ON discovered_files(category);
                """
            )

    def create_run(self, image_path: str, image_format: str, scan_mode: str) -> str:
        run_id = f"RUN-{uuid.uuid4().hex[:10].upper()}"
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO analysis_runs (id, image_path, image_format, scan_mode, status, started_at) "
                "VALUES (?, ?, ?, ?, 'Running', ?)",
                (run_id, image_path, image_format, scan_mode, now),
            )
        return run_id

    def save_partitions(self, run_id: str, partition_scheme: str, partitions: list[PartitionInfo]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE analysis_runs SET partition_scheme = ? WHERE id = ?",
                (partition_scheme, run_id),
            )
            conn.executemany(
                """
                INSERT INTO analysis_partitions (
                    run_id, partition_number, label, partition_type, file_system,
                    start_sector, end_sector, offset_bytes, size_bytes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run_id, p.partition_number, p.label, p.partition_type, p.file_system,
                        p.start_sector, p.end_sector, p.offset_bytes, p.size_bytes,
                    )
                    for p in partitions
                ],
            )

    def save_files_batch(self, run_id: str, files: list[DiscoveredFile]) -> None:
        if not files:
            return
        with sqlite3.connect(self.db_path) as conn:
            conn.executemany(
                """
                INSERT INTO discovered_files (
                    run_id, partition_number, name, path, extension, category,
                    size_bytes, file_system, inode, status, created_at, modified_at,
                    accessed_at, recovery_status, recovery_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run_id, f.partition_number, f.name, f.path, f.extension, f.category,
                        f.size_bytes, f.file_system, f.inode, f.status, f.created_at, f.modified_at,
                        f.accessed_at, f.recovery_status, f.recovery_reason,
                    )
                    for f in files
                ],
            )

    def finalize_run(self, run_id: str, status: str, total_files: int, deleted_files: int) -> None:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE analysis_runs SET status = ?, total_files = ?, deleted_files = ?, completed_at = ? "
                "WHERE id = ?",
                (status, total_files, deleted_files, now, run_id),
            )
