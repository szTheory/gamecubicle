---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "10"
subsystem: public-documents
tags: [docs, si, deviations, source-log, libfuturo, stage-18-draft]
status: complete
requires: ["18-08", "18-09"]
provides:
  - "docs/si-deviations.draft.md: draft of the stage 18 marker page (renamed to docs/si-deviations.md by 18-11)"
  - "docs/qualification.md ## SI qualification and ## SI limits"
  - "docs/libfuturo-fit.md ## Input contract gaps (dated, read-only)"
  - "README, homebrew-profile and homebrew-si-profile text for the three forms, the guest, the installed pad route and the evidence"
affects: [18-11]
key-files:
  created:
    - docs/si-deviations.draft.md
  modified:
    - docs/qualification.md
    - docs/libfuturo-fit.md
    - README.md
    - docs/homebrew-profile.md
    - docs/homebrew-si-profile.md
decisions:
  - "Source log re-fetched with curl on 2026-12-02 (digests recorded); Dolphin and YAGCD chapter 9 stay marked not re-fetched"
  - "The draft links to docs/si-deviations.md (the future marker name); links resolve at landing"
  - "No cost figure is written; the cold-cache limitation is stated qualitatively and the cold/warm gating rule is repeated"
actuals:
  tokens: 9400
  tasks: 2
  commits: 2
plan_head_before: e26aa9cfe1bb98572973a30f84bf6b2eb12b3fc2
plan_head_after: e1f4db3ea1ce467a1925761c9f7347075fbfd8c6
completed: 2026-12-02
requirements-completed: []  # PKG-03, ORACLE-02, DEBT-01 close with the 18-11 landing of stage 18 and the claim review
---

# Phase 18 Plan 10: Public documents draft Summary

All public prose for stage 18 is written and checked in a scratch root: the deviations page exists under a draft name, qualification, LibFuturo, README and the forms and SI profile documents carry the new sections, and `check.docs(root, landed + ['18'])` passes with the draft copied to the marker name while the real tree's `docs()`, `docs_controls()` and `si_reference.py --check-doc` also pass.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 | 6d26e89 | docs(18-10): SI deviations page draft with limits, project-defined table, source log and first-contact list |
| 2 | e1f4db3 | docs(18-10): SI qualification and limits, input contract gaps, forms, guest and pad route text |

## Source-reading log (what was fetched in this plan, and what was not)

Fetched with `curl` on 2026-12-02 (UTC, read-only public pages, no credentials; bytes kept in the session scratch directory, only digests and dates entered the documents):

| Source | Bytes | SHA-256 | Portion read | License status as recorded |
|--------|-------|---------|--------------|----------------------------|
| libogc `libogc/pad.c` (master) | 20,125 | db98a3f4f3578dc57db0f71c19549f842d36b44f290d17ce67f482ea01eec46f | searched for the first-contact names; init and reset paths read; not line by line | no per-file header (file starts with includes) |
| libogc `libogc/si.c` (master) | 17,601 | cff0fcbe3b5ea1351b7227bf48a42ef2e14065a31ddb373e5ec53af4fca5c190 | same | no per-file header |
| libogc repository license record and text | 4,477 | f990c1a0b59a9f19ffdfa91758b5eace03a03dff4e4bffc123d4dfe4f1ceea5f | whole record | name "Other", SPDX NOASSERTION; text quoted in the page ("as-is" grant with three restrictions); not characterized beyond the quote |
| libjoybus `LICENSE` (main) | 1,067 | d5412c78145dcb50a1ba29bbe3c1419b70b0378cd5e82a761d96e1c39f915754 | whole file | "MIT License", "Copyright (c) 2026 James Smith" |
| YAGCD chapter 5 | 549,780 (markup) | bba6982d206d4a1d567a656bb0fd4cc5005334c420944d207bad93cf9e20678f | research read the first 100,000 of 139,349 text characters (SI section present) with no terms found; this plan searched all fetched bytes for copyright, license and permission: no match | no terms found; absence is not a grant, facts only |

Not re-fetched, stated as such in the documents: Dolphin SI and VI files (read in research on 2026-12-01, GPL-2.0-or-later, facts only, never an expected-value source), YAGCD chapter 9 (recalled), the libogc motor sequence (recalled, not load-bearing), libjoybus header text (read earlier). First-contact items were confirmed against the fetched bytes: `_siReg[15] &= ~0x80000000` (SIEXILK, offset 0x3C), `_viReg[54]` bit 0 (16-bit index 54 = offset 0x6C) in `SI_SetSamplingRate`, `SYS_SetAlarm` and `SYS_Time` use, `IRQ_Request(IRQ_PI_SI, ...)` plus `__UnmaskIrq`, `SI_GetType` for four channels, and `0x800030e3` in `pad.c`.

## Project-defined table (as written on the deviations page)

Eleven rows, each labeled spec-derived, hardware-unverified (the phrase occurs 13 times on the page): first poll offset and cadence, RDST polarity, INBUF lock, origin, ID third byte, click threshold, NOREP timeout, transfer latency, motor decode, poll enable, register reset. The limits table states: no interrupts, audio, GX/EFB, PAL, hardware timing, transfer latency, TSTART never busy, libogc `PAD_Init`, other devices and controller hardware. The page also records the 2026-12-02 SEAM-02 gate amendment (OUTBUF arming fix, compile 2 of 3, six refused words that are register variants of the same three forms) and that the guest source keeps its "draft, not admitted" header comment because it is byte-identical to the decided source.

## LibFuturo observation

Read-only, dated 2026-12-02, of the committed public header at 4177a43 (commit date 2026-11-23), read through `git show` (the sibling working tree was not touched, and its dirty state is irrelevant to the committed header). Gaps recorded: no analog axes, no analog triggers with independent clicks, no four-port identity (bit layouts use two ports of eight bits), no disconnect state, no rumble output, video formats GRAY8/RGB24/INDEX8 with no YUYV, and input sampled at advance start only. No sibling path and no current-version claim. The earlier 2026-11-25 note and the frame phrase gate are unchanged.

## Documents changed

- docs/si-deviations.draft.md (new, 118 lines): four enrolled headings, four phrases, limits and project-defined tables, source log, first-contact list, v0.7 commitment.
- docs/qualification.md: `## SI qualification`, `## SI limits` (with the cold-cache limitation: warm-cache gating on at least five interleaved runs, cold and serial runs reported and not gated, no figure); the Scope bullet that said "native evidence only (no installed consumer route)" was corrected.
- docs/libfuturo-fit.md: `## Input contract gaps`.
- README.md: Evidence limits (the stale "no installed consumer route for pads exists yet" replaced by the forms, guest and `--pad` route), the `--pad` command line and the 2556-byte reader cap.
- docs/homebrew-profile.md: `### Forms of the compiled SI guest` (bclr BO 12, rlwimi, stwux with refusals) and the limits sentence that listed SI among absent features narrowed to "beyond the project-defined homebrew-si-1 register file and pad route".
- docs/homebrew-si-profile.md: a `### Admitted guest, installed route and canonical campaign` block in the verification inventory, stale "planned for a later phase" wording removed, Sources lines updated with the 2026-12-02 retrieval facts and quoted license text.

## Verification (newly executed)

- Task 1 verify exit 0 as written; Task 2 verify exit 0 as written (bash), including the scratch stage 18 check, `SI_REF_DOC_PASS conflicts=15`, the no-host-path and no-.planning grep over docs, README and header, the false-phrase count 0 and the receipt freshness check.
- Scratch negative controls (run, not committed): removing `## Input contract gaps` from the scratch libfuturo document fails `docs` with "missing documented boundary in docs/libfuturo-fit.md"; removing a phrase from the scratch qualification fails with the same message for that file; the unmodified scratch passes.
- Background normal canonical lane (one run, after the last doc edit): rc 0, receipt build-phase18/18-10-t2-normal.json (copy of build/check-report.json): `status passed`, `sanitizers false`, `si_stages_landed [16a, 16b, 17, 18g, 18m]`, pin file equal to those five; total about 20 s wall (user 21 s), host load average 8.1 at the end. This is a single run, reported and not a cost sample.
- `forms_reference.py --check` prints `FORMS_REF_PASS vectors=275 tags=902`; `si_reference.py --check tests/si_guest_api.c` prints `SI_REF_PASS vectors=1 tags=792`.

## Deviations from Plan

None - plan executed as written. Notes: (1) the deviations page and the qualification and profile text link to `docs/si-deviations.md`, which does not exist until 18-11 renames the draft; no docs gate follows markdown links, so the real tree is unaffected and the links resolve at landing. (2) The plan's verify for Task 1 uses the keyword "first poll", so the table row reads "First poll offset and cadence" (a hyphenated form fails the check); caught before the commit. (3) Mutant outcomes and cost numbers are not written; 18-11 fills measured numbers from the 18-08 and 18-09 receipts per Decision 4.

## Known Stubs

None.

## Threat Flags

None. No new network, file or auth surface; text only. T-18-33 (over-claim): the enrolled headings and phrases checked in the real tree and a scratch stage 18 root, every single-source item labeled; T-18-34: grep for host paths and `.planning` over docs, README and header returned nothing, and the LibFuturo section names no sibling path; T-18-35: license text quoted, retrieval date, digest and portion recorded, unfetched sources marked.

## Self-Check: PASSED

- docs/si-deviations.draft.md present; docs/si-deviations.md absent (stage 18 not landed); commits 6d26e89 and e1f4db3 are ancestors of HEAD; `git rev-list --count e26aa9c..HEAD` is 2 at SUMMARY time.
- Both task verify commands exit 0.
