"""Application configuration, versioning, storage paths, and forensic safety policy."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "FORENSIC"
APP_TITLE = "FORENSIC — All-in-One Digital Forensics and Data Recovery Platform"
APP_SUBTITLE = "All-in-One Digital Forensics & Data Recovery Platform"
APP_VERSION = "1.0.0"
APP_PUBLISHER = "Nikhil Nayak"
APP_PLATFORM = "Windows x64"
PHASE_LABEL = "v1.0.0 — Production Release"
UPDATE_MANIFEST_URL = ""  # Configure once official website/release host is live.

# Locked safety invariants enforced across the application.
ENFORCE_READ_ONLY_ACCESS = True
REQUIRE_SEPARATE_RECOVERY_DRIVE = True
ALLOW_DESTRUCTIVE_OPERATIONS = False


def get_app_base_dir() -> Path:
    """Return the read-only application root (works both from source and PyInstaller bundle)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent.parent


def get_resource_path(*parts: str) -> Path:
    """Resolve a bundled read-only resource path safely inside source or frozen builds."""
    return get_app_base_dir().joinpath(*parts)


def get_user_data_root() -> Path:
    """Return writable per-user data root (%LOCALAPPDATA%\\FORENSIC on Windows)."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / APP_NAME
    return Path.home() / f".{APP_NAME.lower()}"


BASE_DIR = get_app_base_dir()
USER_DATA_DIR = get_user_data_root()

CONFIG_DIR = USER_DATA_DIR / "config"
DATABASE_DIR = USER_DATA_DIR / "database"
LOGS_DIR = USER_DATA_DIR / "logs"
CACHE_DIR = USER_DATA_DIR / "cache"
THUMBNAILS_DIR = USER_DATA_DIR / "thumbnails"
SCAN_SESSIONS_DIR = USER_DATA_DIR / "scan_sessions"
CRASH_REPORTS_DIR = USER_DATA_DIR / "crash_reports"

# Ensure writable application directories exist on startup (never writes to Program Files).
for _d in (
    CONFIG_DIR,
    DATABASE_DIR,
    LOGS_DIR,
    CACHE_DIR,
    THUMBNAILS_DIR,
    SCAN_SESSIONS_DIR,
    CRASH_REPORTS_DIR,
):
    try:
        _d.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass

# Legacy fallback: keep existing dev DB path readable if present in source mode only.
_LEGACY_DB = BASE_DIR / "data" / "forensic_cases.db"
if not getattr(sys, "frozen", False) and _LEGACY_DB.exists():
    DATA_DIR = BASE_DIR / "data"
    DB_PATH = _LEGACY_DB
else:
    DATA_DIR = USER_DATA_DIR
    DB_PATH = DATABASE_DIR / "forensic_cases.db"

DEFAULT_REPORTS_DIR = USER_DATA_DIR / "reports"
DEFAULT_IMAGES_DIR = Path.home() / "Documents" / "FORENSIC_Images"
DEFAULT_RECOVERY_DIR = Path.home() / "Documents" / "FORENSIC_Recovered"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
