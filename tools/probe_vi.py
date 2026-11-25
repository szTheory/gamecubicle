#!/usr/bin/env python3
"""Probe the instruction forms the pinned producer emits for the draft VI guest source.

Local development tool; tools/build_vi.py imports its counting rule and ELF parsing read-only, and
CI does not run its compile modes. The guest source, startup and linker script live under
fixtures/vi-probe as unadmitted probe input; the admitted guest is under fixtures/vi. The compile
uses the pinned argv of the admitted surface recipe unchanged apart from file names, through the
pinned producer authenticated by tools/producer.py.

The counting rule and the cut thresholds below are frozen module constants (Decisions 1-7 of
the probe design, fixed before any probe report exists):

  * INTERPRETER_AT_PHASE_START: acceptance conditions of step() at the phase-start revision for
    the homebrew profile. A word is NEW when it refuses it.
  * New words are grouped by encoding key (primary opcode, extended opcode, Rc, OE, SPR number
    for mfspr/mtspr/mftb, crfD!=0 and L for compares, exact BO for branches), so aliases collapse.
  * Time-base reads (mfspr/mftb with SPR/TBR 268 or 269) are classed time-base-phase-14, recorded
    as raw words and excluded from both counts. sync/eieio/isync/dcbf are no-op-class: counted in
    new_form_count, not in new_form_count_semantic.
  * Hard zeros: FPU opcodes, undefined symbols, unclassified words.
  * Cut: new_form_count_semantic <= CUT_SEMANTIC_MAX and new_form_count <= CUT_TOTAL_MAX.

  probe_vi.py --generate --archive A   compile, decode and (re)write the fixture report
  probe_vi.py --check                  offline recomputation; zero producer invocations
  probe_vi.py --rebuild --archive A    explicit isolated replay compared byte for byte
  probe_vi.py --self-test              offline controls on a synthetic root

Failures print PROBE_FAIL: <reason> to stderr and exit 1.
"""
import argparse
import base64
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_surface  # read-only: FLAGS, TOOLCHAIN and helpers
import producer

ROOT = build_surface.ROOT
FIXTURE_DIR = 'fixtures/vi-probe'
SOURCE_NAMES = ('vi_guest.c', 'start.s', 'link.ld')
REPORT_NAME = 'probe-report.json'
PRODUCT_NAME = 'probe.elf'
SCHEMA = 1
ELF_LIMIT = 1024 * 1024
JSON_LIMIT = 1024 * 1024
SOURCE_LIMIT = 256 * 1024
BUILD_TIMEOUT = 60
VERIFICATION = 'OpenSSL Ed25519 minisign primary+global'

# --- frozen decisions ------------------------------------------------------------------------

# Decision 1. (name, mask, value, nonzero_mask): a word is accepted when word & mask == value and,
# when nonzero_mask is set, word & nonzero_mask != 0. Ported from the acceptance conditions of
# step() for the homebrew profile; memory and alignment faults are dynamic and are not refusals.
INTERPRETER_AT_PHASE_START = (
    ('addi', 0xFC000000, 14 << 26, 0),
    ('addis', 0xFC000000, 15 << 26, 0),
    ('ori', 0xFC000000, 24 << 26, 0),
    ('rlwinm', 0xFC000001, 21 << 26, 0),
    ('add', 0xFC0007FF, (31 << 26) | (266 << 1), 0),
    ('lwz', 0xFC000000, 32 << 26, 0),
    ('lwzx', 0xFC0007FF, (31 << 26) | (23 << 1), 0),
    ('stw', 0xFC000000, 36 << 26, 0),
    ('stwu', 0xFC000000, 37 << 26, 0x001F0000),
    ('cmpi', 0xFFE00000, 11 << 26, 0),
    ('cmpli', 0xFFE00000, 10 << 26, 0),
    ('b', 0xFC000002, 18 << 26, 0),
    ('bc', 0xFFE00003, (16 << 26) | (4 << 21), 0),
    ('bc', 0xFFE00003, (16 << 26) | (12 << 21), 0),
    ('bdnz', 0xFFE00003, (16 << 26) | (16 << 21), 0),
    ('blr', 0xFFFFFFFF, 0x4E800020, 0),
    ('mflr', 0xFC1FFFFF, 0x7C0802A6, 0),
    ('mtlr', 0xFC1FFFFF, 0x7C0803A6, 0),
    ('mtctr', 0xFC1FFFFF, 0x7C0903A6, 0),
)
TIME_BASE_SPRS = (268, 269)          # Decision 3
TIME_BASE_XOS = (339, 371)           # mfspr, mftb
NO_OP_FORMS = {'sync': (31, 598), 'eieio': (31, 854), 'isync': (19, 150), 'dcbf': (31, 86)}  # 4
FPU_PRIMARY = frozenset({4, 48, 49, 50, 51, 52, 53, 54, 55, 59, 63})   # Decision 5
FPU_XO31 = frozenset({535, 567, 599, 631, 663, 695, 727, 759, 983})
CUT_SEMANTIC_MAX = 10                # Decision 6
CUT_TOTAL_MAX = 12
HARD_ZERO_FIELDS = ('fpu_opcodes', 'undefined_symbols', 'unclassified')

# --- decoder tables (primary opcode and extended opcode, MPC750UM Appendix A) -----------------

PRIMARY_NAMES = {
    3: 'twi', 7: 'mulli', 8: 'subfic', 10: 'cmpli', 11: 'cmpi', 12: 'addic', 13: 'addic.',
    14: 'addi', 15: 'addis', 16: 'bc', 17: 'sc', 18: 'b', 20: 'rlwimi', 21: 'rlwinm',
    23: 'rlwnm', 24: 'ori', 25: 'oris', 26: 'xori', 27: 'xoris', 28: 'andi.', 29: 'andis.',
    32: 'lwz', 33: 'lwzu', 34: 'lbz', 35: 'lbzu', 36: 'stw', 37: 'stwu', 38: 'stb', 39: 'stbu',
    40: 'lhz', 41: 'lhzu', 42: 'lha', 43: 'lhau', 44: 'sth', 45: 'sthu', 46: 'lmw', 47: 'stmw',
    48: 'lfs', 49: 'lfsu', 50: 'lfd', 51: 'lfdu', 52: 'stfs', 53: 'stfsu', 54: 'stfd', 55: 'stfdu',
}
XL_NAMES = {0: 'mcrf', 16: 'bclr', 18: 'rfi', 33: 'crnor', 129: 'crandc', 150: 'isync',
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
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


# --- classification --------------------------------------------------------------------------

def interpreter_accepts(word):
    for _, mask, value, nonzero in INTERPRETER_AT_PHASE_START:
        if word & mask == value and (not nonzero or word & nonzero):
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
    """Return (name, encoding key) for one word. Unknown encodings are named UNKNOWN(...)."""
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
    elif is_time_base(word):
        klass = 'time-base-phase-14'
    elif barrier_name(word):
        klass = 'no-op-class'
    else:
        klass = 'new'
    return name, key, klass


def counts_from_rows(rows):
    counted = [row for row in rows if row['class'] in ('new', 'no-op-class')]
    return (sorted(row['key'] for row in counted), len(counted),
            sum(1 for row in counted if row['class'] == 'new'))


def analyze(words):
    rows = {}
    fpu, unknown, time_base = set(), set(), set()
    barriers = {name: 0 for name in sorted(NO_OP_FORMS)}
    widths = {width: {'load': 0, 'store': 0} for width in ('8', '16', '32')}
    for word in words:
        name, key, klass = classify(word)
        row = rows.setdefault((key, klass), {'key': key, 'name': name, 'count': 0, 'class': klass})
        row['count'] += 1
        hexword = '%08x' % word
        if is_fpu(word):
            fpu.add(hexword)
        if name.startswith('UNKNOWN('):
            unknown.add(hexword)
        if klass == 'time-base-phase-14':
            time_base.add(hexword)
        barrier = barrier_name(word)
        if barrier:
            barriers[barrier] += 1
        placed = WIDTH_OF.get(name.rstrip('.'))
        if placed:
            widths[placed[0]][placed[1]] += 1
    existing = {key for (key, klass) in rows if klass == 'existing'}
    final = []
    for (key, klass), row in rows.items():
        if klass != 'existing' and key in existing:
            row['key'] = key + '!refused'      # a refused variant of an accepted encoding
        final.append(row)
    final.sort(key=lambda row: row['key'])
    new_forms, total, semantic = counts_from_rows(final)
    return {'forms': final, 'new_forms': new_forms, 'new_form_count': total,
            'new_form_count_semantic': semantic, 'fpu_opcodes': sorted(fpu),
            'unclassified': sorted(unknown), 'barriers': barriers,
            'memory_width_forms': widths, 'time_base_words': sorted(time_base),
            'text_words': len(words)}


def cut_verdict(report):
    """Pure verdict over a report: (within-cut | over-cut, list of failed bounds)."""
    failed = []
    if report['new_form_count_semantic'] > CUT_SEMANTIC_MAX:
        failed.append('new_form_count_semantic')
    if report['new_form_count'] > CUT_TOTAL_MAX:
        failed.append('new_form_count')
    failed.extend(field for field in HARD_ZERO_FIELDS if report[field])
    if report.get('elf_linked', True) is False and not report['undefined_symbols']:
        failed.append('elf_linked')    # a link failure without a helper symbol is still no product
    return ('over-cut' if failed else 'within-cut'), failed


# --- ELF reading (bounded) -------------------------------------------------------------------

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
     _) = struct.unpack_from('>HHIIIIIHHHHHH', data, 16)
    require(kind in (1, 2) and machine == 20 and version == 1, 'malformed elf')
    require(phnum <= 16 and 0 < shnum <= 64 and (phnum == 0 or phentsize == 32) and shentsize == 40,
            'malformed elf')
    segments = [list(struct.unpack_from('>8I', data, phoff + 32 * index)) for index in range(phnum)]
    sections = []
    for index in range(shnum):
        _, kind_, flags, _, offset, size, link, _, _, _ = struct.unpack_from('>10I', data, shoff + 40 * index)
        sections.append({'type': kind_, 'flags': flags, 'offset': offset, 'size': size, 'link': link})
    words = []
    for section in sections:
        if section['type'] == 1 and section['flags'] & 4:
            require(section['size'] % 4 == 0 and section['offset'] + section['size'] <= len(data),
                    'malformed elf')
            count = section['size'] // 4
            words.extend(struct.unpack_from('>%dI' % count, data, section['offset']))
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
            'undefined': sorted(undefined)}


def loader_compatible(segments):
    """Mirror of the PT_LOAD alignment rule of src/elf.c (the one rule the draft's aligned sections risk)."""
    for ptype, offset, vaddr, _, filesz, memsz, _, align in segments:
        if ptype != 1 or not (filesz or memsz):
            continue
        if align > 1 and ((align & (align - 1)) or ((vaddr ^ offset) & (align - 1))):
            return False
    return True


# --- report ----------------------------------------------------------------------------------

def probe_argv():
    flags = list(build_surface.FLAGS)
    require(flags[-4:] == ['-o', 'surface.elf', 'start.s', 'surface.c'], 'pinned argv shape')
    return flags[:-4] + ['-o', PRODUCT_NAME, 'start.s', 'vi_guest.c']


def object_argv():
    flags = list(build_surface.FLAGS)
    require(flags[-4:] == ['-o', 'surface.elf', 'start.s', 'surface.c'], 'pinned argv shape')
    compile_only = [item for item in flags[:-4] if not item.startswith('-Wl,') and item != '-nostdlib']
    return compile_only + ['-c', '-o', 'vi_guest.o', 'vi_guest.c']


def producer_identity():
    toolchain = build_surface.TOOLCHAIN
    key = base64.b64decode(toolchain['key'], validate=True)
    return {'release': toolchain['release'], 'host': toolchain['host'],
            'archive_sha256': toolchain['archive_sha256'], 'archive_size': toolchain['archive_size'],
            'compiler_sha256': toolchain['compiler_sha256'], 'frontend': toolchain['frontend'],
            'key_id': key[2:10].hex(), 'signed_file': producer.ARCHIVE_NAME,
            'verification': VERIFICATION}


def make_report(sources, product, compatible, analysis, undefined, diagnostic, linked):
    report = {'schema': SCHEMA, 'sources': sources, 'argv': probe_argv(),
              'producer': producer_identity(),
              'bounds': {'new_form_count_max': CUT_TOTAL_MAX,
                         'new_form_count_semantic_max': CUT_SEMANTIC_MAX},
              'elf_linked': linked, 'forms_source': 'elf' if linked else 'object',
              'product': product, 'loader_compatible': compatible,
              'link_diagnostic': diagnostic, 'undefined_symbols': undefined}
    report.update(analysis)
    verdict, failed = cut_verdict(report)
    report['cut_verdict'] = verdict
    report['cut_failed_bounds'] = failed
    return report


def report_from_elf(sources, elf):
    info = parse_elf(elf)
    require(info['type'] == 2, 'malformed elf')
    product = {'name': PRODUCT_NAME, 'size': len(elf), 'sha256': sha(elf), 'entry': info['entry'],
               'segments': info['segments']}
    return make_report(sources, product, loader_compatible(info['segments']), analyze(info['words']),
                       info['undefined'], None, True)


def report_from_object(sources, obj, diagnostic):
    info = parse_elf(obj)
    require(info['type'] == 1, 'malformed elf')
    return make_report(sources, None, None, analyze(info['words']), info['undefined'], diagnostic, False)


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


def report_from_build(sources, result):
    if result.elf_bytes is not None:
        return report_from_elf(sources, result.elf_bytes), result.elf_bytes
    return report_from_object(sources, result.object_bytes, result.diagnostic), None


PATH_WITHHELD = 'link failed (diagnostic withheld: path-like text)'
ABSOLUTE_PATH_START = re.compile(r"(?<![^\s'\"():;,=<>\[])/\S")
RELATIVE_PATH = re.compile(r"[^\s'\"():;,]*/([^\s'\"():;,/]+)")


def private_directories(*known):
    """Every spelling (as given and fully resolved) of the directories that must not reach the report."""
    found = set()
    for item in known + (ROOT, Path.home(), tempfile.gettempdir()):
        text = str(item)
        found.update((text, os.path.realpath(text)))
    return found


def reduce_paths(line, private=()):
    """Reduce every path in a diagnostic to its basename; the public report carries no local paths.

    A pattern cannot see across whitespace, so it is not the privacy control. The known private
    directories are substituted literally (longest first, spaces included); any absolute path that is
    still present afterwards, or any slash left after relative paths are reduced, fails closed.
    """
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
    report, elf = report_from_build(sources, build(fixture))
    (fixture / REPORT_NAME).write_bytes(canonical(report))
    if elf is None:
        (fixture / PRODUCT_NAME).unlink(missing_ok=True)
    else:
        (fixture / PRODUCT_NAME).write_bytes(elf)
    return report


def check(root):
    """Offline: recompute from committed bytes. Zero producer invocations."""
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
        require(canonical(report_from_elf(sources, elf)) == committed, 'report mismatch')
        verified_by = 'check'
    else:
        require(report.get('product') is None and report.get('elf_linked') is False, 'product sha256')
        analysis_keys = ('forms', 'new_forms', 'new_form_count', 'new_form_count_semantic',
                         'fpu_opcodes', 'unclassified', 'barriers', 'memory_width_forms',
                         'time_base_words', 'text_words')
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
                               report['undefined_symbols'], report['link_diagnostic'], False)
        require(canonical(expected) == committed, 'report mismatch')
        verified_by = 'rebuild'
    return {'forms_verified_by': verified_by, 'guest_producer_invocations': 0,
            'elf_linked': report['elf_linked'], 'cut_verdict': report['cut_verdict'],
            'new_form_count': report['new_form_count'],
            'new_form_count_semantic': report['new_form_count_semantic'],
            'report_sha256': sha(committed)}


def producer_build(archive, sidecar, openssl):
    """Verify the archive, extract the same bytes and run the pinned compile and link."""
    openssl = producer.resolve_openssl(openssl)
    data, info = producer.load_verified(archive, sidecar, openssl)
    identity = producer_identity()
    require(info['size'] == identity['archive_size'] and info['sha256'] == identity['archive_sha256'] and
            info['key_id'] == identity['key_id'] and info['signed_file'] == identity['signed_file'],
            'producer identity')

    def build(fixture):
        with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-') as name:
            work = Path(name)
            zig, env = producer.extract_toolchain(data, work)
            workdir = work / 'build'
            workdir.mkdir()
            private = private_directories(work, workdir, fixture)
            for source in SOURCE_NAMES:
                shutil.copy2(fixture / source, workdir / source)
            code, text = producer.run_tool([zig] + object_argv(), workdir, env, BUILD_TIMEOUT)
            if code != 0:
                print('PROBE_DIAG: ' + first_error_line(text, private), file=sys.stderr)
                raise ValueError('compile')
            obj = read_bounded(workdir / 'vi_guest.o', ELF_LIMIT)
            code, text = producer.run_tool([zig] + probe_argv(), workdir, env, BUILD_TIMEOUT)
            if code != 0:
                return BuildResult(obj, None, first_error_line(text, private))
            return BuildResult(obj, read_bounded(workdir / PRODUCT_NAME, ELF_LIMIT), None)

    return build


def rebuild(root, build):
    fixture = Path(root) / FIXTURE_DIR
    committed = read_bounded(fixture / REPORT_NAME, JSON_LIMIT)
    sources = source_digests(fixture)
    report, elf = report_from_build(sources, build(fixture))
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
            'undefined_symbols': report['undefined_symbols'],
            'report_sha256': sha(canonical(report))}


# --- offline self-test -----------------------------------------------------------------------

def enc_d(op, rt, ra, imm):
    return (op << 26) | (rt << 21) | (ra << 16) | (imm & 0xFFFF)


def enc_x(op, rt, ra, rb, xo, rc=0):
    return (op << 26) | (rt << 21) | (ra << 16) | (rb << 11) | (xo << 1) | rc


def enc_xfx(rt, spr, xo):
    return (31 << 26) | (rt << 21) | ((((spr & 31) << 5) | (spr >> 5)) << 11) | (xo << 1)


def build_elf(kind, words, symbols=(), align=4, vaddr=0x80003100):
    """Hand-built big-endian ELF32 (kind 2 executable or 1 relocatable) for the self-test."""
    text = struct.pack('>%dI' % len(words), *words)
    shstr = b'\0.text\0.symtab\0.strtab\0.shstrtab\0'
    strtab = b'\0'
    entries = [struct.pack('>IIIBBH', 0, 0, 0, 0, 0, 0)]
    for symbol, defined in symbols:
        entries.append(struct.pack('>IIIBBH', len(strtab), 0, 0, 0x10 if not defined else 0x12, 0,
                                   1 if defined else 0))
        strtab += symbol.encode('ascii') + b'\0'
    symtab = b''.join(entries)
    phdr_size = 32 if kind == 2 else 0
    text_offset = 100
    body = text + shstr + strtab
    while len(body) % 4:
        body += b'\0'
    symtab_offset = text_offset + len(body)
    shdr_offset = symtab_offset + len(symtab)
    shstr_offset = text_offset + len(text)
    strtab_offset = shstr_offset + len(shstr)
    sections = [(0,) * 10,
                (1, 1, 6, vaddr, text_offset, len(text), 0, 0, 4, 0),
                (7, 2, 0, 0, symtab_offset, len(symtab), 3, 1, 4, 16),
                (15, 3, 0, 0, strtab_offset, len(strtab), 0, 0, 1, 0),
                (23, 3, 0, 0, shstr_offset, len(shstr), 0, 0, 1, 0)]
    header = b'\x7fELF\x01\x02\x01' + b'\0' * 9 + struct.pack(
        '>HHIIIIIHHHHHH', kind, 20, 1, vaddr if kind == 2 else 0, 52 if kind == 2 else 0, shdr_offset,
        0, 52, 32 if kind == 2 else 0, 1 if kind == 2 else 0, 40, len(sections), 4)
    program = struct.pack('>8I', 1, text_offset, vaddr, vaddr, len(text), len(text), 5, align) if phdr_size else b''
    image = header + program
    image += b'\0' * (text_offset - len(image)) + body + symtab
    image += b''.join(struct.pack('>10I', *section) for section in sections)
    return image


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


def self_test():
    addi = enc_d(14, 3, 0, 1)
    sth = enc_d(44, 3, 4, 2)
    lhz = enc_d(40, 3, 4, 2)
    fmuls = (59 << 26) | (1 << 21) | (2 << 16) | (3 << 6) | (25 << 1)
    mfspr_tb = enc_xfx(3, 268, 339)
    mftb = enc_xfx(3, 268, 371)
    mflr = enc_xfx(0, 8, 339)
    mfctr = enc_xfx(3, 9, 339)
    sync = enc_x(31, 0, 0, 0, 598)
    rlwinm_rc = enc_x(21, 3, 4, 0, 0) | 1
    bclr_cond = (19 << 26) | (12 << 21) | (16 << 1)
    blr = 0x4E800020
    results = []

    def case(name):
        def register(function):
            results.append((name, function))
            return function
        return register

    @case('existing_word_classed_existing')
    def _():
        expect(classify(addi)[2], 'existing', 'addi')
        expect(classify(mflr)[2], 'existing', 'mflr')
        expect(classify(blr)[2], 'existing', 'blr')
        expect(classify(enc_d(37, 1, 1, -16))[2], 'existing', 'stwu ra!=0')
        expect(classify(enc_d(37, 1, 0, -16))[2], 'new', 'stwu ra=0')

    @case('halfword_store_classed_new')
    def _():
        expect(classify(sth), ('sth', '44', 'new'), 'sth')
        expect(classify(lhz), ('lhz', '40', 'new'), 'lhz')
        expect(classify(mfctr)[2], 'new', 'mfctr is not an accepted SPR move')
        expect(classify(rlwinm_rc)[2], 'new', 'rlwinm record form')
        expect(classify(bclr_cond)[2], 'new', 'conditional bclr')

    @case('fpu_word_listed')
    def _():
        expect(analyze([fmuls, addi])['fpu_opcodes'], ['%08x' % fmuls], 'fmuls')
        expect(analyze([enc_x(31, 1, 2, 3, 535)])['fpu_opcodes'], ['%08x' % enc_x(31, 1, 2, 3, 535)], 'lfsx')

    @case('time_base_words_excluded_from_counts')
    def _():
        analysis = analyze([mfspr_tb, mftb, sth])
        expect(sorted(row['class'] for row in analysis['forms']), ['new', 'time-base-phase-14',
                                                                     'time-base-phase-14'], 'classes')
        expect((analysis['new_form_count'], analysis['new_form_count_semantic']), (1, 1), 'counts')
        expect(analysis['time_base_words'], ['%08x' % mfspr_tb, '%08x' % mftb], 'raw words')

    @case('barrier_noop_class_counted_in_total_only')
    def _():
        analysis = analyze([sync, sth])
        expect(classify(sync)[2], 'no-op-class', 'sync')
        expect((analysis['new_form_count'], analysis['new_form_count_semantic']), (2, 1), 'counts')
        expect(analysis['barriers'], {'dcbf': 0, 'eieio': 0, 'isync': 0, 'sync': 1}, 'barriers')

    @case('cut_verdict_boundaries')
    def _():
        def verdict(semantic, noop, **extra):
            report = {'new_form_count_semantic': semantic, 'new_form_count': semantic + noop,
                      'fpu_opcodes': [], 'undefined_symbols': [], 'unclassified': []}
            report.update(extra)
            return cut_verdict(report)
        expect(verdict(10, 2), ('within-cut', []), '10 semantic + 2 no-op')
        expect(verdict(11, 0), ('over-cut', ['new_form_count_semantic']), '11 semantic')
        expect(verdict(10, 3), ('over-cut', ['new_form_count']), '10 semantic + 3 no-op')
        expect(verdict(0, 0, fpu_opcodes=['x'])[0], 'over-cut', 'fpu hard zero')
        expect(verdict(0, 0, undefined_symbols=['__udivdi3'])[1], ['undefined_symbols'], 'helper hard zero')
        expect(verdict(0, 0, unclassified=['x'])[1], ['unclassified'], 'unknown hard zero')
        expect(verdict(0, 0, elf_linked=False)[1], ['elf_linked'], 'link failure without helper')
        expect(CUT_SEMANTIC_MAX, 10, 'frozen semantic bound')
        expect(CUT_TOTAL_MAX, 12, 'frozen total bound')

    @case('relocatable_with_helper_symbol_unlinked_report')
    def _():
        obj = build_elf(1, [addi, enc_d(18, 0, 0, 0) | 1, blr], [('__udivdi3', False), ('probe_main', True)])
        info = parse_elf(obj)
        expect(info['undefined'], ['__udivdi3'], 'undefined symbols')
        report = report_from_object({name: '0' * 64 for name in SOURCE_NAMES}, obj, 'undefined symbol: __udivdi3')
        expect((report['elf_linked'], report['forms_source'], report['product']), (False, 'object', None), 'state')
        expect(report['undefined_symbols'], ['__udivdi3'], 'report undefined')
        expect(report['cut_failed_bounds'], ['undefined_symbols'], 'helper bound')

    @case('misaligned_pt_load_not_loader_compatible')
    def _():
        expect(parse_elf(build_elf(2, [addi, blr], align=32))['segments'][0][7], 32, 'align')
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

    @case('generate_check_and_mutation_controls')
    def _():
        words = [addi, sth, lhz, mflr, sync, mfspr_tb, blr]
        elf = build_elf(2, words, [('probe_main', True)])
        with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-selftest-') as base:
            root = synthetic_root(base, 'linked')
            fixture = root / FIXTURE_DIR
            stale = fixture / PRODUCT_NAME
            report = generate(root, lambda fixture_: BuildResult(None, elf, None))
            expect((report['elf_linked'], report['forms_source'], report['new_form_count']), (True, 'elf', 3), 'report')
            expect(report['new_form_count_semantic'], 2, 'semantic')
            expect(report['loader_compatible'], True, 'loader')
            expect(report['producer']['key_id'], base64.b64decode(build_surface.TOOLCHAIN['key'])[2:10].hex(), 'key id')
            result = check(root)
            expect((result['forms_verified_by'], result['guest_producer_invocations']), ('check', 0), 'check result')
            mutated = Path(base) / 'mutated'
            shutil.copytree(root, mutated)
            path = mutated / FIXTURE_DIR / REPORT_NAME
            path.write_bytes(path.read_bytes().replace(b'"new_form_count": 3', b'"new_form_count": 4'))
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
            path = mutated / FIXTURE_DIR / 'vi_guest.c'
            path.write_bytes(path.read_bytes() + b' ')
            expect_marker(lambda: check(mutated), 'source sha256', 'edited source byte')
            # unlinked state: stale product removed, check verified by rebuild, mutations refused
            obj = build_elf(1, [addi, sth, enc_d(18, 0, 0, 0) | 1], [('__udivdi3', False)])
            report = generate(root, lambda fixture_: BuildResult(obj, None, 'undefined symbol: __udivdi3'))
            expect(stale.exists(), False, 'stale product removed')
            result = check(root)
            expect((result['forms_verified_by'], result['elf_linked']), ('rebuild', False), 'unlinked check')
            mutated = Path(base) / 'unlinked'
            shutil.copytree(root, mutated)
            path = mutated / FIXTURE_DIR / REPORT_NAME
            path.write_bytes(path.read_bytes().replace(b'"new_form_count": 1', b'"new_form_count": 2'))
            expect_marker(lambda: check(mutated), 'report mismatch', 'unlinked edited count')
            (mutated / FIXTURE_DIR / PRODUCT_NAME).write_bytes(elf)
            expect_marker(lambda: check(mutated), 'product sha256', 'stale product beside unlinked report')

    @case('empty_root_refused')
    def _():
        with tempfile.TemporaryDirectory(prefix='gamecubicle-probe-selftest-') as base:
            (Path(base) / FIXTURE_DIR).mkdir(parents=True)
            try:
                check(base)
            except (OSError, ValueError):
                return
            raise SelfTestFailure('empty fixture directory passed --check')

    @case('diagnostic_paths_reduced')
    def _():
        line = first_error_line('note\nld.lld: error: undefined symbol: __udivdi3 in /private/var/x/y/vi_guest.o:(probe_main)\n',
                                ('/private/var/x/y',))
        expect('/' in line, False, 'no slash')
        expect(line, 'ld.lld: error: undefined symbol: __udivdi3 in vi_guest.o:(probe_main)', 'basename')
        expect(reduce_paths('error: cannot open build/start.s: No such file'),
               'error: cannot open start.s: No such file', 'relative path')

    @case('diagnostic_spaced_paths_fail_closed')
    def _():
        spaced = '/Users/Jane Doe/tmp/gamecubicle-probe-ab12'
        text = 'ld.lld: error: cannot open %s/build/start.s: No such file' % spaced
        known = first_error_line(text, (spaced, spaced + '/build'))
        expect(known, 'ld.lld: error: cannot open start.s: No such file', 'known spaced directory')
        # A directory the caller did not name is never guessed at across the space: the line is withheld.
        for unknown in (text, 'error: bad input /Users/Jane Doe/other/x.o', 'error: in /opt/tool/a.o:(f)'):
            line = first_error_line(unknown)
            expect(line, PATH_WITHHELD, 'unknown absolute path: ' + unknown)
            expect(('Jane' in line, '/' in line), (False, False), 'no leaked component')
        expect(first_error_line('error: not a directory a/b/', ()), PATH_WITHHELD, 'trailing slash residue')
        expect(set(private_directories('/x y/z')) >= {'/x y/z', str(Path.home()), str(ROOT)}, True, 'private set')

    for name, function in results:
        try:
            function()
        except SelfTestFailure as error:
            print('PROBE_SELFTEST_FAIL %s: %s' % (name, error), file=sys.stderr)
            return 1
        print('PROBE_CASE %s' % name)
    print('PROBE_SELFTEST_PASS cases=%d' % len(results))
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
    for flag in ('--generate', '--check', '--rebuild', '--self-test'):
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
        print('PROBE_CHECK_PASS ' + json.dumps(check(root), sort_keys=True))
        return 0
    require(args.archive is not None, 'explicit archive required')
    sidecar = args.sidecar or args.archive.with_name(args.archive.name + '.minisig')
    build = producer_build(args.archive, sidecar, args.openssl)
    if args.generate:
        report = generate(root, build)
        print('PROBE_GENERATE_PASS ' + json.dumps(summary(report), sort_keys=True))
    else:
        report = rebuild(root, build)
        result = dict(summary(report), guest_producer_invocations=2)
        print('PROBE_REBUILD_PASS ' + json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError, struct.error,
            json.JSONDecodeError) as failure:
        print('PROBE_FAIL: ' + describe_failure(failure), file=sys.stderr)
        sys.exit(1)
