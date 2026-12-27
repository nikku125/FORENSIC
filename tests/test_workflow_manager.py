"""Unit tests for backend.workflow_manager."""

from __future__ import annotations

import unittest

from backend.workflow_manager import WorkflowManager


class TestWorkflowManager(unittest.TestCase):
    def test_prevents_conflicting_operations(self) -> None:
        wm = WorkflowManager()
        wm.start_operation("Imaging")
        self.assertTrue(wm.is_busy)
        with self.assertRaises(RuntimeError):
            wm.start_operation("Analysis")
        wm.finish_operation()
        self.assertFalse(wm.is_busy)
        wm.start_operation("Analysis")
        self.assertTrue(wm.is_busy)


if __name__ == "__main__":
    unittest.main()
