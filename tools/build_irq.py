#!/usr/bin/env python3
"""Admit and verify the original compiled ISR guest (fixtures/irq).

The guest is the revised draft of the re-decided gate record (compiles_used 2), kept byte for byte (sources,
recipe and product equal the probe fixtures/irq-probe); this tool binds those bytes, a literal oracle and a stage marker together. Offline operations
(--check, --prepare, --generate, --generate-outputs, --self-test, --scratch, --compare-counters) never invoke the
guest producer. The operations that compile (--admit, --rebuild) take an explicit archive from the caller,
authenticate it by size, SHA-256 and compiler identity, compile only the three admitted sources in an isolated
temporary directory and never run as part of the canonical gate.

  build_irq.py --check                          offline verification of the admission and the product
  build_irq.py --prepare                        create or validate generated/irq.elf and generated/irq_fixture.h
  build_irq.py --generate                       write generated/irq.elf and generated/irq_fixture.h
  build_irq.py --generate-outputs               compare the generated outputs, never creating them
  build_irq.py --self-test                      offline refusal controls on temporary copies
  build_irq.py --scratch DIR                    write DIR/irq.elf and DIR/irq_fixture.h with no admission marker
  build_irq.py --compare-counters FILE          compare a six-key counters JSON line with the oracle's line
  build_irq.py --rebuild --archive A            isolated replay compared byte for byte with fixtures/irq/fixture.elf
  build_irq.py --admit   --archive A            replay, then write the admission (the stage marker) last

The offline proof modes end with exactly one stdout line `IRQ_PROOF_PASS {json}` and print nothing on stderr; the
self-test ends with `IRQ_BUILD_SELFTEST_PASS cases=N`. Exit codes: 0 pass; 1 tool, input or producer failure
(IRQ_PROOF_FAIL: <reason> on stderr).

The admission is the stage marker fixtures/irq/admission.json; it is written last, by --admit, and nowhere else.
"""
import argparse
import functools
import hashlib
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_surface  # read-only: the producer pins and the pinned argv (one source of the pins)


class _ProbeIrq:
    """tools/probe_irq.py (read-only: ELF parsing and the diagnostic reduction), loaded on first use."""

    def __getattr__(self, name):
        import probe_irq as module
        globals()['probe_irq'] = module
        return getattr(module, name)


probe_irq = _ProbeIrq()

ROOT = build_surface.ROOT
FIXTURE = ROOT / 'fixtures/irq'
PROBE_DIR = ROOT / 'fixtures/irq-probe'
PROBE_REPORT = PROBE_DIR / 'probe-report.json'
PROBE_ELF = PROBE_DIR / 'probe.elf'
GATE_DECISION = PROBE_DIR / 'gate-decision.json'
REFERENCE = ROOT / 'tools/irq_reference.py'
SOURCE_NAMES = ('guest.c', 'start.s', 'link.ld')
# Source pins: the revised deciding sources of the re-decided gate (compiles_used 2, fixtures/irq-probe/gate-decision.json).
SOURCE_DIGESTS = {
    'guest.c': '5f5a28962aa20217b09b143854b9dc9fc23ac74282d25ec24c615bbe6ece5320',
    'start.s': '60f944283ae327d248ba8bc383645a1cfc46c82fc8ca89337b17f9c04bfe57d7',
    'link.ld': '877f9883f24e9f48356ddb5ac32d0b152bca2d028420796e27e09fb27bded4d5',
}
PRODUCT_NAME = 'irq.elf'
PRODUCT_SHA = 'be23c3246b958c0780c377083d34b5c838eb78bbf9cf022d400c5c31c66cc896'  # the revised deciding product; None refuses
ARCHIVE_SHA = build_surface.ARCHIVE_SHA
COMPILER_SHA = build_surface.COMPILER_SHA
TOOLCHAIN = build_surface.TOOLCHAIN
BUILD_TIMEOUT = 120
ELF_LIMIT = 1024 * 1024
TEXT_LIMIT = 1024 * 1024
PROFILE = 'homebrew-int-1'
ENTRY = 0x80003100
INPUT_ADDRESS = 0x80004000
VECTOR_EXT = 0x80000500
VECTOR_DEC = 0x80000900
TABLE_ADDRESS = 0x80000B00
COUNTER_KEYS = ('vi_entries', 'si_entries', 'dec_entries', 'spurious_entries', 'ext_entries', 'frame_word')
ANCESTRY_MARK = 'never from a guest run, a guest binary or emulator bytes'


def _flags():
    flags = list(build_surface.FLAGS)
    if flags[-4:] != ['-o', 'surface.elf', 'start.s', 'surface.c']:
        raise ValueError('irq pinned argv shape')
    return flags[:-4] + ['-o', PRODUCT_NAME, 'start.s', 'guest.c']


FLAGS = _flags()
RECIPE = {
    'schema': 1,
    'argv': FLAGS,
    'environment': {'ZIG_GLOBAL_CACHE_DIR': 'isolated/global',
                    'ZIG_LOCAL_CACHE_DIR': 'isolated/local'},
    'libraries': [],
}
RIGHTS = {
    'source': 'Original project-authored freestanding C source; local validation only.',
    'source_header_comment': ('The guest header comment still reads "Draft ... not admitted" because the source is '
                              'kept byte-identical to the deciding revised draft of the re-decided gate (compiles_used 2); '
                              'editing it would void the pinned digest.'),
    'startup_linker': 'Original project-authored startup and linker script; no SDK, CRT or third-party homebrew library.',
    'producer': ('Official Zig 0.17.1 development tool only; Zig MIT and bundled '
                 'LLVM/Clang/LLD Apache-2.0 WITH LLVM-exception; no tool redistribution.'),
    'producer_authentication': TOOLCHAIN['authentication'],
    'linked_inputs': 'Only start.s and guest.c; no runtime, libraries, external assets or undefined symbols.',
    'generated_output': 'Exact compiler output admitted for local checks; not a license or redistribution grant.',
    'oracle': ('Literal independent tables and expectations; not generated from emulator execution or '
               'compiler output.'),
    'assets': 'No external assets are linked or embedded.',
    'redistribution': 'No project license, publication or redistribution permission is selected.',
}

PRODUCER_INVOCATIONS = 0


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def strict(text):
    require(len(text) <= TEXT_LIMIT, 'irq JSON size')

    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'irq duplicate JSON key')
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('irq nonfinite JSON')

    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)
    except RecursionError:
        raise ValueError('irq JSON nesting') from None


def equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return set(actual) == set(expected) and all(equal(actual[key], value)
                                                    for key, value in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(equal(a, b)
                                                    for a, b in zip(actual, expected))
    return actual == expected


def read(path, limit=TEXT_LIMIT):
    with Path(path).open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'irq excessive file: ' + Path(path).name)
    return data


def run_tool(argv, cwd, env, timeout=BUILD_TIMEOUT):
    """Bounded subprocess run returning (exit code, text); never raises on a nonzero exit."""
    with tempfile.TemporaryFile() as output:
        result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, timeout=timeout)
        output.seek(0)
        text = output.read(65537)
    require(len(text) <= 65536, 'irq producer excessive output')
    return result.returncode, text.decode(errors='replace')


# --- the pinned inputs -----------------------------------------------------------------------------

def source_digests(fixture=None):
    fixture = FIXTURE if fixture is None else fixture
    return {name: sha(read(fixture / name, 256 * 1024)) for name in SOURCE_NAMES}


def check_sources(fixture=None):
    actual = source_digests(fixture)
    for name in SOURCE_NAMES:
        require(actual[name] == SOURCE_DIGESTS[name],
                'irq source digest differs from the Phase 19 gate decision: ' + name)
    return actual


def check_decision(decision=None):
    """The deciding record must equal the committed probe files and the pins of this tool."""
    text = read(GATE_DECISION).decode() if decision is None else decision
    record = strict(text)
    require(type(record) is dict, 'irq gate decision shape')
    require(record.get('deciding_sources_sha256') == SOURCE_DIGESTS, 'irq gate decision pin mismatch: sources')
    require(record.get('probe_elf_sha256') == PRODUCT_SHA, 'irq gate decision pin mismatch: probe_elf_sha256')
    probe_elf = read(PROBE_ELF, ELF_LIMIT)
    require(sha(probe_elf) == record.get('probe_elf_sha256'), 'irq gate decision pin mismatch: probe_elf_sha256')
    report_bytes = read(PROBE_REPORT)
    require(record.get('probe_report_sha256') == sha(report_bytes), 'irq gate decision pin mismatch: probe_report_sha256')
    require(record.get('outcome') == 'within-cut', 'irq gate decision outcome')
    report = strict(report_bytes.decode())
    argv = [PRODUCT_NAME if item == 'probe.elf' else item for item in report.get('argv', [])]
    require(argv == FLAGS, 'irq pinned argv differs from the probe report')
    return record


# --- oracle ----------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def oracle_counters():
    """The live oracle's counters line (python3 -I tools/irq_reference.py --guest-counters)."""
    result = subprocess.run([sys.executable, '-I', str(REFERENCE), '--guest-counters'],
                            capture_output=True, text=True, check=True, timeout=60)
    live = strict(result.stdout)
    require(type(live) is dict and set(live) == set(COUNTER_KEYS) and all(type(v) is int for v in live.values()),
            'irq oracle counters shape')
    return live


def oracle_shape(oracle):
    """Refuse, with a reason, an oracle that lacks or mistypes a key the product check subscripts directly."""
    require(type(oracle) is dict, 'irq oracle shape')
    for key in ('entry', 'arm_word', 'input_bytes'):
        require(type(oracle.get(key)) is int, 'irq oracle shape: ' + key)
    for key in ('palette_words', 'row_offsets', 'flip_table_words', 'segments'):
        require(type(oracle.get(key)) is list, 'irq oracle shape: ' + key)
    for key in ('vector_words', 'counters'):
        require(type(oracle.get(key)) is dict, 'irq oracle shape: ' + key)
    require(type(oracle.get('ancestry')) is str and ANCESTRY_MARK in oracle['ancestry'], 'irq oracle ancestry')
    for key in ('ext', 'dec'):
        require(type(oracle['vector_words'].get(key)) is int, 'irq oracle shape: vector_words')
    for row in oracle['segments']:
        require(type(row) is dict and type(row.get('address')) is int and type(row.get('flags')) is int and
                all(row.get(key) is None or type(row.get(key)) is int for key in ('filesz', 'memsz')),
                'irq oracle shape: segments')


def words_of(values, count, label):
    require(len(values) == count and all(type(word) is int and 0 <= word < 2 ** 32 for word in values),
            'irq oracle %s' % label)
    return b''.join(struct.pack('>I', word) for word in values)


def check_counters(oracle):
    require(equal(oracle['counters'], oracle_counters()), 'irq oracle counters differ from the live oracle')
    require(oracle['counters']['si_entries'] == 0, 'irq oracle counters: si_entries')


def check_product(oracle, product):
    """Tie the compiled bytes to the literal oracle: entry, the segment map, tables and vector words."""
    oracle_shape(oracle)
    check_counters(oracle)
    info = probe_irq.parse_elf(product)
    require(info['type'] == 2 and info['entry'] == oracle['entry'], 'irq product entry')
    palette = words_of(oracle['palette_words'], 32, 'palette')
    offsets = words_of(oracle['row_offsets'], 32, 'row offsets')
    command = words_of([oracle['arm_word']], 1, 'command word')
    flips = words_of(oracle['flip_table_words'], 64, 'flip table')
    vectors = {VECTOR_EXT: words_of([oracle['vector_words']['ext']], 1, 'vector word'),
               VECTOR_DEC: words_of([oracle['vector_words']['dec']], 1, 'vector word')}
    wanted = {row['address']: row for row in oracle['segments']}
    segments = {segment[2]: segment for segment in info['segments']}
    require(len(wanted) == len(oracle['segments']) == 7 and len(info['segments']) == 7 and set(segments) == set(wanted),
            'irq segment map')
    require(oracle['input_bytes'] == 260, 'irq oracle input size')
    for address, row in wanted.items():
        kind, offset, vaddr, paddr, filesz, memsz, flags, _ = segments[address]
        require(kind == 1 and vaddr == paddr and flags == row['flags'], 'irq segment attributes')
        if row['filesz'] is None:
            require(row['memsz'] is None and filesz == memsz > 0 and offset + filesz <= len(product), 'irq text segment')
        else:
            require(filesz == row['filesz'] and memsz == row['memsz'] and offset + filesz <= len(product),
                    'irq loader-cleared segment size' if filesz == 0 else 'irq segment size')
        data = product[offset:offset + filesz]
        if address == INPUT_ADDRESS:
            require(filesz == oracle['input_bytes'], 'irq input segment')
            require(data[:128] == palette, 'irq palette bytes differ from the oracle')
            require(data[128:256] == offsets, 'irq row offsets differ from the oracle')
            require(data[256:] == command, 'irq command word differs from the oracle')
        elif address in vectors:
            require(data == vectors[address], 'irq vector word differs from the oracle')
        elif address == TABLE_ADDRESS:
            require(data == flips, 'irq flip table differs from the oracle')
    return info


# --- admission, offline verification and generation ---------------------------------------------------

UNSET = object()


def admission_path(fixture, create=False):
    """fixtures/irq/admission.json, the stage marker."""
    marker = fixture / 'admission.json'
    if marker.exists() or create:
        return marker
    raise ValueError('irq admission missing')


def expected_admission(fixture, product):
    sources = check_sources(fixture)
    recipe_bytes = read(fixture / 'recipe.json')
    oracle_bytes = read(fixture / 'oracle.json')
    require(equal(strict(recipe_bytes.decode()), RECIPE), 'irq recipe contract')
    info = check_product(strict(oracle_bytes.decode()), product)
    probe_elf = read(PROBE_ELF, ELF_LIMIT)
    require(product == probe_elf, 'irq product differs from the probe product')
    decision = check_decision()
    return {
        'schema': 1,
        'profile': PROFILE,
        'source_sha256': sources,
        'recipe_sha256': sha(recipe_bytes),
        'oracle_sha256': sha(oracle_bytes),
        'toolchain': TOOLCHAIN,
        'recipe': RECIPE,
        'rights': RIGHTS,
        'probe': {'report_sha256': sha(read(PROBE_REPORT)), 'elf_sha256': sha(probe_elf),
                  'deciding_sources_sha256': dict(SOURCE_DIGESTS)},
        'gate': decision,
        'product': {'name': PRODUCT_NAME, 'size': len(product), 'sha256': sha(product),
                    'entry': info['entry'], 'segments': info['segments'], 'equals_probe_elf': True},
    }


def validate(fixture=None, pinned=UNSET, decision=None):
    """Strict offline validation of the admission against recomputed digests; returns the product."""
    fixture = FIXTURE if fixture is None else fixture
    pinned = PRODUCT_SHA if pinned is UNSET else pinned
    require(pinned is not None, 'irq product digest is not admitted')
    check_sources(fixture)
    check_decision(decision)
    path = admission_path(fixture)
    product = read(fixture / 'fixture.elf', ELF_LIMIT)
    require(sha(product) == pinned, 'irq product digest')
    require(equal(strict(read(path).decode()), expected_admission(fixture, product)), 'irq admission mismatch')
    return product


def generated(build):
    return build / 'generated/irq.elf', build / 'generated/irq_fixture.h'


def header(data):
    values = ','.join('0x%02x' % byte for byte in data)
    return ('/* Exact admitted compiler bytes; no guest compilation is performed here. */\n'
            'static const unsigned char irq_fixture[] = {' + values + '};\n').encode()


def generation(build, create=False, fixture=None):
    paths = generated(build)
    data = validate(fixture)
    for path, contents in zip(paths, (data, header(data))):
        if create:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        else:
            require(read(path, 64 * 1024) == contents, 'irq generated output mismatch: ' + path.name)


def enrolled(build):
    cache = build / 'CMakeCache.txt'
    commands = build / 'compile_commands.json'
    if not cache.exists():
        require(not commands.exists(), 'irq compile command inventory without CMake cache')
        return False
    require(commands.is_file(), 'irq compile command inventory missing')
    rows = strict(read(commands, 16 * 1024 * 1024).decode())
    require(type(rows) is list and all(type(row) is dict and type(row.get('file')) is str
                                       for row in rows), 'irq compile command inventory')
    return any(Path(row['file']).name == 'irq_guest_api.c' for row in rows)


def prepare(build, fixture=None):
    """Create the generated outputs of a new build, or validate the ones already present."""
    present = [path.exists() for path in generated(build)]
    require(all(present) or not any(present), 'irq partial generated outputs')
    generation(build, create=not any(present), fixture=fixture)


def guarded(action):
    """Run an offline action and refuse when it invoked the guest producer."""
    before = PRODUCER_INVOCATIONS
    try:
        result = action()
    except Exception:
        require(PRODUCER_INVOCATIONS == before, 'irq producer invoked offline')
        raise
    require(PRODUCER_INVOCATIONS == before, 'irq producer invoked offline')
    return result


def offline(build, mode, fixture=None):
    """The offline operation: validate the admission and write or compare the generated outputs."""
    receipt = build / 'irq-proof.json'
    if mode == 'check':
        receipt.unlink(missing_ok=True)

    def run():
        validate(fixture)
        paths = generated(build)
        present = [path.exists() for path in paths]
        if mode == 'prepare':
            prepare(build, fixture)
            return True
        if mode == 'generate':
            generation(build, create=True, fixture=fixture)
            return True
        if mode == 'generate-outputs':
            require(all(present), 'irq generated outputs missing')
            generation(build, fixture=fixture)
            return True
        require(all(present) or not any(present), 'irq partial generated outputs')
        if any(present):
            generation(build, fixture=fixture)
        return all(present)

    checked = guarded(run)
    result = {'status': 'passed', 'mode': mode, 'product_sha256': PRODUCT_SHA,
              'guest_producer_invocations': PRODUCER_INVOCATIONS, 'generated_outputs_checked': checked,
              'irq_enrolled': enrolled(build) if mode in ('check', 'generate-outputs') else None}
    if mode == 'check':
        build.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps(result, indent=2) + '\n')
    return result


# --- scratch output and the counters comparison ------------------------------------------------------

def check_inputs(fixture):
    """The offline input checks that need no admission: sources, decision, recipe, oracle and product."""
    check_sources(fixture)
    check_decision()
    require(equal(strict(read(fixture / 'recipe.json').decode()), RECIPE), 'irq recipe contract')
    product = read(fixture / 'fixture.elf', ELF_LIMIT)
    require(sha(product) == PRODUCT_SHA, 'irq product digest')
    check_product(strict(read(fixture / 'oracle.json').decode()), product)
    require(product == read(PROBE_ELF, ELF_LIMIT), 'irq product differs from the probe product')
    return product


def scratch(out, fixture):
    """Write the product and its header under out after the input checks; no marker is read or written."""
    product = guarded(lambda: check_inputs(fixture))
    out.mkdir(parents=True, exist_ok=True)
    (out / PRODUCT_NAME).write_bytes(product)
    (out / 'irq_fixture.h').write_bytes(header(product))
    return {'status': 'passed', 'guest_producer_invocations': PRODUCER_INVOCATIONS, 'product_sha256': sha(product)}


def compare_counters(path):
    """Print the agreement line; return 0 when equal, 1 on the first differing key."""
    live = oracle_counters()
    got = strict(read(path).decode().strip())
    require(type(got) is dict and set(got) == set(COUNTER_KEYS), 'irq counters line shape')
    for key in COUNTER_KEYS:
        if type(got[key]) is not int or got[key] != live[key]:
            print('tracer_agreement: differ ' + key)
            return 1
    print('tracer_agreement: equal')
    return 0


# --- the producer --------------------------------------------------------------------------------------

def archive_bytes(archive):
    archive = Path(archive)
    require(archive.is_file() and archive.stat().st_size == TOOLCHAIN['archive_size'], 'irq archive size')
    data = read(archive, TOOLCHAIN['archive_size'])
    require(sha(data) == ARCHIVE_SHA, 'irq archive digest')
    return data


def require_archive(archive):
    require(archive is not None, 'irq explicit archive required')
    return Path(archive).resolve()


def compile_guest(archive, fixture=None):
    """Authenticate the archive, compile the three sources once and return the product bytes."""
    global PRODUCER_INVOCATIONS
    PRODUCER_INVOCATIONS += 1
    fixture = FIXTURE if fixture is None else fixture
    data = archive_bytes(archive)
    with tempfile.TemporaryDirectory(prefix='gamecubicle-irq-producer-') as name:
        work = Path(name)
        tool = work / 'tool'
        tool.mkdir()
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:xz') as source:
            members = source.getmembers()
            require(len(members) <= 25000 and
                    sum(member.size for member in members) <= 600 * 1024 * 1024,
                    'irq archive resource limit')
            for member in members:
                path = Path(member.name)
                require(not path.is_absolute() and '..' not in path.parts and
                        (member.isfile() or member.isdir()), 'irq unsafe archive member')
            source.extractall(tool, members=members, filter='data')
        zig = tool / ('zig-%s-%s' % (TOOLCHAIN['host'], TOOLCHAIN['release'])) / 'zig'
        require(zig.is_file() and not zig.is_symlink() and
                sha(read(zig, 400 * 1024 * 1024)) == COMPILER_SHA, 'irq compiler identity')
        (work / 'home').mkdir()
        (work / 'tmp').mkdir()
        env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'HOME': str(work / 'home'),
               'TMPDIR': str(work / 'tmp'), 'ZIG_GLOBAL_CACHE_DIR': str(work / 'global'),
               'ZIG_LOCAL_CACHE_DIR': str(work / 'local')}
        code, text = run_tool([zig, 'version'], work, env, 30)
        require(code == 0 and text.strip() == TOOLCHAIN['release'], 'irq compiler version')
        build = work / 'build'
        build.mkdir()
        for source_name in SOURCE_NAMES:
            shutil.copy2(fixture / source_name, build / source_name)
        private = probe_irq.private_directories(work, build, fixture)
        code, text = run_tool([zig] + FLAGS, build, env)
        require(code == 0, 'irq compile failed: ' + probe_irq.first_error_line(text, private))
        return read(build / PRODUCT_NAME, ELF_LIMIT)


def rebuild(archive):
    """Explicit isolated replay: compile the pinned inputs again and compare byte for byte; no admission needed."""
    product = check_inputs(FIXTURE)
    started = time.perf_counter()
    elf = compile_guest(archive)
    require(elf == product, 'irq rebuild byte mismatch')
    return {'status': 'passed', 'archive_sha256': ARCHIVE_SHA, 'product_sha256': sha(elf),
            'seconds': round(time.perf_counter() - started, 3), 'guest_producer_invocations': PRODUCER_INVOCATIONS}


def write_admission(fixture, elf):
    """Write the product and then the admission (the stage marker) last; returns the admission path."""
    product = check_inputs(fixture)
    require(elf == product, 'irq rebuild byte mismatch')
    admission = expected_admission(fixture, elf)
    target = admission_path(fixture, create=True)
    (fixture / 'fixture.elf').write_bytes(elf)
    target.write_text(json.dumps(admission, indent=2) + '\n')
    return target


def admit(archive):
    """Compile once, require the probe product, write the product and the admission last."""
    check_inputs(FIXTURE)
    elf = compile_guest(archive)
    target = write_admission(FIXTURE, elf)
    print('IRQ_ADMIT_PASS ' + json.dumps({'admission': target.name, 'product_sha256': sha(elf), 'size': len(elf)},
                                         sort_keys=True))
    return 0


# --- offline self-test ---------------------------------------------------------------------------------

class SelfTestFailure(Exception):
    pass


def self_test():
    """Offline refusal controls on temporary copies: each planted drift must be refused for its own reason."""
    check_inputs(FIXTURE)
    if (FIXTURE / 'admission.json').exists():
        validate()
    cases = 0
    real = (FIXTURE / 'fixture.elf').read_bytes()
    info = probe_irq.parse_elf(real)
    segments = {segment[2]: segment for segment in info['segments']}
    with tempfile.TemporaryDirectory(prefix='gamecubicle-irq-selftest-') as name:
        base = Path(name)

        def fresh(label):
            """A temporary copy of the fixture directory with a synthetic admission (the real one may not exist)."""
            target = base / label
            shutil.copytree(FIXTURE, target, ignore=shutil.ignore_patterns('admission.json'))
            (target / 'admission.json').write_text(
                json.dumps(expected_admission(target, (target / 'fixture.elf').read_bytes()), indent=2) + '\n')
            return target

        def wrong(label, reason, error):
            raise SelfTestFailure('%s: wanted %r got %r' % (label, reason, str(error)))

        def refused(label, mutate, reason, **options):
            nonlocal cases
            target = fresh(label)
            mutate(target)
            try:
                validate(target, **options)
            except ValueError as error:
                if reason not in str(error):
                    wrong(label, reason, error)
            except Exception as error:
                raise SelfTestFailure('%s: validator crashed with %s instead of refusing: %s'
                                      % (label, type(error).__name__, error)) from None
            else:
                raise SelfTestFailure(label + ': planted drift was accepted')
            cases += 1

        def flip_byte(path, offset):
            data = bytearray(path.read_bytes())
            data[offset] ^= 1
            path.write_bytes(bytes(data))

        def edit_json(name, change):
            def mutate(target):
                data = strict((target / name).read_text())
                change(data)
                (target / name).write_text(json.dumps(data, indent=2) + '\n')
            return mutate

        def edit_admission(change):
            return edit_json('admission.json', change)

        def edit_oracle(change):
            return edit_json('oracle.json', change)

        def repinned(label, change, reason):
            nonlocal cases
            target = fresh(label)
            data = bytearray((target / 'fixture.elf').read_bytes())
            change(data)
            (target / 'fixture.elf').write_bytes(bytes(data))
            try:
                validate(target, pinned=sha(bytes(data)))
            except ValueError as error:
                if reason not in str(error):
                    wrong(label, reason, error)
            except Exception as error:
                raise SelfTestFailure('%s: validator crashed with %s: %s' % (label, type(error).__name__, error)) from None
            else:
                raise SelfTestFailure(label + ': planted product drift was accepted')
            cases += 1

        def phdr(address):
            header_offset = struct.unpack_from('>I', real, 28)[0]
            for index, segment in enumerate(info['segments']):
                if segment[2] == address:
                    return header_offset + 32 * index
            raise SelfTestFailure('self-test: segment not found')

        def put32(data, offset, value):
            struct.pack_into('>I', data, offset, value)

        def byte_at(address, extra):
            return segments[address][1] + extra

        # Sources, startup, linker.
        refused('source_byte', lambda t: flip_byte(t / 'guest.c', 2000), 'irq source digest')
        refused('startup_byte', lambda t: flip_byte(t / 'start.s', 5), 'irq source digest')
        refused('linker_byte', lambda t: flip_byte(t / 'link.ld', 40), 'irq source digest')
        # Recipe.
        refused('recipe_flag', lambda t: (t / 'recipe.json').write_text(
            (t / 'recipe.json').read_text().replace('"-O2"', '"-O1"')), 'irq recipe contract')
        refused('recipe_output_name', lambda t: (t / 'recipe.json').write_text(
            (t / 'recipe.json').read_text().replace('"irq.elf"', '"x.elf"')), 'irq recipe contract')
        refused('recipe_argv_string', edit_json('recipe.json', lambda r: r.update(argv='cc -o irq.elf')),
                'irq recipe contract')
        # Oracle.
        refused('oracle_palette_word', edit_oracle(lambda o: o['palette_words'].__setitem__(
            0, o['palette_words'][0] ^ 1)), 'irq palette bytes differ from the oracle')
        refused('oracle_row_offset', edit_oracle(lambda o: o['row_offsets'].__setitem__(3, 7)),
                'irq row offsets differ from the oracle')
        refused('oracle_arm_word', edit_oracle(lambda o: o.update(arm_word=o['arm_word'] ^ 1)),
                'irq command word differs from the oracle')
        refused('oracle_entry', edit_oracle(lambda o: o.update(entry=o['entry'] + 4)), 'irq product entry')
        refused('oracle_vector_word', edit_oracle(lambda o: o['vector_words'].update(ext=o['vector_words']['ext'] ^ 4)),
                'irq vector word differs from the oracle')
        refused('oracle_flip_word', edit_oracle(lambda o: o['flip_table_words'].__setitem__(
            5, o['flip_table_words'][5] ^ 1)), 'irq flip table differs from the oracle')
        refused('oracle_old_flip_table', edit_oracle(lambda o: o.update(flip_table_words=o['flip_table_words'][:8])),
                'irq oracle flip table')
        refused('oracle_counter', edit_oracle(lambda o: o['counters'].update(vi_entries=o['counters']['vi_entries'] + 1)),
                'irq oracle counters differ from the live oracle')
        refused('oracle_si_counter', edit_oracle(lambda o: o['counters'].update(si_entries=1)),
                'irq oracle counters differ from the live oracle')
        refused('oracle_segment_size', edit_oracle(lambda o: o['segments'][5].update(memsz=264, filesz=264)),
                'irq segment size')
        refused('oracle_missing_key', edit_oracle(lambda o: o.pop('entry')), 'irq oracle shape')
        refused('oracle_mistyped_value', edit_oracle(lambda o: o.update(row_offsets=7)), 'irq oracle shape')
        refused('oracle_not_object', lambda t: (t / 'oracle.json').write_text('[]\n'), 'irq oracle shape')
        refused('oracle_deep_nesting', lambda t: (t / 'oracle.json').write_text('[' * 500000 + ']' * 500000),
                'irq JSON nesting')
        refused('oracle_ancestry', edit_oracle(lambda o: o.update(ancestry='measured from a guest run')),
                'irq oracle ancestry')
        refused('oracle_short_palette', edit_oracle(lambda o: o['palette_words'].pop()), 'irq oracle palette')
        refused('oversized_input', lambda t: (t / 'oracle.json').write_bytes(b' ' * (TEXT_LIMIT + 1)),
                'irq excessive file')
        # The product.
        refused('product_byte', lambda t: flip_byte(t / 'fixture.elf', byte_at(ENTRY, 4)), 'irq product digest')
        refused('wrong_digest_pin', lambda t: None, 'irq product digest', pinned='0' * 64)
        refused('unset_pin', lambda t: None, 'irq product digest is not admitted', pinned=None)
        repinned('product_input_word', lambda d: d.__setitem__(byte_at(INPUT_ADDRESS, 9), d[byte_at(INPUT_ADDRESS, 9)] ^ 1),
                 'irq palette bytes differ from the oracle')
        repinned('product_command_word', lambda d: d.__setitem__(byte_at(INPUT_ADDRESS, 259),
                                                                  d[byte_at(INPUT_ADDRESS, 259)] ^ 1),
                 'irq command word differs from the oracle')
        repinned('product_vector_word', lambda d: d.__setitem__(byte_at(VECTOR_DEC, 3), d[byte_at(VECTOR_DEC, 3)] ^ 4),
                 'irq vector word differs from the oracle')
        repinned('product_flip_word', lambda d: d.__setitem__(byte_at(TABLE_ADDRESS, 31), d[byte_at(TABLE_ADDRESS, 31)] ^ 1),
                 'irq flip table differs from the oracle')
        repinned('product_table_segment_size', lambda d: (put32(d, phdr(TABLE_ADDRESS) + 16, 32), put32(d, phdr(TABLE_ADDRESS) + 20, 32)),
                 'irq segment size')
        repinned('product_text_byte', lambda d: d.__setitem__(byte_at(ENTRY, 8), d[byte_at(ENTRY, 8)] ^ 1),
                 'irq product differs from the probe product')
        repinned('product_segment_flags', lambda d: put32(d, phdr(INPUT_ADDRESS) + 24, 5), 'irq segment attributes')
        repinned('product_mailbox_size', lambda d: put32(d, phdr(0x80008000) + 20, 116), 'irq loader-cleared segment size')
        repinned('product_mailbox_address', lambda d: (put32(d, phdr(0x80008000) + 8, 0x80009000),
                                                        put32(d, phdr(0x80008000) + 12, 0x80009000)),
                 'irq segment map')
        # The admission.
        refused('extra_key', edit_admission(lambda a: a.update(extra=1)), 'irq admission mismatch')
        refused('missing_key', edit_admission(lambda a: a.pop('gate')), 'irq admission mismatch')
        refused('changed_size', edit_admission(lambda a: a['product'].update(size=a['product']['size'] + 1)),
                'irq admission mismatch')
        refused('wrong_profile', edit_admission(lambda a: a.update(profile='homebrew-si-1')), 'irq admission mismatch')
        refused('probe_report_digest', edit_admission(lambda a: a['probe'].update(report_sha256='0' * 64)),
                'irq admission mismatch')
        refused('oracle_digest_key', edit_admission(lambda a: a.update(oracle_sha256='2' * 64)), 'irq admission mismatch')
        refused('admission_missing', lambda t: (t / 'admission.json').unlink(), 'irq admission missing')
        # The deciding record.
        text = read(GATE_DECISION).decode()
        for pin in ('probe_elf_sha256', 'probe_report_sha256'):
            drifted = json.dumps({**strict(text), pin: 'f' * 64})
            refused('decision_' + pin, lambda t: None, 'irq gate decision pin mismatch: ' + pin, decision=drifted)
        refused('decision_sources', lambda t: None, 'irq gate decision pin mismatch: sources',
                decision=json.dumps({**strict(text), 'deciding_sources_sha256': {**SOURCE_DIGESTS, 'guest.c': '0' * 64}}))
        refused('decision_outcome', lambda t: None, 'irq gate decision outcome',
                decision=json.dumps({**strict(text), 'outcome': 'over-cut'}))

        # Generated outputs.
        def synthetic_build(label):
            target = base / label
            fixture = fresh(label + '-fixture')
            return target, fixture

        for label, change in (('header_byte', lambda path: flip_byte(path, 60)),
                              ('product_copy_byte', lambda path: flip_byte(path, 7))):
            target, fixture = synthetic_build(label)
            generation(target, create=True, fixture=fixture)
            elf_path, header_path = generated(target)
            change(header_path if label == 'header_byte' else elf_path)
            try:
                generation(target, fixture=fixture)
            except ValueError as error:
                if 'irq generated output mismatch' not in str(error):
                    raise SelfTestFailure(label + ': wrong refusal ' + str(error)) from None
            else:
                raise SelfTestFailure(label + ': generated drift was accepted')
            cases += 1
        partial, fixture = synthetic_build('partial')
        generation(partial, create=True, fixture=fixture)
        generated(partial)[0].unlink()
        for label, action in (('partial_check', lambda: offline(partial, 'check', fixture)),
                              ('partial_prepare', lambda: offline(partial, 'prepare', fixture))):
            try:
                action()
            except ValueError as error:
                if 'irq partial generated outputs' not in str(error):
                    raise SelfTestFailure(label + ': wrong refusal ' + str(error)) from None
            else:
                raise SelfTestFailure(label + ': partial generated outputs were accepted')
            cases += 1
        absent, fixture = synthetic_build('absent')
        try:
            offline(absent, 'generate-outputs', fixture)
        except ValueError as error:
            if 'irq generated outputs missing' not in str(error):
                raise SelfTestFailure('generate-outputs without outputs: wrong refusal ' + str(error)) from None
        else:
            raise SelfTestFailure('generate-outputs without outputs was accepted')
        if generated(absent)[0].exists():
            raise SelfTestFailure('generate-outputs created an output')
        cases += 1
        # The real marker is absent until the admit step; without it the real fixture refuses with the stated reason.
        if not FIXTURE.joinpath('admission.json').exists():
            try:
                offline(base / 'no-marker', 'check')
            except ValueError as error:
                if 'irq admission missing' not in str(error):
                    raise SelfTestFailure('offline check without a marker: wrong refusal ' + str(error)) from None
            else:
                raise SelfTestFailure('offline check without a marker was accepted')
            cases += 1
        # A full offline check on a synthetic copy passes, runs no producer and writes its receipt.
        good, fixture = synthetic_build('good')
        result = offline(good, 'check', fixture)
        if result['guest_producer_invocations'] != 0 or not (good / 'irq-proof.json').is_file():
            raise SelfTestFailure('offline check of a synthetic admission did not pass')
        cases += 1

        # No producer offline: a producer invocation inside an offline action is itself refused.
        try:
            guarded(lambda: compile_guest(base / 'no-such-archive'))
        except ValueError as error:
            if 'irq producer invoked offline' not in str(error):
                raise SelfTestFailure('producer offline: wrong refusal ' + str(error)) from None
        else:
            raise SelfTestFailure('producer invoked offline was accepted')
        cases += 1
        before, marked = PRODUCER_INVOCATIONS, (FIXTURE / 'admission.json').exists()
        scratch(base / 'scratch', FIXTURE)
        if PRODUCER_INVOCATIONS != before or (FIXTURE / 'admission.json').exists() != marked:
            raise SelfTestFailure('scratch invoked the producer or changed the marker')
        cases += 1

        # The producer archive: explicit, sized and pinned (no producer is ever invoked past the size check).
        for label, action, reason in (
                ('archive_not_given', lambda: require_archive(None), 'irq explicit archive required'),
                ('archive_missing', lambda: archive_bytes(base / 'no-such-archive'), 'irq archive size')):
            try:
                action()
            except ValueError as error:
                if reason not in str(error):
                    raise SelfTestFailure('%s: wanted %r got %r' % (label, reason, str(error))) from None
            else:
                raise SelfTestFailure(label + ': accepted')
            cases += 1
        wrong_archive = base / 'wrong-archive'
        wrong_archive.write_bytes(b'not the pinned toolchain')
        try:
            archive_bytes(wrong_archive)
        except ValueError as error:
            if 'irq archive size' not in str(error):
                raise SelfTestFailure('archive wrong size: ' + str(error)) from None
        else:
            raise SelfTestFailure('archive of the wrong size was accepted')
        cases += 1
        with wrong_archive.open('r+b') as stream:
            stream.truncate(TOOLCHAIN['archive_size'])
        try:
            archive_bytes(wrong_archive)
        except ValueError as error:
            if 'irq archive digest' not in str(error):
                raise SelfTestFailure('archive wrong digest: ' + str(error)) from None
        else:
            raise SelfTestFailure('archive with an unpinned digest was accepted')
        cases += 1

        # The admission writer on a temporary copy: the product and then the marker, nothing outside the copy.
        target = base / 'admit'
        shutil.copytree(FIXTURE, target, ignore=shutil.ignore_patterns('admission.json'))
        marker = write_admission(target, real)
        if marker.name != 'admission.json' or not equal(strict(marker.read_text()),
                                                         expected_admission(target, real)):
            raise SelfTestFailure('the admission writer wrote a different admission')
        try:
            write_admission(target, real[:-1] + bytes([real[-1] ^ 1]))
        except ValueError as error:
            if 'irq rebuild byte mismatch' not in str(error):
                raise SelfTestFailure('admission of another product: wrong refusal ' + str(error)) from None
        else:
            raise SelfTestFailure('admission of another product was accepted')
        cases += 2
    if PRODUCER_INVOCATIONS != 1:
        raise SelfTestFailure('the producer-offline control is the only allowed invocation count')
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, default=ROOT / 'build')
    parser.add_argument('--fixture-dir', type=Path, default=FIXTURE)
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ('admit', 'rebuild', 'check', 'prepare', 'generate', 'generate-outputs', 'self-test'):
        modes.add_argument('--' + mode, action='store_true')
    modes.add_argument('--scratch', type=Path, metavar='DIR')
    modes.add_argument('--compare-counters', type=Path, metavar='FILE')
    parser.add_argument('--archive', type=Path)
    args = parser.parse_args()
    build = args.build_dir.resolve()
    if args.scratch is not None:
        print('IRQ_SCRATCH_PASS ' + json.dumps(scratch(args.scratch.resolve(), args.fixture_dir.resolve()),
                                              sort_keys=True))
        return 0
    if args.compare_counters is not None:
        return compare_counters(args.compare_counters)
    if args.admit or args.rebuild:
        archive = require_archive(args.archive)
        if args.admit:
            return admit(archive)
        receipt = build / 'irq-rebuild-proof.json'
        receipt.unlink(missing_ok=True)
        result = rebuild(archive)
        build.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps(result, indent=2) + '\n')
        print('IRQ_REBUILD_PROOF_PASS ' + json.dumps(result, sort_keys=True))
        return 0
    if args.self_test:
        print('IRQ_BUILD_SELFTEST_PASS cases=%d' % self_test())
        return 0
    mode = next(name for name in ('check', 'prepare', 'generate', 'generate-outputs') if getattr(
        args, name.replace('-', '_')))
    print('IRQ_PROOF_PASS ' + json.dumps(offline(build, mode, args.fixture_dir.resolve()), sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError, tarfile.TarError,
            struct.error, json.JSONDecodeError, SelfTestFailure) as error:
        print('IRQ_PROOF_FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
