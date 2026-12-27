"""Unit tests for backend.file_preview."""

from __future__ import annotations

import unittest

from backend.file_preview import preview_bytes


class TestFilePreview(unittest.TestCase):
    def test_text_preview_truncation(self) -> None:
        res = preview_bytes(b"A" * 100, mode="text", max_bytes=32)
        self.assertTrue(res.truncated)
        self.assertEqual(res.bytes_read, 32)
        self.assertEqual(res.content, "A" * 32)

    def test_hex_preview(self) -> None:
        res = preview_bytes(b"Hello", mode="hex")
        self.assertFalse(res.truncated)
        self.assertIn("48 65 6C 6C 6F", res.content)
        self.assertIn("|Hello|", res.content)


if __name__ == "__main__":
    unittest.main()
