#!/bin/bash
# Packs everything that a server needs into one file, for a machine like this one (Linux, same processor, and a C library
# that is no older):
#
#   services/lobby/install/package.sh OUT.tar.gz [BUILD]
#
# BUILD is the folder for the build, build/server if there is none. The machine that gets the file needs no tools at all.
set -euo pipefail
[ $# -ge 1 ] || { sed -n '2,7p' "$0" | cut -c3-; exit 2; }
root=$(cd "$(dirname "$0")/../../.." && pwd)
out=$(realpath -m "$1") build=$(realpath -m "${2:-$root/build/server}")
cmake -S "$root" -B "$build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXE_LINKER_FLAGS="-static-libstdc++ -static-libgcc" > /dev/null
cmake --build "$build" --parallel "$(nproc)" --target prop-server > /dev/null

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
into=$work/fistful-server
mkdir -p "$into/content/characters" "$into/licences"
(cd "$root/services/lobby" && CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o "$into/lobby" .)
strip -o "$into/prop-server" "$build/platforms/server/prop-server"
# A match needs the shapes of the maps and the list of Hunters, and nothing to look at or to hear.
for map in "$root"/content/maps/*/map.json; do
    name=$(basename "$(dirname "$map")")
    mkdir -p "$into/content/maps/$name" && cp "$map" "$into/content/maps/$name/"
done
cp "$root/content/characters/hunters.json" "$into/content/characters/"
cp "$root/services/lobby/install/install.sh" "$root/services/lobby/install/fistful-server.service" "$into/"
cp "$root"/content/licences/{jolt,libsodium,netcode,opus,stb-vorbis}.txt "$into/licences/"
(cd "$root/services/lobby" && go list -deps -f '{{with .Module}}{{if not .Main}}{{.Path}} {{.Dir}}{{end}}{{end}}' . | sort -u) | while read -r path folder; do
    for file in "$folder"/LICENSE*; do [ -f "$file" ] && cp "$file" "$into/licences/$(tr / - <<< "$path")-$(basename "$file").txt"; done
done
cp "$(go env GOROOT)/LICENSE" "$into/licences/go.txt" 2> /dev/null || true
git -C "$root" describe --always --dirty --exclude '*' > "$into/version" 2> /dev/null || echo unknown > "$into/version"
chmod -R u=rwX,go=rX "$into"
mkdir -p "$(dirname "$out")"
tar --owner=0 --group=0 --sort=name -czf "$out" -C "$work" fistful-server
echo "$out has version $(cat "$into/version") and $(du -h "$out" | cut -f1)"
