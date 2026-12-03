# Requirements: GameCubicle v0.7 — Interrupt/exception substrate

**Defined:** 2026-12-02
**Core Value:** Run rights-cleared GameCube software faithfully through a deterministic machine whose behavior and integration claims are supported by reproducible evidence.
**Selection basis:** [v0.7 synthesis](research/v0.7-SYNTHESIS.md) and [adversarial review](research/v0.7-ADVERSARIAL.md), adopted under AUTONOMY.md. Hardware facts rest on 750-family manuals ("Gekko equals 750" is inference); single-source or conflicting items are "project-defined" and "hardware-unverified" and must be labeled so. This is an exception substrate for the machine, not a boot, libogc or retail-compatibility claim. Ticks remain a model, never hardware cycles.

## v0.7 Requirements

### Gate and admission (phase 19, first)

- [x] **GATE-01**: The red canonical gate is repaired first: the archived `16-GATE-DECISION.md` path is repointed in `tools/check.py`, `tools/build_si.py`, `tools/probe_si.py` and `CMakeLists.txt`, a `--preflight` path-existence check finishes in seconds, and both canonical lanes run green before other v0.7 work; LESSONS gains a rule to run the canonical gate after any archive commit.
- [x] **GATE-02**: One monotone batched `tools/check.py` admission closes the v0.6 debt without needing a fourth edit: the closed v0.6 stage prefix is embedded (WR-02), the SI proof hook payload is parsed (`status == "passed"`, `guest_producer_invocations == 0`, IN-03), and new private seams are enrolled; the per-mutant primary-case check, the bclr BO12/rlwimi/stwux mutants and consumer-counter controls live outside the gate in the mutant harness and tests.

### Probe and fallback

- [x] **PROBE-01**: The real final ISR guest is compiled by the pinned producer and probed first with a counting rule frozen at the v0.6 close revision: at most 5 semantic and 6 total new forms, at most 4 declared asm semantic forms; all privileged instructions live in the admitted assembly start file with vector sections, and the C source stays asm-free.
- [x] **PROBE-02**: If the probe exceeds the cut after constraining the source, a hand-assembled double ships as the evidence and the compiled guest and its consumer route move to v0.8 with the roadmap updated; a hot-loop bench (legacy profiles, `homebrew-int-1` with EE=0, ISR guest; interleaved warm minima) runs before DEC lands, and DEC moves to phase 20 if it fails.

### CPU exception substrate

- [x] **CPU-01**: A new additive profile `homebrew-int-1` (id 4) adds `GC_CAP_INTERRUPT` (8192) for capability sum 15927 while `homebrew-si-1`, `homebrew-vi-1`, flat and synthetic behavior, sums 7735/7719/1543/7 and all v0.1-v0.6 evidence stay byte-identical.
- [x] **CPU-02**: MSR, SRR0, SRR1 with mtmsr, mfmsr, rfi, mtspr and mfspr (SRR0/SRR1/DEC; DEC forms move to Phase 20 with CPU-04, the SRR0/SRR1 half is complete in Phase 19) follow the sourced masks (entry SRR1 0x87C0FFFF, MSR clear 0x4EF36, rfi 0xFF73); MSR bits PR, POW, SE, BE, IP, ILE and LE are refused before mutation; IR, DR and FP are stored inert; SPRG is out of scope.
- [x] **CPU-03**: External (0x500) and decrementer (0x900) exceptions are the only guest-vectored interrupts (the 0x900 entry and external-before-decrementer priority move to Phase 20; the 0x500 half is complete in Phase 19); delivery happens before each instruction fetch as a pure function of state with EE set, external before decrementer, SRR0 pointing at the next instruction, and entry costing zero ticks and zero retired instructions; all other faults remain sticky host stops with unchanged state.
- [x] **CPU-04**: DEC and time base share the 1-per-12-ticks model clock; DEC is a closed-form anchor with one latched request that a DEC write does not cancel, no second slicing deadline, a test time rebase that also rebases the anchor, and a labeled deviation for the refused sign-bit write.
- [x] **CPU-05**: Delivery is split-invariant: partitions that cut at the boundary-reaching instruction, the EE-enable instruction, rfi and the DEC-deadline instruction (the DEC-deadline cut moves to Phase 20) plus a one-instruction partition agree, the one-boundary-per-call static assertion still holds, and an unacknowledged-source storm is bounded by the retire budget.

### Devices and lines

- [x] **PI-01**: PI cause (0xCC003000) and mask (0xCC003004) are 32-bit-only region rows on the new profile with SI bit 0x8 and VI bit 0x100, read-only derived mirrors with project-defined write semantics; the external line is (cause & mask) != 0 as a derived level and the decrementer is the only latched request.
- [x] **PI-02**: The VI line is the OR over DI0-DI3 of (status & enable) and the SI line is (RDST & mask) or (TCINT & mask), each computed from existing device state with no new queue; INT status sets regardless of enable and clears per the cited protocol; single-source and conflicting items (cause write semantics, bit 16, DI target width) are labeled.
- [x] **VI-01**: VI offset 0x6C closes as a stored 16-bit register (mask 0x0001, reset 0, no timing effect) on the new profile with the Dolphin-versus-libogc reset conflict recorded, and no change on legacy profiles.

### Public surface and lifecycle

- [x] **API-01**: `gc_read_interrupt_state` returns a frozen 56-byte read-only struct (exact size, capability checked before the size field, whole struct written) with MSR, SRR0, SRR1, DEC, PI cause and mask, pending bits and taken counters; no host injection API and no new `gc_stop` value; it is kept only with named consumers (native tests and the installed `--irq` route).
- [x] **API-02**: One `intr_reset()` serves reset and load: failed operations leave the private state hash identical, successful load equals reset, pads are kept, allocation counts after create are unchanged and four-profile (now five) allocation-failure coverage passes under normal and actual ASan/UBSan.

### Oracle and ISR guest

- [x] **ORACLE-01**: `tools/irq_reference.py` (stdlib-only, no shared code) is authored from the manual tables and the guest-source comment algorithm, not from the research reports, simulates DEC per time-base tick, derives lines per event, carries hand-computed DEC literals and labels every project-defined rule; its commit strictly precedes the first implementation commit.
- [x] **GUEST-01**: An original ISR guest (admitted with source, recipe, producer, product and independent ancestry) acknowledges SI with a PI-mask store and VI with exact constant DI stores, owns the XFB flip, uses a DEC timeout in place of the busy-wait limit, and reproduces the v0.6 pixel and rumble literals; it is labeled an integration smoke, not proof of delivery semantics.
- [x] **GUEST-02**: Hand-assembled unit controls (at least 15) and planted mutants (ee_gate, vector_offset, srr0_off4, srr1_restore, rfi_no_msr, mask_polarity, edge_vs_level, dec_reload, prio_swap and others, each with a named primary case enforced per mutant inside the campaign, an unmutated control and no timeout counted as detection) carry the exception semantics, including a starved-ISR hang guard and wrong-profile refusal with unchanged state.

### Packaging and qualification

- [x] **PKG-01**: The same two installed/relocated consumer builds gain an `--irq` route replaying the same tape under ISR delivery with three partitions plus a wrong-split control, receipts carrying `irq_output` and cross-guest equality with the v0.6 guest, a per-counter negative control for consumer-reported counters, and no third build.
- [x] **PKG-02**: Canonical offline normal and actual ASan/UBSan checks include named interrupt inventories, a seeded interrupt-state fuzz with controls and split-invariance properties; the cost bound is stated as warm minima plus an explicit gated cold budget, with compile-only mutant parallelism and no new cache, dependency or matrix cell.
- [x] **PKG-03**: Public documents add `docs/homebrew-int-profile.md` and scoped narrowing of the "no interrupts" lines in the VI/SI/deviation docs (phrase gates updated in the same plan as the behavior), label every single-source or conflicting hardware item, record a corrected libogc first-contact list (no `PAD_Init`/`SYS_Init` claim; SPRG and BAT/MMU still missing), refresh the LibFuturo gaps and state that v0.8 is AI audio.

## v2 / Future Requirements

- **AI-01..**: AI DMA audio without DSP execution, lazy closed-form AI clock (v0.8 candidate).
- **GX-01..**: GX FIFO clear and EFB-to-XFB copy (v0.9 candidate).
- SPRG, other exception classes, BAT/MMU, FPU/paired-single, EXI/SRAM, DSP mailbox, libogc boot, LibFuturo/libretro bridges, snapshots.

## Out of Scope

| Feature | Reason |
|---------|--------|
| AI/DSP/audio, GX/EFB | Separate later milestones; interrupts are the prerequisite trunk |
| FPU/paired-single, BAT/MMU, SPRG | Not needed by the ISR guest; measured-form rule |
| EXI/SRAM, DSP mailbox, DI | Separate machine boundaries |
| Syscall, program, DSI/ISI exceptions, PR=1 | Would break the unsupported-is-terminal contract |
| libogc/devkitPPC admission, retail or IPL boot | No rights-cleared target yet |
| Host interrupt-injection API | Host policy; deterministic machine owns lines |
| Cycle-accurate interrupt latency | Entry cost zero is a labeled model, not hardware |
| Publication, license, release, physical testing | Separate owner gates |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| GATE-01 | Phase 19 | Complete |
| GATE-02 | Phase 19 | Complete |
| PROBE-01 | Phase 19 | Complete |
| PROBE-02 | Phase 19 | Complete |
| ORACLE-01 | Phase 19 | Complete |
| CPU-01 | Phase 19 | Complete |
| CPU-02 | Phase 19 | Complete |
| CPU-03 | Phase 19 | Complete |
| CPU-04 | Phase 20 | Complete |
| CPU-05 | Phase 19 | Complete |
| API-02 | Phase 19 | Complete |
| PI-01 | Phase 20 | Complete |
| PI-02 | Phase 20 | Complete |
| VI-01 | Phase 20 | Complete |
| API-01 | Phase 20 | Complete (native tests in Phase 20; installed --irq route reads the inspector in the initial and relocated builds, receipt shows initial_irq and relocated_irq, Phase 21 plan 21-05) |
| GUEST-01 | Phase 21 | Complete (stage 21g marker landed; plan 21-05) |
| GUEST-02 | Phase 21 | Complete (stage 21u unit controls plus stage 21m campaign: 14 planted mutants each detected by its named primary case, unmutated control passed; plan 21-06) |
| PKG-01 | Phase 21 | Complete (receipt irq_output equal to the v0.6 digests, twelve irq names, two builds; plan 21-05) |
| PKG-02 | Phase 21 | Complete (docs/qualification.md maps all 86 interrupt inventory names to test file and stage and the properties to named cases; 21-BENCH.md records warm minima 30.89 s normal and 29.20 s sanitizer inside the registered bounds, sanitizer cold 95.70 s inside its budget, campaign cold 31.45 s; the normal-lane cold run after a CMakeLists.txt edit read 99.99 s against the registered 82.17 s budget and is a reported miss waived by the owner on 2026-12-03 with the registered literal left unedited; plan 21-07) |
| PKG-03 | Phase 21 | Complete (stage 21d landed in one commit with its pin and both canonical lanes green: docs/homebrew-int-profile.md with nine headings, six phrases and a row for every oracle label; no-interrupts lines scoped to their profiles; corrected libogc first-contact list; v0.8 stated as AI audio without DSP execution; README section; plan 21-08) |

Placement notes: ORACLE-01 sits in Phase 19 because its commit must strictly precede the first
implementation commit, which is in Phase 19. If the PROBE-02 fallback fires, GUEST-01 and the PKG-01 `--irq`
route move to v0.8; the hot-loop bench failed (19-10, surface B over A 1.377 against 1.15), so CPU-04 moved to Phase 20. The DEC halves of CPU-02 (SPR 22 forms), CPU-03 (0x900 entry and external-before-decrementer priority) and CPU-05 (DEC-deadline partition cut) moved with it and stay open there; the non-DEC halves are Phase 19's.
GATE-02 extension (plan 21-00): the single batched admission of `tools/check.py` was extended once by owner decision of 2026-12-03 (G-01 in the Phase 21 context) to repair the stage 21d phrase-damage control, which cannot damage the one-word phrase `spec-derived`, and to close Phase 19 review item WR-01; the status of GATE-02 stays Complete and the milestone admission count of `fixtures/original-sum.json` becomes three.
GUEST-02 consolidates hand-assembled controls and mutants in Phase 21; earlier phases carry their own hand
vectors for the requirements they close.

**Coverage:**
- v0.7 requirements: 20 total (the 19 stated at definition was a miscount: 2 GATE, 2 PROBE, 5 CPU, 2 PI, 1 VI, 2 API, 1 ORACLE, 2 GUEST, 3 PKG)
- Mapped to phases: 20
- Unmapped: 0

---
*Requirements defined: 2026-12-02*
*Last updated: 2026-12-02 after roadmap creation (traceability)*
