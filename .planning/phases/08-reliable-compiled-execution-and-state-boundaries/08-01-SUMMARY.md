---
phase: 08-reliable-compiled-execution-and-state-boundaries
plan: "01"
subsystem: verification
tags: [powerpc, state, fault-atomicity]
requires: [phase-7-compiled-c-native]
provides: [complete-compiled-state-boundaries, expanded-independent-architecture-evidence]
affects: [phase-9-installed-compiled]
key-files:
  created: []
  modified: [tests/compiled_api.c, tools/build_compiled.py, fixtures/compiled/admission.json, tests/compiled_controls.py, tools/check.py, fixtures/original-sum.json, docs/qualification.md]
requirements_completed: [CPU-02, STATE-01, STATE-02, EVIDENCE-01]
metrics:
  tasks_completed: 2
  dependencies_added: 0
---
# Phase 8 outcome

Seventeen exact native cases now establish the compiled route's complete live and
future-reset state, independent architectural boundaries and profile/instance isolation.
No core/header change was needed: new tests passed against the existing five forms.
The real compiler ELF, all guest sources, recipe, oracle, rights and producer metadata
remain byte-identical; only the reviewed validator script identity changed in admission.

## Commits and behavior

| Task | Commit | Result |
|---|---|---|
| 1 | cd9e492 | Nine new native boundary cases with full mapped RAM/GPR/CR/PC/LR comparisons |
| 2 | See local history: test(checks) | Exact expanded report rejection and actual stale test/executable/JUnit package controls |

Native vectors cover signed branch limits and oldPC+4 link capture, unlinked LR
preservation, all return-target low-bit masks and separately committed branch before
fetch fault. STWU covers first/last mapped words, source/base alias and distinct
source, alignment/range/modular EA faults and invalidRA. Nonzero LR/CR/registers and
changed RAM precede fault/refusal comparisons; sticky reports and zero-budget behavior
are separate assertions. True32-bit PC wraparound is unreachable in this profile and
is not claimed.

Owned-source destruction, partial and terminal variants, repeated reset, invalid API
output sentinels, refused replacement and interleaved homebrew/synthetic instances all
have complete mapped RAM and exposed field comparisons. Terminal variants change only
a caller-owned idle word and do not change the admitted compiler product or oracle.

## Fresh executed evidence

Targeted CMake/native checks passed after Task1. The configured normal plus actual
ASan/UBSan canonical command passed after the final production edit, requiring all six
CTest entries, seventeen compiled native cases, ten offline-control cases and every old
inventory. Each required name omitted individually, the old eight-case report, malformed
payloads and false status/check types are rejected; valid reordered inventories pass.
Actual copied-tree package checks refuse both changed compiled test sources, stale
compiled executable/JUnit and missing JUnit, with intended diagnostics and old receipt
removal. Normal installed positives remain synthetic/DOL/original-ELF with exactly two
consumer builds; compiled installed positives are Phase9.

A direct pre/post admission comparison confirmed every field except tool_script_sha256
is unchanged. Legacy original-sum maintenance changed only the current check.py source
identity, preserving all old bytes, oracle, expected values and rights. No compiler,
network download, extra CTest target or runtime dependency was introduced.

## Measured local critical path

- build: total 17.832s; native/controls 8.971s; package 7.156s.
- build-sanitizers: total 18.649s; native/controls 16.160s; package 0.023s.

Both modes used zero guest producer invocations; normal package proof used two
consumer builds and zero helper producer builds. Mutation controls are recurring
host-process work; times vary with local load and are not a hosted CI/guest benchmark.
No speculative cache, concurrency, matrix or dependency was added. No producer replay
is required for native tests/validator-name maintenance with unchanged guest/recipe.

## Deviations and limits

No production defect or scope change was found. The reserved supply-chain row's
no-install mitigation is recorded as mitigation, not acceptance of an unreviewed risk.
All guarantees are for the declared flat profile and accepted instruction subset;
no general ABI/runtime/hardware/devices/boot/publication claim is made. Independent
code/security/goal reviews follow. No human UAT is needed for these observable states.

## Self-Check: PASSED

Targeted and full canonical normal/sanitizer gates passed, exact input preservation
was checked, and both production commits are present. Review verdicts remain separate.

## Focused review fixes

Independent review found two evidence gaps: a hidden partial terminal-state change
could survive snapshot checks but disappear on reset, and synthetic cross-profile
replacement was checked only at startup. Partial compiled refusals now resume the
remaining11 instructions to literal29 before reset; invalid-API tests also compare
retained startup and rerun. A synthetic hand-word program now refuses cross-profile
loads after partial/terminal execution, proves continuation/sticky state, then proves
future reset and literal result2. The exact seventeen-case inventory is unchanged.
Targeted native and complete canonical normal/actualASan gates passed after this
last test-only fix. No core, guest, tool, recipe, oracle or admission changed.
