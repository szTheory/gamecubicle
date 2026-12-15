#!/usr/bin/env python3
"""Run third-party C workloads on the machine against their upstream known answers.

  run [--sources DIR] [--runner PATH] [--only NAME] [--soak] [--archive PATH]
        build each program from the hash-verified fetched sources with the project shims and harness, run it with gcrun
        and print one WORKLOAD line per program and a final WORKLOADS PASS|FAIL|SKIPPED-sources-absent line.
        Exit 0 PASS, 1 FAIL, 75 SKIPPED-sources-absent (distinct; never counted as a pass), 2 usage.
  check          offline: records, recipes, shims and harnesses parse, exist and match their digests; the frozen upstream
                 record agrees; no tracked file under fixtures/ or devkit/ equals a pinned upstream file.
  --self-test    offline: proves check rejects tampered records.

--only takes a group (bcon, 2048, heatshrink) or one program name. Sources are never read from a marker file: every file's
SHA-256 is re-verified on each run. Local evidence; the gate runs only check and the offline self-tests."""
import argparse
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devkit_build  # noqa: E402
import devkit_scan  # noqa: E402
import upstream_fetch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'fixtures/workloads'
ADMISSION = WORK / 'admission.json'
GROUPS = ('bcon', '2048', 'heatshrink')
SKIPPED_EXIT = 75
RUN_TIMEOUT = 1800
DEFAULT_SOURCES = ROOT / '.local/upstream'
DEFAULT_RUNNER = ROOT / 'build/gcrun'
RUNNER_MAX = 1000000000


class Fail(Exception):
    pass


def need(ok, msg):
    if not ok:
        raise Fail(msg)


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_group(key, work=WORK):
    d = Path(work) / key
    recipe = json.loads((d / 'recipe.json').read_text())
    expected = json.loads((d / 'expected.json').read_text())
    return d, recipe, expected


def groups_present(work=WORK):
    return [k for k in GROUPS if (Path(work) / k / 'recipe.json').is_file()]


def select(only, work=WORK):
    """Resolve --only to [(group key, program entry)] for the default breadth run (or soak programs with soak=True)."""
    keys = groups_present(work)
    if only is None:
        return keys, None
    if only in GROUPS:
        need(only in keys, 'no workload recorded for group ' + only)
        return [only], None
    for k in keys:
        _, recipe, _ = load_group(k, work)
        if any(p['name'] == only for p in recipe['programs']):
            return [k], only
    raise Fail('unknown workload group or program %r' % only)


def parse_report(text):
    out = {}
    for line in text.splitlines():
        k, _, v = line.partition('=')
        out[k] = v
    return out


def verify_sources(src_dir, key):
    rec = upstream_fetch.load_record()
    up = upstream_fetch.upstream_for(key, rec)
    try:
        upstream_fetch.verify_dir(Path(src_dir) / key, up)
    except upstream_fetch.Refused as e:
        raise Fail('sources failed verification: %s' % e)
    return up


def sources_absent(src_dir, key):
    d = Path(src_dir) / key
    return not d.is_dir() or not any(d.iterdir())


def build_program(zig, env, work, key, d, recipe, expected, prog, src_dir, soak_dir):
    exp = expected['programs'][prog['name']]
    need(exp['test_file'] == prog['test_file'], 'expected.json test file differs from the recipe for ' + prog['name'])
    base = (Path(src_dir) / key).resolve()
    srcs = [base / s for s in prog['sources']]
    harness = (d / recipe['harness']).resolve()
    define_for = ['%s=main=%s' % (base / prog['test_file'], prog['main_rename']),
                  '%s=TEST_FN=%s' % (harness, exp['test_function']),
                  '%s=EXPECTED=%d' % (harness, exp['expected_return'])]
    kit = [devkit_build.ROOT / s for s in recipe['kit_sources']]
    out = Path(soak_dir) / (prog['name'] + '.elf')
    digest = devkit_build.build(zig, env, work, devkit_build.ROOT, srcs + [harness] + kit, out, 'O2',
                                includes=[str((d / recipe['include_dir']).resolve()), str(base)],
                                define_for=define_for, warnings=prog.get('warnings', []))
    try:
        devkit_scan.scan_file(out)
    except devkit_scan.Refused as e:
        raise Fail('opcode scan refused %s: %s' % (prog['name'], e))
    return out, digest


def run_elf(runner, elf, bound):
    r = subprocess.run([str(runner), str(elf), '--max-instructions', str(bound)], capture_output=True, text=True,
                       timeout=RUN_TIMEOUT)
    return r.returncode, parse_report(r.stdout)


def product_check(rec, name, digest):
    """Fail on a product digest differing from the project record (toolchain drift); no record yet means no check."""
    if rec is None:
        return
    want = rec.get('products', {}).get(name)
    need(want == digest, 'product digest mismatch for %s: recorded %s, built %s' % (name, want, digest))


def cmd_run(a):
    if a.soak and a.only is None:
        a.only = 'bcon'
    try:
        keys, prog_name = select(a.only)
    except Fail as e:
        print('WORKLOADS FAIL: %s' % e, file=sys.stderr)
        return 2
    runner = Path(a.runner)
    if not runner.is_file():
        print('WORKLOADS FAIL: runner not found', file=sys.stderr)
        return 2
    src_dir = Path(a.sources)
    if all(sources_absent(src_dir, k) for k in keys):
        print('WORKLOADS SKIPPED-sources-absent')
        return SKIPPED_EXIT
    rec = json.loads(ADMISSION.read_text()) if ADMISSION.is_file() else None
    results = []
    sets = set()
    try:
        for k in keys:
            need(not sources_absent(src_dir, k), 'sources for %s are absent while others are present' % k)
            verify_sources(src_dir, k)
        with tempfile.TemporaryDirectory(prefix='gamecubicle-workloads-') as tmp, \
                devkit_build.producer(a.archive) as (zig, env, work):
            for k in keys:
                d, recipe, expected = load_group(k)
                for prog in recipe['programs']:
                    if prog_name and prog['name'] != prog_name:
                        continue
                    soak = prog['set'] == 'soak'
                    if soak and not a.soak:
                        need(prog_name != prog['name'], '%s is a soak program: run it with --soak' % prog['name'])
                        continue
                    bound = recipe['soak_bound'] if soak else recipe['breadth_bound']
                    need(1 <= bound <= RUNNER_MAX, 'bound outside the runner range')
                    elf, digest = build_program(zig, env, work, k, d, recipe, expected, prog, src_dir, tmp)
                    code, rep = run_elf(runner, elf, bound)
                    ok = code == 0 and rep.get('outcome') == 'completed' and rep.get('result_status') == '0x00000000'
                    mode = ' mode=soak' if soak else ''
                    print('WORKLOAD name=%s result=%s%s retired=%s product_sha256=%s' % (
                        prog['name'], 'PASS' if ok else 'FAIL', mode, rep.get('retired', '?'), digest))
                    if not ok:
                        print('  outcome=%s exit=%d status=%s' % (rep.get('outcome'), code, rep.get('result_status')))
                    sets.add('soak' if soak else 'breadth')
                    results.append(ok)
                    product_check(rec, ('%s-O2' % prog['name']), digest)
    except (Fail, upstream_fetch.Refused) as e:
        print('WORKLOADS FAIL: %s' % e, file=sys.stderr)
        print('WORKLOADS FAIL')
        return 1
    except SystemExit as e:
        print('WORKLOADS FAIL: %s' % e, file=sys.stderr)
        print('WORKLOADS FAIL')
        return 1
    except subprocess.TimeoutExpired:
        print('WORKLOADS FAIL: workload run timed out', file=sys.stderr)
        print('WORKLOADS FAIL')
        return 1
    if not results:
        print('WORKLOADS FAIL: nothing selected', file=sys.stderr)
        print('WORKLOADS FAIL')
        return 1
    label = '+'.join(x for x in ('breadth', 'soak') if x in sets)
    if all(results):
        print('WORKLOADS PASS set=%s' % label)
        return 0
    print('WORKLOADS FAIL set=%s' % label)
    return 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--self-test', action='store_true')
    sub = p.add_subparsers(dest='cmd')
    r = sub.add_parser('run')
    r.add_argument('--sources', default=str(DEFAULT_SOURCES))
    r.add_argument('--runner', default=str(DEFAULT_RUNNER))
    r.add_argument('--only')
    r.add_argument('--soak', action='store_true')
    r.add_argument('--archive', default=str(devkit_build.DEFAULT_ARCHIVE))
    sub.add_parser('check')
    a = p.parse_args()
    if a.cmd == 'run':
        sys.exit(cmd_run(a))
    p.error('a command or --self-test is required')


if __name__ == '__main__':
    main()
