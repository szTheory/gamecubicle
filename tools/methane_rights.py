#!/usr/bin/env python3
"""Check the documented acquisition scope for the pinned homebrew producer."""

from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))

from game_inputs import InputError, read_regular, strict_json

ROOT = Path(__file__).absolute().parent.parent
MANIFEST = "fixtures/methane/rights.json"
NOTICES = "fixtures/methane/NOTICES.md"
SCHEMA = "gamecubicle.methane-prebuild-rights.v1"
ACTIONS = ("local_use", "storage", "modification", "redistribution")
METADATA = (
    "id", "path", "role", "origin", "revision", "digest", "bytes", "mode", "terms", "evidence",
)

# The candidate roster comes from the nontruncated Git tree at the pinned commit
# and the paths selected by Makefile.gx. Producer rows come from the rules,
# package recipes and provenance review. The ledger cannot define its own roster.
ROSTER = frozenset((
    "candidate:AUTHORS",
    "candidate:COPYING",
    "candidate:HISTORY",
    "candidate:Makefile.gx",
    "candidate:README",
    "candidate:README.md",
    "candidate:resources/music/boss.mod",
    "candidate:resources/music/complete.mod",
    "candidate:resources/music/empty.mod",
    "candidate:resources/music/title.mod",
    "candidate:resources/music/tune1.mod",
    "candidate:resources/music/tune2.mod",
    "candidate:resources/sounds/gamecube/blow.raw",
    "candidate:resources/sounds/gamecube/bowling.raw",
    "candidate:resources/sounds/gamecube/candle.raw",
    "candidate:resources/sounds/gamecube/car.raw",
    "candidate:resources/sounds/gamecube/card.raw",
    "candidate:resources/sounds/gamecube/chicken.raw",
    "candidate:resources/sounds/gamecube/cookie.raw",
    "candidate:resources/sounds/gamecube/crying.raw",
    "candidate:resources/sounds/gamecube/day.raw",
    "candidate:resources/sounds/gamecube/die2.raw",
    "candidate:resources/sounds/gamecube/duck.raw",
    "candidate:resources/sounds/gamecube/feather.raw",
    "candidate:resources/sounds/gamecube/finlev1.raw",
    "candidate:resources/sounds/gamecube/hurry.raw",
    "candidate:resources/sounds/gamecube/marble.raw",
    "candidate:resources/sounds/gamecube/mask.raw",
    "candidate:resources/sounds/gamecube/moon.raw",
    "candidate:resources/sounds/gamecube/oil.raw",
    "candidate:resources/sounds/gamecube/pickup1.raw",
    "candidate:resources/sounds/gamecube/pstar.raw",
    "candidate:resources/sounds/gamecube/redstar.raw",
    "candidate:resources/sounds/gamecube/spiningtop.raw",
    "candidate:resources/sounds/gamecube/spit.raw",
    "candidate:resources/sounds/gamecube/splat.raw",
    "candidate:resources/sounds/gamecube/tap.raw",
    "candidate:resources/sounds/gamecube/train.raw",
    "candidate:resources/sounds/gamecube/tribble.raw",
    "candidate:resources/sounds/gamecube/turbo.raw",
    "candidate:resources/sounds/gamecube/twinkle.raw",
    "candidate:resources/sounds/gamecube/wings.raw",
    "candidate:resources/sounds/gamecube/wpotion.raw",
    "candidate:resources/sounds/gamecube/xylo.raw",
    "candidate:source/baddie.cpp",
    "candidate:source/baddie.h",
    "candidate:source/bitdraw.cpp",
    "candidate:source/bitdraw.h",
    "candidate:source/bitgroup.cpp",
    "candidate:source/bitgroup.h",
    "candidate:source/bititem.cpp",
    "candidate:source/bititem.h",
    "candidate:source/boss.cpp",
    "candidate:source/boss.h",
    "candidate:source/data/gfxdata.cpp",
    "candidate:source/data/gfxdata2.cpp",
    "candidate:source/data/gfxdata3.cpp",
    "candidate:source/data/mapdata.cpp",
    "candidate:source/data/snddata.cpp",
    "candidate:source/game.cpp",
    "candidate:source/game.h",
    "candidate:source/gasobj.cpp",
    "candidate:source/gasobj.h",
    "candidate:source/gfxdef.h",
    "candidate:source/gfxoff.cpp",
    "candidate:source/global.cpp",
    "candidate:source/global.h",
    "candidate:source/goodie.cpp",
    "candidate:source/goodie.h",
    "candidate:source/gx/audiodrv.cpp",
    "candidate:source/gx/audiodrv.h",
    "candidate:source/gx/doc.cpp",
    "candidate:source/gx/doc.h",
    "candidate:source/gx/main.cpp",
    "candidate:source/mapdef.h",
    "candidate:source/maps.cpp",
    "candidate:source/maps.h",
    "candidate:source/misc.cpp",
    "candidate:source/misc.h",
    "candidate:source/objlist.cpp",
    "candidate:source/objlist.h",
    "candidate:source/objtypes.h",
    "candidate:source/player.cpp",
    "candidate:source/player.h",
    "candidate:source/power.cpp",
    "candidate:source/power.h",
    "candidate:source/snddef.h",
    "candidate:source/sound.cpp",
    "candidate:source/sound.h",
    "candidate:source/suck.cpp",
    "candidate:source/suck.h",
    "candidate:source/target.cpp",
    "candidate:source/target.h",
    "candidate:source/weapon.cpp",
    "candidate:source/weapon.h",
    "producer:image",
    "producer:libogc-video",
    "producer:libogc-gx-struct",
    "producer:libogc",
    "producer:modplay",
    "producer:aesnd",
    "producer:libfat",
    "producer:gxx",
    "producer:binutils",
    "producer:crt",
    "producer:runtime",
    "producer:rules",
    "producer:bin2s",
    "producer:compile-db",
    "producer:elf2dol",
    "producer:host",
))

SHA256_SCOPE = "1ab516985cdb4434a0439b46fefbe86ab6ab93d5e0fe4d491196c5bb67b136df"
SHA256_EVIDENCE = "b98878cb85d7bd34c92fb5f9fcf1719c2c995415ad417df67787ee190ef9dc1f"
SHA256_ROSTER = "18eb4203eeab1e857ed9cd906e2a19c3a7692ac621386b9b4355a277d8b83f54"

CANDIDATE_SCOPE = dict(zip(ACTIONS, ("inspect", "temporary", "none", "none")))
NO_ACTIONS = dict.fromkeys(ACTIONS, "none")
DISPOSITIONS = {"allowed", "unused", "deferred", "unresolved", "denied"}


class RightsError(ValueError):
    """A stable rights refusal with an identified input or evidence item."""


def need(condition, message):
    if not condition:
        raise RightsError(message)


def keys(value, expected, name):
    need(type(value) is dict, f"{name}: expected an object")
    for field in expected:
        need(field in value, f"{name}: missing {field}")
    extra = sorted(value.keys() - set(expected))
    need(not extra, f"{name}: unknown field {extra[0]}" if extra else "")


def fingerprint(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(data).hexdigest()


def disposition(row, evidence):
    """Return specific blockers for the actions the row actually requires."""
    blockers = []
    for action in ("storage", "local_use"):
        scope = row["intent"][action]
        if scope == "none":
            continue
        status = row["dispositions"][action]
        name = f'{row["id"]} {action}={scope}'
        for ref in row["evidence"]:
            state = evidence[ref]["state"]
            if state != "active":
                blockers.append(f"{name}: {state} evidence {ref}")
        if status != "allowed":
            blockers.append(f"{name}: {status} disposition")
    return blockers


def check(root=ROOT):
    manifest = read_regular(MANIFEST, 128 * 1024, root=root)
    notice_data = read_regular(NOTICES, 64 * 1024, root=root).decode("utf-8")
    doc = strict_json(manifest)
    keys(doc, ("schema", "candidate", "image", "scope", "evidence", "inputs"), "manifest")
    need(doc["schema"] == SCHEMA, "manifest: wrong schema")
    need(fingerprint([doc[k] for k in ("candidate", "image", "scope")]) == SHA256_SCOPE,
         "manifest: wrong candidate/image/recipe/scope pin")
    evidence = doc["evidence"]
    need(type(evidence) is dict and evidence, "manifest: missing evidence")
    for ref, proof in evidence.items():
        keys(proof, ("state", "basis", "links"), f"evidence {ref}")
        need(type(proof["basis"]) is str and proof["basis"].strip(),
             f"evidence {ref}: missing permission basis")
        need(proof["state"] in ("active", "pending", "unresolved", "withdrawn"),
             f"evidence {ref}: invalid state")
        need(proof["state"] != "withdrawn", f"evidence {ref}: withdrawn")
        links = proof["links"]
        need(type(links) is list and links, f"evidence {ref}: missing citation")
        for link in links:
            need(type(link) is str and link.startswith("https://") and f"]({link})" in notice_data,
                 f"evidence {ref}: citation absent from notices")
    need(fingerprint(evidence) == SHA256_EVIDENCE, "manifest: evidence differs from pinned review")

    inputs = doc["inputs"]
    need(type(inputs) is list, "manifest: inputs must be an array")
    by_id = {}
    for row in inputs:
        need(type(row) is dict and type(row.get("id")) is str, "input: missing identifier")
        name = row["id"]
        need(name in ROSTER, f"input {name!r}: unknown required input")
        need(name not in by_id, f"{name}: duplicate input")
        keys(row, (*METADATA, "intent", "dispositions"), name)
        keys(row["intent"], ACTIONS, f"{name} intent")
        keys(row["dispositions"], ACTIONS, f"{name} dispositions")
        expected_scope = (
            CANDIDATE_SCOPE if name.startswith("candidate:") or name == "producer:image" else NO_ACTIONS
        )
        for action in ACTIONS:
            need(row["intent"][action] == expected_scope[action], f"{name} {action}: scope changed")
            status = row["dispositions"][action]
            need(type(status) is str and status in DISPOSITIONS, f"{name} {action}: invalid disposition")
            if expected_scope[action] == "none":
                need(status != "allowed", f"{name} {action}: action outside acquisition scope")
        refs = row["evidence"]
        need(type(refs) is list and refs, f"{name}: missing permission evidence")
        for ref in refs:
            need(type(ref) is str and ref in evidence, f"{name}: unknown permission evidence")
        by_id[name] = row
    missing = sorted(ROSTER - by_id.keys())
    need(not missing, f"{missing[0]}: missing required input" if missing else "")
    rows = [by_id[name] for name in sorted(by_id)]
    need(fingerprint([[row[k] for k in METADATA] for row in rows]) == SHA256_ROSTER,
         "manifest: input metadata differs from pinned roster")

    candidate = [row for row in rows if row["id"].startswith("candidate:")]
    return (
        len(candidate),
        len(rows) - len(candidate),
        [reason for row in candidate for reason in disposition(row, evidence)],
        disposition(by_id["producer:image"], evidence),
    )


def self_test():
    manifest = read_regular(MANIFEST, 128 * 1024)
    notice_data = read_regular(NOTICES, 64 * 1024)
    document = strict_json(manifest)
    candidates, producers, candidate_blockers, producer_blockers = check()
    need(candidates > 0 and producers > 0 and not candidate_blockers,
         "candidate support control failed")
    need("producer:image storage=temporary: unresolved evidence image_contents" in producer_blockers,
         "producer storage must remain blocked")
    first = document["inputs"][0]
    need(not disposition(first, document["evidence"]), "one supported input control failed")

    # This in-memory comparison tests the decision function with an explicitly
    # resolved evidence set. check() still requires the real pinned review.
    resolved = deepcopy(document)
    resolved["evidence"]["image_contents"]["state"] = "active"
    for row in resolved["inputs"]:
        for action, intent in row["intent"].items():
            if intent != "none":
                row["dispositions"][action] = "allowed"
    need(not any(disposition(row, resolved["evidence"]) for row in resolved["inputs"]),
         "complete supported comparison control failed")

    def expect_block(mutator, diagnostic):
        changed = deepcopy(document)
        mutator(changed)
        (root / MANIFEST).write_text(json.dumps(changed), encoding="utf-8")
        try:
            check(root)
        except RightsError as exc:
            need(diagnostic in str(exc), f"expected {diagnostic!r}, got {exc}")
        else:
            raise RightsError(f"expected refusal for {diagnostic}")

    with tempfile.TemporaryDirectory(prefix="gamecubicle-methane-rights-") as temp:
        root = Path(temp).resolve()
        (root / MANIFEST).parent.mkdir(parents=True)
        (root / NOTICES).write_bytes(notice_data)
        name = first["id"]
        expect_block(lambda doc: doc["inputs"].pop(0), f"{name}: missing required input")
        expect_block(lambda doc: doc["inputs"].append(first), f"{name}: duplicate input")
        expect_block(lambda doc: doc["inputs"][0]["dispositions"].pop("storage"),
                     f"{name} dispositions: missing storage")
        expect_block(lambda doc: doc["evidence"]["conversion"].update(basis=" "),
                     "evidence conversion: missing permission basis")
        expect_block(lambda doc: doc["evidence"]["conversion"].update(state="withdrawn"),
                     "evidence conversion: withdrawn")
        expect_block(lambda doc: doc["candidate"].update(revision="0" * 40),
                     "wrong candidate/image/recipe/scope pin")
        expect_block(lambda doc: doc["inputs"][0].update(id="candidate:unreviewed.bin"),
                     "candidate:unreviewed.bin': unknown required input")
        expect_block(lambda doc: doc["inputs"][0]["dispositions"].update(redistribution="allowed"),
                     f"{name} redistribution: action outside acquisition scope")
        expect_block(lambda doc: doc["evidence"]["image_contents"].update(state="active"),
                     "evidence differs from pinned review")
        image = next(i for i, row in enumerate(document["inputs"]) if row["id"] == "producer:image")
        changed = deepcopy(document)
        changed["inputs"][image]["dispositions"]["storage"] = "allowed"
        (root / MANIFEST).write_text(json.dumps(changed), encoding="utf-8")
        need("producer:image storage=temporary: unresolved evidence image_contents" in check(root)[3],
             "allowed disposition overrode unresolved evidence")
        (root / MANIFEST).unlink()
        (root / MANIFEST).symlink_to(ROOT / MANIFEST)
        try:
            check(root)
        except InputError as exc:
            need("linked" in str(exc), f"unexpected symlink result: {exc}")
        else:
            raise RightsError("linked ledger was accepted")
    need(not root.exists(), "temporary control directory was retained")
    print("PASS: prebuild rights controls and temporary cleanup.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check-prebuild", action="store_true")
    modes.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
            return 0
        candidate_count, producer_count, candidate_blockers, producer_blockers = check()
    except (OSError, ValueError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 1
    candidate = "BLOCKED" if candidate_blockers else "SUPPORTED"
    print(f"Candidate {candidate}: {candidate_count} inputs for temporary storage and inspection.")
    if candidate_blockers or producer_blockers:
        for reason in candidate_blockers + producer_blockers:
            print(f"BLOCKED: {reason}", file=sys.stderr)
        print(f"Producer BLOCKED: {producer_count} inputs reviewed. No image acquisition or tool execution.")
        return 1
    print(f"Producer SUPPORTED: {producer_count} inputs reviewed for image acquisition and inspection only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
