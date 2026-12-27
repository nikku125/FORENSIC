"""Unit tests for backend.audit_logger."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.audit_logger import AuditLogger


class TestAuditLogger(unittest.TestCase):
    def test_log_and_export_with_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "audit.db"
            logger = AuditLogger(db)
            op_id = logger.log_event("TEST_EVENT", "Unit test entry", case_id="CASE-1")
            self.assertTrue(op_id.startswith("OP-"))
            entries = logger.fetch_entries()
            self.assertEqual(len(entries), 1)
            out, digest = logger.export_json(Path(tmp) / "audit.json")
            self.assertTrue(out.exists())
            self.assertEqual(len(digest), 64)


if __name__ == "__main__":
    unittest.main()
