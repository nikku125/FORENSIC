"""Unit tests for backend.file_validator."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from backend.file_validator import validate_recovered_file


class TestFileValidator(unittest.TestCase):
    def test_valid_zip_and_docx_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            zp = Path(tmp) / "test.zip"
            with zipfile.ZipFile(zp, "w") as zf:
                zf.writestr("word/document.xml", "<w:document/>")
            res = validate_recovered_file(zp)
            self.assertEqual(res.status, "Extracted and format validated")
            self.assertEqual(res.detected_extension, ".docx")

    def test_corrupted_file_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.zip"
            bad.write_bytes(b"NOT_A_ZIP_FILE")
            res = validate_recovered_file(bad)
            self.assertEqual(res.status, "Corrupted")


if __name__ == "__main__":
    unittest.main()
