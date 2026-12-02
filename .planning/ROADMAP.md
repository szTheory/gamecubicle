# Roadmap: GameCubicle

## Milestones

- [x] **v0.1 — Bounded native diagnostic** — phases 1–3 complete locally. [Archive](milestones/v0.1-ROADMAP.md).
- [x] **v0.2 — Original DOL/ELF homebrew loading** — phases 4–6 complete locally. [Archive](milestones/v0.2-ROADMAP.md).
- [x] **v0.3 — Compiler-built homebrew execution** — phases 7–9 complete locally. [Archive](milestones/v0.3-ROADMAP.md).
- [x] **v0.4 — Compiler-built software framebuffer** — phases 10–12 complete locally. [Archive](milestones/v0.4-ROADMAP.md).
- [x] **v0.5 — Guest time, MMIO and VI scanout** — phases 13–15 complete locally. [Archive](milestones/v0.5-ROADMAP.md).
- [ ] **v0.6 — SI standard-pad input and rumble** — phases 16–18, in progress (0 of 3 complete). [Requirements](REQUIREMENTS.md).

These are local GSD planning checkpoints, not software releases or publication.
Evidence: [v0.5 audit](milestones/v0.5-MILESTONE-AUDIT.md),
[integration](v0.5-INTEGRATION.md), [milestone history](MILESTONES.md),
[public qualification](../docs/qualification.md).

## Current Position

v0.6 "SI standard-pad input and rumble" is active; Phase 16 (probe, device seam and SI
register file) is next and not started. Selection basis:
[v0.6 synthesis](research/v0.6-SYNTHESIS.md) and
[adversarial review](research/v0.6-ADVERSARIAL.md), adopted under AUTONOMY.md. v0.6 is a
host-capability milestone (four ports, analog axes and triggers, clicks, rumble, replay),
not playable software. The compiled-guest fallback gate (SEAM-02) is decided in Phase 16:
if the real final guest source exceeds the form cut after the source is constrained, the
compiled guest, consumer route and their requirements move to v0.7 and this roadmap is
updated. Interrupt delivery (v0.7), AI audio (v0.8) and GX (v0.9) are not authorized by this
milestone. No later milestone is initialized. License, visibility, publication, release,
remote provisioning and physical testing retain their separate authority gates.

## Phases

- [x] **Phase 16: Probe, device seam and SI register file** - Real-guest producer probe and fallback gate, region-table MMIO seam, bounded parallel canonical check, additive `homebrew-si-1` profile, SI register file with standard-pad commands, and the independent register-table oracle (completed 2026-12-01)
- [x] **Phase 17: VI-clocked polling, host pad API and lifecycle** - Polls evaluated at VI half-line boundaries with one sampling rule, the public pad and rumble API, and create/reset/load/refusal lifecycle, split-invariant at nominal and reprogrammed timing (completed 2026-12-01)
- [x] **Phase 18: Input-driven compiled guest and installed evidence** - Original compiled guest turning a replayable input tape into scanned-out pixels and rumble, the `--pad` route in the two existing installed consumers, canonical SI inventories and mutants, public limits and folded debt (completed 2026-12-02)

## Phase Details

### Phase 16: Probe, device seam and SI register file

**Goal**: The real final SI guest source is measured against the pinned producer before any SI code is written, MMIO dispatch is a region table that changes no existing behavior, and a new additive profile exposes an SI register file whose standard-pad transfers match an independent literal-table oracle.
**Depends on**: Nothing (first phase of v0.6; builds on v0.5 evidence). Sequenced first because the fallback gate and the single batched check admission must precede all SI code.
**Requirements**: SEAM-01, SEAM-02, SEAM-03, SEAM-04, SI-01, SI-02, SI-03, ORACLE-01
**Success Criteria** (what must be TRUE):
  1. The pinned producer is reacquired through hash/signature-checked admission and compiles the real final SI guest source, and a recorded probe lists emitted forms, helper calls and volatile-MMIO output before any SI register code exists; a recorded gate decision states the guest is within the cut (at most 6 new forms and 5 semantic), or that the source was constrained first, or that the compiled guest, consumer route and their requirements moved to v0.7 with this roadmap updated.
  2. All v0.1-v0.5 native, sanitizer and installed/relocated evidence passes byte-identical after the region-table dispatch replaces the VI-hardwired accessors: capability sums 7719, 1543 and 7 are unchanged and a `homebrew-vi-1` guest still faults at `0xCC006400`.
  3. A caller can create `homebrew-si-1` (capability 7735); aligned 32-bit SI register reads and writes follow a literal register table, while other widths, misalignment and holes fault with no state change.
  4. Manual transfers of commands 0x00, 0x40 (analog mode 3) and 0x41 return the documented byte layouts for each port, unknown commands and non-mode-3 0x40 give a distinct documented no-response, and a disconnected port reports no-response with error flags; INBUF H-read lock, RDST/TCINT, write-1-to-clear and synchronous TSTART/TCINT match the independent `tools/si_reference.py` tables, whose source conflicts are logged rather than silently resolved.
  5. The canonical check runs ctest in parallel bounded at `min(4, cpu_count)` with a `GC_CTEST_SERIAL=1` fallback, three consecutive green runs per lane, after one batched `tools/check.py` edit and one reviewed admission.

**Plans:** 8/8 plans complete

Plans:
**Wave 1**
- [x] 16-01-PLAN.md — Frozen-rule SI probe tool (copied helpers), draft final guest, pinned probe and SEAM-02 gate decision (wave 1)
- [x] 16-02-PLAN.md — Independent SI oracle `tools/si_reference.py` (tables T1-T8, row-source check, conflict log, import gate) and profile document (wave 1)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 16-03-PLAN.md — Fresh interleaved baseline and `ctest -j` flake probe, measurement only (wave 2)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 16-04-PLAN.md — Single stage-gated `tools/check.py` edit (`ctest -j`, stages 16a-18m, phrase reword), one admission, three green runs per lane, pinned stage expectations (wave 3)

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 16-05-PLAN.md — Region-table MMIO seam (32-bit paths only), `input` flag and the `homebrew-si-1` profile row (capability 7735), VI-observable region mutants (wave 4)

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 16-06-PLAN.md — SI register file, private state seams and `si_api` (enrollment stage 16a lands in its final landing commit) (wave 5)

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 16-07-PLAN.md — Standard-pad transfers, poll delivery, INBUF lock and `si_transfer_api` (enrollment stage 16b lands in its final landing commit) (wave 6)

**Wave 7** *(blocked on Wave 6 completion)*
- [x] 16-08-PLAN.md — Register-file and transfer mutant campaigns (moved from 16-06/16-07, including the region fall-through), then phase close: public wording, repeated green runs, pinned-stage comparison, frozen-file and symbol diffs, cost record (wave 7)

**Planning notes**:
  - Plan order: 16-01 runs the real-guest probe and records the gate decision first. 16-03 measures the fresh baseline. 16-04 makes the `ctest -j` change and the single batched `tools/check.py` edit with its one admission, so no later phase needs a new admission. If one proves unavoidable, it is a new reviewed admission. 16-04 also pre-enrolls the Phase 17/18 stages and the DEBT-01 gate items as inert data; DEBT-01 itself is verified in Phase 18.
  - The register file is exercised through hand-assembled word-vector guests (the evidence double that survives if SEAM-02 fires) and a private test seam for the host pad store; the public `gc_set_pad_port` arrives in Phase 17. The private SI state-hash seam is created with the register file.
  - Cuts kept from the adversarial review: no PPM contact sheet, no `gc_read_pad_port`, no bench workload; the producer self-test stays manual. Fresh baseline cost measured against an exported pre-change tree before any enrolled test is added.

### Phase 17: VI-clocked polling, host pad API and lifecycle

**Goal**: A host can attach pads to four ports and see the guest-visible SI buffers and rumble output change exactly at poll instants evaluated on the VI half-line clock, split-invariantly, with a lifecycle that keeps host device state separate from machine state.
**Depends on**: Phase 16
**Requirements**: POLL-01, POLL-02, POLL-03, PAD-01, PAD-02, PAD-03
**Success Criteria** (what must be TRUE):
  1. A host can call `gc_set_pad_port` to attach or detach any of four ports with analog sticks, independent analog triggers and click bits; invalid `struct_size`, port or reserved bits are refused with no state change and no new `gc_status`, and four ports set to different values show no cross-port leakage in what the guest reads.
  2. A guest sees polls exactly per the schedule: SIPOLL latched at field start, first poll 15 half-lines of the latched width after field start, then every 2X half-lines, X below 7 clamped or disabled, and a field of 15 half-lines or fewer polls nothing, while the one-boundary-per-call static assertion still holds; the independent Python guest model for this behavior was authored from the guest source's comment algorithm and committed by a separate plan before any poll code (the model-first rule of ORACLE-02, which closes in Phase 18).
  3. Poll results are written at the poll tick under one sampling rule (poll or TSTART copies the host store; nothing else reads it), a pad set after tick T is seen only by polls at ticks greater than T, and schedule, results and rumble are identical across budgets 1, 17, 4096 and a randomized partition that contain the set ticks, at nominal and at reprogrammed (HLW 342, short field) timing; a wrong-split control that moves a set by one call fails.
  4. `gc_read_pad_output` reports each port's motor level (stop, run, stop-hard), generation counter and change tick; it changes only when a poll or transfer carrying command 0x40 on an attached port delivers the motor field, is cleared by NONE and reset, keeps the last level after a fault, and is preserved when an operation is refused.
  5. Create starts with all ports NONE; reset and successful load keep attached pads and clear all SI state and rumble; failed operations change nothing as proven by the private SI state-hash seam in every refusal test; allocation counts after create are unchanged.

**Plans:** 6/6 plans complete

Plans:
**Wave 1**
- [x] 17-01-PLAN.md — Independent poll model core in `tools/si_reference.py` (PollBeam, sampling rule, rumble records, `pad_api.c` tag vocabulary, partition seed and digest, wrong-split pair); oracle-only edits (wave 1)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 17-02-PLAN.md — Model self-test controls, five conflict rows with their doc rows in one commit, poll specification source checks, stage pin, pre-phase symbol list and `model_commit`; no src/include/tests/CMake edits (wave 2)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 17-03-PLAN.md — Poll hook inside VI boundary processing (field-start SIPOLL latch, +15 half-lines, 2 x max(X, 7) step, per-port EN), tick plumbing, motor generation and change tick, hash extension; four poll cases in `tests/pad_api_draft.c` (wave 3)

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 17-04-PLAN.md — Public `gc_set_pad_port` / `gc_read_pad_output` with frozen layouts and refusal order, shared setter; contract, refusal, isolation and rumble cases (wave 4)

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 17-05-PLAN.md — Lifecycle and allocation cases, split invariance at nominal and HLW 342/short-field timing, wrong-split case, `--wrong-result` and `--wrong-split`, bounded non-canonical scratch-copy poll mutants, runtime record (wave 5)

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 17-06-PLAN.md — Profile document headings and public wording, then one commit landing `tests/pad_api.c` with its CTest registration and TIMEOUT; three green rounds per lane plus serial, declared-edit, symbol and model-order checks, sign-off and lessons (wave 6)

**Planning notes**:
  - The Python guest model plan precedes the poll-implementation plan (Wave 1 or earlier); project-defined items it contains (first-poll offset and cadence, RDST polarity, INBUF lock) are labeled "spec-derived, hardware-unverified" from the start.
  - Open source checks listed in the adversarial review (RDST clear point, INBUF lock against a second code source, first-poll offset and X units, motor-field delivery events) are resolved or logged before the poll specification freezes.

### Phase 18: Input-driven compiled guest and installed evidence

**Goal**: A consumer holding only the installed header and archive can replay a literal input tape into an original compiled guest and read back every scanned-out pixel and rumble output, with every project-defined SI behavior labeled and every limit stated exactly.
**Depends on**: Phase 17. Fallback: if the Phase 16 gate (SEAM-02) moved the compiled guest to v0.7, GUEST-01, GUEST-02 and the PKG-01 consumer route move with it, this phase shrinks to the oracle labeling, PKG-02, PKG-03 and DEBT-01 evidence over the hand-assembled double (and may merge into Phase 17), and the roadmap and traceability are updated.
**Requirements**: GUEST-01, GUEST-02, ORACLE-02, PKG-01, PKG-02, PKG-03, DEBT-01
**Success Criteria** (what must be TRUE):
  1. An original freestanding C guest, admitted with source, recipe, producer, product and independent oracle ancestry (no libogc, SDK or protected content, literal oracle committed before admission), polls four ports through raw SI registers, moves and recolors pixels in the double-buffered VI XFB and drives rumble; native tests match every raw pixel of each scanned-out field and the rumble output to a literal tape for neutral, corner deflections, analog trigger 0x80 with click clear, analog 0 with click set, all buttons, four ports differing and a disconnect held across a field.
  2. Wrong-expected-byte, wrong-port, swapped trigger/click and byte-swapped-word controls fail with exact markers.
  3. The same two installed/relocated consumer builds gain a `--pad` route that replays the tape through the installed header and archive, reads video and rumble through the public API and compares all bytes, including reset-keeps-pads, replay under three partitions plus a wrong-split control, a refusal matrix and a TSTART/TCINT control; legacy routes and goldens are unchanged and no third consumer build exists.
  4. Canonical offline normal and actual ASan/UBSan checks include named SI inventories, third-to-fourth-profile allocation-failure coverage, one seeded SI write-stream fuzz plus controls, a planted-mutant campaign (latch point, `>=` versus `>`, port stride, stick X/Y swap, trigger versus click, rumble polarity, write-1-to-clear, region fall-through) with an unmutated control, and split-invariance properties without rebuilding the guest, with lane totals at or under the freshly measured pre-change baseline plus 8 s (interleaved minima of at least five runs, load recorded).
  5. Public documents state the exact limits and a deviations page (no interrupts, audio, GX/EFB, PAL, hardware timing, transfer latency, TSTART never busy, libogc `PAD_Init`), label every single-source or project-defined SI item "spec-derived, hardware-unverified" with a source-reading log and license retrieval dates, record the first-contact list for libogc `PAD_Init`, refresh the LibFuturo input-contract gaps and commit v0.7 to re-run the same guest behavior under interrupt delivery; the false "no interrupts, SI, audio or PAL" phrase is reworded everywhere in one commit with a mechanical phrase gate on `docs/libfuturo-fit.md`, the installed consumer calls `gc_read_guest_time`, and the SI probe self-test is in the canonical check.

**Plans:** 12/12 plans complete

Plans:
**Wave 1**
- [x] 18-00-PLAN.md — SEAM-02 amendment: arm OUTBUF in the deciding SI guest draft (four `port_stop` calls before SIPOLL), pinned re-probe (compile 2 of 3), amended gate pins and record, both lanes green (wave 1)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 18-01-PLAN.md — Independent guest model and literal tape oracle (`model amendment` commits: `--tape-digest`, `si_guest_api.c` group with a vector row, timeline notes re-derived), byte-identical copies of the amended guest sources (wave 2)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 18-02-PLAN.md — Three interpreter forms (conditional `bclr` BO 12, `rlwimi`, `stwux`) with independent vectors and refusal neighbours, stwux neighbour moved in the same commit (wave 3)

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 18-03-PLAN.md — `tools/build_si.py` (copied build_vi mechanisms), one pinned admission under a draft name, self-test, byte-identical rebuild, hook dry run (wave 4)

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 18-04-PLAN.md — Second and last reviewed `tools/check.py` edit (stage pin, hook patterns, IN-02 symbol, probe.elf, fixture.elf, memoized tape digest), rehearsed, one admission, three rounds per lane plus serial; a post-admission defect halts with a blocker (wave 5)

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 18-05-PLAN.md — `si_guest_api` draft: shared guest run, ten cases, split invariance, four exit-42 controls, TIMEOUT measurement (wave 6)

**Wave 7** *(blocked on Wave 6 completion)*
- [x] 18-06-PLAN.md — Consumer `--pad` route with gc_read_guest_time: nominal replay through a scratch installation, fine/mixed partitions, wrong split, reset-keeps-pads (wave 7)

**Wave 8** *(blocked on Wave 7 completion)*
- [x] 18-07-PLAN.md — Consumer refusal matrix, TSTART/TCINT control, input refusals, reader bounds, palette wrong result; guarded package verification running the full replay set in both installed builds (wave 8)

**Wave 9** *(blocked on Wave 8 completion)*
- [x] 18-08-PLAN.md — Installed pad qualification section, rehearsed landing of stage 18g in one commit, three rounds per lane (wave 9)

**Wave 10** *(blocked on Wave 9 completion)*
- [x] 18-09-PLAN.md — Canonical planted-mutant campaign with unmutated control and digest cache, landing of stage 18m, cold round plus five warm rounds with warm minima gated (wave 10)

**Wave 11** *(blocked on Wave 10 completion)*
- [x] 18-10-PLAN.md — Public deviations page draft, SI qualification and limits, LibFuturo input-contract gaps, forms and profile documents (wave 11)

**Wave 12** *(blocked on Wave 11 completion)*
- [x] 18-11-PLAN.md — Claim review (with the cold-cost limitation), landing of stage 18, warm-cache interleaved milestone cost series, declared-edit, frozen-file, symbol and order checks, sign-off and lessons (wave 12)

**Planning notes**:
  - Stage-landing plans: 3 of 12 (18-08 lands 18g, 18-09 lands 18m, 18-11 lands 18). Plans are fully serialized because same-wave plans would share build trees or canonical receipts (CONTEXT Amendment, 2026-12-01).
  - Cuts kept: no PPM contact sheet, exactly one seeded SI fuzz stream, no bench workload, no `gc_read_pad_port`; the producer self-test stays manual; mutant campaigns stay out of ctest or use serial resource locks, and a timeout is never a detection.
  - The v0.5 lesson applies: re-probe if the guest source changes after the Phase 16 gate decision. Execution of 18-01 found that the deciding draft never armed OUTBUF before polling (it ignored every pad), so 18-00 amends the source, re-probes it (compile 2 of 3) and amends the gate decision before any other plan runs (CONTEXT Amendment, 2026-12-02).

## Progress

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 16. Probe, device seam and SI register file | 8/8 | Complete    | 2026-12-01 |
| 17. VI-clocked polling, host pad API and lifecycle | 6/6 | Complete    | 2026-12-01 |
| 18. Input-driven compiled guest and installed evidence | 12/12 | Complete    | 2026-12-02 |

## Rolling Horizons

Refreshed 2026-12-01 at v0.6 kickoff from the [v0.6 synthesis](research/v0.6-SYNTHESIS.md); v0.5 completed 2026-11-25.
Horizons are direction, not commitments: no phase numbers or requirement mappings
until a milestone is selected through the saved fan-out protocol. Each milestone
refreshes this section. Local sequencing steps are not a product ceiling.

### Near term (next one to three milestones)

- **v0.6 SI standard-pad input and rumble** (this milestone, phases 16–18): four ports
  through a region-table MMIO seam, polls on the VI half-line clock, analog axes/triggers
  plus digital clicks, rumble output, and an original guest that turns a replayable input
  tape into scanned-out pixels.
- **v0.7 Interrupt/exception substrate with VI and SI delivery:** PI cause/mask, external
  interrupt, decrementer, MSR/rfi, mtspr/mfspr; re-run the same pad guest behavior under
  ISR delivery; close the libogc VI offset 0x6C hole.
- **v0.8 AI DMA audio without DSP execution:** a lazy closed-form AI clock, AI registers
  in the DSP block, no DSP microcode execution.

### Mid term

- **v0.9 GX clear and EFB-to-XFB copy:** smallest honest FIFO/command slice that draws
  through VI; RGB-to-YUV encode has no hardware-measured source, so the encode is labeled
  project-defined and scoped to exact EFB RGB, copy semantics and neutral anchors.
- Broader Gekko behavior against independent expectations: FPU and paired-single,
  BAT/MMU translation, cache visibility and scheduling, wider integer coverage.
- Performance: decoded-instruction cache or other measured improvements, justified
  by a correct benchmarked workload and the non-gating A/B baseline.
- **v0.10 libogc boot target:** for example a Zlib-licensed controller-test homebrew after
  license verification, plus EXI SRAM/RTC and the DSP mailbox handshake that `SYS_Init`
  needs; admit libogc/devkitPPC producer samples only for services actually exercised.

### Long term

- Separately selected firmware/boot and DI/disc routes with lawful inputs, exact retail
  profiles when relevant, and explicit media identities and errors.
- EXI cards, SRAM/RTC, host durability and identity-checked snapshots.
- A useful host frontend, optional contract-preserving bridges (libretro, LibFuturo
  when a current contract and installed consumer exist), other hosts and hosted CI.
- Hardware-capture qualification where an owner decision and physical access exist.

Research horizons in [SUMMARY.md](research/SUMMARY.md) do not authorize these.
LibFuturo adoption remains unqualified: its current input contract has no analog
axes, port identity or rumble output, so a GameCube route needs a separately
authorized contract change. Publication, license and release stay separate gates.
