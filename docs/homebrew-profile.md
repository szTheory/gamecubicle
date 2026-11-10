# Original homebrew direct entry

## Scope

`homebrew-flat-mem1-1` is a project-defined flat direct-entry environment for an
original project-assembled DOL. It proves neither retail startup nor general
GameCube homebrew compatibility. Phase 4 implements DOL only; ELF selection is
explicitly refused until its own implementation and evidence exist.

## Initial state

Each homebrew instance owns 24 MiB at `[0x80000000, 0x81800000)`. RAM starts zero;
declared file-backed text/data are copied to their destinations and BSS stays
zero. PC is the checked file entry; all 32 exposed GPRs and CR are zero.
No stack, CRT, small-data pointers, LR/CTR/XER/FPU, firmware low memory, devices,
exceptions or console startup state is supplied or qualified. This profile has
one cached-address window, without physical/uncached aliases or MMU/BAT/cache
simulation. All RAM is writable/executable with immediate unified visibility.
The selected size/address convention does not qualify hardware behavior.

The existing restricted integer instructions and exact retirement/fault rules
remain those in [the synthetic instruction subset](synthetic-profile.md).
Retired instructions are work units, never hardware cycles. Homebrew has no
synthetic completion address: a guest can loop indefinitely while each call
remains bounded by `GC_MAX_BUDGET`. The caller observes semantic RAM effects.

## Native API and ownership

Call `gc_create_homebrew(GC_CONTENT_DOL, bytes, size, &machine)` to select the
route. `gc_query_profile` returns its enum, static immutable name and RAM range;
the name remains valid for program lifetime. `gc_load_homebrew` replaces content
only in a homebrew instance. Existing `gc_create`/`gc_load` remain synthetic raw
image operations; cross-profile replacement is refused. Destroy accepts NULL.

Creation and replacement copy accepted payload before returning. The caller can
modify/free source bytes afterward. A compact owned plan retains only admitted
file-backed bytes, placement/zero-fill metadata and entry. Reset clears RAM,
reapplies that owned plan, zeroes registers and restores entry/fault state
without allocating. A small fixture therefore uses one 24 MiB RAM store plus a
small payload; maximal payload can add 24 MiB, and replacement temporarily owns
both old and candidate payload. No second fixed full-RAM snapshot is retained.

All refusals preserve caller outputs, complete live RAM/registers/PC/profile,
terminal/fault state and future-reset content. Invalid host arguments return
`GC_INVALID_ARGUMENT`; malformed/truncated/out-of-range DOL returns appended
`GC_MALFORMED_CONTENT`; unavailable format/profile operations return appended
`GC_UNSUPPORTED_CONTENT`; failed ownership allocation returns `GC_OUT_OF_MEMORY`.
Existing status values are unchanged. Unknown formats are unsupported.

Synthetic capabilities remain exactly 7. Homebrew capabilities are direct entry,
bounded advance, inspection and `GC_CAP_DOL_LOAD` (512), totaling 519. Boot and
all device capabilities remain unavailable. Negotiation performs no operation.
All calls are synchronous and caller-serialized; buffers must be valid,
accessible and non-overlapping. In-process embedding is not a native-pointer
security sandbox. There is no asynchronous cancellation/recovery promise.

## DOL subset and bounds

Parse the 0x100-byte big-endian header as seven text and eleven data slots,
BSS address/size, and entry. Empty slots (and empty BSS) ignore irrelevant
fields. Each nonempty file span starts at/after 0x100 and fits supplied bytes;
each guest span fits the selected RAM window. Subtraction-based checks precede
pointer formation and copying. Bytewise parsing accepts unaligned host bytes.

Reject intersecting guest text/data/BSS spans; exact adjacency is accepted.
Source payload spans can reuse file bytes. At least one complete text instruction
must contain the aligned entry: data, BSS, gaps and an incomplete final word
cannot be entry. Other section lengths/addresses need no invented IPL alignment
restriction; actual guest fetch/data accesses retain the interpreter's rules.
Trailing bytes/padding are ignored within the input cap. No filesystem I/O occurs.

Caps are project resource policy: 32 MiB input, 18 DOL file sections, 24 MiB total
mapped/loadable extents and file-backed reset payload. Oversized declared input
is refused before reading the supplied span; accepted-size spans must be fully
accessible. Parser work is bounded by fixed header slots and validated payload.

## Fixture and independent expectations

[Original mnemonic source](../fixtures/original-dol.s) is encoded by a small
[project-owned builder](../tools/build_dol.py) using Python's standard library.
Its grammar accepts only the used integer forms, literals, labels and fixed
text/data/BSS directives. It is not GNU/LLVM assembly or C compiler output and
does not establish devkitPPC, elf2dol, C/EABI or libogc interoperability.

[Separately authored goldens](../fixtures/original-dol-golden.json) pin encoded
words and field positions. Text is 60 bytes at 0x80003100, entry is 0x80003104,
data is 12 bytes at 0x80004000 and BSS is 16 bytes at 0x80005000. The skipped
leading unsupported word tests the declared entry. Input 6 is loaded from data;
`6+5+4+3+2+1=21`. Mailboxes 0x80004004/0x80004008 become 21; r3=0,
r4=r6=21, r5=0x80004000, r7=0 and CR=0x20000000. Four setup instructions,
six four-instruction iterations and four final memory/branch instructions take
32 steps to the idle loop at 0x80003138. The decoy does not execute.
Additional work loops with ordinary budget exhaustion. Native assertions are
hand-authored independently of generated bytes and emulator output.

[Admission](../fixtures/original-dol.json) records exact source/builder/golden and
product digests, commands, observed tools and separate source/tool/expectation/
generated-byte local rights ancestry. There are no third-party assets, copied
tools, firmware, games, SDK or guest runtime. Local validation grants no project
license, redistribution or publication authority. Digests/schema establish
identity/consistency, not authorship truth, hardware accuracy or authenticity.
Re-admission is explicit reviewed maintenance; checks never repair expectations.

## Reproduction and automated evidence

```sh
python3 tools/build_dol.py --build-dir build --generate
python3 tools/build_dol.py --build-dir build --check
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

Generated DOL/header stay in the build tree. Canonical checks require the original
synthetic inventory, a separate ten-case homebrew inventory and the existing
host-harness inventory. Missing/duplicate/skipped/zero-check cases, wrong words,
layout, semantic expectation, insufficient budget, missing products and
contradictory provenance fail explicitly. Normal checks retain installed and
relocated **synthetic** consumption with exact archive/header identity; new-route
installed evidence is deferred to phase 6. Both native executables and core
sources must actually compile/link/run with ASan/UBSan in the instrumented lane.
Fresh producer receipts bind new parser/private header/tool/fixture/test inputs;
an isolated actual changed-parser probe verifies standalone stale rejection.

## Edge dispositions

The generic planning probe is retained unchanged. Its two unclassified profile
rows remain raw flagged assumptions; these explicit contract/evidence
dispositions establish the bounded behavior, not a new probe classification.

| Probe | Concrete boundary/check | Limit |
|-------|-------------------------|-------|
| PROFILE-01 / unclassified | profile_contract, dol_semantics, startup/range inspection | Project flat state, no hardware startup claim |
| PROFILE-02 / unclassified | exact legacy native inventory, numeric/capability and cross-route tests | No ABI publication/support promise |
| DOL-01 / empty | dol_empty_slots and refused empty executable | Empty slots differ from an empty executable |
| DOL-01 / encoding | literal BE goldens, exact loaded bytes and independent semantic result | Only authored forms, not external-toolchain proof |
| DOL-01 / ordering | fixed slot parse, discontiguous destinations, pairwise overlap refusal | No load-order override semantics |
| DOL-02 / adjacency | dol_overlaps and dol_entry test exact endpoints | Complete entry instruction required |
| DOL-02 / precision | dol_file_bounds and dol_guest_ranges check overflow/size/window endpoints | Bounded campaign/allocation injection follow in phase 5 |
| DOL-02 / concurrency | profile_isolation interleaves instances | Same-instance calls are serialized by caller |

## Qualification limits and sources

Phase 4 qualifies only its selected local DOL slice. Full cross-format lifecycle,
allocation-failure injection and mutation campaign belong to phase 5. No hosted
CI, hardware/cycles, external producer, ELF, firmware/disc boot, region/revision,
MMU/cache, FPU/paired-single, GX/VI, SI, DSP/ARAM/audio, DI/EXI/persistence,
game compatibility, LibFuturo adoption, publication or software release is implied.
Physical hardware and hosted execution were not observed.

- [devkitPro elf2dol implementation](https://github.com/devkitPro/gamecube-tools/blob/master/elftool/elf2dol.c) and [Dolphin DOL reader](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/DolReader.cpp): public implementation conventions, not a normative Nintendo DOL specification or code copied here.
- [devkitPro system definitions](https://github.com/devkitPro/libogc/blob/master/gc/ogc/system.h) and [Nintendo specifications](https://www.nintendo.co.jp/ngc/specific/index.html): memory conventions/hardware overview, not qualification of this flat profile.
- [NXP MPC750 manual](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf): family instruction/encoding reference, not a full Gekko/hardware oracle.
- [Current diagnostic qualification](qualification.md): previous synthetic/package evidence and known host/tool limits.
