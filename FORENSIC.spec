# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for FORENSIC v1.0.0 (Windows x64 one-directory build)."""

from pathlib import Path

ROOT = Path(SPECPATH)

datas = [
    (str(ROOT / "frontend" / "assets"), "frontend/assets"),
    (str(ROOT / "FORENSIC_User_Manual.pdf"), "."),
]

hiddenimports = [
    "pytsk3",
    "pyewf",
    "win32api",
    "win32con",
    "win32file",
    "PIL",
    "pypdf",
    "psutil",
    "sqlite3",
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "torch", "transformers", "notebook"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FORENSIC",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ROOT / "frontend" / "assets" / "forensic_logo.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="FORENSIC",
)
