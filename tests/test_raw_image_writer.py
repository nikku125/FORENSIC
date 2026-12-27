"""Unit tests for backend.raw_image_writer."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.exceptions import SafetyViolationError
from backend.raw_image_writer import write_raw_image


class TestRawImageWriter(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.src = Path(self._tmp.name) / "source.bin"
        self.src.write_bytes(bytes(range(256)) * 20)  # 5120 bytes (10 sectors)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_byte_for_byte_copy(self) -> None:
        dest = Path(self._tmp.name) / "out.dd"
        res = write_raw_image(str(self.src), dest, chunk_size=1024, use_md5=True, use_sha1=True, use_sha256=True)
        self.assertTrue(res.completed)
        self.assertFalse(res.cancelled)
        self.assertEqual(dest.read_bytes(), self.src.read_bytes())
        self.assertIsNotNone(res.hashes.md5)
        self.assertIsNotNone(res.hashes.sha1)
        self.assertIsNotNone(res.hashes.sha256)

    def test_refuses_overwrite(self) -> None:
        dest = Path(self._tmp.name) / "exists.dd"
        dest.write_bytes(b"existing")
        with self.assertRaises(SafetyViolationError):
            write_raw_image(str(self.src), dest)

    def test_cancel_marks_incomplete(self) -> None:
        dest = Path(self._tmp.name) / "cancel.dd"
        calls = 0

        def _cancel() -> bool:
            nonlocal calls
            calls += 1
            return calls > 1

        res = write_raw_image(str(self.src), dest, chunk_size=512, cancel_check=_cancel)
        self.assertFalse(res.completed)
        self.assertTrue(res.cancelled)
        self.assertTrue(res.output_path.endswith(".incomplete"))
        self.assertTrue(Path(res.output_path).exists())


if __name__ == "__main__":
    unittest.main()
