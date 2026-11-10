# Phase 5 source coverage

Planning assignments below are not passing implementation evidence. 05-01 is the ELF/both-format tracer and expansion; 05-02 depends on it because shared machine/build/evidence files are sequential. Each has at most fourteen changed files and three tasks. No additional setup, dependency or approval gate is needed.

| Source | ID | Required item | Plan/task | Status |
|--------|----|---------------|-----------|--------|
| GOAL | Phase 5 | Both containers, independent results, owned reset and bounded unchanged refusals | 05-01/1–3; 05-02/1–2 | COVERED |
| REQ | FIX-01 | Same original mnemonic/std-library products, separate goldens/digests/rights | 05-01/1,3 | COVERED |
| REQ | FIX-02 | Both independent21/21 results, skipped decoy, zero fill and32-step idle | 05-01/1–3 | COVERED |
| REQ | LIFE-01 | Complete live/profile/fault/future-reset preservation including all allocation failures | 05-01/2; 05-02/1 | COVERED |
| REQ | LIFE-02 | Source-free ownership, cross-format replacement, noallocation reset and independence | 05-01/2; 05-02/1 | COVERED |
| REQ | ELF-01 | Bounded ELF32/MSB/EM_PPC/ET_EXEC PT_LOAD and zero tails | 05-01/1–2 | COVERED |
| REQ | ELF-02 | No section dereference; only known harmless PH metadata ignored | 05-01/1–2 | COVERED |
| REQ | ELF-03 | Identity/structure/ranges/paddr/flags/align/overlap/full-entry refusal | 05-01/1–2 | COVERED |
| REQ | SAFE-04 |32MiB/32PH/18DOL/24MiB caps before unsafe arithmetic/pointers/allocation; no I/O | 05-01/1–2 | COVERED |
| REQ | SAFE-05 | Deterministic every allocation failure, untouched outputs/state/reset, private controls | 05-02/1–2 | COVERED |
| REQ | TEST-05 | Exact positive/negative inventory, two capped campaigns, normal and real ASan/UBSan | 05-01/2–3; 05-02/1–2 | COVERED |
| REQ | TEST-06 | Wrong independent words/maps/results, short budget, missing fixture/output, provenance refusal | 05-01/3 | COVERED |
| CONTEXT | D-01 | Add ELF bit1024, preserve actual homebrew direct-entry mask/synthetic7 and old values | 05-01/1 | COVERED |
| CONTEXT | D-02 | Exact selected ELF identity/header/table/count | 05-01/1–2 | COVERED |
| CONTEXT | D-03 | Cached vaddr/accepted paddr, filesz/memsz/flags/alignment/overlap/entry | 05-01/1–2 | COVERED |
| CONTEXT | D-04 | Ignore SHT and known PH metadata, reject others, explicit empty load/tails | 05-01/1–2 | COVERED |
| CONTEXT | D-05 | Fixed caps/full validation/ownership before commit, unchanged DOL | 05-01/1–2; 05-02/1 | COVERED |
| CONTEXT | D-06 | Unchanged original mnemonic/DOL; exact independent two-segment ELF layout | 05-01/1,3 | COVERED |
| CONTEXT | D-07 | Independent21/21,32steps, zero startup/fill, wrong/missing/provenance controls | 05-01/1–3 | COVERED |
| CONTEXT | D-08 | Actual-source private allocation variant, all sites/states, zeroallocation reset/inspect | 05-02/1–2 | COVERED |
| CONTEXT | D-09 | Explicit matrices, bounded seeded campaigns, ownership/isolation/all sticky faults | 05-01/2; 05-02/1 | COVERED |
| CONTEXT | D-10 | Exact canonical/package reports/freshness, test exclusion, no duplicate proof | 05-01/3; 05-02/2 | COVERED |
| RESEARCH | Existing ELF seam | gc_plan_add/gc_plan_entry and prepare_homebrew/reset, format-free CPU | 05-01/1–2 | COVERED |
| RESEARCH | Private failure mechanism | Same production sources, private macro/counter, normal build excluded | 05-02/1–2 | COVERED |
| RESEARCH | Zeroallocation observation | Direct counter evidence for reset/inspect and armed-failure control | 05-02/1 | COVERED |
| RESEARCH | Exact validation | Both native variants actually instrumented, report/inventory negatives/freshness | 05-01/3; 05-02/2 | COVERED |
| PATTERNS | Test reuse | Existing full-state helper extracted and shared rather than copied loader/state machinery | 05-01/1–2; 05-02/1 | COVERED |

## Raw edge-probe dispositions

05-EDGE-PROBE.json remains unchanged: fifteen unresolved rows, seven unclassified. The following are concrete planned dispositions. Unclassified rows remain flagged assumptions, not retrospectively assigned invented categories or resolved statuses. Evidence remains pending.

| Raw row | Retained classification | Planned disposition and verification |
|---------|-------------------------|--------------------------------------|
| FIX-01 | unclassified | Flagged assumption: project source/stdlib reproducibility and independent expected ancestry require both product hashes, unchanged DOL bytes, literal ELF map/word checks and targeted provenance negatives (05-01/1,3). No external producer rights/interoperability inferred. |
| FIX-02 idempotency | idempotency | Repeated reset/re-execution from owned bytes yields identical startup/results; bounded idle does not invent completion. elf_semantics/homebrew_cross_format and alloc_reset_inspection. |
| FIX-02 concurrency | concurrency | Same-instance calls remain synchronous/caller-serialized; interleaved independent instances reproduce independent semantics, with no interruption/cancellation claim. homebrew_cross_format/alloc_isolation. |
| LIFE-01 | unclassified | Flagged assumption: refusal preservation includes complete RAM/regs/profile/sticky stop/word and future reset, for parser and every candidate allocation failure. homebrew_fault_refusal/alloc_replacement. |
| LIFE-02 | unclassified | Flagged assumption: owned accepted content survives source mutation/free, both replacement directions and noallocation reset; use real counter and two-instance checks. homebrew_cross_format/alloc_reset_inspection/alloc_isolation. |
| ELF-01 concurrency | concurrency | No concurrent same-instance access promised; normal/private target isolation and independent-machine interleaving prove the supported contract. elf_semantics/homebrew_cross_format/alloc_isolation. |
| ELF-02 | unclassified | Flagged assumption: ignoring SHT/known PH metadata means never following those pointers even when invalid; unknown mechanisms refuse. elf_metadata targets those exact cases. |
| ELF-03 concurrency | concurrency | ELF refusal is atomic at serialized API boundary for both prior formats/states, without reentrancy/cancellation guarantees. homebrew_fault_refusal/alloc_replacement. |
| SAFE-04 | unclassified | Flagged assumption: resource limits are enforced before pointer/allocation, not just documented. elf_identity_tables/elf_segments, retained DOL bounds, counted refusal paths and capped campaigns establish evidence. |
| SAFE-05 adjacency | adjacency | Allocation indices1..N each fail; N+1 succeeds. Also retain range-adjacency acceptance versus equal/overlapping-memory refusal in elf_segments. |
| SAFE-05 empty | empty | Invalid/NULL/empty container arguments refuse without ownership allocation; non-NULL output sentinel survives. Empty PH count refuses; empty PT_LOAD only both sizes0 ignores other fields. alloc_constructor/elf_identity_tables/elf_metadata. |
| SAFE-05 ordering | ordering | Fixed actual ownership order and every failure index checked; PH reorder preserves independent map, overlap is rejected irrespective of order. alloc_constructor/alloc_replacement/elf_segments. |
| SAFE-05 concurrency | concurrency | Private deterministic controls apply only serialized test variant; independent live-machine effects are checked, no production-global/concurrent fault policy. alloc_isolation and exclusion controls. |
| TEST-05 | unclassified | Flagged assumption: positive/negative cases and both seeded campaigns actually run in normal and ASan builds. Exact four CTest reports, positive counts and normal/private compile/link instrumentation required. |
| TEST-06 | unclassified | Flagged assumption: controls reject the intended wrong result rather than arbitrary failure. Format-specific marker/status, wrong word/map/golden, missing output and contradictory stable metadata tested read-only (05-01/3). |

## Scope exclusions

Installed/relocated execution of the new routes, full milestone package qualification and CI/qualification requirements remain phase6 (TEST-07/PKG-04/PKG-05/DOC-02). Existing package source/artifact freshness and synthetic consumer proof are maintained now to prevent stale baseline passes; they do not prove new-route consumption. External producers, C/EABI/libogc, aliases/MMU/cache, devices, boot, hardware/cycle correctness, hosted runs, license/publication and later milestones remain excluded. No in-phase source item is missing.
