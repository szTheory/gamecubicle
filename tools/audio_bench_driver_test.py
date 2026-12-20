#!/usr/bin/env python3
"""Untimed ASan/UBSan regression checks for the standalone audio benchmark driver."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools"))
import audio_bench_reference as reference


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def run():
    compiler = shutil.which("cc")
    require(compiler is not None, "C compiler unavailable for driver regression")
    qualification = reference.check()
    with tempfile.TemporaryDirectory(prefix="gamecubicle-audio-driver-test-") as directory:
        work = Path(directory)
        shim = work / "guest_time_counter.c"
        declaration = work / "guest_time_counter.h"
        declaration.write_text(
            '#include "gamecubicle/gamecubicle.h"\n'
            'gc_status audio_bench_counted_guest_time(const gc_machine *, gc_guest_time *);\n'
        )
        shim.write_text(
            '#include "gamecubicle/gamecubicle.h"\n'
            '#include <stdio.h>\n'
            'gc_status audio_bench_counted_guest_time(const gc_machine *machine, gc_guest_time *out) {\n'
            '  fputs("AUDIO_BENCH_GUEST_TIME_READ\\n", stderr);\n'
            '  return gc_read_guest_time(machine, out);\n'
            '}\n'
        )
        binary = work / "bench_audio"
        sources = sorted((ROOT / "src").glob("*.c"))
        command = [compiler, "-std=c17", "-O1", "-g", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
                   "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                   "-DAUDIO_BENCH_GUEST_TIME_READ=audio_bench_counted_guest_time", "-Iinclude",
                   "-include", str(declaration),
                   *[source.relative_to(ROOT).as_posix() for source in sources], "tools/bench_audio.c",
                   str(shim), "-o", str(binary)]
        compiled = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        require(compiled.returncode == 0 and not compiled.stdout and not compiled.stderr,
                "sanitized standalone-driver build: " + (compiled.stdout + compiled.stderr)[-2000:])

        environment = dict(os.environ, ASAN_OPTIONS="halt_on_error=1", UBSAN_OPTIONS="halt_on_error=1")
        for mode in reference.MODES:
            guest = work / (mode + ".elf")
            guest.write_bytes(bytes.fromhex(qualification["guest"][mode]["elf_hex"]))
            pcm = work / (mode + ".pcm")
            result = subprocess.run([str(binary), mode, str(guest), str(pcm), "--untimed"],
                                    cwd=ROOT, env=environment, capture_output=True, text=True, check=False)
            require(result.returncode == 0 and result.stderr.splitlines() ==
                    ["AUDIO_BENCH_GUEST_TIME_READ"] * 66,
                    "untimed driver must make exactly one setup, 64 slice and one endpoint clock reads: " + mode)
            observation = json.loads(result.stdout)
            checked = reference.check_observation(observation, pcm.read_bytes(), mode, qualification)
            require(checked["duration_ns"] == 0 and observation["slice_endpoint_source"] == "guest_time",
                    "untimed endpoint provenance: " + mode)

        guest = work / "oversized.elf"
        for size in (4097, 8192):
            guest.write_bytes(b"X" * size)
            pcm = work / ("oversized-%d.pcm" % size)
            result = subprocess.run([str(binary), "idle", str(guest), str(pcm), "--untimed"],
                                    cwd=ROOT, env=environment, capture_output=True, text=True, check=False)
            require(result.returncode == 2 and not result.stdout and not pcm.exists() and
                    result.stderr == "AUDIO_BENCH_DRIVER_ERROR guest ELF read/size\n",
                    "oversized guest rejected before PCM output or memory error: %d bytes" % size)

    return "AUDIO_BENCH_DRIVER_SELFTEST_PASS modes=3 time_reads=64 oversized=2 sanitizers=ASan,UBSan"


if __name__ == "__main__":
    try:
        print(run())
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print("AUDIO_BENCH_DRIVER_SELFTEST_ERROR " + str(error), file=sys.stderr)
        raise SystemExit(2)
