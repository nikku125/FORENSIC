"""Unit tests for backend.settings_manager."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.settings_manager import AppSettings, SettingsManager


class TestSettingsManager(unittest.TestCase):
    def test_save_load_and_restore_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = SettingsManager(Path(tmp) / "settings.json")
            s = AppSettings(default_image_format="IMG", chunk_size_mb=4)
            mgr.save(s)
            loaded = mgr.load()
            self.assertEqual(loaded.default_image_format, "IMG")
            self.assertEqual(loaded.chunk_size_mb, 4)
            restored = mgr.restore_defaults()
            self.assertEqual(restored.default_image_format, "DD")


if __name__ == "__main__":
    unittest.main()
