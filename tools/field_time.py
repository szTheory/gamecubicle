#!/usr/bin/env python3
"""Measure time per field on this host with an admitted DOL. See docs/field-timing.md.

python3 -I tools/field_time.py [--workload relay|anarch] [--require-host CLASS] [--json-out PATH]
python3 -I tools/field_time.py --self-test

Builds tools/field_time.c with the core sources outside the repository, replays the
committed pad tape of the workload (relay unless named), checks every frame, and prints
a summary and one FIELD_TIME_RECORD line. The host class is derived from observed facts
and cannot be set; an emulator that does not name itself is not detected. Not part of
tools/check.py or CTest.

Exit: 0 ran, 1 harness failure, 2 usage, 3 workload drift, 4 host differs from
--require-host. A slow result never changes the exit status.
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench  # FLAGS, command, clean_environment, json_out_allowed

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / 'tools/field_time.c'
SCHEMA = 'gamecubicle.field-time/1'
# The driver sets the profile and holds its own DOL and row caps; dol_cap here is the same figure.
WORKLOADS = {
    'relay': {
        'name': 'relay',
        'dol': 'fixtures/vector-relay/game.dol',
        'dol_sha256': '1c2d21d73b03721866c35b5119aa0e06bb1f708e782af0dc4347540a122b4c5e',
        'dol_cap': 32768,
        'tape': 'fixtures/vector-relay/frames.tsv',  # the driver reads it as it is
        'profile': 'homebrew-paired-1',
        'fields_per_pass': 309,
        'passes': 3,
        'timeout': 600,
    },
    'anarch': {
        'name': 'anarch',
        'dol': 'fixtures/anarch/anarch.dol',
        'dol_sha256': 'bd89730a3740fe69292116c09f33f6dc07a5b9aba5adba4323b0a9aafb9e10f5',  # record.json
        'dol_cap': 262144,
        'tape': 'fixtures/anarch/tape.txt',
        'table': 'fixtures/anarch/expected.tsv',  # one digest per game frame, drawn by the host build
        'segment': 'coverage',
        'segment_frames': 2781,
        'profile': 'homebrew-cpu-1',
        'fields_per_pass': 5562,  # two for each game frame of the segment
        'passes': 1,
        'timeout': 1800,  # a slow host has to finish: slowness is a result, not a failure
    },
}
TAPE_CAP = 1 << 20  # each tape and table file
TAPE_LINE = re.compile(r'([1-9][0-9]{0,4}) (?:(none)|([0-9a-f]{4})(?: ([0-9a-f]{2}) ([0-9a-f]{2}))?)')
FIELD_WORK = 2702700
BUDGET_NS = 16683333  # 1001/60000 s
TCG_SIGNATURE = b'TCGTCGTCGTCG'  # CPUID leaf 0x40000000 under QEMU's TCG emulator
BUILD_TIMEOUT = 600
TARGETS = ('steam-deck', 'linux-x86_64')
ARRAYS = ('advance_ns', 'read_ns', 'cpu_ns')
DRIVER_KEYS = frozenset(('pass', 'clock', 'cpu_clock', 'rows', 'instructions_per_field') + ARRAYS)


class FieldTimeStop(Exception):
    def __init__(self, message, status=1):
        super().__init__(message)
        self.status = status


def fail(message):
    raise FieldTimeStop('FIELD_TIME_FAIL: ' + message)


# Host facts and classification.

def read_text(path):
    """The file's text, or empty text when it is missing or unreadable."""
    try:
        with open(path, 'rb') as handle:
            return handle.read(1 << 20).decode('utf-8', 'replace')
    except OSError:
        return ''


def one_line(text):
    return ' '.join(text.split())[:200]


def pretty_name(path):
    for line in read_text(path).splitlines():
        key, separator, value = line.partition('=')
        if separator and key == 'PRETTY_NAME':
            return one_line(value.strip().strip('"\''))
    return ''


def cpuinfo_facts(text):
    """(brand, hypervisor) from /proc/cpuinfo; each is empty text when the line is absent."""
    brand = hypervisor = ''
    for line in text.splitlines():
        key, separator, value = line.partition(':')
        key = key.strip()
        if separator and key == 'model name' and not brand:
            brand = one_line(value)
        elif separator and key == 'flags' and not hypervisor:
            hypervisor = 'yes' if 'hypervisor' in value.split() else 'no'
    return brand, hypervisor


def darwin_brand():
    try:
        result = bench.command(['sysctl', '-n', 'machdep.cpu.brand_string'], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True)
    except (OSError, ValueError, subprocess.SubprocessError):
        return ''
    return '' if result.returncode else one_line(result.stdout)


def collect_facts():
    """Observed host facts. A fact that cannot be read is empty text; this never raises."""
    brand, hypervisor = cpuinfo_facts(read_text('/proc/cpuinfo'))
    system = platform.system()
    if system == 'Darwin':
        brand = darwin_brand()
    cpufreq = '/sys/devices/system/cpu/cpu0/cpufreq/'
    return {
        'system': system,
        'machine': platform.machine(),
        'brand': brand,
        'hypervisor': hypervisor,
        'maps': read_text('/proc/self/maps'),
        'signature': b'',  # only a built binary can read it; see cpuid_signature
        'dmi_vendor': one_line(read_text('/sys/class/dmi/id/sys_vendor')),
        'dmi_product': one_line(read_text('/sys/class/dmi/id/product_name')),
        'governor': one_line(read_text(cpufreq + 'scaling_governor')),
        'epp': one_line(read_text(cpufreq + 'energy_performance_preference')),
        'container_os': pretty_name('/etc/os-release'),
        'host_os': pretty_name('/run/host/etc/os-release'),
    }


def translation_marker(brand, maps):
    """True when a known translator or emulator names itself. Silence does not prove hardware."""
    return any(mark in brand for mark in ('VirtualApple', 'QEMU')) or any(mark in maps for mark in ('rosetta', 'qemu'))


def classify(facts):
    """(host class, reason); the reason is None for a target class."""
    brand = facts['brand']
    if facts['system'] != 'Linux':
        return 'not-a-target', 'darwin' if facts['system'] == 'Darwin' else 'os'
    if facts['machine'] not in ('x86_64', 'amd64'):
        return 'not-a-target', 'arch'
    if translation_marker(brand, facts['maps']) or facts['signature'] == TCG_SIGNATURE:
        return 'not-a-target', 'translated'
    if (facts['dmi_vendor'] == 'Valve' and facts['dmi_product'] in ('Jupiter', 'Galileo') and 'AMD' in brand
            and facts['hypervisor'] == 'no'):
        return 'steam-deck', None
    if 'Custom APU' in brand:
        return 'not-a-target', 'deck-unconfirmed'
    vendor = brand.upper()
    if 'AMD' in vendor or 'INTEL' in vendor:
        return 'linux-x86_64', None
    return 'not-a-target', 'unknown-cpu'


# Workload identity, build and run.

def read_capped(path, cap, what):
    with open(path, 'rb') as handle:
        data = handle.read(cap + 1)
    if not data or len(data) > cap:
        fail('%s size (empty or above %d bytes)' % (what, cap))
    return data


def check_dol(path, workload):
    if hashlib.sha256(read_capped(path, workload['dol_cap'], 'DOL')).hexdigest() != workload['dol_sha256']:
        fail('DOL SHA-256 differs from the workload table')


def segment_pads(text, workload):
    """(none, buttons, stick_x, stick_y) for each game frame of the workload's segment of an Anarch tape."""
    pads, current = [], None
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith('= '):
            current = line[2:]
        elif not line.startswith('#') and current == workload['segment']:
            match = TAPE_LINE.fullmatch(line)
            if not match or len(pads) + int(match[1]) > workload['segment_frames']:
                fail('tape line %d: not "count buttons [stickX stickY]", or too many frames' % number)
            pad = (1, 0, 128, 128) if match[2] else (0, int(match[3], 16), int(match[4] or '80', 16),
                                                     int(match[5] or '80', 16))
            pads += [pad] * int(match[1])
    return pads


def segment_digests(text, segment):
    """The frame digests of one segment of the table, in frame order."""
    digests = []
    for line in text.splitlines():
        fields = line.split('\t')
        if line.startswith('#') or fields[0] != segment:
            continue
        if len(fields) != 7 or fields[1] != str(len(digests)) or not re.fullmatch('[0-9a-f]{16}', fields[2]):
            fail('table row of frame %d' % len(digests))
        digests.append(fields[2])
    return digests


def driver_rows(workload, work):
    """The file the driver replays. The relay tape already is one. For anarch, one line per game frame is written
    from the tape and the table: none, buttons, stick bytes and the expected digest."""
    tape = ROOT / workload['tape']
    if 'table' not in workload:
        return tape
    pads = segment_pads(read_capped(tape, TAPE_CAP, 'tape').decode('ascii'), workload)
    digests = segment_digests(read_capped(ROOT / workload['table'], TAPE_CAP, 'table').decode('ascii'),
                              workload['segment'])
    if len(pads) != workload['segment_frames'] or len(digests) != workload['segment_frames']:
        fail('segment %s has %d tape frames and %d table rows, not %d' %
             (workload['segment'], len(pads), len(digests), workload['segment_frames']))
    frames = list(zip(pads, digests))[:workload['fields_per_pass'] // 2]
    rows = work / 'frames.txt'
    rows.write_text(''.join('%d %d %d %d %s\n' % (pad + (digest,)) for pad, digest in frames))
    return rows


def require_compiler(lookup=shutil.which):
    cc = lookup('cc')
    if cc is None:
        fail('no C compiler named cc on PATH; docs/field-timing.md lists what a host needs '
             '(on a Steam Deck, run its Distrobox steps)')
    return cc


def compiler_line(cc):
    result = bench.command([cc, '--version'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = result.stdout.splitlines()
    if result.returncode or not lines:
        fail('cc --version failed')
    return lines[0].strip()


def build_driver(cc, work):
    binary = work / 'field_time'
    sources = sorted((ROOT / 'src').glob('*.c'))
    result = bench.command([cc] + bench.FLAGS + ['-I' + str(ROOT / 'include')] + sources + [DRIVER, '-o', binary],
                           timeout=BUILD_TIMEOUT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        fail('compile failed: ' + result.stdout[-2000:])
    return binary


def cpuid_signature(binary):
    """What the built driver reads at CPUID leaf 0x40000000; empty off x86."""
    result = bench.command([binary, '--cpuid-signature'], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True)
    if result.returncode:
        fail('driver CPUID probe status %d' % result.returncode)
    return bytes.fromhex(result.stdout.strip())


def count(value):
    return type(value) is int and value >= 0


def parse_passes(stdout, workload):
    passes, fields = workload['passes'], workload['fields_per_pass']
    rows = [json.loads(line) for line in stdout.splitlines()]
    if len(rows) != passes:
        fail('driver output shape')
    for number, row in enumerate(rows, 1):
        if (not isinstance(row, dict) or set(row) != DRIVER_KEYS or
                not count(row['pass']) or row['pass'] != number or
                not count(row['rows']) or row['rows'] != fields or
                not count(row['instructions_per_field']) or row['instructions_per_field'] != FIELD_WORK or
                any(not isinstance(row[key], str) or row[key] != rows[0][key] for key in ('clock', 'cpu_clock')) or
                any(not isinstance(row[key], list) or len(row[key]) != fields or
                    not all(count(value) for value in row[key]) for key in ARRAYS)):
            fail('driver output shape')
    return rows


def run_driver(binary, workload, dol, rows):
    result = bench.command([binary, workload['name'], dol, rows, workload['passes']], timeout=workload['timeout'],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode == 3:
        raise FieldTimeStop(result.stderr.strip(), 3)
    if result.returncode:
        fail('driver status %d: %s' % (result.returncode, result.stderr.strip()))
    return parse_passes(result.stdout, workload)


# Record.

def percentile(values, percent):
    """Nearest rank."""
    ordered = sorted(values)
    return ordered[(percent * len(ordered) + 99) // 100 - 1]


def over_budget(values):
    return sum(value > BUDGET_NS for value in values)


def milliseconds(ns):
    return round(ns / 1e6, 3)


def verdict(p95_ms):
    """At or above the budget is a miss, judged on the figure as the record prints it."""
    return 'miss' if p95_ms >= milliseconds(BUDGET_NS) else 'pass'


def load_average():
    try:
        return round(os.getloadavg()[0], 2)
    except (AttributeError, OSError):
        return None


def git_state():
    """(commit, dirty), or ('unknown', None) when git cannot answer."""
    answers = []
    for args in (['rev-parse', 'HEAD'], ['status', '--porcelain']):
        try:
            result = bench.command(['git', '--no-optional-locks', '-C', ROOT] + args, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True)
        except (OSError, ValueError, subprocess.SubprocessError):
            return 'unknown', None
        if result.returncode:
            return 'unknown', None
        answers.append(result.stdout.strip())
    commit, changes = answers
    return (commit, bool(changes)) if len(commit) == 40 else ('unknown', None)


def build_inputs_digest():
    # C files only: ignored desktop and editor files are not build inputs, and dirty does not report them.
    paths = [path for name in ('src', 'include') for path in (ROOT / name).rglob('*.[ch]') if path.is_file()]
    paths += [DRIVER, ROOT / 'devkit/include/gc_result.h', ROOT / 'tools/field_time.py']
    digest = hashlib.sha256()
    for relative, path in sorted((path.relative_to(ROOT).as_posix(), path) for path in paths):
        data = path.read_bytes()
        digest.update(('%s\0%d\0' % (relative, len(data))).encode() + data)
    return digest.hexdigest()


def make_record(workload, facts, loads, cpus, provenance, passes):
    """(record, per-field arrays). Every key of the record is written out here: nothing else is emitted."""
    host_class, reason = classify(facts)
    per_field = {key: [value for row in passes for value in row[key]] for key in ARRAYS}
    fields = [advance + read for advance, read in zip(per_field['advance_ns'], per_field['read_ns'])]
    before, after = loads
    quiet = None if None in (before, after, cpus) else max(before, after) <= cpus / 4
    record = {
        'schema': SCHEMA,
        'host_class': host_class,
        'host_reason': reason,
        'cpu_brand': facts['brand'] or None,
        'logical_cpus': cpus,
        'virtualized': facts['hypervisor'] == 'yes' if facts['hypervisor'] else None,
        'dmi_product': (facts['dmi_product'] or None) if facts['dmi_vendor'] == 'Valve' else None,
        'governor': facts['governor'] or None,
        'epp': facts['epp'] or None,
        'load_before': before,
        'load_after': after,
        'quiet': quiet,
        'container_os': facts['container_os'] or None,
        'host_os': facts['host_os'] or None,
        'commit': provenance['commit'],
        'dirty': provenance['dirty'],
        'build_inputs_sha256': provenance['build_inputs_sha256'],
        'compiler': provenance['compiler'],
        'flags': list(bench.FLAGS),
        'clock': passes[0]['clock'],
        'cpu_clock': passes[0]['cpu_clock'],
        'workload': workload['name'],
        'dol': workload['dol'],
        'dol_sha256': workload['dol_sha256'],
        'tape_sha256': provenance['tape_sha256'],
        'profile': workload['profile'],
        'fields_per_pass': workload['fields_per_pass'],
        'passes': len(passes),
        'timed_fields': len(fields),
        'instructions_per_field': passes[0]['instructions_per_field'],
        'p50_ms': milliseconds(percentile(fields, 50)),
        'p95_ms': milliseconds(percentile(fields, 95)),
        'p99_ms': milliseconds(percentile(fields, 99)),
        'max_ms': milliseconds(max(fields)),
        'advance_p95_ms': milliseconds(percentile(per_field['advance_ns'], 95)),
        'read_p95_ms': milliseconds(percentile(per_field['read_ns'], 95)),
        'cpu_p95_ms': milliseconds(percentile(per_field['cpu_ns'], 95)),
        'pass_p95_ms': [milliseconds(percentile([a + r for a, r in zip(row['advance_ns'], row['read_ns'])], 95))
                        for row in passes],
        'over_budget_fields': over_budget(fields),
    }
    return record, per_field


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def report(record):
    print('field time, %(workload)s: %(timed_fields)d timed fields (passes: %(passes)d, fields per pass: '
          '%(fields_per_pass)d)' % record)
    print('  field ms        p50 %(p50_ms).3f  p95 %(p95_ms).3f  p99 %(p99_ms).3f  max %(max_ms).3f' % record)
    print('  p95 ms          advance %(advance_p95_ms).3f  read %(read_p95_ms).3f  thread CPU %(cpu_p95_ms).3f' % record)
    print('  pass p95 ms     ' + '  '.join('%.3f' % value for value in record['pass_p95_ms']))
    print('  over %.3f ms  %d of %d fields' % (BUDGET_NS / 1e6, record['over_budget_fields'], record['timed_fields']))
    print('  p95 against %.3f ms: %s' % (BUDGET_NS / 1e6, verdict(record['p95_ms'])))
    if record['host_class'] == 'not-a-target':
        print('This host is not a target (%s): these figures are not a target result.' % record['host_reason'])


def announce_host(facts, required):
    """Print the FIELD_TIME_HOST line, then stop when the class is not the required one."""
    host_class, reason = classify(facts)
    print('FIELD_TIME_HOST class=%s reason=%s brand=%s' % (host_class, reason or 'none', facts['brand'] or 'unknown'),
          flush=True)
    if required and required != host_class:
        raise FieldTimeStop('FIELD_TIME_HOST_MISMATCH: required %s, this host is %s' % (required, host_class), 4)


def measure(options):
    if options.json_out is not None:
        if not bench.json_out_allowed(options.json_out):
            fail('--json-out must be outside the repository or under build/ or build-*/')
        if options.json_out.is_dir():
            fail('--json-out is a directory')
    workload = WORKLOADS[options.workload or 'relay']
    dol, tape = ROOT / workload['dol'], ROOT / workload['tape']
    check_dol(dol, workload)
    facts = collect_facts()
    announce_host(facts, options.require_host)
    cc = require_compiler()
    commit, dirty = git_state()
    provenance = {'commit': commit, 'dirty': dirty, 'build_inputs_sha256': build_inputs_digest(),
                  'compiler': compiler_line(cc),
                  'tape_sha256': hashlib.sha256(read_capped(tape, TAPE_CAP, 'tape')).hexdigest()}
    load_before = load_average()
    with tempfile.TemporaryDirectory(prefix='gamecubicle-field-time-') as name:
        rows = driver_rows(workload, Path(name))
        binary = build_driver(cc, Path(name))
        # An emulated host can look native until CPUID is read, which takes a built binary.
        probed = dict(facts, signature=cpuid_signature(binary))
        if classify(probed) != classify(facts):
            announce_host(probed, options.require_host)
        facts = probed
        passes = run_driver(binary, workload, dol, rows)
    record, per_field = make_record(workload, facts, (load_before, load_average()), os.cpu_count(), provenance,
                                    passes)
    # Print before writing: a failed write must not lose the measurement.
    report(record)
    print('FIELD_TIME_RECORD ' + compact(record), flush=True)
    if options.json_out is not None:
        options.json_out.parent.mkdir(parents=True, exist_ok=True)
        options.json_out.write_text(compact(dict(record, per_field=per_field)) + '\n')


# Self-test: named cases with negative controls, run through the code above.

RECORD_KEYS = frozenset((
    'schema', 'host_class', 'host_reason', 'cpu_brand', 'logical_cpus', 'virtualized', 'dmi_product', 'governor',
    'epp', 'load_before', 'load_after', 'quiet', 'container_os', 'host_os', 'commit', 'dirty',
    'build_inputs_sha256', 'compiler', 'flags', 'clock', 'cpu_clock', 'workload', 'dol', 'dol_sha256',
    'tape_sha256', 'profile', 'fields_per_pass', 'passes', 'timed_fields', 'instructions_per_field', 'p50_ms',
    'p95_ms', 'p99_ms', 'max_ms', 'advance_p95_ms', 'read_p95_ms', 'cpu_p95_ms', 'pass_p95_ms',
    'over_budget_fields'))
SELF_TEST_NAMES = (
    'translated_rosetta', 'darwin_arm64', 'linux_aarch64', 'translated_qemu', 'linux_x86_64_amd_intel',
    'steam_deck_and_unconfirmed', 'deck_dmi_translated', 'require_host_mismatch_exit4',
    'dol_flipped_byte_refused_before_build', 'tape_changed_hex_exit3', 'tape_changed_input_exit3',
    'percentile_and_budget_boundary', 'json_out_inside_repo_refused', 'record_key_allow_list',
    'missing_compiler_names_the_document', 'emulator_cpuid_signature', 'emulated_host_refused_before_timing',
    'json_out_failure_keeps_the_record', 'build_inputs_are_the_c_files', 'record_figures',
    'bad_driver_output_refused', 'driver_failure_exit1', 'anarch_dol_flipped_byte_refused_before_build',
    'anarch_expected_digest_exit3')
ROSETTA_MAP = '7ffff7fc0000-7ffff7fc1000 r-xp 00000000 00:00 0    /run/rosetta/rosetta\n'
DECK_BRAND = 'AMD Custom APU 0405'
EPYC_BRAND = 'AMD EPYC 7763 64-Core Processor'


def require(ok, what='expectation not met'):
    if not ok:
        raise AssertionError(what)


def synthetic_facts(**changes):
    """A Linux x86-64 host with raw strings; classification reads them as it reads observed ones."""
    facts = {'system': 'Linux', 'machine': 'x86_64', 'brand': '', 'hypervisor': 'no',
             'maps': '55d0c0000000-55d0c0001000 r-xp 00000000 08:01 42    /usr/bin/python3\n', 'signature': b'',
             'dmi_vendor': '', 'dmi_product': '', 'governor': '', 'epp': '', 'container_os': '', 'host_os': ''}
    facts.update(changes)
    return facts


def expect_class(expected, **changes):
    got = classify(synthetic_facts(**changes))
    require(got == expected, 'classified %s, expected %s for %s' % (got, expected, changes))


@contextlib.contextmanager
def replaced(name, value):
    """Replace one module name for the duration of a case."""
    saved = globals()[name]
    globals()[name] = value
    try:
        yield
    finally:
        globals()[name] = saved


def run_main(argv):
    """(status, stdout, stderr) of main(argv)."""
    out, err = io.StringIO(), io.StringIO()
    status = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            main(argv)
        except SystemExit as stop:
            status = stop.code
    return status, out.getvalue(), err.getvalue()


def never_build(cc, work):
    raise AssertionError('a build was started')


def changed_workload(name, **changes):
    """Replace keys of one workload for the duration of a case."""
    return replaced('WORKLOADS', dict(WORKLOADS, **{name: dict(WORKLOADS[name], **changes)}))


def edited_tape(work, name, column, edit):
    """A copy of the tape with one column of row 2 changed."""
    lines = (ROOT / WORKLOADS['relay']['tape']).read_text().split('\n')
    columns = lines[1].split(' ')
    require(len(columns) == 13, 'tape column count')
    changed = edit(columns[column])
    require(changed != columns[column], 'the tape edit changed nothing')
    columns[column] = changed
    lines[1] = ' '.join(columns)
    path = work / name
    path.write_text('\n'.join(lines))
    return path


def built_driver(work):
    """The real driver, built once per self-test."""
    binary = work / 'field_time'
    if not binary.is_file():
        build_driver(require_compiler(), work)
    return binary


def synthetic_passes(name='relay'):
    """Driver rows in which every array of a pass counts up from a base of that pass."""
    workload = WORKLOADS[name]
    return [{'clock': 'CLOCK_MONOTONIC', 'cpu_clock': 'CLOCK_THREAD_CPUTIME_ID',
             'instructions_per_field': FIELD_WORK,
             **{key: [1000000 * number + field for field in range(workload['fields_per_pass'])] for key in ARRAYS}}
            for number in range(1, workload['passes'] + 1)]


def stubbed_run(argv, passes, signature=b'', facts=None, run=None):
    """main(argv) on synthetic facts, by default a native host; nothing is compiled, probed or timed."""
    facts = facts or synthetic_facts(brand=EPYC_BRAND)
    with replaced('collect_facts', lambda: facts), replaced('build_driver', lambda cc, into: into), \
            replaced('cpuid_signature', lambda binary: signature), \
            replaced('run_driver', run or (lambda binary, workload, dol, rows: passes)):
        return run_main(argv)


def printed_record(output):
    lines = [line for line in output.splitlines() if line.startswith('FIELD_TIME_RECORD ')]
    require(len(lines) == 1, 'record line count')
    return json.loads(lines[0].split(' ', 1)[1])


def expect_drift(work, tape):
    """The whole runner on a changed tape stops with status 3 at row 2."""
    binary = built_driver(work)
    with changed_workload('relay', tape=str(tape)), replaced('build_driver', lambda cc, into: binary):
        status, output, errors = run_main([])
    require(status == 3 and 'FIELD_DRIFT row 2:' in errors and 'FIELD_TIME_RECORD' not in output,
            'status %s: %s' % (status, errors.strip()))


def case_translated_rosetta(work):
    brand, hypervisor = cpuinfo_facts('processor\t: 0\nvendor_id\t: VirtualApple\n'
                                      'model name\t: VirtualApple @ 2.50GHz\nflags\t\t: fpu vme de\n')
    require((brand, hypervisor) == ('VirtualApple @ 2.50GHz', 'no'), 'cpuinfo parse')
    expect_class(('not-a-target', 'translated'), brand=brand, maps=ROSETTA_MAP)
    expect_class(('not-a-target', 'translated'), brand=brand)
    # A brand that looks native does not hide the mapped translator.
    expect_class(('not-a-target', 'translated'), brand='Intel(R) Core(TM) i7 CPU', maps=ROSETTA_MAP)


def case_darwin_arm64(work):
    expect_class(('not-a-target', 'darwin'), system='Darwin', machine='arm64', brand='Apple M1')
    expect_class(('not-a-target', 'darwin'), system='Darwin', brand='Intel(R) Core(TM) i7 CPU')
    expect_class(('not-a-target', 'os'), system='Windows', machine='AMD64', brand='AMD Ryzen 7')


def case_linux_aarch64(work):
    expect_class(('not-a-target', 'arch'), machine='aarch64')
    expect_class(('not-a-target', 'arch'), machine='aarch64', brand='AMD Ryzen 7')


def case_translated_qemu(work):
    expect_class(('not-a-target', 'translated'), brand='QEMU Virtual CPU version 2.5+')
    expect_class(('not-a-target', 'translated'), brand='AMD EPYC 7763 64-Core Processor',
                 maps='00400000-00401000 r-xp 00000000 00:00 0    /usr/bin/qemu-x86_64-static\n')


def case_linux_x86_64_amd_intel(work):
    expect_class(('linux-x86_64', None), brand='AMD EPYC 7763 64-Core Processor')
    expect_class(('linux-x86_64', None), brand='Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz')
    # Some hosted runners spell the vendor in capitals.
    expect_class(('linux-x86_64', None), brand='INTEL(R) XEON(R) PLATINUM 8573C')
    expect_class(('not-a-target', 'unknown-cpu'), brand='')


def case_steam_deck_and_unconfirmed(work):
    for product in ('Jupiter', 'Galileo'):
        expect_class(('steam-deck', None), brand=DECK_BRAND, dmi_vendor='Valve', dmi_product=product)
        # A guest given the Deck's firmware strings and CPU brand is not a Deck.
        expect_class(('not-a-target', 'deck-unconfirmed'), brand=DECK_BRAND, dmi_vendor='Valve',
                     dmi_product=product, hypervisor='yes')
    expect_class(('not-a-target', 'deck-unconfirmed'), brand=DECK_BRAND)
    expect_class(('not-a-target', 'deck-unconfirmed'), brand=DECK_BRAND, dmi_vendor='Valve', dmi_product='Other')


def case_deck_dmi_translated(work):
    deck = {'dmi_vendor': 'Valve', 'dmi_product': 'Jupiter'}
    expect_class(('not-a-target', 'translated'), brand=DECK_BRAND, maps=ROSETTA_MAP, **deck)
    expect_class(('not-a-target', 'translated'), brand='VirtualApple @ 2.50GHz', **deck)


def case_require_host_mismatch_exit4(work):
    other = 'linux-x86_64' if classify(collect_facts())[0] == 'steam-deck' else 'steam-deck'
    with replaced('build_driver', never_build):
        status, output, errors = run_main(['--require-host', other])
    require(status == 4 and 'FIELD_TIME_HOST_MISMATCH' in errors and 'FIELD_TIME_RECORD' not in output,
            'status %s: %s' % (status, errors.strip()))


def expect_flipped_dol_refused(work, name):
    data = bytearray((ROOT / WORKLOADS[name]['dol']).read_bytes())
    data[len(data) // 2] ^= 1
    copy = work / ('flipped-%s.dol' % name)
    copy.write_bytes(data)
    with changed_workload(name, dol=str(copy)), replaced('build_driver', never_build):
        status, output, errors = run_main(['--workload', name])
    require(status == 1 and 'DOL SHA-256' in errors and not output, 'status %s: %s' % (status, errors.strip()))


def case_dol_flipped_byte_refused_before_build(work):
    expect_flipped_dol_refused(work, 'relay')


def case_tape_changed_hex_exit3(work):
    expect_drift(work, edited_tape(work, 'hex.tsv', 12, lambda text: '%02x' % (int(text[:2], 16) ^ 1) + text[2:]))


def case_tape_changed_input_exit3(work):
    expect_drift(work, edited_tape(work, 'input.tsv', 2, lambda text: '1' if text == '2' else text))


def case_percentile_and_budget_boundary(work):
    values = list(range(20, 0, -1))
    require([percentile(values, percent) for percent in (50, 95, 99)] == [10, 19, 20], 'nearest rank')
    require(over_budget([16683333]) == 0 and over_budget([16683334]) == 1, 'budget boundary')
    require((verdict(16.682), verdict(16.683)) == ('pass', 'miss'), 'p95 verdict boundary')


def case_json_out_inside_repo_refused(work):
    target = ROOT / 'docs/field-time-selftest.json'
    require(not target.exists(), 'the control path already exists')
    with replaced('build_driver', never_build):
        status, output, errors = run_main(['--json-out', str(target)])
    require(status == 1 and '--json-out' in errors and not output and not target.exists(),
            'status %s: %s' % (status, errors.strip()))


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for item in value.values() if isinstance(value, dict) else value:
            yield from strings(item)


def case_record_key_allow_list(work):
    facts = synthetic_facts(brand=EPYC_BRAND, dmi_vendor='Example Vendor', dmi_product='Example Board 0001')
    for name, workload in WORKLOADS.items():
        path = work / ('record-%s.json' % name)
        status, output, errors = stubbed_run(['--workload', name, '--json-out', str(path)], synthetic_passes(name),
                                             facts=facts)
        require(status == 0, 'status %s: %s' % (status, errors.strip()))
        record = printed_record(output)
        written = json.loads(path.read_text())
        timed = workload['passes'] * workload['fields_per_pass']
        require((record['workload'], record['timed_fields'], record['profile']) == (name, timed, workload['profile']),
                'the record does not describe the %s run' % name)
        require(set(record) == RECORD_KEYS, 'record keys differ: %s' % sorted(set(record) ^ RECORD_KEYS))
        require(set(written) == RECORD_KEYS | {'per_field'} and
                {key: value for key, value in written.items() if key != 'per_field'} == record, '--json-out object')
        require(set(written['per_field']) == set(ARRAYS) and
                all(len(written['per_field'][key]) == timed for key in ARRAYS), 'per-field arrays')
        require(record['dmi_product'] is None, 'dmi_product kept for a vendor other than Valve')
        for private in (os.environ.get('HOME', ''), platform.node()):
            require(len(private) < 2 or not any(private in text for text in strings(written)),
                    'a value carries the home path or the host name')


def case_missing_compiler_names_the_document(work):
    try:
        require_compiler(lookup=lambda name: None)
    except FieldTimeStop as stop:
        require(stop.status == 1 and 'docs/field-timing.md' in str(stop) and 'Distrobox' in str(stop), str(stop))
    else:
        raise AssertionError('a missing compiler was accepted')


def case_emulator_cpuid_signature(work):
    expect_class(('not-a-target', 'translated'), brand=EPYC_BRAND, signature=TCG_SIGNATURE)
    expect_class(('not-a-target', 'translated'), brand=DECK_BRAND, dmi_vendor='Valve', dmi_product='Jupiter',
                 signature=TCG_SIGNATURE)
    # Controls: hardware virtualization, hosted runners included, names itself differently and is not refused.
    for signature in (b'Microsoft Hv', b'KVMKVMKVM\0\0\0', b'XenVMMXenVMM', bytes(12)):
        expect_class(('linux-x86_64', None), brand=EPYC_BRAND, hypervisor='yes', signature=signature)
    require(len(cpuid_signature(built_driver(work))) in (0, 12), 'driver CPUID probe shape')


def case_emulated_host_refused_before_timing(work):
    def never_run(*arguments):
        raise AssertionError('timed an emulated host that was to be refused')

    status, output, errors = stubbed_run(['--require-host', 'linux-x86_64'], None, TCG_SIGNATURE, run=never_run)
    require(status == 4 and 'FIELD_TIME_HOST_MISMATCH' in errors and 'reason=translated' in output
            and 'FIELD_TIME_RECORD' not in output, 'status %s: %s' % (status, errors.strip()))
    status, output, errors = stubbed_run([], synthetic_passes(), TCG_SIGNATURE)
    require(status == 0, 'status %s: %s' % (status, errors.strip()))
    record = printed_record(output)
    require((record['host_class'], record['host_reason']) == ('not-a-target', 'translated'), 'emulated record')


def case_json_out_failure_keeps_the_record(work):
    with replaced('build_driver', never_build):
        status, output, errors = run_main(['--json-out', str(work)])
    require(status == 1 and '--json-out is a directory' in errors and not output,
            'status %s: %s' % (status, errors.strip()))
    # A path below a regular file passes every check before the run and fails at the write.
    blocker = work / 'blocker'
    blocker.write_text('')
    status, output, errors = stubbed_run(['--json-out', str(blocker / 'record.json')], synthetic_passes())
    require(status == 1 and 'FIELD_TIME_FAIL' in errors, 'status %s: %s' % (status, errors.strip()))
    printed_record(output)


def case_build_inputs_are_the_c_files(work):
    tree = work / 'tree'
    for name in ('src/core.c', 'include/core/core.h', 'devkit/include/gc_result.h', 'tools/field_time.c',
                 'tools/field_time.py'):
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_text(name)
    with replaced('ROOT', tree), replaced('DRIVER', tree / 'tools/field_time.c'):
        clean = build_inputs_digest()
        for name in ('include/.DS_Store', 'src/.core.c.swp', 'src/core.c~'):
            (tree / name).write_text('left by a desktop or an editor')
        require(build_inputs_digest() == clean, 'a file the compiler never reads changed the digest')
        for name in ('src/core.c', 'include/core/core.h', 'devkit/include/gc_result.h'):
            before = build_inputs_digest()
            (tree / name).write_text('changed')
            require(build_inputs_digest() != before, 'a change to %s left the digest unchanged' % name)


def case_record_figures(work):
    # Field r of 1..927 takes r * 20000 ns to advance, 1 ms + r * 1000 ns to read and r * 3000 ns of
    # CPU, and each pass holds its 309 values of r in descending order. Nearest rank over 927 fields is
    # r = 464, 881 and 918 for p50, p95 and p99; the p95 of a pass is its 294th smallest.
    passes = []
    per_pass = WORKLOADS['relay']['fields_per_pass']
    for number in range(WORKLOADS['relay']['passes']):
        ranks = range((number + 1) * per_pass, number * per_pass, -1)
        passes.append(dict(synthetic_passes()[number], advance_ns=[20000 * r for r in ranks],
                           read_ns=[1000000 + 1000 * r for r in ranks], cpu_ns=[3000 * r for r in ranks]))
    status, output, errors = stubbed_run([], passes)
    require(status == 0, 'status %s: %s' % (status, errors.strip()))
    record = printed_record(output)
    expected = {'timed_fields': 927, 'p50_ms': 10.744, 'p95_ms': 19.501, 'p99_ms': 20.278, 'max_ms': 20.467,
                'advance_p95_ms': 17.62, 'read_p95_ms': 1.881, 'cpu_p95_ms': 2.643,
                'pass_p95_ms': [7.174, 13.663, 20.152], 'over_budget_fields': 181}
    got = {key: record[key] for key in expected}
    require(got == expected, 'record figures %s' % got)
    require('p95 against 16.683 ms: miss' in output, 'the summary does not call this p95 a miss')


def driver_output(**changes):
    """The driver's stdout for synthetic relay passes, with the given keys of the last pass replaced."""
    rows = [dict(row, **{'pass': number, 'rows': WORKLOADS['relay']['fields_per_pass']})
            for number, row in enumerate(synthetic_passes(), 1)]
    rows[-1].update(changes)
    return ''.join(json.dumps(row) + '\n' for row in rows)


def case_bad_driver_output_refused(work):
    relay = WORKLOADS['relay']
    require(len(parse_passes(driver_output(), relay)) == relay['passes'], 'good driver output was refused')
    short = relay['fields_per_pass'] - 1
    for changes in ({'advance_ns': [0] * short}, {'read_ns': [-1] + [0] * short},
                    {'instructions_per_field': FIELD_WORK - 1}):
        try:
            parse_passes(driver_output(**changes), relay)
        except FieldTimeStop as stop:
            require('driver output shape' in str(stop), str(stop))
        else:
            raise AssertionError('accepted driver output with a bad %s' % ', '.join(changes))


def case_driver_failure_exit1(work):
    binary = built_driver(work)
    short = work / 'short.tsv'
    short.write_text(''.join((ROOT / WORKLOADS['relay']['tape']).read_text().splitlines(True)[:-1]))
    with changed_workload('relay', tape=str(short)), replaced('build_driver', lambda cc, into: binary):
        status, output, errors = run_main([])
    require(status == 1 and 'driver status 1: FIELD_FAIL' in errors and 'FIELD_TIME_RECORD' not in output,
            'status %s: %s' % (status, errors.strip()))


def case_anarch_dol_flipped_byte_refused_before_build(work):
    expect_flipped_dol_refused(work, 'anarch')


def case_anarch_expected_digest_exit3(work):
    """A short copy of the workload, the segment's leading 300 frames, with one digest of the table altered. The
    run has to name that row, so the 100 rows before it matched."""
    lines = (ROOT / WORKLOADS['anarch']['table']).read_text().split('\n')
    at, = [number for number, line in enumerate(lines) if line.startswith('coverage\t100\t')]
    fields = lines[at].split('\t')
    fields[2] = '%016x' % (int(fields[2], 16) ^ 1)
    lines[at] = '\t'.join(fields)
    table = work / 'altered.tsv'
    table.write_text('\n'.join(lines))
    binary = built_driver(work)
    with changed_workload('anarch', table=str(table), fields_per_pass=600), \
            replaced('build_driver', lambda cc, into: binary):
        status, output, errors = run_main(['--workload', 'anarch'])
    require(status == 3 and 'FIELD_DRIFT row 101: frame bytes' in errors and 'FIELD_TIME_RECORD' not in output,
            'status %s: %s' % (status, errors.strip()))


def self_test():
    cases = (case_translated_rosetta, case_darwin_arm64, case_linux_aarch64, case_translated_qemu,
             case_linux_x86_64_amd_intel, case_steam_deck_and_unconfirmed, case_deck_dmi_translated,
             case_require_host_mismatch_exit4, case_dol_flipped_byte_refused_before_build,
             case_tape_changed_hex_exit3, case_tape_changed_input_exit3, case_percentile_and_budget_boundary,
             case_json_out_inside_repo_refused, case_record_key_allow_list,
             case_missing_compiler_names_the_document, case_emulator_cpuid_signature,
             case_emulated_host_refused_before_timing, case_json_out_failure_keeps_the_record,
             case_build_inputs_are_the_c_files, case_record_figures, case_bad_driver_output_refused,
             case_driver_failure_exit1, case_anarch_dol_flipped_byte_refused_before_build,
             case_anarch_expected_digest_exit3)
    executed = []
    with tempfile.TemporaryDirectory(prefix='gamecubicle-field-time-selftest-') as name:
        for case in cases:
            label = case.__name__[len('case_'):]
            try:
                case(Path(name))
            except (Exception, SystemExit) as error:
                fail('self-test case %s: %s' % (label, error))
            executed.append(label)
            print('FIELD_TIME_CASE %s ok' % label, flush=True)
    if tuple(executed) != SELF_TEST_NAMES:
        fail('self-test inventory: ran %d cases, the list names %d' % (len(executed), len(SELF_TEST_NAMES)))
    print('FIELD_TIME_SELFTEST_PASS cases=%d' % len(executed))


def parse_arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument('--workload', choices=tuple(WORKLOADS), help='what to run; relay when left out')
    parser.add_argument('--require-host', choices=TARGETS, help='exit 4 unless the host is of this class')
    parser.add_argument('--json-out', type=Path, help='also write the record with the raw per-field times')
    parser.add_argument('--self-test', action='store_true', help='run the named controls and print no record')
    options = parser.parse_args(argv)
    if options.self_test and (options.workload or options.require_host or options.json_out):
        parser.error('--self-test takes no other option')
    return options


def main(argv):
    options = parse_arguments(argv)
    try:
        if options.self_test:
            self_test()
        else:
            measure(options)
    except FieldTimeStop as stop:
        print(stop, file=sys.stderr)
        raise SystemExit(stop.status)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print('FIELD_TIME_FAIL: %s' % error, file=sys.stderr)
        raise SystemExit(1)


if __name__ == '__main__':
    main(sys.argv[1:])
