"""Phase 1 stub for read-only forensic disk imaging (E01 / RAW)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ImageAcquisitionConfig:
    source_device_id: str
    destination_dir: str
    image_format: str  # "E01" or "RAW"
    compression: str
    verify_md5: bool = True
    verify_sha256: bool = True
    case_number: str = ""
    evidence_number: str = ""
    examiner: str = ""


class ImagerService:
    """Placeholder interface for future read-only acquisition backend."""

    def start_acquisition(self, config: ImageAcquisitionConfig) -> None:
        raise NotImplementedError(
            "Phase 1 is frontend-only. Read-only imaging backend is planned for Phase 2."
        )
