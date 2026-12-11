#!/usr/bin/env python3
"""Run the installed oracle CLI in disposable, local full and shallow histories."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MODEL = "tools/ai_reference.py"
VECTORS = "fixtures/ai-oracle/vectors.json"
FREEZE = "fixtures/ai-oracle/freeze.json"
SOURCES = "fixtures/ai-oracle/source-inventory.md"
CONTEXT = "fixtures/ai-oracle/phase-entry.txt"
FROZEN = "oracle_frozen_awaiting_device"
VERIFIED = "oracle_before_device_verified"
ERROR = "history_error"
UNAVAILABLE = "history_unavailable"


def run(repo, *args, check=True):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, LC_ALL="C",
               GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")
    return subprocess.run(args, cwd=repo, env=env, capture_output=True, text=True, check=check)


def git(repo, *args):
    return run(repo, "git", *args).stdout.strip()


def write(repo, path, content):
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)


def inputs(repo, historical_pin=None):
    for path in (MODEL, VECTORS, SOURCES):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, repo / path)
    manifest = json.loads((ROOT / FREEZE).read_text())
    if historical_pin is not None:
        manifest["phase_start"] = historical_pin
    write(repo, FREEZE, json.dumps(manifest))


def commit(repo, label):
    # Each repo belongs solely to this disposable control.
    git(repo, "add", "--", ".")
    git(repo, "commit", "-qm", label)
    return git(repo, "rev-parse", "HEAD")


def setup(parent, name):
    repo = parent / name
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "control@example.invalid")
    git(repo, "config", "user.name", "Oracle control")
    write(repo, "src/machine.c", "initial\n")
    write(repo, "include/machine.h", "initial\n")
    commit(repo, "base")
    write(repo, CONTEXT, json.loads((ROOT / FREEZE).read_text())["phase_start"] + "\n")
    return repo, commit(repo, "phase start")


def expect(repo, status, reason=None, **fields):
    proc = run(repo, sys.executable, "-I", str(repo / MODEL), "--check-history", check=False)
    payload = json.loads(proc.stdout)
    if (proc.returncode != int(status == ERROR) or payload.get("status") != status
            or (reason is not None and reason != payload.get("reason"))
            or any(payload.get(k) != v for k, v in fields.items())):
        raise ValueError(f"{repo.name}: expected {status} {reason} {fields}, got {proc.returncode} {payload}")
    if status in (FROZEN, VERIFIED):
        blobs = {path: git(repo, "rev-parse", payload["freeze"] + ":" + path)
                 for path in (MODEL, SOURCES, VECTORS, FREEZE)}
        if payload.get("blobs") != blobs:
            raise ValueError("freeze Git blob identities differ")
    elif status == UNAVAILABLE and set(payload) != {"status", "reason"}:
        raise ValueError("unavailable history claimed additional evidence")
    return payload


def controls(parent):
    good, anchor = setup(parent, "good")
    inputs(good)
    freeze = commit(good, "freeze")
    expect(good, FROZEN, freeze=freeze, phase_start=anchor, first_production=None)
    write(good, "src/machine.c", "existing file edit\n")
    expect(good, ERROR, "uncommitted production changes have no verifiable ancestry")
    first = commit(good, "existing device change")
    write(good, "src/any_name.c", "renamed scope\n")
    commit(good, "further change")
    expect(good, VERIFIED, freeze=freeze, phase_start=anchor, first_production=first)
    shallow = parent / "shallow"
    git(parent, "clone", "-q", "--depth=1", good.as_uri(), str(shallow))
    if not (shallow / FREEZE).is_file() or not (shallow / "src/any_name.c").is_file():
        raise ValueError("shallow control must contain both paths")
    expect(shallow, UNAVAILABLE, "shallow")
    for export, reason in ((parent / "export", "export"), (good / "nested", "nested_export")):
        inputs(export)
        expect(export, UNAVAILABLE, reason)
        write(export, ".git", "gitdir: missing-git-directory\n")
        expect(export, ERROR, "cannot establish checkout identity")

    for name, path in (("reversed", "include/machine.h"), ("new-file", "src/x.c")):
        repo, anchor = setup(parent, name)
        write(repo, path, "device\n")
        premature = commit(repo, "device before freeze")
        inputs(repo)
        commit(repo, "late freeze")
        expect(repo, ERROR, f"complete freeze is not a strict ancestor of production {premature}")

    repo, anchor = setup(parent, "same")
    inputs(repo)
    write(repo, "src/machine.c", "device\n")
    simultaneous = commit(repo, "both at once")
    expect(repo, ERROR, f"complete freeze is not a strict ancestor of production {simultaneous}")

    repo, anchor = setup(parent, "incomplete")
    inputs(repo)
    write(repo, VECTORS, '{"ai_model_version":1,"cases":[]}\n')
    commit(repo, "incomplete freeze")
    shutil.copyfile(ROOT / VECTORS, repo / VECTORS)
    commit(repo, "late complete vectors")
    expect(repo, ERROR, f"{VECTORS}: incomplete or changed frozen input")

    repo, anchor = setup(parent, "missing")
    inputs(repo)
    (repo / SOURCES).unlink()
    incomplete = commit(repo, "missing source inventory")
    expect(repo, ERROR, f"{SOURCES} missing from {incomplete}")

    repo, anchor = setup(parent, "bad-pin")
    inputs(repo, "0"*40)
    commit(repo, "wrong phase anchor")
    expect(repo, ERROR, "incomplete or incorrect freeze manifest")

    repo, _ = setup(parent, "anchor-change")
    write(repo, "src/at-entry.c", "device at phase entry\n")
    git(repo, "add", "src/at-entry.c")
    git(repo, "commit", "--amend", "--no-edit", "-q")
    inputs(repo)
    commit(repo, "late freeze")
    expect(repo, ERROR, "production changed in the phase start commit")

    repo, anchor = setup(parent, "branches")
    git(repo, "branch", "device-branch")
    inputs(repo)
    commit(repo, "freeze on one branch")
    git(repo, "switch", "-q", "device-branch")
    write(repo, "src/machine.c", "side branch device\n")
    unrelated = commit(repo, "device on sibling")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "--no-ff", "-qm", "join independent changes", "device-branch")
    expect(repo, ERROR, f"complete freeze is not a strict ancestor of production {unrelated}")


def main():
    with tempfile.TemporaryDirectory(prefix="gamecubicle-ai-history-") as name:
        parent = Path(name).resolve()
        controls(parent)
    if parent.exists():
        raise ValueError("temporary history directory survived cleanup")
    print('{"status":"passed","temporary_repositories_removed":true}')


if __name__ == "__main__":
    main()
