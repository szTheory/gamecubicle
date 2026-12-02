---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "06"
subsystem: consumer
tags: [si, consumer, installed-package, pad-route, partitions, reset-keeps-pads, guest-time]
status: complete
requires: ["18-01", "18-03", "18-04", "18-05"]
provides:
  - "consumer/main.c --pad route: nominal, fine, mixed and wrong partitions, reset-keeps-pads, gc_read_guest_time before every set"
key-files:
  modified:
    - consumer/main.c
decisions:
  - "The consumer carries its own literal tape, palette, row offsets, block draws, rumble table, displayed/completed timelines, mailbox samples and reset expectation; it builds each expected field with the guest's drawing rule and never reads the generated header"
  - "Wrong-split checks use only: lands after the poll, within one 4096-instruction call of the set, only port 2 changes (the failure line names serial 15 port 2); the stale tag guest_wrong_landing_tick is not used"
  - "Failure reasons beyond the Decision 4 list (time, profile_or_capability, tables) exist for set-tick assertions, profile checks and table transcription; all exit 1 and none can be mistaken for a wrong-split line"
actuals:
  tokens: 14000
  tasks: 2
  commits: 2
plan_head_before: c5f74f37deb9f3deab37cda2c5ee56ff60321d12
plan_head_after: ae6ef0d4cf85196999e68162d674cd8e61543277
completed: 2026-12-02
---

# Phase 18 Plan 06: Consumer --pad route part A Summary

An installed-only consumer (built against `build-phase18/18-06-inst`) now replays the 28-tuple pad tape, reads `gc_read_guest_time` before every `gc_set_pad_port` and asserts the exact tick, compares all 19 latched fields and all 76 rumble records with its own literals, and prints pass-line digests equal to `si_reference.py --tape-digest`; every invocation also reruns after `gc_reset` against the kept pads.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 (tracer) | 31542fe | feat(18-06): consumer --pad route: installed header and archive to every latched pixel and rumble record |
| 2 | ae6ef0d | feat(18-06): consumer --pad partitions, wrong split and reset-keeps-pads in every invocation |

Task 1 was committed as a nominal-only variant (no reset rerun, `reset=0`); both task verify commands passed as written against their own commit.

## Key results (newly executed)

Pass lines (stdout, one line, stderr empty; fields 19, bytes 5,836,800):

```
CONSUMER_PASS route=PAD profile=homebrew-si-1 partition=nominal fields=19 bytes=5836800 fnv1a64=015c5382976e4725 rumble_fnv1a64=1c7eb80bd0d93265 sets=28 guest_time_reads=29 reset=1 refusals=0 tstart=0
```

`fine` and `mixed` print the same line with their partition name. Digests equal `--tape-digest` (`015c5382976e4725`, `1c7eb80bd0d93265`). guest_time_reads is 29: 28 before the sets plus one after the reset (ticks 0).

- Cut schedules: `nominal` budget 4096; `fine` budget 17; `mixed` xorshift32 (13, 17, 5) seed 0x2F6B1D93, budget 1 + x % 4096; all trimmed to every tape tick / 3 (a set is applied after exactly tick / 3 retired instructions). `wrong` is nominal with the one set (port 2, tick 113,235,405) left uncut, so it lands at the end of the call containing it. The consumer asserts it lands after the poll at tick + 3 and within 4096 instructions.
- Wrong split, exact stderr line (exit 1, empty stdout, one line; recorded in `build-phase18/18-06-t2-wrong.err`): `CONSUMER_PAD_RESULT_FAIL reason=rumble field=15 port=2 offset=0 observed=0 expected=2`. It names serial 15 (the oracle's first changed rumble serial) and port 2 (the only changing port); offset 0 is the motor member.
- Reset expectation (literal): serials 1 and 2 all-zero rumble; serials 3..18 steady (port 1 run generation 1 tick 16,447,860, port 2 brake generation 1 same tick, ports 0 and 3 zero); serial 19 final (ports 1 and 2 stop generation 2 tick 146,177,460). Frame 1 draws as in the first run, frames 2..8 the four reset blocks; mailbox frames 8, timeout 0, samples 7,7,7,7. The rerun matched on the first try for all 19 fields.
- Timings (load average about 4-6): each invocation 0.26-0.28 s (nominal, fine, mixed), wrong 0.10 s.
- Planted-error controls (scratch copies, installed archive): changed reset steady tick fails `reason=reset field=3 port=1 offset=2`; a changed palette word of a literal draw fails `reason=raw field=17 port=1`; a changed tape stick value fails `reason=raw field=7 port=1`; a moved set tick fails `reason=time`; a wrong partition name exits 2 with `reason=argument`, missing file `reason=open`, wrong-size file `reason=size` (exit 2).
- Legacy zero-argument line unchanged; consumer source directory still holds only CMakeLists.txt and main.c; no generated header.
- Canonical normal lane after the last commit (`tools/check.py --build-dir build`): passed, 12.6 s wall, load average about 6, stages 16a, 16b, 17 unchanged.

## Deviations from Plan

None in rules. Notes:

- Rule-free design additions: failure reasons `time`, `profile_or_capability` and `tables` (see decisions). 18-07 pins the pass line and the wrong line; it should pin the `wrong` line above, which is the reason list member `rumble`.
- The plan's reset and refusal counters: `reset=1 refusals=0 tstart=0` as specified.
- A transient bug caught before the first commit: a blanket replace turned the input-failure exits (argument, open/size/load) from 2 to 1; corrected and checked (exit 2).
- Plan verify commands passed as written (bash); no verify defect.
- Palette table is checked against the literal draws (`pad_tables_ok`) so the literal palette is used, not just carried.

## Known Stubs

None.

## Threat Flags

None. The route reads one caller-owned file with an exact-size cap and runs in-process; the T-18-21 and T-18-40 mitigations are in place (literal expectation, oracle-digest comparison, identical partitions, wrong split fails with one line, reset rerun compared with literal).

## Self-Check: PASSED

- consumer/main.c present; commits 31542fe and ae6ef0d are ancestors of HEAD; `git rev-list --count c5f74f3..HEAD` is 2.
- Task 1 and Task 2 verify commands exit 0; canonical normal lane passes.
- PKG-01 is not marked complete (18-07 adds the refusal matrix, TSTART/TCINT control and the guarded verifier); DEBT-01 closes with the guest-time call here but is left to the phase close (more plans touch it).
