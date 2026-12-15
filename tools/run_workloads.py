#!/usr/bin/env python3
"""Run third-party C workloads on the machine against their upstream known answers.

  run [--sources DIR] [--runner PATH] [--only NAME] [--soak] [--archive PATH]
        build each program from the hash-verified fetched sources with the project shims and harness, run it with gcrun
        and print one WORKLOAD line per program and a final WORKLOADS PASS|FAIL|SKIPPED-sources-absent line.
        Exit 0 PASS, 1 FAIL, 75 SKIPPED-sources-absent (distinct; never counted as a pass), 2 usage.
  record         local; rebuild every program and write fixtures/workloads/admission.json (needs the producer and sources)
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


def log_text(rep):
    """The guest log from a runner report (log_hex holds the valid bytes), or '' when absent or malformed."""
    try:
        return bytes.fromhex(rep.get('log_hex', '')).decode('latin-1')
    except ValueError:
        return ''


def log_ok(expected, name, rep):
    """True when the program records no log pattern, or the pattern is found in the guest log."""
    pat = expected['programs'][name].get('log_pattern')
    return pat is None or re.search(re.escape(pat), log_text(rep)) is not None


def product_check(rec, name, digest):
    """Fail on a product digest differing from the project record (toolchain drift); no record yet means no check."""
    if rec is None:
        return
    want = rec.get('products', {}).get(name)
    need(want == digest, 'product digest mismatch for %s: recorded %s, built %s' % (name, want, digest))


def products_expected(work=WORK):
    """Names of the -O2 product entries the record must hold: every program of every recipe, soak included."""
    names = []
    for k in groups_present(work):
        _, recipe, _ = load_group(k, work)
        names += ['%s-O2' % p['name'] for p in recipe['programs']]
    return sorted(names)


def cmd_run(a):
    work_dir = Path(a.workloads)
    if a.soak and a.only is None:
        a.only = 'bcon'
    try:
        keys, prog_name = select(a.only, work_dir)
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
    admission = work_dir / 'admission.json'
    rec = json.loads(admission.read_text()) if admission.is_file() else None
    results = []
    sets = set()
    try:
        for k in keys:
            need(not sources_absent(src_dir, k), 'sources for %s are absent while others are present' % k)
            verify_sources(src_dir, k)
        with tempfile.TemporaryDirectory(prefix='gamecubicle-workloads-') as tmp, \
                devkit_build.producer(a.archive) as (zig, env, work):
            for k in keys:
                d, recipe, expected = load_group(k, work_dir)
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
                    product_check(rec, '%s-O2' % prog['name'], digest)
                    code, rep = run_elf(runner, elf, bound)
                    ok = code == 0 and rep.get('outcome') == 'completed' and rep.get('result_status') == '0x00000000'
                    ok = ok and log_ok(expected, prog['name'], rep)
                    mode = ' mode=soak' if soak else ''
                    print('WORKLOAD name=%s result=%s%s retired=%s product_sha256=%s' % (
                        prog['name'], 'PASS' if ok else 'FAIL', mode, rep.get('retired', '?'), digest), flush=True)
                    if not ok:
                        print('  outcome=%s exit=%d status=%s' % (rep.get('outcome'), code, rep.get('result_status')))
                    sets.add('soak' if soak else 'breadth')
                    results.append(ok)
    except (Fail, upstream_fetch.Refused, SystemExit) as e:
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


# ---- project admission record -------------------------------------------------------------------------------------

SCHEMA = 'gamecubicle.workload-admission.v1'
FORBIDDEN_TEXT = ('/Users/', '/home/', 'seconds', 'timing', 'load_average')


def project_files(work=WORK):
    """{path relative to the workloads directory: sha256} of the project-authored files: shims, harness, recipe, expected."""
    out = {}
    for k in groups_present(work):
        for p in sorted((Path(work) / k).rglob('*')):
            if p.is_file():
                out[p.relative_to(Path(work)).as_posix()] = sha_file(p)
    return out


def files_used(work=WORK):
    used = {}
    for k in groups_present(work):
        _, recipe, _ = load_group(k, work)
        used[k] = sorted({s for p in recipe['programs'] for s in p['sources']})
    return used


def build_record(products, work=WORK, upstream_path=upstream_fetch.RECORD):
    frozen = upstream_fetch.load_record(upstream_path)
    ups = []
    for k in groups_present(work):
        up = upstream_fetch.upstream_for(k, frozen)
        ups.append({'key': k, 'name': up['name'], 'commit': up['commit'], 'license_id': up['license']['id'],
                    'files_used': files_used(work)[k]})
    return {
        'schema': SCHEMA,
        'upstream_record_sha256': sha_file(upstream_path),
        'upstreams': ups,
        'project_files': project_files(work),
        'producer': devkit_build.pinned(),
        'products': dict(sorted(products.items())),
        'allowed_optimization': ['O2'],
        'local_use': True,
        'redistribution_authorized': False,
        'publication_authorized': False,
        'committed_upstream_files': [],
        'claim': 'Third-party crypto and game logic with a project platform layer, not unmodified software. Products are hashes only.',
    }


def pinned_digests(upstream_path=upstream_fetch.RECORD):
    """All pinned upstream file digests plus license evidence digests (the no-upstream-bytes scan set)."""
    frozen = upstream_fetch.load_record(upstream_path)
    out = set()
    for up in frozen['upstreams']:
        out.update(f['sha256'] for f in up['files'])
        out.add(up['license']['sha256'])
    return out


def tracked_matches(paths, digests, limit=64 * 1024 * 1024):
    """Paths whose content digest equals a pinned upstream digest."""
    hits = []
    for p in paths:
        p = Path(p)
        if p.is_file() and not p.is_symlink() and p.stat().st_size <= limit and sha_file(p) in digests:
            hits.append(str(p))
    return hits


def tracked_paths(root=ROOT):
    out = subprocess.run(['git', 'ls-files', '-z', '--', 'fixtures', 'devkit'], cwd=root, capture_output=True,
                         check=True).stdout.decode().split('\0')
    return [Path(root) / x for x in out if x]


def validate(rec, work=WORK, upstream_path=upstream_fetch.RECORD, tracked=None, root=ROOT):
    errs = []
    if rec.get('schema') != SCHEMA:
        errs.append('schema')
    try:
        frozen = upstream_fetch.load_record(upstream_path)
        if rec.get('upstream_record_sha256') != sha_file(upstream_path):
            errs.append('frozen upstream record digest differs')
        keys = groups_present(work)
        listed = rec.get('upstreams')
        if not isinstance(listed, list) or [u.get('key') for u in listed] != keys:
            errs.append('upstream entries differ from the recipe groups')
            listed = []
        for u in listed:
            up = upstream_fetch.upstream_for(u['key'], frozen)
            if u.get('name') != up['name'] or u.get('commit') != up['commit'] or u.get('license_id') != up['license']['id']:
                errs.append('upstream entry %s differs from the frozen record' % u['key'])
            names = {f['path'] for f in up['files']}
            if u.get('files_used') != files_used(work)[u['key']] or not set(u['files_used']) <= names:
                errs.append('file names for %s differ from the recipe or the frozen record' % u['key'])
    except (Fail, upstream_fetch.Refused, KeyError, OSError, ValueError) as e:
        errs.append('record read: %s' % e)
    if rec.get('project_files') != project_files(work):
        errs.append('project file digests differ from the tree')
    if rec.get('producer') != devkit_build.pinned():
        errs.append('producer differs from fixtures/compiled/admission.json')
    prods = rec.get('products')
    if not (isinstance(prods, dict) and sorted(prods) == products_expected(work)
            and all(isinstance(v, str) and re.fullmatch('[0-9a-f]{64}', v) for v in prods.values())):
        errs.append('product digests')
    if rec.get('allowed_optimization') != ['O2']:
        errs.append('allowed optimization')
    if rec.get('local_use') is not True or rec.get('redistribution_authorized') is not False \
            or rec.get('publication_authorized') is not False:
        errs.append('rights fields')
    if rec.get('committed_upstream_files') != []:
        errs.append('committed_upstream_files is not empty')
    text = json.dumps(rec)
    if any(t in text for t in FORBIDDEN_TEXT):
        errs.append('path or timing in record')
    paths = tracked if tracked is not None else tracked_paths(root)
    hits = tracked_matches(paths, pinned_digests(upstream_path))
    if hits:
        errs.append('tracked file equals a pinned upstream file: %s' % ', '.join(hits))
    bad = [str(p) for p in paths if str(p).endswith(('.elf', '.dol')) and 'fixtures/workloads' in str(p)]
    if bad:
        errs.append('built binary tracked under fixtures/workloads: %s' % ', '.join(bad))
    for k in groups_present(work):
        try:
            d, recipe, expected = load_group(k, work)
            need(recipe['soak_bound'] <= RUNNER_MAX and recipe['breadth_bound'] <= RUNNER_MAX, 'bound over the runner maximum')
            need((d / recipe['harness']).is_file() and (d / recipe['include_dir']).is_dir(), 'harness or shim directory missing')
            need(expected['commit'] == upstream_fetch.upstream_for(k, frozen)['commit'], 'expected.json commit differs from the pin')
            names = [p['name'] for p in recipe['programs']]
            need(sorted(names) == sorted(expected['programs']) and len(set(names)) == len(names),
                 'recipe and expected.json list different programs')
            for p in recipe['programs']:
                e = expected['programs'][p['name']]
                need(e['test_file'] == p['test_file'] and p['test_file'] in p['sources'], 'test file for ' + p['name'])
                need(p['set'] in ('breadth', 'soak') and e['expected_return'] == (0 if k == '2048' else 1), 'program fields for ' + p['name'])
                need('log_pattern' not in e or (isinstance(e['log_pattern'], str) and e['log_pattern']
                                                 and e.get('log_pattern_source_line')), 'log pattern record for ' + p['name'])
        except (Fail, KeyError, OSError, ValueError, upstream_fetch.Refused) as e:
            errs.append('group %s: %s' % (k, e))
    return errs


def cmd_check(a=None):
    rec = json.loads(ADMISSION.read_text())
    errs = validate(rec)
    if errs:
        print('WORKLOADS_CHECK_FAIL: ' + '; '.join(errs), file=sys.stderr)
        return 1
    print('WORKLOADS_CHECK_PASS programs=%d' % len(rec['products']))
    return 0


def cmd_record(a):
    work_dir = Path(a.workloads)
    src_dir = Path(a.sources)
    products = {}
    with tempfile.TemporaryDirectory(prefix='gamecubicle-workloads-') as tmp, \
            devkit_build.producer(a.archive) as (zig, env, work):
        for k in groups_present(work_dir):
            verify_sources(src_dir, k)
            d, recipe, expected = load_group(k, work_dir)
            for prog in recipe['programs']:
                _, digest = build_program(zig, env, work, k, d, recipe, expected, prog, src_dir, tmp)
                products['%s-O2' % prog['name']] = digest
    rec = build_record(products, work_dir)
    (work_dir / 'admission.json').write_text(json.dumps(rec, indent=2, sort_keys=True) + '\n')
    print('WORKLOADS_RECORD_WRITTEN products=%d' % len(products))


def cmd_self_test():
    rec = json.loads(ADMISSION.read_text())
    assert validate(rec) == [], 'self-test: the real record must pass: %s' % validate(rec)
    def bad(mut):
        r = copy.deepcopy(rec)
        mut(r)
        return validate(r)
    cases = {
        'flipped project digest': lambda r: r['project_files'].__setitem__(sorted(r['project_files'])[0], '0' * 64),
        'dropped project file': lambda r: r['project_files'].pop(sorted(r['project_files'])[0]),
        'wrong commit': lambda r: r['upstreams'][0].__setitem__('commit', '0' * 40),
        'wrong license id': lambda r: r['upstreams'][0].__setitem__('license_id', 'MIT'),
        'invented file name': lambda r: r['upstreams'][0]['files_used'].append('nope.c'),
        'wrong frozen digest': lambda r: r.__setitem__('upstream_record_sha256', '0' * 64),
        'wrong producer': lambda r: r['producer'].__setitem__('compiler_sha256', '0' * 64),
        'short product digest': lambda r: r['products'].__setitem__(sorted(r['products'])[0], 'abc'),
        'dropped product': lambda r: r['products'].pop(sorted(r['products'])[0]),
        'redistribution authorized': lambda r: r.__setitem__('redistribution_authorized', True),
        'committed upstream file listed': lambda r: r.__setitem__('committed_upstream_files', ['md5.c']),
        'path in record': lambda r: r.__setitem__('claim', '/Users/x'),
    }
    for name, mut in cases.items():
        assert bad(mut), 'self-test: %s was accepted' % name
    print('WORKLOADS_SELF_TEST_PASS cases=%d' % (len(cases) + 1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--self-test', action='store_true')
    sub = p.add_subparsers(dest='cmd')
    for name in ('run', 'record'):
        r = sub.add_parser(name)
        r.add_argument('--sources', default=str(DEFAULT_SOURCES))
        r.add_argument('--archive', default=str(devkit_build.DEFAULT_ARCHIVE))
        r.add_argument('--workloads', default=str(WORK), help=argparse.SUPPRESS)
        if name == 'run':
            r.add_argument('--runner', default=str(DEFAULT_RUNNER))
            r.add_argument('--only')
            r.add_argument('--soak', action='store_true')
    sub.add_parser('check')
    a = p.parse_args()
    if a.self_test:
        return cmd_self_test()
    if a.cmd == 'run':
        sys.exit(cmd_run(a))
    if a.cmd == 'record':
        return cmd_record(a)
    if a.cmd == 'check':
        sys.exit(cmd_check())
    p.error('a command or --self-test is required')


if __name__ == '__main__':
    main()
