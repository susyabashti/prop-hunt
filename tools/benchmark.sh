#!/bin/bash
# Times the game at full resolution and writes the results to docs/architecture/measurements/.
#
#   tools/benchmark.sh            build, then time both test scenes (about a minute)
#   tools/benchmark.sh --quick    fewer frames, results printed but not saved
#
# Other apps using the GPU make the results worse, so this waits a short while for it to be quiet
# and records how busy it was. It never closes other apps.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '2,9p' "$0" | cut -c3-; exit 0;; esac
cd "$(dirname "$0")/.."
frames=1000; [ "${1:-}" = "--quick" ] && frames=300
cmake -S . -B build -G Ninja >/dev/null
cmake --build build --target FistfulOfProps >/dev/null
app="build/platforms/macos/A Fistful of Props.app/Contents/MacOS/A Fistful of Props"
out=$(mktemp -d); trap 'rm -rf "$out"' EXIT

gpu_use() {  # Average use over about two seconds, in percent.
    local total=0 n=0 v
    for _ in 1 2 3 4 5; do
        v=$(ioreg -r -d 1 -w 0 -c IOAccelerator | grep -o '"Device Utilization %"=[0-9]*' | head -1 | cut -d= -f2)
        total=$((total + ${v:-0})); n=$((n + 1)); sleep 0.4
    done
    echo $((total / n))
}
for load in greybox budget; do
    for _ in 1 2 3 4 5; do busy=$(gpu_use); [ "$busy" -lt 12 ] && break; done
    echo "$busy" > "$out/$load.busy"
    "$app" --benchmark --load "$load" --frames "$frames" --report "$out/$load.json"
done
python3 tools/benchmark_report.py "$out" ${1:+"$1"}
