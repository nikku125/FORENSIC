"""Safe, bounded read-only file previews (text, hexadecimal, metadata)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

MAX_PREVIEW_BYTES = 64 * 1024  # 64 KiB bounded read


@dataclass(frozen=True)
class PreviewResult:
    mode: str
    content: str
    bytes_read: int
    truncated: bool


def format_hex_dump(data: bytes, bytes_per_line: int = 16) -> str:
    """Format bytes into a standard offset + hex + ASCII preview string."""
    lines: list[str] = []
    for offset in range(0, len(data), bytes_per_line):
        chunk = data[offset : offset + bytes_per_line]
        hex_part = " ".join(f"{b:02X}" for b in chunk).ljust(bytes_per_line * 3 - 1)
        ascii_part = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
        lines.append(f"{offset:08X}  {hex_part}  |{ascii_part}|")
    return "\n".join(lines)


def preview_bytes(data: bytes, mode: str = "text", max_bytes: int = MAX_PREVIEW_BYTES) -> PreviewResult:
    """Generate a safe, bounded read-only preview from raw bytes."""
    truncated = len(data) > max_bytes
    sample = data[:max_bytes]
    if mode == "hex":
        content = format_hex_dump(sample)
    else:
        content = sample.decode("utf-8", errors="replace")
    return PreviewResult(mode=mode, content=content, bytes_read=len(sample), truncated=truncated)


def preview_file(path: str | Path, mode: str = "text", max_bytes: int = MAX_PREVIEW_BYTES) -> PreviewResult:
    """Read at most `max_bytes` from a local file in read-only mode and render a preview."""
    p = Path(path)
    with open(p, "rb") as f:
        data = f.read(max_bytes + 1)
    return preview_bytes(data, mode=mode, max_bytes=max_bytes)
