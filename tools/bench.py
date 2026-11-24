#!/usr/bin/env python3
"""Local manual benchmark of gc_advance. Not a CTest case, not part of tools/check.py or CI.

Builds one or two source trees (a working tree and/or a git revision, labeled A and B in
command-line order) with identical Release-equivalent flags outside the repository, runs the
public-API driver tools/bench_advance.c with rounds interleaved A,B,A,B, pools the samples
per tree and workload and prints min/median. Exit is nonzero only for a harness failure or
workload drift, never for a slowdown. Numbers are a local regression baseline (post-reset cold
cache), not hardware cycles, with no absolute threshold.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_surface  # read-only: only PRODUCT_SHA is used

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / 'tools/bench_advance.c'
DEFAULT_FIXTURE = ROOT / 'fixtures/surface/fixture.elf'
FIXTURE_SIZE = 1080
MIN_SAMPLES = 9
WORKLOADS = ('surface', 'store_loop')
FLAGS = ['-std=c17', '-O3', '-DNDEBUG', '-Wall', '-Wextra', '-Wpedantic', '-Werror']
ARCHIVE_LIMIT = 256 * 1024 * 1024


class BenchFail(Exception):
    pass


def fail(reason):
    raise BenchFail(reason)


def clean_environment():
    env = dict(os.environ)
    for name in ('CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH', 'CMAKE_PREFIX_PATH',
                 'GameCubicle_DIR', 'GameCubicle_ROOT', 'CMAKE_TOOLCHAIN_FILE', 'CMAKE_GENERATOR'):
        env.pop(name, None)
    return env


def command(args, timeout=60, **kwargs):
    return subprocess.run([str(x) for x in args], env=clean_environment(), timeout=timeout, **kwargs)


def read_fixture(path):
    with open(path, 'rb') as handle:
        return handle.read(FIXTURE_SIZE + 1)


def check_fixture(path):
    data = read_fixture(path)
    if len(data) != FIXTURE_SIZE or hashlib.sha256(data).hexdigest() != build_surface.PRODUCT_SHA:
        fail('fixture identity (size or SHA-256 differs from the admitted surface fixture)')


def below_root(path, root):
    """Components of path below root, or None when path is outside it.

    Decided by filesystem identity (st_dev/st_ino) of the path and its ancestors, never by comparing
    spellings: on a case-insensitive volume a differently cased spelling of the repository is the
    same directory but a different string. A path that does not exist yet is judged by its deepest
    existing ancestor.
    """
    probe = os.path.realpath(path)
    root_stat = os.stat(root)
    parts = []
    while True:
        try:
            if os.path.samestat(os.stat(probe), root_stat):
                return tuple(reversed(parts))
        except OSError:
            pass  # not created yet: keep climbing
        parent, name = os.path.split(probe)
        if parent == probe:
            return None
        parts.append(name)
        probe = parent


def json_out_allowed(path):
    relative = below_root(path, ROOT)
    if relative is None:
        return True  # outside the repository
    top = relative[0] if relative else ''
    return len(relative) >= 2 and (top == 'build' or top.startswith('build-'))


def validate_arguments(trees, samples, rounds, json_out):
    if not 1 <= len(trees) <= 2:
        fail('one or two --tree/--rev sources are required')
    if samples < MIN_SAMPLES:
        fail('samples below %d is refused' % MIN_SAMPLES)
    if samples > 4096 or not 1 <= rounds <= 100:
        fail('samples or rounds out of range')
    if json_out is not None and not json_out_allowed(json_out):
        fail('json-out must be under build/ or build-*/ or outside the repository')


def resolve_rev(rev):
    if not rev or rev.startswith('-') or any(c in rev for c in '\0\n'):
        fail('revision form')
    result = command(['git', '-C', ROOT, 'rev-parse', '--verify', rev + '^{commit}'],
                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    sha = result.stdout.strip()
    if result.returncode or len(sha) != 40 or any(c not in '0123456789abcdef' for c in sha):
        fail('revision does not resolve to a commit')
    return sha


def extract_rev(sha, destination):
    result = command(['git', '-C', ROOT, 'archive', '--format=tar', sha], timeout=120,
                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode or not result.stdout or len(result.stdout) > ARCHIVE_LIMIT:
        fail('git archive failed or exceeded the size cap')
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode='r:') as archive:
        archive.extractall(destination, filter='data')


def build_tree(tree, binary):
    tree = Path(tree)
    sources = sorted((tree / 'src').glob('*.c'))
    if not (tree / 'include/gamecubicle/gamecubicle.h').is_file() or not sources:
        fail('tree lacks include/gamecubicle/gamecubicle.h or src/*.c')
    result = command(['cc'] + FLAGS + ['-I' + str(tree / 'include')] + sources + [DRIVER, '-o', binary],
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        fail('compile failed: ' + result.stdout[-2000:])


def parse_run(stdout, samples):
    rows = {}
    for line in stdout.splitlines():
        row = json.loads(line)
        if (set(row) != {'workload', 'clock', 'samples', 'ns', 'retired_per_sample'} or
                row['workload'] not in WORKLOADS or row['workload'] in rows or
                not isinstance(row['clock'], str) or row['samples'] != samples or
                not isinstance(row['ns'], list) or len(row['ns']) != samples or
                not all(type(v) is int and v >= 0 for v in row['ns']) or
                type(row['retired_per_sample']) is not int or row['retired_per_sample'] <= 0):
            fail('driver output shape')
        rows[row['workload']] = row
    if set(rows) != set(WORKLOADS):
        fail('driver output lacks a workload')
    return rows


def run_driver(binary, fixture, samples):
    result = command([binary, fixture, '--samples', samples], stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE, text=True)
    if result.returncode == 3:
        fail('workload drift: ' + result.stderr.strip())
    if result.returncode:
        fail('driver failed with status %d: %s' % (result.returncode, result.stderr.strip()))
    for line in result.stderr.splitlines():
        if line.startswith('BENCH_WARN'):
            print(line, file=sys.stderr)
    return parse_run(result.stdout, samples)


def describe_host():
    version = command(['cc', '--version'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return '%s %s' % (platform.system(), platform.machine()), version.stdout.splitlines()[0].strip()


def benchmark(trees, fixture, rounds, samples, work):
    binaries = []
    descriptions = []
    for index, (kind, value) in enumerate(trees):
        label = 'AB'[index]
        if kind == 'rev':
            sha = resolve_rev(value)
            tree = work / ('tree-' + label)
            tree.mkdir()
            extract_rev(sha, tree)
            descriptions.append('rev ' + sha[:12])
        else:
            tree = Path(value).resolve()
            descriptions.append('working tree')
        binary = work / ('bench-' + label)
        build_tree(tree, binary)
        binaries.append(binary)
    pooled = [{name: {'clock': None, 'ns': [], 'retired': None} for name in WORKLOADS} for _ in binaries]
    for _ in range(rounds):
        for index, binary in enumerate(binaries):  # interleaved A,B,A,B
            for name, row in run_driver(binary, fixture, samples).items():
                slot = pooled[index][name]
                if slot['clock'] not in (None, row['clock']) or slot['retired'] not in (None, row['retired_per_sample']):
                    fail('driver identity changed between rounds')
                slot.update(clock=row['clock'], retired=row['retired_per_sample'])
                slot['ns'].extend(row['ns'])
    return descriptions, pooled


def summarize(pooled_slot):
    ns = pooled_slot['ns']
    minimum, median = min(ns), statistics.median(ns)
    retired = pooled_slot['retired']
    return {'clock': pooled_slot['clock'], 'samples': len(ns), 'min_ns': minimum, 'median_ns': median,
            'retired_per_sample': retired, 'ns_per_instruction_min': minimum / retired,
            'ns_per_instruction_median': median / retired, 'ns': ns}


def report(descriptions, pooled, rounds, samples):
    host, compiler = describe_host()
    print('host: %s' % host)
    print('cc: %s' % compiler)
    print('flags: %s' % ' '.join(FLAGS))
    print('rounds: %d  samples per round: %d (interleaved A,B,A,B; reset untimed; post-reset cold cache)' % (rounds, samples))
    for index, text in enumerate(descriptions):
        print('%s: %s' % ('AB'[index], text))
    print('tree workload    min_ns   median_ns  ns/instr(min)  ns/instr(median)  samples  clock')
    summary = {}
    for index, slots in enumerate(pooled):
        label = 'AB'[index]
        summary[label] = {}
        for name in WORKLOADS:
            row = summarize(slots[name])
            summary[label][name] = row
            print('%s %s %8d %11.1f %14.3f %17.3f %8d  %s' % (label, name.ljust(10), row['min_ns'],
                  row['median_ns'], row['ns_per_instruction_min'], row['ns_per_instruction_median'],
                  row['samples'], row['clock']))
    return {'host': host, 'compiler': compiler, 'flags': FLAGS, 'rounds': rounds, 'samples_per_round': samples,
            'trees': {'AB'[i]: text for i, text in enumerate(descriptions)}, 'results': summary}


class TreeAction(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        namespace.trees.append(('rev' if option_string == '--rev' else 'tree', values))


def parse_arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0], add_help=True)
    parser.set_defaults(trees=[])
    parser.add_argument('--tree', action=TreeAction, metavar='DIR', help='source tree to build (repeatable)')
    parser.add_argument('--rev', action=TreeAction, metavar='REV', help='git revision to build (repeatable)')
    parser.add_argument('--rounds', type=int, default=3)
    parser.add_argument('--samples', type=int, default=MIN_SAMPLES)
    parser.add_argument('--fixture', type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument('--json-out', type=Path)
    parser.add_argument('--self-test', action='store_true')
    return parser.parse_args(argv)


def self_test():
    cases = 0
    script = Path(__file__).resolve()

    def invoke(*args):
        return command([sys.executable, '-I', script] + list(args), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, text=True)

    def require(condition, message):
        if not condition:
            fail('self-test: ' + message)

    with tempfile.TemporaryDirectory(prefix='gamecubicle-bench-selftest-') as name:
        work = Path(name)
        good = read_fixture(DEFAULT_FIXTURE)
        check_fixture(DEFAULT_FIXTURE)

        # 1. A flipped-byte fixture copy is refused by identity before any build.
        flipped = work / 'flipped.elf'
        flipped.write_bytes(good[:500] + bytes([good[500] ^ 1]) + good[501:])
        result = invoke('--tree', ROOT, '--fixture', flipped)
        require(result.returncode == 1 and 'BENCH_FAIL: fixture identity' in result.stderr and not result.stdout,
                'flipped fixture was not refused by identity: ' + result.stderr)
        cases += 1

        # 2. The built driver detects workload drift (and accepts the pristine fixture).
        binary = work / 'bench-selftest'
        build_tree(ROOT, binary)
        pristine = command([binary, DEFAULT_FIXTURE, '--samples', MIN_SAMPLES], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True)
        require(pristine.returncode == 0 and 'BENCH_DRIFT' not in pristine.stderr, 'pristine fixture not accepted')
        require(good[196:200] != bytes(4), 'drift control bytes already zero')
        # Offset 196 is the first word of compiled_main (0x80003110): zero is refused at retirement 4.
        corrupt = work / 'drift.elf'
        corrupt.write_bytes(good[:196] + bytes(4) + good[200:])
        drifted = command([binary, corrupt, '--samples', MIN_SAMPLES], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True)
        require(drifted.returncode == 3 and 'BENCH_DRIFT surface retired=3 ' in drifted.stderr,
                'drift fixture not detected: status %d %s' % (drifted.returncode, drifted.stderr))
        cases += 1

        # 3. Fewer than nine samples is refused.
        result = invoke('--tree', ROOT, '--samples', '8')
        require(result.returncode == 1 and 'BENCH_FAIL: samples below 9' in result.stderr and not result.stdout,
                '--samples 8 was not refused: ' + result.stderr)
        cases += 1

        # 4. A --json-out inside the repository but outside build directories is refused, nothing written.
        target = ROOT / 'tools/bench-selftest-output.json'
        result = invoke('--tree', ROOT, '--json-out', target)
        require(result.returncode == 1 and 'BENCH_FAIL: json-out' in result.stderr and not target.exists(),
                'repository json-out was not refused: ' + result.stderr)
        cases += 1

        # 5. A symlink alias of the repository is still the repository, and the permitted destinations
        #    are exactly build/ and build-*/ below it or anything outside it.
        alias = work / 'repository-alias'
        alias.symlink_to(ROOT, target_is_directory=True)
        require(not json_out_allowed(alias / 'tools' / 'x.json') and
                not json_out_allowed(alias / 'x.json') and not json_out_allowed(ROOT / 'build'),
                'repository alias json-out was allowed')
        require(json_out_allowed(ROOT / 'build' / 'x.json') and json_out_allowed(ROOT / 'build-sanitizers' / 'x.json') and
                json_out_allowed(work / 'out.json'), 'permitted json-out destination was refused')
        cases += 1

        # 6. A differently cased spelling of the repository (same directory on a case-insensitive volume)
        #    is judged by filesystem identity, not by string prefix. Counted only where it can be built.
        variant = str(ROOT).swapcase()
        try:
            same = variant != str(ROOT) and os.path.samestat(os.stat(variant), os.stat(ROOT))
        except OSError:
            same = False
        if same:
            require(not json_out_allowed(Path(variant) / 'tools' / 'x.json'),
                    'case-variant repository json-out was allowed')
            cases += 1
        else:
            print('BENCH_CASE_SKIPPED case-variant json-out (case-sensitive volume)', file=sys.stderr)
    print('BENCH_SELFTEST_PASS cases=%d' % cases)


def main(argv):
    args = parse_arguments(argv)
    if args.self_test:
        self_test()
        return
    validate_arguments(args.trees, args.samples, args.rounds, args.json_out)
    check_fixture(args.fixture)
    with tempfile.TemporaryDirectory(prefix='gamecubicle-bench-') as name:
        descriptions, pooled = benchmark(args.trees, args.fixture, args.rounds, args.samples, Path(name))
    summary = report(descriptions, pooled, args.rounds, args.samples)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(summary, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except (BenchFail, ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError,
            json.JSONDecodeError) as error:
        print('BENCH_FAIL: %s' % error, file=sys.stderr)
        raise SystemExit(1)
