"""Compiler-free controls for the developer kit scan, the ELF to DOL converter and the kit's agreed numbers.

usage: devkit_controls.py <gcrun>

Every image is built here from raw instruction words (the hand-built ELF writer lives in tools/devkit_scan.py), so the
controls need no compiler, SDK or CRT. Cases: planted forbidden words are refused with word and offset; non-executable
data is not read as code; the converter refuses what it cannot map with a named reason; a converted DOL runs to the same
report and exit code as its ELF under gcrun; the result block address and magic agree across the header, the link
script, the start file and the runner; the section and size numbers the tools state match the loader; every tool's
self-test passes; the committed frame guest completes under gcrun. Each agreement check is itself run against a
planted disagreement. Exit 0 when all pass."""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import devkit_scan as ds  # noqa: E402

failures = []


def expect(cond, what):
    if not cond:
        failures.append(what)
        print('FAIL:', what)


def read(rel):
    with open(os.path.join(ROOT, rel)) as f:
        return f.read()


def tool(*args):
    r = subprocess.run([sys.executable, '-I', *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25,
                       cwd=ROOT)
    return r.returncode, r.stdout.decode(), r.stderr.decode()


def write(tmp, name, data):
    p = os.path.join(tmp, name)
    with open(p, 'wb') as f:
        f.write(data)
    return p


# ---- encoders for the completing program --------------------------------------------------------------------
def addi(rd, ra, imm): return (14 << 26) | (rd << 21) | (ra << 16) | (imm & 0xFFFF)
def addis(rd, ra, imm): return (15 << 26) | (rd << 21) | (ra << 16) | (imm & 0xFFFF)
def ori(ra, rs, imm): return (24 << 26) | (rs << 21) | (ra << 16) | (imm & 0xFFFF)
def lwz(rd, ra, d): return (32 << 26) | (rd << 21) | (ra << 16) | (d & 0xFFFF)
def stw(rs, ra, d): return (36 << 26) | (rs << 21) | (ra << 16) | (d & 0xFFFF)
def li(rd, imm): return addi(rd, 0, imm)
def lis(rd, imm): return addis(rd, 0, imm)


LOOP = 0x48000000
RESULT, MAGIC = 0x80F00000, 0x47435231
LFS, LWARX = 0xC0230000, 0x7C601828
TB_READ, TBR_270, TB_WRITE = 0x7C6C42E6, 0x7C6E42E6, 0x7C7C43A6  # mftb 3,268; mftb 3,270; mttbl 3


def completing(data_addr, bss_addr):
    """Reads a word from the data segment, adds 5, round-trips it through the bss tail, reports it as check0."""
    return [lis(3, RESULT >> 16), lis(6, data_addr >> 16), ori(6, 6, data_addr & 0xFFFF), lwz(7, 6, 0),
            addi(7, 7, 5), lis(8, bss_addr >> 16), ori(8, 8, bss_addr & 0xFFFF), stw(7, 8, 0), lwz(9, 8, 0),
            stw(9, 3, 8), lis(4, MAGIC >> 16), ori(4, 4, MAGIC & 0xFFFF), li(5, 0), stw(5, 3, 4), stw(4, 3, 0), LOOP]


# ---- cases ----------------------------------------------------------------------------------------------------
def c_scan_planted(tmp):
    prog = ds.words([li(3, 1), LFS, LOOP])
    code, out, err = tool('tools/devkit_scan.py', 'scan', write(tmp, 'lfs.elf', ds.make_elf([(0x80003100, prog, 5, None)])))
    expect(code != 0 and '0xc0230000' in err and '0x80003104' in err, 'planted lfs: code %d, %r' % (code, err))
    prog = ds.words([li(3, 1), li(4, 2), LWARX, LOOP])
    code, out, err = tool('tools/devkit_scan.py', 'scan', write(tmp, 'lw.elf', ds.make_elf([(0x80003100, prog, 5, None)])))
    expect(code != 0 and '0x7c601828' in err and '0x80003108' in err, 'planted lwarx: code %d, %r' % (code, err))
    # the same words in a non-executable segment are data, and a clean image passes
    img = ds.make_elf([(0x80003100, ds.words([li(3, 1), LOOP]), 5, None), (0x80004000, ds.words([LFS, LWARX]), 4, None)])
    code, out, err = tool('tools/devkit_scan.py', 'scan', write(tmp, 'ro.elf', img))
    expect(code == 0 and 'DEVKIT_SCAN_PASS words=2' in out, 'rodata read as code: %d %r %r' % (code, out, err))
    # reading the time base passes; TBR 270 and a write of the time base do not
    prog = ds.words([li(3, 1), TB_READ, LOOP])
    code, out, err = tool('tools/devkit_scan.py', 'scan', write(tmp, 'tb.elf', ds.make_elf([(0x80003100, prog, 5, None)])))
    expect(code == 0 and 'DEVKIT_SCAN_PASS words=3' in out, 'time-base read: code %d, %r %r' % (code, out, err))
    for name, word in (('TBR 270', TBR_270), ('time-base write', TB_WRITE)):
        prog = ds.words([li(3, 1), word, LOOP])
        code, out, err = tool('tools/devkit_scan.py', 'scan',
                              write(tmp, 'tbx.elf', ds.make_elf([(0x80003100, prog, 5, None)])))
        expect(code != 0 and '0x%08x' % word in err and '0x80003104' in err,
               'planted %s: code %d, %r' % (name, code, err))
    code, out, err = tool('tools/devkit_scan.py', 'scan', os.path.join(tmp, 'nothere.elf'))
    expect(code != 0, 'missing file accepted')
    code, out, err = tool('tools/devkit_scan.py', 'scan', write(tmp, 'junk.elf', os.urandom(64)))
    expect(code != 0, 'random bytes accepted')


def c_dol_refusals(tmp):
    w, mk = ds.words, ds.make_elf
    code4 = w([li(3, 0), LOOP])
    cases = [
        ('19 sections', mk([(0x80003100 + 0x1000 * i, code4, 5 if i == 0 else 4, None) for i in range(19)]), '18 sections'),
        ('two tails', mk([(0x80003100, code4, 5, None), (0x80005000, b'wxyz', 6, 0x1000), (0x80008000, b'', 6, 0x800)]),
         'cannot merge'),
        ('overlap', mk([(0x80003100, code4, 5, 0x2000), (0x80004000, b'abcd', 4, None)]), 'overlap'),
        ('below RAM', mk([(0x7FFFF000, code4, 5, None)], entry=0x7FFFF000), 'outside'),
        ('above RAM', mk([(0x81800000, code4, 5, None)], entry=0x81800000), 'outside'),
        ('over the cap', mk([(0x80003100, code4, 5, 0x01800001)]), 'outside'),
        ('entry outside text', mk([(0x80003100, code4, 5, None)], entry=0x80003200), 'entry point'),
        ('dynamic header', mk([(0x80003100, code4, 5, None)], extra_headers=(2,)), 'type 2'),
    ]
    for name, img, why in cases:
        out = os.path.join(tmp, 'r.dol')
        if os.path.exists(out):
            os.unlink(out)
        code, o, err = tool('tools/devkit_dol.py', 'convert', write(tmp, 'r.elf', img), '--out', out)
        expect(code != 0 and why in err, 'dol refusal %s: code %d, %r' % (name, code, err))
        expect(not os.path.exists(out), 'dol refusal %s wrote an output' % name)
    # 33 program headers are refused by both tools and the loader limit
    img = mk([(0x80003100, code4, 5, None)], extra_headers=(0,) * 32)
    code, o, err = tool('tools/devkit_dol.py', 'convert', write(tmp, 'h33.elf', img), '--out', os.path.join(tmp, 'h.dol'))
    expect(code != 0 and '32 entries' in err, 'dol 33 headers: %d %r' % (code, err))


def run_gcrun(gcrun, path):
    r = subprocess.run([gcrun, path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
    return r.returncode, r.stdout.decode()


def c_dol_equals_elf(tmp, gcrun):
    data = (0x80004000, ds.words([0x1234]), 6, None)
    img = ds.make_elf([(0x80003100, ds.words(completing(0x80004000, 0x80006000)), 5, None), data,
                       (0x80006000, b'', 6, 0x2000)])
    elf_path = write(tmp, 'c.elf', img)
    dol_path = os.path.join(tmp, 'c.dol')
    code, o, err = tool('tools/devkit_dol.py', 'convert', elf_path, '--out', dol_path)
    expect(code == 0, 'convert failed: %r' % err)
    ce, oe = run_gcrun(gcrun, elf_path)
    cd, od = run_gcrun(gcrun, dol_path)
    expect(ce == 0 and cd == 0, 'exit codes elf %d dol %d' % (ce, cd))
    expect(oe == od, 'dol report differs from elf report')
    expect('outcome=completed' in oe and 'result_check0=0x00001239' in oe, 'completing program report: %r' % oe)
    m = re.search(r'retired=(\d+)', oe)
    expect(m and int(m.group(1)) > 0, 'retired count missing')
    # a program that does not finish is the same bound-exceeded run in both containers
    img = ds.make_elf([(0x80003100, ds.words([LOOP]), 5, None)])
    p = write(tmp, 'l.elf', img)
    tool('tools/devkit_dol.py', 'convert', p, '--out', os.path.join(tmp, 'l.dol'))
    r = []
    for q in (p, os.path.join(tmp, 'l.dol')):
        x = subprocess.run([gcrun, q, '--max-instructions', '5000'], stdout=subprocess.PIPE, timeout=25)
        r.append((x.returncode, x.stdout))
    expect(r[0] == r[1] and r[0][0] == 12, 'bound-exceeded run differs between ELF and DOL: %r' % (r,))


# ---- agreement of the three result-block statements --------------------------------------------------------------
def agreement(header, ld, start, runner):
    """Return a list of disagreements between the C header, link script, start file and runner source."""
    errs = []
    m = re.search(r'#define\s+GC_RESULT_ADDRESS\s+(0x[0-9A-Fa-f]+)u', header)
    n = re.search(r'#define\s+GC_RESULT_MAGIC\s+(0x[0-9A-Fa-f]+)u', header)
    if not m or not n:
        return ['header lacks the address or magic definition']
    addr, magic = int(m.group(1), 16), int(n.group(1), 16)
    g = re.findall(r'\.gcresult\s+(0x[0-9A-Fa-f]+)', ld)
    if g != ['0x%08X' % addr] and [int(x, 16) for x in g] != [addr]:
        errs.append('link script places the result block at %r, header says 0x%08x' % (g, addr))
    lis = re.search(r'lis\s+4,\s*(0x[0-9A-Fa-f]+)', start)
    if not lis or int(lis.group(1), 16) != addr >> 16 or addr & 0xFFFF:
        errs.append('start file addresses the block through %r, header says 0x%08x' % (lis and lis.group(1), addr))
    hi = re.search(r'lis\s+5,\s*(0x[0-9A-Fa-f]+)', start)
    lo = re.search(r'ori\s+5,\s*5,\s*(0x[0-9A-Fa-f]+)', start)
    if not hi or not lo or (int(hi.group(1), 16) << 16 | int(lo.group(1), 16)) != magic:
        errs.append('start file stores a magic other than 0x%08x' % magic)
    comment = re.search(r'GC_RESULT_ADDRESS\s+(0x[0-9A-Fa-f]+)', start)
    if not comment or int(comment.group(1), 16) != addr:
        errs.append('start file comment does not repeat the header address')
    size = re.search(r'\.\s*\+=\s*(\d+)', ld[ld.find('.gcresult'):]) if '.gcresult' in ld else None
    total = re.search(r'#define\s+GC_RESULT_LOG_BYTES\s+(\d+)u', header)
    off = re.search(r'#define\s+GC_RESULT_LOG_OFFSET\s+(\d+)u', header)
    if not size or not total or not off or int(size.group(1)) != int(total.group(1)) + int(off.group(1)):
        errs.append('link script reserves a block size other than the header layout')
    if 'gc_result.h' not in runner or re.search(r'0x80[Ff]0', runner):
        errs.append('runner must take the address from the header only')
    return errs


def c_agreement(tmp):
    h, ld, st, rn = (read('devkit/include/gc_result.h'), read('devkit/link.ld'), read('devkit/start.s'),
                     read('tools/gcrun.c'))
    expect(agreement(h, ld, st, rn) == [], 'result block statements disagree: %r' % agreement(h, ld, st, rn))
    # planted disagreements must each be noticed
    expect(agreement(h, ld.replace('0x80F00000', '0x80F10000'), st, rn), 'moved link address not noticed')
    expect(agreement(h, ld, st.replace('lis 4,0x80F0', 'lis 4,0x80F1'), rn), 'moved start address not noticed')
    expect(agreement(h, ld, st.replace('0x5231', '0x5232'), rn), 'changed start magic not noticed')
    expect(agreement(h.replace('0x47435231u', '0x47435232u'), ld, st, rn), 'changed header magic not noticed')
    expect(agreement(h.replace('0x80F00000u', '0x80F00004u'), ld, st, rn), 'changed header address not noticed')
    expect(agreement(h, ld.replace('16412', '16408'), st, rn), 'changed reserved size not noticed')
    expect(agreement(h, ld, st, rn + '\nstatic const unsigned a = 0x80F00000;'), 'runner literal not noticed')
    # the address stays inside RAM and clear of the kit's heap, stack and text
    addr = int(re.search(r'GC_RESULT_ADDRESS\s+(0x[0-9A-Fa-f]+)u', h).group(1), 16)
    heap_end = int(re.search(r'gc_heap_end\s*=\s*(0x[0-9A-Fa-f]+)', ld).group(1), 16)
    expect(heap_end <= addr < 0x81000000 - 0x10000, 'result block not between heap end and stack: 0x%08x' % addr)


def c_numbers(tmp):
    """The limits the tools and the page state equal what the loader and the header say."""
    dol = read('src/dol.c')
    expect('i<18' in dol and 'i<7' in dol, 'DOL loader section counts changed (18 and 7)')
    lp = read('src/load_plan.h')
    expect('GC_MAX_SEGMENTS 32u' in lp, 'loader segment limit changed from 32')
    expect(ds.MAX_SEGMENTS == 32, 'scan segment limit is not 32')
    ram = int(re.search(r'GC_HOMEBREW_RAM_SIZE\s+UINT32_C\((0x[0-9A-Fa-f]+)\)', read('include/gamecubicle/gamecubicle.h')).group(1), 16)
    expect(ram == ds.MAX_SIZE == 24 * 1024 * 1024, 'mapped size is not 24 MiB')
    import devkit_dol as dd
    expect((dd.TEXT_SLOTS, dd.DATA_SLOTS) == (7, 11), 'converter slot counts are not 7 and 11')
    expect(ds.RAM_BASE == 0x80000000 and ds.RAM_END == 0x81800000, 'RAM window differs')
    # the page states every limit it promises
    page = read('docs/devkit.md').lower()
    for need in ('integer', 'floating', '64-bit', '-o2', '-os', '24 mib', '18 dol sections', '32 elf program headers',
                 'big endian', 'unverified', 'pinned zig', 'no license'):
        expect(need in page, 'docs/devkit.md lacks: ' + need)


def c_self_tests(tmp):
    for t in ('devkit_scan.py', 'devkit_dol.py'):
        code, out, err = tool('tools/' + t, '--self-test')
        expect(code == 0 and 'PASS' in out, '%s self-test: %d %r %r' % (t, code, out, err))


def c_platform_guest(tmp, gcrun):
    """The committed frame guest runs to completion under the command-line runner."""
    scale = os.environ.get('GC_TEST_TIMEOUT_SCALE', '')
    limit = 45 * (int(scale) if re.fullmatch(r'[1-9][0-9]?', scale) else 1)
    r = subprocess.run([gcrun, os.path.join(ROOT, 'fixtures', 'platform', 'frames.dol')], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=limit)
    out = r.stdout.decode()
    expect(r.returncode == 0 and 'outcome=completed' in out.splitlines(),
           'frame guest: code %d, %r' % (r.returncode, out))


CASES = [('scan_planted', c_scan_planted), ('dol_refusals', c_dol_refusals), ('dol_equals_elf', c_dol_equals_elf),
         ('agreement', c_agreement), ('numbers', c_numbers), ('self_tests', c_self_tests),
         ('platform_guest', c_platform_guest)]


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    gcrun = os.path.abspath(argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        for name, fn in CASES:
            if fn in (c_dol_equals_elf, c_platform_guest):
                fn(tmp, gcrun)
            else:
                fn(tmp)
    if failures:
        print('DEVKIT_CONTROLS_FAIL cases=%d failures=%d' % (len(CASES), len(failures)))
        return 1
    print('DEVKIT_CONTROLS_PASS cases=%d' % len(CASES))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
