# Domain Pitfalls: Original DOL/ELF Homebrew Loading

Historical v0.1 research is preserved in `../milestones/v0.1-research/PITFALLS.md`.

## v0.2 Focused Adversarial Addendum

**Researched:** 2026-11-10
**Scope:** Original source-authored DOL and static ELF32 homebrew entry through
the native API. This addendum supersedes the earlier greenfield/first-milestone
statements above where they no longer match repository state.

### Adversarial judgment

Proceed with a separate, named flat homebrew profile backed by one 24 MiB RAM
window at cached effective addresses `0x80000000..0x817fffff`, while keeping the
existing 4 KiB synthetic profile and raw `gc_create`/`gc_load` behavior intact.
Add explicit DOL and ELF32 big-endian PowerPC `ET_EXEC` entrypoints. Parse into a
bounded candidate plan, copy the plan into owned storage, and only then replace
the machine and its reset image. On ELF, place segments at `p_vaddr`; require
the entry to point to file-backed executable bytes. Keep the ELF `p_paddr`
policy explicit and label it a project subset: the generic ABI leaves physical
address unspecified, while devkitPro's `elf2dol` implementation uses it. Have
the original guest write an independently expected mailbox result and branch
to a self-loop; the host observes the result after a bounded advance. This is a
direct-entry diagnostic, not guest process completion, IPL boot, or a retail
boot claim.

The project-owned mnemonic encoder and narrow ELF/DOL writers are a reasonable
fit for the inspected machine, where no PPC assembler/linker or devkitPPC tool
is installed. This makes the fixture reproducible without a new compiler or
large dependency, but it leaves third-party producer interoperability
unproven. Describe it as an original source-authored instruction fixture
encoded by project tooling. Do not describe it as devkitPPC-built, compiler
generated, C/libogc-compatible, or generally interoperable.

### Critical v0.2 pitfalls

#### 1. The loader quietly changes the synthetic API or claims a boot

**What goes wrong:** Existing callers see a different `gc_load` meaning,
`GC_PROFILE` suddenly names a broad GameCube machine, or DOL/ELF success is
advertised as `GC_CAP_BOOT`/console boot.

**Prevention:** Keep the old constructor, raw-image load, fixed synthetic
constants, reset results and completion behavior unchanged. Add a runtime
profile query or equivalent stable identity instead of changing the legacy
macro. Append any public enum/status values to preserve existing numeric ABI.
Make format explicit in each new call; never infer it from a magic value,
filename extension or caller path. Let the homebrew profile use the same
bounded instruction work API, but leave `GC_CAP_BOOT` unavailable. Document
that no uncached/physical alias, BAT/MMU translation, cache behavior, devices,
firmware, exceptions or libogc services are modeled.

**Target tests:** Run the existing installed synthetic consumer unchanged.
Test both accepted formats through the new installed API and assert runtime
profile identity. Exercise explicit wrong-format calls, unknown formats and
unsupported capability requests with caller output and machine state intact.

#### 2. File fields are parsed before they are bounded, or container concepts are mixed

**What goes wrong:** A DOL file offset, ELF table offset/count, segment size or
guest destination wraps or escapes its span; malformed metadata leads to host
out-of-bounds access. A parser loads ELF sections instead of loadable segments,
uses DOL file offsets as guest addresses, or treats ELF BSS as file bytes.

**Prevention:** Treat every input as an untrusted bounded byte span and keep
host I/O outside the machine. Decode big-endian fields explicitly; never cast
file bytes to host structs or form a pointer before a subtraction-style range
check succeeds (`offset <= input_size` and `length <= input_size - offset`).
Check table multiplication and address-end arithmetic in a wider type before
converting to `size_t`/guest addresses. Establish explicit input-byte, header
count and total loadable-byte caps. For DOL, parse its 0x100-byte header's 7
text and 11 data slots, file offsets, guest addresses/sizes, BSS range and
entry. Ignore zero-sized slots; require nonempty extents to fit both the file
and the profile window. Reject address wrap, out-of-window sections, BSS
outside RAM, and overlapping destination ranges (including BSS vs loaded
bytes) so header order cannot change the result.

For ELF, load from the bounded program-header table and `PT_LOAD`, not section
names or section indices. Require the declared 32-bit big-endian, current
version, PowerPC `ET_EXEC` subset, exact supported header sizes, and a bounded
program-header table. Reject unsupported extended program-header numbering
(`PN_XNUM`) unless the implementation deliberately validates section header
zero. Section tables do not determine a load image: either ignore their fields
entirely and never dereference them, or explicitly validate a documented
limited form. Do not claim to validate ELF section tables if they are ignored.
The smaller and more interoperable choice here is to ignore section tables;
stripped files can have no table and ordinary debug/metadata sections are not
loaded. Program-table bounds remain mandatory. Reject dynamic/interpreter and
other loading mechanisms the machine does not implement; do not add
relocations or a general ELF process loader.

For each `PT_LOAD`, require `p_filesz <= p_memsz`, file range validity, a full
guest-memory range inside the selected window, and zero-fill of exactly
`p_memsz - p_filesz`. Validate `p_align` as 0/1 or a power of two and enforce
the ABI's file/address congruence when alignment exceeds one. Reject
overlapping destination memory extents in this flat profile, including zero
tails. A DOL entry must be aligned and inside nonempty text-section file bytes;
an ELF `e_entry` must be aligned and inside the file-backed bytes of a `PF_X`
`PT_LOAD`. Checking only `p_memsz` accepts entry into zero-filled memory and
can fetch zeros instead of executable bytes. Do not imply that `PF_R`/`PF_W`
create runtime permissions if the core maps all RAM uniformly.

`p_vaddr` is the generic ELF load address. Generic System V says `p_paddr` is
unspecified for ordinary application executables; devkitPro's `elf2dol` reads
`p_paddr` when producing DOL. For the flat cached-effective-address profile,
choose `p_vaddr` for ELF placement and write that choice into the API/profile
contract. A simple project-owned fixture can set `p_paddr == p_vaddr` and test
that representation. If accepting zero or physical-offset `p_paddr` values,
state that as a strict metadata compatibility rule and test each accepted and
refused pair. No real devkitPPC output was available to settle a broader rule;
do not claim that this policy matches it.

**Target tests:** Mutate each format's magic, class/endian/type/machine,
header-size fields, offsets/counts, truncated table, huge file extents,
overflowing guest end, boundary-end and one-byte-outside ranges, empty and
zero-tail segments, `filesz > memsz`, bad alignment/congruence, forbidden
program headers, overlap, BSS collision, entry alignment and entry in data or
zero-fill. Test section metadata as intentionally ignored (including hostile
offset/count values with no dereference), or test the exact bounded section
policy if one is adopted. Include a valid no-section-table ELF.

#### 3. A failed replacement damages live or future-reset state

**What goes wrong:** A parser writes the first segment before discovering a
later bad header; a memory allocation failure drops the old image; or reset
uses caller-owned bytes that were changed or freed after load.

**Prevention:** Build a normalized candidate plan completely before commit.
Copy the candidate file-backed bytes into machine-owned storage before
releasing the prior plan. Only after validation and allocation succeed, switch
route/profile, zero and repopulate RAM, initialize the declared startup state,
and replace the reset plan. Caller input may be released after success. On
every refusal, preserve RAM, registers, PC, stop/fault details, profile/format,
old owned plan, and the exact state produced by the next reset. Define whether
new route loaders can switch an existing synthetic instance or only a
homebrew instance; do not let behavior emerge from an internal cast or shared
`gc_load` path. Constructor failure must leave its output handle untouched.

The current synthetic tests compare RAM and exposed registers and then probe
sticky stop behavior/reset; retain that discipline for DOL/ELF. Add explicit
route identity and output sentinels. Exercise malformed and unsupported files
while the machine is partially run, complete, faulted, and already homebrew-
loaded; after refusal, advance/reset must still match the pre-call image.
Inject allocation failure at each candidate-plan allocation to prove
`GC_OUT_OF_MEMORY` has the same transaction guarantee. Run the malformed
campaign under the real ASan+UBSan lane; a deterministic test inventory is not
a substitute for the sanitizer execution.

#### 4. Memory limits are hidden until valid input causes an allocation spike

**What goes wrong:** One per-instance 24 MiB window becomes a 48 MiB fixed
RAM-plus-image pair, or replacement briefly holds RAM, prior plan and full new
plan with no documented cap. A test runner creates several large instances
and CI pressure is mistaken for parser slowness.

**Prevention:** Keep one allocated 24 MiB RAM array plus a compact owned plan
containing only file-backed segment bytes and range metadata; reset clears
RAM and reapplies the plan. This is 24 MiB plus actual loaded bytes at steady
state, but a transactional replacement may transiently hold the old and new
plans at once (up to roughly 72 MiB including RAM for maximal disjoint
payloads), plus the caller's input. That peak is the cost of preserving old
state on allocation failure. Publish an input-size cap, program-header cap,
segment cap, total `p_memsz` cap and supported profile window; these are
project resource policy, not console limits. Measure fixture/reset and
replacement peak before raising caps. If the peak is unacceptable, use a
separate-handle constructor/commit design or a smaller named profile; do not
mutate live RAM early to save temporary storage.

**Target tests:** Check exact first/last byte and one-past-end semantics,
zero-length inspector behavior, maximum accepted/rejected input sizes,
aggregate bytes/segment limits, independent instances and deterministic
allocation failure. Confirm alias addresses are refused without changing
caller buffers. Record local memory/time cost separately from emulated guest
work and from CI wall time.

#### 5. “ELF/DOL loaded” is conflated with guest completion or a normal homebrew runtime

**What goes wrong:** The test reuses synthetic `GC_COMPLETION_PC`, inserts a
magic emulator exit instruction, or reports successful load as program/OS
completion. A tiny integer guest is presented as ordinary libogc software.

**Prevention:** Leave synthetic completion conditional on the synthetic
profile. The new guest writes a sentinel-initialized mailbox and loops at a
known guest branch; the host advances a finite budget, expects ordinary
`GC_BUDGET_EXHAUSTED`, and checks the exact mailbox and selected registers.
Treat a short budget, missing marker, wrong marker, fault and unsupported
instruction as distinct failures. State that initial GPR/CR/PC and zeroed
memory are project-defined. No CRT, constructors, stack guarantee, exception
vectors, FPU state, devices, MMU/cache setup, or OS service is established by
this fixture unless actually modeled and tested.

**Target tests:** One known-good budget reaches the result and idle loop;
one deliberately short budget leaves the sentinel and fails; an incorrect
expected mailbox fails; the self-loop exhausts its caller budget without
changing the result. Verify reset restarts at the route entry and restores the
mailbox sentinel/BSS.

#### 6. Project-owned fixture tools become their own oracle or imply ecosystem compatibility

**What goes wrong:** The mnemonic encoder and ELF/DOL writers share the
emulator's opcode/address logic; their output therefore passes a self-made
parser test despite an incorrect encoding or header. “Source-built” is
interpreted as compiler-built or devkitPro interoperability.

**Why it happens:** A tiny source-to-binary pipeline is reproducible, but its
encoder and container writer are additional implementations that can share
assumptions with the code under test. The machine has no installed PPC
assembler/linker or devkitPPC tools, so adding one silently would also create
an unreviewed download/license/dependency decision.

**Prevention:** Keep a tiny, project-owned, development-only mnemonic DSL and
format writers only for this fixture. Avoid macros, includes, arbitrary
expressions, general relocations and runtime packaging. In a separate
hand-maintained admission record, pin source/tool revisions, exact commands,
generated ELF/DOL digests and expected segment/header map. Check selected
encoded instructions against authored golden words or a primary ISA encoding
table; check container fields against separately written expected constants.
Derive mailbox/register results from the authored instruction listing, not by
decoding writer output with the emulator or the generator. Add deliberate
wrong-word, wrong-header-field, and wrong-result controls. Hashes establish
repeatability, not semantic truth.

Call the artifact an original source-authored fixture assembled/encoded by
project-owned tools. Its evidence covers only those emitted DOL/ELF forms and
the exercised integer subset. It does not prove devkitPPC compiler/linker,
`elf2dol`, C/libogc startup, section-table interoperability, or general
homebrew compatibility. Reopen that claim only with an independently
admitted real-toolchain fixture. Keep tool source, generated artifacts,
provenance and redistribution rights separate; no project license or
publication authority is implied by writing original code. Do not acquire
protected firmware/games/saves/SDK material or copy third-party code for this
fixture.

### Viable alternatives and tradeoffs

| Decision | Recommended for this milestone | Alternative | Cost or limitation |
|---|---|---|---|
| Native route | Add explicit DOL/ELF calls; preserve synthetic API and profile | Overload `gc_load` or autodetect magic | Smaller apparent API, but breaks its tested raw-image contract and makes format/refusal semantics surprising. |
| Backing memory | One 24 MiB cached-window allocation plus compact reset plan | Keep 4 KiB; allocate a second full 24 MiB image | 4 KiB cannot host ordinary linked addresses; full duplicate RAM costs a predictable extra 24 MiB per instance. |
| ELF interpretation | Static program-header `PT_LOAD` subset at `p_vaddr` | General section/dynamic loader or unconditional `p_paddr` loading | Sections do not define load mapping; dynamic/relocation support adds scope. `p_paddr` is ecosystem-specific here and lacks a real devkitPPC sample. |
| Fixture production | Small project-owned mnemonic encoder and ELF/DOL writers | Install devkitPPC/`elf2dol`; use a general ELF library | Real toolchain output improves interoperability evidence, but unavailable locally and brings package/license/toolchain costs. A custom writer is bounded and reproducible but explicitly proves no producer interoperability. |
| Completion | Guest mailbox plus self-loop, caller budget | Inherit synthetic completion PC or add guest exit opcode | The sentinel/exit can make a parser demo easy, but it invents route behavior and overstates completion. |
| Reset/refusal | Validate/copy candidate plan, then commit atomically | Write segment-by-segment into live RAM | Lower temporary allocation, but breaks unchanged-state refusal and future reset guarantees. |

### Scope blockers and recommended tests

Before implementation freezes the API, settle the selected profile's runtime
identity, visible address range, initial register state, memory/input/count
caps, DOL overlap policy, ELF section-table policy, and `p_paddr` rule. These
are ordinary reversible decisions within the authorized milestone; the
research exposes no need for new owner authority. Keep real devkitPro/C/libogc
interoperability as an explicit limitation, not a blocker to this narrowly
named original fixture. The unresolved material evidence is whether current
devkitPPC ELF output matches the proposed `p_vaddr`/`p_paddr` rule; only a real
fixture/toolchain run can answer it.

Minimum fixture/test gates: legacy installed-consumer regression; both format
routes' exact loaded byte maps, BSS/zero-fill, entry and initial state;
independent mailbox oracle; malformed-header/table and arithmetic boundaries;
overlap, alias, permission/entry, and format negatives; every refusal across
partial/complete/fault/prior-homebrew states plus next reset; deterministic
allocation-failure injection; bounded DOL/ELF mutation campaign under
ASan+UBSan; no-output/empty/wrong-result/malformed-provenance harness controls;
and the new installed/relocated consumer using only public APIs. Do not claim
the campaign is exhaustive fuzzing or hardware qualification.

### Confidence and sources

**Confidence:** HIGH for the repository's current legacy API and test seams
(reviewed source/header/tests, not rerun here); MEDIUM for ELF load semantics
(generic ABI, with a GameCube-specific address-policy gap); MEDIUM for DOL
layout as a devkitPro ecosystem convention, LOW for DOL as a normative
specification; LOW for third-party producer interoperability because no real
PPC toolchain output was available. No implementation, build, install or test
was performed in this adversarial pass.

- [ELF Generic ABI, Program Header](https://refspecs.linuxfoundation.org/elf/gabi4+/ch5.pheader.html) — `PT_LOAD`, file/memory sizes, zero fill, address and alignment conventions. The document was not fetchable by the browser during this pass; the project draft already cites this primary ABI and the reported rules are standard ABI semantics.
- [ELF Generic ABI, ELF Header](https://refspecs.linuxfoundation.org/elf/gabi4+/ch4.eheader.html) and [Section Header](https://refspecs.linuxfoundation.org/elf/gabi4+/ch4.sheader.html) — header/table fields and the distinction between file sections and loadable segments.
- [PowerPC ELF ABI supplement](https://refspecs.linuxfoundation.org/elf/elfspec_ppc.pdf) — PPC ELF machine/endian conventions.
- [devkitPro `elf2dol.c`](https://github.com/devkitPro/gamecube-tools/blob/master/elftool/elf2dol.c) and [GameCube rules](https://github.com/devkitPro/devkitppc-rules/blob/master/gamecube_rules) — implementation/build conventions only; current source uses `p_paddr` for `PT_LOAD` and produces DOL. Not a normative format contract or evidence of local toolchain availability.
- [Nintendo GameCube specifications](https://www.nintendo.co.jp/ngc/specific/index.html), [devkitPro `system.h`](https://github.com/devkitPro/libogc/blob/master/gc/ogc/system.h), and [libogc common linker script](https://github.com/devkitPro/devkitppc-crtls/blob/main/libogc_common.ld) — 24 MiB MEM1 size and ecosystem cached/uncached address conventions. The chosen single cached window is a project profile, not full address translation.
- Local evidence reviewed: [`gamecubicle.h`](../../include/gamecubicle/gamecubicle.h), [`machine.c`](../../src/machine.c), [`native_api.c`](../../tests/native_api.c), [`AUTONOMY.md`](../AUTONOMY.md), and the current [STACK](STACK.md), [ARCHITECTURE](ARCHITECTURE.md), and [FEATURES](FEATURES.md) drafts.

*Focused adversarial research for: GameCubicle v0.2*
