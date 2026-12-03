---
phase: 21-isr-guest-controls-and-installed-evidence
plan: "07"
subsystem: bench-cost-and-qualification
tags: [int_guest, bench, cost-budget, qualification-mapping, pkg-02]
requires:
  - phase: 21-isr-guest-controls-and-installed-evidence
    provides: plan 21-05 admitted irq guest (fixtures/irq/fixture.elf); plan 21-06 campaign cost record; plan 21-01 pre-registration (bound and budgets)
provides:
  - "tools/bench_advance.c and tools/bench.py: non-gating candidate-side int_guest workload with an exact device-raised entry check, four negative controls in the bench self-test"
  - "21-BENCH.md results: valid int_guest sitting (decision line machine-derived) and cost results with computed check lines"
  - "docs/qualification.md section 'Interrupt inventories and cost': 86-row mapping table, property table, cost statement"
affects: [21-08]
status: complete
commits: 3
plan_head_before: b4bb4bb2148c1f5789fdae2d7bf431f91ad10d43
plan_head_after: 409e54b21585ed6b7ab08aca9e20aae2fb83ded0
actuals:
  tokens: 60000
  tasks: 3
  commits: 3
tech-stack:
  added: []
  patterns: ["extra bench rows are carried by the frozen verdict tool without edit (it keeps every row of side B and reads five by name); proven by a self-test case comparing verdict reports with and without the row"]
key-files:
  created: []
  modified:
    - tools/bench.py
    - tools/bench_advance.c
    - docs/qualification.md
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-BENCH.md
    - .planning/REQUIREMENTS.md
key-decisions:
  - "int_guest applies the v0.6 pad tape (28 literals copied from tests/irq_guest_api.c) with the same trimming as the guest test, after an untimed reset and an untimed all-ports-empty input state."
  - "The cold budget case is measured by a temporary comment-only line in CMakeLists.txt in the working tree (restored from a copy, `git diff --quiet HEAD -- CMakeLists.txt` verified), because a scratch copy would measure a fresh build instead of the budgeted build-file-edit case."
  - "The first sitting was invalid under the pre-registered A/A rule (surface 1.121) and was repeated; no bound was judged from it."
requirements-completed: [PKG-02]
---

# Phase 21 Plan 07: the int_guest bench row, cost against the registered budgets and the qualification mapping

The real ISR guest is measured as a non-gating bench row at 1.34 times the same tree's EE-never-set guest (bound 1.5), both lanes stay inside their warm bounds, and the qualification document maps all 86 interrupt inventory names; one registered budget is missed (normal-lane cold run, 99.99 s against 82.17 s) and is reported, not edited.

## What was built

**Task 1 (e76f8a2): int_guest workload.** The driver gains `int_guest` (compiled only with the int profile macro, normal binary, no private seam), the `--irq-fixture` argument (required with the profile, ignored without), and the `--irq-expect-wrong` control. After every sample `gc_read_interrupt_state` must show 19 taken external and 0 taken decrementer entries (oracle `--guest-counters`), else `BENCH_DRIFT int_guest` and exit 3. `tools/bench.py` registers the row in `INT_WORKLOADS` and `WORKLOADS` (not `LEGACY_WORKLOADS`), passes the fixture, and the self-test (now 12 cases) adds: pristine acceptance, a zeroed entry word, the external vector replaced by a bare rfi (retired counts stay exact, only the entry count catches it), a wrong expected count, a missing `--irq-fixture` refusal, and "verdict ignores extra row" (byte-identical verdict report with and without an `int_guest` row, decision `proceed`). `tools/bench_verdict.py` was not touched (`git diff --quiet 2e68a2d` exits 0, sha256 as registered).

**Task 2 (f8e81ae): the sitting.** Six interleaved pairs of 15 samples at load 6.7 to 7.3.

- Sitting 1 was invalid (A/A surface 1.121 above 1.10, verdict exit 4) and repeated, as registered.
- Sitting 2 valid (A/A surface 0.965, store_loop 0.924, si_guest 1.021). Frozen verdict on the same files: all five rules pass, `decision=proceed`.
- `int_guest_ns_per_retired: 3.439`, `int_ee0_ns_per_retired: 2.575`, ratio 1.336, decision line `within_bound` (computed by command). The A/A spread of 0.076 puts the bound edge at 1.386 to 1.614, so the result is outside the spread and conclusive. Per-invocation ratios ranged 1.31 to 1.49 and are quoted so the margin is not overstated.
- Entry check: every sample of the six candidate invocations passed (a mismatch would have ended the invocation with exit 3).

**Task 3 (409e54b): cost and mapping.** Results below; the mapping table is generated from `SI_STAGES` (stages 19i to 21g, 86 names, 0 missing), with a property table naming the existing cases (no new case or gate row was needed) and the cost statement. PKG-02 set to Complete by hand and verified by grep.

## Cost results (macOS arm64, `Darwin arm64`, load 2.9 to 8.1)

| Check | Measured | Registered | Result |
|---|---|---|---|
| warm normal (min of rounds 2 to 4) | 30.89 s | 36.98 s | pass |
| warm sanitizer | 29.20 s | 45.41 s | pass |
| cold normal (after CMakeLists.txt edit) | 99.99 s (repeat 97.13 s) | 82.17 s | FAIL, over by 17.82 s |
| cold sanitizer | 95.70 s (repeat 96.03 s) | 100.89 s | pass |
| campaign cold | 31.45 s | 450 s | pass |

The normal-lane cold miss is reproduced at a lower load, so it is not a load artefact; the native controls stage dominates (about 73 s against 5.4 s warm), consistent with campaign reruns after the build-file edit (not isolated). Budget and literals unchanged (checked against the pre-registration's first commit); this is a checkpoint for the owner.

## Deviations from Plan

**1. [Plan procedure] First sitting repeated.** The A/A noise rule invalidated sitting 1; sitting 2 is the recorded one, sitting 1 is described in 21-BENCH.md and not judged.

**2. [Judgement] PKG-02 marked Complete with a failed cold budget.** The plan states the mapping plus the existence of the cost section decide completion and a failed budget is stated in the evidence note; the REQUIREMENTS.md row says so. The owner may re-open it when deciding the budget miss.

**3. [Extra control] Two additional self-test controls** (bare-rfi vector, wrong expected count) beyond the plan's single corrupted-word control, to exercise the entry check itself.

## Checkpoint

**Cold budget (b) of the normal lane missed:** 99.99 s measured (97.13 s on a repeat) against 82.17 s. Decision needed from the owner: accept as a stated miss, amend the budget by a dated paragraph written before further data, or investigate the campaign rerun after a build-file edit (a plan 21-08 or later change; no frozen file was edited here).

## Known Stubs

None.

## Threat Flags

None (bench driver reads one more fixture file with a bounded reader; no new endpoint or trust boundary).

## Self-Check: PASSED

e76f8a2, f8e81ae and 409e54b are ancestors of HEAD; the mapping command reports 0 missing names; the five cost check lines equal their computation; both canonical lanes exit 0 with 21u, 21g and 21m landed; `git diff --quiet 2e68a2d -- src include tools/bench_verdict.py` and the frozen-file diff against the admission commit exit 0; CMakeLists.txt is clean.
