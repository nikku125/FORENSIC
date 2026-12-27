"""Unit tests for backend.e01_image_writer."""

from __future__ import annotations

import unittest
from pathlib import Path

from backend.e01_image_writer import check_e01_availability, normalize_e01_base_path


class TestE01ImageWriter(unittest.TestCase):
    def test_availability_check_returns_structured_status(self) -> None:
        status = check_e01_availability()
        self.assertIsInstance(status.available, bool)
        self.assertTrue(len(status.detail) > 0)

    def test_normalize_e01_base_path_strips_duplicate_extensions(self) -> None:
        self.assertEqual(
            normalize_e01_base_path(r"C:\Users\Nikhil\Pictures\pen 32\evidence_image"),
            Path(r"C:\Users\Nikhil\Pictures\pen 32\evidence_image"),
        )
        self.assertEqual(
            normalize_e01_base_path(r"C:\Users\Nikhil\Pictures\pen 32\evidence_image.E01"),
            Path(r"C:\Users\Nikhil\Pictures\pen 32\evidence_image"),
        )
        self.assertEqual(
            normalize_e01_base_path(r"C:\Users\Nikhil\Pictures\pen 32\evidence_image.E01.E01"),
            Path(r"C:\Users\Nikhil\Pictures\pen 32\evidence_image"),
        )


if __name__ == "__main__":
    unittest.main()
