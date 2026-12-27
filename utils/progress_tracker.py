"""Real-time byte-based progress, speed, elapsed time, and ETA tracker."""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(frozen=True)
class ProgressSnapshot:
    """Immutable snapshot of current imaging or verification progress."""

    bytes_processed: int
    total_bytes: int
    percent: float
    speed_mb_s: float
    elapsed_seconds: float
    eta_seconds: float | None
    operation: str
    read_errors: int


class ProgressTracker:
    """Tracks real bytes processed over wall-clock time."""

    def __init__(self, total_bytes: int) -> None:
        self.total_bytes = max(0, total_bytes)
        self.bytes_processed = 0
        self.read_errors = 0
        self.operation = "Initializing"
        self._start_time = time.monotonic()

    def reset(self, total_bytes: int | None = None, operation: str = "Initializing") -> None:
        if total_bytes is not None:
            self.total_bytes = max(0, total_bytes)
        self.bytes_processed = 0
        self.read_errors = 0
        self.operation = operation
        self._start_time = time.monotonic()

    def update(self, bytes_processed: int, operation: str | None = None, read_errors: int | None = None) -> ProgressSnapshot:
        self.bytes_processed = max(0, bytes_processed)
        if operation is not None:
            self.operation = operation
        if read_errors is not None:
            self.read_errors = read_errors
        return self.snapshot()

    def snapshot(self) -> ProgressSnapshot:
        elapsed = max(0.001, time.monotonic() - self._start_time)
        speed_bytes_s = self.bytes_processed / elapsed
        speed_mb_s = speed_bytes_s / (1024 * 1024)

        if self.total_bytes > 0:
            percent = min(100.0, (self.bytes_processed / self.total_bytes) * 100.0)
            remaining = max(0, self.total_bytes - self.bytes_processed)
            eta = (remaining / speed_bytes_s) if speed_bytes_s > 0 else None
        else:
            percent = 0.0
            eta = None

        return ProgressSnapshot(
            bytes_processed=self.bytes_processed,
            total_bytes=self.total_bytes,
            percent=percent,
            speed_mb_s=speed_mb_s,
            elapsed_seconds=elapsed,
            eta_seconds=eta,
            operation=self.operation,
            read_errors=self.read_errors,
        )


def format_duration(seconds: float | None) -> str:
    """Format seconds into HH:MM:SS."""
    if seconds is None or seconds < 0:
        return "Calculating..."
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
