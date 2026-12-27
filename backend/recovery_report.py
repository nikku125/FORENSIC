"""Recovery report exporter supporting JSON, CSV, and TXT formats."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.file_carver import CarvedFileRecord


def _csv_safe(value: object) -> str:
    """Neutralize CSV formula injection (Excel/Calc) by prefixing dangerous leading chars."""
    s = str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def export_recovery_reports(
    records: list[CarvedFileRecord],
    output_dir: str | Path,
    *,
    source_image: str,
    recovery_method: str,
    destination: str,
    stem: str = "recovery_report",
) -> tuple[str, str, str]:
    """Write JSON, CSV, and TXT recovery reports and return their paths."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    json_path = out / f"{stem}.json"
    csv_path = out / f"{stem}.csv"
    txt_path = out / f"{stem}.txt"

    payload = {
        "source_image": source_image,
        "recovery_method": recovery_method,
        "destination": destination,
        "total_recovered": len(records),
        "total_bytes": sum(r.size_bytes for r in records),
        "files": [r.__dict__ for r in records],
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Filename", "Category", "SizeBytes", "SourceOffset", "ValidationStatus", "SHA256", "OutputPath"])
        for r in records:
            writer.writerow([
                _csv_safe(r.filename),
                _csv_safe(r.category),
                r.size_bytes,
                r.source_offset_bytes,
                _csv_safe(r.validation_status),
                _csv_safe(r.sha256),
                _csv_safe(r.output_path),
            ])

    lines = [
        "FORENSIC — RECOVERY REPORT",
        "=" * 48,
        f"Source Image:    {source_image}",
        f"Recovery Method: {recovery_method}",
        f"Destination:     {destination}",
        f"Total Recovered: {len(records)}",
        f"Total Bytes:     {sum(r.size_bytes for r in records):,}",
        "",
    ]
    for r in records:
        lines.append(f"- {r.filename} ({r.size_bytes} B) | {r.validation_status} | SHA-256: {r.sha256}")
    txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return str(json_path), str(csv_path), str(txt_path)
