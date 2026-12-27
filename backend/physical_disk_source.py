"""Read-only physical disk DataSource wrapping ReadOnlyDiskReader."""

from __future__ import annotations

from backend.data_source import DataSource
from backend.disk_reader import ReadOnlyDiskReader


class PhysicalDiskSource(DataSource):
    """Strictly read-only DataSource for Windows physical disks."""

    def __init__(self, device_path: str) -> None:
        self._reader = ReadOnlyDiskReader(device_path)

    @property
    def path(self) -> str:
        return self._reader.path

    @property
    def size_bytes(self) -> int:
        return self._reader.disk_size_bytes

    @property
    def sector_size(self) -> int:
        return self._reader.logical_sector_size

    def open(self) -> None:
        self._reader.open()

    def read_at(self, offset: int, length: int) -> bytes:
        return self._reader.read_bytes(offset, length, require_alignment=True)

    def close(self) -> None:
        self._reader.close()
