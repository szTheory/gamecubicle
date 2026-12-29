"""Behavior of tools/stage_timings.py, the printer that shows each hosted lane's stage timings.

Run: python3 -I tests/stage_timings_controls.py. Nothing builds. Receipts are synthetic.
"""
import ast
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/stage_timings.py"
# A hosted log acts on lines that start with "::", so no receipt text may reach the output.
HOSTILE = "::add-mask::receipt-text"


def timings(**extra):
    base = {"prepare_seconds": 30.0, "configure_seconds": 2.0, "build_seconds": 8.0, "total_seconds": 300.0,
            # Contained in prepare, so it must not be subtracted a second time.
            "si_stage_seconds": 25.0}
    base.update(extra)
    return base


def outcomes(detected, **others):
    result = {"unmutated_control": "passed"}
    result.update({"mutant_%d" % index: "detected:case_%d" % index for index in range(detected)})
    result.update(others)
    return result


NATIVE = {
    "note": HOSTILE,
    "timings": timings(game_dol_controls_seconds=0.4, game_gx_controls_seconds=0.2, native_controls_seconds=200.0,
                       package_seconds=20.0),
    "si_mutants": outcomes(11),
    "irq_mutants": outcomes(14, **{HOSTILE: "survived"}),
    "ai_mutants": outcomes(18),
}
NATIVE_RECORDS = {
    "si": {"mode": "cold", "total_seconds": 96.0, "note": HOSTILE},
    "irq": {"mode": "warm", "total_seconds": 62.0, "warm_seconds": 1.5},
    "ai": {"mode": "cold", "total_s": 41.0},
}
SKIP = {"status": "not_applicable", "reason": HOSTILE}
SANITIZER = {
    "timings": timings(game_dol_controls_seconds=0.5, native_controls_seconds=128.0),
    "si_mutants": SKIP,
    "irq_mutants": SKIP,
    "ai_mutants": outcomes(18),
}


class StageTimings(unittest.TestCase):
    def run_tool(self, report=None, records=None, arguments=None):
        with tempfile.TemporaryDirectory(prefix="gamecubicle-stage-timings-") as directory:
            build = Path(directory)
            if report is not None:
                text = report if isinstance(report, str) else json.dumps(report)
                (build / "check-report.json").write_text(text)
            for name, record in (records or {}).items():
                text = record if isinstance(record, str) else json.dumps(record)
                (build / (name + "-mutants-record.json")).write_text(text)
            command = [sys.executable, "-I", str(TOOL)] + ([str(build)] if arguments is None else arguments)
            return subprocess.run(command, capture_output=True, text=True, timeout=30)

    def test_native_receipt_prints_every_stage_and_campaign(self):
        result = self.run_tool(NATIVE, NATIVE_RECORDS)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(result.stdout.splitlines(), [
            "GATE_STAGE name=prepare seconds=30.0",
            "GATE_STAGE name=configure seconds=2.0",
            "GATE_STAGE name=build seconds=8.0",
            # 300 - (30 + 2 + 8 + 0.4 + 0.2 + 200 + 20)
            "GATE_STAGE name=ctest_and_checks seconds=39.4",
            "GATE_STAGE name=game_dol_controls seconds=0.4",
            "GATE_STAGE name=game_gx_controls seconds=0.2",
            "GATE_STAGE name=native_controls seconds=200.0",
            "GATE_STAGE name=package seconds=20.0",
            "GATE_STAGE name=total seconds=300.0",
            "GATE_CAMPAIGN name=si detected=11/11 seconds=96.0",
            "GATE_CAMPAIGN name=irq detected=14/15 seconds=1.5",
            "GATE_CAMPAIGN name=ai detected=18/18 seconds=41.0",
        ])

    def test_skipped_campaigns_are_named_without_opening_stale_records(self):
        stale = "not json " + HOSTILE
        result = self.run_tool(SANITIZER, {"si": stale, "irq": stale, "ai": {"mode": "cold", "total_s": 128.0}})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        lines = result.stdout.splitlines()
        self.assertEqual(lines[-3:], [
            "GATE_CAMPAIGN name=si status=not_applicable",
            "GATE_CAMPAIGN name=irq status=not_applicable",
            "GATE_CAMPAIGN name=ai detected=18/18 seconds=128.0",
        ])
        # A stage the lane did not run counts as zero.
        self.assertIn("GATE_STAGE name=game_gx_controls seconds=0.0", lines)
        self.assertIn("GATE_STAGE name=package seconds=0.0", lines)
        self.assertIn("GATE_STAGE name=ctest_and_checks seconds=131.5", lines)
        self.assertNotIn(HOSTILE, result.stdout)

    def test_receipt_text_never_reaches_the_log(self):
        result = self.run_tool(NATIVE, NATIVE_RECORDS)
        self.assertNotIn("::", result.stdout + result.stderr)

    def test_unusable_input_fails_without_quoting_it(self):
        no_total = {"timings": {"prepare_seconds": 1.0}, "note": HOSTILE}
        text_seconds = {"timings": timings(total_seconds=HOSTILE)}
        cases = {
            "no receipt": (None, None),
            "not json": ("{" + HOSTILE, None),
            "not an object": (json.dumps([HOSTILE]), None),
            "no total": (no_total, None),
            "seconds are text": (text_seconds, None),
            "campaign record missing": (NATIVE, {}),
            "campaign record unreadable": (NATIVE, dict(NATIVE_RECORDS, si="{" + HOSTILE)),
        }
        for label, (report, records) in cases.items():
            with self.subTest(label):
                result = self.run_tool(report, records)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertNotIn(HOSTILE, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertNotIn("GATE_CAMPAIGN", result.stdout)

    def test_wrong_argument_count_is_refused(self):
        for arguments in ([], ["a", "b"]):
            with self.subTest(arguments=arguments):
                result = self.run_tool(arguments=arguments)
                self.assertEqual((result.returncode, result.stdout), (2, ""))

    def test_every_optional_stage_key_is_written_by_the_gate(self):
        # The printer reads these with a zero default, so a renamed key in the gate would silently print 0.0.
        spec = importlib.util.spec_from_file_location("gamecubicle_stage_timings", TOOL)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        written = set()
        for node in ast.walk(ast.parse((ROOT / "tools/check.py").read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store)
                    and isinstance(node.value, ast.Name) and node.value.id == "timings"
                    and isinstance(node.slice, ast.Constant)):
                written.add(node.slice.value)
        read = {name + "_seconds" for name in tool.BEFORE_CTEST + tool.AFTER_CTEST} | {"total_seconds"}
        self.assertEqual(read - written, set())


if __name__ == "__main__":
    unittest.main()
