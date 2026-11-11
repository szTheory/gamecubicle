---
phase: 12-installed-host-output-and-qualification
plan: "01"
subsystem: api
tags: [C17, installed-package, PGM, ASan, UBSan, qualification]

# Dependency graph
requires:
  - phase: 11-state-and-failure-integrity
    provides: [independent surface byte oracle, semantic completion boundary, refusal and freshness controls]
provides:
  - [separate installed --surface route with exact 1080-byte input and bounded guest work]
  - [initial and relocated PGM output proof with a post-generation receipt-bound artifact]
  - [expanded PGM, receipt, stale-evidence and public qualification controls]
affects: [FB-07, FB-08, FB-09, FB-10, future video qualification]

# Actuals (#2632)
actuals:
  tokens: 17401
  tasks: 3
  commits: 3

# Tech tracking
tech-stack:
  added: []
  patterns: [exclusive host-file output after full guest-byte validation, post-generation artifact identity receipt]

key-files:
  created: [.planning/phases/12-installed-host-output-and-qualification/12-01-SUMMARY.md]
  modified:
    - consumer/main.c
    - tools/package_check.py
    - tools/check.py
    - tools/build_surface.py
    - tests/surface_controls.py
    - fixtures/surface/admission.json
    - fixtures/original-sum.json
    - README.md
    - docs/homebrew-profile.md
    - docs/qualification.md

key-decisions:
  - "Keep --surface separate from the legacy and --compiled readers; require exactly 1080 input bytes."
  - "Validate semantic completion and all 6144 raw guest bytes before exclusively creating the fixed direct-Y PGM."
  - "Bind the retained PGM only after both existing consumers pass, outside pre-package producer evidence."
  - "Keep installed proof normal-only; actual sanitizer runs cover the native and control suites without another consumer build."

patterns-established:
  - "Consumer file output follows bounded guest execution, semantic checks and complete independent raw-byte validation."
  - "Generated package artifacts receive strict post-generation identity receipts to avoid circular fingerprints."

requirements-completed: [FB-07, FB-08, FB-09, FB-10]
coverage:
  - id: D1
    description: Installed and relocated consumers execute the exact surface ELF and compare every raw guest byte.
    requirement: FB-07
    verification:
      - kind: integration
        ref: "python3 tools/check.py --build-dir build"
        status: pass
    human_judgment: false
  - id: D2
    description: Both consumers emit complete independently checked PGM files; receipt and refusal controls reject wrong, missing or stale output.
    requirement: FB-08
    verification:
      - kind: integration
        ref: "tools/package_check.py initial/relocated surface proof and post-generation receipt"
        status: pass
      - kind: unit
        ref: "tests/surface_controls.py#surface_pgm_controls and #surface_output_receipt_controls"
        status: pass
    human_judgment: false
  - id: D3
    description: Normal and actual ASan/UBSan lanes enforce current native, control, freshness and package inventories without producer invocation.
    requirement: FB-09
    verification:
      - kind: other
        ref: "configured normal plus actual sanitizer command"
        status: pass
    human_judgment: false
  - id: D4
    description: Public docs state exact usage, provenance, direct-Y limits, local evidence boundaries and later VI/GX prerequisites.
    requirement: FB-10
    verification:
      - kind: other
        ref: "python3 tools/check.py --check-docs plus canonical source-freshness checks"
        status: pass
    human_judgment: false

duration: 34min
completed: 2026-11-11
status: complete
plan_head_before: 757a52fab22d2f0a6a651c883268896599af95e3
plan_head_after: 819977c72cfdb5b847e491b5b89a780a436769e7
commits: 3
---

# Phase 12 Plan 01: Installed host output and qualification Summary

**Installed `--surface` consumers validate all guest bytes before exporting a receipt-bound 3,085-byte direct-Y PGM.**

## Performance

- **Duration:** 34 min
- **Started:** 2026-11-11T01:24:23Z
- **Completed:** 2026-11-11T01:58:02Z
- **Tasks:** 3
- **Files modified:** 10

Saved pre-change receipts recorded 10.455 s normal total / 4.973 s package stage and
10.613 s actual sanitizer total / 0.086 s sanitizer package/refusal stage. The final
normal receipt recorded 21.160 s total, 10.246 s native/control and 9.390 s package;
the final sanitizer receipt recorded 15.472 s total, 14.173 s native/control and
0.016 s package/refusal. These are local single-run timings. The receipts show two
consumer builds, zero producer builds/invocations and no duplicate package build;
they do not isolate the timing change to any one added check.

## Accomplishments

- Added a separate installed `--surface` route with an exact 1080-byte reader, a
  4096-retirement bound, the mailbox/idle completion marker at 1629 retirements,
  complete 6144-byte raw comparison, and exclusive 3085-byte P5 output.
- Reused the existing initial and relocated consumer builds. Both validate the
  complete PGM against literal independent expectations. The normal package receipt
  binds `build/installed-surface.pgm` by fixed relative path, size and SHA-256 only
  after both consumer runs pass.
- Added package refusal controls for exact reader bounds, wrong container and
  same-size palette mutation, output-open errors, existing-destination preservation,
  caller identity, PGM structure/raster, post-generation receipt fields and stale-pass
  cleanup. The expanded surface-control report has 12 exact cases; package evidence
  has 39 exact entries.
- Updated README and public qualification docs with exact fixture provenance,
  direct-Y PGM meaning, current and historical evidence, file-error behavior and
  concrete VI/GX prerequisites. Added missing-section negative controls without a
  new CTest target or dependency.

## Task Commits

1. **Task 1: Export one exact surface through both real installed consumers** —
   `962d451` (`feat(12-01): export installed surface PGM`)
2. **Task 2: Reject wrong inputs, failed output and stale artifact evidence** —
   `c3a6879` (`test(12-01): enforce surface PGM receipt controls`)
3. **Task 3: Publish exact local usage and establish final offline qualification** —
   `819977c` (`docs(12-01): qualify installed surface output`)

## Verification

- `python3 tests/surface_controls.py --build-dir build` — passed with the expanded
  12-case report, including exact PGM/header/raster and receipt-tampering controls.
- `python3 tools/check.py --build-dir build` — passed; all 8 existing CTest targets,
  both installed consumers, all package identities and the retained PGM receipt passed.
- `python3 tools/check.py --build-dir build-sanitizers --sanitizers` — passed; all 8
  existing CTest targets ran with actual ASan/UBSan compile/link/run evidence.
- Final package evidence recorded exactly two consumer builds and zero guest-producer
  invocations. The installed host writer used the normal archive and was not
  sanitizer-qualified.

## Decisions Made

- Keep PGM creation outside the core and map each stored Y0/Y1 code directly; do not
  infer calibrated color, a display, VI scanout or GX rendering.
- Keep the generated PGM out of pre-package producer fingerprints and bind it only in
  the current post-generation package/check receipts.
- Reuse the Phase 10 producer replay and publisher-authentication record as historical
  evidence because the original admitted inputs/product were unchanged; offline gates
  continued to invoke no guest producer.

## Deviations from Plan

None. The exact-size and output behaviors, controls and public documentation stayed
within the plan. A short wrong-container probe was padded to the exact route bound so
the test reaches the ELF loader rather than the preceding size guard.

## Issues Encountered

- The first exact-size probe exposed that the shared reader accepts smaller inputs;
  the new route now requires exactly 1080 bytes without changing the 512-byte or
  1024-byte routes.
- A final documentation-section control initially referenced a nonexistent helper.
  The harness now checks the exact rejection reason directly, and the final normal
  and sanitizer pair passed.

## Known Limitations

The consumer checks `fwrite` and `fclose` and tries to remove its own incomplete file,
but no portable deterministic libc fault seam was added to force those post-open error
branches. Real output-open refusal, existing-file preservation and successful complete
output are checked. Hardware, other hosts, hosted CI, LibFuturo, retail boot and VI/GX
remain unqualified.

## Auth Gates

None.

## User Setup Required

None.

## Next Phase Readiness

Plan execution is complete. Phase-level code, security, coverage and goal-backward
reviews, followed by the v0.4 audit/archive decision, remain with the parent. This
summary does not close Phase 12 or the milestone. No user action is needed; the parent
reviews next.

## Self-Check: PASSED

- Summary exists and records all three task commits.
- All task commit hashes are ancestors of the recorded plan head.
- Plan commit count and before/after heads were measured from the persisted ledger.
- Phase 12 remains open for parent review and closeout.

## Parent review remediation

Security audit verified all authored mitigations; independent code/coverage review
found a canonical early-failure gap: package proof was cleared but the previous
retained PGM could survive before package_check started. Parent first reproduced
that gap with the new isolated regression, then invalidated output alongside the
other proofs at canonical entry. The existing output-receipt control now forces
the first guard to fail, forbids subprocess launch and checks all seeded evidence
is removed, restoring its patched functions in finally. Direct controls and the
complete normal/actualsanitizer pair passed after the correction. Focused code
re-review closed the warning; coverage re-audit is complete. No core, guest,
producer recipe/product, PGM oracle, capability or API changed; only reviewed
legacy checker-source identity was maintained. Goal verification follows.
