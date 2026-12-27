"""Unit tests for backend.session_manager."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.session_manager import SessionManager, SessionState


class TestSessionManager(unittest.TestCase):
    def test_image_freshness_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "ev.dd"
            img.write_bytes(b"ABCD")
            st = img.stat()
            mgr = SessionManager(Path(tmp) / "session.json")
            state = SessionState(
                last_image_path=str(img),
                last_image_size=st.st_size,
                last_image_mtime=st.st_mtime,
            )
            mgr.save(state)
            ok, _ = mgr.check_image_freshness(mgr.load())
            self.assertTrue(ok)

            img.write_bytes(b"ABCDEFGH")
            ok, msg = mgr.check_image_freshness(state)
            self.assertFalse(ok)
            self.assertIn("changed", msg.lower())


if __name__ == "__main__":
    unittest.main()
