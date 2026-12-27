"""Streaming SHA-256 hashing utilities with bounded memory usage."""

from __future__ import annotations

import hashlib
from pathlib import Path

DEFAULT_HASH_CHUNK = 1024 * 1024  # 1 MiB


def sha256_file(path: str | Path, chunk_size: int = DEFAULT_HASH_CHUNK) -> str:
    """Compute SHA-256 digest of a file in bounded chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
