"""Phase 1 stub for forensic image analysis (partitions, artifacts, hashing)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ScanConfig:
    image_path: str
    scan_deleted: bool = True
    carve_files: bool = True
    extract_metadata: bool = True
    hash_files: bool = True
    keyword_index: bool = False


class AnalyzerService:
    """Placeholder interface for future forensic analysis engine."""

    def start_analysis(self, config: ScanConfig) -> None:
        raise NotImplementedError(
            "Phase 1 is frontend-only. Forensic analysis engine is planned for Phase 2."
        )
