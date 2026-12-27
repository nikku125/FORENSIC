"""File metadata record model shared across filesystem analysis and UI."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DiscoveredFile:
    """Represents a real file or deleted entry discovered during forensic analysis."""

    name: str
    path: str
    extension: str
    category: str
    size_bytes: int
    file_system: str
    partition_number: int
    inode: str
    status: str  # "Existing", "Deleted", "Orphaned", "Metadata-only", "Unknown"
    created_at: str | None
    modified_at: str | None
    accessed_at: str | None
    recovery_status: str
    recovery_reason: str
