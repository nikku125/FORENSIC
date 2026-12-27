"""Custom exception hierarchy for FORENSIC backend modules."""

from __future__ import annotations


class ForensicError(Exception):
    """Base exception for all FORENSIC backend errors."""


class PermissionDeniedError(ForensicError):
    """Raised when administrator privileges or read access are denied."""


class DeviceNotFoundError(ForensicError):
    """Raised when a physical disk or volume cannot be found."""


class DeviceDisconnectedError(ForensicError):
    """Raised when a device is disconnected during an operation."""


class DiskReadError(ForensicError):
    """Raised when raw sectors or byte ranges cannot be read."""


class SectorAlignmentError(ForensicError):
    """Raised when an operation violates sector-alignment requirements."""


class SafetyViolationError(ForensicError):
    """Raised when an action violates read-only or separate-drive safety rules."""
