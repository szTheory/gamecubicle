# Phase 14: Guest time, address windows and polled VI timing - Context

**Gathered:** 2026-11-24
**Status:** Ready for planning

<domain>
## Phase Boundary

TIME-01..03, MMIO-01..02, VI-01..02. A new additive homebrew profile gives a guest a deterministic
model clock readable through the time base, cached/uncached/hardware address windows, and a
guest-programmable VI register file whose polled DPV/DI behavior follows closed-form NTSC arithmetic.
Field-end XFB latch, the raw frame API, the original double-buffering guest and installed-consumer
proof are Phase 15. No interrupt delivery, no SI/audio/GX, no PAL, no cache or MMU model.

</domain>

<decisions>
## Implementation Decisions

### Public API and profile (adopted from the owner-authorized v0.5 synthesis and adversarial review)
- New profile id `GC_PROFILE_HOMEBREW_VI` (appended to `gc_profile_id`), name string `"homebrew-vi-1"`; created through `gc_create_homebrew_ex(const gc_create_options*, content, size, gc_machine **out)` with options `{size_t struct_size; uint32_t flags /*must be 0*/; gc_profile_id profile; gc_content_format format;}`; existing constructors keep today's behavior; `gc_load_homebrew` accepts both homebrew profiles — **Reversibility:** one-way — public header names/layout become a published contract; adopted as one coherent set under the owner's standing synthesis authority (AUTONOMY.md), rejected alternatives `GC_PROFILE_HOMEBREW_TIMED`, `gc_create_homebrew_profile`
- `gc_read_guest_time(const gc_machine*, gc_guest_time*)` with `{uint32_t struct_size; uint32_t ticks_per_second; uint32_t ticks_per_retired; uint32_t model_version; uint64_t ticks; uint64_t timebase;}`; refused (outputs untouched) on profiles without `GC_CAP_GUEST_TIME` — **Reversibility:** one-way — published struct layout; `gc_read_time`/`gc_query_time_info` rejected
- Capabilities `GC_CAP_GUEST_TIME` = 2048 and `GC_CAP_MMIO` = 4096 appear only on the new profile (new profile reports 1543|2048|4096 = 7687 in this phase; `GC_CAP_VIDEO` 32 arrives in Phase 15 making 7719); synthetic stays 7 and homebrew 1543 — **Reversibility:** one-way — capability bit values are a published contract
- `gc_advance`, `GC_MAX_BUDGET` (4096), `gc_progress`, `gc_registers` and all existing enum values are unchanged; no `gc_advance_ex`, no `max_ticks`, no new `gc_stop` — **Reversibility:** one-way — contract pinned by existing tests
### Time model
- Ticks are a deterministic, versioned model of retired work, never hardware cycles: `ticks += K` per retired instruction with one constant `K = 3`, `model_version = 1`, `ticks_per_second = 486000000` (core clock); K<=3 is the pinned invariant so `K * GC_MAX_BUDGET < 15,444` (one VI half-line) and at most one VI deadline can fall inside one advance call — **Reversibility:** costly — K and the version are observable in goldens; changing K bumps `model_version` and every time-derived expectation. K=3 chosen so real-time needs 162 MIPS against the measured 355 MIPS advance-only baseline; K is arbitrary and docs say so
- Time base (TBL/TBU) = floor(ticks / 12) (40.5 MHz) — core clock 486 MHz, bus 162 MHz, time base = bus/4 — to be re-verified against a second source before the spec freezes; both spellings are accepted (`mfspr` XO 339 SPR 268/269 and `mftb` XO 371, per Phase 13), reads only, no time-base writes, no decrementer, no `mtspr` beyond existing LR/CTR — **Reversibility:** costly — divisor is observable; to be confirmed in research
- Ticks and time-base are 64-bit internally; TBL wraps at 32 bits; TBU is the high word — closed-form vectors including a wrap case
### Address windows and MMIO (new profile only)
- Cached `0x80000000` and uncached `0xC0000000` windows are coherent aliases of the 24 MiB RAM (physical 0..0x017FFFFF); hardware window `0xCC000000..0xCC00FFFF` is MMIO; everything else, including instruction fetch outside RAM, faults with existing `GC_MEMORY_FAULT`/`GC_FETCH_FAULT` semantics; the flat profile still faults at `0xCC000000` and is unchanged — **Reversibility:** costly — documented address map; the aliases hide missing cache flushes (docs say hardware-unverified)
- Only the VI register block (`0xCC002000` plus the VI register span) is mapped in this phase; other hardware offsets fault until their device exists; MMIO is reached only by guest loads/stores through the Phase 13 slow path, never by `gc_read_memory` (which keeps refusing the window with the caller buffer untouched and has no side effects) — **Reversibility:** costly — device map grows additively
- Access widths: 16-bit native for VI registers; a 32-bit access is two sequential 16-bit accesses in a project-defined order (higher-address-register second, read order observable and documented); 8-bit and misaligned VI accesses fault; project-defined, labeled as such
### VI register file and polled timing
- A literal register table written in project names and words (offsets, widths, reset values, bit meaning) cross-checked against a second independent source beyond the community register document (libogc video code that ran on hardware, read-only study; its and the community document's licenses are verified before anything is quoted); facts only, no verbatim layout or macros
- NTSC interlaced only: half-line = 429 sample periods x 36 ticks = 15,444 ticks; field = 525 half-lines = 8,108,100 ticks; frame = 1050 half-lines; 59.94 Hz anchor (486e6 x 1001 / 60000) — closed-form oracles independent of any emulator; DPV = 1 + half-line / 2 style position register and DI0..3 INT bits set at the VCT/HCT-derived tick, cleared by writing 0; no interrupt delivery
- Reset: VI disabled (DCR ENB = 0), registers at project-defined reset values labeled "project-defined" (no IPL claim); register writes take effect at the next field start for timing purposes (documented deviation), read back as written; field and frame counters are internal and observable only through polled registers and `gc_read_guest_time`
- Guest misprogramming (zero lines/periods, out-of-range values) never divides by zero or reads out of bounds; it yields a deterministic documented state
### Verification stance
- Hand-assembled guest word programs (no producer needed in this phase) drive time-base reads, window aliasing, MMIO width matrices and DPV/DI polling; split-invariance property across budgets 1, 17, 4096; allocation-failure inventory extended for the new constructor (index cap 16 in the test hook is raised only if needed); MMIO/VI write-stream fuzz seam with invariants; negative controls for wrong K, wrong divisor, skipped/duplicated event, alias write lost, misaligned/wrong-width access
### Decided autonomously
- [Time] Q: "Where does the VI evaluate time" → Selected: "Either lazily as a pure function of ticks with a last-clear marker, or with one deadline scalar; observable behavior identical and pinned by split-invariance tests" — internal data structure, behavior fixed by tests
- [MMIO] Q: "Table layout for registers" → Selected: "a static array of {offset,width,reset,read-mask,write-mask} descriptors plus a switch for side effects" — internal, replaceable
- [Seams] Q: "Hook into the Phase 13 slow path" → Selected: "replace the refusing `mem_*_slow` stubs for the new profile only; fast RAM path unchanged" — Phase 13 seam designed for this
- [Verification] Q: "Fixture style for this phase" → Selected: "hand-assembled words in tests (as native/homebrew tests do), a retained producer-built guest is Phase 15" — avoids a producer dependency and a new admission before it is needed
- [Process] Q: "New profile test file split" → Selected: "new `tests/time_mmio_api.c`-style executable enrolled once in `CTEST_REQUIRED`/`check.py` with a single admission refresh" — follows the Phase 13 enrollment pattern

### Claude's Discretion
Internal names, file/function layout in `src/machine.c` (a new `src/vi.c`/private header is acceptable if it keeps the single-translation-unit build simple), exact reset values where no source exists (labeled project-defined), exact error-status choice for refused `gc_read_guest_time` calls consistent with `gc_require_capabilities` precedent, number of test cases beyond the required matrix.

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- Phase 13 seams in `src/machine.c`: `mem_read16/32`, `mem_write8/16/32`, `mem_probe`, non-inlined slow paths, one `homebrew_family` predicate, 12 implemented forms (andi., stbx, cmpl, subf, or, lwzux, sync, eieio, dcbf, stb, lhz, sth)
- `tests/forms_api.c`, `tests/homebrew_support.h` (in-test ELF/DOL builders), `tests/allocation_api.c` (allocation-failure inventory, index cap 16), `tests/native_api.c`
- `tools/check.py` canonical gate with named inventories, one `--admit` refresh pattern; `tools/forms_reference.py` independent derivation pattern; `tools/bench.py` local benchmark (use for before/after cost of per-instruction tick accounting)
- Probe evidence: `fixtures/vi-probe/` draft guest shows the register-access forms Phase 15 will need; time-base words refused today and pinned as vectors

### Established Patterns
- Additive public API only (new struct/enum/function, size-prefixed output structs, refusals leave outputs and state unchanged); capability bits static per profile; documented project-defined deviations; independent literal oracles with provenance; exact named test inventories with wrong-result controls

### Integration Points
- `gc_advance` loop (tick accounting per retirement), `step()` time-base `mfspr`/`mftb` cases (currently refused), `gc_create_homebrew_ex`, `gc_query_profile`/`gc_query_capabilities`/`gc_destroy`/`gc_load_homebrew` (third-profile sites), `docs/homebrew-profile.md`, `docs/qualification.md`, `docs/libfuturo-fit.md` (Phase 15)

</code_context>

<specifics>
## Specific Ideas

Closed-form anchors that need no emulator: half-line 15,444 ticks, field 8,108,100 ticks, frame 16,216,200 ticks;
K=3 gives 2,702,700 retired instructions per field (about 660 `gc_advance` calls at the 4096 cap).
libogc's NTSC interlaced table (EQU 6, ACV 240, PRB 24/25, PSB 3/2, HLW 429) sums to 525 half-lines per
field and is the independent cross-check for the arithmetic. The phase should measure advance cost before
and after per-instruction tick accounting with `tools/bench.py` (local only, non-gating) and hold the
regression within the plan's stated tolerance.

</specifics>

<deferred>
## Deferred Ideas

Interrupt/exception delivery, decrementer, general event queue, PAL/other regions, HSR scaling, progressive/54 MHz,
light-gun latches, per-half-line scanout, field-end latch and frame API (Phase 15), SI/GX/audio (later milestones).

</deferred>
