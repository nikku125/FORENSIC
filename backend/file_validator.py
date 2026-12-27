"""Format-specific validator for recovered files (Pillow, pypdf, zipfile)."""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ValidationResult:
    status: str  # "Extracted and format validated", "Extracted but integrity unknown", "Corrupted"
    detail: str
    detected_extension: str | None = None


def validate_recovered_file(path: str | Path) -> ValidationResult:
    """Validate a recovered file safely without executing its contents."""
    p = Path(path)
    if not p.exists() or p.stat().st_size == 0:
        return ValidationResult("Corrupted", "File is missing or empty.")

    ext = p.suffix.lower()

    if ext in (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif"):
        try:
            from PIL import Image

            with Image.open(p) as img:
                img.verify()
            return ValidationResult("Extracted and format validated", f"Valid image decoded via Pillow ({ext}).")
        except Exception as exc:  # noqa: BLE001
            return ValidationResult("Corrupted", f"Image validation failed: {exc}")

    if ext in (".zip", ".docx", ".xlsx", ".pptx"):
        try:
            with zipfile.ZipFile(p, "r") as zf:
                bad = zf.testzip()
                if bad is not None:
                    return ValidationResult("Corrupted", f"ZIP CRC check failed on member '{bad}'.")
                names = set(zf.namelist())
                if ext == ".zip":
                    if "word/document.xml" in names:
                        return ValidationResult("Extracted and format validated", "Valid DOCX (OOXML) archive.", ".docx")
                    if "xl/workbook.xml" in names:
                        return ValidationResult("Extracted and format validated", "Valid XLSX (OOXML) archive.", ".xlsx")
                    if "ppt/presentation.xml" in names:
                        return ValidationResult("Extracted and format validated", "Valid PPTX (OOXML) archive.", ".pptx")
                return ValidationResult("Extracted and format validated", f"Valid ZIP archive ({len(names)} entries).")
        except Exception as exc:  # noqa: BLE001
            return ValidationResult("Corrupted", f"ZIP/OOXML validation failed: {exc}")

    if ext == ".pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(p))
            count = len(reader.pages)
            return ValidationResult("Extracted and format validated", f"Valid PDF structure ({count} page(s)).")
        except Exception as exc:  # noqa: BLE001
            return ValidationResult("Corrupted", f"PDF validation failed: {exc}")

    return ValidationResult("Extracted but integrity unknown", f"No structural validator available for '{ext or 'unknown'}'.")
