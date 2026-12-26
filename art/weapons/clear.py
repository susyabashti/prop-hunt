"""Keeps the left hand and its arm out of the weapon: python clear.py [weapon[:clip] ...] [--gloves work,thin]

clips.py uses make_room() while it bakes. The keys in roster/moves.py say where the hand goes; on the way from one
hold to the next it may still brush through a corner. make_room() finds how far to swing the hand aside, how far to
open the fingers and how to turn the forearm at every moment, so that nothing is inside anything, and spreads it over
time so that it looks like the way a person would have taken. A hold itself stays as it was solved.

Run by itself, this measures every frame of the baked reloads: how deep the left glove and forearm are in the weapon,
in every part that moves, and in the right hand and its arm. Leather and skin give way by about 2 mm, so a hold may
sink in that far. It prints the stretches of time with more than that, with what goes in and what it goes into.
"""
import hashlib
import os
import sys
from multiprocessing import Pool

for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(k, "1")

import numpy as np  # noqa: E402
from scipy.ndimage import gaussian_filter1d  # noqa: E402
from scipy.spatial.transform import Rotation  # noqa: E402

from grasp import Field, Hand  # noqa: E402
from hands import base  # noqa: E402
from roster.holds import FREE  # noqa: E402
from roster.moves import MOVES  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = os.path.join(HERE, "build/clear")
FPS = 60
DEEP = 3.2  # mm: what counts as inside
ARM = np.array([(-30, 33), (-70, 37), (-120, 48), (-180, 58), (-240, 62)], float)  # along the forearm, and how thick it is
OTHER = {"left": "right", "right": "left"}
WITH = {"rounds": "magazine"}  # parts that go where another goes
ROUNDS, FAST, TURN = 40, 600.0, 40.0  # how often to try, how fast a hand may leave a hold (mm/s), how far a forearm may turn (degrees)


class Room(Field):
    """The distance to one part of the weapon, kept on disk because it takes a while to work out."""
    def __init__(self, tri, step=1.2):
        key = hashlib.sha1(np.round(tri, 2).tobytes() + str(step).encode()).hexdigest()[:16]
        path, lo, hi = os.path.join(KEEP, key + ".npz"), tri.reshape(-1, 3).min(0) - 14, tri.reshape(-1, 3).max(0) + 14
        if os.path.exists(path):
            kept = np.load(path)
            self.d, self.lo, self.step = kept["d"], kept["lo"], step
        else:
            super().__init__(tri, (lo + hi) / 2, (hi - lo) / 2, step)
            self.d = self.d.astype(np.float16)
            os.makedirs(KEEP, exist_ok=True)
            np.savez(path, d=self.d, lo=self.lo)
        self.d = self.d.astype(np.float32)
        self.hi = self.lo + (np.array(self.d.shape) - 1) * step

    def depth(self, p, skin=0.0):
        """How deep each point is inside, 0 outside. skin: how much room to leave."""
        out = np.zeros(len(p))
        near = ((p > self.lo + 2) & (p < self.hi - 2)).all(1)
        if near.any():
            out[near] = np.maximum(0, skin - self(p[near]))
        return out

    def way_out(self, p):
        """The direction in which each point leaves soonest."""
        g = np.stack([self(p + e) - self(p - e) for e in np.eye(3) * 1.5], 1)
        return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-6)


class Tube:
    """A forearm, as something the other hand can bump into."""
    def __init__(self, at):
        self.at = at

    def depth(self, p, skin=0.0):
        q = (p - self.at[:3, 3]) @ self.at[:3, :3]
        thick = np.interp(-q[:, 2], -ARM[:, 0], ARM[:, 1])
        return np.where((q[:, 2] < 0) & (q[:, 2] > ARM[-1, 0]), np.maximum(0, thick + skin - np.hypot(q[:, 0], q[:, 1])), 0)

    def way_out(self, p):
        q = (p - self.at[:3, 3]) @ self.at[:3, :3]
        q[:, 2] = 0
        return q / (np.linalg.norm(q, axis=1, keepdims=True) + 1e-6) @ self.at[:3, :3].T


def worked(clip):
    """Whether the hands work on the weapon in this clip, rather than just hold it."""
    return "reload" in clip or clip == "show"


def glove(name="work", breadth=.5):
    shape = dict(np.load(os.path.join(HERE, f"build/hands/{name}-solve.npz")))
    shape["v"] = shape["v"] + shape["broad"] * breadth
    return shape


class Surroundings:
    """Everything that the left hand can bump into, for one weapon."""
    def __init__(self, rig, gloves="work", points=900, clips=True):
        """clips: True for all the reloads together, or the name of one other clip."""
        from grips import weapon_surface
        v, f, g, _ = weapon_surface(rig.name, closed=clips != "show")
        moves = [m for clip, m in MOVES[rig.name].items() if (clip == clips if isinstance(clips, str) else "reload" in clip)]
        moving = {p for m in moves for p in m.get("parts", {})}
        riding = {p: carrier for m in moves for carrier, riders in m.get("rides", {}).items() for p in riders if p not in moving}
        for part, other in {**WITH, **riding}.items():
            g = np.where(g == part, other, g)
        self.parts = {p: Room(v[f[g == p]]) for p in sorted(moving) if (g == p).any()}
        if "spare" in moving:
            self.parts["spare"] = self.parts["magazine"]
        self.parts["weapon"] = Room(v[f[~np.isin(g, list(moving))]])
        joints = base.load(0)[1]
        self.hands = {s: Hand(s, joints, glove(gloves), points) for s in ("left", "right")}
        if "safe" in rig.holds:
            skin, _ = self.hands["right"].shape(rig.holds["safe"])
            self.parts["right hand"] = Room(skin[self.hands["right"].full["f"]])
        self.own = np.array(self.hands["left"].names)[self.hands["left"].w.argmax(1)]
        ring = np.linspace(0, 2 * np.pi, 16, False)
        ring = np.stack([np.cos(ring), np.sin(ring)], 1)
        self.arm = np.concatenate([np.concatenate([ring * np.interp(-q, -ARM[:, 0], ARM[:, 1]), np.full((16, 1), q)], 1) for q in np.arange(ARM[-1, 0], ARM[0, 0] + 1, 14.0)])

    def shape(self, side, H, angles, fore):
        """The glove and the forearm for one moment, in the weapon's space, and the frame of the forearm."""
        h, s = self.hands[side], self.hands[side].s
        P = base.pose(h.joints, {k: (a[0], a[1] * s, a[2] * s) for k, a in angles.items()})
        at = H.copy()
        at[:3, :3] = H[:3, :3] @ fore
        P = np.stack([at if n == "forearm" else H @ P[n] for n in h.names])
        return h.skin(P[None])[0], self.arm @ at[:3, :3].T + at[:3, 3], at

    def around(self, frame, arm):
        """[(name, thing, its matrix)] at one moment. arm: the frame of the other hand's forearm."""
        out = [(k, r, frame["parts"].get(k, np.eye(4))) for k, r in self.parts.items() if k not in frame["gone"] and (k != "spare" or k in frame["parts"]) and (k != "right hand" or frame["safe"])]
        return out + [("other arm", Tube(arm), np.eye(4))]

    def side(self, skin):
        """The way from the middle of the weapon to the hand, straight across the weapon."""
        room = self.parts["weapon"]
        away = skin.mean(0) - (room.lo + room.hi) / 2
        return away * [1, 1, 0]

    def bumps(self, p, things, skin):
        """[(name, depths, which points, their ways out)] of the points that are inside something."""
        out = []
        for name, thing, M in things:
            q = (p - M[:3, 3]) @ M[:3, :3]
            d = thing.depth(q, skin)
            i = np.flatnonzero(d > 0)
            if len(i):
                out.append((name, d[i], i, thing.way_out(q[i]) @ M[:3, :3].T))
        return out


def make_room(near, frames, held, side="left", fast=FAST):
    """Moves one hand of a clip out of everything. frames: for every moment dict(H, angles, fore, other, parts, safe, gone),
    changed in place. other: H, angles and fore of the other hand. safe: whether the right hand is in the left one's way. held: the moments (in frames) at which the hand really holds something. fast: how fast it may leave a hold (mm/s)."""
    n = len(frames)
    aside, wide, turn = np.zeros((n, 3)), np.zeros(n), np.zeros((n, 3))
    apart = np.abs(np.arange(n)[:, None] - np.array(sorted(held))[None]).min(1) / FPS if held else np.full(n, 9.0)
    reach, open_ = apart * fast, np.clip(apart * fast / 42, 0, 1)
    ends = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (.10 * FPS))[:, None]
    things = [near.around(f, near.shape(OTHER[side], *(f["other"][k] for k in ("H", "angles", "fore")))[2]) for f in frames]
    fingers = ~np.isin(near.own, ["wrist", "forearm"]) & ~np.array(["metacarpal" in k for k in near.own])

    def pose(i):
        f = frames[i]
        H, a = f["H"].copy(), f["angles"]
        H[:3, 3] += aside[i]
        if wide[i] > 0:
            a = {k: tuple(np.array(a.get(k, (0, 0, 0))) * (1 - wide[i]) + np.array(FREE["open"].get(k, (0, 0, 0))) * wide[i]) for k in set(a) | set(FREE["open"])}
        return H, a, H[:3, :3].T @ Rotation.from_rotvec(turn[i]).as_matrix() @ H[:3, :3] @ f["fore"]

    busy = np.ones(n, bool)
    for step in range(ROUNDS):
        push, more, twist = np.zeros((n, 3)), np.zeros(n), np.zeros((n, 3))
        for i in np.flatnonzero(busy):
            H, a, fore = pose(i)
            skin, arm, at = near.shape(side, H, a, fore)
            if reach[i] > 0:
                for _, d, k, out in near.bumps(skin, things[i], .6):
                    w = d * d
                    go = (out * (w * d)[:, None]).sum(0) / w.sum()
                    if np.linalg.norm(go) < .5 * d.max():  # it goes right through: the nearest ways out lead both ways, so back to its own side
                        go = near.side(skin)
                        go *= .6 * d.max() / (np.linalg.norm(go) + 1e-6)
                    push[i] += go * .8
                    more[i] = max(more[i], (d * fingers[k]).max() * .03)
            for _, d, k, out in near.bumps(arm, things[i], 3):
                w, lever = d * d, arm[k] - at[:3, 3]
                twist[i] += (np.cross(lever, out) * (w * d / (lever * lever).sum(1))[:, None]).sum(0) / w.sum() * .8
        if not (np.abs(push).max() > .3 or np.abs(twist).max() > .004):
            break
        soft = lambda x, wide_: gaussian_filter1d(x, wide_, axis=0, mode="nearest")
        aside = aside + soft(push, 1.8)
        aside *= np.minimum(1, reach / (np.linalg.norm(aside, axis=1) + 1e-6))[:, None]
        wide = np.minimum(np.clip(wide + soft(more, 1.8), 0, 1), open_)
        turn = (turn + soft(twist, 2.4)) * ends
        turn *= np.minimum(1, np.radians(TURN) / (np.linalg.norm(turn, axis=1) + 1e-6))[:, None]
        hit = np.abs(push).max(1) + more + np.abs(twist).max(1) * 50 > 0
        busy = gaussian_filter1d(hit.astype(float), 3) > 1e-3
    for i, f in enumerate(frames):
        f["H"], f["angles"], f["fore"] = pose(i)
    return np.linalg.norm(aside, axis=1).max(), np.degrees(np.linalg.norm(turn, axis=1).max())


def found(near, frames, side="left"):
    """[(time, what goes in, what it goes into, how deep)]"""
    out = []
    for i, f in enumerate(frames):
        skin, arm, _ = near.shape(side, f["H"], f["angles"], f["fore"])
        things = near.around(f, near.shape(OTHER[side], *(f["other"][k] for k in ("H", "angles", "fore")))[2])
        for kind, p in (("hand", skin), ("arm", arm)):
            for name, d, k, _ in near.bumps(p, things, 0):
                if d.max() > DEEP and (side == "left" or kind == "hand"):  # the right arm always lies against the stock
                    out.append((i / FPS, f"{side} {kind}", name, d.max(), near.own[k[d.argmax()]] if kind == "hand" else "forearm"))
    return out


def stretches(rows):
    """Neighbouring frames with the same thing inside the same thing, as one line."""
    by, out = {}, []
    for t, kind, what, d, who in rows:
        by.setdefault((kind, what), []).append((t, d, who))
    for (kind, what), r in by.items():
        run = [r[0]]
        for q in r[1:] + [(1e9, 0, "")]:
            if q[0] - run[-1][0] > 2.5 / FPS:
                k = max(run, key=lambda x: x[1])
                out.append((run[0][0], run[-1][0], kind, what, k[1], k[0], k[2]))
                run = []
            run.append(q)
    return sorted(out)


def look(task):
    from clips import Rig
    name, clip, gloves = task
    rig = Rig(name)
    rig.sample(MOVES[name][clip], clip)
    near = Surroundings(rig, gloves, 1400, "reload" in clip or clip)
    return task, stretches([row for side, frames in rig.frames.items() for row in found(near, frames, side)])


def main():
    args, gloves, asked = sys.argv[1:], ["work"], []
    if "--gloves" in args:
        i = args.index("--gloves")
        gloves = args[i + 1].split(",")
        del args[i:i + 2]
    for a in args or [n for n, m in MOVES.items() if any("reload" in c for c in m)]:
        name, _, clip = a.partition(":")
        asked += [(name, c, g) for c in ([clip] if clip else filter(worked, MOVES[name])) for g in gloves]
    with Pool(3) as pool:
        for (name, clip, g), rows in pool.imap(look, asked):
            print(f"{name} {clip} ({g}): " + ("clear" if not rows else ""), flush=True)
            for a, b, kind, what, d, t, who in rows:
                print(f"   {a:5.2f} to {b:5.2f}  {kind:10} in {what:12} {d:5.1f} mm at {t:.2f}, {who}")


if __name__ == "__main__":
    main()
