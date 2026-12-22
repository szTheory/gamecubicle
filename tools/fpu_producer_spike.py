#!/usr/bin/env python3
"""Local producer spike for the hard-float Handmade Math workload. Never a gate dependency.

  fetch --dest DIR [--only NAME]   download the two pinned codeload archives, verify every admitted file
                                   and write only those files under DIR/<key>
  build --sources DIR --archive PATH --workload hmm
                                   authenticate the pinned producer, compile the Handmade Math subset
                                   hard-float with the recorded recipe, scan it at profile 8 and check the
                                   disassembly floor and the forbidden forms
  self-test                        offline; the forbidden-flag guard, the stop record and the symbol guard

The symbol guard refuses all four 64-bit int<->double builtins (__floatdidf, __fixdfdi,
__floatundidf, __fixunsdfdi) as well as __addsf3 and __mulsf3, on every built ELF and in the
self-test. 64-bit int<->double conversion is forbidden for this guest ABI because the profile
has no such form; the prohibition is documented in the FPU profile page
(docs/homebrew-fpu-profile.md).

The producer is authenticated by size and SHA-256 against fixtures/compiled/admission.json through
devkit_build.producer; the archive is never redistributed. The recipe is read from
fixtures/fpu-oracle/recipe-fpu.json and never retyped. Every subprocess has a timeout and a 64 KiB
output cap. A build failure writes a complete stop record with the failing command, a bounded reason
and exactly the two admissible next choices, prints FPU_SPIKE_STOP and exits 1; the phase then stops
with the owner as next actor. A failed execute writes that stop record to the producer-spike.stop.json
sidecar and never overwrites the committed pass record. Stdlib only.
"""
import argparse
import hashlib
import json
import re
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devkit_build
import devkit_scan
import run_workloads
import upstream_fetch

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / 'fixtures/fpu-oracle/upstream.json'
RECIPE = ROOT / 'fixtures/fpu-oracle/recipe-fpu.json'
SPIKE = ROOT / 'fixtures/fpu-oracle/producer-spike.json'
# A failed execute must never overwrite the committed pass record: its stop record goes to this sidecar.
STOP = ROOT / 'fixtures/fpu-oracle/producer-spike.stop.json'
KIT = ROOT / 'fixtures/fpu-oracle/workloads/kit'
HMM = ROOT / 'fixtures/fpu-oracle/workloads/hmm'
MANDEL = ROOT / 'fixtures/fpu-oracle/workloads/mandel'
ABI = ROOT / 'fixtures/fpu-oracle/workloads/abi'
FROZEN = ROOT / 'devkit'
CPU_WORDS = ROOT / 'fixtures/cpu-oracle/encodings.json'
FPU_WORDS = ROOT / 'fixtures/fpu-oracle/encodings.json'
SCHEMA = 'gamecubicle.fpu-producer-spike.v1'
UPSTREAM_KEYS = {'HandmadeMath/HandmadeMath': 'hmm', 'skeeto/mandel-simd': 'skeeto'}
NEXT_CHOICES = ['new producer admission', 'new ABI admission']
FLOAT_FLAGS = ('-mfloat-abi=hard', '-ffp-contract=off')
FORBIDDEN_FLAGS = ('-ffast-math', '-Ofast', '-msoft-float', '-mfloat-abi=softfp', '-mhard-float',
                   '-maltivec', '-mabi=altivec')
# The four 64-bit int<->double builtins are forbidden as a set: the guest ABI has no such conversion
# and the profile page documents the prohibition. __addsf3/__mulsf3 are the soft-float helper pair.
FORBIDDEN_SYMBOLS = ('__floatdidf', '__fixdfdi', '__floatundidf', '__fixunsdfdi', '__addsf3', '__mulsf3')
FMA_FORMS = ('fmadd', 'fmadds', 'fmsub', 'fmsubs', 'fnmadd', 'fnmadds', 'fnmsub', 'fnmsubs')
OTHER_FORBIDDEN = ('fres', 'frsqrte', 'fsqrt', 'fsqrts')
FLOOR = ('fadds', 'fmuls', 'stfs', 'stfd')
PROFILE8_KEYS = 166
UPSTREAM_FILES = 15
OUTPUT_LIMIT = 65536
STEP_TIMEOUT = 300
# Measured from the seven compiled category headers: VectorOps.h also registers one MatrixOps test,
# so the registration array holds eight categories and sixty tests, never the assumed seven/59.
REGISTRATION_CATEGORIES = 8
REGISTRATION_BOUND = 10000000
# The full 60-test run retires more than the registration probe; 100M is the measured headroom and
# stays well under the runner's 1e9 maximum. The workload is non-gating, so a miss is recorded.
EXECUTION_BOUND = 100000000
HMM_EXECUTION_CHECK_WORDS = [8, 60, 127, 0]
HMM_EXECUTION_SUMMARY = '60/60 tests passed overall, 0 failures'
# Independent expectation, not an emulator observation: a host build of the pinned upstream scalar
# mandel_basic at 8x8x16 linked with libm sqrtf produces this 192-byte image. The project binary64
# Newton sqrtf produced the same bytes. The record carries the digest, never the image.
SKEETO_IMAGE_SHA256 = '0c720accca302531e03205e017629ac1a6684a258196775edcb054aa615adbe2'
SKEETO_LOG_LENGTH = 192
SKEETO_DISTINCT_VALUES = [3, 5, 6, 7, 8, 9, 14]
CATEGORY_LINE = re.compile(r'category=([A-Za-z][A-Za-z0-9_]*) tests=([0-9]+)')
TOTAL_LINE = re.compile(r'total=([0-9]+)')
COVERAGE_LINE = re.compile(r'coverage=([0-9]+)')
HMM_WORKLOAD = 'handmade-math-subset'
SKEETO_WORKLOAD = 'skeeto-mandel-scalar'
ABI_WORKLOAD = 'float-abi-probe'
TIMING_WORDS = ('seconds', 'timing', 'load_average', 'load ' + 'average')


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


def sanitize_full(text, work=None):
    """A sanitized string with no private locator, without the reason-length cap."""
    text = str(text)
    if work is not None:
        text = text.replace(str(work), '<work>')
    text = text.replace(str(ROOT), '.')
    # Built from parts so this file does not match the publication scan itself.
    text = re.sub('/' + 'private' + r'/[^\s:]+', '<path>', text)
    text = re.sub('/' + 'tmp' + r'/[^\s:]+', '<path>', text)
    text = re.sub('/' + 'var' + '/' + 'folders' + r'/[^\s:]+', '<path>', text)
    # Any remaining absolute path token is a host locator. A path after a placeholder (`<sources>/x`,
    # `<archive>`, `<work>/x`) is already relative and is left readable.
    text = re.sub(r'(?<![\w.>-])/[^\s:]+', '<path>', text)
    return ' '.join(text.split())


def sanitize(text, work=None):
    """A bounded reason with no private locator."""
    return sanitize_full(text, work)[:400]


def command_text(argv, sources=None, archive=None):
    """A recorded command with the archive, sources and repository root replaced by placeholders."""
    text = ' '.join(str(item) for item in argv)
    if archive is not None:
        text = text.replace(str(archive), '<archive>')
    if sources is not None:
        text = text.replace(str(Path(sources).resolve()), '<sources>')
    return sanitize_full(text)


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


def record_stop(command, reason, work=None, path=None):
    """Write a complete stop record. Only the fields a stop can honestly carry are written."""
    recipe = load_recipe()
    target = Path(path) if path is not None else SPIKE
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
    for word in TIMING_WORDS:
        require(word not in text, 'timing word %r in the stop record' % word)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding='ascii')
    return record


def private_patterns():
    """Built from parts so that this file does not match itself."""
    return [('planning directory', '.plan' + 'ning'), ('home prefix', '/Us' + 'ers/'),
            ('home prefix', '/ho' + 'me/'), ('home prefix', '~' + '/'),
            ('home variable', '$' + 'HOME'), ('home variable', '$' + '{HOME'),
            ('temporary directory', '/t' + 'mp/'), ('temporary directory', '/private/' + 'var'),
            ('temporary directory', '/var/' + 'folders'), ('load output', 'load ' + 'average')]


def failure_path(command):
    """Where a failed command's stop record goes.

    A failed execute records the stop beside the pass record, never over it: the committed
    producer-spike.json is the Phase-48 pass evidence and is replaced only by a successful run or
    execute. A failed build/register/run may write the main record because it owns that evidence."""
    return STOP if command == 'execute' else SPIKE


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


def hmm_context(sources):
    """The fetched Handmade Math tree and its upstream record entry."""
    src = Path(sources).resolve()
    up = upstream_named('HandmadeMath/HandmadeMath')
    hmm = src / UPSTREAM_KEYS[up['name']]
    for rel in ('HandmadeMath.h', 'test/HandmadeTest.h', 'test/HandmadeMath.c'):
        require((hmm / rel).is_file(), 'fetched source is missing: ' + rel + ' (run fetch first)')
    return src, up, hmm


def compile_lists(recipe):
    """(compile flags, link flags) with the optimization placeholder and the kit link script resolved."""
    comp = [('-O2' if item == '-O{opt}' else item) for item in recipe['compile']]
    if comp[-2:] == ['-I', 'devkit/include']:
        comp = comp[:-2]
    link = ['-Wl,-T,' + str(KIT / 'devkit/link.ld') if item == '-Wl,-T,<workload link.ld>' else item
            for item in recipe['link']]
    refuse_flags(comp + link)
    return comp, link


def compile_elf(zig, env, work, recipe, sources, includes, per_file, tag):
    """Compile one workload ELF through the pinned producer; return (path, raw argv list)."""
    comp, link = compile_lists(recipe)
    inc = []
    for path in includes:
        inc += ['-I', str(path)]
    objects, commands = [], []
    for index, source in enumerate(sources):
        obj = work / ('%s-%d.o' % (tag, index))
        argv = [zig, 'cc'] + comp + inc + list(per_file.get(Path(source), [])) + ['-c', source, '-o', obj]
        commands.append([str(item) for item in argv])
        run(argv, work, env)
        objects.append(obj)
    out = work / (tag + '.elf')
    argv = [zig, 'cc'] + comp + link + objects + ['-o', out]
    commands.append([str(item) for item in argv])
    run(argv, work, env)
    return out, commands


def scan_elf(data):
    """Scan an ELF at profile 8 and return the scanned word count."""
    keys = devkit_scan.admitted_keys(8)
    require(len(keys) == PROFILE8_KEYS, 'profile-8 key set is %d, expected %d' % (len(keys), PROFILE8_KEYS))
    try:
        return devkit_scan.scan_image(data, keys)
    except devkit_scan.Refused as error:
        raise SpikeError('profile-8 scan refused: ' + str(error)) from None


def inspect_build(data, floor_forms):
    """Symbol guard, forbidden forms, the requested floor forms and the profile-8 scan."""
    check_symbols(data)
    words, counts = count_words(data)
    check_forms(counts, forbidden_form_keys())
    floor = form_keys(floor_forms)
    for name in floor_forms:
        require(counts.get(floor[name], 0) > 0, 'disassembly floor missing: ' + name)
    scanned = scan_elf(data)
    return {'words': words, 'scanned': scanned, 'counts': counts,
            'sha256': hashlib.sha256(data).hexdigest()}


def form_counts(counts):
    """{form_id: count} for every admitted form observed, with the four floor forms always present."""
    names = {}
    for path in (CPU_WORDS, FPU_WORDS):
        for entry in json.loads(path.read_text())['words']:
            names.setdefault(devkit_scan.key_of(int(entry['word'], 16)), entry['form_id'])
    out = {}
    for key, count in counts.items():
        name = names.get(key)
        if name and count:
            out[name] = out.get(name, 0) + count
    for name in FLOOR:
        out.setdefault(name, 0)
    return dict(sorted(out.items()))


def parse_registration(rep):
    """Decode the guest log into (category_tests, total, coverage, exact text)."""
    text = run_workloads.log_text(rep)
    require(text, 'registration log is empty')
    lines = [line for line in text.splitlines() if line]
    require(len(lines) >= REGISTRATION_CATEGORIES + 2,
            'registration log has %d lines, expected at least %d'
            % (len(lines), REGISTRATION_CATEGORIES + 2))
    categories, names, total, coverage = [], set(), None, None
    for line in lines:
        match = CATEGORY_LINE.fullmatch(line)
        if match:
            name, count = match.group(1), int(match.group(2))
            require(name not in names, 'duplicate category: ' + name)
            require(count > 0, 'category %s has a zero count' % name)
            names.add(name)
            categories.append({'name': name, 'num_tests': count})
            continue
        match = TOTAL_LINE.fullmatch(line)
        if match:
            require(total is None, 'duplicate total line')
            total = int(match.group(1))
            continue
        match = COVERAGE_LINE.fullmatch(line)
        if match:
            require(coverage is None, 'duplicate coverage line')
            coverage = int(match.group(1))
            continue
        raise SpikeError('unexpected registration log line: ' + line)
    require(len(categories) == REGISTRATION_CATEGORIES,
            'registration categories are %d, expected %d' % (len(categories), REGISTRATION_CATEGORIES))
    require(total is not None, 'registration total line is missing')
    require(coverage is not None, 'registration coverage line is missing')
    require(total > 0 and total == sum(item['num_tests'] for item in categories),
            'registration total %r differs from the category sum' % total)
    require(coverage > 0, 'registration coverage count is zero')
    return categories, total, coverage, text


def probe_hmm(sources, archive, runner=None, bound=REGISTRATION_BOUND):
    """Build the full and registration-only Handmade Math ELFs, scan both and optionally run registration."""
    recipe = load_recipe()
    refuse_flags(recipe['compile'] + recipe['link'])
    src, up, hmm = hmm_context(sources)
    includes = [KIT / 'devkit/include', FROZEN / 'include', hmm / 'test', hmm]
    sources_full = [KIT / 'devkit/start.s', KIT / 'libc.c', FROZEN / 'libc.c',
                    HMM / 'hmm_subset.c', hmm / 'test/HandmadeMath.c']
    without_coverage = [str(hmm / 'test/HandmadeMath.c')]
    try:
        with devkit_build.producer(archive) as (zig, env, work):
            full_path, full_commands = compile_elf(
                zig, env, work, recipe, sources_full, includes,
                {Path(path): ['-DWITHOUT_COVERAGE'] for path in without_coverage}, 'hmm')
            full = inspect_build(full_path.read_bytes(), FLOOR)
            per_file_reg = {Path(path): ['-DWITHOUT_COVERAGE'] for path in without_coverage}
            per_file_reg[HMM / 'hmm_subset.c'] = ['-DHMM_REGISTRATION_ONLY']
            reg_path, reg_commands = compile_elf(
                zig, env, work, recipe, sources_full, includes, per_file_reg, 'hmm-reg')
            reg_data = reg_path.read_bytes()
            check_symbols(reg_data)
            registration_scan = scan_elf(reg_data)
            registration = None
            if runner is not None:
                require(Path(runner).is_file(), 'runner not found: ' + str(runner))
                code, report = run_workloads.run_elf(runner, reg_path, bound)
                require(code == 0, 'registration run exited %d (outcome=%s status=%s stop=%s '
                        'refused_word=%s pc=%s)'
                        % (code, report.get('outcome'), report.get('result_status'),
                           report.get('stop'), report.get('refused_word'), report.get('pc')))
                require(report.get('outcome') == 'completed',
                        'registration outcome is %r, expected completed' % report.get('outcome'))
                require(report.get('result_status') == '0x00000000',
                        'registration status is %r, expected 0' % report.get('result_status'))
                categories, total, coverage, text = parse_registration(report)
                registration = {'categories': len(categories), 'tests': total,
                                'coverage_cases': coverage, 'category_tests': categories,
                                'log': text, 'result_status': 0,
                                'retired': int(report.get('retired', '0'))}
    except SystemExit as error:
        raise SpikeError(sanitize(str(error))) from None
    return {'upstream': up, 'full': full, 'registration_scan': registration_scan,
            'registration_elf_sha256': hashlib.sha256(reg_data).hexdigest(),
            'registration': registration, 'commands': full_commands + reg_commands}


def build(sources, archive, workload):
    require(workload == 'hmm', 'unknown workload: ' + workload)
    info = probe_hmm(sources, archive, runner=None)
    full = info['full']
    floor = form_keys(FLOOR)
    print('FPU_SPIKE_BUILD_PASS workload=handmade-math words=%d scanned=%d fadds=%d fmuls=%d '
          'stfs=%d stfd=%d keys=%d sha256=%s'
          % (full['words'], full['scanned'], full['counts'][floor['fadds']],
             full['counts'][floor['fmuls']], full['counts'][floor['stfs']],
             full['counts'][floor['stfd']], PROFILE8_KEYS, full['sha256']))
    if SPIKE.is_file():
        stale = json.loads(SPIKE.read_text())
        if stale.get('verdict') == 'stop':
            SPIKE.unlink()  # a stale stop from an earlier attempt is not evidence of this build
    return {'words': full['words'], 'scanned': full['scanned'], 'sha256': full['sha256']}


def register(sources, archive, runner):
    info = probe_hmm(sources, archive, runner=runner)
    reg = info['registration']
    print('FPU_SPIKE_REGISTER_PASS categories=%d tests=%d coverage=%d status=0'
          % (reg['categories'], reg['tests'], reg['coverage_cases']))
    if SPIKE.is_file():
        stale = json.loads(SPIKE.read_text())
        if stale.get('verdict') == 'stop':
            SPIKE.unlink()  # a stale stop from an earlier attempt is not evidence of this probe
    return info


def upstream_pin(up):
    """The recorded upstream identity: commit, license and every admitted file digest."""
    return {'commit': up['commit'], 'license': up['license']['id'],
            'files': {item['path']: item['sha256'] for item in up['files']}}


def check_words(report):
    """The four guest check words as integers, refusing a missing or malformed field."""
    words = []
    for index in range(4):
        value = report.get('result_check%d' % index)
        require(isinstance(value, str) and re.fullmatch(r'0x[0-9a-fA-F]{8}', value),
                'result_check%d is missing or malformed: %r' % (index, value))
        words.append(int(value, 16))
    return words


def execution_build(full):
    """The executed artifact's identity, so an execution is bound to the build it came from.

    The digest and word count must equal the recorded build object; the profile-8 scan words and the
    form counts (which carry the four floor forms) are recorded here as the executed artifact's own
    scan and floor evidence."""
    return {'elf_sha256': full['sha256'], 'text_words': full['words'],
            'profile8_keys': PROFILE8_KEYS, 'profile8_words': full['scanned'],
            'fpu_form_counts': form_counts(full['counts'])}


def execute_hmm(sources, archive, runner, bound=EXECUTION_BOUND):
    """Build the full Handmade Math subset, scan it and run the guarded execution main on profile 8."""
    recipe = load_recipe()
    refuse_flags(recipe['compile'] + recipe['link'])
    src, up, hmm = hmm_context(sources)
    includes = [KIT / 'devkit/include', FROZEN / 'include', hmm / 'test', hmm]
    sources_full = [KIT / 'devkit/start.s', KIT / 'libc.c', FROZEN / 'libc.c',
                    HMM / 'hmm_subset.c', hmm / 'test/HandmadeMath.c']
    per_file = {Path(hmm / 'test/HandmadeMath.c'): ['-DWITHOUT_COVERAGE']}
    try:
        with devkit_build.producer(archive) as (zig, env, work):
            full_path, commands = compile_elf(zig, env, work, recipe, sources_full, includes, per_file, 'hmm-exec')
            full = inspect_build(full_path.read_bytes(), FLOOR)
            require(Path(runner).is_file(), 'runner not found: ' + str(runner))
            code, report = run_workloads.run_elf(runner, full_path, bound, profile=8)
    except SystemExit as error:
        raise SpikeError(sanitize(str(error))) from None
    require(report.get('outcome') == 'completed',
            'execution outcome is %r, expected completed (stop=%s refused_word=%s pc=%s retired=%s)'
            % (report.get('outcome'), report.get('stop'), report.get('refused_word'),
               report.get('pc'), report.get('retired')))
    require(report.get('result_status') == '0x00000000',
            'execution status is %r, expected 0' % report.get('result_status'))
    require(code == 0, 'execution run exited %d' % code)
    words = check_words(report)
    require(words == HMM_EXECUTION_CHECK_WORDS,
            'execution check words are %r, expected %r' % (words, HMM_EXECUTION_CHECK_WORDS))
    text = run_workloads.log_text(report)
    require(HMM_EXECUTION_SUMMARY in text, 'execution summary line is absent from the guest log')
    retired = int(report.get('retired', '0'))
    require(retired > 0, 'execution retired count is not positive')
    log_length = int(report.get('log_length', '0'))
    require(log_length > 0, 'execution log length is not positive')
    execution = execution_build(full)
    execution.update({'tests': 60, 'failures': 0, 'check_words': words, 'retired': retired,
                      'log_length': log_length, 'summary': HMM_EXECUTION_SUMMARY})
    return execution


def execute_skeeto(sources, archive, runner, bound=EXECUTION_BOUND):
    """Build the scalar skeeto mandel, scan it, run it on profile 8 and compare the 192-byte image."""
    recipe = load_recipe()
    refuse_flags(recipe['compile'] + recipe['link'])
    src = Path(sources).resolve()
    up = upstream_named('skeeto/mandel-simd')
    skeeto = src / UPSTREAM_KEYS[up['name']]
    for rel in ('mandel.c', 'mandel.h'):
        require((skeeto / rel).is_file(), 'fetched source is missing: ' + rel + ' (run fetch first)')
    includes = [KIT / 'devkit/include', FROZEN / 'include', skeeto]
    source_list = [KIT / 'devkit/start.s', KIT / 'libc.c', FROZEN / 'libc.c',
                   skeeto / 'mandel.c', MANDEL / 'mandel_main.c']
    try:
        with devkit_build.producer(archive) as (zig, env, work):
            out, commands = compile_elf(
                zig, env, work, recipe, source_list, includes,
                {skeeto / 'mandel.c': ['-Dmain=mandel_upstream_main']}, 'skeeto-exec')
            full = inspect_build(out.read_bytes(), ('fadds', 'fmuls'))
            require(Path(runner).is_file(), 'runner not found: ' + str(runner))
            code, report = run_workloads.run_elf(runner, out, bound, profile=8)
    except SystemExit as error:
        raise SpikeError(sanitize(str(error))) from None
    require(report.get('outcome') == 'completed',
            'skeeto outcome is %r, expected completed (stop=%s refused_word=%s pc=%s retired=%s)'
            % (report.get('outcome'), report.get('stop'), report.get('refused_word'),
               report.get('pc'), report.get('retired')))
    require(report.get('result_status') == '0x00000000',
            'skeeto status is %r, expected 0' % report.get('result_status'))
    require(code == 0, 'skeeto run exited %d' % code)
    try:
        image = bytes.fromhex(report.get('log_hex', ''))
    except ValueError:
        raise SpikeError('skeeto log is not valid hex') from None
    require(len(image) == SKEETO_LOG_LENGTH,
            'skeeto log length is %d, expected %d' % (len(image), SKEETO_LOG_LENGTH))
    digest = hashlib.sha256(image).hexdigest()
    require(digest == SKEETO_IMAGE_SHA256,
            'skeeto image digest differs from the independent expectation: ' + digest)
    nonzero = sum(1 for value in image if value)
    require(nonzero > 0, 'skeeto image is all zero')
    distinct = sorted(set(image))
    require(distinct == SKEETO_DISTINCT_VALUES,
            'skeeto distinct byte values are %r, expected %r' % (distinct, SKEETO_DISTINCT_VALUES))
    retired = int(report.get('retired', '0'))
    require(retired > 0, 'skeeto retired count is not positive')
    execution = execution_build(full)
    execution.update({'image_sha256': digest, 'log_length': len(image), 'nonzero_bytes': nonzero,
                      'distinct_values': distinct, 'retired': retired})
    return execution


def probe_skeeto(sources, archive):
    """Build the scalar skeeto mandel.c with the project platform layer, scan and inspect it."""
    recipe = load_recipe()
    refuse_flags(recipe['compile'] + recipe['link'])
    src = Path(sources).resolve()
    up = upstream_named('skeeto/mandel-simd')
    skeeto = src / UPSTREAM_KEYS[up['name']]
    for rel in ('mandel.c', 'mandel.h'):
        require((skeeto / rel).is_file(), 'fetched source is missing: ' + rel + ' (run fetch first)')
    includes = [KIT / 'devkit/include', FROZEN / 'include', skeeto]
    source_list = [KIT / 'devkit/start.s', KIT / 'libc.c', FROZEN / 'libc.c',
                   skeeto / 'mandel.c', MANDEL / 'mandel_main.c']
    try:
        with devkit_build.producer(archive) as (zig, env, work):
            out, commands = compile_elf(
                zig, env, work, recipe, source_list, includes,
                {skeeto / 'mandel.c': ['-Dmain=mandel_upstream_main']}, 'skeeto')
            info = inspect_build(out.read_bytes(), ('fadds', 'fmuls'))
    except SystemExit as error:
        raise SpikeError(sanitize(str(error))) from None
    return {'upstream': up, 'build': info, 'commands': commands,
            'configured': {'width': 8, 'height': 8, 'depth': 16, 'iterations': 16}}


def probe_abi(sources, archive):
    """Build the float ABI probe, scan it and record the observed spill and move forms. Never run it."""
    recipe = load_recipe()
    refuse_flags(recipe['compile'] + recipe['link'])
    includes = [KIT / 'devkit/include', FROZEN / 'include']
    source_list = [KIT / 'devkit/start.s', KIT / 'libc.c', FROZEN / 'libc.c', ABI / 'abi_probe.c']
    try:
        with devkit_build.producer(archive) as (zig, env, work):
            out, commands = compile_elf(zig, env, work, recipe, source_list, includes, {}, 'abi')
            info = inspect_build(out.read_bytes(), ('stfd', 'lfd'))
    except SystemExit as error:
        raise SpikeError(sanitize(str(error))) from None
    keys = form_keys(('stfd', 'lfd', 'stfs', 'lfs', 'fadds', 'fmuls'))
    observed = {name: info['counts'].get(key, 0) for name, key in keys.items()}
    return {'status': 'pass', 'build': info, 'observed': dict(sorted(observed.items())),
            'commands': commands,
            'notes': ['f1-f8 float arguments, the ninth on the stack', 'f1 float return',
                      'f14-f31 nonvolatile', 'stfd/lfd eight-byte spills']}


def write_spike(record):
    """Write the verdict record and refuse any private locator or timing word in its text."""
    text = json.dumps(record, indent=2, sort_keys=True) + '\n'
    for kind, pattern in private_patterns():
        require(pattern not in text, 'private text (%s) in the spike record' % kind)
    for word in TIMING_WORDS:
        require(word not in text, 'timing word %r in the spike record' % word)
    SPIKE.parent.mkdir(parents=True, exist_ok=True)
    SPIKE.write_text(text, encoding='ascii')
    return record


def run_spike(sources, archive, runner):
    """Fetch verification, both workloads and the ABI probe, then the pass verdict record."""
    recipe = load_recipe()
    src = Path(sources).resolve()
    upstream = load_record()
    for up in upstream['upstreams']:
        key = UPSTREAM_KEYS[up['name']]
        try:
            upstream_fetch.verify_dir(src / key, up)
        except upstream_fetch.Refused as error:
            raise SpikeError('sources failed verification: ' + str(error)) from None
    hmm_info = probe_hmm(src, archive, runner=runner)
    skeeto_info = probe_skeeto(src, archive)
    abi_info = probe_abi(src, archive)
    commands = []
    for info in (hmm_info, skeeto_info, abi_info):
        for argv in info['commands']:
            commands.append(command_text(argv, sources=src, archive=archive))
    record = {
        'schema': SCHEMA,
        'verdict': 'pass',
        'producer': devkit_build.pinned(),
        'recipe': {'compile': recipe['compile'], 'added': list(FLOAT_FLAGS),
                   'forbidden': list(FORBIDDEN_FLAGS)},
        'upstream_record_sha256': sha_file(UPSTREAM),
        'workloads': [
            {'name': HMM_WORKLOAD,
             'upstream': upstream_pin(hmm_info['upstream']),
             'build': {'elf_sha256': hmm_info['full']['sha256'],
                       'text_words': hmm_info['full']['words'],
                       'fpu_form_counts': form_counts(hmm_info['full']['counts'])},
             'registration': hmm_info['registration'],
             'registration_elf_sha256': hmm_info['registration_elf_sha256'],
             'registration_scan': {'profile': 8, 'keys': PROFILE8_KEYS,
                                   'words': hmm_info['registration_scan'], 'refused': []},
             'scan': {'profile': 8, 'keys': PROFILE8_KEYS,
                      'words': hmm_info['full']['scanned'], 'refused': []}},
            {'name': SKEETO_WORKLOAD,
             'upstream': upstream_pin(skeeto_info['upstream']),
             'build': {'elf_sha256': skeeto_info['build']['sha256'],
                       'text_words': skeeto_info['build']['words'],
                       'fpu_form_counts': form_counts(skeeto_info['build']['counts'])},
             'configured': skeeto_info['configured'],
             'scan': {'profile': 8, 'keys': PROFILE8_KEYS,
                      'words': skeeto_info['build']['scanned'], 'refused': []}},
        ],
        'abi': {'status': 'pass', 'observed': abi_info['observed'], 'notes': abi_info['notes'],
                'build': {'elf_sha256': abi_info['build']['sha256'],
                          'text_words': abi_info['build']['words'],
                          'fpu_form_counts': form_counts(abi_info['build']['counts'])},
                'scan': {'profile': 8, 'keys': PROFILE8_KEYS,
                         'words': abi_info['build']['scanned'], 'refused': []}},
        'commands': commands,
        'stop': None,
    }
    write_spike(record)
    print('FPU_SPIKE_RUN_PASS verdict=pass workloads=2')
    return record


def execute(sources, archive, runner, workload):
    """Re-verify both pinned trees, run the selected workloads on the machine and record execution evidence.

    Only the selected workload entries change; the committed pass record's Phase-48 fields stay byte-identical."""
    require(workload in ('hmm', 'skeeto', 'both'), 'unknown workload: ' + workload)
    src = Path(sources).resolve()
    upstream = load_record()
    for up in upstream['upstreams']:
        key = UPSTREAM_KEYS[up['name']]
        try:
            upstream_fetch.verify_dir(src / key, up)
        except upstream_fetch.Refused as error:
            raise SpikeError('sources failed verification: ' + str(error)) from None
    require(Path(runner).is_file(), 'runner not found: ' + str(runner))
    require(SPIKE.is_file(), 'committed pass record is missing: ' + str(SPIKE))
    # A stale stop sidecar from an earlier failed attempt is not evidence of this run.
    if STOP.is_file():
        STOP.unlink()
    record = json.loads(SPIKE.read_text())
    require(record.get('verdict') == 'pass', 'committed record is not a pass record')
    by_name = {entry.get('name'): entry for entry in record.get('workloads', [])}
    require(HMM_WORKLOAD in by_name and SKEETO_WORKLOAD in by_name,
            'committed record lacks the two workload entries')
    selected = ('hmm', 'skeeto') if workload == 'both' else (workload,)
    if 'hmm' in selected:
        execution = execute_hmm(src, archive, runner)
        by_name[HMM_WORKLOAD]['execution'] = execution
        print('FPU_SPIKE_EXECUTE_PASS workload=hmm tests=%d failures=%d retired=%d'
              % (execution['tests'], execution['failures'], execution['retired']))
    if 'skeeto' in selected:
        execution = execute_skeeto(src, archive, runner)
        by_name[SKEETO_WORKLOAD]['execution'] = execution
        print('FPU_SPIKE_EXECUTE_PASS workload=skeeto log_length=%d image_sha256=%s'
              % (execution['log_length'], execution['image_sha256']))
    write_spike(record)
    if STOP.is_file():
        STOP.unlink()  # a successful execute leaves no stop sidecar
    return record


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
    with tempfile.TemporaryDirectory(prefix='fpu-spike-selftest-') as name:
        stop_path = Path(name) / 'stop.json'
        record = record_stop('zig cc -c fixtures/fpu-oracle/workloads/hmm/hmm_subset.c',
                             'the pinned producer failed: synthetic', None, stop_path)
        require(record['verdict'] == 'stop', 'self-test: stop verdict')
        require(record['stop']['next_choices'] == NEXT_CHOICES, 'self-test: next choices')
        require(record['stop']['failing_command'] and record['stop']['reason'], 'self-test: stop fields')
        text = json.dumps(record)
        for kind, pattern in private_patterns():
            require(pattern not in text, 'self-test: private text (%s) in the stop record' % kind)
    for symbol in FORBIDDEN_SYMBOLS:
        try:
            check_symbols(b'\x00' + symbol.encode('ascii') + b'\x00')
        except SpikeError:
            cases.append('forbidden_symbol:' + symbol)
        else:
            raise SpikeError('self-test: forbidden symbol was accepted: ' + symbol)
    try:
        refuse_flags(['cc', '-mno-altivec', '-ffp-contract=off'])
    except SpikeError:
        raise SpikeError('self-test: a permitted flag was refused')
    cases.append('permitted_flags')
    # A failed execute must record its stop beside the pass record, never over it; every other command
    # still owns the main record. This is the control for the WR-04 stop-sidecar rule.
    require(failure_path('execute') == STOP and failure_path('execute') != SPIKE
            and failure_path('build') == SPIKE and failure_path('register') == SPIKE
            and failure_path('run') == SPIKE, 'self-test: execute stop record path')
    cases.append('execute_stop_sidecar')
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
    registering = sub.add_parser('register')
    registering.add_argument('--sources', required=True)
    registering.add_argument('--archive', default=str(devkit_build.DEFAULT_ARCHIVE))
    registering.add_argument('--runner', default=str(ROOT / 'build/gcrun'))
    running = sub.add_parser('run')
    running.add_argument('--sources', required=True)
    running.add_argument('--archive', default=str(devkit_build.DEFAULT_ARCHIVE))
    running.add_argument('--runner', default=str(ROOT / 'build/gcrun'))
    executing = sub.add_parser('execute')
    executing.add_argument('--sources', required=True)
    executing.add_argument('--archive', default=str(devkit_build.DEFAULT_ARCHIVE))
    executing.add_argument('--runner', default=str(ROOT / 'build/gcrun'))
    executing.add_argument('--workload', required=True, choices=('hmm', 'skeeto', 'both'))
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
        if args.command == 'register':
            register(args.sources, args.archive, args.runner)
            return 0
        if args.command == 'run':
            run_spike(args.sources, args.archive, args.runner)
            return 0
        if args.command == 'execute':
            execute(args.sources, args.archive, args.runner, args.workload)
            return 0
        parser.error('choose one of --self-test, fetch, build, register, run or execute')
    except Exception as error:  # every failure is a named failure, never a traceback
        reason = sanitize(error)
        if args.command in ('build', 'register', 'run', 'execute'):
            parts = [args.command]
            for name in ('sources', 'archive', 'runner', 'workload'):
                value = getattr(args, name, None)
                if value is not None:
                    parts += ['--' + name, str(value)]
            command = ' '.join(parts)
            try:
                record_stop(command, reason, path=failure_path(args.command))
            except Exception as record_error:
                print('FPU_SPIKE_ERROR: stop record failed: ' + sanitize(record_error), file=sys.stderr)
                return 1
            print('FPU_SPIKE_STOP command="%s" reason="%s"'
                  % (sanitize(command), reason), file=sys.stderr)
            return 3 if args.command in ('register', 'run', 'execute') else 1
        print('FPU_SPIKE_ERROR: ' + reason, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
