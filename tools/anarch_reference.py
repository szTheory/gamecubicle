#!/usr/bin/env python3
"""Expected frames, committed guest images and admission record of the Anarch game.

  --table [--tape PATH --out PATH]   build tests/anarch_host.c with the system compiler (CC, else cc) and write the
                                     expected table for a tape; opens no DOL
  --check                            offline, no compiler: third_party/anarch is the pinned upstream files and the
                                     provenance note; every recorded digest, both images, the tape, both tables and
                                     their builders agree with fixtures/anarch/record.json; the table reaches its
                                     milestones
  --check-table                      needs a host compiler, no producer: the rebuilt table is the committed one; every
                                     mapped button and the main stick change the expected frames of the coverage and
                                     controls segments as they should, and right, R and the stick right change nothing
                                     on the level-done screen; a malformed tape is refused by the host program
  --self-test                        offline, no compiler; proves --check reports planted faults, each with its own
                                     message, on a temporary copy of the committed files
  --record [--archive PATH]          local, needs the pinned producer: build both DOLs from two directories, scan
                                     them, write them and the record
  --verify [--archive PATH]          local, needs the pinned producer: rebuild both DOLs and the table, compare bytes
                                     with the committed files, then check

The expected tables come from the host build alone: the table here, and fixtures/anarch/xrgb.tsv, the colour frames
of the libretro core, which tools/anarch_xrgb.py writes and checks. The DOL recipe, scan and conversion are those of
the developer kit (tools/devkit_build.py, devkit_scan.py, devkit_dol.py)."""
import argparse, copy, hashlib, itertools, json, os, re, shutil, struct, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devkit_build, devkit_dol, devkit_scan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TAPE_REL = 'fixtures/anarch/tape.txt'
TABLE_REL = 'fixtures/anarch/expected.tsv'
RECORD_REL = 'fixtures/anarch/record.json'
TAPE = ROOT / TAPE_REL
TABLE = ROOT / TABLE_REL
RECORD = ROOT / RECORD_REL
SCHEMA = 'gamecubicle.anarch-admission.v1'

GAME_DIR = 'third_party/anarch'
NOTE = GAME_DIR + '/PROVENANCE.md'
UPSTREAM = {'url': 'https://gitlab.com/drummyfish/anarch', 'commit': '6f90562161200682459e772f1dacb747f23c5f95',
            'tree': '894d653e863d7dec7f198fe4a1fff7bd06715293', 'license': 'CC0-1.0'}
# SHA-256 of each vendored file at that commit. These are pins: --record never takes them from the files.
UPSTREAM_FILES = {
    'LICENSE': 'a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499',
    'constants.h': '795aa5ba5570d09557d95d27141408a9f0783140dbf3660a91b971765351d3e5',
    'game.h': '26ab105c4c77cf0c13b9fbadc399d55678398f0d4da19b0e99b9c1fbc3d4c5a2',
    'images.h': 'd97a931b1d0c40a7434cd0e05f1b36200c81d1b9680cc97addaec40223a7ead3',
    'levels.h': '1dd3db21a8c1277762dba71fa4344ae713d681a29b0f6cb1b0892f5b9de140db',
    'palette.h': 'df04389530c60492f66e2fea76a0ca069caa217a57c623ada78eaf930d429fa3',
    'raycastlib.h': '88887430a029d9fb5eaf89e5e6fac5d5748ddd4ff0fbc98b7c2f05265bb04a8c',
    'settings.h': '214fd56147cc50e095abeabf4dd40fc37eabd6b64cd56dcf3491e003a44ab351',
    'texts.h': '8d27a16062e374fe1f3121e361c612d86791267cdf4d634e2541e6969f854456',
}
HEADERS = [name for name in UPSTREAM_FILES if name.endswith('.h')]
ASSET_HEADERS = ['images.h', 'levels.h', 'palette.h', 'texts.h']

SOURCES = ['games/anarch/anarch.c', 'devkit/platform.c', 'devkit/libc.c']
# Every project file the image is built from: the sources, the kit start file and link script, and the kit headers.
PROJECT_SOURCES = SOURCES + ['devkit/start.s', 'devkit/link.ld', 'devkit/include/gc_platform.h',
                             'devkit/include/gc_result.h', 'devkit/include/stddef.h', 'devkit/include/stdint.h',
                             'devkit/include/stdlib.h', 'devkit/include/string.h']
HOST_SOURCE = 'tests/anarch_host.c'  # with games/anarch/anarch.c, what draws the expected frames
# The colour frames of the libretro core: the tool writes its table from the pictures of its host program, which includes
# HOST_SOURCE. Both are recorded here; the tool's --check rebuilds the table.
XRGB_TABLE_REL = 'fixtures/anarch/xrgb.tsv'
XRGB_BUILDERS = ['tools/anarch_xrgb.py', 'tests/anarch_xrgb_host.c']
GAME_DOL = 'fixtures/anarch/anarch.dol'
SLOW_DOL = 'fixtures/anarch/anarch-slow.dol'
# The committed images with their defines. ANARCH_SLOW_FRAME plants one frame longer than two fields.
DOLS = {GAME_DOL: (), SLOW_DOL: ('ANARCH_SLOW_FRAME=40',)}
HOST_FLAGS = ['-std=c99', '-O2', '-w', '-funsigned-char']

SOURCE_LIMIT = 1 << 20
RECORD_LIMIT = 64 * 1024
TAPE_LIMIT = 256 * 1024
TABLE_LIMIT = 2 * 1024 * 1024
LIMITS = dict({rel: SOURCE_LIMIT for rel in [NOTE, *PROJECT_SOURCES, HOST_SOURCE, *XRGB_BUILDERS]},
              **{rel: devkit_build.DOL_LIMIT for rel in DOLS},
              **{TAPE_REL: TAPE_LIMIT, TABLE_REL: TABLE_LIMIT, XRGB_TABLE_REL: TABLE_LIMIT})
SEGMENT_LIMIT = 16
FRAME_LIMIT = 16384
BUTTON_MASK = 0x1F7F  # GC_BUTTON_MASK of devkit/include/gc_platform.h
# The twelve GC_BUTTON_ bits of that header; the game maps every one.
BUTTONS = (('left', 0x0001), ('right', 0x0002), ('down', 0x0004), ('up', 0x0008), ('Z', 0x0010), ('R', 0x0020),
           ('L', 0x0040), ('A', 0x0100), ('B', 0x0200), ('X', 0x0400), ('Y', 0x0800), ('Start', 0x1000))
STICK_DEAD = 40  # games/anarch/anarch.c: an axis counts once it is more than this from 0x80
# (name, the D-pad bit it stands for, its axis in a tape entry, the sign of its offset from 0x80)
STICK_DIRECTIONS = (('right', 0x0002, 1, 1), ('left', 0x0001, 1, -1), ('up', 0x0008, 2, 1), ('down', 0x0004, 2, -1))
# What the table must reach, in this order: (name, game state, level or None). The states are those of game.h.
# tests/anarch_api.c holds the same list.
MILESTONES = {
    'coverage': (('menu', 8, None), ('level start', 7, None), ('playing', 1, None), ('level 0 exit', 2, 0),
                 ('level 1 start', 7, 1), ('level 1 playing', 1, 1), ('death', 3, None), ('restart', 1, None)),
    'controls': (('playing', 1, None), ('map', 6, None), ('playing after the map', 1, None),
                 ('menu after playing', 8, None), ('playing after the menu', 1, None)),
}
WEAPON_CHANGES = 2  # between two playing frames of the coverage segment
# One segment per level. Each must hold this many frames of play on its level, with A held in some of them.
LEVEL_SEGMENTS = tuple('level%d' % level for level in range(10))
LEVEL_PLAYING = 60
# The picture buffers are at the start of bss and the display takes a 24-bit address: bss ends below 16 MiB.
BSS_END = 0x81000000
# A home or temporary directory has no place in a public file.
PRIVATE_PATH = re.compile(r'~/|/(Users|home|root|private/tmp|private/var|var/folders|tmp)/')
TABLE_HEADER = ('# Expected frames of the Anarch game, drawn by the host build (tests/anarch_host.c).\n'
                '# Written by tools/anarch_reference.py --table; never edited by hand,'
                ' never taken from an emulated run.\n'
                '# segment\tframe\tdigest\tstate\tlevel\tweapon\thealth\n')


class Refused(Exception):
    pass


def fail(msg):
    raise SystemExit('anarch_reference: ' + msg)


def require(ok, msg):
    if not ok:
        fail(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(root, rel, limit):
    """(bytes, None) of a regular file under root, or (None, why it is not taken)."""
    path = Path(root) / rel
    if path.is_symlink() or not path.is_file():
        return None, 'missing file ' + rel
    with open(path, 'rb') as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        return None, 'oversized file ' + rel
    return data, None


def read_bounded(path, limit):
    """The bytes of a path given on the command line or committed; relative paths are from the working directory."""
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


def build_host(tmp):
    """The host program, compiled into the temporary directory tmp."""
    program = Path(tmp) / 'anarch_host'
    argv = [os.environ.get('CC') or 'cc', *HOST_FLAGS, '-iquote', str(ROOT / 'devkit/include'),
            '-I', str(ROOT / GAME_DIR), str(ROOT / HOST_SOURCE), '-o', str(program)]
    built = subprocess.run(argv, cwd=tmp, capture_output=True, timeout=300)
    require(built.returncode == 0, 'the host build failed:\n' + built.stderr.decode(errors='replace')[:4000])
    return program


def run_host(program, tape, name):
    """The finished process of one segment of the tape."""
    return subprocess.run([str(program), str(Path(tape).resolve()), name], cwd=program.parent, capture_output=True,
                          timeout=600)


def run_table(program, tape):
    """The table bytes of a tape: the host program runs once per segment."""
    rows = [TABLE_HEADER.encode()]
    for name in segment_names(tape):
        ran = run_host(program, tape, name)
        require(ran.returncode == 0, 'the host run failed: ' + ran.stderr.decode(errors='replace')[:4000])
        rows.append(ran.stdout)
    table = b''.join(rows)
    require(len(table) <= TABLE_LIMIT, 'the table is too large')
    return table


def host_table(tape):
    """Build the host program in a temporary directory, run it once per segment, return the table bytes."""
    with tempfile.TemporaryDirectory(prefix='gamecubicle-anarch-') as tmp:
        return run_table(build_host(tmp), tape)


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


def text_lines(data, kind):
    if not data.endswith(b'\n') or b'\0' in data:
        raise Refused(kind + ': empty, without a final newline, or with a NUL byte')
    return data[:-1].split(b'\n')


def need(ok, kind, number, why):
    if not ok:
        raise Refused('%s line %d: %s' % (kind, number, why))


def parse_tape(data):
    """[(segment name, [(buttons, stick x, stick y, no pad), ...])] by the grammar of tests/anarch_host.c."""
    segments, frames = [], 0
    for number, line in enumerate(text_lines(data, 'tape'), 1):
        if line.startswith(b'#'):
            continue
        if line.startswith(b'='):
            need(re.fullmatch(rb'= [a-z0-9]{1,31}', line), 'tape', number, 'bad segment name')
            name = line[2:].decode()
            need(len(segments) < SEGMENT_LIMIT, 'tape', number, 'too many segments')
            need(all(name != other for other, _ in segments), 'tape', number, 'segment name used twice')
            segments.append((name, []))
            continue
        need(segments, 'tape', number, 'frames before the first segment')
        field = line.split(b' ')
        need(len(field) in (2, 4) and re.fullmatch(rb'[0-9]{1,9}', field[0]) and int(field[0]) > 0,
             'tape', number, 'bad count or field count')
        if field[1:] == [b'none']:
            entry = (0, 0x80, 0x80, True)
        else:
            need(re.fullmatch(rb'[0-9a-f]{4}', field[1]), 'tape', number, 'buttons are not four lowercase hex digits')
            need(not int(field[1], 16) & ~BUTTON_MASK, 'tape', number, 'reserved button bit')
            need(all(re.fullmatch(rb'[0-9a-f]{2}', f) for f in field[2:]), 'tape', number, 'bad stick bytes')
            x, y = (int(field[2], 16), int(field[3], 16)) if len(field) == 4 else (0x80, 0x80)
            entry = (int(field[1], 16), x, y, False)
        frames += int(field[0])
        need(frames <= FRAME_LIMIT, 'tape', number, 'too many frames')
        segments[-1][1].extend([entry] * int(field[0]))
    if not segments:
        raise Refused('tape: no segment')
    for name, entries in segments:
        if len(entries) < 2 or entries[0] != entries[1]:
            raise Refused('tape: segment %s does not start with two equal frames' % name)
    return segments


def parse_table(data, segments):
    """[(segment, frame, digest, state, level, weapon, health)]: exactly the frames of the tape, in order."""
    want = [(name, i) for name, entries in segments for i in range(len(entries))]
    rows = []
    for number, line in enumerate(text_lines(data, 'table'), 1):
        if line.startswith(b'#'):
            continue
        field = line.split(b'\t')
        need(len(field) == 7, 'table', number, 'not seven fields')
        need(len(rows) < len(want), 'table', number, 'more rows than the tape has frames')
        name, frame = want[len(rows)]
        need(field[0] == name.encode() and field[1] == b'%d' % frame, 'table', number,
             "the row is not the tape's next frame")
        need(re.fullmatch(rb'[0-9a-f]{16}', field[2]), 'table', number, 'bad digest')
        need(all(re.fullmatch(rb'[0-9]{1,9}', f) for f in field[3:]), 'table', number, 'bad number')
        rows.append((name, frame, field[2].decode(), *(int(f) for f in field[3:])))
    if len(rows) != len(want):
        raise Refused('table: fewer rows than the tape has frames')
    return rows


def milestone_errors(rows, segments):
    """The first milestone each segment of the parsed table does not reach, too few weapon changes, and each level
    segment without enough play or without firing."""
    errors = []
    for segment, wanted in MILESTONES.items():
        at = iter([row for row in rows if row[0] == segment])
        for name, state, level in wanted:
            # any() stops at the match, so the next milestone is looked for after it.
            if not any(row[3] == state and level in (None, row[4]) for row in at):
                errors.append('table: segment %s lacks the milestone "%s"' % (segment, name))
                break
    coverage = [row for row in rows if row[0] == 'coverage']
    changes = sum(a[3] == b[3] == 1 and a[5] != b[5] for a, b in zip(coverage, coverage[1:]))
    if changes < WEAPON_CHANGES:
        errors.append('table: segment coverage lacks the milestone "two weapon changes while playing"')
    entries = dict(segments)
    fire = dict(BUTTONS)['A']
    for level, segment in enumerate(LEVEL_SEGMENTS):
        playing = [row[1] for row in rows if row[0] == segment and row[3] == 1 and row[4] == level]
        if len(playing) < LEVEL_PLAYING or not any(entries[segment][frame][0] & fire for frame in playing):
            errors.append('table: segment %s lacks the milestone "%d frames of play on its level with A held in some"'
                          % (segment, LEVEL_PLAYING))
    return errors


def vendored_errors(root):
    """Why third_party/anarch is not exactly the pinned upstream files and the provenance note."""
    directory = Path(root) / GAME_DIR
    names = [*UPSTREAM_FILES, Path(NOTE).name]
    present = sorted(p.name for p in directory.iterdir()) if directory.is_dir() else []
    errors = ['extra file %s/%s' % (GAME_DIR, name) for name in present if name not in names]
    for name in names:
        rel = GAME_DIR + '/' + name
        data, problem = load(root, rel, SOURCE_LIMIT)
        if problem:
            errors.append(problem)
        elif name in UPSTREAM_FILES and sha(data) != UPSTREAM_FILES[name]:
            errors.append('changed %s: not the bytes of upstream commit %s' % (rel, UPSTREAM['commit'][:7]))
    return errors


def read_files(root):
    """({repository path: bytes} of the recorded files, messages for those that cannot be taken). What lies in
    third_party/anarch is reported by vendored_errors."""
    files, errors = {}, []
    for rel, limit in LIMITS.items():
        data, problem = load(root, rel, limit)
        if not problem:
            files[rel] = data
        elif not rel.startswith(GAME_DIR + '/'):
            errors.append(problem)
    return files, errors


def make_record(files):
    """The record of these file contents. A file that is not given is recorded as None, which equals nothing."""
    def digests(paths):
        return {rel: sha(files[rel]) if rel in files else None for rel in paths}

    return {
        'schema': SCHEMA,
        'profile': 7,
        'picture': {'game': '160x120', 'buffer': '320x240', 'ray_subsample': 2, 'frames_per_second': 30},
        'claim': 'model time against this core; hardware-unverified',
        'upstream': dict(UPSTREAM, files={GAME_DIR + '/' + name: digest for name, digest in UPSTREAM_FILES.items()},
                         provenance=digests([NOTE])),
        'project_sources': digests(PROJECT_SOURCES),
        'tools': {'producer': devkit_build.pinned(), 'flags': devkit_build.flag_record(), 'optimization': 'O2',
                  'includes': [GAME_DIR], 'defines': {rel: list(defines) for rel, defines in DOLS.items()}},
        'assets': {'files': [GAME_DIR + '/' + name for name in ASSET_HEADERS], 'license': UPSTREAM['license'],
                   'origin': 'The images, levels, texts and palette are the ones in these upstream headers,'
                             ' under the upstream CC0.'},
        'generated': {
            'dols': digests(DOLS),
            'test_images': {SLOW_DOL: 'A test image with one planted slow frame; never part of a release.'},
            'tape': digests([TAPE_REL]),
            'table': digests([TABLE_REL, XRGB_TABLE_REL]),
            'table_origin': 'Built on the host from games/anarch/anarch.c, the upstream headers and the table builders;'
                            ' never taken from an emulated run or the libretro core.',
            'table_builder': digests([HOST_SOURCE, *XRGB_BUILDERS]),
        },
        'redistribution': 'The owner approved on 2026-12-28 publishing the pinned source, its license and the game'
                          ' file built from it, once the checks pass.',
    }


def record_differences(want, got, where=()):
    """A message for every place where the record got is not want. A None in want is a file already reported."""
    if want is None:
        return
    if isinstance(want, dict) and isinstance(got, dict):
        for key in sorted(set(want) | set(got)):
            if key not in got:
                yield 'the record lacks ' + ' / '.join((*where, key))
            elif key not in want:
                yield 'the record has an unknown entry ' + ' / '.join((*where, key))
            else:
                yield from record_differences(want[key], got[key], (*where, key))
    elif want != got:
        # A file digest is the value under the file's path.
        if isinstance(want, str) and re.fullmatch(r'[0-9a-f]{64}', want) and '/' in where[-1]:
            yield 'digest mismatch ' + where[-1]
        else:
            yield 'the record differs at ' + (' / '.join(where) or 'the top')


def image_errors(files):
    """Both images pass the profile 7 scan, keep bss below 16 MiB and are not the same bytes."""
    errors = []
    keys = devkit_scan.admitted_keys(7)
    for rel in DOLS:
        if rel not in files:
            continue
        try:
            devkit_scan.scan_dol(files[rel], keys)
        except devkit_scan.Refused as e:
            errors.append('scan refused %s: %s' % (rel, e))
            continue
        address, size = struct.unpack_from('>II', files[rel], 0xD8)
        if not (size and 0x80000000 <= address and address + size <= BSS_END):
            errors.append('%s: bss of %d bytes at 0x%08x does not lie in the first 16 MiB' % (rel, size, address))
    if GAME_DOL in files and files.get(GAME_DOL) == files.get(SLOW_DOL):
        errors.append('the two images are the same bytes: %s holds no slow frame' % SLOW_DOL)
    return errors


def validate(record, root):
    """Every way the files under root and the record disagree, as messages; empty when they agree."""
    files, errors = read_files(root)
    errors = vendored_errors(root) + errors
    errors += record_differences(make_record(files), record)
    errors += image_errors(files)
    try:
        if TAPE_REL in files:
            segments = parse_tape(files[TAPE_REL])
            if TABLE_REL in files:
                errors += milestone_errors(parse_table(files[TABLE_REL], segments), segments)
    except Refused as e:
        errors.append(str(e))
    for label, text in (('the record', json.dumps(record)), (NOTE, files.get(NOTE, b'').decode(errors='replace'))):
        if PRIVATE_PATH.search(text):
            errors.append('a home or temporary path in ' + label)
    return errors


def load_record(root):
    data, problem = load(root, RECORD_REL, RECORD_LIMIT)
    require(not problem, problem)
    try:
        return json.loads(data)
    except (ValueError, RecursionError):
        fail('the record is not JSON')


def require_valid(record, root, what):
    errors = validate(record, root)
    require(not errors, what + ': ' + '; '.join(errors))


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


def cmd_check():
    require_valid(load_record(ROOT), ROOT, 'check failed')
    segments = parse_tape(read_bounded(TAPE, TAPE_LIMIT))
    print('ANARCH_REFERENCE_PASS files=%d frames=%d segments=%d'
          % (len(UPSTREAM_FILES), sum(len(entries) for _, entries in segments), len(segments)))


def tape_text(segments):
    """The tape of parsed segments, run-length encoded."""
    lines = []
    for name, entries in segments:
        lines.append('= ' + name)
        for (buttons, x, y, none), run in itertools.groupby(entries):
            count = sum(1 for _ in run)
            lines.append('%d none' % count if none else '%d %04x %02x %02x' % (count, buttons, x, y))
    return ('\n'.join(lines) + '\n').encode()


def centred(entry, direction, low, high, press=False):
    """The entry with its stick offset in this direction, if it is from low to high, moved to the centre; press also
    holds the D-pad button of the direction."""
    _, bit, axis, sign = direction
    if not low <= (entry[axis] - 0x80) * sign <= high:
        return entry
    changed = list(entry)
    changed[axis] = 0x80
    if press:
        changed[0] |= bit
    return tuple(changed)


def held_through_removal(entries):
    """The entries with the pad never removed while a stick is deflected: what a guest that keeps the stick sees."""
    out = []
    for entry in entries:
        if entry[3] and out and (out[-1][1], out[-1][2]) != (0x80, 0x80):
            entry = out[-1]
        out.append(entry)
    return out


def cmd_check_table():
    committed = read_bounded(TABLE, TABLE_LIMIT)
    segments = parse_tape(read_bounded(TAPE, TAPE_LIMIT))
    missing = [name for name in MILESTONES if name not in dict(segments)]
    require(not missing, 'the tape lacks the segment ' + ', '.join(missing))
    entries = [entry for name, part in segments if name in MILESTONES for entry in part]
    with tempfile.TemporaryDirectory(prefix='gamecubicle-anarch-') as tmp:
        program = build_host(tmp)
        require(run_table(program, TAPE) == committed, 'the rebuilt table differs from the committed one')
        variant = Path(tmp) / 'variant.txt'

        def frames(change):
            """The host rows of the two segments after change(entries) on each of them."""
            variant.write_bytes(tape_text([(name, change(part)) for name, part in segments if name in MILESTONES]))
            return run_table(program, variant)

        def each(function):
            return frames(lambda part: [function(entry) for entry in part])

        base = frames(list)
        rows = [line for line in committed.split(b'\n')
                if line.split(b'\t')[0].decode(errors='replace') in MILESTONES]
        require(rows and all(line in base for line in rows), 'the rewritten tape does not draw the committed frames')
        variants = 0
        # Every mapped button is exercised: the frames change without it.
        for name, bit in BUTTONS:
            require(any(entry[0] & bit for entry in entries), 'the tape never holds ' + name)
            require(each(lambda entry: (entry[0] & ~bit, *entry[1:])) != base, 'removing %s changes nothing' % name)
            variants += 1

        # Past the dead zone the stick is the D-pad; inside it the stick is nothing.
        def as_dpad(entry):
            for direction in STICK_DIRECTIONS:
                entry = centred(entry, direction, STICK_DEAD + 1, 0x80, press=True)
            return entry

        def without_small(entry):
            for direction in STICK_DIRECTIONS:
                entry = centred(entry, direction, 1, STICK_DEAD)
            return entry

        require(each(as_dpad) == base, 'the D-pad does not draw what the stick draws past %d counts' % STICK_DEAD)
        variants += 1
        for direction in STICK_DIRECTIONS:
            require(any(centred(e, direction, 1, STICK_DEAD) != e for e in entries),
                    'the tape never holds the stick %s by %d counts or less' % (direction[0], STICK_DEAD))
        require(each(without_small) == base, 'a stick offset of %d counts or less moves something' % STICK_DEAD)
        variants += 1

        # The two comparisons above can fail: each threshold side is held where one count more or less would show.
        for direction in STICK_DIRECTIONS:
            name = direction[0]
            for offset, press in ((STICK_DEAD, True), (STICK_DEAD + 1, False)):
                require(each(lambda e: centred(e, direction, offset, offset, press)) != base,
                        'the stick %s at %d counts is not held where it would show' % (name, offset))
        require(frames(held_through_removal) != base,
                'no removal of the pad follows a held stick where keeping the stick would show')

        # On the level-done screen right, R and the stick right would call the save hook, so the platform file does not
        # report them there. From that screen until the tape holds left to leave it, the frames must be the same with
        # these three held nowhere and with all three held throughout. Left held there does show, so a button would.
        bit = dict(BUTTONS)
        coverage = dict(segments)['coverage']
        first = next((r[1] for r in parse_table(committed, segments) if r[0] == 'coverage' and r[3] == 2), None)
        require(first is not None, 'the table has no level-done frames')
        leave = next((i for i in range(first + 1, len(coverage)) if coverage[i][0] & bit['left']), None)
        require(leave is not None, 'the tape does not leave the level-done screen with left')
        drawn = TABLE_HEADER.encode() + b''.join(row + b'\n' for row in rows if row.startswith(b'coverage\t'))

        def on_done_screen(change):
            """The host table of the coverage segment after change(entry) on the frames polled on that screen; its
            first row was polled while still playing."""
            part = [change(entry) if first < i < leave else entry for i, entry in enumerate(coverage)]
            variant.write_bytes(tape_text([('coverage', part)]))
            return run_table(program, variant)

        def none_held(entry):
            return (entry[0] & ~(bit['right'] | bit['R']), min(entry[1], 0x80), *entry[2:])

        def all_held(entry):
            return (entry[0] | bit['right'] | bit['R'], 0xFF, *entry[2:])

        def left_held(entry):
            entry = none_held(entry)
            return (entry[0] | bit['left'], *entry[1:])

        require(on_done_screen(none_held) == drawn and on_done_screen(all_held) == drawn,
                'right, R or the stick right is reported on the level-done screen')
        require(on_done_screen(left_held) != drawn, 'no level-done frame is one where a held button would show')
        variants += 1

        variant.write_bytes(read_bounded(TAPE, TAPE_LIMIT) + b'3 zz00\n')
        ran = run_host(program, variant, segments[0][0])
        require(ran.returncode != 0 and b'malformed tape' in ran.stderr, 'the host program takes a malformed tape line')
    print('ANARCH_TABLE_PASS frames=%d variants=%d' % (sum(len(part) for _, part in segments), variants))


def flip_byte(path, at):
    data = bytearray(path.read_bytes())
    data[at] ^= 1
    path.write_bytes(bytes(data))


def record_image(tree, record, rel, image):
    (tree / rel).write_bytes(image)
    record['generated']['dols'][rel] = sha(image)


def append_tape(tree, record, line):
    """One more tape line with the new digest recorded, so that the parser answers and not the digest."""
    data = (tree / TAPE_REL).read_bytes() + line
    (tree / TAPE_REL).write_bytes(data)
    record['generated']['tape'][TAPE_REL] = sha(data)


def plant_refused_word(tree, record):
    image = (tree / GAME_DOL).read_bytes()
    first = int.from_bytes(image[:4], 'big')  # the file offset of the first text section
    lwarx = (0x7C601828).to_bytes(4, 'big')
    record_image(tree, record, GAME_DOL, image[:first] + lwarx + image[first + 4:])


def plant_table_digit(tree, record):
    lines = (tree / TABLE_REL).read_bytes().split(b'\n')
    at = next(i for i, line in enumerate(lines) if line and not line.startswith(b'#'))
    field = lines[at].split(b'\t')
    field[2] = (b'1' if field[2].startswith(b'0') else b'0') + field[2][1:]
    lines[at] = b'\t'.join(field)
    (tree / TABLE_REL).write_bytes(b'\n'.join(lines))


def plant_cut_before_level_done(tree, record):
    """Tape and table end the coverage segment just before the level-done screen, with their digests recorded."""
    lines = (tree / TABLE_REL).read_bytes().split(b'\n')
    cut = next(int(f[1]) for f in (line.split(b'\t') for line in lines) if f[0] == b'coverage' and f[3] == b'2')
    kept = [line for line in lines
            if not (line.startswith(b'coverage\t') and int(line.split(b'\t')[1]) >= cut)]
    segments = parse_tape((tree / TAPE_REL).read_bytes())
    tape = tape_text([(name, part[:cut] if name == 'coverage' else part) for name, part in segments])
    for kind, rel, data in (('tape', TAPE_REL, tape), ('table', TABLE_REL, b'\n'.join(kept))):
        (tree / rel).write_bytes(data)
        record['generated'][kind][rel] = sha(data)


# (name, what it plants in a copied tree or its record, what the one message must hold)
PLANTED = (
    ('one flipped byte in game.h', lambda tree, record: flip_byte(tree / GAME_DIR / 'game.h', 1000),
     ('changed %s/game.h' % GAME_DIR,)),
    ('an added sounds.h', lambda tree, record: (tree / GAME_DIR / 'sounds.h').write_bytes(b'/* planted */\n'),
     ('extra file %s/sounds.h' % GAME_DIR,)),
    ('a removed texts.h', lambda tree, record: (tree / GAME_DIR / 'texts.h').unlink(),
     ('missing file %s/texts.h' % GAME_DIR,)),
    ('a flipped byte in the game image', lambda tree, record: flip_byte(tree / GAME_DOL, -1),
     ('digest mismatch ' + GAME_DOL,)),
    ('a refused word with its digest recorded', plant_refused_word, ('scan refused ' + GAME_DOL, '0x7c601828')),
    ('a changed table digit', plant_table_digit, ('digest mismatch ' + TABLE_REL,)),
    ('a dropped record entry', lambda tree, record: record['project_sources'].pop('devkit/libc.c'),
     ('the record lacks project_sources / devkit/libc.c',)),
    ('a reserved button bit', lambda tree, record: append_tape(tree, record, b'1 2000\n'),
     ('tape line', 'reserved button bit')),
    ('a tape over the frame limit', lambda tree, record: append_tape(tree, record, b'%d 0000\n' % FRAME_LIMIT),
     ('tape line', 'too many frames')),
    ('a malformed tape line', lambda tree, record: append_tape(tree, record, b'3 zz00\n'),
     ('tape line', 'buttons are not four lowercase hex digits')),
    ('a flipped byte in the slow image', lambda tree, record: flip_byte(tree / SLOW_DOL, -1),
     ('digest mismatch ' + SLOW_DOL,)),
    ('a slow image whose define did not take',
     lambda tree, record: record_image(tree, record, SLOW_DOL, (tree / GAME_DOL).read_bytes()),
     ('the two images are the same bytes',)),
    ('a table cut before the level-done screen', plant_cut_before_level_done,
     ('segment coverage lacks the milestone "level 0 exit"',)),
    ('a changed colour table', lambda tree, record: flip_byte(tree / XRGB_TABLE_REL, -2),
     ('digest mismatch ' + XRGB_TABLE_REL,)),
    ('a changed colour table writer', lambda tree, record: flip_byte(tree / XRGB_BUILDERS[0], -2),
     ('digest mismatch ' + XRGB_BUILDERS[0],)),
    ('a changed colour host program', lambda tree, record: flip_byte(tree / XRGB_BUILDERS[1], -2),
     ('digest mismatch ' + XRGB_BUILDERS[1],)),
)


def cmd_self_test():
    record = load_record(ROOT)
    with tempfile.TemporaryDirectory(prefix='gamecubicle-anarch-') as tmp:
        clean = Path(tmp) / 'clean'
        shutil.copytree(ROOT / GAME_DIR, clean / GAME_DIR, symlinks=True)
        for rel in [*PROJECT_SOURCES, HOST_SOURCE, *XRGB_BUILDERS, *DOLS, TAPE_REL, TABLE_REL, XRGB_TABLE_REL]:
            (clean / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, clean / rel)
        require_valid(record, clean, 'self-test: the clean copy does not pass')
        messages = set()
        for number, (name, plant, words) in enumerate(PLANTED):
            tree = Path(tmp) / str(number)
            shutil.copytree(clean, tree, symlinks=True)
            planted = copy.deepcopy(record)
            plant(tree, planted)
            errors = validate(planted, tree)
            require(len(errors) == 1 and all(w in errors[0] for w in words) and errors[0] not in messages,
                    'self-test: %s: expected its own message with %r, got %r' % (name, words, errors))
            messages.add(errors[0])
    print('ANARCH_SELF_TEST_PASS mutants=%d' % len(messages))


def cmd_record(archive):
    errors = vendored_errors(ROOT)
    require(not errors, 'nothing recorded: ' + '; '.join(errors))
    try:
        parse_table(read_bounded(TABLE, TABLE_LIMIT), parse_tape(read_bounded(TAPE, TAPE_LIMIT)))
    except Refused as e:
        fail('nothing recorded: ' + str(e))
    images = build_images(archive)
    for rel, image in images.items():
        write_file(ROOT / rel, image)
    files, errors = read_files(ROOT)
    require(not errors, 'no record written: ' + '; '.join(errors))
    record = make_record(files)
    require_valid(record, ROOT, 'no record written')
    write_file(RECORD, (json.dumps(record, indent=2, sort_keys=True) + '\n').encode())
    print('ANARCH_RECORD ' + ' '.join('%s=%d' % (Path(rel).name, len(image)) for rel, image in images.items()))


def cmd_verify(archive):
    require(host_table(TAPE) == read_bounded(TABLE, TABLE_LIMIT), 'the rebuilt table differs from the committed one')
    images = build_images(archive)
    for rel, image in images.items():
        require(read_bounded(ROOT / rel, devkit_build.DOL_LIMIT) == image, 'rebuilt bytes differ from ' + rel)
    require_valid(load_record(ROOT), ROOT, 'the rebuilt files match, the record does not')
    print('ANARCH_VERIFY_PASS dols=%d' % len(images))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument('--table', action='store_true')
    what.add_argument('--check', action='store_true')
    what.add_argument('--check-table', action='store_true')
    what.add_argument('--self-test', action='store_true')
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
    elif args.check:
        cmd_check()
    elif args.check_table:
        cmd_check_table()
    elif args.self_test:
        cmd_self_test()
    elif args.record:
        cmd_record(args.archive)
    else:
        cmd_verify(args.archive)


if __name__ == '__main__':
    main()
