#!/usr/bin/env python3
"""Probe, admit and verify the original compiled SI guest (fixtures/si).

Offline operations (--prepare, --generate, --generate-outputs, --check, --self-test) never invoke the guest
producer. The operations that compile (--probe, --admit, --rebuild) take an explicit archive from the caller,
authenticate it, compile only the three admitted sources in an isolated temporary directory and never run as
part of the canonical gate.

  build_si.py --probe            --archive A   compile once, write <build>/si-probe.json, apply the gate
  build_si.py --admit            --archive A   compile once, apply the gate, write the product and admission
  build_si.py --rebuild          --archive A   isolated replay compared byte for byte with the product
  build_si.py --check                          offline verification of the admission and the product
  build_si.py --prepare                        create or validate generated/si.elf and generated/si_fixture.h
  build_si.py --generate                       write generated/si.elf and generated/si_fixture.h
  build_si.py --generate-outputs               compare the generated outputs, never creating them
  build_si.py --self-test                      offline refusal controls on temporary copies

The offline modes end with exactly one stdout line `SI_PROOF_PASS {json}` and print nothing on stderr; the
self-test ends with `SI_BUILD_SELFTEST_PASS cases=N`. Exit codes: 0 pass; 1 tool, input or producer failure
(SI_PROOF_FAIL: <reason> on stderr); 3 gate failure of a successful compile (SI_PROBE_OVER_GATE <json>).

The gate is the implemented-form gate of the phase: every new form of the compiled guest must be one of the
three forms recorded by fixtures/si-probe/probe-report.json (the amended SEAM-02 decision, compile 2) and
implemented by the interpreter, within the frozen counting rule and cut of tools/probe_si.py.

The admission lives under fixtures/si/admission.draft.json until the landing plan renames it to the stage
marker fixtures/si/admission.json; both present at once is refused.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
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


class _ProbeSi:
    """tools/probe_si.py (read-only: the frozen counting rule, analysis and ELF parsing), loaded on first use. It
    imports the producer tool and its network modules, which every importer of this module would otherwise pay
    for in every process, including the package-staleness probes that never reach an analysis."""

    def __getattr__(self, name):
        import probe_si as module
        globals()['probe_si'] = module
        return getattr(module, name)


probe_si = _ProbeSi()

ROOT = build_surface.ROOT
FIXTURE = ROOT / 'fixtures/si'
PROBE_REPORT = ROOT / 'fixtures/si-probe/probe-report.json'
PROBE_ELF = ROOT / 'fixtures/si-probe/probe.elf'
GATE_DECISION = ROOT / '.planning/phases/16-probe-device-seam-and-si-register-file/16-GATE-DECISION.md'
SOURCE_NAMES = ('si_guest.c', 'start.s', 'link.ld')
# Source pins. si_guest.c is the amended deciding variant (compile 2 of the SEAM-02 re-probe, 16-GATE-DECISION.md
# front matter deciding_source_sha256), not the compile-1 initial draft.
SOURCE_DIGESTS = {
    'si_guest.c': '829bfe20a5a527b9d504775a4b0a70e14a686bd5d1c168d33d1371eef1eb7849',
    'start.s': 'da117313b6d827d1437b7fb79a9c4516abc3340396c6749e9a3becd45f0f1f62',
    'link.ld': 'dea1beeaf57351cfc20a1196efcf613068e039043e31c051857448cb6305a013',
}
PRODUCT_NAME = 'si.elf'
PRODUCT_SHA = '8b866709c3c75076d06c7fff2fe4194166f592ef88f54dc964dd2fa464e8ede8'  # the admitted product; None refuses offline operations
ARCHIVE_SHA = build_surface.ARCHIVE_SHA
COMPILER_SHA = build_surface.COMPILER_SHA
TOOLCHAIN = build_surface.TOOLCHAIN
BUILD_TIMEOUT = 120
ELF_LIMIT = 1024 * 1024
TEXT_LIMIT = 1024 * 1024
INPUT_ADDRESS = 0x80004000
MAILBOX_ADDRESS = 0x80008000
INPUT_WORDS = 65
MAILBOX_BYTES = 80
IMPLEMENTED_FORMS = frozenset(('19/16.lk0.bo12', '20.rc0', '31/183.rc0'))
ANCESTRY_MARK = 'never from a guest run, a guest binary or emulator bytes'


def _flags():
    flags = list(build_surface.FLAGS)
    if flags[-4:] != ['-o', 'surface.elf', 'start.s', 'surface.c']:
        raise ValueError('si pinned argv shape')
    return flags[:-4] + ['-o', PRODUCT_NAME, 'start.s', 'si_guest.c']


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
    'source_header_comment': ('The guest header comment still reads "draft, not admitted" because the source is '
                              'kept byte-identical to the amended deciding draft of the SEAM-02 decision and its '
                              '2026-12-02 amendment; editing it would void the pinned digest.'),
    'startup_linker': 'Original project-authored startup and linker script; no SDK, CRT or third-party homebrew library.',
    'producer': ('Official Zig 0.17.1 development tool only; Zig MIT and bundled '
                 'LLVM/Clang/LLD Apache-2.0 WITH LLVM-exception; no tool redistribution.'),
    'producer_authentication': TOOLCHAIN['authentication'],
    'linked_inputs': 'Only start.s and si_guest.c; no runtime, libraries, external assets or undefined symbols.',
    'generated_output': 'Exact compiler output admitted for local checks; not a license or redistribution grant.',
    'oracle': ('Literal independent tape and expectation tables; not generated from emulator execution or '
               'compiler output.'),
    'assets': 'No external assets are linked or embedded.',
    'redistribution': 'No project license, publication or redistribution permission is selected.',
}
GATE_RULE = ('new forms are a subset of the three forms recorded by the amended SEAM-02 probe and all are '
             'implemented, semantic count <= 5, total <= 6, no FPU, undefined symbol or unclassified word, '
             'linked and loader compatible')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def strict(text):
    require(len(text) <= TEXT_LIMIT, 'si JSON size')

    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'si duplicate JSON key')
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('si nonfinite JSON')

    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)
    except RecursionError:
        raise ValueError('si JSON nesting') from None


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
    require(len(data) <= limit, 'si excessive file: ' + Path(path).name)
    return data


def run_tool(argv, cwd, env, timeout=BUILD_TIMEOUT):
    """Bounded subprocess run returning (exit code, text); never raises on a nonzero exit."""
    with tempfile.TemporaryFile() as output:
        result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, timeout=timeout)
        output.seek(0)
        text = output.read(65537)
    require(len(text) <= 65536, 'si producer excessive output')
    return result.returncode, text.decode(errors='replace')


# --- the implemented-form gate ----------------------------------------------------------------

def implemented_forms():
    """The three forms the interpreter implements for the guest, read from the amended probe report."""
    report = strict(read(PROBE_REPORT).decode('ascii'))
    require(type(report) is dict and type(report.get('new_forms')) is list, 'si implemented-set source')
    forms = report['new_forms']
    require(all(type(item) is str for item in forms) and len(set(forms)) == len(forms) and
            frozenset(forms) == IMPLEMENTED_FORMS, 'si implemented-set shape')
    return frozenset(forms)


def gate(report, implemented=None):
    """Return (passed, failed reasons) for one probe-style report; pure over the report."""
    implemented = implemented_forms() if implemented is None else implemented
    failed = []
    outside = sorted(set(report['new_forms']) - set(implemented))
    if outside:
        failed.append('new_forms_outside_implemented_set:' + ','.join(outside))
    if report['new_form_count_semantic'] > probe_si.CUT_SEMANTIC_MAX:
        failed.append('new_form_count_semantic')
    if report['new_form_count'] > probe_si.CUT_TOTAL_MAX:
        failed.append('new_form_count')
    for field in ('fpu_opcodes', 'undefined_symbols', 'unclassified'):
        if report[field]:
            failed.append(field)
    if report['elf_linked'] is not True:
        failed.append('elf_linked')
    if report['loader_compatible'] is not True:
        failed.append('loader_compatible')
    return not failed, failed


def source_digests(fixture=None):
    fixture = FIXTURE if fixture is None else fixture
    return {name: sha(read(fixture / name, 256 * 1024)) for name in SOURCE_NAMES}


def check_sources(fixture=None):
    actual = source_digests(fixture)
    for name in SOURCE_NAMES:
        require(actual[name] == SOURCE_DIGESTS[name],
                'si source digest differs from the Phase 16 gate decision and its 2026-12-02 amendment: ' + name)
    return actual


def check_decision(decision=None):
    """The amended SEAM-02 pins must equal the committed report, ELF and the pinned deciding source."""
    text = read(GATE_DECISION).decode('utf-8', 'replace') if decision is None else decision
    pins = probe_si.decision_pins(text)
    actual = {'probe_report_sha256': sha(read(PROBE_REPORT)), 'probe_elf_sha256': sha(read(PROBE_ELF, ELF_LIMIT)),
              'deciding_source_sha256': SOURCE_DIGESTS['si_guest.c']}
    for name in probe_si.PIN_NAMES:
        require(pins[name] == actual[name], 'si gate decision pin mismatch: ' + name)
    return actual


def make_report(sources, elf=None, obj=None, diagnostic=None):
    """A probe_si-shaped report (same key set) for this recipe; elf or a compile-only object."""
    if elf is not None:
        info = probe_si.parse_elf(elf)
        require(info['type'] == 2, 'si malformed elf')
        product = {'name': PRODUCT_NAME, 'size': len(elf), 'sha256': sha(elf), 'entry': info['entry'],
                   'segments': info['segments']}
        report = probe_si.make_report(sources, product, probe_si.loader_compatible(info['segments']),
                                      probe_si.analyze(info['words']), info['undefined'], None, True)
    else:
        info = probe_si.parse_elf(obj)
        require(info['type'] == 1, 'si malformed object')
        report = probe_si.make_report(sources, None, None, probe_si.analyze(info['words']),
                                      info['undefined'], diagnostic, False)
    report['argv'] = list(FLAGS)
    return report


# --- the producer -----------------------------------------------------------------------------

def archive_bytes(archive):
    archive = Path(archive)
    require(archive.is_file() and archive.stat().st_size == TOOLCHAIN['archive_size'], 'si archive size')
    data = read(archive, TOOLCHAIN['archive_size'])
    require(sha(data) == ARCHIVE_SHA, 'si archive digest')
    return data


def compile_guest(archive):
    """Authenticate the archive, compile the three sources once and return (elf, object, diagnostic).

    The product is None when the link fails; the compile-only object is then returned so the gate can still
    report the forms and the undefined symbols. A failure of the compile itself raises.
    """
    data = archive_bytes(archive)
    with tempfile.TemporaryDirectory(prefix='gamecubicle-si-producer-') as name:
        work = Path(name)
        tool = work / 'tool'
        tool.mkdir()
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:xz') as source:
            members = source.getmembers()
            require(len(members) <= 25000 and
                    sum(member.size for member in members) <= 600 * 1024 * 1024,
                    'si archive resource limit')
            for member in members:
                path = Path(member.name)
                require(not path.is_absolute() and '..' not in path.parts and
                        (member.isfile() or member.isdir()), 'si unsafe archive member')
            source.extractall(tool, members=members, filter='data')
        zig = tool / ('zig-%s-%s' % (TOOLCHAIN['host'], TOOLCHAIN['release'])) / 'zig'
        require(zig.is_file() and not zig.is_symlink() and
                sha(read(zig, 400 * 1024 * 1024)) == COMPILER_SHA, 'si compiler identity')
        (work / 'home').mkdir()
        (work / 'tmp').mkdir()
        env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'HOME': str(work / 'home'),
               'TMPDIR': str(work / 'tmp'), 'ZIG_GLOBAL_CACHE_DIR': str(work / 'global'),
               'ZIG_LOCAL_CACHE_DIR': str(work / 'local')}
        code, text = run_tool([zig, 'version'], work, env, 30)
        require(code == 0 and text.strip() == TOOLCHAIN['release'], 'si compiler version')
        build = work / 'build'
        build.mkdir()
        for source_name in SOURCE_NAMES:
            shutil.copy2(FIXTURE / source_name, build / source_name)
        private = probe_si.private_directories(work, build, FIXTURE)
        code, text = run_tool([zig] + FLAGS, build, env)
        if code == 0:
            return read(build / PRODUCT_NAME, ELF_LIMIT), None, None
        diagnostic = probe_si.first_error_line(text, private)
        code, text = run_tool([zig] + probe_si.object_argv(), build, env)
        require(code == 0, 'si compile failed: ' + probe_si.first_error_line(text, private))
        return None, read(build / 'si_guest.o', ELF_LIMIT), diagnostic


def compiled_report(archive):
    check_sources()
    elf, obj, diagnostic = compile_guest(archive)
    report = make_report(source_digests(), elf, obj, diagnostic)
    return report, elf


def probe_summary(report, passed, failed):
    return {'gate': 'pass' if passed else 'over-gate', 'failed': failed,
            'elf_linked': report['elf_linked'], 'loader_compatible': report['loader_compatible'],
            'new_forms': report['new_forms'], 'new_form_count': report['new_form_count'],
            'new_form_count_semantic': report['new_form_count_semantic'],
            'undefined_symbols': report['undefined_symbols'], 'cut_verdict': report['cut_verdict'],
            'product': report['product'] and {key: report['product'][key]
                                              for key in ('size', 'sha256')},
            'report_sha256': sha(probe_si.canonical(report))}


def probe(archive, build):
    """Compile once, record the report under the build directory, apply the gate."""
    report, _ = compiled_report(archive)
    passed, failed = gate(report)
    build.mkdir(parents=True, exist_ok=True)
    (build / 'si-probe.json').write_bytes(probe_si.canonical(report))
    summary = probe_summary(report, passed, failed)
    if passed:
        print('SI_PROBE_PASS ' + json.dumps(summary, sort_keys=True))
        return 0
    print('SI_PROBE_OVER_GATE ' + json.dumps(summary, sort_keys=True))
    return 3


# --- admission, offline verification and generation -----------------------------------------------

UNSET = object()


def admission_path(fixture, create=False):
    """fixtures/si/admission.json (the stage marker) if it exists, else the draft name; both is refused."""
    marker = fixture / 'admission.json'
    draft = fixture / 'admission.draft.json'
    require(not (marker.exists() and draft.exists()), 'si both admission names present')
    if marker.exists():
        return marker
    if draft.exists() or create:
        return draft
    raise ValueError('si admission missing')


def oracle_shape(oracle):
    """Refuse, with a reason, an oracle that lacks or mistypes a key the product check subscripts directly."""
    require(type(oracle) is dict, 'si oracle shape')
    for key in ('entry', 'arm_word'):
        require(type(oracle.get(key)) is int, 'si oracle shape: ' + key)
    for key in ('palette_words', 'row_offsets'):
        require(type(oracle.get(key)) is list, 'si oracle shape: ' + key)
    require(type(oracle.get('ancestry')) is str and ANCESTRY_MARK in oracle['ancestry'], 'si oracle ancestry')


def words_of(values, count, label):
    require(len(values) == count and all(type(word) is int and 0 <= word < 2 ** 32 for word in values),
            'si oracle %s' % label)
    return b''.join(struct.pack('>I', word) for word in values)


def check_product(oracle, product):
    """Tie the compiled bytes to the literal oracle: entry, the three load segments and the 65 input words."""
    oracle_shape(oracle)
    info = probe_si.parse_elf(product)
    require(info['type'] == 2 and info['entry'] == oracle['entry'], 'si product entry')
    palette = words_of(oracle['palette_words'], 32, 'palette')
    offsets = words_of(oracle['row_offsets'], 32, 'row offsets')
    command = words_of([oracle['arm_word']], 1, 'command word')
    wanted = {oracle['entry']: (5, False), INPUT_ADDRESS: (6, 4 * INPUT_WORDS), MAILBOX_ADDRESS: (6, MAILBOX_BYTES)}
    segments = {segment[2]: segment for segment in info['segments']}
    require(len(info['segments']) == 3 and set(segments) == set(wanted), 'si segment map')
    for address, (flags, size) in wanted.items():
        kind, offset, vaddr, paddr, filesz, memsz, segment_flags, _ = segments[address]
        require(kind == 1 and vaddr == paddr and segment_flags == flags, 'si segment attributes')
        if size is False:
            require(filesz == memsz > 0 and offset + filesz <= len(product), 'si text segment')
        elif address == INPUT_ADDRESS:
            require(filesz == memsz == size and offset + size <= len(product), 'si input segment')
            data = product[offset:offset + size]
            require(data[:128] == palette, 'si palette bytes differ from the oracle')
            require(data[128:256] == offsets, 'si row offsets differ from the oracle')
            require(data[256:] == command, 'si command word differs from the oracle')
        else:
            require(filesz == 0 and memsz == size, 'si loader-cleared segment size')
    return info


def expected_admission(fixture, product):
    sources = check_sources(fixture)
    recipe_bytes = read(fixture / 'recipe.json')
    oracle_bytes = read(fixture / 'oracle.json')
    require(equal(strict(recipe_bytes.decode()), RECIPE), 'si recipe contract')
    info = check_product(strict(oracle_bytes.decode()), product)
    report = make_report(sources, elf=product)
    passed, failed = gate(report)
    require(passed, 'si implemented-form gate: ' + ','.join(failed))
    probe_elf = read(PROBE_ELF, ELF_LIMIT)
    return {
        'schema': 1,
        'profile': 'homebrew-si-1',
        'source_sha256': sources,
        'recipe_sha256': sha(recipe_bytes),
        'oracle_sha256': sha(oracle_bytes),
        'toolchain': TOOLCHAIN,
        'recipe': RECIPE,
        'rights': RIGHTS,
        'implemented_forms': {'source': 'fixtures/si-probe/probe-report.json',
                              'sha256': sha(read(PROBE_REPORT)), 'new_forms': sorted(implemented_forms())},
        'probe': {'report_sha256': sha(read(PROBE_REPORT)), 'elf_sha256': sha(probe_elf),
                  'deciding_source_sha256': SOURCE_DIGESTS['si_guest.c']},
        'gate': {'verdict': 'pass', 'rule': GATE_RULE, 'new_forms': report['new_forms'],
                 'new_form_count': report['new_form_count'],
                 'new_form_count_semantic': report['new_form_count_semantic']},
        'product': {'name': 'fixture.elf', 'size': len(product), 'sha256': sha(product),
                    'entry': info['entry'], 'segments': info['segments'],
                    'equals_probe_elf': product == probe_elf},
    }


def validate(fixture=None, pinned=UNSET, decision=None):
    """Strict offline validation of the admission against recomputed digests; returns the product."""
    fixture = FIXTURE if fixture is None else fixture
    pinned = PRODUCT_SHA if pinned is UNSET else pinned
    require(pinned is not None, 'si product digest is not admitted')
    check_sources(fixture)
    check_decision(decision)
    path = admission_path(fixture)
    product = read(fixture / 'fixture.elf', ELF_LIMIT)
    require(sha(product) == pinned, 'si product digest')
    require(equal(strict(read(path).decode()), expected_admission(fixture, product)), 'si admission mismatch')
    return product


def generated(build):
    return build / 'generated/si.elf', build / 'generated/si_fixture.h'


def header(data):
    values = ','.join('0x%02x' % byte for byte in data)
    return ('/* Exact admitted compiler bytes; no guest compilation is performed here. */\n'
            'static const unsigned char si_fixture[] = {' + values + '};\n').encode()


def generation(build, create=False, fixture=None):
    paths = generated(build)
    data = validate(fixture)
    for path, contents in zip(paths, (data, header(data))):
        if create:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        else:
            require(read(path, 64 * 1024) == contents, 'si generated output mismatch: ' + path.name)


def enrolled(build):
    cache = build / 'CMakeCache.txt'
    commands = build / 'compile_commands.json'
    if not cache.exists():
        require(not commands.exists(), 'si compile command inventory without CMake cache')
        return False
    require(commands.is_file(), 'si compile command inventory missing')
    rows = strict(read(commands, 16 * 1024 * 1024).decode())
    require(type(rows) is list and all(type(row) is dict and type(row.get('file')) is str
                                       for row in rows), 'si compile command inventory')
    return any(Path(row['file']).name == 'si_guest_api.c' for row in rows)


def prepare(build):
    """Create the generated outputs of a new build, or validate the ones already present."""
    present = [path.exists() for path in generated(build)]
    require(all(present) or not any(present), 'si partial generated outputs')
    generation(build, create=not any(present))


def admit(archive):
    """Compile once, apply the gate (nothing is written on a failure), write the product and admission."""
    report, elf = compiled_report(archive)
    passed, failed = gate(report)
    summary = probe_summary(report, passed, failed)
    if not passed:
        print('SI_PROBE_OVER_GATE ' + json.dumps(summary, sort_keys=True))
        return 3
    require(elf is not None, 'si admission needs a linked product')
    admission = expected_admission(FIXTURE, elf)
    target = admission_path(FIXTURE, create=True)
    (FIXTURE / 'fixture.elf').write_bytes(elf)
    target.write_text(json.dumps(admission, indent=2) + '\n')
    print('SI_ADMIT_PASS ' + json.dumps({'admission': target.name, 'product_sha256': sha(elf), 'size': len(elf),
                                         'new_form_count': report['new_form_count'],
                                         'new_form_count_semantic': report['new_form_count_semantic']},
                                        sort_keys=True))
    return 0


def rebuild(archive):
    """Explicit isolated replay: compile the admitted inputs again and compare byte for byte."""
    product = validate()
    started = time.perf_counter()
    elf, _, _ = compile_guest(archive)
    require(elf is not None and elf == product, 'si rebuild byte mismatch')
    return {'status': 'passed', 'archive_sha256': ARCHIVE_SHA, 'product_sha256': PRODUCT_SHA,
            'seconds': time.perf_counter() - started, 'guest_producer_invocations': 1}


def require_archive(archive):
    require(archive is not None, 'si explicit archive required')
    return Path(archive).resolve()


def offline(build, mode):
    """The offline operation: validate the admission and write or compare the generated outputs."""
    receipt = build / 'si-proof.json'
    if mode == 'check':
        receipt.unlink(missing_ok=True)
    validate()
    paths = generated(build)
    present = [path.exists() for path in paths]
    if mode == 'prepare':
        prepare(build)
        checked = True
    elif mode == 'generate':
        generation(build, create=True)
        checked = True
    elif mode == 'generate-outputs':
        require(all(present), 'si generated outputs missing')
        generation(build)
        checked = True
    else:
        require(all(present) or not any(present), 'si partial generated outputs')
        if any(present):
            generation(build)
        checked = all(present)
    result = {'status': 'passed', 'mode': mode, 'product_sha256': PRODUCT_SHA,
              'guest_producer_invocations': 0, 'generated_outputs_checked': checked,
              'si_enrolled': enrolled(build) if mode in ('check', 'generate-outputs') else None}
    if mode == 'check':
        build.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps(result, indent=2) + '\n')
    return result


# --- offline self-test ---------------------------------------------------------------------------

class SelfTestFailure(Exception):
    pass


def self_test():
    """Offline refusal controls on temporary copies: each planted drift must be refused for its own reason."""
    validate()
    cases = 0
    real = (FIXTURE / 'fixture.elf').read_bytes()
    info = probe_si.parse_elf(real)
    segments = {segment[2]: segment for segment in info['segments']}
    with tempfile.TemporaryDirectory(prefix='gamecubicle-si-selftest-') as name:
        base = Path(name)

        def fresh(label):
            target = base / label
            shutil.copytree(FIXTURE, target)
            return target

        def refused(label, mutate, reason, **options):
            nonlocal cases
            target = fresh(label)
            mutate(target)
            try:
                validate(target, **options)
            except ValueError as error:
                if reason not in str(error):
                    raise SelfTestFailure('%s: wanted %r got %r' % (label, reason, str(error))) from None
            except Exception as error:
                # A refusal is a ValueError. Any other exception is the validator crashing on its input, which
                # would reach a user as a traceback without the SI_PROOF_FAIL marker: a failed control.
                raise SelfTestFailure('%s: validator crashed with %s instead of refusing: %s'
                                      % (label, type(error).__name__, error)) from None
            else:
                raise SelfTestFailure(label + ': planted drift was accepted')
            cases += 1

        def flip_byte(path, offset):
            data = bytearray(path.read_bytes())
            data[offset] ^= 1
            path.write_bytes(bytes(data))

        def admission_file(target):
            return admission_path(target)

        def edit_admission(change):
            def mutate(target):
                path = admission_file(target)
                admission = strict(path.read_text())
                change(admission)
                path.write_text(json.dumps(admission, indent=2) + '\n')
            return mutate

        def edit_oracle(change):
            def mutate(target):
                oracle = strict((target / 'oracle.json').read_text())
                change(oracle)
                (target / 'oracle.json').write_text(json.dumps(oracle, indent=2) + '\n')
            return mutate

        def edit_product(change):
            """Mutate the product and return its new digest through the pinned override."""
            def mutate(target):
                data = bytearray((target / 'fixture.elf').read_bytes())
                change(data)
                (target / 'fixture.elf').write_bytes(bytes(data))
            return mutate

        def repinned(label, change, reason):
            nonlocal cases
            target = fresh(label)
            edit_product(change)(target)
            pinned = sha((target / 'fixture.elf').read_bytes())
            try:
                validate(target, pinned=pinned)
            except ValueError as error:
                if reason not in str(error):
                    raise SelfTestFailure('%s: wanted %r got %r' % (label, reason, str(error))) from None
            except Exception as error:
                raise SelfTestFailure('%s: validator crashed with %s: %s' % (label, type(error).__name__, error)) from None
            else:
                raise SelfTestFailure(label + ': planted product drift was accepted')
            cases += 1

        def phdr(address):
            """Offset of the program header of the segment loaded at address."""
            header_offset = struct.unpack_from('>I', real, 28)[0]
            for index, segment in enumerate(info['segments']):
                if segment[2] == address:
                    return header_offset + 32 * index
            raise SelfTestFailure('self-test: segment not found')

        def put32(data, offset, value):
            struct.pack_into('>I', data, offset, value)

        # Sources, startup, linker and the pins.
        refused('source_byte', lambda t: flip_byte(t / 'si_guest.c', 2000), 'si source digest')
        refused('startup_byte', lambda t: flip_byte(t / 'start.s', 5), 'si source digest')
        refused('linker_byte', lambda t: flip_byte(t / 'link.ld', 40), 'si source digest')
        refused('source_compile1_header', lambda t: (t / 'si_guest.c').write_bytes(
            (t / 'si_guest.c').read_bytes().replace(b'port_stop(PORT0);', b'port_stop(PORT3);', 1)),
            'si source digest')
        # Recipe.
        refused('recipe_flag', lambda t: (t / 'recipe.json').write_text(
            (t / 'recipe.json').read_text().replace('"-O2"', '"-O1"')), 'si recipe contract')
        refused('recipe_output_name', lambda t: (t / 'recipe.json').write_text(
            (t / 'recipe.json').read_text().replace('"si.elf"', '"x.elf"')), 'si recipe contract')
        refused('recipe_argv_string', (lambda t: (t / 'recipe.json').write_text(
            json.dumps({**strict((t / 'recipe.json').read_text()), 'argv': 'cc -o si.elf'}) + '\n')),
            'si recipe contract')
        # Oracle.
        refused('oracle_palette_word', edit_oracle(lambda o: o['palette_words'].__setitem__(
            0, o['palette_words'][0] ^ 1)), 'si palette bytes differ from the oracle')
        refused('oracle_row_offset', edit_oracle(lambda o: o['row_offsets'].__setitem__(3, 7)),
                'si row offsets differ from the oracle')
        refused('oracle_arm_word', edit_oracle(lambda o: o.update(arm_word=o['arm_word'] ^ 1)),
                'si command word differs from the oracle')
        refused('oracle_entry', edit_oracle(lambda o: o.update(entry=o['entry'] + 4)), 'si product entry')
        refused('oracle_tape_value', lambda t: (t / 'oracle.json').write_text(
            (t / 'oracle.json').read_text().replace('"frames": 8', '"frames": 9', 1)), 'si admission mismatch')
        refused('oracle_missing_key', edit_oracle(lambda o: o.pop('entry')), 'si oracle shape')
        refused('oracle_mistyped_value', edit_oracle(lambda o: o.update(row_offsets=7)), 'si oracle shape')
        refused('oracle_not_object', lambda t: (t / 'oracle.json').write_text('[]\n'), 'si oracle shape')
        refused('oracle_deep_nesting', lambda t: (t / 'oracle.json').write_text('[' * 500000 + ']' * 500000),
                'si JSON nesting')     # 1,000,000 bytes: inside the 1 MiB text limit, past the parser depth
        refused('oracle_ancestry', edit_oracle(lambda o: o.update(ancestry='measured from a guest run')),
                'si oracle ancestry')
        refused('oracle_short_palette', edit_oracle(lambda o: o['palette_words'].pop()), 'si oracle palette')
        # The product.
        refused('product_byte', edit_product(lambda d: d.__setitem__(segments[0x80003100][1] + 4,
                                                                      d[segments[0x80003100][1] + 4] ^ 1)),
                'si product digest')
        repinned('product_input_word', lambda d: d.__setitem__(segments[INPUT_ADDRESS][1] + 9,
                                                                d[segments[INPUT_ADDRESS][1] + 9] ^ 1),
                 'si palette bytes differ from the oracle')
        repinned('product_command_word', lambda d: d.__setitem__(segments[INPUT_ADDRESS][1] + 259,
                                                                  d[segments[INPUT_ADDRESS][1] + 259] ^ 1),
                 'si command word differs from the oracle')
        repinned('product_segment_flags', lambda d: put32(d, phdr(INPUT_ADDRESS) + 24, 5), 'si segment attributes')
        repinned('product_mailbox_size', lambda d: put32(d, phdr(MAILBOX_ADDRESS) + 20, MAILBOX_BYTES + 4),
                 'si loader-cleared segment size')
        repinned('product_mailbox_address', lambda d: (put32(d, phdr(MAILBOX_ADDRESS) + 8, 0x80009000),
                                                        put32(d, phdr(MAILBOX_ADDRESS) + 12, 0x80009000)),
                 'si segment map')
        # The admission.
        refused('extra_key', edit_admission(lambda a: a.update(extra=1)), 'si admission mismatch')
        refused('missing_key', edit_admission(lambda a: a.pop('gate')), 'si admission mismatch')
        refused('changed_size', edit_admission(lambda a: a['product'].update(size=a['product']['size'] + 1)),
                'si admission mismatch')
        refused('changed_profile', edit_admission(lambda a: a.update(profile='homebrew-vi-1')),
                'si admission mismatch')
        refused('probe_report_digest', edit_admission(lambda a: a['probe'].update(report_sha256='0' * 64)),
                'si admission mismatch')
        refused('probe_deciding_source', edit_admission(
            lambda a: a['probe'].update(deciding_source_sha256='1' * 64)), 'si admission mismatch')
        refused('oracle_digest_key', edit_admission(lambda a: a.update(oracle_sha256='2' * 64)),
                'si admission mismatch')
        refused('both_admission_names', lambda t: shutil.copy2(
            admission_file(t), t / ('admission.json' if admission_file(t).name != 'admission.json'
                                    else 'admission.draft.json')), 'si both admission names present')
        refused('admission_missing', lambda t: admission_file(t).unlink(), 'si admission missing')
        refused('unset_pin', lambda t: None, 'si product digest is not admitted', pinned=None)
        # The amended SEAM-02 pins in the gate decision.
        text = read(GATE_DECISION).decode('utf-8', 'replace')
        for pin in ('deciding_source_sha256', 'probe_elf_sha256', 'probe_report_sha256'):
            drifted = re.sub(r'^(%s: )[0-9a-f]{64}$' % pin, lambda m: m[1] + 'f' * 64, text, count=1, flags=re.M)
            refused('decision_' + pin, lambda t: None, 'si gate decision pin mismatch: ' + pin, decision=drifted)
        initial = re.sub(r'^(deciding_source_sha256: )[0-9a-f]{64}$',
                         lambda m: m[1] + re.search(r'^initial_source_sha256: ([0-9a-f]{64})$', text, re.M)[1],
                         text, count=1, flags=re.M)
        refused('decision_compile1_source', lambda t: None, 'si gate decision pin mismatch: deciding_source_sha256',
                decision=initial)

        # Synthetic products through the implemented-form gate.
        words = list(info['words'])
        synthetic = (
            ('form_outside_set', words + [42 << 26], 'new_forms_outside_implemented_set'),            # lha
            ('fourth_new_form', words + [(31 << 26) | (343 << 1)], 'new_forms_outside_implemented_set'),  # lhax
            ('fpu_word', words + [48 << 26], 'fpu_opcodes'),                                           # lfs
            ('unclassified_word', words + [0x7C000000 | (999 << 1)], 'unclassified'),
        )
        for label, program, reason in synthetic:
            elf = probe_si.build_elf(2, program)
            report = make_report(source_digests(), elf=elf)
            passed, failed = gate(report)
            if passed or not any(reason in item for item in failed):
                raise SelfTestFailure(label + ': synthetic product was not refused by the gate')
            cases += 1
        undefined = make_report(source_digests(), elf=probe_si.build_elf(2, words, symbols=(('missing_helper', False),)))
        passed, failed = gate(undefined)
        if passed or 'undefined_symbols' not in failed:
            raise SelfTestFailure('undefined_symbol: synthetic product was not refused by the gate')
        cases += 1

        report = make_report(source_digests(), elf=real)
        passed, failed = gate(report)
        if not passed:
            raise SelfTestFailure('the admitted product no longer passes the gate: ' + ','.join(failed))
        for label, field, value in (('over_total', 'new_form_count', 7),
                                    ('over_semantic', 'new_form_count_semantic', 6)):
            over = dict(report)
            over[field] = value
            passed, failed = gate(over)
            if passed or field not in failed:
                raise SelfTestFailure(label + ': over-count analysis was not refused')
            cases += 1
        passed, failed = gate(report, frozenset(sorted(IMPLEMENTED_FORMS)[:2]))
        if passed or not any(item.startswith('new_forms_outside_implemented_set') for item in failed):
            raise SelfTestFailure('unimplemented_form: a form outside the implemented set was accepted')
        cases += 1

        # Generated outputs.
        for label, change in (('header_byte', lambda path: flip_byte(path, 60)),
                              ('product_copy_byte', lambda path: flip_byte(path, 7))):
            target = base / label
            generation(target, create=True)
            elf_path, header_path = generated(target)
            change(header_path if label == 'header_byte' else elf_path)
            try:
                generation(target)
            except ValueError as error:
                if 'si generated output mismatch' not in str(error):
                    raise SelfTestFailure(label + ': wrong refusal ' + str(error)) from None
            else:
                raise SelfTestFailure(label + ': generated drift was accepted')
            cases += 1
        partial = base / 'partial'
        generation(partial, create=True)
        generated(partial)[0].unlink()
        for label, action in (('partial_check', lambda: offline(partial, 'check')),
                              ('partial_prepare', lambda: offline(partial, 'prepare'))):
            try:
                action()
            except ValueError as error:
                if 'si partial generated outputs' not in str(error):
                    raise SelfTestFailure(label + ': wrong refusal ' + str(error)) from None
            else:
                raise SelfTestFailure(label + ': partial generated outputs were accepted')
            cases += 1
        try:
            offline(base / 'absent', 'generate-outputs')
        except ValueError as error:
            if 'si generated outputs missing' not in str(error):
                raise SelfTestFailure('generate-outputs without outputs: wrong refusal ' + str(error)) from None
        else:
            raise SelfTestFailure('generate-outputs without outputs created or accepted them')
        if generated(base / 'absent')[0].exists():
            raise SelfTestFailure('generate-outputs created an output')
        cases += 1

        # Generation inside a configured build directory needs no compile command inventory (an ordinary developer
        # build); only --check reads the inventory.
        configured = base / 'configured'
        configured.mkdir()
        (configured / 'CMakeCache.txt').write_text('')
        result = offline(configured, 'generate')
        if result['si_enrolled'] is not None or not result['generated_outputs_checked']:
            raise SelfTestFailure('generation in a configured build did not pass')
        try:
            offline(configured, 'check')
        except ValueError as error:
            if 'si compile command inventory missing' not in str(error):
                raise SelfTestFailure('check without an inventory: wrong refusal ' + str(error)) from None
        else:
            raise SelfTestFailure('check without a compile command inventory was accepted')
        cases += 2

        # The producer archive: explicit, sized and pinned (no producer is ever invoked here).
        for label, action, reason in (
                ('archive_not_given', lambda: require_archive(None), 'si explicit archive required'),
                ('archive_missing', lambda: archive_bytes(base / 'no-such-archive'), 'si archive size')):
            try:
                action()
            except ValueError as error:
                if reason not in str(error):
                    raise SelfTestFailure('%s: wanted %r got %r' % (label, reason, str(error))) from None
            else:
                raise SelfTestFailure(label + ': accepted')
            cases += 1
        wrong = base / 'wrong-archive'
        wrong.write_bytes(b'not the pinned toolchain')
        try:
            archive_bytes(wrong)
        except ValueError as error:
            if 'si archive size' not in str(error):
                raise SelfTestFailure('archive wrong size: ' + str(error)) from None
        else:
            raise SelfTestFailure('archive of the wrong size was accepted')
        cases += 1
        with wrong.open('r+b') as stream:
            stream.truncate(TOOLCHAIN['archive_size'])
        try:
            archive_bytes(wrong)
        except ValueError as error:
            if 'si archive digest' not in str(error):
                raise SelfTestFailure('archive wrong digest: ' + str(error)) from None
        else:
            raise SelfTestFailure('archive with an unpinned digest was accepted')
        cases += 1
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, default=ROOT / 'build')
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ('probe', 'admit', 'rebuild', 'check', 'prepare', 'generate', 'generate-outputs', 'self-test'):
        modes.add_argument('--' + mode, action='store_true')
    parser.add_argument('--archive', type=Path)
    args = parser.parse_args()
    build = args.build_dir.resolve()
    if args.probe or args.admit or args.rebuild:
        archive = require_archive(args.archive)
        if args.probe:
            return probe(archive, build)
        if args.admit:
            return admit(archive)
        receipt = build / 'si-rebuild-proof.json'
        receipt.unlink(missing_ok=True)
        result = rebuild(archive)
        build.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps(result, indent=2) + '\n')
        print('SI_REBUILD_PROOF_PASS ' + json.dumps(result, sort_keys=True))
        return 0
    if args.self_test:
        print('SI_BUILD_SELFTEST_PASS cases=%d' % self_test())
        return 0
    mode = next(name for name in ('check', 'prepare', 'generate', 'generate-outputs') if getattr(
        args, name.replace('-', '_')))
    print('SI_PROOF_PASS ' + json.dumps(offline(build, mode), sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError,
            struct.error, json.JSONDecodeError, SelfTestFailure) as error:
        print('SI_PROOF_FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
