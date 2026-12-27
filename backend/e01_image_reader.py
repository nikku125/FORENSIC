"""E01 (Expert Witness Format) reader using native `pyewf` (libewf-python)."""

from __future__ import annotations

import importlib.util
import shutil
from dataclasses import dataclass
from pathlib import Path

from backend.exceptions import DeviceNotFoundError, DiskReadError

E01_SIGNATURE = b"EVF\x09\x0d\x0a\xff\x00"


@dataclass(frozen=True)
class E01ReaderStatus:
    available: bool
    backend: str | None
    detail: str


def check_e01_reader_availability() -> E01ReaderStatus:
    """Check whether genuine pyewf or ewfinfo tools are installed."""
    if importlib.util.find_spec("pyewf") is not None:
        return E01ReaderStatus(True, "pyewf", "Native Python libewf binding (pyewf) available.")
    exe = shutil.which("ewfinfo")
    if exe:
        return E01ReaderStatus(True, "ewfinfo", f"libewf CLI tool detected at: {exe}")
    return E01ReaderStatus(
        False,
        None,
        "E01 reading requires libewf ('pyewf' Python bindings or 'ewfinfo' CLI). "
        "Install with: pip install libewf-python",
    )


def find_e01_segments(first_segment: str | Path) -> list[Path]:
    """Locate consecutive E01/E02/E03... segments in the same directory."""
    first = Path(first_segment)
    if not first.exists():
        return []
    stem = first.stem
    parent = first.parent
    segments: list[Path] = []
    idx = 1
    while True:
        ext = f".E{idx:02d}"
        cand_upper = parent / f"{stem}{ext}"
        cand_lower = parent / f"{stem}{ext.lower()}"
        if cand_upper.exists():
            segments.append(cand_upper)
        elif cand_lower.exists():
            segments.append(cand_lower)
        else:
            break
        idx += 1
    return segments


class E01ImageReader:
    """Strictly read-only reader for single or segmented E01 images using `pyewf`."""

    def __init__(self, first_segment_path: str | Path) -> None:
        self.path = Path(first_segment_path)
        self._handle = None
        self._media_size = 0
        self._sector_size = 512

    @property
    def size_bytes(self) -> int:
        return self._media_size

    @property
    def sector_size(self) -> int:
        return self._sector_size

    @property
    def is_open(self) -> bool:
        return self._handle is not None

    def open(self) -> None:
        if self._handle is not None:
            return
        if not self.path.exists():
            raise DeviceNotFoundError(f"E01 image not found: '{self.path}'.")
        import pyewf

        filenames = pyewf.glob(str(self.path))
        if not filenames:
            raise DeviceNotFoundError(f"No E01 segments found for: '{self.path}'.")
        handle = pyewf.handle()
        handle.open(filenames, "r")
        self._handle = handle
        self._media_size = int(handle.get_media_size())
        self._sector_size = int(handle.get_bytes_per_sector() or 512)

    def read_at(self, offset: int, length: int) -> bytes:
        if self._handle is None:
            raise DiskReadError("E01 image is not open.")
        return self._handle.read_buffer_at_offset(length, offset)

    def read_sectors(self, start_sector: int, count: int = 1) -> bytes:
        return self.read_at(start_sector * self._sector_size, count * self._sector_size)

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None

    def __enter__(self) -> "E01ImageReader":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
