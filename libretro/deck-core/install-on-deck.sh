#!/bin/sh
set -eu

bundle=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
root="$HOME/.local/share/gamecubicle"
esde_data="${1:-$HOME/ES-DE}"
rom_root="${2:-$HOME/ROMs}"
systems="$esde_data/custom_systems/es_systems.xml"

for name in gamecubicle_libretro.so gamecubicle_libretro.info launch-retroarch.sh es_systems.xml; do
    if [ ! -f "$bundle/$name" ]; then
        printf 'Preview file missing: %s\n' "$name" >&2
        exit 1
    fi
done

install -d "$root" "$esde_data/custom_systems" "$rom_root/gamecubicle"
install -m 644 "$bundle/gamecubicle_libretro.so" "$bundle/gamecubicle_libretro.info" "$root/"
install -m 755 "$bundle/launch-retroarch.sh" "$root/"

if [ -d "$HOME/.var/app/org.libretro.RetroArch/config/retroarch" ]; then
    metadata="$HOME/.var/app/org.libretro.RetroArch/config/retroarch/info"
    install -d "$metadata"
    install -m 644 "$bundle/gamecubicle_libretro.info" "$metadata/"
fi

if [ ! -e "$systems" ] && [ ! -L "$systems" ]; then
    (set -C; cat "$bundle/es_systems.xml" > "$systems")
elif ! cmp -s "$bundle/es_systems.xml" "$systems"; then
    printf 'Add the GameCubicle <system> block from %s to %s if it is absent.\n' \
        "$bundle/es_systems.xml" "$systems"
fi

printf 'This bundle holds no games. Copy the exact Paddle, Route, 2048, Vector Relay or Anarch DOL into %s,\n' "$rom_root/gamecubicle"
printf 'then restart ES-DE and open GameCubicle.\n'
