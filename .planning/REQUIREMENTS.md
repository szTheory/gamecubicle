# Requirements: GameCubicle v0.5 — Guest time, MMIO and VI scanout

**Defined:** 2026-11-23
**Core Value:** Run rights-cleared GameCube software faithfully through a deterministic machine whose behavior and integration claims are supported by reproducible evidence.
**Selection basis:** [v0.5 synthesis](research/v0.5-SYNTHESIS.md) and [adversarial review](research/v0.5-ADVERSARIAL.md), adopted under AUTONOMY.md. Ticks are a deterministic model of retired work, not hardware cycles; VI latch points, reset values and edge behavior not independently sourced are "project-defined" and must be labeled so.

## v0.5 Requirements

### Seams and measurement

- [x] **SEAM-01**: Memory access and profile behavior pass through internal accessors with a RAM fast path and a distinct slow path, using one profile-family predicate; all v0.1-v0.4 native, sanitizer and installed evidence passes byte-identical with no public change.
- [x] **SEAM-02**: A local manual benchmark times guest execution separately from reset on the admitted surface fixture and reports min/median of repeated samples; it is not a CI gate.
- [x] **SEAM-03**: The pinned producer is reacquired by hash/signature-checked admission and compiles the real VI guest source; the emitted instruction forms, helpers and volatile-MMIO output are recorded before any form is implemented.

### Measured compiled forms

- [x] **FORM-01**: Each form the probe shows is required (expected byte/halfword loads and stores, and any arithmetic/XER-carry forms) has independent hand-word vectors covering operands, aliasing, address edges and unsupported variants preserving faulting-instruction state.
- [x] **FORM-02**: If the probe exceeds the agreed cut (about ten new forms, FPU or compiler-runtime helpers), the guest source is constrained first; if still over, scanout requirements move to the next milestone with the roadmap updated.

### Guest time

- [x] **TIME-01**: A new additive profile provides a u64 model tick count, a fixed versioned ticks-per-retirement constant (K<=3) and `gc_read_guest_time`; `gc_advance`, `GC_MAX_BUDGET` and existing profiles are unchanged.
- [x] **TIME-02**: Guest-readable time base (`mftb`/TBL/TBU) reads the model clock, with closed-form expected values and 32-bit wrap checks; results are identical across split advance budgets (1, 17, 4096).
- [x] **TIME-03**: Docs and API state that ticks are not hardware cycles and carry a model version; no claim of compute margin or timing accuracy is made.

### Address windows and MMIO

- [x] **MMIO-01**: The new profile maps cached 0x80000000 and uncached 0xC0000000 aliases of RAM and a 0xCC000000 hardware window; unmapped and misaligned/wrong-width access fault with the existing fault semantics, and the flat profile still faults at 0xCC000000.
- [x] **MMIO-02**: `GC_CAP_GUEST_TIME` (2048) and `GC_CAP_MMIO` (4096) are set only on the new profile; existing capability values (synthetic 7, homebrew 1543) are unchanged.

### Video interface

- [x] **VI-01**: Guest-programmed VI registers (timing, display configuration, XFB addresses) read and write with a literal register table whose layout facts cite a second independent source beyond the community register document, and are re-expressed in project names and words.
- [x] **VI-02**: DPV/DI polling advances with model time: NTSC field and frame counts match closed-form arithmetic (525 half-lines, 59.94 Hz anchor) and are split-invariant; at most one VI deadline fires per advance call.
- [x] **VI-03**: At field end the machine latches a copy of the guest-programmed XFB (project-defined latch point); guest misprogramming (zero, out-of-range, overflowing extents) yields a flagged blank frame, never an API error or host out-of-bounds access.

### Frame API

- [x] **FRAME-01**: `gc_query_video` and `gc_read_video` copy raw YUYV into a caller buffer; a short buffer returns `GC_BUFFER_TOO_SMALL` with required bytes and writes no pixels, no frame yet returns `GC_NO_FRAME`, and refusals preserve outputs and state.
- [x] **FRAME-02**: `GC_CAP_VIDEO` is set statically only for the VI profile and its documentation says XFB scanout, not GX/EFB, calibrated color or hardware timing; the core performs no color conversion.

### Original guest and consumer

- [x] **GUEST-01**: An original freestanding C guest, admitted with source, recipe, producer, product and independent oracle ancestry, programs VI and double-buffers across at least three frames driven by DI/DPV polling, with no libogc, SDK or protected content.
- [x] **GUEST-02**: Native tests compare every raw pixel of each flipped frame against a literal independent oracle, including a tearing/wrong-buffer control and a wrong-expected-byte control.

### Verification and packaging

- [x] **PKG-01**: The same two installed/relocated consumer builds execute the exact VI fixture through the installed header/archive, read frames through the VI API and compare all bytes; legacy routes and goldens are unchanged.
- [x] **PKG-02**: Canonical offline normal and actual ASan/UBSan checks include named inventories, allocation-failure coverage for the third profile, MMIO/VI write-stream fuzz seams and split-invariance properties without rebuilding the guest; native cost grows by at most 8 s and total stays under 60 s locally.
- [x] **PKG-03**: Qualification, profile docs and `docs/libfuturo-fit.md` state exact limits (no interrupts, SI, audio, GX/EFB, PAL, hardware timing or color calibration) and refresh LibFuturo's current input-contract gaps.

## v2 / Future Requirements

- **SI-01..**: Four-port SI standard-pad input and rumble output through the MMIO seam (v0.6 candidate).
- **GX-01..**: GX FIFO clear and EFB-to-XFB copy with an independent encode oracle (v0.7 candidate).
- Interrupts/exceptions, DEC/mtspr, general event queue, BAT/MMU/cache, FPU/paired-single, audio/ARAM, PAL, per-half-line scanout, PPM export, firmware/disc boot.

## Out of Scope

| Feature | Reason |
|---------|--------|
| Interrupts, exception delivery, MSR/rfi, DEC writes | No device needs them for polling homebrew; large MMU/cache questions |
| SI pad input, audio, DSP, ARAM, EXI, DI/disc | Separate observable boundaries and their own oracles |
| GX FIFO, EFB, rasterization, `GC_CAP_INPUT` | Needs VI first and an independent encode oracle |
| libogc linking, retail boot, SDK material | Protected/broad runtime; rights and scope gates |
| Core color conversion, PPM export, PAL/other regions | Host policy or stretch; no independent hardware oracle |
| General event queue, computed-goto, decode cache, JIT | Premature; one VI deadline suffices and measured need is absent |
| CI benchmark gate, compile-only pre-gate, new matrix/cache/dependency | Adversarial review: no measured value; keep two consumer builds |
| License, visibility, publication, physical testing | Separate owner authority gates |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SEAM-01 | Phase 13 | Complete |
| SEAM-02 | Phase 13 | Complete |
| SEAM-03 | Phase 13 | Complete |
| FORM-01 | Phase 13 | Complete |
| FORM-02 | Phase 13 | Complete |
| TIME-01 | Phase 14 | Complete |
| TIME-02 | Phase 14 | Complete |
| TIME-03 | Phase 14 | Complete |
| MMIO-01 | Phase 14 | Complete |
| MMIO-02 | Phase 14 | Complete |
| VI-01 | Phase 14 | Complete |
| VI-02 | Phase 14 | Complete |
| VI-03 | Phase 15 | Complete |
| FRAME-01 | Phase 15 | Complete |
| FRAME-02 | Phase 15 | Complete |
| GUEST-01 | Phase 15 | Complete |
| GUEST-02 | Phase 15 | Complete |
| PKG-01 | Phase 15 | Complete |
| PKG-02 | Phase 15 | Complete |
| PKG-03 | Phase 15 | Complete |

**Coverage:**
- v0.5 requirements: 20 total
- Mapped to phases: 20 (Phase 13: 5, Phase 14: 7, Phase 15: 8)
- Unmapped: 0 ✓
- FORM-02 fallback: if triggered, VI-03, FRAME-01..02, GUEST-01..02, PKG-01 move to the next milestone and PKG-02/PKG-03 shrink to the Phase 13-14 scope

---
*Requirements defined: 2026-11-23*
*Last updated: 2026-11-23 after roadmap creation (traceability filled)*
