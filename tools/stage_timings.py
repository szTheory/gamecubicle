#!/usr/bin/env python3
"""Print the stage and campaign timings of a passed gate receipt. Read-only.

Usage: stage_timings.py BUILD_DIR

The output goes to a hosted CI log, so only fixed names and formatted numbers are printed, never a receipt string.
"""

import json
from pathlib import Path
import sys


BEFORE_CTEST = ("prepare", "configure", "build")  # prepare is cumulative from gate start
AFTER_CTEST = ("game_dol_controls", "game_gx_controls", "native_controls", "package")
CAMPAIGNS = (("si", "total_seconds"), ("irq", "total_seconds"), ("ai", "total_s"))


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def print_timings(build):
    report = load(build / "check-report.json")
    timings = report["timings"]
    total = timings["total_seconds"]
    before = [(name, timings[name + "_seconds"]) for name in BEFORE_CTEST]
    # A lane that skips a control or the package stage records no key for it.
    after = [(name, timings.get(name + "_seconds", 0.0)) for name in AFTER_CTEST]
    # CTest and the checks on its results are not timed themselves: they are what the other stages leave over.
    rest = total - sum(seconds for _, seconds in before + after)
    for name, seconds in before + [("ctest_and_checks", rest)] + after + [("total", total)]:
        print("GATE_STAGE name=%s seconds=%.1f" % (name, seconds))
    print_campaigns(build, report)


def print_campaigns(build, report):
    """One GATE_CAMPAIGN line per campaign of a receipt that names all of them."""
    for name, cold_field in CAMPAIGNS:
        result = report[name + "_mutants"]
        if result.get("status") == "not_applicable":
            # A reused build directory can still hold a record from an earlier run, so none is opened here.
            print("GATE_CAMPAIGN name=%s status=not_applicable" % name)
            continue
        outcomes = [value for key, value in result.items() if key != "unmutated_control"]
        detected = sum(str(value).startswith("detected:") for value in outcomes)
        record = load(build / (name + "-mutants-record.json"))
        # A warm cache record still carries the cold run's total.
        seconds = record["warm_seconds"] if record.get("mode") == "warm" else record[cold_field]
        print("GATE_CAMPAIGN name=%s detected=%d/%d seconds=%.1f" % (name, detected, len(outcomes), seconds))


def main(argv):
    if len(argv) != 2:
        print("usage: stage_timings.py BUILD_DIR", file=sys.stderr)
        return 2
    try:
        print_timings(Path(argv[1]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        # The exception message can quote file content, so only its type is printed.
        print("stage_timings: receipt or campaign record missing or unreadable (%s)" % type(exc).__name__,
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
