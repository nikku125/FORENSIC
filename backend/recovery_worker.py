"""Background QThread worker for non-blocking file recovery."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from backend.recovery_engine import RecoveryRunSummary, run_recovery


class RecoveryWorker(QThread):
    # Use `object` instead of `int` so >2 GB (64-bit) byte offsets never overflow Qt's 32-bit C int!
    progress_updated = Signal(object, object, int)  # done, total, found_count
    file_discovered = Signal(object)  # CarvedFileRecord (emitted live during scanning)
    recovery_finished = Signal(object)  # RecoveryRunSummary
    recovery_failed = Signal(str)

    def __init__(
        self,
        source_image_path: str,
        destination_dir: str,
        *,
        mode: str = "Deep Recovery",
        extensions: set[str] | None = None,
        skip_duplicates: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._source = source_image_path
        self._dest = destination_dir
        self._mode = mode
        self._extensions = extensions
        self._skip_duplicates = skip_duplicates
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        try:
            summary = run_recovery(
                self._source,
                self._dest,
                mode=self._mode,
                extensions=self._extensions,
                skip_duplicates=self._skip_duplicates,
                progress_cb=self.progress_updated.emit,
                on_file_carved=self.file_discovered.emit,
                cancel_check=lambda: self._cancel,
            )
            self.recovery_finished.emit(summary)
        except Exception as exc:  # noqa: BLE001
            self.recovery_failed.emit(str(exc))
