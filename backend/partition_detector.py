"""Partition metadata model, CIM parser, and pure-Python MBR/GPT image parser."""

from __future__ import annotations

import struct
from dataclasses import dataclass

from backend.raw_image_reader import RawImageReader
from utils.formatters import UNKNOWN, clean_str, format_bytes

_MBR_TYPE_NAMES = {
    0x01: "FAT12",
    0x04: "FAT16 (<32MB)",
    0x06: "FAT16",
    0x07: "NTFS / exFAT",
    0x0B: "FAT32 (CHS)",
    0x0C: "FAT32 (LBA)",
    0x0E: "FAT16 (LBA)",
    0x83: "Linux (EXT)",
    0xEE: "GPT Protective MBR",
    0xEF: "EFI System",
}


@dataclass(frozen=True)
class PartitionInfo:
    """Represents a single partition/volume mapped to a physical disk or image."""

    disk_number: int
    partition_number: int
    drive_letter: str
    file_system: str
    size_bytes: int | None
    used_bytes: int | None
    free_bytes: int | None
    offset_bytes: int | None
    partition_type: str
    is_boot: bool = False
    is_system: bool = False
    label: str = UNKNOWN
    start_sector: int | None = None
    end_sector: int | None = None

    @property
    def size_display(self) -> str:
        return format_bytes(self.size_bytes)

    @property
    def used_display(self) -> str:
        return format_bytes(self.used_bytes)

    @property
    def free_display(self) -> str:
        return format_bytes(self.free_bytes)


def parse_partition_record(raw: dict) -> PartitionInfo:
    """Convert a raw CIM partition+volume dictionary into a PartitionInfo object."""
    disk_num = int(raw.get("DiskNumber", -1))
    part_num = int(raw.get("PartitionNumber", -1))
    letter_raw = raw.get("DriveLetter")
    drive_letter = f"{str(letter_raw).strip().upper()}:" if letter_raw and str(letter_raw).strip() else UNKNOWN

    size_val = _to_int_or_none(raw.get("Size"))
    free_val = _to_int_or_none(raw.get("SizeRemaining"))
    used_val = None
    if size_val is not None and free_val is not None and size_val >= free_val:
        used_val = size_val - free_val

    return PartitionInfo(
        disk_number=disk_num,
        partition_number=part_num,
        drive_letter=drive_letter,
        file_system=clean_str(raw.get("FileSystem")),
        size_bytes=size_val,
        used_bytes=used_val,
        free_bytes=free_val,
        offset_bytes=_to_int_or_none(raw.get("Offset")),
        partition_type=clean_str(raw.get("Type")),
        is_boot=bool(raw.get("IsBoot", False)),
        is_system=bool(raw.get("IsSystem", False)),
        label=clean_str(raw.get("FileSystemLabel")),
    )


def sniff_filesystem_type(boot_sector: bytes) -> str:
    """Identify filesystem type from a partition or volume boot sector."""
    if len(boot_sector) < 512:
        return UNKNOWN
    if boot_sector[3:11] == b"NTFS    ":
        return "NTFS"
    if boot_sector[3:11] == b"EXFAT   ":
        return "exFAT"
    if boot_sector[82:90] == b"FAT32   ":
        return "FAT32"
    if boot_sector[54:62] == b"FAT16   ":
        return "FAT16"
    if boot_sector[54:62] == b"FAT12   ":
        return "FAT12"
    return UNKNOWN


def detect_partitions_in_raw_image(image_path: str, sector_size: int = 512) -> tuple[str, list[PartitionInfo]]:
    """Detect MBR, GPT, or single-filesystem layout directly from a RAW image file."""
    with RawImageReader(image_path, sector_size=sector_size) as reader:
        if reader.size_bytes < sector_size:
            return "Unknown", []

        mbr = reader.read_sectors(0, 1)
        if mbr[510:512] != b"\x55\xaa":
            return "No Partition Table", []

        # Parse 4 primary MBR entries
        entries = [mbr[446 + i * 16 : 462 + i * 16] for i in range(4)]
        has_gpt = any(e[4] == 0xEE for e in entries)

        if has_gpt and reader.size_bytes >= sector_size * 2:
            gpt_hdr = reader.read_sectors(1, 1)
            if gpt_hdr[:8] == b"EFI PART":
                part_lba = struct.unpack_from("<Q", gpt_hdr, 72)[0]
                num_parts = struct.unpack_from("<I", gpt_hdr, 80)[0]
                entry_size = struct.unpack_from("<I", gpt_hdr, 84)[0]
                table_bytes = reader.read_at(part_lba * sector_size, min(num_parts * entry_size, 128 * 128))
                parts: list[PartitionInfo] = []
                for idx in range(num_parts):
                    off = idx * entry_size
                    if off + 128 > len(table_bytes):
                        break
                    rec = table_bytes[off : off + entry_size]
                    type_guid = rec[:16]
                    if type_guid == b"\x00" * 16:
                        continue
                    first_lba, last_lba = struct.unpack_from("<QQ", rec, 32)
                    name = rec[56:128].decode("utf-16-le", errors="ignore").rstrip("\x00").strip() or UNKNOWN
                    start_off = first_lba * sector_size
                    size_b = (last_lba - first_lba + 1) * sector_size
                    fs = sniff_filesystem_type(reader.read_at(start_off, 512))
                    parts.append(
                        PartitionInfo(
                            disk_number=0,
                            partition_number=len(parts) + 1,
                            drive_letter=UNKNOWN,
                            file_system=fs,
                            size_bytes=size_b,
                            used_bytes=None,
                            free_bytes=None,
                            offset_bytes=start_off,
                            partition_type="GPT Partition",
                            label=name,
                            start_sector=first_lba,
                            end_sector=last_lba,
                        )
                    )
                return "GPT", parts

        # Standard MBR partitions
        parts = []
        for idx, e in enumerate(entries, start=1):
            ptype = e[4]
            if ptype == 0:
                continue
            start_lba, sector_count = struct.unpack_from("<II", e, 8)
            start_off = start_lba * sector_size
            size_b = sector_count * sector_size
            fs = sniff_filesystem_type(reader.read_at(start_off, 512))
            if fs == UNKNOWN:
                fs = _MBR_TYPE_NAMES.get(ptype, f"0x{ptype:02X}")
            parts.append(
                PartitionInfo(
                    disk_number=0,
                    partition_number=idx,
                    drive_letter=UNKNOWN,
                    file_system=fs,
                    size_bytes=size_b,
                    used_bytes=None,
                    free_bytes=None,
                    offset_bytes=start_off,
                    partition_type=_MBR_TYPE_NAMES.get(ptype, f"Type 0x{ptype:02X}"),
                    is_boot=(e[0] == 0x80),
                    start_sector=start_lba,
                    end_sector=start_lba + sector_count - 1 if sector_count else start_lba,
                )
            )

        if parts:
            return "MBR", parts

        # Fallback: check single-filesystem image (no partition table)
        fs = sniff_filesystem_type(mbr)
        if fs != UNKNOWN:
            return "Superfloppy (Single FS)", [
                PartitionInfo(
                    disk_number=0,
                    partition_number=1,
                    drive_letter=UNKNOWN,
                    file_system=fs,
                    size_bytes=reader.size_bytes,
                    used_bytes=None,
                    free_bytes=None,
                    offset_bytes=0,
                    partition_type="Single Filesystem",
                    start_sector=0,
                    end_sector=(reader.size_bytes // sector_size) - 1,
                )
            ]

        return "Unknown", []


def _to_int_or_none(value: object) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
