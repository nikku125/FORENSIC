"""Unit tests for utils.storage_validator."""

from __future__ import annotations

import tempfile
import unittest

from backend.exceptions import SafetyViolationError
from utils.storage_validator import get_free_space_bytes, validate_destination_storage


class TestStorageValidator(unittest.TestCase):
    def test_free_space_positive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertGreater(get_free_space_bytes(tmp), 0)

    def test_rejects_impossibly_large_requirement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SafetyViolationError):
                validate_destination_storage(tmp, required_bytes=10**20)


if __name__ == "__main__":
    unittest.main()
