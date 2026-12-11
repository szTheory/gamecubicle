#!/usr/bin/env python3
"""Evaluate the registered performance sitting. See the Phase 22 benchmark registration."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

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
    """Oracle is separately supplied by the caller; observations cannot supply their own expectations."""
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
    require(len(samples) == len(links) * SAMPLES * len(MODES), 'audio sample inventory')
    minima = {}
    for index, row in enumerate(samples):
        sample, mode_index = divmod(index, len(MODES))
        pair, ordinal = divmod(sample, SAMPLES)
        mode = MODES[mode_index]
        require((row['pair'], row['sample'], row['mode']) == (pair + 1, ordinal + 1, mode), 'triplet order')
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
    legacy = judge_files(aa, candidates)
    result = {'legacy': legacy, 'audio': {mode: 'unmeasured' for mode in BOUNDS}}
    require((audio is None) == (oracle is None), 'audio and independent oracle required together')
    if audio is not None:
        capture = json.loads(audio.read_bytes())
        require(capture['oracle_sha256'] == digest(oracle.read_bytes()), 'independent oracle identity')
        links = [[digest(Path(path).read_bytes()) for path in pair] for pair in zip(aa, candidates)]
        revision = candidate_revision or cost.git(ROOT, 'rev-parse', 'HEAD')
        require(sha(revision, 40) and cost.git(ROOT, 'rev-parse', revision + '^{commit}') == revision,
                'expected measured candidate commit')
        judged = audio_rows(capture, json.loads(oracle.read_bytes()), links, Fraction(legacy['spread']), revision)
        result['audio'] = ('invalid-noise' if legacy['decision'] == 'invalid-noise' else judged)
    return result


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
        result = evaluate(*paths)
        require(result['legacy']['decision'] == 'proceed' and result['audio']['running'] == 'unmeasured',
                'synthetic verdict')
        refused(lambda: evaluate(paths[0][:-1], paths[1]))
        refused(lambda: evaluate([paths[0][0]] * PAIRS, paths[1]))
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

    links = [[digest(('aa%d' % i).encode()), digest(('c%d' % i).encode())] for i in range(PAIRS)]
    oracle = {'profile': 'homebrew-audio-1', 'model': 'exact-event-tick', 'retired': 10, 'slices': 2,
              'input_sha256': '1' * 64, 'slice_schedule_sha256': '2' * 64, 'modes': {}}
    capture = {'binary_sha256': '3' * 64, 'tree': '4' * 40, 'profile': oracle['profile'],
               'model': oracle['model'], 'pair_sources': links, 'samples': []}
    for i in range(PAIRS * SAMPLES):
        for j, mode in enumerate(MODES):
            outcomes = {k: j for k in COUNTERS}
            outcomes['pcm_sha256'] = str(j) * 64
            oracle['modes'][mode] = outcomes
            capture['samples'].append(dict(outcomes, **{k: oracle[k] for k in
                ('retired', 'slices', 'input_sha256', 'slice_schedule_sha256')},
                binary_sha256=capture['binary_sha256'], tree=capture['tree'], pair=i // SAMPLES + 1,
                sample=i % SAMPLES + 1, mode=mode, ns=(100, 105, 170)[j]))
    judge = lambda: audio_rows(capture, oracle, links, Fraction(0), '4' * 40)
    result = judge()
    require([result['ratios'][k]['decision'] for k in BOUNDS] == ['pass', 'fail'], 'audio decisions')
    refused(lambda: audio_rows(capture, oracle, links, Fraction(0), '5' * 40))
    for key in (*COUNTERS, 'pcm_sha256', 'retired', 'slices', 'slice_schedule_sha256', 'input_sha256',
                'binary_sha256', 'tree', 'pair', 'sample', 'ns'):
        saved = capture['samples'][1].pop(key)
        refused(judge)
        capture['samples'][1][key] = 'bad'
        refused(judge)
        capture['samples'][1][key] = saved
    capture['samples'].pop()
    refused(judge)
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
    parser.add_argument('--record', type=Path)
    parser.add_argument('--aa', nargs='+', type=Path)
    parser.add_argument('--candidate', nargs='+', type=Path)
    parser.add_argument('--audio', type=Path)
    parser.add_argument('--oracle', type=Path)
    parser.add_argument('--candidate-revision', help='measured full candidate commit for an audio replay (default HEAD)')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.collect_baseline:
        require(args.record is not None, '--record required')
        return collect_baseline(args.record)
    if args.check_baseline:
        decisions = check_baseline(json.loads(args.check_baseline.read_bytes()))
        print('BASELINE_EVIDENCE_VERIFIED legacy=%s audio=unmeasured' % ','.join(decisions))
        return 0
    require(args.aa and args.candidate, 'both invocation lists required')
    result = evaluate(args.aa, args.candidate, args.audio, args.oracle, args.candidate_revision)
    print(json.dumps(result, indent=2))
    if result['legacy']['exit']:
        return result['legacy']['exit']
    if args.audio:
        outcomes = [v['decision'] for v in result['audio']['ratios'].values()]
        if 'fail' in outcomes:
            return 5
        if 'inconclusive' in outcomes:
            return 6
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, frozen.VerdictError) as error:
        sys.exit(print('AUDIO_BENCH_ERROR', error, file=sys.stderr) or 2)
