# Roadmap: GameCubicle

## Overview

**Selected milestone: v0.1 — Bounded native diagnostic.** The owner accepted
this recommendation on 2026-11-09 ("follow ur recs"). Local discussion, planning,
implementation, verification, review and bounded fixes are authorized across
these three phases. No new milestone or publication is authorized.

The milestone delivers an original synthetic direct-entry integer diagnostic,
a bounded native C API and an independent installed/relocated consumer.

The synthetic profile defines its own initial state and narrow instruction
subset. It selects no retail region, board/firmware revision or video mode and
qualifies no retail reset, boot, hardware accuracy, GX or game compatibility.
C17 and CMake are implemented and locally verified on macOS arm64; broader
host/compiler coverage and tool floors remain unqualified. License, visibility and
publication are separate open gates; once scope is selected they do not prevent
authorized local implementation and verification.

## Phases

The three phases below belong only to the selected initial diagnostic milestone.
Sequential numbering follows the current configuration; all three plans are complete.

- [x] **Phase 1: Original guest through the native API** - Reproduce and execute an original guest with independent semantic results and bounded progress. (completed 2026-11-10)
- [x] **Phase 2: Reliable bounds and refusal behavior** - Preserve state across invalid requests and expose bounded failures through an adversarial harness. (completed 2026-11-10)
- [x] **Phase 3: Installed consumer and scoped qualification** - Prove installed/relocated integration and report exactly what the evidence establishes. (completed 2026-11-10)

## Phase Details

### Phase 1: Original guest through the native API
**Goal:** As a C developer, I want to reproduce and run the original synthetic guest through the native API, so that I can inspect independently expected results and understand the route’s limits.
**Mode:** mvp
**Depends on:** Nothing (first phase; milestone selected)
**Requirements:** GUEST-01, GUEST-02, GUEST-03, GUEST-04, CORE-01, CORE-02, CORE-03, CORE-04, PKG-03, FIT-01, TEST-01
**Success Criteria** (what must be TRUE):
  1. A developer can reproduce the original guest bytes from admitted project-owned source or a documented literal generator and identify the versioned synthetic initial registers, memory, entry state, supported subset, source/binary digests, tools, rights and independent expected-result ancestry.
  2. A C caller can execute the declared integer, branch and aligned big-endian memory operations, inspect the expected guest-written RAM/mailbox and registers without mutation or I/O side effects, and receive an unsupported-operation result with the guest location outside the subset.
  3. A developer can build the core in explicit C17, create/reset/destroy a machine under documented ownership/content/error rules, and run a canonical local check with a named required inventory that rejects missing, empty or all-skipped evidence and keeps checks active in optimized builds. The workflow records tested tools/hosts separately from proposed coverage; guest execution needs no host files, clocks, presentation or devices.
  4. A caller can distinguish completion, budget exhaustion and faults with exact retired-instruction progress, observe documented bounded zero/excessive-budget behavior, and obtain identical final semantic state from repeated or split advances under identical inputs without calling instruction counts hardware cycles.
  5. An adopter can read an early LibFuturo fit assessment covering ownership, bounded time, analog controls/ports/rumble, raw A/V, firmware, disc sources and media/state identity. It records that no qualifying current public contract has been established and makes no adoption or shared-project-change claim.
**Plans:** 1/1 plans complete

### Phase 2: Reliable bounds and refusal behavior
**Goal:** As a native caller, I want to request bounded execution and transactional refusals, so that invalid content and broken harnesses cannot silently corrupt state or report success.
**Mode:** mvp
**Depends on:** Phase 1
**Requirements:** CORE-05, CORE-06, SAFE-01, SAFE-02, SAFE-03, TEST-02, TEST-03
**Success Criteria** (what must be TRUE):
  1. A caller can run two machines independently and reset either without affecting the other or retaining stale prior-run state.
  2. A caller can query the synthetic route's capabilities and receive explicit documented refusal for unavailable boot, input, A/V, media and snapshot operations without placeholder success.
  3. A caller can submit invalid, truncated, overflowing, misaligned or out-of-range direct-entry content and invalid API requests; checked size/address/entry arithmetic rejects them before execution and preserves machine state and caller outputs according to tested transactional postconditions.
  4. A non-completing guest returns at its instruction bound, while an independent external deadline detects a stuck core or harness and reports failure.
  5. A developer can observe the harness reject deliberately wrong results, missing output, malformed input/reports, guest failures, timeout/no progress and harness failures, and run targeted memory/undefined-behavior checks at implemented native/load/execute seams with failures and unavailable tools reported explicitly.
**Plans:** 1/1 plans complete

### Phase 3: Installed consumer and scoped qualification
**Goal:** As a C developer, I want to discover, link and run the installed diagnostic after relocation, so that I can trust its package boundary and scoped evidence.
**Mode:** mvp
**Depends on:** Phase 2
**Requirements:** PKG-01, PKG-02, TEST-04, DOC-01
**Success Criteria** (what must be TRUE):
  1. An independent C consumer can discover the installed package, link its public target and execute the diagnostic using only installed public artifacts.
  2. The same consumer succeeds after the install prefix moves, with source/build lookup excluded and the chosen package, headers and library identity checked against that prefix.
  3. A maintainer can run locally verified CI commands aligned with the canonical check. Hosted execution and timing are marked unavailable unless an authorized configured provider actually runs them; any actual runs include measured critical-path and duplicate-work findings before matrix or caching growth.
  4. A user can read a self-contained capability/evidence report distinguishing synthetic guest semantics and package integration from unavailable hardware, boot and game evidence, with public citations, no private locators, and the next playable-software candidates clearly labeled unselected.
**Plans:** 1/1 plans complete

## Progress

Execution order: Phase 1 → Phase 2 → Phase 3.
All three phases and all 22 selected requirements passed final-source verification.

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Original guest through the native API | 1/1 | Complete    | 2026-11-10 |
| 2. Reliable bounds and refusal behavior | 1/1 | Complete    | 2026-11-10 |
| 3. Installed consumer and scoped qualification | 1/1 | Complete    | 2026-11-10 |

**Coverage:** 22/22 v1 requirements assigned exactly once; no orphans or duplicates.
See [REQUIREMENTS.md](REQUIREMENTS.md#traceability) for the complete mapping.

## Unselected Rolling Candidates

These are future product horizons, without initial phase numbers or initial
requirement mappings. Each requires its own milestone selection and focused
evidence; the diagnostic is sequencing toward useful GameCube play.

- Original source-built DOL/ELF homebrew with route-specific startup and fixture admission; qualify libogc only for services actually exercised.
- Broader Gekko/system/FPU/paired-single, translation, cache visibility and scheduling behavior against independent expectations.
- Guest-derived GX/EFB/VI output and four-port SI standard-pad input, including analog axes/triggers, digital clicks and rumble, separate from host presentation and physical mapping.
- DSP/AI audio and ARAM transfers, followed by a small original rights-cleared playable input/audio/video loop.
- Separately selected firmware/boot and DI/disc routes with lawful inputs, exact retail profiles when relevant, and explicit media identities and errors.
- EXI cards, SRAM/RTC, host durability and identity-checked snapshots as distinct observable outcomes.
- A useful host frontend, optional contract-preserving bridges and performance improvements justified by measured correct workloads.

Research horizons in [SUMMARY.md](research/SUMMARY.md) do not authorize these
candidates. LibFuturo adoption remains unqualified until a current reviewable
contract and real installed consumer establish an actual route; assessment alone
does not authorize shared edits. Publication, license and release decisions remain
separate from future local implementation authorization.
