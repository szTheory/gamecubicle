#!/usr/bin/env python3
"""Independent model of the developer-kit platform layer's picture and field schedule.

  --check        regenerate the table in memory and compare it byte for byte with fixtures/platform/expected.tsv
  --write        replace fixtures/platform/expected.tsv
  --self-test    planted model mutants; each must make the comparison fail

The model is written from the contract below and from the video profile's published field rules, before the guest
that draws the picture. It reads no guest source, no build output and no emulator frame. Colour conversion uses the
8-bit BT.601 integer formulas of
https://learn.microsoft.com/en-us/windows/win32/medfound/recommended-8-bit-yuv-formats-for-video-rendering

PICTURE CONTRACT
  Frame n, n from 0, is 320 by 240 pixels, one big-endian halfword per pixel: high byte Y, low byte Cb for even x
  and Cr for odd x, so the bytes read Y0 Cb Y1 Cr.
  Rows 0 to 191 are one solid colour: r = (17 n + 40) mod 256, g = (53 n + 80) mod 256, b = (101 n + 120) mod 256.
  Rows 192 to 239 are eight bars 40 pixels wide. Bar i has colour index (i + n) mod 8 in the list white, yellow,
  cyan, green, magenta, red, blue, black; each channel is 0 or 255.
  Conversion, with arithmetic shifts:
    Y = ((  66 r + 129 g +  25 b + 128) >> 8) +  16
    U = (( -38 r -  74 g + 112 b + 128) >> 8) + 128
    V = (( 112 r -  94 g -  18 b + 128) >> 8) + 128
  Black is Y 16 with both chroma samples 128.

FIELD SCHEDULE, by latched field serial: 1 and 2 are blank (the display is not enabled yet), 3 and 4 black,
5 and 6 frame 0.

TABLE  Comment lines start with #. A row is tab separated: serial, kind (blank, black or frame), frame number or -,
FNV-1a64 of rows 0 to 119, FNV-1a64 of rows 120 to 239 (76800 bytes each, 16 lowercase hex digits, - for blank),
pad mask to set after this serial is latched (4 hex digits or -), expected time base ticks since the previous
present (decimal or -). The last two columns are - throughout this schedule.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / 'fixtures/platform/expected.tsv'
TABLE_NAME = 'fixtures/platform/expected.tsv'
WIDTH, HEIGHT = 320, 240
SOLID_ROWS, BAR_WIDTH = 192, 40
BARS = ((255, 255, 255), (255, 255, 0), (0, 255, 255), (0, 255, 0),
        (255, 0, 255), (255, 0, 0), (0, 0, 255), (0, 0, 0))
# (field serial, kind, frame number or None)
SCHEDULE = ((1, 'blank', None), (2, 'blank', None), (3, 'black', None), (4, 'black', None),
            (5, 'frame', 0), (6, 'frame', 0))
# Frame 0 cannot show a missing bar rotation, so the mutants are compared over one further frame as well.
PROBE = SCHEDULE + ((7, 'frame', 1), (8, 'frame', 1))
HEADER = ('# Platform layer field table, written by tools/platform_reference.py --write from its picture contract.\n'
          '# serial\tkind\tframe\ttop_fnv1a64\tbottom_fnv1a64\tpad_after\tticks_since_present\n')


class Model:
    """The contract, with one switch per planted mutant."""

    def __init__(self, swap_chroma=False, y_green=129, rotate=True, shift=0):
        self.swap_chroma, self.y_green, self.rotate, self.shift = swap_chroma, y_green, rotate, shift

    def convert(self, rgb):
        r, g, b = rgb
        y = ((66 * r + self.y_green * g + 25 * b + 128) >> 8) + 16
        u = ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128
        v = ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128
        return (y, v, u) if self.swap_chroma else (y, u, v)

    def row(self, colours):
        """One picture row from one RGB triple per pixel."""
        out = bytearray()
        for x, rgb in enumerate(colours):
            y, u, v = self.convert(rgb)
            out += bytes((y, v if x & 1 else u))
        return bytes(out)

    def picture(self, kind, n):
        """The 153600 bytes of a black picture or of frame n."""
        if kind == 'black':
            return bytes((16, 128)) * (WIDTH * HEIGHT)
        solid = ((17 * n + 40) % 256, (53 * n + 80) % 256, (101 * n + 120) % 256)
        turn = n if self.rotate else 0
        bars = [BARS[(x // BAR_WIDTH + turn) % len(BARS)] for x in range(WIDTH)]
        return self.row([solid] * WIDTH) * SOLID_ROWS + self.row(bars) * (HEIGHT - SOLID_ROWS)


def fnv1a64(data):
    value = 0xCBF29CE484222325
    for byte in data:
        value = ((value ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return '%016x' % value


def render(schedule, model):
    """The table bytes of a schedule under a model."""
    lines = [HEADER]
    digests = {}
    for index, (serial, _, _) in enumerate(schedule):
        _, kind, frame = schedule[max(index - model.shift, 0)]
        if (kind, frame) not in digests:
            if kind == 'blank':
                digests[kind, frame] = ('-', '-')
            else:
                picture = model.picture(kind, frame)
                half = len(picture) // 2
                digests[kind, frame] = (fnv1a64(picture[:half]), fnv1a64(picture[half:]))
        top, bottom = digests[kind, frame]
        lines.append('%d\t%s\t%s\t%s\t%s\t-\t-\n' % (serial, kind, '-' if frame is None else frame, top, bottom))
    return ''.join(lines).encode('ascii')


def matches(expected, actual):
    """The one comparison --check and the mutants share."""
    return expected == actual


def fail(message):
    print('PLATFORM_REFERENCE_FAIL: ' + message, file=sys.stderr)
    return 1


def pass_line():
    frames = {frame for _, kind, frame in SCHEDULE if kind == 'frame'}
    print('PLATFORM_REFERENCE_PASS fields=%d frames=%d' % (len(SCHEDULE), len(frames)))
    return 0


def check():
    if not TABLE.is_file():
        return fail(TABLE_NAME + ' is missing; run --write')
    with TABLE.open('rb') as stream:
        committed = stream.read(65537)
    if not matches(render(SCHEDULE, Model()), committed):
        return fail(TABLE_NAME + ' differs from the model')
    return pass_line()


def write():
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    TABLE.write_bytes(render(SCHEDULE, Model()))
    return pass_line()


def broken_behaviours(table):
    """What the table of the full sequence must show, written out here rather than taken from the model. Returns the
    names of the behaviours it does not show."""
    rows = [line.split('\t') for line in table.decode('ascii').splitlines() if not line.startswith('#')]
    # Two blank fields, two black ones, then frames 0 to 13 on two fields each, except frame 6 on four.
    shown = [('blank', '-')] * 2 + [('black', '-')] * 2
    for n in range(14):
        shown += [('frame', str(n))] * (4 if n == 6 else 2)
    broken = []
    if [(int(r[0]), r[1], r[2]) for r in rows] != [(i + 1,) + pair for i, pair in enumerate(shown)]:
        broken.append('field sequence')
    # The mask for frame 0 after serial 2; for frame n, after the serial before frame n-1 first appears.
    pads = {2: '0001', 4: '0002', 6: '0004', 8: '0008', 10: '0010', 12: '0020', 14: '0040', 16: '0100', 20: '0200',
            22: '0400', 24: '0800', 26: '1000', 28: '1f7f', 30: '0000'}
    if {int(r[0]): r[5] for r in rows if r[5] != '-'} != pads:
        broken.append('pad tape')
    # One step per present on the first field of frames 1 to 13, two steps into frame 7.
    steps = {serial: '1351350' for serial in (7, 9, 11, 13, 15, 17, 23, 25, 27, 29, 31, 33)}
    steps[21] = '2702700'
    if {int(r[0]): r[6] for r in rows if r[6] != '-'} != steps:
        broken.append('cadence')
    black = {half for r in rows if r[1] == 'black' for half in r[3:5]}
    for column in (3, 4):
        halves = {(r[2], r[column]) for r in rows if r[1] == 'frame'}
        if len({digest for _, digest in halves}) != 14 or len(halves) != 14 or black & {d for _, d in halves}:
            broken.append('distinct %s halves' % ('top' if column == 3 else 'bottom'))
    return broken


def self_test():
    # Published BT.601 studio-range values anchor the formulas independently of this file. Pure green is left out:
    # the integer form truncates its luma one below the rounded floating-point value that is usually quoted.
    model = Model()
    for rgb, yuv in (((0, 0, 0), (16, 128, 128)), ((255, 255, 255), (235, 128, 128)),
                     ((255, 0, 0), (82, 90, 240)), ((0, 0, 255), (41, 240, 110))):
        if model.convert(rgb) != yuv:
            return fail('conversion of %r is %r, not %r' % (rgb, model.convert(rgb), yuv))
    broken = broken_behaviours(render(SCHEDULE, model))
    if broken:
        return fail('the model does not show: ' + ', '.join(broken))
    reference = render(PROBE, model)
    mutants = (('swapped Cb and Cr', Model(swap_chroma=True)), ('changed conversion constant', Model(y_green=128)),
               ('schedule shifted by one field', Model(shift=1)), ('bar rotation of zero', Model(rotate=False)))
    for name, mutant in mutants:
        if matches(reference, render(PROBE, mutant)):
            return fail('mutant survived: ' + name)
    print('PLATFORM_REFERENCE_SELF_TEST_PASS mutants=%d' % len(mutants))
    return 0


def main(argv):
    actions = {'--check': check, '--write': write, '--self-test': self_test}
    if len(argv) != 1 or argv[0] not in actions:
        print('usage: platform_reference.py --check | --write | --self-test', file=sys.stderr)
        return 2
    return actions[argv[0]]()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
