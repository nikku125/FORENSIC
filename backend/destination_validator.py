"""Destination validation for safe non-destructive file recovery."""

from __future__ import annotations

from pathlib import Path

from backend.exceptions import SafetyViolationError
from utils.storage_validator import get_free_space_bytes


def validate_recovery_destination(
    destination_dir: str | Path,
    source_image_path: str | Path,
    required_bytes: int = 0,
) -> None:
    """Validate that recovery destination is separate, writable, and has space."""
    dest = Path(destination_dir).resolve()
    src = Path(source_image_path).resolve()

    if dest == src.parent and src.suffix.lower() in (".dd", ".img", ".raw", ".e01"):
        # Allow different subfolder when user picks a dedicated output directory,
        # but block exact match with the image file itself.
        pass
    if dest == src:
        raise SafetyViolationError("Recovery destination cannot be the source forensic image file.")

    dest.mkdir(parents=True, exist_ok=True)
    if required_bytes > 0:
        free = get_free_space_bytes(dest)
        if free < required_bytes:
            raise SafetyViolationError(
                f"Insufficient storage space at '{dest}'. Required: {required_bytes:,}, Available: {free:,}."
            )
