# FORENSIC

**All-in-One Digital Forensics & Data Recovery Platform**  
Developed by **Nikhil Nayak** · Copyright © 2026 Nikhil Nayak. All rights reserved.

FORENSIC is a desktop digital forensics and data recovery application built with Python and PySide6. It combines bit-stream RAW DD disk imaging, read-only filesystem analysis, signature-based file carving, selective file recovery, case management, and local reporting inside a single dark emerald interface.

---

## Core Features

- **Read-Only Forensic Imaging (RAW `.dd`)**: Sector-by-sector disk acquisition with MD5, SHA-1, and SHA-256 hashing and post-acquisition integrity verification.
- **Filesystem Analysis (`pytsk3`)**: Partition detection (MBR/GPT), active/deleted file enumeration, and 64-bit-safe RAW image reading on Windows (> 2 GiB).
- **Deep Scan File Carving**: Container-aware carving for photos (JPG, PNG, GIF, BMP), videos (MP4/MOV/M4V/3GP with `pdin` box support, MKV/WebM EBML, AVI with `LIST/hdrl` check), PDFs, documents, audio, and archives.
- **Live Analysis Results**: Progressive category tabs, search, thumbnail gallery, preview, safe cancellation, and automatic staging cache cleanup on exit.
- **Selective Recovery**: Export only user-selected files to a separate destination drive with safe path handling.
- **Case Management & Reporting**: Local SQLite database (`%LOCALAPPDATA%\FORENSIC`), audit logs, and CSV/HTML/TXT/JSON reports (with CSV formula-injection neutralization and HTML escaping).
- **Built-in User Manual**: Accessible directly from the **Manual** button in the top-right bar.

## Technology Stack

- **Language:** Python 3
- **GUI:** PySide6 (Qt 6)
- **Forensics & Media:** `pytsk3`, `libewf-python`, `Pillow`, `pypdf`, `psutil`
- **Database:** SQLite 3 (local, offline-first)
- **Packaging (Windows):** PyInstaller + Inno Setup 6

## System Requirements (Windows)

- **OS:** Windows 10 (64-bit) or Windows 11 (64-bit)
- **RAM:** 8 GB minimum (12 GB+ recommended for large multi-GB images)
- **Storage:** 500 MB for installation + separate drive for forensic images and recovered files
- **Privileges:** Administrator access required for physical disk acquisition

## Security & Privacy

- **100% offline-first:** No telemetry, analytics, or external uploads.
- **Read-only evidence policy:** Locked permanently; original evidence devices are never modified.
- **Data separation:** User data lives in `%LOCALAPPDATA%\FORENSIC`, separate from `C:\Program Files\FORENSIC`.
- See [SECURITY.md](SECURITY.md) and [SECURITY_AUDIT_REPORT.md](SECURITY_AUDIT_REPORT.md) for details.

## Platform Status

- **Windows 10 / 11 (64-bit):** Supported (installer built locally; currently unsigned).
- **macOS (Apple Silicon / Intel):** In development — GitHub Actions workflow prepared at `.github/workflows/build_macos.yml`. Direct physical disk acquisition is Windows-only at this stage; image analysis and recovery are the macOS target.

## Known Limitations

- Windows installer is currently **unsigned** (no Authenticode certificate configured).
- External CLI tools (`photorec_win`, `ffmpeg`, `ffprobe`, `fls`) are optional and not bundled.
- Clean Windows 10/11 VM install/uninstall verification and native macOS hardware testing remain pending.

## License & Author

- **Developer:** Nikhil Nayak
- **Copyright:** Copyright © 2026 Nikhil Nayak. All rights reserved.
- Third-party open-source licenses are listed in `release/THIRD_PARTY_LICENSES.txt`.
