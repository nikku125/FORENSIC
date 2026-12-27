"""Professional HTML forensic report generator."""

from __future__ import annotations

import html
from pathlib import Path


def generate_html_report(
    title: str,
    sections: dict[str, list[tuple[str, str]]],
    output_path: str | Path,
) -> Path:
    """Render a clean, self-contained HTML report to `output_path`."""
    parts = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>",
        f"<title>{html.escape(title)}</title>",
        "<style>",
        "body{font-family:'Segoe UI',sans-serif;background:#0E1117;color:#E6EDF3;margin:32px;}",
        "h1{color:#34D399;border-bottom:2px solid #2A313C;padding-bottom:8px;}",
        "h2{color:#E6EDF3;margin-top:24px;}",
        "table{width:100%;border-collapse:collapse;margin-top:8px;background:#161B22;}",
        "th,td{border:1px solid #2A313C;padding:8px 10px;text-align:left;font-size:13px;}",
        "th{background:#1C2128;color:#9BA7B4;width:240px;}",
        ".note{margin-top:28px;color:#9BA7B4;font-size:12px;}",
        "</style></head><body>",
        f"<h1>{html.escape(title)}</h1>",
    ]
    for sec_title, rows in sections.items():
        parts.append(f"<h2>{html.escape(sec_title)}</h2><table>")
        for k, v in rows:
            parts.append(f"<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>")
        parts.append("</table>")
    parts.append(
        "<p class='note'>Generated locally by FORENSIC. "
        "This report does not claim legal admissibility or certified forensic compliance.</p>"
        "</body></html>"
    )
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts), encoding="utf-8")
    return out
