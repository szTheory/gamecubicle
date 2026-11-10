---
phase: 07
status: validated
nyquist_compliant: true
wave_0_complete: true
---

# Phase 7 validation contract

Commands assume checkout root. Existing canonical command is grounded in
`.planning/config.json`, `tools/check.py` and prior completed CMake phases:

`python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers`

Wave zero belongs to Task 1: create `tests/compiled_api.c`, generated-byte copy
tool/header and CMake target; first execute the real ELF on the unchanged core
to observe unsupported mflr after three startup retirements, then implement the
five measured forms. No pre-existing compiled test is claimed. Task 1 targeted
gate is the exact CMake/CTest command in the plan. Task 2 adds the controls target
and performs explicit verified rebuilding. Task 3 runs the full canonical command.
All commands are bounded to ordinary local checks; existing native CTest timeout
10s and homebrew/allocation45s remain, compiled_api10s and compiled_controls20s.
Producer subprocess timeout30s; archive/extract/rebuild orchestration60s with
bounded captured output. Canonical process runtimes are measured, not assumed.

## Exact inventories

Final CTest set: `native_api`, `homebrew_api`, `allocation_api`, `harness_controls`,
`compiled_api`, `compiled_controls`. Existing required case sets remain unchanged.

compiled_api uses the existing JSON `ndebug`/`cases` style, always-active checks
and exactly these eight nonempty successful cases:

1. `compiled_semantics`: exact admitted input6→29, retirement25/idle and stable bounded idle.
2. `compiled_call_stack`: nested compiled calls, LR save/restore, both frame/backchain contents and restored SP.
3. `compiled_runtime_input`: caller-owned initial-input17 variant→40, default admitted hash remains distinct.
4. `compiled_lr_vectors`: independently authored bl/mflr/mtlr/blr positive/link/masked-target words.
5. `compiled_stack_vectors`: independent stwu positive/alias/fault validation-before-effects words.
6. `compiled_invalid_forms`: reserved/SPR/AA/Rc/update-RA invalid encodings refuse unchanged.
7. `compiled_profile_compatibility`: all added forms refuse synthetic; capability7 and public ABI intact.
8. `compiled_initial_reset`: initial/reset LR0, owned startup/input restore and inspector invalid-output preservation.

compiled_controls emits `{"schema":1,"cases":[{"name":...,"checks":positive_integer,"status":"passed"},...]}`;
validate its own exact shape/types without making a C NDEBUG claim. Exactly ten:

1. `offline_identity`: admitted bytes/copies/header/source identities pass without producer access.
2. `schema_types`: missing/extra nested fields, booleans-as-integers/nonfinite values refuse.
3. `duplicate_keys`: duplicate JSON keys refuse.
4. `source_recipe_drift`: source/shim/linker/recipe/tool-script drift refuses.
5. `product_missing`: missing checked-in/generated ELF/header refuses and clears prior tool receipt.
6. `product_drift`: changed ELF/copy/header, wrong target/map/entry/zero-fill identity refuses.
7. `inventory_drift`: missing/extra/undefined/runtime/relocation symbols or changed inventories refuse.
8. `rights_oracle_drift`: missing/changed rights and independent-oracle ancestry refuse.
9. `unverified_rebuild`: invalid archive refuses before tool execution; checked-in admission/product remain byte-identical.
10. `report_drift`: duplicate/missing/failed/skipped/zero-check/mistyped native and control report entries refuse.

Native subprocess negatives:

- `compiled_api --wrong-result`: exit42, empty stdout, exact stderr `EXPECTED_COMPILED_WRONG_RESULT observed=29 expected=30`.
- `compiled_api --short-budget`: exit42, empty stdout, exact stderr `EXPECTED_COMPILED_SHORT_BUDGET result_missing`; run24 instructions and require the mailbox still zero.

Canonical receipts must remove old passes before work; actual stale/missing source,
product/header/executable/JUnit and intended report mutations must fail specifically.
Normal proof keeps two consumer builds; sanitizer compile/link inventory includes
compiled_api and retains installation refusal. Guest producer invocations remain0
in both canonical modes. Explicit producer replay is a separate current gate:

`python3 tools/build_compiled.py --build-dir build --rebuild --archive "$GAMECUBICLE_ZIG_ARCHIVE"`

The executor sets GAMECUBICLE_ZIG_ARCHIVE to the authenticated local archive already
identified in the producer research/session. No user setup or acquisition is needed.
Record timing, exact digest match and unchanged admission, not a new approval.

## Requirement evidence

| Requirement | Automated proof |
|---|---|
| PRODUCER-01 | Explicit authenticated clean rebuild byte comparison; invalid-archive refusal; unchanged checked-in admission/product |
| PRODUCER-02 | Offline closed schema/source/recipe/tool/archive/product/symbol/rights/oracle checks and ten named negative controls |
| COMPILED-01 | compiled_semantics + compiled_runtime_input, wrong-result/short-budget controls and canonical normal/sanitized execution |
| COMPILED-02 | compiled_call_stack + exact linked call/return/frames/post-call inventory, step25 mailbox store and ordinary idle |
| CPU-01 | compiled_lr_vectors, compiled_stack_vectors, compiled_invalid_forms, compiled_profile_compatibility and all legacy suites |

## Verification outcome

Verified 2026-11-10. The Phase 7 implementation and its five mapped requirements
passed goal-backward verification. The final normal and ASan/UBSan canonical
receipts each contain the exact six-test CTest inventory, eight compiled semantic
cases and ten compiled offline controls. The normal package proof retains two
consumer builds and the existing synthetic, DOL and assembly-ELF positives; it
does not claim compiled installed execution. The actual legacy-build upgrade is
recorded in `build/upgrade-proof.json`.

The explicit producer rebuild receipt remains `build/compiled-rebuild-proof.json`;
the later canonical/setup fix changed only output generation/enrollment and did
not change the rebuild function, recipe, sources, oracle or ELF. Both canonical
modes invoke no guest producer. See `07-VERIFICATION.md` for per-truth evidence.
No human UAT is required. Phase 8 state/fault/reset hardening and Phase 9 compiled
installed adoption remain unclaimed.

Validation outcome label normalized to the installed milestone-audit enum `validated`;
all executed evidence, compliant status and successful outcome remain unchanged.
