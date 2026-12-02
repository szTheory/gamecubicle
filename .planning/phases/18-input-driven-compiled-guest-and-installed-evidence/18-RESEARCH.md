# Phase 18: Input-driven compiled guest and installed evidence - Research

**Researched:** 2026-12-01
**Domain:** C17 PowerPC interpreter forms, pinned-producer guest admission, Python independent oracle, installed-package evidence, gate (`tools/check.py`) enrollment and cost
**Confidence:** HIGH for in-repo mechanics (every gate and tool path below was read this session); MEDIUM for cost estimates (measured on a loaded shared host); MEDIUM for external source facts (fetched through a summarizing fetch tool; re-fetch the primary bytes when writing the log)

Provenance tags used below: `[VERIFIED: path:lines]` = opened this session, discrete values quoted verbatim; `[VERIFIED: measured]` = run in a scratch copy this session; `[CITED: url]` = fetched this session through WebFetch (a summarizing tool, so MEDIUM); `[ASSUMED]` = not verified, listed in the Assumptions Log.

## Summary

Phase 18 is mostly wiring and evidence, not new machine behavior. The three missing PowerPC forms are small additions to `step()` (a conditional `bclr`, `rlwimi`, `stwux`), the guest source is already fixed byte for byte by the SEAM-02 gate, and the admitted ELF very probably equals the existing `fixtures/si-probe/probe.elf` (same sources, same argv apart from the output file name). The real work is (a) an independent Python guest model that does not exist yet, (b) a `tools/build_si.py` that mirrors `tools/build_vi.py`, (c) the `--pad` consumer route and 15 package-evidence names, (d) one more reviewed edit of `tools/check.py`, and (e) a mutant campaign that must fit inside `canonical()`.

Eight findings change the plan and are not visible from CONTEXT alone (details in "Findings that change the plan"): the enrolled receipt tool `si_reference.py --tape-digest` does not exist; the enrolled reference check needs a new oracle group with at least one vector row; the guest runs about 49 million instructions over 18 to 19 fields (a frame wrap is once per two fields), at 392 Minstr/s normal and 151 Minstr/s under the sanitizers, so guest runs are cheap and the cost risk is elsewhere; the mutant campaign costs about 3 to 4 s per mutant cold (about 40 s) inside `canonical()` in both lanes, which breaks the +8 s bound unless the hook caches by input digest; one enrolled mutant candidate (`m->ticks >= next_tick` to `>`) hangs the test binary instead of failing it; `stwux` is currently an enrolled refused neighbor in `tests/forms_api.c` and `tools/forms_reference.py`; the marker files `fixtures/si/admission.json`, `tools/si_mutants.py` and `docs/si-deviations.md` land their stage the moment they exist, so every one needs a draft name; and `tests/surface_controls.py` hand-builds a package receipt that will fail when the `pad_output` key becomes required.

**Primary recommendation:** Execute in ten plans over seven waves (table in "Validation Architecture"): model amendment and forms first, then `build_si.py` and the draft admission, then the second `check.py` admission before any stage lands, then the draft test and consumer route, then land 18g, 18m and 18 in that order, each as one commit that includes the pin-file update. Keep the guest source byte-identical to `fixtures/si-probe/si_guest.c` (sha256 `210bc3e541747c55e67dc6989866959b3e6878aa5ec697242984aba2fed8eb60`).

<user_constraints>
## User Constraints (from CONTEXT.md)

Copied verbatim from `18-CONTEXT.md` (`<decisions>`, discretion and `<deferred>`).

### Locked Decisions

Inherited from the v0.6 synthesis/adversarial review, adopted under AUTONOMY.md, and Phases 16-17's verified results. Project-defined items are "spec-derived, hardware-unverified".

#### Gate state entering this phase (binding)
- SEAM-02 outcome is **within-cut**; GUEST-01/02 and PKG-01 stay in v0.6. The deciding draft is `fixtures/si-probe/si_guest.c` (sha256 `210bc3e5...eed8eb60`), probe report `fixtures/si-probe/probe-report.json`, gate note `.planning/phases/16-probe-device-seam-and-si-register-file/16-GATE-DECISION.md`. It needs 3 new forms: conditional `bclr` BO 12, `rlwimi` (2 words), `stwux`. The final admitted guest source must be that source, or the plan must re-probe with the pinned producer (cut: 6 total / 5 semantic) and record a new gate note; do not change the source silently after the decision. Phase 18 owns implementing the three forms in the interpreter, each with independent vectors (`tools/forms_reference.py` style) and the usual refusal neighbors.
- `tools/check.py` is frozen except through ONE new reviewed admission in this phase (Amendment below). Stages 18, 18g and 18m are already enrolled as marker-gated data with fixed names; conform to them (listed next).

#### Enrolled stage data to conform to (read the rows in `SI_STAGES` to confirm)
- Stage 18 (marker `docs/si-deviations.md`): headings Deviations / Source-reading log / libogc PAD_Init first contact / Interrupt re-run in v0.7; `docs/qualification.md` headings "SI qualification" and "SI limits"; `docs/libfuturo-fit.md` heading "Input contract gaps"; phrases "spec-derived, hardware-unverified", "rule-following, not hardware accuracy", "no SI interrupt delivery", "no libogc or retail compatibility claim" in the deviations and qualification docs; package name `consumer_guest_time`.
- Stage 18g (marker `fixtures/si/admission.json`): CTest `si_guest_api` with ten cases (`si_guest_layout`, `si_guest_tape_neutral`, `si_guest_tape_corners`, `si_guest_tape_trigger_click`, `si_guest_tape_buttons`, `si_guest_tape_four_ports`, `si_guest_tape_disconnect`, `si_guest_rumble`, `si_guest_split_invariance`, `si_guest_controls`); exit-42 controls `--wrong-byte`, `--wrong-port`, `--swap-trigger-click`, `--swap-word` with markers `SI_GUEST_WRONG_BYTE`, `SI_GUEST_WRONG_PORT`, `SI_GUEST_SWAP_TRIGGER_CLICK`, `SI_GUEST_SWAP_WORD`; sources `fixtures/si/{si_guest.c,start.s,link.ld,recipe.json,oracle.json,admission.json}`, `tools/build_si.py` (hooks prepare / generate-outputs / check / self-test with marker `SI_BUILD_SELFTEST_PASS cases=N`), `tests/si_guest_api.c`; artifacts `generated/si.elf`, `generated/si_fixture.h`, `si-proof.json`; fixture product `si.elf` bound to `fixtures/si/admission.json`; 15 package-evidence names (`initial_pad`, `relocated_pad`, `pad_native_inventory`, `pad_offline_generation`, `pad_fixture_identity`, `pad_output_identity`, `pad_input_refused`, `pad_reader_bounds`, `pad_wrong_result_refused`, `pad_fixture_identity_refused`, `pad_reset_keeps_pads`, `pad_partition_replay`, `pad_wrong_split_refused`, `pad_refusal_matrix`, `pad_tstart_control`); receipt key `pad_output`; doc heading "Installed pad qualification" in `docs/qualification.md`.
- Stage 18m (marker `tools/si_mutants.py`): isolated campaign hook (900 s timeout, args `--build-dir {B} --campaign`), mutants `ge_vs_gt`, `latch_point`, `port_stride`, `region_fall_through`, `rumble_polarity`, `stick_xy_swap`, `trigger_vs_click`, `write1_clear`, plus `unmutated_control`; runs outside ctest, serially; a timeout, build error or survivor is never a detection.
- If the enrolled names prove wrong for the real design, the single new admission (below) may change them; otherwise keep them.

#### Second reviewed admission of tools/check.py (Amendment) - Reversibility: costly
- Phase 18 performs exactly ONE further reviewed `tools/check.py` edit plus one `--admit`, scheduled in a dedicated plan BEFORE the stage-landing tasks (so landing is gated by the stronger gate). It closes the deferred items recorded in LESSONS.md and review reports: mechanical comparison of the pinned expected stage set inside the gate (WR-02: a deleted marker must fail the gate), `validate_si_hook` requiring a `pattern` for build hooks (IN-01), enrolling the private symbols for the seams that exist (`gc_test_si_events`, IN-02, and any Phase 17 seam note), `fixtures/si-probe/probe.elf` in `SI_BASE_SOURCES`, plus any enrolled-name corrections. It follows the Phase 16 recipe: scratch-tree rehearsal first, edit commit and admission commit separate (admission diff = `source_sha256` only; revert any incidental `reference_tools` rewrite), canonical lanes green three times per lane plus one serial run after. After it no further check.py edit is allowed in v0.6.

#### Guest and tape (GUEST-01, GUEST-02) - Reversibility: costly
- Original freestanding C guest (no libogc, SDK or protected content) admitted exactly as the VI and compiled guests were: source, recipe, pinned producer (Zig 0.17.1 argv from `tools/build_surface.py`), product digest, and a literal oracle committed BEFORE the admitted product (ordering verifiable by git). The guest polls four ports through raw SI registers (SIPOLL/INBUF), moves and recolors pixels in the double-buffered VI XFB per input and drives rumble through the motor field. The tape is literal: neutral, corner deflections, analog trigger 0x80 with click clear, analog 0 with click set, all buttons, four ports differing, a disconnect held across a field. Native tests compare every raw scanned-out pixel of each field and the rumble output to the literal tape with the four exit-42 controls enumerated above.
- The Python guest model (ORACLE-02) is extended in `tools/si_reference.py` only through commits whose subject contains `model amendment`, and the guest oracle (`fixtures/si/oracle.json`) is derived independently of the C (literal tables, not a run of the guest). All single-source or project-defined items stay labeled "spec-derived, hardware-unverified" with a source-reading log and license retrieval dates (libogc, libjoybus, YAGCD terms; Dolphin read for facts only).

#### Installed consumers (PKG-01) - Reversibility: costly
- The two existing installed/relocated consumer builds (`consumer/main.c`, `tools/package_check.py`) gain a `--pad` route that replays the literal tape through the installed header and archive, reads video and rumble through the public API and compares all bytes, including reset-keeps-pads, replay under three partitions plus a wrong-split control, a refusal matrix and a TSTART/TCINT control. Legacy routes and goldens are unchanged; no third consumer build. The installed consumer also calls `gc_read_guest_time` (DEBT-01).

#### Canonical inventories and cost (PKG-02) - Reversibility: costly
- Named SI inventories, third-to-fourth-profile allocation-failure coverage (already in `allocation_api`), one seeded SI write-stream fuzz (already enrolled in `si_transfer_api`), the planted-mutant campaign via stage 18m with an unmutated control, split-invariance properties without rebuilding the guest. Lane totals at or under the baseline plus 8 s measured as interleaved minima of at least five runs on the gated `-j4` lane with load recorded; the serial-lane overruns recorded in Phases 16-17 are reported honestly (serial is a fallback lane).

#### Public documents (PKG-03, DEBT-01) - Reversibility: costly (public wording)
- `docs/si-deviations.md` states exact limits and deviations (no interrupts, audio, GX/EFB, PAL, hardware timing, transfer latency, TSTART never busy, libogc `PAD_Init`), labels every single-source or project-defined SI item, records the libogc `PAD_Init` first-contact list (SIEXILK, VI offset 0x6C, decrementer alarms, SI interrupt, low memory), refreshes the LibFuturo input-contract gaps (read-only, dated) and commits v0.7 to re-run the same guest behavior under interrupt delivery. DEBT-01: the false phrase is already reworded (Phase 16); the `docs/libfuturo-fit.md` phrase gate, the installed consumer `gc_read_guest_time` call and the SI probe self-test enrollment are verified here.

#### Decided autonomously
- [Guest] Q: "Guest drawing rules and layout" -> Selected: "keep the draft guest's rules from fixtures/si-probe/si_guest.c; any rule change requires a re-probe" - fixed by the gate; changing it moves the digest.
- [Tape] Q: "Tape representation" -> Selected: "literal tuples (tick, port, pad record) in oracle.json and as a C table shared by si_guest_api and the consumer via a generated header" - file-local, regenerated by build_si.py.
- [Tools] Q: "build_si.py structure" -> Selected: "copy the build_vi.py mechanisms (prepare/generate-outputs/check/self-test, pinned producer, admission binding)" - small copied mechanism, tool-local.
- [Mutants] Q: "Mutant harness" -> Selected: "git-archive scratch copies, one build per mutant, JSON record, unmutated control first" - Phase 16/17 pattern, tool-local.
- [Docs] Q: "Deviations page layout" -> Selected: "the four enrolled headings plus a table of project-defined items" - doc layout.

### Claude's Discretion
Plan splitting (expected 8-10 plans in dependency order: forms, guest admission, native tests, admission of check.py edit, consumer route, mutants, docs, close) is at Claude's discretion; keep each plan within one executor context (<= 3 tasks), use draft file names until the final landing task of each stage, and keep canonical lanes green at every commit.

### Deferred Ideas (OUT OF SCOPE)
- Interrupt delivery re-run of the same guest (v0.7), libogc boot target, AI audio, GX, LibFuturo bridge, snapshots, hardware qualification, release/publication.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| GUEST-01 | Original freestanding C guest admitted with source, recipe, producer, product and independent oracle ancestry; polls four ports, draws into the double-buffered XFB, drives rumble | Guest read in full (Q2); `build_si.py` mirrors `build_vi.py` (Q3); the three forms (Q1); product probably byte-equal to `probe.elf` (Q3) |
| GUEST-02 | Native tests compare every raw pixel of each scanned-out field and the rumble output to a literal tape; four exit-42 controls | Timeline model, tape design, ten case slices, marker format limits (Q2); one shared guest run per process to stay cheap |
| ORACLE-02 | Python guest model authored from the comment algorithm before the implementation by a separate plan; single-source items labeled; source-reading log with retrieval dates | `si_reference.py` has no guest model today; `--tape-digest` missing; `GROUPS` lacks the group; fetch results and dates (Q2, Q8) |
| PKG-01 | `--pad` route in the two installed consumers, 15 evidence names, `pad_output` receipt key | `package_check.py` structure and the satisfiability review of every enrolled name (Q4) |
| PKG-02 | Named SI inventories, mutant campaign with control, split invariance, lane totals at most baseline plus 8 s | Campaign design, caching requirement, cost model and measurement protocol (Q6, Q7) |
| PKG-03 | Public deviations page, limits, libogc first-contact list, LibFuturo refresh, v0.7 commitment | Doc inventory and gate checks (Q8) |
| DEBT-01 | Phrase gate in `libfuturo-fit.md`, `gc_read_guest_time` in the installed consumer, SI probe self-test enrolled | Already enrolled in `docs()` and `canonical()`; only the consumer call and its evidence name remain (Q4, Q8) |
</phase_requirements>

## Project Constraints (from CLAUDE.md / AGENTS.md)

- Portable C core, C17 strict (`-std=c17`, `-Wall -Wextra -Wpedantic -Werror` on every target); no Rust or C++ for this phase. [VERIFIED: CMakeLists.txt:23-28]
- Do not obtain or commit protected firmware, games, SDKs or raw saves. Fixture source, build tools, generated bytes and redistribution are admitted separately with exact provenance and independent expected-result ancestry.
- Treat executable/container inputs as bounded untrusted data (the consumer reader caps and strict JSON loaders already follow this).
- Follow `.planning/AUTONOMY.md`: adopt supported reversible choices; ask only for material scope, authority, risk, cost or irreversible action. Automate verification early with negative controls and explicit test inventories; inspect CI cost after runs; prefer small flat dependencies; record reusable lessons.
- Separate owner decisions, proposals, code observations, historical reports, newly executed evidence and unknowns. Speak plainly; end with outcome, blocker, next actor.
- Public artifacts (docs, README, headers) are self-contained with public citations; no personal paths, private workspace history, credentials or protected content. Sibling projects are read-only (the LibFuturo check may read only). Do not inherit another project's milestone, license, publication approval or workflow chain.
- Copy small mechanisms instead of adding dependencies (memory: prefer copy over dependency). Run shells as bash for plan verify commands; the user's default shell is zsh. No emojis.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Three new PowerPC forms | Core interpreter (`src/machine.c` `step()`) | Independent ISA reference (`tools/forms_reference.py`) | Forms are machine behavior; vectors are derived outside the C |
| Guest drawing, polling, rumble | Original compiled guest (`fixtures/si/*`) | Core SI/VI devices (`src/si.h`, `src/vi.h`) | The guest is data; the devices are already implemented in Phases 16-17 |
| Independent expected pixels and rumble | Python oracle (`tools/si_reference.py`, `fixtures/si/oracle.json`) | none | Derived from the comment algorithm and the poll rules, never from a guest run |
| Admission, offline regeneration | Python tool (`tools/build_si.py`) | Pinned producer (explicit archive only, never canonical) | Mirrors `build_vi.py` |
| Native proof of guest behavior | C test (`tests/si_guest_api.c`) | Gate (`tools/check.py`) validates inventory and markers | Same pattern as `video_api` |
| Installed replay | Consumer (`consumer/main.c`) via public API | `tools/package_check.py` as independent verifier | Consumer holds its own literal tape; verifier compares digests to the oracle |
| Marker-gated enrollment, stage pin | Gate (`tools/check.py`) | Tracked pin file | One reviewed admission |
| Mutant campaign | Isolated tool (`tools/si_mutants.py`) | Gate hook (900 s timeout) | Outside ctest, serial, never counts a timeout as detection |
| Public limits | Docs | Gate heading/phrase checks | Headings and phrases are mechanical; claim accuracy is review |

## Standard Stack

No new external packages are introduced. Everything is C17, CMake, the Python standard library and the already pinned producer.

### Core
| Component | Version | Purpose | Why standard here |
|-----------|---------|---------|-------------------|
| C17 core + CTest executables | existing | forms, device, guest test | Project language; every test prints a JSON case inventory `[VERIFIED: tests/video_api.c:2046-2112]` |
| CMake | 4.4.3 on this host | build, install, CTest | `[VERIFIED: cmake --version]` |
| Python stdlib | 3.15.2 on this host (default `python3` here) | tools, oracle, gate | `[VERIFIED: python3 --version]` |
| Zig 0.17.1 aarch64-macos (Clang 22.1.8) | pinned, archive sha256 `75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d` | explicit `--admit`/`--rebuild` only | `[VERIFIED: tools/build_surface.py TOOLCHAIN, printed this session]`; archive present in the local producer cache |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Shared generated tape header (CONTEXT "decided autonomously") | Tagged literal tape in `tests/si_guest_api.c` plus a hand-copied literal table in `consumer/main.c` | The consumer source dir contains only `CMakeLists.txt` and `main.c` (`tools/package_check.py:150`) and its header comment says "no producer test or generated headers" (`consumer/main.c:5`), so it cannot include a generated header anyway. Tagged literals reuse the existing `ref:` check. Recommended; record as a deviation from the autonomous decision. `generated/si_fixture.h` stays the product-bytes header as enrolled. |

**Installation:** none.

**Version verification:** `npm`/`pip`/`cargo` are not used.

## Package Legitimacy Audit

No external packages are installed or recommended in this phase, so the gate (`package-legitimacy check`) has nothing to evaluate.

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| none | - | - | - | - | n/a | n/a |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Findings that change the plan

Numbered so plans can cite them.

**F1. `--tape-digest` does not exist.** The gate calls `si_reference.py --tape-digest` and requires one JSON line whose keys are exactly `{"fields","bytes","fnv1a64","rumble_fnv1a64"}`: `[VERIFIED: tools/check.py:581-589]` quote: `if not isinstance(value, dict) or set(value) != {"fields", "bytes", "fnv1a64", "rumble_fnv1a64"}`. `main()` of `tools/si_reference.py` has only `--check --as --check-doc --self-test --tags --rows --file` `[VERIFIED: tools/si_reference.py:1981-1988]`. It must be added in the model amendment. Types must match what `package_check.py` writes into the receipt (`same_value` is type-strict, `tools/check.py:733-741`); use int, int, 16-hex string, 16-hex string like `vi_output` does.

**F2. The enrolled reference check needs a new oracle group and at least one vector row.** Stage 18g enrolls `reference=("tests/si_guest_api.c",)` `[VERIFIED: tools/check.py:208]`. `check_file` resolves the group from the file name and `GROUPS = ("si_api.c", "si_transfer_api.c", "pad_api.c")` `[VERIFIED: tools/si_reference.py:44,1652-1655]`, and the gate pattern is `SI_REF_PASS vectors=([1-9][0-9]*) tags=([1-9][0-9]*)` `[VERIFIED: tools/check.py:147]`, so `vectors=0` fails. The model amendment must add the group `si_guest_api.c` with tagged literals AND at least one executed word-vector row (for example a hand-assembled SIPOLL arm vector built with `build_vector`). Draft files are checked with `--check tests/si_guest_api_draft.c --as si_guest_api.c` (the `--as` option exists, `tools/si_reference.py:1983`).

**F3. Time scale: a frame wrap is once per two fields, the guest needs 9 frame wraps.** `vi_boundary` restarts `frame_half_line` only on the first field of a frame, and the DI0 compare fires when `frame_half_line == 2u * (vct - 1u)` (+1) `[VERIFIED: src/vi.h:203-216]`; the guest programs line target 1 (`vi[VI_DI0_HIGH] = 0x1001u`, `fixtures/si-probe/si_guest.c:202`). So `wait_wrap` returns once per frame (16,216,200 ticks, 5,405,400 retired), eight `frame_body` calls plus the final wait are 9 frames, about 18 fields and about 48.6 million retired instructions, unlike the VI guest's 8 fields. The first guest field serial count to observe the final rumble stop is 19. `[VERIFIED: measured]` the interpreter runs the VI guest (21.6 M retired) in 0.055 s normal and 0.143 s in a sanitizer-instrumented library, so one SI guest run costs about 0.15 s normal and 0.35 s sanitizer plus per-field copy and compare. Guest runs are cheap; run the guest once per process and let the ten cases check slices of the shared record.

**F4. The mutant campaign cannot run uncached inside `canonical()` without breaking the +8 s bound.** `canonical()` runs the campaign hook in both lanes after the SI exit-42 controls `[VERIFIED: tools/check.py:1956-1961]`, inside the timed window. `[VERIFIED: measured]` one mutant (rebuild four targets, run four test binaries, scratch copy of HEAD) took 2.5 to 4.0 s at load average about 14; nine mutants plus control is about 35 to 45 s per lane run. Phase 17 close minima were 13.87 s normal and 14.76 s sanitizer against bounds of 26.48 s and 29.70 s (`.planning/phases/16-*/16-BASELINE.md`, `.planning/LESSONS.md`). Design: `tools/si_mutants.py --campaign` keys a cache file in `{B}` on a sha256 over every file the campaign depends on and replays the stored outcome line on a hit; a miss runs the whole campaign. Report cold and warm numbers separately at close (env var `GC_SI_MUTANTS_FRESH=1` forces a cold run; `run_si_hook` passes no env, so the child inherits the caller's environment, `tools/check.py:541-544,1333-1354`).

**F5. `ge_vs_gt` at the VI deadline hangs.** `[VERIFIED: measured]` changing `m->ticks >= m->vi.next_tick` to `>` (`src/machine.c:725`) made `pad_api` run past 180 s (killed, rc 143). A timeout is never a detection (CONTEXT), so the hook would fail. Use a mutant that fails fast. Measured candidates, each detected by named SI cases in 2.5 to 4 s (table in Q6): `port>=GC_PAD_PORTS` to `>` at `src/machine.c:806` (detected by `pad_set_refusals`) and the `gc_read_pad_output` twin at `:817` (`pad_output_refusals`). Every per-test run in the harness needs its own timeout (60 s suggested) and a timeout outcome string.

**F6. `stwux` is an enrolled refused neighbor.** `tests/forms_api.c:893-894` carries `0x7C64296Eu /* ref:neighbor_stwux.word */` in `neighbor_words`, which `forms_nonmemory_refusals` runs with `GC_UNSUPPORTED` `[VERIFIED: tests/forms_api.c:974-980]`, and `tools/forms_reference.py:394-409` lists `("stwux", "stwux 3,4,5", x_form(31, 3, 4, 5, 183))` in `NEIGHBORS`, whose derive step requires `decode(word) is None` `[VERIFIED: tools/forms_reference.py:576-580]`. Implementing `stwux` makes that neighbor fail. Remove it from both lists in the same commit and move it to a vector. No other test depends on the three forms being refused (grep over `tests/*.c` found only this word; `compiled_api` keeps `bclrl` 0x4e800021 and `bcctr` 0x4e800420 refused, which stay refused).

**F7. Three markers land a stage when created.** `si_stages_landed` treats existence of the marker file as landing and then requires every listed source `[VERIFIED: tools/check.py:251-264]`. Creating `fixtures/si/admission.json` (what `build_vi`-style `--admit` writes), `tools/si_mutants.py` or `docs/si-deviations.md` therefore makes the gate demand everything else at once. Draft names until the landing commit: `fixtures/si/admission.draft.json` (or a build_si `--draft` flag), `tools/si_mutants_draft.py`, `docs/si-deviations.draft.md`.

**F8. `tests/surface_controls.py` hand-builds a receipt.** `[VERIFIED: tests/surface_controls.py:419-436]` it assembles `status, evidence, archive_sha256, header_sha256, fixture_sha256, producer_builds, consumer_builds, surface_output, vi_output` and calls `check.validate_package_receipt`. Once `pad_output` is in `receipt_keys` that case fails (a Phase 15 lesson, `.planning/LESSONS.md`). Add `receipt["pad_output"] = check.si_pad_output_expected()` when `"pad_output" in check.si_requirements()["receipt_keys"]` in the same landing commit.

**F9. `package_check.py` hard-codes fixture names and the final evidence equality.** `fixture_names = ("original-dol.dol","original-homebrew.elf","compiled.elf","surface.elf","vi.elf")` and `require(set(expected_fixtures)==set(fixture_names), ...)` `[VERIFIED: tools/package_check.py:153-157]`; `guest_outputs` lists names that must not leak into the installation (`:154-155`); the end requires `evidence == REQUIRED` exactly (`:477`). At 18g landing `si.elf` becomes a fixture product, so both tuples need it; and every new evidence name must be emitted only when the gate requires it, otherwise a draft run with extra names fails the equality. Use a helper that adds a name only if it is in `REQUIRED`, and keep the pad route inert until the marker lands.

**F10. The committed product has no enrolled home.** Stage 18g `sources` lists no ELF `[VERIFIED: tools/check.py:209-211]`. Offline regeneration cannot invoke the producer, so a committed product is needed (VI keeps `fixtures/vi/fixture.elf`, which is in the VI producer evidence sources). Add `fixtures/si/fixture.elf` to the 18g `sources` in the single admission; the stale-evidence mutator already knows the name `fixture.elf` (flips byte 400, `tools/check.py:1742-1744`). The admitted product should be byte-identical to `fixtures/si-probe/probe.elf` (2,520 bytes, sha256 `7f21adc3bc2ce20c044ee6bff976f3b66884ae6843d0018baaa093e841d8008b`): same three sources, same argv except `-o si.elf`; confirm with `--rebuild`; if equal, record it as a determinism cross-check. `[ASSUMED]` equality (A3).

**F11. `pad_tstart_control` and `pad_refusal_matrix` cannot be produced by the guest product alone.** A TSTART is a guest store; the host API has no transfer call. The consumer needs a small in-memory hand-assembled DOL (the existing `synthetic()` builds words, and `forms_api.c:build()` shows the DOL header layout) loaded on `GC_PROFILE_HOMEBREW_SI` that stores SICOMCSR with TSTART and reads it back (TCINT set, TSTART reads 0), plus API-level refusals (`gc_set_pad_port`, `gc_read_pad_output`). All 15 enrolled names are otherwise satisfiable (Q4).

**F12. `reset-keeps-pads` and the sampling rule need one rule written down.** `gc_reset` keeps the host store (`src/machine.c:333`, `si_reset` zeroes only guest state). After a reset the guest reruns from tick 0 against the kept pads, so the first polls of field 2 see the pads set before the reset, and the rumble generation counters restart from zero. Put this in the oracle as its own literal expectation.

**F13. Case-name constraints from the gate.** Reports are exact name sets and each case needs `checks >= 1` `[VERIFIED: tools/check.py:1364-1395]`; mutant outcomes must be `detected:<name>` where `<name>` is in the union of the landed SI inventories `[VERIFIED: tools/check.py:563-578,296-297]`; exit-42 lines must be exactly one stderr line, no stdout, fullmatch `EXPECTED_<TAG>( [a-z_]+=[0-9A-Za-z_]+)+` `[VERIFIED: tools/check.py:377-391]`, so field names are lowercase with underscores and values cannot contain `-`, `0x`-less negatives or spaces.

**F14. Fixture JSON shape is load-bearing for the stale-evidence control.** `oracle.json` needs a string key `ancestry`, `recipe.json` needs a list `argv` whose first element is a string `[VERIFIED: tools/check.py:1722-1726]`; other JSON names in the probe list raise `unclassified JSON package-stale probe` `[VERIFIED: tools/check.py:1739-1740]`. A pin file in `SI_BASE_SOURCES` must not be `.json` (or the mutator must be extended): use a plain text pin.

## Q1. Interpreter forms

### How `step()` works today `[VERIFIED: src/machine.c:478-676]`
`step(m, word)` decodes `op = word >> 26`, `rt`, `ra`, `rb` slices, `base = ra ? gpr[ra] : 0`, `family = homebrew_family(m)` (every profile except synthetic, `:109`), then a `switch`. Any unlisted word returns `GC_UNSUPPORTED` (`:672`) with no state change; the caller adds retirement and ticks only on success (`:718-722`). Existing relevant code:

- `rlwinm` (case 21, `:490-504`): refuses `!family || (word & 1u)`; mask built by a loop from `mb` through `me` with wrap (`for (unsigned bit=mb;;bit=(bit+1u)&31u) { mask |= UINT32_C(1) << (31u-bit); if (bit==me) break; }`); result `r->gpr[ra]=rotated & mask`.
- `blr` (case 19, `:582-585`): `if (!family || word!=UINT32_C(0x4e800020)) return GC_UNSUPPORTED; next=m->lr & ~UINT32_C(3); break;`
- `stwu` (case 37, `:586-598`): `if (op==37 && (!family || !ra)) return GC_UNSUPPORTED;` then EA, `mem_write32` fault returns `GC_MEMORY_FAULT`, then `if (op==37) r->gpr[ra]=address;` (store before update).
- `lwzux` in case 31 (`:519-527`): refuses `!ra || ra==rt`; update after success.
- `bc` (case 16, `:651-671`): BO 4 or 12 only, `unsigned condition = (r->cr >> (31u - ra)) & 1u; if (condition == (rt == 12u))`.
- Only CR0 is ever written (compares and `andi.`), the other seven fields stay zero `[VERIFIED: :539-543, :599-606]`.

### Words the guest uses `[VERIFIED: parsed from fixtures/si-probe/probe.elf this session]`
- conditional `bclr`: one word, `0x4d820020` at `0x800034d4` = BO 12, BI 2 (CR0 EQ), LK 0, BH 0. The same function returns early when no new data (`port_step`). `[VERIFIED: measured]` the unmodified engine stops on it: `speed probe.elf` ended with `stop=2` at pc `0x800034d4` after 59 retired.
- `rlwimi`: `0x53a307b6` = rlwimi 3,29,0,30,27 and `0x53a30774` = rlwimi 3,29,0,29,26, both Rc 0, both SH 0 and MB greater than ME (wrapped mask). The vectors must include wrap masks.
- `stwux`: `0x7c83396e` = stwux 4,3,7 (RS 4, RA 3, RB 7, Rc 0), RS differs from RA.

### Recommended implementation (prescriptive)
Keep every refusal rule used by the neighbors (family gate, reserved bits, Rc, LK):

```c
/* case 19 */
case 19:
    if (!family) return GC_UNSUPPORTED;
    if (word == UINT32_C(0x4e800020)) { next = m->lr & ~UINT32_C(3); break; }       /* blr, unchanged */
    /* bclr BO=12 (branch if the CR bit is set), BI free, BH=0, LK=0: exactly 0x4d800020 | BI << 16 */
    if ((word & ~UINT32_C(0x001f0000)) != UINT32_C(0x4d800020)) return GC_UNSUPPORTED;
    if ((r->cr >> (31u - ra)) & 1u) next = m->lr & ~UINT32_C(3);
    break;                                                                           /* not taken: PC+4 */

/* new case 20: rlwimi RA,RS,SH,MB,ME (Rc=0 only); share the mask loop with case 21 via a static helper */
case 20: {
    if (!family || (word & 1u)) return GC_UNSUPPORTED;
    /* sh, mb, me and rotated exactly as case 21 */
    r->gpr[ra] = (rotated & mask) | (r->gpr[ra] & ~mask);
    break;
}

/* inside case 31, before the final return GC_UNSUPPORTED */
if (family && (word & UINT32_C(0x7ff)) == (183u << 1)) {         /* stwux: Rc must be 0 (bit 31) */
    if ((word & 1u) || !ra) return GC_UNSUPPORTED;
    const uint32_t address = r->gpr[ra] + r->gpr[rb];
    if (mem_write32(m, address, r->gpr[rt])) return GC_MEMORY_FAULT;   /* RA unchanged on a fault */
    r->gpr[ra] = address; break;                                      /* store of the old RA when RS==RA */
}
```
Source for the semantics: PowerPC PEM chapter 8 pseudo-code for `rlwimi` (rotate, `MASK(MB,ME)`, insert under mask), `bclr` BO field decoding and `stwux` (update form invalid when RA=0). `[ASSUMED]` from training knowledge; the independent Python reference (not the C) must be written from the manual text and its known answers recorded (A1). Refactor note: moving the rotate/mask lines of case 21 into a helper must not change `rlwinm` results (the `forms_api`/`compiled_api` vectors for `rlwinm` guard this).

BO neighbors that must remain refused (word-level, add as tagged refusals): BO 4 (`bclr` branch if false, `0x4c820020`), BO 20 variants with BH nonzero or LK 1, BO 16/18 (CTR forms), BO 13/15 (hint bits), LK 1 on BO 12 (`0x4d820021`), `bcctr` `0x4d820420`. `rlwimi.` (Rc 1, `0x53a307b7`) and `stwux` with Rc 1 (`0x7c83396f`) and with RA=0 refused; synthetic profile refuses all three.

### Vectors (`tools/forms_reference.py` and `tests/forms_api.c`)
- Case placement without any gate change: `forms_update_indexed` gets `stwux` vectors (RS != RA, RS == RA stores the old RA, EA computed from RA+RB, fault leaves RA and memory unchanged, last RAM word, misaligned EA faults); `forms_logical` gets `rlwimi` vectors (SH 0, 31, MB == ME, MB == ME+1 full mask, MB > ME wrap, the two compiled words, RA initial bits preserved outside the mask); `forms_compare_record` gets the `bclr` BO 12 vectors (BI 0 LT, 1 GT, 2 EQ taken/not taken, BI 3 SO never set, BI 4+ never set; LR low bits cleared on taken); refusal words go to `forms_nonmemory_refusals` through the existing `refusals`/`neighbor_words` tables. The 12 case names `FORMS_REQUIRED` are exact `[VERIFIED: tools/check.py:75-78]`, so no new case name is allowed.
- Harness limits: `regs_are` asserts `lr == 0 && ctr == 0` and `pc` equals the next word `[VERIFIED: tests/forms_api.c:67-74]`, and `State` in the reference has no pc or lr `[VERIFIED: tools/forms_reference.py:107-127]`. `bclr` needs a branch vector type (`word, cr_in, lr_in -> pc_out`) in both files; use `mtlr` (`0x7c0803a6 | rs<<21`, accepted at `src/machine.c:560-563`) to set LR in the program prologue.
- `time_mmio` fuzz: the 192 programs are generated from `lis/ori/addi/stb/sth/stw/lhz/lwz/lwzx/b` only `[VERIFIED: tests/time_mmio_api.c:1851-1935]`; no new form enters. `homebrew_api` campaign outcomes are container admission counts, not execution `[VERIFIED: tests/homebrew_api.c:364-391]`.
- Probe table: `tools/probe_si.py` frozen region is a port of `step()` at revision `3795f13` (`INTERPRETER_AT_PHASE_START`, lines 80-118 here); it is not updated and must not be. `--check` replays the recorded report offline, so adding forms changes nothing there. `docs/homebrew-profile.md` lines 95-111, 139-144 and 546 describe "twelve forms" and the implemented subset and need updating by hand.
- Capability and inventory values do not change (`profile_desc`, `src/machine.c:124-129`; 7735 for SI).

## Q2. Guest design, tape and oracle

### What the guest does `[VERIFIED: fixtures/si-probe/si_guest.c:10-52,201-233]`
Header algorithm (quote): "Polling: store one 32-bit word to the poll register: 246 lines between polls, 2 polls, all four ports enabled, no vertical-blank copy (value 0x00F602F0)." Setup: `vi[VI_DI0_HIGH]=0x1001; vi[VI_DI0_LOW]=0x0001; vi[VI_STRIDE]=0x2850; flip(0x0010,0x0000,0x0010,0x0500); vi[VI_DCR]=0x0001; si[SI_POLL_WORD]=0x00F602F0;` then four passes of `frame_body(XFB_B); sync; wait_wrap; flip(0x1008,0x0000,0x1008,0x0028); frame_body(XFB_A); sync; wait_wrap; flip(0x0010,0x0000,0x0010,0x0500);`, a final `wait_wrap` that stores 8 to mailbox word 0, and `port_stop` on all four ports. `wait_wrap` is bounded by `WAIT_LIMIT 4000000u`.
- Frame body: reads SISR once; per port, if RDST (bit 5 of the pre-shifted field) it reads INBUFH then INBUFL, stores them and a sample count in the mailbox row, chooses motor `1` if `low & 0x80` else `2` if `low & 0x8000` else `0`, writes `0x00400300 + motor` to OUTBUF and stores `0x80000000` to SISR (a store the register file ignores, `si_write32` masks bits 31 and 30 `[VERIFIED: src/si.h:307-313]`). Then it draws from the kept words, always (new data or not): column = band origin (0, 80, 160, 240 words) + `(high >> 10) & 0x3F`; row group offset from the table by `(high >> 3) & 0x1F` (group offset = 2,560 words times the group); palette word index `(high >> 24) & 3`, upper half when `low & 0x80`; 8 rows by 8 words; the buffer is never cleared.
- Mapping to the wire (project-defined, `si_command` `src/si.h:214-224`): `high = ((b0 & 0x3F) << 24) | b1 << 16 | stick_x_wire << 8 | stick_y_wire` and `low = c_x << 24 | c_y << 16 | trigger_l << 8 | trigger_r`, where `b0 = (buttons >> 8) & 0x1F` and `b1 = (buttons & 0x7F) | 0x80`. So A and B (0x0100, 0x0200) pick the palette index, stick X high 6 bits pick the column, stick Y high 5 bits pick the row group, analog right trigger bit 7 picks the bright half and rumble 1, analog left trigger bit 7 picks rumble 2. Digital trigger clicks (0x20, 0x40) live in `b1`, affect `high` bits 22:16 only, and change neither colour, position nor rumble; this is what "analog 0 with click set" and "trigger 0x80 with click clear" must show.
- Layout `[VERIFIED: fixtures/si-probe/link.ld]`: `.text` at `0x80003100` (1,392 bytes in the compiled product), `.input` at `0x80004000` (260 bytes, 65 words: 32 palette, 32 row offsets, command word `0x00400300`), `.mailbox` NOLOAD at `0x80008000` (80 bytes), stack top `0x80010000`; entry `0x80003100`; the two buffers are fixed pointers `0x80100000` (A) and `0x81000000` (B) with no ELF segment, RAM is zeroed at reset (`src/machine.c:318`).

### Timeline (what the model must compute)
All ticks are model ticks, `K = 3` per retired instruction (`src/vi.h:10`), half-line 15,444 ticks, field 525 half-lines = 8,108,100 ticks, frame = 2 fields.
- Frame `k` starts at `(2k - 2) * 8,108,100`. `frame_body` of frame `k` runs within the first few thousand ticks of frame `k` (a wrap check, a flip, then about 3 thousand instructions), far earlier than the first poll of the field (half-line 15 = 231,660 ticks, `GC_SI_POLL_FIRST` `[VERIFIED: src/si.h:371]`). The poll interval is `2 * 246 = 492` half-lines (`si_poll_latch`, `:373-378`) so polls fall at half-lines 15 and 507 of every field after SIPOLL was latched; SIPOLL is latched at field end only, so the first polls are in field 2 (`si_boundary`, `:385-391`).
- Therefore body `k >= 2` reads the data of the last poll before it: field `2k-2`, half-line 507, tick `(2k-3)*8,108,100 + 507*15,444` `[ASSUMED]` arithmetic from the constants above, to be derived and cross-checked by `PollBeam` in the model. Body 1 sees nothing (no polls yet, kept words 0,0), so frame 1 draws the zero-state block (column = band origin, group 0, palette word `8n+0`) into B. Ports start as NONE (`Create starts with all ports NONE`), so the tape must attach pads before frame 2's poll.
- Rumble: body `k` writes OUTBUF; the next poll at half-line 15 of the same frame's first field delivers it (`si_poll_port` reads `s->outbuf[port]`, `src/si.h:339-364`), so motor changes appear at `(2k-2)*8,108,100 + 231,660`. A NONE set stops a running motor at the set tick (`si_host_set`, `:173-185`); a NONE port is polled as no-response and delivers nothing, but its OUTBUF keeps the old command, so a reattached port delivers the stale motor at the next poll before the guest rewrites it. The final `port_stop` writes motor 0 to OUTBUF after the ninth wrap; the stop reaches the output record at half-line 15 of field 19, so latch serial 19 is the first field after which rumble is all stop.
- Display: before the first flip buffer A is shown (zeros), frame 2 shows B (frame 1 drawing), frame 3 shows A (frame 2), and so on; frame 9 (fields 17 and 18) shows A with the drawings of frames 2, 4, 6 and 8. Field parity `(serial-1) % 2`, top field rows 0,2,4..., bottom field rows 1,3,5... (picture stride and bases `[VERIFIED: fixtures/vi/oracle.json:xfb_a/xfb_b]` for the same register programming).

### Tape and oracle design (recommended)
Seven observed states `S2..S8` (frame 1 is the empty state), tape sets at mid-field ticks between the two polls (for example field `2k-2`, half-line 100, tick a multiple of 3) so they are visible to the half-line 507 poll and invisible to the half-line 15 poll:
- S2 neutral: all four ports standard, no buttons, sticks 0 (wire 0x80), triggers 0 -> `high = 0x00808080` (column 32, group 16).
- S3-S4 corners: sticks at (-128,-128), (-128,127), (127,-128), (127,127) across the four ports (or two states if every port is to see all four corners).
- S5 triggers: R analog 0x80 with R click clear (rumble 1, bright palette), L analog 0x80 click clear (rumble 2), analog 0 with click set (rumble 0, plain palette), 0x7F boundary.
- S6 all buttons 0x1F7F on a port.
- S7 four ports differing.
- S8 a port set NONE and held across at least one poll and one body; trail stays, no new RDST, rumble stop at the set tick.
Literal data: `fixtures/si/oracle.json` carries `ancestry` (string, required by the stale control), the tape tuples `(tick, port, device, buttons, sx, sy, cx, cy, tl, tr)`, the 32 palette words and 32 row offsets, 32 block draws `(frame, port, column_words, group, palette_word)`, per-field FNV-1a-64 digests (19), rumble expectations per field and port `(motor, generation)`, `change_tick` values, mailbox words, registers and field constants, mirroring `fixtures/vi/oracle.json`. The Python model derives the same values from the header comment algorithm plus the poll rules (`PollBeam`, `simulate` already in `tools/si_reference.py:963-1136`), and `--check` compares both. `--tape-digest` prints the digest over all latched fields and a separate digest over the rumble records.

### Test structure (`tests/si_guest_api.c`) `[VERIFIED pattern: tests/video_api.c:1255-1330,2048-2112]`
- One shared run record (all 19 fields, 5.8 MB, plus rumble reads and mailbox) filled on first use; each case verifies its slice. Ten separate machine runs would cost about 3.5 s sanitizer; a shared run costs about 0.5 s.
- Tape application: run `gc_advance` in calls cut so each set happens at its exact tick (`gc_read_guest_time` returns `ticks`, `src/machine.c:759-767`); the driver pattern `drive_to` exists in `tests/pad_api.c:2185`.
- Cases: `si_guest_layout` (profile, capability 7735, segment map, input words equal oracle, mailbox and XFBs zero, digest equals admission), `si_guest_tape_neutral|corners|trigger_click|buttons|four_ports|disconnect` (per-field byte compare of the fields that display the relevant frames, plus the mailbox sample counters), `si_guest_rumble` (motor, generation, change tick per port per field), `si_guest_split_invariance` (same run under budgets 4096, 17 and a mixed schedule whose cuts contain the set ticks; identical per-field digests, rumble and mailbox; at least one of the cuts moved by one call must change the result in a control), `si_guest_controls` (in-process: each planted wrong expectation is detected).
- Exit-42 modes (one stderr line each, no stdout): `--wrong-byte` (plant one expected byte), `--wrong-port` (compare port 1's expectation with port 0's), `--swap-trigger-click` (swap the trigger and click inputs in the tape, expect a rumble mismatch), `--swap-word` (byte-swap one INBUF word in the expectation). Format e.g. `EXPECTED_SI_GUEST_WRONG_BYTE field=3 port=0 offset=1234 observed=16 expected=17` (lowercase names, alnum values only, F13).
- Timeout: `video_api` uses 26 s `[VERIFIED: CMakeLists.txt:126]`; for a 0.15 s normal guest and an estimated 3 s sanitizer test the rule used in CMake comments (four times the largest sanitizer runtime, not below 10 s) gives the 10 s floor; measure three sanitizer runs under load, record them in a CMake comment and set the value, as `pad_api` did (`CMakeLists.txt:179-181`).

## Q3. `tools/build_si.py`

Copy `tools/build_vi.py` mechanisms `[VERIFIED: tools/build_vi.py:1-663]`: `strict()` JSON with a 1 MiB cap and duplicate-key refusal (`:104-120`), `equal()`, bounded `read()`, pinned argv `_flags()` reshaped to `['-o','si.elf','start.s','si_guest.c']` (`:66-71`), `RECIPE`, `RIGHTS`, `compile_guest(archive)` with archive size and digest checks, tar `filter='data'`, compiler digest, isolated env and cache dirs (`:212-257`), `generation(build, create)`, `prepare`, `admit`, `rebuild`, `self_test` (25 planted drifts), `offline()` writing `vi-proof.json`.
Differences to implement:
- Source pin: `SOURCE_DIGESTS['si_guest.c'] == 210bc3e541747c55e67dc6989866959b3e6878aa5ec697242984aba2fed8eb60`, `start.s` `da117313b6d827d1437b7fb79a9c4516abc3340396c6749e9a3becd45f0f1f62`, `link.ld` `dea1beeaf57351cfc20a1196efcf613068e039043e31c051857448cb6305a013` `[VERIFIED: probe-report.json sources and shasum this session]`; refuse otherwise and name `16-GATE-DECISION.md`. The admitted source is byte-identical, so the stale header comment ("Draft ... not admitted and nothing runs it yet", `fixtures/si-probe/si_guest.c:2-4`) stays; say so in `admission.json` rights and in the docs rather than editing it (an edit voids the digest binding, `16-GATE-DECISION.md` Consequences). Re-probing would also move the pins in the decision file that `probe_si.py --check` compares.
- Gate: new forms must be a subset of the three keys recorded in `fixtures/si-probe/probe-report.json` `new_forms` (`['19/16.lk0.bo12','20.rc0','31/183.rc0']` `[VERIFIED: read this session]`), implemented-form assertion, semantic count at most 5, total at most 6, no FPU, undefined or unclassified words, linked, loader compatible. `probe_si.py` has its own copied ELF reader and decoder; reuse its functions read-only (build_vi lazily imports `probe_vi`, `:39-50`) or copy as the tool header says; keep imports lazy so the stale-evidence scratch copies and `-I` runs stay light.
- `check_product(oracle, product)`: entry `0x80003100`; exactly three PT_LOAD segments (text flags 5 file size 1,392; input 0x80004000 flags 6 size 260 equal to the oracle's 65 words; mailbox 0x80008000 file size 0 memory size 80) `[VERIFIED: probe-report.json product.segments]`.
- Modes: `--prepare` (create-or-validate generated outputs, as `build_vi.prepare`), `--generate` (CMake custom command, create), `--generate-outputs` (compare-only post-build hook; compare-only is required or the hook proves nothing), `--check` (offline admission validation, writes `si-proof.json`), `--self-test`, explicit-archive `--admit`/`--rebuild`/`--probe` never run by the gate. The enrolled hook args are `--prepare`, `--generate-outputs`, `--check`, `--self-test` `[VERIFIED: tools/check.py:216-221]`.
- Printed lines (to satisfy IN-01): `SI_PROOF_PASS {json}` for prepare/generate-outputs/check, `SI_BUILD_SELFTEST_PASS cases=N` for self-test (enrolled regex `SI_BUILD_SELF_TEST = re.compile(r"SI_BUILD_SELFTEST_PASS cases=([1-9][0-9]*)")`, `tools/check.py:154`), failures `SI_PROOF_FAIL: reason` on stderr, exit 1.
- `admission.json` required: `product.sha256` (the gate reads it by key path, `tools/check.py:1447-1451`), `schema`, `profile` `homebrew-si-1`, `source_sha256` map, `recipe_sha256`, `oracle_sha256`, `toolchain`, `recipe`, `rights`, `implemented_forms`, `probe`, `gate`, `product`.
- `si-proof.json` must be deterministic (no timings): it is a producer-evidence artifact (`tools/check.py:1589-1598`); `build_vi.offline` shows the shape (`{'status','mode','product_sha256','guest_producer_invocations':0,'generated_outputs_checked','vi_enrolled'}`, `:620-623`). Mirror with `si_enrolled` and check it in `package_check.py` like `vi_offline`.
- Generated header: `static const unsigned char si_fixture[] = {...};` (2,520 bytes, about 13 KB, well below the 32 KiB read cap used for VI, `build_vi.py:407`).
- CMake: add the generation `add_custom_command` (outputs `generated/si.elf`, `generated/si_fixture.h`; depends on `tools/build_si.py`, the fixture files and `fixtures/si/fixture.elf`), the `si_guest_api` target with `target_link_libraries(... GameCubicle::gamecubicle)` (the profile and API are public; no private seam is needed unless the test uses `gc_test_*`, in which case link `gamecubicle_alloc_test` like `pad_api`), `-Wall -Wextra -Wpedantic -Werror`, a TIMEOUT, and add `si_guest_api` to the sanitizer compile and link lists `[VERIFIED: CMakeLists.txt:191-204]` (the gate checks every compile command and the link line of each landed ctest name, `tools/check.py:1876-1882`).
- Order and independence: the literal `oracle.json` is committed before any commit that contains `fixture.elf` or the admission (VI precedent: `530db92` oracle, then `9a414b2` admission `[VERIFIED: git log -- fixtures/vi]`). Verify by `git merge-base --is-ancestor`.
- Archive access: `[VERIFIED: find output this session]` a verified archive and its `.minisig` sit in the local producer cache for Zig 0.17.1; the tool takes an explicit `--archive` path. `openssl` exists at the Homebrew path.

## Q4. Consumer `--pad` route

Structure to extend `[VERIFIED: consumer/main.c:390-407, tools/package_check.py:146-478]`:
- `main()` dispatches on `argv[1]`; add `--pad` with an exact argument shape (suggest `--pad <si.elf> <partition>` where the partition word is one of three names plus `wrong`, or fixed positional) before the legacy arity checks; legacy routes and their goldens must not change.
- Reader: reuse `read_fixture(path, bytes, cap, &size)` with `cap = 2520` (exact product size) and the VI pattern (`reason = "size"` when `size != PRODUCT_SIZE`), failure lines `CONSUMER_INPUT_FAIL route=PAD reason=argument|open|size|load` exit 2; result failures `CONSUMER_PAD_RESULT_FAIL reason=...` exit 1; success `CONSUMER_PASS route=PAD profile=homebrew-si-1 fields=19 bytes=5836800 fnv1a64=<16 hex> rumble_fnv1a64=<16 hex>` `[ASSUMED]` format; the verifier parses it with a regex like `VI_LINE` (`tools/package_check.py:40`).
- Create with `gc_create_homebrew_ex({sizeof, 0, GC_PROFILE_HOMEBREW_SI, GC_CONTENT_ELF})`, check profile name `GC_HOMEBREW_SI_PROFILE`, capability 7735 (`GC_CAP_INPUT` present), then replay its own literal tape table (hand-copied, never generated) and reads `gc_read_guest_time` before each `gc_set_pad_port` to assert the exact tape tick (this is the DEBT-01 call and the source of the `consumer_guest_time` evidence), reads every latched field with `gc_query_video`/`gc_read_video` and `gc_read_pad_output` for the four ports after each field, compares against its own literal expectation (block list, not the gate's), and accumulates FNV-1a-64 over video bytes and over rumble records (record layout is a design choice; mirror the oracle's).
- `GC_MAX_BUDGET` is 4096 (`include/gamecubicle/gamecubicle.h:15`); the VI route calls `gc_advance(machine, GC_MAX_BUDGET, ...)`. Use cut calls so each tape tick is hit exactly; retired bound about 60 million.
- Evidence names (all 15 satisfiable), how, and the design fact each needs:
  - `initial_pad`, `relocated_pad`: positive run in each of the two builds (`stage+"_pad"` as `stage+"_vi"` at `package_check.py:456`).
  - `pad_native_inventory`: validate the `si_guest_api` JUnit case inventory (`check.validate_report(..., check.SI_GUEST_REQUIRED)`) like `vi_native_inventory` (`:105`). The report read must use the merged SI inventories.
  - `pad_offline_generation`: compare `si-proof.json` with the exact dict as `vi_offline` does (`:125-131`) and call the generation check.
  - `pad_fixture_identity`: add `si.elf` to `fixture_names` and rely on `fixture_identities()` (`:161-167`).
  - `pad_output_identity`: initial and relocated digests equal each other and the oracle's `--tape-digest` (`check.si_pad_output_expected()`), as `vi_output_identity` (`:473-476`).
  - `pad_input_refused`: argument, open and wrong-container (`load`) refusals, with stderr exactly one marker line (`:381-395` pattern).
  - `pad_reader_bounds`: lengths 0, 2519, 2520, 2521 (`:413-424` pattern).
  - `pad_wrong_result_refused`: flip one palette byte of the product copy (find it through the PT_LOAD of `0x80004000` like `:426-445`) and require the exact `CONSUMER_PAD_RESULT_FAIL ... observed=... expected=...` line and exit 1.
  - `pad_fixture_identity_refused`: flip the last byte of the copied `si.elf` and require `fixture_identities()` to raise `copied fixture identity mismatch` (`:396-411`).
  - `pad_reset_keeps_pads`: inside the route, after the replay set the pads, run to a known field, `gc_reset`, run again and require the same fields and the zeroed rumble generations (F12); print a second line or fold into the one pass line.
  - `pad_partition_replay`: three partitions (4096, 17 and a mixed schedule), identical digests; `pad_wrong_split_refused`: a replay where one set lands one call late (cut moved by one call across a poll tick) must be refused with a marker and exit 1.
  - `pad_refusal_matrix`: API refusals `gc_set_pad_port` (NULL, size, port 4, flags, reserved, device 2, buttons out of mask, wrong profile capability) and `gc_read_pad_output` (NULL, size, port 4) with the documented order `[VERIFIED: src/machine.c:799-820]`, run on a SI machine and on a VI/flat machine for the capability refusal (needs no extra build; the consumer creates machines, not builds).
  - `pad_tstart_control`: F11, a tiny in-memory DOL on `GC_PROFILE_HOMEBREW_SI`.
- `consumer_guest_time` evidence (stage 18 package name): emitted when the pad route proves the tick reads; because stage 18 lands after 18g, emit it conditionally (F9).
- Receipt `pad_output`: object with the four keys of F1; `validate_package_receipt` adds the key to the required set and compares with `si_pad_output_expected()` (`tools/check.py:1496-1523`); the control loop mutates every field (`:1552-1556`), so use ints and strings that `same_value` compares exactly.
- Build count stays two (`consumer_builds == 2`, `:478`); no new consumer build.

## Q5. Second admission of `tools/check.py`

### Deferred items (sources: `.planning/LESSONS.md`, `16-REVIEW.md`, `17-REVIEW.md`, 16/17 summaries)
| Item | Source | Edit |
|------|--------|------|
| WR-02 marker deletion not mechanical | 16-REVIEW WR-02; LESSONS Phase 16 and 17 | Add a tracked pin `fixtures/si-stages.txt` (one stage id per line, plain text, F14) and in `canonical()` fail when `set(si_stages_landed()) != set(pinned)`; add controls in `si_stage_controls()` (missing id, extra id, absent file, order-independent). Landing commits update the pin. Put the file in `SI_BASE_SOURCES` so package staleness covers it. Not at import (`CTEST_REQUIRED` is computed at import, `tools/check.py:300-309`, and package scratch copies import `check`). |
| IN-01 hooks accept any exit 0 | 16-REVIEW IN-01 | `validate_si_hook` (`:547-554`) require a `pattern`, empty stderr and a matching last line; add `pattern` to the three non-self-test 18g hooks (`SI_PROOF_PASS (\{.*\})`); update `si_stage_controls` where `plain` currently expects acceptance with no pattern (`:700-702`). The campaign hook is validated by `validate_si_mutants`, not by this function. |
| IN-02 private symbol | 16-REVIEW IN-02 | add `gc_test_si_events` to the 16b `private_symbols`; `gc_test_si_set_pad`, `gc_test_si_state_hash`, `gc_test_si_poll` are already enrolled. Phase 17 added no seam: `pad_api` uses `gc_test_si_events`, `gc_test_si_state_hash`, `gc_test_si_set_pad` and the alloc seams (grep this session), so only the one name is missing. |
| WR-01 remainder | 16-REVIEW WR-01 | add `fixtures/si-probe/probe.elf` to `SI_BASE_SOURCES` (its stale probe falls into the generic append branch, which still changes the digest). |
| New: product ELF | F10 | add `fixtures/si/fixture.elf` to 18g `sources`. |
| New: reference vectors | F2 | no gate edit if the oracle supplies a vector row; otherwise relax the regex for 18g, not recommended. |
| New: hook patterns | IN-01 | rows for `prepare`, `generate`, `check` get `pattern`. |

Everything else in the enrolled 18/18g/18m data is consistent with the real design (names, markers, `requires`, hook args, mutant names, package names, receipt key). `requires="17"` for 18 and 18g is correct. Names stay as enrolled.

### Recipe (Phase 16's, `16-04-SUMMARY.md`)
1. Scratch rehearsal: `git archive HEAD` into a scratch dir, apply the edit there, run `python3 tools/check.py --build-dir build --admit` there, run both lanes there, then repeat with stub markers (stub `tests/si_guest_api.c` etc. as the 16-04 rehearsal did, which produced the expected `SI_REF_MISSING` red).
2. Apply the same bytes to the real tree (`cp`), confirm `shasum -a 256 tools/check.py` equals the rehearsal's recorded digest.
3. Edit commit: `tools/check.py` alone (and the pin file). The gate is red from here by construction because `validate_provenance` pins `source_sha256` `[VERIFIED: tools/check.py:763-796]`; do not run a canonical lane inside the window; verify through direct function calls as 16-04 did.
4. Admission commit: `python3 tools/check.py --build-dir build --admit`, then revert any incidental `reference_tools.python` rewrite so the diff is `source_sha256` only (`fixtures/original-sum.json` currently records `'python': '3.14.4'` and the host is 3.15.2, so `--admit` will rewrite it; revert by hand).
5. Verification: three green rounds per lane plus one `GC_CTEST_SERIAL=1` run per lane, receipts copied (minimum-run receipts are copied before the next run overwrites them).
6. Ordering: before any stage landing task. No later `check.py` edit in v0.6.

### Landing interaction (what must exist at each marker)
- 18g marker (`fixtures/si/admission.json`): all 18g sources and artifacts, the `si_guest_api` CTest target (name inventory exact, sanitizer lists), exit-42 binaries, `tests/si_guest_api.c` passing `si_reference --check`, hooks run clean (`prepare`, `self_test` early in `canonical()`, `generate` after build, `check` after ctest), `fixtures/si/fixture.elf`, `docs/qualification.md` heading "Installed pad qualification" (docs gate, `tools/check.py:826-832`), the 15 package names emitted and `si.elf` in the package fixture list, `pad_output` in the receipt, `surface_controls.py` updated (F8), pin file updated. One commit.
- 18m marker (`tools/si_mutants.py`): the campaign hook result line, `unmutated_control` `passed`, nine outcome keys exactly, each `detected:<landed case>`. Needs at least stages 16a, 16b, 17 landed; detections may also use `si_guest_*` names only if 18g is landed (`si_case_names` is computed from landed stages).
- 18 marker (`docs/si-deviations.md`): four headings and four phrases in two files, `docs/qualification.md` headings "SI qualification" and "SI limits", `docs/libfuturo-fit.md` heading "Input contract gaps", and the `consumer_guest_time` evidence name. Land last.

### How the isolated campaign hook is invoked
`run_si_hook` builds `[sys.executable, "-I", ROOT/tools/si_mutants.py, "--build-dir", B, "--campaign"]` with `cwd=ROOT`, `timeout=900`, stdout and stderr separated, inheriting the environment `[VERIFIED: tools/check.py:541-544,1333-1354]`. `-I` removes the script directory from `sys.path`, so any sibling import needs an explicit `sys.path.insert`; prefer a self-contained stdlib tool. Output contract: exactly one stdout line `SI_MUTANTS_PASS {"outcomes": {...}}`, empty stderr, exit 0, outcome keys exactly the nine of `SI_MUTANT_REQUIRED`, `unmutated_control` equal to `passed`, other values `detected:<case>`; `validate_si_mutants` raises on a survivor, timeout or build error string (`:563-578`). Print the line and exit 0 even when a mutant survived (the gate names it); reserve non-zero for harness faults.

## Q6. Mutant campaign (`tools/si_mutants.py`)

Design (CONTEXT: git-archive scratch copies, one build per mutant, unmutated control first):
- Scratch copy from `git ls-files --cached --others --exclude-standard -z` (copies the working tree, including an uncommitted new marker, and skips ignored build trees) instead of `git archive HEAD`, so the campaign tests the tree the gate is running. Lesson: an unanchored `build*` exclude once dropped `tools/build_vi.py` and every mutant looked detected (`.planning/LESSONS.md`); do not use name excludes. Remove the scratch tree in a `finally`; if removal is refused, say so on stderr only for harness faults.
- Per mutant: write the mutation (exact string replacement that must match exactly once; refuse otherwise), `sleep` at least 1.1 s then touch the file (a restore within the same second looked up to date to the build, Phase 17 lesson), configure once, build only the needed targets, run each test binary with its own timeout, parse `"name":"X","checks":N,"status":"failed"` from stdout, restore the source and confirm it by digest, purge objects after each mutation (Phase 16 lesson). Outcomes: `detected:<first failing case in a fixed priority order>`, `survived`, `timeout`, `build_error`. A non-zero exit with no failed case name (a crash, an ASan stop) is not a case detection: record `crashed`.
- Control first: unmutated tree builds and passes all four binaries.
- `[VERIFIED: measured]` mutant table (scratch copy of HEAD, normal build; nine of ten ran; wall per mutant includes a four-target build and four test runs; "rc" 1 means the binary failed):

| Enrolled name | Mutation tried | Detected by (cases) | Time |
|---------------|----------------|---------------------|------|
| `latch_point` | `si_boundary`: field end no longer latches SIPOLL, latch at poll time instead | `poll_schedule_nominal` and 10 more `pad_api` cases | 3.0 s |
| `ge_vs_gt` | `gc_set_pad_port`: `port>=GC_PAD_PORTS` to `>` | `pad_set_refusals`, `pad_alloc_counts` | 2.5 s |
| `ge_vs_gt` (alternate) | `gc_read_pad_output` same change | `pad_output_refusals`, `pad_alloc_counts` | 2.7 s |
| `write1_clear` | `si_write32` SISR: clear becomes write-through | `si_status_w1c`, `si_refusals`, `si_disconnected`, `si_stream_fuzz` | 3.2 s |
| `port_stride` | `si_sisr_word` channel shift 8 to 7 | `si_status_w1c`, `si_refusals`, `si_disconnected`, `si_lock_rdst`, `si_stream_fuzz`, `pad_set_contract`, `poll_schedule_nominal` and more | 3.2 s |
| `port_stride` (alternate) | `si_boundary` EN bit order `3u - port` to `port` | `poll_schedule_nominal` | 3.9 s |
| `stick_xy_swap` | `gc_set_pad_port` swap `stick_x`/`stick_y` axes | `pad_set_contract` and six more | 3.9 s |
| `trigger_vs_click` | `gc_set_pad_port` derive trigger bytes from the click bits (alternate: swap L and R) | `pad_set_contract` and six more | 2.9 s / 4.0 s |
| `rumble_polarity` | `si_motor_level` swap 1 and 2 | `pad_port_isolation`, `pad_output_motor`, `pad_lifecycle`, `poll_split_invariance` | 3.2 s |
| `region_fall_through` | `region_find` condition replaced by `1` | build error (unused parameter `m` under `-Werror`) | n/a |
| `ge_vs_gt` (rejected) | `ticks >= next_tick` to `>` | hangs `pad_api` | timeout |

For `region_fall_through` use a form that keeps `m` used (for example `(!r->needs_input || m->input || !m->input)`); Phase 16 recorded the same compile error as a mutant-construction defect (`16-08-SUMMARY.md`). The case that should be reported for each mutant is the stable primary: `latch_point` -> `poll_schedule_nominal`; `ge_vs_gt` -> `pad_set_refusals`; `write1_clear` -> `si_status_w1c`; `port_stride` -> `si_status_w1c`; `stick_xy_swap` -> `pad_set_contract`; `trigger_vs_click` -> `pad_set_contract`; `rumble_polarity` -> `pad_output_motor`; `region_fall_through` -> `si_region_seam` (`[ASSUMED]`: Phase 16 recorded `si_region_seam` for `first_row_for_any`). Once 18g lands, add guest-level detections for the same mutants as evidence (`si_guest_tape_corners`, `si_guest_tape_trigger_click`, `si_guest_rumble`, `si_guest_tape_four_ports`), but keep the primary case independent of whether 18g is landed so the hook result does not change when stages land.
- Runtime: nine mutants plus control cold, about 40 s at load 14 `[VERIFIED: measured]`, well inside 900 s; per-run timeout 60 s and a global budget of about 600 s leave margin.
- Cache (F4): key = sha256 over sorted `(path, content digest)` of every file read by the campaign (`src/*`, `include/*`, `CMakeLists.txt`, `tests/si_api.c`, `tests/si_transfer_api.c`, `tests/pad_api.c`, `tests/si_guest_api.c`, `fixtures/si/*`, `tools/si_mutants.py`, `tools/build_si.py`, `tools/build_vi.py`, `tools/build_surface.py`, `tools/probe_vi.py`, the build tools the CMake custom commands call, `cmake/*`). Store `{B}/si-mutants-cache.json` with the key, the outcomes and a version. A hit reprints the stored line; a miss runs the campaign; `GC_SI_MUTANTS_FRESH=1` ignores the cache. A survivor is stored as a survivor (never promoted). Each lane has its own build dir so each pays one cold run per source change.
- Independence: the mutated copy must not write into the working tree or the lane's build dir; run children with a clean environment subset (PATH, HOME unset to scratch) and no network.

## Q7. Cost

Baselines `[VERIFIED: .planning/phases/16-*/16-BASELINE.md]`: minima normal 18.4832 s, sanitizer 21.6954 s, so bounds 26.48 s and 29.70 s; Phase 17 close minima `[VERIFIED: .planning/LESSONS.md Phase 17]` 13.87 s (normal) and 14.76 s (sanitizer) at load 13 to 24; serial runs 26.49 s normal and 44.18 s sanitizer (Phase 16 close: 23.80 s and 31.87 s). The ctest critical path under `-j4` is `video_api` (9.03 s max sanitizer, `16-BASELINE.md` per-test table).

Estimated additions `[ASSUMED]` unless marked measured:
| Item | Normal lane | Sanitizer lane | Basis |
|------|-------------|----------------|-------|
| `si_guest_api` (shared run, 3 partitions, 4 controls in separate processes later) | +0.5 s ctest wall at most (parallel under `-j4`) | +2 to 4 s test time, likely off the critical path (video_api 9 s) | guest run 0.055 s per 21.6 M retired normal, 0.143 s sanitizer `[VERIFIED: measured]`, scaled to 48.6 M |
| Four exit-42 controls | +1 s | +1.5 s | each runs one guest run, in `canonical()` after ctest, serial |
| SI stage helpers (reference check of a bigger file, oracle self-test with new variants, `build_si` hooks x4, probe) | +0.7 to 1.2 s | same | Phase 16 measured 0.31 to 0.49 s for the first set of SI stages |
| Package stage: about 14 more stale-evidence probes (new sources, artifacts, pin, `probe.elf`) plus the two `--pad` runs and about 25 control invocations | +5 to 8 s | none (package stage skipped in the sanitizer lane) | Phase 15 lesson: 15 probes plus VI runs cost +4.8 s |
| Mutant campaign cold | +35 to 45 s | +35 to 45 s | measured per mutant 2.5 to 4.0 s |
| Mutant campaign warm (cache hit) | +0.2 s | +0.2 s | read, hash, print |

Normal total estimate warm about 13.9 + 0.5 + 1 + 1 + 6.5 = 23 s (bound 26.48 s: margin about 3 s, thin), sanitizer about 14.8 + 3 + 1.5 + 1 = 20 s (bound 29.70 s). Levers if the normal lane is over: cut stale probes that duplicate (for example do not probe both `si_fixture.h` and `si.elf` separately), run `build_si --self-test` cases in memory only, keep the pad route's negative controls to the minimum the 15 names need, run consumer negative controls only in the `initial` stage as the existing routes do, share one consumer execution per control. If still over, the campaign cache is already the largest lever. Report honestly: serial lane numbers (they will exceed the bound; Phase 17 already measured 44.18 s sanitizer serial), cold campaign cost separately, host load.

Protocol for the milestone bound (Phase 16 method, `16-BASELINE.md`): at least five interleaved rounds of normal then sanitizer on the final tree, optionally interleaved with an exported base tree (`git archive` of the Phase 17 close commit `0e70352`) to normalize host drift, headless in the background, nothing else of mine running, `uptime` before and after each run, receipts copied per run to the gitignored scratch build directory, minima taken over the final-tree runs and truncated (not rounded) to four decimals so no recorded minimum exceeds its receipt. Warm-up run first (cold cache, cold campaign) and recorded separately.

## Q8. Documents

- `docs/si-deviations.md` (marker) with exactly the four headings `Deviations`, `Source-reading log`, `libogc PAD_Init first contact`, `Interrupt re-run in v0.7` as `## ` lines (the gate compares stripped `line[3:]` `[VERIFIED: tools/check.py:828-832]`), each of the four phrases as one unbroken substring, plus a table of project-defined items (labeled "spec-derived, hardware-unverified"): no interrupts, audio, GX/EFB, PAL, hardware timing, transfer latency, TSTART never busy, libogc `PAD_Init`, first-poll offset and cadence, RDST polarity, INBUF lock, origin, ID third byte, click threshold, NOREP timeout.
- `docs/qualification.md`: add `## SI qualification`, `## SI limits`, `## Installed pad qualification` (the last at 18g landing) and the four phrases (the file already holds its VI/surface sections). `docs/libfuturo-fit.md`: `## Input contract gaps`. README: mention only within "Evidence limits", keep the three required README headings. No `.planning` references or personal paths in any public doc (grep this session returned 0 in every doc).
- Source-reading log (retrieval date 2026-12-01 unless noted). The existing profile document says "No page was fetched while this document was written; every source line below is marked as not re-fetched" `[VERIFIED: docs/homebrew-si-profile.md:384-393]`. Phase 18 fetched this session through WebFetch (a summarizing tool, so MEDIUM; re-fetch primary bytes with `curl` and record the retrieval dates and hashes when writing the page):
  - libogc `libogc/pad.c` and `libogc/si.c` on `master`: no per-file license header in either file `[CITED: https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/pad.c]`, `[CITED: https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/si.c]`. Repository license via the GitHub license API: name "Other", spdx `NOASSERTION`, file `LICENSE`, text begins "libogc copyright (C) 2004 - 2025 Michael Wiedenbauer (shagkur) Dave Murphy (WinterMute) This software is provided 'as-is', without any express or implied warranty." `[CITED: https://api.github.com/repos/devkitPro/libogc/license]` (the earlier "zlib-style" description stays a reading of that text, `[ASSUMED]`).
  - libjoybus `LICENSE`: "MIT License", "Copyright (c) 2026 James Smith" `[CITED: https://raw.githubusercontent.com/loopj/libjoybus/main/LICENSE]`.
  - YAGCD chapter 5: no copyright, license or usage terms in the first 100,000 of 139,349 characters; the SI section 5.8 (SICOMCSR 0xCC006434, SIPOLL 0xCC006430, SISR 0xCC006438) is present; the last 39,349 characters were not read `[CITED: https://hitmen.c02.at/files/yagcd/yagcd/chap5.html]`. Chapter 9 not fetched. State "no terms found in the portion read".
  - Dolphin: facts only, not fetched this session; the profile document records it as read on 2026-12-01 in Phase 17 research (`docs/homebrew-si-profile.md:268`).
  - Recalled, not verified: the libogc motor sequence (`docs/homebrew-si-profile.md:283` already says so).
- libogc `PAD_Init` first-contact list (summary of the fetch, `[CITED]` above, MEDIUM): `PAD_Init` clears RAM state, calls `SI_RefreshSamplingRate()`, registers a reset function, and calls `PAD_Reset(0xf0000000)`, which disables SI polling and starts an asynchronous `SI_GetTypeAsync` on channel 0 with callbacks. `si.c` `__si_init` clears bit 31 of the register at `0xCC00643C` (the SIEXILK offset in this project's table, a stored bit here), registers `__si_interrupthandler` on `IRQ_PI_SI` and calls `SI_GetType` for channels 0 to 3; `SI_SetSamplingRate` reads the VI register at `0xCC00206C` bit 0; deferred transfers use `SYS_Time()` and `SYS_SetAlarm()` (decrementer driven); `0x800030e3` is touched by the recalibration helper. v0.6 lacks: PI interrupt delivery, decrementer and alarms, the VI register at offset 0x6C (no row in the VI table, `grep 0x6C src/vi.h` is empty), the PI/SI interrupt handler path, SIEXILK behavior beyond storing, and the low-memory globals. This matches CONTEXT's five items; keep the list as "first contact", not as a compatibility claim.
- LibFuturo refresh (read-only, sibling at `4177a43`, commit date 2026-11-23, read 2026-12-01 by this research): `lf_input` is `{size_t struct_size; ... uint32_t buttons;}` with bits per port as NES-style bytes (`include/libfuturo/libfuturo.h:82-94`), video formats `LF_VIDEO_GRAY8 = 1, LF_VIDEO_RGB24 = 2, LF_VIDEO_INDEX8 = 3` (`:49-51`), `lf_input_sampling` exists (`:44-46`), no axes, triggers, disconnect state or rumble field, no YUYV. Matches the 2026-11-25 note in `docs/libfuturo-fit.md:3-25`. `[VERIFIED: read this session]`. Write "read-only observation dated 2026-12-01", not a current-version claim.
- `docs/homebrew-profile.md` (forms lists, lines 95-111, 139-144, 546), `docs/homebrew-si-profile.md` Verification inventory and Sources (replace "not re-fetched" where now fetched), and the header comment about SI forms need updates.

## Architecture Patterns

### System architecture (data flow)
```
tools/si_reference.py (guest model, tape digest)  -- model amendment commits -->  fixtures/si/oracle.json (literal tables)
                                                                                        |
fixtures/si/{si_guest.c,start.s,link.ld,recipe.json}  --pinned producer (explicit archive only)-->  fixtures/si/fixture.elf + admission.json
        |                                                                                        |
        +---------------- tools/build_si.py --prepare/--generate/--generate-outputs/--check --> build/generated/{si.elf,si_fixture.h}, build/si-proof.json
                                                                                                  |
tests/si_guest_api.c (tape literals, tagged) --si_reference --check--> gate     build/si_guest_api --> 10 cases, 4 exit-42 controls
                                                                                                  |
consumer/main.c --pad (own literal tape) <-- tools/package_check.py copies si.elf, compares digest with si_reference --tape-digest --> receipt pad_output
tools/si_mutants.py --campaign (scratch copy, cached by input digest) --> SI_MUTANTS_PASS line --> gate
fixtures/si-stages.txt (pin) <-- every landing commit --> canonical() compares with si_stages_landed()
```

### Recommended structure
```
fixtures/si/            si_guest.c start.s link.ld recipe.json oracle.json fixture.elf admission.json(last)
fixtures/si-stages.txt  pinned landed stage ids
tools/build_si.py       mirror of build_vi.py
tools/si_mutants.py     (draft name until landing)
tools/si_reference.py   + guest group, tape digest, model variants
tests/si_guest_api.c    (draft name until landing)
docs/si-deviations.md   (draft name until landing)
```

### Patterns
- Draft file, then marker (all three markers, F7). The landing commit also updates `fixtures/si-stages.txt` (pin), CMake and docs.
- Literal oracle before product; verify with `git merge-base --is-ancestor <oracle commit> <admission commit>`.
- Stage pin ratchet: the pin file changes only in landing commits and in the one commit that adds it.

### Anti-patterns
- Running the guest to derive expected pixels (oracle independence).
- Writing expected values into `oracle.json` by copying emulator output.
- Putting new case names or tests outside the exact inventories; adding any `check.py` edit after the admission.
- Adding the consumer's new evidence names unconditionally.

## Don't Hand-Roll

| Problem | Don't build | Use instead | Why |
|---------|-------------|-------------|-----|
| ELF reading, decoder, producer extraction | a new parser | copy from `tools/build_vi.py`/`tools/probe_si.py` | hardened (bounds, archive checks, `filter='data'`) |
| Strict JSON, bounded reads | ad hoc `json.load` | `strict()`/`read()` of `build_vi.py` | duplicate-key and nonfinite refusal, size cap |
| Poll timeline and set ordering | a second beam model | `PollBeam`/`simulate` in `tools/si_reference.py` | already tied to the poll rules and Phase 17 tests |
| PowerPC field encoders | new encoders | `tools/forms_reference.py` (`d_form`, `x_form`, `place`) | the oracle imports it read-only |
| Exit-42 validation, report validation, strict receipt compare | custom checks | `validate_si_exit42`, `validate_report`, `same_value` | already enrolled |
| Scratch isolation | a custom sandbox | temp dir + `git ls-files` copy + per-run timeouts | pattern proven in Phases 16-17 |

## Common Pitfalls

1. **Marker auto-landing (F7)**: creating the marker file turns the gate red until everything exists. Use draft names.
2. **Case or name drift**: reports are exact sets; mutant detections must name landed SI cases; `vectors=0` or `tags=0` fails the reference stage (F2, F13).
3. **Receipt fallout (F8, F9)**: `surface_controls.py` and `package_check.py` evidence equality. Run `ctest -R surface_controls` and a package run in the landing rehearsal.
4. **Mutant harness traps**: same-second rebuild (sleep and touch after restoring a mutated source and assert a rebuild), unanchored excludes, unused-parameter build errors, a hanging mutant (per-run timeout), restore confirmed by digest, scratch directories removed.
5. **Shell**: plan verify commands run under bash (the frozen-file pathspec list collapses under zsh and passes vacuously); a negated check must be shown to fail on a known difference.
6. **ctest grep**: this ctest prints `100% tests passed, 0 tests failed out of N` only in some forms; the Phase 16 plans used `100% tests passed.*out of N`. Use that.
7. **Minimum-run receipts**: copy each run's `check-report.json` before the next run overwrites it; frontmatter minima are truncated, not rounded.
8. **Frozen files**: legacy goldens, `fixtures/si-probe/*`, the frozen region of `tools/probe_si.py`, VI and surface fixtures, public header text except where the plan lists an edit; verify with a bash `git diff --quiet <base> -- <list>` plus an untracked count and a negative control.
9. **Headless runs and load**: run lanes in the background and wait for completion; record `uptime`; the host load average was about 14 to 15 during this research.
10. **Old builds in the tree**: `build*` directories are gitignored; never `rm -rf` outside scratch; the sandbox refused a recursive removal once (`16-08-SUMMARY.md`).
11. **Draft and landing contents drift**: the draft test and consumer route are not exercised by the gate until landing. Rehearse the landing in a scratch tree with the marker present and run both lanes there before the real landing commit.
12. **Header comment of the admitted guest says "not admitted"**: keep byte-identical, explain in `admission.json` and the docs.
13. **`GC_MAX_BUDGET` 4096**: any guest driver loop needs cut calls to hit tape ticks; one-instruction partitions of the guest are not feasible (48.6 M calls); use 17 or similar.

## Code Examples

Draft `build_si.py` hook lines (pattern follows the enrolled regex):
```python
print('SI_PROOF_PASS ' + json.dumps(offline(build, generate), sort_keys=True))   # prepare, generate-outputs, check
print('SI_BUILD_SELFTEST_PASS cases=%d' % self_test())                            # --self-test, last line
```
Campaign output contract:
```python
print('SI_MUTANTS_PASS ' + json.dumps({'outcomes': outcomes}))   # one line, stderr empty, exit 0
# outcomes = {'unmutated_control': 'passed', 'latch_point': 'detected:poll_schedule_nominal', ...}
```
Pin comparison (gate edit, bash-free Python):
```python
def si_pinned_stages(root=ROOT):
    ids = [line.strip() for line in (Path(root) / SI_STAGE_PIN).read_text().splitlines() if line.strip()]
    if len(ids) != len(set(ids)): raise ValueError("SI stage pin has duplicates")
    return ids
# in canonical(): if set(landed) != set(si_pinned_stages()): raise ValueError("SI stage set differs from the pin: ...")
```

## State of the Art

Not a fast-moving domain here. The pinned producer (Zig 0.17.1, Clang 22.1.8) and the CMake 4.4 / Python 3.15 host are fixed by the existing pins. Public libogc and libjoybus license facts were re-read on 2026-12-01 (above); everything else is project-defined.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | PowerPC semantics of `rlwimi` (insert under `MASK(MB,ME)` with wrap, `MB == ME+1` full mask), `bclr` BO 12 and `stwux` match the plan's reading (training knowledge of the PEM) | Q1 | Wrong vectors in the independent reference; mitigated because the reference is written from the manual and known-answer checked |
| A2 | Guest body `k >= 2` reads the half-line 507 poll of field `2k-2`; arithmetic of ticks | Q2 | Oracle values wrong; the model must derive them and the first native run confirms or refutes |
| A3 | The admitted ELF is byte-identical to `fixtures/si-probe/probe.elf` | F10, Q3 | Only a different digest, no design change |
| A4 | Estimated added cost per item (Q7 table), 23 s normal estimate | Q7 | Bound breach; mitigated by levers and the early cost check in the landing plan |
| A5 | Consumer success line format and the 19-field count | Q4 | Cosmetic; the oracle `--tape-digest` fixes `fields` and `bytes` |
| A6 | `region_fall_through` primary detecting case is `si_region_seam` | Q6 | Choose by measurement in the harness plan |
| A7 | libogc license text is a zlib-style grant | Q8 | Wording only; quote the text instead of characterizing it |
| A8 | An `oracle.json` `ancestry` string and a `recipe.json` `argv` list are the only shape constraints from the stale mutator | F14 | A package stale control fails until the shape is fixed |

## Open Questions (RESOLVED)

1. **RESOLVED (research): Does adding the three forms break an enrolled inventory?** Only the `neighbor_stwux` tag and its `NEIGHBORS` entry (F6); `forms_synthetic_refused` stays valid; no case names change.
2. **RESOLVED (research): Can the enrolled stage data be kept?** Yes, with the edits in Q5 (pin, patterns, `gc_test_si_events`, `probe.elf`, `fixtures/si/fixture.elf`).
3. **RESOLVED (research): Is the campaign affordable inside the gate?** Only with the digest cache (F4).
4. **OPEN: How is `reference=("tests/si_guest_api.c",)` satisfied?** Recommended: add group `si_guest_api.c` with tags and one word vector in the model amendment (F2). Alternative: drop `reference` from the 18g row in the admission and rely on `--tape-digest` plus `build_si --check`; weaker. Decide in the model plan; both are inside the single admission or the oracle file.
5. **OPEN: Tape as generated header or tagged literals?** CONTEXT chose a generated header; the consumer cannot include one, and tagged literals reuse the `ref:` mechanism. Recommendation: tagged literals in the test plus a literal table in the consumer, equal by digest. Confirm during planning (record as a deviation).
6. **OPEN: Consumer partition names and the wrong-split mechanism.** Recommend argument `--pad <si.elf> <partition>` with `nominal`, `fine`, `mixed`, `wrong`; the `wrong` partition moves one set across a poll tick.
7. **OPEN: Rumble record layout for `rumble_fnv1a64`.** Recommend per field and port: motor (1 byte) and generation (4 bytes little-endian), no `change_tick` in the digest (ticks are checked separately in `si_guest_rumble`).
8. **OPEN: Phase size.** ROADMAP says "about 6 expected", STATE says 6 plans, CONTEXT says 8 to 10. The three-task cap and the number of draft-then-landing steps need ten plans (table below).
9. **OPEN (needs execution): exact ELF equality with `probe.elf` and the archive path argument** for `--admit` (the cache directory exists, the plan's first command should locate it generically).

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | all tools | yes | 3.15.2 (default `python3` here); `fixtures/original-sum.json` records 3.14.4 | none needed |
| CMake / make | build, install, consumer | yes | 4.4.3 | none |
| Apple clang | gate provenance checks and host builds | yes | Apple clang 21.0.0 | none |
| OpenSSL | producer archive verification | yes | Homebrew OpenSSL (path found) | none |
| Pinned Zig 0.17.1 archive and `.minisig` | explicit `--admit`/`--rebuild` only | yes (local producer cache holds both) | 0.17.1 | download and verify again (network) |
| git | scratch copies, order checks | yes | system | none |
| zig on PATH | not used | no | n/a | the producer is extracted from the verified archive |
| LibFuturo sibling checkout | read-only refresh | yes | HEAD `4177a43` (2026-11-23) | cite the dated 2026-11-25 note |
| Network | source fetch for the log | yes this session | n/a | quote the not-fetched status |

**Missing dependencies with no fallback:** none. **Missing with fallback:** none.

## Validation Architecture

`workflow.nyquist_validation` is `true` in `.planning/config.json` `[VERIFIED: config.json read this session]`.

### Test Framework
| Property | Value |
|----------|-------|
| Framework | CTest executables printing `{"ndebug":..,"cases":[...]}` (C17), Python self-tests, `tools/check.py` canonical gate |
| Config file | `CMakeLists.txt`, `tools/check.py` (`SI_STAGES`) |
| Quick run command | `cmake --build build --target si_guest_api && ./build/si_guest_api` |
| Full suite command | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| GUEST-01 | admission, product binding, layout, forms implemented | unit + offline | `python3 tools/build_si.py --build-dir build --check`, `--self-test`; `./build/forms_api`; `python3 -I tools/forms_reference.py --check tests/forms_api.c`; `./build/si_guest_api` (`si_guest_layout`) | Wave 0: all new |
| GUEST-02 | every raw pixel and rumble vs tape; four controls | integration | `./build/si_guest_api`; `./build/si_guest_api --wrong-byte` etc. (exit 42 and exact marker) | Wave 0 |
| ORACLE-02 | independent model, tape digest, doc labels, order | python | `python3 -I tools/si_reference.py --self-test`; `--check tests/si_guest_api.c`; `--check-doc docs/homebrew-si-profile.md`; `--tape-digest`; `git merge-base --is-ancestor <model commit> <first si_guest_api commit>` | Wave 0 |
| PKG-01 | installed and relocated `--pad` route | package | `python3 tools/package_check.py --build-dir build` (inside the gate) | Wave 0 |
| PKG-02 | inventories, campaign, split invariance, cost | gate + campaign | `python3 tools/si_mutants.py --build-dir build --campaign` (isolated); the two canonical lanes five interleaved times | Wave 0 |
| PKG-03 | docs inventory and phrases | gate | `python3 tools/check.py --build-dir build --check-docs` | Wave 0 |
| DEBT-01 | phrase gate, `gc_read_guest_time` in the consumer, probe self-test | gate | `--check-docs`; package evidence `consumer_guest_time`; `python3 -I tools/probe_si.py --self-test` | gate item and probe self-test already enrolled |

Negative controls per requirement: `build_si --self-test` plants source, startup, linker, recipe, oracle, product, admission and generated-output drifts; `si_reference --self-test` plants model variants (extend `model_variants`, `tools/si_reference.py:1799`); four exit-42 modes; the pad route's wrong result, wrong split, mutated fixture, refused inputs; `package_receipt_controls` mutates every key; `docs_controls` removes every heading and first phrase; the mutant campaign plants nine defects with an unmutated control; the new stage-pin controls delete and add ids.

### Sampling Rate
- **Per task commit:** the quick command for the touched component plus its reference check (under 10 s).
- **Per wave merge:** both canonical lanes (stage markers not yet landed keep them green) once per wave; at landing commits three rounds per lane.
- **Phase gate:** full suite green, then the five-round interleaved cost series, before `/gsd-verify-work`.

### Wave 0 Gaps
- [ ] `tools/si_reference.py` guest model, `si_guest_api.c` group (tags and one vector), `--tape-digest`, model-variant controls
- [ ] `fixtures/si/oracle.json` (literal, before the product), `fixtures/si/{si_guest.c,start.s,link.ld,recipe.json}`
- [ ] `tools/build_si.py` with self-test
- [ ] `tests/si_guest_api_draft.c`, `consumer` `--pad` route, `package_check.py` guarded section
- [ ] `tools/si_mutants_draft.py`; `docs/si-deviations.draft.md`
- [ ] Stage pin file `fixtures/si-stages.txt`
- [ ] Framework install: none.

### Recommended plan and wave table (10 plans, at most 3 tasks each)

| Plan | Wave | Depends | Tasks | Notes |
|------|------|---------|-------|-------|
| 18-01 Guest model and literal oracle | 1 | - | (1) `si_reference.py` guest model, tape digest, group `si_guest_api.c`, self-test variants (commits subject "model amendment: ..."); (2) `fixtures/si/oracle.json` literal tables and `--check` tie; (3) copy `si_guest.c`, `start.s`, `link.ld`, `recipe.json` byte-identical | Oracle committed before any product |
| 18-02 Three interpreter forms | 1 | - | (1) `step()` forms and mask helper; (2) `forms_reference.py` vectors, branch vector type, neighbor move; (3) `forms_api.c` vectors, refusals, synthetic coverage | Parallel with 18-01 (disjoint files) |
| 18-03 `build_si.py` and draft admission | 2 | 01 | (1) tool mirror with gate, self-test; (2) admit with the cached pinned archive to a draft admission name, compare with `probe.elf`; (3) CMake custom command and draft generated header check | No marker created |
| 18-04 Second `check.py` admission | 3 | 03 | (1) rehearsal in a scratch tree; (2) edit commit (pin, IN-01 patterns, IN-02, `probe.elf`, `fixtures/si/fixture.elf`); (3) admission commit and three green rounds per lane plus serial | Before any landing; red window between commits 2 and 3 |
| 18-05 `si_guest_api` draft | 4 | 01, 02, 03 | (1) shared run, layout, tape cases; (2) rumble, split invariance, controls, exit-42 modes; (3) sanitizer timing and a scratch landing rehearsal | Draft file name |
| 18-06 Consumer `--pad` route | 4 | 01, 03 | (1) `consumer/main.c` route with its own tape; (2) `package_check.py` guarded evidence, `surface_controls.py` receipt fix; (3) manual installed and relocated run against a scratch tree | Parallel with 18-05 |
| 18-07 Land stage 18g | 5 | 04, 05, 06 | (1) rename draft, CMake target, sanitizer lists, TIMEOUT; (2) unguard package names, `si.elf` fixture, pin update, docs heading; (3) both lanes plus controls | One commit for the marker; three rounds per lane |
| 18-08 Mutant campaign and land 18m | 6 | 07 | (1) tool with cache, per-run timeouts, nine mutants; (2) cold and warm timing, equivalence review; (3) rename, pin update, lanes | Measure cold cost |
| 18-09 Public docs draft | 5 | 01, 02 | (1) deviations draft with source log and libogc list; (2) qualification, LibFuturo, README, forms docs; (3) claim review against the final numbers | Runs beside 18-07 |
| 18-10 Land stage 18 and close | 7 | 07, 08, 09 | (1) rename docs marker, `consumer_guest_time` evidence, pin update; (2) five-round interleaved cost series and frozen-file and symbol checks; (3) lessons, state, verification inputs | Honest serial results |

## Security Domain

`security_enforcement` is enabled; ASVS level 1 (`.planning/config.json`).

### Applicable ASVS Categories
| ASVS Category | Applies | Standard Control |
|---------------|---------|------------------|
| V2 Authentication / V3 Session / V4 Access Control | no | no network service, no accounts |
| V5 Input Validation | yes | bounded readers with exact caps, strict JSON (duplicate keys, nonfinite, size), range-checked offsets before pointer formation (`mem_write32`, `mapped`), refusal order in the public API |
| V6 Cryptography | limited | existing pinned archive verification (Ed25519 via OpenSSL, SHA-256); do not hand-roll; FNV-1a is a test digest, not a security control |
| V12 Files and resources | yes | scratch directories created with `tempfile`, path reduction, tar `filter='data'`, no symlink members, timeouts on every subprocess |

### Known Threat Patterns
| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Tampered fixture, product or oracle | Tampering | digest binding in `admission.json`, `build_si --check`, producer evidence, fixture identity control in the consumer |
| Marker deletion drops a stage | Tampering | pin file comparison in `canonical()` (WR-02) |
| Forged or stale mutant result | Spoofing/Tampering | cache keyed by input digest, survivor never promoted, fresh run on demand and at close, outcome names checked against landed cases |
| Hanging or malicious mutant | Denial of service | per-run timeout, global budget below 900 s, scratch dir cleanup, no network |
| Guest-controlled stores through `stwux` | Elevation/Tampering | EA checked with `mem_write32` (mapped window or region table), RA updated only after success, family gate, RA=0 refused |
| Out-of-range pad parameters | Tampering | fixed refusal order, `port >= GC_PAD_PORTS` and mask checks (a `>=` mutant is in the campaign) |
| Public document leaking private paths | Information disclosure | no `.planning` or user path in docs, grep control before landing |
| Producer archive substitution | Tampering | explicit archive, size and SHA-256, compiler digest, isolated env (`build_vi.compile_guest`) |

## Sources

### Primary (HIGH, opened this session)
- `src/machine.c`, `src/si.h`, `src/vi.h`, `include/gamecubicle/gamecubicle.h`, `CMakeLists.txt`, `consumer/main.c`, `consumer/CMakeLists.txt`
- `tools/check.py` (lines 1-720, 800-970, 1015-1080, 1300-1900, 1816-2066), `tools/package_check.py`, `tools/build_vi.py`, `tools/si_reference.py` (selected ranges), `tools/forms_reference.py`, `tools/probe_si.py` (head)
- `tests/forms_api.c`, `tests/video_api.c`, `tests/surface_controls.py`, grep of the other tests
- `fixtures/si-probe/{si_guest.c,start.s,link.ld,probe-report.json,probe.elf}`, `fixtures/vi/{oracle.json,recipe.json}`
- `.planning/phases/16-*/16-GATE-DECISION.md`, `16-BASELINE.md`, `16-04-SUMMARY.md`, `16-08-SUMMARY.md`, `16-REVIEW.md`, `17-REVIEW.md`, `17-05-SUMMARY.md`, `.planning/LESSONS.md`, `.planning/ROADMAP.md`, `REQUIREMENTS.md`, `STATE.md`, `AUTONOMY.md` (head)
- Measurements: scratch builds and runs of this repository at HEAD (interpreter speed, test timing, nine mutants)

### Secondary (MEDIUM, fetched through a summarizing tool)
- https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/pad.c
- https://raw.githubusercontent.com/devkitPro/libogc/master/libogc/si.c
- https://api.github.com/repos/devkitPro/libogc/license
- https://raw.githubusercontent.com/loopj/libjoybus/main/LICENSE
- https://hitmen.c02.at/files/yagcd/yagcd/chap5.html (first 100,000 of 139,349 characters)
- Read-only LibFuturo sibling header `include/libfuturo/libfuturo.h` at `4177a43`

### Tertiary (LOW)
- Training knowledge of PowerPC PEM semantics for the three forms (A1) and of libogc motor sequencing (already marked recalled in the profile document)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - no new packages; all tools read
- Architecture and gate mechanics: HIGH - every enrolled value and helper read with line evidence
- Pitfalls: HIGH for the gate and harness items (several measured), MEDIUM for cost
- Guest timeline and oracle values: MEDIUM - arithmetic from constants read, to be confirmed by the first model run
- External source facts: MEDIUM - summarized fetch results

**Research date:** 2026-12-01
**Valid until:** 2026-12-31 for repo-internal facts (they change with every commit; re-read the gate before planning if `tools/check.py` or `src/` changes), 7 days for the sibling and external facts
