---
phase: "03"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-11-10"
---

# Phase 3 validation strategy

| Requirement | Planned automated evidence |
|-------------|----------------------------|
| PKG-01 | Normal install, standalone copied consumer, only installed target/header, exact semantic output |
| PKG-02 | Relocation with old prefix absent, fresh consumer build, hash/import identity checks, ambient conflict and wrong-prefix rejection |
| TEST-04 | Same canonical commands run locally, measured timing/build counts, workflow actionlint, hosted metrics explicitly unavailable |
| DOC-01 | Current self-contained capability/evidence report with resolvable public/local references and source-review accuracy |

Wave 0 creates install config/export, standalone caller and package proof helper
in the first vertical slice. Retain all Phase 1/2 cases. Run canonical normal and
instrumented commands after each relevant task; no human perception/content or
remote execution is needed for this scoped acceptance. Final verification must
reverify prior phase reports against final changed sources rather than copying
new fingerprints blindly. No phase is marked complete from this strategy alone.
