"""How two hands hold and work each weapon, read from the first-person clips of the weapons (art/weapons), so both views agree.
Everything is told from the weapon: its own space, +Z towards the muzzle."""
import numpy as np

import gltf
from body import from_quat, unit

PARTS = ("proximal", "intermediate", "distal")


def between(track, t):
    """Value of a (times, values) track at t."""
    T, V = track
    i = int(np.clip(np.searchsorted(T, t, "right") - 1, 0, len(T) - 1))
    if i + 1 >= len(T):
        return V[-1].astype(float)
    k = np.clip((t - T[i]) / (T[i + 1] - T[i]), 0, 1)
    a, b = V[i].astype(float), V[i + 1].astype(float)
    if len(a) == 4 and a @ b < 0:
        b = -b
    v = a + (b - a) * k
    return v / np.linalg.norm(v) if len(a) == 4 else v


class Hold:
    """One weapon and the hands on it."""

    def __init__(self, path):
        self.g, self.blob = gltf.read(path)
        n = self.g["nodes"]
        self.up = {c: i for i, q in enumerate(n) for c in q.get("children", [])}
        self.at = {q["name"]: i for i, q in enumerate(n)}
        self.clips = {a["name"]: gltf.clip(self.g, self.blob, a["name"]) for a in self.g["animations"]}
        self.root = next(i for i, q in enumerate(n) if any(n[c]["name"] == "base" for c in q.get("children", [])))
        lo, hi = [], []
        for i, q in enumerate(n):
            if "mesh" in q and self.up[i] == self.root:
                for p in self.g["meshes"][q["mesh"]]["primitives"]:
                    a = self.g["accessors"][p["attributes"]["POSITION"]]
                    lo.append(a["min"]), hi.append(a["max"])
        self.low, self.high = np.min(lo, 0), np.max(hi, 0)

    def socket(self, name):
        return np.array(self.g["nodes"][self.at["socket-" + name]]["translation"], float)

    def trigger(self):
        """Where a finger lies on the trigger: on its front, a little below the middle."""
        i = self.at["trigger"]
        R, P = self.world(i, None, 0)
        v = np.concatenate([gltf.numbers(self.g, self.blob, p["attributes"]["POSITION"]) for p in self.g["meshes"][self.g["nodes"][i]["mesh"]]["primitives"]]) @ R.T + P
        v = v[np.abs(v[:, 0]) < 0.005]
        y = v[:, 1].min() * 0.58 + v[:, 1].max() * 0.42
        return np.array([0, y, v[np.abs(v[:, 1] - y) < 0.0025, 2].max()])

    def length(self, clip):
        return self.clips[clip][1]["length"]

    def world(self, node, clip, t):
        """Turn and place of a node under the weapon, seen from the weapon."""
        R, P = np.eye(3), np.zeros(3)
        i = node
        while i is not None and i != self.at["weapon"]:
            q = self.g["nodes"][i]
            tr = self.clips[clip][0].get(q["name"], {}) if clip else {}
            r = between(tr["rotation"], t) if "rotation" in tr else q.get("rotation", [0, 0, 0, 1])
            p = between(tr["translation"], t) if "translation" in tr else np.array(q.get("translation", [0, 0, 0]), float)
            m = from_quat(r)
            R, P = m @ R, p + m @ P
            i = self.up.get(i)
        return R, P

    def weapon(self, clip, t):
        """Turn and place of the weapon itself in the first-person view."""
        q, tr = self.g["nodes"][self.at["weapon"]], self.clips[clip][0].get("weapon", {})
        return (from_quat(between(tr["rotation"], t) if "rotation" in tr else q["rotation"]),
                between(tr["translation"], t) if "translation" in tr else np.array(q["translation"], float))

    def hand(self, side, clip="inspect", t=0.0):
        """Places of the joints of one hand: wrist, and per finger the knuckle and the two joints after it, with the way each piece points."""
        side = dict(l="left", r="right")[side]
        out = dict(wrist=self.world(self.at[side + "-wrist"], clip, t)[1])
        for f in ("index", "middle", "ring", "pinky"):
            w = [self.world(self.at[f"{side}-{f}-finger-phalanx-{p}"], clip, t) for p in PARTS]
            out[f] = [p for _, p in w], [unit(w[1][1] - w[0][1]), unit(w[2][1] - w[1][1]), w[2][0][:, 2]]
        w = [self.world(self.at[f"{side}-thumb-{p}"], clip, t) for p in ("metacarpal", "phalanx-proximal", "phalanx-distal")]
        out["thumb"] = [p for _, p in w], [unit(w[1][1] - w[0][1]), unit(w[2][1] - w[1][1]), w[2][0][:, 2]]
        return out
