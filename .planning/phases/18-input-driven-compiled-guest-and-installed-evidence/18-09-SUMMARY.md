---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "09"
subsystem: stage-landing
tags: [si, mutants, campaign, stage-18m, cache, cost-bound, landing]
status: complete
requires: ["18-08"]
provides:
  - "Stage 18m enforced by both canonical lanes: tools/si_mutants.py marker (canonical planted-mutant campaign, unmutated control first, eight exact-once mutants) and pin 16a 16b 17 18g 18m"
  - "SHA-256 digest cache keyed per build directory with cold and warm modes recorded separately"
affects: [18-10, 18-11]
key-files:
  created:
    - tools/si_mutants.py
  modified:
    - fixtures/si-stages.txt
actuals:
  tokens: 4200
  tasks: 3
  commits: 2
plan_head_before: eb5daeafcad091a5c5574c665c12eabaa556821e
plan_head_after: f1548a135d26564bf8b86588dae996601b9016f4
requirements-completed: []  # PKG-02 contributed (campaign, warm bound at landing); it closes with the 18-11 close-out checks
completed: 2026-12-02
---

# Phase 18 Plan 09: Stage 18m landing Summary

The canonical SI planted-mutant campaign landed as stage 18m: an unmutated control plus eight exact-once mutants, each detected by a landed SI case in a scratch copy, cached by input digest so the warm cost is about 0.1 ms inside the gate; one cold round and five interleaved warm rounds per lane passed with warm minima of 17.23 s (normal, bound 26.48 s) and 16.25 s (sanitizer, bound 29.70 s).

## Commits

- bc77bab `feat(18-09)`: the draft campaign tool (Task 1; it already carried the full eight-row table and the cache, so Task 2 needed no further source change and made no commit).
- f1548a1 `feat(18-09)`: landing, one commit: `tools/si_mutants_draft.py` renamed to `tools/si_mutants.py` and `18m` appended to `fixtures/si-stages.txt`. (My first `git commit` omitted the pin because a failed `git add` on the already-renamed draft path aborted the staging; I noticed from the stat line and amended the unpushed commit before any run, so the series ran on the single final commit.)

## Mutant table (cold record of the landing round, normal build)

All eight matched exactly once, restored by digest, never timed out or failed to build; every reported case is the planned primary. Every record keeps all failing cases (including guest-level detections).

| Mutant | File | Replacement | Reported (primary) | All failing cases | Seconds |
|--------|------|-------------|--------------------|-------------------|---------|
| latch_point | src/si.h | `if (field_ended) { si_poll_latch(s); return; }` becomes `if (field_ended) return;` and a latch at `half_line == 1u` | poll_schedule_nominal | pad_set_contract, pad_port_isolation, pad_output_motor, pad_lifecycle, pad_alloc_counts, poll_split_invariance, poll_schedule_nominal, poll_schedule_reprogrammed, poll_short_field_clamp, poll_sampling_rule | 4.1 |
| ge_vs_gt | src/machine.c | setter refusal `... \|\| port>=GC_PAD_PORTS` to `port>GC_PAD_PORTS` (anchored on `pad->struct_size!=sizeof(gc_pad_port) \|\| `) | pad_set_refusals | pad_set_refusals, pad_alloc_counts | 4.5 |
| port_stride | src/si.h | `<< (24u - 8u * ch)` to `<< (24u - 7u * ch)` (SISR read word) | si_status_w1c | si_status_w1c, si_refusals, si_disconnected, si_lock_rdst, si_stream_fuzz, pad_set_contract, pad_lifecycle, poll_split_invariance, poll_schedule_nominal, and all of si_guest_tape_neutral/corners/trigger_click/buttons/four_ports/disconnect, si_guest_rumble, si_guest_split_invariance, si_guest_controls | 4.3 |
| stick_xy_swap | src/machine.c | stick_x and stick_y entries of the axis table swapped | pad_set_contract | pad_set_contract, pad_port_isolation, pad_lifecycle, poll_split_invariance, poll_wrong_split, poll_schedule_nominal, poll_sampling_rule, si_guest_tape_corners/trigger_click/buttons/four_ports/disconnect, si_guest_rumble, si_guest_split_invariance | 4.3 |
| trigger_vs_click | src/machine.c | trigger bytes `pad->trigger_l,pad->trigger_r` replaced by 255 or 0 from the L/R click bits | pad_set_contract | pad_set_contract, pad_port_isolation, pad_lifecycle, poll_split_invariance, poll_wrong_split, poll_schedule_nominal, poll_sampling_rule, si_guest_tape_trigger_click/buttons/four_ports/disconnect, si_guest_rumble, si_guest_split_invariance, si_guest_controls | 4.2 |
| rumble_polarity | src/si.h | `si_motor_level`: levels 1 and 2 swapped | pad_output_motor | pad_port_isolation, pad_output_motor, pad_lifecycle, poll_split_invariance, si_guest_rumble, si_guest_controls | 4.2 |
| write1_clear | src/si.h | SISR write-1-to-clear becomes write-through for the W1C bits | si_status_w1c | si_status_w1c, si_refusals, si_disconnected, si_stream_fuzz | 4.5 |
| region_fall_through | src/machine.c | `(!r->needs_input \|\| m->input)` to `(!r->needs_input \|\| m->input \|\| !m->input)` (keeps `m` used) | si_region_seam | si_region_seam | 4.6 |

No mutant was rewritten: every first form compiled and was detected on the first run, and the A6 assumption (`si_region_seam` is the primary case for `region_fall_through`) is now measured. The measured detection by guest cases (`si_guest_*`) for port_stride, stick_xy_swap, trigger_vs_click and rumble_polarity is recorded evidence, not part of the reported line, so the hook result does not change as stages land.

## Tool design

- Scratch copy: `git ls-files -z --cached --others --exclude-standard` (non-git fallback walks the tree skipping only top-level `build`, `build-*` and `__pycache__`); one Release configure; control first (four binaries all passed); per mutant apply, wait 1.1 s, touch, build the four targets, run each binary with a 60 s timeout in its own process group, parse `"name":..,"status":"failed"`, restore and confirm by digest, purge `.o`, `.a` and the four executables; global budget 600 s; reduced environment (PATH, HOME and TMPDIR in the scratch directory); scratch removed in a `finally`.
- Outcomes: `detected:<case>`, `survived`, `timeout`, `build_error`, `crashed`; only `detected:` is a detection (the gate's validator rejects the rest). Harness faults exit 2 with one stderr line. `--only` prints `SI_MUTANTS_PARTIAL` and never caches.
- Cache key inputs: SHA-256 over every copied file except `docs/`, `.planning/`, `README.md` and `fixtures/si-stages.txt`, plus the tool VERSION and the mutant table. `<B>/si-mutants-cache.json` holds `{version, key, line, record}`; a hit revalidates the stored line (regex, required key set, control passed) before reuse; `GC_SI_MUTANTS_FRESH=1` ignores it; a survivor would be stored as a survivor. `<B>/si-mutants-record.json` holds the control, per-mutant failing cases and timings, and `mode` `cold` or `warm`.

## Cost record

Standalone campaign (Task 2, host load 13 to 10): cold 43.25 s (build), 42.37 s (build-sanitizers); warm 0.048 s and 0.044 s (process wall) and about 0.1 ms in the record.

Landing series (one cold round, then five interleaved warm rounds; `-j4` = min(4, 18 cpus); lane total_seconds from the receipts; load in `build-phase18/18-09-load.txt`, 24 uptime lines):

| Run | Normal total (s) | Sanitizer total (s) | Load average (1 min) before to after |
|-----|------------------|---------------------|--------------------------------------|
| cold (GC_SI_MUTANTS_FRESH=1) | 57.37 | 55.87 | 13.35 to 9.50 (normal), 9.50 to 7.26 (sanitizer) |
| warm 1 | 17.99 | 16.99 | 7.26 to 7.23, 7.23 to 7.23 |
| warm 2 | 18.49 | 16.47 | 7.23 to 7.38, 7.38 to 6.76 |
| warm 3 | 18.16 | 16.26 | 6.76 to 6.52, 6.52 to 8.32 |
| warm 4 | 17.24 | 16.47 | 8.32 to 7.51, 7.51 to 7.04 |
| warm 5 | 17.58 | 16.76 | 7.04 to 6.10, 6.10 to 7.84 |

Warm minima (truncated to two decimals): normal 17.23 s against 26.48 s, sanitizer 16.25 s against 29.70 s: both within bound, with margins of 9.25 s and 13.45 s. Cold campaign cost in the cold records: 39.02 s (build) and 39.99 s (build-sanitizers) of campaign wall; cold lane totals are reported and not gated. Pre-landing rehearsal runs (cold, working tree with the renamed tool) were 70.80 s normal and 69.52 s sanitizer at host load 8 to 10; those are reported, not gated. No cost lever was needed. Serial runs were not part of this plan's gate (reported only, not run here).

Every cold and warm receipt lists `si_stages_landed [16a, 16b, 17, 18g, 18m]` and a `si_mutants` entry with all nine outcomes; the cold-round records are `mode cold`, the last warm records are `mode warm`.

## Verification

- Task 1 verify: exit 0 as written (`SI_MUTANTS_PARTIAL`, control passed, latch_point `detected:poll_schedule_nominal`, empty stderr).
- Task 2 verify: exit 0 as written (the gate's own `validate_si_mutants` accepted the cold and warm lines, warm run under 2 s, anchors match exactly once).
- Task 3 verify: exit 0 as written (same-commit marker add, draft delete and pin; receipt order; warm minima 17.23 and 16.25; frozen gate files equal admission commit 9a6879f).

## Deviations from Plan

### Auto-fixed Issues

**1. [Process] Landing commit first omitted the pin.** A `git add` that named the already-renamed draft path failed and aborted staging, so the first commit had only the rename; amended in place (unpushed) before any run, giving the single-commit landing the plan requires. Commit f1548a1.

### Notes

- Task 2 made no commit: the Task 1 draft already contained all eight rows and the cache, so the Task 2 verify passed on the committed tool without a change (its working-tree-clean clause held throughout).
- A pre-landing rehearsal of both lanes (cold, in the real tree with the landing changes staged) was run before the landing commit; it is not one of the twelve gated runs.
- Plan verify commands needed no correction.

## Known Stubs

None.

## Threat Flags

None. The campaign writes only its scratch copy and the cache and record files in the build directory; T-18-29 (leakage: porcelain checked clean after every run), T-18-30 (key over every input and the table, stored line revalidated), T-18-31 (60 s run timeout, 600 s budget, timeout never a detection) and T-18-32 (distinct `build_error`, `crashed`; `m` kept used) are implemented as planned.

## Self-Check: PASSED

- tools/si_mutants.py present, tools/si_mutants_draft.py absent; commits bc77bab and f1548a1 are ancestors of HEAD; `git rev-list --count eb5daea..HEAD` is 2 at SUMMARY time.
- Task 1, Task 2 and Task 3 verify commands exit 0.
