# Resume note after Phase 14 (written 2026-11-25)

Phases 13 and 14 of milestone v0.5 are complete and verified locally (committed on `main`, nothing pushed).
Next: Phase 15 "XFB scanout, frame API and installed VI proof", then the milestone lifecycle
(audit, complete, cleanup).

Resume with: `/clear` then `/gsd-autonomous --from 15`.

Carry-forward for Phase 15 (all recorded in the phase artifacts):
- The FORM-02 gate is within-cut with zero margin on the total form bound: re-probe (`tools/probe_vi.py`) if the draft guest source changes at all. The pinned producer archive is cached outside the repo under the producer cache convention (re-acquire through `tools/producer.py` if missing).
- Public API names for Phase 15 are pre-decided in `.planning/research/v0.5-ADVERSARIAL.md` (`gc_query_video`, `gc_read_video`, `GC_BUFFER_TOO_SMALL`, `GC_NO_FRAME`, `GC_CAP_VIDEO` only on the VI profile).
- The field-end latch point exists in `src/vi.h` (`vi_boundary` field start); guest XFB misprogramming yields a flagged blank frame.
- Open advisory: re-measure `tools/bench.py` on an idle host before adding scanout work to the advance loop.
- Open review items IN-01..IN-06, IN-08, IN-09 (Phase 14) and IN-01..IN-06 (Phase 13) are cosmetic/tool-robustness.
- `.planning/state.json` is intentionally left modified by tooling and uncommitted; gsd `state.update-progress` skips because STATE names milestone v0.5 but ROADMAP has no milestone headings (pre-existing tool/layout mismatch).
