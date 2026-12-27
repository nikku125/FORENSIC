"""Dedicated security regression tests for FORENSIC v1.0.0."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.html_report import generate_html_report
from backend.recovery_report import _csv_safe as recovery_csv_safe
from backend.report_generator import _csv_safe as report_csv_safe
from backend.video_validator import validate_video_file
from utils.safe_paths import resolve_safe_output_path


class TestSecurityRegressions(unittest.TestCase):
    def test_csv_formula_injection_neutralized(self) -> None:
        payloads = ["=CMD|' /C calc'!A0", "+1+1", "-2+3", "@SUM(A1)", "\t=1", "\r=1"]
        for fn in (recovery_csv_safe, report_csv_safe):
            for p in payloads:
                out = fn(p)
                self.assertTrue(out.startswith("'"), f"Failed to neutralize {p!r} -> {out!r}")
            self.assertEqual(fn("evidence_001.jpg"), "evidence_001.jpg")

    def test_html_xss_escaped(self) -> None:
        xss = "<script>alert('xss')</script>"
        with tempfile.TemporaryDirectory() as td:
            out = generate_html_report(xss, {"Sec<img>": [(xss, xss)]}, Path(td) / "r.html")
            content = out.read_text(encoding="utf-8")
            self.assertNotIn("<script>", content)
            self.assertIn("&lt;script&gt;", content)

    def test_path_traversal_blocked_or_contained(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td).resolve()
            resolved = resolve_safe_output_path(base, "../../evil.txt", rename_on_conflict=True)
            self.assertTrue(str(resolved.resolve()).startswith(str(base)))

    def test_corrupted_empty_video_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            vid = Path(td) / "empty.mp4"
            vid.write_bytes(b"")
            res = validate_video_file(vid)
            self.assertEqual(res.status, "Corrupted")

    def test_video_validator_timeout_handled(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            vid = Path(td) / "bad.mp4"
            vid.write_bytes(b"\x00" * 64)
            with patch("backend.video_validator.shutil.which", return_value="ffprobe"), \
                 patch("backend.video_validator.subprocess.run", side_effect=subprocess.TimeoutExpired("ffprobe", 60)):
                res = validate_video_file(vid)
                self.assertEqual(res.status, "Corrupted")
                self.assertIn("timed out", res.detail.lower())


if __name__ == "__main__":
    unittest.main()
