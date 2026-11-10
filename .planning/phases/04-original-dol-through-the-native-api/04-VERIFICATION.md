---
phase: 04-original-dol-through-the-native-api
verified: 2026-11-10T15:37:02Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .planning/phases/04-original-dol-through-the-native-api/04-01-PLAN.md
  - .planning/phases/04-original-dol-through-the-native-api/04-01-SUMMARY.md
  - .planning/phases/04-original-dol-through-the-native-api/04-CONTEXT.md
  - .planning/phases/04-original-dol-through-the-native-api/04-DISCUSSION-LOG.md
  - .planning/phases/04-original-dol-through-the-native-api/04-EDGE-PROBE.json
  - .planning/phases/04-original-dol-through-the-native-api/04-PATTERNS.md
  - .planning/phases/04-original-dol-through-the-native-api/04-RESEARCH.md
  - .planning/phases/04-original-dol-through-the-native-api/04-REVIEW-DISPOSITION.md
  - .planning/phases/04-original-dol-through-the-native-api/04-REVIEW.md
  - .planning/phases/04-original-dol-through-the-native-api/04-SECURITY.md
  - .planning/phases/04-original-dol-through-the-native-api/04-VALIDATION.md
  - .planning/phases/04-original-dol-through-the-native-api/COVERAGE.md
  - CMakeLists.txt
  - docs/homebrew-profile.md
  - fixtures/original-dol-golden.json
  - fixtures/original-dol.json
  - fixtures/original-dol.s
  - fixtures/original-sum.json
  - include/gamecubicle/gamecubicle.h
  - src/dol.c
  - src/load_plan.h
  - src/machine.c
  - tests/homebrew_api.c
  - tools/build_dol.py
  - tools/check.py
  - tools/package_check.py
covered_digest: "v4:sha256:8889f09ec19000c1ac5937d598a070b15bc1f0f85f6d641f0ca7c7149b592389"
behavior_unverified: 0
overrides_applied: 0
decision_coverage:
  honored: 8
  total: 8
  not_honored: []
must_haves:
  truths:
    - "An embedder explicitly selects and inspects `homebrew-flat-mem1-1`, observes its project-defined 24 MiB address window, zero GPR/CR state and validated entry, and cannot mistake its identity or capabilities for retail boot."
    - "A developer builds an original mnemonic-source DOL with the existing Python standard library; a caller loads its declared text/data and zeroed BSS, advances it under a fixed instruction budget, and observes an independently authored mailbox/register result with the decoy skipped and ordinary budget exhaustion in its idle loop."
    - "A caller receives refusal for truncated/out-of-bounds DOL input, conflicting text/data/BSS destinations and an entry outside a complete file-backed text instruction, without a replacement being admitted."
    - "Existing synthetic consumers retain their constructors, raw-load behavior, capability values, 4 KiB window and synthetic completion; additive homebrew calls and appended values describe only operations actually supported at this phase."
    - "Both canonical lanes require visible executed DOL evidence while preserving legacy native, harness and installed synthetic checks."
---

# Phase 4: Original DOL through the native API — Verification Report

**Phase Goal:** An embedder can execute an original source-built DOL through the public homebrew route and inspect an independently predicted guest result while existing synthetic callers retain their behavior.
**Verified:** 2026-11-10T15:37:02Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | An embedder explicitly selects and inspects `homebrew-flat-mem1-1`, including its project-defined 24 MiB window, zero GPR/CR state and validated entry, without a retail-boot implication. | VERIFIED | `include/gamecubicle/gamecubicle.h` declares the additive profile/API; `profile_contract` and `dol_semantics` assert the literal profile name, 24 MiB range, zero registers, entry, exact homebrew capabilities 519 and refusal of boot capability. The selected assertions ran in both canonical lanes. |
| 2 | A source-built DOL loads its declared text/data and zeroed BSS, reaches an independent mailbox/register result, skips the decoy and remains bounded in its idle loop. | VERIFIED | `fixtures/original-dol.s`, literal `fixtures/original-dol-golden.json`, and independent assertions in `dol_semantics` agree on 21/21, registers, CR and 32 steps to idle. The test inspects loaded words/data/BSS, reaches the idle PC at 32 instructions, and then retires another 4096 instructions with ordinary budget exhaustion. |
| 3 | Truncated, excessive, out-of-range, overlapping and invalid-entry DOL replacements are refused without changing admitted state or future reset content. | VERIFIED | `dol_file_bounds`, `dol_guest_ranges`, `dol_overlaps`, `dol_entry`, `dol_empty_slots`, `dol_refusal_state` and `dol_copy_reset` ran with nonzero active checks. Refusal comparisons cover all 24 MiB RAM plus registers/profile/PC, sticky fault outcomes, constructor sentinels and reset/re-execution. Allocation-failure injection remains phase 5 scope. |
| 4 | Existing synthetic construction, raw load, exact capability values/window and completion behavior remain intact; homebrew operations are additive and scoped. | VERIFIED | The legacy 12-case `native_api` inventory passed; its original result/completion and raw-load transaction checks remain active. `profile_contract` checks old status values, synthetic capability value 7, and cross-profile refusals. The normal lane's independent installed/relocated synthetic consumers passed with two consumer builds and zero producer rebuilds. |
| 5 | Both canonical lanes require visible DOL evidence and preserve the legacy regression gates; the normal lane retains installed synthetic package proof. | VERIFIED | Fresh normal and ASan/UBSan canonical runs each required exact 12-case native, 10-case homebrew and 10-control host inventories. Normal package proof passed initial and relocated synthetic consumers; the sanitizer lane ran the same native/host inventories and specifically refused development-artifact installation, as scoped by the plan. Wrong-result and short-budget controls returned their expected failure markers. |

**Score:** 5/5 truths verified (0 present, behavior-unverified)

### Required Artifacts

Plan artifact query: 8/8 present and substantive. Wiring was also traced directly; the generic key-link query misses several C/include/CMake relationships because it searches literal target paths.

| Artifact | Expected | Status | Details |
|---|---|---|---|
| `include/gamecubicle/gamecubicle.h` | Additive homebrew API/profile declarations | VERIFIED | Declarations are used by `machine.c`, the native tests and the package consumer. Legacy declarations/status values precede appended values unchanged. |
| `src/dol.c` | Bounded bytewise DOL parser | VERIFIED | Parser normalizes fixed 18-slot input into `gc_load_plan`; compiled into `gamecubicle` by CMake and called from both homebrew construction/replacement paths. |
| `src/load_plan.h` | Checked descriptor and owned-reset contract | VERIFIED | Included by parser and machine implementation; checked ranges/overlap/entry helpers are exercised by the public DOL cases. |
| `fixtures/original-dol.s` | Original mnemonic program | VERIFIED | `tools/build_dol.py` reads and assembles it into build-tree DOL/header products. |
| `fixtures/original-dol-golden.json` | Independent literal words/layout/oracle | VERIFIED | Builder validates emitted words/layout against this file; runtime expectations are separately literal in `homebrew_api.c`. |
| `tools/build_dol.py` | Restricted standard-library builder/checker | VERIFIED | CMake generation and canonical checks invoke it; read-only admission validation and wrong-word/layout/provenance controls ran. |
| `tests/homebrew_api.c` | Public positive/refusal/profile evidence | VERIFIED | Linked as `homebrew_api`, listed as a required CTest entry, and its exact ten-case report is validated in both lanes. |
| `docs/homebrew-profile.md` | Contract, reproduction, edges and limits | VERIFIED | Substantive scope/API/parser/oracle/reproduction/edge/qualification sections; canonical documentation checks require its section inventory. |

### Key Link Verification

| From | To | Via | Status | Details |
|---|---|---|---|---|
| `tools/build_dol.py` | `fixtures/original-dol.s` | Reads source and assembles its restricted grammar | WIRED | `SOURCE` points to the fixture; canonical generation and source/product admission checks passed. |
| `src/machine.c` | `src/dol.c` | `prepare_homebrew` calls `gc_parse_dol`; CMake links both files into the library | WIRED | Parser function call/declaration and `add_library(gamecubicle STATIC src/machine.c src/dol.c)` verified; both public load paths use preparation before commit. |
| `src/machine.c` | `src/load_plan.h` | Profile-aware mapping, reset plan and synthetic-only completion | WIRED | Header is included; reset applies owned payload into instance RAM; completion checks are gated on the synthetic profile. |
| `tests/homebrew_api.c` | `include/gamecubicle/gamecubicle.h` | Public calls load, advance, inspect and query profile | WIRED | Header is included and its API calls are exercised in the linked CTest executable. |
| `tools/check.py` | `tools/package_check.py` | Normal canonical path calls standalone package proof over fresh reports/artifacts | WIRED | `canonical()` writes producer evidence, calls the package helper, validates its receipt and records two consumer builds/zero producer rebuilds. |

### Data-Flow Trace (Level 4)

| Artifact | Data variable | Source | Produces real data | Status |
|---|---|---|---|---|
| DOL source to guest result | Generated DOL bytes → `gc_load_plan.payload` → instance RAM → `gc_read_memory` | Mnemonic source is encoded by the builder; the parser checks offsets/ranges, machine copies accepted file-backed bytes, reset zeroes RAM then reapplies the owned plan, and the interpreter executes guest loads/stores. | Yes; observed text/data, zero BSS, and mailbox bytes `[21, 21]` against independent constants. | FLOWING |
| Profile/startup state | Machine profile/entry/registers → profile/register inspectors | Constructor sets profile and mapped range; reset establishes zeroed GPR/CR and DOL entry PC. | Yes; literal profile identity/range and all 32 registers are checked. | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|---|---|---|---|
| Normal DOL, legacy and package evidence | `python3 tools/check.py --build-dir build` | Exit 0; CTest 3/3; 12 legacy cases, 10 DOL cases, 10 host controls; installed/relocated synthetic proof passed with 2 consumer builds and 0 producer rebuilds. | PASS |
| Actual sanitizer execution | `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | Exit 0; ASan/UBSan compile/link checks and CTest 3/3 passed; 12 legacy, 10 DOL and 10 host controls; sanitizer installation refused as development-only. | PASS |
| Isolated DOL behavior test | `ctest --test-dir build --output-on-failure --no-tests=error -R '^homebrew_api$'` | Exit 0; one named CTest target passed. Its canonical report lists all ten named cases, each passed with positive checks. | PASS |

Canonical receipts recorded local totals of 3.456s normal and 1.634s ASan/UBSan. Normal package proof was the dominant normal stage (2.660s); each canonical invocation recorded one producer build. These are local timing observations, not hosted-CI results or emulator performance.

### Probe Execution

Not applicable: the phase declares no `probe-*.sh` verification command. `04-EDGE-PROBE.json` is retained as the raw planning probe input; its dispositions are documented without changing either unclassified profile row.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|---|---|---|---|---|
| PROFILE-01 | 04-01 | Select/inspect project flat profile, window, startup registers and validated entry without retail implication | SATISFIED | Public API and `profile_contract`/`dol_semantics` checks passed in both canonical runs. |
| PROFILE-02 | 04-01 | Preserve synthetic API, values, window and completion while adding scoped homebrew calls | SATISFIED | Legacy 12-case inventory, exact capability/status assertions, cross-profile refusal and installed/relocated synthetic consumer proof passed. |
| DOL-01 | 04-01 | Load DOL text/data, zero BSS and declared entry through public API | SATISFIED | Public end-to-end DOL test observed exact loaded words/data/BSS and independent bounded guest result. |
| DOL-02 | 04-01 | Refuse truncated/out-of-range/overlapping sections and invalid entry | SATISFIED | Boundary, overlap, entry and complete-state refusal cases passed in both normal and instrumented lanes. |

All four requirements assigned to phase 4 are in the plan and have fresh executed evidence. No additional requirement is mapped to phase 4 without a plan assignment.

### Decision Coverage

The decision-coverage gate found all 8 trackable phase-context decisions honored by shipped artifacts; `not_honored` is empty. The two raw unclassified PROFILE rows remain flagged assumptions in `04-EDGE-PROBE.json` and `COVERAGE.md`; no hardware classification or probe resolution is claimed.

### Test Quality Audit

| Test File | Linked Requirements | Active Cases | Disabled | Circular | Assertion Level | Verdict |
|---|---|---:|---:|---:|---|---|
| `tests/homebrew_api.c` | PROFILE-01, PROFILE-02, DOL-01, DOL-02 | 10 | 0 | 0 | Value and multi-step behavioral | PASS |
| `tests/native_api.c` | PROFILE-02 | 12 | 0 | 0 | Value and multi-step behavioral | PASS |
| `consumer/main.c` | PROFILE-02 installed synthetic regression | One installed consumer flow per package location | 0 | 0 | Behavioral output plus archive/header identity | PASS |

Expected DOL words/layout are literal and separately maintained; mailbox value 21 is independently derived as `6+5+4+3+2+1`. The builder does not run the emulator or generate the runtime oracle. No disabled requirement tests, circular expected-value generation, or insufficient assertions were found.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|---|---:|---|---|---|
| `tools/check.py` | 324–328 | Producer receipts use Unix archive/executable filenames; package proof selects Unix Makefiles | WARNING | This existing host-layout limit is explicitly scoped in `docs/qualification.md` to the tested Unix layout. The current Darwin canonical lanes passed; Windows and other layouts remain unqualified. It does not waive or weaken the phase 4 evidence. |

No unreferenced TBD/FIXME/XXX markers, stubs, empty implementations or hardcoded-empty data paths were found in phase implementation files. The independent security review reports zero open threats and the code review reports zero blockers.

### Human Verification Required

None. The selected phase claims are observable through automated public-API tests. Hardware behavior, external producer/toolchain interoperability, hosted CI, and later installed-homebrew qualification were not observed and are explicitly outside this phase's passing claims.

### Gaps Summary

No phase 4 gaps found. Profile identity/startup, DOL execution and refusal behavior, and synthetic compatibility are present, wired, data-backed and freshly exercised. Allocation-failure injection/full malformed campaign remain phase 5; installed homebrew consumer qualification remains phase 6. Those roadmap boundaries are not treated as phase 4 failures. No retail/hardware/toolchain/hosted qualification is inferred.

---

_Verified: 2026-11-10T15:37:02Z_  
_Verifier: the agent (gsd-verifier)_
