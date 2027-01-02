"""Field gear that more than one Hunter wears: trousers tucked into boots, laced boots, belts, straps, pouches, shells and a knitted cap.
The first half cuts and drapes (for clothes.py), then come the shapes for the game (for sheets.py), then the painters."""
import numpy as np
from mathutils import Vector
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, cKDTree

import assemble as a
import cloth as c
import fit
import girth
import pbd
import sew
import shapes
import skel
import stuff as st
import tex
from skinpaint import rgb, step

BRASS, STEEL = "#b08a48", "#83868a"
UP = np.array([0, 0, 1.0])
HAND = ("hand", "thumb", "index", "middle", "ring", "pinky")


# ---------------------------------------------------------------- cut and drape

def boots(H, tall=0.235, ease=0.0075, flare=0.004):
    """Boots that end below the calf. kind: 0 upper, 1 sole, 2 heel."""
    P, F, K, S, m = [], [], [], [], 0
    b = c.surface(H, 1)[0]
    for s in "lr":
        for kind, (v, f) in enumerate(shapes.rubber_boot(s, b, tall=tall, ease=ease, flare=flare)):
            P.append(v), F.append(f + m), K.append(np.full(len(v), kind)), S.append(np.full(len(v), 1 if s == "l" else -1))
            m += len(v)
    return dict(x=np.concatenate(P), F=np.concatenate(F), kind=np.concatenate(K), side=np.concatenate(S))


def upper(q):
    """Only the leather of the boots."""
    return dict(x=q["x"], F=q["F"][(q["kind"] == 0)[q["F"]].all(1)])


def within(x, tree, gap):
    """Move points that are not at least `gap` inside a surface."""
    out = x.copy()
    for i, p in enumerate(x):
        at, n, *_ = tree.find_nearest(Vector(p))
        d = (Vector(p) - at) @ n
        if d > -gap:
            out[i] = p - np.array(n) * (d + gap)
    return out


def bloused(H, B, body, bodies, boot, top, seed=60, roomy=1.0, blouse=0.14, count=9000):
    """Roomy trousers, tucked into the boots, with cloth to spare that hangs over their edge. top = height of the waist."""
    names = skel.weights()[1]
    away = [i for i, k in enumerate(names) if k.split("_")[0] in (*HAND, "lowerarm")]
    w, knee = B["pelvis"][1], B["calf_l"][1][2]
    edge = boot["x"][boot["kind"] == 0][:, 2].max()  # the top of the boots
    x, F, W = c.surface(H, 1, lambda p, q: edge - 0.075 < p[2] < top + 0.012 and abs(p[0]) < 0.32 and skel.weights()[0][q].mean(0)[away].sum() < 0.1)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    flat = c.relax(x, F, 60, 0.6)
    z = x[:, 2]
    tucked = step(edge + 0.030, edge - 0.008, z)
    ease = 0.007 + roomy * (0.019 * step(w[2] - 0.05, w[2] - 0.25, z) + 0.012 * step(knee + 0.20, knee - 0.05, z)) * (1 - tucked) - 0.004 * tucked
    y = c.clear(c.relax(flat + c.normals(flat, F) * ease[:, None], F, 30, 0.6), body, 0.0025)
    z, F2 = c.even(y, F, count, "trousers")
    x, W = c.carry(y, z, x, W)
    y, F = z, F2
    q = upper(boot)
    n = c.normals(q["x"], q["F"])
    leather = c.bvh(q["x"], q["F"])
    low = x[:, 2] < edge + 0.004
    x[low] = within(x[low], leather, 0.0030)
    pin = np.maximum(step(top - 0.030, top - 0.008, x[:, 2]), step(edge + 0.004, edge - 0.016, x[:, 2]))
    on = np.unique(q["F"])
    bodies = [*bodies, pbd.Body(q["x"][on], n[on], reach=0.03)]

    def longer(m, d):
        full = 0.020 + 0.050 * step(w[2] - 0.15, knee, m[:, 2]) + blouse * np.exp(-((m[:, 2] - edge - 0.050) / 0.045) ** 2)
        return 1 + full * d[:, 2] ** 2 + 0.05 * roomy * step(edge + 0.02, edge + 0.08, m[:, 2]) * step(knee + 0.12, knee, m[:, 2]) * (1 - d[:, 2] ** 2) + fit.lived(m, 0.060, 0.085, seed)
    z = pbd.drape(y, F, y, pin, bodies, scale=longer, steps=130, iters=20, gravity=0.35, name="trousers", bend=0.05)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], W], 1), F)
    z, y, pin, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7:]
    z = pbd.drape(z, F, y, pin, bodies, scale=longer, steps=60, iters=16, gravity=0.35, name="trousers, fine", bend=0.03, self_gap=0.003)
    # the seam between the legs hangs a little lower than the body, so that no light shows above the thighs
    fork = parting(z, F, knee, w[2])[0]
    z[:, 2] -= 0.026 * np.exp(-(z[:, 0] / 0.050) ** 2) * step(fork + 0.11, fork + 0.01, z[:, 2]) * step(fork - 0.10, fork - 0.01, z[:, 2])
    z = c.untie(z, F)
    return dict(x=z, F=F, W=own_leg(z, F, W, fork), rest=y, pin=pin, edge=edge, fork=fork)


def parting(x, F, low, high):
    """The height below which trousers are two legs, and whether a point hangs together with the left one."""
    F = np.asarray(F)
    e = np.concatenate([np.stack([F[:, i], F[:, i - 1]], 1) for i in range(F.shape[1])])
    e = e[e[:, 0] != e[:, 1]]

    def parts(z):
        d = e[(x[e, 2] < z).all(1)]
        return connected_components(coo_matrix((np.ones(len(d)), (d[:, 0], d[:, 1])), (len(x), len(x))), directed=False)[1]
    l, r = (np.argmin(np.abs(x - (q * np.abs(x[x[:, 2] < low, 0]).mean(), x[x[:, 2] < low, 1].mean(), low - 0.02)).sum(1)) for q in (1, -1))
    for _ in range(14):
        mid = (low + high) / 2
        p = parts(mid)
        low, high = (mid, high) if p[l] != p[r] else (low, mid)
    p = parts(low)
    left = np.where(p == p[l], True, np.where(p == p[r], False, x[:, 0] > 0))
    return low, left


def own_leg(x, F, W, fork):
    """Below the fork, cloth on one leg takes nothing from the other, however near that is. A leg is told by what hangs together, as roomy cloth swings past the middle."""
    names, foot = skel.weights()[1], x[:, 2].min()
    n = {k: i for i, k in enumerate(names)}
    left = parting(x, F, foot + 0.45 * (fork - foot), fork + 0.12)[1]
    k = step(fork + 0.035, fork - 0.005, x[:, 2])
    W = W.copy()
    for bone in ("thigh_", "calf_", "foot_", "ball_"):
        for mine, other, on in (("l", "r", left), ("r", "l", ~left)):
            give = W[:, n[bone + other]] * k * on
            W[:, n[bone + mine]] += give
            W[:, n[bone + other]] -= give
    return W


def knit_cap(H, nu=120, brim=(20, 17, 9, 5, -6, -14)):
    """A knitted watch cap: a turned-up ribbed brim and a loose crown that slumps back a little."""
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    skull = c.bvh(*c.surface(H, 1)[:2])
    o = eyes + (0, 0.090, 0.020)
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    low = np.radians(np.interp(np.abs(np.degrees((th + np.pi) % (2 * np.pi) - np.pi)), [0, 40, 75, 100, 130, 180], brim))  # the edge: above the brows, over the tops of the ears, down at the back
    rows, kind, up = [], [], []

    def at(e, lift):
        d = np.stack([np.cos(e) * np.sin(th), -np.cos(e) * np.cos(th), np.sin(e)], 1)
        r = np.array([0.25 - skull.ray_cast(Vector(o + q * 0.25), Vector(-q))[3] for q in d])
        for _ in range(8):  # an ear pushes the wool out, it does not poke into it
            r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1)) / 2)
        for _ in range(6):
            r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
        return o + d * (r + lift)[:, None]
    wob = 0.0012 * np.sin(3 * th + 1) + 0.0008 * np.sin(7 * th)
    high = 0.052 + 0.003 * np.sin(2 * th + 0.6)  # the brim, in metres
    for t, lift in ((0.10, 0.0030), (0.0, 0.0040), (-0.03, 0.0080), (0.02, 0.0125), (0.15, 0.0145), (0.35, 0.0150), (0.60, 0.0150), (0.85, 0.0145), (0.97, 0.0128), (1.00, 0.0100), (0.93, 0.0075)):
        rows.append(at(low + t * high / 0.105, lift + wob)), kind.append(0), up.append(t)
    top = low + 0.93 * high / 0.105
    for t in np.linspace(0.03, 1.0, 16):
        e = top + (np.radians(89.0) - top) * t
        slump = 0.011 * np.sin(np.pi * min(t * 0.62, 1)) + 0.016 * np.exp(-((t - 0.78) / 0.30) ** 2) * step(-0.4, 0.9, -np.cos(th))
        rows.append(at(e, 0.0075 + slump + 0.0014 * np.sin(5 * th + 6 * t) * np.sin(np.pi * t))), kind.append(1), up.append(t)
    x, F = np.concatenate(rows), shapes.grid(nu, len(rows))
    if (c.normals(x, F)[-nu * 5:, 2]).mean() < 0:
        F = F[:, ::-1]
    r = len(rows)
    x = c.relax(x, F, 3, 0.4)
    q, mid = len(x) - nu + np.arange(0, nu, 2), len(x)  # the crown is gathered to a point
    lid = np.stack([q, q + 1, len(x) - nu + (q + 2 - len(x) + nu) % nu, np.full(len(q), mid)], 1)
    x = np.concatenate([x, x[-nu:].mean(0)[None]])
    F = np.concatenate([F, lid])
    if c.normals(x, F)[mid, 2] < 0:
        F[-len(q):] = F[-len(q):, ::-1]
    more = lambda k, last: np.r_[k, last]
    return dict(x=x, F=F, row=more(np.repeat(np.arange(r), nu), r - 1), kind=more(np.repeat(kind, nu), 1), t=more(np.repeat(up, nu), 1.0), theta=more(np.tile(th, r), 0.0))


def headband(H, low=16, tilt=5, high=0.044, nu=96, lift=0.0065):
    """A folded cloth tied round the head under the hair line of the crown. low = its lower edge at the forehead, in degrees above the eyes; tilt = how much lower it sits at the back."""
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    skull = c.bvh(*c.surface(H, 1)[:2])
    o = eyes + (0, 0.090, 0.020)
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    e0 = np.radians(low - tilt * (1 - np.cos(th)))
    rows, up = [], []

    def at(e, out):
        d = np.stack([np.cos(e) * np.sin(th), -np.cos(e) * np.cos(th), np.sin(e)], 1)
        r = np.array([0.25 - skull.ray_cast(Vector(o + q * 0.25), Vector(-q))[3] for q in d])
        for _ in range(10):
            r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
        return o + d * (r + out)[:, None]
    tight_ = lift * (1 - 0.35 * np.cos(th))  # close on the forehead, over the hair behind
    fold = 0.0010 * np.sin(5 * th + 1) + 0.0007 * np.sin(11 * th)
    for t, out in ((0.04, -0.0040), (0.0, 0.0006), (0.06, 0.0022), (0.22, 0.0030), (0.40, 0.0024), (0.55, 0.0032), (0.75, 0.0028), (0.92, 0.0020), (1.0, 0.0004), (0.97, -0.0040)):
        rows.append(at(e0 + t * high / 0.105, tight_ + out + fold * np.sin(np.pi * t))), up.append(t)
    x, F = np.concatenate(rows), shapes.grid(nu, len(rows))
    if ((x[F].mean(1) - x.mean(0)) * np.cross(x[F[:, 1]] - x[F[:, 0]], x[F[:, 2]] - x[F[:, 0]])).sum(1).mean() < 0:
        F = F[:, ::-1]
    return dict(x=x, F=F, t=np.repeat(up, nu), theta=np.tile(th, len(rows)), knot=rows[4][nu // 2 - 6])


# ---------------------------------------------------------------- pieces for the game

class Outfit:
    """Collects the pieces of one Hunter and knows the body under them."""

    def __init__(self, H, B):
        self.H, self.B, self.out = H, B, []
        self.x, self.F, self.W = c.surface(H, 1)
        self.names = skel.weights()[1]
        self.trunk = self.W[:, [i for i, k in enumerate(self.names) if k.split("_")[0] in (*HAND, "upperarm", "lowerarm")]].sum(1) < 0.35
        self.side = [], []  # where the side seam of the trousers runs: heights and depths

    def soft(self, x, r=0.05):
        """Weights of something that lies on the body and gives."""
        return sew.blend(x, sew.nearest(self.x, x, self.W)[0], r)

    def add(self, name, v, f, paint, scale=1.0, W=None, lab=None, glue=(), bone=None, **hi):
        T = a.tris(f)
        self.out.append(a.Piece(name, v, T, a.hi(v, f, **hi), np.zeros(len(T), int) if lab is None else lab, paint, scale, glue, W=W, bone=bone))
        return self.out[-1]

    def solid(self, name, v, f, paint, scale=1.0, bone=None, at=None):
        """Something hard. It goes with one bone, or with the skin at one place."""
        o = sew.solid(name, v, f, paint, scale, bone)
        if bone is None:
            o.W = np.repeat(sew.nearest(self.x, np.asarray(at, float)[None], self.W)[0], len(o.x), 0)
        self.out.append(o)
        return o

    # -------- cap, trousers and boots

    def cap(self, hat, paint):
        x, F = hat["x"], hat["F"]
        h = a.hi(x, F, kind=hat["kind"].astype(np.float32), t=hat["t"].astype(np.float32), th=np.stack([np.cos(hat["theta"]), np.sin(hat["theta"])], 1).astype(np.float32))
        y, T = a.lighter(x, F, 1250)
        m = y[T].mean(1)
        kd, = sew.nearest(x, m, hat["kind"].astype(float))
        side = (m[:, 0] < 0).astype(int)
        self.out.append(a.Piece("hat", y, T, h, a.tidy(np.where(kd < 0.5, side, 2 + side), T, 3, 10), paint, 1.0, bone="head"))

    def trousers(self, q, top, paint, count=4200):
        """top = what is above this height is hidden by the belt."""
        B = self.B
        x, F = q["x"], q["F"]
        G = F[~sew.hidden(F, (x[:, 2] > top) | (q["rest"][:, 2] < float(q["edge"]) - 0.014))]  # what is tucked in, not what hangs over the edge
        x, G, W, rest = c.compact(x, G, q["W"], q["rest"])
        h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G))
        y, T = a.lighter(x, G, count)
        m = y[T].mean(1)
        kn, hp, an = B["calf_l"][1], B["thigh_l"][1], B["foot_l"][1]
        self.side = [an[2], kn[2], hp[2]], [an[1] + 0.004, kn[1] + 0.004, hp[1] + 0.004]
        self.out.append(a.Piece("trousers", y, T, h, a.tidy((m[:, 0] < 0) * 2 + (m[:, 1] > np.interp(m[:, 2], *self.side)), T), paint, 0.95, W=own_leg(y, T, sew.nearest(x, y, W)[0], float(q["fork"]))))
        return x, G, W

    def boots(self, q, upper_, sole, edge, lace, laces=7):
        B, foot, shin = self.B, self.B["foot_l"][1], self.B["calf_l"][1]
        for s in (1, -1):
            for kind, count in ((0, 860), (1, 300), (2, 100)):
                me = (q["kind"] == kind) & (q["side"] == s)
                x, F = c.compact(q["x"], q["F"][me[q["F"]].all(1)])[:2]
                y, T = a.lighter(x, F, count)
                m = y[T].mean(1)
                if kind == 0:
                    h = a.hi(x, F)
                    mid = np.interp(m[:, 2], [foot[2], shin[2]], [foot[0], shin[0]])
                    lab = a.tidy((np.abs(m[:, 0]) > np.where(m[:, 2] < 0.10, foot[0] + 0.004, mid)).astype(int), T, 3, 20)
                else:
                    T, lab = sew.flat_sides(y, T, open_top=True)
                    h = a.hi(y, T)
                w = sew.blend(y, sew.nearest(self.x, np.column_stack([y[:, :2], np.maximum(y[:, 2], 0.004)]), self.W)[0], 0.03)
                self.out.append(a.Piece(f"boot{kind}{s}", y, T, h, lab, (upper_, sole, sole)[kind], (1.0, 0.6, 0.6)[kind], W=w))
                if kind == 0:
                    v, f = sew.rim(y, T, c.normals(y, T), 0.0050)
                    self.add(f"boot rim{s}", v, f, edge, 0.7, W=sew.nearest(y, v, w)[0])
                    v, f = lacing(c.bvh(x, F), s, foot, laces, q["x"][q["kind"] == 0][:, 2].max() - 0.030)
                    self.add(f"laces{s}", v, f, lace, 0.7, W=sew.nearest(y, v, w)[0])

    # -------- round the waist

    def belt(self, points, z, paint, wide=0.045, back=None, thick=0.0045, n=56, name="belt", gap=0.0012, W=None, leg=False):
        """A belt round these points at height z. wide = in front, back = behind. leg: the points are those of one thigh.
        Returns a function (angle, lift, up) -> place on it, 0 is in front and 90 on the left."""
        back = back or wide
        th = np.linspace(-np.pi, np.pi, n, endpoint=False)
        w = wide + (back - wide) * step(-0.2, 0.75, -np.cos(th))
        q = points[np.abs(points[:, 2] - z) < 0.03]
        C = np.array([(q[:, 0].min() + q[:, 0].max()) / 2 if leg else 0, (q[:, 1].min() + q[:, 1].max()) / 2])
        lv = np.linspace(-0.5, 0.5, 5)
        R = np.array([profile(points, C, z + h * w, th) for h in lv]) + gap
        for _ in range(4):
            R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
            R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
        rows = [(0.0, -0.5), (0.7, -0.5), (1.0, -0.44), (1.0, -0.15), (1.0, 0.15), (1.0, 0.44), (0.7, 0.5), (0.0, 0.5)]
        V = []
        for o, h in rows:
            r = np.array([np.interp(h, lv, R[:, i]) for i in range(n)]) + o * thick
            V.append(np.column_stack([C[0] + r * np.sin(th), C[1] - r * np.cos(th), z + h * w]))
        V = np.concatenate(V)
        f = shapes.grid(n, len(rows))
        if ((V[f].mean(1)[:, :2] - C) * np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]])[:, :2]).sum(1).mean() < 0:
            f = f[:, ::-1]
        ang = np.arctan2(V[f].mean(1)[:, 0] - C[0], V[f].mean(1)[:, 1] - C[1])
        lab = np.tile(np.clip(((ang + np.pi) / (2 * np.pi / 3)).astype(int), 0, 2), 2)
        W = self.soft(V, 0.06) if W is None else W(V)
        self.add(name, V, f, paint, 1.0, W=W, lab=lab, glue=[(0, 1), (1, 2)], h=np.repeat([h for _, h in rows], n).astype(np.float32), th=np.tile(np.stack([np.cos(th), np.sin(th)], 1), (len(rows), 1)).astype(np.float32), w=np.tile(w, len(rows)).astype(np.float32))

        def at(t, lift=0.0, up=0.0):
            r = np.interp(np.mod(t + np.pi, 2 * np.pi) - np.pi, np.r_[th, np.pi], np.r_[R[2], R[2][:1]]) + thick + lift
            return np.array([C[0] + r * np.sin(t), C[1] - r * np.cos(t), z + up])
        return at

    def shells(self, at, first, paint, brass, loop, n=5, step_=0.128, name="shell"):
        """Shotgun shells in loops on a belt, one next to the other from the angle `first`."""
        for i in range(n):
            t = first + i * step_
            d = np.array([np.sin(t), -np.cos(t), 0])
            p = at(t, 0.0098)
            lean = 0.05 * np.sin(i * 2.3)
            M = np.stack([np.cross(d, UP), d, UP], 1)
            tilt = np.array([[np.cos(lean), 0, np.sin(lean)], [0, 1, 0], [-np.sin(lean), 0, np.cos(lean)]])
            v, f = sew.lathe([(0.0004, -0.0300), (0.0112, -0.0300), (0.0112, -0.0285), (0.0103, -0.0278), (0.0103, -0.0160), (0.0101, -0.0158), (0.0100, 0.0270), (0.0092, 0.0300), (0.0060, 0.0302), (0.0050, 0.0282), (0.0004, 0.0282)], 11)
            z0 = p[2]
            self.solid(f"{name}{i}", v @ (M @ tilt).T + p + UP * 0.006, f, lambda t_, z0=z0: paint(t_, t_.P[:, 2] - z0 - 0.006), 0.9, at=p)
            u = np.linspace(-1, 1, 8)
            X = np.stack([u * 0.0145, 0.0115 * np.sqrt(np.clip(1 - np.abs(u) ** 4, 0, 1)) + 0.0002, 0 * u], 1)
            v = np.concatenate([X - UP * 0.0125, X + UP * 0.0125]) @ M.T + at(t, 0.0)
            j = np.arange(7)
            self.solid(f"{name} loop{i}", v, np.stack([j + 8, j + 9, j + 1, j], 1), loop, 0.6, at=p)

    def pouch(self, at, t, w, h, d, paint, drop=0.0, name="pouch", flap=0.45, W=None):
        """A box pouch with a flap on a belt: width, height, depth in metres. u, v = place on its front, 0..1 downwards."""
        n = np.array([np.sin(t), -np.cos(t), 0])
        e = np.array([np.cos(t), np.sin(t), 0])
        p = at(t, 0.0) - UP * drop
        o = sew.rounded(w, d, min(w, d) * 0.28, 3)
        o = o[:, ::1]
        rows = []
        lv = [(-0.5, 0.10), (-0.5, 0.78), (-0.47, 0.96), (-0.30, 1.03), (0.0, 1.04), (0.30, 1.0), (0.46, 0.93), (0.5, 0.70), (0.5, 0.08)]
        for q, k in lv:
            rows.append(p + e * (o[:, :1] * k) + n * ((o[:, 1:] + d / 2) * (0.5 + 0.5 * k) if k < 0.5 else (o[:, 1:] + d / 2)) + UP * (q * h))
        V = np.concatenate(rows)
        f = shapes.grid(len(o), len(lv))
        f = sew.outward(V, f)
        W = (lambda v: np.repeat(sew.nearest(self.x, p[None], self.W)[0], len(v), 0)) if W is None else W
        q = V - p
        self.add(name, V, f, paint, 1.0, W=W(V), pf=(q @ n / d).astype(np.float32), pu=(q @ e / w).astype(np.float32), pv=(q @ UP / h).astype(np.float32), ps=np.tile(np.float32([w, h]), (len(V), 1)))
        if flap:  # the lid hangs over the front
            us = np.linspace(-0.5, 0.5, 9)
            L = [(0.0, 0.515), (0.55, 0.535), (0.98, 0.51), (1.07, 0.44), (1.09, 0.30), (1.09, 0.5 - flap)]
            G = np.array([[p + e * u * w * 1.05 + n * (d * k * (1 - 0.05 * (2 * u) ** 4)) + UP * h * (q - 0.03 * (j == len(L) - 1) * (2 * u) ** 2 * -1) for u in us] for j, (k, q) in enumerate(L)])
            v = G.reshape(-1, 3)
            f = shapes.grid(9, len(L), closed=False)
            if (c.normals(v, f) @ (n + UP)).mean() < 0:
                f = f[:, ::-1]
            self.add(name + " flap", v, f, paint, 1.0, W=W(v), pf=np.ones(len(v), np.float32), pu=np.tile(us, len(L)).astype(np.float32), pv=np.repeat([q for _, q in L], 9).astype(np.float32) + 2, ps=np.tile(np.float32([w, h]), (len(v), 1)))
            r, g = sew.rim(v, a.tris(f), c.normals(v, f), 0.0028)
            self.add(name + " edge", r, g, paint, 0.6, W=W(r), pf=np.zeros(len(r), np.float32), pu=np.full(len(r), 9, np.float32), pv=np.full(len(r), 9, np.float32), ps=np.tile(np.float32([w, h]), (len(r), 1)))
        return p, n, e

    # -------- across the body

    def sling(self, x, F, over, under, wide, thick, paint, name="sling", n=76, **how):
        """A strap pulled tight round the trunk: over the shoulder at `over` and past the hip at `under`, both points in front of the body. x, F = the surface it lies on.
        Returns points along its outside, which way is out there, and its direction, from the hip up."""
        P, N, t = tight(x, F, over, under, (0, 1, 0), wide, n, **how)
        S = np.cross(N, t)
        V = np.concatenate([P + S * wide / 2, P + S * wide * 0.485 + N * thick, P - S * wide * 0.485 + N * thick, P - S * wide / 2])
        i = np.arange(n)
        f = np.concatenate([np.stack([i + r * n, i + (r + 1) * n, (i + 1) % n + (r + 1) * n, (i + 1) % n + r * n], 1) for r in range(3)])
        if (np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]])[n:2 * n] * N).sum(1).mean() < 0:
            f = f[:, ::-1]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        self.add(name, V, f, paint, 1.0, W=self.soft(V, 0.05), lab=np.tile(np.minimum(i * 4 // n, 3), 6), glue=[(0, 1), (1, 2), (2, 3)],
                 s=np.tile(s, 4).astype(np.float32), e=np.repeat([0.0, 0.03, 0.97, 1.0], n).astype(np.float32))
        return P + N * thick, N, t

    def cord(self, x, F, back, front, r, paint, name="cord", n=60, k=5, **how):
        """A cord round the neck, from the point `back` to the point `front`. Returns the points along it, from the front."""
        P, N, _ = tight(x, F, back, front, (1, 0, 0), 2 * r, n, **how)
        tree = c.bvh(x, F)
        far = int(np.linalg.norm(P - back, axis=1).argmin())
        held = P[[0, far]].copy()
        for _ in range(400):  # it slides to where it hangs shortest, from the nape to the lowest point
            P = (np.roll(P, 1, 0) + np.roll(P, -1, 0)) / 2
            P[[0, far]] = held
            P = c.clear(P, tree, r)
        N = np.array([tree.find_nearest(Vector(q))[1] for q in P])
        v, f = shapes.tube(P, r, k, closed=True)
        lab, glue = sew.slit(a.tris(f), k, n, 3)
        self.add(name, v, f, paint, 0.8, W=self.soft(v, 0.05), lab=lab, glue=glue, s=np.repeat(np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))], k).astype(np.float32))
        return P, N

    def hang(self, tree, ends, nape, wide, thick, paint, name="neck strap", n=48):
        """A flat strap that hangs round the neck, from one of the two `ends` to the other. tree = what it lies on."""
        a_, b_ = (np.asarray(q, float) for q in ends)
        nape = np.asarray(nape, float)
        t = np.linspace(0, 1, n // 2)[:, None]
        left = a_ * (1 - t) + nape * t
        right = (b_ * (1 - t) + nape * t)[::-1][1:]
        P = np.concatenate([left, right])
        P[:, 0] += 0.075 * np.sin(np.pi * np.linspace(0, 1, len(P)) * 2) * np.sign(a_[0])
        P[:, 2] += 0.03 * np.sin(np.pi * np.linspace(0, 1, len(P)))
        mid = len(left) - 1
        for _ in range(500):
            Q = P.copy()
            Q[1:-1] = (P[:-2] + P[2:]) / 2
            Q[mid] = nape
            P = c.clear(Q, tree, 0.0012)
            P[0], P[-1] = a_, b_
        N = np.array([tree.find_nearest(Vector(q))[1] for q in P])
        for _ in range(6):
            N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
        T = sew.along(P)
        N -= T * (N * T).sum(1, keepdims=True)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        v, f = sew.strap(P, N, wide, thick)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        i = np.arange(len(P) - 1)
        self.add(name, v, f, paint, 0.9, W=self.soft(v, 0.05), lab=np.tile(i * 2 // len(i), len(a.tris(f)) // len(i)), glue=[(0, 1)], s=np.tile(s, 4).astype(np.float32), e=np.repeat([0.0, 0.03, 0.97, 1.0], len(P)).astype(np.float32))
        return P, N

    def on(self, name, v, f, paint, at, out, up=UP, scale=0.9, bone=None, lift=0.0):
        """A solid thing made flat on the ground, put at a place with its top towards `out` and its back edge towards `up`."""
        z = np.asarray(out, float) / np.linalg.norm(out)
        y = np.asarray(up, float) - z * (np.asarray(up, float) @ z)
        y /= np.linalg.norm(y)
        M = np.stack([np.cross(y, z), y, z], 1)
        v = np.asarray(v)
        own = v
        place = lambda t: (t.P - at - z * lift) @ M
        return self.solid(name, own @ M.T + at + z * lift, f, (lambda t: paint(t, place(t))) if paint.__code__.co_argcount == 2 else paint, scale, bone, at=at)


def tight(x, F, a0, b0, axis, wide, n, gap=0.0012, lean=0.9, ease=5):
    """A line pulled tight round the body in the plane through the points a0 and b0 and along `axis`. wide = how wide the thing is that lies there; no part of it sinks in.
    Returns points, the way out and the way along, from the point next to b0."""
    a0, b0, axis = (np.asarray(q, float) for q in (a0, b0, axis))
    d = a0 - b0
    d = d - axis * (d @ axis)
    d /= np.linalg.norm(d)
    m = np.cross(d, axis)
    T = a.tris(F)
    q = np.concatenate([girth.ring(x, T, b0 + m * o, m) for o in np.linspace(-0.5, 0.5, 5) * wide])
    k = np.stack([(q - b0) @ axis, (q - b0) @ d], 1)
    h = k[ConvexHull(k).vertices]
    h = np.concatenate([h, h[:1]])
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(h, axis=0), axis=1))]
    t = np.linspace(0, L[-1], n, endpoint=False)
    g = np.stack([np.interp(t, L, h[:, j]) for j in range(2)], 1)
    for _ in range(4):
        g = (np.roll(g, 1, 0) + 2 * g + np.roll(g, -1, 0)) / 4
    g = np.roll(g, -int(np.linalg.norm(g, axis=1).argmin()), 0)
    if g[n // 8] @ (0, 1) < g[-n // 8] @ (0, 1) and abs(axis[1]) > 0.5:  # a strap goes up the front first
        g = np.roll(g[::-1], 1, 0)
    P = b0 + axis * g[:, :1] + d * g[:, 1:]
    along = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    N = np.cross(along, m)
    if ((P - P.mean(0)) * N).sum(1).mean() < 0:
        N = -N
    tree = c.bvh(x, T)
    near = [tree.find_nearest(Vector(p)) for p in P]
    lie, far = np.array([q[1] for q in near]), np.array([q[3] for q in near])
    lie = lie - along * (lie * along).sum(1, keepdims=True)  # it leans with the skin under it
    N = N + lean * lie * step(0.030, 0.006, far)[:, None]
    for _ in range(ease):
        N = (np.roll(N, 1, 0) + 2 * N + np.roll(N, -1, 0)) / 4
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    S = np.cross(N, along)
    lift = np.zeros(n)
    for o in (-0.5, -0.25, 0, 0.25, 0.5):
        for i, p in enumerate(P + S * o * wide + N * 0.03):
            h_ = tree.ray_cast(Vector(p), Vector(-N[i]))[3]
            lift[i] = max(lift[i], 0.03 - h_ if h_ is not None else 0)
    for _ in range(3):
        lift = np.maximum(lift, (np.roll(lift, 1) + np.roll(lift, -1)) / 2)
    return P + N * (lift + gap)[:, None], N, along


def profile(points, C, z, th, near=0.010, hull=True):
    """How far the points at height z (one number, or one for each direction) reach out from the middle line, in every direction."""
    out = np.empty(len(th))
    a_ = np.arctan2(points[:, 0] - C[0], -(points[:, 1] - C[1]))
    r = np.hypot(points[:, 0] - C[0], points[:, 1] - C[1])
    for i, (t, z_) in enumerate(zip(th, np.broadcast_to(z, len(th)))):
        k = (np.abs(points[:, 2] - z_) < near) & (np.abs((a_ - t + np.pi) % (2 * np.pi) - np.pi) < 0.12)
        out[i] = np.max(r[k], initial=0.02)
    if hull:  # stiff things do not follow the hollows
        p, n = np.stack([out * np.sin(th), -out * np.cos(th)], 1), np.stack([np.sin(th), -np.cos(th)], 1)
        far = (p @ n.T).max(0)
        out = np.array([np.min(far / np.maximum(n @ k, 1e-3) + 1e3 * (n @ k < 0.15)) for k in n])
    return out


def prongs(w=0.074, h=0.078, n=2):
    """The frame of a buckle with n prongs across it, lying flat."""
    P = [(sew.rounded(w, h, 0.012, 3), 0.0), (sew.rounded(w + 0.002, h + 0.002, 0.013, 3), 0.0024), (sew.rounded(w - 0.002, h - 0.002, 0.011, 3), 0.0046), (sew.rounded(w - 0.013, h - 0.013, 0.007, 3), 0.0046),
         (sew.rounded(w - 0.016, h - 0.016, 0.006, 3), 0.0022), (sew.rounded(w - 0.016, h - 0.016, 0.006, 3), -0.0010)]
    V = np.concatenate([np.column_stack([p, np.full(len(p), z)]) for p, z in P])
    bars = [shapes.tube(np.array([(-w * 0.50, y, 0.0040), (-w * 0.30, y, 0.0075), (w * 0.30, y, 0.0070), (w * 0.47, y, 0.0050)]), 0.0028, 6, up=(0, 1.0, 0)) for y in ((-0.013, 0.013) if n > 1 else (0.0,))]
    return sew.merge((V, shapes.grid(len(P[0][0]), len(P))), *bars)[:2]


def lacing(boot, s, foot, rows=7, high=0.200):
    """Crossed laces up the front of a boot, and a bow. s = 1 for the left foot."""
    cx = s * (foot[0] + 0.004)

    def on(x, z, lift=0.0014):  # the lacing runs along the instep: look at it from the front and above
        o, d = Vector((cx + x, -0.6, z + 0.40)), Vector((0, 0.78, -0.625))
        h, n, *_ = boot.ray_cast(o, d)
        if h is None:
            h, n = Vector((cx + x, foot[1], z)), Vector((0, -1, 0))
        return np.array(h) + np.array(n) * lift
    level = np.linspace(0.022, high, rows + 1)
    parts = []
    for i in range(rows):
        for k in (1, -1):
            u = np.linspace(-1, 1, 4)
            P = np.array([on(k * 0.0165 * q, level[i] + (level[i + 1] - level[i]) * (q + 1) / 2, 0.0014 + (0.0022 if k > 0 else 0.0004) * (1 - q * q)) for q in u])
            parts.append(shapes.tube(P, 0.0016, 4))
    return sew.merge(*parts)[:2]


# ---------------------------------------------------------------- how it is painted

def across(t, side):
    """Distance along the cloth to the line where front and back are sewn together."""
    d = t.P[:, 1] - np.interp(t.P[:, 2], *side)
    return np.abs(d) / np.sqrt(np.clip(1 - t.N[:, 1] ** 2, 0.08, 1))


def camouflage(Q, colours, size=0.075, seed=0):
    """Our own pattern: long torn patches, one colour over the other. Returns a colour for every place."""
    q = np.asarray(Q, np.float32) * np.float32([1, 1, 1.55]) / size
    C = np.broadcast_to(rgb(colours[0]).astype(np.float32), Q.shape).copy()
    for i, col in enumerate(colours[1:]):
        n = st.n_(q, 1.0, seed + 11 * i, 3, 0.55) + 0.30 * st.n_(q, 5.0, seed + 5 + 11 * i, 2)
        C = st.mix(C, col, step(0.36, 0.42, n))
    return C


def canvas(t, o, waist, colours, seam="#2a251d", thread="#7a7059", patches=True, cargo=None, chalk=0.0, seed=81, size=0.075, weave=True):
    """Heavy cotton trousers. colours = one, or several for a camouflage pattern. patches = doubled knees. cargo = height of pockets on the thighs (metres above the knee)."""
    x, y, z = t.Q.T
    rd = t.get("ridge")
    B = o.B
    knee = B["calf_l"][1][2]
    u = np.arctan2(np.abs(x) - 0.11, -y) * 0.09
    fine = 1.0 if weave else 0.0  # False: the threads come from the shared fabrics
    weave = fine * np.sin((u + z) * 2 * np.pi / 0.0016)  # a twill: fine slanted lines
    slub = fine * st.n_(t.Q * (1, 1, 0.08), 800, seed, 2)
    big = st.n_(t.Q, 9, seed + 1, 3)
    C = st.base(t, colours) if isinstance(colours, str) else camouflage(t.Q, colours, size, seed)
    pale = np.clip(C * 1.45 + 0.05, 0, 0.8)
    dark = C * 0.62
    C = st.shade(C, 1 + 0.05 * slub + 0.07 * big + 0.02 * weave)
    C = st.mix(C, pale, np.clip(0.08 + rd * 130, 0, 0.45))
    C = st.mix(C, dark, np.clip(-rd * 110, 0, 0.40))
    h = 0.00004 * weave + 0.00005 * slub
    ax, fr = np.abs(t.P[:, 0]), t.N[:, 1] < 0.15
    line = across(t, o.side)
    seams = np.minimum(line, np.where(t.P[:, 2] > B["thigh_l"][1][2] - 0.06, ax / np.sqrt(np.clip(1 - t.N[:, 0] ** 2, 0.05, 1)), 9))
    cx = np.interp(t.P[:, 2], [0.1, knee, 0.9], [B["foot_l"][1][0], B["calf_l"][1][0], B["thigh_l"][1][0]])
    k, g_ = st.stitch(seams, z, 0.0050, 0.0036, 0.0009)
    cut = step(0.0016, 0.0003, seams)
    boxes = []
    if patches:
        boxes.append((np.maximum(np.abs(ax - cx) - 0.066, np.abs(t.P[:, 2] - knee + 0.012) - 0.110), fr, 0.0010))
    if cargo is not None:  # on the outside of the thigh, across the side seam
        out = (t.P[:, 0] * t.N[:, 0] > 0) & (np.abs(t.N[:, 0]) > 0.35)
        d = (t.P[:, 1] - np.interp(t.P[:, 2], *o.side)) / np.sqrt(np.clip(1 - t.N[:, 1] ** 2, 0.2, 1))
        zc = t.P[:, 2] - knee - cargo
        boxes.append((np.maximum(np.abs(d) - 0.078, np.abs(zc) - 0.092), out, 0.0030))
        boxes.append((np.maximum(np.abs(d) - 0.082, np.abs(zc - 0.075) - 0.026), out, 0.0024))
        pleat = np.where(out & (np.abs(zc) < 0.09), np.abs(d), 9)
        cut = np.maximum(cut, 0.7 * step(0.0016, 0.0003, pleat) * (zc < 0.048))
    dx, dz = ax - 0.088, np.abs(t.P[:, 2] - waist + 0.135) - 0.070
    boxes.append((np.maximum(np.abs(dx) - 0.056, dz), ~fr & (t.N[:, 1] > 0.3), 0.0009))
    for d, on, high in boxes:
        inside = on & (d < 0)
        d = np.where(on, np.abs(d), 9)
        for at in (0.0028, 0.0078):
            kk, gg = st.stitch(np.where(inside, d, 9), u + z, at, 0.0036, 0.0009)
            k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
        cut = np.maximum(cut, step(0.0014, 0.0002, d))
        edge = step(0.0045, 0.0, d) * inside
        C = st.mix(C, pale, 0.16 * inside * step(-0.4, 1.0, st.n_(t.Q, 24, seed + 2, 3)) + 0.25 * edge)
        C = st.shade(C, 1 - 0.22 * step(0.006, 0.0, np.where(on & ~inside, d, 9)) * (high > 0.002))
        h = h + high * step(0.0, 0.0022, np.where(inside, d, -1))
    if not patches:  # worn knees
        kn = np.exp(-((ax - cx) / 0.045) ** 2 - ((t.P[:, 2] - knee + 0.01) / 0.07) ** 2) * fr
        C = st.mix(C, pale, 0.35 * kn * step(-0.5, 0.9, st.n_(t.Q, 30, seed + 3, 3)))
    C = st.mix(C, seam, 0.55 * cut + 0.15 * g_)
    C = st.mix(C, thread, 0.65 * k)
    h = h - 0.0005 * cut - 0.0002 * g_ + 0.0001 * k
    f1, _, rr = st.c_(t.Q, 20, seed + 4)
    C = st.mix(C, dark * 0.7, 0.45 * step(0.20, 0.10, f1 + 0.05 * st.n_(t.Q, 120, seed + 5, 2)) * (rr > 0.70))
    C = st.mix(C, "#8d7a5c", np.clip(step(0.55, 0.24, z) * (0.28 + 0.3 * st.n_(t.Q, 18, seed + 6, 3)), 0, 0.45))
    if chalk:  # hands wiped on the thighs
        th = np.exp(-((ax - cx - 0.035) / 0.050) ** 2 - ((t.P[:, 2] - waist + 0.235) / 0.075) ** 2)
        smear = step(0.15, 1.1, st.n_(t.Q * (1, 1, 0.28), 60, seed + 7, 4, 0.65) + 0.9 * th - 0.2) * step(0.05, 0.4, th)
        C = st.mix(C, "#b9b1a3", chalk * smear)
    return dict(color=C, rough=np.full(len(C), 0.92, np.float32), height=h)


def boot_leather(t, B, col="#1f1b19", worn="#6b5a4a", thread="#5b5044", high=0.235, seed=6):
    """A laced leather boot with a cap over the toes, a padded edge and creases where it bends."""
    x, y, z = t.P.T
    foot = B["foot_l"][1]
    ax = np.abs(x) - foot[0] - 0.004
    toe_y = foot[1] - 0.105
    bow = 0.9 * ax ** 2 * 14 * 0.6
    toe = step(toe_y + 0.002, toe_y - 0.002, y - bow)
    scuff = np.clip(st.n_(t.P * (1, 0.4, 1), 60, 14, 3), 0, 1)
    cr = np.exp(-((y - foot[1] + 0.072) / 0.022) ** 2) * step(0.03, 0.06, z)
    an = np.exp(-((z - 0.120) / 0.032) ** 2) + 0.6 * np.exp(-((z - 0.175) / 0.022) ** 2)
    w1, w2 = np.abs(st.n_(t.P * (0.5, 1.6, 1.0), 85, 15, 2)), np.abs(st.n_(t.P * (0.5, 0.6, 1.9), 60, 16, 2))
    crease = np.exp(-(w1 / 0.10) ** 2) * cr + np.exp(-(w2 / 0.10) ** 2) * an
    wear = 0.40 * toe * (0.3 + scuff) + 0.30 * step(0.055, 0.0, z) * scuff + 0.4 * step(0.004, 0.0, t.hem) + 0.25 * crease
    C, h, r = st.leather(t, col, worn, wear, 1.0, 0.44, seed)
    C = st.shade(C, 1 - 0.30 * crease)
    h = h - 0.0010 * crease
    open_ = (t.N[:, 1] < 0.25) & (y < foot[1] + 0.025) & (y > toe_y + 0.030) & (z > 0.060)
    tongue = open_ & (np.abs(ax) < 0.0085)
    slit = np.where(open_, np.abs(np.abs(ax) - 0.0085), 9)
    C = np.where(tongue[:, None], C * 0.75, C).astype(np.float32)
    collar = np.abs(z - high + 0.030)
    lines = [np.where(np.abs(ax) > 0.0085, slit, 9), np.abs(y - bow - toe_y) * np.where(z > 0.022, 1, 99), np.where(z > 0.1, t.seam, 9), collar]
    k, g_ = np.zeros(len(z), np.float32), np.zeros(len(z), np.float32)
    for d, s_ in zip(lines, (z - y, x, z, x + y)):
        for at in (0.0028, 0.0068):
            kk, gg = st.stitch(d, s_, at, 0.0042, 0.0009)
            k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
    cut = np.maximum.reduce([step(0.0013, 0.0002, slit), step(0.0013, 0.0002, lines[1]), 0.7 * step(0.0013, 0.0002, collar)])
    C = st.shade(C, 1 - 0.28 * g_ - 0.45 * cut)
    C = st.mix(C, thread, 0.70 * k)
    h = h - 0.0003 * g_ + 0.0003 * k - 0.0006 * cut + 0.0007 * toe * (z > 0.02) - 0.0012 * tongue + 0.0012 * step(high - 0.030, high - 0.024, z)
    dust = step(0.12, -0.01, z) * (0.35 + 0.35 * st.n_(t.P, 26, 18, 3))
    C = st.mix(C, "#8c785a", np.clip(dust, 0, 0.5))
    return dict(color=C, rough=np.clip(r + 0.30 * np.clip(dust, 0, 1), 0, 0.95), height=h)


def boot_sole(t):
    C, h, r = st.leather(t, "#1d1a18", "#6f6250", 0.35 * step(0.4, 1.0, np.abs(t.N[:, 2])), 1.0, 0.80, 8)
    side = np.abs(t.N[:, 2]) < 0.6
    tread = step(-0.2, 0.2, np.sin((t.P[:, 1] + 0.7 * np.abs(t.P[:, 0])) * 2 * np.pi / 0.014))
    return dict(color=st.mix(C, "#8c785a", 0.28), rough=r, height=h + np.where(side, 0.0006, 0.0020) * tread)


def lace(t, col="#2c2723"):
    w = np.sin((t.P[:, 2] + t.P[:, 0]) * 2 * np.pi / 0.0018)
    return dict(color=st.shade(st.base(t, col), 1 + 0.12 * w), rough=np.full(len(w), 0.9, np.float32), height=0.0002 * w)


def hide(t, col="#3a2417", worn="#8a5f3d", wear=0.35, seed=5):
    """Plain leather, for edges and small parts."""
    C, h, r = st.leather(t, col, worn, wear, 0.6, 0.60, seed)
    return dict(color=C, rough=r, height=h)


def studs(C, h, r, d, size=0.0042, col=BRASS):
    """Small rivets where d (distance to the nearest one) is short. Returns colour, height, roughness and metal."""
    k = step(size, size - 0.0006, d)
    C = st.mix(C, col, k)
    ring = step(size + 0.0022, size, d) * (1 - k)
    return st.shade(C, 1 - 0.35 * ring), h + 0.0012 * k * np.sqrt(np.clip(1 - (d / size) ** 2, 0, 1)) - 0.0003 * ring, r * (1 - k) + 0.36 * k, k * 0.95


def belt_leather(t, col="#43281a", worn="#94683f", thread="#b8955f", holes=0, tooled=False, seed=122):
    """A leather belt made by Outfit.belt(): stitched along both edges, with punched holes left of the buckle."""
    hh, th, w = t.get("h"), t.get("th"), t.get("w")
    an = np.arctan2(th[:, 1], th[:, 0])
    z = hh * w
    e = (0.5 - np.abs(hh)) * w
    s = an * 0.17
    C, h, r = st.leather(t, col, worn, 0.7 * step(0.004, 0.0, e) + 0.18 * step(0.2, 1.2, st.n_(t.P, 26, seed - 1, 3)), 1.0, 0.46, seed)
    k, g_ = st.stitch(e, s, 0.0055, 0.0050, 0.0011)
    if tooled:  # a second line and a row of pressed diamonds along the wide part
        k2, g2 = st.stitch(e, s, 0.0125, 0.0050, 0.0011)
        k, g_ = np.maximum(k, k2), np.maximum(g_, g2)
        q = np.abs(np.mod(s / 0.030, 1) - 0.5) * 0.030 + np.abs(z)
        d = np.abs(q - 0.0105)
        on = (w > 0.075) & (e > 0.016)
        C = st.shade(C, 1 - 0.40 * on * step(0.0016, 0.0004, d) - 0.15 * on * (q < 0.0105))
        h = h - 0.0006 * on * step(0.0016, 0.0004, d)
    C = st.mix(st.shade(C, 1 - 0.3 * g_), thread, 0.8 * k)
    m = np.zeros(len(C), np.float32)
    h = h - 0.0004 * g_
    if holes:
        rows = (-0.013, 0.013) if holes > 1 else (0.0,)
        d = np.min([np.hypot(s - q, z - v) for q in np.arange(0.056, 0.17, 0.024) for v in rows], 0)
        hole = step(0.0024, 0.0018, d)
        C, h, r, m = studs(C, h, r, d, 0.0046, "#8b8a86")
        C, m, h = np.where(hole[:, None] > 0.5, 0.012, C).astype(np.float32), m * (1 - hole), h - 0.0010 * hole
    return dict(color=C, rough=r, metal=m, height=h)


def sling_leather(t, wide, col="#33211a", worn="#80583b", thread="#9b7c50", seed=112):
    """The strap made by Outfit.sling()."""
    s, e = t.get("s"), np.minimum(t.get("e"), 1 - t.get("e")) * wide
    C, h, r = st.leather(t, col, worn, 0.6 * step(0.004, 0.0, e) + 0.2 * step(0.2, 1.2, st.n_(t.P, 30, seed - 1, 3)), 1.0, 0.50, seed)
    k, g_ = st.stitch(e, s, 0.0050, 0.0042, 0.0009)
    C = st.mix(st.shade(C, 1 - 0.28 * g_), thread, 0.75 * k)
    return dict(color=C, rough=r, height=h - 0.0004 * g_ + 0.0003 * k)


def shell(t, z, col="#a3301c"):
    """A shotgun shell: a ribbed case and a brass base. z = height from its middle."""
    b = st.metal(t, "#b38b45", "#5a3d1c", 0.26, 3, 0.45)
    case = z > -0.0158
    rib = np.sin(np.arctan2(t.N[:, 0], t.N[:, 1]) * 14)
    C = st.shade(st.base(t, col), 1 + 0.06 * st.n_(t.P, 200, 61, 3))
    C = st.mix(C, "#d9c9ab", 0.35 * step(0.010, 0.0, np.abs(z - 0.006)) * step(0.2, 0.9, st.n_(t.P, 500, 62, 2) + 0.5))
    C = st.mix(C, "#e0b09a", 0.30 * step(0.027, 0.030, z))
    return dict(color=np.where(case[:, None], C, b["color"]).astype(np.float32), rough=np.where(case, 0.42, b["rough"]).astype(np.float32), metal=np.where(case, 0, b["metal"]).astype(np.float32),
                height=np.where(case, 0.00012 * rib, b["height"]).astype(np.float32))


def pouch_paint(t, base="#3a2a1d", worn="#8a6844", thread="#a88a5a", cloth=False, stud=BRASS, seed=140):
    """A pouch made by Outfit.pouch(), of leather or of webbing cloth."""
    u, v, (w, hi) = t.get("pu"), t.get("pv"), t.get("ps")[0]
    flap = v > 1.2
    v = np.where(flap, v - 2, v)
    e = np.where(t.get("pf") > 0.90, np.minimum((0.525 - np.abs(u)) * w, np.where(flap, 9, np.minimum(v + 0.5, 0.5 - v) * hi)), 9)  # only the front is sewn
    if cloth:
        C, h, r = st.cotton(t, base)
        C = st.mix(C, worn, 0.45 * step(0.004, 0.0, t.edge) + 0.18 * step(0.2, 1.2, st.n_(t.P, 24, seed, 3)))
        C = st.shade(C, 1 + 0.05 * np.sin(t.P[:, 2] * 2 * np.pi / 0.0021))
    else:
        C, h, r = st.leather(t, base, worn, 0.55 * step(0.004, 0.0, t.edge) + 0.2 * step(0.2, 1.1, st.n_(t.P, 16, seed, 3)), 1.1, 0.52, seed + 1)
    k, g_ = st.stitch(np.where(flap, np.minimum(e, t.hem), e), np.where((0.525 - np.abs(u)) * w < e + 1e-6, v * hi, u * w), 0.0050, 0.0040, 0.0008)
    C = st.mix(st.shade(C, 1 - 0.28 * g_), thread, 0.70 * k)
    m = np.zeros(len(C), np.float32)
    if stud:
        low = np.where(flap, v, 9)
        d = np.where(flap, np.hypot(u * w, (low - low[flap].min() - 0.10) * hi if flap.any() else 9), 9)
        C, h, r, m = studs(C, h, r, d, 0.0062, stud)
    return dict(color=C, rough=r, metal=m, height=h - 0.0003 * g_ + 0.0002 * k)


def cap_wool(t, col="#2b3a55", pale="#66758e", seed=7):
    """The knitted cap: ribs that run together at the crown."""
    q, kind, up = t.get("th"), t.get("kind"), t.get("t")
    th = np.arctan2(q[:, 1], q[:, 0])
    ribs = np.abs(np.sin(th * 46)) ** 0.6
    fade = np.where(kind > 0.5, step(1.0, 0.75, up), 1)
    y, _, _ = st.knit(th * 0.098, t.P[:, 2], 0.0067, 0.0052)
    fluff, big = st.n_(t.Q, 1100, seed, 2), st.n_(t.Q, 12, seed + 2, 3)
    C = st.shade(st.base(t, col), 1 + 0.05 * big + 0.07 * fluff)
    C = st.shade(C, 0.80 + 0.20 * step(0.0, 0.55, y))
    C = st.shade(C, 1 - 0.30 * (1 - ribs) * fade)
    C = st.mix(C, pale, np.clip(0.10 + 0.14 * ribs * fade + 0.12 * st.n_(t.P, 20, 71, 3), 0, 0.35))
    return dict(color=C, rough=np.full(len(C), 0.95, np.float32), height=0.0001 * fluff + (0.0017 * ribs * fade + 0.0006 * y))


def brass(t):
    return st.metal(t, BRASS, "#4a3317", 0.28, 1, 0.55)


def star(t):
    return st.metal(t, "#b9924f", "#4a3317", 0.28, 2, 0.60)


def steel(t, col=STEEL, rough=0.36, tarnish=0.6):
    return st.metal(t, col, "#3a2d26", rough, 7, tarnish)


def wood(t, col="#6b4526", dark="#3d2614", along=2, seed=150):
    """Turned wood, oiled by hands. along = the axis the grain follows."""
    k = np.ones(3, np.float32)
    k[along] = 0.06
    grain = st.n_(t.P * k, 520, seed, 3)
    C = st.mix(st.base(t, col), dark, np.clip(0.30 + 0.35 * grain, 0, 0.9))
    return dict(color=C, rough=np.clip(0.46 + 0.08 * grain, 0.2, 0.8).astype(np.float32), height=0.00006 * grain)
