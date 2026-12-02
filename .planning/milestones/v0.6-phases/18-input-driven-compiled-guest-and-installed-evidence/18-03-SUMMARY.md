---
phase: 18-input-driven-compiled-guest-and-installed-evidence
plan: "03"
subsystem: guest-build
tags: [si, build-tool, admission, producer, draft-admission, guest-01]
status: complete
requires: ["18-00", "18-01", "18-02"]
provides:
  - "tools/build_si.py: copied build_vi mechanisms with the offline modes --prepare, --generate, --generate-outputs, --check, --self-test and the archive-gated --admit, --rebuild, --probe"
  - "fixtures/si/fixture.elf: the admitted compiled SI guest (2556 bytes) from one pinned Zig 0.17.1 compile"
  - "fixtures/si/admission.draft.json: draft-named admission binding sources, recipe, oracle, amended SEAM-02 pins and product"
  - "fixtures/si/recipe.json: producer recipe with the argv list (stale-control shape)"
key-files:
  created:
    - tools/build_si.py
    - fixtures/si/recipe.json
    - fixtures/si/fixture.elf
    - fixtures/si/admission.draft.json
decisions:
  - "PRODUCT_SHA is pinned inside tools/build_si.py (as build_vi does), so a forged product plus admission pair is refused by the tool alone, not only by the future gate key path"
  - "prepare is idempotent: all outputs present means validate, none means create, partial is refused (the build_vi 'unconfigured generated outputs' branch was dropped because the dry run must be repeatable in a tree that is not yet enrolled)"
  - "The admission also records product.equals_probe_elf and the gate counts, beyond the keys the plan lists"
actuals:
  tokens: 14000
  tasks: 3
  commits: 1
plan_head_before: 90c059b3399fff9420beb9d81c6210cf65bb20f0
plan_head_after: a7cb6806c4f78583f5bc1a5d37c9221600ea455e
completed: 2026-12-02
---

# Phase 18 Plan 03: build_si.py and the draft admission Summary

The compiled SI guest is admitted once, offline-checkable, under the draft name: `python3 -I tools/build_si.py --build-dir build --check` prints one `SI_PROOF_PASS {json}` line with zero producer invocations, and `fixtures/si/admission.json` (the stage 18g marker) does not exist.

## Commits

| Task | Commit | Subject |
|------|--------|---------|
| 1 (tracer) | a7cb680 | feat(18-03): build_si.py, one pinned admission of the compiled SI guest under the draft name |

Tasks 2 and 3 are evidence only: the self-test, the `--rebuild` replay, the equality record and the hook dry run needed no further code change, so there is nothing to commit for them (the plan's "Commit." in Task 2 had no diff to carry; the self-test was written together with the core in the Task 1 commit).

Oracle-before-product ancestry: `fixtures/si/oracle.json` was added by 18-01 (0151685, strict ancestor); `fixtures/si/fixture.elf` and the draft admission were added by a7cb680.

## Key results (newly executed)

| Item | Value |
|------|-------|
| Product | fixtures/si/fixture.elf, 2556 bytes, sha256 `8b866709c3c75076d06c7fff2fe4194166f592ef88f54dc964dd2fa464e8ede8` |
| Gate counts | new forms 3 (`19/16.lk0.bo12`, `20.rc0`, `31/183.rc0`), semantic 3, total 3 (limits 5 and 6); no FPU, undefined or unclassified words; linked, loader compatible |
| Layout | entry 0x80003100, three PT_LOAD: text (flags 5), input at 0x80004000 (flags 6, 65 words = oracle palette 32 + row offsets 32 + command word 0x00400300), mailbox at 0x80008000 (file size 0, memory size 80) |
| Producer | one `--admit` compile with the archive sha256 `75f1bc7a...` taken from the local producer cache outside the repository (size and SHA-256 re-verified by the tool; the archive path is in no tracked file) |
| `--check` | `SI_PROOF_PASS`, `guest_producer_invocations` 0, stderr empty |
| Self-test | `SI_BUILD_SELFTEST_PASS cases=57` (0.16 s), each case checks its own reason string |
| Rebuild | `--rebuild --archive` byte-identical (`SI_REBUILD_PROOF_PASS`, 11.2 s, load average 12.2); record `SI_REBUILD_IDENTICAL 8b866709...` in build-phase18/18-03-rebuild.log |
| Equality with probe.elf | `equal`: fixtures/si/fixture.elf is byte-identical to the amended compile-2 fixtures/si-probe/probe.elf (digest `8b866709...` = gate note `probe_elf_sha256`); research A3 holds, no different-digest note needed. The admission records `product.equals_probe_elf: true` and the tool recomputes it |
| Amended pins bound | admission `probe`: `report_sha256` d4a21616..., `elf_sha256` 8b866709..., `deciding_source_sha256` 829bfe20..., each equal to the 16-GATE-DECISION.md front matter; `SOURCE_DIGESTS` carries 829bfe20..., start.s da117313..., link.ld dea1beea...; the compile-1 `initial_source_sha256` (210bc3e5...) is absent from the tool |
| Hook dry run | prepare, generate-outputs, check, self-test pass in `build` and `build-sanitizers`: exit 0, empty stderr, pass lines (build-phase18/18-03-hooks.json) |
| Normal lane | `tools/check.py --build-dir build`: passed, 16.35 s wall, load average about 11.5, stages 16a, 16b, 17, 49 package evidence names |
| Sanitizer lane | `--build-dir build-sanitizers --sanitizers`: passed, 12.19 s wall, same stages |
| Frozen files | tools/check.py, fixtures/original-sum.json, tools/build_vi.py, tools/probe_si.py, CMakeLists.txt and fixtures/si-probe unchanged since the phase base apart from the 18-00 commits |

The self-test plants: source, startup, linker and a changed deciding-source variant; recipe flag, output name and string argv; oracle palette word, row offset, command word, entry, tape value, missing key, mistyped value, non-object, deep nesting, ancestry text and short palette; product byte, input word, command word, segment flags, mailbox size and mailbox address (re-pinned so only the layout check can refuse); admission extra key, missing key, size, profile, probe digest, deciding-source digest and oracle digest; both admission names, no admission, unset product pin; each of the three amended gate pins and the compile-1 source pin; synthetic gate products (lha, lhax, FPU word, unclassified word, undefined symbol), over-total, over-semantic and an unimplemented form; generated header and ELF drift, partial outputs for check and prepare, generate-outputs without outputs, configured build without an inventory; archive not given, missing, wrong size and unpinned digest.

## Deviations from Plan

### Verify and plan notes

- All three automated verify commands passed as written (run with bash). No verify defect.
- The tool pins the product digest in code (`PRODUCT_SHA`), which the plan does not list. It follows build_vi, strengthens T-18-09 and costs nothing at later stages (18-04 reads the admission key path; no later plan edits this constant unless the product is re-admitted).
- `generate-outputs` refuses missing outputs (it must run after prepare or the CMake generate step); `check` accepts none-present, as build_vi.

No auto-fix rules triggered.

## Known Stubs

None. The guest header comment still reads "draft, not admitted" on purpose; the admission `rights.source_header_comment` records why (editing it would void the amended SEAM-02 source digest). 18-10 records it in the docs.

## Threat Flags

None. T-18-08 to T-18-11 are mitigated as planned: archive size and SHA-256 pin, `filter='data'`, unsafe-member refusal and compiler digest copied from build_vi; admission binds source, recipe, oracle, product and amended pins, each drift planted in the self-test; bounded reads and strict JSON; draft admission name with both names refused and marker absence checked after every task.

## Self-Check: PASSED

- Files present: tools/build_si.py, fixtures/si/recipe.json, fixtures/si/fixture.elf, fixtures/si/admission.draft.json; fixtures/si/admission.json absent.
- Commit a7cb680 is an ancestor of HEAD; `git rev-list --count 90c059b..HEAD` is 1 at SUMMARY time.
- Verify commands of Tasks 1, 2 and 3 exit 0.
