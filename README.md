# GameCubicle

GameCubicle is a portable C17 Nintendo GameCube emulator project. Its current
qualified scope includes an original synthetic integer guest, original project-assembled
DOL/static PowerPC ELF, and one admitted Zig-built freestanding C ELF through a
deterministic native C API and installed/relocated package. The admitted software
surface ELF also runs through that installed package and produces an independently
checked direct-Y PGM file, and an original video-interface guest's eight field-end
snapshots read back through the same package as raw YUYV. These are machine and embedding steps toward
useful GameCube play.

## Anarch

The GameCubicle model runs one third-party portable game, [Anarch](games/anarch/README.md) by Miloslav Ciz
(CC0 1.0), through a project platform layer. This says nothing about other games or retail software. No console
firmware is used.

To play it, download the core ZIP, `anarch.dol`, `ANARCH-NOTICE.txt` and `SHA256SUMS` of the 0.6.0 release from the
[release page](https://github.com/szTheory/gamecubicle/releases) into one folder and check them with
`sha256sum -c SHA256SUMS`. Install the core from the ZIP and put `anarch.dol` in the `gamecubicle` folder under your
ROM directory; the [core README](libretro/deck-core/README.md) has the steps. The core is for Linux x86-64 with
glibc 2.34 or later.

| RetroPad | Action |
|---|---|
| D-pad left | Turn left |
| D-pad right | Turn right |
| D-pad up | Move forward |
| D-pad down | Move back |
| A | Attack / confirm |
| B | Jump / leave map |
| X | Previous weapon |
| Y | Next weapon |
| L | Strafe left |
| R | Strafe right |
| Select | Show map while held |
| Start | Menu |
| Left stick | As the D-pad |

In menus, D-pad up and down move the selection, left and right on "play" choose the level, and A confirms. B does
nothing in a menu. It leaves the map view and, like A, moves past the story screens and restarts a level after a death.

- **Picture.** A 320x240 frame in which the game draws 160x120, doubled, at ray subsample 2. The plan was a 320x240
  game picture; heavy frames did not fit the time a frame has, so it was reduced. The game runs at 30 frames per second
  of guest time, and a frame that overruns is shown late.
- **Sound.** There is no sound.
- **Saves.** The game stores nothing, so it has no saves of its own and every level is open. RetroArch save states
  are a separate function of the core.
- **Finished level.** The screen shows "save? L no yes R". Right does nothing there, and neither does R; press L or
  D-pad left.

What is not measured, or not met:

- Speed on a Steam Deck is unmeasured.
- On GitHub-hosted x86-64 runners, the core's p95 time per field was within the 16.683 ms budget on an AMD EPYC 9V45
  and an Intel Xeon 6975P-C, and over it on an AMD EPYC 9V74 (18.676 ms) and an AMD EPYC 7763 (23.134 ms). Colour
  conversion and display are not in these times; see [field timing](docs/field-timing.md#anarch-results).
- The RetroArch test of Anarch drives it with A only. The other buttons and the stick are proven through the libretro
  input callbacks. No physical controller was tried.
- Hardware behavior is unverified.

## Build and check

Use a C17 compiler, CMake/CTest, Python 3 (standard library) and the compiler toolchain's
CMake-configured symbol tool. The core has no third-party runtime dependency.

```sh
python3 tools/check.py --build-dir build
python3 tools/check.py --build-dir build-sanitizers --sanitizers
```

The normal command builds once, requires all native/harness reports and proves a copied
standalone consumer against the exact installed archive/public header. It executes
synthetic, DOL, original ELF, compiler-built ELF, surface and VI routes before and after prefix relocation, with two fresh consumer
builds and no helper producer rebuild. It checks caller-fixture identities, specific input
failures, conflicting discovery, wrong-prefix refusal and stale-evidence rejection.

The second command actually compiles, links and runs ASan/UBSan coverage of normal core
and a private allocation-failure variant. It retains the semantic/boundary/campaign and
harness checks; instrumented development artifacts are refused installation. Missing,
skipped, malformed, partial or wrong-result evidence fails. No test silently qualifies
unsupported instrumentation. Both commands write local stage/build receipts under their
build directory; see [qualification](docs/qualification.md).

Observed local tools are Apple Clang 21.0.0, CMake/CTest 4.4.3, Python 3.14.4 and
configured native archive/symbol tools on macOS arm64. CMake 3.24 is a provisional feature
floor, not a tested minimum. Other hosts and archive layouts remain unqualified; hosted
Linux CI is qualified for the native, sanitizer and adapter lanes and the mutants job.
The versioned workflow configuration pins meaningful regression commands; qualification
binds its identity and refuses no-op drift. A GSD runtime is not needed to build or embed.

## Local desktop player

The optional macOS arm64 player runs one exact project-authored DOL through
the installed GameCubicle package and SDL 3.4.22, with keyboard control,
guest VI video and guest PCM. See the [desktop setup and verification guide](docs/desktop.md).

## Steam Deck preview

The optional Linux x86-64 libretro adapter supports the exact DOLs for
Paddle, Route, 2048, Vector Relay and Anarch through RetroArch, with a separate ES-DE system entry.
Paddle uses `homebrew-gx-audio-1`, Route uses `homebrew-si-1`, and 2048 and Anarch use
`homebrew-cpu-1`; see [the profile-7 document](docs/homebrew-cpu-profile.md).
The [Steam Deck preview build and setup](docs/steam-deck.md) covers the build,
the scripted 2048 run and the limits. See [Vector Relay](docs/vector-relay.md) for that game.
[Field timing](docs/field-timing.md) covers how to measure the core's time per field on a Steam Deck or a native x86-64 Linux host.

## Reproduce the fixture

The legacy literal guest, mnemonic source and external compiler product are separately admitted:

```sh
python3 tools/check.py --build-dir build --generate
python3 tools/check.py --build-dir build --check-provenance
python3 tools/build_dol.py --build-dir build --generate
python3 tools/build_dol.py --build-dir build --check
python3 tools/build_compiled.py --build-dir build --check
```

Project-assembled generated bytes/headers stay in `build/generated/`. The assembly builder uses only Python's
standard library and a narrow project-owned assembly grammar. Its original source,
separately authored instruction/layout goldens and arithmetic expectations are in
[the fixture source](fixtures/original-dol.s), [goldens](fixtures/original-dol-golden.json)
and [admission](fixtures/original-dol.json). The [legacy admission](fixtures/original-sum.json)
retains its original bytes and expected result.

Checks are read-only and refuse changed/missing products or contradictory admissions.
`--generate` reproduces bytes explicitly; `--admit` is separate reviewed source maintenance,
never verification repair. No external assets, firmware, games, SDK or guest runtime are
used. The assembly fixture does not establish compiler interoperability. Separately,
[original C caller/callee/startup](fixtures/compiled/) and its
[admission](fixtures/compiled/admission.json) pin a real 796-byte Zig 0.17.1
Clang/LLD ELF. Runtime input 6 gives literal 29 through compiled calls, two stack
frames, return and post-call work, published after 25 retired instructions.
Canonical checks execute the exact admitted bytes offline with no compiler download.

Explicit producer replay is separate and currently pinned to the admitted aarch64
macOS Zig archive, supplied by the caller:

```sh
python3 tools/build_compiled.py --build-dir build --rebuild --archive /path/to/zig-aarch64-macos-0.17.1.tar.xz
```

Replay verifies archive/compiler identities, uses isolated caches and byte-compares
without changing admission. The archive's Minisign-format signatures were authenticated
using OpenSSL and the published Zig key; the reference Minisign CLI was unavailable.
Source/startup, development producer, any linked input and generated output have separate
rights dispositions. No CRT, libc, libogc or compiler runtime is linked. These records
infer no redistribution or publication grant. See
[Zig signed downloads](https://ziglang.org/download/) and the
[exact homebrew contract](docs/homebrew-profile.md#admitted-compiler-built-c-fixture).

## Use the installed C package

The public target is `GameCubicle::gamecubicle`; callers supply bounded bytes and an
explicit `GC_CONTENT_DOL` or `GC_CONTENT_ELF` format. The core does no filesystem I/O.
See the [public header](include/gamecubicle/gamecubicle.h) and
[homebrew contract](docs/homebrew-profile.md) for ownership, startup and refusal semantics.

For a manual illustration using a caller-chosen temporary prefix:

```sh
cmake --install build --prefix /tmp/gamecubicle-example
cmake -S consumer -B build-consumer -DCMAKE_BUILD_TYPE=Release -DEXPECTED_PREFIX=/tmp/gamecubicle-example -DGameCubicle_DIR=/tmp/gamecubicle-example/lib/cmake/GameCubicle
cmake --build build-consumer
build-consumer/gamecubicle_consumer build/generated/original-dol.dol build/generated/original-homebrew.elf
build-consumer/gamecubicle_consumer --compiled fixtures/compiled/fixture.elf
build-consumer/gamecubicle_consumer --surface fixtures/surface/fixture.elf build/surface.pgm
build-consumer/gamecubicle_consumer --vi fixtures/vi/fixture.elf
build-consumer/gamecubicle_consumer --pad fixtures/si/fixture.elf nominal
build-consumer/gamecubicle_consumer --irq fixtures/irq/fixture.elf nominal
build-consumer/paired_replay fixtures/paired-guest/fixture.dol fixtures/paired-guest/replay.tsv
```

The demonstration reader caps legacy files at 512 bytes, compiled-mode files at
1024 bytes, the exact surface ELF route at 1080 bytes, the exact VI ELF route at
2128 bytes, the exact pad ELF route at 2556 bytes and the exact interrupt (`--irq`) ELF route at
3728 bytes; the core byte-span cap
is 32 MiB. Each route has its own reader and invocation.
No-argument consumer invocation retains the original synthetic mode. Canonical checks
perform the stronger independent source/input copying and relocation proof automatically.

## Export the admitted surface PGM

The `--surface` route accepts the exact 1080-byte
[surface ELF](fixtures/surface/fixture.elf), checks its named homebrew profile and
capabilities, and advances at most 4096 retired instructions. It stops at the
fixture's mailbox/idle marker after 1629 instructions, copies all 6144 bytes from
guest RAM through the installed public memory API, and checks every byte against
the independent [surface oracle](fixtures/surface/oracle.json) before opening a
host file. Retired instructions are work units, not GameCube cycles.

The consumer writes a fixed raw PGM with header `P5\n64 48\n255\n` and a 3072-byte
raster containing each stored Y0/Y1 pair directly. It does not perform calibrated
YUV conversion, display the image, or model VI/GX scanout. PGM sample semantics
are described by the [Netpbm specification](https://netpbm.sourceforge.net/doc/pgm.html);
this project's direct-Y visualization does not claim calibrated gray values.

The normal canonical check runs this route through the same two standalone
consumers before and after install-prefix relocation, compares the complete output
to an independent literal PGM oracle, and retains the verified artifact at
`build/installed-surface.pgm`. The package receipt binds its size and digest after
generation. The [profile](docs/homebrew-profile.md#installed-surface-output-contract)
and [qualification record](docs/qualification.md#installed-surface-qualification)
describe the output/error contract, provenance and limits.

## Evidence limits

The synthetic guest produces 15/15 after 28 retired instructions and a profile-defined
completion PC. The original DOL and ELF produce 21/21 and skip a decoy after 32 steps to
an idle loop; caller budgets then exhaust normally. Homebrew startup is a named flat
24 MiB cached-address environment with zero GPR/CR/LR state and validated file entry.
The compiled fixture establishes its own stack; the profile supplies no retail startup,
firmware, CRT runtime, aliases or MMU/cache behavior.

A third profile, `homebrew-vi-1`, is created only through `gc_create_homebrew_ex` and is
documented in [its own profile document](docs/homebrew-vi-profile.md). It adds a model
clock readable through the PowerPC time base (model ticks of retired work, never
hardware cycles), coherent cached and uncached aliases of the same RAM, one hardware
window and a polled video-interface register file whose line counters and interrupt
statuses follow closed-form NTSC arithmetic over model time. All of its timing, status,
alias and access-width rules are project-defined and hardware-unverified. It also latches
a field-end snapshot of the programmed external frame buffer and offers a raw frame API
(`gc_query_video`, `gc_read_video`): packed YUYV with no color conversion, each frame
one field, not tear-accurate, XFB scanout and not GX/EFB, with no calibrated color and no
hardware timing; the `--vi` route above reads all eight fields of the admitted guest
through the installed package and compares each byte with its own literal specification.
It has no interrupt delivery (delivery exists only on `homebrew-int-1`, below), SI, audio, GX or PAL. Its capability value is 7719;
the flat profile's 1543 and the synthetic profile's 7 are unchanged. The flat profile above
still has no aliases, and the synthetic and flat profiles refuse the time-base words and
have no frame API.

A fourth profile, `homebrew-si-1`, is also created only through `gc_create_homebrew_ex`; it is
documented in [its own profile document](docs/homebrew-si-profile.md). On top of
`homebrew-vi-1` it adds one serial-interface register file behind the hardware window with four
controller ports, manual standard-pad transfers, polls scheduled by the video-interface clock, and a
public host API: `gc_set_pad_port` stores one port's pad (buttons, sticks, analog triggers) and
`gc_read_pad_output` reads a port's rumble level, generation and change tick. Both need the input
capability and refuse bad arguments without changing the machine; there is no rumble queue or callback.
Its capability value is 7735 (7719 plus the input bit); the other three values are
unchanged. Every rule is spec-derived and hardware-unverified: passing tests show rule-following
and agreement with an independent register table, not hardware accuracy and not libogc or
retail compatibility. Physical controller calibration and mapping are host policy and no interrupt is
delivered on this profile. Running the guest needed three more instruction forms (a conditional return through the link
register, `rlwimi` and `stwux`), each with independent vectors and refusal neighbours. The profile has an admitted compiled guest (an original freestanding C program, 2,556 bytes) that
polls the four ports through raw registers, draws per input into the video frame buffer and drives rumble. The
installed package replays a literal pad tape through `--pad <file> <partition>` (nominal, fine, mixed or wrong
call partitions) and compares every latched pixel and rumble record with its own literals, in both the initial
and the relocated build. The limits and the project-defined choices are listed on
[the deviations page](docs/si-deviations.md); it is a rule check against this project's own rules, not a
controller, timing, rumble-motor or compatibility result.

A fifth profile, `homebrew-int-1`, is the only profile that delivers interrupts; the four profiles above stay
interrupt-free and refuse its forms. It is documented in [its own profile document](docs/homebrew-int-profile.md).
On top of `homebrew-si-1` it adds a processor status register with the `mtmsr` and `rfi` forms, the decrementer and
external exceptions, and a processor-interface cause and mask pair that passes the video-interface display
interrupts and the serial-interface status lines. Its capability value is 15927 (the interrupt bit 8192 added to
7735); the other four values are unchanged. `gc_read_interrupt_state` is a read-only 56-byte inspector: there is no
function that raises, drops or sets an interrupt line from the host. An original interrupt-service guest reproduces
the pad-and-video behavior of the guest above under interrupt delivery; the installed consumer replays it through
`--irq <file> <partition>` and compares its own counters against literals, so the counters it prints are that
consumer's own report. That guest never writes the serial-interface communication register, so it never raises a serial interrupt. Serial
line derivation and delivery are covered by the native line tests (`int_lines_api` and `int_api`); the unit controls
cover delivery of the external interrupt by level, mask and priority, and the planted mutants cover delivery, return
and priority rules but none touches the serial line derivation. Every rule is spec-derived and
hardware-unverified: passing tests show rule-following against an independent oracle, not hardware accuracy, and
no libogc or retail compatibility is claimed.

The `homebrew-audio-1` profile adds a project-defined AI sample counter, bounded DMA
capture, interrupt causes and a raw left-then-right PCM ring. Its exact rate and timing
rules are hardware-unverified; it has no DSP execution or playback. See the
[profile guide](docs/homebrew-audio-profile.md) and its
[installed qualification](docs/qualification.md#installed-audio-qualification).

The [homebrew-fpu-1 profile](docs/homebrew-fpu-profile.md) adds scalar floating point
in profile 8. The third-party float workloads and render exercise a bounded instruction
set checked against an independent integer model. Profile 8 excludes paired singles, GQR,
`fres` or `frsqrte`. The tests establish no libogc/SDK, hardware, retail or third-party
GameCube compatibility.

The [homebrew-paired-1 profile](docs/homebrew-paired-profile.md) adds profile 9,
with two inspectable lanes, restricted HID2 and GQR access, indexed quantized
transfers and paired addition. The original marker guest uses a four-sample
pad tape and the existing GX and VI route. Its five native YUYV frames and
packed positions are checked against independent expectations.

The 2048 play evidence is a scripted headless Linux x86-64 run in RetroArch: a grey 128-by-128
board driven by a fixed direction tape, compared frame by frame with a frozen oracle. It is not
physical play and makes no color, GX/EFB, audio or third-party compatibility claim. The Steam Deck
runtime miss recorded under QUAL-02 remains a limitation, not a pass.

Instruction work is not hardware cycles. This exact Zig fixture does not qualify general
C/EABI/CRT/libogc, devkitPPC/GCC, arbitrary compiler output, Gekko-specific hardware edges,
firmware/disc boot, GX, retail audio/controllers, persistence or game compatibility. Hosted
Linux CI is observed; hardware is not. Read the
[synthetic profile](docs/synthetic-profile.md), [current qualification](docs/qualification.md)
and [LibFuturo assessment](docs/libfuturo-fit.md). Broader CPU coverage, sound in the game,
more software and distinct boot/media routes remain future work. Release 0.6.0 carries the
DOL-free core-only package, built from the exact tagged commit, and the committed Anarch image
with its notice. The image was built beforehand with the pinned producer; the release checks it
against its recorded digest and plays it on the packaged core. No third-party adoption is
claimed.

## License

Apache License 2.0; see `LICENSE`. GameCubicle is an independent project and is not affiliated with
or endorsed by Nintendo. No firmware, game or SDK content is included or required.
