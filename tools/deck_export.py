#!/usr/bin/env python3
"""Write or verify the frozen source export behind the core-only candidate."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from deck_build import MAX_SOURCE_SIZE, identity, read_regular, source_roster
from game_inputs import strict_json


ROOT = Path(__file__).resolve().parents[1]
INVENTORY = "EXPORT-INVENTORY.json"
SCHEMA = "gamecubicle.deck-export.v1"
# What packaging reads on top of the build roster. A closed list, never a sweep.
PACKAGING_FILES = (
    "LICENSE",
    "libretro/gamecubicle_libretro.info",
    "libretro/deck/es_systems.xml",
    "libretro/deck-core/README.md",
    "libretro/deck-core/install-on-deck.sh",
    "libretro/deck-core/launch-retroarch.sh",
    "tools/deck_export.py",
    "tools/deck_package.py",
    "tools/game_inputs.py",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def export_roster(root):
    return (*source_roster(root), *PACKAGING_FILES)


def export(output, root=ROOT):
    """Copy the roster into a new directory and return the inventory digest."""
    output.mkdir()
    files = {}
    for rel in export_roster(root):
        data = read_regular(root / rel, MAX_SOURCE_SIZE)
        target = output / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        files[rel] = identity(data)
    inventory = (json.dumps({"schema": SCHEMA, "files": files}, indent=2, sort_keys=True) + "\n").encode()
    with (output / INVENTORY).open("xb") as stream:
        stream.write(inventory)
    return identity(inventory)["sha256"]


def verify(root, expected_sha256):
    """Refuse anything but exactly the tree the caller's inventory digest names.

    Return the inventory's file rows.
    """
    root = Path(root)
    data = read_regular(root / INVENTORY, MAX_SOURCE_SIZE)
    require(identity(data)["sha256"] == expected_sha256, "export inventory digest mismatch")
    record = strict_json(data)
    require(isinstance(record, dict) and record.get("schema") == SCHEMA and
            isinstance(record.get("files"), dict), "export inventory is invalid")
    files = record["files"]
    directories = {parent.as_posix() for rel in files for parent in Path(rel).parents} - {"."}
    seen = set()
    pending = [""]
    while pending:
        prefix = pending.pop()
        with os.scandir(root / prefix) as scan:
            for entry in sorted(scan, key=lambda item: item.name):
                rel = prefix + entry.name
                require(not entry.is_symlink(), f"export contains a symlink: {rel}")
                if entry.is_dir(follow_symlinks=False):
                    require(rel in directories, f"export has an extra directory: {rel}")
                    pending.append(rel + "/")
                    continue
                require(entry.is_file(follow_symlinks=False), f"export has a non-regular entry: {rel}")
                if rel != INVENTORY:
                    require(rel in files, f"export has an extra file: {rel}")
                    seen.add(rel)
    for rel in sorted(files):
        require(rel in seen, f"export is missing a file: {rel}")
    for rel in sorted(files):
        try:
            current = identity(read_regular(root / rel, MAX_SOURCE_SIZE))
        except ValueError:
            current = None
        require(current == files[rel], f"export file changed: {rel}")
    require(set(files) == set(export_roster(root)), "export inventory does not match the roster")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="new export directory")
    mode.add_argument("--verify", type=Path, help="existing export directory")
    parser.add_argument("--export-sha256", help="inventory digest the caller recorded")
    args = parser.parse_args()
    if (args.verify is None) != (args.export_sha256 is None):
        parser.error("--export-sha256 is required with --verify and only there")
    try:
        if args.verify is not None:
            digest, files = args.export_sha256, verify(args.verify, args.export_sha256)
        else:
            digest = export(args.output)
            files = verify(args.output, digest)
    except (OSError, ValueError) as error:
        print(f"deck export: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"files": len(files), "inventory_sha256": digest}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
