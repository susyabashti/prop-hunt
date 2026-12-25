"""Close a hand round a thing, the way a person would.

A hold is found by moving the whole hand at once, the wrist, the palm and every joint, until
  - no part of the glove is inside the weapon, or inside another finger
  - the palm, the web of the thumb and the pads of all fingers lie on the weapon
  - the fingertips that have a job (the trigger) are where they should be
  - and the hand is still as relaxed as all that allows.
That is one least-squares problem over 29 numbers. Millimetres, in the weapon's own axes.
roster/holds.py explains what a hold can ask for.
"""
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, label, map_coordinates
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from hands import base
from hands.base import FINGERS, LINKS, unit

T1, T2, T3 = LINKS["thumb"][:3]
CURL = {f: LINKS[f][1:4] for f in FINGERS[1:]}
# every number the search may change: (joint, 0 flex, 1 spread, 2 twist)
TURNS = [(T1, 0), (T1, 1), (T1, 2), (T2, 0), (T3, 0)] + [(j, k) for f in FINGERS[1:] for j, k in ((CURL[f][0], 0), (CURL[f][0], 1), (CURL[f][1], 0), (CURL[f][2], 0))] \
    + [(LINKS["ring"][0], 0), (LINKS["pinky"][0], 0)]
LOW = np.array([-20, -45, -15, -5, -8] + [-12, -14, 0, -2] * 4 + [0, 0], float)
HIGH = np.array([45, 20, 40, 50, 70] + [92, 14, 108, 72] * 4 + [9, 14], float)
RELAXED = np.array([10, -15, 10, 18, 24] + [42, 0, 52, 28, 46, 0, 56, 30, 48, 0, 58, 30, 50, 0, 56, 30] + [3, 6], float)
EASY = np.array([14, 14, 12, 12, 14] + [30, 5, 30, 22] * 4 + [4, 6], float)  # how far a joint goes before it feels forced
STEP = np.concatenate([np.full(3, .05), np.full(3 + len(TURNS), .1)])  # for the slopes
WEB = np.array([-42, -19, 75.0])  # the skin between thumb and index finger
RADIUS = {"thumb": (13.0, 11.0, 10.5), "index": (10.6, 9.6, 8.8), "middle": (10.6, 9.6, 8.8), "ring": (10.2, 9.2, 8.5), "pinky": (9.4, 8.4, 7.8)}


class Field:
    """Signed distance to a closed shape made of many overlapping parts, in a box. Gaps narrower than `seal` count as closed,
    so nobody can put a finger into a magazine well."""
    def __init__(self, triangles, middle, reach=(95, 135, 135), step=1.0, seal=5.0):
        self.lo, self.step = np.asarray(middle, float) - reach, step
        n = np.round(2 * np.asarray(reach) / step).astype(int) + 1
        near = ((triangles.max(1) >= self.lo) & (triangles.min(1) <= self.lo + n * step)).all(1)
        on = np.zeros(n, bool)
        i = np.floor((scatter(triangles[near], step * .45) - self.lo) / step + .5).astype(int)
        i = i[((i >= 0) & (i < n)).all(1)]
        on[tuple(i.T)] = True
        gap = distance_transform_edt(~on).astype(np.float32) * step
        parts, _ = label(gap > seal / 2)
        open_ = np.isin(parts, [k for k in np.unique(np.concatenate([parts[0].ravel(), parts[-1].ravel()])) if k])
        air = distance_transform_edt(~open_).astype(np.float32) * step <= seal / 2
        d = np.where(air, distance_transform_edt(air) - .5, .5 - distance_transform_edt(~air)) * step
        self.d = gaussian_filter(d.astype(np.float32), .6)

    def __call__(self, p):
        q = (p - self.lo) / self.step
        return map_coordinates(self.d, q.reshape(-1, 3).T, order=1, mode="nearest").reshape(p.shape[:-1])


def scatter(tri, gap):
    """Points all over triangles, never further apart than gap."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    n = np.ceil(np.maximum(np.maximum(np.linalg.norm(b - a, axis=1), np.linalg.norm(c - a, axis=1)), np.linalg.norm(c - b, axis=1)) / gap).astype(int).clip(1)
    out = []
    for k in np.unique(n):
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        keep = i + j <= k
        u, v = i[keep] / k, j[keep] / k
        t = n == k
        for s in range(0, t.sum(), 4000):
            A, B, C = (q[t][s:s + 4000] for q in (a, b, c))
            out.append((A[:, None] + (B - A)[:, None] * u[:, None] + (C - A)[:, None] * v[:, None]).reshape(-1, 3))
    return np.concatenate(out)


class Hand:
    """A gloved hand that can be posed many times at once."""
    def __init__(self, side, joints, glove, points=1000):
        s = self.s = 1 if side == "left" else -1
        self.side = side
        v, n, f = glove["v"], glove["n"], glove["f"]
        if s < 0:
            v, n, f = v * [-1, 1, 1], n * [-1, 1, 1], f[:, [0, 2, 1]]
        self.joints = []
        for j in joints:
            fr = j.frame.copy()
            if s < 0:
                fr = fr * np.array([[-1], [1], [1]]) * np.array([[-1, 1, 1]])
            self.joints.append(base.Joint(j.name, j.parent, j.pos * [s, 1, 1], fr))
        self.names = [j.name for j in self.joints]
        self.full = dict(v=v, n=n, f=f, w=glove["w"])
        self.back = np.linalg.inv(np.stack([base.rest(self.joints)[k] for k in self.names]))
        # points spread evenly over the glove, up to the wrist
        on = np.flatnonzero(v[:, 2] > 2)
        pick = [on[0]]
        far = np.full(len(on), np.inf)
        for _ in range(points - 1):
            far = np.minimum(far, np.linalg.norm(v[on] - v[pick[-1]], axis=1))
            pick.append(on[far.argmax()])
        self.pick = np.array(pick)
        self.v, self.w = v[self.pick], glove["w"][self.pick]
        # how much further out the skin of the broadest or the slimmest hand is at each point
        self.swell = glove.get("breadth", 0) * np.abs((glove["broad"][self.pick] * glove["n"][self.pick]).sum(1)) if "broad" in glove else 0.0
        self.top = np.argsort(-self.w, 1)[:, :4]
        self.share = np.take_along_axis(self.w, self.top, 1)
        self.share /= self.share.sum(1, keepdims=True)
        own = np.array(self.names)[self.w.argmax(1)]
        frames = {j.name: j.frame for j in self.joints}
        inner = np.array([-(n[i] @ frames[o][:, 1]) for i, o in zip(self.pick, own)])  # 1 where it looks out of the palm
        self.patches = {}
        for g in FINGERS:
            for j, part in zip(LINKS[g][0 if g == "thumb" else 1:-1], ("root", "middle", "tip")):
                self.patches[f"{g}-{part}"] = np.flatnonzero((own == j) & (inner > .55))
        x, z = self.v[:, 0] * s, self.v[:, 2]
        palm = np.array([o == "wrist" or o.endswith("finger-metacarpal") for o in own]) & (inner > .5)
        for name, on in (("heel", (z < 48) & (x > 2)), ("hollow", (z >= 40) & (z < 72) & (x > -14)), ("knuckles", z >= 72)):
            self.patches[name] = np.flatnonzero(palm & on)
        self.patches["web"] = cKDTree(self.v).query(WEB * [s, 1, 1], 14)[1]

    def angles(self, x):
        """The turns of a set of numbers as {joint: (flex, spread, twist)}, written for a left hand."""
        out = {}
        for (j, k), a in zip(TURNS, x[6:]):
            out.setdefault(j, [0, 0, 0])[k] = float(a)
        return {k: tuple(v) for k, v in out.items()}

    def bones(self, X):
        """Matrices (B, joints, 4, 4) of the bones in weapon space for B sets of numbers."""
        B = len(X)
        flex = {}
        for i, (j, k) in enumerate(TURNS):
            flex.setdefault(j, np.zeros((B, 3)))[:, k] = X[:, 6 + i] * (1 if k == 0 else self.s)
        by, out = {j.name: j for j in self.joints}, {}
        root = np.zeros((B, 4, 4)); root[:, 3, 3] = 1
        root[:, :3, :3], root[:, :3, 3] = self.start @ Rotation.from_rotvec(X[:, 3:6] * .01).as_matrix(), X[:, :3]
        for j in self.joints:
            if j.parent is None:
                out[j.name] = root
                continue
            p = by[j.parent]
            R = np.zeros((B, 4, 4)); R[:, 3, 3] = 1
            L = p.frame.T @ j.frame
            R[:, :3, :3] = L @ Rotation.from_euler("YXZ", flex[j.name][:, [1, 0, 2]], degrees=True).as_matrix() if j.name in flex else L
            R[:, :3, 3] = p.frame.T @ (j.pos - p.pos)
            out[j.name] = out[j.parent] @ R
        return np.stack([out[k] for k in self.names], 1)

    def skin(self, P):
        M = (P @ self.back)[:, :, :3]                       # B, J, 3, 4
        v = np.concatenate([self.v, np.ones((len(self.v), 1))], 1)
        out = np.zeros((len(P), len(v), 3))
        for k in range(4):
            out += np.einsum("bvij,vj->bvi", M[:, self.top[:, k]], v) * self.share[None, :, k, None]
        return out

    def shape(self, hold):
        """The whole glove in a solved hold, in weapon space."""
        turned = {k: (a[0], a[1] * self.s, a[2] * self.s) for k, a in hold["angles"].items()}
        v, n = base.deform(self.full, self.joints, turned)
        R = Rotation.from_quat(hold["rotation"]).as_matrix()
        return v @ R.T + np.array(hold["position"]) * 1000, n @ R.T


def frame(palm, fingers):
    """Rotation of a hand from the way its palm faces and the way straight fingers would point."""
    y = -unit(np.array(palm, float))
    z = np.array(fingers, float)
    z = unit(z - y * (z @ y))
    return np.stack([np.cross(y, z), y, z], 1)


def bones_apart(a0, a1, b0, b1):
    """Shortest distance between many pairs of line pieces."""
    u, v, w = a1 - a0, b1 - b0, a0 - b0
    a, b, c, d, e = (u * u).sum(-1), (u * v).sum(-1), (v * v).sum(-1), (u * w).sum(-1), (v * w).sum(-1)
    s = np.clip((b * e - c * d) / np.maximum(a * c - b * b, 1e-6), 0, 1)
    t = np.clip((b * s + e) / np.maximum(c, 1e-6), 0, 1)
    s = np.clip((b * t - d) / np.maximum(a, 1e-6), 0, 1)
    return np.linalg.norm(w + s[..., None] * u - t[..., None] * v, axis=-1)


PAIRS = [((f, i), (g, k)) for a, f in enumerate(FINGERS) for g in FINGERS[a + 1:] for i in range(3) for k in range(3)
         if not (f == "thumb" and i == 0) and not (f != "thumb" and i == 0 and k == 0)]


def links(finger):
    """The three joints of a finger that bend."""
    return LINKS[finger][:3] if finger == "thumb" else LINKS[finger][1:4]


def numbers(finger):
    """Where the bends of a finger sit in TURNS: a thumb has flex, spread and twist first, then its two bends."""
    return [i for i, (j, k) in enumerate(TURNS) if j in links(finger) and (finger == "thumb" or k == 0)]


class Grasp:
    """field: the thing to hold. want: what this hold asks for. elbow: where the arm comes from."""
    def __init__(self, hand, field, want, sockets, elbow=None):
        self.hand, self.field, self.elbow = hand, field, elbow
        self.at = {j: i for i, j in enumerate(hand.names)}
        self.touch = {**dict.fromkeys(hand.patches, 1.0), "thumb-root": .5, "heel": .5, "hollow": .7, "web": .6, **want.get("touch", {})}
        self.like, self.easy = RELAXED.copy(), EASY.copy()
        for f, bend in want.get("pose", {}).items():
            self.like[numbers(f)] = bend
        for f in want.get("stiff", ()):
            self.easy[numbers(f)] = 1.0
        self.free, self.roam = np.radians(want.get("free", 16)), 30
        self.goals = []
        for name, g in want.get("goals", {}).items():
            finger, _, part = name.partition("-")
            if finger == "web":
                joint, pad = "wrist", WEB
            else:
                joint, pad = links(finger)[("root", "middle", "tip").index(part or "tip")], (0, 0, 10) if part else (0, -9, 13)
            self.goals.append((self.at[joint], np.array(g.get("pad", pad), float) * [hand.s, 1, 1], sockets[g["to"]] + np.array(g.get("shift", (0, 0, 0)), float),
                               g.get("within", 1.0), *(unit(np.array(g[k], float)) if k in g else None for k in ("facing", "along"))))
        self.capsules = {}
        for f in FINGERS:
            for i, j in enumerate(links(f)):
                end = LINKS[f][LINKS[f].index(j) + 1]
                self.capsules[f, i] = (self.at[j], self.at.get(end, self.at[j]), np.array([0, 0, 15.0 if i == 2 else 0]), RADIUS[f][i])
        self.firm = 1.0
        only = want.get("only")
        self.move = np.ones(len(STEP), bool)      # the numbers that may change
        if only:
            self.move[:] = False
            self.move[[6 + i for i, (j, k) in enumerate(TURNS) if j in links(only)]] = True

    def residuals(self, X):
        h, P, B = self.hand, self.hand.bones(X), len(X)
        out = []
        if self.firm:
            d = self.field(h.skin(P))
            out.append(2.2 * self.firm * np.minimum(0, d + .7))               # leather gives way by less than a millimetre
            if self.firm == 1:
                out.append(4 * np.minimum(0, d - h.swell + 2.4))              # and by little more on the broadest and the slimmest hand
            for k, w in self.touch.items():
                if w:
                    q = d[:, h.patches[k]]
                    near = np.sort(q, 1)[:, :max(3, q.shape[1] // 3)].mean(1)
                    out.append((w * 1.3 * np.where(near > 0, near / (1 + np.abs(near) / 14), 0))[:, None])
        a = X[:, 6:]
        for j, pad, target, within, facing, along in self.goals:
            M = P[:, j]
            out.append((np.einsum("bij,j->bi", M[:, :3, :3], pad) + M[:, :3, 3] - target) / within * 2)
            if facing is not None:
                out.append((1 + M[:, :3, 1] @ facing)[:, None] * (6 if within < 2 else 2.5))
            if along is not None:
                out.append((1 - M[:, :3, 2] @ along)[:, None] * 8)
        ends = {k: (P[:, i, :3, 3], (P[:, n] @ np.append(tip, 1))[:, :3], r) for k, (i, n, tip, r) in self.capsules.items()}
        A0, A1, B0, B1 = (np.stack([ends[p[s]][e] for p in PAIRS], 1) for s in (0, 1) for e in (0, 1))
        r = np.array([ends[p][2] + ends[q][2] for p, q in PAIRS])
        out.append(1.6 * np.minimum(0, bones_apart(A0, A1, B0, B1) - r + 2.6))
        out.append((a - self.like) / self.easy)
        out.append(2 * (np.minimum(0, a - LOW) + np.maximum(0, a - HIGH)))
        four = a[:, 5:21].reshape(B, 4, 4)
        out.append((four[:, :, 3] - .55 * four[:, :, 2]) / 16)                # the last joint follows the one before
        out.append((a[:, 4:5] - a[:, 3:4] - 4) / 9)                           # and the two joints of a thumb share the bend
        total = four[:, :, 0] + four[:, :, 2]
        out.append((total[:, 2:] - total[:, 1:-1]) / 18)                      # neighbours curl alike
        out.append((four[:, 1:, 1] - four[:, :-1, 1]) / 9)
        out.append(X[:, 3:6] * .01 / self.free)                               # stay near the way the hold is written
        out.append((X[:, :3] - self.place) / self.roam)
        if self.elbow is not None:                                            # a straight wrist
            fore = np.einsum("bij,bi->bj", P[:, 0, :3, :3], unit(self.elbow - X[:, :3]))  # in hand axes; straight is -z
            out.append(np.stack([fore[:, 0] / .55, np.where(fore[:, 1] > 0, fore[:, 1] / .8, fore[:, 1] / .55)], 1))
        return np.concatenate(out, 1)

    def start(self, turn, place, bend, stages, more=(0, 0, 0)):
        """Settle from one start. Returns (what is left over, the numbers, the turn they count from)."""
        self.hand.start, self.place = turn, place
        x = np.concatenate([place, more, bend])
        for self.firm in stages:
            x, r = self.settle(x)
        return r @ r, x, turn

    def solve(self, turn, spot, rest):
        """The best hold there is. turn, spot, rest: how the hand comes in, and which point of it goes to the spot."""
        rest = np.asarray(rest, float) * [self.hand.s, 1, 1]
        open_ = self.like.copy()
        open_[5:21] *= .55
        tries = []
        for way in (np.zeros(3), *np.eye(3), *-np.eye(3)):                    # come in a little differently each time
            R = turn @ Rotation.from_rotvec(way * np.radians(18)).as_matrix()
            tries += [self.start(R, spot - R @ rest, open_, stages) for stages in ((0, .15), (.15,))]  # reach for it first, or feel it from the start
            tries.append(self.start(turn, spot - turn @ (rest + way * 14), self.like, (.15,)))
        near = sorted(tries, key=lambda t: t[0])[:8]                          # go on with the promising ones
        tries = [self.start(R, x[:3], x[6:], (1,), x[3:6]) for _, x, R in near]
        for _, x, R in sorted(tries, key=lambda t: t[0])[:3]:                 # let some fingers go and close them again
            self.hand.start = R
            P = self.hand.bones(x[None])[0, 0]
            for fingers in (("thumb",), ("middle",), ("middle", "ring", "pinky")):
                bend = x[6:].copy()
                for f in fingers:
                    bend[numbers(f)] = self.like[numbers(f)]
                tries.append(self.start(P[:3, :3], P[:3, 3], bend, (.15, 1)))
        return min(tries, key=lambda t: t[0])

    def settle(self, x, rounds=70):
        """Walk downhill until nothing gets better (Levenberg and Marquardt's way)."""
        m = np.flatnonzero(self.move)
        steps, on, free = np.diag(STEP)[m], x[m], m >= 6
        reach = np.where(m < 3, 12, np.where(free, 18, 25))
        low, high = (np.concatenate([np.full(6, s * np.inf), q])[m] for s, q in ((-1, LOW - 3), (1, HIGH + 3)))
        x, stiff, r = x.copy(), 1.0, self.residuals(x[None])[0]
        for _ in range(rounds):
            J = (self.residuals(x + steps) - r) / STEP[m, None]
            H, g = J @ J.T, J @ r
            for _ in range(6):
                dx = -np.linalg.solve(H + stiff * np.diag(np.diag(H) + 1e-3), g)
                dx *= min(1, (reach / np.abs(dx).clip(1e-9)).min())
                y = x.copy()
                y[m] = np.clip(on + dx, low, high)
                r2 = self.residuals(y[None])[0]
                if r2 @ r2 < r @ r:
                    break
                stiff *= 4
            else:
                break
            gain, x, on, r, stiff = r @ r - r2 @ r2, y, y[m], r2, max(stiff * .3, 1e-4)
            if gain < (1e-4 if self.firm == 1 else 3e-3) * (r @ r):
                break
        return x, r

    def hold(self, x, turn):
        self.hand.start = turn
        P = self.hand.bones(x[None])[0, 0]
        return dict(position=(P[:3, 3] * .001).round(5).tolist(), rotation=Rotation.from_matrix(P[:3, :3]).as_quat().round(5).tolist(),
                    angles={k: [round(q, 1) for q in a] for k, a in self.hand.angles(x).items() if any(abs(q) > .05 for q in a)}, hand=self.hand.side)

    def read(self, hold):
        """The other way round: (turn, place, bends) of a hold that was solved before."""
        bend = np.array([hold["angles"].get(j, (0, 0, 0))[k] for j, k in TURNS], float)
        return Rotation.from_quat(hold["rotation"]).as_matrix(), np.array(hold["position"]) * 1000, bend
