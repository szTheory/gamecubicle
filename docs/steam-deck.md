# Steam Deck libretro preview

The optional Linux x86-64 adapter consumes the installed GameCubicle C
archive. RetroArch supplies the frontend, and ES-DE can launch the separate
GameCubicle system through the included wrapper. The preview accepts the
exact locally admitted Paddle DOL on `homebrew-gx-audio-1`. Its Linux
binary requires glibc 2.34 or later. The physical device and Flatpak runtime
remain the field test. [Deck setup](../libretro/deck/README.md)

## Reproduce the Linux build

Use an x86-64 Linux C toolchain, CMake 3.24 or later and OpenSSL 3 with the
static development archive. The build used Debian Bookworm amd64, GCC 12.2,
CMake and the signed distribution package for OpenSSL. Pin `libretro.h` to
RetroArch v1.22.2's reviewed source revision. The consumer verifies its
SHA-256 before compilation. [Pinned libretro.h](https://github.com/libretro/RetroArch/blob/69a4f0ea1e8aaf442ae4858f2e7f2b31a1776576/libretro-common/include/libretro.h)

```sh
mkdir -p build/libretro-api
curl -fL https://raw.githubusercontent.com/libretro/RetroArch/69a4f0ea1e8aaf442ae4858f2e7f2b31a1776576/libretro-common/include/libretro.h \
  -o build/libretro-api/libretro.h
cmake -S . -B build/libretro-native -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON
cmake --build build/libretro-native --target gamecubicle
cmake --install build/libretro-native --prefix "$PWD/build/libretro-prefix"
cmake -S libretro -B build/libretro-player -DCMAKE_BUILD_TYPE=Release \
  -DGameCubicle_DIR="$PWD/build/libretro-prefix/lib/cmake/GameCubicle" \
  -DLIBRETRO_INCLUDE_DIR="$PWD/build/libretro-api" \
  -DGAMECUBICLE_LIBRETRO_TESTS=ON
cmake --build build/libretro-player
build/libretro-player/libretro_smoke /path/to/admitted/fixture.dol
retroarch -L "$PWD/build/libretro-player/gamecubicle_libretro.so" /path/to/admitted/fixture.dol
```

The shared library links the project archive and the static OpenSSL
digest implementation. Its only dynamic dependency is glibc and its
exported symbols are the libretro entry points. The adapter does not
contain guest media. The local package can carry the project-owned DOL
for a private device test. [DOL admission](../fixtures/game-desktop/admission.json)
