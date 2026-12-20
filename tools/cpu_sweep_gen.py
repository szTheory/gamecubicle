#!/usr/bin/env python3
"""Decode sweep verdict generator for the homebrew-cpu-1 profile.

usage:
  python3 -I tools/cpu_sweep_gen.py            write fixtures/cpu-oracle/sweep-verdicts.txt
  python3 -I tools/cpu_sweep_gen.py --check    re-derive the file and fail on any difference
  python3 -I tools/cpu_sweep_gen.py --self-test  prove --check fails on one flipped verdict

This is the model-facing half of the decode sweep. It runs the frozen model (read only, loaded through the same
load_model and decoded interface that tools/cpu_oracle_check.py uses for its encodings check; None means refused)
over a fixed, deterministic word set and writes one line per word:

    word=XXXXXXXX verdict=accept|refuse

sorted by word, under a header that records the generator name, the word count and the SHA-256 of the model file
the verdicts were derived from. tests/cpu_sweep_api.c compares the machine against this file and, separately,
against its own key table; neither side reads the other's source.

Word set (the header lists the same facts):
  every primary opcode other than 19 and 31, eight register-field patterns each;
  primary opcodes 19 and 31, all 1024 extended opcodes, four patterns each.
Trap words that could be taken are left out: twi (primary 3) and tw (31, extended 4) are emitted with TO = 0 only,
so none can trap. Taken-trap refusals stay with the vectors.
"""
import hashlib
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import cpu_oracle_check as oracle  # noqa: E402

OUTPUT = ROOT / 'fixtures' / 'cpu-oracle' / 'sweep-verdicts.txt'
MODEL_PATH = ROOT / oracle.MODEL
NAME = 'cpu_sweep_gen.py'
SET_NAME = 'full'


def primary_patterns(op):
    """Eight patterns for a primary opcode that is not 19 or 31 (fields are the 26 bits under the opcode)."""
    base = op << 26
    rd, ra = 3 << 21, 4 << 16
    return [
        base,                                   # all fields zero
        base | rd | ra | 0x0008,                # rD 3, rA 4, small immediate
        base | rd | 0x0010,                     # rA 0
        base | (5 << 21) | (5 << 16) | 0x0004,  # rA equal to rD
        base | 0x03FFFFFF,                      # all ones
        base | rd | ra | 0x0009,                 # bit 0 set
        base | rd | ra | 0x000A,                 # bit 1 set
        base | (31 << 16) | 0x7FFC,             # reserved-field variant: rD 0, rA 31, large offset
    ]


def extended_patterns(op, xo):
    base = op << 26 | xo << 1
    return [
        base | (3 << 21) | (4 << 16) | (5 << 11),             # Rc 0
        base | (3 << 21) | (4 << 16) | (5 << 11) | 1,         # Rc 1
        base | (31 << 21) | (31 << 16) | (31 << 11),          # all-ones fields
        base | (3 << 21) | (0 << 16) | (5 << 11),             # rA 0
    ]


def no_trap(word):
    """twi and tw: clear TO so the word cannot be taken."""
    op = word >> 26
    if op == 3 or (op == 31 and (word >> 1) & 0x3FF == 4):
        word &= ~(0x1F << 21)
    return word


def tracer_words():
    words = set()
    for op in range(64):
        words.add(no_trap(op << 26 | (3 << 21) | (4 << 16) | (5 << 11)))
    return words


def word_set():
    words = set()
    for op in range(64):
        if op in (19, 31):
            for xo in range(1024):
                words.update(no_trap(w) for w in extended_patterns(op, xo))
        else:
            words.update(no_trap(w) for w in primary_patterns(op))
    words.update(tracer_words())
    return words


def model_digest():
    return hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()


def render():
    model = oracle.load_model(ROOT, ('decode',))
    words = sorted(word_set())
    lines = ['# generator=%s set=%s words=%d model_sha256=%s' % (NAME, SET_NAME, len(words), model_digest()),
             '# one line per word: the frozen model verdict; refuse means decode returns None']
    for word in words:
        verdict = 'refuse' if oracle.decoded(model, word) is None else 'accept'
        lines.append('word=%08X verdict=%s' % (word, verdict))
    return '\n'.join(lines) + '\n'


def check(text):
    expected = render()
    if text != expected:
        got, want = text.splitlines(), expected.splitlines()
        for number, (a, b) in enumerate(zip(got, want), 1):
            if a != b:
                return 'verdict file differs at line %d: %r expected %r' % (number, a, b)
        return 'verdict file has %d lines, expected %d' % (len(got), len(want))
    return None


def main(argv):
    mode = argv[1] if len(argv) > 1 else '--write'
    if mode == '--write':
        OUTPUT.write_text(render(), encoding='ascii')
        print('CPU_SWEEP_GEN_WROTE words=%d' % len(word_set()))
        return 0
    if mode == '--check':
        problem = check(OUTPUT.read_text(encoding='ascii'))
        if problem:
            print('CPU_SWEEP_GEN_ERROR ' + problem)
            return 1
        print('CPU_SWEEP_GEN_PASS words=%d' % len(word_set()))
        return 0
    if mode == '--self-test':
        text = OUTPUT.read_text(encoding='ascii')
        lines = text.splitlines(keepends=True)
        for index, line in enumerate(lines):
            if line.startswith('word='):
                flipped = line.replace('verdict=accept', 'verdict=#').replace('verdict=refuse', 'verdict=accept') \
                              .replace('verdict=#', 'verdict=refuse')
                lines[index] = flipped
                break
        if check(''.join(lines)) is None:
            print('CPU_SWEEP_GEN_ERROR a flipped verdict passed --check')
            return 1
        if check(text) is not None:
            print('CPU_SWEEP_GEN_ERROR the committed file fails --check')
            return 1
        print('CPU_SWEEP_GEN_SELFTEST_PASS')
        return 0
    print('usage: cpu_sweep_gen.py [--write|--check|--self-test]')
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
