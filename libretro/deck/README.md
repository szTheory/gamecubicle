# GameCubicle Steam Deck preview

Use this local preview with ES-DE and either the standalone RetroArch
Flatpak (`org.libretro.RetroArch`) or a native RetroArch executable. It
runs the admitted titles Paddle, Route, 2048, Vector Relay and Anarch. The Linux x86-64 core
requires glibc 2.34 or later.

## Install on the Deck

1. Compare the ZIP SHA-256 with the candidate receipt before copying or extracting it. Then extract it on the Steam Deck in Desktop Mode.
2. Open a terminal in the extracted folder and run:

   ```sh
   sha256sum -c SHA256SUMS && sh install-on-deck.sh
   ```

   For different ES-DE data and ROM directories, pass the two paths:

   ```sh
   sh install-on-deck.sh "/path/to/ES-DE" "/path/to/ROMs"
   ```

3. Restart ES-DE and open **GameCubicle → GameCubicle Paddle**. If you already
   had a custom `es_systems.xml`, add the supplied GameCubicle `<system>` entry
   inside its `<systemList>` and restart. The installer preserves existing
   custom entries. [ES-DE custom systems](https://docs.es-de.org/userguide/#game-system-customizations)

The installer writes under your home directory and needs no sudo. To test
RetroArch directly with the default ROM location, run:

```sh
~/.local/share/gamecubicle/launch-retroarch.sh "$HOME/ROMs/gamecubicle/GameCubicle Paddle.dol"
```

If both RetroArch distributions are present, the launcher selects the Flatpak.
It grants read-only access to the two needed directories for that launch.
[RetroArch documentation](https://docs.libretro.com/guides/install-linux/)

## Play

- Paddle: press **Start** or the RetroPad **A** button to start or restart,
  and use **D-pad Left/Right** to move the paddle. Leave the paddle centered on
  the first serve to see a return and hear the cue. On a fresh round, move all
  the way to the right to cause a miss.
- Route: use the **D-pad** in all four directions to move, and **Start** or
  **A** to return to the starting tile.
- 2048: use the **D-pad** in all four directions. Each press is one move; the
  board merges equal tiles and adds a tile after a move that changes it.
- Vector Relay: move with the **D-pad** and collect the brightest target first.
  Avoid the gray hazard. Release and press **A** or **Start** to restart after a round.
- Quit through RetroArch's menu or configured quit shortcut.

## Preview limits

The core was exercised in Linux x86-64 RetroArch and in a callback replay
covering input, displayed fields, the return cue, restart, and rejected
content. The 2048 play evidence is a scripted headless Linux run: a grey
128x128 board driven by a fixed direction tape and compared with a frozen
oracle. It is not physical play, color or GX rendering, audio output or a
third-party compatibility claim. The physical Steam Deck, its Flatpak runtime
and the ES-DE menu remain the field test. This preview accepts the exact
supplied DOLs only. Retail discs, firmware, other homebrew, saves and save
states are outside the preview. The demos are approved for local testing. Keep
this bundle private. The included LICENSE contains the full Apache-2.0 text,
with third-party notices provided alongside it.
