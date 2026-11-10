# Phase 4 source coverage

Plan assignment is not a claim of implementation or passing verification. One sequential plan contains the production DOL tracer, refusal expansion and canonical evidence integration. No deferred work is silently promoted.

| Source | ID | Required item | Plan/task | Status |
|--------|----|---------------|-----------|--------|
| GOAL | Phase 4 | Public original DOL execution with independent result and unchanged synthetic callers | 04-01 / 1–3 | COVERED |
| REQ | PROFILE-01 | Named 24 MiB flat homebrew identity, zero GPR/CR and validated entry | 04-01 / 1–2 | COVERED |
| REQ | PROFILE-02 | Additive API/capabilities, preserved old values/raw route/window/completion | 04-01 / 1–2 | COVERED |
| REQ | DOL-01 | Text/data placement, zero BSS and declared entry | 04-01 / 1–2 | COVERED |
| REQ | DOL-02 | Truncated/extents/conflicts/entry refusals | 04-01 / 1–2 | COVERED |
| CONTEXT | D-01 | Legacy compatibility, explicit API/query, cross-profile refusal | 04-01 / 1–2 | COVERED |
| CONTEXT | D-02 | Flat window/startup, mailbox idle loop, no retail claims | 04-01 / 1–3 | COVERED |
| CONTEXT | D-03 | Existing interpreter, profile mapping, immediate visibility | 04-01 / 1–2 | COVERED |
| CONTEXT | D-04 | Caps, BE checked ranges, header exclusion, overlaps/BSS, complete text entry, empty slots | 04-01 / 1–2 | COVERED |
| CONTEXT | D-05 | Local plan, compact owned payload, transactional commit/reset, status/refusal discipline | 04-01 / 1–2 | COVERED |
| CONTEXT | D-06 | DOL-only capability and unsupported ELF | 04-01 / 1–3 | COVERED |
| CONTEXT | D-07 | Original mnemonic stdlib fixture, independent words/layout/oracle, precise provenance | 04-01 / 1,3 | COVERED |
| CONTEXT | D-08 | Distinct canonical normal/sanitizer loader inventory and legacy/package preservation | 04-01 / 1–3 | COVERED |
| RESEARCH | Instance map/completion | Per-machine mapping and synthetic-only completion checks | 04-01 / 1–2 | COVERED |
| RESEARCH | Private parser seam | Byte-buffer parser, checked normalized plan, no filesystem I/O | 04-01 / 1 | COVERED |
| RESEARCH | Ownership/reset | Validation/ownership before commit, compact payload, allocation-free reset | 04-01 / 1–2 | COVERED |
| RESEARCH | Original guest | Existing supported integer forms, discontiguous layout, startup/result | 04-01 / 1–2 | COVERED |
| RESEARCH | Fault/budget semantics | Unsupported/fetch/data faults retain PC/word, exact retirement/bounds | 04-01 / 1–2 | COVERED |
| RESEARCH | Validation/oracle | Same canonical commands, actual instrumentation, always-active assertions and wrong goldens | 04-01 / 1–3 | COVERED |
| RESEARCH/PATTERNS | Fresh package baseline | All new source/artifacts in freshness identity; existing exact CTest checks updated together | 04-01 / 3 | COVERED |

## Edge-probe dispositions

The raw 04-EDGE-PROBE.json retains eight unresolved rows, including two unclassified rows. This table supplies planning dispositions without rewriting classifications or inventing resolved probe status. Test names refer to the explicit inventory the plan creates; evidence is pending implementation.

| Raw row | Classification retained | Concrete disposition | Planned verification |
|---------|-------------------------|----------------------|----------------------|
| PROFILE-01 | unclassified / unresolved | Flagged assumption: selected flat identity/startup/window is project policy, not established retail startup. Explicit identity/window/zero-register/entry tests and docs qualify the claim. | profile_contract, profile_isolation; Task 3 scope review |
| PROFILE-02 | unclassified / unresolved | Flagged assumption: source compatibility means preserved old signatures/numeric values/caps/window/completion, plus additive declarations. Rebuild original native and independent installed synthetic consumers and exercise cross-profile refusal. | native_api, profile_contract, profile_isolation; existing package proof |
| DOL-01 empty | empty / unresolved | NULL/zero/one-byte/truncated/empty header refuse; one nonempty text slot admits only with complete entry; irrelevant zero-size slots/BSS ignored. | dol_file_bounds, dol_empty_slots, dol_entry |
| DOL-01 encoding | encoding / unresolved | Lengths are bytes, fields BE uint32 decoded bytewise even from unaligned host buffers. No text normalization or Unicode interpretation applies. | dol_file_bounds, dol_semantics; restricted assembler checks |
| DOL-01 concurrency | concurrency / unresolved | Caller serializes synchronous same-instance calls; no cancellation/reentrancy promise. Separate instances remain independent under deterministic interleaving. | profile_isolation, dol_copy_reset; public contract |
| DOL-02 empty | empty / unresolved | Same argument/header/slot policy, with unchanged constructor sentinel and complete live/future-reset state on refusals. | dol_empty_slots, dol_refusal_state |
| DOL-02 encoding | encoding / unresolved | Adversarial offset/size/entry bytes are decoded BE and subtraction checked before pointer creation/copy/allocation. | dol_file_bounds, dol_guest_ranges, dol_overlaps, dol_entry |
| DOL-02 concurrency | concurrency / unresolved | Refusal is atomic at the serialized API boundary; other instances and previous reset content remain unaffected. Concurrent same-instance operation remains outside contract. | dol_refusal_state, profile_isolation |

## Explicit exclusions

ELF execution, complete two-format fixture/lifecycle/allocation-failure/campaign evidence and their phase-5 requirement IDs remain in phase 5. Installed/relocated new-route execution and its phase-6 qualification requirements remain in phase 6. Phase 4 preserves existing package freshness and synthetic proof because new source must not create stale false passes. External toolchain/libogc interoperability, aliases/MMU/cache/retail startup, devices, actual boot, hardware correctness and publication remain outside the selected phase. No source coverage gap was found within phase 4.
