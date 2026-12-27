"""Unit tests for backend.report_generator."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.report_generator import generate_report


class TestReportGenerator(unittest.TestCase):
    def test_generate_html_json_csv_txt(self) -> None:
        sections = {"Summary": [("Case", "CASE-001"), ("Status", "Verified")]}
        with tempfile.TemporaryDirectory() as tmp:
            for fmt, ext in (("HTML", ".html"), ("JSON", ".json"), ("CSV", ".csv"), ("TXT", ".txt")):
                out = generate_report(fmt, "Test Report", sections, Path(tmp) / f"r{ext}")
                self.assertTrue(out.exists())
                self.assertGreater(out.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
