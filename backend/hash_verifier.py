"""Incremental cryptographic hashing (MD5, SHA-1, SHA-256) and verification."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class HashResult:
    """Digest values computed over a single logical data stream."""

    md5: str | None = None
    sha1: str | None = None
    sha256: str | None = None

    def as_dict(self) -> dict[str, str]:
        out: dict[str, str] = {}
        if self.md5 is not None:
            out["MD5"] = self.md5
        if self.sha1 is not None:
            out["SHA-1"] = self.sha1
        if self.sha256 is not None:
            out["SHA-256"] = self.sha256
        return out


@dataclass(frozen=True)
class VerificationResult:
    """Result of comparing acquisition hashes against independent verification hashes."""

    acquisition_hashes: HashResult
    verification_hashes: HashResult
    verified: bool
    mismatched_algorithms: list[str] = field(default_factory=list)
    timestamp_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    )


class MultiHasher:
    """Streaming multi-algorithm hasher with bounded O(1) memory usage."""

    def __init__(self, use_md5: bool = False, use_sha1: bool = False, use_sha256: bool = True) -> None:
        self._hashers: dict[str, "hashlib._Hash"] = {}
        if use_md5:
            self._hashers["md5"] = hashlib.md5(usedforsecurity=False)
        if use_sha1:
            self._hashers["sha1"] = hashlib.sha1(usedforsecurity=False)
        if use_sha256:
            self._hashers["sha256"] = hashlib.sha256()

    def update(self, data: bytes) -> None:
        for h in self._hashers.values():
            h.update(data)

    def finalize(self) -> HashResult:
        return HashResult(
            md5=self._hashers["md5"].hexdigest() if "md5" in self._hashers else None,
            sha1=self._hashers["sha1"].hexdigest() if "sha1" in self._hashers else None,
            sha256=self._hashers["sha256"].hexdigest() if "sha256" in self._hashers else None,
        )


def compare_hashes(acquisition: HashResult, verification: HashResult) -> VerificationResult:
    """Compare acquisition and verification hashes across all enabled algorithms."""
    mismatched: list[str] = []
    compared = 0

    for label, acq_val, ver_val in (
        ("MD5", acquisition.md5, verification.md5),
        ("SHA-1", acquisition.sha1, verification.sha1),
        ("SHA-256", acquisition.sha256, verification.sha256),
    ):
        if acq_val is not None:
            compared += 1
            if ver_val is None or acq_val.lower() != ver_val.lower():
                mismatched.append(label)

    verified = compared > 0 and len(mismatched) == 0
    return VerificationResult(
        acquisition_hashes=acquisition,
        verification_hashes=verification,
        verified=verified,
        mismatched_algorithms=mismatched,
    )
