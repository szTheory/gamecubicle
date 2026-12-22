"""Compiler-free controls for the gcrun runner over hand-built ELF and DOL images.

usage: runner_controls.py <gcrun> [--only name[,name...]]

Every image is built here from raw instruction words, so the controls need no compiler, SDK or CRT. Each case
checks the report fields and the exit code of the contract in tools/gcrun.c. Exit 0 when every selected case
passes; any failure prints the case and exits 1.
"""
import os
import struct
import subprocess
import sys
import tempfile

RESULT = 0x80F00000
MAGIC = 0x47435231
ENTRY = 0x80003100
FIELDS = ["format", "outcome", "stop", "pc", "refused_word", "retired", "xer", "result_status",
          "result_check0", "result_check1", "result_check2", "result_check3", "log_length", "log_hex"]


# ---- instruction encoders (only what the programs need) ------------------------------------------------
def addi(rd, ra, imm): return (14 << 26) | (rd << 21) | (ra << 16) | (imm & 0xFFFF)
def addis(rd, ra, imm): return (15 << 26) | (rd << 21) | (ra << 16) | (imm & 0xFFFF)
def addic(rd, ra, imm): return (12 << 26) | (rd << 21) | (ra << 16) | (imm & 0xFFFF)
def ori(ra, rs, imm): return (24 << 26) | (rs << 21) | (ra << 16) | (imm & 0xFFFF)
def stw(rs, ra, d): return (36 << 26) | (rs << 21) | (ra << 16) | (d & 0xFFFF)
def fadds(frd, fra, frb): return (59 << 26) | (frd << 21) | (fra << 16) | (frb << 11) | (21 << 1)
def b(disp): return (18 << 26) | (disp & 0x03FFFFFC)
def li(rd, imm): return addi(rd, 0, imm)
def lis(rd, imm): return addis(rd, 0, imm)


LOOP = b(0)  # branch to itself


def finish(status=0, extra=()):
    """Result-block writer: base in r3, status stored before the magic, then loop."""
    return ([lis(3, RESULT >> 16), lis(4, MAGIC >> 16), ori(4, 4, MAGIC & 0xFFFF)] + list(extra)
            + [li(5, status), stw(5, 3, 4), stw(4, 3, 0), LOOP])


# ---- container writers ---------------------------------------------------------------------------------
def words(ws): return b"".join(struct.pack(">I", w & 0xFFFFFFFF) for w in ws)


def elf(ws, extra_types=(), pad_headers=0, entry=ENTRY):
    """ELF32 big-endian PowerPC with one PT_LOAD segment plus optional extra program headers."""
    code = words(ws)
    nph = 1 + len(extra_types) + pad_headers
    data_off = 52 + 32 * nph
    ehdr = b"\x7fELF" + bytes([1, 2, 1, 0, 0]) + bytes(7)
    ehdr += struct.pack(">HHIIIIIHHHHHH", 2, 20, 1, entry, 52, 0, 0, 52, 32, nph, 0, 0, 0)
    phs = struct.pack(">IIIIIIII", 1, data_off, ENTRY, ENTRY, len(code), len(code), 5, 4)
    for t in extra_types:
        phs += struct.pack(">IIIIIIII", t, 0, 0, 0, 0, 0, 0, 0)
    for _ in range(pad_headers):
        phs += struct.pack(">IIIIIIII", 0, 0, 0, 0, 0, 0, 0, 0)
    return ehdr + phs + code


def dol(ws, entry=ENTRY):
    code = words(ws)
    h = bytearray(0x100)
    struct.pack_into(">I", h, 0x00, 0x100)       # text section 0 offset
    struct.pack_into(">I", h, 0x48, ENTRY)       # text section 0 address
    struct.pack_into(">I", h, 0x90, len(code))   # text section 0 size
    struct.pack_into(">I", h, 0xE0, entry)
    return bytes(h) + code


def parse(out):
    d = {}
    for line in out.decode().splitlines():
        k, _, v = line.partition("=")
        d[k] = v
    return d


class Runner:
    def __init__(self, exe, tmp):
        self.exe, self.tmp, self.n = exe, tmp, 0

    def path(self, data):
        self.n += 1
        p = os.path.join(self.tmp, "img%d.bin" % self.n)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def run(self, data, *args, raw=None):
        target = raw if raw is not None else self.path(data)
        r = subprocess.run([self.exe, target, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
        return r.returncode, r.stdout, r.stderr


failures = []


def expect(cond, what):
    if not cond:
        failures.append(what)
        print("FAIL:", what)


def report_ok(code, out, want_code, want_outcome, case):
    expect(code == want_code, "%s: exit %d, want %d" % (case, code, want_code))
    d = parse(out)
    expect(d.get("outcome") == want_outcome, "%s: outcome %r, want %r" % (case, d.get("outcome"), want_outcome))
    return d


def check_fields(d, case):
    expect(list(d.keys()) == FIELDS, "%s: report fields %r" % (case, list(d.keys())))
    expect(d.get("format") == "gcrun-1", "%s: format" % case)


def c_completes(r):
    code, out, _ = r.run(elf(finish()))
    d = report_ok(code, out, 0, "completed", "completes")
    check_fields(d, "completes")
    expect(out.decode().splitlines()[0] == "format=gcrun-1", "completes: first line")
    expect(d["result_status"] == "0x00000000", "completes: status")


def c_guest_failed(r):
    code, out, _ = r.run(elf(finish(status=5)))
    d = report_ok(code, out, 13, "guest_failed", "guest_failed")
    expect(d["result_status"] == "0x00000005", "guest_failed: status field")


def c_bound(r):
    for n in (10000, 4097, 4096, 1):
        code, out, _ = r.run(elf([LOOP]), "--max-instructions", str(n))
        d = report_ok(code, out, 12, "bound_exceeded", "bound %d" % n)
        expect(d["retired"] == str(n), "bound %d: retired %s" % (n, d["retired"]))
        expect(d["stop"] == "GC_BUDGET_EXHAUSTED", "bound %d: stop" % n)


def c_boundary(r):
    prog = finish()  # the magic is written by the sixth instruction (index 5 is stw magic after li, stw status)
    n = len(prog) - 1  # every word before the loop
    code, out, _ = r.run(elf(prog), "--max-instructions", str(n))
    d = report_ok(code, out, 0, "completed", "boundary last permitted")
    expect(d["retired"] == str(n), "boundary: retired %s want %d" % (d["retired"], n))
    code, out, _ = r.run(elf(prog), "--max-instructions", str(n - 1))
    d = report_ok(code, out, 12, "bound_exceeded", "boundary one short")
    expect(d["retired"] == str(n - 1), "boundary short: retired %s" % d["retired"])


def c_refused(r):
    word = 0x10000000  # opcode 4 (paired-single family): outside homebrew-cpu-1
    code, out, _ = r.run(elf([lis(3, 1), word, LOOP]))
    d = report_ok(code, out, 10, "refused", "refused")
    expect(d["stop"] == "GC_UNSUPPORTED", "refused: stop %s" % d["stop"])
    expect(d["refused_word"] == "0x10000000", "refused: word %s" % d["refused_word"])
    expect(d["pc"] == "0x%08x" % (ENTRY + 4), "refused: pc %s" % d["pc"])
    expect(d["retired"] == "1", "refused: retired %s" % d["retired"])


def c_profile8_fp(r):
    # 0xec64282a is `fadds f3,f4,f5`: the first FP form homebrew-fpu-1 admits and homebrew-cpu-1 refuses.
    word = fadds(3, 4, 5)
    expect(word == 0xEC64282A, "profile8 fadds: encoder word %#010x" % word)
    code, out, _ = r.run(elf([word] + finish()), "--profile", "8")
    d = report_ok(code, out, 0, "completed", "profile8 fadds")
    check_fields(d, "profile8 fadds")
    expect(d["result_status"] == "0x00000000", "profile8 fadds: status %s" % d["result_status"])
    code, out, _ = r.run(elf([word] + finish()))  # no option: the default profile is 7
    d = report_ok(code, out, 10, "refused", "default fadds")
    expect(d["stop"] == "GC_UNSUPPORTED", "default fadds: stop %s" % d["stop"])
    expect(d["refused_word"] == "0xec64282a", "default fadds: word %s" % d["refused_word"])


def c_profile7_fp(r):
    word = fadds(3, 4, 5)
    code, out, _ = r.run(elf([word] + finish()), "--profile", "7")
    d = report_ok(code, out, 10, "refused", "profile7 fadds")
    expect(d["stop"] == "GC_UNSUPPORTED", "profile7 fadds: stop %s" % d["stop"])
    expect(d["refused_word"] == "0x%08x" % word, "profile7 fadds: word %s" % d["refused_word"])
    expect(d["pc"] == "0x%08x" % ENTRY, "profile7 fadds: pc %s" % d["pc"])
    expect(d["retired"] == "0", "profile7 fadds: retired %s" % d["retired"])


def c_fault(r):
    store = stw(3, 3, 0)
    code, out, _ = r.run(elf([lis(3, 0x8180), store, LOOP]))
    d = report_ok(code, out, 11, "faulted", "fault")
    expect(d["stop"] == "GC_MEMORY_FAULT", "fault: stop %s" % d["stop"])
    expect(d["refused_word"] == "0x%08x" % store, "fault: word %s" % d["refused_word"])
    expect(d["pc"] == "0x%08x" % (ENTRY + 4), "fault: pc %s" % d["pc"])


def c_log_checks(r):
    extra = [lis(6, 0x6162), ori(6, 6, 0x6364), stw(6, 3, 28), li(7, 4), stw(7, 3, 24),
             li(8, 0x11), stw(8, 3, 8), li(8, 0x22), stw(8, 3, 12), li(8, 0x33), stw(8, 3, 16), li(8, 0x44), stw(8, 3, 20)]
    code, out, _ = r.run(elf(finish(extra=extra)))
    d = report_ok(code, out, 0, "completed", "log_checks")
    expect(d["log_length"] == "4" and d["log_hex"] == "61626364", "log_checks: log %s %s" % (d["log_length"], d["log_hex"]))
    got = [d["result_check%d" % i] for i in range(4)]
    expect(got == ["0x00000011", "0x00000022", "0x00000033", "0x00000044"], "log_checks: checks %r" % got)


def c_xer(r):
    extra = [li(9, -1), addic(10, 9, 1)]
    code, out, _ = r.run(elf(finish(extra=extra)))
    d = report_ok(code, out, 0, "completed", "xer")
    expect(d["xer"] == "0x20000000", "xer: %s" % d["xer"])


def c_dol(r):
    code, out, _ = r.run(dol(finish(status=0)))
    report_ok(code, out, 0, "completed", "dol")
    code, out, _ = r.run(dol(finish(status=9)))
    report_ok(code, out, 13, "guest_failed", "dol failing")


def c_note_header(r):
    # The loader skips program header types 0, 4 and 6; a note header is accepted, not rejected.
    code, out, _ = r.run(elf(finish(), extra_types=(4,)))
    report_ok(code, out, 0, "completed", "note header skipped")


def c_tls_header(r):
    for t in (7, 0x6474E553):  # PT_TLS and GNU_PROPERTY: refused, which is why the link script needs explicit PHDRS
        code, out, _ = r.run(elf(finish(), extra_types=(t,)))
        d = report_ok(code, out, 3, "load_rejected", "header type %#x" % t)
        expect(d.get("status") == "GC_UNSUPPORTED_CONTENT", "header type %#x: status %s" % (t, d.get("status")))


def c_headers33(r):
    code, out, _ = r.run(elf(finish(), pad_headers=32))  # 1 load + 32 padding = 33 headers
    d = report_ok(code, out, 3, "load_rejected", "33 headers")
    expect(d.get("status") == "GC_MALFORMED_CONTENT", "33 headers: status %s" % d.get("status"))
    code, out, _ = r.run(elf(finish(), pad_headers=31))  # exactly 32 is accepted
    report_ok(code, out, 0, "completed", "32 headers")


def c_not_a_container(r):
    code, out, _ = r.run(b"\x00" * 100)
    d = report_ok(code, out, 3, "load_rejected", "not a container")
    expect(d.get("status", "").startswith("GC_"), "not a container: status named")


def c_missing_and_oversize(r):
    code, out, _ = r.run(None, raw=os.path.join(r.tmp, "does-not-exist"))
    d = report_ok(code, out, 3, "load_rejected", "missing file")
    expect(d.get("status") == "file_unreadable", "missing file: status")
    big = os.path.join(r.tmp, "big.bin")
    with open(big, "wb") as f:
        f.truncate(0x02000000 + 1)
    code, out, _ = r.run(None, raw=big)
    d = report_ok(code, out, 3, "load_rejected", "oversize file")
    expect(d.get("status", "").startswith("GC_"), "oversize file: gc_status named (%s)" % d.get("status"))


def c_usage(r):
    img = r.path(elf(finish()))
    bad = [[], [img, "--max-instructions"], [img, "--max-instructions", "0"], [img, "--max-instructions", "abc"],
           [img, "--max-instructions", "-1"], [img, "--max-instructions", "+5"], [img, "--max-instructions", ""],
           [img, "--max-instructions", "1000000001"], [img, "--max-instructions", "99999999999"],
           [img, "--max-instructions", "5", "--max-instructions", "6"], [img, "--bogus"], [img, img],
           ["--max-instructions", "5"],
           [img, "--profile"], [img, "--profile", "9"], [img, "--profile", "6"], [img, "--profile", "0"],
           [img, "--profile", "abc"], [img, "--profile", "8", "--profile", "7"], ["--profile", "8"]]
    for args in bad:
        p = subprocess.run([r.exe, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
        expect(p.returncode == 2, "usage %r: exit %d" % (args[1:], p.returncode))
        expect(p.stdout == b"", "usage %r: stdout not empty" % (args[1:],))


def c_max_accepted(r):
    code, out, _ = r.run(elf(finish()), "--max-instructions", "1000000000")
    report_ok(code, out, 0, "completed", "max accepted")


def c_determinism(r):
    image = elf(finish(extra=[lis(6, 0x6162), ori(6, 6, 0x6364), stw(6, 3, 28), li(7, 4), stw(7, 3, 24)]))
    a = r.run(image)
    for _ in range(2):
        expect(r.run(image)[:2] == a[:2], "determinism: repeat run differs")
    spin = r.run(elf([LOOP]), "--max-instructions", "9000")
    expect(r.run(elf([LOOP]), "--max-instructions", "9000")[:2] == spin[:2], "determinism: bound run differs")


CASES = [("completes", c_completes), ("guest_failed", c_guest_failed), ("bound", c_bound), ("boundary", c_boundary),
         ("refused", c_refused), ("profile8_fp", c_profile8_fp), ("profile7_fp", c_profile7_fp), ("fault", c_fault),
         ("log_checks", c_log_checks), ("xer", c_xer), ("dol", c_dol),
         ("note_header", c_note_header), ("tls_header", c_tls_header), ("headers33", c_headers33),
         ("not_a_container", c_not_a_container), ("missing_and_oversize", c_missing_and_oversize),
         ("usage", c_usage), ("max_accepted", c_max_accepted), ("determinism", c_determinism)]


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    only = None
    if len(argv) == 4 and argv[2] == "--only":
        only = set(argv[3].split(","))
    elif len(argv) != 2:
        print(__doc__)
        return 2
    names = {n for n, _ in CASES}
    if only is not None and not only <= names:
        print("unknown case", sorted(only - names))
        return 2
    ran = 0
    with tempfile.TemporaryDirectory() as tmp:
        r = Runner(os.path.abspath(argv[1]), tmp)
        for name, fn in CASES:
            if only is None or name in only:
                fn(r)
                ran += 1
    if failures:
        print("RUNNER_CONTROLS_FAIL cases=%d failures=%d" % (ran, len(failures)))
        return 1
    print("RUNNER_CONTROLS_PASS cases=%d" % ran)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
