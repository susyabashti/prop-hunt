"""Close a Hunter's own hands on a weapon. hands.py says how each weapon is held; here that hold is fitted to the size and the gloves of one Hunter:
nothing sinks into the metal, the palm and the pads of the fingers rest on it, and the first finger of the right hand lies on the trigger."""
import hashlib
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import bpy  # noqa: F401  first, mathutils comes with it
from mathutils.bvhtree import BVHTree
from scipy.ndimage import distance_transform_edt, label, map_coordinates, maximum_position
from scipy.optimize import least_squares

import gltf
from body import FINGERS, SIDES, joints, spin, turn, unit

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SOFT = 0.0012  # Skin and leather give this much.
ALL = (*FINGERS, "thumb")
APART = 14, 12, 12, 24  # Two fingers side by side bend about as much: how many degrees more or less, at each of their joints and in all.
WRIST = 0.3  # What a degree costs that a wrist bends too far. Too little, and the palm turns the hand off the arm to lie better on the weapon.
EASY = (18, 34, 14), (26, 38, 17), (34, 41, 19), (42, 42, 20)  # A hand that closes round a handguard by itself: degrees at the joints of each finger.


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
    """Distance to a closed shape in metres, below zero inside it, on a grid that goes a little beyond it."""

    def __init__(self, v, f, fine=0.0025, clean=False):
        """clean: one skin without overlaps, whose own direction tells in from out."""
        tree = BVHTree.FromPolygons(v.tolist(), f.tolist())
        self.at, self.fine = v.min(0) - 0.03, fine
        half = np.ceil((v.max(0) + 0.03 - self.at) / fine / 2).astype(int) + 1
        size = 2 * half - 1

        def far(p):
            q = [tree.find_nearest(o) for o in p]
            d = np.array([o[3] for o in q])
            if clean:
                d[((p - np.array([o[0] for o in q])) * np.array([o[1] for o in q])).sum(1) < 0] *= -1
            return d
        rough = np.stack(np.meshgrid(*[np.arange(n) * 2 * fine for n in half], indexing="ij"), -1).reshape(-1, 3) + self.at
        full = far(rough).reshape(half)
        # Between those, and exactly wherever a finger could touch.
        full = map_coordinates(full, np.stack(np.meshgrid(*[np.arange(n) / 2 for n in size], indexing="ij")).reshape(3, -1), order=1).reshape(size)
        at = np.argwhere(np.abs(full) < 0.012)
        full[tuple(at.T)] = far(at * fine + self.at)
        if not clean:  # Nobody gets from the outside to the inside without coming close to the skin, so one point tells for all that hang together.
            skin = full < 0.6 * fine
            at = np.argwhere(skin)
            sign = np.ones(size)
            sign[tuple(at.T)] = np.where(winding(at * fine + self.at, v[f]) > 0.5, -1, 1)
            room, many = label(~skin)
            deepest = np.array(maximum_position(full, room, np.arange(1, many + 1)))
            sign[~skin] = np.where(winding(deepest * fine + self.at, v[f]) > 0.5, -1, 1)[room[~skin] - 1]
            full *= sign
            # A hollow is as good as metal if no fingertip gets in, or one that starts in there finds no way out.
            rooms = label(full > 0.004)[0]
            shut = rooms != rooms[0, 0, 0]
            reach = 0.004 - distance_transform_edt(shut) * fine
            full = np.where(shut & (reach < full - 0.002), reach, full)
        self.d = full.astype(np.float32)

    @classmethod
    def kept(cls, v, f, path):
        """From an earlier run, if that was the same shape."""
        if os.path.exists(path):
            q = np.load(path)
            if q["v"].shape == v.shape and np.allclose(q["v"], v):
                old = cls.__new__(cls)
                old.d, old.at, old.fine = q["d"], q["at"], float(q["fine"])
                return old
        new = cls(v, f)
        np.savez(path, d=new.d, at=new.at, fine=new.fine, v=v)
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
        names = [g["nodes"][j]["name"] for j in g["skins"][0]["joints"]]
        mine = np.array([self.bones.index(n) if n in self.bones else -1 for n in names])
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
        self.fore = unit(P["hand_" + s] - P["lowerarm_" + s])
        self.nail = unit(body.R0["thumb_03_" + s][:, 1])  # Where the end of the thumb points.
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

    def bends(self, D):
        """How far each finger is bent at its three joints, in degrees: first to little finger."""
        out, R0, closes = [], self.b.R0, 1 if np.cross(self.across, self.along) @ self.palm > 0 else -1
        for k in range(4):
            own = [unit(self.rest[3 * k + i + 1] - self.rest[3 * k + i]) for i in (1, 2)] + [unit(R0[self.bones[3 * k + 3]][:, 1])]
            u, ax = [D[0] @ own[0]] + [D[3 * k + i + 1] @ own[i] for i in range(3)], D[3 * k + 1] @ self.across * closes
            out.append([np.degrees(np.arctan2(np.cross(a, b) @ ax, a @ b)) for a, b in zip(u, u[1:])])
        return np.array(out)

    def shape(self, D, wrist, on=slice(None)):
        p, v, w = self.places(D, wrist), self.v[on], self.w[on]
        return np.einsum("nb,nbi->ni", w, np.einsum("bij,nbj->nbi", D, v[:, None] - self.rest[None]) + p[None])


class Fit:
    """One hand on one weapon. `solids` is all it must stay out of."""

    def __init__(self, hand, solids, start, trigger=None, arms=(), easy=False, clear=None):
        """arms: how the forearm is turned when the weapon is held in different ways, seen from the weapon. easy: the fingers of `start` do not count, it begins with EASY.
        clear: the hand stays in front of this place along the weapon, where parts of it move."""
        self.h, self.solids, self.trigger, self.arms = hand, solids, trigger, np.reshape(arms, (-1, 3, 3))
        self.clear = clear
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
        if easy:
            spread = lambda k: unit(hand.rest[3 * k + 2] - hand.rest[3 * k + 1]) @ unit(np.cross(hand.palm, hand.along))
            for k, bent in enumerate(np.array(EASY) - hand.bends(np.stack([np.eye(3)] * len(hand.bones)))):
                # The model was made with its fingers apart. Closed, they lie side by side.
                last = self.D0[0] @ turn(hand.palm, -0.7 * np.degrees(np.arcsin(spread(k)) - np.arcsin(spread(1))))
                for i, a in enumerate(bent):
                    last = self.D0[1 + 3 * k + i] = last @ turn(hand.across, self.closes * a)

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
        deep = np.maximum(-d - SOFT, 0) * 1000
        r = [deep * (0.9 + 0.4 * deep)]
        rest = lambda q, much, far: much * np.minimum(max(np.sort(d[q])[:max(len(q) // 5, 3)].mean() + 0.0006, 0) * 1000, far)
        for f in ALL:
            for i, much in enumerate((0.25, 0.6, 0.8)):
                if self.trigger is not None and f == "index":
                    continue
                r.append([rest(self.pads[f, i], *((0.7 * much, 35) if f == "thumb" else (much, 14)))])
        r.append([rest(self.pads["palm"], 1.5, 20)])
        if self.trigger is not None:
            r.append((p[self.pad].mean(0) - self.trigger) * 1000 * np.array([0.5, 0.7, 1.4]))
        calm = np.concatenate([np.full(3, 1.2), np.full(3, 0.7), np.tile([0.25, 1.1, 0.25, 0.35], 4), [0.5, 0.5, 0.5, 0.35, 0.35]])
        if self.trigger is not None:
            calm[6:10] = 0.12, 0.5, 0.12, 0.2
        elif self.h.s == "r":  # The first finger stays straight above the trigger, and the hand where the grip is.
            calm[:3], calm[6:10] = 2.4, (0.8, 1.5, 0.9, 0.9)
        r.append(x * calm)
        # A joint does not bend backwards, nor further than it can.
        flex = []
        for along, aside, round_ in self.wrists(D[0]):
            flex += [WRIST * max(along - 40, 0), WRIST * max(abs(aside) - 20, 0), WRIST * max(abs(round_) - 60, 0)]
        # A thumb lies beside the hand or closes against the fingers. Further off it stands up in the air like a broken one.
        ahead = D[0] @ self.h.along
        for u, most in ((D[14] @ unit(self.h.rest[15] - self.h.rest[14]), 42), (D[15] @ self.h.nail, 36)):
            flex.append(0.4 * max(np.degrees(np.arccos(np.clip(u @ ahead, -1, 1))) - most, 0))
        bent = self.h.bends(D)
        for mcp, pip, dip in bent:
            flex += [0.3 * (max(a - most, 0) + max(-4 - a, 0)) for a, most in ((pip, 112), (dip, 78))]
            flex.append(0.15 * max(dip - 0.8 * pip - 14, 0))  # The last joint follows the one before it.
            flex.append(0.25 * max(-20 - mcp, 0))  # Nor does a knuckle bend far towards the back of the hand.
        # Fingers share their tendons: one alone does not fold away beside its neighbours. The first one of the right hand goes its own way, to the trigger.
        for a, b in zip(bent, bent[1:]) if self.h.s == "l" else zip(bent[1:], bent[2:]):
            flex += [0.35 * max(abs(d) - most, 0) for d, most in zip((*(b - a), (b - a).sum()), APART)]
        tips = [p[self.pads[f, 2]].mean(0) for f in FINGERS][self.h.s == "r":]
        flex += [0.5 * max(1000 * np.linalg.norm(b - a) - 38, 0) for a, b in zip(tips, tips[1:])]  # And they end beside each other.
        r.append(flex)
        if self.clear is not None:
            r.append([1.0 * max(self.clear - p[self.pads[f, i], 2].min(), 0) * 1000 for f in ("thumb", "index") for i in (1, 2)])
        return np.concatenate([np.ravel(q) for q in r])

    def wrists(self, H):
        """How far the wrist is bent in all, how far of that to the side, and how far the hand is turned about the forearm (see Body.twisted), for every way to hold
        the weapon."""
        if not len(self.arms):
            return np.zeros((0, 3))
        axis = self.h.fore
        a = (self.arms @ axis) @ H
        side = unit(self.h.across - self.h.along * (self.h.across @ self.h.along))
        return np.degrees(np.stack([np.arccos(np.clip(a @ self.h.along, -1, 1)), np.arcsin(np.clip(a @ side, -1, 1)),
                                    [SIDES[self.h.s] * joints.twist(F.T @ H, axis) for F in self.arms]], 1))

    def touching(self):
        """How far the hand has to go back, in cm, until its palm rests on the weapon."""
        palm, back = self.h.shape(self.D0, self.wrist0, self.h.pads["palm"]), -self.D0[0] @ self.h.palm
        steps = np.arange(-5, 3, 0.2)
        inside = [self.distance(palm + back * o * 0.01).min() < 0 for o in steps]
        return steps[len(steps) - inside[::-1].index(True) - 1] + 0.2 if any(inside) else 0

    def solve(self, rounds=40):
        def slopes(x):
            return np.stack([(self.cost(x + e) - self.cost(x - e)) / 0.06 for e in np.eye(len(x)) * 0.03], 1)
        def from_(off, much):
            """A hand `off` cm from the weapon and more open by `much`, which cannot get caught inside it."""
            x = np.zeros(27)
            x[:3] = -self.D0[0] @ self.h.palm * off
            x[6:22] = np.tile([-1.5 * much, 0, -2 * much, -1 * much], 4)
            x[25:] = -much
            return x
        off = self.touching() if self.trigger is None else 0
        first = [least_squares(self.cost, x, jac=slopes, max_nfev=12) for x in (np.zeros(27), from_(1.2, 1), from_(2.8, 2.2), from_(off + 0.3, 1), from_(off + 0.3, 2.2))]
        best = min((least_squares(self.cost, r.x, jac=slopes, max_nfev=rounds) for r in sorted(first, key=lambda r: r.cost)[:2]), key=lambda r: r.cost)
        for _ in range(4):  # What had no say and went in gets one.
            D, wrist = self.pose(best.x)
            d = self.distance(self.h.shape(D, wrist))
            deep = np.setdiff1d(np.nonzero(d < -0.0018)[0], self.on)
            if not len(deep):
                break
            self.on = np.concatenate([self.on, deep])
            best = least_squares(self.cost, best.x, jac=slopes, max_nfev=rounds)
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


def closed(body, path, hold, start, kind, arms, cache=os.path.join(HERE, "build", "holds"), tell=False, trigger=True, clear=None):
    """Both hands of a Hunter on a weapon, or the one that is in `start`. start: the holds as grasp() gives them. arms: see Fit, for each side. trigger: whether the first finger is on it. clear: see Fit, for the left hand.
    Kept in `cache`, as it takes a while."""
    v, f = mesh(path)
    gun = os.path.basename(path)[:-4]
    sides = [s for s in ("rl" if kind in ("long", "pistol") else "r") if s in start]
    hands = {s: Hand(body, s) for s in sides}
    key = hashlib.sha1(open(__file__, "rb").read())
    for a in (v, *(q for s in sides for q in (hands[s].v, hands[s].w, start[s][0], *start[s][1].values(), arms[s]))):
        key.update(np.round(np.asarray(a, float), 5).tobytes())
    key.update(str(clear).encode())
    kept = os.path.join(cache, f"hands-{key.hexdigest()[:20]}.npz")
    if os.path.exists(kept) and not tell:
        q = np.load(kept)
        return {s: (q[s + "-wrist"], dict(zip(hands[s].bones, q[s]))) for s in sides}
    os.makedirs(cache, exist_ok=True)
    out, fits = {}, {}
    for s in sides:
        hand = hands[s]
        solids = [Solid.kept(v, f, os.path.join(cache, f"{gun}.npz"))]
        if s == "l" and kind == "pistol":  # The left hand closes round the right one.
            D = np.stack([out["r"][1][n] for n in hands["r"].bones])
            solids.append(Solid(hands["r"].shape(D, out["r"][0]), hands["r"].f, fine=0.004, clean=True))
        press = hold.trigger() if trigger and s == "r" and kind in ("long", "pistol") else None
        fits[s] = Fit(hand, solids, start[s], press, arms[s], easy=s == "l" and kind == "long", clear=clear if s == "l" else None)
        out[s] = fits[s].solve()
    np.savez(kept, **{s: np.stack(list(out[s][1].values())) for s in sides}, **{s + "-wrist": out[s][0] for s in sides})
    return (out, fits) if tell else out


def around(hand, solid, start, cache=os.path.join(HERE, "build", "holds")):
    """The same for one hand round one loose thing, such as a magazine on its way to the weapon."""
    key = hashlib.sha1(open(__file__, "rb").read())
    for a in (solid.d, solid.at, hand.v, hand.w, start[0], *start[1].values()):
        key.update(np.round(np.asarray(a, float), 4).tobytes())
    kept = os.path.join(cache, f"around-{key.hexdigest()[:20]}.npz")
    if not os.path.exists(kept):
        os.makedirs(cache, exist_ok=True)
        wrist, D = Fit(hand, [solid], start).solve()
        np.savez(kept, wrist=wrist, D=np.stack([D[n] for n in hand.bones]))
    q = np.load(kept)
    return q["wrist"], dict(zip(hand.bones, q["D"]))
