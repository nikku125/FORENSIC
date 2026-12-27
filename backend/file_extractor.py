"""Safe file extraction helper writing strictly within approved destination roots."""

from __future__ import annotations

from pathlib import Path

from utils.safe_paths import resolve_safe_output_path


def extract_bytes_to_destination(
    data: bytes,
    destination_root: str | Path,
    relative_path: str,
    *,
    rename_on_conflict: bool = True,
) -> Path:
    """Safely write extracted bytes inside `destination_root` without path traversal."""
    out = resolve_safe_output_path(destination_root, relative_path, rename_on_conflict=rename_on_conflict)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return out
