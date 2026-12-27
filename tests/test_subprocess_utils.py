"""Tests for centralized hidden background subprocess helper."""

from __future__ import annotations

import subprocess
import sys
import unittest

from utils.subprocess_utils import hidden_subprocess_kwargs


class TestSubprocessUtils(unittest.TestCase):
    def test_hidden_kwargs_on_windows(self) -> None:
        kwargs = hidden_subprocess_kwargs()
        if sys.platform == "win32":
            self.assertEqual(kwargs.get("creationflags"), subprocess.CREATE_NO_WINDOW)
            si = kwargs.get("startupinfo")
            self.assertIsNotNone(si)
            self.assertTrue(bool(si.dwFlags & subprocess.STARTF_USESHOWWINDOW))
            self.assertEqual(si.wShowWindow, subprocess.SW_HIDE)


if __name__ == "__main__":
    unittest.main()
