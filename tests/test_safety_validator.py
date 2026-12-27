"""Unit tests for backend.safety_validator."""

from __future__ import annotations

import unittest

from backend.disk_detector import StorageDevice
from backend.exceptions import SafetyViolationError
from backend.partition_detector import PartitionInfo
from backend.safety_validator import (
    get_system_disk_warning,
    validate_destination_not_on_source,
    validate_read_only_access_request,
)


def _make_device(drive_letter: str, is_system: bool = False) -> StorageDevice:
    part = PartitionInfo(
        disk_number=0,
        partition_number=1,
        drive_letter=drive_letter,
        file_system="NTFS",
        size_bytes=500_000_000_000,
        used_bytes=200_000_000_000,
        free_bytes=300_000_000_000,
        offset_bytes=1_048_576,
        partition_type="Basic",
        is_system=is_system,
    )
    return StorageDevice(
        physical_drive_number=0,
        device_path=r"\\.\PhysicalDrive0",
        device_name="Test SSD",
        manufacturer="TestCorp",
        model="TC-1",
        serial_number="SN-123",
        capacity_bytes=500_000_000_000,
        logical_sector_size=512,
        partition_style="GPT",
        connection_type="NVMe",
        media_type="SSD",
        is_system_disk=is_system,
        is_boot_disk=is_system,
        partitions=[part],
    )


class TestSafetyValidator(unittest.TestCase):
    def test_blocks_destination_on_same_source_drive(self) -> None:
        dev = _make_device("C:", is_system=True)
        with self.assertRaises(SafetyViolationError):
            validate_destination_not_on_source(dev, r"C:\ForensicOutput")

    def test_allows_destination_on_separate_drive(self) -> None:
        dev = _make_device("C:", is_system=True)
        validate_destination_not_on_source(dev, r"E:\ForensicOutput")

    def test_requires_explicit_user_confirmation(self) -> None:
        with self.assertRaises(SafetyViolationError):
            validate_read_only_access_request(r"\\.\PhysicalDrive1", confirmed_by_user=False)
        validate_read_only_access_request(r"\\.\PhysicalDrive1", confirmed_by_user=True)

    def test_system_disk_warning(self) -> None:
        self.assertIsNotNone(get_system_disk_warning(_make_device("C:", is_system=True)))
        self.assertIsNone(get_system_disk_warning(_make_device("E:", is_system=False)))


if __name__ == "__main__":
    unittest.main()
