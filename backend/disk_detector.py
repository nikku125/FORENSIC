"""Real Windows 10/11 physical storage device detection via CIM/PowerShell."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field

from backend.partition_detector import PartitionInfo, parse_partition_record
from utils.formatters import UNKNOWN, clean_str, format_bytes, format_drive_letters
from utils.logger import get_logger
from utils.subprocess_utils import run_hidden

logger = get_logger("disk_detector")

# Read-only CIM query script that collects physical disks, partitions, and volumes.
_CIM_QUERY_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
$disks = @(Get-Disk | ForEach-Object {
    $d = $_
    $parts = @(Get-Partition -DiskNumber $d.Number | ForEach-Object {
        $p = $_
        $vol = $null
        if ($p.DriveLetter) {
            $vol = Get-Volume -DriveLetter $p.DriveLetter
        }
        [PSCustomObject]@{
            DiskNumber      = $d.Number
            PartitionNumber = $p.PartitionNumber
            DriveLetter     = if ($p.DriveLetter) { [string]$p.DriveLetter } else { $null }
            Size            = if ($vol -and $vol.Size) { [int64]$vol.Size } else { [int64]$p.Size }
            SizeRemaining   = if ($vol -and $null -ne $vol.SizeRemaining) { [int64]$vol.SizeRemaining } else { $null }
            FileSystem      = if ($vol) { $vol.FileSystem } else { $null }
            FileSystemLabel = if ($vol) { $vol.FileSystemLabel } else { $null }
            Offset          = [int64]$p.Offset
            Type            = $p.Type
            IsBoot          = [bool]$p.IsBoot
            IsSystem        = [bool]$p.IsSystem
        }
    })
    $phys = Get-PhysicalDisk | Where-Object { $_.DeviceId -eq [string]$d.Number } | Select-Object -First 1
    [PSCustomObject]@{
        Number         = [int]$d.Number
        DevicePath     = "\\.\PhysicalDrive$($d.Number)"
        FriendlyName   = $d.FriendlyName
        Manufacturer   = if ($d.Manufacturer) { $d.Manufacturer } elseif ($phys) { $phys.Manufacturer } else { $null }
        Model          = if ($d.Model) { $d.Model } elseif ($phys) { $phys.Model } else { $null }
        SerialNumber   = if ($d.SerialNumber) { $d.SerialNumber } elseif ($phys) { $phys.SerialNumber } else { $null }
        Size           = [int64]$d.Size
        LogicalSector  = [int]$d.LogicalSectorSize
        PartitionStyle = [string]$d.PartitionStyle
        BusType        = if ($d.BusType) { [string]$d.BusType } elseif ($phys) { [string]$phys.BusType } else { $null }
        MediaType      = if ($phys -and $phys.MediaType) { [string]$phys.MediaType } else { $null }
        IsSystem       = [bool]$d.IsSystem
        IsBoot         = [bool]$d.IsBoot
        Partitions     = $parts
    }
})
$disks | ConvertTo-Json -Depth 5 -Compress
"""


@dataclass(frozen=True)
class StorageDevice:
    """Metadata describing a real connected physical storage device."""

    physical_drive_number: int
    device_path: str
    device_name: str
    manufacturer: str
    model: str
    serial_number: str
    capacity_bytes: int | None
    logical_sector_size: int | None
    partition_style: str
    connection_type: str
    media_type: str
    is_system_disk: bool
    is_boot_disk: bool
    partitions: list[PartitionInfo] = field(default_factory=list)

    @property
    def drive_letters(self) -> list[str]:
        return [p.drive_letter for p in self.partitions if p.drive_letter != UNKNOWN]

    @property
    def drive_letters_display(self) -> str:
        return format_drive_letters(self.drive_letters)

    @property
    def capacity_display(self) -> str:
        return format_bytes(self.capacity_bytes)

    @property
    def used_bytes(self) -> int | None:
        vals = [p.used_bytes for p in self.partitions if p.used_bytes is not None]
        return sum(vals) if vals else None

    @property
    def free_bytes(self) -> int | None:
        vals = [p.free_bytes for p in self.partitions if p.free_bytes is not None]
        return sum(vals) if vals else None

    @property
    def file_systems_display(self) -> str:
        fs_list = sorted({p.file_system for p in self.partitions if p.file_system != UNKNOWN})
        return ", ".join(fs_list) if fs_list else UNKNOWN

    @property
    def device_type_label(self) -> str:
        bus = self.connection_type.upper()
        media = self.media_type.upper()
        if "USB" in bus:
            return "USB / External Storage"
        if "SD" in bus or "MMC" in bus:
            return "Memory Card"
        if "NVME" in bus:
            return "NVMe SSD"
        if "SSD" in media:
            return "SSD"
        if "HDD" in media:
            return "HDD"
        if self.media_type != UNKNOWN:
            return self.media_type
        return UNKNOWN


def parse_disk_records(raw_json: str) -> list[StorageDevice]:
    """Parse JSON returned by the CIM query script into StorageDevice objects."""
    text = raw_json.strip()
    if not text:
        return []
    parsed = json.loads(text)
    items = parsed if isinstance(parsed, list) else [parsed]

    devices: list[StorageDevice] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        number = int(item.get("Number", -1))
        raw_parts = item.get("Partitions") or []
        if isinstance(raw_parts, dict):
            raw_parts = [raw_parts]
        partitions = [parse_partition_record(p) for p in raw_parts if isinstance(p, dict)]

        size_val = item.get("Size")
        capacity = int(size_val) if isinstance(size_val, (int, float)) and size_val >= 0 else None
        sector_val = item.get("LogicalSector")
        sector_size = int(sector_val) if isinstance(sector_val, (int, float)) and sector_val > 0 else None

        device = StorageDevice(
            physical_drive_number=number,
            device_path=clean_str(item.get("DevicePath"), rf"\\.\PhysicalDrive{number}"),
            device_name=clean_str(item.get("FriendlyName")),
            manufacturer=clean_str(item.get("Manufacturer")),
            model=clean_str(item.get("Model")),
            serial_number=clean_str(item.get("SerialNumber")),
            capacity_bytes=capacity,
            logical_sector_size=sector_size,
            partition_style=clean_str(item.get("PartitionStyle")),
            connection_type=clean_str(item.get("BusType")),
            media_type=clean_str(item.get("MediaType")),
            is_system_disk=bool(item.get("IsSystem", False)),
            is_boot_disk=bool(item.get("IsBoot", False)),
            partitions=partitions,
        )
        devices.append(device)

    devices.sort(key=lambda d: d.physical_drive_number)
    return devices


def detect_storage_devices(timeout_seconds: int = 15) -> list[StorageDevice]:
    """Detect all connected physical storage devices on Windows 10/11.

    Raises RuntimeError if PowerShell CIM execution fails or on non-Windows platforms.
    """
    import sys

    if sys.platform != "win32":
        raise RuntimeError(
            "Direct physical disk detection is currently supported on Windows only. "
            "On macOS, open an existing .dd forensic image via Analyse Forensic Image."
        )
    logger.info("Starting physical storage device detection.")
    try:
        completed = run_hidden(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", _CIM_QUERY_SCRIPT],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.error("Device detection subprocess failed: %s", exc)
        raise RuntimeError(f"Unable to query Windows storage devices: {exc}") from exc

    if completed.returncode != 0 and not completed.stdout.strip():
        err = completed.stderr.strip() or f"Exit code {completed.returncode}"
        logger.error("Device detection command returned error: %s", err)
        raise RuntimeError(f"Windows storage query failed: {err}")

    try:
        devices = parse_disk_records(completed.stdout)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse device JSON output: %s", exc)
        raise RuntimeError(f"Failed to parse storage device information: {exc}") from exc

    logger.info("Detected %d physical storage device(s).", len(devices))
    return devices
