---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "00"
subsystem: guest
tags: [si, guest-source, reprobe, gate-amendment, seam-02]
status: complete
requires: []
provides:
  - "amended deciding guest source that arms every port before SIPOLL (compile 2 of 3, within-cut)"
  - "SEAM-02 pins bound to the compile-2 source, report and ELF"
key-files:
  created: []
  modified:
    - fixtures/si-probe/si_guest.c
    - fixtures/si-probe/probe-report.json
    - fixtures/si-probe/probe.elf
    - .planning/phases/16-probe-device-seam-and-si-register-file/16-GATE-DECISION.md
    - docs/homebrew-si-profile.md
decisions:
  - "Reuse the preserved compile-2 bytes; no regeneration (compile 2 consumed, one compile left)"
  - "Six-word refused set accepted under the relaxed stop rule (CONTEXT Amendment, execution finding 2)"
  - "Outcome class stays within-cut"
actuals:
  tokens: 30000
  tasks: 3
  commits: 2
plan_head_before: efcbdd664db59429382fc66730252b5876293492
plan_head_after: ddef6c792ce67edf8ecc07eef140cce64fd42d11
completed: 2026-12-02
---

# Phase 18 Plan 00: Guest arming fix and re-probe Summary

The deciding SI guest now writes the zero-motor poll command to each port's output register before storing the poll word, so the Phase 18 tape can drive it. The preserved compile-2 report and ELF were copied (not regenerated), are within the cut with the same three new forms, and the SEAM-02 pins and a dated amendment bind them.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 | 50bb4070463e9ef2c44aa08ff80a23558515822f | fix(18-00): arm OUTBUF before SIPOLL in the SI guest draft and adopt re-probe compile 2 of 3 |
| 2 | ddef6c792ce67edf8ecc07eef140cce64fd42d11 | docs(18-00): amend SEAM-02 gate decision for the OUTBUF arming re-probe |

Task 3 is evidence only (no commit). Commit 1 is a strict ancestor of commit 2; both are after freezing commit aca7212.

## Compile-2 evidence (newly executed)

| Item | Compile 1 | Compile 2 (deciding) |
|------|-----------|----------------------|
| si_guest.c sha256 | 210bc3e541747c55e67dc6989866959b3e6878aa5ec697242984aba2fed8eb60 | 829bfe20a5a527b9d504775a4b0a70e14a686bd5d1c168d33d1371eef1eb7849 |
| probe.elf sha256 | 7f21adc3bc2ce20c044ee6bff976f3b66884ae6843d0018baaa093e841d8008b | 8b866709c3c75076d06c7fff2fe4194166f592ef88f54dc964dd2fa464e8ede8 |
| probe-report.json sha256 | fa67cbc886408589455a373d10a18eea1392076d7b28a93c6947a6d1edc81113 | d4a2161611a6a2cdf41e5e1553885ff576b215599985b72d5788a02f2cc8ad9f |
| cut verdict | within-cut | within-cut, no failed bound |
| new forms | 19/16.lk0.bo12, 20.rc0, 31/183.rc0 | same three |
| new_form_count / semantic | 3 / 3 | 3 / 3 |
| margins | semantic=2 total=3 | semantic=2 total=3 |
| text_words | 348 | 357 |
| memory census (8-bit ld/st, 16-bit ld/st, 32-bit ld/st) | 0/0, 0/9, 22/89 | unchanged |
| rlwimi words (20.rc0) | 2 | 4 |

Refused words: compile 1 had 0x4d820020, 0x53a30774, 0x53a307b6, 0x7c83396e. Compile 2 has six: those four plus 0x53c30774 and 0x53c307b6. The extra two are the rS r30 variants of the two rlwimi words (register allocation shift). Each equals a compile-1 refused word with the same `decode` key after clearing rS and rA (primaries 20 and 21) or rS, rA and rB (primary 31), so the relaxed stop rule is met. The frozen region of tools/probe_si.py is unchanged and the report's counting_rule_sha256 equals it.

## Lane and replay results

- Preserved-file digests matched Decision 2 before the copy.
- `--check`: PROBE_SI_CHECK_PASS, zero producer invocations, forms verified offline. `--self-test`: 19 cases.
- Rebuild replay (`--rebuild` with the pinned archive, a determinism check, not an iteration): PROBE_SI_REBUILD_PASS, within-cut, 2 producer invocations, report sha256 d4a21616..., stderr empty, nothing rewritten. About 8.5 s wall.
- Normal lane after commit 1 (receipt build-phase18/18-00-t1-normal.json, 12.2 s) and after commit 2 (18-00-t3-normal.json, 12.1 s): passed, stages [16a, 16b, 17], probe_si within-cut, 19 self-test cases.
- Sanitizer lane on the final tree (18-00-t3-sanitizers.json, 10.3 s): passed, same stages and probe_si values.
- Host load average during runs 5.3 to 7.5.

## Budget position

Compile 2 of 3 was consumed by the first attempt; its preserved outputs were copied after digest checks. One compile left. No further compile ran in this plan. No `--generate` run.

## Deviations from Plan

None. All three automated verify commands passed as written (Task 1 and Task 2 verify run after their commits; Task 2's verify necessarily fails before the commit, as designed).

## First attempt (blocked, superseded)

The first 18-00 attempt ran compile 2 through `--generate`, found the refused set grew from four to six words, and stopped at the original Decision 3 stop rule without committing, restoring fixtures with `git checkout -- fixtures/si-probe`. Its outputs were preserved in build-phase18/18-00-compile2/. The orchestrator then accepted the six-word set (CONTEXT Amendment, execution finding 2) and patched plans 18-00 and 18-02; this attempt executed the patched plan from those preserved bytes.

## Known Stubs

None.

## Threat Flags

None.

## Self-Check: PASSED

- fixtures/si-probe/si_guest.c, probe.elf, probe-report.json match the compile-2 digests; commits 50bb407 and ddef6c7 are ancestors of HEAD.
- Both automated verifies of Tasks 1 and 2 and Task 3 exit 0.
