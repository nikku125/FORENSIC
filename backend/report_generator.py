"""Unified forensic report generator supporting HTML, PDF, JSON, CSV, and TXT."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.html_report import generate_html_report
from backend.pdf_report import generate_pdf_report


def _csv_safe(value: object) -> str:
    """Neutralize CSV formula injection (Excel/Calc) by prefixing dangerous leading chars."""
    s = str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def generate_report(
    report_format: str,
    title: str,
    sections: dict[str, list[tuple[str, str]]],
    output_path: str | Path,
) -> Path:
    """Export a structured forensic report in the requested format."""
    fmt = report_format.upper()
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "HTML":
        return generate_html_report(title, sections, out)
    if fmt == "PDF":
        return generate_pdf_report(title, sections, out)
    if fmt == "JSON":
        payload = {"title": title, "sections": {k: dict(v) for k, v in sections.items()}}
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return out
    if fmt == "CSV":
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Section", "Field", "Value"])
            for sec, rows in sections.items():
                for k, v in rows:
                    writer.writerow([_csv_safe(sec), _csv_safe(k), _csv_safe(v)])
        return out
    if fmt == "TXT":
        lines = [title, "=" * len(title), ""]
        for sec, rows in sections.items():
            lines.append(sec)
            lines.append("-" * len(sec))
            for k, v in rows:
                lines.append(f"  {k}: {v}")
            lines.append("")
        out.write_text("\n".join(lines), encoding="utf-8")
        return out
    raise ValueError(f"Unsupported report format: '{report_format}'")
