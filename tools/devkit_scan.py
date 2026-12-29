#!/usr/bin/env python3
"""Opcode scan of the executable segments of a developer-kit ELF.

  devkit_scan.py scan FILE.elf     exit 0 when every word of every executable PT_LOAD segment is admitted
  devkit_scan.py --self-test       offline; planted-word and malformed-container controls

The ELF is parsed with struct (ELF32 big endian PowerPC, no objdump). Only PT_LOAD segments with the execute
flag are read as code; read-only data in a separate non-executable segment is not. Each word is classified by
its primary opcode and, for opcodes 19 and 31, the 10-bit extended opcode (the overflow-enable bit is folded
for the arithmetic forms that have one); for mfspr and mtspr the SPR number is part of the key. The admitted
key set is built at run time from fixtures/cpu-oracle (encodings.json words and vectors.txt words of forms whose
inventory.tsv disposition is admit), read only. The four reads of the time base (mfspr and mftb of TBR 268 and
269) are admitted beside that set by exact word. Anything else is refused with the word and its offset. scan_dol
applies the same rule to the text sections of a DOL. Stdlib only."""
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
# Reads of the time base (TBR 268 and 269) in their mfspr (XO 339) and mftb (XO 371) spellings. They are matched by
# exact word beside the key set: only the destination register is free, so TBR 270, the record bit and the
# time-base writes stay refused.
TIME_BASE_READS = frozenset((0x7C0C42A6, 0x7C0D42A6, 0x7C0C42E6, 0x7C0D42E6))
# Opcodes 59 and 63 key per form, never per opcode class. All nine real op-59 forms are A-form, so
# opcode 59 always keys on its five-bit XO. Opcode 63 keys on its five-bit XO only for the nine
# A-form extended opcodes, where the low bit of a six-bit XO would be the FRC operand; every other
# opcode-63 form keys on its ten-bit XO. fsqrts/fsqrt/fre are not in the A-form set: they do not
# exist (750CL 2.3.1.3) and are refused.
A_FORM_63 = frozenset((18, 20, 21, 23, 25, 28, 29, 30, 31))
X_FORM_63 = frozenset((0, 12, 14, 15, 26, 32, 38, 40, 64, 70, 72, 134, 136, 264, 583, 711))
X_FORM_63_LOW5 = frozenset(xo & 0x1F for xo in X_FORM_63)
_COLLISION = A_FORM_63 & X_FORM_63_LOW5
if _COLLISION:
    raise SystemExit('devkit_scan: opcode-63 A-form and X-form low five bits collide: %s'
                     % ', '.join(str(xo) for xo in sorted(_COLLISION)))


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
    if op == 59:                   # all nine real op-59 forms are A-form
        return (59, (word >> 1) & 0x1F)
    if op == 63:
        xo5 = (word >> 1) & 0x1F
        if xo5 in A_FORM_63:       # A-form: FRC is an operand, not part of the key
            return (63, xo5)
        return (63, (word >> 1) & 0x3FF)  # X-form: ten-bit XO
    if op in (19, 31):
        xo = (word >> 1) & 0x3FF
        if op == 31 and (xo & 0x1FF) in OE_FORMS:
            xo &= 0x1FF
        if op == 31 and xo in SPR_OPS:
            spr = (word >> 11) & 0x3FF
            return (op, xo, ((spr & 0x1F) << 5) | (spr >> 5))
        return (op, xo)
    return (op,)


def is_time_base_read(word):
    """True for the four time-base read spellings with any destination register."""
    return (word & 0xFC1FFFFF) in TIME_BASE_READS


def admitted(word, keys):
    """The one acceptance rule of both containers."""
    return key_of(word) in keys or is_time_base_read(word)


def keys_for_word(word):
    """Every key an admitted word stands for (the OE bit set or clear is the same form)."""
    return {key_of(word)}


def admitted_keys(profile=7, root=ROOT):
    """The admitted key set of a profile. Profile 7 is the CPU inventory alone; profile 8 or higher
    adds the admit rows of fixtures/fpu-oracle/inventory.tsv and their words."""
    oracle = root / 'fixtures/cpu-oracle'
    rows = list(read_tsv(oracle / 'inventory.tsv'))
    admit = {r[0] for r in rows[1:] if len(r) > 2 and r[2] == 'admit'}
    if profile >= 8:
        overlay = list(read_tsv(root / 'fixtures/fpu-oracle/inventory.tsv'))
        admit |= {r[0] for r in overlay[1:] if len(r) > 1 and r[1] == 'admit'}
    words, covered = [], set()
    for e in json.loads((oracle / 'encodings.json').read_text())['words']:
        if e['form_id'] in admit:
            words.append(int(e['word'], 16))
            covered.add(e['form_id'])
    if profile >= 8:
        for e in json.loads((root / 'fixtures/fpu-oracle/encodings.json').read_text())['words']:
            if e['form_id'] in admit and e['form_id'] not in covered:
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
            if not admitted(w, keys):
                raise Refused('refused word 0x%08x at address 0x%08x (file offset 0x%x, segment %d)'
                              % (w, s['vaddr'] + o, s['offset'] + o, s['index']))
            count += 1
    if not count:
        raise Refused('no executable words')
    return count


def scan_dol(data, keys):
    """Scan the text sections of a DOL image; return the number of words read. The input is untrusted: the header
    length and the bounds and alignment of every section are checked before a word of it is read. Raises Refused
    naming word and address."""
    if len(data) < 0x100 or len(data) > 4 * MAX_SIZE:
        raise Refused('size outside the accepted range')
    count = 0
    for slot in range(7):            # text slots; the eleven data slots are not code
        off = be32(data, 4 * slot)
        addr = be32(data, 0x48 + 4 * slot)
        size = be32(data, 0x90 + 4 * slot)
        if not size:
            continue
        if off < 0x100 or off + size > len(data):
            raise Refused('text section %d outside the file' % slot)
        if size % 4 or addr % 4:
            raise Refused('text section %d is not word sized and aligned' % slot)
        for o in range(0, size, 4):
            w = be32(data, off + o)
            if not admitted(w, keys):
                raise Refused('refused word 0x%08x at address 0x%08x (file offset 0x%x, text section %d)'
                              % (w, addr + o, off + o, slot))
            count += 1
    if not count:
        raise Refused('no executable words')
    return count


def scan_file(path, keys=None, profile=7):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > 4 * MAX_SIZE:
        raise Refused('missing or oversized file')
    return scan_image(p.read_bytes(), keys if keys is not None else admitted_keys(profile))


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


def make_dol(sections):
    """sections: list of (slot, vaddr, bytes, size or None); slots 0 to 6 are text, 7 to 17 data. Returns a DOL
    whose stated sizes may differ from the bytes it holds."""
    head, body = bytearray(0x100), b''
    for slot, vaddr, blob, size in sections:
        struct.pack_into('>I', head, 4 * slot, 0x100 + len(body))
        struct.pack_into('>I', head, 0x48 + 4 * slot, vaddr)
        struct.pack_into('>I', head, 0x90 + 4 * slot, len(blob) if size is None else size)
        body += blob
    struct.pack_into('>I', head, 0xE0, 0x80003100)
    return bytes(head) + body


def self_test(profile=7):
    keys = admitted_keys(profile)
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

    def accepted(img, what):
        try:
            return scan_image(img, keys)
        except Refused as e:
            raise SystemExit('devkit_scan self-test: %s refused: %s' % (what, e))

    lfs, lwarx, ps_add, eciwx, mfmsr, sc = 0xC0230000, 0x7C601828, 0x1060202A, 0x7C60026C, 0x7C6000A6, 0x44000002
    words_refused = (('lwarx', lwarx), ('paired single', ps_add), ('eciwx', eciwx), ('mfmsr', mfmsr),
                     ('sc', sc), ('zero word', 0))
    for name, w in words_refused:
        msg = refused(make_elf([(0x80003100, words([addi3, w, blr]), 5, None)]), name, '0x%08x' % w)
        assert 'address 0x80003104' in msg, 'offset missing for ' + name
    if profile >= 8:
        # Profile 8 admits the scalar float forms and still refuses the forms it does not list.
        for name, w in (('lfs', lfs), ('fadds', 0xEC64282A), ('fmul with a varied FRC', 0xFC6401B2)):
            assert accepted(make_elf([(0x80003100, words([w]), 5, None)]), name) == 1, name + ' admitted'
        for name, w in (('fres', 0xEC602030), ('frsqrte', 0xFC602034), ('fsqrts', 0xEC60202C),
                        ('fsqrt', 0xFC60202C)):
            msg = refused(make_elf([(0x80003100, words([0xEC64282A, w]), 5, None)]), name, '0x%08x' % w)
            assert 'address 0x80003104' in msg, 'offset missing for ' + name
    else:
        msg = refused(make_elf([(0x80003100, words([addi3, lfs, blr]), 5, None)]), 'lfs', '0xc0230000')
        assert 'address 0x80003104' in msg, 'offset missing for lfs'
    # Reading the time base is admitted by exact word, under every profile. The mfspr words are assembler output
    # (mftb 3,268 and 3,269 in fixtures/cpu-oracle/encodings.json) and all four are the reference literals of
    # tests/forms_api.c; the last is the first with destination register 31.
    for name, w in (('mfspr 3,268', 0x7C6C42A6), ('mfspr 3,269', 0x7C6D42A6), ('mftb 3,268', 0x7C6C42E6),
                    ('mftb 3,269', 0x7C6D42E6), ('mfspr 31,268', 0x7FEC42A6)):
        assert accepted(make_elf([(0x80003100, words([w]), 5, None)]), name) == 1, name + ' admitted'
    # Their neighbours stay refused: TBR 270, the record bit and the writes of SPR 268 and of TBL (SPR 284).
    for name, w in (('mfspr TBR 270', 0x7C6E42A6), ('mftb TBR 270', 0x7C6E42E6), ('mfspr with record bit', 0x7C6C42A7),
                    ('mftb with record bit', 0x7C6C42E7), ('mtspr 268', 0x7C6C43A6), ('mttbl', 0x7C7C43A6)):
        msg = refused(make_elf([(0x80003100, words([addi3, w, blr]), 5, None)]), name, '0x%08x' % w)
        assert 'address 0x80003104' in msg, 'offset missing for ' + name
    # mfspr of an SPR that is not LR, CTR, XER or the time base (SPR 1008) is refused; mflr is accepted.
    spr1008 = 0x7C6002A6 | (((1008 & 0x1F) << 5 | (1008 >> 5)) << 11)
    refused(make_elf([(0x80003100, words([spr1008]), 5, None)]), 'mfspr 1008', '0x%08x' % spr1008)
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

    # Opcodes 59 and 63 key per form: the FRC operand of an A-form is not part of its key, and
    # forms that share a five-bit XO under a different ten-bit XO stay distinct.
    def same_key(a, b, what):
        assert key_of(a) == key_of(b), what + ': %r and %r' % (key_of(a), key_of(b))

    def other_key(a, b, what):
        assert key_of(a) != key_of(b), what + ': both %r' % (key_of(a),)

    fadds, fadds_frc = 0xEC64282A, 0xEC64302A
    fmul, fmul_frc, fmadd = 0xFC640172, 0xFC6401B2, 0xFC64317A
    assert len(key_of(fadds)) == 2 and key_of(fadds)[0] == 59, 'op-59 key shape'
    same_key(fadds, fadds_frc, 'fadds keys vary with FRC')
    same_key(fmul, fmul_frc, 'fmul keys vary with FRC')
    other_key(fmul, fmadd, 'fmul and fmadd share a key')
    other_key(0xFE832000, 0xFE880080, 'fcmpu and mcrfs share a key')
    other_key(0xFC60048E, 0xFD4A1D8E, 'mffs and mtfsf share a key')
    other_key(0xFC602090, 0xFC602210, 'fmr and fabs share a key')
    other_key(0xFC602090, 0xFC602110, 'fmr and fnabs share a key')
    other_key(0xFC602210, 0xFC602110, 'fabs and fnabs share a key')
    assert not (A_FORM_63 & X_FORM_63_LOW5), 'opcode-63 low-five sets intersect'
    # End to end through scan_image with a local key set: fadds is admitted, fsqrts is refused.
    fadds_only = {(59, 21)}
    assert scan_image(make_elf([(0x80003100, words([fadds]), 5, None)]), fadds_only) == 1, 'fadds admitted'
    try:
        scan_image(make_elf([(0x80003100, words([fadds, 0xEC60202C]), 5, None)]), fadds_only)
    except Refused as e:
        assert '0xec60202c' in str(e) and 'address 0x80003104' in str(e), 'fsqrts refusal: ' + str(e)
    else:
        raise SystemExit('devkit_scan self-test: fsqrts was accepted')
    # The same rule over the text sections of a DOL, with the container checks of scan_dol.
    def dol_refused(img, what, expect):
        try:
            scan_dol(img, keys)
        except Refused as e:
            if expect not in str(e):
                raise SystemExit('devkit_scan self-test: %s refused for the wrong reason: %s' % (what, e))
            return
        raise SystemExit('devkit_scan self-test: %s was accepted' % what)

    clean = words([addi3, 0x7C6C42A6, blr])
    assert scan_dol(make_dol([(0, 0x80003100, clean, None)]), keys) == 3, 'good DOL'
    assert scan_dol(make_dol([(0, 0x80003100, clean, None), (7, 0x80004000, words([lwarx]), None)]), keys) == 3, \
        'DOL data section read as code'
    for name, w in (('lwarx', lwarx),) + ((('lfs', lfs),) if profile < 8 else ()):
        dol_refused(make_dol([(0, 0x80003100, words([addi3, w, blr]), None)]), 'DOL with ' + name,
                    'refused word 0x%08x at address 0x80003104' % w)
    dol_refused(make_dol([(1, 0x80003100, clean, 16)]), 'DOL section past the end of the file', 'outside the file')
    dol_refused(make_dol([(0, 0x80003100, clean, 10)]), 'DOL section of a partial word', 'word sized')
    dol_refused(make_dol([(0, 0x80003102, clean, None)]), 'unaligned DOL section', 'aligned')
    dol_refused(make_dol([(7, 0x80004000, clean, None)]), 'DOL without text', 'no executable')
    dol_refused(make_dol([])[:0xFF], 'truncated DOL header', 'size outside')
    if profile >= 8:
        print('DEVKIT_SCAN_SELF_TEST_PASS profile=%d keys=%d' % (profile, len(keys)))
    else:
        print('DEVKIT_SCAN_SELF_TEST_PASS keys=%d' % len(keys))
    return 0


def main(argv):
    profile, rest = 7, list(argv)
    if '--profile' in rest:
        at = rest.index('--profile')
        if at + 1 >= len(rest) or not rest[at + 1].isdigit() or int(rest[at + 1]) < 1:
            print('devkit_scan: --profile needs a positive integer', file=sys.stderr)
            return 2
        profile = int(rest[at + 1])
        del rest[at:at + 2]
    if rest == ['--self-test']:
        return self_test(profile)
    if len(rest) == 2 and rest[0] == 'scan':
        try:
            n = scan_file(rest[1], profile=profile)
        except Refused as e:
            print('devkit_scan: ' + str(e), file=sys.stderr)
            return 1
        print('DEVKIT_SCAN_PASS words=%d' % n)
        return 0
    print('usage: devkit_scan.py scan FILE.elf [--profile N] | --self-test [--profile N]', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
