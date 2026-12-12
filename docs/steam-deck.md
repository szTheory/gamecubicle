# Steam Deck libretro preview

The optional Linux x86-64 adapter consumes the installed GameCubicle C
archive. RetroArch supplies the frontend, and ES-DE can launch the separate
GameCubicle system through the included wrapper. The preview accepts the
exact locally admitted Paddle DOL on `homebrew-gx-audio-1`. Its Linux
binary requires glibc 2.34 or later. The physical device and Flatpak runtime
remain the field test. [Deck setup](../libretro/deck/README.md)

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
