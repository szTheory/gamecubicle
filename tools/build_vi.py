#!/usr/bin/env python3
"""Probe, admit and verify the original compiled VI guest (fixtures/vi).

Offline operations (--check, --generate, --self-test) never invoke the guest producer. The
operations that compile (--probe, --admit, --rebuild) take an explicit archive from the caller,
authenticate it, compile only the three admitted sources in an isolated temporary directory and
never run as part of the canonical gate.

  build_vi.py --probe   --archive A   compile once, write <build>/vi-probe.json, apply the gate
  build_vi.py --admit   --archive A   compile once, apply the gate, write the product and admission
  build_vi.py --rebuild --archive A   isolated replay compared byte for byte with the product
  build_vi.py --check                 offline verification of the admission and the product
  build_vi.py --generate              write generated/vi.elf and generated/vi_fixture.h
  build_vi.py --self-test             offline refusal controls on temporary copies

Exit codes: 0 pass; 1 tool, input or producer failure (VI_PROOF_FAIL: <reason> on stderr); 3 gate
failure of a successful compile (VI_PROBE_OVER_GATE <json>). The gate is the implemented-form gate of
the phase: every new form of the compiled guest must already be in the implemented set recorded by
fixtures/vi-probe/probe-report.json, within the frozen counting rule and cut of tools/probe_vi.py.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_surface  # read-only: the producer pins and the pinned argv (one source of the pins)
import probe_vi       # read-only: the frozen Phase 13 counting rule, analysis and ELF parsing

ROOT = build_surface.ROOT
FIXTURE = ROOT / 'fixtures/vi'
PROBE_REPORT = ROOT / 'fixtures/vi-probe/probe-report.json'
SOURCE_NAMES = ('vi_guest.c', 'start.s', 'link.ld')
PRODUCT_NAME = 'vi.elf'
PRODUCT_SHA = None  # set by --admit to the admitted digest; --check refuses until then
ARCHIVE_SHA = build_surface.ARCHIVE_SHA
COMPILER_SHA = build_surface.COMPILER_SHA
TOOLCHAIN = build_surface.TOOLCHAIN
BUILD_TIMEOUT = 120
ELF_LIMIT = 1024 * 1024
TEXT_LIMIT = 1024 * 1024


def _flags():
    flags = list(build_surface.FLAGS)
    if flags[-4:] != ['-o', 'surface.elf', 'start.s', 'surface.c']:
        raise ValueError('vi pinned argv shape')
    return flags[:-4] + ['-o', PRODUCT_NAME, 'start.s', 'vi_guest.c']


FLAGS = _flags()
RECIPE = {
    'schema': 1,
    'argv': FLAGS,
    'environment': {'ZIG_GLOBAL_CACHE_DIR': 'isolated/global',
                    'ZIG_LOCAL_CACHE_DIR': 'isolated/local'},
    'libraries': [],
}
RIGHTS = {
    'source': 'Original project-authored freestanding C source; local validation only.',
    'startup_linker': 'Original project-authored startup and linker script; no SDK, CRT or third-party homebrew library.',
    'producer': ('Official Zig 0.17.1 development tool only; Zig MIT and bundled '
                 'LLVM/Clang/LLD Apache-2.0 WITH LLVM-exception; no tool redistribution.'),
    'producer_authentication': TOOLCHAIN['authentication'],
    'linked_inputs': 'Only start.s and vi_guest.c; no runtime, libraries, external assets or undefined symbols.',
    'generated_output': 'Exact compiler output admitted for local checks; not a license or redistribution grant.',
    'oracle': 'Literal independent band specification; not generated from emulator execution or compiler output.',
    'assets': 'No external assets are linked or embedded.',
    'redistribution': 'No project license, publication or redistribution permission is selected.',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def strict(text):
    require(len(text) <= TEXT_LIMIT, 'vi JSON size')

    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'vi duplicate JSON key')
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('vi nonfinite JSON')

    return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)


def equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return set(actual) == set(expected) and all(equal(actual[key], value)
                                                    for key, value in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(equal(a, b)
                                                    for a, b in zip(actual, expected))
    return actual == expected


def read(path, limit=TEXT_LIMIT):
    with Path(path).open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'vi excessive file: ' + Path(path).name)
    return data


def run_tool(argv, cwd, env, timeout=BUILD_TIMEOUT):
    """Bounded subprocess run returning (exit code, text); never raises on a nonzero exit."""
    with tempfile.TemporaryFile() as output:
        result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, timeout=timeout)
        output.seek(0)
        text = output.read(65537)
    require(len(text) <= 65536, 'vi producer excessive output')
    return result.returncode, text.decode(errors='replace')


# --- the implemented-form gate ----------------------------------------------------------------

def implemented_forms():
    """The twelve forms the interpreter implements for the guest, read from the Phase 13 report."""
    report = strict(read(PROBE_REPORT).decode('ascii'))
    require(type(report) is dict and type(report.get('new_forms')) is list, 'vi implemented-set source')
    forms = report['new_forms']
    require(all(type(item) is str for item in forms) and len(set(forms)) == len(forms) == 12,
            'vi implemented-set shape')
    return frozenset(forms)


def gate(report, implemented=None):
    """Return (passed, failed reasons) for one probe-style report; pure over the report."""
    implemented = implemented_forms() if implemented is None else implemented
    failed = []
    outside = sorted(set(report['new_forms']) - set(implemented))
    if outside:
        failed.append('new_forms_outside_implemented_set:' + ','.join(outside))
    if report['new_form_count_semantic'] > probe_vi.CUT_SEMANTIC_MAX:
        failed.append('new_form_count_semantic')
    if report['new_form_count'] > probe_vi.CUT_TOTAL_MAX:
        failed.append('new_form_count')
    for field in ('fpu_opcodes', 'undefined_symbols', 'unclassified', 'time_base_words'):
        if report[field]:
            failed.append(field)
    if report['elf_linked'] is not True:
        failed.append('elf_linked')
    if report['loader_compatible'] is not True:
        failed.append('loader_compatible')
    return not failed, failed


def source_digests():
    return {name: sha(read(FIXTURE / name, 256 * 1024)) for name in SOURCE_NAMES}


def make_report(sources, elf=None, obj=None, diagnostic=None):
    """A probe_vi-shaped report (same key set) for this recipe; elf or a compile-only object."""
    if elf is not None:
        info = probe_vi.parse_elf(elf)
        require(info['type'] == 2, 'vi malformed elf')
        product = {'name': PRODUCT_NAME, 'size': len(elf), 'sha256': sha(elf), 'entry': info['entry'],
                   'segments': info['segments']}
        report = probe_vi.make_report(sources, product, probe_vi.loader_compatible(info['segments']),
                                      probe_vi.analyze(info['words']), info['undefined'], None, True)
    else:
        info = probe_vi.parse_elf(obj)
        require(info['type'] == 1, 'vi malformed object')
        report = probe_vi.make_report(sources, None, None, probe_vi.analyze(info['words']),
                                      info['undefined'], diagnostic, False)
    report['argv'] = list(FLAGS)
    return report


# --- the producer -----------------------------------------------------------------------------

def compile_guest(archive):
    """Authenticate the archive, compile the three sources once and return (elf, object, diagnostic).

    The product is None when the link fails; the compile-only object is then returned so the gate
    can still report the forms and the undefined symbols. A failure of the compile itself raises.
    """
    archive = Path(archive)
    require(archive.is_file() and archive.stat().st_size == TOOLCHAIN['archive_size'], 'vi archive size')
    data = read(archive, TOOLCHAIN['archive_size'])
    require(sha(data) == ARCHIVE_SHA, 'vi archive digest')
    with tempfile.TemporaryDirectory(prefix='gamecubicle-vi-producer-') as name:
        work = Path(name)
        tool = work / 'tool'
        tool.mkdir()
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:xz') as source:
            members = source.getmembers()
            require(len(members) <= 25000 and
                    sum(member.size for member in members) <= 600 * 1024 * 1024,
                    'vi archive resource limit')
            for member in members:
                path = Path(member.name)
                require(not path.is_absolute() and '..' not in path.parts and
                        (member.isfile() or member.isdir()), 'vi unsafe archive member')
            source.extractall(tool, members=members, filter='data')
        zig = tool / ('zig-%s-%s' % (TOOLCHAIN['host'], TOOLCHAIN['release'])) / 'zig'
        require(zig.is_file() and not zig.is_symlink() and
                sha(read(zig, 400 * 1024 * 1024)) == COMPILER_SHA, 'vi compiler identity')
        (work / 'home').mkdir()
        (work / 'tmp').mkdir()
        env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'HOME': str(work / 'home'),
               'TMPDIR': str(work / 'tmp'), 'ZIG_GLOBAL_CACHE_DIR': str(work / 'global'),
               'ZIG_LOCAL_CACHE_DIR': str(work / 'local')}
        code, text = run_tool([zig, 'version'], work, env, 30)
        require(code == 0 and text.strip() == TOOLCHAIN['release'], 'vi compiler version')
        build = work / 'build'
        build.mkdir()
        for source_name in SOURCE_NAMES:
            shutil.copy2(FIXTURE / source_name, build / source_name)
        private = probe_vi.private_directories(work, build, FIXTURE)
        code, text = run_tool([zig] + FLAGS, build, env)
        if code == 0:
            return read(build / PRODUCT_NAME, ELF_LIMIT), None, None
        diagnostic = probe_vi.first_error_line(text, private)
        code, text = run_tool([zig] + probe_vi.object_argv(), build, env)
        require(code == 0, 'vi compile failed: ' + probe_vi.first_error_line(text, private))
        return None, read(build / 'vi_guest.o', ELF_LIMIT), diagnostic


def compiled_report(archive):
    elf, obj, diagnostic = compile_guest(archive)
    report = make_report(source_digests(), elf, obj, diagnostic)
    return report, elf


def probe_summary(report, passed, failed):
    return {'gate': 'pass' if passed else 'over-gate', 'failed': failed,
            'elf_linked': report['elf_linked'], 'loader_compatible': report['loader_compatible'],
            'new_forms': report['new_forms'], 'new_form_count': report['new_form_count'],
            'new_form_count_semantic': report['new_form_count_semantic'],
            'undefined_symbols': report['undefined_symbols'], 'cut_verdict': report['cut_verdict'],
            'product': report['product'] and {key: report['product'][key]
                                              for key in ('size', 'sha256')},
            'report_sha256': sha(probe_vi.canonical(report))}


def probe(archive, build):
    """Compile once, record the report under the build directory, apply the gate."""
    report, _ = compiled_report(archive)
    passed, failed = gate(report)
    build.mkdir(parents=True, exist_ok=True)
    (build / 'vi-probe.json').write_bytes(probe_vi.canonical(report))
    summary = probe_summary(report, passed, failed)
    if passed:
        print('VI_PROBE_PASS ' + json.dumps(summary, sort_keys=True))
        return 0
    print('VI_PROBE_OVER_GATE ' + json.dumps(summary, sort_keys=True))
    return 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, default=ROOT / 'build')
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--probe', action='store_true')
    parser.add_argument('--archive', type=Path)
    args = parser.parse_args()
    build = args.build_dir.resolve()
    if args.probe:
        require(args.archive is not None, 'vi explicit archive required')
        return probe(args.archive.resolve(), build)
    return 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError,
            struct.error, json.JSONDecodeError) as error:
        print('VI_PROOF_FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
