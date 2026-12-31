# Anarch on the GameCubicle developer kit

Anarch is a first-person shooter by Miloslav Ciz (drummyfish), released under CC0 1.0. The files in
`third_party/anarch/` are unchanged from upstream commit `6f90562161200682459e772f1dacb747f23c5f95`; their digests and
the license are in [PROVENANCE.md](../../third_party/anarch/PROVENANCE.md). `anarch.c` in this directory is the
project's one platform file. The built game is `fixtures/anarch/anarch.dol`, loaded directly as a DOL; no console
firmware is used.

## Play it

The 0.6.0 release on the [release page](https://github.com/szTheory/gamecubicle/releases) carries `anarch.dol`, its
notice `ANARCH-NOTICE.txt`, the core ZIP and `SHA256SUMS`. Check them with `sha256sum -c SHA256SUMS`, install the core
from the ZIP and put `anarch.dol` in the `gamecubicle` ROM folder, as the
[core README](../../libretro/deck-core/README.md) says. In RetroArch the controls are these; Select is the pad's Z, which
shows the map.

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

After a finished level the screen shows "save? L no yes R". Right does nothing there, and neither does R; press L or
D-pad left. The RetroArch test of the game drives it with A only. The other buttons and the stick are proven through
the libretro input callbacks, and no physical controller was tried. Speed on a Steam Deck is unmeasured.

## Picture and limits

- The game draws 160x120, doubled into a 320x240 picture, with ray subsample 2, at 30 frames per second of guest time.
  This is a change from the planned 320x240 game picture.
- The reason is that heavy frames at 320x240 do not fit the two video fields a frame has, which are 5,405,400 retired
  instructions. On a prototype tape that played level 0 to its exit (2,393 frames, not part of this repository), ray
  subsample 2 had 202 frames over, with a maximum of 9.86M instructions, and subsample 3 had 80 frames over, with a
  maximum of 9.00M.
- A frame whose work overruns is shown late, as slow motion. The game never takes extra steps.
- There is no sound. The game stores nothing, so there are no saves and every level is open in the menu.

## Controls on the guest pad

| Pad | While playing | Menus and screens |
|---|---|---|
| D-pad up, down | move forward, back | move the selection |
| D-pad left, right | turn | choose the level on "play" |
| Main stick | as the D-pad | as the D-pad |
| A | attack | confirm, move past story screens, restart after a death |
| B | jump | leave the map, move past story screens, restart after a death |
| L, R (to the click) | strafe left, right | |
| Z | show the map while held | |
| X, Y | previous, next weapon | |
| Start | open the menu | |

An axis of the main stick counts once it is more than 40 counts from the centre; X above the centre is right and Y
above it is up. Which values a physical pad sends is hardware-unverified.

On the screen after a finished level, **right and R do not advance**; use left or L. Upstream saves on right, and the
next level would then say "saved" although nothing is stored.

## What was measured

All of this is model time against this emulator core, not a measurement of hardware.

`fixtures/anarch/tape.txt` holds 4,350 frames: the menu, level 0 from its start to its exit, level 1 to a death and
the restart, weapon switches, every mapped button and the main stick, and one short segment on each of the ten levels
with movement and firing (1,346 frames together). On these measured tapes and level segments:

- every video field matched the frame that a host build of the same source drew;
- every frame was on the screen for exactly two fields;
- the longest frame took 741,659 time-base ticks of the 1,351,350 available, about 55 percent.

This says nothing about frames and situations the tapes do not reach.

The host build compiles the same platform file as the guest. Equal frames are therefore evidence about the emulator
against a native processor, not about whether the game or the control mapping is correct.

`fixtures/anarch/anarch-slow.dol` is a test image with one deliberately long frame, used to show that both timing
checks can fail: the fields a frame stays on the screen, and the work time the guest publishes. It belongs in no
release.

## Rebuild and check

```sh
python3 -I tools/anarch_reference.py --check        # offline: digests, images, tape, table, milestones
python3 -I tools/anarch_reference.py --self-test    # offline: planted faults are reported
python3 -I tools/anarch_reference.py --check-table  # needs a C compiler: rebuild the expected frames, try the controls
python3 -I tools/anarch_reference.py --verify       # needs the pinned producer (macOS): rebuild both images
```

`--table` writes the expected frames from the host build. After a change to a recorded file, `--record` rebuilds both
images and `fixtures/anarch/record.json`.

The replay of the committed image against the expected frames:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --target anarch_api
build/anarch_api fixtures/anarch/anarch.dol fixtures/anarch/anarch-slow.dol \
    fixtures/anarch/tape.txt fixtures/anarch/expected.tsv
```

Adding `--wrong-frame`, `--wrong-tape` or `--wrong-cadence` plants one difference; the program exits 42 when it finds
exactly that one.
