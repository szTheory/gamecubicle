# Requirements: GameCubicle v0.2

**Defined:** 2026-11-10
**Milestone:** Original DOL/ELF homebrew loading
**Authority:** Owner requested research fan-out, adoption of coherent recommendations,
and autonomous local execution through this milestone. No publication authority is added.
**Core value:** Run rights-cleared GameCube software faithfully through a deterministic
machine whose behavior and integration claims have reproducible evidence.

## v0.2 Requirements

### Profile and native boundary

- [x] **PROFILE-01**: An embedder can select `homebrew-flat-mem1-1`, inspect its identity, and observe a project-defined zeroed 24 MiB cached address window, zero GPR/CR initial state and validated entry PC, without implying retail startup or aliases.
- [x] **PROFILE-02**: Existing callers retain unchanged synthetic constructors, raw load, capability values, memory window and completion semantics; new explicit-format calls and appended values identify supported homebrew operations without advertising boot.

### DOL route

- [x] **DOL-01**: An embedder can load an admitted DOL's text/data bytes at declared addresses, observe zeroed BSS and begin at its declared entry through the public API.
- [x] **DOL-02**: An embedder receives refusal for truncated or out-of-bounds DOL headers/sections/BSS, conflicting destinations and entry points outside a complete file-backed text instruction.

### Original fixture and semantic evidence

- [x] **FIX-01**: A developer can reproduce an original mnemonic-source fixture with only the existing Python standard library; separately authored golden words, layout constants, source/tool/output digests, commands and local rights/oracle ancestry verify its DOL and ELF products.
- [x] **FIX-02**: A caller can observe independently predicted mailbox/register results and the skipped decoy from both containers after bounded execution, with BSS/zero-tail assertions and an ordinary budget-exhausting idle loop rather than synthetic completion.

### Ownership and lifecycle

- [x] **LIFE-01**: After any rejected homebrew replacement, a caller can observe unchanged complete RAM, registers, PC, terminal/fault state, profile and future-reset content, including parser, unsupported-subset and allocation refusals.
- [x] **LIFE-02**: A caller can modify/free input after success, replace content in an existing homebrew instance and reset repeatedly without allocation to reconstruct the owned admitted image/startup state, independently of another instance.

### Static ELF route

- [x] **ELF-01**: An embedder can load the documented ELF32 big-endian EM_PPC ET_EXEC static PT_LOAD subset, including discontiguous code/data and file-to-memory zero tails, through an explicitly selected ELF route.
- [x] **ELF-02**: A caller can rely on program headers rather than section tables: section metadata is ignored without dereferencing it, only PT_NULL/PT_NOTE/PT_PHDR metadata is ignored, and dynamic/interpreter/TLS/unknown load mechanisms are refused.
- [x] **ELF-03**: A caller receives deterministic refusal for invalid identities/header or table sizes, file/memory extents, address pairs, flags, alignment/congruence, overlaps and entries outside a complete executable file-backed instruction; documented p_vaddr placement accepts p_paddr only as zero, equal virtual or matching physical offset.

### Bounded untrusted input

- [x] **SAFE-04**: An embedder can rely on declared caps of 32 MiB input, 32 ELF program headers, 18 DOL sections and 24 MiB total mapped/loadable memory, checked before unsafe arithmetic, pointer formation, copying or allocation; no loader performs filesystem I/O.
- [x] **SAFE-05**: A developer can deterministically exercise each homebrew allocation failure and prove untouched constructor outputs/live state/reset content, with no test-only control in the installed API.

### Automated verification

- [x] **TEST-05**: A developer's canonical normal and actual ASan/UBSan checks require explicit positive/negative loader inventories and a bounded fixed-seed malformed-input campaign, retaining legacy native/harness regression and honest unsupported outcomes.
- [x] **TEST-06**: Verification rejects wrong instruction goldens, wrong container layout, wrong semantic expectations, insufficient execution, missing fixture/output and contradictory provenance; expected results do not come from the encoder, loader or emulator.
- [x] **TEST-07**: The prepared CI uses canonical local commands with distinct useful normal/sanitizer coverage and fresh stage/build counts; measured critical-path cost is reviewed without inventing hosted results or adding unmeasured caches/matrices/dependencies.

### Installed consumption and qualification

- [x] **PKG-04**: An independent copied C consumer executes both admitted containers through installed public headers/archive before and after prefix relocation, retaining actual artifact identity and wrong-prefix refusal.
- [x] **PKG-05**: Package evidence binds every new core/header/fixture/tool input and refuses stale or missing provenance/artifacts before creating a pass receipt.
- [x] **DOC-02**: A reader can reproduce the new route and distinguish project-built assembly evidence from external-toolchain/libogc interoperability, retail startup/boot, hardware/cycle correctness, device support and unexecuted hosted CI.

## Future Requirements

- Admit actual devkitPPC/compiler-produced fixtures before claiming producer interoperability or C/EABI/libogc startup.
- Expand Gekko instructions, MMU/cache, GX/VI/SI input, DSP/ARAM/audio and a playable original loop through separately selected milestones.
- Select firmware/disc, media/persistence, snapshots, host UI and performance work independently.
- Reopen LibFuturo only with a current reviewable contract that can change adoption; no shared edit is authorized.

## Out of Scope

| Feature | Reason |
|---------|--------|
| General ELF/DOL or devkitPPC compatibility | Only admitted project-built forms and the declared loader subset are evidenced |
| Dynamic linking, relocations, CRT/C/libogc services | Adds loader/runtime/CPU/device requirements beyond the original integer fixture |
| Retail boot/state, aliases/MMU/cache, hardware timing, firmware/discs | Distinct machine routes and evidence; flat direct entry proves none of them |
| Graphics/audio/input/persistence and adjacent Nintendo hardware | Rolling product work beyond this bounded loading milestone |
| Acquiring protected content or third-party source copies | Original fixture needs neither; rights remain explicit per artifact |
| Tool downloads, hosted provisioning, publication/license/release selection | Not needed for local completion; applicable authority remains separate |

## Traceability

Each selected requirement maps to exactly one phase. Supporting work in an
earlier phase does not complete an ID whose full scope is assigned later.

| Requirement | Phase | Status |
|-------------|-------|--------|
| PROFILE-01 | Phase 4 | Complete |
| PROFILE-02 | Phase 4 | Complete |
| DOL-01 | Phase 4 | Complete |
| DOL-02 | Phase 4 | Complete |
| FIX-01 | Phase 5 | Complete |
| FIX-02 | Phase 5 | Complete |
| LIFE-01 | Phase 5 | Complete |
| LIFE-02 | Phase 5 | Complete |
| ELF-01 | Phase 5 | Complete |
| ELF-02 | Phase 5 | Complete |
| ELF-03 | Phase 5 | Complete |
| SAFE-04 | Phase 5 | Complete |
| SAFE-05 | Phase 5 | Complete |
| TEST-05 | Phase 5 | Complete |
| TEST-06 | Phase 5 | Complete |
| TEST-07 | Phase 6 | Complete |
| PKG-04 | Phase 6 | Complete |
| PKG-05 | Phase 6 | Complete |
| DOC-02 | Phase 6 | Complete |

**Coverage:** 19/19 selected requirements mapped exactly once; no orphans or duplicate assignments. All selected requirements are complete after independent phase verification and cross-phase integration.

---
*Last updated: 2026-11-10 after upstream research and adversarial scope review.*
