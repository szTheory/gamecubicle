#!/usr/bin/env python3
"""The release asset set: the core-only ZIP, the Anarch game image, its notice and SHA256SUMS.

  assemble DIR   DIR holds the core ZIP alone; add anarch.dol, ANARCH-NOTICE.txt and SHA256SUMS, then verify
  verify DIR     DIR holds exactly the four assets and each agrees with this checkout
  compare A B    two directories hold the same four assets, byte for byte
  --self-test    on a temporary set with a small synthetic ZIP, plant one fault at a time; each is refused with its
                 own message

anarch.dol is the only DOL that is ever released. Its digest comes from fixtures/anarch/record.json and the notice is
built from the checkout this file belongs to. Stdlib only."""
import argparse, hashlib, io, json, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZIP = 'gamecubicle-core-preview-linux-x86_64.zip'
DOL = 'anarch.dol'
NOTICE = 'ANARCH-NOTICE.txt'
SUMS = 'SHA256SUMS'
ASSETS = (ZIP, DOL, NOTICE, SUMS)
RECORD = 'fixtures/anarch/record.json'
DOL_SOURCE = 'fixtures/anarch/anarch.dol'
SLOW_DOL = 'fixtures/anarch/anarch-slow.dol'  # a test image; the self-test plants it as the game
# The notice quotes these files whole, in this order.
QUOTED = (('Anarch source provenance', 'third_party/anarch/PROVENANCE.md'),
          ('Anarch license, CC0 1.0 Universal', 'third_party/anarch/LICENSE'),
          ('License of the GameCubicle platform code, Apache License 2.0', 'LICENSE'))
# Written out here, not imported from the packager: a member the packager adds is refused until it is listed here.
ZIP_ROOT = 'GameCubicle Core Preview/'
ZIP_MEMBERS = ('LICENSE', 'README.md', 'es_systems.xml', 'gamecubicle_libretro.info', 'install-on-deck.sh',
               'launch-retroarch.sh', 'gamecubicle_libretro.so', 'LIBRETRO-NOTICE.txt', 'OPENSSL-NOTICE.txt',
               'SHA256SUMS')
LIMIT = 32 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise SystemExit('release_assets: ' + message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    """The bytes of a regular file that is not a symlink, within the size limit."""
    require(not path.is_symlink() and path.is_file(), 'not a regular file: %r' % path.name)
    with open(path, 'rb') as stream:
        data = stream.read(LIMIT + 1)
    require(len(data) <= LIMIT, 'oversized file: %r' % path.name)
    return data


def require_names(directory, names):
    """The directory holds exactly these names, each a regular file."""
    require(directory.is_dir(), 'not a directory: %r' % directory.name)
    found = {path.name for path in directory.iterdir()}
    for name in sorted(found - set(names)):
        require(False, 'unexpected file %r in %r' % (name, directory.name))
    for name in sorted(set(names) - found):
        require(False, 'missing file %r in %r' % (name, directory.name))
    for name in names:
        read(directory / name)


def recorded_dols():
    return json.loads(read(ROOT / RECORD))['generated']['dols']


def require_released_dol(data):
    dols, digest = recorded_dols(), sha(data)
    for source, recorded in sorted(dols.items()):
        require(source == DOL_SOURCE or digest != recorded,
                '%s holds the test image %s, which is never released' % (DOL, source))
    require(digest == dols[DOL_SOURCE], '%s differs from the image recorded in %s' % (DOL, RECORD))


def notice():
    """The notice of the released image: the same bytes from the same checkout on any host."""
    version = read(ROOT / 'VERSION').decode('ascii').strip()
    require(re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version), 'VERSION is not MAJOR.MINOR.PATCH')
    header = '\n'.join((
        'Notice for anarch.dol of GameCubicle %s' % version,
        '',
        'Anarch is a game by Miloslav Ciz (drummyfish), released under CC0 1.0.',
        '',
        "anarch.dol is built from the unmodified upstream files listed below together with GameCubicle's own platform",
        'code (games/anarch/anarch.c, devkit/platform.c, devkit/libc.c, devkit/start.s and the kit headers), which is',
        'under the Apache License 2.0.',
        '',
        'SHA-256 of anarch.dol: %s' % recorded_dols()[DOL_SOURCE],
        'Source: https://github.com/szTheory/gamecubicle/tree/v%s' % version,
        '',
        'No console firmware is used. GameCubicle is not affiliated with or endorsed by Nintendo.',
        '',
        'Paths quoted below from PROVENANCE.md refer to files of the source tag named above.',
    )) + '\n'
    parts = [header.encode('utf-8')]
    for title, source in QUOTED:
        rule = '=' * 78
        parts.append(('\n%s\n%s (%s)\n%s\n\n' % (rule, title, source, rule)).encode('utf-8'))
        parts.append(read(ROOT / source))
    return b''.join(parts)


def sums(directory):
    """SHA256SUMS of the other three assets, as sha256sum -c reads it."""
    return ''.join('%s  %s\n' % (sha(read(directory / name)), name) for name in sorted((ZIP, DOL, NOTICE))).encode()


def require_zip_members(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        found = [entry.orig_filename for entry in archive.infolist()]
    allowed = [ZIP_ROOT + name for name in ZIP_MEMBERS]
    for name in found:
        kind = 'a DOL' if name.lower().endswith('.dol') else 'an unexpected'
        require(name in allowed, 'the ZIP holds %s member: %r' % (kind, name))
    require(len(found) == len(set(found)), 'the ZIP lists a member twice')
    for name in allowed:
        require(name in found, 'the ZIP lacks the member %r' % name)


def verify(directory):
    require_names(directory, ASSETS)
    require_released_dol(read(directory / DOL))
    require(read(directory / NOTICE) == notice(), NOTICE + ' differs from the notice this checkout builds')
    require_zip_members(read(directory / ZIP))
    require(read(directory / SUMS) == sums(directory), SUMS + ' does not list the three other assets as they are')


def assemble(directory):
    require_names(directory, (ZIP,))
    image = read(ROOT / DOL_SOURCE)
    require_released_dol(image)
    for name, data in ((DOL, image), (NOTICE, notice())):
        with open(directory / name, 'xb') as stream:
            stream.write(data)
    with open(directory / SUMS, 'xb') as stream:
        stream.write(sums(directory))
    verify(directory)


def compare(first, second):
    require_names(first, ASSETS)
    require_names(second, ASSETS)
    for name in sorted(ASSETS):
        require(read(first / name) == read(second / name),
                '%s differs between %r and %r' % (name, first.name, second.name))


def write_zip(path, members):
    with zipfile.ZipFile(path, 'w') as archive:
        for name in members:
            archive.writestr(ZIP_ROOT + name, 'synthetic\n')


def flipped(data):
    return data[:-1] + bytes((data[-1] ^ 1,))


def plant(directory, name, data):
    """Write data as name, with a SHA256SUMS that agrees: the sums alone must not be what refuses it."""
    (directory / name).write_bytes(data)
    (directory / SUMS).write_bytes(sums(directory))


def rezip(directory, members):
    write_zip(directory / ZIP, members)
    (directory / SUMS).write_bytes(sums(directory))


def drop_row(directory):
    rows = read(directory / SUMS).splitlines(keepends=True)
    (directory / SUMS).write_bytes(b''.join(rows[1:]))


# (fault, how it is planted in a copy of a good set, the words only its refusal holds)
FAULTS = (
    ('a second DOL file', lambda d: shutil.copyfile(d / DOL, d / 'second.dol'), "unexpected file 'second.dol'"),
    ('a missing notice', lambda d: (d / NOTICE).unlink(), "missing file 'ANARCH-NOTICE.txt'"),
    ('a changed DOL byte', lambda d: plant(d, DOL, flipped(read(d / DOL))), 'differs from the image recorded'),
    ('the slow test image as the game', lambda d: plant(d, DOL, read(ROOT / SLOW_DOL)), 'holds the test image'),
    ('a changed notice', lambda d: plant(d, NOTICE, read(d / NOTICE) + b'changed\n'),
     'differs from the notice this checkout builds'),
    ('a removed SHA256SUMS row', drop_row, 'does not list the three other assets'),
    ('a DOL inside the ZIP', lambda d: rezip(d, ZIP_MEMBERS + ('game.dol',)), 'the ZIP holds a DOL member'),
    ('another member inside the ZIP', lambda d: rezip(d, ZIP_MEMBERS + ('notes.txt',)),
     'the ZIP holds an unexpected member'),
    ('a ZIP without one member', lambda d: rezip(d, ZIP_MEMBERS[1:]), 'the ZIP lacks the member'),
)
# The last fault is between two sets: compare, not verify, must refuse it.
COMPARE_FAULT = ('one changed byte between two sets', lambda d: (d / ZIP).write_bytes(flipped(read(d / ZIP))),
                 'differs between')


def run_self(*arguments):
    return subprocess.run([sys.executable, '-I', str(Path(__file__).resolve()), *map(str, arguments)],
                          capture_output=True, text=True, timeout=60)


def self_test():
    passed = 'RELEASE_ASSETS_PASS files=%d\n' % len(ASSETS)
    with tempfile.TemporaryDirectory(prefix='gamecubicle-release-') as scratch:
        clean, copied = Path(scratch) / 'clean', Path(scratch) / 'copied'
        clean.mkdir()
        write_zip(clean / ZIP, ZIP_MEMBERS)
        ran = run_self('assemble', clean)
        require(ran.returncode == 0 and ran.stdout == passed, 'self-test: the good set does not assemble: ' + ran.stderr)
        shutil.copytree(clean, copied)
        ran = run_self('compare', clean, copied)
        require(ran.returncode == 0 and ran.stdout == passed, 'self-test: two equal sets differ: ' + ran.stderr)
        cases = (*FAULTS, COMPARE_FAULT)
        for number, (fault, damage, words) in enumerate(cases):
            case = Path(scratch) / str(number)
            shutil.copytree(clean, case)
            damage(case)
            ran = run_self('compare', clean, case) if number == len(FAULTS) else run_self('verify', case)
            lines = ran.stderr.splitlines()
            require(ran.returncode == 1 and not ran.stdout and len(lines) == 1
                    and lines[0].startswith('release_assets: ')
                    and [other for _, _, other in cases if other in lines[0]] == [words],
                    'self-test: %s is not refused with its own message: %r' % (fault, ran.stderr or ran.stdout))
    print('RELEASE_ASSETS_SELF_TEST_PASS cases=%d' % len(cases))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--self-test', action='store_true')
    what = parser.add_subparsers(dest='command')
    for command, directories in (('assemble', ('directory',)), ('verify', ('directory',)),
                                 ('compare', ('first', 'second'))):
        sub = what.add_parser(command)
        for name in directories:
            sub.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.self_test == bool(args.command):
        parser.error('one command or --self-test is required')
    if args.self_test:
        return self_test()
    try:
        if args.command == 'compare':
            compare(args.first.resolve(), args.second.resolve())
        else:
            {'assemble': assemble, 'verify': verify}[args.command](args.directory.resolve())
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        require(False, 'refused: %r' % error)
    print('RELEASE_ASSETS_PASS files=%d' % len(ASSETS))


if __name__ == '__main__':
    main()
