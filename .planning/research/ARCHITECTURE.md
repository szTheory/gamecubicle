# Architecture Research

**Domain:** Portable Nintendo GameCube emulator core and native host integration  
**Researched:** 2026-11-09 local / 2026-11-10 UTC  
**Confidence:** MEDIUM

## Standard Architecture

### System Overview

Use one deterministic machine instance behind a small portable C interface. The
machine owns guest CPU/device state and advances it from explicit guest work or
time budgets. The host owns wall-clock pacing, physical input mapping, file and
device access, presentation, and durable writes.

```text
┌────────────────────────── Host application ───────────────────────────┐
│ input mapping │ content/firmware source │ audio/video presentation     │
│ wall clock    │ persistent-write policy │ frontend / optional adapter  │
└──────────────────────────────┬─────────────────────────────────────────┘
                               │ native C API, caller-owned spans/events
┌──────────────────────────────▼─────────────────────────────────────────┐
│                       GameCubicle machine instance                     │
│ profile + boot state │ deterministic scheduler │ bounded result/status │
├───────────────────────────────────────────────────────────────────────┤
│ Gekko + MMU/cache │ guest memory/bus │ Flipper GX/EFB │ VI scanout      │
│ DSP + AI + ARAM   │ DI/disc          │ SI/controllers │ EXI/cards/RTC   │
├───────────────────────────────────────────────────────────────────────┤
│ guest RAM/device state │ scheduled events │ explicit media identities  │
└───────────────────────────────────────────────────────────────────────┘
```

The broad component list follows Nintendo's published GameCube overview, which
identifies Gekko, Flipper graphics, a separate custom DSP, main and A memory,
disc media, controller ports, and memory-card slots. Dolphin's public source is
useful implementation precedent for keeping CPU, boot, VI, DSP, DI, SI, and EXI
logic in separate subsystems; it is not a silicon specification or correctness
oracle. [Nintendo technical details](https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html),
[Dolphin paired-single interpreter](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/PowerPC/Interpreter/Interpreter_Paired.cpp),
[Dolphin boot emulation](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/Boot/Boot_BS2Emu.cpp).

### Component Responsibilities

| Component | Responsibility | Typical implementation |
|-----------|----------------|-------------------------|
| Native C boundary | Opaque instance lifecycle, profile/capability queries, bounded progress, input, raw outputs, inspection, media and state operations | Portable C ABI with explicit struct sizes, ownership, limits, and status postconditions |
| Profile and boot route | Names the retail target, region/revision/video assumptions, and exact initial machine state | Data/configuration plus route-specific initialization; keep synthetic entry, DOL/ELF, IPL HLE, and actual firmware/disc boot distinct |
| Guest scheduler | Orders CPU, device, DMA, interrupt, scanout, and audio events in deterministic guest time | One event queue or equivalent deterministic scheduler; avoid host-clock scheduling in the core |
| Gekko and memory system | Guest integer/FPU/paired-single behavior, exceptions, address translation, cache-visible instruction/data behavior, and bus accesses | Start with an interpreter as a correctness baseline; model the selected CPU/profile rather than assuming generic PowerPC is complete |
| Flipper GX and VI | Guest graphics command/state behavior, EFB work/copies, and timed scanout | Keep GX work and VI scanout observable; provide raw completed output separately from host window/presentation code |
| DSP, AI, and ARAM | DSP execution or explicitly scoped HLE, audio-interface transfers, ARAM/DMA, and guest sample production | Separate DSP state and transfers from host playback, resampling, and device latency |
| DI | Guest drive commands, status, data delivery, and scheduled completion/interrupt behavior | A guest-visible device consumes immutable host-supplied content through a bounded source boundary |
| SI | Four standard controller ports and guest protocol/state, including axes, analog triggers, digital clicks, and rumble output | Machine receives logical input at a declared sampling boundary; host calibration and physical-device mapping stay outside |
| EXI and persistent media | Guest-visible card/RTC/firmware access and per-device identity/state | Keep card media distinct from SRAM/RTC and machine snapshots; host decides when guest changes become durable |
| Host adapters | CLI, GUI, optional libretro or other integration, presentation and physical device support | Separate adapter modules call the native machine contract; no adapter becomes the only path to the core |

The IBM 740/750 manual describes the base 32-bit PowerPC programming, cache,
exception, memory-management, and timing models; NXP still lists the 750 family
manual and errata. Treat that material as the base CPU reference, not as proof
that a generic 750 core implements Gekko. Dolphin's paired-single implementation
is evidence that the Gekko extension needs its own FPU execution and state path.
Exact FPU corner cases, MMU/BAT behavior, cache visibility to DMA, and hardware
cycle counts remain unqualified here. [NXP MPC750 references](https://www.nxp.com/products/MPC750),
[IBM 740/750 manual mirror](https://www.bitsavers.org/components/motorola/PowerPC/1998_PowerPC_740_PowerPC_750_Users_Manual.pdf).

### Recommended Project Structure

```text
src/
├── api/                 # public C ABI, lifecycle, validation, result types
├── machine/             # profile, reset/boot state, scheduler, event ordering
├── cpu/gekko/           # interpreter, integer/system ops, FPU/paired-single
├── memory/              # guest address map, MMU, bus, RAM, cache visibility
├── devices/flipper/     # GX, EFB, VI, DSP, AI, ARAM, PI
├── devices/di/          # disc command/state machine and content requests
├── devices/si/          # four guest controller ports and protocol
├── devices/exi/         # card, RTC, IPL/firmware-facing device boundaries
├── content/             # bounded DOL/ELF/container readers and identities
├── state/               # snapshot encode/decode and compatibility metadata
└── host/                # CLI and optional frontend/adapter; no guest ownership
tests/
├── unit/                # CPU, scheduler, parser, and device semantics
├── guests/              # admitted source-built diagnostic/homebrew fixtures
└── consumers/           # independently built installed/relocated C consumer
```

This is a proposed module map, not a frozen file layout. Keep boundaries around
guest behavior and ownership rather than creating a service/process per chip.
Use private implementation headers between modules and keep host/platform
dependencies out of `cpu/`, `memory/`, and machine scheduling.

### Architectural Patterns

#### 1. One deterministic guest-time scheduler

**What:** CPU work and device events share one ordered guest timeline. The host
asks the machine to advance by an explicit amount of supported guest work/time;
the result reports actual progress, the stopping reason, and any bounded
overshoot. A budget in retired instructions is valid only when named as such;
it is not a claim about physical cycles. Device edges and event ordering should
be added only when primary evidence or an independent oracle establishes them.

**When to use:** From the first machine instance, including a synthetic direct
entry route. It prevents a later GUI or audio callback from quietly becoming the
emulator's clock.

**Trade-offs:** A deterministic single-threaded scheduler is easier to reason
about and replay. It can leave host parallelism unused until there is measured
need. Do not split CPU/GX/DSP worker threads before ordering, shared memory, and
ownership can be tested across that boundary.

#### 2. Explicit target profile and independent boot routes

**What:** Every load selects a named target/boot profile and establishes all
initial state the route depends on: CPU registers, memory contents, translation,
device state, firmware identity, and media identity. Keep retail GameCube
profiles separate from Wii, Triforce, Game Boy Player, and optional/network
peripherals.

**When to use:** Any route beyond a fixed, documented synthetic test state.

**Trade-offs:** More metadata and route-specific setup are required, but passing
one route cannot be misreported as proving another. A synthetic direct-entry
test can establish a small CPU/API claim; it does not establish DOL/ELF startup,
IPL HLE, real firmware boot, disc boot, GX emulation, or game compatibility.

#### 3. Native boundary with explicit ownership and refusal semantics

**What:** Expose opaque machine handles and operations resembling
`create(profile)`, `load(route, content)`, `advance(budget, input, outputs)`,
`inspect(...)`, `snapshot(...)`, and `destroy(...)`. Specify whether each pointer
is borrowed for the call or retained, who allocates output storage, and what a
successful or refused operation changes.

Input should be sampled at an explicit guest-time boundary. Raw video/audio
formats, dimensions, rates, capacities, and valid extents belong in result
metadata; destination buffers belong to the caller. A read-only inspection API
must not emulate a guest load: guest reads can have translation, exception, MMIO,
status-clear, or FIFO side effects. Validate a request before mutation. Invalid
load/restore or undersized output capacity should leave machine state and caller
buffers unchanged; a bounded `advance` may report partial progress and must say
exactly how much occurred. In-process C integration is not a security sandbox.

**When to use:** Always, so CLI and installed consumers exercise the same
contract as future frontends.

**Trade-offs:** Explicit status/result structures take more API design than
callbacks that expose internals, but they let a host make pacing, buffers,
errors, and continuation predictable.

#### 4. Host-supplied content and explicit durability

**What:** Do not pass host paths into guest logic. The host opens/identifies
content and firmware, then supplies immutable bytes or services bounded content
requests. For disc reads, host I/O latency is not guest time: report a pending
content request, then schedule DI-visible completion in the machine timeline
when the bytes or a deterministic read failure are supplied. The host owns
physical file access and external resource limits.

Memory cards are guest devices with stable slot/card identities. Guest writes
change emulated card state; host code stages, commits, and verifies durable
storage explicitly. Snapshots must document whether they embed card state or
require a matching external media identity, and must never silently commit a
card. Rejected imports/restores need a no-mutation postcondition.

**Trade-offs:** A request/fulfillment handoff is more API work than synchronous
file reads, but it keeps filesystem stalls and disk errors out of guest timing
and gives a large disc image a bounded, non-contiguous access path.

### Data Flow

1. The host creates a named retail GameCube profile and selects an explicit
   boot route. The machine establishes route-specific initial CPU, memory, and
   device state.
2. The host supplies rights-cleared content/firmware and stable identities.
   Parsers enforce size, overflow, range, and work bounds before data reaches
   guest execution.
3. The host submits logical input at the declared sampling point and calls
   `advance` with a bounded budget. The machine orders CPU and device events
   using guest time only.
4. DI/content requests, output availability, and stop reasons return through
   result/event structures. The host fulfills external reads and decides how to
   pace the next guest advance.
5. The machine writes raw video/audio to caller-owned spans and reports exact
   metadata. Host code presents/resamples them and handles physical devices.
6. Guest media writes and snapshot bytes cross separate explicit handoffs. Host
   code owns persistent commits, checkpoint I/O, and acknowledgment.

## Boot Route and Build-Order Choices

No first milestone is selected by this architecture research. Preserve these
routes as comparable choices:

| Route | What it can prove | Main prerequisites and limit |
|-------|------------------|-----------------------------|
| Synthetic direct entry | A small, original guest result; bounded scheduler; native lifecycle and installed consumer | Fixed synthetic state and documented supported instruction subset; proves no console boot or generic software compatibility |
| Source-built DOL/ELF homebrew | Loader, guest memory placement, and a meaningful homebrew path | Bounded executable parser, route-specific register/device state, startup/cache/interrupt/runtime needs; a tiny program is not general libogc compatibility |
| IPL HLE | A defined firmware-like boot service path without distributing firmware bytes | Must implement and qualify the selected behavior; HLE is a distinct boot route and cannot be described as original IPL execution |
| User-supplied firmware and disc boot | The real firmware/disc route for the selected profile | Rights-cleared user-supplied firmware, DI/media behavior, region/revision state, broader CPU/device interactions; highest coupled prerequisites |

Recommended rolling capability order: establish the C machine and installed
consumer; add meaningful source-built guest execution; build an input-driven
graphics/VI path and then DSP/AI audio; broaden into a small playable
rights-cleared program; add the selected normal boot/disc route and persistent
EXI media; then widen software compatibility and optimize measured hot paths.
This order keeps later user value visible while allowing the first milestone to
be chosen independently. A homebrew-first slice offers earlier program value
but pulls loader/startup/device support forward. Firmware-first puts the most
coupled and rights-dependent route first. A direct-entry diagnostic is the
smallest boundary proof and should not become a product ceiling.

## Scaling Considerations

Emulator scale is driven by guest workload and supported hardware behavior, not
server user counts.

| Workload scale | Architecture adjustment |
|----------------|-------------------------|
| One diagnostic guest | Keep the interpreter and deterministic scheduler simple; check semantic guest output and public API behavior |
| Homebrew with input, graphics, and audio | Add event/device seams and output capacity reporting; measure guest throughput and host presentation separately |
| Broad retail compatibility | Add evidence-backed instruction/device behavior, profile/region coverage, and targeted performance data; consider JIT or host acceleration only behind the same machine semantics |

Do not use host frame rate as a proxy for emulated timing. The official
PowerPC 750 manual covers instruction, cache, MMU, exception, and timing
models, but it does not provide a GameCube-wide CPU/GX/DSP/DI/SI/EXI scheduler
contract. Exact cross-device cycle ordering remains future research.

## Anti-Patterns

### Instruction count presented as hardware cycles

**What people do:** Stop after N interpreted instructions and label the result
cycle-accurate.  
**Why it's wrong:** CPU retirement counts do not account for instruction costs,
memory/cache effects, DMA, interrupts, scanout, DSP, or device events.  
**Do this instead:** Name diagnostic budgets as retired instructions; add a
profile-defined guest-time model only with source-backed timing evidence.

### Treating a framebuffer as GX emulation

**What people do:** Return pixels from a host renderer or copied test image and
claim graphics support.  
**Why it's wrong:** GX command/state behavior, EFB copies, XFB memory, and VI
scanout are guest-visible work; presentation pixels do not prove them.  
**Do this instead:** Keep graphics command execution, EFB/copy, and VI assertions
distinct from raw output presentation. Nintendo's published feature list shows
the graphics workload's breadth; it does not specify every behavior needed to
implement it.

### One boot setup reused for every route

**What people do:** Set the PC to an executable entry address and count that as
homebrew or firmware boot.  
**Why it's wrong:** Route-specific registers, translation, memory, device state,
and firmware/disc services differ. Dolphin's boot implementation is useful
evidence that boot emulation performs explicit setup; it remains implementation
evidence, not the hardware oracle.  
**Do this instead:** Name each route and state its initial machine conditions
and unsupported transitions.

### Host services inside guest execution

**What people do:** Read files, sample physical devices, read wall clocks, play
audio, or commit saves from CPU/device code.  
**Why it's wrong:** It makes replay, headless embedding, bounded progress, and
refusal behavior depend on host state.  
**Do this instead:** Exchange immutable content, logical input, raw outputs, and
explicit persistence requests across the native boundary.

## Integration Points

### External Services and Adopters

| Integration | Pattern | Notes |
|-------------|---------|-------|
| CLI/headless runner | Use only the public C API | It should be independently built/installed so source-tree includes cannot hide package errors |
| GUI/host frontend | Own event loop, clocks, device mapping, presentation, and save policy | Keep core calls bounded; display/audio latency remains host behavior |
| Disc image or firmware source | Host-owned immutable content identity plus bounded byte/request handoff | No paths or protected content are embedded in the core; deterministic guest completion is separate from host I/O latency |
| Optional libretro bridge | Adapter from the native API | Do not flatten analog input, port identity, firmware, disc source, or persistent-media semantics to fit an adapter |
| LibFuturo | Unqualified candidate | Public web/GitHub checks in this pass did not locate a versioned public contract that establishes GameCube fit. Require a public contract and a real installed/relocated GameCube consumer before adopting it; no profile or compatibility claim is made here. |

The LibFuturo finding is LOW confidence because it is a search limitation, not
proof that no public contract exists. The project should recheck when a public
versioned contract is available; do not base the native ABI or flatten machine
semantics around an unverified adapter.

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| CPU ↔ memory/MMU | Guest address-space access through translation and bus semantics | Direct inspector access must be a separate, non-mutating path |
| CPU ↔ devices | Guest-visible registers, memory operations, interrupts, scheduled events | Keep device status and completion in machine state |
| GX ↔ VI | GX/EFB/copy state produces guest memory/output state; VI samples it on guest timing | A host image is only output, not evidence of command/raster correctness |
| DSP/AI ↔ ARAM | Transfers and sample production are machine events | Host PCM buffers and audio device are downstream |
| DI ↔ host content source | Request/data/result handoff with stable media identity | Host latency never advances guest time implicitly |
| EXI ↔ host persistence | Guest card/RTC operations plus explicit host commit protocol | Separate each card slot, card identity, machine snapshot, and durable save acknowledgment |

## Confidence and Open Questions

| Area | Confidence | Limit |
|------|------------|-------|
| Top-level GameCube components | MEDIUM | Nintendo's published specs establish component presence and coarse specs, not full programming semantics |
| Base CPU architecture | MEDIUM | NXP/IBM 750 material is not a complete Gekko/GameCube reference |
| Native boundary recommendation | MEDIUM | This is an architecture recommendation from the project's explicit machine/host constraints, not an adopted ABI |
| Device timing and edge behavior | LOW / unknown | Exact GX/VI/DSP/ARAM/DI/SI/EXI ordering, completion timing, and hardware corner cases are not established here |
| LibFuturo GameCube fit | LOW / unqualified | No verifiable public current contract was located in this pass |

Later phase research should ground Gekko FPU/paired-single/quantized-load
semantics, MMU/cache/DMA visibility, GX/VI behavior, DSP HLE/LLE and ROM policy,
DI command timing, SI calibration/disconnect behavior, EXI/card persistence,
and boot state for each chosen route. Do not fill those gaps with emulator
agreement alone or claims based on Wii behavior.

## Sources

- [Nintendo GameCube technical details](https://www.nintendo.com/en-gb/Hardware/Nintendo-History/Nintendo-GameCube/Technical-Details/Technical-Details-627134.html) — manufacturer overview of Gekko, Flipper, memory, graphics feature breadth, DSP, disc and ports.
- [NXP MPC750 product and reference-document index](https://www.nxp.com/products/MPC750) — current manufacturer index for the 750 family user manual and errata.
- [IBM PowerPC 740/750 RISC Microprocessor User's Manual](https://www.bitsavers.org/components/motorola/PowerPC/1998_PowerPC_740_PowerPC_750_Users_Manual.pdf) — publicly mirrored family manual; use only for base 750 architecture, not GameCube-specific behavior.
- [Dolphin paired-single interpreter at a pinned revision](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/PowerPC/Interpreter/Interpreter_Paired.cpp) — implementation precedent, not silicon qualification.
- [Dolphin boot emulation at a pinned revision](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/Boot/Boot_BS2Emu.cpp) — route-specific boot setup implementation evidence.
- [Dolphin VI](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/HW/VideoInterface.cpp), [DSP](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/HW/DSP.cpp), [DI](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/HW/DVD/DVDInterface.cpp), [SI](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/HW/SI/SI_DeviceGCController.cpp), and [EXI](https://github.com/dolphin-emu/dolphin/blob/41799046d68b2e5ea7cfde91f122320a472b7a61/Source/Core/Core/HW/EXI/EXI.cpp) — public emulator subsystem examples; not independent hardware evidence.

---
*Architecture research for: GameCubicle*
*Researched: 2026-11-09 local / 2026-11-10 UTC*
