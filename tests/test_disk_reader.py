"""Unit tests for backend.disk_reader using temporary image files."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.disk_reader import ReadOnlyDiskReader, is_physical_device_path
from backend.exceptions import DeviceNotFoundError, SectorAlignmentError


class TestDiskReader(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.img_path = Path(self._tmp.name) / "mock_disk.dd"
        # Create 4 sectors of 512 bytes each with distinct patterns
        payload = (b"A" * 512) + (b"B" * 512) + (b"C" * 512) + (b"D" * 512)
        self.img_path.write_bytes(payload)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_is_physical_device_path(self) -> None:
        self.assertTrue(is_physical_device_path(r"\\.\PhysicalDrive0"))
        self.assertTrue(is_physical_device_path(r"\\.\physicaldrive2"))
        self.assertFalse(is_physical_device_path(str(self.img_path)))

    def test_read_sectors_and_close_handle(self) -> None:
        reader = ReadOnlyDiskReader(str(self.img_path), default_sector_size=512)
        with reader:
            self.assertTrue(reader.is_open)
            self.assertEqual(reader.disk_size_bytes, 2048)
            sector1 = reader.read_sectors(1, 1)
            self.assertEqual(sector1, b"B" * 512)
            sectors23 = reader.read_sectors(2, 2)
            self.assertEqual(sectors23, (b"C" * 512) + (b"D" * 512))
        self.assertFalse(reader.is_open)

    def test_read_bytes_unaligned_and_aligned(self) -> None:
        with ReadOnlyDiskReader(str(self.img_path), default_sector_size=512) as reader:
            data = reader.read_bytes(510, 4, require_alignment=False)
            self.assertEqual(data, b"AABB")
            with self.assertRaises(SectorAlignmentError):
                reader.read_bytes(10, 512, require_alignment=True)

    def test_missing_file_raises(self) -> None:
        missing = str(Path(self._tmp.name) / "does_not_exist.dd")
        with self.assertRaises(DeviceNotFoundError):
            with ReadOnlyDiskReader(missing):
                pass


if __name__ == "__main__":
    unittest.main()
