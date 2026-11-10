#!/usr/bin/env python3
"""Offline admission, report, enrollment, and semantic controls for the surface tracer."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build_surface


CONTROL_REQUIRED = {
    "surface_offline_identity",
    "surface_admission_drift",
    "surface_generated_missing",
    "surface_report_drift",
    "surface_build_enrollment",
    "surface_semantic_negatives",
}


class SurfaceReportContractTests(unittest.TestCase):
    def test_control_report_accepts_complete_exact_inventory(self):
        report = {
            "schema": 1,
            "cases": [
                {"name": name, "checks": 1, "status": "passed"}
                for name in sorted(CONTROL_REQUIRED)
            ],
        }
        try:
            build_surface.validate_report(report)
        except ValueError as error:
            self.fail("complete valid control report was rejected: " + str(error))


if __name__ == "__main__":
    unittest.main()
