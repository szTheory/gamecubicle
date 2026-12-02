# Phase 17: VI-clocked polling, host pad API and lifecycle - Research

**Researched:** 2026-12-01
**Domain:** deterministic C device model (SI poll scheduling on the VI half-line beam), additive public C API, independent Python oracle, stage-gated enrollment in a frozen gate
**Confidence:** HIGH for in-repo mechanics (every cited value was read this session); MEDIUM for hardware-facing rules (all project-defined, "spec-derived, hardware-unverified")

<user_constraints>
## User Constraints (from CONTEXT.md)

Copied verbatim from `17-CONTEXT.md` (`## Decisions`, `### Claude's Discretion`, `<deferred>`).

### Locked Decisions

Inherited from the v0.6 synthesis and adversarial review ([synthesis](../../research/v0.6-SYNTHESIS.md), [adopter/API](../../research/v0.6-ADOPTER-API.md), [security/lifecycle](../../research/v0.6-SECURITY-LIFECYCLE.md)), adopted under AUTONOMY.md, and by Phase 16's verified results. Project-defined items are "spec-derived, hardware-unverified".

#### Constraints from Phase 16 (binding)
- `tools/check.py` is frozen: its single admission is spent. Stage 17 is already enrolled as marker-gated data and lands when `tests/pad_api.c` exists. Phase 17 must conform to the enrolled names: CTest `pad_api`; the thirteen case names `pad_set_contract`, `pad_set_refusals`, `pad_port_isolation`, `pad_output_motor`, `pad_output_refusals`, `pad_lifecycle`, `pad_alloc_counts`, `poll_schedule_nominal`, `poll_schedule_reprogrammed`, `poll_short_field_clamp`, `poll_sampling_rule`, `poll_split_invariance`, `poll_wrong_split`; exit-42 controls `--wrong-result` (marker `PAD_WRONG_RESULT`) and `--wrong-split` (marker `PAD_WRONG_SPLIT`); oracle check `tools/si_reference.py --check tests/pad_api.c`; doc headings in `docs/homebrew-si-profile.md`: "Poll schedule", "Host pad API and lifecycle", "Rumble output"; header phrases "spec-derived, hardware-unverified" and "no SI interrupt delivery" in `include/gamecubicle/gamecubicle.h`. Any name change needs a new reviewed admission; avoid it. The marker file `tests/pad_api.c` is created only in the plan's final task, after all thirteen cases pass (develop under a draft name, as in Phase 16). Stage 17 has an empty private-symbol list: new private seams must not appear as required private symbols, and none may leak into the normal archive or public header.
- Phase 16 already provides: region table, `homebrew-si-1` (capability 7735), the SI register file, `si_poll_port` / the poll-delivery function with INBUF lock and RDST rules behind private seams (`gc_test_si_poll`, `gc_test_si_set_pad`, `gc_test_si_state_hash`, `gc_test_si_events`), and `tools/si_reference.py` with the oracle model. Phase 17 reuses the same delivery function from `vi_boundary`; it does not re-implement it.
- The compiled SI guest stays in v0.6 (SEAM-02 gate: within cut); Phase 18 owns it.

#### Model first (ORACLE-02 ordering, binding)
- The independent Python guest model of poll scheduling and results is authored in `tools/si_reference.py` from the guest source's comment algorithm and the poll rules below, and committed by its own plan BEFORE any poll code in `src/`. It derives the schedule closed-form (first poll offset, cadence, clamps, short-field rule) and the expected results under a literal set schedule, plus the tagged literals `tests/pad_api.c` will carry. Every single-source or project-defined item (first-poll offset and cadence, RDST polarity, INBUF lock, origin, ID third byte, click threshold, NOREP timeout, transfer latency) stays labeled "spec-derived, hardware-unverified". The open source checks named in the roadmap (RDST clear point, INBUF lock against a second code source, first-poll offset and X units, motor-field delivery events) are resolved or logged before the poll specification freezes.

#### Poll scheduling (POLL-01) — Reversibility: costly
- No second deadline: the poll is evaluated inside `vi_boundary` processing when the half-line count reaches the poll point. The one-boundary-per-call static assertion (`src/vi.h`) stays. SIPOLL (X, EN, VBCPY) is latched at field start beside `vi_latch`; mid-field writes read back at once and take effect next field. First poll 15 half-lines of the latched half-line width after field start (231,660 ticks only at nominal HLW 429; 184,680 at HLW 342), then every 2X half-lines; X below 7 (including 0) clamps to 7 or disables, never a zero interval; a field of 15 half-lines or fewer polls nothing. Y and VBCPY remain stored-only. All project-defined.

#### Sampling rule (POLL-02) — Reversibility: costly
- The poll instant copies the host pad store into INBUF and sets RDST; a manual transfer samples the store at the TSTART store; no other path reads the store; no call-start snapshot exists; results are written at the poll tick, never lazily at read time. A set made after tick T is seen only by polls at ticks strictly greater than T (a call ending exactly at the poll tick has already processed it). Poll during the INBUF H-read lock is skipped and retried at the next instant (Phase 16 resolution).

#### Public API (PAD-01, PAD-02) — Reversibility: one-way (settled by the owner-authorized synthesis)
- Additive header declarations only: `GC_PAD_PORTS` 4, `gc_pad_device` (NONE, STANDARD), `gc_pad_port` (exact `struct_size`, `flags` 0, device, buttons, int8 stick/C-stick offsets from neutral with wire = value + 128, analog triggers 0..255 independent of the L/R click bits, reserved 0), `gc_pad_motor` (STOP, RUMBLE, BRAKE), `gc_pad_output` (exact `struct_size`, motor, generation, change tick, reserved), `gc_set_pad_port`, `gc_read_pad_output`, `GC_PAD_*` button macros in project words with a reserved-bit mask. No new `gc_status`: refusals use the existing invalid-argument and unsupported-capability statuses. Refusal check order mirrors `gc_read_video` (NULL, then missing `GC_CAP_INPUT` before `struct_size` is read, then struct_size, port, flags/reserved, device, buttons). Any refusal changes no machine state and leaves caller outputs untouched. Setting four ports is atomic in guest time (no guest time passes between calls), latest set wins, same-value sets are no-ops. Rejected: `gc_read_pad_port`, `gc_queue_pad`, `gc_advance_to_field_end`, `gc_set_pad_input`, a connected boolean.
- Rumble: `gc_read_pad_output` reports per-port motor level (stop, run, stop-hard), generation counter (restarts at reset, +1 on every level change) and change tick; it updates only when a poll or transfer carrying command 0x40 on an attached port delivers the motor field; other command words and disabling EN leave it; NONE and reset clear it; the level is the truth and the generation is a loss detector only; after a fault the last level is kept; hosts stop haptics on any non-running status; refusals preserve poisoned outputs.

#### Lifecycle (PAD-03) — Reversibility: costly
- Create starts with all four ports NONE. Reset and successful load keep attached pads and clear all SI/guest-visible state and rumble. Failed operations change nothing, proven by the private SI state-hash seam in every refusal test. No allocation after create (SI state stays embedded; allocation counts unchanged from Phase 16). Pad state is host device state and stays outside machine state; replays start from create.

#### Decided autonomously
- [Sched] Q: "Where poll state lives" → Selected: "extend the embedded gc_si struct and vi latch fields; no new allocation" — private layout inside one translation unit.
- [Sched] Q: "Poll arithmetic representation" → Selected: "integer half-line counts against the latched width, computed once per field start" — internal, covered by oracle vectors.
- [API] Q: "Button macro and field names" → Selected: "project-worded names mirroring the Phase 16 profile doc button map" — additive header names; the wire layout is fixed by the oracle, naming was settled in the adopter research.
- [Test] Q: "Randomized partition source" → Selected: "seeded xorshift partition fixed in the test with the seed recorded in the oracle" — test content only.
- [Test] Q: "Draft file naming before the marker lands" → Selected: "tests/pad_api_draft.c then git mv in the final task" — Phase 16 precedent.
- [Docs] Q: "Where poll schedule and API are documented" → Selected: "the three enrolled headings in docs/homebrew-si-profile.md" — doc layout is cheap to change; enrolled headings are fixed.

### Claude's Discretion
Plan splitting between model, schedule, API and lifecycle work is at Claude's discretion within the ordering constraints above (model plan first, marker last). Exact vector counts are at Claude's discretion.

### Deferred Ideas (OUT OF SCOPE)
- Guest, consumer route, mutant campaign, public limits/deviations (Phase 18); interrupts and decrementer (v0.7); `gc_read_pad_port`, tick-stamped input queue, `gc_advance_to_field_end` (reopen on a second consumer needing exact-split replay).
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| POLL-01 | Polls inside VI boundary processing; SIPOLL latched at field start; first poll +15 half-lines of latched width; every 2X half-lines; X<7 clamps/disables; field of 15 half-lines or fewer polls nothing; one-boundary-per-call assertion kept | "Poll hook design" (Q1) with closed forms and edge table; Standard hook code in "Architecture Patterns" |
| POLL-02 | One sampling rule; results written at poll tick; set after T seen only by polls > T | "Sampling rule mechanics" (Q1/Q2), oracle `poll_sampling_rule` rows (Q4/Q5) |
| POLL-03 | Identical across partitions that contain set ticks (1, 17, 4096, randomized) at nominal and reprogrammed timing; wrong-split control fails | "Split-invariance design" (Q5) with measured costs |
| PAD-01 | `gc_set_pad_port`, `gc_pad_port`, validation, no new status, no state change on refusal | "Public API freeze" (Q3) |
| PAD-02 | `gc_read_pad_output` level/generation/change tick; delivery events; NONE/reset clear; fault keeps; refusals preserve outputs | Q2 delivery mapping, Q3 layout, Q5 case map |
| PAD-03 | Lifecycle: create NONE, reset/load keep pads and clear SI+rumble, failed ops change nothing (hash seam), allocation counts unchanged | Q3 lifecycle table, hash extension, alloc invariants |
</phase_requirements>

## Project Constraints (from CLAUDE.md / AGENTS.md)

- Portable C core; select toolchain from evidence; one deterministic machine behind a clear native interface; physical devices, host clocks and durable writes stay outside (AGENTS.md). Pad state is host device state (CONTEXT).
- Treat executable/container/firmware/state inputs as bounded untrusted data; admit fixture source and generated bytes with provenance and independent expected-result ancestry. The oracle must keep independent ancestry from the C code.
- Follow `.planning/AUTONOMY.md`: adopt supported reversible choices within scope; automate verification early with negative controls and explicit test inventories; inspect measured CI critical-path cost; prefer small flat dependencies (memory: prefer copying small mechanisms to adding dependencies); record reusable lessons. Separate owner decisions, proposals, code observations, newly executed evidence and unknowns.
- Public artifacts self-contained: no personal paths, no private workspace history, no protected content. Sibling projects read-only. No second project's milestone/license inheritance.
- Do not obtain or commit protected firmware, games, SDKs or raw saves. Nothing in this phase adds an external package or asset.
- `tools/check.py` and `fixtures/original-sum.json` are frozen (single admission spent). [VERIFIED: `git log -n1 -- tools/check.py` = `a590cda test(16-04): enroll stage-gated SI inventories, ctest -j bound and reworded frame phrase`; `git diff --quiet ceb7dde HEAD -- tools/check.py fixtures/original-sum.json` exits 0 this session]
- Verify commands run under **bash** (zsh word-splitting differs; Phase 15 lesson), and ctest greps use `100% tests passed.*out of N` (Phase 16 lesson).

## Summary

Phase 17 is small in new device logic and large in contract surface. The poll hook is a dozen lines: a latch of SIPOLL beside the field-start path, one equality test of the post-increment `half_line` against a stored next-poll index inside the existing once-per-call boundary processing, and a loop over four ports that calls the Phase 16 `si_poll_port` with the boundary tick. Because every poll lands on a VI boundary and boundaries are at least 12,312 ticks apart while one call is at most 12,288 ticks, no second deadline is needed and the static assertion in `src/vi.h` is untouched. The two real design costs are (a) making the all-zero `gc_si` encode "no poll armed" so `si_reset` stays a one-line whole-struct assignment, and (b) extending `si_hash` so that the new state (generation, change tick, poll latch) is covered by the refusal and lifecycle proofs without adding a required private symbol.

The public API is two functions and two structs. The one-way risk is the struct layout and refusal order, so the plan freezes them by `_Static_assert` on sizes and offsets and by a `video_arg_order`-style poisoned matrix. The oracle plan comes first and must be self-contained in `tools/si_reference.py` (new `pad_api.c` group, a poll beam re-derived from the rules, tag vocabulary, seeded partition and wrong-split spec), with its conflict-log additions landing in `docs/homebrew-si-profile.md` in the same commit because `--check-doc` runs in every canonical lane. Measurements taken this session show budget-1 execution is nearly free in the core (0.013 s per nominal field normal, 0.038 s sanitizer), but a per-call state hash costs about 0.52 s per field, so budget-1 runs must observe cheaply (event counters, ~0.013 s per field) and hash only at checkpoints.

**Primary recommendation:** Five plans in five sequential waves: 17-01 oracle model (and doc conflict rows) with no `src/`, `include/` or `tests/` edits; 17-02 poll hook and schedule cases; 17-03 public API, rumble and refusal cases; 17-04 lifecycle, allocation, split-invariance and controls; 17-05 docs, then one final task that `git mv`s the draft to `tests/pad_api.c` and registers CTest in the same commit. Clamp X below 7 to 7. Respect per-port EN. Deliver motor and set `change_tick` at the boundary tick (poll) or the pre-retire model tick (TSTART).

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Physical pad state, calibration, dead zones, click thresholds, haptic actuation | Host application | — | AGENTS.md: physical controller calibration and mappings are host policy; the core stores bytes only |
| `gc_set_pad_port` / `gc_read_pad_output` validation and refusal order | Public API (`machine.c`, header) | — | Contract surface; mirrors `gc_read_video` gate order |
| Host pad store (`gc_si_host`) | Machine-owned host device state | Public API writes it | Survives reset/load; never touched by `si_reset` [VERIFIED: src/si.h:106-107 `static inline void si_reset(gc_si *s) { *s = (gc_si){0}; }`] |
| Poll arming/latch/cadence, motor delivery with tick, generation | SI device model (`src/si.h`, `gc_si`) | `machine.c` hook | Guest-visible state; cleared whole by `si_reset` |
| Boundary clock (half-line counter, field start, latched width) | VI beam (`src/vi.h`) | — | Already the only deadline owner; polls ride it |
| Poll evaluation call site | `gc_advance` in `src/machine.c` (post-slice boundary processing) | — | Only place that has both `gc_vi` and `gc_si`/host store |
| Independent expectations (schedule closed form, results, tags, partitions) | Oracle tool (`tools/si_reference.py`) | — | Process-independent from C; model-first ordering |
| Stage enrollment, inventories, controls | Frozen gate (`tools/check.py`) | CMake | Data already enrolled; Phase 17 only conforms |

## Standard Stack

No external package is added by this phase. Everything is in-repo C17, CMake, Python stdlib. [VERIFIED: CONTEXT.md "No new dependency"; Phase 16 research "No new external dependency"]

### Core
| Component | Version | Purpose | Why standard here |
|-----------|---------|---------|-------------------|
| `src/si.h` (extend) | in-repo | poll latch, schedule step, motor delivery with tick, hash extension | Phase 16 delivery function already lives here; one translation unit |
| `src/machine.c` (extend) | in-repo | boundary hook, two public functions, reset/load interplay | Mirrors the existing VI boundary and `gc_read_video` patterns |
| `tools/si_reference.py` (extend) | in-repo, Python 3.15.2 on this host | poll model, `pad_api.c` group | Existing import gate, tags, rows, self-test |
| CMake + CTest | 4.4.3 | `pad_api` target linking `gamecubicle_alloc_test` | Same wiring as `si_api` (CMakeLists.txt:152-160) |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Poll check inside `vi_boundary` post-processing | Second deadline scalar `si.next_tick` | Rejected by the adversarial review: deletes a compiler-checked invariant, adds mid-slice SIPOLL hazard |
| Clamp X<7 to 7 | Disable polling for X<7 | Disable makes input silently dead from a guest that writes a small X with EN set; clamp keeps EN the single enable (recommended) |
| Per-call `gc_test_si_state_hash` at budget 1 | Event counters per call, hash at checkpoints | Hash per call is 0.52 s/field (measured); counters 0.013 s/field |

**Installation:** none.

**Version verification:** toolchain probed this session: Python 3.15.2, CMake 4.4.3, Apple clang 21.0.0, ctest 4.4.3, GNU bash 5.2.37. [VERIFIED: command output this session]

## Package Legitimacy Audit

Not applicable: this phase installs no external packages.

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Architecture Patterns

### System Architecture Diagram

```
HOST THREAD (between gc_advance calls)                   GUEST TIME (one gc_advance call)
-------------------------------------                    ---------------------------------
gc_set_pad_port(m,port,&p)                               slice loop: run instructions until the
  NULL? -> cap INPUT? -> struct_size? ->                   instruction whose end tick reaches
  port? -> flags/reserved? -> device? ->                   vi.next_tick, then STOP the slice
  buttons?   (any refusal: return, no write)                         |
        | valid                                                      v
        v                                                 vi_boundary(&vi):  ++half_line
  gc_si_host[port] = wire bytes   <-- the ONLY             field end? -> parity flip, vi_latch,
  (NONE: canonical zero store,                              half_line = 0, return 1
   motor level cleared, +1 gen if it                                  |
   was not STOP, change_tick = m->ticks)                              v
                                                          si_boundary (m->input only):
gc_read_pad_output(m,port,&out) ----reads----+             field ended -> latch SIPOLL:
  (const; gate order as read_video)          |              poll_en = EN, step = 2*max(X,7),
                                             |              poll_next = 15
                              gc_si: motor[], gen[], change_tick[] <---+  else if poll_en and
                                             ^                          half_line == poll_next:
                                             |                           for port 0..3 with EN bit:
   TSTART (SICOMCSR store) ---- samples host store, delivers motor        si_poll_port(.., at)
   at m->ticks (pre-retire)                                              reads gc_si_host + OUTBUF,
                                                                         writes INBUFH/L, RDST, motor,
                                                                         gen/change_tick = at
                                                                        poll_next += step
                                                          then video_latch (only on field end;
                                                          a poll never coincides with a field end)
```

### Recommended Project Structure
```
src/si.h              # + poll latch fields in gc_si, si_poll_latch(), si_poll_due(), si_motor_deliver(), hash extension
src/machine.c         # + hook after vi_boundary, gc_set_pad_port, gc_read_pad_output (+ private-seam signature updates)
src/test_si.h         # unchanged names (no new required private symbol)
include/gamecubicle/gamecubicle.h  # additive pad API, phrases kept
tools/si_reference.py # + GROUPS "pad_api.c", PollBeam, pad vectors/tags, partition seed, wrong-split spec
tests/pad_api_draft.c -> tests/pad_api.c  # git mv in the final task
CMakeLists.txt        # pad_api target (draft source first, no add_test), sanitizer lines; add_test in the final task
docs/homebrew-si-profile.md  # three enrolled headings + conflict rows
```

### Pattern 1: Poll hook inside the existing post-slice boundary processing (Q1)

**What:** keep the hook beside the existing call; no new loop, no new deadline.
**Evidence:** [VERIFIED: src/machine.c:717-724]
```c
        if (m->timed && m->ticks >= m->vi.next_tick) {
            ...
            const uint64_t at = m->vi.next_tick;
            const unsigned parity = m->vi.parity;
            if (vi_boundary(&m->vi) && m->video) video_latch(m, parity, at);
        }
```
Recommended shape (illustrative, planner to finalize):
```c
            const uint64_t at = m->vi.next_tick;
            const unsigned parity = m->vi.parity;
            const int field_ended = vi_boundary(&m->vi);
            if (m->input) si_boundary(&m->si, &m->si_host, &m->vi, field_ended, at);
            if (field_ended && m->video) video_latch(m, parity, at);
```
with, in `src/si.h`:
```c
/* in gc_si (all-zero = no poll armed, so si_reset stays *s = (gc_si){0}) */
uint8_t poll_en;       /* EN nibble latched at field start; 0 = nothing armed */
uint32_t poll_step;    /* 2 * max(X, 7), half-lines */
uint32_t poll_next;    /* half-line index (within the field) of the next poll */

static inline void si_poll_latch(gc_si *s) {          /* field start, beside vi_latch */
    const uint32_t x = (s->sipoll >> 16) & 0x3FFu;
    s->poll_en = (uint8_t)((s->sipoll >> 4) & 0xFu);
    s->poll_step = 2u * (x < 7u ? 7u : x);
    s->poll_next = 15u;
}
static inline void si_boundary(gc_si *s, const gc_si_host *h, const gc_vi *v, int field_ended, uint64_t at) {
    if (field_ended) { si_poll_latch(s); return; }
    if (!s->poll_en || v->half_line != s->poll_next) return;
    for (unsigned p = 0; p < GC_SI_PORTS; ++p)
        if ((s->poll_en >> (3u - p)) & 1u) (void)si_poll_port(s, h, p, at);   /* channel 0 = EN top bit */
    s->poll_next += s->poll_step;                                              /* a lock skip retries at the next instant */
}
```
**Why it works** (each a code fact):
- One boundary per call: [VERIFIED: src/vi.h:41-42] `_Static_assert((uint64_t)GC_TICKS_PER_RETIRED * GC_MAX_BUDGET < (uint64_t)GC_VI_SAMPLE_TICKS * GC_VI_HLW_MIN, "at most one VI half-line boundary can fall inside one advance call");` (3 x 4096 = 12,288 < 36 x 342 = 12,312). A poll is an event at a boundary, so at most one poll instant per call (up to four ports at that one instant). After the slice reaching a boundary the outer loop may start another slice in the same call, but the next boundary is at least 12,312 - 2 ticks away and cannot be reached.
- Slice cut guarantee: [VERIFIED: src/machine.c:697-701] `const uint64_t room = m->vi.next_tick - m->ticks; /* always at least 1 */` then `end = progress.retired + (uint32_t)((room + GC_TICKS_PER_RETIRED - 1u) / GC_TICKS_PER_RETIRED);`. The slice ends at the first instruction whose end tick reaches `next_tick`, so every instruction that starts before tick T executes before the boundary at T is processed, and no instruction starting at or after T runs before it.
- Alignment: `vi.ticks_per_half_line = 36 x hlw` is always a multiple of K = 3, so with a clock that starts at 0 and advances by 3, every boundary tick equals an instruction end tick exactly. [VERIFIED: src/vi.h:118 `v->ticks_per_half_line = GC_VI_SAMPLE_TICKS * v->hlw;`, 33 `#define GC_VI_SAMPLE_TICKS 36u`, 10 `#define GC_TICKS_PER_RETIRED 3u`] (Not true after the private `gc_test_time_set_ticks` rebase; keep that seam out of poll-timing evidence.)
- Latch point: `vi_latch` runs at reset and in `vi_boundary` on a field end only [VERIFIED: src/vi.h:204-211]. The SIPOLL latch therefore sits on the same `field_ended` path. A guest store to SIPOLL by any instruction that starts before the field-start tick T is seen by the latch; a store by an instruction starting at or after T is seen by the next field's latch.
- Zero-init safety: `half_line` is 0 right after a wrap, and a zeroed `poll_next` would equal it. Gate on `poll_en != 0` (or arm only through the latch) so a freshly reset struct can never poll. This is the single most likely implementation bug.
- Ordering versus `video_latch`: no tie exists. The field-end boundary sets `half_line = 0`; a poll needs `half_line == poll_next >= 15`. So a boundary either ends a field (latch both) or can poll, never both. The existing order (video latch reads RAM, poll writes SI registers only) is irrelevant to each other.
- The condition `half_line < field_len` always holds, so `poll_next >= field_len` simply never matches: this realises "polls at 15 + 2Xe k only while inside the field" and "a field of 15 half-lines or fewer polls nothing" (field_len <= 15 makes `half_line` reach at most 14) without an explicit length test. The latch must still reset `poll_next` to 15 every field. `poll_next + step` cannot overflow (`step` <= 2046, `field_len` <= 2047).

**Closed forms for the oracle (all project-defined, hardware-unverified).** Let field n start at tick `F_n` (F_0 = 0), `hlw_n` the latched width (`v` in [342, 511] else 429), `tph_n = 36 hlw_n`, `len_n` the latched field length (`3 eq + pre + 2 active + post` in [1, 2047] else 525; parity 0 uses VTO, parity 1 VTE), `F_{n+1} = F_n + len_n tph_n`. Let (X_n, EN_n) be SIPOLL as written by instructions starting before `F_n` (reset value 0). With `Xe = max(X_n, 7)`:

`P(n,k) = F_n + (15 + 2 Xe k) tph_n` for `k >= 0` while `15 + 2 Xe k <= len_n - 1` and `EN_n != 0`.

Worked values (derived by hand here from the formula; the oracle re-derives them):

| Scenario | tph | first poll offset | second poll (X=246, step 492 hl) | Field ticks |
|----------|-----|-------------------|----------------------------------|-------------|
| nominal, HLW 429, len 525 | 15,444 | 15 x 15,444 = 231,660 ticks (77,220 retired) | 507 x 15,444 = 7,830,108 (2,610,036 retired); a third at 999 half-lines never fits | 8,108,100 (2,702,700 retired) |
| HLW 342, len 525 | 12,312 | 15 x 12,312 = 184,680 (61,560 retired) | 507 x 12,312 = 6,242,184 | 6,463,800 |

The first field of a machine never polls (SIPOLL resets to 0, EN = 0). A guest that stores `0x00F602F0` (X 246, Y 2, EN 0xF, as the draft guest does) during field 0 sees its first poll in field 1 at `8,108,100 + 231,660 = 8,339,760` and the second at `8,108,100 + 7,830,108 = 15,938,208`. With HLW 342 written during field 0 (effective at the field 1 latch) they are `8,108,100 + 184,680 = 8,292,780` and `8,108,100 + 6,242,184 = 14,350,284`; field 2 then starts at `14,571,900`.

**X below 7: decision.** Clamp to 7 (14 half-lines). Reasons: the layout source states a minimum of 7 lines between polls, and 7 lines is also the modelled transfer duration behind the 15-half-line first-poll offset, so a clamped cadence never beats the transfer; EN stays the single enable bit (`EN=0` is the documented way to stop polling, and `sipoll_reset` already makes the reset value harmless); a guest that writes a small X with EN set still gets polls (the "disable" alternative silently kills input). Label: spec-derived, hardware-unverified. [CITED: v0.6-HARDWARE-SEQUENCING.md section 5 "SIPOLL [SRC YAGCD]: X bits 25:16 (lines between polls, minimum 7)"]

**Edge cases the oracle and tests must cover:**

| Case | Rule | Evidence class |
|------|------|----------------|
| Reprogrammed HLW 342 | latched at field start; tph for that whole field; first poll 184,680 after field start | rule + closed form |
| HLW out of [342, 511] | latches nominal 429 (schedule uses 429) | [VERIFIED: src/vi.h:117 `v->hlw = (hlw >= GC_VI_HLW_MIN && hlw <= GC_VI_HLW_MAX) ? hlw : GC_VI_HLW_NOMINAL;`] |
| Short field len 16 | one poll at half-line 15; len <= 15 none | rule |
| X = 0, 1, 6 | identical schedule to X = 7; X = 8 differs (step 16 vs 14) | clamp rule |
| X = 1023 | step 2046; at most the first poll in any field | rule |
| SIPOLL write mid-field | reads back immediately [VERIFIED: src/si.h:268 `case GC_SI_SIPOLL: s->sipoll = value & row->mask; break;`]; schedule changes at next field start only | latch rule |
| EN toggle | per-port EN bit as latched; port p enabled iff bit `3-p` of the 4-bit EN nibble (channel 0 is bit 7 of SIPOLL) [CITED: tools/si_reference.py T2 row `sipoll_channel0`, "channel 0 uses the top bit of EN and of VBCPY"]; a port with EN clear is untouched (INBUF, SISR, motor) | project rule (Dolphin polls all four regardless of EN, see Q6) |
| EN set, port NONE | poll sets NOREP/ERRSTAT/ERRLATCH (Phase 16 behavior), no RDST | existing |
| Poll during INBUF lock | skipped (counter `GC_SI_EV_LOCKS`), `poll_next` still advances; retry is the next instant | Phase 16 resolution |
| Reset / successful load mid-field | `vi_reset` (tick 0, half_line 0) + `si_reset` zero the latch; no poll in the new first field | [VERIFIED: src/machine.c:322-323] |
| Failed load | `prepare_homebrew` fails before any mutation; nothing changes | [VERIFIED: src/machine.c:442-450] |

### Pattern 2: gate order copied from `gc_read_video` (Q3)

[VERIFIED: src/machine.c:758-764]
```c
static gc_status video_gate(const gc_machine *m, const gc_video_info *info) {
    if (!m || !info) return GC_INVALID_ARGUMENT;
    gc_status status=gc_require_capabilities(m,GC_CAP_VIDEO);
    if (status!=GC_OK) return status;
    if (info->struct_size!=sizeof(gc_video_info)) return GC_INVALID_ARGUMENT;
    return m->video_valid ? GC_OK : GC_NO_FRAME;
}
```
For `gc_set_pad_port(gc_machine *m, uint32_t port, const gc_pad_port *p)`: NULL machine or `p` -> `GC_INVALID_ARGUMENT`; `gc_require_capabilities(m, GC_CAP_INPUT)` (`GC_CAP_INPUT` is `UINT32_C(16)`, [VERIFIED: include/gamecubicle/gamecubicle.h:54]) -> `GC_UNSUPPORTED_CAPABILITY` before `p->struct_size` is read; `p->struct_size != sizeof(gc_pad_port)` -> invalid; `port >= GC_PAD_PORTS`; `p->flags != 0`; `p->reserved != 0`; `p->device > GC_PAD_STANDARD`; `p->buttons & ~GC_PAD_BUTTON_MASK`; then one commit with no partial update. For `gc_read_pad_output(const gc_machine *m, uint32_t port, gc_pad_output *out)`: NULL, capability, exact `out->struct_size`, port; then write the whole struct including `reserved = 0`.

### Anti-Patterns to Avoid
- **Second deadline or event queue for polls** (rejected by synthesis and review).
- **Reading SIPOLL at poll time** (would make mid-field writes take effect immediately; breaks the latch rule).
- **Snapshotting the host store at call start** (the sampling rule forbids it; the poll copies the live store at the boundary).
- **Enum-typed struct fields** (`gc_pad_device device;` has an implementation-defined size; use `uint32_t device`).
- **Putting the host store inside `gc_si`** (it would be zeroed by `si_reset`; keep `gc_si_host` separate).
- **Per-call `gc_test_si_state_hash` at budget 1 across several fields** (about 190 ns per call).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Command decoding / response bytes / lock / RDST | New poll delivery | `si_poll_port` + `si_command` (Phase 16) with one added `uint64_t now` argument | CONTEXT: reuse, do not re-implement |
| Seeded partition | new RNG | xorshift32 shifts 13/17/5 as in the oracle `Rng` and the C fuzz | [VERIFIED: tools/si_reference.py:792-804] |
| Exit-42 control plumbing | new harness | `wrong_result()` / `main()` shape of `tests/si_transfer_api.c` | same JSON report contract the gate validates |
| Refusal matrix | ad-hoc checks | the `video_arg_order` poisoned-argument matrix style (`tests/video_api.c:378`) | one proven pattern |
| Beam arithmetic in the oracle | importing `time_reference.py` | a small `PollBeam` copied and re-derived inside `si_reference.py` | the import allow-list excludes it [VERIFIED: tools/si_reference.py:44-45]; independence and "prefer copy over dependency" |
| Hash coverage | new private seam | extend `si_hash` (field-by-field FNV, fixed order) | stage 17 enrolls an empty private list |

**Key insight:** the risk is not code volume but silent state that no test hashes. Every new field must be in `si_hash`, reset by `si_reset`, and exercised by a case.

## Runtime State Inventory

Not a rename/migration phase; omitted by rule. (All new state lives in the calloc'd `gc_machine`; no stored data, services, OS registrations, env vars or build artifacts carry old names.)

## Common Pitfalls

### Pitfall 1: zeroed latch fires at a field start
**What goes wrong:** `poll_next == 0` equals `half_line == 0` right after a wrap or reset; a poll fires at field start (tick F_n) instead of +15.
**How to avoid:** gate on `poll_en != 0`, test the equality only on non-field-end boundaries, and assert in the nominal case that the first poll tick is exactly 231,660 and that field 0 has no poll.
**Warning signs:** events counters change in the first field; hash differs between a reset machine and a fresh one.

### Pitfall 2: `si_hash` not extended, refusal proofs vacuous for the new fields
**How to avoid:** append `gen[4]` (4 bytes each), `change_tick[4]` (8 bytes each), `poll_en`, `poll_step`, `poll_next` to `si_hash` after the existing fields. [VERIFIED: tests pin no hash literal; they only compare equality, e.g. tests/si_api.c:200 `CHECK(gc_test_si_state_hash(m) == pad_only.hash);`] so changing the hash value is safe. Add a control: a setter that bumps `gen` without touching anything else changes the hash.

### Pitfall 3: tick used for `change_tick`
Poll: use the boundary's own tick `at` (as `vi_boundary` does, "never the up-to-two-ticks-later clock", [VERIFIED: src/vi.h:190-191]). TSTART: use `m->ticks` as the storing instruction observes it (before the post-retire add, the same rule as the time-base read [VERIFIED: src/machine.c:567 `const uint64_t timebase=m->ticks / GC_TICKS_PER_TIMEBASE;`]). Host NONE set: `m->ticks` at the call. Pass `now` into `si_write32` -> `si_transfer` and `si_poll_port`; the private seam `gc_test_si_poll` passes `m->ticks`.

### Pitfall 4: gate regexes in `tools/check.py` (frozen)
- Reference mutation control flips the first `0x...` literal followed by `/* ref:` and requires `SI_REF_MISMATCH` first; it fails with "could not build a mutation" if the file has no hex tag. [VERIFIED: tools/check.py:422-431] Put at least one `UINT32_C(0x...) /* ref:id */` tag early in `tests/pad_api.c`, and also at least one vector row so `vectors >= 1`.
- Never write the sequence `/* ref:` in prose comments; the "dropped tag" control rewrites the first occurrence.
- `--check tests/pad_api.c` takes the group from the file name: `pad_api.c` must be in `GROUPS`. For the draft use `--check tests/pad_api_draft.c --as pad_api.c`.
- Exit-42 regex: stderr, stripped, must fullmatch `EXPECTED_PAD_WRONG_RESULT( [a-z_]+=[0-9A-Za-z_]+)+` (same for `PAD_WRONG_SPLIT`); stdout empty. [VERIFIED: tools/check.py:383-384 `ok = re.fullmatch("EXPECTED_" + entry["text"] + r"( [a-z_]+=[0-9A-Za-z_]+)+", line) is not None`] Lower-case keys, hex values are fine.
- The report must be `{"ndebug":true,"cases":[{"name","checks>=1","status":"passed"}...]}` with exactly the 13 names; ndebug true needs a Release build.
- `add_test(NAME pad_api ...)` before the marker exists fails "CTest required inventory mismatch"; the marker without `add_test` fails too. Same commit. [VERIFIED: tools/check.py:1885-1886]

### Pitfall 5: docs and conflict ids out of sync
`si_reference_stage` runs `--check-doc docs/homebrew-si-profile.md` in every lane [VERIFIED: tools/check.py:444-450]; a new conflict id in `CONFLICTS` with no whole-word mention in the doc turns every lane red. Add the oracle rows and the doc table rows in the same plan and commit (17-01). Docs heading checks are only active once stage 17 has landed, so extra headings earlier are harmless.

### Pitfall 6: public header leak
`validate_private_build` fails if `\bgc_test_\w+\b` appears anywhere in the header [VERIFIED: tools/check.py:1812]. Describe the hash seam only in test files.

### Pitfall 7: Phase 16 evidence regression through the new hook
SIPOLL latches only at field start and resets to 0, so no SI-profile test shorter than one field (2,702,700 retired) can see a poll. The existing SI tests run far fewer instructions; nothing in `si_api`, `si_transfer_api`, `allocation_api` runs an SI machine across a field end. Keep `gc_test_si_poll` delivering immediately (it is the manual poll instant of the Phase 16 vectors).

### Pitfall 8: plan verify commands (Phase 15/16 lessons)
Run under bash; use `100% tests passed.*out of N`; copy receipt minima without rounding up; make verify commands independent of cwd (`cd "$(git rev-parse --show-toplevel)"`); confirm a known difference makes a negated check fail; a build error is never a detection.

## Code Examples

### Poll delivery with a tick and the motor change record (Q2)

What changes in the Phase 16 function (current text [VERIFIED: src/si.h:302-327]):
```c
static inline int si_poll_port(gc_si *s, const gc_si_host *host, unsigned port) {
    if (port >= GC_SI_PORTS) return GC_SI_REFUSED;
    if (s->lock[port]) { ++s->events[GC_SI_EV_LOCKS]; return GC_SI_SKIPPED; }
    ...
    } else {
        ...
        s->motor[port] = reply.motor;
        ++s->events[GC_SI_EV_RDST];
    }
```
Phase 17 delta:
1. signature `si_poll_port(gc_si *s, const gc_si_host *host, unsigned port, uint64_t now)`; `gc_test_si_poll` passes `m->ticks`.
2. replace the two unconditional motor writes (`s->motor[port] = reply.motor;` here and `if (reply.motor_set) s->motor[ch] = reply.motor;` in `si_transfer`, src/si.h:217) by one helper:
```c
static inline void si_motor_deliver(gc_si *s, unsigned ch, uint8_t level, uint64_t now) {
    if (s->motor[ch] != level) { s->motor[ch] = level; ++s->generation[ch]; s->change_tick[ch] = now; }
}
```
   Same-level deliveries bump nothing. Refused words, NOREP, EN-disabled ports, lock skips and other commands never reach it, which is exactly "updates only when a poll or transfer carrying command 0x40 on an attached port delivers the motor field". Level 3 normalizes to STOP through the existing `si_motor_level` [VERIFIED: src/si.h:149 `static inline uint8_t si_motor_level(uint8_t byte) { return byte == 1u ? 1u : byte == 2u ? 2u : 0u; }`].
3. `gc_set_pad_port` NONE transition (device was STANDARD, new device NONE): clear the store to canonical zeros, and if `motor[port] != 0` call `si_motor_deliver(.., 0, m->ticks)`.
4. `si_write32`/`si_transfer` gain a `uint64_t now` parameter; `si_region_w32` passes `m->ticks`.

Unchanged by design: the poll never touches SIBUF; a poll writes INBUF at the boundary and nothing writes INBUF lazily.

Sampling-rule mechanics (Q2): the host store lives in `gc_si_host` and is read in exactly two places, `si_command` (called by TSTART and by the poll). No snapshot, no cache. A set made when `m->ticks == T` is therefore seen by every poll whose boundary tick is greater than T, because the call that ended at T has already run the boundary at T (the post-slice processing is inside the call). [VERIFIED: the post-slice block at src/machine.c:717 runs before the call returns]

### Public API freeze (Q3)

Header text to add (additive; names from CONTEXT, layout from the adopter draft [CITED: .planning/research/v0.6-ADOPTER-API.md section 3], sizes computed here):
```c
#define GC_PAD_PORTS 4u
typedef enum gc_pad_device { GC_PAD_NONE = 0, GC_PAD_STANDARD = 1 } gc_pad_device;
typedef enum gc_pad_motor { GC_PAD_MOTOR_STOP = 0, GC_PAD_MOTOR_RUMBLE = 1, GC_PAD_MOTOR_BRAKE = 2 } gc_pad_motor;
/* button macros, project words, values equal oracle T8 wire masks */
#define GC_PAD_LEFT UINT32_C(0x0001)  /* RIGHT 0x0002, DOWN 0x0004, UP 0x0008, Z 0x0010 */
#define GC_PAD_R_CLICK UINT32_C(0x0020) /* digital end-of-travel bit, independent of the analog byte */
#define GC_PAD_L_CLICK UINT32_C(0x0040)
#define GC_PAD_A UINT32_C(0x0100)     /* B 0x0200, X 0x0400, Y 0x0800, START 0x1000 */
#define GC_PAD_BUTTON_MASK UINT32_C(0x1F7F) /* every other bit is reserved and refused */
typedef struct gc_pad_port {   /* 24 bytes */
    uint32_t struct_size, flags, device, buttons;   /* offsets 0, 4, 8, 12 */
    int8_t stick_x, stick_y, c_x, c_y;              /* 16..19: offset from neutral, wire = value + 128 */
    uint8_t trigger_l, trigger_r;                   /* 20, 21: analog 0..255 */
    uint16_t reserved;                              /* 22 */
} gc_pad_port;
typedef struct gc_pad_output { /* 24 bytes */
    uint32_t struct_size, motor, generation, reserved;  /* 0, 4, 8, 12 */
    uint64_t change_tick;                               /* 16 */
} gc_pad_output;
```
- Button values verified against the oracle map: [VERIFIED: tools/si_reference.py:206-217] `R("btn_a", ... mask=0x0100)`, `btn_b 0x0200`, `btn_x 0x0400`, `btn_y 0x0800`, `btn_start 0x1000`, `btn_left 0x0001`, `btn_right 0x0002`, `btn_down 0x0004`, `btn_up 0x0008`, `btn_z 0x0010`, `btn_r 0x0020`, `btn_l 0x0040`, `byte1_bit7_forced1 mask=0x0080`, `n_bit_forced0 mask=0x2000`, `host_button_mask mask=0x1F7F`. Note L is 0x0040 and R is 0x0020 (easy to swap).
- Static asserts in `machine.c` (as for `gc_video_info`, src/machine.c:69-70): `sizeof(gc_pad_port) == 24`, `offsetof(gc_pad_port, stick_x) == 16`, `trigger_l == 20`, `reserved == 22`; `sizeof(gc_pad_output) == 24`, `offsetof(gc_pad_output, change_tick) == 16`. Statuses: [VERIFIED: include/gamecubicle/gamecubicle.h:19-24] `GC_OK, GC_INVALID_ARGUMENT, GC_OUT_OF_MEMORY, GC_UNSUPPORTED_CAPABILITY, GC_MALFORMED_CONTENT, GC_UNSUPPORTED_CONTENT, GC_BUFFER_TOO_SMALL, GC_NO_FRAME`; no new value.
- Conversion: wire `= (uint8_t)((int)v + 128)` (no UB; int8 promoted to int). The host store keeps wire bytes in `gc_si_host.axes[port][0..5]` = `{sx, sy, cx, cy, tl, tr}`, which is the existing order [VERIFIED: src/si.h:50-53]. Public set and the private seam `gc_test_si_set_pad` should share one internal setter so the Phase 16 evidence stays on the same code path.
- NONE canonicalization (recommended, reversible, `[ASSUMED]`): a NONE set stores zero buttons/axes so "NONE" is one state and same-value NONE sets are no-ops.
- Header comment must keep the two enrolled phrases on one line each (already present at header lines 122-123: `reachable with aligned 32-bit accesses only; it is spec-derived, hardware-unverified,` and `and has no SI interrupt delivery.`) and must update that paragraph so it no longer implies there is no input path; do not name any `gc_test_*` symbol.

Lifecycle table (Q3):

| Operation | Pads (`gc_si_host`) | Guest SI state incl. poll latch, generation, change tick, motor | VI beam | Allocation |
|-----------|--------------------|------------------------------------------------------|---------|-----------|
| create | all NONE (calloc zero; `gc_create_homebrew_ex` -> `create_homebrew` -> `gc_reset`) | zero | tick 0 | 4 attempts on SI profile [VERIFIED: tests/si_api.c:243 `CHECK(gc_test_alloc_attempts() == 4u); /* the same four attempts as homebrew-vi-1 */`] |
| gc_reset | kept | `si_reset` whole-struct zero | `vi_reset` | none |
| gc_load_homebrew success | kept | reset | reset | +1 payload attempt as in every homebrew profile (not new) |
| any refusal / failed load | unchanged | unchanged | unchanged | none (failed load frees what it allocated) |
| gc_set_pad_port | written | NONE transition only: motor cleared, generation +1 if it was not STOP | — | none |
| fault / completion (sticky terminal) | set/read still work | last motor level kept; no ticks advance so no polls | — | none |

Replays must start from create (pads persist across reset by design). `gc_load` on this profile is synthetic-only and returns `GC_UNSUPPORTED_CONTENT` unchanged [VERIFIED: src/machine.c:389 `if (m->profile!=GC_PROFILE_SYNTHETIC) return GC_UNSUPPORTED_CONTENT;`], a useful failed-operation row.

### Oracle additions (Q4)

New in `tools/si_reference.py` (stdlib only, no new import outside the allow-list; `struct`, `fractions` already allowed):
1. `GROUPS = ("si_api.c", "si_transfer_api.c", "pad_api.c")`; `Derived` creates dicts per group automatically; `self_test()` loops `GROUPS` for the synthetic baseline, so the new group is covered by the existing negative controls.
2. `PollBeam`: copy and rewrite from the described rules, not by importing `time_reference.py` (the import gate forbids it): `sync(tick)` yields poll events `(tick, port, outcome)`; latches HLW/field_len/SIPOLL at field start; parity alternation VTO/VTE; reset values `HTR0 low 0x01AD`, VTR `0x0F06`, VTO `0x0003/0x0018`, VTE `0x0002/0x0019` [VERIFIED: src/vi.h:59-67 rows]. Keep it event-driven (closed-form per field, no per-instruction stepping): the gate runs `--self-test` and one `--check` per landed file, each re-deriving everything (current cost 0.12 s and 0.07 s, measured this session).
3. A `Model` extension (or a `TimedModel` subclass) with `host_set(tick, port, store)` (events sorted by tick; apply polls with `P <= tick` first, then the set), `run_to(tick)`, per-port `outputs` (motor, generation, change_tick), and `read_at_index(i)` semantics "an instruction i that starts at tick 3 i observes events with tick <= 3 i". Reuse the existing `poll` method body for delivery so the Phase 16 rules stay single-sourced inside the oracle.
4. Vector kinds. `build_vector` today supports straight-line 32-bit `w`/`r` accesses. Add `("h", off, value)` (sth to the VI block, needed to program HTR0/VTR/VTE), `("d", n)` (a counted delay `lis/ori; mtctr; bdnz`, retired = 3 + n, all one-tick-class instructions) and keep ending in `B_SELF`. A guest that waits is the only way to put a store or load at a chosen tick without the host driver; most scheduling cases are host-driven (exact budgets) so only a few vectors are needed: `arm_nominal` (store `0x00F602F0`, spin), `arm_x7`, `arm_reprog` (HTR0 low = 342 via sth, SIPOLL store), `arm_short` (VTR/VTE stores, SIPOLL), `read_inbuf_pair` (INBUFH, INBUFL into the trace), and one polling guest `poll_record` (loop reading SISR, on RDST read the pair and store TBL) whose detection index is a closed form in the style of `tests/time_mmio_api.c:1793-1805` (detection by index arithmetic).
5. Tag vocabulary for `pad_api.c` (exactly one C literal per id; names lower-case `[a-z0-9_]+`):
   - API constants: `pad_ports`, `pad_port_size` (24), `pad_output_size` (24), field offsets, button masks (12 buttons + `pad_button_mask`), `pad_stick_bias` (128), `pad_motor_stop/run/brake`, wire conversion samples (value -128 -> 0x00, -1 -> 0x7F, 0 -> 0x80, 127 -> 0xFF).
   - Schedule constants: `poll_first_halflines` (15), `poll_x_min` (7), `poll_tph_nominal` (15444), `poll_tph_hlw342` (12312), `poll_first_ticks_nominal` (231660), `poll_first_ticks_hlw342` (184680), field ticks, absolute poll ticks per scenario (e.g. `nom_p1_tick`, `nom_p2_tick`, `rep_p1_tick`, `rep_p2_tick`), retired-instruction equivalents, short-field poll count, x-clamp equivalence counts.
   - Result words: expected INBUFH/INBUFL words of the four distinct pads (computed from API-level values via wire = value + 128 and the existing mode-3 packing), values seen under each set schedule (before/at/after the set tick), motor/generation/change-tick triples per scenario.
   - Partition and control: `pad_split_seed`, `pad_partition_digest` (FNV-1a-64 of the first N budgets drawn), `pad_partition_calls` per scenario, `wrong_split_expected_*` (right result) and `wrong_split_shifted_*` (what the one-call-late set produces), event-counter totals.
   - Row shape: `{ "name", { word, ... } }` exactly as the existing ROW regex. [VERIFIED: tools/si_reference.py:965 `ROW = re.compile(r'\{\s*"(?P<name>[a-z0-9_]+)"\s*,\s*\{(?P<words>[^{}]*)\}')`]
6. `known_answers`: add independent hand-computed facts, e.g. `15 * 15444 == 231660`, `15 * 12312 == 184680`, `8108100 + 231660 == 8339760`, `0x00F602F0` decodes X 246 / Y 2 / EN 0xF, `507 * 15444 == 7830108`, clamp equivalence, `-128 + 128 == 0`.
7. Conflict log additions, each also written in the doc table in the same commit: `poll_first_offset` (D code: 15 half-lines after the field boundary; A states only a minimum of 7 lines; project: +15 of latched width), `poll_x_unit` (A: lines; D: `2 * X` half-lines; project: 2X half-lines, clamp to 7), `poll_en_gate` (D polls every channel regardless of EN; project honors the latched per-port EN), `motor_delivery_event` (D applies motor via the SISR WR path; A and B describe OUTBUF write then SISR WR; project: OUTBUF is read at the poll or TSTART, SISR WR stays a no-op), `poll_latch_point` (project: field start).

**Model-first ordering, made verifiable.** Plan 17-01 touches only `tools/si_reference.py` and `docs/homebrew-si-profile.md`. Its SUMMARY records `model_commit` (last commit of the plan). Every later plan's verify block runs (bash):
```bash
cd "$(git rev-parse --show-toplevel)"
BASE=ceb7dde; MODEL=<model_commit from 17-01 SUMMARY>
# 1. plan 17-01 changed nothing under src include tests CMake
test -z "$(git diff --name-only $BASE $MODEL -- src include tests CMakeLists.txt tools/check.py)"
# 2. the first commit after BASE that touches src or include descends from the model commit
FIRST=$(git log --reverse --format=%H $BASE..HEAD -- src include | head -n1)
git merge-base --is-ancestor "$MODEL" "$FIRST"
# 3. the model is frozen after 17-01 unless an amendment is recorded in a SUMMARY
git diff --quiet $MODEL HEAD -- tools/si_reference.py
```
Step 3 may be relaxed only by a listed amendment (a model defect found later must be fixed in the model first, with the reason recorded). Guard mutation: a planted src edit committed before the model commit must make step 2 fail (record this once).

### Test design (Q5)

Case map (all thirteen enrolled names):

| Case | Asserts (all expected values are oracle tags) |
|------|-----------------------------------------------|
| `pad_set_contract` | struct sizes/offsets; macro values equal the oracle masks; int8 -> wire conversion at -128, -1, 0, 127; triggers independent of L/R click bits (click set with trigger 0; trigger 255 with click clear); NONE/STANDARD; four sets between calls change no guest time (`gc_read_guest_time` ticks equal); latest set wins; same-value set leaves the hash unchanged; set legal after a sticky fault and with no pending budget; a manual TSTART after a set returns the new bytes; INBUF unchanged until a poll |
| `pad_set_refusals` | poisoned-argument matrix on all four profiles: NULL machine, NULL struct, capability absent on synthetic/flat/vi with a garbage `struct_size` (status `GC_UNSUPPORTED_CAPABILITY`, proving the order), struct_size 0/23/25/large, port 4 and 0xFFFFFFFF, flags 1, reserved 1, device 2 and 0xFFFFFFFF, buttons 0x0080/0x2000/0x4000/0x8000/0x10000, each leaving `gc_test_si_state_hash`, ticks, registers and RAM window unchanged; the same call with the one bad field made good succeeds |
| `pad_port_isolation` | four distinct stores, one poll instant for all four ports: each INBUF pair equals its own oracle word; changing one port changes only that port's words and motor; port stride (poll port N reads store N) |
| `pad_output_motor` | motor 0/1/2/3 words through poll and through TSTART: level, generation (+1 per change, none for same level, 3 -> STOP), change tick (poll: boundary tick; TSTART: pre-retire tick); other command words (0x00, 0x41, refused 0x40 with mode != 3), EN cleared, locked port and NONE port leave the record; NONE set clears (+1 only when level was not STOP, tick = set time); sticky fault keeps the last level; reset zeroes level, generation and tick; `reserved` written 0 |
| `pad_output_refusals` | `gc_read_pad_output` matrix with poisoned `out`: NULL, capability, struct_size, port; `out` bytes unchanged; hash/ticks unchanged; reads are idempotent, legal before any poll (all zero) and after a fault |
| `pad_lifecycle` | create all NONE (poll finds NOREP on an EN port); reset and successful `gc_load_homebrew` keep pads, clear INBUF/SISR/lock/motor/generation/tick/latch (hash equals a fresh machine with the same pads); reset mid-field drops a pending poll and restarts the schedule from the new field 0; failed loads (NULL, malformed, oversize, wrong format, `gc_load` on this profile) leave hash, pads, outputs and the running program unchanged; two machines share nothing |
| `pad_alloc_counts` | create attempts 4 and outstanding as Phase 16; set/read/advance/reset/refusals leave attempts and outstanding unchanged; failure injection at 1..4 leaves no machine and outstanding 0 |
| `poll_schedule_nominal` | no poll in field 0; exact-instant probes: run to `P/3 - 1` retired (no poll), then to `P/3` (poll processed) for the first and second poll of fields 1 and 2; `poll_next` step X = 246 (two per field) and X = 7 (every 14 half-lines); guest-visible detection by `poll_record`; mid-field SIPOLL write read back at once, effective next field; EN per port |
| `poll_schedule_reprogrammed` | HLW 342 from field 1: first poll 184,680 after the field start and step 12,312 x 2X; HLW written mid-field takes effect at the next field start; out-of-range HLW (e.g. 341) latches 429 |
| `poll_short_field_clamp` | field length 15 -> zero polls, 16 -> exactly one at half-line 15; X = 0, 1, 6, 7 identical, 8 differs; X = 1023 single poll; EN = 0 none |
| `poll_sampling_rule` | set at tick P - 3 is seen by poll P; set at tick P (call ended at P) is not, and is seen by the next poll; a TSTART samples the store at the store instruction; INBUF never changes between polls whatever the host sets; poll during the INBUFH lock is skipped (counter) and retried at the next instant with the then-current store; results are written at the poll tick (reading INBUF twice later gives the poll-time snapshot) |
| `poll_split_invariance` | below |
| `poll_wrong_split` | the shifted run equals the oracle's `wrong_split_shifted_*` literal and differs from the right-split literal; `--wrong-split` compares the shifted run to the right literal and exits 42 with `EXPECTED_PAD_WRONG_SPLIT observed=0x... expected=0x...` |

**Split-invariance design.** Scenarios: (a) nominal timing with two polls per field over three fields; (b) reprogrammed HLW 342 plus a short field (field 1 reprogrammed, field 2 short). Each scenario has a literal set schedule keyed by tick, with sets on both sides of a poll tick, exactly at a poll tick and one instruction before it. Partitions: all-1, all-17, all-4096 and a seeded randomized partition (xorshift32 draws, budget `1 + d % 4096`), each driven by `budget = min(draw, next_cut - retired)` where the cuts are the set instruction indices (the `run_frame` trick of `tests/time_mmio_api.c:1771-1785`), so every partition contains the set ticks. Compared per partition: registers, ticks, trace RAM, `gc_read_pad_output` for four ports, `gc_test_si_events`, and `gc_test_si_state_hash` at the end and at the set/poll checkpoints. Cost, measured this session on this host with a `b .` guest through the built libraries:

| Run | Normal | Sanitizer |
|-----|--------|-----------|
| budget 1, one nominal field (2,702,700 calls), no per-call observation | 0.013 s | 0.038 s |
| budget 17, one field (158,982 calls) | 0.005 s | n/a |
| per-call `gc_test_si_state_hash` at budget 1, one field | 0.515 s | 0.580 s |
| per-call `gc_test_si_events` at budget 1, one field | 0.013 s | 0.047 s |

So: budget 1 can run the full multi-field scenarios, observing with `gc_test_si_events` (a poll instant shows as a counter change on the call that crossed it) and `gc_read_pad_output`; hash per call only for budgets >= 17 or inside +-64-call windows around set and poll ticks, plus once at the end. Estimated test total: about 1-2 s normal and 3-5 s sanitizer, comfortably under the 10 s TIMEOUT floor rule (`max(10 s, 4 x measured sanitizer runtime)`, [CITED: CMakeLists.txt comments at si_api and si_transfer_api]) and shorter than `time_mmio_api` (5.5 s sanitizer, measured this session), so it should not extend the `-j4` critical path. The reference baseline minima are 18.48 s normal and 21.70 s sanitizer with a +8 s milestone bound checked in Phase 18. [VERIFIED: 16-BASELINE.md frontmatter `normal_min_total_seconds: 18.4832`, `sanitizer_min_total_seconds: 21.6954`; `time ./build-sanitizers/time_mmio_api` = 5.540 s total this session] Re-measure at the plan that adds the full split case and record it; Phase 18 owns the milestone bound check.

**Wrong-split control.** The right schedule cuts a call so the set is applied at tick P - 3 (the poll then sees it); the wrong schedule lets the call run through P and applies the set afterwards (one call late, tick >= P), so the poll samples the old store. Oracle derives both results. Two enforcement points: the in-process case asserts the wrong run equals the shifted literal and differs from the right literal (so a harness that always passes cannot hide), and the flag path prints the marker and exits 42.

### State of the art / sources (Q6)

| Open source check | Status after this research | Disposition for the plan |
|-------------------|----------------------------|--------------------------|
| RDST clear point | Phase 16 froze "either INBUF word read clears RDST". Dolphin `SI.cpp` (fetched this session) clears RDST on a read of either the high or the low register and implements no lock [CITED: raw.githubusercontent.com Dolphin master SI.cpp, fetched 2026-12-01]; libogc reads H then L inside an interrupts-off region [CITED: v0.6-SI-PROTOCOL-ORACLE.md section 2]. | Record as resolved-by-project-rule, labeled spec-derived, hardware-unverified. Nothing more to fetch. |
| INBUF lock against a second code source | The lock is single-document (YAGCD). The second code source (Dolphin) has no lock; libogc does not need one. | Record "unresolved, project-defined" (the existing `inbuf_lock` conflict row); poll during lock = skip, retry next instant. No third source expected to settle it. |
| First-poll offset and X units | Dolphin `VideoInterface.cpp` (fetched this session): `NUM_HALF_LINES_FOR_SI_POLL` is `(7 * 2) + 1` = 15 half-lines, the next-poll half-line is reset to the current half-line count plus 15 at each field boundary, then advances by `2 * GetPollXLines()`; YAGCD states lines and a minimum of 7. The 15 is the only code source and Dolphin is GPL (facts only). | Adopt: first poll +15 half-lines of latched width, step 2X half-lines, X clamp 7. Log `poll_first_offset` and `poll_x_unit` as single-source, project-defined. Y stays stored-only (`poll_y_unit` already logged). |
| Motor-field delivery events | Dolphin `SI.cpp` (this session): the only path that pushes OUT data to the devices is the SISR write that sets WR (`SendCommand`), polling only reads inputs; the Dolphin poll code does not consult EN. A and B (via the v0.6 research) show OUTBUF then SISR = 0x80000000. The Phase 16 profile makes OUTBUF the command source of every poll and SISR bit 31 a no-op. | Log `motor_delivery_event` and `poll_en_gate` as differences from the only code source that implements them; project rule stays as locked in CONTEXT (poll or TSTART delivery of command 0x40; EN honored). Recalled-only, not verified this session: libogc `PAD_ControlMotor` writes OUTBUF then SISR bit 31 (lens-cited). |

Recalled or single-source facts are non-load-bearing for gate evidence: the oracle labels each "spec-derived, hardware-unverified" and the doc table repeats it.

**Deprecated/outdated:** the research-era plan of a second deadline scalar; the adopter lens' "first epoch at or after T" (wrong at equality, corrected to strictly after T by the adversarial review).

### Docs and header work (not gate-sensitive until the marker lands)

- Three `## ` headings in `docs/homebrew-si-profile.md`: "Poll schedule", "Host pad API and lifecycle", "Rumble output" (checked as exact level-2 heading text once stage 17 lands) [VERIFIED: tools/check.py:830 `actual = {line[3:].strip() for line in text.splitlines() if line.startswith("## ")}`; tools/check.py:193 `docs={SI_PROFILE_DOC: ("Poll schedule", "Host pad API and lifecycle", "Rumble output")}`].
- Fix stale wording: the "Scope and non-claims" paragraph that says there is no poll scheduling and no public pad API; the README/qualification statements about private-seam-only poll delivery (Phase 16 review WR-03). Keep all four SI phrases `spec-derived, hardware-unverified`, `rule-following, not hardware accuracy`, `no SI interrupt delivery`, `no libogc or retail compatibility claim` in the doc.

## State of the Art

| Old approach | Current approach | When changed | Impact |
|--------------|------------------|--------------|--------|
| Second SI deadline | Poll equality test inside the boundary processing | v0.6 adversarial review | Keeps the compiler-checked one-boundary invariant |
| "Advance-start latch" input | Immediate host store, poll samples live store | v0.6 synthesis | Replay keyed on ticks, not call splits |
| Private-seam-only poll delivery (Phase 16) | Boundary-scheduled polls + public set/read API (this phase) | Phase 17 | The README/doc claims change accordingly |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | X below 7 clamps to 7 (not disable) | Poll hook | Guests with tiny X poll more slowly than a "disable" reading; reversible, logged |
| A2 | Per-port EN honored, latched at field start, channel 0 = EN top bit | Edge table | If hardware polls all channels, guests with EN off see fewer polls; Dolphin differs; reversible |
| A3 | A NONE set stores canonical zeros | API freeze | Different hash states for NONE with stale axes; invisible to the guest |
| A4 | TSTART motor `change_tick` = pre-retire `m->ticks`; NONE set tick = `m->ticks` | Pitfall 3 | Off by one instruction class (3 ticks) in a host-visible field; test literal moves |
| A5 | `gc_pad_port`/`gc_pad_output` layouts and sizes (24 and 24) taken from the adopter draft | API freeze | One-way once released; verify in plan-check before freeze |
| A6 | All EN ports polled at one instant in port order 0..3 | Hook | Unobservable order; none |
| A7 | Hash-per-call cost 190 ns and budget-1 numbers hold for the final code | Test design | Test runtime estimate shifts; re-measure in 17-04 |
| A8 | No SI-profile test in Phase 16 runs across a field end | Pitfall 7 | A Phase 16 case could see a first poll; verify by running the full suite at 17-02 |
| A9 | Phase 17 needs no new private symbol (counters, hash and existing seams suffice) | Q3 | If one is added it stays outside the enrolled list and the normal archive; allowed by the subset check |

## Open Questions (RESOLVED)

Q1-Q3 are resolved in 17-CONTEXT.md "Planning-time resolutions" (no generation bump on unchanged level; change_tick 0 after reset; plan structure).

1. **Does a NONE set on a port whose motor is already STOP bump the generation?**
   - Known: CONTEXT says +1 on every level change.
   - Recommendation: no bump when the level does not change; `change_tick` unchanged.
2. **Should `gc_read_pad_output` after reset show `change_tick` 0 (never) or the reset tick?**
   - Recommendation: 0 (reset equals fresh create); document "0 if none".
3. **Does the model plan also own the doc prose for the three headings?**
   - Recommendation: 17-01 adds only conflict rows (required for `--check-doc`); 17-05 writes the headings after behavior freezes.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | oracle, gate | yes | 3.15.2 | none |
| CMake / CTest | build, tests | yes | 4.4.3 | none |
| C compiler | core, tests | yes | Apple clang 21.0.0 | none |
| bash | verify commands | yes | 5.2.37 | none (zsh is not acceptable) |
| `build`, `build-sanitizers` trees | quick runs | yes | existing, Release | rebuild |

No missing dependency.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | CTest-registered C executables with JSON case inventories; Python oracle with marker lines; canonical gate `tools/check.py` |
| Config file | `CMakeLists.txt`, `tools/check.py` (frozen), `.planning/config.json` (`workflow.test_command`) |
| Quick run command | `cmake --build build >/dev/null && ctest --test-dir build -R '^(si_api\|si_transfer_api\|pad_api\|allocation_api)$' -j4 --output-on-failure` (draft stage: run `build/pad_api` directly) and `python3 -I tools/si_reference.py --check tests/pad_api_draft.c --as pad_api.c` |
| Full suite command | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| POLL-01 | schedule closed form at nominal, HLW 342, short field, X clamp, EN, latch | integration + oracle | `build/pad_api` cases `poll_schedule_nominal`, `poll_schedule_reprogrammed`, `poll_short_field_clamp` | no, Wave 0 |
| POLL-02 | sampling rule, tick strictness, lock skip | integration | `poll_sampling_rule` | no, Wave 0 |
| POLL-03 | partition invariance + wrong-split | integration + control | `poll_split_invariance`, `poll_wrong_split`; `build/pad_api --wrong-split` exits 42 | no, Wave 0 |
| PAD-01 | set contract and refusals | unit/matrix | `pad_set_contract`, `pad_set_refusals`, `pad_port_isolation` | no, Wave 0 |
| PAD-02 | rumble output | integration | `pad_output_motor`, `pad_output_refusals` | no, Wave 0 |
| PAD-03 | lifecycle, allocation | integration | `pad_lifecycle`, `pad_alloc_counts` | no, Wave 0 |
| ORACLE-02 (ordering) | model before code | git order | the bash block under "Model-first ordering" | n/a |
| all | tagged literals and rows re-derived | cross-check | `python3 -I tools/si_reference.py --check tests/pad_api.c`; `--self-test` | no, Wave 0 |

### Sampling Rate
- **Per task commit:** targeted build + `build/pad_api` (draft) + `si_reference.py --self-test` and the draft `--check ... --as pad_api.c` (MISSING-only output expected until the last cases land).
- **Per wave merge:** one normal canonical lane (`si_stages_landed` must still equal `["16a","16b"]` until the final task).
- **Phase gate:** both canonical lanes green three times each plus one `GC_CTEST_SERIAL=1` run; receipts show `si_stages_landed ["16a","16b","17"]` and `si_inventories.pad_api == 13`; frozen-file checks; symbol check (normal archive has no `gc_test_` symbol; new public symbols `gc_set_pad_port`, `gc_read_pad_output` only).

### Wave 0 Gaps
- [ ] `tools/si_reference.py`: `pad_api.c` group, PollBeam, tags, rows, partition seed, wrong-split spec, controls (plan 17-01)
- [ ] `tests/pad_api_draft.c` and CMake `pad_api` target built from it without `add_test`, plus sanitizer compile and link lines (plan 17-02)
- [ ] no framework install needed

### Negative controls inside the phase (mutant-free close)
The SI planted-mutant campaign belongs to Phase 18's enrolled 18m stage. Phase 17 closes with: oracle self-test controls, `--wrong-result` and `--wrong-split` (exit 42, marker, empty stdout), in-test controls (hash changes when state changes, same-value set leaves hash, poison preserved), and the model-order git check. Hand-off to Phase 18 (do not run here): mutants `first_poll_14_or_16`, `step_X_not_2X`, `clamp_6`, `latch_at_poll_time`, `set_seen_at_equality`, `none_keeps_motor`, `reset_keeps_poll_latch`, `poll_ignores_lock`, `en_ignored`, `generation_bump_on_same_level`.

## Security Domain

### Applicable ASVS Categories (level 1; `security_enforcement` true, block on high)

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | no identity in a library core |
| V3 Session Management | no | none |
| V4 Access Control | no | caller serializes (documented) |
| V5 Input Validation | yes | exact `struct_size`, port bound before any index, flags/reserved/device/button masks, whole-call refusal with no partial write |
| V6 Cryptography | no | none (FNV hash is a test checksum only) |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Bad `struct_size`/port/reserved bits from the host | Tampering | gate order, validate then commit; poisoned matrix with state hash |
| Uninitialized caller struct read before capability check | Information disclosure | capability checked before `struct_size` (matrix row with garbage size) |
| Guest-controlled SIPOLL X/EN giving zero or huge interval | DoS | clamp to 7; `poll_next + step` bounded (<= 2046 + 2047); no divide |
| Stale poll state after reset/load | Tampering | latch inside `gc_si`, zeroed by `si_reset`; hash proves reset equals fresh |
| Padding bytes leak in output struct | Information disclosure | explicit-width fields, `_Static_assert` on layout, whole struct written with `reserved = 0` |
| Cross-machine shared state | Tampering | only `static const` tables and per-machine counters |
| Haptics left on after fault/pause | Availability (host side) | last level kept; documented "hosts stop haptics on any non-running status"; no callback from the core |
| Rapid rumble toggling by guest | DoS (host) | level + generation, no queue (host rate-limits) |
| Test seams in shipped archive | Elevation | seams only under `GC_TEST_ALLOCATIONS`; gate scans symbols and the header |

## Plan and wave recommendation

| Plan | Wave | Scope | Depends | Requirements | Files |
|------|------|-------|---------|--------------|-------|
| 17-01 | 1 | Oracle model: PollBeam, closed forms, results under literal set schedule, `pad_api.c` tags/rows, partition seed, wrong-split spec, new conflict rows with doc rows (same commit), self-test controls, source-check log. No `src/`, `include/`, `tests/`, CMake or check.py edits. Record `model_commit`. | Phase 16 | POLL-01..03 (model), PAD-01..02 (tag vocabulary) | `tools/si_reference.py`, `docs/homebrew-si-profile.md` |
| 17-02 | 2 | Poll hook: `gc_si` latch fields, `si_poll_latch`, `si_boundary`, `now` through `si_poll_port`/`si_transfer`/`si_write32`, `si_motor_deliver` with generation and tick, `si_hash` extension, hook in `gc_advance`; draft `tests/pad_api_draft.c` with `poll_schedule_nominal`, `poll_schedule_reprogrammed`, `poll_short_field_clamp`, `poll_sampling_rule` (host store through the private seam); CMake target without `add_test`, sanitizer lines | 17-01 | POLL-01, POLL-02 | `src/si.h`, `src/machine.c`, `tests/pad_api_draft.c`, `CMakeLists.txt` |
| 17-03 | 3 | Public API: header additions, `gc_set_pad_port`, `gc_read_pad_output`, shared internal setter, NONE transition, static asserts; cases `pad_set_contract`, `pad_set_refusals`, `pad_port_isolation`, `pad_output_motor`, `pad_output_refusals` | 17-02 | PAD-01, PAD-02 | `include/gamecubicle/gamecubicle.h`, `src/machine.c`, `tests/pad_api_draft.c` |
| 17-04 | 4 | Lifecycle and invariance: `pad_lifecycle`, `pad_alloc_counts`, `poll_split_invariance`, `poll_wrong_split`, `--wrong-result` and `--wrong-split`, cost measurement against baseline minima | 17-03 | PAD-03, POLL-03 | `tests/pad_api_draft.c` |
| 17-05 | 5 | Docs (three headings, conflicts, stale wording, header paragraph) then the final task: confirm all thirteen cases pass, `git mv tests/pad_api_draft.c tests/pad_api.c` and `add_test(NAME pad_api ...)` + TIMEOUT in one commit; canonical lanes x3 per lane + one serial; receipts; frozen-file and symbol checks; lessons | 17-04 | all | `docs/homebrew-si-profile.md`, `README.md`, `docs/qualification.md`, header text, `CMakeLists.txt`, `tests/pad_api.c` |

All waves are sequential: 17-02 to 17-04 all edit `src/machine.c`, `src/si.h` or the one draft test file, and 17-01 must precede any `src/` commit. The only parallel candidate (the doc prose in 17-05) depends on frozen behavior. Verify that the marker commit and the `add_test` commit are the same (`git log --no-renames --diff-filter=A -- tests/pad_api.c` equals `git log -S 'add_test(NAME pad_api COMMAND pad_api)' -- CMakeLists.txt`, the Phase 16 pattern).

Frozen-file check for every close (bash): `git diff --quiet a590cda HEAD -- tools/check.py && git diff --quiet ceb7dde HEAD -- fixtures/original-sum.json`, with a failing negative control (touch a copy and re-run).

## Sources

### Primary (HIGH confidence, read this session)
- `src/machine.c` (gc_advance 686-731, video_gate 758-764, reset 306-326, load 442-450), `src/vi.h` (latch, boundary, static assertions), `src/si.h`, `src/test_si.h`, `include/gamecubicle/gamecubicle.h`
- `tools/si_reference.py`, `tools/check.py` (stage table 121-226, validators 377-391, 1781-1813, inventory 1883-1917), `CMakeLists.txt`, `tests/si_api.c`, `tests/si_transfer_api.c`, `tests/video_api.c`, `tests/time_mmio_api.c`, `tools/time_reference.py`
- `.planning/phases/17-*/17-CONTEXT.md`, v0.6 research set (adopter, hardware, security, SI protocol, synthesis, adversarial), Phase 16 baseline, validation, verification, review and `LESSONS.md`
- Measurements run here: budget-1 and per-call-observation costs (scratch micro-benchmark linked to the repo's built archives), `si_reference.py` timings, `time_mmio_api` runtime

### Secondary (MEDIUM, fetched this session, facts only)
- Dolphin `Source/Core/Core/HW/VideoInterface.cpp` and `Source/Core/Core/HW/SI/SI.cpp` (raw master, fetched 2026-12-01): 15-half-line constant, `2 * X` step, no EN gate in the poll path, RDST cleared by either INBUF read, no lock, motor applied through the SISR WR path. GPL: read for facts only, nothing copied.

### Tertiary (LOW, recalled in earlier reports)
- libogc `PAD_ControlMotor` OUTBUF-then-SISR-bit-31 sequence, YAGCD text of SIPOLL (via the v0.6 lens reports); labeled recalled, non-load-bearing.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH, in-repo only
- Architecture and hook: HIGH, verified against code lines and the static assertion arithmetic
- Gate conformance (names, regexes, ordering): HIGH, read from `tools/check.py`
- Hardware rules: MEDIUM-LOW by design, all project-defined and labeled
- Cost estimates: MEDIUM, measured on one shared host; re-measure at 17-04

**Research date:** 2026-12-01
**Valid until:** until `tools/check.py` is re-admitted or the Phase 16 code changes (about 30 days)
