#!/usr/bin/env python3
"""Classify the final audio guest offline. Only --generate invokes the guest producer."""
import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import probe_irq as irq
import producer

ROOT = producer.ROOT
DIR = Path("fixtures/ai-probe")
RULE = DIR / "form-rule.json"
FREEZE = "fixtures/ai-oracle/freeze.json"
PHASE_ENTRY = "a82dff384c8e42534224d2a845a4e26029dc8dd6"
ENTRY_TREE = "e3728c73b455ca2d62ee195457a1fc1f97afc3fc"
LAYOUT = {".vector": (0x80000500, "audio_vector"), ".start": (0x80003100, "_start"),
          ".isr": (0x80003200, "audio_isr"), ".main": (0x80003800, "audio_main"),
          ".fill": (0x80004000, "audio_fill")}
ROLES = {"compiled": {"guest.c": [".main", ".fill"], "start.s": [".vector", ".start", ".isr"]},
         "assembly": {"fallback.s": [".main", ".fill"], "start.s": [".vector", ".start", ".isr"]}}
CUT = {"semantic": 2, "total": 3, "declared": 0}
FLAGS = producer.build_surface.FLAGS[:-3]
ARGV = {"compiled": FLAGS + ["probe.elf", "start.s", "guest.c"],
        "assembly": FLAGS + ["fallback.elf", "start.s", "fallback.s"]}
require = producer.require
sha = producer.sha
ORACLE_HASH = "04fda2b5eff9db4ba5ba083e2ca34b3dc1684819e1bcabc27195963c8e41ac76"

# Existing masks are inherited from the last IRQ probe. Split link and BO fields and
# add only forms implemented by the interrupt-capable phase-entry interpreter.
def masks():
    result = []
    for name, mask, value, nonzero in irq.INTERPRETER_AT_PHASE_START:
        if name == "b":
            result.extend([(n, mask | 1, value | lk, nonzero) for lk, n in enumerate(("b", "bl"))])
        else:
            if name == "bc":
                name += "-bo%d" % (value >> 21 & 31)
            result.append((name, mask, value, nonzero))
    result.extend([("mfmsr", 0xfc1fffff, 0x7c0000a6, 0),
                   ("mtmsr", 0xfc1fffff, 0x7c000124, 0), ("rfi", 0xffffffff, 0x4c000064, 0)])
    for spr, reg in [(22, "dec"), (26, "srr0"), (27, "srr1")]:
        for xo, move in [(339, "mfspr"), (467, "mtspr")]:
            result.append((move+"-"+reg, 0xfc1fffff, 0x7c000000 | spr << 16 | xo << 1, 0))
    return tuple(result)


BASELINE = masks()


def existing(word, table=BASELINE):
    for name, mask, value, nonzero in table:
        if word & mask == value and (not nonzero or word & nonzero):
            if name != "lwzux" or (word >> 16 & 31) != (word >> 21 & 31):
                return name
    return None


# Strict allowlist of classifiable *novel* scalar forms. Never infer support from a
# primary opcode alone. Reserved operands and undeclared instruction families are errors.
def novel(word):
    op = word >> 26
    rc = word & 1
    xo = (word >> 1) & 1023
    if word == 0x4c00012c:
        return "isync"
    immediate = {7: "mulli", 8: "subfic", 12: "addic", 13: "addic.", 25: "oris",
                 26: "xori", 27: "xoris", 29: "andis.", 34: "lbz", 42: "lha"}
    if op in immediate:
        return immediate[op]
    dest, base = word >> 21 & 31, word >> 16 & 31
    if op in (33, 35, 39, 41, 43, 45) and base and (op in (39, 45) or base != dest):
        return {33:"lwzu", 35:"lbzu", 39:"stbu", 41:"lhzu", 43:"lhau", 45:"sthu"}[op]
    if op in (10, 11) and not word & 0x00600000:
        return ("cmpli" if op == 10 else "cmpi") + "-cr%d" % (word >> 23 & 7)
    if op in (20, 21, 23):
        return {20: "rlwimi", 21: "rlwinm", 23: "rlwnm"}[op] + ("." if rc else "")
    if op == 31:
        if xo in (0,32) and not rc and not word & 0x00600000:
            return ("cmpl" if xo else "cmp") + "-cr%d" % (word >> 23 & 7)
        arithmetic = {24: "slw", 28: "and", 40: "subf", 60: "andc", 124: "nor",
                      235: "mullw", 266: "add", 284:"eqv", 316: "xor", 412:"orc", 444: "or",
                      476:"nand", 536: "srw", 792:"sraw", 824: "srawi"}
        if xo in arithmetic:
            return arithmetic[xo] + ("." if rc else "")
        if xo in (26, 104, 922, 954) and not word & 0xf800:
            return {26:"cntlzw", 104: "neg", 922: "extsh", 954: "extsb"}[xo] + ("." if rc else "")
        if xo in (151, 279, 407) and not rc:
            return {151: "stwx", 279: "lhzx", 407: "sthx"}[xo]
    raise ValueError("unknown or disallowed encoding %08x" % word)


def classify_sections(sections, route):
    require(set(sections) == set(LAYOUT) and all(sections.values()), "section coverage")
    observed, new = {}, {"declared": set(), "emergent": set()}
    for section, words in sections.items():
        attribution = "emergent" if route == "compiled" and section in ROLES["compiled"]["guest.c"] else "declared"
        counts = Counter()
        for word in words:
            name = existing(word)
            if not name:
                name = novel(word)
                new[attribution].add(name)
            counts[name] += 1
        observed[section] = dict(attribution=attribution, words=len(words), forms=dict(sorted(counts.items())))
    totals = {"semantic": len(new["emergent"] - {"isync"}), "total": len(new["emergent"]),
              "declared": len(new["declared"])}
    margins = {key: cap - totals[key] for key, cap in CUT.items()}
    return dict(sections=observed, new_forms={k: sorted(v) for k, v in new.items()}, counts=totals,
                margins=margins, cut_verdict="within-cut" if min(margins.values()) >= 0 else "over-cut")


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def read(path, cap=1024*1024):
    return irq.read_bounded(path, cap)


def check_plain_c(data):
    # Freestanding input needs no preprocessing directives except literal #defines.
    # Reject line splices, token pasting, alternative directive spellings and escapes.
    src = re.sub(r"/\*.*?\*/|//[^\n]*", " ", data.decode("ascii"), flags=re.S)
    require(not any(s in data.decode("ascii") for s in ("\\", "??", "%:", "##")),
            "C preprocessing bypass")
    require(not re.search(r"^\s*#(?!\s*define\s+[A-Za-z_]\w*[ \t]+[^#\n]+$)", src, re.M),
            "C preprocessing directive")
    require(not re.search(r"\b(?:_*asm_*|__builtin_\w*|_Pragma|__attribute(?!__\b))\b", src), "inline assembly")
    clean = re.sub(r'__attribute__\(\(section\("\.audio\.(main|fill)"\), noinline\)\)', "", src)
    require('"' not in clean and "__attribute" not in clean, "unexplained C attribute or literal")


def linked(data):
    header = irq.parse_elf(data)
    require(header["type"] == 2 and header["entry"] == LAYOUT[".start"][0] and not header["undefined"],
            "non-linked product or undefined helper")
    require(irq.loader_compatible(header["segments"]), "loader alignment")
    h = struct.unpack_from(">HHIIIIIHHHHHH", data, 16)
    require(data[:16] == bytes.fromhex("7f454c46010201000000000000000000") and h[6:8] == (0, 52),
            "ELF identity")
    sh = [struct.unpack_from(">10I", data, h[5]+40*i) for i in range(h[11])]
    def contents(row):
        require(row[4]+row[5] <= len(data), "section bounds")
        return data[row[4]:row[4]+row[5]]
    names = contents(sh[h[12]])
    named = {irq.cstring(names, row[0]): row for row in sh}
    require(len(named) == len(sh) and set(named) == set(LAYOUT) | {"", ".symtab", ".strtab", ".shstrtab"},
            "unexpected section, relocation or missing role")
    sym = named[".symtab"]
    require(sym[1:3] == (2, 0) and sym[9] == 16 and sh[sym[6]] == named[".strtab"], "symbol table")
    strings = contents(named[".strtab"])
    functions = {}
    for index, (name, addr, size, info, _, section) in enumerate(struct.iter_unpack(">IIIBBH", contents(sym))):
        require(index == 0 or section != 0, "undefined helper")
        if info & 15 == 2:
            require(0 < section < len(sh), "function section")
            key = irq.cstring(strings, name)
            require(key not in functions, "duplicate function")
            functions[key] = (section, addr, size)
        elif 0 < section < len(sh) and sh[section][2] & 4:
            require(info & 15 in (0, 3) and not size, "data in executable section")
    require(set(functions) == {fn for _, fn in LAYOUT.values()}, "function inventory")
    segments = []
    ranges = []
    for name, (address, fn) in LAYOUT.items():
        row = named[name]
        require(row[1:4] == (1, 6, address) and row[5] and row[5] % 4 == 0 and
                functions[fn] == (sh.index(row), address, row[5]), "instruction attribution " + name)
        require(name != ".vector" or row[5] == 4, "vector size")
        segments.append([1, row[4], address, address, row[5], row[5], 5, row[8]])
        ranges.append((address, address+row[5]))
    require(sorted(header["segments"]) == sorted(segments) and
            all(a[1] <= b[0] for a,b in zip(sorted(ranges), sorted(ranges)[1:])), "executable coverage")
    return dict(header["sections"])


# Literal, named corpus independent of mask construction. Integer memory controls use
# the tagged forms_api convention r4=mapped base, r5=zero. Interrupt controls use
# int_forms_api's DOL loader and legal MSR/SRR state before each one-word observation.
ACCEPT = """
addi 38600001
addis 3c608000
ori 60630001
rlwinm 5463003e
rlwimi 5063003e
andi. 70630001
lwz 80640000
stw 90640000
stwu 94640000
stb 98640000
lhz a0640000
sth b0640000
cmpi 2c030000
cmpli 28030000
b 48000004
bl 48000005
bc-bo4 40820004
bc-bo12 41820004
bdnz 42000004
blr 4e800020
bclr-bo12 4d820020
lwzx 7c64282e
cmpl 7c042840
subf 7c642850
lwzux 7c64286e
stwux 7c64296e
dcbf 7c0428ac
stbx 7c6429ae
add 7c642a14
or 7c642b78
sync 7c0004ac
eieio 7c0006ac
mflr 7c6802a6
mtlr 7c6803a6
mtctr 7c6903a6
mfspr-tbl 7c6c42a6
mfspr-tbu 7c6d42a6
mftb-tbl 7c6c42e6
mftb-tbu 7c6d42e6
mfmsr 7c6000a6
mtmsr 7c600124
rfi 4c000064
mfspr-dec 7c7602a6
mtspr-dec 7c7603a6
mfspr-srr0 7c7a02a6
mtspr-srr0 7c7a03a6
mfspr-srr1 7c7b02a6
mtspr-srr1 7c7b03a6
"""
REFUSE = """
rlwinm-rc 5463003f
rlwimi-rc 5063003f
cmpi-L 2c230000
cmpi-reserved 2c430000
cmpli-cr 28830000
cmpl-cr 7c842840
cmpl-L 7c242840
cmpl-reserved 7c442840
cmpl-rc 7c042841
b-absolute 48000006
bc-link 40820005
bc-absolute 41820006
bc-bo 41a20004
bdnz-link 42000005
bclr-bh 4d820820
bclr-bo 4da20020
blr-link 4e800021
lwzx-rc 7c64282f
lwzux-rc 7c64286f
lwzux-ra0 7c60286e
lwzux-ra-eq-rd 7c63286e
stwu-ra0 94600000
stwux-ra0 7c60296e
stwux-rc 7c64296f
stbx-rc 7c6429af
or-rc 7c642b79
add-oe 7c642e14
add-rc 7c642a15
subf-oe 7c642c50
dcbf-reserved 7c2428ac
sync-reserved 7c2004ac
eieio-reserved 7c000eac
mfspr-ctr 7c6902a6
mfspr-unassigned 7c7102a6
mtspr-unassigned 7c7103a6
mftb-number 7c6e42e6
mfspr-srr0-rc 7c7a02a7
mtspr-srr1-rc 7c7b03a7
mfmsr-reserved 7c6100a6
mtmsr-reserved 7c610124
mtmsr-rc 7c600125
rfi-reserved 4c010064
rfi-rc 4c000065
"""


def corpus():
    return [(label, word, flag) for group, flag in ((ACCEPT, True), (REFUSE, False))
            for label, word in (line.split() for line in group.strip().splitlines())]


DRIVER = """
int main(void) {
    unsigned word;
    while (scanf("%x", &word) == 1) {
        uint32_t words[16];
        struct rv regs[] = {{3, 0x8000}, {4, 0x80004000}, {6, ENTRY}};
        unsigned n = (unsigned)prologue(words, regs, 3, 0);
        words[n++] = 0x7cda03a6; words[n++] = 0x7c7b03a6; words[n] = word;
        gc_machine *m = NULL; gc_progress p;
        if (!build(words, n + 1, NULL, 0, GC_PROFILE_HOMEBREW_INT, &m) ||
            gc_advance(m, n, &p) != GC_OK || p.stop != GC_BUDGET_EXHAUSTED ||
            p.retired != n || p.pc != ENTRY + 4*n ||
            gc_advance(m, 1, &p) != GC_OK) return 1;
        if (p.stop == GC_BUDGET_EXHAUSTED && p.retired == 1 && p.instruction == 0) {
            if (word == W_RFI && p.pc != ENTRY) return 2;
            printf("%08x accepted\\n", word);
        } else if (p.stop == GC_UNSUPPORTED && !p.retired && p.instruction == word && p.pc == ENTRY + 4*n)
            printf("%08x refused\\n", word);
        else return 3;
        gc_destroy(m);
    }
    return 0;
}
"""


def run(args, cwd, data=None):
    return subprocess.run(args, cwd=cwd, input=data, stdout=subprocess.PIPE, check=True, timeout=90).stdout


def decoder():
    cases = corpus()
    require(len({w for _,w,_ in cases}) == len(cases) and
            {n for n,_,ok in cases if ok} == {r[0] for r in BASELINE}, "decoder corpus membership")
    with tempfile.TemporaryDirectory(prefix="gc-ai-decoder-") as tmp:
        work = Path(tmp)
        run(["git", "clone", "-q", "--shared", "--no-checkout", str(ROOT), "entry"], work)
        src = work / "entry"
        run(["git", "checkout", "-q", "--detach", PHASE_ENTRY], src)
        require(run(["git", "rev-parse", "HEAD^{tree}"], src).decode().strip() == ENTRY_TREE, "entry tree")
        build = work / "build"
        run(["cmake", "-S", str(src), "-B", str(build), "-DBUILD_TESTING=OFF",
             "-DCMAKE_BUILD_TYPE=Release"], work)
        run(["cmake", "--build", str(build), "--target", "gamecubicle"], work)
        lib = build / "libgamecubicle.a"
        # Compile only the two pinned test helpers into the public-API driver.
        irq_tests = (src/"tests/int_forms_api.c").read_text()
        form_tests = (src/"tests/forms_api.c").read_text()
        header = '#include "gamecubicle/gamecubicle.h"\n#include <stdio.h>\n#include <string.h>\n'
        helper = irq_tests[irq_tests.index("static void put("):irq_tests.index("/* Guest register load:")]
        constants = "\n".join(line for line in (irq_tests+"\n"+form_tests).splitlines()
                              if line.startswith(("#define W_RFI ", "#define VEC_EXT ", "#define ENTRY ",
                                                  "#define CR_GT ", "#define CR_LT ", "#define CR_EQ ")))
        prologue = form_tests[form_tests.index("struct rv {"):form_tests.index("static int regs_are(")]
        (work / "observe.c").write_text(header+constants+"\n"+helper+prologue+DRIVER)
        run(["cc", "-std=c17", "-I", str(src), "-I", str(src/"include"), "observe.c",
             str(lib), "-o", "observe"], work)
        obs = run(["./observe"], work, "".join(w+"\n" for _,w,_ in cases).encode())
        library_sha = sha(lib.read_bytes())
    observed = [line.split() for line in obs.decode().splitlines()]
    require([w for w,_ in observed] == [w for _,w,_ in cases], "observation membership/order")
    expected_counts = Counter("accepted" if ok else "refused" for _,_,ok in cases)
    require(Counter(value for _,value in observed) == expected_counts and
            all((v == "accepted") == ok for (_,v),(_,_,ok) in zip(observed,cases)), "live decoder corpus outcome")
    def differences(classifier):
        return [w for w, state in observed if bool(classifier(int(w,16))) != (state == "accepted")]
    require(not differences(existing), "actual classifier mismatch")
    require(all(existing(int(w, 16)) == name for name,w,ok in cases if ok), "form identity mismatch")
    stale = tuple(row for row in BASELINE if row[0] not in ("mtmsr", "rfi"))
    widened = tuple((n, m & ~0x10000 if n == "mtmsr" else m, v, z) for n,m,v,z in BASELINE)
    faults = {name: differences(lambda word: existing(word, table))
              for name, table in (("irq-era-mtmsr-rfi", stale), ("widened-mtmsr-reserved", widened))}
    require(faults == {"irq-era-mtmsr-rfi": ["7c600124", "4c000064"],
                       "widened-mtmsr-reserved": ["7c610124"]}, "decoder sensitivity")
    return dict(phase_entry=PHASE_ENTRY, tree=ENTRY_TREE, observed_library_sha256=library_sha,
        build="CMake Release target gamecubicle, BUILD_TESTING=OFF", corpus=cases,
                counts=dict(expected_counts), observations_sha256=sha(obs), mismatches=[], sensitivity=faults)


def classifier_sha():
    data = read(Path(__file__))
    end = b"\n# End of frozen form evaluator v1.\n"
    require(data.count(end) == 1, "evaluator delimiter")
    return sha(data.split(end)[0]+end)


def form_rule(measurement):
    return dict(version=1, classifier_sha256=classifier_sha(), imported_tools_sha256={
        p: sha(read(ROOT/p)) for p in ("tools/probe_irq.py", "tools/build_surface.py", "tools/producer.py")},
        decoder=measurement, baseline_masks=BASELINE, cut=CUT, only_novel_noop="isync",
        invalid="Unknown/reserved/disallowed words, unattributed executable bytes, relocations, undefined helpers, inline assembly or missing roles refuse the input.",
        decision="One linked compiled product; any negative margin selects original assembly with zero novel forms. No tuning or ISA changes. Tool/input failure has no verdict.",
        roles=ROLES, section_address_symbol=LAYOUT, argv=ARGV, oracle_freeze_sha256=ORACLE_HASH,
        contract=dict(frames=4096, buffers=64, frames_per_buffer=64, blocks_per_buffer=8,
                      tape_address=0x80010000, mailbox_address=0x80000a00, stack_top=0x8000f000,
                      layout="Big-endian signed 16-bit left then right; first_frame_tick is the scheduled sample position.",
                      handoff="Latch buffer 0 at enable, preprogram 1 before first reload, AID ISR programs the buffer after the one just latched; stop after 64 AID observations.",
                      observations="One AI compare; 64 AID counts and low time-base observations; completion and bounded timeout are distinct."),
        rights={"guest.c":"Original freestanding setup and asymmetric integer PCM generator.",
                "start.s":"Original direct entry, external vector and interrupt handler shared by both routes.",
                "fallback.s":"Original equivalent setup and generator in existing PowerPC forms.",
                "link.ld":"Original fixed direct-entry memory layout.",
                "builder":"Project-owned probe and authenticated repository producer helpers.",
                "assets":"Integer-generated samples only; no audio assets or other external content.",
                "product":"Locally generated probe evidence, retained with source and build identities.",
                "redistribution":"No permission granted by this admission."})


def rule(root=ROOT):
    raw = read(root/RULE)
    value = irq.strict_json(raw)
    require(raw == canonical(form_rule(value["decoder"])), "changed form rule")
    d = value["decoder"]
    require(d["phase_entry"] == PHASE_ENTRY and d["tree"] == ENTRY_TREE and
            d["corpus"] == [list(c) for c in corpus()], "changed decoder evidence")
    return value


def refuse(fn, message):
    try:
        fn()
    except ValueError:
        return
    raise ValueError("control missed: "+message)


def controls():
    sections = {key:[0x60000000] for key in LAYOUT}
    def with_words(*words, role=".fill"):
        return classify_sections(dict(sections, **{role:list(words)}), "compiled")
    boundary = with_words(0x68000001, 0x64000001, 0x4c00012c)
    require(boundary["margins"] == {"semantic":0,"total":0,"declared":0} and
            boundary["cut_verdict"] == "within-cut", "exact cut")
    require(with_words(0x68000001,0x64000001,0x4c00012c,0x6c000001)["cut_verdict"] == "over-cut" and
            with_words(0x4c00012c, role=".isr")["cut_verdict"] == "over-cut", "one over or declared cut")
    require(existing(0x7c600124) and not existing(0x7c610124) and
            existing(0x48000000) != existing(0x48000001), "field identity")
    refuse(lambda: with_words(0xffffffff), "unknown word")
    refuse(lambda: classify_sections({".main":[0]}, "compiled"), "section coverage")
    refuse(lambda: linked(irq.build_elf(1,[0x60000000])), "nonlinked")
    for text in (b'__asm__("x");', b'#define CAT(a,b) a##b', b'as\\\nm("x")', b'#include "x.s"'):
        refuse(lambda: check_plain_c(text), "concealed assembly")
    value = rule()
    require(canonical(dict(value, cut={})) != canonical(form_rule(value["decoder"])), "changed rule")
    require(dict(boundary, counts={}) != with_words(0x68000001,0x64000001,0x4c00012c), "forged counts")
    return 13

# End of frozen form evaluator v1.


RULE_COMMIT = "e119ba4cfc564fafb253072fa2f7ff88718aa831"
RULE_SHA = "09dd373efa7c87d1124ed5fed13c864f3aa0e4a16243fd37398825861728a2d8"
SOURCES = {
    "guest.c":"21e958715e26bfa79d8dd8ab67d3d93abb20472778efecfbf30b8f4ce97a9dda",
    "start.s":"bafd5bc8f7531faa1a008400e85a5220b3c83ba305ca764277d51e72caa7f32d",
    "link.ld":"e54fd6f0ed16ff238dc66a54a86595d7197162a7e77f26e5c27f328d1893f947",
    "fallback.s":"bb688dd1132329bf99b62d10092f1c46f653e86e66404c6ced0a9632b01b9f66",
}
REPORT = DIR/"probe-report.json"
DECISION = DIR/"gate-decision.json"
SCRIPT = "tools/probe_ai.py"
MODEL = "tools/ai_reference.py"
VECTORS = "fixtures/ai-oracle/vectors.json"
PRODUCT = {"compiled": "probe.elf", "assembly":"fallback.elf"}
ROUTE = {"within-cut":"compiled", "over-cut":"assembly"}
SELECTED = {"compiled":"selected-compiled", "assembly":"selected-original-assembly"}
SETUP = [(0x3004,4,0x60), (0x6c04,4,0xffff), (0x6c0c,4,2048), (0x6c00,4,0x27),
         (0x500a,2,0x14), (0x5030,2,1), (0x5032,2,0), (0x5036,2,0x8008), (0x5032,2,256)]


def paths_sha(root, names):
    return {str(p):sha(read(root/p)) for p in names}


def binding_file(path):
    # The frozen receipts retain their original key. Resolve it only to the public evidence.
    if path == ".planning/phases/22-gate-cost-and-oracle/22-ORACLE-SOURCES.md":
        return "fixtures/ai-oracle/source-inventory.md"
    return path


def oracle(root):
    manifest = read(root/FREEZE)
    require(sha(manifest) == ORACLE_HASH, "oracle freeze changed")
    pins = irq.strict_json(manifest)["inputs_sha256"]
    for path, digest in pins.items():
        content = read(root/binding_file(path))
        if path == MODEL:
            delimiter = b"\n# End of frozen audio model v1.\n"
            require(content.count(delimiter) == 1, "missing oracle delimiter")
            content = content.split(delimiter)[0]+delimiter
        require(sha(content) == digest, "oracle input changed: "+path)
    return dict(pins, **{FREEZE:ORACLE_HASH})


def asm_rows(src, label):
    region = src.split(label+":",1)[1].split(".size ",1)[0]
    return [s for line in region.splitlines() if (s := line.partition("#")[0].strip()) and not s.endswith(":")]


def check_setup(c, fallback):
    # Read the actual volatile store order and widths independently from both sources.
    locations = {name:(int(addr,16)-0xcc000000, 2 if size else 4) for name,size,addr in
                 re.findall(r"#define (\w+)\s+\(\*\(volatile unsigned( short)? \*\)(0x[0-9a-f]+)u\)", c)}
    stores = [(*locations[key], int(value,0)) for key,value in
              re.findall(r"^\s+([A-Z_]+) = (0x[0-9a-f]+|\d+);", c, re.M)]
    require(stores == SETUP, "compiled MMIO setup")
    stores = []
    value = 0
    for line in asm_rows(fallback,"audio_main"):
        if m := re.fullmatch(r"li 6, (\w+)", line):
            value = int(m[1],0)
        elif m := re.fullmatch(r"ori 6, 6, (\w+)", line):
            value |= int(m[1],0)
        elif m := re.fullmatch(r"st(w|h) 6, (\w+)\(5\)", line):
            stores.append((int(m[2],0), 4 if m[1]=="w" else 2,value))
        else:
            require(line in {"mflr 10","bl audio_fill","mtlr 10","lis 5, 0xcc00","blr"}, "fallback setup opcode")
    require(stores == SETUP, "fallback MMIO setup")


def check_tape(c, fallback, expected):
    # Read the generator operands, then compare *all* frames from each recipe to the
    # independent oracle digest. This is arithmetic on source, never device execution.
    left = re.search(r"unsigned left = \(\(n & (\d+)u\) << (\d+)\) \| \(n >> (\d+)\);", c)
    right = re.search(r"unsigned right = (0x\w+)u \| \(\(n & (\d+)u\) << (\d+)\) \| \(n & (\d+)u\);", c)
    require(left and right and "*out++ = (left << 16) | right;" in c and "n != 4096" in c,
            "compiled tape formula")
    lm,ls,rs = map(int,left.groups())
    constant, bit, shift, mask = [int(x,0) for x in right.groups()]
    recipes = asm_rows(fallback,"audio_fill")
    require(recipes[:4] == ["lis 4, 0x8001","li 3, 0","li 5, 4096","mtctr 5"] and
            recipes[-5:] == ["stw 5, 0(4)","addi 4, 4, 4","addi 3, 3, 1","bdnz .Lframe","blr"],
            "fallback generator loop/stride")
    arithmetic = []
    for line in recipes[4:-5]:
        if m := re.fullmatch(r"(rlwinm|rlwimi) 5, 3, (\d+), (\d+), (\d+)", line):
            rot, first, last = map(int,m.groups()[1:])
            require(0 <= rot < 32 and 0 <= first <= last < 32, "fallback bit range")
            arithmetic.append((m[1],rot,((1 << (last-first+1))-1) << (31-last)))
        else:
            m = re.fullmatch(r"ori 5, 5, (0x[0-9a-f]+)", line)
            require(m, "fallback tape opcode")
            arithmetic.append(("ori",0,int(m[1],16)))
    digests = [hashlib.sha256(), hashlib.sha256()]
    for n in range(4096):
        l = (n & lm) << ls | n >> rs
        r = constant | (n & bit) << shift | (n & mask)
        digests[0].update(struct.pack(">HH", l, r))
        value = 0
        for op, rot, selection in arithmetic:
            if op == "ori":
                value |= selection
            else:
                rotated = ((n << rot) | (n >> (32-rot))) & selection
                value = rotated if op == "rlwinm" else (value & ~selection) | rotated
        digests[1].update(struct.pack(">I", value))
    require(all(d.hexdigest() == expected for d in digests), "tape differs from frozen oracle")


def check_sources(root=ROOT):
    frozen = rule(root)
    require(sha(read(root/RULE)) == RULE_SHA, "form-rule digest")
    pins = oracle(root)
    files = {name:read(root/DIR/name,irq.SOURCE_LIMIT) for name in SOURCES}
    require({name:sha(data) for name,data in files.items()} == SOURCES, "source tree digest")
    check_plain_c(files["guest.c"])
    source = {k:v.decode("ascii") for k,v in files.items()}
    for name, sections in ROLES["compiled"].items():
        for section in sections:
            require((".audio"+section) in source[name], "source role "+name+section)
    for name, sections in ROLES["assembly"].items():
        require(all(".audio"+s in source[name] for s in sections), "assembly roles")
    for section,(address,symbol) in LAYOUT.items():
        require(re.search(r"\s"+re.escape(section)+r"\s+0x%08x\b"%address, source["link.ld"]) and
                symbol in (source["start.s"]+source["guest.c"]), "linker or symbol layout")
    check_setup(source["guest.c"],source["fallback.s"])
    vector_rows = irq.strict_json(read(root/VECTORS))["cases"]
    tape, = [row["expected"] for row in vector_rows if row["id"]=="tape.digest_be"]
    check_tape(source["guest.c"],source["fallback.s"],tape)
    return dict(oracle=pins, tape_sha256=tape, sources=SOURCES, roles=ROLES, rights=frozen["rights"],
                contract=frozen["contract"])


def recipe():
    return dict(argv=ARGV, libraries=[], producer=irq.producer_identity(), environment={
        "LC_ALL":"C", "PATH":"/usr/bin:/bin", "HOME":"isolated/home", "TMPDIR":"isolated/tmp",
        "ZIG_GLOBAL_CACHE_DIR":"isolated/global", "ZIG_LOCAL_CACHE_DIR":"isolated/local"},
        archive_url=producer.ARCHIVE_URL, signature_url=producer.SIDECAR_URL,
        compiler_check="SHA-256 over signed archive member before extraction; exact hash and version after extraction")


def analysis(product, route):
    try:
        sections = linked(product)
    except (struct.error, IndexError, UnicodeDecodeError):
        raise ValueError("invalid linked product bounds") from None
    # Verify the actual vector and calls connect the named sections in the ELF.
    targets = set()
    for name, words in sections.items():
        pc = LAYOUT[name][0]
        for index, word in enumerate(words):
            if word >> 26 == 18 and not word & 2:
                displacement = word & 0x03fffffc
                if displacement & 0x02000000:
                    displacement -= 0x04000000
                targets.add((name,word & 1,pc+index*4+displacement))
    required = {(".vector",0,LAYOUT[".isr"][0]), (".start",1,LAYOUT[".main"][0]),
                (".main",1,LAYOUT[".fill"][0])}
    require(required <= targets and 0x4c000064 in sections[".isr"], "unconnected guest roles")
    return dict(sha256=sha(product), bytes=len(product), **classify_sections(sections,route))


def select(compiled, fallback):
    route = ROUTE[compiled["cut_verdict"]]
    require((fallback is not None) == (route == "assembly"), "fallback presence disagrees with cut")
    if fallback is not None:
        require(fallback["cut_verdict"] == "within-cut" and not any(fallback["new_forms"].values()),
                "fallback needs an unimplemented form")
    return route


def records(context, products, source_commit):
    require(re.fullmatch(r"[a-f0-9]{40}",source_commit) is not None and source_commit != RULE_COMMIT,
            "source commit")
    observations = {kind:analysis(data,kind) for kind,data in products.items()}
    compiled = observations["compiled"]
    route = select(compiled, observations.get("assembly"))
    report = dict(version=1, products=observations, recipe=recipe(), **context)
    decision = dict(version=1, cut_verdict=compiled["cut_verdict"], selected_route=SELECTED[route],
                    reason=("All three margins are nonnegative." if route=="compiled" else
                            "A negative compiled margin requires the independently checked existing-form assembly."),
                    freezing_commit=RULE_COMMIT, rule_sha256=RULE_SHA, sources_commit=source_commit,
                    classifier_sha256=classifier_sha(), sources_sha256=SOURCES,
                    selected_file=PRODUCT[route], selected_sha256=observations[route]["sha256"],
                    compiled_sha256=compiled["sha256"], recipe_sha256=sha(canonical(report["recipe"])),
                    report_sha256=sha(canonical(report)), oracle=context["oracle"],
                    tape_sha256=context["tape_sha256"], new_forms=compiled["new_forms"],
                    selected_dependencies=observations[route]["new_forms"]["emergent"],
                    margins=compiled["margins"], build_invocations=len(products),
                    claim="Linked instruction eligibility only. Device and installed audio behavior await later phases.")
    return report, decision


def validate_records(root, report, decision):
    for path, expected in ((REPORT,report),(DECISION,decision)):
        require(read(root/path) == canonical(expected), "stale or changed "+path.name)


def check(root=ROOT):
    context = check_sources(root)
    saved = irq.strict_json(read(root/DECISION))
    paths = [SCRIPT,RULE,*(DIR/name for name in SOURCES),REPORT,DECISION]
    products = {}
    for kind, name in PRODUCT.items():
        path = DIR/name
        if kind == "compiled" or (root/path).exists():
            products[kind] = read(root/path, irq.ELF_LIMIT)
            paths.append(path)
    report, decision = records(context,products,saved["sources_commit"])
    validate_records(root,report,decision)
    return dict(status="passed", guest_producer_invocations=0, cut_verdict=decision["cut_verdict"],
                selected_route=decision["selected_route"], bindings_sha256=context["oracle"]|paths_sha(root,paths))


def git(*args):
    return run(["git","--no-replace-objects",*map(str,args)],ROOT)


def introduced(path):
    commits = git("log","--format=%H","--diff-filter=A","HEAD","--",path).decode().splitlines()
    require(len(commits)==1,"ambiguous introduction of "+str(path))
    return commits[0]


def source_history():
    require(git("rev-parse","--is-shallow-repository").strip() == b"false", "full history required")
    require(introduced(RULE)==RULE_COMMIT and sha(git("show",RULE_COMMIT+":"+str(RULE)))==RULE_SHA,
            "frozen rule ancestry")
    # Require strict ordering and one original source commit for both complete routes.
    commits = {introduced(DIR/name) for name in SOURCES}
    require(len(commits)==1 and RULE_COMMIT not in commits, "source ancestry")
    source_commit, = commits
    git("merge-base","--is-ancestor",RULE_COMMIT,source_commit)
    for name, digest in SOURCES.items():
        require(sha(git("show",source_commit+":"+str(DIR/name)))==digest,"historical source "+name)
    return source_commit


def history():
    receipt = check()
    source = source_history()
    saved = irq.strict_json(read(ROOT/DECISION))
    require(saved["sources_commit"] == source, "source history binding")
    files = [REPORT,DECISION,DIR/PRODUCT["compiled"]]
    if receipt["cut_verdict"]=="over-cut":
        files.append(DIR/PRODUCT["assembly"])
    landings = {introduced(path) for path in files}
    require(len(landings)==1 and source not in landings, "linked evidence chronology")
    landed, = landings
    git("merge-base","--is-ancestor",source,landed)
    for path in files:
        require(git("show",landed+":"+str(path)) == read(ROOT/path), "historical evidence changed")
    pin = "fixtures/si-stages.txt"
    require(git("show",landed+":"+pin)==git("show",landed+"^:"+pin)+b"22p\n", "probe pin landing")
    return dict(rule=RULE_COMMIT, sources=source, evidence=landed)


def authenticated(archive, work):
    data, info = producer.load_verified(archive,str(archive)+".minisig",producer.resolve_openssl())
    identity = recipe()["producer"]
    require((info["key_id"],info["signed_file"]) == (identity["key_id"],identity["signed_file"]),
            "publisher identity")
    member_name = producer.ZIG_DIR+"/zig"
    with tarfile.open(fileobj=io.BytesIO(data),mode="r:xz") as package:
        members = [m for m in package.getmembers() if m.name==member_name]
        require(len(members)==1 and members[0].isfile() and members[0].size<=producer.COMPILER_LIMIT,
                "compiler archive member")
        with package.extractfile(members[0]) as stream:
            require(hashlib.file_digest(stream,"sha256").hexdigest()==identity["compiler_sha256"],
                    "archived compiler hash")
    zig, env = producer.extract_toolchain(data,work)
    code, version = producer.run_tool([zig,"cc","--version"],work,env)
    require(code==0 and identity["frontend"] in version, "frontend identity")
    return zig,env


def generate(archive):
    context = check_sources()
    source = source_history()
    require(not any((ROOT/p).exists() for p in (DECISION,REPORT,*(DIR/n for n in PRODUCT.values()))),
            "existing evidence; generation requires an empty evidence destination")
    products = {}
    with tempfile.TemporaryDirectory(prefix="gc-ai-producer-") as tmp:
        work = Path(tmp)
        zig, env = authenticated(archive,work)
        for kind in ("compiled","assembly"):
            build = work/kind
            build.mkdir()
            for name in (*ROLES[kind],"link.ld"):
                (build/name).write_bytes(read(ROOT/DIR/name))
            status, output = producer.run_tool([zig,*ARGV[kind]], build, env, irq.BUILD_TIMEOUT)
            if status:
                reason = irq.first_error_line(output,irq.private_directories(work,build,ROOT))
                raise ValueError(kind+" link failed: "+reason)
            data = read(build/PRODUCT[kind],irq.ELF_LIMIT)
            require(all(os.fsencode(x) not in data for x in (work,ROOT,Path.home())), "private path in product")
            products[kind] = data
            result = analysis(data,kind)
            if kind=="compiled" and result["cut_verdict"]=="within-cut":
                break
        report, decision = records(context,products,source)
        # Publish the marker last; a tool/input error cannot acquire a passing decision.
        for kind,data in products.items():
            (ROOT/DIR/PRODUCT[kind]).write_bytes(data)
        (ROOT/REPORT).write_bytes(canonical(report))
        (ROOT/DECISION).write_bytes(canonical(decision))
    return check()


def synthetic_elf(fill_words):
    """Literal executable function bytes for route-control tests, never a guest producer."""
    names = [*LAYOUT,".symtab",".strtab",".shstrtab"]
    def table(values):
        buf, offsets = bytearray(b"\0"), {}
        for name in values:
            offsets[name] = len(buf)
            buf.extend(name.encode()+b"\0")
        return bytes(buf), offsets
    shstr, ni = table(names)
    symstr, si = table(symbol for _,symbol in LAYOUT.values())
    sections = [[0]*10]
    programs, symbols = [], bytearray(16)
    image = bytearray(52+32*len(LAYOUT))
    calls = {".vector":(".isr",0),".start":(".main",1),".main":(".fill",1)}
    for i,(name,(addr,symbol)) in enumerate(LAYOUT.items(),1):
        if name in calls:
            target, link = calls[name]
            words = [0x48000000 | ((LAYOUT[target][0]-addr) & 0x03fffffc) | link]
        else:
            words = [0x4c000064] if name==".isr" else fill_words
        blob = struct.pack(">%dI"%len(words),*words)
        off, size = len(image), len(blob)
        programs.append((1,off,addr,addr,size,size,5,4))
        sections.append([ni[name],1,6,addr,off,size,0,0,4,0])
        symbols.extend(struct.pack(">IIIBBH",si[symbol],addr,size,18,0,i))
        image.extend(blob)
    for name,typ,payload,link,info,align,entsize in [
            (".symtab",2,symbols,7,1,4,16),(".strtab",3,symstr,0,0,1,0),(".shstrtab",3,shstr,0,0,1,0)]:
        sections.append([ni[name],typ,0,0,len(image),len(payload),link,info,align,entsize])
        image.extend(payload)
    while len(image)%4:
        image.append(0)
    shoff = len(image)
    for row in sections:
        image.extend(struct.pack(">10I",*row))
    image[:16] = bytes.fromhex("7f454c46010201000000000000000000")
    struct.pack_into(">HHIIIIIHHHHHH",image,16,2,20,1,LAYOUT[".start"][0],52,shoff,0,52,32,5,40,9,8)
    for i,row in enumerate(programs):
        struct.pack_into(">8I",image,52+32*i,*row)
    return bytes(image)


def self_test():
    count = controls()
    context = check_sources()
    sections = {s:[0x60000000] for s in LAYOUT}
    baseline = classify_sections(sections,"assembly")
    over = classify_sections(dict(sections, **{".fill":[0x68000000,0x64000000,0x6c000000]}),"compiled")
    require(select(over,baseline)=="assembly" and select(baseline,None)=="compiled","route selection")
    refuse(lambda: select(baseline,baseline),"bogus over-cut")
    refuse(lambda: select(over,None),"missing fallback")
    refuse(lambda: select(over,over),"novel fallback")
    count += 4
    # Exercise the comparison consumed by --check with deliberate per-field changes.
    with tempfile.TemporaryDirectory(prefix="gc-ai-evidence-") as tmp:
        root = Path(tmp)
        (root/DIR).mkdir(parents=True)
        supported = synthetic_elf([0x60000000])
        expensive = synthetic_elf([0x68000000,0x64000000,0x6c000000])
        for products, route in [({"compiled":supported},"compiled"),
                                ({"compiled":expensive,"assembly":supported},"assembly")]:
            report, decision = records(context,products,"1"*40)
            require(decision["selected_sha256"]==sha(supported) and
                    decision["selected_route"]==SELECTED[route], "synthetic selected bytes")
            (root/REPORT).write_bytes(canonical(report))
            (root/DECISION).write_bytes(canonical(decision))
            validate_records(root,report,decision)
            for field in ("selected_sha256","oracle","sources_sha256","cut_verdict"):
                refuse(lambda: validate_records(root,report,dict(decision,**{field:"changed"})),field)
            refuse(lambda: validate_records(root,dict(sections={}),decision),"forged report")
            count += 6
        (root/DECISION).write_bytes(b"{}")
        refuse(lambda: validate_records(root,report,decision),"discarded stale decision")
        count += 1
    if (ROOT/DECISION).is_file():
        check()
        # Changed and stale inputs go through the same offline receiver as canonical CI.
        import shutil
        with tempfile.TemporaryDirectory(prefix="gc-ai-receiver-") as tmp:
            root = Path(tmp)
            receipt = check()
            for binding in receipt["bindings_sha256"]:
                path = binding_file(binding)
                (root/path).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(ROOT/path,root/path)
            for path in (DIR/"guest.c",DIR/"probe.elf",RULE,REPORT,DECISION,VECTORS):
                original = read(root/path)
                (root/path).write_bytes(original[:len(original)//2])
                refuse(lambda: check(root),"changed "+str(path))
                (root/path).write_bytes(original)
                count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check-decoder", action="store_true")
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--check-sources", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--generate", action="store_true")
    group.add_argument("--check-frozen-history", action="store_true")
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    require(args.generate == bool(args.archive), "only --generate requires --archive")
    if args.check_decoder:
        actual = decoder()
        saved = rule()["decoder"]
        # Host compiler/archiver identity is historical; observations must reproduce across hosts.
        require(all(canonical(v) == canonical(saved[k]) for k,v in actual.items()
                    if k != "observed_library_sha256"), "decoder comparison differs from freeze")
        print("PROBE_AI_DECODER_PASS", json.dumps(actual["counts"], sort_keys=True), actual["observations_sha256"])
    elif args.self_test:
        print("PROBE_AI_SELFTEST_PASS cases=%d" % self_test())
    elif args.check_sources:
        print("PROBE_AI_SOURCES_PASS", check_sources()["tape_sha256"])
    elif args.check_frozen_history:
        print("PROBE_AI_HISTORY_PASS", json.dumps(history(),sort_keys=True))
    elif args.generate:
        print("PROBE_AI_GENERATE_PASS", generate(args.archive)["selected_route"])
    else:
        print("PROBE_AI_CHECK_PASS", json.dumps(check(),sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError, struct.error, subprocess.SubprocessError) as error:
        sys.exit("PROBE_AI_FAIL: "+str(error))
