# Phase 11 Patterns

Read-only map of the closest existing project patterns for planning Phase 11. This is not an implementation change.

| Concern | Closest existing pattern | Reuse for Phase 11 | Avoid |
|---------|-------------------------|-------------------|--------|
| Surface byte oracle | `tests/surface_api.c:25-45,74-141` literal baseline/alternate byte calculation and exact 6,144-byte reads | Keep the oracle literal; use its shared byte comparison path for negative luma/chroma mutations. | Digests or expected bytes generated from the emulator/product. |
| Tiny independent guest programs | `tests/surface_api.c:47-55,143-189` DOL envelope plus hand-word vectors | Extend with finite alias/boundary variants for the five already selected forms. | Compiler-derived expected words or new producer output. |
| Full machine state | `tests/compiled_api.c:131-155` heap-backed RAM plus registers, LR, CTR, profile and capabilities | Use one equivalent snapshot around surface refusal/continuation/reset/isolation tests. | `homebrew_support.h`'s lighter helper when LR/CTR/full terminal behavior is required. |
| Refusal and terminal stickiness | `tests/compiled_api.c:153-155,203-221,250-268` complete snapshots and positive-budget repeated advance | Add surface-specific checks for exact stop/PC/instruction, unchanged snapshot, and continuation/reset postconditions. | Treating a zero-budget call as terminal-state evidence. |
| Caller ownership and reset | `tests/surface_api.c:108-122` currently zeros a caller copy after create; `tests/compiled_api.c:223-268` tests repeated reset/refused load | Extend to surface-specific future-reset equality after source mutation and successful content replacement. | Assuming create-time copy alone proves replacement/reset ownership. |
| Instance isolation | `tests/compiled_api.c:303-333` snapshots independent machines while advancing/resetting one | Alternate baseline and changed-palette surface instances, comparing full state after each operation. | Only checking that two calls returned success. |
| Semantic failure controls | `tests/surface_controls.py:224-234` exact return/marker/stdout checks | Drive the real comparator, completion predicate and actual idle instruction fault; distinguish them by exact reason markers. | Returning success-shaped markers without executing the relevant mismatch/fault path. |
| Admission and report contract | `tests/surface_controls.py:67-177`; `tools/build_surface.py:259-362` | Add recipe and validator-hash drift, preserve stale-receipt deletion, expand exact native/control inventories. | Broad `nonzero` acceptance or schema-only in-memory controls as the sole freshness proof. |
| Current evidence enrollment | `tools/check.py:417-449,560-684`; `tools/package_check.py:57-100,231-237` | Keep test sources/artifacts fingerprinted, JUnit and report copies synchronized, and existing package freshness check authoritative. | New CTest/package lane or consumer build. |
| CI cost | `build/check-report.json:1-12`; `build-sanitizers/check-report.json:1-12` | Keep work in existing lanes; compare measured stage cost after the configured command. | Adding a cache, matrix or dependency before measuring a distinct need. |

## Instruction-specific reminders

- `rlwinm`: use one SH=31 wrapping-mask, same-register vector and one SH=0 non-wrapping mask; include Rc refusal.
- `lwzx`: test RA=0, RA=RB, RT=RA, RT=RB, unaligned effective address and exactly-outside-RAM effective address. On fault, destination and source GPRs, PC, LR, CTR, CR and all RAM stay unchanged.
- `mtctr`: distinguish SPR 9 from adjacent SPR 10, Rc=0 from Rc=1, and r0 from a nonzero source; assert CTR directly.
- BO=16 `bdnz`: test BI variation, positive and negative relative displacement, CTR=1 fallthrough, CTR=2/3 taken path and CTR=0 modulo underflow; AA/LK refusal must not decrement CTR.
- CR0/L=0 `cmpli`: use less/equal/greater unsigned operands, an immediate with bit 15 set to prove zero-extension, and BF/L/reserved-bit refusals.

The instruction interpretation and candidate literals are grounded in Phase 10's public IBM rotate/mask and assembler references; they are not a claim of GameCube hardware qualification. No protected SDK, guest build, fixture replay or external package is required.
