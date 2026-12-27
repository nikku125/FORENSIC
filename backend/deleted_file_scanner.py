"""Deleted file scanner interface (requires The Sleuth Kit for NTFS/FAT parsing)."""

from __future__ import annotations

from backend.filesystem_analyser import check_tsk_availability
from backend.metadata_extractor import DiscoveredFile


def scan_deleted_files_status() -> tuple[bool, str]:
    """Report whether real deleted-entry scanning is available in the current environment."""
    status = check_tsk_availability()
    return status.available, status.detail


def empty_scan_result() -> list[DiscoveredFile]:
    return []
