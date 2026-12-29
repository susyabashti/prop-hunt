"""Write what the game loads for a map: python art/maps/build.py village [--plain]

A map with finished art gets solids that follow what is drawn, see finish/fit.py. That takes one or two minutes for each
map. `--plain` leaves the solids as they are in the layout, for trying one out.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "finish")]
import layout  # noqa: E402
import terrain  # noqa: E402

if __name__ == "__main__":
    plain = "--plain" in sys.argv
    for name in [a for a in sys.argv[1:] if a != "--plain"] or ["village"]:
        m = importlib.import_module(name).build()
        if m.bumps():
            sys.exit(f"{name}: nobody can walk up these stairs: {m.bumps()}")
        gaps = terrain.gaps(m) if m.grounds else []
        if gaps:
            sys.exit(f"{name}: one can get below the ground at {gaps}")
        game = m.game()
        if not plain:
            import make
            if name in make.FINISH:
                import fit
                game = m.game(fit.fit(importlib.import_module(make.FINISH[name]).build(m)))
        out = os.path.join(HERE, "..", "..", "content", "maps", name)
        os.makedirs(out, exist_ok=True)
        layout.write(os.path.join(out, "map.json"), game)
        print(f"{name}: {len(game['solids'])} solids, {len(m.spots)} spots, {len(m.lamps)} lamps, {len(m.zones)} zones")
