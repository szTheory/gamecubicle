"""Read-only proof helper for plan 21-00 (the one owner-authorized tools/check.py admission).

Usage, from the repository root:
  python3 -I <this file> tables REV [PATH]    compare the data tables of tools/check.py at REV with PATH
  python3 -I <this file> mutant NAME          plant one scratch mutation in memory and run the control it must trip

The helper never writes inside the repository. The 'tables' mode prints one line
TABLES_DIFF changed=N added=M names=K and exits 0 only when N and M are 0 (names whose value depends on the tree the
module is loaded from, the landed-stage sets computed at import, are left out on both sides). The 'mutant' mode prints
MUTANT NAME detected (exit 0) when the planted mutation makes the named control raise ValueError, or
MUTANT NAME survived (exit 1) when the control still passes.
"""
import importlib.util
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "tools"))
SKIP = ("_SI_AT_IMPORT", "CTEST_REQUIRED", "PACKAGE_REQUIRED")


def norm(value, depth=0):
    if depth > 9:
        return "deep"
    if isinstance(value, dict):
        return sorted((repr(norm(k, depth + 1)), repr(norm(v, depth + 1))) for k, v in value.items())
    if isinstance(value, (set, frozenset)):
        return sorted(repr(norm(v, depth + 1)) for v in value)
    if isinstance(value, (list, tuple)):
        return [norm(v, depth + 1) for v in value]
    if isinstance(value, Path):
        return "path"
    if isinstance(value, (str, int, float, bool, bytes, type(None))):
        return value
    if isinstance(value, types.ModuleType):
        return "module"
    if callable(value):
        return "callable:" + getattr(value, "__name__", "?")
    if hasattr(value, "__dict__"):
        return (type(value).__name__, norm(vars(value), depth + 1))
    return type(value).__name__


def tables(module):
    return {k: repr(norm(v)) for k, v in vars(module).items() if k.isupper() and k not in SKIP}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_tables(revision, path):
    source = subprocess.run(["git", "show", revision + ":tools/check.py"], capture_output=True, check=True).stdout
    with tempfile.TemporaryDirectory(prefix="gamecubicle-tables-") as directory:
        old_path = Path(directory) / "old_check.py"
        old_path.write_bytes(source)
        before = tables(load("old_check", old_path))
    after = tables(load("new_check", path))
    changed = sorted(k for k in before if before[k] != after.get(k))
    added = sorted(set(after) - set(before))
    print("TABLES_DIFF changed=%d added=%d names=%d" % (len(changed), len(added), len(after)))
    if changed or added:
        print("differs: " + ", ".join(changed + added), file=sys.stderr)
    return 0 if not (changed or added) else 1


# One planted mutation per fix: (text to find once, replacement, control that must raise).
MUTANTS = {
    "tolerate_any_exit": ("    if result.returncode != 0:\n        if (not required", "    if False:\n        if (not required",
                          "si_receipt_key_controls"),
    "required_ignored": ("    required = irq_digest_required() if required is None else required",
                         "    required = False", "si_receipt_key_controls"),
    "damage_noop": ("shortened if shortened != alternative else alternative[:-1]", "shortened", "docs_controls"),
}


def run_mutant(name):
    find, replace, control = MUTANTS[name]
    path = ROOT / "tools" / "check.py"
    text = path.read_text()
    if text.count(find) != 1:
        print("MUTANT %s not plantable" % name)
        return 2
    module = types.ModuleType("check_mutant")
    module.__file__ = str(path)
    exec(compile(text.replace(find, replace), str(path), "exec"), module.__dict__)
    try:
        getattr(module, control)()
    except ValueError:
        print("MUTANT %s detected" % name)
        return 0
    print("MUTANT %s survived" % name)
    return 1


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "tables":
        sys.exit(run_tables(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else str(ROOT / "tools" / "check.py")))
    if len(sys.argv) == 3 and sys.argv[1] == "mutant" and sys.argv[2] in MUTANTS:
        sys.exit(run_mutant(sys.argv[2]))
    print(__doc__, file=sys.stderr)
    sys.exit(64)
