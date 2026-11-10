# Project Research Summary

**Project:** GameCubicle
**Research set:** v0.4, synthesized 2026-11-10
**Status:** Recommendation adopted for local milestone planning and execution under the project autonomy policy.

## Executive Summary

Build a small software-produced surface with one original, freestanding C guest compiled by the already admitted pinned producer. The guest writes a 64×48, 6,144-byte YUYV-compatible buffer in guest RAM from runtime-visible data. The core stays on its current native contract: execute in bounded calls, then copy the declared bytes with the existing `gc_read_memory`. Do not add a frame API or report `GC_CAP_VIDEO`.

This resolves the prior reports' competing directions. It combines a real compiler-generated loop and memory work with the first inspectable guest result, without pretending that a RAM buffer is GX rendering, EFB output, VI scanout, hardware-timed video, or a playable game. The roadmap should proceed through phases 10–12: establish the real compiled surface and alternate-input result; prove CPU/state/failure integrity; then demonstrate installed host consumption and a deterministic PGM luma-code export. Defer actual VI/GX work until its bus, guest-time, and device contracts are researched and scoped.

## Key Findings

### CPU and product

The current homebrew profile is a narrow direct-entry execution route with flat RAM and a retired-instruction budget. It has already run one exact compiler-produced C ELF, but that does not establish arbitrary PowerPC, EABI/CRT, GCC/devkitPPC, or libogc compatibility. The new instruction list must come from an actual compile of the new guest; implement only measured forms with independently tested semantics. The existing producer admission pins Zig 0.17.1 with bundled Clang/LLD (Clang 22.1.8) on aarch64 macOS. A new guest still needs its own exact source, recipe, output, map, symbol/form inventory, and rights admission.

### Graphics boundary

Use a project-defined 64×48 surface with 128-byte rows and packed byte groups Y0, U, Y1, V. A suitable independent baseline is four 12-row luma bands (16, 80, 160, 235) with neutral chroma (128); runtime-visible guest input must also produce a separately specified alternate surface with the same compiled text. Compare all raw bytes. This is a software buffer convention only: no GX, EFB, XFB device, VI, region mode, frame clock, or display presentation is modeled.

The proposed PGM output is a host-side view of copied guest bytes. Extract each Y sample in raster order and emit a binary PGM with a fixed header and identity luma-code mapping. The raw guest surface remains authoritative; the PGM is not calibrated YUV conversion or evidence of scanout.

### Verification and adversarial resolution

`gc_read_memory` already provides bounded copy-out, so a new core image API would duplicate an existing seam and incorrectly make diagnostic layout look machine-owned. Keep geometry and address in the fixture/host contract. The existing verification route already proves installed use through two independent consumer builds; extend those consumers rather than adding a third build. Add independent instruction-word vectors, partial/split-budget behavior, alternate-input results, reset/isolation/fault checks, and negative controls for wrong bytes, insufficient total work, missing/stale artifacts, malformed input, and refusal side effects.

The earlier standalone 16-byte transform is not the product slice; its useful compiler-loop and memory evidence is subsumed by surface generation. The earlier recommendations for VI or GX are deferred: the machine has no MMIO, guest-time/video boundary, GX command path, EFB, or VI state, and retirement count cannot stand in for device time.

### Confidence

| Area | Confidence | Basis and limit |
|---|---|---|
| Existing API and execution seams | High | Current source, profile, and tests were inspected; research did not run new tests. |
| Pinned producer path | High for the existing fixture; medium for the new guest | Toolchain admission exists, but the new loop, emitted forms, and work bound remain unobserved until explicit producer replay. |
| Surface as a bounded product slice | Medium-high | It reuses existing RAM execution and copy-out without adding device claims; this is an engineering recommendation, not hardware qualification. |
| Later VI/GX behavior | Low / unqualified | No hardware observation or validated device model is available; separate research is required. |
| CI cost and portability | Medium | Local receipts exist without timestamps; hosted CI and another host's installed consumer have not run. |

## Implications for Roadmap

Continue the existing phase sequence with these three phases; the numbering follows the adversarial report and must be reconciled with the requirements registry during roadmap authoring.

1. **Phase 10 — Compiled software surface.** First perform the bounded feasibility probe below. Then admit an original C/startup/linker fixture, compile a real bounded loop, implement only emitted forms, and prove the full baseline plus alternate-input surface through the existing homebrew route and `gc_read_memory`. Keep the surface zero before execution, require an explicit completion marker, and bound cumulative work while respecting the 4,096-retirement per-call cap. Do not freeze an opcode checklist from research guesses.
2. **Phase 11 — Execution and failure integrity.** Add separate hand-word vectors for each new instruction form, including relevant operand, branch, memory-edge, and unsupported-form cases. Prove partial progress, split-budget completion, reset/replay, instance isolation, faults, and refusal postconditions. Preserve legacy routes and require wrong-result, short-budget, guest-failure, and stale/mutated-evidence controls to fail for their intended reasons.
3. **Phase 12 — Installed output and qualification.** Extend the two existing installed consumers to execute the exact caller-supplied fixture through the installed header/archive, copy and compare every raw surface byte, and export/check the entire PGM header and raster before and after relocation. Integrate named cases and fixture/report freshness into the canonical offline normal and actual ASan/UBSan checks. Update qualification to state “software-produced guest-memory surface”; review measured local stage costs without adding another consumer build, runtime dependency, graphics backend, CI matrix, cache, or hosted-CI claim without evidence.

Phase 10 needs focused implementation research only if the actual producer output reveals a material CPU/system expansion. Phases 11–12 follow established native-vector, installed-consumer, and canonical-check patterns; they do not need renewed graphics architecture research. Actual VI and GX should be separately scoped later, with VI time/event ordering and GX command/EFB/XFB boundaries made explicit.

## Selected and Deferred Decisions

**Selected:** original compiler-built guest surface; runtime-visible initial data and independently expected alternate data; existing `gc_read_memory`; portable C core; exact pinned producer replay; measured instruction forms only; host-side PGM luma-code export; two existing installed consumer builds; phases 10–12.

**Deferred:** new frame/image API and `GC_CAP_VIDEO`; VI scanout, MMIO, guest clock, retrace/field behavior, and physical presentation; GX command processing, EFB, rasterization, and EFB-to-XFB copy; broad PPC/FPU/paired-single/MMU/cache, general ABI/CRT/libogc, retail firmware/disc boot, adjacent hardware, and unrelated assets. A small transform may be retained as an isolated diagnostic vector if it helps explain a measured CPU issue, but it is not a substitute product result.

## Uncertainties and First Feasibility Probe

Use the already admitted pinned producer deliberately on the original surface guest. Verify compiler identity and recipe, then inspect the actual ELF's segments, symbols, helpers, loop retention, instruction forms, input/surface/stack separation, and completion path. Confirm that the same compiled text reads runtime-visible palette/data and produces both independently specified outputs. Record product bytes and source/toolchain provenance without automatically refreshing admission. Derive both expected surfaces from a small literal specification independent of C output, disassembly, and emulator results.

If the compiler removes the loop or requires a broad new CPU/system boundary, adjust only source/options in a documented way that remains credible compiled C; otherwise return to the scope decision. Do not replace the guest with hand-authored machine code or fixture-specific interpreter behavior. Unresolved later VI mode, region, and timing questions do not block this milestone because it makes no VI claim.

## Rights, Dependencies, Verification, and CI Limits

- Use project-authored guest code, startup, linker script, and procedural palette only. Admit source, build recipe/tool identity, generated bytes, independent oracle ancestry, linked inputs, and redistribution rights separately. A compiler's license does not establish rights to the generated product. Current fixture admission supports local validation only; project license and publication remain open.
- Do not obtain, copy, or commit protected firmware, games, raw saves, SDK sources, or SDK assets. The mirrored Nintendo architecture guide cited in some upstream reports and any confidential-marked SDK material are excluded as decision authority. Dolphin and libogc sources can illustrate implementation/API boundaries, but do not qualify this core or establish hardware truth.
- Treat fixture and ELF contents as bounded untrusted data. Keep geometry and addresses fixed by the diagnostic fixture contract; validate range arithmetic and use copy-out. Do not add a generic frame-description parser. Retired instructions remain bounded work units, never cycles or frame time.
- Verify semantic bytes against an independent oracle, not only a digest. Include changed input, wrong luma/chroma, incomplete work, unsupported instruction, out-of-range read, malformed or changed fixture, stale/mutated oracle/report, installed-prefix mismatch, and exact PGM-output controls. No human UAT is required for these deterministic byte/file contracts.
- Offline canonical checks consume admitted bytes without downloading or rebuilding the guest. Keep producer replay explicit and byte-comparing. Use the configured normal and actual ASan/UBSan routes, update strict inventories/freshness, and preserve the two consumer builds. Existing local receipts report 7.57 s normal, 6.57 s sanitizer, and 3.30 s package proof in the normal lane; they are untimestamped local observations, not benchmarks. Hosted execution/timing and cross-host consumers remain unknown.

## Sources

### Research and project evidence

- [CPU/product research](v0.4-CPU-PRODUCT.md), [graphics architecture research](v0.4-GRAPHICS-ARCH.md), [verification research](v0.4-VERIFICATION.md), and [adversarial milestone selection](v0.4-ADVERSARIAL.md).
- [Autonomy policy](../AUTONOMY.md), [public API](../../include/gamecubicle/gamecubicle.h), [machine interpreter](../../src/machine.c), [homebrew profile](../../docs/homebrew-profile.md), [qualification](../../docs/qualification.md), [fixture admission](../../fixtures/compiled/admission.json), and [canonical check](../../tools/check.py).

### External references retained for boundary context

- [Dolphin VideoInterface implementation](https://raw.githubusercontent.com/dolphin-emu/dolphin/master/Source/Core/Core/HW/VideoInterface.cpp) and [Dolphin XFB/VI explanation](https://dolphin-emu.org/blog/2017/11/19/hybridxfb/) — active emulator implementation/documentation, not hardware truth.
- [libogc public video API](https://raw.githubusercontent.com/devkitPro/libogc/master/gc/ogc/video.h) — upstream API boundary context, not a copy target or qualification.
- [Netpbm PGM specification](https://netpbm.sourceforge.net/doc/pgm.html) — binary grayscale file format for the host-side luma-code view.
- Mirrored/confidential architecture or SDK material mentioned by upstream reports is not relied on as authority in this synthesis.
