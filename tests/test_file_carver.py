"""End-to-end carving test with a real ZIP embedded in a mock RAW image."""

from __future__ import annotations

import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from backend.file_carver import carve_raw_image
from utils.hash_utils import sha256_bytes


class TestFileCarver(unittest.TestCase):
    def test_carves_embedded_zip_with_matching_sha256(self) -> None:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as zf:
            zf.writestr("evidence.txt", "CARVED_CONTENT_OK")
        zip_bytes = buf.getvalue()
        expected_hash = sha256_bytes(zip_bytes)

        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "mock.dd"
            # Embed ZIP inside padding bytes simulating unallocated space
            img.write_bytes((b"\x00" * 1024) + zip_bytes + (b"\x00" * 1024))
            out_dir = Path(tmp) / "carved"

            records = carve_raw_image(img, out_dir, extensions={".zip"})
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].source_offset_bytes, 1024)
            self.assertEqual(records[0].sha256, expected_hash)
            self.assertEqual(records[0].validation_status, "Extracted and format validated")


if __name__ == "__main__":
    unittest.main()
