#!/bin/sh
# Build and package the core-only candidate from a source export, then verify
# and extract it. Run inside the Linux x86-64 build environment.
#
# Run this script from a trusted checkout's tools directory, never from the
# export. It checks the export with the deck_export.py beside it before any
# Python or CMake input from the export runs.
set -eu

fail() {
    printf 'deck rehearse: %s\n' "$1" >&2
    exit 1
}

[ "$#" -eq 4 ] || fail 'usage: deck_rehearse.sh EXPORT EXPORT_SHA256 LIBRETRO_HEADER OUT'
source_export=$1
digest=$2
header=$3
out=$4
for path in "$source_export" "$header" "$out"; do
    case $path in
        /*) ;;
        *) fail "absolute path required: $path" ;;
    esac
done
[ ! -e "$out" ] && [ ! -L "$out" ] || fail 'OUT already exists'

trusted=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
# -E -s keeps environment and user paths out; the script's own directory is the
# only local module path, and it is the trusted one.
python3 -E -s -B "$trusted/deck_export.py" --verify "$source_export" --export-sha256 "$digest" \
    || fail 'export refused; nothing from it was run'

mkdir "$out" "$out/tmp"
TMPDIR="$out/tmp"
export TMPDIR

zip="$out/gamecubicle-core-preview-linux-x86_64.zip"
built="$out/build/gamecubicle_libretro.so"
bundle="$out/extracted/GameCubicle Core Preview"
core="$bundle/gamecubicle_libretro.so"

python3 -E -s -B "$source_export/tools/deck_build.py" --export-sha256 "$digest" \
    --libretro-header "$header" --output "$out/build"
python3 -E -s -B "$source_export/tools/deck_package.py" --profile core-only --export-sha256 "$digest" \
    --build "$out/build" --libretro-header "$header" \
    --openssl-notice /usr/share/doc/libssl-dev/copyright --output "$zip"
python3 -E -s -B "$source_export/tools/deck_package.py" --profile core-only --verify "$zip" \
    --export-sha256 "$digest" --build "$out/build" --extract-to "$out/extracted"

cmp "$core" "$built" || fail 'extracted core differs from the built core'
python3 -I -B - "$core" "$out/build/build.json" "$source_export" "$out" <<'EOF'
import hashlib, json, os, sys

core = open(sys.argv[1], "rb").read()
record = json.load(open(sys.argv[2], encoding="utf-8"))
if hashlib.sha256(core).hexdigest() != record["core"]["sha256"]:
    sys.exit("deck rehearse: extracted core differs from the build record")
for text in (*sys.argv[3:], ".gamecubicle-deck-build-"):
    if os.fsencode(text) in core:
        sys.exit(f"deck rehearse: core holds a work path: {text}")
EOF
(cd "$bundle" && sha256sum -c SHA256SUMS)
# Nothing may have been written into the export.
python3 -E -s -B "$source_export/tools/deck_export.py" --verify "$source_export" --export-sha256 "$digest"

python3 -I -B -c 'import platform, zlib; print("python", platform.python_version(), "zlib", zlib.ZLIB_RUNTIME_VERSION)'
sha256sum "$zip" "$built" "$out/build/build.json"
printf 'deck_rehearse_pass\n'
