# Architecture Research: Original DOL/ELF Homebrew Loading

**Project:** GameCubicle
**Scope:** v0.2 source-built homebrew load route
**Researched:** 2026-11-10
**Confidence:** MEDIUM

## Recommendation

Keep `synthetic-integer-1` as its existing, fixed 4 KiB profile, and add a
separate `homebrew-flat-mem1-1` profile for explicit DOL and ELF32 big-endian
PowerPC executable inputs. Give this profile one 24 MiB backing store addressed
through the GameCube cached MEM1 window, `0x80000000..0x817fffff` (exclusive end
`0x81800000`). Load DOL sections and ELF `PT_LOAD` segments into that range,
zero their declared uninitialized data, and set PC to the file's declared entry
point after checking that it is aligned and inside loaded executable bytes.

This is a project-defined flat direct-entry environment. It deliberately does
not model the uncached alias, physical-address alias, MMU/BAT translation,
instruction/data caches, exception vectors, devices, IPL/firmware startup, a
disc, or a general libogc runtime. The GameCube-sized backing range makes
standard GameCube homebrew link addresses usable; it does not make this route a
qualified retail boot path. Nintendo hardware behavior and this profile's
choices must remain clearly separated.

The source tree currently implements only the synthetic profile: fixed
`GC_RAM_BASE=0x10000`, `GC_RAM_SIZE=4096`, and a fixed synthetic completion PC.
`gc_create`, `gc_load`, reset, capability query, and inspection contracts are
documented in the public header and
[`synthetic-profile.md`](../../docs/synthetic-profile.md). Preserve that route
and its existing outcomes as the regression baseline. Do not widen its RAM or
silently reinterpret its raw image as a DOL/ELF.

## Memory map and profile choices

| Choice | Advantages | Costs and limits | Recommendation |
|---|---|---|---|
| Keep only the existing 4 KiB at `0x10000` | No memory or API change; excellent for its current unit guest | Neither default GameCube homebrew addresses nor ordinary DOL/ELF placement fit. It cannot establish the new loader claim. | Keep for `synthetic-integer-1`; do not reuse for DOL/ELF. |
| Add a smaller named window starting at `0x80000000` (for example, 1 MiB) | Standard entry addresses such as devkitPro's `0x80003100` fit; less backing memory and shorter clears; enough for carefully sized original fixtures | The size is an arbitrary project limit, not MEM1 size. It may reject otherwise well-formed sections and normal static data layouts. Any test result must name the reduced window. | Reopen only if the 24 MiB allocation is shown to be unacceptable or if the project intentionally wants a separately named fixture-only profile. |
| Add the 24 MiB cached MEM1 range, `0x80000000..0x81800000` | Matches the size and cached-base convention used by devkitPro; accepts the ordinary homebrew link window without inventing another memory-size ceiling; leaves room for source-built fixtures to grow | One active route owns up to 24 MiB of RAM. Reset clears that RAM and reapplies loaded bytes, so reset cost is proportional to 24 MiB plus loaded segment bytes. | Recommended. Keep the allocation scoped to homebrew-profile instances. |

devkitPro `libogc` defines cached and uncached bases as `0x80000000` and
`0xC0000000`, maps between cached/uncached/physical forms with explicit
conversion macros, and sizes MEM1 as `0x01800000`. Its GameCube linker script
starts homebrew at `0x80003100`; the common script places `__Arena1Hi` at
`0x81800000`. These are ecosystem conventions and useful inputs for this
profile, not proof of a complete address-translation implementation. See
[libogc `system.h`](https://github.com/devkitPro/libogc/blob/master/gc/ogc/system.h),
[libogc `system.c`](https://github.com/devkitPro/libogc/blob/master/libogc/system.c),
[devkitPro `ogc.ld`](https://github.com/devkitPro/devkitppc-crtls/blob/main/ogc.ld),
and [`libogc_common.ld`](https://github.com/devkitPro/devkitppc-crtls/blob/main/libogc_common.ld).

Use one 24 MiB RAM allocation, not a fixed 24 MiB RAM plus a second 24 MiB
reset-image array. Store an owned, compact validated load plan containing only
the file-backed DOL sections or ELF load-segment bytes, plus their destinations,
zero-fill extents, and entry point. Reset zeroes RAM, reapplies that plan, then
sets deterministic entry state. The loaded payload can approach 24 MiB for a
maximal image, so peak use can still approach 48 MiB for that unusual case; a
small fixture keeps the second allocation small. Set explicit input-byte,
header-count, and total-loadable-byte caps in the API implementation. Those are
project resource limits, not console facts. Avoid copying ELF debug/section
tables into the reset image: only validated loadable payload needs to persist.

## Executable boundaries

### DOL

The devkitPro `elf2dol.c` source defines the header fields it emits: file
offsets, load addresses, and sizes for up to seven text and eleven data
sections, followed by BSS address/size and entry point. It reads big-endian
ELF32 `ET_EXEC` / `EM_PPC` input and derives these DOL fields from loadable
segments. The DOL loader should parse the DOL header as the format's fixed
0x100-byte header, not infer addresses from file placement.

Before changing machine state, validate the whole DOL:

- The header exists in full; every non-empty section's `offset + size` is
  within the supplied bytes, checked without overflowing.
- Every non-empty text/data range is wholly inside the selected cached MEM1
  window. Address-plus-size uses checked arithmetic; wraparound is a refusal.
- The BSS range is wholly inside the same window. Zero it as part of loading
  and reset. Reject conflicts with loaded sections under this profile rather
  than allowing header order to decide whether BSS erases initialized data.
- Require at least one non-empty text section and a 4-byte-aligned entry point
  inside one of those text sections. This ensures the loader actually starts
  at admitted code.
- Ignore empty section slots. Do not require IPL-specific padding/alignment
  rules: this route is not the retail IPL/apploader. If stricter alignment is
  needed by a fixture toolchain, record it as a profile constraint with a
  positive test, not as an undocumented hardware rule.

`elf2dol.c` is a source-level compatibility reference, not a full DOL
specification or Nintendo boot contract. Its policy of classifying executable
ELF segments as DOL text and initialized non-executable segments as data helps
explain generated files; GameCubicle should validate DOL's own fields directly.
Do not add DOL-to-ELF conversion as a runtime step.

### ELF32 big-endian PowerPC `ET_EXEC`

Treat ELF as a program-header load, not a section-table load. The ELF gABI says
`PT_LOAD` describes file bytes and an in-memory extent; when `p_memsz >
p_filesz`, the remainder is zero. It also defines `p_vaddr` as the virtual load
address, and says `p_paddr` is unspecified for ordinary System V application
executables. The PowerPC ELF supplement identifies 32-bit big-endian files as
`ELFCLASS32` / `ELFDATA2MSB` and uses `EM_PPC = 20`. See the [ELF gABI program
header](https://refspecs.linuxfoundation.org/elf/gabi4+/ch5.pheader.html) and
[PowerPC ABI supplement](https://refspecs.linuxfoundation.org/elf/elfspec_ppc.pdf).

Recommended v0.2 accepted subset:

1. Require ELF magic, ELF32, big-endian, current ELF version, `ET_EXEC`,
   `EM_PPC`, exact supported ELF/program-header structure sizes, and a bounded,
   in-file program-header table. Reject `ET_REL`, `ET_DYN`, other machines,
   other endianness/classes, and dynamic/interpreter requirements. Do not apply
   relocations.
2. Accept `PT_LOAD` plus only explicitly harmless metadata headers (for
   example, `PT_NULL`, `PT_NOTE`, and `PT_PHDR`); reject unsupported load
   mechanisms such as `PT_INTERP`, `PT_DYNAMIC`, `PT_TLS`, and unknown
   processor-specific types. Cap the number of program headers.
3. For each `PT_LOAD`, require `p_filesz <= p_memsz`; validate the file range,
   the entire memory range, and all additions before pointer formation. Require
   `p_align` to be 0, 1, or a positive power of two and, when greater than 1,
   require `p_vaddr` and `p_offset` to be congruent modulo `p_align` as ELF
   specifies. Zero `[p_vaddr + p_filesz, p_vaddr + p_memsz)`.
4. Use `p_vaddr` as the canonical guest effective address and require each
   loadable range to fit in `0x80000000..0x817fffff`. Keep the format profile's
   entry point in that same cached address space. Because bare-metal
   toolchains may also populate `p_paddr` as a load address while the generic
   ABI leaves it unspecified, accept only a documented unambiguous pair:
   `p_paddr == 0`, `p_paddr == p_vaddr`, or `p_paddr == p_vaddr -
   0x80000000` for an address in the chosen window. In all cases load at
   `p_vaddr`; refuse any other divergence. This is a project compatibility
   rule, not an ELF rule. Confirm it against a real current devkitPPC fixture
   before freezing the implementation; `elf2dol.c` reads `p_paddr`, while
   Dolphin's loader is permissive and chooses/normalizes `p_paddr` before
   falling back to `p_vaddr`.
5. Require at least one non-empty executable `PT_LOAD` (`PF_X`) containing the
   aligned `e_entry`. Refuse conflicting `PT_LOAD` memory ranges in v0.2, even
   though a general OS loader can handle page-level segment arrangements. This
   flat profile has no page permissions or relocation model, and rejecting
   overlap makes the resulting bytes and BSS order deterministic.

The gABI and PPC ABI define object-file conventions; they do not define a
GameCube operating system, register handoff, exception state, or retail
startup. devkitPro's current `ogc.ld` and `libogc_common.ld` are practical
homebrew toolchain references. Dolphin's
[`ElfReader.cpp`](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/ElfReader.cpp)
and [`DolReader.cpp`](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/DolReader.cpp)
are implementation evidence only. Dolphin's ELF loader validates ranges,
zeroes segment tails, refuses relocatable ELF, and has a permissive address
fallback; those choices are not a correctness oracle and should not be copied
without the stricter project policy above.

## Entry state, time bounds, and completion

Make `homebrew-flat-mem1-1` an explicit direct-entry profile. On creation or
successful replacement load, clear the RAM image, apply file-backed bytes and
zero-fill, set `PC = entry`, initialize exposed GPR/CR state deterministically,
and clear prior terminal/fault state. Document every initial register the
implementation actually models; do not imply that unmodeled LR/CTR/XER/FPU,
MMU, cache, interrupt, or device state matches hardware. The current CPU
interpreter supports a small integer subset listed in
[`synthetic-profile.md`](../../docs/synthetic-profile.md); an admitted guest
must stay in that implemented subset or the project must add and independently
test the exact instructions its original fixture needs. Do not present this as
generic PowerPC, Gekko, or libogc compatibility.

The synthetic route's `GC_COMPLETION_PC` is a test-only boundary and must remain
profile-specific. Do not check it in the new route and do not add a software
exit instruction or magic address just to make the fixture terminate. Have an
original guest write independently expected results to an ordinary RAM
mailbox, then branch to a self-loop. The host runs it with the existing bounded
retired-instruction budget and reads the mailbox; the route reports ordinary
budget exhaustion. This tests loader placement and guest effects without
claiming OS process exit or retail boot behavior.

## API and lifecycle boundaries

Keep the existing `gc_create`, raw-image `gc_load`, reset, inspection, and
synthetic capability behavior intact. Add a named homebrew constructor/load
path with an explicit format argument; do not detect format from an extension
or silently turn a synthetic image into a DOL/ELF. The boundary should look
conceptually like `create_homebrew(format, bytes, size, out)` and
`load_homebrew(machine, format, bytes, size)`. Append separate
`GC_CAP_DOL_LOAD` and `GC_CAP_ELF32_PPC_EXEC_LOAD` bits; the homebrew profile
reports both and retains direct-entry, bounded-advance, and inspection bits.
The existing synthetic profile keeps its present three-bit capability result.
Keep `GC_CAP_BOOT` unavailable: executable direct entry is not IPL, firmware,
disc, or retail boot.

Append `GC_INVALID_EXECUTABLE` for malformed/truncated/out-of-range content and
`GC_UNSUPPORTED_EXECUTABLE` for a valid executable outside the accepted
ELF/profile subset; append any new enum values without renumbering the existing
ABI. Preserve `GC_OUT_OF_MEMORY`, and use `GC_INVALID_ARGUMENT` for invalid
format tags, pointers, or API usage. Every refusal, including parser failure
and allocation failure, must preserve machine RAM/registers/terminal state/the
previous owned load plan and caller outputs. Constructor failure must leave its
output handle untouched.

Parse into a temporary normalized load plan first. Validate all offsets,
address ranges, entry coverage, overlap, type, alignment, and resource caps
before machine mutation. Copy accepted section bytes into machine-owned compact
storage before committing a replacement; after commit, caller bytes may be
changed or freed. A successful replacement resets to the new route state and
new image. `gc_reset` uses the owned plan without allocating. `gc_load` remains
the old fixed synthetic-profile operation; route-specific replacement uses the
new API. This preserves the old no-allocation promise for legacy `gc_load`
while making any new allocation/failure behavior explicit on the additive
loader API.

Keep host filesystem access out of the loader: callers provide a bounded byte
span. This is a native in-process trust boundary, not a security sandbox.
Reject malformed/unbounded input before it can trigger out-of-range reads,
integer wrap, oversized allocation, or unbounded parser work.

## Component boundaries and flow

```text
host-owned input bytes + explicit format
                │
                ▼
       bounded DOL / ELF reader
                │ validate and normalize
                ▼
     owned load plan (segments + BSS)
                │ successful commit only
                ▼
 named homebrew profile + 24 MiB cached MEM1 RAM
                │ PC=entry, deterministic exposed state
                ▼
   existing bounded interpreter / read-only inspection
```

Keep format decoding separate from machine reset/application. A shared internal
segment-plan type should carry source span/copy, destination address, file
size, memory size, and executable classification; DOL and ELF decoders remain
format-specific. The machine owns the validated plan and guest RAM. No loader
module opens files, adds OS services, runs firmware, or advances guest
instructions.

## Verification implications for phase planning

Use only project-authored source and generated bytes; admit source, assembler
and linker versions/commands, generated hashes, license/provenance, and an
independent expected-result source separately. Do not include firmware, game
images, SDK code, raw saves, or SDK-derived binaries. A practical fixture is a
tiny original assembly guest assembled to ELF and converted to DOL with
devkitPro's open toolchain. Its code should use only the currently implemented
instruction subset, write a result mailbox, and idle-loop. This proves a
source-built format path, not general devkitPro/libogc software support.

Required positive and refusal cases:

- Load equivalent source-built DOL and ELF artifacts and assert the same
  independently specified mailbox values, loaded bytes, zeroed BSS, PC, and
  reset state. Exercise the actual published API from an installed consumer.
- Test DOL section file bounds, destination bounds and wrap, BSS end/overlap,
  entry alignment/containment, and all text/data slot handling.
- Test ELF identity/class/endianness/type/machine/header sizes, program-header
  table bounds/count, PT_LOAD file/memory bounds, `filesz > memsz`, alignment
  congruence, unsupported headers, `p_paddr` accepted forms and mismatch,
  entry outside executable bytes, overlapping segments, and no loadable segment.
- Before each homebrew load refusal, place a machine in partial-run,
  mailbox-modified, fault, or previously loaded states. Assert registers, RAM,
  terminal result, caller outputs, and the next reset's restored image are
  unchanged. Separately preserve the legacy synthetic completion/fault refusal
  tests. Add malformed-content and OOM controls where deterministic allocation
  injection is available.
- Cover exact MEM1 endpoints, one byte beyond each end, a section ending at
  `0x81800000`, address-add overflow, zero-size edge cases, and unavailable
  physical/uncached aliases. Confirm the old 4 KiB contract and fixed
  `GC_COMPLETION_PC` behavior remain unchanged.
- Verify repeated reset and split bounded advances reproduce identical state.
  On the homebrew route, the mailbox fixture must stop only through its caller
  budget/self-loop; no synthetic completion address may be observed.

Digest and repeated-run agreement establish reproducibility, not hardware
accuracy. Dolphin agreement is not an independent silicon oracle. Physical
GameCube testing and a wider instruction/device implementation are outside
this route.

## Footguns and reopen conditions

| Footgun | Prevention / reopening condition |
|---|---|
| Widening `GC_RAM_SIZE` globally | Keep the synthetic profile fixed; tests and `GC_COMPLETION_PC` are tied to it. Add a separate profile and route. |
| Treating `p_paddr` as universally meaningful or silently OR-ing address bits | The generic ABI leaves it unspecified; devkitPro/Dolphin show ecosystem-specific use. Accept only the documented compatible pairs and verify against an actual toolchain output. Reopen if a valid intended compiler emits another consistent convention. |
| Confusing ELF sections with loadable image | Load only `PT_LOAD`; validate file/memory ranges and zero-fill. Ignore only explicitly harmless metadata. |
| Letting header order determine overlaps or BSS contents | Reject intersecting memory extents in this flat v0.2 profile. Reopen only for a demonstrated toolchain image that needs page-granular overlap semantics. |
| Assuming DOL IPL alignment/loader rules prove this route is console boot | Define explicit project checks and call the route homebrew direct entry. Retail IPL/apploader remains separate. |
| Reusing the synthetic completion sentinel | Make completion detection conditional on the synthetic profile; use bounded mailbox observation and an idle loop for the new fixture. |
| Allocating 48 MiB of fixed RAM and pristine RAM per instance | Keep 24 MiB RAM plus compact owned segment payload; quantify reset and peak memory on actual fixtures before optimizing further. Reopen the smaller window only for measured resource pressure. |
| Claiming default libogc software works because its linker addresses fit | Loader placement does not supply CRT state, instructions, exception vectors, MMIO, cache behavior, GX, VI, audio, or OS calls. Keep fixtures freestanding and claims exact. |

## Sources

- [ELF Generic ABI: Program Header](https://refspecs.linuxfoundation.org/elf/gabi4+/ch5.pheader.html) — PT_LOAD layout, sizes, zero-fill, `p_vaddr`, `p_paddr`, `p_align`.
- [PowerPC Processor ABI Supplement](https://refspecs.linuxfoundation.org/elf/elfspec_ppc.pdf) — ELF32 big-endian identification and `EM_PPC`.
- [devkitPro `gamecube-tools/elftool/elf2dol.c`](https://github.com/devkitPro/gamecube-tools/blob/master/elftool/elf2dol.c) — current source implementation for ELF-to-DOL fields and segment/BSS classification.
- [devkitPro GameCube `ogc.ld`](https://github.com/devkitPro/devkitppc-crtls/blob/main/ogc.ld) and [`libogc_common.ld`](https://github.com/devkitPro/devkitppc-crtls/blob/main/libogc_common.ld) — homebrew link start, loadable text/data/BSS layout, arena high address.
- [devkitPro `libogc` `system.h`](https://github.com/devkitPro/libogc/blob/master/gc/ogc/system.h) and [`system.c`](https://github.com/devkitPro/libogc/blob/master/libogc/system.c) — cached/uncached base conversions and 24 MiB MEM1 constant.
- [Dolphin `ElfReader.cpp`](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/ElfReader.cpp) and [`DolReader.cpp`](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/DolReader.cpp) — mature emulator loader implementation evidence only; not hardware authority.
