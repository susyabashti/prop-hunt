#!/bin/bash
# players_copy_test.sh PYTHON TOOL APP FOLDER: see mac_players_copy in platforms/macos/CMakeLists.txt.
set -eu
python=$1 tool=$2 app=$3 folder=$4
rm -rf "$folder"
trap 'rm -rf "$folder"' EXIT
"$python" "$tool" "$app" "$folder"
copy="$folder/$(basename "$app")"
game="$copy/Contents/MacOS/$(basename "$app" .app)"
inside="$copy/Contents/Resources"
failed=0
expect() {  # whole or changed, and what was done.
    local found=whole
    "$game" --check-files || found=changed
    if [ "$found" != "$1" ]; then echo "FAILED: $2, and it is $found"; failed=1; fi
}
expect whole "nothing was done"
id=$("$game" --check-files | cut -d' ' -f1)
"$python" "$tool" --id "$copy" | grep -q "^$id\$" || { echo "FAILED: the tool gives another id than $id"; failed=1; }

map="$inside/content/maps/village/map.json"
cp "$map" "$folder/map.json"
echo " " >> "$map"
expect changed "a map was changed"
cp "$folder/map.json" "$map"
expect whole "the map is as before"
touch "$inside/content/maps/village/more.json"
expect changed "a file was added"
rm "$inside/content/maps/village/more.json"
mv "$map" "$folder/map.json"
expect changed "a file was taken away"
# Signed again it is whole, but another copy, which our servers do not know.
{ cat "$folder/map.json"; echo " "; } > "$map"
codesign --force --sign - "$copy"
expect whole "it was changed and signed again"
if [ "$("$game" --check-files | cut -d' ' -f1)" = "$id" ]; then echo "FAILED: a changed copy has the same id"; failed=1; fi
exit $failed
