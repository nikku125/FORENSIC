"""Unit tests for backend.disk_detector and partition parsing."""

from __future__ import annotations

import json
import unittest

from backend.disk_detector import parse_disk_records


class TestDiskDetector(unittest.TestCase):
    def test_parse_multiple_devices_and_partitions(self) -> None:
        sample = [
            {
                "Number": 0,
                "DevicePath": r"\\.\PhysicalDrive0",
                "FriendlyName": "Samsung SSD 980 PRO",
                "Manufacturer": "Samsung",
                "Model": "MZ-V8P1T0",
                "SerialNumber": "S69ENX0T123456",
                "Size": 1000204886016,
                "LogicalSector": 512,
                "PartitionStyle": "GPT",
                "BusType": "NVMe",
                "MediaType": "SSD",
                "IsSystem": True,
                "IsBoot": True,
                "Partitions": [
                    {
                        "DiskNumber": 0,
                        "PartitionNumber": 3,
                        "DriveLetter": "C",
                        "Size": 500000000000,
                        "SizeRemaining": 200000000000,
                        "FileSystem": "NTFS",
                        "FileSystemLabel": "Windows",
                        "Offset": 536870912,
                        "Type": "Basic",
                        "IsBoot": True,
                        "IsSystem": False,
                    }
                ],
            },
            {
                "Number": 1,
                "DevicePath": r"\\.\PhysicalDrive1",
                "FriendlyName": "USB Flash Drive",
                "Manufacturer": None,
                "Model": "",
                "SerialNumber": None,
                "Size": 64000000000,
                "LogicalSector": 512,
                "PartitionStyle": "MBR",
                "BusType": "USB",
                "MediaType": "Unspecified",
                "IsSystem": False,
                "IsBoot": False,
                "Partitions": [],
            },
        ]

        devices = parse_disk_records(json.dumps(sample))
        self.assertEqual(len(devices), 2)

        d0 = devices[0]
        self.assertEqual(d0.physical_drive_number, 0)
        self.assertTrue(d0.is_system_disk)
        self.assertEqual(d0.drive_letters, ["C:"])
        self.assertEqual(d0.used_bytes, 300000000000)
        self.assertEqual(d0.free_bytes, 200000000000)
        self.assertEqual(d0.partition_style, "GPT")

        # Verify unavailable fields are reported as "Unknown", never fabricated
        d1 = devices[1]
        self.assertEqual(d1.manufacturer, "Unknown")
        self.assertEqual(d1.model, "Unknown")
        self.assertEqual(d1.serial_number, "Unknown")
        self.assertEqual(d1.connection_type, "USB")
        self.assertEqual(d1.drive_letters_display, "Unknown")

    def test_empty_output_returns_empty_list(self) -> None:
        self.assertEqual(parse_disk_records(""), [])
        self.assertEqual(parse_disk_records("   "), [])


if __name__ == "__main__":
    unittest.main()
