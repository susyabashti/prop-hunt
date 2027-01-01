"""Measure how deep the arms and hands of a Hunter are in what they wear on the body, in every movement.

python tools/solid.py build/characters/marshal.glb marshal-moves.glb [--only sprint,carry] [--steps 8]

For each clip: how many millimetres each arm is inside at its worst moment, which share of it is, and when. Cloth gives a little, so up to about 25 mm and
5 % beside the armpit is an arm that leans on the body. More than that is an arm in the body, and the clip gets a mark."""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path += [os.path.join(HERE, "moves"), HERE]
import bpy  # noqa: F401  Before mathutils.
import numpy as np

import clear
import gltf
from body import Body
from posing import bindings, places, read, with_helpers

DEEP, SHARE = 30, 8  # Millimetres and percent.


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("moves")
    p.add_argument("--only", default="", help="clips whose names begin so")
    p.add_argument("--steps", type=int, default=8)
    a = p.parse_args()
    b = Body(a.model)
    skin, worn = clear.Skin.on(b), clear.Worn.on(b)
    rest = {n: np.linalg.inv(m)[:3, :3] for n, m in bindings(a.model).items()}
    g, blob = read(a.moves)
    names, wrong = [c["name"] for c in g["animations"]], 0
    for name in names:
        if a.only and not name.startswith(tuple(a.only.split(","))):
            continue
        keys = gltf.clip(g, blob, name)[0]
        whole = "pelvis" in keys
        long, found = max(k[q][0][-1] for k in keys.values() for q in k), []
        for t in np.linspace(0, long, a.steps):
            at = with_helpers(places(a.moves, [name] if whole else ["stand", name], t), a.model)
            D, P = {n: at[n][:3, :3] @ rest[n].T for n in skin.names}, {n: at[n][:3, 3] for n in at}
            q = skin.points(D, P, [n + s for n in ("upper_", "lower_", "hand_") for s in "lr"])
            for s in "lr":
                arm = np.concatenate([q["upper_" + s], q["lower_" + s], q["hand_" + s]])
                d = 1000 * worn.deep(arm[np.linalg.norm(arm - P["upperarm_" + s], axis=1) > clear.ARMPIT], D, P)
                found.append((t, max(d.max(), 0), 100 * (d > 8).mean()))
        found = np.array(found).reshape(-1, 2, 3)
        out = []
        for k, side in enumerate(("left", "right")):
            t, deep, share = found[found[:, k, 2].argmax() if found[:, k, 2].any() else found[:, k, 1].argmax(), k]
            out.append(f"{side} {deep:3.0f} mm {share:3.0f} % at {t:.2f} s" + (" !" if deep > DEEP and share > SHARE else "  "))
        wrong += any("!" in o for o in out)
        print(f"{name:32} " + "   ".join(out), flush=True)
    print(f"{wrong} clips with an arm in the body")
    return wrong > 0


if __name__ == "__main__":
    sys.exit(main())
