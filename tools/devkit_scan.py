#!/usr/bin/env python3
"""Opcode scan of the executable segments of a developer-kit ELF.

  devkit_scan.py scan FILE.elf     exit 0 when every word of every executable PT_LOAD segment is admitted
  devkit_scan.py --self-test       offline; planted-word and malformed-container controls

The ELF is parsed with struct (ELF32 big endian PowerPC, no objdump). Only PT_LOAD segments with the execute
flag are read as code; read-only data in a separate non-executable segment is not. Each word is classified by
its primary opcode and, for opcodes 19 and 31, the 10-bit extended opcode (the overflow-enable bit is folded
for the arithmetic forms that have one); for mfspr and mtspr the SPR number is part of the key. The admitted
key set is built at run time from fixtures/cpu-oracle (encodings.json words and vectors.txt words of forms whose
inventory.tsv disposition is admit), read only. Anything else is refused with the word and its offset.
Stdlib only."""
import json, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORACLE = ROOT / 'fixtures/cpu-oracle'
MAX_SEGMENTS = 32
MAX_SIZE = 0x01800000          # 24 MiB of mapped RAM
RAM_BASE = 0x80000000
RAM_END = RAM_BASE + MAX_SIZE
# 9-bit extended opcodes of opcode-31 forms that have an overflow-enable (OE) bit (manual: add, addc, adde, addme,
# addze, divw, divwu, mullw, neg, subf, subfc, subfe, subfme, subfze).
OE_FORMS = {266, 10, 138, 234, 202, 491, 459, 235, 104, 40, 8, 136, 232, 200}
SPR_OPS = (339, 467)           # mfspr, mtspr: the SPR number is part of the key


class Refused(Exception):
    pass


def be32(b, o):
    return struct.unpack_from('>I', b, o)[0]


def parse_elf(data):
    """Return (entry, segments); segments are dicts with offset, vaddr, filesz, memsz, flags. Bounded, raises
    Refused with a reason for anything it cannot vouch for."""
    if len(data) < 52 or len(data) > 4 * MAX_SIZE:
        raise Refused('size outside the accepted range')
    if data[:4] != b'\x7fELF' or data[4:9] != bytes([1, 2, 1, 0, 0]):
        raise Refused('not an ELF32 big-endian image')
    etype, machine, version, entry, phoff = struct.unpack_from('>HHIII', data, 16)
    phentsize, phnum = struct.unpack_from('>HH', data, 42)
    if etype != 2 or machine != 20 or version != 1:
        raise Refused('not an executable PowerPC ELF')
    if phentsize != 32 or not 0 < phnum <= MAX_SEGMENTS:
        raise Refused('program header table size outside 1 to %d entries of 32 bytes' % MAX_SEGMENTS)
    if phoff < 52 or phoff + 32 * phnum > len(data):
        raise Refused('program header table outside the file')
    segs = []
    for i in range(phnum):
        t, off, vaddr, paddr, filesz, memsz, flags, align = struct.unpack_from('>8I', data, phoff + 32 * i)
        if t in (0, 4, 6):
            continue
        if t != 1:
            raise Refused('program header %d has type %d (only PT_LOAD is accepted)' % (i, t))
        if filesz == 0 and memsz == 0:
            continue
        if filesz > memsz:
            raise Refused('segment %d has file size above memory size' % i)
        if off + filesz > len(data):
            raise Refused('segment %d file range outside the file' % i)
        if memsz > MAX_SIZE or vaddr < RAM_BASE or vaddr + memsz > RAM_END:
            raise Refused('segment %d outside 0x%08x to 0x%08x or over 24 MiB' % (i, RAM_BASE, RAM_END - 1))
        segs.append(dict(index=i, offset=off, vaddr=vaddr, filesz=filesz, memsz=memsz, flags=flags))
    return entry, segs


def read_tsv(path):
    for line in path.read_text().splitlines():
        if line and not line.startswith('#'):
            yield line.split('\t')


def key_of(word):
    """The classification key of one instruction word."""
    op = word >> 26
    if op in (19, 31):
        xo = (word >> 1) & 0x3FF
        if op == 31 and (xo & 0x1FF) in OE_FORMS:
            xo &= 0x1FF
        if op == 31 and xo in SPR_OPS:
            spr = (word >> 11) & 0x3FF
            return (op, xo, ((spr & 0x1F) << 5) | (spr >> 5))
        return (op, xo)
    return (op,)


def keys_for_word(word):
    """Every key an admitted word stands for (the OE bit set or clear is the same form)."""
    return {key_of(word)}


def admitted_keys(oracle=ORACLE):
    rows = list(read_tsv(oracle / 'inventory.tsv'))
    admit = {r[0] for r in rows[1:] if len(r) > 2 and r[2] == 'admit'}
    words = []
    for e in json.loads((oracle / 'encodings.json').read_text())['words']:
        if e['form_id'] in admit:
            words.append(int(e['word'], 16))
    for line in (oracle / 'vectors.txt').read_text().splitlines():
        if line.startswith('case='):
            f = dict(p.split('=', 1) for p in line.split(' ') if '=' in p)
            if f['case'].split('/')[0] in admit:
                words.append(int(f['word'], 16))
    keys = set()
    for w in words:
        keys |= keys_for_word(w)
    return keys


def scan_image(data, keys):
    """Scan an ELF image; return the number of words read. Raises Refused naming word and offset."""
    entry, segs = parse_elf(data)
    count = 0
    for s in segs:
        if not s['flags'] & 1:
            continue
        if s['filesz'] % 4 or s['vaddr'] % 4:
            raise Refused('executable segment %d is not word sized and aligned' % s['index'])
        for o in range(0, s['filesz'], 4):
            w = be32(data, s['offset'] + o)
            if key_of(w) not in keys:
                raise Refused('refused word 0x%08x at address 0x%08x (file offset 0x%x, segment %d)'
                              % (w, s['vaddr'] + o, s['offset'] + o, s['index']))
            count += 1
    if not count:
        raise Refused('no executable words')
    return count


def scan_file(path, keys=None):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > 4 * MAX_SIZE:
        raise Refused('missing or oversized file')
    return scan_image(p.read_bytes(), keys if keys is not None else admitted_keys())


# ---- hand-built images for the controls (shared with devkit_dol and tests/devkit_controls.py) -------------
def make_elf(segments, entry=0x80003100, extra_headers=()):
    """segments: list of (vaddr, bytes, flags, memsz or None). Returns ELF32 big-endian PowerPC bytes."""
    nph = len(segments) + len(extra_headers)
    off = 52 + 32 * nph
    head = b'\x7fELF' + bytes([1, 2, 1, 0, 0]) + bytes(7)
    head += struct.pack('>HHIIIIIHHHHHH', 2, 20, 1, entry, 52, 0, 0, 52, 32, nph, 0, 0, 0)
    phs, body = b'', b''
    for vaddr, blob, flags, memsz in segments:
        phs += struct.pack('>8I', 1, off + len(body), vaddr, vaddr, len(blob), memsz if memsz is not None else len(blob), flags, 4)
        body += blob
    for t in extra_headers:
        phs += struct.pack('>8I', t, 0, 0, 0, 0, 0, 0, 0)
    return head + phs + body


def words(ws):
    return b''.join(struct.pack('>I', w & 0xFFFFFFFF) for w in ws)


def self_test():
    keys = admitted_keys()
    addi3, blr, lwz = 0x38600001, 0x4E800020, 0x80630000
    good = make_elf([(0x80003100, words([addi3, lwz, blr]), 5, None)])
    assert scan_image(good, keys) == 3, 'good image'

    def refused(img, what, expect=None):
        try:
            scan_image(img, keys)
        except Refused as e:
            if expect and expect not in str(e):
                raise SystemExit('devkit_scan self-test: %s refused for the wrong reason: %s' % (what, e))
            return str(e)
        raise SystemExit('devkit_scan self-test: %s was accepted' % what)

    lfs, lwarx, ps_add, eciwx, mfmsr, sc = 0xC0230000, 0x7C601828, 0x1060202A, 0x7C60026C, 0x7C6000A6, 0x44000002
    for name, w in (('lfs', lfs), ('lwarx', lwarx), ('paired single', ps_add), ('eciwx', eciwx), ('mfmsr', mfmsr),
                    ('sc', sc), ('zero word', 0)):
        msg = refused(make_elf([(0x80003100, words([addi3, w, blr]), 5, None)]), name, '0x%08x' % w)
        assert 'address 0x80003104' in msg, 'offset missing for ' + name
    # mfspr of an SPR that is not LR, CTR or XER (SPR 1008) and mftb are refused; mflr is accepted.
    spr1008 = 0x7C6002A6 | (((1008 & 0x1F) << 5 | (1008 >> 5)) << 11)
    refused(make_elf([(0x80003100, words([spr1008]), 5, None)]), 'mfspr 1008')
    mflr = 0x7C0802A6
    assert scan_image(make_elf([(0x80003100, words([mflr]), 5, None)]), keys) == 1, 'mflr'
    # an overflow-enabled form is the same form as its plain spelling
    addo = 0x7C642E14
    assert scan_image(make_elf([(0x80003100, words([addo]), 5, None)]), keys) == 1, 'addo'
    # a floating-point word in a non-executable segment is data, not code
    assert scan_image(make_elf([(0x80003100, words([addi3, blr]), 5, None),
                                (0x80004000, words([lfs, ps_add]), 4, None)]), keys) == 2, 'rodata read as code'
    refused(make_elf([(0x80003100, words([addi3, blr]), 5, None)], extra_headers=(2,)), 'dynamic header', 'type 2')
    refused(good[:60], 'truncated image')
    refused(b'\x7fELF' + bytes(60), 'zeroed header')
    refused(make_elf([(0x70003100, words([blr]), 5, None)]), 'segment below RAM', 'outside')
    refused(make_elf([(0x80003100, words([blr]), 5, 0x02000000)]), 'segment over 24 MiB', 'outside')
    refused(make_elf([(0x80003102, words([blr]), 5, None)]), 'unaligned code', 'aligned')
    refused(make_elf([(0x80003100, words([blr]), 4, None)]), 'no executable segment', 'no executable')
    print('DEVKIT_SCAN_SELF_TEST_PASS keys=%d' % len(keys))
    return 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    if len(argv) == 2 and argv[0] == 'scan':
        try:
            n = scan_file(argv[1])
        except Refused as e:
            print('devkit_scan: ' + str(e), file=sys.stderr)
            return 1
        print('DEVKIT_SCAN_PASS words=%d' % n)
        return 0
    print('usage: devkit_scan.py scan FILE.elf | --self-test', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
