#!/bin/sh
# Builds page/engine.json: the game's effects as WebAssembly, and the shader code they share with the game.
# Needs zig (pip install ziglang). usage: ZIG=path/to/zig ./build.sh
set -e
cd "$(dirname "$0")"
game=../../game
out=$(mktemp -d)
${ZIG:-python3 -m ziglang} c++ -target wasm32-wasi -mexec-model=reactor -std=c++20 -O3 -fno-exceptions -fno-rtti -ffp-contract=off \
  -Wl,--strip-all -I$game bridge.cpp $game/play/effects.cpp $game/play/pieces.cpp $game/play/smoke.cpp $game/render/billow.cpp $game/render/cloud.cpp $game/render/look.cpp \
  $game/scene/slots.cpp $game/scene/mesh_builder.cpp $game/sim/forms.cpp $game/sim/weapons.cpp $game/core/math.cpp -o "$out/effects.wasm"
python3 - "$out/effects.wasm" $game page/engine.json <<'PY'
import base64, json, sys
wasm, game, out = sys.argv[1:]
code = lambda name: ''.join(l for l in open(f'{game}/{name}', encoding='utf-8') if not l.startswith(('#pragma', '#include', 'PH_SHARED')))
json.dump({'wasm': base64.b64encode(open(wasm, 'rb').read()).decode(), 'sprites': code('render/sprites.h'), 'grass': code('render/grass.h')}, open(out, 'w'))
PY
rm -r "$out"
ls -l page/engine.json
