---
phase: "01"
slug: original-guest-through-the-native-api
status: validated
nyquist_compliant: true
wave_0_complete: true
created: "2026-11-09"
---

# Phase 1 Validation Strategy

**Scope:** Nyquist plan for the bounded synthetic integer guest and native C API. Execution evidence is recorded in 01-01-SUMMARY.md; all planned checks now run locally.

## Canonical Check

Use one CMake/CTest Release configuration with strict C17 (`C_STANDARD_REQUIRED`, extensions off), project-owned checks that remain active under `NDEBUG`, and a named required-case inventory. The runner must fail on an empty inventory, a missing required case, any skip, or any failed check. Use CTest's zero-tests error option as an outer guard. A separate negative-control mode deliberately compares the observed mailbox with the wrong value and must produce the expected failure marker and nonzero status; the parent harness passes only when it observes that rejection.

Proposed command, adjust to the selected project target names:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build
ctest --test-dir build --output-on-failure --no-tests=error
```

## Requirement-to-Evidence Map

| ID | Automated check |
|---|---|
| GUEST-01/02 | Profile manifest asserts initial registers, RAM/entry/completion, supported subset; deterministic literal generator output and recorded source/binary digests; rights and independent oracle metadata are present. |
| GUEST-03 | Execute 13-word fixture; check `r3=0`, `r4=r6=15`, `r7=0`, mailbox words `15`, and exactly 28 retired instructions. |
| GUEST-04 | Replace one instruction with an unsupported encoding; require unsupported status, offending PC, and exact preceding retirement count. |
| CORE-01 | Create/reset/destroy; release source bytes immediately after create; reset must reconstruct zeroed mailbox and initial state from owned copy. |
| CORE-02/04 | Zero, max, and over-limit budgets; one-shot vs split advances; compare final registers/RAM and summed retired work. |
| CORE-03 | Snapshot declared registers/RAM before and after inspectors; verify unchanged state. |
| PKG-03 | Release build emits explicit C17; record actual compiler/CMake/host, with unrun platforms labeled unavailable. |
| FIT-01 | Documentation checklist covers ownership, bounded work, controls/ports/rumble, A/V, firmware, disc and media/state identity; no adoption claim. |
| TEST-01 | Canonical runner proves inventory completeness, optimized checks, empty/missing/all-skipped rejection, and wrong-result control. |

SAFE-02/03, TEST-02/03 and installed/relocated consumer requirements belong to later phases; do not claim them from this phase.

## Additional Cases

- Verify BE word byte order and natural alignment; reject misaligned/out-of-window `lwz`/`stw` before the faulting instruction mutates state. Check EA wrap at 32 bits followed by mapped-window validation.
- Exercise supported immediate/sign handling and BC taken/not-taken loop edges. The proposed BO interpretation requires a primary-reference check before implementation; unsupported BO values must fault.
- Ensure completion is detected at `0x10034` without executing/retiring a synthetic opcode. Verify branch skips the decoy `r7=99` write.
- Missing generator output, malformed fixture metadata, guest fault, no progress, and harness failure must each be reported as failure, never pass/skip.

## Wave 0 Requirements

- [x] CMake configuration, always-on C runner and canonical inventory harness.
- [x] Original fixture generator, profile manifest and semantic expectations.

Both infrastructure seams were created in the first executable slice and are now exercised by the canonical check.

## Sampling and Sign-Off

### Executable Task Map

| Plan task | Canonical automated command | Required evidence |
|---|---|---|
| 01-01 Task 1 | `python3 tools/check.py --build-dir build` | Public-API original sum and unsupported-first cases; exact 15/28/PC/decoy results; optimized always-on checks; wrong-result and empty/missing/skipped/duplicate report controls. |
| 01-01 Task 2 | `python3 tools/check.py --build-dir build` | Expanded lifecycle/copy/reset, budget, split-repeatability, inspection, arithmetic/branch and memory/fetch-fault inventory. |
| 01-01 Task 3 | `python3 tools/check.py --build-dir build --check-generation`, then `--check-provenance`, then `--check-docs`, then canonical command | Unchanged reproducible output; tracked independent provenance/digests/rights; required profile/fit/evidence boundaries; complete current named inventory. |

All commands were created in Task 1 and expanded in order, then run successfully. Each PLAN task includes explicit failure signals. The raw planning probe is not silently rewritten; concrete dispositions and residual limits are in docs/synthetic-profile.md.

After each implementation task run the relevant executable checks; after each
wave and before phase verification run the full canonical check. All tasks need
non-watch automated checks and explicit failure signals. No manual-only behavior
is required in this phase. Current evidence covers all scoped requirements; independent goal verification follows.

## Validation Audit

- Gaps found: 0
- Resolved: 0
- Escalated: 0
- Evidence: canonical Release/NDEBUG check passed with all eight required public-API cases, generator/admission checks and failure controls. Documentation truth is separately reviewed by the internal reviewer. No owner-only verification is required.
