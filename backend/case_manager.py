"""SQLite case and acquisition history persistence manager."""

from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from backend.core.config import DB_PATH
from backend.database.db_manager import DatabaseManager
from utils.logger import get_logger

logger = get_logger("case_manager")


@dataclass(frozen=True)
class CaseMetadata:
    """Optional case metadata supplied by the user during acquisition."""

    case_number: str = ""
    evidence_number: str = ""
    examiner: str = ""
    description: str = ""
    notes: str = ""


class CaseManager:
    """Persists forensic cases, image acquisitions, and audit logs to SQLite."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or DB_PATH
        DatabaseManager(self.db_path).initialize_schema()

    def record_acquisition(
        self,
        *,
        case_meta: CaseMetadata,
        source_device: str,
        image_path: str,
        image_format: str,
        compression_level: str,
        md5_hash: str | None,
        sha256_hash: str | None,
        verified: bool,
        size_bytes: int,
    ) -> str:
        """Store an acquisition record and optional case entry in SQLite."""
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        case_id = case_meta.case_number.strip() or f"AUTO-{uuid.uuid4().hex[:8].upper()}"
        image_id = f"IMG-{uuid.uuid4().hex[:10].upper()}"

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO cases (id, name, examiner, description, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    case_meta.evidence_number.strip() or case_id,
                    case_meta.examiner.strip() or "Unspecified",
                    case_meta.description.strip(),
                    "Verified" if verified else "Unverified",
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO forensic_images (
                    id, case_id, source_device, image_path, image_format,
                    compression_level, md5_hash, sha256_hash, verified, size_bytes, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    image_id,
                    case_id,
                    source_device,
                    image_path,
                    image_format,
                    compression_level,
                    md5_hash,
                    sha256_hash,
                    1 if verified else 0,
                    size_bytes,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_logs (case_id, action, details, timestamp)
                VALUES (?, ?, ?, ?)
                """,
                (
                    case_id,
                    "IMAGE_CREATED",
                    f"{image_format} acquisition '{Path(image_path).name}' (verified={verified})",
                    now,
                ),
            )

        logger.info("Recorded acquisition %s for case %s in SQLite.", image_id, case_id)
        return image_id
