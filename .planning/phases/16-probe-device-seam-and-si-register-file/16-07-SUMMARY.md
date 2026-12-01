---
phase: 16-probe-device-seam-and-si-register-file
plan: "07"
subsystem: machine
tags: [si, transfers, poll-delivery, inbuf-lock, rdst, stage-16b, si_transfer_api, fuzz]

requires:
  - phase: 16-probe-device-seam-and-si-register-file
    provides: SI register file, seams and stage 16a (16-06), SI oracle with vector and fuzz specification (16-02), marker-gated gate (16-04)
provides:
  - one command core (si_command) shared by manual transfers and poll delivery, with a synchronous TSTART transfer at the SICOMCSR store
  - poll delivery (si_poll_port) with the INBUF read lock, RDST rules and a per-channel motor level in guest state
  - private seam gc_test_si_events (diagnostic counters) next to gc_test_si_poll
  - tests/si_transfer_api.c (stage 16b marker) with six oracle-checked cases, the seeded stream fuzz and the exit-42 control, registered with CTest
affects: [16-08, 17, 18]

actuals:
  tokens: 40000
  tasks: 3
  commits: 3
plan_head_before: 69f5e7786b0180c3e0ffe46cef77703ad1d6b46b
plan_head_after: ddc13ab8aad59aaa8df7ca5501265afe5e9bf3d0

tech-stack:
  added: []
  patterns:
    - "One pure command core with a path flag; both the SICOMCSR store and the poll call it"
    - "Fuzz programs replayed on a fresh machine after each sticky fault, with event counters read through a private seam to classify poll outcomes"
    - "Draft file under a non-marker name, then one commit that renames to the marker and registers CTest"

key-files:
  created:
    - tests/si_transfer_api.c
  modified:
    - src/si.h
    - src/test_si.h
    - src/machine.c
    - CMakeLists.txt

key-decisions:
  - "Manual transfers and polls share si_command(host, channel, command bytes, out_len, path); the poll path accepts only 0x40 with mode 3, so 0x00, 0xFF and 0x41 are refused there (UNRUN, no INBUF write, no RDST), as the oracle's Model.poll states"
  - "Motor level is guest state per channel (hashed, cleared by si_reset), written by both paths on a successful 0x40 command and decoded 1 run, 2 stop-hard, anything else stop"
  - "Diagnostic event counters live in gc_si (not hashed, not guest visible) and are read through gc_test_si_events, an allocation-test-only seam"

requirements-completed: [SI-02, SI-03, ORACLE-01]

coverage:
  - id: D1
    description: "Standard-pad transfers: ID, alias, 0x40 mode 3, 0x41 on four ports with four host stores, zero-filled tails, refusal and no-response markers, synchronous TSTART"
    requirement: SI-02
    verification:
      - kind: command
        ref: "build/si_transfer_api (si_command_vectors, si_refusals, si_disconnected, si_tstart_sync passed) and python3 -I tools/si_reference.py --check tests/si_transfer_api.c (SI_REF_PASS vectors=10 tags=176)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Poll delivery, INBUFH lock, INBUFL unlock, RDST clear, skip during the lock, port isolation"
    requirement: SI-03
    verification:
      - kind: command
        ref: "build/si_transfer_api si_lock_rdst and si_stream_fuzz (digest 0x4E63F2594E9571B5 and six counters equal the oracle's)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Stage 16b enrolled: marker and CTest name in one commit, both lanes green, exit-42 control exact, normal archive symbols unchanged"
    requirement: ORACLE-01
    verification:
      - kind: command
        ref: "plan Task 3 verify (exit 0 with the marker-commit equality check run separately: same commit ddc13ab)"
        status: pass
    human_judgment: false

duration: "one session of wall clock; start time not captured"
completed: 2026-12-01
status: complete
---

# Phase 16 Plan 07: SI transfers, poll delivery and stage 16b Summary

**Standard-pad transfers now run synchronously at the SICOMCSR TSTART store through one command core that the poll delivery shares, the INBUF lock and RDST follow the oracle, and stage 16b is enrolled: `si_transfer_api` agrees with the independent oracle's vectors and its seeded 64-program fuzz digest in both canonical lanes.**

## Performance

- **Tasks:** 3 of 3, three commits, no intermediate canonical-red commit.
- **si_transfer_api cases (checks):** si_command_vectors 207, si_refusals 296, si_disconnected 44, si_lock_rdst 64, si_tstart_sync 38, si_stream_fuzz 4151. All passed in both lanes.
- **Oracle:** `SI_REF_PASS vectors=10 tags=176` against `tests/si_transfer_api.c`. The intermediate draft before Task 3 printed only `SI_REF_MISSING` lines for the fuzz tags.
- **Fuzz (seed 0x51A0F00D, 64 programs of at most 48 accesses):** digest `0x4E63F2594E9571B5` equals the oracle's; counters faults 56, no-response 4, refusals 14, locks 32, RDST 18, TSTART 5, all equal to the oracle's and all nonzero. The digest matched on the first run of the test.
- **Lanes (receipt `total_seconds`):** normal 14.56 s, sanitizer 11.86 s against the bounds 26.48 s and 29.70 s (baseline minima plus 8 s). Receipts list `si_stages_landed ["16a","16b"]` and `si_inventories {"si_api": 6, "si_transfer_api": 6}`.
- **Intermediate-green receipt:** `build-phase16-baseline/16-07-t2-normal.json` after Task 2: passed, sanitizers false, `si_stages_landed ["16a"]`, 14.89 s.
- **TIMEOUT:** provisional 10 s floor; the sanitizer `si_transfer_api` runtime was 0.37-0.46 s (normal 0.03 s), so max(10, ceil(4 x 0.46) = 2) = 10 and the value did not change. The measurement is in the CMake comment.
- **Private symbols:** `gc_test_si_poll` and `gc_test_si_events` exist in the allocation-test archive only; the public header has no `gc_test_` text; the exported symbols of `build/libgamecubicle.a` equal `symbols-base.txt` (diff empty).

## Accomplishments

- `src/si.h`: `si_command` (total mapping over command and mode bytes, no-response for a port without a pad, motor decode), `si_transfer` (channel, lengths and command from the stored fields and SIBUF, lengths masked so 0 means 128 under a `_Static_assert`, zero-fill up to the input length, COMERR cleared at the start and TCINT set at the end in every outcome), `si_poll_port` returning the oracle's outcome numbering, INBUFH-read lock and RDST clear, INBUFL-read unlock and RDST clear, motor level in the state hash.
- `src/machine.c`, `src/test_si.h`: the existing `gc_test_si_poll` kept; `gc_test_si_events` added.
- `tests/si_transfer_api.c`: the oracle's ten vector rows and 176 tags, the four-store, four-port vectors, refusal replay (every refusal re-run from its tagged command and control word with INBUF, SIBUF and the other status bits checked), the poll-path refusal catalogue (plus identity and origin words), poll-path no-response, a rotated-store lock scenario over four ports, the motor-decode hash classes on both paths, seam refusals, the fuzz and `--wrong-result`.
- Negative controls run by hand on scratch edits of `src/si.h`, each detected and then reverted: lock never set, poll not skipped during the lock, INBUF reads not clearing RDST, INBUFL not unlocking (all four caught by `si_lock_rdst` and `si_stream_fuzz`), no zero-fill (`si_command_vectors`, `si_tstart_sync`), motor level 2 collapsed to stop (`si_command_vectors`), identity accepted on the poll path (`si_refusals`), short out_len accepted (`si_refusals`). The scratch-copy mutant campaign proper runs in 16-08 Task 1.

## Task Commits

1. **Task 1 (tracer): ID transfer at TSTART through the command core, si_tstart_sync in the draft, CMake target without CTest** - `b14682c`
2. **Task 2: full command set, refusal and no-response markers, poll delivery, INBUF lock and RDST, four more cases; normal lane green with stage 16a landed** - `0138adf`
3. **Task 3: fuzz and control, rename to the marker, CTest registration and TIMEOUT, both lanes** - `ddc13ab` (marker and `add_test` first appear in this one commit)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing critical] Diagnostic event counters and a second private seam**
- **Found during:** Task 3 (fuzz design)
- **Issue:** the oracle's six fuzz counters and per-poll outcome byte come from its model's internal events. The C test cannot observe whether a poll was skipped, refused, no-response or delivered, nor whether a manual transfer was refused, without re-implementing the model.
- **Fix:** `gc_si` carries five diagnostic counters (not guest visible, not hashed, cleared with the state) incremented by `si_transfer` and `si_poll_port`; `gc_test_si_events` (allocation-test archive only, declared in `src/test_si.h`) reads them. The fuzz classifies each poll from the counter deltas and compares the final counters with the tags. The plan names only `gc_test_si_poll`; the extra seam is outside the public header and the normal archive.
- **Files modified:** src/si.h, src/machine.c, src/test_si.h
- **Commit:** `0138adf`

**2. [Process] Plan verify defect**
- Task 1's verify greps `100% tests passed, 0 tests failed out of 1`; this ctest prints `100% tests passed out of 1`. Ran it with `100% tests passed.*out of 1`; everything else verbatim and exit 0. Task 2's and Task 3's verifies passed as written. The marker-commit equality check of Task 3 was run after the commit (it needs the commit to exist) and is true (`ddc13ab` for both).

**3. [Process] Stale build after a scratch mutation**
- After restoring `src/si.h` from a mutation test the library was not rebuilt (same-instant mtime), which made `si_api` look broken in the first Task 2 lane run (`si_status_w1c`). A `touch` and rebuild cleared it and the repeated lane passed; nothing in the sources changed. Mutation scripts here now sleep and touch after the restore.

**4. [Process] A comment-only CMake edit forced lane pairs**
- The TIMEOUT measurement comment (and a one-word correction of it) made `CMakeLists.txt` newer than the receipts, so both lanes were rerun so the copied receipts postdate every tracked source.

**Total deviations:** 4 (one scope addition, three process notes). `tools/check.py` and `tools/si_reference.py` were not edited.

## Oracle rows needing a clarification

- No oracle row was edited. Reading the oracle: `tstart_sync_masks_stored` (0xE8010300) has COMERR set because that transfer re-uses SIBUF byte 0 after the previous response (0x09, an unknown command, refused); the C result agrees. The oracle's refusal row `short` (out_len 2 for 0x40 mode 3) is a manual-only refusal; on the poll path the word 0x400300 is valid, so the poll-refusal loop leaves it out. The oracle's poll-path refusal of 0x00, 0xFF and 0x41 has no tag; the test uses two untagged OUTBUF words for identity and origin (0x00000000 and 0x00410000), taken from the oracle model's `Model.poll`. Staged command words for the motor-decode hashes (0x40030000 | motor << 8 and 0x00400300 | motor) are untagged for the same reason (they are rows' internal words).

## Known Stubs

None.

## Threat Flags

None beyond the plan's register: lengths are masked to 1..128 and responses are bounded by SIBUF (T-16-29), the zero-fill tail is pinned by tags and the poisoned-SIBUF vectors (T-16-30), the lock rule is pinned by `si_lock_rdst` and the fuzz (T-16-31), the command decoding is a total mapping with refusals leaving everything but the documented bits alone (T-16-32), four ports with four stores run in every command and lock vector (T-16-33) and the seam arguments are range checked with nothing changed (T-16-34).

The transfer mutant campaign is run by 16-08 Task 1 on a scratch copy outside canonical scope; the canonical campaign is stage 18m in Phase 18.

## Self-Check: PASSED

- `tests/si_transfer_api.c` exists; `tests/si_transfer_api_draft.c` does not.
- Commits `b14682c`, `0138adf`, `ddc13ab` are ancestors of HEAD.
- Task 1, Task 2 and Task 3 verify commands exit 0 (Task 1 with the relaxed ctest grep; Task 3's marker-commit equality checked after the commit).
