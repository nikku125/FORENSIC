"""Persistent local application settings manager (data/settings.json)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from backend.core.config import DATA_DIR, DEFAULT_IMAGES_DIR, DEFAULT_REPORTS_DIR

SETTINGS_PATH = DATA_DIR / "settings.json"


@dataclass
class AppSettings:
    theme: str = "Obsidian Charcoal / Emerald"
    default_image_format: str = "DD"
    default_compression: str = "fast"
    default_hash_algorithm: str = "SHA-256"
    default_scan_mode: str = "Quick Scan"
    default_images_dir: str = str(DEFAULT_IMAGES_DIR)
    default_reports_dir: str = str(DEFAULT_REPORTS_DIR)
    default_recovery_dir: str = str(DATA_DIR / "recovered")
    chunk_size_mb: int = 1
    default_report_format: str = "HTML"


class SettingsManager:
    """Loads and saves application settings locally without disabling safety rules."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or SETTINGS_PATH

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            defaults = asdict(AppSettings())
            filtered = {k: raw[k] for k in defaults if k in raw}
            return AppSettings(**{**defaults, **filtered})
        except Exception:  # noqa: BLE001
            return AppSettings()

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")

    def restore_defaults(self) -> AppSettings:
        defaults = AppSettings()
        self.save(defaults)
        return defaults
