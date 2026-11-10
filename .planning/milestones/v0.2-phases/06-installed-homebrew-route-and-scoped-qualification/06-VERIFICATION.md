---
phase: 06-installed-homebrew-route-and-scoped-qualification
verified: 2026-11-10T17:30:53Z
status: passed
score: 4/4 observable truths verified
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
must_haves:
  truths:
    - "An independent copied C consumer executes synthetic, DOL and ELF using installed public headers and archive before and after prefix relocation, with actual identity checks and specific wrong-prefix refusal."
    - "A package pass receipt requires complete fresh source, fixture, tool, artifact and route evidence; stale or missing evidence is refused."
    - "The prepared CI uses the same canonical normal and actual sanitizer commands, meaningful coverage and measured local stage/build counts, without claiming hosted results."
    - "Public documentation reproduces the route and precisely scopes project-built assembly, producer, retail, hardware, device and hosted limitations."
---

# Phase 6: Installed homebrew route and scoped qualification — Verification Report

**Phase Goal:** An adopter can reproduce and trust both admitted loading routes using the exact installed package and evidence whose scope and freshness are explicit.
**Verified:** 2026-11-10T17:30:53Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | An independent copied C consumer executes synthetic, DOL and ELF from the installed public header/archive before and after relocation, while checking actual identities and refusing a wrong prefix. | VERIFIED | tools/package_check.py copies the two-source adopter and admitted caller-owned fixtures outside producer/build/install trees. build/package-proof.json records exact initial and relocated outputs for all three routes, actual archive/header and fixture SHA-256 identities, old-prefix absence, conflict controls, private exclusion and specific wrong-prefix refusal. Exactly two consumer builds and zero helper producer builds were observed. |
| 2 | A package receipt is issued only when exact new routes, identities and current source/artifact inputs are complete; stale or missing inputs cannot retain a pass receipt. | VERIFIED | tools/check.py and tools/package_check.py require all 18 unique evidence names and the exact two-product fixture map. The canonical normal lane ran isolated stale/missing source, docs, workflow, configuration and fixture controls; old receipts are cleared before checks. Missing and wrong-format DOL/ELF consumer controls require exit 2, exact error marker and expected partial stdout. |
| 3 | Prepared CI aligns with the canonical normal and actual ASan/UBSan commands, with distinct useful evidence and measured local cost. | VERIFIED | .planning/config.json routing exactly matches both commands used. actionlint .github/workflows/check.yml and both fresh canonical commands exited 0. The current receipts record one producer build per lane, two package consumer builds in the normal lane, zero helper producer builds, and current stage timings. |
| 4 | Public documentation reproduces the route and distinguishes local project-built evidence from unproven external producer, retail boot, hardware, device and hosted behavior. | VERIFIED | README.md, docs/qualification.md and docs/homebrew-profile.md document the caller-owned example, 512-byte demonstration reader versus 32 MiB core input cap, local source/tool/golden ancestry, rights limits and explicit qualification boundaries. Review found no documentation mismatch. |

**Score:** 4/4 truths verified (0 present, behavior-unverified)

### Required Artifacts

| Artifact | Expected | Status | Details |
|---|---|---|---|
| consumer/main.c | Compatible synthetic mode and independent bounded DOL/ELF path mode | VERIFIED | Keeps no-argument synthetic operation and full mode with literal profile, caps, initial memory, mailbox/register, decoy and reset assertions. |
| tools/package_check.py | Two-build installed/relocated three-route proof and exact identities | VERIFIED | Builds copied adopter exactly twice, runs synthetic/DOL/ELF at each prefix and enforces all 18 evidence identities plus caller fixture hashes. |
| tools/check.py | Exact package/freshness receipt and actual instrumentation validation | VERIFIED | Requires exact evidence/fixture inventories, source/artifact freshness, regression routing, required CTest inventories and actual sanitizer compile/link evidence. |
| docs/qualification.md | Reproducible current result and evidence boundaries | VERIFIED | Describes current observed route, commands, costs, rights and local/hosted/hardware limits. |

### Key Link Verification

| From | To | Via | Status | Details |
|---|---|---|---|---|
| consumer/main.c | consumer/CMakeLists.txt | Public declarations and imported GameCubicle target | WIRED | Standalone two-file project builds against only installed public package; selected header dependency and archive are proven inside the chosen prefix. |
| tools/package_check.py | consumer/main.c | Caller-copied DOL/ELF files and exact route output | WIRED | Output lines and order are checked against independent literals for initial and relocated installs. |
| tools/package_check.py | fixtures/original-dol.json and generated products | Independently admitted product hashes match caller copies | WIRED | Both format hashes are rechecked before each positive prefix run and named in the receipt. |
| tools/check.py | tools/package_check.py | Canonical normal lane invokes one package proof and checks the exact receipt | WIRED | Fresh package evidence is validated after native producer reports; helper producer-build count must remain zero. |

### Data-Flow Trace

| Data | Source and flow | Status |
|---|---|---|
| DOL/ELF caller bytes | Admitted generated product → independent copied file → standalone consumer bounded read → explicit public format constructor → owned machine image → guest execution → inspected mailbox/register output | FLOWING |
| Installed implementation | Selected installed archive and compiled public header → copied adopter → independently checked route lines | FLOWING |
| Package receipt | Fresh producer tests, fixture identity and consumer outputs → exact evidence set and hashes → canonical report validation | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|---|---|---|---|
| Workflow syntax | actionlint .github/workflows/check.yml | Exit 0 | PASS |
| Fresh normal native, fixture, receipt and installed-consumer lane | python3 tools/check.py --build-dir build | Exit 0; 4/4 CTest targets; inventories 12 native, 18 homebrew, 4 allocation and 10 harness; all 18 package identities passed. | PASS |
| Fresh actual sanitizer lane | python3 tools/check.py --build-dir build-sanitizers --sanitizers | Exit 0; 4/4 CTest targets and same inventories; actual ASan/UBSan compile, link and execution passed. | PASS |

The current receipts record 64 fixed-seed mutations per format (DOL outcomes: 25 admitted, 39 malformed, 0 unsupported; ELF: 29 admitted, 32 malformed, 3 unsupported), with 512-byte input and 16-retired-instruction campaign bounds. Normal total was 12.513 seconds, including an 8.163-second package stage. Sanitizer total was 8.712 seconds. Each lane invoked one producer build. The sanitizer install path correctly reports development-only artifacts as not applicable. Hosted CI is unavailable and was not run.

### Probe Execution

Not applicable: no probe script is declared. The bounded parser campaigns and installed consumer negative controls were executed by the canonical lanes and are reported above.

### Requirements Coverage

| Requirement | Plan | Description | Status | Evidence |
|---|---|---|---|---|
| PROFILE-01 | 04-01 | Inspect project flat profile, zero startup and validated entry without retail implication | SATISFIED | Native profile cases and installed DOL/ELF consumer assertions check profile name, address window, startup state, entry, current capability mask 1543 and boot refusal. |
| PROFILE-02 | 04-01 | Preserve synthetic API and behavior while adding scoped operations | SATISFIED | Native 12-case regression plus installed synthetic mode; synthetic capability mask remains 7. |
| DOL-01 | 04-01 | Load DOL text/data and zero BSS at declared entry | SATISFIED | DOL semantics and installed consumer check actual mapped bytes, zero-fill and execution. |
| DOL-02 | 04-01 | Refuse malformed, conflicting and invalid-entry DOL content | SATISFIED | Boundary, range, overlap, entry and full-state refusal/reset cases pass in normal and sanitizer lanes. |
| FIX-01 | 05-01 | Reproduce fixtures with standard-library builder and independent goldens/provenance | SATISFIED | Builder admission and wrong-word/map/product/provenance controls pass in both canonical lanes. |
| FIX-02 | 05-01 | Observe independent dual-format result, zero tails, skipped decoy and bounded idle | SATISFIED | Both semantic cases and installed/relocated consumer route assertions observe 21/21 and budget exhaustion. |
| LIFE-01 | 05-01, 05-02 | Refusals preserve full live and future-reset state, including allocation failure | SATISFIED | Cross-format full-state refusal and each deterministic constructor/replacement allocation failure pass. |
| LIFE-02 | 05-01, 05-02 | Accepted input is owned; replacement/reset requires no allocation and instances stay independent | SATISFIED | Source-free, repeated reset, armed allocation and isolation cases pass; installed consumer erases input and repeats reset. |
| ELF-01 | 05-01 | Load documented static ELF32 BE EM_PPC ET_EXEC PT_LOAD subset | SATISFIED | Explicit ELF constructor semantics and installed ELF route pass. |
| ELF-02 | 05-01 | Ignore section metadata safely; refuse unsupported dynamic/interpreter/TLS mechanisms | SATISFIED | elf_metadata and identity/table cases execute both accepted metadata and refusal classes. |
| ELF-03 | 05-01 | Refuse invalid headers, tables, extents, flags, address pairs, alignment, overlap and entry | SATISFIED | ELF identity, segments, alignment/address, overlap and entry matrices pass with specified status. |
| SAFE-04 | 05-01 | Enforce input/header/section/mapped-memory caps before unsafe use; no loader filesystem I/O | SATISFIED | Source-level bounded byte parsing and limits are exercised by boundary/campaign cases; no filesystem API is used in loaders. |
| SAFE-05 | 05-02 | Inject every allocation failure privately and preserve state/output | SATISFIED | Four actual-source private allocation cases pass; symbol/header/install checks exclude controls from public artifacts. |
| TEST-05 | 05-01, 05-02 | Exact normal/instrumented inventories and bounded campaigns with legacy tests | SATISFIED | Fresh normal and ASan/UBSan runs pass exact 12/18/4/10 inventories and both 64-case campaigns. |
| TEST-06 | 05-01 | Wrong goldens, semantics, format and incomplete results cannot pass | SATISFIED | Wrong-result, short-budget, provenance, missing-output, malformed-receipt and wrong-format controls refuse specifically. |
| TEST-07 | 06-01 | Prepared CI matches canonical checks with useful local coverage and measured costs | SATISFIED | actionlint and fresh canonical lanes pass; current reports show exact work/build counts and cost. Hosted execution remains unavailable. |
| PKG-04 | 06-01 | Independent installed/relocated DOL+ELF consumer and package identity | SATISFIED | Actual package proof checks synthetic/DOL/ELF, archive/header/fixture identities, relocation and wrong-prefix refusal. |
| PKG-05 | 06-01 | Bind complete fresh inputs/products and refuse stale or missing evidence | SATISFIED | Exact receipt and fixture map plus stale/missing and conflicting-route controls pass. |
| DOC-02 | 06-01 | Reproduce the route and distinguish local assembly from unproven external scope | SATISFIED | Public documentation accurately covers reproduction, rights/oracle ancestry and the limits confirmed by review. |

All 19 selected milestone requirements were individually matched to current source, tests, tools, documentation or package evidence and are SATISFIED. This does not extend the qualification boundary.

### Anti-Patterns Found

| File | Severity | Impact |
|---|---|---|
| tools/check.py and tools/package_check.py | WARNING | Existing package receipt assumes the tested Unix static-archive/Unix Makefiles layout. The limitation is stated publicly; current macOS/Darwin canonical runs pass. Windows and other layouts remain unqualified. |

No blocking placeholder, unreferenced debt marker or unwired implementation was identified. Independent Phase 6 review reports zero findings. Security audit is SECURED with zero open threats.

### Human Verification Required

None. Every selected milestone claim is machine-observable and has executed automated evidence. Hardware behavior, external compiler/producer interoperability, retail boot, other hosts and hosted CI were not observed and are not marked passed.

### Gaps Summary

No gap in selected Phase 4–6 scope. All 19 selected requirements are SATISFIED. The fresh build/receipt evidence and independent installed consumer prove only the stated local project-built profile and package routes. External producer/toolchain/libogc interoperability, physical hardware/cycle correctness, retail startup/boot, broader devices, other host layouts, hosted execution and publication remain unqualified or separately authorized.

---

_Verified: 2026-11-10T17:30:53Z_  
_Verifier: the agent (gsd-verifier)_
