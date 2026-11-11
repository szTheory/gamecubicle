#!/usr/bin/env python3
"""Validate or reproduce the separately admitted compiled surface fixture.

Offline operations never invoke the guest producer. Explicit replay consumes an
archive supplied by the caller, compiles only the admitted inputs in an isolated
temporary directory, and compares the resulting bytes without re-admitting them.
"""
import argparse
import hashlib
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

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'fixtures/surface'
PRODUCT_SHA = 'c67bfbbad04d31af4a5fda35aabb846d5d42669d544a7dea629bed5fc810b9c8'
ARCHIVE_SHA = '75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d'
COMPILER_SHA = 'bb6397b497438ce9e9d0d668fbfb42e777082f2b0af87ab06dec5ec928e19df5'
SOURCE_NAMES = ('surface.c', 'start.s', 'link.ld')
FLAGS = ('cc -target powerpc-freestanding -mcpu=750 -mno-altivec -O2 -g0 '
         '-ffreestanding -fno-builtin -fno-stack-protector -fno-unwind-tables '
         '-fno-asynchronous-unwind-tables -fno-pic -fno-pie -fomit-frame-pointer '
         '-fno-lto -fno-optimize-sibling-calls -nostdlib -Wl,-T,link.ld '
         '-Wl,--build-id=none -Wl,--no-undefined -Wl,-z,max-page-size=4 '
         '-o surface.elf start.s surface.c').split()
RECIPE = {
    'schema': 1,
    'argv': FLAGS,
    'environment': {'ZIG_GLOBAL_CACHE_DIR': 'isolated/global',
                    'ZIG_LOCAL_CACHE_DIR': 'isolated/local'},
    'libraries': [],
}
ORACLE = {
    'schema': 1,
    'ancestry': ('Independent literal 64x48 source-level band specification; '
                 'authored before native execution and never derived from emulator bytes.'),
    'width': 64,
    'height': 48,
    'stride': 128,
    'group_bytes': ['Y0', 'U', 'Y1', 'V'],
    'rows_per_band': 12,
    'baseline_luma': [16, 80, 160, 235],
    'alternate_luma': [32, 96, 176, 224],
    'chroma': 128,
    'baseline_palette_words': [0x10801080, 0x50805080, 0xa080a080, 0xeb80eb80],
    'alternate_palette_words': [0x20802080, 0x60806080, 0xb080b080, 0xe080e080],
    'initial_surface_byte': 0,
    'initial_mailbox': 0,
    'initial_ctr': 0,
    'entry': 0x80003100,
    'idle': 0x8000310c,
    'compiled_main': 0x80003110,
    'palette_address': 0x80004000,
    'surface_address': 0x80005000,
    'mailbox_address': 0x80006800,
    'mailbox_value': 1,
    'retired': 1629,
    'total_work_bound': 4096,
    'retirement_derivation': '3 + 6 + 4 * (4 + 12 * (32 + 1) + 4) + 4',
    'stack_reservation': [0x8000f000, 0x80010000],
}
RIGHTS = {
    'source': 'Original project-authored freestanding C source; local validation only.',
    'startup_linker': 'Original project-authored startup and linker script; no SDK, CRT or libogc.',
    'producer': ('Official Zig 0.17.1 development tool only; Zig MIT and bundled '
                 'LLVM/Clang/LLD Apache-2.0 WITH LLVM-exception; no tool redistribution.'),
    'producer_authentication': ('Historical evidence: official published key; archive BLAKE2b-512 '
                                'primary Ed25519 signature and trusted-comment signature verified '
                                'with OpenSSL 3.6.3; tampered digest rejected; reference minisign CLI unavailable.'),
    'linked_inputs': 'Only start.s and surface.c; no runtime, libraries, external assets or undefined symbols.',
    'generated_output': 'Exact compiler output admitted for local checks; not a license or redistribution grant.',
    'oracle': 'Literal independent row/band contract; not generated from emulator execution or compiler output.',
    'assets': 'No external assets are linked or embedded.',
    'redistribution': 'No project license, publication or redistribution permission is selected.',
}
TOOLCHAIN = {
    'release': '0.17.1',
    'frontend': 'clang version 22.1.8',
    'host': 'aarch64-macos',
    'archive_url': 'https://ziglang.org/download/0.17.1/zig-aarch64-macos-0.17.1.tar.xz',
    'archive_size': 54001240,
    'archive_sha256': ARCHIVE_SHA,
    'compiler_sha256': COMPILER_SHA,
    'authentication': RIGHTS['producer_authentication'],
    'key': 'RWSGOq2NVecA2UPNdBUZykf1CCb147pkmdtYxgb3Ti+JO/wCYvhbAb/U',
}
NATIVE_REQUIRED = {
    'surface_baseline', 'surface_initial_zero', 'surface_partial_progress',
    'surface_alternate_input', 'surface_work_bounds', 'surface_isa_forms',
    'surface_invalid_forms', 'surface_profile_compatibility', 'surface_ctr_inspection',
    'surface_state_integrity', 'surface_instruction_edges',
}
CONTROL_REQUIRED = {
    'surface_offline_identity', 'surface_admission_drift', 'surface_generated_missing',
    'surface_report_drift', 'surface_build_enrollment', 'surface_semantic_negatives',
    'surface_chroma_mismatch', 'surface_guest_fault', 'surface_recipe_drift',
    'surface_tool_drift', 'surface_pgm_controls',
    'surface_output_receipt_controls',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def strict(text):
    require(len(text) <= 1024 * 1024, 'surface JSON size')

    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'surface duplicate JSON key')
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('surface nonfinite JSON')

    return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)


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


def read(path, limit=1024 * 1024):
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'surface excessive file: ' + path.name)
    return data


def elf_inventory(data):
    require(len(data) == 1080 and data[:16] == bytes.fromhex('7f454c46010201000000000000000000'),
            'surface ELF identity')
    header = struct.unpack_from('>HHIIIIIHHHHHH', data, 16)
    expected_header = (2, 20, 1, 0x80003100, 52, 760, 0, 52, 32, 4, 40, 8, 6)
    require(header == expected_header, 'surface ELF header')
    segments = [list(struct.unpack_from('>8I', data, header[4] + i * header[8]))
                for i in range(header[9])]
    expected_segments = [
        [1, 180, 0x80003100, 0x80003100, 220, 220, 5, 4],
        [1, 400, 0x80004000, 0x80004000, 16, 16, 6, 4],
        [1, 416, 0x80005000, 0x80005000, 0, 6144, 6, 4],
        [1, 416, 0x80006800, 0x80006800, 0, 4, 6, 4],
    ]
    require(segments == expected_segments, 'surface ELF segment map')
    raw_sections = [list(struct.unpack_from('>10I', data, header[5] + i * header[10]))
                    for i in range(header[11])]
    section_names_header = raw_sections[header[12]]
    section_names = data[section_names_header[4]:section_names_header[4] + section_names_header[5]]
    sections = []
    for row in raw_sections:
        start = row[0]
        end = section_names.find(b'\0', start)
        require(0 <= start < len(section_names) and end >= start, 'surface ELF section name')
        sections.append([section_names[start:end].decode('ascii'), *row[1:]])
    expected_sections = [
        ['', 0, 0, 0, 0, 0, 0, 0, 0, 0],
        ['.text', 1, 6, 0x80003100, 180, 220, 0, 0, 4, 0],
        ['.input', 1, 3, 0x80004000, 400, 16, 0, 0, 4, 0],
        ['.surface', 8, 3, 0x80005000, 416, 6144, 0, 0, 4, 0],
        ['.mailbox', 8, 3, 0x80006800, 416, 4, 0, 0, 4, 0],
        ['.symtab', 2, 0, 0, 416, 160, 7, 3, 4, 16],
        ['.shstrtab', 3, 0, 0, 576, 58, 0, 0, 1, 0],
        ['.strtab', 3, 0, 0, 634, 123, 0, 0, 1, 0],
    ]
    require(sections == expected_sections, 'surface ELF section inventory')
    symbol_section = raw_sections[5]
    strings_section = raw_sections[symbol_section[6]]
    strings = data[strings_section[4]:strings_section[4] + strings_section[5]]
    require(symbol_section[9] == 16 and symbol_section[5] % 16 == 0, 'surface ELF symtab')
    symbols = []
    for offset in range(symbol_section[4], symbol_section[4] + symbol_section[5], 16):
        name, value, size, info, other, index = struct.unpack_from('>IIIBBH', data, offset)
        end = strings.find(b'\0', name)
        require(0 <= name < len(strings) and end >= name, 'surface ELF symbol name')
        symbols.append([strings[name:end].decode('ascii'), value, size, info, other, index])
        require(index != 0 or not any((name, value, size, info, other)), 'surface undefined symbol')
    expected_symbols = [
        ['', 0, 0, 0, 0, 0],
        ['idle', 0x8000310c, 0, 0, 0, 1],
        ['surface.c', 0, 0, 4, 0, 65521],
        ['_start', 0x80003100, 16, 18, 0, 1],
        ['compiled_main', 0x80003110, 204, 18, 0, 1],
        ['compiled_surface', 0x80005000, 6144, 17, 0, 3],
        ['compiled_palette', 0x80004000, 16, 17, 0, 2],
        ['compiled_done', 0x80006800, 4, 17, 0, 4],
        ['__stack_reservation_start', 0x8000f000, 0, 16, 0, 65521],
        ['__stack_top', 0x80010000, 0, 16, 0, 65521],
    ]
    require(symbols == expected_symbols, 'surface ELF symbol inventory')
    require(not any(row[0] in ('.dynamic', '.dynsym', '.rel.text', '.rela.text') for row in sections),
            'surface ELF runtime/relocation section')
    words = list(struct.unpack_from('>55I', data, 180))
    form_counts = {}
    for word in words:
        op = word >> 26
        if op == 14:
            name = 'addi'
        elif op == 15:
            name = 'addis'
        elif op == 16:
            bo = (word >> 21) & 31
            require(bo in (4, 12, 16), 'surface conditional branch form')
            name = 'bdnz' if bo == 16 else 'bc'
        elif op == 18:
            name = 'bl' if word & 1 else 'b'
        elif op == 19:
            name = 'blr'
        elif op == 21:
            name = 'rlwinm'
        elif op == 24:
            name = 'ori'
        elif op == 31:
            xo = (word >> 1) & 1023
            require(xo in (23, 467), 'surface indexed-load/CTR move form')
            name = 'lwzx' if xo == 23 else 'mtctr'
        elif op == 36:
            name = 'stw'
        elif op == 37:
            name = 'stwu'
        elif op == 10:
            name = 'cmpli'
        else:
            raise ValueError('surface unexpected emitted opcode %d' % op)
        form_counts[name] = form_counts.get(name, 0) + 1
    require(sum(form_counts.values()) == 55, 'surface emitted instruction count')
    return {
        'entry': header[3],
        'segments': segments,
        'sections': sections,
        'symbols': symbols,
        'text_words': ['%08x' % word for word in words],
        'emitted_forms': form_counts,
        'undefined_symbols': [],
        'dynamic_or_relocation_sections': [],
        'linked_libraries': [],
        'embedded_surface_bytes': 0,
    }


def expected():
    product = read(FIXTURE / 'fixture.elf', 1080)
    require(sha(product) == PRODUCT_SHA, 'surface product digest')
    require(equal(strict(read(FIXTURE / 'recipe.json').decode()), RECIPE), 'surface recipe contract')
    require(equal(strict(read(FIXTURE / 'oracle.json').decode()), ORACLE), 'surface oracle contract')
    inventory = elf_inventory(product)
    return {
        'schema': 1,
        'profile': 'homebrew-flat-mem1-1',
        'source_sha256': {name: sha(read(FIXTURE / name)) for name in SOURCE_NAMES},
        'tool_script_sha256': sha(read(ROOT / 'tools/build_surface.py')),
        'toolchain': TOOLCHAIN,
        'recipe': RECIPE,
        'oracle': ORACLE,
        'rights': RIGHTS,
        'product': {'name': 'fixture.elf', 'size': 1080, 'sha256': PRODUCT_SHA,
                    'inventory': inventory},
    }


def validate():
    require(equal(strict(read(FIXTURE / 'admission.json').decode()), expected()),
            'surface admission mismatch')
    return read(FIXTURE / 'fixture.elf', 1080)


def validate_report(report, control=False):
    is_control = control or (type(report) is dict and 'schema' in report)
    if is_control:
        require(type(report) is dict and set(report) == {'schema', 'cases'},
                'surface control report shape')
        require(type(report['schema']) is int and report['schema'] == 1,
                'surface control report schema')
        required = CONTROL_REQUIRED
    else:
        require(type(report) is dict and set(report) == {'ndebug', 'cases'},
                'surface native report shape')
        require(report['ndebug'] is True, 'surface native report requires NDEBUG')
        required = NATIVE_REQUIRED
    rows = report['cases']
    require(type(rows) is list and len(rows) == len(required),
            'surface report inventory')
    names = []
    for row in rows:
        require(type(row) is dict and set(row) == {'name', 'checks', 'status'},
                'surface case shape')
        require(type(row['name']) is str and row['name'] in required and
                row['name'] not in names, 'surface case name')
        require(type(row['checks']) is int and row['checks'] > 0,
                'surface check count')
        require(type(row['status']) is str and row['status'] == 'passed',
                'surface case status')
        names.append(row['name'])
    require(set(names) == required, 'surface missing case')


def generated(build):
    return build / 'generated/surface.elf', build / 'generated/surface_fixture.h'


def header(data):
    values = ','.join('0x%02x' % byte for byte in data)
    return ('/* Exact admitted compiler bytes; no guest compilation is performed here. */\n'
            'static const unsigned char surface_fixture[] = {' + values + '};\n').encode()


def generation(build, create=False):
    paths = generated(build)
    data = validate()
    for path, contents in zip(paths, (data, header(data))):
        if create:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        else:
            require(read(path, 32 * 1024) == contents,
                    'surface generated output mismatch: ' + path.name)


def enrolled(build):
    cache = build / 'CMakeCache.txt'
    commands = build / 'compile_commands.json'
    if not cache.exists():
        require(not commands.exists(), 'surface compile command inventory without CMake cache')
        return False
    require(commands.is_file(), 'surface compile command inventory missing')
    rows = strict(read(commands, 16 * 1024 * 1024).decode())
    require(type(rows) is list and all(type(row) is dict and type(row.get('file')) is str
                                       for row in rows), 'surface compile command inventory')
    return any(Path(row['file']).name == 'surface_api.c' for row in rows)


def prepare(build):
    """Validate an enrolled surface build or enroll a genuinely new/legacy build once."""
    paths = generated(build)
    present = [path.exists() for path in paths]
    is_enrolled = enrolled(build)
    if is_enrolled:
        require(all(present), 'surface generated outputs missing in enrolled build')
        generation(build)
    elif any(present):
        raise ValueError('surface unconfigured generated outputs')
    else:
        generation(build, create=True)


def run(argv, cwd, env):
    with tempfile.TemporaryFile() as output:
        result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env,
                                stdout=output, stderr=subprocess.STDOUT, timeout=30)
        output.seek(0)
        text = output.read(65537)
    require(len(text) <= 65536, 'surface producer excessive output')
    require(result.returncode == 0, 'surface producer failed: ' + text.decode(errors='replace'))
    return text.decode(errors='replace')


def rebuild(archive):
    validate()
    started = time.perf_counter()
    require(archive.stat().st_size == TOOLCHAIN['archive_size'], 'surface archive size')
    require(sha(read(archive, TOOLCHAIN['archive_size'])) == ARCHIVE_SHA,
            'surface archive digest')
    with tempfile.TemporaryDirectory(prefix='gamecubicle-surface-producer-') as name:
        work = Path(name)
        tool = work / 'tool'
        tool.mkdir()
        with tarfile.open(archive, 'r:xz') as source:
            members = source.getmembers()
            require(len(members) <= 25000 and
                    sum(member.size for member in members) <= 600 * 1024 * 1024,
                    'surface archive resource limit')
            for member in members:
                path = Path(member.name)
                require(not path.is_absolute() and '..' not in path.parts and
                        (member.isfile() or member.isdir()), 'surface unsafe archive member')
            source.extractall(tool, members=members, filter='data')
        zig = tool / 'zig-aarch64-macos-0.17.1/zig'
        require(sha(read(zig, 400 * 1024 * 1024)) == COMPILER_SHA,
                'surface compiler identity')
        env = {key: value for key, value in os.environ.items() if key not in (
            'CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH', 'CFLAGS',
            'LDFLAGS', 'SDKROOT', 'MACOSX_DEPLOYMENT_TARGET')}
        env.update(ZIG_GLOBAL_CACHE_DIR=str(work / 'global'),
                   ZIG_LOCAL_CACHE_DIR=str(work / 'local'))
        require(run([zig, 'version'], work, env).strip() == '0.17.1',
                'surface compiler version')
        for source_name in ('surface.c', 'start.s', 'link.ld'):
            shutil.copy2(FIXTURE / source_name, work / source_name)
        run([zig] + FLAGS, work, env)
        reproduced = read(work / 'surface.elf', 1080)
        require(reproduced == read(FIXTURE / 'fixture.elf', 1080),
                'surface rebuild byte mismatch')
    return {'status': 'passed', 'archive_sha256': ARCHIVE_SHA,
            'product_sha256': PRODUCT_SHA, 'seconds': time.perf_counter() - started,
            'guest_producer_invocations': 1}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, default=ROOT / 'build')
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check', action='store_true')
    modes.add_argument('--generate', action='store_true')
    modes.add_argument('--rebuild', action='store_true')
    parser.add_argument('--archive', type=Path)
    args = parser.parse_args()
    build = args.build_dir.resolve()
    offline_receipt = build / 'surface-proof.json'
    rebuild_receipt = build / 'surface-rebuild-proof.json'
    offline_receipt.unlink(missing_ok=True)
    rebuild_receipt.unlink(missing_ok=True)
    product = validate()
    if args.rebuild:
        require(args.archive is not None, 'surface explicit archive required')
        result = rebuild(args.archive.resolve())
        build.mkdir(parents=True, exist_ok=True)
        rebuild_receipt.write_text(json.dumps(result, indent=2) + '\n')
        print('SURFACE_REBUILD_PROOF_PASS ' + json.dumps(result, sort_keys=True))
        return
    paths = generated(build)
    is_enrolled = enrolled(build) if args.check else None
    if args.generate:
        generation(build, create=True)
    elif args.check:
        present = [path.exists() for path in paths]
        if any(present):
            require(all(present), 'surface partial generated outputs')
            generation(build)
        elif is_enrolled:
            raise ValueError('surface generated outputs missing in enrolled build')
        for report_name, control in (('surface-api-report.json', False),
                                     ('surface-controls-report.json', True)):
            report = build / report_name
            if report.exists():
                validate_report(strict(read(report).decode()), control)
    build.mkdir(parents=True, exist_ok=True)
    result = {'status': 'passed', 'mode': 'offline', 'product_sha256': PRODUCT_SHA,
              'guest_producer_invocations': 0, 'generated_outputs_checked':
              bool(args.generate or all(path.exists() for path in paths)),
              'surface_enrolled': is_enrolled}
    offline_receipt.write_text(json.dumps(result, indent=2) + '\n')
    print('SURFACE_PROOF_PASS ' + json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError,
            struct.error, json.JSONDecodeError) as error:
        print('SURFACE_PROOF_FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
