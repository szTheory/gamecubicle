---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "01"
subsystem: oracle
tags: [si, guest-model, oracle, blocker]
status: blocked
requires: []
provides: []
key-files:
  created: []
  modified: []
actuals:
  tokens: 0
  tasks: 0
  commits: 0
plan_head_before: 2ec61d0
plan_head_after: 2ec61d0
completed: null
---

# Phase 18 Plan 01: Guest model and literal tape oracle Summary

**Status: BLOCKED before Task 1. No code, oracle or fixture was written. No requirement is marked complete.**

## Blocker

**The Phase 16 deciding guest draft never arms OUTBUF, so it can never receive input.** The plan requires
`fixtures/si/si_guest.c` to stay byte-identical to the draft (sha256 210bc3e5...), and the model to follow the draft's
header comment. Following both faithfully yields a guest that ignores every pad, so the oracle's tape (ORACLE-02) and
GUEST-02 would be vacuous.

Evidence (code observations, newly executed this session, read-only):

1. `fixtures/si-probe/si_guest.c` writes OUTBUF only inside `port_step` (after RDST is seen) and in `port_stop` (after
   the ninth wrap). `si_main` stores SIPOLL (`0x00F602F0`) without any earlier OUTBUF store. The header comment
   (steps 2, 3 and 5) says the same: no initial command.
2. OUTBUF resets to 0 (`docs/homebrew-si-profile.md` register table; `src/si.h`, `Model.reset`). The poll path takes
   its command from OUTBUF and accepts only 0x40 with mode 3 (`src/si.h` `si_command` with `poll_path = 1`: command
   0x00 returns `GC_SI_REFUSED`; `si_poll_port` then sets UNRUN and nothing else).
3. So every poll is refused, RDST (SISR bit 5) never sets, `frame_body` never takes the `port_step` branch, and OUTBUF is
   never written. The guest is a fixed point: no INBUF read, no kept word other than 0, no motor change, ever. Every
   frame body draws the zero-state block (column = band origin, group 0, palette word 8n) and the final `port_stop`
   changes nothing.
4. Check with the independent Python model (`tools/si_reference.py`, `Model`): four standard pads attached, OUTBUF
   untouched, one poll per port gives `['refused', 'refused', 'refused', 'refused']`, SISR `0x01010101`, 0 RDST events
   and 4 UNRUN events. With OUTBUF set to `0x00400300` first it gives `['ok', 'ok', 'ok', 'ok']`, SISR `0x20202020`
   and 4 RDST events. The existing `pad_api` guests all arm OUTBUF (`arm` steps in `pad_rows`) before storing SIPOLL,
   which is why this was never exercised by a test. The Phase 16 probe only compiled the draft, and 18-RESEARCH Q2
   states "body k writes OUTBUF" without noticing that body 1 and body 2 see no RDST, so the first write can never
   happen.

Why this cannot be fixed inside the plan's rules: the only repair is a guest source change, which moves the SEAM-02
deciding digests, the probe ELF (`fixtures/si-probe/probe.elf`, sha256 7f21adc3...), the `--rebuild` equality
assumption (F10, A3) and the header algorithm the model derives from. CONTEXT "Decided autonomously" says "any rule
change requires a re-probe" and Plan 18-01 must_haves bind byte identity. That is a decision for the orchestrator or
the owner, not an executor deviation (Rule 4).

## Proposed fix (for the orchestrator to approve; nothing applied)

Add the arming step to `si_main` before the SIPOLL store, reusing the already compiled helper so no new instruction
form appears:

```c
port_stop(PORT0); port_stop(PORT1); port_stop(PORT2); port_stop(PORT3);   /* arm OUTBUF = 0x00400300 */
si[SI_POLL_WORD] = 0x00F602F0u;
```

(`port_stop` stores `input_words[64]` = `0x00400300` to the port's OUTBUF and the ignored SISR bit-31 write.) Then:

- update the header comment (a step before step 2: arm each port's OUTBUF with the zero-motor poll command, so the
  first polls succeed), keeping the "draft, not admitted" wording decision as already planned;
- re-run the Phase 16 probe (`tools/probe_si.py`) and record a short amendment to `16-GATE-DECISION.md` with the new
  digests; re-confirm the instruction-form set (the probe ELF grows by a few call words only);
- re-derive the timeline premise: the polls of field 1 now succeed (RDST set at half-lines 15 and 507), body 1 still
  sees nothing, body 2 reads the half-line 507 poll of field 1, body 2 writes OUTBUF; the first rumble delivery moves
  from "body k writes" to "OUTBUF is `0x00400300` (stop) until the first body that sees RDST"; setup adds about 8
  instructions, far inside the body-timing premise;
- plan 18-01 Task 3 then copies the amended draft instead of the Phase 16 one, with updated SHA-256 values, and 18-03's
  admission, `fixtures/si/fixture.elf` and the `--rebuild` equality check follow the new ELF.

Alternative (weaker, not recommended): keep the guest and define the tape's expected result as the zero-state block
for every frame. That passes the gates but proves nothing about input, so GUEST-02 and the phase goal ("input-driven
compiled guest") would be false.

## Task state

| Task | Status | Commit |
|------|--------|--------|
| 1 (tracer): model, `--tape-digest`, `si_guest_api.c` group | not started | none |
| 2: full tape, reset, partitions, variants | not started | none |
| 3: copy guest sources, timing record | not started | none |

Reason for stopping before Task 1: every task's model, tape and expectations (S2 neutral onward, rumble records,
reset-keeps-pads) depend on which guest source is admitted, and Task 3's byte-identity check would bind a defective
source. Writing the model first would have produced a model of a guest that provably ignores input.

## Deviations from Plan

None applied. The premise defect above is reported as a blocker, not worked around.

## Findings useful to the replanned work (code observations, nothing executed beyond the check above)

- Timeline arithmetic confirmed from the rules: field 8,108,100 ticks, half-line 15,444 ticks, polls at half-lines 15
  and 507 of every field from field 1 (0-based), wraps only at frame starts from tick 16,216,200 (DI0 compares are not
  evaluated at tick 0), so body j reads the half-line 507 poll of 0-based field 2j-3 and flip j follows the wrap at
  tick 2jF. The latch is a field-end snapshot: serial s shows bodies 1..floor((s+1)/2), buffer A after 0 flips
  (serials 1, 2), B for serials 3, 4, A for 5, 6, and so on, with A for serials 17 to 19 (no ninth flip).
- Seven tape states map one per body 2 to 8 when each set lands at half-line 100 of field 1, 3, ..., 13 (odd fields).
  A disconnect set at field 11 and held through body 8 gives one body with pending RDST (stale words, errstat bits
  31:30 set in the kept high word, harmless to the draw) and one body with no RDST; a reattach in field 15 delivers the
  stale motor at that field's half-line 507 poll.
- Pure-Python FNV-1a-64 over 19 x 307,200 bytes would cost over a second; use zero-run skipping with
  `pow(FNV_PRIME, n, 2**64)` for zero runs (equal to the byte loop; add a self-test equality control).
- Plan verify commands were not run, so no verify defect is recorded.

## Self-Check: PASSED (blocker report only)

- SUMMARY exists at the path above; no commits claimed; no fixture, tool or source file was modified.
