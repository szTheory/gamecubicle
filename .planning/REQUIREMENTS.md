# Requirements: GameCubicle v0.6 — SI standard-pad input and rumble

**Defined:** 2026-12-01
**Core Value:** Run rights-cleared GameCube software faithfully through a deterministic machine whose behavior and integration claims are supported by reproducible evidence.
**Selection basis:** [v0.6 synthesis](research/v0.6-SYNTHESIS.md) and [adversarial review](research/v0.6-ADVERSARIAL.md), adopted under AUTONOMY.md. Ticks remain a deterministic model of retired work, never hardware cycles. SI behavior that no cited source fixes, or that rests on one source, is "project-defined" and "hardware-unverified" and must be labeled so. This milestone is framed as a host-capability milestone (four ports, analog, clicks, rumble, replay), not as playable software.

## v0.6 Requirements

### Seams, probe and cost

- [x] **SEAM-01**: The pinned producer compiles the real final SI guest source (reacquired by hash/signature-checked admission) and the emitted forms, helpers and volatile-MMIO output are recorded before SI register code is written; the cut is at most 6 new forms and at most 5 semantic ones, with the source constrained first (shifts/masks, no multiply, no signed or 64-bit math).
- [x] **SEAM-02**: If the probe exceeds the cut after constraining the source, the compiled guest, consumer route and their requirements move to v0.7 with the roadmap updated; phases keep a hand-assembled word-vector host double as the evidence for the SI device.
- [x] **SEAM-03**: MMIO dispatch is a region table replacing the VI-hardwired hardware accessors, with a profile-descriptor `input` flag for the new profile; `homebrew-vi-1`, flat and synthetic behavior, capability sums (7719, 1543, 7) and all v0.1-v0.5 evidence pass byte-identical, including the `0xCC006400` fault on `homebrew-vi-1`.
- [x] **SEAM-04**: The canonical check runs ctest in parallel bounded at `min(4, cpu_count)` with a `GC_CTEST_SERIAL=1` fallback, with three consecutive green runs per lane, and one batched `tools/check.py` edit with one admission; mutant campaigns never count a timeout as a detection.

### SI device

- [x] **SI-01**: A new additive profile `homebrew-si-1` (`GC_PROFILE_HOMEBREW_SI`) adds `GC_CAP_INPUT` (16) for capability sum 7735 and exposes an SI register file whose aligned 32-bit reads and writes follow a literal register table; other widths, misalignment and holes fault with no state change.
- [x] **SI-02**: Standard-pad commands 0x00 (ID), 0x40 with analog mode 3 and 0x41 (origin) return the documented byte layouts for each port; unknown commands and non-mode-3 0x40 mode bytes give a distinct documented no-response; a disconnected port reports no-response with the error flags set.
- [x] **SI-03**: INBUFH/INBUFL reads, the H-read lock until the L read (polls during the lock deferred, never torn), RDST and TCINT status, and write-1-to-clear behavior match the oracle; TCINTMSK/RDSTINTMSK are stored-only registers that compute no interrupt line; manual SICOMCSR transfers complete synchronously at TSTART with TCINT reading 1 after the store.

### Poll scheduling and sampling

- [x] **POLL-01**: Polls are evaluated inside VI boundary processing: SIPOLL (X, EN, VBCPY) latches at field start, the first poll lands 15 half-lines of the latched width after field start and then every 2X half-lines, X below 7 clamps or disables, a field of 15 half-lines or fewer polls nothing, and the one-boundary-per-call static assertion is kept.
- [x] **POLL-02**: The single sampling rule holds: the poll instant copies the host store into INBUF and sets RDST, a manual transfer samples the store at the TSTART store, no other path reads it, and a set made after tick T is seen only by polls at ticks greater than T; poll results are written at the poll tick, never lazily at read time.
- [x] **POLL-03**: Poll schedule, results and rumble delivery are identical across advance partitions that contain the input set ticks (budgets 1, 17, 4096 and a randomized partition), are checked at nominal and at reprogrammed (HLW 342, short field) VI timing, and a wrong-split control that moves a set by one call fails.

### Host API

- [x] **PAD-01**: `gc_set_pad_port` and the `gc_pad_port` struct (device NONE or STANDARD, wire button bits in project names, int8 stick offsets from neutral, analog triggers independent of L/R click bits) validate exact `struct_size`, port below `GC_PAD_PORTS` and reserved bits, update the host store immediately between calls, and refuse invalid input with no state change and no new `gc_status`.
- [x] **PAD-02**: `gc_read_pad_output` reports per-port motor level (stop, run, stop-hard), a generation counter and the change tick; it updates only when a poll or transfer carrying command 0x40 on an attached port delivers the motor field, is cleared by NONE and reset, keeps the last level after a fault, and refusals preserve poisoned outputs.
- [x] **PAD-03**: Create starts with all four ports NONE; reset and successful load keep attached pads and clear all SI state and rumble; failed operations change nothing; four ports differ simultaneously with no cross-port leakage; allocation counts after create are unchanged and a private SI state-hash seam is part of every refusal test.

### Independent oracle

- [x] **ORACLE-01**: `tools/si_reference.py`, stdlib-only with no code shared with the C, holds literal tables for the register map, bit fields, mode-3 layout, commands and no-response markers, ID/origin, motor encodings and button map, each tagged with two or more sources; source conflicts (RDST polarity, INBUF lock, SIEXILK bit, stick range, poll Y unit, SICOMCSR channel bits) are logged, never silently resolved.
- [x] **ORACLE-02**: The Python guest model is authored from the guest source's comment algorithm before the emulator implementation by a separate plan; every single-source or project-defined item (first-poll offset and cadence, RDST polarity, INBUF lock, origin, ID third byte, click threshold, NOREP timeout, transfer latency) is labeled "spec-derived, hardware-unverified" in the oracle, docs and qualification, with a source-reading log and license retrieval dates (libogc, libjoybus, YAGCD terms; Dolphin read for facts only).

### Original guest and consumer

- [x] **GUEST-01**: An original freestanding C guest, admitted with source, recipe, producer, product and independent oracle ancestry (no libogc, SDK or protected content), polls four ports through raw SI registers, moves and recolors pixels in the double-buffered VI XFB from the input, and drives rumble.
- [x] **GUEST-02**: Native tests compare every raw pixel of each scanned-out field and the rumble output against a literal tape for scripted inputs (neutral, corner deflections, analog trigger 0x80 with click clear and analog 0 with click set, all buttons, four ports differing, a disconnect held across a field), with wrong-expected-byte, wrong-port, swapped trigger-click and byte-swapped-word controls.

### Packaging and qualification

- [x] **PKG-01**: The same two installed/relocated consumer builds gain a `--pad` route that replays the literal input tape through the installed header/archive, reads video and rumble through the public API, and compares all bytes, including reset-keeps-pads, replay under three partitions plus a wrong-split control, a refusal matrix and a TSTART/TCINT control; legacy routes and goldens are unchanged and no third consumer build exists.
- [x] **PKG-02**: Canonical offline normal and actual ASan/UBSan checks include named SI inventories, third-to-fourth-profile allocation-failure coverage, one seeded SI write-stream fuzz plus controls, a planted-mutant campaign (latch point, `>=` versus `>`, port stride, stick X/Y swap, trigger versus click, rumble polarity, write-1-to-clear, region fall-through) with an unmutated control, and split-invariance properties without rebuilding the guest; lane totals stay at or under a freshly measured pre-change baseline plus 8 s, measured as interleaved minima of at least five runs with load recorded.
- [x] **PKG-03**: Public documents state exact limits and a deviations page (no interrupts, audio, GX/EFB, PAL, hardware timing, transfer latency, TSTART never busy, libogc `PAD_Init`), record a first-contact list of what libogc `PAD_Init` needs and v0.6 lacks, refresh the LibFuturo input-contract gaps, and commit that v0.7 re-runs the same guest behavior under interrupt delivery.

### Folded verification debt

- [x] **DEBT-01**: The false phrase "no interrupts, SI, audio or PAL" is reworded everywhere in one commit; `docs/libfuturo-fit.md` gains a mechanical phrase gate; the installed consumer calls `gc_read_guest_time`; and the SI probe self-test is enrolled in the canonical check while the producer self-test stays manual.

## v2 / Future Requirements

- **INT-01..**: Interrupt/exception substrate (PI cause/mask, external interrupt, decrementer, MSR/rfi, mtspr/mfspr) with VI and SI delivery, and the libogc VI offset 0x6C hole (v0.7 candidate).
- **AI-01..**: AI DMA audio without DSP execution, lazy closed-form AI clock (v0.8 candidate).
- **GX-01..**: GX FIFO clear and EFB-to-XFB copy; RGB-to-YUV encode labeled project-defined (v0.9 candidate).
- Analog modes 0-2 and 4, command 0x42 calibration, non-standard SI devices, `gc_read_pad_port`, a tick-stamped input queue, `gc_advance_to_field_end`, PPM export, a bench workload, libogc boot, LibFuturo/libretro bridges, firmware/disc boot, snapshots.

## Out of Scope

| Feature | Reason |
|---------|--------|
| SI/PI interrupt delivery | Needs the exception substrate; v0.7 owns it |
| Physical controllers, calibration, mapping, dead zones | Host policy, outside the core and hardware gate |
| libogc `PAD_Init`/`ScanPads` execution | Needs interrupts, decrementer alarms, SIEXILK, VI 0x6C and low memory |
| Non-standard devices (keyboard, bongos, WaveBird, GBA link) | Outside baseline standard-pad scope |
| Verbatim register tables from YAGCD, libogc or Dolphin | Rights: facts only in project names and layout |
| Hardware timing or latency claims | Ticks are a model; transfer latency and poll schedule are project-defined |
| Publication, license, visibility, remote CI, physical testing | Separate authority gates |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| SEAM-01 | Phase 16 | Complete |
| SEAM-02 | Phase 16 | Complete |
| SEAM-03 | Phase 16 | Complete |
| SEAM-04 | Phase 16 | Complete |
| SI-01 | Phase 16 | Complete |
| SI-02 | Phase 16 | Complete |
| SI-03 | Phase 16 | Complete |
| ORACLE-01 | Phase 16 | Complete |
| POLL-01 | Phase 17 | Complete |
| POLL-02 | Phase 17 | Complete |
| POLL-03 | Phase 17 | Complete |
| PAD-01 | Phase 17 | Complete |
| PAD-02 | Phase 17 | Complete |
| PAD-03 | Phase 17 | Complete |
| ORACLE-02 | Phase 18 | Complete |
| GUEST-01 | Phase 18 | Complete |
| GUEST-02 | Phase 18 | Complete |
| PKG-01 | Phase 18 | Complete |
| PKG-02 | Phase 18 | Complete |
| PKG-03 | Phase 18 | Complete |
| DEBT-01 | Phase 18 | Complete |

**Coverage:**
- v0.6 requirements: 21 total
- Mapped to phases: 21 (Phase 16: 8, Phase 17: 6, Phase 18: 7)
- Unmapped: 0

Notes: ORACLE-02 is owned by Phase 18 (labeling, source-reading log and qualification close
there), but its model-first rule is a Phase 17 plan-ordering constraint (the Python guest model
precedes the poll code). If the SEAM-02 fallback fires, GUEST-01, GUEST-02 and PKG-01 move to v0.7
with the roadmap updated.

---
*Requirements defined: 2026-12-01*
*Last updated: 2026-12-01 after roadmap creation (traceability mapped to phases 16-18)*
