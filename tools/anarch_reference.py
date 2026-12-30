#!/usr/bin/env python3
"""Expected frames and committed guest images of the Anarch game.

  --table [--tape PATH --out PATH]   build tests/anarch_host.c with the system compiler (CC, else cc) and write the
                                     expected table for a tape; opens no DOL
  --record [--archive PATH]          local, needs the pinned producer: build both DOLs from two directories, scan
                                     them, write them and the record
  --verify [--archive PATH]          local, needs the pinned producer: rebuild both DOLs and the table and compare
                                     bytes with the committed files and the record

The expected table comes from the host build alone. The DOL recipe, scan and conversion are those of the developer
kit (tools/devkit_build.py, devkit_scan.py, devkit_dol.py)."""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devkit_build, devkit_dol, devkit_scan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TAPE = ROOT / 'fixtures/anarch/tape.txt'
TABLE = ROOT / 'fixtures/anarch/expected.tsv'
RECORD = ROOT / 'fixtures/anarch/record.json'
SCHEMA = 'gamecubicle.anarch-admission.v1'
SOURCES = ['games/anarch/anarch.c', 'devkit/platform.c', 'devkit/libc.c']
GAME_DIR = 'third_party/anarch'
HEADERS = ['constants.h', 'game.h', 'images.h', 'levels.h', 'palette.h', 'raycastlib.h', 'settings.h', 'texts.h']
# The committed images with their defines. ANARCH_SLOW_FRAME plants one frame longer than two fields.
DOLS = {'fixtures/anarch/anarch.dol': (), 'fixtures/anarch/anarch-slow.dol': ('ANARCH_SLOW_FRAME=40',)}
HOST_FLAGS = ['-std=c99', '-O2', '-w', '-funsigned-char']
TAPE_LIMIT = 256 * 1024
TABLE_LIMIT = 2 * 1024 * 1024
TABLE_HEADER = ('# Expected frames of the Anarch game, drawn by the host build (tests/anarch_host.c).\n'
                '# Written by tools/anarch_reference.py --table; never edited by hand,'
                ' never taken from an emulated run.\n'
                '# segment\tframe\tdigest\tstate\tlevel\tweapon\thealth\n')


def fail(msg):
    raise SystemExit('anarch_reference: ' + msg)


def require(ok, msg):
    if not ok:
        fail(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_bounded(path, limit):
    require(Path(path).is_file(), 'missing file ' + str(path))
    with open(path, 'rb') as f:
        data = f.read(limit + 1)
    require(len(data) <= limit, 'oversized file ' + str(path))
    return data


def segment_names(tape):
    """The names of the "= name" lines; the host program validates the whole tape."""
    text = read_bounded(tape, TAPE_LIMIT)
    names = [line[2:].decode('ascii', errors='replace') for line in text.split(b'\n') if line.startswith(b'= ')]
    require(names, 'the tape names no segment')
    return names


def host_table(tape):
    """Build the host program in a temporary directory, run it once per segment, return the table bytes."""
    names = segment_names(tape)
    with tempfile.TemporaryDirectory(prefix='gamecubicle-anarch-') as tmp:
        program = Path(tmp) / 'anarch_host'
        argv = [os.environ.get('CC') or 'cc', *HOST_FLAGS, '-iquote', str(ROOT / 'devkit/include'),
                '-I', str(ROOT / GAME_DIR), str(ROOT / 'tests/anarch_host.c'), '-o', str(program)]
        built = subprocess.run(argv, cwd=tmp, capture_output=True, timeout=300)
        require(built.returncode == 0, 'the host build failed:\n' + built.stderr.decode(errors='replace')[:4000])
        rows = [TABLE_HEADER.encode()]
        for name in names:
            ran = subprocess.run([str(program), str(Path(tape).resolve()), name], cwd=tmp, capture_output=True,
                                 timeout=600)
            require(ran.returncode == 0, 'the host run failed: ' + ran.stderr.decode(errors='replace')[:4000])
            rows.append(ran.stdout)
    table = b''.join(rows)
    require(len(table) <= TABLE_LIMIT, 'the table is too large')
    return table


def copy_tree(dst):
    devkit_build.copy_kit(dst)
    for rel in ['games/anarch/anarch.c'] + [GAME_DIR + '/' + name for name in HEADERS]:
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)


def build_images(archive):
    """{repository path: DOL bytes}, each image built in two copied trees at different depths and scanned."""
    images = {}
    with devkit_build.producer(archive) as (zig, env, work):
        trees = [work / 'a', work / 'deeper/than/a/b']
        for tree in trees:
            copy_tree(tree)
        for rel, defines in DOLS.items():
            built = []
            for n, tree in enumerate(trees):
                elf = work / ('%d-%s.elf' % (n, Path(rel).stem))
                devkit_build.build(zig, env, work, tree, [tree / s for s in SOURCES], elf, 'O2', defines,
                                   includes=[str(tree / GAME_DIR)])
                # The same order as the kit: a DOL is converted only from a scanned ELF.
                try:
                    devkit_scan.scan_file(elf)
                    built.append(devkit_dol.convert(elf.read_bytes())[0])
                except (devkit_scan.Refused, devkit_dol.Refused) as e:
                    fail('refused %s: %s' % (rel, e))
            require(built[0] == built[1], 'bytes differ between working directories: ' + rel)
            require(len(built[0]) <= devkit_build.DOL_LIMIT, 'oversized image ' + rel)
            try:
                devkit_scan.scan_dol(built[0], devkit_scan.admitted_keys(7))
            except devkit_scan.Refused as e:
                fail('refused %s: %s' % (rel, e))
            images[rel] = built[0]
    return images


def make_record(images):
    def digest_of(path, limit):
        return {path.relative_to(ROOT).as_posix(): sha(read_bounded(path, limit))}

    return {'schema': SCHEMA, 'dols': {rel: sha(image) for rel, image in images.items()},
            'tape': digest_of(TAPE, TAPE_LIMIT), 'table': digest_of(TABLE, TABLE_LIMIT)}


def write_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + '.part')
    part.write_bytes(data)
    os.replace(part, path)


def cmd_table(tape, out):
    table = host_table(tape)
    write_file(Path(out).resolve(), table)
    rows = sum(1 for line in table.split(b'\n') if line and not line.startswith(b'#'))
    print('ANARCH_TABLE rows=%d' % rows)


def cmd_record(archive):
    images = build_images(archive)
    for rel, image in images.items():
        write_file(ROOT / rel, image)
    write_file(RECORD, (json.dumps(make_record(images), indent=2, sort_keys=True) + '\n').encode())
    print('ANARCH_RECORD ' + ' '.join('%s=%d' % (Path(rel).name, len(image)) for rel, image in images.items()))


def cmd_verify(archive):
    require(host_table(TAPE) == read_bounded(TABLE, TABLE_LIMIT), 'the rebuilt table differs from the committed one')
    images = build_images(archive)
    for rel, image in images.items():
        require(read_bounded(ROOT / rel, devkit_build.DOL_LIMIT) == image, 'rebuilt bytes differ from ' + rel)
    require(json.loads(read_bounded(RECORD, TAPE_LIMIT)) == make_record(images),
            'the record differs from the rebuilt files')
    print('ANARCH_VERIFY_PASS dols=%d' % len(images))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument('--table', action='store_true')
    what.add_argument('--record', action='store_true')
    what.add_argument('--verify', action='store_true')
    parser.add_argument('--tape')
    parser.add_argument('--out')
    parser.add_argument('--archive', default=str(devkit_build.DEFAULT_ARCHIVE))
    args = parser.parse_args()
    require(args.table or (args.tape is None and args.out is None), '--tape and --out belong to --table')
    if args.table:
        # Another tape never overwrites the committed table.
        require(args.tape is None or args.out is not None, '--tape needs --out')
        cmd_table(args.tape or TAPE, args.out or TABLE)
    elif args.record:
        cmd_record(args.archive)
    else:
        cmd_verify(args.archive)


if __name__ == '__main__':
    main()
