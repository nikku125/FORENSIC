"""Background QThread worker for non-blocking forensic image analysis."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from backend.forensic_analyser import AnalysisSummary, analyse_forensic_image


class AnalysisWorker(QThread):
    """Runs forensic image analysis off the GUI thread."""

    stage_updated = Signal(str)
    analysis_finished = Signal(object)  # AnalysisSummary
    analysis_failed = Signal(str)

    def __init__(self, image_path: str, scan_mode: str = "Quick Scan", parent=None) -> None:
        super().__init__(parent)
        self._image_path = image_path
        self._scan_mode = scan_mode
        self._cancel_requested = False

    def cancel(self) -> None:
        self._cancel_requested = True

    def run(self) -> None:
        try:
            summary = analyse_forensic_image(
                self._image_path,
                scan_mode=self._scan_mode,
                progress_cb=self.stage_updated.emit,
                cancel_check=lambda: self._cancel_requested,
            )
            self.analysis_finished.emit(summary)
        except Exception as exc:  # noqa: BLE001
            self.analysis_failed.emit(str(exc))
