"""Unit tests for backend.destination_validator."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.destination_validator import validate_recovery_destination
from backend.exceptions import SafetyViolationError


class TestDestinationValidator(unittest.TestCase):
    def test_blocks_source_image_file_as_destination(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "source.dd"
            img.write_bytes(b"DATA")
            with self.assertRaises(SafetyViolationError):
                validate_recovery_destination(img, img)

    def test_allows_valid_output_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "source.dd"
            img.write_bytes(b"DATA")
            out = Path(tmp) / "recovered_out"
            validate_recovery_destination(out, img, required_bytes=16)
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
