#!/usr/bin/env python3
"""Admit and verify the original GameCubicle replay fixture.

--candidate and --replay are explicit authenticated compiler routes. --check,
--self-test, and --offline-suite read only; no mode executes the game guest.
"""

from __future__ import annotations

import argparse
import builtins
import contextlib
import hashlib
import io
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).absolute().parent))
import build_surface
import game_history
import game_inputs
import producer
import producer_bounded

# Bind the authenticated producer's child runner and acquisition publication path.
producer_bounded.bind()


ROOT = Path(__file__).absolute().parent.parent
FIXTURE = Path("fixtures/game-probe")
SOURCE_CAPS = {"guest.c": 64 * 1024, "start.s": 16 * 1024, "link.ld": 16 * 1024}
ARCHIVE_CAP = producer.real_pins()["size"]
ELF_CAP = 1024 * 1024
ADMITTED_ELF_CAP = 256 * 1024
SIDECAR_CAP = producer.SIDECAR_CAP
OUTPUT_NAMES = ("probe.elf", "build-evidence.json")
GAME_FIXTURE = "fixtures/game"
ORACLE_FIXTURE = "fixtures/game-oracle"
PROBE_FIXTURE = "fixtures/game-probe"
FIXTURE_INVENTORIES = {
    GAME_FIXTURE: ("admission.json", "dol-admission.json", "dol-map.json", "dol-oracle.json",
                   "dol-recipe.json", "fixture.dol", "fixture.elf", "recipe.json"),
    ORACLE_FIXTURE: ("contract.json", "freeze.json", "oracle.json", "tape.json"),
    PROBE_FIXTURE: ("form-rule.json", "guest.c", "link.ld", "probe-report.json", "probe.elf", "start.s"),
}
ADMISSION_SCHEMA = "gamecubicle.game-admission.v1"
RECIPE_SCHEMA = "gamecubicle.game-admission.recipe.v1"
FREEZE_SHA256 = "99ab82649f3a6bf48254462cf86c94e89b7527424ad435f5a838c4b80938188b"
FREEZE_ANCESTOR = "17887fc6acefb458d71b389618fa065f562b738b"
BASE_SNAPSHOT = "151871b68dedc12340b3d255cc95bec4682833ac"
CANDIDATE_COMMIT = "4ce8d8a270bd01f100b4378fd022b86e146af9ab"
FIXTURE_SHA256 = "9322f395666c1aff24fd88eda1585c44d7deb7d12c70fc23931c00f648061bb6"
FIXTURE_SIZE = 2488
COMPILER_SIZE = 199178272
CONTROL_INVENTORY = (
    "baseline_without_archive_or_compiler", "missing_record", "missing_file", "malformed_record",
    "duplicate_json_key", "changed_fixture_bytes", "reordered_roles", "adjacent_role_substitution",
    "symlink_parent", "symlink_leaf", "directory_input", "fifo_input", "socket_device_like_input",
    "empty_record", "oversized_record", "oversized_elf", "unknown_role",
    "wrong_positive_identity", "relative_path_traversal", "absolute_admitted_path",
    "extra_fixture_entry", "historical_role_substitution", "historical_digest_substitution",
    "evolving_historical_source", "live_tape_mutation", "git_sha1_object_id", "git_sha256_object_id",
    "external_reader_cap", "external_parent_symlink", "external_leaf_symlink",
    "private_directory_parent_symlink", "private_directory_positive", "output_directory_identity",
    "output_interrupted_write_rollback", "output_replacement_preserved",
    "second_publish_failure_rolls_back_first", "unowned_final_is_preserved",
    "destination_parent_symlink_refused", "destination_leaf_symlink_refused",
    "destination_traversal_refused", "destination_inside_repository_refused", "replaced_final_refused",
    "bounded_acquisition_offline_roundtrip", "destination_identity_replacement_refused",
)
PINNED_AUTH_RECEIPT = {
    "key_id": "863aad8d55e700d9",
    "sha256": "75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d",
    "signed_file": "zig-aarch64-macos-0.17.1.tar.xz",
    "size": 54001240,
    "trusted_timestamp": 1793729246,
}
PINNED_SIDECAR_SHA256 = "8eaca867f4bce4c3f0e6099bff55c814903e753705c94db5c44e595fc46a783b"
PRODUCER_SOURCE_SHA256 = "5ef34ad2d665d521fbeaede3ef8b61f7b2cb3fa315f17e9150f1c9ab9ddc204b"


class BuildError(ValueError):
    """Stable refusal for unsafe producer inputs or failed static production."""


def _need(ok, reason):
    if not ok:
        raise BuildError(reason)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(value):
    return game_inputs.canonical_json(value)


def _argv():
    """Pin the established freestanding flags and this route's exact input order."""
    result = list(build_surface.FLAGS)
    replacements = {"surface.elf": "probe.elf", "surface.c": "guest.c"}
    result = [replacements.get(value, value) for value in result]
    _need(result[-3:] == ["probe.elf", "start.s", "guest.c"], "producer recipe source order")
    return result


def recipe_metadata():
    """Return the exact recipe document and its stable canonical fingerprint."""
    recipe = {"schema": "gamecubicle.game-probe.recipe.v1", "argv": _argv(),
              "source_order": ["start.s", "guest.c"], "sources": SOURCE_CAPS,
              "libraries": [], "runtime": "none", "target": "powerpc-freestanding",
              "cpu": "750", "environment": {"PATH": "/usr/bin:/bin", "LC_ALL": "C",
              "ZIG_GLOBAL_CACHE_DIR": "private/global", "ZIG_LOCAL_CACHE_DIR": "private/local"},
              "timeout_seconds": 30, "tool_output_cap_bytes": producer.TOOL_OUTPUT_LIMIT,
              "elf_cap_bytes": ELF_CAP}
    return recipe, _sha(_canonical(recipe))


def _absolute_input_path(path):
    candidate = Path(os.fspath(path))
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    _need(".." not in candidate.parts, "producer input path traversal")
    return candidate


def _private_temp_root():
    """Resolve a trusted system temp root before creating internal scratch."""
    for candidate in (Path("/tmp"), Path(tempfile.gettempdir())):
        try:
            root = candidate.resolve(strict=True)
        except OSError:
            continue
        if root.is_dir() and os.access(root, os.W_OK | os.X_OK) and producer.below_root(root, ROOT) is None:
            return root
    raise BuildError("private producer temporary root is unavailable")


def _open_directory_chain(path):
    """Open every absolute directory component with no-follow semantics."""
    absolute = _absolute_input_path(path)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    directory = getattr(os, "O_DIRECTORY", 0)
    _need(nofollow and directory, "safe producer directory opens unavailable")
    flags = os.O_RDONLY | directory | nofollow | getattr(os, "O_CLOEXEC", 0)
    descriptor = -1
    try:
        descriptor = os.open(os.path.sep, flags)
        for component in absolute.parts[1:]:
            next_descriptor = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = next_descriptor
        return absolute, descriptor
    except OSError as exc:
        if descriptor >= 0:
            os.close(descriptor)
        raise BuildError("producer path ancestor is linked, missing, or unreadable") from exc


def _read_external(path, cap):
    """Read a regular file through no-follow directory descriptors and reject races."""
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NONBLOCK", 0)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    _need(nofollow and getattr(os, "O_NONBLOCK", 0), "safe producer file opens unavailable")
    descriptor = -1
    parent_descriptor = -1
    try:
        absolute = _absolute_input_path(path)
        _need(len(absolute.parts) > 1, "producer input path has no file name")
        _parent, parent_descriptor = _open_directory_chain(absolute.parent)
        descriptor = os.open(absolute.name, flags | nofollow, dir_fd=parent_descriptor)
        before = os.fstat(descriptor)
        _need(stat.S_ISREG(before.st_mode), "producer input is not a regular file")
        _need(before.st_size <= cap, "producer input exceeds size cap")
        data = bytearray()
        while len(data) <= cap:
            chunk = os.read(descriptor, min(1 << 20, cap + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        _need(len(data) <= cap, "producer input exceeds size cap")
        after = os.fstat(descriptor)
        identity = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_size,
                                  value.st_mtime_ns, value.st_ctime_ns)
        _need(identity(before) == identity(after) and len(data) == before.st_size,
              "producer input changed while read")
        return bytes(data)
    except BuildError:
        raise
    except OSError as exc:
        raise BuildError("producer input is missing, linked, or unreadable") from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if parent_descriptor >= 0:
            os.close(parent_descriptor)


def _open_private_directory(path, *, must_be_empty, expected_identity=None):
    absolute = _absolute_input_path(path)
    _need(producer.below_root(absolute, ROOT) is None, "private producer paths must be outside checkout")
    descriptor = -1
    try:
        _absolute, descriptor = _open_directory_chain(absolute)
        info = os.fstat(descriptor)
        _need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and (info.st_mode & 0o077) == 0,
              "private producer directory permissions")
        identity = (info.st_dev, info.st_ino)
        _need(expected_identity is None or identity == expected_identity,
              "private producer directory identity changed")
        if must_be_empty:
            _need(not os.listdir(descriptor), "candidate output directory must be empty")
        return absolute, descriptor
    except BuildError:
        if descriptor >= 0:
            os.close(descriptor)
        raise
    except OSError as exc:
        if descriptor >= 0:
            os.close(descriptor)
        raise BuildError("private producer directory is unavailable") from exc


def _private_directory(path, *, must_be_empty, return_identity=False):
    absolute, descriptor = _open_private_directory(path, must_be_empty=must_be_empty)
    try:
        info = os.fstat(descriptor)
        identity = (info.st_dev, info.st_ino)
    finally:
        os.close(descriptor)
    return (absolute, identity) if return_identity else absolute


def _archive_controls(data):
    """Supplement producer.extract_toolchain's safe-member checks with duplicate rejection."""
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as archive:
            members = archive.getmembers()
    except (OSError, EOFError, tarfile.TarError, lzma.LZMAError) as exc:
        raise BuildError("producer archive format") from exc
    _need(len(members) <= producer.MEMBER_LIMIT, "producer archive member limit")
    total = 0
    seen = set()
    for member in members:
        path = PurePosixPath(member.name)
        _need(not path.is_absolute() and ".." not in path.parts and path.parts and
              all(part not in ("", ".") for part in path.parts), "unsafe producer archive path")
        canonical = path.as_posix().rstrip("/")
        _need(canonical not in seen, "duplicate producer archive member")
        seen.add(canonical)
        _need(member.isfile() or member.isdir(), "unsafe producer archive member type")
        if member.isfile():
            _need(member.size >= 0, "producer archive member size")
            total += member.size
            _need(total <= producer.TOTAL_LIMIT, "producer archive expanded size limit")


def _write_exclusive(directory_descriptor, name, data, created, open_files):
    descriptor = -1
    identity = None
    try:
        descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                             getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
                             0o600, dir_fd=directory_descriptor)
        info = os.fstat(descriptor)
        identity = (info.st_dev, info.st_ino)
        created[name] = identity
        open_files[name] = descriptor
        with os.fdopen(descriptor, "wb", closefd=False) as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        opened = os.fstat(descriptor)
        current = os.stat(name, dir_fd=directory_descriptor, follow_symlinks=False)
        _need(stat.S_ISREG(opened.st_mode) and stat.S_ISREG(current.st_mode) and
              (opened.st_dev, opened.st_ino) == identity and (current.st_dev, current.st_ino) == identity,
              "candidate output file identity changed")
        return identity
    except BaseException as exc:
        if name not in open_files and descriptor >= 0:
            if identity is None:
                try:
                    info = os.fstat(descriptor)
                    identity = (info.st_dev, info.st_ino)
                except OSError:
                    pass
            if identity is not None:
                _unlink_owned(directory_descriptor, name, identity)
            try:
                os.close(descriptor)
            except OSError:
                pass
        if isinstance(exc, OSError):
            raise BuildError("candidate publication failed") from exc
        raise


def _unlink_owned(directory_descriptor, name, identity):
    try:
        current = os.stat(name, dir_fd=directory_descriptor, follow_symlinks=False)
        if stat.S_ISREG(current.st_mode) and (current.st_dev, current.st_ino) == identity:
            os.unlink(name, dir_fd=directory_descriptor)
    except OSError:
        pass


def build_candidate(producer_dir, out_dir=None):
    """Authenticate, compile once, and publish only a statically accepted candidate."""
    _need(out_dir is not None, "candidate output directory is required")
    producer_path = _private_directory(producer_dir, must_be_empty=False)
    pins = producer.real_pins()
    _need({item.name for item in producer_path.iterdir()} ==
          {pins["name"], pins["name"] + ".minisig"}, "producer input directory contents")
    archive_path = producer_path / pins["name"]
    sidecar_path = producer_path / (pins["name"] + ".minisig")
    archive = _read_external(archive_path, ARCHIVE_CAP)
    sidecar = _read_external(sidecar_path, SIDECAR_CAP)
    openssl = producer.resolve_openssl()
    auth = producer.verify(archive, sidecar, pins["key"], pins["name"], pins["size"],
                           pins["sha256"], openssl)
    _archive_controls(archive)

    output, output_identity = _private_directory(out_dir, must_be_empty=True, return_identity=True)
    import game_reference
    import probe_game
    game_reference.check()

    sources = {}
    for name, cap in SOURCE_CAPS.items():
        relative = (FIXTURE / name).as_posix()
        try:
            sources[name] = game_inputs.read_regular(relative, cap)
        except game_inputs.InputError as exc:
            raise BuildError("source input: " + str(exc)) from exc
    try:
        probe_game._validate_guest_source(sources["guest.c"])
    except probe_game.ProbeError as exc:
        raise BuildError("game source contract refusal: " + str(exc)) from exc
    argv = _argv()
    recipe, recipe_fingerprint = recipe_metadata()
    _need(argv == recipe["argv"], "producer recipe argv drift")

    candidate_data = None
    with tempfile.TemporaryDirectory(prefix="gamecubicle-26-02-build-", dir=_private_temp_root()) as work_name:
        work = Path(work_name)
        (work / "toolchain").mkdir(mode=0o700)
        (work / "source").mkdir(mode=0o700)
        build = work / "source"
        for name, raw in sources.items():
            (build / name).write_bytes(raw)
        try:
            zig, env = producer.extract_toolchain(archive, work / "toolchain",
                                                  pins["compiler_sha"], check_version=False)
            compiler_size = os.stat(zig, follow_symlinks=False).st_size
            _need(compiler_size == COMPILER_SIZE, "compiler executable size")
            version_code, version = producer.run_tool([zig, "version"], build, env, timeout=30)
            _need(version_code == 0 and version.strip() == build_surface.TOOLCHAIN["release"],
                  "compiler version")
            code, output_text = producer.run_tool([zig, *argv], build, env, timeout=30)
        except (ValueError, OSError, TimeoutError, subprocess.TimeoutExpired) as exc:
            raise BuildError("authenticated compiler setup or invocation failed: " + str(exc)) from exc
        if code != 0:
            safe_text = output_text.replace(str(work), "<private>")[:producer.TOOL_OUTPUT_LIMIT]
            raise BuildError("compiler rejected source: " + safe_text.strip())
        try:
            candidate_data = _read_external(build / "probe.elf", ELF_CAP)
        except BuildError as exc:
            raise BuildError("compiler output missing, unsafe, or over size cap") from exc
        _need(0 < len(candidate_data) <= ELF_CAP, "compiler output size")
        try:
            analysis = probe_game.analyze_candidate(candidate_data)
            probe_game._timing_evidence(candidate_data, analysis)
        except (probe_game.ProbeError, game_inputs.InputError, game_reference.ReferenceError) as exc:
            raise BuildError("static candidate refusal: " + str(exc)) from exc

    identities = [{"path": (FIXTURE / name).as_posix(), "size_bytes": len(raw), "sha256": _sha(raw)}
                  for name, raw in sorted(sources.items())]
    evidence = {
        "schema": "gamecubicle.game-probe.build-evidence.v1",
        "candidate": analysis["candidate"],
        "analysis": analysis,
        "sources": identities,
        "recipe": {"fingerprint_sha256": recipe_fingerprint, "argv": argv,
                   "source_order": recipe["source_order"], "libraries": [], "runtime": "none"},
        "producer": {"release": build_surface.TOOLCHAIN["release"], "version": version.strip(),
                     "compiler_sha256": pins["compiler_sha"], "compiler_size_bytes": compiler_size,
                     "archive": auth,
                     "archive_sha256": _sha(archive), "archive_size_bytes": len(archive),
                     "sidecar_sha256": _sha(sidecar), "public_key": pins["key"]},
    }
    evidence_bytes = _canonical(evidence)
    _need(len(evidence_bytes) <= game_inputs.MAX_JSON_BYTES, "candidate evidence size")

    created = {}
    output_file_descriptors = {}
    output_descriptor = -1
    try:
        _output_path, output_descriptor = _open_private_directory(
            output, must_be_empty=True, expected_identity=output_identity)
        _write_exclusive(output_descriptor, OUTPUT_NAMES[0], candidate_data,
                         created, output_file_descriptors)
        _write_exclusive(output_descriptor, OUTPUT_NAMES[1], evidence_bytes,
                         created, output_file_descriptors)
        _checked_path, checked_descriptor = _open_private_directory(
            output, must_be_empty=False, expected_identity=output_identity)
        try:
            _need(set(os.listdir(checked_descriptor)) == set(OUTPUT_NAMES),
                  "candidate output directory changed during publication")
            for name, identity in created.items():
                opened = os.fstat(output_file_descriptors[name])
                current = os.stat(name, dir_fd=checked_descriptor, follow_symlinks=False)
                _need(stat.S_ISREG(opened.st_mode) and stat.S_ISREG(current.st_mode) and
                      (opened.st_dev, opened.st_ino) == identity and
                      (current.st_dev, current.st_ino) == identity,
                      "candidate output file identity changed")
        finally:
            os.close(checked_descriptor)
    except BaseException:
        for name, identity in created.items():
            if output_descriptor >= 0:
                _unlink_owned(output_descriptor, name, identity)
        raise
    finally:
        for descriptor in output_file_descriptors.values():
            try:
                os.close(descriptor)
            except OSError:
                pass
        if output_descriptor >= 0:
            os.close(output_descriptor)
    print("GAME_BUILD_PASS bytes=%d sha256=%s words=%d novel=0" %
          (len(candidate_data), analysis["candidate"]["sha256"], analysis["executable"]["word_count"]))
    return evidence


def _typed_equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(actual) is dict:
        return set(actual) == set(expected) and all(_typed_equal(actual[key], expected[key]) for key in actual)
    if type(actual) is list:
        return len(actual) == len(expected) and all(_typed_equal(a, b) for a, b in zip(actual, expected))
    return actual == expected


def _read_repo(root, relative, cap):
    try:
        return game_inputs.read_regular(relative, cap, root=root)
    except game_inputs.InputError as exc:
        raise BuildError("admission input %s: %s" % (relative, exc)) from exc


def _read_json(root, relative, cap=game_inputs.MAX_JSON_BYTES):
    try:
        return game_inputs.strict_json(_read_repo(root, relative, cap), max_bytes=cap)
    except game_inputs.InputError as exc:
        raise BuildError("admission JSON %s: %s" % (relative, exc)) from exc


def _inventory_directory(root, relative, expected):
    """Count only through expected+1 entries and refuse links or special files."""
    parts = tuple(relative.split("/"))
    descriptor = -1
    try:
        descriptor = game_inputs._open_directory_chain(root, parts)
        names = []
        with os.scandir(descriptor) as entries:
            for entry in entries:
                names.append(entry.name)
                if len(names) > len(expected):
                    break
        if len(names) != len(expected) or set(names) != set(expected):
            raise BuildError("fixture inventory mismatch: " + relative)
        for name in names:
            info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode):
                raise BuildError("fixture entry is not a regular file: %s/%s" % (relative, name))
    except BuildError:
        raise
    except (OSError, game_inputs.InputError) as exc:
        raise BuildError("fixture directory is missing, linked, or unsafe: " + relative) from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _check_inventories(root):
    for directory, names in FIXTURE_INVENTORIES.items():
        _inventory_directory(root, directory, names)


def _rights(kind):
    if kind == "upstream_tool":
        return {"local_use": "Authenticated local compilation and identity verification under upstream terms.",
                "redistribution": "No redistribution grant for this archive, signature, executable, or bundled toolchain is made by this admission."}
    if kind == "license_reference":
        return {"local_use": "Read only as repository context; this record does not interpret scope for fixture material.",
                "redistribution": "No disposition for other fixture material is granted by this record."}
    return {"local_use": "Local validation, replay, and qualification in this workspace only.",
            "redistribution": "No permission is granted by this admission."}


FILE_ROLE_SPECS = (
    ("game_guest_source", "fixtures/game-probe/guest.c", 64 * 1024, "project"),
    ("game_startup_source", "fixtures/game-probe/start.s", 16 * 1024, "project"),
    ("game_linker_script", "fixtures/game-probe/link.ld", 16 * 1024, "project"),
    ("game_probe_elf", "fixtures/game-probe/probe.elf", ADMITTED_ELF_CAP, "project"),
    ("game_probe_form_rule", "fixtures/game-probe/form-rule.json", game_inputs.MAX_JSON_BYTES, "project"),
    ("game_probe_report", "fixtures/game-probe/probe-report.json", game_inputs.MAX_JSON_BYTES, "project"),
    ("probe_static_analyzer", "tools/probe_game.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("admission_replay_driver", "tools/build_game.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("toolchain_recipe_source", "tools/build_surface.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("producer_authentication_helper", "tools/producer.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("bounded_process_runner", "tools/bounded_process.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("bounded_producer_entrypoint", "tools/producer_bounded.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("instruction_form_classifier_ai", "tools/probe_ai.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("instruction_form_classifier_irq", "tools/probe_irq.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("oracle_contract", "fixtures/game-oracle/contract.json", 64 * 1024, "project"),
    ("literal_controller_tape", "fixtures/game-oracle/tape.json", 64 * 1024, "project"),
    ("independent_expected_observations", "fixtures/game-oracle/oracle.json", game_inputs.MAX_JSON_BYTES, "project"),
    ("source_only_oracle_freeze", "fixtures/game-oracle/freeze.json", 64 * 1024, "project"),
    ("oracle_derivation_source", "tools/game_reference.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("bounded_input_source", "tools/game_inputs.py", game_inputs.MAX_JSON_BYTES, "project"),
    ("audio_profile_source", "docs/homebrew-audio-profile.md", game_inputs.MAX_JSON_BYTES, "project"),
    ("controller_profile_source", "docs/homebrew-si-profile.md", game_inputs.MAX_JSON_BYTES, "project"),
    ("public_native_contract_source", "include/gamecubicle/gamecubicle.h", game_inputs.MAX_JSON_BYTES, "project"),
    ("machine_scheduler_source", "src/machine.c", game_inputs.MAX_JSON_BYTES, "project"),
    ("video_interface_source", "src/vi.h", game_inputs.MAX_JSON_BYTES, "project"),
    ("serial_interface_source", "src/si.h", game_inputs.MAX_JSON_BYTES, "project"),
    ("audio_interface_source", "src/ai.h", game_inputs.MAX_JSON_BYTES, "project"),
    ("audio_ring_source", "src/audio_ring.h", game_inputs.MAX_JSON_BYTES, "project"),
    ("existing_license_reference", "LICENSE", game_inputs.MAX_JSON_BYTES, "license_reference"),
    ("admitted_recipe", "fixtures/game/recipe.json", game_inputs.MAX_JSON_BYTES, "project"),
    ("admitted_game_product", "fixtures/game/fixture.elf", ADMITTED_ELF_CAP, "project"),
)


def _identity_rows(root):
    rule = _read_json(root, "fixtures/game-probe/form-rule.json")
    rows = rule.get("source_identities")
    _need(type(rows) is list, "form-rule source identities")
    return {row["path"]: row for row in rows if type(row) is dict and type(row.get("path")) is str}


def _file_entries(root):
    source_rows = _identity_rows(root)
    report = _read_json(root, "fixtures/game-probe/probe-report.json")
    history = game_history.load(root)
    entries = []
    for role, path, cap, rights_kind in FILE_ROLE_SPECS:
        historical = game_history.lookup(history, game_history.ELF_ADMISSION, role, path)
        if historical is None:
            raw = _read_repo(root, path, cap)
            identity = {"size_bytes": len(raw), "sha256": _sha(raw)}
        else:
            identity = historical
        if path == "tools/build_game.py":
            revision = "working-tree-extension-of-" + BASE_SNAPSHOT
        else:
            if path in source_rows and path not in ("tools/producer.py", "tools/build_game.py", "tools/game_reference.py", "tools/probe_game.py"):
                _need(source_rows[path]["size_bytes"] == identity["size_bytes"] and source_rows[path]["sha256"] == identity["sha256"],
                      "probe input identity mismatch: " + path)
            revision = CANDIDATE_COMMIT if path.startswith("fixtures/game-probe/") else BASE_SNAPSHOT
            if path in ("fixtures/game-probe/form-rule.json", "fixtures/game-probe/probe-report.json"):
                revision = "working-tree-extension-of-" + CANDIDATE_COMMIT
            if path == "fixtures/game/recipe.json":
                revision = "working-tree-extension-of-" + BASE_SNAPSHOT
            if path == "tools/probe_game.py":
                revision = "working-tree-extension-of-" + CANDIDATE_COMMIT
            if path == "tools/bounded_process.py":
                revision = "working-tree-extension-of-" + BASE_SNAPSHOT
            if path == "tools/producer_bounded.py":
                revision = "working-tree-extension-of-" + BASE_SNAPSHOT
            if path == "tools/producer.py":
                _need(identity["sha256"] == PRODUCER_SOURCE_SHA256, "producer helper source identity")
                revision = "working-tree-extension-of-d5d89c0c48254f5dce918d01d867cc1b5fc57e60"
        origin_kind = "project-authored-source"
        if path == "fixtures/game-probe/probe.elf":
            origin_kind = "statically-reviewed-candidate"
        elif path == "fixtures/game-probe/form-rule.json":
            origin_kind = "static-form-rule"
        elif path == "fixtures/game-probe/probe-report.json":
            origin_kind = "static-probe-report"
        elif path == "fixtures/game-oracle/oracle.json":
            origin_kind = "source-only-derived-expectation"
        elif path == "fixtures/game/recipe.json":
            origin_kind = "admission-recipe"
        elif path == "fixtures/game/fixture.elf":
            origin_kind = "admitted-locally-generated-product"
            revision = CANDIDATE_COMMIT
            _need(identity == {"size_bytes": FIXTURE_SIZE, "sha256": FIXTURE_SHA256},
                  "admitted ELF identity")
        entry = {"role": role, "locator": path, **identity,
                 "origin": {"kind": origin_kind, "revision": revision},
                 "rights": _rights(rights_kind)}
        if path == "tools/build_game.py":
            entry["source_file_version"] = "admission and replay verifier extending the committed candidate builder"
        entries.append(entry)
    candidate_role = "candidate_production_driver_source"
    candidate_identity = game_history.lookup(history, game_history.ELF_ADMISSION, candidate_role, game_history.BUILD_TOOL)
    entries.append({"role": candidate_role, "locator": game_history.BUILD_TOOL,
                    **candidate_identity,
                    "origin": {"kind": "historical-candidate-builder", "revision": CANDIDATE_COMMIT,
                               "git_object_format": "sha1"},
                    "source_file_version": "candidate-production driver before admission-only routes",
                    "rights": _rights("project")})
    if report["candidate"].get("sha256") != FIXTURE_SHA256 or report["candidate"].get("size_bytes") != FIXTURE_SIZE:
        raise BuildError("probe report and admitted product identity differ")
    return entries


def _logical_entries(root):
    guest = _read_repo(root, "fixtures/game-probe/guest.c", 64 * 1024)
    oracle = _read_json(root, "fixtures/game-oracle/oracle.json")
    source_revision = CANDIDATE_COMMIT
    generated = []

    def add(role, identifier, data, locator, revision, derivation, origin_kind):
        generated.append({"role": role, "identifier": identifier, "locator": locator,
                          "size_bytes": len(data), "sha256": _sha(data),
                          "origin": {"kind": origin_kind, "revision": revision, "derivation": derivation},
                          "rights": _rights("project")})

    # BSS and the first mailbox state are source-derived byte projections; no guest is run.
    xfb_initial = bytes(768)
    pcm_initial = bytes(32)
    mailbox_initial = struct.pack(">10I", 0x47434D45, 0, 0, 0, 8, 5, 6, 1, 4, 0)
    tone_words = []
    for index in range(8):
        left = (index - 4) * 256
        right = 128 - left
        tone_words.append(((left & 0xFFFF) << 16) | (right & 0xFFFF))
    tone = b"".join(struct.pack(">I", word) for word in tone_words)
    add("generated_guest_xfb_initialization", "guest-data://xfb/initial-zero-v1", xfb_initial,
        "fixtures/game-probe/guest.c#__game_xfb", source_revision,
        "768-byte zero-initialized static XFB before game_render", "source-projection")
    add("generated_guest_pcm_initialization", "guest-data://pcm/initial-zero-v1", pcm_initial,
        "fixtures/game-probe/guest.c#__game_pcm", source_revision,
        "8 big-endian zero words before the first DSP block", "source-projection")
    add("generated_guest_initial_mailbox", "guest-data://mailbox/boot-v1", mailbox_initial,
        "fixtures/game-probe/guest.c#game_main-initial-mailbox", source_revision,
        "Ten initial big-endian words from game_main", "source-projection")
    add("generated_guest_tone_pcm", "guest-data://pcm/tone-v1", tone,
        "fixtures/game-probe/guest.c#game_tone", source_revision,
        "Eight big-endian words from the bounded left/right integer tone formula", "source-projection")

    checkpoints = oracle.get("checkpoints")
    _need(type(checkpoints) is list and len(checkpoints) == 15, "oracle checkpoint projection count")
    for index, checkpoint in enumerate(checkpoints):
        _need(type(checkpoint) is dict and type(checkpoint.get("name")) is str, "oracle checkpoint projection shape")
        name = checkpoint["name"]
        field = checkpoint.get("field", {})
        mailbox = checkpoint.get("mailbox", {})
        try:
            xfb = bytes.fromhex(field["yuyv_hex"])
            mailbox_bytes = bytes.fromhex(mailbox["be_hex"])
            pad = checkpoint["pad_output"]
            pad_bytes = struct.pack(">4I", pad["port"], pad["motor"], pad["change_tick"], pad["generation"])
        except (KeyError, TypeError, ValueError, struct.error) as exc:
            raise BuildError("oracle generated-output projection is malformed") from exc
        _need(len(xfb) == 768 and len(mailbox_bytes) == 40 and len(pad_bytes) == 16,
              "oracle generated-output projection size")
        origin = "fixtures/game-oracle/oracle.json#checkpoints[%d]" % index
        add("expected_xfb_checkpoint", "oracle://xfb/" + name, xfb, origin, BASE_SNAPSHOT,
            "YUYV422 field bytes independently derived from the literal tape and source contract",
            "source-only-expected-result")
        add("expected_mailbox_checkpoint", "oracle://mailbox/" + name, mailbox_bytes, origin, BASE_SNAPSHOT,
            "Ten big-endian machine-visible mailbox words independently derived from source rules",
            "source-only-expected-result")
        add("expected_pad_output_checkpoint", "oracle://pad-output/" + name, pad_bytes, origin, BASE_SNAPSHOT,
            "Port, motor, change tick, and generation encoded as four big-endian words",
            "source-only-expected-result")

    try:
        pcm_expected = bytes.fromhex(oracle["audio"]["pcm_be_hex"])
        rumble = oracle["rumble_transitions"]
        rumble_bytes = b"".join(struct.pack(">QII", row["tick"], row["generation"], row["motor"]) for row in rumble)
    except (KeyError, TypeError, ValueError, struct.error) as exc:
        raise BuildError("oracle audio or rumble projection is malformed") from exc
    _need(bool(guest) and len(pcm_expected) > 0 and type(rumble) is list, "oracle PCM/rumble data")
    add("expected_pcm_capture", "oracle://pcm/final-capture-v1", pcm_expected,
        "fixtures/game-oracle/oracle.json#audio.pcm_be_hex", BASE_SNAPSHOT,
        "Exact independent source-model PCM capture bytes", "source-only-expected-result")
    add("expected_rumble_transitions", "oracle://rumble/transitions-v1", rumble_bytes,
        "fixtures/game-oracle/oracle.json#rumble_transitions", BASE_SNAPSHOT,
        "Tick, generation, and motor encoded as unsigned 64/32/32-bit big-endian records",
        "source-only-expected-result")
    return generated


def expected_recipe(root=ROOT):
    """Return the exact no-runtime producer recipe for the separately admitted ELF."""
    rule = _read_json(root, "fixtures/game-probe/form-rule.json")
    report = _read_json(root, "fixtures/game-probe/probe-report.json")
    pins = producer.real_pins()
    argv = _argv()
    source_paths = ("start.s", "guest.c", "link.ld")
    sources = []
    for name in source_paths:
        path = (Path(PROBE_FIXTURE) / name).as_posix()
        raw = _read_repo(root, path, SOURCE_CAPS[name])
        sources.append({"role": name, "locator": path, "size_bytes": len(raw), "sha256": _sha(raw)})
    product = report.get("candidate")
    _need(type(product) is dict and product.get("sha256") == FIXTURE_SHA256 and
          product.get("size_bytes") == FIXTURE_SIZE, "probe product identity")
    recipe = {
        "schema": RECIPE_SCHEMA,
        "profile": "homebrew-audio-1",
        "entry_route": "synthetic direct-entry; no IPL, firmware, disc, DOL, or ELF loader",
        "target": {"triple": "powerpc-freestanding", "cpu": "750", "encoding": "big-endian", "elf_class": 1},
        "argv": argv,
        "source_order": list(recipe_metadata()[0]["source_order"]),
        "input_names": ["start.s", "guest.c", "link.ld"],
        "producer_output_names": ["probe.elf", "build-evidence.json"],
        "admitted_output_name": "fixture.elf",
        "sources": sources,
        "environment": {
            "allowlist": {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HOME": "private/home",
                           "TMPDIR": "private/tmp", "ZIG_GLOBAL_CACHE_DIR": "private/global",
                           "ZIG_LOCAL_CACHE_DIR": "private/local"},
            "inherit_ambient_environment": False,
            "cache_and_temp_scope": "fresh private directories removed after this invocation",
        },
        "toolchain": {
            "release": build_surface.TOOLCHAIN["release"],
            "frontend": build_surface.TOOLCHAIN["frontend"],
            "host_archive": producer.real_pins()["name"],
            "archive_url": build_surface.TOOLCHAIN["archive_url"],
            "archive_size_bytes": pins["size"],
            "archive_sha256": pins["sha256"],
            "signature_url": build_surface.TOOLCHAIN["archive_url"] + ".minisig",
            "signature_size_bytes": 326,
            "signature_sha256": PINNED_SIDECAR_SHA256,
            "signature_key": pins["key"],
            "signature_key_id": PINNED_AUTH_RECEIPT["key_id"],
            "compiler_path_in_archive": producer.ZIG_DIR + "/zig",
            "compiler_size_bytes": COMPILER_SIZE,
            "compiler_sha256": pins["compiler_sha"],
            "compiler_version": build_surface.TOOLCHAIN["release"],
            "bundled_effective_tools": ["Zig driver", "Clang 22.1.8 frontend", "LLD linker"],
            "bundled_tools_are_authenticated_by_archive_sha256": pins["sha256"],
            "host_system_compiler_fallback": False,
        },
        "link_layout": rule["layout"],
        "static_candidate": {"sha256": product["sha256"], "size_bytes": product["size_bytes"],
                             "entry": report["elf"]["entry"], "section_count": report["elf"]["section_count"]},
        "content_prerequisites": {
            "libraries": [], "runtime": "none", "undefined_helpers": False,
            "external_assets": [], "firmware": [], "games": [], "saves": [], "sdk_material": [],
            "linked_resources": [], "generated_guest_data": [
                "guest-data://xfb/initial-zero-v1", "guest-data://pcm/initial-zero-v1",
                "guest-data://mailbox/boot-v1", "guest-data://pcm/tone-v1"],
        },
        "oracle": {"freeze_sha256": FREEZE_SHA256, "source_ancestor_git_oid": FREEZE_ANCESTOR,
                   "expected_result_origin": "source model and literal tape only; no compiler or emulator observations"},
        "rights": {"local_use": "Local validation, replay, and qualification only.",
                   "redistribution": "No permission is granted by this admission."},
    }
    return recipe


def _expected_admission(root=ROOT):
    freeze = _read_json(root, "fixtures/game-oracle/freeze.json", 64 * 1024)
    freeze_raw = _read_repo(root, "fixtures/game-oracle/freeze.json", 64 * 1024)
    _need(_sha(freeze_raw) == FREEZE_SHA256, "source-only freeze identity")
    ancestry = freeze.get("source_ancestry", {})
    _need(ancestry.get("base_commit") == FREEZE_ANCESTOR and _valid_git_oid(ancestry.get("base_commit")),
          "source-only freeze ancestry identity")
    rows = _file_entries(root) + _external_entries() + _logical_entries(root)
    return {
        "schema": ADMISSION_SCHEMA,
        "version": 1,
        "entries": rows,
        "source_freeze_ancestry": {"git_object_format": "sha1", "git_oid": FREEZE_ANCESTOR,
                                   "git_object_type": "commit", "freeze_sha256": FREEZE_SHA256,
                                   "producer_lineage": "none; freeze predates the admitted guest"},
        "guest_input_assessment": {"additional_guest_inputs": [], "linked_resources": [],
                                   "protected_firmware": False, "protected_games": False,
                                   "protected_saves": False, "sdk_material": False},
        "rights_decision": {"local_use": "Local validation, replay, and qualification in this workspace only.",
                             "redistribution": "No permission is granted by this admission.",
                             "publication": "Not selected by this admission."},
        "repository_revision": {"git_object_format": "sha1", "git_oid": BASE_SNAPSHOT,
                                "source_snapshot": "phase26 source and probe inputs before admission enrollment"},
    }


def _external_entries():
    toolchain = build_surface.TOOLCHAIN
    name = producer.real_pins()["name"]
    archive_url = toolchain["archive_url"]
    sidecar_url = archive_url + ".minisig"
    shared_rights = _rights("upstream_tool")
    return [
        {"role": "authenticated_compiler_archive", "locator": archive_url,
         "size_bytes": producer.real_pins()["size"], "sha256": producer.real_pins()["sha256"],
         "origin": {"kind": "official-zig-release", "revision": toolchain["release"],
                    "artifact": name, "public_source": "https://ziglang.org/download/"},
         "authentication": {"signature_locator": sidecar_url, "key_id": PINNED_AUTH_RECEIPT["key_id"],
                             "trusted_timestamp": PINNED_AUTH_RECEIPT["trusted_timestamp"]},
         "rights": shared_rights},
        {"role": "authenticated_detached_signature", "locator": sidecar_url,
         "size_bytes": 326, "sha256": PINNED_SIDECAR_SHA256,
         "origin": {"kind": "official-zig-release-signature", "revision": toolchain["release"],
                    "artifact": name + ".minisig", "public_source": "https://ziglang.org/download/"},
         "authentication": {"key_id": PINNED_AUTH_RECEIPT["key_id"],
                             "verification": "Official published Ed25519 key; archive digest, signed filename, and trusted-comment signature verified."},
         "rights": shared_rights},
        {"role": "authenticated_compiler_executable", "locator": archive_url + "#" + producer.ZIG_DIR + "/zig",
         "size_bytes": COMPILER_SIZE, "sha256": producer.real_pins()["compiler_sha"],
         "origin": {"kind": "member-of-authenticated-official-archive", "revision": toolchain["release"],
                    "archive_sha256": producer.real_pins()["sha256"], "version": toolchain["release"]},
         "effective_components": ["Zig driver", "Clang 22.1.8 frontend", "LLD linker"],
         "rights": shared_rights},
    ]


def _valid_git_oid(value):
    return type(value) is str and ((len(value) == 40 or len(value) == 64) and
                                   all(char in "0123456789abcdef" for char in value))


def verify_admission(root=ROOT, *, verify_independent=True):
    """Read-only fixed-role verification for ELF, recipe, rights, and source oracle."""
    try:
        _check_inventories(root)
        admission_raw = _read_repo(root, "fixtures/game/admission.json", game_inputs.MAX_JSON_BYTES)
        recipe_raw = _read_repo(root, "fixtures/game/recipe.json", game_inputs.MAX_JSON_BYTES)
        try:
            actual = game_inputs.strict_json(admission_raw)
            recipe = game_inputs.strict_json(recipe_raw)
        except game_inputs.InputError as exc:
            raise BuildError("admission JSON decode: " + str(exc)) from exc
        _need(admission_raw == game_inputs.canonical_json(actual), "admission canonical JSON")
        _need(recipe_raw == game_inputs.canonical_json(recipe), "recipe canonical JSON")
        want_recipe = expected_recipe(root)
        _need(_typed_equal(recipe, want_recipe), "admitted recipe identity or shape")
        want_admission = _expected_admission(root)
        _need(_typed_equal(actual, want_admission), "admission role, identity, provenance, or rights mismatch")
        product = _read_repo(root, "fixtures/game/fixture.elf", ADMITTED_ELF_CAP)
        candidate = _read_repo(root, "fixtures/game-probe/probe.elf", ADMITTED_ELF_CAP)
        _need(product == candidate and len(product) == FIXTURE_SIZE and _sha(product) == FIXTURE_SHA256,
              "admitted product bytes differ from reviewed candidate")
        _need(_valid_git_oid(FREEZE_ANCESTOR) and actual["source_freeze_ancestry"]["git_oid"] == FREEZE_ANCESTOR,
              "freeze ancestry Git object identity")
        if verify_independent:
            import game_reference
            import probe_game
            with contextlib.redirect_stdout(io.StringIO()):
                game_reference.check()
                analysis = probe_game.check_artifacts()
            _need(analysis["candidate"]["sha256"] == FIXTURE_SHA256 and
                  analysis["candidate"]["size_bytes"] == FIXTURE_SIZE,
                  "independent static probe product identity")
        freeze_bytes = _read_repo(root, "fixtures/game-oracle/freeze.json", 64 * 1024)
        return {"admitted_elf_sha256": _sha(product), "admitted_elf_size_bytes": len(product),
                "freeze_sha256": _sha(freeze_bytes), "control_inventory": list(CONTROL_INVENTORY),
                "producer_invocations": 0, "game_execution_invocations": 0}
    except BuildError:
        raise
    except (OSError, TypeError, KeyError, ValueError, game_inputs.InputError) as exc:
        raise BuildError("admission verification failed: " + str(exc)) from exc


def _copy_control_tree(source_root, destination_root):
    for directory, names in FIXTURE_INVENTORIES.items():
        target = destination_root / directory
        target.mkdir(parents=True, exist_ok=True)
        for name in names:
            relative = directory + "/" + name
            data = _read_repo(source_root, relative, ADMITTED_ELF_CAP if name.endswith(".elf") else game_inputs.MAX_JSON_BYTES)
            path = target / name
            path.write_bytes(data)
    for _, path, cap, _kind in FILE_ROLE_SPECS:
        if path.startswith((GAME_FIXTURE + "/", ORACLE_FIXTURE + "/", PROBE_FIXTURE + "/")):
            continue
        target = destination_root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(_read_repo(source_root, path, cap))
    for ledger in (game_history.LEDGER, game_history.MIGRATION_LEDGER):
        (destination_root / ledger).write_bytes(_read_repo(source_root, ledger, game_history.CAP))


def _tree_snapshot(root):
    snapshot = {ledger: _read_repo(root, ledger, game_history.CAP)
                for ledger in (game_history.LEDGER, game_history.MIGRATION_LEDGER)}
    for directory in FIXTURE_INVENTORIES:
        parent = root / directory
        if not parent.exists() and not parent.is_symlink():
            snapshot[directory] = "missing"
            continue
        if parent.is_symlink():
            snapshot[directory] = ("symlink", os.readlink(parent))
            continue
        for path in sorted(parent.iterdir(), key=lambda item: item.name):
            info = path.lstat()
            relative = path.relative_to(root).as_posix()
            if stat.S_ISREG(info.st_mode):
                snapshot[relative] = ("file", info.st_size, path.read_bytes())
            elif stat.S_ISLNK(info.st_mode):
                snapshot[relative] = ("symlink", os.readlink(path))
            elif stat.S_ISDIR(info.st_mode):
                snapshot[relative] = ("directory",)
            else:
                snapshot[relative] = ("special", info.st_mode, info.st_size)
    return snapshot


def _guarded_offline_verify(root, *, verify_independent=False):
    """Exercise the positive offline route with producer, process, network, and write sentinels."""
    attempts = {"producer": 0, "process": 0, "network": 0, "write": 0}
    real_open = os.open
    real_builtin_open = builtins.open
    real_io_open = io.open
    real_path_open = Path.open

    def forbidden(name, *args, **kwargs):
        attempts["producer"] += 1
        raise AssertionError("offline checker attempted producer use")

    def no_process(*args, **kwargs):
        attempts["process"] += 1
        raise AssertionError("offline checker attempted a process")

    def no_network(*args, **kwargs):
        attempts["network"] += 1
        raise AssertionError("offline checker attempted network access")

    def guarded_open(path, flags, *args, **kwargs):
        write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
        if flags & write_flags:
            attempts["write"] += 1
            raise AssertionError("offline checker attempted a write")
        return real_open(path, flags, *args, **kwargs)

    def guarded_stream_open(file, mode="r", *args, **kwargs):
        if any(flag in mode for flag in ("w", "a", "x", "+")):
            attempts["write"] += 1
            raise AssertionError("offline checker attempted a write")
        return real_builtin_open(file, mode, *args, **kwargs)

    def guarded_io_open(file, mode="r", *args, **kwargs):
        if any(flag in mode for flag in ("w", "a", "x", "+")):
            attempts["write"] += 1
            raise AssertionError("offline checker attempted a write")
        return real_io_open(file, mode, *args, **kwargs)

    def guarded_path_open(path, mode="r", *args, **kwargs):
        if any(flag in mode for flag in ("w", "a", "x", "+")):
            attempts["write"] += 1
            raise AssertionError("offline checker attempted a write")
        return real_path_open(path, mode, *args, **kwargs)

    def no_write(*args, **kwargs):
        attempts["write"] += 1
        raise AssertionError("offline checker attempted a write")

    with contextlib.ExitStack() as guards:
        for owner, name, replacement in (
            (sys.modules[__name__], "build_candidate", forbidden),
            (producer, "fetch", forbidden), (producer, "acquire", forbidden),
            (subprocess, "run", no_process), (socket, "socket", no_network),
            (os, "open", guarded_open), (os, "write", no_write), (os, "unlink", no_write),
            (os, "rename", no_write), (os, "replace", no_write), (os, "link", no_write),
            (os, "symlink", no_write), (os, "utime", no_write), (os, "mkdir", no_write),
            (os, "rmdir", no_write), (builtins, "open", guarded_stream_open),
            (io, "open", guarded_io_open), (Path, "open", guarded_path_open),
            (Path, "write_bytes", no_write), (Path, "write_text", no_write),
            (Path, "unlink", no_write), (Path, "mkdir", no_write),
            (game_inputs, "write_new", forbidden),
        ):
            guards.enter_context(mock.patch.object(owner, name, replacement))
        proof = verify_admission(root, verify_independent=verify_independent)
    if any(attempts.values()):
        raise BuildError("offline sentinels observed a forbidden operation")
    return proof, attempts


def _mutate_admission(root, action):
    path = root / "fixtures/game/admission.json"
    raw = path.read_bytes()
    if action == "malformed_record":
        path.write_bytes(b"{broken\n")
        return
    if action == "duplicate_json_key":
        path.write_bytes(b'{"schema":"first","schema":"second"}\n')
        return
    if action == "oversized_record":
        path.write_bytes(b" " * (game_inputs.MAX_JSON_BYTES + 1))
        return
    record = game_inputs.strict_json(raw)
    if action == "missing_record":
        record["entries"] = record["entries"][:-1]
    elif action == "reordered_roles":
        record["entries"][0], record["entries"][1] = record["entries"][1], record["entries"][0]
    elif action == "adjacent_role_substitution":
        row = next(item for item in record["entries"] if item["role"] == "admitted_game_product")
        row["locator"] = "fixtures/game-probe/probe.elf"
    elif action == "relative_path_traversal":
        row = next(item for item in record["entries"] if item["role"] == "admitted_game_product")
        row["locator"] = "../../LICENSE"
    elif action == "absolute_admitted_path":
        row = next(item for item in record["entries"] if item["role"] == "admitted_game_product")
        row["locator"] = "/etc/passwd"
    elif action == "empty_record":
        record["entries"][0]["rights"]["local_use"] = ""
    elif action == "unknown_role":
        record["entries"].append(dict(record["entries"][0], role="unrecognized-role"))
    elif action == "wrong_positive_identity":
        row = next(item for item in record["entries"] if item["role"] == "admitted_game_product")
        row["sha256"] = "0" * 64
    else:
        raise BuildError("unknown self-test mutation: " + action)
    path.write_bytes(game_inputs.canonical_json(record))


def _mutate_fixture(root, action):
    path = root / "fixtures/game/fixture.elf"
    if action == "changed_fixture_bytes":
        data = bytearray(path.read_bytes())
        data[0] ^= 1
        path.write_bytes(data)
    elif action == "missing_file":
        path.unlink()
    elif action == "oversized_elf":
        path.write_bytes(b"E" * (ADMITTED_ELF_CAP + 1))
    elif action in ("symlink_leaf", "directory_input", "fifo_input", "socket_device_like_input"):
        path.unlink()
        if action == "symlink_leaf":
            outside = root / "fixture-copy.elf"
            outside.write_bytes((root / "fixtures/game-probe/probe.elf").read_bytes())
            path.symlink_to(outside)
        elif action == "directory_input":
            path.mkdir()
        elif action == "fifo_input":
            os.mkfifo(path)
        else:
            node = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                node.bind(str(path))
            finally:
                node.close()
    elif action == "extra_fixture_entry":
        (root / "fixtures/game/adjoining-probe.elf").write_bytes(b"adjacent")
    else:
        raise BuildError("unknown fixture mutation: " + action)


def _mutate_symlink_parent(root):
    directory = root / "fixtures/game"
    moved = root / "fixtures/game-moved"
    directory.rename(moved)
    directory.symlink_to(moved, target_is_directory=True)


def _control_rejection(label, root, mutation, expected_marker):
    with tempfile.TemporaryDirectory(prefix="gamecubicle-26-03-control-", dir=_private_temp_root()) as temporary:
        tree = Path(temporary)
        _copy_control_tree(root, tree)
        if label == "symlink_parent":
            _mutate_symlink_parent(tree)
        elif label in ("missing_record", "malformed_record", "duplicate_json_key", "oversized_record",
                       "reordered_roles", "adjacent_role_substitution", "empty_record", "unknown_role",
                       "wrong_positive_identity", "relative_path_traversal", "absolute_admitted_path"):
            _mutate_admission(tree, label)
        elif label in ("historical_role_substitution", "historical_digest_substitution"):
            path = tree / game_history.LEDGER
            document = game_inputs.strict_json(path.read_bytes())
            field = "role" if label == "historical_role_substitution" else "sha256"
            document["entries"][0][field] = document["entries"][1][field]
            path.write_bytes(game_inputs.canonical_json(document))
        elif label == "live_tape_mutation":
            tape = tree / ORACLE_FIXTURE / "tape.json"
            tape.write_bytes(tape.read_bytes() + b"\n")
        else:
            _mutate_fixture(tree, label)
        before = _tree_snapshot(tree)
        try:
            verify_admission(tree, verify_independent=False)
        except BuildError as exc:
            if expected_marker not in str(exc):
                raise BuildError("control %s refused for the wrong reason: %s" % (label, exc)) from exc
        else:
            raise BuildError("negative control accepted: " + label)
        if _tree_snapshot(tree) != before:
            raise BuildError("control %s modified its check inputs" % label)


def _run_controls(root=ROOT):
    with tempfile.TemporaryDirectory(prefix="gamecubicle-26-03-offline-", dir=_private_temp_root()) as temporary:
        offline_root = Path(temporary)
        _copy_control_tree(root, offline_root)
        baseline, sentinels = _guarded_offline_verify(offline_root)
    if any(sentinels.values()) or baseline["producer_invocations"] or baseline["game_execution_invocations"]:
        raise BuildError("successful no-tool baseline observed forbidden work")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-history-control-", dir=_private_temp_root()) as temporary:
        tree = Path(temporary)
        _copy_control_tree(root, tree)
        source = tree / game_history.MACHINE
        source.write_bytes(source.read_bytes() + b"\n/* later machine revision */\n")
        observed, attempts = _guarded_offline_verify(tree)
        _need(observed == baseline and not any(attempts.values()), "evolving source changed historical admission")
    cases = {
        "missing_record": ("admission role", _control_rejection),
        "missing_file": ("fixture inventory", _control_rejection),
        "malformed_record": ("admission JSON", _control_rejection),
        "duplicate_json_key": ("admission JSON", _control_rejection),
        "changed_fixture_bytes": ("admitted ELF identity", _control_rejection),
        "reordered_roles": ("admission role", _control_rejection),
        "adjacent_role_substitution": ("admission role", _control_rejection),
        "symlink_parent": ("fixture directory", _control_rejection),
        "symlink_leaf": ("fixture entry", _control_rejection),
        "directory_input": ("fixture entry", _control_rejection),
        "fifo_input": ("fixture entry", _control_rejection),
        "socket_device_like_input": ("fixture entry", _control_rejection),
        "empty_record": ("admission role", _control_rejection),
        "oversized_record": ("admission input", _control_rejection),
        "oversized_elf": ("admission input", _control_rejection),
        "unknown_role": ("admission role", _control_rejection),
        "wrong_positive_identity": ("admission role", _control_rejection),
        "relative_path_traversal": ("admission role", _control_rejection),
        "absolute_admitted_path": ("admission role", _control_rejection),
        "extra_fixture_entry": ("fixture inventory", _control_rejection),
        "historical_role_substitution": ("ledger role or path", _control_rejection),
        "historical_digest_substitution": ("ledger SHA-256", _control_rejection),
        "live_tape_mutation": ("probe input identity mismatch: fixtures/game-oracle/tape.json", _control_rejection),
    }
    for label, (marker, runner) in cases.items():
        runner(label, root, label, marker)
    if not _valid_git_oid("a" * 40) or not _valid_git_oid("b" * 64):
        raise BuildError("Git SHA-1/SHA-256 object ID positive control failed")
    if _valid_git_oid("a" * 39) or _valid_git_oid("b" * 65):
        raise BuildError("Git object ID length negative control failed")
    _external_path_controls()
    acquisition_inventory = producer_bounded.acquisition_controls(_private_temp_root())
    if list(acquisition_inventory) != list(CONTROL_INVENTORY[-9:]):
        raise BuildError("producer acquisition control inventory drift")
    return list(CONTROL_INVENTORY)


def _external_path_controls():
    with tempfile.TemporaryDirectory(prefix="gamecubicle-26-03-paths-", dir=_private_temp_root()) as temporary:
        root = Path(temporary)
        real = root / "real"
        real.mkdir(mode=0o700)
        child = real / "child"
        child.mkdir(mode=0o700)
        source = child / "archive.bin"
        source.write_bytes(b"data")
        if _read_external(source, 4) != b"data":
            raise BuildError("external reader exact-cap positive control failed")
        try:
            _read_external(source, 3)
        except BuildError:
            pass
        else:
            raise BuildError("external reader over-cap control was accepted")
        parent_alias = root / "parent-alias"
        parent_alias.symlink_to(real, target_is_directory=True)
        try:
            _read_external(parent_alias / "child" / source.name, 4)
        except BuildError:
            pass
        else:
            raise BuildError("external reader parent-symlink control was accepted")
        leaf_alias = child / "archive-link.bin"
        leaf_alias.symlink_to(source)
        try:
            _read_external(leaf_alias, 4)
        except BuildError:
            pass
        else:
            raise BuildError("external reader leaf-symlink control was accepted")
        try:
            _private_directory(parent_alias / "child", must_be_empty=False)
        except BuildError:
            pass
        else:
            raise BuildError("private directory parent-symlink control was accepted")
        if _private_directory(child, must_be_empty=False) != child:
            raise BuildError("private directory positive control failed")
        output = root / "output"
        output.mkdir(mode=0o700)
        output_path, identity = _private_directory(output, must_be_empty=True, return_identity=True)
        _output_path, output_descriptor = _open_private_directory(
            output_path, must_be_empty=True, expected_identity=identity)
        moved_output = root / "moved-output"
        replacement = root / "replacement"
        output.rename(moved_output)
        output.mkdir(mode=0o700)
        try:
            _replacement_path, replacement_descriptor = _open_private_directory(
                output, must_be_empty=True, expected_identity=identity)
        except BuildError:
            pass
        else:
            os.close(replacement_descriptor)
            os.close(output_descriptor)
            raise BuildError("output directory identity replacement was accepted")
        output_owned = {}
        output_files = {}
        try:
            _write_exclusive(output_descriptor, "sentinel.bin", b"descriptor-bound",
                             output_owned, output_files)
            if ((moved_output / "sentinel.bin").read_bytes() != b"descriptor-bound" or
                    (output / "sentinel.bin").exists()):
                raise BuildError("output publication escaped its verified directory descriptor")
        finally:
            for name, owned_identity in output_owned.items():
                _unlink_owned(output_descriptor, name, owned_identity)
            for file_descriptor in output_files.values():
                os.close(file_descriptor)
            os.close(output_descriptor)
        rollback = root / "rollback"
        rollback.mkdir(mode=0o700)
        _rollback_path, rollback_descriptor = _open_private_directory(rollback, must_be_empty=True)
        rollback_owned = {}
        rollback_files = {}
        try:
            try:
                with mock.patch.object(os, "fsync", side_effect=KeyboardInterrupt):
                    _write_exclusive(rollback_descriptor, "partial.bin", b"interrupted after write",
                                     rollback_owned, rollback_files)
            except KeyboardInterrupt:
                pass
            else:
                raise BuildError("interrupted publication control did not interrupt")
            for name, owned_identity in rollback_owned.items():
                _unlink_owned(rollback_descriptor, name, owned_identity)
            if os.listdir(rollback_descriptor):
                raise BuildError("interrupted publication left a partial file")
        finally:
            for file_descriptor in rollback_files.values():
                os.close(file_descriptor)
            os.close(rollback_descriptor)
        replacement = root / "replacement-rollback"
        replacement.mkdir(mode=0o700)
        _replacement_path, replacement_descriptor = _open_private_directory(
            replacement, must_be_empty=True)
        replacement_owned = {}
        replacement_files = {}

        def replace_created_file_then_interrupt(_file_descriptor):
            os.unlink("replaced.bin", dir_fd=replacement_descriptor)
            planted = os.open("replaced.bin", os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                              0o600, dir_fd=replacement_descriptor)
            with os.fdopen(planted, "wb") as stream:
                stream.write(b"unowned replacement")
            raise KeyboardInterrupt

        try:
            try:
                with mock.patch.object(os, "fsync", side_effect=replace_created_file_then_interrupt):
                    _write_exclusive(replacement_descriptor, "replaced.bin", b"owned data",
                                     replacement_owned, replacement_files)
            except KeyboardInterrupt:
                pass
            else:
                raise BuildError("replacement publication control did not interrupt")
            replacement_file = os.open("replaced.bin", os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0),
                                       dir_fd=replacement_descriptor)
            with os.fdopen(replacement_file, "rb") as stream:
                if stream.read() != b"unowned replacement":
                    raise BuildError("candidate rollback changed the replacement file")
            for name, owned_identity in replacement_owned.items():
                _unlink_owned(replacement_descriptor, name, owned_identity)
            os.unlink("replaced.bin", dir_fd=replacement_descriptor)
        finally:
            for name, owned_identity in replacement_owned.items():
                _unlink_owned(replacement_descriptor, name, owned_identity)
            for file_descriptor in replacement_files.values():
                os.close(file_descriptor)
            os.close(replacement_descriptor)


def self_test():
    baseline = _snapshot_repository()
    try:
        inventory = _run_controls(ROOT)
        if inventory != list(CONTROL_INVENTORY):
            raise BuildError("admission control inventory drift")
    finally:
        if _snapshot_repository() != baseline:
            raise BuildError("admission controls modified checked-in fixture or check output")
    return inventory


def _snapshot_repository():
    return _tree_snapshot(ROOT)


def offline_suite():
    started = time.perf_counter()
    baseline = _snapshot_repository()
    proof, sentinels = _guarded_offline_verify(ROOT, verify_independent=True)
    controls = _run_controls(ROOT)
    if _snapshot_repository() != baseline:
        raise BuildError("offline suite changed admitted fixture or oracle bytes")
    receipt = {"admitted_elf_sha256": proof["admitted_elf_sha256"],
               "freeze_sha256": proof["freeze_sha256"], "control_inventory": controls,
               "producer_invocations": 0, "game_execution_invocations": 0,
               "network_attempts": sentinels["network"], "process_attempts": sentinels["process"],
               "write_attempts": sentinels["write"],
               "offline_seconds": round(time.perf_counter() - started, 6)}
    return receipt


def replay_admitted(producer_dir):
    admission = verify_admission(ROOT, verify_independent=True)
    enrolled = {path: _sha(_read_repo(ROOT, path, game_inputs.MAX_JSON_BYTES if not path.endswith(".elf")
                                      else ADMITTED_ELF_CAP))
                for path in ("fixtures/game/admission.json", "fixtures/game/recipe.json", "fixtures/game/fixture.elf")}
    compile_runs = 0
    real_run_tool = producer.run_tool

    def count_compiler(argv, *args, **kwargs):
        nonlocal compile_runs
        if len(argv) > 1 and str(argv[1]) != "version" and Path(str(argv[0])).name == "zig":
            compile_runs += 1
        return real_run_tool(argv, *args, **kwargs)

    with tempfile.TemporaryDirectory(prefix="gamecubicle-26-03-replay-", dir=_private_temp_root()) as temporary:
        output = Path(temporary) / "output"
        output.mkdir(mode=0o700)
        with mock.patch.object(producer, "run_tool", count_compiler), contextlib.redirect_stdout(io.StringIO()) as captured:
            evidence = build_candidate(producer_dir, output)
        generated = _read_external(output / OUTPUT_NAMES[0], ELF_CAP)
        _need(generated == _read_repo(ROOT, "fixtures/game/fixture.elf", ADMITTED_ELF_CAP),
              "fresh authenticated replay differs byte-for-byte from admitted ELF")
        _need(compile_runs == 1, "explicit replay compiler invocation count")
        _need(evidence["producer"]["compiler_sha256"] == producer.real_pins()["compiler_sha"] and
              evidence["producer"]["compiler_size_bytes"] == COMPILER_SIZE and
              evidence["producer"]["version"] == build_surface.TOOLCHAIN["release"],
              "explicit replay compiler identity")
        output_text = captured.getvalue()
        _need("GAME_BUILD_PASS bytes=%d sha256=%s" % (FIXTURE_SIZE, FIXTURE_SHA256) in output_text,
              "explicit replay static producer receipt")
    after = {path: _sha(_read_repo(ROOT, path, game_inputs.MAX_JSON_BYTES if not path.endswith(".elf")
                                   else ADMITTED_ELF_CAP))
             for path in enrolled}
    _need(after == enrolled, "explicit replay rewrote admitted files")
    final = verify_admission(ROOT, verify_independent=False)
    return {"admitted_elf_sha256": admission["admitted_elf_sha256"],
            "replayed_elf_sha256": _sha(generated), "compiler_runs": compile_runs,
            "compiler_sha256": evidence["producer"]["compiler_sha256"],
            "compiler_size_bytes": evidence["producer"]["compiler_size_bytes"],
            "compiler_version": evidence["producer"]["version"],
            "archive_sha256": evidence["producer"]["archive_sha256"],
            "signature_sha256": evidence["producer"]["sidecar_sha256"],
            "producer_invocations": 1, "game_execution_invocations": 0,
            "enrolled_files_unchanged": after == enrolled,
            "freeze_sha256": final["freeze_sha256"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--candidate", action="store_true")
    modes.add_argument("--print-archive-name", action="store_true")
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--replay", action="store_true")
    modes.add_argument("--offline-suite", action="store_true")
    parser.add_argument("--producer-dir")
    parser.add_argument("--out-dir")
    args = parser.parse_args(argv)
    try:
        if args.print_archive_name:
            _need(not args.producer_dir and not args.out_dir, "archive-name options")
            print(producer.real_pins()["name"])
            return 0
        if args.candidate:
            _need(args.producer_dir and args.out_dir, "--candidate requires producer and output directories")
            build_candidate(args.producer_dir, args.out_dir)
        elif args.replay:
            _need(args.producer_dir and not args.out_dir, "--replay requires only --producer-dir")
            receipt = replay_admitted(args.producer_dir)
            print("GAME_ADMISSION_REPLAY_PASS " + json.dumps(receipt, sort_keys=True, separators=(",", ":")))
        elif args.check:
            _need(not args.producer_dir and not args.out_dir, "--check accepts no producer or output directory")
            proof = verify_admission()
            print("GAME_ADMISSION_CHECK_PASS " + json.dumps(proof, sort_keys=True, separators=(",", ":")))
        elif args.self_test:
            _need(not args.producer_dir and not args.out_dir, "--self-test accepts no producer or output directory")
            controls = self_test()
            print("GAME_ADMISSION_SELF_TEST_PASS controls=%d" % len(controls))
        elif args.offline_suite:
            _need(not args.producer_dir and not args.out_dir, "--offline-suite accepts no producer or output directory")
            receipt = offline_suite()
            print("GAME_ADMISSION_PASS " + json.dumps(receipt, sort_keys=True, separators=(",", ":")))
    except (ValueError, OSError, TimeoutError, subprocess.TimeoutExpired, TypeError, AssertionError) as exc:
        print("GAME_BUILD_FAIL " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
