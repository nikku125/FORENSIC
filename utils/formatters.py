"""Formatting helpers for byte sizes, sectors, and device metadata."""

from __future__ import annotations

UNKNOWN = "Unknown"


def format_bytes(num_bytes: int | None) -> str:
    """Format a byte count into a human-readable string (e.g. '465.76 GB')."""
    if num_bytes is None or num_bytes < 0:
        return UNKNOWN
    units = ("B", "KB", "MB", "GB", "TB", "PB")
    value = float(num_bytes)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.2f} {unit}"
        value /= 1024.0
    return f"{num_bytes} B"


def clean_str(value: object, fallback: str = UNKNOWN) -> str:
    """Return a trimmed string or fallback if empty/None."""
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


def format_drive_letters(letters: list[str] | tuple[str, ...]) -> str:
    """Format a list of drive letters into a concise display string."""
    cleaned = [l.rstrip("\\") for l in letters if l and str(l).strip()]
    return ", ".join(cleaned) if cleaned else UNKNOWN
