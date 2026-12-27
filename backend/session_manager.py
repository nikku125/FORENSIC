"""Local session persistence and image availability/change checks."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from backend.core.config import DATA_DIR

SESSION_PATH = DATA_DIR / "session.json"


@dataclass
class SessionState:
    active_case_id: str = ""
    last_image_path: str = ""
    last_image_size: int = 0
    last_image_mtime: float = 0.0
    last_scan_mode: str = "Quick Scan"
    last_recovery_dir: str = ""


class SessionManager:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or SESSION_PATH

    def save(self, state: SessionState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(asdict(state), indent=2), encoding="utf-8")

    def load(self) -> SessionState:
        if not self.path.exists():
            return SessionState()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            defaults = asdict(SessionState())
            return SessionState(**{**defaults, **{k: raw[k] for k in defaults if k in raw}})
        except Exception:  # noqa: BLE001
            return SessionState()

    def check_image_freshness(self, state: SessionState) -> tuple[bool, str]:
        """Verify whether the last analysed image still exists and is unchanged."""
        if not state.last_image_path:
            return False, "No previous image in session."
        p = Path(state.last_image_path)
        if not p.exists():
            return False, f"Image no longer exists at '{p}'."
        st = p.stat()
        if state.last_image_size and st.st_size != state.last_image_size:
            return False, "Image size has changed since last analysis; re-analysis recommended."
        if state.last_image_mtime and abs(st.st_mtime - state.last_image_mtime) > 1.0:
            return False, "Image modification timestamp has changed since last analysis."
        return True, "Image is available and unchanged."
