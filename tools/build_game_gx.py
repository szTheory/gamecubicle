#!/usr/bin/env python3
"""Authenticate and build the separate, local-only GX renderer fixture."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import build_game
import game_inputs
import producer


ORIGINAL_GUEST = "fixtures/game-probe/guest.c"
GX_GUEST = "fixtures/game-gx/guest.c"
RECIPE = "fixtures/game-gx/recipe.json"
RIGHTS = "fixtures/game-gx/rights.json"
BASE_RECIPE = "fixtures/game/recipe.json"
ELF_NAME = "fixture.elf"
RECEIPT_NAME = "producer-receipt.json"
GUEST_CAP = 64 * 1024
SOURCE_PINS = {
    ORIGINAL_GUEST: "d899948e4f0df82e27e533dc7328375d86f1dbf2f3fbc919636f44cac4915ae8",
    GX_GUEST: "57c41a359e1289cb520508b6fc8a96660206971b858c39f0e858c8b21f4fa8b8",
    "fixtures/game-probe/start.s": "c5e1618aba37083aef1b55e2076b2bcd1e0aafa39719748327baf1e76e575e38",
    "fixtures/game-probe/link.ld": "b63b7a1893978ec8c792c6fff4ed221d7541e576d066b3a0ae7e08283412e8d7",
    "fixtures/game-oracle/tape.json": "cbc8f785c4d8a57082052164ff10e61ba523a421d36ef7b8110352306eb5faa9",
    BASE_RECIPE: "7fa39c9f119a08b69fba23e97b44e36e1cb2572fbfedb6cded42298133acd713",
    "fixtures/game/dol-recipe.json": "7c21defb85ce5641712a3f7de4fcf8a52fc6381bd89eaa623059948823849b02",
    "fixtures/methane/rights.json": "b248e48dfa6165ae0e99b23d1f99d5da887a4f5a61bb8f75a5d69766d1c7fb76",
    "tools/producer.py": "5ef34ad2d665d521fbeaede3ef8b61f7b2cb3fa315f17e9150f1c9ab9ddc204b",
    "tools/producer_bounded.py": "46a2a45188773a63b6a0d8048f109cf612ae8a75df67e2c203b9de8eb5012188",
    "tools/bounded_process.py": "acc928a629acfc49a24c5ccc027390169a20d9c9e3770278b7e4a54c061df9c5",
    "tools/build_game_dol.py": "68b32eeb91e20f5cc009a6d445d563caa354d11196c82a422031957928f68aed",
}
LINK_INPUTS = {
    "start.s": "fixtures/game-probe/start.s",
    "guest.c": GX_GUEST,
    "link.ld": "fixtures/game-probe/link.ld",
}
LIBOGC_REVISION = "635e9e02878dbdc11a5077089e973df33a93fea5"
LIBOGC = "https://github.com/devkitPro/libogc/blob/" + LIBOGC_REVISION
YAGCD = "https://hitmen.c02.at/files/yagcd/yagcd/chap5.html"
RENDER_START = b'__attribute__((section(".game.text"), noinline))\nvoid game_render('
GX_RENDER_START = b'/* Project-authored FIFO encoders for the reviewed direct byte stream. */\n'
MAIN_START = b'__attribute__((section(".game.text"), noinline))\nvoid game_main(void)'


class SourceError(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise SourceError(reason)


def identity(data):
    return {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def source_identity(root, path):
    data = game_inputs.read_regular(path, game_inputs.MAX_JSON_BYTES, root=root)
    return {"path": path, **identity(data)}


def renderer_only(baseline, candidate):
    require(baseline.count(RENDER_START) == 1 and candidate.count(GX_RENDER_START) == 1 and
            baseline.count(MAIN_START) == candidate.count(MAIN_START) == 1, "renderer source boundaries")
    expected = baseline.split(RENDER_START)[0].replace(
        b"This fixture does not use GX, a runtime, firmware or assets.",
        b"The GX renderer uses a bounded project-defined FIFO stream.")
    require(expected == candidate.split(GX_RENDER_START)[0] and
            baseline.split(MAIN_START)[1] == candidate.split(MAIN_START)[1],
            "non-renderer source changed")


def expected_recipe(root):
    original = game_inputs.strict_json(game_inputs.read_regular(BASE_RECIPE, GUEST_CAP, root=root))
    argv = list(original["argv"])
    require(argv == build_game.recipe_metadata()[0]["argv"] and
            argv[-3:] == ["probe.elf", "start.s", "guest.c"], "original producer argv")
    argv[-3] = ELF_NAME
    return {
        "schema": "gamecubicle.game-gx.recipe.v1",
        "baseline_recipe": source_identity(root, BASE_RECIPE),
        "target": original["target"],
        "argv": argv,
        "source_order": ["start.s", "guest.c"],
        "link_inputs": {name: source_identity(root, path) for name, path in LINK_INPUTS.items()},
        "toolchain": original["toolchain"],
        "environment": original["environment"],
        "timeout_seconds": 30,
        "libraries": [],
        "runtime": "none",
        "references": {
            "libogc_revision": LIBOGC_REVISION,
            "fifo_address_and_byte_width": YAGCD + "#sec5.11",
            "command_headers": LIBOGC + "/libogc/gx.c#L28-L62",
            "cp_matrix_indices_vcd_vat": LIBOGC + "/libogc/gx.c#L2193-L2212",
            "cp_direct_attributes": LIBOGC + "/libogc/gx.c#L2327-L2342",
            "cp_vertex_format": LIBOGC + "/libogc/gx.c#L2537-L2561",
            "xy_rgba_and_quad_opcodes": LIBOGC + "/gc/ogc/gx.h#L83-L169",
            "xf_viewport_projection": LIBOGC + "/libogc/gx.c#L1767-L1830",
            "xf_cp_bp_register_fields": YAGCD + "#sec5.11",
            "bp_color_passthrough": LIBOGC + "/libogc/gx.c#L3835-L3927",
            "bp_scissor_and_raster_order": LIBOGC + "/libogc/gx.c#L3957-L4044",
            "bp_copy_rectangle_stride_trigger_filters_and_clear": LIBOGC + "/libogc/gx.c#L1916-L2047",
            "project_gray_conversion_basis": "https://www.itu.int/rec/R-REC-BT.601-7-201103-I/en",
        },
        "project_rules": {
            "evidence_class": "project-defined hardware-unverified staged graphics model",
            "projection": "integer direct XY in a 32 by 12 viewport with half-open axis-aligned coverage",
            "color": "opaque grayscale, Y = 16 + floor((219*g + 127)/255), Cb = Cr = 128",
            "copy": "synchronous 32 by 12 YUYV422 guest XFB copy at trigger, no clear and no completion polling",
            "hardware_accuracy_claim": False,
        },
    }


def expected_rights(root):
    def role(name, locator, modification, storage, use):
        return {"role": name, "locator": locator, "local_use": use, "storage": storage,
                "modification": modification, "redistribution": "not_authorized"}

    rows = [role("input:" + path, path, "not_required", "workspace", "verify")
            for path in SOURCE_PINS if path != "fixtures/methane/rights.json"]
    for row in rows:
        if row["locator"] == GX_GUEST:
            row.update(modification="owner_authorized_renderer_only", local_use="compile_and_verify")
        elif row["locator"] in LINK_INPUTS.values():
            row["local_use"] = "compile_and_verify"
    original = game_inputs.strict_json(game_inputs.read_regular(BASE_RECIPE, GUEST_CAP, root=root))
    pins = original["toolchain"]
    rows.extend((
        role("zig_archive", pins["archive_url"], "not_required", "existing_authenticated_cache", "authenticate_and_extract"),
        role("zig_signature", pins["signature_url"], "not_required", "existing_authenticated_cache", "authenticate"),
        role("zig_compiler", pins["compiler_path_in_archive"], "not_required", "private_temporarily", "compile"),
        role("zig_effective_tools", pins["archive_url"] + "#toolchain", "not_required", "private_temporarily", "compile_and_link"),
    ))
    for name in ("fixture.elf", "fixture.dol", "map.json", "static-report.json", "producer-receipt.json",
                 "contract.json", "oracle.json", "freeze.json", "admission.json"):
        rows.append(role("output:" + name, "fixtures/game-gx/" + name,
                         "owner_authorized_derivation", "workspace", "verify_local_route"))
    return {
        "schema": "gamecubicle.game-gx.rights.v1",
        "project_owner_renderer_derivative": True,
        "publication_authorized": False,
        "roles": rows,
        "separate_stop": {"path": "fixtures/methane/rights.json", "evidence": "image_contents",
                          "status": "acquisition_blocked"},
    }


def _require_canonical(root, path, expected, reason):
    data = game_inputs.read_regular(path, game_inputs.MAX_JSON_BYTES, root=root)
    require(data == game_inputs.canonical_json(expected), reason)


def check_source(root=game_inputs.ROOT):
    baseline = game_inputs.read_regular(ORIGINAL_GUEST, GUEST_CAP, root=root)
    candidate = game_inputs.read_regular(GX_GUEST, GUEST_CAP, root=root)
    renderer_only(baseline, candidate)
    require(b"0xcc008000u" in candidate.split(GX_RENDER_START)[1], "GX byte FIFO port missing")
    for path, digest in SOURCE_PINS.items():
        require(source_identity(root, path)["sha256"] == digest, "source identity: " + path)
    recipe = expected_recipe(root)
    _require_canonical(root, RECIPE, recipe, "producer recipe or linked input roster changed")
    _require_canonical(root, RIGHTS, expected_rights(root), "GX rights roster or dispositions changed")
    return recipe


def candidate_source():
    return game_inputs.read_regular(GX_GUEST, GUEST_CAP)


class SourceControls(unittest.TestCase):
    def test_renderer_only_source(self):
        baseline = game_inputs.read_regular(ORIGINAL_GUEST, GUEST_CAP)
        candidate = candidate_source()
        renderer_only(baseline, candidate)
        self.assertIn(b"0xcc008000u", candidate.split(GX_RENDER_START)[1].split(MAIN_START)[0],
                      "the new game renderer must submit GX commands")

    def _mutate(self, path, transform, diagnostic):
        with tempfile.TemporaryDirectory(prefix="gamecubicle-gx-source-", dir=build_game._private_temp_root()) as directory:
            root = Path(directory)
            for source in (*SOURCE_PINS, RECIPE, RIGHTS):
                raw = game_inputs.read_regular(source, game_inputs.MAX_JSON_BYTES)
                output = root / source
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(transform(raw) if source == path else raw)
            with self.assertRaisesRegex(SourceError, diagnostic):
                check_source(root)

    def test_source_and_authority_controls(self):
        check_source()
        self._mutate(GX_GUEST, lambda data: data.replace(b"paddle_x = 8u;", b"paddle_x = 9u;"),
                     "non-renderer source changed")
        self._mutate("fixtures/game-oracle/tape.json", lambda data: data + b"\n", "source identity")
        self._mutate(RECIPE, lambda data: data.replace(b"0.17.1", b"0.17.2"), "producer recipe")
        self._mutate(RECIPE, lambda data: data.replace(b'"start.s"', b'"other.s"'), "linked input roster")
        self._mutate(RIGHTS, lambda data: data.replace(b'"not_authorized"', b'"allowed"'),
                     "GX rights roster")


def produce(producer_dir, out_dir):
    recipe = check_source()
    source_directory = build_game._private_directory(producer_dir, must_be_empty=False)
    destination, destination_identity = build_game._private_directory(
        out_dir, must_be_empty=True, return_identity=True)
    pins = producer.real_pins()
    names = (pins["name"], pins["name"] + ".minisig")
    require({member.name for member in source_directory.iterdir()} == set(names), "producer input roster")
    archive = build_game._read_external(source_directory / names[0], pins["size"])
    signature = build_game._read_external(source_directory / names[1], producer.SIDECAR_CAP)
    toolchain = recipe["toolchain"]
    require(identity(signature) == {"sha256": toolchain["signature_sha256"],
                                    "size_bytes": toolchain["signature_size_bytes"]},
            "producer signature identity")
    require((pins["sha256"], pins["size"], pins["compiler_sha"], pins["key"]) ==
            (toolchain["archive_sha256"], toolchain["archive_size_bytes"],
             toolchain["compiler_sha256"], toolchain["signature_key"]), "authenticated producer pins")
    authentication = producer.verify(archive, signature, pins["key"], pins["name"],
                                     pins["size"], pins["sha256"], producer.resolve_openssl())
    require(authentication == build_game.PINNED_AUTH_RECEIPT, "producer authentication receipt")
    build_game._archive_controls(archive)
    with tempfile.TemporaryDirectory(prefix="gamecubicle-gx-producer-", dir=build_game._private_temp_root()) as directory:
        work = Path(directory)
        toolchain_dir = work / "toolchain"
        source_dir = work / "source"
        toolchain_dir.mkdir(mode=0o700)
        source_dir.mkdir(mode=0o700)
        for name, source in LINK_INPUTS.items():
            raw = game_inputs.read_regular(source, GUEST_CAP)
            require({"path": source, **identity(raw)} == recipe["link_inputs"][name],
                    "linked input changed before producer invocation: " + name)
            (source_dir / name).write_bytes(raw)
        zig, env = producer.extract_toolchain(archive, toolchain_dir, pins["compiler_sha"], check_version=False)
        require(zig.relative_to(toolchain_dir / "tool").as_posix() == toolchain["compiler_path_in_archive"] and
                zig.stat().st_size == toolchain["compiler_size_bytes"], "compiler member path or size")
        code, version = producer.run_tool([zig, "version"], source_dir, env, timeout=30)
        require(code == 0 and version.strip() == toolchain["compiler_version"], "compiler version")
        code, output = producer.run_tool([zig, *recipe["argv"]], source_dir, env, timeout=30)
        require(code == 0, "compiler failed: " + output.replace(str(work), "<private>").strip())
        elf = build_game._read_external(source_dir / ELF_NAME, build_game.ELF_CAP)
        require(0 < len(elf) <= build_game.ELF_CAP, "compiled ELF size")
    receipt = {
        "schema": "gamecubicle.game-gx.producer-receipt.v1",
        "archive_authentication": authentication,
        "recipe": {"path": RECIPE, **identity(game_inputs.canonical_json(recipe))},
        "toolchain": toolchain,
        "elf": identity(elf),
        "game_execution_performed": False,
    }
    _path, descriptor = build_game._open_private_directory(
        destination, must_be_empty=True, expected_identity=destination_identity)
    created, opened = {}, {}
    try:
        build_game._write_exclusive(descriptor, ELF_NAME, elf, created, opened)
        build_game._write_exclusive(descriptor, RECEIPT_NAME, game_inputs.canonical_json(receipt), created, opened)
        require(set(os.listdir(descriptor)) == {ELF_NAME, RECEIPT_NAME}, "producer output roster")
    except BaseException:
        for name, owned in created.items():
            build_game._unlink_owned(descriptor, name, owned)
        raise
    finally:
        for file_descriptor in opened.values():
            os.close(file_descriptor)
        os.close(descriptor)
    print(f"GAME_GX_PRODUCER_PASS bytes={len(elf)} sha256={identity(elf)['sha256']} version={version.strip()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-source", action="store_true")
    mode.add_argument("--source-controls", action="store_true")
    mode.add_argument("--produce", action="store_true")
    parser.add_argument("--producer-dir")
    parser.add_argument("--out-dir")
    args = parser.parse_args()
    if args.produce != bool(args.producer_dir and args.out_dir) or (
            not args.produce and (args.producer_dir or args.out_dir)):
        parser.error("both producer and output directories are required only with --produce")
    try:
        if args.source_controls:
            unittest.main(argv=[__file__, "-v"])
        elif args.check_source:
            check_source()
            print("GAME_GX_SOURCE_PASS local_only=true")
        else:
            produce(args.producer_dir, args.out_dir)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"GAME_GX_PRODUCER_REFUSED: {exc}\n")
