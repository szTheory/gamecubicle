#!/usr/bin/env python3
"""Pre-FPU baseline verdict over pooled tools/bench.py invocation files.

Usage: python3 -I tools/fpu_bench_verdict.py --aa FILE... --candidate FILE...
       python3 -I tools/fpu_bench_verdict.py --check-bounds
       python3 -I tools/fpu_bench_verdict.py --self-test

--aa takes at least six A/A files (tools/bench.py --rev R --rev R --rounds 1 --samples 15
--json-out F) and --candidate at least six candidate files (--rev R --tree . likewise), where R is
the frozen Phase 48 baseline revision. Minima are pooled per side and workload. The A/A ratios are
judged first, then candidate over baseline for each gating workload. int_guest and fpu_guest are
shown and not judged. An A/A ratio is noise in either direction, so it must lie from 1/noise to
noise. All files are distinct invocations with one host, compiler, flag list and baseline work
count. The last line is BENCH_VERDICT decision=NAME.

--check-bounds compares fixtures/fpu-oracle/bounds.json with the module constants and prints
FPU_BOUNDS_PASS fields=9 only when every judged field agrees; each differing field is named.

Exit status:
  0  proceed          every ratio is within its bound at a valid noise level
  1  stop-regression  a candidate ratio is above its bound
  4  invalid-noise    an A/A ratio is outside the noise bound: no verdict is taken
  2  refused input    (BENCH_VERDICT_ERROR on stderr)

Standard library only. The constants below equal fixtures/fpu-oracle/bounds.json and are never
edited after seeing numbers. tools/bench_verdict.py and tools/cpu_bench_verdict.py are reused
read-only (the parser and pooler only); this file never imports the CPU verdict tool.
"""
import argparse
import json
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_verdict  # read-only reuse of the file parser and pooling
from bench_verdict import VerdictError, parse, pooled

ROOT = Path(__file__).resolve().parents[1]
BOUNDS_FILE = ROOT / 'fixtures/fpu-oracle/bounds.json'
SCHEMA = 'gamecubicle.fpu-bounds.v1'
BASELINE_REVISION = 'de0d10ce0669521cf7f217d60b8857ff1567df2c'
BASELINE_TREE = 'rev ' + BASELINE_REVISION[:12]  # the form tools/bench.py writes into trees
CANDIDATE_TREE = 'working tree'
RATIOS = {
    'surface': Fraction('1.15'),
    'store_loop': Fraction('1.20'),
    'si_guest': Fraction('1.15'),
    'int_ee0': Fraction('1.15'),
    'int_isr': Fraction('1.15'),
}
GATING = tuple(RATIOS)
NON_GATING = ('int_guest', 'fpu_guest')
NOISE_BOUND = Fraction('1.10')
MIN_FILES = 6
MIN_SAMPLES = 15
CASE_COUNTS = {
    'fpu_api_admit': 1400,
    'fpu_api_refuse': 300,
    'fpu_sweep': 4800,
    'fpu_fuzz': 4096,
}
# Measured from the throwaway Phase 48 prototype before the judged run: the ceiling of three
# timed runs plus the observed spread, at least one whole second. The last entry is the
# verdict tool's own self-test. The two model entries were measured on this host after the
# vector set and mutants existed; model-baseline.md records their min/max/bound.
RUNTIME_SECONDS = {
    'fpu_oracle_check_inventory': 1,
    'fpu_oracle_check_encodings': 1,
    'fpu_oracle_check_ledger': 1,
    'fpu_oracle_check_recipe': 1,
    'fpu_oracle_check_upstream': 1,
    'fpu_oracle_check_spike': 1,
    'fpu_oracle_check_public': 1,
    'fpu_oracle_check_self_test': 5,
    'fpu_bench_verdict_self_test': 1,
    'fpu_reference_check': 1,
    'fpu_reference_self_test': 1,
}
# Projections from the same per-case prototype: 1700 fpu_api cases at 4.900 ms each, a
# fourfold sanitizer factor, and a CTest timeout above 4800 cases at the same cost and factor.
PROJECTED_SECONDS = {
    'fpu_api_normal': 9,
    'fpu_api_sanitizer': 36,
    'fpu_ctest_timeout': 120,
}
# The nine judged fields; --check-bounds reports this count only when every one agrees.
JUDGED_FIELDS = ('baseline_revision', 'ratios', 'noise', 'min_files', 'min_samples',
                 'non_gating', 'case_counts', 'runtime_seconds', 'projected_seconds')
EXIT = {'proceed': 0, 'stop-regression': 1, 'invalid-noise': 4}


def refuse(reason):
    raise VerdictError(reason)


def frozen():
    return {'BASELINE_TREE': BASELINE_TREE, 'NOISE_BOUND': NOISE_BOUND, **RATIOS}


def read_document(text, name):
    try:
        doc = parse(text, name)
        raw = json.loads(text)
        host, compiler, flags = (raw.get(key) for key in ('host', 'compiler', 'flags'))
        if not (type(host) is str and host and type(compiler) is str and compiler and
                type(flags) is list and all(type(flag) is str for flag in flags)):
            refuse('%s: host, compiler or flags is missing' % name)
        doc['toolchain'] = (host, compiler, tuple(flags))
        return doc
    except VerdictError:
        raise
    except Exception as error:  # malformed structure of any kind
        refuse('%s: malformed (%s)' % (name, error))


def load(path):
    try:
        text = Path(path).read_text()
    except (OSError, UnicodeError) as error:
        refuse('%s: %s' % (path, error))
    return read_document(text, str(path))


def check_set(docs, label, k, candidate):
    if len(docs) < MIN_FILES:
        refuse('%s needs at least %d files, got %d' % (label, MIN_FILES, len(docs)))
    for doc in docs:
        trees = doc['trees']
        if trees['A'] != k['BASELINE_TREE']:
            refuse('%s: side A is %r, not the frozen baseline %r' % (doc['name'], trees['A'], k['BASELINE_TREE']))
        if candidate and trees['B'] != CANDIDATE_TREE:
            refuse('%s: side B is %r, not %r' % (doc['name'], trees['B'], CANDIDATE_TREE))
        if not candidate and trees['B'] != trees['A']:
            refuse('%s: an A/A file must have B equal to A' % doc['name'])
        for side in 'AB':
            for workload in GATING:
                if (side, workload) not in doc['rows']:
                    refuse('%s: workload %s on side %s is missing' % (doc['name'], workload, side))
    for workload in GATING:
        if pooled(docs, 'A', workload)[1] != pooled(docs, 'B', workload)[1]:
            refuse('%s: retired_per_sample differs between side A and side B for %s' % (label, workload))


def check_comparable(aa, cand):
    """One sitting: twelve different invocations of one toolchain doing the same baseline work."""
    seen = {}
    for doc in aa + cand:
        measured = (doc['trees']['A'], doc['trees']['B'], tuple(sorted(doc['rows'].items())))
        if measured in seen:
            refuse('%s: the same invocation is given twice (also %s)' % (doc['name'], seen[measured]))
        seen[measured] = doc['name']
        if doc['toolchain'] != aa[0]['toolchain']:
            refuse('%s: host, compiler or flags differ from %s' % (doc['name'], aa[0]['name']))
    for workload in GATING:
        pooled(aa + cand, 'A', workload)  # refuses a baseline work count that differs between sets


def judge(aa, cand, k):
    """Returns (decision, noise, ratio). Raises VerdictError on refused input."""
    check_set(aa, '--aa', k, False)
    check_set(cand, '--candidate', k, True)
    check_comparable(aa, cand)

    def over_a(docs, workload):
        return Fraction(pooled(docs, 'B', workload)[0], pooled(docs, 'A', workload)[0])

    noise = {w: over_a(aa, w) for w in GATING}
    ratio = {w: over_a(cand, w) for w in GATING}
    if not all(max(v, 1 / v) <= k['NOISE_BOUND'] for v in noise.values()):
        return 'invalid-noise', noise, ratio
    if not all(ratio[w] <= k[w] for w in GATING):
        return 'stop-regression', noise, ratio
    return 'proceed', noise, ratio


def informational(docs, workload):
    """B over A of the smallest minima for a non-gating row, or n/a. Never refuses."""
    if not all(('A', workload) in d['rows'] and ('B', workload) in d['rows'] for d in docs):
        return 'n/a'
    low = {side: min(d['rows'][(side, workload)][0] for d in docs) for side in 'AB'}
    return '%.3f' % (low['B'] / low['A'])


def report_lines(decision, noise, ratio, aa, cand):
    lines = ['%-10s A/A %.3f (noise bound %.2f)  B/A %.3f (bound %.2f)'
             % (w, noise[w], NOISE_BOUND, ratio[w], RATIOS[w]) for w in GATING]
    lines += ['%-10s A/A %s  B/A %s  (non-gating)' % (w, informational(aa, w), informational(cand, w))
              for w in NON_GATING]
    return lines + ['BENCH_VERDICT decision=%s' % decision]


# ---------------------------------------------------------------- self-test

SYNTH_BASE = 100000
SYNTH_RETIRED = 4096


def synth(trees, b_over_a=None, count=6, drop=None, retired=None, extra=None, samples=15,
          toolchain=None):
    """count documents; the pooled minima are those of file 0, B being A times b_over_a[workload]."""
    b_over_a = b_over_a or {}
    docs = []
    for index in range(count):
        results = {}
        for side in 'AB':
            rows = {}
            for workload in GATING:
                value = SYNTH_BASE
                if side == 'B':
                    scaled = SYNTH_BASE * b_over_a.get(workload, Fraction(1))
                    value = -(-scaled.numerator // scaled.denominator)  # round up
                work = (retired or {}).get((side, workload), SYNTH_RETIRED)
                if drop != (side, workload):
                    rows[workload] = {'min_ns': value + 7 * index, 'retired_per_sample': work}
            for workload, values in (extra or {}).items():
                rows[workload] = {'min_ns': values[side], 'retired_per_sample': SYNTH_RETIRED}
            results[side] = rows
        docs.append(read_document(json.dumps({'trees': trees, 'rounds': 1, 'samples_per_round': samples,
                                              'results': results,
                                              **{'host': 'synthetic', 'compiler': 'synthetic',
                                                 'flags': ['-O3'], **(toolchain or {})}}),
                                  'synthetic-%d' % index))
    return docs


def aa_docs(noise=None, tree=BASELINE_TREE, b_tree=None, **kw):
    return synth({'A': tree, 'B': b_tree or tree}, noise, **kw)


def cand_docs(ratios=None, tree=BASELINE_TREE, b_tree=CANDIDATE_TREE, **kw):
    return synth({'A': tree, 'B': b_tree}, ratios, **kw)


def boundary_suite(k):
    """Every bound exactly at and just over, judged under the constants k. Returns (name, ok) pairs."""
    just_over = Fraction('1.0001')
    results = []
    for workload in GATING:
        # Inputs come from the frozen constants, not from k, so that a mutated k is noticed.
        bound = RATIOS[workload]
        results.append((workload + ' at its bound',
                        judge(aa_docs(), cand_docs({workload: bound}), k)[0] == 'proceed'))
        results.append((workload + ' over its bound',
                        judge(aa_docs(), cand_docs({workload: bound * just_over}), k)[0] == 'stop-regression'))
        results.append((workload + ' noise at its bound',
                        judge(aa_docs({workload: NOISE_BOUND}), cand_docs(), k)[0] == 'proceed'))
        results.append((workload + ' noise over its bound',
                        judge(aa_docs({workload: NOISE_BOUND * just_over}), cand_docs(), k)[0] == 'invalid-noise'))
        results.append((workload + ' noise at its lower bound',
                        judge(aa_docs({workload: 1 / NOISE_BOUND}), cand_docs(), k)[0] == 'proceed'))
        results.append((workload + ' noise under its lower bound',
                        judge(aa_docs({workload: 1 / (NOISE_BOUND * just_over)}), cand_docs(), k)[0]
                        == 'invalid-noise'))
    return results


def strict_json(text):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError('duplicate JSON key ' + key)
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=pairs)


def synthetic_bounds():
    """The bounds document the constants describe; the self-test writes it to a temporary directory."""
    return {
        'schema': SCHEMA,
        'baseline_revision': BASELINE_REVISION,
        'ratios': {w: str(RATIOS[w]) for w in RATIOS},
        'noise': str(NOISE_BOUND),
        'min_files': MIN_FILES,
        'min_samples': MIN_SAMPLES,
        'non_gating': list(NON_GATING),
        'case_counts': dict(CASE_COUNTS),
        'runtime_seconds': dict(RUNTIME_SECONDS),
        'projected_seconds': dict(PROJECTED_SECONDS),
        'note': 'Synthetic bounds for the self-test; the committed file is fixtures/fpu-oracle/bounds.json.',
    }


def bounds_number(field, value):
    """A judged numeric value as a Fraction; a malformed value is a named refusal, never a traceback."""
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError):
        refuse('bounds.json: %s is not a number (%r)' % (field, value))


def bounds_differences(bounds):
    """Names of the judged fields of bounds.json that do not equal the frozen constants.

    The schema and a non-empty note are shape requirements and are named too, but they are not
    counted among the nine judged fields.
    """
    if type(bounds) is not dict:
        refuse('bounds.json: top level is not an object')
    expected = {
        'baseline_revision': BASELINE_REVISION,
        'ratios': RATIOS,
        'noise': NOISE_BOUND,
        'min_files': MIN_FILES,
        'min_samples': MIN_SAMPLES,
        'non_gating': list(NON_GATING),
        'case_counts': CASE_COUNTS,
        'runtime_seconds': RUNTIME_SECONDS,
        'projected_seconds': PROJECTED_SECONDS,
    }
    found = dict(bounds)
    note = found.pop('note', None)
    schema = found.pop('schema', None)
    if type(found.get('ratios')) is dict:
        found['ratios'] = {w: bounds_number('ratios.' + w, v)
                           for w, v in found['ratios'].items() if type(v) is str}
    if type(found.get('noise')) is str:
        found['noise'] = bounds_number('noise', found['noise'])
    differences = sorted(set(found) ^ set(expected))
    differences += sorted(key for key in set(found) & set(expected) if found[key] != expected[key])
    if schema != SCHEMA:
        differences.append('schema')
    if type(note) is not str or not note:
        differences.append('note')
    return differences


def judged_mutations(bounds):
    """One mutated copy per judged field, each differing in exactly that field."""
    return {
        'baseline_revision': dict(bounds, baseline_revision='0' * 40),
        'ratios': dict(bounds, ratios=dict(bounds['ratios'], surface='1.16')),
        'noise': dict(bounds, noise='1.11'),
        'min_files': dict(bounds, min_files=MIN_FILES - 1),
        'min_samples': dict(bounds, min_samples=MIN_SAMPLES - 1),
        'non_gating': dict(bounds, non_gating=list(NON_GATING)[:1]),
        'case_counts': dict(bounds, case_counts=dict(CASE_COUNTS, fpu_fuzz=CASE_COUNTS['fpu_fuzz'] + 1)),
        'runtime_seconds': dict(bounds, runtime_seconds={'synthetic': 1}),
        'projected_seconds': dict(bounds, projected_seconds={'synthetic': 1}),
    }


def self_test():
    cases = 0
    k = frozen()

    def require(condition, message):
        nonlocal cases
        if not condition:
            print('FPU_BENCH_VERDICT_SELFTEST_FAIL %s' % message, file=sys.stderr)
            raise SystemExit(1)
        cases += 1

    def refused(call, needle):
        try:
            call()
        except VerdictError as error:
            return needle in str(error)
        return False

    for name, ok in boundary_suite(k):
        require(ok, 'boundary case failed: ' + name)

    # Each constant scaled down and up is noticed by the boundary suite.
    for name in ('NOISE_BOUND',) + GATING:
        for factor in (Fraction('0.99'), Fraction('1.01')):
            mutant = dict(k)
            mutant[name] = k[name] * factor
            require(not all(ok for _, ok in boundary_suite(mutant)), 'mutant of %s x %s escaped' % (name, factor))

    aa, cand = aa_docs(), cand_docs()
    require(EXIT == {'proceed': 0, 'stop-regression': 1, 'invalid-noise': 4}, 'exit table')
    decision, noise, ratio = judge(aa, cand, k)
    lines = report_lines(decision, noise, ratio, aa, cand)
    require(lines[-1] == 'BENCH_VERDICT decision=proceed' and
            len(lines) == len(GATING) + len(NON_GATING) + 1, 'report shape')
    require(judge(aa_docs({'surface': Fraction(2)}), cand_docs({'surface': Fraction(2)}), k)[0] == 'invalid-noise',
            'noise did not take precedence over a regression')
    slow = cand_docs(extra={'int_guest': {'A': 100, 'B': 900}})
    require(judge(aa, slow, k)[0] == 'proceed', 'int_guest was judged')
    fp_slow = cand_docs(extra={'fpu_guest': {'A': 100, 'B': 900}})
    require(judge(aa, fp_slow, k)[0] == 'proceed', 'fpu_guest was judged')

    halved = {'surface': Fraction(1, 2)}
    require(judge(aa_docs(halved), cand_docs(halved), k)[0] == 'invalid-noise',
            'an A/A speed-up hid a disturbed side')

    # Refusals.
    require(refused(lambda: judge(aa[:1] * 6, cand, k), 'given twice'), 'one A/A run six times accepted')
    require(refused(lambda: judge(aa, cand[:1] * 6, k), 'given twice'), 'one candidate run six times accepted')
    require(refused(lambda: judge(aa, cand[:5] + cand[:1], k), 'given twice'), 'one repeated run accepted')
    for key, value in (('host', 'other'), ('compiler', 'other'), ('flags', ['-O0'])):
        require(refused(lambda: judge(aa, cand_docs(toolchain={key: value}), k), 'differ from'),
                'candidate with another %s accepted' % key)
        require(refused(lambda: aa_docs(toolchain={key: None}), 'is missing'), 'file without %s accepted' % key)
    for workload in GATING:
        more = {(side, workload): SYNTH_RETIRED + 1 for side in 'AB'}
        require(refused(lambda: judge(aa, cand_docs(retired=more), k), 'differs between files'),
                'sets with other baseline work accepted for ' + workload)
    wrong = 'rev 000000000000'
    require(refused(lambda: judge(aa_docs(tree=wrong), cand, k), 'frozen baseline'), 'wrong A/A baseline accepted')
    require(refused(lambda: judge(aa, cand_docs(tree=wrong), k), 'frozen baseline'), 'wrong candidate baseline accepted')
    require(refused(lambda: judge(aa, cand, dict(k, BASELINE_TREE=wrong)), 'frozen baseline'), 'baseline mutant escaped')
    require(refused(lambda: judge(aa_docs(b_tree=wrong), cand, k), 'A/A file'), 'A/A with another B accepted')
    require(refused(lambda: judge(aa, cand_docs(b_tree=BASELINE_TREE), k), 'working tree'), 'candidate B accepted')
    require(refused(lambda: judge(aa_docs(count=5), cand, k), 'at least 6'), 'five A/A files accepted')
    require(refused(lambda: judge(aa, cand_docs(count=5), k), 'at least 6'), 'five candidate files accepted')
    for side in 'AB':
        for workload in GATING:
            require(refused(lambda: judge(aa, cand_docs(drop=(side, workload)), k), 'is missing'),
                    'candidate without %s on %s accepted' % (workload, side))
            require(refused(lambda: judge(aa_docs(drop=(side, workload)), cand, k), 'is missing'),
                    'A/A without %s on %s accepted' % (workload, side))
    for workload in GATING:
        unequal = {('B', workload): SYNTH_RETIRED + 1}
        require(refused(lambda: judge(aa, cand_docs(retired=unequal), k), 'between side A and side B'),
                'unequal candidate work accepted for ' + workload)
        require(refused(lambda: judge(aa_docs(retired=unequal), cand, k), 'between side A and side B'),
                'unequal A/A work accepted for ' + workload)
    require(refused(lambda: aa_docs(samples=MIN_SAMPLES - 1), 'samples_per_round'), 'short sample count accepted')
    require(bench_verdict.MIN_SAMPLES == MIN_SAMPLES, 'the shared parser has another sample minimum')
    require(refused(lambda: read_document('{"trees": ', 'bad'), 'malformed'), 'malformed JSON accepted')
    require(refused(lambda: load(BOUNDS_FILE.with_name('absent.json')), 'absent.json'), 'missing file accepted')

    # The bounds cases run against a synthetic document in a temporary directory: the committed
    # fixtures/fpu-oracle/bounds.json does not exist until the next task.
    with tempfile.TemporaryDirectory(prefix='fpu-bench-bounds-') as name:
        path = Path(name) / 'bounds.json'
        path.write_text(json.dumps(synthetic_bounds(), indent=2, sort_keys=True) + '\n')
        bounds = strict_json(path.read_text())
    require(not bounds_differences(bounds), 'synthetic bounds differ: %s' % bounds_differences(bounds))
    require(len(JUDGED_FIELDS) == 9, 'judged field count is not 9')
    for field, mutated in judged_mutations(bounds).items():
        require(bounds_differences(mutated) == [field], 'changed bounds field accepted: ' + field)
    require(bounds_differences(dict(bounds, schema='other')) == ['schema'], 'changed schema accepted')
    note_missing = {key: value for key, value in bounds.items() if key != 'note'}
    require(bounds_differences(note_missing) == ['note'], 'missing note accepted')
    # A malformed numeric value is the documented named refusal, not an uncaught ValueError.
    require(refused(lambda: bounds_differences(dict(bounds, ratios=dict(bounds['ratios'], surface='abc'))),
                    'not a number'), 'non-numeric ratio accepted')
    require(refused(lambda: bounds_differences(dict(bounds, noise='xyz')), 'not a number'),
            'non-numeric noise accepted')
    # A non-object top level is the documented named refusal, never an uncaught TypeError/ValueError.
    for shape in (None, [1, 2], 'x', 5, True):
        require(refused(lambda shape=shape: bounds_differences(shape), 'top level is not an object'),
                'non-object bounds accepted: %r' % (shape,))

    # The committed file equals the constants, and a changed copy is noticed.
    require(BOUNDS_FILE.is_file(), 'committed bounds.json is missing')
    committed = strict_json(BOUNDS_FILE.read_text())
    require(not bounds_differences(committed),
            'committed bounds.json differs: %s' % bounds_differences(committed))
    for field, mutated in judged_mutations(committed).items():
        require(bounds_differences(mutated) == [field], 'changed committed field accepted: ' + field)
    print('FPU_BENCH_VERDICT_SELFTEST_PASS cases=%d' % cases)


def check_bounds():
    try:
        text = BOUNDS_FILE.read_text()
    except (OSError, UnicodeError) as error:
        refuse('%s: %s' % (BOUNDS_FILE, error))
    try:
        bounds = strict_json(text)
    except Exception as error:
        refuse('%s: malformed (%s)' % (BOUNDS_FILE, error))
    try:
        differences = bounds_differences(bounds)
    except (TypeError, ValueError) as error:
        refuse('%s: malformed (%s)' % (BOUNDS_FILE, error))
    if differences:
        refuse('bounds.json differs from the constants: ' + ' '.join(differences))
    print('FPU_BOUNDS_PASS fields=%d' % len(JUDGED_FIELDS))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--aa', nargs='+', metavar='FILE', default=[])
    parser.add_argument('--candidate', nargs='+', metavar='FILE', default=[])
    parser.add_argument('--check-bounds', action='store_true')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args(argv)
    if args.self_test:
        if args.aa or args.candidate or args.check_bounds:
            parser.error('--self-test takes no other argument')
        self_test()
        return 0
    if args.check_bounds:
        if args.aa or args.candidate:
            parser.error('--check-bounds takes no other argument')
        try:
            return check_bounds()
        except VerdictError as error:
            print('BENCH_VERDICT_ERROR: %s' % error, file=sys.stderr)
            return 2
    try:
        aa = [load(p) for p in args.aa]
        cand = [load(p) for p in args.candidate]
        decision, noise, ratio = judge(aa, cand, frozen())
    except VerdictError as error:
        print('BENCH_VERDICT_ERROR: %s' % error, file=sys.stderr)
        return 2
    print('\n'.join(report_lines(decision, noise, ratio, aa, cand)))
    return EXIT[decision]


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
