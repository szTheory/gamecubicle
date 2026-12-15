#!/usr/bin/env python3
"""Checks on the CPU oracle inputs under fixtures/cpu-oracle.

  python3 -I tools/cpu_oracle_check.py --self-test          planted faults must be caught
  python3 -I tools/cpu_oracle_check.py --check-inventory    closed list, contract and name coverage
  python3 -I tools/cpu_oracle_check.py --check-words        inventory, encodings.s and words agree
  python3 -I tools/cpu_oracle_check.py --check-encodings    the model decodes every frozen word
  python3 -I tools/cpu_oracle_check.py --check-vectors      vectors and known answers against the model
  python3 -I tools/cpu_oracle_check.py --check-public       no private locators in public files
  python3 -I tools/cpu_oracle_check.py --check-history      frozen bytes and oracle-before-core order
  python3 -I tools/cpu_oracle_check.py --check-runtime      model commands within their time bound
  python3 -I tools/cpu_oracle_check.py --assemble [--check] --archive PATH

--assemble is a development step that runs the pinned compiler from the verified archive; it is
never part of a gate. The other modes are offline and use the standard library only. A passing mode
prints one CPU_ORACLE_PASS line with counts; a failure prints CPU_ORACLE_ERROR and exits 1.
"""
import argparse
import contextlib
from fractions import Fraction
import hashlib
import importlib.util
import io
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
import build_surface  # pins of the compiler identity
import producer

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = 'fixtures/cpu-oracle'
INVENTORY = FIXTURES + '/inventory.tsv'
SOURCE = FIXTURES + '/encodings.s'
WORDS = FIXTURES + '/encodings.json'
MODEL = 'tools/cpu_reference.py'
NAMES = FIXTURES + '/manual-mnemonics.txt'
VECTORS = FIXTURES + '/vectors.txt'
ANSWERS = FIXTURES + '/known-answers.txt'

INVENTORY_LIMIT = 1024 * 1024
WORDS_LIMIT = 4 * 1024 * 1024
MODEL_LIMIT = 4 * 1024 * 1024
VECTOR_LIMIT = 4 * 1024 * 1024
CASE_LIMIT = 3000
COLUMNS = ['form_id', 'class', 'disposition', 'encoding', 'assembler', 'policy']
CLASSES = ('arithmetic', 'compare', 'logical', 'rotate_shift', 'cr', 'spr', 'branch', 'load',
           'store', 'multiple', 'string', 'atomic', 'cache', 'sync', 'trap', 'system', 'mmu',
           'time_base', 'external', 'float', 'paired_single', 'other')
DISPOSITIONS = ('admit', 'refuse', 'inherited')
ENCODINGS = ('asm', 'manual', 'none')
SCHEMA = 'gamecubicle.cpu-encodings.v1'
SOURCE_HEADER = ('# Generated from the assembler column of inventory.tsv by '
                 'tools/cpu_oracle_check.py --assemble.')
TARGET = ['cc', '-target', 'powerpc-freestanding']
# -g0: zig cc otherwise emits debug sections, which carry relocations of their own.
ASSEMBLE = TARGET + ['-mcpu=750', '-g0', '-c', 'encodings.s', '-o', 'enc.o']
EXTRACT = ['objcopy', '--output-target=binary', '-j', '.text', 'enc.o', 'enc.bin']
REJECT_TARGETS = ['750', '604', '603e', '601', '970', 'pwr4', '440']
CONTROL_LINE = 'add 3,4,5'
MANUAL_SECTION = re.compile(r'(750CL|PEM):[0-9A-Z]+(\.[0-9]+)*')
CLOSURE = 'Everything not listed here is refused.'
HEADER_ITEMS = ('Dispositions:', 'State:', 'Execution:', 'Outcomes:', 'Vector scope:',
                'Project policies:', 'Decode interface:', 'Model command line:', 'Vector grammar:',
                'Known answers:', 'Encoding exception:')
EXCEPTION = 'Encoding exception: the pinned assembler does not produce or check the word of mcrxr'
LABELS = ('project_unlisted_refused', 'project_invalid_form_refused', 'project_trap_refused',
          'project_divide_undefined', 'project_misaligned_single_ok',
          'project_multiple_align_fault', 'project_unmapped_fault', 'project_cache_noop_checked',
          'project_sync_noop', 'project_dcbz_ram',
          'project_proposed_xer_reserved_zero', 'project_proposed_bo_z_ignored')
INHERITED = frozenset(('mfmsr', 'mtmsr', 'rfi', 'mfspr_srr0', 'mtspr_srr0', 'mfspr_srr1',
                       'mtspr_srr1', 'mfspr_dec', 'mtspr_dec', 'mftb_tbl', 'mftb_tbu'))
CLASS_ROWS = ('invalid_form', 'illegal_word')
# Variant spellings of a listed name that have their own admit row.
OVERFLOW = ('add', 'addc', 'adde', 'addme', 'addze', 'subf', 'subfc', 'subfe', 'subfme', 'subfze',
            'neg', 'mullw', 'divw', 'divwu')
# Forms that read or write XER[CA], without their o and record suffixes.
CARRY_FORMS = ('addc', 'adde', 'addme', 'addze', 'subfc', 'subfe', 'subfme', 'subfze', 'addic',
               'subfic', 'sraw', 'srawi')
XER_CA, XER_OV = 0x20000000, 0x40000000
BRANCHES = {'ba': 'b', 'bl': 'b', 'bla': 'b', 'bca': 'bc', 'bcl': 'bc', 'bcla': 'bc',
            'bclrl': 'bclr', 'bcctrl': 'bcctr'}
SPLIT = ('mfspr', 'mtspr', 'mftb')  # one row per register, named name_register
WORD_ADDRESS = 0x80010000
WINDOWS = ((0x80100000, 0x80100100), (0x817FFF00, 0x81800000))
RETIRED = 'GC_BUDGET_EXHAUSTED'
STOPS = (RETIRED, 'GC_UNSUPPORTED', 'GC_MEMORY_FAULT')
REGISTERS = frozenset(['r%d' % n for n in range(32)] + ['cr', 'xer', 'lr', 'ctr', 'pc'])
TAGS = ('carry', 'overflow', 'record_cr0', 'ra_zero', 'register_overlap', 'rotate_wrap',
        'branch_taken', 'branch_not_taken')
CITE = re.compile(r'%s(\+%s)*' % (MANUAL_SECTION.pattern, MANUAL_SECTION.pattern))
DIVIDES = tuple(base + suffix for base in ('divw', 'divwu') for suffix in ('', '.', 'o', 'o.'))
ASM_FIELDS = {'form_id', 'asm', 'word', 'origin'}
MANUAL_FIELDS = ASM_FIELDS | {'section', 'operands', 'assembler_checked', 'rejected_targets'}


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


def read_inventory(root):
    """Return (comment lines, rows). Each row is a dict with a `samples` list."""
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
        require(re.fullmatch(r'[a-z][a-z0-9_]*\.?', name), 'inventory form_id: ' + name)
        require(name not in seen, 'duplicate form_id: ' + name)
        seen.add(name)
        require(row['class'] in CLASSES, 'inventory class: ' + name)
        require(row['disposition'] in DISPOSITIONS, 'inventory disposition: ' + name)
        require(row['encoding'] in ENCODINGS, 'inventory encoding: ' + name)
        require((row['encoding'] == 'none') == (row['assembler'] == '-'),
                'inventory encoding and assembler disagree: ' + name)
        row['samples'] = [] if row['assembler'] == '-' else row['assembler'].split(';')
        require(all(sample and sample == sample.strip() for sample in row['samples']),
                'inventory assembler sample: ' + name)
        rows.append(row)
    require(rows, 'empty inventory')
    return comments, rows


def operands(sample):
    """Integers of one sample line, in written order; d(rA) yields d then rA."""
    parts = sample.split(None, 1)
    if len(parts) == 1:
        return ()
    values = []
    for text in re.split(r'[,()]', parts[1]):
        text = text.strip()
        if not text:
            continue
        if text[0] == '.':
            require(len(text) > 2 and text[1] in '+-', 'operand: ' + sample)
            text = text[1:]
        try:
            values.append(int(text, 0))
        except ValueError:
            raise ValueError('operand: ' + sample) from None
    return tuple(values)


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


def identity():
    pins = build_surface.TOOLCHAIN
    return {name: pins[name] for name in
            ('release', 'frontend', 'host', 'archive_sha256', 'compiler_sha256')}


def read_words(root):
    data = strict_json(read_text(root / WORDS, WORDS_LIMIT))
    require(type(data) is dict and set(data) == {'schema', 'producer', 'argv', 'words',
                                                 'not_assembled'}, 'words unknown or missing field')
    require(data['schema'] == SCHEMA, 'words schema')
    require(type(data['words']) is list and data['words'], 'empty words')
    require(type(data['not_assembled']) is list and
            all(type(item) is str for item in data['not_assembled']), 'words not_assembled')
    for entry in data['words']:
        require(type(entry) is dict and entry.get('origin') in ('assembler', 'manual'),
                'words entry origin')
        expected = MANUAL_FIELDS if entry['origin'] == 'manual' else ASM_FIELDS
        require(set(entry) == expected, 'words entry unknown or missing field')
        require(type(entry['word']) is str and re.fullmatch(r'[0-9a-f]{8}', entry['word']),
                'words entry word')
    return data


def read_names(root):
    names = [line for line in read_text(root / NAMES, INVENTORY_LIMIT).split('\n')
             if line and not line.startswith('#')]
    require(names, 'empty name list')
    require(names == sorted(set(names)), 'name list is not sorted and unique')
    require(all(re.fullmatch(r'[a-z][a-z0-9_]*\.?', name) for name in names), 'name list entry')
    return set(names)


def listed_name(form, names):
    """The listed name a row stands for, or None."""
    candidates = [form, BRANCHES.get(form)]
    if form.endswith('.'):
        candidates.append(form[:-1])
    for suffix in ('o', 'o.'):
        if form.endswith(suffix) and form[:-len(suffix)] in OVERFLOW:
            candidates.append(form[:-len(suffix)])
    if form.rsplit('_', 1)[0] in SPLIT:
        candidates.append(form.rsplit('_', 1)[0])
    return next((name for name in candidates if name in names), None)


def check_inventory(root):
    comments, rows = read_inventory(root)
    text = '\n'.join(comments)
    require('# ' + CLOSURE in comments, 'closure sentence is missing')
    for item in HEADER_ITEMS:
        require('# ' + item in text, 'inventory header item is missing: ' + item)
    declared = [m[1] for m in (re.match(r'# policy (project_[a-z0-9_]+): \S', line)
                               for line in comments) if m]
    require(sorted(declared) == sorted(LABELS), 'declared policy labels differ from the policy set')
    for row in rows:
        labels = [] if row['policy'] == '-' else row['policy'].split(',')
        require(set(labels) <= set(declared) and len(labels) == len(set(labels)),
                'undeclared or repeated policy label: ' + row['form_id'])
    by = {name: {r['form_id'] for r in rows if r['disposition'] == name} for name in DISPOSITIONS}
    require(all(by.values()), 'a disposition has no rows')
    require(by['inherited'] == INHERITED, 'inherited set differs from the frozen set')
    unassembled = {r['form_id'] for r in rows
                   if r['disposition'] == 'admit' and r['encoding'] != 'asm'}
    require(unassembled == {'mcrxr'}, 'admit rows without an assembler word must be exactly mcrxr')
    require('# ' + EXCEPTION in text, 'encoding exception line is missing')
    names, forms = read_names(root), [r['form_id'] for r in rows]
    for name in sorted(names):
        require(any(f in (name, name + '.') or (f.startswith(name + '_') and f not in names)
                    for f in forms), 'listed name has no row: ' + name)
    for form in forms:
        if form not in CLASS_ROWS and not form.endswith('_other'):
            require(listed_name(form, names), 'row name is not listed: ' + form)
    return {'rows': len(rows), 'admit': len(by['admit']), 'refuse': len(by['refuse']),
            'inherited': len(by['inherited']), 'names': len(names)}


def source_lines(rows):
    return [sample for row in rows if row['encoding'] == 'asm' for sample in row['samples']]


def source_text(rows):
    return '\n'.join([SOURCE_HEADER] + source_lines(rows)) + '\n'


def check_words(root):
    _, rows = read_inventory(root)
    data = read_words(root)
    require(read_text(root / SOURCE, INVENTORY_LIMIT) == source_text(rows),
            'encodings.s differs from the inventory')
    admitted = {row['form_id'] for row in rows if row['disposition'] == 'admit'}
    stranded = sorted(admitted & set(data['not_assembled']))
    require(not stranded, 'admit row in not_assembled: ' + ' '.join(stranded))
    require(data['not_assembled'] == [r['form_id'] for r in rows if r['encoding'] == 'none'],
            'not_assembled differs from the rows with encoding none')
    expected = [(row['form_id'], sample, 'assembler' if row['encoding'] == 'asm' else 'manual')
                for row in rows for sample in row['samples']]
    actual = [(e['form_id'], e['asm'], e['origin']) for e in data['words']]
    require(actual == expected, 'words rows differ from the inventory samples')
    for entry in data['words']:
        if entry['origin'] != 'manual':
            continue
        name = entry['form_id']
        require(type(entry['section']) is str and MANUAL_SECTION.fullmatch(entry['section']),
                'manual word section: ' + name)
        require(entry['operands'] == list(operands(entry['asm'])), 'manual word operands: ' + name)
        require(entry['assembler_checked'] is False and
                entry['rejected_targets'] == REJECT_TARGETS, 'manual word rejection record: ' + name)
    require(data['producer'] == identity(), 'producer identity differs from the pins')
    require(data['argv'] == [['zig'] + ASSEMBLE, ['zig'] + EXTRACT], 'words argv')
    return {'rows': len(rows), 'words': len(data['words']),
            'manual': sum(e['origin'] == 'manual' for e in data['words']),
            'not_assembled': len(data['not_assembled'])}


def load_model(root, names):
    path = root / MODEL
    require(path.is_file(), 'missing model: ' + MODEL)
    require(path.stat().st_size <= MODEL_LIMIT, 'oversized model')
    spec = importlib.util.spec_from_file_location('cpu_reference_under_check', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(all(callable(getattr(module, name, None)) for name in names),
            'model lacks ' + ' or '.join(names))
    return module


def decoded(model, word):
    """decode(word) normalised to None or (form_id, tuple of operands)."""
    result = model.decode(word)
    if result is None:
        return None
    require(type(result) is tuple and len(result) == 2, 'model decode result shape')
    return result[0], tuple(result[1])


def check_encodings(root):
    check_words(root)
    _, rows = read_inventory(root)
    disposition = {row['form_id']: row['disposition'] for row in rows}
    model = load_model(root, ('decode',))
    admitted = refused = skipped = 0
    for entry in read_words(root)['words']:
        name, word = entry['form_id'], int(entry['word'], 16)
        if disposition[name] == 'inherited':
            skipped += 1
            continue
        result = decoded(model, word)
        if disposition[name] == 'admit':
            require(result == (name, operands(entry['asm'])),
                    'decode mismatch: %s word %s' % (name, entry['word']))
            admitted += 1
        else:
            require(result is None, 'refused word decodes: %s word %s' % (name, entry['word']))
            refused += 1
    require(admitted and refused, 'no admitted or no refused word decoded')
    return {'admitted': admitted, 'refused': refused, 'inherited_skipped': skipped}


def parse_entries(text, out):
    """A comma list of key=value; memory keys become addresses."""
    entries = {}
    for item in [] if text == '-' else text.split(','):
        key, separator, value = item.partition('=')
        require(separator, 'entry is not key=value: ' + item)
        if key.startswith('m@'):
            require(re.fullmatch(r'm@[0-9A-Fa-f]{8}', key), 'unknown key: ' + key)
            require(re.fullmatch(r'([0-9A-Fa-f]{2})+', value), 'memory value: ' + item)
            key, value = int(key[2:], 16), bytes.fromhex(value)
            require(any(low <= key and key + len(value) <= high for low, high in WINDOWS),
                    'memory outside the vector windows: ' + item)
        else:
            require(key in REGISTERS and (out or key != 'pc'), 'unknown key: ' + key)
            require(re.fullmatch(r'[0-9a-f]{8}', value), 'register value: ' + item)
            value = int(value, 16)
        require(key not in entries, 'repeated key: ' + item)
        entries[key] = value
    return entries


def parse_out(text):
    head, _, rest = text.partition(',')
    require(head.startswith('stop=') and head[5:] in STOPS, 'stop name: ' + head)
    return head[5:], parse_entries(rest or '-', True)


def final_state(inputs, stop, changes):
    """The complete expected state: inputs overlaid with the out entries, zero elsewhere."""
    registers, memory = {'pc': WORD_ADDRESS}, {}
    for entries in (inputs, changes):
        for key, value in entries.items():
            if type(key) is int:
                memory.update({key + i: byte for i, byte in enumerate(value)})
            else:
                registers[key] = value
    return (stop, {k: v for k, v in registers.items() if v}, {k: v for k, v in memory.items() if v})


def read_cases(root, name, known, rows, declared):
    """Parse vectors.txt, or known-answers.txt when `known`; check everything local to a line."""
    cases, seen = [], set()
    for line in read_text(root / name, VECTOR_LIMIT).split('\n'):
        if not line or line.startswith('#'):
            continue
        fields = line.split(' ')
        ident = fields[0][5:]
        require(fields[0].startswith('case=') and re.fullmatch(r'[a-z0-9_.]+/[0-9]+', ident),
                'case field: ' + fields[0])
        require(ident not in seen, 'duplicate case id: ' + ident)
        seen.add(ident)
        cite = edges = None
        if known:
            require(len(fields) > 2 and fields[-2].startswith('cite=') and
                    CITE.fullmatch(fields[-2][5:]), 'known answer without a cite: ' + ident)
            require(fields[-1].startswith('edge='), 'known answer without an edge field: ' + ident)
            cite = fields[-2][5:]
            edges = [] if fields[-1] == 'edge=-' else fields[-1][5:].split(',')
            require(set(edges) <= set(TAGS) and len(edges) == len(set(edges)), 'edge tag: ' + ident)
            fields = fields[:-2]
        form = ident.rsplit('/', 1)[0]
        require(form in rows and rows[form]['disposition'] != 'inherited',
                'case of an unknown or inherited form: ' + ident)
        composed = rows[form]['encoding'] != 'asm'
        require(len(fields) == 5 + composed, 'missing or unexpected origin field: ' + ident)
        if composed:
            require(fields[5].startswith('origin=manual:') and
                    MANUAL_SECTION.fullmatch(fields[5][14:]), 'malformed origin field: ' + ident)
        for field, prefix in zip(fields[1:5], ('word=', 'label=', 'in:', 'out:')):
            require(field.startswith(prefix), 'field order: ' + ident)
        word, label = fields[1][5:], fields[2][6:]
        require(re.fullmatch(r'[0-9A-Fa-f]{8}', word), 'word field: ' + ident)
        require(label == '-' or label in declared, 'undeclared case label: ' + ident)
        inputs = parse_entries(fields[3][3:], False)
        stop, changes = parse_out(fields[4][4:])
        if stop == RETIRED:
            require('pc' in changes, 'retired case does not list pc: ' + ident)
        else:
            require(not changes, 'refused or faulting case lists a change: ' + ident)
        cases.append({'id': ident, 'form': form, 'word': int(word, 16), 'label': label,
                      'in': fields[3][3:], 'inputs': inputs, 'stop': stop, 'changes': changes,
                      'edges': edges, 'composed': composed})
    require(cases, 'empty case file: ' + name)
    require(len(cases) <= CASE_LIMIT, 'too many cases: ' + name)
    return cases


def register_fields(row, word):
    """Values of the word's fields that name a general register in this form."""
    opcode, kind = word >> 26, row['class']
    d, a, b = (word >> 21) & 31, (word >> 16) & 31, (word >> 11) & 31
    if opcode in (20, 21):
        return [d, a]
    if opcode == 23:
        return [d, a, b]
    if kind in ('compare', 'trap', 'cache'):
        return [a, b] if opcode == 31 else []
    if kind not in ('arithmetic', 'logical', 'rotate_shift', 'load', 'store', 'multiple'):
        return []
    if opcode != 31 or row['form_id'].startswith('srawi'):
        return [d, a]
    return [d, a, b]


def tag_holds(tag, case, row):
    """A structural test, so a known answer cannot claim an edge it does not exercise."""
    form, word = case['form'], case['word']
    before = case['inputs'].get('xer', 0)
    either = before | case['changes'].get('xer', before)
    if tag == 'carry':
        base = form.rstrip('.')
        if base not in CARRY_FORMS and base.endswith('o'):
            base = base[:-1]
        return base in CARRY_FORMS and bool(either & XER_CA)
    if tag == 'overflow':
        return (form.rstrip('.').endswith('o') and form.rstrip('.')[:-1] in OVERFLOW and
                bool(either & XER_OV))
    if tag == 'record_cr0':
        return form.endswith('.') and 'cr' in case['changes']
    if tag == 'ra_zero':
        return (word >> 16) & 31 == 0
    if tag == 'register_overlap':
        used = [value for value in register_fields(row, word) if value]
        return len(used) != len(set(used))
    if tag == 'rotate_wrap':
        return form.startswith('rlw') and (word >> 6) & 31 > (word >> 1) & 31
    if row['class'] != 'branch' or case['stop'] != RETIRED:
        return False
    taken = case['changes']['pc'] != WORD_ADDRESS + 4
    return taken if tag == 'branch_taken' else not taken


def check_vectors(root):
    comments, inventory = read_inventory(root)
    rows = {row['form_id']: row for row in inventory}
    declared = [m[1] for m in (re.match(r'# policy (project_[a-z0-9_]+): \S', line)
                               for line in comments) if m]
    cases = read_cases(root, VECTORS, False, rows, declared)
    answers = read_cases(root, ANSWERS, True, rows, declared)
    covered = {case['form'] for case in cases}
    for name, row in rows.items():
        require(row['disposition'] == 'inherited' or name in covered, 'row without a case: ' + name)
    labelled = {case['label'] for case in cases}
    for label in declared:
        require(label in labelled, 'policy label without a case: ' + label)
    for name in ('tw', 'twi'):
        if name in rows:
            stops = {case['stop'] for case in cases if case['form'] == name}
            require({RETIRED, 'GC_UNSUPPORTED'} <= stops,
                    'trap needs a retired and a refused case: ' + name)
    divided = {case['form'] for case in cases if case['label'] == 'project_divide_undefined'}
    for name in DIVIDES:
        require(name not in rows or name in divided, 'divide form without a divide case: ' + name)
    answered = {case['form'] for case in answers}
    for name, row in rows.items():
        require(row['disposition'] != 'admit' or name in answered,
                'admit row without a known answer: ' + name)
    for tag in TAGS:
        require(any(tag in case['edges'] for case in answers), 'edge tag without an answer: ' + tag)
    for case in answers:
        for tag in case['edges']:
            require(tag_holds(tag, case, rows[case['form']]),
                    'edge tag does not hold: %s %s' % (case['id'], tag))
    model = load_model(root, ('decode', 'expect'))
    for case in cases + answers:
        result = decoded(model, case['word'])
        if rows[case['form']]['disposition'] == 'admit':
            require(result is not None and result[0] == case['form'],
                    'word does not decode to its form: ' + case['id'])
        else:
            require(result is None, 'word of a refused form decodes: ' + case['id'])
    for case in cases + answers:
        text = model.expect(case['word'], case['in'])
        require(type(text) is str, 'model expect result: ' + case['id'])
        stop, changes = parse_out(text)
        require(final_state(case['inputs'], stop, changes) ==
                final_state(case['inputs'], case['stop'], case['changes']),
                'model disagrees with an expected result: ' + case['id'])
    composed = {case['word'] for case in cases + answers if case['composed']}
    return {'cases': len(cases), 'forms': len(covered), 'known_answers': len(answers),
            'hand_composed_words': len(composed)}


def private_patterns():
    """Built from parts so that this file does not match itself."""
    return [('planning directory', '.plan' + 'ning'), ('home prefix', '/Us' + 'ers/'),
            ('home prefix', '/ho' + 'me/'), ('home prefix', '~' + '/'),
            ('home variable', '$' + 'HOME'), ('home variable', '$' + '{HOME'),
            ('temporary directory', '/t' + 'mp/'), ('temporary directory', '/private/' + 'var'),
            ('temporary directory', '/var/' + 'folders'), ('load output', 'load ' + 'average')]


def check_public(root):
    files = sorted(root.glob('tools/cpu_*.py'))
    for folder in (FIXTURES, 'fixtures/upstream'):
        files += sorted(path for path in (root / folder).rglob('*') if not path.is_dir())
    require(files, 'no public files to scan')
    for path in files:
        require(path.stat().st_size <= VECTOR_LIMIT, 'oversized file: ' + path.name)
        data = path.read_bytes()
        for kind, pattern in private_patterns():
            require(pattern.encode('ascii') not in data,
                    'private text (%s) in %s' % (kind, path.relative_to(root).as_posix()))
    return {'files': len(files)}


FREEZE = FIXTURES + '/freeze.json'
AMENDMENTS = FIXTURES + '/amendments.json'
PHASE_START = '5dd3535a72e4a623bf630894ee6292194727b0cb'
# A shallow clone or export has no history, so the two records that define the pins are anchored
# here. freeze.json never changes. A model amendment updates AMENDMENTS_SHA256 in its own commit.
FREEZE_SHA256 = '26307b758bc8801a3ba461aa7ded40abcb157e5729c32f7e08afdede0ad3a932'
AMENDMENTS_SHA256 = '25974d8b3e63a6a22753b65028beea4b8c7670aa2703baba30976edf5443f5d0'
BOUNDS = FIXTURES + '/bounds.json'
VERDICT = 'tools/cpu_bench_verdict.py'
UNAMENDABLE = (BOUNDS, FIXTURES + '/baseline.md')
FROZEN = (INVENTORY, NAMES, SOURCE, WORDS, VECTORS, ANSWERS, FIXTURES + '/source-inventory.md',
          'fixtures/upstream/admission.json', MODEL, VERDICT) + UNAMENDABLE
PRODUCTION = ('src', 'include')
PREFIX = 'model amendment:'


def git_environment():
    """No inherited GIT_ variable may point the proof at another repository or parent chain."""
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
    mode, kind, identity_ = entry[0].split()[:3]
    require(kind == 'blob' and mode in ('100644', '100755'), 'not a regular file: ' + name)
    return git(root, 'cat-file', 'blob', identity_)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def is_digest(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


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
        require(not set(pins) & set(UNAMENDABLE), 'bounds.json and baseline.md may never be amended')
    return value['amendments']


def read_bytes(root, path):
    require((root / path).is_file(), 'missing file: ' + path.rsplit('/', 1)[-1])
    require((root / path).stat().st_size <= VECTOR_LIMIT, 'oversized file: ' + path)
    return (root / path).read_bytes()


def load_verdict(root):
    saved = list(sys.path)
    try:
        spec = importlib.util.spec_from_file_location('cpu_verdict_under_check', root / VERDICT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception as error:
        raise ValueError('cannot load the verdict tool: %s' % error) from None
    finally:
        sys.path[:] = saved


def probe_files(folder, bounds, label, trees, scaled=None, count=None, samples=None):
    """Synthetic invocation files; side B is side A times scaled[workload], rounded up."""
    paths = []
    for index in range(bounds['min_files'] if count is None else count):
        results = {}
        for side in 'AB':
            results[side] = {}
            for workload in bounds['ratios']:
                value = Fraction(1000000) * ((scaled or {}).get(workload, 1) if side == 'B' else 1)
                results[side][workload] = {
                    'min_ns': -(-value.numerator // value.denominator) + 7 * index,
                    'retired_per_sample': 4096}
        path = folder / ('%s-%d.json' % (label, index))
        path.write_text(json.dumps({
            'trees': trees, 'rounds': 1, 'host': 'probe', 'compiler': 'probe', 'flags': [],
            'samples_per_round': bounds['min_samples'] if samples is None else samples,
            'results': results}), encoding='ascii')
        paths.append(str(path))
    return paths


def check_verdict(root):
    """bounds.json cannot be amended but the verdict tool can, so the tool is held to the file.

    The comparison and the boundary probes live here: an amended tool cannot redefine them."""
    bounds = strict_json(read_text(root / BOUNDS, INVENTORY_LIMIT))
    module = load_verdict(root)
    ratios = {name: Fraction(value) for name, value in bounds['ratios'].items()}
    noise = Fraction(bounds['noise'])
    baseline = 'rev ' + bounds['baseline_revision'][:12]
    for name, expected in (('RATIOS', ratios), ('NOISE_BOUND', noise),
                           ('BASELINE_REVISION', bounds['baseline_revision']),
                           ('BASELINE_TREE', baseline), ('MIN_FILES', bounds['min_files']),
                           ('MIN_SAMPLES', bounds['min_samples'])):
        require(getattr(module, name, None) == expected,
                'verdict tool differs from bounds.json: ' + name)

    over = Fraction('1.0001')
    same, candidate = {'A': baseline, 'B': baseline}, {'A': baseline, 'B': 'working tree'}
    probes = [('wrong baseline', 2, {}, {'trees': {'A': 'rev 000000000000', 'B': 'working tree'}}),
              ('too few files', 2, {}, {'count': bounds['min_files'] - 1}),
              ('too few samples', 2, {}, {'samples': bounds['min_samples'] - 1})]
    for name, ratio in ratios.items():
        probes += [(name + ' at its ratio', 0, {}, {'scaled': {name: ratio}}),
                   (name + ' over its ratio', 1, {}, {'scaled': {name: ratio * over}}),
                   (name + ' at the noise bound', 0, {'scaled': {name: noise}}, {}),
                   (name + ' over the noise bound', 4, {'scaled': {name: noise * over}}, {})]
    for label, expected, aa, cand in probes:
        with tempfile.TemporaryDirectory(prefix='cpu-oracle-verdict-') as name:
            folder = Path(name)
            argv = ['--aa'] + probe_files(folder, bounds, 'aa', **dict({'trees': same}, **aa))
            argv += ['--candidate'] + probe_files(folder, bounds, 'b',
                                                  **dict({'trees': candidate}, **cand))
            sink = io.StringIO()
            try:
                with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                    status = module.main(argv)
            except (Exception, SystemExit) as error:
                raise ValueError('verdict tool failed on the probe "%s": %s' % (label, error)) from None
        require(status == expected, 'verdict tool breaks bounds.json: %s gave exit %s' %
                (label, status))


def unavailable(root):
    """The reason no history can be proved here, or None for a full checkout of `root`."""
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


def check_amendment(root, commit_id, earlier):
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
    require(not set(changed) & set(UNAMENDABLE), 'bounds.json and baseline.md may never be amended')
    old = parse_amendments(blob(root, commit_id + '^', AMENDMENTS))
    new = parse_amendments(blob(root, commit_id, AMENDMENTS))
    require(old == earlier and new[:len(old)] == old, 'amendment rewrites an earlier entry: ' + short)
    require(len(new) == len(old) + 1, 'amendment must append exactly one entry: ' + short)
    expected = {path: sha256(blob(root, commit_id, path)) for path in changed if path in FROZEN}
    require(new[-1]['inputs_sha256'] == expected,
            'amendment entry differs from the changed files: ' + short)
    return new


def check_history(root, freeze_sha256=FREEZE_SHA256, amendments_sha256=AMENDMENTS_SHA256,
                  phase_start=PHASE_START):
    """Frozen bytes, then commit order. A shallow clone or export proves the bytes only."""
    root = Path(root).resolve()
    manifest_bytes = read_bytes(root, FREEZE)
    require(sha256(manifest_bytes) == freeze_sha256, 'freeze.json differs from the recorded digest')
    manifest = strict_json(manifest_bytes.decode('ascii'))
    require(type(manifest) is dict and
            set(manifest) == {'cpu_model_version', 'phase_start', 'inputs_sha256'},
            'freeze.json keys')
    require(type(manifest['cpu_model_version']) is int and manifest['cpu_model_version'] == 1,
            'freeze.json model version')
    start, pins = manifest['phase_start'], manifest['inputs_sha256']
    require(start == phase_start, 'freeze.json phase_start differs')
    require(type(pins) is dict and set(pins) == set(FROZEN) and
            all(is_digest(pin) for pin in pins.values()), 'freeze.json must pin the twelve inputs')
    amendments_bytes = read_bytes(root, AMENDMENTS)
    amendments = parse_amendments(amendments_bytes)
    require(sha256(amendments_bytes) == amendments_sha256,
            'amendments.json differs from the recorded digest')
    effective = dict(pins)
    for entry in amendments:
        effective.update(entry['inputs_sha256'])
    for path in FROZEN:
        require(sha256(read_bytes(root, path)) == effective[path], 'frozen input changed: ' + path)
    check_verdict(root)

    counts = {'amendments': len(amendments), 'pinned': len(FROZEN)}
    reason = unavailable(root)
    if reason:
        if reason == 'shallow':
            require_clean_production(root)
        return dict(status='history_unavailable', reason=reason, **counts)

    # A legacy graft replaces the parent chain independently of replace refs.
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
    require(blob(root, 'HEAD', AMENDMENTS) == amendments_bytes, 'amendments.json is uncommitted')
    for path in FROZEN:
        require(sha256(blob(root, freeze, path)) == pins[path],
                'freeze commit differs from its pin: ' + path)
        require(sha256(blob(root, 'HEAD', path)) == effective[path],
                'frozen input changed in HEAD: ' + path)

    # --full-history also walks merged side branches, including changes later reverted. A merge
    # is judged only by what differs from all of its parents; its parents are walked themselves.
    watched = (FREEZE, AMENDMENTS) + FROZEN
    for merge in commits_of(root, 'rev-list', '--merges', freeze + '..HEAD'):
        own = git(root, 'diff-tree', '-c', '-r', '--no-commit-id', '--name-only', '-z', merge)
        require(not set(own.decode('utf-8', 'replace').split('\0')) & set(watched),
                'merge commit changes a frozen input: ' + merge[:12])
    earlier = []
    for commit_id in commits_of(root, 'rev-list', '--full-history', '--no-merges', '--reverse',
                                '--topo-order', freeze + '..HEAD', '--', AMENDMENTS, *FROZEN):
        earlier = check_amendment(root, commit_id, earlier)
    require(earlier == amendments, 'amendments.json differs from its commit history')

    require_clean_production(root)
    changes = commits_of(root, 'rev-list', '--full-history', start + '..HEAD', '--', *PRODUCTION)
    for commit_id in changes:
        require(commit_id != freeze and is_ancestor(root, freeze, commit_id),
                'production commit does not descend from the freeze: ' + commit_id[:12])
    status = 'oracle_before_core_verified' if changes else 'oracle_frozen_awaiting_core'
    return dict(status=status, **counts)


def require_clean_production(root):
    """src and include on disk are exactly HEAD.

    `git status` alone trusts index flags and exclude files, so the bytes are compared as well."""
    message = 'uncommitted src or include change has no verifiable ancestry'
    require(not git(root, 'status', '--porcelain', '--untracked-files=all', '--', *PRODUCTION),
            message)
    committed = {}
    for entry in git(root, 'ls-tree', '-r', '-z', 'HEAD', '--', *PRODUCTION).split(b'\0'):
        if entry:
            meta, path = entry.split(b'\t', 1)
            mode, kind, identity_ = meta.decode('ascii').split()
            require(kind == 'blob' and mode in ('100644', '100755'),
                    'src or include holds something other than a regular file')
            committed[os.fsdecode(path)] = identity_
    present = []
    for top in PRODUCTION:
        require(not (root / top).is_symlink(), message)
        for folder, folders, files in os.walk(root / top):
            links = [name for name in folders if (Path(folder) / name).is_symlink()]
            for name in files + links:
                path = (Path(folder) / name).relative_to(root).as_posix()
                if name == '.DS_Store' and path not in committed:
                    continue  # macOS folder metadata; nothing compiles it
                require(path in committed and not (root / path).is_symlink(),
                        message + ': ' + path)
                present.append(path)
    require(sorted(present) == sorted(committed), message)
    if present:
        found = git(root, 'hash-object', '--no-filters', '--', *present).decode('ascii').split()
        for path, identity_ in zip(present, found):
            require(identity_ == committed[path], message + ': ' + path)


def check_runtime(root):
    """Wall time of the model's two commands against the bound set before they existed."""
    bound = strict_json(read_text(root / FIXTURES / 'bounds.json', INVENTORY_LIMIT))
    bound = bound['runtime_seconds']['oracle_check_and_self_test']
    total = 0.0
    for mode in ('--check', '--self-test'):
        started = time.monotonic()
        result = subprocess.run([sys.executable, '-I', '-B', str(root / MODEL), mode],
                                capture_output=True, timeout=300)
        total += time.monotonic() - started
        require(result.returncode == 0, 'model %s failed: %s' %
                (mode, (result.stdout + result.stderr)[-2000:].decode('ascii', 'replace')))
    require(total <= bound, 'runtime %.3f s exceeds the %s s bound' % (total, bound))
    return {'seconds': '%.3f' % total, 'bound': bound}


def sample_git(root, *args):
    """Git in a self-test repository: a generic identity and no user or system configuration."""
    env = git_environment()
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
    command = ['git', '-C', str(root), '-c', 'user.name=Self Test',
               '-c', 'user.email=selftest@example.invalid', '-c', 'commit.gpgsign=false',
               '-c', 'core.hooksPath=' + os.devnull] + list(args)
    result = subprocess.run(command, capture_output=True, env=env)
    require(result.returncode == 0, 'self-test git %s failed: %s' %
            (args[0], result.stderr.decode('ascii', 'replace').strip()))
    return result.stdout.decode('ascii').strip()


def put(root, path, text):
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text, encoding='ascii')


def append_to(root, path, text='changed\n'):
    put(root, path, (root / path).read_text(encoding='ascii') + text
        if (root / path).exists() else text)


def commit(root, subject):
    sample_git(root, 'add', '-A')
    sample_git(root, 'commit', '-q', '-m', subject)
    return sample_git(root, 'rev-parse', 'HEAD')


def file_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sample_repository(root, early=False, later_start=False, at_freeze=None, named_start=None,
                      initialise=True):
    """phase start, frozen inputs, freeze. Returns (phase_start, inputs commit).

    `later_start` writes a freeze.json that names a commit made after an early core change.
    `at_freeze` replaces files in the freeze commit, after freeze.json has pinned the originals."""
    if initialise:
        sample_git(root, 'init', '-q', '-b', 'main')
    put(root, 'src/core.c', 'base\n')
    put(root, 'include/core.h', 'base\n')
    start = commit(root, 'phase start')
    for path in FROZEN:
        put(root, path, (ROOT / path).read_text(encoding='ascii') if path in (BOUNDS, VERDICT)
            else 'frozen ' + path + '\n')
    inputs = commit(root, 'inputs')
    named = named_start or start
    if early:
        append_to(root, 'src/core.c')
        early_core = commit(root, 'production before the freeze')
        named = early_core if later_start else named
    put(root, FREEZE, json.dumps({'cpu_model_version': 1, 'phase_start': named,
                                  'inputs_sha256': {p: file_digest(root / p) for p in FROZEN}}))
    put(root, AMENDMENTS, '{"amendments": []}\n')
    for path, text in (at_freeze or {}).items():
        put(root, path, text)
    commit(root, 'freeze')
    return start, inputs


def amend(root, paths, subject=PREFIX + ' self-test', rewrite=False, also=None):
    for path in paths:
        append_to(root, path, '# changed\n')  # the verdict tool must stay loadable
    data = strict_json((root / AMENDMENTS).read_text(encoding='ascii'))
    if rewrite:
        data['amendments'][0]['reason'] = 'rewritten'
    data['amendments'].append({'reason': 'self-test', 'manual_section': '750CL:12.2',
                               'inputs_sha256': {p: file_digest(root / p) for p in paths}})
    put(root, AMENDMENTS, json.dumps(data) + '\n')
    if also:
        append_to(root, also)
    commit(root, subject)


def production(root, path='src/core.c'):
    append_to(root, path)
    commit(root, 'production change')


def side_branch(root, inputs):
    sample_git(root, 'checkout', '-q', '-b', 'side', inputs)
    production(root, 'src/side.c')
    sample_git(root, 'checkout', '-q', 'main')
    sample_git(root, 'merge', '-q', '--no-ff', '-m', 'merge side', 'side')


def recorded(root, start):
    """The anchors a checker committed beside this sample repository would hold."""
    anchors = {name: file_digest(root / path) if (root / path).is_file() else ''
               for name, path in (('freeze_sha256', FREEZE), ('amendments_sha256', AMENDMENTS))}
    return dict(anchors, phase_start=start)


def checked(root, start):
    """check_history with re-recorded digests, so that a history rule is reached on its own."""
    return check_history(root, **recorded(root, start))


def rewrite_json(root, path, change):
    data = strict_json((root / path).read_text(encoding='ascii'))
    change(data)
    put(root, path, json.dumps(data) + '\n')


def entry_for(root, paths):
    return {'reason': 'self-test', 'manual_section': '750CL:12.2',
            'inputs_sha256': {p: file_digest(root / p) for p in paths}}


def record_rule_faults():
    """One planted fault for each rule that no other rule backs up."""
    def reshaped(path, change):
        return lambda root, inputs: rewrite_json(root, path, change)

    def added(**fields):
        return lambda root, inputs: rewrite_json(root, AMENDMENTS, lambda data: data[
            'amendments'].append(dict(entry_for(root, [MODEL]), **fields)))

    def second_freeze(root, inputs):
        original = (root / FREEZE).read_text(encoding='ascii')
        (root / FREEZE).unlink()
        commit(root, 'remove the freeze')
        put(root, FREEZE, original)
        commit(root, 'freeze again')

    def changed_in_head(root, inputs):
        original = (root / VECTORS).read_text(encoding='ascii')
        append_to(root, VECTORS)
        commit(root, PREFIX + ' committed')
        put(root, VECTORS, original)

    def reformatted(root, inputs):
        append_to(root, AMENDMENTS, '\n')
        commit(root, PREFIX + ' no entry')

    def overstated(root, inputs):
        append_to(root, MODEL)
        rewrite_json(root, AMENDMENTS, lambda data: data['amendments'].append(
            entry_for(root, [MODEL, VECTORS])))
        commit(root, PREFIX + ' overstated')

    def staged(root, inputs):
        original = (root / 'src/core.c').read_text(encoding='ascii')
        append_to(root, 'src/core.c')
        sample_git(root, 'add', 'src/core.c')
        put(root, 'src/core.c', original)

    return [
        ('freeze_extra_key', 'freeze.json keys', reshaped(FREEZE, lambda d: d.update(x=1))),
        ('freeze_version', 'model version',
         reshaped(FREEZE, lambda d: d.update(cpu_model_version=2))),
        ('freeze_missing_pin', 'must pin the twelve inputs',
         reshaped(FREEZE, lambda d: d['inputs_sha256'].pop(VECTORS))),
        ('amendments_shape', 'amendments.json shape', reshaped(AMENDMENTS, lambda d: d.update(x=1))),
        ('amendment_without_reason', 'amendment entry shape', added(reason=' ')),
        ('amendment_of_an_unpinned_file', 'amendment pins',
         added(inputs_sha256={'notes.txt': '0' * 64})),
        ('second_freeze', 'exactly one commit adding', second_freeze),
        ('frozen_input_changed_in_head', 'frozen input changed in HEAD', changed_in_head),
        ('uncommitted_amendment', 'amendments.json is uncommitted', added()),
        ('amendment_without_entry', 'append exactly one entry', reformatted),
        ('amendment_overstated', 'differs from the changed files', overstated),
        ('staged_src', 'uncommitted', staged),
    ]


def bad_freeze_self_test():
    """Freeze commits that are wrong from the start."""
    caught = []

    def run(label, diagnostic, prepare):
        with tempfile.TemporaryDirectory(prefix='cpu-oracle-history-') as name:
            root = Path(name).resolve()
            start = prepare(root)
            expect_failure(label, diagnostic, lambda: checked(root, start))
        caught.append(label)

    def wrong_bytes(root):
        start, _ = sample_repository(root, at_freeze={VECTORS: 'other\n'})
        put(root, VECTORS, 'frozen ' + VECTORS + '\n')
        commit(root, 'quiet restore')
        return start

    def entry_at_freeze(root):
        entry = {'reason': 'self-test', 'manual_section': '750CL:12.2', 'inputs_sha256':
                 {MODEL: hashlib.sha256(('frozen %s\n' % MODEL).encode('ascii')).hexdigest()}}
        return sample_repository(root, at_freeze={
            AMENDMENTS: json.dumps({'amendments': [entry]}) + '\n'})[0]

    def unrelated_start(root):
        sample_git(root, 'init', '-q', '-b', 'main')
        put(root, 'notes.txt', 'side\n')
        side = commit(root, 'side')
        sample_git(root, 'checkout', '-q', '--orphan', 'other')
        sample_git(root, 'rm', '-q', '-r', '-f', '.')
        sample_repository(root, named_start=side, initialise=False)
        return side

    run('freeze_commit_differs_from_pin', 'freeze commit differs from its pin', wrong_bytes)
    run('amendment_present_at_freeze', 'not empty at the freeze', entry_at_freeze)
    run('phase_start_not_an_ancestor', 'strictly precede', unrelated_start)
    return caught


def history_self_test():
    verified, awaiting = 'oracle_before_core_verified', 'oracle_frozen_awaiting_core'
    model = [MODEL]

    def twice(root, inputs):
        amend(root, model)
        amend(root, [VECTORS], rewrite=True)

    def unlabelled_then_reverted(root, inputs):
        original = (root / MODEL).read_text(encoding='ascii')
        append_to(root, MODEL)
        commit(root, 'quiet change')
        put(root, MODEL, original)
        commit(root, 'quiet revert')

    def grafted(root, inputs):
        production(root)
        put(root, '.git/info/grafts', sample_git(root, 'rev-parse', 'HEAD') + '\n')

    def early_side_merge(root, inputs, evil=False):
        sample_git(root, 'checkout', '-q', '-b', 'side', inputs)
        put(root, 'notes.txt', 'side\n')
        commit(root, 'unrelated early branch')
        sample_git(root, 'checkout', '-q', 'main')
        sample_git(root, 'merge', '-q', '--no-ff', '--no-commit', 'side')
        if evil:  # a complete amendment inside the merge, so the bytes and the entry agree
            amend(root, model)
        else:
            commit(root, 'merge side')

    def hidden(flag):
        def change(root, inputs):
            sample_git(root, 'update-index', flag, 'src/core.c')
            append_to(root, 'src/core.c')
        return change

    def hidden_deletion(root, inputs):
        sample_git(root, 'update-index', '--assume-unchanged', 'src/core.c')
        (root / 'src/core.c').unlink()

    def hidden_symlink(root, inputs):
        sample_git(root, 'update-index', '--assume-unchanged', 'src/core.c')
        put(root, 'elsewhere.c', 'base\n')  # the same bytes, so only the link gives it away
        (root / 'src/core.c').unlink()
        (root / 'src/core.c').symlink_to(root / 'elsewhere.c')

    def excluded(root, inputs):
        put(root, '.git/info/exclude', 'hidden.c\n')
        put(root, 'src/hidden.c', 'quiet\n')

    def retuned(old, new):
        def change(root, inputs):
            edit(root, VERDICT, old, new)
            amend(root, [VERDICT])
        return change

    passes = [
        ('unrelated_merge', awaiting, 0, early_side_merge),
        ('freeze_then_core', verified, 0, lambda r, i: production(r)),
        ('no_core_commit', awaiting, 0, lambda r, i: None),
        ('labelled_amendment', awaiting, 1, lambda r, i: amend(r, model)),
    ]
    faults = [
        ('core_before_freeze', 'between phase_start and the freeze', None),
        ('core_on_side_branch', 'does not descend from the freeze', side_branch),
        ('amendment_inside_a_merge', 'merge commit changes a frozen input',
         lambda r, i: early_side_merge(r, i, evil=True)),
        ('input_changed_without_amendment', 'frozen input changed',
         lambda r, i: (append_to(r, VECTORS), commit(r, PREFIX + ' no entry'))),
        ('amendment_without_prefix', 'lacks the prefix',
         lambda r, i: amend(r, model, subject='fix: model')),
        ('unlabelled_change_reverted', 'lacks the prefix', unlabelled_then_reverted),
        ('amendment_touches_core', 'amendment touches src or include',
         lambda r, i: amend(r, model, also='src/core.c')),
        ('earlier_amendment_rewritten', 'rewrites an earlier entry', twice),
        ('bounds_amended', 'may never be amended', lambda r, i: amend(r, [UNAMENDABLE[0]])),
        ('baseline_amended', 'may never be amended', lambda r, i: amend(r, [UNAMENDABLE[1]])),
        ('freeze_edited', 'freeze.json changed after its commit',
         lambda r, i: (append_to(r, FREEZE, '\n'), commit(r, PREFIX + ' freeze'))),
        ('uncommitted_src', 'uncommitted', lambda r, i: append_to(r, 'src/core.c')),
        ('uncommitted_include', 'uncommitted', lambda r, i: append_to(r, 'include/new.h')),
        ('assume_unchanged_src', 'uncommitted', hidden('--assume-unchanged')),
        ('skip_worktree_src', 'uncommitted', hidden('--skip-worktree')),
        ('excluded_src', 'uncommitted', excluded),
        ('hidden_src_deletion', 'uncommitted', hidden_deletion),
        ('hidden_src_symlink', 'uncommitted', hidden_symlink),
        ('grafted_history', 'grafted', grafted),
        *record_rule_faults(),
        ('missing_freeze', 'missing file: freeze.json', lambda r, i: (r / FREEZE).unlink()),
        ('amended_ratio', 'differs from bounds.json: RATIOS',
         retuned("'surface': Fraction('1.15')", "'surface': Fraction('1.50')")),
        ('amended_noise', 'differs from bounds.json: NOISE_BOUND',
         retuned("NOISE_BOUND = Fraction('1.10')", "NOISE_BOUND = Fraction('2')")),
        ('amended_judgement', 'breaks bounds.json: surface over its ratio',
         retuned('ratio[w] <= k[w] for', 'ratio[w] <= 2 * k[w] for')),
    ]
    caught, passed = [], []
    for label, status, count, change in passes:
        with tempfile.TemporaryDirectory(prefix='cpu-oracle-history-') as name:
            root = Path(name).resolve()
            start, inputs = sample_repository(root)
            change(root, inputs)
            result = checked(root, start)
            require((result['status'], result['amendments']) == (status, count),
                    'self-test %s: %s' % (label, result))
        passed.append(label)
    for label, diagnostic, change in faults:
        with tempfile.TemporaryDirectory(prefix='cpu-oracle-history-') as name:
            root = Path(name).resolve()
            start, inputs = sample_repository(root, early=change is None)
            if change:
                checked(root, start)  # the good repository must pass first
                change(root, inputs)
            expect_failure(label, diagnostic, lambda: checked(root, start))
        caught.append(label)
    for label, reason in (('shallow_clone', 'shallow'), ('export', 'export')):
        with tempfile.TemporaryDirectory(prefix='cpu-oracle-history-') as name:
            base = Path(name).resolve()
            source, copy = base / 'source', base / 'copy'
            source.mkdir()
            start, _ = sample_repository(source)
            anchors = recorded(source, start)
            production(source)
            if reason == 'shallow':
                sample_git(base, 'clone', '-q', '--depth', '1', source.as_uri(), str(copy))
            else:
                shutil.copytree(source, copy, ignore=shutil.ignore_patterns('.git'))
            result = check_history(copy, **anchors)
            require((result['status'], result.get('reason')) == ('history_unavailable', reason),
                    'self-test %s: %s' % (label, result))
            append_to(copy, MODEL)
            expect_failure(label + '_changed_input', 'frozen input changed',
                           lambda: check_history(copy, **anchors))
        passed.append(label)
        caught.append(label + '_changed_input')
    caught += repinned_self_test() + bad_freeze_self_test()
    with tempfile.TemporaryDirectory(prefix='cpu-oracle-history-') as name:
        root = Path(name).resolve()
        start, _ = sample_repository(root, early=True, later_start=True)
        later = strict_json((root / FREEZE).read_text(encoding='ascii'))['phase_start']
        checked(root, later)  # nothing but the recorded phase start tells them apart
        expect_failure('later_phase_start', 'phase_start differs', lambda: checked(root, start))
    caught.append('later_phase_start')
    return caught, passed


def repinned(root):
    """Change the model and rewrite its digest in freeze.json, in one commit."""
    append_to(root, MODEL)
    manifest = strict_json((root / FREEZE).read_text(encoding='ascii'))
    manifest['inputs_sha256'][MODEL] = file_digest(root / MODEL)
    put(root, FREEZE, json.dumps(manifest))
    commit(root, 'quiet re-pin')


def repinned_self_test():
    """A self-consistent change must fail where no history can show it."""
    faults = (('repinned', 'freeze.json differs from the recorded digest', repinned),
              ('unrecorded_amendment', 'amendments.json differs from the recorded digest',
               lambda root: amend(root, [MODEL])))
    caught = []
    for fault, diagnostic, change in faults:
        for kind in ('shallow', 'export'):
            label = '%s_%s' % (kind, fault)
            with tempfile.TemporaryDirectory(prefix='cpu-oracle-history-') as name:
                base = Path(name).resolve()
                source, copy = base / 'source', base / 'copy'
                source.mkdir()
                start, _ = sample_repository(source)
                anchors = recorded(source, start)
                change(source)
                if kind == 'shallow':
                    sample_git(base, 'clone', '-q', '--depth', '1', source.as_uri(), str(copy))
                else:
                    shutil.copytree(source, copy, ignore=shutil.ignore_patterns('.git'))
                expect_failure(label, diagnostic, lambda: check_history(copy, **anchors))
            caught.append(label)
    return caught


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


def render_words(data):
    def one(value):
        return json.dumps(value, separators=(', ', ': '))

    lines = ['{', ' "schema": %s,' % one(data['schema']), ' "producer": %s,' % one(data['producer']),
             ' "argv": %s,' % one(data['argv']), ' "words": [']
    lines.append(',\n'.join('  ' + one(entry) for entry in data['words']))
    lines += [' ],', ' "not_assembled": %s' % one(data['not_assembled']), '}']
    return '\n'.join(lines) + '\n'


def manual_entries(root):
    """Manual words are written by hand once; keyed by (form_id, sample)."""
    if not (root / WORDS).exists():
        return {}
    data = strict_json(read_text(root / WORDS, WORDS_LIMIT))
    return {(e['form_id'], e['asm']): e for e in data['words'] if e.get('origin') == 'manual'}


def assemble(root, archive, check_only):
    _, rows = read_inventory(root)
    lines = source_lines(rows)
    require(lines, 'no rows with encoding asm')
    carried = manual_entries(root)
    wanted = [(r['form_id'], s) for r in rows if r['encoding'] == 'manual' for s in r['samples']]
    require(sorted(carried) == sorted(wanted),
            'hand-written words differ from the manual rows of the inventory')
    source = source_text(rows)
    openssl = producer.resolve_openssl()
    archive = Path(archive)
    data, _ = producer.load_verified(archive, archive.with_name(archive.name + '.minisig'), openssl)
    with tempfile.TemporaryDirectory(prefix='gamecubicle-cpu-oracle-') as name:
        work = Path(name)
        zig, env = producer.extract_toolchain(data, work)

        def run(argv):
            return producer.run_tool([zig] + argv, work, env, timeout=300)

        (work / 'encodings.s').write_text(source, encoding='ascii')
        for argv in (ASSEMBLE, EXTRACT):
            code, text = run(argv)
            require(code == 0, 'assembler failed: ' + text.replace(name, 'WORK')[:2000])
        refuse_relocations((work / 'enc.o').read_bytes())
        binary = (work / 'enc.bin').read_bytes()
        require(len(binary) == 4 * len(lines), 'word count differs from line count')
        for target in REJECT_TARGETS if wanted else []:
            def accepts(line):
                (work / 'probe.s').write_text(line + '\n', encoding='ascii')
                return run(TARGET + ['-mcpu=' + target, '-c', 'probe.s', '-o', 'probe.o'])[0] == 0

            require(accepts(CONTROL_LINE), 'control line rejected at -mcpu=' + target)
            for _, sample in wanted:
                require(not accepts(sample),
                        'manual sample accepted at -mcpu=%s: %s' % (target, sample))
    words, position = [], 0
    for row in rows:
        for sample in row['samples']:
            if row['encoding'] == 'manual':
                entry = dict(carried[(row['form_id'], sample)])
                entry['assembler_checked'] = False
                entry['rejected_targets'] = REJECT_TARGETS
            else:
                entry = {'form_id': row['form_id'], 'asm': sample,
                         'word': binary[position:position + 4].hex(), 'origin': 'assembler'}
                position += 4
            words.append(entry)
    result = {'schema': SCHEMA, 'producer': identity(),
              'argv': [['zig'] + ASSEMBLE, ['zig'] + EXTRACT], 'words': words,
              'not_assembled': [r['form_id'] for r in rows if r['encoding'] == 'none']}
    rendered = render_words(result)
    if check_only:
        require(read_text(root / SOURCE, INVENTORY_LIMIT) == source,
                'encodings.s differs from a fresh generation')
        require(read_text(root / WORDS, WORDS_LIMIT) == rendered,
                'encodings.json differs from a fresh assembly')
    else:
        (root / SOURCE).write_text(source, encoding='ascii')
        (root / WORDS).write_text(rendered, encoding='ascii')
    return {'lines': len(lines), 'words': len(words), 'manual': len(wanted)}


def stub_model(root):
    """A model for the self-test only: a table of the unchanged words. Not an oracle."""
    _, rows = read_inventory(root)
    disposition = {row['form_id']: row['disposition'] for row in rows}
    table = {int(e['word'], 16): (e['form_id'], operands(e['asm']))
             for e in read_words(root)['words'] if disposition[e['form_id']] == 'admit'}
    (root / 'tools').mkdir(exist_ok=True)
    (root / MODEL).write_text('TABLE = %r\n\n\ndef decode(word):\n    return TABLE.get(word)\n'
                              % table, encoding='ascii')


def edit(root, name, old, new):
    path = root / name
    text = path.read_text(encoding='ascii')
    require(old in text, 'self-test mutation anchor missing: ' + old)
    path.write_text(text.replace(old, new, 1), encoding='ascii')


def edit_words(root, change):
    data = strict_json((root / WORDS).read_text(encoding='ascii'))
    change(data)
    (root / WORDS).write_text(render_words(data), encoding='ascii')


def corrupted_word(root):
    def change(data):
        entry = data['words'][0]
        entry['word'] = '%08x' % (int(entry['word'], 16) ^ 0x00010000)
    edit_words(root, change)


def swapped_operand(root):
    """Swap two source operands everywhere the text appears, keeping the word."""
    for name in (INVENTORY, SOURCE, WORDS):
        edit(root, name, 'add 3,4,5', 'add 3,5,4')


def duplicate_form_id(root):
    line = next(l for l in (root / INVENTORY).read_text(encoding='ascii').split('\n')
                if l.startswith('add\t'))
    edit(root, INVENTORY, line, line + '\n' + line)


def stranded_admit_row(root):
    def change(data):
        data['words'] = [e for e in data['words'] if e['form_id'] != 'add']
        data['not_assembled'].append('add')
    edit_words(root, change)


def missing_model(root):
    (root / MODEL).unlink()


def empty_inventory(root):
    comments, _ = read_inventory(root)
    (root / INVENTORY).write_text('\n'.join(comments + ['\t'.join(COLUMNS)]) + '\n',
                                  encoding='ascii')


def synthetic_object(kind):
    header = bytearray(b'\x7fELF\x01\x02\x01' + bytes(45))
    struct.pack_into('>I', header, 32, 52)
    struct.pack_into('>HH', header, 46, 40, 2)
    section = bytearray(40)
    struct.pack_into('>I', section, 4, kind)
    return bytes(header) + bytes(40) + bytes(section)


def expect_failure(label, diagnostic, action):
    try:
        action()
    except ValueError as error:
        require(diagnostic in str(error),
                'self-test %s failed for another reason: %s' % (label, error))
        return
    raise ValueError('self-test fault not caught: ' + label)


def tiny_set():
    """A small inventory with its cases, for the self-test only. The stub model is a table."""
    rows = [('addco.', 'arithmetic', 'admit', 'asm', 'addco. 3,4,4', '-'),
            ('and', 'logical', 'admit', 'asm', 'and 3,4,5', '-'),
            ('addi', 'arithmetic', 'admit', 'asm', 'addi 3,0,5', '-'),
            ('rlwinm', 'rotate_shift', 'admit', 'asm', 'rlwinm 3,4,0,20,10', '-'),
            ('bc', 'branch', 'admit', 'asm', 'bc 12,2,.+8', '-'),
            ('stw', 'store', 'admit', 'asm', 'stw 5,0(6)', 'project_unmapped_fault'),
            ('divw', 'arithmetic', 'admit', 'asm', 'divw 3,4,5', 'project_divide_undefined'),
            ('tw', 'trap', 'admit', 'asm', 'tw 4,3,5', 'project_trap_refused'),
            ('ps_add', 'paired_single', 'refuse', 'none', '-', '-')]
    next_pc = 'stop=GC_BUDGET_EXHAUSTED,pc=80010004'
    lines = [('addco./1', '7c642415', '-', 'r4=80000000', next_pc + ',xer=e0000000,cr=50000000',
              'carry,overflow,record_cr0,register_overlap'),
             ('and/1', '7c832838', '-', 'xer=80000000', next_pc, '-'),
             ('addi/1', '38600005', '-', '-', next_pc + ',r3=00000005', 'ra_zero'),
             ('rlwinm/1', '54830514', '-', 'r4=ffffffff', next_pc + ',r3=ffe00fff',
              'rotate_wrap'),
             ('bc/1', '41820008', '-', 'cr=20000000', 'stop=GC_BUDGET_EXHAUSTED,pc=80010008',
              'branch_taken'),
             ('bc/2', '41820008', '-', '-', next_pc, 'branch_not_taken'),
             ('stw/1', '90a60000', '-', 'r5=11223344,r6=80100000', next_pc + ',m@80100000=11223344',
              '-'),
             ('stw/2', '90a60000', 'project_unmapped_fault', 'r6=81800000', 'stop=GC_MEMORY_FAULT',
              '-'),
             ('divw/1', '7c642bd6', 'project_divide_undefined', 'r4=00000007',
              next_pc + ',r3=00000000', '-'),
             ('tw/1', '7c832808', '-', '-', next_pc, '-'),
             ('tw/2', '7c832808', 'project_trap_refused', 'r3=00000001,r5=00000002',
              'stop=GC_UNSUPPORTED', '-'),
             ('ps_add/1', '1064282a', '-', '-', 'stop=GC_UNSUPPORTED', '-')]
    return rows, lines


def tiny_root(root):
    rows, lines = tiny_set()
    (root / FIXTURES).mkdir(parents=True)
    (root / 'tools').mkdir()
    header = ['# policy %s: stub.' % label for label in
              ('project_unmapped_fault', 'project_divide_undefined', 'project_trap_refused')]
    (root / INVENTORY).write_text(
        '\n'.join(header + ['\t'.join(row) for row in [COLUMNS] + rows]) + '\n', encoding='ascii')
    vectors, answers, decode, expect = [], [], {}, {}
    for ident, word, label, inputs, out, edges in lines:
        form = ident.split('/')[0]
        origin = ' origin=manual:750CL:B.1' if form == 'ps_add' else ''
        line = 'case=%s word=%s label=%s in:%s out:%s%s' % (ident, word, label, inputs, out, origin)
        vectors.append(line)
        answers.append(line + ' cite=750CL:12.2 edge=' + edges)
        if form != 'ps_add':
            decode[int(word, 16)] = (form, ())
        expect[(int(word, 16), inputs)] = out
    (root / VECTORS).write_text('\n'.join(vectors) + '\n', encoding='ascii')
    (root / ANSWERS).write_text('\n'.join(answers) + '\n', encoding='ascii')
    (root / MODEL).write_text(
        'DECODE = %r\nEXPECT = %r\n\n\ndef decode(word):\n    return DECODE.get(word)\n\n\n'
        'def expect(word, inputs):\n    return EXPECT[(word, inputs)]\n' % (decode, expect),
        encoding='ascii')


def vector_faults():
    def change(old, new, name=VECTORS):
        return lambda root: edit(root, name, old, new)

    def drop(prefix, name):
        def mutate(root):
            text = (root / name).read_text(encoding='ascii').split('\n')
            kept = [line for line in text if not line.startswith(prefix)]
            require(len(kept) < len(text), 'self-test mutation anchor missing: ' + prefix)
            (root / name).write_text('\n'.join(kept), encoding='ascii')
        return mutate

    def plant(root):
        edit(root, VECTORS, 'case=addi/1', '# ' + private_patterns()[1][1] + 'someone\ncase=addi/1')

    origin = ' origin=manual:750CL:B.1'
    return [
        ('duplicate_case_id', 'duplicate case id', change('case=bc/2', 'case=bc/1')),
        ('unknown_key', 'unknown key', change('in:r4=80000000', 'in:r32=80000000')),
        ('admit_row_without_case', 'row without a case', drop('case=addi/', VECTORS)),
        ('policy_label_without_case', 'policy label without a case',
         change('label=project_unmapped_fault', 'label=-')),
        ('memory_outside_windows', 'outside the vector windows',
         change('m@80100000', 'm@80100100')),
        ('fault_with_register_change', 'lists a change',
         change('out:stop=GC_MEMORY_FAULT', 'out:stop=GC_MEMORY_FAULT,r3=00000001')),
        ('wrong_form_word', 'does not decode to its form',
         change('case=addi/1 word=38600005', 'case=addi/1 word=7c642bd6')),
        ('missing_origin', 'origin field', change(origin, '')),
        ('misplaced_origin', 'origin field',
         change('out:stop=GC_UNSUPPORTED' + origin + '\n', 'out:stop=GC_UNSUPPORTED' + origin +
                '\ncase=tw/3 word=7c832808 label=- in:- out:stop=GC_UNSUPPORTED' + origin + '\n')),
        ('admit_row_without_answer', 'admit row without a known answer',
         drop('case=addi/', ANSWERS)),
        ('tag_without_answer', 'edge tag without an answer',
         change('edge=rotate_wrap', 'edge=-', ANSWERS)),
        ('tag_structure_fails', 'edge tag does not hold',
         change('edge=branch_not_taken', 'edge=branch_not_taken,branch_taken', ANSWERS)),
        ('carry_without_a_carry_form', 'edge tag does not hold: and/1 carry',
         change('xer=80000000 out:stop=GC_BUDGET_EXHAUSTED,pc=80010004 cite=750CL:12.2 edge=-',
                'xer=a0000000 out:stop=GC_BUDGET_EXHAUSTED,pc=80010004 cite=750CL:12.2 edge=carry',
                ANSWERS)),
        ('carry_without_a_carry_bit', 'edge tag does not hold: addco./1 carry',
         change('xer=e0000000', 'xer=c0000000', ANSWERS)),
        ('overflow_without_an_overflow_bit', 'edge tag does not hold: addco./1 overflow',
         change('xer=e0000000', 'xer=a0000000', ANSWERS)),
        ('answer_without_cite', 'without a cite', change(' cite=750CL:12.2', '', ANSWERS)),
        ('answer_model_disagrees', 'disagrees with an expected result',
         change('r3=00000005', 'r3=00000006', ANSWERS)),
        ('wrong_vector_output', 'disagrees with an expected result',
         change('r3=00000005', 'r3=000000ff')),
        ('planted_private_path', 'private text', plant),
    ]


def inventory_faults():
    def change(old, new, name=INVENTORY):
        return lambda root: edit(root, name, old, new)

    return [
        ('changed_inherited_set', 'inherited set',
         change('mfmsr\tsystem\tinherited', 'mfmsr\tsystem\trefuse')),
        ('undeclared_label', 'undeclared or repeated policy label',
         change('\tproject_sync_noop\n', '\tproject_bogus\n')),
        ('removed_closure_sentence', 'closure sentence', change('# ' + CLOSURE + '\n', '')),
        ('second_admit_without_word', 'exactly mcrxr',
         change('add\tarithmetic\tadmit\tasm', 'add\tarithmetic\tadmit\tmanual')),
        ('listed_name_without_row', 'listed name has no row',
         change('\ncmpli\n', '\ncmpli\ncmplz\n', NAMES)),
        ('unlisted_row_name', 'row name is not listed',
         change('invalid_form\tother', 'zzz\tother\trefuse\tnone\t-\t-\ninvalid_form\tother')),
    ]


def self_test(root):
    encoding_faults = [
        ('corrupted_word', 'decode mismatch', corrupted_word),
        ('swapped_operand', 'decode mismatch', swapped_operand),
        ('duplicate_form_id', 'duplicate form_id', duplicate_form_id),
        ('admit_row_not_assembled', 'admit row in not_assembled', stranded_admit_row),
        ('missing_model', 'missing model', missing_model),
        ('empty_inventory', 'empty inventory', empty_inventory),
    ]
    caught = []
    for label, diagnostic, mutate in encoding_faults:
        with tempfile.TemporaryDirectory(prefix='cpu-oracle-selftest-') as name:
            copy = Path(name)
            shutil.copytree(root / FIXTURES, copy / FIXTURES)
            stub_model(copy)
            check_encodings(copy)  # the unchanged baseline must pass first
            mutate(copy)
            expect_failure(label, diagnostic, lambda: check_encodings(copy))
        caught.append(label)
    for label, diagnostic, mutate in inventory_faults():
        with tempfile.TemporaryDirectory(prefix='cpu-oracle-selftest-') as name:
            copy = Path(name)
            shutil.copytree(root / FIXTURES, copy / FIXTURES)
            check_inventory(copy)
            mutate(copy)
            expect_failure(label, diagnostic, lambda: check_inventory(copy))
        caught.append(label)
    for label, diagnostic, mutate in vector_faults():
        check = check_public if label == 'planted_private_path' else check_vectors
        with tempfile.TemporaryDirectory(prefix='cpu-oracle-selftest-') as name:
            copy = Path(name)
            tiny_root(copy)
            check_vectors(copy)
            check_public(copy)
            mutate(copy)
            expect_failure(label, diagnostic, lambda: check(copy))
        caught.append(label)
    refuse_relocations(synthetic_object(1))
    expect_failure('relocation_section', 'relocation section',
                   lambda: refuse_relocations(synthetic_object(4)))
    caught.append('relocation_section')
    history_caught, passed = history_self_test()
    caught += history_caught
    return {'cases': len(caught), 'caught': ','.join(caught), 'history_passed': ','.join(passed)}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    for name in ('assemble', 'check-inventory', 'check-words', 'check-encodings', 'check-vectors',
                 'check-public', 'check-history', 'check-runtime', 'self-test'):
        group.add_argument('--' + name, dest='mode', action='store_const', const=name)
    parser.add_argument('--archive', help='pinned compiler archive (with --assemble)')
    parser.add_argument('--check', action='store_true', help='with --assemble: compare, write nothing')
    args = parser.parse_args()
    try:
        if args.mode == 'assemble':
            require(args.archive, '--assemble needs --archive')
            counts = assemble(ROOT, args.archive, args.check)
        else:
            require(not args.archive and not args.check, '--archive and --check need --assemble')
            counts = {'check-inventory': check_inventory, 'check-words': check_words,
                      'check-encodings': check_encodings, 'check-vectors': check_vectors,
                      'check-public': check_public, 'check-history': check_history,
                      'check-runtime': check_runtime, 'self-test': self_test}[args.mode](ROOT)
    except Exception as error:  # a model under check may raise anything
        print('CPU_ORACLE_ERROR %s: %s' % (type(error).__name__, error))
        return 1
    print('CPU_ORACLE_PASS mode=%s %s' %
          (args.mode, ' '.join('%s=%s' % item for item in counts.items())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
