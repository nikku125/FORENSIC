"""Workflow coordinator preventing conflicting concurrent operations."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class WorkflowContext:
    active_operation: str | None = None
    active_case_id: str | None = None
    selected_device_path: str | None = None
    selected_image_path: str | None = None


class WorkflowManager:
    """Tracks the current active operation and shared context across pages."""

    def __init__(self) -> None:
        self.ctx = WorkflowContext()

    def start_operation(self, name: str) -> None:
        if self.ctx.active_operation is not None:
            raise RuntimeError(
                f"Cannot start '{name}' while '{self.ctx.active_operation}' is still running."
            )
        self.ctx.active_operation = name

    def finish_operation(self) -> None:
        self.ctx.active_operation = None

    @property
    def is_busy(self) -> bool:
        return self.ctx.active_operation is not None
