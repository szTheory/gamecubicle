"""Required host-double checks; these do not stand in for real guest semantics."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest

spec = importlib.util.spec_from_file_location("gamecubicle_check", Path(__file__).resolve().parents[1] / "tools/check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class HarnessControls(unittest.TestCase):
    def report(self):
        return {"ndebug": True, "cases": [{"name": name, "checks": 1, "status": "passed"} for name in sorted(check.REQUIRED)]}

    def test_good_report_and_order(self):
        r = self.report(); check.validate_report(check.strict_json(json.dumps(r)))
        r["cases"].reverse(); check.validate_report(r)

    def test_strict_json(self):
        for text in ("", "{", '{"cases": [], "cases": []}', '{"x":NaN}', '{"x":Infinity}', '{"x":-Infinity}'):
            with self.subTest(text=text), self.assertRaises(ValueError): check.strict_json(text)
        for obj in (None, [], 7, "report"):
            with self.subTest(obj=obj), self.assertRaises(ValueError): check.validate_report(obj)

    def test_required_inventory(self):
        for mode in ("empty", "missing", "duplicate", "unknown", "skipped", "failed", "no_checks", "bool_checks", "string_checks", "disabled"):
            r = self.report()
            if mode == "empty": r["cases"] = []
            elif mode == "missing": r["cases"].pop()
            elif mode == "duplicate": r["cases"].append(copy.deepcopy(r["cases"][0]))
            elif mode == "unknown": r["cases"][0]["name"] = "unknown"
            elif mode in ("skipped", "failed"): r["cases"][0]["status"] = mode
            elif mode == "no_checks": r["cases"][0]["checks"] = 0
            elif mode == "bool_checks": r["cases"][0]["checks"] = True
            elif mode == "string_checks": r["cases"][0]["checks"] = "1"
            else: r["ndebug"] = False
            with self.subTest(mode=mode), self.assertRaises(ValueError): check.validate_report(r)

    def test_guest_exit(self):
        with self.assertRaisesRegex(ValueError, "command failed"):
            check.run([sys.executable, "-c", "import sys; sys.exit(7)"])

    def test_missing_process(self):
        with self.assertRaises(FileNotFoundError):
            check.run([str(Path(__file__).with_name("nonexistent-guest-executable"))])

    def test_missing_output(self):
        output = check.run([sys.executable, "-c", "pass"])
        with self.assertRaises(ValueError): check.strict_json(output)

    def test_malformed_child_output(self):
        output = check.run([sys.executable, "-c", "print('not a report')"])
        with self.assertRaises(ValueError): check.strict_json(output)

    def test_wrong_control_reason(self):
        marker = "EXPECTED_WRONG_RESULT observed=15 expected=16\n"
        check.validate_wrong_result(subprocess.CompletedProcess([], 42, "", marker))
        for code, stdout, stderr in ((0, "", marker), (7, "", marker), (-9, "", marker), (42, "", "crash"), (42, "extra output", marker)):
            with self.subTest(code=code, stderr=stderr), self.assertRaises(ValueError):
                check.validate_wrong_result(subprocess.CompletedProcess([], code, stdout, stderr))

    def test_deadline_reaps_child(self):
        start = time.monotonic()
        with self.assertRaises(check.ProcessDeadline) as caught:
            check.run_process([sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.1, scale=False)
        self.assertTrue(caught.exception.reaped)
        self.assertLess(time.monotonic() - start, 3)
        if os.name == "posix":
            with self.assertRaises(ChildProcessError): os.waitpid(caught.exception.pid, os.WNOHANG)

    def test_provenance_controls(self):
        obj = check.strict_json(check.ADMISSION.read_text())
        check.validate_provenance(obj)
        for mutate in ("schema", "oracle", "rights", "compiler"):
            bad = copy.deepcopy(obj)
            if mutate == "schema": bad["schema"] = True
            elif mutate == "oracle": bad["oracle"] = "Independent arithmetic: decoder-derived"
            elif mutate == "rights": bad["rights"]["instruction_source"] = "protected SDK"
            else: bad["reference_tools"]["compiler"] = "not a compiler"
            with self.subTest(mutate=mutate), self.assertRaises(ValueError): check.validate_provenance(bad)


if __name__ == "__main__":
    names = ("good_report_and_order", "strict_json", "required_inventory", "guest_exit", "missing_process",
             "missing_output", "malformed_child_output", "wrong_control_reason", "deadline_reaps_child", "provenance_controls")
    actual = unittest.defaultTestLoader.getTestCaseNames(HarnessControls)
    if set(actual) != {"test_" + n for n in names}: raise SystemExit("Harness control inventory mismatch")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(HarnessControls)
    result = unittest.TextTestRunner(stream=sys.stdout).run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun != 10: raise SystemExit(1)
    print("HARNESS_CONTROLS_PASS tests=10")
