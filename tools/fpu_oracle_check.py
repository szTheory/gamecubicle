#!/usr/bin/env python3
"""Checks on the floating-point oracle inputs under fixtures/fpu-oracle.

  python3 -I tools/fpu_oracle_check.py --check-ledger       cited semantics and contradiction rows
  python3 -I tools/fpu_oracle_check.py --check-inventory    overlay rows, float-row coverage and the profile-8 key set
  python3 -I tools/fpu_oracle_check.py --check-encodings    refusal words, assembler source and the not-assembled record
  python3 -I tools/fpu_oracle_check.py --check-upstream     the two pinned upstreams, their licenses and file digests
  python3 -I tools/fpu_oracle_check.py --check-recipe       the v1.5 recipe plus exactly the two float flags
  python3 -I tools/fpu_oracle_check.py --check-public       no private locators in the new public files
  python3 -I tools/fpu_oracle_check.py --check-runtime      re-time the eleven runtime entries
  python3 -I tools/fpu_oracle_check.py --check-vectors      ORAC-06 vector counts, bulk block digests, coverage and mode discrimination
  python3 -I tools/fpu_oracle_check.py --check-known        ORAC-06 known-answer count, derivations and coverage
  python3 -I tools/fpu_oracle_check.py --check-sweep        the per-form sweep and the profile-7 legacy refusal set
  python3 -I tools/fpu_oracle_check.py --self-test          planted faults must be caught
  python3 -I tools/fpu_oracle_check.py --assemble [--check] --archive PATH

The overlay is read against the frozen float rows of fixtures/cpu-oracle/inventory.tsv; that tree is
never written. The overlay uses absence-means-inherit: a form with no overlay row keeps its CPU
inventory disposition, and only the admit rows are added to the profile-8 key set. The checker is
offline, standard library only, and reads every file with an explicit bound. --assemble is a
development step that runs the pinned compiler from the verified archive; it is never a gate. A
passing mode prints one FPU_ORACLE_PASS line with counts; a failure prints FPU_ORACLE_ERROR and
exits 1.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devkit_build
import devkit_scan

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = 'fixtures/fpu-oracle'
CPU_FIXTURES = 'fixtures/cpu-oracle'
INVENTORY = FIXTURES + '/inventory.tsv'
SOURCE = FIXTURES + '/encodings.s'
WORDS = FIXTURES + '/encodings.json'
CPU_INVENTORY = CPU_FIXTURES + '/inventory.tsv'
CPU_WORDS = CPU_FIXTURES + '/encodings.json'
COMPILED = 'fixtures/compiled/admission.json'
UPSTREAM = FIXTURES + '/upstream.json'
RECIPE = FIXTURES + '/recipe-fpu.json'
SPIKE = FIXTURES + '/producer-spike.json'
BOUNDS = FIXTURES + '/bounds.json'
BOUNDS_SCHEMA = 'gamecubicle.fpu-bounds.v1'
# The eleven measured runtime entries: eight checker modes, two full-model modes and the
# verdict self-test. Each entry names the script it runs and the flag it passes.
RUNTIME_MODES = (
    ('fpu_oracle_check_inventory', 'tools/fpu_oracle_check.py', '--check-inventory'),
    ('fpu_oracle_check_encodings', 'tools/fpu_oracle_check.py', '--check-encodings'),
    ('fpu_oracle_check_ledger', 'tools/fpu_oracle_check.py', '--check-ledger'),
    ('fpu_oracle_check_recipe', 'tools/fpu_oracle_check.py', '--check-recipe'),
    ('fpu_oracle_check_upstream', 'tools/fpu_oracle_check.py', '--check-upstream'),
    ('fpu_oracle_check_spike', 'tools/fpu_oracle_check.py', '--check-spike'),
    ('fpu_oracle_check_public', 'tools/fpu_oracle_check.py', '--check-public'),
    ('fpu_oracle_check_self_test', 'tools/fpu_oracle_check.py', '--self-test'),
    ('fpu_reference_check', 'tools/fpu_reference.py', '--check'),
    ('fpu_reference_self_test', 'tools/fpu_reference.py', '--self-test'),
)
VERDICT_SELF_TEST = 'fpu_bench_verdict_self_test'
RUNTIME_KEYS = tuple(key for key, _, _ in RUNTIME_MODES) + (VERDICT_SELF_TEST,)

INVENTORY_LIMIT = 1024 * 1024
WORDS_LIMIT = 4 * 1024 * 1024
COLUMNS = ['form_id', 'disposition', 'encoding', 'asm', 'source', 'note']
DISPOSITIONS = ('admit', 'refuse')
ENCODINGS = ('cpu', 'fpu', 'none')
SCHEMA = 'gamecubicle.fpu-encodings.v1'
SOURCE_HEADER = ('# Generated from the asm column of inventory.tsv by '
                 'tools/fpu_oracle_check.py --assemble.')
ASSEMBLE = ['cc', '-target', 'powerpc-freestanding', '-mcpu=750', '-g0', '-c', 'encodings.s',
            '-o', 'enc.o']
EXTRACT = ['objcopy', '--output-target=binary', '-j', '.text', 'enc.o', 'enc.bin']
ROWS = 65
ADMITS = 49
REFUSES = 16
PROFILE7_KEYS = 117
KEYS = 166
FLOAT_ROWS = 51
HEADER_ITEMS = ('# Overlay over the frozen float rows of fixtures/cpu-oracle/inventory.tsv.',
                '# Columns: form_id, disposition, encoding, asm, source, note',
                '# Everything not listed here inherits its CPU inventory disposition.')
# The forms the CPU inventory lacks but the pinned assembler accepts, plus ps_sqrt, which it rejects.
REFUSAL_FORMS = ('fsqrt', 'fsqrts', 'fre', 'frsqrtes', 'fcfid', 'fctid', 'fctidz', 'frin', 'friz',
                 'frip', 'frim', 'lfiwax', 'lfiwzx', 'ps_sqrt')
# The (opcode, extended opcode) each refusal word must encode, as key_of normalises them. ps_sqrt
# has no word: the pinned assembler rejects the instruction.
FPU_FORM_KEYS = {'fsqrt': (63, 22), 'fsqrts': (59, 22), 'fre': (63, 24), 'frsqrtes': (59, 26),
                 'fcfid': (63, 846), 'fctid': (63, 814), 'fctidz': (63, 815), 'frin': (63, 392),
                 'friz': (63, 424), 'frip': (63, 456), 'frim': (63, 488), 'lfiwax': (31, 855),
                 'lfiwzx': (31, 887)}
UPSTREAM_SCHEMA = 'gamecubicle.fpu-upstream-admission.v1'
RECIPE_SCHEMA = 'gamecubicle.fpu-recipe.v1'
UPSTREAM_FIELDS = ('name', 'url', 'commit', 'license', 'files', 'known_answer_source', 'notes')
LICENSE_FIELDS = ('id', 'evidence_file', 'sha256')
FILE_FIELDS = ('path', 'bytes', 'sha256')
# The two pinned upstreams and the license each carries. The commits and per-file digests are
# measured against the codeload archives; the checker never downloads them.
PINNED = ({'name': 'HandmadeMath/HandmadeMath', 'commit': '661fef0893bccfe30342049e848b8d54e7430234',
           'license': 'CC0-1.0'},
          {'name': 'skeeto/mandel-simd', 'commit': '1e9cf34e93cfaa60fba487e722dec2cc33e89ca3',
           'license': 'Unlicense'})
FLOAT_FLAGS = ('-mfloat-abi=hard', '-ffp-contract=off')
FORBIDDEN_FLAGS = ('-ffast-math', '-Ofast', '-msoft-float', '-mfloat-abi=softfp', '-mhard-float',
                   '-maltivec', '-mabi=altivec')
LINK_TOKEN = '-Wl,-T,<workload link.ld>'
UPSTREAM_FILES = 15
UPSTREAM_LICENSES = 2
HEX64 = re.compile(r'[0-9a-f]{64}')
SPIKE_SCHEMA = 'gamecubicle.fpu-producer-spike.v1'
SPIKE_CATEGORIES = 8
SPIKE_WORKLOADS = ('handmade-math-subset', 'skeeto-mandel-scalar')
SPIKE_UPSTREAMS = ('HandmadeMath/HandmadeMath', 'skeeto/mandel-simd')
SPIKE_NEXT = ['new producer admission', 'new ABI admission']
# The independent host-build expectation for the pinned scalar skeeto mandel at 8x8x16, not an
# emulator observation; the guest image must match it byte for byte.
SPIKE_SKEETO_IMAGE_SHA256 = '0c720accca302531e03205e017629ac1a6684a258196775edcb054aa615adbe2'
SPIKE_SKEETO_DISTINCT = [3, 5, 6, 7, 8, 9, 14]
SPIKE_FORBIDDEN = ('fres', 'frsqrte', 'fsqrt', 'fsqrts', 'fmadd', 'fmadds', 'fmsub', 'fmsubs',
                   'fnmadd', 'fnmadds', 'fnmsub', 'fnmsubs')
SPIKE_TIMING = ('seconds', 'timing', 'load_average', 'load ' + 'average')
SPIKE_CATEGORY = re.compile(r'category=([A-Za-z][A-Za-z0-9_]*) tests=([0-9]+)')
SPIKE_TOTAL = re.compile(r'total=([0-9]+)')
SPIKE_COVERAGE = re.compile(r'coverage=([0-9]+)')
SEMANTICS = FIXTURES + '/semantics-ledger.tsv'
CONTRADICTIONS = FIXTURES + '/contradiction-ledger.tsv'
SOURCE_INVENTORY = FIXTURES + '/source-inventory.md'
LEDGER_COLUMNS = ['rule_id', 'topic', 'rule', 'manual_cite', 'status', 'source', 'note']
CONTRADICTION_COLUMNS = ['id', 'superseded_report', 'superseded_location', 'superseded_claim',
                         'correction', 'manual_cite', 'rule_id', 'status']
LEDGER_LIMIT = 1024 * 1024
LEDGER_STATUSES = ('resolved', 'project-defined')
LEDGER_SOURCES = ('manual', 'project-policy', 'hardware-unverified')
MANUAL_CITE = re.compile(r'(750CL|PEM):[0-9A-Za-z]+(?:\.[0-9A-Za-z]+)*')
PROJECT_CITE = re.compile(r'project:[a-z0-9][a-z0-9_-]*')
LEDGER_CITE = re.compile(r'(?:%s|%s)' % (MANUAL_CITE.pattern, PROJECT_CITE.pattern))
SUPERSEDED_REPORT = 'v1.6-architecture-report'
SEMANTICS_HEADER = ('Closed semantics ledger',
                    'Columns: rule_id, topic, rule, manual_cite, status, source, note')
CONTRADICTION_HEADER = ('Closed contradiction ledger',
                        'Columns: id, superseded_report, superseded_location, superseded_claim, '
                        'correction, manual_cite, rule_id, status')
INVENTORY_TOKENS = ('750CL', 'PEM', SUPERSEDED_REPORT, 'not committed', 'project policy')
REQUIRED_RULE_IDS = frozenset((
    'lfs_stfs_no_fpscr', 'stfs_truncates', 'stfs_overflow', 'stfs_double_denormal_zero',
    'arith_rn_modes', 'nan_propagation', 'nan_generated_qnan_sign', 'underflow_before_rounding',
    'double_fma_exact', 'single_fma_exact', 'ni_stored_inert', 'enabled_exception_refuses',
    'reset_fpscr_gqr_hid2_hid4', 'fprs_zeroed', 'msr_fp_reset_interrupt', 'fres_frsqrte_refused',
    'fctiw_range_nan', 'frsp_nan_payload', 'fprf_encoding', 'mcrfs_mtfs_rules', 'fsel_nan_negzero',
    'fmr_fneg_fabs_fnabs_raw', 'lfd_stfd_raw', 'stfiwx_low32', 'update_alignment', 'memory_window',
    'double_forms_admitted', 'ps_lane_order', 'decode_reserved_fields', 'sqrtf_shim',
    'printf_shim'))
RESOLVED_RULES = 22
PROJECT_RULES = 9
CONTRADICTION_ROWS = 13
# The five superseded claims the report must carry, by ID and the settled rule each points at.
REQUIRED_CONTRADICTIONS = {
    'C1_host_fp': 'double_fma_exact',
    'C2_arith_rn': 'arith_rn_modes',
    'C3_stfs_flags': 'lfs_stfs_no_fpscr',
    'C4_ps_lane_order': 'ps_lane_order',
    'C5_opcode59': 'fres_frsqrte_refused'}

# The freeze/history seam. The manifest, the empty amendments file and these two
# digests are the freeze commit; --check-history proves the order on the real tree.
MODEL = 'tools/fpu_reference.py'
VECTORS = FIXTURES + '/vectors.txt'
ANSWERS = FIXTURES + '/known-answers.txt'
BULK = FIXTURES + '/bulk-digests.txt'
SWEEP = FIXTURES + '/sweep-verdicts.txt'
SWEEP50 = FIXTURES + '/sweep-verdicts-50.txt'
FREEZE = FIXTURES + '/freeze.json'
AMENDMENTS = FIXTURES + '/amendments.json'
PHASE_START = '74fa9e694996d08f1de0cc48efcfa83ed6206e5b'
FREEZE_SHA256 = '7383a9e100de5eae7d300ba5222d44f4bb70b2657724e540358cf20aee095d56'
AMENDMENTS_SHA256 = '8952149de2df83f45655d79e339c997d3b7dfdeeea135ae4577ace95a712329f'
MODEL_BASELINE = FIXTURES + '/model-baseline.md'
TESTFLOAT_RECEIPT = FIXTURES + '/testfloat-receipt.md'
HOST_RECEIPT = FIXTURES + '/host-differential-receipt.md'
QEMU_RECEIPT = FIXTURES + '/qemu-receipt.md'
# The 17 frozen inputs: the model, every vector input, the Phase-48 ledgers, encodings and
# inventory, the measured bounds and baselines, and the three development receipts.
UNAMENDABLE = (BOUNDS, FIXTURES + '/baseline.md', MODEL_BASELINE)
FROZEN = (MODEL, VECTORS, ANSWERS, BULK, SWEEP, INVENTORY, SOURCE, WORDS, SEMANTICS,
          CONTRADICTIONS, SOURCE_INVENTORY, BOUNDS, FIXTURES + '/baseline.md',
          MODEL_BASELINE, TESTFLOAT_RECEIPT, HOST_RECEIPT, QEMU_RECEIPT)
PRODUCTION = ('src', 'include')
PREFIX = 'model amendment:'

# Development-time differential receipts. Only the receipts cross into the public tree;
# no generated case file may be committed.
RECEIPTS = (TESTFLOAT_RECEIPT, HOST_RECEIPT, QEMU_RECEIPT)
RECEIPT_LIMIT = 1024 * 1024
HEX40 = re.compile(r'[0-9a-f]{40}')
GENERATED_CASE = re.compile(
    r'(?i)^(testfloat|softfloat|host|qemu)[-_].*\.(txt|bin|hex|dat|cases|gen|out)$'
    r'|\.(cases|gen)$')
TESTFLOAT_OPERATIONS = frozenset((
    'f32_add', 'f32_sub', 'f32_mul', 'f32_div', 'f32_mulAdd',
    'f64_add', 'f64_sub', 'f64_mul', 'f64_div', 'f64_mulAdd',
    'f64_to_f32', 'f32_to_f64', 'f32_le', 'f32_lt', 'f32_eq',
    'f64_le', 'f64_lt', 'f64_eq', 'f32_roundToInt', 'f64_roundToInt'))
HOST_OPERATIONS = frozenset((
    'f32_add', 'f32_sub', 'f32_mul', 'f32_div', 'f32_mulAdd',
    'f64_add', 'f64_sub', 'f64_mul', 'f64_div', 'f64_mulAdd',
    'f64_to_f32', 'f32_to_f64'))


class SpikeStop(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_text(path, limit):
    require(path.is_file(), 'missing file: ' + path.name)
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'oversized file: ' + path.name)
    require(data.isascii() and b'\r' not in data, 'not ASCII with LF endings: ' + path.name)
    return data.decode('ascii')


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'duplicate JSON key: ' + key)
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('nonfinite JSON')

    return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)


def read_inventory(root):
    """Return (comment lines, rows) of the overlay; each row is a dict over COLUMNS."""
    comments, rows, seen, header = [], [], set(), False
    for line in read_text(root / INVENTORY, INVENTORY_LIMIT).split('\n'):
        if line.startswith('#'):
            comments.append(line)
            continue
        if not line:
            continue
        fields = line.split('\t')
        if not header:
            require(fields == COLUMNS, 'inventory header row')
            header = True
            continue
        require(len(fields) == len(COLUMNS), 'inventory field count: ' + fields[0])
        require(all(field and field == field.strip() for field in fields),
                'inventory empty or padded field: ' + fields[0])
        row = dict(zip(COLUMNS, fields))
        name = row['form_id']
        require(re.fullmatch(r'[a-z][a-z0-9_]*', name), 'inventory form_id: ' + name)
        require(name not in seen, 'duplicate form_id: ' + name)
        seen.add(name)
        require(row['disposition'] in DISPOSITIONS, 'inventory disposition: ' + name)
        require(row['encoding'] in ENCODINGS, 'inventory encoding: ' + name)
        require((row['encoding'] == 'fpu') == (row['asm'] != '-'),
                'inventory encoding and asm disagree: ' + name)
        if row['encoding'] == 'cpu':
            require(re.fullmatch(r'cpu:[0-9]+', row['source']), 'inventory cpu source: ' + name)
        else:
            require(row['source'] == 'fpu', 'inventory fpu source: ' + name)
        rows.append(row)
    require(header, 'inventory header row is missing')
    return comments, rows


def read_cpu_floats(root):
    """The frozen float rows of the CPU inventory, keyed by form_id, with their 1-based line numbers."""
    rows, header = {}, False
    for number, line in enumerate(read_text(root / CPU_INVENTORY, INVENTORY_LIMIT).split('\n'), 1):
        if not line or line.startswith('#'):
            continue
        fields = line.split('\t')
        if not header:
            require(fields[:3] == ['form_id', 'class', 'disposition'], 'CPU inventory header row')
            header = True
            continue
        require(len(fields) >= 6, 'CPU inventory field count: ' + fields[0])
        if fields[1] == 'float':
            require(fields[0] not in rows, 'duplicate CPU float row: ' + fields[0])
            rows[fields[0]] = number
    require(len(rows) == FLOAT_ROWS, 'CPU float rows are %d, expected %d' % (len(rows), FLOAT_ROWS))
    return rows


def read_words(root):
    data = strict_json(read_text(root / WORDS, WORDS_LIMIT))
    require(type(data) is dict and
            set(data) == {'schema', 'producer', 'argv', 'words', 'not_assembled'},
            'words unknown or missing field')
    require(data['schema'] == SCHEMA, 'words schema')
    require(type(data['words']) is list and data['words'], 'empty words')
    require(type(data['not_assembled']) is list and data['not_assembled'], 'empty not_assembled')
    for entry in data['words']:
        require(type(entry) is dict and set(entry) == {'form_id', 'asm', 'word', 'origin'},
                'words entry unknown or missing field')
        require(entry['origin'] == 'assembler', 'words entry origin: ' + str(entry.get('form_id')))
        require(type(entry['word']) is str and re.fullmatch(r'[0-9a-f]{8}', entry['word']),
                'words entry word: ' + str(entry.get('form_id')))
    for item in data['not_assembled']:
        require(type(item) is dict and set(item) == {'form_id', 'reason'},
                'not_assembled entry unknown or missing field')
    return data


def producer_identity(root):
    """The producer identity is read from the compiled admission record, never retyped here."""
    data = strict_json(read_text(root / COMPILED, WORDS_LIMIT))
    require(type(data) is dict and type(data.get('toolchain')) is dict,
            'compiled admission has no toolchain record')
    names = ('release', 'frontend', 'host', 'archive_size', 'archive_sha256', 'compiler_sha256')
    require(all(name in data['toolchain'] for name in names),
            'compiled toolchain record is incomplete')
    return {name: data['toolchain'][name] for name in names}


def source_text(rows):
    lines = [row['asm'] for row in rows if row['encoding'] == 'fpu']
    return '\n'.join([SOURCE_HEADER] + lines) + '\n'


def form_word(root, form):
    """The word recorded for a form: the CPU record first, then the fpu record, else None."""
    for path in (CPU_WORDS, WORDS):
        for entry in strict_json(read_text(root / path, WORDS_LIMIT))['words']:
            if entry['form_id'] == form:
                return int(entry['word'], 16)
    return None


def check_keys(root, admits, refuses):
    base = devkit_scan.admitted_keys(7, root)
    require(len(base) == PROFILE7_KEYS, 'profile-7 keys are %d, expected %d' % (len(base), PROFILE7_KEYS))
    full = devkit_scan.admitted_keys(8, root)
    require(len(full) == len(base) + ADMITS == KEYS,
            'profile-8 keys are %d, expected %d plus %d' % (len(full), len(base), ADMITS))
    by_key = {}
    for form in sorted(admits):
        word = form_word(root, form)
        require(word is not None, 'admitted form without a word: ' + form)
        key = devkit_scan.key_of(word)
        require(key not in by_key, 'admitted keys collide: %s and %s at %r'
                % (by_key.get(key), form, key))
        by_key[key] = form
    require(len(by_key) == ADMITS, 'admitted keys are %d, expected %d' % (len(by_key), ADMITS))
    for form in sorted(refuses):
        word = form_word(root, form)
        if word is None:
            continue
        key = devkit_scan.key_of(word)
        require(key not in by_key, 'admitted and refused keys collide: %s and %s at %r'
                % (by_key.get(key), form, key))
    return len(full)


def check_inventory(root):
    comments, rows = read_inventory(root)
    text = '\n'.join(comments)
    for item in HEADER_ITEMS:
        require(item in text, 'inventory header item is missing: ' + item)
    cpu = read_cpu_floats(root)
    names = {row['form_id'] for row in rows}
    missing = sorted(set(cpu) - names)
    require(not missing, 'float row not covered: ' + ' '.join(missing))
    extra = sorted(names - set(cpu))
    require(extra == sorted(REFUSAL_FORMS), 'overlay rows outside the float rows: ' + ' '.join(extra))
    require(len(rows) == ROWS, 'overlay rows are %d, expected %d' % (len(rows), ROWS))
    for name, number in sorted(cpu.items()):
        row = next(item for item in rows if item['form_id'] == name)
        require(row['encoding'] == 'cpu' and row['source'] == 'cpu:%d' % number,
                'float row source differs: ' + name)
    admits = {row['form_id'] for row in rows if row['disposition'] == 'admit'}
    refuses = {row['form_id'] for row in rows if row['disposition'] == 'refuse'}
    require(len(admits) == ADMITS, 'admit count is %d, expected %d' % (len(admits), ADMITS))
    require(len(refuses) == REFUSES, 'refuse count is %d, expected %d' % (len(refuses), REFUSES))
    require(admits == set(cpu) - {'fres', 'frsqrte'},
            'admit set is not the float rows less fres and frsqrte')
    require({'fres', 'frsqrte'} <= refuses, 'fres and frsqrte must be refused')
    ps = next(row for row in rows if row['form_id'] == 'ps_sqrt')
    require(ps['encoding'] == 'none' and ps['disposition'] == 'refuse',
            'ps_sqrt must be refused with no encoding')
    keys = check_keys(root, admits, refuses)
    return {'rows': len(rows), 'admit': len(admits), 'refuse': len(refuses), 'keys': keys}


def check_encodings(root):
    _, rows = read_inventory(root)
    fpu = [row for row in rows if row['encoding'] == 'fpu']
    require(len(fpu) == len(FPU_FORM_KEYS), 'fpu word rows are %d, expected %d'
            % (len(fpu), len(FPU_FORM_KEYS)))
    data = read_words(root)
    require(read_text(root / SOURCE, INVENTORY_LIMIT) == source_text(rows),
            'encodings.s differs from the overlay')
    require([entry['form_id'] for entry in data['words']] == [row['form_id'] for row in fpu],
            'word rows differ from the overlay fpu rows')
    for row, entry in zip(fpu, data['words']):
        require(entry['asm'] == row['asm'] and entry['origin'] == 'assembler',
                'word row shape differs: ' + row['form_id'])
        require(devkit_scan.key_of(int(entry['word'], 16)) == FPU_FORM_KEYS[row['form_id']],
                'word does not encode its form: ' + row['form_id'])
    none = [row['form_id'] for row in rows if row['encoding'] == 'none']
    require([item['form_id'] for item in data['not_assembled']] == none,
            'not_assembled differs from the rows with encoding none')
    require(none == ['ps_sqrt'], 'not_assembled must name exactly ps_sqrt')
    for item in data['not_assembled']:
        require(type(item.get('reason')) is str and item['reason'].strip(),
                'not_assembled reason is missing: ' + item['form_id'])
    require(data['producer'] == producer_identity(root),
            'producer identity differs from the compiled admission')
    require(data['argv'] == [['zig'] + ASSEMBLE, ['zig'] + EXTRACT],
            'word argv differs from the pinned command')
    return {'words': len(data['words']), 'not_assembled': len(data['not_assembled'])}


def relative_path(path):
    """A clean relative file path: no root, no backslash, no parent or empty component."""
    require(type(path) is str and path.isascii() and path, 'file path is not ASCII text')
    require(not path.startswith('/') and '\\' not in path and '\0' not in path,
            'file path is not relative: ' + path)
    parts = path.split('/')
    require(all(part and part != '.' and part != '..' for part in parts),
            'file path is not a clean relative path: ' + path)


def read_upstream(root):
    data = strict_json(read_text(root / UPSTREAM, WORDS_LIMIT))
    require(type(data) is dict and
            set(data) == {'schema', 'local_use', 'redistribution_authorized', 'publication_authorized',
                          'upstreams'},
            'upstream unknown or missing field')
    require(data['schema'] == UPSTREAM_SCHEMA, 'upstream schema')
    require(data['local_use'] is True, 'upstream local_use must be true')
    require(data['redistribution_authorized'] is False, 'upstream redistribution_authorized must be false')
    require(data['publication_authorized'] is False, 'upstream publication_authorized must be false')
    require(type(data['upstreams']) is list and len(data['upstreams']) == len(PINNED),
            'upstreams must be exactly %d' % len(PINNED))
    return data


def check_upstream(root):
    data = read_upstream(root)
    raw = read_text(root / UPSTREAM, WORDS_LIMIT)
    for kind, pattern in private_patterns():
        require(pattern not in raw, 'private text (%s) in %s' % (kind, UPSTREAM))
    files = licenses = 0
    for want, up in zip(PINNED, data['upstreams']):
        require(type(up) is dict and set(up) == set(UPSTREAM_FIELDS),
                'upstream entry unknown or missing field')
        require(up['name'] == want['name'], 'upstream name: ' + str(up.get('name')))
        require(up['url'] == 'https://github.com/' + want['name'], 'upstream url: ' + want['name'])
        require(up['commit'] == want['commit'], 'upstream commit: ' + want['name'])
        require(type(up['known_answer_source']) is str and up['known_answer_source'].strip(),
                'upstream known_answer_source: ' + want['name'])
        require(type(up['notes']) is str and up['notes'].strip(), 'upstream notes: ' + want['name'])
        lic = up['license']
        require(type(lic) is dict and set(lic) == set(LICENSE_FIELDS),
                'license entry unknown or missing field: ' + want['name'])
        require(lic['id'] == want['license'], 'license id: ' + want['name'])
        require(type(lic['sha256']) is str and HEX64.fullmatch(lic['sha256']) is not None,
                'license digest: ' + want['name'])
        relative_path(lic['evidence_file'])
        require(type(up['files']) is list and up['files'], 'upstream files: ' + want['name'])
        paths = set()
        for entry in up['files']:
            require(type(entry) is dict and set(entry) == set(FILE_FIELDS),
                    'file entry unknown or missing field')
            relative_path(entry['path'])
            require(entry['path'] not in paths, 'duplicate file path: ' + entry['path'])
            paths.add(entry['path'])
            require(type(entry['bytes']) is int and entry['bytes'] > 0, 'file size: ' + entry['path'])
            require(type(entry['sha256']) is str and HEX64.fullmatch(entry['sha256']) is not None,
                    'file digest: ' + entry['path'])
        require(lic['evidence_file'] in paths,
                'license evidence file is not an admitted file: ' + want['name'])
        evidence = next(entry for entry in up['files'] if entry['path'] == lic['evidence_file'])
        require(evidence['sha256'] == lic['sha256'],
                'license digest differs from its file digest: ' + want['name'])
        files += len(up['files'])
        licenses += 1
    require(files == UPSTREAM_FILES, 'admitted files are %d, expected %d' % (files, UPSTREAM_FILES))
    require(licenses == UPSTREAM_LICENSES, 'licenses are %d, expected %d' % (licenses, UPSTREAM_LICENSES))
    return {'upstreams': len(data['upstreams']), 'files': files, 'licenses': licenses}


def check_recipe(root):
    data = strict_json(read_text(root / RECIPE, WORDS_LIMIT))
    require(type(data) is dict and
            set(data) == {'schema', 'base', 'compile', 'link', 'forbidden', 'optimization'},
            'recipe unknown or missing field')
    require(data['schema'] == RECIPE_SCHEMA, 'recipe schema')
    require(data['base'] == 'fixtures/compiled/recipe.json', 'recipe base')
    flags = devkit_build.flag_record()
    compile_list = data['compile']
    require(type(compile_list) is list and all(type(item) is str for item in compile_list),
            'recipe compile list')
    removed = list(compile_list)
    for flag in FLOAT_FLAGS:
        require(removed.count(flag) == 1, 'recipe must carry exactly one ' + flag)
        removed.remove(flag)
    base = len(flags['compile'])
    added = len(FLOAT_FLAGS)
    total = len(compile_list)
    require(removed == flags['compile'],
            'recipe compile list is not the live flag record plus the two float flags')
    require(total == base + added,
            'recipe compile list is %d, expected %d plus %d' % (total, base, added))
    forbidden = data['forbidden']
    require(forbidden == list(FORBIDDEN_FLAGS),
            'recipe forbidden list differs from the seven required flags')
    link = data['link']
    require(type(link) is list and all(type(item) is str for item in link), 'recipe link list')
    scripts = [item for item in flags['link'] if item.startswith('-Wl,-T,')]
    require(len(scripts) == 1, 'the live link list must carry exactly one link script')
    require(link == [LINK_TOKEN if item.startswith('-Wl,-T,') else item for item in flags['link']],
            'recipe link list is not the live flag record with the link script token')
    require(data['optimization'] == ['O2', 'Os'], 'recipe optimization levels')
    return {'base': base, 'added': added, 'total': total, 'forbidden': len(forbidden), 'link': len(link)}


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def upstream_entry(data, name):
    hits = [up for up in data['upstreams'] if up['name'] == name]
    require(len(hits) == 1, 'upstream record does not hold exactly one ' + name)
    return hits[0]


def parse_registration_text(text):
    """Re-parse the committed guest log into (category_tests, total, coverage)."""
    categories, names, total, coverage = [], set(), None, None
    for line in text.splitlines():
        if not line:
            continue
        match = SPIKE_CATEGORY.fullmatch(line)
        if match:
            name, count = match.group(1), int(match.group(2))
            require(name not in names, 'registration log duplicate category: ' + name)
            require(count > 0, 'registration log zero category: ' + name)
            names.add(name)
            categories.append({'name': name, 'num_tests': count})
            continue
        match = SPIKE_TOTAL.fullmatch(line)
        if match:
            require(total is None, 'registration log duplicate total')
            total = int(match.group(1))
            continue
        match = SPIKE_COVERAGE.fullmatch(line)
        if match:
            require(coverage is None, 'registration log duplicate coverage')
            coverage = int(match.group(1))
            continue
        raise ValueError('registration log unexpected line: ' + line)
    require(total is not None, 'registration log total is missing')
    require(coverage is not None, 'registration log coverage is missing')
    return categories, total, coverage


def check_forbidden_spike_forms(counts, label):
    for name, count in counts.items():
        if name in SPIKE_FORBIDDEN or name.startswith('ps_') or name.startswith('psq_'):
            require(count == 0, 'forbidden form present in %s: %s' % (label, name))


def check_spike_execution(name, execution, build, scan):
    """The execution evidence: a guarded HMM count set or the skeeto image digest and counts.

    Every execution also carries the executed artifact's identity, and it must equal the recorded
    build object: an execution that names a different ELF than the one the record builds is refused.
    The build's scan word count must equal its text word count, and the execution's profile-8 scan
    word count must equal that scan, so a scan that does not belong to the recorded build is refused."""
    require(type(execution) is dict, 'spike execution for ' + name)
    require(execution.get('elf_sha256') == build['elf_sha256'],
            'spike execution ELF digest differs from the recorded build for ' + name)
    require(execution.get('text_words') == build['text_words'],
            'spike execution word count differs from the recorded build for ' + name)
    require(execution.get('fpu_form_counts') == build['fpu_form_counts'],
            'spike execution form counts differ from the recorded build for ' + name)
    require(scan.get('words') == build['text_words'],
            'spike scan words differ from the recorded build for ' + name)
    require(execution.get('profile8_words') == scan.get('words'),
            'spike execution profile-8 scan words differ from the recorded scan for ' + name)
    require(execution.get('profile8_keys') == KEYS, 'spike execution profile-8 key count for ' + name)
    if name == SPIKE_WORKLOADS[0]:
        words = execution.get('check_words')
        require(type(words) is list and len(words) == 4 and all(type(word) is int for word in words)
                and words == [8, 60, 127, 0], 'spike execution check words for ' + name)
        require(execution.get('tests') == 60, 'spike execution tests for ' + name)
        require(execution.get('failures') == 0, 'spike execution failures for ' + name)
        require(type(execution.get('retired')) is int and execution['retired'] > 0,
                'spike execution retired for ' + name)
        require(type(execution.get('log_length')) is int and execution['log_length'] > 0,
                'spike execution log length for ' + name)
        summary = execution.get('summary')
        require(type(summary) is str and '60/60 tests passed overall, 0 failures' in summary,
                'spike execution summary for ' + name)
        return
    require(execution.get('log_length') == 192, 'spike execution log length for ' + name)
    digest = execution.get('image_sha256')
    require(type(digest) is str and HEX64.fullmatch(digest) is not None,
            'spike execution image digest for ' + name)
    require(digest == SPIKE_SKEETO_IMAGE_SHA256, 'spike execution image digest for ' + name)
    require(type(execution.get('nonzero_bytes')) is int and execution['nonzero_bytes'] > 0,
            'spike execution nonzero bytes for ' + name)
    values = execution.get('distinct_values')
    require(type(values) is list and values and all(type(value) is int for value in values),
            'spike execution distinct values for ' + name)
    require(values == SPIKE_SKEETO_DISTINCT,
            'spike execution distinct values differ for ' + name)
    require(type(execution.get('retired')) is int and execution['retired'] > 0,
            'spike execution retired for ' + name)


def check_spike(root, expect_stop=False):
    """Validate the verdict record. A pass must satisfy every evidence field; --expect-stop accepts
    only a well-formed stop, so a correct stop is distinguishable from a tool crash."""
    data = strict_json(read_text(root / SPIKE, WORDS_LIMIT))
    require(type(data) is dict, 'spike record is not an object')
    require(data.get('schema') == SPIKE_SCHEMA, 'spike schema')
    verdict = data.get('verdict')
    require(verdict in ('pass', 'stop'), 'spike verdict is %r' % verdict)
    text = json.dumps(data)
    for kind, pattern in private_patterns():
        require(pattern not in text, 'private text (%s) in the spike record' % kind)
    for word in SPIKE_TIMING:
        require(word not in text, 'timing word %r in the spike record' % word)
    if expect_stop:
        require(verdict == 'stop', 'spike verdict is %r, expected stop' % verdict)
        stop = data.get('stop')
        require(type(stop) is dict, 'spike stop object')
        require(type(stop.get('failing_command')) is str and stop['failing_command'].strip(),
                'spike stop failing_command is empty')
        require(type(stop.get('reason')) is str and stop['reason'].strip(), 'spike stop reason is empty')
        require(stop.get('next_choices') == SPIKE_NEXT, 'spike stop next_choices')
        return {'verdict': 'stop', 'next_choices': len(SPIKE_NEXT)}
    if verdict == 'stop':
        raise SpikeStop(str(data.get('stop', {}).get('reason', 'the committed spike is a stop')))
    require(data.get('producer') == devkit_build.pinned(),
            'spike producer differs from fixtures/compiled/admission.json')
    recipe = strict_json(read_text(root / RECIPE, WORDS_LIMIT))
    recorded = data.get('recipe')
    require(type(recorded) is dict, 'spike recipe object')
    require(recorded.get('compile') == recipe['compile'], 'spike recipe compile differs from recipe-fpu.json')
    require(recorded.get('added') == list(FLOAT_FLAGS), 'spike recipe added flags')
    require(recorded.get('forbidden') == recipe['forbidden'], 'spike recipe forbidden flags')
    require(data.get('upstream_record_sha256') == sha_file(root / UPSTREAM),
            'spike upstream record digest differs')
    upstream = strict_json(read_text(root / UPSTREAM, WORDS_LIMIT))
    workloads = data.get('workloads')
    require(type(workloads) is list and len(workloads) == len(SPIKE_WORKLOADS),
            'spike workloads are not exactly %d' % len(SPIKE_WORKLOADS))
    by_name = {}
    for entry in workloads:
        require(type(entry) is dict, 'spike workload entry is not an object')
        name = entry.get('name')
        require(name in SPIKE_WORKLOADS and name not in by_name, 'spike workload name: ' + str(name))
        by_name[name] = entry
    require(set(by_name) == set(SPIKE_WORKLOADS), 'spike workload names')
    for name, up_name in zip(SPIKE_WORKLOADS, SPIKE_UPSTREAMS):
        entry = by_name[name]
        up = upstream_entry(upstream, up_name)
        pin = entry.get('upstream')
        require(type(pin) is dict, 'spike upstream pin for ' + name)
        require(pin.get('commit') == up['commit'], 'spike upstream commit for ' + name)
        require(pin.get('license') == up['license']['id'], 'spike upstream license for ' + name)
        require(pin.get('files') == {item['path']: item['sha256'] for item in up['files']},
                'spike upstream files for ' + name)
        build = entry.get('build')
        require(type(build) is dict, 'spike build for ' + name)
        require(type(build.get('elf_sha256')) is str and HEX64.fullmatch(build['elf_sha256']) is not None,
                'spike elf digest for ' + name)
        require(type(build.get('text_words')) is int and build['text_words'] > 0,
                'spike word count for ' + name)
        counts = build.get('fpu_form_counts')
        require(type(counts) is dict and counts, 'spike form counts for ' + name)
        require(all(type(value) is int and value >= 0 for value in counts.values()),
                'spike form count value for ' + name)
        for form in ('fadds', 'fmuls'):
            require(counts.get(form, 0) > 0, 'spike %s count is not positive for %s' % (form, name))
        check_forbidden_spike_forms(counts, name)
        scan = entry.get('scan')
        require(type(scan) is dict, 'spike scan for ' + name)
        require(scan.get('profile') == 8 and scan.get('keys') == KEYS,
                'spike scan profile or keys for ' + name)
        require(type(scan.get('words')) is int and scan['words'] > 0, 'spike scan words for ' + name)
        require(scan.get('refused') == [], 'spike scan refused words for ' + name)
        check_spike_execution(name, entry.get('execution'), build, scan)
    hmm = by_name[SPIKE_WORKLOADS[0]]
    for form in ('fadds', 'fmuls', 'stfs', 'stfd'):
        require(hmm['build']['fpu_form_counts'].get(form, 0) > 0, 'spike floor missing: ' + form)
    registration = hmm.get('registration')
    require(type(registration) is dict, 'spike registration object')
    require(registration.get('categories') == SPIKE_CATEGORIES, 'spike registration categories')
    require(type(registration.get('tests')) is int and registration['tests'] > 0,
            'spike registration tests')
    require(type(registration.get('coverage_cases')) is int and registration['coverage_cases'] > 0,
            'spike registration coverage_cases')
    require(registration.get('result_status') == 0, 'spike registration status')
    require(type(registration.get('retired')) is int and registration['retired'] > 0,
            'spike registration retired')
    categories = registration.get('category_tests')
    require(type(categories) is list and len(categories) == SPIKE_CATEGORIES,
            'spike category_tests is not %d entries' % SPIKE_CATEGORIES)
    names = set()
    for item in categories:
        require(type(item) is dict and set(item) == {'name', 'num_tests'},
                'spike category_tests entry shape')
        require(type(item['name']) is str and item['name'].strip() and item['name'] not in names,
                'spike category name')
        names.add(item['name'])
        require(type(item['num_tests']) is int and item['num_tests'] > 0, 'spike category count')
    require(registration['tests'] == sum(item['num_tests'] for item in categories),
            'spike tests differs from the category_tests sum')
    log = registration.get('log')
    require(type(log) is str, 'spike registration log')
    log_categories, log_total, log_coverage = parse_registration_text(log)
    require(log_categories == categories, 'spike registration log categories differ from category_tests')
    require(log_total == registration['tests'], 'spike registration log total differs from tests')
    require(log_coverage == registration['coverage_cases'], 'spike registration log coverage differs')
    require(type(hmm.get('registration_elf_sha256')) is str
            and HEX64.fullmatch(hmm['registration_elf_sha256']) is not None,
            'spike registration ELF digest')
    registration_scan = hmm.get('registration_scan')
    require(type(registration_scan) is dict, 'spike registration scan')
    require(registration_scan.get('profile') == 8 and registration_scan.get('keys') == KEYS,
            'spike registration scan profile or keys')
    require(type(registration_scan.get('words')) is int and registration_scan['words'] > 0,
            'spike registration scan words')
    require(registration_scan.get('refused') == [], 'spike registration scan refused words')
    configured = by_name[SPIKE_WORKLOADS[1]].get('configured')
    require(type(configured) is dict, 'spike configured object')
    for field in ('width', 'height', 'depth', 'iterations'):
        require(type(configured.get(field)) is int and configured[field] > 0,
                'spike configured %s' % field)
    abi = data.get('abi')
    require(type(abi) is dict and abi.get('status') == 'pass', 'spike abi status')
    observed = abi.get('observed')
    require(type(observed) is dict, 'spike abi observed')
    for form in ('stfd', 'lfd'):
        require(type(observed.get(form)) is int and observed[form] > 0,
                'spike abi %s count is not positive' % form)
    abi_build = abi.get('build')
    require(type(abi_build) is dict, 'spike abi build object')
    require(type(abi_build.get('elf_sha256')) is str
            and HEX64.fullmatch(abi_build['elf_sha256']) is not None,
            'spike abi elf digest')
    require(type(abi_build.get('text_words')) is int and abi_build['text_words'] > 0,
            'spike abi word count')
    abi_counts = abi_build.get('fpu_form_counts')
    require(type(abi_counts) is dict and abi_counts, 'spike abi form counts')
    require(all(type(value) is int and value >= 0 for value in abi_counts.values()),
            'spike abi form count value')
    for form in ('stfd', 'lfd'):
        require(abi_counts.get(form, 0) > 0, 'spike abi %s floor is not positive' % form)
    check_forbidden_spike_forms(abi_counts, 'abi')
    abi_scan = abi.get('scan')
    require(type(abi_scan) is dict, 'spike abi scan object')
    require(abi_scan.get('profile') == 8 and abi_scan.get('keys') == KEYS,
            'spike abi scan profile or keys')
    require(type(abi_scan.get('words')) is int and abi_scan['words'] > 0,
            'spike abi scan words')
    require(abi_scan.get('words') == abi_build['text_words'],
            'spike abi scan words differ from the build')
    require(abi_scan.get('refused') == [], 'spike abi scan refused words')
    require(data.get('stop') is None, 'spike pass record carries a stop object')
    return {'verdict': 'pass', 'workloads': len(workloads), 'forms': 4}


def refuse_relocations(data):
    """data is a big-endian ELF32 object; a section of type RELA (4) or REL (9) is refused."""
    require(len(data) >= 52 and data[:6] == b'\x7fELF\x01\x02', 'object is not big-endian ELF32')
    offset = struct.unpack_from('>I', data, 32)[0]
    size, count = struct.unpack_from('>HH', data, 46)
    require(size >= 40 and count > 0 and offset + size * count <= len(data),
            'object section table out of bounds')
    for index in range(count):
        kind = struct.unpack_from('>I', data, offset + size * index + 4)[0]
        require(kind not in (4, 9), 'object has a relocation section')


def run_tool(argv, cwd, env):
    """Run one assembler step with a timeout and a bounded output; any failure is a named ValueError."""
    with tempfile.TemporaryFile() as out:
        try:
            result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env, stdout=out,
                                    stderr=subprocess.STDOUT, timeout=300)
        except subprocess.TimeoutExpired:
            raise ValueError('assembler step timed out') from None
        out.seek(0)
        text = out.read(65537)
    require(len(text) <= 65536, 'assembler output excessive')
    require(result.returncode == 0, 'assembler failed: ' + text.decode(errors='replace')[:2000])
    return text.decode(errors='replace')


def render_words(data):
    def one(value):
        return json.dumps(value, separators=(', ', ': '))

    lines = ['{', ' "schema": %s,' % one(data['schema']), ' "producer": %s,' % one(data['producer']),
             ' "argv": %s,' % one(data['argv']), ' "words": [']
    lines.append(',\n'.join('  ' + one(entry) for entry in data['words']))
    lines += [' ],', ' "not_assembled": [']
    lines.append(',\n'.join('  ' + one(entry) for entry in data['not_assembled']))
    lines += [' ]', '}']
    return '\n'.join(lines) + '\n'


def assemble(root, archive, check_only):
    """Assemble encodings.s with the pinned producer and compare one word per instruction in file order."""
    _, rows = read_inventory(root)
    source = source_text(rows)
    data = read_words(root)
    require(read_text(root / SOURCE, INVENTORY_LIMIT) == source, 'encodings.s differs from the overlay')
    archive = Path(archive)
    try:
        with devkit_build.producer(archive) as (zig, env, work):
            (work / 'encodings.s').write_text(source, encoding='ascii')
            run_tool([zig] + ASSEMBLE, work, env)
            run_tool([zig] + EXTRACT, work, env)
            refuse_relocations((work / 'enc.o').read_bytes())
            binary = (work / 'enc.bin').read_bytes()
    except SystemExit as error:
        raise ValueError('producer: ' + str(error)) from None
    require(len(binary) == 4 * len(data['words']), 'word count differs from the recorded words')
    matched = 0
    for index, entry in enumerate(data['words']):
        require(binary[4 * index:4 * index + 4].hex() == entry['word'],
                'word differs from the recording: ' + entry['form_id'])
        matched += 1
    require([item['form_id'] for item in data['not_assembled']] == ['ps_sqrt'],
            'not_assembled must name exactly ps_sqrt')
    if not check_only:
        (root / SOURCE).write_text(source, encoding='ascii')
        (root / WORDS).write_text(render_words(data), encoding='ascii')
    return {'words': len(data['words']), 'matched': matched}


def read_ledger(path, columns, limit, id_pattern, label):
    """Return (comment lines, rows) of one ledger; every row is a dict over its columns."""
    comments, rows, seen, header = [], [], set(), False
    for line in read_text(path, limit).split('\n'):
        if line.startswith('#'):
            comments.append(line)
            continue
        if not line:
            continue
        fields = line.split('\t')
        if not header:
            require(fields == columns, label + ' header row')
            header = True
            continue
        require(len(fields) == len(columns), label + ' field count: ' + fields[0])
        require(all(field and field == field.strip() for field in fields),
                label + ' empty or padded field: ' + fields[0])
        row = dict(zip(columns, fields))
        name = row[columns[0]]
        require(re.fullmatch(id_pattern, name) is not None, label + ' id: ' + name)
        require(name not in seen, label + ' duplicate id: ' + name)
        seen.add(name)
        rows.append(row)
    require(header, label + ' header row is missing')
    return comments, rows


def check_semantics(root):
    comments, rows = read_ledger(root / SEMANTICS, LEDGER_COLUMNS, LEDGER_LIMIT,
                                 r'[a-z][a-z0-9_]*', 'semantics ledger')
    text = '\n'.join(comments)
    for item in SEMANTICS_HEADER:
        require(item in text, 'semantics ledger header item is missing: ' + item)
    by_id = {}
    for row in rows:
        name = row['rule_id']
        require(row['status'] in LEDGER_STATUSES, 'unresolved rule ' + name)
        require(row['source'] in LEDGER_SOURCES, 'semantics source: ' + name)
        if row['status'] == 'resolved':
            require(MANUAL_CITE.fullmatch(row['manual_cite']) is not None,
                    'resolved rule without a manual citation: ' + name)
            require(row['source'] == 'manual', 'resolved rule source is not manual: ' + name)
        else:
            require(PROJECT_CITE.fullmatch(row['manual_cite']) is not None,
                    'project rule without a project citation: ' + name)
            require(row['source'] in ('project-policy', 'hardware-unverified'),
                    'project rule source is manual: ' + name)
        by_id[name] = row
    missing = sorted(REQUIRED_RULE_IDS - set(by_id))
    require(not missing, 'missing required rules: ' + ' '.join(missing))
    extra = sorted(set(by_id) - REQUIRED_RULE_IDS)
    require(not extra, 'unexpected rules: ' + ' '.join(extra))
    require(len(rows) == len(REQUIRED_RULE_IDS),
            'semantics rows are %d, expected %d' % (len(rows), len(REQUIRED_RULE_IDS)))
    resolved = sum(1 for row in rows if row['status'] == 'resolved')
    project = len(rows) - resolved
    require(resolved == RESOLVED_RULES,
            'resolved rows are %d, expected %d' % (resolved, RESOLVED_RULES))
    require(project == PROJECT_RULES,
            'project-defined rows are %d, expected %d' % (project, PROJECT_RULES))
    inventory = read_text(root / SOURCE_INVENTORY, LEDGER_LIMIT)
    for token in INVENTORY_TOKENS:
        require(token in inventory, 'source inventory is missing: ' + token)
    return by_id


def check_contradictions(root, semantics):
    comments, rows = read_ledger(root / CONTRADICTIONS, CONTRADICTION_COLUMNS, LEDGER_LIMIT,
                                 r'C[0-9]{1,2}_[a-z][a-z0-9_]*', 'contradiction ledger')
    text = '\n'.join(comments)
    for item in CONTRADICTION_HEADER:
        require(item in text, 'contradiction ledger header item is missing: ' + item)
    by_id = {}
    for row in rows:
        name = row['id']
        require(row['status'] == 'superseded', 'contradiction status is not superseded: ' + name)
        require(row['superseded_report'] == SUPERSEDED_REPORT,
                'superseded report label is not public: ' + row['superseded_report'])
        for field in ('superseded_report', 'superseded_location'):
            require('/' not in row[field] and '\\' not in row[field],
                    'superseded label is a path: ' + name)
            require('.plan' + 'ning' not in row[field],
                    'superseded label is a planning locator: ' + name)
        require(LEDGER_CITE.fullmatch(row['manual_cite']) is not None, 'malformed citation: ' + name)
        target = row['rule_id']
        require(target in semantics, 'contradiction rule is missing: %s -> %s' % (name, target))
        require(semantics[target]['status'] in LEDGER_STATUSES,
                'contradiction target is not settled: ' + name)
        by_id[name] = row
    for name, target in REQUIRED_CONTRADICTIONS.items():
        require(name in by_id, 'missing required superseded claim: ' + name)
        require(by_id[name]['rule_id'] == target,
                'superseded claim %s points at %s, expected %s'
                % (name, by_id[name]['rule_id'], target))
    require(len(rows) == CONTRADICTION_ROWS,
            'contradiction rows are %d, expected %d' % (len(rows), CONTRADICTION_ROWS))
    superseded = sum(1 for row in rows if row['status'] == 'superseded')
    return {'contradictions': len(rows), 'superseded': superseded}


def check_ledger(root):
    semantics = check_semantics(root)
    counts = {'rules': len(semantics),
              'resolved': sum(1 for row in semantics.values() if row['status'] == 'resolved'),
              'project_defined': sum(1 for row in semantics.values()
                                     if row['status'] == 'project-defined')}
    if (root / CONTRADICTIONS).is_file():
        counts.update(check_contradictions(root, semantics))
    return counts


def private_patterns():
    """Built from parts so that this file does not match itself."""
    return [('planning directory', '.plan' + 'ning'), ('home prefix', '/Us' + 'ers/'),
            ('home prefix', '/ho' + 'me/'), ('home prefix', '~' + '/'),
            ('home variable', '$' + 'HOME'), ('home variable', '$' + '{HOME'),
            ('temporary directory', '/t' + 'mp/'), ('temporary directory', '/private/' + 'var'),
            ('temporary directory', '/var/' + 'folders'), ('load output', 'load ' + 'average')]


def check_public(root):
    files = sorted(root.glob('tools/fpu_*.py')) + sorted(root.glob('tests/fpu_*.py'))
    files += sorted(path for path in (root / FIXTURES).rglob('*') if not path.is_dir())
    require(files, 'no public files to scan')
    for path in files:
        require(path.stat().st_size <= WORDS_LIMIT, 'oversized file: ' + path.name)
        data = path.read_bytes()
        for kind, pattern in private_patterns():
            require(pattern.encode('ascii') not in data,
                    'private text (%s) in %s' % (kind, path.relative_to(root).as_posix()))
    return {'files': len(files)}


def read_bounds(root):
    """The bounds document with every runtime entry present, whole and positive."""
    data = strict_json(read_text(root / BOUNDS, INVENTORY_LIMIT))
    require(data.get('schema') == BOUNDS_SCHEMA, 'bounds schema')
    limits = data.get('runtime_seconds')
    require(isinstance(limits, dict), 'runtime_seconds is missing')
    missing = [key for key in RUNTIME_KEYS if key not in limits]
    require(not missing, 'runtime_seconds lacks ' + ' '.join(missing))
    extra = [key for key in limits if key not in RUNTIME_KEYS]
    require(not extra, 'runtime_seconds has an unmeasured entry ' + ' '.join(extra))
    for key in RUNTIME_KEYS:
        value = limits[key]
        require(type(value) is int and value > 0,
                'runtime bound is not a positive whole number: ' + key)
    return data


def check_runtime(root):
    """Re-run each measured mode and compare its wall time with the pre-registered bound."""
    limits = read_bounds(root)['runtime_seconds']
    within, over = 0, []
    for key, script, flag in RUNTIME_MODES:
        argv = [sys.executable, '-I', str(root / script), flag]
        elapsed = timed_mode(argv, key)
        if elapsed <= limits[key]:
            within += 1
        else:
            over.append('%s=%.2fs>%ds' % (key, elapsed, limits[key]))
    argv = [sys.executable, '-I', str(root / 'tools/fpu_bench_verdict.py'), '--self-test']
    elapsed = timed_mode(argv, VERDICT_SELF_TEST)
    if elapsed <= limits[VERDICT_SELF_TEST]:
        within += 1
    else:
        over.append('%s=%.2fs>%ds' % (VERDICT_SELF_TEST, elapsed, limits[VERDICT_SELF_TEST]))
    require(not over, 'over the measured bound: ' + ' '.join(over))
    return {'within': within}


def timed_mode(argv, key):
    """Wall seconds of one mode; a nonzero exit or a timeout is a failure, never a bound miss."""
    start = time.monotonic()
    try:
        result = subprocess.run(argv, cwd=str(ROOT), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        require(False, 'mode timed out: ' + key)
    elapsed = time.monotonic() - start
    require(result.returncode == 0,
            'mode %s failed: %s' % (key, (result.stderr or result.stdout).strip()[:200]))
    return elapsed


def receipt_text(root, path):
    """A receipt as bounded ASCII, with no private locator."""
    text = read_text(root / path, RECEIPT_LIMIT)
    for kind, pattern in private_patterns():
        require(pattern not in text,
                'private text (%s) in %s' % (kind, path.rsplit('/', 1)[-1]))
    return text


def case_counts(cells, label):
    """Three integer case-count cells, tolerating emphasis and thousands separators."""
    values = []
    for cell in cells:
        value = cell.replace('*', '').replace(',', '').strip()
        require(re.fullmatch(r'[0-9]+', value) is not None, label + ' is not a number')
        values.append(int(value))
    return values


def table_operations(text):
    """The operation rows, the per-column sums and the Total row of a case-count table."""
    names, sums, total = set(), [0, 0, 0], None
    for line in text.split('\n'):
        if not line.startswith('|'):
            continue
        cells = [cell.strip() for cell in line.strip('|').split('|')]
        if len(cells) < 4:
            continue
        label = cells[0]
        if re.fullmatch(r'f(32|64)_[A-Za-z0-9_]+', label):
            require(label not in names, 'duplicate operation row: ' + label)
            names.add(label)
            for index, value in enumerate(case_counts(cells[1:4], 'case count per operation: ' + label)):
                sums[index] += value
        elif 'Total' in label:
            total = tuple(case_counts(cells[1:4], 'total case count'))
    return names, tuple(sums), total


def require_operations(text, expected, label):
    names, sums, total = table_operations(text)
    missing = sorted(expected - names)
    extra = sorted(names - expected)
    require(not missing, label + ' lacks operations: ' + ' '.join(missing))
    require(not extra, label + ' has unexpected operations: ' + ' '.join(extra))
    # total is (compared, excluded, generated). A differential that excluded no
    # NaN cases is legitimate, so only compared and generated must be positive.
    require(total is not None and total[0] > 0 and total[2] > 0,
            label + ' total case count is missing or zero')
    require(sums == total,
            '%s per-operation sums %s differ from the total %s' % (label, sums, total))
    match = re.search(r'(?im)^\s*-\s*Case count:\s*([0-9,]+)\s+generated,\s*'
                      r'([0-9,]+)\s+compared,\s*([0-9,]+)\s+excluded', text)
    require(match is not None, label + ' case count line is not three numbers')
    generated, compared, excluded = (int(value.replace(',', '')) for value in match.groups())
    require((compared, excluded, generated) == total,
            '%s case count line %s differs from the table total %s'
            % (label, (generated, compared, excluded), total))
    return total[0]


def divergence_count(text, label):
    """Zero for a declared none, otherwise one or more fully described divergences."""
    match = re.search(r'(?im)^\s*-\s*Divergences:\s*([^\n]+)$', text)
    require(match is not None, label + ' lacks a Divergences line')
    value = match.group(1).strip().lower()
    if value.startswith('none') or value == '0':
        return 0
    require('manual resolution' in text.lower(),
            label + ' divergence row without the manual resolution')
    require(('model result' in text.lower() and
             ('tool result' in text.lower() or 'host result' in text.lower())),
            label + ' divergence row without the model and tool result')
    return 1


def check_testfloat_receipt(text):
    require(re.search(r'(?im)^\s*-\s*TestFloat release:\s*3e\s*$', text) is not None,
            'TestFloat receipt release is not 3e')
    require(re.search(r'(?im)^\s*-\s*TestFloat source commit:\s*`?([0-9a-f]{40})`?', text)
            is not None, 'TestFloat source commit is not a 40-hex commit')
    require(re.search(r'(?im)^\s*-\s*TestFloat archive SHA-256:\s*`?([0-9a-f]{64})`?', text)
            is not None, 'TestFloat archive SHA-256 is not a 64-hex digest')
    require(re.search(r'(?im)^\s*-\s*SoftFloat release:\s*3e\s*$', text) is not None,
            'SoftFloat receipt release is not 3e')
    require(re.search(r'(?im)^\s*-\s*SoftFloat source commit:\s*`?([0-9a-f]{40})`?', text)
            is not None, 'SoftFloat source commit is not a 40-hex commit')
    require(re.search(r'(?im)^\s*-\s*SoftFloat archive SHA-256:\s*`?([0-9a-f]{64})`?', text)
            is not None, 'SoftFloat archive SHA-256 is not a 64-hex digest')
    require(re.search(r'(?im)^\s*-\s*Compiler:', text) is not None,
            'TestFloat receipt lacks the build compiler')
    require(re.search(r'(?im)^\s*-\s*(?:SoftFloat|TestFloat) build flags:', text) is not None,
            'TestFloat receipt lacks the build flags')
    require('-DSOFTFLOAT_FAST_INT64' in text,
            'TestFloat receipt lacks the SoftFloat build flags')
    require(re.search(r'(?im)^\s*-\s*Operations:', text) is not None,
            'TestFloat receipt lacks the operations line')
    require(re.search(r'(?im)^\s*-\s*Case count:', text) is not None,
            'TestFloat receipt lacks the case count')
    require(re.search(r'(?im)^\s*-\s*Rounding modes:', text) is not None,
            'TestFloat receipt lacks the rounding modes')
    require('-tininessbefore' in text, 'TestFloat receipt lacks -tininessbefore')
    require(re.search(r'(?im)^\s*-\s*NaN checking:\s*off', text) is not None,
            'TestFloat receipt does not record NaN checking off')
    require(re.search(r'(?im)^\s*##\s*Exclusion rule', text) is not None,
            'TestFloat receipt lacks the exclusion rule')
    require('No TestFloat or SoftFloat output became a committed expected value' in text,
            'TestFloat receipt lacks the no-committed-values statement')
    require('temporary directory outside the repository' in text,
            'TestFloat receipt lacks the temporary-directory statement')
    require_operations(text, TESTFLOAT_OPERATIONS, 'TestFloat receipt')
    return divergence_count(text, 'TestFloat receipt')


def check_host_receipt(text):
    require(re.search(r'(?im)^\s*-\s*Compiler:', text) is not None,
            'host receipt lacks the compiler')
    for flag in ('-ffp-contract=off', '-frounding-math', '-fno-fast-math'):
        require(flag in text, 'host receipt lacks ' + flag)
    require(re.search(r'(?im)^\s*-\s*Rounding modes:', text) is not None,
            'host receipt lacks the rounding modes')
    require(re.search(r'(?im)^\s*-\s*Case count:', text) is not None,
            'host receipt lacks the case count')
    require('after-rounding' in text.lower(), 'host receipt lacks the after-rounding exclusion')
    require('underflow' in text.lower(), 'host receipt lacks the underflow exclusion')
    require('No host output became a committed expected value' in text,
            'host receipt lacks the no-committed-values statement')
    require('temporary directory outside the repository' in text,
            'host receipt lacks the temporary-directory statement')
    require_operations(text, HOST_OPERATIONS, 'host receipt')
    return divergence_count(text, 'host receipt')


def check_qemu_receipt(text):
    require(re.search(r'(?im)^\s*##\s*Probe command', text) is not None,
            'QEMU receipt lacks the probe command')
    require('GPL-2.0' in text, 'QEMU receipt lacks the GPL-2.0 notice')
    require('No QEMU output became a committed expected value' in text,
            'QEMU receipt lacks the no-committed-values statement')
    lower = text.lower()
    if 'unavailable' in lower or 'not found' in lower:
        require('limitation' in lower, 'QEMU receipt lacks the limitation')
        require('no qemu result is claimed' in lower,
                'QEMU receipt must state that no result is claimed')
        return 0
    model = re.search(r'(?im)^\s*-\s*CPU model:\s*([^\n]+)$', text)
    require(model is not None, 'QEMU receipt lacks the CPU model line')
    require(re.search(r'\b750(?:cl)?\b', model.group(1)) is not None,
            'QEMU receipt claims a run without an actual CPU model')
    require(re.search(r'(?im)^\s*-\s*Case count:\s*[1-9][0-9]*', text) is not None,
            'QEMU receipt claims a run with a zero case count')
    return divergence_count(text, 'QEMU receipt')


def check_receipts(root):
    """The three receipts, their required fields, and no generated case file."""
    for path in RECEIPTS:
        require((root / path).is_file(), 'missing file: ' + path.rsplit('/', 1)[-1])
    for path in sorted((root / FIXTURES).rglob('*')):
        if path.is_file() and GENERATED_CASE.search(path.name):
            raise ValueError('generated case file under the fixtures: ' + path.name)
    divergences = 0
    divergences += check_testfloat_receipt(receipt_text(root, TESTFLOAT_RECEIPT))
    divergences += check_host_receipt(receipt_text(root, HOST_RECEIPT))
    divergences += check_qemu_receipt(receipt_text(root, QEMU_RECEIPT))
    return {'receipts': len(RECEIPTS),
            'divergences': 'none' if divergences == 0 else divergences}


# ---------------------------------------------------------------------------
# Vector and known-answer checks (ORAC-06)
# ---------------------------------------------------------------------------

ADMIT_CASES_MIN = 1400
REFUSE_CASES_MIN = 300
KNOWN_MIN = 60
KNOWN_MAX = 80
ARITH_FORMS = ('fadd', 'fadds', 'fsub', 'fsubs', 'fmul', 'fmuls', 'fdiv', 'fdivs',
               'fmadd', 'fmadds', 'fmsub', 'fmsubs', 'fnmadd', 'fnmadds',
               'fnmsub', 'fnmsubs')
# The structured bulk families and the per-form sweep (plan 49-04). The BULK and SWEEP
# paths are named with the freeze constants above.
BULK_FAMILIES = 16
BULK_CASES = 256
SWEEP_FORM_WORDS = 64
SWEEP_PROFILE7_KEYS = 117
SWEEP_PROFILE8_KEYS = 166
SWEEP_ACCEPT = 49
# The frozen sweep header records the Phase-49 model digest. The file is decode-only, so a
# later model amendment must not rewrite it; check the header against this pin, not the model.
SWEEP_MODEL_SHA256 = '7acc3c2df1247a570517bd07a3bbdb0766649b71319df7e351b8759856f25084'
# The Phase-50 sweep is the same 231-word set filtered to the 32 scalar single-precision forms.
# The header carries the Phase-50 key count (117 CPU + 32 single forms) and the live model digest,
# so the frozen Phase-49 file and this one can be checked independently.
PHASE50_PROFILE7_KEYS = 117
PHASE50_PROFILE8_KEYS = 149
PHASE50_ACCEPT = 32
PHASE50_REFUSE = 199
PHASE50_FORMS = frozenset((
    'lfs', 'lfsu', 'stfs', 'stfsu', 'lfsx', 'lfsux', 'stfsx', 'stfsux',
    'fadds', 'fsubs', 'fmuls', 'fdivs',
    'fmadds', 'fmsubs', 'fnmadds', 'fnmsubs',
    'fsel', 'fneg', 'fabs', 'fnabs', 'fmr', 'frsp',
    'fctiw', 'fctiwz', 'fcmpo', 'fcmpu', 'mcrfs',
    'mffs', 'mtfsf', 'mtfsfi', 'mtfsb0', 'mtfsb1'))


def load_model(root, names):
    """Import the model under check and require the named public seams."""
    path = root / MODEL
    require(path.is_file(), 'missing model: ' + MODEL)
    require(path.stat().st_size <= WORDS_LIMIT, 'oversized model')
    spec = importlib.util.spec_from_file_location('fpu_reference_under_check', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(all(callable(getattr(module, name, None)) for name in names),
            'model lacks ' + ' or '.join(names))
    return module


def read_forms(root):
    """The overlay rows, the frozen refuse words and the not-assembled set."""
    _, inventory = read_inventory(root)
    rows = {row['form_id']: row for row in inventory}
    words = {}
    for path in (WORDS, CPU_WORDS):
        for entry in strict_json(read_text(root / path, WORDS_LIMIT))['words']:
            words[entry['form_id']] = int(entry['word'], 16)
    not_assembled = {item['form_id'] for item in read_words(root)['not_assembled']}
    refuse_words = {}
    for form, row in rows.items():
        if row['disposition'] == 'refuse' and form in words and form not in not_assembled:
            refuse_words[form] = words[form]
    return rows, refuse_words, not_assembled


def case_changes(out):
    items = out.split(',')
    return dict(item.split('=', 1) for item in items[1:] if '=' in item)


def case_mode(case, model):
    if case['in'] == '-':
        return model.RN_MODE
    values, _memory = model.parse_assignments(case['in'].split(','), False)
    return values.get('fpscr', 0) & 3


def check_mode_discrimination(cases, model):
    """For every arithmetic form, RZ, RP and RM must each differ from RN once."""
    groups = {}
    for case in cases:
        if case['form'] not in ARITH_FORMS or case['stop'] != model.RETIRED:
            continue
        parts = [item for item in case['in'].split(',') if not item.startswith('fpscr=')]
        key = (case['form'], case['word'], ','.join(parts))
        frt = (int(case['word'], 16) >> 21) & 31
        groups.setdefault(key, {})[case_mode(case, model)] = case_changes(
            case['out']).get('f%d' % frt)
    for form in ARITH_FORMS:
        differ = {model.RZ_MODE: False, model.RP_MODE: False, model.RM_MODE: False}
        for key, modes in groups.items():
            if key[0] != form or modes.get(model.RN_MODE) is None:
                continue
            for mode in differ:
                if modes.get(mode) is not None and modes[mode] != modes[model.RN_MODE]:
                    differ[mode] = True
        for mode, label in ((model.RZ_MODE, 'RZ'), (model.RP_MODE, 'RP'),
                            (model.RM_MODE, 'RM')):
            require(differ[mode], 'mode discrimination missing: %s %s' % (form, label))


def check_vectors(root):
    rows, refuse_words, not_assembled = read_forms(root)
    model = load_model(root, ('parse_cases', 'expect', 'decode', 'parse_assignments',
                              'bulk_blocks'))
    cases = model.parse_cases(read_text(root / VECTORS, WORDS_LIMIT), False, rows,
                              refuse_words)
    require(len(cases) <= model.MAX_CASES, 'too many cases')
    for case in cases:
        expected = model.expect(int(case['word'], 16), case['in'])
        require(expected == case['out'], 'vector differs from model: ' + case['case'])
        if case['stop'] != model.RETIRED:
            require(len(case['out'].split(',')) == 1,
                    'refused or faulting case lists a change: ' + case['case'])
    admits = sum(1 for case in cases if case['stop'] == model.RETIRED)
    refuses = sum(1 for case in cases if case['stop'] != model.RETIRED)
    require(admits >= ADMIT_CASES_MIN, 'admit cases are %d, expected at least %d'
            % (admits, ADMIT_CASES_MIN))
    require(refuses >= REFUSE_CASES_MIN, 'refuse cases are %d, expected at least %d'
            % (refuses, REFUSE_CASES_MIN))
    covered = {case['form'] for case in cases}
    retired = {case['form'] for case in cases if case['stop'] == model.RETIRED}
    for form, row in rows.items():
        if row['disposition'] == 'admit':
            require(form in retired, 'admit form with no retired vector: ' + form)
        elif form in refuse_words:
            require(form in covered, 'refuse form with no vector: ' + form)
        else:
            require(form not in covered, 'not-assembled form has a vector: ' + form)
    word_bearing = [form for form, row in rows.items()
                    if row['disposition'] == 'refuse' and form in refuse_words]
    require(len(word_bearing) == 15,
            'word-bearing refuse forms are %d, expected 15' % len(word_bearing))
    require(not_assembled == {'ps_sqrt'},
            'not-assembled forms are ' + ','.join(sorted(not_assembled)))
    labels = {case['label'] for case in cases}
    for label in model.POLICY_LABELS:
        require(label in labels, 'policy label with no case: ' + label)
    expected_stops = model.EXPECTED_STOPS
    for case in cases:
        require(case['stop'] == expected_stops[case['label']],
                'label/stop mismatch: ' + case['case'])
    for case in cases:
        decoded = model.decode(int(case['word'], 16))
        if rows[case['form']]['disposition'] == 'admit':
            if decoded is None:
                require(case['label'] in model.DECODE_REFUSED_LABELS,
                        'word does not decode to form: ' + case['case'])
            else:
                require(decoded[0] == case['form'],
                        'word does not decode to form: ' + case['case'])
        else:
            require(decoded is None, 'refused word decodes: ' + case['case'])
    check_mode_discrimination(cases, model)
    families = check_bulk(root, model)
    return {'admit': admits, 'refuse': refuses, 'forms': 49, 'refuse_forms': 16,
            'bulk_families': families}


def check_bulk(root, model):
    """Re-derive every 256-case bulk block and compare its canonical ASCII digest."""
    text = read_text(root / BULK, WORDS_LIMIT)
    lines = text.split('\n')
    header = [line for line in lines if line.startswith('#')]
    require(len(header) >= 2, 'bulk header is missing')
    match = re.search(r'families=([0-9]+) block=([0-9]+)', header[0])
    require(match is not None, 'bulk header lacks the family and block counts')
    require(int(match.group(1)) == BULK_FAMILIES,
            'bulk header families are %s, expected %d'
            % (match.group(1), BULK_FAMILIES))
    require(int(match.group(2)) == BULK_CASES,
            'bulk header block is %s, expected %d' % (match.group(2), BULK_CASES))
    require('sha256 of the ASCII vector lines joined by \\n' in header[1],
            'bulk header lacks the canonical serialization rule')
    entries = []
    for line in lines:
        if not line or line.startswith('#'):
            continue
        fields = line.split(' ')
        require(len(fields) == 4, 'bulk line field count: ' + line)
        names = ('family=', 'block=', 'cases=', 'sha256=')
        require(all(field.startswith(prefix) for field, prefix in zip(fields, names)),
                'bulk line shape: ' + line)
        entries.append({'family': fields[0][7:], 'block': fields[1][6:],
                        'cases': fields[2][6:], 'sha256': fields[3][7:]})
    require(len(entries) == BULK_FAMILIES,
            'bulk families are %d, expected %d' % (len(entries), BULK_FAMILIES))
    blocks = dict(model.bulk_blocks())
    require(set(blocks) == {entry['family'] for entry in entries},
            'bulk families differ from the model')
    for entry in entries:
        family, block = entry['family'], entry['block']
        require(block == '0',
                'bulk block index is %s, expected 0: family=%s' % (block, family))
        require(entry['cases'] == str(BULK_CASES),
                'bulk block cases are %s, expected %d: family=%s block=%s'
                % (entry['cases'], BULK_CASES, family, block))
        block_lines = blocks[family]
        require(len(block_lines) == BULK_CASES,
                'bulk block has %d cases, expected %d: family=%s block=%s'
                % (len(block_lines), BULK_CASES, family, block))
        for item in block_lines:
            require(item.isascii() and '\r' not in item,
                    'bulk block is not canonical ASCII with LF endings: family=%s block=%s'
                    % (family, block))
        digest = hashlib.sha256('\n'.join(block_lines).encode('ascii')).hexdigest()
        require(digest == entry['sha256'],
                'bulk digest differs for family=%s block=%s' % (family, block))
    return len(entries)


def sweep_header(text):
    """The word count and the profile-7/profile-8 key counts from the sweep header."""
    lines = [line for line in text.split('\n') if line.startswith('#')]
    require(lines, 'sweep header is missing')
    match = re.search(r'words=([0-9]+) profile7_keys=([0-9]+) profile8_keys=([0-9]+)',
                      lines[0])
    require(match is not None, 'sweep header lacks the word and key counts')
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def check_sweep(root):
    """Re-derive every word verdict and enforce the profile-7 legacy refusal set."""
    rows, _refuse_words, not_assembled = read_forms(root)
    words = {}
    for path in (WORDS, CPU_WORDS):
        for entry in strict_json(read_text(root / path, WORDS_LIMIT))['words']:
            words[entry['form_id']] = int(entry['word'], 16)
    form_words = {}
    for form, row in rows.items():
        if row['disposition'] == 'admit':
            form_words[form] = words[form]
        elif row['disposition'] == 'refuse' and form in words and form not in not_assembled:
            form_words[form] = words[form]
    require(len(form_words) == SWEEP_FORM_WORDS,
            'sweep form words are %d, expected %d'
            % (len(form_words), SWEEP_FORM_WORDS))
    keys7 = devkit_scan.admitted_keys(7, root)
    keys8 = devkit_scan.admitted_keys(8, root)
    text = read_text(root / SWEEP, WORDS_LIMIT)
    count, header7, header8 = sweep_header(text)
    require(header8 == SWEEP_PROFILE8_KEYS,
            'sweep header profile-8 keys are %d, expected %d'
            % (header8, SWEEP_PROFILE8_KEYS))
    require(header7 == SWEEP_PROFILE7_KEYS,
            'sweep header profile-7 keys are %d, expected %d'
            % (header7, SWEEP_PROFILE7_KEYS))
    # The sweep is decode-only evidence and its header is frozen provenance: it records the
    # Phase-49 model digest, not the live one, so a model amendment (e.g. the Phase-50 FPCC
    # correction) leaves the frozen file byte-identical.
    require('model_sha256=' + SWEEP_MODEL_SHA256 in text.split('\n')[0],
            'sweep header model digest differs from the pinned Phase-49 digest')
    entries, seen = [], set()
    for line in text.split('\n'):
        if not line or line.startswith('#'):
            continue
        fields = line.split(' ')
        require(len(fields) == 3, 'sweep line field count: ' + line)
        names = ('word=', 'profile8=', 'profile7=')
        require(all(field.startswith(prefix) for field, prefix in zip(fields, names)),
                'sweep line shape: ' + line)
        value = fields[0][5:]
        require(re.fullmatch(r'[0-9A-F]{8}', value) is not None, 'sweep word: ' + value)
        word = int(value, 16)
        require(word not in seen, 'duplicate sweep word: %08X' % word)
        seen.add(word)
        profile8, profile7 = fields[1][9:], fields[2][9:]
        require(profile8 in ('accept', 'refuse') and profile7 in ('accept', 'refuse'),
                'sweep verdict: ' + line)
        entries.append({'word': word, 'profile8': profile8, 'profile7': profile7})
    present = {entry['word'] for entry in entries}
    for form in sorted(form_words):
        require(form_words[form] in present, 'sweep file lacks form word: ' + form)
    require(len(entries) == count,
            'sweep file has %d word lines, header says %d' % (len(entries), count))
    accept = 0
    for entry in entries:
        word = entry['word']
        key = devkit_scan.key_of(word)
        want8 = 'accept' if key in keys8 else 'refuse'
        want7 = 'accept' if key in keys7 else 'refuse'
        if entry['profile8'] == 'accept' and entry['profile7'] != 'refuse':
            raise ValueError('profile-7 admits a profile-8 form: word=%08X' % word)
        require(entry['profile8'] == want8,
                'sweep profile-8 verdict differs at word=%08X: %s expected %s'
                % (word, entry['profile8'], want8))
        require(entry['profile7'] == want7,
                'sweep profile-7 verdict differs at word=%08X: %s expected %s'
                % (word, entry['profile7'], want7))
        if want8 == 'accept':
            accept += 1
    require(accept == SWEEP_ACCEPT,
            'sweep profile8=accept words are %d, expected %d'
            % (accept, SWEEP_ACCEPT))
    require(not_assembled == {'ps_sqrt'},
            'not-assembled forms are ' + ','.join(sorted(not_assembled)))
    refuses = sum(1 for entry in entries if entry['profile7'] == 'refuse')
    return {'words': len(entries), 'profile8_accept': accept,
            'profile7_refuse': refuses}


def check_sweep_phase50(root):
    """Re-derive the Phase-50 file: the 32 single-form accepts over the same 231 words.

    Each word's profile-8 verdict is the model's decoded form filtered to the Phase-50 single
    forms; every other word (the 17 double forms and the invalid neighbors) must refuse. Profile 7
    refuses every word. The header records the Phase-50 key count and the live model digest.
    """
    rows, _refuse_words, not_assembled = read_forms(root)
    words = {}
    for path in (WORDS, CPU_WORDS):
        for entry in strict_json(read_text(root / path, WORDS_LIMIT))['words']:
            words[entry['form_id']] = int(entry['word'], 16)
    form_words = {}
    for form, row in rows.items():
        if row['disposition'] == 'admit':
            form_words[form] = words[form]
        elif row['disposition'] == 'refuse' and form in words and form not in not_assembled:
            form_words[form] = words[form]
    require(len(form_words) == SWEEP_FORM_WORDS,
            'Phase-50 sweep form words are %d, expected %d'
            % (len(form_words), SWEEP_FORM_WORDS))
    keys7 = devkit_scan.admitted_keys(7, root)
    text = read_text(root / SWEEP50, WORDS_LIMIT)
    count, header7, header8 = sweep_header(text)
    require(header7 == PHASE50_PROFILE7_KEYS,
            'Phase-50 sweep header profile-7 keys are %d, expected %d'
            % (header7, PHASE50_PROFILE7_KEYS))
    require(header8 == PHASE50_PROFILE8_KEYS,
            'Phase-50 sweep header profile-8 keys are %d, expected %d'
            % (header8, PHASE50_PROFILE8_KEYS))
    require('model_sha256=' + hashlib.sha256((root / MODEL).read_bytes()).hexdigest()
            in text.split('\n')[0],
            'Phase-50 sweep header model digest differs from the live model')
    entries, seen = [], set()
    for line in text.split('\n'):
        if not line or line.startswith('#'):
            continue
        fields = line.split(' ')
        require(len(fields) == 3, 'Phase-50 sweep line field count: ' + line)
        names = ('word=', 'profile8=', 'profile7=')
        require(all(field.startswith(prefix) for field, prefix in zip(fields, names)),
                'Phase-50 sweep line shape: ' + line)
        value = fields[0][5:]
        require(re.fullmatch(r'[0-9A-F]{8}', value) is not None, 'Phase-50 sweep word: ' + value)
        word = int(value, 16)
        require(word not in seen, 'duplicate Phase-50 sweep word: %08X' % word)
        seen.add(word)
        profile8, profile7 = fields[1][9:], fields[2][9:]
        require(profile8 in ('accept', 'refuse') and profile7 in ('accept', 'refuse'),
                'Phase-50 sweep verdict: ' + line)
        entries.append({'word': word, 'profile8': profile8, 'profile7': profile7})
    present = {entry['word'] for entry in entries}
    for form in sorted(form_words):
        require(form_words[form] in present, 'Phase-50 sweep file lacks form word: ' + form)
    require(len(entries) == count,
            'Phase-50 sweep file has %d word lines, header says %d' % (len(entries), count))
    model = load_model(root, ('decode',))
    accept = 0
    for entry in entries:
        word = entry['word']
        decoded = model.decode(word)
        want8 = 'accept' if decoded is not None and decoded[0] in PHASE50_FORMS else 'refuse'
        want7 = 'accept' if devkit_scan.key_of(word) in keys7 else 'refuse'
        if entry['profile8'] == 'accept' and entry['profile7'] != 'refuse':
            raise ValueError('Phase-50 profile-7 admits a profile-8 form: word=%08X' % word)
        require(entry['profile8'] == want8,
                'Phase-50 sweep profile-8 verdict differs at word=%08X: %s expected %s'
                % (word, entry['profile8'], want8))
        require(entry['profile7'] == want7,
                'Phase-50 sweep profile-7 verdict differs at word=%08X: %s expected %s'
                % (word, entry['profile7'], want7))
        if want8 == 'accept':
            accept += 1
    require(accept == PHASE50_ACCEPT,
            'Phase-50 sweep profile8=accept words are %d, expected %d'
            % (accept, PHASE50_ACCEPT))
    refuse8 = sum(1 for entry in entries if entry['profile8'] == 'refuse')
    require(refuse8 == PHASE50_REFUSE,
            'Phase-50 sweep profile8=refuse words are %d, expected %d'
            % (refuse8, PHASE50_REFUSE))
    refuses = sum(1 for entry in entries if entry['profile7'] == 'refuse')
    require(refuses == count,
            'Phase-50 sweep profile7=refuse words are %d, expected %d' % (refuses, count))
    require(not_assembled == {'ps_sqrt'},
            'not-assembled forms are ' + ','.join(sorted(not_assembled)))
    return {'words': len(entries), 'profile8_accept': accept,
            'profile8_refuse': refuse8, 'profile7_refuse': refuses}


def known_matches(model, case):
    """Re-derive one answer: its listed stop and changes must be the model's state."""
    stop, before, after = model.run(int(case['word'], 16), case['in'])
    items = case['out'].split(',')
    if items[0] != 'stop=' + stop:
        return False
    values, memory = model.parse_assignments(items[1:], True)
    wanted = before.copy()
    model.overlay(wanted, values, memory)
    return wanted.same(after)


def check_known(root):
    rows, refuse_words, _not_assembled = read_forms(root)
    model = load_model(root, ('parse_cases', 'run', 'parse_assignments', 'overlay'))
    text = read_text(root / ANSWERS, WORDS_LIMIT)
    cases = model.parse_cases(text, True, rows, refuse_words)
    require(KNOWN_MIN <= len(cases) <= KNOWN_MAX,
            'known answer count outside 60-80: %d' % len(cases))
    lines = text.split('\n')
    for index, line in enumerate(lines):
        if not line.startswith('case='):
            continue
        ident = line.split(' ', 1)[0][5:]
        require(index > 0 and lines[index - 1].startswith('# derive=')
                and lines[index - 1][len('# derive='):].strip(),
                'known answer without a derivation: ' + ident)
    admitted = {form for form, row in rows.items() if row['disposition'] == 'admit'}
    missing = admitted - {case['form'] for case in cases}
    require(not missing, 'admit form with no known answer: ' + min(missing, default=''))
    tags = {tag for case in cases for tag in case['tags']}
    for tag in model.EDGE_TAGS:
        require(tag in tags, 'edge tag with no answer: ' + tag)
    for case in cases:
        require(known_matches(model, case), 'known answer disagrees: ' + case['case'])
    return {'known': len(cases), 'forms': len(admitted)}


def expect_failure(label, diagnostic, action):
    try:
        action()
    except ValueError as error:
        require(diagnostic in str(error),
                'self-test %s failed for another reason: %s' % (label, error))
        return
    raise ValueError('self-test fault not caught: ' + label)


def edit(root, name, old, new):
    path = root / name
    text = path.read_text(encoding='ascii')
    require(old in text, 'self-test mutation anchor missing: ' + old)
    path.write_text(text.replace(old, new, 1), encoding='ascii')


def edit_all(root, name, old, new):
    path = root / name
    text = path.read_text(encoding='ascii')
    require(old in text, 'self-test mutation anchor missing: ' + old)
    path.write_text(text.replace(old, new), encoding='ascii')


def drop_cases(root, name, prefix):
    path = root / name
    lines = path.read_text(encoding='ascii').split('\n')
    kept = [line for line in lines if not line.startswith(prefix)]
    require(len(kept) < len(lines), 'self-test mutation anchor missing: ' + prefix)
    path.write_text('\n'.join(kept), encoding='ascii')


def keep_cases(root, name, limit):
    path = root / name
    lines = path.read_text(encoding='ascii').split('\n')
    kept, count = [], 0
    for line in lines:
        if line.startswith('case='):
            count += 1
            if count > limit:
                continue
        kept.append(line)
    require(count > limit, 'self-test mutation anchor missing: cases')
    path.write_text('\n'.join(kept), encoding='ascii')


def drop_lines(root, name, predicate):
    path = root / name
    lines = path.read_text(encoding='ascii').split('\n')
    kept = [line for line in lines if not predicate(line)]
    require(len(kept) < len(lines), 'self-test mutation anchor missing: lines')
    path.write_text('\n'.join(kept), encoding='ascii')


def vector_known_faults():
    """Planted vector and known-answer faults, each with its named diagnostic."""
    def change(name, old, new):
        return lambda root: edit(root, name, old, new)

    def change_all(name, old, new):
        return lambda root: edit_all(root, name, old, new)

    def retired_under_policy_label(root):
        """Make the faulting lfs/12 case retire while keeping its policy label."""
        model = load_model(root, ('expect',))
        path = root / VECTORS
        lines = path.read_text(encoding='ascii').split('\n')
        for index, line in enumerate(lines):
            if not line.startswith('case=lfs/12 '):
                continue
            word = re.search(r'word=([0-9a-f]{8})', line)
            require(word is not None, 'self-test mutation anchor missing: lfs/12 word')
            new_in = 'r4=80100000,m@80100000=40400000'
            out = model.expect(int(word.group(1), 16), new_in)
            lines[index] = re.sub(r'in:\S+ out:\S+', 'in:' + new_in + ' out:' + out, line)
            break
        else:
            raise ValueError('self-test mutation anchor missing: case=lfs/12')
        path.write_text('\n'.join(lines), encoding='ascii')

    return [
        ('vector_changed_line', 'vector differs from model',
         change(VECTORS, 'pc=80010004', 'pc=80010008'), check_vectors),
        ('vector_form_without_case', 'admit form with no retired vector: fadd',
         lambda root: drop_cases(root, VECTORS, 'case=fadd/'), check_vectors),
        ('vector_policy_label_without_case',
         'policy label with no case: project_fp_unavailable',
         change_all(VECTORS, 'label=project_fp_unavailable', 'label=-'), check_vectors),
        ('vector_label_stop_mismatch', 'label/stop mismatch: lfs/12',
         retired_under_policy_label, check_vectors),
        ('vector_missing_mode', 'mode discrimination missing: fadd RZ',
         lambda root: drop_lines(root, VECTORS,
                                 lambda line: line.startswith('case=fadd/')
                                 and 'fpscr=00000001' in line), check_vectors),
        ('known_without_derivation', 'known answer without a derivation',
         change(ANSWERS, '# derive=', '# note='), check_known),
        ('known_count_below_60', 'known answer count outside 60-80',
         lambda root: keep_cases(root, ANSWERS, 50), check_known),
        ('known_unknown_cite', 'bad cite',
         change(ANSWERS, 'cite=750CL:12', 'cite=XYZ:1'), check_known),
        ('known_edge_without_answer', 'edge tag with no answer: tininess',
         change_all(ANSWERS, 'edge=tininess', 'edge=-'), check_known),
        ('known_missing_form', 'admit form with no known answer: fadd',
         lambda root: drop_cases(root, ANSWERS, 'case=fadd/'), check_known),
        ('known_model_disagrees', 'known answer disagrees',
         change(ANSWERS, 'f3=4008000000000000', 'f3=4008000000000001'), check_known),
    ]


def bulk_sweep_faults():
    """Planted bulk-digest and sweep faults, each with its named diagnostic."""
    def change(name, old, new):
        return lambda root: edit(root, name, old, new)

    def flip_bulk_digest(root):
        path = root / BULK
        lines = path.read_text(encoding='ascii').split('\n')
        for index, line in enumerate(lines):
            if line.startswith('family='):
                lines[index] = line[:-1] + ('0' if line[-1] != '0' else '1')
                break
        else:
            raise ValueError('self-test mutation anchor missing: bulk digest')
        path.write_text('\n'.join(lines), encoding='ascii')

    def flip_sweep_verdict(root):
        path = root / SWEEP
        lines = path.read_text(encoding='ascii').split('\n')
        for index, line in enumerate(lines):
            if 'profile8=accept' in line:
                lines[index] = line.replace('profile8=accept', 'profile8=refuse', 1)
                break
        else:
            raise ValueError('self-test mutation anchor missing: profile8 accept')
        path.write_text('\n'.join(lines), encoding='ascii')

    def sweep_profile7_accept(root):
        path = root / SWEEP
        lines = path.read_text(encoding='ascii').split('\n')
        for index, line in enumerate(lines):
            if 'profile8=accept' in line and line.endswith('profile7=refuse'):
                lines[index] = line[:-len('refuse')] + 'accept'
                break
        else:
            raise ValueError('self-test mutation anchor missing: profile7 refuse')
        path.write_text('\n'.join(lines), encoding='ascii')

    def drop_sweep_form_word(root):
        words = {}
        for path in (WORDS, CPU_WORDS):
            for entry in strict_json((root / path).read_text(encoding='ascii'))['words']:
                words.setdefault(entry['form_id'], int(entry['word'], 16))
        target = 'word=%08X' % words['fadd']
        path = root / SWEEP
        lines = path.read_text(encoding='ascii').split('\n')
        kept = [line for line in lines if not line.startswith(target)]
        require(len(kept) < len(lines), 'self-test mutation anchor missing: fadd word')
        path.write_text('\n'.join(kept), encoding='ascii')

    return [
        ('bulk_flipped_digest', 'bulk digest differs for family=',
         flip_bulk_digest, check_vectors),
        ('bulk_cases_255', 'bulk block cases are 255, expected 256',
         change(BULK, 'cases=256', 'cases=255'), check_vectors),
        ('bulk_crlf_block', 'bulk block is not canonical ASCII with LF endings',
         change(MODEL, 'BULK_LINE_END = ""', 'BULK_LINE_END = "\\r"'), check_vectors),
        ('sweep_flipped_word', 'sweep profile-8 verdict differs at word=',
         flip_sweep_verdict, check_sweep),
        ('sweep_profile7_accept', 'profile-7 admits a profile-8 form',
         sweep_profile7_accept, check_sweep),
        ('sweep_missing_form_word', 'sweep file lacks form word: fadd',
         drop_sweep_form_word, check_sweep),
    ]


def edit_words(root, change):
    data = strict_json((root / WORDS).read_text(encoding='ascii'))
    change(data)
    (root / WORDS).write_text(json.dumps(data) + '\n', encoding='ascii')


def mutate_row(root, name, columns, row_id, changes):
    """Rewrite one ledger row in place; a missing anchor is a self-test bug, not a fault."""
    path = root / name
    lines = path.read_text(encoding='ascii').split('\n')
    found = False
    for index, line in enumerate(lines):
        if not line or line.startswith('#'):
            continue
        fields = line.split('\t')
        if fields[0] == row_id:
            row = dict(zip(columns, fields))
            row.update(changes)
            lines[index] = '\t'.join(row[column] for column in columns)
            found = True
            break
    require(found, 'self-test ledger row missing: ' + row_id)
    path.write_text('\n'.join(lines), encoding='ascii')


def delete_row(root, name, row_id):
    path = root / name
    lines = path.read_text(encoding='ascii').split('\n')
    kept = [line for line in lines if line.split('\t')[0] != row_id]
    require(len(kept) < len(lines), 'self-test ledger row missing: ' + row_id)
    path.write_text('\n'.join(kept), encoding='ascii')


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def is_digest(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def read_bytes(root, path):
    require((root / path).is_file(), 'missing file: ' + path.rsplit('/', 1)[-1])
    require((root / path).stat().st_size <= WORDS_LIMIT, 'oversized file: ' + path)
    return (root / path).read_bytes()


def git_environment():
    """No inherited GIT_ variable may point the proof at another repository."""
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_NO_REPLACE_OBJECTS='1', GIT_OPTIONAL_LOCKS='0', LC_ALL='C')
    return env


def git_command(root, *args):
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True,
                          env=git_environment())


def git(root, *args):
    result = git_command(root, *args)
    require(not result.returncode, 'git %s failed: %s' %
            (args[0], result.stderr.decode('ascii', 'replace').strip()))
    return result.stdout


def commits_of(root, *args):
    ids = git(root, *args).decode('ascii').split()
    require(all(re.fullmatch(r'[0-9a-f]{40}', item) for item in ids), 'invalid commit identity')
    return ids


def is_ancestor(root, older, newer):
    relation = git_command(root, 'merge-base', '--is-ancestor', older, newer)
    require(relation.returncode in (0, 1), 'cannot resolve required ancestry')
    return relation.returncode == 0


def blob(root, commit_id, path):
    name = path.rsplit('/', 1)[-1]
    entry = git(root, 'ls-tree', commit_id, '--', path).decode('ascii').splitlines()
    require(len(entry) == 1, 'missing from a commit: ' + name)
    mode, kind, identity = entry[0].split()[:3]
    require(kind == 'blob' and mode in ('100644', '100755'), 'not a regular file: ' + name)
    return git(root, 'cat-file', 'blob', identity)


def parse_amendments(data):
    value = strict_json(data.decode('ascii'))
    require(type(value) is dict and set(value) == {'amendments'} and
            type(value['amendments']) is list, 'amendments.json shape')
    for entry in value['amendments']:
        require(type(entry) is dict and
                set(entry) == {'reason', 'manual_section', 'inputs_sha256'} and
                all(type(entry[key]) is str and entry[key].strip()
                    for key in ('reason', 'manual_section')), 'amendment entry shape')
        pins = entry['inputs_sha256']
        require(type(pins) is dict and pins and set(pins) <= set(FROZEN) and
                all(is_digest(pin) for pin in pins.values()), 'amendment pins')
        require(not set(pins) & set(UNAMENDABLE),
                'bounds.json and baseline.md may never be amended')
    return value['amendments']


def unavailable(root):
    """The reason no history can be proved here, or None for a full checkout of root."""
    top = git_command(root, 'rev-parse', '--show-toplevel')
    here = not top.returncode and Path(top.stdout.decode().strip()).resolve() == root.resolve()
    if not (root / '.git').exists() and not (root / '.git').is_symlink():
        if not top.returncode and not here:
            return 'nested_export'
        if top.returncode == 128 and b'not a git repository' in top.stderr.lower():
            return 'export'
    require(here, 'cannot establish checkout identity')
    shallow = git(root, 'rev-parse', '--is-shallow-repository').strip()
    require(shallow in (b'true', b'false'), 'invalid shallow status')
    return 'shallow' if shallow == b'true' else None


def require_clean_production(root):
    """src and include on disk are exactly HEAD, if they exist."""
    message = 'uncommitted src or include change has no verifiable ancestry'
    require(not git(root, 'status', '--porcelain', '--untracked-files=all', '--',
                    *PRODUCTION), message)
    committed = {}
    for entry in git(root, 'ls-tree', '-r', '-z', 'HEAD', '--', *PRODUCTION).split(b'\0'):
        if entry:
            meta, path = entry.split(b'\t', 1)
            mode, kind, identity = meta.decode('ascii').split()
            require(kind == 'blob' and mode in ('100644', '100755'),
                    'src or include holds something other than a regular file')
            committed[os.fsdecode(path)] = identity
    present = []
    for top in PRODUCTION:
        require(not (root / top).is_symlink(), message)
        if not (root / top).is_dir():
            continue
        for folder, folders, files in os.walk(root / top):
            links = [name for name in folders if (Path(folder) / name).is_symlink()]
            for name in files + links:
                path = (Path(folder) / name).relative_to(root).as_posix()
                if name == '.DS_Store' and path not in committed:
                    continue
                require(path in committed and not (root / path).is_symlink(),
                        message + ': ' + path)
                present.append(path)
    require(sorted(present) == sorted(committed), message)
    if present:
        found = git(root, 'hash-object', '--no-filters', '--', *present).decode('ascii').split()
        for path, identity in zip(present, found):
            require(identity == committed[path], message + ': ' + path)


def check_amendment(root, commit_id, earlier, frozen=FROZEN):
    """One commit after the freeze that touches a pinned file or amendments.json."""
    short = commit_id[:12]
    subject = git(root, 'log', '-1', '--format=%s', commit_id).decode('utf-8', 'replace')
    require(subject.startswith(PREFIX), 'change to a frozen input lacks the prefix: ' + short)
    require(len(commits_of(root, 'rev-list', '--parents', '-n', '1', commit_id)) == 2,
            'amendment is not a single-parent commit: ' + short)
    changed = git(root, 'diff-tree', '-r', '--no-renames', '--no-commit-id', '--name-only', '-z',
                  commit_id + '^', commit_id).decode('utf-8', 'replace').split('\0')
    require(not any(path.split('/')[0] in PRODUCTION for path in changed),
            'amendment touches src or include: ' + short)
    require(not set(changed) & set(UNAMENDABLE),
            'bounds.json and baseline.md may never be amended')
    old = parse_amendments(blob(root, commit_id + '^', AMENDMENTS))
    new = parse_amendments(blob(root, commit_id, AMENDMENTS))
    require(old == earlier and new[:len(old)] == old,
            'amendment rewrites an earlier entry: ' + short)
    require(len(new) == len(old) + 1, 'amendment must append exactly one entry: ' + short)
    expected = {path: sha256(blob(root, commit_id, path)) for path in changed if path in frozen}
    require(new[-1]['inputs_sha256'] == expected,
            'amendment entry differs from the changed files: ' + short)
    return new


def check_history(root, freeze_sha256=FREEZE_SHA256, amendments_sha256=AMENDMENTS_SHA256,
                  phase_start=PHASE_START, frozen=FROZEN):
    """Frozen bytes, then commit order. A shallow clone or export proves the bytes only."""
    root = Path(root).resolve()
    manifest_bytes = read_bytes(root, FREEZE)
    require(sha256(manifest_bytes) == freeze_sha256, 'freeze.json differs from the recorded digest')
    manifest = strict_json(manifest_bytes.decode('ascii'))
    require(type(manifest) is dict and
            set(manifest) == {'fpu_model_version', 'phase_start', 'inputs_sha256'},
            'freeze.json keys')
    require(type(manifest['fpu_model_version']) is int and manifest['fpu_model_version'] == 1,
            'freeze.json model version')
    start, pins = manifest['phase_start'], manifest['inputs_sha256']
    require(start == phase_start, 'freeze.json phase_start differs')
    require(type(pins) is dict and set(pins) == set(frozen) and
            all(is_digest(pin) for pin in pins.values()),
            'freeze.json must pin the frozen inputs')
    amendments_bytes = read_bytes(root, AMENDMENTS)
    amendments = parse_amendments(amendments_bytes)
    require(sha256(amendments_bytes) == amendments_sha256,
            'amendments.json differs from the recorded digest')
    effective = dict(pins)
    for entry in amendments:
        effective.update(entry['inputs_sha256'])
    for path in frozen:
        require(sha256(read_bytes(root, path)) == effective[path],
                'frozen input changed: ' + path)

    counts = {'pinned': len(frozen),
              'amendments': 'empty' if not amendments else len(amendments)}
    reason = unavailable(root)
    if reason:
        if reason == 'shallow':
            require_clean_production(root)
        return dict(status='history_unavailable', reason=reason, **counts)

    grafts = root / git(root, 'rev-parse', '--git-path', 'info/grafts').decode().strip()
    require(not (grafts.is_file() and grafts.stat().st_size), 'grafted Git ancestry')
    introduced = commits_of(root, 'log', '--full-history', '--diff-filter=A', '--format=%H',
                            'HEAD', '--', FREEZE)
    require(len(introduced) == 1, 'expected exactly one commit adding freeze.json')
    freeze = introduced[0]
    require(not commits_of(root, 'rev-list', '--full-history', '--no-merges', freeze + '..HEAD',
                           '--', FREEZE) and
            blob(root, freeze, FREEZE) == manifest_bytes == blob(root, 'HEAD', FREEZE),
            'freeze.json changed after its commit')
    require(start != freeze and is_ancestor(root, start, freeze),
            'phase_start must strictly precede the freeze')
    require(not commits_of(root, 'rev-list', '--full-history', start + '..' + freeze, '--',
                           *PRODUCTION),
            'src or include changed between phase_start and the freeze')
    require(parse_amendments(blob(root, freeze, AMENDMENTS)) == [],
            'amendments.json is not empty at the freeze')
    require(blob(root, 'HEAD', AMENDMENTS) == amendments_bytes,
            'amendments.json is uncommitted')
    for path in frozen:
        require(sha256(blob(root, freeze, path)) == pins[path],
                'freeze commit differs from its pin: ' + path)
        require(sha256(blob(root, 'HEAD', path)) == effective[path],
                'frozen input changed in HEAD: ' + path)

    watched = (FREEZE, AMENDMENTS) + tuple(frozen)
    for merge in commits_of(root, 'rev-list', '--merges', freeze + '..HEAD'):
        own = git(root, 'diff-tree', '-c', '-r', '--no-commit-id', '--name-only', '-z', merge)
        require(not set(own.decode('utf-8', 'replace').split('\0')) & set(watched),
                'merge commit changes a frozen input: ' + merge[:12])
    earlier = []
    for commit_id in commits_of(root, 'rev-list', '--full-history', '--no-merges', '--reverse',
                                '--topo-order', freeze + '..HEAD', '--', AMENDMENTS, *frozen):
        earlier = check_amendment(root, commit_id, earlier, frozen)
    require(earlier == amendments, 'amendments.json differs from its commit history')

    require_clean_production(root)
    changes = commits_of(root, 'rev-list', '--full-history', start + '..HEAD', '--', *PRODUCTION)
    for commit_id in changes:
        require(commit_id != freeze and is_ancestor(root, freeze, commit_id),
                'production commit does not descend from the freeze: ' + commit_id[:12])
    status = 'oracle_before_core_verified' if changes else 'oracle_frozen_awaiting_core'
    return dict(status=status, **counts)


def scratch_git(repo, *args):
    result = subprocess.run(['git', '-C', str(repo), '-c', 'user.email=self@example.invalid',
                             '-c', 'user.name=self', *args], capture_output=True,
                            env=git_environment())
    require(not result.returncode, 'scratch git failed: %s' %
            result.stderr.decode('ascii', 'replace').strip())
    return result.stdout.decode('ascii').strip()


def history_scratch(repo, root, frozen, reorder=False,
                    amendments_text='{"amendments": []}\n', commit_freeze=True):
    """A scratch repository with one phase-start commit and, optionally, one freeze commit."""
    repo.mkdir()
    scratch_git(repo, 'init', '-q')
    for path in frozen:
        destination = repo / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((root / path).read_bytes())
    amendments = repo / AMENDMENTS
    amendments.parent.mkdir(parents=True, exist_ok=True)
    amendments.write_text(amendments_text, encoding='ascii')
    scratch_git(repo, 'add', '-A')
    scratch_git(repo, 'commit', '-q', '-m', 'phase start')
    start = scratch_git(repo, 'rev-parse', 'HEAD')
    pins = {path: sha256((repo / path).read_bytes()) for path in frozen}
    manifest = {'fpu_model_version': 1, 'phase_start': start, 'inputs_sha256': pins}
    (repo / FREEZE).write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n',
                               encoding='ascii')
    if commit_freeze:
        scratch_git(repo, 'add', '-A')
        scratch_git(repo, 'commit', '-q', '-m', 'freeze')
        if reorder:
            freeze = scratch_git(repo, 'rev-parse', 'HEAD')
            manifest['phase_start'] = freeze
            (repo / FREEZE).write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n',
                                       encoding='ascii')
            scratch_git(repo, 'add', '-A')
            scratch_git(repo, 'commit', '-q', '--amend', '-m', 'freeze')
            start = freeze
    return (repo, sha256((repo / FREEZE).read_bytes()),
            sha256((repo / AMENDMENTS).read_bytes()), start, pins)


def history_self_test(root):
    """The history seam on scratch repositories: every fault is caught by name."""
    caught = []
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-history-') as name:
        repo, freeze_sha, amendments_sha, start, _ = history_scratch(
            Path(name) / 'repo', root, FROZEN)
        check_history(repo, freeze_sha, amendments_sha, start)
        victim = repo / VECTORS
        victim.write_bytes(victim.read_bytes() + b'\n')
        expect_failure('history_frozen_input_changed', 'frozen input changed',
                       lambda: check_history(repo, freeze_sha, amendments_sha, start))
    caught.append('history_frozen_input_changed')
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-history-') as name:
        repo, freeze_sha, amendments_sha, start, _ = history_scratch(
            Path(name) / 'repo', root, FROZEN, reorder=True)
        expect_failure('history_phase_start_reordered',
                       'phase_start must strictly precede the freeze',
                       lambda: check_history(repo, freeze_sha, amendments_sha, start))
    caught.append('history_phase_start_reordered')
    # A non-empty amendments file at the freeze is refused.
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-history-') as name:
        pins = {path: sha256((root / path).read_bytes()) for path in FROZEN}
        amendment = {'amendments': [{'reason': 'self-test', 'manual_section': 'self-test',
                                     'inputs_sha256': {MODEL: pins[MODEL]}}]}
        repo, freeze_sha, amendments_sha, start, _ = history_scratch(
            Path(name) / 'repo', root, FROZEN,
            amendments_text=json.dumps(amendment, indent=2, sort_keys=True) + '\n')
        expect_failure('history_amendments_not_empty',
                       'amendments.json is not empty at the freeze',
                       lambda: check_history(repo, freeze_sha, amendments_sha, start))
    caught.append('history_amendments_not_empty')
    # A manifest written but never committed has no introducing commit.
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-history-') as name:
        repo, freeze_sha, amendments_sha, start, _ = history_scratch(
            Path(name) / 'repo', root, FROZEN, commit_freeze=False)
        expect_failure('history_missing_freeze_commit',
                       'expected exactly one commit adding freeze.json',
                       lambda: check_history(repo, freeze_sha, amendments_sha, start))
    caught.append('history_missing_freeze_commit')
    # A shallow clone reports the limitation, never a pass.
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-history-') as name:
        repo, freeze_sha, amendments_sha, start, _ = history_scratch(
            Path(name) / 'repo', root, FROZEN)
        clone = Path(name) / 'clone'
        result = subprocess.run(['git', 'clone', '-q', '--depth', '1',
                                 'file://' + str(repo.resolve()), str(clone)],
                                capture_output=True, env=git_environment())
        require(not result.returncode, 'self-test shallow clone failed: %s'
                % result.stderr.decode('ascii', 'replace').strip())
        counts = check_history(clone, freeze_sha, amendments_sha, start)
        require(counts['status'] == 'history_unavailable' and counts.get('reason') == 'shallow',
                'shallow checkout was not reported as history_unavailable')
    caught.append('history_shallow_unavailable')
    # A plain export with no git data reports the limitation, never a pass.
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-history-') as name:
        repo, freeze_sha, amendments_sha, start, _ = history_scratch(
            Path(name) / 'repo', root, FROZEN)
        export = Path(name) / 'export'
        shutil.copytree(repo, export, ignore=shutil.ignore_patterns('.git'))
        counts = check_history(export, freeze_sha, amendments_sha, start)
        require(counts['status'] == 'history_unavailable' and counts.get('reason') == 'export',
                'export checkout was not reported as history_unavailable')
    caught.append('history_export_unavailable')
    return caught


def self_test(root):
    def sample(copy):
        for folder in (FIXTURES, CPU_FIXTURES, 'fixtures/compiled'):
            shutil.copytree(root / folder, copy / folder)
        (copy / 'tools').mkdir()
        shutil.copyfile(root / MODEL, copy / MODEL)

    def vector_sample(copy):
        for name in (INVENTORY, WORDS, CPU_WORDS, VECTORS, ANSWERS, BULK, MODEL):
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, copy / name)

    def sweep_sample(copy):
        for name in (INVENTORY, WORDS, CPU_INVENTORY, CPU_WORDS, VECTORS, ANSWERS,
                     BULK, SWEEP, MODEL, CPU_FIXTURES + '/vectors.txt'):
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, copy / name)

    def sweep50_sample(copy):
        for name in (INVENTORY, WORDS, CPU_INVENTORY, CPU_WORDS, SWEEP50, MODEL,
                     CPU_FIXTURES + '/vectors.txt'):
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, copy / name)

    def sweep50_flip_verdict(copy):
        path = copy / SWEEP50
        lines = path.read_text(encoding='ascii').split('\n')
        for index, line in enumerate(lines):
            if 'profile8=accept' in line:
                lines[index] = line.replace('profile8=accept', 'profile8=refuse', 1)
                break
        else:
            raise ValueError('self-test mutation anchor missing: Phase-50 profile8 accept')
        path.write_text('\n'.join(lines), encoding='ascii')

    def sweep50_drop_form_word(copy):
        words = {}
        for name in (WORDS, CPU_WORDS):
            for entry in strict_json((copy / name).read_text(encoding='ascii'))['words']:
                words.setdefault(entry['form_id'], int(entry['word'], 16))
        target = 'word=%08X' % words['fadds']
        path = copy / SWEEP50
        lines = path.read_text(encoding='ascii').split('\n')
        kept = [line for line in lines if not line.startswith(target)]
        require(len(kept) < len(lines), 'self-test mutation anchor missing: fadds word')
        path.write_text('\n'.join(kept), encoding='ascii')

    def duplicate_form_id(copy):
        line = next(text for text in (copy / INVENTORY).read_text(encoding='ascii').split('\n')
                    if text.startswith('fadds\t'))
        edit(copy, INVENTORY, line, line + '\n' + line)

    def wrong_admit_count(copy):
        edit(copy, INVENTORY, 'fmul\tadmit\t', 'fmul\trefuse\t')

    def key_collision(copy):
        def change(data):
            next(entry for entry in data['words']
                 if entry['form_id'] == 'fsqrt')['word'] = 'ec64282a'
        edit_words(copy, change)

    def missing_float_row(copy):
        lines = (copy / INVENTORY).read_text(encoding='ascii').split('\n')
        kept = [text for text in lines if not text.startswith('fdiv\t')]
        require(len(kept) < len(lines), 'self-test mutation anchor missing: fdiv')
        (copy / INVENTORY).write_text('\n'.join(kept), encoding='ascii')

    def wrong_word(copy):
        def change(data):
            next(entry for entry in data['words']
                 if entry['form_id'] == 'fsqrt')['word'] = 'fc60202e'
        edit_words(copy, change)

    def private_path(copy):
        path = copy / INVENTORY
        path.write_text(path.read_text(encoding='ascii') + '# ' + private_patterns()[1][1] +
                        'example\n', encoding='ascii')

    def spike_data(copy):
        return strict_json((copy / SPIKE).read_text(encoding='ascii'))

    def write_spike(copy, data):
        (copy / SPIKE).write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='ascii')

    def spike_missing_floor(copy):
        data = spike_data(copy)
        data['workloads'][0]['build']['fpu_form_counts']['fadds'] = 0
        write_spike(copy, data)

    def spike_wrong_producer(copy):
        data = spike_data(copy)
        data['producer']['compiler_sha256'] = '0' * 64
        write_spike(copy, data)

    def spike_tests_sum(copy):
        data = spike_data(copy)
        data['workloads'][0]['registration']['tests'] += 1
        write_spike(copy, data)

    def spike_private_path(copy):
        data = spike_data(copy)
        data['commands'].append(private_patterns()[1][1] + 'example')
        write_spike(copy, data)

    def spike_wrong_check_word(copy):
        data = spike_data(copy)
        data['workloads'][0]['execution']['check_words'][0] = 9
        write_spike(copy, data)

    def spike_zero_tests(copy):
        data = spike_data(copy)
        data['workloads'][0]['execution']['tests'] = 0
        write_spike(copy, data)

    def spike_wrong_image(copy):
        data = spike_data(copy)
        data['workloads'][1]['execution']['image_sha256'] = '0' * 64
        write_spike(copy, data)

    def spike_execution_digest(copy):
        data = spike_data(copy)
        data['workloads'][0]['execution']['elf_sha256'] = '0' * 64
        write_spike(copy, data)

    def spike_execution_words(copy):
        data = spike_data(copy)
        data['workloads'][1]['execution']['text_words'] += 1
        write_spike(copy, data)

    def spike_skeeto_distinct(copy):
        data = spike_data(copy)
        data['workloads'][1]['execution']['distinct_values'] = [3, 5, 6, 7, 8, 9]
        write_spike(copy, data)

    def spike_execution_profile_words(copy):
        data = spike_data(copy)
        data['workloads'][0]['execution']['profile8_words'] = 1
        write_spike(copy, data)

    def spike_scan_words(copy):
        data = spike_data(copy)
        data['workloads'][0]['scan']['words'] = 1
        write_spike(copy, data)

    def spike_abi_build(copy):
        data = spike_data(copy)
        data['abi']['build']['text_words'] = 0
        write_spike(copy, data)

    def spike_abi_scan(copy):
        data = spike_data(copy)
        data['abi']['scan']['words'] = 1
        write_spike(copy, data)

    def spike_configured_depth(copy):
        data = spike_data(copy)
        data['workloads'][1]['configured']['depth'] = 0
        write_spike(copy, data)

    def spike_registration_retired(copy):
        data = spike_data(copy)
        data['workloads'][0]['registration']['retired'] = 0
        write_spike(copy, data)

    def ledger_unresolved(copy):
        mutate_row(copy, SEMANTICS, LEDGER_COLUMNS, 'lfs_stfs_no_fpscr', {'status': 'unresolved'})

    def ledger_missing_rule(copy):
        delete_row(copy, SEMANTICS, 'printf_shim')

    def ledger_resolved_project_cite(copy):
        mutate_row(copy, SEMANTICS, LEDGER_COLUMNS, 'stfs_truncates',
                   {'manual_cite': 'project:stfs-overflow'})

    def ledger_project_manual_cite(copy):
        mutate_row(copy, SEMANTICS, LEDGER_COLUMNS, 'stfs_overflow', {'manual_cite': 'PEM:D.7'})

    def ledger_private_path(copy):
        path = copy / SEMANTICS
        path.write_text(path.read_text(encoding='ascii') + '# ' + private_patterns()[1][1] +
                        'example\n', encoding='ascii')

    def contradiction_missing_rule(copy):
        mutate_row(copy, CONTRADICTIONS, CONTRADICTION_COLUMNS, 'C1_host_fp',
                   {'rule_id': 'missing_rule'})

    def contradiction_wrong_status(copy):
        mutate_row(copy, CONTRADICTIONS, CONTRADICTION_COLUMNS, 'C2_arith_rn',
                   {'status': 'accepted'})

    def contradiction_missing_claim(copy):
        delete_row(copy, CONTRADICTIONS, 'C5_opcode59')

    def bounds_edit(copy, change):
        data = strict_json((copy / BOUNDS).read_text(encoding='ascii'))
        change(data['runtime_seconds'])
        (copy / BOUNDS).write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='ascii')

    def bounds_missing_runtime_key(copy):
        bounds_edit(copy, lambda limits: limits.pop('fpu_oracle_check_self_test'))

    def bounds_nonpositive(copy):
        bounds_edit(copy, lambda limits: limits.update(fpu_oracle_check_ledger=0))

    def stop_record():
        return {'schema': SPIKE_SCHEMA, 'verdict': 'stop',
                'stop': {'failing_command': 'run --sources <sources>',
                         'reason': 'the pinned producer failed: synthetic',
                         'next_choices': list(SPIKE_NEXT)}}

    def receipt_missing(copy):
        (copy / HOST_RECEIPT).unlink()

    def receipt_no_archive_hash(copy):
        edit(copy, TESTFLOAT_RECEIPT,
             '38ea6ca7727ba5f22f53cf35128bb74cc5fde9ffbb02d87b01a7499e9e25f122', 'missing')

    def receipt_private_path(copy):
        path = copy / TESTFLOAT_RECEIPT
        path.write_text(path.read_text(encoding='ascii') + private_patterns()[6][1] +
                        'example\n', encoding='ascii')

    def receipt_generated_case(copy):
        (copy / FIXTURES / 'testfloat-cases.txt').write_text('f32_add 0 0 0\n', encoding='ascii')

    def receipt_divergence_no_resolution(copy):
        edit(copy, TESTFLOAT_RECEIPT, '- Divergences: none.', '- Divergences: 1.')

    def receipt_qemu_pass_without_model(copy):
        (copy / QEMU_RECEIPT).write_text(
            '# QEMU probe receipt\n\n'
            '## Probe command\n\n'
            'qemu-system-ppc -cpu 750cl ...\n\n'
            '- CPU model: none\n'
            '- GPL-2.0\n'
            '- Case count: 10\n'
            '- Divergences: none\n\n'
            'No QEMU output became a committed expected value.\n', encoding='ascii')

    def receipt_table_sum(copy):
        edit(copy, TESTFLOAT_RECEIPT, '| f32_add | 784 | 16 | 800 |',
             '| f32_add | 999 | 16 | 800 |')

    def receipt_case_count_line(copy):
        edit(copy, TESTFLOAT_RECEIPT,
             '- Case count: 16,000 generated, 15,632 compared, 368 excluded',
             '- Case count: 16,000 generated, 15,632 compared, 369 excluded')

    def receipt_total_row(copy):
        edit(copy, TESTFLOAT_RECEIPT, '| **Total** | **15,632** | **368** | **16,000** |',
             '| **Total** | **15,631** | **368** | **16,000** |')

    def zero_exclusion_receipt(copy):
        """Rewrite the TestFloat table to a fully consistent zero-exclusion receipt."""
        path = copy / TESTFLOAT_RECEIPT
        text = path.read_text(encoding='ascii')

        def zero(match):
            label, _compared, _excluded, generated = match.groups()
            return '| %s | %s | 0 | %s |' % (label, generated, generated)

        text = re.sub(r'\| (f[0-9]+_[A-Za-z0-9_]+) \| ([0-9]+) \| ([0-9]+) \| ([0-9]+) \|',
                      zero, text)
        text = text.replace('- Case count: 16,000 generated, 15,632 compared, 368 excluded',
                            '- Case count: 16,000 generated, 16,000 compared, 0 excluded')
        text = text.replace('| **Total** | **15,632** | **368** | **16,000** |',
                            '| **Total** | **16,000** | **0** | **16,000** |')
        path.write_text(text, encoding='ascii')

    def receipt_zero_exclusion(copy):
        zero_exclusion_receipt(copy)
        edit(copy, TESTFLOAT_RECEIPT, '| **Total** | **16,000** | **0** | **16,000** |',
             '| **Total** | **15,999** | **0** | **16,000** |')

    faults = [('duplicate_form_id', 'duplicate form_id', duplicate_form_id, check_inventory),
              ('wrong_admit_count', 'admit count', wrong_admit_count, check_inventory),
              ('key_collision', 'admitted and refused keys collide', key_collision, check_inventory),
              ('missing_float_row', 'float row not covered', missing_float_row, check_inventory),
              ('wrong_word', 'word does not encode its form', wrong_word, check_encodings),
              ('private_path', 'private text', private_path, check_public),
              ('spike_missing_floor', 'fadds count is not positive', spike_missing_floor, check_spike),
              ('spike_wrong_producer', 'producer differs', spike_wrong_producer, check_spike),
              ('spike_tests_sum', 'tests differs from the category_tests sum', spike_tests_sum, check_spike),
              ('spike_private_path', 'private text', spike_private_path, check_spike),
              ('spike_wrong_check_word', 'spike execution check words',
               spike_wrong_check_word, check_spike),
              ('spike_zero_tests', 'spike execution tests', spike_zero_tests, check_spike),
              ('spike_wrong_image', 'spike execution image digest', spike_wrong_image, check_spike),
              ('spike_execution_digest', 'execution ELF digest differs', spike_execution_digest, check_spike),
              ('spike_execution_words', 'execution word count differs', spike_execution_words, check_spike),
              ('spike_skeeto_distinct', 'execution distinct values differ',
               spike_skeeto_distinct, check_spike),
              ('spike_execution_profile_words', 'execution profile-8 scan words differ',
               spike_execution_profile_words, check_spike),
              ('spike_scan_words', 'scan words differ from the recorded build',
               spike_scan_words, check_spike),
              ('spike_abi_build', 'spike abi word count', spike_abi_build, check_spike),
              ('spike_abi_scan', 'spike abi scan words differ from the build',
               spike_abi_scan, check_spike),
              ('spike_configured_depth', 'spike configured depth',
               spike_configured_depth, check_spike),
              ('spike_registration_retired', 'spike registration retired',
               spike_registration_retired, check_spike),
              ('ledger_unresolved', 'unresolved rule', ledger_unresolved, check_ledger),
              ('ledger_missing_rule', 'missing required rule', ledger_missing_rule, check_ledger),
              ('ledger_resolved_project_cite', 'without a manual citation',
               ledger_resolved_project_cite, check_ledger),
              ('ledger_project_manual_cite', 'without a project citation',
               ledger_project_manual_cite, check_ledger),
              ('ledger_private_path', 'private text', ledger_private_path, check_public),
              ('contradiction_missing_rule', 'contradiction rule is missing',
               contradiction_missing_rule, check_ledger),
              ('contradiction_wrong_status', 'not superseded',
               contradiction_wrong_status, check_ledger),
              ('contradiction_missing_claim', 'missing required superseded claim',
               contradiction_missing_claim, check_ledger),
              ('bounds_missing_runtime_key', 'runtime_seconds lacks',
               bounds_missing_runtime_key, read_bounds),
              ('bounds_nonpositive', 'not a positive whole number',
               bounds_nonpositive, read_bounds),
              ('receipt_missing', 'missing file', receipt_missing, check_receipts),
              ('receipt_no_archive_hash', 'TestFloat archive SHA-256',
               receipt_no_archive_hash, check_receipts),
              ('receipt_private_path', 'private text', receipt_private_path, check_receipts),
              ('receipt_generated_case', 'generated case file',
               receipt_generated_case, check_receipts),
              ('receipt_divergence_no_resolution', 'manual resolution',
               receipt_divergence_no_resolution, check_receipts),
              ('receipt_qemu_pass_without_model', 'without an actual CPU model',
               receipt_qemu_pass_without_model, check_receipts),
              ('receipt_table_sum', 'per-operation sums',
               receipt_table_sum, check_receipts),
              ('receipt_case_count_line', 'case count line',
               receipt_case_count_line, check_receipts),
              ('receipt_total_row', 'per-operation sums',
               receipt_total_row, check_receipts),
              ('receipt_zero_exclusion', 'per-operation sums',
               receipt_zero_exclusion, check_receipts)]
    caught = []
    for label, diagnostic, mutate, check in faults:
        with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
            copy = Path(name)
            sample(copy)
            check(copy)  # the unchanged copy must pass first
            mutate(copy)
            expect_failure(label, diagnostic, lambda: check(copy))
        caught.append(label)
    # A differential that excluded no NaN cases is legitimate (ORAC-05 does not
    # require excluded > 0), so a fully consistent zero-exclusion receipt must
    # pass rather than be refused as a zero total.
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
        copy = Path(name)
        sample(copy)
        zero_exclusion_receipt(copy)
        check_receipts(copy)
    # A well-formed stop is accepted by --expect-stop and refused without it; a pass record is
    # refused by --expect-stop; a malformed stop is refused.
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
        copy = Path(name)
        sample(copy)
        write_spike(copy, stop_record())
        check_spike(copy, expect_stop=True)
        try:
            check_spike(copy)
        except SpikeStop:
            caught.append('spike_stop_refused')
        else:
            raise ValueError('self-test fault not caught: spike_stop_refused')
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
        copy = Path(name)
        sample(copy)
        expect_failure('spike_expect_stop_pass', 'expected stop',
                       lambda: check_spike(copy, expect_stop=True))
        caught.append('spike_expect_stop_pass')
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
        copy = Path(name)
        sample(copy)
        malformed = stop_record()
        malformed['stop']['next_choices'] = []
        write_spike(copy, malformed)
        expect_failure('spike_stop_malformed', 'next_choices',
                       lambda: check_spike(copy, expect_stop=True))
        caught.append('spike_stop_malformed')
    # The unchanged vector and known-answer baseline passes before any planted fault.
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
        copy = Path(name)
        vector_sample(copy)
        check_vectors(copy)
        check_known(copy)
    for label, diagnostic, mutate, check in vector_known_faults():
        with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
            copy = Path(name)
            vector_sample(copy)
            mutate(copy)
            expect_failure(label, diagnostic, lambda: check(copy))
        caught.append(label)
    # The unchanged bulk and sweep baseline passes before any planted fault.
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
        copy = Path(name)
        sweep_sample(copy)
        check_vectors(copy)
        check_sweep(copy)
    for label, diagnostic, mutate, check in bulk_sweep_faults():
        with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
            copy = Path(name)
            sweep_sample(copy)
            mutate(copy)
            expect_failure(label, diagnostic, lambda: check(copy))
        caught.append(label)
    # The unchanged Phase-50 sweep baseline passes before any planted fault.
    with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
        copy = Path(name)
        sweep50_sample(copy)
        check_sweep_phase50(copy)
    for label, diagnostic, mutate in (
            ('sweep50_flipped_word', 'Phase-50 sweep profile-8 verdict differs at word=',
             sweep50_flip_verdict),
            ('sweep50_missing_form_word', 'Phase-50 sweep file lacks form word: fadds',
             sweep50_drop_form_word)):
        with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
            copy = Path(name)
            sweep50_sample(copy)
            mutate(copy)
            expect_failure(label, diagnostic, lambda: check_sweep_phase50(copy))
        caught.append(label)
    caught.extend(history_self_test(root))
    return {'cases': len(caught), 'caught': ','.join(caught)}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    for name in ('check-ledger', 'check-inventory', 'check-encodings', 'check-upstream',
                 'check-recipe', 'check-spike', 'check-public', 'check-runtime',
                 'check-vectors', 'check-known', 'check-sweep', 'check-sweep-phase50',
                 'check-history', 'check-receipts', 'assemble', 'self-test'):
        group.add_argument('--' + name, dest='mode', action='store_const', const=name)
    parser.add_argument('--archive', help='pinned compiler archive (with --assemble)')
    parser.add_argument('--check', action='store_true', help='with --assemble: compare, write nothing')
    parser.add_argument('--expect-stop', action='store_true',
                        help='with --check-spike: accept a well-formed committed stop record')
    args = parser.parse_args()
    try:
        if args.mode == 'assemble':
            require(args.archive, '--assemble needs --archive')
            counts = assemble(ROOT, args.archive, args.check)
        elif args.mode == 'check-spike':
            require(not args.archive and not args.check, '--archive and --check need --assemble')
            counts = check_spike(ROOT, args.expect_stop)
        else:
            require(not args.archive and not args.check and not args.expect_stop,
                    '--archive, --check and --expect-stop need their own mode')
            counts = {'check-ledger': check_ledger, 'check-inventory': check_inventory,
                      'check-encodings': check_encodings,
                      'check-upstream': check_upstream, 'check-recipe': check_recipe,
                      'check-public': check_public, 'check-runtime': check_runtime,
                      'check-vectors': check_vectors, 'check-known': check_known,
                      'check-sweep': check_sweep, 'check-sweep-phase50': check_sweep_phase50,
                      'check-history': check_history, 'check-receipts': check_receipts,
                      'self-test': self_test}[args.mode](ROOT)
    except SpikeStop as error:
        print('FPU_SPIKE_STOP: %s' % error)
        return 1
    except Exception as error:
        print('FPU_ORACLE_ERROR %s: %s' % (type(error).__name__, error))
        return 1
    print('FPU_ORACLE_PASS mode=%s %s' %
          (args.mode, ' '.join('%s=%s' % item for item in counts.items())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
