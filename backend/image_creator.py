"""High-level forensic image creation, verification, and reporting orchestrator."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from backend.case_manager import CaseManager, CaseMetadata
from backend.core.config import DEFAULT_REPORTS_DIR
from backend.e01_image_reader import E01ImageReader
from backend.e01_image_writer import (
    acquire_e01_with_cli,
    build_ewfacquire_command,
    check_e01_availability,
    normalize_e01_base_path,
    write_e01_image,
)
from backend.hash_verifier import HashResult, MultiHasher, VerificationResult, compare_hashes
from backend.image_reader import hash_raw_image_file
from backend.raw_image_writer import ReadErrorRecord, write_raw_image
from utils.formatters import format_bytes
from utils.logger import get_logger
from utils.storage_validator import validate_destination_storage

logger = get_logger("image_creator")


@dataclass(frozen=True)
class AcquisitionRequest:
    source_path: str
    source_label: str
    source_capacity_bytes: int
    destination_dir: str
    image_filename: str
    image_format: str  # "DD", "IMG", or "E01"
    compression: str = "fast"
    segment_size_bytes: int | None = None
    use_md5: bool = False
    use_sha1: bool = False
    use_sha256: bool = True
    verify_after: bool = True
    case_meta: CaseMetadata = field(default_factory=CaseMetadata)


@dataclass(frozen=True)
class AcquisitionReport:
    image_path: str
    image_format: str
    source_device: str
    source_capacity_bytes: int
    image_size_bytes: int
    started_at_utc: str
    ended_at_utc: str
    duration_seconds: float
    completed: bool
    cancelled: bool
    acquisition_hashes: HashResult
    verification: VerificationResult | None
    read_errors: list[ReadErrorRecord]
    report_json_path: str
    report_txt_path: str


def run_acquisition(
    request: AcquisitionRequest,
    *,
    progress_cb: Callable[[str, int, int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
    reports_dir: Path | None = None,
    record_in_db: bool = True,
) -> AcquisitionReport:
    """Execute a genuine forensic acquisition, verification, and report export."""
    fmt = request.image_format.upper()
    filename = request.image_filename.strip()
    if fmt == "E01":
        avail = check_e01_availability()
        if not avail.available:
            raise RuntimeError(avail.detail)
        dest_path = normalize_e01_base_path(Path(request.destination_dir) / filename)
    else:
        ext = ".img" if fmt == "IMG" else ".dd"
        if not filename.lower().endswith(ext):
            filename = f"{filename}{ext}"
        dest_path = Path(request.destination_dir) / filename

    validate_destination_storage(
        request.destination_dir,
        request.source_capacity_bytes,
        image_format=fmt,
        segment_size_bytes=request.segment_size_bytes,
    )

    started_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    t0 = time.monotonic()

    if fmt == "E01":
        avail = check_e01_availability()
        if avail.backend == "ewfacquire":
            # Single-file E01 by default: size the segment above source capacity + 20% overhead.
            auto_seg = max(
                2 * 1024 * 1024 * 1024,
                int(request.source_capacity_bytes * 1.2) + (64 * 1024 * 1024),
            )
            cmd = build_ewfacquire_command(
                request.source_path,
                dest_path,
                compression=request.compression,
                segment_size_bytes=request.segment_size_bytes or auto_seg,
                case_number=request.case_meta.case_number,
                evidence_number=request.case_meta.evidence_number,
                examiner=request.case_meta.examiner,
                description=request.case_meta.description,
                notes=request.case_meta.notes,
                use_sha1=request.use_sha1,
                use_sha256=request.use_sha256,
            )
            proc = acquire_e01_with_cli(
                cmd,
                total_bytes=request.source_capacity_bytes,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )
            if proc.returncode != 0:
                raise RuntimeError(
                    f"ewfacquire failed (exit {proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}"
                )
            first_seg = dest_path.parent / f"{dest_path.name}.E01"
            if progress_cb:
                progress_cb("E01 created via ewfacquire", request.source_capacity_bytes, request.source_capacity_bytes, 0)
            from backend.raw_image_writer import RawWriteResult
            raw_res = RawWriteResult(
                output_path=str(first_seg),
                bytes_written=request.source_capacity_bytes,
                total_source_bytes=request.source_capacity_bytes,
                hashes=HashResult(),
                completed=first_seg.exists(),
                cancelled=False,
                read_errors=[],
            )
        else:
            raw_res = write_e01_image(
                request.source_path,
                dest_path,
                use_md5=request.use_md5,
                use_sha1=request.use_sha1,
                use_sha256=request.use_sha256,
                progress_cb=(
                    (lambda done, total, errs: progress_cb("Acquiring E01 sectors", done, total, errs))
                    if progress_cb
                    else None
                ),
                cancel_check=cancel_check,
            )
    else:
        raw_res = write_raw_image(
            request.source_path,
            dest_path,
            use_md5=request.use_md5,
            use_sha1=request.use_sha1,
            use_sha256=request.use_sha256,
            progress_cb=(
                (lambda done, total, errs: progress_cb("Acquiring sectors", done, total, errs))
                if progress_cb
                else None
            ),
            cancel_check=cancel_check,
        )

    verification: VerificationResult | None = None
    if raw_res.completed and request.verify_after and (request.use_md5 or request.use_sha1 or request.use_sha256):
        if fmt == "E01":
            ver_hasher = MultiHasher(use_md5=request.use_md5, use_sha1=request.use_sha1, use_sha256=request.use_sha256)
            with E01ImageReader(raw_res.output_path) as e01r:
                total_sz = e01r.size_bytes
                off = 0
                step = 1024 * 1024
                while off < total_sz:
                    if cancel_check and cancel_check():
                        break
                    chunk = e01r.read_at(off, min(step, total_sz - off))
                    if not chunk:
                        break
                    ver_hasher.update(chunk)
                    off += len(chunk)
                    if progress_cb:
                        progress_cb("Verifying E01 integrity", off, total_sz, len(raw_res.read_errors))
            ver_hashes = ver_hasher.finalize() if not (cancel_check and cancel_check()) else None
        else:
            ver_hashes = hash_raw_image_file(
                raw_res.output_path,
                use_md5=request.use_md5,
                use_sha1=request.use_sha1,
                use_sha256=request.use_sha256,
                progress_cb=(
                    (lambda done, total: progress_cb("Verifying image integrity", done, total, len(raw_res.read_errors)))
                    if progress_cb
                    else None
                ),
                cancel_check=cancel_check,
            )
        if ver_hashes is not None:
            verification = compare_hashes(raw_res.hashes, ver_hashes)

    ended_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    duration = time.monotonic() - t0
    out_file = Path(raw_res.output_path)
    image_size = out_file.stat().st_size if out_file.exists() else 0

    out_reports_dir = reports_dir or DEFAULT_REPORTS_DIR
    out_reports_dir.mkdir(parents=True, exist_ok=True)
    stem = out_file.stem
    json_path = out_reports_dir / f"{stem}_acquisition_report.json"
    txt_path = out_reports_dir / f"{stem}_acquisition_report.txt"

    _write_reports(
        json_path=json_path,
        txt_path=txt_path,
        request=request,
        output_path=str(out_file),
        image_size=image_size,
        started_at=started_at,
        ended_at=ended_at,
        duration=duration,
        completed=raw_res.completed,
        cancelled=raw_res.cancelled,
        acq_hashes=raw_res.hashes,
        verification=verification,
        read_errors=raw_res.read_errors,
    )

    if record_in_db and raw_res.completed:
        try:
            CaseManager().record_acquisition(
                case_meta=request.case_meta,
                source_device=request.source_label,
                image_path=str(out_file),
                image_format=fmt,
                compression_level="None",
                md5_hash=raw_res.hashes.md5,
                sha256_hash=raw_res.hashes.sha256,
                verified=bool(verification and verification.verified),
                size_bytes=image_size,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to record acquisition in SQLite: %s", exc)

    return AcquisitionReport(
        image_path=str(out_file),
        image_format=fmt,
        source_device=request.source_label,
        source_capacity_bytes=request.source_capacity_bytes,
        image_size_bytes=image_size,
        started_at_utc=started_at,
        ended_at_utc=ended_at,
        duration_seconds=duration,
        completed=raw_res.completed,
        cancelled=raw_res.cancelled,
        acquisition_hashes=raw_res.hashes,
        verification=verification,
        read_errors=raw_res.read_errors,
        report_json_path=str(json_path),
        report_txt_path=str(txt_path),
    )


def _write_reports(
    *,
    json_path: Path,
    txt_path: Path,
    request: AcquisitionRequest,
    output_path: str,
    image_size: int,
    started_at: str,
    ended_at: str,
    duration: float,
    completed: bool,
    cancelled: bool,
    acq_hashes: HashResult,
    verification: VerificationResult | None,
    read_errors: list[ReadErrorRecord],
) -> None:
    payload = {
        "case_information": {
            "case_number": request.case_meta.case_number,
            "evidence_number": request.case_meta.evidence_number,
            "examiner": request.case_meta.examiner,
            "description": request.case_meta.description,
            "notes": request.case_meta.notes,
        },
        "source_device": request.source_label,
        "source_path": request.source_path,
        "source_capacity_bytes": request.source_capacity_bytes,
        "image_path": output_path,
        "image_format": request.image_format,
        "image_size_bytes": image_size,
        "started_at_utc": started_at,
        "ended_at_utc": ended_at,
        "duration_seconds": round(duration, 2),
        "completed": completed,
        "cancelled": cancelled,
        "acquisition_hashes": acq_hashes.as_dict(),
        "verification": {
            "performed": verification is not None,
            "verified": verification.verified if verification else False,
            "timestamp_utc": verification.timestamp_utc if verification else None,
            "verification_hashes": verification.verification_hashes.as_dict() if verification else {},
            "mismatched_algorithms": verification.mismatched_algorithms if verification else [],
        },
        "read_error_count": len(read_errors),
        "read_errors": [
            {
                "offset_bytes": e.offset_bytes,
                "length_bytes": e.length_bytes,
                "error_message": e.error_message,
                "replacement": e.replacement,
            }
            for e in read_errors
        ],
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        "FORENSIC — ACQUISITION REPORT",
        "=" * 48,
        f"Status:          {'COMPLETE' if completed else ('CANCELLED' if cancelled else 'INCOMPLETE')}",
        f"Source Device:   {request.source_label}",
        f"Source Capacity: {format_bytes(request.source_capacity_bytes)}",
        f"Image Format:    {request.image_format}",
        f"Image Path:      {output_path}",
        f"Image Size:      {format_bytes(image_size)}",
        f"Started (UTC):   {started_at}",
        f"Ended (UTC):     {ended_at}",
        f"Duration (sec):  {duration:.2f}",
        f"Read Errors:     {len(read_errors)}",
        "",
        "Acquisition Hashes:",
    ]
    for k, v in acq_hashes.as_dict().items():
        lines.append(f"  {k}: {v}")
    if verification:
        lines.append("")
        lines.append(f"Verification Result: {'MATCH (VERIFIED)' if verification.verified else 'MISMATCH (UNVERIFIED)'}")
        lines.append(f"Verified (UTC):      {verification.timestamp_utc}")
        for k, v in verification.verification_hashes.as_dict().items():
            lines.append(f"  {k}: {v}")
    txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
