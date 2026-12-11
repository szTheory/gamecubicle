#!/usr/bin/env python3
"""Measure independent canonical lanes on the current commit in a disposable full-history clone."""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
LANES = ('normal', 'sanitizer')
WARM = {'normal': 36.98, 'sanitizer': 45.41}
COLD = {'normal': 82.17, 'sanitizer': 100.89}
CONDITIONS = ('pristine', 'build-file-edit', 'restored', *('warm' for _ in range(5)))
COMMENT = b'\n# Local canonical-cost measurement: force one build-file reconfiguration.\n'
TIMINGS = {'prepare_seconds', 'configure_seconds', 'build_seconds', 'native_controls_seconds',
           'package_seconds', 'total_seconds'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', repo, *args], text=True).strip()


@contextlib.contextmanager
def snapshot(task, revision):
    with tempfile.TemporaryDirectory(prefix='gamecubicle-' + task + '-') as tmp:
        work = Path(tmp).resolve()
        repo = work / 'source'
        subprocess.run(['git', 'clone', '--quiet', '--no-local', '--no-checkout', ROOT, repo], check=True)
        git(repo, 'checkout', '--quiet', '--detach', revision)
        require(git(repo, 'rev-parse', 'HEAD') == revision and
                git(repo, 'rev-parse', '--is-shallow-repository') == 'false', 'private snapshot identity/history')
        yield repo, work


def write_record(path, obj):
    path = Path(path)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, prefix='.' + path.name + '-',
                                     delete=False) as handle:
        stage = Path(handle.name)
        try:
            json.dump(obj, handle, separators=(',', ':'), allow_nan=False)
            handle.write('\n')
            handle.close()
            stage.replace(path)
        finally:
            stage.unlink(missing_ok=True)


def command(lane):
    return ['nice', '-n', '10', 'python3', 'tools/check.py', '--build-dir',
            'build' if lane == 'normal' else 'build-sanitizers'] + (['--sanitizers'] if lane == 'sanitizer' else [])


def low_priority():
    # Darwin nice(1) can print a permission error and still exec the command successfully.
    probe = subprocess.run(['nice', '-n', '10', 'python3', '-I', '-c',
                            'import os; print(os.getpriority(os.PRIO_PROCESS, 0))'],
                           text=True, capture_output=True, check=True)
    require(not probe.stderr and int(probe.stdout) >= 10, 'unable to establish nice 10: ' + probe.stderr.strip())
    return int(probe.stdout)


def read_proof(path):
    data = path.read_bytes()
    return json.loads(data), sha(data)


def measure(repo, work, lane, condition, number):
    cmd = command(lane)
    build = repo / cmd[6]
    established = (build / 'CMakeCache.txt').exists()
    require(established == (condition != 'pristine'), 'unexpected initial build directory state')
    log = work / ('%s-%d.log' % (lane, number))
    env = dict(os.environ, TMPDIR=str(work), PYTHONDONTWRITEBYTECODE='1')
    for key in ('GC_SI_MUTANTS_FRESH', 'GC_IRQ_MUTANTS_FRESH', 'GC_CTEST_SERIAL'):
        env.pop(key, None)
    started = now()
    load = os.getloadavg()[0]
    before = time.monotonic()
    print('%s %s %s started (load %.2f)' % (started, condition, lane, load), flush=True)
    with log.open('wb') as out:
        run = subprocess.run(cmd, cwd=repo, env=env, stdout=out, stderr=subprocess.STDOUT)
    elapsed = time.monotonic() - before
    if run.returncode:
        raise ValueError('%s %s exited %d\n%s' % (condition, lane, run.returncode,
                         log.read_text(errors='replace')[-4000:].replace(str(work), '<scratch>')))
    receipt, source = read_proof(build / 'check-report.json')
    proof = {}
    for kind in ('si', 'irq'):
        row, record_sha = read_proof(build / (kind + '-mutants-record.json'))
        proof[kind] = {k: row[k] for k in ('mode', 'key', 'total_seconds')}
        proof[kind].update(record_sha256=record_sha, warm_seconds=row.get('warm_seconds'))
        require(row['control'] and all(v == 'passed' for v in row['control'].values()) and
                receipt[kind + '_mutants']['unmutated_control'] == 'passed', 'campaign control')
        require(all(v['outcome'] == receipt[kind + '_mutants'][k] and v['outcome'].startswith('detected:')
                    for k, v in row['mutants'].items()), 'campaign receipt disagreement')
    coverage = ('PASS: independent installed/relocated consumer and package identity controls' if lane == 'normal'
                else 'PASS: actual ASan+UBSan compile/link and full native execution')
    require(coverage in log.read_text().splitlines(), 'missing actual lane coverage')
    # Keep the timing and inventory evidence without embedding machine-local build paths.
    return {'round': number, 'condition': condition, 'lane': lane, 'command': cmd, 'started': started,
            'finished': now(), 'load1': load, 'elapsed_seconds': elapsed, 'established_build': established,
            'cmake_sha256': sha((repo / 'CMakeLists.txt').read_bytes()), 'receipt_sha256': source,
            'status': receipt['status'], 'sanitizers': receipt['sanitizers'], 'coverage': coverage,
            'package': receipt['package']['status'], 'stages': receipt['si_stages_landed'],
            'ctest_jobs': receipt['ctest_jobs'], 'timings': receipt['timings'], 'campaigns': proof}


def positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def verify(cost):
    rev = cost['commit']
    model = subprocess.check_output(['git', '-C', ROOT, 'show', rev + ':CMakeLists.txt'])
    original, edit = sha(model), sha(model + COMMENT)
    require(cost['schema'] == 1 and cost['original_sha256'] == cost['restored_sha256'] == original
            and cost['edit_sha256'] == edit and original != edit, 'build edit/restoration')
    require(cost['platform'] and cost['architecture'] and cost['tree'] == git(ROOT, 'rev-parse', rev + '^{tree}'),
            'cost source identity')
    require(type(cost['nice']) is int and cost['nice'] >= 10, 'cost priority')
    rows = cost['observations']
    require(len(rows) == len(CONDITIONS) * len(LANES), 'canonical round inventory')
    seen = set()
    stage_inventory = rows[0]['stages']
    pin = git(ROOT, 'show', rev + ':fixtures/si-stages.txt').splitlines()
    require(set(stage_inventory) == set(pin) and len(set(pin)) == len(pin) == len(stage_inventory),
            'canonical stage pin inventory')
    keys = {}
    previous_end = ''
    for index, row in enumerate(rows):
        number, lane_idx = divmod(index, 2)
        lane = LANES[lane_idx]
        condition = CONDITIONS[number]
        require(row['round'] == number + 1 and row['condition'] == condition and row['lane'] == lane,
                'wrong lane order or condition')
        require(row['command'] == command(lane) and row['sanitizers'] is (lane == 'sanitizer')
                and row['status'] == 'passed' and row['package'] ==
                ('passed' if lane == 'normal' else 'not_applicable_development'), 'canonical lane coverage')
        require(row['coverage'] == ('PASS: independent installed/relocated consumer and package identity controls'
                if lane == 'normal' else 'PASS: actual ASan+UBSan compile/link and full native execution'),
                'canonical lane marker')
        require(row['established_build'] is (number != 0) and row['stages'] == stage_inventory, 'build/inventory')
        require(row['cmake_sha256'] == (edit if number == 1 else original), 'wrong build file')
        require(TIMINGS <= row['timings'].keys() and all(positive(t) for t in row['timings'].values()),
                'missing or invalid canonical timing')
        require(row['receipt_sha256'] not in seen and len(row['receipt_sha256']) == 64, 'duplicate check receipt')
        seen.add(row['receipt_sha256'])
        require(previous_end <= row['started'] <= row['finished'] and row['load1'] >= 0 and
                row['elapsed_seconds'] >= row['timings']['total_seconds'], 'overlap or invalid timing')
        previous_end = row['finished']
        require(set(row['campaigns']) == {'si', 'irq'}, 'campaign inventory')
        for kind, campaign in row['campaigns'].items():
            require(campaign['mode'] == ('warm' if condition == 'warm' else 'cold')
                    and positive(campaign['total_seconds']) and len(campaign['record_sha256']) == 64
                    and len(campaign['key']) == 64, 'campaign mode or source')
            if number == 0:
                keys[lane, kind] = campaign['key']
            require((keys[lane, kind] == campaign['key']) == (number != 1), 'campaign edit/cache-key proof')
            if condition == 'warm':
                require(positive(campaign['warm_seconds']), 'missing warm lookup timing')
            else:
                require(campaign['warm_seconds'] is None, 'cold campaign has warm timing')
    decisions = {}
    for lane in LANES:
        cold = next(r for r in rows if r['lane'] == lane and r['condition'] == 'build-file-edit')
        warm = min(r['timings']['total_seconds'] for r in rows if r['lane'] == lane and r['condition'] == 'warm')
        irq = cold['campaigns']['irq']['total_seconds']
        decisions[lane] = {}
        for label, value, bound in (('cold', cold['timings']['total_seconds'], COLD[lane]),
                                    ('warm', warm, WARM[lane]), ('irq_campaign_target', irq, 450),
                                    ('irq_campaign_hook_cap', irq, 900)):
            decisions[lane][label] = {'seconds': value, 'bound_seconds': bound,
                                      'decision': 'pass' if value <= bound else 'miss'}
    return decisions


def collect(revision):
    priority = low_priority()
    with snapshot('canonical-cost', revision) as (repo, work):
        cmake = repo / 'CMakeLists.txt'
        original = cmake.read_bytes()
        result = {'schema': 1, 'platform': platform.system(), 'architecture': platform.machine(),
                  'commit': revision, 'tree': git(repo, 'rev-parse', 'HEAD^{tree}'), 'nice': priority,
                  'original_sha256': sha(original), 'edit_sha256': sha(original + COMMENT), 'observations': []}
        try:
            for number, condition in enumerate(CONDITIONS, 1):
                if condition == 'build-file-edit':
                    cmake.write_bytes(original + COMMENT)
                elif condition == 'restored':
                    cmake.write_bytes(original)
                for lane in LANES:
                    row = measure(repo, work, lane, condition, number)
                    print('  total %.2fs, SI %s, IRQ %s' % (row['timings']['total_seconds'],
                          row['campaigns']['si']['mode'], row['campaigns']['irq']['mode']), flush=True)
                    result['observations'].append(row)
        finally:
            if cmake.read_bytes() != original:
                cmake.write_bytes(original)
        result['restored_sha256'] = sha(cmake.read_bytes())
        require(not git(repo, 'diff', '--name-only', 'HEAD'), 'checkout restoration failed')
        result['decisions'] = verify(result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect', required=True, action='store_true')
    parser.add_argument('--record', required=True, type=Path)
    parser.add_argument('--revision', help='full commit for replay (defaults to HEAD)')
    args = parser.parse_args()
    require(not args.record.exists(), 'record already exists')
    revision = args.revision or git(ROOT, 'rev-parse', 'HEAD')
    require(len(revision) == 40 and all(c in '0123456789abcdef' for c in revision), 'expected full commit')
    write_record(args.record, collect(revision))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(print('CANONICAL_COST_ERROR', error, file=sys.stderr) or 2)
