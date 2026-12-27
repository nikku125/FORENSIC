"""Runtime dependency checker for core and optional forensic libraries."""

from __future__ import annotations

import importlib.util
import shutil
from dataclasses import dataclass


@dataclass(frozen=True)
class DependencyStatus:
    name: str
    available: bool
    kind: str  # "Python" or "CLI"
    purpose: str


def check_all_dependencies() -> list[DependencyStatus]:
    """Return actual installation status of dependencies on this system."""
    py_deps = [
        ("PySide6", "Desktop GUI framework"),
        ("win32api", "Windows API bindings (pywin32)"),
        ("PIL", "Image decoding & validation (Pillow)"),
        ("pypdf", "PDF structure validation"),
        ("reportlab", "PDF report generation"),
        ("pytsk3", "The Sleuth Kit Python bindings (NTFS/FAT deep scan)"),
        ("pyewf", "libewf Python bindings (E01 read/write)"),
    ]
    cli_deps = [
        ("ewfacquire", "libewf E01 acquisition CLI"),
        ("ewfinfo", "libewf E01 reader CLI"),
        ("fls", "The Sleuth Kit file listing CLI"),
        ("mmls", "The Sleuth Kit partition listing CLI"),
        ("icat", "The Sleuth Kit inode extraction CLI"),
        ("photorec_win", "PhotoRec file carving engine (Windows)"),
        ("ffprobe", "FFprobe media stream/container validator"),
        ("ffmpeg", "FFmpeg media decoding & remux tool"),
    ]
    results = [
        DependencyStatus(name, importlib.util.find_spec(name) is not None, "Python", purpose)
        for name, purpose in py_deps
    ]
    results.extend(
        DependencyStatus(name, shutil.which(name) is not None, "CLI", purpose)
        for name, purpose in cli_deps
    )
    return results
