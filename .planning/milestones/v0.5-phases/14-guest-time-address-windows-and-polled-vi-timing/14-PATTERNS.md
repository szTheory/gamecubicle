# Phase 14: Guest time, address windows and polled VI timing - Pattern Map

**Mapped:** 2026-11-24
**Files analyzed:** 19 new/modified files (5 new, 14 modified; 2 of the modified are prose-only)
**Analogs found:** 17 exact/role-match, 2 partial / 19 total; 6 sub-mechanisms have no in-repo analog (listed under "No Analog Found")
**Stack note:** Portable C17 core (`-std=c17 -Wall -Wextra -Wpedantic -Werror`, C_EXTENSIONS OFF), CTest executables that print a JSON inventory, Python 3 stdlib orchestration in `tools/check.py`. No frontend, HTTP or auth layer. "Auth/guard" below means the equivalent boundary: profile gating by descriptor flags, bounds checks before pointer formation, refusals that leave outputs and state unchanged.
**Tracked-source gate (#3645):** every analog path named below was checked with `git ls-files` (27 of 27 existing repo paths TRACKED, re-verified by script against this file's text, plus `13-BENCHMARK.md` and `13-05-PLAN.md`). The repo has zero `.gsd` paths, so no capability-mirror path is named. The five new files (`src/vi.h`, `tests/time_mmio_api.c`, `tools/time_reference.py`, `docs/homebrew-vi-profile.md`, `14-BENCHMARK.md`) do not exist yet and are not analogs.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `include/gamecubicle/gamecubicle.h` (additive: profile id, options, `gc_create_homebrew_ex`, `gc_guest_time`, `gc_read_guest_time`, 2 caps) | public API header | request-response | same file, lines 22-34, 55-57, 90-101, 118-121 (earlier additive inspectors/profile) | exact (self-extension) |
| `src/machine.c` - profile descriptor table + `gc_query_profile`/`gc_query_capabilities`/`create_homebrew`/`gc_create_homebrew_ex` | core library | request-response | same file `:76`, `:207-219`, `:229-245` | exact |
| `src/machine.c` - `gc_read_guest_time` | core library | request-response | `gc_require_capabilities` `:241-245` + `gc_read_registers` `:458-462` | role-match (no size-prefixed struct analog) |
| `src/machine.c` - slow-path window/MMIO accessors, fetch alias | core library / bus decode | request-response | the refusing `mem_*_slow` stubs `:82-149` and the fetch test `:443` | exact (Phase 13 seam built for this) |
| `src/machine.c` - `step()` time-base reads | core library / interpreter | request-response | exact SPR8 moves `:327-339` | exact |
| `src/machine.c` - tick accounting + slice-to-deadline in `gc_advance`; `gc_reset` additions | core library | event-driven (scalar deadline) | `gc_advance` `:436-457`, `gc_reset` `:153-169` | role-match (no scheduler analog) |
| `src/machine.c` - private seam `gc_test_time_set_ticks` / `gc_test_vi_consistent` | test seam | request-response | hook block `:5-35` | exact |
| `src/vi.h` (new, private, static) | device model (private header) | transform + event-driven | `src/load_plan.h` (private header, `static inline`, includes the public header) | role-match |
| `src/test_alloc.h` (two declarations) | private test header | n/a | same file | exact |
| `tests/time_mmio_api.c` (new CTest executable) | test | request-response, state-integrity | `tests/forms_api.c` | exact |
| `tests/allocation_api.c` (extended: `alloc_ex_*`, `private_time_wrap`, `private_vi_stream`) | test (private variant) | request-response, failure injection | same file `:4-37`, `:72-93` | exact (self-extension) |
| `tools/time_reference.py` (new) | host tool (Python) | transform (derive and tag-check) | `tools/forms_reference.py` | exact |
| `CMakeLists.txt` (target now; `add_test` and sanitizer lines at enrollment) | config | build | `:97-102` (`forms_api`) and `:135-143` (sanitizer lists) | exact |
| `tools/check.py` (one batched enrollment edit) | config / orchestrator | batch validation | the `forms_api` enrollment sites (see Pattern Assignments) | exact |
| `tools/package_check.py` (one report validation) | config / orchestrator | batch validation | `:95-96` (`forms` report validation) | exact |
| `fixtures/original-sum.json` (rewritten by `--admit`, never hand-edited) | generated admission | batch | its Phase 13 rewrite via `python3 tools/check.py --build-dir build --admit` | exact |
| `docs/homebrew-vi-profile.md` (new), `docs/homebrew-profile.md`, `docs/qualification.md`, `README.md` (edits) | docs | n/a | `docs/homebrew-profile.md` (section style, project-defined labels, tables) | role-match |
| `tests/forms_api.c`, `tools/forms_reference.py` (prose-only edits) | test / tool | n/a | themselves | exact |
| `14-BENCHMARK.md` (local, non-gating A/B record) | planning doc | n/a | `.planning/phases/13-seams-benchmark-and-measured-forms/13-BENCHMARK.md` + `tools/bench.py` | exact |

`consumer/main.c`, `consumer/CMakeLists.txt`, `.github/workflows/check.yml` and `docs/libfuturo-fit.md`: **no Phase 14 edit** (RESEARCH 3.3 and CONTEXT: the installed VI consumer route and the LibFuturo boundary row are Phase 15; the canonical package stage already recompiles the consumer against the installed additive header, which is the compile proof).

## Pattern Assignments

### `include/gamecubicle/gamecubicle.h` (public API header, request-response)

**Analog:** the file itself. Additive-only: every existing line keeps its meaning. No `struct_size` and no `uint64_t` exist anywhere in the repo today (`grep -rn struct_size` is empty), so the two size-prefixed structs and the 64-bit fields are new to the contract; use RESEARCH 3.1 verbatim for their text.

**Insertion points (current text to extend):**
```c
/* :22-29 */
#define GC_HOMEBREW_PROFILE "homebrew-flat-mem1-1"
...
typedef enum gc_content_format { GC_CONTENT_DOL, GC_CONTENT_ELF } gc_content_format;
typedef enum gc_profile_id { GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW } gc_profile_id;   /* append GC_PROFILE_HOMEBREW_VI */
/* gc_create_options must be declared after BOTH enums (gc_content_format at :28, gc_profile_id at :29). */
```
```c
/* :55-57 - style for a new additive struct with a layout-contract comment */
/* Additive inspector: gc_registers retains its original size and layout. ... */
typedef struct gc_control_registers { uint32_t lr; } gc_control_registers;
/* Additive inspector; existing register/control layouts remain unchanged. */
typedef struct gc_count_registers { uint32_t ctr; } gc_count_registers;
```
```c
/* :90-101 - put gc_create_homebrew_ex next to gc_create_homebrew; extend the capability comment at :96-98 */
gc_status gc_create_homebrew(gc_content_format format, const uint8_t *content,
                             size_t size, gc_machine **out);
...
 * Synthetic returns DIRECT_ENTRY|BOUNDED_ADVANCE|INSPECTION; homebrew adds DOL/ELF_LOAD.
```
Place `gc_read_guest_time` beside `gc_read_count_registers` (`:118-121`). Keep `GC_CAP_VIDEO` (value 32, `:40`) unused until Phase 15.

**Layout pin to copy into the new test** (not into the header): `tests/surface_api.c:228-229`
```c
_Static_assert(sizeof(gc_registers)==136,"public register layout changed");
_Static_assert(sizeof(gc_control_registers)==4,"public control layout changed");
```
Add `_Static_assert(sizeof(gc_guest_time)==32, ...)` and a `gc_create_options` size pin the same way, plus `GC_CAP_GUEST_TIME==2048`, `GC_CAP_MMIO==4096`, `GC_MAX_BUDGET==4096` (the existing `homebrew_api.c:29` assert style pins legacy enum values).

**Header wording that must survive (TIME-03):** "never hardware cycles" and `model_version` (RESEARCH "Code Examples"); a phrase check in `docs()` is recommended.

---

### `src/machine.c` - profile descriptor table, constructors, queries (core library, request-response)

**Analog:** `src/machine.c` current profile sites.

**Family predicate (stays unchanged; the third profile joins the family automatically)** (`:74-76`):
```c
/* True for every profile that owns the flat guest RAM and accepts the measured
 * homebrew-family forms; false only for the fixed synthetic profile. */
static int homebrew_family(const gc_machine *m) { return m->profile != GC_PROFILE_SYNTHETIC; }
```
`gc_destroy` (`:182`), `gc_load_homebrew` (`:222`) and `step()`'s `family` flag (`:256`) already route through it. Today the only compares against a profile id are against `GC_PROFILE_SYNTHETIC` (`:156,163,187,232,441,450`) plus the single `m->profile=GC_PROFILE_HOMEBREW` store at `:216`. Preserve that property: new behavior reads descriptor flags (`m->timed`, `m->windows`), never `profile == GC_PROFILE_HOMEBREW_VI` (Phase 13 lesson: scattered id compares leaked 24 MiB in `gc_destroy`). Restate the old "`grep -c GC_PROFILE_HOMEBREW == 1`" plan check as "ids are compared only in option validation and the descriptor table" (the old grep also matches `_VI`).

**Constructor to split into `static create_homebrew(profile,...)`** (`:207-219`, copy the allocate/unwind order exactly; allocation attempts must stay 3: payload, machine, RAM):
```c
gc_status gc_create_homebrew(gc_content_format f,const uint8_t *b,size_t size,gc_machine **out) {
    if (!out) return GC_INVALID_ARGUMENT;
    gc_load_plan plan={0};
    gc_status status=prepare_homebrew(f,b,size,&plan);
    if (status!=GC_OK) return status;
    gc_machine *m=gc_owned_calloc(1,sizeof(*m));
    if (!m) { gc_owned_free(plan.payload); return GC_OUT_OF_MEMORY; }
    m->ram=gc_owned_malloc(GC_HOMEBREW_RAM_SIZE);
    if (!m->ram) { gc_owned_free(plan.payload); gc_owned_free(m); return GC_OUT_OF_MEMORY; }
    m->profile=GC_PROFILE_HOMEBREW; m->ram_base=GC_HOMEBREW_RAM_BASE;
    m->ram_size=GC_HOMEBREW_RAM_SIZE; m->plan=plan;
    (void)gc_reset(m); *out=m; return GC_OK;
}
```
`gc_create_homebrew_ex` validates `options`/`out`/`struct_size`/`flags`/profile **before** calling the shared function so argument errors perform 0 allocation attempts (RESEARCH 3.1; the allocation test asserts `gc_test_alloc_attempts()==0`). `*out` is assigned only on success. Set `m->timed`/`m->windows` from the descriptor row right where `m->profile` is stored.

**Query sites to replace with a 3-row table `{name, caps, family, timed, windows}`** (`:229-240`):
```c
gc_status gc_query_profile(const gc_machine *m,gc_profile_info *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out=(gc_profile_info){m->profile,
        m->profile==GC_PROFILE_SYNTHETIC ? GC_PROFILE : GC_HOMEBREW_PROFILE,m->ram_base,m->ram_size};
    return GC_OK;
}
gc_status gc_query_capabilities(const gc_machine *m, uint32_t *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out = GC_CAP_DIRECT_ENTRY | GC_CAP_BOUNDED_ADVANCE | GC_CAP_INSPECTION;
    if (homebrew_family(m)) *out |= GC_CAP_DOL_LOAD | GC_CAP_ELF_LOAD;
    return GC_OK;
}
```
Minimal change if the planner prefers: keep this shape and add `if (m->timed) *out |= GC_CAP_GUEST_TIME | GC_CAP_MMIO;` and a name lookup. VI profile must report exactly `{GC_PROFILE_HOMEBREW_VI, "homebrew-vi-1", 0x80000000, 0x01800000}` and caps `1543|2048|4096 = 7687`.

**`gc_reset` additions** (`:153-169`): append `m->ticks = 0; vi_reset(&m->vi);` after `m->fault_instruction = 0;`. `gc_load_homebrew` calls `gc_reset`, so replacement restarts model time (document it).

**`gc_load` stays untouched:** `:187` `if (m->profile!=GC_PROFILE_SYNTHETIC) return GC_UNSUPPORTED_CONTENT;` already rejects the VI profile.

---

### `src/machine.c` - `gc_read_guest_time` (core library, request-response)

**Analog:** `gc_require_capabilities` (refusal order precedent) and `gc_read_registers` (NULL checks, whole-struct write):
```c
/* :241-245 */
gc_status gc_require_capabilities(const gc_machine *m, uint32_t required) {
    uint32_t available;
    if (gc_query_capabilities(m, &available) != GC_OK) return GC_INVALID_ARGUMENT;
    return (required & ~available) ? GC_UNSUPPORTED_CAPABILITY : GC_OK;
}
/* :458-462 */
gc_status gc_read_registers(const gc_machine *m, gc_registers *out) {
    if (!m || !out) return GC_INVALID_ARGUMENT;
    *out = m->registers;
    return GC_OK;
}
```
**Order to copy (RESEARCH 3.1):** NULL machine/out -> `GC_INVALID_ARGUMENT`; no `GC_CAP_GUEST_TIME` -> `GC_UNSUPPORTED_CAPABILITY` with `*out` untouched and **before** reading `out->struct_size`; `out->struct_size < sizeof(gc_guest_time)` -> `GC_INVALID_ARGUMENT`; then fill and set `struct_size = sizeof(gc_guest_time)`. Compute `timebase = ticks / 12u` in `uint64_t`.

---

### `src/machine.c` - slow-path window and MMIO accessors, instruction fetch alias (core library / bus decode, request-response)

**Analog:** the existing refusing slow stubs and their inlinable fast paths (`:82-149`). Phase 13 built these seams for this phase; replace the stub **bodies** only. Fast RAM paths stay byte-identical.

```c
/* :82-96 pattern - every accessor is "aligned+mapped fast path else non-inlined slow path" */
static GC_NOINLINE int mem_read32_slow(gc_machine *m, uint32_t ea, uint32_t *out) {
    (void)m; (void)ea; (void)out;
    return 1;
}
static int mem_read32(gc_machine *m, uint32_t ea, uint32_t *out) {
    if (!(ea & 3u) && mapped(m, ea, 4)) {
        *out = read_word(m->ram + (ea - m->ram_base));
        return 0;
    }
    return mem_read32_slow(m, ea, out);
}
```
Same shape for `mem_read16/_slow` (`:98-109`), `mem_write32` (`:110-116`), `mem_write16` (`:117-128`), `mem_probe` (`:129-137`, byte, no alignment rule), `mem_write8` (`:138-149`). All return nonzero for a fault; callers map that to `GC_MEMORY_FAULT` before any destination/RA/PC change (comment `:77-81`).

**Bounds rule to copy for the alias (offset first, no pointer before the check)** (`:52-56`):
```c
static int mapped(const gc_machine *m,uint32_t address, size_t size) {
    return address >= m->ram_base && address - m->ram_base <= m->ram_size &&
           size <= (size_t)(m->ram_size - (address - m->ram_base));
}
```
RESEARCH 2.3 `alias_offset` is the same arithmetic with `GC_UNCACHED_BASE` (`0xC0000000`); slow-path order: `m->windows` flag -> natural alignment (`ea&3` / `ea&1`, same as fast path) -> uncached-alias RAM -> hardware window (`ea - 0xCC000000 < 0x10000`) -> fault. 32-bit MMIO resolves **both** 16-bit halves first (a hole in either faults with no effect), then high-address-register second. 8-bit stores (`stb` is implemented, byte loads are not) fault inside the window. `lwzx`/`lwzux`/`stwu` already call `mem_read32`/`mem_write32` (`:282,295,350-355`) so they reach the slow path automatically.

**Fetch alias (miss path only)** - current code to extend (`:442-444`):
```c
uint32_t pc = m->registers.pc;
if ((pc & 3u) || !mapped(m,pc, 4)) { m->terminal = GC_FETCH_FAULT; break; }
uint32_t word = read_word(m->ram + (pc - m->ram_base));
```
Becomes: fast path hit, else `m->windows` and `alias_offset(pc,4,&o)` -> `read_word(m->ram + o)`, else `GC_FETCH_FAULT` with `fault_instruction` still 0 (hardware-window fetch faults).

**Inspector stays unchanged** (`:471-475`): `gc_read_memory` keeps `!mapped(...)` -> `GC_INVALID_ARGUMENT`, so it refuses `0xC...` and `0xCC...` with the caller buffer untouched and no MMIO side effects; pin that with a poisoned buffer in the test (existing poisoned-buffer style: `tests/homebrew_api.c:46-49`, `uint8_t sentinel=0x5a; ... sentinel==0x5a`).

---

### `src/machine.c` - `step()` time-base reads (core library, request-response)

**Analog:** the exact-word SPR8 moves directly above the final refusal in `case 31` (`:327-340`):
```c
/* Exact SPR8 moves; reserved/Rc bits are part of the mask. */
if (family &&
    (word & UINT32_C(0xfc1fffff))==UINT32_C(0x7c0802a6)) {
    r->gpr[rt]=m->lr; break;
}
...
return GC_UNSUPPORTED;   /* :340 - insert the two TB decodes immediately before this line */
```
Locals already in scope (`:253-254`): `rt=(word>>21)&31`, `ra=(word>>16)&31`, `rb=(word>>11)&31`. The low five bits of an SPR/TBR number sit in the rA slot, so `number = ra | (rb << 5)` (268 = 12 + 8*32). Use the mask `0xfc0007ff` with `0x7c0002a6` (mfspr) and `0x7c0002e6` (mftb), gated on `m->timed`; rD is free, every other bit stays pinned so the neighbouring refusals hold. Read `m->ticks` as it stood **before** this instruction (accumulate-after rule). Full snippet: RESEARCH 2.4.

---

### `src/machine.c` - tick accounting and slice-to-deadline in `gc_advance`; reset additions (core library, event-driven)

**Analog:** `gc_advance` itself (`:436-457`). There is no scheduler analog; use the RESEARCH 2.2 prototype, which was compiled and benchmarked, but keep the existing shell and epilogue byte-identical:
```c
gc_status gc_advance(gc_machine *m, uint32_t budget, gc_progress *out) {
    if (!m || !out || budget > GC_MAX_BUDGET) return GC_INVALID_ARGUMENT;
    gc_progress progress = {GC_BUDGET_EXHAUSTED, 0, m->registers.pc, 0};
    if (!budget) { *out = progress; return GC_OK; }
    while (progress.retired < budget && m->terminal == GC_BUDGET_EXHAUSTED) {
        if (m->profile==GC_PROFILE_SYNTHETIC && m->registers.pc == GC_COMPLETION_PC) { m->terminal = GC_COMPLETE; break; }
        ...fetch...
        gc_stop result = step(m, word);
        if (result != GC_BUDGET_EXHAUSTED) {
            m->terminal = result; m->fault_instruction = word; break;
        }
        ++progress.retired;
        if (m->profile==GC_PROFILE_SYNTHETIC && m->registers.pc == GC_COMPLETION_PC) m->terminal = GC_COMPLETE;
    }
    progress.pc = m->registers.pc; progress.stop = m->terminal; progress.instruction = m->fault_instruction;
    *out = progress; return GC_OK;
}
```
**Constraints from the benchmark (do not relitigate):** one loop and **one** `step()` call site (a duplicated loop measured +23%); `m->ticks += 3` only after a successful retirement (a faulting word adds no time; sticky stops do no work); `if` not `while` for the single boundary per call, justified by `_Static_assert(3*GC_MAX_BUDGET < 36*GC_VI_HLW_MIN)`. `_Static_assert` has no precedent in `src/` (only in `tests/surface_api.c:228` and `tests/homebrew_api.c:29`); it is valid C17 and fine here.

**Local A/B method to reuse unchanged:** `python3 tools/bench.py --tree . --rev <pre-phase commit>` (max two trees per invocation; same-invocation comparison only), recorded in `14-BENCHMARK.md` shaped like `13-BENCHMARK.md` (What was compared / Method / Workloads / Results). Tolerance stated in RESEARCH 2.2: store_loop min <= +10% (expected 0-3%), surface min <= +15%, above +20% reopens the decision. `tools/bench.py` and `tools/bench_advance.c` are not edited and are not referenced by `check.py`/CMake/CI.

---

### `src/machine.c` - private test seam (test seam, request-response)

**Analog:** the allocation hook block at the top of the file (`:5-35`), which exists only in the `GC_TEST_ALLOCATIONS` variant:
```c
#ifdef GC_TEST_ALLOCATIONS
#include "test_alloc.h"
static unsigned allocation_failure;
...
int gc_test_alloc_fail_at(unsigned index) {
    if (index>16) return 0;
    allocation_failure=index; allocation_attempts=0; return 1;
}
size_t gc_test_alloc_attempts(void) { return allocation_attempts; }
...
#else
#define gc_owned_malloc malloc
...
#endif
```
**Placement trap:** that block precedes `struct gc_machine` (`:37`), so `gc_test_time_set_ticks(gc_machine*,uint64_t)` and `gc_test_vi_consistent(const gc_machine*)` must be defined in a **second** `#ifdef GC_TEST_ALLOCATIONS` block after the struct (for example after `gc_reset`). `src/test_alloc.h` (`:1-11`) currently includes only `<stddef.h>`; it needs `#include "gamecubicle/gamecubicle.h"` and `<stdint.h>` for the new prototypes. The index cap stays 16 (`machine.c:10`, asserted by `tests/allocation_api.c:27` `!gc_test_alloc_fail_at(17)`): the new constructor still needs only 3 allocation attempts.

---

### `src/vi.h` (new private static header, device model; transform + event-driven)

**Analog:** `src/load_plan.h` - the only private header; same include guard style, includes the public header, internal-only, no exported symbol, no CMake source-list edit (`GAMECUBICLE_CORE_SOURCES` stays `src/machine.c src/dol.c src/elf.c`, `CMakeLists.txt:17`).

```c
/* src/load_plan.h:1-4, 17-20 */
#ifndef GC_LOAD_PLAN_H
#define GC_LOAD_PLAN_H
#include "gamecubicle/gamecubicle.h"
...
static inline uint32_t gc_be32(const uint8_t *p) { ... }
static inline uint16_t gc_be16(const uint8_t *p) { return (uint16_t)((unsigned)p[0]<<8 | p[1]); }
```
`machine.c:4` includes it as `#include "load_plan.h"`; add `#include "vi.h"` beside it. Use `GC_VI_*`/`gc_vi*` names (the `gc_` prefix style of `gc_plan_add`, `gc_guest_range`). Mark helpers `static inline` like `load_plan.h` (it also keeps `-Wunused-function` quiet if a test TU ever includes the header; the `allocation_api` target already has `src` on its include path, `CMakeLists.txt:113`). The register table, `vi_latch`, `vi_boundary`, read/write rules and constants are specified in RESEARCH 2.5 (no codebase analog for the contents). Descriptor row shape from CONTEXT: `{offset,width,reset,read-mask,write-mask}` (RESEARCH: 64 entries indexed by offset/2) plus a switch for side effects (DI-high INT write rule).

---

### `tests/time_mmio_api.c` (new CTest executable; request-response, state-integrity)

**Analog:** `tests/forms_api.c` (standalone, includes only the public header, no generated headers, no `homebrew_support.h`). `tests/native_api.c:295-299` and `tests/homebrew_api.c:363` supply the xorshift generator for the fuzz case.

**Macro and global scaffolding to copy** (`forms_api.c:12-27`):
```c
#include "gamecubicle/gamecubicle.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { ++checks; if (!(x)) { fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, active, #x); return 1; } } while (0)
#define RUN(call) do { if (call) return 1; } while (0)
#define COUNT(array) (sizeof(array) / sizeof((array)[0]))
#define ENTRY UINT32_C(0x80003100)
#define SENTINEL UINT32_C(0xdeadbeef)

static unsigned checks;
static const char *active = "forms";
```

**Program builder** (`forms_api.c:29-48`): hand-assembled words into a DOL image; copy and make the constructor `gc_create_homebrew_ex` with a profile parameter so the same builder drives the VI profile and the flat control profile:
```c
static void put(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v;
}
static int build(const uint32_t *words, size_t count, int synthetic, int with_data,
                 uint32_t data_address, uint32_t data_word, gc_machine **out) {
    uint8_t bytes[1024] = {0};
    size_t size = 256 + count * 4;
    if (!count || count > 64) return 0;
    for (size_t i = 0; i < count; ++i) put(bytes + 256 + 4 * i, words[i]);
    if (synthetic) return gc_create(bytes + 256, count * 4, out) == GC_OK;
    put(bytes, 256); put(bytes + 0x48, ENTRY); put(bytes + 0x90, (uint32_t)count * 4);
    put(bytes + 0xe0, ENTRY);
    ...
    return gc_create_homebrew(GC_CONTENT_DOL, bytes, size, out) == GC_OK;
}
```
`count > 64` caps program length: the fuzz case's 64-word programs fit exactly; enlarge `bytes[1024]` only if a longer program is needed.

**Fault-postcondition pattern** (`forms_api.c:108-136`, `refuse()`): run the set-up, then twice-sticky (`retired==0`, same `stop`, `pc`, `instruction==word`), registers and RAM unchanged, and identical after `gc_reset`. Reuse for window and MMIO faults, adding `ticks` unchanged via `gc_read_guest_time` on the VI profile. `regs_are` (`:69-76`) pins LR/CTR zero.

**Flat/synthetic control pattern** (`forms_api.c:138-157` `synthetic_refuse`, and `forms_time_base_refused` `:980-986`):
```c
static int forms_time_base_refused(void) {
    for (size_t i = 0; i < COUNT(time_base_words); ++i) {
        RUN(refuse(time_base_words[i], NULL, 0, GC_UNSUPPORTED, 1));
        RUN(synthetic_refuse(time_base_words[i]));
    }
    return 0;
}
```
These stay as they are (flat and synthetic keep refusing the four TB words). The new `flat_profile_unchanged` case asserts, on `GC_PROFILE_HOMEBREW`: caps 1543, `0xC0000000` and `0xCC000000` fault, `0x80003100` works, `gc_read_guest_time` returns `GC_UNSUPPORTED_CAPABILITY` with the output untouched; synthetic caps 7.

**Tagged-literal convention** (every spec fact is a literal followed by `/* ref:<id> */`; one tag per id; the script re-derives it). Example (`forms_api.c:851-860`):
```c
static const uint32_t time_base_words[] = {
    /* mfspr 3,268 */
    0x7C6C42A6u /* ref:tb_mfspr_tbl.word */,
    /* mfspr 3,269 */
    0x7C6D42A6u /* ref:tb_mfspr_tbu.word */,
    ...
```
Add the known-answer self-check at the top of the file (macros must reproduce words already pinned independently in `forms_api.c`, e.g. `lhz 3,0(4)` = `0xA0640000` at `:209`, `mfspr 3,268` = `0x7C6C42A6`).

**Report and control shape** (`forms_api.c:1006-1056`; copy exactly, only the marker text and case names change):
```c
static int wrong_result(void) {
    ...
    ++checks;
    if (r.gpr[3] != UINT32_C(0xffff8001)) {
        fprintf(stderr, "EXPECTED_FORMS_WRONG_RESULT observed=0x%08x expected=0x%08x\n", ...);
        gc_destroy(m); return 42;
    }
    gc_destroy(m); return 0;
}
int main(int argc, char **argv) {
    struct test { const char *name; int (*run)(void); } tests[] = { {"forms_byte_half_loads", forms_byte_half_loads}, ... };
    if (argc == 2 && strcmp(argv[1], "--wrong-result") == 0) return wrong_result();
    if (argc != 1) return 2;
#ifdef NDEBUG
    const char *ndebug = "true";
#else
    const char *ndebug = "false";
#endif
    printf("{\"ndebug\":%s,\"cases\":[", ndebug);
    int failed = 0;
    for (size_t i = 0; i < COUNT(tests); ++i) {
        active = tests[i].name; checks = 0;
        int rc = tests[i].run();
        if (rc || !checks) failed = 1;
        printf("%s{\"name\":\"%s\",\"checks\":%u,\"status\":\"%s\"}", i ? "," : "", active, checks, rc ? "failed" : "passed");
    }
    puts("]}");
    return failed;
}
```
The wrong-result path prints nothing on stdout (the validator requires empty stdout, `check.py:889-891`). Time control per RESEARCH: after 1000 retired expect `ticks == 2*retired`, stderr `EXPECTED_TIME_WRONG_RESULT observed=3000 expected=2000`, exit 42.

**Case inventory (exact names enforced by `validate_report`):** `time_profile_caps`, `time_options_contract`, `time_guest_time`, `time_base_vectors`, `time_base_refusals`, `time_base_split`, `window_alias_matrix`, `window_fault_postconditions`, `mmio_width_matrix`, `flat_profile_unchanged`, `vi_register_table`, `vi_timing_closed_form`, `vi_split_invariance`, `vi_one_deadline`, `vi_misprogramming`, `mmio_stream_fuzz` (16). Each case must run at least one `CHECK` (`rc || !checks` fails the run).

**Split-invariance analog:** `tests/native_api.c:116-134` (`split_repeatability`): reach the same final state with `budgets[]={1,2,7,3,5,10}` schedules and compare full state with `equal_state`/`snapshot` (`native_api.c` helpers). Reuse the idea with budgets 1/17/4096 plus the irregular mix 1,17,4096,3,4095, and compare `{registers, CR, PC, LR, CTR, stop, instruction, ticks, timebase}`.

**Fuzz analog:** `tests/native_api.c:295-299` (generator) and `:306-337` (`bounded_generated_inputs`, fixed seed `0xc0b1c1e3`); homebrew's campaign seed is `0x5ec0b1e3` (`homebrew_api.c:370`, `check.py:442`). Generator to copy:
```c
static uint32_t next_input(uint32_t *seed) {
    uint32_t x = *seed;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    *seed = x; return x;
}
```

**Do not reuse** `tests/homebrew_support.h` `initial()` / `result()` for the VI profile: they hard-code `profile.id==GC_PROFILE_HOMEBREW`, the flat name `"homebrew-flat-mem1-1"` and the original 396-byte fixture (`:24-54`). Also its macros `ENTRY` (`0x80003104`) and `TEXT` (`0x80003100`) differ from `forms_api.c`'s `ENTRY` (`0x80003100`); do not mix the two files' conventions in one translation unit.

---

### `tests/allocation_api.c` (extended; request-response, failure injection)

**Analog:** the file itself. New cases: `alloc_ex_constructor`, `alloc_ex_lifecycle`, `private_time_wrap`, `private_vi_stream`.

**Constructor-failure loop to mirror** (`:4-30`): for both formats, failure index 1..3 -> `GC_OUT_OF_MEMORY`, `out` unchanged, `gc_test_alloc_attempts()==index`, `gc_test_alloc_outstanding()==baseline`; index 4 succeeds with 3 attempts and `gc_destroy` returns outstanding to baseline; argument errors with `gc_test_alloc_fail_at(1)` armed must leave `gc_test_alloc_attempts()==0`:
```c
for(unsigned index=1;index<=3;++index) {
    gc_machine *out=sentinel;CHECK(gc_test_alloc_fail_at(index));
    CHECK(gc_create_homebrew(format,bytes,size,&out)==GC_OUT_OF_MEMORY && out==sentinel);
    CHECK(gc_test_alloc_attempts()==index && gc_test_alloc_outstanding()==baseline && initial(sentinel)==0);
}
```
Replace `initial(sentinel)==0` with the profile-agnostic `capture()`/`unchanged()` pair from `homebrew_support.h:55-73` for the VI profile (they compare to a snapshot, not to the flat constants). Cross-profile case: `gc_load_homebrew` on a VI machine with failure index 1 leaves profile, caps 7687, ticks and VI registers unchanged (mirror `alloc_reset_inspection` `:72-93`).

**Main registration** (`:107-122`): add the four names to the `tests[]` array; the printed JSON shape is identical.

**Private-case programs:** `homebrew_support.h` has no word-builder (only `put32`, `load_state` which patches the 396-byte fixture at `bytes+256`). Either copy `forms_api.c`'s `build()` under a non-colliding name (`ENTRY`/`put32` already exist in `homebrew_support.h`), or patch words into a copy of the fixture as `load_state` does (`:82-95`). The seam calls come from `test_alloc.h`; the allocation-api target already defines `GC_TEST_ALLOCATIONS=1` (`CMakeLists.txt:114`).

---

### `tools/time_reference.py` (new host tool; transform, derive and tag-check)

**Analog:** `tools/forms_reference.py` - copy its architecture (do not generalize it; RESEARCH Open Question 12: new `TIME_REF_*` markers, leave Phase 13 evidence strings alone).

**Header/docstring, CLI and markers** (`forms_reference.py:1-33, 689-705`):
```python
#!/usr/bin/env python3
"""Independent ISA reference for the FORM-01 vectors in tests/forms_api.c.
... shares no code with src/machine.c, never reads emulator output, and is run by tools/check.py
(--check and --self-test, before the build, in both canonical lanes; stdlib only) ...
    python3 -I tools/forms_reference.py --check tests/forms_api.c
    python3 -I tools/forms_reference.py --self-test
"""
import argparse, re, sys, tempfile
from pathlib import Path
DEFAULT_C_FILE = Path(__file__).resolve().parents[1] / "tests" / "forms_api.c"
...
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", metavar="C_FILE", help="re-derive every tagged value and compare")
    group.add_argument("--self-test", action="store_true", help="prove a changed tagged literal is caught")
    ...
        print("FORMS_REF_ERROR " + str(exc)); return 1
```
Output lines to mirror with `TIME_REF_*`: `TIME_REF_PASS vectors=N tags=M`, `TIME_REF_MISSING <id>`, `TIME_REF_MISMATCH <id> expected=.. found=..`, `TIME_REF_UNKNOWN <id>`, `TIME_REF_SELFTEST_PASS cases=N known_answers=N`, `TIME_REF_SELFTEST_FAIL ...`, `TIME_REF_ERROR ...`.

**Import the encoders by explicit path** (the script runs under `-I`, which drops the script directory from `sys.path`; LESSONS "Original container loading" documents the trap). The encoders to reuse (`forms_reference.py:44-93`): `bits`, `place`, `d_form`, `x_form`, `xfx_form` (`:76-79`, swapped SPR halves), `lhz`, `sth`, `stb`, `andi_`, `cmplw`, `SYNC`, `EIEIO`. New encoders still needed for the words the research lists: `lis`/`addi`/`ori`, `lwz`/`stw`, `cmpli`, `bc`/`b`, `mfspr`/`mftb` (via `xfx_form(31, rt, 268|269, 339|371)`), `mtctr`, `bdnz`.

**Time-base vector composition pattern** (`forms_reference.py:386-391, 483-494, 566-572`):
```python
TIME_BASE = [
    ("tb_mfspr_tbl", "mfspr 3,268", xfx_form(31, 3, 268, 339), ("mfspr", "TBL", 3)),
    ...
]
def classify_time_base(word): ...   # decodes fields, undoes the swapped halves
def derive_time_base(entry):
    name, _, word, expected = entry
    if classify_time_base(word) != expected: raise ValueError(...)
    return {name + ".word": word}
```
Phase 14 inverts the Phase 13 assertion: `decode()` now **does** accept them (on the timed profile), so `derive_time_base` should instead derive the closed-form values (`r4 = (n+3)//4` for the burner, TBL/TBU wrap cases) from the standard-derived numbers, with the Python reference decoder modelling only the new profile's TB semantics.

**Tag matching and comparison** (`forms_reference.py:607-638`; copy, with **one required extension**):
```python
TAG = re.compile(r"(?P<lit>UINT32_C\(\s*0[xX][0-9A-Fa-f]+\s*\)|0[xX][0-9A-Fa-f]+[uU]?|[0-9]+[uU]?|GC_[A-Z_]+)"
                 r"\s*/\*\s*ref:(?P<id>[A-Za-z0-9_.]+)\s*\*/")
def parse_literal(text):
    ...
    text = text.replace("UINT32_C(", "").replace(")", "").rstrip("uU").strip()
    return int(text, 0)
```
**Gap to close:** this accepts only `UINT32_C(...)`, bare hex/decimal and `GC_*` names. The wrap vectors exceed 32 bits (`12*0xFFFFFFFE = 51,539,607,528`), so add `UINT64_C(...)` (and handle it in `parse_literal`) or tag the 64-bit expectation as two 32-bit halves. Keep the "exactly one tag per id" rule (`check_text`, `:634`): a table iterated by the C test must not repeat a tag. `check.py:324` flips the first hex literal before `/* ref:` for its mutation control, so at least one tagged literal must be hexadecimal (UINT32_C hex is fine).

**Self-test shape** (`forms_reference.py:651-686`): baseline passes, known answers hold, then four mutations (flipped literal -> MISMATCH, renamed tag -> MISSING and UNKNOWN, duplicated tag -> MISMATCH) are each caught on a temp copy. Known answers for the time model (RESEARCH 1c/4.2): 30,888 ticks per line from `Fraction`, 15,444 per half-line = 429*36, field 8,108,100, `486000000*1001 == 8108100*60000`, frame 16,216,200; DPV poll vector 20,597 / 20,596 / 20,594; INT poll 10,299, tick 30,888 and re-fire 16,247,088. Use `fractions.Fraction`, never floats. The reference must not import or read anything from `src/` or emulator output.

---

### `CMakeLists.txt` (config; build)

**Analog:** the `forms_api` block, which is the shortest standalone-executable pattern (no generated headers, no `GUEST_DIR`). Do **not** copy `surface_api` (`:86-92`), which pulls a generated header.
```cmake
# :97-102 - copy verbatim, rename; use TIMEOUT 20 per RESEARCH 4.5
add_executable(forms_api tests/forms_api.c)
target_link_libraries(forms_api PRIVATE GameCubicle::gamecubicle)
set_target_properties(forms_api PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)
target_compile_options(forms_api PRIVATE -Wall -Wextra -Wpedantic -Werror)
add_test(NAME forms_api COMMAND forms_api)
set_tests_properties(forms_api PROPERTIES TIMEOUT 10)
```
```cmake
# :135-143 - sanitizer lane: add time_mmio_api to BOTH the compile foreach and one link-options line
foreach(target gamecubicle native_api homebrew_api gamecubicle_alloc_test allocation_api compiled_api surface_api forms_api)
  target_compile_options(${target} PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
endforeach()
target_link_options(forms_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)
```
`add_executable` may land in plan 14-01; `add_test` and the sanitizer lines wait for the one-shot enrollment (the canonical gate compares the CTest inventory to `CTEST_REQUIRED`, `check.py:845`). `time_mmio_api` links the **normal** library, never `gamecubicle_alloc_test`. No source-list change (`src/vi.h` is a header).

---

### `tools/check.py` (orchestrator; batch validation) - one batched enrollment edit, then `--admit`

**Analog:** every existing `forms_api` / `FORMS_*` / `forms_reference_*` site. Line numbers are current at HEAD (982 lines). Edit order: all edits in one commit including docs, then `--admit`, then both canonical runs (docs are digest-bound; a doc edit after the final run invalidates it).

| Site (current lines) | Current text | Phase 14 edit |
|---|---|---|
| `:28-29` `CTEST_REQUIRED` | `... "surface_controls", "forms_api"}` | add `"time_mmio_api"` |
| `:55` `ALLOCATION_REQUIRED` | 4 names | add `alloc_ex_constructor`, `alloc_ex_lifecycle`, `private_time_wrap`, `private_vi_stream` (8 total) |
| `:56-64` `FORMS_REQUIRED`, `FORMS_WRONG_RESULT`, `FORMS_REFERENCE*`, two regexes | forms constants | add `TIME_MMIO_REQUIRED` (16 names), `TIME_WRONG_RESULT = "EXPECTED_TIME_WRONG_RESULT observed=3000 expected=2000"`, `TIME_REFERENCE`, `TIME_REFERENCE_C_FILE`, `TIME_REFERENCE_CHECK`/`_SELF_TEST` regexes |
| `:168-186` `docs()` required map | per-doc heading sets | register `docs/homebrew-vi-profile.md` with headings "Scope and non-claims", "Guest time model", "Address windows", "VI register table", "Polled timing", "Project-defined choices and conflicts", "Verification inventory", "Sources"; optional phrase check for "never hardware cycles" and "model_version" in header and doc |
| `:189-222` `docs_controls()` | `controlled` + `all_docs` | add the new doc to `all_docs` and a `controlled` entry (heading-removal control) |
| `:292-354` `run_forms_reference`, `validate_forms_reference`, `forms_reference_controls`, `forms_reference_stage` | forms stage | copy as `time_reference_*` (~45 lines) with own markers; keep the validator-only controls (zero vectors, empty stdout, stderr noise, nonzero exit, extra line, wrong-kind line) and the real mutation runs (changed literal, dropped tag, absent script) |
| `:591-619` `producer_evidence` sources/artifacts | tuples | sources += `src/vi.h`, `tests/time_mmio_api.c`, `tools/time_reference.py`, `docs/homebrew-vi-profile.md`; artifacts += `time_mmio_api` (note: `tools/forms_reference.py` is **not** digest-bound today; binding `time_reference.py` is the stricter RESEARCH choice and needs the matching stale probe below) |
| `:627-657` `producer_evidence_controls` name list | pairs | += `("sources","src/vi.h")`, `("sources","tests/time_mmio_api.c")`, `("sources","tools/time_reference.py")`, `("artifacts","time_mmio_api")` |
| `:685-701` `package_stale_control` `probes` | stale / missing / stale lists | stale += `src/vi.h`, `tests/time_mmio_api.c`, `tools/time_reference.py`, `docs/homebrew-vi-profile.md`; missing-artifact += `time_mmio_api`; stale-artifact += `time_mmio_api` |
| `:730` `mutate_stale` binary tuple | `("surface_api", "compiled_api", "forms_api")` | add `"time_mmio_api"` (otherwise the binary falls through to the comment-append branch, which corrupts an executable differently than intended) |
| `:765-796` `validate_private_build` | `expected = {"gc_test_alloc_fail_at","gc_test_alloc_attempts","gc_test_alloc_outstanding"}`; `name.startswith("gc_test_alloc_")`; header regex `\bgc_test_alloc_\w+\b` | generalize prefix to `gc_test_`, add `gc_test_time_set_ticks`, `gc_test_vi_consistent` to `expected`, regex to `\bgc_test_\w+\b` |
| `:814` `forms_reference = forms_reference_stage()` and `:815` timing key | forms stage call | run the time stage next to it, with its own timing key |
| `:838-839` sanitizer `link_files` tuple | six names | += `time_mmio_api` |
| `:865-868` report validations | `validate_report(forms, FORMS_REQUIRED); report_controls(forms, FORMS_REQUIRED)` | add the `time_mmio_api` equivalent with `TIME_MMIO_REQUIRED`; allocation validation already uses the shared set |
| `:888-891` forms wrong-result block | `run_process([forms_exe, "--wrong-result"], timeout=10, separate_stderr=True)`; rc 42, empty stdout, exact stderr | add the time equivalent |
| `:923-935` receipt dict and `:937-947` PASS lines | `forms_cases`, `forms_reference` and PASS text | add `time_cases`, `time_reference` and one PASS line |

**Report validator behavior to rely on, not edit** (`check.py:417-436`): for a non-HOMEBREW set `keys={"ndebug","cases"}`, `ndebug` must be `true` (the optimized always-on checks), every case has exactly `{"name","checks","status"}`, status `passed`, integer `checks >= 1`, names exact and unique. `report_controls` (`:451-469`) already exercises empty/missing/skipped/duplicate/ndebug-false/zero-check/reordered; nothing new to write for the inventory.

**Do not edit:** `PACKAGE_REQUIRED` (`:30-40`; no new package evidence name in this phase, and `validate_package_receipt` requires `len(evidence)==len(PACKAGE_REQUIRED)`), `REGRESSION_COMMAND` (`:75`), `.planning/config.json`, `.github/workflows/check.yml`.

**Admission:** after the edit, `python3 tools/check.py --build-dir build --admit` rewrites `fixtures/original-sum.json` `source_sha256` (digest of `tools/check.py`, `check.py:110`). Review the diff before committing (explicit maintenance, never an automatic repair; LESSONS "Honest harness and provenance").

---

### `tools/package_check.py` (orchestrator; batch validation)

**Analog:** the `forms` validation lines (`:95-96`):
```python
forms = next(c for c in cases if c.get("name") == "forms_api")
check.validate_report(check.strict_json(forms.findtext("system-out", "")), check.FORMS_REQUIRED)
```
Add the identical two lines for `time_mmio_api` with `check.TIME_MMIO_REQUIRED`. The line `:86` inventory check `{c.get("name") for c in cases} == check.CTEST_REQUIRED` and the allocation validation (`:93-94`, shared `check.ALLOCATION_REQUIRED`) pick up the new sets automatically. Constants at `:34-38` (`*_LINE` consumer strings) are unchanged because the consumer is unchanged.

---

### `docs/homebrew-vi-profile.md` (new) and doc edits (docs; n/a)

**Analog:** `docs/homebrew-profile.md` for section style: plain prose paragraphs, a "Scope" opener that names the exact profile id, hedged "project-defined" wording, `##` headings (the check parses lines beginning with `## `, `check.py:183`), and tables like "Edge dispositions" (`:423-440`, `| Probe | Concrete boundary/check | Limit |`) for the register table and the evidence inventory. Sentence to mirror from `homebrew-profile.md:8-12`: "...Neither proves retail startup nor general GameCube homebrew compatibility."

**Wording rules from CONTEXT/RESEARCH (TIME-03):** ticks are model ticks, never hardware cycles, versioned by `model_version`; no compute-margin or timing-accuracy claim; the cached/uncached aliases hide missing cache flushes (hardware-unverified); no interrupts/SI/audio/GX/PAL/HSR/progressive; every project-defined choice labeled "project-defined"; third-party register layouts re-expressed in project names (YAGCD has no license grant, libogc is zlib/BSD-3, Dolphin is GPL and corroboration only: nothing quoted verbatim, retrieval dates and URLs in "Sources").

**Edits to existing docs (same commit as code; all are digest-bound via `producer_evidence` sources `README.md`, `docs/homebrew-profile.md`, `docs/qualification.md`):**
- `docs/homebrew-profile.md:90-100` time-base paragraph: "stay refused on both profiles" becomes "stay refused on the synthetic and flat profiles; `homebrew-vi-1` implements them" (point to the new doc). `:21-24` ("one cached-address window, without physical/uncached aliases") remains true for the flat profile: add the pointer. `:413-421` "VI and GX prerequisites": note the register map and polled timing now exist for the new profile only.
- `docs/qualification.md`: evidence-inventory table (`:138-158`; the "Measured integer forms" row says the four time-base encodings "are pinned as refused on both profiles; their values are Phase 14 TIME-02" - update), "VI/GX prerequisites" (`:243`), "Local cost and CI" (`:180-223`, the tools/bench.py paragraph is the style for the tick-accounting before/after note).
- `README.md` "Evidence limits" (`:132`).
- `docs/libfuturo-fit.md` stays untouched (Phase 15).

**Prose-only edits with no behavior change:** `tests/forms_api.c:9-11` ("Phase 14 TIME-02 owns their values") and `tools/forms_reference.py:19-20` ("no time-base value semantics (classification only; Phase 14 TIME-02 owns the values)") - stale comments only; the refusal vectors, `derive_time_base` assertions and `forms_time_base_refused` stay as they are (editing them to "accept" would break the byte-identical flat-profile evidence).

---

## Shared Patterns

### Refusal leaves outputs and state untouched (the guard pattern)
**Source:** `src/machine.c:185-191` (`gc_load`), `:220-228` (`gc_load_homebrew`), `:235-245`, `:471-475`
**Apply to:** `gc_create_homebrew_ex`, `gc_read_guest_time`, every MMIO/alias fault
```c
gc_status gc_load_homebrew(gc_machine *m,gc_content_format f,const uint8_t *b,size_t size) {
    if (!m || !b) return GC_INVALID_ARGUMENT;
    if (!homebrew_family(m)) return GC_UNSUPPORTED_CONTENT;
    gc_load_plan plan={0};
    gc_status status=prepare_homebrew(f,b,size,&plan);
    if (status!=GC_OK) return status;
    uint8_t *old=m->plan.payload;
    m->plan=plan; (void)gc_reset(m); gc_owned_free(old); return GC_OK;
}
```
Validate everything, then mutate; assign `*out` only on success; faults record `fault_instruction` and `terminal` only (sticky) and add no time.

### Gate on profile descriptor flags, never on ids
**Source:** `src/machine.c:76` (`homebrew_family`)
**Apply to:** `step()` TB decode, accessor slow paths, advance slicing, queries
Read `m->timed` / `m->windows`; compare ids only in option validation and the descriptor table.

### Bounds before pointer formation; modular 32-bit address arithmetic
**Source:** `src/machine.c:52-56` (`mapped`), `:255,349,371` (EA = `base + signed_immediate(word)` in `uint32_t`)
**Apply to:** `alias_offset`, MMIO window decode, fetch alias, VI register index lookup

### Named JSON inventory plus wrong-result control for every new CTest executable
**Source:** `tests/forms_api.c:1006-1056`; validators `tools/check.py:417-436, 451-469, 472-476, 888-891`
**Apply to:** `tests/time_mmio_api.c`, new allocation cases (`allocation_api` inventory check at `check.py:865-866`)

### Independent oracle with `ref:` tags and mutation self-tests
**Source:** `tools/forms_reference.py` + `tools/check.py:292-354`
**Apply to:** `tools/time_reference.py` and `tests/time_mmio_api.c`
Expected values come from the broadcast standard, the ISA and the manuals, never from emulator output; the second source for the clocks and VI offsets is cited in docs (RESEARCH 1a/1b).

### Deterministic seeded generator for fuzz/campaign cases
**Source:** `tests/native_api.c:295-299` (`next_input`), `tests/homebrew_api.c:363-370` (`random_input`, seed `0x5ec0b1e3`)
**Apply to:** `mmio_stream_fuzz` and `private_vi_stream`

### Private test seam exists only in the `GC_TEST_ALLOCATIONS` variant
**Source:** `src/machine.c:5-35`, `src/test_alloc.h`, `CMakeLists.txt:109-115, 124`, `tools/check.py:765-796`
**Apply to:** `gc_test_time_set_ticks`, `gc_test_vi_consistent`; the normal `libgamecubicle.a` must export none of them and the public header must not mention them. Exports today: 16 `T` symbols; after Phase 14 exactly 18 (`gc_create_homebrew_ex`, `gc_read_guest_time`) because `vi.h` is static (RESEARCH 3.3).

### One-shot enrollment, then explicit `--admit`
**Source:** `tools/check.py` sites in the table above; `CMakeLists.txt:97-102, 135-143`; LESSONS "Original container loading" and "Honest harness and provenance"
**Apply to:** plan 14-05 only; earlier plans build the executable and run it directly (`cmake --build build --target time_mmio_api && ./build/time_mmio_api`) without `add_test`.

### Pre-change baseline for normalized comparison
**Source:** Phase 13 plan 13-01 (`build-phase13-baseline/`, gitignored; `.gitignore` already ignores `build-*/`)
**Apply to:** capture `build-phase14-baseline/` before the first code edit; compare normalized canonical reports afterwards (equal apart from timings, added case counts and the archive digest).

## No Analog Found

Files or sub-mechanisms with no close in-repo match (planner uses RESEARCH.md for these):

| File / mechanism | Role | Data Flow | Reason |
|------------------|------|-----------|--------|
| Size-prefixed public structs (`gc_create_options`, `gc_guest_time` with `struct_size`) | public API | request-response | No `struct_size` anywhere in the repo; contract text in RESEARCH 3.1. |
| 64-bit public fields (`ticks`, `timebase`) and `uint64_t` in the core | public API / core | n/a | No `uint64_t` in `include/` or `src/` today; the `(uint64_t)` casts before `* 3` and `/ 12` are in RESEARCH 2.2/Pitfall 3. |
| Slice-to-deadline loop (one scalar `next_tick`) | core | event-driven | No scheduler exists; RESEARCH 2.2 prototype was compiled and benchmarked in a scratch tree. |
| MMIO device decode and the VI register descriptor table | bus / device | request-response | The only device-like code is the DOL/ELF loader; table contents come from the cited register sources (RESEARCH 1b conflict log C1-C12). |
| `_Static_assert` in library source | core | n/a | Only in tests (`surface_api.c:228`, `homebrew_api.c:29`); valid C17. |
| Exact-rational derivation (`fractions.Fraction`) | host tool | transform | `forms_reference.py` uses plain ints; RESEARCH "Code Examples" gives the NTSC 9/572 MHz derivation. |
| Embedded fixed-size device state in `struct gc_machine` | core | n/a | Existing struct holds only RAM, plan, registers, LR/CTR; add `uint64_t ticks; gc_vi vi;` inline (no new allocation) so the 3-attempt allocation inventory holds. |

## Metadata

**Analog search scope:** `include/`, `src/`, `tests/`, `tools/`, `CMakeLists.txt`, `consumer/`, `docs/`, `README.md`, `fixtures/vi-probe/` (read for the draft guest only), `.github/workflows/`, `.planning/LESSONS.md`, `.planning/phases/13-seams-benchmark-and-measured-forms/` (patterns/benchmark format).
**Files scanned:** about 30 read in whole or by range (full reads: `src/machine.c`, `include/gamecubicle/gamecubicle.h`, `src/load_plan.h`, `src/test_alloc.h`, `tests/allocation_api.c`, `tests/homebrew_support.h`, `CMakeLists.txt`; targeted reads: `tests/forms_api.c`, `tools/forms_reference.py`, `tools/check.py`, `tools/package_check.py`, `tests/native_api.c`, `tests/homebrew_api.c`, `tests/surface_api.c`, docs); every named analog confirmed with `git ls-files`.
**Pattern extraction date:** 2026-11-24
