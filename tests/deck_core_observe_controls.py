#!/usr/bin/env python3
"""Refusal controls for the core-only observer's install and source checks.

Hand-run, like the observer. The shipped setup scripts and wrong copies of the
installer run on synthetic bytes in temporary directories: no toolchain, no
network, no RetroArch and no Linux build.
"""

from __future__ import annotations

from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import deck_core_observe as observer
import deck_export


FIRST = 'install -d "$root" "$esde_data/custom_systems" "$rom_root/gamecubicle"'
CHECK = ("for name in gamecubicle_libretro.so gamecubicle_libretro.info launch-retroarch.sh "
         "es_systems.xml; do")
# Each wrong installer is the shipped one with one line replaced.
INSTALLERS = (
    ("alters a file before installing it", "installed file differs from the verified bytes",
     FIRST, FIRST + "\nprintf '# altered\\n' >> \"$bundle/launch-retroarch.sh\""),
    ("alters the bundle", "installer left the bundle changed",
     FIRST, FIRST + "\nprintf 'altered\\n' >> \"$bundle/README.md\""),
    ("creates folders before checking", "missing input left a partial install",
     CHECK, 'install -d "$rom_root/gamecubicle"\n' + CHECK),
    ("checks only the core", "expected refusal",
     CHECK, "for name in gamecubicle_libretro.so; do"),
)


def install(change):
    with tempfile.TemporaryDirectory(prefix="gamecubicle-observe-controls-") as scratch:
        work = Path(scratch).resolve()
        bundle = work / "bundle"
        bundle.mkdir()
        for member, source in observer.CORE_ONLY.repo_members.items():
            shutil.copyfile(ROOT / source, bundle / member)
        (bundle / observer.CORE).write_bytes(b"synthetic core")
        if change:
            script = bundle / "install-on-deck.sh"
            text = script.read_text()
            observer.require(text.count(change[0]) == 1, f"installer line not found: {change[0]}")
            script.write_text(text.replace(*change))
        verified = {path.name: observer.sha(path) for path in bundle.iterdir()}
        env = {"HOME": str(work / "isolated home"), "PATH": observer.PATH, "LC_ALL": "C"}
        # amd64 emulation leaves this behind for any process given this HOME.
        (Path(env["HOME"]) / ".cache" / "rosetta").mkdir(parents=True)
        observer.install_cases(bundle, work, env, {"Paddle": b"paddle", "Route": b"route"},
                               verified)


def check_sources():
    """A tree with another exported file is refused; the recorded digests are its own."""
    with tempfile.TemporaryDirectory(prefix="gamecubicle-observe-controls-") as scratch:
        export, tree = Path(scratch) / "export", Path(scratch) / "tree"
        rows = deck_export.verify(export, deck_export.export(export))
        shutil.copytree(export, tree)
        for rel in observer.OBSERVER_SOURCES:
            (tree / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, tree / rel)
        recorded = observer.observer_sources(rows, tree)
        oracle = "tests/route_guest.c"
        with (tree / oracle).open("ab") as stream:
            stream.write(b"\n")
        observer.require(observer.observer_sources(rows, tree)[oracle] != recorded[oracle],
                         "a changed oracle source kept its digest")
        with (tree / "libretro/deck-core/README.md").open("ab") as stream:
            stream.write(b"\n")
        observer.refused("observer tree differs from the export", observer.observer_sources,
                         rows, tree)
    return 3


def main():
    install(None)
    cases = 1
    for name, reason, old, new in INSTALLERS:
        try:
            observer.refused(reason, install, (old, new))
        except ValueError as exc:
            raise SystemExit(f"installer that {name}: {exc}")
        cases += 1
    cases += check_sources()
    print(f"deck_core_observe_controls_pass cases={cases}")


if __name__ == "__main__":
    main()
