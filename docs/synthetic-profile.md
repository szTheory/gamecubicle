# Synthetic integer profile 1

This document defines `synthetic-integer-1`, a project-defined direct-entry route.
It describes an implemented subset and its tests, not a retail GameCube reset state.

## Initial state

RAM is 4096 zeroed bytes at guest addresses `0x10000..0x10fff`. Creation copies
a nonempty, word-multiple byte image of at most 4096 bytes at `0x10000`.
All 32 GPRs and CR are zero; PC starts at `0x10000`. A separately owned copy of
the image survives guest writes, so reset reconstructs this state without allocation.
All mapped RAM is executable and writable with immediate unified visibility;
no MMU, caches, hardware memory-size or DMA behavior is implied.

PC `0x10034` is a synthetic completion boundary checked before fetch and after
retirement. It is fixed for this profile, not an executable instruction, trap,
firmware service or loader-derived exit address. A longer admitted image still
uses this completion boundary. Edge microprograms branch there to finish or
deliberately fault. No region, board, firmware identity or video mode is selected.

## Instruction subset

| Form | Implemented restriction |
|------|-------------------------|
| addi, addis | Signed immediate; RA=0 reads zero; 32-bit modular result |
| ori | Zero-extended immediate; source RS and destination RA |
| add | XO 266, OE=0 and Rc=0 only |
| lwz, stw | Non-update D-form; aligned whole word inside mapped RAM |
| cmpwi | CR0 only, L=0, reserved bit zero; signed comparison; SO remains zero |
| b | Relative I-form, AA=0 and LK=0 |
| bc | Relative B-form, BO=4 or 12, AA=0 and LK=0; CR architectural bit numbering; no CTR update |

All other primary opcodes and unsupported variants stop with `GC_UNSUPPORTED`
at the offending PC. Branch displacements and effective addresses use modular
32-bit arithmetic; fetch and data ranges are then checked against the flat
non-wrapping RAM window. Bytes are explicitly big-endian, independent of host
endianness. Misaligned data accesses fault under this profile; this is no claim
about complete Gekko alignment-exception behavior. PC is initially aligned and
every supported next-PC operation preserves alignment. There is no supported
way for a guest to manufacture a misaligned PC; the defensive fetch guard is
present, while branch-out-of-map fetch faults are directly tested.

## Oracle and provenance

The original sequence has 13 words. It sets r5 to mailbox address `0x10800`, r3
to 5, r4 to 0; then repeats `sum += n; --n; compare n,0; branch if not equal`.
It stores the sum, loads it to r6, stores r6 in the next word, and branches over
the decoy `addi r7,0,99` to the completion boundary.

Independently of decoder code, `5+4+3+2+1=15`; therefore r3=0, r4=r6=15, r7=0,
CR0.EQ=1 (`CR=0x20000000`) and mailbox bytes are `00 00 00 0f` twice.
The path retires `4 + 5*4 + 3 + 1 = 28` instructions. Neither the decoy nor
synthetic completion retires. These literals are asserted by an independent
public-header C caller; the generator supplies bytes, not semantic expectations.

[The admission record](../fixtures/original-sum.json) records actual SHA-256
digests, original source/generator/byte ancestry, initial state, tool versions
and local-validation rights scope. The sequence, generator and arithmetic
expectations are project-authored. No external assets, firmware, game, SDK or
guest runtime was incorporated. The record predates the project's license choice
and grants nothing itself; [LICENSE](../LICENSE) (Apache-2.0) governs the
project-authored files. Stored digests are compared read-only and do not prove silicon behavior.
The schema also rejects contradictory original-rights/oracle/command text and
invalid tool-description formats. Tool records describe the observed admission
environment; syntax validation does not authenticate historical tool execution
or prove authorship/rights. Those statements require source review, which is
separate from digest/schema verification.

## API contract

The [public header](../include/gamecubicle/gamecubicle.h) defines synchronous,
caller-serialized operations on opaque instances. Creation copies input before
returning; caller buffers need not outlive creation. Destroy accepts NULL.
Reset is deterministic and idempotent; it clears terminal state and all prior RAM
changes, then restores the owned image. Each allocation is instance-owned.

`gc_advance` accepts at most 4096 retired instructions. Larger requests are
rejected before mutation, including caller outputs. Zero is always a no-op with
budget exhaustion and zero retirement, even on a terminal machine. Positive
advances return completion, exhaustion, unsupported instruction, fetch fault
or data fault, the current PC, and exact per-call retirement. Faults/completion
are sticky until reset. Completion wins at an exact budget tie. A faulting
instruction does not retire or change its destination/PC; earlier successful
instructions in that call remain committed. The faulting instruction word is
reported for unsupported/data faults; other stops report zero.

Register/RAM inspection copies state and cannot perform guest I/O. The entire
range is validated before copying; invalid requests preserve outputs. Empty
reads permit NULL and the one-past RAM address. Nonempty reads require an
accessible output buffer. The host must supply valid accessible, non-overlapping
pointers and serialize same-machine calls; asynchronous interruption recovery is
not promised. This in-process library is not a native-code security sandbox.

Live `gc_load` accepts the same checked image shape as creation, copies into
owned storage and resets the same fixed profile. Invalid requests change no
RAM, registers, terminal fault/completion or image used by future reset. No load
allocation occurs after creation. A shorter valid replacement clears the old
RAM tail. Caller bytes may be changed/released after the synchronous load returns.

`gc_query_capabilities` returns the three supported bits: DIRECT_ENTRY (1),
BOUNDED_ADVANCE (2) and INSPECTION (4). BOOT (8), INPUT (16), VIDEO (32), AUDIO
(64), MEDIA (128) and SNAPSHOT (256) are unavailable. `gc_require_capabilities`
returns `GC_OK` for an empty or wholly supported mask and
`GC_UNSUPPORTED_CAPABILITY` for any unavailable or unknown bit. Invalid NULL
arguments return `GC_INVALID_ARGUMENT`; rejected query outputs remain unchanged.
These are availability checks only. They perform no operation and expose no
successful boot/device/media/snapshot stubs. Separate machines own separate
content/state and can be interleaved; a caller still serializes each instance.

## Qualification

The canonical Release workflow verifies explicit C17, active NDEBUG-safe checks,
exact required case names, guest semantics, unsupported forms, bounds, lifecycle,
split-run equality and report/generation failure controls. Actual tools observed
and used here: Apple Clang 21.0.0, CMake/CTest 4.4.3, Python 3.9.6, macOS arm64.
Only that local coverage is established; the provisional CMake 3.24 floor and
Linux/Windows/compiler matrix are unqualified. Documentation automation checks
section inventory, not the truth of prose; internal review checks the claims.

No hardware run, cycle qualification, Gekko FPU/paired-single/MMU/cache behavior,
GX/VI, DSP/ARAM/audio, SI, DI, EXI, firmware/disc/homebrew boot, installed consumer,
hosted CI, game compatibility, publication or release is established by Phase 1.
Retired-work bounds do not guarantee a wall-clock deadline. Later selected
phases add adversarial harness/sanitizer checks and installed integration.

Phase 2 now adds observed normal and ASan+UBSan runs of the complete native suite,
including transactional load, capability refusal, interleaved instance tests
and 256 generated-input iterations with fixed seed `0xc0b1c1e3`, at most 32
retired instructions per generated run. This is a bounded campaign, not exhaustive
fuzzing or a native-pointer sandbox. Instrumentation is verified in actual
compile/link commands; unsupported compilers or unavailable command inspection
fail qualification. The tested link inspection uses CMake's Makefiles generator.

Ten required host-side controls separately check strict JSON (including duplicate
keys/nonfinite values), exact inventories and types, missing output/process,
child failure, wrong expected-failure marker/exit and a real 0.1-second sleeping
child deadline. Timeout kills and reaps only the attributable direct child;
descendant process trees and asynchronous interruption recovery are unqualified.
Host-double controls establish harness discrimination, not guest correctness.

Phase 3 now establishes native installed-package integration through a copied
standalone consumer outside the producer trees, both before and after prefix
relocation. It checks actual compiled-header/archive paths and hashes, excludes
producer paths in exported metadata, and distinguishes ambient conflicting
discovery from specifically refused wrong-prefix discovery. The tested normal
archive is byte-identical at both installed locations. Sanitizer development
artifacts are explicitly refused installation and retain separate native checks.
See [current qualification and measured local cost](qualification.md). Hosted CI,
LibFuturo adoption and hardware/game claims remain unqualified.

## Edge dispositions

The raw planning probe remains historical input. The eight unclassified rows
receive individual contract/evidence review here; its unknown classification is
not silently promoted to hardware evidence.

| Requirement / probe | Concrete disposition and evidence | Residual assumption or limit |
|---------------------|-----------------------------------|------------------------------|
| GUEST-01 / unclassified | Fixed initial state and subset above; original_sum, lifecycle_copy_reset | Synthetic choices, not retail startup |
| GUEST-02 / unclassified | Read-only generation/admission digests and independent path arithmetic | No hardware-derived oracle or redistribution grant |
| GUEST-03 / unclassified | original_sum, arithmetic_branch_edges, memory_fault_edges | Only restricted integer forms; Gekko-specific behavior unqualified |
| GUEST-04 / unclassified | unsupported_first and forbidden encoding vectors assert fault PC/word/work | Unsupported is not a complete hardware exception model |
| CORE-01 / idempotency | lifecycle_copy_reset repeats reset and owned-copy reconstruction | Host must keep instance alive |
| CORE-01 / concurrency | Caller serialization and no interruption-recovery contract | Same-machine parallelism unsupported; isolation qualification follows |
| CORE-02 / unclassified | budget_edges checks 0/1/28/4096/4097, exact completion tie and loop | Work bound, no real-time guarantee |
| CORE-03 / unclassified | inspection_edges and subsequent exact execution check unchanged state | Host pointers must be accessible |
| CORE-04 / empty | Zero work is no-op; null/empty image refused; single-step run tested | No empty executable route |
| CORE-04 / encoding | Byte length, explicit BE words, fields compared without padding | No text encoding/normalization involved |
| PKG-03 / unclassified | Canonical compile commands verify explicit C17; actual local tools recorded | Tool floor and other hosts untested |
| FIT-01 / unclassified | Full boundary assessment in libfuturo-fit.md | Public current contract and GameCube adoption unqualified |
| TEST-01 / adjacency | Duplicate case names rejected; exact budget/completion tie checked | Equal inventory names are separate errors, never merged |
| TEST-01 / empty | Empty, missing and skipped case/report controls rejected | Controls test harness discrimination, not hardware |
| TEST-01 / ordering | Reverse case order still accepted with exact unique name set | Case order has no semantic meaning |

Phase 2 planning probe dispositions:

| Requirement / probe | Concrete disposition and evidence | Residual limit |
|---------------------|-----------------------------------|----------------|
| CORE-05 / unclassified | machine_isolation interleaves load/advance/reset/refusal and destroys one instance while the other continues | Same-instance parallel calls unsupported |
| CORE-06 / unclassified | capability_refusal checks supported/empty/all unavailable/unknown masks and sentinels | Negotiation does not implement device operations |
| SAFE-01 / adjacency | load_transaction covers 4/4096 accepted and adjacent non-word/out-of-window lengths refused; inspection_edges covers final byte/word | Profile map is fixed, not general GameCube addressing |
| SAFE-01 / empty | NULL/zero/one-byte images refused, single-word image accepted | Inaccessible native pointers outside contract |
| SAFE-01 / ordering | Raw bytes retain exact order and BE interpretation; evidence inventory permits reversed unique names | No text normalization or arbitrary packet ordering claim |
| SAFE-01 / idempotency | Repeated reset/refusal retains initial/reset image and sticky terminal behavior | Successful load intentionally resets execution |
| SAFE-01 / concurrency | Independent instances interleaved in machine_isolation | Per-instance caller serialization |
| SAFE-02 / concurrency | Refused live loads checked in partial/complete/fault states including future reset | No atomicity for concurrent same-instance host calls |
| SAFE-03 / boundary | Real 4096-step guest loop and real 0.1-second host-double timeout/reap | Work and host deadlines are distinct; no real-time guarantee |
| SAFE-03 / precision | SIZE_MAX/refused size and unsigned EA/work tests; nonfinite/ill-typed evidence rejected | Not a cycle-accurate scheduler |
| TEST-02 / unclassified | Ten required harness controls plus independent native semantic cases | Host doubles do not prove additional guest hardware behavior |
| TEST-03 / unclassified | Full native suite and bounded campaign actually pass ASan+UBSan | Other hosts, exhaustive fuzzing and descendant cleanup unqualified |

## Sources

- [NXP MPC750 family manual](https://www.nxp.com/docs/en/reference-manual/MPC750UM.pdf): §2.3.2 addresses/byte ordering, §2.3.4 integer/memory/branch summary, Appendix A encoding tables. Family evidence, not a Gekko specification.
- [Motorola Programming Environments Manual, revision 2, public mirror](https://bitsavers.trailing-edge.com/components/motorola/PowerPC/2001_MPCFPE32B_PowerPC_Programming_Environments_Manual_Rev_2.pdf): base 32-bit instruction semantics and conditional branch control.
- [IBM bc instruction reference](https://www.ibm.com/docs/en/aix/7.3.0?topic=set-bc-branch-conditional-instruction): pre-V2.00 BO table; `001zy` false / `011zy` true gives restricted BO 4/12 when z=y=0. Direct page fetch was restricted; the indexed official source and Motorola manual support this interpretation.
