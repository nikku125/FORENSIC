"""End-to-end integrity test using temporary sample image."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from backend.image_creator import AcquisitionRequest, run_acquisition


class TestImageIntegrity(unittest.TestCase):
    def test_end_to_end_raw_acquisition_and_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src = tmp_dir / "sample_source.bin"
            src.write_bytes(b"SECTOR_DATA_" * 1024)
            reports_dir = tmp_dir / "reports"

            req = AcquisitionRequest(
                source_path=str(src),
                source_label="Mock Source",
                source_capacity_bytes=src.stat().st_size,
                destination_dir=str(tmp_dir),
                image_filename="verified_test",
                image_format="DD",
                use_md5=True,
                use_sha256=True,
                verify_after=True,
            )
            report = run_acquisition(req, reports_dir=reports_dir, record_in_db=False)
            self.assertTrue(report.completed)
            self.assertIsNotNone(report.verification)
            self.assertTrue(report.verification.verified)
            self.assertTrue(Path(report.report_json_path).exists())
            self.assertTrue(Path(report.report_txt_path).exists())

            data = json.loads(Path(report.report_json_path).read_text(encoding="utf-8"))
            self.assertTrue(data["verification"]["verified"])


if __name__ == "__main__":
    unittest.main()
