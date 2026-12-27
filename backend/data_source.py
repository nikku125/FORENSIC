"""Common strictly read-only data source interface for disks and forensic images."""

from __future__ import annotations

from abc import ABC, abstractmethod


class DataSource(ABC):
    """Unified read-only interface shared by physical disks and forensic images."""

    @property
    @abstractmethod
    def path(self) -> str:
        """Identifier path for the source."""

    @property
    @abstractmethod
    def size_bytes(self) -> int:
        """Total readable size in bytes."""

    @property
    @abstractmethod
    def sector_size(self) -> int:
        """Logical sector size in bytes."""

    @abstractmethod
    def open(self) -> None:
        """Open the source strictly in read-only mode."""

    @abstractmethod
    def read_at(self, offset: int, length: int) -> bytes:
        """Read `length` bytes starting at 64-bit `offset`."""

    @abstractmethod
    def close(self) -> None:
        """Release any open OS handles."""

    def __enter__(self) -> "DataSource":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
