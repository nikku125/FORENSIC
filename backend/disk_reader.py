"""Reusable strictly read-only disk and image reader for Windows.

Supports:
- Windows physical device paths such as \\\\.\\PhysicalDrive0
- Regular disk image files (used for safe testing and future analysis phases)

NEVER requests write access. Uses GENERIC_READ only.
"""

from __future__ import annotations

import ctypes
import platform
import sys
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from backend.exceptions import (
    DeviceDisconnectedError,
    DeviceNotFoundError,
    DiskReadError,
    PermissionDeniedError,
    SectorAlignmentError,
)
from utils.logger import get_logger

logger = get_logger("disk_reader")

# Win32 constants
_GENERIC_READ = 0x80000000
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
_OPEN_EXISTING = 3
_FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_BEGIN = 0
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

_IOCTL_DISK_GET_DRIVE_GEOMETRY_EX = 0x000700A0
_IOCTL_DISK_GET_LENGTH_INFO = 0x0007405C

# Common Win32 error codes
_ERROR_FILE_NOT_FOUND = 2
_ERROR_PATH_NOT_FOUND = 3
_ERROR_ACCESS_DENIED = 5
_ERROR_INVALID_HANDLE = 6
_ERROR_NOT_READY = 21
_ERROR_CRC = 23
_ERROR_GEN_FAILURE = 31
_ERROR_DEV_NOT_EXIST = 55
_ERROR_DEVICE_NOT_CONNECTED = 1167


class _DISK_GEOMETRY(ctypes.Structure):
    _fields_ = [
        ("Cylinders", ctypes.c_longlong),
        ("MediaType", wintypes.DWORD),
        ("TracksPerCylinder", wintypes.DWORD),
        ("SectorsPerTrack", wintypes.DWORD),
        ("BytesPerSector", wintypes.DWORD),
    ]


class _DISK_GEOMETRY_EX(ctypes.Structure):
    _fields_ = [
        ("Geometry", _DISK_GEOMETRY),
        ("DiskSize", ctypes.c_longlong),
        ("Data", ctypes.c_byte * 1),
    ]


@dataclass(frozen=True)
class DiskGeometry:
    """Physical disk size and sector geometry."""

    disk_size_bytes: int
    logical_sector_size: int


def is_physical_device_path(path: str) -> bool:
    """Return True if path refers to a Windows physical device (\\\\.\\PhysicalDriveN)."""
    return path.strip().lower().startswith(r"\\.\physicaldrive")


def _translate_win32_error(error_code: int, path: str, action: str) -> Exception:
    if error_code == _ERROR_ACCESS_DENIED:
        return PermissionDeniedError(
            f"Access denied while attempting to {action} '{path}'. "
            "Run the application as Administrator to access physical disks."
        )
    if error_code in (_ERROR_FILE_NOT_FOUND, _ERROR_PATH_NOT_FOUND):
        return DeviceNotFoundError(f"Device or file not found: '{path}'.")
    if error_code in (_ERROR_DEV_NOT_EXIST, _ERROR_DEVICE_NOT_CONNECTED, _ERROR_NOT_READY):
        return DeviceDisconnectedError(f"Device '{path}' is disconnected or not ready.")
    if error_code in (_ERROR_CRC, _ERROR_GEN_FAILURE):
        return DiskReadError(f"Hardware/CRC read error (code {error_code}) on '{path}'.")
    return DiskReadError(f"Win32 error {error_code} while attempting to {action} '{path}'.")


_KERNEL32_CACHE = None


def _get_kernel32():
    """Return a cached kernel32 handle with explicit 64-bit-safe argtypes and restypes."""
    global _KERNEL32_CACHE
    if _KERNEL32_CACHE is not None:
        return _KERNEL32_CACHE

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    kernel32.CreateFileW.restype = wintypes.HANDLE

    kernel32.DeviceIoControl.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        wintypes.LPVOID,
    ]
    kernel32.DeviceIoControl.restype = wintypes.BOOL

    kernel32.SetFilePointerEx.argtypes = [
        wintypes.HANDLE,
        ctypes.c_longlong,
        ctypes.POINTER(ctypes.c_longlong),
        wintypes.DWORD,
    ]
    kernel32.SetFilePointerEx.restype = wintypes.BOOL

    kernel32.ReadFile.argtypes = [
        wintypes.HANDLE,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        wintypes.LPVOID,
    ]
    kernel32.ReadFile.restype = wintypes.BOOL

    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    _KERNEL32_CACHE = kernel32
    return kernel32


class ReadOnlyDiskReader:
    """Context-managed strictly read-only reader for physical disks and image files."""

    def __init__(self, path: str, default_sector_size: int = 512) -> None:
        self.path = path
        self._is_physical = is_physical_device_path(path)
        self._handle: int | None = None
        self._file = None
        self._sector_size: int = default_sector_size
        self._disk_size: int = 0
        self._closed: bool = True
        self._cursor: int = 0

    @property
    def is_open(self) -> bool:
        return not self._closed

    @property
    def logical_sector_size(self) -> int:
        return self._sector_size

    @property
    def disk_size_bytes(self) -> int:
        return self._disk_size

    def open(self) -> None:
        """Open the target device or image file strictly in read-only mode."""
        if self.is_open:
            return

        if self._is_physical:
            self._open_physical_device()
        else:
            self._open_image_file()

        self._closed = False
        logger.info(
            "Opened '%s' read-only (size=%d bytes, sector=%d bytes).",
            self.path,
            self._disk_size,
            self._sector_size,
        )

    def _open_physical_device(self) -> None:
        kernel32 = _get_kernel32()
        handle = kernel32.CreateFileW(
            self.path,
            _GENERIC_READ,  # Strictly read-only
            _FILE_SHARE_READ | _FILE_SHARE_WRITE,
            None,
            _OPEN_EXISTING,
            _FILE_ATTRIBUTE_NORMAL,
            None,
        )
        if handle == _INVALID_HANDLE_VALUE or handle == 0:
            err = ctypes.get_last_error()
            logger.error("Failed to open physical disk '%s' (Win32 error %d).", self.path, err)
            raise _translate_win32_error(err, self.path, "open")

        self._handle = handle
        try:
            geom = self._query_geometry(kernel32, handle)
            self._disk_size = geom.disk_size_bytes
            self._sector_size = geom.logical_sector_size
        except Exception:
            self.close()
            raise

    def _query_geometry(self, kernel32, handle: int) -> DiskGeometry:
        geom = _DISK_GEOMETRY_EX()
        bytes_returned = wintypes.DWORD(0)
        ok = kernel32.DeviceIoControl(
            handle,
            _IOCTL_DISK_GET_DRIVE_GEOMETRY_EX,
            None,
            0,
            ctypes.byref(geom),
            ctypes.sizeof(geom),
            ctypes.byref(bytes_returned),
            None,
        )
        if not ok:
            err = ctypes.get_last_error()
            logger.warning(
                "IOCTL_DISK_GET_DRIVE_GEOMETRY_EX failed for '%s' (err=%d, py=%s/%s, arch=%s).",
                self.path,
                err,
                sys.version.split()[0],
                platform.architecture()[0],
                platform.machine(),
            )
            if err == _ERROR_INVALID_HANDLE:
                raise _translate_win32_error(err, self.path, "query geometry for")
            # Fallback to IOCTL_DISK_GET_LENGTH_INFO only for non-handle errors
            length_val = ctypes.c_longlong(0)
            ok_len = kernel32.DeviceIoControl(
                handle,
                _IOCTL_DISK_GET_LENGTH_INFO,
                None,
                0,
                ctypes.byref(length_val),
                ctypes.sizeof(length_val),
                ctypes.byref(bytes_returned),
                None,
            )
            if not ok_len:
                err_len = ctypes.get_last_error()
                raise _translate_win32_error(err_len, self.path, "query length info for")
            return DiskGeometry(disk_size_bytes=int(length_val.value), logical_sector_size=self._sector_size)

        sector_size = int(geom.Geometry.BytesPerSector)
        disk_size = int(geom.DiskSize)
        if sector_size <= 0 or disk_size < 0:
            raise DiskReadError(
                f"Invalid geometry returned for '{self.path}': sector={sector_size}, size={disk_size}."
            )
        return DiskGeometry(disk_size_bytes=disk_size, logical_sector_size=sector_size)

    def _open_image_file(self) -> None:
        p = Path(self.path)
        if not p.exists():
            raise DeviceNotFoundError(f"Image file not found: '{self.path}'.")
        try:
            self._file = open(p, "rb")  # Strictly read-only binary mode
            self._disk_size = p.stat().st_size
        except PermissionError as exc:
            raise PermissionDeniedError(f"Access denied to '{self.path}'.") from exc
        except OSError as exc:
            raise DiskReadError(f"Failed to open '{self.path}': {exc}") from exc

    def read_sectors(self, start_sector: int, sector_count: int) -> bytes:
        """Read `sector_count` complete logical sectors starting at `start_sector`."""
        if start_sector < 0 or sector_count <= 0:
            raise SectorAlignmentError("start_sector must be >= 0 and sector_count must be > 0.")
        offset = start_sector * self._sector_size
        length = sector_count * self._sector_size
        return self.read_bytes(offset, length, require_alignment=True)

    def read_bytes(self, offset: int, length: int, require_alignment: bool = False) -> bytes:
        """Read a byte range using 64-bit offsets.

        For physical devices, alignment to the logical sector size is enforced.
        """
        if not self.is_open:
            raise DiskReadError(f"Device '{self.path}' is not open.")
        if offset < 0 or length < 0:
            raise SectorAlignmentError("Offset and length must be non-negative.")
        if length == 0:
            return b""

        if self._is_physical or require_alignment:
            if offset % self._sector_size != 0 or length % self._sector_size != 0:
                raise SectorAlignmentError(
                    f"Offset ({offset}) and length ({length}) must be multiples of "
                    f"logical sector size ({self._sector_size} bytes)."
                )

        if self._is_physical:
            return self._read_physical_bytes(offset, length)
        return self._read_file_bytes(offset, length)

    def _read_physical_bytes(self, offset: int, length: int) -> bytes:
        kernel32 = _get_kernel32()
        # Avoid redundant SetFilePointerEx calls during sequential acquisition.
        if offset != self._cursor:
            new_pos = ctypes.c_longlong(0)
            ok = kernel32.SetFilePointerEx(
                self._handle,
                ctypes.c_longlong(offset),
                ctypes.byref(new_pos),
                _FILE_BEGIN,
            )
            if not ok:
                err = ctypes.get_last_error()
                logger.error("Seek failed on '%s' at offset %d (err %d).", self.path, offset, err)
                raise _translate_win32_error(err, self.path, "seek")
            self._cursor = offset

        buf = ctypes.create_string_buffer(length)
        bytes_read = wintypes.DWORD(0)
        ok = kernel32.ReadFile(
            self._handle,
            buf,
            length,
            ctypes.byref(bytes_read),
            None,
        )
        if not ok:
            err = ctypes.get_last_error()
            logger.error("Read failed on '%s' at offset %d (err %d).", self.path, offset, err)
            raise _translate_win32_error(err, self.path, "read")

        self._cursor += bytes_read.value
        return buf.raw[: bytes_read.value]

    def _read_file_bytes(self, offset: int, length: int) -> bytes:
        try:
            self._file.seek(offset)
            return self._file.read(length)
        except OSError as exc:
            logger.error("Image read failed on '%s' at offset %d: %s", self.path, offset, exc)
            raise DiskReadError(f"Read failed on '{self.path}' at offset {offset}: {exc}") from exc

    def close(self) -> None:
        """Safely close any open Win32 device handle or file object."""
        if self._handle is not None:
            try:
                kernel32 = _get_kernel32()
                kernel32.CloseHandle(self._handle)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Error closing handle for '%s': %s", self.path, exc)
            self._handle = None

        if self._file is not None:
            try:
                self._file.close()
            except OSError as exc:
                logger.warning("Error closing file '%s': %s", self.path, exc)
            self._file = None

        if not self._closed:
            self._closed = True
            logger.info("Closed '%s'.", self.path)

    def __enter__(self) -> "ReadOnlyDiskReader":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
