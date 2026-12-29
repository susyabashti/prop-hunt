"""Write what the game loads for a map: python art/maps/build.py village"""
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout  # noqa: E402
import terrain  # noqa: E402

if __name__ == "__main__":
    for name in sys.argv[1:] or ["village"]:
        m = importlib.import_module(name).build()
        if m.bumps():
            sys.exit(f"{name}: nobody can walk up these stairs: {m.bumps()}")
        gaps = terrain.gaps(m) if m.grounds else []
        if gaps:
            sys.exit(f"{name}: one can get below the ground at {gaps}")
        out = os.path.join(HERE, "..", "..", "content", "maps", name)
        os.makedirs(out, exist_ok=True)
        layout.write(os.path.join(out, "map.json"), m.game())
        print(f"{name}: {len(m.solids)} solids, {len(m.spots)} spots, {len(m.lamps)} lamps, {len(m.zones)} zones")
