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
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shutil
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
WORKLOADS = ('surface', 'store_loop', 'si_guest', 'int_ee0', 'int_isr', 'int_guest')
LEGACY_WORKLOADS = ('surface', 'store_loop', 'si_guest')  # every tree can run these
INT_WORKLOADS = ('int_ee0', 'int_isr', 'int_guest')  # only a tree whose public header defines the int profile macro;
# int_guest is non-gating (the frozen verdict tool reads no row of that name) and runs only on a tree that has the
# physical RAM alias rule its guest depends on; any other tree reports it as not_applicable (never a drift)
INT_PROFILE_MACRO = 'GC_HOMEBREW_INT_PROFILE'
ALIAS_RULE_LABEL = 'mem_phys_alias_data_words'  # named in src/machine.c by the tree that implements the alias rule
GUEST_WORKLOAD = 'int_guest'
NOT_APPLICABLE = 'not_applicable'
DEFAULT_SI_FIXTURE = ROOT / 'fixtures/si/fixture.elf'
SI_FIXTURE_CAP = 4096
DEFAULT_IRQ_FIXTURE = ROOT / 'fixtures/irq/fixture.elf'
IRQ_FIXTURE_CAP = 4096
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


def check_si_fixture(path):
    with open(path, 'rb') as handle:
        data = handle.read(SI_FIXTURE_CAP + 1)
    if not data or len(data) > SI_FIXTURE_CAP:
        fail('si fixture size (empty or above %d bytes)' % SI_FIXTURE_CAP)


def check_irq_fixture(path):
    with open(path, 'rb') as handle:
        data = handle.read(IRQ_FIXTURE_CAP + 1)
    if not data or len(data) > IRQ_FIXTURE_CAP:
        fail('irq fixture size (empty or above %d bytes)' % IRQ_FIXTURE_CAP)


def elf_entry_offset(data):
    """(virtual entry address, file offset of the entry word) of a big-endian ELF32 image, bounds-checked."""
    import struct
    if data[:4] != b'\x7fELF' or data[4] != 1 or data[5] != 2:
        fail('not a big-endian ELF32 image')
    entry, phoff = struct.unpack('>II', data[24:32])
    phentsize, phnum = struct.unpack('>HH', data[42:46])
    for index in range(phnum):
        base = phoff + index * phentsize
        kind, offset, vaddr, _paddr, filesz = struct.unpack('>IIIII', data[base:base + 20])
        if kind == 1 and vaddr <= entry < vaddr + filesz:
            position = offset + (entry - vaddr)
            if position + 4 <= len(data):
                return entry, position
    fail('ELF entry is not inside a loadable segment')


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


def tree_has_int_profile(tree):
    header = Path(tree) / 'include/gamecubicle/gamecubicle.h'
    return ('#define ' + INT_PROFILE_MACRO) in header.read_text()


def tree_has_alias_rule(tree):
    machine = Path(tree) / 'src/machine.c'
    return machine.is_file() and ALIAS_RULE_LABEL in machine.read_text(errors='replace')


def tree_workloads(tree):
    """The workload set this tree can run; the others are reported n/a, which is not a failure."""
    if not tree_has_int_profile(tree):
        return LEGACY_WORKLOADS
    return LEGACY_WORKLOADS + tuple(w for w in INT_WORKLOADS if w != GUEST_WORKLOAD or tree_has_alias_rule(tree))


def tree_not_applicable(tree):
    """Workloads of an int-profile tree that are skipped with the explicit not_applicable outcome."""
    if tree_has_int_profile(tree) and not tree_has_alias_rule(tree):
        return (GUEST_WORKLOAD,)
    return ()


def build_tree(tree, binary, seam=False, skip_int_guest=False):
    """Compile the driver against the tree's own sources and header.

    seam=True builds the separate int_isr binary: the same sources with the allocation-test macro
    (which is what carries the private test seams) and the tree's private src directory on the
    include path. It is built only for a tree that defines the int profile macro.
    skip_int_guest=True compiles the driver without the int_guest workload (a tree lacking the alias rule).
    """
    tree = Path(tree)
    sources = sorted((tree / 'src').glob('*.c'))
    if not (tree / 'include/gamecubicle/gamecubicle.h').is_file() or not sources:
        fail('tree lacks include/gamecubicle/gamecubicle.h or src/*.c')
    extra = ['-DBENCH_ISR_ONLY', '-DGC_TEST_ALLOCATIONS=1', '-I' + str(tree / 'src')] if seam else []
    if skip_int_guest:
        extra.append('-DBENCH_NO_INT_GUEST')
    result = command(['cc'] + FLAGS + extra + ['-I' + str(tree / 'include')] + sources + [DRIVER, '-o', binary],
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        fail('compile failed: ' + result.stdout[-2000:])


def parse_run(stdout, samples, expected):
    rows = {}
    for line in stdout.splitlines():
        row = json.loads(line)
        if (set(row) != {'workload', 'clock', 'samples', 'ns', 'retired_per_sample'} or
                row['workload'] not in expected or row['workload'] in rows or
                not isinstance(row['clock'], str) or row['samples'] != samples or
                not isinstance(row['ns'], list) or len(row['ns']) != samples or
                not all(type(v) is int and v >= 0 for v in row['ns']) or
                type(row['retired_per_sample']) is not int or row['retired_per_sample'] <= 0):
            fail('driver output shape')
        rows[row['workload']] = row
    if set(rows) != set(expected):
        fail('driver output lacks a workload')
    return rows


def run_driver(binary, fixture, si_fixture, irq_fixture, samples, expected):
    result = command([binary, fixture, '--samples', samples, '--si-fixture', si_fixture,
                      '--irq-fixture', irq_fixture], stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE, text=True)
    if result.returncode == 3:
        fail('workload drift: ' + result.stderr.strip())
    if result.returncode:
        fail('driver failed with status %d: %s' % (result.returncode, result.stderr.strip()))
    for line in result.stderr.splitlines():
        if line.startswith('BENCH_WARN'):
            print(line, file=sys.stderr)
    return parse_run(result.stdout, samples, expected)


def describe_host():
    version = command(['cc', '--version'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return '%s %s' % (platform.system(), platform.machine()), version.stdout.splitlines()[0].strip()


def benchmark(trees, fixture, si_fixture, irq_fixture, rounds, samples, work):
    binaries = []  # per tree: list of (binary, expected workload set)
    descriptions = []
    skipped = []  # per tree: workloads reported with the not_applicable outcome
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
        expected = tree_workloads(tree)
        binary = work / ('bench-' + label)
        not_applicable = tree_not_applicable(tree)
        build_tree(tree, binary, skip_int_guest=bool(not_applicable))
        skipped.append(not_applicable)
        runs = [(binary, tuple(w for w in expected if w != 'int_isr'))]
        if 'int_isr' in expected:
            seam_binary = work / ('bench-seam-' + label)
            build_tree(tree, seam_binary, seam=True)
            runs.append((seam_binary, ('int_isr',)))
        binaries.append(runs)
    pooled = [{name: {'clock': None, 'ns': [], 'retired': None} for name in expected_names(runs)}
              for runs in binaries]
    for _ in range(rounds):
        for index, runs in enumerate(binaries):  # interleaved A,B,A,B
            for binary, expected in runs:
                for name, row in run_driver(binary, fixture, si_fixture, irq_fixture, samples, expected).items():
                    slot = pooled[index][name]
                    if slot['clock'] not in (None, row['clock']) or slot['retired'] not in (None, row['retired_per_sample']):
                        fail('driver identity changed between rounds')
                    slot.update(clock=row['clock'], retired=row['retired_per_sample'])
                    slot['ns'].extend(row['ns'])
    for index, names in enumerate(skipped):
        for name in names:
            pooled[index][name] = {'outcome': NOT_APPLICABLE}
    return descriptions, pooled


def expected_names(runs):
    return [name for _, names in runs for name in names]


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
    not_applicable = {}  # machine-readable outcome per side; the result row stays None, which the verdict tool skips
    for index, slots in enumerate(pooled):
        label = 'AB'[index]
        summary[label] = {}
        for name in WORKLOADS:
            if name not in slots:
                summary[label][name] = None
                print('%s %s %8s' % (label, name.ljust(10), 'n/a'))
                continue
            if slots[name].get('outcome') == NOT_APPLICABLE:
                summary[label][name] = None
                not_applicable.setdefault(label, {})[name] = NOT_APPLICABLE
                print('%s %s %8s %s' % (label, name.ljust(10), 'n/a', NOT_APPLICABLE))
                continue
            row = summarize(slots[name])
            summary[label][name] = row
            print('%s %s %8d %11.1f %14.3f %17.3f %8d  %s' % (label, name.ljust(10), row['min_ns'],
                  row['median_ns'], row['ns_per_instruction_min'], row['ns_per_instruction_median'],
                  row['samples'], row['clock']))
    return {'host': host, 'compiler': compiler, 'flags': FLAGS, 'rounds': rounds, 'samples_per_round': samples,
            'trees': {'AB'[i]: text for i, text in enumerate(descriptions)}, 'results': summary,
            'outcomes': not_applicable}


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
    parser.add_argument('--si-fixture', type=Path, default=DEFAULT_SI_FIXTURE)
    parser.add_argument('--irq-fixture', type=Path, default=DEFAULT_IRQ_FIXTURE)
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
        pristine = command([binary, DEFAULT_FIXTURE, '--samples', MIN_SAMPLES, '--si-fixture', DEFAULT_SI_FIXTURE, '--irq-fixture', DEFAULT_IRQ_FIXTURE], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True)
        require(pristine.returncode == 0 and 'BENCH_DRIFT' not in pristine.stderr, 'pristine fixture not accepted')
        require(good[196:200] != bytes(4), 'drift control bytes already zero')
        # Offset 196 is the first word of compiled_main (0x80003110): zero is refused at retirement 4.
        corrupt = work / 'drift.elf'
        corrupt.write_bytes(good[:196] + bytes(4) + good[200:])
        drifted = command([binary, corrupt, '--samples', MIN_SAMPLES, '--si-fixture', DEFAULT_SI_FIXTURE, '--irq-fixture', DEFAULT_IRQ_FIXTURE], stdout=subprocess.PIPE,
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

        # 7. si_guest drift control: the first executed word of the compiled SI guest (its ELF entry) is
        #    zeroed and the pristine si fixture is accepted by the case-2 run above. int_ee0 runs the same
        #    fixture and shares the check; the driver reports the first drifting workload and exits 3.
        si_good = DEFAULT_SI_FIXTURE.read_bytes()
        entry_vaddr, entry_offset = elf_entry_offset(si_good)
        require(si_good[entry_offset:entry_offset + 4] != bytes(4), 'si control word already zero')
        si_corrupt = work / 'si-drift.elf'
        si_corrupt.write_bytes(si_good[:entry_offset] + bytes(4) + si_good[entry_offset + 4:])
        drifted = command([binary, DEFAULT_FIXTURE, '--samples', MIN_SAMPLES, '--si-fixture', si_corrupt, '--irq-fixture', DEFAULT_IRQ_FIXTURE],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        require(drifted.returncode == 3 and 'BENCH_DRIFT si_guest ' in drifted.stderr,
                'si drift fixture not detected: status %d %s' % (drifted.returncode, drifted.stderr))
        cases += 1

        # 8. n/a control: a tree without the profile macro runs only the legacy set, which is not an error;
        #    the int rows are printed n/a and the legacy row shape is unchanged (parse_run refuses an int row
        #    from such a tree, and accepts the legacy rows of the real driver).
        bare = work / 'bare-tree' / 'include/gamecubicle'
        bare.mkdir(parents=True)
        (bare / 'gamecubicle.h').write_text('#define GC_PROFILE "synthetic-integer-1"\n')
        require(tree_workloads(bare.parent.parent) == LEGACY_WORKLOADS, 'bare tree workload set')
        (bare / 'gamecubicle.h').write_text('#define GC_HOMEBREW_INT_PROFILE "homebrew-int-1"\n')
        require(tree_workloads(bare.parent.parent) == LEGACY_WORKLOADS + ('int_ee0', 'int_isr') and
                tree_not_applicable(bare.parent.parent) == (GUEST_WORKLOAD,), 'int tree without alias rule workload set')
        (bare.parent.parent / 'src').mkdir()
        (bare.parent.parent / 'src/machine.c').write_text('/* label ' + ALIAS_RULE_LABEL + ' */\n')
        require(tree_workloads(bare.parent.parent) == LEGACY_WORKLOADS + INT_WORKLOADS and
                tree_not_applicable(bare.parent.parent) == (), 'int tree with alias rule workload set')
        live = command([binary, DEFAULT_FIXTURE, '--samples', MIN_SAMPLES, '--si-fixture', DEFAULT_SI_FIXTURE, '--irq-fixture', DEFAULT_IRQ_FIXTURE],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        expected = tree_workloads(ROOT)
        rows = parse_run(live.stdout, MIN_SAMPLES, tuple(w for w in expected if w != 'int_isr'))
        for name in ('surface', 'store_loop'):
            require(set(rows[name]) == {'workload', 'clock', 'samples', 'ns', 'retired_per_sample'},
                    'legacy row shape changed for ' + name)
        require(rows['surface']['retired_per_sample'] == 1629 and
                rows['store_loop']['retired_per_sample'] == 200 * 4096, 'legacy retired counts changed')
        try:
            parse_run(live.stdout, MIN_SAMPLES, ('surface', 'store_loop'))
            require(False, 'an unexpected workload row was accepted')
        except BenchFail as error:
            require('driver output shape' in str(error), 'wrong refusal of an unexpected row: ' + str(error))
        pooled = [{name: {'clock': 'c', 'ns': [5] * 9, 'retired': 3} for name in LEGACY_WORKLOADS}]
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            report(['working tree'], pooled, 1, MIN_SAMPLES)
        lines = sink.getvalue().splitlines()
        for name in INT_WORKLOADS:
            require(any(line.startswith('A %s' % name) and line.endswith('n/a') for line in lines),
                    'n/a row missing for ' + name)
        require(all(any(line.startswith('A %s' % name) and 'n/a' not in line for line in lines)
                    for name in LEGACY_WORKLOADS), 'legacy rows missing numbers')
        cases += 1

        # 9. int_isr drift control (only for a tree that has the profile and the private seam): the seam
        #    binary accepts the pristine storm and refuses a zeroed handler word with exit 3.
        if tree_has_int_profile(ROOT):
            seam = work / 'bench-selftest-seam'
            build_tree(ROOT, seam, seam=True)
            args = [seam, DEFAULT_FIXTURE, '--samples', MIN_SAMPLES, '--si-fixture', DEFAULT_SI_FIXTURE, '--irq-fixture', DEFAULT_IRQ_FIXTURE]
            pristine = command(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            require(pristine.returncode == 0, 'pristine int_isr not accepted: ' + pristine.stderr)
            drifted = command(args + ['--corrupt-handler'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            require(drifted.returncode == 3 and 'BENCH_DRIFT int_isr ' in drifted.stderr,
                    'int_isr drift not detected: status %d %s' % (drifted.returncode, drifted.stderr))
            cases += 1
            # 10. Exact entries per sample (review finding IN-02): a three-instruction handler keeps the retired
            #     count valid but changes the number of delivered entries, which the exact check refuses; the
            #     binary without the int_isr workload refuses the handler controls instead of ignoring them.
            short = command(args + ['--short-handler'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            require(short.returncode == 3 and 'BENCH_DRIFT int_isr ' in short.stderr and 'retired=4096 ' in short.stderr,
                    'int_isr entry-count drift not detected: status %d %s' % (short.returncode, short.stderr))
            plain = command([binary, DEFAULT_FIXTURE, '--samples', MIN_SAMPLES, '--si-fixture', DEFAULT_SI_FIXTURE,
                             '--irq-fixture', DEFAULT_IRQ_FIXTURE, '--short-handler'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            require(plain.returncode == 2 and 'BENCH_ARGS' in plain.stderr and not plain.stdout,
                    'the non-seam binary accepted a handler control: status %d' % plain.returncode)
            cases += 1
        else:
            print('BENCH_CASE_SKIPPED int_isr drift control (tree has no int profile)', file=sys.stderr)

        # 11. int_guest controls (normal binary, no private seam): the pristine admitted guest is accepted (the exact
        #     entry check of the oracle counters passes); a zeroed first guest word, a handler vector replaced by a
        #     bare rfi (the retired counts stay exact but the entries multiply, so only the entry check can catch it)
        #     and a driver that expects one entry too many are each refused as BENCH_DRIFT int_guest with exit 3.
        if tree_has_int_profile(ROOT):
            irq_good = DEFAULT_IRQ_FIXTURE.read_bytes()
            entry_vaddr, entry_offset = elf_entry_offset(irq_good)
            require(irq_good[entry_offset:entry_offset + 4] != bytes(4), 'irq control word already zero')
            import struct
            vector_offset = None
            phoff = struct.unpack('>I', irq_good[28:32])[0]
            phentsize, phnum = struct.unpack('>HH', irq_good[42:46])
            for index in range(phnum):
                base = phoff + index * phentsize
                kind, offset, vaddr = struct.unpack('>III', irq_good[base:base + 12])
                if kind == 1 and vaddr == 0x80000500:
                    vector_offset = offset
            require(vector_offset is not None and irq_good[vector_offset:vector_offset + 4] != bytes.fromhex('4c000064'),
                    'external vector word not found or already a bare rfi')
            irq_zero = work / 'irq-zero.elf'
            irq_zero.write_bytes(irq_good[:entry_offset] + bytes(4) + irq_good[entry_offset + 4:])
            irq_rfi = work / 'irq-rfi.elf'
            irq_rfi.write_bytes(irq_good[:vector_offset] + bytes.fromhex('4c000064') + irq_good[vector_offset + 4:])
            args = [binary, DEFAULT_FIXTURE, '--samples', MIN_SAMPLES, '--si-fixture', DEFAULT_SI_FIXTURE]
            pristine = command(args + ['--irq-fixture', DEFAULT_IRQ_FIXTURE], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True)
            require(pristine.returncode == 0 and 'BENCH_DRIFT' not in pristine.stderr and
                    '"workload":"int_guest"' in pristine.stdout, 'pristine int_guest not accepted: ' + pristine.stderr)
            for label, extra in (('zeroed entry word', ['--irq-fixture', irq_zero]),
                                 ('bare rfi handler vector', ['--irq-fixture', irq_rfi]),
                                 ('wrong expected entry count', ['--irq-fixture', DEFAULT_IRQ_FIXTURE, '--irq-expect-wrong'])):
                drifted = command(args + extra, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                require(drifted.returncode == 3 and 'BENCH_DRIFT int_guest ' in drifted.stderr,
                        'int_guest drift not detected (%s): status %d %s' % (label, drifted.returncode, drifted.stderr))
            missing = command(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            require(missing.returncode == 2 and 'BENCH_ARGS' in missing.stderr and not missing.stdout,
                    'a missing --irq-fixture was accepted')
            cases += 1
            print('BENCH_CASE int_guest entry check and drift controls ok', file=sys.stderr)
        else:
            print('BENCH_CASE_SKIPPED int_guest controls (tree has no int profile)', file=sys.stderr)

        # 12. The frozen verdict tool ignores an extra candidate-side row: the verdict over the same six candidate
        #     files with and without an int_guest row is byte-identical (decision line, table and exit decision).
        import bench_verdict
        retired = {'surface': 1629, 'store_loop': 819200, 'si_guest': 262144, 'int_ee0': 262144, 'int_isr': 262144,
                   'int_guest': 51351300}

        def candidate_docs_text(index, extra=False):
            def build(i):
                a = {'surface': 100000 + 7 * i, 'store_loop': 1000000 + 7 * i, 'si_guest': 100000 + 7 * i,
                     'int_ee0': None, 'int_isr': None}
                b = {'surface': 100000 + 7 * i, 'store_loop': 1000000 + 7 * i, 'si_guest': 100000 + 7 * i,
                     'int_ee0': 100000 + 7 * i, 'int_isr': 100000 + 7 * i}
                if extra:
                    b['int_guest'] = 900000000 + i
                return bench_verdict.synth({'A': bench_verdict.BASELINE_TREE, 'B': bench_verdict.CANDIDATE_TREE}, a, b,
                                           retired=retired)
            return build(index)

        def candidate_docs(extra):
            return bench_verdict.files(lambda i: candidate_docs_text(i, extra))

        verdicts = []
        for extra in (False, True, 'not_applicable'):
            buffer = io.StringIO()
            constants = bench_verdict.frozen()
            candidates = candidate_docs(extra is True)
            if extra == 'not_applicable':
                texts = []
                for index in range(6):
                    doc = json.loads(candidate_docs_text(index))
                    doc['results']['A']['int_guest'] = None
                    doc['outcomes'] = {'A': {'int_guest': 'not_applicable'}}
                    texts.append(json.dumps(doc))
                candidates = bench_verdict.files(lambda i: texts[i])
            decision, details = bench_verdict.judge(bench_verdict.aa_docs(), candidates, constants)
            with contextlib.redirect_stdout(buffer):
                bench_verdict.report(decision, details, constants)
            verdicts.append((decision, buffer.getvalue()))
        require(verdicts[0][0] == 'proceed' and verdicts[0] == verdicts[1] == verdicts[2],
                'the verdict differs with an extra int_guest row or a not_applicable record')
        cases += 1
        print('BENCH_CASE verdict ignores extra row (identical report with and without int_guest, and with a '
              'not_applicable record)', file=sys.stderr)

        # 13. Baseline-side skip: a tree that has the int macro but not the physical RAM alias rule (a copy of this
        #     tree with the rule's label renamed stands for an older rev) must not run int_guest. The driver is built
        #     without the workload, the run succeeds (no drift, exit 0), the other rows are present, and the summary
        #     records the explicit not_applicable outcome while the result row stays None for the verdict tool.
        old = work / 'old-tree'
        shutil.copytree(ROOT / 'include', old / 'include')
        shutil.copytree(ROOT / 'src', old / 'src')
        machine_text = (old / 'src/machine.c').read_text()
        require(ALIAS_RULE_LABEL in machine_text, 'alias rule label missing from src/machine.c')
        (old / 'src/machine.c').write_text(machine_text.replace(ALIAS_RULE_LABEL, 'mem_phys_alias_renamed'))
        require(tree_has_int_profile(old) and not tree_has_alias_rule(old) and
                tree_not_applicable(old) == (GUEST_WORKLOAD,) and GUEST_WORKLOAD not in tree_workloads(old),
                'old tree is not classified as lacking the alias rule')
        old_out = work / 'old-out.json'
        result = invoke('--tree', old, '--tree', ROOT, '--rounds', '1', '--json-out', old_out)
        require(result.returncode == 0 and 'BENCH_DRIFT' not in result.stderr,
                'baseline-side skip failed: status %d %s' % (result.returncode, result.stderr))
        summary = json.loads(old_out.read_text())
        require(summary['results']['A']['int_guest'] is None and
                summary['outcomes'] == {'A': {'int_guest': NOT_APPLICABLE}} and
                summary['results']['B']['int_guest'] is not None and
                all(summary['results']['A'][w] is not None for w in ('surface', 'store_loop', 'si_guest', 'int_ee0', 'int_isr')),
                'baseline-side int_guest was not reported not_applicable')
        require('A int_guest' in result.stdout and NOT_APPLICABLE in result.stdout, 'not_applicable row not printed')
        skip_binary = work / 'bench-selftest-skip'
        build_tree(old, skip_binary, skip_int_guest=True)
        run = command([skip_binary, DEFAULT_FIXTURE, '--samples', MIN_SAMPLES, '--si-fixture', DEFAULT_SI_FIXTURE,
                       '--irq-fixture', DEFAULT_IRQ_FIXTURE], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        require(run.returncode == 0 and 'int_guest' not in run.stdout, 'the skip binary ran int_guest')
        cases += 1
        print('BENCH_CASE baseline-side int_guest skip (not_applicable, no drift)', file=sys.stderr)
    print('BENCH_SELFTEST_PASS cases=%d' % cases)


def main(argv):
    args = parse_arguments(argv)
    if args.self_test:
        self_test()
        return
    validate_arguments(args.trees, args.samples, args.rounds, args.json_out)
    check_fixture(args.fixture)
    check_si_fixture(args.si_fixture)
    check_irq_fixture(args.irq_fixture)
    with tempfile.TemporaryDirectory(prefix='gamecubicle-bench-') as name:
        descriptions, pooled = benchmark(args.trees, args.fixture, args.si_fixture, args.irq_fixture, args.rounds, args.samples, Path(name))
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
