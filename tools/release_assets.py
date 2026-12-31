#!/usr/bin/env python3
"""The release asset set: the core-only ZIP, the Anarch game image, its notice and SHA256SUMS.

  assemble DIR   DIR holds the core ZIP alone; add anarch.dol, ANARCH-NOTICE.txt and SHA256SUMS, then verify
  verify DIR     DIR holds exactly the four assets and each agrees with this checkout
  compare A B    two directories hold the same four assets, byte for byte

anarch.dol is the only DOL that is ever released. Its digest comes from fixtures/anarch/record.json and the notice is
built from the checkout this file belongs to. Stdlib only."""
import argparse, hashlib, io, json, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZIP = 'gamecubicle-core-preview-linux-x86_64.zip'
DOL = 'anarch.dol'
NOTICE = 'ANARCH-NOTICE.txt'
SUMS = 'SHA256SUMS'
ASSETS = (ZIP, DOL, NOTICE, SUMS)
RECORD = 'fixtures/anarch/record.json'
DOL_SOURCE = 'fixtures/anarch/anarch.dol'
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_subparsers(dest='command', required=True)
    for command, directories in (('assemble', ('directory',)), ('verify', ('directory',)),
                                 ('compare', ('first', 'second'))):
        sub = what.add_parser(command)
        for name in directories:
            sub.add_argument(name, type=Path)
    args = parser.parse_args()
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
