# GameCubicle core preview

This bundle holds the GameCubicle libretro core and its ES-DE and
RetroArch setup files. It holds no DOL and no game. The admitted DOLs for
Paddle, Route, 2048, Vector Relay and Anarch are supplied separately, and the core accepts only
those exact files. The Linux x86-64 core requires glibc 2.34 or later.

Anarch's DOL, `anarch.dol`, is a separate download on the
[release page](https://github.com/szTheory/gamecubicle/releases), with its
notice `ANARCH-NOTICE.txt`. The release publishes no other DOL.

## Install

1. With the release's ZIP, `anarch.dol`, `ANARCH-NOTICE.txt` and `SHA256SUMS`
   in one folder, run `sha256sum -c SHA256SUMS` before extracting the ZIP.
2. Extract it, open a terminal in the extracted folder and check the files
   before installing:

   ```sh
   sha256sum -c SHA256SUMS && sh install-on-deck.sh
   ```

   For different ES-DE data and ROM directories, pass the two paths:

   ```sh
   sh install-on-deck.sh "/path/to/ES-DE" "/path/to/ROMs"
   ```

3. Copy the exact Paddle, Route, 2048, Vector Relay or Anarch DOL into the `gamecubicle`
   folder under your ROM directory.
4. Restart ES-DE and open **GameCubicle**. If you already had a custom
   `es_systems.xml`, add the supplied GameCubicle `<system>` entry inside its
   `<systemList>` and restart. The installer preserves existing custom entries.
   [ES-DE custom systems](https://docs.es-de.org/userguide/#game-system-customizations)

The installer writes under your home directory and needs no sudo. To run a
DOL with RetroArch directly:

```sh
~/.local/share/gamecubicle/launch-retroarch.sh "/path/to/anarch.dol"
```

If both RetroArch distributions are present, the launcher selects the Flatpak.
It grants read-only access to the two needed directories for that launch.
[RetroArch documentation](https://docs.libretro.com/guides/install-linux/)

## Anarch

The model runs one third-party portable game, Anarch by Miloslav Ciz (CC0
1.0), through a project platform layer. This says nothing about other games or
retail software.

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

In menus, D-pad up and down move the selection, left and right on "play" choose
the level, and A confirms. B does nothing in a menu. It leaves the map view
and, like A, moves past the story screens and restarts a level after a death.

- Picture: a 320x240 frame in which the game draws 160x120, doubled, at ray
  subsample 2. It runs at 30 frames per second of guest time, and a frame that
  overruns is shown late.
- Sound: there is no sound.
- Saves: the game stores nothing, so it has no saves of its own and every level
  is open. RetroArch save states are a separate function of the core; see
  [Manual states](#manual-states).
- After a finished level the screen shows "save? L no yes R". Right does
  nothing there, and neither does R; press L or D-pad left.
- Speed on a Steam Deck is unmeasured.
- The RetroArch test of Anarch drives it with A only. The other buttons and the
  stick are proven through the libretro input callbacks. No physical controller
  was tried.

## Other titles and limits

Vector Relay uses the D-pad to collect three targets in order. Avoid the
moving gray block. Release and press **A** or **Start** after a win or loss
to restart. Its silent 32×12 game uses the paired-single profile.

Paddle uses **Start** or **A** to start and **D-pad Left/Right** to move. Route
and 2048 use all four **D-pad** directions; Route returns to its starting tile
with **Start** or **A**. The 2048 play evidence is a scripted headless Linux
run with a grey 128x128 board and a fixed direction tape; it is not physical
play and claims no color or GX rendering, audio output or third-party
compatibility. The physical Steam Deck, the real Flatpak runtime and the
interactive ES-DE menu are unobserved.
Retail discs, firmware and other homebrew are outside the preview.

## Manual states

GameCubicle 0.6.0 supports RetroArch manual slots for the exact Vector Relay,
2048 and Anarch DOLs. With the game running, select a slot in Quick Menu and
choose Save State. To resume, load the same DOL with this version of the core
and choose Load State in that slot. Vector Relay and 2048 slots made with 0.5.x
use the same state format; loading one in 0.6.0 was not run. On the tested
Linux RetroArch 1.14.0 setup, F2 saves and F4 loads. Keep the core information
file installed so RetroArch enables the controls.

Paddle and Route have no slot support. Keep automatic saves, rewind and
runahead disabled. Each state includes guest RAM and may contain executable
code and private data; an Anarch slot is about 26 MB. Keep files private and
delete unwanted slots and backups from the configured state directory.

The included LICENSE contains the Apache-2.0 text. The two third-party notices,
`LIBRETRO-NOTICE.txt` and `OPENSSL-NOTICE.txt`, are alongside it.
