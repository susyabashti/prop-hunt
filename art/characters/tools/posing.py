"""Where the bones of a Hunter are in any clip, without Blender's animation. pose.py and through.py use it."""
import functools
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path += [os.path.join(HERE, "moves"), HERE]
import numpy as np

import gltf
import joints
from body import from_quat

read = functools.lru_cache(gltf.read)


def places(path, clips, seconds):
    """Where every node of a file is in these clips, in the game's space."""
    g, blob = read(path)
    at = {n["name"]: [np.array(n.get("rotation", (0, 0, 0, 1)), float), np.array(n.get("translation", (0, 0, 0)), float)] for n in g["nodes"]}
    for c in clips:
        for name, k in gltf.clip(g, blob, c)[0].items():
            for i, q in enumerate(("rotation", "translation")):
                if q in k:
                    t, v = k[q]
                    at[name][i] = np.array([np.interp(seconds, t, v[:, j]) for j in range(v.shape[1])])
    out = {}

    def down(i, M):
        n = g["nodes"][i]
        L = np.eye(4)
        r, L[:3, 3] = at[n["name"]]
        L[:3, :3] = from_quat(r / np.linalg.norm(r))
        out[n["name"]] = M @ L
        for c in n.get("children", ()):
            down(c, out[n["name"]])
    for r in g["scenes"][0]["nodes"]:
        down(r, np.eye(4))
    return out


def with_helpers(at, model):
    """Put the helper bones where the other bones want them, as the game does."""
    rest = {n: np.linalg.inv(m) for n, m in bindings(model).items()}
    if joints.NAMES[0] in rest:
        P0 = {n: m[:3, 3] for n, m in rest.items()}
        D = {n: at[n][:3, :3] @ rest[n][:3, :3].T for n in rest if n in at}
        for n, R in joints.turns(D, P0).items():
            s = n[-1]
            up = joints.HALF[n[:-2]][1] if n[:-2] in joints.HALF else "lowerarm"
            at[n] = np.eye(4)
            at[n][:3, :3] = R @ rest[n][:3, :3]
            at[n][:3, 3] = at[f"{up}_{s}"][:3, 3] + D[f"{up}_{s}"] @ (P0[n] - P0[f"{up}_{s}"])
    return at


def bindings(path):
    g, blob = read(path)
    s = g["skins"][0]
    M = gltf.numbers(g, blob, s["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    return {g["nodes"][j]["name"]: m for j, m in zip(s["joints"], M)}
