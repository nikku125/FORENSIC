"""Read-only RAW (.dd / .img / .raw) forensic image reader."""

from __future__ import annotations

from pathlib import Path

from backend.exceptions import DeviceNotFoundError, DiskReadError


class RawImageReader:
    """Strictly read-only reader for RAW disk image files using 64-bit offsets."""

    def __init__(self, image_path: str | Path, sector_size: int = 512) -> None:
        self.path = Path(image_path)
        self.sector_size = sector_size
        self._file = None
        self._size = 0

    @property
    def size_bytes(self) -> int:
        return self._size

    @property
    def is_open(self) -> bool:
        return self._file is not None

    def open(self) -> None:
        if self._file is not None:
            return
        if not self.path.exists():
            raise DeviceNotFoundError(f"RAW image not found: '{self.path}'.")
        try:
            self._file = open(self.path, "rb")
            self._size = self.path.stat().st_size
        except OSError as exc:
            raise DiskReadError(f"Unable to open RAW image '{self.path}': {exc}") from exc

    def read_at(self, offset: int, length: int) -> bytes:
        if self._file is None:
            raise DiskReadError("Image is not open.")
        if offset < 0 or length < 0:
            raise DiskReadError("Offset and length must be non-negative.")
        self._file.seek(offset)
        return self._file.read(length)

    def read_sectors(self, start_sector: int, count: int = 1) -> bytes:
        return self.read_at(start_sector * self.sector_size, count * self.sector_size)

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def __enter__(self) -> "RawImageReader":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
