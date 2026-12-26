"""How thick a person is, in centimetres round each limb, and a body made to such sizes.

A Hunter's body.py gives SIZE, for example {"upper arm": 39, "thigh": 62}; sized() finds the shapes that give it.
To see the sizes of finished Hunters next to people of the real world: python girth.py marshal nonna …"""
import hashlib
import importlib
import json
import os
import sys

import numpy as np
from scipy.spatial import ConvexHull

import human
import skel

# the shapes that change each size; "hand" is its length, "palm" its width, "shoulders" the width over hanging arms
SHAPES = {
    "neck": {"neck/measure-neck-circ": 1}, "shoulders": {"torso/measure-shoulder-dist": 1}, "chest": {"torso/measure-bust-circ": 1, "torso/torso-muscle-dorsi": 0.5},
    "waist": {"torso/measure-waist-circ": 1}, "hips": {"torso/measure-hips-circ": 1}, "upper arm": {"arms/*-upperarm-muscle": 0.5, "arms/*-upperarm-scale-depth": 0.5, "arms/*-upperarm-scale-vert": 0.4, "arms/measure-upperarm-circ": 0.2},
    "forearm": {"arms/*-lowerarm-muscle": 0.5, "arms/*-lowerarm-fat": 0.4, "arms/*-lowerarm-scale-depth": 0.5, "arms/*-lowerarm-scale-vert": 0.5}, "wrist": {"hands/measure-wrist-circ": 1}, "palm": {"hands/*-hand-scale": 1, "hands/*-hand-fingers-diameter": 1.5},
    "hand": {"hands/*-hand-fingers-length": 1}, "thigh": {"legs/measure-thigh-circ": 1}, "knee": {"legs/measure-knee-circ": 1}, "calf": {"legs/measure-calf-circ": 1}, "ankle": {"feet/measure-ankle-circ": 1}}
ROWS = ("tall", "neck", "shoulders", "chest", "waist", "hips", "upper arm", "forearm", "wrist", "palm", "hand", "thigh", "knee", "calf", "ankle")
# measured relaxed, rounded from tables of body sizes for clothes and for sport
PEOPLE = {"average man": (178, 39, 48, 101, 90, 99, 33, 29, 17.5, 8.8, 19.3, 57, 38, 38, 23), "strong man": (180, 43, 54, 114, 88, 102, 40, 33, 18.5, 9.4, 20, 63, 40, 41, 24),
          "average woman": (164, 33, 42, 93, 80, 102, 29, 24.5, 15.5, 7.6, 17.5, 57, 37, 36.5, 21.5), "sturdy woman": (164, 35, 45, 104, 94, 110, 33, 27, 16.5, 8, 17.6, 62, 40, 39, 23)}


def mesh():
    F, _ = human.part("body")
    return np.array([t for q in F for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))])


def ring(x, T, at, n):
    """Points where the plane through `at` with normal n cuts the triangles T."""
    h = (x - at) @ n
    a, b = np.concatenate([T[:, :2], T[:, 1:], T[:, ::2]]).T
    k = h[a] * h[b] < 0
    a, b = a[k], b[k]
    t = (h[a] / (h[a] - h[b]))[:, None]
    return x[a] * (1 - t) + x[b] * t


def round_(p, n):
    """Length of a tape laid round the points."""
    u = np.cross(n, (0.3, 1, 0.2))
    u /= np.linalg.norm(u)
    q = np.stack([p @ u, p @ np.cross(n, u)], 1)
    q = q[ConvexHull(q).vertices]
    return np.linalg.norm(q - np.roll(q, 1, 0), axis=1).sum() * 100


def girths(H):
    x, B, (W, names) = H.x, skel.bones(H.x), skel.weights()
    down = {}
    for s, k in (("l", 1), ("r", -1)):  # arms hang for the width of the shoulders
        d = B["lowerarm_" + s][1] - B["upperarm_" + s][1]
        down["upperarm_" + s] = skel.turn((0, 1, 0), k * (90 - 10 - np.degrees(np.arctan2(-d[2], abs(d[0])))))
    hang = skel.skin(x, W, names, skel.matrices(B, down))
    T, of = mesh(), {n: i for i, n in enumerate(names)}

    def part(*bones):
        w = W[:, [of[b] for b in bones]].sum(1)
        return T[(w[T] > 0.3).all(1)]

    def limb(bone, stops, also=(), pick=max):
        a, b = B[bone][1], B[bone][2]
        n = (b - a) / np.linalg.norm(b - a)
        t = part(bone, *also)
        return pick(round_(ring(x, t, a + (b - a) * s, n), n) for s in stops)
    up = np.array((0, 0, 1.0))
    trunk = part(*[b for b in names if b.startswith(("spine", "pelvis", "clavicle", "neck", "thigh", "Root", "root"))])

    def level(z):
        return round_(ring(x, trunk, np.array((0, 0, z)), up), up)
    hip, neck = B["thigh_l"][1][2], B["neck_01"][1][2]
    hand = x[(W[:, [i for n, i in of.items() if n.endswith("_l") and n.split("_")[0] in ("hand", "thumb", "index", "middle", "ring", "pinky")]].sum(1) > 0.5) & (np.arange(len(x)) < 13380)]
    d = B["middle_01_l"][1] - B["hand_l"][1]
    d /= np.linalg.norm(d)
    across = B["index_01_l"][1] - B["pinky_01_l"][1]
    across -= d * (across @ d)
    across /= np.linalg.norm(across)
    fingers = [i for n, i in of.items() if n.endswith("_l") and n.split("_")[0] in ("index", "middle", "ring", "pinky") and "_01" in n]
    palm = x[(W[:, of["hand_l"]] > 0.3) & (W[:, fingers].sum(1) > 0.2)] @ across
    arm = hang[:13380][W[:13380, of["upperarm_l"]] > 0.5]
    return dict(zip(ROWS, (
        np.ptp(x[:13380, 2]) * 100, limb("neck_01", (0.45, 0.6, 0.75), ("head",), min), 200 * arm[arm[:, 2] > B["upperarm_l"][1][2] - 0.12, 0].max(),
        max(level(z) for z in np.linspace(neck - 0.24, neck - 0.14, 6)), min(level(z) for z in np.linspace(hip + 0.10, hip + 0.24, 8)), max(level(z) for z in np.linspace(hip - 0.10, hip + 0.04, 8)),
        limb("upperarm_l", (0.5, 0.6, 0.7)), limb("lowerarm_l", (0.15, 0.25, 0.35), ("upperarm_l",)), limb("lowerarm_l", (0.9, 0.95, 1.0), ("hand_l",), min),
        np.ptp(palm) * 100, np.ptp(hand @ d) * 100,
        limb("thigh_l", (0.25, 0.35)), limb("calf_l", (0.0,), ("thigh_l",)), limb("calf_l", (0.2, 0.3, 0.4)), limb("calf_l", (0.75, 0.82, 0.9), ("foot_l",), min))))


def sized(shape, body, size, steps=6):
    """The person with this shape and these sizes. What was found is kept, because every piece of clothing asks for it again."""
    import where
    key = hashlib.sha1(json.dumps([shape, body, size, SHAPES], sort_keys=True).encode()).hexdigest()[:16]
    kept = where.out("sizes", key + ".json")
    if os.path.exists(kept):
        return human.Human(shape=json.load(open(kept)), **body)
    rows = list(size)

    def with_(w):
        out = dict(shape)
        for r, k in zip(rows, w):
            for n, a in SHAPES[r].items():
                out[n] = out.get(n, 0) + a * k
        return {k: float(v) for k, v in out.items() if v}

    def error(w):
        g = girths(human.Human(shape=with_(w), **body))
        return np.array([g[r] / size[r] - 1 for r in rows])
    w = np.zeros(len(rows))
    e = error(w)
    J = np.stack([(error(d) - e) / 0.25 for d in np.eye(len(rows)) * 0.25], 1)
    for _ in range(steps):
        d = np.linalg.solve(J.T @ J + 1e-5 * np.eye(len(rows)), J.T @ e)
        for much in (1, 0.5, 0.25):  # a shorter step where the full one overshoots
            v = w - d * much
            f = error(v)
            if (f ** 2).sum() < (e ** 2).sum():
                break
        else:
            break
        w, e = v, f
        if np.abs(e).max() < 0.004:
            break
    if np.abs(e).max() > 0.03:
        print("sizes missed:", {r: round(float(100 * q), 1) for r, q in zip(rows, e) if abs(q) > 0.01}, "%", flush=True)
    json.dump(with_(w), open(kept, "w"), indent=1)
    return human.Human(shape=with_(w), **body)


if __name__ == "__main__":
    out = {w: girths(importlib.import_module(f"hunters.{w}.body").person()) for w in sys.argv[1:]}
    out.update({k: dict(zip(ROWS, v)) for k, v in PEOPLE.items()})
    print(" " * 11 + "".join(f"{k[:13]:>15}" for k in out))
    for r in ROWS:
        print(f"{r:11}" + "".join(f"{v[r]:15.1f}" for v in out.values()))
