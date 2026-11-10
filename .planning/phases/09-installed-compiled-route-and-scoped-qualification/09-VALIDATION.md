---
phase: 09
slug: installed-compiled-route-and-scoped-qualification
status: planned
nyquist_compliant: true
wave_0_complete: true
created: 2026-11-10
---

# Phase 9 validation strategy

Existing package subprocess controls and the canonical CMake/CTest harness provide the required automated seam. No new test target, consumer build, dependency or human UAT is needed. `wave_0_complete` means the existing harness is available; execution results remain pending.

| Task | Requirement | Automated command | Expected evidence |
|---|---|---|---|
| 09-01 tracer | ADOPTER-01, ADOPTER-02 | `python3 tools/check.py --build-dir build` | Installed and relocated exact compiled result/reset, unchanged legacy outputs, strict package receipt and negative controls |
| 09-01 documentation | QUALIFY-01 | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` | Current source/product/report identities, normal and actual ASan/UBSan inventories, two consumer builds, zero guest-producer invocations |

Run `actionlint` when available (present during planning). All commands run from repository root. Canonical verification commands are inherited from Phase8/config, without new build directories or targets. Settled Phase9 research supplies discovery; no external-library lookup, producer probe or rebuild is required.

Required controls reuse the existing consumer binary: missing compiled argument and file, wrong-format DOL, compiled sizes 0/1024/1025, and valid post-call immediate mutation producing 30 rather than 29. Preserve legacy 0/512/513 controls. Match exact exit/stdout/stderr so semantic, host-input and loader failures remain distinct. Hash the exact external caller ELF before each initial/relocated positive execution. Initial load and repeated reset assert literal startup/SP/LR and runtime semantics after destroying source bytes.

Receipt controls remove every new required field/evidence item and mutate the three-product map. Preserve actual isolated stale consumer source, missing admitted/generated ELF/header/executable/JUnit and stale executable/JUnit controls, with seeded old passes removed. Keep archive/header/ambient/wrong-prefix/private/sanitizer controls. No positive producer invocation enters package proof or offline regression.

| Threat Ref | Automated protection |
|---|---|
| T-09-01 | Reader boundaries and intended malformed versus semantic failures |
| T-09-02 | Installed dependency/archive checks, caller hashes, relocation and wrong-prefix refusal |
| T-09-03 | Complete exact receipts, actual stale/missing subprocess controls and old-pass deletion |
| T-09-SC | No installs or dependencies in phase |

Final evidence belongs in build receipts and 09-01-SUMMARY.md; record actual stage costs there. Public prose explains receipt interpretation without run-specific timing numbers. Earlier Phase7/8 historical fingerprints will need a truthful final-integration regression refresh after shared files change. Do not suppress freshness gates or repeat earlier implementation. Parent handles milestone integration/audit/archive after independent Phase9 verification.
