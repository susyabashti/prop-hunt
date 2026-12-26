"""Work out how the gloved hands hold each weapon: python grips.py [weapon ...] [weapon:hold ...] [--near]

roster/holds.py says what every hold is for, grasp.py closes the hand round the weapon until nothing
floats and nothing sinks in. Results go to roster/grips.json, which clips.py reads.

Many holds are nearly as good as each other. A hold that is there already stays, touched up, unless another
is clearly better, so that what has been looked at does not jump. --near only touches up, which is quick.

Weapon axes here are the exported ones: +z along the barrel, +y up, +x to the left of the weapon.
"""
import json
import os
import sys
from multiprocessing import Pool

for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):  # one weapon per core is quicker than many threads on one
    os.environ.setdefault(k, "1")

import bpy  # noqa: E402, F401
import numpy as np  # noqa: E402
from scipy.spatial import ConvexHull  # noqa: E402
from scipy.spatial.transform import Rotation  # noqa: E402

from grasp import Field, Grasp, Hand, frame, scatter  # noqa: E402
from hands import base  # noqa: E402
from roster import WEAPONS  # noqa: E402
from roster.holds import HOLDS  # noqa: E402
from roster.moves import MOVES, VIEW  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "roster", "grips.json")


def weapon_surface(name, closed=False):
    """Points, triangles, the part each triangle belongs to, and the sockets. closed: without what is tucked away inside."""
    w = WEAPONS[name]()
    v, f, g = [], [], []
    n = 0
    parts = [(g, p) for _, g, p in w.parts if not (closed and getattr(p, "tucked", False))] + (w.stands if closed else [])
    for group, p in parts:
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


def trigger_fronts(name, v, f, g):
    """Where a fingertip lies on the trigger, at rest and pulled as far as the "fire" clip pulls it."""
    move, out = MOVES[name]["fire"], {}
    about, pull = np.array(move["about"]["trigger"], float), move["parts"]["trigger"][0][1]["pitch"]
    p = scatter(v[f[g == "trigger"]], .4)
    for spot, turn in (("front", 0), ("pulled", pull)):
        q = about + (p - about) @ Rotation.from_euler("X", turn, degrees=True).as_matrix().T
        y = q[:, 1].min() * .58 + q[:, 1].max() * .42
        out[spot] = np.array([0, y, q[np.abs(q[:, 1] - y) < .8, 2].max()])
    return out


def elbow(name, side, sockets, held=None):
    """Where the elbow is in the weapon's own axes while the weapon rests in view. held: the pose the weapon is in
    during this hold, written like the keys of a clip, and shifts of the elbow itself under "elbow"."""
    view, held = VIEW[name], held or {}
    eye = Rotation.from_euler("YXZ", view["turn"], degrees=True)
    at = np.array(view["elbows"][side], float) + held.get("elbow", (0, 0, 0))
    turn = Rotation.from_euler("YXZ", [held.get(k, 0) for k in ("yaw", "pitch", "roll")], degrees=True)
    pivot = eye.inv().apply(sockets["grip"] - view["eye"])
    at = turn.inv().apply(at - pivot - [held.get(k, 0) for k in "xyz"]) + pivot
    return eye.apply(at) + view["eye"]


class Holder:
    """One weapon and the two hands that hold it."""
    def __init__(self, name, known, near=False):
        self.name, self.known, self.near = name, known, near
        self.v, self.f, self.g, self.sockets = weapon_surface(name)
        if (self.g == "trigger").any():
            self.sockets.update(trigger_fronts(name, self.v, self.f, self.g))
        glove = dict(np.load(os.path.join(HERE, "build/hands/work-solve.npz")))
        glove["breadth"] = .5  # a hand of middling breadth: slim and broad ones share every hold
        glove["v"] = glove["v"] + glove["broad"] * glove["breadth"]
        _, joints, _ = base.load(0)
        self.hands = {s: Hand(s, joints, glove) for s in ("left", "right")}
        self.done = {}

    def body(self, hold):
        """The other hand as something to feel, closed at the wrist."""
        hand = self.hands[hold["hand"]]
        v, _ = hand.shape(hold)
        cuff = v[hand.full["v"][:, 2] < 14]
        return np.concatenate([v[hand.full["f"]], cuff[ConvexHull(cuff).simplices]])

    def solve(self, key):
        want = HOLDS[self.name][key]
        before = self.done.get(want.get("like"))
        side = want.get("hand") or before["hand"]
        parts = np.isin(self.g, want["on"]) if "on" in want else ~np.isin(self.g, want.get("off", []))
        skin = self.v[self.f[parts]]
        if "goes" in want:                             # the held part takes the hand along: stay clear of the rest all the way
            part, places, *about = want["goes"]
            rest, about = self.v[self.f[~np.isin(self.g, [*part, *want.get("off", [])])]], np.array(about[0], float) if about else self.sockets[want["at"]]
            for d in places:
                back = Rotation.from_euler("YXZ", [d.get(k, 0) for k in ("yaw", "pitch", "roll")], degrees=True).inv()
                skin = np.concatenate([skin, back.apply((rest - about - [d.get(k, 0) for k in "xyz"]).reshape(-1, 3)).reshape(-1, 3, 3) + about])
        if "over" in want:
            skin = np.concatenate([skin, self.body(self.done[want["over"]])])
        hand = self.hands[side]
        if before:
            middle = np.array(before["position"]) * 1000 + Rotation.from_quat(before["rotation"]).apply([0, 0, 80])
        else:
            middle = self.sockets[want["at"]] + np.array(want.get("shift", (0, 0, 0)), float)
        grasp = Grasp(hand, Field(skin, middle), want, self.sockets, elbow(self.name, side, self.sockets, want.get("held")))
        if before:
            turn, place, bend = grasp.read(before)
            left, x, turn = grasp.start(turn, place + np.array(want.get("away", (0, 0, 0)), float), np.where(grasp.move[6:], grasp.like, bend), (0, .15, 1))
        else:
            last = self.known.get(key)
            tries = [grasp.start(*grasp.read(last), (1,))] if last else []
            if not (last and self.near):
                tries.append(grasp.solve(frame(want["palm"], want["fingers"]), middle, want.get("rest", (0, -20, 74))))
            left, x, turn = tries[0] if tries[0][0] < 1.25 * tries[-1][0] + 5 else tries[-1]
        self.done[key] = grasp.hold(x, turn)
        return report(grasp, x, left)


def report(grasp, x, left):
    P = grasp.hand.bones(x[None])
    d = grasp.field(grasp.hand.skin(P))[0]
    off = [np.linalg.norm(P[0, j, :3, :3] @ pad + P[0, j, :3, 3] - to) for j, pad, to, *_ in grasp.goals]
    loose = [k for k, i in grasp.hand.patches.items() if grasp.touch[k] >= .5 and np.sort(d[i])[:max(3, len(i) // 3)].mean() > 4]
    return f"{left:7.0f} left over, {-d.min():4.1f} mm deep, goals off by {[round(float(o), 1) for o in off]}, not touching: {' '.join(loose) or 'nothing'}"


def solve(task):
    """Every hold of a weapon, or only some of them on top of what is there."""
    name, keys, known, near = task
    holder, order, lines = Holder(name, known, near), [k for k in HOLDS[name] if not keys or k in keys], []
    holder.done = {k: h for k, h in known.items() if k not in order}
    while order:
        ready = [k for k in order if all(HOLDS[name][k].get(q, k) in holder.done or q not in HOLDS[name][k] for q in ("like", "over"))]
        for key in ready:
            lines.append(f"{name:14} {key:9} {holder.solve(key)}")
            order.remove(key)
    return name, {k: holder.done[k] for k in HOLDS[name]}, lines


def main():
    try:
        out = json.load(open(FILE))
    except FileNotFoundError:
        out = {}
    asked, near = {}, "--near" in sys.argv
    for a in [a for a in sys.argv[1:] if a != "--near"] or WEAPONS:
        name, _, key = a.partition(":")
        asked.setdefault(name, []).extend([key] if key else [])
    with Pool() as pool:
        for name, holds, lines in pool.imap_unordered(solve, [(name, keys, out.get(name, {}), near) for name, keys in asked.items()]):
            out[name] = holds
            print("\n".join(lines), flush=True)
    with open(FILE, "w") as fh:
        json.dump({k: out[k] for k in WEAPONS if k in out}, fh, indent=1)


if __name__ == "__main__":
    main()
