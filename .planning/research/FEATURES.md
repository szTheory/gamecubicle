# Feature Research: Original GameCube DOL/ELF Homebrew Loading

**Project:** GameCubicle
**Domain:** GameCube emulator, native machine API, and original homebrew execution
**Researched:** 2026-11-10
**Confidence:** MEDIUM overall; adopter demand is LOW confidence

## Scope and Evidence

The selected next milestone is original DOL/ELF homebrew loading. This is a
feature map for that bounded milestone, not a claim of retail boot, libogc
compatibility, or playable software. It builds on the completed v0.1 synthetic
integer route and keeps the longer product goal of useful, faithful play.

**Observed in this repository:** `gc_create` and `gc_load` accept one contiguous
4-to-4096-byte instruction image at `0x10000`; `gc_reset` restores that image,
zeroes the fixed 4 KiB RAM, and resets the PC to `0x10000`. The implementation
does not parse executable containers or map normal GameCube homebrew addresses.
The public `GC_PROFILE` is the compile-time string `synthetic-integer-1`.
`gc_advance` reports retired instructions and uses a synthetic completion PC.
These are explicit current-contract choices, not GameCube startup behavior. See
[`machine.c`](../../src/machine.c), the [public header](../../include/gamecubicle/gamecubicle.h),
and the [synthetic profile](../../docs/synthetic-profile.md).

**Public ecosystem evidence:** devkitPro's GameCube rules build an ELF and
convert it to DOL with `elf2dol`. Its converter describes a DOL header with 7
text slots, 11 data slots, a BSS address/size, and an entrypoint. It accepts a
narrow ELF32, big-endian, PowerPC, executable-file path and maps `PT_LOAD`
segments. Dolphin's independent DOL reader also reads text/data section offsets,
target addresses, sizes, and entrypoint. This is strong evidence for current
homebrew producer/consumer conventions, but DOL is not presented here as a
Nintendo normative standard. The loader should publish its supported subset
and test against named producer output before claiming ecosystem-wide
interoperability.

ELF's generic ABI defines `PT_LOAD` file and memory extents, requires
`p_filesz <= p_memsz`, and specifies zero bytes in the memory tail. The
PowerPC32 ABI is distinct from PPC64 and permits distinct big- and
little-endian ABIs. devkitPro's `elf2dol` uses `p_paddr` as its GameCube
load-address convention; generic System V process loading describes `p_vaddr`
and leaves `p_paddr` unspecified. Treat the exact address field as an explicit
GameCube toolchain compatibility rule, not a generic ELF assumption.

**Local evidence boundary:** [`native_api.c`](../../tests/native_api.c),
[`check.py`](../../tools/check.py), [`package_check.py`](../../tools/package_check.py),
the [workflow](../../.github/workflows/check.yml), and the [qualification report](../../docs/qualification.md)
already define named semantic cases, malformed/refusal controls, a fixed-seed
bounded input campaign, sanitizer execution, evidence receipts, and an
independent relocated consumer. This research pass did not build or test code.

## User and Adopter Value

| Audience | Value of this milestone | Limit of the claim |
|---|---|---|
| Native C integrator | Can supply original executable bytes through the installed API and observe a route-specific entry state and guest result. | Proves a usable API route, not a demand level or general compatibility. |
| Homebrew developer | Gets a path from source to a DOL/ELF fixture and can test real segment addresses and startup behavior. | A minimal integer-only entry program without libogc is a developer diagnostic, not a typical app or game. |
| Emulator contributor | Gains a realistic binary-input boundary with explicit parsing, memory-placement, BSS, reset, and refusal behavior. | Does not validate Gekko completeness, caches, hardware devices, or graphics/audio. |
| Player | Little immediate direct value; a homebrew program can eventually become a rights-cleared play loop. | This milestone has no playable A/V/input loop, frontend, firmware, disc, or save behavior. |

The value is an **inference** from the official devkitPro homebrew toolchain and
examples, plus the project's native-embedding direction. No adopter interviews
or usage data establish demand. The practical value is to replace a synthetic
raw-byte-only path with a real container-loading seam and a credible next step
toward homebrew. A DOL parser limited to `0x10000` would have little adopter
value because ordinary GameCube-targeted homebrew is linked into GameCube
address space. Current code does not expose that address space; the minimal
memory/startup profile must therefore be settled before implementation claims
that standard addresses load.

## Feature Landscape

### Table Stakes for the Selected Milestone

| Feature | Why needed | Complexity | Acceptance boundary |
|---|---|---:|---|
| Explicit DOL and ELF route selection | Existing `gc_load` means direct-entry bytes; auto-detecting containers would change its contract and make format/refusal behavior implicit. | Medium | Add explicit route APIs or an explicit format parameter; keep the old call's meaning unchanged. |
| Runtime route/profile identity | One compile-time profile string cannot accurately describe both synthetic and executable-loaded machine state. | Medium | Add an instance query; retain `GC_PROFILE` for source compatibility with the legacy route. Document each route's initial state and limits. |
| Supported guest address window | Standard homebrew addresses cannot execute in the current 4 KiB `0x10000` window. | High / upstream dependency | Load and inspect an original fixture at the named GameCube memory addresses selected by hardware research. State any omitted aliases, devices, memory sizes, or permissions. |
| DOL sections, BSS, and entry | DOL stores file offsets, load addresses, sizes, a BSS range, and entrypoint. | Medium | Check file bounds and guest ranges before copying; place text/data, zero BSS, and start at the header entry. |
| Static PPC32 ELF load segments | devkitPro publishes ELF as a build artifact and converts it to DOL; accepting static ELF avoids requiring conversion outside the emulator. | Medium–High | Bound the ELF/program-header table; accept the named ELF32/MSB/EM_PPC/ET_EXEC subset; load supported `PT_LOAD` segments using the documented devkitPro address convention, copy file bytes, and zero `p_memsz - p_filesz`. |
| Route-specific startup contract | The entrypoint and initialized registers/memory matter as much as parsing. | Medium | Publish exact initial GPR/special-state assumptions and the supported memory model. Do not call the entrypoint `main()` or claim console/firmware startup. |
| Owned content and deterministic reset | v0.1 reset reconstructs the creation image; loader routes need equivalent semantics for multiple mapped segments and zero-fill ranges. | Medium | Copy input synchronously, then reset to the exact loaded route/profile/entry and initial memory; caller buffers can be released after return. |
| Transactional malformed-input refusal | A partially loaded segment table must not leave a machine that appears usable. | Medium | Parse and validate all ranges first; on refusal preserve registers, all guest memory, sticky stop/fault state, route identity, and the complete future-reset image. |
| Installed external consumer | Container support hidden behind producer-tree include paths is not an adopter-facing feature. | Low–Medium | Compile a separate consumer against the installed header/archive; load both formats and assert independent semantic results before and after relocation. |

### Differentiators

| Feature | Value | Complexity | Notes |
|---|---|---:|---|
| Original source-built loader fixture | Shows a full source-to-container route without relying on protected games, firmware, SDK files, or raw saves. | Medium | Use project-owned assembly for a tiny integer-only program and produce DOL/ELF containers with a small project-owned test tool if no PPC backend is available. Keep the tool out of the runtime and do not implement a general assembler. |
| Same guest through DOL and ELF | Separates parser differences from guest semantics and makes the two accepted formats easier to compare. | Medium | The expected register/mailbox values must be authored independently from the loader/generator. A common ELF-to-DOL source alone is not an independent oracle. |
| Precise startup profile | Gives developers honest reproducibility and makes new route claims testable. | Low–Medium | E.g. “original static integer entry diagnostic”; not “libogc app,” “retail boot,” or “GameCube compatible.” |
| Existing exact package and freshness receipts | Establishes that the installed bytes and public header used by the consumer match the current producer build. | Low incremental | Extend the existing proof rather than creating a parallel package test framework. |

**Toolchain caveat:** A project-owned minimal assembler/container writer avoids
adding a compiler or package-manager dependency and can emit original fixtures
deterministically. It proves only the deliberately supported encoding and
container shape. It does not establish compatibility with output from
devkitPPC's real compiler/linker/`elf2dol`. Treat actual devkitPro-produced
fixtures as a later interoperability check if that toolchain becomes available;
record exact tool versions and licenses then. Do not download or install a
toolchain implicitly during verification. Whatever fixture route is chosen,
separately record the source, generator/tool versions, command, source and
binary digests, expected-result derivation, and rights for source, tools,
assets, generated bytes, and redistribution. A generated binary's origin does
not decide its redistribution rights.

### Anti-Features

| Avoid | Why | Do this instead |
|---|---|---|
| Repurpose `gc_create` / `gc_load` to guess DOL/ELF or change their raw-image behavior | Breaks existing source and consumer behavior and makes malformed-container results ambiguous. | Add explicit format-aware entrypoints; keep the old synthetic route byte-for-byte contractually stable. |
| Overwrite `GC_PROFILE` with a broad “GameCube” label | Erases the distinction between the current synthetic profile and a new partial startup profile. | Add per-instance profile/route identity and preserve the legacy macro. |
| Implement generic ELF process execution | Dynamic linking, relocations, interpreters, loader permissions, and arbitrary PPC ABIs add unrelated scope. | Start with static, big-endian ELF32 `ET_EXEC`, `EM_PPC`, and a documented load-segment subset. Refuse unsupported forms specifically. |
| Claim that loading a DOL means libogc works | libogc's linker script uses an `__app_start` entry, startup sections, BSS and constructor/destructor tables; `SYS_Init` performs device/system setup, and examples use VI, PAD, GX, DVD, and system-loop services. | Execute an original freestanding entry fixture. Treat CRT/libogc behavior and each device as later capabilities. |
| Call a one-shot bounded integer guest a playable homebrew title | It lacks continuous scheduling and the normal graphics, input, audio, persistence, and device seams. | Report the exact fixture result and unsupported facilities; continue toward a deterministic playable loop in later milestones. |
| Put filesystem paths or parsing tools inside the machine core | Ties determinism and embedding to host policy and adds avoidable dependencies. | Accept bounded caller-owned byte spans; copy into machine-owned content after validation. |
| Accept partial loading on failure | A rejected header could leave memory modified while reset still restores stale content. | Validate the complete load plan before mutation and test current plus future-reset state. |

### Loader Subset and Footguns

For DOL, the devkitPro converter exposes 7 text and 11 data sections, a single
BSS address/size, and one entrypoint. For ELF, the generic ABI's
`p_filesz <= p_memsz` and zero-fill rule is useful, but the GameCube
`elf2dol` implementation uses `p_paddr` as the load address. Support must
be a named interoperability subset, with address-space and entry checks. At a
minimum, refuse truncated tables, arithmetic overflow, offsets outside the
input, unsupported byte order/class/machine/type, out-of-profile destinations,
invalid entrypoints, and segments the route cannot represent. If ranges overlap
or use unsupported ELF segment types, make that a documented refusal rather
than guessing. Never form host pointers from unchecked guest/file offsets.

Do not reuse the synthetic route's fixed `GC_COMPLETION_PC` as a general DOL
termination rule. A normal program has no generic emulator completion marker;
report bounded progress and inspect its guest result under the test profile.
This keeps guest work counts honest and avoids confusing a parser test with
program lifecycle or boot completion.

## Verification Features to Build at the Behavior Seams

The project already has the right verification skeleton. Shift the new checks
left into native/API behavior as each loader boundary exists:

1. **Semantic placements:** Assert every supported text/data byte range at its
   destination; assert DOL BSS and ELF `p_memsz - p_filesz` tails are zero;
   inspect the exact entry PC and documented startup registers before running.
   Execute the original integer-only guest and check independently expected
   mailbox/register values, not only a digest or “load succeeded.”
2. **Reset, copy, and refusal:** Mutate/release the input buffer after a
   successful load, execute enough to change code/data/BSS, and verify reset
   reconstructs the route. For malformed loads, snapshot all route memory and
   registers/CR/PC/stop/fault/profile; verify the refused call changes none of
   them and that a later reset restores the pre-refusal image and entry.
3. **Malformed/unsupported matrix:** For both formats mutate magic, class,
   endian, machine/type, header/table size/count/offset, section/segment file
   extent, guest address/size, entry, BSS/zero-fill extent, overlap, and
   alignment. Include valid boundary sizes and unknown/unsupported segment
   kinds; require a specific refusal without writes. Add wrong-result, missing
   fixture, stale receipt, malformed provenance, timeout, and harness-failure
   controls, preserving the exact inventory rule.
4. **Bounded deterministic native campaign:** Extend the fixed-seed 256-input
   campaign over DOL/ELF header fields and lengths with finite per-case work,
   recorded seed/iteration, and unchanged-state postconditions for refusal.
   Run the same named loader campaign in the real ASan+UBSan build. This is
   bounded robustness evidence, not exhaustive fuzzing or hardware accuracy.
5. **Independent installed consumer:** Extend the existing copied, out-of-tree
   C consumer to use only installed public APIs/fixtures. Assert a semantic
   result for each route and its profile identity. Repeat after relocation with
   the old prefix absent, require header/archive identity and wrong-prefix
   refusal, and preserve legacy synthetic-consumer behavior. Bind the updated
   receipt to source, fixture, tool, artifact, and result digests.

The existing inventory is 12 named native cases, 10 harness controls, and 256
fixed-seed iterations. Package proof names seven controls and performs two
fresh consumer builds with zero redundant producer builds. The recorded
baseline for the previous milestone was a local 3.073 s normal run and 1.412 s
instrumented run; package proof took 1.729 s of the normal run. These are
historical, host-specific local measurements, not estimates for this change or
hosted CI results. Re-measure after adding the new cases, preserve one producer
build plus the two relocation consumers, and inspect actual critical-path,
setup and duplicated work. The prepared workflow has one Ubuntu 24.04 job and
normal plus ASan+UBSan commands; hosted execution/timing is unavailable in the
current evidence. Do not add matrix cells, downloads, caches, or parallel jobs
without measured need.

## Phase Recommendations (continuing after v0.1 phases 1–3)

### Phase 4 — Executable profile and additive native contract

First resolve the standard address window and minimum startup assumptions for
an original homebrew entry fixture. The existing `0x10000`/4 KiB machine cannot
host normal GameCube-linked program addresses. Name the partial profile and
document memory, entry state, bounded-progress meaning, inspector ranges, and
known missing aliases/devices. Add runtime profile identity and an explicit
format route while preserving `gc_create`, `gc_load`, the legacy macro, and
their currently tested refusal/reset behavior. This phase creates the first
usable public seam and prevents a parser that only accepts synthetic addresses.

### Phase 5 — DOL/ELF loading and original static guest evidence

Implement the declared DOL section/BSS/entry subset and static PPC32 ELF load
segment subset as bounded byte-span operations. Source-build one original
freestanding integer-only guest and present it in both accepted formats if the
small tool can generate them without extra toolchain dependencies. Validate
segment bytes, zero-fill, entry/startup, independent guest output, reset/copy,
and atomic refusal before extending the instruction/device subset. Do not
include libogc or its runtime as an emulator dependency.

### Phase 6 — Installed route qualification

Extend the independent relocated consumer, exact inventories, source/fixture
admission and evidence receipts so an adopter can load the DOL/ELF routes from
the installed package. Keep sanitizer testing as a distinct actual
compile/link/run and keep package proof on the normal artifact. Re-measure the
same CI critical path locally, correct the source/report if claims do not
match, and record hosted results only after a real configured run.

**Ordering:** Phase 4's address/startup decision gates loader acceptance tests;
phase 5 then creates the format and semantic oracle; phase 6 qualifies the
public installed contract. Shift-left native parser tests can be authored as
phase 5 behaviors land, while fixture admission and package receipts should be
ready before phase 6 closes. Reopen this ordering if hardware research shows
the chosen address window or entry state cannot host the intended original
fixture.

## Confidence Assessment and Gaps

| Area | Confidence | Basis and limit |
|---|---|---|
| Current API/product boundary | HIGH | Verified source/header/tests and qualification records; no runtime re-test in this research task. |
| DOL/ELF feature requirements | MEDIUM | Cross-checked official devkitPro tooling and an independent Dolphin reader, plus ELF ABI text. DOL conventions are implementation evidence, not a Nintendo normative format specification. |
| libogc startup caveat | MEDIUM–HIGH | Official devkitPro linker script, `libogc` system API documentation, and GameCube examples show entry/CRT/system/device work beyond parsing. Does not establish every libogc binary's needs. |
| Adopter demand | LOW | Inferred from the homebrew toolchain ecosystem and this project's native-embedding goal; no user research. |
| Address-map and startup design | MEDIUM | Loader value requires it, but exact GameCube memory aliases and initial machine state are upstream hardware/API decisions. |
| Fixture/tool choice | MEDIUM | A project-owned tiny assembler avoids a new tool dependency but cannot prove devkitPPC interoperability; a real cross-toolchain sample should be a separately evidenced follow-up. |

Open gaps for phase-specific research: exact supported GameCube RAM window and
aliases; minimum initial register/special-register state for the chosen entry
profile; DOL alignment/overlap behaviors needed by the selected producer; ELF
`p_paddr` versus `p_vaddr` behavior in current devkitPPC link output; available
toolchain/package and fixture license versions; and whether any libogc runtime
startup subset is later worth qualifying. Do not use this milestone to claim
retail boot, libogc compatibility, or playable software.

## Sources

- [devkitPro GameCube rules](https://github.com/devkitPro/devkitppc-rules/blob/master/gamecube_rules) — GameCube target flags and `.elf` to `.dol` build rule.
- [devkitPro `elf2dol` converter](https://github.com/devkitPro/gamecube-tools/blob/master/elftool/elf2dol.c) — DOL header shape and accepted ELF/static segment conversion conventions; implementation evidence, not an emulator requirement.
- [Dolphin DOL reader](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/DolReader.cpp) — independent DOL section parsing and loader behavior; implementation evidence only.
- [System V GABI program headers](https://refspecs.linuxfoundation.org/elf/gabi4%2B/ch5.pheader.html) — `PT_LOAD`, file/memory extent and zero-fill rules.
- [Power Architecture 32-bit ABI supplement](https://ftp.rtems.org/pub/rtems/people/sebh/Power-Arch-32-bit-ABI-supp-1.0-Embedded.pdf) — ELF and endian ABI distinction for PPC32.
- [devkitPro libogc linker script](https://github.com/devkitPro/devkitppc-crtls/blob/main/libogc_common.ld) — `__app_start`, startup sections, load segments, BSS and constructor tables.
- [devkitPro libogc system API](https://github.com/devkitPro/libogc/blob/master/gc/ogc/system.h) — `SYS_Init` CRT call and system-loop contract.
- [devkitPro GameCube DVD example](https://github.com/devkitPro/gamecube-examples/blob/master/devices/dvd/readsector/source/dvd.c) — calls video/pad setup and DVD APIs outside a loader's responsibility.
- Local [project autonomy and verification policy](../AUTONOMY.md), [lessons](../LESSONS.md), and [v0.1 qualification report](../../docs/qualification.md) — accepted workflow and existing verification seams.
