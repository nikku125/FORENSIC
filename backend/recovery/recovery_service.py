"""Phase 1 stub for non-destructive deleted file recovery."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RecoveryRequest:
    source_id: str
    destination_drive: str
    selected_file_ids: list[str]
    preserve_directory_structure: bool = True
    compute_hashes: bool = True


class RecoveryService:
    """Placeholder interface for future read-only recovery backend."""

    def recover_files(self, request: RecoveryRequest) -> None:
        raise NotImplementedError(
            "Phase 1 is frontend-only. Recovery engine will require a separate physical destination drive."
        )
