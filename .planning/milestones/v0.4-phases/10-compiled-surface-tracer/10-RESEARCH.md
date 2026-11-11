# Phase 10 Research — recovered actual producer feasibility

## Executed evidence
The focused researcher compiled an original guest under a throwaway probe but was
interrupted after failing to deliver its report. The orchestrator inspected the
preserved source/product/inventory and independently recompiled with the existing
pinned recipe on 2026-11-10. Archive size/hash and compiler hash/version matched
prior admission. Fresh producer replay printed SURFACE_FEASIBILITY_PASS:1080 bytes,
byte-identical product c67bfbbad04d31af4a5fda35aabb846d5d42669d544a7dea629bed5fc810b9c8.
No emulator execution or instruction accuracy is claimed by this probe.

Private candidate source and evidence live under the task's temporary probe; the
planner/executor receive their exact location separately. Public artifacts must
not carry machine-specific paths. Candidate source: surface.c/start.s/link.ld;
product surface.elf; inspection surface-inventory.json; generated compiler assembly
surface.s. Preserve natural Clang unrolling:32 pair stores per row; runtime12-row
CTR loop and4-band loop remain. No inline assembly in C or patched text. The
alternate ELF changes only16 palette data bytes, retaining all220 text bytes.

## Exact product and map
Static ELF32 big-endian PowerPC, entry0x80003100, idle0x8000310c, compiled_main
0x80003110. Four PT_LOADs: text220 bytes at0x80003100/file180; input16 at
0x80004000/file400; zero-file6144-byte surface at0x80005000; zero-file4-byte
mailbox at0x80006800. Declared stack0x8000f000–0x80010000, set by startup; no
stack used by this leaf. Symbols contain no undefined helpers/runtime; only
original source, entry/idle/main, palette/surface/done and stack boundaries.
Full ELF1080 bytes;55 text words. Linker asserts input/surface/mailbox sizes.

## Measured forms and recommendation
Existing forms: addis/ori/addi, relative bl/b, stwu/stw, bne, blr. New forms:
- rlwinm Rc0 (slwi): implement all32-bit SH/MB/ME with safe zero rotation and
  wrap masks; reject Rc1 because XER/SO/record behavior is outside scope.
- lwzx Rc0: indexed aligned word load, RA0 means zero base; read inputs before
  destination mutation and validate full range before accessing RAM.
- mtspr SPR9 Rc0 (mtctr): exact reserved/SPR encoding, any GPR source.
- bc BO16 relative AA0/LK0 (bdnz): decrement32-bit CTR modulo2^32 and branch if
  nonzero; ignored BI can vary; no broader BO/absolute/link variants.
- cmpli CR0/L0/reserved0: unsigned comparison against zero-extended immediate.
All additions homebrew-only; synthetic acceptance/refusal unchanged. Additive
CTR inspector must preserve existing gc_registers and gc_control_registers ABI.
Reset CTR to0 and include it in full-state failure/continuation/instance checks.
No general SPR/CTR branch or CPU-ABI qualification follows.

Primary semantics: [IBM rotate/mask](https://www.ibm.com/docs/en/aix/7.1.0?topic=is-rlwinm-rlinm-rotate-left-word-immediate-then-mask-instruction),
[IBM assembler reference](https://www.ibm.com/docs/ssw_aix_71/assembler/assembler_pdf.pdf).
Use targeted official IBM instruction pages and open upstream interpreter for
cross-checks; no confidential Gekko/SDK material is required. IBM PowerPC
instruction descriptions establish specified semantics, not observed GameCube
silicon qualification. No outside implementation is copied.

## Independent oracle and work bound
Original literal baseline Y codes16/80/160/235, alternate32/96/176/224; every
12 rows uses one code, neutral U/V128, top-down64×48/stride128 Y0/U/Y1/V.
Generate expected bytes independently in tests from this literal band specification,
not emulator/disassembly output. Initial surface/mailbox must be zero. Change only
input palette to produce alternate image; require unchanged text and full output.
A100-retirement partial run should change some output, leave rest zero, and lack
done1/idle. Derive exact retirement count independently: startup3, prologue6,
four bands of4 setup +12×(32 stores +1 bdnz)+4 tail, then4 epilogue =1629.
The probe's provisional oracle says1677 from accidentally double-counting one
store per row: do not adopt it. Verify correct path count against measured guest,
retain a bounded total ceiling4096 and calls below existing4096 cap; idle is not
core completion for homebrew. A semantic host runner stops on done1 plus idle PC.

## Validation Architecture
First end-to-end seam: new surface_api native target executes exact admitted ELF,
compares all6144 bytes and mailbox/PC for both inputs, zero/partial states and
bounded work. Independently encoded instruction vectors and deeper full-state
controls belong phase11, but basic measured forms/refusals require useful phase10
checks. Reuse normal and real ASan/UBSan harness; retain legacy inventories.
Strict new offline source/recipe/oracle/product/rights admission never downloads,
compiles or re-admits. Explicit isolated archive-verified replay byte-compares.
Use new named inventory/check helpers and freshness coverage without rewriting
settled legacy admission. Phase12 reuses exactly2 installed consumers and maps Y
bytes to an exact PGM luma-code artifact; no new runtime dependency/cache/matrix.
No remote/provider exists; hosted execution/cost remains unavailable.

## Rights and dependencies
Original candidate C/startup/linker/oracle; no assets, libraries, CRT/SDK/libogc or
compiler runtime linked. Reuse authenticated historical producer identity; source,
tool, output, oracle and redistribution are separately recorded. Local admission
is not publication/license/redistribution approval. No protected authority or
mirrored SDK guide is adopted. Existing development producer only; runtime tree
unchanged. Specific source/product admission and meaningful controls remain
implementation work, not established by this research report.
