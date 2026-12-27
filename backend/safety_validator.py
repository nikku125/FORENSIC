"""Safety and evidence-protection validators."""

from __future__ import annotations

from pathlib import Path

from backend.disk_detector import StorageDevice
from backend.exceptions import SafetyViolationError
from utils.logger import get_logger

logger = get_logger("safety_validator")

HARDWARE_BLOCKER_DISCLAIMER = (
    "Software read-only mode prevents this application from issuing write requests, "
    "but it does NOT provide hardware-level write blocking. For court-admissible "
    "acquisitions, use a dedicated hardware write blocker."
)


def validate_destination_not_on_source(
    source_device: StorageDevice,
    destination_path: str | Path,
) -> None:
    """Ensure a destination path does not reside on the same physical source disk.

    Raises SafetyViolationError if the destination drive letter maps to the
    selected source device.
    """
    dest = Path(destination_path)
    drive = dest.drive.upper()
    if not drive:
        return

    source_letters = {letter.upper().rstrip("\\") for letter in source_device.drive_letters}
    if drive in source_letters:
        msg = (
            f"Safety violation: Destination '{destination_path}' is located on "
            f"drive {drive}, which belongs to the selected source device "
            f"{source_device.device_path} ({source_device.device_name}). "
            "Choose a separate physical storage device."
        )
        logger.error(msg)
        raise SafetyViolationError(msg)


def validate_read_only_access_request(device_path: str, confirmed_by_user: bool) -> None:
    """Ensure explicit user confirmation was given before opening a physical disk."""
    if not confirmed_by_user:
        msg = (
            f"Access to '{device_path}' blocked: explicit user confirmation is "
            "required before accessing a physical storage device."
        )
        logger.warning(msg)
        raise SafetyViolationError(msg)


def get_system_disk_warning(device: StorageDevice) -> str | None:
    """Return a clear warning message if the device is the Windows system/boot disk."""
    if device.is_system_disk or device.is_boot_disk:
        return (
            f"{device.device_path} ({device.device_name}) is identified as the active "
            "Windows system/boot disk. Exercise extreme caution and never write output "
            "files to this device."
        )
    return None
