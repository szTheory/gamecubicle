#!/usr/bin/env python3
"""Probe, admit and verify the original compiled VI guest (fixtures/vi).

Offline operations (--check, --generate, --self-test) never invoke the guest producer. The
operations that compile (--probe, --admit, --rebuild) take an explicit archive from the caller,
authenticate it, compile only the three admitted sources in an isolated temporary directory and
never run as part of the canonical gate.

  build_vi.py --probe   --archive A   compile once, write <build>/vi-probe.json, apply the gate
  build_vi.py --admit   --archive A   compile once, apply the gate, write the product and admission
  build_vi.py --rebuild --archive A   isolated replay compared byte for byte with the product
  build_vi.py --check                 offline verification of the admission and the product
  build_vi.py --generate              write generated/vi.elf and generated/vi_fixture.h
  build_vi.py --self-test             offline refusal controls on temporary copies

Exit codes: 0 pass; 1 tool, input or producer failure (VI_PROOF_FAIL: <reason> on stderr); 3 gate
failure of a successful compile (VI_PROBE_OVER_GATE <json>). The gate is the implemented-form gate of
the phase: every new form of the compiled guest must already be in the implemented set recorded by
fixtures/vi-probe/probe-report.json, within the frozen counting rule and cut of tools/probe_vi.py.
"""
import argparse
import hashlib
import io
import json
import os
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


class _ProbeVi:
    """tools/probe_vi.py (read-only: the frozen Phase 13 counting rule, analysis and ELF parsing), loaded on first
    use. It imports the producer tool and its network modules, which every importer of this module would otherwise
    pay for in every process, including the package-staleness probes that never reach an analysis."""

    def __getattr__(self, name):
        import probe_vi as module
        globals()['probe_vi'] = module
        return getattr(module, name)


probe_vi = _ProbeVi()

ROOT = build_surface.ROOT
FIXTURE = ROOT / 'fixtures/vi'
PROBE_REPORT = ROOT / 'fixtures/vi-probe/probe-report.json'
SOURCE_NAMES = ('vi_guest.c', 'start.s', 'link.ld')
PRODUCT_NAME = 'vi.elf'
PRODUCT_SHA = '9ba84ed82410217629c6e373bffc56f66d301d764b049f8b7ec0e9339f930bfe'  # the admitted product; None refuses --check
ARCHIVE_SHA = build_surface.ARCHIVE_SHA
COMPILER_SHA = build_surface.COMPILER_SHA
TOOLCHAIN = build_surface.TOOLCHAIN
BUILD_TIMEOUT = 120
ELF_LIMIT = 1024 * 1024
TEXT_LIMIT = 1024 * 1024


def _flags():
    flags = list(build_surface.FLAGS)
    if flags[-4:] != ['-o', 'surface.elf', 'start.s', 'surface.c']:
        raise ValueError('vi pinned argv shape')
    return flags[:-4] + ['-o', PRODUCT_NAME, 'start.s', 'vi_guest.c']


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
    'startup_linker': 'Original project-authored startup and linker script; no SDK, CRT or third-party homebrew library.',
    'producer': ('Official Zig 0.17.1 development tool only; Zig MIT and bundled '
                 'LLVM/Clang/LLD Apache-2.0 WITH LLVM-exception; no tool redistribution.'),
    'producer_authentication': TOOLCHAIN['authentication'],
    'linked_inputs': 'Only start.s and vi_guest.c; no runtime, libraries, external assets or undefined symbols.',
    'generated_output': 'Exact compiler output admitted for local checks; not a license or redistribution grant.',
    'oracle': 'Literal independent band specification; not generated from emulator execution or compiler output.',
    'assets': 'No external assets are linked or embedded.',
    'redistribution': 'No project license, publication or redistribution permission is selected.',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def strict(text):
    require(len(text) <= TEXT_LIMIT, 'vi JSON size')

    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'vi duplicate JSON key')
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('vi nonfinite JSON')

    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)
    except RecursionError:
        raise ValueError('vi JSON nesting') from None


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
    require(len(data) <= limit, 'vi excessive file: ' + Path(path).name)
    return data


def run_tool(argv, cwd, env, timeout=BUILD_TIMEOUT):
    """Bounded subprocess run returning (exit code, text); never raises on a nonzero exit."""
    with tempfile.TemporaryFile() as output:
        result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT, timeout=timeout)
        output.seek(0)
        text = output.read(65537)
    require(len(text) <= 65536, 'vi producer excessive output')
    return result.returncode, text.decode(errors='replace')


# --- the implemented-form gate ----------------------------------------------------------------

def implemented_forms():
    """The twelve forms the interpreter implements for the guest, read from the Phase 13 report."""
    report = strict(read(PROBE_REPORT).decode('ascii'))
    require(type(report) is dict and type(report.get('new_forms')) is list, 'vi implemented-set source')
    forms = report['new_forms']
    require(all(type(item) is str for item in forms) and len(set(forms)) == len(forms) == 12,
            'vi implemented-set shape')
    return frozenset(forms)


def gate(report, implemented=None):
    """Return (passed, failed reasons) for one probe-style report; pure over the report."""
    implemented = implemented_forms() if implemented is None else implemented
    failed = []
    outside = sorted(set(report['new_forms']) - set(implemented))
    if outside:
        failed.append('new_forms_outside_implemented_set:' + ','.join(outside))
    if report['new_form_count_semantic'] > probe_vi.CUT_SEMANTIC_MAX:
        failed.append('new_form_count_semantic')
    if report['new_form_count'] > probe_vi.CUT_TOTAL_MAX:
        failed.append('new_form_count')
    for field in ('fpu_opcodes', 'undefined_symbols', 'unclassified', 'time_base_words'):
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


def make_report(sources, elf=None, obj=None, diagnostic=None):
    """A probe_vi-shaped report (same key set) for this recipe; elf or a compile-only object."""
    if elf is not None:
        info = probe_vi.parse_elf(elf)
        require(info['type'] == 2, 'vi malformed elf')
        product = {'name': PRODUCT_NAME, 'size': len(elf), 'sha256': sha(elf), 'entry': info['entry'],
                   'segments': info['segments']}
        report = probe_vi.make_report(sources, product, probe_vi.loader_compatible(info['segments']),
                                      probe_vi.analyze(info['words']), info['undefined'], None, True)
    else:
        info = probe_vi.parse_elf(obj)
        require(info['type'] == 1, 'vi malformed object')
        report = probe_vi.make_report(sources, None, None, probe_vi.analyze(info['words']),
                                      info['undefined'], diagnostic, False)
    report['argv'] = list(FLAGS)
    return report


# --- the producer -----------------------------------------------------------------------------

def compile_guest(archive):
    """Authenticate the archive, compile the three sources once and return (elf, object, diagnostic).

    The product is None when the link fails; the compile-only object is then returned so the gate
    can still report the forms and the undefined symbols. A failure of the compile itself raises.
    """
    archive = Path(archive)
    require(archive.is_file() and archive.stat().st_size == TOOLCHAIN['archive_size'], 'vi archive size')
    data = read(archive, TOOLCHAIN['archive_size'])
    require(sha(data) == ARCHIVE_SHA, 'vi archive digest')
    with tempfile.TemporaryDirectory(prefix='gamecubicle-vi-producer-') as name:
        work = Path(name)
        tool = work / 'tool'
        tool.mkdir()
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:xz') as source:
            members = source.getmembers()
            require(len(members) <= 25000 and
                    sum(member.size for member in members) <= 600 * 1024 * 1024,
                    'vi archive resource limit')
            for member in members:
                path = Path(member.name)
                require(not path.is_absolute() and '..' not in path.parts and
                        (member.isfile() or member.isdir()), 'vi unsafe archive member')
            source.extractall(tool, members=members, filter='data')
        zig = tool / ('zig-%s-%s' % (TOOLCHAIN['host'], TOOLCHAIN['release'])) / 'zig'
        require(zig.is_file() and not zig.is_symlink() and
                sha(read(zig, 400 * 1024 * 1024)) == COMPILER_SHA, 'vi compiler identity')
        (work / 'home').mkdir()
        (work / 'tmp').mkdir()
        env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'HOME': str(work / 'home'),
               'TMPDIR': str(work / 'tmp'), 'ZIG_GLOBAL_CACHE_DIR': str(work / 'global'),
               'ZIG_LOCAL_CACHE_DIR': str(work / 'local')}
        code, text = run_tool([zig, 'version'], work, env, 30)
        require(code == 0 and text.strip() == TOOLCHAIN['release'], 'vi compiler version')
        build = work / 'build'
        build.mkdir()
        for source_name in SOURCE_NAMES:
            shutil.copy2(FIXTURE / source_name, build / source_name)
        private = probe_vi.private_directories(work, build, FIXTURE)
        code, text = run_tool([zig] + FLAGS, build, env)
        if code == 0:
            return read(build / PRODUCT_NAME, ELF_LIMIT), None, None
        diagnostic = probe_vi.first_error_line(text, private)
        code, text = run_tool([zig] + probe_vi.object_argv(), build, env)
        require(code == 0, 'vi compile failed: ' + probe_vi.first_error_line(text, private))
        return None, read(build / 'vi_guest.o', ELF_LIMIT), diagnostic


def compiled_report(archive):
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
            'report_sha256': sha(probe_vi.canonical(report))}


def probe(archive, build):
    """Compile once, record the report under the build directory, apply the gate."""
    report, _ = compiled_report(archive)
    passed, failed = gate(report)
    build.mkdir(parents=True, exist_ok=True)
    (build / 'vi-probe.json').write_bytes(probe_vi.canonical(report))
    summary = probe_summary(report, passed, failed)
    if passed:
        print('VI_PROBE_PASS ' + json.dumps(summary, sort_keys=True))
        return 0
    print('VI_PROBE_OVER_GATE ' + json.dumps(summary, sort_keys=True))
    return 3




# --- admission, offline verification and generation -----------------------------------------------

UNSET = object()
PROBE_RECORD_KEYS = ('barriers', 'bounds', 'cut_failed_bounds', 'cut_verdict', 'elf_linked', 'forms',
                     'fpu_opcodes', 'loader_compatible', 'memory_width_forms', 'new_form_count',
                     'new_form_count_semantic', 'new_forms', 'text_words', 'time_base_words',
                     'unclassified', 'undefined_symbols')
GATE_RULE = ('new forms are a subset of the twelve implemented forms recorded by the Phase 13 probe, '
             'semantic count <= 10, total <= 12, no FPU, undefined symbol, unclassified or time-base word, '
             'linked and loader compatible')


def oracle_shape(oracle):
    """Refuse, with a reason, an oracle that lacks or mistypes a key the product check subscripts directly."""
    require(type(oracle) is dict, 'vi oracle shape')
    for key in ('entry', 'palette_address', 'mailbox_address'):
        require(type(oracle.get(key)) is int, 'vi oracle shape: ' + key)
    for key in ('palette_words', 'mailbox_words'):
        require(type(oracle.get(key)) is list, 'vi oracle shape: ' + key)
    for key in ('xfb_a', 'xfb_b'):
        xfb = oracle.get(key)
        require(type(xfb) is dict and type(xfb.get('virtual')) is int and type(xfb.get('bytes')) is int,
                'vi oracle shape: ' + key)


def check_product(oracle, product):
    """Tie the compiled bytes to the literal oracle: entry, the five load segments and the palette."""
    oracle_shape(oracle)
    info = probe_vi.parse_elf(product)
    require(info['type'] == 2 and info['entry'] == oracle['entry'], 'vi product entry')
    words = oracle['palette_words']
    require(type(words) is list and len(words) == 32 and
            all(type(word) is int and 0 <= word < 2 ** 32 for word in words), 'vi oracle palette')
    palette = b''.join(struct.pack('>I', word) for word in words)
    wanted = {
        oracle['entry']: (5, False),
        oracle['palette_address']: (6, len(palette)),
        oracle['mailbox_address']: (6, 4 * len(oracle['mailbox_words'])),
        oracle['xfb_a']['virtual']: (6, oracle['xfb_a']['bytes']),
        oracle['xfb_b']['virtual']: (6, oracle['xfb_b']['bytes']),
    }
    segments = {segment[2]: segment for segment in info['segments']}
    require(len(info['segments']) == 5 and set(segments) == set(wanted), 'vi segment map')
    for address, (flags, size) in wanted.items():
        kind, offset, vaddr, paddr, filesz, memsz, segment_flags, _ = segments[address]
        require(kind == 1 and vaddr == paddr and segment_flags == flags, 'vi segment attributes')
        if size is False:
            require(filesz == memsz > 0 and offset + filesz <= len(product), 'vi text segment')
        elif address == oracle['palette_address']:
            require(filesz == memsz == size and product[offset:offset + size] == palette,
                    'vi palette bytes differ from the oracle')
        else:
            require(filesz == 0 and memsz == size, 'vi loader-cleared segment size')
    return info


def expected_admission(fixture, product):
    sources = source_digests(fixture)
    recipe_bytes = read(fixture / 'recipe.json')
    oracle_bytes = read(fixture / 'oracle.json')
    require(equal(strict(recipe_bytes.decode()), RECIPE), 'vi recipe contract')
    info = check_product(strict(oracle_bytes.decode()), product)
    report = make_report(sources, elf=product)
    passed, failed = gate(report)
    require(passed, 'vi implemented-form gate: ' + ','.join(failed))
    implemented = sorted(implemented_forms())
    return {
        'schema': 1,
        'profile': 'homebrew-vi-1',
        'source_sha256': sources,
        'recipe_sha256': sha(recipe_bytes),
        'oracle_sha256': sha(oracle_bytes),
        'toolchain': TOOLCHAIN,
        'recipe': RECIPE,
        'rights': RIGHTS,
        'implemented_forms': {'source': 'fixtures/vi-probe/probe-report.json',
                              'sha256': sha(read(PROBE_REPORT)), 'new_forms': implemented},
        'probe': {key: report[key] for key in PROBE_RECORD_KEYS},
        'gate': {'verdict': 'pass', 'rule': GATE_RULE},
        'product': {'name': 'fixture.elf', 'size': len(product), 'sha256': sha(product),
                    'entry': info['entry'], 'segments': info['segments']},
    }


def validate(fixture=None, pinned=UNSET):
    """Strict offline validation of the admission against recomputed digests; returns the product."""
    fixture = FIXTURE if fixture is None else fixture
    pinned = PRODUCT_SHA if pinned is UNSET else pinned
    require(pinned is not None, 'vi product digest is not admitted')
    product = read(fixture / 'fixture.elf', ELF_LIMIT)
    require(sha(product) == pinned, 'vi product digest')
    require(equal(strict(read(fixture / 'admission.json').decode()),
                  expected_admission(fixture, product)), 'vi admission mismatch')
    return product


def generated(build):
    return build / 'generated/vi.elf', build / 'generated/vi_fixture.h'


def header(data):
    values = ','.join('0x%02x' % byte for byte in data)
    return ('/* Exact admitted compiler bytes; no guest compilation is performed here. */\n'
            'static const unsigned char vi_fixture[] = {' + values + '};\n').encode()


def generation(build, create=False, fixture=None):
    paths = generated(build)
    data = validate(fixture)
    for path, contents in zip(paths, (data, header(data))):
        if create:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        else:
            require(read(path, 32 * 1024) == contents, 'vi generated output mismatch: ' + path.name)


def enrolled(build):
    cache = build / 'CMakeCache.txt'
    commands = build / 'compile_commands.json'
    if not cache.exists():
        require(not commands.exists(), 'vi compile command inventory without CMake cache')
        return False
    require(commands.is_file(), 'vi compile command inventory missing')
    rows = strict(read(commands, 16 * 1024 * 1024).decode())
    require(type(rows) is list and all(type(row) is dict and type(row.get('file')) is str
                                       for row in rows), 'vi compile command inventory')
    return any(Path(row['file']).name == 'video_api.c' for row in rows)


def prepare(build):
    """Validate an enrolled build's generated outputs or create them for a genuinely new build."""
    paths = generated(build)
    present = [path.exists() for path in paths]
    if enrolled(build):
        require(all(present), 'vi generated outputs missing in enrolled build')
        generation(build)
    elif any(present):
        raise ValueError('vi unconfigured generated outputs')
    else:
        generation(build, create=True)


def admit(archive):
    """Compile once, apply the gate (nothing is written on a failure), write the product and admission."""
    report, elf = compiled_report(archive)
    passed, failed = gate(report)
    summary = probe_summary(report, passed, failed)
    if not passed:
        print('VI_PROBE_OVER_GATE ' + json.dumps(summary, sort_keys=True))
        return 3
    require(elf is not None, 'vi admission needs a linked product')
    admission = expected_admission(FIXTURE, elf)
    (FIXTURE / 'fixture.elf').write_bytes(elf)
    (FIXTURE / 'admission.json').write_text(json.dumps(admission, indent=2) + '\n')
    print('VI_ADMIT_PASS ' + json.dumps({'product_sha256': sha(elf), 'size': len(elf),
                                         'new_form_count': report['new_form_count'],
                                         'new_form_count_semantic': report['new_form_count_semantic']},
                                        sort_keys=True))
    return 0


def rebuild(archive):
    """Explicit isolated replay: compile the admitted inputs again and compare byte for byte."""
    product = validate()
    started = time.perf_counter()
    elf, _, _ = compile_guest(archive)
    require(elf is not None and elf == product, 'vi rebuild byte mismatch')
    return {'status': 'passed', 'archive_sha256': ARCHIVE_SHA, 'product_sha256': PRODUCT_SHA,
            'seconds': time.perf_counter() - started, 'guest_producer_invocations': 1}


# --- offline self-test ---------------------------------------------------------------------------

class SelfTestFailure(Exception):
    pass


def self_test():
    """Offline refusal controls on temporary copies: each planted drift must be refused."""
    validate()
    cases = 0
    real = (FIXTURE / 'fixture.elf').read_bytes()
    info = probe_vi.parse_elf(real)
    with tempfile.TemporaryDirectory(prefix='gamecubicle-vi-selftest-') as name:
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
                # would reach a user as a traceback without the VI_PROOF_FAIL marker: a failed control, not a refusal.
                raise SelfTestFailure('%s: validator crashed with %s instead of refusing: %s'
                                      % (label, type(error).__name__, error)) from None
            else:
                raise SelfTestFailure(label + ': planted drift was accepted')
            cases += 1

        def flip_byte(path, offset):
            data = bytearray(path.read_bytes())
            data[offset] ^= 1
            path.write_bytes(bytes(data))

        def edit_admission(change):
            def mutate(target):
                admission = strict((target / 'admission.json').read_text())
                change(admission)
                (target / 'admission.json').write_text(json.dumps(admission, indent=2) + '\n')
            return mutate

        def edit_oracle(change):
            def mutate(target):
                oracle = strict((target / 'oracle.json').read_text())
                change(oracle)
                (target / 'oracle.json').write_text(json.dumps(oracle, indent=2) + '\n')
            return mutate

        refused('source_byte', lambda t: flip_byte(t / 'vi_guest.c', 2000), 'vi admission mismatch')
        refused('startup_byte', lambda t: flip_byte(t / 'start.s', 5), 'vi admission mismatch')
        refused('linker_byte', lambda t: flip_byte(t / 'link.ld', 40), 'vi admission mismatch')
        refused('oracle_value', lambda t: (t / 'oracle.json').write_text(
            (t / 'oracle.json').read_text().replace('"cb_start": 96', '"cb_start": 97')),
            'vi admission mismatch')
        refused('recipe_flag', lambda t: (t / 'recipe.json').write_text(
            (t / 'recipe.json').read_text().replace('"-O2"', '"-O1"')), 'vi recipe contract')
        refused('product_byte', lambda t: flip_byte(t / 'fixture.elf', info['segments'][0][1] + 4),
                'vi product digest')
        refused('extra_key', edit_admission(lambda a: a.update(extra=1)), 'vi admission mismatch')
        refused('missing_key', edit_admission(lambda a: a.pop('gate')), 'vi admission mismatch')
        refused('changed_size', edit_admission(lambda a: a['product'].update(size=a['product']['size'] + 1)),
                'vi admission mismatch')
        refused('unset_pin', lambda t: None, 'vi product digest is not admitted', pinned=None)
        # A malformed oracle must be refused with a reason, never escape as a KeyError, TypeError or RecursionError.
        refused('oracle_missing_nested_key', edit_oracle(lambda o: o['xfb_b'].pop('virtual')), 'vi oracle shape')
        refused('oracle_missing_key', edit_oracle(lambda o: o.pop('entry')), 'vi oracle shape')
        refused('oracle_mistyped_value', edit_oracle(lambda o: o.update(mailbox_words=7)), 'vi oracle shape')
        refused('oracle_not_object', lambda t: (t / 'oracle.json').write_text('[]\n'), 'vi oracle shape')
        refused('oracle_deep_nesting', lambda t: (t / 'oracle.json').write_text('[' * 500000 + ']' * 500000),
                'vi JSON nesting')     # 1,000,000 bytes: inside the 1 MiB text limit, past the parser depth

        words = list(info['words'])
        synthetic = (
            ('form_outside_set', words + [42 << 26], 'new_forms_outside_implemented_set'),   # lha
            ('fpu_word', words + [48 << 26], 'fpu_opcodes'),                                  # lfs
            ('time_base_word', words + [0x7C0C42A6], 'time_base_words'),                      # mfspr TBL
            ('unclassified_word', words + [0x7C000000 | (999 << 1)], 'unclassified'),
        )
        for label, program, reason in synthetic:
            elf = probe_vi.build_elf(2, program)
            report = make_report(source_digests(), elf=elf)
            passed, failed = gate(report)
            if passed or not any(reason in item for item in failed):
                raise SelfTestFailure(label + ': synthetic product was not refused by the gate')
            cases += 1

        report = make_report(source_digests(), elf=real)
        for label, field, value in (('over_total', 'new_form_count', 13),
                                    ('over_semantic', 'new_form_count_semantic', 11)):
            over = dict(report)
            over[field] = value
            passed, failed = gate(over)
            if passed or field not in failed:
                raise SelfTestFailure(label + ': over-count analysis was not refused')
            cases += 1

        for label, change in (('header_byte', lambda path: flip_byte(path, 60)),
                              ('product_copy_byte', lambda path: flip_byte(path, 7))):
            target = base / label
            generation(target, create=True)
            elf_path, header_path = generated(target)
            change(header_path if label == 'header_byte' else elf_path)
            try:
                generation(target)
            except ValueError as error:
                if 'vi generated output mismatch' not in str(error):
                    raise SelfTestFailure(label + ': wrong refusal ' + str(error)) from None
            else:
                raise SelfTestFailure(label + ': generated drift was accepted')
            cases += 1

        # Generation inside a configured build directory needs no compile command inventory (an ordinary
        # developer build); only --check reads the inventory.
        configured = base / 'configured'
        configured.mkdir()
        (configured / 'CMakeCache.txt').write_text('')
        result = offline(configured, True)
        if result['vi_enrolled'] is not None or not result['generated_outputs_checked']:
            raise SelfTestFailure('generation in a configured build did not pass')
        try:
            offline(configured, False)
        except ValueError as error:
            if 'vi compile command inventory missing' not in str(error):
                raise SelfTestFailure('check without an inventory: wrong refusal ' + str(error)) from None
        else:
            raise SelfTestFailure('check without a compile command inventory was accepted')
        cases += 2
    return cases


def offline(build, generate):
    """The offline operation: validate the admission and write or compare the generated outputs."""
    receipt = build / 'vi-proof.json'
    receipt.unlink(missing_ok=True)
    validate()
    paths = generated(build)
    present = [path.exists() for path in paths]
    if generate:
        generation(build, create=True)
        checked = True
    else:
        require(all(present) or not any(present), 'vi partial generated outputs')
        if any(present):
            generation(build)
        checked = all(present)
    build.mkdir(parents=True, exist_ok=True)
    result = {'status': 'passed', 'mode': 'offline', 'product_sha256': PRODUCT_SHA,
              'guest_producer_invocations': 0, 'generated_outputs_checked': checked,
              'vi_enrolled': None if generate else enrolled(build)}
    receipt.write_text(json.dumps(result, indent=2) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, default=ROOT / 'build')
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ('probe', 'admit', 'rebuild', 'check', 'generate', 'self-test'):
        modes.add_argument('--' + mode, action='store_true')
    parser.add_argument('--archive', type=Path)
    args = parser.parse_args()
    build = args.build_dir.resolve()
    if args.probe or args.admit or args.rebuild:
        require(args.archive is not None, 'vi explicit archive required')
        archive = args.archive.resolve()
        if args.probe:
            return probe(archive, build)
        if args.admit:
            return admit(archive)
        receipt = build / 'vi-rebuild-proof.json'
        receipt.unlink(missing_ok=True)
        result = rebuild(archive)
        build.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps(result, indent=2) + '\n')
        print('VI_REBUILD_PROOF_PASS ' + json.dumps(result, sort_keys=True))
        return 0
    if args.self_test:
        print('VI_SELFTEST_PASS cases=%d' % self_test())
        return 0
    print('VI_PROOF_PASS ' + json.dumps(offline(build, args.generate), sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError,
            struct.error, json.JSONDecodeError, SelfTestFailure) as error:
        print('VI_PROOF_FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
