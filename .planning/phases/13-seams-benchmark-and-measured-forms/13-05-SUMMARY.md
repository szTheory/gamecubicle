---
phase: 13-seams-benchmark-and-measured-forms
plan: "05"
subsystem: documentation-and-phase-close
tags: [docs, measured-forms, lessons, validation-signoff, canonical-gates, baseline-equivalence]

requires:
  - phase: 13-seams-benchmark-and-measured-forms
    provides: 13-04 forms in src/machine.c, forms_api enrolled in both canonical gates, and the 13-03 gate decision whose single Implement line is the complete list of forms
  - phase: 13-seams-benchmark-and-measured-forms
    provides: 13-01 pre-seam baseline under the gitignored baseline directory (BASE_REV, two canonical reports, public symbols, differential outputs)
provides:
  - docs/homebrew-profile.md names every Implement-line form with its Rc/OE/reserved-bit rules and project policies, the time-base words as refused-and-pinned with the Phase 14 TIME-02 owner and the SC4 exception, synthetic refusal, the forms_api inventory and the measured-subset limit
  - docs/qualification.md Evidence inventory row for forms_api with the same limits
  - .planning/LESSONS.md section "Phase 13 seams, probe and forms lessons" (the four required lessons plus execution observations, no local paths)
  - 13-VALIDATION.md signed off from observed evidence (nyquist_compliant true, wave_0_complete true) with an "Evidence at phase close" table
affects: [14-time-and-mmio, 15-vi-scanout]

# Actuals (#2632): chars/4 over the added lines of the two production commits (docs, LESSONS.md, 13-VALIDATION.md); this SUMMARY and state files excluded
actuals:
  tokens: 5480
  tasks: 2
  commits: 2
plan_head_before: e6adbbdefc82cb98b52a0f19b32a3225a0da09e8
plan_head_after: a828cd0b90ecc6f6a8049ffc24d1f31533a81dca

tech-stack:
  added: []
  patterns:
    - "Phase close re-observes the gates and the seam-equivalence structure at the final commit and separates re-observed evidence from evidence recorded by earlier plan summaries"
    - "Docs are bound into the package freshness digests, so documentation is committed before the phase-close gate run"

key-files:
  created: []
  modified:
    - docs/homebrew-profile.md
    - docs/qualification.md
    - .planning/LESSONS.md
    - .planning/phases/13-seams-benchmark-and-measured-forms/13-VALIDATION.md

key-decisions:
  - "No carry, divide or XER rule is documented as a feature because none of those forms is on the Implement line: the docs say no such form exists, no XER carry state exists and gc_registers keeps its 136-byte layout"
  - "The time-base words are documented as refused-and-pinned on both profiles, with value semantics owned by Phase 14 TIME-02 and the Phase 13 gate decision's explicit exception to success criterion 4 named"
  - "13-VALIDATION.md frontmatter status is set to validated (the project convention recorded in LESSONS) together with nyquist_compliant true and wave_0_complete true, only after every box was backed by observed evidence"
  - "13-BENCHMARK.md is left unchanged; the single post-forms benchmark round taken here is informational and is not added to the dated A/B record"

patterns-established:
  - "Evidence at phase close table: one row per re-observed check with the observed result, followed by an explicit list of evidence recorded earlier and not repeated"

requirements-completed: [FORM-01, SEAM-01]

coverage:
  - id: D1
    description: "Every Implement-line form, its policies, the time-base refusal with its TIME-02 owner and SC4 exception, synthetic refusal, the forms_api inventory and the measured-subset limit are public and pass the docs check; capability values 7 and 1543 and all required headings unchanged"
    requirement: FORM-01
    verification:
      - kind: other
        ref: "python3 -I -c 'import check;check.docs()' with the local-path grep over both docs, forms_api and TIME-02 greps: exit 0"
        status: pass
      - kind: other
        ref: "Implement-line mnemonic check over docs/homebrew-profile.md: all twelve mnemonics (andi., stbx, cmpl, subf, or, lwzux, sync, eieio, dcbf, stb, lhz, sth) present, exit 0"
        status: pass
    human_judgment: false
  - id: D2
    description: "Phase closes green: both canonical gates pass at the final commit and the normalized receipts equal the pre-seam baseline apart from forms_cases and the archive digest; GC_PROFILE_HOMEBREW occurs once and the public header is unchanged"
    requirement: SEAM-01
    verification:
      - kind: integration
        ref: "python3 tools/check.py --build-dir build and --build-dir build-sanitizers --sanitizers: both exit 0, status passed, forms_cases 12, nine CTest tests; run twice (after the docs commit and again at the final commit)"
        status: pass
      - kind: other
        ref: "normalized report equality check against the baseline directory exit 0 in both lanes; grep count of GC_PROFILE_HOMEBREW is 1; git diff of the public header against BASE_REV is empty; public symbols equal (16); differential outputs cmp byte-identical"
        status: pass
    human_judgment: false
  - id: D3
    description: ".planning/LESSONS.md has the Phase 13 section with the four required lessons plus execution observations and no local path; 13-VALIDATION.md is signed off from observed evidence"
    requirement: FORM-01
    verification:
      - kind: other
        ref: "structural verify: section heading, CLOCK_MONOTONIC, XO 371, LibreSSL greps, local-path grep empty, nyquist_compliant true: exit 0"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-11-24
status: complete
---

# Phase 13 Plan 05: Forms documentation, lessons and phase close Summary

**The twelve probed integer forms, their project policies, the time-base refusal with its Phase 14 owner and the measured-subset limit are public and checked by the docs gate, and Phase 13 closes with both canonical gates green, the normalized receipts equal to the pre-seam baseline apart from forms_cases and the archive digest, and 13-VALIDATION.md signed off from observed evidence.**

## Performance

- **Duration:** 6 min (start 2026-11-24T03:44:21Z, last gate run green 2026-11-24T03:49Z)
- **Tasks:** 2 (one tracer, one auto)
- **Commits:** 2 production commits (measured from the plan ledger)
- **Files modified:** 4 (no source, test, tool, build or fixture file)

## Accomplishments

- **FORM-01 documentation (Task 1, tracer):** `docs/homebrew-profile.md` gained the subsection "Probed forms of the draft video guest" under "Measured homebrew integer forms": a table of all twelve forms with primary/extended opcode, behavior and the refused or faulting variants (reserved bits, Rc/OE, crfD and L, RA=0 and RA=RD for `lwzux`, misalignment, unmapped addresses), then the project policies (2-byte halfword alignment, update-register write only after a successful access, exact barrier words, `dcbf` one-byte address validation and no data change), synthetic-profile refusal, the sticky refusal postcondition, the time-base words and the closing limit that this is the measured subset for the probed draft guest, not general PowerPC or Gekko compatibility and not hardware observation. The existing inventory sentence in "Reproduction and automated evidence" names the twelve-case `forms_api` inventory and its wrong-result control; `docs/qualification.md` "Evidence inventory" has a matching row. No `## ` heading changed, no capability text changed (7 and 1543 appear only in the existing sentences and one added "unchanged" statement) and no local path was added.
- **Time base (SC4 exception):** documented as refused-and-pinned on both profiles for `mfspr` XO 339 and `mftb` XO 371 with registers 268 and 269 (the four pinned words), the pinned producer's `mfspr` 339 spelling of the draft's low read (`0x7C0C42A6`, `0x7FCC42A6`), the Phase 14 TIME-02 owner for value semantics and the Phase 13 gate decision's explicit exception to success criterion 4.
- **Phase close (Task 2):** both canonical gates passed twice (after the docs commit and again at the final commit): exit 0, receipt status `passed`, `forms_cases` 12, nine CTest tests; final totals normal 8.9 s and sanitizer 7.8 s (first run 9.3 s and 8.2 s). The normalized receipts equal `build-phase13-baseline/` in both lanes: the only differing top-level keys are `forms_cases`, `timings` and (normal lane) `package.archive_sha256`. `GC_PROFILE_HOMEBREW` occurs once in `src/machine.c`, the public header is unchanged since BASE_REV, the normal archive's 16 public symbols equal the baseline list and the baseline differential outputs are byte-identical (1,012,416 lines, normal and ASan/UBSan).
- **Lessons and validation:** `.planning/LESSONS.md` has "Phase 13 seams, probe and forms lessons": the macOS clock granularity and `CLOCK_MONOTONIC_RAW` rule, the `mfspr` XO 339 versus `mftb` XO 371 encodings, LibreSSL 3.3.6 lacking `pkeyutl -rawin`, the drift-control byte choice (offset 196, not the idle branch at 192 to 195), and eight execution observations (baseline-before-change, differential and mutation value with equivalent mutants, the over-counting plan site list, frozen rule plus disclosed sensitivity, local-server tests for one-shot fetch branches, two-way derivation checks, batched gate enrollment with docs bound into freshness, and observed gate cost). `13-VALIDATION.md` has all thirteen rows green, the Wave 0 and sign-off boxes ticked, `nyquist_compliant: true`, `wave_0_complete: true` and an "Evidence at phase close" table that separates what 13-05 re-observed from what earlier summaries recorded.

## Task Commits

1. **Task 1: Document the forms end to end through the docs check (FORM-01, tracer)** - `963c1bc` (docs). Tracer gate (auto mode): both `<verify>` commands were re-run after the commit and passed; logged `Tracer verified end-to-end - expanding`.
2. **Task 2: Close the phase (FORM-01, SEAM-01)** - `a828cd0` (docs). The gates ran before this commit (after Task 1) and again at it; the commit contains only `.planning/` files that the gates do not bind.

**Plan metadata:** the `docs(13-05)` completion commit follows this file.

## Files Created/Modified

- `docs/homebrew-profile.md` - probed-forms subsection, inventory sentence
- `docs/qualification.md` - forms_api evidence-inventory row
- `.planning/LESSONS.md` - Phase 13 section
- `.planning/phases/13-seams-benchmark-and-measured-forms/13-VALIDATION.md` - frontmatter, status column, Wave 0 and sign-off boxes, evidence table

## Decisions Made

See `key-decisions`. The plan's conditional items did not apply and are stated rather than invented: no divide-refusal policy is documented because no divide form was probed, and no XER[CA] state is described because no carry form is on the Implement line.

## Deviations from Plan

### Auto-fixed Issues

None. No deviation rule was triggered by a defect in code or documents.

### Execution notes (within plan latitude)

1. **Gate cost:** the plan estimated about 34.5 s for the normal lane; measured 8.9 to 9.3 s (normal) and 7.8 to 8.2 s (sanitizer) with a warm build tree on this shared host. Recorded in LESSONS without an inferred cause.
2. **Second gate run:** the plan asks for one phase-close run after the docs commit. A second run at the final commit was added at about 17 s total; it changes nothing and confirms the receipts at the exact final tree.
3. **`status: validated`:** the plan names `nyquist_compliant` and `wave_0_complete`; the frontmatter `status` was also set to `validated`, the project convention recorded in LESSONS, since every box was backed by observed evidence.
4. **First verify miss:** the structural verify first failed because the new lesson wrote "extended opcode 371" instead of the literal `XO 371` the plan greps for. The wording was corrected before the Task 2 commit; the committed state passes.
5. **Pin guard order:** the supplied-root pin guard ran at the start of the session and again before every later write and every commit, but not immediately before the first documentation edit; no write or commit happened from a mismatched root.
6. **Informational benchmark round:** one `bench.py --tree . --rounds 1` run of the working tree with the new forms printed surface 2.225 ns per retired instruction (min) and store_loop 1.906 (min), 9 samples, `CLOCK_MONOTONIC_RAW`. It is not an A/B comparison, is not added to 13-BENCHMARK.md, and makes no speed claim (numbers are comparable only inside one invocation, per the dated record).

## Issues Encountered

None blocking.

## Limits and Unknowns

- All evidence is local on one macOS arm64 host. No hosted CI run exists and no physical hardware was observed; the docs say so.
- The forms' semantics are derived from the PowerPC instruction-set pseudo-code and MPC750 field layouts and checked by test and by the separate reference script; their halfword alignment, update-form and `dcbf` rules are project policies, not hardware facts.
- `tools/probe_vi.py --rebuild` (producer replay) and the mutation probes, A/B benchmark and network acquisition of earlier plans were not repeated in 13-05; `13-VALIDATION.md` lists them as recorded by the earlier summaries.
- The gate outcome is within-cut with zero margin on the total bound (see the gate decision); this plan does not change that, and Phase 15 must re-probe if the guest source changes.

## Known Stubs

None. The word "placeholder" in `docs/homebrew-profile.md` describes the draft guest's video register indices, which the gate decision labels as probe input; it is not an unwired data path in a file of this plan.

## Threat Flags

None. Documentation, lessons and validation text only; no new endpoint, auth path, file-access pattern or trust-boundary schema. T-13-21 mitigation held: the local-path grep passes over both docs files, LESSONS.md and 13-VALIDATION.md.

## User Setup Required

None.

## Next Phase Readiness

- Phase 13 requirements SEAM-01, SEAM-02, SEAM-03, FORM-01 and FORM-02 have their evidence recorded; the orchestrator runs phase verification next.
- Phase 14 TIME-02 must accept `mfspr` XO 339 and `mftb` XO 371 for registers 268 and 269 and replace the four refusal pins on purpose; `gc_query_profile` needs a per-profile name table; window decode lands in the `mem_*_slow` paths and the `mem_probe` seam (which `dcbf` already uses).
- `build-phase13-baseline/` is gitignored evidence that phase verification may still compare against; keep it until the phase is verified.

## Self-Check: PASSED

- Modified files exist: `docs/homebrew-profile.md`, `docs/qualification.md`, `.planning/LESSONS.md`, `13-VALIDATION.md`.
- Commits reachable from HEAD: `963c1bc`, `a828cd0`.
- Final-commit gate chain (both canonical gates, status check, normalized baseline comparison): exit 0.
- No source, test, tool, build or fixture file changed in this plan (`git diff` of those paths against the plan base is empty).
