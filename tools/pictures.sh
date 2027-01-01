#!/bin/bash
# Draws pictures of the game without opening a window. GitHub's Macs do this for every pull request.
#
#   tools/pictures.sh OUT         the usual ones: each map at each time of day, every screen, every Hunter,
#                                 every weapon in each of its skins, every effect, the plaza with each graphics setting, and
#                                 a round as a Hunter and as a Prop
#   tools/pictures.sh OUT LIST    your own. Each line of the file LIST is a name and options for --screenshot,
#                                 such as:  stall --map village --phase hiding --from-point 5,1.7,11,-2,1.4,-6
#                                 Options that start with --side draw a whole round into a folder of that name:
#                                 nonna --side hunter --map harbor --hunter-is nonna --finish ruby
#                                 Options that start with --moves make a film, 30 pictures for each second:
#                                 slide --moves slide --from side --hunter-is marshal --weapon ak-47
#                                 caught --moves caught
#                                 Options that start with --film do the same for an effect, 60 for each second:
#                                 change --film form-change --size 1280x800
#                                 Options that start with --effects-benchmark write how long effects take, as text. On
#                                 GitHub's machines that only helps to compare one version with another:
#                                 cost --effects-benchmark --size 1728x1117
#                                 With - for LIST it reads the lines from the standard input.
#
# Build the game first. platforms/macos/README.md lists the options.
set -o pipefail
case "${1:---help}" in -h|--help) sed -n '2,19p' "$0" | cut -c3-; exit 0;; esac
out=$1 list=$2 root="$(dirname "$0")/.."
app="$root/build/platforms/macos/A Fistful of Props.app/Contents/MacOS/A Fistful of Props"
failed=0
draw() {  # What it is, then options.
    local what=$1; shift
    "$app" "$@" < /dev/null || { echo "Not drawn: $what"; failed=1; }
}
mkdir -p "$out"

if [ -n "$list" ]; then
    while read -r name options || [ -n "$name" ]; do
        [ -n "$name" ] || continue
        # shellcheck disable=SC2086  # The options are separate words.
        case $options in
            --side*) mkdir -p "$out/$name" && draw "$name" --match-pictures "$out/$name" --quick $options;;
            --moves*) mkdir -p "$out/$name" && draw "$name" --match-film "$out/$name" $options;;
            --film*) mkdir -p "$out/$name" && draw "$name" --effects-pictures "$out/$name" $options;;
            --effects-benchmark*) "$app" $options < /dev/null | tee "$out/$name.txt";;
            *) draw "$name" --screenshot "$out/$name.png" $options;;
        esac
    done < <(cat -- "$list")
    exit $failed
fi

for file in "$root"/content/maps/*/map.json; do
    map=$(basename "$(dirname "$file")")
    for phase in hiding hunt frenzy; do
        draw "$map" --screenshot "$out/$map-$phase.png" --map "$map" --props 1 --phase $phase
    done
done
mkdir -p "$out/screens" "$out/hunters" "$out/skins" "$out/effects" "$out/hunter" "$out/prop" "$out/settings"
draw "the screens" --screenshot "$out/screens" --screen all --size 1440x900
for hunter in nonna harbormaster detective; do  # The screens have the Marshal. Gloves are shown with everyone's own arms.
    draw "gloves on $hunter" --screenshot "$out/screens/loadout-gloves-in-hand-$hunter.png" --screen loadout-gloves-in-hand --hunter-is $hunter --size 1440x900
done
draw "every Hunter on the screen for choosing one" --hunters-check --screenshots "$out/hunters"
draw "every weapon in each of its skins" --skins-check --screenshots "$out/skins"
draw "the graphics settings" --settings-check --screenshots "$out/settings"
draw "the effects" --effects-pictures "$out/effects"
for side in hunter prop; do draw "a round as a $side" --match-pictures "$out/$side" --side $side --quick; done
exit $failed
