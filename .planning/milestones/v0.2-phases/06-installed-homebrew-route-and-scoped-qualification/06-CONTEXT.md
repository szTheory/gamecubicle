# Phase 6: Installed homebrew route and scoped qualification - Context

**Gathered:** 2026-11-10
**Status:** Ready for planning

<domain>
Close PKG-04/05, TEST-07 and DOC-02: an independent copied C consumer proves DOL and
ELF through installed and relocated normal artifacts, current receipts and accurate
public qualification. Preserve prior synthetic/normal/private/instrumented evidence.
</domain>

<decisions>
## Implementation Decisions

### Adopter boundary
- **D-01:** Extend the existing two-file standalone C consumer using only installed public headers/imported archive and C standard library. Retain the existing synthetic semantics/output and zero-argument mode. An explicit two-file argument mode also loads DOL and ELF, independently asserting startup/profile/caps, mailbox21/21, registers/decoy,64budget work/idle and reset/copy semantics. No producer test/generator headers/helpers are included.
- **D-02:** Fixture files are caller-owned inputs: package helper copies the already admitted generated DOL/ELF into owned temporary storage outside producer/source/build/prefix, checks their actual hashes, and passes explicit paths. Do not install runtime fixtures or couple core/package to a source-tree fixture path. The small demonstration reader is bounded to512bytes; core input cap remains32MiB.
- **D-03:** Exactly two fresh consumer builds, initial and relocated with old prefix absent. Each invokes all three routes with strict expected reports/lines; partial/missing route evidence refuses. Retain actual archive/header identity, conflicting discovery, specific wrong-prefix refusal, metadata path exclusion and private-control/file exclusion. Do not rebuild producer inside package helper or add another install cycle.

### Negative proof and freshness
- **D-04:** Reuse the initial built consumer for meaningful missing-input and wrong-container-argument controls for each format. Require exact error marker/exit and expected partial output (separate stderr), not arbitrary failure. No additional consumer build. Check copied fixture hashes before each positive prefix run; report input identities explicitly.
- **D-05:** Extend exact canonical/package receipt inventories together for all initial/relocated DOL+ELF outcomes, fixture identity and the two input-control families. Every producer/source/tool/test/fixture/artifact identity remains mandatory; new consumer/docs/workflow inputs join freshness where relevant. Retain actual isolated stale/missing controls before any consumer build and remove old receipts before validation. Verification is read-only; legacy-source digest re-admission is explicit reviewed maintenance.

### Qualification and cost
- **D-06:** Update README, qualification and homebrew profile to describe what actually executes and how to reproduce it, including exact project-assembled provenance, supported subsets, startup, caps, refusal/reset and consumer integration. Keep static native subset distinct from external toolchain/C/libogc, retail boot, hardware/cycles/MMU/cache/devices, unsupported hosts and unexecuted hosted CI. No publication/license/software release is selected.
- **D-07:** Existing prepared CI commands remain canonical normal and actual sanitizer lanes; local actionlint/checks validate preparation if available. Inspect actual local receipts/critical-path stages and build counts; keep useful distinct coverage and two necessary fresh consumers. Add no speculative cache/concurrency/matrix/dependency. No remote/provider provisioning or hosted run is authorized/configured; report that honestly.
- **D-08:** After final changes, meaningful canonical regression, independent review/verification and cross-phase audit must cover all19 selected requirements. Revalidate earlier current behavioral claims before refreshing fingerprints; intentional new installed evidence strengthens their historical stage results. No user UAT where useful automation establishes the result. Stop at the completed milestone boundary; later scope/publication remain owner decisions.

### Agent's Discretion
Exact small consumer helper/result marker names and fixture-copy receipt fields can follow
existing plain C/Python patterns with strict positive/negative inventories. Keep zero-argument
synthetic mode compatible; package qualification always requires the explicit full mode.
</decisions>

<canonical_refs>
- .planning/REQUIREMENTS.md; ROADMAP.md; AUTONOMY.md; LESSONS.md — selected scope, owner autonomous authority and learned gates.
- Phase4/5 CONTEXT/SUMMARY/VERIFICATION files — current loader, lifecycle, independent fixture and actual instrumentation outcomes; no repeated ecosystem research needed.
- consumer/main.c; consumer/CMakeLists.txt; tools/package_check.py; tools/check.py — actual installed/admitted/freshness seams.
- docs/homebrew-profile.md; docs/qualification.md; README.md; fixtures/original-dol.json — public contract, source/tool/output identity and local rights/oracle limits.
</canonical_refs>

<code_context>
Current consumer verifies original synthetic15/15 and retired28 using public API only.
package_check copies its two source files outside producer trees, checks imported/compiled
archive/header identity and current receipts, builds twice and refuses a wrong prefix.
The normal canonical lane requires its exact8evidence names; adding new-route proof must
change both producer/package expectations together. Normal/private source builds and all
four CTest/native-report inventories already run in both canonical lanes. workflow.test_command
is now explicitly the real normal+sanitizer canonical command; no language-sniff no-op.
</code_context>

<specifics>
User requested upstream fan-out/adversarial coherent recommendations and useful automated
verification by default. Existing upstream and phase4/5 findings settle ordinary choices.
Caller-owned copied fixtures beat packaging diagnostic assets as runtime dependencies and
avoid source/include coupling; independent literal consumer expectations preserve adopter value.
</specifics>

<deferred>
Actual producer/C/libogc interoperability, wider CPU/devices/playability/boot/hardware,
new hosts, license/visibility/publication/release and later milestone selection remain separate.
</deferred>
