---
phase: 13-seams-benchmark-and-measured-forms
fixed_at: 2026-11-24T04:22:22Z
review_path: .planning/phases/13-seams-benchmark-and-measured-forms/13-REVIEW.md
iteration: 1
findings_in_scope: 5
fixed: 5
skipped: 0
status: all_fixed
---

# Phase 13: Code Review Fix Report

**Fixed at:** 2026-11-24T04:22:22Z
**Source review:** `.planning/phases/13-seams-benchmark-and-measured-forms/13-REVIEW.md`
**Iteration:** 1

**Summary:**
- Findings in scope: 5 (WR-01 through WR-05; Info findings IN-01 through IN-06 were out of scope for `critical_warning`)
- Fixed: 5
- Skipped: 0

All five fixes are local commits on `main`, one per finding. Nothing was pushed. `src/machine.c`,
`tools/build_surface.py`, `tools/build_compiled.py` and the frozen constants, counting rule and
interpreter rule table in `tools/probe_vi.py` were not modified. Edits were made in the main checkout
because `workflow.use_worktrees` is `false`. The pre-existing uncommitted change to `.planning/state.json`
was left alone and is not part of any fix commit.

## Fixed Issues

### WR-01: Repository-containment guards are bypassed by a case-variant path on case-insensitive volumes

**Status:** fixed: requires human verification (logic change to a guard condition; verified by mutation, see below)
**Files modified:** `tools/producer.py`, `tools/bench.py`
**Commit:** f4cb506
**Applied fix:** `check_destination` (producer) and `json_out_allowed` (bench) now call a small
`below_root` helper that walks the resolved path's deepest existing ancestor and compares
`st_dev`/`st_ino` with the repository root via `os.path.samestat`, instead of comparing realpath
strings. The helper is copied into `bench.py` rather than imported, so bench stays standalone. For
`json_out_allowed` the relative components now come from the same walk, so `build/` and `build-*/`
remain the only permitted in-repository destinations; a differently cased `Build/` is refused, which
is the fail-closed direction.
**Self-tests added:**
- producer: `destination_inside_repo_symlink_alias` (always runs) and
  `destination_inside_repo_case_variant` (runs only where the volume maps a case-swapped spelling of the
  repository to the same directory; otherwise it prints `PRODUCER_CASE_SKIPPED` to stderr and the expected
  count drops by one rather than silently counting a pass).
- bench: case 5 (symlink alias plus the permitted-destination matrix) and case 6 (case variant, counted only
  where it can be built).
**Verification:** Scratch copies with the old string-prefix guard restored fail the new cases on this
case-insensitive volume (`destination_inside_repo_case_variant` observed `PRODUCER_VERIFY_PASS`; bench
reported `case-variant repository json-out was allowed`). On a case-sensitive volume only the symlink alias
runs, and that alias would also be caught by the old guard, so the case-variant control proves nothing there.

### WR-02: `reduce_paths` leaks the first component of any path containing whitespace into the public report

**Status:** fixed: requires human verification (algorithm change; verified by reproduction and mutation)
**Files modified:** `tools/probe_vi.py`
**Commit:** e012613
**Applied fix:** `reduce_paths(line, private=())` substitutes the known private directories literally
first (longest first, spaces included). Those are the work and build directories, the fixture directory, the
repository root, the home directory and the temp directory, each as given and fully resolved, built by the new
`private_directories()` in `producer_build`. After that, any absolute path that is still present returns
`link failed (diagnostic withheld: path-like text)`. Relative paths are reduced to their basename, and any
remaining slash also withholds. `first_error_line` passes the set through.
**Deviation from the review's suggested code:** the suggestion's final `'/' in line` test is almost vacuous,
because the pattern step that precedes it removes every slash. This version withholds before pattern reduction,
so an absolute path the caller did not name is withheld instead of being guessed at across a space. This is a
behavior change: an unnamed absolute path is now withheld, where it was previously reduced to its basename. All
paths in this build live under the named directories, so the real diagnostic is unaffected. The existing
`diagnostic_paths_reduced` case now names its directory.
**Self-test added:** `diagnostic_spaced_paths_fail_closed` (self-test is now 13 cases).
**Verification:** The old function returns `Jane start.s` for the review's reproduction and fails the new case.
The new function returns `ld.lld: error: cannot open start.s: No such file` with the directories known and the
withheld marker without them. `probe_vi.py --check` is unchanged, with `report_sha256` `2cae72ac...` before
and after.

### WR-03: Compiler environment is a denylist; `ZIG_LIB_DIR` and other ambient variables reach the "authenticated" compiler

**Status:** fixed
**Files modified:** `tools/producer.py`
**Commit:** db01bee
**Applied fix:** `compiler_environment(work)` no longer reads `os.environ`. It returns exactly `PATH`,
`LC_ALL=C` and run-private `HOME`, `TMPDIR`, `ZIG_GLOBAL_CACHE_DIR` and `ZIG_LOCAL_CACHE_DIR` (the isolated
cache behaviour is kept). `HOME` and `TMPDIR` directories are created under the run's work directory. The
now-unused `SCRUBBED_NAMES` constant was removed. `ZIG_LIB_DIR`, `ZIG_LIBC`, `DYLD_*`, `LD_*`, `LANG` and `LC_*`
no longer pass through. The review's follow-up to change `tools/build_surface.py` was deliberately not done,
because admission digests bind that file and `tools/build_compiled.py`.
**Self-test added:** `compiler_environment_allowlist` plants hostile ambient variables, checks the returned
names and values, and runs `/usr/bin/env` under the result to check what a child process actually sees.
**Verification:**
- A real offline rebuild from the pinned, already-acquired archive reproduces the committed ELF and report
  (`PROBE_REBUILD_PASS`, `report_sha256` `2cae72ac...`) with the new environment, and also with hostile
  `ZIG_LIB_DIR`, `ZIG_LIBC`, `DYLD_LIBRARY_PATH` and `LANG` set in the ambient environment.
- Restoring the old denylist fails the new case.

### WR-04: `producer.py --self-test` leaves several supply-chain guards with no negative control

**Status:** fixed
**Files modified:** `tools/producer.py`
**Commit:** b97c521
**Applied fix:** Seventeen offline cases added through the existing seams, with no network. The table grows from
22 to 42 cases, or 41 on a case-sensitive volume.
- `wrong_compiler_sha`
- `tar_total_size_limit`: the boundary must pass and one byte less must refuse, so `<` versus `<=` is pinned.
  `extract_toolchain` gained an optional `total_limit` argument, with an unchanged default, so no 600 MiB
  archive is needed.
- `fetch_final_url_not_https`, `fetch_final_url_off_domain`, `fetch_final_url_suffix_lookalike`,
  `fetch_final_url_embedded_host`, `fetch_network_error`, `fetch_body_over_cap` and `fetch_incomplete_body`,
  driven by a `FakeResponse`/`FakeOpener` pair. The last asserts `PRODUCER_DIAG: incomplete body` was emitted.
- `redirect_handler_off_domain` and `redirect_handler_downgrade`, calling `PinnedRedirects.redirect_request`.
- `acquire_oversized_sidecar`: a structurally valid sidecar of exactly `SIDECAR_CAP` bytes (unsigned
  untrusted-comment padding), so only the cap check can refuse it.
- `acquire_tampered_archive_cleanup` and `acquire_partial_exists_refused`: a racing `<sidecar>.partial` makes
  `O_EXCL` fail after the archive `.partial` was written. Both assert that no `.partial` files and no created
  directories are left.
- Positive controls `fetch_offline_roundtrip`, `redirect_handler_roundtrip` and `acquire_offline_roundtrip`
  (which also pins the fetch caps, file modes and contents) keep the refusals from passing for the wrong reason.
**Case-count references:** the only hard-coded count was the tool's own inventory check, now
`SELFTEST_CASES = 42`. No committed doc or tool references "22 cases". Historical PLAN/SUMMARY files were left
alone.
**Verification:** A scratch sweep deleted or weakened each named guard in a copy of `producer.py` and re-ran
the self-test: 19 of 19 mutants killed. It covered the compiler hash, total cap removed and `<`, redirect pin,
the `final_check` call, host suffix removed and dot dropped, scheme check, incomplete-body refusal, read cap,
sidecar cap removed and `<=`, `O_EXCL`, `.partial` cleanup, created-directory cleanup, both fetch caps, the
allowlist reverted and the containment reverted. The first sweep had two survivors (the `<` boundary and the
sidecar cap), caused by markers that coincided with other refusals. Both controls were tightened and re-swept
before the commit.

### WR-05: The independent ISA derivation is not enforced by any gate

**Status:** fixed (preferred route taken: a canonical stage, not the documentation-only fallback)
**Files modified:** `tools/check.py`, `tools/forms_reference.py` (header comment only), `docs/qualification.md`,
`docs/homebrew-profile.md`, `fixtures/original-sum.json`
**Commit:** 16a0cc6
**Applied fix:** `tools/check.py` gains `forms_reference_stage()`, run once per lane right after the cheap
documentation checks and before CMake configure. It runs `python3 -I tools/forms_reference.py --check
tests/forms_api.c` and `--self-test` and requires exit 0, empty stderr and exactly one non-zero pass line.
`forms_reference_controls()` proves the stage refuses a validator-level zero-vector pass, empty output, stderr
noise, a nonzero exit, extra output and the wrong pass line. It also runs real mutations: a flipped tagged
literal must yield `FORMS_REF_MISMATCH`, a dropped tag `FORMS_REF_MISSING`, and an absent script must be
refused. The receipt gains `forms_reference` (check vectors and tags, self-test cases and known answers) and
`timings.forms_reference_seconds`. No code or test in the repository compares receipts across lanes, so the
added key breaks nothing. The stage runs in both lanes for a uniform receipt and costs about 0.2 s each
(measured 0.200 s normal, 0.187 s sanitizers).
**Re-admission:** `python3 tools/check.py --admit`. The diff is exactly one line, `source_sha256`
(`fa633dc4...` to `5b5c4520...`); no `reference_tools` field changed.
**Docs:** `docs/qualification.md` (evidence inventory row and the Reproduction paragraph),
`docs/homebrew-profile.md` and the `tools/forms_reference.py` header no longer say the script is outside the
gate. The wording is non-numeric about duration ("a fraction of a second").
**Verification:** Pointing the stage at a copy of `tests/forms_api.c` with one flipped literal makes it fail
with `FORMS_REF_MISMATCH lhz_zext_hi.word ...`. Pointing it at an absent script makes it fail. Both gates pass
with the stage in place.
**Not done, by scope:** only `forms_reference.py` was enrolled. `probe_vi.py --check`, `producer.py --self-test`
and `bench.py --self-test` remain manual local tools. The producer needs OpenSSL 3 and is documented as
never a CI dependency. `probe_vi.py --check` (about 0.05 s) could be added later in the same way if wanted.

## Skipped Issues

None. All in-scope findings were fixed.

## Verification Summary

All of the following ran in the main checkout (no worktree) on the final tree, after the last edit:

| Check | Real output |
|---|---|
| `python3 tools/check.py --build-dir build` | exit 0; `100% tests passed out of 9`; all nine `PASS:` lines including `PASS: independent ISA re-derivation of every tagged forms_api literal with changed-literal, missing-tag and missing-script controls` |
| `python3 tools/check.py --build-dir build-sanitizers --sanitizers` | exit 0; `100% tests passed out of 9`; `PASS: actual ASan+UBSan compile/link and full native execution` |
| Both gates, wall clock | about 20 s total |
| `python3 -I tools/producer.py --self-test` | `PRODUCER_SELFTEST_PASS cases=42` |
| `python3 -I tools/probe_vi.py --self-test` | `PROBE_SELFTEST_PASS cases=13` |
| `python3 -I tools/probe_vi.py --check` | `PROBE_CHECK_PASS {... "cut_verdict": "within-cut", ... "new_form_count": 12, "new_form_count_semantic": 9, "report_sha256": "2cae72ac..."}` (committed report unchanged) |
| `python3 -I tools/bench.py --self-test` | `BENCH_SELFTEST_PASS cases=6` |
| `python3 -I tools/forms_reference.py --check tests/forms_api.c` | `FORMS_REF_PASS vectors=224 tags=651` |
| `python3 -I tools/forms_reference.py --self-test` | `FORMS_REF_SELFTEST_PASS cases=4 known_answers=13` |
| `python3 -I tools/probe_vi.py --rebuild --archive <pinned archive>` | `PROBE_REBUILD_PASS ... "report_sha256": "2cae72ac..."`, run from the local producer cache with no network |

Counts that depend on the volume: on a case-sensitive volume producer prints `cases=41` and bench `cases=5`,
each with a stderr `..._SKIPPED` note for the case-variant control.

A scan of every added line in `tools/`, `docs/` and `fixtures/` for personal, temporary-directory and
local-tool paths found none. The fictional `Jane Doe` path in the new probe self-test is a placeholder.

## Residual and follow-up notes

- WR-03 follow-up (review suggestion): `tools/build_surface.py` and `tools/build_compiled.py` still use their
  own denylist environments. Changing them touches admitted tools and may require re-recording their replay
  evidence, so it needs an explicit decision.
- The WR-01 case-variant control only has teeth on a case-insensitive volume, such as the maintainers' macOS.
- Info findings IN-01 through IN-06 remain open as out of scope. The IN-02 "forty" wording sits in the two
  doc lines edited for WR-05 and was deliberately left unchanged. IN-03's `import os` finding in `probe_vi.py`
  is moot, because WR-02 now uses it.

---

_Fixed: 2026-11-24T04:22:22Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
