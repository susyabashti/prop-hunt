"""Work out how the gloved hands hold each weapon: python grips.py [weapon ...]

A grip says where a palm rests and which way it faces. The hand is pushed on until the palm
touches, then every finger closes joint by joint until it meets the weapon, so nothing floats and
nothing sinks in. Results go to page/grips.json, which the page and the game both read.

Weapon axes here are the exported ones: +z along the barrel, +y up, +x to the left of the weapon.
"""
import json
import os
import sys

import bpy  # noqa: F401
import numpy as np
from mathutils.bvhtree import BVHTree
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

from hands import base
from hands.base import FINGERS, LINKS, unit
from roster import WEAPONS
from roster.holds import HOLDS

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "page", "grips.json")
LIMIT = {"index": (88, 105, 70), "middle": (90, 108, 72), "ring": (90, 108, 72), "pinky": (92, 105, 70)}


def weapon_surface(name):
    w = WEAPONS[name]()
    v, f, g = [], [], []
    n = 0
    for zone, group, p in w.parts:
        q = np.array(p.v)
        v.append(np.stack([-q[:, 2], q[:, 1], q[:, 0]], 1))
        f.append(np.array(p.f) + n)
        g += [group] * len(p.f)
        n += len(q)
    v, f = np.concatenate(v), np.concatenate(f)
    lo, hi = v.min(0), v.max(0)
    origin = np.array([0, lo[1], (lo[2] + hi[2]) / 2])
    sockets = {k: np.array([-s[2], s[1], s[0]]) - origin for k, s in w.sockets.items()}
    return v - origin, f, np.array(g), sockets


class Hand:
    def __init__(self, side, joints, data):
        s = 1 if side == "left" else -1
        self.side, self.s = side, s
        v, n, f = data["v"] - data["n"] * 1.1, data["n"], data["f"]
        if s < 0:
            v, n, f = v * [-1, 1, 1], n * [-1, 1, 1], f[:, [0, 2, 1]]
        self.joints = []
        for j in joints:
            fr = j.frame.copy()
            if s < 0:
                fr = fr * np.array([[-1], [1], [1]]) * np.array([[-1, 1, 1]])
            self.joints.append(base.Joint(j.name, j.parent, j.pos * [s, 1, 1], fr))
        self.mesh = dict(v=v, n=n, f=f, w=data["w"])
        names = [j.name for j in joints]
        self.names = names
        top = data["w"].argmax(1)
        owner = np.array([np.bincount(top[t], minlength=len(names)).argmax() for t in f])
        self.faces = {n_: f[owner == i] for i, n_ in enumerate(names)}
        self.palm = np.concatenate([self.faces[n_] for n_ in names if n_ == "wrist" or n_.endswith("finger-metacarpal")])

    def turned(self, a):
        """Angles are written for the left hand; spread and twist flip on the right."""
        return {k: (v[0], v[1] * self.s, v[2] * self.s) for k, v in a.items()}

    def shape(self, angles):
        return base.deform(self.mesh, self.joints, self.turned(angles))[0]

    def tip(self, angles, joint, at):
        P = base.pose(self.joints, self.turned(angles))[joint]
        return P[:3, :3] @ np.array(at, float) + P[:3, 3]


def frame(palm, fingers, side):
    """Rotation of the hand from the way the palm faces and the way the fingers point."""
    y = -unit(np.array(palm, float))
    z = np.array(fingers, float)
    z = unit(z - y * (z @ y))
    return np.stack([np.cross(y, z), y, z], 1)


def touches(tree, v, faces):
    return bool(BVHTree.FromPolygons(v.tolist(), faces.tolist()).overlap(tree))


def search(cost, x0, step=12.0):
    x0 = np.array(x0, float)
    simplex = np.concatenate([x0[None], x0 + np.eye(len(x0)) * step])
    return minimize(cost, x0, method="Nelder-Mead", options=dict(maxiter=1500, xatol=.05, fatol=.01, initial_simplex=simplex)).x


def solve(hand, surface, grip, sockets):
    v, f, g = surface
    only = grip.get("on")
    keep = np.isin(g, only) if only else np.ones(len(f), bool)
    if grip.get("off"):
        keep &= ~np.isin(g, grip["off"])
    tree = BVHTree.FromPolygons(v.tolist(), f[keep].tolist())
    R = frame(grip["palm"], grip["fingers"], hand.side)
    spot = sockets[grip["at"]] + np.array(grip.get("shift", (0, 0, 0)), float)
    rest_on = np.array(grip.get("rest", (0, -20, 74)), float) * [hand.s, 1, 1]
    pos = spot - R @ rest_on
    angles = {}
    for name, a in grip.get("start", {}).items():
        angles[name] = tuple(a)
    for d, back in grip["push"]:
        d = unit(np.array(d, float))
        body = hand.shape(angles)
        p = pos - d * back
        for k in range(int(back * 2.5 / .5)):
            q = p + d * .5
            if touches(tree, body @ R.T + q, hand.palm):
                break
            p = q
        pos = p
    pos = pos + R @ (np.array(grip.get("nudge", (0, 0, 0)), float) * [hand.s, 1, 1])

    def free(a, joint):
        return not touches(tree, hand.shape(a) @ R.T + pos, hand.faces[joint])

    def close(joint, limit, step=2.0, start=None):
        a0 = angles.get(joint, (0, 0, 0))
        x = a0[0] if start is None else start
        while x + step <= limit:
            trial = {**angles, joint: (x + step, a0[1], a0[2])}
            if not free(trial, joint):
                break
            x += step
        angles[joint] = (x, a0[1], a0[2])

    for finger in FINGERS[1:]:
        L = LINKS[finger]
        if finger in grip.get("fixed", {}):
            for j, a in zip(L[1:4], grip["fixed"][finger]):
                angles[j] = tuple(a) if isinstance(a, (tuple, list)) else (a, 0, 0)
            continue
        if finger in grip.get("reach", {}):
            r = grip["reach"][finger]
            target = R.T @ (sockets[r["to"]] + np.array(r.get("shift", (0, 0, 0)), float) - pos)
            pad = r.get("pad", (0, -9, 14))

            def cost(x):
                t = {**angles, L[1]: (x[0], x[1], 0), L[2]: (x[2], 0, 0), L[3]: (x[3], 0, 0)}
                e = hand.tip(t, L[3], pad) - target
                want = r.get("like", (25, 0, 45, 25))
                over = sum(max(0, -q) ** 2 + max(0, q - 95) ** 2 for q in (x[0], x[2], x[3]))
                return e @ e + .012 * sum((a - b) ** 2 for a, b in zip(x, want)) + over
            x = search(cost, r.get("like", (25, 0, 45, 25)))
            for j, a in zip(L[1:4], ((x[0], x[1], 0), (x[2], 0, 0), (x[3], 0, 0))):
                angles[j] = tuple(a)
            continue
        # the whole finger curls together; a joint that meets the weapon stops itself and those above it
        lim = grip.get("limits", {}).get(finger, LIMIT[finger])
        ratio = grip.get("ratio", (1, 1.15, .7))
        x, on = [angles.get(j, (0, 0, 0))[0] for j in L[1:4]], [True] * 3
        side = angles.get(L[1], (0, 0, 0))[1:]
        while any(on):
            for k in range(3):
                if not on[k]:
                    continue
                x[k] += 1.5 * ratio[k]
                trial = {**angles, L[1]: (x[0], *side), L[2]: (x[1], 0, 0), L[3]: (x[2], 0, 0)}
                hit = [not free(trial, L[m]) for m in range(k + 1, 4)]
                if any(hit) or x[k] > lim[k]:
                    x[k] -= 1.5 * ratio[k]
                    on[k] = False
        angles[L[1]], angles[L[2]], angles[L[3]] = (x[0], *side), (x[1], 0, 0), (x[2], 0, 0)
    L = LINKS["thumb"]
    if "aim" in grip:
        # the thumb lies where the grip says: tip pad on a spot, pad turned to the weapon
        a = grip["aim"]
        target = R.T @ (sockets[a["to"]] + np.array(a.get("shift", (0, 0, 0)), float) - pos)
        facing = R.T @ unit(np.array(a["facing"], float))
        rest0 = np.array(a.get("like", (0, 0, 0, 8, 12)), float)

        def cost(x):
            t = {**angles, L[0]: tuple(x[:3]), L[1]: (x[3], 0, 0), L[2]: (x[4], 0, 0)}
            P = base.pose(hand.joints, hand.turned(t))[L[2]]
            e = P[:3, :3] @ np.array([0, -9.0, 16.0]) + P[:3, 3] - target
            return e @ e + 260 * (1 + P[:3, 1] @ facing) + .02 * ((x - rest0) ** 2 * [1, 1, .6, 2, 2]).sum() \
                + sum(max(0, -10 - q) ** 2 + max(0, q - 70) ** 2 for q in x[3:]) + .25 * max(0, abs(x[2]) - 80) ** 2
        x = min((search(cost, rest0 + d) for d in ([0] * 5, [20, 20, 20, 0, 0], [20, -20, -20, 0, 0])), key=cost)
        angles[L[0]], angles[L[1]], angles[L[2]] = tuple(x[:3]), (x[3], 0, 0), (x[4], 0, 0)
    else:
        for j, l in zip(L[:3], grip.get("thumb", (40, 45, 60))):
            close(j, l)
    return dict(position=(pos * .001).round(5).tolist(), rotation=Rotation.from_matrix(R).as_quat().round(5).tolist(),
                angles={k: [round(float(x), 1) for x in a] for k, a in angles.items() if any(abs(x) > .05 for x in a)})


def main():
    data = dict(np.load(os.path.join(HERE, "build/hands/field-solve.npz")))
    _, joints, _ = base.load(0)
    hands = {s: Hand(s, joints, data) for s in ("left", "right")}
    try:
        out = json.load(open(FILE))
    except FileNotFoundError:
        out = {}
    for name in [a for a in sys.argv[1:] if a in WEAPONS] or list(WEAPONS):
        v, f, g, sockets = weapon_surface(name)
        out[name] = {}
        for key, grip in HOLDS[name].items():
            r = solve(hands[grip["hand"]], (v, f, g), grip, sockets)
            r["hand"] = grip["hand"]
            out[name][key] = r
            print(name, key, r["position"], {k.replace("-finger-phalanx", ""): a[0] for k, a in r["angles"].items()}, flush=True)
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE, "w") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    main()
