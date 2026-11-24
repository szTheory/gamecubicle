---
phase: 13-seams-benchmark-and-measured-forms
plan: "03"
subsystem: host-tools
tags: [instruction-form-probe, pinned-producer, scanout-cut-gate, gate-decision, freestanding-c, elf-decode]

requires:
  - phase: 13-seams-benchmark-and-measured-forms
    provides: 13-02 verified pinned producer archive in the producer cache and tools/probe_vi.py with the counting rule, hard zeros and both cut bounds frozen before any probe existed
provides:
  - fixtures/vi-probe unadmitted deciding draft of the Phase 15 VI guest (original freestanding C, barrier-bearing, placeholder indices) with its startup and linker script
  - fixtures/vi-probe/probe.elf and probe-report.json recorded by the pinned Zig 0.17.1 producer, regenerable offline from the ELF and by explicit replay
  - 13-GATE-DECISION.md with one Outcome (within-cut), one Deciding variant, one Margin, one Time-base readings line and the Implement list that drives plans 13-04 and 13-05
affects: [13-04, 13-05, 14-time-and-mmio, 15-vi-scanout]

# Actuals (#2632): chars/4 over the committed text of this plan (guest source, startup, linker script, report, gate document); probe.elf is binary and not counted
actuals:
  tokens: 7072
  tasks: 2
  commits: 2
plan_head_before: 9aa632b4e30dace91d4c3869dce1aa4c4683e671
plan_head_after: 3e4b341a7ca843da4f4848b0bee7164701b3f1a1

tech-stack:
  added: []
  patterns:
    - "Probe-then-decide: the draft's report is committed before any constraint is considered, the gate binds report and source by SHA-256, and a document check ties the recorded outcome to the report verdict"
    - "A pre-registered rule decides and the gate document states what every alternative reading would have produced, so the sensitivity of the outcome is on the record"

key-files:
  created:
    - fixtures/vi-probe/vi_guest.c
    - fixtures/vi-probe/start.s
    - fixtures/vi-probe/link.ld
    - fixtures/vi-probe/probe.elf
    - fixtures/vi-probe/probe-report.json
    - .planning/phases/13-seams-benchmark-and-measured-forms/13-GATE-DECISION.md
    - .planning/phases/13-seams-benchmark-and-measured-forms/13-03-SUMMARY.md
  modified: []

key-decisions:
  - "FORM-02 outcome is within-cut: the pinned producer's compile of the deciding draft gave new_form_count_semantic 9 (bound 10) and new_form_count 12 (bound 12), no FPU opcode, no undefined symbol, no unclassified word; the total bound has zero margin"
  - "The outcome is sensitive to the two pre-registered deciding choices: counting the time-base read once (semantic 10, total 13), reading 'about ten' as one unwidened bound (total 12 > 10), or both would each have been over-cut. The rule frozen in 13-02 before the probe decides; no constraint or re-probe ran, so the constrained variant is unmeasured"
  - "The pinned Clang 22.1.8 emits the low time-base read as mfspr XO 339 with SPR 268 (words 7c0c42a6 and 7fcc42a6), never the ISA-named mftb XO 371; Phase 14 must accept both encodings"
  - "The Implement list is the 12 counted forms (andi., stbx, cmpl, subf, or, lwzux, sync, eieio, dcbf, stb, lhz, sth); the time-base read is excluded and stays refused until Phase 14 TIME-02"

patterns-established:
  - "The deciding draft's source digest is the Phase 15 admission starting point; any source change there requires a fresh probe because the total bound has no margin"

requirements-completed: [SEAM-03, FORM-02]

coverage:
  - id: D1
    description: "The pinned producer compiled the deciding draft guest; the committed report lists every emitted form with counts and classes, undefined symbols, FPU opcodes, barrier presence, memory-width forms, raw time-base words and both counts, and regenerates byte-identically offline from probe.elf"
    requirement: SEAM-03
    verification:
      - kind: other
        ref: "python3 -I tools/probe_vi.py --check prints PROBE_CHECK_PASS with forms_verified_by check and guest_producer_invocations 0"
        status: pass
      - kind: other
        ref: "python3 -I tools/probe_vi.py --rebuild --archive <cache>/zig-aarch64-macos-0.17.1.tar.xz prints PROBE_REBUILD_PASS with identical report and product bytes"
        status: pass
      - kind: other
        ref: "python3 -I tools/probe_vi.py --self-test prints PROBE_SELFTEST_PASS cases=12"
        status: pass
    human_judgment: false
  - id: D2
    description: "The deciding draft is original freestanding C (only stdint.h, no floating types, unconditional eieio/sync/dcbf), the report carries no local path, and no producer archive, sidecar or toolchain path is in the repo"
    requirement: SEAM-03
    verification:
      - kind: other
        ref: "plan Task 1 third automated check: path grep empty, include and type-keyword check, eieio/sync/dcbf greps, git status --ignored has no tar.xz/minisig/zig-aarch64 path"
        status: pass
    human_judgment: false
  - id: D3
    description: "13-GATE-DECISION.md records one Outcome consistent with the report verdict, binds the report and deciding source digests, states both time-base readings, the margin and the SC4 exception, and lists the Implement forms"
    requirement: FORM-02
    verification:
      - kind: other
        ref: "plan Task 2 four automated checks (line counts, digest binding, outcome-vs-verdict, Margin and Time-base readings consistency, ROADMAP/REQUIREMENTS untouched for within-cut) all exit 0"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-11-23
status: complete
---

# Phase 13 Plan 03: Real-guest probe and FORM-02 gate decision Summary

**The pinned Zig 0.17.1 producer compiled an original barrier-bearing draft of the Phase 15 VI guest to 12 counted new instruction forms (9 with semantics, 3 no-op-class barriers) with no FPU, helper or unclassified word, and the FORM-02 gate is recorded as within-cut under the rule frozen before the probe, with zero margin on the total bound.**

## Performance

- **Duration:** 6 min
- **Started:** 2026-11-24T03:13:24Z
- **Completed:** 2026-11-24T03:19Z (probe, gate and checks; metadata commit follows)
- **Tasks:** 2 (both committed)
- **Files created:** 5 under `fixtures/vi-probe` and the gate document; no tool, gate, build or planning-index file other than the metadata files was edited

## Accomplishments

- **SEAM-03 probe record (Task 1, tracer):** `fixtures/vi-probe/vi_guest.c` is the conventional hardware-style guest of Decision 8: cached frame buffer painted by volatile word loops, a `dcbf 0,p` loop over every 32-byte line, `sync` after the setup writes and after the flush, `eieio` after the four frame-address writes, a 32-bit `mftb` low read, placeholder VI indices, two separate frame arrays, literal palette words. `start.s` copies the surface startup with `bl probe_main`; `link.ld` copies the surface script with `.text`, `.input` (also collecting `.rodata*`), NOLOAD `.xfb` and `.mailbox`, and `ASSERT` size checks. `probe_vi.py --generate` linked a 1356-byte product with 105 text words and wrote the report in one run; `--check` (offline, `forms_verified_by: check`, zero producer invocations), `--rebuild` replay (identical bytes) and `--self-test` (12 cases) all passed. The tracer gate (auto mode) re-ran the whole Task 1 verification after the commit and before Task 2: it passed, so the plan expanded.
- **FORM-02 gate record (Task 2):** the report verdict is `within-cut`, so no constraint and no re-probe were applied; initial and final report digests are the same. `13-GATE-DECISION.md` binds the report and deciding source by SHA-256, quotes the frozen counting rule and the "about ten" reconciliation, records the margin, the time-base exception to success criterion 4, the pre-probe source choices and the Implement list. All four plan verification commands pass; ROADMAP.md and REQUIREMENTS.md are untouched, as required for a within-cut outcome.

## Probe result

| Item | Value |
|------|-------|
| Report sha256 (initial = final) | `2cae72ac45c42a9c6671de8ebb9b0607f27a4f9636fc47451f35f6507aa4e238` |
| Deciding source sha256 | `142ba33edea0b0f89987d77610d7dfcba1b96c3d58a8933f91e0804fc925b265` |
| Product sha256 (probe.elf) | `42cbb4f2e5c5ede3ce1a80b23cc01dfc17f7ec6673e039ea90cff8aa050d5f2e` |
| `new_form_count_semantic` / bound | 9 / 10 (margin 1) |
| `new_form_count` / bound | 12 / 12 (margin 0) |
| New forms | andi., stbx, cmpl, subf, or, lwzux, stb, lhz, sth; no-op-class: sync, eieio, dcbf |
| Time-base words | `7c0c42a6`, `7fcc42a6` (both `mfspr` XO 339, SPR 268; excluded from the counts) |
| FPU opcodes / undefined symbols / unclassified | none / none / none; `elf_linked` true; `loader_compatible` true |
| Time-base excluded vs counted once | within-cut (9/12) vs over-cut (10/13) |

## Task Commits

1. **Task 1: Deciding draft guest compiled by the pinned producer, initial probe committed (SEAM-03, tracer)** - `a9f1579` (feat)
2. **Task 2: Record the FORM-02 gate decision (FORM-02)** - `3e4b341` (docs)

**Plan metadata:** the `docs(13-03)` completion commit follows this file.

## Files Created/Modified

- `fixtures/vi-probe/vi_guest.c` - unadmitted draft guest, 123 lines, only `<stdint.h>`
- `fixtures/vi-probe/start.s`, `fixtures/vi-probe/link.ld` - startup and linker script
- `fixtures/vi-probe/probe.elf`, `fixtures/vi-probe/probe-report.json` - pinned product and recorded probe
- `.planning/phases/13-seams-benchmark-and-measured-forms/13-GATE-DECISION.md` - the decision record

## Decisions Made

- **The outcome follows the frozen rule and its sensitivity is disclosed.** The total bound is met exactly (12 of 12). The rule that counts the time-base read zero times and reads "about ten" as two bounds was pre-registered in 13-02; each alternative reading is over the cut (counted: 13 > 12; unwidened single bound: 12 > 10). The gate document says this in its Outcome rationale rather than presenting a comfortable pass. If a later reviewer prefers an alternative reading, the pre-registered path is the Decision 8 constraint followed by one re-probe, which was not run here and whose result is unknown.
- **No constrained variant was measured.** The plan reserves the uncached-alias constraint for an over-cut result; running it anyway would have been post-hoc tuning of the deciding variant. The gate document names the constraint but makes no claim about its counts.
- **Implement list excludes the time-base read** (Decision 3). It is refused-and-pinned in 13-04 and its values are verified in Phase 14 TIME-02, recorded as the explicit exception to success criterion 4.
- **Aligned frame buffers kept:** the draft keeps `aligned(32)` for the frame arrays because the per-line flush assumes 32-byte lines; the report records `loader_compatible: true` for the resulting layout.

## Deviations from Plan

### Auto-fixed Issues

None. No deviation rule was triggered. `tools/probe_vi.py` is listed in the plan's files but was not edited: no unclassified word occurred, so no decoder entry was needed, and the frozen constants are untouched.

### Execution notes (within plan latitude)

1. No new acquisition run was needed: the Task 1 precondition held (13-BLOCKED.md absent, `producer.py verify` printed `PRODUCER_VERIFY_PASS` on the cached archive), so no network access happened in this plan.
2. The gate document's `Implement:` entries use `<mnemonic> <encoding key>` separated by commas so that plan 13-05's parser (first token of each comma-separated entry) reads the mnemonic.

## Issues Encountered

None.

## Limits and Unknowns

- The probe decodes and counts instruction forms of one draft; nothing executed the draft, and every VI index, bit and the window base is a labeled placeholder. It does not show that the Phase 15 guest will contain exactly these forms.
- The "real VI guest source" of SEAM-03 is the CONTEXT-locked draft of that source. Phase 15 admission starts from `vi_guest.c` and must re-probe if the source changes, because the total bound has no margin.
- The counting rule depends on the decoder tables of `tools/probe_vi.py` (about 150 encodings, fail-closed as unclassified); the Python interpreter-set port was checked against the baseline interpreter in 13-02.
- The time-base spelling (`mfspr` XO 339) is observed for this source and this pinned producer, not a general claim.
- `loader_compatible` mirrors only the PT_LOAD alignment rule of `src/elf.c`; it is not a full loader acceptance claim.
- Hosted CI does not run the probe, by design.

## Known Stubs

None. The placeholder register indices in `vi_guest.c` are labeled probe input, not a stubbed data path; Phase 14 VI-01 supplies the literal table and Phase 15 admits the real guest.

## Threat Flags

None. No new network endpoint, auth path or trust-boundary file access: the compile ran only from bytes accepted by `producer.load_verified`, and no archive or sidecar path entered the repo.

## User Setup Required

None.

## Next Phase Readiness

- Plans 13-04 and 13-05 can proceed: 13-BLOCKED.md is absent, the gate document is committed with one Outcome, an Implement line and an "Exceptions to SC4" section, and `probe_vi.py --check` passes. They implement exactly the 12 forms on the Implement line.
- `build-phase13-baseline/` (13-01) is still required by 13-04 and 13-05.
- Phase 14 TIME-02 must accept `mfspr` XO 339 with SPR 268/269 and `mftb` XO 371 with TBR 268/269.
- ROADMAP.md and REQUIREMENTS.md were intentionally not changed by this plan's outcome (scanout stays in Phase 15).

## Self-Check: PASSED

- Created files exist: `vi_guest.c`, `start.s`, `link.ld`, `probe.elf`, `probe-report.json` under `fixtures/vi-probe`, and `13-GATE-DECISION.md`.
- Commits reachable from HEAD: `a9f1579`, `3e4b341`.
- `tools/`, `src/`, `include/`, `tests/`, `CMakeLists.txt`, `ROADMAP.md` and `REQUIREMENTS.md` are byte-unchanged between the plan base and the second task commit; no archive, sidecar or toolchain path is in the repo.

---
*Phase: 13-seams-benchmark-and-measured-forms*
*Completed: 2026-11-23*
