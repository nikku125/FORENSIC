"""Unit tests for utils.safe_paths."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from utils.safe_paths import resolve_safe_output_path, sanitize_filename


class TestSafePaths(unittest.TestCase):
    def test_sanitize_reserved_windows_names(self) -> None:
        self.assertEqual(sanitize_filename("CON.txt"), "_CON.txt")
        self.assertEqual(sanitize_filename("nul"), "_nul")

    def test_blocks_traversal_outside_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            out = resolve_safe_output_path(root, "../../evil.txt")
            self.assertTrue(out.is_relative_to(root))
            self.assertEqual(out.name, "evil.txt")

    def test_renames_on_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "file.txt").write_bytes(b"1")
            alt = resolve_safe_output_path(root, "file.txt", rename_on_conflict=True)
            self.assertEqual(alt.name, "file_1.txt")


if __name__ == "__main__":
    unittest.main()
