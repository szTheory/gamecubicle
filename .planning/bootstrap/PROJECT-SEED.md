# Project idea: GameCubicle

## Owner direction and North Star

Build **GameCubicle**, a high-quality **Nintendo GameCube** emulator. The name
and project are selected. Prefer portable C for emulator/core implementation;
choose edition/toolchain from evidence, reopening Rust/C++ only for a concrete
need. Carry forward the routine autonomous workflow in AUTONOMY.md. This seed
is research input, not frozen requirements, an ABI, dependency, license or
selected first milestone.

Aim for faithful, performant, useful GameCube play through one deterministic
machine and clear host/core boundaries. Grow from verifiable slices toward
playable rights-cleared software and broader compatibility/performance. Keep
native embedding and LibFuturo fit in initial architecture. Existing emulators
provide strong prior art; identify concrete adopter value without assuming an
empty market. Name selection is not trademark clearance.

## Discover explicit profiles and boundaries

Retail Nintendo GameCube is the baseline product. Select exact region, board/
firmware identity and video mode from evidence. Wii, Triforce, Game Boy Player,
broadband/modem, GBA link and specialized peripherals remain separate candidates.
Do not silently include them because another emulator supports them.

Research and decide:

- Gekko integer/system/FPU behavior, paired singles and quantized loads/stores;
  endianness, alignment, exceptions, time base/decrementer, MMU/BAT translation,
  cache visibility and DMA ordering. Host floating point is not automatically
  guest-correct. Name implemented subsets and unsupported instructions honestly.
- Flipper/GX command FIFO and CP/BP/XF state, vertex formats, transforms,
  rasterization, textures/TEV, EFB copies and VI/XFB scanout. Compare a bounded
  software reference renderer and acceleration before selecting a first route.
  A triangle or copied framebuffer is not broad graphics compatibility.
- DSP instruction/microcode/ROM policy, HLE versus LLE, audio interface timing,
  ARAM and DMA, sample production and streaming. Separate guest audio correctness
  from host device latency/resampling; original replacement code needs its own
  provenance and license review.
- Boot routes: original fixed-state direct-entry diagnostic, source-built DOL/
  ELF homebrew, IPL HLE, owner-provided firmware and actual disc boot. Each needs
  explicit initial registers, memory, translation and device state. A loader
  success does not qualify firmware boot or general libogc compatibility.
- DI commands, completion/error/interrupt timing, reads, apploader/filesystem,
  lid/disc change and multiple-disc identity. Decide initial container formats
  separately from guest drive semantics and from compressed-format support.
- SI polling and controller identity, four standard ports, main/C-stick axes,
  analog triggers plus digital clicks and rumble output. Discover disconnect,
  origin/calibration and sampling behavior; keep physical input mapping outside.
- EXI memory-card protocol and capacity, card/slot identity and persistence;
  SRAM/RTC/configuration separately from cards and snapshots. Inject deterministic
  time and distinguish guest writes from host durability and recovery guarantees.
- Native API, bounded advance and overshoot, raw A/V, inspected state versus
  side-effecting guest reads, headless runner, installed consumer and host matrix.
  Assess LibFuturo against these concrete semantics before adopting it.
- Fixture rights/oracles, resource/parser bounds, dependency budget, interpreter/
  JIT tradeoffs, performance targets, license, visibility and release policy.

These discovery topics are not all initial-milestone requirements. Keep deferred
capabilities visible with clear evidence needed for promotion.

## Candidate sequence for GSD to compare

Recommended candidate: an explicit retail-targeted synthetic direct-entry
profile, a small original PowerPC diagnostic, bounded execution and semantic
memory/mailbox assertions through a public C interface and independently built
installed/relocated consumer. Include wrong-result, malformed load, timeout/
no-progress and failed-harness controls. Report precisely the instruction subset
and synthetic state used; do not claim console boot, cycles or game compatibility.

Then expand toward input-driven GX/VI and audio with meaningful guest assertions,
source-built homebrew and a small playable rights-cleared program. Keep normal
boot/disc behavior, memory cards and broader software on the rolling roadmap.
Compare this with a small libogc vertical slice and firmware-first alternatives.
The former may require substantial initialization/device support; the latter has
firmware-provisioning and broader hardware prerequisites. No first milestone
is selected by this recommendation.

## Host/core and LibFuturo fit

The machine owns guest behavior; host files/devices/clocks/presentation and
durable writes stay outside. Define firmware/content ownership, callbacks or
sector-source lifetime, deterministic read completion, time budgets, raw outputs,
input sampling and media/snapshot refusal postconditions before freezing the API.
In-process native integration is not a security sandbox.

The dated 2026-11-10 contract/header inspection found experimental LibFuturo C
profiles for synthetic, NES and Atari 7800 routes, with a 32-bit buttons field,
contiguous-content loading, caller-owned A/V and profile-bound media/snapshots.
No GameCube profile, analog input fields, independent firmware span or general
sector-source/eject/swap interface was found. These are current fit questions,
not proof that a narrow future route is impossible or a selected shared change.
Frame intervals may differ in duration; the explicit fine tick unit is
NES-specific. Never relabel it as GameCube time or flatten controls/media to
make an adapter compile. Recheck the live contract before relying on this input.
Keep optional libretro support from weakening the native interface and prove
actual adoption through an independent installed consumer.

## Evidence and execution boundaries

EMULATOR-DNA.md supplies public pinned references, oracle limitations and
verification recommendations. Recheck claims independently and flag conflicts.
AUTONOMY.md owns routine progress, milestone research, automation, CI efficiency,
rolling roadmap and exact-artifact release readiness. License/visibility, first
publication, paid services, physical testing, protected material and new milestone
scope retain their applicable decisions. No private reference corpus is needed
to understand or build this project.
