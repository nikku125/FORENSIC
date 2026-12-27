"""Destination storage space and filesystem limit validators."""

from __future__ import annotations

import ctypes
import shutil
from pathlib import Path

from backend.exceptions import SafetyViolationError

FAT32_MAX_FILE_SIZE = (4 * 1024 * 1024 * 1024) - 1  # 4 GiB - 1 byte


def get_free_space_bytes(path: str | Path) -> int:
    """Return available free bytes for the drive containing `path`."""
    target = Path(path)
    probe = target if target.exists() else target.parent
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    usage = shutil.disk_usage(probe)
    return int(usage.free)


def get_filesystem_name(path: str | Path) -> str:
    """Return the filesystem type (e.g. NTFS, FAT32, exFAT) on Windows, or 'Unknown'."""
    drive = Path(path).drive
    if not drive:
        return "Unknown"
    root = f"{drive}\\"
    try:
        fs_name_buf = ctypes.create_unicode_buffer(64)
        ok = ctypes.windll.kernel32.GetVolumeInformationW(
            root,
            None,
            0,
            None,
            None,
            None,
            fs_name_buf,
            ctypes.sizeof(fs_name_buf),
        )
        if ok and fs_name_buf.value:
            return fs_name_buf.value
    except Exception:  # noqa: BLE001
        pass
    return "Unknown"


def validate_destination_storage(
    destination_dir: str | Path,
    required_bytes: int,
    image_format: str = "DD",
    segment_size_bytes: int | None = None,
) -> None:
    """Validate destination free space and FAT32 single-file size limits."""
    dest = Path(destination_dir)
    if not dest.exists():
        dest.mkdir(parents=True, exist_ok=True)

    free_bytes = get_free_space_bytes(dest)
    if required_bytes > 0 and free_bytes < required_bytes:
        raise SafetyViolationError(
            f"Insufficient free space on destination '{dest}'. "
            f"Required: {required_bytes:,} bytes, Available: {free_bytes:,} bytes."
        )

    fs_name = get_filesystem_name(dest).upper()
    if fs_name == "FAT32":
        max_chunk = segment_size_bytes if (image_format.upper() == "E01" and segment_size_bytes) else required_bytes
        if max_chunk > FAT32_MAX_FILE_SIZE:
            raise SafetyViolationError(
                "Destination filesystem is FAT32, which cannot store files larger than 4 GB. "
                "Use NTFS/exFAT or choose E01 with a segment size below 4 GB."
            )
