---
phase: 13-seams-benchmark-and-measured-forms
reviewed: 2026-11-24T04:07:00Z
depth: standard
files_reviewed: 17
files_reviewed_list:
  - CMakeLists.txt
  - docs/homebrew-profile.md
  - docs/qualification.md
  - fixtures/original-sum.json
  - fixtures/vi-probe/link.ld
  - fixtures/vi-probe/probe-report.json
  - fixtures/vi-probe/start.s
  - fixtures/vi-probe/vi_guest.c
  - src/machine.c
  - tests/forms_api.c
  - tools/bench.py
  - tools/bench_advance.c
  - tools/check.py
  - tools/forms_reference.py
  - tools/package_check.py
  - tools/probe_vi.py
  - tools/producer.py
findings:
  critical: 0
  warning: 5
  info: 6
  total: 11
  necessity: 0
status: issues_found
---

# Phase 13: Code Review Report

**Reviewed:** 2026-11-24T04:07:00Z
**Depth:** standard
**Files Reviewed:** 17 (`fixtures/vi-probe/probe.elf` skipped as generated; it was only decoded)
**Status:** issues_found

## Summary

No Critical findings. The core change (`src/machine.c`) is correct and memory-safe as submitted.
The five Warnings are guard and test-strength defects in the Python tooling. The Infos are
documentation and code-quality drift.

What was verified by execution, not just reading (all scratch work lived outside the repository;
nothing in the tree was modified):

- `tests/forms_api.c` built with `-Wall -Wextra -Wpedantic -Werror` and ASan+UBSan passes (12 cases,
  about 0.8 s). `--wrong-result` exits 42 with exactly the string `tools/check.py` expects.
- A differential run of 29,993 random instruction words (the twelve new forms plus random reserved-bit
  flips, interesting and random register values, random CR) against `tools/forms_reference.py::execute`
  gave 0 mismatches in outcome, GPR0-7, CR and the memory window around the effective address.
- 60,000 random-word, random-register runs of `step()` under ASan+UBSan produced no report.
  This covered alignment, wraparound near 0xFFFFFFFF and the RAM edges.
- A 31-mutant sweep of `src/machine.c` against `forms_api`: every mutant that changes reachable behavior
  of the new forms was killed. The four survivors are the dead `lwzx` Rc test (IN-01), a CR0 SO-bit mask
  mutant that is unobservable because no instruction can set SO, a no-op rewrite, and a `lwz` mutant outside
  this target's scope (the existing `lwz` is covered by other tests).
- All 105 text words of `fixtures/vi-probe/probe.elf` run through the current interpreter. Only the two
  time-base words (`0x7c0c42a6`, `0x7fcc42a6`) are refused, matching the report and the docs.
- `probe_vi.py --check/--self-test`, `forms_reference.py --check/--self-test`, `producer.py --self-test`
  (OpenSSL 3.6) and `bench.py --self-test` all pass. The committed artifacts contain no local paths.
- `tools/check.py` hash `fa633dc4...` matches `fixtures/original-sum.json:5`. **Any fix that edits
  `tools/check.py` must re-admit `source_sha256` in `fixtures/original-sum.json`.**

## Warnings

### WR-01: Repository-containment guards are bypassed by a case-variant path on case-insensitive volumes

**File:** `tools/producer.py:206-213` (also `tools/bench.py:68-75`)
**Issue:** `check_destination` decides "inside the repository" with
`os.path.realpath(dest).startswith(realpath(ROOT) + os.sep)`. `realpath` does not canonicalize case on
macOS APFS, which is the maintainers' platform and is case-insensitive by default. Reproduced on this
checkout: `check_destination('/Users/<home>/Projects/gamecubicle/build/zz-never-created')` (capital `P`,
resolving to the same directory) returns the path instead of raising `destination inside repository`.
`acquire` then writes the 54 MB archive and sidecar inside the working tree. The plan lists this guard as
the mitigation for T-13-11 (the archive must not be committed). `json_out_allowed` in `bench.py` has the same
flaw: a case-variant path inside the repository is classed "outside the repository" and is allowed. The
self-test only exercises the exact-case path (`destination_inside_repo`).
**Fix:** Compare filesystem identity, not strings. Walk the deepest existing ancestor and test it
against the repo root with `os.path.samestat`.

```python
def inside_repo(path, root):
    probe = os.path.realpath(path)
    while not os.path.lexists(probe):
        probe = os.path.dirname(probe)
    root_stat = os.stat(root)
    while True:
        if os.path.samestat(os.stat(probe), root_stat):
            return True
        parent = os.path.dirname(probe)
        if parent == probe:
            return False
        probe = parent
```

Use it in both `check_destination` and `json_out_allowed`. Add a self-test case that feeds a
case-flipped `ROOT` (skip it only when the volume is case-sensitive).

### WR-02: `reduce_paths` leaks the first component of any path containing whitespace into the public report

**File:** `tools/probe_vi.py:457-460` (consumer at `:463-466`, written to `link_diagnostic` at `:398`)
**Issue:** The path-stripping regex `[^\s'\"():;,]*/([^\s'\"():;,/]+)` cannot match across a space, so a
path with a space is split and part of it survives. Reproduced:
`reduce_paths("ld.lld: error: cannot open /Users/Jane Doe/tmp/gamecubicle-probe-ab12/build/start.s: No such file")`
returns `'ld.lld: error: cannot open Jane start.s: No such file'`. `link_diagnostic` is serialized into
the committed `fixtures/vi-probe/probe-report.json`, and AGENTS.md forbids personal paths in public
artifacts. The leak only fires on a link failure under a temp or home directory containing a space. The
one self-test case (`diagnostic_paths_reduced`) uses a space-free path, so the control cannot see this.
**Fix:** Do not rely on pattern-stripping to be a privacy control. Substitute the known directories
literally first, then fail closed:

```python
def reduce_paths(line, private=()):
    for prefix in sorted(set(map(str, private)), key=len, reverse=True):
        line = line.replace(prefix + '/', '').replace(prefix, '<dir>')
    line = re.sub(r"[^\s'\"():;,]*/([^\s'\"():;,/]+)", r'\1', line)
    if '/' in line or str(Path.home()) in line:
        return 'link failed (diagnostic withheld: path-like text)'
    return line[:300]
```

Pass `(workdir, tempfile.gettempdir(), ROOT, Path.home())` from `producer_build`. Add a spaced-path
self-test case.

### WR-03: Compiler environment is a denylist; `ZIG_LIB_DIR` and other ambient variables reach the "authenticated" compiler

**File:** `tools/producer.py:173-177` (inherited from `tools/build_surface.py:402-406`; consumed by
`tools/probe_vi.py:538-548`)
**Issue:** After the compiler binary is hash-pinned, `compiler_environment` runs it with
`os.environ` minus eight named variables. Everything else passes through, including `ZIG_LIB_DIR`. That
variable makes Zig use a different lib directory: freestanding headers such as `<stdint.h>` (which
`vi_guest.c:20` includes), compiler-rt and libc sources. It is not covered by the archive pin or the compiler
hash, so the "pinned producer authenticated by producer.py" claim does not hold for that input. The same
denylist lets `ZIG_LIBC`, `DYLD_*`/`LD_*`, `TMPDIR` and `LANG`/`LC_*` through. Locale changes the
diagnostic text that ends up in the report. This is inconsistent with `tool_environment()` (`:71-72`),
which is already an allowlist for OpenSSL.
**Fix:** Build the compiler environment from an allowlist and set the two cache dirs explicitly:

```python
def compiler_environment(work):
    work = Path(work)
    return {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'HOME': str(work / 'home'),
            'TMPDIR': str(work / 'tmp'),
            'ZIG_GLOBAL_CACHE_DIR': str(work / 'global'),
            'ZIG_LOCAL_CACHE_DIR': str(work / 'local')}
```

Create `home` and `tmp` first. Apply the same change to `build_surface.py` in a follow-up. Changing
`build_surface.py` touches an admitted tool, so check whether its replay evidence needs re-recording.

### WR-04: `producer.py --self-test` leaves several supply-chain guards with no negative control

**File:** `tools/producer.py:478-517` (the 22-case inventory), guards at `:188-190`, `:196-198`,
`:243-254`, `:267-290`, `:305`, `:314-334`
**Issue:** I deleted each guard below in a scratch copy and re-ran `--self-test`. All 22 cases still
passed (`PRODUCER_SELFTEST_PASS cases=22`) with each of these removed:

- The compiler-binary hash check, `require(sha(read_bounded(zig, ...)) == compiler_sha, 'compiler identity')`
  (`:198`). This is the control that authenticates the code executed afterwards. No case passes a wrong
  `compiler_sha`.
- The total uncompressed size cap `sum(member.size ...) <= TOTAL_LIMIT` (`:188-190`). Only the member-count
  half of `tar member limit` is exercised.
- The redirect pin `PinnedRedirects.redirect_request` -> `check_final_url` (`:251-254`), the
  `final_check(response.geturl())` call (`:276`) and the `ziglang.org` host-suffix test (`:248`). `fetch` has
  no case at all.
- The `Content-Length` incomplete-body refusal (`:283-289`) and the sidecar cap `len(sidecar) < SIDECAR_CAP` (`:305`).
- `os.O_EXCL` on the output files (`:316`) and the `.partial` cleanup (`:323-334`). `acquire` is never executed
  offline.

`fetch(url, cap, final_check, opener)` and `acquire(dest, openssl, fetcher, pins)` already take injectable
seams, so these are testable without the network.
**Fix:** Add cases that use the existing seams:

- `wrong_compiler_sha`: `extract_toolchain(good_archive, fresh(), '0' * 64, False)` expects `compiler identity`.
- A `tar_total_size_limit` case with one member whose `size` exceeds `TOTAL_LIMIT`.
- Fake-opener cases: redirect to `http://` or to an off-domain host, a body longer than `cap`, and a short body
  with a larger `Content-Length`. Expect `url scheme`, `url not pinned`, and `fetch unavailable` with `incomplete body`.
- An `acquire` case with a stub `fetcher` returning a tampered archive that asserts `.partial` files and
  created directories are gone. Another case pre-creates `<name>.partial` and expects `O_EXCL` to refuse.

### WR-05: The independent ISA derivation and the offline probe/producer controls are not enforced by any gate, although each costs about 40 ms

**File:** `tools/forms_reference.py:7-9, 21-22` (also `docs/qualification.md:142`, `docs/homebrew-profile.md:109-115`)
**Issue:** The only comparison of `tests/forms_api.c` literals against the ISA-derived values is
`python3 -I tools/forms_reference.py --check tests/forms_api.c`, and it is "deliberately outside
tools/check.py, CMake and CI". In CI the 651 tagged literals are therefore verified only against the emulator.
A later edit that changes `src/machine.c` and the matching literal together passes the canonical gate. That
is exactly the "expected value copied from the implementation" failure the tags were built to prevent.
`docs/qualification.md:142` presents the values as ISA-derived, but nothing enforces it. Measured
cost: `--check` 0.036 s, `--self-test` 0.042 s, `probe_vi.py --check` 0.052 s. All are stdlib-only.
`fixtures/vi-probe/probe.elf` and `probe-report.json` can likewise rot unnoticed. This was a recorded decision
(13-04-SUMMARY, 13-RESEARCH), so it is the owner's call, but the measured cost removes the stated reason.
**Fix:** Add two CTest cases and enroll them in `CTEST_REQUIRED`. Re-admit `fixtures/original-sum.json`
afterwards, because `tools/check.py` changes.

```cmake
add_test(NAME forms_reference COMMAND "${Python3_EXECUTABLE}" -I
  "${CMAKE_CURRENT_SOURCE_DIR}/tools/forms_reference.py" --check
  "${CMAKE_CURRENT_SOURCE_DIR}/tests/forms_api.c")
add_test(NAME probe_vi_check COMMAND "${Python3_EXECUTABLE}" -I
  "${CMAKE_CURRENT_SOURCE_DIR}/tools/probe_vi.py" --check)
```

If the owner keeps them manual, state in `docs/qualification.md:142` that the ISA derivation is unenforced,
rather than describing the values as ISA-derived.

## Info

### IN-01: Dead `Rc` test in the `lwzx` branch

**File:** `src/machine.c:279`
**Issue:** The enclosing condition `(word & 0x7ff) == (23u << 1)` already forces bit 0 to zero, so
`if (word & 1u) return GC_UNSUPPORTED;` can never fire. Deleting it changes no behavior (confirmed by
mutation). The Rc=1 `lwzx` word is refused later by the final `return GC_UNSUPPORTED`, not here. The line
predates this phase but sits in the changed region and reads as if it were the Rc guard.
**Fix:** Delete the line, or change the opening mask to `0x7fe` so the Rc check becomes live. Add an `lwzx`
Rc=1 vector if `lwzx` Rc handling is meant to be pinned.

### IN-02: Documented count of pinned neighbouring forms is off (forty vs 44)

**File:** `docs/homebrew-profile.md:58`, `docs/qualification.md:142` (source: `tools/forms_reference.py:392-437`)
**Issue:** Both documents say "forty neighbouring encodings are pinned as refused". `NEIGHBORS` has 44
entries and `tests/forms_api.c` carries 44 `ref:neighbor_*` tags. Two of them (`isync`, `icbi`) are not "load,
store, logical, shift and arithmetic" encodings, which is the sentence's own description.
**Fix:** Say "forty-four" (or "more than forty"), and amend the load/store/logical/shift/arithmetic wording
to include cache and synchronization neighbours.

### IN-03: Unused includes and imports

**File:** `tests/forms_api.c:14`, `tools/probe_vi.py:34`
**Issue:** `#include <stdlib.h>` is unused (no `malloc`, `exit`, `abs` and so on appear in the file).
`import os` in `probe_vi.py` is never referenced.
**Fix:** Remove both.

### IN-04: `probe_vi.py` decoder-table defects that mislabel but do not change the committed verdict

**File:** `tools/probe_vi.py:89`, `:105`, `:132`, `:267`
**Issue:**

- `XL_NAMES` maps XO 18 to `rfi`; `rfi` is opcode 19, XO 50.
- `FPU_PRIMARY` omits the Gekko quantized paired-single memory opcodes 56, 57, 60 and 61 (`psq_l`, `psq_lu`,
  `psq_st`, `psq_stu`). They decode as `UNKNOWN(..)` and fail the cut through `unclassified`, so the verdict is
  right, but they are never listed in `fpu_opcodes`.
- `analyze` uses `WIDTH_OF.get(name.rstrip('.'))`, which strips the dot from `stwcx.` and misses the `'stwcx.'`
  key. Reproduced: a `stwcx.` word adds 0 to `memory_width_forms`.

Separately, the self-test does not pin the FPU rule. Shrinking `FPU_XO31` to one entry or `FPU_PRIMARY` to
`{4, 59, 63}` leaves all 12 cases passing. The same holds for dropping TBR 269 from `TIME_BASE_SPRS`,
loosening the `cmpli` acceptance mask, and removing the duplicate-key and non-finite checks in `strict_json`.
**Fix:** Correct `18: 'rfi'` to `50`, add 56/57/60/61 to `FPU_PRIMARY`, and key `WIDTH_OF` without the trailing
dot or look the name up unstripped. Extend `self_test` with one word per FPU list, a TBU time-base word, a
`cmpli` with crfD != 0 and a duplicate-key report. Regenerate `probe-report.json` only if the counts change
(they should not).

### IN-05: `forms_verified_by: "rebuild"` is reported for a path that rebuilt nothing

**File:** `tools/probe_vi.py:498-518`
**Issue:** When `probe.elf` is absent, `check()` validates only that the report is internally consistent
(row classes are re-counted from the report's own rows) and then returns `forms_verified_by: 'rebuild'` with
`guest_producer_invocations: 0`. No recomputation from bytes occurred, so the label overstates the evidence. The
branch is dead for the committed linked state and is reachable only by self-test or by deleting the ELF.
**Fix:** Report `forms_verified_by: 'report-consistency-only'` (or require `--rebuild` for that state).

### IN-06: `acquire` leaves partial state on two failure paths

**File:** `tools/producer.py:302` and `:321-322`
**Issue:** (a) `make_private_dirs(destination)` runs before the `try`. If a deeper `mkdir` fails, directories
it already created are not removed because `created` is never returned. (b) The two final `os.rename` calls are
not atomic as a pair. An interrupt between them leaves the archive without its sidecar, and the next
`acquire` then refuses with `destination not empty`.
**Fix:** Move `make_private_dirs` inside the `try` (initialize `created = []` first and append as it goes, or
have the helper clean up after itself). Rename the sidecar first, or on cleanup also remove the final names that
this run created.

---

_Reviewed: 2026-11-24T04:07:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
