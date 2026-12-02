# Phase 18: Input-driven compiled guest and installed evidence - Context

**Gathered:** 2026-12-01
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 18 closes v0.6. It admits an original compiled SI guest (the SEAM-02 gate was **within-cut**: 3 new forms, 3 semantic) that polls four ports through raw SI registers, moves and recolors pixels in the double-buffered VI XFB from the input and drives rumble; proves it natively against a literal input tape; adds the `--pad` route to the two existing installed/relocated consumer builds; adds the canonical SI inventories, the planted-mutant campaign (enrolled stage 18m) and split-invariance evidence; states every limit and deviation publicly; and folds DEBT-01. Requirements: GUEST-01, GUEST-02, ORACLE-02, PKG-01, PKG-02, PKG-03, DEBT-01. It also checks the milestone cost bound (baseline minima normal 18.48 s, sanitizer 21.70 s, +8 s) on the gated `-j4` lane.

Not in this phase: SI/PI interrupt delivery, decrementer, libogc `PAD_Init` (v0.7); audio (v0.8); GX (v0.9); physical controller handling; any publication or release; a third consumer build; a LibFuturo bridge.

</domain>

<decisions>
## Implementation Decisions

Inherited from the v0.6 synthesis/adversarial review, adopted under AUTONOMY.md, and Phases 16-17's verified results. Project-defined items are "spec-derived, hardware-unverified".

### Gate state entering this phase (binding)
- SEAM-02 outcome is **within-cut**; GUEST-01/02 and PKG-01 stay in v0.6. The deciding draft is `fixtures/si-probe/si_guest.c` (sha256 `210bc3e5...eed8eb60`), probe report `fixtures/si-probe/probe-report.json`, gate note `.planning/phases/16-probe-device-seam-and-si-register-file/16-GATE-DECISION.md`. It needs 3 new forms: conditional `bclr` BO 12, `rlwimi` (2 words), `stwux`. The final admitted guest source must be that source, or the plan must re-probe with the pinned producer (cut: 6 total / 5 semantic) and record a new gate note; do not change the source silently after the decision. Phase 18 owns implementing the three forms in the interpreter, each with independent vectors (`tools/forms_reference.py` style) and the usual refusal neighbors.
- `tools/check.py` is frozen except through ONE new reviewed admission in this phase (Amendment below). Stages 18, 18g and 18m are already enrolled as marker-gated data with fixed names; conform to them (listed next).

### Enrolled stage data to conform to (read the rows in `SI_STAGES` to confirm)
- Stage 18 (marker `docs/si-deviations.md`): headings Deviations / Source-reading log / libogc PAD_Init first contact / Interrupt re-run in v0.7; `docs/qualification.md` headings "SI qualification" and "SI limits"; `docs/libfuturo-fit.md` heading "Input contract gaps"; phrases "spec-derived, hardware-unverified", "rule-following, not hardware accuracy", "no SI interrupt delivery", "no libogc or retail compatibility claim" in the deviations and qualification docs; package name `consumer_guest_time`.
- Stage 18g (marker `fixtures/si/admission.json`): CTest `si_guest_api` with ten cases (`si_guest_layout`, `si_guest_tape_neutral`, `si_guest_tape_corners`, `si_guest_tape_trigger_click`, `si_guest_tape_buttons`, `si_guest_tape_four_ports`, `si_guest_tape_disconnect`, `si_guest_rumble`, `si_guest_split_invariance`, `si_guest_controls`); exit-42 controls `--wrong-byte`, `--wrong-port`, `--swap-trigger-click`, `--swap-word` with markers `SI_GUEST_WRONG_BYTE`, `SI_GUEST_WRONG_PORT`, `SI_GUEST_SWAP_TRIGGER_CLICK`, `SI_GUEST_SWAP_WORD`; sources `fixtures/si/{si_guest.c,start.s,link.ld,recipe.json,oracle.json,admission.json}`, `tools/build_si.py` (hooks prepare / generate-outputs / check / self-test with marker `SI_BUILD_SELFTEST_PASS cases=N`), `tests/si_guest_api.c`; artifacts `generated/si.elf`, `generated/si_fixture.h`, `si-proof.json`; fixture product `si.elf` bound to `fixtures/si/admission.json`; 15 package-evidence names (`initial_pad`, `relocated_pad`, `pad_native_inventory`, `pad_offline_generation`, `pad_fixture_identity`, `pad_output_identity`, `pad_input_refused`, `pad_reader_bounds`, `pad_wrong_result_refused`, `pad_fixture_identity_refused`, `pad_reset_keeps_pads`, `pad_partition_replay`, `pad_wrong_split_refused`, `pad_refusal_matrix`, `pad_tstart_control`); receipt key `pad_output`; doc heading "Installed pad qualification" in `docs/qualification.md`.
- Stage 18m (marker `tools/si_mutants.py`): isolated campaign hook (900 s timeout, args `--build-dir {B} --campaign`), mutants `ge_vs_gt`, `latch_point`, `port_stride`, `region_fall_through`, `rumble_polarity`, `stick_xy_swap`, `trigger_vs_click`, `write1_clear`, plus `unmutated_control`; runs outside ctest, serially; a timeout, build error or survivor is never a detection.
- If the enrolled names prove wrong for the real design, the single new admission (below) may change them; otherwise keep them.

### Second reviewed admission of tools/check.py (Amendment) — Reversibility: costly
- Phase 18 performs exactly ONE further reviewed `tools/check.py` edit plus one `--admit`, scheduled in a dedicated plan BEFORE the stage-landing tasks (so landing is gated by the stronger gate). It closes the deferred items recorded in LESSONS.md and review reports: mechanical comparison of the pinned expected stage set inside the gate (WR-02: a deleted marker must fail the gate), `validate_si_hook` requiring a `pattern` for build hooks (IN-01), enrolling the private symbols for the seams that exist (`gc_test_si_events`, IN-02, and any Phase 17 seam note), `fixtures/si-probe/probe.elf` in `SI_BASE_SOURCES`, plus any enrolled-name corrections. It follows the Phase 16 recipe: scratch-tree rehearsal first, edit commit and admission commit separate (admission diff = `source_sha256` only; revert any incidental `reference_tools` rewrite), canonical lanes green three times per lane plus one serial run after. After it no further check.py edit is allowed in v0.6.

### Guest and tape (GUEST-01, GUEST-02) — Reversibility: costly
- Original freestanding C guest (no libogc, SDK or protected content) admitted exactly as the VI and compiled guests were: source, recipe, pinned producer (Zig 0.17.1 argv from `tools/build_surface.py`), product digest, and a literal oracle committed BEFORE the admitted product (ordering verifiable by git). The guest polls four ports through raw SI registers (SIPOLL/INBUF), moves and recolors pixels in the double-buffered VI XFB per input and drives rumble through the motor field. The tape is literal: neutral, corner deflections, analog trigger 0x80 with click clear, analog 0 with click set, all buttons, four ports differing, a disconnect held across a field. Native tests compare every raw scanned-out pixel of each field and the rumble output to the literal tape with the four exit-42 controls enumerated above.
- The Python guest model (ORACLE-02) is extended in `tools/si_reference.py` only through commits whose subject contains `model amendment`, and the guest oracle (`fixtures/si/oracle.json`) is derived independently of the C (literal tables, not a run of the guest). All single-source or project-defined items stay labeled "spec-derived, hardware-unverified" with a source-reading log and license retrieval dates (libogc, libjoybus, YAGCD terms; Dolphin read for facts only).

### Installed consumers (PKG-01) — Reversibility: costly
- The two existing installed/relocated consumer builds (`consumer/main.c`, `tools/package_check.py`) gain a `--pad` route that replays the literal tape through the installed header and archive, reads video and rumble through the public API and compares all bytes, including reset-keeps-pads, replay under three partitions plus a wrong-split control, a refusal matrix and a TSTART/TCINT control. Legacy routes and goldens are unchanged; no third consumer build. The installed consumer also calls `gc_read_guest_time` (DEBT-01).

### Canonical inventories and cost (PKG-02) — Reversibility: costly
- Named SI inventories, third-to-fourth-profile allocation-failure coverage (already in `allocation_api`), one seeded SI write-stream fuzz (already enrolled in `si_transfer_api`), the planted-mutant campaign via stage 18m with an unmutated control, split-invariance properties without rebuilding the guest. Lane totals at or under the baseline plus 8 s measured as interleaved minima of at least five runs on the gated `-j4` lane with load recorded; the serial-lane overruns recorded in Phases 16-17 are reported honestly (serial is a fallback lane).

### Public documents (PKG-03, DEBT-01) — Reversibility: costly (public wording)
- `docs/si-deviations.md` states exact limits and deviations (no interrupts, audio, GX/EFB, PAL, hardware timing, transfer latency, TSTART never busy, libogc `PAD_Init`), labels every single-source or project-defined SI item, records the libogc `PAD_Init` first-contact list (SIEXILK, VI offset 0x6C, decrementer alarms, SI interrupt, low memory), refreshes the LibFuturo input-contract gaps (read-only, dated) and commits v0.7 to re-run the same guest behavior under interrupt delivery. DEBT-01: the false phrase is already reworded (Phase 16); the `docs/libfuturo-fit.md` phrase gate, the installed consumer `gc_read_guest_time` call and the SI probe self-test enrollment are verified here.

### Decided autonomously
- [Guest] Q: "Guest drawing rules and layout" → Selected: "keep the draft guest's rules from fixtures/si-probe/si_guest.c; any rule change requires a re-probe" — fixed by the gate; changing it moves the digest.
- [Tape] Q: "Tape representation" → Selected: "literal tuples (tick, port, pad record) in oracle.json and as a C table shared by si_guest_api and the consumer via a generated header" — file-local, regenerated by build_si.py.
- [Tools] Q: "build_si.py structure" → Selected: "copy the build_vi.py mechanisms (prepare/generate-outputs/check/self-test, pinned producer, admission binding)" — small copied mechanism, tool-local.
- [Mutants] Q: "Mutant harness" → Selected: "git-archive scratch copies, one build per mutant, JSON record, unmutated control first" — Phase 16/17 pattern, tool-local.
- [Docs] Q: "Deviations page layout" → Selected: "the four enrolled headings plus a table of project-defined items" — doc layout.

### Planning-time resolutions (2026-12-01, from 18-RESEARCH.md)
- The oracle gains the `si_guest_api.c` tagged group plus at least one word-vector row and the `--tape-digest` mode the gate already calls (`{fields, bytes, fnv1a64, rumble_fnv1a64}`), added in one `model amendment` commit (research F1). Keep `reference` in stage 18g.
- Supersedes the earlier "generated header" tape decision: the tape is tagged literals in `tests/si_guest_api.c` plus a literal table in the consumer (the consumer cannot include a generated header); the guest oracle and the literals are cross-checked by the oracle's `--check`.
- `fixtures/si/si_guest.c` stays byte-identical to the probed draft (sha `210bc3e5...`); its "Draft / not admitted" header comment stays and is explained in `admission.json` and the docs. The admitted ELF is expected to equal `fixtures/si-probe/probe.elf`; confirm by `--rebuild`. The `ge_vs_gt` mutant uses the `port>=GC_PAD_PORTS` form (a `ticks >= next_tick` mutation hangs the test; a timeout is never a detection); `region_fall_through` uses the `|| !m->input` form. The mutant hook caches by input digest and reports cold and warm cost separately; it runs inside both lanes, so the added cost counts against the +8 s bound.
- Three marker files land their stage the moment they exist (`fixtures/si/admission.json`, `tools/si_mutants.py`, `docs/si-deviations.md`): each is developed under a draft name and renamed in its landing commit. The single second admission also adds `fixtures/si/fixture.elf` to stage 18g sources, the plain-text stage pin file (`fixtures/si-stages.txt`, compared inside `canonical()`), hook `pattern` requirements, `gc_test_si_events` and `fixtures/si-probe/probe.elf`; `--admit` rewrites `reference_tools.python`: revert that line. `tests/surface_controls.py` and `package_check.py` evidence handling are updated only where the gate requires. `stwux` is an enrolled refused neighbor (`tests/forms_api.c`, `tools/forms_reference.py`): change both in the forms commit.
- Plan shape: ten plans over seven waves per the research table (guest model + forms; build_si draft admission; second check.py admission before any landing; si_guest_api draft + consumer route; land 18g + docs draft; mutants and land 18m; land 18 + cost series + close).

- Amendment (plan-check, 2026-12-01) cost bound: the +8 s milestone bound (normal 26.48 s, sanitizer 29.70 s) is gated on the minima of at least five interleaved runs on the gated `-j4` lane with the mutant-cache WARM (cache keyed by input digest, populated by a prior run of the same tree). A cache-miss (cold) run and the serial lane are measured and reported honestly, with load, and are NOT gated; the cold cost is stated as a known limitation in the qualification record. If the warm minima still exceed the bound after the available levers, the close stops with a blocker instead of recording a pass.
- Amendment: the full `--pad` replay set (three partitions, wrong-split control, reset-keeps-pads, refusal matrix, TSTART/TCINT control) runs in BOTH the initial and the relocated installed builds; negative input-refusal controls that cannot differ between builds may stay initial-only but must be named as such in the plan.
- Amendment: the two-commit check.py recipe (edit commit with the digest unadmitted, then the admission commit) leaves a canonical-red window between those two commits, as accepted in Phase 16; no canonical lane runs inside it. A defect found after the admission has no further check.py edit path: the executor halts and reports a blocker to the orchestrator.
- Amendment: the mutant harness copies tracked and untracked-unignored files (`git ls-files --cached --others --exclude-standard`), superseding "git-archive scratch copies" so uncommitted rehearsal trees work; the unmutated control and exact-once replacements are unchanged. Post-first-guest-test oracle (`model amendment`) commits are allowed only with a recorded rule citation and each must be listed in the close record.
- Plans that run in the same wave must not share build trees or canonical receipts: serialize them with depends_on edges or give each its own build directories.

- Amendment (execution finding, 2026-12-02): the executor of 18-01 found that the Phase 16 deciding draft `fixtures/si-probe/si_guest.c` never arms OUTBUF with a poll command (0x40 mode 3) before storing SIPOLL, so every poll is refused by the SI model (`si_command` poll path accepts only 0x40 mode 3), RDST never sets, and the guest ignores every pad (the tape would be vacuous). This is a routine reversible fix within the selected scope: add `port_stop(PORT0..3);` (an already-compiled helper, no new forms) before the SIPOLL store in `si_main`, update the header comment with the arming step, and RE-PROBE with the pinned producer (iteration budget: compile 2 of 3; the frozen counting rule is unchanged), recording an amendment to `16-GATE-DECISION.md` with the new digests (source, report, ELF). A new plan 18-00 does this first (wave 0); 18-01 then copies the amended source and derives the model from the amended header. If the re-probe exceeds the cut after constraining the source, stop with a blocker. The 18-01 executor's recorded timeline/tape notes (see 18-01-SUMMARY.md `## Blocker`) are planning input.

- Amendment (execution finding 2, 2026-12-02): compile 2 of the re-probe is within the cut with the same three new forms and margins (semantic 2, total 3) but its refused-word set grew from four to six words (0x4d820020, 0x53a30774, 0x53a307b6, 0x53c30774, 0x53c307b6, 0x7c83396e); the two extra words differ from the compile-1 words only in the rS register field (r30 instead of r29): a compiler register-allocation shift, not a new form. DECISION: accept compile 2 as the deciding variant (compile 2 of the budget of 3 is consumed; do NOT regenerate: reuse the preserved artifacts in `build-phase18/18-00-compile2/` (gitignored, byte-for-byte what `--generate` produced) after verifying their digests: si_guest.c 829bfe20..., probe.elf 8b866709..., probe-report.json d4a21616...). The stop rule is relaxed to: form set and counts unchanged AND every refused word equals a compile-1 refused word modulo register fields. The interpreter forms of 18-02 are implemented generally (any RS/RA/RB/SH/MB/ME encoding), with independent vectors covering BOTH register variants of the compiled rlwimi words (rS r29 and r30); 18-02's hard-coded word lists become the six words.

### Claude's Discretion
Plan splitting (expected 8-10 plans in dependency order: forms, guest admission, native tests, admission of check.py edit, consumer route, mutants, docs, close) is at Claude's discretion; keep each plan within one executor context (<= 3 tasks), use draft file names until the final landing task of each stage, and keep canonical lanes green at every commit.

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `tools/build_vi.py`, `tools/build_compiled.py`, `tools/build_surface.py`, `tools/producer.py`, `tools/probe_si.py`: pinned-producer admission patterns; `fixtures/vi`, `fixtures/compiled`, `fixtures/si-probe` as precedents/inputs.
- `tests/video_api.c` (`video_guest_oracle`, split invariance, exit-42 controls), `tests/compiled_api.c`, `tests/forms_api.c`, `tools/forms_reference.py` (form vectors).
- `consumer/main.c`, `tools/package_check.py` (installed/relocated consumer routes, package evidence names, receipts).
- `tools/si_reference.py` (oracle, tape-capable model), `src/si.h`, public pad API in `include/gamecubicle/gamecubicle.h`.

### Established Patterns
- Literal oracle committed before the admitted product; exact stderr markers on exit-42 controls; canonical check enrolls names exactly; draft-file-then-marker landing; mutant campaigns outside ctest.

### Integration Points
- `src/machine.c` `step()` (three new forms), `CMakeLists.txt` (si_guest_api target), `tools/check.py` (one admission), `consumer/CMakeLists.txt`, `docs/`.

</code_context>

<specifics>
## Specific Ideas

- Say plainly in every document that green evidence is rule-following against project-defined rules, not hardware accuracy, and that nothing here claims libogc or retail compatibility.
- Record the milestone cost bound check with minima and load, and state the serial-lane results as recorded rather than hiding them.

</specifics>

<deferred>
## Deferred Ideas

- Interrupt delivery re-run of the same guest (v0.7), libogc boot target, AI audio, GX, LibFuturo bridge, snapshots, hardware qualification, release/publication.

</deferred>
