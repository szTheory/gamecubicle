#!/usr/bin/env python3
"""Bounded command-line entry point for the authenticated producer helper."""

from __future__ import annotations

import sys
import os
import stat
import subprocess
import tempfile
import tarfile
import json
import http.client
import lzma
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bounded_process
import producer


def _private_temp_root():
    for candidate in (Path("/tmp"), Path(tempfile.gettempdir())):
        try:
            root = candidate.resolve(strict=True)
        except OSError:
            continue
        if root.is_dir() and os.access(root, os.W_OK | os.X_OK) and producer.below_root(root, producer.ROOT) is None:
            return root
    raise ValueError("private producer temporary root is unavailable")


def _absolute_destination(dest):
    destination = Path(os.fspath(dest))
    if not destination.is_absolute():
        destination = Path.cwd() / destination
    if ".." in destination.parts:
        raise ValueError("destination path traversal")
    return destination


def _open_destination(dest):
    destination = _absolute_destination(dest)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    directory = getattr(os, "O_DIRECTORY", 0)
    if not nofollow or not directory:
        raise ValueError("safe producer directory opens unavailable")
    flags = os.O_RDONLY | directory | nofollow | getattr(os, "O_CLOEXEC", 0)
    repository = os.stat(producer.ROOT)
    descriptors = []
    created = []
    try:
        descriptors.append(os.open(os.path.sep, flags))
        for component in destination.parts[1:]:
            created_component = False
            try:
                child = os.open(component, flags, dir_fd=descriptors[-1])
            except FileNotFoundError:
                try:
                    os.mkdir(component, 0o700, dir_fd=descriptors[-1])
                    created_component = True
                except FileExistsError:
                    pass
                child = os.open(component, flags, dir_fd=descriptors[-1])
            if created_component:
                info = os.fstat(child)
                created.append((descriptors[-1], component, (info.st_dev, info.st_ino)))
            descriptors.append(child)
            info = os.fstat(child)
            producer.require((info.st_dev, info.st_ino) != (repository.st_dev, repository.st_ino),
                             "destination inside repository")
        info = os.fstat(descriptors[-1])
        producer.require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and
                         (info.st_mode & 0o077) == 0, "destination permissions")
        producer.require(not os.listdir(descriptors[-1]), "destination not empty")
        return destination, descriptors, created
    except BaseException:
        _remove_created_directories(created)
        for descriptor in reversed(descriptors):
            os.close(descriptor)
        raise


def _verify_destination_identity(destination, expected_identity):
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    directory = getattr(os, "O_DIRECTORY", 0)
    if not nofollow or not directory:
        raise ValueError("safe producer directory opens unavailable")
    flags = os.O_RDONLY | directory | nofollow | getattr(os, "O_CLOEXEC", 0)
    repository = os.stat(producer.ROOT)
    descriptors = []
    try:
        descriptors.append(os.open(os.path.sep, flags))
        for component in destination.parts[1:]:
            descriptors.append(os.open(component, flags, dir_fd=descriptors[-1]))
            info = os.fstat(descriptors[-1])
            producer.require((info.st_dev, info.st_ino) != (repository.st_dev, repository.st_ino),
                             "destination inside repository")
        info = os.fstat(descriptors[-1])
        producer.require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and
                         (info.st_mode & 0o077) == 0, "destination permissions")
        producer.require((info.st_dev, info.st_ino) == expected_identity,
                         "destination directory identity changed")
    except OSError as exc:
        raise ValueError("destination path is linked, unavailable, or changed") from exc
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def _remove_created_directories(created):
    for parent, component, identity in reversed(created):
        try:
            current = os.stat(component, dir_fd=parent, follow_symlinks=False)
            if stat.S_ISDIR(current.st_mode) and (current.st_dev, current.st_ino) == identity:
                os.rmdir(component, dir_fd=parent)
        except OSError:
            pass


def _unlink_owned(directory_descriptor, name, identity):
    try:
        current = os.stat(name, dir_fd=directory_descriptor, follow_symlinks=False)
        if stat.S_ISREG(current.st_mode) and (current.st_dev, current.st_ino) == identity:
            os.unlink(name, dir_fd=directory_descriptor)
    except OSError:
        pass


def _verify_published_files(directory_descriptor, expected_names, published, open_files):
    producer.require(set(published) == expected_names and set(open_files) == expected_names,
                     "producer publication inventory changed")
    producer.require(set(os.listdir(directory_descriptor)) == expected_names,
                     "producer destination contents changed")
    for name, identity in published.items():
        opened = os.fstat(open_files[name])
        current = os.stat(name, dir_fd=directory_descriptor, follow_symlinks=False)
        producer.require(stat.S_ISREG(opened.st_mode) and stat.S_ISREG(current.st_mode) and
                         (opened.st_dev, opened.st_ino) == identity and
                         (current.st_dev, current.st_ino) == identity,
                         "producer published file identity changed")


def _write_acquisition_file(directory_descriptor, name, contents, published, open_files):
    descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0),
                         0o600, dir_fd=directory_descriptor)
    identity = None
    try:
        info = os.fstat(descriptor)
        identity = (info.st_dev, info.st_ino)
        # Keep both the identity and its open handle live through final path verification.
        published[name] = identity
        open_files[name] = descriptor
        with os.fdopen(descriptor, "wb", closefd=False) as stream:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        opened = os.fstat(descriptor)
        current = os.stat(name, dir_fd=directory_descriptor, follow_symlinks=False)
        producer.require((opened.st_dev, opened.st_ino) == identity and
                         stat.S_ISREG(current.st_mode) and (current.st_dev, current.st_ino) == identity,
                         "producer output identity changed")
    except BaseException:
        if name not in open_files:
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
        raise


def _publish_pair(directory_descriptor, entries, published, open_files):
    expected_names = {name for name, _contents in entries}
    try:
        for name, contents in entries:
            _write_acquisition_file(directory_descriptor, name, contents, published, open_files)
        _verify_published_files(directory_descriptor, expected_names, published, open_files)
    except BaseException:
        _rollback_published(directory_descriptor, published)
        raise


def _rollback_published(directory_descriptor, published):
    for name, identity in published.items():
        _unlink_owned(directory_descriptor, name, identity)


def acquire_bounded(dest, openssl=None, fetcher=producer.fetch, pins=None):
    """Acquire and authenticate a compiler, publishing both files through one private descriptor."""
    pins = pins or producer.real_pins()
    openssl = producer.resolve_openssl(openssl)
    destination = _absolute_destination(dest)
    destination, descriptors, created = _open_destination(destination)
    directory_descriptor = descriptors[-1]
    directory_info = os.fstat(directory_descriptor)
    destination_identity = (directory_info.st_dev, directory_info.st_ino)
    published = {}
    try:
        archive_url = producer.ARCHIVE_URL + "?" + producer.SOURCE_QUERY
        sidecar_url = producer.SIDECAR_URL + "?" + producer.SOURCE_QUERY
        producer.check_url(archive_url, producer.ARCHIVE_URL)
        producer.check_url(sidecar_url, producer.SIDECAR_URL)
        sidecar = fetcher(sidecar_url, producer.SIDECAR_CAP)
        producer.require(len(sidecar) < producer.SIDECAR_CAP, "sidecar format")
        data = fetcher(archive_url, pins["size"] + 1)
        info = producer.verify(data, sidecar, pins["key"], pins["name"], pins["size"],
                               pins["sha256"], openssl)
        with tempfile.TemporaryDirectory(prefix="gamecubicle-producer-", dir=_private_temp_root()) as name:
            producer.extract_toolchain(data, Path(name), pins["compiler_sha"], pins["check_version"])
        info["compiler_sha256"] = pins["compiler_sha"]
        if pins["check_version"]:
            info["zig_version"] = producer.TOOLCHAIN["release"]
        expected_names = {pins["name"], pins["name"] + ".minisig"}
        _verify_destination_identity(destination, destination_identity)
        open_files = {}
        _publish_pair(directory_descriptor, ((pins["name"], data),
                                             (pins["name"] + ".minisig", sidecar)),
                      published, open_files)
        _verify_destination_identity(destination, destination_identity)
        _verify_published_files(directory_descriptor, expected_names, published, open_files)
        return info
    except BaseException:
        _rollback_published(directory_descriptor, published)
        _remove_created_directories(created)
        raise
    finally:
        for descriptor in locals().get("open_files", {}).values():
            try:
                os.close(descriptor)
            except OSError:
                pass
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def acquisition_controls(temp_root=None):
    """Verify publication rollback, ownership, and the bounded offline acquisition path."""
    temp_root = _private_temp_root() if temp_root is None else Path(temp_root)
    with tempfile.TemporaryDirectory(prefix="gamecubicle-acquire-publish-", dir=temp_root) as temporary:
        destination, descriptors, created = _open_destination(Path(temporary) / "private" / "out")
        directory_descriptor = descriptors[-1]
        original_open = os.open
        calls = 0

        def fail_second_open(path, *args, **kwargs):
            nonlocal calls
            if path in ("archive", "signature"):
                calls += 1
            if path == "signature":
                raise OSError("injected second publication failure")
            return original_open(path, *args, **kwargs)

        try:
            published = {}
            open_files = {}
            with mock.patch.object(os, "open", side_effect=fail_second_open):
                try:
                    _publish_pair(directory_descriptor, (("archive", b"first"),
                                                         ("signature", b"second")), published, open_files)
                except OSError as exc:
                    if str(exc) != "injected second publication failure":
                        raise ValueError("acquisition publication control failed for the wrong reason") from exc
                else:
                    raise ValueError("acquisition second-publication failure was accepted")
            if calls != 2 or os.listdir(directory_descriptor):
                raise ValueError("acquisition rollback left a published or partial file")
            for descriptor in open_files.values():
                os.close(descriptor)
            open_files.clear()

            stale_descriptor = os.open("signature", os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                                       0o600, dir_fd=directory_descriptor)
            with os.fdopen(stale_descriptor, "wb") as stream:
                stream.write(b"unowned")
            stale_info = os.stat("signature", dir_fd=directory_descriptor,
                                 follow_symlinks=False)
            published = {}
            open_files = {}
            try:
                _publish_pair(directory_descriptor, (("archive", b"first"),
                                                       ("signature", b"second")), published, open_files)
            except FileExistsError:
                pass
            else:
                raise ValueError("acquisition overwrote an unowned final file")
            retained = os.stat("signature", dir_fd=directory_descriptor,
                               follow_symlinks=False)
            retained_descriptor = os.open("signature", os.O_RDONLY |
                                           getattr(os, "O_NOFOLLOW", 0), dir_fd=directory_descriptor)
            with os.fdopen(retained_descriptor, "rb") as stream:
                retained_bytes = stream.read()
            if ((retained.st_dev, retained.st_ino) != (stale_info.st_dev, stale_info.st_ino) or
                    retained_bytes != b"unowned" or os.listdir(directory_descriptor) != ["signature"]):
                raise ValueError("acquisition cleanup removed or changed an unowned final file")
            for descriptor in open_files.values():
                os.close(descriptor)
            open_files.clear()
            os.unlink("signature", dir_fd=directory_descriptor)
        finally:
            for descriptor in locals().get("open_files", {}).values():
                try:
                    os.close(descriptor)
                except OSError:
                    pass
            _remove_created_directories(created)
            for descriptor in reversed(descriptors):
                os.close(descriptor)
    with tempfile.TemporaryDirectory(prefix="gamecubicle-acquire-paths-", dir=temp_root) as temporary:
        root = Path(temporary)
        real = root / "real"
        real.mkdir(mode=0o700)
        alias = root / "alias"
        alias.symlink_to(real, target_is_directory=True)
        try:
            _open_destination(alias / "new")
        except OSError:
            pass
        else:
            raise ValueError("acquisition accepted a symlinked parent path")
        leaf_alias = root / "leaf-alias"
        leaf_alias.symlink_to(real, target_is_directory=True)
        try:
            _open_destination(leaf_alias)
        except OSError:
            pass
        else:
            raise ValueError("acquisition accepted a symlinked leaf path")
        try:
            _open_destination(root / "real" / ".." / "traversal")
        except ValueError as exc:
            if str(exc) != "destination path traversal":
                raise ValueError("acquisition path traversal control failed for the wrong reason") from exc
        else:
            raise ValueError("acquisition accepted a traversal path")
        try:
            _open_destination(Path(producer.ROOT) / "build" / "producer-never-created")
        except ValueError as exc:
            if str(exc) != "destination inside repository":
                raise ValueError("acquisition repository boundary control failed for the wrong reason") from exc
        else:
            raise ValueError("acquisition accepted a repository destination")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-acquire-source-", dir=temp_root) as temporary:
        destination, descriptors, created = _open_destination(Path(temporary) / "private" / "out")
        directory_descriptor = descriptors[-1]
        original_open = os.open

        def replace_first_final_before_second(path, *args, **kwargs):
            if path == "signature":
                os.unlink("archive", dir_fd=directory_descriptor)
                descriptor = original_open("archive", os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                                           0o600, dir_fd=directory_descriptor)
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(b"unowned replacement")
            return original_open(path, *args, **kwargs)

        try:
            published = {}
            open_files = {}
            with mock.patch.object(os, "open", side_effect=replace_first_final_before_second):
                try:
                    _publish_pair(directory_descriptor, (("archive", b"owned contents"),
                                                         ("signature", b"signature")), published, open_files)
                except ValueError as exc:
                    if str(exc) != "producer published file identity changed":
                        raise ValueError("acquisition replaced-final control failed for the wrong reason") from exc
                else:
                    raise ValueError("acquisition accepted a replaced final file")
            if os.listdir(directory_descriptor) != ["archive"]:
                raise ValueError("acquisition replaced-final cleanup removed the unowned file")
            retained_descriptor = os.open("archive", os.O_RDONLY |
                                           getattr(os, "O_NOFOLLOW", 0), dir_fd=directory_descriptor)
            with os.fdopen(retained_descriptor, "rb") as stream:
                if stream.read() != b"unowned replacement":
                    raise ValueError("acquisition replaced-final control changed the file")
        finally:
            for descriptor in locals().get("open_files", {}).values():
                try:
                    os.close(descriptor)
                except OSError:
                    pass
            _remove_created_directories(created)
            for descriptor in reversed(descriptors):
                os.close(descriptor)
    with tempfile.TemporaryDirectory(prefix="gamecubicle-acquire-success-", dir=temp_root) as temporary:
        destination = Path(temporary) / "private" / "out"
        archive = b"offline archive"
        sidecar = b"offline signature"
        pins = {"name": "compiler.tar.xz", "size": len(archive), "key": "test-key",
                "sha256": "archive-digest", "compiler_sha": "compiler-digest",
                "check_version": False}
        def fake_fetch(url, _cap):
            return sidecar if url.startswith(producer.SIDECAR_URL) else archive
        with mock.patch.object(producer, "resolve_openssl", return_value="openssl"), \
             mock.patch.object(producer, "check_url"), \
             mock.patch.object(producer, "verify", return_value={"sha256": "archive-digest"}), \
             mock.patch.object(producer, "extract_toolchain"):
            info = acquire_bounded(destination, openssl="openssl", fetcher=fake_fetch, pins=pins)
        if (sorted(item.name for item in destination.iterdir()) !=
                ["compiler.tar.xz", "compiler.tar.xz.minisig"] or
                (destination / "compiler.tar.xz").read_bytes() != archive or
                (destination / "compiler.tar.xz.minisig").read_bytes() != sidecar or
                stat.S_IMODE(destination.stat().st_mode) != 0o700 or
                any(stat.S_IMODE(item.stat().st_mode) != 0o600 for item in destination.iterdir()) or
                info.get("compiler_sha256") != "compiler-digest"):
            raise ValueError("bounded acquisition offline publication control failed")
    with tempfile.TemporaryDirectory(prefix="gamecubicle-acquire-replace-", dir=temp_root) as temporary:
        root = Path(temporary)
        destination = root / "private" / "out"
        destination.mkdir(parents=True, mode=0o700)
        moved = root / "moved"
        archive = b"offline archive"
        sidecar = b"offline signature"
        pins = {"name": "compiler.tar.xz", "size": len(archive), "key": "test-key",
                "sha256": "archive-digest", "compiler_sha": "compiler-digest",
                "check_version": False}

        def fake_fetch(url, _cap):
            return sidecar if url.startswith(producer.SIDECAR_URL) else archive

        original_publish = _publish_pair

        def publish_then_replace(directory_descriptor, entries, published, open_files):
            original_publish(directory_descriptor, entries, published, open_files)
            destination.rename(moved)
            destination.mkdir(mode=0o700)
            return None

        with mock.patch.object(producer, "resolve_openssl", return_value="openssl"), \
             mock.patch.object(producer, "check_url"), \
             mock.patch.object(producer, "verify", return_value={"sha256": "archive-digest"}), \
             mock.patch.object(producer, "extract_toolchain"), \
             mock.patch.object(sys.modules[__name__], "_publish_pair", side_effect=publish_then_replace):
            try:
                acquire_bounded(destination, openssl="openssl", fetcher=fake_fetch, pins=pins)
            except ValueError as exc:
                if str(exc) != "destination directory identity changed":
                    raise ValueError("acquisition destination replacement control failed for the wrong reason") from exc
            else:
                raise ValueError("acquisition succeeded after the destination path was replaced")
        if list(moved.iterdir()) or list(destination.iterdir()):
            raise ValueError("acquisition destination replacement did not roll back owned files")
    return ("second_publish_failure_rolls_back_first", "unowned_final_is_preserved",
            "destination_parent_symlink_refused", "destination_leaf_symlink_refused",
            "destination_traversal_refused", "destination_inside_repository_refused",
            "replaced_final_refused", "bounded_acquisition_offline_roundtrip",
            "destination_identity_replacement_refused")


def bind():
    bounded_process.bind_runner(producer, producer.TOOL_OUTPUT_LIMIT)
    producer.acquire = acquire_bounded


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    bounded_process.bind_runner(producer, producer.TOOL_OUTPUT_LIMIT)
    # producer.py's frozen legacy self-test asserts its historical path cleanup contract.
    # Keep that source-level evidence isolated, then exercise the active descriptor path here.
    if "--self-test" in args:
        result = producer.main(args)
        if result == 0:
            controls = acquisition_controls()
            print("PRODUCER_BOUNDED_CONTROLS_PASS " + ",".join(controls))
        return result
    producer.acquire = acquire_bounded
    return producer.main(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError, json.JSONDecodeError,
            http.client.HTTPException, lzma.LZMAError, EOFError) as failure:
        print("PRODUCER_FAIL: " + producer.describe_failure(failure), file=sys.stderr)
        raise SystemExit(1)
