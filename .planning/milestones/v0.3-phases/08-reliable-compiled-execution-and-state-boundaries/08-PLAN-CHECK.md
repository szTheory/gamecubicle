# Phase 8 Plan Check

## TERMINAL VERIFICATION PASSED

**Phase:** Reliable compiled execution and state boundaries  
**Plans checked:** 08-01 (1)  
**Result:** No blocking, warning, or advisory findings.

### Goal and requirement coverage

The roadmap goal is to make the compiled route's architectural state, whole-instruction fault behavior, reset, and refusal guarantees independently observable. The plan covers all four phase requirements in its `requirements` frontmatter and tasks:

| Requirement | Coverage |
|---|---|
| CPU-02 | Task 1: literal branch/LR/STWU vectors, retirement and fault atomicity |
| STATE-01 | Task 1: partial/terminal reset, destroyed caller bytes, repeated semantic result |
| STATE-02 | Task 1: refusal/output preservation, sticky state, future reset and instance/profile isolation |
| EVIDENCE-01 | Tasks 1–2: exact inventories, negative controls and current normal/sanitizer evidence |

### Plan checks

- `verify.plan-structure` reports valid structure: both tasks have files, actions, verification and measurable done conditions. Task prose names concrete boundaries and expected evidence.
- The single plan is Wave 1 with no cross-plan dependencies. There are no same-wave plan pairs or cross-plan data contracts to check.
- Its key links are implemented in task actions: native case names flow into the exact report validator, and source/artifact/JUnit freshness is exercised through the package checker.
- Scope is 2 cohesive tasks and 8 distinct modified files, within the documented thresholds. The 30,000-token estimate is 30% of the 100,000-token budget; confidence is low because there are no calibration samples.
- D-01 through D-05 are honored. The plan retains the five measured forms, profile, native API, exact positive fixture and oracle; permits only test-proven narrow fixes; and leaves installed compiled-positive proof to Phase 9. Deferred broader CPU/ABI/runtime/device/boot work is excluded.
- Boundary coverage explicitly includes complete 24 MiB RAM and exposed-register snapshots, output sentinels, sticky stop/progress, source destruction, future-reset image, and distinct machine/profile isolation. The unreachable true 32-bit PC-wrap case is explicitly not claimed.
- The inventory grows from the existing 8 to exactly 17 native cases and retains 10 offline controls. The canonical receipts must retain six CTest entries, zero guest producer invocations, and the existing two normal package-consumer builds. Missing/stale source, executable and JUnit controls are planned against the actual package checker with prior-pass removal.
- Exact 796-byte ELF, guest sources, recipe and oracle remain unchanged; admission maintenance is limited to the reviewed tool-script hash. No new ISA, profile, ABI, runtime dependency, toolchain acquisition, or producer replay is planned.
- The two automated commands are repo-root-relative and match the configured canonical command in `.planning/config.json` and `08-VALIDATION.md`. Normal and actual ASan/UBSan execution are both covered. No build or test command was run during this static plan review.
- AGENTS.md constraints are respected. Architectural responsibility map, PATTERNS.md, and open research questions are absent, so those checks are not applicable.

No plan revision is required; execution may proceed.
