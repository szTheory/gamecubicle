# Walking Skeleton — GameCubicle

**Phase:** 1 — Original guest through the native API  
**Generated:** 2026-11-09  
**Status:** Planned architecture; execution evidence pending.

## Capability to Prove End-to-End

A C developer reproduces the original synthetic guest, executes it through the public native API, and inspects independently expected registers and guest-written RAM.

The stack is an independent C caller → public header/library → deterministic C machine → guest register/RAM result. This native headless application has no database, graphical UI, authentication or deployment service. Their web-skeleton roles are fulfilled by actual guest RAM writes/reads, API calls and the local full-stack check.

## Architectural Decisions

| Decision | Choice | Rationale and limits |
|---|---|---|
| Core | Portable explicit C17, single-threaded interpreter | Deterministic correctness baseline; no runtime third-party package. |
| Interface | Opaque machine with copied image/state, bounded advance, copied inspection outputs | Keeps ownership and guest execution independent of host services. No published ABI promise yet. |
| Data | 4096 RAM bytes at 0x10000; original thirteen-word BE image | Versioned synthetic-integer-1, zero initial GPR/CR, entry 0x10000 and completion 0x10034. No retail initial-state claim. |
| Work/time | At most 4096 retired instructions per call | Finite work, zero/excessive semantics and exact progress; no hardware-cycle or real-time guarantee. |
| Guest generation | Standard-library Python literal generator in tools/check.py | Tracked original word source; generated binary/header in build directory; independent 15/28 expectations in C tests. |
| Build and local run | CMake/CTest Release, python3 tools/check.py --build-dir build | One canonical check with named inventory, fresh reports and active checks under NDEBUG. Floor/support claims follow actual evidence. |
| Rights/publication | Original source admission metadata; no selected project license/publication | Local implementation authority does not establish redistribution permission or release authority. |
| Directory layout | include/gamecubicle, src, tests, tools, fixtures, docs | Public seam, machine internals, independent caller, development tooling, provenance and qualification remain distinguishable. |
| LibFuturo | Fit assessment only | Current qualifying public GameCube contract/adoption remain unestablished; no shared-project edits or bridge. |

## Stack Touched in Phase 1

- [ ] Strict C17 library/build and always-on public caller checks.
- [ ] Public lifecycle/advance/inspection entry points.
- [ ] Real guest stores and inspector reads of mailbox 0x10800/0x10804.
- [ ] Original fixture executes to 0x10034 with r3=0, r4=r6=15, r7=0 and 28 retired instructions.
- [ ] Canonical local full-stack check, generation integrity, independent expected results and intentional failure controls.
- [ ] Versioned profile/provenance, tested tools, assumption ledger and fit assessment.

Unchecked boxes are pending implementation, not failed or passed test evidence. The implementation summary records actual results.

## Boundaries for Later Slices

Phase 1 makes basic inputs and every implemented instruction safe from its first slice. Phase 2 expands hostile-input/transactional refusal, machine isolation, capability reporting, external deadline and memory/UB qualification. Phase 3 proves installed/relocated consumer discovery and scoped CI/qualification. Full Gekko/FPU/paired-single, MMU/cache, hardware scheduling, boot, graphics, audio, controllers, disc, persistence and playable software remain rolling milestone candidates. Synthetic subset evidence cannot qualify them.

## Subsequent Slice Plan

- Phase 2: Trust invalid requests, independent machines and bounded failures through adversarial checks.
- Phase 3: Discover/link the installed public package from an independent relocated consumer and read the exact evidence limits.
