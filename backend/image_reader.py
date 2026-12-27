"""Image format detection by signature and independent RAW image hashing."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from backend.e01_image_reader import E01_SIGNATURE
from backend.exceptions import DeviceNotFoundError
from backend.hash_verifier import HashResult, MultiHasher

DEFAULT_VERIFY_CHUNK = 1024 * 1024  # 1 MiB


def detect_image_format(image_path: str | Path) -> str:
    """Detect forensic image format using actual file header bytes (not extension only)."""
    path = Path(image_path)
    if not path.exists():
        raise DeviceNotFoundError(f"Image file not found: '{path}'.")
    with open(path, "rb") as f:
        header = f.read(16)
    if header.startswith(E01_SIGNATURE):
        return "E01"
    suffix = path.suffix.lower()
    if suffix == ".img":
        return "IMG"
    if suffix == ".dd":
        return "DD"
    return "RAW"


def hash_raw_image_file(
    image_path: str | Path,
    *,
    chunk_size: int = DEFAULT_VERIFY_CHUNK,
    use_md5: bool = False,
    use_sha1: bool = False,
    use_sha256: bool = True,
    progress_cb: Callable[[int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> HashResult | None:
    """Independently read a RAW image file in bounded chunks and compute its hashes."""
    path = Path(image_path)
    if not path.exists():
        raise DeviceNotFoundError(f"Image file not found for verification: '{path}'.")

    total_size = path.stat().st_size
    hasher = MultiHasher(use_md5=use_md5, use_sha1=use_sha1, use_sha256=use_sha256)
    processed = 0

    with open(path, "rb") as f:
        while True:
            if cancel_check and cancel_check():
                return None
            chunk = f.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
            processed += len(chunk)
            if progress_cb:
                progress_cb(processed, total_size)

    return hasher.finalize()
