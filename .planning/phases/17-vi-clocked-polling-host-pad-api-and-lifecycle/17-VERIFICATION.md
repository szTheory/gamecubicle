---
phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
verified: 2026-12-01T23:30:00Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-01-PLAN.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-01-SUMMARY.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-02-PLAN.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-02-SUMMARY.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-03-PLAN.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-03-SUMMARY.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-04-PLAN.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-04-SUMMARY.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-05-PLAN.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-05-SUMMARY.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-06-PLAN.md
  - .planning/phases/17-vi-clocked-polling-host-pad-api-and-lifecycle/17-06-SUMMARY.md
  - CMakeLists.txt
  - docs/homebrew-si-profile.md
  - include/gamecubicle/gamecubicle.h
  - src/machine.c
  - src/si.h
  - tests/pad_api.c
  - tools/si_reference.py
covered_digest: "v4:sha256:7eebe73ca8365259330940f362a258888cd3772def8cb57d985bd4d2f938fc3a"
behavior_unverified: 0
---

# Phase 17: VI-clocked polling, host pad API and lifecycle Verification Report

**Phase Goal:** A host can attach pads to four ports and see the guest-visible SI buffers and rumble output change exactly at poll instants evaluated on the VI half-line clock, split-invariantly, with a lifecycle that keeps host device state separate from machine state.
**Verified:** 2026-12-01
**Status:** passed
**Re-verification:** No, initial verification

## Evidence I ran myself in this verification

| Check | Result |
| ----- | ------ |
| `python3 -I tools/si_reference.py --self-test` | `SI_REF_SELFTEST_PASS cases=34 known_answers=39` |
| `python3 -I tools/si_reference.py --check tests/pad_api.c` | `SI_REF_PASS vectors=19 tags=407` |
| `python3 -I tools/si_reference.py --check-doc docs/homebrew-si-profile.md` | `SI_REF_DOC_PASS conflicts=15` |
| `cmake --build build`, then ctest `pad_api\|si_api\|si_transfer_api\|time_mmio_api\|video_api\|allocation_api` -j4 | 6/6 passed |
| `build/pad_api` | exit 0, 13 cases all `passed` (split invariance ran 43.6M checks) |
| `build/pad_api --wrong-split` / `--wrong-result` | both exit 42 (control fails as designed) |
| `nm build/libgamecubicle.a` | only `_gc_set_pad_port` and `_gc_read_pad_output` added as public pad symbols; no private test seams visible |
| `python3 tools/check.py --build-dir build` (full normal canonical lane) | all stages PASS, including `SI stage table (landed ['16a', '16b', '17'])`; matches the pin in 17-VALIDATION.md |
| Model-first order (git timestamps) | oracle model commits 683b3f8, 27787aa, 258fc1b, 7e3afda (21:17 to 21:23) precede the first src poll commit 784ce70 (21:34); `model_commit` ordering holds |

## Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
| - | ----- | ------ | -------- |
| SC1 | `gc_set_pad_port` attaches or detaches any of four ports (sticks, independent analog triggers, click bits); invalid `struct_size`, port, reserved bits refused with no state change and no new `gc_status`; no cross-port leakage | VERIFIED | Header documents the ordered refusal matrix (gamecubicle.h lines 237-301); cases `pad_set_contract` (5656 checks), `pad_set_refusals` (414), `pad_port_isolation` (1402) pass; refusal cases compare the private SI state hash |
| SC2 | Polls follow the schedule: SIPOLL latched at field start, first poll 15 half-lines after, then every 2 x max(X,7) half-lines, short field polls nothing; one-boundary-per-call assertion holds; model authored and committed before poll code | VERIFIED | `si_boundary`/`si_poll_latch` in src/si.h latch at field end and fire at `half_line == poll_next` with step `2*max(X,7)`; hooked into the single VI boundary call in src/machine.c (~line 734). `_Static_assert` in src/vi.h line 41 and the time_mmio test assert (4096-budget call shorter than the shortest half-line) intact. `poll_schedule_nominal`, `poll_schedule_reprogrammed`, `poll_short_field_clamp` pass against oracle ticks. Model commits precede src commits (see above) |
| SC3 | One sampling rule; a set after tick T seen only by polls at ticks > T; schedule, results and rumble identical across budgets 1, 17, 4096 and a randomized partition at nominal and HLW 342 / short-field timing; wrong-split control fails | VERIFIED | `poll_sampling_rule` (7403), `poll_split_invariance` (43.6M checks), `poll_wrong_split` pass; `--wrong-split` exits 42; results are written at the poll tick in `si_poll_port` (never lazily at read) |
| SC4 | `gc_read_pad_output` reports motor level, generation counter, change tick; changes only on 0x40 delivery on an attached port; cleared by NONE and reset; keeps last level after a fault; preserved on refusal | VERIFIED | `pad_output_motor` (11071) and `pad_output_refusals` (280) pass; function is const and leaves `*out` untouched on refusal per header |
| SC5 | Create starts all ports NONE; reset and successful load keep pads and clear SI state and rumble; failed ops change nothing (SI state-hash seam in every refusal test); allocation counts after create unchanged | VERIFIED | `pad_lifecycle` (13369) and `pad_alloc_counts` (2036) pass; allocation_api also passes |

**Score:** 5/5 truths verified; 0 present-but-behavior-unverified.

## Requirements Coverage

Requirement IDs from plan frontmatter (POLL-01, POLL-02, POLL-03, PAD-01, PAD-02, PAD-03) all appear in REQUIREMENTS.md, are mapped to Phase 17 in its traceability table, and no Phase 17 requirement is orphaned.

| Requirement | Status | Evidence |
| ----------- | ------ | -------- |
| POLL-01 | SATISFIED | poll schedule cases, static assertion, src/si.h and machine.c hook |
| POLL-02 | SATISFIED | `poll_sampling_rule`, poll written at tick |
| POLL-03 | SATISFIED | `poll_split_invariance`, `poll_wrong_split`, `--wrong-split` exit 42 |
| PAD-01 | SATISFIED | set contract, refusals, isolation |
| PAD-02 | SATISFIED | motor and output refusal cases |
| PAD-03 | SATISFIED | lifecycle and allocation cases |

## Anti-Patterns

No debt markers or stubs found in the modified source path I read (src/si.h poll code, src/machine.c hook). The working tree is clean apart from `.planning/state.json`.

## Honest weighing of the stated caveats

- **Timing:** serial-lane times (normal 26.48 s, sanitizer 44.17 s) exceed baseline plus 8 s; the gated -j4 lane (13.87 s normal, 14.76 s sanitizer minima) is well inside. The +8 s milestone bound is explicitly checked in Phase 18, so this is recorded, not a Phase 17 gap. Hosted CI was unavailable and the bound was measured locally on a loaded host (numbers noisy).
- **Deferred gate gaps** (for example a deleted marker dropping a stage silently) are recorded in LESSONS.md for the Phase 18 admission; the stage pin comparison covers this at the Phase 17 close.
- **Hardware status:** all SI behavior beyond the cited sources (first-poll offset and cadence, RDST polarity, INBUF lock, five poll conflict rows) is project-defined, spec-derived and hardware-unverified, and labeled so in the profile document (15 conflict rows pass `--check-doc`). The pass here means the implementation matches the project-defined model, not real hardware.
- **Mutant check:** the 17-05 scratch poll-mutant check is non-canonical and I gave it no weight; canonical mutant campaigns belong to Phase 18. My negative evidence is the exit-42 controls and the oracle self-test controls that I re-ran.
- I did not re-run the sanitizer lane or three rounds; I relied on the recorded close receipts for those (stated in 17-VALIDATION.md) and re-ran the normal canonical lane once myself.

## Human Verification Required

None. All behaviors have automated verification (zero human UAT).

## Gaps Summary

No gaps. Phase 17 goal achieved against its project-defined, hardware-unverified model.

---

_Verified: 2026-12-01_
_Verifier: Claude (gsd-verifier)_
