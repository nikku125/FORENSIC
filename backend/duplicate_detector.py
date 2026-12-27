"""SHA-256 duplicate content detector for recovered files."""

from __future__ import annotations

from pathlib import Path

from utils.hash_utils import sha256_file


class DuplicateDetector:
    """Tracks SHA-256 digests of recovered files to identify duplicate content."""

    def __init__(self) -> None:
        self._seen: dict[str, str] = {}

    def register_or_find(self, file_path: str | Path, digest: str | None = None) -> tuple[bool, str, str | None]:
        """Return (is_duplicate, sha256_hex, existing_path_if_duplicate)."""
        h = digest or sha256_file(file_path)
        if h in self._seen:
            return True, h, self._seen[h]
        self._seen[h] = str(file_path)
        return False, h, None
