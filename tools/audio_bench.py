#!/usr/bin/env python3
"""Evaluate the registered performance sitting. See the Phase 22 benchmark registration."""
import argparse
import datetime
from fractions import Fraction
import hashlib
import json
import math
import os
import platform
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import bench_verdict as frozen
import canonical_cost as cost

REVISION = '77b5ef8f11c3fe7ce03c8fb4599a21db60d01ffe'
VERDICT_BLOB = 'f2c88ab580974e5b1b1d3284655f5cf4728c582f'
VERDICT_SHA = 'dd611da217e694d13ce8b0390926bd89b8d4da378e7c315b2adb0ad443de8854'
RETIRED = {'surface': 1629, 'store_loop': 819200, 'si_guest': 262144,
           'int_ee0': 262144, 'int_isr': 262144, 'int_guest': 51351300}
REGISTRATION_FLAGS = ['-std=c17', '-O3', '-DNDEBUG', '-Wall', '-Wextra', '-Wpedantic', '-Werror']
MODES = ('idle', 'running', 'event-heavy')
BOUNDS = {'running': Fraction('1.10'), 'event-heavy': Fraction('1.60')}
COUNTERS = ('external', 'aid_irq', 'ai_irq', 'dma_events', 'ai_events', 'aiit_rearms')
QUALIFICATION = 'fixtures/ai-bench/qualification.json'
AUDIO_TREE_PATHS = ('src', 'include', 'tools/bench.py', 'tools/bench_advance.c',
                    'tools/bench_verdict.py', 'tools/canonical_cost.py', 'tools/audio_bench.py',
                    'tools/audio_bench_reference.py', 'tools/bench_audio.c', 'tools/ai_reference.py',
                    'tools/probe_ai.py', QUALIFICATION)
MEASURED_AUDIO_UNAVAILABLE = 'measured audio unavailable until a workload and output collector are independently qualified'
SAMPLES = 15
PAIRS = 6
REGISTRATION = 'c7d2d8c87128d6159500e7403c15fe7c2105b242'
SOURCES = ('src', 'include', 'tools/bench.py', 'tools/bench_advance.c', 'tools/bench_verdict.py',
           'fixtures/irq/fixture.elf', 'fixtures/si/fixture.elf', 'fixtures/surface/fixture.elf')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_json(data):
    def object_pairs(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, 'duplicate JSON field: ' + key)
            value[key] = item
        return value
    return json.loads(data, object_pairs_hook=object_pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('invalid JSON number')))


def timestamp(value):
    require(type(value) is str, 'timestamp type')
    try:
        parsed = datetime.datetime.fromisoformat(value)
    except ValueError as error:
        raise ValueError('timestamp format') from error
    require(parsed.tzinfo is not None and parsed.utcoffset() == datetime.timedelta(0), 'timestamp timezone')
    return parsed


def sha(value, length=64):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{%d}' % length, value) is not None


def check_frozen():
    source = ROOT / 'tools/bench_verdict.py'
    blob = subprocess.check_output(['git', '-C', ROOT, 'hash-object', source], text=True).strip()
    require(blob == VERDICT_BLOB and digest(source.read_bytes()) == VERDICT_SHA
            and frozen.BASELINE_REVISION == REVISION, 'frozen judge identity')


def raw_row(row, name):
    require(row['samples'] == SAMPLES and isinstance(row['ns'], list) and len(row['ns']) == SAMPLES
            and all(type(n) is int and n > 0 for n in row['ns']), 'raw sample inventory')
    require(type(row['retired_per_sample']) is int and row['retired_per_sample'] == RETIRED[name],
            'wrong retired work: ' + name)
    require(type(row['min_ns']) is int and row['min_ns'] == min(row['ns']), 'raw minimum: ' + name)


def judge_files(aa, candidates):
    check_frozen()
    require(len(aa) == len(candidates) >= PAIRS, 'short or unpaired sitting')
    sources = set()
    identities = set()
    clocks = set()
    parsed = [[], []]
    for group, paths in enumerate((aa, candidates)):
        for path in paths:
            data = Path(path).read_bytes()
            source = digest(data)
            require(source not in sources, 'duplicate invocation')
            sources.add(source)
            doc = json.loads(data)
            identities.add((doc['host'], doc['compiler'], tuple(doc['flags'])))
            require(type(doc['rounds']) is int and doc['rounds'] == 1 and type(doc['samples_per_round']) is int
                    and doc['samples_per_round'] == SAMPLES, 'invocation size')
            for side in 'AB':
                expected = RETIRED if group and side == 'B' else frozen.LEGACY
                rows = doc['results'][side]
                require({k for k, v in rows.items() if v is not None} == set(expected), 'workload inventory')
                for name in expected:
                    raw_row(rows[name], name)
                    clocks.add(rows[name]['clock'])
            parsed[group].append(frozen.parse(data, str(path)))
    require(len(identities) == len(clocks) == 1, 'different host, compiler, flags or clock')
    decision, details = frozen.judge(*parsed, frozen.frozen())
    run = subprocess.run([sys.executable, '-I', ROOT / 'tools/bench_verdict.py', '--aa', *aa,
                          '--candidate', *candidates], capture_output=True, text=True, check=False)
    require(run.returncode == frozen.EXIT[decision] and not run.stderr
            and run.stdout.splitlines()[-1] == frozen.verdict_line(decision, details), 'frozen CLI disagrees')
    rates = {name: Fraction(*frozen.pooled(parsed[1], 'B', name)) for name in RETIRED}
    spread = max(abs(r - 1) for r in details['noise'].values())
    return {'decision': decision, 'exit': run.returncode, 'stdout': run.stdout,
            'noise': {k: str(v) for k, v in details['noise'].items()}, 'spread': str(spread),
            'candidate_ns_per_retired': {k: str(v) for k, v in rates.items()},
            'int_guest_over_int_ee0': str(rates['int_guest'] / rates['int_ee0'])}


def band(ratio, bound, spread):
    if ratio < bound * (1 - spread):
        return 'pass'
    if ratio > bound * (1 + spread):
        return 'fail'
    return 'inconclusive'


def audio_rows(capture, oracle, links, spread, candidate_revision):
    """Exercise the registered audio evaluator with synthetic data in self_test."""
    require(capture['pair_sources'] == links and len(links) >= PAIRS, 'unrelated sitting')
    binary = capture['binary_sha256']
    require(sha(binary) and sha(candidate_revision, 40) and capture['tree'] == candidate_revision, 'build identity')
    require(oracle['profile'] == capture['profile'] == 'homebrew-audio-1', 'profile')
    require(capture['model'] == oracle['model'] == 'exact-event-tick', 'capture model')
    require(sha(oracle['input_sha256']) and sha(oracle['slice_schedule_sha256']), 'schedule identity')
    for key in ('retired', 'slices'):
        require(type(oracle[key]) is int and oracle[key] > 0, key)
    expected = oracle['modes']
    require(set(expected) == set(MODES), 'missing registered mode')
    for mode in MODES:
        outcomes = expected[mode]
        require(set(outcomes) == set(COUNTERS) | {'pcm_sha256'} and sha(outcomes['pcm_sha256']),
                'missing oracle outcomes')
        require(all(type(outcomes[k]) is int and outcomes[k] >= 0 for k in COUNTERS), 'oracle counts')
        if mode == 'idle':
            require(all(outcomes[k] == 0 for k in COUNTERS if k != 'external'), 'idle audio activity')
        else:
            require(all(outcomes[k] > 0 for k in ('dma_events', 'ai_events', 'aid_irq', 'ai_irq', 'external')),
                    'unexercised audio path')
        if mode == 'event-heavy':
            require(outcomes['aiit_rearms'] > 0, 'missing per-sample re-arm')
    samples = capture['samples']
    require(type(samples) is list and len(samples) == len(links) * SAMPLES * len(MODES),
            'audio sample inventory')
    minima = {}
    for index, row in enumerate(samples):
        sample, mode_index = divmod(index, len(MODES))
        pair, ordinal = divmod(sample, SAMPLES)
        mode = MODES[mode_index]
        require(set(row) == {'pair', 'sample', 'mode', 'binary_sha256', 'tree', 'retired', 'slices',
                             'input_sha256', 'slice_schedule_sha256', *COUNTERS, 'pcm_sha256', 'ns'} and
                type(row['pair']) is int and type(row['sample']) is int and
                (row['pair'], row['sample'], row['mode']) == (pair + 1, ordinal + 1, mode), 'triplet order')
        require(row['binary_sha256'] == binary and row['tree'] == capture['tree'], 'cross-binary sample')
        for key in ('retired', 'slices', 'input_sha256', 'slice_schedule_sha256'):
            require(type(row[key]) is type(oracle[key]) and row[key] == oracle[key], 'audio ' + key)
        for key, value in expected[mode].items():
            require(type(row[key]) is type(value) and row[key] == value, 'audio outcome: ' + key)
        ns = row['ns']
        require(type(ns) is int and ns > 0, 'audio time')
        minima[mode] = min(minima.get(mode, ns), ns)
    results = {}
    for mode, bound in BOUNDS.items():
        ratio = Fraction(minima[mode], minima['idle'])
        results[mode] = {'ratio': str(ratio), 'lower': str(bound * (1 - spread)),
                         'upper': str(bound * (1 + spread)), 'decision': band(ratio, bound, spread)}
    return {'minimum_ns_per_retired': {k: str(Fraction(v, oracle['retired'])) for k, v in minima.items()},
            'ratios': results}


def evaluate(aa, candidates, audio=None, oracle=None, candidate_revision=None):
    # A digest supplied with the capture establishes agreement between files only.
    # A measured verdict needs workload-specific expectations and verified executable and PCM bytes.
    require(audio is None and oracle is None and candidate_revision is None, MEASURED_AUDIO_UNAVAILABLE)
    return {'legacy': judge_files(aa, candidates), 'audio': {mode: 'unmeasured' for mode in BOUNDS}}


def self_test():
    for bound in BOUNDS.values():
        d = Fraction(1, 20)
        low, high = bound * (1 - d), bound * (1 + d)
        require([band(n, bound, d) for n in (low - d, low, bound, high, high + d)] ==
                ['pass', 'inconclusive', 'inconclusive', 'inconclusive', 'fail'], 'noise band endpoints')
        require(band(bound, bound, Fraction(0)) == 'inconclusive', 'zero spread equality')
    def refused(call):
        try:
            call()
        except (ValueError, KeyError, frozen.VerdictError):
            return
        raise ValueError('negative control accepted')

    with tempfile.TemporaryDirectory(prefix='gamecubicle-audio-selftest-') as tmp:
        paths = [[], []]
        for i in range(PAIRS):
            for group in (0, 1):
                results = {}
                for side in 'AB':
                    names = RETIRED if group and side == 'B' else frozen.LEGACY
                    results[side] = {}
                    for w in names:
                        n = RETIRED[w] * 10 + i
                        results[side][w] = {'samples': SAMPLES, 'ns': [n] * SAMPLES, 'min_ns': n,
                                            'clock': 'synthetic', 'retired_per_sample': RETIRED[w]}
                doc = {'trees': {'A': frozen.BASELINE_TREE, 'B': 'working tree' if group else frozen.BASELINE_TREE},
                       'rounds': 1, 'samples_per_round': SAMPLES, 'host': 'synthetic', 'compiler': 'cc',
                       'flags': [], 'results': results}
                path = Path(tmp) / ('%d-%d.json' % (i, group))
                path.write_text(json.dumps(doc))
                paths[group].append(path)
        links = [[digest(path.read_bytes()) for path in pair] for pair in zip(*paths)]
        revision = cost.git(ROOT, 'rev-parse', 'HEAD')
        tree = cost.git(ROOT, 'rev-parse', revision + '^{tree}')
        require(valid_git_identity(revision, tree) and not valid_git_identity(revision, 'a' * 64),
                'Git commit/tree object identity')
        oracle = {'profile': 'homebrew-audio-1', 'model': 'exact-event-tick', 'retired': 10, 'slices': 2,
                  'input_sha256': '1' * 64, 'slice_schedule_sha256': '2' * 64, 'modes': {}}
        capture = {'binary_sha256': '3' * 64, 'tree': revision, 'profile': oracle['profile'],
                   'model': oracle['model'], 'pair_sources': links, 'samples': []}
        for i in range(PAIRS * SAMPLES):
            for j, mode in enumerate(MODES):
                outcomes = {k: j for k in COUNTERS}
                outcomes['pcm_sha256'] = str(j) * 64
                oracle['modes'][mode] = outcomes
                capture['samples'].append(dict(outcomes, **{k: oracle[k] for k in
                    ('retired', 'slices', 'input_sha256', 'slice_schedule_sha256')},
                    binary_sha256=capture['binary_sha256'], tree=revision, pair=i // SAMPLES + 1,
                    sample=i % SAMPLES + 1, mode=mode, ns=(100, 105, 150)[j]))

        oracle_path = Path(tmp) / 'oracle.json'
        oracle_data = json.dumps(oracle).encode()
        oracle_path.write_bytes(oracle_data)
        capture['oracle_sha256'] = digest(oracle_data)
        capture_path = Path(tmp) / 'capture.json'
        capture_path.write_text(json.dumps(capture))

        command = [sys.executable, '-I', Path(__file__).resolve(), '--judge',
                   '--aa', *paths[0], '--candidate', *paths[1]]
        public_legacy = subprocess.run(command, capture_output=True, text=True, check=True)
        result = json.loads(public_legacy.stdout)
        require(result['legacy']['decision'] == 'proceed' and result['audio'] ==
                {mode: 'unmeasured' for mode in BOUNDS}, 'public legacy verdict')
        run = subprocess.run([*command, '--audio', capture_path, '--oracle', oracle_path,
                              '--candidate-revision', revision], capture_output=True, text=True, check=False)
        require(run.returncode == 2 and not run.stdout and
                run.stderr.strip() == 'AUDIO_BENCH_ERROR ' + MEASURED_AUDIO_UNAVAILABLE,
                'public judge accepted unqualified audio')

        def candidate_cli(record_path, evidence_dir):
            return subprocess.run([sys.executable, '-I', Path(__file__).resolve(), '--check-candidate',
                                   '--record', record_path, '--evidence-dir', evidence_dir],
                                  capture_output=True, text=True, check=False)

        absent_record = Path(tmp) / 'missing-candidate.json'
        absent = candidate_cli(absent_record, Path(tmp) / 'missing-evidence')
        require(absent.returncode == 2 and not absent.stdout and
                'offline receipts cannot authenticate timing' in absent.stderr,
                'missing candidate receipt produced a timing verdict')
        corrupt_record = Path(tmp) / 'corrupt-candidate.json'
        corrupt_record.write_text('{"schema":1,"schema":1}')
        corrupt = candidate_cli(corrupt_record, Path(tmp) / 'corrupt-evidence')
        require(corrupt.returncode == 2 and not corrupt.stdout and
                'offline receipts cannot authenticate timing' in corrupt.stderr,
                'corrupt candidate receipt produced a timing verdict')

        spread = Fraction(result['legacy']['spread'])
        judge = lambda: audio_rows(capture, oracle, links, spread, revision)
        result = judge()
        require([result['ratios'][k]['decision'] for k in BOUNDS] == ['pass', 'pass'], 'synthetic audio passes')
        for row in capture['samples']:
            if row['mode'] == 'event-heavy':
                row['ns'] = 170
        result = judge()
        require([result['ratios'][k]['decision'] for k in BOUNDS] == ['pass', 'fail'], 'audio decisions')
        refused(lambda: audio_rows(capture, oracle, links, spread, '5' * 40))
        for key in (*COUNTERS, 'pcm_sha256', 'retired', 'slices', 'slice_schedule_sha256', 'input_sha256',
                    'binary_sha256', 'tree', 'pair', 'sample', 'ns'):
            saved = capture['samples'][1].pop(key)
            refused(judge)
            capture['samples'][1][key] = 'bad'
            refused(judge)
            capture['samples'][1][key] = saved
        capture['samples'].pop()
        refused(judge)

        refused(lambda: evaluate(paths[0][:-1], paths[1]))
        refused(lambda: evaluate([paths[0][0]] * PAIRS, paths[1]))
        from audio_bench_reference import expected_observation, qualification as full_qualification
        timed_qualification = full_qualification()
        timed_mode = 'running'
        timed_oracle = timed_qualification['oracle'][timed_mode]
        timed_pcm = bytes.fromhex(timed_oracle['pcm_hex'])
        timed_observed = expected_observation(timed_mode, timed_qualification, 100)
        timed_json = json.dumps(timed_observed, separators=(',', ':'), allow_nan=False).encode()
        timed_item = {'json_sha256': digest(timed_json), 'pcm_sha256': digest(timed_pcm),
                      'duration_ns': 100, 'wall_elapsed_ns': 200}
        check_timed_sample(timed_item, timed_json, timed_pcm, timed_mode, timed_qualification)
        timed_observed['duration_ns'] = 101
        altered_json = json.dumps(timed_observed, separators=(',', ':'), allow_nan=False).encode()
        timed_item['json_sha256'] = digest(altered_json)
        refused(lambda: check_timed_sample(timed_item, altered_json, timed_pcm,
                                           timed_mode, timed_qualification))
        timed_item['duration_ns'] = 101
        timed_item['wall_elapsed_ns'] = 300
        check_timed_sample(timed_item, altered_json, timed_pcm, timed_mode, timed_qualification)
        coordinated_dir = Path(tmp) / 'coordinated-evidence'
        (coordinated_dir / 'audio').mkdir(parents=True)
        (coordinated_dir / 'audio/sample.json').write_bytes(altered_json)
        (coordinated_dir / 'audio/sample.pcm').write_bytes(timed_pcm)
        coordinated_record = {'schema': 1, 'registration': REGISTRATION, 'status': 'complete',
            'revision': revision, 'tree': cost.git(ROOT, 'rev-parse', revision + '^{tree}'),
            'source_objects': {'src': '0' * 40}, 'qualification_sha256': '1' * 64,
            'binary': {'sha256': '3' * 64}, 'host': platform.system() + ' ' + platform.machine(),
            'nice_priority': 10, 'qualification_controls': [], 'legacy_pairs': [],
            'audio_samples': [{'pair': 1, 'sample': 1, 'mode': timed_mode,
                'json_path': 'audio/sample.json', 'pcm_path': 'audio/sample.pcm',
                'json_sha256': digest(altered_json), 'pcm_sha256': digest(timed_pcm),
                'binary_sha256': '3' * 64, 'tree': revision,
                'started': '2026-12-04T00:00:00.000+00:00',
                'finished': '2026-12-04T00:00:00.001+00:00', 'load1': 0.0,
                'duration_ns': 101, 'wall_elapsed_ns': 300}],
            'result': {'legacy': {'decision': 'proceed'},
                       'audio': {'running': {'ratio': '1/2', 'decision': 'pass'},
                                 'event-heavy': {'ratio': '1/2', 'decision': 'pass'}}}}
        coordinated_path = Path(tmp) / 'coordinated-receipt.json'
        coordinated_path.write_text(json.dumps(coordinated_record))
        coordinated = candidate_cli(coordinated_path, coordinated_dir)
        require(coordinated.returncode == 2 and not coordinated.stdout and
                coordinated.stderr.strip() ==
                'AUDIO_BENCH_ERROR offline receipts cannot authenticate timing; run --collect-candidate for a fresh verdict',
                'coordinated fabricated timing receipt received a verdict')
        for path in paths[0]:
            doc = json.loads(path.read_text())
            row = doc['results']['B']['si_guest']
            row['min_ns'] *= 2
            row['ns'] = [row['min_ns']] * SAMPLES
            path.write_text(json.dumps(doc))
        require(evaluate(*paths)['legacy']['decision'] == 'invalid-noise', 'invalid-noise control')
        doc['results']['B']['si_guest']['retired_per_sample'] += 1
        path.write_text(json.dumps(doc))
        refused(lambda: evaluate(*paths))

    import audio_bench_driver_test
    audio_bench_driver_test.run()
    print('AUDIO_BENCH_SELFTEST_PASS')


def tree_sources(repo, rev):
    return {name: cost.git(repo, 'rev-parse', rev + ':' + name) for name in SOURCES}


def bench_args(group, output):
    side = ['--rev', REVISION] if group == 'aa' else ['--tree', '.']
    return ['nice', '-n', '10', 'python3', '-I', 'tools/bench.py', '--rev', REVISION, *side,
            '--rounds', '1', '--samples', str(SAMPLES), '--json-out', output]


def serialize_doc(doc):
    # bench.py writes this exact JSON encoding. Retain the original file digest and
    # reject extraction or re-encoding that changes any original input to the judge.
    return (json.dumps(doc, indent=1, sort_keys=True) + '\n').encode()


def collect_sitting(repo, work, rev):
    calls = []
    files = {'aa': [], 'candidate': []}
    env = dict(os.environ, TMPDIR=str(work), PYTHONDONTWRITEBYTECODE='1')
    for pair in range(1, PAIRS + 1):
        for group, paths in files.items():
            name = '%02d-%s.json' % (pair, group)
            path = work / name
            started, load = cost.now(), os.getloadavg()[0]
            print('%s pair %d %s (load %.2f)' % (started, pair, group, load), flush=True)
            command = bench_args(group, path)
            subprocess.run(command, cwd=repo, env=env, stdout=subprocess.DEVNULL, check=True)
            data = path.read_bytes()
            doc = json.loads(data)
            require(serialize_doc(doc) == data, 'raw JSON round-trip')
            calls.append({'pair': pair, 'kind': group, 'command': bench_args(group, name), 'commit': rev,
                          'started': started, 'finished': cost.now(), 'load1': load, 'bench_exit': 0,
                          'sha256': digest(data), 'document': doc})
            paths.append(path)
    result = evaluate(files['aa'], files['candidate'])
    return {'calls': calls, 'result': result}


def canonical_digest(value):
    return digest(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())


def evidence_path(directory, relative):
    root = Path(directory).resolve()
    rel = Path(relative)
    require(not rel.is_absolute() and '..' not in rel.parts, 'unsafe evidence path')
    path = root / rel
    require(path.resolve().is_relative_to(root) and not path.is_symlink(), 'evidence path escape')
    return path


def write_evidence(directory, relative, data):
    path = evidence_path(directory, relative)
    require(not path.exists(), 'evidence output already exists: ' + str(relative))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def source_objects(repo, revision):
    return {name: cost.git(repo, 'rev-parse', revision + ':' + name) for name in AUDIO_TREE_PATHS}


def valid_git_identity(revision, tree):
    return sha(revision, 40) and sha(tree, 40)


def candidate_clean(revision):
    head = cost.git(ROOT, 'rev-parse', 'HEAD')
    require(re.fullmatch('[a-f0-9]{40}', revision or '') is not None and revision == head,
            'candidate revision must be the current full commit')
    require(cost.git(ROOT, 'status', '--porcelain') == '', 'candidate checkout is not clean')
    require(cost.git(ROOT, 'rev-parse', '--is-shallow-repository') == 'false',
            'candidate checkout lacks full history')
    require(cost.git(ROOT, 'rev-parse', revision + '^{tree}') == cost.git(ROOT, 'rev-parse', 'HEAD^{tree}'),
            'candidate tree identity')


def audio_oracle(qualification):
    schedule = {key: qualification['schedule'][key] for key in (
        'warmup_retired', 'window_retired', 'slices', 'slice_budget', 'window_start_tick', 'window_end_tick',
        'loop_pc', 'mode_word_address', 'active_mode_instruction_schedule')}
    modes = {}
    for mode in MODES:
        expected = qualification['oracle'][mode]
        modes[mode] = {**expected['counters'], 'pcm_sha256': expected['pcm_sha256']}
    return {'profile': qualification['profile'], 'model': 'exact-event-tick',
            'retired': qualification['schedule']['window_retired'],
            'slices': qualification['schedule']['slices'],
            'input_sha256': qualification['pcm_input_sha256'],
            'slice_schedule_sha256': canonical_digest(schedule), 'modes': modes}


def verify_candidate_base(revision, tree, source_ids, evidence_dir, record):
    require(record['registration'] == REGISTRATION and record['revision'] == revision and
            record['tree'] == tree and source_ids == record['source_objects'], 'candidate registration/tree')
    require(cost.git(ROOT, 'cat-file', '-t', revision) == 'commit' and
            cost.git(ROOT, 'rev-parse', revision + '^{tree}') == tree, 'candidate commit object')
    require(cost.git(ROOT, 'rev-parse', '--is-shallow-repository') == 'false', 'full-history source checkout')
    require(cost.git(ROOT, 'merge-base', '--is-ancestor', revision, 'HEAD') == '',
            'candidate revision is not in the current history')
    for path, object_id in source_ids.items():
        require(cost.git(ROOT, 'rev-parse', 'HEAD:' + path) == object_id,
                'current checkout source differs from measured revision: ' + path)
    relevant = list(source_ids)
    status = subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain', '--', *relevant], text=True)
    require(not status, 'candidate source paths have local modifications')
    q_path = evidence_path(evidence_dir, 'qualification.json')
    q_bytes = q_path.read_bytes()
    require(digest(q_bytes) == record['qualification_sha256'] and
            q_bytes == (ROOT / QUALIFICATION).read_bytes() and
            cost.git(ROOT, 'show', revision + ':' + QUALIFICATION) == q_bytes.decode(),
            'qualification evidence is stale or from another commit')
    qualification = load_json(q_bytes)
    for name, expected_hash in qualification['sources_sha256'].items():
        require(digest((ROOT / name).read_bytes()) == expected_hash, 'qualification source changed: ' + name)
    import audio_bench_reference as reference
    require(reference.check() == qualification, 'independent qualification replay')
    return qualification


def check_timed_sample(item, raw_json, raw_pcm, mode, qualification):
    from audio_bench_reference import check_observation
    require(digest(raw_json) == item['json_sha256'] and digest(raw_pcm) == item['pcm_sha256'],
            'original audio output bytes')
    observed = load_json(raw_json)
    checked = check_observation(observed, raw_pcm, mode, qualification)
    require(type(item['duration_ns']) is int and item['duration_ns'] == checked['duration_ns'],
            'reported duration differs from collector-captured duration')
    require(type(item['wall_elapsed_ns']) is int and item['wall_elapsed_ns'] > 0 and
            checked['duration_ns'] <= item['wall_elapsed_ns'], 'reported duration exceeds process interval')
    require(checked['duration_ns'] > 0, 'timed sample has no duration')
    return observed, checked


def derive_candidate_result(record, evidence_dir, live_capture=None):
    require(type(live_capture) is dict and set(live_capture) == {'legacy_result', 'audio_samples'},
            'timing verdict requires a fresh live collector run')
    require(type(record) is dict and record.get('schema') == 1 and record.get('status') == 'complete',
            'candidate evidence is incomplete')
    exact_fields = {'schema', 'registration', 'status', 'revision', 'tree', 'source_objects',
                    'qualification_sha256', 'binary', 'host', 'nice_priority', 'qualification_controls',
                    'legacy_pairs', 'audio_samples', 'result'}
    require(set(record) == exact_fields, 'candidate record fields')
    revision, tree, source_ids = record['revision'], record['tree'], record['source_objects']
    require(valid_git_identity(revision, tree), 'candidate commit/tree digest')
    require(type(source_ids) is dict and source_ids == source_objects(ROOT, revision), 'source object inventory')
    require(record['host'] == platform.system() + ' ' + platform.machine() and
            type(record['nice_priority']) is int and record['nice_priority'] >= 10,
            'local measurement host/priority')
    qualification = verify_candidate_base(revision, tree, source_ids, evidence_dir, record)
    binary = record['binary']
    require(type(binary) is dict and set(binary) == {'path', 'sha256', 'size', 'compiler', 'flags', 'command'} and
            binary['path'] == 'bench_audio' and sha(binary['sha256']) and type(binary['size']) is int and
            binary['size'] > 0 and binary['flags'] == REGISTRATION_FLAGS and
            type(binary['compiler']) is str and bool(binary['compiler']) and
            type(binary['command']) is list and all(type(value) is str for value in binary['command']) and
            len(binary['command']) >= 6 and binary['command'][0] == shutil.which('cc') and
            binary['command'][1:1 + len(REGISTRATION_FLAGS)] == REGISTRATION_FLAGS and
            binary['command'][1 + len(REGISTRATION_FLAGS)] == '-Iinclude', 'benchmark binary binding')
    compiler_version = subprocess.run([binary['command'][0], '--version'], capture_output=True,
                                      text=True, check=True).stdout.splitlines()
    source_names = sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / 'src').glob('*.c'))
    binary_path = evidence_path(evidence_dir, binary['path'])
    expected_command = [binary['command'][0], *REGISTRATION_FLAGS, '-Iinclude', *source_names,
                        'tools/bench_audio.c', '-o', str(binary_path)]
    require(compiler_version and binary['compiler'] == compiler_version[0] and
            binary['command'] == expected_command,
            'compiler/source command identity')
    binary_bytes = binary_path.read_bytes()
    require(len(binary_bytes) == binary['size'] and digest(binary_bytes) == binary['sha256'],
            'benchmark executable digest')
    from audio_bench_reference import check_observation
    controls = record['qualification_controls']
    require(type(controls) is list and len(controls) == len(MODES), 'untimed qualification triplet')
    for mode, control in zip(MODES, controls):
        require(control['mode'] == mode, 'untimed control order')
        require(set(control) == {'mode', 'json_path', 'pcm_path', 'json_sha256', 'pcm_sha256',
                                 'binary_sha256'} and
                control['json_path'] == 'qualification-controls/' + mode + '.json' and
                control['pcm_path'] == 'qualification-controls/' + mode + '.pcm' and
                control['binary_sha256'] == binary['sha256'] and
                sha(control['json_sha256']) and sha(control['pcm_sha256']), 'untimed control identity')
        doc_bytes = evidence_path(evidence_dir, control['json_path']).read_bytes()
        raw_bytes = evidence_path(evidence_dir, control['pcm_path']).read_bytes()
        require(digest(doc_bytes) == control['json_sha256'] and digest(raw_bytes) == control['pcm_sha256'],
                'untimed control bytes')
        observation = load_json(doc_bytes)
        check_observation(observation, raw_bytes, mode, qualification)
        require(observation['duration_ns'] == 0, 'untimed control identity')

    legacy = record['legacy_pairs']
    require(type(legacy) is list and len(legacy) == PAIRS, 'legacy pair inventory')
    aa, candidates, links = [], [], []
    previous_finished = None
    for index, pair in enumerate(legacy, 1):
        require(set(pair) == {'pair', 'aa', 'candidate'} and type(pair['pair']) is int and pair['pair'] == index,
                'legacy pair order')
        paths = []
        for group in ('aa', 'candidate'):
            item = pair[group]
            expected_name = 'legacy/%02d-%s.json' % (index, group)
            require(set(item) == {'path', 'sha256', 'started', 'finished', 'load1'} and
                    item['path'] == expected_name and sha(item['sha256']),
                    'legacy source identity')
            started, finished = timestamp(item['started']), timestamp(item['finished'])
            require(started <= finished and (previous_finished is None or previous_finished <= started) and
                    type(item['load1']) in (int, float) and math.isfinite(item['load1']) and item['load1'] >= 0,
                    'legacy pair time/load order')
            previous_finished = finished
            raw = evidence_path(evidence_dir, item['path']).read_bytes()
            parsed = load_json(raw)
            require(parsed.get('host') == record['host'] and
                    digest(raw) == item['sha256'] and serialize_doc(parsed) == raw,
                    'original legacy invocation bytes')
            paths.append(evidence_path(evidence_dir, item['path']))
        aa.append(paths[0]); candidates.append(paths[1]); links.append([legacy[index-1]['aa']['sha256'],
                                                                         legacy[index-1]['candidate']['sha256']])
    legacy_result = judge_files(aa, candidates)
    require(live_capture['legacy_result'] == legacy_result, 'legacy result differs from live collector memory')

    samples = record['audio_samples']
    require(type(samples) is list and len(samples) == PAIRS * SAMPLES * len(MODES), 'audio sample inventory')
    require(type(live_capture['audio_samples']) is list and len(live_capture['audio_samples']) == len(samples),
            'live audio observation inventory')
    captured_rows = []
    previous_finished = None
    for index, item in enumerate(samples):
        sample_index, mode_index = divmod(index, len(MODES))
        pair_index, ordinal = divmod(sample_index, SAMPLES)
        pair, sample, mode = pair_index + 1, ordinal + 1, MODES[mode_index]
        expected_prefix = 'audio/%03d-%02d-%s' % (pair, sample, mode)
        require(set(item) == {'pair', 'sample', 'mode', 'json_path', 'pcm_path', 'json_sha256',
                              'pcm_sha256', 'binary_sha256', 'tree', 'started', 'finished', 'load1',
                              'duration_ns', 'wall_elapsed_ns'} and
                type(item['pair']) is int and type(item['sample']) is int and
                (item['pair'], item['sample'], item['mode']) == (pair, sample, mode) and
                item['json_path'] == expected_prefix + '.json' and item['pcm_path'] == expected_prefix + '.pcm',
                'audio sample order')
        require(item['binary_sha256'] == binary['sha256'] and item['tree'] == revision and
                sha(item['json_sha256']) and sha(item['pcm_sha256']), 'sample executable/tree binding')
        started, finished = timestamp(item['started']), timestamp(item['finished'])
        require(started <= finished and
                (previous_finished is None or previous_finished <= started), 'sample time order')
        previous_finished = finished
        require(type(item['load1']) in (float, int) and math.isfinite(item['load1']) and item['load1'] >= 0,
                'sample host load')
        raw_json = evidence_path(evidence_dir, item['json_path']).read_bytes()
        raw_pcm = evidence_path(evidence_dir, item['pcm_path']).read_bytes()
        observed, checked = check_timed_sample(item, raw_json, raw_pcm, mode, qualification)
        captured_rows.append({'pair': pair, 'sample': sample, 'mode': mode, 'binary_sha256': binary['sha256'],
            'tree': revision, 'retired': observed['retired'], 'slices': observed['slices'],
            'input_sha256': qualification['pcm_input_sha256'],
            'slice_schedule_sha256': audio_oracle(qualification)['slice_schedule_sha256'],
            **observed['counters'], 'pcm_sha256': checked['pcm_sha256'], 'ns': checked['duration_ns']})
    require(captured_rows == live_capture['audio_samples'], 'receipt differs from live collector observations')
    oracle = audio_oracle(qualification)
    capture = {'pair_sources': links, 'binary_sha256': binary['sha256'], 'tree': revision,
               'profile': oracle['profile'], 'model': oracle['model'], 'samples': captured_rows}
    audio_result = audio_rows(capture, oracle, links, Fraction(legacy_result['spread']), revision)
    return {'legacy': legacy_result, 'audio': audio_result}


def check_candidate(record_path, evidence_dir):
    raise ValueError('offline receipts cannot authenticate timing; run --collect-candidate for a fresh verdict')


def candidate_exit(result):
    if result['legacy']['exit']:
        return result['legacy']['exit']
    decisions = [result['audio']['ratios'][mode]['decision'] for mode in BOUNDS]
    if 'fail' in decisions:
        return 5
    if 'inconclusive' in decisions:
        return 6
    return 0


def collect_candidate(candidate_revision, record_path, evidence_dir):
    candidate_clean(candidate_revision)
    base_path = ROOT / '.planning/phases/22-gate-cost-and-oracle/22-BASELINE.json'
    check_baseline(json.loads(base_path.read_bytes()))
    guard = subprocess.run([sys.executable, '-I', ROOT / '.planning/phases/22-gate-cost-and-oracle/verify_exit.py',
                            '--guard'], capture_output=True, text=True, check=False)
    require(guard.returncode == 0 and not guard.stderr, 'frozen Phase 22 guard: ' + guard.stdout[-500:])
    nice_priority = cost.low_priority()
    evidence_dir = Path(evidence_dir).resolve()
    record_path = Path(record_path).resolve()
    require(not evidence_dir.exists(), 'evidence directory already exists')
    require(not record_path.exists(), 'candidate record already exists')
    evidence_dir.mkdir(parents=True)
    record_path.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    for key in ('CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH', 'CMAKE_PREFIX_PATH',
                'GameCubicle_DIR', 'GameCubicle_ROOT', 'CMAKE_TOOLCHAIN_FILE', 'CMAKE_GENERATOR'):
        env.pop(key, None)
    with cost.snapshot('audio-candidate', candidate_revision) as (repo, work):
        require(cost.git(repo, 'status', '--porcelain') == '' and
                cost.git(repo, 'rev-parse', 'HEAD') == candidate_revision and
                cost.git(repo, 'rev-parse', '--is-shallow-repository') == 'false',
                'clean full-history candidate snapshot')
        source_ids = source_objects(repo, candidate_revision)
        qualification_run = subprocess.run([sys.executable, '-I', 'tools/audio_bench_reference.py', '--check'],
                                           cwd=repo, env=env, capture_output=True, text=True, check=False)
        require(qualification_run.returncode == 0 and qualification_run.stdout.strip() ==
                'AUDIO_BENCH_QUALIFICATION_PASS' and not qualification_run.stderr,
                'candidate workload qualification: ' + qualification_run.stderr[-500:])
        q_path = repo / QUALIFICATION
        qualification = load_json(q_path.read_bytes())
        for name, expected_hash in qualification['sources_sha256'].items():
            require(digest((repo / name).read_bytes()) == expected_hash, 'snapshot source digest: ' + name)
        q_sha = digest(q_path.read_bytes())
        write_evidence(evidence_dir, 'qualification.json', q_path.read_bytes())
        for mode in MODES:
            write_evidence(evidence_dir, 'guests/' + mode + '.elf',
                           bytes.fromhex(qualification['guest'][mode]['elf_hex']))

        compiler = shutil.which('cc')
        require(compiler is not None, 'C compiler unavailable')
        version = subprocess.run([compiler, '--version'], capture_output=True, text=True, check=True).stdout.splitlines()
        require(version, 'compiler identity unavailable')
        sources = sorted((repo / 'src').glob('*.c'))
        require(sources, 'candidate C sources missing')
        binary_build = evidence_path(evidence_dir, 'bench_audio')
        source_names = [path.relative_to(repo).as_posix() for path in sources]
        command = [compiler, *REGISTRATION_FLAGS, '-Iinclude', *source_names,
                   'tools/bench_audio.c', '-o', str(binary_build)]
        compile_run = subprocess.run(command, cwd=repo, env=env, capture_output=True, text=True, check=False)
        require(compile_run.returncode == 0 and not compile_run.stderr,
                'public benchmark compile: ' + (compile_run.stdout + compile_run.stderr)[-2000:])
        binary_bytes = binary_build.read_bytes()
        binary_sha = digest(binary_bytes)
        record = {'schema': 1, 'registration': REGISTRATION, 'status': 'collecting',
                  'revision': candidate_revision, 'tree': cost.git(repo, 'rev-parse', 'HEAD^{tree}'),
                  'source_objects': source_ids, 'qualification_sha256': q_sha,
                  'binary': {'path': 'bench_audio', 'sha256': binary_sha, 'size': len(binary_bytes),
                             'compiler': version[0], 'flags': REGISTRATION_FLAGS,
                             'command': command},
                  'host': platform.system() + ' ' + platform.machine(), 'nice_priority': nice_priority,
                  'qualification_controls': [], 'legacy_pairs': [], 'audio_samples': [], 'result': None}
        cost.write_record(record_path, record)

        from audio_bench_reference import check_observation
        for mode in MODES:
            guest = evidence_path(evidence_dir, 'guests/' + mode + '.elf')
            raw = evidence_path(evidence_dir, 'qualification-controls/' + mode + '.pcm')
            raw.parent.mkdir(parents=True, exist_ok=True)
            run = subprocess.run([str(evidence_path(evidence_dir, 'bench_audio')), mode, str(guest), str(raw),
                                  '--untimed'], cwd=repo, env=env, capture_output=True, check=False)
            json_path = write_evidence(evidence_dir, 'qualification-controls/' + mode + '.json', run.stdout)
            require(run.returncode == 0 and not run.stderr, 'untimed qualification control: ' + mode)
            observed = load_json(run.stdout)
            checked = check_observation(observed, raw.read_bytes(), mode, qualification)
            require(checked['duration_ns'] == 0, 'untimed control included timed work')
            record['qualification_controls'].append({'mode': mode,
                'json_path': str(json_path.relative_to(evidence_dir)),
                'pcm_path': str(raw.relative_to(evidence_dir)), 'json_sha256': digest(run.stdout),
                'pcm_sha256': digest(raw.read_bytes()), 'binary_sha256': binary_sha})
        cost.write_record(record_path, record)

        # Keep each original legacy A/A and A/candidate document; the frozen judge is replayed
        # from these files, never from a narrated summary.
        legacy_files = {'aa': [], 'candidate': []}
        for pair_no in range(1, PAIRS + 1):
            pair_record = {'pair': pair_no}
            for group in ('aa', 'candidate'):
                filename = '%02d-%s.json' % (pair_no, group)
                temporary = work / filename
                command_args = bench_args(group, temporary)
                started, load = cost.now(), os.getloadavg()[0]
                run = subprocess.run(command_args, cwd=repo, env=env, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.PIPE, check=False)
                finished = cost.now()
                require(run.returncode == 0 and not run.stderr,
                        'legacy ' + group + ' invocation failed: ' + run.stderr.decode(errors='replace')[-500:])
                original = temporary.read_bytes()
                doc = json.loads(original)
                require(serialize_doc(doc) == original, 'legacy original JSON encoding')
                destination = 'legacy/' + filename
                write_evidence(evidence_dir, destination, original)
                legacy_files[group].append(temporary)
                pair_record[group] = {'path': destination, 'sha256': digest(original),
                                       'started': started, 'finished': finished, 'load1': load}
            record['legacy_pairs'].append(pair_record)
            cost.write_record(record_path, record)

        legacy_result = judge_files(legacy_files['aa'], legacy_files['candidate'])
        if legacy_result['exit']:
            result = {'legacy': legacy_result, 'audio': {mode: 'unmeasured' for mode in BOUNDS}}
            record['status'] = 'legacy-stopped'
            record['result'] = result
            cost.write_record(record_path, record)
            print(json.dumps(result, indent=2, sort_keys=True))
            return legacy_result['exit']

        run_serial = 0
        live_audio_samples = []
        for pair_no in range(1, PAIRS + 1):
            links = record['legacy_pairs'][pair_no - 1]
            for sample_no in range(1, SAMPLES + 1):
                for mode in MODES:
                    run_serial += 1
                    prefix = 'audio/%03d-%02d-%s' % (pair_no, sample_no, mode)
                    guest = evidence_path(evidence_dir, 'guests/' + mode + '.elf')
                    raw_path = prefix + '.pcm'
                    json_rel = prefix + '.json'
                    started, load = cost.now(), os.getloadavg()[0]
                    evidence_path(evidence_dir, raw_path).parent.mkdir(parents=True, exist_ok=True)
                    window_started = time.monotonic_ns()
                    process = subprocess.run(['nice', '-n', '10', str(evidence_path(evidence_dir, 'bench_audio')),
                                              mode, str(guest), str(evidence_path(evidence_dir, raw_path))],
                                             cwd=repo, env=env, capture_output=True, check=False)
                    wall_elapsed_ns = time.monotonic_ns() - window_started
                    finished = cost.now()
                    json_file = write_evidence(evidence_dir, json_rel, process.stdout)
                    require(process.returncode == 0 and not process.stderr,
                            'timed audio sample failed at %d: %s' %
                            (run_serial, process.stderr.decode(errors='replace')[-500:]))
                    observed = load_json(process.stdout)
                    raw_bytes = evidence_path(evidence_dir, raw_path).read_bytes()
                    sample_record = {'pair': pair_no, 'sample': sample_no, 'mode': mode,
                        'json_path': str(json_file.relative_to(evidence_dir)), 'pcm_path': raw_path,
                        'json_sha256': digest(process.stdout), 'pcm_sha256': digest(raw_bytes),
                        'binary_sha256': binary_sha, 'tree': candidate_revision,
                        'started': started, 'finished': finished, 'load1': load,
                        'duration_ns': observed['duration_ns'], 'wall_elapsed_ns': wall_elapsed_ns}
                    check_timed_sample(sample_record, process.stdout, raw_bytes, mode, qualification)
                    record['audio_samples'].append(sample_record)
                    live_audio_samples.append({'pair': pair_no, 'sample': sample_no, 'mode': mode,
                        'binary_sha256': binary_sha, 'tree': candidate_revision,
                        'retired': observed['retired'], 'slices': observed['slices'],
                        'input_sha256': qualification['pcm_input_sha256'],
                        'slice_schedule_sha256': audio_oracle(qualification)['slice_schedule_sha256'],
                        **observed['counters'], 'pcm_sha256': digest(raw_bytes),
                        'ns': observed['duration_ns']})
                    cost.write_record(record_path, record)
        record['status'] = 'complete'
        result = derive_candidate_result({**record, 'result': None}, evidence_dir,
                                        {'legacy_result': legacy_result, 'audio_samples': live_audio_samples})
        record['result'] = result
        cost.write_record(record_path, record)
        print(json.dumps(result, indent=2, sort_keys=True))
        return candidate_exit(result)


def check_baseline(record, allow_incomplete=False):
    check_frozen()
    require(record['schema'] == 1 and record['revision'] == REVISION and
            record['verdict_blob'] == VERDICT_BLOB and record['verdict_sha256'] == VERDICT_SHA and
            record['registration'] == REGISTRATION, 'registration identity')
    rev = record['commit']
    require(rev == REGISTRATION and record['tree'] == cost.git(ROOT, 'rev-parse', rev + '^{tree}') and
            record['sources'] == tree_sources(ROOT, rev) == tree_sources(ROOT, REGISTRATION), 'measured source tree')
    require(record['cost']['commit'] == rev and record['cost']['decisions'] == cost.verify(record['cost']),
            'canonical decisions or commit mismatch')
    require(record['int_guest_guard'] == {'external': 19, 'decrementer': 0, 'retired': RETIRED['int_guest'],
                                         'timed_samples': 15, 'untimed_warmups': 1}, 'int_guest guard')
    previous = record['cost']['observations'][-1]['finished']
    decisions = []
    seen = set()
    for sitting in record['sittings']:
        require(not decisions or decisions[-1] == 'invalid-noise', 'repeat of a valid sitting')
        with tempfile.TemporaryDirectory(prefix='gamecubicle-recheck-sitting-') as tmp:
            files = {'aa': [], 'candidate': []}
            calls = sitting['calls']
            require(len(calls) >= PAIRS * 2 and len(calls) % 2 == 0, 'sitting inventory')
            for i, call in enumerate(calls):
                pair = i // 2 + 1
                group = ('aa', 'candidate')[i % 2]
                name = '%02d-%s.json' % (pair, group)
                require(call['pair'] == pair and call['kind'] == group and call['command'] == bench_args(group, name)
                        and call['commit'] == rev and type(call['bench_exit']) is int and call['bench_exit'] == 0,
                        'invocation identity or functional checks')
                require(call['started'] >= previous and call['finished'] >= call['started'] and call['load1'] >= 0,
                        'invocation order or load')
                previous = call['finished']
                doc = call['document']
                require(doc['host'] == record['cost']['platform'] + ' ' + record['cost']['architecture']
                        and doc['flags'] == REGISTRATION_FLAGS, 'benchmark host or flags mismatch')
                raw = serialize_doc(doc)
                require(digest(raw) == call['sha256'] and call['sha256'] not in seen, 'invocation file identity')
                seen.add(call['sha256'])
                path = Path(tmp) / name
                path.write_bytes(raw)
                files[group].append(path)
            result = evaluate(files['aa'], files['candidate'])
            require(result == sitting['result'], 'record differs from recomputed decision')
            decisions.append(result['legacy']['decision'])
    if not allow_incomplete:
        require(decisions and decisions[-1] != 'invalid-noise', 'valid sitting missing')
    return decisions


def collect_baseline(path):
    cost.low_priority()
    if path.exists():
        record = json.loads(path.read_bytes())
        decisions = check_baseline(record, allow_incomplete=True)
        require(not decisions or decisions[-1] == 'invalid-noise', 'completed baseline already exists')
        rev = record['commit']
    else:
        rev = REGISTRATION
        with tempfile.TemporaryDirectory(prefix='gamecubicle-baseline-cost-') as tmp:
            receipt = Path(tmp) / 'cost.json'
            subprocess.run([sys.executable, '-I', ROOT / 'tools/canonical_cost.py', '--collect',
                            '--record', receipt, '--revision', rev], check=True, env=dict(os.environ, TMPDIR=tmp))
            canonical = json.loads(receipt.read_bytes())
        record = {'schema': 1, 'registration': REGISTRATION, 'revision': REVISION, 'verdict_blob': VERDICT_BLOB,
                  'verdict_sha256': VERDICT_SHA, 'commit': rev, 'tree': cost.git(ROOT, 'rev-parse', rev + '^{tree}'),
                  'sources': tree_sources(ROOT, rev), 'cost': canonical, 'sittings': [],
                  'int_guest_guard': {'external': 19, 'decrementer': 0, 'retired': RETIRED['int_guest'],
                                      'timed_samples': 15, 'untimed_warmups': 1}}
        check_baseline(record, allow_incomplete=True)
        cost.write_record(path, record)
    with cost.snapshot('legacy-sitting', rev) as (repo, work):
        sitting = collect_sitting(repo, work, rev)
        record['sittings'].append(sitting)
        check_baseline(record, allow_incomplete=True)
        cost.write_record(path, record)
    print(sitting['result']['legacy']['stdout'], end='')
    return sitting['result']['legacy']['exit']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--self-test', action='store_true')
    modes.add_argument('--judge', action='store_true')
    modes.add_argument('--collect-baseline', action='store_true')
    modes.add_argument('--check-baseline', type=Path)
    modes.add_argument('--collect-candidate', action='store_true')
    modes.add_argument('--check-candidate', action='store_true',
                       help='refuse standalone timing verdicts from editable receipts')
    parser.add_argument('--record', type=Path)
    parser.add_argument('--evidence-dir', type=Path)
    parser.add_argument('--candidate-revision')
    parser.add_argument('--aa', nargs='+', type=Path)
    parser.add_argument('--candidate', nargs='+', type=Path)
    parser.add_argument('--audio', type=Path, help=MEASURED_AUDIO_UNAVAILABLE)
    parser.add_argument('--oracle', type=Path, help=MEASURED_AUDIO_UNAVAILABLE)
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.collect_baseline:
        require(args.record is not None, '--record required')
        return collect_baseline(args.record)
    if args.collect_candidate:
        require(args.record is not None and args.evidence_dir is not None and args.candidate_revision,
                '--record, --evidence-dir and --candidate-revision required')
        return collect_candidate(args.candidate_revision, args.record, args.evidence_dir)
    if args.check_candidate:
        require(args.record is not None and args.evidence_dir is not None,
                '--record and --evidence-dir required')
        return check_candidate(args.record, args.evidence_dir)
    if args.check_baseline:
        decisions = check_baseline(json.loads(args.check_baseline.read_bytes()))
        print('BASELINE_EVIDENCE_VERIFIED legacy=%s audio=unmeasured' % ','.join(decisions))
        return 0
    require(args.aa and args.candidate, 'both invocation lists required')
    result = evaluate(args.aa, args.candidate, args.audio, args.oracle, args.candidate_revision)
    print(json.dumps(result, indent=2))
    return result['legacy']['exit']


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, frozen.VerdictError) as error:
        sys.exit(print('AUDIO_BENCH_ERROR', error, file=sys.stderr) or 2)
