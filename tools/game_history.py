#!/usr/bin/env python3
"""Verify the fixed historical identities used by the original game route."""

import argparse
import hashlib
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import game_inputs


LEDGER = "fixtures/game-history.json"
LEDGER_SHA256 = "a1ec26499ccec0fd8d98accfe4423c78807e956995d4c98018917d67f75a3d37"
MIGRATION_LEDGER = "fixtures/game-history-planning-migration.json"
MIGRATION_SHA256 = "8b1d2a69becb4898c3029505730169a67bc2846139dd2acac630fd46f13ea80c"
SCHEMA = "gamecubicle.game-history.v1"
ELF_ADMISSION = "fixtures/game/admission.json"
DOL_ADMISSION = "fixtures/game/dol-admission.json"
DOL_ORACLE = "fixtures/game/dol-oracle.json"
FORM_RULE = "fixtures/game-probe/form-rule.json"
STATIC_REPORT = "fixtures/game-probe/probe-report.json"
FREEZE = "fixtures/game-oracle/freeze.json"
BUILD_TOOL = "tools/build_game.py"
PROBE_TOOL = "tools/probe_game.py"
REFERENCE_TOOL = "tools/game_reference.py"
HEADER = "include/gamecubicle/gamecubicle.h"
MACHINE = "src/machine.c"
CAP = 64 * 1024
STATIC_SOURCES = (BUILD_TOOL, PROBE_TOOL, REFERENCE_TOOL, HEADER, MACHINE)
LIVE_STATIC_SOURCES = (HEADER, MACHINE)

# This allowlist is independent of ledger contents. A source path alone never
# selects an identity: the same path may have different roles and versions.
ROSTER = (
    (ELF_ADMISSION, "probe_static_analyzer", PROBE_TOOL, True),
    (ELF_ADMISSION, "admission_replay_driver", BUILD_TOOL, True),
    (ELF_ADMISSION, "oracle_derivation_source", REFERENCE_TOOL, True),
    (ELF_ADMISSION, "public_native_contract_source", HEADER, True),
    (ELF_ADMISSION, "machine_scheduler_source", MACHINE, True),
    (ELF_ADMISSION, "candidate_production_driver_source", BUILD_TOOL, False),
    (DOL_ADMISSION, "current_static_probe_verifier_source", PROBE_TOOL, True),
    (DOL_ADMISSION, "current_source_oracle_derivation_tool", REFERENCE_TOOL, True),
    (DOL_ORACLE, "reference_tool", REFERENCE_TOOL, True),
    (DOL_ORACLE, "historical_frozen_derivation", REFERENCE_TOOL, False),
    *((artifact, "source_identities", path, path in LIVE_STATIC_SOURCES)
      for artifact in (FORM_RULE, STATIC_REPORT) for path in STATIC_SOURCES),
    (FREEZE, "source_level_derivation", REFERENCE_TOOL, False),
)
MIGRATION_ROSTER = (
    (ELF_ADMISSION, "instruction_form_classifier_ai", "tools/probe_ai.py", True),
    (ELF_ADMISSION, "audio_profile_source", "docs/homebrew-audio-profile.md", True),
    (FORM_RULE, "source_identities", "tools/probe_ai.py", False),
    (STATIC_REPORT, "source_identities", "tools/probe_ai.py", False),
    (ELF_ADMISSION, "controller_profile_source", "docs/homebrew-si-profile.md", True),
)
# The SI profile was corrected after its admission. Its ledger row keeps the admitted identity; this pins the bytes on
# disk now, so admission refuses the next edit until someone re-pins it on purpose.
CURRENT_PINS = {
    (ELF_ADMISSION, "controller_profile_source", "docs/homebrew-si-profile.md"):
        (36115, "9bcfbbc542bd6abb259083edd16c4ee72a3a62adac5220ba7b0fb0f2d6d9d9d1"),
}
ARTIFACT_IDENTITIES = {
    ELF_ADMISSION: (46926, "8b1d61c079d0b5b37bbc81e11de43ea3e54e26bcc880c542a475a2059b2183ae"),
    DOL_ADMISSION: (10961, "4c72f49b03ce711c44057091660ea1a318a7cae448cced7d92fd10a6537af83b"),
    DOL_ORACLE: (3874, "67c73a4e6b79576d2978d0f4e4a67ffae906f275b13f3de8efeac44ec0b82c08"),
    FORM_RULE: (6857, "f92293a4ffe3165a2667d1acf8c135f6374365ecfccd798577a469858bc71688"),
    STATIC_REPORT: (14576, "071f6d5646b5f70dcc86dd0b591c5815c81e091d1b3c4679b14da3d1fee55c18"),
    FREEZE: (1629, "99ab82649f3a6bf48254462cf86c94e89b7527424ad435f5a838c4b80938188b"),
}
RECORDED_NON_OID_REVISION = "working-tree-extension-of-082b59244ec6628c67c7c7595fe11f5a94e9280c9c"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _require(condition, message):
    if not condition:
        raise game_inputs.InputError("historical game identity: " + message)


def load_rows(root, ledger, digest, roster):
    data = game_inputs.read_regular(ledger, CAP, root=root)
    document = game_inputs.strict_json(data, max_bytes=CAP)
    _require(type(document) is dict and set(document) == {"schema", "entries"} and
             document["schema"] == SCHEMA and data == game_inputs.canonical_json(document),
             "ledger schema or canonical encoding")
    rows = document["entries"]
    _require(type(rows) is list and len(rows) == len(roster), "ledger roster size")
    result = {}
    for row, (artifact, role, path, live) in zip(rows, roster):
        name = f"{artifact} / {role} / {path}"
        _require(type(row) is dict and set(row) == {
            "artifact", "role", "path", "revision", "size_bytes", "sha256", "matched_pre_edit_bytes"},
            "ledger fields for " + name)
        _require((row["artifact"], row["role"], row["path"]) == (artifact, role, path) and
                 row["matched_pre_edit_bytes"] is live, "ledger role or path for " + name)
        revision = row["revision"]
        _require((revision is None or type(revision) is str and
                  (revision == RECORDED_NON_OID_REVISION or
                   re.fullmatch(r"(?:working-tree-extension-of-)?[a-f0-9]{40}", revision))) and
                 type(row["size_bytes"]) is int and 0 < row["size_bytes"] <= 256 * 1024 and
                 type(row["sha256"]) is str and re.fullmatch(r"[a-f0-9]{64}", row["sha256"]),
                 "ledger identity fields for " + name)
        result[artifact, role, path] = row
    _require(_sha(data) == digest, "ledger SHA-256")
    return result


class Ledger(dict):
    """The historical rows, and the checkout they were read from."""

    def __init__(self, rows, root):
        super().__init__(rows)
        self.root = root


def load(root=game_inputs.ROOT):
    return Ledger(load_rows(root, LEDGER, LEDGER_SHA256, ROSTER)
                  | load_rows(root, MIGRATION_LEDGER, MIGRATION_SHA256, MIGRATION_ROSTER), root)


def lookup(entries, artifact, role, path):
    key = (artifact, role, path)
    row = entries.get(key)
    if row is None:
        return None
    if key in CURRENT_PINS:
        data = game_inputs.read_regular(path, game_inputs.MAX_JSON_BYTES, root=entries.root)
        _require((len(data), _sha(data)) == CURRENT_PINS[key], "current bytes of " + path)
    return {field: row[field] for field in ("size_bytes", "sha256")}


def _original_row(document, artifact, role, path):
    revision = None
    if artifact in (ELF_ADMISSION, DOL_ADMISSION):
        locator = "locator" if artifact == ELF_ADMISSION else "path"
        entry, = (item for item in document["entries"]
                  if item["role"] == role and item.get(locator) == path)
        revision = entry["origin"]["revision"]
    elif artifact == DOL_ORACLE:
        ancestry = document["source_ancestry"]
        if role == "historical_frozen_derivation":
            entry = ancestry[role]
            revision = entry["source_commit"]
        else:
            entry = ancestry["inputs"][role]
    elif artifact == FREEZE:
        entry, = (item for item in document["inputs"]
                  if item["role"] == role and item["path"] == path)
    else:
        entry, = (item for item in document[role] if item["path"] == path)
    _require(entry.get("path", entry.get("locator")) == path, "original source path " + path)
    return entry["size_bytes"], entry["sha256"], revision


def capture_check(root=game_inputs.ROOT):
    entries = load(root)
    documents = {}
    for artifact, identity in ARTIFACT_IDENTITIES.items():
        data = game_inputs.read_regular(artifact, CAP, root=root)
        _require((len(data), _sha(data)) == identity, "original artifact " + artifact)
        documents[artifact] = game_inputs.strict_json(data, max_bytes=CAP)
    for (artifact, role, path), row in entries.items():
        identity = (row["size_bytes"], row["sha256"])
        _require((*identity, row["revision"]) ==
                 _original_row(documents[artifact], artifact, role, path),
                 f"original claim {artifact} / {role} / {path}")
        live = row["matched_pre_edit_bytes"]
        if live:
            data = game_inputs.read_regular(path, 256 * 1024, root=root)
            _require((len(data), _sha(data)) == identity, "live pre-edit source " + path)
        print(f"{artifact} {role} {path} {row['revision'] or '-'} "
              f"{identity[0]} {identity[1]} {'live-match' if live else 'historical-record'}")
    print(f"GAME_HISTORY_CAPTURE_PASS claims={len(entries)} artifacts={len(documents)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-check", action="store_true", required=True)
    parser.parse_args()
    try:
        capture_check()
    except (game_inputs.InputError, KeyError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
