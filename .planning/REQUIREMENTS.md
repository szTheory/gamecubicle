# Requirements: GameCubicle v0.3

**Defined:** 2026-11-10
**Milestone:** Compiler-built homebrew execution
**Core value:** Rights-cleared GameCube software through a deterministic machine with reproducible integration evidence.

## Selected Requirements

### Producer and meaningful compiled execution

- [x] **PRODUCER-01**: A developer can explicitly rebuild the original fixture using a pinned, verified external Zig compiler/assembler/linker distribution and byte-compare the exact admitted ELF without rewriting admission.
- [x] **PRODUCER-02**: A reviewer can inspect strict source/startup/linker/recipe/tool/archive/product identities, actual linked symbol/runtime inventory, separate rights dispositions and independent oracle ancestry; offline checks reject drift and missing inputs.
- [x] **COMPILED-01**: An embedder can load a real externally linked ELF32 BE PowerPC executable through the existing native homebrew route and obtain a literal independently predicted result from volatile runtime input.
- [x] **COMPILED-02**: The admitted guest establishes its own aligned nonoverlapping stack and executes a compiler-generated C caller-to-noinline-callee path with stack use, return and post-call work, then a bounded ordinary idle loop.

### Measured CPU behavior and state boundaries

- [x] **CPU-01**: A homebrew caller can execute only the additional measured PPC750 instruction forms needed by the admitted guest, including deterministic LR/call/return behavior, while historical synthetic forms and refusals remain intact.
- [x] **CPU-02**: An embedder can observe independently specified instruction/branch/link/stack results and exact whole-instruction retirement, including invalid-form and memory-fault destination/PC preservation.
- [x] **STATE-01**: An embedder can reset after partial or terminal compiled execution to identical owned ELF startup, including new CPU state, and obtain the same semantic result after caller input destruction.
- [x] **STATE-02**: A refused load, unsupported instruction, invalid argument or fault preserves its documented live/output/future-reset state; new CPU state does not leak between instances or profiles.
- [x] **EVIDENCE-01**: The canonical normal and actual ASan/UBSan gates require exact compiled/architecture case inventories and specific wrong-result, short-budget, missing/stale product/provenance/report failure controls without toolchain downloads or automatic re-admission.

### Installed adoption and honest qualification

- [x] **ADOPTER-01**: An independent C consumer opens an exact admitted caller-owned compiled ELF outside source/build/install trees and verifies runtime result and reset through the actual installed archive/header before and after relocation.
- [x] **ADOPTER-02**: Package proof binds all new current sources, admitted bytes and executed reports; stale/missing fixtures and wrong package selection fail specifically and remove prior pass receipts while retaining the existing two-consumer-build structure.
- [x] **QUALIFY-01**: A developer can follow self-contained public reproduction/qualification documentation distinguishing exact-fixture compiler evidence, offline regression and explicit producer rebuilding from general EABI/libogc, hardware and hosted CI claims; measured local cost and residual limits are recorded.

## Future Requirements

Broader devkitPPC/GCC and libogc startup; expanded integer/FPU/paired-single/system behavior;
GX/VI/SI and playable original software; DSP/AI/ARAM; separate lawful firmware/disc boot;
media durability and snapshots; actual LibFuturo adoption through an installed consumer.
These remain rolling candidates, with no authorization beyond this selected milestone.

## Out of Scope

General EABI, CRT/libc/libogc, arbitrary compiler output, DOL conversion, new boot profiles,
retail firmware/discs, hardware/cycle accuracy, devices, physical testing, sibling edits,
remote provisioning, visibility/license selection, publication and releases. A checked-in
small original ELF is local validation input, not a grant of redistribution rights.

## Traceability

| Requirement | Phase | Status |
|---|---|---|
| PRODUCER-01 | Phase 7 | Complete |
| PRODUCER-02 | Phase 7 | Complete |
| COMPILED-01 | Phase 7 | Complete |
| COMPILED-02 | Phase 7 | Complete |
| CPU-01 | Phase 7 | Complete |
| CPU-02 | Phase 8 | Complete |
| STATE-01 | Phase 8 | Complete |
| STATE-02 | Phase 8 | Complete |
| EVIDENCE-01 | Phase 8 | Complete |
| ADOPTER-01 | Phase 9 | Complete |
| ADOPTER-02 | Phase 9 | Complete |
| QUALIFY-01 | Phase 9 | Complete |

All 12 selected requirements map to exactly one phase. Source: owner-selected milestone,
focused upstream research and adversarial dispositions in `research/v0.3-*.md`.
