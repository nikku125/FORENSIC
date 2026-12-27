"""Read-only forensic image DataSource wrapping RawImageReader."""

from __future__ import annotations

from pathlib import Path

from backend.data_source import DataSource
from backend.raw_image_reader import RawImageReader


class ForensicImageSource(DataSource):
    """Strictly read-only DataSource for RAW/DD/IMG forensic image files."""

    def __init__(self, image_path: str | Path, sector_size: int = 512) -> None:
        self._reader = RawImageReader(image_path, sector_size=sector_size)

    @property
    def path(self) -> str:
        return str(self._reader.path)

    @property
    def size_bytes(self) -> int:
        return self._reader.size_bytes

    @property
    def sector_size(self) -> int:
        return self._reader.sector_size

    def open(self) -> None:
        self._reader.open()

    def read_at(self, offset: int, length: int) -> bytes:
        return self._reader.read_at(offset, length)

    def close(self) -> None:
        self._reader.close()
