# GameCubicle engineering research

Prepared 2026-11-09 local / 2026-11-10 UTC. These are focused source observations,
proposals and open questions, not accepted requirements or hardware qualification.
Independently verify material hardware/API claims, source versions, rights,
released artifacts, route qualification and stops against current evidence.

## Public evidence and limits

Sources below were accessed 2026-11-10 UTC. Pinned implementation references
make the inspected revision reproducible; they are not silicon specifications.
No firmware/game/SDK/vector binaries were acquired, built, admitted or run.

- [Dolphin README](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Readme.md)
  identifies established GameCube/Wii prior art. Its
  [COPYING](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/COPYING)
  says most original code is GPLv2+, with per-file SPDX terms and aggregate
  GPLv3 compatibility. Study behavior and tradeoffs; do not copy implementation
  into a differently licensed core without a deliberate compatible rights decision.
  Neither a download nor a repository license licenses unrelated game/firmware bytes.
- Dolphin's [paired-single interpreter](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/PowerPC/Interpreter/Interpreter_Paired.cpp)
  contains separate paired operations and guest floating-point handling. Its
  [boot emulation](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/Boot/Boot_BS2Emu.cpp)
  explicitly sets translation/register state and performs disc/apploader work.
  These are useful implementation evidence for why a generic PowerPC interpreter
  or copied executable entry point does not by itself qualify a GameCube boot path.
- Dolphin's [GameCube SI controller implementation](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/HW/SI/SI_DeviceGCController.cpp)
  models origin state and mode-dependent packing of sticks/triggers/analog fields.
  Test the selected protocol/mode rather than treating host normalized axes as
  raw wire values. Agreement with this implementation is differential evidence.
- [Dolphin hardware tests README](https://github.com/dolphin-emu/hwtests/blob/f28077b139eec18967f60db6ce1e15b182dfeac0/Readme.md)
  describes a GPLv2 GameCube/Wii test suite, devkitPPC/libogc prerequisites and
  a Wii Homebrew Channel/TCP execution route, including slow tests. Crucially,
  the inspected [CMake](https://github.com/dolphin-emu/hwtests/blob/f28077b139eec18967f60db6ce1e15b182dfeac0/CMakeLists.txt)
  links Wii libraries and uses `-mrvl`. It is not a ready-made GameCube fixture
  admission. Check each test's code/assets/license, hardware dependencies,
  expected-result ancestry and Gekko-versus-Broadway applicability. A hardware-test
  name does not prove its output was captured from the selected GameCube hardware.
- [libogc](https://github.com/devkitPro/libogc/blob/ef718e2d7df5e5b1750a9e1a67c17350bdd30d3e/README.md)
  is a C library for GameCube/Wii homebrew. Its
  [license](https://github.com/devkitPro/libogc/blob/ef718e2d7df5e5b1750a9e1a67c17350bdd30d3e/LICENSE)
  includes a permissive origin/alteration/notice grant plus derived-code notices;
  review exact files and transitive linked pieces before fixture admission.
  Its [pad API](https://github.com/devkitPro/libogc/blob/ef718e2d7df5e5b1750a9e1a67c17350bdd30d3e/gc/ogc/pad.h)
  exposes four ports, buttons, sticks/substicks, triggers and motor control.
  This is an authoring/toolchain candidate and observable API, not a selected
  host runtime dependency or proof of hardware edge behavior.
- [devkitPPC GameCube rules](https://github.com/devkitPro/devkitppc-rules/blob/bdc9dcb88c6e85fe7d5745154ed83f5f309480c1/gamecube_rules)
  use the GameCube target/library path and `-mogc -mcpu=750 -meabi -mhard-float`,
  with ELF-to-DOL conversion. Pin actual compiler/binutils/runtime versions
  when generating fixtures. Cross-building C code does not establish that an
  initial subset core can run its startup/runtime, interrupts or cache operations.

Acquire verified public manufacturer PowerPC/Gekko instruction references and
credible Flipper/device documentation when deriving exact behavior. This setup
did not review a complete manufacturer hardware manual, protected SDK material,
all Dolphin subsystems or all test bodies. Do not present the topic list as
settled hardware facts. Gekko-specific edge cases need their own evidence;
generic PPC750 documentation and Wii observations are not interchangeable.

## Recommended architecture questions

Select a named retail GameCube profile; keep Wii/Triforce and optional peripherals
outside its implied scope. An instruction interpreter is a useful correctness
baseline before measured JIT work, but is a proposal, not a throughput promise.
In portable C, define integer overflow/shifts/endian access explicitly; guest
FPU flags, rounding, NaNs and estimates need independent expectations rather
than reliance on host compiler defaults or unsafe fast-math.

One guest-time scheduler should make CPU, GX command processing, VI, DSP/audio,
ARAM, DI, SI and EXI interactions observable. Define instruction/cycle/event
units and partial/budget-limited results. A guest that never reaches a display
boundary must still return within a declared bound. Avoid premature parallel
CPU/GPU/DSP workers before deterministic ordering and cross-thread ownership
have a tested reason to become more complicated.

Define GX correctness separately from presentation: FIFO/state/vertex behavior,
EFB and copy/scanout need measurable assertions. A small software reference path
is a candidate oracle aid, not a requirement to implement every renderer twice.
Likewise audio DSP execution, any HLE service, sample generation and host playback
have different scope and failure classes. Treat unsupported behavior explicitly.

State includes relevant scheduled events, pending transfers, CPU/device state,
media/firmware identity and input state. Memory cards are persistent devices;
SRAM/RTC and per-card storage need independent identity and host write policy.
Snapshots are not card exports, cross-core portability or crash-safe durability.
Test rejected imports without mutation and fresh-process restore only when the
claimed identity/format/build scope is implemented.

## Native API and LibFuturo

A 2026-11-10 selected live contract/header read found experimental source API,
opaque instances, bounded progress, caller-owned raw A/V, a 32-bit logical buttons
field sampled at advance start, contiguous content loading and profile-bound
persistence/snapshots. Current profiles are synthetic/NES/Atari 7800, not GameCube.
Recheck the live public/project-owned contract before adoption; no version or
release dependency is selected by these observations.

Fit decisions: analog axes/triggers and digital clicks/rumble/port identity;
firmware provisioning; potentially large disc sources with deterministic read
completion; eject/swap/lid semantics; independently identified card slots;
video fields/mode changes; audio capacity/clock and bounded advancement.
The explicit fine clock is NES-specific. Existing frame intervals need not be
identical duration; do not invent a constant-frame constraint. A limited diagnostic
route may need less, but its capabilities and unsupported paths must be explicit.

Keep the native machine interface honest and evaluate shared API changes with a
concrete consumer rather than degrading machine semantics. Shared-project edits
need their own authority. Prove the exact selected route through an installed,
relocated consumer, not an adapter compile or source-tree include. Native C is
not a sandbox, and WASI execution does not qualify a browser host.

## Cross-project lessons and test plan

Focused current sibling reads supply reusable mechanisms, not GameCube behavior:

- Dreamblast's explicit diagnostic profile and retired-instruction budgets show
  how to expose limited support honestly. Its real-guest and host-double harness
  tests distinguish wrong semantic results, no progress, missing output,
  malformed reports and harness faults. Its lessons warn against research/process
  overhead and assertions disappearing in optimized test configurations.
- LibFuturo's installed consumer checks actual package-prefix selection and
  conflicting imports. Copy the boundary principle, not all its route-specific
  receipts or state machinery. Native/source/WASM/browser evidence stay distinct.
- Schwaystation's CPU/vector progress and fail-closed CI classification illustrate
  that an early 3D project can advance beyond old test-card summaries. Its PS1
  facts and timing do not transfer. Tendies64 is still in its foundation phase;
  its planned graphics/consumer work is not completed qualification.
- GabbaBoy's required hosted run remains stopped at its existing macOS cap.
  Treat that as a lesson to measure critical paths early, not permission to
  retry, change its cap, or copy its large suite into a new core.

No sibling builds/tests/CI/hardware were run. Reports are historical project-owned
claims, selected source is code observation, and this section's transfer is synthesis.
Do not inherit sibling scope/licenses/releases/stops as GameCubicle decisions.

Begin with one canonical local check aligned with fast required CI once behavior
exists. Test component behavior, bounded guest semantics, public lifecycle/error
postconditions, an independent installed/relocated consumer and eventually a real
host. Use exact expected inventories and fail on empty/all-skipped results.
Include valid, malformed and boundary input; instance isolation/reset/continuation;
zero/excessive budgets; unaligned/truncated/overflowing executable sections and
entry points; unsupported instructions; exact/undersized A/V buffers as implemented.
A loader refusal must have explicit state/output preservation rules.

Build an original diagnostic from source or document every literal instruction
and expected result. Record generator/compiler versions, source and binary hashes,
profile/boot preconditions, dependencies/assets/notices, expected-result source
and redistribution rights. Prefer literal semantic RAM/register/progress checks
plus independent device/video/audio expectations when those exist. Hash equality
proves repeatability; interpreter/JIT agreement can share bugs; differential
emulation is not original-hardware accuracy. Add wrong-result/wrong-input,
missing-output, timeout and harness-failure controls so false success is visible.

Use sanitizers and targeted parser/state fuzzing when real seams exist. Retain
expensive matrices/fuzzing/benchmarks only for distinct faults at practical cost.
Measure throughput, latency, memory and CI wall time separately on named correct
workloads. After CI runs, inspect slow jobs, duplicate builds/fetches and matrix
value before adding caches, concurrency or dependencies. Test the exact release
artifact and inventory when qualification/rights/publication authority are ready.

## Adversarial recommendation and open choices

A direct-entry diagnostic is reproducible and keeps initial rights/dependencies
small, but can become an isolated toy. Counter that with a rolling playable
homebrew/GX/audio/boot journey and explicit acceptance boundaries. A libogc
program offers better adopter value but may hide broad runtime/device needs;
a firmware-first route adds provisioning and more coupled hardware before a
small semantic win. Compare all three at GSD kickoff. Do not spend an entire
milestone inventing evidence bureaucracy before one meaningful guest result.

The recommended small original guest plus native/installed boundary is a
candidate only. First milestone, exact profile/boot/media/peripherals, C toolchain,
API/LibFuturo adoption, license, visibility and release channel remain open.
Routine reversible choices follow AUTONOMY.md; real owner decision gates remain.
