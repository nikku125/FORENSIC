"""Filesystem analysis engine using The Sleuth Kit (`pytsk3`) with exFAT/NTFS/FAT support."""

from __future__ import annotations

import importlib.util
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from backend.file_classifier import classify_file
from backend.metadata_extractor import DiscoveredFile
from backend.recoverability_checker import assess_recoverability
from utils.logger import get_logger
from utils.safe_paths import resolve_safe_output_path

logger = get_logger("filesystem_analyser")


class RawFileImgInfo:
    """Factory wrapper creating a 64-bit-safe pytsk3.Img_Info subclass on Windows.

    pytsk3's built-in raw_open() calls 32-bit stat() on Windows and fails on >2 GiB DD images.
    """

    @staticmethod
    def open(image_path: str | Path):
        import os
        import pytsk3

        p = str(image_path)

        class _PyRawImgInfo(pytsk3.Img_Info):
            def __init__(self, path: str) -> None:
                self._fp = open(path, "rb")
                self._size = os.path.getsize(path)
                super().__init__(url="", type=pytsk3.TSK_IMG_TYPE_EXTERNAL)

            def read(self, offset: int, size: int) -> bytes:
                self._fp.seek(offset)
                return self._fp.read(size)

            def get_size(self) -> int:
                return self._size

            def close(self) -> None:
                if self._fp and not self._fp.closed:
                    self._fp.close()

        return _PyRawImgInfo(p)

_SYSTEM_META_NAMES = {
    "$mbr", "$fat1", "$fat2", "$bitmap", "$upcase_table", "$upcase",
    "$mft", "$mftmirr", "$logfile", "$volume", "$attrdef", "$badclus",
    "$secure", "$extend", "$orphansfiles", "system volume information",
}


def is_system_metadata_entry(name: str, full_path: str = "") -> bool:
    """Return True for virtual/filesystem metadata entries like $MBR, $FAT1, $UPCASE_TABLE."""
    low = name.strip().lower()
    if low in _SYSTEM_META_NAMES or low.startswith("$"):
        return True
    if "/$orphansfiles" in full_path.lower():
        return True
    return False


def extract_file_by_inode(
    image_path: str | Path,
    partition_offset: int,
    inode: int,
    destination_dir: str | Path,
    output_filename: str,
    *,
    chunk_size: int = 4 * 1024 * 1024,
    progress_cb=None,
    cancel_check=None,
) -> tuple[str, int, str]:
    """Stream a file (including large >4 GB deleted videos) from a forensic image via pytsk3.

    Returns (output_path, bytes_written, sha256_hex).
    """
    import hashlib
    import pytsk3

    out_path = resolve_safe_output_path(destination_dir, output_filename, rename_on_conflict=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    hasher = hashlib.sha256()
    bytes_written = 0

    img_info = RawFileImgInfo.open(image_path)
    try:
        fs_info = pytsk3.FS_Info(img_info, offset=partition_offset)
        f_obj = fs_info.open_meta(inode=int(inode))
        total_size = int(f_obj.info.meta.size or 0)
        if total_size <= 0:
            raise ValueError(f"Inode {inode} has zero readable bytes (metadata-only record).")

        with open(out_path, "xb", buffering=min(chunk_size, 4 * 1024 * 1024)) as out_f:
            offset = 0
            while offset < total_size:
                if cancel_check and cancel_check():
                    break
                to_read = min(chunk_size, total_size - offset)
                data = f_obj.read_random(offset, to_read)
                if not data:
                    break
                out_f.write(data)
                hasher.update(data)
                written = len(data)
                offset += written
                bytes_written += written
                if progress_cb:
                    progress_cb(bytes_written, total_size)
    finally:
        img_info.close()

    if bytes_written == 0:
        out_path.unlink(missing_ok=True)
        raise RuntimeError(f"No data bytes could be extracted from inode {inode}.")

    return str(out_path), bytes_written, hasher.hexdigest()


@dataclass(frozen=True)
class TskAvailability:
    available: bool
    backend: str | None
    detail: str


def check_tsk_availability() -> TskAvailability:
    """Detect whether pytsk3 or The Sleuth Kit CLI tools (fls/mmls) are installed."""
    if importlib.util.find_spec("pytsk3") is not None:
        try:
            import pytsk3

            ver = getattr(pytsk3, "TSK_VERSION_STR", "unknown")
            exfat = "exFAT" if hasattr(pytsk3, "TSK_FS_TYPE_EXFAT") else "no-exFAT"
            return TskAvailability(
                True,
                "pytsk3",
                f"The Sleuth Kit {ver} (pytsk3) active — NTFS, FAT, {exfat} supported.",
            )
        except Exception as exc:  # noqa: BLE001
            return TskAvailability(False, None, f"pytsk3 installed but failed to load: {exc}")

    fls = shutil.which("fls")
    if fls:
        return TskAvailability(True, "fls", f"The Sleuth Kit CLI detected at: {fls}")
    return TskAvailability(
        False,
        None,
        "Deep NTFS/FAT/exFAT file listing and deleted-entry scanning require The Sleuth Kit "
        "('pytsk3' or 'fls' on PATH). Install with: pip install pytsk3",
    )


def _fmt_ts(epoch: int | None) -> str | None:
    if not epoch or epoch <= 0:
        return None
    try:
        return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    except (OSError, OverflowError, ValueError):
        return None


def scan_partition_with_pytsk3(
    image_path: str | Path,
    partition_offset: int,
    partition_number: int,
    file_system_hint: str = "Unknown",
    *,
    max_entries: int = 10000,
    max_depth: int = 12,
    cancel_check=None,
) -> list[DiscoveredFile]:
    """Enumerate existing and deleted file entries in a partition using `pytsk3`."""
    import pytsk3

    results: list[DiscoveredFile] = []
    img_info = RawFileImgInfo.open(image_path)
    try:
        fs_info = pytsk3.FS_Info(img_info, offset=partition_offset)
        fs_name = file_system_hint
        try:
            fs_type = fs_info.info.ftype
            if fs_type & getattr(pytsk3, "TSK_FS_TYPE_NTFS", 0):
                fs_name = "NTFS"
            elif fs_type & getattr(pytsk3, "TSK_FS_TYPE_EXFAT", 0):
                fs_name = "exFAT"
            elif fs_type & getattr(pytsk3, "TSK_FS_TYPE_FAT32", 0):
                fs_name = "FAT32"
            elif fs_type & getattr(pytsk3, "TSK_FS_TYPE_FAT16", 0):
                fs_name = "FAT16"
            elif fs_type & getattr(pytsk3, "TSK_FS_TYPE_FAT12", 0):
                fs_name = "FAT12"
        except Exception:  # noqa: BLE001
            pass

        def _walk(directory, current_path: str, depth: int) -> None:
            if depth > max_depth or len(results) >= max_entries:
                return
            for entry in directory:
                if cancel_check and cancel_check():
                    return
                if len(results) >= max_entries:
                    return
                try:
                    raw_name = entry.info.name.name
                    if not raw_name:
                        continue
                    name = raw_name.decode("utf-8", errors="replace")
                    if name in (".", ".."):
                        continue
                    meta = entry.info.meta
                    if meta is None:
                        continue
                    is_dir = meta.type == pytsk3.TSK_FS_META_TYPE_DIR
                    flags = int(entry.info.name.flags)
                    is_deleted = bool(flags & pytsk3.TSK_FS_NAME_FLAG_UNALLOC) or bool(
                        int(meta.flags) & pytsk3.TSK_FS_META_FLAG_UNALLOC
                    )
                    full_path = f"{current_path}/{name}" if current_path != "/" else f"/{name}"
                    if not is_dir:
                        size_b = int(meta.size or 0)
                        ext = Path(name).suffix.lower()
                        category, _ = classify_file(name)
                        assess = assess_recoverability(
                            is_deleted=is_deleted,
                            has_data_runs=size_b > 0,
                        )
                        results.append(
                            DiscoveredFile(
                                name=name,
                                path=full_path,
                                extension=ext,
                                category=category,
                                size_bytes=size_b,
                                file_system=fs_name,
                                partition_number=partition_number,
                                inode=str(int(meta.addr)),
                                status="Deleted" if is_deleted else "Existing",
                                created_at=_fmt_ts(getattr(meta, "crtime", None)),
                                modified_at=_fmt_ts(getattr(meta, "mtime", None)),
                                accessed_at=_fmt_ts(getattr(meta, "atime", None)),
                                recovery_status=assess.status,
                                recovery_reason=assess.reason,
                            )
                        )
                    else:
                        if not is_deleted:
                            try:
                                sub = entry.as_directory()
                                _walk(sub, full_path, depth + 1)
                            except Exception:  # noqa: BLE001
                                pass
                except Exception:  # noqa: BLE001
                    continue

        _walk(fs_info.open_dir(path="/"), "/", 0)
    finally:
        img_info.close()

    logger.info(
        "pytsk3 scanned partition %d (offset=%d): %d file entries found.",
        partition_number,
        partition_offset,
        len(results),
    )
    return results
