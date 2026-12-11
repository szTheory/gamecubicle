#!/usr/bin/env python3
"""Run a child with bounded combined output, a deadline, and process-group cleanup."""

from __future__ import annotations

import os
import selectors
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

DEFAULT_OUTPUT_LIMIT = 64 * 1024


def _kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def run_tool(argv, cwd, env, timeout=30, output_limit=DEFAULT_OUTPUT_LIMIT):
    """Return merged child output without ever retaining more than output_limit bytes."""
    if (type(output_limit) is not int or output_limit < 0 or
            type(timeout) not in (int, float) or not 0 < timeout <= 3600):
        raise ValueError("invalid subprocess bounds")
    command = [str(item) for item in argv]
    output = bytearray()
    deadline = time.monotonic() + timeout
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          bufsize=0, start_new_session=True) as process:
        stream = process.stdout
        if stream is None:
            _kill_group(process)
            raise ValueError("tool output pipe unavailable")
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(stream, selectors.EVENT_READ)
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        _kill_group(process)
                        raise subprocess.TimeoutExpired(command, timeout)
                    events = selector.select(min(remaining, 0.1))
                    for key, _mask in events:
                        chunk = os.read(key.fd, output_limit + 1 - len(output))
                        if not chunk:
                            selector.unregister(key.fileobj)
                            continue
                        if len(chunk) > output_limit - len(output):
                            _kill_group(process)
                            raise ValueError("tool excessive output")
                        output.extend(chunk)
                    if process.poll() is not None and not selector.get_map():
                        break
            returncode = process.wait()
        except BaseException:
            if process.poll() is None:
                _kill_group(process)
            raise
    return returncode, bytes(output).decode("utf-8", errors="replace")


def bind_runner(module, output_limit=DEFAULT_OUTPUT_LIMIT):
    """Bind a producer-style module's run_tool API to this bounded implementation."""
    if type(output_limit) is not int or output_limit < 0:
        raise ValueError("invalid subprocess output cap")

    def bound_run_tool(argv, cwd, env, timeout=30):
        return run_tool(argv, cwd, env, timeout=timeout, output_limit=output_limit)

    module.run_tool = bound_run_tool
    return bound_run_tool


def self_test():
    """Exercise the exact-cap, over-cap, and process-group timeout boundaries."""
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
    runner = bind_runner(SimpleNamespace(), DEFAULT_OUTPUT_LIMIT)
    with tempfile.TemporaryDirectory(prefix="gamecubicle-bounded-process-") as cwd:
        exact = "import os; os.write(1, b'x' * %d)" % DEFAULT_OUTPUT_LIMIT
        code, output = runner([sys.executable, "-c", exact], cwd, env, timeout=5)
        if code != 0 or len(output.encode("utf-8")) != DEFAULT_OUTPUT_LIMIT:
            raise ValueError("bounded process exact-cap control failed")
        over = "import os; os.write(1, b'x' * %d)" % (DEFAULT_OUTPUT_LIMIT + 1)
        try:
            runner([sys.executable, "-c", over], cwd, env, timeout=5)
        except ValueError as exc:
            if str(exc) != "tool excessive output":
                raise ValueError("bounded process over-cap refusal reason changed") from exc
        else:
            raise ValueError("bounded process over-cap control was accepted")
        pid_file = os.path.join(cwd, "descendant.pid")
        survivor_marker = os.path.join(cwd, "descendant-survived")
        child = ("import os,pathlib,time; pathlib.Path(%r).write_text(str(os.getpid())); "
                 "time.sleep(3); pathlib.Path(%r).write_text('survived')" % (pid_file, survivor_marker))
        sleeper = ("import pathlib,subprocess,sys,time; "
                   "subprocess.Popen([sys.executable,'-c',%r]); "
                   "deadline=time.monotonic()+5; "
                   "p=pathlib.Path(%r); "
                   "exec('while not p.exists():\\n if time.monotonic()>deadline: raise SystemExit(2)\\n time.sleep(0.01)'); "
                   "time.sleep(30)" % (child, pid_file))
        try:
            runner([sys.executable, "-c", sleeper], cwd, env, timeout=1.5)
        except subprocess.TimeoutExpired:
            pass
        else:
            raise ValueError("bounded process timeout control was accepted")
        try:
            if not os.path.isfile(pid_file):
                raise ValueError("bounded process timeout did not start its descendant control")
            observation_deadline = time.monotonic() + 3.5
            while not os.path.exists(survivor_marker) and time.monotonic() < observation_deadline:
                time.sleep(0.05)
            if os.path.exists(survivor_marker):
                raise ValueError("bounded process timeout left its descendant alive")
        finally:
            if os.path.isfile(pid_file):
                try:
                    with open(pid_file) as stream:
                        child_pid = int(stream.read())
                    os.kill(child_pid, signal.SIGKILL)
                except (OSError, ValueError):
                    pass
    return ("exact_output_cap", "over_output_cap", "timeout_kills_process_group")
