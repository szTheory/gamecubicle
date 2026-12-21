#!/usr/bin/env python3
"""Profile sweep verdict generator for the floating-point oracle.

usage:
  python3 -I tools/fpu_sweep_gen.py            write fixtures/fpu-oracle/sweep-verdicts.txt
  python3 -I tools/fpu_sweep_gen.py --check    re-derive the file and fail on any difference
  python3 -I tools/fpu_sweep_gen.py --self-test  prove --check fails on a flipped verdict
  python3 -I tools/fpu_sweep_gen.py --write-phase50  write fixtures/fpu-oracle/sweep-verdicts-50.txt
  python3 -I tools/fpu_sweep_gen.py --check-phase50  re-derive the Phase-50 file (32 accept / 199 refuse)

This is the decode-evidence half of the FPU oracle. It loads the frozen model
through its public seam and the pinned scan key, then writes one line per word:

    word=XXXXXXXX profile8=accept|refuse profile7=refuse

sorted by word, under a header that records the generator, the word set, the
profile-7 and profile-8 key counts and the SHA-256 of the model file. The word
set is every admitted FPU form word, every refused form word (the 16 inventory
refusal rows less ps_sqrt, whose encoding is none and which is recorded in
encodings.json's not_assembled record), plus the neighboring invalid encodings
whose scan key is outside the admitted set. The key is devkit_scan.key_of, never
an opcode-class key, so one admitted form cannot admit a whole class.

The file freezes the 7-profile legacy refusal set: every profile-8 admit word is
refused at profile 7, and the refused form words and invalid neighbors are
refused at both profiles. The verdicts come from devkit_scan.admitted_keys(8)
and admitted_keys(7), read only from the committed fixtures.
"""
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import devkit_scan  # noqa: E402
import fpu_reference  # noqa: E402

OUTPUT = ROOT / 'fixtures' / 'fpu-oracle' / 'sweep-verdicts.txt'
OUTPUT50 = ROOT / 'fixtures' / 'fpu-oracle' / 'sweep-verdicts-50.txt'
MODEL_PATH = ROOT / 'tools' / 'fpu_reference.py'
CPU_WORDS = ROOT / 'fixtures' / 'cpu-oracle' / 'encodings.json'
FPU_WORDS = ROOT / 'fixtures' / 'fpu-oracle' / 'encodings.json'
NAME = 'fpu_sweep_gen.py'
SET_NAME = 'fpu-form-words'
SET_NAME50 = 'fpu-form-words-phase50'
PROFILE7_KEYS = 117
PROFILE8_KEYS = 166
PHASE50_PROFILE7_KEYS = 117
PHASE50_PROFILE8_KEYS = 149
PHASE50_ACCEPT = 32
PHASE50_REFUSE = 199
FORM_WORDS = 64
ADMIT_WORDS = 49
REFUSE_WORDS = 15
# The 32 scalar single-precision forms Phase 50 implements. The other 17 overlay admits are the
# double forms, which stay refused until Phase 51, so the Phase-50 verdict file marks exactly
# these form words accept and every other word in the same 231-word set refuse.
PHASE50_FORMS = frozenset((
    'lfs', 'lfsu', 'stfs', 'stfsu', 'lfsx', 'lfsux', 'stfsx', 'stfsux',
    'fadds', 'fsubs', 'fmuls', 'fdivs',
    'fmadds', 'fmsubs', 'fnmadds', 'fnmsubs',
    'fsel', 'fneg', 'fabs', 'fnabs', 'fmr', 'frsp',
    'fctiw', 'fctiwz', 'fcmpo', 'fcmpu', 'mcrfs',
    'mffs', 'mtfsf', 'mtfsfi', 'mtfsb0', 'mtfsb1'))
# The frozen sweep header records the Phase-49 model digest. The file is decode-only, so a
# later model amendment must not rewrite it; render it with this pin, not the live digest.
FROZEN_MODEL_SHA256 = '7acc3c2df1247a570517bd07a3bbdb0766649b71319df7e351b8759856f25084'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def model_digest():
    return hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()


def form_words():
    """(form, word, disposition) for every admitted form and every refused form with a word."""
    rows, order, _refuse_words, not_assembled = fpu_reference.load_forms()
    words = {}
    for path in (CPU_WORDS, FPU_WORDS):
        for entry in json.loads(path.read_text(encoding='ascii'))['words']:
            words.setdefault(entry['form_id'], int(entry['word'], 16))
    forms = []
    for form in order:
        row = rows[form]
        if row['disposition'] == 'admit':
            decoded = fpu_reference.decode(words[form])
            require(decoded is not None and decoded[0] == form,
                    'admitted word does not decode to its form: ' + form)
            forms.append((form, words[form], 'admit'))
        elif form in words and form not in not_assembled:
            require(fpu_reference.decode(words[form]) is None,
                    'refused word decodes: ' + form)
            forms.append((form, words[form], 'refuse'))
    require(len(forms) == FORM_WORDS,
            'form words are %d, expected %d' % (len(forms), FORM_WORDS))
    require(sum(1 for _f, _w, kind in forms if kind == 'admit') == ADMIT_WORDS,
            'admit form words are not %d' % ADMIT_WORDS)
    require(sum(1 for _f, _w, kind in forms if kind == 'refuse') == REFUSE_WORDS,
            'refuse form words are not %d' % REFUSE_WORDS)
    require(not_assembled == {'ps_sqrt'},
            'not-assembled forms are ' + ','.join(sorted(not_assembled)))
    return forms


def neighbor_words(taken, keys8):
    """Deterministic invalid encodings whose scan key is outside the profile-8 admit set."""
    words = []

    def consider(word):
        word &= fpu_reference.MASK32
        if word in taken or word in words:
            return
        if devkit_scan.key_of(word) in keys8:
            return
        words.append(word)

    base = (3 << 21) | (4 << 16) | (5 << 11)
    # The five-bit extended-opcode space of both arithmetic opcodes.
    for op in (59, 63):
        for xo in range(32):
            consider((op << 26) | base | (xo << 1))
    # A fixed stride sample of the ten-bit spaces, filtered by the admitted key set.
    for op in (63, 31):
        for xo in range(0, 1024, 13):
            consider((op << 26) | base | (xo << 1))
    return words


def word_set(keys8):
    forms = form_words()
    taken = {word for _form, word, _disposition in forms}
    words = set(taken)
    words.update(neighbor_words(taken, keys8))
    return sorted(words), forms


def render(set_name=SET_NAME, model_sha256=FROZEN_MODEL_SHA256):
    keys7 = devkit_scan.admitted_keys(7, ROOT)
    keys8 = devkit_scan.admitted_keys(8, ROOT)
    require(len(keys7) == PROFILE7_KEYS,
            'profile-7 key count is %d, expected %d' % (len(keys7), PROFILE7_KEYS))
    require(len(keys8) == PROFILE8_KEYS,
            'profile-8 key count is %d, expected %d' % (len(keys8), PROFILE8_KEYS))
    words, _forms = word_set(keys8)
    lines = ['# generator=%s set=%s words=%d profile7_keys=%d profile8_keys=%d model_sha256=%s'
             % (NAME, set_name, len(words), len(keys7), len(keys8), model_sha256),
             '# one line per word: profile8 is the admitted-key verdict and profile7 the legacy refusal set']
    for word in words:
        key = devkit_scan.key_of(word)
        lines.append('word=%08X profile8=%s profile7=%s'
                     % (word, 'accept' if key in keys8 else 'refuse',
                        'accept' if key in keys7 else 'refuse'))
    return '\n'.join(lines) + '\n'


def render_phase50():
    """The Phase-50 render path: the same 231-word set, filtered to the 32 single forms.

    The frozen Phase-49 file marks every overlay admit accepted (49 words, 166 keys). Phase 50
    implements only the 32 scalar single-precision forms, so this file marks exactly those form
    words accept and every other word in the set (the 17 double form words and the invalid
    neighbors) refuse. The header carries the Phase-50 key count and the live model digest, so a
    model amendment does not require rewriting the frozen Phase-49 file.
    """
    keys7 = devkit_scan.admitted_keys(7, ROOT)
    keys8 = devkit_scan.admitted_keys(8, ROOT)
    require(len(keys7) == PHASE50_PROFILE7_KEYS,
            'profile-7 key count is %d, expected %d' % (len(keys7), PHASE50_PROFILE7_KEYS))
    words, forms = word_set(keys8)
    phase50_keys = set(keys7)
    for form, word, kind in forms:
        if kind == 'admit' and form in PHASE50_FORMS:
            phase50_keys.add(devkit_scan.key_of(word))
    require(len(phase50_keys) == PHASE50_PROFILE8_KEYS,
            'Phase-50 key count is %d, expected %d' % (len(phase50_keys), PHASE50_PROFILE8_KEYS))
    lines = ['# generator=%s set=%s words=%d profile7_keys=%d profile8_keys=%d model_sha256=%s'
             % (NAME, SET_NAME50, len(words), len(keys7), len(phase50_keys), model_digest()),
             '# one line per word: profile8 is the Phase-50 single-form admit set and profile7 the legacy refusal set']
    accept = 0
    for word in words:
        decoded = fpu_reference.decode(word)
        admitted = decoded is not None and decoded[0] in PHASE50_FORMS
        if admitted:
            accept += 1
        lines.append('word=%08X profile8=%s profile7=%s'
                     % (word, 'accept' if admitted else 'refuse',
                        'accept' if devkit_scan.key_of(word) in keys7 else 'refuse'))
    require(accept == PHASE50_ACCEPT,
            'Phase-50 accept words are %d, expected %d' % (accept, PHASE50_ACCEPT))
    require(len(words) - accept == PHASE50_REFUSE,
            'Phase-50 refuse words are %d, expected %d' % (len(words) - accept, PHASE50_REFUSE))
    return '\n'.join(lines) + '\n'


def word_count(text):
    return sum(1 for line in text.split('\n') if line.startswith('word='))


def check(text):
    expected = render()
    if text != expected:
        got, want = text.splitlines(), expected.splitlines()
        for number, (a, b) in enumerate(zip(got, want), 1):
            if a != b:
                return 'verdict file differs at line %d: %r expected %r' % (number, a, b)
        return 'verdict file has %d lines, expected %d' % (len(got), len(want))
    return None


def check_phase50(text):
    expected = render_phase50()
    if text != expected:
        got, want = text.splitlines(), expected.splitlines()
        for number, (a, b) in enumerate(zip(got, want), 1):
            if a != b:
                return 'Phase-50 verdict file differs at line %d: %r expected %r' % (number, a, b)
        return 'Phase-50 verdict file has %d lines, expected %d' % (len(got), len(want))
    return None


def flip(text, field):
    """Flip the first verdict of one field, for the self-test only."""
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if field in line:
            if '=accept' in line:
                lines[index] = line.replace('=accept', '=refuse', 1)
            else:
                lines[index] = line.replace('=refuse', '=accept', 1)
            return ''.join(lines)
    raise ValueError('no line with ' + field)


def main(argv):
    mode = argv[1] if len(argv) > 1 else '--write'
    try:
        if mode == '--write':
            text = render()
            OUTPUT.write_bytes(text.encode('ascii'))
            print('FPU_SWEEP_GEN_WROTE words=%d' % word_count(text))
            return 0
        if mode == '--check':
            text = OUTPUT.read_text(encoding='ascii')
            problem = check(text)
            if problem:
                print('FPU_SWEEP_GEN_ERROR ' + problem)
                return 1
            print('FPU_SWEEP_GEN_PASS words=%d' % word_count(text))
            return 0
        if mode == '--write-phase50':
            text = render_phase50()
            OUTPUT50.write_bytes(text.encode('ascii'))
            print('FPU_SWEEP_GEN_PHASE50_WROTE words=%d accept=%d'
                  % (word_count(text), text.count('profile8=accept')))
            return 0
        if mode == '--check-phase50':
            text = OUTPUT50.read_text(encoding='ascii')
            problem = check_phase50(text)
            if problem:
                print('FPU_SWEEP_GEN_ERROR ' + problem)
                return 1
            print('FPU_SWEEP_GEN_PHASE50_PASS words=%d accept=%d'
                  % (word_count(text), text.count('profile8=accept')))
            return 0
        if mode == '--self-test':
            text = OUTPUT.read_text(encoding='ascii')
            if check(text) is not None:
                print('FPU_SWEEP_GEN_ERROR the committed file fails --check')
                return 1
            for field in ('profile8=', 'profile7='):
                if check(flip(text, field)) is None:
                    print('FPU_SWEEP_GEN_ERROR a flipped %s verdict passed --check'
                          % field[:-1])
                    return 1
            print('FPU_SWEEP_GEN_SELFTEST_PASS')
            return 0
    except (OSError, ValueError) as error:
        print('FPU_SWEEP_GEN_ERROR ' + str(error))
        return 1
    print('usage: fpu_sweep_gen.py [--write|--check|--self-test|--write-phase50|--check-phase50]')
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
