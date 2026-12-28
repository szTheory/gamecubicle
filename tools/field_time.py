#!/usr/bin/env python3
"""Measure time per field on this host with an admitted DOL. See docs/field-timing.md.

python3 -I tools/field_time.py [--require-host CLASS] [--json-out PATH]

Builds tools/field_time.c with the core sources outside the repository, replays the
committed pad tape, and prints a summary and one FIELD_TIME_RECORD line. The host
class is derived from observed facts and cannot be set. Not part of tools/check.py
or CTest.

Exit: 0 ran, 1 harness failure, 2 usage, 3 workload drift, 4 host differs from
--require-host. A slow result never changes the exit status.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench  # FLAGS, command, clean_environment, json_out_allowed

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / 'tools/field_time.c'
SCHEMA = 'gamecubicle.field-time/1'
WORKLOAD = {
    'name': 'relay',
    'dol': 'fixtures/vector-relay/game.dol',
    'dol_sha256': '1c2d21d73b03721866c35b5119aa0e06bb1f708e782af0dc4347540a122b4c5e',
    'tape': 'fixtures/vector-relay/frames.tsv',
    'profile': 'homebrew-paired-1',  # profile 9, set by the driver
}
DOL_CAP = 32768
TAPE_CAP = 1 << 20
FIELDS_PER_PASS = 309
FIELD_WORK = 2702700
PASSES = 3
BUDGET_NS = 16683333  # 1001/60000 s
BUILD_TIMEOUT = 600
DRIVER_TIMEOUT = 600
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
        'dmi_vendor': one_line(read_text('/sys/class/dmi/id/sys_vendor')),
        'dmi_product': one_line(read_text('/sys/class/dmi/id/product_name')),
        'governor': one_line(read_text(cpufreq + 'scaling_governor')),
        'epp': one_line(read_text(cpufreq + 'energy_performance_preference')),
        'container_os': pretty_name('/etc/os-release'),
        'host_os': pretty_name('/run/host/etc/os-release'),
    }


def translation_marker(brand, maps):
    """True when the process runs under instruction translation or emulation."""
    return any(mark in brand for mark in ('VirtualApple', 'QEMU')) or any(mark in maps for mark in ('rosetta', 'qemu'))


def classify(facts):
    """(host class, reason); the reason is None for a target class."""
    brand = facts['brand']
    if facts['system'] != 'Linux':
        return 'not-a-target', 'darwin' if facts['system'] == 'Darwin' else 'os'
    if facts['machine'] not in ('x86_64', 'amd64'):
        return 'not-a-target', 'arch'
    if translation_marker(brand, facts['maps']):
        return 'not-a-target', 'translated'
    if facts['dmi_vendor'] == 'Valve' and facts['dmi_product'] in ('Jupiter', 'Galileo') and 'AMD' in brand:
        return 'steam-deck', None
    if 'Custom APU' in brand:
        return 'not-a-target', 'deck-unconfirmed'
    if 'AMD' in brand or 'Intel' in brand:
        return 'linux-x86_64', None
    return 'not-a-target', 'unknown-cpu'


# Workload identity, build and run.

def read_capped(path, cap, what):
    with open(path, 'rb') as handle:
        data = handle.read(cap + 1)
    if not data or len(data) > cap:
        fail('%s size (empty or above %d bytes)' % (what, cap))
    return data


def check_dol(path, expected):
    if hashlib.sha256(read_capped(path, DOL_CAP, 'DOL')).hexdigest() != expected:
        fail('DOL SHA-256 differs from the workload table')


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


def count(value):
    return type(value) is int and value >= 0


def parse_passes(stdout, passes):
    rows = [json.loads(line) for line in stdout.splitlines()]
    if len(rows) != passes:
        fail('driver output shape')
    for number, row in enumerate(rows, 1):
        if (not isinstance(row, dict) or set(row) != DRIVER_KEYS or
                not count(row['pass']) or row['pass'] != number or
                not count(row['rows']) or row['rows'] != FIELDS_PER_PASS or
                not count(row['instructions_per_field']) or row['instructions_per_field'] != FIELD_WORK or
                any(not isinstance(row[key], str) or row[key] != rows[0][key] for key in ('clock', 'cpu_clock')) or
                any(not isinstance(row[key], list) or len(row[key]) != FIELDS_PER_PASS or
                    not all(count(value) for value in row[key]) for key in ARRAYS)):
            fail('driver output shape')
    return rows


def run_driver(binary, dol, tape, passes):
    result = bench.command([binary, dol, tape, passes], timeout=DRIVER_TIMEOUT, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True)
    if result.returncode == 3:
        raise FieldTimeStop(result.stderr.strip(), 3)
    if result.returncode:
        fail('driver status %d: %s' % (result.returncode, result.stderr.strip()))
    return parse_passes(result.stdout, passes)


# Record.

def percentile(values, percent):
    """Nearest rank."""
    ordered = sorted(values)
    return ordered[(percent * len(ordered) + 99) // 100 - 1]


def over_budget(values):
    return sum(value > BUDGET_NS for value in values)


def milliseconds(ns):
    return round(ns / 1e6, 3)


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
    paths = [path for name in ('src', 'include') for path in (ROOT / name).rglob('*') if path.is_file()]
    paths += [DRIVER, ROOT / 'tools/field_time.py']
    digest = hashlib.sha256()
    for relative, path in sorted((path.relative_to(ROOT).as_posix(), path) for path in paths):
        data = path.read_bytes()
        digest.update(('%s\0%d\0' % (relative, len(data))).encode() + data)
    return digest.hexdigest()


def make_record(facts, loads, cpus, provenance, passes):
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
        'workload': WORKLOAD['name'],
        'dol': WORKLOAD['dol'],
        'dol_sha256': WORKLOAD['dol_sha256'],
        'tape_sha256': provenance['tape_sha256'],
        'profile': WORKLOAD['profile'],
        'fields_per_pass': FIELDS_PER_PASS,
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
    print('field time, %(workload)s: %(timed_fields)d timed fields (%(passes)d passes of %(fields_per_pass)d)' % record)
    print('  field ms        p50 %(p50_ms).3f  p95 %(p95_ms).3f  p99 %(p99_ms).3f  max %(max_ms).3f' % record)
    print('  p95 ms          advance %(advance_p95_ms).3f  read %(read_p95_ms).3f  thread CPU %(cpu_p95_ms).3f' % record)
    print('  pass p95 ms     ' + '  '.join('%.3f' % value for value in record['pass_p95_ms']))
    print('  over %.3f ms  %d of %d fields' % (BUDGET_NS / 1e6, record['over_budget_fields'], record['timed_fields']))
    if record['host_class'] == 'not-a-target':
        print('This host is not a target (%s): these figures are not a target result.' % record['host_reason'])


def measure(options):
    if options.json_out is not None and not bench.json_out_allowed(options.json_out):
        fail('--json-out must be outside the repository or under build/ or build-*/')
    dol, tape = ROOT / WORKLOAD['dol'], ROOT / WORKLOAD['tape']
    check_dol(dol, WORKLOAD['dol_sha256'])
    facts = collect_facts()
    host_class, reason = classify(facts)
    print('FIELD_TIME_HOST class=%s reason=%s brand=%s' % (host_class, reason or 'none', facts['brand'] or 'unknown'),
          flush=True)
    if options.require_host and options.require_host != host_class:
        raise FieldTimeStop('FIELD_TIME_HOST_MISMATCH: required %s, this host is %s' %
                            (options.require_host, host_class), 4)
    cc = require_compiler()
    commit, dirty = git_state()
    provenance = {'commit': commit, 'dirty': dirty, 'build_inputs_sha256': build_inputs_digest(),
                  'compiler': compiler_line(cc),
                  'tape_sha256': hashlib.sha256(read_capped(tape, TAPE_CAP, 'tape')).hexdigest()}
    load_before = load_average()
    with tempfile.TemporaryDirectory(prefix='gamecubicle-field-time-') as name:
        passes = run_driver(build_driver(cc, Path(name)), dol, tape, PASSES)
    record, per_field = make_record(facts, (load_before, load_average()), os.cpu_count(), provenance, passes)
    if options.json_out is not None:
        options.json_out.parent.mkdir(parents=True, exist_ok=True)
        options.json_out.write_text(compact(dict(record, per_field=per_field)) + '\n')
    report(record)
    print('FIELD_TIME_RECORD ' + compact(record))


def parse_arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument('--require-host', choices=TARGETS, help='exit 4 unless the host is of this class')
    parser.add_argument('--json-out', type=Path, help='also write the record with the raw per-field times')
    return parser.parse_args(argv)


def main(argv):
    options = parse_arguments(argv)
    try:
        measure(options)
    except FieldTimeStop as stop:
        print(stop, file=sys.stderr)
        raise SystemExit(stop.status)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print('FIELD_TIME_FAIL: %s' % error, file=sys.stderr)
        raise SystemExit(1)


if __name__ == '__main__':
    main(sys.argv[1:])
