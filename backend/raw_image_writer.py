"""Genuine streaming sector-by-sector RAW (.dd / .img) forensic image writer."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from backend.disk_reader import ReadOnlyDiskReader
from backend.exceptions import DiskReadError, SafetyViolationError
from backend.hash_verifier import HashResult, MultiHasher
from utils.logger import get_logger

logger = get_logger("raw_image_writer")

DEFAULT_CHUNK_SIZE = 8 * 1024 * 1024  # 8 MiB sequential chunk buffer


@dataclass(frozen=True)
class ReadErrorRecord:
    """Records an unreadable sector/offset range and replacement strategy."""

    offset_bytes: int
    length_bytes: int
    error_message: str
    replacement: str = "Zero-filled (0x00)"


@dataclass
class RawWriteResult:
    """Summary returned after a RAW acquisition attempt."""

    output_path: str
    bytes_written: int
    total_source_bytes: int
    hashes: HashResult
    completed: bool
    cancelled: bool
    read_errors: list[ReadErrorRecord] = field(default_factory=list)


def write_raw_image(
    source_path: str,
    destination_path: str | Path,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    use_md5: bool = False,
    use_sha1: bool = False,
    use_sha256: bool = True,
    progress_cb: Callable[[int, int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> RawWriteResult:
    """Stream `source_path` sector-by-sector in read-only mode into a RAW image file.

    Never overwrites an existing destination file.
    """
    dest = Path(destination_path)
    if dest.exists():
        raise SafetyViolationError(
            f"Destination file '{dest}' already exists. Refusing to overwrite existing evidence."
        )
    dest.parent.mkdir(parents=True, exist_ok=True)

    hasher = MultiHasher(use_md5=use_md5, use_sha1=use_sha1, use_sha256=use_sha256)
    read_errors: list[ReadErrorRecord] = []
    bytes_written = 0
    cancelled = False

    with ReadOnlyDiskReader(source_path) as reader:
        sector_size = reader.logical_sector_size
        total_bytes = reader.disk_size_bytes

        # Align chunk size to logical sector size
        aligned_chunk = max(sector_size, (chunk_size // sector_size) * sector_size)
        logger.info(
            "Starting RAW acquisition: source='%s' dest='%s' size=%d chunk=%d",
            source_path,
            dest,
            total_bytes,
            aligned_chunk,
        )

        with open(dest, "xb", buffering=min(aligned_chunk, 8 * 1024 * 1024)) as out_file:
            offset = 0
            while offset < total_bytes:
                if cancel_check and cancel_check():
                    cancelled = True
                    logger.warning("RAW acquisition cancelled by user at offset %d.", offset)
                    break

                remaining = total_bytes - offset
                to_read = min(aligned_chunk, remaining)
                # Keep physical reads sector-aligned
                if to_read % sector_size != 0:
                    aligned_read = ((to_read // sector_size) + 1) * sector_size
                else:
                    aligned_read = to_read

                try:
                    data = reader.read_bytes(offset, aligned_read, require_alignment=False)
                    if len(data) > to_read:
                        data = data[:to_read]
                    if not data:
                        break
                except DiskReadError as exc:
                    logger.error("Read error at offset %d (%d bytes): %s", offset, to_read, exc)
                    read_errors.append(
                        ReadErrorRecord(
                            offset_bytes=offset,
                            length_bytes=to_read,
                            error_message=str(exc),
                        )
                    )
                    # Record unreadable region with zero bytes to preserve sector offsets
                    data = b"\x00" * to_read

                out_file.write(data)
                hasher.update(data)
                written = len(data)
                offset += written
                bytes_written += written

                if progress_cb:
                    progress_cb(bytes_written, total_bytes, len(read_errors))

    completed = not cancelled and bytes_written == total_bytes
    if not completed and dest.exists():
        # Clearly mark incomplete output file
        incomplete_path = dest.with_name(f"{dest.name}.incomplete")
        try:
            dest.rename(incomplete_path)
            dest = incomplete_path
            logger.warning("Marked incomplete RAW image as '%s'.", dest)
        except OSError:
            pass

    return RawWriteResult(
        output_path=str(dest),
        bytes_written=bytes_written,
        total_source_bytes=total_bytes,
        hashes=hasher.finalize(),
        completed=completed,
        cancelled=cancelled,
        read_errors=read_errors,
    )
