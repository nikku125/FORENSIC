"""Direct data recovery orchestrator reusing existing analysis and carving engines."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from backend.recovery_engine import RecoveryRunSummary, run_recovery


@dataclass(frozen=True)
class DirectRecoveryConfig:
    source_path: str
    destination_dir: str
    mode: str = "Deep Recovery"  # "Direct Scan" or "Safe Image-Based Recovery"
    extensions: set[str] | None = None
    skip_duplicates: bool = False
    case_id: str = "AUTO-SESSION"


def execute_direct_recovery_from_image(config: DirectRecoveryConfig) -> RecoveryRunSummary:
    """Execute genuine file carving recovery from a RAW image source."""
    return run_recovery(
        source_image_path=Path(config.source_path),
        destination_dir=Path(config.destination_dir),
        mode=config.mode,
        extensions=config.extensions,
        skip_duplicates=config.skip_duplicates,
        case_id=config.case_id,
    )
