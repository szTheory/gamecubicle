# v0.5 audit cleanup report

Scope: small, low-risk fixes from the post-integration milestone audit. Applied on `main`. No edits to
`tools/check.py`, `fixtures/original-sum.json` or any admission; no new `--admit`; `.planning/state.json`
left modified and uncommitted (tool-managed).

## Commits

| Commit | Subject | Fix items |
|--------|---------|-----------|
| 7775b00 | docs(v0.5): correct stale allocation counts and exported-symbol count | 1, 2, 3 |
| 9700a4c | fix(v0.5): list build_vi.py import and report inputs as generate-command dependencies | 4 |
| 68c27f6 | docs(v0.5): reword public artifacts to be self-contained | 5 |
| 6a01304 | fix(v0.5): drop unused names and complete GC_NO_FRAME header comment | 6 |

## What changed

1. `docs/homebrew-profile.md`: "four private allocation cases" is now eight (matches `ALLOCATION_REQUIRED`
   in `tools/check.py`); "three per homebrew constructor" is now three per flat constructor and four per
   `homebrew-vi-1` constructor (adds the field-end latch buffer); "these four named active cases" is now
   eight.
2. `docs/homebrew-vi-profile.md`: the `alloc_ex_constructor` sweep is 1 to 3 on the flat profile and 1 to 4
   on `homebrew-vi-1` (confirmed against `tests/allocation_api.c`, `attempts = pi ? 4 : 3`).
3. `docs/qualification.md`: "exactly two new symbols" is now four against v0.4 (`gc_create_homebrew_ex`,
   `gc_read_guest_time`, `gc_query_video`, `gc_read_video`), confirmed by diffing the `gsd/v0.4` header
   against the current one.
4. `CMakeLists.txt`: `tools/probe_vi.py`, `tools/build_surface.py` and `fixtures/vi-probe/probe-report.json`
   added to the `DEPENDS` of the `build_vi.py --generate` command. A scratch configure plus
   `--target video_api` build generated `vi.elf` and `vi_fixture.h` and linked the test.
5. Self-containment, wording only (no tagged literal, `ref:` tag or behavior changed):
   - `tools/video_reference.py`: `CONTEXT [Latch semantics]` and `RESEARCH R1 and R2` now cite
     `docs/homebrew-vi-profile.md`; "Phase 15" dropped from the module docstring.
   - `tests/video_api.c` header: describes the real arrangement (most programs hand-assembled; the
     `video_guest_oracle` case runs the compiled guest through the generated `vi_fixture.h`, built offline
     without the producer); "added by a later plan of this phase" removed.
   - `tools/probe_vi.py`: "plan 13-02" now "the probe design"; the docstring claim "not referenced by
     tools/check.py, CMakeLists.txt or CI" was already false and is replaced by an accurate statement.
   - `tools/time_reference.py`: `[ASSUMED A2]` removed; "the plan states" now "the model relies on".
   - `docs/homebrew-profile.md`: "Phase 13 gate decision / success criterion 4" restated as the scanout cut
     gate decision (citing `fixtures/vi-probe/probe-report.json`) and the rule that each required form is
     independently verified when first admitted.
   - `docs/homebrew-vi-profile.md`: "in this phase" became "in this profile" (four places).
   - Reference tools unchanged in output: `video_reference.py --check tests/video_api.c` prints
     `VID_REF_PASS vectors=84 tags=223`; `time_reference.py --check` prints `TIME_REF_PASS vectors=174
     tags=268`; self-tests also pass; `probe_vi.py --check`/`--self-test` and `build_vi.py --check`/
     `--self-test` pass.
6. Removed unused `import os` (`tools/build_vi.py`) and unused `EDGE_LO`, `MAX`, `MIB`
   (`tools/video_reference.py`; `MAX` was also a bare string elsewhere, which is unaffected). `GC_NO_FRAME`
   header comment now says "no field end since create, reset or a successful image replacement"
   (comment only).

## Lane results (run after all edits)

- `python3 tools/check.py --build-dir build`: exit 0, 11/11 CTest, all stages PASS.
- `python3 tools/check.py --build-dir build-sanitizers --sanitizers`: exit 0, all stages PASS including
  the actual ASan+UBSan compile/link and full native execution.

## Accepted residual debt (not fixed)

- `docs/libfuturo-fit.md` is not mechanically phrase-gated.
- Phase 13 tool self-tests (`tools/producer.py`, `tools/probe_vi.py`) are not canonical stages.
- The sanitizer-lane cost margin is thin.
- The installed consumer does not call `gc_read_guest_time`.
- Other phase and requirement-ID mentions remain in public files outside the audit list (for example
  `docs/synthetic-profile.md`, `docs/qualification.md`, `tests/forms_api.c`, `tools/forms_reference.py`,
  `tools/build_vi.py`, `fixtures/vi-probe/vi_guest.c`, the `VI-03, FRAME-01, FRAME-02` header tag in
  `tests/video_api.c`, and the `INTERPRETER_AT_PHASE_START` identifier in `tools/probe_vi.py`). They are
  historical-evidence wording rather than planning-file locators and were left alone to keep this cleanup
  comment-only and within the listed scope.
