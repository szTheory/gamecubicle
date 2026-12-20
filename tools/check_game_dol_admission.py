#!/usr/bin/env python3
"""Offline, fail-closed identity and rights checks for the local DOL fixture."""

import argparse
import contextlib
import errno
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tempfile
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import game_history
import game_inputs


ROOT = Path(__file__).resolve().parents[1]
TEMP_ROOT = Path(tempfile.gettempdir()).resolve(strict=True)
MANIFEST = "fixtures/game/dol-admission.json"
BLOCKED_PATH = "fixtures/methane/rights.json"
MAX_JSON_BYTES = 256 * 1024
MAX_FIXTURE_BYTES = 128 * 1024
SCHEMA = "gamecubicle.game-dol-admission.v1"
ROUTE_ID = "project-game-dol-baseline-v1"
ENTRY_ACTIONS = {
    "local_use": "allowed",
    "storage": "allowed",
    "modification": "not_required",
    "redistribution": "not_authorized",
}
POLICY = {
    "local_use": "Local validation, replay, and qualification in this workspace only.",
    "storage": "The exact listed fixture and evidence files may remain in this workspace.",
    "modification": "No source, ELF, DOL, or expected-result modification is required or performed by this DOL conversion or admission check.",
    "redistribution": "No permission is granted for redistribution or publication.",
    "fixture_boundary": "This record covers only the listed direct-entry fixture and its evidence. It does not grant or infer rights in the emulator/core or any unrelated fixture.",
    "claims": {
        "gx_or_efb": False,
        "third_party_compatibility": False,
        "hardware_qualification": False,
        "emulator_observation_used": False,
        "runtime_execution_performed": False,
    },
}
PINNED_ROWS = (
    ("fixtures/game-probe/start.s", "guest_startup_source", "project-authored-source", "4ce8d8a270bd01f100b4378fd022b86e146af9ab", "c5e1618aba37083aef1b55e2076b2bcd1e0aafa39719748327baf1e76e575e38", 312),
    ("fixtures/game-probe/guest.c", "guest_program_source", "project-authored-source", "4ce8d8a270bd01f100b4378fd022b86e146af9ab", "d899948e4f0df82e27e533dc7328375d86f1dbf2f3fbc919636f44cac4915ae8", 7313),
    ("fixtures/game-probe/link.ld", "guest_linker_script", "project-authored-source", "4ce8d8a270bd01f100b4378fd022b86e146af9ab", "b63b7a1893978ec8c792c6fff4ed221d7541e576d066b3a0ae7e08283412e8d7", 1557),
    ("fixtures/game-probe/form-rule.json", "static_form_rule", "project-authored-static-review-evidence", "082b59244ec6628c67c7c7595fe11f5a94e9280c9c", "f92293a4ffe3165a2667d1acf8c135f6374365ecfccd798577a469858bc71688", 6857),
    ("fixtures/game-probe/probe-report.json", "static_probe_report", "project-authored-static-review-evidence", "082b59244ec6628c67c7c7595fe11f5a94e9280c9c", "071f6d5646b5f70dcc86dd0b591c5815c81e091d1b3c4679b14da3d1fee55c18", 14576),
    ("tools/probe_game.py", "current_static_probe_verifier_source", "project-authored-source", "working-tree-extension-of-082b59244ec6628c67c7c7595fe11f5a94e9280c9c", "2266fe6257b1ecca6002f55ea7ae6944668548f27cdf3575429ea56df2fc51a4", 69712),
    ("fixtures/game/recipe.json", "original_compiler_recipe", "already-admitted-candidate-recipe", "7d27262147091f557af1b5ffe0251c7b0004a0b2", "7fa39c9f119a08b69fba23e97b44e36e1cb2572fbfedb6cded42298133acd713", 3999),
    ("fixtures/game/fixture.elf", "already-admitted_guest_elf", "already-admitted-compiler-output", "4ce8d8a270bd01f100b4378fd022b86e146af9ab", "9322f395666c1aff24fd88eda1585c44d7deb7d12c70fc23931c00f648061bb6", 2488),
    ("fixtures/game/admission.json", "original_guest_admission_ledger", "prior-local-admission-record", "082b59244ec6628c67c7c7595fe11f5a94e9280c9c", "8b1d61c079d0b5b37bbc81e11de43ea3e54e26bcc880c542a475a2059b2183ae", 46926),
    ("tools/build_game_dol.py", "standard_library_dol_converter_source", "project-authored-converter", "5b6894725cb24f30c8d0859989a8ffe592c3fe70", "68b32eeb91e20f5cc009a6d445d563caa354d11196c82a422031957928f68aed", 41935),
    ("fixtures/game/fixture.dol", "exact_local_dol_output", "existing_output_from_project_authored_converter", "3964fe27004df7621688d8fb155bfb20c721c052", "25c0a73d7db0ce7d56746d9474937240ac07cad25dab9e4a32312b013caaaf4e", 1812),
    ("fixtures/game/dol-recipe.json", "dol_conversion_recipe", "project-authored-conversion-record", "5b6894725cb24f30c8d0859989a8ffe592c3fe70", "7c21defb85ce5641712a3f7de4fcf8a52fc6381bd89eaa623059948823849b02", 3407),
    ("fixtures/game/dol-map.json", "static_dol_map", "project-authored-static-map", "3964fe27004df7621688d8fb155bfb20c721c052", "2ba1a7914c0e6bdcc8220766ba194f53fc0b85e5d71d65f85662baa15334710e", 17082),
    ("tools/game_reference.py", "current_source_oracle_derivation_tool", "project-authored-route-extension", "5b6894725cb24f30c8d0859989a8ffe592c3fe70", "9d0193e623f91274cab9198beed2803fc597e6418233d24f38611b5fae93a55b", 55933),
    ("tools/game_inputs.py", "bounded_source_input_reader", "project-authored-source", "17887fc6acefb458d71b389618fa065f562b738b", "c6ba5d194fd68d667adab963d3f67e701d7527e3ce83cff32929ac3f445e283f", 9595),
    ("fixtures/game/dol-oracle.json", "dol_route_oracle_manifest", "project-authored-route-oracle-binding", "5b6894725cb24f30c8d0859989a8ffe592c3fe70", "67c73a4e6b79576d2978d0f4e4a67ffae906f275b13f3de8efeac44ec0b82c08", 3874),
    ("fixtures/game-oracle/contract.json", "source_game_contract", "project-authored-source-only-oracle", "17887fc6acefb458d71b389618fa065f562b738b", "932f6d31140cdb640c556c62a687dccbc83f5075f2efe6809698100716bd38c4", 3162),
    ("fixtures/game-oracle/tape.json", "literal_controller_tape", "project-authored-source-only-oracle", "17887fc6acefb458d71b389618fa065f562b738b", "cbc8f785c4d8a57082052164ff10e61ba523a421d36ef7b8110352306eb5faa9", 2395),
    ("fixtures/game-oracle/oracle.json", "independent_expected_observations", "source-only-expected-result", "17887fc6acefb458d71b389618fa065f562b738b", "5780e29d0e6cb29dbbfbaeaec126665049f42aff94fcbde1799eca4b5b54bb33", 75186),
    ("fixtures/game-oracle/freeze.json", "source-only-oracle-freeze", "project-authored-freeze", "eff28da3bf9247f4f931965d5b99accc48435098", "99ab82649f3a6bf48254462cf86c94e89b7527424ad435f5a838c4b80938188b", 1629),
)
PINNED_TOOLCHAIN = (
    ("zig_release_archive", "https://ziglang.org/download/0.17.1/zig-aarch64-macos-0.17.1.tar.xz", "75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d", 54001240),
    ("zig_release_signature", "https://ziglang.org/download/0.17.1/zig-aarch64-macos-0.17.1.tar.xz.minisig", "8eaca867f4bce4c3f0e6099bff55c814903e753705c94db5c44e595fc46a783b", 326),
    ("zig_compiler_member", "https://ziglang.org/download/0.17.1/zig-aarch64-macos-0.17.1.tar.xz#zig-aarch64-macos-0.17.1/zig", "bb6397b497438ce9e9d0d668fbfb42e777082f2b0af87ab06dec5ec928e19df5", 199178272),
)
BLOCKED_IDENTITY = ("b248e48dfa6165ae0e99b23d1f99d5da887a4f5a61bb8f75a5d69766d1c7fb76", 71866)


class AdmissionError(ValueError):
    """Stable refusal with the exact admission input or claim named."""


def need(condition, message):
    if not condition:
        raise AdmissionError(message)


@contextlib.contextmanager
def forbid_process_creation():
    """Fail closed if an offline admission mode tries to start another process."""
    def refuse(*_args, **_kwargs):
        raise AdmissionError("offline DOL admission forbids process creation")

    process_functions = {
        "system", "popen", "startfile", "fork", "forkpty",
        "spawnv", "spawnve", "spawnvp", "spawnvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe",
        "execv", "execve", "execvp", "execvpe", "execl", "execle", "execlp", "execlpe",
        "posix_spawn", "posix_spawnp",
    }
    with contextlib.ExitStack() as guards:
        guards.enter_context(mock.patch.object(subprocess, "Popen", refuse))
        for name in sorted(process_functions):
            if hasattr(os, name):
                guards.enter_context(mock.patch.object(os, name, refuse))
        yield


def _nofollow_flags(directory=False):
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    directory_flag = getattr(os, "O_DIRECTORY", 0)
    need(nofollow and directory_flag and hasattr(os, "O_NONBLOCK"),
         "safe no-follow file reads are unavailable")
    flags = os.O_RDONLY | nofollow
    if directory:
        flags |= directory_flag
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    return flags


def _path_parts(relative):
    path = PurePosixPath(relative)
    need(not path.is_absolute() and bool(path.parts), "path outside workspace: " + relative)
    need(all(part not in ("", ".", "..") for part in path.parts),
         "path outside workspace: " + relative)
    return path.parts


def _open_parent(root, relative):
    parts = _path_parts(relative)
    try:
        fd = os.open(str(root), _nofollow_flags(directory=True))
    except OSError as error:
        raise AdmissionError("cannot open workspace root for " + relative) from error
    try:
        for part in parts[:-1]:
            child = os.open(part, _nofollow_flags(directory=True), dir_fd=fd)
            os.close(fd)
            fd = child
        return fd, parts[-1]
    except OSError as error:
        os.close(fd)
        if error.errno in (errno.ELOOP, errno.ENOTDIR):
            raise AdmissionError("symlink or non-directory parent refused: " + relative) from error
        raise AdmissionError("cannot open parent for " + relative) from error


def read_regular(root, relative, cap):
    parent, name = _open_parent(root, relative)
    try:
        try:
            fd = os.open(name, _nofollow_flags() | os.O_NONBLOCK, dir_fd=parent)
        except OSError as error:
            if error.errno in (errno.ELOOP, errno.ENOTDIR):
                raise AdmissionError("symlink or non-regular input refused: " + relative) from error
            raise AdmissionError("cannot open input: " + relative) from error
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode), "input is not a regular file: " + relative)
            need(before.st_size <= cap, "input exceeds size bound: " + relative)
            chunks = []
            size = 0
            while True:
                part = os.read(fd, min(65536, cap + 1 - size))
                if not part:
                    break
                size += len(part)
                need(size <= cap, "input exceeds size bound: " + relative)
                chunks.append(part)
            after = os.fstat(fd)
            identity_before = (before.st_dev, before.st_ino, before.st_mode, before.st_size,
                               before.st_mtime_ns, before.st_ctime_ns)
            identity_after = (after.st_dev, after.st_ino, after.st_mode, after.st_size,
                              after.st_mtime_ns, after.st_ctime_ns)
            need(identity_before == identity_after and size == before.st_size,
                 "input changed during bounded read: " + relative)
            return b"".join(chunks)
        finally:
            os.close(fd)
    finally:
        os.close(parent)


def strict_json(data, name):
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate JSON field in " + name + ": " + key)
            result[key] = value
        return result

    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=object_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise AdmissionError("invalid JSON: " + name) from error


def _entry_expected():
    return {
        path: {
            "path": path,
            "role": role,
            "origin": {"kind": kind, "revision": revision},
            "sha256": digest,
            "size_bytes": size,
            "actions": ENTRY_ACTIONS,
        }
        for path, role, kind, revision, digest, size in PINNED_ROWS
    }


def _entries_by_path(document):
    entries = document.get("entries")
    need(type(entries) is list, "manifest entries must be an array")
    expected = _entry_expected()
    actual = {}
    for index, row in enumerate(entries):
        need(type(row) is dict and type(row.get("path")) is str,
             "entry %d is missing a path" % index)
        path = row["path"]
        need(path in expected, "out-of-roster entry: " + path)
        need(path not in actual, "duplicate entry: " + path)
        need(set(row) == set(expected[path]), "entry fields incomplete or unknown: " + path)
        need(row["actions"] == ENTRY_ACTIONS,
             "rights actions incomplete or unauthorized: " + path)
        need(row == expected[path], "pinned identity differs from approved roster: " + path)
        actual[path] = row
    missing = sorted(set(expected) - set(actual))
    need(not missing, "missing roster entry: " + missing[0] if missing else "")
    return actual


def _crosscheck_toolchain(manifest, recipe, source_admission):
    rows = manifest.get("authenticated_toolchain_provenance")
    need(type(rows) is list and len(rows) == len(PINNED_TOOLCHAIN),
         "toolchain provenance inventory incomplete")
    required_actions = {
        "local_use": "Historical authenticated input for the already-admitted ELF only; not used by this DOL conversion or checker.",
        "storage": "External provenance only; not stored under this worktree.",
        "modification": "Not applicable.",
        "redistribution": "No permission is granted by this record.",
    }
    for index, (role, locator, digest, size) in enumerate(PINNED_TOOLCHAIN):
        row = rows[index]
        need(type(row) is dict and set(row) == {"role", "locator", "sha256", "size_bytes", "actions"},
             "toolchain provenance fields incomplete: " + role)
        need(row == {"role": role, "locator": locator, "sha256": digest,
                     "size_bytes": size, "actions": required_actions},
             "toolchain provenance identity or rights changed: " + role)
    compiler = recipe.get("toolchain")
    need(type(compiler) is dict, "compiler recipe lacks authenticated toolchain identity")
    need((compiler.get("archive_sha256"), compiler.get("archive_size_bytes")) ==
         (PINNED_TOOLCHAIN[0][2], PINNED_TOOLCHAIN[0][3]), "compiler archive identity mismatch")
    need((compiler.get("signature_sha256"), compiler.get("signature_size_bytes")) ==
         (PINNED_TOOLCHAIN[1][2], PINNED_TOOLCHAIN[1][3]), "compiler signature identity mismatch")
    need((compiler.get("compiler_sha256"), compiler.get("compiler_size_bytes")) ==
         (PINNED_TOOLCHAIN[2][2], PINNED_TOOLCHAIN[2][3]), "compiler executable identity mismatch")
    rows = source_admission.get("entries")
    need(type(rows) is list, "prior admission lacks toolchain entries")
    by_role = {row.get("role"): row for row in rows if type(row) is dict}
    for role, _, digest, size in (
        ("authenticated_compiler_archive", "", PINNED_TOOLCHAIN[0][2], PINNED_TOOLCHAIN[0][3]),
        ("authenticated_detached_signature", "", PINNED_TOOLCHAIN[1][2], PINNED_TOOLCHAIN[1][3]),
        ("authenticated_compiler_executable", "", PINNED_TOOLCHAIN[2][2], PINNED_TOOLCHAIN[2][3]),
    ):
        source = by_role.get(role)
        need(type(source) is dict and source.get("sha256") == digest and
             source.get("size_bytes") == size,
             "prior admission toolchain identity mismatch: " + role)


def _crosscheck_route(root, document, entries):
    def read_doc(path):
        cap = MAX_JSON_BYTES if path in ("fixtures/game/admission.json", BLOCKED_PATH) else MAX_FIXTURE_BYTES
        return strict_json(read_regular(root, path, cap), path)

    recipe = read_doc("fixtures/game/recipe.json")
    old_admission = read_doc("fixtures/game/admission.json")
    dol_recipe = read_doc("fixtures/game/dol-recipe.json")
    dol_map = read_doc("fixtures/game/dol-map.json")
    dol_oracle = read_doc("fixtures/game/dol-oracle.json")
    freeze = read_doc("fixtures/game-oracle/freeze.json")

    by_path = entries
    expected_source_rows = {row[0]: {"locator": row[0], "sha256": row[4], "size_bytes": row[5]}
                            for row in PINNED_ROWS if row[0] in {
                                "fixtures/game-probe/start.s", "fixtures/game-probe/guest.c",
                                "fixtures/game-probe/link.ld"}}
    recipe_sources = recipe.get("sources")
    need(type(recipe_sources) is list, "compiler recipe source inventory missing")
    actual_source_rows = {row.get("locator"): {"locator": row.get("locator"), "sha256": row.get("sha256"),
                                               "size_bytes": row.get("size_bytes")}
                          for row in recipe_sources if type(row) is dict}
    need(actual_source_rows == expected_source_rows and len(recipe_sources) == 3,
         "compiler recipe source identities differ from admission")
    elf = by_path["fixtures/game/fixture.elf"]
    need(recipe.get("static_candidate") == {"entry": 0x80003100, "section_count": 7,
                                             "sha256": elf["sha256"], "size_bytes": elf["size_bytes"]},
         "compiler recipe ELF identity differs from admission")
    need(recipe.get("profile") == "homebrew-audio-1" and
         recipe.get("entry_route") == "synthetic direct-entry; no IPL, firmware, disc, DOL, or ELF loader",
         "compiler recipe scope changed")
    need(recipe.get("toolchain", {}).get("host_system_compiler_fallback") is False,
         "compiler recipe permits an unpinned fallback")
    _crosscheck_toolchain(document, recipe, old_admission)

    dol = by_path["fixtures/game/fixture.dol"]
    dol_recipe_row = by_path["fixtures/game/dol-recipe.json"]
    map_row = by_path["fixtures/game/dol-map.json"]
    recipe_file = by_path["fixtures/game/recipe.json"]
    need(dol_recipe.get("schema") == "gamecubicle.game-dol-recipe.v1", "DOL recipe schema changed")
    need(dol_recipe.get("converter") == {
        "implementation": "Python standard library only", "path": "tools/build_game_dol.py",
        "sha256": by_path["tools/build_game_dol.py"]["sha256"], "version": "1"},
        "DOL converter identity changed")
    need(dol_recipe.get("input") == {
        "admission_sha256": by_path["fixtures/game/admission.json"]["sha256"],
        "path": "fixtures/game/fixture.elf", "sha256": elf["sha256"], "size_bytes": elf["size_bytes"]},
        "DOL converter input identity changed")
    need(dol_recipe.get("output") == {
        "local_use": "local validation/replay/qualification in this workspace",
        "path": "fixtures/game/fixture.dol", "redistribution": "not authorized; no permission is granted by this admission",
        "sha256": dol["sha256"], "size_bytes": dol["size_bytes"]},
        "DOL converter output identity or rights changed")
    source_recipe = dol_recipe.get("source_recipe")
    need(source_recipe == {"path": "fixtures/game/recipe.json", "profile": "homebrew-audio-1",
                           "sha256": recipe_file["sha256"],
                           "source_revision": "working-tree-extension-of-151871b68dedc12340b3d255cc95bec4682833ac"},
         "DOL recipe source recipe link changed")
    lineage = dol_recipe.get("producer_lineage", {})
    need(lineage.get("compiler_execution_for_conversion") is False and
         lineage.get("toolchain_execution_for_conversion") is False and
         lineage.get("runtime") == "none" and lineage.get("linked_libraries") == [],
         "DOL conversion claims compiler or runtime execution")
    need(dol_map.get("schema") == "gamecubicle.game-dol-map.v1" and
         dol_map.get("dol_sha256") == dol["sha256"] and dol_map.get("dol_size_bytes") == dol["size_bytes"] and
         dol_map.get("input_sha256") == elf["sha256"], "DOL map input/output identity mismatch")
    need(dol_map.get("fixture_scope") == {
        "local_only": True, "project_authored_guest": True,
        "publication_or_redistribution_authorized": False,
        "third_party_compatibility": False}, "DOL map scope or rights changed")
    need(dol_map.get("equivalence", {}).get("runtime_execution_performed") is False,
         "DOL map claims runtime execution")
    need(dol_map.get("static_first_contact_services", {}).get("gx_or_efb_claim") is False and
         dol_map.get("static_first_contact_services", {}).get("runtime_and_link_boundary", {}).get("hardware_accuracy_claim") is False,
         "DOL map claims GX/EFB or hardware qualification")
    linker = dol_map["static_first_contact_services"]["runtime_and_link_boundary"]
    need(linker.get("startup") == "fixtures/game-probe/start.s" and
         linker.get("linker_script") == "fixtures/game-probe/link.ld" and
         linker.get("linker_script_sha256") == by_path["fixtures/game-probe/link.ld"]["sha256"],
         "static service map source links changed")
    for service in dol_map["static_first_contact_services"].get("services", []):
        source = service.get("source_evidence", {})
        source_path = source.get("path")
        need(source_path in ("fixtures/game-probe/start.s", "fixtures/game-probe/guest.c") and
             source.get("sha256") == by_path[source_path]["sha256"],
             "static service source digest changed")

    need(dol_oracle.get("schema") == "gamecubicle.game-dol-oracle.v1", "DOL oracle schema changed")
    need(dol_oracle.get("route", {}).get("id") == ROUTE_ID and
         dol_oracle.get("route", {}).get("content_kind") == "DOL" and
         dol_oracle.get("route", {}).get("emulator_observation_used") is False and
         dol_oracle.get("route", {}).get("entry") == "0x80003100", "DOL oracle route changed")
    need(dol_oracle.get("renderer_claim") == {
        "gx_or_efb_exercised": False, "hardware_qualification": False,
        "path": "project software renderer writes directly to guest XFB memory",
        "third_party_compatibility": False}, "DOL oracle claims changed")
    oracle_artifacts = dol_oracle.get("artifacts", {})
    for key, path in (("admission", "fixtures/game/admission.json"), ("dol", "fixtures/game/fixture.dol"),
                      ("elf", "fixtures/game/fixture.elf"), ("map", "fixtures/game/dol-map.json"),
                      ("recipe", "fixtures/game/dol-recipe.json")):
        row = by_path[path]
        need(oracle_artifacts.get(key) == {"path": path, "sha256": row["sha256"], "size_bytes": row["size_bytes"]},
             "DOL oracle artifact link changed: " + key)
    oracle_inputs = dol_oracle.get("source_ancestry", {}).get("inputs", {})
    for key, path in (("contract", "fixtures/game-oracle/contract.json"),
                      ("expected_observations", "fixtures/game-oracle/oracle.json"),
                      ("input_reader", "tools/game_inputs.py"),
                      ("input_tape", "fixtures/game-oracle/tape.json"),
                      ("reference_tool", "tools/game_reference.py"),
                      ("source_freeze", "fixtures/game-oracle/freeze.json")):
        row = by_path[path]
        need(oracle_inputs.get(key) == {"path": path, "sha256": row["sha256"], "size_bytes": row["size_bytes"]},
             "DOL oracle source link changed: " + key)
    need(dol_oracle.get("rights") == {
        "local_use": "local validation/replay/qualification in this workspace",
        "publication_or_redistribution_authorized": False}, "DOL oracle rights changed")
    historical = dol_oracle["source_ancestry"]["historical_frozen_derivation"]
    need(historical == {
        "freeze_manifest": "fixtures/game-oracle/freeze.json", "path": "tools/game_reference.py",
        "sha256": "ebdcbb9c17e25e0727c7ca3c4a83c285c847b2a91e0d16f539881a3540f57617",
        "size_bytes": 41711, "source_commit": "eff28da3bf9247f4f931965d5b99accc48435098"},
        "historical frozen oracle ancestry changed")
    freeze_inputs = freeze.get("inputs")
    need(type(freeze_inputs) is list, "source freeze input list missing")
    expected_freeze = {
        "fixtures/game-oracle/contract.json": ("source_game_contract", by_path["fixtures/game-oracle/contract.json"]),
        "fixtures/game-oracle/tape.json": ("literal_port0_input_tape", by_path["fixtures/game-oracle/tape.json"]),
        "fixtures/game-oracle/oracle.json": ("independent_expected_observations", by_path["fixtures/game-oracle/oracle.json"]),
        "tools/game_inputs.py": ("bounded_input_and_canonicalization", by_path["tools/game_inputs.py"]),
    }
    actual_freeze = {row.get("path"): row for row in freeze_inputs if type(row) is dict}
    for path, (role, entry) in expected_freeze.items():
        frozen = actual_freeze.get(path)
        need(type(frozen) is dict and frozen.get("role") == role and frozen.get("sha256") == entry["sha256"] and
             frozen.get("size_bytes") == entry["size_bytes"], "source freeze link changed: " + path)
    historical_frozen_tool = actual_freeze.get("tools/game_reference.py")
    need(type(historical_frozen_tool) is dict and
         historical_frozen_tool.get("sha256") == historical["sha256"] and
         historical_frozen_tool.get("size_bytes") == historical["size_bytes"],
         "historical source freeze tool identity changed")
    need(freeze.get("source_ancestry", {}).get("base_commit") == "17887fc6acefb458d71b389618fa065f562b738b" and
         freeze.get("source_ancestry", {}).get("producer_lineage") == "none; source freeze predates guest production",
         "source freeze ancestry changed")

    blocked = document.get("separate_blocked_disposition")
    need(type(blocked) is dict and set(blocked) == {
        "id", "path", "sha256", "size_bytes", "state", "local_use", "storage", "modification",
        "redistribution", "evidence_blocker"}, "separate blocked disposition is incomplete")
    need(blocked == {
        "id": "producer:image", "path": BLOCKED_PATH, "sha256": BLOCKED_IDENTITY[0],
        "size_bytes": BLOCKED_IDENTITY[1], "state": "blocked", "local_use": "unresolved",
        "storage": "unresolved", "modification": "unused", "redistribution": "deferred",
        "evidence_blocker": "image_contents"}, "Super Methane image blocker changed")
    blocked_data = read_regular(root, BLOCKED_PATH, MAX_JSON_BYTES)
    need((len(blocked_data), hashlib.sha256(blocked_data).hexdigest()) ==
         (BLOCKED_IDENTITY[1], BLOCKED_IDENTITY[0]), "separate blocked rights ledger changed")
    methane = strict_json(blocked_data, BLOCKED_PATH)
    evidence = methane.get("evidence", {}).get("image_contents", {})
    methane_image = next((row for row in methane.get("inputs", [])
                          if type(row) is dict and row.get("id") == "producer:image"), None)
    need(evidence.get("state") == "unresolved" and type(methane_image) is dict and
         methane_image.get("dispositions", {}).get("local_use") == "unresolved" and
         methane_image.get("dispositions", {}).get("storage") == "unresolved",
         "Super Methane image no longer has its separate unresolved blocker")


def check(root=ROOT):
    root = Path(root)
    raw = read_regular(root, MANIFEST, MAX_JSON_BYTES)
    document = strict_json(raw, MANIFEST)
    need(type(document) is dict and set(document) == {
        "schema", "version", "route_id", "scope", "entries", "authenticated_toolchain_provenance",
        "separate_blocked_disposition"}, "manifest fields incomplete or unknown")
    need(document.get("schema") == SCHEMA and document.get("version") == 1 and
         document.get("route_id") == ROUTE_ID, "manifest schema or route identity changed")
    need(document.get("scope") == POLICY, "manifest policy or claims changed")
    entries = _entries_by_path(document)
    try:
        history = game_history.load(root)
    except game_inputs.InputError as exc:
        raise AdmissionError(str(exc)) from exc
    for path, role, kind, revision, digest, size in PINNED_ROWS:
        historical = game_history.lookup(history, MANIFEST, role, path)
        if historical is None:
            data = read_regular(root, path, MAX_FIXTURE_BYTES)
            actual = (len(data), hashlib.sha256(data).hexdigest())
        else:
            actual = (historical["size_bytes"], historical["sha256"])
        need(actual == (size, digest), "pinned file size or SHA-256 mismatch: " + path)
    _crosscheck_route(root, document, entries)
    return len(entries)


def _copy_fixture_tree(destination):
    paths = [row[0] for row in PINNED_ROWS]
    paths.extend((BLOCKED_PATH, MANIFEST, game_history.LEDGER))
    for path in paths:
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(read_regular(ROOT, path, MAX_FIXTURE_BYTES))


def _rewrite_manifest(root, change):
    path = root / MANIFEST
    document = json.loads(path.read_text(encoding="utf-8"))
    change(document)
    path.write_text(json.dumps(document, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _expect_refusal(label, root, expected):
    try:
        check(root)
    except (AdmissionError, OSError) as error:
        need(expected in str(error), label + " refused for the wrong reason: " + str(error))
        return
    raise AdmissionError(label + " unexpectedly passed")


def self_test():
    count = check(ROOT)
    cases = 1
    launches = []

    def unexpected_process_start(*_args, **_kwargs):
        launches.append(True)
        raise AssertionError("process guard reached the process-start implementation")

    with mock.patch.object(subprocess, "Popen", unexpected_process_start):
        try:
            with forbid_process_creation():
                subprocess.Popen(["compiler-that-must-not-run"])
        except AdmissionError as error:
            need("forbids process creation" in str(error), "process guard refused for the wrong reason")
        else:
            raise AdmissionError("process guard negative control unexpectedly passed")
    need(not launches, "process guard refused only after reaching process creation")
    cases += 1
    with tempfile.TemporaryDirectory(prefix="gamecubicle-dol-admission-", dir=TEMP_ROOT) as directory:
        root = Path(directory)
        _copy_fixture_tree(root)
        need(check(root) == count, "copied admission self-test failed")
        cases += 1
        _rewrite_manifest(root, lambda doc: doc["entries"][0]["actions"].update(redistribution="allowed"))
        _expect_refusal("redistribution authorization control", root, "rights actions")
        cases += 1
    print("DOL_ADMISSION_SELFTEST_PASS cases=%d entries=%d" % (cases, count))


def offline_suite():
    count = check(ROOT)
    controls = []

    def run_control(label, mutate, expected):
        with tempfile.TemporaryDirectory(prefix="gamecubicle-dol-admission-", dir=TEMP_ROOT) as directory:
            root = Path(directory)
            _copy_fixture_tree(root)
            mutate(root)
            _expect_refusal(label, root, expected)
        controls.append(label)

    def missing_entry(root):
        (root / "fixtures/game/fixture.dol").unlink()

    def changed_file(root):
        path = root / "fixtures/game/fixture.dol"
        path.write_bytes(path.read_bytes() + b"x")

    with tempfile.TemporaryDirectory(prefix="gamecubicle-dol-history-", dir=TEMP_ROOT) as directory:
        root = Path(directory)
        _copy_fixture_tree(root)
        source = root / "tools/game_reference.py"
        source.write_bytes(source.read_bytes() + b"\n# later verifier revision\n")
        need(check(root) == count, "evolving reference invalidated the historical DOL admission")

    def unknown_entry(root):
        _rewrite_manifest(root, lambda doc: doc["entries"].append({"path": "fixtures/unknown.bin"}))

    def duplicate_entry(root):
        _rewrite_manifest(root, lambda doc: doc["entries"].append(dict(doc["entries"][0])))

    def out_of_roster(root):
        _rewrite_manifest(root, lambda doc: doc["entries"][0].update(path="fixtures/outside.bin"))

    def incomplete_rights(root):
        _rewrite_manifest(root, lambda doc: doc["entries"][0]["actions"].pop("storage"))

    def authorize_redistribution(root):
        _rewrite_manifest(root, lambda doc: doc["entries"][0]["actions"].update(redistribution="allowed"))

    def changed_pin(root):
        _rewrite_manifest(root, lambda doc: doc["entries"][0].update(sha256="0" * 64))

    def changed_size(root):
        _rewrite_manifest(root, lambda doc: doc["entries"][0].update(size_bytes=313))

    def final_symlink(root):
        path = root / "fixtures/game/fixture.dol"
        path.unlink()
        path.symlink_to(root / "fixtures/game/recipe.json")

    def parent_symlink(root):
        parent = root / "fixtures/game-probe"
        saved = root / "fixtures/game-probe.saved"
        parent.rename(saved)
        parent.symlink_to(root / "fixtures/game")

    def fifo_file(root):
        path = root / "fixtures/game/fixture.dol"
        path.unlink()
        os.mkfifo(path)

    run_control("missing file", missing_entry, "fixtures/game/fixture.dol")
    run_control("changed file", changed_file, "pinned file size or SHA-256 mismatch: fixtures/game/fixture.dol")
    run_control("unknown entry", unknown_entry, "out-of-roster entry: fixtures/unknown.bin")
    run_control("duplicate entry", duplicate_entry, "duplicate entry: fixtures/game-probe/start.s")
    run_control("out-of-roster path", out_of_roster, "out-of-roster entry: fixtures/outside.bin")
    run_control("incomplete rights", incomplete_rights, "rights actions incomplete or unauthorized")
    run_control("redistribution mutation", authorize_redistribution, "rights actions incomplete or unauthorized")
    run_control("digest mutation", changed_pin, "pinned identity differs from approved roster")
    run_control("size mutation", changed_size, "pinned identity differs from approved roster")
    run_control("final symlink", final_symlink, "symlink or non-regular input refused: fixtures/game/fixture.dol")
    run_control("parent symlink", parent_symlink, "symlink or non-directory parent refused: fixtures/game-probe/start.s")
    run_control("fifo input", fifo_file, "input is not a regular file: fixtures/game/fixture.dol")
    print("DOL_ADMISSION_OFFLINE_SUITE_PASS controls=%d entries=%d" % (len(controls), count))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="verify the exact local-only admission")
    group.add_argument("--self-test", action="store_true", help="run focused admission controls")
    group.add_argument("--offline-suite", action="store_true", help="run complete offline mutation controls")
    args = parser.parse_args()
    with forbid_process_creation():
        if args.self_test:
            self_test()
        elif args.offline_suite:
            offline_suite()
        else:
            count = check(ROOT)
            print("DOL_ADMISSION_PASS entries=%d mode=offline" % count)


if __name__ == "__main__":
    try:
        main()
    except (AdmissionError, OSError) as error:
        print("DOL_ADMISSION_FAIL: " + str(error), file=__import__("sys").stderr)
        raise SystemExit(1)
