#!/usr/bin/env python3
"""Attach and sync an ignored OpenGSD checkout, and guard the public Git tree."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


PUBLISHED_BASE = "c94de47915c7746ecb9e089f152d1da81f70c6c4"
PRIVATE_PATHS = (".planning", ".local", ".gsd", ".claude/settings.local.json")
GH_GIT = ("git", "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential")


def run(*args, cwd=None, capture=True):
    result = subprocess.run(args, cwd=cwd, check=True, stdout=subprocess.PIPE if capture else None)
    return result.stdout if capture else b""


def git(*args, cwd=None):
    return run("git", "--no-replace-objects", *args, cwd=cwd)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_tree(ref):
    require(not git("ls-tree", "-z", ref, "--", *PRIVATE_PATHS),
            "public tree contains a private path")


def pre_push():
    # Inspect each outgoing tree that changes these paths, including merge
    # parents and deleted files. The fixed boundary is already public.
    require(git("rev-parse", "--is-shallow-repository").strip() == b"false",
            "fetch full public history before pushing")
    for line in sys.stdin:
        _, revision, _, _ = line.split()
        if not revision.strip("0"):
            continue
        tip = git("rev-parse", revision + "^{commit}").strip().decode()
        git("merge-base", "--is-ancestor", PUBLISHED_BASE, tip)
        check_tree(tip)
        changed = git("rev-list", "--full-history", tip, "^" + PUBLISHED_BASE, "--", *PRIVATE_PATHS)
        for commit in changed.decode().splitlines():
            check_tree(commit)


def install(root):
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root).strip().decode()).resolve()
    hooks = Path(git("rev-parse", "--path-format=absolute", "--git-path", "hooks", cwd=root).strip().decode())
    require(hooks.resolve() == common / "hooks",
            "integrate the planning guards into your custom Git hooks directory")
    hooks.mkdir(exist_ok=True)
    helper = hooks / "gamecubicle-planning.py"
    launchers = {hooks / name: '#!/bin/sh\nexec python3 "$(dirname "$0")/gamecubicle-planning.py" ' + name + '\n'
                 for name in ("pre-commit", "pre-push")}
    for hook, launcher in launchers.items():
        require(not hook.is_symlink() and (not hook.exists() or hook.read_text() == launcher),
                f"existing {hook.name} hook needs integration before installation")
    require(not helper.is_symlink(), "planning hook helper is a symlink")
    helper_bytes = Path(__file__).read_bytes()
    if not helper.exists() or helper.read_bytes() != helper_bytes:
        helper.write_bytes(helper_bytes)
    for hook, launcher in launchers.items():
        if not hook.exists():
            hook.write_text(launcher)
        if hook.stat().st_mode & 0o111 != 0o111:
            hook.chmod(0o755)


def private_remote(name):
    require(re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", name),
            "supply the private GitHub repository as OWNER/REPO")
    repo = json.loads(run("gh", "repo", "view", name, "--json", "visibility,nameWithOwner,isFork"))
    require(repo["visibility"] == "PRIVATE" and not repo["isFork"] and
            repo["nameWithOwner"].lower() == name.lower(), "planning remote must be a private GitHub repository")
    return "https://github.com/" + repo["nameWithOwner"] + ".git"


def mount(root, folder, name):
    check_tree("HEAD")
    require(not folder.exists() and not folder.is_symlink(), "there is already a .planning path")
    url = private_remote(name)
    install(root)
    run(*GH_GIT, "clone", "--", url, str(folder), capture=False)


def save(root, folder, message):
    require(not folder.is_symlink() and (folder / ".git").is_dir() and
            Path(git("rev-parse", "--show-toplevel", cwd=folder).strip().decode()) == folder,
            ".planning must be its own Git checkout")
    config = json.loads((folder / "config.json").read_text())
    public = json.loads((root / "tools/regression.json").read_text())
    require(config.get("commit_docs") is False and not config.get("phase_commit_docs"),
            "disable OpenGSD parent-repository planning commits")
    require(config["workflow"]["test_command"] == public["workflow"]["test_command"],
            "OpenGSD regression command differs from the public gate")
    require(not git("ls-files", "-ci", "--exclude-standard", "-z", cwd=folder),
            "private planning index contains an ignored local path")
    require(not git("diff", "--cached", "--name-only", "-z", cwd=folder),
            "planning index already contains staged changes; review it before saving")
    git("add", "-A", "--", ".", cwd=folder)
    if git("diff", "--cached", "--name-only", "-z", cwd=folder):
        run("git", "commit", "-m", message, cwd=folder, capture=False)


def sync(folder):
    url = git("remote", "get-url", "--push", "--all", "origin", cwd=folder).decode().strip()
    match = re.fullmatch(r"https://github\.com/([A-Za-z0-9-]+/[A-Za-z0-9_.-]+)\.git", url)
    require(match is not None and url == private_remote(match[1]), "planning push URL must match the verified private repository")
    require(git("symbolic-ref", "--short", "HEAD", cwd=folder).strip() == b"main",
            "sync expects the private checkout on main")
    run(*GH_GIT, "push", "origin", "HEAD:refs/heads/main", cwd=folder, capture=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("install-hooks", "check-tree", "pre-commit", "pre-push"):
        commands.add_parser(name)
    commands.add_parser("attach").add_argument("repository")
    for name in ("save", "sync"):
        commands.add_parser(name).add_argument("-m", "--message", default="Update project planning")
    args = parser.parse_args()
    root = Path(git("rev-parse", "--show-toplevel").strip().decode())
    folder = root / ".planning"
    if args.command == "pre-commit":
        require(not git("ls-files", "-z", "--", *PRIVATE_PATHS), "public index contains a private path")
    elif args.command == "pre-push":
        pre_push()
    elif args.command == "check-tree":
        check_tree("HEAD")
    elif args.command == "install-hooks":
        install(root)
    elif args.command == "attach":
        mount(root, folder, args.repository)
    else:
        install(root)
        save(root, folder, args.message)
        if args.command == "sync":
            sync(folder)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"Planning: {error}")
