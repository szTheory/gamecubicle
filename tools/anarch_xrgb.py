#!/usr/bin/env python3
"""Expected XRGB8888 frames of the Anarch game, for the libretro core's public callbacks.

  --table      build tests/anarch_xrgb_host.c with the system compiler (CC, else cc), convert every frame of the
               tape's coverage and controls segments and write fixtures/anarch/xrgb.tsv
  --check      regenerate the table and require the committed one, byte for byte
  --self-test  known answers of the colour conversion; a converter with Cb and Cr swapped must fail them

The expectation comes from the host build alone: no emulator, libretro core or DOL is read. Every picture the host
program writes must first have the digest that the committed host table (fixtures/anarch/expected.tsv) holds for its
segment and frame."""
import argparse, itertools, os, subprocess, sys, tempfile
from multiprocessing import Pool
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import anarch_reference as reference  # noqa: E402

ROOT = reference.ROOT
HOST_SOURCE = ROOT / 'tests/anarch_xrgb_host.c'
TABLE_REL = 'fixtures/anarch/xrgb.tsv'
TABLE = ROOT / TABLE_REL
TABLE_LIMIT = 256 * 1024
SEGMENTS = ('coverage', 'controls')
WIDTH, HEIGHT = 320, 240
ROW_BYTES = WIDTH * 2
FRAME_BYTES = ROW_BYTES * HEIGHT
FNV_BASIS, FNV_PRIME, MASK = 0xcbf29ce484222325, 0x100000001b3, (1 << 64) - 1
WORKERS = 8
BLOCK = 32  # consecutive frames one worker takes, so that an unchanged picture is converted once
TABLE_HEADER = ('# Expected XRGB8888 frames of the Anarch game for the libretro core, from the host build'
                ' (tests/anarch_xrgb_host.c).\n'
                '# Written by tools/anarch_xrgb.py --table; never edited by hand, never taken from an emulator or'
                ' the libretro core.\n'
                '# xrgb is FNV-1a 64 over the 320x240 pixels in order, one step per pixel with its value'
                ' R*65536 + G*256 + B.\n'
                '# A frame with the pad removed is written as a pad with nothing held, which the game cannot tell'
                ' apart.\n'
                '# segment\tframe\tbuttons\tstick_x\tstick_y\txrgb\n')
# The known answers of --self-test.
COLOURS = (('red', (255, 0, 0)), ('green', (0, 255, 0)), ('blue', (0, 0, 255)), ('white', (255, 255, 255)),
           ('black', (0, 0, 0)), ('mid-grey', (128, 128, 128)))
TOLERANCE = 3


def fail(msg):
    raise SystemExit('anarch_xrgb: ' + msg)


def require(ok, msg):
    if not ok:
        fail(msg)


def clamp(value):
    return 0 if value < 0 else 255 if value > 255 else value


def rgb(y, cb, cr):
    """BT.601 studio-range YCbCr to RGB, as the XRGB8888 value without its X byte."""
    c, d, e = y - 16, cb - 128, cr - 128
    r = clamp((298 * c + 409 * e + 128) // 256)
    g = clamp((298 * c - 100 * d - 208 * e + 128) // 256)
    b = clamp((298 * c + 516 * d + 128) // 256)
    return r * 65536 + g * 256 + b


def pair(four):
    """The two pixels of the bytes Y0 Cb Y1 Cr; both use the same Cb and Cr."""
    y0, cb, y1, cr = four
    return rgb(y0, cb, cr), rgb(y1, cb, cr)


class Pairs(dict):
    """pair(), remembered: a picture holds few different pairs."""

    def __missing__(self, four):
        value = self[four] = pair(four)
        return value


def fnv1a64(values, digest=FNV_BASIS):
    for value in values:
        digest = ((digest ^ value) * FNV_PRIME) & MASK
    return digest


def xrgb_digest(frame, pairs):
    digest, last, pixels = FNV_BASIS, None, []
    for at in range(0, FRAME_BYTES, ROW_BYTES):
        row = frame[at:at + ROW_BYTES]
        if row != last:  # the game's rows come twice
            last = row
            pixels = list(itertools.chain.from_iterable(
                pairs[row[x:x + 4]] for x in range(0, ROW_BYTES, 4)))
        digest = fnv1a64(pixels, digest)
    return digest


def digest_part(job):
    """One worker: run the host program on a segment and digest its share of the frames as they arrive.
    Returns (segment, frames read, [(frame, YUYV digest, XRGB digest)])."""
    program, name, part, parts = job
    pairs, rows, frames, last, digests = Pairs(), [], 0, None, None
    with subprocess.Popen([program, str(reference.TAPE), name], stdout=subprocess.PIPE,
                          cwd=Path(program).parent) as host:
        while True:
            frame = host.stdout.read(FRAME_BYTES)
            if not frame:
                break
            if len(frame) != FRAME_BYTES:
                raise ValueError('segment %s: the host program wrote a partial picture' % name)
            if frames // BLOCK % parts == part:
                if frame != last:
                    last, digests = frame, (fnv1a64(frame), xrgb_digest(frame, pairs))
                rows.append((frames, *digests))
            frames += 1
    if host.returncode:
        raise ValueError('segment %s: the host run failed' % name)
    return name, frames, rows


def build_host(tmp):
    program = Path(tmp) / 'anarch_xrgb_host'
    argv = [os.environ.get('CC') or 'cc', *reference.HOST_FLAGS, '-iquote', str(ROOT / 'devkit/include'),
            '-I', str(ROOT / reference.GAME_DIR), str(HOST_SOURCE), '-o', str(program)]
    built = subprocess.run(argv, cwd=tmp, capture_output=True, timeout=300)
    require(built.returncode == 0, 'the host build failed:\n' + built.stderr.decode(errors='replace')[:4000])
    return str(program)


def build_table():
    """(table bytes, {segment: rows}) from the tape, the host table and the pictures of the host program."""
    try:
        segments = reference.parse_tape(reference.read_bounded(reference.TAPE, reference.TAPE_LIMIT))
        host_rows = reference.parse_table(reference.read_bounded(reference.TABLE, reference.TABLE_LIMIT), segments)
    except reference.Refused as e:
        fail(str(e))
    entries = dict(segments)
    require(all(name in entries for name in SEGMENTS), 'the tape lacks a segment of ' + ', '.join(SEGMENTS))
    expected = {(row[0], row[1]): int(row[2], 16) for row in host_rows}
    parts = min(os.cpu_count() or 1, WORKERS)
    found = {name: {} for name in SEGMENTS}
    with tempfile.TemporaryDirectory(prefix='gamecubicle-anarch-xrgb-') as tmp:
        program = build_host(tmp)
        jobs = [(program, name, part, parts) for name in SEGMENTS for part in range(parts)]
        try:
            with Pool(parts) as pool:
                for name, frames, rows in pool.map(digest_part, jobs, chunksize=1):
                    require(frames == len(entries[name]), 'segment %s: %d pictures for %d tape frames'
                            % (name, frames, len(entries[name])))
                    for frame, yuyv, xrgb in rows:
                        require(frame not in found[name], 'segment %s: frame %d came twice' % (name, frame))
                        found[name][frame] = (yuyv, xrgb)
        except ValueError as e:
            fail(str(e))
    lines = [TABLE_HEADER]
    for name in SEGMENTS:
        require(len(found[name]) == len(entries[name]), 'segment %s: frames are missing' % name)
        for frame, (buttons, x, y, _) in enumerate(entries[name]):
            yuyv, xrgb = found[name][frame]
            require(yuyv == expected[name, frame],
                    'segment %s frame %d: the picture is not the one of the host table' % (name, frame))
            lines.append('%s\t%d\t%04x\t%02x\t%02x\t%016x\n' % (name, frame, buttons, x, y, xrgb))
    table = ''.join(lines).encode()
    require(len(table) <= TABLE_LIMIT, 'the table is too large')
    return table, {name: len(entries[name]) for name in SEGMENTS}


def report(mode, counts):
    print('ANARCH_XRGB_PASS mode=%s rows=%d %s'
          % (mode, sum(counts.values()), ' '.join('%s=%d' % item for item in counts.items())))


def cmd_table():
    table, counts = build_table()
    reference.write_file(TABLE, table)
    report('table', counts)


def cmd_check():
    committed = reference.read_bounded(TABLE, TABLE_LIMIT)
    table, counts = build_table()
    require(table == committed, 'the rebuilt table differs from the committed ' + TABLE_REL)
    report('check', counts)


def forward(r, g, b):
    """gc_video_colour of tests/anarch_host.c: the bytes Y Cb Y Cr of one colour."""
    y = ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16
    u = ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128
    v = ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128
    return bytes((y, u, y, v))


def wrong_colours(convert):
    """The known colours that do not come back within the tolerance through convert."""
    wrong = []
    for name, colour in COLOURS:
        for value in convert(forward(*colour)):
            got = (value >> 16, value >> 8 & 255, value & 255)
            if max(abs(a - b) for a, b in zip(got, colour)) > TOLERANCE:
                wrong.append(name)
                break
    return wrong


def cmd_self_test():
    wrong = wrong_colours(pair)
    require(not wrong, 'these colours do not come back within %d: %s' % (TOLERANCE, ', '.join(wrong)))
    swapped = wrong_colours(lambda four: pair(bytes((four[0], four[3], four[2], four[1]))))
    require('red' in swapped and 'blue' in swapped, 'a converter with Cb and Cr swapped passed red or blue')
    print('ANARCH_XRGB_SELF_TEST_PASS colours=%d swapped_chroma_fails=%d' % (len(COLOURS), len(swapped)))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    for flag, function in (('--table', cmd_table), ('--check', cmd_check), ('--self-test', cmd_self_test)):
        mode.add_argument(flag, dest='run', action='store_const', const=function)
    parser.parse_args().run()


if __name__ == '__main__':
    main()
