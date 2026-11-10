# Continue — v0.4 local work in progress

## Current objective and authority

The owner selected the **Compiler-built software framebuffer** milestone and
authorized local implementation, verification, reviews, fixes, and closeout for
Phases 10–12. Publication, release, physical testing, and a later milestone remain
separate decisions. Follow `AGENTS.md` and `.planning/AUTONOMY.md`; no repeated
scope approval is needed for the selected work.

## Current position

Phase 10 Plan 10-01 and Plan 10-02 have execution summaries and current automated
evidence. The normal and actual ASan/UBSan canonical commands passed all eight
CTest targets. Normal standalone package proof retained exactly two consumer
builds. Explicit isolated producer replay reproduced the admitted 1080-byte ELF
exactly, and offline checks recorded zero guest producer invocations.

**Phase 10 is awaiting parent reviews and has not been marked complete.** The
parent executor is next: run code, security, and goal-backward reviews, apply any
bounded in-scope fixes and retests, then update phase status and advance. No user
action is required for that local review work.

## Remaining selected work

1. **Finish Phase 10 review and closeout.** Use the current Plan 10-01 and
   [Plan 10-02 summary](phases/10-compiled-surface-tracer/10-02-SUMMARY.md).
   Preserve the exact admitted product and offline/replay separation. Do not infer
   hardware video, retail boot, device, general ABI, or publication qualification.
2. **Phase 11 — State and failure integrity.** Add the planned exhaustive state,
   continuation/reset, instruction-edge, refusal-postcondition, malformed-input,
   fixture/admission, and current-report campaigns. Keep the useful native,
   normal/sanitizer, and package evidence already established.
3. **Phase 12 — Installed host output and qualification.** Extend actual installed
   and relocated consumers for the admitted surface and host PGM output, then
   produce offline qualification evidence. Keep hardware and other-host claims
   separate from the evidence actually run.
4. **Local milestone closeout.** After all three phases and required audits pass,
   update milestone requirements, roadmap, state, lessons, and local artifacts.
   Do not publish, release, provision remote CI, or select a later milestone
   without its separate authority.

## Evidence and limits to retain

- Plan 10-02's current reports include nine native surface cases, six named
  representative controls, and complete source/artifact/report fingerprints.
  The package proof records exactly two consumer builds and zero producer builds.
- The replay receipt records the verified archive/compiler identities and exact
  product hash, without a local archive path. Replay is explicit; normal,
  sanitizer, and package regression remain offline and cannot auto-admit bytes.
- Phase 11 owns exhaustive failure and mutation matrices. Phase 12 owns installed
  surface/PGM behavior. No plan here establishes physical GameCube accuracy,
  VI/GX rendering, retail compatibility, rights to redistribute, or publication
  readiness.
- Do not inherit sibling-project licensing, release status, or private files.
  No remote/provider is configured; report hosted CI as unavailable rather than
  provisioning or publishing.
