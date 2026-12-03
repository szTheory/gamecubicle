#!/usr/bin/env python3
"""Machine verdict of the pre-registered hot-loop rule over pooled tools/bench.py invocation files.

Usage: python3 -I tools/bench_verdict.py --aa FILE... --candidate FILE...
       python3 -I tools/bench_verdict.py --self-test

--aa takes at least six A/A invocation files (tools/bench.py --rev R --rev R --rounds 1 --samples 15
--json-out F) and --candidate at least six candidate invocation files (--rev R --tree . likewise), where
R is the frozen baseline revision. The tool pools the minima, judges the six frozen rules and prints a
table and one final line starting with BENCH_VERDICT.

Exit status (also the last line's decision):
  0  proceed         every rule passes at a valid noise level
  1  stop-rule123    rule 1, 2 or 3 failed (surface, store_loop, si_guest): no redesign path
  3  stop-rule45     rule 4 or 5 failed with rules 1 to 3 passing
  4  invalid-noise   an A/A ratio above the noise bound: the sitting is repeated, no verdict is taken
  2  harness error   refused input (BENCH_VERDICT_ERROR on stderr)

Standard library only. Thresholds are frozen below and copied from the pre-registered rule in
.planning/phases/19-gate-repair-probe-and-cpu-exception-substrate/19-BASELINE.md; they are never edited
after seeing numbers.
"""
import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

# Frozen constants (19-BASELINE.md, section "Pre-registered decision rule"; baseline revision line).
BASELINE_REVISION = '783b47cb9993fdd755d23b0e6269b851381b9f32'
BASELINE_TREE = 'rev ' + BASELINE_REVISION[:12]  # the form tools/bench.py writes into trees.A
CANDIDATE_TREE = 'working tree'
RULE1_SURFACE = Fraction('1.15')        # surface: B over A at most
RULE2_STORE_LOOP = Fraction('1.20')     # store_loop: B over A at most
RULE3_SI_GUEST = Fraction('1.15')       # si_guest: B over A at most
RULE4_INT_EE0 = Fraction('1.20')        # int_ee0 ns/instr at most this times the same tree's si_guest
RULE5_INT_ISR = Fraction('1.5')         # int_isr ns/instr at most this times the same tree's int_ee0
NOISE_BOUND = Fraction('1.10')          # A/A ratio above this for surface, store_loop or si_guest: invalid
MIN_FILES = 6
MIN_SAMPLES = 15
LEGACY = ('surface', 'store_loop', 'si_guest')
INT = ('int_ee0', 'int_isr')
EXIT = {'proceed': 0, 'stop-rule123': 1, 'stop-rule45': 3, 'invalid-noise': 4}
CONSTANTS = ('RULE1_SURFACE', 'RULE2_STORE_LOOP', 'RULE3_SI_GUEST', 'RULE4_INT_EE0', 'RULE5_INT_ISR',
             'NOISE_BOUND', 'BASELINE_TREE')


class VerdictError(Exception):
    pass


def refuse(reason):
    raise VerdictError(reason)


def frozen():
    return {name: globals()[name] for name in CONSTANTS}


def load(path):
    try:
        text = Path(path).read_text()
    except OSError as error:
        refuse('%s: %s' % (path, error))
    try:
        return parse(text, str(path))
    except VerdictError:
        raise
    except Exception as error:  # malformed structure of any kind
        refuse('%s: malformed (%s)' % (path, error))


def parse(text, name):
    doc = json.loads(text)
    if not isinstance(doc, dict) or not isinstance(doc.get('trees'), dict) or not isinstance(doc.get('results'), dict):
        refuse('%s: malformed structure' % name)
    if doc.get('rounds') != 1:
        refuse('%s: rounds is not 1' % name)
    samples = doc.get('samples_per_round')
    if type(samples) is not int or samples < MIN_SAMPLES:
        refuse('%s: samples_per_round below %d' % (name, MIN_SAMPLES))
    trees = doc['trees']
    if set(trees) != {'A', 'B'} or not all(isinstance(v, str) for v in trees.values()):
        refuse('%s: trees must name exactly A and B' % name)
    out = {'name': name, 'trees': trees, 'rows': {}}
    for side in 'AB':
        rows = doc['results'].get(side)
        if not isinstance(rows, dict):
            refuse('%s: results lack side %s' % (name, side))
        for workload, row in rows.items():
            if row is None:
                continue
            minimum, retired = row.get('min_ns'), row.get('retired_per_sample')
            if type(minimum) is not int or minimum <= 0 or type(retired) is not int or retired <= 0:
                refuse('%s: %s %s has no usable min_ns or retired_per_sample' % (name, side, workload))
            out['rows'][(side, workload)] = (minimum, retired)
    return out


def check_set(docs, label, k, candidate):
    if len(docs) < MIN_FILES:
        refuse('%s needs at least %d files, got %d' % (label, MIN_FILES, len(docs)))
    for doc in docs:
        if doc['trees']['A'] != k['BASELINE_TREE']:
            refuse('%s: side A is %r, not the frozen baseline %r' % (doc['name'], doc['trees']['A'], k['BASELINE_TREE']))
        if candidate:
            if doc['trees']['B'] != CANDIDATE_TREE:
                refuse('%s: side B is %r, not %r' % (doc['name'], doc['trees']['B'], CANDIDATE_TREE))
        elif doc['trees']['B'] != doc['trees']['A']:
            refuse('%s: an A/A file must have B equal to A' % doc['name'])
        wanted = [('A', w) for w in LEGACY] + [('B', w) for w in LEGACY]
        if candidate:
            wanted += [('B', w) for w in INT]
        for key in wanted:
            if key not in doc['rows']:
                refuse('%s: workload %s on side %s is missing' % (doc['name'], key[1], key[0]))


def pooled(docs, side, workload):
    """(smallest min_ns over the files, retired per sample)."""
    values = [doc['rows'][(side, workload)] for doc in docs]
    retired = {r for _, r in values}
    if len(retired) != 1:
        refuse('retired_per_sample differs between files for %s %s' % (side, workload))
    return min(m for m, _ in values), retired.pop()


def judge(aa, cand, k):
    """Returns (decision, details). Raises VerdictError on refused input."""
    check_set(aa, '--aa', k, False)
    check_set(cand, '--candidate', k, True)
    if k.get('SIDE_WORK_CHECK', True):  # a mutant switches this off; frozen() never carries it
        for label, docs in (('--aa', aa), ('--candidate', cand)):
            for w in LEGACY:
                if pooled(docs, 'A', w)[1] != pooled(docs, 'B', w)[1]:
                    refuse('%s: retired_per_sample differs between side A and side B for %s' % (label, w))
    noise = {w: Fraction(pooled(aa, 'B', w)[0], pooled(aa, 'A', w)[0]) for w in LEGACY}
    ratio = {w: Fraction(pooled(cand, 'B', w)[0], pooled(cand, 'A', w)[0]) for w in LEGACY}
    perinstr = {w: Fraction(*pooled(cand, 'B', w)) for w in LEGACY + INT}
    rules = {
        'rule1': ratio['surface'] <= k['RULE1_SURFACE'],
        'rule2': ratio['store_loop'] <= k['RULE2_STORE_LOOP'],
        'rule3': ratio['si_guest'] <= k['RULE3_SI_GUEST'],
        'rule4': perinstr['int_ee0'] <= k['RULE4_INT_EE0'] * perinstr['si_guest'],
        'rule5': perinstr['int_isr'] <= k['RULE5_INT_ISR'] * perinstr['int_ee0'],
    }
    valid = all(v <= k['NOISE_BOUND'] for v in noise.values())
    if not valid:
        decision = 'invalid-noise'
    elif not (rules['rule1'] and rules['rule2'] and rules['rule3']):
        decision = 'stop-rule123'
    elif not (rules['rule4'] and rules['rule5']):
        decision = 'stop-rule45'
    else:
        decision = 'proceed'
    return decision, {'noise': noise, 'ratio': ratio, 'perinstr': perinstr, 'rules': rules, 'valid': valid,
                      'aa': aa, 'cand': cand}


def verdict_line(decision, d):
    parts = ['%s=%s' % (r, 'pass' if d['rules'][r] else 'fail') for r in ('rule1', 'rule2', 'rule3', 'rule4', 'rule5')]
    return 'BENCH_VERDICT %s noise=%s decision=%s' % (' '.join(parts), 'valid' if d['valid'] else 'invalid', decision)


def report(decision, d, k):
    f = lambda x: '%.3f' % float(x)
    print('A/A (pooled B over A, noise bound %s, %d files)' % (f(k['NOISE_BOUND']), len(d['aa'])))
    for w in LEGACY:
        print('  %-10s A %9d  B %9d  ratio %s' % (w, pooled(d['aa'], 'A', w)[0], pooled(d['aa'], 'B', w)[0], f(d['noise'][w])))
    print('candidate (pooled over %d files)' % len(d['cand']))
    bounds = {'surface': k['RULE1_SURFACE'], 'store_loop': k['RULE2_STORE_LOOP'], 'si_guest': k['RULE3_SI_GUEST']}
    for w in LEGACY:
        print('  %-10s A %9d  B %9d  B/A %s  bound %s' % (w, pooled(d['cand'], 'A', w)[0], pooled(d['cand'], 'B', w)[0],
                                                          f(d['ratio'][w]), f(bounds[w])))
    for w in INT:
        print('  %-10s B %9d  ns/instr %s' % (w, pooled(d['cand'], 'B', w)[0], f(d['perinstr'][w])))
    print('  int_ee0 / si_guest ns/instr %s (bound %s)' % (f(d['perinstr']['int_ee0'] / d['perinstr']['si_guest']), f(k['RULE4_INT_EE0'])))
    print('  int_isr / int_ee0 ns/instr %s (bound %s)' % (f(d['perinstr']['int_isr'] / d['perinstr']['int_ee0']), f(k['RULE5_INT_ISR'])))
    print(verdict_line(decision, d))


# ---------------------------------------------------------------- self-test

def synth(trees, a, b, retired=None, samples=15, rounds=1):
    retired = retired or {'surface': 1629, 'store_loop': 819200, 'si_guest': 262144, 'int_ee0': 262144, 'int_isr': 262144}

    def rows(values):
        return {w: ({'min_ns': v, 'retired_per_sample': retired[w]} if v is not None else None) for w, v in values.items()}
    return json.dumps({'trees': trees, 'rounds': rounds, 'samples_per_round': samples,
                       'results': {'A': rows(a), 'B': rows(b)}})


def files(texts_for_min, count=6):
    """count parsed documents; the pooled minimum is the value of the first, the rest are larger."""
    docs = []
    for index in range(count):
        docs.append(parse(texts_for_min(index), 'synthetic-%d' % index))
    return docs


BASE_AA = {'surface': 3208, 'store_loop': 1571500, 'si_guest': 580583}
BASE_C_A = {'surface': 100000, 'store_loop': 1000000, 'si_guest': 100000}


def aa_docs(noise=None, tree=None, count=6, b_tree=None, samples=15, rounds=1):
    tree = tree or BASELINE_TREE
    noise = noise or {}

    def build(i):
        a = {w: v + 7 * i for w, v in BASE_AA.items()}
        b = {w: int(v * noise.get(w, Fraction(1))) + 7 * i for w, v in BASE_AA.items()}
        # the pooled minima are those of file 0: A is BASE_AA, B is BASE_AA times noise
        return synth({'A': tree, 'B': b_tree or tree}, a, b, samples=samples, rounds=rounds)
    return files(build, count)


def cand_docs(surface=None, store=None, si=None, ee0=None, isr=None, count=6, a_tree=None, b_tree=None, int_rows=True):
    base = {'surface': 100000, 'store_loop': 1000000, 'si_guest': 100000}
    surface = base['surface'] * Fraction('1.0') if surface is None else surface
    store = base['store_loop'] * Fraction('1.0') if store is None else store
    si = base['si_guest'] * Fraction('1.0') if si is None else si
    ee0 = 100000 if ee0 is None else ee0
    isr = 100000 if isr is None else isr

    def build(i):
        a = dict(base)
        a = {w: v + 7 * i for w, v in a.items()}
        b = {'surface': int(surface) + 7 * i, 'store_loop': int(store) + 7 * i, 'si_guest': int(si) + 7 * i}
        if int_rows:
            b['int_ee0'] = int(ee0) + 7 * i
            b['int_isr'] = int(isr) + 7 * i
        a['int_ee0'] = None
        a['int_isr'] = None
        return synth({'A': a_tree or BASELINE_TREE, 'B': b_tree or CANDIDATE_TREE}, a, b)
    return files(build, count)


def over(bound, base):
    """The smallest integer strictly above bound times base, for a value at bound times 1.0001."""
    value = bound * base * Fraction('1.0001')
    return int(value) + (0 if value.denominator == 1 else 1)


def boundary_suite(k):
    """Boundary cases of the six rules under the constants k. Returns a list of (name, ok) pairs."""
    results = []

    def case(name, condition):
        results.append((name, bool(condition)))

    def decide(**kw):
        return judge(aa_docs(kw.pop('noise', None)), cand_docs(**kw), k)

    # Exactly at each bound passes; the bound times 1.0001 fails.
    for rule, key, field, base in (('rule1', 'RULE1_SURFACE', 'surface', 100000), ('rule2', 'RULE2_STORE_LOOP', 'store', 1000000),
                                   ('rule3', 'RULE3_SI_GUEST', 'si', 100000)):
        at = int(frozen()[key] * base)  # the frozen bound, not the mutant's: a mutant must be noticed
        dec, det = decide(**{field: at})
        case('%s at its bound passes' % rule, det['rules'][rule])
        dec, det = decide(**{field: over(frozen()[key], base)})
        case('%s over its bound fails' % rule, not det['rules'][rule] and dec == 'stop-rule123')
    dec, det = decide(ee0=int(frozen()['RULE4_INT_EE0'] * 100000))
    case('rule4 at its bound passes', det['rules']['rule4'])
    dec, det = decide(ee0=over(frozen()['RULE4_INT_EE0'], 100000))
    case('rule4 over its bound fails', not det['rules']['rule4'] and dec == 'stop-rule45')
    dec, det = decide(isr=int(frozen()['RULE5_INT_ISR'] * 100000))
    case('rule5 at its bound passes', det['rules']['rule5'])
    dec, det = decide(isr=over(frozen()['RULE5_INT_ISR'], 100000))
    case('rule5 over its bound fails', not det['rules']['rule5'] and dec == 'stop-rule45')
    # Noise: an A/A ratio at the bound is valid, above it invalid (judged on a passing candidate).
    base_aa = BASE_AA['surface']
    at_ratio = Fraction(int(frozen()['NOISE_BOUND'] * base_aa), base_aa)  # at or just under the bound, exact integer min
    dec, det = judge(aa_docs({'surface': at_ratio}), cand_docs(), k)
    case('noise at its bound is valid', det['valid'] and dec == 'proceed')
    over_ratio = Fraction(over(frozen()['NOISE_BOUND'], base_aa), base_aa)
    dec, det = judge(aa_docs({'surface': over_ratio}), cand_docs(), k)
    case('noise over its bound is invalid', not det['valid'] and dec == 'invalid-noise')
    return results


def self_test():
    cases = 0
    k = frozen()

    def require(condition, message):
        if not condition:
            print('BENCH_VERDICT_SELFTEST_FAIL %s' % message, file=sys.stderr)
            raise SystemExit(1)

    def refused(call, needle):
        try:
            call()
        except VerdictError as error:
            return needle in str(error)
        return False

    # 19-10 numbers: surface 3208 against 4417 is a rule 1 failure, every other rule passes there.
    surface_b = {'surface': 4417, 'store_loop': 1856833, 'si_guest': 641625, 'int_ee0': 658417, 'int_isr': 570917}
    surface_a = {'surface': 3208, 'store_loop': 1641083, 'si_guest': 565917, 'int_ee0': None, 'int_isr': None}
    cand = files(lambda i: synth({'A': BASELINE_TREE, 'B': CANDIDATE_TREE},
                                 {w: (v + 9 * i if v else v) for w, v in surface_a.items()},
                                 {w: v + 9 * i for w, v in surface_b.items()}))
    aa = aa_docs()
    decision, d = judge(aa, cand, k)
    require(decision == 'stop-rule123' and not d['rules']['rule1'] and d['rules']['rule2'] and d['rules']['rule3'],
            'the 19-10 numbers did not give stop-rule123')
    cases += 1
    # A fully passing sitting proceeds, and the exit table is the documented one.
    decision, d = judge(aa, cand_docs(), k)
    require(decision == 'proceed' and EXIT == {'proceed': 0, 'stop-rule123': 1, 'stop-rule45': 3, 'invalid-noise': 4},
            'a passing sitting did not proceed')
    require(verdict_line(decision, d).endswith('noise=valid decision=proceed') and
            verdict_line(decision, d).count('pass') == 5, 'verdict line shape')
    cases += 1

    # Every rule at exactly its bound and just above it, and the noise bound.
    suite = boundary_suite(k)
    for name, ok in suite:
        require(ok, 'boundary case failed: ' + name)
        cases += 1

    # Invalid-noise precedes a rule failure.
    decision, _ = judge(aa_docs({'surface': Fraction('1.2')}), cand, k)
    require(decision == 'invalid-noise', 'noise did not take precedence')
    cases += 1

    # Refusals.
    require(refused(lambda: judge(aa_docs(count=5), cand, k), 'at least 6'), 'five --aa files were accepted')
    cases += 1
    require(refused(lambda: judge(aa, cand_docs(count=5), k), 'at least 6'), 'five candidate files were accepted')
    cases += 1
    require(refused(lambda: judge(aa, cand_docs(int_rows=False), k), 'int_ee0'), 'a candidate without the int workloads was accepted')
    cases += 1
    try:
        parse('{"trees": ', 'bad.json')
        require(False, 'malformed JSON was accepted')
    except (VerdictError, ValueError):
        pass
    cases += 1
    require(refused(lambda: parse('[1, 2]', 'bad.json'), 'malformed structure'), 'a non-object file was accepted')
    cases += 1
    require(refused(lambda: judge(aa_docs(tree='rev 000000000000'), cand, k), 'frozen baseline'), 'an A/A with another A side was accepted')
    cases += 1
    require(refused(lambda: judge(aa, cand_docs(a_tree='rev 000000000000'), k), 'frozen baseline'), 'a candidate with another A side was accepted')
    cases += 1
    require(refused(lambda: judge(aa_docs(b_tree='rev 111111111111'), cand, k), 'A/A file'), 'an A/A file with a mismatched B was accepted')
    cases += 1
    require(refused(lambda: judge(aa, cand_docs(b_tree=BASELINE_TREE), k), 'working tree'), 'a candidate whose B is not the working tree was accepted')
    cases += 1
    require(refused(lambda: aa_docs(rounds=3), 'rounds is not 1'), 'a multi-round file was accepted')
    cases += 1
    require(refused(lambda: aa_docs(samples=14), 'samples_per_round'), 'a 14-sample file was accepted')
    cases += 1

    # Side A and side B must have run the same amount of work (retired_per_sample), in --aa and --candidate.
    def drifted(docs, side, workload):
        out = []
        for doc in docs:
            rows = dict(doc['rows'])
            minimum, retired = rows[(side, workload)]
            rows[(side, workload)] = (minimum, retired + 1)
            out.append(dict(doc, rows=rows))
        return out
    require(refused(lambda: judge(aa, drifted(cand, 'B', 'surface'), k), 'differs between side A and side B'),
            'a candidate with different work on side B was accepted')
    cases += 1
    require(refused(lambda: judge(drifted(aa, 'A', 'si_guest'), cand, k), 'differs between side A and side B'),
            'an A/A set with different work on its sides was accepted')
    cases += 1
    mutant = dict(k)
    mutant['SIDE_WORK_CHECK'] = False
    require(not refused(lambda: judge(aa, drifted(cand, 'B', 'surface'), mutant), 'differs between side A and side B'),
            'the side-work mutant escaped')
    cases += 1

    # One mutant per frozen constant (both directions) and one for the baseline: the boundary suite or the
    # side check must notice every mutation of its own copy of the logic.
    for name in CONSTANTS[:-1]:
        for factor in (Fraction('0.99'), Fraction('1.01')):
            mutant = dict(k)
            mutant[name] = k[name] * factor
            caught = not all(ok for _, ok in boundary_suite(mutant))
            require(caught, 'mutant of %s x %s escaped the boundary cases' % (name, factor))
        cases += 1
    mutant = dict(k)
    mutant['BASELINE_TREE'] = 'rev 000000000000'
    require(refused(lambda: judge(aa, cand, mutant), 'frozen baseline'), 'the baseline mutant escaped')
    cases += 1
    print('BENCH_VERDICT_SELFTEST_PASS cases=%d' % cases)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0] + '\n' + __doc__.split('\n', 1)[1],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--aa', nargs='+', metavar='FILE', default=[])
    parser.add_argument('--candidate', nargs='+', metavar='FILE', default=[])
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    k = frozen()
    try:
        decision, details = judge([load(p) for p in args.aa], [load(p) for p in args.candidate], k)
    except VerdictError as error:
        print('BENCH_VERDICT_ERROR: %s' % error, file=sys.stderr)
        return 2
    report(decision, details, k)
    return EXIT[decision]


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
