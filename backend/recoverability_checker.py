"""Preliminary file recoverability assessment without arbitrary percentages."""

from __future__ import annotations

from dataclasses import dataclass

TRIM_WARNING = (
    "Overwritten data and SSD TRIM operations may make deleted file recovery impossible."
)


@dataclass(frozen=True)
class RecoverabilityAssessment:
    status: str
    reason: str


def assess_recoverability(
    *,
    is_deleted: bool,
    has_data_runs: bool,
    blocks_reallocated: bool = False,
    content_accessible: bool = True,
) -> RecoverabilityAssessment:
    """Assess recoverability honestly based on metadata and allocation evidence."""
    if not is_deleted:
        if content_accessible:
            return RecoverabilityAssessment("Likely recoverable", "File entry is allocated and active.")
        return RecoverabilityAssessment("Unknown", "File entry is active, but content accessibility could not be verified.")

    if not has_data_runs:
        return RecoverabilityAssessment(
            "Metadata only",
            "Deleted directory/MFT entry exists, but no intact data runs/clusters were found.",
        )
    if blocks_reallocated:
        return RecoverabilityAssessment(
            "Potentially partially recoverable",
            "One or more clusters appear reallocated; partial or overwritten content is likely.",
        )
    if not content_accessible:
        return RecoverabilityAssessment(
            "Unrecoverable",
            "Referenced data blocks are inaccessible or outside valid partition bounds.",
        )
    return RecoverabilityAssessment(
        "Likely recoverable",
        "Deleted entry references unallocated data runs that have not been marked reallocated.",
    )
