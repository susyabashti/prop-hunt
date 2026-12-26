"""Find where a Hunter goes into the weapon while a clip plays: hands, sleeves and chest against the weapon itself, its magazine or shell, and its bolt, slide or pump.
Also where hands and forearms go into the Hunter's own body.

python tools/clash.py build/characters/marshal.glb marshal-moves.glb ../../content/weapons [--only reload,fire] [--rate 30] [--over 3]

Tells for each clip how deep each part of the body gets in millimetres, when, and in which part of the weapon."""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:1] = [os.path.join(HERE, "moves"), HERE, os.path.join(HERE, "tools")]  # This folder last: it has an arms.py of its own.
import bpy  # noqa: F401  Before mathutils.
import numpy as np
from scipy.ndimage import map_coordinates

import arms
import clear
import gltf
from posing import bindings, places, read, with_helpers


def body_of(bone):
    side = dict(l="left", r="right").get(bone[-1], "") if bone[-2:] in ("_l", "_r") else ""
    name = "hand" if bone.startswith(("hand", "index", "middle", "ring", "pinky", "thumb")) else "arm" if bone.startswith(("lowerarm", "forearm", "wrist", "elbow", "upperarm")) else "body"
    return f"{side} {name}" if name != "body" else name


def skin(path):
    g, blob = read(path)
    names = [g["nodes"][j]["name"] for j in g["skins"][0]["joints"]]
    v, W = [], []
    for p in (p for m in g["meshes"] for p in m["primitives"]):
        q, j, w = (gltf.numbers(g, blob, p["attributes"][k]).astype(float) for k in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
        U = np.zeros((len(q), len(names)))
        for k in range(4):
            np.add.at(U, (np.arange(len(q)), j[:, k].astype(int)), w[:, k])
        v.append(q), W.append(U)
    v, W = np.concatenate(v), np.concatenate(W)
    _, one = np.unique(np.round(v, 4), axis=0, return_index=True)
    part = np.array([body_of(n) for n in names])
    part[[n.startswith(("thigh", "calf", "foot", "ball", "knee", "hip")) for n in names]] = "legs"
    return v[one], W[one], names, part[W[one].argmax(1)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("moves")
    p.add_argument("weapons")
    p.add_argument("--only", default="reload,fire,draw")
    p.add_argument("--rate", type=float, default=30)
    p.add_argument("--over", type=float, default=3)
    a = p.parse_args()
    v, W, names, part = skin(a.model)
    trunk = np.array([clear.Skin.part(n) == "trunk" for n in names])[W.argmax(1)]
    reach = {f"{side} {limb}": np.array([clear.Skin.part(n) == f"{of}_{side[0]}" for n in names])[W.argmax(1)] for side in ("left", "right") for limb, of in (("hand", "hand"), ("arm", "lower"))}
    B = np.stack([bindings(a.model)[n] for n in names])
    g, blob = read(a.moves)
    who, worst = os.path.basename(a.model)[:-4], 0
    for c in (c["name"] for c in g["animations"]):
        gun = next((k for k in sorted(arms.KINDS, key=len, reverse=True) if c.endswith(k)), None)
        if not gun or arms.KINDS[gun] not in ("long", "pistol") or not any(c.startswith(o) for o in a.only.split(",")):
            continue
        tracks = gltf.clip(g, blob, c)[0]
        solids = {n: s for n, s in clear.pieces(f"{a.weapons}/carried/{gun}.glb").items() if n != "spare" or n in tracks}
        seconds = max(k[q][0][-1] for k in tracks.values() for q in k)
        T = np.linspace(0, seconds, max(round(seconds * a.rate), 1) + 1)
        found = {}
        for t in T:
            at = with_helpers(places(a.moves, ("stand", c), t), a.model)
            M = np.stack([at[n] for n in names]) @ B
            q = np.einsum("nb,bij,nj->ni", W, M[:, :3], np.c_[v, np.ones(len(v))], optimize=True)
            outline = clear.Trunk(q[trunk], {n: M[:3, 3] for n, M in at.items()})
            for limb, on in reach.items():
                k = 1000 * outline.deep(q[on])
                found.setdefault((limb, "body"), []).append((t, k.max(), (k > max(a.over, 8)).sum()))
            for name, solid in solids.items():
                G = at[name if name in at else "weapon"]
                o = (q - G[:3, 3]) @ G[:3, :3]
                near = np.nonzero(((o > solid.at) & (o < solid.at + solid.fine * (np.array(solid.d.shape) - 1))).all(1))[0]
                d = -1000 * map_coordinates(solid.d, ((o[near] - solid.at) / solid.fine).T, order=1)
                for who_ in np.unique(part[near]):
                    k = d[part[near] == who_]
                    found.setdefault((who_, name), []).append((t, k.max(), (k > a.over).sum()))
        for (limb, name), rows in found.items():
            rows = np.array([r for r in rows if r[1] > (max(a.over, 8) if name == "body" else a.over)])  # Clothes give.
            if len(rows):
                when = np.split(rows, np.nonzero(np.diff(rows[:, 0]) > 1.5 * T[1])[0] + 1)
                worst = max(worst, rows[:, 1].max())
                print(f"{who:13}{c:32}{limb:11} in {name if name in ('feed', 'action', 'spare', 'body') else 'weapon':7}{rows[:, 1].max():5.1f} mm, {int(rows[:, 2].max()):4} points: " +
                      ", ".join(f"{w[0, 0]:.2f}-{w[-1, 0]:.2f} ({w[:, 1].max():.0f})" for w in when))
    print(f"{who}: {worst:.1f} mm at most")


if __name__ == "__main__":
    main()
