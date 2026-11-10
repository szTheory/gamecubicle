---
phase: 05-static-elf-and-transactional-loader-hardening
verified: 2026-11-10T17:30:53Z
status: passed
score: 6/6 must-haves verified
covered_files:
  - .github/workflows/check.yml
  - .planning/config.json
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-01-PLAN.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-01-SUMMARY.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-CONTEXT.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-DISCUSSION-LOG.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-EDGE-PROBE.json
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-PATTERNS.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-PLAN-CHECK.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-RESEARCH.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-REVIEW-DISPOSITION.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-REVIEW.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-SECURITY.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/04-VALIDATION.md
  - .planning/milestones/v0.2-phases/04-original-dol-through-the-native-api/COVERAGE.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-01-PLAN.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-01-SUMMARY.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-02-PLAN.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-02-SUMMARY.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-CONTEXT.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-DISCUSSION-LOG.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-EDGE-PROBE.json
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-PATTERNS.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-PLAN-CHECK.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-RESEARCH.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-REVIEW-DISPOSITION.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-REVIEW.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-SECURITY.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/05-VALIDATION.md
  - .planning/milestones/v0.2-phases/05-static-elf-and-transactional-loader-hardening/COVERAGE.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-01-PLAN.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-01-SUMMARY.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-CONTEXT.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-DISCUSSION-LOG.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-EDGE-PROBE.json
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-PATTERNS.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-PLAN-CHECK.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-RESEARCH.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-REVIEW-DISPOSITION.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-REVIEW.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-SECURITY.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/06-VALIDATION.md
  - .planning/milestones/v0.2-phases/06-installed-homebrew-route-and-scoped-qualification/COVERAGE.md
  - CMakeLists.txt
  - README.md
  - cmake/GameCubicleConfig.cmake.in
  - consumer/CMakeLists.txt
  - consumer/main.c
  - docs/homebrew-profile.md
  - docs/qualification.md
  - fixtures/original-dol-golden.json
  - fixtures/original-dol.json
  - fixtures/original-dol.s
  - fixtures/original-sum.json
  - include/gamecubicle/gamecubicle.h
  - src/dol.c
  - src/elf.c
  - src/load_plan.h
  - src/machine.c
  - src/test_alloc.h
  - tests/allocation_api.c
  - tests/harness_controls.py
  - tests/homebrew_api.c
  - tests/homebrew_support.h
  - tests/native_api.c
  - tools/build_dol.py
  - tools/check.py
  - tools/package_check.py
covered_digest: "v4:sha256:173c2fd5bbec994561a3993a3aa2cd752d75ada4e4a40f3706b56e66eb883f40"
behavior_unverified: 0
overrides_applied: 0
decision_coverage:
  honored: 8
  total: 10
  not_honored: [D-03, D-04]
re_verification:
  previous_status: passed
  previous_score: 6/6
  gaps_closed: []
  gaps_remaining: []
  regressions: []
---

# Phase 5: Static ELF and transactional loader hardening — Verification Report

**Phase Goal:** An embedder can execute the admitted DOL and static ELF with independent results, reliable owned reset state and bounded refusals that preserve the previous machine.
**Verified:** 2026-11-10T17:30:53Z
**Status:** passed
**Re-verification:** Yes — refreshed after authorized Phase 6 integration; previous report passed with no gaps.

## Final-Code Refresh (2026-11-10)

The six Phase 5 truths were rechecked against the final Phase 6 code and freshly executed canonical lanes. The earlier detailed Phase 5 evidence below remains valid for its native loader and ownership scope. Its installed package evidence was synthetic-only at that stage; the new Phase 6 proof supersedes that portion with actual DOL and ELF installed/relocated execution.

| Current truth | Status | Fresh evidence |
|---|---|---|
| Both project-built containers reproduce with independent words/maps, provenance and negative controls. | VERIFIED | Fresh normal and ASan/UBSan lanes passed builder admission, wrong-word/map/result, insufficient-budget, missing-output and provenance controls. |
| The bounded static ELF subset is wired through the public API, ignores section metadata and refuses unsupported/invalid load mechanisms. | VERIFIED | Current elf.c is selected by explicit ELF route; elf_identity_tables, elf_segments, elf_metadata and elf_entry passed. |
| DOL and ELF produce independent guest results, zero tails, skipped decoy and ordinary bounded idle execution. | VERIFIED | dol_semantics and elf_semantics passed; campaigns retained the fixed seed and 64 inputs per format. |
| Rejected parses and every allocation failure preserve outputs/live/future-reset state; owned reset and instances remain independent. | VERIFIED | homebrew_fault_refusal and all four allocation_api cases passed in both normal and instrumented runs. |
| Input/header/section/mapped-memory caps are enforced before unsafe operations and parsers do no filesystem I/O. | VERIFIED | Source and boundary tests enforce 32 MiB input, 32 ELF headers, 18 DOL sections and 24 MiB mapped memory; both fixed-seed campaigns passed. |
| Canonical normal and actual ASan/UBSan lanes require exact DOL/ELF/allocation/legacy inventories; private hooks remain excluded from installed artifacts. | VERIFIED | Both lanes passed 4/4 CTest targets with 12/18/4/10 inventories and 64-case-per-format campaigns. Compile/link inspection and actual install proof confirmed private-control exclusion. |

## Earlier Phase 5 Verification Evidence (before Phase 6 integration)

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | Both original containers reproduce from mnemonic source using Python standard library, with independent words/maps, digests, commands and local rights/oracle records; wrong data, missing products and contradictory admission are rejected. | VERIFIED | `build_dol.py` emits DOL and ELF, validates independent literal goldens, and compares source/tool/product admission without writing during checks. Fresh normal and sanitizer runs executed wrong-word/map/result, short-budget, missing-output and provenance controls. DOL source and product hashes remain the phase 4 values (`32b960…49b0b`, `720b8f…7b441`). |
| 2 | The documented ELF32 BE EM_PPC ET_EXEC PT_LOAD subset loads safely, ignores section metadata without dereferencing it, ignores only PT_NULL/PT_NOTE/PT_PHDR, and refuses unsupported mechanisms and invalid ranges/flags/alignment/entry/address pairs. | VERIFIED | `src/elf.c` bounds header and complete program table before forming table pointers, validates segment extents and metadata, and feeds the shared checked plan. `elf_identity_tables`, `elf_segments`, `elf_metadata` and `elf_entry` exercised acceptance/refusal matrices; public API execution observed the admitted map. |
| 3 | DOL and ELF produce independent 21/21 mailbox/register results, skip the decoy, zero gaps/BSS/tails and remain in ordinary bounded idle execution. | VERIFIED | The same unchanged mnemonic source drives separate DOL/ELF products; golden JSON independently pins both layouts. `dol_semantics` and `elf_semantics` each inspect startup, payload, zero-fill and 21/21 results, reach idle after 32 retired instructions and continue to budget exhaustion. The canonical wrong-result and short-budget controls reject for both formats. |
| 4 | Rejected parses and every constructor/replacement allocation failure preserve output/live/fault/profile/future-reset state; accepted content can be freed/replaced/reset without allocation and instances remain independent. | VERIFIED | Both-format `homebrew_fault_refusal` covers two prior formats, both candidate formats and progressed/unsupported/data-fault/fetch-fault states with full 24 MiB comparisons. The private allocation report passed all three constructor allocation points and the replacement allocation for both formats, including cleanup/outstanding-count checks. `alloc_reset_inspection` arms failure during repeated reset/inspect/advance and confirms zero allocation attempts. |
| 5 | Input, section/header-count and mapped-memory caps are enforced before unsafe arithmetic/pointers/copy/allocation; loaders do no filesystem I/O; both bounded parser campaigns execute. | VERIFIED | Source checks use subtraction-based file/guest ranges, fixed 18 DOL slots/32 ELF headers and a 24 MiB total plan cap under the 32 MiB input limit. Parser code accepts byte spans only and performs no file I/O. Fresh reports record 64 mutations per format (128 total), each at most 512 bytes and at most 16 retired instructions for admitted outcomes. |
| 6 | Canonical normal and real ASan/UBSan lanes require exact positive/negative DOL, ELF, allocation and legacy evidence; private controls are confined to the actual-source test variant. | VERIFIED | Both current commands passed 4/4 CTest entries: native 12 cases, homebrew 18, allocation 4 and host 10. Compile database checks found normal and private builds of all three actual core sources; private symbols occur only in the private archive, not the public header/normal archive/installed package. Normal package proof passed the two synthetic consumer builds with zero producer rebuilds. |

**Score:** 6/6 truths verified (0 present, behavior-unverified)

### Required Artifacts

Plan artifact queries passed 5/5 for 05-01 and 4/4 for 05-02. Source and build wiring were additionally traced directly.

| Artifact | Expected | Status | Details |
|---|---|---|---|
| `src/elf.c` | Bounded bytewise ELF parser | VERIFIED | Compiled into the production core; selected by `prepare_homebrew` for ELF. |
| `tests/homebrew_support.h` | Private fixture and full-state helpers | VERIFIED | Shared by normal homebrew and allocation tests; snapshots are heap-backed and cover complete RAM. |
| `tests/homebrew_api.c` | Dual-format behavior, boundary and campaign evidence | VERIFIED | Linked as an exact required CTest entry; all 18 named report cases passed in both lanes. |
| `fixtures/original-dol-golden.json` | Independent DOL and ELF expectations | VERIFIED | Builder validates instruction words, DOL fields and literal ELF header/program map separately from generated output. |
| `tools/build_dol.py` | Standard-library dual-container builder/checker | VERIFIED | CMake generation and both canonical lanes invoke/check its products and admission. |
| `src/test_alloc.h` | Guarded private allocation controls | VERIFIED | Inclusion requires `GC_TEST_ALLOCATIONS`; that macro is enabled only on the separate test variant. |
| `tests/allocation_api.c` | Deterministic failure/no-allocation inventory | VERIFIED | Its four named cases ran with active checks in normal and sanitizer variants. |
| `CMakeLists.txt` | Production/private target and test wiring | VERIFIED | Normal core and same-source private core are separate; the allocation target is not installed. |
| `tools/check.py` | Exact reports, freshness, negative controls and private build checks | VERIFIED | Enforces exact CTest/report sets, both campaigns, compile/symbol isolation and normal package proof. |

### Key Link Verification

The generic path matcher recognized only 2 of the 8 plan links because it does not resolve C call/include paths or Python imports consistently. Each link was manually traced through its source, build target, and executed report; all are wired.

| From | To | Via | Status | Evidence |
|---|---|---|---|---|
| `src/machine.c` | `src/elf.c` | ELF dispatch to parser, owned payload and atomic commit/reset | WIRED | `prepare_homebrew` calls `gc_parse_elf`; CMake includes both in `GAMECUBICLE_CORE_SOURCES`; ELF public tests passed. |
| `src/elf.c` | `src/load_plan.h` | Shared range, overlap and complete-entry validation | WIRED | Parser includes plan helpers and uses `gc_plan_add`/`gc_plan_entry`; matrices passed. |
| `tests/homebrew_api.c` | public header | Public constructor/replacement/advance/inspection calls | WIRED | Test includes `gamecubicle.h`, links production core and emitted the exact 18-case report. |
| `tools/check.py` | `tools/package_check.py` | Normal lane invokes package helper with fresh source/artifact evidence | WIRED | Canonical run validated the package receipt and two consumer builds. |
| `src/machine.c` | `src/test_alloc.h` | Macro-guarded wrappers around actual ownership allocations | WIRED | Private build compiles actual `machine.c` with the macro; normal compile omits it; symbol checks pass. |
| `tests/allocation_api.c` | `tests/homebrew_support.h` | Shared fixture, reset and full-state helpers | WIRED | Test includes and uses helpers; all four cases passed. |
| `CMakeLists.txt` | `src/machine.c` | Separate private actual-source test library | WIRED | Same `GAMECUBICLE_CORE_SOURCES` compile into normal and private archives with the private macro only on the latter. |
| `tools/package_check.py` | `tools/check.py` | Shared strict reports and source/artifact validation | WIRED | `import check` and direct shared validator use; normal package lane exercised it. |

### Data-Flow Trace (Level 4)

| Artifact | Data variable | Source | Produces real data | Status |
|---|---|---|---|---|
| DOL/ELF fixture to result | Generated bytes → normalized descriptors/owned payload → profile RAM → guest loads/stores → inspection | The builder encodes original mnemonic source; separate literal goldens pin both maps/words; parsers create checked plans; reset clears RAM then copies owned file bytes; guest execution writes both mailboxes. | Yes; tests read actual loaded code/data/zero tails and expected mailbox/register values. | FLOWING |
| Allocation failure to preserved state | Private failure index → actual allocation wrapper → constructor/replacement result → full state/reset comparison | Macro-guarded wrappers intercept the production ownership calls in the separately compiled private core. | Yes; failures are injected at every ownership index and compared against uninjected state/control. | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|---|---|---|---|
| Normal DOL/ELF, legacy and private allocation evidence | `python3 tools/check.py --build-dir build` | Exit 0; four required CTest cases passed; receipt records native 12, homebrew 18, allocation 4, host 10; normal installed synthetic proof passed. | PASS |
| Actual instrumented behavior | `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | Exit 0; actual ASan/UBSan compile/link/run checks passed; same 12/18/4/10 inventories and both campaigns passed. | PASS |
| DOL and ELF campaigns | Emitted `homebrew_api` report from each canonical command | Seed `1589686755`, 64 cases per format, input cap 512, retired cap 16; DOL outcomes `[25 admitted, 39 malformed, 0 unsupported]`, ELF `[29, 32, 3]`. | PASS |
| Allocation boundaries and private exclusion | Emitted `allocation_api` report and normal package receipt from each lane | All 4 allocation cases passed with positive counts; private controls appear only in private symbols and are absent from normal install. | PASS |

Local receipts recorded totals of 3.911s normal and 3.675s ASan/UBSan. Normal package proof was 2.255s, with two fresh consumers and no helper producer build; the sanitizer lane rejected installation of development-only artifacts. These are local measurements. Hosted CI remains unavailable.

### Probe Execution

No `probe-*.sh` command is declared for this phase. The fixed-seed parser campaigns and boundary matrices are the executed probes; their outcomes are reported above and in the canonical JSON receipts.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|---|---|---|---|---|
| FIX-01 | 05-01 | Reproducible standard-library DOL/ELF and independent goldens/provenance | SATISFIED | Both products, separate literal ELF map, read-only hashes/admission and negative provenance controls passed. |
| FIX-02 | 05-01 | Independent results/decoy/zero-fill/bounded idle for both formats | SATISFIED | `dol_semantics` and `elf_semantics` executed in both lanes and matched 21/21 after 32 steps. |
| LIFE-01 | 05-01, 05-02 | Parser and allocation refusals preserve complete state and future reset | SATISFIED | Both-format fault/refusal matrix and every ownership-allocation failure compared full RAM/register/profile/fault/reset state. |
| LIFE-02 | 05-01, 05-02 | Owned bytes, replacement, reset without allocation and instance independence | SATISFIED | Source-free/cross-format/repeated-reset cases and armed-failure no-allocation checks passed. |
| ELF-01 | 05-01 | Explicit bounded static ELF PT_LOAD route | SATISFIED | ELF public construction loaded discontiguous text/data and zero tails under the documented profile. |
| ELF-02 | 05-01 | Ignore section/known metadata safely; refuse other mechanisms | SATISFIED | `elf_metadata` exercised absent/nonsensical section metadata, ignored PT_NULL/PT_NOTE/PT_PHDR and refused dynamic/interpreter/TLS/unknown types. |
| ELF-03 | 05-01 | Deterministic malformed identity/range/flags/alignment/entry refusal | SATISFIED | Identity, table, paddr, extent, overlap, alignment, flags and entry matrices passed with expected statuses. |
| SAFE-04 | 05-01 | Enforced input/header/section/memory limits and no loader file I/O | SATISFIED | Bytewise bounded source path and early size/range checks; normal and sanitizer boundary/campaign reports passed. |
| SAFE-05 | 05-02 | Every allocation failure is injectable privately and preserves outputs/state/reset | SATISFIED | `alloc_constructor` and `alloc_replacement` failed each allocation index for both formats; untouched state and cleanup checks passed. |
| TEST-05 | 05-01, 05-02 | Exact normal/sanitizer inventories, bounded campaigns and legacy regression | SATISFIED | Both canonical commands passed native/homebrew/allocation/host inventories and the two 64-case campaigns under actual instrumentation. |
| TEST-06 | 05-01 | Wrong words/maps/results/budget/output/provenance cannot pass | SATISFIED | Canonical negative controls exercised both formats and failed with specific markers; no check regenerated/admitted evidence. |

The plans' unique requirement set matches all 11 requirements mapped to phase 5. No phase-5 requirement is orphaned.

### Decision Coverage

The nonblocking decision-coverage gate honored 8/10 trackable decisions. It did not find D-03 and D-04 by its substring heuristic. The ELF parser, tests, docs and `COVERAGE.md` directly cover both decisions, including address-pair/alignment/overlap rules and metadata that must be ignored without dereference. This is a heuristic warning only and does not change verification status. Unclassified edge-probe rows remain so classified; no new categories or resolved probe statuses are inferred.

### Test Quality Audit

| Test File | Linked Requirements | Active Cases | Disabled | Circular | Assertion Level | Verdict |
|---|---|---:|---:|---:|---|---|
| `tests/homebrew_api.c` | FIX-01/02, LIFE-01/02, ELF-01/02/03, SAFE-04, TEST-05/06 | 18 | 0 | 0 | Value and multi-step behavioral | PASS |
| `tests/allocation_api.c` | LIFE-01/02, SAFE-05, TEST-05 | 4 | 0 | 0 | Value, full-state and resource-counter behavior | PASS |
| `tests/native_api.c` | Legacy regression for TEST-05 / PROFILE-02 | 12 | 0 | 0 | Value and multi-step behavioral | PASS |
| `tests/harness_controls.py` | Exact report/control gate for TEST-05/06 | 10 | 0 | 0 | Behavioral control outcomes | PASS |

The builder does not invoke the emulator or derive semantic expectations from its output. Literal instruction words/maps and the arithmetic oracle are separate. No disabled requirement tests, circular expectation generation or insufficient assertions were found.

### Anti-Patterns Found

No unreferenced TBD/FIXME/XXX markers, stubs or empty implementations were found in the phase implementation inputs. `return NULL` matches in `src/machine.c` are the real allocator failure paths, not placeholders. Independent code review found zero issues/blockers; security audit reports zero open threats.

The existing package helper uses the tested Unix Makefiles/static archive layout. That host boundary remains explicit in qualification docs and review disposition; current Darwin evidence passed, and other layouts are not claimed.

### Human Verification Required

None. All phase requirements are observable through automated public-API, private-allocation and canonical evidence checks. External producers, hardware behavior, hosted CI and installed-homebrew consumption were not observed and are not part of this phase's passing claims.

### Gaps Summary

No phase 5 gaps found. Both containers execute the independent guest program; refusal and allocation-failure behavior preserve complete state; limits and exact evidence gates pass in normal and ASan/UBSan runs. Phase 6 remains responsible for installed homebrew consumers. No external compiler/libogc, hardware, boot, hosted-CI or publication qualification is inferred.

---

_Verified: 2026-11-10T16:30:18Z_  
_Verifier: the agent (gsd-verifier)_
