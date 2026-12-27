"""PDF forensic report generator using ReportLab when installed."""

from __future__ import annotations

import importlib.util
from pathlib import Path


def is_reportlab_available() -> bool:
    return importlib.util.find_spec("reportlab") is not None


def generate_pdf_report(
    title: str,
    sections: dict[str, list[tuple[str, str]]],
    output_path: str | Path,
) -> Path:
    """Generate a PDF report using ReportLab; raises RuntimeError if unavailable."""
    if not is_reportlab_available():
        raise RuntimeError(
            "PDF report generation requires 'reportlab'. Install it with: pip install reportlab"
        )
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from reportlab.lib import colors

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out), pagesize=letter)
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]

    for sec_title, rows in sections.items():
        story.append(Paragraph(sec_title, styles["Heading2"]))
        table_data = [[str(k), str(v)] for k, v in rows] or [["Info", "No records"]]
        tbl = Table(table_data, colWidths=[180, 340])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E5E7EB")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(tbl)
        story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            "Generated locally by FORENSIC. Not certified for legal admissibility.",
            styles["Italic"],
        )
    )
    doc.build(story)
    return out
