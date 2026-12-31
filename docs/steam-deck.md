# Steam Deck libretro preview

The optional Linux x86-64 adapter consumes the installed GameCubicle C
archive. RetroArch supplies the frontend, and ES-DE can launch the separate
GameCubicle system through the included wrapper. The current adapter accepts
five exact DOLs. Paddle uses `homebrew-gx-audio-1`, Route uses
`homebrew-si-1` with four directions and no guest audio, and 2048 uses
`homebrew-cpu-1` with four directions and a grey board. [Vector Relay](vector-relay.md) uses the silent paired profile,
and [Anarch](../games/anarch/README.md) uses `homebrew-cpu-1` with a 320x240 colour picture and no sound. The Linux binary
requires glibc 2.34 or later. The physical device and Flatpak runtime remain
field tests. [Deck setup](../libretro/deck/README.md) ·
[profile-7 document](homebrew-cpu-profile.md)

## Speed

Anarch speed on a Steam Deck is unmeasured. The
[Anarch command](field-timing.md#anarch-on-a-steam-deck) measures the core's
time per field on the device.

## Manual slots

Version 0.6.0 supports manual states for Vector Relay, 2048 and Anarch only.
Use the same exact game for loading. Vector Relay and 2048 slots made with
0.5.x use the same state format; loading one in 0.6.0 was not run. An Anarch
slot is about 26 MB. Follow the
[slot instructions](../libretro/deck-core/README.md#manual-states) and keep
states private because they contain guest RAM. For a headless check with
RetroArch 1.14.0, put the matching metadata beside the installed core and
run the following from the checkout. The test uses disposable settings and
slot files, checks the resumed pictures and requires a corrupt slot to fail.

```sh
xvfb-run -a python3 tools/slot_check.py /path/to/gamecubicle_libretro.so \
  /path/to/local-2048.dol fixtures/vector-relay/game.dol
```

## Build and verify the private candidate

Run the commands in a clean Linux x86-64 environment from the checkout.
Debian Bookworm amd64 with GCC 12, CMake 3.24 or later, Python 3, OpenSSL 3
development files, RetroArch, Xvfb and xauth is the validated setup.
Supply the exact local Paddle DOL as an explicit input.

```sh
mkdir -p build/libretro-api
curl -fL https://raw.githubusercontent.com/libretro/RetroArch/69a4f0ea1e8aaf442ae4858f2e7f2b31a1776576/libretro-common/include/libretro.h   -o build/libretro-api/libretro.h
python3 tools/deck_candidate.py   --libretro-header build/libretro-api/libretro.h   --dol /path/to/local/fixture.dol   --openssl-notice /usr/share/doc/libssl-dev/copyright   --output build/deck-candidate
```

The output directory must be new. The command builds the PIC core,
installs it to a fresh prefix and builds the adapter using that installed
package. It records the reviewed header, build inputs, ABI and exact
binary identity. It creates a private archive and checks the extracted
core with the callback replay. It tests installer and launcher behavior
in an isolated home, and runs the installed launcher with RetroArch under
Xvfb. The receipt records the archive digest and guest screen evidence.
The same directory contains the private ZIP and the test records.

The archive verifier checks structure and internal checksums by default.
For trusted extraction, supply the original build directory using `--build`
and a new destination with `--extract-to`. The build checks the actual
OpenSSL archive and notice against Debian package ownership.

## Reproduce the core-only candidate

The core-only ZIP holds the core, its setup files and notices, and no DOL.
It is built from a frozen source export and published as a GitHub Release asset from the
exact tested commit.
`tools/deck_core_observe.py` checks its installation and both games, as below.

From a clean checkout, fetch the pinned header as above and write the export
into a new directory. Keep the printed `inventory_sha256`: the verifier, the
build and the packager take it from you and refuse a missing, extra or changed
file.

Code inside an export cannot attest that export. The checks in the export's own
`deck_build.py` and `deck_package.py` only catch accidental drift, because an
altered export can replace them or plant a module beside them. Verify with the
checkout's tools before running anything from the export. `deck_rehearse.sh`
does this first, using the `deck_export.py` beside it, so run it from a copy of
the checkout's tools and never from the export. To check an export by hand:

```sh
python3 -E -s -B tools/deck_export.py --verify /path/to/export \
  --export-sha256 "$DIGEST"
```

This still trusts the checkout, the digest recorded from it, the build
environment and its toolchain, and that nothing changes the export between the
check and the build. A digest read from the export itself proves nothing.

Core-only `deck_package.py --verify` needs `--build` and `--export-sha256`. It
refuses a build record from another export, and it compares the setup files with
the export it runs from, so run it from an export that passed the check above.
Its layout check requires the exact bytes the packager writes. A Python whose
zlib compresses differently is refused.

```sh
commit=$(git rev-parse HEAD)
python3 -B tools/deck_export.py --output build/core-export
```

Create the build container, install the packages and disconnect its network
before building. `retroarch`, `xvfb` and `xauth` are for the observer.

```sh
docker run -d --platform linux/amd64 --name gamecubicle-core-preview \
  --label com.gamecubicle.project=gamecubicle \
  --label com.gamecubicle.task=core-preview \
  debian@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e \
  sleep infinity
docker exec gamecubicle-core-preview sh -c 'apt-get update && apt-get install -y \
  --no-install-recommends build-essential cmake libssl-dev python3 \
  retroarch xvfb xauth xdotool'
docker network disconnect bridge gamecubicle-core-preview
docker exec gamecubicle-core-preview mkdir -p /work/trusted/tools /work/a \
  "/work/second run/nested"
docker cp build/core-export gamecubicle-core-preview:/work/a/export
docker cp build/core-export "gamecubicle-core-preview:/work/second run/nested/export"
docker cp build/libretro-api/libretro.h gamecubicle-core-preview:/work/libretro.h
for tool in deck_rehearse.sh deck_export.py deck_build.py bounded_process.py game_inputs.py; do
  docker cp "tools/$tool" "gamecubicle-core-preview:/work/trusted/tools/$tool"
done
```

Run the rehearsal twice in distinct directories, with `DIGEST` set to the
printed inventory digest, and compare the results. Each run checks the export
with the trusted tools, then builds, packages, verifies and extracts, and ends
with `deck_rehearse_pass`.

```sh
docker exec gamecubicle-core-preview sh /work/trusted/tools/deck_rehearse.sh \
  /work/a/export "$DIGEST" /work/libretro.h /work/a/out
docker exec gamecubicle-core-preview sh /work/trusted/tools/deck_rehearse.sh \
  "/work/second run/nested/export" "$DIGEST" /work/libretro.h "/work/second run/out"
docker exec gamecubicle-core-preview sh -c '
  cmp /work/a/out/build/build.json "/work/second run/out/build/build.json" &&
  cmp /work/a/out/build/gamecubicle_libretro.so "/work/second run/out/build/gamecubicle_libretro.so" &&
  cmp /work/a/out/gamecubicle-core-preview-linux-x86_64.zip "/work/second run/out/gamecubicle-core-preview-linux-x86_64.zip"'
```

Then observe the ZIP the first run built. Copy a `git archive` of the commit
saved at export time into the container, because the observer is not part of
the export, and supply the three legacy local DOLs by path. `build/core-preview`
must not already exist, or `docker cp` puts the results one level deeper.
`xdotool` is installed with the packages above, before the network is
disconnected, so the scripted 2048 run needs no network after provisioning.

```sh
docker exec gamecubicle-core-preview mkdir /work/tree /work/dols
git archive "$commit" | docker exec -i gamecubicle-core-preview tar -xf - -C /work/tree
docker cp /path/to/paddle.dol gamecubicle-core-preview:/work/dols/paddle.dol
docker cp /path/to/route.dol gamecubicle-core-preview:/work/dols/route.dol
docker cp /path/to/2048.dol gamecubicle-core-preview:/work/dols/2048.dol
docker exec gamecubicle-core-preview python3 -B /work/tree/tools/deck_core_observe.py \
  --export /work/a/export --export-sha256 "$DIGEST" --build /work/a/out/build \
  --zip /work/a/out/gamecubicle-core-preview-linux-x86_64.zip \
  --paddle-dol /work/dols/paddle.dol --route-dol /work/dols/route.dol \
  --game-2048-dol /work/dols/2048.dol \
  --commit "$commit" --output /work/a/observed
docker cp gamecubicle-core-preview:/work/a/observed build/core-preview
docker rm -f gamecubicle-core-preview
```

The observer replays the three games on the extracted core and refuses a changed
Route or 2048 DOL, runs the installer in an isolated home, checks the launcher's
RetroArch arguments, and starts each game with headless RetroArch. It reports
`per-title geometry`: Paddle and Route render 32x12 and 2048 renders 128x128.
The Paddle and Route checks are passive first screens; the 2048 check is a
scripted run under Xvfb that sends the fixed direction tape with `xdotool` and
a loopback network command interface, then compares each settled screenshot to
the frozen oracle. Every captured frame must equal its expected screen at every
pixel. `build/core-preview` then holds the ZIP with `candidate.json` beside it,
which records the ZIP and picture digests, the scripted case names, the geometry
and the per-checkpoint timings. The logs and pictures are saved beside it. The
observer refuses a tree whose exported files differ from the export. It cannot
prove the commit: the receipt records it as `caller_commit`, with digests of the
observer and its oracle sources to compare with that commit.
`python3 -B tools/deck_core_observe.py --check-oracle` checks the comparison
itself on any host.

These checks cover headless Linux only. The screenshot is the frame RetroArch
received from the core, not what a display showed. The Paddle and Route runs
show load and the first screen only, with no input or progression; that passive
statement does not apply to the scripted 2048 run. The 2048 board is grey, not
color, and there is no GX or EFB rendering and no audio output. The physical
Deck, the real Flatpak runtime and the interactive ES-DE menu are unobserved.

## QUAL-02 Deck runtime limitation

The recorded Deck qualification is a limitation, not a pass. On the
`steam-deck-zen2-4c8t-linux-x86_64` host class, the final clang sitting with the
performance profile and quiet readings missed the normal 20 s median at
`cpu_api 22.919 s` and `cpu_sweep_api 20.148 s`, while `cpu_fuzz_api 19.559 s`
passes. The sanitizer lane passed at `cpu_api 30.564 s` against 80 s and the
oracle at `oracle 0.696 s` against 20 s. The compiler changed the normal lane by
less than one percent, so the miss is the Deck's sustained throughput, not code
generation.

`relative cost is unmeasured` because no valid cost sitting exists: the macOS
sitting was refused as noisy and the Deck cost was not run, and the cost
ratios are host-relative. The statement `the pre-registered bounds and stop rule are unchanged` holds; no bound, baseline or verdict file was edited. The rule `no further Deck sitting is authorized` holds. QUAL-02 stays open as a limitation. If relative cost
becomes necessary for a specific decision, the document explains what it would
settle and proposes the quiet Mac run first. No Deck measurement was taken for
this phase.

## Run the local Route puzzle

Reproduce the admitted DOL on the host with the authenticated Zig archive
and signature in an explicit producer directory. Choose a new output path.
The producer checks both isolated builds against the recorded admission.

```sh
python3 -I tools/build_game_route.py /path/to/producer /path/to/route.dol \
  --expect-receipt fixtures/game-route/producer.json
```

On Linux x86-64, use a current adapter built with the pinned header. The
packaged Paddle installer still installs Paddle. Route can be loaded
directly with the new core and the separate DOL.

```sh
python3 tools/deck_build.py --libretro-header build/libretro-api/libretro.h \
  --output build/linux-core
build/linux-core/libretro_smoke /path/to/paddle.dol /path/to/route.dol
retroarch -L build/linux-core/gamecubicle_libretro.so /path/to/route.dol
```

Use the D-pad to move and Start or A to return to the starting tile.
Route draws its board in guest memory. The callback check covers the
controls and the frontend launch check covers the guest-produced image.
[Route producer receipt](../fixtures/game-route/producer.json) ·
[local-use rights](../fixtures/game-route/rights.json)

For build-only or archive checks:

```sh
python3 tools/deck_build.py --libretro-header build/libretro-api/libretro.h --output build/linux-core
python3 tools/deck_build.py --inspect build/linux-core/gamecubicle_libretro.so
python3 tools/deck_package.py --verify build/deck-candidate/gamecubicle-steam-deck-preview-linux-x86_64.zip
```

The adapter links the installed GameCubicle archive and the static
OpenSSL digest implementation. The binary requires glibc 2.34 or later,
and its exported symbols are the libretro entry points. Physical Deck
timing and control, audible output, the real Flatpak runtime and the
interactive ES-DE menu remain field checks. The ZIP contains the exact
local-use DOL. Keep the archive private.
[Pinned libretro.h](https://github.com/libretro/RetroArch/blob/69a4f0ea1e8aaf442ae4858f2e7f2b31a1776576/libretro-common/include/libretro.h) · [DOL admission](../fixtures/game-desktop/admission.json)
