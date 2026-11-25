---
phase: 13-seams-benchmark-and-measured-forms
plan: "02"
subsystem: host-tools
tags: [producer-admission, minisign, openssl-ed25519, elf-decode, instruction-form-probe, frozen-gate]

requires:
  - phase: 13-seams-benchmark-and-measured-forms
    provides: 13-01 seam, benchmark and pre-seam baseline (BASE_REV 07aea5f) that this plan's interpreter-set port is checked against
provides:
  - tools/producer.py fetch, authenticate and extract of the pinned Zig 0.17.1 aarch64-macOS archive with a 22-case throwaway-key self-test
  - tools/probe_vi.py with the counting rule, time-base/no-op classes, hard zeros and both cut bounds frozen as module constants, a bindable link-failure report path and offline check/rebuild/self-test
  - the verified pinned archive and sidecar in the producer cache outside the repo (acquisition run 1, one attempt)
affects: [13-03, 13-04, 13-05, 15-vi-scanout]

# Actuals (#2632): chars/4 over the committed diff of this plan's code (tools/producer.py + tools/probe_vi.py)
actuals:
  tokens: 16400
  tasks: 3
  commits: 2
plan_head_before: abd7dada1d799071881e3d2e1071d651253d2ff0
plan_head_after: bef3d3945213026d5c9c39fbc398da45df1837f5

tech-stack:
  added: []
  patterns:
    - "Authenticate-then-extract from one in-memory byte buffer: the archive is read once with a cap of size+1, verified, and extracted through io.BytesIO"
    - "Every refusal raises ValueError whose text is the marker reason, so the entry guard prints PRODUCER_FAIL/PROBE_FAIL: <reason> and a self-test asserts the marker by string equality"
    - "Gate rules frozen as named module constants before any probe report exists; the report carries the bounds and a pure cut_verdict decides"

key-files:
  created:
    - tools/producer.py
    - tools/probe_vi.py
    - .planning/phases/13-seams-benchmark-and-measured-forms/13-02-SUMMARY.md
  modified: []

key-decisions:
  - "OpenSSL 3 is required for Ed25519 (the system LibreSSL is refused with PRODUCER_FAIL: openssl); a missing or wrong OpenSSL is a local failure, never a source-unavailable result"
  - "probe_vi cut_verdict additionally lists elf_linked as a failed bound when the link failed without an undefined symbol, so a link failure with no helper can never read as within-cut; helper-symbol links keep the exact plan list ['undefined_symbols']"
  - "SEAM-03 is deliberately not marked complete: this plan delivers tooling and acquisition, while compiling the real VI guest source and recording its forms is plan 13-03"
  - "Compile and link run with a 60 s timeout (zig version stays 30 s) because each run uses a cold isolated Zig cache"

patterns-established:
  - "Throwaway probes validate a frozen rule table against the real engine: the Python interpreter-set port was compared with the BASE_REV interpreter over 259,415 words with zero mismatches"
  - "A synthetic temp root plus a fake build function exercises generate/check/mutation paths offline, including the link-failure branch"

requirements-completed: []  # SEAM-03 stays open until 13-03 compiles and records the real VI guest source

coverage:
  - id: D1
    description: "tools/producer.py verifies size, SHA-256, BLAKE2b-512 primary and global Ed25519 signatures, key id, signed filename and trusted-comment marker from one byte buffer, extracts from the same bytes, and refuses each failure with its own marker"
    requirement: SEAM-03
    verification:
      - kind: other
        ref: "python3 -I tools/producer.py --self-test prints 22 PRODUCER_CASE lines with the table markers and PRODUCER_SELFTEST_PASS cases=22"
        status: pass
      - kind: other
        ref: "scratch copy with one expected marker edited prints PRODUCER_SELFTEST_FAIL and exits 1; --openssl /usr/bin/openssl (LibreSSL) gives PRODUCER_FAIL: openssl"
        status: pass
    human_judgment: false
  - id: D2
    description: "tools/probe_vi.py freezes the interpreter set, counting rule, time-base/no-op classes, hard zeros and CUT_SEMANTIC_MAX=10 / CUT_TOTAL_MAX=12, decodes ELF forms with bounded parsing and writes a report with elf_linked false and the undefined symbols instead of aborting on a helper link failure"
    requirement: SEAM-03
    verification:
      - kind: other
        ref: "python3 -I tools/probe_vi.py --self-test prints PROBE_SELFTEST_PASS cases=12; frozen-constant import check exits 0; --check on an empty root exits nonzero with PROBE_FAIL"
        status: pass
      - kind: other
        ref: "throwaway: Python interpreter port vs BASE_REV interpreter over 259,415 words, 0 mismatches; decoder names vs llvm-mc for 105 mnemonics, 0 mismatches"
        status: pass
      - kind: other
        ref: "throwaway: --generate/--check/--rebuild with the real archive on temp roots, linked (surface sources, 55 words, 0 new forms) and helper branch (__udivdi3, elf_linked false), all passed"
        status: pass
    human_judgment: false
  - id: D3
    description: "The pinned producer is reacquired into the producer cache outside the repo and re-verified offline; no archive, sidecar or toolchain file is in the repo"
    requirement: SEAM-03
    verification:
      - kind: other
        ref: "producer.py acquire printed PRODUCER_PASS (attempt 1 of 2); producer.py verify printed PRODUCER_VERIFY_PASS; git status --ignored --untracked-files=all has no tar.xz/minisig/zig-aarch64 path"
        status: pass
    human_judgment: false

duration: 10min
completed: 2026-11-23
status: complete
---

# Phase 13 Plan 02: Producer admission and probe tooling Summary

**Executable OpenSSL-3 minisign admission of the pinned Zig 0.17.1 producer (22 per-marker refusal controls, verify-then-extract from one buffer) and a probe tool whose counting rule and cut bounds are frozen before any probe exists, with the pinned archive reacquired and verified on the first attempt.**

## Performance

- **Duration:** 10 min
- **Started:** 2026-11-24T03:01:09Z
- **Completed:** 2026-11-24T03:11Z (code, acquisition and checks; metadata commit follows)
- **Tasks:** 3 (Tasks 1 and 2 committed; Task 3 is the acquisition and commits nothing on success)
- **Files modified:** 2 created and committed (`tools/producer.py`, `tools/probe_vi.py`); no tool, gate or build file was edited

## Accomplishments

- **SEAM-03 producer admission (Task 1, tracer):** `tools/producer.py` imports its pins read-only from `build_surface` and verifies size, SHA-256, strict canonical base64, key id, algorithm `ED` (legacy `Ed` refused), signed `file:` field, the `hashed` marker and both Ed25519 signatures (BLAKE2b-512 primary, global over signature plus trusted comment) through OpenSSL 3 `pkeyutl -verify -rawin`. `load_verified` reads the archive once (cap size+1) and `extract_toolchain` extracts those same bytes through `io.BytesIO` with the build_surface member policy, `filter='data'`, a compiler SHA-256 match and `zig version`. `--self-test` runs the 22 named cases with a throwaway key and prints exactly 23 stdout lines. The tracer gate (auto mode) re-ran the Task 1 verification after the commit before Task 2 started.
- **Probe tool with frozen gate (Task 2):** `tools/probe_vi.py` freezes `INTERPRETER_AT_PHASE_START` (19 acceptance rules), the encoding-key grouping, `TIME_BASE_SPRS`, `NO_OP_FORMS`, the FPU opcode sets, `CUT_SEMANTIC_MAX = 10`, `CUT_TOTAL_MAX = 12` and the pure `cut_verdict`. The pinned argv is `FLAGS[:-4] + ['-o','probe.elf','start.s','vi_guest.c']` after asserting the recipe tail. A link failure after a successful object compile writes `elf_linked: false`, `product: null`, `undefined_symbols` from the object and a path-free `link_diagnostic` and exits 0; `--check` is offline (`forms_verified_by` is `check` when linked, `rebuild` when not) and `--rebuild` replays in a temp dir. Self-test: 12 cases including all three mutation controls (`report mismatch`, `product sha256`, `source sha256`).
- **Acquisition (Task 3):** acquisition run 1 needed one attempt (see the run record). The verified archive and its sidecar sit in the producer cache outside the repo (`<cache>`, never committed); `13-BLOCKED.md` was not written and `13-VALIDATION.md` was not changed.

## Acquisition run record (run 1, one network attempt of the two allowed)

OpenSSL pre-check: the binary PATH resolves reports `OpenSSL 3.6.3`, so no `GAMECUBICLE_OPENSSL` override was needed. `<cache>` was missing, so the run started with an empty destination. Attempt 1 ran 2026-11-24T03:09:07Z to 03:09:24Z. Attempt 2 was not needed.

```
PRODUCER_PASS {"compiler_sha256": "bb6397b497438ce9e9d0d668fbfb42e777082f2b0af87ab06dec5ec928e19df5", "key_id": "863aad8d55e700d9", "sha256": "75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d", "signed_file": "zig-aarch64-macos-0.17.1.tar.xz", "size": 54001240, "trusted_timestamp": 1793729246, "zig_version": "0.17.1"}
PRODUCER_VERIFY_PASS {"key_id": "863aad8d55e700d9", "sha256": "75f1bc7a1e9852f17ec9a0c1895f767c4ec56d46bc8a834920eece1d0359dd8d", "signed_file": "zig-aarch64-macos-0.17.1.tar.xz", "size": 54001240, "trusted_timestamp": 1793729246}
```

The second line is the offline `producer.py verify --archive <cache>/zig-aarch64-macos-0.17.1.tar.xz` re-verification. The trusted timestamp 1793729246 is 2026-11-03T18:07:26Z. Authority: the owner-set standing `$gsd-new-milestone` procedure of 2026-11-23 under which v0.5 was selected, with CONTEXT [Producer] "Producer reacquisition" (see the Task 3 precondition); the locked CONTEXT.md text is unchanged.

## Task Commits

1. **Task 1: producer.py verify-and-extract path with throwaway-key self-test (SEAM-03, tracer)** - `b99bbcf` (feat)
2. **Task 2: probe_vi.py with frozen counting rule, link-failure report path and offline self-test (SEAM-03)** - `bef3d39` (feat)
3. **Task 3: reacquire the pinned producer** - no commit by design on success (the archive stays in `<cache>`)

**Plan metadata:** the `docs(13-02)` completion commit follows this file.

## Files Created/Modified

- `tools/producer.py` - `verify`, `load_verified`, `extract_toolchain`, `check_destination`, `check_url`, `fetch` (pinned URL, https-only redirects, size caps, truncated-body detection), `acquire`, `--self-test`
- `tools/probe_vi.py` - frozen constants, decoder tables, `classify`/`analyze`/`cut_verdict`, bounded `parse_elf`, `generate`/`check`/`rebuild`, `--self-test`

## Decisions Made

- **Interpreter-set port checked against the engine:** the port of Decision 1 was compared word for word with the BASE_REV interpreter (a throwaway oracle built from `git archive` of BASE_REV, one single-instruction DOL per word, refused means `GC_UNSUPPORTED` with zero retirements). 259,415 words (random per opcode, all op-31 XO values with Rc/OE, every SPR number for mfspr/mtspr/mftb, all BO/AA/LK branch variants, compare field bits, `stwu` RA values) gave 0 mismatches and exercised every rule.
- **Decoder tables checked against an independent assembler:** 105 mnemonics assembled with Homebrew `llvm-mc` (21.1.8, ppc32, indicative only) decode to the expected name; `mftb` assembles to the `mfspr 268` word, as the research predicted.
- **Real-producer smoke test (throwaway, temp roots, nothing written to the repo):** the admitted surface sources renamed to the probe file names linked to a 1080-byte product with 55 text words, `loader_compatible: true`, 0 new forms, and `--generate`, `--check` and `--rebuild` all passed. Appending a 64-bit division produced `elf_linked: false`, `undefined_symbols == ["__udivdi3"]`, `link_diagnostic` `ld.lld: error: undefined symbol: __udivdi3`, `cut_failed_bounds == ["undefined_symbols"]`, `--check` with `forms_verified_by: rebuild` and a passing `--rebuild`. Both reports contained no local path. This proves the tool against the real producer; the probe of the draft guest itself is plan 13-03.

## Deviations from Plan

### Auto-fixed Issues

None. No deviation rule was triggered by a defect.

### Execution notes (within plan latitude)

1. **`verify(...)` takes an `openssl` argument** in addition to the six listed parameters, because the Ed25519 check shells out to the resolved OpenSSL 3 binary.
2. **`acquire` verifies and proves compiler identity in memory first and writes the `*.partial` files only afterwards**, then renames, so a failed attempt leaves nothing in `<cache>` beyond an empty directory that is removed again. The plan's order (write partial, then verify) is observably equivalent on success.
3. **Extra checks beyond the plan:** strict canonical base64 (decoded bytes must re-encode to the input), truncated-body detection against `Content-Length` (reported as `fetch unavailable`, found by a local test server), `HTTP 4xx/5xx` and every other network, TLS or timeout error mapped to `fetch unavailable` with a path-free `PRODUCER_DIAG:` line on stderr.
4. **`cut_verdict` lists `elf_linked` as a failed bound when the link failed without an undefined symbol** (a conservative addition; the helper-symbol branch keeps the plan's exact list). The frozen thresholds, rule table and hard-zero fields are unchanged.
5. **Compile and link use a 60 s timeout** rather than 30 s; each run starts with a cold isolated Zig cache. `zig version` and OpenSSL calls keep 30 s.
6. **SEAM-03 is not ticked complete** (see Decisions); `requirements-completed` is empty on purpose.

## Issues Encountered

None blocking. A first local test of the fetch code showed that a body shorter than its `Content-Length` was returned silently and would have surfaced as a misleading `archive size` failure; the truncated-body check above fixed it before the single real attempt was spent.

## Limits and Unknowns

- `loader_compatible` mirrors only the PT_LOAD alignment rule of `src/elf.c` (the rule the draft's aligned sections risk); it is not a full loader acceptance claim.
- The decoder is a classification table (about 150 encodings), not a disassembler; anything outside it is `UNKNOWN(...)`, listed in `unclassified` and a hard zero. Gekko paired-single and quantized-load opcodes outside the listed FPU set (primary 56, 57, 60, 61) therefore fail closed as unclassified.
- The acquisition network path (TLS, redirect policy, full-size read) was exercised once against the real source with a successful result; the failure branches of `fetch` (503, 404, truncated body, redirect refusal) were exercised only against a local test server in a throwaway script.
- Hosted CI does not run any of these tools, by design.

## Known Stubs

None. Nothing in the files created is a placeholder or an unwired data path.

## Threat Flags

None. The only network access is the pinned fetch already modeled by T-13-08/T-13-11 and bounded by the cap; `producer.py acquire` was the one network use of this plan and ran once.

## User Setup Required

None. The producer cache (`<cache>`, default under the user cache directory) now holds the verified archive for plan 13-03 and every later `--rebuild`; if it is lost, re-acquisition is a new, separately recorded run with its own two attempts.

## Next Phase Readiness

- Plan 13-03 can run `probe_vi.py --generate --archive <cache>/zig-aarch64-macos-0.17.1.tar.xz` on the draft guest; 13-BLOCKED.md is absent, so its precondition holds. 13-03 lists `tools/probe_vi.py` as modifiable, but the frozen constants (rule table, thresholds, hard zeros) must not change after a report exists.
- `build-phase13-baseline/` (13-01) is still required by 13-04 and 13-05.
- `.planning/REQUIREMENTS.md` SEAM-03 stays unchecked until 13-03 records the real probe.

## Self-Check: PASSED

- Created files exist: `tools/producer.py`, `tools/probe_vi.py`.
- Commits reachable from HEAD: `b99bbcf`, `bef3d39`.
- `tools/build_surface.py`, `tools/build_compiled.py`, `tools/check.py` and `CMakeLists.txt` are byte-unchanged since the phase plan commit; `13-BLOCKED.md` and `fixtures/vi-probe` are absent.
- Re-run at close: `PRODUCER_SELFTEST_PASS cases=22`, `PROBE_SELFTEST_PASS cases=12`, `PRODUCER_VERIFY_PASS` on the cached archive, and no archive or sidecar path in `git status --ignored --untracked-files=all`.

---
*Phase: 13-seams-benchmark-and-measured-forms*
*Completed: 2026-11-23*
