#!/usr/bin/env python3
"""Validate and materialize the selected Phase 22 audio ELF offline.

The stage marker and the three build products are checked against the verified
probe and independent guest schedule. No mode invokes a guest compiler.
"""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat
import struct
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_reference as reference
import probe_ai as probe


ROOT = Path(__file__).resolve().parents[1]
RECIPE = Path("fixtures/ai/recipe.json")
ADMISSION = Path("fixtures/ai/admission.json")
ELF = Path(reference.GUEST_ELF)
PRODUCTS = (Path("generated/ai.elf"), Path("generated/ai_fixture.h"), Path("ai-proof.json"))
PROOF = {"guest_producer_invocations": 0, "status": "passed"}
PROFILE = "homebrew-audio-1"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, cap=1024 * 1024):
    mode = path.lstat().st_mode
    require(stat.S_ISREG(mode) and not path.parent.is_symlink(), "not an ordinary file: " + path.name)
    with path.open("rb") as stream:
        data = stream.read(cap + 1)
    require(len(data) <= cap, "oversized file: " + path.name)
    return data


def expected_recipe(report, decision):
    producer = report["recipe"]
    return {
        "version": 1,
        "profile": PROFILE,
        "argv": producer["argv"]["compiled"],
        "fallback_argv": producer["argv"]["assembly"],
        "environment": producer["environment"],
        "libraries": producer["libraries"],
        "toolchain": {key: producer[key] for key in ("producer", "archive_url", "signature_url", "compiler_check")},
        "sources_sha256": report["sources"],
        "roles": report["roles"],
        "rights": report["rights"],
        "fallback_policy": "An over-cut probe selects the declared original assembly only after its existing-form check. "
                           "The frozen selected compiled route passed and this phase does not invoke either producer.",
        "probe": {"cut_verdict": decision["cut_verdict"], "selected_route": decision["selected_route"],
                  "phase22_recipe_sha256": decision["recipe_sha256"], "report_sha256": decision["report_sha256"],
                  "rule_sha256": decision["rule_sha256"], "sources_commit": decision["sources_commit"]},
    }


def candidate(root):
    # Take source/form/report/recipe identities from the verified Phase 22
    # receiver. Check every referenced ordinary input before handing it off.
    fallback = root / probe.DIR / probe.PRODUCT["assembly"]
    require(not fallback.exists() and not fallback.is_symlink(), "unexpected fallback artifact")
    oracle = read(root / reference.GUEST_ORACLE, 16384)
    recipe = read(root / RECIPE)
    for path in (probe.RULE, probe.REPORT, probe.DECISION, ELF, Path(probe.SCRIPT),
                 *(probe.DIR / name for name in probe.SOURCES),
                 *(Path(name) for name in (*reference.INPUTS, reference.FREEZE))):
        require(stat.S_ISREG((root / path).lstat().st_mode), "not an ordinary probe input: " + path.name)
    receipt = probe.check(root)
    report = probe.irq.strict_json(read(root / probe.REPORT))
    decision = probe.irq.strict_json(read(root / probe.DECISION))
    require(receipt["guest_producer_invocations"] == 0
            and receipt["selected_route"] == "selected-compiled" and receipt["cut_verdict"] == "within-cut"
            and decision["selected_file"] == ELF.name and not decision["selected_dependencies"],
            "audio guest decision does not select the frozen compiled route")
    product = read(root / ELF, 1240)
    require(sha(product) == reference.GUEST_SHA == decision["selected_sha256"], "selected ELF identity")
    vectors = probe.irq.strict_json(read(root / reference.VECTORS))
    schedule = reference.guest_schedule(product, vectors)
    require(oracle == probe.canonical(schedule), "independent audio guest schedule mismatch")
    require(recipe == probe.canonical(expected_recipe(report, decision)), "stale or changed recipe.json")
    return product, {
        "version": 1,
        "profile": PROFILE,
        "rights": report["rights"] | {"use": "Local installed and native qualification"},
        "bindings_sha256": receipt["bindings_sha256"] | {str(RECIPE): sha(recipe), reference.GUEST_ORACLE: sha(oracle)},
        "gate": {"cut_verdict": receipt["cut_verdict"], "selected_route": receipt["selected_route"],
                 "sources_commit": decision["sources_commit"], "form_rule_commit": decision["freezing_commit"]},
        "product": {"path": str(ELF), "bytes": len(product), "sha256": sha(product),
                    "entry": schedule["layout"]["entry"], "forms": report["products"]["compiled"]["sections"]},
        "expected_output": schedule["output"],
    }


def outputs(build):
    return tuple(build / path for path in PRODUCTS)


def fixture_header(elf):
    rows = ["    " + ", ".join("0x%02x" % byte for byte in elf[i:i + 12]) + ","
            for i in range(0, len(elf), 12)]
    return ("/* Exact Phase 22 guest bytes. Generated offline for local qualification. */\n"
            "#ifndef GC_AI_FIXTURE_H\n#define GC_AI_FIXTURE_H\n"
            "static const unsigned char ai_fixture[] = {\n" + "\n".join(rows) +
            "\n};\n#endif\n").encode("ascii")


def offline(build, mode, root=ROOT):
    require(not build.is_symlink(), "build directory is a symbolic link")
    build = build.resolve()
    require(not root.is_relative_to(build), "build directory contains the source checkout")
    generated = build / "generated"
    require(not generated.is_symlink() and (not generated.exists() or generated.is_dir()),
            "invalid generated directory")
    paths = outputs(build)
    require(all(not p.is_symlink() for p in paths), "symbolic link in audio builder outputs")

    elf, expected = candidate(root)
    admission = read(root / ADMISSION)
    require(admission == probe.canonical(expected), "stale or changed admission.json")
    header = fixture_header(elf)
    proof = probe.canonical(PROOF | {
        "version": 1,
        "admission_sha256": sha(admission),
        "outputs_sha256": {str(PRODUCTS[0]): sha(elf), str(PRODUCTS[1]): sha(header)},
    })
    contents = (elf, header, proof)
    present = [path.exists() for path in paths]
    require(not any(present) or all(present), "partial audio builder outputs")
    if all(present):
        for path, data in zip(paths, contents):
            require(read(path, len(data)) == data, "stale or changed output: " + path.name)
    else:
        require(mode != "check", "missing audio builder outputs")
        generated.mkdir(parents=True, exist_ok=True)
        created = []
        try:
            # Exclusive creation preserves any unrelated file at a selected
            # path. Publish the receipt only after both data files close.
            for path, data in zip(paths, contents):
                with path.open("xb") as stream:
                    created.append(path)
                    stream.write(data)
        except OSError:
            for path in reversed(created):
                path.unlink()
            raise


def self_test():
    with tempfile.TemporaryDirectory(prefix="gamecubicle-ai-builder-") as temporary:
        work = Path(temporary).resolve()
        root, build = work / "source", work / "build"
        product, manifest = candidate(ROOT)
        for binding in manifest["bindings_sha256"]:
            name = probe.binding_file(binding)
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        marker = root / ADMISSION

        def refused(mode, reason, directory=build):
            try:
                offline(directory, mode, root)
            except (ValueError, OSError) as error:
                require(reason in str(error), "wrong refusal: " + str(error))
            else:
                raise ValueError("builder accepted " + reason)

        refused("prepare", "admission.json")
        marker.write_bytes(probe.canonical(manifest))
        refused("check", "missing audio builder outputs")
        offline(build, "prepare", root)
        offline(build, "generate", root)
        offline(build, "check", root)
        require(read(build / PRODUCTS[0]) == product, "builder changed the admitted ELF")

        def changed(path, reason, mode="check"):
            original = read(path)
            # Append whitespace for JSON and change a byte in other inputs.
            replacement = (original + b" " if path.suffix == ".json" else
                           bytes((original[0] ^ 1,)) + original[1:])
            path.write_bytes(replacement)
            try:
                refused(mode, reason)
            finally:
                path.write_bytes(original)

        changed(root / probe.DIR / "guest.c", "source tree digest")
        changed(root / probe.REPORT, "stale or changed probe-report.json")
        changed(root / ELF, "malformed elf")
        changed(root / RECIPE, "stale or changed recipe.json")
        changed(root / reference.GUEST_ORACLE, "independent audio guest schedule mismatch")
        changed(marker, "stale or changed admission.json")
        changed(build / PRODUCTS[0], "stale or changed output: ai.elf")
        changed(build / PRODUCTS[1], "stale or changed output: ai_fixture.h", "prepare")
        changed(build / PRODUCTS[2], "ai-proof.json")
        (build / PRODUCTS[1]).unlink()
        refused("prepare", "partial audio builder outputs")

        alias = work / "aliased-build"
        alias.symlink_to(build, target_is_directory=True)
        refused("prepare", "build directory is a symbolic link", alias)
        escaped = work / "escaped"
        escaped.mkdir()
        outside = work / "outside"
        outside.mkdir()
        (escaped / "generated").symlink_to(outside, target_is_directory=True)
        refused("prepare", "invalid generated directory", escaped)
        require(not list(outside.iterdir()), "builder wrote through a directory link")
        (build / PRODUCTS[1]).symlink_to(outside / "absent")
        refused("prepare", "symbolic link in audio builder outputs")
        require(not list(outside.iterdir()), "builder wrote through a file link")
        refused("prepare", "build directory contains the source checkout", root)

        # A fresh CMake custom command can generate independently of prepare.
        fresh = work / "fresh"
        offline(fresh, "generate", root)
        offline(fresh, "check", root)
        require(all(read(a) == read(b) for a, b in zip(outputs(fresh), outputs(build))
                    if a.name != "ai_fixture.h"), "fresh replay differed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--print-admission", action="store_true")
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--prepare", dest="mode", action="store_const", const="prepare")
    modes.add_argument("--generate-outputs", dest="mode", action="store_const", const="generate")
    modes.add_argument("--check", dest="mode", action="store_const", const="check")
    args = parser.parse_args()
    if bool(args.mode) != bool(args.build_dir):
        parser.error("--build-dir is required for prepare, generation and check only")
    if args.self_test:
        self_test()
        print("AI_BUILD_SELFTEST_PASS cases=1")
    elif args.print_admission:
        _, expected = candidate(ROOT)
        sys.stdout.buffer.write(probe.canonical(expected))
    else:
        offline(args.build_dir, args.mode)
        print("AI_PROOF_PASS", json.dumps(PROOF, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError, TypeError, struct.error) as error:
        sys.exit("AI_PROOF_FAIL: " + str(error))
