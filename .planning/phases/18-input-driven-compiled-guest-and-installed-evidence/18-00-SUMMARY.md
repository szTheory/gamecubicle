---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "00"
subsystem: guest
tags: [si, guest-source, reprobe, gate-amendment, blocker]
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
plan_head_before: 1f9a8e6
plan_head_after: 1f9a8e6
completed: null
---

# Phase 18 Plan 00: Guest arming fix and re-probe Summary

**Status: BLOCKED at the Task 1 stop rule (Decision 3). Compile 2 was run; nothing from it was committed. The three
fixture files were restored with `git checkout -- fixtures/si-probe`. No requirement is marked complete.**

## Blocker

Compile 2 of the pre-registered budget of 3 ran through `tools/probe_si.py --generate` with the pinned archive and
finished within the cut, but the refused-word set of the amended `probe.elf` is not the four compile-1 words. Decision 3
makes that a stop (18-02 hard-codes the four words).

Newly executed evidence (host load average 7 to 10 during the run; the compile took seconds):

| Item | Compile 1 (bc2ea89) | Compile 2 (this attempt, not committed) |
|------|---------------------|------------------------------------------|
| si_guest.c sha256 | 210bc3e541747c55e67dc6989866959b3e6878aa5ec697242984aba2fed8eb60 | 829bfe20a5a527b9d504775a4b0a70e14a686bd5d1c168d33d1371eef1eb7849 |
| probe.elf sha256 | 7f21adc3bc2ce20c044ee6bff976f3b66884ae6843d0018baaa093e841d8008b | 8b866709c3c75076d06c7fff2fe4194166f592ef88f54dc964dd2fa464e8ede8 |
| probe-report.json sha256 | fa67cbc886408589455a373d10a18eea1392076d7b28a93c6947a6d1edc81113 | d4a2161611a6a2cdf41e5e1553885ff576b215599985b72d5788a02f2cc8ad9f |
| cut verdict | within-cut | within-cut, no failed bound |
| new forms | 19/16.lk0.bo12, 20.rc0, 31/183.rc0 | the same three |
| new_form_count / semantic | 3 / 3 | 3 / 3 |
| margins | semantic=2 total=3 | semantic=2 total=3 |
| text_words | 348 | 357 |
| refused words | 0x4d820020, 0x53a30774, 0x53a307b6, 0x7c83396e | 0x4d820020, 0x53a30774, 0x53a307b6, **0x53c30774, 0x53c307b6**, 0x7c83396e |

Reading of the difference (code observation, not a ruling): the two extra words are `0x53c30774` and `0x53c307b6`.
They are the compile-1 words `0x53a30774` and `0x53a307b6` with the rS field changed from r29 to r30 (the primary
opcode 20 `rlwinm`, rA = r3, same shift/mask fields). The compiler's register assignment shifted because the four
inlined-call-site `port_stop` calls now precede the poll store. The instruction-form key set is unchanged (the same
three new forms, same counts), so no new instruction form appeared; only the word-level refused set grew from four to six
register variants of an already-counted form. The frozen counting rule is untouched (tools/probe_si.py was not edited).

## What was done and undone

- Edited `fixtures/si-probe/si_guest.c` per Decision 1 (four `port_stop` lines before the SIPOLL store; header step 2
  rewritten as "Arming and polling", naming 0x00400300).
- Ran `--generate` once (compile 2 of 3 consumed; it is spent regardless of the stop). stdout and stderr are at
  `build-phase18/18-00-t1-generate.out` and `.err` (stderr empty).
- Copied the generated source, report and ELF to `build-phase18/18-00-compile2/` (gitignored).
- Restored `fixtures/si-probe` with `git checkout -- fixtures/si-probe`. Tree clean except the pre-existing
  `.planning/state.json` modification. No gate note, profile document, tool or fixture commit was made.
- Tasks 2 and 3 not started (they follow Task 1's commit).

## Budget position

Compile 2 of 3 used; one compile left. Compile 3 needs an orchestrator decision.

## Options for the orchestrator (nothing applied)

1. **Accept the six-word refused set** (recommended if the owner agrees the stop rule's purpose is the form set): the
   cut, the three new forms and the counts are identical; amend 18-02's hard-coded refused words from four to six
   (adding the r30 variants of the two `rlwinm` words) and re-run 18-00 from the committed compile-2 outputs, which are
   preserved in `build-phase18/18-00-compile2/` (the pins must still come from a `--generate` run; a replayed
   `--generate` is not a new iteration only if the owner rules it a determinism replay, so confirm the budget reading
   first). This changes a pre-registered stop rule, so it is not mine to decide.
2. **Spend compile 3** on a source variant that keeps the register assignment of compile 1 (for example a differently
   shaped arming call sequence). It may still shift registers; it would be the last iteration.
3. Abandon the amendment and use the weaker alternative in 18-01-SUMMARY (not recommended: GUEST-02 would be vacuous).

## Deviations from Plan

None applied. The stop rule fired as written; no plan verify command was run (Task 1 stopped before its commit).

## Self-Check: PASSED (blocker report only)

- `git status --short` shows only the pre-existing `.planning/state.json` modification; fixtures restored.
- No commits claimed for plan work; this SUMMARY is the only artifact committed.
