"""Unit tests for backend.duplicate_detector."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.duplicate_detector import DuplicateDetector


class TestDuplicateDetector(unittest.TestCase):
    def test_detects_identical_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f1 = Path(tmp) / "a.bin"
            f2 = Path(tmp) / "b.bin"
            f3 = Path(tmp) / "c.bin"
            f1.write_bytes(b"SAME_DATA")
            f2.write_bytes(b"SAME_DATA")
            f3.write_bytes(b"DIFF_DATA")

            det = DuplicateDetector()
            dup1, _, _ = det.register_or_find(f1)
            dup2, _, existing = det.register_or_find(f2)
            dup3, _, _ = det.register_or_find(f3)

            self.assertFalse(dup1)
            self.assertTrue(dup2)
            self.assertEqual(existing, str(f1))
            self.assertFalse(dup3)


if __name__ == "__main__":
    unittest.main()
