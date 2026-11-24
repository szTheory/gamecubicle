# Phase 13: Seams, benchmark and measured forms - Pattern Map

**Mapped:** 2026-11-23
**Files analyzed:** 15 new/modified files (plus 2 docs edits and 1 generated-admission diff)
**Analogs found:** 13 exact/role-match, 2 partial, 3 sub-mechanisms with no analog (network fetch, Ed25519 verify, host clock) / 18 total
**Stack note:** C17 core with Python 3 stdlib tooling and CTest. There is no frontend, no HTTP service and no auth layer. "Auth/guard" below means the equivalent boundary: profile gating, bounds checks before pointer formation, fail-closed validators.
**Tracked-source gate:** every analog path below was confirmed with `git ls-files` (19/19 tracked in one batch check, plus `consumer/main.c`, `tools/package_check.py`, `tests/homebrew_api.c`). No `.gsd/capabilities` mirror paths exist in this repo; none are named.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `src/machine.c` (seam refactor: accessors + family predicate) | core library / interpreter | request-response (bounded step loop) | `src/machine.c` itself (cases 32/36/37, `mapped`, profile sites) | exact (self-refactor) |
| `src/machine.c` (new probed forms in `step()`) | core library / interpreter | request-response | `src/machine.c` cases 21, 31/lwzx, 10, 37, 16 | exact |
| `tests/forms_api.c` (new CTest executable) | test | request-response, state-integrity | `tests/surface_api.c` (+ `tests/native_api.c` main/controls) | exact |
| `tools/bench_advance.c` | host dev tool (C) | batch (timed `gc_advance`) | `consumer/main.c` (`read_fixture`) + `tests/surface_api.c` `baseline` | partial (no host-clock analog) |
| `tools/bench.py` | host dev tool (Python) | batch (build two trees, run, table) | `tools/package_check.py` (`command`, `clean_environment`, tempdir) + `tools/check.py` `run_process` | role-match |
| `tools/producer.py` | host dev tool (Python) | file-I/O + network + crypto verify | `tools/build_surface.py` `rebuild()` + helpers | partial (no fetch/Ed25519 analog) |
| `tools/probe_vi.py` | host dev tool (Python) | transform (ELF -> report), offline check + isolated replay | `tools/build_surface.py` (`elf_inventory`, `validate`, `main`, `rebuild`) | exact |
| `fixtures/vi-probe/vi_guest.c`, `start.s`, `link.ld` | fixture source (UNADMITTED) | file-I/O | `fixtures/surface/surface.c`, `start.s`, `link.ld` | exact |
| `fixtures/vi-probe/probe.elf`, `probe-report.json` | generated product + record | file-I/O | `fixtures/surface/fixture.elf`, `fixtures/surface/admission.json` (`product.inventory`) | role-match |
| `CMakeLists.txt` (forms_api enrollment) | config | build | `CMakeLists.txt:86-92` (`surface_api`) and `:129-136` (sanitizer lists) | exact |
| `tools/check.py` (enrollment, one batched edit) + `fixtures/original-sum.json` (`--admit`) | config / orchestrator | batch validation | `tools/check.py` enrollment of `surface_api`/`allocation_api` | exact |
| `docs/homebrew-profile.md` ("Measured homebrew integer forms") | docs | n/a | same section, `docs/homebrew-profile.md:32-47` | exact |
| `docs/qualification.md` (local benchmark note) | docs | n/a | `docs/qualification.md:177-207` ("Local cost and CI") | exact |
| `13-GATE-DECISION.md` (and optional `13-BENCHMARK.md`) | planning doc | n/a | none structural; closest `*-REVIEW-DISPOSITION.md` (frontmatter + table) | partial |

## Pattern Assignments

### `src/machine.c` - seam refactor (core library, request-response)

**Analog:** the file's own current structure. The refactor must change structure only; every observable result is pinned by `tests/native_api.c:187-214`, `tests/homebrew_api.c:183-205`, `tests/surface_api.c:291-373`, `tests/allocation_api.c`.

**Bounds-check and byte-compose primitives to keep as the accessor core** (`src/machine.c:52-64`):
```c
/* Check offsets before any pointer formation. The mapped window never wraps. */
static int mapped(const gc_machine *m,uint32_t address, size_t size) {
    return address >= m->ram_base && address - m->ram_base <= m->ram_size &&
           size <= (size_t)(m->ram_size - (address - m->ram_base));
}
static uint32_t read_word(const uint8_t *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | (uint32_t)p[3];
}
static void write_word(uint8_t *p, uint32_t value) {
    p[0] = (uint8_t)(value >> 24); p[1] = (uint8_t)(value >> 16);
    p[2] = (uint8_t)(value >> 8); p[3] = (uint8_t)value;
}
```
Add `mem_read32/mem_write32` (and the 8/16 variants in the same commit as their first caller; `-Wunused-function` is an error under `-Wall -Wextra -Wpedantic -Werror`, `CMakeLists.txt:27`). Fast path = the existing alignment + `mapped()` test; anything else tail-calls a `GC_NOINLINE` slow path that today returns the same refusal. Use the compile-checked skeleton in `13-RESEARCH.md` "Pattern 1" verbatim for `GC_NOINLINE`, `homebrew_family`, `mem_read32_slow`, `mem_read32`.

**Call sites that become accessor callers** - word load/store case (`src/machine.c:226-237`) and the indexed load (`src/machine.c:195-204`). Order that MUST survive: invalid-form refusal, then EA, then bounds/alignment, then transfer, then EA-update to `rA`:
```c
    case 32:
    case 36:
    case 37: {
        if (op==37 && (m->profile!=GC_PROFILE_HOMEBREW || !ra)) return GC_UNSUPPORTED;
        uint32_t address = base + signed_immediate(word);
        if ((address & 3u) || !mapped(m,address, 4)) return GC_MEMORY_FAULT;
        uint8_t *p = m->ram + (address - m->ram_base);
        if (op == 32) r->gpr[rt] = read_word(p);
        else write_word(p, r->gpr[rt]);
        if (op==37) r->gpr[ra]=address;
        break;
    }
```
```c
    case 31:
        if (m->profile==GC_PROFILE_HOMEBREW && (word & UINT32_C(0x7ff))==(23u << 1)) {
            if (word & 1u) return GC_UNSUPPORTED;
            const uint32_t address=(ra ? r->gpr[ra] : 0u) + r->gpr[rb];
            if ((address & 3u) || !mapped(m,address,4)) return GC_MEMORY_FAULT;
            uint8_t *p=m->ram+(address-m->ram_base);
            const uint32_t value=read_word(p);
            r->gpr[rt]=value;
            break;
        }
```

**Must NOT be routed through data accessors** (keep direct):
- Instruction fetch in `gc_advance` (`src/machine.c:296-298`), reported as `GC_FETCH_FAULT`:
```c
        uint32_t pc = m->registers.pc;
        if ((pc & 3u) || !mapped(m,pc, 4)) { m->terminal = GC_FETCH_FAULT; break; }
        uint32_t word = read_word(m->ram + (pc - m->ram_base));
```
- The inspector `gc_read_memory` (`src/machine.c:325-329`): header promises "copy state without executing guest reads or side effects" (`include/gamecubicle/gamecubicle.h:113-114`):
```c
gc_status gc_read_memory(const gc_machine *m, uint32_t address, void *out, size_t size) {
    if (!m || (size && !out) || !mapped(m,address, size)) return GC_INVALID_ARGUMENT;
    if (size) memcpy(out, m->ram + (address - m->ram_base), size);
    return GC_OK;
}
```

**Fault bookkeeping the refactor must keep** (`src/machine.c:299-303`): non-success `step()` result sets `m->terminal = result; m->fault_instruction = word; break;` and only successes are counted.

**Profile-family predicate sites** (line numbers at HEAD; 13 comparisons to replace, all `GC_PROFILE_HOMEBREW`):
- `gc_destroy` `:101`: `if (m->profile==GC_PROFILE_HOMEBREW) { gc_owned_free(m->ram); gc_owned_free(m->plan.payload); }`
- `gc_load_homebrew` `:141`: `if (m->profile!=GC_PROFILE_HOMEBREW) return GC_UNSUPPORTED_CONTENT;`
- `gc_query_capabilities` `:157`: `if (m->profile==GC_PROFILE_HOMEBREW) *out |= GC_CAP_DOL_LOAD | GC_CAP_ELF_LOAD;`
- `step()` `:181, 196, 209, 213, 217, 223, 229, 248, 257, 265`
- LEAVE as is: constructor assignment `:135` (`m->profile=GC_PROFILE_HOMEBREW;`), and the synthetic-specific sites `gc_reset :75,82`, `gc_load :106`, `gc_query_profile :151` (name selection), `gc_advance :295,304`.
- Structural check after the edit: `test "$(grep -c GC_PROFILE_HOMEBREW src/machine.c)" = 1` (VALIDATION map). Compute `homebrew_family(m)` once at the top of `step()` (`src/machine.c:169-175` is where `op/rt/ra/rb/base/next` are hoisted today; add the predicate there).
- Note `:257` is the negated form: `((word & 1u) && m->profile!=GC_PROFILE_HOMEBREW)` becomes `((word & 1u) && !homebrew_family(m))`.

**Private allocation build compiles this file a second time** (`CMakeLists.txt:103-105`, `gamecubicle_alloc_test` with `GC_TEST_ALLOCATIONS=1`; hooks at `src/machine.c:5-35`). Do not add any allocation; the index cap `if (index>16) return 0;` (`src/machine.c:10`) and the baselines in `tests/allocation_api.c` (3, 6, 7) stay untouched.

**Validation/equivalence (no new test file for the seam):** existing suite is the oracle; seam commit touches only `src/machine.c` (`git diff --stat` check); throwaway differential harness and mutation probes live in the scratch dir, not the repo (RESEARCH "Differential equivalence harness").

---

### `src/machine.c` - new probed forms in `step()` (core library, request-response)

**Analog:** existing `step()` cases; each new form copies the closest case's *decode -> refuse -> access -> commit* order. Implement only forms `probe-report.json` shows are emitted, and only after `13-GATE-DECISION.md` exists.

**X-form with exact-mask refusal (reserved/Rc/OE all in the mask), homebrew-only** - copy the SPR-move masking idiom (`src/machine.c:208-220`):
```c
        /* Exact SPR8 moves; reserved/Rc bits are part of the mask. */
        if (m->profile==GC_PROFILE_HOMEBREW &&
            (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0802a6)) {
            r->gpr[rt]=m->lr; break;
        }
```
and the XO test on the low 11 bits (`0x7ff` covers Rc bit 0 and the 10-bit XO field including the OE position) from `add` (`src/machine.c:205-207`) and `lwzx` (above). For 9-bit-XO XO-form words (`subf` 40, `neg` 104, `mullw` 235) `(word & 0x7ff)==(xo<<1)` already forces OE=0/Rc=0; refused variants fall through to the `return GC_UNSUPPORTED;` at `:221`. Reserved register fields (`rB` of `neg/extsb/extsh/cntlzw`, bits 6-10 of `sync/eieio`) need an explicit mask like `0xfc1fffff`.

**Dest/source field swap** (RESEARCH Pitfall 6): arithmetic XO-form writes `rD` (bits 6-10 = `rt` variable); logical forms write `rA` and read `rS`, exactly like `ori` at `src/machine.c:179`:
```c
    case 24: r->gpr[ra] = r->gpr[rt] | (word & UINT32_C(0xffff)); break;
```
Sample sources before assigning destinations so `rA==rS`, `rA==rB`, `rD==rA==rB` aliasing is safe (the `rlwinm` case does this: `const uint32_t source=r->gpr[rt]; ... r->gpr[ra]=rotated & mask;`, `src/machine.c:185-192`).

**D-form byte/halfword/word loads and stores** - copy case 32/36/37 above. New opcodes: loads 34/35(u)/40/41(u)/42/43(u), stores 38/39(u)/44/45(u). Rules:
- Halfword alignment `(address & 1u)` mirrors the existing `& 3u` word rule (project policy, RESEARCH A2); bytes need no alignment test.
- Update forms refuse BEFORE EA/access: stores invalid when `rA==0`; loads invalid when `rA==0` or `rA==rD`. Existing `stwu` shape: `if (op==37 && (m->profile!=GC_PROFILE_HOMEBREW || !ra)) return GC_UNSUPPORTED;` (`src/machine.c:229`).
- `rA=0` base is literal zero, never `r0`: `const uint32_t base = ra ? r->gpr[ra] : 0;` (`src/machine.c:174`).
- Sign extension via the existing helper `signed_immediate(word)` (`src/machine.c:65-68`) for displacements; `lha*` sign-extends the loaded halfword.

**Compare / record forms** - `cmpi` (`src/machine.c:238-246`) and `cmpli` (`:247-255`) are the shape for `cmp/cmpl` (X-form, XO 0/32) and `andi.`: refuse nonzero crfD/L via `word & UINT32_C(0x03e00000)`, rewrite only the CR0 nibble, preserve the other CR fields, SO stays 0 (no XER):
```c
    case 10: {
        if (m->profile!=GC_PROFILE_HOMEBREW || (word & UINT32_C(0x03e00000)))
            return GC_UNSUPPORTED;
        const uint32_t a=r->gpr[ra];
        const uint32_t b=word & UINT32_C(0xffff);
        const uint32_t condition=a < b ? 8u : (a > b ? 4u : 2u);
        r->cr=(r->cr & UINT32_C(0x0fffffff)) | (condition << 28);
        break;
    }
```
`andi.`/`andis.` always record: set CR0 LT/GT/EQ from the signed result, SO=0.

**Barriers (`sync`/`eieio`/`isync`/`dcbf`)**: no-op retirement; copy `case 19` exact-word shape (`src/machine.c:222-225`, `word!=UINT32_C(0x4e800020)`) for exact-word matching of `sync 0x7C0004AC`, `eieio 0x7C0006AC`, `isync 0x4C00012C`. Reserved bits nonzero => `GC_UNSUPPORTED`. (`dcbf` EA-validation policy is RESEARCH A4: needs a recorded decision.)

**Time-base reads** (`mfspr 268/269`, `mftb`): record words and author vectors only; implement in Phase 14 with the model clock (RESEARCH Open Question 1). Keep refused on the flat profile.

**XER[CA] invisible state** (only if the probe shows `subfc/adde/addze/sraw/srawi/subfic/addic`): add an internal field to `struct gc_machine` (`src/machine.c:37-50`), cleared in `gc_reset` (`:81-87` is where `lr/ctr/fault_instruction` are zeroed); do not touch `gc_registers` (pinned at 136 bytes by `tests/compiled_api.c:106`, `tests/surface_api.c:228`).

**Error handling:** only return statuses `GC_UNSUPPORTED` / `GC_MEMORY_FAULT` from `step()`; `gc_advance` records `fault_instruction` and leaves PC/GPR/CR/LR/CTR/RAM unchanged because commit happens only at the end (`r->pc = next; return GC_BUDGET_EXHAUSTED;`, `src/machine.c:287-288`). A new form must never write a destination before its last refusal check.

---

### `tests/forms_api.c` (test, request-response + state integrity)

**Analog:** `tests/surface_api.c` (program builders, vectors, refusals, full-state helpers, controls in `main`) with `tests/native_api.c` for the printed-inventory `main` and the `--wrong-result` control. No generated header is required, so enroll it like `native_api` without the `GUEST_DIR` header.

**Includes / macros** (`tests/surface_api.c:1-15`):
```c
#include "gamecubicle/gamecubicle.h"
#include "surface_fixture.h"   /* NOT needed here: forms_api uses literal words only */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
static unsigned checks;
static const char *active = "surface_baseline";
```

**Homebrew-from-words builders** (copy `program` and `program_with_data`, `tests/surface_api.c:69-88`; synthetic RAM is only 4 KiB at `0x10000`, so edge vectors at `0x817FFFFF`/`0x81800000` need the flat profile):
```c
static int program(const uint32_t *words,size_t count,int synthetic,gc_machine **out) {
    uint8_t bytes[512]={0};
    if (count==0 || count>64) return 0;
    for (size_t i=0;i<count;++i) put(bytes+256+4*i,words[i]);
    if (synthetic) return gc_create(bytes+256,count*4,out)==GC_OK;
    put(bytes,256); put(bytes+0x48,ENTRY); put(bytes+0x90,(uint32_t)count*4);
    put(bytes+0xe0,ENTRY);
    return gc_create_homebrew(GC_CONTENT_DOL,bytes,256+count*4,out)==GC_OK;
}
static int program_with_data(const uint32_t *words,size_t count,uint32_t address,
                             uint32_t value,gc_machine **out) {
    uint8_t bytes[388]={0};
    if (count==0 || count>32) return 0;
    put(bytes+0,256); put(bytes+0x48,ENTRY); put(bytes+0x90,(uint32_t)count*4);
    put(bytes+0x1c,384); put(bytes+0x64,address); put(bytes+0xac,4);
    put(bytes+0xe0,ENTRY);
    for (size_t i=0;i<count;++i) put(bytes+256+4*i,words[i]);
    put(bytes+384,value);
    return gc_create_homebrew(GC_CONTENT_DOL,bytes,sizeof(bytes),out)==GC_OK;
}
```
(`program_with_data` seeds ONE data word via the DOL data section; for byte/halfword neighbour-untouched vectors seed a word with distinguishable bytes and read back with `gc_read_memory`, `read_guest_word` at `tests/surface_api.c:20-25`.)

**Vector-per-form pattern with address edges** (`tests/surface_api.c:291-333`, `surface_lwzx_edges`): first word, last word (`GC_HOMEBREW_RAM_BASE+GC_HOMEBREW_RAM_SIZE-4u`), `rA=0` base, `rA==rB`, `rt==ra`, `rt==rb`. Copy that structure per new form; compute expected values from the ISA (RESEARCH "Independent semantic vectors" table), never from emulator output:
```c
    const uint32_t last_word[]={0x3c60817f,0x6063fffc,0x7c80182e};
    CHECK(program_with_data(last_word,3,GC_HOMEBREW_RAM_BASE+GC_HOMEBREW_RAM_SIZE-4u,
                            UINT32_C(0x89abcdef),&machine));
    CHECK(gc_advance(machine,3,&progress)==GC_OK && progress.retired==3);
    CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.gpr[4]==UINT32_C(0x89abcdef));
    gc_destroy(machine);
```
Fields-composed words are also precedent (shows independence from emulator bytes), `tests/surface_api.c:180-181`:
```c
    const uint32_t rotate[]={0x3c608000,0x60630001,
        (21u<<26)|(3u<<21)|(4u<<16)|(31u<<6)|(0u<<1)};
```

**Refusal variant with full-state integrity** (`tests/surface_api.c:335-356` `refuse_unsupported_atomic` + `:264-274`, `:459-501` `struct full_state`/`capture_full`/`same_full`/`release_full`): run the refusal-variant generator (Rc, OE, reserved bits, `rA=0` update, `rA=rD` load-update, crfD!=0, L=1) through this shape; assert `retired==0`, `stop==GC_UNSUPPORTED`, `pc` unchanged, `instruction==bad`, `same_full(...)==0`, and sticky on a second `gc_advance(machine,5,...)`:
```c
    CHECK(capture_full(machine,&before)==0);
    CHECK(gc_advance(machine,1,&progress)==GC_OK && progress.retired==0 &&
          progress.stop==GC_UNSUPPORTED && progress.pc==ENTRY+32 && progress.instruction==bad);
    CHECK(same_full(machine,&before)==0);
    CHECK(gc_advance(machine,5,&progress)==GC_OK && progress.retired==0 &&
          progress.stop==GC_UNSUPPORTED && progress.pc==ENTRY+32 && progress.instruction==bad);
    CHECK(same_full(machine,&before)==0);
    release_full(&before); gc_destroy(machine);
```
Memory-fault flavor (bad EA, misaligned halfword, `0x81800000`, `0x7FFFFFFF`, wrap `0xFFFFFFFF+1`) copies `refuse_lwzx_address` (`tests/surface_api.c:358-373`) with `progress.stop==GC_MEMORY_FAULT`. Synthetic-profile cases use `native_api` style (`tests/native_api.c:178-185`).

**Synthetic profile must keep refusing every new form** - copy `profile_compatibility` loop (`tests/surface_api.c:237-248`):
```c
    const uint32_t forms[]={0x5464003e,0x7c83002e,0x7ca903a6,0x421ffffc,0x28030001};
    for (size_t i=0;i<sizeof(forms)/sizeof(forms[0]);++i) {
        ...
        CHECK(program(forms+i,1,1,&machine));
        CHECK(gc_query_profile(machine,&profile)==GC_OK && profile.id==GC_PROFILE_SYNTHETIC && ...);
        gc_progress progress; CHECK(gc_advance(machine,1,&progress)==GC_OK && progress.retired==0 &&
              progress.stop==GC_UNSUPPORTED && progress.instruction==forms[i]);
        CHECK(gc_read_registers(machine,&registers)==GC_OK && registers.pc==GC_RAM_BASE);
        gc_destroy(machine);
    }
```
Also keep the existing pinned refusals refused: `0x48000003,0x4e800021,0x4e800420,0x7c0802a7,0x7c0a03a6,0x7c0803a7,0x7c0903a7,0x9420fff0` (`tests/compiled_api.c:88`) and `0x7C841A15,0x7C841E14,0x2C830000,0x2C230000,0x2C430000,0x48000002,0x48000001,0x40000000,0x40820001` (`tests/native_api.c:178-179`). The research scan found no pinned word in the new primary-opcode set (34,35,38-47,28,29,26,27).

**Printed inventory + wrong-result control (`main`)** - copy `tests/native_api.c:337-376` shape (strict JSON `{"ndebug":..,"cases":[{"name","checks","status"}]}`, `if (rc || !checks) failed = 1;`, `--wrong-result` returns 42 with a fixed stderr marker):
```c
static int wrong_result(void) {
    gc_machine *m = NULL; gc_progress p; gc_registers r;
    active = "wrong_result";
    ...
    ++checks;
    if (r.gpr[4] != 16) {
        fputs("EXPECTED_WRONG_RESULT observed=15 expected=16\n", stderr);
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}
...
    if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return wrong_result();
    if (argc != 1) return 2;
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
```
Use a distinct marker string (e.g. `EXPECTED_FORMS_WRONG_RESULT observed=... expected=...`) because `check.validate_wrong_result` hard-codes the native marker. Case names must be exactly the `FORMS_REQUIRED` set added to `tools/check.py`.

**Error handling:** failure = `CHECK` prints `file:line active: expr` and `return 1`; no `abort`, no exceptions. **Validation:** all words are hand-written literals or field-composed; `llvm-mc` cross-check is done by the author, not by the test.

---

### `tools/bench_advance.c` (host dev tool, batch)

**Analog:** `consumer/main.c:43-55` (bounded fixture reader) + `tests/surface_api.c:110-118` (`baseline`: create from ELF, advance, check 1629 retirements and `IDLE`). There is NO analog for host timing (no `clock_gettime`/`timespec` anywhere in tracked source, confirmed by `git grep`).

**Cap-plus-one reader to copy** (`consumer/main.c:43-55`):
```c
static const char *read_fixture(const char *path,uint8_t *bytes,size_t cap,size_t *size) {
    FILE *file=fopen(path,"rb");
    if (!file) return "open";
    size_t count=fread(bytes,1,cap+1,file);
    int failed=ferror(file), ended=feof(file), closed=fclose(file);
    if (failed || closed) return "read";
    if (!count || count>cap) return "size";
    if (!ended) return "read";
    *size=count; return NULL;
}
```
Cap for the surface ELF is 1080 bytes (exact; `tools/build_surface.py:154` `len(data) == 1080`). Pass the fixture path as argv (do not embed or `#include` a generated header).

**Workload shape to copy** (`tests/surface_api.c:110-118` for workload 1; literal-word loop from `tests/native_api.c:189-190,198` for workload 2):
```c
    CHECK(gc_create_homebrew(GC_CONTENT_ELF,surface_fixture,sizeof(surface_fixture),&machine)==GC_OK);
    CHECK(run_exact(machine,4096,&total,&progress,&complete));
    CHECK(complete && total==1629u);
    CHECK(read_guest_word(machine,MAILBOX)==1u && progress.pc==IDLE);
```
Drift guard in the tool (exit nonzero only for harness failure, never for slowdown): `retired == 1629` and `pc == 0x8000310c`. Time ONLY `gc_advance`; `gc_reset` untimed (24 MiB `memset`, `src/machine.c:74`). Workload 2 words `0x3CA00001 0x60A50800 0x90650000 0x80850000 0x4BFFFFF8` on the synthetic profile (`gc_create` per `tests/native_api.c:46-56` `from_words`), `gc_advance(m, GC_MAX_BUDGET)` x200 per window.

**Clock rule (no analog; follow RESEARCH Pitfall 2):** `#if defined(__APPLE__)` use `CLOCK_MONOTONIC_RAW` and do not define `_POSIX_C_SOURCE`; else `#define _POSIX_C_SOURCE 200809L` before includes and `CLOCK_MONOTONIC`; last resort `timespec_get(TIME_UTC)` with a stderr warning. Tool is compiled with the same strict flags (`-std=c17 -Wall -Wextra -Wpedantic -Werror`).

---

### `tools/bench.py` (host dev tool, batch)

**Analog:** `tools/package_check.py:49-70` (`command`/`run`/`clean_environment`) and `tools/check.py:312-340` (`run_process` with kill-on-timeout, `run` raising `ValueError`).

**Subprocess + scrubbed-env idiom** (`tools/package_check.py:49-70`):
```python
def command(args, env, separate_stderr=False):
    return subprocess.run([str(x) for x in args], text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE if separate_stderr else subprocess.STDOUT, env=env, timeout=60)


def run(args, env):
    result = command(args, env)
    if result.returncode: raise ValueError("package command failed:\n" + result.stdout)
    return result.stdout
...
def clean_environment():
    env = dict(os.environ)
    for name in ("CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH", "CMAKE_PREFIX_PATH",
                 "GameCubicle_DIR", "GameCubicle_ROOT", "CMAKE_TOOLCHAIN_FILE", "CMAKE_GENERATOR"):
        env.pop(name, None)
```
**Entry/exit shape** (`tools/package_check.py` tail): `argparse` with `--build-dir`-style flags, try/except over `(ValueError, OSError, subprocess.TimeoutExpired, ...)`, print `BENCH_FAIL: <reason>` to stderr and `raise SystemExit(1)`.

**Build flags to reproduce for each tree** (identical across A/B; equals Release flags in `build/CMakeCache.txt`): `cc -std=c17 -O3 -DNDEBUG -Wall -Wextra -Wpedantic -Werror -I<tree>/include <tree>/src/*.c <repo>/tools/bench_advance.c -o <tmp>/bench-N`. Baseline tree: `git archive <sha> | tar -x -C <empty temp dir>` (not a worktree). Temp dirs outside the repo (`tempfile.TemporaryDirectory`, as `tools/build_surface.py:385`). Do NOT add the tool to `CMakeLists.txt` (its rows land in `compile_commands.json`, which `tools/check.py:755-762` requires to be all `-std=c17` and sanitizer-instrumented) and do NOT add it to `producer_evidence` sources.

---

### `tools/producer.py` (host dev tool, file-I/O + network + crypto verify)

**Analog:** `tools/build_surface.py` for constants, helpers and the archive-to-compiler path. Import it read-only; never edit it (its SHA-256 is bound by `fixtures/surface/admission.json`, `tool_script_sha256`, `tools/build_surface.py:273`).

**Pins to import, not re-type** (`tools/build_surface.py:23-25, 83-93`):
```python
ARCHIVE_SHA = '75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d'
COMPILER_SHA = 'bb6397b497438ce9e9d0d668fbfb42e777082f2b0af87ab06dec5ec928e19df5'
...
TOOLCHAIN = {
    'release': '0.17.1',
    'frontend': 'clang version 22.1.8',
    'host': 'aarch64-macos',
    'archive_url': 'https://ziglang.org/download/0.17.1/zig-aarch64-macos-0.17.1.tar.xz',
    'archive_size': 54001240,
    'archive_sha256': ARCHIVE_SHA,
    'compiler_sha256': COMPILER_SHA,
    'authentication': RIGHTS['producer_authentication'],
    'key': 'RWSGOq2NVecA2UPNdBUZykf1CCb147pkmdtYxgb3Ti+JO/wCYvhbAb/U',
}
```
**Helpers to reuse via `import build_surface as b`** (`tools/build_surface.py:109-150`): `sha`, `require`, `strict` (duplicate-key + non-finite rejection), `equal`, bounded `read(path, limit)`.

**Safe extract + compiler identity + isolated caches to mirror** (`tools/build_surface.py:385-411`):
```python
    with tempfile.TemporaryDirectory(prefix='gamecubicle-surface-producer-') as name:
        work = Path(name)
        tool = work / 'tool'
        tool.mkdir()
        with tarfile.open(archive, 'r:xz') as source:
            members = source.getmembers()
            require(len(members) <= 25000 and
                    sum(member.size for member in members) <= 600 * 1024 * 1024,
                    'surface archive resource limit')
            for member in members:
                path = Path(member.name)
                require(not path.is_absolute() and '..' not in path.parts and
                        (member.isfile() or member.isdir()), 'surface unsafe archive member')
            source.extractall(tool, members=members, filter='data')
        zig = tool / 'zig-aarch64-macos-0.17.1/zig'
        require(sha(read(zig, 400 * 1024 * 1024)) == COMPILER_SHA,
                'surface compiler identity')
        env = {key: value for key, value in os.environ.items() if key not in (
            'CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH', 'CFLAGS',
            'LDFLAGS', 'SDKROOT', 'MACOSX_DEPLOYMENT_TARGET')}
        env.update(ZIG_GLOBAL_CACHE_DIR=str(work / 'global'),
                   ZIG_LOCAL_CACHE_DIR=str(work / 'local'))
        require(run([zig, 'version'], work, env).strip() == '0.17.1',
                'surface compiler version')
```
**Deviation required (TOCTOU, RESEARCH Pitfall 12):** `rebuild` hashes the file at `:383` then reopens it at `:389`. In `producer.py` read the archive once (`archive_size + 1` cap) into memory, verify those bytes, extract with `tarfile.open(fileobj=io.BytesIO(data), mode='r:xz')`.

**Bounded subprocess runner to copy** (`tools/build_surface.py:368-376`; 30 s timeout, 64 KiB output cap):
```python
def run(argv, cwd, env):
    with tempfile.TemporaryFile() as output:
        result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env,
                                stdout=output, stderr=subprocess.STDOUT, timeout=30)
        output.seek(0)
        text = output.read(65537)
    require(len(text) <= 65536, 'surface producer excessive output')
    require(result.returncode == 0, 'surface producer failed: ' + text.decode(errors='replace'))
    return text.decode(errors='replace')
```
**Entry/exit shape** (`tools/build_surface.py:467-473`): `main()` wrapped with `except (ValueError, OSError, subprocess.TimeoutExpired, tarfile.TarError, struct.error, json.JSONDecodeError)`, prefix `PRODUCER_FAIL: `, exit 1.

**Negative controls (offline, throwaway key)** copy the harness of `tests/compiled_controls.py:40-110` / `tests/surface_controls.py`: copy the tool into a temp tree, mutate one input at a time, assert `returncode == 1`, a specific marker in stderr, empty stdout, no receipt left, and inputs unmodified (`refused(marker)` at `tests/compiled_controls.py:49-54`):
```python
        def refused(marker,mode='--check',extra=()):
            receipt.write_text('{"status":"passed"}')
            before=(fixture/'admission.json').read_bytes()
            p=invoke(mode,extra)
            require(p.returncode==1 and marker in p.stderr and not p.stdout and not receipt.exists(),'compiled refusal reason/receipt: '+marker+' '+p.stderr)
            require((fixture/'admission.json').read_bytes()==before,'compiled refusal mutated admission')
```
`producer.py --self-test` (VALIDATION sampling) should run the same style in-process, not through CTest or `check.py`.

**No analog (see No Analog Found):** HTTPS fetch with exact-URL/size cap/`*.partial` rename, minisign parsing and OpenSSL `pkeyutl` Ed25519 verification. Use `13-RESEARCH.md` "Minisign verification without the CLI" verbatim as the source of truth. Destination directory must be new/empty and `realpath` outside `ROOT` (`ROOT = Path(__file__).resolve().parents[1]` per `tools/build_surface.py:21`); neutral `?source=` query value, no project/user names.

---

### `tools/probe_vi.py` (host dev tool, transform; offline `--check` + isolated `--rebuild`)

**Analog:** `tools/build_surface.py` end to end (this is its structural twin; best match in the repo).

**Pure ELF decode with fail-closed classification** (`tools/build_surface.py:153-260`): header unpack `'>HHIIIIIHHHHHH'`, program headers `'>8I'`, section headers `'>10I'`, symbols `'>IIIBBH'`, and the per-word classifier raising on anything unexpected:
```python
    words = list(struct.unpack_from('>55I', data, 180))
    form_counts = {}
    for word in words:
        op = word >> 26
        if op == 14:
            name = 'addi'
        ...
        elif op == 31:
            xo = (word >> 1) & 1023
            require(xo in (23, 467), 'surface indexed-load/CTR move form')
            name = 'lwzx' if xo == 23 else 'mtctr'
        ...
        else:
            raise ValueError('surface unexpected emitted opcode %d' % op)
        form_counts[name] = form_counts.get(name, 0) + 1
```
Difference to apply: the probe must NOT raise on a new form (that is its job); use a `(primary opcode, XO) -> mnemonic` table, emit `UNKNOWN(op,xo)` for anything absent, and count FPU opcodes (4, 48-55, 59, 63) and undefined symbols as separate hard-zero fields. Record raw words for any time-base read (XO 339 vs 371, RESEARCH Pitfall 4). Mirror the ELF loader rule `if (align>1 && ((align & (align-1)) || ((address ^ file_offset) & (align-1)))) return GC_MALFORMED_CONTENT;` (`src/elf.c:27`) per `PT_LOAD` and record `loader_compatible`.

**Argv derivation so flags cannot drift** (`tools/build_surface.py:27-32`):
```python
FLAGS = ('cc -target powerpc-freestanding -mcpu=750 -mno-altivec -O2 -g0 '
         '-ffreestanding -fno-builtin -fno-stack-protector -fno-unwind-tables '
         '-fno-asynchronous-unwind-tables -fno-pic -fno-pie -fomit-frame-pointer '
         '-fno-lto -fno-optimize-sibling-calls -nostdlib -Wl,-T,link.ld '
         '-Wl,--build-id=none -Wl,--no-undefined -Wl,-z,max-page-size=4 '
         '-o surface.elf start.s surface.c').split()
```
In the probe: `assert build_surface.FLAGS[-4:] == ['-o','surface.elf','start.s','surface.c']` then `argv = build_surface.FLAGS[:-4] + ['-o','probe.elf','start.s','vi_guest.c']`. `-Wl,--no-undefined` turns a compiler-runtime helper into a link failure (that is how helper calls are detected); also run a `-c` object pass to list undefined symbols for the report.

**Modes and receipts** (`tools/build_surface.py:420-464`): mutually exclusive `--check` / `--rebuild` (+ `--archive`), `--build-dir`, receipt JSON written under the build dir (never under the repo), stdout line `PROBE_PROOF_PASS {json}`, `guest_producer_invocations: 0` for offline. `--check` must recompute the report from the committed `probe.elf` and compare to `probe-report.json`, and write nothing under the repo. Replay compiles in a `tempfile.TemporaryDirectory`, compares product bytes, never re-admits (`tools/build_surface.py:412-414`).

**sys.path caution:** put `sys.path.insert(0, str(Path(__file__).resolve().parent))` before `import build_surface` (`tools/check.py:23` does exactly this; LESSONS record that an importlib-by-path load loses the sibling import path). `tests/harness_controls.py:12-14` loads `check.py` through `importlib`, which works only because `check.py` inserts its own path; any new module that imports siblings must do the same.

**Report content hygiene:** no local paths, temp dirs or session paths in `probe-report.json` (AGENTS.md: public artifacts self-contained). Include digests of `vi_guest.c`/`start.s`/`link.ld`/`probe.elf`, mnemonic counts, helper list, FPU count, barrier presence, MMIO width forms, raw TB words, `loader_compatible`, and the tool/toolchain identity (`TOOLCHAIN` release, archive SHA).

---

### `fixtures/vi-probe/vi_guest.c`, `start.s`, `link.ld` (UNADMITTED draft source, file-I/O)

**Analog:** `fixtures/surface/surface.c`, `start.s`, `link.ld` (same pinned recipe). No `admission.json`, `oracle.json` or `recipe.json` here: admission is Phase 15 (CONTEXT: "unadmitted probe input"). Do not add these paths to `tools/check.py` `producer_evidence` sources, `CMakeLists.txt` `DEPENDS`, or `package_stale_control` probes.

**Startup to copy with `bl probe_main`** (`fixtures/surface/start.s:1-10`):
```asm
.section .text.start,"ax",@progbits
.globl _start
.type _start,@function
_start:
    lis 1, 0x8001
    ori 1, 1, 0
    bl compiled_main
idle:
    b idle
.size _start, .-_start
```
**Linker script to copy** (`fixtures/surface/link.ld:1-32`): `OUTPUT_FORMAT("elf32-powerpc")`, `PT_LOAD` per section, `. = 0x80003100;` text, `KEEP(*(.text.start))`, NOLOAD output sections (`.surface`/`.mailbox` become `.xfb`/`.mailbox`), `__stack_reservation_start = 0x8000f000; __stack_top = 0x80010000;`, `/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }`, and `ASSERT(...)` size checks. Keep `.xfb` alignment compatible with the loader rule (RESEARCH Pitfall 15): prefer `aligned(4)` unless the probe records `loader_compatible: true` for a 32-byte aligned segment.

**C source conventions to copy** (`fixtures/surface/surface.c:1-27`): `#include <stdint.h>` only, `volatile uint32_t ... __attribute__((section(".input"), aligned(4)))`, fixed-literal palette words, completion mailbox `compiled_done = 1;`. The draft in `13-RESEARCH.md` "Draft VI guest source" is the starting text; source rules: no floating types, no 64-bit divide/modulo, no variable `<<` on 64-bit, no struct copies, two separate arrays instead of index scaling, literal palette words, volatile word loops, 32-bit TBL only. All VI offsets are labeled PLACEHOLDERS (Phase 14 owns the table).

---

### `fixtures/vi-probe/probe.elf`, `probe-report.json` (generated product + checked-in record)

**Analog:** product + inventory structure of `fixtures/surface/admission.json` (`product.inventory` keys at `tools/build_surface.py:249-260`: `entry, segments, sections, symbols, text_words, emitted_forms, undefined_symbols, dynamic_or_relocation_sections, linked_libraries, embedded_surface_bytes`). Reuse those key names where they apply; add `fpu_opcodes`, `barriers`, `mmio_forms`, `time_base_words`, `new_forms_vs_interpreter`, `loader_compatible`. `probe-report.json` must be regenerable byte-for-byte from `probe.elf` by `probe_vi.py --check`; its `sha256` is quoted in `13-GATE-DECISION.md`.

---

### `CMakeLists.txt` (config; batched with `tools/check.py`, one commit then `--admit`)

**Analog:** `surface_api` enrollment (`CMakeLists.txt:86-92`) minus the generated header:
```cmake
  add_executable(surface_api tests/surface_api.c "${GUEST_DIR}/surface_fixture.h")
  target_include_directories(surface_api PRIVATE "${GUEST_DIR}")
  target_link_libraries(surface_api PRIVATE GameCubicle::gamecubicle)
  set_target_properties(surface_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
  target_compile_options(surface_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME surface_api COMMAND surface_api)
  set_tests_properties(surface_api PROPERTIES TIMEOUT 45)
```
Resulting block: `add_executable(forms_api tests/forms_api.c)`, `target_link_libraries(forms_api PRIVATE GameCubicle::gamecubicle)`, same `set_target_properties`/`target_compile_options`, `add_test(NAME forms_api COMMAND forms_api)`, a `TIMEOUT` property. Three sanitizer edits inside `if(GAMECUBICLE_SANITIZERS)` (`CMakeLists.txt:125-137`): add `forms_api` to the `foreach(target gamecubicle native_api homebrew_api gamecubicle_alloc_test allocation_api compiled_api surface_api)` list (`:129`), and add `target_link_options(forms_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)` beside `:132-136`. Do NOT add any benchmark/probe/producer target.

---

### `tools/check.py` (orchestrator; one batched edit, then `python3 tools/check.py --admit`)

**Analog:** how `allocation_api`/`surface_api` are enrolled. Edit sites (line numbers at HEAD):
- `:28-29` `CTEST_REQUIRED`: add `"forms_api"` (the canonical inventory comparison is at `:766`, `:775`; `tools/package_check.py:86` consumes `check.CTEST_REQUIRED` automatically, no edit needed there).
- near `:55` add `FORMS_REQUIRED = {...}` beside `ALLOCATION_REQUIRED` (`:55`).
- `:759-760` sanitizer `link_files` tuple: add `"forms_api"`.
- `:786-787` canonical validation, copy the allocation lines:
```python
    allocation = strict_json(next(c for c in cases if c.get("name") == "allocation_api").findtext("system-out", ""))
    validate_report(allocation, ALLOCATION_REQUIRED); report_controls(allocation, ALLOCATION_REQUIRED)
```
  (`validate_report`/`report_controls` take a `required` set, `:343-395`; `keys` is `{"ndebug","cases"}` for any set other than `HOMEBREW_REQUIRED`, so a new set needs no change there.)
- `:801-818` wrong-result control: copy the compiled loop (`run_process([compiled_exe,flag],timeout=10,separate_stderr=True)` + `returncode!=42 or stdout or stderr.strip()!=marker`) for `forms_api --wrong-result` with its distinct marker.
- `:519-534` `producer_evidence` `sources`: add `"tests/forms_api.c"` (do not add `tools/producer.py`, `tools/probe_vi.py`, `tools/bench*.{c,py}`, `fixtures/vi-probe/*`); `:535-542` `artifacts`: add `"forms_api"`.
- optional hardening: `:556-572` `producer_evidence_controls` list (`("sources","tests/forms_api.c")`, `("artifacts","forms_api")`) and `:613-624` `package_stale_control` probes (`mutate_stale` else-branch already handles `.c` sources at `:656-657`; binary artifacts use the `elif target.name in ("surface_api","compiled_api")` branch at `:654`, so add `"forms_api"` there if a stale-artifact probe is added).
- optional receipt: `:838-848` add `"forms_cases": len(forms["cases"])` (nothing validates the receipt's key set; `git grep` shows only `check.py` writes it).

**Admission trap (RESEARCH Pitfall 1):** `fixtures/original-sum.json` records `"source_sha256": digest(Path(__file__).read_bytes())` (`tools/check.py:101,121-123`). After the single `check.py` edit, run `python3 tools/check.py --admit` and review the diff; with unchanged tool versions (python `3.14.4`, Apple clang `21.0.0`, cmake `4.4.3`, host `Darwin arm64` in `fixtures/original-sum.json:102-107`) the only changed field is `source_sha256`. Commit `check.py`, `CMakeLists.txt`, `tests/forms_api.c`, `fixtures/original-sum.json` together. Never edit `tools/build_surface.py`/`build_compiled.py` (admission digests at `tools/build_surface.py:273`).

**Docs headings:** `docs()` (`tools/check.py:159-177`) requires an exact heading inventory; any docs edit must keep every listed `## ` heading and may add new ones. `docs_controls()` (`:180-213`) mutates a subset of those headings.

---

### `docs/homebrew-profile.md` and `docs/qualification.md` (docs)

**Analog (homebrew):** the existing "Measured homebrew integer forms" section (`docs/homebrew-profile.md:32-47`): one paragraph naming each form with its Rc/RA/reserved-bit rules, "Unsupported encodings and invalid indexed addresses leave instruction state unchanged", "These forms are rejected by the synthetic profile", and the closing disclaimer "They establish only the measured integer subset needed by this fixture, not general PowerPC or Gekko compatibility." Extend this section with the new forms and their project-defined policies (halfword alignment, barrier no-op class, update-form invalid cases, TB deferred to Phase 14); keep capability values 7 and 1543 untouched in the text.

**Analog (qualification):** "Local cost and CI" (`docs/qualification.md:177-207`) already separates local measured numbers from hosted claims ("local durations are not hosted estimates or emulator throughput"). Put the local benchmark note there (or in a new `## ` section; do not rename or delete a listed heading). State: manual, non-gating, min/median of 9+ samples, post-reset cold cache, not hardware cycles, no absolute threshold. Do not claim emulator speed.

Both files are in `producer_evidence` `sources` (`tools/check.py:525`), so their digests refresh on the next canonical run; no admission step.

---

### `.planning/phases/13-seams-benchmark-and-measured-forms/13-GATE-DECISION.md` (planning doc)

**Analog:** frontmatter + single results table style of `.planning/milestones/v0.4-phases/10-compiled-surface-tracer/10-REVIEW-DISPOSITION.md:1-18` (YAML frontmatter, one table, short closing statement). Required content (CONTEXT Gate decision + RESEARCH "Counting rule" / "Outcome rules"): date, probe-report sha256, the counting rule fixed BEFORE the probe is run, new-form list vs the interpreter set at HEAD, FPU opcodes (hard zero), undefined symbols (hard zero), Phase 14 TB tag, exactly one line `**Outcome:** within-cut | constrained-reprobed | scanout-moved` (document check: `grep -c '^\*\*Outcome:\*\*'` equals 1). If `scanout-moved`: the same commit edits `.planning/ROADMAP.md` and `.planning/REQUIREMENTS.md` per the pre-written fallback line `.planning/REQUIREMENTS.md:101` ("VI-03, FRAME-01..02, GUEST-01..02, PKG-01 move to the next milestone and PKG-02/PKG-03 shrink to the Phase 13-14 scope"). Optional `13-BENCHMARK.md`: before/after min/median tables from `bench.py`, host line, flags.

---

## Shared Patterns

### Bounds checked before pointer formation, fault before commit
**Source:** `src/machine.c:52-56, 226-237, 287-288`
**Apply to:** every new `mem_*` accessor and every new load/store case.
Decide refusal/fault first, then touch memory, then write the destination and EA-update register, then `r->pc = next`. A fault leaves destination, PC and EA register unchanged and `gc_advance` records `fault_instruction` (`:299-303`).

### Refused encodings return `GC_UNSUPPORTED` with state unchanged
**Source:** `src/machine.c:196-221` (exact-mask idiom), `tests/surface_api.c:335-356` (assertions)
**Apply to:** all new forms in `step()`; all refusal vectors in `tests/forms_api.c`.
Mask includes Rc/OE/reserved bits; synthetic profile refuses every new form via `homebrew_family(m)`.

### Strict JSON + exact named inventories + fail-closed reports
**Source:** `tools/build_surface.py:109-150, 289-316` (`strict`, `equal`, `validate_report`), `tools/check.py:343-395`, `tests/native_api.c:350-376`
**Apply to:** `tests/forms_api.c` output, `tools/check.py` `FORMS_REQUIRED`, `tools/probe_vi.py` report loader.
```python
def strict(text):
    require(len(text) <= 1024 * 1024, 'surface JSON size')
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'surface duplicate JSON key')
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError('surface nonfinite JSON')
    return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)
```

### Python tool entry/exit contract
**Source:** `tools/build_surface.py:467-473`, `tools/package_check.py` tail
**Apply to:** `tools/producer.py`, `tools/probe_vi.py`, `tools/bench.py`.
Catch `(ValueError, OSError, subprocess.TimeoutExpired, ...)` at the single `__main__` guard, print a tool-specific `*_FAIL: reason` to stderr, exit 1, no partial receipt. Remove prior pass receipts BEFORE validation (`tools/build_surface.py:430-433`).

### Offline checks never invoke the guest producer; replay is explicit and byte-comparing
**Source:** `tools/build_surface.py:1-6, 435-441, 379-417`
**Apply to:** `tools/probe_vi.py --check` vs `--rebuild --archive <path>`; `tools/producer.py` is the only place that touches the network, and only on an explicit subcommand.

### Scrubbed environment + isolated caches for the pinned compiler
**Source:** `tools/build_surface.py:402-406` (see excerpt above)
**Apply to:** `tools/producer.py`, `tools/probe_vi.py`. Scrub list: `CPATH, C_INCLUDE_PATH, CPLUS_INCLUDE_PATH, LIBRARY_PATH, CFLAGS, LDFLAGS, SDKROOT, MACOSX_DEPLOYMENT_TARGET`; set `ZIG_GLOBAL_CACHE_DIR`/`ZIG_LOCAL_CACHE_DIR` to temp subdirectories.

### Mutation/negative controls as offline copies
**Source:** `tests/compiled_controls.py:40-110`, `tests/surface_controls.py:1-80`, `tests/harness_controls.py:17-97`
**Apply to:** `tools/producer.py` self-test cases (flipped archive byte, wrong filename in trusted comment, wrong key, legacy `Ed`, truncated sidecar, wrong size, destination inside repo) and any probe `--check` mutation (edit report count, source byte, ELF byte => `PROBE_FAIL:`). Copy tool into a temp root, mutate one input, assert exit code, marker, empty stdout, no receipt, inputs unchanged.

### Strict C17 + warnings-as-errors; sanitizer lists
**Source:** `CMakeLists.txt:23-28, 125-137`; `tools/check.py:755-763`
**Apply to:** `tests/forms_api.c` and any change to `src/machine.c`. Under sanitizers every executable compile/link line must contain `-fsanitize=address,undefined` and `-fno-sanitize-recover=all`; ASan leak detection is not supported on this macOS host, so ownership correctness comes from `gc_test_alloc_outstanding()` accounting in `tests/allocation_api.c`, not from ASan.

### Public artifacts are self-contained
**Source:** `AGENTS.md` (Workflow and communication); RESEARCH Pitfalls
**Apply to:** `probe-report.json`, `13-GATE-DECISION.md`, docs, bench notes. No personal/temp/session paths; no protected content; fixture source is original and unadmitted; Zig archive never committed.

## No Analog Found

| File / mechanism | Role | Data Flow | Reason |
|------------------|------|-----------|--------|
| `tools/producer.py` HTTPS fetch (exact URL, size cap, `*.partial` -> rename, neutral `?source=`) | host tool | network file-I/O | `git grep` finds no `urllib`/`urlopen`/network code in tracked source; the repo only ever consumes a caller-supplied `--archive` (`tools/build_surface.py:436-437`). Use RESEARCH "Producer reacquisition" item 1. |
| `tools/producer.py` minisign / Ed25519 verification via OpenSSL | host tool | crypto verify | No `openssl`/`pkeyutl`/`blake2` use in tracked code; admission text calls the earlier verification "Historical evidence ... reference minisign CLI unavailable" (`tools/build_surface.py:74-76`). Use RESEARCH "Minisign verification without the CLI" (tested against the live sidecar; must assert `openssl version` starts with `OpenSSL 3.` because `/usr/bin/openssl` is LibreSSL). |
| `tools/bench_advance.c` host monotonic clock | host tool | timing | The core and tests contain no host clock (AGENTS.md keeps clocks outside the core). Use RESEARCH Pitfall 2 clock rules. |
| `13-GATE-DECISION.md` exact record format | planning doc | n/a | Only `*-REVIEW-DISPOSITION.md` is structurally near; the planner must fix the `**Outcome:**` line format in the plan. |
| Hand-word vector authoring (ISA tables, composer, `llvm-mc` cross-check) | test data | n/a | No repo tool derives words from the ISA by design (independence is the requirement); use RESEARCH "Encoding Reference" + composer, and re-derive each word rather than copying. |

## Metadata

**Analog search scope:** `src/`, `include/`, `tests/`, `tools/`, `fixtures/surface`, `fixtures/compiled`, `consumer/`, `CMakeLists.txt`, `.github/workflows/check.yml`, `docs/`, `.planning/milestones/v0.4-phases/*/PATTERNS.md` and `*-REVIEW-DISPOSITION.md` (format only), `.planning/LESSONS.md`.
**Files read in full or by targeted range:** `src/machine.c` (full), `tools/build_surface.py` (full), `CMakeLists.txt` (full), `tests/native_api.c` (full), `tests/homebrew_support.h` (full), `tests/compiled_controls.py` (full), `tests/harness_controls.py` (full), `tests/surface_api.c` (1-130, 175-535, 780-859), `tests/allocation_api.c` (1-60), `tests/homebrew_api.c` (1-60, 395-434), `tools/check.py` (1-70, 98-215, 300-430, 515-690, 723-894), `tools/package_check.py` (1-150, tail), `consumer/main.c` (1-75), `fixtures/surface/*`, `docs/homebrew-profile.md` (20-70, 187-209), `docs/qualification.md` (87-120, 177-236), `include/gamecubicle/gamecubicle.h` (full).
**Pattern extraction date:** 2026-11-23
