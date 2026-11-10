# Diagnostic milestone qualification

## Scope and result

The qualified route is `synthetic-integer-1`: an original bounded integer guest
through a portable native C API. Independent path arithmetic predicts mailbox
15/15, 28 retired instructions, PC 0x10034 and the skipped decoy. This is no
retail boot or game claim.

A separate two-file C project consumes the installed public target/header from
copied sources outside producer trees. It executes the exact semantics before
and after prefix relocation. The actual compiled header and imported archive
are inside the chosen prefix and match the tested producer artifact hashes.
The standalone package helper also requires a receipt binding the current source,
header, build configuration, archive, test executable and test report digests.
Changed inputs require a new canonical check; old pass receipts are removed before
validation. This is local stale-evidence detection, not authenticated attestation.
Ambient conflicting discovery cannot replace explicit selection; deliberately
selecting the wrong package fails specifically for prefix identity. Installed
metadata contains no producer paths.

## Reproduction

```sh
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

Normal orchestration builds the producer once, runs native/harness checks, then
installs that tested artifact and builds two fresh independent consumers. The
instrumented command retains all native/host checks and confirms sanitizer-only
installation is refused. Package proof belongs to the normal lane.

Manual embedding example from the normal build:

```sh
cmake --install build --prefix /tmp/gamecubicle-prefix
cmake -S consumer -B build-consumer -DCMAKE_BUILD_TYPE=Release -DEXPECTED_PREFIX=/tmp/gamecubicle-prefix -DGameCubicle_DIR=/tmp/gamecubicle-prefix/lib/cmake/GameCubicle
cmake --build build-consumer
build-consumer/gamecubicle_consumer
```

The example prefix is caller-chosen. Verification itself creates and cleans only
owned temporary storage. It installs no system files and implies no publication
or license grant.

## Evidence inventory

| Boundary | Observed evidence |
|----------|-------------------|
| Guest/native | Twelve named always-on cases: exact results, bounded work, reset/inspect, refusal, isolation and 256 fixed-seed inputs |
| Host harness | Ten required controls plus wrong-result/artifact/provenance controls; strict inventories, child failure and direct-child deadline/reap |
| Memory/UB | Actual ASan+UBSan compile/link and full native execution; no findings in these runs |
| Package | Initial/relocated consumers, archive/compiled-header identities, ambient conflict, specific wrong-prefix refusal and producer-path exclusion |
| Fixture | Read-only source/byte digest and original-fixture schema; independent arithmetic ancestry and explicit local-validation rights scope |
| CI | Same commands in one prepared job; local actionlint. No hosted run or timing |

No third-party runtime dependency was added. Actual local tools: Apple Clang
21.0.0, CMake/CTest 4.4.3, Python 3.9.6 and actionlint 1.7.12 on macOS arm64.
CMake 3.24 is a provisional feature floor, not a tested minimum. Other hosts and
compiler floors remain unqualified. Package proof currently uses the tested
Makefiles generator and normal Unix static-archive layout.

## Local cost and CI

Successful canonical invocations write `check-report.json` in their build
directory: monotonic configure/build/native-controls/package/total durations,
one producer-build invocation and package helper counts. Normal package proof
requires two consumer builds and zero extra producer builds. Instrumentation is
distinct coverage and does not duplicate package proof.

Receipts measure local workflow cost, not guest throughput or hardware cycles.
Representative stages are recorded after final runs. Hosted setup/fetch,
critical-path and matrix costs are unavailable. The prepared workflow uses one
job, preinstalled tools and no matrix, package downloads, caches or uploads.
Inspect the first authorized hosted run's measured costs before adding them.

Representative successful local run after the orchestration change (seconds;
not a benchmark or hosted estimate):

| Stage | Normal | ASan+UBSan |
|-------|--------|------------|
| Configure | 0.316 | 0.298 |
| Producer build invocation | 0.474 | 0.432 |
| Native/harness controls | 0.552 | 0.670 |
| Package proof / development install refusal | 1.729 | 0.011 |
| Total including preparation | 3.073 | 1.412 |

The package stage dominates this run because both consumer builds must be fresh
to establish relocation. It performs zero extra producer builds. Those builds
add distinct evidence, so no cache, concurrency or matrix was added to remove
them. Subsequent receipts naturally vary and remain local ignored build outputs.

All four planning-probe items were unclassified by the generic text heuristic.
Explicit boundary review accounts for them without inventing hardware evidence:
PKG-01 uses installed caller plus actual compiled-header/archive identities;
PKG-02 uses relocation, old-prefix absence and specific conflict refusal;
TEST-04 uses executed commands, measured receipts and local actionlint with hosted
status unavailable; DOC-01 uses this self-contained report and independent source
review. The raw heuristic classification stays historical, with these concrete
dispositions attached rather than silently changing an unknown into a pass.

The first Darwin install probe changed only an archive-index timestamp through
ranlib. Scoped deterministic archiver/install metadata made the tested archive
byte-identical across install and relocation. This does not claim cross-host or
cross-toolchain binary reproducibility.

## Limits and next scope

No retail region/revision, firmware identity/video mode, hardware cycles, Gekko
FPU/paired-single/MMU/cache, DOL/ELF/libogc startup, firmware/disc boot, GX/VI,
DSP/ARAM/audio, SI, DI, EXI/cards, snapshots or game compatibility is qualified.
Capabilities negotiate availability, not device operations. Native embedding
is not a sandbox; accessible pointers and serialized instances remain caller
obligations. Descendant process trees, async recovery and exhaustive fuzzing are
unqualified. LibFuturo adoption remains unqualified.

There is no remote, hosted execution, selected license, visibility, publication
or release channel. Workflow milestone labels are distinct from software versions;
the CMake development placeholder is not a released version. Next candidates are
source-built rights-cleared homebrew, guest-derived graphics/input and audio,
then an original play loop and separate boot/disc/persistence work. Those need
their own milestone selection.

## Sources

- [Native profile and CPU references](synthetic-profile.md), [fixture admission](../fixtures/original-sum.json), [LibFuturo assessment](libfuturo-fit.md).
- [CMake import/export guide](https://cmake.org/cmake/help/latest/guide/importing-exporting/index.html) — relocatable package mechanics.
- [GitHub syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax.md), [pinned official checkout release](https://github.com/actions/checkout/releases/tag/v7.0.1), [Ubuntu 24.04 inventory](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md) — preparation sources, not hosted execution.
- [Apple archive tools](https://github.com/apple-oss-distributions/cctools/blob/main/man/libtool.1) — index updates; deterministic environment behavior was checked directly in the local install probe.
