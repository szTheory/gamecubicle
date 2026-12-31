# Original homebrew direct entry

## Scope

`homebrew-flat-mem1-1` is a project-defined flat direct-entry environment for an
original project-assembled DOL/static PowerPC ELF and two exact admitted
externally compiled freestanding C ELFs: the caller/callee fixture and the
software-surface fixture. The former has native and installed/relocated consumer
evidence; the surface now also has installed/relocated consumer and host-file
evidence. Native surface tests run in both normal and sanitizer lanes. Neither proves retail
startup nor general GameCube homebrew compatibility. Explicit container selection
and the narrow subsets below are part of this project profile.

## Initial state

Each homebrew instance owns 24 MiB at `[0x80000000, 0x81800000)`. RAM starts zero;
declared file-backed text/data are copied to their destinations and BSS stays
zero. PC is the checked file entry; all 32 exposed GPRs, CR and separate LR/CTR are zero.
No stack, CRT, small-data pointers, XER/FPU, firmware low memory, devices,
exceptions or console startup state is supplied or qualified. This profile has
one cached-address window, without physical/uncached aliases or MMU/BAT/cache
simulation. All RAM is writable/executable with immediate unified visibility.
The selected size/address convention does not qualify hardware behavior. The separate
`homebrew-vi-1` profile adds coherent uncached aliases, one hardware window, a model
clock, a polled video-interface register file and a field-end snapshot of the
programmed external frame buffer with a raw frame API (capability value 7719; this flat
profile's 1543 and the synthetic 7 are unchanged); it is specified in
[its own document](homebrew-vi-profile.md), and none of it applies to this flat profile.

The existing restricted integer instructions and exact retirement/fault rules
retain [the synthetic instruction subset](synthetic-profile.md); the homebrew-only
call/LR/update-store additions are specified in the compiled-fixture section below.
Retired instructions are work units, never hardware cycles. Homebrew has no
synthetic completion address: a guest can loop indefinitely while each call
remains bounded by `GC_MAX_BUDGET`. The caller observes semantic RAM effects.

## Measured homebrew integer forms

Homebrew additionally accepts five general instruction forms observed in the
admitted compiler-built surface program: `rlwinm` with Rc=0 and any SH/MB/ME
rotation/mask fields; `lwzx` with Rc=0, RA=0 as a zero base, modular RA+RB
addressing, and an aligned mapped four-byte read; exact `mtctr` SPR 9 with Rc=0;
`bc` with BO=16, AA=0 and LK=0, which decrements CTR modulo 2^32, ignores BI,
and branches only when the new CTR is nonzero; and `cmpli` restricted to CR0,
L=0 and reserved=0, which compares the GPR unsigned with the zero-extended
16-bit immediate and preserves other CR fields. Rotation, mask, indexed address
and comparison operands are sampled before destination changes. Unsupported
encodings and invalid indexed addresses leave instruction state unchanged.
CTR is exposed through the additive `gc_count_registers` inspector and resets
to zero. These forms are rejected by the synthetic profile. They establish only
the measured integer subset needed by this fixture, not general PowerPC or Gekko
compatibility.

### Probed forms of the draft video guest

Twelve further forms are the complete `Implement` list of the scanout cut gate
decision (probe report `fixtures/vi-probe/probe-report.json`). That decision counted the new instruction forms emitted when the
pinned producer compiled an original, unadmitted draft of the later video guest
(`fixtures/vi-probe`); nothing executed the draft and its video register indices
are placeholders. The forms are `andi.`, `stbx`, `cmpl`, `subf`, `or`, `lwzux`,
`sync`, `eieio`, `dcbf`, `stb`, `lhz` and `sth`, and nothing else was added: carry,
divide, XER, floating-point and every neighbouring load, store, logical, shift and
arithmetic encoding stay refused (forty-four neighbouring encodings are pinned as
refused). Each form runs only on the homebrew profile. The synthetic profile
refuses every one of them, with every field of synthetic state unchanged and
capability value 7 unchanged; the homebrew capability value 1543 and the public
header are unchanged too.

| Form (primary/extended opcode) | Behavior | Refused or faulting variants |
|---|---|---|
| `lhz` (40) | Effective address `(RA\|0)` plus the sign-extended displacement; reads an aligned mapped big-endian halfword and zero-extends it into RD. RD may equal RA. | Misaligned or unmapped address faults. |
| `stb` (38) | Same address rule; stores the low byte of RS. | Unmapped address faults; byte accesses need no alignment. |
| `sth` (44) | Same address rule; stores the low halfword of RS. | Misaligned or unmapped address faults. |
| `stbx` (31/215) | Address `(RA\|0)+RB`; stores the low byte of RS. | Bit 31 set is unsupported; unmapped address faults. |
| `lwzux` (31/55) | Address `RA+RB`; aligned mapped word load. RA receives the address only after the load succeeded. | RA=0 and RA=RD are unsupported before the address is formed; bit 31 set is unsupported; misaligned or unmapped address faults. |
| `andi.` (28) | RA gets RS ANDed with the zero-extended 16-bit immediate, and CR0 is always recorded: GT for a nonzero result, EQ for zero, LT and SO clear. Other CR fields are preserved. | None: every encoding is defined. |
| `cmpl` (31/32) | Unsigned compare of RA with RB into CR0 (SO clear); other CR fields are preserved. `cmplw` is this form. | A nonzero crfD, L=1, the reserved bit or bit 31 is unsupported. |
| `subf` (31/40) | RD gets RB minus RA modulo 2^32. `sub` is this form with swapped operands. | OE=1 or Rc=1 is unsupported: there is no XER and no CR1. |
| `or` (31/444) | RA gets RS ORed with RB. `mr` is this form. | Rc=1 is unsupported. |
| `sync` (31/598), `eieio` (31/854) | Retire as no-ops only as the exact words `0x7C0004AC` and `0x7C0006AC`. This profile has one cached window with immediate unified visibility, so no ordering effect exists to model. | Any other bit pattern is unsupported. |
| `dcbf` (31/86) | Address `(RA\|0)+RB` must lie in one mapped byte; the instruction then retires and changes no data. There is no cache model. | Nonzero reserved fields or bit 31 are unsupported; an unmapped address faults. |

These policies are project definitions, not hardware observations. Halfword
accesses require 2-byte alignment, mirroring the existing word rule; byte accesses
do not. The `dcbf` address check is a project choice that keeps a guest pointer
error visible until a cache model exists. Every alignment and mapping refusal goes
through the same internal accessor paths as the earlier word accesses. A refused
or faulting word stops the call with the existing unsupported or memory-fault
status, does not retire that word, leaves the PC at it and leaves every GPR, CR, LR,
CTR and RAM byte unchanged. The stop is sticky until reset and behaves
identically after reset. For `lwzux` the address register changes only after the
access succeeded. No carry form was probed, so no XER carry state exists and
`gc_registers` keeps its 136-byte layout.

The time-base words are not among the twelve forms. `mfspr` (extended opcode 339)
naming time-base register 268 or 269 and the ISA-named `mftb` (extended opcode 371)
naming the same registers (the words `0x7C6C42A6`, `0x7C6D42A6`, `0x7C6C42E6` and
`0x7C6D42E6`) are refused on the synthetic profile and on this flat profile with
all state unchanged, and `forms_time_base_refused` pins that. The pinned producer
spelled the draft guest's low time-base read as `mfspr` 339 with register 268
(words `0x7C0C42A6` and `0x7FCC42A6`), not as `mftb`, so the time-base read accepts
both encodings. Both are implemented only on the separate `homebrew-vi-1` profile,
where they read the low or high word of a model time base (model ticks of retired
work, never hardware cycles); see [that profile](homebrew-vi-profile.md). Their
values depend on that model clock, so the gate decision recorded them as an
explicit exception to the rule that each required form is independently verified when
it is first admitted: at the scanout cut they were verified only as refusal plus an
ISA-derived field classification, and their value semantics are verified on
`homebrew-vi-1` only (`tests/time_mmio_api.c`).

Every other form above is covered by the `forms_api` inventory: twelve named cases
(`forms_byte_half_loads`, `forms_byte_half_stores`, `forms_update_indexed`,
`forms_logical`, `forms_arithmetic`, `forms_compare_record`, `forms_barriers`,
`forms_memory_edges`, `forms_memory_refusals`, `forms_nonmemory_refusals`,
`forms_synthetic_refused` and `forms_time_base_refused`). Instruction words and
expected values are literals tagged with an id; the separate stdlib script
`tools/forms_reference.py` re-derives each tag from the PowerPC pseudo-code and the
MPC750 field layouts without sharing code with the core, and
`python3 -I tools/forms_reference.py --check tests/forms_api.c` fails on any
changed, missing, duplicated or unknown tag. `tools/check.py` runs that command and
the script's `--self-test` before the build in both canonical lanes (stdlib only,
well under a second), and proves the stage itself refuses a changed literal, a
dropped tag, an absent script and a zero-vector pass; the `forms_api` executable is
also a mandatory part of both lanes. Because the stage runs in the gate, a literal
edited together with the emulator no longer passes. The semantics were derived from
the instruction-set documents and agree with the emulator by test; no original
hardware was observed.

This is the measured subset for the probed draft guest, not general PowerPC or
Gekko compatibility. It establishes no floating-point or paired-single, cache,
ordering, MMU, exception, time or memory-mapped device behavior.

The later admitted video guest (`fixtures/vi`, 2,128 bytes) was compiled once by the
same pinned producer and re-probed with the unchanged counting rule before admission.
Its probe record in `fixtures/vi/admission.json` shows 237 text words with no floating-point
opcode, no undefined symbol, no unclassified word and no time-base word, and exactly seven
new forms against the pre-Phase-13 set: `or` (26 uses), `lwzux` (1), `lhz` (3) and `sth` (9)
as semantic forms (four, against a bound of ten) and `sync` (4), `eieio` (1) and `dcbf` (1)
as no-op class (seven new forms in total, against a bound of twelve). Every one of them is
on the twelve-form list above and the gate would have refused a form outside it; the forms
the guest compiled to that were already implemented are `addi` (63), `bl` (25), `lwz` (19),
`stw` (17), `bc` (16 in two spellings), `addis` (13), `cmpli` (12), `bclr` (7), `ori` (5),
`b` (3), `stwu` (3), the `mtspr` and `mfspr` moves of SPR 8 and 9 (7), `cmpi` (1) and
`rlwinm` (1). The guest reads no time base. Counts describe that one compile and are not a
statement about other compilers or sources; the guest itself is specified in
[the VI profile document](homebrew-vi-profile.md#xfb-latch-and-frame-api).

### Forms of the compiled SI guest

Three further forms run on the homebrew profiles, found by the amended gate probe of the admitted SI guest
(`fixtures/si-probe/probe-report.json`): `bclr` with BO 12 and LK 0 (return to the link register when the named
condition-register bit is set), `rlwimi` with Rc 0 (rotate the source left, then insert it under a mask
into the destination, keeping the bits outside the mask) and `stwux` with Rc 0 (an indexed store with update).
They are decoded from their fields for any register choice, not matched against the compiled words; the
compile that was admitted produced six refused words that differ only by register fields. Only the forms are
admitted, so the "twelve forms" above remain the earlier list and these three come on top of it.

| Form (primary/extended opcode) | Behavior | Refused or faulting variants |
|---|---|---|
| `bclr` (19/16) | With BO 12 the branch is taken when CR bit BI is set. The target is LR with its low two bits cleared; otherwise the next instruction runs. LR is not changed. | Any other BO, LK set, a nonzero branch-hint field or reserved bits are unsupported; `bcctr` and `bclrl` stay refused. |
| `rlwimi` (20) | RA gets `(ROTL32(RS, SH) AND mask) OR (RA AND NOT mask)` with the mask built from MB and ME, wrapping when MB is above ME. RA = r0 is a register here, not zero. | Rc = 1 is unsupported: there is no CR0 record for this form. |
| `stwux` (31/183) | Address `RA+RB`; stores RS as an aligned mapped word. RA receives the address only after the store succeeded, and RS = RA stores the old value. | RA = 0 and Rc = 1 are unsupported; a misaligned, wrapped or unmapped address faults with RA and memory unchanged. |

The synthetic profile refuses every one of them with its state unchanged. Independent vectors from the
instruction-set pseudo-code (`tools/forms_reference.py`, which shares no code with the core) cover edge shifts,
masks that wrap, both register variants of the compiled rotate-insert words and the first and last mapped
words for the store; nine tagged neighbour encodings are pinned as refused. These policies are project
definitions: the semantics come from the instruction-set documents and agree with the core by test, with no
hardware observed. They do not establish general PowerPC or Gekko compatibility.

## Compiled software-surface fixture

`fixtures/surface/fixture.elf` is the separately admitted original C loop that
writes a64×48, stride128, packed `Y0,U,Y1,V` surface in guest RAM from runtime
palette data. Native checks compare every baseline/alternate byte, zero startup,
partial progress, mailbox and idle PC at1629 retirements. Existing memory
inspection copies these bytes; no core frame API or video capability is enabled.
This is software-produced image data, not GX/EFB/VI or timed scanout. The normal
package gate now runs this exact ELF through the same two installed consumers and
checks the resulting direct-Y PGM; see the
[installed output contract](#installed-surface-output-contract).

Offline validation consumes the exact admitted ELF without a guest compiler:

```sh
python3 tools/build_surface.py --build-dir build --check
```

Explicit replay requires the separately obtained, pinned admitted archive and
byte-compares without updating fixture/admission:

```sh
python3 tools/build_surface.py --build-dir build-surface-replay --rebuild --archive "$GAMECUBICLE_SURFACE_ARCHIVE"
```

Source, recipe, independent oracle, toolchain, product inventory and separate
rights records live in `fixtures/surface/`. Installed and relocated consumer
evidence is distinct from the native surface proof.

## Native API and ownership

Call `gc_create_homebrew(GC_CONTENT_DOL, bytes, size, &machine)` or select
`GC_CONTENT_ELF` explicitly to load that container. `gc_query_profile` returns its enum, static immutable name and RAM range;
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
`GC_MALFORMED_CONTENT`; unsupported ELF identities/features and unavailable
format/profile operations return appended
`GC_UNSUPPORTED_CONTENT`; failed ownership allocation returns `GC_OUT_OF_MEMORY`.
Existing status values are unchanged. Unknown formats are unsupported.

Synthetic capabilities remain exactly 7. Homebrew capabilities are direct entry,
bounded advance, inspection and `GC_CAP_DOL_LOAD` (512) and `GC_CAP_ELF_LOAD` (1024), totaling 1543. Boot and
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

## Static ELF subset

Accept ELF32 big-endian EM_PPC(20) ET_EXEC(2), both version fields 1,
SystemV OSABI/ABIversion 0 and e_flags 0. Unsupported identities/features yield
GC_UNSUPPORTED_CONTENT; malformed magic, structure, table/count/extent/entry,
address-pair and alignment conflicts yield GC_MALFORMED_CONTENT. Header sizes
are exactly 52 and program-record size 32; count is 1..32, e_phoff is at or after 52
and the whole table must fit supplied bytes before any record pointer is formed.

Only PT_LOAD creates mappings. Placement uses p_vaddr inside the cached window;
p_paddr is accepted only as 0, equal virtual address or corresponding physical
offset (vaddr-0x80000000). This is a narrow project policy, not current devkitPPC
producer interoperability evidence. Require filesz<=memsz, complete file/memory
ranges, known PF_R/W/X bits, and align 0/1 or a power of two with matching low
address/offset bits. Reject overlapping memory spans, including zero tails;
source file bytes may be reused. Zero-file nonzero-memory spans are checked
zero-fill mappings. Both sizes 0 ignores other fields of that empty PT_LOAD.
Flags determine executable entry eligibility; RAM has no page protection.

Entry is aligned and inside four complete executable file-backed bytes. Gaps,
nonexecuting data, incomplete tails and zero-fill-only bytes cannot supply it.
PT_NULL/PT_NOTE/PT_PHDR metadata fields are ignored without following payloads;
all other segment mechanisms, including dynamic/interpreter/TLS, are unsupported.
Section-table metadata is entirely ignored, even nonsensical/out-of-file fields,
without dereferencing it. No section-based loading or relocation is performed;
linked ET_EXEC section metadata is not a claim of runtime relocation support.

## Fixture and independent expectations

[Original mnemonic source](../fixtures/original-dol.s) is encoded by a small
[project-owned builder](../tools/build_dol.py) using Python's standard library.
Its grammar accepts only the used integer forms, literals, labels and fixed
text/data/BSS directives. It is not GNU/LLVM assembly or C compiler output and
does not establish devkitPPC, elf2dol, C/EABI or libogc interoperability.

[Separately authored goldens](../fixtures/original-dol-golden.json) pin encoded
words and field positions. DOL text is 60 bytes at 0x80003100, entry is 0x80003104,
data is 12 bytes at 0x80004000 and BSS is 16 bytes at 0x80005000.
ELF independently pins two PT_LOAD records: text at file offset 0x100 with 60 bytes,
data at file offset 0x180 with 12 bytes and 0x1010 memory bytes ending at 0x80005010;
flags 5/6 and alignment 4, physical-offset p_paddr pairs. Original source and DOL
bytes remained identical when the ELF writer was added. The skipped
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

Generated DOL/ELF and byte-array headers stay in the build tree. Canonical checks require the original
synthetic inventory, a separate eighteen-case container/homebrew inventory, seventeen
compiled native cases, ten offline compiler-fixture controls, eight private allocation
cases, the twelve-case `forms_api` measured-forms inventory (with its own wrong-result
control) and the existing host-harness inventory. Passed-output capture is bounded to 1 MiB
so the complete strict JSON reports survive CTest output limits. Missing/duplicate/skipped/zero-check cases, wrong words,
layout, semantic expectation, insufficient budget, missing products and
contradictory provenance fail explicitly. Normal checks execute synthetic, DOL, original
ELF and compiler-built ELF through independent installed and relocated consumers, retaining exact compiled-header/archive and caller-fixture
identities. Fixture files stay caller-owned outside producer/consumer/install trees. All native executables and core
sources must actually compile/link/run with ASan/UBSan in the instrumented lane.
Fresh producer receipts bind new parser/private header/tool/fixture/test inputs;
isolated actual changed-parser/private-header and missing-ELF-product probes verify
standalone stale/missing rejection and removal of an old pass receipt.

## Private allocation evidence

A noninstalled test target compiles the actual core sources with GC_TEST_ALLOCATIONS.
Its separate allocation executable controls a bounded fail-at index and observes
attempt/outstanding counts; normal native tests and consumers link the normal core.
Constructor payload, machine and RAM allocations (three per flat homebrew constructor,
four per `homebrew-vi-1` constructor, which also owns the field-end latch buffer)
and the single replacement-payload allocation are each failed deterministically.
A control beyond the last allocation succeeds. Rejected arguments/malformed/unsupported
content allocate nothing and preserve their specific error even with failure armed.

Replacement proof crosses both candidate/prior formats and partial-progress,
unsupported-instruction, data-fault and fetch-fault states. It compares complete RAM,
registers/PC/CR/profile/capabilities, sticky fault details and future reset against
an uninjected control. Repeated reset, inspectors and capability calls make zero
ownership-allocation attempts; an immediately subsequent allocating call still fails
at the armed site. Candidate ownership is released on every failure; live objects
remain isolated, and outstanding ownership returns to zero after destruction.

Both lanes require these eight named active cases. Compile commands require the macro
only on private test targets, actual sanitizer flags/linkage cover both core variants,
and parsed defined-global symbols provide a positive private-control and negative
normal-archive check. The configured local CMake symbol tool is used without downloads.
Normal install/export contains only the production library/public header; private
header/variant files are refused by the package inventory. Exact archive/header identity
carries that exclusion through installation/relocation. The library's ordinary interface
contains no allocator hooks or global failure policy.

## Installed caller proof

The standalone consumer includes only the installed public header and C standard
library. Its no-argument mode preserves synthetic 15/15 after 28 instructions; explicit
DOL/ELF file paths additionally require both 21/21 results, zero startup/BSS/tails,
sentinel input data, caps 1543, decoy and 64-step idle exhaustion, with reset replay after
input erasure. The legacy reader caps input at 512 bytes; core cap remains32 MiB.
Explicit `--compiled path` uses a separate1024-byte bound for the exact796-byte ELF,
checks zero startup/stack/LR, literal 29 at 25 retirements, restored SP/LR and owned
repeated reset. It runs through each of the same two installed consumer builds.

Package qualification copies source and admitted fixture files outside producer trees,
checks actual caller hashes before each positive prefix run and compiles twice: initial
and relocated, old prefix absent. Each build runs legacy and full modes with exact
outputs. Missing paths and wrong-container arguments must return their specific input
marker/exit and exact partial output; arbitrary assertion, core allocation failure,
crash or partial successful output cannot qualify. Reader 0/512/513-byte boundaries also
run on the already-built initial executable, adding no builds. Compiled-mode controls
cover missing argument/file, DOL-as-ELF,0/1024/1025-byte boundaries and a valid modified
ELF computing30, which must produce the specific semantic-failure marker.

Current receipts require every prefix/route, fixture/archive/header identity and original
conflict/wrong-prefix/path/private exclusions. Incomplete/duplicate/incorrect maps and
actual stale/missing source/artifacts remove prior pass receipts before refusal. Workflow
configuration is bound too; a matching digest still cannot conceal a no-op command.
See [qualification](qualification.md) for reproduction and measured-cost policy.

## Surface fixture provenance

The installed surface route consumes the admitted 1080-byte
[ELF product](../fixtures/surface/fixture.elf), built from the original
[guest source](../fixtures/surface/surface.c), [startup](../fixtures/surface/start.s)
and [linker layout](../fixtures/surface/link.ld). Its [recipe](../fixtures/surface/recipe.json),
[admission](../fixtures/surface/admission.json) and independent
[oracle](../fixtures/surface/oracle.json) separately identify producer inputs,
flags/tool identity, generated bytes, rights, runtime behavior and expected results.
Canonical offline checks validate these records without running the guest producer.

At runtime the guest reads the original four-word baseline palette
`0x10801080, 0x50805080, 0xa080a080, 0xeb80eb80` and writes a 64×48 surface with
128-byte rows in `Y0,U,Y1,V` groups. Its literal baseline Y bands are
`16, 80, 160, 235`, 12 rows each, with U and V equal to 128. The alternate runtime
palette uses Y bands `32, 96, 176, 224`. The admitted product stores no image
bytes; it creates them from guest runtime input. The 6144-byte surface starts at
`0x80005000`; its 16-byte palette input is at `0x80004000` in the project's flat profile.

Completion is semantic: mailbox value 1 at `0x80006800` and PC `0x8000310c`
mark the guest's ordinary idle loop after 1629 retired instructions. The consumer
uses a total bound of 4096 retired instructions, then reads the complete raw
surface through `gc_read_memory` and compares every Y/chroma byte with the literal
baseline before it creates a host file. Homebrew reports budget exhaustion in
the idle loop; it does not return `GC_COMPLETE`. Retired work is not hardware time.

## Installed surface output contract

Run the standalone consumer with a fresh output path:

```sh
<installed-consumer> --surface fixtures/surface/fixture.elf build/surface.pgm
```

The route has its own cap-plus-one reader and requires exactly 1080 bytes. It
does not change the 1024-byte `--compiled` route, 512-byte legacy routes or the
zero-argument synthetic mode. It requires the named homebrew profile and exact
capability contract, executes the copied ELF, then copies all 6144 raw bytes using
the installed public API. Only after semantic completion and the full independent
raw-byte comparison does it construct a 3085-byte P5 file: fixed header
`P5\n64 48\n255\n`, followed by 3072 bytes formed from each stored Y0/Y1 pair.

The raster maps stored Y codes directly. It is not a calibrated YUV conversion,
host display, framebuffer API, timed video, VI scanout or GX rendering. PGM's
sample interpretation is defined by the
[Netpbm PGM specification](https://netpbm.sourceforge.net/doc/pgm.html); the
direct codes in this project's artifact are a visualization choice, not calibrated
gray values.

Output creation is exclusive: an existing path is refused unchanged. Input,
execution/result and output failures return 2, 1 and 3 respectively, write a
specific `CONSUMER_*_FAIL` reason to stderr, and emit no success line. Missing or
wrong-size input, wrong ELF content, semantic mismatch, and output-open refusal
are exercised through the initial installed consumer. Writes and close are
checked; if a newly created output is incomplete, the consumer attempts to remove
only that file. The package verifier independently checks the complete header and
raster from literal band expectations, compares the initial and relocated files,
and retains one verified copy at `build/installed-surface.pgm` after both runs.
The package receipt binds its fixed relative name, exact size and SHA-256 only
after generation; the pre-package producer fingerprint excludes that output.

The normal package gate reuses its two existing consumers and checks actual
archive/header and caller-ELF identities before each positive route. Its receipt
records exactly two consumer builds and zero guest-producer invocations. The
actual sanitizer lane runs the native and control suites but deliberately does
not run a duplicate installed package proof. The surface's original producer
replay and compiler-publisher authentication are historical Phase 10 evidence;
Phase 12 consumes unchanged admitted bytes and does not replay or re-authenticate
the producer. Source, tool, linked inputs, product bytes and redistribution rights
remain separately recorded. No runtime dependency is added.

## VI and GX prerequisites

Treat the current PGM as software-produced RAM output. A VI register map, polled
timing and a field-end snapshot of the programmed external frame buffer (read out as raw
YUYV through `gc_query_video` and `gc_read_video`) now exist for the separate
`homebrew-vi-1` profile only ([its document](homebrew-vi-profile.md)): 34 register
halves, model-time line and interrupt-status polling and one latched field per field end,
project-defined and hardware-unverified. This flat profile has none of them. Interrupt
delivery exists only on `homebrew-int-1` ([its document](homebrew-int-profile.md)); the flat profile and every
other earlier profile are interrupt-free. GX, hardware timing, color conversion and calibration, PAL and tear-accurate or
per-half-line scanout remain absent everywhere. Timed video still requires hardware
evidence for the picture-register rules, guest-time scanout scheduling and independently
checked memory-visibility behavior. Hardware rendering additionally requires
independently verified GX command parsing and state effects, plus pixel-format evidence.
Neither is supplied by a host PGM, this fixture, the polled register file or a field-end
snapshot. DSP/ARAM, SI input, and retail firmware/disc boot remain separate
selected boundaries with their own machine contracts and evidence.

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
| DOL-02 / precision | dol_file_bounds and dol_guest_ranges check overflow/size/window endpoints | Bounded campaign and private allocation injection executed |
| DOL-02 / concurrency | profile_isolation interleaves instances | Same-instance calls are serialized by caller |


Phase5 raw probe dispositions (classification remains historical):

| Probe | Concrete disposition |
|---|---|
| FIX-01 / unclassified | independent words/DOL+ELF maps and read-only admission controls |
| FIX-02 / idempotency | both semantic cases, copied input/reset and interleaved instances |
| FIX-02 / concurrency | both semantic cases, copied input/reset and interleaved instances |
| LIFE-01 / unclassified | full RAM/register/profile/fault/future-reset parser and allocation refusal matrices |
| LIFE-02 / unclassified | cross-format source-free replacement and repeated reset |
| ELF-01 / concurrency | ELF semantic and cross-format/isolation cases |
| ELF-02 / unclassified | SHT and known program metadata ignored without dereference |
| ELF-03 / concurrency | explicit identity/table/segment/alignment/address/entry matrices |
| SAFE-04 / unclassified | fixed caps and exact range/count boundaries plus bounded campaign |
| SAFE-05 / adjacency | each ownership allocation failed, no-allocation reset, validation-before-allocation and isolated normal/private symbols |
| SAFE-05 / empty | each ownership allocation failed, no-allocation reset, validation-before-allocation and isolated normal/private symbols |
| SAFE-05 / ordering | each ownership allocation failed, no-allocation reset, validation-before-allocation and isolated normal/private symbols |
| SAFE-05 / concurrency | each ownership allocation failed, no-allocation reset, validation-before-allocation and isolated normal/private symbols |
| TEST-05 / unclassified | exact normal and actual sanitizer inventories/campaign receipts |
| TEST-06 / unclassified | wrong words/maps/results/short-budget/missing products/provenance controls |


Final integration raw probe dispositions (classification remains historical):

| Probe | Concrete disposition |
|---|---|
| TEST-07 / unclassified | canonical normal/instrumented commands, actionlint and measured local stage/build receipts; hosted unavailable |
| PKG-04 / unclassified | actual installed/relo public consumer, all four route outputs and header/archive/caller identity |
| PKG-05 / adjacency | exact current source/artifact/config receipts, missing/stale/refusal and matching-digest routing drift controls |
| PKG-05 / empty | exact current source/artifact/config receipts, missing/stale/refusal and matching-digest routing drift controls |
| PKG-05 / ordering | exact current source/artifact/config receipts, missing/stale/refusal and matching-digest routing drift controls |
| DOC-02 / unclassified | public reproduction, explicit original toolchain/hardware/boot/host limits and independent claim review |

## Qualification limits and sources

Current local evidence covers both original containers, the declared static subset,
full parser-refusal/cross-format ownership and a bounded fixed-seed campaign. Each
format has 64 cases, at most 512 supplied bytes and 16 retired instructions per
admitted case. Reported admitted/malformed/unsupported counts sum to 64 per format;
ELF seed is the declared base seed XOR 1. Known mutations have explicit expectations;
unknown mutations are parser outcomes with refusal/reset invariants, never hardware
truth. The campaign is not exhaustive fuzzing. Deterministic allocation-failure
evidence is described in the private-allocation section. DOL, original ELF and compiled
ELF all execute through the independent installed/relocated consumer with literal semantic/reset assertions.

No hosted CI, hardware/cycles, other producer/runtime compatibility, firmware/disc boot, region/revision,
MMU/cache, FPU/paired-single, GX or hardware VI behavior, SI beyond the project-defined `homebrew-si-1` register file and pad route, DSP/ARAM/audio, DI/EXI/persistence, game
compatibility, LibFuturo adoption, publication/license/software release is implied.
Physical hardware and hosted execution were not observed.

- [ELF generic ABI program headers](https://refspecs.linuxfoundation.org/elf/gabi4+/ch5.pheader.html) and [PowerPC ELF supplement](https://refspecs.linuxfoundation.org/elf/elfspec_ppc.pdf): static layout/zero-fill and architecture conventions. Accepted p_paddr pairs and ignored metadata policies above are project choices.
- [devkitPro elf2dol implementation](https://github.com/devkitPro/gamecube-tools/blob/master/elftool/elf2dol.c) and [Dolphin DOL reader](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/Core/Boot/DolReader.cpp): public implementation conventions, not a normative Nintendo DOL specification or code copied here.
- [devkitPro system definitions](https://github.com/devkitPro/libogc/blob/master/gc/ogc/system.h) and [Nintendo specifications](https://www.nintendo.co.jp/ngc/specific/index.html): memory conventions/hardware overview, not qualification of this flat profile.
- [NXP MPC750 manual](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf): family instruction/encoding reference, not a full Gekko/hardware oracle.
- [Current diagnostic qualification](qualification.md): previous synthetic/package evidence and known host/tool limits.

## Admitted compiler-built C fixture

`fixtures/compiled/fixture.elf` is a real Zig 0.17.1 Clang/LLD-produced static
PowerPC ELF. Original `start.s`, `caller.c`, `callee.c` and `link.ld` are the only
linked inputs. It uses no CRT, libc, libogc, compiler runtime or external assets.
The checked-in source, recipe, oracle and product have separate exact identities
and rights dispositions in `fixtures/compiled/admission.json`. That record admits
them for local validation and predates the project's license choice;
[LICENSE](../LICENSE) (Apache-2.0) governs the project-authored files.

Startup remains zero GPR/CR/LR and flat RAM at the ELF entry. The original entry
shim sets r1 to `0x80010000`, reserving `[0x8000f000,0x80010010)` for stack and
linkage, calls compiled C, writes its result, then idles at `0x80003114`. The
reservation includes the caller linkage slot above the initial stack pointer.
Compiled C reads volatile input 6, calls a separately compiled noinline callee,
uses two 16-byte stack frames and resumes post-call work. Independent unsigned
arithmetic `(6+5)+7+11` gives mailbox 29 at `0x80004004`; an explicitly distinct
caller-input 17 variant gives40. Mailbox publication retires instruction25;
budget24 stops before it. Retirement is guest work, not hardware cycles.

Five additional forms execute only in the homebrew profile: relative `bl`
(AA=0), canonical `blr` (`0x4e800020`), `mflr` and `mtlr` (SPR8, Rc0), and `stwu`
(RA nonzero). Branch link captures old PC+4; return masks LR low bits; update-store
captures old operands and validates the whole aligned mapped word before storing
or changing RA. Other return/SPR forms remain unsupported. The synthetic profile
retains its prior accepted/refused forms and capability value7. `gc_registers`
retains its layout. Additive `gc_read_control_registers` copies the separate LR
state, initially/reset zero; invalid arguments preserve caller output. Reset is
allocation-free and restores all owned input and CPU state.

Offline validation and byte-copy generation require no external compiler:

```sh
python3 tools/build_compiled.py --build-dir build --check
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

Explicit producer replay requires the verified official **aarch64 macOS** Zig
0.17.1 archive supplied by the caller (the producer host is intentionally pinned):

```sh
python3 tools/build_compiled.py --build-dir build --rebuild --archive /path/to/zig-aarch64-macos-0.17.1.tar.xz
```

It verifies archive size/digest and the extracted compiler identity, uses isolated
caches, compiles/links only original inputs and byte-compares the admitted ELF.
It never downloads tools, re-admits drift or replaces fixture inputs. Historical
archive authentication checked both Minisign-format Ed25519 signatures with
OpenSSL against the published Zig key and rejected a tampered digest; the reference
Minisign CLI was unavailable. Offline regression verifies the exact admitted bytes
and provenance, while explicit replay establishes producer reproduction separately.
Native tests and original hand-word instruction vectors have independent expected
results; compiler assembly output is supplemental evidence rather than an oracle.

This qualifies the exact fixture through native and independent installed/relocated routes. It does not
establish arbitrary C, EABI/CRT/libogc, devkitPPC/GCC, retail startup, hardware
accuracy, DOL conversion, devices, games or hosted CI. Installed proof checks the exact caller-owned ELF digest before each prefix run and
uses the same two consumer builds; the fixture is excluded from installation.

Primary sources: [Zig signed downloads](https://ziglang.org/download/),
[Clang cross-compilation](https://clang.llvm.org/docs/CrossCompilation.html),
[MPC750 user manual](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf),
[PowerPC ABI supplement](https://refspecs.linuxfoundation.org/elf/elfspec_ppc.pdf).
