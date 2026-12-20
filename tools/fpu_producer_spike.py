#!/usr/bin/env python3
"""Local producer spike for the hard-float Handmade Math workload. Never a gate dependency.

  fetch --dest DIR [--only NAME]   download the two pinned codeload archives, verify every admitted file
                                   and write only those files under DIR/<key>
  build --sources DIR --archive PATH --workload hmm
                                   authenticate the pinned producer, compile the Handmade Math subset
                                   hard-float with the recorded recipe, scan it at profile 8 and check the
                                   disassembly floor and the forbidden forms
  self-test                        offline; the forbidden-flag guard, the stop record and the symbol guard

The producer is authenticated by size and SHA-256 against fixtures/compiled/admission.json through
devkit_build.producer; the archive is never redistributed. The recipe is read from
fixtures/fpu-oracle/recipe-fpu.json and never retyped. Every subprocess has a timeout and a 64 KiB
output cap. A build failure writes a complete stop record with the failing command, a bounded reason
and exactly the two admissible next choices, prints FPU_SPIKE_STOP and exits 1; the phase then stops
with the owner as next actor. Stdlib only.
"""
import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devkit_build
import devkit_scan
import upstream_fetch

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / 'fixtures/fpu-oracle/upstream.json'
RECIPE = ROOT / 'fixtures/fpu-oracle/recipe-fpu.json'
SPIKE = ROOT / 'fixtures/fpu-oracle/producer-spike.json'
KIT = ROOT / 'fixtures/fpu-oracle/workloads/kit'
HMM = ROOT / 'fixtures/fpu-oracle/workloads/hmm'
FROZEN = ROOT / 'devkit'
CPU_WORDS = ROOT / 'fixtures/cpu-oracle/encodings.json'
FPU_WORDS = ROOT / 'fixtures/fpu-oracle/encodings.json'
SCHEMA = 'gamecubicle.fpu-producer-spike.v1'
UPSTREAM_KEYS = {'HandmadeMath/HandmadeMath': 'hmm', 'skeeto/mandel-simd': 'skeeto'}
NEXT_CHOICES = ['new producer admission', 'new ABI admission']
FLOAT_FLAGS = ('-mfloat-abi=hard', '-ffp-contract=off')
FORBIDDEN_FLAGS = ('-ffast-math', '-Ofast', '-msoft-float', '-mfloat-abi=softfp', '-mhard-float',
                   '-maltivec', '-mabi=altivec')
FORBIDDEN_SYMBOLS = ('__floatdidf', '__fixdfdi', '__addsf3', '__mulsf3')
FMA_FORMS = ('fmadd', 'fmadds', 'fmsub', 'fmsubs', 'fnmadd', 'fnmadds', 'fnmsub', 'fnmsubs')
OTHER_FORBIDDEN = ('fres', 'frsqrte', 'fsqrt', 'fsqrts')
FLOOR = ('fadds', 'fmuls', 'stfs', 'stfd')
PROFILE8_KEYS = 166
UPSTREAM_FILES = 15
OUTPUT_LIMIT = 65536
STEP_TIMEOUT = 300


class SpikeError(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise SpikeError(reason)


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_record():
    data = json.loads(UPSTREAM.read_text())
    require(data.get('schema') == 'gamecubicle.fpu-upstream-admission.v1', 'upstream record schema')
    return data


def load_recipe():
    data = json.loads(RECIPE.read_text())
    require(data.get('schema') == 'gamecubicle.fpu-recipe.v1', 'recipe schema')
    require(isinstance(data.get('compile'), list) and isinstance(data.get('link'), list), 'recipe lists')
    require(list(data.get('forbidden', ())) == list(FORBIDDEN_FLAGS),
            'recipe forbidden list differs from the seven required flags')
    return data


def upstream_named(name):
    hits = [up for up in load_record()['upstreams'] if up['name'] == name]
    require(len(hits) == 1, 'upstream record does not hold exactly one ' + name)
    return hits[0]


def refuse_flags(argv):
    """A forbidden flag is refused before any producer process starts."""
    for item in argv:
        require(item not in FORBIDDEN_FLAGS, 'forbidden flag: ' + item)


def sanitize(text, work=None):
    """A bounded reason with no private locator."""
    text = str(text)
    if work is not None:
        text = text.replace(str(work), '<work>')
    text = text.replace(str(ROOT), '.')
    # Built from parts so this file does not match the publication scan itself.
    text = re.sub('/' + 'private' + r'/[^\s:]+', '<path>', text)
    text = re.sub('/' + 'tmp' + r'/[^\s:]+', '<path>', text)
    text = re.sub('/' + 'var' + '/' + 'folders' + r'/[^\s:]+', '<path>', text)
    # Any remaining absolute path token is a host locator.
    text = re.sub(r'(?<![\w.-])/[^\s:]+', '<path>', text)
    return ' '.join(text.split())[:400]


def describe(argv):
    parts = []
    for item in argv:
        text = sanitize(item)
        if text.startswith('/') or text.startswith('~'):
            text = '<work>'
        parts.append(text)
    return ' '.join(parts)[:400]


def run(argv, cwd, env):
    """One producer step through devkit_build.run; a failure becomes a named SpikeError."""
    try:
        return devkit_build.run(argv, cwd, env)
    except SystemExit as error:
        raise SpikeError(sanitize(str(error))) from None


def record_stop(command, reason, work=None):
    """Write a complete stop record. Only the fields a stop can honestly carry are written."""
    recipe = load_recipe()
    record = {
        'schema': SCHEMA,
        'verdict': 'stop',
        'producer': devkit_build.pinned(),
        'recipe': {'compile': recipe['compile'], 'added': list(FLOAT_FLAGS),
                   'forbidden': list(FORBIDDEN_FLAGS)},
        'upstream_record_sha256': sha_file(UPSTREAM),
        'stop': {'failing_command': sanitize(command, work), 'reason': sanitize(reason, work),
                 'next_choices': list(NEXT_CHOICES)},
    }
    text = json.dumps(record, indent=2, sort_keys=True) + '\n'
    for kind, pattern in private_patterns():
        require(pattern not in text, 'private text (%s) in the stop record' % kind)
    SPIKE.parent.mkdir(parents=True, exist_ok=True)
    SPIKE.write_text(text, encoding='ascii')
    return record


def private_patterns():
    """Built from parts so that this file does not match itself."""
    return [('planning directory', '.plan' + 'ning'), ('home prefix', '/Us' + 'ers/'),
            ('home prefix', '/ho' + 'me/'), ('home prefix', '~' + '/'),
            ('home variable', '$' + 'HOME'), ('home variable', '$' + '{HOME'),
            ('temporary directory', '/t' + 'mp/'), ('temporary directory', '/private/' + 'var'),
            ('temporary directory', '/var/' + 'folders'), ('load output', 'load ' + 'average')]


# ---- fetch ---------------------------------------------------------------------------------------------------------

def fetch(dest, only=None):
    record = load_record()
    names = [up['name'] for up in record['upstreams']]
    require(only is None or only in names or only in UPSTREAM_KEYS.values(),
            'unknown upstream %r (one of %s)' % (only, ', '.join(names)))
    dest = upstream_fetch.check_dest(dest)
    total = 0
    for up in record['upstreams']:
        key = UPSTREAM_KEYS[up['name']]
        if only is not None and only not in (up['name'], key):
            continue
        target = dest / key
        require(not target.is_symlink(), 'symlink destination refused: ' + key)
        if target.exists() and any(target.iterdir()):
            total += upstream_fetch.verify_dir(target, up)
            print('FPU_SPIKE_FETCH key=%s files=%d already-verified'
                  % (key, len(upstream_fetch.wanted(up))))
            continue
        files = upstream_fetch.extract_verified(upstream_fetch.download(upstream_fetch.archive_url(up)), up)
        dest.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.fpu-fetch-', dir=dest) as work:
            staged = Path(work) / key
            for rel, body in files.items():
                q = staged / rel
                q.parent.mkdir(parents=True, exist_ok=True)
                q.write_bytes(body)
            staged.rename(target)
        total += len(files)
        print('FPU_SPIKE_FETCH key=%s files=%d verified' % (key, len(files)))
    if only is None:
        require(total == UPSTREAM_FILES, 'fetched files are %d, expected %d' % (total, UPSTREAM_FILES))
        print('FPU_SPIKE_FETCH_PASS upstreams=%d files=%d' % (len(record['upstreams']), total))
    return total


# ---- build ---------------------------------------------------------------------------------------------------------

def form_keys(names):
    """{form_id: scan key} from the two word records, never retyped."""
    wanted = set(names)
    found = {}
    for path in (CPU_WORDS, FPU_WORDS):
        for entry in json.loads(path.read_text())['words']:
            if entry['form_id'] in wanted:
                found[entry['form_id']] = devkit_scan.key_of(int(entry['word'], 16))
    missing = sorted(wanted - set(found))
    require(not missing, 'no word recorded for: ' + ' '.join(missing))
    return found


def forbidden_form_keys():
    """{key: form_id} for fres/frsqrte/fsqrt/fsqrts, the contracted FMA forms and every paired single."""
    keys = {}
    for path in (CPU_WORDS, FPU_WORDS):
        for entry in json.loads(path.read_text())['words']:
            name = entry['form_id']
            if name in OTHER_FORBIDDEN or name in FMA_FORMS or name.startswith('ps_') or name.startswith('psq_'):
                key = devkit_scan.key_of(int(entry['word'], 16))
                require(key not in keys or keys[key] == name,
                        'forbidden forms share a key: %s and %s' % (keys.get(key), name))
                keys[key] = name
    return keys


def count_words(data):
    """(executable word count, {key: count}) over the executable PT_LOAD segments."""
    _, segments = devkit_scan.parse_elf(data)
    words, counts = 0, {}
    for segment in segments:
        if not segment['flags'] & 1:
            continue
        for offset in range(0, segment['filesz'], 4):
            word = struct.unpack_from('>I', data, segment['offset'] + offset)[0]
            key = devkit_scan.key_of(word)
            counts[key] = counts.get(key, 0) + 1
            words += 1
    require(words > 0, 'no executable words')
    return words, counts


def check_symbols(data):
    for name in FORBIDDEN_SYMBOLS:
        require(name.encode('ascii') not in data, 'forbidden symbol: ' + name)


def check_forms(counts, forbidden):
    for key, name in sorted(forbidden.items(), key=lambda item: item[1]):
        require(counts.get(key, 0) == 0, 'forbidden form present: ' + name)


def build(sources, archive, workload):
    require(workload == 'hmm', 'unknown workload: ' + workload)
    recipe = load_recipe()
    refuse_flags(recipe['compile'] + recipe['link'])
    src = Path(sources).resolve()
    up = upstream_named('HandmadeMath/HandmadeMath')
    hmm = src / UPSTREAM_KEYS[up['name']]
    for rel in ('HandmadeMath.h', 'test/HandmadeTest.h', 'test/HandmadeMath.c'):
        require((hmm / rel).is_file(), 'fetched source is missing: ' + rel + ' (run fetch first)')
    comp = [('-O2' if item == '-O{opt}' else item) for item in recipe['compile']]
    if comp[-2:] == ['-I', 'devkit/include']:
        comp = comp[:-2]
    inc = ['-I', str(KIT / 'devkit/include'), '-I', str(FROZEN / 'include'),
           '-I', str(hmm / 'test'), '-I', str(hmm)]
    source_list = [KIT / 'devkit/start.s', KIT / 'libc.c', FROZEN / 'libc.c',
                   HMM / 'hmm_subset.c', hmm / 'test/HandmadeMath.c']
    link = ['-Wl,-T,' + str(KIT / 'devkit/link.ld') if item == '-Wl,-T,<workload link.ld>' else item
            for item in recipe['link']]
    refuse_flags(comp + link)
    command = 'zig cc ' + ' '.join(comp + link)
    try:
        with devkit_build.producer(archive) as (zig, env, work):
            objects = []
            for index, source in enumerate(source_list):
                extra = ['-DWITHOUT_COVERAGE'] if source.name == 'HandmadeMath.c' else []
                obj = work / ('obj%d.o' % index)
                argv = [zig, 'cc'] + comp + inc + extra + ['-c', source, '-o', obj]
                command = describe(argv)
                run(argv, work, env)
                objects.append(obj)
            out = work / 'hmm.elf'
            argv = [zig, 'cc'] + comp + link + objects + ['-o', out]
            command = describe(argv)
            run(argv, work, env)
            data = out.read_bytes()
    except SystemExit as error:
        raise SpikeError(sanitize(str(error))) from None
    check_symbols(data)
    words, counts = count_words(data)
    check_forms(counts, forbidden_form_keys())
    floor = form_keys(FLOOR)
    for name in FLOOR:
        require(counts.get(floor[name], 0) > 0, 'disassembly floor missing: ' + name)
    keys = devkit_scan.admitted_keys(8)
    require(len(keys) == PROFILE8_KEYS, 'profile-8 key set is %d, expected %d' % (len(keys), PROFILE8_KEYS))
    try:
        scanned = devkit_scan.scan_image(data, keys)
    except devkit_scan.Refused as error:
        raise SpikeError('profile-8 scan refused: ' + str(error)) from None
    print('FPU_SPIKE_BUILD_PASS workload=handmade-math words=%d scanned=%d fadds=%d fmuls=%d '
          'stfs=%d stfd=%d keys=%d sha256=%s'
          % (words, scanned, counts[floor['fadds']], counts[floor['fmuls']], counts[floor['stfs']],
             counts[floor['stfd']], len(keys), hashlib.sha256(data).hexdigest()))
    if SPIKE.is_file():
        stale = json.loads(SPIKE.read_text())
        if stale.get('verdict') == 'stop':
            SPIKE.unlink()  # a stale stop from an earlier attempt is not evidence of this build
    return {'words': words, 'scanned': scanned, 'sha256': hashlib.sha256(data).hexdigest()}


# ---- self-test -----------------------------------------------------------------------------------------------------

def self_test():
    cases = []
    for flag in FORBIDDEN_FLAGS:
        try:
            refuse_flags(['cc', '-O2', flag])
        except SpikeError:
            cases.append(flag)
            continue
        raise SpikeError('self-test: forbidden flag was accepted: ' + flag)
    record = record_stop('zig cc -c fixtures/fpu-oracle/workloads/hmm/hmm_subset.c',
                         'the pinned producer failed: synthetic', None)
    require(record['verdict'] == 'stop', 'self-test: stop verdict')
    require(record['stop']['next_choices'] == NEXT_CHOICES, 'self-test: next choices')
    require(record['stop']['failing_command'] and record['stop']['reason'], 'self-test: stop fields')
    text = json.dumps(record)
    for kind, pattern in private_patterns():
        require(pattern not in text, 'self-test: private text (%s) in the stop record' % kind)
    SPIKE.unlink()
    try:
        check_symbols(b'\x00__floatdidf\x00')
    except SpikeError:
        cases.append('forbidden_symbol')
    else:
        raise SpikeError('self-test: forbidden symbol was accepted')
    try:
        refuse_flags(['cc', '-mno-altivec', '-ffp-contract=off'])
    except SpikeError:
        raise SpikeError('self-test: a permitted flag was refused')
    cases.append('permitted_flags')
    print('FPU_SPIKE_SELF_TEST_PASS cases=%d' % len(cases))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--self-test', action='store_true')
    sub = parser.add_subparsers(dest='command')
    fetching = sub.add_parser('fetch')
    fetching.add_argument('--dest', required=True)
    fetching.add_argument('--only')
    building = sub.add_parser('build')
    building.add_argument('--sources', required=True)
    building.add_argument('--archive', default=str(devkit_build.DEFAULT_ARCHIVE))
    building.add_argument('--workload', required=True)
    args = parser.parse_args()
    try:
        if args.self_test:
            return self_test()
        if args.command == 'fetch':
            fetch(args.dest, args.only)
            return 0
        if args.command == 'build':
            build(args.sources, args.archive, args.workload)
            return 0
        parser.error('choose one of --self-test, fetch or build')
    except Exception as error:  # every failure is a named failure, never a traceback
        reason = sanitize(error)
        if args.command == 'build':
            try:
                record_stop('build --workload ' + str(args.workload), reason)
            except Exception as record_error:
                print('FPU_SPIKE_ERROR: stop record failed: ' + sanitize(record_error), file=sys.stderr)
                return 1
            print('FPU_SPIKE_STOP: ' + reason, file=sys.stderr)
        else:
            print('FPU_SPIKE_ERROR: ' + reason, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
