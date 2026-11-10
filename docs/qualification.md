# Native loading qualification

## Scope and result

The current local evidence establishes four native routes:

- `synthetic-integer-1`: original literal integer guest, mailbox 15/15, 28 retired
  instructions and its synthetic completion PC.
- `homebrew-flat-mem1-1` with explicit DOL: original project assembly, declared
  text/data/BSS and entry, mailbox 21/21 and a skipped decoy.
- The same flat profile with static ELF32 big-endian PowerPC ET_EXEC PT_LOAD:
  original identical guest payload, independently pinned program map, zero tails and
  the same semantic result. The machine loader never follows section tables.
- The same flat profile with one real Zig 0.17.1 Clang/LLD-produced freestanding C
  ELF,796 bytes, original caller/callee/startup/linker only, runtime input 6→29 at 25
  retirements, two frames and LR save/restore. The native code and independent
  installed consumers assert the source-derived literal result.

The project-assembled homebrew reaches an ordinary idle loop after32steps; a 64-instruction caller budget
retires 64 and reports exhaustion, not console/OS exit. Flat 24 MiB startup, zero
GPR/CR/LR, entry, subset, bounds and refusal/reset behavior are project contracts in
[the profile](homebrew-profile.md), not retail startup or hardware qualification.

A copied two-file standalone C consumer uses only installed public declarations and
the imported normal archive. It executes all four routes before and after relocation,
with old prefix absent, literal independent results, copied-input ownership and repeated
reset. Actual compiled-header and imported-archive paths are inside the selected prefix
and their hashes match the tested producer artifacts. Ambient conflict cannot replace
explicit discovery; deliberate wrong-prefix selection fails specifically for identity.
Exported metadata contains no producer or former-prefix paths.

Caller-owned DOL/original-ELF/compiled-ELF copies live outside producer, consumer and install trees. Actual
copied hashes match admitted generated products before each positive prefix run. They
are excluded from installation. The demonstration reader accepts at most512bytes for
legacy modes and1024bytes for `--compiled path`; these are distinct from the core's32 MiB input cap. The original no-argument synthetic
consumer mode also remains checked.

## Reproduction

```sh
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

The normal command builds producer targets once, runs native/harness controls, then
installs that tested normal artifact and builds two fresh independent consumers. Both
prefixes run synthetic/DOL/original-ELF/compiled-ELF. Missing-path, wrong-format and exact reader-boundary
controls reuse the initial executable; they add no build. The instrumented command
executes actual normal/private ASan/UBSan evidence and verifies installation refusal.
No manual UAT is needed for these selected machine-observable outcomes.

Fixture reproduction is explicit and verification is read-only:

```sh
python3 tools/build_dol.py --build-dir build --generate
python3 tools/build_dol.py --build-dir build --check
python3 tools/build_compiled.py --build-dir build --check
```

Offline compiled regression copies/checks exact admitted bytes and never downloads or
runs the guest producer. Explicit reproduction is separately pinned to the admitted
Zig aarch64-macOS archive:

```sh
python3 tools/build_compiled.py --build-dir build --rebuild --archive /path/to/zig-aarch64-macos-0.17.1.tar.xz
```

It verifies current input identity against the pinned archive/compiler hashes,
uses isolated caches and byte-compares without admission writes. Historical acquisition
verified primary/trusted-comment Minisign-format Ed25519 signatures using OpenSSL
against the published Zig key and rejected a tampered digest; reference Minisign was
unavailable. Offline checks do not repeat that publisher authentication.

See the [README installed example](../README.md#use-the-installed-c-package).
The package helper itself installs only into owned temporary storage and creates no
system files, remote, publication or release.

## Evidence inventory

| Boundary | Observed automated evidence |
|---|---|
| Synthetic machine | Exact original semantic, unsupported-form, lifecycle, bounds, isolation and generated-input inventory; legacy capability value 7 retained |
| DOL/static ELF | Required semantic/header/range/overlap/entry/metadata and cross-format ownership/refusal/reset cases; homebrew capability value 1543 |
| Untrusted containers | Fixed caps and explicit accept/refuse matrices plus 64 fixed-seed cases per format, at most 512 bytes and 16 retired instructions per admitted campaign case |
| Allocation lifecycle | Every constructor ownership site and replacement allocation failed deterministically for both formats; full RAM/register/profile/caps/terminal/future-reset preservation, cleanup and zero-allocation reset/inspection |
| Memory/UB | Actual ASan/UBSan compile/link/run of both normal and private actual-source variants and all native executables |
| Harness and oracles | Exact active reports; wrong words/maps/results, insufficient work, missing output, contradictory admission, missing/skipped/duplicate/zero-check and malformed evidence refuse |
| Installed adoption | Initial and relocated four-route consumers, actual archive/compiled-header identities, admitted caller-file hashes, conflict/wrong-prefix/path checks and specific missing/wrong-input controls |
| Private boundary | Macro only on private test targets, defined-global symbol inclusion/exclusion, no private header/control/variant in normal installed artifacts |
| Freshness and routing | Exact core/header/build/tool/test/consumer/fixture/doc/workflow/config and output identities; actual isolated stale/missing refusal removes old pass receipts; matching digest cannot conceal a drifted no-op regression command |
| CI preparation | Existing single-job canonical commands, local actionlint; hosted execution/timing unavailable |

The separate report inventories remain mandatory. Empty reports and successful CTest
exit alone cannot qualify a result. Passed-output capture is bounded to 1 MiB to retain
complete strict JSON. Host timeout cleanup covers the attributable direct child;
descendant trees and asynchronous native recovery remain unqualified.

## Provenance and claims

[Original mnemonic source](../fixtures/original-dol.s), [independent goldens](../fixtures/original-dol-golden.json)
and [admission](../fixtures/original-dol.json) separate source, builder, instruction/map
expectations, arithmetic oracle and generated bytes. The project-owned Python builder
uses no external toolchain/runtime or copied converter code. Original DOL bytes and
mnemonic source remained unchanged when ELF was added. The arithmetic oracle is
6+5+4+3+2+1=21 with independently authored native and consumer assertions.

Digests/schema establish local identity and consistency, not authenticated authorship,
hardware correctness or permission. Admissions are explicit reviewed maintenance and
never automatically refreshed during checking. No third-party assets, protected firmware,
games, saves or SDK materials were acquired. No license, redistribution, visibility,
publication or software-release channel is selected by this evidence.

Original C/startup/linker sources, development producer distribution and bundled
component notices, actual linked inputs and generated bytes have separate rights
records in [compiled admission](../fixtures/compiled/admission.json). Only original
inputs are linked, without CRT/libc/libogc/compiler runtime. The producer stays outside
the runtime and installed package. No project redistribution/publication grant follows.

## Local cost and CI

Each successful canonical run emits `check-report.json` with monotonic preparation,
configure/build, native/control, package and total durations plus build counts. Normal
package receipts identify the exact tested archive/header and all three caller fixture products.
Per-run numerical observations are retained there and in execution summaries; changing
a prose timing table does not trigger a self-invalidating source/hash/retest cycle.

The observed normal package stage is the largest local stage because two consumer builds
must be fresh to prove independent discovery and relocation. It performs zero producer
rebuilds. The private core source compilation supplies distinct failure-injection evidence;
normal production tests still execute the normal library. The sanitizer lane performs no
duplicate package proof. Negative freshness probes refuse before consumer builds, and input
controls reuse an already-built consumer. No measured redundant producer build remains.

The prepared workflow has one job with canonical normal and instrumented commands, no
matrix, downloads, caches or uploads. No remote/provider is configured. Hosted setup,
fetch, critical path and cost remain unavailable; local durations are not hosted estimates
or emulator throughput. Inspect actual first authorized hosted timings before adding a
cache, matrix, dependency or concurrency. Versioned regression routing is validated and
freshness-bound so a generic CMake detection no-op cannot qualify.

Actual local tools: Apple Clang 21.0.0, CMake/CTest 4.4.3, Python 3.14.4, configured native
archive/symbol tools and actionlint 1.7.12 on macOS arm64. CMake 3.24 is a provisional
feature floor, not tested minimum support. Package identity currently uses the tested
Unix static-archive and Makefiles layout; Windows, other hosts and tool floors remain
unqualified. Scoped deterministic Darwin archive/install metadata preserves tested bytes
across install/relocation; no cross-host binary-reproducibility claim follows.

## Limits and next scope

Qualification covers the original assembly guests and this exact admitted externally
compiled C ELF. General C/EABI/CRT/libc/libogc, devkitPPC/GCC, elf2dol and arbitrary
compiler output remain unqualified. Static format
acceptance and repeatable results do not establish ordinary homebrew or game compatibility.
The ELF address-pair policy and DOL overlap policy are explicit project choices.

No retail region/revision/firmware identity, retail reset/boot, hardware cycles,
Gekko FPU/paired-single/MMU/cache, GX/VI, DSP/ARAM/audio, SI, DI, EXI/cards, snapshots,
durable persistence, physical controllers or game qualification is claimed. Native
embedding is not a security sandbox: accessible buffers and per-instance serialized
calls are caller obligations. Exhaustive fuzzing and descendant-process cleanup are
not established. LibFuturo adoption remains unqualified.

There is no software release or publication. Broader admitted producer fixtures, CPU,
guest-derived graphics/input/audio, an original playable loop and separate boot/media/
persistence routes remain future work requiring their own selected scope and evidence.

## Sources

- [Zig signed downloads](https://ziglang.org/download/), [Clang cross compilation](https://clang.llvm.org/docs/CrossCompilation.html) and [compiled fixture admission](../fixtures/compiled/admission.json) — producer identity and bounded exact-fixture contract.

- [Native homebrew contract and primary format/ISA references](homebrew-profile.md), [synthetic profile](synthetic-profile.md) and [fixture admission](../fixtures/original-dol.json).
- [ELF generic ABI program headers](https://refspecs.linuxfoundation.org/elf/gabi4+/ch5.pheader.html) and [PowerPC ELF supplement](https://refspecs.linuxfoundation.org/elf/elfspec_ppc.pdf) — format conventions, not console startup.
- [CMake import/export guide](https://cmake.org/cmake/help/latest/guide/importing-exporting/index.html) — relocatable package mechanics.
- [Clang AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html) — instrumentation guidance; actual execution evidence is local.
- [GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) and [prepared workflow](../.github/workflows/check.yml) — preparation, not an observed hosted run.

## Compiled architectural state evidence

The exact admitted compiler ELF now has native tests for complete mapped RAM,
all GPR/CR/PC and separate LR preservation around refused calls and faulting
instructions. Independent hand-word vectors cover signed branch displacement
limits, link capture, masked LR targets and successful branch retirement before
an invalid-target fetch fault. Stack update tests cover old-source aliasing,
first/last mapped words, alignment/range and modular-EA refusals. The mapped
instruction window cannot reach true 32-bit PC wraparound; no such execution is
claimed.

Reset tests destroy caller source storage, execute partial call/stack paths and
labelled terminal variants, then compare every startup RAM byte and exposed CPU
field after repeated reset. The terminal variants only replace the idle word in
caller-owned memory; they are not additional admitted producer products. Positive
compiled evidence still uses the unchanged 796-byte ELF, independent input 6→29
oracle and ordinary bounded idle. Interleaved machines and both profiles test
isolation, sticky terminal reporting, output sentinels and retained future reset
content.

The canonical normal and actual ASan/UBSan gates require all 17 compiled native
cases and the existing 10 offline controls alongside unchanged legacy suites.
Each missing native case and the historical smaller report are rejected. Actual
package checks reject stale test sources/executable/JUnit and missing JUnit while
clearing seeded old pass receipts. Regression uses no guest-producer invocation;
installed proof uses exactly two consumer builds and now executes the same exact
compiled ELF through each prefix. Native state tests and installed adoption establish
distinct boundaries; neither establishes broader C/EABI/libogc/hardware compatibility.
