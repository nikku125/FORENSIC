"""Background QThread workers for non-blocking device detection and monitoring."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from backend.disk_detector import StorageDevice, detect_storage_devices
from utils.logger import get_logger

logger = get_logger("device_monitor")


def _device_signature(devices: list[StorageDevice]) -> tuple[tuple[int, int | None, str], ...]:
    """Build a compact hashable signature for change detection."""
    return tuple(
        (d.physical_drive_number, d.capacity_bytes, d.drive_letters_display)
        for d in devices
    )


class DeviceScanWorker(QThread):
    """One-shot background worker to refresh physical storage devices without blocking the GUI."""

    devices_loaded = Signal(list)
    scan_failed = Signal(str)

    def run(self) -> None:
        try:
            devices = detect_storage_devices()
            self.devices_loaded.emit(devices)
        except Exception as exc:  # noqa: BLE001
            self.scan_failed.emit(str(exc))


class DeviceMonitor(QThread):
    """Periodic background monitor detecting USB/external device connection and disconnection."""

    devices_changed = Signal(list)
    device_connected = Signal(str)
    device_disconnected = Signal(str)

    def __init__(self, interval_ms: int = 3500, parent=None) -> None:
        super().__init__(parent)
        self._interval_ms = max(1500, interval_ms)
        self._running = True
        self._last_signature: tuple[tuple[int, int | None, str], ...] | None = None
        self._last_map: dict[int, StorageDevice] = {}

    def stop(self) -> None:
        self._running = False
        self.wait(2000)

    def run(self) -> None:
        while self._running:
            try:
                devices = detect_storage_devices()
                sig = _device_signature(devices)
                current_map = {d.physical_drive_number: d for d in devices}

                if self._last_signature is not None and sig != self._last_signature:
                    added = set(current_map) - set(self._last_map)
                    removed = set(self._last_map) - set(current_map)
                    for num in sorted(added):
                        name = f"PhysicalDrive{num} ({current_map[num].device_name})"
                        logger.info("Device connected: %s", name)
                        self.device_connected.emit(name)
                    for num in sorted(removed):
                        name = f"PhysicalDrive{num} ({self._last_map[num].device_name})"
                        logger.warning("Device disconnected: %s", name)
                        self.device_disconnected.emit(name)
                    self.devices_changed.emit(devices)

                self._last_signature = sig
                self._last_map = current_map
            except Exception as exc:  # noqa: BLE001
                logger.warning("Device monitor poll failed: %s", exc)

            # Interruptible sleep
            slept = 0
            step = 200
            while self._running and slept < self._interval_ms:
                self.msleep(step)
                slept += step
