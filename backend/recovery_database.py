"""SQLite persistence for recovered files."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.core.config import DB_PATH
from backend.database.db_manager import DatabaseManager
from backend.file_carver import CarvedFileRecord


class RecoveryDatabase:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or DB_PATH
        DatabaseManager(self.db_path).initialize_schema()

    def save_carved_records(self, case_id: str, records: list[CarvedFileRecord]) -> None:
        if not records:
            return
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        with sqlite3.connect(self.db_path) as conn:
            conn.executemany(
                """
                INSERT INTO recovered_files (
                    id, case_id, original_path, file_name, file_type,
                    size_bytes, status, destination_path, sha256_hash, recovered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        f"REC-{uuid.uuid4().hex[:10].upper()}",
                        case_id,
                        f"offset:{r.source_offset_bytes}",
                        r.filename,
                        r.category,
                        r.size_bytes,
                        r.validation_status,
                        r.output_path,
                        r.sha256,
                        now,
                    )
                    for r in records
                ],
            )
