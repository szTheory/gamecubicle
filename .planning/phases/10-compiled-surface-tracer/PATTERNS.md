# Phase 10 implementation map

Mapped from current source on 2026-11-10. This is sufficient implementation context;
do not repeat a broad source-mapping pass. Read an analog only when implementing its
specific seam. No repository-local skills, codebase map or enabled graphify were found.

| New/changed responsibility | Nearest actual analog | Reuse and important difference |
|---|---|---|
| Original surface source/startup/linker/product/recipe/oracle/admission | fixtures/compiled/{caller.c,callee.c,start.s,link.ld,fixture.elf,recipe.json,oracle.json,admission.json} | Keep separate source/tool/output/oracle/rights contracts. New product has4 PT_LOADs,1080 bytes, zero-file6144-byte output and4-byte mailbox; old product's exact map cannot be generalized silently. |
| tools/build_surface.py | tools/build_compiled.py: strict/equal/read/expected/validate/elf_inventory | Bounded JSON, duplicate/nonfinite rejection, recursive exact types/keys and immutable independently specified contracts. New fixture needs its own digest/map/symbol/form/input/oracle inventories; do not weaken settled compiled admission. |
| Offline product/header | tools/build_compiled.py: generated/header/generation | Emit exact admitted bytes into generated/surface.elf and surface_fixture.h; no compiler invocation or admission writes. Explicit generation differs from fail-closed canonical preparation. |
| Configured-build enrollment | tools/build_compiled.py: prepare | Check compile_commands.json for the new surface_api.c target, not the existing compiled_api.c target. Missing-all outputs in an enrolled build must fail; truly older builds may enroll once. |
| Explicit surface replay | tools/build_compiled.py: rebuild/run | Existing authenticated archive/compiler identities, safe member checks/data filter/resource caps, bounded output/deadline, sanitized environment and isolated caches. Replace C inputs/output filename in the pinned recipe and byte-compare; do not re-admit on mismatch. |
| New measured forms/CTR | src/machine.c: struct gc_machine/reset/step | Unsigned modular arithmetic; exact encoding acceptance and mapped/aligned word checks precede mutations/pointers. Preserve synthetic behavior and old BO4/12/LR forms. Implement general SH/MB/ME/operand semantics, no fixture addresses in the core. |
| Additive count-register inspection | include/gamecubicle/gamecubicle.h and src/machine.c: gc_control_registers/gc_read_control_registers | Introduce a separate gc_count_registers/gc_read_count_registers. Existing register/control structs stay136/4 bytes; NULL input/output refuses without changing caller output. |
| Native baseline/alternate/progress | tests/compiled_api.c: CHECK/program/semantics/runtime_input/main | Always-on counted checks, original hand-word DOL wrapper, explicit source-derived expected values and named JSON. Surface test compares every6144 bytes, marker/PC and total1629 work; existing compiled test has25-work arithmetic and must retain it. |
| Legacy negative adjustment | tests/compiled_api.c: invalid_forms | Existing0x7c0903a6 is mtctr r0 and becomes legitimately supported in homebrew. Move it to positive coverage, use a genuinely unsupported SPR10 negative; retain mfspr CTR and Rc1 refusal. |
| State comparisons | tests/compiled_api.c: snapshot/capture/same/sticky | Add CTR to the existing full-state snapshots without changing public layouts. Entire mapped RAM comparisons are already available. Exhaustive new Phase11 state campaigns remain separately scoped. |
| Offline controls | tests/compiled_controls.py | Isolated copied real CLI/source trees; strict intended reason, seeded pass receipt removal, unchanged admission. Cover each new required case omission plus malformed reports; valid reordered rows are accepted. |
| CMake targets/sanitizers | CMakeLists.txt: compiled custom command/compiled_api/compiled_controls/sanitizer foreach | Declare all fixture dependencies, C17/warnings, finite CTest timeout and explicit sanitizer compile/link flags. New CTest enrollment changes the exact inventory checked by canonical and package code. |
| Mandatory native/control reports | tools/check.py: CTEST_REQUIRED/canonical; tools/package_check.py: prove | Parse exact new reports in both gates. Preserve legacy names and unrelated package receipt contract/consumer modes. Surface installed mode belongs to Phase12. |
| Evidence/freshness | tools/check.py: producer_evidence/producer_evidence_controls/package_stale_control | Fingerprint all new source/tool/fixture/native/control files and generated ELF/header/executable/current JUnit. Test actual stale/missing copied-tree package refusal with complete copied inputs and cleared old receipts. |
| Legacy admission maintenance | tools/check.py: admission/main --admit; fixtures/original-sum.json | tools/check.py pins its own source hash. Refresh that reviewed identity explicitly after final edits; preserve original bytes/word semantics/oracle/rights. Surface verification itself never refreshes admission. |
| Existing installed proof | tools/package_check.py: consumer/fixture_identities/metadata | Keep exactly2 actual consumer builds and zero guest producer calls; current4 routes stay unchanged. Enforce fresh surface native evidence and exclude new fixture/header from installation, without claiming installed surface execution. |

Independent expectations:64×48/stride128, four12-row bands, neutral chroma128;
baseline luma16/80/160/235 and alternate32/96/176/224. Work is
3+6+4×(4+12×33+4)+4=1629. The temporary probe's1677 estimate overcounts stores;
its oracle output files are not admitted expected-result sources.

The parent has actual source/product/archive/tool locations in a private handoff.
The canonical source/product digest and map are in10-RESEARCH.md and10-01-PLAN.md;
no private path belongs in a checked-in fixture or public reproduction instruction.
Primary instruction references are listed in research; they describe PowerPC
semantics and do not establish observed GameCube hardware qualification.

History selection: Phase7 established exact offline-admitted external compiler bytes
and separate replay; Phase8 established full-state refusal/continuation and report
inventory discipline; Phase9 established the same two installed/relocated consumer
builds across four routes. Retrospective identifies per-target enrollment, current
source/artifact evidence and brief bounded verification closeout as reusable lessons.
