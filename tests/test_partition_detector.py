"""Unit tests for pure-Python MBR partition detection and filesystem sniffing."""

from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from backend.partition_detector import detect_partitions_in_raw_image, sniff_filesystem_type


class TestPartitionDetector(unittest.TestCase):
    def test_sniff_ntfs_and_fat32(self) -> None:
        ntfs = bytearray(512)
        ntfs[3:11] = b"NTFS    "
        self.assertEqual(sniff_filesystem_type(bytes(ntfs)), "NTFS")

        fat32 = bytearray(512)
        fat32[82:90] = b"FAT32   "
        self.assertEqual(sniff_filesystem_type(bytes(fat32)), "FAT32")

    def test_detect_mbr_partition(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "mbr_test.dd"
            data = bytearray(512 * 10)
            # MBR signature
            data[510:512] = b"\x55\xaa"
            # Entry 1: bootable NTFS at LBA 2, 4 sectors
            data[446] = 0x80
            data[450] = 0x07
            struct.pack_into("<II", data, 454, 2, 4)
            # NTFS boot sector at LBA 2
            data[2 * 512 + 3 : 2 * 512 + 11] = b"NTFS    "
            img.write_bytes(data)

            scheme, parts = detect_partitions_in_raw_image(str(img))
            self.assertEqual(scheme, "MBR")
            self.assertEqual(len(parts), 1)
            self.assertEqual(parts[0].file_system, "NTFS")
            self.assertEqual(parts[0].start_sector, 2)
            self.assertEqual(parts[0].end_sector, 5)


if __name__ == "__main__":
    unittest.main()
