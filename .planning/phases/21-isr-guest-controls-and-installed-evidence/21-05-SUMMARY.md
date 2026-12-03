---
phase: 21-isr-guest-controls-and-installed-evidence
plan: "05"
subsystem: package-proof-and-admission
tags: [package-check, irq-route, stage-marker, 21g, counter-controls, starved-isr-copy, receipt-irq-output]
requires:
  - phase: 21-isr-guest-controls-and-installed-evidence
    provides: plan 21-04 --irq consumer route, irq_guest_api floors, guarded CMake block; plan 21-03.1 revised guest and build_irq.py
provides:
  - "tools/package_check.py: irq runs in the initial and relocated installed builds, twelve contract names, irq.elf in the fixture inventory, irq_output receipt key, per-counter controls, byte-patched starved-ISR copy run"
  - "fixtures/irq/admission.json (stage 21g marker) with pin line 21g and the final CMake block"
affects: [21-06, 21-07, 21-08]
status: complete
commits: 3
plan_head_before: 9145c395dccdefebdcc30a301bb9781b6418006c
plan_head_after: c26b7e11c73c75c85d5d481245aea33656b84462
actuals:
  tokens: 70000
  tasks: 3
  commits: 3
tech-stack:
  added: []
  patterns: ["pure module-level helpers extractable by ast for verifiers (irq_parse_line, irq_counter_controls)", "installed-evidence names noted only when asserted in both builds (irq_proven)"]
key-files:
  created:
    - fixtures/irq/admission.json
  modified:
    - tools/package_check.py
    - tools/build_irq.py
    - tests/surface_controls.py
    - CMakeLists.txt
    - fixtures/si-stages.txt
    - .planning/REQUIREMENTS.md
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-EVIDENCE.md
key-decisions:
  - "The starved-ISR control patches the immediate of the display-interrupt acknowledgement constant (li r12,0x1001 to 0x9001) in a temporary copy; the offset is found by parsing the executable ELF segment and requiring exactly one match of the two-instruction pair."
  - "irq_counter_controls is both the comparator and the control runner: it compares every field (oracle values, v0.6 literals, cross-run reference) and then changes each of 18 fields alone, requiring a rejection that names the field."
requirements-completed: [GUEST-01, PKG-01, API-01]
---

# Phase 21 Plan 05: package irq runs, the 21g marker and installed evidence

The installed package flow replays the v0.6 tape on the revised ISR guest in both installed builds with exact controls, the marker landed last with its pin and CMake block, both canonical lanes are green, and API-01, GUEST-01 and PKG-01 are Complete.

## What was built

**Task 1 (ca4c74b): package_check irq runs.** `tools/package_check.py` gains an irq branch inert until the landed stage requires it. Per build it runs nominal, fine, mixed (identical digests), the wrong split, a one-byte palette flip of a temporary copy and the starved-ISR patched copy, each with its exact literal line. The initial build also runs the argument, open, load, size and reader-bound controls and the fixture-identity mutation. The twelve contract names are noted only when asserted in both builds; `irq_output` is copied into the receipt. The pure helpers `irq_parse_line` and `irq_counter_controls` are extractable by the ast module (standard library only): 18 single-field controls per pass line. The frozen validator was shown to accept the twelve names and to reject a changed `irq_output` (recorded in 21-EVIDENCE.md).

**Task 2 (56911f1): the marker.** `build_irq.py --admit` from the cached pinned archive wrote `fixtures/irq/admission.json` last (product be23c324..., 3728 bytes, equal to `fixtures/irq/fixture.elf`, gate block compiles_used 2); pin line 21g after 21u; CMake block comment updated (TIMEOUT 40 was already set from the 9.83 s sanitizer maximum); offline `--check`, `--prepare`, `--self-test` (60 cases) pass with zero producer invocations.

**Task 3 (c26b7e1): traceability.** API-01, GUEST-01 and PKG-01 Complete (checkboxes and table) on the receipt; GUEST-02, PKG-02 and PKG-03 unchanged (Pending). REQUIREMENTS.md was edited by hand and verified by grep.

## Results

- Receipt: `irq_output` {fields 19, bytes 5836800, fnv1a64 015c5382976e4725, rumble_fnv1a64 1c7eb80bd0d93265} equals `pad_output`; evidence holds the twelve irq names; `consumer_builds` 2; 77 evidence names in all.
- Inventory: `irq_guest_api` 6 floors; stage 21g landed.
- Lanes (macOS arm64, final after all edits): normal 70.1 s exit 0, sanitizer 68.6 s exit 0; earlier cold normal 72.0 s, cold sanitizer 72.6 s, warm normal 30.2 s. irq_guest_api passes under ASan/UBSan in 4.75 s.
- Legacy capability cases int_profile_caps and int_legacy_sums pass; src and include untouched since 2e68a2d; tools/check.py and fixtures/original-sum.json unchanged since the admission commit.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] tests/surface_controls.py synthetic receipt lacked irq_output**
- **Found during:** Task 2, first normal lane after the marker and pin.
- **Issue:** `surface_controls` builds a synthetic package receipt and carried only `pad_output`; once 21g is landed the frozen validator requires `irq_output`, so the ctest failed with "required package proof or build inventory missing".
- **Fix:** add `irq_output = check.irq_output_expected()` when the key is required (same shape as the 18-07 `pad_output` precedent).
- **Files modified:** tests/surface_controls.py. **Commit:** 56911f1.

**2. [Rule 1 - Bug] build_irq.py ignored --fixture-dir in the offline modes**
- **Found during:** Task 2 acceptance control (tampered scratch copy accepted).
- **Issue:** `main()` called `offline(build, mode)` without the fixture directory, so `--check` on a tampered copy passed.
- **Fix:** pass `args.fixture_dir.resolve()`; the tampered copy now ends `IRQ_PROOF_FAIL: irq product digest`; self-test still 60 cases.
- **Files modified:** tools/build_irq.py. **Commit:** 56911f1.

**Note:** tests/surface_controls.py and tools/build_irq.py are not in the plan's files_modified; both edits are small and were necessary for green lanes and the planned tamper control. A stale pre-21g `build/package-proof.json` was also removed once by hand (the lane deletes it itself at start); it is untracked build output.

## Known Stubs

None.

## Threat Flags

None. T-21-09 (starved copy bounded and exact in both builds), T-21-10 (tampered product refused, admission written last) and T-21-11 (completion bound to the receipt names) are mitigated.

## Self-Check: PASSED

fixtures/irq/admission.json, tools/package_check.py, 21-EVIDENCE.md present; commits ca4c74b, 56911f1, c26b7e1 exist; both lanes exit 0 after the last source edit.
