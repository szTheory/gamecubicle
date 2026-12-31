# GameCubicle core preview

This local bundle holds the GameCubicle libretro core and its ES-DE and
RetroArch setup files. It holds no DOL and no game. The admitted DOLs for
Paddle, Route, 2048, Vector Relay and Anarch are supplied separately, and the core accepts only
those exact files. The Linux x86-64 core requires glibc 2.34 or later.

## Install

1. Before copying or extracting the ZIP, verify it with the accompanying
   `SHA256SUMS` using `sha256sum -c SHA256SUMS`. For a local rehearsal,
   compare its SHA-256 with `archive.sha256` in the candidate receipt.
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
~/.local/share/gamecubicle/launch-retroarch.sh "/path/to/demo.dol"
```

If both RetroArch distributions are present, the launcher selects the Flatpak.
It grants read-only access to the two needed directories for that launch.
[RetroArch documentation](https://docs.libretro.com/guides/install-linux/)

## Controls and limits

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
Retail discs, firmware and other homebrew are outside the preview. Keep this
bundle local.

## Manual states

GameCubicle 0.5.1 supports RetroArch manual slots for the exact Vector Relay
and 2048 DOLs. With the game running, select a slot in Quick Menu and choose
Save State. To resume, load the same DOL with this version of the core, or load
a 0.5.0 slot, and choose Load State in that slot. On the tested Linux RetroArch 1.14.0 setup,
F2 saves and F4 loads. Keep the core information file installed so RetroArch
enables the controls.

Paddle and Route have no slot support. Keep automatic saves, rewind and
runahead disabled. Each state includes guest RAM and may contain executable
code and private data. Keep files private and delete unwanted slots and
backups from the configured state directory.

The included LICENSE contains the Apache-2.0 text. The two third-party notices,
`LIBRETRO-NOTICE.txt` and `OPENSSL-NOTICE.txt`, are alongside it.
