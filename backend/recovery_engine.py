"""High-level recovery engine orchestrating carving, validation, DB, and reports."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from backend.core.config import DEFAULT_REPORTS_DIR
from backend.destination_validator import validate_recovery_destination
from backend.file_carver import CarvedFileRecord, carve_raw_image
from backend.recovery_database import RecoveryDatabase
from backend.recovery_report import export_recovery_reports


@dataclass(frozen=True)
class RecoveryRunSummary:
    source_image: str
    destination: str
    mode: str
    records: list[CarvedFileRecord]
    duration_seconds: float
    report_json: str
    report_csv: str
    report_txt: str


def run_recovery(
    source_image_path: str | Path,
    destination_dir: str | Path,
    *,
    mode: str = "Deep Recovery",
    extensions: set[str] | None = None,
    skip_duplicates: bool = False,
    case_id: str = "UNASSIGNED",
    progress_cb: Callable[[int, int, int], None] | None = None,
    on_file_carved: Callable[[CarvedFileRecord], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
    reports_dir: Path | None = None,
    record_in_db: bool = True,
) -> RecoveryRunSummary:
    """Run genuine signature-based carving recovery on a RAW forensic image."""
    t0 = time.monotonic()
    validate_recovery_destination(destination_dir, source_image_path)

    records = carve_raw_image(
        source_image_path,
        destination_dir,
        extensions=extensions,
        skip_duplicates=skip_duplicates,
        progress_cb=progress_cb,
        on_file_carved=on_file_carved,
        cancel_check=cancel_check,
    )

    if record_in_db and records:
        RecoveryDatabase().save_carved_records(case_id, records)

    out_reports = reports_dir or DEFAULT_REPORTS_DIR
    r_json, r_csv, r_txt = export_recovery_reports(
        records,
        out_reports,
        source_image=str(source_image_path),
        recovery_method=mode,
        destination=str(destination_dir),
    )

    return RecoveryRunSummary(
        source_image=str(source_image_path),
        destination=str(destination_dir),
        mode=mode,
        records=records,
        duration_seconds=time.monotonic() - t0,
        report_json=r_json,
        report_csv=r_csv,
        report_txt=r_txt,
    )
