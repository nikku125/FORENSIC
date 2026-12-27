"""High-level forensic image analyser orchestrating format, partition, and FS analysis."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from backend.analysis_database import AnalysisDatabase
from backend.e01_image_reader import check_e01_reader_availability, find_e01_segments
from backend.filesystem_analyser import check_tsk_availability, scan_partition_with_pytsk3
from backend.image_reader import detect_image_format
from backend.metadata_extractor import DiscoveredFile
from backend.partition_detector import PartitionInfo, detect_partitions_in_raw_image
from utils.logger import get_logger

logger = get_logger("forensic_analyser")


@dataclass(frozen=True)
class AnalysisSummary:
    run_id: str
    image_path: str
    image_format: str
    image_size_bytes: int
    partition_scheme: str
    partitions: list[PartitionInfo]
    discovered_files: list[DiscoveredFile]
    scan_mode: str
    status: str  # "Completed", "Cancelled", "Partial (TSK Missing)", "Failed"
    duration_seconds: float
    warnings: list[str] = field(default_factory=list)


def analyse_forensic_image(
    image_path: str | Path,
    *,
    scan_mode: str = "Quick Scan",
    progress_cb: Callable[[str], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
    record_in_db: bool = True,
) -> AnalysisSummary:
    """Analyse a real forensic image file in strictly read-only mode."""
    t0 = time.monotonic()
    path = Path(image_path)
    warnings: list[str] = []

    if progress_cb:
        progress_cb("Detecting forensic image format by file signature...")
    img_format = detect_image_format(path)
    img_size = path.stat().st_size

    db = AnalysisDatabase() if record_in_db else None
    run_id = db.create_run(str(path), img_format, scan_mode) if db else "NO-DB"

    if img_format == "E01":
        segments = find_e01_segments(path)
        if progress_cb:
            progress_cb(f"Detected E01 signature ({len(segments)} segment(s))...")
        e01_status = check_e01_reader_availability()
        if not e01_status.available:
            warnings.append(e01_status.detail)
            if db:
                db.finalize_run(run_id, "Partial (libewf Missing)", 0, 0)
            return AnalysisSummary(
                run_id=run_id,
                image_path=str(path),
                image_format=img_format,
                image_size_bytes=img_size,
                partition_scheme="Unknown (libewf required)",
                partitions=[],
                discovered_files=[],
                scan_mode=scan_mode,
                status="Partial (libewf Missing)",
                duration_seconds=time.monotonic() - t0,
                warnings=warnings,
            )

    if cancel_check and cancel_check():
        if db:
            db.finalize_run(run_id, "Cancelled", 0, 0)
        return AnalysisSummary(
            run_id=run_id,
            image_path=str(path),
            image_format=img_format,
            image_size_bytes=img_size,
            partition_scheme="Cancelled",
            partitions=[],
            discovered_files=[],
            scan_mode=scan_mode,
            status="Cancelled",
            duration_seconds=time.monotonic() - t0,
            warnings=warnings,
        )

    if progress_cb:
        progress_cb("Parsing MBR/GPT partition table and boot sectors...")
    scheme, partitions = detect_partitions_in_raw_image(str(path))
    if db:
        db.save_partitions(run_id, scheme, partitions)

    tsk_status = check_tsk_availability()
    discovered_files: list[DiscoveredFile] = []
    if not tsk_status.available:
        warnings.append(tsk_status.detail)
        final_status = "Completed (Partition Table Only — TSK Missing)"
    else:
        for p in partitions:
            if cancel_check and cancel_check():
                final_status = "Cancelled"
                break
            if p.offset_bytes is None:
                continue
            if progress_cb:
                progress_cb(f"Scanning partition {p.partition_number} ({p.file_system}) via pytsk3...")
            try:
                part_files = scan_partition_with_pytsk3(
                    path,
                    partition_offset=p.offset_bytes,
                    partition_number=p.partition_number,
                    file_system_hint=p.file_system,
                    cancel_check=cancel_check,
                )
                discovered_files.extend(part_files)
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"Partition {p.partition_number} ({p.file_system}): {exc}")
        if db and discovered_files:
            db.save_files_batch(run_id, discovered_files)
        final_status = "Cancelled" if (cancel_check and cancel_check()) else "Completed"

    deleted_count = sum(1 for f in discovered_files if f.status == "Deleted")
    if db:
        db.finalize_run(run_id, final_status, len(discovered_files), deleted_count)

    logger.info(
        "Analysed '%s' (format=%s, scheme=%s, partitions=%d, files=%d, deleted=%d, status=%s).",
        path.name, img_format, scheme, len(partitions), len(discovered_files), deleted_count, final_status,
    )

    return AnalysisSummary(
        run_id=run_id,
        image_path=str(path),
        image_format=img_format,
        image_size_bytes=img_size,
        partition_scheme=scheme,
        partitions=partitions,
        discovered_files=discovered_files,
        scan_mode=scan_mode,
        status=final_status,
        duration_seconds=time.monotonic() - t0,
        warnings=warnings,
    )
