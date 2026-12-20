#!/usr/bin/env python3
"""Narrow ELF to DOL converter for developer-kit images.

  devkit_dol.py convert FILE.elf --out FILE.dol
  devkit_dol.py --self-test

Mapping: each PT_LOAD segment with file bytes becomes one section (executable segments are text sections, at
most 7; the others are data sections, at most 11), file offsets are 32-byte aligned and start at 0x100. The
zero-filled tails of segments (memory size above file size) become the single DOL BSS range; tails that touch
end to end are merged into it and the merge is reported, tails that do not touch are refused. Anything the
converter cannot map is refused with a named reason; it never guesses. Stdlib only."""
import struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import devkit_scan as scan  # noqa: E402

TEXT_SLOTS, DATA_SLOTS = 7, 11
MAX_FILE = 0x01800000


class Refused(Exception):
    pass


def convert(elf):
    """Return (dol_bytes, notes). Raises Refused with a named reason."""
    try:
        entry, segs = scan.parse_elf(elf)
    except scan.Refused as e:
        raise Refused(str(e))
    notes = []
    if not segs:
        raise Refused('no loadable segments')
    if entry & 3:
        raise Refused('entry point is not word aligned')
    spans = sorted((s['vaddr'], s['vaddr'] + s['memsz'], s['index']) for s in segs)
    for a, b in zip(spans, spans[1:]):
        if b[0] < a[1]:
            raise Refused('segments %d and %d overlap in memory' % (a[2], b[2]))
    text = [s for s in segs if s['flags'] & 1 and s['filesz']]
    data = [s for s in segs if not s['flags'] & 1 and s['filesz']]
    if len(text) > TEXT_SLOTS or len(data) > DATA_SLOTS:
        raise Refused('needs %d text and %d data sections; a DOL has %d and %d (18 sections in all)'
                      % (len(text), len(data), TEXT_SLOTS, DATA_SLOTS))
    if not any(s['vaddr'] <= entry and entry + 4 <= s['vaddr'] + s['filesz'] for s in text):
        raise Refused('entry point is not inside the file bytes of an executable segment')
    tails = sorted((s['vaddr'] + s['filesz'], s['vaddr'] + s['memsz'], s['index'])
                   for s in segs if s['memsz'] > s['filesz'])
    bss = None
    for lo, hi, idx in tails:
        if bss is None:
            bss = [lo, hi, [idx]]
        elif lo == bss[1]:
            bss[1] = hi
            bss[2].append(idx)
            notes.append('merged the zero-filled tail of segment %d into the BSS range' % idx)
        else:
            raise Refused('two zero-filled tails it cannot merge (segments %d and %d are not contiguous)'
                          % (bss[2][-1], idx))
    header = bytearray(0x100)
    body = bytearray()
    pos = 0x100
    for slot, s in enumerate(text + [None] * (TEXT_SLOTS - len(text)) + data):  # data follow the 7 text slots
        if s is None:
            continue
        pad = (-pos) % 32
        body += bytes(pad)
        pos += pad
        struct.pack_into('>I', header, 4 * slot, pos)
        struct.pack_into('>I', header, 0x48 + 4 * slot, s['vaddr'])
        struct.pack_into('>I', header, 0x90 + 4 * slot, s['filesz'])
        body += elf[s['offset']:s['offset'] + s['filesz']]
        pos += s['filesz']
    if pos > MAX_FILE:
        raise Refused('file size over 24 MiB')
    if bss:
        struct.pack_into('>I', header, 0xD8, bss[0])
        struct.pack_into('>I', header, 0xDC, bss[1] - bss[0])
    struct.pack_into('>I', header, 0xE0, entry)
    return bytes(header) + bytes(body), notes


def cmd_convert(path, out):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > 4 * MAX_FILE:
        print('devkit_dol: missing or oversized input', file=sys.stderr)
        return 1
    try:
        dol, notes = convert(p.read_bytes())
    except Refused as e:
        print('devkit_dol: refused: ' + str(e), file=sys.stderr)
        return 1
    Path(out).write_bytes(dol)
    for n in notes:
        print('devkit_dol: ' + n)
    print('DEVKIT_DOL_PASS bytes=%d' % len(dol))
    return 0


def self_test():
    w, mk = scan.words, scan.make_elf
    code = w([0x38600001, 0x4E800020])

    def refused(img, what, expect):
        try:
            convert(img)
        except Refused as e:
            if expect not in str(e):
                raise SystemExit('devkit_dol self-test: %s refused for the wrong reason: %s' % (what, e))
            return
        raise SystemExit('devkit_dol self-test: %s was accepted' % what)

    dol, notes = convert(mk([(0x80003100, code, 5, None), (0x80004000, b'abcd', 4, None),
                             (0x80005000, b'wxyz', 6, 0x1000)]))
    assert struct.unpack_from('>I', dol, 0xE0)[0] == 0x80003100
    assert struct.unpack_from('>I', dol, 0xD8)[0] == 0x80005004 and struct.unpack_from('>I', dol, 0xDC)[0] == 0xFFC
    assert struct.unpack_from('>I', dol, 0x00)[0] % 32 == 0 and notes == [], (notes,)
    # touching tails merge and say so
    dol, notes = convert(mk([(0x80003100, code, 5, None), (0x80005000, b'wxyz', 6, 0x1000),
                             (0x80006000, b'', 6, 0x800)]))
    assert len(notes) == 1 and struct.unpack_from('>I', dol, 0xDC)[0] == 0x6800 - 0x5004, notes
    many = [(0x80003100 + 0x1000 * i, w([0x4E800020]), 5 if i == 0 else 4, None) for i in range(19)]
    refused(mk(many), '19 sections', '18 sections')
    refused(mk([(0x80003100, code, 5, None), (0x80005000, b'wxyz', 6, 0x1000), (0x80008000, b'', 6, 0x800)]),
            'two tails that cannot merge', 'cannot merge')
    refused(mk([(0x80003100, code, 5, 0x2000), (0x80004000, b'abcd', 4, None)]), 'overlapping segments', 'overlap')
    refused(mk([(0x81800000, code, 5, None)], entry=0x81800000), 'segment outside RAM', 'outside')
    refused(mk([(0x80003100, code, 5, 0x01800001)]), 'size over the cap', 'outside')
    refused(mk([(0x80003100, code, 5, None)], entry=0x80003102), 'unaligned entry', 'aligned')
    refused(mk([(0x80003100, code, 5, None)], entry=0x80003200), 'entry outside text', 'entry point')
    refused(mk([(0x80003100, code, 5, None)], extra_headers=(2,)), 'dynamic segment', 'type 2')
    refused(mk([(0x80003100, code, 5, None)])[:60], 'truncated', 'program header')
    print('DEVKIT_DOL_SELF_TEST_PASS')
    return 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    if len(argv) == 4 and argv[0] == 'convert' and argv[2] == '--out':
        return cmd_convert(argv[1], argv[3])
    print('usage: devkit_dol.py convert FILE.elf --out FILE.dol | --self-test', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
