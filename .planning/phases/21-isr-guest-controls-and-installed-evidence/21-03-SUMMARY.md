---
phase: 21-isr-guest-controls-and-installed-evidence
plan: 03
subsystem: fixtures
tags: [irq-guest, build_irq, tracer, oracle, compile-replay, no-marker]
requires:
  - phase: 21-isr-guest-controls-and-installed-evidence
    provides: plans 21-01 oracle and 21-02 unit controls (stage 21u landed)
provides:
  - "fixtures/irq: byte-identical copies of the probe sources and product, recipe.json and a literal oracle.json"
  - "tools/build_irq.py: --check, --prepare, --generate, --generate-outputs, --self-test, --scratch, --compare-counters, --admit, --rebuild"
  - "tools/irq_reference.py --guest-layout (vector words and flip-table words by the oracle's own assembler and VI base rule)"
  - "21-EVIDENCE.md: tracer agreement and compile replay lines"
affects: [21-04, 21-05, 21-06, 21-07]
status: complete
actuals:
  tokens: 40000
  tasks: 3
  commits: 4
plan_head_before: 2356db5301e1ca9ede69ba4fce48d5a9749ce89c
plan_head_after: a4d1319f8bb2d2e8d2b4f72ff58de39e0bda6abc
tech-stack:
  added: []
  patterns: ["tracer first: one run of the real guest to completion before tooling", "offline refusal controls run against synthetic admissions on temporary copies, so the tool is covered while the real marker does not exist"]
key-files:
  created:
    - fixtures/irq/guest.c
    - fixtures/irq/start.s
    - fixtures/irq/link.ld
    - fixtures/irq/fixture.elf
    - fixtures/irq/recipe.json
    - fixtures/irq/oracle.json
    - tools/build_irq.py
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-EVIDENCE.md
  modified:
    - tools/irq_reference.py
    - .planning/phases/21-isr-guest-controls-and-installed-evidence/21-CONTEXT.md
key-decisions:
  - "The fixture source keeps the name guest.c (the product embeds it as an ELF symbol); recorded as amendment A-07 because A-06 was already taken by plan 21-01"
  - "--rebuild and --admit check the pinned inputs and the probe product, not an admission, so the replay works before the marker exists"
  - "The ELF segment contract in oracle.json marks the text segment size as null (positive, filesz equals memsz) because the link script fixes no text size"
requirements-completed: []
duration: 70min
completed: 2026-12-03
---

# Phase 21 Plan 03: ISR guest fixture and build tooling Summary

The probed ISR guest is staged in `fixtures/irq/` byte for byte, runs to completion on `homebrew-int-1` with counters equal to the oracle's, and a pinned compile replay reproduces the probe product exactly. No stage marker exists.

## Results

- Tracer: `tracer_agreement: equal` (printed by `build_irq.py --compare-counters`). Oracle and inspector counters: vi 18, si 0, dec 0, spurious 0, ext 19, frame word 9; 51351300 instructions retired, final stop `GC_BUDGET_EXHAUSTED`, host `Darwin arm64`. Throwaway driver, not committed.
- Replay: `replay_product_sha256` equals the probe product digest `e1dfb905...1900` (one producer invocation, pinned archive digest `75f1bc7a...dd8d`), so no re-probe is needed and the Phase 19 gate decision stands.
- Self-test: `IRQ_BUILD_SELFTEST_PASS cases=59`, each case refused for its own stated reason (sources, recipe, oracle words and counters, product segments and vector and flip words, admission keys, decision pins, generated outputs, archive pins, producer-offline).
- Offline `--check` without a marker refuses with `irq admission missing`; `--scratch` writes `irq.elf` and `irq_fixture.h` and reads no marker.
- Lanes: `python3 tools/check.py --build-dir build` and `--build-dir build-sanitizers --sanitizers` both exit 0 after the last commit.
- Frozen files and `src/`, `include/` unchanged (guards against admission commit 1524fa4 and 2e68a2d hold). The probe copies in `fixtures/irq-probe` are untouched.

## Commits

- `353c8fb` tracer: fixture copies, `--scratch`, `--compare-counters`, 21-EVIDENCE.md tracer section
- `450e99f` model amendment: `--guest-layout` in `tools/irq_reference.py` only (known answer `guest_layout`, self-test known answers 73)
- `b752708` recipe, oracle and the full offline tool with self-test
- `a4d1319` replay evidence and the CONTEXT amendment

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Amendment number A-07 instead of A-06**
- **Found during:** Task 3.
- **Issue:** the plan and orchestrator say A-06, but plan 21-01 already recorded A-06 (counter observation points) in 21-CONTEXT.md; a second A-06 would be ambiguous and rewriting it is forbidden.
- **Fix:** appended the file-name amendment as A-07, noting it was planned as A-06. The `grep -c A-06` acceptance check still passes (the earlier entry).
- **Files modified:** 21-CONTEXT.md. **Commit:** a4d1319.

**2. [Rule 2 - Missing critical functionality] Oracle mode for vector and flip words**
- **Found during:** Task 2. The oracle had no mode printing the two vector words and the flip-table words; the plan prescribes a separate `model amendment` commit touching only `tools/irq_reference.py`. Done as `450e99f`.

**3. [Rule 3 - Blocking] `--rebuild` and `--admit` do not require an admission**
- The plan's replay runs before the marker exists, so these modes validate the pinned inputs and the probe product (`check_inputs`) rather than the admission; `--admit` still writes the product and the marker last, and is covered only on a temporary copy by the self-test (never run on the repository).

Archive authentication follows the `build_si.py` mechanism (size, SHA-256, compiler SHA-256 and version); the archive digest pin is what carries the signature verification recorded in the toolchain authentication text. The tracer driver and the cached archive path are not recorded.

## Known Stubs

None.

## Threat Flags

None. No new network, auth or trust-boundary surface beyond the plan's threat model (T-21-05, T-21-06 mitigated by pins, byte-equality and self-test controls).

## Next

Plan 21-04 builds against the staged fixture through `build_irq.py --scratch`; the marker `fixtures/irq/admission.json` is written last in plan 21-05 by `--admit`.

## Self-Check: PASSED

Created files and the four commits exist; `fixtures/irq/admission.json` is absent.
