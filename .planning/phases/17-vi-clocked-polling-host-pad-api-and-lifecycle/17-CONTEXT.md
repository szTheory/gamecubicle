# Phase 17: VI-clocked polling, host pad API and lifecycle - Context

**Gathered:** 2026-12-01
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 17 makes SI input observable by a host and clocked by the machine. It adds poll scheduling inside VI boundary processing (SIPOLL latched at field start, first poll 15 half-lines of the latched width after field start, then every 2X half-lines), the one sampling rule, the public pad and rumble API (`gc_set_pad_port`, `gc_read_pad_output`), and the lifecycle rules (create, reset, load, refusal). Requirements: POLL-01, POLL-02, POLL-03, PAD-01, PAD-02, PAD-03.

Not in this phase: the compiled guest, consumer `--pad` route, packaging evidence, mutant campaign, deviations/qualification documents (Phase 18); SI interrupt delivery (v0.7); `gc_read_pad_port`, tick-stamped queues, `gc_advance_to_field_end`, non-standard devices, modes 0-2/4, command 0x42.

</domain>

<decisions>
## Implementation Decisions

Inherited from the v0.6 synthesis and adversarial review ([synthesis](../../research/v0.6-SYNTHESIS.md), [adopter/API](../../research/v0.6-ADOPTER-API.md), [security/lifecycle](../../research/v0.6-SECURITY-LIFECYCLE.md)), adopted under AUTONOMY.md, and by Phase 16's verified results. Project-defined items are "spec-derived, hardware-unverified".

### Constraints from Phase 16 (binding)
- `tools/check.py` is frozen: its single admission is spent. Stage 17 is already enrolled as marker-gated data and lands when `tests/pad_api.c` exists. Phase 17 must conform to the enrolled names: CTest `pad_api`; the thirteen case names `pad_set_contract`, `pad_set_refusals`, `pad_port_isolation`, `pad_output_motor`, `pad_output_refusals`, `pad_lifecycle`, `pad_alloc_counts`, `poll_schedule_nominal`, `poll_schedule_reprogrammed`, `poll_short_field_clamp`, `poll_sampling_rule`, `poll_split_invariance`, `poll_wrong_split`; exit-42 controls `--wrong-result` (marker `PAD_WRONG_RESULT`) and `--wrong-split` (marker `PAD_WRONG_SPLIT`); oracle check `tools/si_reference.py --check tests/pad_api.c`; doc headings in `docs/homebrew-si-profile.md`: "Poll schedule", "Host pad API and lifecycle", "Rumble output"; header phrases "spec-derived, hardware-unverified" and "no SI interrupt delivery" in `include/gamecubicle/gamecubicle.h`. Any name change needs a new reviewed admission; avoid it. The marker file `tests/pad_api.c` is created only in the plan's final task, after all thirteen cases pass (develop under a draft name, as in Phase 16). Stage 17 has an empty private-symbol list: new private seams must not appear as required private symbols, and none may leak into the normal archive or public header.
- Phase 16 already provides: region table, `homebrew-si-1` (capability 7735), the SI register file, `si_poll_port` / the poll-delivery function with INBUF lock and RDST rules behind private seams (`gc_test_si_poll`, `gc_test_si_set_pad`, `gc_test_si_state_hash`, `gc_test_si_events`), and `tools/si_reference.py` with the oracle model. Phase 17 reuses the same delivery function from `vi_boundary`; it does not re-implement it.
- The compiled SI guest stays in v0.6 (SEAM-02 gate: within cut); Phase 18 owns it.

### Model first (ORACLE-02 ordering, binding)
- The independent Python guest model of poll scheduling and results is authored in `tools/si_reference.py` from the guest source's comment algorithm and the poll rules below, and committed by its own plan BEFORE any poll code in `src/`. It derives the schedule closed-form (first poll offset, cadence, clamps, short-field rule) and the expected results under a literal set schedule, plus the tagged literals `tests/pad_api.c` will carry. Every single-source or project-defined item (first-poll offset and cadence, RDST polarity, INBUF lock, origin, ID third byte, click threshold, NOREP timeout, transfer latency) stays labeled "spec-derived, hardware-unverified". The open source checks named in the roadmap (RDST clear point, INBUF lock against a second code source, first-poll offset and X units, motor-field delivery events) are resolved or logged before the poll specification freezes.

### Poll scheduling (POLL-01) — Reversibility: costly
- No second deadline: the poll is evaluated inside `vi_boundary` processing when the half-line count reaches the poll point. The one-boundary-per-call static assertion (`src/vi.h`) stays. SIPOLL (X, EN, VBCPY) is latched at field start beside `vi_latch`; mid-field writes read back at once and take effect next field. First poll 15 half-lines of the latched half-line width after field start (231,660 ticks only at nominal HLW 429; 184,680 at HLW 342), then every 2X half-lines; X below 7 (including 0) clamps to 7 or disables, never a zero interval; a field of 15 half-lines or fewer polls nothing. Y and VBCPY remain stored-only. All project-defined.

### Sampling rule (POLL-02) — Reversibility: costly
- The poll instant copies the host pad store into INBUF and sets RDST; a manual transfer samples the store at the TSTART store; no other path reads the store; no call-start snapshot exists; results are written at the poll tick, never lazily at read time. A set made after tick T is seen only by polls at ticks strictly greater than T (a call ending exactly at the poll tick has already processed it). Poll during the INBUF H-read lock is skipped and retried at the next instant (Phase 16 resolution).

### Public API (PAD-01, PAD-02) — Reversibility: one-way (settled by the owner-authorized synthesis)
- Additive header declarations only: `GC_PAD_PORTS` 4, `gc_pad_device` (NONE, STANDARD), `gc_pad_port` (exact `struct_size`, `flags` 0, device, buttons, int8 stick/C-stick offsets from neutral with wire = value + 128, analog triggers 0..255 independent of the L/R click bits, reserved 0), `gc_pad_motor` (STOP, RUMBLE, BRAKE), `gc_pad_output` (exact `struct_size`, motor, generation, change tick, reserved), `gc_set_pad_port`, `gc_read_pad_output`, `GC_PAD_*` button macros in project words with a reserved-bit mask. No new `gc_status`: refusals use the existing invalid-argument and unsupported-capability statuses. Refusal check order mirrors `gc_read_video` (NULL, then missing `GC_CAP_INPUT` before `struct_size` is read, then struct_size, port, flags/reserved, device, buttons). Any refusal changes no machine state and leaves caller outputs untouched. Setting four ports is atomic in guest time (no guest time passes between calls), latest set wins, same-value sets are no-ops. Rejected: `gc_read_pad_port`, `gc_queue_pad`, `gc_advance_to_field_end`, `gc_set_pad_input`, a connected boolean.
- Rumble: `gc_read_pad_output` reports per-port motor level (stop, run, stop-hard), generation counter (restarts at reset, +1 on every level change) and change tick; it updates only when a poll or transfer carrying command 0x40 on an attached port delivers the motor field; other command words and disabling EN leave it; NONE and reset clear it; the level is the truth and the generation is a loss detector only; after a fault the last level is kept; hosts stop haptics on any non-running status; refusals preserve poisoned outputs.

### Lifecycle (PAD-03) — Reversibility: costly
- Create starts with all four ports NONE. Reset and successful load keep attached pads and clear all SI/guest-visible state and rumble. Failed operations change nothing, proven by the private SI state-hash seam in every refusal test. No allocation after create (SI state stays embedded; allocation counts unchanged from Phase 16). Pad state is host device state and stays outside machine state; replays start from create.

### Decided autonomously
- [Sched] Q: "Where poll state lives" → Selected: "extend the embedded gc_si struct and vi latch fields; no new allocation" — private layout inside one translation unit.
- [Sched] Q: "Poll arithmetic representation" → Selected: "integer half-line counts against the latched width, computed once per field start" — internal, covered by oracle vectors.
- [API] Q: "Button macro and field names" → Selected: "project-worded names mirroring the Phase 16 profile doc button map" — additive header names; the wire layout is fixed by the oracle, naming was settled in the adopter research.
- [Test] Q: "Randomized partition source" → Selected: "seeded xorshift partition fixed in the test with the seed recorded in the oracle" — test content only.
- [Test] Q: "Draft file naming before the marker lands" → Selected: "tests/pad_api_draft.c then git mv in the final task" — Phase 16 precedent.
- [Docs] Q: "Where poll schedule and API are documented" → Selected: "the three enrolled headings in docs/homebrew-si-profile.md" — doc layout is cheap to change; enrolled headings are fixed.

### Planning-time resolutions (2026-12-01, from 17-RESEARCH.md)
- Poll hook sits in `gc_advance` right after `vi_boundary` returns (`if (m->input) si_boundary(...)`): field end latches SIPOLL into new `gc_si` fields (`poll_en`, `poll_step = 2*max(X,7)`, `poll_next = 15`); otherwise a poll runs when `vi.half_line == poll_next` for each EN port, then `poll_next += poll_step`. An all-zero `gc_si` means nothing armed (gate on `poll_en != 0`). No second deadline; the one-boundary-per-call assertion still holds. X below 7 clamps to 7; per-port EN is honored (project-defined; Dolphin polls regardless of EN, logged as conflict `poll_en_gate`; motor application via SISR WR in Dolphin logged as `motor_delivery_event`).
- `si_poll_port`, `si_transfer`, `si_write32` gain a `now` tick argument (poll uses the boundary tick, TSTART the pre-retire `m->ticks`); one helper delivers the motor field and bumps generation and `change_tick` only on a level change. A NONE set while the level is already STOP bumps no generation; `change_tick` is 0 after reset.
- The host pad store (`gc_si_host`) is separate from `gc_si` so `si_reset` (whole-struct zero) never touches it. Layouts: `gc_pad_port` and `gc_pad_output` are 24 bytes each with static asserts; `device` is a `uint32_t` field. No new required private symbol: extend `si_hash` with generation, change tick and the poll latch fields.
- New oracle conflict ids must land with their doc rows in the same commit (`--check-doc` runs in every lane). Plan order: model plan (no src/include/tests/CMake edits) first, verifiable by a git-order check; then poll hook; then API; then lifecycle/split invariance; then docs plus the final marker-landing task.

- Amendment (plan-check, 2026-12-01): "mutant campaign" in the deferred list means the CANONICAL campaign (enrolled stage 18m). Bounded, non-canonical scratch-copy mutation checks of the Phase 17 poll hook and API (as Phase 16 did, outside ctest, unmutated control first, a timeout or build error never a detection) are allowed in Phase 17 as evidence for the new cases; they are not enrolled and are not a substitute for 18m.
- Amendment: the frozen `gc_pad_output.motor` header comment states the field is the normalized level (0 stop, 1 run, 2 stop-hard) and that guest byte 3 and any other value read as stop (CONTEXT PAD-02 governs over the adopter draft's "raw command" wording).

### Claude's Discretion
Plan splitting between model, schedule, API and lifecycle work is at Claude's discretion within the ordering constraints above (model plan first, marker last). Exact vector counts are at Claude's discretion.

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/si.h`: register file, `si_poll_port`, lock/RDST logic, `si_hash`; `src/test_si.h` and the `gc_test_si_*` seams in `src/machine.c`.
- `src/vi.h` / `gc_advance` slice loop: `vi_boundary` once per call, latch points, `vi_latch` for SIPOLL.
- `tools/si_reference.py` (Model, vectors, fuzz spec, `--check FILE --as NAME`, `--rows`, import gate); `tools/time_reference.py` for the closed-form VI arithmetic precedent.
- `tests/si_api.c`, `tests/si_transfer_api.c` (draft-to-marker pattern, `--wrong-result` markers), `tests/time_mmio_api.c` split-invariance pattern.
- Phase 16 summaries and `16-BASELINE.md` (pinned stage sets, cost minima: normal 18.48 s, sanitizer 21.70 s, +8 s milestone bound checked in Phase 18).

### Established Patterns
- Refusal order and poisoned-output matrices (`video_arg_order`), exit-42 controls with exact stderr markers, one reviewed admission per gate edit, mutant campaigns outside ctest.

### Integration Points
- `include/gamecubicle/gamecubicle.h` (additive pad API declarations, phrases), `src/machine.c` (API functions, `vi_boundary` poll hook, reset/load paths), `CMakeLists.txt` (`pad_api` target and sanitizer lines, `add_test` only in the final task).

</code_context>

<specifics>
## Specific Ideas

- Verify split invariance across budgets 1, 17, 4096 and a randomized partition that contains the set ticks, at nominal and at reprogrammed (HLW 342, short field) timing, with a wrong-split control that moves a set by one call and must fail.
- Poll latency is asserted as 15 half-lines of the latched width: a project rule checked against a literal from the same rule (it shows rule-following only); say so.

</specifics>

<deferred>
## Deferred Ideas

- Guest, consumer route, mutant campaign, public limits/deviations (Phase 18); interrupts and decrementer (v0.7); `gc_read_pad_port`, tick-stamped input queue, `gc_advance_to_field_end` (reopen on a second consumer needing exact-split replay).

</deferred>
