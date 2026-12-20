# Changelog

All notable changes to GameCubicle are recorded here. The product version is in
`VERSION`; GSD milestone labels are planning checkpoints and do not name releases.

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
