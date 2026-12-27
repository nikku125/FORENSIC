"""Append-only local SQLite audit trail with optional hash export.

Note: Local audit logs are NOT independently authenticated or tamper-proof.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.core.config import DB_PATH
from backend.database.db_manager import DatabaseManager


class AuditLogger:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or DB_PATH
        DatabaseManager(self.db_path).initialize_schema()

    def log_event(self, action: str, details: str = "", case_id: str | None = None) -> str:
        """Append an audit event and return its unique operation ID."""
        op_id = f"OP-{uuid.uuid4().hex[:10].upper()}"
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        payload = f"[{op_id}] {details}"
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            conn.execute(
                "INSERT INTO audit_logs (case_id, action, details, timestamp) VALUES (?, ?, ?, ?)",
                (case_id, action, payload, now),
            )
            conn.commit()
        return op_id

    def fetch_entries(self, limit: int = 200) -> list[dict]:
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            rows = conn.execute(
                "SELECT id, case_id, action, details, timestamp FROM audit_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {"id": r[0], "case_id": r[1], "action": r[2], "details": r[3], "timestamp": r[4]}
            for r in rows
        ]

    def export_json(self, output_path: str | Path) -> tuple[Path, str]:
        """Export audit log entries as JSON along with a SHA-256 checksum."""
        entries = self.fetch_entries(limit=10000)
        text = json.dumps(
            {
                "disclaimer": "Local audit logs are not independently authenticated or tamper-proof.",
                "entries": entries,
            },
            indent=2,
        )
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return out, digest
