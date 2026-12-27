"""Metadata-based file recovery interface (requires The Sleuth Kit)."""

from __future__ import annotations

from backend.filesystem_analyser import check_tsk_availability


def metadata_recovery_available() -> tuple[bool, str]:
    status = check_tsk_availability()
    return status.available, status.detail
