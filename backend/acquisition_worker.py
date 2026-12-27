"""Background QThread worker for forensic image acquisition and verification."""

from __future__ import annotations

import time

from PySide6.QtCore import QThread, Signal

from backend.image_creator import AcquisitionReport, AcquisitionRequest, run_acquisition
from utils.progress_tracker import ProgressSnapshot, ProgressTracker

_PROGRESS_THROTTLE_SECONDS = 0.30  # ~300 ms GUI update interval


class AcquisitionWorker(QThread):
    """Runs forensic acquisition + verification off the GUI thread."""

    progress_updated = Signal(object)  # ProgressSnapshot
    acquisition_finished = Signal(object)  # AcquisitionReport
    acquisition_failed = Signal(str)

    def __init__(self, request: AcquisitionRequest, parent=None) -> None:
        super().__init__(parent)
        self._request = request
        self._cancel_requested = False
        self._tracker = ProgressTracker(request.source_capacity_bytes)
        self._current_phase = ""
        self._last_emit_time = 0.0

    def cancel(self) -> None:
        """Request safe cancellation of the running acquisition."""
        self._cancel_requested = True

    def _is_cancelled(self) -> bool:
        return self._cancel_requested

    def _on_progress(self, phase: str, done: int, total: int, read_errors: int) -> None:
        now = time.monotonic()
        phase_changed = phase != self._current_phase
        if phase_changed:
            self._current_phase = phase
            self._tracker.reset(total_bytes=total, operation=phase)

        is_final = total > 0 and done >= total
        if not phase_changed and not is_final and (now - self._last_emit_time) < _PROGRESS_THROTTLE_SECONDS:
            return

        self._last_emit_time = now
        snap: ProgressSnapshot = self._tracker.update(done, operation=phase, read_errors=read_errors)
        self.progress_updated.emit(snap)

    def run(self) -> None:
        try:
            report: AcquisitionReport = run_acquisition(
                self._request,
                progress_cb=self._on_progress,
                cancel_check=self._is_cancelled,
            )
            self.acquisition_finished.emit(report)
        except Exception as exc:  # noqa: BLE001
            self.acquisition_failed.emit(str(exc))
