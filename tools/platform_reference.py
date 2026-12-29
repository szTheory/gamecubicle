#!/usr/bin/env python3
"""Independent model of the developer-kit platform layer's picture and field schedule.

  --check        regenerate the table in memory and compare it byte for byte with fixtures/platform/expected.tsv
  --write        replace fixtures/platform/expected.tsv
  --self-test    planted model mutants; each must make the comparison fail

The model is written from the contract below and from the video profile's published field rules, before the guest
that plays the sequence. It reads no guest source, no build output and no emulator frame. Colour conversion uses the
8-bit BT.601 integer formulas of
https://learn.microsoft.com/en-us/windows/win32/medfound/recommended-8-bit-yuv-formats-for-video-rendering

GUEST CONTRACT
  A field is 8 108 100 model ticks and a frame is two fields, 16 216 200 model ticks. The time base is the model
  ticks divided by 12, so one frame is 1 351 350 time base ticks. The layer's fixed step is that NTSC frame,
  29.97 Hz: a present shows the back buffer at the next frame wrap.
  gc_platform_init returns just after a frame wrap with black shown. Then for n from 0 to 13 the guest
    draws rows 0 to 119 of frame n,
    waits 700 000 time base ticks, which is more than one field,
    reads the buttons,
    draws rows 120 to 239,
    for n equal to 7 waits a further 1 700 000 ticks,
    presents, reads the time base and logs the frame number, the buttons and that reading.
  After the loop it waits 1 400 000 ticks and returns 0. Drawing and logging are taken to fit in what is left of the
  last frame step of each iteration.

PAD TAPE
  The buttons the host holds while frame n is read, n from 0, are the GC_PAD_* values of the public header, one at a
  time and then together: 0001 0002 0004 0008 0010 0020 0040 0100 0200 0400 0800 1000, then all of them, 1f7f, then
  none, 0000. The picture does not depend on the buttons.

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

FIELD SCHEDULE, by latched field serial: 1 and 2 are blank (the display is not enabled yet). Then each picture is on
screen for the frames the next iteration takes: black while frame 0 is made, frame n while frame n + 1 is made, and
frame 13 through the trailing wait. An iteration takes one frame, so two fields; iteration 7 takes two, so frame 6
is on screen for four fields and nothing is skipped or stepped twice.

TABLE  Comment lines start with #. A row is tab separated: serial, kind (blank, black or frame), frame number or -,
FNV-1a64 of rows 0 to 119, FNV-1a64 of rows 120 to 239 (76800 bytes each, 16 lowercase hex digits, - for blank),
pad mask to set after this serial is latched (4 hex digits or -), and on the first field of frames 1 to 13 the time
base ticks since the previous present (decimal, else -). The mask for frame 0 is set after serial 2, the mask for
frame n after the serial before frame n - 1 first appears, which is the wrap iteration n starts on.
"""
import functools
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
FIELD_TICKS = 8108100
TIME_BASE_DIVIDER = 12
FRAMES = 14
MID_WAIT, LONG_FRAME, LONG_WAIT, TAIL_WAIT = 700000, 7, 1700000, 1400000
MASKS = (0x0001, 0x0002, 0x0004, 0x0008, 0x0010, 0x0020, 0x0040, 0x0100, 0x0200, 0x0400, 0x0800, 0x1000,
         0x1F7F, 0x0000)
HEADER = ('# Platform layer field table, written by tools/platform_reference.py --write from its picture contract.\n'
          '# serial\tkind\tframe\ttop_fnv1a64\tbottom_fnv1a64\tpad_after\tticks_since_present\n')


class Model:
    """The contract, with one switch per planted mutant."""

    def __init__(self, swap_chroma=False, y_green=129, rotate=True, shift=0, long_wait=LONG_WAIT, pad_shift=0,
                 step_fields=2, frozen=False):
        self.swap_chroma, self.y_green, self.rotate, self.shift = swap_chroma, y_green, rotate, shift
        self.long_wait, self.pad_shift, self.step_fields, self.frozen = long_wait, pad_shift, step_fields, frozen

    def frames_taken(self, n):
        """Frame steps from the wrap iteration n starts on to the wrap its present lands on."""
        work = MID_WAIT + (self.long_wait if n == LONG_FRAME else 0)
        return work // (2 * FIELD_TICKS // TIME_BASE_DIVIDER) + 1

    def schedule(self):
        """One [kind, frame or None, pad mask or None, ticks or None] per field serial, from serial 1."""
        step = 2 * FIELD_TICKS // TIME_BASE_DIVIDER
        taken = [self.frames_taken(n) for n in range(FRAMES)]
        # (kind, frame, frames on screen)
        pictures = [('black', None, taken[0])]
        pictures += [('frame', n, taken[n + 1] if n + 1 < FRAMES else TAIL_WAIT // step) for n in range(FRAMES)]
        fields = [['blank', None, None, None] for _ in range(2)]
        for iteration, (kind, frame, frames) in enumerate(pictures):
            if iteration < FRAMES:  # it starts on the wrap this picture goes up on
                fields[-1][2] = MASKS[(iteration - self.pad_shift) % FRAMES]
            first = len(fields)
            fields += [[kind, frame, None, None] for _ in range(2 * frames)]
            if frame:
                fields[first][3] = taken[frame] * (self.step_fields * FIELD_TICKS // TIME_BASE_DIVIDER)
        return fields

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
        if self.frozen:
            n = 0
        solid = ((17 * n + 40) % 256, (53 * n + 80) % 256, (101 * n + 120) % 256)
        turn = n if self.rotate else 0
        bars = [BARS[(x // BAR_WIDTH + turn) % len(BARS)] for x in range(WIDTH)]
        return self.row([solid] * WIDTH) * SOLID_ROWS + self.row(bars) * (HEIGHT - SOLID_ROWS)


@functools.lru_cache(maxsize=None)  # most mutants leave most pictures unchanged
def fnv1a64(data):
    value = 0xCBF29CE484222325
    for byte in data:
        value = ((value ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return '%016x' % value


def render(model):
    """The table bytes of the sequence under a model."""
    fields = model.schedule()
    lines = [HEADER]
    digests = {}
    for index, (_, _, pad, ticks) in enumerate(fields):
        kind, frame = fields[max(index - model.shift, 0)][:2]
        if (kind, frame) not in digests:
            if kind == 'blank':
                digests[kind, frame] = ('-', '-')
            else:
                picture = model.picture(kind, frame)
                half = len(picture) // 2
                digests[kind, frame] = (fnv1a64(picture[:half]), fnv1a64(picture[half:]))
        lines.append('\t'.join((str(index + 1), kind, '-' if frame is None else str(frame)) + digests[kind, frame] +
                               ('-' if pad is None else '%04x' % pad, '-' if ticks is None else str(ticks))) + '\n')
    return ''.join(lines).encode('ascii')


def matches(expected, actual):
    """The one comparison --check and the mutants share."""
    return expected == actual


def fail(message):
    print('PLATFORM_REFERENCE_FAIL: ' + message, file=sys.stderr)
    return 1


def pass_line():
    fields = Model().schedule()
    frames = {frame for kind, frame, _, _ in fields if kind == 'frame'}
    print('PLATFORM_REFERENCE_PASS fields=%d frames=%d' % (len(fields), len(frames)))
    return 0


def check():
    if not TABLE.is_file():
        return fail(TABLE_NAME + ' is missing; run --write')
    with TABLE.open('rb') as stream:
        committed = stream.read(65537)
    if not matches(render(Model()), committed):
        return fail(TABLE_NAME + ' differs from the model')
    return pass_line()


def write():
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    TABLE.write_bytes(render(Model()))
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
    reference = render(model)
    broken = broken_behaviours(reference)
    if broken:
        return fail('the model does not show: ' + ', '.join(broken))
    # (name, mutant, the written behaviour it must also break, or None where only the comparison can see it)
    mutants = (('swapped Cb and Cr', Model(swap_chroma=True), None),
               ('changed conversion constant', Model(y_green=128), None),
               ('schedule shifted by one field', Model(shift=1), 'field sequence'),
               ('bar rotation of zero', Model(rotate=False), None),
               ('long frame of two fields', Model(long_wait=0), 'field sequence'),
               ('pad tape shifted by one frame', Model(pad_shift=1), 'pad tape'),
               ('cadence of one field', Model(step_fields=1), 'cadence'),
               ('picture that does not change with the frame', Model(frozen=True), 'distinct top halves'))
    for name, mutant, behaviour in mutants:
        table = render(mutant)
        if matches(reference, table) or (behaviour and behaviour not in broken_behaviours(table)):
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
