"""Safe filename and destination path sanitization for Windows."""

from __future__ import annotations

import re
from pathlib import Path

_WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
_UNSAFE_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(name: str, fallback: str = "recovered_file") -> str:
    """Sanitize a filename against invalid chars, reserved Windows names, and traversal."""
    base = Path(name).name.strip().rstrip(". ")
    base = _UNSAFE_CHARS_RE.sub("_", base)
    if not base or base in (".", ".."):
        return fallback
    stem = Path(base).stem.upper()
    if stem in _WINDOWS_RESERVED:
        base = f"_{base}"
    return base


def resolve_safe_output_path(
    destination_root: str | Path,
    relative_path: str,
    *,
    rename_on_conflict: bool = True,
) -> Path:
    """Resolve a path guaranteed to remain strictly inside `destination_root`."""
    root = Path(destination_root).resolve()
    parts = [p for p in Path(relative_path.replace("\\", "/")).parts if p not in ("", ".", "..", "/", "\\")]
    safe_parts = [sanitize_filename(p) for p in parts]
    if not safe_parts:
        safe_parts = ["recovered_file"]

    candidate = root.joinpath(*safe_parts).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError(f"Unsafe path escaped destination root: '{relative_path}'")

    if rename_on_conflict and candidate.exists():
        stem = candidate.stem
        suffix = candidate.suffix
        parent = candidate.parent
        counter = 1
        while True:
            alt = parent / f"{stem}_{counter}{suffix}"
            if not alt.exists():
                return alt
            counter += 1
    return candidate
