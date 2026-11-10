---
phase: "03"
status: validated
nyquist_compliant: true
wave_0_complete: true
created: "2026-11-10"
---

# Phase 3 validation strategy

| Requirement | Planned automated evidence |
|-------------|----------------------------|
| PKG-01 | Normal install, standalone copied consumer, only installed target/header, exact semantic output |
| PKG-02 | Relocation with old prefix absent, fresh consumer build, hash/import identity checks, ambient conflict and wrong-prefix rejection |
| TEST-04 | Same canonical commands run locally, measured timing/build counts, workflow actionlint, hosted metrics explicitly unavailable |
| DOC-01 | Current self-contained capability/evidence report with resolvable public/local references and source-review accuracy |

## Executable task map

| Task | Requirements | Automated command | Failure condition |
|------|--------------|-------------------|-------------------|
| 03-01 task 1, tracer | PKG-01, PKG-02 | `python3 tools/check.py --build-dir build && python3 tools/package_check.py --build-dir build` | Fresh initial/relocated caller fails, prefix/hash identity differs, old prefix remains or wrong-prefix control lacks specific identity rejection |
| 03-01 task 2 | TEST-04 | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers && actionlint .github/workflows/check.yml && git diff --check` | Native/control regression, duplicate/missing normal package proof, absent timing/build-count receipt or invalid workflow |
| 03-01 task 3 | DOC-01 | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers && python3 tools/check.py --build-dir build --check-docs && actionlint .github/workflows/check.yml && git diff --check` | Missing document inventory or regression; source review separately rejects unsupported prose claims/private locators and unevidenced probe dispositions |

The new package-helper command is created and made runnable in task 1; its
baseline is absent at planning time. The canonical commands are inherited
verbatim from Phase 2. Do not claim plan-time execution of future commands.
No negative grep gates are used. Execute tasks sequentially within wave 1.

Wave 0 creates install config/export, standalone caller and package proof helper
in the first vertical slice. Retain all Phase 1/2 cases. Run canonical normal and
instrumented commands after each relevant task; no human perception/content or
remote execution is needed for this scoped acceptance. Final verification must
reverify prior phase reports against final changed sources rather than copying
new fingerprints blindly. No phase is marked complete from this strategy alone.

## Validation Audit

- Gaps found: 0
- Resolved: 0
- Escalated: 0
- All four scoped requirements have observed installed/relocated/identity/control/receipt/lint evidence. Both canonical lanes retain all prior native/harness cases. No owner-only verification is needed; hosted execution remains explicitly unavailable. See 03-01-SUMMARY.md.
