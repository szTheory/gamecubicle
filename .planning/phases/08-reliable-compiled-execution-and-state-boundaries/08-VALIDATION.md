---
phase: 08
status: validated
nyquist_compliant: true
wave_0_complete: true
---

# Phase 8 validation contract

Existing targets/harnesses suffice; no Wave0 scaffold, new CTest target, producer
rebuild, toolchain acquisition or dependency is needed. This is a planned contract,
with execution evidence recorded below. Discovery level0: existing native, hand-word,
validator and receipt patterns; settled Phase7 research is reused.

Canonical checkout-root command from config.json:

`python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers`

Task1 targeted check configures/builds existing Release targets and executes
compiled_api/native_api/homebrew_api/allocation_api. Task2 executes the canonical
command. Existing compiled_api10s and compiled_controls20s CTest bounds remain;
record actual durations and investigate attributable failures before bounded retries.
No human UAT is needed for these observable API boundaries.

## Exact native inventory

Preserve existing names and meanings:
`compiled_semantics`, `compiled_call_stack`, `compiled_runtime_input`,
`compiled_lr_vectors`, `compiled_stack_vectors`, `compiled_invalid_forms`,
`compiled_profile_compatibility`, `compiled_initial_reset`.

Add exactly these nine, for seventeen total:

| New case | Required independent proof |
|---|---|
| compiled_branch_edges | Positive/negative BL including signed26-bit displacement limits, oldPC+4 link, unlinked LR preservation, mapped-edge targets and committed branch before next fetch fault; literal PC/LR/retirement expectations. |
| compiled_lr_fetch_sequence | MTLR/MFLR capture including source/destination register choices; all four low-bit LR variants masked by BLR without changing LR; unmapped masked target retires BLR, faults only on subsequent fetch, sticky fetch instruction0. |
| compiled_stwu_boundaries | Source=base stores old source before updating; distinct source/base; signed offsets; first0x80000000/last0x817ffffc mapped word successes;0x7ffffffc/0x81800000, misalignment and modular-EA out-of-map refusals; RA0 invalid form. |
| compiled_fault_atomicity | Nonzero LR/CR/register and changed RAM established before unsupported/memory/fetch failures; earlier successful work remains, failing instruction has zero retirements/effects, all24MiB and exposed fields match; repeat positive call returns same stop/word/PC and zero work, zero-budget semantics checked separately. |
| compiled_partial_reset | Owned exact ELF after partial call/stack work and at mailbox boundary resets to byte-identical full startup RAM and zero GPR/CR/LR/entry PC after caller source destruction; repeated reset and rerun produce literal29 at retirement25. |
| compiled_terminal_reset | Labelled in-memory ELF variants replace idle with unsupported/faulting words; compiled path first produces29, then terminal execution/reset repeats identical startup, result and terminal state; source buffer destroyed and repeated reset checked. |
| compiled_refused_load_state | Partial/terminal compiled-state refusals for malformed/null/oversized/unsupported-format and cross-profile loads preserve full live RAM/registers/LR, sticky progress and original future reset image. |
| compiled_invalid_api_outputs | Invalid machine/output/budget/range calls preserve initialized caller output sentinels and complete machine state at partial/terminal boundaries; all applicable public inspectors, advance and creators covered without invalid buffer dereferences. |
| compiled_instance_isolation | Interleaved separate homebrew machines and synthetic machine retain distinct RAM/LR/PC/CR/register/terminal/reset state; resetting/loading one leaves others unchanged; added five forms still refuse synthetic. |

Tests must use independently literal words/outcomes, not values calculated by the
implementation under test. Capture all32 GPRs/CR/PC and separate LR via inspectors;
compare exposed fields, not unspecified padding. Snapshot every mapped RAM byte,
using one heap24MiB snapshot plus reusable bounded scratch; reuse/free buffers and
machines serially. Compare full startup RAM after reset and assert sticky progress
explicitly; reset is the public proof of hidden owned reset content.

The supported mapped PC window cannot reach true32-bit PC wraparound with the
admitted relative branch forms. Test reachable signed displacements, modular EA
refusals and invalid-target sequencing; do not claim a PC-wrap execution case.
Terminal variants are caller-owned test data, not new admitted compiler products.
Positive exact-fixture evidence remains the unchanged796-byte ELF and literal oracle.

## Controls and freshness

Exactly ten offline controls remain: `offline_identity`, `schema_types`,
`duplicate_keys`, `source_recipe_drift`, `product_missing`, `product_drift`,
`inventory_drift`, `rights_oracle_drift`, `unverified_rebuild`, `report_drift`.
Expand checks inside report_drift; do not add another control name. Remove each
native name independently, reject historical eight-case reports, unknown/duplicate
names, malformed/missing payloads and invalid types/status/check counts. Reordering
an otherwise exact valid report must pass. Native reports require true NDEBUG;
offline reports retain schema1, never a C instrumentation claim.

Keep wrong-result exit42 with exact stderr
`EXPECTED_COMPILED_WRONG_RESULT observed=29 expected=30` and short-budget exit42
with `EXPECTED_COMPILED_SHORT_BUDGET result_missing`, both empty stdout. Existing
missing/stale product/provenance controls must keep their intended markers and
remove prior compiled-proof receipts without changing admission.

Current-source receipts already bind both compiled test files, tool, admitted inputs,
executable and JUnit. Actual isolated package-check controls must additionally
exercise both compiled-test source drifts, stale executable and missing/stale JUnit,
seed old package-proof passes and require removal. Use valid Python/C comments and
valid XML whitespace for drift so syntax/parse failures cannot substitute for the
stale-evidence marker. Missing JUnit must name ctest-results.xml. Preserve original
copied inputs between probes; do not mutate the working checkout.

Final CTest set remains native_api, homebrew_api, allocation_api, harness_controls,
compiled_api, compiled_controls. Both canonical receipts must record17 compiled
cases/10 controls, zero guest producer invocations and actual full execution. Inspect
sanitizer compile/link evidence for all existing targets, including compiled_api.
Normal package proof keeps exactly two consumer builds and existing installed
synthetic/DOL/assembly-ELF positives. Compiled installed proof remains Phase9.

## Requirement and threat evidence

| Requirement | Task | Evidence | Threat Ref |
|---|---|---|---|
| CPU-02 | 1 | branch_edges, lr_fetch_sequence, stwu_boundaries, fault_atomicity | T-08-01 |
| STATE-01 | 1 | partial_reset, terminal_reset, source destruction and complete startup equality | T-08-01 |
| STATE-02 | 1 | refused_load_state, invalid_api_outputs, instance_isolation and sticky/future-reset checks | T-08-01, T-08-02 |
| EVIDENCE-01 | 2 | exact inventories, actual negative controls, fresh normal/sanitized receipts | T-08-03 |

Record actual evidence in summary/verification; validation status now reflects the
executed outcome below. Review all fixture/admission diffs: only compiled tool-script identity
and, if check.py truly changes, its legacy admission identity may change. No
producer replay is required by native tests or validator name maintenance alone.

## Execution outcome

**Status: passed — 2026-11-10.** After the final test-only review fixes, the
configured normal and actual ASan/UBSan canonical gates passed. Both receipts report
17 compiled cases, 10 offline controls, six CTest entries, and zero guest producer
invocations. The normal package proof passed with exactly two consumer builds.

The verifier reran `compiled_api` directly through CTest in both configured builds;
each passed (1/1). The sanitizer compile and link commands for `compiled_api` contain
`-fsanitize=address,undefined` and `-fno-sanitize-recover=all`.

The current normal producer-evidence receipt matches all 38 recorded source hashes
and 17 artifact hashes, including both compiled test sources, the compiled executable,
JUnit report, and exact admitted 796-byte ELF (`0007a716e9a126c116d30835f262d93c4c2f4886f324dfe483d97b4cc40e53a1`).
The admission diff from the pre-phase baseline changes only `tool_script_sha256`;
the legacy sum fixture changes only the current `tools/check.py` source hash. No core,
API, guest source, ELF bytes, recipe, or oracle changed.

The report-drift controls reject each omitted required name, the historical eight-case
report, malformed/duplicate/unknown/failed cases, and accept reordered exact reports.
The canonical package freshness controls exercise stale/missing compiled sources,
executable, and JUnit evidence, checking intended refusal markers and removal of seeded
passes. No human UAT or phase probe is required for these observable contracts.

Validation outcome label normalized to the installed milestone-audit enum `validated`;
all executed evidence, compliant status and successful outcome remain unchanged.
