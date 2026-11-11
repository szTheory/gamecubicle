## ISSUES FOUND

**Phase:** 10 — Compiled surface tracer  
**Plans checked:** 2  
**Issues:** 0 blockers, 1 warning, 0 info

### Warnings

**1. [scope_sanity] Plan size stays within the recommended file scope.**
- Plan: 10-01
- Evidence: Plan 10-01 lists 14 modified files. This is below the 15-file blocker threshold, but above the 10-file warning threshold. Plan 10-02 lists 7 files. The revised estimates total 37,000 tokens (25,000 and 12,000), below the 100,000-token budget; both are low-confidence estimates with no calibration samples.
- Example fix (non-binding): Consider whether the fixture/admission and core/native work can be separated into smaller dependency-ordered slices without adding more handoff cost. No requirement coverage or phase-goal blocker remains.

### Review summary

- The prior 18-file blocker is resolved: 10-01 is now 14 files and 10-02 is 7. The 14-file plan remains a scope warning under the stated 10/15 thresholds.
- The prior cross-phase duplication warning is resolved. Plan 10-01 now keeps one useful smoke vector per measured form, a representative unsupported-record/SPR refusal, and its zero/partial/alternate native proofs. It keeps the wrong-pixel and short-budget controls required for early feedback. Plan 10-02 limits admission/report/enrollment controls to six representative cases. Both plans explicitly leave exhaustive instruction, state, guest-failure and mutation campaigns to Phase 11.
- Requirement coverage: FB-01, FB-02, and FB-03 are claimed and traced to the native work in 10-01 and the canonical/package/replay evidence in 10-02.
- Goal evidence: The revised plan retains the measured product/map and five exact instruction forms, additive CTR inspection, independently derived 1,629-retirement bound, full-byte baseline/alternate expectations, initial zero and partial-progress checks, and separate rights/offline/replay handling.
- Structure and wiring: Both plans pass `verify.plan-structure`. Plan 10-02 depends on plan 10-01 in the next wave; their shared validator, admission and CMake files are therefore ordered. The native test, controls, CTest/JUnit reports, canonical/package checks and explicit replay are wired.
- Context and project constraints: The selected raw-memory boundary and deferred hardware/device scope are respected. Normal and real sanitizer regressions, current fingerprints, mandatory inventories and the existing two consumer builds remain required. No relevant requirement, locked decision, artifact connection or dependency blocker was found.

### Recommendation

No blocker remains. The two original findings have been addressed; one scope warning remains for the 14-file 10-01 plan. Reconsider another split only if it reduces work without adding more coordination or weakening the end-to-end proof.

### Structured Issues

```yaml
issues:
  - plan: "10-01"
    dimension: "scope_sanity"
    severity: "warning"
    required_property: "A plan stays within the recommended per-plan file scope."
    description: "Plan 10-01 lists 14 modified files, exceeding the 10-file warning threshold but remaining below the 15-file blocker threshold. Plan 10-02 lists 7 files. The revised estimates total 37,000 tokens against a 100,000-token budget; confidence is low because there are no calibration samples."
    fix_hint: "Consider a further dependency-ordered split only if it reduces work without adding handoff cost or weakening the end-to-end proof."
```
