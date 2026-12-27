"""Unit tests for backend.forensic_image_source."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.forensic_image_source import ForensicImageSource


class TestDataSource(unittest.TestCase):
    def test_forensic_image_source_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "src.dd"
            p.write_bytes(b"0123456789ABCDEF")
            with ForensicImageSource(p) as src:
                self.assertEqual(src.size_bytes, 16)
                self.assertEqual(src.read_at(4, 6), b"456789")


if __name__ == "__main__":
    unittest.main()
