#!/usr/bin/env python3
"""Independent derivation behind every tagged literal of the homebrew-si-1 SI test files.

This script derives the expected values of the SI register file and the standard-pad transfers from
facts that exist outside the emulator: the documented SI register layouts and the project's stated
freeze rules (docs/homebrew-si-profile.md), as literal tables in this file. It shares no code with
src/, never reads build output and never runs the emulator. Independence is process-level, not
source-level: the community document, the homebrew library and the emulator sources it draws on share
one lineage, so agreement between this script and the C code shows rule-following, not hardware
accuracy. Every project-defined rule is spec-derived, hardware-unverified. The only module it imports
from the repository is tools/forms_reference.py, read-only, for the PowerPC field encoders.

A tag is a C literal followed by a comment `ref:<id>`. For every id derived here the C file must carry
exactly one tag whose literal equals the derived value, and no tag this script does not define may
appear.

    python3 -I tools/si_reference.py --self-test
    python3 -I tools/si_reference.py --tags --file si_api.c
"""
import argparse
import ast
import re
import sys
import tempfile
from pathlib import Path

# The -I flag drops the script directory from sys.path: add exactly this directory, once, and do not
# leave bytecode behind in a tracked tree.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import forms_reference as isa  # noqa: E402  (tracked repo file, imported read-only)

GROUPS = ("si_api.c", "si_transfer_api.c")
ALLOWED_IMPORTS = frozenset({"argparse", "ast", "hashlib", "json", "pathlib", "re", "sys", "tempfile",
                             "struct", "fractions", "forms_reference"})
M32 = 0xFFFFFFFF


def require(condition, message):
    if not condition:
        raise ValueError(message)


# --- the import gate -----------------------------------------------------------------------------

def check_imports(source_text):
    """Problems (a list of strings) for any import outside the allow-list; relative imports fail."""
    problems = []
    for node in ast.walk(ast.parse(source_text)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS:
                    problems.append("import not allowed: " + alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level or not node.module:
                problems.append("relative import not allowed")
            elif node.module.split(".")[0] not in ALLOWED_IMPORTS:
                problems.append("import not allowed: " + node.module)
    return problems


# --- tables (tracer: one register row, SIPOLL) -----------------------------------------------------

TABLES = {"T1": [
    {"id": "sipoll", "off": 0x30, "access": "RW", "mask": 0x03FFFFFF, "reset": 0, "sources": ["A", "B", "D"],
     "tier": "two-source"},
]}


class Derived:
    def __init__(self):
        self.tags = {group: {} for group in GROUPS}
        self.vectors = {group: {} for group in GROUPS}

    def add(self, group, tag, value, kind="w32"):
        require(tag not in self.tags[group], "duplicate tag " + tag)
        self.tags[group][tag] = (value, kind)


def derive(tables):
    d = Derived()
    row = {r["id"]: r for r in tables["T1"]}["sipoll"]
    d.add("si_api.c", "sipoll_off", row["off"])
    d.add("si_api.c", "sipoll_mask", row["mask"])
    d.add("si_api.c", "sipoll_reset", row["reset"])
    return d


_CACHE = []


def derived():
    if not _CACHE:
        _CACHE.append(derive(TABLES))
    return _CACHE[0]


def literal(value, kind):
    if kind == "dec":
        return "%d" % value
    if kind == "w64":
        return "UINT64_C(0x%016X)" % value
    return "UINT32_C(0x%08X)" % value


def all_tags(group):
    return {tag: value for tag, (value, _) in derived().tags[group].items()}


# --- comparison with the C test ----------------------------------------------------------------

TAG = re.compile(r"(?P<lit>UINT(?:32|64)_C\(\s*(?:0[xX][0-9A-Fa-f]+|[0-9]+)\s*\)|0[xX][0-9A-Fa-f]+[uUlL]*"
                 r"|[0-9]+[uUlL]*)\s*/\*\s*ref:(?P<id>[A-Za-z0-9_.]+)\s*\*/")


def parse_literal(text):
    text = text.strip()
    if text.startswith("UINT"):
        text = text[text.index("(") + 1:text.rindex(")")]
    return int(text.rstrip("uUlL").strip(), 0)


def c_tags(text):
    found = {}
    for match in TAG.finditer(text):
        found.setdefault(match.group("id"), []).append(parse_literal(match.group("lit")))
    return found


def check_text(text, group, tags=None):
    """Return (problems, vector_count, tag_count). problems are SI_REF_* lines."""
    expected = tags if tags is not None else all_tags(group)
    found = c_tags(text)
    problems = []
    for key in sorted(expected):
        if key not in found:
            problems.append("SI_REF_MISSING " + key)
        elif len(found[key]) != 1 or found[key][0] != expected[key]:
            problems.append("SI_REF_MISMATCH %s expected=%r found=%r" % (key, expected[key], found[key]))
    for key in sorted(set(found) - set(expected)):
        problems.append("SI_REF_UNKNOWN " + key)
    return problems, len(derived().vectors[group]), len(expected)


def synthetic_text(group):
    lines = []
    for index, (tag, (value, kind)) in enumerate(sorted(derived().tags[group].items())):
        lines.append("static const unsigned long v%d = %s /* ref:%s */;" % (index, literal(value, kind), tag))
    return "\n".join(lines) + "\n"


# --- known answers -------------------------------------------------------------------------------

def known_answers():
    return [("the SIPOLL write mask keeps 26 bits: 0x03FFFFFF", derived().tags["si_api.c"]["sipoll_mask"][0] == 0x03FFFFFF),
            ("lis 3,0xCC00 is 0x3C60CC00", isa.d_form(15, 3, 0, 0xCC00) == 0x3C60CC00)]


def self_test():
    problems = check_imports(Path(__file__).read_text())
    if problems:
        print("SI_REF_FAIL: own source fails the import gate: " + problems[0], file=sys.stderr)
        return 1
    answers = known_answers()
    for reason, passed in answers:
        if not passed:
            print("SI_REF_FAIL: known answer: " + reason, file=sys.stderr)
            return 1
    group = "si_api.c"
    text = synthetic_text(group)
    found, _, _ = check_text(text, group)
    if found:
        print("SI_REF_FAIL: baseline does not pass: " + found[0], file=sys.stderr)
        return 1
    cases = 1
    first = TAG.search(text)
    name = first.group("id")
    mutations = [
        ("SI_REF_MISMATCH " + name, text[:first.start("lit")] + "UINT32_C(0x00000001)" + text[first.end("lit"):]),
        ("SI_REF_MISSING " + name, text.replace("ref:" + name, "ref:zz_missing", 1)),
        ("SI_REF_UNKNOWN zz_missing", text.replace("ref:" + name, "ref:zz_missing", 1)),
        ("SI_REF_MISMATCH " + name, text + "\nstatic const unsigned long x = " + first.group(0) + ";\n"),
    ]
    with tempfile.TemporaryDirectory(prefix="si-reference-selftest-") as directory:
        for expect, mutated in mutations:
            copy = Path(directory) / group
            copy.write_text(mutated)
            found, _, _ = check_text(copy.read_text(), group)
            if not any(line.startswith(expect) for line in found):
                print("SI_REF_FAIL: mutation not caught: " + expect, file=sys.stderr)
                return 1
            cases += 1
    planted = {"subprocess": "import subprocess\n", "ctypes": "import ctypes\n", "os": "import os\n",
               "relative": "from . import x\n"}
    for label, source in planted.items():
        if not check_imports(source):
            print("SI_REF_FAIL: planted import not rejected: " + label, file=sys.stderr)
            return 1
        cases += 1
    print("SI_REF_SELFTEST_PASS cases=%d known_answers=%d" % (cases, len(answers)))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true", help="run the oracle's own controls")
    parser.add_argument("--tags", action="store_true", help="print the tag table of --file")
    parser.add_argument("--file", metavar="NAME", help="vector group for --tags (si_api.c or si_transfer_api.c)")
    args = parser.parse_args()
    try:
        if args.self_test:
            return self_test()
        if args.tags:
            if args.file not in GROUPS:
                print("SI_REF_FAIL: --file must be one of " + ", ".join(GROUPS), file=sys.stderr)
                return 1
            for tag, (value, kind) in sorted(derived().tags[args.file].items()):
                print("%s=%s" % (tag, literal(value, kind)))
            return 0
        parser.error("choose a mode")
    except Exception as exc:  # the CLI boundary: any failure is one reportable line
        print("SI_REF_FAIL: %s: %s" % (type(exc).__name__, str(exc).replace("\n", " ")), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
