# Phase 13: Seams, benchmark and measured forms - Research

**Researched:** 2026-11-23
**Domain:** portable-C interpreter seam refactor; local benchmark; pinned cross-compiler reacquisition and instruction-form probe; PowerPC 750/Gekko integer encodings
**Confidence:** HIGH for repo facts, encodings and the producer pin; MEDIUM for the pre-probe form counts (unpinned compiler); LOW for Linux/GCC behavior (not run locally)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- [Seams] Q: "Interpreter structure" → Selected: "Keep the portable switch; route every guest data access through internal mem_read/mem_write accessors (RAM fast path, separate non-inlined slow path), no computed goto, decode cache or JIT" — internal static functions only, revertible by one commit, public surface untouched
- [Seams] Q: "Profile gating" → Selected: "One internal profile-family predicate replaces scattered profile==GC_PROFILE_HOMEBREW checks in destroy, query_profile, capabilities, load and step" — internal, no public change in this phase
- [Seams] Q: "Behavior equivalence bar" → Selected: "All v0.1-v0.4 native, sanitizer and installed/relocated inventories (native 12, homebrew 18, allocation 4, compiled 17+10, surface 11+12, 1629-retirement surface) pass byte-identical with no header/golden edit" — the existing suite is the oracle; any diff is a refactor bug
- [Benchmark] Q: "Benchmark placement" → Selected: "Standalone local manual tool, not a CTest case and not in check.py or CI; creates the surface machine once, resets untimed, times gc_advance only, reports min and median of 9+ samples and ns per retired instruction" — separate from reset (97 us memset vs 3.5 us run); non-gating so removable
- [Benchmark] Q: "Timing source" → Selected: "Host timing lives only in the benchmark tool, never in the core; strict C17 portability is handled inside the tool with a documented guarded fallback" — core stays free of host clocks per AGENTS.md
- [Benchmark] Q: "Second workload" → Selected: "Add a tight store-loop workload through the RAM fast path alongside the surface fixture, only if it can be built from the existing hand-assembled producer-free route without a new admission" — otherwise record surface-only baseline; reversible measurement choice
- [Probe] Q: "Probe input" → Selected: "A draft of the real Phase 15 VI guest source (double-buffer flip, DI/DPV polling, volatile MMIO, 32-bit TBL only, no 64-bit mul/div) written in this phase under fixtures/ as unadmitted probe input" — adversarial review requires the real source; admission happens in Phase 15
- [Probe] Q: "Probe flags" → Selected: "Same pinned argv as the surface recipe (-target powerpc-freestanding -mcpu=750 -mno-altivec -O2 -ffreestanding -fno-builtin ... no libs); soft-float, no FPU, no compiler-rt" — keeps forms comparable and detects helper calls via undefined-symbol link failure
- [Probe] Q: "Probe record" → Selected: "A checked-in probe report listing emitted mnemonics with counts, helper/undefined-symbol results, sync/eieio presence and volatile-MMIO width forms, produced by a small repo script from the compiled ELF" — durable evidence, regenerable
- [Forms] Q: "Implementation order" → Selected: "Implement only forms the probe shows are emitted; each gets independent hand-assembled word vectors (operand aliasing, carry/XER edges, address and alignment edges, Rc/OE/reserved-bit unsupported variants preserving faulting-instruction state) before use" — vectors are authored from the ISA, not emulator output
- [Forms] Q: "Refused-variant policy" → Selected: "Any unsupported or reserved encoding of a new form returns GC_UNSUPPORTED with registers, memory and PC unchanged and the faulting word recorded, matching existing semantics" — reuses the existing contract
- [Gate] Q: "Gate record" → Selected: "A dated gate-decision document records probe results against the cut (about ten new forms, no FPU, no compiler-runtime helper) and one outcome: within cut, source constrained then re-probed, or scanout moved with ROADMAP.md and REQUIREMENTS.md updated" — FORM-02 is automatic bookkeeping, not an owner prompt
- [Producer] Q: "Producer reacquisition" → Selected: "Routine producer acquisition of the pinned official Zig 0.17.1 aarch64-macOS archive from the official source into an untrusted isolated directory outside the repo; verify size, SHA-256 and minisign-format signature plus signed filename before extraction; isolated writable caches; never committed, never a runtime or CI dependency" — same pinned action already recorded in v0.3 and covered by AUTONOMY routine producer acquisition
- [Verification] Q: "Cheap-first checks" → Selected: "Run warnings-as-errors build and the fast native cases before the long canonical suite; canonical normal and sanitizer gates run at phase close" — AUTONOMY: cheap consistency before long suites

### Claude's Discretion
Names and file layout of the internal accessors, benchmark tool and probe script; exact
set of extra vector cases beyond the required classes; commit slicing between plans.

### Deferred Ideas (OUT OF SCOPE)
CI benchmark gate, compile-only pre-gate, A/B base build, decode cache, computed goto, JIT,
general event queue, DEC/mtspr, FPU, interrupts: all out of v0.5 per the adversarial review.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| SEAM-01 | Memory access and profile behavior pass through internal accessors with RAM fast path and distinct slow path, one profile-family predicate; all v0.1-v0.4 evidence byte-identical, no public change | Exact site inventory (14 `GC_PROFILE_HOMEBREW` hits), pinned behaviors the refactor must keep, compile-checked accessor skeleton, equivalence plan (suite + split-budget differential + mutation probes + A/B bench), admission-digest traps |
| SEAM-02 | Local manual benchmark, guest execution timed separately from reset on the surface fixture, min/median of repeated samples, not a CI gate | Measured clock-resolution trap (macOS `CLOCK_MONOTONIC` = 1 us), guarded clock choice, A/B driver design, literal-word store loop workload, measured baseline from this host |
| SEAM-03 | Pinned producer reacquired by hash/signature-checked admission; compiles the real VI guest source; forms/helpers/MMIO output recorded before any form is implemented | Live-verified pin (URL, size, SHA-256, key, sidecar), OpenSSL-only minisign procedure with tested commands, what repo scripts vs what is missing, draft guest source (compile-tested), probe tool shape |
| FORM-01 | Each form the probe shows required has independent hand-word vectors (operands, aliasing, address edges, unsupported variants preserving faulting-instruction state) | MPC750UM Appendix A / PEM ch. 8 encodings cross-checked three ways, hand words, semantic vectors, trap list, refusal-variant generator, test plumbing cost |
| FORM-02 | If the probe exceeds the cut, constrain the source first, else move scanout to the next milestone with roadmap updated | Pre-probe counts (10-14 forms, borderline), counting rule, construct-to-form table, outcome rules (thresholds marked [ASSUMED]) |
</phase_requirements>

## Summary

**Provenance legend.** `[VERIFIED: path:lines]` = opened this session with Read/sed, values quoted verbatim.
`[VERIFIED: ran <cmd>]` = observed by executing a command this session. `[CITED: url §]` = read in a fetched
document this session. `[INFERENCE]` = reasoned from the above. `[ASSUMED]` = training knowledge, not verified
(also listed in the Assumptions Log). The GSD research-plan/research-store cache seam was not used: only the
built-in WebFetch/WebSearch providers are configured (`.planning/config.json` has every MCP search flag false).

Phase 13 is four independent streams plus one decision: (1) a no-behavior-change seam refactor of `src/machine.c`
(memory accessors + one profile-family predicate), (2) a local A/B benchmark, (3) reacquisition of the pinned Zig
0.17.1 producer and a recorded probe of a draft Phase 15 guest, and (4) independently vectored new instruction forms
that are implemented only after (5) the gate decision. Nothing in the public header, capability values, profiles or
goldens changes. Streams 1-3 are independent; the benchmark baseline must be captured before the refactor lands, and
form implementation must wait for both the refactor and the gate.

Headline findings that change planning: **(a)** Homebrew LLVM 21.1.8 with a `ppc32` backend is installed, so a
non-pinned pre-probe of the draft already ran: 10-11 new forms without barrier asm and 13-14 with `sync/eieio/dcbf`,
no helper calls, no FPU - the cut is borderline and the source constraints in this document matter [VERIFIED: ran
clang+llvm-objdump]. **(b)** LLVM's assembler (21.1.8 observed) assembles `mftb` as `mfspr rD,268` (XO 339), not the ISA's XO 371 word; the
MPC750 treats both identically, so Phase 14 must accept both and the probe must record raw words [VERIFIED: ran
llvm-mc; CITED: MPC750UM §2.3.5.1]. **(c)** On macOS `CLOCK_MONOTONIC` has 1 us resolution while the workload is
about 4.5 us, so a naive benchmark is quantized +/-20% [VERIFIED: ran]. **(d)** Any edit of `tools/check.py` breaks
`fixtures/original-sum.json` until re-admitted with `--admit`, and any edit of `tools/build_surface.py` /
`build_compiled.py` breaks their admission digests [VERIFIED: tools/check.py:101, build_surface.py:273]. **(e)** The
pinned archive metadata, signing key and sidecar were re-verified live today, and the sidecar's trusted-comment
signature verified with OpenSSL; the archive itself was not downloaded.

**Primary recommendation:** Plan three waves. Wave 1 (parallel): capture the benchmark baseline at HEAD then land the
seam refactor with its equivalence evidence; in parallel build `tools/producer.py` + `tools/probe_vi.py`, reacquire the
pinned Zig and record the probe. Wave 2: write the dated gate decision. Wave 3: implement only the probed forms in
`step()` through the new accessors, with `tests/forms_api.c` vectors, then run the canonical gates once at phase close.

## Architectural Responsibility Map

This is a single-binary C library project; the browser/SSR/API tiers do not exist. Tiers used here:

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Guest data access (RAM fast path, slow/refusal path) | Core library `src/machine.c` | - | Must be deterministic and host-free; bounds checks before pointer formation [VERIFIED: src/machine.c:52] |
| Profile-family gating (destroy/load/caps/step) | Core library | - | One predicate prevents the third-profile leak at `gc_destroy` [VERIFIED: src/machine.c:101] |
| Host timing | Host dev tool `tools/bench_advance.c` | - | AGENTS.md: host clocks stay outside the core |
| Producer download/verify/extract | Host dev tool `tools/producer.py` | system OpenSSL | Untrusted bytes; outside repo; never runtime/CI |
| Compile draft + decode forms | Host dev tool `tools/probe_vi.py` | pinned Zig | Report is derived from the ELF so it is re-derivable offline |
| New instruction semantics | Core library `step()` | - | Gated by the family predicate, refused on synthetic |
| Independent vectors | Native tests `tests/forms_api.c` | Python composer (derivation only) | Words authored from ISA field layouts, not emulator output |
| Gate decision | Planning docs | ROADMAP.md / REQUIREMENTS.md | FORM-02 is bookkeeping, not an owner prompt |
| CI | none | - | Benchmark and probe explicitly stay outside `check.py`/CI |

## Standard Stack

### Core
| Library / tool | Version | Purpose | Why standard |
|----------------|---------|---------|--------------|
| Portable C17, `-Wall -Wextra -Wpedantic -Werror` | Apple clang 21.0.0 local; CI `ubuntu-24.04` + `CC: clang` | Core and test code | Existing strict build [VERIFIED: CMakeLists.txt:23-28; .github/workflows/check.yml] |
| CMake | 4.4.3 local, `cmake_minimum_required(VERSION 3.24)` | Build | Existing [VERIFIED: ran `cmake --version`; CMakeLists.txt:1] |
| Python stdlib only | 3.14.4 | Tools (`hashlib.blake2b`, `tarfile`, `struct`, `subprocess`) | Existing tools are stdlib-only; no new dependency [VERIFIED: ran `python3 --version`] |
| OpenSSL CLI | 3.6.3 at `/opt/homebrew/bin/openssl` | Ed25519 verification of the minisign sidecar | `/usr/bin/openssl` is LibreSSL 3.3.6 and must not be used [VERIFIED: ran `openssl version`, `which -a openssl`] |
| Zig (`zig cc`) | 0.17.1 aarch64-macos, bundled clang 22.1.8 | Pinned guest producer | Existing pin [VERIFIED: tools/build_surface.py:23-24,83-93] |

### Supporting (optional, indicative only)
| Tool | Version | Purpose | When to use |
|------|---------|---------|-------------|
| Homebrew LLVM (`clang`, `llvm-mc`, `llvm-objdump`, `llvm-nm`) | 21.1.8, targets include `ppc32` | Pre-probe, independent assembler cross-check of hand words, optional disassembly of the pinned ELF | Never as pinned-producer evidence; labeled "indicative" [VERIFIED: ran `llvm-mc --version`] |
| `pdftotext` (poppler) | present | Reading MPC750UM/PEM locally | Research only; not a repo dependency |

### Alternatives Considered
| Instead of | Could use | Tradeoff |
|------------|-----------|----------|
| Script-built benchmark (`tools/bench.py` calls `cc` on source trees) | `option(GAMECUBICLE_BENCHMARK)` CMake target | An `EXCLUDE_FROM_ALL` target still appears in `compile_commands.json`, which `check.py` requires to be all `-std=c17` and (sanitizers) all instrumented, so an unconditional target would break the canonical gate [VERIFIED: ran CMake test; tools/check.py:756-762]. The script also gives identical-flag A/B builds of two trees |
| Probe tool outside the gate | Join `check.py` | Joining forces `producer_evidence` binding, `--admit` re-record and more plumbing for no recurring value (Phase 15 admits the real guest) |
| New `tests/forms_api.c` | Extend `homebrew_api.c` | Fewer touch points but mixes loader and instruction semantics; `surface_api`/`compiled_api` inventories live in `build_surface.py`/`build_compiled.py` and cannot be edited without re-admission |
| Implement TB reads in Phase 13 | Implement in Phase 14 | A TB read needs the Phase 14 model clock; author vectors now, implement with TIME-02 |

**Installation:** none. No package is installed; the Zig archive is fetched into an isolated directory outside the repo.

**Version verification:** `https://ziglang.org/download/index.json` lists 0.17.1 dated 2026-11-02 and the aarch64-macos entry
`"tarball": "https://ziglang.org/download/0.17.1/zig-aarch64-macos-0.17.1.tar.xz"`, `"shasum": "75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d"`,
`"size": "54001240"` [CITED: ziglang.org/download/index.json]. These equal the repo pins `ARCHIVE_SHA = '75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d'`
and `'archive_size': 54001240` [VERIFIED: tools/build_surface.py:24,88]. The download page labels 0.17.1 "Latest Stable Version"; the only newer build is
`0.18.0-dev.1273+1ba843088` [CITED: ziglang.org/download].

## Package Legitimacy Audit

No npm/PyPI/crates package is installed or added; the phase uses the Python standard library, system OpenSSL and CMake.
The `package-legitimacy` seam does not apply to a vendor archive. The one external artifact is authenticated by pinned SHA-256 plus minisign.

| Artifact | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|----------|----------|-----|-----------|-------------|---------|-------------|
| Zig 0.17.1 aarch64-macos archive | ziglang.org (official, not a package registry) | 0.17.1 dated 2026-11-02 | n/a | github.com/ziglang/zig | pinned SHA-256 + size + minisign key already in repo | Approved routine acquisition (AUTONOMY); verify before extraction; never committed |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Architecture Patterns

### System Architecture Diagram

```
 draft guest source (C + start.s + link.ld)         pinned Zig archive (official URL)
        |                                                   |  fetch (https, exact URL, size cap)
        |                                                   v
        |                              untrusted dir OUTSIDE repo: archive + .minisig
        |                                                   |  verify: size, SHA-256, BLAKE2b-512, primary + global
        |                                                   |  Ed25519 (OpenSSL), trusted-comment file:, key id
        |                                                   v   (fail closed; nothing extracted yet)
        |                                       extract from the SAME verified bytes -> temp dir
        |                                                   |  check zig binary SHA-256, `zig version`
        +--------------------> zig cc (pinned argv, isolated caches, scrubbed env) <--+
                                                   |
                            probe.elf  --(undefined symbols? link --no-undefined / -c object)--> helper list
                                                   |
                      decode text words by (opcode, XO) -> mnemonic counts, FPU flag, sync/eieio, MMIO widths
                                                   |
                                     probe-report.json (digests + counts, no local paths)
                                                   |
                                       13-GATE-DECISION.md  (within cut | constrain+re-probe | move scanout)
                                                   |  only if not moved
                                                   v
         step() cases for probed forms  <--  mem_read8/16/32, mem_write8/16/32 (fast path + slow path)
                                                   |
                      tests/forms_api.c vectors (ISA-derived words) + refusal variants + synthetic pins
```

### Recommended Project Structure
```
src/machine.c                       # seam refactor + probed forms; no header edit
tools/bench_advance.c               # public-API-only benchmark (reads fixture bytes from argv path)
tools/bench.py                      # builds core+bench from one or two source trees with identical flags; A/B table
tools/producer.py                   # fetch / verify / extract pinned Zig; imports build_surface constants read-only
tools/probe_vi.py                   # compile draft with pinned argv, decode forms, --check offline, --rebuild replay
fixtures/vi-probe/{vi_guest.c,start.s,link.ld,probe.elf,probe-report.json}   # UNADMITTED probe input + product + report
tests/forms_api.c                   # hand-word vectors (new CTest executable; plumbing listed below)
.planning/phases/13-.../13-GATE-DECISION.md, 13-BENCHMARK.md
```

### Pattern 1: Memory accessors with a fast path and a cold slow path (SEAM-01)
**What:** Every guest *data* access calls `mem_read{8,16,32}` / `mem_write{8,16,32}`. The fast path is the existing
alignment + `mapped()` test and a byte-composed access; anything else tail-calls a non-inlined slow path that today
returns the existing `GC_MEMORY_FAULT` refusal (Phase 14 adds window decode there, so switch cases never learn device addresses).
**Constraints from code:**
- Instruction fetch stays a separate path: `gc_advance` uses `mapped(m,pc,4)` and `read_word` and reports `GC_FETCH_FAULT` [VERIFIED: src/machine.c:297-298]. Do not route fetch through data accessors.
- `gc_read_memory` (an inspector) must keep using `mapped()` + `memcpy` directly: future MMIO reads have side effects and the header promises inspectors "copy state without executing guest reads or side effects" [VERIFIED: include/gamecubicle/gamecubicle.h:113-114; src/machine.c:325-329].
- A fault must be decided before any destination, EA-update register or PC changes. Existing order for word ops: `op==37` invalid-form refusal first (`return GC_UNSUPPORTED`), then EA, then `if ((address & 3u) || !mapped(m,address, 4)) return GC_MEMORY_FAULT;`, then the transfer, then `if (op==37) r->gpr[ra]=address;` [VERIFIED: src/machine.c:229-236].
- No new allocation anywhere: the private allocation tests pin the sequence (`baseline==3`, `gc_test_alloc_attempts()==index`) [VERIFIED: tests/allocation_api.c:8,14].
- `-Wunused-function` is an error: add the 8/16-bit accessors in the same commit as their first caller (or mark them `static inline`).
**Behaviors pinned by tests that the refactor must keep** (all must pass unchanged):
- Fault bookkeeping: on a non-success `step()` result `gc_advance` sets `m->terminal = result; m->fault_instruction = word; break;` and counts only successes [VERIFIED: src/machine.c:299-303]. `memory_fault_edges` expects `p.stop == GC_MEMORY_FAULT && p.retired == 4 && p.pc == GC_RAM_BASE+16 && p.instruction == bad_access[i]`, destination register still 0, RAM intact, and a second advance returns the same stop with `retired == 0` [VERIFIED: tests/native_api.c:196-204].
- Bad word accesses `0x80850001,0x90650001,0x80850800,0x90650800,0x80800000` and the wrap case `{0x3CA0FFFF,0x60A5FFF0,0x80850020}` (`retired == 2`) all fault; last in-range word `0x10FFC` works [VERIFIED: tests/native_api.c:189-209].
- Unmapped fetch gives `GC_FETCH_FAULT`, `p.retired == 1`, `p.pc == 0x12000` [VERIFIED: tests/native_api.c:210-212].
- Homebrew data fault word `0x80600000` (`lwz r3,0(0)`) gives `GC_MEMORY_FAULT`; zero word gives `GC_UNSUPPORTED`; both sticky across `gc_load_homebrew` refusal and reset [VERIFIED: tests/homebrew_api.c:184-205].
- Synthetic-only completion at `GC_COMPLETION_PC` [VERIFIED: src/machine.c:295,304]; `gc_reset` allocation-free and image-restoring [VERIFIED: tests/allocation_api.c:34, 84].

**Compile-checked skeleton** (`-std=c17 -Wall -Wextra -Wpedantic -Werror`, Apple clang 21.0.0 and Homebrew clang 21.1.8; GCC not run) [VERIFIED: ran]:
```c
#if defined(__GNUC__) || defined(__clang__)
#define GC_NOINLINE __attribute__((noinline))
#else
#define GC_NOINLINE
#endif
/* "owns homebrew-family storage and accepts homebrew-family forms" - true for every non-synthetic profile */
static int homebrew_family(const gc_machine *m) { return m->profile != GC_PROFILE_SYNTHETIC; }
static GC_NOINLINE int mem_read32_slow(gc_machine *m, uint32_t ea, uint32_t *out) {
    (void)m; (void)ea; (void)out; return 1;            /* Phase 13: same refusal as today */
}
static int mem_read32(gc_machine *m, uint32_t ea, uint32_t *out) {
    if (!(ea & 3u) && mapped(m, ea, 4)) { *out = read_word(m->ram + (ea - m->ram_base)); return 0; }
    return mem_read32_slow(m, ea, out);                 /* caller maps nonzero to GC_MEMORY_FAULT */
}
```

### Pattern 2: One family predicate, hoisted per instruction
Current sites (all `GC_PROFILE_HOMEBREW` hits, line numbers at HEAD): destroy `:101`, constructor assignment `:135`
(stays), `gc_load_homebrew` `:141`, capabilities `:157`, `step()` `:181,196,209,213,217,223,229,248,257,265`
[VERIFIED: src/machine.c grep + Read]. Replace the 13 comparisons with `homebrew_family(m)` (compute once at the top of
`step()`); keep the synthetic-specific sites (`gc_reset :75,82`, `gc_load :106`, `gc_advance :295,304`, `query_profile :151` name
selection) as `GC_PROFILE_SYNTHETIC` comparisons. After the edit `grep -c GC_PROFILE_HOMEBREW src/machine.c` must be 1
(the constructor assignment) - a cheap structural check. [INFERENCE: with `!= SYNTHETIC`, a later third profile is covered at destroy/load/caps/step automatically.]

**Third-profile coupling points** (information for Phases 14-15; implement nothing beyond the predicate now):
- `gc_destroy` frees `ram` and `plan.payload` only when `m->profile==GC_PROFILE_HOMEBREW`: a new profile id would leak 24 MiB plus the payload, and ASan on this host cannot report it (`AddressSanitizer: detect_leaks is not supported on this platform` [VERIFIED: ran]) [VERIFIED: src/machine.c:99-103]. The `gc_test_alloc_outstanding()` accounting only catches it if a test constructs that profile.
- `gc_load_homebrew` refuses any non-HOMEBREW machine with `GC_UNSUPPORTED_CONTENT` [VERIFIED: src/machine.c:141]; `gc_query_profile` labels every non-synthetic machine `GC_HOMEBREW_PROFILE` [VERIFIED: src/machine.c:150-151] (so the name must come from a per-profile table in Phase 14, not from the family predicate); `gc_query_capabilities` adds `GC_CAP_DOL_LOAD | GC_CAP_ELF_LOAD` only for HOMEBREW [VERIFIED: src/machine.c:157].
- Allocation-failure index cap is 16: `if (index>16) return 0;` [VERIFIED: src/machine.c:10] and the test pins it with `CHECK(gc_test_alloc_attempts()==0 && !gc_test_alloc_fail_at(17));` [VERIFIED: tests/allocation_api.c:27]. Today a homebrew create performs 3 allocations (payload, machine, RAM): `CHECK(baseline==3)`; the replacement and isolation cases hard-code baselines 6 and 7 [VERIFIED: tests/allocation_api.c:8,47,99]. A VI constructor adds at least a latch buffer (still < 16), but Phase 15 must extend these inventories on purpose. Leave the cap and every baseline untouched in Phase 13.
- Capability values pinned by tests and the installed consumer: synthetic `caps==7` and homebrew `caps==1543` [VERIFIED: tests/compiled_api.c:110, tests/allocation_api.c:82, consumer/main.c:76].

### Pattern 3: Probe tool follows the `build_surface.py` shape
Strict JSON loader (`strict`, duplicate-key and non-finite rejection), bounded `read()`, pure `elf_inventory()`-style decode,
`--check` (offline, zero producer invocations, writes nothing under the repo), `--rebuild --archive <path>` explicit replay in an
isolated temp dir that compares product bytes without re-admitting, `PROBE_FAIL:` prefix and exit 1 on any `ValueError/OSError/
subprocess.TimeoutExpired/tarfile.TarError/struct.error/json.JSONDecodeError` [VERIFIED: tools/build_surface.py:108-150,420-473].
Derive argv from the pinned recipe so flags cannot drift: `argv = build_surface.FLAGS[:-4] + ['-o','probe.elf','start.s','vi_guest.c']`
after asserting `build_surface.FLAGS[-4:] == ['-o','surface.elf','start.s','surface.c']` [VERIFIED: tools/build_surface.py:27-32].
Import `build_surface` read-only (do not edit it). Put `sys.path.insert(0, str(Path(__file__).resolve().parent))` first, as `check.py` does
[VERIFIED: tools/check.py:23]; LESSONS record that importlib-by-path loses the sibling import path.

### Pattern 4: Benchmark as an A/B of two source trees with identical flags
`tools/bench.py --tree . [--tree <git worktree of pre-refactor commit>]`: for each tree run
`cc -std=c17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror -I<tree>/include <tree>/src/*.c <repo>/tools/bench_advance.c -o <tmp>/bench-N`
(`-O3 -DNDEBUG` equals the CMake Release flags `CMAKE_C_FLAGS_RELEASE:STRING=-O3 -DNDEBUG` [VERIFIED: build/CMakeCache.txt]),
interleave runs A,B,A,B, print min/median per workload. Exit nonzero only for harness failure (compile error, workload drift: retired != 1629 or final PC != 0x8000310c); never for slowdown.
Workload 1 = the admitted surface ELF through `gc_create_homebrew(GC_CONTENT_ELF, ...)` (public API only), `gc_reset` untimed,
`gc_advance(m,1629,&p)` timed. Workload 2 = synthetic-profile store/load loop from five literal words (no admission, no producer):
`0x3CA00001 0x60A50800 0x90650000 0x80850000 0x4BFFFFF8` = `lis r5,1; ori r5,r5,0x800; stw r3,0(r5); lwz r4,0(r5); b .-8`
(first four words already used in `tests/native_api.c:189-190,198`; the branch word hand-checked: `0x48000000|((-8)&0x03fffffc)=0x4bfffff8`, confirmed by `llvm-mc`);
steady-state, so call `gc_advance(m,GC_MAX_BUDGET)` x200 inside one timed window. The loop never reaches `GC_COMPLETION_PC = UINT32_C(0x10034)`.
Pass the surface fixture path as an argument (`fopen` in the tool) and check size 1080 and `build_surface.PRODUCT_SHA` in the driver.

### Pattern 5: Hand-word vectors authored from field layouts
Compose words from the Appendix A field diagrams with a tiny composer (below), cross-check each against the MPC750UM
Table A-1 row *and* an independent assembler, then write the literal words into the test. Never read words back out of the emulator. See Encoding Reference.

### Anti-Patterns to Avoid
- **Editing `tools/check.py`, `tools/build_surface.py`, `tools/build_compiled.py` casually:** their SHA-256 values are bound by admissions. Edit `check.py` only deliberately, then run `python3 tools/check.py --admit` and review the `fixtures/original-sum.json` diff.
- **Unconditional bench target in CMake:** appears in `compile_commands.json`; trips the `-std=c17`/sanitizer loops in `check.py`.
- **Timing `gc_reset` with the advance:** 24 MiB clear is ~120-140 us vs ~4.5 us of execution on this host.
- **Counting mnemonic aliases separately:** `mr`=`or`, `li`/`lis`=`addi`/`addis`, `slwi/srwi/clrlwi`=`rlwinm`, `sub`=`subf`, `cmplw`=`cmpl`, `bt/bf`=`bc`.
- **Reading TB via the emulator and calling it "expected":** vectors must come from the ISA derivation.
- **Putting personal paths, temp dirs or tool-results paths into the checked-in report** (AGENTS.md: public artifacts self-contained).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Ed25519 verification of the minisign sidecar | A Python/C Ed25519 | `openssl pkeyutl -verify -pubin -inkey pk.der -keyform DER -rawin -in msg -sigfile sig` | Tested working on OpenSSL 3.6.3; hand-rolled crypto is out of policy |
| BLAKE2b-512 of the archive | external tool | `hashlib.blake2b(data).digest()` (equals `openssl dgst -blake2b512`) | Verified equal on "abc" [VERIFIED: ran] |
| Safe tar extraction | custom unpacker | `tarfile.extractall(..., filter='data')` plus the existing member checks | Already used and proven in `build_surface.rebuild` [VERIFIED: tools/build_surface.py:389-398] |
| General PowerPC disassembly | a full decoder | A `(opcode, XO) -> mnemonic` table for ~80 forms, unknown => `UNKNOWN(op,xo)` and fail closed; optional `llvm-objdump --triple=powerpc` cross-check | The probe needs classification, not disassembly |
| Statistics | custom estimators | min and median only | Spec asks for min/median; noise only adds time |
| Expected semantic values | emulator output | a ~25-line Python reference written from ISA pseudo-code | Independence is the point of FORM-01 |

**Key insight:** every bespoke mechanism here has a library or tool already in the repo or OS; the only new code that must be
written is glue plus the interpreter cases.

## Runtime State Inventory

This phase includes a refactor (no rename). Answers for the five categories:

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | None - the library has no datastore; machine state is process memory | None (verified by reading `src/machine.c`) |
| Live service config | None - no service, remote or hosted CI ran (`"hosted_ci": "unavailable"`) [VERIFIED: build/check-report.json] | None |
| OS-registered state | None | None |
| Secrets/env vars | None are read by the core. The new producer tool must scrub `CPATH`, `C_INCLUDE_PATH`, `CPLUS_INCLUDE_PATH`, `LIBRARY_PATH`, `CFLAGS`, `LDFLAGS`, `SDKROOT`, `MACOSX_DEPLOYMENT_TARGET` as `rebuild` does [VERIFIED: tools/build_surface.py:402-404] | Reuse the scrub list |
| Build artifacts | Gitignored `build/`, `build-sanitizers/`, `build-review-phase7*`, `build-surface-replay/` hold old archives and `producer-evidence.json` bound to source digests [VERIFIED: .gitignore `build/`,`build-*/`; ls] | Canonical run clears receipts and regenerates; stale installed prefixes are never reused |

## Common Pitfalls

### Pitfall 1: Admission digests bind the tools
**What goes wrong:** `provenance()` fails with `fixture admission mismatch: source_sha256`, or the surface check fails `surface admission mismatch`.
**Why:** `fixtures/original-sum.json` records `"source_sha256": digest(Path(__file__).read_bytes())` of `tools/check.py` [VERIFIED: tools/check.py:101,121-123]; `build_surface.expected()` records `'tool_script_sha256': sha(read(ROOT / 'tools/build_surface.py'))` [VERIFIED: tools/build_surface.py:273]; `build_compiled.py:96` does the same; git history shows `original-sum.json` changes with every `check.py` change [VERIFIED: git log].
**How to avoid:** Do not edit `build_surface.py`/`build_compiled.py`. When enrolling `tests/forms_api.c`, edit `check.py` once, run `python3 tools/check.py --admit`, review the diff (`source_sha256`, `reference_tools`), commit together.
**Warning signs:** canonical run stops at `provenance(build)` before building.

### Pitfall 2: macOS `CLOCK_MONOTONIC` is only microsecond-granular
**What goes wrong:** every sample reads 4000/5000/6000 ns; min/median are quantized +/-20%.
**Evidence:** smallest observed step `CLOCK_MONOTONIC` 1000 ns, `timespec_get(TIME_UTC)` 1000 ns, `CLOCK_MONOTONIC_RAW` 41 ns, `clock_getres` 42 ns [VERIFIED: ran]. A first naive harness printed `min=5000 ns` where the corrected one printed `min=4583 ns`.
**How to avoid:** `#if defined(__APPLE__)` use `CLOCK_MONOTONIC_RAW` and do NOT define `_POSIX_C_SOURCE` (with it defined, Darwin hides `CLOCK_MONOTONIC_RAW`); elsewhere `#define _POSIX_C_SOURCE 200809L` before any include and use `CLOCK_MONOTONIC` because glibc requires `_POSIX_C_SOURCE >= 199309L` for `clock_gettime` [CITED: man7.org clock_gettime(2)]; last resort C11 `timespec_get(TIME_UTC)` with a stderr "coarse wall-clock" warning. Batch the steady-state workload (x200 per window).
**Warning signs:** all samples are multiples of a round number.

### Pitfall 3: `EXCLUDE_FROM_ALL` targets still land in `compile_commands.json`
**Evidence:** CMake 4.4.3 test: `excl` target rows present in the exported database [VERIFIED: ran]. `check.py` requires every row to contain `-std=c17` and, with sanitizers, `-fsanitize=address,undefined` [VERIFIED: tools/check.py:755-762].
**How to avoid:** do not add the benchmark to `CMakeLists.txt` (script-built), or define it only under an OFF-by-default option and `message(FATAL_ERROR)` when combined with `GAMECUBICLE_SANITIZERS`.

### Pitfall 4: The compiler's `mftb` is the `mfspr` word
**Evidence:** `llvm-mc -triple=powerpc -mcpu=750` assembles `mftb 3`, `mftb 3, 268`, `mftbl 3` all to `0x7C6C42A6` (XO 339) and `mftbu 3` to `0x7C6D42A6`; the disassembly of the draft shows `mfspr 11, 268` [VERIFIED: ran]. The ISA word for `mftb` is XO 371 (`mftb 31 D tbr 371`) [CITED: MPC750UM Table A-26]. MPC750 "ignores the extended opcode differences between mftb and mfspr by ignoring bit 25 and treating both instructions identically" and allows user-mode TB reads with either [CITED: MPC750UM §2.3.5.1 "Processor Control Instructions-VEA" and Table 2-48 note 2].
**How to avoid:** the probe report stores raw words for any TB read. Phase 14 must accept XO 339 with SPR 268/269 and XO 371 with TBR 268/269. Implementing only the ISA-named XO 371 would fault the first compiled TB read. The pinned Clang 22.1.8 may differ from 21.1.8: record, do not assume.

### Pitfall 5: MPC750UM Table A-6 misprints the rotate opcodes
**Evidence:** Table A-6 lists `rlwimix 22`, `rlwinmx 20`, `rlwnmx 21`; Table A-1, Table A-2 (`rlwinmx 010101`) and Table A-41 (M-Form) give `rlwimi 20`, `rlwinm 21`, `rlwnm 23`, and the repo uses `case 21` for `rlwinm` [CITED: MPC750UM Tables A-6, A-1, A-2, A-41; VERIFIED: src/machine.c:180].
**How to avoid:** every number in a vector table must agree with at least two tables and an assembler; never take one table row as truth.

### Pitfall 6: Dest/source field swap between arithmetic and logical forms
`add/subf/mullw/divwu/neg` (XO-form) write `rD` in bits 6-10; `and/or/xor/andc/extsb/cntlzw/slw/srw/sraw/andi./xori` write `rA` in bits 11-15 and read `rS` in bits 6-10 (like existing `ori`: `r->gpr[ra] = r->gpr[rt] | ...` [VERIFIED: src/machine.c:179]). `or 3,4,5` = `0x7C832B78`; `subf 3,4,5` = `0x7C642850`. Aliasing vectors (`rA==rS`, `rA==rB`, `rD==rA==rB`) catch the swap. `subf rD,rA,rB` computes `rB - rA` (`sub rD,rA,rB` is `subf rD,rB,rA`) [CITED: PEM ch.8 `subf` page, "Simplified mnemonics"].

### Pitfall 7: `andi.` always records; SO; `cmp` constraints
`andi.`/`andis.` have no non-record variant and set CR0 LT/GT/EQ/SO every time ("Condition Register (CR0 field): Affected: LT, GT, EQ, SO") [CITED: PEM ch.8 `andi.` page]; with a 16-bit unsigned immediate the result's high half is zero so LT is never set. The machine has no XER, so SO=0 (existing comment: "XER/SO stays zero") [VERIFIED: src/machine.c:239]; SO can only become 1 through OE=1 arithmetic or an XER write, and both stay refused, so CR0.SO == 0 is an invariant to test. In 32-bit implementations `cmp/cmpl` with L=1 are invalid [CITED: PEM ch.8 `cmp`/`cmpl` pages, "In 32-bit implementations, if L = 1 the instruction form is invalid"]; the existing `cmpi` refuses `word & 0x03e00000` (crfD!=0, reserved, L) [VERIFIED: src/machine.c:240].

### Pitfall 8: Update forms and invalid-form rules
`lbzu/lhzu/lhau/lwzu(+x forms)`: invalid when `rA=0` **or** `rA=rD`; `stbu/sthu/stwu(+x)`: invalid when `rA=0` [CITED: PEM ch.8 `lbzu`, `lbzux`, `lhau` ("If rA = 0 or rA = rD, the instruction form is invalid") and `sthu` ("If rA = 0, the instruction form is invalid") pages]. Existing `stwu` refuses only `!ra` (`if (op==37 && (m->profile!=GC_PROFILE_HOMEBREW || !ra)) return GC_UNSUPPORTED;`) [VERIFIED: src/machine.c:229]. EA is written to `rA` only after a successful access.

### Pitfall 9: XER[CA] is invisible state
No XER exists and `gc_registers` is pinned at 136 bytes (`offsetof(gc_registers,cr)==128`, `offsetof(gc_registers,pc)==132`) [VERIFIED: tests/compiled_api.c:106]. If the probe shows `subfc/subfe/addc/adde/sraw/srawi/subfic/addic/addze` add an internal `xer_ca` field cleared by `gc_reset`, never exposed, tested only through follow-on `adde/addze/subfe` results. The constrained draft needs none.

### Pitfall 10: Division and 64-bit math
64-bit divide/modulo (variable or constant) emit calls to `__udivdi3` / `__umoddi3`; 64-bit multiply is inline (`mulhwu`,`mullw`); 32-bit `/` by variable is `divwu`/`divw`, `%` is `divwu+mullw+subf`, `/10` is `mulhwu`+shift [VERIFIED: ran clang 21.1.8 -O2 on `risk.c`]. ISA: `divwu` by zero leaves rD undefined [CITED: PEM ch.8 `divwu` page: "the contents of rD are undefined"]; `divw` additionally `INT_MIN/-1`. Project policy to adopt (document, [ASSUMED] needs ratification): refuse with `GC_UNSUPPORTED` and unchanged state on divisor 0 (and INT_MIN/-1).

### Pitfall 11: FPU appears if floating types appear
CONTEXT's "soft-float, no FPU" wording is a source rule, not a flag: the pinned argv has `-mcpu=750` and no `-msoft-float` [VERIFIED: fixtures/surface/recipe.json argv], and adding it would break the locked "same pinned argv" decision and change the ABI. Enforce it with the probe's FPU-opcode check (hard zero). With floating types in the source, `float`/`double` emit `fmuls/fadd` (op 59/63) [VERIFIED: ran, `f_mul`,`d_add`]. 32-byte struct copy stayed integer (`lwz/stw` x8). Source rule: no floating types, no struct returns/copies larger than needed, volatile word loops for fills.

### Pitfall 12: Verify-then-extract race and wrong OpenSSL
Existing `rebuild` hashes the archive file and then reopens it for `tarfile.open(archive)` (two reads) [VERIFIED: tools/build_surface.py:383,389]. In `producer.py` read the archive once into memory (54 MB), verify those bytes, and extract from `io.BytesIO(data)`. Assert `openssl version` starts with `OpenSSL 3.` (`/usr/bin/openssl` is LibreSSL 3.3.6 and fails: `Algorithm ed25519 not found`, `unable to load Public Key` [VERIFIED: ran]); run it with a scrubbed environment and `cwd` in the work dir.

### Pitfall 13: `splitlines()` on pdftotext output
`str.splitlines()` also splits at form feeds, shifting line numbers by one per page (538 pages); use `.split('\n')` when indexing extracted manual text [VERIFIED: ran; cost one wrong result].

### Pitfall 14: Pinned refusals the new forms must not disturb
Synthetic profile must keep refusing every new form; add pins like `tests/surface_api.c:237` (`const uint32_t forms[]={0x5464003e,0x7c83002e,0x7ca903a6,0x421ffffc,0x28030001};` run on a synthetic machine expecting `GC_UNSUPPORTED`, `retired==0`, `registers.pc==GC_RAM_BASE`) [VERIFIED: tests/surface_api.c:237-246]. Existing pinned-refused homebrew words that must stay refused: `0x48000003,0x4e800021,0x4e800420,0x7c0802a7,0x7c0a03a6,0x7c0803a7,0x7c0903a7,0x9420fff0` [VERIFIED: tests/compiled_api.c:88] and `0x7C841A15,0x7C841E14,0x2C830000,0x2C230000,0x2C430000,0x48000002,0x48000001,0x40000000,0x40820001` on synthetic [VERIFIED: tests/native_api.c:178-179]. A scan of every 8-hex literal in `tests/*.c|py|h` found no pinned word in the new primary-opcode set (34,35,38-47,28,29,26,27) other than data constants.

### Pitfall 15: ELF loader alignment rule for the draft's `aligned(32)` buffers
`gc_parse_elf` rejects any `PT_LOAD` with `p_align > 1` unless `p_align` is a power of two and `(p_vaddr ^ p_offset) & (p_align-1) == 0`: `if (align>1 && ((align & (align-1)) || ((address ^ file_offset) & (align-1)))) return GC_MALFORMED_CONTENT;` [VERIFIED: src/elf.c:27]. The admitted surface fixture uses `aligned(4)` only. The draft's `aligned(32)` `.xfb` section makes that segment `p_align = 0x20`; in the indicative lld-18 link it passed by luck (`vaddr 0x80005000`, file offset `0x260`), but the offset is linker-determined. The probe should mirror this rule in Python for every `PT_LOAD` and record `loader_compatible`; as a one-off smoke the lld-linked draft ELF (1324 bytes, 4 `PT_LOAD`) was created through `gc_create_homebrew(GC_CONTENT_ELF, ...)` with `GC_OK` and `gc_advance(m,4096,&p)` stopped `GC_UNSUPPORTED` after 19 retirements at pc `0x80003150` on word `0xb0a4ffd8` (`sth r5,-40(r4)`), i.e. the first missing form is exactly the first halfword store [VERIFIED: ran; indicative, non-pinned toolchain].

## Code Examples

### Hand-word composer (re-derive every vector; compare to `llvm-mc`)
```python
def D(op, rt, ra, d):             return (op<<26)|(rt<<21)|(ra<<16)|(d & 0xFFFF)          # D-form
def X(op, rt, ra, rb, xo, rc=0):  return (op<<26)|(rt<<21)|(ra<<16)|(rb<<11)|(xo<<1)|rc   # X-form (rt is rS for logical)
def XO(op, rt, ra, rb, xo, oe=0, rc=0): return X(op,rt,ra,rb,xo,rc)|(oe<<10)              # XO-form, OE bit 21
def CMP(ra, rb, xo, crf=0, L=0):  return (31<<26)|(crf<<23)|(L<<21)|(ra<<16)|(rb<<11)|(xo<<1)
def XFX(rt, spr, xo):             return (31<<26)|(rt<<21)|((((spr&31)<<5)|(spr>>5))<<11)|(xo<<1)  # halves swapped
# e.g. D(40,3,4,2)==0xA0640002 (lhz 3,2(4)); X(31,4,3,5,444)==0x7C832B78 (or 3,4,5); XFX(3,268,339)==0x7C6C42A6
# cross-check: echo 'lhz 3, 2(4)' | llvm-mc -triple=powerpc -mcpu=750 -show-encoding
```
All words in the Encoding Reference matched this composer, `llvm-mc` and the MPC750UM Table A-1 row, except the two `mftb/mftbu` ISA words
(composer/Table: XO 371; `llvm-mc`: XO 339) [VERIFIED: ran, 70 forms, 2 expected mismatches].

### Minisign verification without the CLI (tested against the live sidecar)
```python
import base64, subprocess
PUB = base64.b64decode('RWSGOq2NVecA2UPNdBUZykf1CCb147pkmdtYxgb3Ti+JO/wCYvhbAb/U', validate=True)  # repo pin TOOLCHAIN['key']
DER = bytes.fromhex('302a300506032b6570032100') + PUB[10:]            # Ed25519 SubjectPublicKeyInfo
lines = sidecar.decode('ascii').split('\n')                           # exactly 4 lines + trailing ''
sig = base64.b64decode(lines[1], validate=True)                       # 'ED' + keyid(8) + 64-byte Ed25519 over BLAKE2b-512(file)
gsig = base64.b64decode(lines[3], validate=True)                      # 64 bytes over sig[10:] + trusted-comment bytes
trusted = lines[2].removeprefix('trusted comment: ')
assert PUB[:2] == b'Ed' and sig[:2] == b'ED' and sig[2:10] == PUB[2:10] and len(sig) == 74
fields = dict(p.split(':', 1) for p in trusted.split('\t') if ':' in p)
assert fields['file'] == 'zig-aarch64-macos-0.17.1.tar.xz' and trusted.endswith('\thashed')
# primary: openssl pkeyutl -verify -pubin -inkey pk.der -keyform DER -rawin -in blake2b512(archive).bin -sigfile sig[10:].bin
# global : same command with message = sig[10:] + trusted.encode(), signature = gsig
```
Run against the live sidecar: key ids both `863aad8d55e700d9`, `file:zig-aarch64-macos-0.17.1.tar.xz`, timestamp 1793729246 (2026-11-03T18:07:26Z),
global signature `Signature Verified Successfully`; a one-bit-flipped trusted comment and a `0.17.2` rename both failed verification [VERIFIED: ran].
The primary signature needs the archive's BLAKE2b-512, so it was not checked (archive not downloaded). Negative controls use a throwaway key:
`openssl genpkey -algorithm ed25519`, `openssl pkey -in k.pem -pubout -outform DER`, `openssl pkeyutl -sign -rawin ...` all worked on OpenSSL 3.6.3 [VERIFIED: ran],
so a synthetic signed "archive" can exercise tampered-bytes, wrong-filename, wrong-key, legacy-`Ed`, truncated-sidecar and wrong-size cases offline.

### Draft VI guest source (compile-tested with Homebrew clang 21.1.8, `-DPROBE_BARRIERS` variant also compiled)
Original code; every offset is a labeled PLACEHOLDER (not a register fact, not third-party text). The window base `0xCC002000` is the VI base cited by
the prior research from YAGCD ch.5 [CITED: .planning/research/v0.5-CPU-TIME.md; hitmen.c02.at/files/yagcd/yagcd/chap5.html]; Phase 14's literal table (VI-01) replaces all indices.
```c
/* DRAFT probe input (Phase 13, unadmitted). Original, freestanding, no libogc. */
#include <stdint.h>
#define PROBE_WINDOW   UINT32_C(0xCC002000)   /* assumed window base; fixed in Phase 14 */
#define W 64u
#define H 48u
#define FRAME_WORDS ((W / 2u) * H)            /* one YUYV group = 2 pixels = 1 word */
enum { P_CONFIG = 0, P_TOP_HI = 8, P_TOP_LO = 9, P_BOT_HI = 10, P_BOT_LO = 11, P_POS = 16, P_STATUS = 20 }; /* PLACEHOLDER halfword indices */
#define STATUS_FIELD_BIT   0x4000u            /* placeholder bit; 0x8000 made clang emit lha+cmpwi (sign test) */
#define STATUS_PENDING_BIT 0x0100u
static volatile uint16_t *const dev = (volatile uint16_t *)PROBE_WINDOW;
volatile uint32_t xfb_a[FRAME_WORDS] __attribute__((section(".xfb"), aligned(32)));
volatile uint32_t xfb_b[FRAME_WORDS] __attribute__((section(".xfb"), aligned(32)));
volatile uint32_t palette[8] __attribute__((section(".input"), aligned(4))) =
    {0x10801080u,0x50805080u,0xa080a080u,0xeb80eb80u,0x20802080u,0x60806080u,0xb080b080u,0xe080e080u};
volatile uint32_t probe_mailbox __attribute__((section(".mailbox"), aligned(4)));
volatile uint32_t probe_frames  __attribute__((section(".mailbox"), aligned(4)));
volatile uint8_t  probe_flags[4] __attribute__((section(".mailbox"), aligned(4)));
static inline uint32_t time_low(void) { uint32_t v; __asm__ volatile("mftb %0" : "=r"(v)); return v; } /* 32-bit TBL only */
#ifdef PROBE_BARRIERS                        /* barrier asm is a SOURCE choice; compilers do not insert it for volatile */
#define BARRIER_IO()  __asm__ volatile("eieio" ::: "memory")
#define BARRIER_ALL() __asm__ volatile("sync" ::: "memory")
#define FLUSH(p)      __asm__ volatile("dcbf 0,%0" :: "r"(p) : "memory")
#else
#define BARRIER_IO()  ((void)0)
#define BARRIER_ALL() ((void)0)
#define FLUSH(p)      ((void)(p))
#endif
static void paint(volatile uint32_t *buf, uint32_t frame) {
    const volatile uint32_t *colors = palette + ((frame & 1u) ? 4 : 0);   /* literal words, no packing math */
    for (uint32_t band = 0; band < 4; ++band) { const uint32_t word = colors[band];
        for (uint32_t i = 0; i < FRAME_WORDS / 4u; ++i) *buf++ = word; }
}
static void write_xfb_address(uint32_t top, uint32_t bottom) {
    dev[P_TOP_HI] = (uint16_t)(top >> 16);  dev[P_TOP_LO] = (uint16_t)top;
    dev[P_BOT_HI] = (uint16_t)(bottom >> 16); dev[P_BOT_LO] = (uint16_t)bottom;
    BARRIER_IO();
}
static int wait_status(uint16_t mask, uint32_t budget_ticks) {            /* 32-bit time-base timeout */
    const uint32_t start = time_low();
    while (!(dev[P_STATUS] & mask)) if ((uint32_t)(time_low() - start) >= budget_ticks) return 0;
    return 1;
}
void probe_main(void) {                                                    /* called by start.s after r1 setup */
    static const uint16_t setup[] = { 0x0001u, 0x0f06u, 0x0018u, 0x00f0u, 0x0003u };
    for (uint32_t i = 0; i < sizeof(setup) / sizeof(setup[0]); ++i) dev[P_CONFIG + i] = setup[i];
    BARRIER_ALL();
    for (uint32_t frame = 0; frame < 4; ++frame) {
        volatile uint32_t *back = (frame & 1u) ? xfb_b : xfb_a;           /* two separate arrays: no index scaling */
        paint(back, frame); FLUSH(back); BARRIER_ALL();
        const uint32_t address = (uint32_t)(uintptr_t)back;
        write_xfb_address(address, address + W * 2u);
        if (!wait_status(STATUS_FIELD_BIT, 0x00ffffffu)) { probe_flags[0] = 1u; return; }
        dev[P_STATUS] = (uint16_t)(dev[P_STATUS] & ~(uint16_t)STATUS_PENDING_BIT);
        probe_frames = frame + 1u; probe_flags[frame & 3u] = (uint8_t)(frame + 1u);
    }
    probe_mailbox = 1u;
}
```
`start.s` = the surface `start.s` with `bl probe_main` [VERIFIED: fixtures/surface/start.s:5-7 pattern]. `link.ld` = surface `link.ld` with sections `.text`, `.input`, `.xfb` (NOLOAD, 12288 B), `.mailbox` (NOLOAD), stack `0x8000f000..0x80010000`, `/DISCARD/` of `.comment .note* .eh_frame* .gnu*` [VERIFIED: fixtures/surface/link.ld:13-27].

### Construct-to-form/helper table (Homebrew clang 21.1.8, same flags except `--target=powerpc-unknown-none`; indicative)
| C construct | Emitted | Verdict for the cut |
|-------------|---------|---------------------|
| `volatile uint16_t` read / write | `lhz` / `sth` (a `& 0x8000` poll becomes `lha`+`cmpwi`) | needed |
| `volatile uint8_t` write | `stb`, `stbx` for variable index | needed if bytes used |
| `if (x & 0x4000)` on a halfword | `lhz` + `andi.` + `bf 2` | `andi.` needed |
| 32-bit `a - b` | `subf` | needed |
| register compare (unsigned timeout) | `cmplw` (`cmpl`) | needed |
| 32-bit TB read (`mftb`) | `mfspr rD,268` | Phase 14 |
| `buf[(f&1)*N]` | `mulli` (+ `or`, `add`) | avoid: two arrays |
| bit packing `(y<<24)|...` | `rlwimi` x3 (op 20) or `or` | avoid: literal palette words |
| byte/halfword copy loop | `lbzu/stbu/lhzu/sthu` + `bdnz` | avoid: word loops |
| 64-bit `/` or `%` | **`__udivdi3` / `__umoddi3` call** | forbidden |
| 64-bit `*`, variable `<<` | inline `mulhwu/mullw/add`, `subfic/slw/srw/or` | forbidden (spec) |
| `float`/`double` | `fmuls`, `fadd` (FPU) | forbidden |
| 32-byte struct copy | 8x `lwz/stw` | ok but avoid |
| 32-bit `/` var, `%` var | `divwu`, `divwu+mullw+subf` | avoid |
| 32-bit `/ 10` | `lis/ori/mulhwu/srwi` | avoid |
| word fill loop through `volatile uint32_t *` | `stwu` + `bdnz` | existing forms |

## Encoding Reference (FORM-01 vector seeds)

Source for primary opcode/XO: MPC750UM Appendix A Tables A-1 (sorted by mnemonic), A-2 (by opcode) and the functional tables A-3 ... A-26 [CITED: nxp.com/docs/en/reference-manual/MPC750UM.pdf, Appendix A, text extracted locally];
semantics and invalid-form rules: PEM ch. 8 "Instruction Set" (MPCFPE32B, Rev 1 Jan 1997 scan with OCR) [CITED: bitsavers mirror `ftp.mirrorservice.org/sites/www.bitsavers.org/components/motorola/PowerPC/MPCFPE32B_...Jan97.pdf`, pages cited as 8-xx; OCR text has glitches like `Ibz` for `lbz`].
**Words were hand-composed by me from the field diagrams with the composer above (not emulator output) and each equals `llvm-mc -triple=powerpc -mcpu=750` output.** The executor must re-derive, not copy.

| Form | Primary / XO | Hand words (operands) | Traps / project policy |
|------|--------------|-----------------------|------------------------|
| `lbz` | 34 | `0x88640000` (3,0(4)); `0x8864FFFF` (3,-1(4)); `0x88A07FFF` (5,32767(0)) | zero-extend; `rA=0` => literal 0 base [PEM `lbz` page] |
| `lhz` | 40 | `0xA0640002` | zero-extend; require 2-byte alignment (project policy, mirrors the word `& 3` rule) |
| `lha` | 42 | `0xA8640002` | sign-extend 16->32 [PEM `lha` page] |
| `stb` | 38 | `0x98640001` | stores `rS[24:31]` only; neighbours untouched [PEM `stb` page] |
| `sth` | 44 | `0xB0640002` | stores `rS[16:31]` big-endian [PEM `sth` page] |
| update D | `lbzu 35, lhzu 41, lhau 43, stbu 39, sthu 45` | `0x8C640001, 0xA4640002, 0xAC640002, 0x9C640001, 0xB4640002` | invalid: `rA=0`; loads also `rA=rD` |
| indexed | `lbzx 31/87, lhzx 279, lhax 343, stbx 215, sthx 407, stwx 151` | `0x7C6428AE, 0x7C642A2E, 0x7C642AAE, 0x7C6429AE, 0x7C642B2E, 0x7C64292E` | bit 31 reserved 0; EA=(rA\|0)+rB |
| update indexed | `lwzux 55, lbzux 119, lhzux 311, stwux 183, stbux 247, sthux 439` | `0x7C64286E, 0x7C6428EE, 0x7C642A6E, 0x7C64296E, 0x7C6429EE, 0x7C642B6E` | `lwzux` appeared in the constrained draft |
| byte-reverse | `lhbrx 790, sthbrx 918` | `0x7C642E2C, 0x7C642F2C` | unlikely; `0x1234` bytes -> `0x3412` |
| `subf` | 31/40 | `0x7C642850` (3,4,5) | `rD = rB - rA`; OE/Rc refuse |
| carry arith | `subfc 8, subfe 136, addc 10, adde 138, addze 202, subfze 200` | `0x7C642810, 0x7C642910, 0x7C642814, 0x7C642914, 0x7C640194, 0x7C640190` | need internal XER[CA]; `addze/subfze` rB field reserved 0 |
| `neg` | 31/104 | `0x7C6400D0` | rB reserved 0; `neg(0x80000000)=0x80000000` |
| multiply/divide | `mullw 235, mulhwu 11, mulhw 75, divwu 459, divw 491` | `0x7C6429D6, 0x7C642816, 0x7C642896, 0x7C642B96, 0x7C642BD6` | `mulhw*` OE position reserved; divide by 0 undefined |
| D-form arith | `mulli 7, subfic 8, addic 12, addic. 13` | `0x1C64FFF9` (3,4,-7), `0x20640064, 0x30640064, 0x34640064` | `subfic/addic*` set CA |
| logical X | `and 28, andc 60, or 444, xor 316, nor 124` | `0x7C832838, 0x7C832878, 0x7C832B78, 0x7C832A78, 0x7C8328F8`; `mr 3,4` = `0x7C832378` | dest in rA slot (Pitfall 6); Rc=0 only |
| single-source | `extsb 954, extsh 922, cntlzw 26` | `0x7C830774, 0x7C830734, 0x7C830034` | rB field reserved 0; `cntlzw(0)=32` |
| shifts | `slw 24, srw 536, sraw 792, srawi 824` | `0x7C832830, 0x7C832C30, 0x7C832E30, 0x7C833E70` (SH=7) | use `rB[26:31]`; >=32 => 0 (`slw/srw`) or sign fill (`sraw`); CA rules |
| D-form logical | `andi. 28, andis. 29, xori 26, xoris 27` | `0x708300FF, 0x748300FF, 0x688300FF, 0x6C8300FF` | `andi./andis.` always record CR0 |
| rotate | `rlwimi 20, rlwnm 23` (`rlwinm 21` exists) | `0x5083442E, 0x5C83283E`; existing `0x5483442E`; Rc=1 `0x5483442F` refused today | Table A-6 typo (Pitfall 5) |
| compare | `cmp 31/0, cmpl 31/32` | `0x7C032000` (cmpw 3,4), `0x7C032040` (cmplw) | crfD!=0 and L=1 refused; `cmpwi 1,3,0` = `0x2C830000` is already a pinned refusal |
| barriers | `sync 31/598, eieio 31/854, isync 19/150, dcbf 31/86` | `0x7C0004AC, 0x7C0006AC, 0x4C00012C, 0x7C0028AC` (`dcbf 0,5`) | no cache model: retire as no-ops; reserved fields must be 0; "the MPC750 does not reorder noncacheable accesses, eieio is not needed" [CITED: MPC750UM §2.3.5.2 Table 2-52, eieio row] |
| time base | `mfspr 31/339`, `mftb 31/371` | `0x7C6C42A6` (TBL), `0x7C6D42A6` (TBU), `0x7C6C42E6`, `0x7C6D42E6` | halves of the SPR number are swapped in bits 11-20; Phase 14 owns semantics |

**Independent semantic vectors** (computed with a ~25-line Python reference written from the PEM pseudo-code, not from the emulator):
| Vector | Initial | Expected |
|--------|---------|----------|
| `subf 3,4,5` | r4=5, r5=3 | r3=`0xFFFFFFFE` |
| `subfc 3,4,5` | r4=0, r5=7 / r4=1, r5=0 / r4=r5=`0xFFFFFFFF` | (7, CA=1) / (`0xFFFFFFFF`, CA=0) / (0, CA=1) |
| `addc 3,4,5` | `0xFFFFFFFF`+1 / `0x7FFFFFFF`+1 | (0, CA=1) / (`0x80000000`, CA=0) |
| `adde 3,4,5`, CA=1 | `0xFFFFFFFF`+0 / `0xFFFFFFFF`+`0xFFFFFFFF` | (0, CA=1) / (`0xFFFFFFFF`, CA=1) |
| `sraw 3,4,5` | `0x80000001`>>1 / `0x80000000`>>31 / `0x80000000`>>32 / `0x7FFFFFFF`>>32 / `0x80000000`>>64 | (`0xC0000000`,1) / (`0xFFFFFFFF`,0) / (`0xFFFFFFFF`,1) / (0,0) / (`0x80000000`,0) |
| `slw`/`srw` | 1<<31 / 1<<32 / 1<<33 / 1<<64 | `0x80000000` / 0 / 0 / 1 (shift = `rB & 63`) |
| `mulhwu`,`mullw`,`mulli` | `0xFFFFFFFF`x`0xFFFFFFFF`; 3 x -7 | high `0xFFFFFFFE`, low 1; `0xFFFFFFEB` |
| `divwu` | 7/2; `0xFFFFFFFF`/1; x/0 | 3; `0xFFFFFFFF`; refuse |
| `cmpw`/`cmplw` | `0xFFFFFFFF` vs 1 | CR0 = LT (`0x80000000`) / GT (`0x40000000`); other CR fields preserved |
| `andi.` | `0xF0F0F0F0` & `0x00FF`; `0xFFFF0000` & `0xFFFF` | r=`0xF0`, CR0=GT; r=0, CR0=EQ; SO=0 |
| `extsb`/`extsh`/`neg`/`cntlzw` | `0xFF`; `0x8000`; `0x80000000`; 0 | `0xFFFFFFFF`; `0xFFFF8000`; `0x80000000`; 32 |
| `lha` vs `lhz` of halfword `0x8001` | memory `80 01` | `0xFFFF8001` vs `0x00008001` |
| `stb`/`sth` of `0x12345678` | | bytes `78` / `56 78`; adjacent bytes unchanged |
Address edges for the flat profile (`GC_HOMEBREW_RAM_BASE UINT32_C(0x80000000)`, `GC_HOMEBREW_RAM_SIZE UINT32_C(0x01800000)` [VERIFIED: include/gamecubicle/gamecubicle.h:23-24]):
last byte `0x817FFFFF` ok, `0x81800000` fault, `0x7FFFFFFF` fault; last halfword `0x817FFFFE` ok, `0x817FFFFF` misaligned fault; EA wrap `0xFFFFFFFF + 1` => fault; `rA=0` base with `d=0x7FFF`/`-1` => fault (unmapped), zero base never reads `r0`.

**Refusal-variant generator (apply to every implemented base word):** set Rc (bit 0), set OE (bit 10) on XO forms, set each reserved field bit
(rB of `neg/extsb/extsh/cntlzw/addze`, bit 31 of indexed X-forms, bits 6-10 of `sync/eieio`), `rA=0` on update forms, `rA=rD` on load-update forms, crfD!=0 and L=1 on compares,
`mulhw*` with OE position set, and BO/BI variants of branches. Each must return `GC_UNSUPPORTED` with `retired==0`, unchanged PC/GPR/CR/LR/CTR/RAM, `progress.instruction == word`, sticky on repeat, and identical after `gc_reset` of a machine whose image contains the word
(state-integrity pattern: `struct full_state`, `capture_full`, `same_full` [VERIFIED: tests/surface_api.c:264-273,464-477]).

## Pre-probe of the draft (non-pinned LLVM 21.1.8; indicative only)

Command class: `clang --target=powerpc-unknown-none -mcpu=750 -mno-altivec -O2 -g0 -ffreestanding -fno-builtin -fno-stack-protector -fno-unwind-tables -fno-asynchronous-unwind-tables -fno-pic -fno-pie -fomit-frame-pointer -fno-lto -fno-optimize-sibling-calls -c`, then `llvm-objdump -d --triple=powerpc` [VERIFIED: ran]. Existing interpreter set at HEAD (homebrew): `addi addis ori rlwinm(Rc=0) add lwz lwzx stw stwu(ra!=0) cmpi/cmpli(CR0) b bl bc(BO 4/12/16) blr mtctr mflr mtlr`.

| Variant | New forms (alias-collapsed) | Count | Helpers / FPU |
|---------|-----------------------------|-------|----------------|
| A: first draft (index scaling, packing math, `0x8000` poll) | `sth stb stbx lhz lha andi. subf cmpl mulli or` + TB read | 10 + TB | none / none |
| A + `PROBE_BARRIERS` | + `sync eieio dcbf` | 13 + TB | none / none |
| C: constrained (the source above) | `sth lhz stb stbx andi. subf cmpl or lwzux` + TB read | 9 + TB | none / none |
| C + `PROBE_BARRIERS` | + `sync eieio dcbf` | 12 + TB | none / none |
`llvm-nm` listed no undefined symbols for any variant; no mnemonic outside integer/branch/barrier families. [INFERENCE] The real guest should sit at the edge of "about ten", so the plan must budget one constrain-and-reprobe iteration and keep the probe cheap to rerun (the Zig compile of a small source takes seconds; the cost is the 54 MB fetch and ~10 s extraction/compile [VERIFIED: build/compiled-rebuild-proof.json `"seconds": 10.433044667122886`]).

**Counting rule to fix in the gate document before the probe runs** (avoids post-hoc gaming): count distinct `(primary opcode, XO)` instruction forms present in the linked `.text` and absent from the interpreter set above; collapse aliases (list in Anti-Patterns); count a record form (`andi.`) as its own opcode; count a TB read once and tag it "Phase 14"; tag `sync/eieio/isync/dcbf` "no-op class" but still count them; report FPU opcodes (primary 4, 48-55, 59, 63) and every undefined symbol separately with a hard zero requirement.

**Outcome rules** (thresholds are [ASSUMED], ratify in the plan): (A) within cut if counted new forms <= 12 excluding the Phase-14 TB read, zero FPU, zero undefined symbols; (B) otherwise list the responsible constructs from the table above, constrain the source, re-probe once through the pinned producer; (C) still over, or any FPU/helper that survives constraint => scanout requirements move per `REQUIREMENTS.md` "FORM-02 fallback: if triggered, VI-03, FRAME-01..02, GUEST-01..02, PKG-01 move to the next milestone and PKG-02/PKG-03 shrink to the Phase 13-14 scope" [VERIFIED: .planning/REQUIREMENTS.md:101] with `ROADMAP.md` updated.

## Producer reacquisition: what exists, what to add

**Already scripted** (`build_surface.rebuild`): exact archive size equality, SHA-256 equality, bounded safe extraction (<= 25000 members, <= 600 MiB, no absolute/`..` paths, only files/dirs, `filter='data'`), zig binary SHA-256 `COMPILER_SHA = 'bb6397b497438ce9e9d0d668fbfb42e777082f2b0af87ab06dec5ec928e19df5'`, `zig version == 0.17.1`, scrubbed env + isolated `ZIG_GLOBAL_CACHE_DIR`/`ZIG_LOCAL_CACHE_DIR`, compile of admitted inputs, byte comparison [VERIFIED: tools/build_surface.py:23-25,379-417].
**Not scripted:** any network fetch (no URL code; caller supplies `--archive`); any minisign verification (admission text is "Historical evidence ... reference minisign CLI unavailable" [VERIFIED: tools/build_surface.py:74-76]); signed-filename check; containment of the work directory outside the repo; verify-and-extract from the same bytes.
**To add (`tools/producer.py`, new file; do not edit `build_surface.py`):**
1. `fetch`: https only, URL must equal `TOOLCHAIN['archive_url']` (+ the `.minisig` URL), destination directory must be new/empty and `realpath` outside `ROOT`, read at most `archive_size+1` bytes, write `*.partial` then rename after verification, add a neutral `?source=<automation name>` query value as the official mirror guidance asks (do not embed project or user names) [CITED: ziglang.org/download/community-mirrors "include ... a query parameter named `source`"]; honour `429/503/504` by failing with a clear message, no retry loop.
2. `verify` (pure function over bytes, takes pubkey as a parameter so tests can use a throwaway key): size, SHA-256, BLAKE2b-512, primary + global Ed25519, key id match, algorithm `ED` only, trusted-comment `file:` equals the requested tarball name and ends `hashed` (the reference tool does not check the `file` field, the verifier must [CITED: community-mirrors page]).
3. `extract`: from the verified in-memory bytes (`io.BytesIO`) using the existing member policy; then hash the `zig` binary and run `zig version`.
4. Negative controls (offline, throwaway key): flipped archive byte, flipped digest, wrong filename in the trusted comment, wrong key, legacy `Ed`, truncated sidecar, extra/missing lines, wrong size, destination inside the repo.
**Uncertainty to report honestly:** on 2026-11-23 `index.json`, the download page and the 326-byte `.minisig` were served, but the 54 MB tarball was NOT requested, so its availability, rate-limit behavior and byte agreement are unobserved. A community-mirror fallback is documented but its list location was not fetched [ASSUMED]. If the network or the official source is unavailable, SEAM-03 must stay open: the pre-probe above is not pinned-producer evidence and must not close it. The repo pin, the live index and the live download-page key agree character for character [VERIFIED: tools/build_surface.py:92 vs fetched page].

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Admission text "verified with OpenSSL, historical" | Executable verifier with negative controls | Phase 13 | Reacquisition becomes repeatable instead of narrative |
| `mftb` as a distinct XO 371 word | Compilers emit `mfspr 268/269` for `mftb` | LLVM alias behavior observed 21.1.8 | Phase 14 accepts both |
| Zig 0.17.1 (2026-11-02) | latest stable at research date; `0.18.0-dev` exists | 2026-11-23 | Keep the pin; do not float |

**Deprecated/outdated:** the Jan-1997 PEM scan and MPC750UM are the era-correct references for the 750-family integer ISA; Gekko adds paired singles and other extensions not needed here.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Gate thresholds: <= 12 new forms excluding the TB read, zero FPU, zero helpers | Pre-probe outcome rules | Gate decision too lenient/strict; plan must ratify, no owner prompt needed (FORM-02 is bookkeeping) |
| A2 | Halfword accesses require 2-byte alignment (project policy mirroring the word rule); hardware tolerates many misaligned accesses | Encoding Reference | A guest relying on misaligned halfword access would fault; documented project-defined |
| A3 | `divwu/divw` by zero and `INT_MIN/-1` refuse with `GC_UNSUPPORTED` | Pitfall 10 | Guest dividing by variable zero never retires; ISA says result undefined so refusal is defensible |
| A4 | `dcbf` (and `sync/eieio/isync`) retire as no-ops without EA validation | Encoding Reference | A guest probing `dcbf` of an unmapped address would not fault here |
| A5 | Pinned Zig's Clang 22.1.8 assembles `mftb`/emits forms like Homebrew 21.1.8 | Pitfall 4, Pre-probe | Real counts may differ; the pinned probe is authoritative |
| A6 | `zig cc -O2` does not enable UBSan runtime calls (if it did, `--no-undefined` would surface them) | Probe flags | A surprise undefined symbol would trip the helper gate; detectable |
| A7 | A community-mirror fallback exists and verifies with the same signature | Producer section | If absent, SEAM-03 blocks when ziglang.org is unreachable |
| A8 | Linux/glibc clock behavior and GCC acceptance of the skeletons match the cited man page and Clang results | Pitfall 2, Pattern 1 | Local-only tool; CI does not run it |

## Ordering and commit-slicing constraints

1. **Baseline before refactor.** Capture (a) the normalized canonical report and (b) the A/B benchmark numbers at the current HEAD before touching `src/machine.c`. For the baseline source tree prefer `git archive <sha> | tar -x -C <empty temp dir>` over `git worktree add` (no git metadata to clean up; `workflow.use_worktrees` is false).
2. **Seam commit touches only `src/machine.c`.** Everything else (benchmark, tools, docs) is a separate commit so "no header/golden/test edit" is a one-line `git diff --stat` check and the refactor stays "revertible by one commit".
3. **Probe before forms.** SEAM-03 requires the forms to be recorded before any form is implemented; the gate document is the dependency edge between the probe stream and the interpreter-forms stream. The seam refactor is independent of both.
4. **One `check.py` edit.** Batch every `check.py` change (new inventory, sources/artifacts, sanitizer link list) into a single commit followed by `python3 tools/check.py --admit` and review of the `fixtures/original-sum.json` diff.
5. **Canonical runs only at close and after the check.py enrollment;** per-task feedback uses the quick run. All commands run headless in the background (AUTONOMY.md "Background automation").
6. **Network/producer step is its own task** with an explicit blocked outcome ("source unreachable") that does not fabricate pinned evidence.

## Open Questions (RESOLVED)

1. **Implement the TB read (`mfspr 268/269`, `mftb`) in Phase 13?**
   - Known: the draft needs it; a deterministic value needs the Phase 14 model clock.
   - Recommendation: record raw words and author vectors in Phase 13, count it toward the cut as "Phase 14", implement with TIME-02; keep it refused on the flat profile.
   - RESOLVED: 13-02-PLAN.md Decision 3 classes the four encodings `time-base-phase-14`, records them as raw words and excludes them from both cut counts; 13-04-PLAN.md `forms_time_base_refused` pins them as refused on both profiles; Phase 14 TIME-02 implements their values. This departs from the recommendation above to count the TB read: the exclusion is a pre-registered, reversible planning choice (AUTONOMY.md), and 13-03-PLAN.md Task 2 requires the gate document to state the verdict both with and without the TB read counted (one `**Time-base readings:**` line checked against the report), to name the exclusion and the "about ten" to <=10 semantic / <=12 total widening as the deciding choices, and to record in its Outcome rationale what each reading would have done. For the indicative constrained-plus-barriers draft (9 semantic + 3 no-op-class) that is total 12 (margin 0) without the TB read and 13 (over) with it. This reconciliation note is committed with the Phase 13 plan commit.
2. **Do the new forms apply to `homebrew-flat-mem1-1`?**
   - Known: precedent adds measured forms to the existing profile name and documents them ("Measured homebrew integer forms") [VERIFIED: docs/homebrew-profile.md:32-47]; synthetic keeps refusing them.
   - Recommendation: gate by `homebrew_family(m)`, update that doc section, keep capability values `7` and `1543` unchanged.
   - RESOLVED: 13-04-PLAN.md gates every new form by the precomputed `homebrew_family` flag with `forms_synthetic_refused` pinning synthetic refusal; 13-05-PLAN.md Task 1 extends "Measured homebrew integer forms" and keeps capability values 7 and 1543.
3. **Where do vectors live?** Recommendation: new `tests/forms_api.c`; plumbing listed under Wave 0 Gaps. If the probe requires only 3-4 forms the cheaper alternative is extra named cases in `homebrew_api.c` (`HOMEBREW_REQUIRED` in `check.py`).
   - RESOLVED: 13-04-PLAN.md creates `tests/forms_api.c` (expected values re-derivable from the committed `tools/forms_reference.py`), and 13-04-PLAN.md Task 3 (the final task of wave 4) enrolls it via `FORMS_REQUIRED` in one batched `check.py` edit followed by `--admit`.
4. **Exact gate thresholds (A1).** Ratify in the plan.
   - RESOLVED: 13-02-PLAN.md Decision 6 fixes, before any probe, `new_form_count_semantic` <= 10 and `new_form_count` <= 12 (no-op-class barriers counted only in the total) plus the Decision 5 hard zeros, frozen in `tools/probe_vi.py`; the gate document in 13-03 quotes this "about ten" reconciliation.
5. **Cold-cache effect:** after the 24 MiB reset the surface advance runs cold (4.5 us here vs 3.5 us in the lens harness). Record "post-reset" and optionally a warm repeat; do not mix.
   - RESOLVED: 13-01-PLAN.md Task 1 resets untimed before every sample and Task 3(d) labels the recorded numbers "post-reset cold cache"; no warm repeat is mixed in.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Zig (`zig`) | SEAM-03 probe | no (`which zig` empty) | - | Reacquire pinned 0.17.1 archive (plan step); no substitute for closing SEAM-03 |
| minisign / signify | signature check | no | - | OpenSSL 3.6.3 procedure above (tested) |
| OpenSSL 3.x | Ed25519 verify | yes `/opt/homebrew/bin/openssl` 3.6.3; `/usr/bin/openssl` is LibreSSL 3.3.6 | 3.6.3 | assert `OpenSSL 3.` prefix, resolve explicitly |
| shasum / hashlib | digests | yes | - | - |
| Python | tools | yes | 3.14.4 | - |
| CMake / Apple clang | build | yes | 4.4.3 / 21.0.0 | - |
| Homebrew LLVM with ppc32 | pre-probe, `llvm-mc` cross-check | yes | 21.1.8 | skip (indicative only) |
| Network to ziglang.org | fetch | index, page, sidecar reachable 2026-11-23; tarball untested | - | community mirrors [ASSUMED]; else block SEAM-03 |
| Linux host / GCC | portability of bench and skeleton | not available locally (docker binary present, not used: no image pulls) | - | CI is Linux but does not run the bench; cite man page |
| Disk | extract 419 MiB + archive 54 MB | 253 GiB free | - | - |

**Missing dependencies with no fallback:** none blocking planning; the pinned archive must be fetched to close SEAM-03.
**Missing dependencies with fallback:** minisign (OpenSSL), Linux (documentation).

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | CTest + C native executables printing strict JSON inventories; Python `unittest` controls; canonical orchestrator `tools/check.py` |
| Config file | `CMakeLists.txt`; `workflow.test_command` in `.planning/config.json` |
| Quick run command | `cmake --build build && ctest --test-dir build -R '^(native_api\|allocation_api\|compiled_api\|surface_api\|harness_controls)$' --output-on-failure` (about 2.3 s of tests from `build/ctest-results.xml`: 0.48+0.53+0.24+0.52+0.54) |
| Full suite command | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` (about 34.5 s normal locally [VERIFIED: build/check-report.json total_seconds 34.51778879202902]) |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SEAM-01 | No behavior change | existing inventories + differential | quick run above; `python3 tools/check.py --build-dir build`; differential harness (below); `test "$(grep -c GC_PROFILE_HOMEBREW src/machine.c)" = 1`; `git diff --exit-code HEAD -- include/ tests/ fixtures/` on the seam commit; `nm -g` public symbol sets of baseline vs new archive equal | existing suite yes; differential harness Wave 0 (throwaway) |
| SEAM-01 negative controls | Suite has teeth over the seam | mutation probes (throwaway, each reverted) | (1) predicate forced false => `homebrew_api`/`allocation_api` fail; (2) fast-path bound `<=`->`<` => `memory_fault_edges`/`surface_api` fail; (3) drop alignment test => `memory_fault_edges` fails | Wave 0 recipe |
| SEAM-02 | Local benchmark, reset separated, min/median >= 9 | tool run | `python3 tools/bench.py --tree . [--tree <baseline worktree>]` | Wave 0 |
| SEAM-02 negative controls | Not a gate; drift detected | control | corrupt a copy of the fixture => tool exits nonzero with `workload drift`; `grep -c bench tools/check.py CMakeLists.txt .github/workflows/check.yml` is 0; `ctest -N` still lists exactly the 8 `CTEST_REQUIRED` names [VERIFIED: tools/check.py:28-29] | Wave 0 |
| SEAM-03 | Verified reacquisition + recorded probe | tool + offline check | `python3 tools/producer.py verify ...`; `python3 tools/probe_vi.py --check` (offline, zero producer invocations); explicit `--rebuild --archive <path>` replay equals `probe.elf` bytes | Wave 0 |
| SEAM-03 negative controls | Fail closed | offline controls | throwaway-key sidecar cases (list in Producer section); edit report counts / source byte / ELF byte => `--check` fails with `PROBE_FAIL:`; undefined symbol in a variant => helper list nonempty and gate flags it | Wave 0 |
| FORM-01 | Every probed form vectored | native executable | `ctest --test-dir build -R forms_api --output-on-failure`; named inventory in `check.py` (`FORMS_REQUIRED`) with `report_controls` | Wave 0 (`tests/forms_api.c`) |
| FORM-01 negative controls | Wrong expected + refusal | `forms_api --wrong-result` expecting exit 42 and a stderr marker (pattern of `native_api --wrong-result` [VERIFIED: tests/native_api.c:337-349]); synthetic-refusal pins; ASan/UBSan run on all address-edge vectors | Wave 0 |
| FORM-02 | Dated gate record, one outcome | document check (record format to be fixed in the plan) | `grep -c '^\*\*Outcome:\*\*' 13-GATE-DECISION.md` equals 1; outcome in {within-cut, constrained-reprobed, scanout-moved}; probe-report digest in the doc equals `sha256(probe-report.json)`; if moved: `git diff` shows ROADMAP/REQUIREMENTS edits | Wave 0 |

### Differential equivalence harness (throwaway, scratch dir, not retained)
Public-API-only C driver compiled against the baseline tree and the refactored tree with identical flags, stdout diffed. Cover: synthetic `original_sum` words; original DOL and ELF; `fixtures/compiled/fixture.elf`; `fixtures/surface/fixture.elf` plus its zeroed-idle fault variant (`memset(owned+192,0,4)` pattern [VERIFIED: tests/surface_api.c:604]); 20k seeded xorshift programs per profile (opcode mix weighted toward 14,15,24,31,32,36,37,34-45,11,10,18,16,19,21 and random words), budgets split as `{4096}`, `{1,1,...}`, `{17,...}`, `{1,2,7,3,5,10}` repeating (the existing split pattern [VERIFIED: tests/native_api.c:121]); after every `gc_advance` print an FNV-1a/64 of GPR/CR/PC/LR/CTR/stop/retired/instruction, plus a 64 KiB RAM window each call and the full RAM every 64th program. Identical output files are the acceptance; the sanitizer run repeats it under ASan/UBSan.

### Sampling Rate
- **Per task commit:** `cmake --build build` (warnings-as-errors, ~3 s) + the quick run (~2.3 s); `python3 tools/probe_vi.py --check` and `python3 tools/producer.py --self-test` for tool tasks.
- **Per wave merge:** `ctest --test-dir build --output-on-failure` (about 16 s: `compiled_controls` is 8.96 s, `surface_controls` 2.30 s, `homebrew_api` 2.20 s [VERIFIED: build/ctest-results.xml]).
- **Phase gate:** both canonical commands green before `/gsd-verify-work`; compare normalized `check-report.json` (drop `timings`; archive/header digests expected to change only for the archive) against the baseline captured at HEAD.

### Wave 0 Gaps
- [ ] `tools/bench_advance.c`, `tools/bench.py` + baseline capture at HEAD before the refactor lands
- [ ] baseline canonical report capture (normalized) at HEAD
- [ ] `tools/producer.py` (+ self-test with throwaway key), `tools/probe_vi.py`, `fixtures/vi-probe/*`
- [ ] differential harness (scratch) and mutation-probe recipe
- [ ] `tests/forms_api.c` and its plumbing: `CMakeLists.txt` (executable, test, C17, warnings, three sanitizer lists), `tools/check.py` (`CTEST_REQUIRED`, `FORMS_REQUIRED`, canonical validation + `report_controls`, `producer_evidence` sources/artifacts, sanitizer `link_files`, optional `package_stale_control` probes) then `python3 tools/check.py --admit`; `tools/package_check.py` picks the set up through `check.CTEST_REQUIRED` [VERIFIED: tools/package_check.py:86]
- [ ] docs: `docs/homebrew-profile.md` "Measured homebrew integer forms", `docs/qualification.md` local-benchmark note; keep all headings `docs()` requires [VERIFIED: tools/check.py:159-171]

## Security Domain

`security_enforcement` is enabled in `.planning/config.json` (`"security_asvs_level": 1`, `"security_block_on": "high"`).

### Applicable ASVS Categories
| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | - |
| V3 Session Management | no | - |
| V4 Access Control | no | - |
| V5 Input Validation | yes | Strict JSON (`strict`), bounded reads, tar member policy, exact URL/filename equality, base64 `validate=True`, fixed field lengths |
| V6 Cryptography | yes | OpenSSL Ed25519 + `hashlib.blake2b`; no custom crypto; pinned key from repo, never from the network |
| V10/V14 Supply chain and config | yes | pin by SHA-256 + size + signed filename; isolated directory; never committed; scrubbed env; no auto-run on fetch |
| V12 Files | yes | destination containment (`realpath` outside repo), `*.partial` then rename, `filter='data'`, size/member caps |

### Known Threat Patterns
| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Tar path traversal / symlink / device members | Tampering, EoP | Existing member checks + `filter='data'` [VERIFIED: tools/build_surface.py:394-398] |
| Decompression bomb | DoS | member count and total-size caps (25000 / 600 MiB), archive size cap equals pinned size |
| Downgrade or swap to another signed Zig file | Spoofing | trusted-comment `file:` must equal the requested name; reject legacy `Ed` |
| Mirror or MITM tamper | Tampering | SHA-256 + BLAKE2b-512 Ed25519 verification against the repo-pinned key before extraction |
| Verify/extract TOCTOU | Tampering | one read, extract from the verified bytes |
| Running an untrusted binary | EoP | execute only after hash identity of the `zig` binary; env scrub; isolated caches; timeouts (30 s) and bounded output (64 KiB) as in `run()` [VERIFIED: tools/build_surface.py:368-376] |
| Host OOB through new guest accesses | Tampering | bounds checked before pointer formation in `mapped()`; vectors at RAM edges under ASan/UBSan |
| Public-artifact leakage | Info disclosure | no local paths, temp dirs or tool-results paths in report/doc (AGENTS.md) |

## Sources

### Primary (HIGH confidence)
- Repo files read this session: `AGENTS.md`, `.planning/{AUTONOMY,LESSONS,REQUIREMENTS,ROADMAP,STATE}.md`, `13-CONTEXT.md`, `src/machine.c`, `include/gamecubicle/gamecubicle.h`, `CMakeLists.txt`, `tools/{check,build_surface}.py`, `fixtures/surface/{recipe,oracle,admission}.json`, `surface.c`, `start.s`, `link.ld`, `tests/{native_api,allocation_api}.c` (full), ranges of `tests/{surface_api,compiled_api,homebrew_api,homebrew_support,surface_controls}`, `docs/homebrew-profile.md`, `.planning/research/v0.5-*.md`, `v0.3-PRODUCER.md`
- https://ziglang.org/download/index.json (0.17.1 entries, date 2026-11-02)
- https://ziglang.org/download/ (public key, `.minisig` link, "Latest Stable Version")
- https://ziglang.org/download/community-mirrors/ (verification rules, `file` trusted-comment field, `source` query parameter)
- https://ziglang.org/download/0.17.1/zig-aarch64-macos-0.17.1.tar.xz.minisig (326-byte sidecar, verified with OpenSSL against the repo key)
- https://jedisct1.github.io/minisign/ (signature and key formats, prehash BLAKE2b-512, global signature)
- https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf (Appendix A tables, §2.3.5.1 mftb note, Table 2-48 note 2)
- PowerPC Programming Environments Manual (32-bit), Rev 1 Jan 1997, bitsavers mirror `ftp.mirrorservice.org/sites/www.bitsavers.org/components/motorola/PowerPC/MPCFPE32B_PowerPC_Programming_Environments_for_32-Bit_Microprocessors_Jan97.pdf` (OCR scan; cited by instruction-page name because OCR page footers print after the page content and are off by one; also §4.3.1 "Processor Control Instructions-VEA" for the `mftb` TBR encodings 268/269)
- https://man7.org/linux/man-pages/man2/clock_gettime.2.html (`_POSIX_C_SOURCE >= 199309L`)

### Secondary (MEDIUM confidence)
- Homebrew LLVM 21.1.8 `llvm-mc`/`clang`/`llvm-objdump` as an independent assembler/compiler, not authoritative for the pinned build

### Tertiary (LOW confidence)
- Linux/GCC timing and compile behavior (not run); community-mirror availability (not fetched)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - every version read from the local machine or the official index
- Architecture/seam constraints: HIGH - derived from reading all profile sites and pinned tests
- Encodings: HIGH - three-way agreement (composer, Table A-1, llvm-mc); known exception (`mftb` word) documented
- Pre-probe counts: MEDIUM - unpinned compiler, a draft source
- Pitfalls: HIGH for the repo/tool traps (reproduced), MEDIUM for Linux

**Research date:** 2026-11-23
**Valid until:** 2026-12-23 for repo facts (changes with any edit of the listed files); the Zig pin and download availability should be rechecked on the day SEAM-03 executes.

**Harness note for the orchestrator:** WebFetch saved copies of the sidecar and the MPC750UM PDF under
`~/.claude/projects/-<project-dir>/<session>/tool-results/`, outside the repo, and a PEM PDF was fetched with `curl` into an isolated scratch directory. Nothing was written into the repository except this file; no package, toolchain or archive was installed or extracted.
