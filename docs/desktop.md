# Local macOS desktop player

The optional GameCubicle player runs one project-authored paddle-game DOL
through the `homebrew-gx-audio-1` direct-entry profile on macOS arm64. It
uses the installed public C package and SDL 3.4.22 under the zlib license.
The game is supplied by explicit local path. The build does not download
or bundle a DOL. [Fixture admission](../fixtures/game-desktop/admission.json) ·
[SDL release](https://github.com/libsdl-org/SDL/releases/tag/release-3.4.22) ·
[SDL license](https://github.com/libsdl-org/SDL/blob/release-3.4.22/LICENSE.txt)

## Build and run

From the project root, set `ZIG_ARCHIVE_DIR` to a directory containing the
pinned Zig 0.17.1 macOS arm64 archive and its detached signature. Set
`SDL3_DIR` to the directory containing the installed SDL 3.4.22 CMake
config. The producer authenticates the archive, uses fresh build
directories and requires both outputs to match the recorded admission.

```sh
mkdir -p .local/desktop
python3 tools/build_game_desktop.py "$ZIG_ARCHIVE_DIR" .local/desktop/fixture.dol

cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --target gamecubicle
cmake --install build --prefix "$PWD/build/desktop-prefix"

cmake -S desktop -B build/desktop-player -DCMAKE_BUILD_TYPE=Release \
  -DGameCubicle_DIR="$PWD/build/desktop-prefix/lib/cmake/GameCubicle" \
  -DSDL3_DIR="$SDL3_DIR"
cmake --build build/desktop-player
build/desktop-player/gamecubicle-desktop .local/desktop/fixture.dol
```

| Control | Action |
|---|---|
| Space | Start a round or restart after a miss |
| Left and Right | Move the paddle through intermediate positions |
| Escape or close window | Quit |

The player clears held input on focus loss. It displays the latest 32 × 12
guest VI field at a centered integer scale. The return cue is generated in
the guest and forwarded from the public PCM cursor. The host uses a bounded
event-loop work credit and playback queue.

## Background verification

Use the installed normal core build and the same admitted DOL and SDL CMake
config. The command builds the player twice and runs SDL's dummy drivers.
The second run configures a fresh package consumer after the original prefix
has been moved. Named checks cover gameplay, renderer pixels, audio delivery,
queue reset, bounded work and refusal.

```sh
python3 tools/check_desktop_player.py .local/desktop/fixture.dol \
  --core-build build --sdl-dir "$SDL3_DIR"
```

Native normal and actual ASan/UBSan regression commands remain documented
at the project root. The optional SDL player test is local to macOS arm64.
[Build and check](../README.md#build-and-check)


## Local measurements

The macOS arm64 qualification run passed both native lanes and the separate
SDL installed/relocated check. The durations are observations from this
checkout and include their respective harness work.

| Check | Wall time |
|---|---:|
| Canonical normal | 157.02 s |
| Canonical ASan/UBSan | 187.75 s |
| Incremental SDL app build and controls | 6.98 s |

The player caps each iteration at 131,072 retired guest instructions.
The background session exercised 102 fields, forwarded all 4,800 cue frames,
and observed a peak SDL queue of 3,232 bytes against a 32,768-byte limit.
The native runs preserve the historical cold-cost misses and the closed
audio timing study. No new timing ratio was inferred.

## Qualification limits

The automated checks cover this exact DOL, model, package and SDL version.
Real display and speaker perception are a separate desktop play check.
The selected model provides bounded 2D GX, XFB/VI, SI and PCM behavior for
the project guest. Retail boot, third-party software, physical GameCube
timing, general GX, DSP execution, broad desktop portability, RetroArch
and Steam Deck compatibility remain outside this result. The generated
DOL's recorded rights cover local use and storage.
