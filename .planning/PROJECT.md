# GameCubicle

## What This Is

GameCubicle is a new Nintendo GameCube emulator for people who want faithful,
useful play and developers who need an embeddable, deterministic machine.
The core should be portable C, with a clear native interface and independently
verified host integration. Playable rights-cleared software and broader
compatibility remain the product direction beyond early diagnostic milestones.

## Current State

Seven milestones are complete locally through v0.7. The portable C17 machine runs its synthetic
integer route, original DOL/static ELF assembly, the admitted compiled caller/callee, an
original compiler-built software surface through `homebrew-flat-mem1-1`, the additive
`homebrew-vi-1` profile (model clock of 3 ticks per retired instruction, cached/uncached/hardware
windows, a 34-half VI register file with closed-form NTSC polling, and a field-end XFB latch
exposed as raw YUYV through `gc_query_video` and `gc_read_video`, capability sum 7719), and now
the additive `homebrew-si-1` profile (capability sum 7735; flat 1543, synthetic 7 and 7719
unchanged). `homebrew-si-1` adds a static region-table MMIO seam, a 32-bit-only SI register
file with standard-pad commands 0x00, 0x40 (analog mode 3) and 0x41, polls evaluated on the VI
half-line clock under one sampling rule, and a public pad API: `gc_set_pad_port` (four ports,
analog sticks and triggers, digital clicks) and `gc_read_pad_output` (per-port rumble level,
generation and change tick). Reset and load keep attached pads and clear SI state and rumble.
An original pinned-compiler guest (3 new instruction forms) polls four ports through raw SI
registers, moves and recolors pixels in the double-buffered XFB and drives rumble; native tests
and the same two installed/relocated consumer builds (`--pad <file> <partition>` route, no third
build) match 19 fields of 307,200 bytes and the rumble output to a literal input tape. Normal and
actual ASan/UBSan checks, four-profile allocation-failure coverage, a seeded SI write-stream
fuzz, a planted-mutant campaign and split-invariance properties pass with 51 of 51 phase
threats closed and no open finding or human UAT.

v0.7 added the additive `homebrew-int-1` profile (id 4, capability sum 15927; the legacy sums are
unchanged): MSR/SRR0/SRR1, external 0x500 and decrementer 0x900 delivery before each fetch with a
zero-tick entry, a closed-form decrementer, PI cause/mask registers, VI and SI level lines derived
from device state, a stored VI 0x6C register, a project-defined physical RAM alias for aligned
32-bit data accesses, and the public read-only `gc_read_interrupt_state` inspector. An original
compiled ISR guest owns the XFB flip and replays the v0.6 pad tape through the new `--irq` route of
the same two installed/relocated consumers, matching the v0.6 pixel and rumble digests; 17
hand-assembled unit controls, six guest floors and 14 planted mutants carry the delivery semantics.
The guest never writes SICOMCSR, so SI line behavior is covered by the native line tests. The gate
now lands stages 19p through 21d.

This establishes a replayable host-input and rumble path, not hardware behavior: the poll
schedule, INBUF/RDST details and every SI item beyond cited sources are project-defined and
labeled hardware-unverified. Interrupts exist only on `homebrew-int-1` (project-defined, hardware-unverified); no audio, GX/EFB, PAL, libogc `PAD_Init`, calibrated
color, retail boot, cycle accuracy, other hosts or hosted CI are established. LibFuturo (read
read-only 2026-11-25, refreshed in v0.6) has no analog axes, four-port identity, rumble output or
YUYV format, so adoption stays unqualified. The v0.6 cost bound (+8 s over the pre-change
baseline) is met on warm-cache minima, which the owner accepted on 2026-12-02; serial and cold
runs exceed it. The repository is public under the Apache License 2.0 (selected 2026-12-03); no release channel is selected. GSD milestone labels
are local planning checkpoints.

Next: no milestone is active. Candidates (v0.8 AI DMA audio, v0.9 GX clear and EFB copy, v0.10 libogc
boot target) are listed in ROADMAP.md Rolling Horizons; v0.7 carry-forward debt is in STATE.md.

## Core Value

Run rights-cleared GameCube software faithfully through a deterministic machine
whose behavior and integration claims are supported by reproducible evidence.

## Requirements

### Validated

- Verified additive `homebrew-int-1` interrupt/exception substrate (MSR/SRR0/SRR1, 0x500/0x900 delivery, closed-form DEC, PI/VI/SI lines, physical RAM alias, `gc_read_interrupt_state`), an independent interrupt oracle committed before implementation, an original compiled ISR guest matching the v0.6 digests through the installed `--irq` route, hand-assembled controls, 14 planted mutants, and a documented profile — v0.7 Phases 19, 20, 20.1 and 21.

- Verified region-table MMIO seam with unchanged legacy evidence, additive `homebrew-si-1` (7735), SI register file and standard-pad transfers against an independent source-tagged oracle, VI-clocked polls with one sampling rule, public `gc_set_pad_port`/`gc_read_pad_output` with reset/load pad retention, an original compiled input-driven guest matched to a literal tape, installed/relocated `--pad` consumer proof, canonical SI inventories and planted mutants, bounded parallel canonical ctest, and public limits/deviations with the v0.5 debt folded in — v0.6 Phases 16-18 (21 of 21 requirements).

- Verified guest-time model, address windows, MMIO seam, literal VI register table, polled DI/DPV timing, field-end XFB latch, raw YUYV frame API, original compiled double-buffering guest with independent byte-exact oracle, installed/relocated consumer proof, allocation/fuzz/split-invariance evidence and qualification of limits — v0.5 Phases 13-15.

- Verified exact installed/relocated surface consumption, full independent raw/PGM
  bytes, no-overwrite errors, strict post-generation receipts and current offline
  qualification with the existing two consumer builds — v0.4 Phase 12.

- Verified surface-specific full-state continuation/refusal/reset/replacement/instance isolation, independent instruction edges, actual semantic negatives and stale/missing evidence controls — v0.4 Phase11.

- Verified exact independently admitted/replayed original compiled surface, full baseline/alternate pixels, zero/partial progress and measured homebrew forms — v0.4 Phase10.

- Verified complete compiled RAM/GPR/CR/PC/LR fault/refusal/reset/continuation and profile/instance boundaries under normal and real sanitizers — v0.3 Phase8.

- Verified pinned external compiler-built original C-to-C stack/LR ELF execution, strict offline admission/reproduction and native normal/ASan evidence — v0.3 Phase7.

- Verified installed/relocated DOL and ELF consumption, exact current input/artifact
  receipts, specific failure controls, useful canonical CI routing and public
  qualification with no human UAT — v0.2 Phase 6.

- Verified static ELF32 BE PowerPC and unchanged DOL fixture, independent semantics, complete cross-format refusal/reset, bounded campaigns and private actual-source allocation-failure/instrumentation/exclusion proof — Phase 5.

- Verified original project-assembled DOL through the explicit 24 MiB flat homebrew native route, exact startup/map, bounded independent mailbox result, DOL refusals, reset/ownership and legacy regression — Phase 4.

- Verified original synthetic guest through a deterministic native C API with independently expected results, copied-content lifecycle, bounded progress and inspection — Phase 1.
- Verified local strict-C17 Release workflow with named evidence/failure controls and original-fixture provenance — Phase 1.
- Completed early LibFuturo fit assessment; adoption remains unqualified — Phase 1.
- Verified transactional load/refusal, independent instances, strict harness failures and actual ASan/UBSan native execution — Phase 2.

- Verified byte-identical installed/relocated package through an independent C consumer, stale-evidence refusal, locally executed CI commands and measured workflow cost — Phase 3.

### Active

- [ ] Next milestone to be selected through the saved fan-out protocol (see ROADMAP.md Rolling Horizons).
  Publication, license and physical qualification retain their separate gates.

### Out of Scope

- Wii, Triforce, Game Boy Player and special/network peripherals are separate
  candidates, outside the baseline retail GameCube scope.
- Protected firmware, games, raw saves and SDK material cannot be acquired or
  committed as part of kickoff. Fixture code, tools, assets, generated bytes and
  redistribution require separate provenance and rights evidence.
- Remote creation, publication, paid services and physical testing require their
  applicable authority. Public under Apache-2.0 since 2026-12-03; no release channel is selected.
- Sibling-project changes and inherited qualification claims are excluded.

## Context

The owner selected the name GameCubicle and the Nintendo GameCube product
direction. Name selection does not establish trademark clearance. The bootstrap
is dated research input, not a frozen ABI, dependency, license or milestone.
Existing emulator prior art must inform concrete adopter value and verification;
agreement with another emulator alone does not establish hardware accuracy.

The repository initially contained instructions, an autonomy policy and planning
configuration, with no source, tests, remote or formal project records. No
hardware, firmware or game qualification has been performed. The original
synthetic fixture now has local semantic evidence; this does not qualify retail hardware. Research
must independently check material public claims and distinguish observations,
proposals, decisions and unknowns.

The owner selected the recommended first milestone on 2026-11-09: a small original PowerPC diagnostic under an
explicit synthetic direct-entry state, semantic RAM/mailbox assertions, bounded
execution and a public C API consumed from an installed/relocated package.
The libogc-first and firmware-first alternatives remain deferred. Diagnostic success must never be
described as console boot, cycle accuracy, GX emulation or game compatibility.

## Constraints

- **Language:** Prefer portable C; select edition/toolchain from evidence. Reopen
  Rust/C++ only for a concrete need. Host acceleration belongs behind boundaries.
- **Machine:** One deterministic machine owns guest state and scheduling. Host
  clocks, files, devices, presentation and durable writes stay outside.
- **Interface:** Specify ownership, lifecycle, input sampling, bounded progress,
  raw A/V, content/firmware, media, snapshots and refusal postconditions before
  claiming each capability. In-process embedding is not a security sandbox.
- **Evidence:** Use original or admitted fixtures, independent expected results,
  explicit test inventories and negative controls. Retired instructions are not
  hardware cycles; repeatability is not hardware correctness.
- **Dependencies:** Prefer small flat dependencies; justify runtime and build
  roles separately. No speculative downloads or unqualified API adoption.
- **Workflow:** Follow AUTONOMY.md. Routine reversible choices proceed within
  selected scope, including required verification, review and bounded fixes.
  Preserve real milestone, rights, publication, cost and safety gates.
- **Public artifacts:** Use self-contained public citations; omit private paths,
  cross-project history, protected content, credentials and business identifiers.

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Name and target: GameCubicle, Nintendo GameCube | Explicit owner direction | Accepted |
| Prefer portable C and a deterministic native machine boundary | Explicit owner direction | Implemented C17 native boundary with declared synthetic and flat original-homebrew capabilities |
| Preserve existing autonomous configuration | Established project workflow; avoid duplicate onboarding | Accepted |
| First milestone: original synthetic direct-entry diagnostic, bounded native C API and installed consumer | Owner accepted the recommendation ("follow ur recs") | Locally verified; retail region/revision/firmware/video remain deferred and unqualified |
| v0.2 explicit bounded DOL/static ELF through a project-defined flat profile | Original assembly first establishes observable loading; distinct from retail boot or C runtime | Good — independent native and installed/relocated evidence |
| Original standard-library fixture builder and separate goldens/oracle | No installed PPC producer existed at v0.2; avoid downloads, dependencies or unsupported interoperability claims | Good — reproducible admitted DOL/ELF, external producer remains unqualified |
| Owned normalized plans and private actual-source failure injection | Preserve complete live/future-reset state and keep test controls outside installed API | Good — normal and actual sanitizer proof |
| Exact inventories, source/artifact freshness and meaningful CMake regression routing | Missing or stale evidence and the language-sniff no-op must fail closed | Good — specific negative controls and local CI syntax/checks |
| Pinned Zig0.17.1 external producer and exact original C ELF | Small isolated development producer with authenticated archive, no linked runtime, strict source/product/oracle rights inventory and actual byte replay | Good — exact native and installed/relocated fixture verified |
| Five measured homebrew-only call/LR/update forms and separate LR inspector | Real compiled calls/frames without changing synthetic acceptance/refusals or existing gc_registers layout | Good — independent vectors, full-state refusal/reset/continuation and real sanitizers |
| Offline admitted bytes plus explicit non-admitting replay | Avoid downloads/guest rebuilding in canonical/sanitizer/package work while retaining actual external producer proof | Good — zero guest producer calls per regression, same two consumer builds now prove four routes |
| v0.4 compiler-built software surface through existing memory inspection | Useful compiled loop and visible host artifact without inventing a device/frame API | Good — independent baseline/alternate, zero/partial, native and installed evidence |
| General measured homebrew forms and additive CTR inspector | Support actual compiled output while preserving existing layouts, profiles and capabilities | Good — literal instruction edges and complete state/failure checks |
| Fixed exclusive host PGM export and post-generation receipt | Preserve caller files, compare independent bytes and avoid a freshness cycle | Good — both installed consumers and semantic/output/receipt negatives |
| Invalidate receipts and retained artifacts before imports or canonical checks | Early harness failures must not leave stale success evidence | Good — isolated missing-validator and earliest-guard regressions |
| v0.5 additive `homebrew-vi-1` profile with a model clock, MMIO seam and VI beam; flat profile unchanged | VI needs time and a device window; ticks stay a labeled model, never hardware cycles | Good — closed-form NTSC polling, split invariance, legacy evidence byte-identical |
| Field-end XFB snapshot as a raw YUYV frame API (size-prefixed, pull-based, no color conversion, one `GC_BUFFER_TOO_SMALL` info write) | Smallest honest scanout; conversion and weaving are host policy | Good — independent literal oracle, installed consumer, project-defined latch labeled hardware-unverified |
| Top-left page-offset flag governs both XFB parities | Hardware-run library behavior over the community document; recorded conflict | Good — divergent cases pinned by hand vectors; project-defined |
| v0.6 SEAM-02 within-cut gate: real final guest probed first, fallback to v0.7 if over cut; amended in Phase 18 to arm OUTBUF before polling and re-probe | A compiled guest that ignored every pad was found only at 18-01 execution; the amendment re-probed (compile 2 of 3) and stayed at 3 new forms | Good — within cut; lesson: exercise the guest's first behavior before pinning the gate |
| v0.6 static region-table MMIO seam (32-bit paths only), VI the only legacy row | Adding SI without changing VI behavior needs a dispatch seam, not hardwired accessors | Good — v0.1-v0.5 evidence byte-identical, capability sums 7719/1543/7 unchanged |
| v0.6 additive `homebrew-si-1` superset profile (7735); poll evaluated inside the VI boundary, no second deadline | Every poll on the half-line grid lands on a VI boundary; keeps the one-boundary-per-call static assertion and legacy profiles byte-identical | Good — split-invariant at nominal and reprogrammed timing; schedule and INBUF/RDST details labeled hardware-unverified |
| Host pad store updated immediately, sampled only at poll instants and TSTART (one sampling rule); reset/load keep pads, clear SI and rumble | One chunking-independent rule; pads are host device state | Good — wrong-split control and partitions 1/17/4096/random agree |
| Public pad API `gc_set_pad_port` and `gc_read_pad_output` with frozen 24-byte layouts and a copied refusal order | Smallest honest host input/output surface; calibration and mappings are host policy | Good — contract, refusal and isolation cases; no new `gc_status` |
| Compiled input-driven guest plus `--pad <file> <partition>` route in the two existing installed consumers | Installed-consumer proof without a third build | Good — 19 fields byte-matched to a literal tape in both builds |
| Stage-gated enrollment of SI inventories with a pinned stage list and exactly two reviewed `tools/check.py` admissions | One batched admission bounds gate churn; the pin catches a shortened stage list | Good — residual gaps (marker deleted with its pin line and others) deferred to a third reviewed admission in v0.7 |
| Cost bound read on warm-cache minima (accepted by the owner 2026-12-02) | Cold-cache mutant campaign and serial lanes exceed +8 s; digest cache makes warm cost negligible | Accepted — serial and cold overruns documented, not gated |
| v0.7 additive `homebrew-int-1` profile, pre-fetch delivery with zero-tick entry, 0x500/0x900 only, compiled guest as integration smoke with hand-assembled controls carrying semantics | Legacy sums/evidence stay byte-identical; "same pixels" alone cannot prove delivery | Good — shipped; the guest was revised once (frame-word-indexed flip table) and SI line behavior rests on native line tests |
| LibFuturo adoption | Requires current contract fit and installed consumer evidence | Pending; no dependency selected |
| License, visibility and first publication | Material owner decisions; local work can proceed separately | Open |

## Evolution

At each phase transition, move verified requirements to Validated, remove or
defer invalidated requirements with reasons, record new evidence and decisions,
and update the current description. At milestone boundaries, review all
sections, the core value and exclusions, keeping future playable software and
compatibility visible. Follow AUTONOMY.md for subsequent milestone research.

---
*Last updated: 2026-12-03 after v0.7 milestone.*
