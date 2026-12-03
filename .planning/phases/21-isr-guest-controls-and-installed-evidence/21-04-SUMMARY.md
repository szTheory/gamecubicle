---
phase: 21-isr-guest-controls-and-installed-evidence
plan: "04"
subsystem: consumer-and-tests
tags: [irq-guest, consumer-route, irq_guest_api, exit-42-controls, marker-guard, scratch-route, no-marker]
requires:
  - phase: 21-isr-guest-controls-and-installed-evidence
    provides: plan 21-03.1 revised guest (product be23c324..., 3728 bytes, 64 flip-table words), build_irq.py --scratch and --generate, oracle rows and tags
provides:
  - "consumer/main.c: --irq <elf> <partition> route (nominal, fine, mixed, wrong) with inspector reset read, size/NULL/wrong-profile refusals, counters line and starved-ISR line"
  - "tests/irq_guest_api.c: six floors, exit-42 controls --wrong-byte and --wrong-split"
  - "CMakeLists.txt: irq_guest_api block built only with fixtures/irq/admission.json or GC_IRQ_SCRATCH_DIR; ctest entry only with the marker"
affects: [21-05, 21-06, 21-07, 21-08]
status: complete
commits: 3
plan_head_before: 8633cdf4a064c7e233d18c49f42eb874e23d6202
plan_head_after: 107722700994684db0220cd54fb426101639a425
actuals:
  tokens: 60000
  tasks: 3
  commits: 3
tech-stack:
  added: []
  patterns: ["copy the pad route's small mechanisms instead of refactoring legacy routes", "guarded CMake block whose dependency paths carry the source-directory prefix so the canonical preflight passes without the marker"]
key-files:
  created:
    - tests/irq_guest_api.c
  modified:
    - consumer/main.c
    - CMakeLists.txt
key-decisions:
  - "The earlier draft route was reused after re-verification: only IRQ_PRODUCT_SIZE changed (3504 to 3728); everything else was re-run against the revised guest."
  - "Counters of the guest are checked as relations (mailbox ext word equals vi+si+spurious, inspector taken_external equals guest_ext_entries) rather than a new untagged literal."
  - "No marker is created; the ctest entry is proven present only under a temporary marker in a scratch configure, then the marker was removed."
requirements-completed: []
---

# Phase 21 Plan 04: --irq route, irq_guest_api floors and guarded CMake block

The installed consumer replays the v0.6 tape on the revised ISR guest under interrupt delivery on three partitions with a failing wrong-split control, and a native test carries the six floors and two exit-42 controls; both are proven on scratch output and no stage marker exists.

## What was built

**Task 1 (a1d4990): the --irq route.** `consumer/main.c` gains `irq_route` between `pad_route` and `main`; no earlier line moved and the header and library are untouched (no new public symbol). It creates the guest as homebrew-int-1 (capability sum 15927), reads the inspector reset state twice (equal, against the reset literals), proves five refusals (struct size one short and one long, NULL destination, NULL machine, and the same image on homebrew-si-1 refusing with the capability status, even with size zero), each leaving the caller buffer and the later state byte-for-byte unchanged, then replays the 28-set tape in the partition's calls, comparing every field and all rumble records with the v0.6 literals. The pass line carries the v0.6 digests (field 19 included), the consumer-reported counters and the refusal tokens. The counters are the consumer's own report from the inspector and the guest mailbox, not independent proof. A starved ISR is caught by the entry margin (`taken_external <= serial + 8` at every latch) ending in `CONSUMER_IRQ_FAIL reason=starved margin=8 fields=19`, inside the retire budget of the 19-field window (never a wall clock).

Measured nominal, fine and mixed pass lines are identical except the partition word: `fnv1a64=015c5382976e4725 rumble_fnv1a64=1c7eb80bd0d93265 ext_taken=19 dec_taken=0 vi_isr=18 si_isr=0 dec_isr=0 spurious=0 frame=9 pending=0 msr=00008000 srr0=8000310c srr1=00008000 dec_value=002c1c56 sets=28 guest_time_reads=28`. The wrong partition exits 1 with `CONSUMER_IRQ_RESULT_FAIL reason=rumble field=15 port=2 offset=0 observed=0 expected=2`. Argument, open and size failures exit 2 with the route named.

**Task 2 (48ee55e): tests/irq_guest_api.c and the guarded CMake block.** Six floors: `irq_guest_layout` (ELF header, entry, seven segment map entries, the 256-byte table segment and the 64 flip-table words, vector words, the 65-word input segment of palette, row offsets and arm word, and the loaded table read back through the machine), `irq_guest_pixels` (all 19 fields equal the v0.6 digest, mailbox counters 18/0/0/0 and frame word 9, inspector external count 19), `irq_guest_rumble`, `irq_guest_cross_guest_equal` (the polling v0.6 SI guest run in the same process on homebrew-si-1), `irq_guest_split_invariance` (partitions 1, 4096 and 3331: identical digests, mailbox and inspector state), `irq_guest_controls` (starved ISR ends at retire 11796 with exactly 500 external entries; wrong profile refused at index 2 with unchanged registers; both planted errors detected in process). The header states integration smoke and that the guest never writes SICOMCSR (A-02). Controls: `--wrong-byte` prints `EXPECTED_IRQ_GUEST_WRONG_BYTE kind=raw field=3 port=0 offset=0 observed=48 expected=49` and `--wrong-split` prints `EXPECTED_IRQ_GUEST_WRONG_SPLIT kind=rumble field=15 port=2 offset=0 observed=0 expected=2`, both exit 42 with empty stdout. The oracle check prints `IRQ_REF_PASS vectors=3 tags=16`.

The CMake block: marker present builds through `build_irq.py --generate` with every dependency path prefixed by `${CMAKE_CURRENT_SOURCE_DIR}/` and adds the ctest entry (TIMEOUT 40); marker absent with `GC_IRQ_SCRATCH_DIR` builds against the scratch files with no ctest entry; neither builds nothing. Both sanitizer lists use `if(TARGET irq_guest_api)`.

**Task 3 (1077227): lanes and runtime record.** Both canonical lanes green with the marker absent and no `irq_guest_api` ctest entry.

## Measurements (one macOS arm64 machine, 2026-12-03)

| Run | Time |
| --- | --- |
| Normal lane, first after the CMake edit (cold) | 67.4 s |
| Sanitizer lane, first after the edit (cold) | 72.6 s |
| Normal lane, second (warm) | 28.5 s |
| irq_guest_api, Release, no sanitizer | 1.7 s |
| irq_guest_api, Release, ASan/UBSan | 4.7 s to 9.8 s (two load levels) |
| --irq consumer, ASan/UBSan, one partition | 0.57 s to 0.68 s |

Plan 21-05 timeout input: irq_guest_api TIMEOUT 40 s already set from the 9.83 s maximum. Seven full guest runs (51 million retired instructions each) dominate; the one-instruction partition is not the cost driver.

## Deviations from Plan

None - plan executed as written. Notes: the `--irq` route was reused from the earlier draft after re-verification (size constant updated, nothing else needed); a one-instruction partition was briefly replaced by 17 during a mistaken cost diagnosis and restored before commit (the cost is per full run, not per call). Temporary marker creation was used only in a scratch configure to prove the ctest entry appears with the marker, and removed at once.

## Decisions Made

- The mailbox external-entry word is checked as vi+si+spurious and the inspector as `guest_ext_entries`, avoiding a new untagged literal for the 18/19 difference.
- The end PI mask is accepted as the full mask or the acknowledged mask (observed 0x100, deterministic and split-invariant).

## Known Stubs

None.

## Threat Flags

None. T-21-07 (starved ISR bound) and T-21-08 (refusals leave state unchanged) are mitigated in the route; the patched-copy exercise of the starved line belongs to plan 21-05.

## Requirements

GUEST-01, PKG-01 and API-01 are not completed here; they stay Pending, Pending and Partial for plan 21-05.

## Self-Check: PASSED

consumer/main.c, tests/irq_guest_api.c, CMakeLists.txt present; commits a1d4990, 48ee55e, 1077227 exist; marker fixtures/irq/admission.json absent; tools/check.py and fixtures/original-sum.json unchanged since the admission commit; src and include unchanged since 2e68a2d.
