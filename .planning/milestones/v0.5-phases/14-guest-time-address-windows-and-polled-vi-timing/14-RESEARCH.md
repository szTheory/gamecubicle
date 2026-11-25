# Phase 14: Guest time, address windows and polled VI timing - Research

**Researched:** 2026-11-24
**Domain:** deterministic model clock, cached/uncached/hardware address windows and a guest-programmable, polled VI register file in a portable C17 PowerPC interpreter
**Confidence:** HIGH for time-base and NTSC arithmetic and for VI register offsets/widths (three independent-enough sources agree); MEDIUM for behavior only community sources describe (INT/DPV semantics, DPH, XFB bit details); LOW (explicitly project-defined) for reset values, latch points and edge behavior

**Provenance tags used below.** `[VERIFIED: path:lines]` = opened and read in this session (in-repo values are quoted verbatim beside the claim); `[CITED: url]` = read in this session from a public document or source file; `[MEASURED: ...]` = produced by a local run in this session; `[INFERENCE]` = derived by me from cited/verified facts, derivation shown; `[ASSUMED]` = recalled or unverified, repeated in the Assumptions Log. Third-party register layouts are re-expressed in project names; no third-party text or macros are copied.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Public API and profile (adopted from the owner-authorized v0.5 synthesis and adversarial review)
- New profile id `GC_PROFILE_HOMEBREW_VI` (appended to `gc_profile_id`), name string `"homebrew-vi-1"`; created through `gc_create_homebrew_ex(const gc_create_options*, content, size, gc_machine **out)` with options `{size_t struct_size; uint32_t flags /*must be 0*/; gc_profile_id profile; gc_content_format format;}`; existing constructors keep today's behavior; `gc_load_homebrew` accepts both homebrew profiles — **Reversibility:** one-way — public header names/layout become a published contract; adopted as one coherent set under the owner's standing synthesis authority (AUTONOMY.md), rejected alternatives `GC_PROFILE_HOMEBREW_TIMED`, `gc_create_homebrew_profile`
- `gc_read_guest_time(const gc_machine*, gc_guest_time*)` with `{uint32_t struct_size; uint32_t ticks_per_second; uint32_t ticks_per_retired; uint32_t model_version; uint64_t ticks; uint64_t timebase;}`; refused (outputs untouched) on profiles without `GC_CAP_GUEST_TIME` — **Reversibility:** one-way — published struct layout; `gc_read_time`/`gc_query_time_info` rejected
- Capabilities `GC_CAP_GUEST_TIME` = 2048 and `GC_CAP_MMIO` = 4096 appear only on the new profile (new profile reports 1543|2048|4096 = 7687 in this phase; `GC_CAP_VIDEO` 32 arrives in Phase 15 making 7719); synthetic stays 7 and homebrew 1543 — **Reversibility:** one-way — capability bit values are a published contract
- `gc_advance`, `GC_MAX_BUDGET` (4096), `gc_progress`, `gc_registers` and all existing enum values are unchanged; no `gc_advance_ex`, no `max_ticks`, no new `gc_stop` — **Reversibility:** one-way — contract pinned by existing tests

#### Time model
- Ticks are a deterministic, versioned model of retired work, never hardware cycles: `ticks += K` per retired instruction with one constant `K = 3`, `model_version = 1`, `ticks_per_second = 486000000` (core clock); K<=3 is the pinned invariant so `K * GC_MAX_BUDGET < 15,444` (one VI half-line) and at most one VI deadline can fall inside one advance call — **Reversibility:** costly — K and the version are observable in goldens; changing K bumps `model_version` and every time-derived expectation. K=3 chosen so real-time needs 162 MIPS against the measured 355 MIPS advance-only baseline; K is arbitrary and docs say so
- Time base (TBL/TBU) = floor(ticks / 12) (40.5 MHz) — core clock 486 MHz, bus 162 MHz, time base = bus/4 — to be re-verified against a second source before the spec freezes; both spellings are accepted (`mfspr` XO 339 SPR 268/269 and `mftb` XO 371, per Phase 13), reads only, no time-base writes, no decrementer, no `mtspr` beyond existing LR/CTR — **Reversibility:** costly — divisor is observable; to be confirmed in research
- Ticks and time-base are 64-bit internally; TBL wraps at 32 bits; TBU is the high word — closed-form vectors including a wrap case

#### Address windows and MMIO (new profile only)
- Cached `0x80000000` and uncached `0xC0000000` windows are coherent aliases of the 24 MiB RAM (physical 0..0x017FFFFF); hardware window `0xCC000000..0xCC00FFFF` is MMIO; everything else, including instruction fetch outside RAM, faults with existing `GC_MEMORY_FAULT`/`GC_FETCH_FAULT` semantics; the flat profile still faults at `0xCC000000` and is unchanged — **Reversibility:** costly — documented address map; the aliases hide missing cache flushes (docs say hardware-unverified)
- Only the VI register block (`0xCC002000` plus the VI register span) is mapped in this phase; other hardware offsets fault until their device exists; MMIO is reached only by guest loads/stores through the Phase 13 slow path, never by `gc_read_memory` (which keeps refusing the window with the caller buffer untouched and has no side effects) — **Reversibility:** costly — device map grows additively
- Access widths: 16-bit native for VI registers; a 32-bit access is two sequential 16-bit accesses in a project-defined order (higher-address-register second, read order observable and documented); 8-bit and misaligned VI accesses fault; project-defined, labeled as such

#### VI register file and polled timing
- A literal register table written in project names and words (offsets, widths, reset values, bit meaning) cross-checked against a second independent source beyond the community register document (libogc video code that ran on hardware, read-only study; its and the community document's licenses are verified before anything is quoted); facts only, no verbatim layout or macros
- NTSC interlaced only: half-line = 429 sample periods x 36 ticks = 15,444 ticks; field = 525 half-lines = 8,108,100 ticks; frame = 1050 half-lines; 59.94 Hz anchor (486e6 x 1001 / 60000) — closed-form oracles independent of any emulator; DPV = 1 + half-line / 2 style position register and DI0..3 INT bits set at the VCT/HCT-derived tick, cleared by writing 0; no interrupt delivery
- Reset: VI disabled (DCR ENB = 0), registers at project-defined reset values labeled "project-defined" (no IPL claim); register writes take effect at the next field start for timing purposes (documented deviation), read back as written; field and frame counters are internal and observable only through polled registers and `gc_read_guest_time`
- Guest misprogramming (zero lines/periods, out-of-range values) never divides by zero or reads out of bounds; it yields a deterministic documented state

#### Verification stance
- Hand-assembled guest word programs (no producer needed in this phase) drive time-base reads, window aliasing, MMIO width matrices and DPV/DI polling; split-invariance property across budgets 1, 17, 4096; allocation-failure inventory extended for the new constructor (index cap 16 in the test hook is raised only if needed); MMIO/VI write-stream fuzz seam with invariants; negative controls for wrong K, wrong divisor, skipped/duplicated event, alias write lost, misaligned/wrong-width access

#### Decided autonomously
- [Time] Q: "Where does the VI evaluate time" → Selected: "Either lazily as a pure function of ticks with a last-clear marker, or with one deadline scalar; observable behavior identical and pinned by split-invariance tests" — internal data structure, behavior fixed by tests
- [MMIO] Q: "Table layout for registers" → Selected: "a static array of {offset,width,reset,read-mask,write-mask} descriptors plus a switch for side effects" — internal, replaceable
- [Seams] Q: "Hook into the Phase 13 slow path" → Selected: "replace the refusing `mem_*_slow` stubs for the new profile only; fast RAM path unchanged" — Phase 13 seam designed for this
- [Verification] Q: "Fixture style for this phase" → Selected: "hand-assembled words in tests (as native/homebrew tests do), a retained producer-built guest is Phase 15" — avoids a producer dependency and a new admission before it is needed
- [Process] Q: "New profile test file split" → Selected: "new `tests/time_mmio_api.c`-style executable enrolled once in `CTEST_REQUIRED`/`check.py` with a single admission refresh" — follows the Phase 13 enrollment pattern

### Claude's Discretion
Internal names, file/function layout in `src/machine.c` (a new `src/vi.c`/private header is acceptable if it keeps the single-translation-unit build simple), exact reset values where no source exists (labeled project-defined), exact error-status choice for refused `gc_read_guest_time` calls consistent with `gc_require_capabilities` precedent, number of test cases beyond the required matrix.

### Deferred Ideas (OUT OF SCOPE)
Interrupt/exception delivery, decrementer, general event queue, PAL/other regions, HSR scaling, progressive/54 MHz,
light-gun latches, per-half-line scanout, field-end latch and frame API (Phase 15), SI/GX/audio (later milestones).
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| TIME-01 | New additive profile, u64 model ticks, fixed versioned K<=3, `gc_read_guest_time`; `gc_advance`/`GC_MAX_BUDGET`/existing profiles unchanged | Profile-site inventory and descriptor-table design (Code Design 1-3); single-loop advance with unconditional `m->ticks += 3` measured at 0-3% cost; header text (Code Examples 1); `gc_read_guest_time` refusal order |
| TIME-02 | `mftb`/TBL/TBU read the model clock, closed-form values incl. 32-bit wrap, identical across budgets 1/17/4096; both spellings accepted | Three-source agreement on 486/162/40.5 MHz and TB = floor(ticks/12) = floor(retired/4); both encodings and exact words; private wrap seam (TBL wrap is 17,179,869,184 retired instructions away); split-invariance method |
| TIME-03 | Docs and API state ticks are not cycles, carry a model version, no compute-margin/timing-accuracy claim | Header/doc wording, docs-inventory and phrase check, mapped to Validation Architecture |
| MMIO-01 | Cached/uncached aliases and the 0xCC000000 window; unmapped/misaligned/wrong-width fault; flat profile still faults | Accessor design that leaves the RAM fast path untouched; alias/fetch/inspector rules; width/alignment/atomicity matrix; flat-profile controls |
| MMIO-02 | `GC_CAP_GUEST_TIME` 2048 and `GC_CAP_MMIO` 4096 only on the new profile; synthetic 7 and homebrew 1543 unchanged | Capability arithmetic 1543+2048+4096 = 7687; list of existing pins that stay valid; new-test regression of 7 and 1543 |
| VI-01 | Literal register table, second independent source, project names and words | Literal 34-halfword register table in project names, evidence-tier column, 12-entry conflict log, license findings |
| VI-02 | DPV/DI polling follows closed-form NTSC arithmetic, split-invariant, at most one VI deadline per call | Closed-form timing spec (36-tick sample, 15,444 half-line, 525/1050 identities from the broadcast standard), slice-to-deadline loop, half-line clamp that makes "one deadline per call" true, hand-derived poll examples |
</phase_requirements>

## Project Constraints (from CLAUDE.md / AGENTS.md)

- Portable C core; one deterministic machine behind a native interface; guest time, input, content and durable writes stay outside; physical devices and host clocks never enter the core. [VERIFIED: AGENTS.md]
- Treat guest/container/firmware inputs as bounded untrusted data; no protected firmware, games, SDKs or raw saves; fixture/generated-byte provenance and independent expected-result ancestry are admitted separately. [VERIFIED: AGENTS.md]
- Do not confuse retired instructions with hardware cycles or a host framebuffer with GX emulation; distinguish synthetic direct entry from DOL/ELF loading, IPL HLE and real boot - none proves another. [VERIFIED: AGENTS.md]
- Public artifacts are self-contained with public citations; no personal paths, private workspace history or identifying business information; sibling projects read-only. [VERIFIED: AGENTS.md]
- AUTONOMY.md: automatic adoption of supported reversible choices; automate meaningful verification early with negative controls and explicit inventories; background/headless runs; canonical gate `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers`; prefer small flat dependencies and copied/owned mechanisms; separate owner decisions, proposals, code observations, unknowns; publication/license/hardware stay owner gates. [VERIFIED: .planning/AUTONOMY.md]
- LESSONS.md rules that bind this phase: enroll a new test target in the canonical gate with one batched edit plus the explicit `--admit` re-admission; `tools/check.py` binds public docs into freshness digests so docs are committed before the phase-close gate run; derive expected values independently with a two-way check; pin neighbouring encodings as refused; keep a gitignored pre-change baseline for normalized comparison; measure before inferring a performance cause. [VERIFIED: .planning/LESSONS.md]

## Summary

Phase 14 adds one third profile (`homebrew-vi-1`) on top of the Phase 13 seams: a model clock (`ticks += 3` per retired instruction, time base = ticks/12 = retired/4), coherent cached/uncached RAM aliases plus a 64 KiB hardware window whose only device is the VI register block, and a lazily-defined but eagerly-maintained VI beam whose DPV/DI state is a pure function of ticks. Everything the CONTEXT left to verification was checked against primary sources fetched this session: the 486 MHz core, 162 MHz bus and bus/4 time base agree across three independent-enough sources (libogc's `tuxedo/ppc/clock.h`, Dolphin's `SystemTimers`, the MPC750 manual); every VI offset, width and the bit positions the minimal register set needs agree between the community document (YAGCD) and libogc's hardware-run `video.c`, with Dolphin as a third corroboration; the NTSC half-line, field and frame arithmetic is reproducible exactly from the broadcast standard (line rate 2 x 3.579545 MHz / 455 = 9/572 MHz gives exactly 30,888 ticks per line at 486 MHz), independent of every emulator constant except the clock itself. No blocker was found; no locked decision needs to change.

The decisions the planner must carry beyond CONTEXT (all inside Claude's Discretion or "deterministic documented state"): (1) maintain the VI eagerly with a slice-to-deadline loop inside the **single** existing `gc_advance` loop (measured 0-3% on the long RAM workload; a duplicated second `step()` call site measured +23% from lost inlining, so do not duplicate the loop) - this also gives Phase 15 an exact field-end latch point; (2) clamp the guest-programmed half-line width to [342, 511] samples (fallback 429) because the "at most one VI deadline per call" claim is only true while a half-line exceeds `K * GC_MAX_BUDGET` = 12,288 ticks, i.e. HLW >= 342; (3) existing `tests/forms_api.c` time-base pins **do not change** (the flat and synthetic profiles stay refusing; only comments and docs go stale); (4) keep VI code in a private static header `src/vi.h` (like `src/load_plan.h`), which adds no exported symbol and no CMake source-list edit; (5) the TBL wrap and VI invariants need a private test seam compiled only into the existing `gamecubicle_alloc_test` variant, exercised from extended `allocation_api` cases.

**Primary recommendation:** Build in five sequential plans (API/profile/time, windows + VI register file, polled timing, independent reference + remaining inventories, one-shot enrollment + docs + close). Define time as `ticks` = 3 x retired observed at instruction start, run the VI as a half-line deadline scalar processed exactly when `ticks >= next_tick`, keep the RAM fast path byte-for-byte, and make the independent oracle a stdlib Python derivation (`tools/time_reference.py`) that tag-checks the literals in `tests/time_mmio_api.c`, exactly like `tools/forms_reference.py`.

## Architectural Responsibility Map

Tiers for this emulator (no browser/CDN tiers apply): public native API, core CPU interpreter, bus/address decode, VI device, model clock, host (outside the core).

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Profile selection, options validation, capability bits, `gc_read_guest_time` | Public native API (header + `machine.c` wrappers) | - | One-way published contract; static per profile; refusals leave outputs untouched |
| Model tick accounting (`ticks += 3`) | Core interpreter (`gc_advance` loop) | Model clock (`m->ticks`) | Time is a function of retired work only; no host clock, no cycles |
| Time-base reads (`mfspr`/`mftb` 268/269) | Core interpreter (`step()`) | Model clock | Pure read of `ticks/12`; instruction observes ticks accumulated before it |
| Cached/uncached alias, instruction fetch, `dcbf` probe | Bus/address decode (`mem_*` slow path, fetch miss path) | - | RAM fast path unchanged; aliases only on the miss path |
| Hardware window decode and 16/32-bit access rules | Bus/address decode | VI device | Decode and width/alignment/atomicity live in `machine.c`; device sees only 16-bit halves |
| VI register file, masks, reset, INT write rules | VI device (`src/vi.h`) | - | Descriptor table plus the DI-high write special case |
| Beam position, field/half-line latching, DI compare | VI device driven by the advance loop's slice deadline | Model clock | Beam is a function of ticks; maintained eagerly so Phase 15 can latch at the exact boundary |
| Frame latch, `gc_read_video`, XFB scanout | **Phase 15** | - | Out of scope here; the field-end hook is the only handoff |
| Interrupt delivery, DEC, MSR | none (deferred) | - | Polling guests only |
| Wall-clock pacing, input, presentation | Host (outside core) | - | AGENTS.md boundary |

## Primary-Source Verification (task item 1)

All fetched 2026-11-24. External source text was read from local copies; nothing is vendored.

### 1a. Clocks, time base, reset values, user-mode reads

| Fact | Sources | Verdict |
|------|---------|---------|
| GameCube core clock 486,000,000 Hz, bus 162,000,000 Hz, time-base clock = bus/4 = 40,500,000 Hz (TB tick = 12 core ticks) | `PPC_BUS_CLOCK 162000000`, `PPC_CORE_CLOCK 486000000`, `PPC_TIMER_CLOCK (PPC_BUS_CLOCK/4)` under `__gamecube__` [CITED: https://raw.githubusercontent.com/devkitPro/libogc/master/gc/tuxedo/ppc/clock.h, SPDX Zlib]; `m_cpu_core_clock = 486000000u` [CITED: https://raw.githubusercontent.com/dolphin-emu/dolphin/master/Source/Core/Core/HW/SystemTimers.cpp:233] and `TIMER_RATIO = 12` [CITED: .../SystemTimers.h:41]; "time base is incremented at a speed that is one-fourth the speed of the bus clock" [CITED: MPC750UM (https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf, copy sha256 52dd11e0304b42f4ee0a2b108902c1ef9a290673f37521d0eae1ba210f2806be), section 2.3.5.1 and errata text for 2.1.1] | **Agree.** 486/12 = 40.5 MHz exactly [INFERENCE]. |
| Nintendo's public page says CPU "485 MHz" and bus "162 MHz clock" | [CITED: https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html] | **Soft conflict**: 485 vs 486. 486 = 3 x 162 matches libogc and Dolphin; 485 is a marketing rounding [INFERENCE]. Use 486; docs cite both. |
| Gekko TB follows the MPC750 definition | Gekko's own manual is not public; libogc's `gettick()` = `PPCMftb()` and its tick conversions all use `PPC_BUS_CLOCK/4` [CITED: libogc lwp_watchdog.h, clock.h] | Treated as true; the claim "Gekko = 750 for TB" is [ASSUMED] (A1) |
| Reset values | TBU/TBL = 0 and DEC = 0xFFFF_FFFF at hard reset [CITED: MPC750UM Table 2-19]; Dolphin sets DEC = 0xFFFFFFFF [CITED: Dolphin PowerPC.cpp:194] but seeds TB from an emulated RTC [CITED: SystemTimers.cpp `Init`] | Project: **TB = 0 at `gc_reset`/`gc_load_homebrew`** (project-defined; a real console's value after IPL is not claimed). DEC not modeled (deferred). |
| TB readable in user mode via `mftb` or `mfspr` with TBR 268 (TBL) / 269 (TBU); TB writes only via supervisor `mtspr` 284/285 | MPC750UM Table 2-48 note 2 and section 2.3.5.1 [CITED] | Phase 14: read-only; SPR 284/285 reads, `mtspr` to any TB number: refused. |
| `mftb` XO 371 vs `mfspr` XO 339: hardware ignores the difference | "the MPC750 ignores the extended opcode differences between mftb and mfspr by ignoring bit 25 and treating both instructions identically" [CITED: MPC750UM 2.3.5.1] | Accept both (matches the pinned compiler, which emitted `mfspr` XO 339 SPR 268 [VERIFIED: .planning/LESSONS.md Phase 13]). Invalid TBR on hardware is an illegal-type program exception [CITED: MPC750UM exceptions text]; here it is `GC_UNSUPPORTED`. |
| Exact words (rD = r3) | `mfspr 3,268` 0x7C6C42A6, `mfspr 3,269` 0x7C6D42A6, `mftb 3,268` 0x7C6C42E6, `mftb 3,269` 0x7C6D42E6 — pinned in `tests/forms_api.c:851-860` [VERIFIED] and re-derived here with `xfx_form` swapped halves [MEASURED: scratch Python, matches]. The pinned producer's own words use rD r0/r30: 0x7C0C42A6 and 0x7FCC42A6 [VERIFIED: docs/homebrew-profile.md:95]. | Decode must be rD-agnostic (mask `0xFC0007FF`), not word-exact. |

### 1b. VI registers: cross-check and conflict log

Sources: YAGCD chapter 5 section 5.3 [CITED: https://hitmen.c02.at/files/yagcd/yagcd/chap5.html, last modified 2006-12-23 per its index] (A); libogc `video.c` [CITED: https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/video.c] (B, code that ran on hardware, indexes `_viReg` as `u16` from base 0xCC002000, so index x 2 = byte offset); Dolphin `VideoInterface.cpp/.h` [CITED: .../Core/HW/VideoInterface.cpp, .h] (C, implementation not hardware truth; GPL-2.0-or-later). Bit numbers below are LSB = 0.

**Agreement (offsets/widths/fields):** every register in the minimal set sits at the same offset and with the same field positions in A, B and C, except the items in the conflict log. libogc touches every minimal-set register except the low halves of DI2/DI3. Examples of independent confirmation: libogc writes `(hcs<<8)|hce` to index 2 and `hlw` to index 3 (HTR0 high/low); `(hbs640<<1)` to index 4 and `(hbe640<<7)|hsy` to index 5 (HTR1); `psb` to index 6 and `prb` to index 7 (VTO), indexes 8/9 (VTE); `(tmp<<4)&~0x0f | equ` into index 0 (VTR, tmp = active lines per field); mode `<<8 | interlace<<2 | 1` into index 1 (DCR: FMT at 8-9, NIN at 2, ENB at 0, RST pulse 0x02); 0x1000 | (nhlines/2+1) into index 24 (DI0 high: ENB bit 12 of the half = bit 28, VCT in the low bits), `hlw+1` into 25 (HCT); INT acknowledged by writing the value with 0x8000 cleared (INT = bit 15 of the high half = bit 31); `(wpl<<8)|std` into index 36 (offset 0x48); `0x100` or `0x1000|step` into index 37 (offset 0x4A). YAGCD's NTSC default column equals libogc's init-derived values for VTR 0x0F06, HTR0 0x476901AD, HTR1 0x02EA5140, VTO 0x00030018, VTE 0x00020019, BBEI 0x410C410C, BBOI 0x40ED40ED, DI0 0x110701AE, DI1 0x10010001 [MEASURED: decoded in scratch Python against libogc's table values].

**Conflict log** (resolution is the project's, recorded so the docs can say why):

| # | Item | A (YAGCD) | B (libogc) | C (Dolphin) | Phase 14 resolution |
|---|------|-----------|------------|-------------|---------------------|
| C1 | Name/meaning of offset 0x48 | "scaling width", one 10-bit field, default 0x2850 | writes `(wpl<<8)|std`, init 0x2828 (comment calls it HSR) | 7-bit WPL (8-14) and 8-bit STD (0-7), preset 40/40 = 0x2828 | Project name `PICTURE_STRIDE`, fields STD [7:0], WPL [14:8], mask 0x7FFF, reset **0x2828** (B+C agree). 0x2850 is the double-field stride (STD = 2 x WPL); both defaults are plausible, none claimed. |
| C2 | Half-line width field (HLW) width | 9 bits (0-8) | value 0x1AD fits either | 10 bits | Mask **9 bits** (0x01FF); effective range [342, 511] else 429 (see timing spec). |
| C3 | DI VCT / HCT width | 10 bits each (16-25, 0-9) | values 263/430 fit either | 11 bits each | **10 bits** (0x03FF) each; bit 10 reads 0. Frame half-line 525 x ... max VCT needed is 525 (fits). |
| C4 | DI2/DI3 reset | 0x00010001 | never initialised | 0 | Project reset **0x00000000** (all-disabled, VCT = 0 never matches); project-defined. |
| C5 | XFB base register low bits | bits 0-8 "unused (?)", FBB = bits 9-23 | writes full 24-bit address incl. low bits | FBB = 24 bits | Store **all 24 bits** (B+C); Phase 15 decides what the hardware ignores. |
| C6 | Page-offset (POFF) bit location | bit 28 in both top and bottom left registers | sets it only in the top register and shifts all four addresses together | bottom address uses the **top** register's POFF | Store bit 12 of the high half in all four XFB registers (superset storage, mask 0x1FFF); semantics are **Phase 15** (flag as open there). |
| C7 | TFBL/BFBL reset | 0x00435A4E | n/a | 0 | **0** (project-defined; YAGCD value looks like leftover state). |
| C8 | ACV unit | "full lines ? other source says halflines" | tmp = dispSizeY/2 = 240 = lines per field | "lines per field" | **Lines per field**; field half-lines = 3*EQU + PRB + 2*ACV + PSB (B and C agree, and sums to 525 for libogc's NTSC values). |
| C9 | PRB/PSB register values in libogc's init ("black") configuration | n/a | PRB = prb + 2*acv - 2 (502/503), PSB = psb + 2 (5/4), ACV = 0 | preset PRB 502/503, PSB 5/4, ACV 0 | Both configurations sum to 525 half-lines per field (normal: 18+24+480+3 and 18+25+480+2; black: 18+502+0+5 and 18+503+0+4) [MEASURED]. The project reset uses the **normal** values (24/3, 25/2, ACV 240). |
| C10 | Block "common access size" | 4 | every access is 16-bit | maps 8-bit reads and 32-bit reads/writes onto 16-bit handlers | Project-defined: 16-bit native, 32-bit = two 16-bit (lower address first), 8-bit faults (stricter than Dolphin). |
| C11 | DPV/DPH reset | 0x0000 / 0x0000 | n/a | n/a | Dynamic here: DPV = 1 and DPH = 1 at tick 0 (YAGCD text: count is 1 at the start of pre-equalization). |
| C12 | DCR.RST effect | "clears all data requests and puts VI into idle" | pulses 0x02 then 0 during init | clears all four DI registers entirely | Project: **no effect**, bit reads back as written; label project-defined (no source defines more). |

**Decision - minimal register set:** 34 sixteen-bit halves: VTR, DCR, HTR0 (2), HTR1 (2), VTO (2), VTE (2), the two burst-blanking registers (4, storage only), the four XFB base registers (8, storage only), DPV, DPH, the four display-interrupt registers (8), picture stride, horizontal-scale (2). Every other offset in 0xCC002000-0xCC0020FF (filter taps, latches, clock select, DTV status, border/width, holes) faults. This keeps the table within what libogc exercised and what Phase 15's guest needs, and widening is additive. Burst-blanking registers are included so the "timing" group is complete without semantics.

### 1c. DPV / DI semantics

- DPV counts **frame half-lines / 2 + 1**: Dolphin returns `1 + half_line_count/2` with the half-line counter running over both fields [CITED: VideoInterface.cpp, DPV read handler and `Update`]; YAGCD describes a frame-based count that is 1 at the start of the first field's pre-equalization, 264 at the first full line of the second field and 525 at the frame's last line [CITED: YAGCD 5.3 DPV/DPH note]. In half-lines: field 2 of NTSC starts at frame half-line 525 and DPV there is 1 + 525/2 = 263 [INFERENCE, consistent with libogc programming DI0 at VCT = nhlines/2 + 1 = 263].
- DI compare: Dolphin sets INT when `1 + half_line/2 == VCT` and `(half_line & 1) == (HCT > HLW ? 1 : 0)` [CITED: VideoInterface.cpp `Update`], i.e. half-line granularity; libogc's own values land exactly on half-line boundaries (HCT = 1 and HCT = HLW+1 = 430). INT is **status**: set by the beam regardless of ENB (Dolphin; ENB only gates the CPU line) - project-defined (A3).
- INT clear: libogc acknowledges by reading the register and writing it back with 0x8000 cleared, and `VIDEO_Init` clears bit 15 directly [CITED: video.c]; YAGCD says "cleared by writing a zero to the status flag". Writing 1 over a clear INT: Dolphin stores it (sets it); project: a write can only clear, never set - project-defined.
- libogc's NTSC interlaced table (equ 0x06, acv 0x00F0, prb 0x18/0x19, psb 0x03/0x02, hlw 0x1AD, nhlines 0x20D) gives 3*6+24+480+3 = 525 and 3*6+25+480+2 = 525 half-lines [MEASURED: arithmetic on the table read from video.c lines 1526-1534]; `nhlines` 0x20D = 525 agrees. The frame is therefore 1050 half-lines = 525 lines.
- Independent standard-derived anchor (no emulator constant but the clock): NTSC line rate = 2 x 3.579545 MHz / 455 = 9/572 MHz [CITED: https://en.wikipedia.org/wiki/NTSC, "3.579545 MHz x 2 / 455 = 9/572 MHz" and "30/1.001"]; 486e6 / (9e6/572) = 30,888 ticks per line **exactly**, so a half-line = 15,444 = 429 x 36 (13.5 MHz sampling, 858 samples per line: https://en.wikipedia.org/wiki/Rec._601 gives the 13.5 MHz rate; the 858 count is [INFERENCE]: 13.5 MHz / 15,734.27 Hz = 858 exactly) [MEASURED: Fraction arithmetic]. Field = 525 x 15,444 = 8,108,100 ticks = 486e6 x 1001 / 60000 exactly, field rate = 60000/1001 Hz [MEASURED]; the integer identity `486000000 * 1001 == 8108100 * 60000` (= 486,486,000,000) is cheap to assert in C.
- Closed-form counts at K = 3 [INFERENCE]: half-line 5,148 retired; line 10,296; field 2,702,700 (about 660 calls at the 4096 cap); frame 5,405,400; time-base ticks per half-line 1,287, field 675,675, frame 1,351,350 (all exact integers, no rounding to hide a divisor error).

### 1d. Licenses (what we may do)

- YAGCD: no license grant; its own legal note claims the content was reverse-engineered from legally acquired software, patents and public documents "for the sole purpose of writing interoperable software" under DMCA 1201(f) [CITED: https://hitmen.c02.at/files/yagcd/yagcd/chap1.html section 1.4]; the index says it is pasted together from "freely available documents" plus the author's findings with no warranty. **Use:** read-only study; record offsets/widths/bit meanings as facts in project words with a citation and retrieval date; no verbatim tables or prose.
- libogc: root LICENSE is zlib-style ("permission is granted to anyone to use this software for any purpose ... alter it and redistribute it freely", notice must not be removed) with RTEMS-derived BSD-2-clause portions [CITED: https://raw.githubusercontent.com/devkitPro/libogc/master/LICENSE]; `video.h` carries the zlib text and `video.c` carries a BSD-3-clause header (retain notices, no endorsement) [CITED: both file headers]; `tuxedo/ppc/clock.h` is `SPDX-License-Identifier: Zlib`. **Use:** copying small code would be legally possible with notices, but the project policy and CONTEXT say read-only study and facts only; nothing from libogc is vendored, and no libogc macro names appear in the shipped table.
- Dolphin: `SPDX-License-Identifier: GPL-2.0-or-later` in the VI and MMIO sources and `COPYING` [CITED]. **Use:** study and corroboration only, never copied, never an expected-value source.

### 1e. 16-bit versus 32-bit access and split order

libogc performs only 16-bit VI accesses and writes a 32-bit quantity as its high half first (lower index), then its low half, flushing shadow registers in ascending index order [CITED: video.c `__setFbbRegs`, `__VISetRegs`]. Dolphin registers 16-bit handlers and builds a 32-bit access from the lower-address half first then the higher-address half (`ReadToSmaller`/`WriteToSmaller`: high part at `addr`, low part at `addr+2`) [CITED: https://raw.githubusercontent.com/dolphin-emu/dolphin/master/Source/Core/Core/HW/MMIOHandlers.cpp... equivalent definitions in MMIO.cpp, lines 225-252 of the fetched copy]. The project order ("higher-address register second") agrees with both. In Phase 14 the order is **unobservable** (no register has a read side effect, and the only write special case, DI-high INT clearing, does not interact with the paired low half), so document the rule as a forward contract and do **not** invent a test claiming to prove it. Whether hardware accepts 32-bit VI accesses at all is unknown [ASSUMED] (A9).

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Portable C17 (project-owned `src/machine.c`, new private `src/vi.h`) | `-std=c17`, `-Wall -Wextra -Wpedantic -Werror`, C_EXTENSIONS OFF [VERIFIED: CMakeLists.txt:23-28 `set_target_properties(gamecubicle PROPERTIES C_STANDARD 17 C_STANDARD_REQUIRED YES C_EXTENSIONS NO)`] | Core machine, time model, VI device | Existing single-TU style; `_Static_assert` is C11/17 |
| CMake / CTest | 4.4.3 (min 3.24) [MEASURED: `cmake --version`; VERIFIED: CMakeLists.txt:1 `cmake_minimum_required(VERSION 3.24)`] | Build and test registration | Existing |
| Python stdlib tooling | 3.14.4 [MEASURED] | `tools/check.py`, new `tools/time_reference.py` | Existing pattern; no third-party modules |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `tools/forms_reference.py` encoders (`d_form`, `x_form`, `xfx_form`, `lhz`, `sth`, ...) | in repo | Independent word encoding for the new reference | Import by explicit path insert (it runs under `-I`, which drops the script directory from `sys.path`) |
| `tools/bench.py` + `tools/bench_advance.c` | in repo | Local before/after cost of tick accounting | One-off, non-gating, `--tree A --tree B` (maximum two trees per invocation) |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Eager slice-to-deadline VI | Lazy catch-up at every VI access | Lazy is exact for polled reads but cannot give Phase 15 a field-end RAM snapshot at the right instruction (the latch would see RAM as of a later call, making frames depend on the call split); eager costs 0-3% |
| `src/vi.h` static header | `src/vi.c` | `.c` adds exported `T` symbols (16 today, `nm -gU` [MEASURED]) and a CMake/`check.py` source-list edit; header matches `src/load_plan.h` precedent |
| New `tools/time_reference.py` tag check | Generated expected-value header (`original_sum.h` pattern) | Generation also keeps independence but needs a CMake custom command and artifact enrollment; the tag check reuses an existing review habit |
| General event queue | one `next_tick` scalar | Queue deferred by CONTEXT |

**Installation:** none. No package is installed; `pdftotext`, `curl` were research aids only.

**Version verification:** not applicable (no external packages). Host toolchain: Apple clang 21.0.0, Darwin arm64 [MEASURED].

## Package Legitimacy Audit

No external packages are installed or recommended in this phase (project rule: small flat dependency tree; AUTONOMY.md). The `gsd-tools query package-legitimacy check` gate is therefore not applicable.

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| (none) | - | - | - | - | - | - |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Code Design (task item 2)

### 2.1 Profile and site inventory (every site in `src/machine.c`, read this session)

| Site | Current code [VERIFIED: src/machine.c] | Phase 14 change |
|------|------|------|
| predicate `:76` | `static int homebrew_family(const gc_machine *m) { return m->profile != GC_PROFILE_SYNTHETIC; }` | Unchanged: the third profile is automatically in the family, so `gc_destroy` (`:182` frees `ram` and `plan.payload` through the predicate), `gc_load_homebrew` (`:222`) and the `step()` family flag (`:256`) need no edit. |
| struct `:37-50` | `gc_machine` has `profile`, `plan`, `registers`, `lr`, `ctr`, `terminal`, `fault_instruction` | Add `uint8_t timed, windows;` (set once from the profile descriptor), `uint64_t ticks;`, `gc_vi vi;` (embedded, no allocation). |
| `gc_reset :153-169` | zeroes RAM/regs/LR/CTR/terminal/fault word | Add `m->ticks = 0; vi_reset(&m->vi);` (applies to all profiles; harmless where unused). `gc_load_homebrew` calls `gc_reset`, so replacement also restarts model time. |
| `gc_create :170-179`, `gc_load :185-191` | synthetic only | Unchanged; `gc_load` on the VI profile returns `GC_UNSUPPORTED_CONTENT` through the existing `m->profile!=GC_PROFILE_SYNTHETIC` test. |
| `gc_create_homebrew :207-219` | assigns `m->profile=GC_PROFILE_HOMEBREW;` | Becomes a thin wrapper of a static `create_homebrew(profile, format, bytes, size, out)`; `gc_create_homebrew_ex` validates options then calls the same function. |
| `gc_query_profile :229-234` | name chosen by a `GC_PROFILE_SYNTHETIC` ternary | Replace with a three-entry static descriptor table `{name, caps, timed, windows, family}` indexed by profile id (the Phase 13 gate decision already recommended "a per-profile name table"). |
| `gc_query_capabilities :235-240` | `*out = GC_CAP_DIRECT_ENTRY | GC_CAP_BOUNDED_ADVANCE | GC_CAP_INSPECTION; if (homebrew_family(m)) *out |= GC_CAP_DOL_LOAD | GC_CAP_ELF_LOAD;` | `if (m->timed) *out |= GC_CAP_GUEST_TIME | GC_CAP_MMIO;` |
| `step() :250-435` | time-base words fall to `return GC_UNSUPPORTED;` at `:340` | Add the two TB decodes before that return, gated on `m->timed` (see 2.4). |
| `gc_advance :436-457` | single loop, one `step()` call site | Add tick accounting and slice-to-deadline (see 2.2). |
| `gc_read_memory :471-475` | `!mapped(m,address, size)` → `GC_INVALID_ARGUMENT` | Unchanged; see 2.6. |
| test hook `:9-17` | `if (index>16) return 0;` (private variant only) | Unchanged cap; new constructor needs at most 3 allocation attempts (machine, payload, RAM); VI state is embedded. |

**Single-occurrence check.** Phase 13's acceptance `grep -c GC_PROFILE_HOMEBREW src/machine.c == 1` [VERIFIED: 13-01-SUMMARY.md] is a plan-level check, not a standing gate, and cannot survive Phase 14: `grep -o GC_PROFILE_HOMEBREW` also matches `GC_PROFILE_HOMEBREW_VI`. Restate it as "profile ids are compared only in constructor option validation and the descriptor table; all behavior reads descriptor flags (`m->timed`, `m->windows`)".

### 2.2 Tick accounting and the VI deadline: one loop, one `step()` call site

Rule: `m->ticks += GC_TICKS_PER_RETIRED` (3) after each *successful* retirement (a faulting word retires nothing and adds no time; sticky terminal states do no work, so time stops). `GC_MAX_BUDGET` and the call contract are unchanged.

Deadline handling for the timed profile: before each run of instructions compute the slice that ends exactly at the first instruction whose end tick reaches `next_tick` (`ceil(room/3)`, room = `next_tick - ticks`), run it, then process **one** half-line boundary if `ticks >= next_tick`. Observable semantics, equivalent to a pure function of ticks: an instruction reads the state as of the ticks accumulated *before* it (`m->ticks` at instruction start); a boundary at tick T is visible to every instruction that starts at tick >= T. The boundary uses its exact tick `T = next_tick`, never the (up to 2 ticks later) value of `m->ticks`.

Compiled prototype of the recommended shape (scratch tree, not committed; flat/synthetic profiles skip the slice math with one predictable branch per call) [MEASURED]:

```c
gc_status gc_advance(gc_machine *m, uint32_t budget, gc_progress *out) {
    if (!m || !out || budget > GC_MAX_BUDGET) return GC_INVALID_ARGUMENT;
    gc_progress progress = {GC_BUDGET_EXHAUSTED, 0, m->registers.pc, 0};
    if (!budget) { *out = progress; return GC_OK; }
    while (progress.retired < budget && m->terminal == GC_BUDGET_EXHAUSTED) {
        uint32_t end = budget;
        if (m->timed) {
            const uint64_t room = m->vi.next_tick - m->ticks;            /* always >= 1 */
            if (room < (uint64_t)(budget - progress.retired) * GC_TICKS_PER_RETIRED)
                end = progress.retired + (uint32_t)((room + GC_TICKS_PER_RETIRED - 1u) / GC_TICKS_PER_RETIRED);
        }
        while (progress.retired < end && m->terminal == GC_BUDGET_EXHAUSTED) {
            /* existing body unchanged: synthetic completion check, fetch, step(), retire */
            ++progress.retired; m->ticks += GC_TICKS_PER_RETIRED;
        }
        if (m->timed && m->ticks >= m->vi.next_tick) vi_boundary(&m->vi);  /* exactly one */
    }
    /* ...unchanged epilogue... */
}
```

**Measured cost** (tools/bench.py, same invocation A/B, 7 rounds x 9 samples, Darwin arm64, host load average 13-17 so absolute ns/instruction ran 1.8-3.1 and shifted between invocations) [MEASURED]:

| Variant | store_loop min ns/instr (A -> B) | surface min (A -> B) | Reading |
|---------|------|------|------|
| `m->ticks += 3` only, unconditional | 2.692 -> 2.764 (+2.7%), median -0.6% | 3.120 -> 3.171 (+1.6%) | noise-level |
| **single-loop slice design, flat path (timed = 0)**, two runs | 1.903 -> 1.935 (+1.7%); 2.010 -> 1.989 (-1.0%) | +8.0% / +4.6% | long workload ~0-2%; the 3.5 us surface window is quantized by the 1 us `CLOCK_MONOTONIC_RAW` on this host |
| same, **timed forced on** (events processed, 159 per store-loop window) | 1.978 -> 1.978 (0.0%); 2.368 -> 2.398 (+1.3%) | +8.3% / +10.5% | same reading |
| a duplicated loop with a second `step()` call site (rejected) | 2.672 -> 3.288 (+23%) | +10% | likely `step()` stopped being inlined; layout effects alone moved results by +-20% in some runs |

Prediction: +0-3% on the RAM store loop with accounting and slicing; real-time play needs 486/3 = 162 MIPS against about 280-550 MIPS measured depending on host load. **Tolerance to state in the plan (local, non-gating):** store_loop min <= +10% (expected 0-3%), surface min <= +15% (quantized window), and anything above +20% is the adversarial-review reopen condition [VERIFIED: v0.5-ADVERSARIAL.md "per-instruction deadline check costs more than 20% MIPS"]. Compare only A/B in one `tools/bench.py` invocation; do not compare across invocations (LESSONS: a capture right after the gates read about twice as slow). Do not add `always_inline` macros unless a measurement shows the need (non-portable; `GC_NOINLINE` already exists for GNU only).

Per-call cost for the split tests [MEASURED, flat synthetic loop]: budget 1 = 3.6 ns/call, budget 17 = 42 ns/call, budget 4096 = 12.3 us/call; one whole field at budget 1 (2.7M calls) is about 10 ms, so split-invariance tests across 1/17/4096 are cheap even under ASan.

### 2.3 Address windows without touching the fast path

`mapped()` and the aligned RAM fast path in `mem_read32/16`, `mem_write32/16/8`, `mem_probe` stay byte-identical. Only the slow stubs gain a body, guarded first by `m->windows` (flat and synthetic still return 1 immediately, preserving "byte-identical" evidence):

```c
#define GC_UNCACHED_BASE UINT32_C(0xC0000000)
#define GC_HW_BASE       UINT32_C(0xCC000000)
#define GC_HW_SPAN       UINT32_C(0x00010000)
static int alias_offset(uint32_t ea, uint32_t size, uint32_t *off) {   /* modular, no pointer formed */
    const uint32_t o = ea - GC_UNCACHED_BASE;
    if (o > GC_HOMEBREW_RAM_SIZE || size > GC_HOMEBREW_RAM_SIZE - o) return 0;
    *off = o; return 1;
}
```
(`GC_HOMEBREW_RAM_SIZE UINT32_C(0x01800000)` and `GC_HOMEBREW_RAM_BASE UINT32_C(0x80000000)` quoted from include/gamecubicle/gamecubicle.h:23-24 [VERIFIED].) Slow-path order per accessor: `windows`? → natural alignment (`ea & 3` / `ea & 1`, the same rule the fast path applies) → uncached-alias RAM → hardware window (`ea - GC_HW_BASE < GC_HW_SPAN`) → else fault. The cached window is handled by the fast path; a cached access that misses it (beyond 24 MiB) reaches the slow path and faults there because it is in neither the alias nor the hardware window.

- **Instruction fetch** (`gc_advance`, miss path only): `if ((pc & 3u) || !mapped(m,pc,4))` becomes "fast path hit, else (`m->windows` and `alias_offset(pc,4,&o)`) → fetch from `m->ram + o`, else `GC_FETCH_FAULT`". Recommendation: **allow both aliases** (the CONTEXT calls them coherent aliases and only excludes fetch outside RAM); fetch from the hardware window faults (`GC_FETCH_FAULT`, `instruction` stays 0 as for the existing fetch fault [VERIFIED: gamecubicle.h:62 comment "Faulting word; zero for completion/budget/fetch fault"]). A guest can reach the uncached alias with `lis/ori/mtlr/blr` (all implemented) - no `bctr` is needed.
- **`dcbf`** (`mem_probe`): uncached alias RAM allowed; hardware window faults (conservative; MMIO is reached only by loads/stores).
- **`gc_read_memory`**: keep the current behavior - only the cached window `[0x80000000, 0x81800000)` is accepted; the uncached alias and the hardware window return `GC_INVALID_ARGUMENT` with the caller buffer untouched. This matches `gc_query_profile`'s reported base/size and needs no code change; pin it with tests (including a poisoned output buffer) and document that the inspector never has MMIO side effects.
- **DOL/ELF loading** is unchanged: `gc_guest_range` accepts only cached-window addresses [VERIFIED: src/load_plan.h `gc_guest_range`].

MMIO decode (in `machine.c`; the device sees only 16-bit halves): hardware offset = `ea - GC_HW_BASE`; VI block when `offset - 0x2000 < 0x100`. Read/write 16: alignment, device lookup, access. 32-bit: require `ea & 3 == 0`, look up **both** halves first (a hole in either half faults before any effect: atomic), then high (lower address) then low. 8-bit: always fault inside the window. Writes to read-only registers (DPV, DPH): ignored (project-defined, as in Dolphin) - not a fault.

### 2.4 `step()` time-base cases

In the `case 31` chain, before the final `return GC_UNSUPPORTED;` (`:340`):

```c
if (m->timed && ((word & UINT32_C(0xfc0007ff)) == UINT32_C(0x7c0002a6) ||    /* mfspr, Rc/reserved bit 0 */
                 (word & UINT32_C(0xfc0007ff)) == UINT32_C(0x7c0002e6))) {   /* mftb */
    const unsigned number = ra | (rb << 5);                  /* low five bits sit in the rA slot */
    const uint64_t tb = m->ticks / (uint64_t)GC_TICKS_PER_TIMEBASE;           /* 12 */
    if (number == 268u) r->gpr[rt] = (uint32_t)tb;
    else if (number == 269u) r->gpr[rt] = (uint32_t)(tb >> 32);
    else return GC_UNSUPPORTED;
    break;
}
```
(`ra = (word>>16)&31` and `rb = (word>>11)&31` are the existing locals [VERIFIED: machine.c:253-254]; mflr's mask `0xfc1fffff == 0x7c0802a6` at `:329` shows the SPR-8 field sitting in the rA slot, which is why `number = ra | rb<<5`.) The words are matched with rD free and every reserved bit zero, so the existing exact-word refusals for neighbours remain. `mtspr` to 268/269/284/285, `mfspr` 284/285/22/287, `mftb` with other TBR numbers, and a set bit 0 stay `GC_UNSUPPORTED`. On the flat and synthetic profiles `m->timed` is 0 and the four existing refusal pins hold.

**`tests/forms_api.c` pins: nothing changes.** `forms_time_base_refused` builds the flat profile through `gc_create_homebrew` and the synthetic profile [VERIFIED: tests/forms_api.c:980-986 `RUN(refuse(time_base_words[i], NULL, 0, GC_UNSUPPORTED, 1)); RUN(synthetic_refuse(time_base_words[i]));`], and `tools/forms_reference.py` `derive_time_base` asserts the Python reference decoder (a model of the flat profile) leaves them undecoded [VERIFIED: forms_reference.py:566-572]. Only prose goes stale and should be edited in the same enrollment commit: the `tests/forms_api.c` header comment ("Phase 14 TIME-02 owns their values" at `:9-11`), the `forms_reference.py` docstring (no time-base value semantics) and `docs/homebrew-profile.md:90-100` ("stay refused on both profiles" becomes "stay refused on the synthetic and flat profiles; `homebrew-vi-1` implements them").

### 2.5 `src/vi.h` interface and event handler

Private header, all `static` (single TU, no exported symbol): the descriptor table (index = offset/2, 64 entries: `{mask, reset, kind}`), `gc_vi` state (raw 16-bit file, `next_tick`, `line_tick`, `half_line`, `frame_half_line`, `field_len`, `ticks_per_half_line`, `hlw`, `parity`, `fields`, `int_status`), and:

```c
#define GC_TICKS_PER_RETIRED 3u
#define GC_TICKS_PER_TIMEBASE 12u
#define GC_VI_SAMPLE_TICKS 36u        /* 486 MHz / 13.5 MHz */
#define GC_VI_HLW_NOMINAL 429u
#define GC_VI_HLW_MIN 342u            /* smallest HLW with 36*HLW > K*GC_MAX_BUDGET */
#define GC_VI_HLW_MAX 511u            /* 9-bit field */
#define GC_VI_FIELD_NOMINAL 525u
#define GC_VI_FIELD_MAX 2047u         /* keeps DPV inside 11 bits */
_Static_assert((uint64_t)GC_TICKS_PER_RETIRED * GC_MAX_BUDGET < (uint64_t)GC_VI_SAMPLE_TICKS * GC_VI_HLW_MIN,
               "at most one VI half-line boundary can fall inside one advance call");

static void vi_latch(gc_vi *v) {                    /* called at tick 0 and at every field start */
    const uint32_t hlw = v->r[0x06 >> 1] & 0x1ffu;
    v->hlw = (hlw >= GC_VI_HLW_MIN && hlw <= GC_VI_HLW_MAX) ? hlw : GC_VI_HLW_NOMINAL;
    v->ticks_per_half_line = GC_VI_SAMPLE_TICKS * v->hlw;
    const uint32_t eq = v->r[0x00] & 15u, active = (v->r[0x00] >> 4) & 1023u;
    const uint32_t pre = v->r[(v->parity ? 0x12 : 0x0e) >> 1], post = v->r[(v->parity ? 0x10 : 0x0c) >> 1];
    const uint32_t sum = 3u * eq + pre + 2u * active + post;                 /* masked registers: no overflow */
    v->field_len = (sum >= 1u && sum <= GC_VI_FIELD_MAX) ? sum : GC_VI_FIELD_NOMINAL;
}
static void vi_boundary(gc_vi *v) {                 /* called once when ticks >= next_tick */
    const uint64_t at = v->next_tick;
    ++v->half_line; ++v->frame_half_line;
    if (v->half_line == v->field_len) {             /* field boundary: Phase 15 latches the XFB here */
        v->parity ^= 1u; v->half_line = 0; ++v->fields;
        if (!v->parity) v->frame_half_line = 0;
        vi_latch(v);
    }
    if (!(v->frame_half_line & 1u)) v->line_tick = at;
    for (unsigned k = 0; k < 4; ++k) {
        const uint32_t vct = v->r[(0x30 + 4*k) >> 1] & 0x3ffu, hct = v->r[(0x32 + 4*k) >> 1] & 0x3ffu;
        if (vct >= 1u && v->frame_half_line == 2u * (vct - 1u) + (hct > v->hlw ? 1u : 0u))
            v->int_status |= 1u << k;
    }
    v->next_tick = at + v->ticks_per_half_line;     /* > ticks: ticks_per_half_line >= 12,312 > the 2-tick overshoot */
}
```
Reads: DPV = `1 + frame_half_line/2` (<= 2047); DPH = `min(2*hlw, 1 + (now - line_tick)/36)` with `now = m->ticks` (project-defined, Dolphin-derived; tested only for constant timing). DI-high read = stored bits | INT status << 15. DI-high write: `stored = value & 0x13ff; int_status &= ~(1<<k)` when bit 15 of the value is 0, unchanged when 1.

**Reset (project-defined):** registers at the table's reset values, `parity 0`, `half_line 0`, `frame_half_line 0`, latch from reset registers (525 half-lines, HLW 429), `next_tick = 15,444`, `line_tick = 0`, `int_status 0`. The compare is **not** evaluated at tick 0, so a DI target of frame half-line 0 first fires at tick 16,216,200 (the frame wrap). The beam free-runs from tick 0 whether or not DCR.ENB is set (project-defined: it keeps oracles independent of guest actions; Phase 15 gates scanout, not time, on ENB).

**Why the "one deadline per call" invariant now holds for any guest programming:** every boundary spacing is `36 * hlw` with `hlw` in [342, 511], i.e. >= 12,312 ticks; one call advances at most 4096 x 3 = 12,288 ticks, so it contains at most one boundary (the static assertion above). Field length only changes how often a *field* boundary is among those half-line boundaries; a field length of 1 half-line still means at most one boundary per call. Use `if`, not `while`, in `gc_advance`; pin the property behaviorally with two DI triggers on adjacent half-lines (below).

### 2.6 Interaction with `GC_PROFILE_HOMEBREW`, load and reset

`gc_load_homebrew` accepts both homebrew profiles unchanged (family predicate); the machine keeps its profile; replacement restarts ticks/VI via `gc_reset`. All failure paths keep `*out` and machine state untouched, as today. `gc_query_profile` returns `{GC_PROFILE_HOMEBREW_VI, "homebrew-vi-1", 0x80000000, 0x01800000}`.

### 2.7 Private test seam (wrap and VI invariants)

TBL wraps after 2^32 TB ticks = 2^34 = 17,179,869,184 retired instructions (about 48 s at 355 MIPS [MEASURED: arithmetic], and at least 1.3 million `gc_advance(…,4096)` calls), so a black-box wrap/TBU test is infeasible. Add to the **existing private variant only** (`GC_TEST_ALLOCATIONS`, symbols declared in `src/test_alloc.h`): `int gc_test_time_set_ticks(gc_machine*, uint64_t)` (sets ticks and re-bases the beam at that tick: `next_tick = ticks + ticks_per_half_line`, `line_tick = ticks`) and `int gc_test_vi_consistent(const gc_machine*)` (invariants: `next_tick > ticks`, `half_line < field_len`, `frame_half_line < 2*GC_VI_FIELD_MAX`, DPV range, `hlw` in range). Use them from new cases in `tests/allocation_api.c` (name them `private_time_wrap` and `private_vi_stream`). Extend `validate_private_build` so the symbol prefix test is `gc_test_` and the header-leak regex is `gc_test_\w+`, and add the two names to its expected private set. u64 tick wrap itself (about 6e18 instructions) is unreachable and not tested.

## API / Header / Package / Docs (task item 3)

### 3.1 Required header additions (additive; nothing existing changes)

```c
#define GC_HOMEBREW_VI_PROFILE "homebrew-vi-1"
#define GC_CAP_GUEST_TIME UINT32_C(2048)
#define GC_CAP_MMIO UINT32_C(4096)
typedef enum gc_profile_id { GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW, GC_PROFILE_HOMEBREW_VI } gc_profile_id;
typedef struct gc_create_options { size_t struct_size; uint32_t flags; gc_profile_id profile; gc_content_format format; } gc_create_options;
gc_status gc_create_homebrew_ex(const gc_create_options *options, const uint8_t *content, size_t size, gc_machine **out);
typedef struct gc_guest_time { uint32_t struct_size, ticks_per_second, ticks_per_retired, model_version; uint64_t ticks, timebase; } gc_guest_time;
gc_status gc_read_guest_time(const gc_machine *machine, gc_guest_time *out);
```
(`gc_content_format` is already declared before `gc_profile_id` at lines 28-29 [VERIFIED]; the `gc_create_options` declaration must follow both enums. Existing lines to extend: `typedef enum gc_profile_id { GC_PROFILE_SYNTHETIC, GC_PROFILE_HOMEBREW } gc_profile_id;` at `:29`, and the capability comment at `:96-98` "Synthetic returns DIRECT_ENTRY|BOUNDED_ADVANCE|INSPECTION; homebrew adds DOL/ELF_LOAD.".)

**Contract rules to write into the header comments and test:**
- `gc_create_homebrew_ex`: NULL `options`/`out` → `GC_INVALID_ARGUMENT`; `options->struct_size < sizeof(gc_create_options)` or `flags != 0` or `profile` not `GC_PROFILE_HOMEBREW`/`GC_PROFILE_HOMEBREW_VI` (including `GC_PROFILE_SYNTHETIC` and out-of-range values) → `GC_INVALID_ARGUMENT`; larger `struct_size` is accepted and trailing bytes ignored (future behavior is gated by flags bits that v1 refuses); then the existing content checks (`GC_UNSUPPORTED_CONTENT` for a bad format, `GC_MALFORMED_CONTENT`, `GC_OUT_OF_MEMORY`). All failures leave `*out` untouched; validation happens before any allocation (allocation attempts == 0 on argument errors). `gc_create_homebrew(f,b,n,out)` stays equal to the ex form with `GC_PROFILE_HOMEBREW`.
- `gc_read_guest_time`: NULL machine/out → `GC_INVALID_ARGUMENT`; profile without `GC_CAP_GUEST_TIME` → `GC_UNSUPPORTED_CAPABILITY` (the `gc_require_capabilities` precedent [VERIFIED: machine.c:241-245]) with `*out` untouched and **before** reading `out->struct_size`; then `out->struct_size < sizeof(gc_guest_time)` → `GC_INVALID_ARGUMENT`; success fills the v1 fields and writes `struct_size = sizeof(gc_guest_time)` (32 bytes: u32 x4 then u64 x2, no padding on LP64 or ILP32 [INFERENCE]). The caller must initialise `struct_size` before the call.
- Values: `ticks_per_second` 486000000 (fits u32), `ticks_per_retired` 3, `model_version` 1, `ticks` = 3 x retired since reset, `timebase` = `ticks/12`. Header and docs: "ticks are model ticks, never hardware cycles; no compute-margin or timing-accuracy claim; `model_version` changes whenever the mapping from retired instructions to ticks changes" (TIME-03).
- Capabilities: VI profile reports `1543|2048|4096 = 7687` [INFERENCE: 1543 verified in tests/homebrew_api.c:31 `caps==1543`; 512 + 1024 + 7 = 1543]. Static per profile.

### 3.2 Existing pins that stay valid, and what is *not* to be edited

| Pin | Where | Status |
|-----|-------|--------|
| homebrew caps 1543 | `tests/homebrew_api.c:31`, `tests/allocation_api.c:82`, `tests/surface_api.c:234-235`, `consumer/main.c:76,110,166`, `docs/qualification.md:143` | unchanged - flat profile |
| synthetic caps 7 / name | `tests/native_api.c`, `tests/homebrew_api.c:34`, `tests/surface_api.c:241-243`, `tests/forms_api.c:143-144` | unchanged |
| unavailable-cap list for synthetic | `tests/native_api.c:260-261` (`GC_CAP_BOOT, GC_CAP_INPUT, GC_CAP_VIDEO, GC_CAP_AUDIO, GC_CAP_MEDIA, GC_CAP_SNAPSHOT, UINT32_C(0x80000000), UINT32_MAX`) | unchanged; new bits asserted in the new test instead of editing this list |
| stop range | `tests/native_api.c:319` `CHECK((unsigned)p.stop <= GC_MEMORY_FAULT)` | unchanged - no new `gc_stop` |
| allocation cap | `tests/allocation_api.c:27` `!gc_test_alloc_fail_at(17)` | unchanged - cap 16 suffices |
| flat profile name checks | `tests/homebrew_support.h:28-29`, `tests/surface_api.c:233`, `consumer/main.c:75,109,163`, `tools/package_check.py:35-38` | unchanged |
| time-base refusal | `tests/forms_api.c:850-860, 980-986` | unchanged (2.4) |

### 3.3 Installed consumer and package check

The header change is additive, so `consumer/main.c`, `consumer/CMakeLists.txt` and `tools/package_check.py` consumer lines need **no edit** in Phase 14; the canonical package stage already rebuilds the consumer against the installed header, which is the compile proof that the additive header is valid C for a consumer. Required edits in `tools/package_check.py`: validate the new `time_mmio_api` report (and the extended allocation inventory) beside the existing `forms_api` call at `:95-96`, using the shared `check.TIME_MMIO_REQUIRED` / `check.ALLOCATION_REQUIRED` sets. Expected exported symbols: today 16 (`nm -gU build/libgamecubicle.a` [MEASURED]); after Phase 14 exactly 18 (+`gc_create_homebrew_ex`, `gc_read_guest_time`) because `vi.h` is static. The exact VI consumer route is Phase 15.

### 3.4 Docs to update (same commit as the code they describe; docs are digest-bound)

- New `docs/homebrew-vi-profile.md` (recommended) with required headings registered in `docs()` and `docs_controls()` of `tools/check.py`: "Scope and non-claims", "Guest time model", "Address windows", "VI register table", "Polled timing", "Project-defined choices and conflicts", "Verification inventory", "Sources". Must state: model ticks are not hardware cycles and carry a model version; no compute-margin/timing-accuracy claim; aliases hide missing cache flushes (hardware-unverified); no interrupts/SI/audio/GX/PAL/HSR/progressive; every project-defined choice labeled.
- `docs/homebrew-profile.md`: `:28` (work-unit sentence, add the profile pointer), `:90-100` (time-base paragraph), "VI and GX prerequisites" (`:413`); `docs/qualification.md`: evidence-inventory table (`:138-158`), "VI/GX prerequisites" (`:243`), "Local cost and CI"; `README.md` "Evidence limits"; `docs/libfuturo-fit.md` is Phase 15 (CONTEXT).
- Header comment at `include/gamecubicle/gamecubicle.h:96-98` and `:104` ("Work units are retired instructions, never cycles.") stay true; add the timed-profile paragraph next to the new declarations.
- A cheap TIME-03 check (recommended): in `docs()` also assert that `include/gamecubicle/gamecubicle.h` and the new doc contain the phrases "never hardware cycles" and "model_version" so the wording cannot silently disappear; heading checks alone prove inventory only (as `tools/check.py` already comments).

## Test Architecture (task item 4)

### 4.1 Executables, builders and encoders

- New `tests/time_mmio_api.c`, linked to `GameCubicle::gamecubicle`, same shape as `tests/forms_api.c` (CHECK/RUN macros, per-case `checks` counter, JSON `{"ndebug":true,"cases":[...]}` on stdout, `--wrong-result` mode exiting 42 with a fixed stderr marker). It needs **no generated headers**: build DOL images from words with the same 12-line builder as `tests/forms_api.c:34-48` (header words at 0x00 text offset, 0x48 address, 0x90 size, 0xE0 entry; ENTRY `0x80003100` as in `forms_api.c:20`), and create machines through `gc_create_homebrew_ex`. ELF-format parity for the new constructor is covered in `allocation_api` (it already has both formats).
- Instruction words: write small encoder macros in the test (`LIS`, `ORI`, `LHZ`, `STH`, `LWZ`, `STW`, `STB`, `ANDI_`, `CMPLI`, `BC`, `B`, `MFSPR`, `MFTB`, `MTCTR`, `BDNZ`, `MTLR`, `BLR`) and tag every **literal expected value and every program word that carries a spec fact** with `/* ref:<id> */` so `tools/time_reference.py --check tests/time_mmio_api.c` re-derives it independently (encoders imported from `tools/forms_reference.py` by explicit `sys.path.insert` of its own directory, because `check.py` runs scripts with `-I`). Add a known-answer self-test at the top of the C file: the macros must reproduce a handful of words already pinned independently in `tests/forms_api.c` (for example `lhz 3,0(4)` = 0xA0640000 [VERIFIED: forms_api.c:209], `mfspr 3,268` = 0x7C6C42A6, `sth`/`stb` vectors) so a shared macro/decoder bug cannot cancel.
- Hand-assembled words (cross-checked in this session with `forms_reference.py` encoders [MEASURED]): `lis r4,0xCC00` 0x3C80CC00; `ori r4,r4,0x2000` 0x60842000; `lhz r3,0x2C(r4)` 0xA064002C (DPV); `cmplwi r3,3` 0x28030003; `blt .-8` 0x4180FFF8; `b .` 0x48000000; `addi r5,r0,0x1002` 0x38A01002; `sth r5,0x30(r4)` 0xB0A40030; `addi r6,r0,1` 0x38C00001; `sth r6,0x32(r4)` 0xB0C40032; `lhz r3,0x30(r4)` 0xA0640030; `andi. r0,r3,0x8000` 0x70608000; `beq .-8` 0x4182FFF8.

### 4.2 Closed-form vectors (derive in Python, tag in C)

**Time base.** Instruction index i (0-based retired count before it) reads `TBL = floor(3i/12) = i/4`, `TBU = 0`. Burner: `lis r3,hi(n); ori r3,r3,lo(n); mtctr r3; bdnz .; mfspr r4,268`: the read is instruction index n+3, so `r4 = (n+3)/4` (integer division); `n = 1,000,003` → 250,001; `mfspr` and `mftb` spellings, TBL and TBU, and rD in {r0, r3, r31} agree; reading `mfspr 3,269` before any wrap is 0. Wrap vectors use the private seam: set `ticks = 12 * 0xFFFFFFFE` (TB = 0xFFFFFFFE), run 8 retired instructions around `mftbu; mftb; mftbu` and assert TBU/TBL and the 64-bit join across the wrap (TBL 0xFFFFFFFE, 0xFFFFFFFF, 0, 1 at indexes 0, 4, 8, 12; TBU 0 then 1); also `gc_read_guest_time` `timebase`/`ticks` equal.

**Poll to a DPV threshold** (verified by an independent Python loop simulation [MEASURED]): program `lis r4,0xCC00; ori r4,r4,0x2000; L: lhz r3,0x2C(r4); cmplwi r3,3; blt L; b .`. Iteration i's `lhz` is instruction index 2+3i, executed at tick 3(2+3i); DPV reaches 3 at tick 2(3-1) x 15,444 = 61,776, first satisfied at i = 6864 (read at tick 61,782), so the loop exits with `r3 = 3`, `pc` at the `b .` (index 5), **20,597 retired**. Off-by-one controls: after 20,596 retired the pc is at the `blt`; after 20,594 at the `cmplwi`. Total retired = 2 + 3(i+1).

**Poll to an INT** (verified [MEASURED]): program DI0 high = 0x1002 (ENB, VCT 2) and low = 0x0001 (HCT 1) with the six words above (P = 6 retired), then `L: lhz r3,0x30(r4); andi. r0,r3,0x8000; beq L`. Target frame half-line 2(2-1)+0 = 2, INT set at tick 2 x 15,444 = 30,888. The `lhz` of iteration i runs at tick 3(6+3i); first i with tick >= 30,888 is 3430 (tick exactly 30,888, which pins the `>=` boundary: a `>` implementation sees it one iteration later), loop exits after **10,299 retired**; then `sth` of 0x1002 (INT bit clear) clears it, a re-read shows 0 and INT sets again at tick 30,888 + 16,216,200 = 16,247,088 (next frame). libogc-style programming (VCT 263, HCT 430) targets half-line 525 = tick 8,108,100 (field 2 start); VCT 1/HCT 1 targets half-line 0, first fire at the frame wrap 16,216,200.

**One deadline per call** (behavioral): program INT0 at half-line h and INT1 at h+1; position the machine one tick before h's boundary (loop with known retired count) and run exactly one budget-4096 call: INT0 set, INT1 clear; also `_Static_assert(3 * 4096 < 15444)` and the 12,312-tick minimum in C. **Misprogramming:** HLW 0, 1, 341, 342, 511, 512+ (masked), EQ/ACTIVE/PRE/POST all zero, sum > 2047, VCT 0/525/1023, HCT 0/429/430/1023: no hang, deterministic fallback values as in 2.5, field boundaries still arrive; a mid-field write to a timing register changes the next field, not the current one (hand-derived tick of the next boundary).

**Windows and widths.** Alias coherence matrix: for widths 1/2/4 and offsets {0, 4, 0x3100, 0x017FFFFC (last word), 0x017FFFFE (last half), 0x017FFFFF (last byte)}: write via cached then read via uncached and the reverse, plus `gc_read_memory` of the cached address; edges `0x81800000`, `0xC1800000`, `0x7FFFFFFC`, `0xBFFFFFFC`, `0xCBFFFFFC`, `0xCC010000` fault; the same addresses on the **flat** profile (control: `0xC0000000` and `0xCC000000` fault, `0x80003100` works). Fetch: jump to `0xC0003108` (`lis/ori/mtlr/blr`) executes the following words with `pc` in the alias range; jump to `0xCC002000` ends in `GC_FETCH_FAULT` with `instruction` 0; PC `0x81800000` also faults. Fault postconditions: registers, CR, LR/CTR, RAM and ticks unchanged, sticky, same after reset (reuse the `refuse()` pattern of `forms_api.c:110-136`).

**MMIO width matrix** (from the 34-half table): per register, `lhz`/`sth` OK with mask/reset/read-back, `lwz`/`stw` equal the two halves (e.g. `lwz` at 0x2C = DPV<<16 | DPH, `stw` at 0x04 sets HTR0 hi+lo), `lbz`-class (here `stb` is implemented; byte loads are not) 8-bit store faults, word at +2 and half at +1 fault, 32-bit access whose second half is a hole faults with the first half's register unchanged (atomicity), DPV/DPH stores ignored, every unlisted offset in 0x2000-0x20FF faults, other devices (0xCC006400 SI, 0xCC000000 CP) fault. `gc_read_memory` of `0xCC002000`/`0xC0000000`/`0xCC002000` with a poisoned buffer returns `GC_INVALID_ARGUMENT`, buffer untouched, VI state and ticks unchanged afterwards.

### 4.3 Split-invariance, fuzz, allocation, controls

- **Split-invariance** (TIME-02/VI-02): run the same program to the same total retired count with schedules of budget 1, 17 and 4096 (plus an irregular mix, for example the sequence 1, 17, 4096, 3, 4095), over one field (2.7M retired, cheap per 2.2) and compare `{registers, CR, PC, LR, CTR, stop, instruction, ticks, timebase}` and a guest-recorded sample buffer (guest stores `TBL` at each INT detection into RAM; compare via `gc_read_memory`). Equality across schedules proves independence from call boundaries; the closed-form expectation proves correctness.
- **Write-stream fuzz** (`mmio_stream_fuzz` in `time_mmio_api`): deterministic xorshift (fixed seed like homebrew's `0x5ec0b1e3` campaign [VERIFIED: tools/check.py:439]) builds 64-word guest programs from a small form set (lis/ori to point at 0xCC002000 + random offset and at RAM, `sth`/`stw`/`stb`/`lhz`/`lwz`, `addi` for values), runs them under budgets {1,17,4096} to the same retired count and asserts: the three schedules agree exactly, `ticks == 3 * retired`, stop is one of the existing `gc_stop` values, no crash under ASan/UBSan, and illegal accesses fault with unchanged state. The private `private_vi_stream` case repeats a large stream with `gc_test_vi_consistent` after every call.
- **Allocation inventory** (extend `tests/allocation_api.c`): `alloc_ex_constructor` (both profiles x both formats x failure index 1..3 → `GC_OUT_OF_MEMORY`, `out` untouched, `gc_test_alloc_attempts()==index`, outstanding back to baseline, index 4 succeeds with 3 attempts and `gc_destroy` returns outstanding to baseline; argument errors with attempts 0), `alloc_ex_lifecycle` (VI machine: reset/inspect/`gc_read_guest_time`/MMIO stores perform zero allocations; `gc_load_homebrew` allocation failure leaves state; profile, caps 7687, ticks and VI registers preserved or reset exactly as documented), `private_time_wrap`, `private_vi_stream`. Outstanding-count checks, not ASan, detect a leak here (LeakSanitizer is unavailable on this host per the Phase 13 research [VERIFIED: 13-RESEARCH.md line 226 text]).
- **Negative controls:** (resident in the gate) `--wrong-result` expects `ticks == 2 * retired` after 1000 retired and exits 42 with `EXPECTED_TIME_WRONG_RESULT observed=3000 expected=2000`; the reference script's mutation self-test (changed literal, dropped tag, absent script) as in `forms_reference_controls`; report-inventory controls from `report_controls` automatically; flat/synthetic regression cases. (one-time, recorded in the plan SUMMARY, run on scratch copies like the Phase 13 mutation probes) K = 2/4, divisor 8/16, a skipped and a duplicated boundary, `>` instead of `>=`, `HCT > HLW` flipped, alias write dropped, 32-bit halves swapped, DPV `1 +` removed; each must change the output (an unchanged output marks an equivalent mutant, to be recorded, not hidden).

### 4.4 Plan/wave decomposition (five sequential plans)

| Plan | Scope | Files owned |
|------|-------|-------------|
| 14-01 | Capture a gitignored pre-change baseline (`build-phase14-baseline/`, normalized-report comparison as in Phase 13); header additions; descriptor table; `gc_create_homebrew_ex`; `gc_read_guest_time`; ticks; time-base cases; first `time_mmio_api` cases (profile/caps/options/guest-time/time-base/split) built as a target **without** `add_test`; `tools/bench.py` A/B record (`14-BENCHMARK.md`) | `include/gamecubicle/gamecubicle.h`, `src/machine.c`, `tests/time_mmio_api.c` (new), `CMakeLists.txt` (target only) |
| 14-02 | Address windows, fetch aliases, MMIO decode, `src/vi.h` register file (table, masks, resets, widths, DI-high rule), alias/width/atomicity matrices, flat-profile controls | `src/machine.c`, `src/vi.h` (new), `tests/time_mmio_api.c` |
| 14-03 | Beam: `vi_latch`/`vi_boundary`, slice-to-deadline in `gc_advance`, DPV/DPH/DI polling, closed-form polls, one-deadline control, misprogramming, split-invariance | `src/machine.c`, `src/vi.h`, `tests/time_mmio_api.c` |
| 14-04 | `tools/time_reference.py` (independent derivation, `--check`, `--self-test`), tags in the test, mutation probes recorded, fuzz case, private seam + extended `allocation_api` cases | `tools/time_reference.py` (new), `tests/time_mmio_api.c`, `tests/allocation_api.c`, `src/test_alloc.h`, `src/machine.c` (seam only) |
| 14-05 | **One-shot enrollment** and docs: all `check.py`/CMake/`package_check.py` edits below, new and updated docs, LESSONS, one `--admit`, both canonical gates, baseline comparison, docs committed before the final gate run | `CMakeLists.txt`, `tools/check.py`, `tools/package_check.py`, `docs/*`, `README.md`, `fixtures/original-sum.json`, `.planning/LESSONS.md` |

The plan-level check for existing behavior is the Phase 13 pattern: normalized canonical reports equal the baseline apart from timings, the added case counts and the archive digest; a throwaway generated-program differential on the flat and synthetic profiles (pre vs post tree, normal and ASan/UBSan, outputs byte-identical, mutants differ) as in the Phase 13 lessons.

### 4.5 Exact one-shot enrollment edit list (plan 14-05; one commit, then `--admit`)

`CMakeLists.txt`
1. After the `forms_api` block (`:97-102`): `add_executable(time_mmio_api tests/time_mmio_api.c)`, `target_link_libraries(... GameCubicle::gamecubicle)`, `C_STANDARD 17 ... C_EXTENSIONS NO`, `-Wall -Wextra -Wpedantic -Werror`, `add_test(NAME time_mmio_api COMMAND time_mmio_api)`, `TIMEOUT 20`.
2. Sanitizer lane (`:135-143`): add `time_mmio_api` to the `foreach` target list and a `target_link_options(time_mmio_api PRIVATE -fsanitize=address,undefined -fno-sanitize-recover=all)` line. No change to `GAMECUBICLE_CORE_SOURCES` (`:17`) because `vi.h` is a header.

`tools/check.py`
3. `CTEST_REQUIRED` (`:28`) += `"time_mmio_api"`. New `TIME_MMIO_REQUIRED` set (the case names in section Validation Architecture), `TIME_WRONG_RESULT = "EXPECTED_TIME_WRONG_RESULT observed=3000 expected=2000"`, and, if `tools/time_reference.py` is used, the three reference regexes/constants and a `time_reference_stage()` copied from `forms_reference_stage` (`:292-354`, ~45 lines, own `TIME_REF_*` markers).
4. `ALLOCATION_REQUIRED` (`:55`) += `alloc_ex_constructor`, `alloc_ex_lifecycle`, `private_time_wrap`, `private_vi_stream`.
5. `docs()` required map (`:168-186`): register `docs/homebrew-vi-profile.md` and its headings; `docs_controls()` (`:189-222`): add the new doc to `all_docs` and a `controlled` entry.
6. `producer_evidence()` sources (`:593-609`) += `src/vi.h`, `src/test_alloc.h` (already present), `tests/time_mmio_api.c`, `tools/time_reference.py`, `docs/homebrew-vi-profile.md`; artifacts (`:610-617`) += `time_mmio_api`.
7. `producer_evidence_controls()` (`:631-648`) += `("sources","src/vi.h")`, `("sources","tests/time_mmio_api.c")`, `("sources","tools/time_reference.py")`, `("artifacts","time_mmio_api")`.
8. `package_stale_control()` probes (`:685-700`): stale list += `src/vi.h`, `tests/time_mmio_api.c`, `tools/time_reference.py`, `docs/homebrew-vi-profile.md`; missing-artifact list += `time_mmio_api`; stale-artifact list += `time_mmio_api`; `mutate_stale` binary-name tuple (`:730`) += `time_mmio_api`.
9. `canonical()`: sanitizer `link_files` names (`:838-839`) += `time_mmio_api`; after the forms validation (`:867-868`) add the `time_mmio_api` report validation and `report_controls`; after the forms wrong-result block (`:888-891`) add the time wrong-result control; add `time_cases` and `time_reference` to the receipt (`:923-935`) and a PASS line; run the reference stage next to `forms_reference_stage()` (`:814`).
10. `validate_private_build()` (`:765-796`): generalize the prefix test to `gc_test_`, add `gc_test_time_set_ticks` and `gc_test_vi_consistent` to the expected private set, and the header-leak regex to `gc_test_\w+`.
11. Optional phrase check in `docs()` for "never hardware cycles"/"model_version".

`tools/package_check.py`
12. Beside `:95-96`, validate the `time_mmio_api` JUnit output with `check.TIME_MMIO_REQUIRED`; allocation validation already uses the shared set.

Other
13. `tests/forms_api.c` header comment, `tools/forms_reference.py` docstring (prose only; flat/synthetic behavior unchanged).
14. `python3 tools/check.py --build-dir build --admit` once after the `check.py` edit (rewrites `fixtures/original-sum.json` `source_sha256`, and the recorded reference-tool strings); review the diff before commit (LESSONS: explicit maintenance, never an automatic repair).
15. Order: edit everything including docs, commit, `--admit`, commit, then run **both** canonical commands (docs are in the freshness digest, so a doc edit after the final run invalidates it).

## Architecture Patterns

### System architecture (data flow)

```
host caller --gc_create_homebrew_ex(options,content)--> [validate options -> parse DOL/ELF -> alloc 3 -> descriptor table: timed, windows]
host caller --gc_advance(budget<=4096)--> advance loop (single call site)
        slice = min(budget left, ceil((vi.next_tick - ticks)/3))            [timed profile only]
        repeat <= slice: fetch -----------------> [cached fast path | uncached alias | fault GC_FETCH_FAULT]
                         step(word) -----------> data access --> mem_*(fast RAM path)  [unchanged]
                                                            \--> slow path --> alias RAM | HW window --> vi_read16/32, vi_write16/32 | fault
                                                 mfspr/mftb 268/269 --> ticks/12 (read only)
                         retire: ++retired, ticks += 3   (no time if the instruction faulted)
        if ticks >= vi.next_tick: vi_boundary()  --> half-line++, field latch (Phase 15 hook), DI compare -> INT bits, next_tick += 36*HLW
host caller --gc_read_guest_time--> {486000000, 3, 1, ticks, ticks/12}      host caller --gc_read_memory--> cached window only
```

### Recommended structure

```
include/gamecubicle/gamecubicle.h   # additive API
src/machine.c                       # descriptor table, create_homebrew, advance loop, accessors, step() TB cases
src/vi.h                            # private, static: register table, state, latch, boundary, 16-bit access
src/test_alloc.h                    # + two private seam declarations
tests/time_mmio_api.c               # new public-API executable (hand-assembled words)
tests/allocation_api.c              # + alloc_ex_*, private_time_wrap, private_vi_stream
tools/time_reference.py             # independent derivation + tag check (stdlib)
docs/homebrew-vi-profile.md         # register table, timing spec, conflicts, labels
```

### Pattern 1: observe-before, accumulate-after
An instruction's MMIO/TB read uses `m->ticks` at its start; time is added only after `step()` returns success. This single rule makes faults time-free, makes the closed forms (`TB = index/4`) exact, and makes DPV boundary visibility `>=`.

### Pattern 2: descriptor table per profile and per register
`{name, caps, family, timed, windows}` per profile; `{mask, reset, kind}` per VI half. Code reads flags, never compares profile ids (Phase 13 lesson: scattered comparisons leaked 24 MiB in `gc_destroy`).

### Pattern 3: validate both halves, then act
32-bit MMIO accesses resolve both halves first so a fault has no partial effect.

### Pattern 4: independent derivation with tag check
Python derives each expected literal from the broadcast standard / ISA, the C test carries the literal with `ref:` tags, `check.py` runs the script before the build in both lanes.

### Anti-Patterns to Avoid
- **A second `step()` call site / duplicated loop** (measured +23%, likely lost inlining); keep one loop.
- **Lazy catch-up at VI access only** - makes the Phase 15 latch depend on call boundaries.
- **Deriving expected values from `gc_read_guest_time` or emulator output**, or computing oracles with the same constants (36, 15,444) the core uses without the standard-derived cross-check.
- **Comparing profile ids for behavior** instead of descriptor flags.
- **Widening the opcode set**: the 12 implemented forms plus the two TB reads suffice for polling (below); no new forms.
- **Adding `add_test` before the full inventory exists** (the canonical gate compares CTest inventory to `CTEST_REQUIRED`).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| JSON inventory validation | new parser/validator | `check.validate_report`, `report_controls`, `strict_json` | Existing exact-name/duplicate/skip/zero-check controls |
| Independent encoders | a second assembler | `tools/forms_reference.py` encoders, imported explicitly | Already independent of `src/machine.c`; avoids a second copy of field layouts |
| Subprocess/timeout harness | custom runner | `run_process`, `run_forms_reference`-style wrapper | Direct-child timeout semantics already decided |
| Rate conversion | floating point | integer ticks and `fractions.Fraction` in the Python reference | Exact identities (30,888 ticks/line; 60000/1001) with no rounding |
| Event scheduling | general queue/heap | one `next_tick` scalar | Deferred by CONTEXT; the invariant makes one boundary per call |
| Time source | host clock/`time()` | `m->ticks` only | Determinism; AGENTS.md boundary |
| Leak detection | LeakSanitizer | `gc_test_alloc_outstanding()` | LSan unavailable on this host |

**Key insight:** every deceptively tricky quantity here (TB phase, half-line phase, DPV off-by-one, INT visibility) is an integer function of `retired`; exact closed forms exist, so any test needing a tolerance is testing the wrong thing.

## Common Pitfalls

### Pitfall 1: K accounting vs budget stops
**What goes wrong:** slice end computed with the wrong rounding makes the boundary visible one instruction early/late, or an event handled after the *next* instruction.
**Why:** `ceil(room/3)` vs `floor`; ticks overshoot the boundary by 0-2.
**How to avoid:** use `ceil`; process with the boundary's own tick; pin with the INT-at-exact-tick vector (i = 3430 reads at tick 30,888) and the DPV vector (20,597 / 20,596 / 20,594).
**Warning signs:** results change with budget 1 vs 4096.

### Pitfall 2: faulting words advancing time
**What goes wrong:** adding ticks before `step()` succeeds makes a refused instruction consume time and breaks "no extra work after a sticky stop".
**How to avoid:** add ticks only on the success path; pin `ticks == 3 * retired` after a fault and after repeated sticky calls.

### Pitfall 3: 64-bit TB derivation and wrap tests
**What goes wrong:** `uint32_t` math (`retired * 3`) or a 32-bit divide corrupts TBU; a wrap test that runs for 48 s.
**How to avoid:** `uint64_t` ticks, `ticks / 12u` in 64 bits, cast to `uint32_t` only for the register; wrap via the private seam; do not claim u64 wrap coverage.

### Pitfall 4: DPV off-by-one
**What goes wrong:** DPV starts at 0 or increments at the half-line instead of the line; wraps at 524/526.
**How to avoid:** DPV = 1 + frame_half_line/2; value 1 for ticks [0, 30,888); 525 at the last two half-lines; second field starts at half-line 525 (DPV 263).

### Pitfall 5: DI clear and set semantics
**What goes wrong:** INT cleared on read; a write of 1 sets it; a still-matching beam re-sets INT immediately after the clear.
**How to avoid:** INT only changes at boundaries (set) and DI-high writes (clear on 0); the compare runs only when the beam *enters* the target half-line, so clearing at any other time sticks until the next frame.

### Pitfall 6: guest misprogramming
**What goes wrong:** HLW 0 → zero-length half-line → `while` spin; field sum 0 → modulo-by-zero; DPV exceeding 11 bits.
**How to avoid:** clamps in `vi_latch` (HLW [342,511] else 429; field [1,2047] else 525); static assertion ties the clamp to K x GC_MAX_BUDGET; fuzz includes zeros and maxima.

### Pitfall 7: latch of timing registers
**What goes wrong:** applying a VTR/HTR0/VTO/VTE write immediately changes the current field's length mid-field.
**How to avoid:** latch only at field start (`vi_latch`) but read back the raw register at once; test both facts.

### Pitfall 8: stale `forms_api` pins
**What goes wrong:** editing the flat-profile time-base refusal vectors to "accept" them breaks the byte-identical evidence for the existing profile.
**How to avoid:** leave them; assert acceptance only on the new profile; edit prose only (2.4).

### Pitfall 9: MMIO reads through `lwzx`
**What goes wrong:** assuming only `lwz`/`lhz` reach the slow path. `lwzx`/`lwzux` and `stwu` already call `mem_read32`/`mem_write32` [VERIFIED: machine.c:282,295,350-355], so they work against MMIO automatically; `lhzx`, `lbz*`, `sthx` are **not** implemented (neighbour-pinned as refused [VERIFIED: forms_api.c:879-881]); do not add them.
**Do the 12 forms suffice for polling?** Yes: `lis/ori/addi` (set-up), `lhz`/`lwz`/`lwzx` (reads), `sth`/`stw`/`stb` (writes), `andi.`, `cmpli`/`cmpl`, `bc`/`b`/`bdnz` (control), `subf`/`or` (deltas), `sync`/`eieio`/`dcbf` (barriers/flush), plus the two time-base reads. The Phase 13 probe shows the draft guest needs exactly these [VERIFIED: 13-GATE-DECISION.md Implement list].

### Pitfall 10: noise-driven performance conclusions
**What goes wrong:** attributing a +20% or -12% swing to the design. Host load average was 13-17; results moved with code layout.
**How to avoid:** same-invocation A/B only, min of 63 samples, treat <10% as noise, state the tolerance in the plan, do not add inline attributes without a measurement.

### Pitfall 11: unobservable orderings
**What goes wrong:** writing a test that claims to prove the 32-bit split order. No Phase 14 register makes it observable.
**How to avoid:** document the rule; assert atomicity (hole in the second half → no effect) instead.

### Pitfall 12: docs digests
**What goes wrong:** a doc edit after the last green canonical run invalidates the package receipt.
**How to avoid:** docs and prose edits land before the closing gate runs (LESSONS).

## Code Examples

### Header comment block (TIME-03 wording)
```c
/* homebrew-vi-1 adds a deterministic model clock. Ticks advance by a fixed amount per retired
 * instruction (ticks_per_retired, versioned by model_version); they are never hardware cycles and
 * imply no timing accuracy or compute margin. gc_read_guest_time returns GC_UNSUPPORTED_CAPABILITY
 * (output untouched) unless GC_CAP_GUEST_TIME is reported. The caller sets struct_size first. */
```

### Descriptor table and constructor skeleton (illustrative, not compiled)
```c
typedef struct gc_profile_desc { const char *name; uint32_t caps; uint8_t family, timed, windows; } gc_profile_desc;
static const gc_profile_desc profile_desc[] = {
    {GC_PROFILE,          GC_CAP_DIRECT_ENTRY|GC_CAP_BOUNDED_ADVANCE|GC_CAP_INSPECTION, 0,0,0},
    {GC_HOMEBREW_PROFILE, GC_CAP_DIRECT_ENTRY|GC_CAP_BOUNDED_ADVANCE|GC_CAP_INSPECTION|GC_CAP_DOL_LOAD|GC_CAP_ELF_LOAD, 1,0,0},
    {GC_HOMEBREW_VI_PROFILE, /* the row above */ ... |GC_CAP_GUEST_TIME|GC_CAP_MMIO, 1,1,1},
};
```

### Reference derivation (Python, independent of the emulator)
```python
from fractions import Fraction as F
CORE = 486_000_000
line = 2 * (F(315, 88) * 10**6) / 455          # NTSC color subcarrier x 2 / 455 = 9/572 MHz
ticks_per_line = F(CORE) / line                 # exactly 30888
assert ticks_per_line == 30888 and ticks_per_line / 2 == 429 * 36
field = 525 * (ticks_per_line / 2)              # 8_108_100; field rate CORE/field == 60000/1001
```
(The subcarrier value 315/88 MHz is the broadcast definition behind the cited 3.579545 MHz [ASSUMED: exact fraction recalled; the decimal is cited]; the script should also assert agreement with the decimal figure.)

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| libogc clock macros in `lwp_watchdog.h`/`system.h` | `PPC_BUS_CLOCK`/`PPC_CORE_CLOCK`/`PPC_TIMER_CLOCK` in `tuxedo/ppc/clock.h` (Zlib) | current master | cite the tuxedo header, not the old macro names |
| Lazy VI evaluation | half-line event with exact boundary tick (Dolphin `Update`, per half-line) | long-standing | validates the half-line granularity choice |
| Dolphin boot-time TB from the IPL RTC | project TB = 0 at reset | n/a | project-defined, labeled |

**Deprecated/outdated:** YAGCD's "ACV in half lines?" note and its 0x48 field description (conflicts C1, C8); Nintendo's 485 MHz marketing figure (use 486).

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Gekko's time-base increment (bus/4) equals the MPC750 documentation (Gekko's manual is not public); libogc's conversions corroborate | 1a | TB divisor observable; reopen `model_version` |
| A2 | The NTSC color subcarrier is exactly 315/88 MHz (decimal 3.579545 MHz is cited) | 1c | Only the independent cross-check changes; 30,888 also follows from libogc/Dolphin 429 x 36 |
| A3 | INT status is set by the beam regardless of ENB; ENB only gates the CPU line | 1c, 2.5 | A guest relying on ENB masking sees INT where hardware might not; no interrupts here |
| A4 | A write of 1 to INT does not set it; write 0 clears | 1c | Dolphin differs (stores); harmless for polling guests |
| A5 | Half-line granularity of the DI compare (HCT > HLW selects second half) | 1c | Finer hardware compare would shift INT by < 1 half-line for odd HCT values |
| A6 | DPH = 1 + (ticks since line start)/36 clamped to [1, 2*HLW] | 2.5 | Only Dolphin documents it; YAGCD marks it "(?)"; tested only with constant timing |
| A7 | DCR.RST has no effect; FMT/NIN do not change timing; ENB does not gate the beam | 1b C12, 2.5 | Guests expecting a reset pulse differ; labeled project-defined |
| A8 | All unlisted offsets in the VI block fault; DPV/DPH stores are ignored | 2.3 | A guest touching filter taps etc. dies; relaxing is additive |
| A9 | Whether hardware accepts 32-bit VI accesses | 1e | Project accepts them as two halves; docs say project-defined |
| A10 | Reset values for every register (table) and TB = 0 | 1a, 1b | Only project-defined; no IPL claim |
| A11 | XFB base registers store all 24 address bits and a page-offset flag in all four registers | 1b C5, C6 | Phase 15 must re-decide semantics against its guest |
| A12 | Uncached-alias instruction fetch is allowed | 2.3 | CONTEXT is silent; benign superset; flagged Open Question 8 |
| A13 | The cached/uncached aliases being coherent is unlike hardware (cache flushes ignored) | 2.3 | Already stated in CONTEXT; docs must say hardware-unverified |
| A14 | LeakSanitizer remains unavailable on the build host | 4.3 | If available, the outstanding-count checks are still the primary evidence |

## Open Questions (RESOLVED)

1. **Beam gating:** does the VI count time while DCR.ENB = 0? - RESOLVED: yes, free-running from tick 0 (A7); ENB gates only Phase 15 scanout.
2. **Eager vs lazy:** - RESOLVED: eager slice-to-deadline in the single advance loop (observably identical to a pure function of ticks; exact latch for Phase 15).
3. **HLW clamp and field fallback:** - RESOLVED: HLW 9-bit, effective [342, 511] else 429; field [1, 2047] else 525; tied to a static assertion.
4. **DI2/DI3 and XFB reset values:** - RESOLVED: all-zero (conflicts C4, C7), project-defined.
5. **Unlisted VI offsets and read-only writes:** - RESOLVED: unlisted fault; DPV/DPH stores ignored.
6. **`gc_read_memory` on the uncached alias:** - RESOLVED: refused (cached window only), matches `gc_query_profile`.
7. **Where the wrap seam lives:** - RESOLVED: private variant, exercised from `allocation_api` cases.
8. **Fetch from the uncached alias:** - RESOLVED: allowed; hardware window fetch faults.
9. **`vi.c` vs private header:** - RESOLVED: `src/vi.h`, all static.
10. **Struct-size policy:** - RESOLVED: input options accept `struct_size >= sizeof`, ignore the tail, flags must be 0; output struct requires `struct_size >= sizeof` and reports the written size.
11. **Does `forms_api` change?** - RESOLVED: no, prose only.
12. **Reference tooling:** - RESOLVED: new `tools/time_reference.py` with its own `TIME_REF_*` markers, copied (not generalized) from the forms stage to avoid touching Phase 13 evidence strings.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| C compiler (C17) | build/tests | yes | Apple clang 21.0.0 | - |
| CMake / CTest | build/gate | yes | 4.4.3 | - |
| Python 3 (stdlib) | gate and reference script | yes | 3.14.4 | - |
| `nm` | symbol boundary check | yes | system | - |
| llvm-mc / Zig / pinned producer | not needed this phase (hand-assembled words) | no | - | `tools/forms_reference.py` encoders |
| pdftotext, curl | research only | yes | - | not required by the repo |
| Network | not needed by the gate (offline) | n/a | - | - |

**Missing dependencies with no fallback:** none. **Missing with fallback:** llvm-mc (not required).

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | plain C executables printing a JSON inventory, run by CTest; Python `tools/check.py` orchestrates (no unit-test library) |
| Config file | `CMakeLists.txt`, `tools/check.py` (enrolled in plan 14-05) |
| Quick run command | `cmake --build build --target time_mmio_api && ./build/time_mmio_api` |
| Full suite command | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| TIME-01 | profile id/name/caps, options contract, `gc_read_guest_time` fields and refusals, ticks = 3 x retired, faults add no time, reset zeroes | component | `./build/time_mmio_api` cases `time_profile_caps`, `time_options_contract`, `time_guest_time` | no, Wave 0 (14-01) |
| TIME-02 | TB closed forms (both spellings, TBL/TBU, rD variants), refusals, split 1/17/4096, wrap and 64-bit join | component + private seam | cases `time_base_vectors`, `time_base_refusals`, `time_base_split`; `allocation_api` case `private_time_wrap` | no, Wave 0 (14-01, 14-04) |
| TIME-03 | wording present in header and doc; docs inventory | static | `python3 tools/check.py --build-dir build --check-docs` (+ phrase check) | doc new (14-05) |
| MMIO-01 | alias matrix, fetch, fault postconditions, width/alignment/atomicity, inspector refusal, flat-profile faults | component | cases `window_alias_matrix`, `window_fault_postconditions`, `mmio_width_matrix`, `flat_profile_unchanged` | no, Wave 0 (14-02) |
| MMIO-02 | 7687 only on VI profile; 7 and 1543 unchanged; `gc_require_capabilities` | component | case `time_profile_caps` plus existing `native_api`/`homebrew_api` | partly existing |
| VI-01 | register table: masks, resets, read-back, hole faults, RO ignore, DI-high INT rule; reference tag check | component + static | case `vi_register_table`; `python3 -I tools/time_reference.py --check tests/time_mmio_api.c` | no, Wave 0 (14-02, 14-04) |
| VI-02 | DPV/DI closed forms, 525/1050, one deadline per call, misprogramming, split invariance, stream fuzz | component | cases `vi_timing_closed_form`, `vi_split_invariance`, `vi_one_deadline`, `vi_misprogramming`, `mmio_stream_fuzz`; `allocation_api` `private_vi_stream` | no, Wave 0 (14-03, 14-04) |
| (regression) | no allocation or leak on the new constructor; existing inventories byte-identical | component | `allocation_api` cases `alloc_ex_constructor`, `alloc_ex_lifecycle`; canonical gates vs baseline | extend existing |

`TIME_MMIO_REQUIRED` (named inventory, exact set enforced by `validate_report`): `time_profile_caps`, `time_options_contract`, `time_guest_time`, `time_base_vectors`, `time_base_refusals`, `time_base_split`, `window_alias_matrix`, `window_fault_postconditions`, `mmio_width_matrix`, `flat_profile_unchanged`, `vi_register_table`, `vi_timing_closed_form`, `vi_split_invariance`, `vi_one_deadline`, `vi_misprogramming`, `mmio_stream_fuzz` (16 cases). `ALLOCATION_REQUIRED` grows from 4 to 8.

### Sampling Rate
- **Per task commit (cheap first, seconds):** `python3 -I tools/time_reference.py --check tests/time_mmio_api.c && python3 -I tools/time_reference.py --self-test`; then `cmake --build build --target time_mmio_api && ./build/time_mmio_api | python3 -I -c 'import json,sys;d=json.load(sys.stdin);sys.exit(0 if d["cases"] and all(c["status"]=="passed" and c["checks"]>0 for c in d["cases"]) else 1)'`; `./build/time_mmio_api --wrong-result` must exit 42 with the marker.
- **Per wave merge:** `python3 tools/check.py --build-dir build` (normal lane; baseline 17.9 s total on a loaded host, 9.3 s at Phase 13 close [MEASURED, VERIFIED: LESSONS]); plan-14-05 adds `ctest --test-dir build -R '^(time_mmio_api|allocation_api|forms_api|homebrew_api|native_api)$' --output-on-failure` as a quick targeted run beforehand.
- **Phase gate:** both canonical commands green, no dependency added, normalized reports equal the Phase 14 baseline apart from timings, new case counts and archive digest; native-stage cost growth stays small (this phase's tests are about 0.1-0.5 s; the milestone budget is +8 s).
- All runs headless and background-safe (AUTONOMY.md).

### Wave 0 Gaps
- [ ] `tests/time_mmio_api.c` - all TIME/MMIO/VI cases (created in 14-01, extended in 14-02/03/04)
- [ ] `tools/time_reference.py` - independent derivation and tag check (14-04)
- [ ] `src/vi.h` - register table and beam (14-02/03)
- [ ] `docs/homebrew-vi-profile.md` - table and project-defined labels (14-05)
- [ ] `build-phase14-baseline/` (gitignored) - pre-change canonical reports for the normalized comparison (14-01, first task)
- [ ] Framework install: none

## Security Domain

`security_enforcement` is enabled (ASVS level 1, block on high) [VERIFIED: .planning/config.json:50-52].

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication / V3 Session | no | library without identities |
| V4 Access Control | no | no principals; guest is untrusted but there is no access model beyond address windows |
| V5 Input Validation | **yes** | guest-controlled addresses, widths and register values; `gc_create_options` size/flags/profile; `gc_guest_time` size; offset-first bounds checks (no pointer formed before the check, `uint32_t` modular EA arithmetic, `size_t` sizes), masks on every register write, clamps in `vi_latch` |
| V6 Cryptography | no | none used; no hand-rolled crypto |
| V7 Error handling | yes | fail-closed refusals: faults and refused calls leave outputs and machine state unchanged and sticky, never an unspecified state |
| V8/V12 Data and file handling | unchanged | content parsing is the existing bounded DOL/ELF parser |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Out-of-bounds RAM access through an alias or an end-of-RAM straddle | Tampering / EoP (host) | `alias_offset` rejects `o > size` and `size > RAM - o` before any pointer arithmetic; alignment checked first; ASan/UBSan lane runs the matrix and fuzz |
| Division by zero / infinite loop from zero VI periods or field lengths | DoS | clamps ensure `ticks_per_half_line >= 12,312` and `field_len` in [1, 2047]; boundary handler is a bounded `if`; fuzz covers zero/max |
| Time arithmetic overflow | Tampering | `uint64_t` ticks, `(uint64_t)` cast before `* 3`, slice math with `room` always >= 1 and `< remaining*3` before the cast to `uint32_t`; seam keeps `next_tick > ticks` |
| Uninitialised `struct_size` in `gc_read_guest_time` | Information disclosure (low) | refusal precedes reading `struct_size`; documented caller obligation; undersized values refused |
| Options struct from a newer caller | Tampering | extra tail ignored only because flags must be 0; unknown profile/flags refused before allocation |
| Guest reading MMIO to infer host state | Information disclosure | VI registers are model state only; no host pointers or clocks exposed; inspectors have no side effects |
| Protected content | Rights | hand-assembled project words only; no firmware/SDK/game bytes; third-party documents read-only, facts re-expressed |

## Sources

### Primary (HIGH confidence)
- libogc `libogc/video.c` and `gc/ogc/video.h` (retrieved 2026-11-24): https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/video.c , .../gc/ogc/video.h - register indexes, NTSC table, init/retrace code, split order, headers (BSD-3 and zlib).
- libogc `gc/tuxedo/ppc/clock.h` (Zlib), `gc/ogc/system.h` (cached/uncached base macros 0x80000000/0xC0000000), `gc/ogc/lwp_watchdog.h`, `LICENSE`: https://raw.githubusercontent.com/devkitPro/libogc/master/ (paths as named).
- YAGCD chapter 5 (VI section 5.3), chapter 1 (legal note 1.4), index: https://hitmen.c02.at/files/yagcd/yagcd/chap5.html , .../chap1.html , .../index.html.
- Dolphin `Source/Core/Core/HW/SystemTimers.cpp/.h`, `VideoInterface.cpp/.h`, `MMIOHandlers.h`, `MMIO.cpp`, `PowerPC/PowerPC.cpp`, `COPYING` (corroboration only, GPL-2.0-or-later): https://raw.githubusercontent.com/dolphin-emu/dolphin/master/ (paths as named).
- MPC750 RISC Microprocessor Family User's Manual, tables 2-19, 2-48, section 2.3.5.1: https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf (local copy sha256 52dd11e0304b42f4ee0a2b108902c1ef9a290673f37521d0eae1ba210f2806be).
- Repository files named inline (read this session): `src/machine.c`, `include/gamecubicle/gamecubicle.h`, `CMakeLists.txt`, `tools/check.py`, `tools/package_check.py`, `tools/forms_reference.py`, `tools/bench.py`, `src/test_alloc.h`, `src/load_plan.h`, `tests/forms_api.c`, `tests/allocation_api.c`, `tests/homebrew_support.h`, `docs/*.md`, `.planning/*`, prior v0.5 research and Phase 13 artifacts.

### Secondary (MEDIUM confidence)
- Nintendo GameCube technical details page (485 MHz CPU, 162 MHz bus): https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html.
- https://en.wikipedia.org/wiki/NTSC (line rate derivation, 30/1.001), https://en.wikipedia.org/wiki/Rec._601 (13.5 MHz).

### Tertiary (LOW confidence)
- Recalled, unfetched: exact 315/88 MHz subcarrier fraction; real-hardware INT/ENB, DPH and RST behavior (all labeled project-defined).

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - no external packages; existing toolchain verified by running the baseline gate (green).
- Architecture: HIGH for time, windows, register offsets and the slice-to-deadline loop (prototyped and benchmarked); MEDIUM for unsourced device edge behavior (labeled).
- Pitfalls: HIGH - each is tied to a hand-derived vector or a measured result.

**Research date:** 2026-11-24
**Valid until:** 2026-12-24 (stable; reopen on a new hardware capture, an unresolved cross-source VI conflict, or a >20% measured advance regression)
