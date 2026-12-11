#!/usr/bin/env python3
"""Bounded, no-follow inputs for the original GameCubicle replay fixture."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import stat


ROOT = Path(__file__).absolute().parent.parent
MAX_JSON_BYTES = 512 * 1024
MAX_JSON_DEPTH = 16


class InputError(ValueError):
    """A stable refusal for malformed or unsafe fixture input."""


def _safe_flags(directory: bool = False) -> int:
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    directory_flag = getattr(os, "O_DIRECTORY", 0)
    if not nofollow or (directory and not directory_flag):
        raise InputError("safe descriptor opens are unavailable")
    flags = os.O_RDONLY | nofollow | getattr(os, "O_CLOEXEC", 0)
    if directory:
        flags |= directory_flag
    return flags


def _relative_parts(path: str | os.PathLike[str]) -> tuple[str, ...]:
    try:
        raw = os.fspath(path)
    except TypeError as exc:
        raise InputError("input path must be text") from exc
    if not isinstance(raw, str) or not raw or os.path.isabs(raw):
        raise InputError("input path must be a non-empty relative path")
    lexical = raw.split(os.sep)
    parts = Path(raw).parts
    if not parts or any(part in ("", ".", "..") for part in lexical):
        raise InputError("input path contains an unsafe component")
    return tuple(parts)


def _open_directory_chain(root: str | os.PathLike[str], parts: tuple[str, ...]) -> int:
    """Open an absolute root and relative child directories without following links."""
    root_parts = Path(root).absolute().parts
    if not root_parts or root_parts[0] != os.sep:
        raise InputError("fixture root must be absolute")
    if any(component in ("", ".", "..") for component in root_parts[1:]):
        raise InputError("fixture root contains an unsafe component")
    fd = os.open(os.sep, _safe_flags(directory=True))
    try:
        for component in root_parts[1:] + parts:
            next_fd = os.open(component, _safe_flags(directory=True), dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except OSError as exc:
        os.close(fd)
        raise InputError("input path contains a missing, linked, or non-directory component") from exc


def _identity(st: os.stat_result) -> tuple[int, ...]:
    return (
        st.st_dev,
        st.st_ino,
        st.st_mode,
        st.st_size,
        st.st_mtime_ns,
        st.st_ctime_ns,
    )


def read_regular(
    path: str | os.PathLike[str],
    cap: int,
    *,
    root: str | os.PathLike[str] = ROOT,
) -> bytes:
    """Read one bounded regular file beneath *root*, refusing links and races."""
    if type(cap) is not int or cap < 0 or cap > MAX_JSON_BYTES:
        raise InputError("invalid input size cap")
    parts = _relative_parts(path)
    parent_fd = _open_directory_chain(root, parts[:-1])
    file_fd = -1
    try:
        nonblock = getattr(os, "O_NONBLOCK", 0)
        if not nonblock:
            raise InputError("safe nonblocking opens are unavailable")
        flags = _safe_flags() | nonblock
        try:
            file_fd = os.open(parts[-1], flags, dir_fd=parent_fd)
        except OSError as exc:
            raise InputError("input file is missing, linked, or unreadable") from exc
        before = os.fstat(file_fd)
        if not stat.S_ISREG(before.st_mode):
            raise InputError("input is not a regular file")
        if before.st_size > cap:
            raise InputError("input exceeds its size cap")

        data = bytearray()
        while len(data) <= cap:
            chunk = os.read(file_fd, min(65536, cap + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        if len(data) > cap:
            raise InputError("input exceeds its size cap")

        after = os.fstat(file_fd)
        if _identity(before) != _identity(after) or len(data) != before.st_size:
            raise InputError("input changed while it was read")
        return bytes(data)
    except OSError as exc:
        raise InputError("input read failed") from exc
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        os.close(parent_fd)


def _check_depth(text: str, maximum: int) -> None:
    stack: list[str] = []
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            stack.append("}")
        elif char == "[":
            stack.append("]")
        elif char in ("}", "]"):
            if not stack or stack.pop() != char:
                raise InputError("invalid JSON structure")
        if len(stack) > maximum:
            raise InputError("JSON nesting exceeds its depth cap")
    if stack:
        raise InputError("invalid JSON structure")


def strict_json(data: bytes | str, *, max_bytes: int = MAX_JSON_BYTES, max_depth: int = MAX_JSON_DEPTH):
    """Decode strict UTF-8 JSON with duplicate-key and nesting checks."""
    if type(max_bytes) is not int or max_bytes < 0 or max_bytes > MAX_JSON_BYTES:
        raise InputError("invalid JSON size cap")
    if type(max_depth) is not int or max_depth < 1 or max_depth > MAX_JSON_DEPTH:
        raise InputError("invalid JSON depth cap")
    try:
        if isinstance(data, bytes):
            if len(data) > max_bytes:
                raise InputError("JSON exceeds its size cap")
            text = data.decode("utf-8", "strict")
        elif isinstance(data, str):
            if len(data.encode("utf-8", "strict")) > max_bytes:
                raise InputError("JSON exceeds its size cap")
            text = data
        else:
            raise InputError("JSON input must be bytes or text")
        _check_depth(text, max_depth)

        def pairs(rows):
            result = {}
            for key, value in rows:
                if key in result:
                    raise InputError("JSON contains a duplicate key")
                result[key] = value
            return result

        def nonfinite(_value):
            raise InputError("JSON contains a non-finite number")

        def finite_float(value):
            number = float(value)
            if not math.isfinite(number):
                raise InputError("JSON contains a non-finite number")
            return number

        return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite, parse_float=finite_float)
    except InputError:
        raise
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise InputError("invalid UTF-8 JSON") from exc


def canonical_json(value) -> bytes:
    """Return stable UTF-8 JSON bytes with sorted keys and one final newline."""
    def validate(item, depth=0):
        if depth > MAX_JSON_DEPTH:
            raise InputError("value exceeds the JSON depth cap")
        if item is None or type(item) in (bool, int, str):
            return
        if type(item) is float:
            if not math.isfinite(item):
                raise InputError("value contains a non-finite number")
            return
        if type(item) is list:
            for child in item:
                validate(child, depth + 1)
            return
        if type(item) is dict:
            for key, child in item.items():
                if type(key) is not str:
                    raise InputError("object keys must be text")
                validate(child, depth + 1)
            return
        raise InputError("value cannot be encoded as canonical JSON")

    try:
        validate(value)
        return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                           separators=(",", ":")) + "\n").encode("utf-8", "strict")
    except (TypeError, ValueError, UnicodeError) as exc:
        if isinstance(exc, InputError):
            raise
        raise InputError("value cannot be encoded as canonical JSON") from exc


def write_new(path: str | os.PathLike[str], data: bytes, *, root: str | os.PathLike[str] = ROOT) -> None:
    """Create a new bounded output file without following or replacing a path."""
    if not isinstance(data, bytes) or len(data) > MAX_JSON_BYTES:
        raise InputError("output exceeds its size cap")
    parts = _relative_parts(path)
    parent_fd = _open_directory_chain(root, parts[:-1])
    file_fd = -1
    created = False
    try:
        nofollow = getattr(os, "O_NOFOLLOW", 0)
        if not nofollow:
            raise InputError("safe descriptor opens are unavailable")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0) | nofollow
        file_fd = os.open(parts[-1], flags, 0o644, dir_fd=parent_fd)
        created = True
        offset = 0
        while offset < len(data):
            written = os.write(file_fd, data[offset:])
            if written <= 0:
                raise OSError("short output write")
            offset += written
        os.fsync(file_fd)
    except FileExistsError as exc:
        raise InputError("refusing to replace an existing output") from exc
    except OSError as exc:
        if created:
            try:
                os.unlink(parts[-1], dir_fd=parent_fd)
            except OSError:
                pass
        raise InputError("output could not be written") from exc
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        os.close(parent_fd)
