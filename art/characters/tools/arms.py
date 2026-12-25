"""The bare forearm and hand of each Hunter in millimetres, for the first-person arms: python tools/arms.py marshal nonna … > arms.json

width = from the little-finger side to the thumb side, height = from the back of the hand to the palm side, at so many millimetres from the wrist."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import importlib

import bpy  # noqa: F401  first, mathutils comes with it

import numpy as np

import girth
import skel

AT = (0, 25, 60, 100, 140, 180, 220, 260)


def arm(H):
    x, B, (W, names) = H.x, skel.bones(H.x), skel.weights()
    of, T = {n: i for i, n in enumerate(names)}, girth.mesh()
    wrist, elbow, knuckle = B["hand_l"][1], B["lowerarm_l"][1], B["middle_01_l"][1]
    n = (elbow - wrist) / np.linalg.norm(elbow - wrist)
    side = B["pinky_01_l"][1] - B["index_01_l"][1]
    side -= n * (side @ n)
    side /= np.linalg.norm(side)
    up = np.cross(n, side)
    part = lambda *b: T[(W[:, [of[k] for k in b]].sum(1)[T] > 0.3).all(1)]
    fore = part("lowerarm_l", "hand_l", "upperarm_l")
    out = dict(at=list(AT), width=[], height=[])
    for s in AT:
        p = girth.ring(x, fore, wrist + n * s / 1000, n)
        p = p[np.linalg.norm(p - wrist - n * s / 1000, axis=1) < 0.09]
        out["width"].append(round(float(np.ptp(p @ side) * 1000), 1)), out["height"].append(round(float(np.ptp(p @ up) * 1000), 1))
    g = girth.girths(H)
    d = (knuckle - wrist) / np.linalg.norm(knuckle - wrist)
    k = B["pinky_01_l"][1] - B["index_01_l"][1]
    k = k - d * (k @ d)
    k /= np.linalg.norm(k)
    m = girth.ring(x, part("hand_l", "middle_01_l", "index_01_l", "ring_01_l", "pinky_01_l"), wrist + (knuckle - wrist) * 0.62, d)
    m = m[np.abs((m - wrist) @ k) < 0.022]  # the middle of the palm, without the ball of the thumb
    return dict(forearm=out, elbow=round(float(np.linalg.norm(elbow - wrist) * 1000)), around=dict(wrist=round(g["wrist"] * 10), forearm=round(g["forearm"] * 10)),
                hand=dict(length=round(g["hand"] * 10), knuckles=round(g["palm"] * 10), palm=round(float(np.ptp(m @ np.cross(d, k)) * 1000), 1)))


if __name__ == "__main__":
    print(json.dumps({w: arm(importlib.import_module(f"hunters.{w}.body").person()) for w in sys.argv[1:]}, indent=1))
