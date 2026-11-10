# Phase 11: State and Failure Integrity — Research

**Researched:** 2026-11-10  
**Domain:** Deterministic C interpreter semantics, native state ownership, and failure evidence  
**Confidence:** HIGH for repository contracts; MEDIUM for hand-calculated new vectors (not executed)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Reuse all Phase10 producer/source/format/API/capability decisions; no graphics rescoping.
- Full state includes RAM/GPR/CR/PC/LR/CTR, terminal behavior and owned future-reset image.
- Independent hand-word operand/alias/boundary tests cover all5new forms; public IBM semantics, not compiler/emulator-derived oracle.
- Preserve accepted forms and synthetic refusals; fix actual defects exposed within selected contract.
- Exact full6144 bytes baseline/alternate and semantic done+idle, bounded work; no digest-only oracle.
- Refused operations prove continuation after partial progress and repeated reset after terminal state.
- Specific guestfault/luma/chroma/shortbudget/source/product/oracle/recipe/report/freshness negatives require intended failure markers.
- Extend existing tests/reports, avoid duplicate build lanes/campaigns. No humanUAT needed.
- No runtime dependencies/downloads/guestproducer invocation/newconsumerbuilds. Inspect measured stage costs; preserve distinct coverage.

### the agent's Discretion
Exact independent vectors/campaign bounds/organization and small fixes within selected contract.

### Deferred Ideas (OUT OF SCOPE)
Installedsurface/PGM inPhase12; actualVI/GX/time/devices later milestone.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FB-04 | Each added instruction form behaves across independent operand/alias/boundary vectors and refuses unsupported variants without changing faulting-instruction state. | Add literal hand-word vectors for `rlwinm`, `lwzx`, `mtctr`, BO=16 `bdnz`, and CR0/L=0 `cmpli`; compare complete pre/post state on refusal. |
| FB-05 | A caller can split execution, repeatedly reset, replace copied content and interleave instances with full state and future-reset integrity, while all legacy routes remain unchanged. | Reuse the full snapshot approach in `compiled_api.c`, apply it to the admitted 6,144-byte surface route, and exercise refusal continuation, content replacement, repeated reset and alternating instances. |
| FB-06 | Automated controls reject wrong pixels, insufficient work, guest failure, missing/changed fixture, changed oracle/recipe/source and missing/stale reports for the intended reasons. | Extend existing surface controls with real luma/chroma mismatches, short-work and idle guest-fault cases, recipe/tool-hash drift, and current report/freshness checks. |
</phase_requirements>

## Summary

Keep Phase 11 inside the admitted surface fixture and the five already selected homebrew instruction forms. Phase 10 already has literal baseline/alternate byte expectations, zero and partial output, the 1,628/1,629 work boundary, basic positive/refusal vectors, and representative strict-admission/report controls. Its exact current surface inventories are `NATIVE_REQUIRED = {'surface_baseline', 'surface_initial_zero', 'surface_partial_progress', 'surface_alternate_input', 'surface_work_bounds', 'surface_isa_forms', 'surface_invalid_forms', 'surface_profile_compatibility', 'surface_ctr_inspection'}` and `CONTROL_REQUIRED = {'surface_offline_identity', 'surface_admission_drift', 'surface_generated_missing', 'surface_report_drift', 'surface_build_enrollment', 'surface_semantic_negatives'}` [VERIFIED: tools/build_surface.py:94-102]. The source also registers these nine native cases verbatim [VERIFIED: tests/surface_api.c:255-260]: `{"surface_baseline",baseline}`, `{"surface_initial_zero",initial_zero}`, `{"surface_partial_progress",partial_progress}`, `{"surface_alternate_input",alternate_input}`, `{"surface_work_bounds",work_bounds}`, `{"surface_isa_forms",isa_forms}`, `{"surface_invalid_forms",invalid_forms}`, `{"surface_profile_compatibility",profile_compatibility}`, `{"surface_ctr_inspection",ctr_inspection}`.

The incremental evidence gap is fixture-specific: surface tests do not yet compare full live machine state around refusal, continuation, replacement, reset and instance interleaving. The older `compiled_api.c` snapshot helper already captures registers, LR, CTR, profile/capabilities and all mapped RAM [VERIFIED: tests/compiled_api.c:131-150]; reuse that pattern rather than create a second build or copy the previous suite wholesale. The public stop values are exactly `GC_BUDGET_EXHAUSTED, GC_COMPLETE, GC_UNSUPPORTED, GC_FETCH_FAULT, GC_MEMORY_FAULT` [VERIFIED: include/gamecubicle/gamecubicle.h:44-46]. A positive-budget repeated advance exposes sticky terminal state; a zero-budget call intentionally reports a fresh `GC_BUDGET_EXHAUSTED` progress value with zero retired/instruction [VERIFIED: src/machine.c:290-309].

**Primary recommendation:** Add two named native surface cases for instruction-edge vectors and full-state lifecycle integrity, plus named control subcases for actual luma/chroma mismatch, incomplete work, idle guest fault, recipe drift and stale tool/report evidence. Reuse the existing native and controls CTest targets, canonical normal/sanitizer command, and two installed consumer builds. Do not change the fixture product, guest source, oracle, rights record, public API, or selected ISA.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Instruction semantics and guest state | API / Backend (native C core) | — | `machine.c` owns decoding, guest registers/RAM and terminal state. |
| Independent vectors and full-state assertions | API / Backend test target | — | Native tests call only public machine APIs and compare literal expected state. |
| Failure controls and evidence freshness | API / Backend validation tools | CI | Python controls exercise real C binaries; `check.py` validates test reports and fingerprints. |

## Standard Stack

### Core

| Library/tool | Version | Purpose | Why Standard |
|--------------|---------|---------|--------------|
| C | C17 | Native test vectors and the existing core | The existing targets require strict C17 [VERIFIED: CMakeLists.txt:49-60]. |
| CMake + CTest | Existing project configuration | Build and require exact named inventories | Already drives both configured canonical gates; no new target is needed. |
| Python standard library | Existing project tooling | Bounded negative controls and report/provenance checks | Existing controls use subprocess, temporary directories, JSON and unittest; no package is added. |

**Installation:** None. This phase adds no external package or runtime dependency.

## Architecture Patterns

### Recommended Project Structure

Keep work in existing seams:

```text
tests/surface_api.c          # independent native vectors and full-state behavior
tests/surface_controls.py    # fixture, marker, report, and enrollment negatives
tools/build_surface.py       # exact surface case inventories and offline admission
tools/check.py               # normal/sanitizer report and source/artifact freshness
tools/package_check.py       # existing two-consumer proof after freshness validation
```

### Pattern 1: Hand-word vectors with literal outcomes

**What:** Build tiny DOL envelopes using `surface_api.c`'s existing `program()` helper; encode words and expected register/CR/memory values directly in tests. Do not generate expected values from an assembler, compiler listing, or `machine.c`.

**When to use:** Every accepted operand, alias, boundary and unsupported variant for the five added forms.

**Finite proposed vector set:** The outputs below are hand-calculated applications of the public PowerPC rotate/mask and instruction semantics referenced by Phase 10 [CITED: IBM, [rlwinm instruction](https://www.ibm.com/docs/en/aix/7.1.0?topic=is-rlwinm-rlinm-rotate-left-word-immediate-then-mask-instruction); [assembler reference](https://www.ibm.com/docs/ssw_aix_71/assembler/assembler_pdf.pdf)]. They are proposed expectations, not executed results.

| Form | Literal vector(s) | Expected literal result / boundary |
|------|-------------------|------------------------------------|
| `rlwinm` | Set r3=`0x80000003`, word `0x5463ff82` (r3→r3, SH=31, MB=30, ME=1) | r3=`0xc0000001`; covers SH=31, a wrapping mask, and source/destination alias. Also set r3=`0x12345678`, word `0x5465021e` (r5, SH=0, MB=8, ME=15). | r5=`0x00340000`; covers zero rotation and a non-wrapping byte mask. Refuse `0x5463ff83` (Rc=1) atomically. |
| `lwzx` | r3=`0x80003100`, word `0x7c80182e` (r4, RA=0, RB=r3); first guest word=`0x3c608000`. | r4=`0x3c608000`; covers RA=0. Also `r3=0x40001880`, word `0x7c83182e` (RA=RB=r3) reads address `0x80003100` and returns the first word of that vector program. Add `0x7c63202e` (RT=RA) and `0x7c83202e` (RT=RB) aliases. | Destination and all inputs must be captured before write. Fault `0x7ca3202e` at effective address `0x81800000` and an unaligned address; require unchanged full state. |
| `mtctr` | Word `0x7ce903a6`, after r7=`0xffffffff`; word `0x7c0903a6` after CTR is nonzero. | First sets CTR=`0xffffffff`; second sets CTR=`0`. Refuse wrong SPR `0x7c0a03a6` and Rc=1 `0x7ce903a7` without changing GPR/CR/PC/LR/CTR/RAM. |
| BO=16 `bdnz` | Use words `0x42000008` (BI=0, +8) and `0x421ffff8` (BI=31, −8) with initial CTR=3, followed by an unconditional branch around the decoy. | The two taken branches visit each other; the third decrement reaches CTR=0 and falls through. Final check: CTR=0, expected marker GPR, exact PC. Test initial CTR=0 with `0x421fcef8` at PC `0x80003108`: branch retires, CTR wraps to `0xffffffff`, target is `0x80000000`. Refuse AA/LK words `0x421f0002` / `0x421f0001` before decrementing CTR. |
| CR0/L=0 `cmpli` | Reuse word `0x2803ffff` with r3=`0x0000fffe`, `0x0000ffff`, `0x00010000`. | CR0=`0x80000000` (LT), `0x20000000` (EQ), `0x40000000` (GT). Also r3=`0x00008000`, word `0x28038000`, must produce EQ to demonstrate immediate zero-extension. Refuse BF=1 `0x2883ffff`, L=1 `0x2823ffff`, and reserved-bit `0x2843ffff` atomically. |

The expected bit results are derived from instruction semantics and the shown literal inputs [CITED: IBM references above]; implementation should keep these literals independent of emulator execution. Test one failing variant per unsupported encoding class, with a full snapshot before and after, then repeat a positive-budget advance to establish stickiness.

### Pattern 2: One reusable full-state snapshot for lifecycle evidence

**What:** Capture all `GC_HOMEBREW_RAM_SIZE` bytes, 32 GPRs, CR, PC, LR, CTR, profile and capabilities. The machine stores a separate owned reset image/plan, registers, LR, CTR and terminal/fault fields [VERIFIED: src/machine.c:37-50]. The current homebrew RAM size is exactly `#define GC_HOMEBREW_RAM_SIZE UINT32_C(0x01800000)` [VERIFIED: include/gamecubicle/gamecubicle.h:22-25].

**When to use:** Before a refused API call or guest fault, then after refusal, continuation, and every reset under test. Allocate the RAM snapshot on the heap. The existing compiled test already uses this shape [VERIFIED: tests/compiled_api.c:131-150].

Exercise a partial surface run, capture full state, refuse an over-budget advance and a malformed replacement load, verify output arguments stay unchanged, then continue in smaller calls to the exact semantic done+idle condition. From a test-owned altered-palette ELF copy, load/replace content, zero the caller's buffer, run, and reset twice; both resets must recreate the loaded alternate image and initial machine state. Interleave baseline and alternate machines, snapshot both, and prove that advancing/resetting one leaves the other's full state intact. Keep existing synthetic/DOL/ELF compatibility checks.

### Pattern 3: Negative controls must reach the real mismatch or fault

`surface.c` reads palette words from guest runtime data and writes repeated words to output [VERIFIED: fixtures/surface/surface.c:3-26]: `UINT32_C(0x10801080), UINT32_C(0x50805080), UINT32_C(0xa080a080), UINT32_C(0xeb80eb80)`. The current literal oracle expects luma `[16, 80, 160, 235]`, alternate luma `[32, 96, 176, 224]`, and chroma `128` [VERIFIED: tests/surface_api.c:25-31]. Mutate only a test-owned ELF copy: byte 400 from `16` to `17` produces a wrong first luma byte; byte 401 from `128` to `129` produces a wrong first chroma byte. Run both through the same full-surface comparator used by the baseline test and require an exact mismatch record, for example `EXPECTED_SURFACE_MISMATCH component=luma offset=0 observed=17 expected=16` and `EXPECTED_SURFACE_MISMATCH component=chroma offset=1 observed=129 expected=128`.

For short work, call the same completion-acceptance helper after 1,628 retirements; fail only because done+idle has not both been reached. Do not assume the mailbox is still zero at that boundary: Phase 10 corrected an assertion that made that assumption. For an actual guest-fault control, mutate only test-owned ELF bytes 192–195 to `0x00000000`, run until the normal done+idle point, then advance once more and require `GC_UNSUPPORTED` at idle with instruction `0x00000000`. The offset follows the admitted `.text` file/memory mapping and `idle` symbol [VERIFIED: tools/build_surface.py:158-162,196-204]: `[1, 180, 0x80003100, 0x80003100, 220, 220, 5, 4]` and `['idle', 0x8000310c, 0, 0, 0, 1]`.

Each control must check return code, exact stderr marker and empty stdout. A timeout, launch error, missing fixture, earlier CHECK failure, or wrong PC/status must fail the control without producing the expected guest-failure marker. The current surface semantic negative path emits a marker after a normal output check and its short-budget path checks incomplete state; strengthen them so a shared comparator/completion predicate actually returns the intended mismatch. Keep that marker check separate from CTest's normal success result.

### Pattern 4: Bind every new assertion to current report and freshness contracts

Extend `NATIVE_REQUIRED` for new named C cases and `CONTROL_REQUIRED` only for separately meaningful Python controls in `tools/build_surface.py`; preserve all existing names. `check.py` already requires current native/control reports, exact CTest names, current source/artifact fingerprints and offline generation. `package_check.py` reuses those validators and checks the same report copies before package proof. Do not add a new CTest target or package evidence consumer.

The offline surface receipt currently records `guest_producer_invocations: 0` and generated-output status [VERIFIED: tools/build_surface.py:455-458]; normal package proof currently requires `consumer_builds==2` and writes `"producer_builds": 0` [VERIFIED: tools/package_check.py:231-235]. Preserve both. `build_surface.py` also binds its own `tool_script_sha256` into admission [VERIFIED: tools/build_surface.py:259-280]. If that validator changes, deliberately refresh only that recorded tool hash after review; keep product, oracle, rights, recipe and guest sources unchanged. Add a syntax-preserving comment mutation to the copied validator and a recipe mutation to the existing drift control; both should remove any seeded pass receipt and fail with their specific validation reason. Extend actual standalone package-staleness probes to cover any newly added test helper/source.

### Anti-patterns to Avoid

- Generating expected words or surface bytes from the implementation, disassembly, or a rerun of the guest producer.
- Treating a hash, partial output, mailbox alone, or idle PC alone as proof of the exact 6,144-byte result and completion.
- Printing an expected-failure marker unconditionally; the marker must follow a real mismatch/fault predicate.
- Comparing only GPRs/PC while leaving RAM, CR, LR, CTR, fault word, caller outputs, or future reset image unchecked.
- Adding a second test lane, new runtime package, download, fixture rebuild, or extra installed consumer.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Instruction oracle | A decoder-derived expected result or compiler-emitted test vector | Small hand-encoded words and literal documented outcomes | Keeps expected behavior independent from the decoder/compiler under test. |
| State equality | Digest-only state comparison or selective register subset | Existing `compiled_api.c` full snapshot pattern, applied to surface cases | Checks every RAM byte and all observable registers directly. |
| Negative-result classification | Marker-only mock or broad `returncode != 0` acceptance | Actual comparator/fault result plus exact status, PC, word, exit code, stderr and empty stdout | Prevents timeout/harness failures from masquerading as the intended guest failure. |
| Freshness | New manifest or duplicate package consumer | Existing `build_surface`, `check.py`, and `package_check.py` contracts | Already binds inputs, outputs, test inventories and package evidence. |

## Common Pitfalls

### Pitfall 1: Confusing a plausible pixel with a proven semantic mismatch

**What goes wrong:** A control prints `EXPECTED_*` after an independent check succeeds, without making the shared oracle comparator reject an actual changed output.  
**How to avoid:** Alter one runtime palette byte in a test-owned copy, run the guest, and use the production comparison path to report the first exact luma/chroma mismatch.  
**Warning signs:** The negative marker is printed unconditionally or no expected/observed byte pair is checked.

### Pitfall 2: Missing state outside the public GPR block

**What goes wrong:** A refusal appears atomic while RAM, CR, LR/CTR, caller output buffers, terminal behavior or reset source changed.  
**How to avoid:** Use one heap-backed complete snapshot around refusal; then test positive-budget sticky behavior, continuation after a nonterminal refusal, and repeated reset after an actual terminal fault.

### Pitfall 3: Duplicating an already covered legacy campaign

**What goes wrong:** Phase 11 adds another large compiled/legacy matrix and package route instead of proving the selected surface's new behavior.  
**How to avoid:** Retain the nine current surface cases and older synthetic/DOL/ELF suites, then add only surface-specific instruction edges, complete state ownership, and intended-failure controls.

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | C17 + CMake/CTest; Python standard-library controls |
| Config file | `.planning/config.json` (`workflow.nyquist_validation` is `true`) |
| Quick run command | `python3 tools/check.py --build-dir build` |
| Full canonical command | `python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers` |

The canonical command above is the exact configured `test_command` [VERIFIED: .planning/config.json:25-58]: `"nyquist_validation": true,` and `"test_command": "python3 tools/check.py --build-dir build && python3 tools/check.py --build-dir build-sanitizers --sanitizers"`. It rebuilds the already-defined normal and actual ASan/UBSan lanes. Research did not run it.

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FB-04 | Each of five forms has independent accepted operand/alias/boundary vectors and atomic unsupported variants. | Native integration | `python3 tools/check.py --build-dir build` and sanitizer counterpart | Yes; extend `tests/surface_api.c` and inventory. |
| FB-05 | Full surface state survives split continuation, refused operations, replacement, repeat reset and instance interleaving. | Native integration | Canonical normal and sanitizer commands | Yes; extend `tests/surface_api.c`, reusing `compiled_api.c` snapshot pattern. |
| FB-06 | Real wrong luma/chroma, short work, idle guest fault, recipe/source/product/oracle/tool/report/freshness changes fail specifically. | Native + harness control | Canonical normal and sanitizer commands; no separate build lane | Yes; extend `tests/surface_controls.py`, `tools/build_surface.py`, existing check/package freshness probes. |

### Report, Enrollment and Freshness Requirements

- Require the exact expanded surface native and control inventories in normal and actual ASan/UBSan reports; keep the existing two CTest targets and their JUnit rows.
- Keep generated ELF/header enrollment fail-closed: a fresh/pre-surface build may enroll once; an already-enrolled build with missing or partial generated outputs must fail.
- Keep exact current JUnit-to-report-copy equality and source/artifact fingerprints before package validation. Include any newly created helper file in both normal evidence and actual stale-source probes.
- Add recipe drift and validator-hash drift with syntax-preserving mutations. Validator code edits require a deliberate `tool_script_sha256` admission update; fixture/oracle/rights/source guest remain unchanged.
- Preserve offline receipts at zero guest-producer invocations and the normal package proof at zero producer builds / exactly two consumer builds. Do not run fixture replay for Phase 11.

### Sampling Rate and Gaps

- Per task and phase gate: run the configured canonical command after implementation. The current targets already have bounded CTest timeouts; do not create duplicate targets.
- Wave 0 gaps: none in framework/build setup. The specific Phase 11 behaviors above are implementation work, not prerequisites for a new test framework.
- No human UAT is needed for literal byte/state equality or exact process markers.

## Security Domain

| ASVS category | Applies | Phase control |
|---------------|---------|---------------|
| V2 Authentication | No | No identity or authentication surface is added. |
| V3 Session Management | No | No session lifecycle is added. |
| V4 Access Control | No | No authorization boundary is added. |
| V5 Input Validation | Yes | Keep instruction words, ELF test copies, report JSON and memory spans bounded; refuse invalid input without mutation. |
| V6 Cryptography | No | No cryptographic feature or new integrity algorithm is added; retain existing exact hashes as freshness evidence only. |

The guest executes untrusted words inside the native process, not a sandbox. Preserve pre-mutation instruction/address checks in `machine.c`; prove atomic refusal across the full mapped RAM and public state. Negative fixture mutations belong only in temporary/test-owned copies. Do not change the rights/admission meaning of the fixture.

## Sources

### Primary

- Phase 10 public semantics research: `.planning/phases/10-compiled-surface-tracer/10-RESEARCH.md` (IBM rotate/mask page and IBM assembler reference; no new ISA research required).
- Project requirements and locked phase boundary: `.planning/REQUIREMENTS.md:11-13`, `.planning/ROADMAP.md:73-88`, `.planning/phases/11-state-and-failure-integrity/11-CONTEXT.md`.
- Current implementation and tests: `src/machine.c:37-50,72-87,169-309`; `tests/surface_api.c:25-31,56-72,143-225`; `tests/compiled_api.c:131-155,203-268,303-333`; `tests/surface_controls.py:92-121,224-275`; `tools/build_surface.py:94-102,259-362`; `tools/check.py:27-35,417-449,560-684`; `tools/package_check.py:57-100,231-237`.
- Existing Phase 10 timing evidence: current read-only local receipts `build/check-report.json:1-12` and `build-sanitizers/check-report.json:1-12`; prior closeout summary `.planning/phases/10-compiled-surface-tracer/10-02-SUMMARY.md:92-102`.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | The proposed literal vector outputs are hand-calculated from documented PPC semantics; they have not been run in this research pass. | Pattern 1 | A wrong hand calculation would encode a faulty assertion; review against the cited public IBM semantics before locking the test literals. |
| A2 | An idle `0x00000000` mutation in a copied ELF reaches the existing idle PC only after the normal surface done+idle acceptance point. | Pattern 3 | Incorrect file-offset assumptions would test the wrong fault; retain the admitted map quote and assert the exact observed fault PC/word. |

## Open Questions

None that change phase scope. The two assumptions above are bounded implementation checks inside the agent's discretion; no owner decision or new source lookup is needed.

## Metadata

**Confidence breakdown:** Repository scope and existing coverage: HIGH (read source and receipts); validation/freshness path: HIGH (read canonical scripts); candidate new instruction-vector outcomes: MEDIUM (hand-calculated from cited public semantics, not executed).  
**Research date:** 2026-11-10  
**Valid until:** 2026-12-10 for this stable, code-grounded scope; recheck source if requirements change.
