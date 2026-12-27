"""Unit tests for backend.recoverability_checker and backend.file_classifier."""

from __future__ import annotations

import unittest

from backend.file_classifier import classify_file
from backend.recoverability_checker import assess_recoverability


class TestRecoverabilityAndClassifier(unittest.TestCase):
    def test_deleted_metadata_only(self) -> None:
        res = assess_recoverability(is_deleted=True, has_data_runs=False)
        self.assertEqual(res.status, "Metadata only")

    def test_deleted_reallocated(self) -> None:
        res = assess_recoverability(is_deleted=True, has_data_runs=True, blocks_reallocated=True)
        self.assertEqual(res.status, "Potentially partially recoverable")

    def test_deleted_likely_recoverable(self) -> None:
        res = assess_recoverability(is_deleted=True, has_data_runs=True, blocks_reallocated=False)
        self.assertEqual(res.status, "Likely recoverable")

    def test_file_classifier(self) -> None:
        cat, _ = classify_file("photo.JPG")
        self.assertEqual(cat, "Images")
        cat, _ = classify_file("report.pdf")
        self.assertEqual(cat, "Documents")
        cat, _ = classify_file("archive.unknownext")
        self.assertEqual(cat, "Other files")


if __name__ == "__main__":
    unittest.main()
