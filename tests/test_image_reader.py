"""Unit tests for Phase 4 image format detection and RawImageReader."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.e01_image_reader import E01_SIGNATURE
from backend.image_reader import detect_image_format
from backend.raw_image_reader import RawImageReader


class TestImageReader(unittest.TestCase):
    def test_detects_e01_by_signature_not_extension(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fake_ext.dd"
            p.write_bytes(E01_SIGNATURE + b"\x00" * 16)
            self.assertEqual(detect_image_format(p), "E01")

    def test_detects_raw_dd_and_reads_sectors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.dd"
            p.write_bytes((b"X" * 512) + (b"Y" * 512))
            self.assertEqual(detect_image_format(p), "DD")
            with RawImageReader(p) as r:
                self.assertEqual(r.read_sectors(1, 1), b"Y" * 512)


if __name__ == "__main__":
    unittest.main()
