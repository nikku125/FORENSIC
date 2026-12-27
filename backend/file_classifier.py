"""Extension-based file categorization for discovered forensic records."""

from __future__ import annotations

from pathlib import Path

CATEGORY_EXTENSIONS: dict[str, set[str]] = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif", ".ico", ".svg"},
    "Videos": {".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v"},
    "Audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a"},
    "Documents": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".rtf", ".csv", ".odt"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"},
    "Executables": {".exe", ".dll", ".sys", ".msi", ".bat", ".cmd", ".ps1"},
    "Databases": {".db", ".sqlite", ".sqlite3", ".mdb", ".accdb", ".sql"},
    "Source code": {".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".cs", ".html", ".css", ".json", ".xml"},
}


def classify_file(filename: str) -> tuple[str, str]:
    """Return (category, classification_method) based on file extension."""
    ext = Path(filename).suffix.lower()
    if not ext:
        return "Other files", "extension-based (no extension)"
    for category, exts in CATEGORY_EXTENSIONS.items():
        if ext in exts:
            return category, f"extension-based ({ext})"
    return "Other files", f"extension-based ({ext})"
