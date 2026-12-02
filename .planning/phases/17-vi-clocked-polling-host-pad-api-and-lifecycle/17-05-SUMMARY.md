---
phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
plan: "05"
subsystem: si
tags: [lifecycle, allocation, split-invariance, wrong-split, exit-42, mutant-check, draft-test]

requires:
  - phase: 17-vi-clocked-polling-host-pad-api-and-lifecycle
    provides: public pad API, poll schedule, rumble record and the pad_api draft with the frozen model (17-01 to 17-04)
provides:
  - draft cases pad_lifecycle, pad_alloc_counts, poll_split_invariance, poll_wrong_split (all thirteen enrolled cases now pass)
  - the two exit-42 control flags --wrong-result and --wrong-split with the enrolled marker lines
  - oracle check of the draft as pad_api.c prints SI_REF_PASS vectors=19 tags=407
  - bounded non-canonical scratch-copy mutant record for seven poll-hook mutants and a runtime record
affects: [17-06]

requirements-completed: [PAD-03, POLL-03]

model_order:
  model_commit: 6b2574c623e408d4f5a7e29e8a391e337b2acaa8
  first_src_commit: 784ce70

tech-stack:
  added: []
  patterns:
    - "Partition driver: budget = min(draw, next set instruction - retired); sets applied after the observation of their cut; one draw consumed per call"
    - "Poll checkpoints observed on twin machines (same set schedule, a guest with a counted delay and SISR/INBUF reads after the poll instant), so the main run needs no guest reads"
    - "Set ticks built from oracle tick literals and field geometry, then pinned by the oracle's cut count, call counts, end state and checkpoint digest"

key-files:
  created: []
  modified:
    - tests/pad_api_draft.c

key-decisions:
  - "No model amendment: the set ticks are not tagged, so they are built from tagged poll ticks (nom_p1/p2/f2_p1/f2_p2, rep_p1_tick, short-field half-line counts) plus the literal offsets -3, 0, +3, +300, +3000; the oracle's cuts, calls, end state and digest tags check them"
  - "Poll checkpoint words (INBUF, SISR) are read on a twin machine per poll instant instead of changing the scenario guest, because a guest read would change RDST bits and the lock and so the oracle's checkpoint values"
  - "The lifecycle guest reads SISR and the pair of port 0 before arming so that a read right after a reset shows the cleared registers; the pair is read high then low so the lock is released"
  - "Mutant check run on a git archive scratch copy with objects purged and rebuilt for every mutant; not enrolled and not a substitute for the canonical stage 18m campaign"

patterns-established:
  - "Lifecycle proof by hash equality with a fresh machine given the same pads, plus guest-visible reads and counters"

duration: 15min
completed: 2026-12-02
status: complete

actuals:
  tokens: 10600
  tasks: 3
  commits: 2
plan_head_before: 71976b06b02602bfe01b0aeb7f3d0939de0cd075
plan_head_after: 11057b2a2a3762e3367d5788088c15010f114cc2
---

# Phase 17 Plan 05: Lifecycle, split invariance and controls Summary

**The pad_api draft is complete: thirteen cases pass, both exit-42 controls fire with the enrolled markers, split invariance holds across four call partitions at nominal and reprogrammed timing, and seven planted poll-hook mutants are each caught by a named case.**

## Tasks and commits

| Task | Commit | What |
|------|--------|------|
| 1 | 39775ed | `pad_lifecycle` (seven check groups) and `pad_alloc_counts` |
| 2 | 11057b2 | `poll_split_invariance`, `poll_wrong_split`, `--wrong-result`, `--wrong-split`; the `arm_split_b` row; the last oracle tags consumed |
| 3 | none | Evidence only (mutant record, runtime record, green lane); no src defect found, so no fix commit |

Only `tests/pad_api_draft.c` changed. `src/si.h` and `src/machine.c` were not edited: no case or mutant exposed a defect.

## Case results (all thirteen enrolled cases, normal build, ndebug true)

| Case | Checks | Result |
|------|--------|--------|
| pad_set_contract | 5656 | passed |
| pad_set_refusals | 414 | passed |
| pad_port_isolation | 1402 | passed |
| pad_output_motor | 11071 | passed |
| pad_output_refusals | 280 | passed |
| pad_lifecycle | 13369 | passed |
| pad_alloc_counts | 2036 | passed |
| poll_schedule_nominal | 6267 | passed |
| poll_schedule_reprogrammed | 3830 | passed |
| poll_short_field_clamp | 13554 | passed |
| poll_sampling_rule | 7403 | passed |
| poll_split_invariance | 43621412 | passed |
| poll_wrong_split | 1389 | passed |

`python3 -I tools/si_reference.py --check tests/pad_api_draft.c --as pad_api.c` prints exactly `SI_REF_PASS vectors=19 tags=407`. The gate's changed-literal control (first hex tag flipped) starts with `SI_REF_MISMATCH` and its dropped-tag control (first `/* ref:` made `/* xref:`) with `SI_REF_MISSING`, both on a copy (verify of Task 2).

## pad_lifecycle and pad_alloc_counts

- Create: four NONE ports. A guest reading every port after the first poll sees four no-response outcomes and zero rumble records, equal to an explicit NONE store.
- Reset and successful `gc_load_homebrew` (the same program, and an idle program): the SI state hash, five counters and four rumble records equal those of a fresh machine given the same final pads; INBUF, SISR, lock, poll latch and rumble records are cleared (a guest read right after the reset shows `life_reset_sisr` and `life_reset_inbufh`; before the reset the guest had seen data, a set lock and a nonzero SISR); the pads survive (port 1 keeps its replacement and the delivered pair is the replacement's); the same program then reaches the same words, records and hash.
- Reset in the middle of field 1 after the first poll: counters zero, no poll in the new field 0 (`nom_f0_polls`), hashes equal to a fresh twin at the field 1 start and at both field 1 polls.
- Failed operations change nothing (hash, ticks, registers, 64-byte RAM window, counters, records, and the program keeps running like an untouched twin): NULL content and NULL machine (invalid argument), 8-byte, zero-size and oversize (`GC_MAX_CONTENT_SIZE + 1`, not read) content and a DOL read as ELF (malformed), an unknown format (unsupported content), `gc_load` on this profile (unsupported content) and `gc_load` with NULL (invalid argument). These are existing public statuses.
- Two machines with different pads share nothing: a reset and stores on one leave the other's hash, records and delivered words unchanged.
- Allocation: create on homebrew-si-1 makes the same four attempts as homebrew-vi-1 and leaves the same outstanding count; set, read, an advance across two polls, reset and nine refusal calls add no attempt and no outstanding allocation; failure injection at 1 to 4 leaves no machine and outstanding equal to the baseline.

## poll_split_invariance

Scenario a is the nominal timing over fields 1 to 3 (six polls, ten sets, six cuts). Scenario b has the half-line width 342 from field 1, a 27 half-line field and a 15 half-line field in turn (three polls, nine sets, five cuts). Sets sit one instruction before a poll, exactly at one, one instruction after one, and far from any. The seeded partition: seed 0x2F6B1D93, draws `1 + d % 4096`; 64 draws hash to the oracle's `pad_partition_digest` 0xD3E0ED8267A87FFB.

| Scenario | Budget 1 | Budget 17 | Budget 4096 | Seeded |
|----------|----------|-----------|-------------|--------|
| a calls (driver and closed form equal the oracle tags) | 10810800 | 635934 | 2643 | 5317 |
| b calls | 3158244 | 185782 | 775 | 1606 |

For each partition the test compares, against the all-one-instruction run: the observation folded at every cut (state hash, counters, four rumble records), the final snapshot (state hash, ticks, registers, a RAM window at the boot base and the 64-byte trace window), the five counters and the four output records. They were identical for all four partitions in both scenarios, and the end state equals the oracle tags (counters, level, generation, change tick per port; ticks equal 3 x end retired). The one-instruction runs also see each poll instant at exactly the oracle instruction with four outcomes each (6 and 3 instants). The checkpoint digest over every poll (per port INBUFH, INBUFL, level, generation, change tick, then SISR; twin machines read the words after each poll) equals `split_a_checkpoint_digest` 0x3C48F36CC2514FF1 and `split_b_checkpoint_digest` 0x6D0740D6AB7E8E7A, and the last checkpoint equals the oracle's final words and SISR.

## poll_wrong_split and the exit-42 controls

The right schedule sets the replacement pad at tick 8339757 (one instruction before the first poll) and the poll delivers 0x1080AA55 / 0xAC532E2F. The wrong schedule lets the call run through the poll tick and sets at tick 8339760, so the poll delivers the old store, 0x01811020 / 0x30405060. Both equal the oracle tags and differ from each other. Control lines, each with empty stdout and exit 42:

```
EXPECTED_PAD_WRONG_SPLIT observed=0x01811020 expected=0x1080aa55
EXPECTED_PAD_WRONG_RESULT observed=0x01811020 expected=0x01811021
```

`main` dispatches a flag only as the single argument; any other argument returns 2.

## Poll-hook mutant check (non-canonical)

This check is non-canonical evidence run on a scratch `git archive` copy outside the repository and outside ctest, for the new cases only (CONTEXT Amendment, plan-check 2026-12-01). A timeout or build error was never counted as a detection; there was none. It is not a substitute for the canonical SI campaign, stage 18m in Phase 18. Head `11057b2a2a3762e3367d5788088c15010f114cc2` (the Task 2 commit, which holds the complete draft and is an ancestor of HEAD). Record: `build-phase17/17-05-poll-mutants.json`, with an empty `reruns`. The unmutated control passed (13 cases, 0.75 s) before any mutant. Each mutant purged all objects, built the `pad_api` target once and ran it under a 120 s bound (every run took under 1 s); the source was restored and objects purged after each. The scratch directory was deleted.

| Mutant | Failing cases | Expected case caught |
|--------|---------------|----------------------|
| first_poll_14 | pad_port_isolation, pad_output_motor, pad_lifecycle, pad_alloc_counts, poll_split_invariance, poll_wrong_split, poll_schedule_nominal, poll_schedule_reprogrammed, poll_short_field_clamp, poll_sampling_rule | all three |
| step_x_not_2x | pad_output_motor, pad_lifecycle, pad_alloc_counts, poll_split_invariance, poll_schedule_nominal, poll_schedule_reprogrammed, poll_short_field_clamp, poll_sampling_rule | both |
| clamp_6 | poll_short_field_clamp | yes |
| en_ignored | pad_output_motor, poll_schedule_nominal | poll_schedule_nominal |
| latch_at_poll_time | poll_schedule_nominal | poll_schedule_nominal |
| generation_bump_on_same_level | pad_port_isolation, pad_output_motor, poll_split_invariance | pad_output_motor |
| reset_keeps_poll_latch | pad_lifecycle | yes |

## Runtime and lanes

Host load average was 8 to 11 during these runs (other work on the machine).

| Evidence | Result |
|----------|--------|
| `build/pad_api` three runs (`17-05-pad-api-seconds.json`) | 0.731, 0.712, 0.726 s |
| `build-sanitizers/pad_api` three runs, 13 cases passed | 1.979, 1.964, 1.987 s (below the 6 s target; no observation reduction needed) |
| Task 1 normal lane (`17-05-t1-normal.json`) | passed, stages `["16a","16b"]`, inventories si_api 6 and si_transfer_api 6, 11.4 s wall |
| Task 2 normal lane (`17-05-t2-normal.json`) | same, 11.5 s wall |
| Final normal lane (`17-05-normal.json`) | same, sanitizers false, 13.4 s wall |

Stage 17 is not landed: `tests/pad_api.c` does not exist and `add_test(NAME pad_api ` count is 0.

## Model-first order check

`model_commit` 6b2574c is an ancestor of the first src commit 784ce70 and not the reverse. No oracle commit exists after it, so no model amendment was needed or made. `tools/check.py`, `fixtures/original-sum.json` and `src/vi.h` equal the phase base. All three plan verify commands pass as written under bash.

## Deviations from Plan

None - plan executed as written. No plan verify defects. Notes:

1. The set ticks are not oracle tags. They are built in the test from tagged poll ticks and the tagged field geometry; the oracle's own cut counts, call counts, end state and checkpoint digests (all tagged) pin them. A model amendment adding set-tick tags was judged unnecessary.
2. Tags that had been waiting for this plan were consumed in existing cases at the Task 2 commit: `lock_p2_inbufh/inbufl/rdst0` (new `sampling_lock_state` inside `poll_sampling_rule`), the six `tstart_motor_buf*_retired` labels (read-back order in `sampling_tstart`), `nom_field_ticks`, `poll_x_min` and the `arm_split_b` row.
3. The first lifecycle guest read INBUFH at the start without the low word, which locked port 0 and skipped the first poll (correct behavior); the guest now reads the pair, and the mid-field test's second probe uses `same_field` 0 because the guest's own reads change the lock.
4. `.planning/state.json` was modified before this plan and is not part of any task commit.

## Known Stubs

None.

## Threat Flags

None. T-17-19 to T-17-24 are mitigated: lifecycle hash equality and the reset_keeps_poll_latch mutant (T-17-19), four partitions at two timings with oracle literals (T-17-20), the wrong-split pair, both exit-42 controls and the gate controls on a copy (T-17-21), the allocation counts (T-17-22), the scratch-copy rules (T-17-23) and the two-machine check (T-17-24).

## Self-Check: PASSED

- tests/pad_api_draft.c present; commits 39775ed and 11057b2 are ancestors of HEAD; build-phase17/17-05-poll-mutants.json, 17-05-pad-api-seconds.json and 17-05-normal.json present; tests/pad_api.c does not exist.
