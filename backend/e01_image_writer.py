"""E01 (Expert Witness Format) writer using native `pyewf` (libewf-python) or `ewfacquire`."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from backend.core.config import BASE_DIR
from backend.disk_reader import ReadOnlyDiskReader
from backend.exceptions import DiskReadError, SafetyViolationError
from backend.hash_verifier import HashResult, MultiHasher
from backend.raw_image_writer import ReadErrorRecord
from utils.logger import get_logger

logger = get_logger("e01_image_writer")

DEFAULT_E01_CHUNK = 1024 * 1024  # 1 MiB streaming buffer
PROJECT_LIBEWF_DIR = BASE_DIR / "tools" / "libewf"


def locate_ewfacquire() -> str | None:
    """Locate `ewfacquire.exe` in project-local `tools/libewf/` first, then system PATH."""
    for candidate in (
        PROJECT_LIBEWF_DIR / "ewfacquire.exe",
        PROJECT_LIBEWF_DIR / "ewftools-x64" / "ewfacquire.exe",
    ):
        if candidate.exists():
            return str(candidate)
    return shutil.which("ewfacquire")


@dataclass(frozen=True)
class E01Availability:
    available: bool
    backend: str | None
    detail: str


@dataclass
class E01WriteResult:
    output_path: str
    bytes_written: int
    total_source_bytes: int
    hashes: HashResult
    completed: bool
    cancelled: bool
    read_errors: list[ReadErrorRecord] = field(default_factory=list)


def normalize_e01_base_path(destination_path: str | Path) -> Path:
    """Return the E01 base path WITHOUT any `.E01` extension so libewf never creates `.E01.E01`."""
    p = Path(destination_path)
    name = p.name
    while name.lower().endswith(".e01"):
        name = name[:-4]
    name = name.rstrip(". ")
    if not name:
        name = "evidence_image"
    return p.parent / name


def find_existing_e01_segments(base_path: Path) -> list[Path]:
    """Check whether any `.E01`, `.E02`, ... segments already exist for `base_path`."""
    parent = base_path.parent
    stem = base_path.name
    found: list[Path] = []
    if not parent.exists():
        return found
    idx = 1
    while True:
        upper = parent / f"{stem}.E{idx:02d}"
        lower = parent / f"{stem}.e{idx:02d}"
        if upper.exists():
            found.append(upper)
        elif lower.exists():
            found.append(lower)
        else:
            break
        idx += 1
    return found


def check_e01_availability() -> E01Availability:
    """Verify genuine E01 write capability (never trusts import alone)."""
    import tempfile

    exe = locate_ewfacquire()
    if exe:
        return E01Availability(True, "ewfacquire", f"libewf CLI utility ready at: {exe}")

    if importlib.util.find_spec("pyewf") is not None:
        try:
            import pyewf

            with tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp) / "probe"
                h = pyewf.handle()
                h.open([str(base)], "w")
                try:
                    h.write_buffer(b"\x00" * 512)
                finally:
                    h.close()
            return E01Availability(True, "pyewf", f"pyewf {pyewf.get_version()} verified — E01 ready.")
        except Exception as exc:  # noqa: BLE001
            msg = str(exc)
            if "missing support for deflate compression" in msg:
                return E01Availability(
                    False,
                    None,
                    "Installed pyewf wheel was compiled without zlib DEFLATE compression — cannot create E01. "
                    "Install zlib-enabled libewf-tools ('ewfacquire' on PATH) or use RAW (.dd / .img).",
                )
            return E01Availability(False, None, f"pyewf E01 write test failed: {msg}")

    return E01Availability(
        False,
        None,
        "E01 creation requires libewf ('ewfacquire' on PATH or zlib-enabled 'pyewf'). "
        "Use RAW (.dd / .img) format.",
    )


def write_e01_image(
    source_path: str,
    destination_path: str | Path,
    *,
    chunk_size: int = DEFAULT_E01_CHUNK,
    use_md5: bool = False,
    use_sha1: bool = False,
    use_sha256: bool = True,
    progress_cb: Callable[[int, int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> E01WriteResult:
    """Stream `source_path` in read-only mode into a genuine E01 file using `pyewf`.

    Passes the normalized base path (without `.E01`) so libewf writes
    `<base>.E01`, `<base>.E02`, ... with no duplicate `.E01.E01` extension.
    """
    import pyewf

    base_path = normalize_e01_base_path(destination_path)
    existing = find_existing_e01_segments(base_path)
    if existing:
        raise SafetyViolationError(
            f"An E01 image with base name '{base_path.name}' already exists ({existing[0].name}). "
            "Choose a unique filename; existing evidence will not be overwritten."
        )
    base_path.parent.mkdir(parents=True, exist_ok=True)
    first_segment = base_path.parent / f"{base_path.name}.E01"

    hasher = MultiHasher(use_md5=use_md5, use_sha1=use_sha1, use_sha256=use_sha256)
    read_errors: list[ReadErrorRecord] = []
    bytes_written = 0
    cancelled = False
    primary_error: Exception | None = None
    ewf_handle = None
    handle_closed = False

    with ReadOnlyDiskReader(source_path) as reader:
        sector_size = reader.logical_sector_size
        total_bytes = reader.disk_size_bytes
        aligned_chunk = max(sector_size, (chunk_size // sector_size) * sector_size)

        logger.info(
            "Starting E01 acquisition via pyewf: source='%s' base='%s' size=%d",
            source_path,
            base_path,
            total_bytes,
        )

        try:
            ewf_handle = pyewf.handle()
            ewf_handle.open([str(base_path)], "w")

            offset = 0
            while offset < total_bytes:
                if cancel_check and cancel_check():
                    cancelled = True
                    logger.warning("E01 acquisition cancelled by user at offset %d.", offset)
                    break

                remaining = total_bytes - offset
                to_read = min(aligned_chunk, remaining)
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
                    data = b"\x00" * to_read

                ewf_handle.write_buffer(data)
                hasher.update(data)
                written = len(data)
                offset += written
                bytes_written += written

                if progress_cb:
                    progress_cb(bytes_written, total_bytes, len(read_errors))
        except Exception as exc:
            primary_error = exc
            logger.error("E01 write error: %s", exc)
        finally:
            if ewf_handle is not None and not handle_closed:
                handle_closed = True
                try:
                    ewf_handle.close()
                except Exception as close_exc:  # noqa: BLE001
                    logger.error("E01 handle close/finalization failed: %s", close_exc)
                    if primary_error is None:
                        msg = str(close_exc)
                        if "missing support for deflate compression" in msg:
                            raise RuntimeError(
                                "E01 image finalization failed: the installed 'libewf-python' Windows "
                                "wheel was compiled without zlib deflate compression support. "
                                "Use RAW (.dd / .img) or install a zlib-enabled libewf-tools ('ewfacquire') binary."
                            ) from close_exc
                        raise RuntimeError(f"E01 image finalization failed: {msg}") from close_exc

    if primary_error is not None:
        raise primary_error

    completed = not cancelled and bytes_written == total_bytes and first_segment.exists()
    return E01WriteResult(
        output_path=str(first_segment),
        bytes_written=bytes_written,
        total_source_bytes=total_bytes,
        hashes=hasher.finalize(),
        completed=completed,
        cancelled=cancelled,
        read_errors=read_errors,
    )


def build_ewfacquire_command(
    source_path: str,
    target_base_path: str | Path,
    *,
    compression: str = "fast",
    segment_size_bytes: int = 1500 * 1024 * 1024,
    case_number: str = "",
    evidence_number: str = "",
    examiner: str = "",
    description: str = "",
    notes: str = "",
    use_sha1: bool = False,
    use_sha256: bool = True,
    sectors_per_chunk: int = 16384,
    process_buffer_bytes: int = 16 * 1024 * 1024,
    jobs: int = 4,
) -> list[str]:
    """Build a high-throughput subprocess argument list for `ewfacquire` (no shell=True).

    Uses large sequential chunks (`-b 16384` = 8 MiB instead of the 32 KiB default),
    a 16 MiB process buffer (`-p`), multi-threaded compression (`-j 4`), inline hashing
    (`-d`), and zero-on-error (`-w`).
    """
    exe = locate_ewfacquire()
    if not exe:
        raise RuntimeError(check_e01_availability().detail)

    base_path = normalize_e01_base_path(target_base_path)
    existing = find_existing_e01_segments(base_path)
    if existing:
        raise SafetyViolationError(
            f"Destination E01 target '{base_path}' already exists. Refusing to overwrite existing evidence."
        )

    comp_map = {"none": "none", "fast": "fast", "balanced": "fast", "best": "best", "maximum": "best"}
    comp_flag = comp_map.get(compression.lower(), "fast")

    cmd = [
        exe,
        "-u",
        "-w",
        "-f", "encase6",
        "-c", comp_flag,
        "-b", str(sectors_per_chunk),
        "-p", str(process_buffer_bytes),
        "-j", str(jobs),
        "-S", str(segment_size_bytes),
        "-t", str(base_path),
    ]
    if use_sha1:
        cmd.extend(["-d", "sha1"])
    if use_sha256:
        cmd.extend(["-d", "sha256"])
    if case_number:
        cmd.extend(["-C", case_number])
    if evidence_number:
        cmd.extend(["-E", evidence_number])
    if examiner:
        cmd.extend(["-e", examiner])
    if description:
        cmd.extend(["-D", description])
    if notes:
        cmd.extend(["-N", notes])
    cmd.append(source_path)
    return cmd


def acquire_e01_with_cli(
    cmd: list[str],
    *,
    total_bytes: int = 0,
    progress_cb: Callable[[str, int, int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute `ewfacquire` with live progress streaming and cancellation support."""
    import re

    logger.info("Executing ewfacquire with %d arguments.", len(cmd))
    if progress_cb:
        progress_cb("Running ewfacquire...", 0, total_bytes, 0)

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    output_lines: list[str] = []
    pct_re = re.compile(r"(\d+(?:\.\d+)?)\s*%")

    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            output_lines.append(line)
            if cancel_check and cancel_check():
                proc.terminate()
                break
            m = pct_re.search(line)
            if m and progress_cb:
                pct = max(0.0, min(100.0, float(m.group(1))))
                done = int((pct / 100.0) * total_bytes) if total_bytes > 0 else int(pct)
                progress_cb("Acquiring E01 via ewfacquire", done, total_bytes or 100, 0)
        proc.wait()
    finally:
        if proc.poll() is None:
            proc.terminate()

    return subprocess.CompletedProcess(cmd, proc.returncode, "".join(output_lines), "")
