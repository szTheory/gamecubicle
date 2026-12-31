# Changelog

All notable changes to GameCubicle are recorded here. The product version is in
`VERSION`; GSD milestone labels are planning checkpoints and do not name releases.

## [0.6.0] - 2026-12-31

The GameCubicle model runs one third-party portable game, Anarch, through a project platform layer.
This says nothing about other games or retail software.

To play it, download the core ZIP, `anarch.dol` and `ANARCH-NOTICE.txt`, check them with `SHA256SUMS`
and put `anarch.dol` in the `gamecubicle` folder of your ROM directory. The core is for Linux x86-64
with glibc 2.34 or later. Controls and limits are in the
[README](https://github.com/szTheory/gamecubicle/blob/v0.6.0/README.md#anarch).

### Added

- Anarch by Miloslav Ciz (CC0 1.0), built from the unmodified upstream source and the project's
  platform code. The core admits that one image by its exact bytes.
- `anarch.dol` and `ANARCH-NOTICE.txt` as release assets, beside the core ZIP and `SHA256SUMS`. The
  [release inventory](https://github.com/szTheory/gamecubicle/blob/v0.6.0/docs/release-rights-v0.6.0.md)
  records the image and its notices.
- A video, pad and time layer in the
  [developer kit](https://github.com/szTheory/gamecubicle/blob/v0.6.0/docs/devkit.md#video-pad-and-time).
- Core save states for Anarch, as RetroArch manual slots. A slot contains guest RAM, so keep it private.
- One command that measures the core's time per field:
  [field timing](https://github.com/szTheory/gamecubicle/blob/v0.6.0/docs/field-timing.md).

### Fixed

- Selecting "RetroPad w/ Analog" as the device type disabled input. The released 0.5.1 source has the
  same condition; it was not run there.

### Changed

- The CI mutant campaigns run in a job of their own.
- The native library under `src/`, its public headers and the state format are unchanged from 0.5.1.
  Loading an older slot in 0.6.0 was not run.

### Limits

- Anarch's frame is 320x240 with the game drawn 160x120 and doubled, ray subsample 2, at 30 frames
  per second of guest time. A frame whose work overruns is shown late.
- There is no sound.
- The game stores nothing: there are no saves of its own, and every level is open in the menu.
- Steam Deck speed is unmeasured.
- Two hosted x86-64 CPUs took longer than the 16.683 ms a video field lasts: an AMD EPYC 9V74
  (p95 18.676 ms) and an AMD EPYC 7763 (p95 23.134 ms, with all 5562 timed fields over). The p95 was
  within it on an AMD EPYC 9V45 and an Intel Xeon 6975P-C. These times leave out the libretro colour
  conversion and the display.
- The RetroArch test of Anarch drives it with A only. The other buttons and the stick are proven
  through the libretro input callbacks. No physical controller was tried.
- Hardware behavior is unverified.
- After a finished level the screen still shows "save? L no yes R" although Right does nothing; press
  left or L.

## [0.5.1] - 2026-12-28

### Changed

- Saving and loading a manual state is faster. The state checksum now uses
  portable slicing-by-eight CRC32. Median native save and load times with an
  active game fell by about 77% in local measurements on macOS arm64.
- The state format is unchanged. Slots made with 0.5.0 load in 0.5.1.

### Limits

- Rewind stays disabled. It exceeded the frame budget in a translated Linux
  x86-64 test, which says nothing about Steam Deck hardware.
- Physical Steam Deck play, Flatpak access and ES-DE discovery remain
  unverified. Games are supplied separately from the core-only ZIP.

## [0.5.0] - 2026-12-24

### Added

- Manual save states for Vector Relay and 2048, through the native API and
  RetroArch slots. See the [state format](docs/save-state.md).

### Limits

- Paddle and Route do not support states. Keep automatic saves, rewind and
  runahead disabled. A slot contains guest RAM, so keep it private.
- Physical Steam Deck play and Flatpak access remain unverified.

## [0.4.0] - 2026-12-24

### Added

- [Vector Relay](docs/vector-relay.md) uses paired-single movement, three
  ordered pickups and a moving hazard. The silent 32×12 game accepts the
  D-pad and restarts on a fresh A or Start press after a round.
- The Linux x86-64 adapter admits the exact Vector Relay DOL. It reports
  static geometry through the libretro AV query. The callback tests cover
  all four games, including rejected loads, reset and reload.
- The source includes the original game and timing probe, independent
  input and frame expectations, and offline instruction admission.
  The [release inventory](docs/release-rights-v0.4.0.md) describes the
  contents and notices. Supply the game separately from the core-only ZIP.

### Limits

- The software model remains hardware-unverified. Headless testing leaves
  physical Deck play, Flatpak access and ES-DE discovery open. The prior
  Deck runtime and cost limitations remain.

## [0.3.0] - 2026-12-24

### Added

- Profile 9 `homebrew-paired-1` adds a separate paired register inspector,
  restricted HID2 and GQR access, indexed quantized transfers and `ps_add`.
  The scalar inspector and default runner stay compatible.
- The original marker guest uses a four-sample pad tape. The public and
  installed consumer checks compare five packed positions and native YUYV
  frames, including a stopped marker. The suite detects wrong input, a
  swapped lane and a changed frame.

### Limits

- The paired model is hardware-unverified. It covers only indexed transfers
  and non-recording addition. It does not qualify SDK startup, physical
  hardware, retail software or broader paired arithmetic.
- The historical Deck runtime miss and unmeasured relative cost remain open.
  The audio timing sitting remains closed and incomplete.

### Artifact inventory and notices

- The Linux x86-64 core-only ZIP contains the libretro core, launcher,
  installer, license and notices including OpenSSL. The release includes
  SHA256SUMS and source tag v0.3.0.
- The Apache-2.0 source includes the original marker DOL and its independent
  expectations. The ZIP excludes games, workloads and fixture data. The
  earlier Handmade Math (CC0-1.0) and skeeto/mandel-simd (Unlicense) evidence
  and notices remain part of the source inventory.

## [0.2.0] - 2026-12-24

### Added

- Profile 8 `homebrew-fpu-1` adds scalar single- and double-precision operations,
  FPSCR state, a register inspector and a hard-float SysV devkit.
- The Handmade Math vector and arithmetic subset and scalar skeeto/mandel-simd
  run through the machine. A profile 8 replay draws the frozen 8x8 image through
  GX and compares the native 32x12 YUYV capture with an independent frame.
- The normal and ASan/UBSan gates cover `fpu_api`, profile 8 sweep and fuzz,
  the render and its negative controls.

### Limits

- The scalar model is spec-derived and hardware-unverified. Gekko double behavior
  includes inference. The 25-bit `fmul(s)` operand rounding quirk and exact
  `fres` and `frsqrte` tables remain outside the model. Paired singles, GQR,
  float printf and trigonometric libm remain unsupported.
- No libogc/SDK, hardware, retail or third-party GameCube compatibility claim.
- The Steam Deck normal runtime missed its bound. QUAL-02 remains open,
  relative cost is unmeasured and no further Deck sitting is authorized.
  Historical cost misses remain open. The capped audio timing sitting remains
  closed and incomplete.

### Artifact inventory and notices

- `gamecubicle-core-preview-linux-x86_64.zip` contains the libretro core,
  installer, launcher, license and notices. The release also includes
  `SHA256SUMS`, these notes and source tag `v0.2.0`.
- GameCubicle uses Apache-2.0. The package includes the OpenSSL notice.
  Handmade Math (CC0-1.0, `661fef0`) and skeeto/mandel-simd (Unlicense,
  `1e9cf34`) supply workload evidence. The source includes the generated
  scalar image and its derived frame. Upstream workload sources, built
  workload guests and the producer archive stay local. The ZIP ships no games.

## [0.1.0] - 2026-12-20

First public preview, closing milestone v1.5 "Run third-party integer C".

### Added

- A portable C17 deterministic GameCube machine with a native API, built and
  verified on Linux x86-64 and macOS arm64.
- Additive homebrew profiles: flat memory, synthetic, VI scanout, SI standard-pad
  input and rumble, interrupt/exception delivery, AI PCM output without DSP
  execution, a bounded 2D GX/EFB/XFB/VI subset, and profile 7 `homebrew-cpu-1`
  with the user-level integer, compare, branch and load/store forms.
- A developer kit for freestanding integer C: start file, linker script, shims,
  DOL converter and runner, with three upstream C workloads as known-answer
  programs.
- 2048 through the libretro adapter at 128x128, driven by a scripted headless
  RetroArch run and compared with a frozen independent oracle at every settled
  frame.
- The core-only Linux x86-64 libretro package: a DOL-free, reproducible ZIP with
  the core, installer, launcher and notices.

### Verified

- The canonical normal and ASan/UBSan lanes run the full CTest inventory,
  including the 2048 observer controls and oracle.
- Hosted CI runs the native gate, the sanitizer lane and the adapter compile.

### Known limits

- QUAL-02 remains open as a recorded limitation: the Steam Deck missed the
  pre-registered 20 s normal bound (`cpu_api` 22.919 s, `cpu_sweep_api`
  20.148 s) while the sanitizer and oracle passed, and relative interpreter cost
  is unmeasured. The bounds and stop rule are unchanged and no further Deck
  sitting is authorized.
- 2048 play is scripted headless Linux evidence: grey 128x128, no color or GX
  rendering, no audio, and no physical-controller or hardware claim.
- No third-party GameCube compatibility, firmware/disc boot, retail software,
  saves or save states are claimed.
- The preview ships no game DOL. Paddle, Route and 2048 fixtures stay local and
  are not redistributed.

[0.1.0]: https://github.com/szTheory/gamecubicle/releases/tag/v0.1.0
