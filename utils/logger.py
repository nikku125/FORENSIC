"""Structured local application logger for FORENSIC.

Logs operational events (device detection, selection, permission errors,
disconnections, read errors) without recording raw disk or personal file data.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from backend.core.config import DATA_DIR

LOG_DIR = DATA_DIR / "logs"
LOG_FILE = LOG_DIR / "forensic_app.log"

_CONFIGURED = False


def get_logger(name: str = "forensic") -> logging.Logger:
    """Return a configured logger writing to data/logs/forensic_app.log."""
    global _CONFIGURED
    if not _CONFIGURED:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        root_logger = logging.getLogger("forensic")
        root_logger.setLevel(logging.INFO)
        root_logger.propagate = False

        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        file_handler = RotatingFileHandler(
            LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

        _CONFIGURED = True

    if name == "forensic" or name.startswith("forensic."):
        return logging.getLogger(name)
    return logging.getLogger(f"forensic.{name}")
