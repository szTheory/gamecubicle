#!/usr/bin/env python3
"""Checks on the floating-point oracle inputs under fixtures/fpu-oracle.

  python3 -I tools/fpu_oracle_check.py --check-inventory    overlay rows, float-row coverage and the profile-8 key set
  python3 -I tools/fpu_oracle_check.py --check-encodings    refusal words, assembler source and the not-assembled record
  python3 -I tools/fpu_oracle_check.py --check-upstream     the two pinned upstreams, their licenses and file digests
  python3 -I tools/fpu_oracle_check.py --check-recipe       the v1.5 recipe plus exactly the two float flags
  python3 -I tools/fpu_oracle_check.py --check-public       no private locators in the new public files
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
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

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


def edit_words(root, change):
    data = strict_json((root / WORDS).read_text(encoding='ascii'))
    change(data)
    (root / WORDS).write_text(json.dumps(data) + '\n', encoding='ascii')


def self_test(root):
    def sample(copy):
        for folder in (FIXTURES, CPU_FIXTURES, 'fixtures/compiled'):
            shutil.copytree(root / folder, copy / folder)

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

    faults = [('duplicate_form_id', 'duplicate form_id', duplicate_form_id, check_inventory),
              ('wrong_admit_count', 'admit count', wrong_admit_count, check_inventory),
              ('key_collision', 'admitted and refused keys collide', key_collision, check_inventory),
              ('missing_float_row', 'float row not covered', missing_float_row, check_inventory),
              ('wrong_word', 'word does not encode its form', wrong_word, check_encodings),
              ('private_path', 'private text', private_path, check_public)]
    caught = []
    for label, diagnostic, mutate, check in faults:
        with tempfile.TemporaryDirectory(prefix='fpu-oracle-selftest-') as name:
            copy = Path(name)
            sample(copy)
            check(copy)  # the unchanged copy must pass first
            mutate(copy)
            expect_failure(label, diagnostic, lambda: check(copy))
        caught.append(label)
    return {'cases': len(caught)}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    for name in ('check-inventory', 'check-encodings', 'check-upstream', 'check-recipe',
                 'check-public', 'assemble', 'self-test'):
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
            counts = {'check-inventory': check_inventory, 'check-encodings': check_encodings,
                      'check-upstream': check_upstream, 'check-recipe': check_recipe,
                      'check-public': check_public, 'self-test': self_test}[args.mode](ROOT)
    except Exception as error:
        print('FPU_ORACLE_ERROR %s: %s' % (type(error).__name__, error))
        return 1
    print('FPU_ORACLE_PASS mode=%s %s' %
          (args.mode, ' '.join('%s=%s' % item for item in counts.items())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
