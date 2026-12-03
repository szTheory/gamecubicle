---
gsd_state_version: "1.0"
milestone: v0.7
current_phase: 21
current_plan: Not started
status: completed
stopped_at: Phase 21 complete — all phases complete
last_updated: "2026-12-03T19:24:17.544Z"
last_activity: 2026-12-03
last_activity_desc: Phase 21 complete
state_head: c8caac12f88a31106ff4d406159e1c134e694983
progress:
  total_phases: 4
  completed_phases: 4
  total_plans: 35
  completed_plans: 35
  percent: 100
milestone_name: Interrupt/exception substrate
---

# Project State

## Project Reference

See [PROJECT.md](PROJECT.md) (updated 2026-12-02), [milestone history](MILESTONES.md) and
[AUTONOMY.md](AUTONOMY.md).
**Core value:** Run rights-cleared GameCube software faithfully through a deterministic
machine with reproducible behavior and integration evidence.
**Current focus:** v0.7 milestone completion (all four phases complete; audit `tech_debt`, no blockers)

## Current Position

Phase: 21
Current Plan: Not started
Total Plans in Phase: 9
Status: All phases complete
Last activity: 2026-12-03 — Phase 21 complete

Progress: [██████████] 100% (4 of 4 phases, 35 of 35 plans)


## Accumulated Context

The original compiled loop produces independently checked baseline/alternate software
pixels in guest RAM through existing memory inspection. Complete RAM/GPR/CR/PC/LR/CTR,
continuation, owned reset/replacement images, refusals and peer isolation are checked.
The same two installed/relocated consumer builds prove five routes and a retained,
fully checked direct-Y PGM in `build/installed-surface.pgm`.

Current regressions are offline, with zero guest-producer invocations and no runtime
dependency. The explicit pinned-producer replay is historical byte-identical evidence.
Normal package evidence binds current sources/artifacts; actual ASan/UBSan flags and
execution qualify native/control checks. The installed host writer used normal builds.
Post-open libc write/close failures were handled but not fault-injected.

Phase 13 result (local, one macOS arm64 host): the interpreter reaches guest data through internal
accessors and one homebrew-family predicate with byte-identical existing evidence; a local
non-gating benchmark exists; the pinned producer was reacquired by hash and signature and compiled
the draft VI guest (within-cut: 9 semantic + 3 no-op forms, total bound margin 0); twelve forms are
implemented with 224 independent vectors. Time-base reads stay refused (`mfspr` XO 339 and `mftb`
XO 371 spellings) for Phase 14 TIME-02.

Phase 14 result (local, one macOS arm64 host): third profile `homebrew-vi-1` with model clock
(`ticks += 3` per retired instruction, time base = ticks/12, both time-base spellings), cached and
uncached RAM aliases, a 34-half VI register file in a private header, and an eager slice-to-deadline
beam whose DPV/DI polling matches closed-form NTSC arithmetic (30,888 ticks per line, 8,108,100 per
field), all derived independently by `tools/time_reference.py` (174 vectors, 268 tags). 16 time cases, 8
allocation cases, 31/31 security threats closed. Project-defined deviations (K arbitrary, coherent
aliases, DI compared live, DCR ENB=0 with a free-running beam, HLW/field clamps) are documented.
Open advisory: local benchmark of the short surface workload read above +15% in some runs under
host load; re-measure on an idle host before Phase 15 adds scanout work to the loop.

Phase 15 result (local, one macOS arm64 host): `homebrew-vi-1` latches the guest-programmed
picture at every field end (project-defined, hardware-unverified; live register read at the wrap,
top-left page-offset flag governs both parities) and exposes it through `gc_query_video` and
`gc_read_video` as raw YUYV (capability 7719; header refusal order, single `GC_BUFFER_TOO_SMALL`
info write). An original pinned-compiler guest (4 semantic and 7 total new forms, all already
implemented) double-buffers four frames over eight fields; all 2,457,600 latched bytes match a
literal oracle committed before admission, natively and in both installed/relocated consumer builds.
33 of 33 threats closed; two review warnings fixed; both lanes pass with 11 CTest cases.
Sanitizer-lane cost minimum +7.14 s over the baseline minimum (bound +8 s) on a loaded host.

v0.5 decisions that continue: ticks are a deterministic model of retired work (K<=3), never
hardware cycles; one VI deadline scalar, no general event queue; capabilities static per profile
with `GC_NO_FRAME` for no frame yet; latch points, reset values and edge behavior without
independent sources are labeled project-defined.

v0.6 plan of record (selection: [synthesis](research/v0.6-SYNTHESIS.md), [adversarial](research/v0.6-ADVERSARIAL.md)):
Phase 16 probes the real final SI guest first and decides the fallback gate (SEAM-02), adds the region-table
seam, bounded `ctest -j` with one batched `tools/check.py` admission, `homebrew-si-1` (capability 7735) and the
SI register file with `tools/si_reference.py`; Phase 17 adds VI-clocked polls, `gc_set_pad_port` /
`gc_read_pad_output` and lifecycle; Phase 18 adds the compiled input-driven guest, the `--pad` route in the two
existing installed consumers, canonical inventories and mutants, public limits and folded debt. SI behavior that
no cited source fixes is project-defined and hardware-unverified. If the probe fails the gate, the compiled
guest, consumer route and their requirements move to v0.7.

v0.7 plan of record (selection: [synthesis](research/v0.7-SYNTHESIS.md), [adversarial](research/v0.7-ADVERSARIAL.md), [sequencing](research/v0.7-SEQUENCING-PRODUCT.md)):
Phase 19 first repoints the archived gate-decision path (the canonical gate is red on main), lands one monotone batched
`tools/check.py` admission, probes the real final ISR guest (PROBE-01/02 fallback gate), commits `tools/irq_reference.py`
(ORACLE-01) strictly before the first implementation commit, runs a hot-loop bench before DEC lands, then adds the
additive `homebrew-int-1` profile (id 4, capability 15927) with MSR/SRR0/SRR1/DEC, rfi, pre-fetch 0x500/0x900 delivery at
zero ticks, and the shared reset/load lifecycle. Phase 20 adds PI cause/mask, the VI and SI level lines, the VI 0x6C stored
register and the 56-byte read-only inspector. Phase 21 adds the compiled ISR guest (integration smoke), at least 15
hand-assembled controls and planted mutants, the `--irq` route in the two existing installed consumers, canonical
inventories and public documents. If the probe fails the cut, a hand-assembled double ships and the compiled guest and
consumer route move to v0.8; if the bench fails, DEC moves to Phase 20. Hardware facts rest on 750-family manuals ("Gekko
equals 750" is inference); single-source or conflicting items are project-defined and hardware-unverified.

### Roadmap Evolution

- Phase 20.1 inserted after Phase 20: Physical RAM alias on the interrupt profile: the probed ISR guest faults at its first handler instruction (found while planning Phase 21) (URGENT)

## Blockers and Limits

The canonical gate was repaired in Phase 19 and both canonical lanes pass (the earlier red state is historical). The pinned producer is cached outside the repo for replays. GX/EFB, interrupts, SI,
audio, calibrated color, general ABI/libogc, retail boot, hardware/cycle accuracy, other hosts,
hosted CI, LibFuturo adoption (no YUYV format, analog axes, four-port identity or rumble output
in its current contract, read read-only 2026-11-25) and playable-game compatibility remain
unqualified. License, visibility, publication, release and physical testing remain separate gates.

## Deferred Items

No selected v0.6 requirement is deferred (21 of 21 satisfied). Pre-close `audit-open` reported all clear, so nothing was
acknowledged. Owner-accepted v0.6 tech debt ([audit](milestones/v0.6-MILESTONE-AUDIT.md), closeout type override_closeout
because the verification projection reads stale after later phases changed covered files):

| Item | Status | Owner |
|------|--------|-------|
| check.py gate gaps: marker deleted with its pin line, SI proof hook accepts any JSON, mutant primary case not enforced, forms bclr BO12/rlwimi/stwux not mutated, consumer pad counters self-reported without per-counter negative controls | Scheduled in v0.7 Phase 19 (GATE-02, one batched reviewed admission; mutant, forms and consumer-counter items move to the harness and tests) | Phase 19 |
| Serial-lane and cold-cache mutant-campaign cost above baseline+8 s | Warm-cache reading accepted by owner 2026-12-02 | none |
| Hosted CI unavailable; local headless evidence only | Open | owner gate |
| SI behavior beyond cited sources project-defined, hardware-unverified | Labeled in public docs | none |
| Admitted guest header comment says "draft"; 16-VERIFICATION.md cites superseded probe digests | Cosmetic, historical | none |

Earlier debt (v0.5) was folded into v0.6 as DEBT-01 and SEAM-04 and verified. [ROADMAP.md](ROADMAP.md) preserves rolling
candidates (interrupts v0.7, AI audio v0.8, GX v0.9, libogc boot target v0.10).

### v0.7 carry-forward (v0.8 candidates, from the [v0.7 audit](v0.7-MILESTONE-AUDIT.md); the audit is `tech_debt`, no blockers)

| Item | Status | Owner |
|------|--------|-------|
| v0.6 SI mutant-harness debt scheduled to v0.7 and not delivered (W-5): `tools/si_mutants.py` per-mutant primary-case enforcement; `bclr` BO12, `rlwimi` and `stwux` mutants; per-counter controls for the pad route | Open, re-deferred to v0.8 | none |
| SI-line mutant for the irq campaign (W-1): needs a fourth `tools/check.py` admission (the mutant set is set-equality). Until then the public docs say no planted mutant touches the SI line derivation | Open | none |
| Embed a closed v0.7 stage prefix in the gate: a v0.7 marker deleted together with its pin line still passes (documented as a known limitation in `docs/si-deviations.md`) | Open, untracked before this entry | none |
| Machine-gate `--check-history` (W-7, ORACLE-01 ordering; passes on demand, not in the canonical lanes) | Open | none |
| Docs mapping of the 4 `int_alias_*` cases and 13 of 17 `int_api` cases (W-6; protected indirectly by oracle `REQUIRED_ROWS` and ctest) | Open | none |
| Open review items: Phase 19 IN-04; Phase 20 IN-03, IN-04; Phase 20.1 IN-01, IN-02, IN-04; Phase 21 IN-02 to IN-05 (W-8 includes the either-or PI-mask and upper-bound-only DEC checks of `tests/irq_guest_api.c`) | Open | none |
| The guest's DEC timeout path never fires in an installed run (W-2, `dec_taken` 0); the 0x900 handler and mailbox-word-1 early exit have layout evidence only, stated honestly in the docs | Accepted | none |
| `tools/irq_reference.py` comments still carry planning ids (W-4 remainder); left unedited to keep the frozen-region history check untouched | Open, cosmetic | none |

## Session Continuity

**Last session:** 2026-12-03T18:28:55.614Z
**Stopped at:** Phase 21 complete — all phases complete
**Resume file:** None

Milestone v0.7 started 2026-12-02; roadmap written with phases 19-21 (v0.6 phases 16-18 complete locally).
Automated apps/tests stay background/headless to preserve desktop focus.
Next actor: GSD workflow — complete milestone v0.7 (owner chose docs fixes first, then completion).
No user action is needed.

## Performance Metrics

| Plan | Duration | Tasks | Files |
|------|----------|-------|-------|
| Phase 13 P01 | 13 min | 3 tasks | 5 files |
| Phase 13 P02 | 10min | 3 tasks | 2 files |
| Phase 13 P03 | 6min | 2 tasks | 6 files |
| Phase 13 P04 | 10 min | 3 tasks | 7 files |
| Phase 13 P05 | 6min | 2 tasks | 4 files |
| Phase 14 P01 | 10 min | 3 tasks | 5 files |
| Phase 14 P02 | 20 min | 3 tasks | 4 files |
| Phase 14 P03 | 27 min | 3 tasks | 4 files |
| Phase 14 P04 | 25min | 3 tasks | 2 files |
| Phase 14 P05 | 19min | 3 tasks | 8 files |
| Phase 14 P06 | 7min | 2 tasks | 9 files |
| Phase 15 P01 | 8 min | 3 tasks | 9 files |
| Phase 15 P02 | 13 min | 4 tasks | 2 files |
| Phase 15 P03 | 22 min | 3 tasks | 11 files |
| Phase 15 P04 | 17min | 2 tasks | 3 files |
| Phase 15 P05 | 36 min | 3 tasks | 11 files |
| Phase 15 P06 | 13 min | 2 tasks | 6 files |
| Phase 16 P01 | 45 min | 3 tasks | 7 files |
| Phase 16 P02 | 60min | 3 tasks | 2 files |
| Phase 16 P03 | 40 min | 2 tasks | 1 files |
| Phase 16 P04 | 12 min | 2 tasks | 7 files |
| Phase 16 P05 | 25min | 3 tasks | 4 files |
| Phase 16 P06 | 10min | 3 tasks | 7 files |
| Phase 16 P07 | one session | 3 tasks | 6 files |
| Phase 16 P08 | one session | 3 tasks | 6 files |
| Phase 17 P01 | 40min | 3 tasks | 1 files |
| Phase 17 P02 | 25min | 3 tasks | 3 files |
| Phase 17 P03 | 40min | 2 tasks | 5 files |
| Phase 17 P04 | 55min | 3 tasks | 4 files |
| Phase 17 P05 | 15min | 3 tasks | 1 files |
| Phase 17 P06 | 60min | 3 tasks | 9 files |
| Phase 18 P00 | 25min | 3 tasks | 5 files |
| Phase 18 P01 | about 1h | 3 tasks | 5 files |
| Phase 18 P02 | about 20min | 3 tasks | 3 files |
| Phase 18 P04 | 30min | 3 tasks | 3 files |
| Phase 18 P07 | 25min | 3 tasks | 3 files |
| Phase 18 P09 | 35min | 3 tasks | 2 files |
| Phase 18 P10 | 15min | 2 tasks | 6 files |
| Phase 18 P11 | 35min | 3 tasks | 5 files |
| Phase 19 P01 | 40min | 3 tasks | 7 files |
| Phase 19 P14 | 8min | 2 tasks | 1 files |
| Phase 19 P02 | 75min | 3 tasks | 3 files |
| Phase 19 P03 | 120min | 3 tasks | 6 files |
| Phase 19 P04 | 40min | 2 tasks | 6 files |
| Phase 19 P05 | 75min | 2 tasks | 3 files |
| Phase 19 P06 | 55min | 2 tasks | 3 files |
| Phase 19 P07 | 70min | 2 tasks | 9 files |
| Phase 19 P08 | 55min | 2 tasks | 5 files |
| Phase 19 P09 | 80min | 2 tasks | 6 files |
| Phase 19 P10 | 25min | 2 tasks | 3 files |
| Phase 19 P11 | 10min | 1 tasks | 0 files |
| Phase 19 P12 | 55min | 2 tasks | 4 files |
| Phase 19 P13 | 75min | 2 tasks | 5 files |
| Phase 20 P01 | 55min | 3 tasks | 6 files |
| Phase 20 P02 | 40min | 2 tasks | 8 files |
| Phase 20 P03 | 70min | 2 tasks | 7 files |
| Phase 20 P04 | 60min | 2 tasks | 9 files |
| Phase 20 P05 | 55min | 2 tasks | 8 files |
| Phase 20 P06 | 95min | 2 tasks | 2 files |
| Phase 20 P07 | 150min | 2 tasks | 5 files |
| Phase 20 P08 | 120min | 2 tasks | 5 files |
| Phase 20.1 P01 | 25min | 2 tasks | 4 files |
| Phase 20.1 P02 | 25min | 3 tasks | 2 files |
| Phase 20.1 P03 | 25m | 2 tasks | 2 files |
| Phase 21 P00 | 25min | 3 tasks | 4 files |
| Phase 21 P01 | 95min | 3 tasks | 4 files |
| Phase 21 P02 | 55min | 2 tasks | 3 files |
| Phase 21 P03 | 70min | 3 tasks | 10 files |
| Phase 21 P03.1 | 1 session | 3 tasks | 13 files |
| Phase 21 P04 | 1h | 3 tasks | 3 files |
| Phase 21 P05 | 75 min | 3 tasks | 8 files |
| Phase 21 P06 | 40min | 2 tasks | 4 files |
| Phase 21 P07 | 40min | 3 tasks | 5 files |
| Phase 21 P08 | 75min | 3 tasks | 14 files |

## Decisions

- [Phase 13]: Phase 13-01 seam: guest data access via internal mem_read32/mem_write32 (aligned-RAM fast path, separate non-inlined slow path) and one homebrew_family predicate; gc_query_profile unchanged (no homebrew comparison); fetch and inspector stay direct
- [Phase 13]: Phase 13-01 benchmark: tools/bench.py plus bench_advance.c stay outside CMake, CTest, tools/check.py and CI; nonzero exit only for harness failure or workload drift; pre-seam baseline evidence kept in gitignored build-phase13-baseline/ for 13-04 and 13-05
- [Phase 13]: 13-02: SEAM-03 not ticked complete after tooling and acquisition; compiling the real VI guest source and recording its forms is plan 13-03
- [Phase 13]: 13-02: cut_verdict lists elf_linked as a failed bound when a link fails without an undefined symbol; frozen thresholds and rule table unchanged
- [Phase 13]: 13-03: FORM-02 gate within-cut under the pre-registered rule (semantic 9 of 10, total 12 of 12, zero total margin); counting the time-base read or reading about ten as one bound would each be over-cut, disclosed in 13-GATE-DECISION.md
- [Phase 13]: 13-03: pinned Clang 22.1.8 spells the low time-base read as mfspr XO 339 SPR 268; Phase 14 TIME-02 must accept mfspr 339 and mftb 371 with TBR 268/269
- [Phase 13]: 13-03: Phase 15 admission starts from the deciding vi_guest.c digest and must re-probe if the source changes (total bound has no margin)
- [Phase 13]: Phase 13 plan 04: exactly the Implement-line forms are implemented; the synthetic profile refuses all, unlisted neighbours stay refused, time-base words stay refused (SC4 exception)
- [Phase 13]: Phase 13 plan 04: halfword and word accesses require natural alignment, byte accesses none; update lwzux refuses RA=0 and RA=RD and updates RA only after the load
- [Phase 13]: Phase 13 plan 04: every tagged test literal is re-derived by tools/forms_reference.py (outside the gate); forms_api enrolled with FORMS_REQUIRED and a forms wrong-result control, original-sum re-admitted (source_sha256 only)
- [Phase 13]: 13-05: Documented only the twelve Implement-line forms; no carry, divide or XER rules exist because no such form was probed
- [Phase 13]: 13-05: Time-base words stay refused-and-pinned on both profiles; values are Phase 14 TIME-02 (explicit exception to SC4)
- [Phase 14]: 14-01: homebrew-vi-1 is created through gc_create_homebrew_ex and a three-row descriptor table; behavior reads m->timed and m->windows, and profile ids are compared only in option validation and the table
- [Phase 14]: 14-01: ticks += 3 after every successful retirement on all profiles; TBL/TBU = ticks/12 via mfspr XO 339 and mftb XO 371 (TBR 268/269) decoded after the SPR8 moves; every other SPR and time-base spelling stays refused
- [Phase 14]: 14-01: gc_read_guest_time refuses with GC_UNSUPPORTED_CAPABILITY before struct_size is read; the options form refuses flags != 0 and non-homebrew profiles before any allocation and accepts a larger struct_size
- [Phase 14]: 14-01: time_mmio_api sanitizer compile and link lines were added with the target (RESEARCH 4.5 item 2 deviation); CTest registration waits for 14-05
- [Phase 14]: 14-02: windows and the VI block are reached only through the slow-path stubs (windows flag, alignment, uncached alias, hardware window); fetch gains a miss-only helper, the RAM fast paths and gc_read_memory are unchanged; the 32-bit VI access is two 16-bit halves, lower address first, both looked up before either is accessed
- [Phase 14]: 14-02: the 34-half VI table is in src/vi.h with a source tier per row; the eleven timing-critical rows are two-source (community document and libogc video code, retrieved 2026-11-25 UTC); DI2, DI3 and the 0x48 layout are single-source; DPV and DPH formulas are in place and read 1 until the 14-03 beam
- [Phase 14]: 14-02: the plan atomicity vectors at 0x4A and 0x46 are not word aligned and no aligned pair has exactly one hole, so the hole-in-one-half path is unreachable and a faulting 32-bit store is unobservable through the public API; vectors pin alignment faults and 14-04 treats removal of the second lookup as an equivalent mutant
- [Phase 14]: 14-03: the VI beam latches HLW (clamp 342..511 else 429) and the field length (clamp 1..2047 else 525) only at reset and at each field start; the five timing registers read back at once, DI0..DI3 compare live against the latched width, status is set whatever ENB says and a store can only clear it; project-defined, hardware-unverified
- [Phase 14]: 14-03: gc_advance keeps one step() call site and cuts the run into slices ending at ceil(room/3) before the next VI deadline; vi_boundary runs once per slice with if, never while; the one-boundary-per-call property is a static assertion (3 x 4096 = 12,288 < 36 x 342 = 12,312)
- [Phase 14]: 14-03: the beam free-runs from tick 0 with DCR.ENB = 0 at reset (disabled means scanout off, not polled time stopped); RESEARCH 4.2 off-by-one corrected (pc at the lhz after 20,594 retired, at the cmplwi after 20,595, at b . after 20,597)
- [Phase 14]: 14-03: local benchmark against the pre-phase core: store_loop minimum 0.999-1.083 and surface minimum 1.037-1.143 of A over four runs (inside the stated tolerance); medians read 5-23 percent higher in B on a loaded host, recorded as a caveat for the phase verifier, no cause inferred
- [Phase 14]: 14-04: tools/time_reference.py re-derives all 258 tagged time_mmio_api literals from exact NTSC rationals, the PowerPC and VI field layouts and an instruction-level model of each polling guest over its own beam with exact steady-state loop skipping; no C literal needed correction; stdlib only, no os/subprocess/ctypes import (AST gate); forms_reference imported by path
- [Phase 14]: 14-04: mmio_stream_fuzz is the sixteenth time_mmio_api case: 192 programs (96 valid-only, 96 wild) must agree across budgets 1, 17 and 4096 in registers, CR, PC, LR, CTR, stop, instruction, ticks, timebase and a RAM window; outcome classes pinned (96 faults, 96 exhausted); valid-only programs loop back so the VI is read after every half-line boundary
- [Phase 14]: 14-04: fifteen planted mutants (K, divisor, skipped/duplicated boundary, > visibility, HCT half, alias write, halves, DPV, byte, misaligned, fault time, clamp) are each detected on git-archive scratch copies; the VI odd-half guard is defended twice so the alias half detects a dropped alignment check; second-lookup removal survives as equivalent (not claimed as tested)
- [Phase 14]: 14-05: gc_test_vi_consistent is stricter than the plan list (line start not after the clock, half-line ticks equal 36 x width, field length 1..2047, DPV and DPH ranges) and the seam refuses an unrepresentable tick; both pinned by the allocation cases
- [Phase 14]: 14-05: time_mmio_api CTest TIMEOUT is 24 s (4 x the largest observed sanitizer runtime on a loaded host); docs/homebrew-vi-profile.md does not claim 32-bit window atomicity as tested
- [Phase 14]: 14-06: public docs say the time-base words are refused on the synthetic and flat profiles and implemented only on homebrew-vi-1 (capability 7687, flat 1543 and synthetic 7 unchanged); the VI register map and polled timing exist for the new profile only; scanout, frames, interrupts, SI, audio, GX and PAL stay absent
- [Phase 14]: 14-06: three more benchmark runs at phase close read store_loop minimum 0.987-1.016 and surface minimum 1.090-1.200 (surface +15% tolerance exceeded in two of three, 3.4-5.5 microsecond window, load 12-14); verdict narrowed to the first four runs, non-gating, idle-host re-measure left open for Phase 15
- [Phase 14]: 14-06: both canonical lanes green at phase close with normalized reports equal to the pre-phase baseline, symbols baseline plus gc_create_homebrew_ex and gc_read_guest_time, frozen files unchanged; 14-VALIDATION.md signed off with status validated
- [Phase 15]: 15-01: the top-left base's page-offset flag and x-offset govern both parities (24-bit field, flag shifts left 5); bottom-left high bits 12:8 stored and ignored; project-defined, hardware-unverified (OQ-1, CONTEXT line 29 wins over the stale RESEARCH copy)
- [Phase 15]: 15-01: latch buffer is the fourth owned allocation on homebrew-vi-1 only; capability 7719 is static; video_api is built in both lanes and not registered with CTest until 15-05
- [Phase 15]: 15-02: tools/video_reference.py derives 172 tagged values (71 vectors) independently and checks every scene row's register halves against the halves composed from its stated intent; 42 hand-assembled scenes pin the blank tiers, the page-offset rule (P1-P7) and the exact RAM-end extent; picture registers are read at the field end and timing registers apply at the next field start (mid-field active-lines store: height 100 at the nominal first field end, then 245-half-line fields)
- [Phase 15]: 15-02: all 14 planted mutants of the 15-01 latch code detected after an unmutated control (7 extras detected, the two documented equivalents survive as predicted); no 15-01 code defect found, src/ unchanged; both canonical lanes green with normalized reports equal to the baseline
- [Phase 15]: 15-03: the pinned probe of the compiled VI guest (Clang 22.1.8) emits only or, lwzux, lhz and sth plus sync, eieio and dcbf (4 semantic, 7 total, zero constrained re-probes); tools/build_vi.py gates on the implemented set read from the Phase 13 report (exit 3 on a gate failure); the literal oracle (530db92) precedes the admitted 2,128-byte product (9a414b2, sha256 9ba84ed8...) which precedes the first guest case (45921be)
- [Phase 15]: 15-03: video_guest_oracle compares all 2,457,600 latched bytes of eight fields (serials 1-8, tick 8,108,100 x s) to the literal band specification; per-field and total FNV-1a-64 (total 83d3f1f296c72325) are re-derived by tools/video_reference.py (217 tags, 83 vectors) and equal the research cross-check values; split invariance holds for the guest and four hand programs over four call schedules; the three control modes exit 42 with exact stderr markers; the pinned replay is byte-identical
- [Phase 15]: 15-03: tools/build_vi.py --check treats generated outputs as optional while prepare and generation are strict, --generate reads no compile command inventory (fix 81f5517), admission binds source, recipe and oracle digests, the probe record and gate rule, and PRODUCT_SHA is pinned in the tool
- [Phase 15]: 15-04: the write-stream fuzz checks every latch of all 48 programs against the generator's own store timeline (the registers at latch_tick / 3, the field-length tick chain, the test's geometry rule and the pattern model), with the budget-1 shadow proving the timeline against the machine's retirement; a tall frame is always followed by a long field, so tall programs latch once
- [Phase 15]: 15-04: CTest TIMEOUT for video_api is 26 s (4 x the largest observed sanitizer runtime 6.48 s); projected sanitizer lane delta +7.6 s against the +8 s budget (thin margin), no lever applied, 15-05 and 15-06 re-measure the enrolled lanes
- [Phase 15]: 15-05: the installed consumer --vi route reads all eight fields of the admitted guest through gc_read_video and compares 2,457,600 bytes with its own literal band specification; the package vi_output receipt (fields 8, bytes 2457600, fnv1a64 83d3f1f296c72325) is compared with video_reference.field_digests over the literal oracle; the route writes no file or PGM (OQ-3), and the profile and qualification sections landed here so docs() could register them in the single check.py edit
- [Phase 15]: 15-05: one batched enrollment (ede3600) and one admission (b1e840a, source_sha256 only, 59c38f4b...) enroll video_api (11 CTest tests, TIMEOUT 26), the twelve VIDEO_REQUIRED cases, three exit-42 markers, the video reference stage, build_vi hooks, six VIDEO_PHRASES (docs_controls 14) and 49 package evidence names; producer evidence also binds probe_vi, producer, forms_reference and the probe report; tools/check.py must not be edited again without a new reviewed admission
- [Phase 15]: 15-05: enrolled lane cost was measured in paired interleaved runs against the pre-enrollment tree; levers applied: budget-1 split schedule bounded to the first two fields of the long programs (871f772) and probe_vi loaded on first use (0c7b01b); after them the sanitizer pairs read +5.0 to +12.0 s (median +7.1) and the normal lane +4.1 to +5.4 s against the +8 s budget; fuzz-size levers unapplied, 15-06 re-measures
- [Phase 15]: 15-06: public docs state capability 7719, the field-end XFB snapshot and raw frame API and every remaining limit; docs/libfuturo-fit.md records the dated 2026-11-25 LibFuturo facts (no YUYV, analog, four-port identity, disconnect or rumble contract; adoption unqualified) with no sibling locator
- [Phase 15]: 15-06: phase close cost minima over six runs per lane: normal 16.17 s (+4.79 s over the 11.38 s baseline minimum), sanitizers 20.65 s (+7.14 s over 13.50 s) after one repeat set (the first set alone read +8.31 s); close load 4.7 to 8.7 against baseline 10.3 to 13.4; fuzz-size levers unapplied
- [Phase 15]: 15-06: the frozen-file gate exits 1 for one documented added line in tests/surface_controls.py (the vi_output key of its hand-built receipt, 15-05); everything else frozen equals the base revision; 15-VALIDATION.md signed off with that exception and the cost caveats stated
- [Phase 16]: SEAM-02 within-cut: draft SI guest needs 3 new forms (bclr BO12, rlwimi, stwux), margin semantic=2 total=3; compiled guest stays in v0.6; Phase 18 must match deciding_source_sha256 210bc3e5 or re-probe
- [Phase 16]: 16-02: SI oracle freezes manual transfers on SIBUF, poll path 0x40 mode 3 only, refusal marker UNRUN, lock-skip poll; all spec-derived, hardware-unverified
- [Phase 16]: 16-03: baseline minima normal 18.48 s and sanitizer 21.70 s total_seconds (5 interleaved rounds); milestone bound +8 s = 26.48 s / 29.70 s; ctest -j4 stable here (zero failures); sanitizer video_api and time_mmio_api timeout headroom only 2.9x under -j4, no TIMEOUT changed
- [Phase 16]: 16-04: SI stages are marker-gated dict data merged by generic helpers in tools/check.py; ctest runs -j min(4, cpu_count) with GC_CTEST_SERIAL=1 fallback
- [Phase 16]: 16-04: pinned expected landed stages: Phase 16 close [16a,16b]; Phase 18 close all six (SEAM-02 within-cut)
- [Phase 16]: 16-04: --admit rewrote reference_tools.python (3.14.4 to 3.15.2); reverted by hand so the admission diff is source_sha256 only
- [Phase 16]: 16-05: only the 32-bit slow paths dispatch through region_find; the input member was added to gc_machine in Task 1 because region_find reads it
- [Phase 16]: SI state embedded in gc_machine (no new allocation); minimal poll delivery and gc_test_si_poll pulled forward into 16-06 because oracle si_api vectors need a poll host operation
- [Phase 16]: 16-07: one si_command core shared by manual transfers and polls; poll path accepts only 0x40 mode 3; motor level is hashed guest state; diagnostic event counters read through the private seam gc_test_si_events
- [Phase 16]: 16-08: close evidence is local only (hosted CI unavailable; -j bound measured locally only); serial sanitizer fallback 31.87 s carried to Phase 18
- [Phase 17]: 17-01: T9 rule table drives PollBeam; five 17-02 conflict ids absent from the oracle; split cut points are set instruction indices
- [Phase 17]: Model frozen at 6b2574c; later oracle changes need a 'model amendment' commit
- [Phase 17]: 17-03: si_boundary gates on poll_en != 0 and fires on half_line == poll_next; a lock skip still advances poll_next; the region store and poll seam pass the storing instruction's own tick
- [Phase 17]: 17-03: si_hash appends generation, change_tick, poll_en, poll_step, poll_next after the host fields
- [Phase 17]: 17-04: si_host_set is the one setter shared by gc_set_pad_port and the private seam; NONE stores a canonical empty pad and stops a running motor (generation +1); no raw-store path was needed
- [Phase 17]: 17-05: poll checkpoint words are read on twin machines and set ticks are built from tagged poll ticks, pinned by the oracle cut, call and digest tags (no model amendment)
- [Phase 17]: Stage 17 landed in one commit with pad_api TIMEOUT 14 (4 x 3.466 s sanitizer); Phase 17 close minima 13.87 s normal and 14.76 s sanitizer
- [Phase 18]: 18-00: compile-2 bytes reused unregenerated; six-word refused set accepted; one compile left
- [Phase 18]: 18-01: one tape set sits one instruction before its poll; the wrong split leaves only that set uncut (Decision 5 reading)
- [Phase 18]: 18-02: bclr BO 12, rlwimi and stwux decoded from fields (no compiled-word matching); forms_reference check 275 vectors, 20 known answers; stwux neighbour moved in the implementing commit
- [Phase 18]: 18-04: second admission of tools/check.py (stage pin fixtures/si-stages.txt, pattern-required hooks, gc_test_si_events, probe.elf/pin/fixture.elf bound, tape digest memo); check.py and original-sum.json frozen for the rest of v0.6
- [Phase 18]: 18-05: tagged wrong-split landing tick (grid from tick 0) disagrees with the oracle's restart-rule call counts; test asserts only the grid-independent window, amendment deferred to the 18-08 admission re-bind
- [Phase 18]: si_guest_api TIMEOUT 14 s = max(10, ceil(4 x 3.40 s sanitizer runtime under host load)); wrong-split landing tick derived on the cut-restart call grid (113,241,156)
- [Phase 18]: 18-09: stage 18m landed; campaign cached by input digest (cold about 40 s, warm 0.1 ms); warm minima 17.23 s normal and 16.25 s sanitizer within bounds
- [Phase 19]: 19-01: repoint archived gate-decision path instead of copying into fixtures
- [Phase 19]: 19-14: 19c requires 19d (not 19l) so both DEC landing orders admit
- [Phase 19]: 19-02: 19p keeps requires none; closed prefix enforced by si_landed_checked; IRQ tool paths are string constants so preflight stays green until files land
- [Phase 19]: 19-03: probe within-cut on first pinned compile (3 semantic: rfi, mtmsr, mtspr DEC; 0 compiled-emergent); freezing commit 2d08c9a
- [Phase 19]: PROBE-01 decided within-cut on the first pinned compile; compiled ISR guest and --irq route stay in v0.7
- [Phase 19]: Oracle (19-05): DEC write anchors at the time base before the writing instruction; first pending fetch index 4 x (floor(i/4)+value+1); SRR1 entry copy list from the 750 user manual with the PEM difference recorded
- [Phase 19]: 19-06: bench verdicts need >= 6 interleaved single-round invocations of 15 samples; surface single-round A/A spread was 0.856-1.285
- [Phase 19]: 19-07: rfi refuses any refused SRR1 bit (oracle srr1_refusal_at_rfi), not only bits inside the restore mask
- [Phase 19]: 19-08: SRR0/SRR1 SPR check sits before the time-base block; opcode-flip neighbours assert interrupt state unchanged rather than refusal
- [Phase 19]: 19-09: intr_pending is the single priority-order site (EE, external, DEC slot); stage 19d oracle scenarios use the three-word EE preamble
- [Phase 19]: 19-10: surface B/A 1.377 > 1.15, no redesign path for rule 1, dec_decision move; CPU-04 and DEC halves moved to Phase 20
- [Phase 19]: 19-12: DEC-moved branch; only non-DEC partitions and the storm bound in stage 19s, DEC-deadline cut stays with 19c/Phase 20; CPU-05 left Pending
- [Phase 19]: 19-13: lifecycle, fuzz and allocation coverage over existing state only (DEC moved); no src change needed; reserved decrementer slots asserted zero
- [Phase 20]: 20-01: delivery test per instruction carried the hot-loop overhead; capability split (always-inline run_slice/step, two instantiations) passes the frozen rule; overhead_decision proceed
- [Phase 20]: 20-02: intr_pending takes the time base; DEC settles after the EE and external tests so legacy and EE-clear loops add nothing
- [Phase 20]: 20-02: seam re-anchors DEC at the new time base with the old reading and latched request after the VI rebase succeeds
- [Phase 20]: Stage 19c programs for parameterized DEC writes are built from tagged word bases; only fixed-shape guest programs became oracle rows
- [Phase 20]: Stall across 2^32 epochs is proved on the pure settle functions because no seam moves the clock without rebasing
- [Phase 20]: 20-04: intr_pending is the test-line wrapper over intr_select; machine.c computes the external level (test line, then device lines when pi_mask is nonzero) after the EE test; vi.h untouched
- [Phase 20]: 20-05: VI 0x6C lives in gc_intr behind has_intr (src/vi.h untouched); the inspector reads a settled copy and shares external_level with the delivery check
- [Phase 20]: Timing registers apply from the next field start per the VI document, not the next half-line boundary as the 20-06 plan text says (label vi_timing_latch_field_start)
- [Phase 20]: Oracle refuses DI schedules that depend on the compare width at a reprogrammed field start (label vi_field_start_compare_width); scenarios avoid them
- [Phase 20]: Clock jump keeps the beam position (label vi_clock_jump_reanchor); split scenarios use two DI sources with the jump between raises; the reprogrammed one needs about 2.7M guest instructions
- [Phase 20]: Plan 20-07: the label table is printed by int_lines_api --labels because the frozen gate report schema takes no extra case keys
- [Phase 20]: Plan 20-07: oracle models the reset-enabled DI0 and DI1 registers (label vi_di_reset_enables); a Phase 21 guest must clear or acknowledge DI1 before using the VI line
- [Phase 20]: 20-08: stage 20n landed with no oracle or src change; final hot-loop verdict decision=proceed, phase_close_decision proceed 2026-12-02
- [Phase 20.1]: Alias rule project-defined, hardware-unverified; label mem_phys_alias_data_words under new mem_ prefix; oracle derived independently of src/ (model amendment commit first)
- [Phase 20.1]: Alias branch sits after the windows/alignment guard, has_intr tested first, bound EA <= ram_size - 4 unsigned
- [Phase 21]: 21-00: one-word stage phrases damaged by last character; IRQ tape-digest oracle strict once 21g lands (G-01)
- [Phase 21]: 21-01: guest counters have one observation point per key (mailbox at done for five, inspector at window end for ext_entries 19); SI entries derived as 0 because the guest never writes SICOMCSR
- [Phase 21]: 21-02: wrong-profile floor compares registers and guest time (legacy state hash is the constant 0) and reads the oracle MSR and delivery count from an interrupt-profile twin; rfi alignment guest gets a nop tail section at the aligned target
- [Phase 21]: 21-03: fixture source keeps the name guest.c (amendment A-07); rebuild and admit validate pinned inputs, not an admission
- [Phase 21]: R-01 executed (plan 21-03.1): flip table indexed by the frame word, sixteen sets, re-probed within the cut, compiles_used 2, no gate file touched
- [Phase 21]: 21-04: --irq route reused after re-verification; guest counters checked as relations; irq_guest_api guarded by marker or GC_IRQ_SCRATCH_DIR, TIMEOUT 40 s from 9.83 s sanitizer maximum
- [Phase 21]: 21-05: starved-ISR control patches the display-interrupt acknowledgement immediate of a temporary product copy, offset found by ELF parse; counter controls change each of 18 fields alone
- [Phase 21]: 21-05: stage 21g marker landed last with pin and CMake; API-01, GUEST-01, PKG-01 Complete on the installed irq receipt
- [Phase 21]: 21-06: mutant detection is the first failing case equal to the primary; mutants sharpened by evidence, never weakened
- [Phase 21]: 21-07: normal-lane cold budget (82.17 s) missed at 99.99 s after a CMakeLists.txt edit; recorded, budget unchanged, owner decision pending
- [Phase 21]: 21-08: the header comment edit was made (comment-only, preprocessed stream equal to 2e68a2d); the close decision line uses the stricter predicate, the literal acceptance command reads any include diff as hold

## Operator Next Steps


- Complete milestone v0.7 with /gsd-complete-milestone (audit: v0.7-MILESTONE-AUDIT.md)

### Blockers

- None. The 21-07 normal-lane cold budget miss (99.99 s vs 82.17 s) was waived by the owner on 2026-12-03; the registered literal is unedited.
