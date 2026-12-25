"""Close a Hunter's own hands on a weapon. hands.py says how each weapon is held; here that hold is fitted to the size and the gloves of one Hunter:
nothing sinks into the metal, the palm and the pads of the fingers rest on it, and the first finger of the right hand lies on the trigger."""
import hashlib
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import bpy  # noqa: F401  first, mathutils comes with it
from mathutils.bvhtree import BVHTree
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares

import gltf
from body import FINGERS, spin, turn, unit

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SOFT = 0.0012  # Skin and leather give this much.
ALL = (*FINGERS, "thumb")


def winding(p, tri, step=48):
    """How often a surface goes round each point: about 1 inside, 0 outside, also where shells overlap or have a small hole."""
    T, P = tri.astype(np.float32), p.astype(np.float32)

    def part(i):
        a, b, c = (T[None, :, k] - P[i:i + step, None] for k in range(3))
        la, lb, lc = (np.sqrt(np.einsum("ijk,ijk->ij", q, q)) for q in (a, b, c))
        det = a[..., 0] * (b[..., 1] * c[..., 2] - b[..., 2] * c[..., 1]) + a[..., 1] * (b[..., 2] * c[..., 0] - b[..., 0] * c[..., 2]) + a[..., 2] * (b[..., 0] * c[..., 1] - b[..., 1] * c[..., 0])
        dot = lambda u, v: np.einsum("ijk,ijk->ij", u, v)
        return np.arctan2(det, la * lb * lc + dot(a, b) * lc + dot(b, c) * la + dot(c, a) * lb).sum(1) / (2 * np.pi)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        return np.concatenate([np.zeros(0), *pool.map(part, range(0, len(P), step))])


class Solid:
    """Distance to a closed shape in a box round a point, in metres, below zero inside it."""

    def __init__(self, v, f, middle, half=0.13, fine=0.0025, clean=False):
        """clean: one skin without overlaps, whose own direction tells in from out."""
        tree = BVHTree.FromPolygons(v.tolist(), f.tolist())
        n = int(2 * half / fine / 2) * 2 + 1
        self.at, self.fine = np.asarray(middle, float) - half, fine
        axis = np.arange(n) * fine
        rough = np.stack(np.meshgrid(axis[::2], axis[::2], axis[::2], indexing="ij"), -1).reshape(-1, 3) + self.at
        near = v[f][(np.abs(v[f] - middle) < half + 0.25).all(2).any(1)]

        def signed(p):
            q = [tree.find_nearest(o) for o in p]
            d = np.array([o[3] for o in q])
            if clean:
                return np.where(((p - np.array([o[0] for o in q])) * np.array([o[1] for o in q])).sum(1) < 0, -d, d)
            close = d < 0.05
            inside = np.zeros(len(p), bool)
            inside[close] = winding(p[close], near) > 0.5
            return np.where(inside, -d, d)
        m = (n + 1) // 2
        d = signed(rough).reshape(m, m, m)
        # Between those, and exactly wherever a finger could touch.
        g = np.stack(np.meshgrid(*[np.arange(n) / 2] * 3, indexing="ij"))
        full = map_coordinates(d, g.reshape(3, -1), order=1).reshape(n, n, n)
        at = np.argwhere(np.abs(full) < 0.0075)
        p = at * fine + self.at
        full[tuple(at.T)] = signed(p)
        self.d = full.astype(np.float32)

    @classmethod
    def kept(cls, v, f, middle, path):
        """From an earlier run, if that was the same shape in the same place."""
        if os.path.exists(path):
            q = np.load(path)
            if q["v"].shape == v.shape and np.allclose(q["v"], v) and np.allclose(q["middle"], middle):
                old = cls.__new__(cls)
                old.d, old.at, old.fine = q["d"], q["at"], float(q["fine"])
                return old
        new = cls(v, f, middle)
        np.savez(path, d=new.d, at=new.at, fine=new.fine, middle=middle, v=v)
        return new

    def __call__(self, p):
        return map_coordinates(self.d, ((p - self.at) / self.fine).T, order=1, mode="nearest")


def mesh(path):
    """The one shape of a weapon as it is seen in a Hunter's hands."""
    g, blob = gltf.read(path)
    V, F, n = [], [], 0
    for q in g["nodes"]:
        if "mesh" in q:
            for p in g["meshes"][q["mesh"]]["primitives"]:
                v = gltf.numbers(g, blob, p["attributes"]["POSITION"]).astype(float) + np.array(q.get("translation", (0, 0, 0)), float)
                V.append(v), F.append(gltf.numbers(g, blob, p["indices"]).reshape(-1, 3).astype(int) + n)
                n += len(v)
    return np.concatenate(V), np.concatenate(F)


class Hand:
    """Skin and glove of one hand, bent by its bones as the game does it."""

    def __init__(self, body, s):
        self.b, self.s = body, s
        self.bones = ["hand_" + s] + [f"{f}_0{i}_{s}" for f in ALL for i in (1, 2, 3)]
        g, blob = body.g, body.blob
        joints = [g["nodes"][j]["name"] for j in g["skins"][0]["joints"]]
        mine = np.array([self.bones.index(n) if n in self.bones else -1 for n in joints])
        V, W, F, m = [], [], [], 0
        for q in g["meshes"]:
            for p in q["primitives"]:
                a = p["attributes"]
                if "JOINTS_0" not in a:
                    continue
                v = gltf.numbers(g, blob, a["POSITION"]).astype(float)
                j, w = mine[gltf.numbers(g, blob, a["JOINTS_0"])], gltf.numbers(g, blob, a["WEIGHTS_0"]).astype(float)
                w = np.where(j < 0, 0, w / w.sum(1, keepdims=True))
                on = np.nonzero(w.sum(1) > 0.55)[0]
                if not len(on):
                    continue
                full = np.zeros((len(on), len(self.bones)))
                for k in range(4):
                    np.add.at(full, (np.arange(len(on)), np.maximum(j[on, k], 0)), w[on, k])
                new = np.full(len(v), -1)
                new[on] = np.arange(len(on)) + m
                f = new[gltf.numbers(g, blob, p["indices"]).reshape(-1, 3)]
                V.append(v[on]), W.append(full / full.sum(1, keepdims=True)), F.append(f[(f >= 0).all(1)])
                m += len(on)
        self.v, self.w, self.f = np.concatenate(V), np.concatenate(W), np.concatenate(F)
        P = body.P0
        self.rest = np.array([P[n] for n in self.bones])
        self.up = [0] + [0 if i == 0 else 3 * k + i for k in range(5) for i in range(3)]
        across = unit(P["pinky_01_" + s] - P["index_01_" + s])
        along = unit(P["middle_01_" + s] - P["hand_" + s])
        palm = unit(np.cross(across, along)) * (1 if s == "l" else -1)  # Where the palm looks.
        self.across, self.along, self.palm = across, along, palm
        # Points under the skin of the palm side, per piece of each finger, and of the palm itself.
        top, r = self.w.argmax(1), self.v - self.rest[self.w.argmax(1)]
        self.pads = {}
        for k, f in enumerate(ALL):
            for i in range(3):
                n = 1 + 3 * k + i
                end = P[f"{f}_0{i + 2}_{s}"] - P[f"{f}_0{i + 1}_{s}"] if i < 2 else body.R0[f"{f}_03_{s}"][:, 1]
                look = palm if f != "thumb" else unit(P["index_01_" + s] - P["thumb_02_" + s])
                look = unit(look - unit(end) * (look @ unit(end)))
                on = np.nonzero(top == n)[0]
                if len(on) < 4:  # A coarse glove may have no point that follows this piece most.
                    on = np.argsort(-self.w[:, n])[:8]
                side = (self.v[on] - self.rest[n]) @ look
                self.pads[f, i] = on[side > np.quantile(side, 0.62)]
        on = np.nonzero(top == 0)[0]
        self.pads["palm"] = on[(r[on] @ palm > np.quantile(r[on] @ palm, 0.6)) & (r[on] @ along > 0.015)]
        tip = self.pads["index", 2]
        end = unit(body.R0["index_03_" + s][:, 1])
        reach = r[tip] @ end
        self.pad = tip[np.abs(reach - np.quantile(reach, 0.45)) < 0.006]

    def places(self, D, wrist):
        """Where the bones are, with the wrist at `wrist` and every bone turned by D."""
        p = np.zeros((len(self.bones), 3))
        p[0] = wrist
        for i in range(1, len(self.bones)):
            u = self.up[i]
            p[i] = p[u] + D[u] @ (self.rest[i] - self.rest[u])
        return p

    def shape(self, D, wrist, on=slice(None)):
        p, v, w = self.places(D, wrist), self.v[on], self.w[on]
        return np.einsum("nb,nbi->ni", w, np.einsum("bij,nbj->nbi", D, v[:, None] - self.rest[None]) + p[None])


class Fit:
    """One hand on one weapon. `solids` is all it must stay out of."""

    def __init__(self, hand, solids, start, trigger=None, arms=()):
        """arms: where the forearm points when the weapon is held in different ways, seen from the weapon."""
        self.h, self.solids, self.trigger, self.arms = hand, solids, trigger, np.reshape(arms, (-1, 3))
        self.wrist0 = np.asarray(start[0], float)
        self.D0 = np.stack([start[1][n] for n in hand.bones])
        rng = np.random.default_rng(1)
        # Every part of the hand has its say, the fingers most.
        top = hand.w.argmax(1)
        keep = [rng.permutation(np.nonzero(top == b)[0])[:260 if b == 0 else 70] for b in range(len(hand.bones))]
        self.on = np.unique(np.concatenate(keep + [np.concatenate(list(hand.pads.values()))]))
        back = np.full(len(hand.v), -1)
        back[self.on] = np.arange(len(self.on))
        self.pads = {k: back[v] for k, v in hand.pads.items()}
        self.pad = back[hand.pad]
        d = [self.D0[14] @ unit(hand.rest[15] - hand.rest[14]), self.D0[13] @ unit(hand.rest[14] - hand.rest[13])]
        bend = np.cross(d[1], d[0])
        self.thumb = self.D0[14].T @ unit(bend) if np.linalg.norm(bend) > 0.05 else hand.along
        self.closes = 1 if np.cross(hand.across, hand.along) @ hand.palm > 0 else -1

    def pose(self, x):
        """x: wrist (3, cm), turn of the hand (3), then per finger bend, aside, bend, bend, and for the thumb a free turn and two bends. Turns in tenths of a radian."""
        h, deg = self.h, np.degrees(0.1)
        T = lambda v: turn(v, np.linalg.norm(v) * deg) if np.linalg.norm(v) > 1e-9 else np.eye(3)
        A = T(x[3:6])
        D = [A @ self.D0[0]]
        for k in range(5):
            own = [self.D0[0].T @ self.D0[1 + 3 * k], self.D0[1 + 3 * k].T @ self.D0[2 + 3 * k], self.D0[2 + 3 * k].T @ self.D0[3 + 3 * k]]
            if k < 4:
                q = x[6 + 4 * k:10 + 4 * k]
                more = [turn(h.palm, q[1] * deg) @ turn(h.across, self.closes * q[0] * deg), turn(h.across, self.closes * q[2] * deg), turn(h.across, self.closes * q[3] * deg)]
            else:
                q = x[22:27]
                more = [T(q[:3]), turn(self.thumb, q[3] * deg), turn(self.thumb, q[4] * deg)]
            last = D[0]
            for o, m in zip(own, more):
                last = last @ o @ m
                D.append(last)
        return np.stack(D), self.wrist0 + x[:3] * 0.01

    def distance(self, p):
        return np.min([s(p) for s in self.solids], 0)

    def cost(self, x):
        D, wrist = self.pose(x)
        p = self.h.shape(D, wrist, self.on)
        d = self.distance(p)
        r = [np.maximum(-d - SOFT, 0) * 1000 * 0.9]
        rest = lambda q, much, far: much * np.minimum(max(np.sort(d[q])[:max(len(q) // 5, 3)].mean() + 0.0006, 0) * 1000, far)
        for f in ALL:
            for i, much in enumerate((0.25, 0.6, 0.8)):
                if self.trigger is not None and f == "index":
                    continue
                r.append([rest(self.pads[f, i], much * (0.7 if f == "thumb" else 1), 14)])
        r.append([rest(self.pads["palm"], 1.5, 20)])
        if self.trigger is not None:
            r.append((p[self.pad].mean(0) - self.trigger) * 1000 * np.array([0.5, 0.7, 1.4]))
        calm = np.concatenate([np.full(3, 1.2), np.full(3, 0.7), np.tile([0.25, 1.1, 0.25, 0.35], 4), [0.5, 0.5, 0.5, 0.35, 0.35]])
        if self.trigger is not None:
            calm[6:10] = 0.12, 0.5, 0.12, 0.2
        r.append(x * calm)
        # A joint does not bend backwards, nor further than it can.
        flex = []
        for along, aside in self.wrists(D[0]):
            flex += [0.13 * max(along - 50, 0), 0.13 * max(abs(aside) - 25, 0)]
        for k in range(4):
            u = [D[3 * k + i] @ e for i, e in ((1, unit(self.h.rest[3 * k + 2] - self.h.rest[3 * k + 1])), (2, unit(self.h.rest[3 * k + 3] - self.h.rest[3 * k + 2])), (3, unit(self.h.b.R0[self.h.bones[3 * k + 3]][:, 1])))]
            ax = D[3 * k + 1] @ self.h.across * self.closes
            for a, b, most in ((u[0], u[1], 112), (u[1], u[2], 78)):
                ang = np.degrees(np.arctan2(np.cross(a, b) @ ax, a @ b))
                flex.append(max(ang - most, 0) * 0.3 + max(-4 - ang, 0) * 0.3)
        r.append(flex)
        return np.concatenate([np.ravel(q) for q in r])

    def wrists(self, H):
        """How far the wrist is bent in all, and how far of that to the side, for every way to hold the weapon."""
        a = self.arms @ H
        side = unit(self.h.across - self.h.along * (self.h.across @ self.h.along))
        return np.degrees(np.stack([np.arccos(np.clip(a @ self.h.along, -1, 1)), np.arcsin(np.clip(a @ side, -1, 1))], 1))

    def solve(self, rounds=40):
        def slopes(x):
            return np.stack([(self.cost(x + e) - self.cost(x - e)) / 0.06 for e in np.eye(len(x)) * 0.03], 1)
        # Once from the hold as it is, and once from a hand a little off the weapon and half open, which cannot get caught inside it.
        open_ = np.zeros(27)
        open_[:3] = -self.D0[0] @ self.h.palm * 1.2
        open_[6:22] = np.tile([-1.5, 0, -2, -1], 4)
        open_[25:] = -1
        best = min((least_squares(self.cost, x, jac=slopes, max_nfev=rounds) for x in (np.zeros(27), open_)), key=lambda r: r.cost)
        self.x = best.x
        return self.done(self.x)

    def done(self, x):
        D, wrist = self.pose(x)
        return wrist, {n: D[i] for i, n in enumerate(self.h.bones)}

    def report(self, x_or_hold):
        wrist, D = x_or_hold
        p = self.h.shape(np.stack([D[n] for n in self.h.bones]), wrist)
        d = self.distance(p)
        top = self.h.w.argmax(1)
        per = {self.h.bones[b][:-2]: round(-1000 * float(d[top == b].min()), 1) for b in range(16)}
        deep = {k: v for k, v in per.items() if v > 2.5}
        touch = {k if isinstance(k, str) else f"{k[0]}{k[1] + 1}": round(1000 * float(np.sort(d[q])[:max(len(q) // 5, 3)].mean()), 1) for k, q in self.h.pads.items()}
        off = None if self.trigger is None else np.round(1000 * (p[self.h.pad].mean(0) - self.trigger), 1)
        return deep, touch, off


def closed(body, path, hold, start, kind, arms, cache=os.path.join(HERE, "build", "holds"), tell=False, trigger=True):
    """Both hands of a Hunter on a weapon. start: the holds as grasp() gives them. arms: see Fit, for each side. trigger: whether the first finger is on it.
    Kept in `cache`, as it takes a while."""
    v, f = mesh(path)
    gun = os.path.basename(path)[:-4]
    sides = "rl" if kind in ("long", "pistol") else "r"
    hands = {s: Hand(body, s) for s in sides}
    key = hashlib.sha1(open(__file__, "rb").read())
    for a in (v, *(q for s in sides for q in (hands[s].v, hands[s].w, start[s][0], *start[s][1].values(), arms[s]))):
        key.update(np.round(np.asarray(a, float), 5).tobytes())
    kept = os.path.join(cache, f"hands-{key.hexdigest()[:20]}.npz")
    if os.path.exists(kept) and not tell:
        q = np.load(kept)
        return {s: (q[s + "-wrist"], dict(zip(hands[s].bones, q[s]))) for s in sides}
    os.makedirs(cache, exist_ok=True)
    out, fits = {}, {}
    for s in sides:
        hand = hands[s]
        middle = np.round(hold.hand(s)["middle"][0][0], 3)  # The same for every Hunter.
        solids = [Solid.kept(v, f, middle, os.path.join(cache, f"{gun}-{s}.npz"))]
        if s == "l" and kind == "pistol":  # The left hand closes round the right one.
            D = np.stack([out["r"][1][n] for n in hands["r"].bones])
            solids.append(Solid(hands["r"].shape(D, out["r"][0]), hands["r"].f, middle, fine=0.004, clean=True))
        press = hold.trigger() if trigger and s == "r" and kind in ("long", "pistol") else None
        fits[s] = Fit(hand, solids, start[s], press, arms[s])
        out[s] = fits[s].solve()
    np.savez(kept, **{s: np.stack(list(out[s][1].values())) for s in sides}, **{s + "-wrist": out[s][0] for s in sides})
    return (out, fits) if tell else out
