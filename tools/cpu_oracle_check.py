#!/usr/bin/env python3
"""Checks on the CPU oracle inputs under fixtures/cpu-oracle.

  python3 -I tools/cpu_oracle_check.py --self-test          planted faults must be caught
  python3 -I tools/cpu_oracle_check.py --check-inventory    closed list, contract and name coverage
  python3 -I tools/cpu_oracle_check.py --check-words        inventory, encodings.s and words agree
  python3 -I tools/cpu_oracle_check.py --check-encodings    the model decodes every frozen word
  python3 -I tools/cpu_oracle_check.py --assemble [--check] --archive PATH

--assemble is a development step that runs the pinned compiler from the verified archive; it is
never part of a gate. The other modes are offline and use the standard library only. A passing mode
prints one CPU_ORACLE_PASS line with counts; a failure prints CPU_ORACLE_ERROR and exits 1.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile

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

INVENTORY_LIMIT = 1024 * 1024
WORDS_LIMIT = 4 * 1024 * 1024
MODEL_LIMIT = 4 * 1024 * 1024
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
          'project_sync_noop', 'project_dcbz_ram')
INHERITED = frozenset(('mfmsr', 'mtmsr', 'rfi', 'mfspr_srr0', 'mtspr_srr0', 'mfspr_srr1',
                       'mtspr_srr1', 'mfspr_dec', 'mtspr_dec', 'mftb_tbl', 'mftb_tbu'))
CLASS_ROWS = ('invalid_form', 'illegal_word')
# Variant spellings of a listed name that have their own admit row.
OVERFLOW = ('add', 'addc', 'adde', 'addme', 'addze', 'subf', 'subfc', 'subfe', 'subfme', 'subfze',
            'neg', 'mullw', 'divw', 'divwu')
BRANCHES = {'ba': 'b', 'bl': 'b', 'bla': 'b', 'bca': 'bc', 'bcl': 'bc', 'bcla': 'bc',
            'bclrl': 'bclr', 'bcctrl': 'bcctr'}
SPLIT = ('mfspr', 'mtspr', 'mftb')  # one row per register, named name_register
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
    refuse_relocations(synthetic_object(1))
    expect_failure('relocation_section', 'relocation section',
                   lambda: refuse_relocations(synthetic_object(4)))
    caught.append('relocation_section')
    return {'cases': len(caught), 'caught': ','.join(caught)}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    for name in ('assemble', 'check-inventory', 'check-words', 'check-encodings', 'self-test'):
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
            counts = {'check-inventory': check_inventory, 'check-words': check_words, 'check-encodings': check_encodings,
                      'self-test': self_test}[args.mode](ROOT)
    except Exception as error:  # a model under check may raise anything
        print('CPU_ORACLE_ERROR %s: %s' % (type(error).__name__, error))
        return 1
    print('CPU_ORACLE_PASS mode=%s %s' %
          (args.mode, ' '.join('%s=%s' % item for item in counts.items() if item[1])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
