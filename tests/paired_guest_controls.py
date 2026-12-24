"""Controls for the frozen hand-word profile 9 marker guest."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/paired_guest.py"


def run(mode, expected):
    result = subprocess.run([sys.executable, "-I", str(SCRIPT), mode], cwd=ROOT,
                            capture_output=True, text=True, check=True, timeout=4)
    if not result.stdout.startswith(expected) or not result.stdout.endswith("\n") or result.stderr:
        raise ValueError("unexpected paired guest output for " + mode)


def main():
    run("--check", "PAIRED_GUEST_PASS image=")
    run("--self-test", "PAIRED_GUEST_SELFTEST_PASS cases=8")
    print("PAIRED_GUEST_CONTROLS_PASS cases=2")


if __name__ == "__main__":
    main()
