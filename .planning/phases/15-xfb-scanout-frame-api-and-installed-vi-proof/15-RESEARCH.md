# Phase 15: XFB scanout, frame API and installed VI proof - Research

**Researched:** 2026-11-25
**Domain:** deterministic GameCube-core C library: field-end XFB latch, raw YUYV frame API, original compiled VI guest, installed-consumer proof
**Confidence:** HIGH on code seams and API/latch design; MEDIUM on the guest form set (indicative compile, pinned re-probe still required); LOW only where hardware is unverifiable (all latch/geometry rules are project-defined)

Evidence labels: `[code-verified path:lines "quote"]` = file opened this session and the quoted text read (maps to VERIFIED); `[sourced url]` = fetched this session (maps to CITED); `[prototype]` = measured in a throwaway scratch copy of the tree outside the repo, never committed (treat as inference for planning); `[inference]`; `[recalled-unverified]` (maps to ASSUMED). Nothing in the repository was modified; the producer was not run.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
### Public frame API (adopted from the owner-authorized v0.5 synthesis and adversarial review; one coherent set)
- Names pinned by the adversarial review: `gc_query_video`, `gc_read_video`, status values `GC_BUFFER_TOO_SMALL` and `GC_NO_FRAME` appended after `GC_UNSUPPORTED_CONTENT` (values 6 and 7, no renumbering), existing `GC_CAP_VIDEO` (32) set only on `GC_PROFILE_HOMEBREW_VI` (that profile reports 7687|32 = 7719; synthetic 7 and homebrew 1543 unchanged); rejected: `gc_read_video_frame`, dynamic capability, `gc_advance_ex`, callbacks, borrowed pointers — **Reversibility:** one-way — published header names and bit values
- `gc_video_info` is a size-prefixed output struct with all-`uint32_t`/`uint64_t` members (no enum-typed member: enum width is implementation-defined in a one-way layout). `struct_size` is `uint32_t`, set by the caller first, as in `gc_guest_time`; a size other than `sizeof(gc_video_info)` is `GC_INVALID_ARGUMENT` with the output untouched (growth means a new struct or function). Fields: `struct_size`, `flags` (`GC_VIDEO_BLANK` bit; other bits reserved, always 0), `format` (`GC_VIDEO_YUYV422` = 1 as a named `uint32_t` constant; a zero-size blank still reports 1), `width`, `height`, `stride_bytes` (always the packed row `width*2`, 0 for a zero-size blank), `required_bytes` (`stride_bytes*height`), `parity` (0 top/first field, 1 bottom/second), then `uint64_t field_serial` (taken from the VI beam's completed-field count, so the first latch is 1 and `gc_reset` restarts it; documented so consumers re-baseline after reset/load) and `uint64_t latch_tick` (the boundary's own tick, not the clock at the call). Eight `uint32_t` before two `uint64_t` is 48 bytes with no padding, pinned by static assertions. No `pitch` negotiation, no `dropped`, no PPM/RGB output — **Reversibility:** one-way — struct layout and field meanings become a published contract
- `gc_query_video(const gc_machine*, gc_video_info*)` and `gc_read_video(const gc_machine*, gc_video_info*, void *buf, size_t cap)` validate in this fixed order: NULL machine or info (`GC_INVALID_ARGUMENT`), capability (`GC_UNSUPPORTED_CAPABILITY`, before `struct_size` is read, as `gc_read_guest_time`), `struct_size`, `GC_NO_FRAME` before the first field end since create/reset/load, then for `gc_read_video` the buffer rule: `cap != 0 && buf == NULL` is `GC_INVALID_ARGUMENT` (the `gc_read_memory` rule; NULL with `cap == 0` is legal, never guest-dependent), `cap < required_bytes` is `GC_BUFFER_TOO_SMALL` (info filled so `required_bytes` is known, no pixel written — the only status that writes info, carved out of the header's refusal wording and pinned by a test listing exactly which statuses write info), else success writes the info and exactly `required_bytes` bytes. Every other refusal leaves all outputs untouched. Both are const and never advance or mutate the machine — **Reversibility:** one-way — calling convention is published
- A frame is one latched field, not a woven frame: weaving two parities, YUV-to-RGB conversion and PGM/PPM export are host policy (the core does no color conversion; filler bytes of a blank frame are zeros)
### Latch semantics (project-defined, hardware-unverified, stated as such)
- Placement: `vi_boundary` has no RAM access and flips parity before its latch hook, so it only reports "a field ended" (return value); the latch runs in `machine.c` immediately after that boundary call, in the same call that sets the DI status and before the guest's next instruction, using the parity of the field that just ended (the pre-flip parity) and the boundary's own tick for `latch_tick`. At most one boundary falls in one `gc_advance` call, so at most one latch per call: a consumer that queries after every call never sees a serial gap, and split invariance follows from the existing slice-to-deadline rule
- At each field end the machine latches one frame into a buffer allocated at create (VI profile only, at most 720 x 576 x 2 = 829,440 bytes), so later guest RAM writes cannot alter a latched frame (the late-write control is the project's tearing control) and the copy is one bounded pass that never reads outside the validated extent. A blank frame stores flag plus geometry only; its zero bytes are synthesized by `gc_read_video`, so the disabled default and short fields stay cheap (a guest can program a one-half-line field; the fuzz seam budget counts latch cost) — **Reversibility:** costly — latch point and serial rules are observable in goldens and docs; documented as "field-end snapshot, not tear-accurate"
- Picture registers (bases, words-per-line, stride, height from VTR, DCR) are read live at the field wrap. This is a fourth documented project-defined deviation beside the timing registers' next-field-start rule: a flip made after the previous wrap applies to the field ending now, and a mid-field store to the active-lines field gives a latched height that need not equal the beam's active lines (nothing unsafe; a named test case and mutant)
- Geometry comes only from guest registers: width = picture words per line x 16 pixels, source row stride = picture stride x 32 bytes (32-byte units inferred from the 0x2828 default; source tier B only, project-defined), height = active lines per field, base = top-field left base for parity 0 and bottom-field left base for parity 1 (right bases stay storage only). The base is a physical offset into the 24 MiB RAM (not a virtual `0x80...` address; the existing virtual `mapped()` helper is not reused unconverted, and the real guest must mask to physical). Address = the 24-bit field shifted left 5 when that register's own page-offset bit is set; the page-offset bit is honored per register (a guest with the flag only in the top register while the bottom address still needs the shift is a libogc-style case that source docs disagree on — the sources A/B conflict on which registers carry the bit and whether address bits 8:0 are used is logged, one rule is pinned in research with a test of top flag 1 / bottom flag 0, and fixture XFBs are 512-byte aligned so both readings agree). Extent is computed in `uint64_t` as `(height-1)*stride + row_bytes` before any pointer is formed and checked against the 24 MiB RAM — **Reversibility:** costly — register-to-geometry rules are observable
- Precedence for blank decisions is mode checks, then bounds, then extent; the first failing check decides the report. Anything outside the supported subset yields a flagged blank frame with `GC_OK`, never an API error and never host out-of-bounds access: display disabled, non-interlace, 3D, nonzero format, horizontal scale enabled, nonzero x-offset, zero or over-bound width/height (> 720 x 576 or 0), odd base address or extent outside or overflowing RAM (stride is in 32-byte units so it cannot be odd). A blank frame that passed mode and bounds reports its geometry; a blank frame that failed them reports width 0, height 0, `required_bytes` 0 (a zero-byte read succeeds). Zero bytes are not black in YUYV (Y=16, Cb=Cr=128); the docs say the flag, not the bytes, marks blank. This supersedes the "frame unchanged" wording (AC5), woven-frame (AC2) and per-line tearing (AC3) acceptance text in `v0.5-VIDEO.md`
- Reset, `gc_reset` and a successful image replacement clear only the valid flag (no allocation, no pointer swap); a failed replacement keeps the old frame and serial (prepare runs before reset; test it); the beam, registers and clock are untouched by any video call; flat and synthetic profiles gain no behavior and keep refusing both functions
### Original guest, oracle and consumer
- The Phase 13 draft guest (`fixtures/vi-probe/vi_guest.c`) uses placeholder indices; the admitted guest is a new original freestanding C source on the real register table, polling DI0 status (and DPV) and flipping the top/bottom base registers between two buffers across at least three frames, synchronized to the frame wrap (the DI0 reset target fires at the start of the second field, which would flip a frame's top field from the old buffer and its bottom from the new one; the fixture reprograms DI0 to line 1 or detects the DPV wrap, and a "flipped frame" is the field pair serials 2k-1 and 2k); one XFB above 16 MiB (page-offset path) is covered by the compiled guest or a hand-assembled case; no libogc, SDK, vendor header text or protected content — **Reversibility:** costly — admission ancestry (source, recipe, producer, product, independent oracle) becomes retained evidence
- Because the total form bound had zero margin, the final guest source is re-probed with `tools/probe_vi.py` before any form is added; if it exceeds the Phase 13 cut (about ten new semantic forms, FPU, or compiler-runtime helpers) constrain the source first, then, if still over, stop at the recorded gate and return to the owner-visible blocker path (scanout would move to the next milestone)
- Probe the real source before writing the oracle. Independent oracle: a literal source-level band specification written before native execution (as the surface oracle), expected latch geometry derived by `tools/video_reference.py`-style closed form from the register values (not from emulator bytes), tearing/wrong-buffer and wrong-expected-byte controls that must fail, and a hand-assembled negative matrix for the blank cases, a late-write-after-latch control, and an exact-extent case with double-field stride 0x50 and bottom base = A + 1280 (extent 613,120 bytes, buffer end A + 614,400, so an off-by-one mutant is meaningful); Dolphin and the community document stay corroboration only
- The two existing installed/relocated consumer builds run the exact VI fixture through the installed header and archive, read frames through `gc_read_video`, compare all bytes and keep legacy routes and goldens unchanged; no third consumer build, matrix, dependency or cache is added — **Reversibility:** costly — consumer routes are retained package evidence
### Verification and cost
- Native tests: frame-API matrix (no cap, no frame, short buffer, exact buffer, NULL buffer rules, reserved struct sizes, refusal postconditions), blank-case matrix, split-invariance of frame bytes and serials across budgets 1, 17 and 4096, allocation-failure inventory covering the latch buffer, an MMIO/VI write-stream fuzz seam extended to base/stride/width registers and RAM contents, and planted mutants (wrong parity base, lost POFF shift, stale latch, extent off by one)
- Existing pins change deliberately: `tests/allocation_api.c` baseline 3/attempts 3 and capability 7687 become 4 attempts and 7719 for the VI profile only (flat stays 3 and 1543); the post-RAM failure path in `create_homebrew` also frees RAM on latch-allocation failure; `docs/homebrew-vi-profile.md` statements that ENB gates nothing and that there is no scanout, its capability literals and picture-base rows become false and are rewritten; tests use the retained guest product and never rebuild it (SC5)
- Package evidence: `tools/check.py` checks the package receipt against a strict key set, so the consumer VI route adds a hashed VI output entry to the receipt (or retains none) and the new route's output lines are enumerated in the check inventory; PKG-03 includes re-reading LibFuturo's current input contract (sibling read-only) to refresh the gap statement
- Budget: native cost grows by at most 8 s and total stays under 60 s locally; re-measure `tools/bench.py` on an idle host before adding the latch (open Phase 14 advisory) and after; local and non-gating
### Decided autonomously
- [Latch] Q: "Where the latch lives" → Selected: "a static function in `machine.c` called right after the boundary reports a field end; the buffer is allocated with the machine" — internal placement, replaceable behind the pinned behavior tests
- [Latch] Q: "Copy cost" → Selected: "one bounded row-wise copy per field end, no incremental scanout" — measured by the benchmark, per-half-line scanout stays deferred
- [Guest] Q: "Frame geometry of the fixture" → Selected: "standard NTSC field geometry (640 x 240 rows, stride doubled for the interlaced layout) unless the cost data say a smaller picture is needed" — fixture content only, easy to change before admission
- [Guest] Q: "Poll primitive" → Selected: "DI0 status poll with DPV read as the cross-check, bounded wait with a mailbox timeout flag" — guest source detail
- [Verification] Q: "Reference tool" → Selected: "extend `tools/time_reference.py` or add a sibling video reference with its own provenance" — tool layout
- [Process] Q: "Enrollment" → Selected: "one new test executable plus consumer route edits enrolled in one batched `check.py` change and one admission refresh (Phase 13/14 pattern)" — process sequencing
- [Docs] Q: "Where limits are stated" → Selected: "update `docs/homebrew-vi-profile.md`, `docs/qualification.md`, `docs/libfuturo-fit.md` and the header comment together" — doc layout
- [Consumer] Q: "Retained artifact" → Selected: "a hashed receipt entry for the VI route; an optional luma PGM of one latched frame by the consumer only, as host policy, never by the core" — retained-evidence format, consumer-side

### Claude's Discretion
Struct member order and padding (with static assertions), internal names and file layout (`src/vi.h` helpers or a new private header), exact blank-case list ordering and counts of test cases beyond the required matrix, fixture picture size if cost requires, number of frames above three, guest wait budgets, the exact `tools/` name for the video reference, and which review/security artifacts are produced.

### Deferred Ideas (OUT OF SCOPE)
Per-half-line scanout, woven frame/RGB/PPM export, interrupt delivery and the libogc retrace callback path, PAL/other regions, horizontal scaling, right-eye/3D bases, SI input (v0.6), GX clear and EFB copy (v0.7), audio, hardware capture, hosted CI.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| VI-03 | Field-end XFB latch; misprogramming gives a flagged blank frame, never an API error or host OOB | R1-R3: pinned register-to-geometry rule, blank precedence, latch placement; R6 matrix/fuzz/mutants |
| FRAME-01 | `gc_query_video`/`gc_read_video` raw YUYV, `GC_BUFFER_TOO_SMALL`, `GC_NO_FRAME`, refusal postconditions | R4: exact struct, validation order, info-write carve-out, header text list |
| FRAME-02 | `GC_CAP_VIDEO` static on the VI profile only; docs say XFB scanout, no conversion | R3 (cap 7719), R4, R9 (docs) |
| GUEST-01 | Original freestanding C guest, admitted, double-buffers 3+ frames via DI/DPV | R5: vetted design, 7-form projected set, admission layout, re-probe gate |
| GUEST-02 | Every raw pixel of each flipped frame vs literal independent oracle, with controls | R6: band spec, closed forms, digests, controls, mutants |
| PKG-01 | Same two installed/relocated consumer builds run the VI fixture through the VI API | R7: `--vi` route, receipt key, evidence names |
| PKG-02 | Canonical lanes, inventories, allocation coverage, fuzz, split invariance, cost bounds | R6, R7, R8, Validation Architecture |
| PKG-03 | Qualification, profile docs, LibFuturo fit state exact limits and refresh gaps | R9 (and the unresolved sibling-read limit, OQ-2) |
</phase_requirements>

## Summary

The phase is small in new mechanism and large in evidence. The latch is one `static` function in `src/machine.c` called from the single boundary site at `src/machine.c:617`, fed by `vi_boundary` returning "a field ended", one 829,440-byte buffer allocated as a fourth ownership allocation of the VI profile only, and two const copy-out functions. A scratch prototype of exactly this design (outside the repo) ran an indicative-compiled original guest through four flipped frames: 8 field latches at serials 1..8, `latch_tick` = 8,108,100 x serial, pixel bytes equal to an independent Python closed form (all eight FNV-1a-64 digests identical), frame hashes identical across call budgets 1, 17 and 4096, and 0.055 s / 0.067 s / 0.149 s per full run (ASan/UBSan 0.167 s / 0.523 s) [prototype].

Two CONTEXT premises do not survive the sources and are corrected with evidence (R1): (a) libogc (source B, ran on hardware) writes the page-offset flag only into the top-left register and pre-shifts the bottom address, and Dolphin ties the bottom address's shift to the top register's flag, so a literal "own register" rule would misread every libogc-style XFB above 16 MiB; (b) a 640-pixel YUYV row is 1,280 bytes, so the bottom base of the standard double-stride layout (A + 1,280) has address bit 8 set and "512-byte-aligned fixtures" cannot make the A/B low-bit conflict vanish. The recommendation pins ONE rule (top-left flag and x-offset govern both parities; all 24 base bits used) and covers the divergent combinations with hand-assembled vectors.

The compiled guest is feasible inside the Phase 13 cut with real margin: the vetted source below compiled (Homebrew LLVM 21.1.8, indicative only; the same compiler reproduced the 12-form probe of the draft exactly) to only already-implemented forms: new-form set {`or`, `lwzux`, `lhz`, `sth`} plus barriers {`sync`, `eieio`, `dcbf`}, i.e. semantic 4 of 10 and total 7 of 12, versus 9 and 12 for the draft. The constructs that would have broken the cut (`lha`, `mulli`, `rlwimi`, `rlwinm.`, conditional `blr`, `andc.`, `cntlzw`, `crnor`) are listed so the source stays constrained.

**Primary recommendation:** implement the latch exactly as in R3, pin the R1 rule, write the guest and `oracle.json` before any emulator run of it, re-probe with the pinned producer (gate: forms subset of the implemented set, <= 10 semantic, <= 12 total), enroll once (one batched `tools/check.py` edit, one `--admit`), and put the VI proof into the two existing consumer builds as a `--vi` route with a hashed receipt entry and no retained PGM.

## Project Constraints (from CLAUDE.md / AGENTS.md)

- Portable C core; one deterministic machine behind a native interface; host clocks, filesystem and presentation stay outside; no color conversion in the core.
- Physical guest facts are `project-defined` unless independently sourced; claim only what evidence supports; separate owner decisions, proposals, code observations, historical reports, executed evidence, unknowns.
- No protected firmware/games/SDKs/saves; no libogc linking or vendor header text in guest or fixtures; admit fixture source, build tools, generated bytes and oracle ancestry separately (provenance, rights, independent expected-result ancestry).
- Executable/container inputs are bounded untrusted data; never trust guest register values (extent in `uint64_t` before any pointer).
- Follow `.planning/AUTONOMY.md`: automate verification early with negative controls and explicit named inventories; inspect measured CI cost after runs; prefer small flat dependencies (copy small mechanisms, memory note "prefer copy over dependency"); record lessons; end with outcome, blocker, next actor.
- Public artifacts are self-contained: public citations only; no personal paths, private workspace locators or sibling-project paths; sibling projects read-only and never modified.
- Canonical gates: `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` (`.planning/config.json` `workflow.test_command`, checked by `validate_regression_routing`).

## Architectural Responsibility Map

| Capability | Primary tier | Secondary | Rationale |
|------------|--------------|-----------|-----------|
| XFB address/stride/mode programming, double-buffer flip, frame-wrap sync | Guest program (compiled C) | Core VI register file (`src/vi.h`) | The guest writes registers and polls DI/DPV; the core only stores and times |
| Field-end boundary detection and serial/tick | Core beam (`src/vi.h`) | — | Pure function of model ticks; already split-invariant |
| Register-to-geometry decision (blank rules) | Core pure helper (`src/vi.h`) | tests/oracle | Needs no RAM; unit-reasonable and mutant-friendly |
| XFB copy into the latch buffer | Core machine (`src/machine.c`) | — | Needs RAM and the boundary's own tick; bounded one pass |
| Frame delivery (`gc_query_video`, `gc_read_video`) | Public C API | Core | Caller-owned copy-out, no borrowed pointers, const |
| YUV->RGB, PGM/PPM, presentation, calibration | Host/consumer policy | — | Core performs no conversion; consumer hashes raw bytes |
| Pixel/geometry oracle and derivation | Evidence tooling (JSON + Python stdlib) | native tests | Independence from emulator bytes |
| Admission, provenance, install/relocation proof | `tools/build_vi.py`, `tools/check.py`, `tools/package_check.py`, `consumer/` | CTest | Existing pattern (surface route) |

## Standard Stack

| Component | Version | Purpose | Note |
|-----------|---------|---------|------|
| C17, `-Wall -Wextra -Wpedantic -Werror` | Apple clang 21.0.0 (host), strict C17 enforced by `check.py` | core, tests, consumer | [code-verified CMakeLists.txt:23-28] |
| CMake / CTest | 4.4.3 (min 3.24) | build, install, test inventory | [code-verified CMakeLists.txt:1] |
| Python stdlib only | 3.14.4 | `tools/check.py`, `build_vi.py`, `video_reference.py` | no third-party modules |
| Pinned producer | Zig 0.17.1 / Clang 22.1.8, aarch64-macOS | compiles the guest once (explicit, outside the gate) | archive cached outside the repo per STATE.md; authenticate with `tools/producer.py verify` [code-verified tools/producer.py:9-11] |
| OpenSSL 3 | 3.6.3 on PATH | minisign verification in `producer.py` | system LibreSSL lacks `-rawin` (LESSONS Phase 13) |

No external package is installed or added (no npm/pip/cargo): the Package Legitimacy Audit is not applicable; `package-legitimacy` was not run. Homebrew LLVM 21.1.8 was used only for indicative compiles in scratch space; it is not evidence and not a dependency.

## Resolved facts

### R1. Page-offset flag and address-bit rule (item 1)

- Table rows [code-verified src/vi.h:73-80 `[0x1C >> 1] = {0x1FFF, 0x0000, GC_VI_RW}` "page-offset 12, x-offset 11:8, address 23:16" / `[0x1E >> 1] = {0xFFFF, 0x0000, GC_VI_RW}` / `[0x24 >> 1] = {0x1FFF, ...}` / `[0x26 >> 1] = {0xFFFF, ...}`]: left bases only matter (right bases stay storage). Field = `((hi & 0xFF) << 16) | lo` (24 bits); hi bit 12 = POFF, hi bits 11:8 = X offset.
- Recorded conflict [code-verified 14-VI-SOURCES.md L4/L5; docs/homebrew-vi-profile.md "picture base low bits", "page-offset flag and right-picture masks"]: A puts flag and offset in both left registers and calls address bits 8:0 unused; B sets the flag only in the top-left register and writes all 16 low bits.
- Re-fetch (needed: the repo records the conflict but not which register governs the bottom address). libogc `video.c` bytes are identical to the Phase 14 record (sha256 `b17c222e1ff9492e4333674a2a603a6cc25f8ba0368c2d1c68270525c275eb11`) [sourced raw.githubusercontent.com/devkitPro/libogc/master/libogc/video.c]. Facts only: B computes one shift decision for all four physical bases (shift every base right by 5 and set the flag when any base is at or above 0x01000000), writes the flag and the x offset only into the top-left high half, and writes only address bits 23:16 into the bottom-left high half. B's interlaced mode sets bottom base = top base + (words per line x 32) and the stride register to `(WPL << 8) | (2 x WPL)`, i.e. 0x2850 and +1,280 bytes for 640 pixels. Dolphin (corroboration only, GPL, never copied; `VideoInterface.cpp` sha256 `9a5f9df5f0b9589667ba674087ceb552b225c02b59394692dcc8909f7e29ad23`, `VideoInterface.h` sha256 `8c51083c28a3e3cca496f71668900a83a31e44cb484bf7a8f2861927c953e668`, fetched 2026-11-25): 24-bit base field, a comment that the page offset seems to exist only in the top register, and the bottom address is shifted according to the top register's flag [sourced raw.githubusercontent.com/dolphin-emu/dolphin/master/Source/Core/Core/HW/VideoInterface.cpp and VideoInterface.h].
- **Pinned rule (one rule, hardware-unverified, project-defined):** (1) address = POFF ? field << 5 : field, using all 24 field bits; (2) POFF and the X offset are read from the TOP-left high half and apply to BOTH parities; the bottom-left high bits 12:8 are stored and ignored; (3) a nonzero X offset is a mode failure (blank). Evidence: B ran on hardware and cannot work under a per-register rule above 16 MiB; B's own double-field layout needs address bit 8 (+1,280 = 0x500) so A's "bits 8:0 unused" is contradicted [inference from sourced B]; any guest that sets both flags equal (A style) behaves identically under every reading.
- **This corrects the CONTEXT sentence "honored per register" and the "512-byte aligned so both readings agree" premise** (1,280-byte rows put bit 8 in the bottom base). The planner must acknowledge the correction (OQ-1). Cost of the alternative (literal per-register rule) is two lines in the geometry helper and two vector expectations; fixtures and guest are unaffected because the guest sets both flags equal.
- **Fixture alignment:** buffers are 32-byte aligned (A phys `0x00100000`, B phys `0x01000000`); the guest sets the flag in both left registers (equal) for B and clears both for A, so the compiled guest is rule-agnostic.
- **Rule tests (hand-assembled, expected values from `tools/video_reference.py`):** P1 top flag 1 / bottom flag 0 with a pre-shifted bottom address (libogc style) -> both fields read the shifted data; P2 top 0 / bottom 1 with the bottom field's data at the unshifted low address -> bottom reads `field` unshifted (pins "bottom flag ignored"); P3 both 1; P4 both 0 below 16 MiB; P5 unshifted base with bit 8 and bit 5 set (A would floor to 512) reads exactly there; P6 X offset 1 in top -> both fields blank zero-size, X offset in bottom only -> not blank.

### R2. Blank-frame conditions and precedence (item 2)

Derived from the register rows [code-verified src/vi.h:59 `[0x00 >> 1] = {0x3FFF, 0x0F06, GC_VI_RW}` "active lines per field 13:4"; :60 `[0x02 >> 1] = {0x03FF, 0x0000, GC_VI_RW}` "enable 0, reset 1, non-interlace 2, 3D 3, latch0 5:4, latch1 7:6, format 9:8"; :91 `[0x48 >> 1] = {0x7FFF, 0x2828, GC_VI_RW}` "words per line 14:8, stride 7:0"; :92 `[0x4A >> 1] = {0x11FF, 0x0100, GC_VI_RW}` "enable 12, step 8:0"]. The first failing tier decides the report; failures inside one tier are indistinguishable.

| Tier | Condition (each yields `flags = GC_VIDEO_BLANK`, GC_OK) | Report |
|------|-------------------------------------------------------|--------|
| 1 mode | DCR bit 0 = 0 (disabled, the reset state); DCR bit 2 = 1 (non-interlace); DCR bit 3 = 1 (3D); DCR bits 9:8 != 0 (format); HSR (0x4A) bit 12 = 1 (scale enabled); top-left hi bits 11:8 != 0 (X offset). DCR bit 1 (reset) and bits 7:4 (latch enables) are ignored | width 0, height 0, `stride_bytes` 0, `required_bytes` 0 |
| 2 bounds | width = WPL x 16 with WPL = 0x48 bits 14:8 equal 0 or above 45 (width > 720); height = VTR bits 13:4 equal 0 or above 576 | same as tier 1 |
| 3 address/extent | base odd (bit 0 of the shifted address; stricter alignment is NOT required, 2 mod 4 passes); `extent = (height-1) x (STD x 32) + width x 2` in `uint64_t`; blank when base > 24 MiB or extent > 24 MiB - base | geometry reported: width, height, `stride_bytes` = width x 2, `required_bytes` = `stride_bytes` x height; zero bytes synthesized on read |

Notes: STD (stride 7:0) = 0 or less than the row size is legal (rows alias; no rule added). Maximum output 720 x 576 x 2 = 829,440 bytes; maximum extent (575 x 8,160 + 1,440 = 4,693,440) and shifted base (0xFFFFFF << 5 = 0x1FFFFFE0) cannot overflow `uint64_t`. With POFF the base is a multiple of 32, so an extent end exactly at RAM end, +32 and -32 are the reachable edge trio (a +2 or +1 overshoot needs POFF = 0 and cannot reach 24 MiB); [prototype] exact fit read valid, +32 blank, odd bottom base blank with geometry. Precedence tests: ENB = 0 and bad extent -> zero geometry; bad width and bad extent -> zero geometry; bad extent only -> geometry.

### R3. Field-end latch plan against the real code (item 3)

- `vi_boundary` (`src/vi.h:143` `static inline void vi_boundary(gc_vi *v) {`; the field branch at :147-153 contains `++v->fields;`) becomes `static inline int` returning 1 exactly when that branch ran; update the stale hook comment at :138 ("a later plan latches the picture base here"). Its one caller is `src/machine.c:617` [code-verified `if (m->timed && m->ticks >= m->vi.next_tick) vi_boundary(&m->vi);`; no test includes `vi.h`].
- Call site: capture `const uint64_t at = m->vi.next_tick; const unsigned parity = m->vi.parity;` BEFORE the call (parity flips and `next_tick` advances inside), then `if (vi_boundary(&m->vi) && m->video) video_latch(m, parity, at);` with `video_latch` `GC_NOINLINE static`. `field_serial` = `m->vi.fields` after the call (first latch 1, restarts at `vi_reset`); `latch_tick = at`. Picture registers are read live after the call (the call only changes timing registers through `vi_latch`, not the picture rows). `latch_tick = at` equals `m->ticks` at this point for every public-API run (boundary ticks are multiples of 36; the seam-only `gc_test_time_set_ticks` can break that), so a mutant using `m->ticks` there is equivalent; a mutant that stamps the clock at read time is detectable (more instructions retire after the boundary inside the same call) [inference + prototype].
- Pure helper in `src/vi.h` (keep `src/vi.h` bound in `producer_evidence` without new list entries; avoid a new private header): `vi_scan_geometry(const gc_vi*, parity, uint32_t ram_size, out)` implements R1/R2 with no pointers; `machine.c` does the bounded row copy: `for r < height: memcpy(video + r*row, ram + base + r*step, row)` after the helper proved `base + extent <= ram_size`; a blank stores flag + geometry only, zeros synthesized by `gc_read_video`.
- State: `struct gc_machine` gains `uint8_t *video; gc_video_info video_info; uint8_t video_valid;` (+ a profile-row/`scanout` flag copied at create, matching the "behavior reads flags, never profile ids" pattern [code-verified machine.c:51-52 comment]). Row 3 of the descriptor table becomes `GC_HOMEBREW_CAPS | GC_CAP_GUEST_TIME | GC_CAP_MMIO | GC_CAP_VIDEO` (7719) [code-verified machine.c:99 `{GC_HOMEBREW_VI_PROFILE, GC_HOMEBREW_CAPS | GC_CAP_GUEST_TIME | GC_CAP_MMIO, 1, 1, 1},`].
- Sites: `create_homebrew` (machine.c:331-345) allocates after RAM (attempt 4: payload 1, machine 2, RAM 3, latch 4) only when the row has `GC_CAP_VIDEO`; its latch failure frees RAM, payload and machine (move the `row` lookup above the RAM allocation); `gc_destroy` (:303-307) frees `m->video` (NULL elsewhere; `gc_owned_free(NULL)` leaves the outstanding count alone [code-verified machine.c:28-31 `if (p) --allocation_outstanding;`]); `gc_reset` (:251-269) adds `m->video_valid = 0;` after `vi_reset` (no allocation, no pointer swap); `gc_load_homebrew` (:359-367) needs no edit: `prepare_homebrew` runs before `gc_reset`, so a failed replacement keeps frame and serial (test it), a successful one clears only the valid flag; `gc_load` is synthetic-only; `gc_query_video`/`gc_read_video` gate with `gc_require_capabilities(m, GC_CAP_VIDEO)` exactly like `gc_read_guest_time` (:640-648). `gc_test_alloc_fail_at` accepts 1..16, so attempt 4 is reachable [code-verified machine.c:11-12].

### R4. Public header design (item 4)

```c
/* additive; gc_status values appended: GC_BUFFER_TOO_SMALL == 6, GC_NO_FRAME == 7 */
#define GC_VIDEO_BLANK   UINT32_C(1)       /* flags bit; other bits reserved, always 0 */
#define GC_VIDEO_YUYV422 UINT32_C(1)       /* format; bytes Y0 Cb Y1 Cr, a blank still reports 1 */
#define GC_VIDEO_MAX_WIDTH UINT32_C(720)   /* additive: lets a consumer size its buffer */
#define GC_VIDEO_MAX_HEIGHT UINT32_C(576)
#define GC_VIDEO_MAX_BYTES UINT32_C(829440)
typedef struct gc_video_info {
    uint32_t struct_size, flags, format, width, height, stride_bytes, required_bytes, parity; /* 8 x 4 = 32 */
    uint64_t field_serial, latch_tick;                                                       /* offsets 32, 40; 48 total */
} gc_video_info;
gc_status gc_query_video(const gc_machine *machine, gc_video_info *info);
gc_status gc_read_video(const gc_machine *machine, gc_video_info *info, void *buf, size_t cap);
```

- Static assertions go in `tests/video_api.c` (as `tests/time_mmio_api.c` does for `gc_guest_time`) and in `src/machine.c`, NOT in the public header (`_Static_assert` is not C++; the header has `extern "C"` guards [code-verified header:7-9]): `sizeof == 48`, `offsetof(field_serial) == 32`, `offsetof(latch_tick) == 40`, `GC_UNSUPPORTED_CONTENT == 5`, `GC_BUFFER_TOO_SMALL == 6`, `GC_NO_FRAME == 7`, `GC_CAP_VIDEO == 32` [code-verified header:51 `#define GC_CAP_VIDEO UINT32_C(32)`; header:19-20 enum order `GC_MALFORMED_CONTENT, GC_UNSUPPORTED_CONTENT`].
- Validation order (CONTEXT, restated as test table): (1) NULL machine or info -> INVALID_ARGUMENT; (2) capability absent -> UNSUPPORTED_CAPABILITY (before `struct_size` is read); (3) `struct_size != 48` -> INVALID_ARGUMENT; (4) no latch since create/reset/load -> NO_FRAME; (5) read only: `cap != 0 && buf == NULL` -> INVALID_ARGUMENT; (6) read only: `cap < required_bytes` -> BUFFER_TOO_SMALL (info filled, no byte written); (7) OK writes info and exactly `required_bytes`. Pinned consequence: `cap != 0 && buf == NULL` before the first frame returns NO_FRAME (step 4 precedes step 5); a zero-size blank succeeds with `buf == NULL, cap == 0`. Statuses that write `*info`: OK (both calls) and BUFFER_TOO_SMALL (read only); every other refusal leaves all outputs and state untouched (poison-fill test).
- Header text that must change [code-verified include/gamecubicle/gamecubicle.h]: line 81 "On error, caller output parameters and machine state are unchanged." (add the one carve-out: `gc_read_video` returning `GC_BUFFER_TOO_SMALL` fills `*info` and writes no pixel); line 141 "Invalid ranges/arguments preserve output and state." (same pointer); lines 106-114 `gc_create_homebrew_ex` comment (VI profile also has a field-end latch and frame API); line 123 "homebrew-vi-1 adds GUEST_TIME|MMIO." -> adds GUEST_TIME|MMIO|VIDEO; the `gc_status` enum; new block comment stating: a frame is one latched field (not woven), raw YUYV with no conversion, `field_serial` = fields completed since create/reset/replacement (first latch 1; re-baseline after reset/load), `latch_tick` is the boundary's tick not the call-time clock, `struct_size` must equal `sizeof` exactly (growth is a new struct/function), zero bytes of a blank are not black (Y 16, Cb/Cr 128), the flag marks blank, latch is "field-end snapshot, not tear-accurate", model time never hardware cycles (keep the `TIME_PHRASES` `check.py:178` phrases "never hardware cycles" and "model_version" in the header).

### R5. The original guest: re-probe feasibility and design (item 5)

- Probe record [code-verified fixtures/vi-probe/probe-report.json:36-41 `"new_form_count_max": 12`, `"new_form_count_semantic_max": 10`, `"cut_verdict": "within-cut"`, and :231-232 `"new_form_count": 12`, `"new_form_count_semantic": 9`]: the draft has zero total margin. Counting rule and cut are frozen constants in `tools/probe_vi.py` (`CUT_SEMANTIC_MAX = 10`, `CUT_TOTAL_MAX = 12` [code-verified :91-92]); a form is "new" when the phase-start interpreter refused it. All twelve forms are now implemented [code-verified src/machine.c:414-475 `stbx`, `lwzux`, `subf`, `or`, `cmpl`, barriers `0x7c0004ac`/`0x7c0006ac`, `dcbf`; :508-516 `case 28:` `andi.`; :517-533 `stb`/`sth`/`lhz`].
- **Indicative re-probe [prototype/inference]:** the existing draft compiled with Homebrew LLVM 21.1.8 and the pinned flags reproduces exactly the recorded 12-form set (calibration). The vetted source below (same flags, `--target=powerpc-unknown-none`) gives forms `or` x26, `lwzux` x1, `lhz` x3, `sth` x21 (+ barriers `sync` 4, `eieio` 4, `dcbf` 1), everything else existing (`addi addis b bc bclr bl cmpi cmpli lwz mflr mtlr mtctr ori rlwinm stw stwu`), no FPU, no unclassified word, no undefined symbol: semantic 4 / total 7 against 10 / 12. The pinned Clang 22.1.8 may differ; the plan MUST re-probe with the pinned producer before admission.
- **Hard gate for the plan (constrain-then-stop, CONTEXT):** after the pinned compile, `probe_vi.analyze` must show `new_forms` a subset of the implemented twelve (`31/444.rc0 31/55.rc0 40 44 31/598.rc0 31/854.rc0 31/86.rc0` here), <= 10 semantic, <= 12 total, no FPU/undefined/unclassified. Any other form (a 13th) needs FORM-01 work only if the total stays <= 12; otherwise constrain the source; if still over, stop at the recorded gate (owner-visible blocker, scanout moves to the next milestone). Add the same subset assertion to `tools/build_vi.py --check` (offline opcode-inventory gate, v0.5-VERIFICATION-RIGHTS suggestion (c)).
- **Constructs that produced unimplemented forms in my first drafts, with the fix:** `x & 0x8000` on a 16-bit load -> `lha` (read the DI0 status as a 32-bit word and test `(int32_t)w < 0`, giving `lwz; cmpwi; blt`; `& 0x9000 == 0x9000` -> `andc.`); runtime row index x 2,560 -> `mulli` (call a `noinline` `fill_row(row, word)` and add a constant pointer step); `(a|b) >> 24` test -> `rlwinm.`/`rlwimi` (precompute the register halves as constants, below); `bool` chains with early returns -> `bclr` conditional, `crnor`, `crandc`, `cntlzw`, `cmpli` into CR1 (single exit, explicit `goto`, no `&&` on call results); `0x9000` mask tests. Keep functions with loops `static noinline`; no 64-bit math, no signed compares of registers, no byte access, no division/modulo/multiply by non-powers of two.
- **Design (all register offsets from the real table; guest uses the same `0xCC002000` base):**
  1. `DI0 high = 0x1001`, `DI0 low = 0x0001` (enable, VCT 1, HCT 1): the compare fires at frame half-line 0, the frame wrap [code-verified vi.h:157 `frame_half_line == 2u * (vct - 1u) + (hct > v->hlw ? 1u : 0u)`; DI1 reset rows :85-86 `{0x13FF, 0x1001, GC_VI_DI_HIGH}` / `{0x03FF, 0x0001, GC_VI_RW}` are the same program]. The reset DI0 (VCT 263, HCT 430) fires at the START of the second field and would tear the pair (CONTEXT). Acknowledge with a 16-bit store of `0x1001` (bit 15 clear clears the status, keeps enable and line).
  2. Poll = 32-bit word load at offset 0x30 (two halves, one consistent sample) with `(int32_t)w < 0`, bounded by a 4,000,000-iteration `bdnz` loop (about 1.26 M iterations needed per frame: (5.4 M - 0.37 M) / 4 instructions per poll [inference from the prototype's counts]) and a mailbox timeout flag; then read DPV (offset 0x2C) once as the cross-check, expected 1 after every wrap (frame half-line 0).
  3. `PICTURE_STRIDE` (0x48) = `0x2850` (WPL 40 = 640 px, double-field stride 80 x 32 = 2,560 B); `DCR` = `0x0001`; VTR left at reset (ACV 240).
  4. Base registers are compile-time constants (physical A `0x00100000`: top hi/lo `0x0010/0x0000`, bottom `0x0010/0x0500`; physical B `0x01000000`, shifted: top `0x1008/0x0000`, bottom `0x1008/0x0028`, flag set in both halves). The linker script asserts `ADDR(.xfb_a) == 0x80100000`, `ADDR(.xfb_b) == 0x81000000`, sizes 614,400, and B's end <= `0x81800000`. This is the XFB-above-16-MiB coverage: B (frames 2 and 4) needs POFF; the dynamic mask-and-branch variant is covered by hand-assembled programs (it compiled to `rlwinm.`/`rlwimi`). The guest still masks nothing at run time; the physical-mask requirement is met by the constants and the linker assert.
  5. Loop: paint A (palette frame 1) -> `dcbf` flush loop -> `sync` -> program bases A -> enable -> for frames 2..4: paint the other buffer, flush, `sync`, wait for the wrap, record DPV, flip (4 `sth` + `eieio`); final wait for wrap 4; mailbox `[0] = 4` (frames done), `[1]` timeout flag, `[3..5]` DPV observations. Keep the draft's conventional barrier-bearing shape (cache flush, `sync`, `eieio`) so the instruction mix stays near the Phase 13 deciding variant.
  6. Timeline [prototype, LLVM 21 build]: buffer A fully painted by retired 312,529; first latch at 2,702,700 (large margin); the DPV records land at retired 5,405,417 / 10,810,813 / 16,216,213 (wrap k at 5,405,400 k plus 13 to 17); completion at 21,621,613. Do not pin the +13..17 offsets in tests (compiler-dependent); pin the closed-form field and wrap ticks.
  7. Layout: `fixtures/vi/{vi_guest.c,start.s,link.ld,recipe.json,oracle.json,admission.json,fixture.elf}`; `start.s` as the surface one (`lis 1,0x8001; ori 1,1,0; bl vi_main; b .`); sections `.text 0x80003100`, `.input 0x80004000` (palette, 32 words = 128 B), `.mailbox 0x80008000` (NOLOAD, 32 B), `.xfb_a 0x80100000` and `.xfb_b 0x81000000` (NOLOAD, `aligned(32)`); the object stores NOLOAD arrays as PROGBITS but the linker script drops them from the file [prototype object listing]. Expect an ELF of about 2 KB (surface is 1,080); the consumer pins the exact size after the compile.
- Vetted guest skeleton (original, compiles to the 7-form set; palette words are generated from the oracle formula in R6):

```c
#include <stdint.h>
#define VI_BASE UINT32_C(0xCC002000)
enum { VI_DCR = 0x02/2, VI_TFB_HI = 0x1C/2, VI_TFB_LO = 0x1E/2, VI_BFB_HI = 0x24/2, VI_BFB_LO = 0x26/2,
       VI_DPV = 0x2C/2, VI_DI0_HI = 0x30/2, VI_DI0_LO = 0x32/2, VI_STRIDE = 0x48/2 };
#define FRAMES 4u
#define ROW_WORDS 320u            /* 640 px x 2 bytes / 4 */
static volatile uint16_t *const vi  = (volatile uint16_t *)VI_BASE;
static volatile uint32_t *const viw = (volatile uint32_t *)VI_BASE;
volatile uint32_t xfb_a[2u*240u*ROW_WORDS] __attribute__((section(".xfb_a"), aligned(32)));
volatile uint32_t xfb_b[2u*240u*ROW_WORDS] __attribute__((section(".xfb_b"), aligned(32)));
volatile uint32_t palette[FRAMES*8u] __attribute__((section(".input"), aligned(4))) = { /* 32 literal words */ };
volatile uint32_t vi_mailbox[8] __attribute__((section(".mailbox"), aligned(4)));
static const uint16_t base_regs[2][4] = { {0x0010u,0x0000u,0x0010u,0x0500u}, {0x1008u,0x0000u,0x1008u,0x0028u} };
__attribute__((noinline)) static void fill_row(volatile uint32_t *row, uint32_t word) { for (uint32_t i = 0; i < ROW_WORDS; ++i) row[i] = word; }
__attribute__((noinline)) static void paint(volatile uint32_t *buf, uint32_t frame) {
    const volatile uint32_t *pal = palette + frame * 8u;
    for (uint32_t parity = 0; parity < 2u; ++parity) {
        volatile uint32_t *row = buf + parity * ROW_WORDS;
        for (uint32_t band = 0; band < 4u; ++band) {
            const uint32_t word = pal[parity * 4u + band];
            for (uint32_t r = 0; r < 60u; ++r) { fill_row(row, word); row += 2u * ROW_WORDS; }
        }
    }
}
__attribute__((noinline)) static void flush(const volatile uint32_t *buf) {
    for (uint32_t line = 0; line < (2u*240u*ROW_WORDS)/8u; ++line) { __asm__ volatile("dcbf 0,%0" ::"r"(buf) : "memory"); buf += 8; }
}
static void flip(uint32_t which) {
    const uint16_t *r = base_regs[which];
    vi[VI_TFB_HI] = r[0]; vi[VI_TFB_LO] = r[1]; vi[VI_BFB_HI] = r[2]; vi[VI_BFB_LO] = r[3];
    __asm__ volatile("eieio" ::: "memory");
}
__attribute__((noinline)) static uint32_t wait_wrap(void) {
    uint32_t seen = 0;
    for (uint32_t n = 0; n < 4000000u; ++n) { if ((int32_t)viw[0x30/4] < 0) { seen = 1; break; } }
    if (seen) vi[VI_DI0_HI] = 0x1001u;                       /* bit 15 clear: acknowledge */
    return seen;
}
void vi_main(void) {
    vi[VI_DI0_HI] = 0x1001u; vi[VI_DI0_LO] = 0x0001u; vi[VI_STRIDE] = 0x2850u;
    paint(xfb_a, 0); flush(xfb_a); __asm__ volatile("sync" ::: "memory");
    flip(0); vi[VI_DCR] = 0x0001u;
    for (uint32_t frame = 1; frame < FRAMES; ++frame) {
        const uint32_t which = frame & 1u;
        paint(which ? xfb_b : xfb_a, frame); flush(which ? xfb_b : xfb_a); __asm__ volatile("sync" ::: "memory");
        if (!wait_wrap()) { vi_mailbox[1] = 1u; goto done; }
        vi_mailbox[2 + frame] = vi[VI_DPV];
        flip(which);
    }
    if (wait_wrap()) vi_mailbox[0] = FRAMES; else vi_mailbox[1] = 1u;
done: ;
}
```

### R6. Oracle design (item 6)

- **Literal band spec** (`fixtures/vi/oracle.json`, authored before the guest is ever run through the emulator; copy `fixtures/surface/oracle.json` shape: `ancestry`, geometry, palette words, addresses, mailbox, stack reservation): field 640 x 240, `group_bytes` `[Y0, Cb, Y1, Cr]`, 4 bands of 60 rows, per frame f in 1..4 and parity p (0 top / 1 bottom) and band b: `Y = BASE[b] + 2*(f-1) + p` with `BASE = [16, 80, 160, 224]` (max 231, inside 16..235), `Cb = 96 + 16*(f-1)`, `Cr = 160 - 16*(f-1)` (distinct, so a Cb/Cr swap and a frame mix-up are caught). Serial s shows frame `(s+1)//2` and parity `(s-1) % 2`. Word = `Y<<24 | Cb<<16 | Y<<8 | Cr`. [prototype] reference FNV-1a-64 (standard offset basis `0xcbf29ce484222325`) of the eight 307,200-byte fields, (the prototype's own per-field hashes equal the same derivation under the prototype's consistently used, mistyped offset basis, so the latched bytes equal the derived bytes): s1 `9237cfc6a72fe325`, s2 `f2822221ec490325`, s3 `f5919c25e1556325`, s4 `db2d77bccfd6c325`, s5 `4d0c804655b46325`, s6 `f7179619ea9d8325`, s7 `76c21722bc73e325`, s8 `282f93b8524b4325`; all eight concatenated (2,457,600 bytes) `83d3f1f296c72325`. Re-derive them in `video_reference.py`; do not copy them without the derivation.
- **Closed forms (numbers):** field 8,108,100 ticks = 2,702,700 retired; frame 16,216,200 ticks = 5,405,400 retired; serial s latches at retired 2,702,700 x s with `latch_tick` 8,108,100 x s and parity `(s-1)%2` [code-verified docs/homebrew-vi-profile.md "Polled timing" table; prototype ticks match]; wrap k at retired 5,405,400 k; guest completes about 21,621,613 retired (not pinned). Field output 640 x 240: `stride_bytes` 1,280, `required_bytes` 307,200; source row step 2,560; extent 613,120; double buffer 614,400; bottom base = top + 1,280; maximum 829,440. With budget 4096 about 660 `gc_advance` calls per field, 5,280 calls for eight fields.
- **Reference tool** `tools/video_reference.py` (copy `time_reference.py` layout: docstring with the two command lines, stdlib only, no `os`/`subprocess`/`ctypes` import, `-I`, explicit-path import of `time_reference`/`forms_reference` read-only for NTSC anchors and ISA encoders): (1) register-field decode and `geometry(regs, parity, ram)` from the R1/R2 rules as its own implementation; (2) band spec read from `oracle.json`; (3) per-field FNV-1a-64 and the 8 x 307,200 total; (4) tagged-literal check of `tests/video_api.c` (`/* ref:vid_... */`, one tag per id, no unknown tag), `--check` and `--self-test` (flipped literal, renamed tag, duplicated tag, known answers).
- **Controls that must fail** (flags of `video_api`, exit 42, exact stderr marker, validated by `check.py` like `FORMS_WRONG_RESULT`): `--wrong-result` (generic), `--wrong-buffer` (serial 3 compared with frame 1's expected field), `--wrong-byte` (one expected byte flipped at a band edge, row 59/60). Tearing control: a hand-assembled program flips the base after the top-field latch (pair 1,2 shows old top / new bottom); the test asserts the pair differs from both untorn expectations and that an untorn comparison rejects it.
- **Hand-assembled matrix** (programs of literal words in a DOL image with one text and one or two data sections whose bytes are a closed-form pattern `byte(i) = ((i * 2654435761) >> 24) & 0xFF` computed independently; first latch at retired 2,702,700, about 5-8 ms per case): ~28 blank cases (ENB 0; NIN; 3D; format 1/2/3; HSR; X offset in top; WPL 0, 45 valid, 46; ACV 0, 576 valid, 577; odd base; extent end at RAM -32 valid / exact fit valid / +32 blank; base beyond RAM; shifted base 0xFFFFFF; precedence trios), POFF P1..P6, geometry edges (720 x 576 = 829,440), STD 0/32-byte rows, the exact-extent case `A = 0x01800000 - 614,400 = 0x0176A000`, `STD 0x50`, bottom base A + 1,280, extent 613,120, buffer end A + 614,400 (B-style: flag in top, address >> 5; [prototype] valid), and an off-by-one variant (bottom A + 1,312 blank).
- **Latch-timing cases:** late write after latch (a `mtctr`/`bdnz` self-loop retires C instructions, so a store after `S + 1 + C` retired; choose it just past 2,702,700 inside the same 4096-call: `gc_read_video` shows OLD bytes while `gc_read_memory` shows NEW, and the next field shows NEW); a flip made after the previous wrap applies to the field ending now; a mid-field VTR height store latches the stored height; one-half-line fields (serial advances every ~5,148 retired, never a gap across 4096-calls, blank frames cost flag only).
- **Split invariance:** hash (serial, parity, flags, geometry, `latch_tick`, bytes) per latch over budgets 1, 17, 4096 plus an irregular mix, for the guest and four hand programs [prototype: identical].
- **Fuzz seam (`video_stream_fuzz`):** 48 seeded programs; random 16-bit stores biased to boundary values into DCR, VTR, STD/WPL, HSR, the four left/right base halves and timing halves (short fields after the first), pseudo-random RAM in a data section; each run at 4096 and 17 (8 of them also at 1) compared by per-latch hash; invariants after every call: query status in {OK, NO_FRAME}, `required_bytes <= 829,440`, `blank => bytes zero`, `non-blank => bytes equal the pattern at the independently computed address`, serials contiguous; non-vacuity gates (counts of non-blank, blank-with-geometry, blank-zero-size, BUFFER_TOO_SMALL observed all > 0). ASan/UBSan lane is the OOB oracle.
- **Planted mutants** (scratch `git archive` copies, one textual replacement matching once, unmutated control first, 30 s timeout counted as detected; logs gitignored): wrong parity base; lost `<< 5`; per-register POFF instead of top-governs (P1/P2); stale latch (not refreshed / previous serial's bytes); latch after the parity flip; `latch_tick` stamped at read time; extent `>=`; extent formula `height*step`; odd-base check removed; HSR check removed; X-offset check removed; blank returns stale bytes; copy one row short; serial `fields-1`. Equivalent (documented, not claimed tested): `at` vs `m->ticks` at latch; `required_bytes` computed from `stride_bytes` vs `width*2`.

### R7. Packaging (item 7)

- `tools/check.py` single batched edit [code-verified lines]: `CTEST_REQUIRED` (:28) += `video_api`; new `VIDEO_REQUIRED` (12 names, see Validation Architecture), `VIDEO_WRONG_RESULT`, and four `*_video_reference*` functions copied from the `time_*` ones (:394-457); `ALLOCATION_REQUIRED` (:55) stays unchanged (extend `alloc_ex_constructor` attempts 1..4 and `alloc_ex_lifecycle` video steps instead of adding a case name, because a new name forces the exact-set edit and the admission red window mid-phase, LESSONS Phase 14); `PACKAGE_REQUIRED` (:30-40) += `vi_native_inventory`, `vi_offline_generation`, `initial_vi`, `relocated_vi`, `vi_fixture_identity`, `vi_output_identity`, `vi_input_refused`, `vi_reader_bounds`, `vi_wrong_result_refused`, `vi_fixture_identity_refused`; `validate_package_receipt` (:645-664) strict key set (:646 `keys={"status","evidence","archive_sha256","header_sha256","fixture_sha256","producer_builds","consumer_builds","surface_output"}`) += `"vi_output"` = `{"fields": 8, "bytes": 2457600, "fnv1a64": <hex>}` validated against an independent Python derivation (`expected_vi_digest()` from `oracle.json`, no retained file); `package_fixture_products` (:598-601) += `"vi.elf": build_vi.PRODUCT_SHA` (the receipt controls iterate it); `producer_evidence` (:694-723) sources += `fixtures/vi/*`, `tools/build_vi.py`, `tests/video_api.c`, `tools/video_reference.py`, artifacts += `video_api`, `generated/vi.elf`, `generated/vi_fixture.h`, `vi-proof.json`; matching entries in `producer_evidence_controls` and the `package_stale_control` probe lists; `canonical` (:908-1068): `build_vi.prepare(build)` before configure, `build_vi.generation` after build, report validation, the three `video_api` negative flags, `video_api` in the sanitizer `link_files` (:950-951); `docs()` (:181-206) and `docs_controls` new required headings; then ONE `python3 tools/check.py --admit` (diff: `source_sha256` only; red window from the first `check.py` edit to the admission, no canonical run inside it).
- `tools/build_vi.py`: copy-trim of `tools/build_surface.py` importing it read-only for `strict`, `equal`, `read`, `sha`, `run` and the `TOOLCHAIN` pins, deriving its compile argv from `build_surface.FLAGS` with the file names replaced (the `producer.py`/`probe_vi.py` pattern; `FLAGS` ends with `-o surface.elf start.s surface.c`); `--check|--generate|--rebuild --archive|--self-test`; admission records the ELF inventory plus `probe_vi.analyze` forms and `cut_verdict`; `--self-test` replaces a second CTest harness (CONTEXT: one new test executable).
- `consumer/main.c`: new `--vi <elf>` route after `--surface` (:249-262 dispatch): exact-size reader (pin after compile), `gc_create_homebrew_ex` with `GC_PROFILE_HOMEBREW_VI`, checks profile name `homebrew-vi-1`, caps 7719, `gc_require_capabilities(GC_CAP_VIDEO)`, first `gc_query_video == GC_NO_FRAME`; loop `gc_advance(m, 4096)` (bound 22,000,000 retired), after each call query and on a new serial read into a `static uint8_t frame[GC_VIDEO_MAX_BYTES]`, require serial = last + 1, parity `(serial-1)&1`, `latch_tick` = 8,108,100 x serial, compare all 307,200 bytes to the literal band spec, fold FNV-1a-64, then mailbox via `gc_read_memory` (`[4,0,0,1,1,1,0,0]`), then API controls in-route (short buffer = `required-1` -> BUFFER_TOO_SMALL with poison intact; `cap 0/NULL` -> TOO_SMALL with `required_bytes`; wrong `struct_size` -> INVALID_ARGUMENT). Success line `CONSUMER_PASS route=VI profile=homebrew-vi-1 fields=8 frames=4 bytes=2457600 fnv1a64=<hex>`; failures `CONSUMER_INPUT_FAIL route=VI reason=argument|open|size|load` (exit 2), `CONSUMER_VI_RESULT_FAIL reason=raw serial=1 offset=0 observed=17 expected=16` (exit 1, mutate the first palette byte like the surface control at `package_check.py:307-329`).
- `tools/package_check.py`: `fixture_names` (:138) += `vi.elf`; `guest_outputs` (:139) += `vi.elf`, `vi_fixture.h`; evidence names; the `--vi` runs inside `consumer(...)` for both stages (no third build; `consumer_builds == 2` retained); wrong-container (DOL padded to the exact size), missing, argument, reader bounds (N-1, N, N+1), wrong-result controls on the initial stage only; initial/relocated digest equality -> `vi_output_identity`.
- CMake: `add_custom_command` generating `vi.elf`/`vi_fixture.h` from `tools/build_vi.py --generate` (DEPENDS list as surface :80-85); `add_executable(video_api tests/video_api.c vi_fixture.h)`, `-Wall -Wextra -Wpedantic -Werror`, `add_test`, `TIMEOUT 40` (4 x the largest sanitizer runtime observed, LESSONS Phase 14); add `video_api` to the sanitizer compile list and link options in the SAME commit that creates the target [code-verified CMakeLists.txt:143-151; LESSONS Phase 14].
- Existing pins that change deliberately: `tests/allocation_api.c` :169 `caps=pi?7687u:1543u` -> `7719u`; :172 `baseline==3` -> 4 for the VI profile; :175 `index<=3` -> `<=baseline`; :180 `gc_test_alloc_fail_at(4)` -> an index beyond the real attempts (5 for VI, 4 stays for flat; attempt 4 is now the latch and WOULD fail); :181 `attempts()==3`/`baseline+3` -> 4 for VI; :218 `baseline==3` -> 4; :223, :231, :240 `7687u` -> `7719u`; flat stays 3 and 1543. `tests/time_mmio_api.c` :35 `CAPS_VI 7687u /* ref:time_caps_vi */` -> `7719u`, :172 `GC_CAP_VIDEO == GC_UNSUPPORTED_CAPABILITY` -> `GC_OK`, :175 `CAPS_VI | GC_CAP_VIDEO == ...` -> drop or use `0x80000000`; `tools/time_reference.py` :550-551 `d.add("time_caps_vi", flat | guest_time | mmio)` / `== 7687` -> add `video` (32) and 7719. Synthetic 7 and flat 1543 untouched; `tests/native_api.c:260` still expects video unavailable on the synthetic profile.

### R8. Cost (item 8)

- Baseline cost: canonical normal 13.6 s and sanitizer 17.1 s wall on a loaded host at Phase 14 close; Phase 13 close 9.3 s / 8.2 s [LESSONS Phase 13/14]. Native budget: +8 s, total < 60 s.
- Measured on the scratch prototype [prototype, macOS arm64]: whole four-frame run (21.6 M retired) 0.055 s / 0.067 s / 0.149 s at budgets 4096 / 17 / 1; with ASan+UBSan 0.167 s (4096) and 0.523 s (1). The per-field copy is one 307,200-byte pass (about 2.5 MB over the run).
- Estimate for the new tests [inference]: guest oracle + split runs about 0.3 s normal / 1 s sanitizer; ~60 hand programs at 2.7 M retired each about 0.4 s / 1.5 s; fuzz (48 programs, two budgets, eight at budget 1) about 1 s / 3.5 s; consumer route (2 prefixes x 1 run + ~5 control runs) < 1 s; extra stale probes about 2 s; Python reference and `build_vi --check` about 0.3 s. Total about +3 s normal, +7 s sanitizer: inside +8 s with little sanitizer slack; levers: fuzz program count, budget-1 sample count.
- Where the latch lands: once per field end inside the `gc_advance` call that processes the boundary (not in the instruction loop); worst case one 829,440-byte copy per boundary, and a large-height copy needs a field that is on average at least 2 x height half-lines long (height is read live, so a guest can alternate one tiny field with one big copy, at most about one big copy per two fields); blank frames store flag + geometry only (cheap).
- Benchmark: `tools/bench.py` does not build a VI machine [code-verified 14-BENCHMARK.md "Workloads"], so it only shows hot-path layout effects. Plan: (a) before the latch, an A/A run (`--rev <HEAD> --tree .`) to record the idle noise floor with `uptime` and the 18-CPU load (load averages read 6.9/7.5/9.1 during this research, not idle); (b) after, A/B against the pre-phase commit; (c) optionally add one `vi_timed` workload (the admitted guest through a VI machine, one frame) to `tools/bench.py`/`bench_advance.c` to measure the timed path and the latch. Local, non-gating; record load and caveats.

### R9. PKG-03 documentation (item 9)

- `include/gamecubicle/gamecubicle.h`: R4 list. `docs/homebrew-vi-profile.md`: line 14 "a sum of 7687" -> 7719 and capability list; lines 25-26 "No picture scanout, no frame API and no field-end picture latch" (false); line 245 and 266-268 ("No dependence on enable ... DCR.ENB has no effect at all", deviation 3, "Only a later scanout step is expected to be gated on ENB") and line 287 ("ENB gates nothing"): ENB now gates only the latch (the beam still free-runs); lines 289 and 301 (picture-base rows "storage only"; "semantics are a scanout question"): rewrite per R1/R2; line 316 caps literal; fourth documented deviation (live picture registers at the field wrap); new sections (e.g. "XFB latch and frame API", "Frame limits") added to `docs()` required headings with controls; verification inventory row for `video_api`/`video_reference`. `docs/qualification.md`: line 22 ("not a display, VI scanout or GX result" is still true of the PGM, keep), lines 148 (inventory row; 7687), 246, 259-269 ("VI/GX prerequisites": scanout now exists as a field-end snapshot; interrupt delivery, GX, hardware timing, color calibration remain), new inventory row and an "Installed VI qualification" paragraph. `docs/homebrew-profile.md:25` (capability 7687), "Probed forms of the draft video guest" (:53-70, add the admitted guest's actual forms), README line 148 (7687, "no scanout, frames"), install example block (add `--vi`). `docs/libfuturo-fit.md`: boundary-matrix "Raw video" row (Implemented here: field-granular raw YUYV copy-out with `gc_video_info`) plus a dated refresh note.
- LibFuturo: no sibling location is recorded anywhere in the repo (`grep` of `docs/`, `README.md`, `.planning/*.md`, `.planning/bootstrap/`: only the dated 2026-11-10 inspection in PROJECT-SEED.md "experimental ... synthetic, NES and Atari 7800 routes, 32-bit buttons field, contiguous-content loading, caller-owned A/V ... No GameCube profile, analog input fields, independent firmware span or general sector-source/eject/swap interface") and one public web search found nothing, so the sibling was NOT read. The refresh therefore restates the dated gaps, adds the new video row, and says plainly it was not re-read (OQ-2).
- Every statement keeps project-defined/hardware-unverified labels; all limits stated: no interrupts, SI, audio, DSP, GX/EFB, PAL, per-half-line scanout, color conversion/calibration, hardware timing, tear accuracy.

### R10. Pitfalls and waves (item 10): see "Common Pitfalls" and "Requirement Coverage".

## Architecture Patterns

### System Architecture Diagram

```
guest (compiled C, 0x80003100)
  |  sth/lhz/lwz to 0xCC002xxx                      stw/dcbf to XFB A (phys 0x100000) / B (phys 0x1000000)
  v                                                  v
VI register file (src/vi.h, 34 halves)           24 MiB guest RAM (src/machine.c)
  |  DCR/VTR/STRIDE/HSR/TFBL/BFBL (live)              ^
  v                                                    |
gc_advance slice loop --(model tick == next_tick)--> vi_boundary() : DPV/DI update, parity flip,
  |   capture {at, pre-flip parity} before the call     returns 1 at a field end
  v
video_latch(m, parity, at)   [machine.c, once per field end]
  +- vi_scan_geometry(regs, parity, ram_size): mode -> bounds -> extent  (pure, no pointers)
  +- non-blank: row-wise memcpy RAM -> m->video (<= 829,440 B)    blank: flag + geometry only
  v
m->video_info {flags, geometry, parity, field_serial = vi.fields, latch_tick = at}, valid = 1
  |   gc_reset / successful gc_load_homebrew clear valid only; failed replacement keeps it
  v
gc_query_video (const) / gc_read_video (const; blank -> zeros synthesized; copy-out YUYV)
  v
consumer: queries after every gc_advance, reads on a new field_serial; compares / hashes; PGM or RGB is host policy
```

### Recommended structure

```
include/gamecubicle/gamecubicle.h   additive statuses, constants, struct, two functions
src/vi.h                            vi_boundary returns int; vi_scan_geometry helper
src/machine.c                       latch buffer, video_latch, two API functions, create/destroy/reset sites
fixtures/vi/                        guest source, start.s, link.ld, recipe, oracle, admission, product
tools/build_vi.py, tools/video_reference.py
tests/video_api.c                   one executable, 12 named cases, exit-42 control flags
consumer/main.c, tools/package_check.py, tools/check.py, CMakeLists.txt, docs/*
```

### Patterns
- **Snapshot at the boundary, read-only API:** state is copied once per field end; read functions are const and never advance; no pointer into machine memory is exposed.
- **Fixed-order validation with a poison-fill test:** a table lists every argument combination and which statuses may write; anything not listed must leave a 0xA5-poisoned output untouched.
- **Closed form first, emulator second:** every tagged literal is derived by the Python script from the oracle JSON and register layouts before the C test compares.

### Anti-Patterns to Avoid
- Latching inside `vi_boundary` (no RAM there, parity already flipped) or after the parity flip (wrong base).
- Reusing `mapped()` on guest XFB values (virtual-window helper; the base is a physical offset) or forming a pointer before the `uint64_t` extent check.
- Reading RAM at `gc_read_video` time (tears across guest writes) or exposing latch bytes beyond `required_bytes` (uninitialized malloc memory).
- Making capabilities dynamic, adding `pitch` negotiation, color conversion, a PGM writer in the core, or a retained consumer PGM.
- Pinning compiler-dependent retired counts (guest completion +13..17) in tests.

## Don't Hand-Roll

| Problem | Don't build | Use instead | Why |
|---------|-------------|-------------|-----|
| Expected pixels/geometry | Test expectations copied from emulator output | `tools/video_reference.py` + `oracle.json` | independence; mutation-proof |
| Admission validation | A second admission framework | `tools/build_vi.py` importing `build_surface` pins/helpers read-only | flat dependency, proven controls |
| Instruction words in tests | A custom assembler | The macro encoders of `tests/time_mmio_api.c` (`LIS`, `ORI`, `STH`, ...) plus `forms_reference` encoders in Python | already cross-checked 150/152 against `llvm-mc` |
| Digest in the consumer | SHA-256 in C | FNV-1a-64 (six lines) with an independent Python recomputation | no dependency; the byte comparison is the real check |
| JSON handling | Ad hoc parsing | `check.py strict_json` / `same_value` | duplicate-key and non-finite rejection |
| YUV->RGB / PGM in core | Any converter in `src/` | Host policy in the consumer only | core stays conversion-free; no hardware oracle |

## Common Pitfalls

1. **Torn pair from the reset DI0.** Reset DI0 (VCT 263, HCT 430) fires at the start of the second field; flipping then shows frame k's top from the old buffer. Reprogram DI0 to VCT 1 / HCT 1 (frame half-line 0). Warning sign: serial 2k-1 and 2k differ in buffer.
2. **"512-aligned so both readings agree" is false** for 1,280-byte rows (bit 8 of A + 1,280). Pin the low-bit rule with vectors instead.
3. **Compiler form drift** (`lha`, `mulli`, `rlwimi`, `rlwinm.`, `andc.`, conditional `bclr`): R5 lists causes and fixes; re-probe with the PINNED compiler; keep the subset assertion in `build_vi.py --check`.
4. **Allocation pin trap:** `gc_test_alloc_fail_at(4)` currently means "never fails" for three attempts; for the VI profile attempt 4 IS the latch allocation, so the success case must arm 5. Failure path must free RAM, payload and machine (leak check = outstanding count equals baseline).
5. **Red windows:** `tools/check.py` is admitted by digest (`fixtures/original-sum.json`); the first edit starts a red window until the single `--admit`; call edited functions directly inside it; no canonical run. New build target must join the sanitizer compile and link lists in the same commit (LESSONS Phase 14).
6. **Stale constants:** `tools/time_reference.py:551` and `tests/time_mmio_api.c:35` carry 7687; both move together or the reference stage fails.
7. **Wait loops and budget cap:** a poll without a bound can never finish a call; keep the bounded `bdnz` loop and a timeout flag; one deadline per 4096-call means a consumer that queries after every call sees every serial.
8. **Hash FNV basis typo:** the prototype driver used a mistyped offset basis; derive digests with the standard basis `0xcbf29ce484222325` and cross-check with an independent implementation.
9. **Blank is not black:** a blank frame's zero bytes are Y 0 in YUYV (below black); docs and the header say the flag, not the bytes, marks blank; never convert a blank to RGB without the flag.
10. **Host noise:** bench numbers on a loaded host moved 5-50% (LESSONS Phase 14); record `uptime`, run A/A first, never gate.
11. **Pinned producer acquisition:** the archive is cached outside the repo; verify with `tools/producer.py verify` using an OpenSSL 3 binary; a missing archive is a local failure, not a skipped step.

## Code Examples

Latch core (shape validated in the scratch prototype; names are the planner's to finalize):

```c
static GC_NOINLINE void video_latch(gc_machine *m, unsigned parity, uint64_t at) {
    vi_scan scan;                                   /* from vi_scan_geometry(&m->vi, parity, m->ram_size, &scan) */
    gc_video_info *i = &m->video_info;
    *i = (gc_video_info){sizeof *i, scan.blank ? GC_VIDEO_BLANK : 0u, GC_VIDEO_YUYV422, scan.width, scan.height,
                         scan.stride_bytes, scan.required_bytes, parity, m->vi.fields, at};
    if (!scan.blank)                                 /* base + extent already proven <= ram_size in uint64_t */
        for (uint32_t r = 0; r < scan.height; ++r)
            memcpy(m->video + (size_t)r * scan.stride_bytes, m->ram + scan.base + (uint64_t)r * scan.step, scan.stride_bytes);
    m->video_valid = 1;
}
/* gc_advance: const uint64_t at = m->vi.next_tick; const unsigned p = m->vi.parity;
 *             if (vi_boundary(&m->vi) && m->video) video_latch(m, p, at); */
```

## Requirement Coverage and Wave Decomposition (item 10)

Sequential waves as in Phases 13/14; every plan ends with `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` except plans 15-02..15-04, which stay green by not touching `tools/check.py` (direct target runs) and run the canonical pair at their last task; red window only 15-05.

| Plan | Wave | Content | Requirements |
|------|------|---------|--------------|
| 15-01 | 1 | Baseline reports in gitignored `build-phase15-baseline/`; bench A/A with load record; header + statuses + struct; `vi_boundary` int; latch buffer, API, cap 7719, create/destroy/reset sites; update the 7687 pins and attempt counts (allocation_api existing cases plus video steps in `alloc_ex_lifecycle`, time_mmio_api, time_reference.py); header comment text | VI-03, FRAME-01, FRAME-02 |
| 15-02 | 2 | `tools/video_reference.py` (+self-test); `tests/video_api.c` part 1: layout/caps, validation order, lifecycle, geometry, blank matrix, POFF rules, extent edges, latch timing, tearing control; first mutant batch | VI-03, FRAME-01, FRAME-02 |
| 15-03 | 3 | Guest source + `oracle.json` first; pinned re-probe gate; `fixtures/vi/*`, `tools/build_vi.py`, admission (explicit, one pinned compile); guest cases, split invariance, exit-42 controls | GUEST-01, GUEST-02 |
| 15-04 | 4 | `video_stream_fuzz` (non-vacuity gates, ASan lane); second mutant batch; bench after (A/B); `video_api` target exists with sanitizer flags but no `add_test` until 15-05 | VI-03, PKG-02 |
| 15-05 | 5 | One batched enrollment: CMake test + sanitizer lists, `check.py` edits, `package_check.py`, `consumer/main.c --vi`, new doc headings, ONE `--admit`; both lanes + package proof | PKG-01, PKG-02 |
| 15-06 | 6 | Docs (profile, qualification, README, libfuturo-fit, homebrew-profile), LESSONS, baseline comparison, validation sign-off | PKG-03, FRAME-02 |

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | CTest + C executables printing strict JSON inventories (`{"ndebug":true,"cases":[...]}`), Python stdlib references; canonical `tools/check.py` |
| Config file | `CMakeLists.txt`, `.planning/config.json` `workflow.test_command` |
| Quick run command | `cmake --build build --target video_api && ./build/video_api` (exact case-set JSON check) |
| Full suite command | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |

### Phase Requirements -> Test Map
| Req | Behavior | Type | Command | Exists |
|-----|----------|------|---------|--------|
| VI-03 | latch geometry, blank matrix, POFF rule, extents, timing, late write | native | `./build/video_api` cases `video_geometry`, `video_blank_matrix`, `video_poff_rule`, `video_extent_edges`, `video_latch_timing` | Wave 0 |
| VI-03/PKG-02 | write-stream fuzz, non-vacuity gates | native | case `video_stream_fuzz` (ASan lane) | Wave 0 |
| FRAME-01 | validation order, refusals, poison fill, lifecycle | native | cases `video_arg_order`, `video_lifecycle` | Wave 0 |
| FRAME-02 | caps 7719/1543/7, refusal on other profiles, static asserts | native | case `video_layout_caps` | Wave 0 |
| GUEST-01 | admitted guest source/recipe/product/forms offline | script | `python3 tools/build_vi.py --check --build-dir build` and `--self-test` | Wave 0 |
| GUEST-02 | 8 fields byte-exact vs oracle; wrong-buffer/byte, tearing | native | cases `video_guest_oracle`, `video_controls`; `./build/video_api --wrong-result|--wrong-buffer|--wrong-byte` exit 42 | Wave 0 |
| GUEST-02 | independent derivation of every tag | script | `python3 -I tools/video_reference.py --check tests/video_api.c` and `--self-test` | Wave 0 |
| PKG-02 | split invariance 1/17/4096 | native | case `video_split_invariance` | Wave 0 |
| PKG-02 | latch buffer allocation failure (attempt 4), no leak, reset/read allocate nothing, failed replacement keeps frame and serial | private variant | `./build/allocation_api` cases `alloc_ex_constructor`, `alloc_ex_lifecycle` (existing names, extended in 15-01) | existing |
| PKG-01 | installed/relocated `--vi`, controls | package | `python3 tools/package_check.py --build-dir build` (inside the canonical run) | Wave 0 |

`VIDEO_REQUIRED` (12): `video_layout_caps`, `video_arg_order`, `video_lifecycle`, `video_geometry`, `video_blank_matrix`, `video_poff_rule`, `video_extent_edges`, `video_latch_timing`, `video_guest_oracle`, `video_split_invariance`, `video_controls`, `video_stream_fuzz`.

### Sampling Rate
- Per task commit: warnings-as-errors build + `./build/video_api` (or the plan's touched executable) + `python3 -I tools/video_reference.py --check tests/video_api.c`.
- Per plan close: both canonical lanes; per wave merge: `ctest --test-dir build --output-on-failure`.
- Phase gate: both lanes green with normalized reports equal to the pre-phase baseline except the declared deltas (caps, case counts, archive digest, new symbols `gc_query_video` and `gc_read_video`).

### Wave 0 Gaps
- [ ] `tests/video_api.c`, `tools/video_reference.py`, `tools/build_vi.py`, `fixtures/vi/*` (source and `oracle.json` before any run), the baseline directory, the pinned archive verification.
- [ ] No new framework; no new dependency.

## Security Domain

### Applicable ASVS Categories (level 1)
| Category | Applies | Control |
|----------|---------|---------|
| V5 Input validation | yes | Guest registers and ELF/DOL bytes are hostile: bounded geometry, `uint64_t` extent before any pointer, exact consumer reader size, strict JSON in tools |
| V2/V3/V4/V6 | no | no authentication, sessions, access control or cryptography added |
| V12 Files | limited | consumer opens only a bounded caller path; no output file in the VI route |
| V14 Config/supply chain | yes | pinned, hash/signature-verified producer; no new packages |

### Known Threat Patterns
| Pattern | STRIDE | Mitigation |
|---------|--------|------------|
| Out-of-bounds XFB read via crafted base/stride/height | Tampering/Info disclosure | tiered blank rules, `uint64_t` extent, `base + extent <= RAM` before copy, ASan/UBSan fuzz, exact-edge vectors |
| Overflow in `required_bytes`/extent | Tampering | bounds cap 720 x 576 x 2 = 829,440; 64-bit math (max extent 4,693,440, max shifted base 0x1FFFFFE0) |
| Uninitialized latch bytes disclosed | Info disclosure | only written bytes copied out; blank zeros synthesized; latch buffer never read past `required_bytes` |
| Partial info write on refusal | Tampering | single documented carve-out (BUFFER_TOO_SMALL), poison-fill test |
| CPU/DoS via tiny fields with large copies | DoS | one copy per boundary, bounded 829,440 B, at most one boundary per call; fuzz cost counted |
| Hostile fixture file in consumer | Tampering | exact-size reader, existing loader bounds, identity hashes before each positive run |

## Environment Availability

| Dependency | Required by | Available | Version | Fallback |
|------------|-------------|-----------|---------|----------|
| python3, cmake, ctest, clang | all gates | yes | 3.14.4, 4.4.3, 4.4.3, Apple clang 21.0.0 | - |
| OpenSSL 3 | producer verification | yes | 3.6.3 | - |
| Pinned Zig archive (cached outside repo) | one guest compile | not checked here (STATE.md says cached) | 0.17.1 | `producer.py acquire` into an empty outside directory (network) |
| Homebrew LLVM 21.1.8 | indicative compiles only | yes | 21.1.8 | none needed; not evidence |
| Idle host for benchmarks | bench A/A | no (load 6.9-9.1 on 18 CPUs) | - | record load, repeat, never gate |

## Assumptions Log

| # | Claim | Section | Risk if wrong |
|---|-------|---------|---------------|
| A1 | Top-left flag and X offset govern both parities (deviates from CONTEXT "per register") | R1 | Two-line rule change plus P1/P2 expectations; libogc-style guests misread if the literal rule is kept |
| A2 | Hardware uses address bits 8:0 (A's "unused" is wrong) | R1 | Low-bit vectors and the 1,280 bottom base would need the 512 floor; inferred from B's own layout |
| A3 | Odd base is the only alignment blank; 2 mod 4 passes | R2 | Stricter hardware rule unobservable here; project-defined |
| A4 | Pinned Clang 22.1.8 emits the same 7-form set as LLVM 21.1.8 | R5 | Re-probe may force source constraints; gate rule in R5 |
| A5 | Prototype timings represent the final code | R8 | Final cost may differ; measure after 15-04 |
| A6 | 32-bit DI0 word read in the guest is acceptable (project-defined two-half access) | R5 | Fall back to DPV wrap detection with `lhz` + `cmplwi` (compiled cleanly in scratch) |
| A7 | Sibling LibFuturo cannot be refreshed (no recorded location) | R9 | PKG-03 refresh stays a dated statement |
| A8 | Sanitizer-lane cost fits +8 s | R8 | Reduce fuzz size/budget-1 samples |

## Open Questions (RESOLVED)

1. **OQ-1 POFF/X-offset governing register - RESOLVED (recommendation; planner must acknowledge).** Top governs both; all 24 bits used; evidence R1. Deviates from the literal CONTEXT sentence; revert cost is two lines.
2. **OQ-2 LibFuturo input-contract refresh - RESOLVED by a fresh read-only read (2026-11-25, orchestrator).** The sibling's public header was read read-only (AGENTS.md permits read-only sibling access). Facts: `lf_input` is `{size_t struct_size; uint32_t buttons}` with button bits per profile and at most two ports in current profiles; video formats are `LF_VIDEO_GRAY8`, `LF_VIDEO_RGB24`, `LF_VIDEO_INDEX8` (no YUYV, no YCbCr 4:2:2); audio is S16 native interleaved; input is sampled at advance start; no analog axes or triggers, no four-port identity, no disconnect state and no rumble output exist. This matches the earlier internal observation in `.planning/research/v0.5-INPUT-ADOPTER.md` (2026-11-23). Public docs state the facts with the 2026-11-25 date and no sibling commit, path or working-tree state (those are private workspace locators); the internal record may keep them. No narrowing of PKG-03 remains.
3. **OQ-3 Retained PGM - RESOLVED.** None: hashed `vi_output` receipt entry only; PGM export stays host policy.
4. **OQ-4 Idle-host benchmark - RESOLVED (plan rule).** Record host load before and after, run A/A first, repeat runs, never gate; plans 15-01 and 15-04 encode it.
5. **OQ-5 Pinned compile equals indicative - RESOLVED (hard gate).** Plan 15-03 Task 1 re-probes with the pinned producer; form-subset assertion, constrain-source-first, then a recorded gate decision and stop.
6. **OQ-6 Frame count - RESOLVED.** Four frames (A, B, A, B) so each buffer is repainted; cost is dominated by budget 1 (about 0.15 s).
7. **OQ-7 NO_FRAME before the buffer rule - RESOLVED (CONTEXT order).** Consequence stated in R4 and pinned by a test.
8. **OQ-8 Admission tool - RESOLVED.** New `tools/build_vi.py` importing `build_surface` read-only; `--self-test` instead of a second CTest.
9. **OQ-9 Guest poll primitive - RESOLVED.** DI0 reprogrammed to frame half-line 0, 32-bit status word, DPV cross-check, bounded loop.

## Sources

### Primary (in-repo, read this session)
`src/vi.h`, `src/machine.c`, `include/gamecubicle/gamecubicle.h`, `tests/allocation_api.c`, `tests/time_mmio_api.c`, `tools/check.py`, `tools/package_check.py`, `tools/probe_vi.py`, `tools/build_surface.py`, `tools/time_reference.py`, `consumer/main.c`, `CMakeLists.txt`, `fixtures/vi-probe/*`, `fixtures/surface/*`, `docs/homebrew-vi-profile.md`, `docs/qualification.md`, `docs/libfuturo-fit.md`, `14-VI-SOURCES.md`, `14-BENCHMARK.md`, `13-GATE-DECISION.md`, `.planning/research/v0.5-{VIDEO,ADVERSARIAL,API-SECURITY,VERIFICATION-RIGHTS}.md`, `LESSONS.md`, `STATE.md`.

### Secondary (fetched 2026-11-25, facts only, nothing copied)
- libogc video code (source B): https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/video.c (bytes identical to the Phase 14 record)
- Dolphin (corroboration only, GPL, not an oracle): https://raw.githubusercontent.com/dolphin-emu/dolphin/master/Source/Core/Core/HW/VideoInterface.cpp and .../VideoInterface.h
- Community register document (source A), via the recorded Phase 14 notes: https://hitmen.c02.at/files/yagcd/yagcd/chap5.html

### Tertiary
- One public web search for LibFuturo found no public contract (inconclusive, not evidence of absence).

## Metadata

**Confidence breakdown:** standard stack HIGH (no change); latch/API architecture HIGH (code-grounded plus working prototype); guest forms MEDIUM (indicative compile); pitfalls HIGH; hardware semantics LOW and labeled project-defined.
**Research date:** 2026-11-25
**Valid until:** until `src/vi.h`, `src/machine.c` or the pinned producer change (stable local project; re-check if Phase 15 planning slips past the next commit touching those files)
