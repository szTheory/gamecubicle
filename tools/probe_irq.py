#!/usr/bin/env python3
"""Probe the instruction forms the pinned producer emits for the draft interrupt (ISR) guest source.

Local development tool; CI never runs its compile modes. The draft guest source, startup and linker
script live under fixtures/irq-probe; the final guest is a later phase. The compile uses the pinned argv
of the admitted surface recipe unchanged apart from file names, through the pinned producer
authenticated before any extraction.

The tool is self-contained. It copies its helpers (ELF reader, decoder, loader check, bounded reads,
path reduction, self-test scaffolding, pinned-producer acquisition) from tools/probe_si.py and imports
only the read-only pin and flag data of tools/build_surface.py. Copied blocks name their source.

The counting rule is held as module constants inside one sentinel-delimited frozen region (the region
is located by its two comment lines; nothing else may sit between them). It is committed before any
draft guest or report exists:

  * INTERPRETER_AT_PHASE_START: a Python port of the acceptance conditions of step() at the last
    revision of src/ and include/ before v0.7 (2734501) for the homebrew-si-1 family. A word is NEW
    when the table refuses it.
  * New words group by encoding key (primary opcode, extended opcode, Rc, OE, SPR number for
    mfspr/mtspr/mftb, crfD!=0 and L for compares, exact BO for branches), so aliases collapse.
  * isync is the only no-op-class form: counted in new_form_count, not in the semantic count.
    mfmsr, mtmsr, rfi and mfspr/mtspr of any SPR other than LR, CTR and the time base are new
    semantic forms; each SPR number is its own key.
  * Attribution: every counted word belongs to the OUTPUT section of the linked product it sits in.
    Output sections named .text.asm* or .vec* are declared assembly; the output section .text is
    compiled C. A product without a nonempty .text.asm, .vec_ext and .vec_dec output section, or with
    code in any other output section, is refused (hard zero attribution_missing).
  * The C source must be asm-free (hard zero c_inline_asm).
  * Hard zeros: FPU opcodes, undefined symbols, unclassified words, attribution_missing,
    c_inline_asm. A link failure is a failed bound.
  * Cut: new_form_count_semantic <= CUT_SEMANTIC_MAX, new_form_count <= CUT_TOTAL_MAX and
    declared-assembly semantic forms <= DECLARED_ASM_SEMANTIC_MAX.
  * ITERATION_BUDGET pinned compiles in total (the initial draft plus constrained re-probes).

  probe_irq.py --generate --archive A   compile, decode and (re)write the fixture report
  probe_irq.py --check                  offline recomputation; zero producer invocations
  probe_irq.py --rebuild --archive A    explicit isolated replay compared byte for byte
  probe_irq.py --self-test              offline controls on a synthetic root
  probe_irq.py --check-frozen-history   explicit, git-backed: the frozen region equals its form at the
                                        freezing commit of gate-decision.json (never run by --check,
                                        --self-test, tools/check.py or CMake; a shallow clone may lack the commit)

Markers on stdout: PROBE_IRQ_CHECK_PASS, PROBE_IRQ_HISTORY_PASS, PROBE_IRQ_GENERATE_PASS, PROBE_IRQ_REBUILD_PASS,
PROBE_IRQ_SELFTEST_PASS cases=N. Failures print PROBE_IRQ_FAIL: <reason> to stderr and exit 1.
"""
import argparse
import base64
import collections
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_surface  # read-only: TOOLCHAIN pins and FLAGS data only; no mechanism is imported

ROOT = build_surface.ROOT
TOOLCHAIN = build_surface.TOOLCHAIN
REPORT_NAME = 'probe-report.json'
PRODUCT_NAME = 'probe.elf'
SCHEMA = 1
ELF_LIMIT = 1024 * 1024                 # copied: probe_vi.py ELF_LIMIT
JSON_LIMIT = 1024 * 1024                # copied: probe_vi.py JSON_LIMIT
SOURCE_LIMIT = 256 * 1024               # copied: probe_vi.py SOURCE_LIMIT
BUILD_TIMEOUT = 60                      # copied: probe_vi.py BUILD_TIMEOUT
VERIFICATION = 'OpenSSL Ed25519 minisign primary+global'
ARCHIVE_NAME = TOOLCHAIN['archive_url'].rsplit('/', 1)[1]
ZIG_DIR = 'zig-%s-%s' % (TOOLCHAIN['host'], TOOLCHAIN['release'])
SIDECAR_CAP = 4096                      # copied: producer.py
MEMBER_LIMIT = 25000                    # copied: producer.py
TOTAL_LIMIT = 600 * 1024 * 1024         # copied: producer.py
COMPILER_LIMIT = 400 * 1024 * 1024      # copied: producer.py
TOOL_OUTPUT_LIMIT = 64 * 1024           # copied: producer.py
DER_PREFIX = bytes.fromhex('302a300506032b6570032100')   # copied: producer.py
TIME_BASE_SPRS = (268, 269)             # informational list only; acceptance lives in the frozen table
TIME_BASE_XOS = (339, 371)              # mfspr, mftb
FPU_PRIMARY = frozenset({4, 48, 49, 50, 51, 52, 53, 54, 55, 59, 63})   # copied: probe_vi.py
FPU_XO31 = frozenset({535, 567, 599, 631, 663, 695, 727, 759, 983})

# --- frozen counting rule begin ---
FIXTURE_DIR = 'fixtures/irq-probe'
SOURCE_NAMES = ('guest.c', 'start.s', 'link.ld')
# (name, mask, value, nonzero_mask): a word is accepted when word & mask == value and, when
# nonzero_mask is set, word & nonzero_mask != 0. Re-read from the acceptance conditions of step() in
# src/machine.c at revision 2734501 (the last revision of src/ and include/ before v0.7) for the
# homebrew-si-1 family (homebrew family, timed). Memory and alignment faults are dynamic and are not
# refusals. The time-base rows pin TBR 268/269 (rA/rB slots 12|13 and 8) for both spellings; rD is
# free and every other bit is pinned.
INTERPRETER_AT_PHASE_START = (
    ('addi', 0xFC000000, 14 << 26, 0),
    ('addis', 0xFC000000, 15 << 26, 0),
    ('ori', 0xFC000000, 24 << 26, 0),
    ('rlwinm', 0xFC000001, 21 << 26, 0),
    ('rlwimi', 0xFC000001, 20 << 26, 0),
    ('andi.', 0xFC000000, 28 << 26, 0),
    ('lwz', 0xFC000000, 32 << 26, 0),
    ('stw', 0xFC000000, 36 << 26, 0),
    ('stwu', 0xFC000000, 37 << 26, 0x001F0000),
    ('stb', 0xFC000000, 38 << 26, 0),
    ('lhz', 0xFC000000, 40 << 26, 0),
    ('sth', 0xFC000000, 44 << 26, 0),
    ('cmpi', 0xFFE00000, 11 << 26, 0),
    ('cmpli', 0xFFE00000, 10 << 26, 0),
    ('b', 0xFC000002, 18 << 26, 0),
    ('bc', 0xFFE00003, (16 << 26) | (4 << 21), 0),
    ('bc', 0xFFE00003, (16 << 26) | (12 << 21), 0),
    ('bdnz', 0xFFE00003, (16 << 26) | (16 << 21), 0),
    ('blr', 0xFFFFFFFF, 0x4E800020, 0),
    ('bclr-bo12', 0xFFE0FFFF, 0x4D800020, 0),
    ('lwzx', 0xFC0007FF, (31 << 26) | (23 << 1), 0),
    ('cmpl', 0xFFE007FF, (31 << 26) | (32 << 1), 0),
    ('subf', 0xFC0007FF, (31 << 26) | (40 << 1), 0),
    ('lwzux', 0xFC0007FF, (31 << 26) | (55 << 1), 0x001F0000),
    ('stwux', 0xFC0007FF, (31 << 26) | (183 << 1), 0x001F0000),
    ('dcbf', 0xFFE007FF, (31 << 26) | (86 << 1), 0),
    ('stbx', 0xFC0007FF, (31 << 26) | (215 << 1), 0),
    ('add', 0xFC0007FF, (31 << 26) | (266 << 1), 0),
    ('or', 0xFC0007FF, (31 << 26) | (444 << 1), 0),
    ('sync', 0xFFFFFFFF, 0x7C0004AC, 0),
    ('eieio', 0xFFFFFFFF, 0x7C0006AC, 0),
    ('mflr', 0xFC1FFFFF, 0x7C0802A6, 0),
    ('mtlr', 0xFC1FFFFF, 0x7C0803A6, 0),
    ('mtctr', 0xFC1FFFFF, 0x7C0903A6, 0),
    ('mfspr-tbl', 0xFC1FFFFF, (31 << 26) | (12 << 16) | (8 << 11) | (339 << 1), 0),
    ('mfspr-tbu', 0xFC1FFFFF, (31 << 26) | (13 << 16) | (8 << 11) | (339 << 1), 0),
    ('mftb-tbl', 0xFC1FFFFF, (31 << 26) | (12 << 16) | (8 << 11) | (371 << 1), 0),
    ('mftb-tbu', 0xFC1FFFFF, (31 << 26) | (13 << 16) | (8 << 11) | (371 << 1), 0),
)
# step() refuses these encodings when rA equals rD, which no table mask can express.
RA_DISTINCT_FROM_RT = ('lwzux',)
NO_OP_FORMS = {'isync': (19, 150)}
CUT_SEMANTIC_MAX = 5
CUT_TOTAL_MAX = 6
DECLARED_ASM_SEMANTIC_MAX = 4
ITERATION_BUDGET = 3
HARD_ZERO_FIELDS = ('fpu_opcodes', 'undefined_symbols', 'unclassified', 'attribution_missing', 'c_inline_asm')
# Attribution reads OUTPUT section names of the linked product: names beginning with a declared prefix
# are declared assembly, the exact name COMPILED_SECTION is compiled C, anything else holding code is
# unattributable. REQUIRED_SECTIONS must be present and nonempty (a link script that folds declared
# assembly into .text is refused rather than counted as compiled C).
DECLARED_PREFIXES = ('.text.asm', '.vec')
COMPILED_SECTION = '.text'
REQUIRED_SECTIONS = ('.text.asm', '.vec_ext', '.vec_dec')
C_ASM_TOKEN_PATTERN = r'(?<![A-Za-z0-9_])(?:__asm__|__asm|asm|__builtin_ppc[A-Za-z0-9_]*)(?![A-Za-z0-9_])'
# --- frozen counting rule end ---

# --- decoder tables (copied: probe_vi.py; primary and extended opcode, MPC750UM Appendix A) ----

PRIMARY_NAMES = {
    3: 'twi', 7: 'mulli', 8: 'subfic', 10: 'cmpli', 11: 'cmpi', 12: 'addic', 13: 'addic.',
    14: 'addi', 15: 'addis', 16: 'bc', 17: 'sc', 18: 'b', 20: 'rlwimi', 21: 'rlwinm',
    23: 'rlwnm', 24: 'ori', 25: 'oris', 26: 'xori', 27: 'xoris', 28: 'andi.', 29: 'andis.',
    32: 'lwz', 33: 'lwzu', 34: 'lbz', 35: 'lbzu', 36: 'stw', 37: 'stwu', 38: 'stb', 39: 'stbu',
    40: 'lhz', 41: 'lhzu', 42: 'lha', 43: 'lhau', 44: 'sth', 45: 'sthu', 46: 'lmw', 47: 'stmw',
    48: 'lfs', 49: 'lfsu', 50: 'lfd', 51: 'lfdu', 52: 'stfs', 53: 'stfsu', 54: 'stfd', 55: 'stfdu',
}
XL_NAMES = {0: 'mcrf', 16: 'bclr', 50: 'rfi', 33: 'crnor', 129: 'crandc', 150: 'isync',
            193: 'crxor', 225: 'crnand', 257: 'crand', 289: 'creqv', 417: 'crorc',
            449: 'cror', 528: 'bcctr'}
X31_NAMES = {
    0: 'cmp', 4: 'tw', 19: 'mfcr', 20: 'lwarx', 23: 'lwzx', 24: 'slw', 26: 'cntlzw', 28: 'and',
    32: 'cmpl', 54: 'dcbst', 55: 'lwzux', 60: 'andc', 83: 'mfmsr', 86: 'dcbf', 87: 'lbzx',
    119: 'lbzux', 124: 'nor', 144: 'mtcrf', 146: 'mtmsr', 150: 'stwcx.', 151: 'stwx',
    183: 'stwux', 210: 'mtsr', 215: 'stbx', 242: 'mtsrin', 246: 'dcbtst', 247: 'stbux',
    278: 'dcbt', 279: 'lhzx', 284: 'eqv', 306: 'tlbie', 310: 'eciwx', 311: 'lhzux', 316: 'xor',
    339: 'mfspr', 343: 'lhax', 371: 'mftb', 375: 'lhaux', 407: 'sthx', 412: 'orc', 438: 'ecowx',
    439: 'sthux', 444: 'or', 467: 'mtspr', 470: 'dcbi', 476: 'nand', 512: 'mcrxr', 533: 'lswx',
    534: 'lwbrx', 535: 'lfsx', 536: 'srw', 566: 'tlbsync', 567: 'lfsux', 595: 'mfsr',
    597: 'lswi', 598: 'sync', 599: 'lfdx', 631: 'lfdux', 659: 'mfsrin', 661: 'stswx',
    662: 'stwbrx', 663: 'stfsx', 695: 'stfsux', 725: 'stswi', 727: 'stfdx', 759: 'stfdux',
    790: 'lhbrx', 792: 'sraw', 824: 'srawi', 854: 'eieio', 918: 'sthbrx', 922: 'extsh',
    954: 'extsb', 982: 'icbi', 983: 'stfiwx', 1014: 'dcbz',
}
XO31_NAMES = {8: 'subfc', 10: 'addc', 11: 'mulhwu', 40: 'subf', 75: 'mulhw', 104: 'neg',
              136: 'subfe', 138: 'adde', 200: 'subfze', 202: 'addze', 232: 'subfme',
              234: 'addme', 235: 'mullw', 266: 'add', 459: 'divwu', 491: 'divw'}
FP_A_FORMS = {59: frozenset({18, 20, 21, 22, 24, 25, 26, 28, 29, 30, 31}),
              63: frozenset({18, 20, 21, 22, 23, 25, 26, 28, 29, 30, 31})}
WIDTH_LOADS = {8: ('lbz', 'lbzu', 'lbzx', 'lbzux'),
               16: ('lhz', 'lhzu', 'lha', 'lhau', 'lhzx', 'lhzux', 'lhax', 'lhaux', 'lhbrx'),
               32: ('lwz', 'lwzu', 'lwzx', 'lwzux', 'lwbrx', 'lwarx')}
WIDTH_STORES = {8: ('stb', 'stbu', 'stbx', 'stbux'),
                16: ('sth', 'sthu', 'sthx', 'sthux', 'sthbrx'),
                32: ('stw', 'stwu', 'stwx', 'stwux', 'stwbrx', 'stwcx.')}
WIDTH_OF = {}
for _width, _names in WIDTH_LOADS.items():
    WIDTH_OF.update({_name: (str(_width), 'load') for _name in _names})
for _width, _names in WIDTH_STORES.items():
    WIDTH_OF.update({_name: (str(_width), 'store') for _name in _names})


def require(ok, reason):
    """Copied: probe_vi.py require."""
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


# --- classification --------------------------------------------------------------------------

def interpreter_accepts(word):
    for name, mask, value, nonzero in INTERPRETER_AT_PHASE_START:
        if word & mask != value or (nonzero and not word & nonzero):
            continue
        if name in RA_DISTINCT_FROM_RT and (word >> 16) & 31 == (word >> 21) & 31:
            continue
        return True
    return False


def spr_field(word):
    return ((word >> 16) & 31) | (((word >> 11) & 31) << 5)


def is_fpu(word):
    op = word >> 26
    return op in FPU_PRIMARY or (op == 31 and ((word >> 1) & 0x3FF) in FPU_XO31)


def is_time_base(word):
    xo = (word >> 1) & 0x3FF
    return word >> 26 == 31 and xo in TIME_BASE_XOS and spr_field(word) in TIME_BASE_SPRS


def barrier_name(word):
    op, xo = word >> 26, (word >> 1) & 0x3FF
    for name, (bop, bxo) in NO_OP_FORMS.items():
        if op == bop and xo == bxo:
            return name
    return None


def decode(word):
    """Copied: probe_vi.py decode. Return (name, encoding key); unknown encodings are UNKNOWN(...)."""
    op = word >> 26
    rc = word & 1
    xo = (word >> 1) & 0x3FF
    if op == 31:
        if xo in X31_NAMES:
            name = X31_NAMES[xo]
            key = '31/%d.rc%d' % (xo, rc)
            if xo in (339, 371, 467):
                key += '.spr%d' % spr_field(word)
                name += '(%d)' % spr_field(word)
            if xo in (0, 32):
                key += '.crfnz%d.l%d' % (int(bool((word >> 23) & 7)), (word >> 21) & 1)
        elif (xo & 0x1FF) in XO31_NAMES:
            name = XO31_NAMES[xo & 0x1FF] + ('o' if xo >> 9 else '')
            key = '31/%d.oe%d.rc%d' % (xo & 0x1FF, xo >> 9, rc)
        else:
            return 'UNKNOWN(31,%d)' % xo, 'unknown/31/%d' % xo
        if rc and not name.endswith('.'):
            name += '.'
        return name, key
    if op == 19:
        if xo not in XL_NAMES:
            return 'UNKNOWN(19,%d)' % xo, 'unknown/19/%d' % xo
        key = '19/%d.lk%d' % (xo, rc)
        if xo in (16, 528):
            key += '.bo%d' % ((word >> 21) & 31)
        return XL_NAMES[xo] + ('l' if rc and xo in (16, 528) else ''), key
    if op == 16:
        return ('bc' + ('l' if rc else '') + ('a' if word & 2 else ''),
                '16.bo%d.aa%d.lk%d' % ((word >> 21) & 31, (word >> 1) & 1, rc))
    if op == 18:
        return 'b' + ('l' if rc else '') + ('a' if word & 2 else ''), '18.aa%d.lk%d' % ((word >> 1) & 1, rc)
    if op in (10, 11):
        return PRIMARY_NAMES[op], '%d.crfnz%d.res%d.l%d' % (
            op, int(bool((word >> 23) & 7)), (word >> 22) & 1, (word >> 21) & 1)
    if op in (20, 21, 23):
        return PRIMARY_NAMES[op] + ('.' if rc else ''), '%d.rc%d' % (op, rc)
    if op in (59, 63):
        a_form = (word >> 1) & 31
        return 'fpu:%d' % op, ('%d/A%d' % (op, a_form) if a_form in FP_A_FORMS[op] else '%d/%d' % (op, xo))
    if op == 4:
        return 'fpu:4', '4/%d' % xo
    if op in PRIMARY_NAMES:
        return PRIMARY_NAMES[op], '%d' % op
    return 'UNKNOWN(%d)' % op, 'unknown/%d' % op


def classify(word):
    name, key = decode(word)
    if interpreter_accepts(word):
        klass = 'existing'
    elif barrier_name(word):
        klass = 'no-op-class'
    else:
        klass = 'new'
    return name, key, klass


def counts_from_rows(rows):
    counted = [row for row in rows if row['class'] in ('new', 'no-op-class')]
    return (sorted(row['key'] for row in counted), len(counted),
            sum(1 for row in counted if row['class'] == 'new'))


def final_keys(words):
    """Per word (final key, class, name). A refused variant of an accepted encoding is renamed."""
    seen = [classify(word) for word in words]
    existing = {key for (_, key, klass) in seen if klass == 'existing'}
    return [(key + '!refused' if klass != 'existing' and key in existing else key, klass, name)
            for (name, key, klass) in seen]


def analyze(words):
    """Copied: probe_vi.py analyze (time-base words are existing here; the raw list stays informational)."""
    rows = {}
    fpu, unknown, time_base = set(), set(), set()
    barriers = {name: 0 for name in sorted(NO_OP_FORMS)}
    widths = {width: {'load': 0, 'store': 0} for width in ('8', '16', '32')}
    for word, (key, klass, name) in zip(words, final_keys(words)):
        row = rows.setdefault((key, klass), {'key': key, 'name': name, 'count': 0, 'class': klass})
        row['count'] += 1
        hexword = '%08x' % word
        if is_fpu(word):
            fpu.add(hexword)
        if name.startswith('UNKNOWN('):
            unknown.add(hexword)
        if is_time_base(word):
            time_base.add(hexword)
        barrier = barrier_name(word)
        if barrier:
            barriers[barrier] += 1
        placed = WIDTH_OF.get(name.rstrip('.'))
        if placed:
            widths[placed[0]][placed[1]] += 1
    final = sorted(rows.values(), key=lambda row: row['key'])
    new_forms, total, semantic = counts_from_rows(final)
    return {'forms': final, 'new_forms': new_forms, 'new_form_count': total,
            'new_form_count_semantic': semantic, 'fpu_opcodes': sorted(fpu),
            'unclassified': sorted(unknown), 'barriers': barriers,
            'memory_width_forms': widths, 'time_base_words': sorted(time_base),
            'text_words': len(words)}


def section_class(name):
    if any(name.startswith(prefix) for prefix in DECLARED_PREFIXES):
        return 'declared'
    if name == COMPILED_SECTION:
        return 'compiled'
    return None


def analyze_sections(sections):
    """sections: ordered (output section name, words). Analysis of all words plus the attribution of
    every counted word to the output section it sits in."""
    words = [word for _, section_words in sections for word in section_words]
    result = analyze(words)
    keyed = final_keys(words)
    declared, compiled, table, missing, offset = set(), set(), {}, [], 0
    for name, section_words in sections:
        klass = section_class(name)
        counted = 0
        for key, word_class, _ in keyed[offset:offset + len(section_words)]:
            if word_class in ('new', 'no-op-class'):
                counted += 1
            if word_class == 'new' and klass == 'declared':
                declared.add(key)
            elif word_class == 'new' and klass == 'compiled':
                compiled.add(key)
        offset += len(section_words)
        table[name] = {'words': len(section_words), 'counted': counted, 'class': klass or 'unattributed'}
        if section_words and klass is None:
            missing.append('unattributed:' + name)
    for required in REQUIRED_SECTIONS:
        if not table.get(required, {}).get('words'):
            missing.append('missing:' + required)
    result.update({'attribution_missing': sorted(missing), 'section_words': table,
                   'declared_asm_semantic_forms': sorted(declared),
                   'declared_asm_semantic_count': len(declared),
                   'compiled_emergent_semantic_forms': sorted(compiled),
                   'compiled_emergent_semantic_count': len(compiled)})
    return result


def inline_asm_tokens(text):
    """Tokens of the asm-free rule found in C source text with comments stripped."""
    text = re.sub(r'/\*.*?\*/', ' ', text, flags=re.S)
    text = re.sub(r'//[^\n]*', ' ', text)
    return sorted(set(re.findall(C_ASM_TOKEN_PATTERN, text)))


def cut_verdict(report):
    """Pure verdict over a report: (within-cut | over-cut, list of failed bounds)."""
    failed = []
    if report['new_form_count_semantic'] > CUT_SEMANTIC_MAX:
        failed.append('new_form_count_semantic')
    if report['new_form_count'] > CUT_TOTAL_MAX:
        failed.append('new_form_count')
    if report.get('declared_asm_semantic_count', 0) > DECLARED_ASM_SEMANTIC_MAX:
        failed.append('declared_asm_semantic_count')
    failed.extend(field for field in HARD_ZERO_FIELDS if report.get(field))
    if report.get('elf_linked', True) is False and not report['undefined_symbols']:
        failed.append('elf_linked')    # a link failure without a helper symbol is still no product
    return ('over-cut' if failed else 'within-cut'), failed


def margins(report):
    return {'semantic': CUT_SEMANTIC_MAX - report['new_form_count_semantic'],
            'total': CUT_TOTAL_MAX - report['new_form_count'],
            'declared_asm_semantic': DECLARED_ASM_SEMANTIC_MAX - report.get('declared_asm_semantic_count', 0)}


FROZEN_BEGIN = '# --- frozen counting rule begin ---\n'
FROZEN_END = '# --- frozen counting rule end ---'


def frozen_region_text(text):
    match = re.search(r'^' + re.escape(FROZEN_BEGIN) + r'(.*?)^' + re.escape(FROZEN_END) + r'$', text,
                      re.S | re.M)
    require(match is not None, 'frozen region')
    return match.group(1)


def frozen_region_sha():
    return sha(frozen_region_text(Path(__file__).read_text(encoding='utf-8')).encode('utf-8'))


# --- ELF reading (copied: probe_vi.py, bounded) ----------------------------------------------

def read_bounded(path, limit):
    with Path(path).open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'excessive file')
    return data


def cstring(table, offset):
    require(0 <= offset < len(table), 'malformed elf')
    end = table.find(b'\0', offset)
    require(end >= offset, 'malformed elf')
    try:
        return table[offset:end].decode('ascii')
    except UnicodeDecodeError:
        raise ValueError('malformed elf') from None


def parse_elf(data):
    require(52 <= len(data) <= ELF_LIMIT and data[:7] == b'\x7fELF\x01\x02\x01', 'malformed elf')
    (kind, machine, version, entry, phoff, shoff, _, _, phentsize, phnum, shentsize, shnum,
     shstrndx) = struct.unpack_from('>HHIIIIIHHHHHH', data, 16)
    require(kind in (1, 2) and machine == 20 and version == 1, 'malformed elf')
    require(phnum <= 16 and 0 < shnum <= 64 and (phnum == 0 or phentsize == 32) and shentsize == 40,
            'malformed elf')
    segments = [list(struct.unpack_from('>8I', data, phoff + 32 * index)) for index in range(phnum)]
    sections = []
    for index in range(shnum):
        name_offset, kind_, flags, _, offset, size, link, _, _, _ = struct.unpack_from(
            '>10I', data, shoff + 40 * index)
        sections.append({'name_offset': name_offset, 'type': kind_, 'flags': flags, 'offset': offset,
                         'size': size, 'link': link})
    require(shstrndx < len(sections) and sections[shstrndx]['type'] == 3 and
            sections[shstrndx]['offset'] + sections[shstrndx]['size'] <= len(data), 'malformed elf')
    names = data[sections[shstrndx]['offset']:sections[shstrndx]['offset'] + sections[shstrndx]['size']]
    words, code_sections = [], []
    for section in sections:
        if section['type'] == 1 and section['flags'] & 4:
            require(section['size'] % 4 == 0 and section['offset'] + section['size'] <= len(data),
                    'malformed elf')
            count = section['size'] // 4
            section_words = list(struct.unpack_from('>%dI' % count, data, section['offset']))
            words.extend(section_words)
            code_sections.append((cstring(names, section['name_offset']), section_words))
    undefined = set()
    for section in sections:
        if section['type'] != 2:
            continue
        require(section['link'] < len(sections) and section['size'] % 16 == 0 and
                section['size'] <= 16 * 4096 and section['offset'] + section['size'] <= len(data),
                'malformed elf')
        strings = sections[section['link']]
        require(strings['type'] == 3 and strings['offset'] + strings['size'] <= len(data), 'malformed elf')
        table = data[strings['offset']:strings['offset'] + strings['size']]
        for index in range(1, section['size'] // 16):
            name, _, _, info, _, shndx = struct.unpack_from('>IIIBBH', data, section['offset'] + 16 * index)
            if shndx == 0 and info >> 4 in (1, 2):
                symbol = cstring(table, name)
                if symbol:
                    undefined.add(symbol)
    return {'type': kind, 'entry': entry, 'segments': segments, 'words': words,
            'sections': code_sections, 'undefined': sorted(undefined)}


def loader_compatible(segments):
    """Copied: probe_vi.py loader_compatible (the PT_LOAD alignment rule of src/elf.c)."""
    for ptype, offset, vaddr, _, filesz, memsz, _, align in segments:
        if ptype != 1 or not (filesz or memsz):
            continue
        if align > 1 and ((align & (align - 1)) or ((vaddr ^ offset) & (align - 1))):
            return False
    return True


# --- pinned-producer acquisition (copied: producer.py, authenticate before any extraction) -----

def tool_environment():
    return {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}


def run_tool(argv, cwd, env, timeout=30):
    """Copied: producer.py run_tool."""
    with tempfile.TemporaryFile() as output:
        result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, timeout=timeout)
        output.seek(0)
        text = output.read(TOOL_OUTPUT_LIMIT + 1)
    require(len(text) <= TOOL_OUTPUT_LIMIT, 'tool excessive output')
    return result.returncode, text.decode('utf-8', errors='replace')


def resolve_openssl(explicit=None):
    """Copied: producer.py resolve_openssl; the binary must report OpenSSL 3."""
    candidate = explicit or os.environ.get('GAMECUBICLE_OPENSSL') or shutil.which('openssl')
    require(candidate, 'openssl')
    try:
        code, text = run_tool([candidate, 'version'], None, tool_environment())
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError('openssl') from None
    require(code == 0 and text.startswith('OpenSSL 3.'), 'openssl')
    return str(candidate)


def ed25519_verify(openssl, key32, message, signature):
    """Copied: producer.py ed25519_verify."""
    with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-ossl-') as name:
        work = Path(name)
        (work / 'pk.der').write_bytes(DER_PREFIX + key32)
        (work / 'msg').write_bytes(message)
        (work / 'sig').write_bytes(signature)
        code, text = run_tool([openssl, 'pkeyutl', '-verify', '-pubin', '-inkey', 'pk.der',
                               '-keyform', 'DER', '-rawin', '-in', 'msg', '-sigfile', 'sig'],
                              work, tool_environment())
    if code == 0 and 'Signature Verified Successfully' in text:
        return True
    if code == 1 and 'Signature Verification Failure' in text:
        return False
    raise ValueError('openssl')


def decode_base64(text, reason):
    """Copied: producer.py decode_base64 (strict, canonical)."""
    try:
        data = base64.b64decode(text, validate=True)
    except ValueError:
        raise ValueError(reason) from None
    require(base64.b64encode(data).decode('ascii') == text, reason)
    return data


def verify_archive(data, sidecar, pubkey_b64, name, size, sha256_pin, openssl):
    """Copied: producer.py verify. Pure verifier over bytes; the ValueError text is one marker reason."""
    require(len(data) == size, 'archive size')
    require(sha(data) == sha256_pin, 'archive sha256')
    try:
        text = sidecar.decode('ascii')
    except UnicodeDecodeError:
        raise ValueError('sidecar format') from None
    lines = text.split('\n')
    require(len(lines) == 5 and lines[4] == '', 'sidecar format')
    require(lines[0].startswith('untrusted comment: ') and lines[2].startswith('trusted comment: '),
            'sidecar format')
    signature = decode_base64(lines[1], 'sidecar base64')
    global_signature = decode_base64(lines[3], 'sidecar base64')
    require(len(signature) == 74 and len(global_signature) == 64, 'sidecar format')
    public = decode_base64(pubkey_b64, 'public key')
    require(len(public) == 42 and public[:2] == b'Ed', 'public key')
    require(signature[:2] == b'ED', 'signature algorithm')
    require(signature[2:10] == public[2:10], 'key id')
    trusted = lines[2][len('trusted comment: '):]
    parts = trusted.split('\t')
    signed = [part[len('file:'):] for part in parts if part.startswith('file:')]
    require(len(signed) == 1 and signed[0] == name, 'signed filename')
    require(trusted.endswith('\thashed'), 'trusted comment')
    require(ed25519_verify(openssl, public[10:], hashlib.blake2b(data).digest(), signature[10:]),
            'primary signature')
    require(ed25519_verify(openssl, public[10:], signature[10:] + trusted.encode('ascii'),
                           global_signature), 'global signature')
    return {'size': len(data), 'sha256': sha(data), 'key_id': public[2:10].hex(),
            'signed_file': signed[0]}


def real_pins():
    return {'key': TOOLCHAIN['key'], 'name': ARCHIVE_NAME, 'size': TOOLCHAIN['archive_size'],
            'sha256': TOOLCHAIN['archive_sha256'], 'compiler_sha': TOOLCHAIN['compiler_sha256']}


def read_capped(path, limit):
    with Path(path).open('rb') as stream:
        return stream.read(limit + 1)


def load_verified(archive_path, sidecar_path, openssl, pins=None):
    """Copied: producer.py load_verified. Read the archive once (cap size+1), verify those bytes."""
    pins = pins or real_pins()
    data = read_capped(archive_path, pins['size'])
    sidecar = read_capped(sidecar_path, SIDECAR_CAP)
    info = verify_archive(data, sidecar, pins['key'], pins['name'], pins['size'], pins['sha256'], openssl)
    return data, info


def compiler_environment(work):
    """Copied: producer.py compiler_environment (allowlist; nothing ambient is inherited)."""
    work = Path(work)
    home, tmp = work / 'home', work / 'tmp'
    home.mkdir(exist_ok=True)
    tmp.mkdir(exist_ok=True)
    return {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'HOME': str(home), 'TMPDIR': str(tmp),
            'ZIG_GLOBAL_CACHE_DIR': str(work / 'global'), 'ZIG_LOCAL_CACHE_DIR': str(work / 'local')}


def extract_toolchain(data, work, compiler_sha=None, check_version=True, total_limit=TOTAL_LIMIT):
    """Copied: producer.py extract_toolchain. Extract from the already verified bytes only."""
    compiler_sha = compiler_sha or TOOLCHAIN['compiler_sha256']
    work = Path(work)
    tool = work / 'tool'
    tool.mkdir()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:xz') as source:
        members = source.getmembers()
        require(len(members) <= MEMBER_LIMIT and
                sum(member.size for member in members if member.isfile()) <= total_limit,
                'tar member limit')
        for member in members:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and '..' not in path.parts and
                    (member.isfile() or member.isdir()), 'unsafe tar member')
        source.extractall(tool, members=members, filter='data')
    zig = tool / ZIG_DIR / 'zig'
    require(zig.is_file() and not zig.is_symlink(), 'compiler identity')
    require(sha(read_capped(zig, COMPILER_LIMIT)) == compiler_sha, 'compiler identity')
    env = compiler_environment(work)
    if check_version:
        code, text = run_tool([zig, 'version'], work, env)
        require(code == 0 and text.strip() == TOOLCHAIN['release'], 'compiler version')
    return zig, env


# --- report ----------------------------------------------------------------------------------

def pinned_flags():
    flags = list(build_surface.FLAGS)
    require(flags[-4:] == ['-o', 'surface.elf', 'start.s', 'surface.c'], 'pinned argv shape')
    return flags[:-4]


def probe_argv():
    return pinned_flags() + ['-o', PRODUCT_NAME, 'start.s', 'guest.c']


def object_argv():
    compile_only = [item for item in pinned_flags() if not item.startswith('-Wl,') and item != '-nostdlib']
    return compile_only + ['-c', '-o', 'guest.o', 'guest.c']


def producer_identity():
    key = base64.b64decode(TOOLCHAIN['key'], validate=True)
    return {'release': TOOLCHAIN['release'], 'host': TOOLCHAIN['host'],
            'archive_sha256': TOOLCHAIN['archive_sha256'], 'archive_size': TOOLCHAIN['archive_size'],
            'compiler_sha256': TOOLCHAIN['compiler_sha256'], 'frontend': TOOLCHAIN['frontend'],
            'key_id': key[2:10].hex(), 'signed_file': ARCHIVE_NAME,
            'verification': VERIFICATION}


def make_report(sources, product, compatible, analysis, undefined, diagnostic, linked, c_asm):
    report = {'schema': SCHEMA, 'sources': sources, 'argv': probe_argv(),
              'producer': producer_identity(),
              'bounds': {'new_form_count_max': CUT_TOTAL_MAX,
                         'new_form_count_semantic_max': CUT_SEMANTIC_MAX,
                         'declared_asm_semantic_max': DECLARED_ASM_SEMANTIC_MAX},
              'c_inline_asm': c_asm,
              'counting_rule_sha256': frozen_region_sha(),
              'elf_linked': linked, 'forms_source': 'elf' if linked else 'object',
              'product': product, 'loader_compatible': compatible,
              'link_diagnostic': diagnostic, 'undefined_symbols': undefined}
    report.update(analysis)
    verdict, failed = cut_verdict(report)
    report['cut_verdict'] = verdict
    report['cut_failed_bounds'] = failed
    return report


def report_from_elf(sources, elf, c_asm):
    info = parse_elf(elf)
    require(info['type'] == 2, 'malformed elf')
    product = {'name': PRODUCT_NAME, 'size': len(elf), 'sha256': sha(elf), 'entry': info['entry'],
               'segments': info['segments']}
    return make_report(sources, product, loader_compatible(info['segments']),
                       analyze_sections(info['sections']), info['undefined'], None, True, c_asm)


def report_from_object(sources, obj, diagnostic, c_asm):
    info = parse_elf(obj)
    require(info['type'] == 1, 'malformed elf')
    analysis = analyze_sections([(COMPILED_SECTION, info['words'])])
    analysis['attribution_missing'] = []     # no linked product: no output sections to read; the failed link is the bound
    return make_report(sources, None, None, analysis, info['undefined'], diagnostic, False, c_asm)


def canonical(report):
    return (json.dumps(report, indent=2, sort_keys=True) + '\n').encode('ascii')


def strict_json(data):
    require(len(data) <= JSON_LIMIT, 'report format')

    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'report format')
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('report format')

    try:
        return json.loads(data.decode('ascii'), object_pairs_hook=pairs, parse_constant=nonfinite)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError('report format') from None


def source_digests(fixture):
    return {name: sha(read_bounded(fixture / name, SOURCE_LIMIT)) for name in SOURCE_NAMES}


BuildResult = collections.namedtuple('BuildResult', 'object_bytes elf_bytes diagnostic')


def report_from_build(sources, result, c_asm):
    if result.elf_bytes is not None:
        return report_from_elf(sources, result.elf_bytes, c_asm), result.elf_bytes
    return report_from_object(sources, result.object_bytes, result.diagnostic, c_asm), None


def source_inline_asm(fixture):
    text = read_bounded(fixture / SOURCE_NAMES[0], SOURCE_LIMIT).decode('utf-8', 'replace')
    return inline_asm_tokens(text)


PATH_WITHHELD = 'link failed (diagnostic withheld: path-like text)'
ABSOLUTE_PATH_START = re.compile(r"(?<![^\s'\"():;,=<>\[])/\S")
RELATIVE_PATH = re.compile(r"[^\s'\"():;,]*/([^\s'\"():;,/]+)")


def private_directories(*known):
    """Copied: probe_vi.py private_directories (every spelling of directories that must not leak)."""
    found = set()
    for item in known + (ROOT, Path.home(), tempfile.gettempdir()):
        text = str(item)
        found.update((text, os.path.realpath(text)))
    return found


def reduce_paths(line, private=()):
    """Copied: probe_vi.py reduce_paths. Reduce every path in a diagnostic to its basename or withhold it."""
    names = {str(item).rstrip('/') for item in private}
    for prefix in sorted((name for name in names if len(name) > 1), key=len, reverse=True):
        line = line.replace(prefix + '/', '').replace(prefix, '<dir>')
    if ABSOLUTE_PATH_START.search(line):
        return PATH_WITHHELD
    line = RELATIVE_PATH.sub(r'\1', line)
    if '/' in line:
        return PATH_WITHHELD
    return line[:300]


def first_error_line(text, private=()):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    pick = next((line for line in lines if 'error' in line.lower()), lines[0] if lines else 'link failed')
    return reduce_paths(pick, private)


# --- modes -----------------------------------------------------------------------------------

def generate(root, build):
    fixture = Path(root) / FIXTURE_DIR
    sources = source_digests(fixture)
    report, elf = report_from_build(sources, build(fixture), source_inline_asm(fixture))
    (fixture / REPORT_NAME).write_bytes(canonical(report))
    if elf is None:
        (fixture / PRODUCT_NAME).unlink(missing_ok=True)
    else:
        (fixture / PRODUCT_NAME).write_bytes(elf)
    return report


def check(root, require_decision=False):
    """Offline: recompute from committed bytes. Zero producer invocations.

    When gate-decision.json exists (or require_decision is set) every decision pin is verified too."""
    fixture = Path(root) / FIXTURE_DIR
    committed = read_bounded(fixture / REPORT_NAME, JSON_LIMIT)
    report = strict_json(committed)
    require(type(report) is dict, 'report format')
    sources = source_digests(fixture)
    require(report.get('sources') == sources, 'source sha256')
    product_path = fixture / PRODUCT_NAME
    if product_path.exists():
        elf = read_bounded(product_path, ELF_LIMIT)
        product = report.get('product')
        require(type(product) is dict and product.get('sha256') == sha(elf), 'product sha256')
        require(canonical(report_from_elf(sources, elf, source_inline_asm(fixture))) == committed,
                'report mismatch')
        verified_by = 'check'
    else:
        require(report.get('product') is None and report.get('elf_linked') is False, 'product sha256')
        analysis_keys = ('forms', 'new_forms', 'new_form_count', 'new_form_count_semantic',
                         'fpu_opcodes', 'unclassified', 'barriers', 'memory_width_forms',
                         'time_base_words', 'text_words', 'attribution_missing', 'section_words',
                         'declared_asm_semantic_forms', 'declared_asm_semantic_count',
                         'compiled_emergent_semantic_forms', 'compiled_emergent_semantic_count')
        require(all(key in report for key in analysis_keys + ('undefined_symbols', 'link_diagnostic')),
                'report mismatch')
        rows = report['forms']
        require(type(rows) is list and all(
            type(row) is dict and set(row) == {'key', 'name', 'count', 'class'} and
            type(row['class']) is str for row in rows) and
            all(type(report[key]) is int for key in ('new_form_count', 'new_form_count_semantic')) and
            type(report['undefined_symbols']) is list and type(report['link_diagnostic']) is str,
            'report mismatch')
        new_forms, total, semantic = counts_from_rows(rows)
        require(report['new_forms'] == new_forms and report['new_form_count'] == total and
                report['new_form_count_semantic'] == semantic, 'report mismatch')
        expected = make_report(sources, None, None, {key: report[key] for key in analysis_keys},
                               report['undefined_symbols'], report['link_diagnostic'], False,
                               source_inline_asm(fixture))
        require(canonical(expected) == committed, 'report mismatch')
        verified_by = 'rebuild'
    decision_verified = verify_decision_file(fixture, committed, report, sources, require_decision)
    return {'decision_verified': decision_verified,
            'forms_verified_by': verified_by, 'guest_producer_invocations': 0,
            'elf_linked': report['elf_linked'], 'cut_verdict': report['cut_verdict'],
            'cut_failed_bounds': report['cut_failed_bounds'],
            'new_form_count': report['new_form_count'],
            'new_form_count_semantic': report['new_form_count_semantic'],
            'declared_asm_semantic_count': report['declared_asm_semantic_count'],
            'compiled_emergent_semantic_count': report['compiled_emergent_semantic_count'],
            'attribution_missing': report['attribution_missing'],
            'c_inline_asm': report['c_inline_asm'],
            'margins': margins(report), 'report_sha256': sha(committed)}


# --- gate decision record (outside the frozen region) -----------------------------------------

DECISION_NAME = 'gate-decision.json'
DECISION_OUTCOMES = {'within-cut': 'within-cut', 'constrained-reprobed': 'within-cut', 'moved-to-v0.8': 'over-cut'}
DECISION_KEYS = frozenset({
    'schema', 'phase', 'gate', 'outcome', 'date', 'producer', 'freezing_commit', 'probe_report_sha256',
    'probe_elf_sha256', 'deciding_sources_sha256', 'counting_rule_sha256', 'margin', 'compiles_used',
    'earlier_variants'})
MARGIN_KEYS = frozenset({'semantic', 'total', 'declared_asm_semantic', 'emergent_semantic'})
HEX64 = re.compile(r'[0-9a-f]{64}')
HEX40 = re.compile(r'[0-9a-f]{40}')


def decision_margin(report):
    """Margins recorded in the decision: the report margins plus the headroom of emergent semantic
    forms against the semantic cap (the cut has no separate emergent bound)."""
    result = dict(margins(report))
    result['emergent_semantic'] = CUT_SEMANTIC_MAX - report.get('compiled_emergent_semantic_count', 0)
    return result


def verify_decision(decision, committed, report_sha, elf_sha, sources, report, rule_sha):
    """Pure: the decision must equal what the committed report, product and frozen region say."""
    require(type(decision) is dict and set(decision) == DECISION_KEYS, 'decision keys')
    require(canonical(decision) == committed, 'decision format')
    require(decision['schema'] == SCHEMA and decision['phase'] == 19 and decision['gate'] == 'PROBE-01',
            'decision identity')
    require(decision['outcome'] in DECISION_OUTCOMES, 'decision outcome')
    require(DECISION_OUTCOMES[decision['outcome']] == report.get('cut_verdict'), 'decision verdict')
    require(type(decision['freezing_commit']) is str and HEX40.fullmatch(decision['freezing_commit']),
            'decision freezing commit')
    require(decision['probe_report_sha256'] == report_sha, 'decision report sha256')
    require(decision['probe_elf_sha256'] == elf_sha, 'decision product sha256')
    require(decision['deciding_sources_sha256'] == sources, 'decision source sha256')
    require(decision['counting_rule_sha256'] == rule_sha and report.get('counting_rule_sha256') == rule_sha,
            'decision counting rule')
    require(decision['margin'] == decision_margin(report), 'decision margin')
    compiles = decision['compiles_used']
    require(type(compiles) is int and 1 <= compiles <= ITERATION_BUDGET, 'decision compiles')
    earlier = decision['earlier_variants']
    require(type(earlier) is list and len(earlier) == compiles - 1, 'decision earlier variants')
    for variant in earlier:
        require(type(variant) is dict and set(variant) == {'initial_report_sha256', 'initial_elf_sha256',
                                                           'initial_sources_sha256'}, 'decision earlier variants')
    for value in (decision['probe_report_sha256'], decision['probe_elf_sha256'], decision['counting_rule_sha256'],
                  *decision['deciding_sources_sha256'].values()):
        require(type(value) is str and HEX64.fullmatch(value), 'decision pin format')


def verify_decision_file(fixture, report_bytes, report, sources, require_decision):
    path = Path(fixture) / DECISION_NAME
    if not path.exists():
        require(not require_decision, 'decision missing')
        return False
    committed = read_bounded(path, JSON_LIMIT)
    decision = strict_json(committed)
    product = read_bounded(Path(fixture) / PRODUCT_NAME, ELF_LIMIT)
    verify_decision(decision, committed, sha(report_bytes), sha(product), sources, report, frozen_region_sha())
    return True


def compare_frozen_region(old_text, new_text, refreeze_recorded=False):
    """Pure: the sentinel-delimited region of two file texts must be byte-identical."""
    same = frozen_region_text(old_text) == frozen_region_text(new_text)
    require(same or refreeze_recorded, 'frozen region changed')
    return same


def check_frozen_history(root):
    """Explicit, never part of --check: compare the working region with the one at the freezing commit."""
    fixture = Path(root) / FIXTURE_DIR
    decision = strict_json(read_bounded(fixture / DECISION_NAME, JSON_LIMIT))
    commit = decision.get('freezing_commit')
    require(type(commit) is str and HEX40.fullmatch(commit), 'decision freezing commit')
    shown = subprocess.run(['git', '-C', str(root), 'show', commit + ':tools/probe_irq.py'],
                           capture_output=True, timeout=30)
    require(shown.returncode == 0, 'freezing commit unavailable')
    old_text = shown.stdout.decode('utf-8')
    new_text = (Path(root) / 'tools' / 'probe_irq.py').read_text(encoding='utf-8')
    notes = sorted((Path(root) / '.planning' / 'phases').glob('19-*/19-GATE-DECISION.md'))
    refrozen = any(re.search(r'^Refreeze:', note.read_text(encoding='utf-8'), re.M) for note in notes)
    same = compare_frozen_region(old_text, new_text, refrozen)
    return {'frozen_region_identical': same, 'freezing_commit': commit}


def producer_build(archive, sidecar, openssl):
    """Verify the archive, extract the same bytes and run the pinned compile and link."""
    openssl = resolve_openssl(openssl)
    data, info = load_verified(archive, sidecar, openssl)
    identity = producer_identity()
    require(info['size'] == identity['archive_size'] and info['sha256'] == identity['archive_sha256'] and
            info['key_id'] == identity['key_id'] and info['signed_file'] == identity['signed_file'],
            'producer identity')

    def build(fixture):
        with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-') as name:
            work = Path(name)
            zig, env = extract_toolchain(data, work)
            workdir = work / 'build'
            workdir.mkdir()
            private = private_directories(work, workdir, fixture)
            for source in SOURCE_NAMES:
                shutil.copy2(fixture / source, workdir / source)
            code, text = run_tool([zig] + object_argv(), workdir, env, BUILD_TIMEOUT)
            if code != 0:
                print('PROBE_IRQ_DIAG: ' + first_error_line(text, private), file=sys.stderr)
                raise ValueError('compile')
            obj = read_bounded(workdir / 'guest.o', ELF_LIMIT)
            code, text = run_tool([zig] + probe_argv(), workdir, env, BUILD_TIMEOUT)
            if code != 0:
                return BuildResult(obj, None, first_error_line(text, private))
            return BuildResult(obj, read_bounded(workdir / PRODUCT_NAME, ELF_LIMIT), None)

    return build


def rebuild(root, build):
    fixture = Path(root) / FIXTURE_DIR
    committed = read_bounded(fixture / REPORT_NAME, JSON_LIMIT)
    sources = source_digests(fixture)
    report, elf = report_from_build(sources, build(fixture), source_inline_asm(fixture))
    product_path = fixture / PRODUCT_NAME
    if elf is None:
        require(not product_path.exists(), 'product mismatch')
    else:
        require(read_bounded(product_path, ELF_LIMIT) == elf, 'product mismatch')
    require(canonical(report) == committed, 'report mismatch')
    return report


def summary(report):
    return {'elf_linked': report['elf_linked'], 'cut_verdict': report['cut_verdict'],
            'cut_failed_bounds': report['cut_failed_bounds'],
            'new_form_count': report['new_form_count'],
            'new_form_count_semantic': report['new_form_count_semantic'],
            'declared_asm_semantic_count': report['declared_asm_semantic_count'],
            'compiled_emergent_semantic_count': report['compiled_emergent_semantic_count'],
            'attribution_missing': report['attribution_missing'],
            'c_inline_asm': report['c_inline_asm'],
            'margins': margins(report),
            'undefined_symbols': report['undefined_symbols'],
            'report_sha256': sha(canonical(report))}


# --- offline self-test (scaffolding copied: probe_vi.py self_test) -----------------------------

def enc_d(op, rt, ra, imm):
    return (op << 26) | (rt << 21) | (ra << 16) | (imm & 0xFFFF)


def enc_x(op, rt, ra, rb, xo, rc=0):
    return (op << 26) | (rt << 21) | (ra << 16) | (rb << 11) | (xo << 1) | rc


def enc_xfx(rt, spr, xo):
    return (31 << 26) | (rt << 21) | ((((spr & 31) << 5) | (spr >> 5)) << 11) | (xo << 1)


def build_elf_sections(kind, sections, symbols=(), align=4):
    """Hand-built big-endian ELF32 (2 executable or 1 relocatable) with one named executable
    section per (name, vaddr, words) entry. Adapted from probe_vi.py build_elf."""
    names = b'\0'
    name_offsets = []
    for name, _, _ in sections:
        name_offsets.append(len(names))
        names += name.encode('ascii') + b'\0'
    symtab_name, strtab_name, shstrtab_name = len(names), len(names) + 8, len(names) + 16
    names += b'.symtab\0.strtab\0.shstrtab\0'
    strtab = b'\0'
    entries = [struct.pack('>IIIBBH', 0, 0, 0, 0, 0, 0)]
    for symbol, defined in symbols:
        entries.append(struct.pack('>IIIBBH', len(strtab), 0, 0, 0x10 if not defined else 0x12, 0,
                                   1 if defined else 0))
        strtab += symbol.encode('ascii') + b'\0'
    symtab = b''.join(entries)
    phnum = len(sections) if kind == 2 else 0
    cursor = 52 + 32 * phnum
    blobs, offsets = [], []
    for _, _, words in sections:
        blob = struct.pack('>%dI' % len(words), *words)
        offsets.append(cursor)
        blobs.append(blob)
        cursor += len(blob)
    shstr_offset = cursor
    cursor += len(names)
    strtab_offset = cursor
    cursor += len(strtab)
    cursor += (-cursor) % 4
    symtab_offset = cursor
    cursor += len(symtab)
    shdr_offset = cursor
    headers = [(0,) * 10]
    for (name, vaddr, words), name_offset, offset in zip(sections, name_offsets, offsets):
        headers.append((name_offset, 1, 6, vaddr, offset, 4 * len(words), 0, 0, 4, 0))
    symtab_index = len(headers)
    headers.append((symtab_name, 2, 0, 0, symtab_offset, len(symtab), symtab_index + 1, 1, 4, 16))
    headers.append((strtab_name, 3, 0, 0, strtab_offset, len(strtab), 0, 0, 1, 0))
    headers.append((shstrtab_name, 3, 0, 0, shstr_offset, len(names), 0, 0, 1, 0))
    entry = sections[0][1] if kind == 2 and sections else 0
    header = b'\x7fELF\x01\x02\x01' + b'\0' * 9 + struct.pack(
        '>HHIIIIIHHHHHH', kind, 20, 1, entry, 52 if kind == 2 else 0, shdr_offset, 0, 52,
        32 if kind == 2 else 0, phnum, 40, len(headers), len(headers) - 1)
    image = header
    for (_, vaddr, words), offset in zip(sections, offsets):
        if kind == 2:
            image += struct.pack('>8I', 1, offset, vaddr, vaddr, 4 * len(words), 4 * len(words), 5, align)
    for blob in blobs:
        image += blob
    image += names + strtab
    image += b'\0' * ((-len(image)) % 4) + symtab
    image += b''.join(struct.pack('>10I', *section) for section in headers)
    return image


def build_elf(kind, words, symbols=(), align=4, vaddr=0x80003100):
    """Single-section form (named .text) of build_elf_sections."""
    return build_elf_sections(kind, [(COMPILED_SECTION, vaddr, words)], symbols, align)


class SelfTestFailure(Exception):
    pass


def expect(actual, wanted, label):
    if actual != wanted:
        raise SelfTestFailure('%s: got %r wanted %r' % (label, actual, wanted))


def expect_marker(action, marker, label):
    try:
        action()
    except ValueError as error:
        expect(str(error), marker, label)
        return
    raise SelfTestFailure('%s: no refusal, wanted %r' % (label, marker))


def synthetic_root(base, name):
    root = Path(base) / name
    fixture = root / FIXTURE_DIR
    fixture.mkdir(parents=True)
    for source in SOURCE_NAMES:
        (fixture / source).write_bytes(('placeholder %s\n' % source).encode('ascii'))
    return root


def synthetic_report(semantic, noop, **extra):
    report = {'new_form_count_semantic': semantic, 'new_form_count': semantic + noop,
              'fpu_opcodes': [], 'undefined_symbols': [], 'unclassified': [],
              'attribution_missing': [], 'c_inline_asm': [], 'declared_asm_semantic_count': 0}
    report.update(extra)
    return report


def self_test():
    addi = enc_d(14, 3, 0, 1)
    sth = enc_d(44, 3, 4, 2)
    lhz = enc_d(40, 3, 4, 2)
    stb = enc_d(38, 3, 4, 2)
    andi_dot = enc_d(28, 3, 4, 0x20)
    fmuls = (59 << 26) | (1 << 21) | (2 << 16) | (3 << 6) | (25 << 1)
    mfspr_tbl = enc_xfx(3, 268, 339)
    mfspr_tbu = enc_xfx(3, 269, 339)
    mftb_tbl = enc_xfx(3, 268, 371)
    mftb_tbu = enc_xfx(3, 269, 371)
    mflr = enc_xfx(0, 8, 339)
    mfctr = enc_xfx(3, 9, 339)
    mfspr_other = enc_xfx(3, 270, 339)
    sync = enc_x(31, 0, 0, 0, 598)
    eieio = enc_x(31, 0, 0, 0, 854)
    isync = (19 << 26) | (150 << 1)
    dcbf = enc_x(31, 0, 4, 5, 86)
    or_ = enc_x(31, 3, 4, 5, 444)
    stbx = enc_x(31, 3, 4, 5, 215)
    cmpl = enc_x(31, 0, 4, 5, 32)
    subf = enc_x(31, 3, 4, 5, 40)
    lwzux = enc_x(31, 3, 4, 5, 55)
    rlwinm_rc = enc_x(21, 3, 4, 0, 0) | 1
    bclr_cond = (19 << 26) | (12 << 21) | (16 << 1)
    blr = 0x4E800020
    results = []

    def case(name):
        def register(function):
            results.append((name, function))
            return function
        return register

    @case('existing_forms_classed_existing')
    def _():
        expect(classify(addi)[2], 'existing', 'addi')
        expect(classify(mflr)[2], 'existing', 'mflr')
        expect(classify(blr)[2], 'existing', 'blr')
        expect(classify(enc_d(37, 1, 1, -16))[2], 'existing', 'stwu ra!=0')
        expect(classify(enc_d(37, 1, 0, -16))[2], 'new', 'stwu ra=0')

    @case('earlier_milestone_forms_classed_existing')
    def _():
        for label, word in (('andi.', andi_dot), ('or', or_), ('sth', sth), ('lhz', lhz), ('stb', stb),
                            ('stbx', stbx), ('cmpl', cmpl), ('subf', subf), ('lwzux', lwzux),
                            ('sync', sync), ('eieio', eieio), ('dcbf', dcbf)):
            expect(classify(word)[2], 'existing', label)
        expect(classify(enc_x(31, 4, 4, 5, 55))[2], 'new', 'lwzux ra==rt refused by step()')
        expect(classify(enc_x(31, 3, 0, 5, 55))[2], 'new', 'lwzux ra=0 refused by step()')
        expect(classify(enc_x(31, 0, 4, 5, 32) | (1 << 21))[2], 'new', 'cmpl L=1 refused')
        expect(classify(enc_x(31, 1, 4, 5, 86))[2], 'new', 'dcbf reserved rD bits refused')

    @case('forms_added_after_the_v06_freeze_classed_existing')
    def _():
        rlwimi = (20 << 26) | (3 << 21) | (4 << 16) | (5 << 11) | (6 << 6) | (7 << 1)
        stwux = enc_x(31, 3, 4, 5, 183)
        expect(classify(rlwimi)[2], 'existing', 'rlwimi Rc 0')
        expect(classify(rlwimi | 1)[2], 'new', 'rlwimi Rc 1 refused')
        expect(classify(stwux)[2], 'existing', 'stwux ra!=0')
        expect(classify(enc_x(31, 3, 0, 5, 183))[2], 'new', 'stwux ra=0 refused')
        expect(classify(stwux | 1)[2], 'new', 'stwux Rc refused')
        for bi in range(32):
            expect(classify(bclr_cond | (bi << 16))[2], 'existing', 'bclr BO 12 BI %d' % bi)

    @case('time_base_spellings_classed_existing')
    def _():
        for label, word in (('mfspr tbl', mfspr_tbl), ('mfspr tbu', mfspr_tbu),
                            ('mftb tbl', mftb_tbl), ('mftb tbu', mftb_tbu)):
            expect(classify(word)[2], 'existing', label)
        expect(classify(mfspr_other)[2], 'new', 'other SPR number')
        expect(classify(mfctr)[2], 'new', 'mfctr is not an accepted SPR move')
        analysis = analyze([mfspr_tbl, mftb_tbu, sth])
        expect(analysis['time_base_words'], sorted(['%08x' % mfspr_tbl, '%08x' % mftb_tbu]), 'raw words')
        expect((analysis['new_form_count'], analysis['new_form_count_semantic']), (0, 0), 'counts')

    @case('new_forms_classed_new')
    def _():
        expect(classify(enc_d(34, 3, 4, 2)), ('lbz', '34', 'new'), 'lbz')
        expect(classify(rlwinm_rc)[2], 'new', 'rlwinm record form')
        expect(classify(bclr_cond | 1)[2], 'new', 'conditional bclr with LK')
        expect(classify(bclr_cond ^ (4 << 21))[2], 'new', 'bclr BO 8')
        expect(classify(bclr_cond | (1 << 11))[2], 'new', 'bclr BH nonzero')
        expect(classify(enc_d(7, 3, 4, 3))[2], 'new', 'mulli')

    @case('isync_noop_class_counted_in_total_only')
    def _():
        analysis = analyze([isync, lhz, andi_dot])
        expect(classify(isync)[2], 'no-op-class', 'isync')
        expect((analysis['new_form_count'], analysis['new_form_count_semantic']), (1, 0), 'counts')
        expect(analysis['barriers'], {'isync': 1}, 'barriers')

    @case('fpu_word_listed')
    def _():
        expect(analyze([fmuls, addi])['fpu_opcodes'], ['%08x' % fmuls], 'fmuls')
        expect(analyze([enc_x(31, 1, 2, 3, 535)])['fpu_opcodes'], ['%08x' % enc_x(31, 1, 2, 3, 535)], 'lfsx')

    @case('cut_verdict_boundaries')
    def _():
        expect(cut_verdict(synthetic_report(5, 1)), ('within-cut', []), '5 semantic + 1 no-op')
        expect(cut_verdict(synthetic_report(6, 0)), ('over-cut', ['new_form_count_semantic']), '6 semantic')
        expect(cut_verdict(synthetic_report(5, 2)), ('over-cut', ['new_form_count']), '7 total')
        expect(cut_verdict(synthetic_report(0, 0, fpu_opcodes=['x']))[0], 'over-cut', 'fpu hard zero')
        expect(cut_verdict(synthetic_report(0, 0, undefined_symbols=['__udivdi3']))[1],
               ['undefined_symbols'], 'helper hard zero')
        expect(cut_verdict(synthetic_report(0, 0, unclassified=['x']))[1], ['unclassified'], 'unknown hard zero')
        expect(cut_verdict(synthetic_report(0, 0, elf_linked=False))[1], ['elf_linked'], 'link failure')
        expect(cut_verdict(synthetic_report(0, 0, declared_asm_semantic_count=4))[0], 'within-cut', '4 declared')
        expect(cut_verdict(synthetic_report(0, 0, declared_asm_semantic_count=5)),
               ('over-cut', ['declared_asm_semantic_count']), '5 declared')
        expect(cut_verdict(synthetic_report(0, 0, attribution_missing=['missing:.text.asm']))[1],
               ['attribution_missing'], 'attribution hard zero')
        expect(cut_verdict(synthetic_report(0, 0, c_inline_asm=['asm']))[1], ['c_inline_asm'], 'inline asm hard zero')
        expect(margins(synthetic_report(5, 1)), {'semantic': 0, 'total': 0, 'declared_asm_semantic': 4},
               'zero margin')
        expect(margins(synthetic_report(4, 1, declared_asm_semantic_count=3)),
               {'semantic': 1, 'total': 1, 'declared_asm_semantic': 1}, 'positive margin')

    @case('frozen_constants_pinned')
    def _():
        expect((CUT_SEMANTIC_MAX, CUT_TOTAL_MAX, DECLARED_ASM_SEMANTIC_MAX, ITERATION_BUDGET, FIXTURE_DIR),
               (5, 6, 4, 3, 'fixtures/irq-probe'), 'constants')
        expect(HARD_ZERO_FIELDS, ('fpu_opcodes', 'undefined_symbols', 'unclassified', 'attribution_missing',
                                  'c_inline_asm'), 'hard zeros')
        expect((DECLARED_PREFIXES, COMPILED_SECTION, REQUIRED_SECTIONS),
               (('.text.asm', '.vec'), '.text', ('.text.asm', '.vec_ext', '.vec_dec')), 'attribution constants')
        expect(all(interpreter_accepts(word) for word in (0x7C0004AC, 0x7C0006AC, blr)), True, 'barriers/blr')
        region = frozen_region_text(Path(__file__).read_text(encoding='utf-8'))
        for name in ('FIXTURE_DIR', 'SOURCE_NAMES', 'INTERPRETER_AT_PHASE_START', 'NO_OP_FORMS',
                     'CUT_SEMANTIC_MAX', 'CUT_TOTAL_MAX', 'DECLARED_ASM_SEMANTIC_MAX', 'ITERATION_BUDGET',
                     'HARD_ZERO_FIELDS', 'DECLARED_PREFIXES', 'COMPILED_SECTION', 'REQUIRED_SECTIONS',
                     'C_ASM_TOKEN_PATTERN'):
            expect(re.search(r'^' + name + r'\s*=', region, re.M) is not None, True, 'in region: ' + name)

    @case('relocatable_with_helper_symbol_unlinked_report')
    def _():
        obj = build_elf(1, [addi, enc_d(18, 0, 0, 0) | 1, blr], [('__udivdi3', False), ('probe_main', True)])
        info = parse_elf(obj)
        expect(info['undefined'], ['__udivdi3'], 'undefined symbols')
        report = report_from_object({name: '0' * 64 for name in SOURCE_NAMES}, obj, 'undefined symbol: __udivdi3', [])
        expect((report['elf_linked'], report['forms_source'], report['product']), (False, 'object', None), 'state')
        expect(report['undefined_symbols'], ['__udivdi3'], 'report undefined')
        expect(report['cut_failed_bounds'], ['undefined_symbols'], 'helper bound')

    @case('misaligned_pt_load_not_loader_compatible')
    def _():
        expect(loader_compatible(parse_elf(build_elf(2, [addi, blr], align=32))['segments']), False, 'align 32')
        expect(loader_compatible(parse_elf(build_elf(2, [addi, blr], align=4))['segments']), True, 'align 4')
        expect(loader_compatible(parse_elf(build_elf(2, [addi, blr], align=24))['segments']), False, 'align 24')

    @case('malformed_elf_refused')
    def _():
        expect_marker(lambda: parse_elf(b'\x7fELF'), 'malformed elf', 'short')
        good = build_elf(2, [addi, blr])
        try:
            parse_elf(good[:70])
        except struct.error:
            pass
        else:
            raise SelfTestFailure('truncated header table not refused')

    @case('planted_over_cut_report_fails_the_bound')
    def _():
        words = [sth, lhz, stb, andi_dot, enc_d(34, 3, 4, 2), enc_d(7, 3, 4, 3), enc_d(26, 3, 4, 1),
                 enc_d(25, 3, 4, 1), enc_d(29, 3, 4, 1)]
        analysis = analyze(words)
        expect((analysis['new_form_count'], analysis['new_form_count_semantic']), (5, 5), 'five new forms')
        expect(cut_verdict(dict(analysis, undefined_symbols=[]))[0], 'within-cut', 'five is within the cut')
        words = words + [enc_d(34, 3, 4, 2), rlwinm_rc]
        analysis = analyze(words)
        expect(analysis['new_form_count_semantic'], 6, 'planted semantic overrun')
        report = report_from_elf({name: '0' * 64 for name in SOURCE_NAMES}, build_elf(2, words, [('p', True)]), [])
        expect(report['cut_verdict'], 'over-cut', 'verdict')
        expect('new_form_count_semantic' in report['cut_failed_bounds'], True, 'failed bound named')

    @case('generate_check_and_mutation_controls')
    def _():
        words = [addi, sth, mflr, sync, mfspr_tbl, enc_d(34, 3, 4, 2), blr]
        elf = build_elf(2, words, [('probe_main', True)])
        with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-irq-selftest-') as base:
            root = synthetic_root(base, 'linked')
            fixture = root / FIXTURE_DIR
            stale = fixture / PRODUCT_NAME
            report = generate(root, lambda fixture_: BuildResult(None, elf, None))
            expect((report['elf_linked'], report['forms_source'], report['new_form_count']), (True, 'elf', 1), 'report')
            expect(report['new_form_count_semantic'], 1, 'semantic')
            expect(report['loader_compatible'], True, 'loader')
            expect(report['producer']['key_id'], base64.b64decode(TOOLCHAIN['key'])[2:10].hex(), 'key id')
            expect(report['counting_rule_sha256'], frozen_region_sha(), 'rule digest')
            result = check(root)
            expect((result['forms_verified_by'], result['guest_producer_invocations']), ('check', 0), 'check result')
            expect(result['margins'], {'semantic': 4, 'total': 5, 'declared_asm_semantic': 4}, 'margins')
            expect(report['attribution_missing'], ['missing:.text.asm', 'missing:.vec_dec', 'missing:.vec_ext'],
                   'single .text product is refused')
            mutated = Path(base) / 'mutated'
            shutil.copytree(root, mutated)
            path = mutated / FIXTURE_DIR / REPORT_NAME
            path.write_bytes(path.read_bytes().replace(b'"new_form_count": 1', b'"new_form_count": 2'))
            expect_marker(lambda: check(mutated), 'report mismatch', 'edited count')
            mutated = Path(base) / 'product'
            shutil.copytree(root, mutated)
            path = mutated / FIXTURE_DIR / PRODUCT_NAME
            raw = bytearray(path.read_bytes())
            raw[104] ^= 1
            path.write_bytes(bytes(raw))
            expect_marker(lambda: check(mutated), 'product sha256', 'flipped product byte')
            mutated = Path(base) / 'source'
            shutil.copytree(root, mutated)
            path = mutated / FIXTURE_DIR / 'guest.c'
            path.write_bytes(path.read_bytes() + b' ')
            expect_marker(lambda: check(mutated), 'source sha256', 'edited source byte')
            # unlinked state: stale product removed, check verified by rebuild, mutations refused
            obj = build_elf(1, [addi, enc_d(34, 3, 4, 2), enc_d(18, 0, 0, 0) | 1], [('__udivdi3', False)])
            report = generate(root, lambda fixture_: BuildResult(obj, None, 'undefined symbol: __udivdi3'))
            expect(stale.exists(), False, 'stale product removed')
            expect(report['cut_failed_bounds'], ['undefined_symbols'], 'link failure fails the bound')
            result = check(root)
            expect((result['forms_verified_by'], result['elf_linked']), ('rebuild', False), 'unlinked check')
            mutated = Path(base) / 'unlinked'
            shutil.copytree(root, mutated)
            path = mutated / FIXTURE_DIR / REPORT_NAME
            path.write_bytes(path.read_bytes().replace(b'"new_form_count": 1', b'"new_form_count": 2'))
            expect_marker(lambda: check(mutated), 'report mismatch', 'unlinked edited count')
            (mutated / FIXTURE_DIR / PRODUCT_NAME).write_bytes(elf)
            expect_marker(lambda: check(mutated), 'product sha256', 'stale product beside unlinked report')

    @case('link_failure_without_helper_is_a_failed_bound')
    def _():
        obj = build_elf(1, [addi, blr], [('probe_main', True)])
        report = report_from_object({name: '0' * 64 for name in SOURCE_NAMES}, obj, 'link failed', [])
        expect((report['elf_linked'], report['undefined_symbols']), (False, []), 'state')
        expect(report['cut_failed_bounds'], ['elf_linked'], 'link failure bound')

    mtmsr = enc_x(31, 3, 0, 0, 146)
    mfmsr = enc_x(31, 3, 0, 0, 83)
    rfi = (19 << 26) | (50 << 1)
    mtdec = enc_xfx(3, 22, 467)
    mfdec = enc_xfx(3, 22, 339)
    mtsprg0 = enc_xfx(3, 272, 467)
    lbz = enc_d(34, 3, 4, 2)
    mulli = enc_d(7, 3, 4, 3)
    xori = enc_d(26, 3, 4, 1)
    oris = enc_d(25, 3, 4, 1)
    andis = enc_d(29, 3, 4, 1)
    b_plain = enc_d(18, 0, 0, 0)
    five_new = [lbz, mulli, xori, oris, andis]

    def product(vec_ext, vec_dec, asm, compiled, merged=False):
        sections = [('.vec_ext', 0x80000500, vec_ext), ('.vec_dec', 0x80000900, vec_dec)]
        if merged:
            sections.append(('.text', 0x80003100, asm + compiled))
        else:
            sections.extend([('.text.asm', 0x80003100, asm), ('.text', 0x80004000, compiled)])
        return report_from_elf({name: '0' * 64 for name in SOURCE_NAMES},
                               build_elf_sections(2, sections, [('p', True)]), [])

    @case('decoder_names_privileged_forms')
    def _():
        expect((classify(mtmsr)[0], classify(rfi)[0], classify(mfmsr)[0]), ('mtmsr', 'rfi', 'mfmsr'), 'names')
        expect(classify(mtdec)[:2], ('mtspr(22)', '31/467.rc0.spr22'), 'mtspr dec')
        expect(classify(mfdec)[:2], ('mfspr(22)', '31/339.rc0.spr22'), 'mfspr dec')
        expect(analyze([mtmsr, rfi, mtdec, mfdec, mtsprg0, mfmsr])['unclassified'], [], 'no unclassified')
        expect(analyze([mtmsr, rfi, mtdec, mfdec, mtsprg0, mfmsr])['new_form_count_semantic'], 6, 'each spr its own key')

    @case('five_compiled_semantic_forms_accepted_sixth_refused')
    def _():
        asm = [mtmsr, rfi, mtdec, blr]
        report = product([b_plain], [b_plain], asm, five_new + [addi])
        expect((report['new_form_count_semantic'], report['compiled_emergent_semantic_count'],
                report['declared_asm_semantic_count']), (5 + 3, 5, 3), 'counts before the cut')
        # the union is eight forms here, so use a product whose declared forms are inside the compiled set
        report = product([b_plain], [b_plain], [blr], five_new)
        expect((report['cut_verdict'], report['cut_failed_bounds']), ('within-cut', []), 'five compiled accepted')
        report = product([b_plain], [b_plain], [blr], five_new + [enc_d(14 + 33, 3, 4, 1)])
        expect(report['new_form_count_semantic'], 6, 'sixth form')
        expect((report['cut_verdict'], report['cut_failed_bounds']), ('over-cut', ['new_form_count_semantic']),
               'sixth compiled refused')

    @case('declared_assembly_count_five_refused')
    def _():
        five_declared = [mtmsr, rfi, mtdec, mfdec, mfmsr]
        report = product([b_plain], [b_plain], five_declared, [addi])
        expect((report['declared_asm_semantic_count'], report['compiled_emergent_semantic_count']), (5, 0), 'counts')
        expect((report['cut_verdict'], report['cut_failed_bounds']),
               ('over-cut', ['declared_asm_semantic_count']), 'five declared refused')
        report = product([b_plain], [b_plain], five_declared[:4], [addi])
        expect((report['declared_asm_semantic_count'], report['cut_verdict']), (4, 'within-cut'), 'four declared')

    @case('vector_sections_attributed_as_declared')
    def _():
        report = product([mtmsr], [rfi], [blr], [addi])
        expect(report['declared_asm_semantic_forms'], ['19/50.lk0', '31/146.rc0'], 'declared keys')
        expect(report['compiled_emergent_semantic_count'], 0, 'nothing compiled')
        expect(report['section_words']['.vec_ext'], {'words': 1, 'counted': 1, 'class': 'declared'}, 'vec_ext row')
        expect(report['attribution_missing'], [], 'attribution present')

    @case('declared_assembly_attribution_reads_the_output_section')
    def _():
        asm, compiled = [mtmsr, rfi, mtdec, blr], [addi, lbz]
        split = product([b_plain], [b_plain], asm, compiled)
        expect((split['attribution_missing'], split['declared_asm_semantic_count'],
                split['compiled_emergent_semantic_count']), ([], 3, 1), 'distinct .text.asm is declared assembly')
        merged = product([b_plain], [b_plain], asm, compiled, merged=True)
        expect(merged['attribution_missing'], ['missing:.text.asm'], 'merged product')
        expect(merged['declared_asm_semantic_count'], 0, 'merged words are not declared')
        expect(merged['compiled_emergent_semantic_count'], 4, 'merged words were not attributed away silently')
        expect(('attribution_missing' in merged['cut_failed_bounds'], merged['cut_verdict']), (True, 'over-cut'),
               'merged product refused')
        stray = report_from_elf({name: '0' * 64 for name in SOURCE_NAMES}, build_elf_sections(
            2, [('.vec_ext', 0x80000500, [b_plain]), ('.vec_dec', 0x80000900, [b_plain]),
                ('.text.asm', 0x80003100, [blr]), ('.text.start', 0x80003200, [addi])], [('p', True)]), [])
        expect(stray['attribution_missing'], ['unattributed:.text.start'], 'unnamed code section refused')

    @case('inline_asm_tokens_refused')
    def _():
        expect(inline_asm_tokens('void f(void) { asm volatile("eieio"); }'), ['asm'], 'asm')
        expect(inline_asm_tokens('__asm__ volatile("sync");'), ['__asm__'], '__asm__')
        expect(inline_asm_tokens('x = __builtin_ppc_mftb();'), ['__builtin_ppc_mftb'], 'builtin ppc')
        expect(inline_asm_tokens('/* asm in a comment */ // __asm__ too\nint casm, asm_count;'), [], 'false positives')
        with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-irq-selftest-') as base:
            root = synthetic_root(base, 'asm')
            (root / FIXTURE_DIR / 'guest.c').write_text('int x;\n__asm__ volatile("sync");\n')
            expect(source_inline_asm(root / FIXTURE_DIR), ['__asm__'], 'source scan')
            elf = build_elf_sections(2, [('.vec_ext', 0x80000500, [b_plain]), ('.vec_dec', 0x80000900, [b_plain]),
                                         ('.text.asm', 0x80003100, [blr]), ('.text', 0x80004000, [addi])],
                                     [('p', True)])
            report = generate(root, lambda fixture_: BuildResult(None, elf, None))
            expect((report['c_inline_asm'], report['cut_failed_bounds']), (['__asm__'], ['c_inline_asm']), 'hard zero')
            expect(check(root)['c_inline_asm'], ['__asm__'], 'check recomputes the scan')
            (root / FIXTURE_DIR / 'guest.c').write_text('int x;\n')
            expect_marker(lambda: check(root), 'source sha256', 'edited source')

    @case('empty_root_refused')
    def _():
        with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-irq-selftest-') as base:
            (Path(base) / FIXTURE_DIR).mkdir(parents=True)
            try:
                check(base)
            except (OSError, ValueError):
                return
            raise SelfTestFailure('empty fixture directory passed --check')

    @case('archive_pins_refuse_wrong_bytes')
    def _():
        pins = real_pins()
        expect(pins['sha256'], build_surface.ARCHIVE_SHA, 'pin source')
        expect(pins['size'], TOOLCHAIN['archive_size'], 'pin size')
        expect_marker(lambda: verify_archive(b'x', b'', pins['key'], pins['name'], pins['size'], pins['sha256'], 'x'),
                      'archive size', 'short archive')
        expect_marker(lambda: verify_archive(b'x' * pins['size'], b'', pins['key'], pins['name'], pins['size'],
                                             pins['sha256'], 'x'), 'archive sha256', 'wrong digest')
        expect_marker(lambda: decode_base64('AAA', 'sidecar base64'), 'sidecar base64', 'non canonical base64')
        with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-irq-selftest-') as base:
            (Path(base) / 'a').write_bytes(b'not an archive')
            (Path(base) / 'a.minisig').write_bytes(b'')
            expect_marker(lambda: load_verified(Path(base) / 'a', Path(base) / 'a.minisig', 'x'),
                          'archive size', 'load_verified wrong size')

    @case('diagnostic_paths_reduced')
    def _():
        line = first_error_line('note\nld.lld: error: undefined symbol: __udivdi3 in /private/var/x/y/guest.o:(probe_main)\n',
                                ('/private/var/x/y',))
        expect('/' in line, False, 'no slash')
        expect(line, 'ld.lld: error: undefined symbol: __udivdi3 in guest.o:(probe_main)', 'basename')
        expect(reduce_paths('error: cannot open build/start.s: No such file'),
               'error: cannot open start.s: No such file', 'relative path')

    @case('diagnostic_spaced_paths_fail_closed')
    def _():
        spaced = '/Users/Jane Doe/tmp/gamecubicle-probe-ab12'
        text = 'ld.lld: error: cannot open %s/build/start.s: No such file' % spaced
        known = first_error_line(text, (spaced, spaced + '/build'))
        expect(known, 'ld.lld: error: cannot open start.s: No such file', 'known spaced directory')
        for unknown in (text, 'error: bad input /Users/Jane Doe/other/x.o', 'error: in /opt/tool/a.o:(f)'):
            line = first_error_line(unknown)
            expect(line, PATH_WITHHELD, 'unknown absolute path: ' + unknown)
            expect(('Jane' in line, '/' in line), (False, False), 'no leaked component')
        expect(first_error_line('error: not a directory a/b/', ()), PATH_WITHHELD, 'trailing slash residue')
        expect(set(private_directories('/x y/z')) >= {'/x y/z', str(Path.home()), str(ROOT)}, True, 'private set')

    def good_decision_context():
        report = {'cut_verdict': 'within-cut', 'new_form_count_semantic': 3, 'new_form_count': 3,
                  'declared_asm_semantic_count': 3, 'compiled_emergent_semantic_count': 0,
                  'counting_rule_sha256': 'c' * 64}
        sources = {'guest.c': 'a' * 64, 'link.ld': 'b' * 64, 'start.s': 'd' * 64}
        decision = {'schema': SCHEMA, 'phase': 19, 'gate': 'PROBE-01', 'outcome': 'within-cut',
                    'date': '2026-01-01', 'producer': 'x', 'freezing_commit': 'e' * 40,
                    'probe_report_sha256': '1' * 64, 'probe_elf_sha256': '2' * 64,
                    'deciding_sources_sha256': dict(sources), 'counting_rule_sha256': 'c' * 64,
                    'margin': decision_margin(report), 'compiles_used': 1, 'earlier_variants': []}
        return decision, report, sources

    def run_decision(decision, report, sources, rule='c' * 64):
        verify_decision(decision, canonical(decision), '1' * 64, '2' * 64, sources, report, rule)

    def drift(value):
        return value[:-1] + ('0' if value[-1] != '0' else '1')

    @case('decision_pins_and_mutations')
    def _():
        decision, report, sources = good_decision_context()
        run_decision(decision, report, sources)
        expect(decision['margin'], {'semantic': 2, 'total': 3, 'declared_asm_semantic': 1,
                                    'emergent_semantic': 5}, 'margin')
        for key, marker in (('probe_report_sha256', 'decision report sha256'),
                            ('probe_elf_sha256', 'decision product sha256'),
                            ('counting_rule_sha256', 'decision counting rule')):
            mutated = dict(decision)
            mutated[key] = drift(decision[key])
            expect_marker(lambda: run_decision(mutated, report, sources), marker, key + ' drift')
        mutated = dict(decision)
        mutated['deciding_sources_sha256'] = dict(sources, **{'guest.c': drift(sources['guest.c'])})
        expect_marker(lambda: run_decision(mutated, report, sources), 'decision source sha256', 'source drift')
        expect_marker(lambda: run_decision(decision, report, sources, rule=drift('c' * 64)),
                      'decision counting rule', 'frozen region drift')
        mutated = dict(decision, margin=dict(decision['margin'], total=2))
        expect_marker(lambda: run_decision(mutated, report, sources), 'decision margin', 'margin drift')
        mutated = dict(decision, compiles_used=2)
        expect_marker(lambda: run_decision(mutated, report, sources), 'decision earlier variants', 'compile count')
        mutated = dict(decision, compiles_used=ITERATION_BUDGET + 1)
        expect_marker(lambda: run_decision(mutated, report, sources), 'decision compiles', 'budget')

    @case('decision_outcome_and_verdict_must_agree')
    def _():
        decision, report, sources = good_decision_context()
        for outcome in ('moved-to-v0.8',):
            mutated = dict(decision, outcome=outcome)
            expect_marker(lambda: run_decision(mutated, report, sources), 'decision verdict', outcome)
        over = dict(report, cut_verdict='over-cut')
        expect_marker(lambda: run_decision(decision, over, sources), 'decision verdict', 'report over the cut')
        expect_marker(lambda: run_decision(dict(decision, outcome='unknown'), report, sources),
                      'decision outcome', 'unknown outcome')
        run_decision(dict(decision, outcome='constrained-reprobed'), report, sources)
        moved = dict(decision, outcome='moved-to-v0.8')
        run_decision(moved, over, sources)

    @case('decision_keys_and_format_refused')
    def _():
        decision, report, sources = good_decision_context()
        missing = dict(decision)
        del missing['margin']
        expect_marker(lambda: run_decision(missing, report, sources), 'decision keys', 'missing key')
        extra = dict(decision, surprise=1)
        expect_marker(lambda: run_decision(extra, report, sources), 'decision keys', 'extra key')
        unsorted = (json.dumps(decision, indent=2) + '\n').encode('ascii')
        expect_marker(lambda: verify_decision(decision, unsorted, '1' * 64, '2' * 64, sources, report, 'c' * 64),
                      'decision format', 'unsorted keys')
        expect_marker(lambda: strict_json(b'{"a": 1, "a": 2}'), 'report format', 'duplicate key')

    @case('decision_file_demanded_and_loaded')
    def _():
        elf = build_elf(2, [enc_d(14, 3, 0, 1)], [('probe_main', True)])
        with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-irq-selftest-') as base:
            root = synthetic_root(base, 'decided')
            fixture = root / FIXTURE_DIR
            generate(root, lambda fixture_: BuildResult(None, elf, None))
            expect(check(root)['decision_verified'], False, 'optional when absent')
            expect_marker(lambda: check(root, require_decision=True), 'decision missing', 'marker demanded')
            report_bytes = (fixture / REPORT_NAME).read_bytes()
            report = strict_json(report_bytes)
            decision = {'schema': SCHEMA, 'phase': 19, 'gate': 'PROBE-01', 'outcome': report['cut_verdict'],
                        'date': '2026-01-01', 'producer': 'x', 'freezing_commit': 'e' * 40,
                        'probe_report_sha256': sha(report_bytes), 'probe_elf_sha256': sha(elf),
                        'deciding_sources_sha256': source_digests(fixture),
                        'counting_rule_sha256': frozen_region_sha(), 'margin': decision_margin(report),
                        'compiles_used': 1, 'earlier_variants': []}
            if decision['outcome'] == 'over-cut':
                decision['outcome'] = 'moved-to-v0.8'
            (fixture / DECISION_NAME).write_bytes(canonical(decision))
            expect(check(root, require_decision=True)['decision_verified'], True, 'verified')
            decision['probe_report_sha256'] = drift(decision['probe_report_sha256'])
            (fixture / DECISION_NAME).write_bytes(canonical(decision))
            expect_marker(lambda: check(root), 'decision report sha256', 'drifted pin on disk')

    @case('frozen_region_history_comparison')
    def _():
        body = FROZEN_BEGIN + 'A = 1\n' + FROZEN_END
        before = 'head\n' + body + '\ntail\n'
        expect(compare_frozen_region(before, 'other head\n' + body + '\nother tail\n'), True, 'outside edits')
        flipped = before.replace('A = 1', 'A = 2')
        expect_marker(lambda: compare_frozen_region(before, flipped), 'frozen region changed', 'one byte')
        expect(compare_frozen_region(before, flipped, refreeze_recorded=True), False, 'recorded refreeze')
        expect_marker(lambda: compare_frozen_region(before, 'no sentinels here\n'), 'frozen region',
                      'sentinel missing')

    for name, function in results:
        try:
            function()
        except SelfTestFailure as error:
            print('PROBE_IRQ_SELFTEST_FAIL %s: %s' % (name, error), file=sys.stderr)
            return 1
        print('PROBE_IRQ_CASE %s' % name)
    print('PROBE_IRQ_SELFTEST_PASS cases=%d' % len(results))
    return 0


# --- entry -----------------------------------------------------------------------------------

def describe_failure(error):
    if isinstance(error, struct.error):
        return 'malformed elf'
    if isinstance(error, ValueError):
        return str(error)
    if isinstance(error, subprocess.TimeoutExpired):
        return 'tool timeout'
    if isinstance(error, tarfile.TarError):
        return 'archive format'
    if isinstance(error, OSError):
        return 'io error: ' + (error.strerror or type(error).__name__)
    return type(error).__name__


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group(required=True)
    for flag in ('--generate', '--check', '--rebuild', '--self-test', '--check-frozen-history'):
        modes.add_argument(flag, action='store_true')
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--sidecar', type=Path)
    parser.add_argument('--openssl')
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    root = args.root.resolve()
    if args.check:
        result = check(root, require_decision=True)
        print('PROBE_IRQ_CHECK_PASS ' + json.dumps(result, sort_keys=True))
        return 0
    if args.check_frozen_history:
        result = check_frozen_history(root)
        print('PROBE_IRQ_HISTORY_DETAIL ' + json.dumps(result, sort_keys=True))
        print('PROBE_IRQ_HISTORY_PASS')
        return 0
    require(args.archive is not None, 'explicit archive required')
    sidecar = args.sidecar or args.archive.with_name(args.archive.name + '.minisig')
    build = producer_build(args.archive, sidecar, args.openssl)
    if args.generate:
        report = generate(root, build)
        print('PROBE_IRQ_GENERATE_PASS ' + json.dumps(summary(report), sort_keys=True))
    else:
        report = rebuild(root, build)
        result = dict(summary(report), guest_producer_invocations=2)
        print('PROBE_IRQ_REBUILD_PASS ' + json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError, struct.error,
            json.JSONDecodeError) as failure:
        print('PROBE_IRQ_FAIL: ' + describe_failure(failure), file=sys.stderr)
        sys.exit(1)
