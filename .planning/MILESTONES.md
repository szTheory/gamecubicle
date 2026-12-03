# GameCubicle milestones

## v0.7 Interrupt/exception substrate (Shipped: 2026-12-03)

**Phases completed:** 4 phases (19, 20, 20.1, 21), 35 plans

**Key accomplishments:**
- The red canonical gate was repaired and one batched admission landed; an independent interrupt oracle (stdlib-only, committed before any implementation, 75 known answers) and a real-guest probe fixed every expected interrupt value first.
- Additive profile `homebrew-int-1` (id 4, capability sum 15927) delivers external 0x500 and decrementer 0x900 exceptions with MSR/SRR0/SRR1 and rfi; legacy profiles are byte-for-byte unchanged.
- A closed-form decrementer, PI cause/mask registers and VI/SI interrupt lines derived from device state, plus the public `gc_read_interrupt_state` inspector.
- A project-defined physical RAM alias for aligned 32-bit data accesses (hardware-unverified) fixed the probed guest's first-handler fault.
- An original compiled ISR guest reproduces the v0.6 pad pixels and rumble (fnv1a64 015c5382976e4725, 19 fields) from an installed `--irq` consumer route in both builds; the guest was revised once (flip table indexed by the frame word) after the first run showed field 19 on the wrong buffer.
- 17 hand-assembled unit controls, 6 guest floors, 14 planted mutants each caught by a named primary case, a non-gating `int_guest` bench within its bound, and a documented interrupt profile with the gate extended to stages 19p through 21d.

**Scope:** 20 of 20 requirements satisfied.
**Closeout:** override_closeout. The audit status is `tech_debt` (no blockers). All four VERIFICATION.md files read `passed`, but `phase.complete` reports every verification `stale` (later phases and the final docs pass changed covered files); the owner chose to close on the evidence that both canonical lanes exit 0 at HEAD and the integration audit ran at HEAD.
**Owner dispositions:** one authorized gate edit (tools/check.py plus fixtures/original-sum.json, admission count 3); the cold normal-lane CI budget miss (99.99 s and 97.13 s against 82.17 s) was waived with the registered literal unedited; the Phase 21 SI-by-controls narrowing was confirmed.
**Known debt carried forward:** listed under Deferred Items in STATE.md (v0.6 SI mutant-harness items, SI-line mutant, closed-prefix pin-deletion limitation, open review items, DEC timeout path never exercised in an installed run).

---

## v0.6 SI standard-pad input and rumble (Shipped: 2026-12-02)

**Phases completed:** 3 phases, 26 plans, 17 tasks

**Key accomplishments:**
- The real draft SI guest compiles with the pinned Zig 0.17.1 producer to 3 new instruction forms (conditional bclr, rlwimi, stwux) against a cut of 5 semantic and 6 total, with no helper calls and 32-bit-only SI traffic, so the compiled guest stays in v0.6 (outcome within-cut).
- A stdlib-only SI oracle with 107 source-tagged table rows, a 10-entry conflict log and a register-level model now fixes every expected SI value, guest word and project-defined rule before any SI C code exists, and a public profile document with the final Phase-16 headings ties to it mechanically.
- Pre-change cost minima measured on this host (normal 18.48 s, sanitizer 21.70 s canonical gate) and `ctest -j4` shown stable in both lanes, with no gate file or CMake edit.
- One edit of tools/check.py now bounds canonical ctest at `-j min(4, cpu_count)` (`GC_CTEST_SERIAL=1` for serial) and enrolls every Phase 16-18 SI inventory as marker-gated data; both lanes are green three times each plus a serial control, with whole-gate time 5 to 10 s below the 16-03 minima.
- 32-bit hardware-window accesses now dispatch through a static region table (VI the only row), and `homebrew-si-1` exists with capability 7735 and an `input` flag but no SI logic; all v0.1-v0.5 evidence is unchanged in both lanes.
- The SI register file now sits behind the input-gated region row of homebrew-si-1 and follows the oracle's literal table: aligned 32-bit accesses read and write the registers, and every other width, misalignment and hole faults with the SI state hash and every guest-visible field unchanged. Stage 16a is enrolled and both canonical lanes enforce `si_api`.
- Standard-pad transfers now run synchronously at the SICOMCSR TSTART store through one command core that the poll delivery shares, the INBUF lock and RDST follow the oracle, and stage 16b is enrolled: `si_transfer_api` agrees with the independent oracle's vectors and its seeded 64-program fuzz digest in both canonical lanes.
- Thirteen planted SI mutants were each detected by a named failing case after green controls, public wording was bounded to the evidence, and Phase 16 closed with three green rounds per lane plus one serial run per lane, landed stages equal to the pinned set, frozen files equal to the phase base and no new exported symbol.
- Independent timed model of VI-clocked polling, the sampling rule, rumble records and the pad API vocabulary in `tools/si_reference.py`, committed before any poll code exists.
- The poll model is shown to reject five wrong rules, its five source conflicts are logged in oracle and document in one commit, and the model is frozen at `6b2574c623e408d4f5a7e29e8a391e337b2acaa8`.
- Polls now ride the VI half-line boundary (latched SIPOLL, first poll at half-line 15, step 2 x max(X, 7), per-port EN) with no second deadline, and four draft cases prove the exact poll instants and the sampling rule against the frozen oracle in both builds.
- `gc_set_pad_port` and `gc_read_pad_output` are public with frozen 24-byte layouts, a copied gate order and one setter shared with the private seam; five draft cases prove the contract, 66 refusal rows, four-port isolation and the rumble record against the oracle, with two new exported symbols and nothing else.
- The pad_api draft is complete: thirteen cases pass, both exit-42 controls fire with the enrolled markers, split invariance holds across four call partitions at nominal and reprogrammed timing, and seven planted poll-hook mutants are each caught by a named case.
- Stage 17 is enforced by both canonical lanes (si_stages_landed `["16a","16b","17"]`, pad_api 13 cases, both exit-42 controls, oracle check), documented in the profile document with the new enrolled headings, and Phase 17 is closed with three green rounds per lane plus a serial run each.

- The SEAM-02 within-cut gate was amended in Phase 18 (OUTBUF armed before the first poll in the deciding guest draft, pinned re-probe, still 3 new forms) after plan 18-01 found the earlier draft ignored every pad.
- An original compiled input-driven guest polls four ports through raw SI registers, moves and recolors pixels in the double-buffered XFB and drives rumble; native tests match 19 fields of 307,200 bytes and the rumble output to a literal tape, with exit-42 wrong-result controls firing exact markers.
- The same two installed/relocated consumer builds gained a `--pad <file> <partition>` route (replay, three partitions plus a wrong split, reset-keeps-pads, refusal matrix, TSTART/TCINT control) and call `gc_read_guest_time`; no third consumer build exists.
- A canonical planted-mutant campaign with an unmutated control and digest cache (stages 18g, 18m, 18), public deviations and qualification text, a LibFuturo input-contract gap refresh and a mechanical phrase gate close the milestone with both lanes green.

**Scope:** 3 phases (16-18), 26 plans, 21 of 21 requirements satisfied. The archival CLI counted 17 tasks and only
Phase 16-17 one-liners; plan and requirement counts are reconciled from the roadmap and audit.
**Closeout:** override_closeout. The audit status is `tech_debt` (no blockers). All three VERIFICATION.md files read
`passed` (Phase 18 under the owner-accepted warm-cache reading of the +8 s cost bound, 2026-12-02), but the
init.manager projection reports `stale` for all three phases because later phases changed files covered by earlier
fingerprints, so the closeout is recorded as an override rather than a verified closeout.
**Known verification overrides:** 0 newly acknowledged, 0 carried forward (pre-close `audit-open` reported all clear;
Acknowledge-all was not needed). Owner-accepted tech debt from the [audit](milestones/v0.6-MILESTONE-AUDIT.md): check.py
gate gaps deferred to a v0.7 reviewed admission (marker deleted with its pin line, SI proof hook accepts any JSON,
mutant primary case not enforced per mutant, new forms bclr BO12/rlwimi/stwux not mutated, consumer pad counters are
self-reported and lack per-counter negative controls), serial-lane and cold-cache cost above baseline+8 s, hosted CI
unavailable, SI behavior beyond cited sources project-defined and hardware-unverified.
**Evidence:** [audit](milestones/v0.6-MILESTONE-AUDIT.md), [roadmap](milestones/v0.6-ROADMAP.md),
[requirements](milestones/v0.6-REQUIREMENTS.md), [public qualification](../docs/qualification.md).
**Local checkpoint:** tag `v0.6` (local only; no remote push, release or publication).
**Limits:** SI timing, INBUF/RDST details and the poll schedule are spec-derived and hardware-unverified; no interrupts,
audio, GX/EFB, PAL, libogc `PAD_Init` or retail compatibility; no physical controller calibration.
**Next:** v0.7 interrupt/exception substrate with VI and SI delivery re-running the same guest behavior, plus a third
reviewed check.py admission for the deferred gate gaps.

---

## v0.5 Guest time, MMIO and VI scanout (Shipped: 2026-11-25)

**Phases completed:** 3 phases, 17 plans, 47 tasks

**Key accomplishments:**
- Portable-C interpreter seam (aligned-RAM fast-path accessors, separate non-inlined slow path, one profile-family predicate) proven behavior-identical by byte-identical differential output, five detected mutations and equal canonical reports, plus a local non-gating A/B benchmark with a dated baseline.
- Executable OpenSSL-3 minisign admission of the pinned Zig 0.17.1 producer (22 per-marker refusal controls, verify-then-extract from one buffer) and a probe tool whose counting rule and cut bounds are frozen before any probe exists, with the pinned archive reacquired and verified on the first attempt.
- The pinned Zig 0.17.1 producer compiled an original barrier-bearing draft of the Phase 15 VI guest to 12 counted new instruction forms (9 with semantics, 3 no-op-class barriers) with no FPU, helper or unclassified word, and the FORM-02 gate is recorded as within-cut under the rule frozen before the probe, with zero margin on the total bound.
- The twelve Implement-line forms run on the homebrew profile through four new accessors, proven by 224 ISA-derived vectors whose literals are re-derived by a separate Python port of the PEM pseudo-code, refused on the synthetic profile, and enrolled as an exactly-inventoried forms_api case set in both canonical gates and the package proof.
- The twelve probed integer forms, their project policies, the time-base refusal with its Phase 14 owner and the measured-subset limit are public and checked by the docs gate, and Phase 13 closes with both canonical gates green, the normalized receipts equal to the pre-seam baseline apart from forms_cases and the archive digest, and 13-VALIDATION.md signed off from observed evidence.
- The third profile `homebrew-vi-1` exists behind an options constructor and a three-row descriptor table, advances a u64 model clock of 3 ticks per retired instruction readable through `gc_read_guest_time` and through `mfspr` XO 339 / `mftb` XO 371 (TBL = floor(i/4), split-invariant across budgets 1, 17, 4096), with both canonical lanes green, normalized reports equal to the pre-phase baseline and exactly two new exported symbols.
- homebrew-vi-1 now has coherent cached and uncached RAM windows, a hardware window holding only the VI block, and the literal 34-half VI register file (mask, reset, DI-high rule, computed DPV and DPH) with a two-source record whose eleven timing-critical rows both public sources confirm; the flat profile and both canonical lanes are unchanged.
- homebrew-vi-1 now runs a half-line beam against model time through one slice-to-deadline loop with a single step() call site: DPV and the four DI interrupt statuses match the closed forms (20,597, 10,299, 8,108,100, 16,216,200, 16,247,088) split-invariantly, at most one boundary is processed per call, guest misprogramming falls back deterministically, flat and synthetic behavior is byte-identical to the pre-phase core, and both canonical lanes pass.
- tools/time_reference.py re-derives all 258 tagged literals of tests/time_mmio_api.c from exact NTSC rationals, the PowerPC and VI field layouts and an instruction-level model of each polling guest over its own beam (no C literal needed correction), proves with a four-mutation self-test that it can fail, the sixteenth case fuzzes 192 MMIO and VI programs for split invariance, and fifteen planted mutants are each detected for their intended reason with both canonical lanes still green.
- A private-variant seam reaches the 32-bit TBL wrap (TBL 0xFFFFFFFE, 0xFFFFFFFF, 0, 1 with the TBU carry and a torn-then-consistent 64-bit join) and checks the beam invariants after every call of a 10,752-store random MMIO stream; the allocation inventory covers the new constructor; docs/homebrew-vi-profile.md publishes the model, windows, register table, polled timing and every project-defined choice; and time_mmio_api, the eight-case allocation inventory and the time reference stage are enrolled in both canonical lanes and the package proof after one reviewed admission refresh, with both lanes green and the baseline comparison equal.
- The three older public documents and two stale comments now describe homebrew-vi-1 exactly (time-base words refused on the synthetic and flat profiles and implemented only there, capability 7687 beside the unchanged 7 and 1543, model ticks never hardware cycles, scanout, frames, interrupts, SI, audio, GX and PAL still absent) with 224 vectors and 651 tags untouched, and Phase 14 closes with both canonical lanes green, normalized reports equal to the pre-phase baseline, exactly two new exported symbols, a Phase 14 lessons section and a signed-off validation file; a benchmark re-measure at close shows the surface minimum above its tolerance in two of three runs on a loaded host, reported rather than waved away.
- homebrew-vi-1 now latches the guest-programmed picture at every field end and returns it through gc_query_video / gc_read_video as raw YUYV (capability 7719), proven end to end by a hand-assembled guest, with the pre-phase baseline captured first and both canonical lanes still green.
- tools/video_reference.py now derives 172 tagged values of tests/video_api.c without emulator bytes, six more hand-assembled cases (eight in total) pin the frame API order, the blank tiers, the page-offset rule, the exact RAM-end extent and the latch timing, and all fourteen planted mutants of the 15-01 code are detected; the 15-01 code needed no change.
- An original freestanding C guest double-buffers four frames between XFB A and XFB B (above 16 MiB, page-offset path) driven by DI0 and DPV polling; the pinned compile emits only the seven already-implemented forms (4 semantic, 7 total, zero re-probes needed), the guest is admitted behind a literal oracle committed before admission, and all 2,457,600 latched bytes of its eight fields equal that oracle, with split invariance across four call schedules, failing controls with exact markers and a byte-identical pinned replay.
- video_api has a twelfth case that streams hostile register stores through a fixed record interpreter (48 seeded programs, budgets 4096, 17 and, for eight, 1) and checks every one of its 308 latches against the programs' own store timeline, twenty planted mutants are all detected after an unmutated control, and 15-BENCHMARK.md records the cost (sanitizer runtime 6.48 s at most, CTest TIMEOUT 26 s) with no lever needed.
- The installed consumer reads and byte-checks every flipped field of the admitted VI guest (all 2,457,600 bytes against its own literal band specification, digest 83d3f1f296c72325) in both installed and relocated builds, the profile and qualification documents state the frame contract and its limits with enforced phrases, and one reviewed admission refresh enrolls the whole video inventory in both canonical lanes with legacy evidence unchanged.
- The remaining public documents now state capability 7719, the field-end XFB snapshot and raw frame API and every remaining limit; docs/libfuturo-fit.md records a dated 2026-11-25 refresh (LibFuturo has no YUYV, analog, four-port or rumble contract, adoption unqualified); both canonical lanes ran six times each green with the final baseline comparison clean, two new symbols, and cost minima of +4.79 s (normal) and +7.14 s (sanitizers, after one repeat set), with lessons and a signed validation record.

---

## v0.4 — Compiler-built software framebuffer (complete locally: 2026-11-10)

Delivered one original compiler-built, runtime-input-driven software surface through
native memory inspection and the independently installed/relocated C package.

- The admitted real compiled loop produces all 6,144 bytes of a 64×48 surface;
  independent baseline/alternate bytes, initial zeros and partial progress are checked.
- Five measured ordinary integer forms and additive CTR inspection preserve existing
  public layouts, profiles and capabilities, without a new core video interface.
- Independent instruction vectors and complete execution/reset/refusal/peer-state
  checks pass under normal and actual ASan/UBSan execution.
- The same two installed consumer builds now prove five routes and export a fully
  checked direct-Y PGM, with exclusive output creation and strict retained-artifact proof.
- Explicit isolated producer replay byte-matched the admitted ELF; recurring checks
  remain offline with zero producer invocations and no runtime dependency.

**Scope:**3 phases,4 plans,10 tasks; all10 selected requirements verified.
**Closeout:**verified; zero overrides, open findings/threats or human UAT.
**Evidence:**[audit](milestones/v0.4-MILESTONE-AUDIT.md),
[integration](v0.4-INTEGRATION.md), [roadmap](milestones/v0.4-ROADMAP.md),
[requirements](milestones/v0.4-REQUIREMENTS.md),
[archive preservation](milestones/v0.4-ARCHIVE-VERIFICATION.json),
[qualification](../docs/qualification.md).
**Local checkpoint:**`gsd/v0.4`, planning only; no remote push, release or publication.
**Limits:**software pixels and host visualization do not qualify GX/VI, timed scanout,
calibrated color, general ABI or playable-game compatibility. The installed writer used
normal builds; post-open libc failures were not fault-injected. Other hosts, hardware
and hosted CI remain unqualified. Local timing receipts do not establish hosted cost
or emulator performance.
**Next:**no active milestone; a future owner-selected scope continues numbering at13.

---

## v0.3 — Compiler-built homebrew execution (complete locally: 2026-11-10)

Delivered one admitted real Zig0.17.1 Clang/LLD original freestanding C ELF through
the deterministic native API and independently installed/relocated C package.

- Original compiled caller/callee uses runtime input, two stack frames, LR save/restore,
  return and post-call work; independent literal result29 appears at25 retirements.
- Exactly five measured homebrew-only forms and an additive LR inspector preserve
  the existing public register layout, synthetic behavior and old native routes.
- Complete RAM/GPR/CR/PC/LR fault/refusal/continuation/reset/isolation and strict report/
  source/product freshness checks pass under normal and actual ASan/UBSan execution.
- Authenticated pinned development producer, explicit byte-identical replay, separate
  rights/oracle ancestry and exact admitted bytes keep regressions offline.
- Existing two independent consumer builds now verify four routes, with three caller
  fixture identities, actual installed header/archive and relocation/wrong-result proof.

**Scope:**3 phases,3 plans,7 tasks; all12 selected requirements verified. SDK archive
statistics reported zero tasks/no accomplishments; actual summary metrics3+2+2 and
executed evidence supply the corrected values. No runtime dependency was added.
**Closeout:**verified, zero overrides/open findings/threats/human UAT.
**Timeline:**2026-11-10 local. Local stage timings are in phase summaries/build receipts;
hosted execution/cost, model billing and guest performance are unmeasured.
**Evidence:**[audit](milestones/v0.3-MILESTONE-AUDIT.md),
[integration](v0.3-INTEGRATION.md), [roadmap](milestones/v0.3-ROADMAP.md),
[requirements](milestones/v0.3-REQUIREMENTS.md), [qualification](../docs/qualification.md).
**Local checkpoint:**`gsd/v0.3`, planning only; no remote push, release or publication.
**Next:**owner-selected upstream-scoped milestone; continue numbering at10. Broader
integer/memory workloads and guest-derived GX/VI are rolling candidates toward playable
original software, not an initialized scope.

---

## v0.2 — Original DOL/ELF homebrew loading (complete locally: 2026-11-10)

Delivered original DOL and static ELF loading through the explicit bounded flat
homebrew native profile, retaining the synthetic route. Both execute independent
semantic results through native tests and copied installed/relocated C consumers.

- Checked bytewise parsing and compact owned plans enforce input/memory/header caps,
  map text/data/zero-fill and validate complete executable entries.
- Rejected parser, unsupported-subset and every ownership-allocation failure preserve
  complete live/fault and future-reset state; normal/install artifacts exclude hooks.
- Original standard-library assembly products have independent words/maps/semantic
  expectations and explicit source/tool/product/rights ancestry.
- Exact reports and receipts reject incomplete, wrong or stale evidence; configured
  normal/actual ASan/UBSan routing and prepared CI remain meaningful and bounded.
- Public reproduction and qualification distinguish this project-built route from
  external toolchain/runtime, hardware/boot/devices, other-host and hosted evidence.

**Scope:** 3 phases, 4 plans, 11 tasks; all 19 selected requirements verified.
The SDK archive inferred zero tasks/no accomplishments; actual counts are reconciled
from all four summaries' metrics (3+3+2+3) and their implementation evidence.
**Closeout:** verified; zero verification overrides, open threats or human UAT.
**Timeline:** 2026-11-10 local. **Source inventory:** 1,613 C/header lines and
1,182 Python lines, excluding generated/build outputs. No dependency was added.
**Evidence:** [audit](milestones/v0.2-MILESTONE-AUDIT.md),
[integration](v0.2-INTEGRATION.md), [roadmap](milestones/v0.2-ROADMAP.md),
[requirements](milestones/v0.2-REQUIREMENTS.md),
[public qualification](../docs/qualification.md).
**Local checkpoint:** `gsd/v0.2`, planning only; no remote push, release or publication.
**Next actor:** Owner selects a future milestone when ready. Recommend an admitted
external-toolchain fixture and its required Gekko subset before claiming producer/
C runtime interoperability. No user action is needed for this completed work.

---

## v0.1 — Bounded native diagnostic (complete locally: 2026-11-10)

Delivered a deterministic C17 synthetic integer machine and an independently
verified installed/relocated C consumer. This GSD milestone label is not a
software release or redistribution grant. No remote or publication was created.

- Original independently expected guest executes with bounded progress,
  inspection and explicit unsupported behavior.
- Copied-content lifecycle, transactional refusals, capability negotiation and
  independent instances have always-on native checks.
- Strict harness controls distinguish wrong results, malformed/missing reports,
  failure and direct-child timeout; the native suite runs under ASan/UBSan.
- Installed/relocated consumers verify actual archive/header identity, conflicting
  discovery and wrong-prefix refusal; stale evidence fails closed.
- Public qualification explains local evidence, measured cost, unqualified
  hardware/game/boot routes and prepared CI commands.

**Scope:** 3 phases, 3 plans, 9 tasks; all 22 selected requirements verified.
The archival CLI inferred zero tasks/no accomplishments from these summary
shapes; these counts and accomplishments are reconciled from the three
`metrics.tasks_completed: 3` summaries and actual implementation evidence.
**Closeout:** verified; no acknowledged verification overrides or pending UAT.
**Timeline:** 2026-11-09 through 2026-11-10 local.
**Source inventory:** 662 C/header lines and 669 Python lines at closeout,
excluding generated/build outputs. No runtime dependency was added.

Evidence: [audit](milestones/v0.1-MILESTONE-AUDIT.md),
[integration](v0.1-INTEGRATION.md), [roadmap](milestones/v0.1-ROADMAP.md),
[requirements](milestones/v0.1-REQUIREMENTS.md),
[public qualification](../docs/qualification.md).

**Local checkpoint:** `gsd/v0.1` (planning milestone only, no remote push).
**Next actor:** Owner selects another milestone when ready. Recommend a bounded
original source-built DOL/ELF loading route with explicit initial state and an
independent semantic oracle. License and publication remain separate decisions.
