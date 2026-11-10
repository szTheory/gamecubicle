---
phase: 01-original-guest-through-the-native-api
verified: 2026-11-10T05:13:31Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .planning/phases/01-original-guest-through-the-native-api/01-01-PLAN.md
  - .planning/phases/01-original-guest-through-the-native-api/01-01-SUMMARY.md
  - CMakeLists.txt
  - README.md
  - docs/libfuturo-fit.md
  - docs/synthetic-profile.md
  - fixtures/original-sum.json
  - include/gamecubicle/gamecubicle.h
  - src/machine.c
  - tests/native_api.c
  - tools/check.py
covered_digest: "v4:sha256:a154ea45794dc2856fc2a3624634d9cf646c86d1d6ca044c85c2078f708283b4"
behavior_unverified: 0
overrides_applied: 0
decision_coverage:
  honored: 0
  total: 0
  not_honored: []
human_verification: []
---

# Phase 1: Original guest through the native API — Verification Report

**Phase Goal:** As a C developer, I want to reproduce and run the original synthetic guest through the native API, so that I can inspect independently expected results and understand the route’s limits.
**Verified:** 2026-11-10T05:13:31Z
**Status:** passed
**Re-verification:** No — initial verification

## User Flow Coverage

User story: reproduce and run the original synthetic guest through the native API, then inspect expected results and the route’s limits.

| Step | Expected | Evidence in codebase | Status |
|------|----------|----------------------|--------|
| Reproduce the guest | The documented literal words generate the admitted big-endian fixture bytes and match stored digests. | `tools/check.py` defines the 13 words, generates bytes with `struct.pack(">I", ...)`, and checks the generated output and admission digests read-only; `fixtures/original-sum.json` records the initial state and source/tool/rights fields. | ✓ |
| Run and inspect through the C API | A caller reaches completion and reads the guest’s register and mailbox results; an unsupported word reports its guest location. | The `original_sum` and `unsupported_first` cases use only the public header. The Release run asserted the mailbox, registers, completion PC, retirement count and unsupported PC. | ✓ |
| Understand the route’s limits | Documentation separates the synthetic integer profile from retail boot, hardware behavior and external API adoption. | `docs/synthetic-profile.md`, `docs/libfuturo-fit.md` and `README.md` state the boundaries, tested host/tool scope and unqualified areas. | ✓ |
| Outcome: independently inspectable diagnostic evidence | The public C caller and profile expose fixed expected semantics with provenance and limits. | Independent arithmetic/path derivation is recorded as 15 and 28, and the public API tests assert those values against the running machine. | ✓ |

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | The original guest bytes are reproducible, and its versioned initial state, supported subset, digests, tools, rights status and independent expected-result ancestry are identifiable. | ✓ VERIFIED | `tools/check.py` generates the fixed 13-word big-endian fixture and checks output without repairing it. The admission record’s source and binary hashes match; the profile and admission record state the initial machine and subset. The independent derivation is `5+4+3+2+1=15` and `4 + 5*4 + 3 + 1 = 28`. Rights are explicitly limited to local project validation with no selected distribution grant; the docs say schema checks do not authenticate historical tool use or rights. |
| 2 | A C caller executes the declared integer, branch and aligned big-endian memory operations, reads guest-written RAM/registers without mutation or host I/O, and gets an unsupported result with the guest location. | ✓ VERIFIED | Release `original_sum`, `inspection_edges`, `arithmetic_branch_edges`, `memory_fault_edges` and `unsupported_first` passed through `include/gamecubicle/gamecubicle.h`. The exact 15/15 mailbox values, r3/r4/r6/r7, CR, PC `0x10034`, 28 retired instructions, and unsupported PC `0x10000` are asserted. `src/machine.c` uses owned RAM/image state and contains no host file, clock, device or presentation calls. |
| 3 | The core builds as strict C17; lifecycle/content rules and the named canonical inventory are documented and exercised with active optimized-build checks. | ✓ VERIFIED | `build/compile_commands.json` shows `-std=c17 -DNDEBUG`; the canonical runner checks this, a fresh one-test CTest inventory, eight unique named C evidence cases and nonempty executed checks. Public API and profile document copied content, reset, destroy, validation and caller serialization. The interpreter has no host-service dependency. |
| 4 | Completion, budget exhaustion and faults report exact retired-instruction progress; zero/excessive budgets are defined; repeated/split execution produces identical semantic state, without equating instructions to hardware cycles. | ✓ VERIFIED | The Release `budget_edges`, `memory_fault_edges`, `arithmetic_branch_edges`, `split_repeatability` and `lifecycle_copy_reset` cases passed. The profile and header define sticky terminal outcomes, pre-mutation rejection, zero-budget behavior, exact completion ties and retired-instruction semantics. Split/repeated execution compared full GPR, CR, PC and RAM state. |
| 5 | An adopter can review the required LibFuturo boundary assessment, which records that a qualifying current public GameCube contract has not been established and makes no adoption/shared-project-change claim. | ✓ VERIFIED | `docs/libfuturo-fit.md` contains the ownership, bounded progress, four-port controls/rumble, raw A/V, firmware/content, disc, persistent media and snapshot matrix plus an explicit qualification gate. It claims no adoption, bridge or sibling change. |

**Score:** 5/5 truths verified (0 present, behavior-unverified)

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `include/gamecubicle/gamecubicle.h` | Documented public native ownership, lifecycle, bounds and inspection contract | ✓ VERIFIED | Exists, is substantive, and is included by the independent C caller. |
| `src/machine.c` | Deterministic checked C17 interpreter with owned RAM and image | ✓ VERIFIED | Exists, implements the public operations and data path, and is linked into `gamecubicle`. |
| `tests/native_api.c` | Independent public-header caller with always-on semantic checks | ✓ VERIFIED | Exists, includes no private machine access, and supplies eight named cases and a deliberate wrong-result mode. |
| `tools/check.py` | Literal generator and fail-closed canonical evidence runner | ✓ VERIFIED | Exists; wired through CMake and the canonical local command. Its provenance and report controls ran successfully. |
| `fixtures/original-sum.json` | Versioned fixture admission metadata and oracle ancestry | ✓ VERIFIED | Exists; source/binary digests and stable oracle/rights/command fields matched the generator’s expectations. |
| `docs/synthetic-profile.md` | Exact state, subset, API edges, qualification limits and references | ✓ VERIFIED | Exists and contains the documented state, API, qualification, edge-disposition and source sections. |
| `docs/libfuturo-fit.md` | Early fit matrix with no adoption claim | ✓ VERIFIED | Exists and covers all required machine boundaries and qualification evidence. |
| `CMakeLists.txt` | Strict C17 target and runnable native API test | ✓ VERIFIED | Exists; the Release build used explicit C17 for both core and test caller. |
| `README.md` | Canonical command, reproduction instructions and scope limits | ✓ VERIFIED | Exists; describes the generated output path, check-only behavior, actual local tools and unqualified coverage. |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `tests/native_api.c` | `include/gamecubicle/gamecubicle.h` | Public API only; no internal state access or decoder reuse | ✓ WIRED | CLI verifier found the public header pattern; source calls its API. |
| `tools/check.py` | `CMakeLists.txt` | Generated guest header, strict Release configure/build, named CTest run and validated fresh report | ✓ WIRED | CLI verifier found the declared pattern; the canonical command built and ran the CTest target. |
| `fixtures/original-sum.json` | `tools/check.py` | Check-only recomputation of tracked source and generated byte digests | ✓ WIRED | CLI verifier found the declared pattern; canonical provenance validation passed. |

### Data-Flow Trace (Level 4)

| Artifact | Data variable | Source | Produces real data | Status |
|----------|---------------|--------|--------------------|--------|
| `tools/check.py` → generated fixture header/binary | `original_sum_bytes` / generated bytes | Fixed literal `WORDS`, serialized explicitly in big-endian order | Yes; generation is compared with existing output and stored hashes | ✓ FLOWING |
| `src/machine.c` → public inspector | `gc_machine.ram`, `registers`, `gc_progress` | Owned image plus instructions executed by `gc_advance`; `stw` writes machine RAM | Yes; `gc_read_memory` and `gc_read_registers` copy live machine state | ✓ FLOWING |
| `tests/native_api.c` | mailbox/register/PC/progress observations | Results returned by calls to the public C API | Yes; asserted against independent fixed expected values | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Public API execution, lifecycle, budgets, split determinism, inspection, arithmetic/branches and memory/fetch faults | `python3 tools/check.py --build-dir build` | Exit 0. All eight named cases passed in the fresh Release report under `NDEBUG`: `original_sum` (9 checks), `unsupported_first` (8), `lifecycle_copy_reset` (14), `budget_edges` (12), `split_repeatability` (128), `inspection_edges` (12), `arithmetic_branch_edges` (77), `memory_fault_edges` (33). | ✓ PASS |
| False-pass and evidence-inventory controls | Same canonical run | Runner observed the deliberate wrong result fail with the expected marker and exit 42; empty, missing, skipped, duplicate, disabled-check and missing-output reports were rejected. Contradictory oracle/rights/command metadata, malformed compiler text and a changed digest were rejected. | ✓ PASS |

### Probe Execution

| Probe | Command | Result | Status |
|-------|---------|--------|--------|
| None declared as an executable probe | — | `01-EDGE-PROBE.json` is a planning edge inventory; the profile documents dispositions for all 15 rows. No phase-declared or conventional runnable `probe-*.sh` exists. | SKIPPED — no runnable probe |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| GUEST-01 | `01-01-PLAN.md` | Versioned synthetic state, entry and supported subset | ✓ SATISFIED | Profile state/subset tables and admission record; `original_sum` and lifecycle tests. |
| GUEST-02 | `01-01-PLAN.md` | Reproducible original bytes, hashes, tool records, rights status and independent oracle | ✓ SATISFIED | Literal generator, read-only digest checks, admission metadata and separate arithmetic/path derivation. |
| GUEST-03 | `01-01-PLAN.md` | Integer/branch/aligned BE memory behavior and guest results | ✓ SATISFIED | Original, arithmetic/branch and memory tests passed with value-level assertions. |
| GUEST-04 | `01-01-PLAN.md` | Explicit unsupported result and guest location | ✓ SATISFIED | `unsupported_first` and forbidden-encoding vectors asserted status, PC, word and work. |
| CORE-01 | `01-01-PLAN.md` | Ownership, lifecycle and no host services in guest execution | ✓ SATISFIED | Copy/reset/destroy cases and source inspection establish the declared boundary. |
| CORE-02 | `01-01-PLAN.md` | Finite retired-instruction work and exact stop/progress semantics | ✓ SATISFIED | Zero, one, exact-completion, maximum and excessive budget tests passed. |
| CORE-03 | `01-01-PLAN.md` | Side-effect-free register and RAM inspection | ✓ SATISFIED | Inspection snapshots and subsequent execution checks passed. |
| CORE-04 | `01-01-PLAN.md` | Repeatable/split semantic results and instruction-count terminology | ✓ SATISFIED | `split_repeatability` passed; header/profile distinguish retired instructions from cycles. |
| PKG-03 | `01-01-PLAN.md` | Explicit C17 workflow with tested tools/hosts separated from proposed coverage | ✓ SATISFIED | Release compile commands include C17; local tools are recorded; other hosts/floor remain explicitly unqualified. |
| FIT-01 | `01-01-PLAN.md` | Early LibFuturo assessment with adoption qualification | ✓ SATISFIED | Boundary matrix and qualification gate cover all requested areas without adoption claims. |
| TEST-01 | `01-01-PLAN.md` | Named nonempty canonical inventory and optimized always-on checks | ✓ SATISFIED | Exact eight-case inventory, positive executed-check counts, NDEBUG and negative controls passed. |

All 11 Phase 1 requirement IDs are accounted for. No additional requirement mapped to Phase 1 is orphaned.

### Test Quality Audit

| Test File | Linked Req | Active | Skipped | Circular | Assertion Level | Verdict |
|-----------|------------|--------|---------|----------|-----------------|---------|
| `tests/native_api.c` (eight named cases) | GUEST-01..04, CORE-01..04, PKG-03, TEST-01 | 8 | 0 | 0 | Value and multi-step behavioral checks; independent expected values | PASS |

No disabled requirement tests or circular expected-value generation were found. The arithmetic and retirement oracle is independently derived as the plan requires; it is semantic evidence for this synthetic guest, not a comparison with original GameCube hardware.

### WR-01 Provenance Fix Review

The final validator compares oracle, rights and command claims against exact stable values, validates Python/compiler/CMake/host description formats, and includes negative controls for contradictory oracle and rights text, a changed command, malformed compiler description and a changed digest. The canonical run observed those controls reject their inputs. Public docs and PASS output limit automation to hashes/schema and observed admission metadata; they explicitly say schema checks do not authenticate authorship, rights or historical tool execution. I independently confirmed that distinction in the code and docs.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| — | — | None found in the covered implementation/public documents | — | Initial NULL state in tests is normal setup, not a stub; no unresolved debt markers, placeholders or empty user-visible implementations. |

### Human Verification Required

N/A — this is a headless native API/foundation phase with no user-facing UI, external integration or owner-held content requirement. The public API behavior, fixture provenance fields and scope documentation are covered by code, checks and review. No human/UAT item remains for the scoped claims.

### Decision Coverage

No trackable decisions in CONTEXT.md. (`decision_coverage`: 0 of 0; this non-blocking gate has no findings.)

### Gaps Summary

No Phase 1 goal or requirement gap remains. The implementation establishes only the bounded synthetic integer route. No hardware boot, devices, installed consumer, other-host build, hosted CI, sanitizer coverage, publication authority or rights to redistribute content were established or claimed; those remain outside this phase’s criteria or are explicitly unqualified. Nothing blocks phase verification, and no user action is needed for the scoped headless outcome.

---

_Verified: 2026-11-10T05:13:31Z_  
_Verifier: the agent (gsd-verifier)_
