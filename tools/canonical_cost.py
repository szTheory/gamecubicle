#!/usr/bin/env python3
"""Measure independent canonical lanes on the current commit in a disposable full-history clone."""
import argparse
import ast
import contextlib
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import statistics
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


def git_output(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()


def tool_identity():
    found = {}
    for label, command in (('cc', [os.environ.get('CC') or 'cc', '--version']),
                           ('cmake', ['cmake', '--version'])):
        try:
            out = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30,
                                 text=True, errors='replace').stdout
            found[label] = (out.splitlines() or ['unknown'])[0]
        except (OSError, subprocess.SubprocessError):
            found[label] = 'unavailable'
    return found


def revision_inventory(root, revision, lane):
    path = 'tools/si_mutants.py' if lane == 'si' else 'tools/irq_mutants.py'
    source = git_output(root, 'show', revision + ':' + path)
    tree = ast.parse(source, filename=path)
    assignment = next((node for node in tree.body if isinstance(node, ast.Assign)
                       and any(isinstance(target, ast.Name) and target.id == 'MUTANTS'
                               for target in node.targets)), None)
    require(assignment is not None and isinstance(assignment.value, ast.Tuple), 'missing literal mutant inventory: ' + path)
    rows = []
    for row in assignment.value.elts:
        require(isinstance(row, ast.Tuple) and len(row.elts) >= 5, 'invalid mutant row in ' + path)
        try:
            name, primary = ast.literal_eval(row.elts[0]), ast.literal_eval(row.elts[4])
        except (ValueError, TypeError) as error:
            raise ValueError('non-literal mutant name or primary in ' + path) from error
        rows.append({'name': name, 'primary': primary})
    require(rows and len({row['name'] for row in rows}) == len(rows), 'empty or duplicate mutant inventory: ' + path)
    return rows


def revision_wait(root, revision, lane):
    path = 'tools/si_mutants.py' if lane == 'si' else 'tools/irq_mutants.py'
    source = git_output(root, 'show', revision + ':' + path)
    return source_wait(ast.parse(source, filename=path), path)


def source_wait(tree, path):
    settle = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == 'SETTLE'
                                                for target in node.targets):
            settle = ast.literal_eval(node.value)
            break
    campaign = next((node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'Campaign'), None)
    mutant = next((node for node in campaign.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and node.name == 'mutant'), None) if campaign is not None else None
    require(mutant is not None, 'missing campaign mutant method: ' + path)
    total = 0.0
    for node in ast.walk(mutant):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and
                isinstance(node.func.value, ast.Name) and node.func.value.id == 'time' and
                node.func.attr == 'sleep'):
            continue
        require(len(node.args) == 1, 'unmeasured sleep call in campaign mutant: ' + path)
        argument = node.args[0]
        if isinstance(argument, ast.Name) and argument.id == 'SETTLE':
            value = settle
        else:
            try:
                value = ast.literal_eval(argument)
            except (ValueError, TypeError) as error:
                raise ValueError('unmeasured sleep duration in campaign mutant: ' + path) from error
        require(type(value) in (int, float) and math.isfinite(value) and value >= 0,
                'invalid sleep duration in campaign mutant: ' + path)
        total += float(value)
    return total


def current_wait(root, lane):
    path = root / 'tools' / ('si_mutants.py' if lane == 'si' else 'irq_mutants.py')
    tree = ast.parse(path.read_text(), filename=str(path))
    return source_wait(tree, str(path))


def iso_time(value):
    require(type(value) is str, 'observation timestamp')
    try:
        return dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as error:
        raise ValueError('invalid observation timestamp') from error


def digest_string(value):
    return type(value) is str and len(value) == 64 and all(char in '0123456789abcdef' for char in value)


def verify_lever_data(data, root=ROOT, verify_git=True, expected_host=None, expected_tools=None):
    require(type(data) is dict and data.get('schema') == 1, 'lever schema')
    baseline, candidate = data.get('baseline'), data.get('candidate')
    require(type(baseline) is dict and type(candidate) is dict, 'baseline/candidate revisions')
    versions = {'baseline': baseline, 'candidate': candidate}
    committed = data.get('committed_wait_seconds')
    require(type(committed) is dict and set(committed) == {'si', 'irq'}, 'committed wait settings')
    require(all(type(committed[lane]) in (int, float) and math.isfinite(committed[lane]) and
                committed[lane] >= 0 for lane in ('si', 'irq')), 'invalid committed wait setting')
    for label, version in versions.items():
        revision = version.get('revision')
        require(type(revision) is str and re.fullmatch('[0-9a-f]{40}', revision), label + ' revision identity')
        require(type(version.get('tree')) is str and re.fullmatch('[0-9a-f]{40}', version['tree']),
                label + ' tree identity')
        require(type(version.get('wait_seconds')) is dict and set(version['wait_seconds']) == {'si', 'irq'},
                label + ' wait settings')
        require(type(version.get('inventories')) is dict and set(version['inventories']) == {'si', 'irq'},
                label + ' campaign inventory')
        for lane in ('si', 'irq'):
            require(type(version['wait_seconds'][lane]) in (int, float) and
                    math.isfinite(version['wait_seconds'][lane]) and version['wait_seconds'][lane] >= 0,
                    label + ' wait setting for ' + lane)
            rows = version['inventories'][lane]
            require(type(rows) is list and rows and all(type(row) is dict and
                    type(row.get('name')) is str and type(row.get('primary')) is str for row in rows),
                    label + ' ordered inventory for ' + lane)
            require(len({row['name'] for row in rows}) == len(rows), label + ' duplicate member for ' + lane)
    require(baseline['revision'] != candidate['revision'], 'baseline and candidate revisions must differ')
    require(baseline['tree'] != candidate['tree'], 'baseline and candidate trees must differ')
    require(baseline['inventories'] == candidate['inventories'], 'baseline and candidate member sets differ')

    if verify_git:
        for label, version in versions.items():
            revision = version['revision']
            require(git_output(root, 'rev-parse', revision + '^{tree}') == version['tree'],
                    label + ' revision/tree mismatch')
            for lane in ('si', 'irq'):
                require(revision_inventory(root, revision, lane) == version['inventories'][lane],
                        label + ' is not the exact source mutant inventory for ' + lane)
                require(math.isclose(revision_wait(root, revision, lane), version['wait_seconds'][lane],
                                     rel_tol=0.0, abs_tol=1e-12), label + ' wait setting does not match source')
        changed = git_output(root, 'diff', '--name-only', baseline['revision'] + '..' + candidate['revision'])
        expected_changed = sorted(changed.splitlines()) if changed else []
        require(data.get('changed_files') == expected_changed, 'changed-files list does not match revisions')
        for lane in ('si', 'irq'):
            require(math.isclose(current_wait(root, lane), committed[lane],
                                 rel_tol=0.0, abs_tol=1e-12), 'committed wait setting mismatch for ' + lane)

    host = data.get('host')
    tools = data.get('toolchain')
    require(type(host) is dict and type(tools) is dict, 'host/toolchain identity')
    require(all(type(host.get(key)) is str and host[key] for key in ('platform', 'architecture', 'release')),
            'incomplete host identity')
    require(all(type(tools.get(key)) is str and tools[key] for key in ('cc', 'cmake')),
            'incomplete toolchain identity')
    if expected_host is not None:
        require(host == expected_host, 'measurement host differs from checker host')
    if expected_tools is not None:
        require(tools == expected_tools, 'measurement toolchain differs from checker toolchain')

    freshness = data.get('freshness_control')
    require(type(freshness) is dict and freshness.get('status') in ('pass', 'fail'),
            'freshness control status')
    require(freshness.get('command') == 'python3 -I tests/campaign_freshness.py', 'freshness command identity')
    if freshness['status'] == 'fail':
        require(type(freshness.get('reason')) is str and freshness['reason'].strip(),
                'failed freshness control has no recorded reason')
    decision = data.get('decision')
    require(decision in ('remove_waits', 'retain_waits'), 'missing measured lever decision')
    unsafe_retention = decision == 'retain_waits' and freshness['status'] == 'fail'
    positive_controls, stale_replays = freshness.get('positive'), freshness.get('stale_replay')
    require(type(positive_controls) is dict and type(stale_replays) is dict,
            'freshness control inventory')
    for lane in ('si', 'irq'):
        positive_row = positive_controls.get(lane)
        stale_row = stale_replays.get(lane)
        require(type(positive_row) is dict and positive_row.get('control') in ('passed', 'failed') and
                all(type(positive_row.get(field)) is bool for field in
                    ('named_detections', 'products_recreated', 'source_restored')),
                'positive freshness control for ' + lane)
        require(type(stale_row) is dict and type(stale_row.get('primary')) is str and
                stale_row.get('outcome') == 'detected:' + stale_row['primary'] and
                type(stale_row.get('rejected_before_compile')) is bool and
                type(stale_row.get('record_written')) is bool and
                type(stale_row.get('cache_entries')) is int and stale_row['cache_entries'] >= 0,
                'stale replay control for ' + lane)
        if freshness['status'] == 'pass':
            require(positive_row['control'] == 'passed' and positive_row['named_detections'] and
                    positive_row['products_recreated'] and positive_row['source_restored'] and
                    stale_row['rejected_before_compile'] and not stale_row['record_written'] and
                    stale_row['cache_entries'] == 0, 'freshness controls did not pass for ' + lane)

    observations = data.get('observations')
    require(type(observations) is list, 'observation list')
    expected = {(label, lane, replicate, mode) for label in ('baseline', 'candidate')
                for lane in ('si', 'irq') for replicate in (1, 2) for mode in ('cold', 'warm')}
    keyed = {}
    chronological = []
    for row in observations:
        require(type(row) is dict, 'observation row')
        label, lane, replicate, mode = row.get('revision_label'), row.get('lane'), row.get('replicate'), row.get('mode')
        require(type(label) is str and type(lane) is str and type(replicate) is int and type(mode) is str,
                'observation key types')
        key = (label, lane, replicate, mode)
        require(key in expected and key not in keyed, 'missing, duplicate, or unexpected campaign observation')
        version = versions[label]
        require(row.get('revision') == version['revision'] and row.get('tree') == version['tree'],
                'observation source identity mismatch')
        require(row.get('inventory') == version['inventories'][lane], 'observation member set mismatch')
        ordered = row.get('ordered_results')
        require(type(ordered) is list and len(ordered) == len(version['inventories'][lane]),
                'missing ordered campaign outcomes')
        for expected_member, outcome in zip(version['inventories'][lane], ordered):
            require(type(outcome) is dict and outcome.get('name') == expected_member['name'] and
                    outcome.get('primary') == expected_member['primary'], 'campaign outcome identity mismatch')
            exact_detection = outcome.get('outcome') == 'detected:' + expected_member['primary']
            if label == 'baseline' or not unsafe_retention:
                require(exact_detection, 'campaign did not detect the exact named primary')
                require(type(outcome.get('failing')) is list and
                        expected_member['primary'] in outcome['failing'],
                        'campaign failure list omitted its named primary')
            else:
                valid_failure = outcome.get('outcome') in ('timeout', 'build_error', 'crashed', 'survived',
                                                           'missing_artifact') or (
                    type(outcome.get('outcome')) is str and outcome['outcome'].startswith('wrong_primary:'))
                require(exact_detection or valid_failure, 'candidate failure outcome is not classified')
                require(type(outcome.get('failing')) is list, 'candidate failure list')
                if exact_detection:
                    require(expected_member['primary'] in outcome['failing'],
                            'campaign failure list omitted its named primary')
            if label == 'candidate':
                source = outcome.get('source')
                products = outcome.get('artifacts')
                fresh = outcome.get('freshness')
                control_purged = row.get('control_purged')
                require(type(source) is dict and source.get('before') == source.get('restored') and
                        source.get('mutated') != source.get('before'), 'candidate source restore evidence')
                require(type(products) is dict and all(type(products.get(kind)) is list and products[kind]
                        for kind in ('objects', 'archives', 'executables')), 'candidate artifact inventory')
                require(type(fresh) is dict and fresh.get('absent_before_compile') == products and
                        type(fresh.get('present_after_compile')) is dict,
                        'candidate artifact freshness evidence')
                require(type(control_purged) is list and control_purged and
                        all(type(path) is str for path in control_purged) and
                        type(fresh.get('purged_before_compile')) is list and
                        type(fresh.get('purged_after_run')) is list, 'candidate purge evidence')
                all_products = set(products['objects'] + products['archives'] + products['executables'])
                present = fresh['present_after_compile']
                require(all(type(present.get(kind)) is list for kind in ('objects', 'archives', 'executables')) and
                        set(path for group in present.values() for path in group) <= all_products,
                        'candidate recreated products escaped their artifact inventory')
                if exact_detection:
                    require(present == products and all_products <= set(fresh['purged_after_run']),
                            'candidate detected without fresh products or cleanup')
                else:
                    require(unsafe_retention, 'candidate failure without retention disposition')
                    if outcome.get('outcome') in ('build_error', 'missing_artifact'):
                        require(type(outcome.get('missing')) is list and outcome['missing'] and
                                set(outcome['missing']) <= all_products,
                                'candidate missing-product failure lacks evidence')
                    else:
                        require(present == products and all_products <= set(fresh['purged_after_run']),
                                'candidate non-detection lacks rebuilt-product cleanup evidence')
        control = row.get('control')
        require(type(control) is dict and control and all(value == 'passed' for value in control.values()),
                'campaign unmutated control')
        require(type(row.get('tool_mode')) is str and row.get('fresh_env') is (mode == 'cold'),
                'campaign cold/warm request mismatch')
        require(positive(row.get('elapsed_seconds')) and positive(row.get('campaign_seconds')) and
                type(row.get('load1')) in (float, int) and math.isfinite(row['load1']) and row['load1'] >= 0,
                'invalid elapsed time or load observation')
        require(digest_string(row.get('record_sha256')) and digest_string(row.get('cache_key')),
                'missing campaign record or key digest')
        campaign_script = 'tools/si_mutants.py' if lane == 'si' else 'tools/irq_mutants.py'
        expected_command = ['python3', '-I', campaign_script, '--build-dir',
                            '<scratch-build-dir>', '--campaign']
        require(row.get('command') == expected_command, 'campaign command')
        start, finish = iso_time(row.get('started')), iso_time(row.get('finished'))
        require(start <= finish, 'negative observation interval')
        chronological.append((start, finish))
        cache_status = row.get('cache_status')
        cache_before, cache_after = row.get('cache_sha256_before'), row.get('cache_sha256_after')
        allow_cache_miss = unsafe_retention and label == 'candidate'
        if mode == 'cold':
            require(row.get('tool_mode') == 'cold' and row.get('record_warm_seconds') is None,
                    'cold request did not run a cold campaign')
            require(row['elapsed_seconds'] >= row['campaign_seconds'],
                    'cold wall time is shorter than its campaign record')
            if cache_status == 'published':
                require(cache_before is None and digest_string(cache_after) and
                        cache_after == row.get('cache_fingerprint'), 'cold cache publication fingerprint')
            else:
                require(allow_cache_miss and cache_status == 'miss' and cache_before is None and
                        cache_after is None and row.get('cache_fingerprint') is None,
                        'unrecorded cold cache miss')
        else:
            if row.get('tool_mode') == 'warm':
                require(cache_status == 'hit' and positive(row.get('record_warm_seconds')) and
                        cache_before == cache_after and digest_string(cache_before),
                        'same-key warm cache evidence')
                require(row['elapsed_seconds'] >= row['record_warm_seconds'] and
                        cache_before == row.get('cache_fingerprint'),
                        'warm wall time or cache fingerprint mismatch')
            else:
                require(allow_cache_miss and row.get('tool_mode') == 'cold' and
                        cache_status in ('miss', 'miss_published') and
                        row.get('record_warm_seconds') is None and
                        (cache_before is None or digest_string(cache_before)) and
                        (cache_after is None or digest_string(cache_after)) and
                        (row.get('cache_fingerprint') is None or row.get('cache_fingerprint') == cache_after),
                        'failed candidate cache lookup is not explicitly recorded')
        keyed[key] = row
    require(set(keyed) == expected and len(observations) == len(expected), 'incomplete cold/warm observation matrix')
    chronological.sort(key=lambda item: item[0])
    require(all(chronological[index - 1][1] <= chronological[index][0]
                for index in range(1, len(chronological))), 'campaign observations overlapped')

    comparison = {}
    for lane in ('si', 'irq'):
        lane_times = {}
        for label in ('baseline', 'candidate'):
            cold_rows = [keyed[(label, lane, replicate, 'cold')] for replicate in (1, 2)]
            for replicate, cold_row in enumerate(cold_rows, 1):
                warm_row = keyed[(label, lane, replicate, 'warm')]
                require(cold_row['cache_key'] == warm_row['cache_key'], 'warm row does not reuse the cold cache key')
                if warm_row['tool_mode'] == 'warm':
                    require(cold_row['cache_status'] == 'published' and warm_row['cache_status'] == 'hit' and
                            cold_row['cache_fingerprint'] == warm_row['cache_fingerprint'] and
                            cold_row['cache_sha256_after'] == warm_row['cache_sha256_before'],
                            'warm invocation did not reuse the cold cache file')
                    require(cold_row['campaign_seconds'] == warm_row['campaign_seconds'] and
                            cold_row['ordered_results'] == warm_row['ordered_results'] and
                            cold_row['control'] == warm_row['control'], 'warm hit changed measured outcomes')
                    require(warm_row['elapsed_seconds'] < cold_row['elapsed_seconds'],
                            'warm invocation was not an observed cache hit')
                else:
                    require(unsafe_retention and label == 'candidate',
                            'warm cache miss lacks an unsafe-candidate retention decision')
            lane_times[label] = [row['elapsed_seconds'] for row in cold_rows]
        require(keyed[('baseline', lane, 1, 'cold')]['cache_key'] !=
                keyed[('candidate', lane, 1, 'cold')]['cache_key'], 'different revisions share a campaign cache key')
        before, after = lane_times['baseline'], lane_times['candidate']
        metrics = {'baseline_mean_seconds': statistics.mean(before),
                   'baseline_range_seconds': max(before) - min(before),
                   'candidate_mean_seconds': statistics.mean(after),
                   'candidate_range_seconds': max(after) - min(after),
                   'mean_saving_seconds': statistics.mean(before) - statistics.mean(after),
                   'conservative_saving_seconds': min(before) - max(after),
                   'observed_spread_seconds': max(max(before) - min(before), max(after) - min(after))}
        comparison[lane] = metrics
        recorded = data.get('cold_comparison', {}).get(lane)
        require(type(recorded) is dict and set(recorded) == set(metrics), 'missing cold comparison for ' + lane)
        require(all(type(recorded[key]) in (float, int) and math.isclose(float(recorded[key]), value,
                    rel_tol=0.0, abs_tol=1e-6) for key, value in metrics.items()),
                'cold difference does not recompute for ' + lane)

    decision = data.get('decision')
    require(decision in ('remove_waits', 'retain_waits') and type(data.get('decision_reason')) is str
            and data['decision_reason'].strip(), 'missing measured lever decision')
    safe = freshness['status'] == 'pass' and all(freshness['positive'][lane]['control'] == 'passed' and
               freshness['positive'][lane]['named_detections'] is True and
               freshness['stale_replay'][lane]['rejected_before_compile'] is True and
               freshness['stale_replay'][lane]['cache_entries'] == 0 for lane in ('si', 'irq'))
    benefit_supported = all(comparison[lane]['conservative_saving_seconds'] > 0 for lane in ('si', 'irq'))
    cache_integrity = all(keyed[(label, lane, replicate, 'cold')]['cache_status'] == 'published' and
                          keyed[(label, lane, replicate, 'warm')]['tool_mode'] == 'warm' and
                          keyed[(label, lane, replicate, 'warm')]['cache_status'] == 'hit'
                          for label in ('baseline', 'candidate') for lane in ('si', 'irq')
                          for replicate in (1, 2))
    if decision == 'remove_waits':
        require(safe and benefit_supported and cache_integrity,
                'wait removal lacks freshness safety, measured benefit or true warm hits')
        require(all(candidate['wait_seconds'][lane] == 0 and committed[lane] == 0 for lane in ('si', 'irq')),
                'removed waits do not match candidate and committed settings')
    else:
        require(not safe or not benefit_supported or not cache_integrity,
                'retention is unsupported when safe measured benefit exists')
        require(all(committed[lane] > 0 for lane in ('si', 'irq')), 'retention does not keep both waits')
    return {'decision': decision, 'comparison': comparison}


def read_lever(path):
    content = Path(path).read_text()
    fences = re.findall(r'(?ms)^```json[ \t]*\n(.*?)\n```[ \t]*$', content)
    require(len(fences) == 1, 'expected exactly one fenced JSON comparison')
    try:
        result = json.loads(fences[0])
    except json.JSONDecodeError as error:
        raise ValueError('invalid fenced JSON comparison') from error
    return result


def self_test_lever():
    inventories = {'si': [{'name': 'mutant_a', 'primary': 'case_a'},
                          {'name': 'mutant_b', 'primary': 'case_b'}],
                   'irq': [{'name': 'mutant_c', 'primary': 'case_c'},
                           {'name': 'mutant_d', 'primary': 'case_d'}]}
    versions = {'baseline': {'revision': 'a' * 40, 'tree': '1' * 40, 'wait_seconds': {'si': 1.1, 'irq': 1.1},
                             'inventories': inventories},
                'candidate': {'revision': 'b' * 40, 'tree': '2' * 40, 'wait_seconds': {'si': 0.0, 'irq': 0.0},
                              'inventories': inventories}}
    host = {'platform': 'test', 'architecture': 'test', 'release': 'test'}
    tools = {'cc': 'test compiler', 'cmake': 'test cmake'}
    stale = {'si': {'outcome': 'detected:case_a', 'primary': 'case_a', 'rejected_before_compile': True,
                    'record_written': False, 'cache_entries': 0},
             'irq': {'outcome': 'detected:case_c', 'primary': 'case_c', 'rejected_before_compile': True,
                     'record_written': False, 'cache_entries': 0}}
    positive_rows = {lane: {'control': 'passed', 'named_detections': True, 'products_recreated': True,
                            'source_restored': True} for lane in ('si', 'irq')}
    data = {'schema': 1, **versions, 'changed_files': ['tools/si_mutants.py', 'tools/irq_mutants.py'],
            'host': host, 'toolchain': tools,
            'freshness_control': {'command': 'python3 -I tests/campaign_freshness.py', 'status': 'pass',
                                  'positive': positive_rows, 'stale_replay': stale},
            'committed_wait_seconds': {'si': 0.0, 'irq': 0.0}, 'decision': 'remove_waits',
            'decision_reason': 'synthetic pass', 'observations': [], 'cold_comparison': {}}
    tick = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    serial = 0
    for label in ('baseline', 'candidate'):
        for lane in ('si', 'irq'):
            for replicate in (1, 2):
                seconds = (40.0 if label == 'baseline' else 30.0) + replicate
                results = []
                for member in inventories[lane]:
                    artifacts = {'objects': ['obj.o'], 'archives': ['lib.a'], 'executables': ['test-bin']}
                    all_products = artifacts['objects'] + artifacts['archives'] + artifacts['executables']
                    results.append({'name': member['name'], 'primary': member['primary'],
                                    'outcome': 'detected:' + member['primary'], 'failing': [member['primary']],
                                    'source': {'before': 'a', 'mutated': 'b', 'restored': 'a'},
                                    'artifacts': artifacts, 'freshness': {'purged_before_compile': all_products,
                                        'absent_before_compile': artifacts, 'present_after_compile': artifacts,
                                        'purged_after_run': all_products}})
                cache_key_value = hashlib.sha256((label + lane).encode()).hexdigest()
                fingerprint = hashlib.sha256((label + lane + str(replicate)).encode()).hexdigest()
                for mode in ('cold', 'warm'):
                    serial += 1
                    start = tick + dt.timedelta(seconds=serial * 20)
                    elapsed = seconds + .1 if mode == 'cold' else .01
                    data['observations'].append({'revision_label': label, 'revision': versions[label]['revision'],
                        'tree': versions[label]['tree'], 'lane': lane, 'replicate': replicate, 'mode': mode,
                        'tool_mode': mode, 'fresh_env': mode == 'cold', 'started': start.isoformat(),
                        'finished': (start + dt.timedelta(seconds=5)).isoformat(), 'load1': 1.0,
                        'elapsed_seconds': elapsed, 'campaign_seconds': seconds, 'record_warm_seconds':
                        None if mode == 'cold' else .001, 'record_sha256': hashlib.sha256(
                        (label + lane + mode + str(replicate)).encode()).hexdigest(), 'cache_key': cache_key_value,
                        'cache_status': 'published' if mode == 'cold' else 'hit',
                        'cache_fingerprint': fingerprint, 'cache_sha256_before': fingerprint if mode == 'warm' else None,
                        'cache_sha256_after': fingerprint,
                        'command': ['python3', '-I', 'tools/' + lane + '_mutants.py', '--build-dir',
                                    '<scratch-build-dir>', '--campaign'],
                        'inventory': inventories[lane], 'ordered_results': results, 'control': {'test': 'passed'},
                        'control_purged': ['obj.o', 'lib.a', 'test-bin']})
    for lane in ('si', 'irq'):
        data['cold_comparison'][lane] = {'baseline_mean_seconds': 0, 'baseline_range_seconds': 0,
            'candidate_mean_seconds': 0, 'candidate_range_seconds': 0, 'mean_saving_seconds': 0,
            'conservative_saving_seconds': 0, 'observed_spread_seconds': 0}
    def derived(sample):
        for lane in ('si', 'irq'):
            before = [row['elapsed_seconds'] for row in sample['observations']
                      if row['revision_label'] == 'baseline' and row['lane'] == lane and row['mode'] == 'cold']
            after = [row['elapsed_seconds'] for row in sample['observations']
                     if row['revision_label'] == 'candidate' and row['lane'] == lane and row['mode'] == 'cold']
            sample['cold_comparison'][lane] = {'baseline_mean_seconds': statistics.mean(before),
                'baseline_range_seconds': max(before) - min(before),
                'candidate_mean_seconds': statistics.mean(after),
                'candidate_range_seconds': max(after) - min(after),
                'mean_saving_seconds': statistics.mean(before) - statistics.mean(after),
                'conservative_saving_seconds': min(before) - max(after),
                'observed_spread_seconds': max(max(before) - min(before), max(after) - min(after))}
    derived(data)
    verify_lever_data(data, verify_git=False)

    mutations = []
    def rejected(label, edit):
        broken = json.loads(json.dumps(data))
        edit(broken)
        try:
            verify_lever_data(broken, verify_git=False)
        except ValueError:
            mutations.append(label)
        else:
            raise AssertionError('lever self-test accepted ' + label)
    def erase_measured_benefit(sample):
        for lane in ('si', 'irq'):
            for replicate in (1, 2):
                before = next(row for row in sample['observations'] if row['revision_label'] == 'baseline'
                              and row['lane'] == lane and row['replicate'] == replicate and row['mode'] == 'cold')
                after = next(row for row in sample['observations'] if row['revision_label'] == 'candidate'
                             and row['lane'] == lane and row['replicate'] == replicate and row['mode'] == 'cold')
                after['elapsed_seconds'] = before['elapsed_seconds']
                after['campaign_seconds'] = before['campaign_seconds']
                warm = next(row for row in sample['observations'] if row['revision_label'] == 'candidate'
                            and row['lane'] == lane and row['replicate'] == replicate and row['mode'] == 'warm')
                warm['campaign_seconds'] = after['campaign_seconds']
        derived(sample)
    rejected('missing cold observation', lambda row: row['observations'].pop(0))
    rejected('missing warm observation', lambda row: row['observations'].pop())
    rejected('changed mutant membership', lambda row: row['candidate']['inventories']['si'].pop())
    rejected('same source revision', lambda row: row['candidate'].__setitem__('revision', row['baseline']['revision']))
    rejected('warm row relabeled cold', lambda row: row['observations'][1].__setitem__('mode', 'cold'))
    rejected('unsupported removal decision', erase_measured_benefit)
    rejected('stale credit or cache', lambda row: row['freshness_control']['stale_replay']['irq'].__setitem__(
        'cache_entries', 1))
    rejected('warm key mismatch', lambda row: row['observations'][1].__setitem__('cache_key', 'f' * 64))
    retained = json.loads(json.dumps(data))
    erase_measured_benefit(retained)
    retained['decision'] = 'retain_waits'
    retained['committed_wait_seconds'] = {'si': 1.1, 'irq': 1.1}
    verify_lever_data(retained, verify_git=False)
    retained_after_safety_failure = json.loads(json.dumps(data))
    retained_after_safety_failure['freshness_control']['status'] = 'fail'
    retained_after_safety_failure['freshness_control']['reason'] = 'synthetic stale replay was credited'
    retained_after_safety_failure['freshness_control']['positive']['si'].update(
        control='failed', products_recreated=False)
    retained_after_safety_failure['freshness_control']['stale_replay']['si'].update(
        rejected_before_compile=False, record_written=True, cache_entries=1)
    retained_after_safety_failure['decision'] = 'retain_waits'
    retained_after_safety_failure['decision_reason'] = 'retained after failed freshness negative control'
    retained_after_safety_failure['committed_wait_seconds'] = {'si': 1.1, 'irq': 1.1}
    verify_lever_data(retained_after_safety_failure, verify_git=False)
    retained_after_uncached_failure = json.loads(json.dumps(data))
    failed_gate = retained_after_uncached_failure['freshness_control']
    failed_gate['status'] = 'fail'
    failed_gate['reason'] = 'synthetic candidate freshness failure blocked cache publication'
    failed_gate['positive']['si'].update(control='failed', named_detections=False,
                                         products_recreated=False)
    for row in retained_after_uncached_failure['observations']:
        if row['revision_label'] != 'candidate' or row['lane'] != 'si':
            continue
        row['cache_status'] = 'miss'
        row['cache_fingerprint'] = None
        row['cache_sha256_after'] = None
        if row['mode'] == 'warm':
            row['tool_mode'] = 'cold'
            row['record_warm_seconds'] = None
            row['cache_sha256_before'] = None
            row['elapsed_seconds'] = row['campaign_seconds'] + 0.1
        row['ordered_results'][0].update(outcome='missing_artifact', failing=[], missing=['obj.o'])
        row['ordered_results'][0]['freshness']['present_after_compile'] = {
            'objects': [], 'archives': [], 'executables': []}
        row['ordered_results'][0]['freshness']['purged_after_run'] = []
    derived(retained_after_uncached_failure)
    retained_after_uncached_failure['decision'] = 'retain_waits'
    retained_after_uncached_failure['decision_reason'] = 'retained because candidate freshness failed and no warm cache was published'
    retained_after_uncached_failure['committed_wait_seconds'] = {'si': 1.1, 'irq': 1.1}
    verify_lever_data(retained_after_uncached_failure, verify_git=False)
    print('CANONICAL_COST_LEVER_SELF_TEST_PASS ' + json.dumps({'negative_controls': mutations,
          'retention_on_inconclusive': 'pass', 'retention_on_failed_safety': 'pass',
          'retention_on_uncached_candidate_failure': 'pass'}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect', action='store_true')
    parser.add_argument('--record', type=Path)
    parser.add_argument('--revision', help='full commit for replay (defaults to HEAD)')
    parser.add_argument('--check-lever', type=Path, metavar='PATH')
    parser.add_argument('--self-test-lever', action='store_true')
    args = parser.parse_args()
    if args.self_test_lever:
        require(not args.collect and args.check_lever is None, 'self-test-lever cannot be combined with another mode')
        self_test_lever()
        return
    if args.check_lever is not None:
        require(not args.collect, 'check-lever cannot be combined with collect')
        data = read_lever(args.check_lever)
        result = verify_lever_data(data, root=ROOT, verify_git=True,
            expected_host={'platform': platform.system(), 'architecture': platform.machine(),
                           'release': platform.release()}, expected_tools=tool_identity())
        print('CANONICAL_COST_LEVER_PASS ' + json.dumps(result, sort_keys=True))
        return
    require(args.collect and args.record is not None, 'use --collect --record PATH, --check-lever PATH, or --self-test-lever')
    require(not args.record.exists(), 'record already exists')
    revision = args.revision or git(ROOT, 'rev-parse', 'HEAD')
    require(len(revision) == 40 and all(c in '0123456789abcdef' for c in revision), 'expected full commit')
    write_record(args.record, collect(revision))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(print('CANONICAL_COST_ERROR', error, file=sys.stderr) or 2)
