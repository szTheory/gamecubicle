#!/bin/sh
set -eu

if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
    printf '%s\n' 'Usage: launch-retroarch.sh PATH_TO_PADDLE_DOL' >&2
    exit 1
fi

root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
rom_directory=$(CDPATH='' cd -- "$(dirname -- "$1")" && pwd)
rom="$rom_directory/$(basename -- "$1")"
core="$root/gamecubicle_libretro.so"
if [ ! -r "$core" ]; then
    printf 'GameCubicle core missing: %s\n' "$core" >&2
    exit 1
fi

if command -v flatpak >/dev/null 2>&1 && flatpak info org.libretro.RetroArch >/dev/null 2>&1; then
    exec flatpak run --filesystem="$root:ro" --filesystem="$rom_directory:ro" \
        org.libretro.RetroArch -L "$core" "$rom"
fi

if command -v retroarch >/dev/null 2>&1; then
    exec retroarch -L "$core" "$rom"
fi

printf '%s\n' 'Install the RetroArch Flatpak or a native RetroArch executable first.' >&2
exit 1
