"""The American Sniper's gear: a plate carrier with three closed magazine pouches, a microphone on his shoulder, a slim pack on his back, a webbing belt with two pouches, and caps on his knees.
The sizes follow real ones: pouches of 80 by 165 mm for two rifle magazines each, a microphone of 60 by 90 mm on a coiled cord of 12 mm, a pack of 26 by 36 cm."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import carrier
import cloth as c
import gear
import mounts as mt
import sew
import shapes
import stuff as st
from carrier import UP, star
from hunters.sniper import threads as th
from hunters.sniper.threads import Ink
from ink import slab
from skinpaint import step


def soft(x, W, y, r=0.030):
    """Weights of the cloth under each point, averaged over a hand's breadth, so that what lies on it does not crumple."""
    d, i = cKDTree(x).query(y, k=160)
    w = np.exp(-(d / r) ** 2)
    return np.einsum("nk,nkj->nj", w / w.sum(1, keepdims=True), W[i])


def bowl(tree, at, out, half, up=UP, far=0.05, least=(5.0, 1.2), most=(8.5, 3.0), lift=0.12):
    """A smooth mount for something stiff on folded cloth: bent like the cloth below it, but without its folds. half = half its width and height."""
    on = mt.On(tree, at, out, up, far)
    u, v = (w.ravel() for w in np.meshgrid(np.linspace(-half[0], half[0], 9), np.linspace(-half[1], half[1], 11)))
    y = -(on(u, v) - at) @ on.z
    A = np.stack([np.ones(len(u)), u, v, u * u, v * v], 1)
    w = np.linalg.lstsq(A, y, rcond=None)[0]
    w[3:] = np.clip(w[3:], least, most)
    w[0] += np.quantile(y - A @ w, lift)
    return mt.Front(at, out, lambda u, v: w[0] + w[1] * u + w[2] * v + w[3] * u * u + w[4] * v * v, up)


class Sewn:
    """A mount for a patch on folded cloth. It lies where the same spot of the pattern went, so it bends with the cloth but not into its smallest folds.
    at = where each point x of the cloth lies on the patch, side = -1 when the patch is seen from the other side."""

    def __init__(self, x, N, W, at, side, r=0.0080):
        self.x, self.N, self.W, self.at, self.side, self.r = x, N, W, at, side, r
        self.near = cKDTree(at)

    def _mix(self, q):
        d, i = self.near.query(q, k=48)
        w = np.exp(-(d / self.r) ** 2) + 1e-9
        return i, w / w.sum(-1, keepdims=True)

    def __call__(self, u, v, h=0.0):
        u, v, h = np.broadcast_arrays(np.asarray(u, float), v, h)
        i, w = self._mix(np.stack([u * self.side, v], -1))
        n = (self.N[i] * w[..., None]).sum(-2)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        return (self.x[i] * w[..., None]).sum(-2) + n * h[..., None]

    def uv(self, P):
        if not hasattr(self, "table"):
            q = np.stack(np.meshgrid(np.arange(-0.054, 0.054, 0.001), np.arange(-0.036, 0.036, 0.001)), -1).reshape(-1, 2)
            self.table = q, cKDTree(self(q[:, 0], q[:, 1], 0.003))
        q, tree = self.table
        out = np.empty((len(P), 2))
        for at in range(0, len(P), 200000):
            d, i = tree.query(P[at:at + 200000], k=6, workers=4)
            w = 1 / (d + 1e-5) ** 2
            out[at:at + 200000] = (q[i] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
        return out

    def weights(self, y):
        d, i = cKDTree(self.x).query(y, k=48)
        w = np.exp(-(d / 0.008) ** 2) + 1e-9
        return np.einsum("nk,nkj->nj", w / w.sum(1, keepdims=True), self.W[i])


class Rig(carrier.Rig):

    def plates(self):
        """Two bands of velcro and one of webbing above the pouches, and the star every Hunter wears."""
        ring = mt.round_off(self.PLATE, (0.02, 0.02, 0.03, 0.05, 0.016, 0.016, 0.05, 0.03), 3)
        prof = [(0.006, -0.034), (0.0, -0.026), (0.0, 0.0090), (0.0035, 0.0140), (0.0110, 0.0165)]
        pal = self.pal

        def p_front(t):
            k = Ink(t, pal)
            k.cut(np.where(t.h > 0.012, t.v - 0.141, 9), 0.0012, 0.0008, 0.35).sew(np.where(t.h > 0.012, np.abs(t.v - 0.141), 9), t.u, 0.0026)
            for v, w in ((0.113, 0.148), (0.078, 0.176)):
                d = slab(t.u, t.v, w, 0.0250, 0.003, (0, v))
                k.patch(d, 0.0022, "velcro", pal["velcro"], along=t.u, sewn=0.0020)
                for x in np.arange(-w / 2 + 0.030, w / 2 - 0.02, 0.0381):
                    k.cut(np.where(np.abs(t.v - v) < 0.0115, t.u - x, 9), 0.0012, 0.0010, 0.30)
            k.rows(t.u, t.v, (0.038, -0.010, -0.060, -0.110), -0.122, 0.122)
            e = slab(t.u, t.v, 0.040, 0.040, 0.020, (-0.048, 0.0955))
            k.patch(e, 0.0016, "nylon", pal["star"][0], sewn=0)
            k.tint(pal["star"][1], 0.55 * step(0.0015, 0.0008, np.abs(e + 0.0015)))
            s = star(t.u, t.v, 0.0150, (-0.048, 0.0955))
            thread = 0.5 + 0.5 * np.sin((t.u * 0.8 + t.v) * 2 * np.pi / 0.0011)
            k.tint(pal["star"][1], step(0.0003, -0.0003, s) * (0.75 + 0.25 * thread)).up(0.0006 * step(0.0004, -0.0008, s))
            return self.bound(k, t)

        def p_back(t):
            return self.bound(Ink(t, pal).rows(t.u, t.v, (-0.018, -0.068, -0.118), -0.126, 0.126), t)
        for name, m, p, g in (("front plate", self.front, p_front, 0.052), ("back plate", self.back, p_back, 0.0)):
            self.pad(name, m, ring, prof, p, grid=g)

    def anchors(self):
        """Loops of webbing that hold the ends of the shoulder straps on the front plate."""
        pal = self.pal
        for s in (1, -1):
            o = mt.pad(f"strap anchor {s}", self.front, mt.box(0.0660, 0.0230, 0.003, 2, (s * 0.0590, 0.1520)), [(0, 0.008), (0, 0.0215), (0.0016, 0.0245)],
                       lambda t: Ink(t, pal, "web", across=t.u).sew(t.e, t.u, 0.0024).worn(t.e, 0.3, 0.002).done(), W=self.by_height)
            self.add(o)

    def magazines(self, at=(-0.0880, 0.0, 0.0880), low=-0.172, high=0.150, wide=0.0800, deep=0.047):
        """Three pouches with two magazines each, closed by a long lid with a tab to pull."""
        pal, m = self.pal, self.front
        D = 0.0160 + deep
        end = low + 0.064  # where the lids end

        def p_pouch(t, x0):
            k = Ink(t, pal)
            u, v, out = t.u - x0, t.v - low, t.h > D - 0.010
            k.cut(np.where(out, wide / 2 - 0.0055 - np.abs(u), 9), 0.0010, 0.0006, 0.35).sew(np.where(out, wide / 2 - 0.0055 - np.abs(u), 9), v, 0.0022)
            k.cut(np.where(out, v - 0.0085, 9), 0.0010, 0.0006, 0.30).sew(np.where(out, v - 0.0085, 9), u, 0.0022)
            k.cut(np.where(out, 9, np.abs(t.h - 0.040)), 0.0012, 0.0010, 0.35)  # the two magazines stand one behind the other
            k.patch(np.where(out, slab(u, v, 0.0270, 0.060, 0.001, (0, 0.040)), 9), 0.0014, "web", across=v)
            k.up(0.0012 * st.n_(t.P, 30, 861, 3))
            return k.worn(np.minimum(np.abs(t.h - D + 0.003), t.e + 9 * (t.h < 0.04)), 0.26, 0.0032).dust(0.10).done()

        def p_lid(t, x0, L):
            k = Ink(t, pal)
            e = np.minimum(0.043 * (1 - np.abs(t.a)), L - t.s)
            k.over(step(0.0040, 0.0034, e), "web", across=t.s + t.P[:, 0]).cut(e - 0.0042, 0.0010, 0.0006, 0.35).sew(e, t.s, 0.0062)
            u, v = t.a * 0.043, L - t.s - 0.0235  # a square sewn with a cross: under it is the tab
            d = slab(u, v, 0.0240, 0.0200, 0.0008)
            k.sew(np.abs(d), u + v, 0.0).sew(np.where(d < 0, np.abs(u - v * 1.2) * 0.64, 9), u, 0.0).sew(np.where(d < 0, np.abs(u + v * 1.2) * 0.64, 9), u, 0.0)
            k.up(0.0016 * st.n_(t.P, 26, 862, 3) + 0.0004 * np.sin(t.s * 190) * step(0.7, 0.2, np.abs(t.a)))
            return k.worn(e, 0.30, 0.0030).dust(0.10).done()
        for i, x0 in enumerate(at):
            self.pad(f"mag pouch {i}", m, mt.box(wide, high, 0.011, 3, (x0, low + high / 2)), [(0.001, 0.012), (0.0, 0.020), (0.0, D - 0.0090), (0.0040, D - 0.0015), (0.0110, D)], lambda t, x0=x0: p_pouch(t, x0), walls=2, scale=1.05)
            mag = lambda t: Ink(t, pal, "polymer", pal["mag"]).cut(np.abs(t.h - 0.040), 0.0014, 0.0014, 0.6).worn(t.e, 0.3, 0.002).done()
            self.pad(f"magazines {i}", m, mt.box(0.0640, 0.050, 0.004, 2, (x0, low + high - 0.007)), [(0, 0.019), (0, D - 0.0100), (0.0022, D - 0.0080)], mag, walls=1, scale=0.8)
            top = low + high + 0.0205
            path = np.array([(top - 0.012, 0.0165), (top - 0.004, 0.0240), (top, 0.0330), (top - 0.0015, D - 0.0090), (top - 0.0100, D + 0.0010), (top - 0.024, D + 0.0040), (top - 0.048, D + 0.0042), (top - 0.076, D + 0.0038), (end + 0.012, D + 0.0032), (end, D + 0.0006)])
            P = m(np.full(len(path), x0), path[:, 0], path[:, 1])
            T = sew.along(P)
            side = m(np.array(x0 + 0.01), np.array(0.0), np.array(D)) - m(np.array(x0 - 0.01), np.array(0.0), np.array(D))
            N = np.cross(T, side)
            N *= np.sign((N @ m.z).sum())
            L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
            self.add(mt.strip(f"mag lid {i}", P, N, (0.080, 0.084, 0.086, 0.086, 0.086, 0.086, 0.086, 0.086, 0.084, 0.070), 0.0036, lambda t, x0=x0, L=L: p_lid(t, x0, L), W=self.by_height, scale=1.1))
            tab = lambda t, v0=end - 0.0085: Ink(t, pal, "web", across=t.v).cut(np.abs(t.v - v0 + 0.0035), 0.0010, 0.0008, 0.4).worn(t.e, 0.35, 0.002).done()
            self.pad(f"mag tab {i}", m, mt.box(0.0245, 0.0250, 0.002, 2, (x0, end - 0.0085)), [(0, D - 0.003), (0, D + 0.0024), (0.0014, D + 0.0040)], tab)

    def sides(self, rows=(-0.040, -0.088, -0.136), high=0.0465):
        """A band of three rows round each side, and two straps with buckles that join it to the back."""
        pal = self.pal
        ring = [m(np.array([u]), np.array([v]), np.array([0.008])) for m in (self.front, self.back) for u in (-0.131, 0.131) for v in np.linspace(-0.17, 0.05, 36)]
        X = np.concatenate([self.trunk, *ring])
        C = np.array([0, (self.front.at[1] + self.back.at[1]) / 2])
        for i, v in enumerate(rows):
            m = mt.Waist(gear.Round(X, C, self.front.at[2] + v, 0.0015, near=0.026))
            f, b = self.front(np.array([0.112]), np.array([v]), np.array([0.012]))[0], self.back(np.array([-0.118]), np.array([v]), np.array([0.010]))[0]
            s0, s1 = m.uv(np.array([f, b]))[:, 0]
            gap = s1 - 0.062  # the band ends here, the straps go on

            def paint(t, s0=s0, s1=s1, gap=gap):
                k = Ink(t, pal)
                k.rows(t.u, t.v, (0.0,), s0 + 0.004, gap - 0.004, high=0.0255, lift=0.0024, off=s0 + 0.018)
                k.cut(t.u - gap, 0.0016, 0.0016, 0.55)
                return k.dim(0.16 * (t.u > gap)).worn(np.where(t.u < gap, np.minimum(np.abs(t.h - 0.0085), np.abs(t.u - gap + 0.001)), 9), 0.24, 0.002).done()
            o = mt.pad(f"side band {i}", m, mt.dense(mt.box(s1 - s0, high, 0.004, 2, ((s0 + s1) / 2, 0)), 0.026), [(0.0, -0.002), (0.0, 0.0065), (0.0020, 0.0090)], paint, W=self.by_height)
            self.add(o, mt.mirrored(o))
            if i == 1:
                continue
            u = np.linspace(gap - 0.022, s1 + 0.006, 6)
            P = m(u, np.zeros(6), np.full(6, 0.0088))
            N = np.array([m.line.out(m.angle(q)) for q in u])
            o = mt.strip(f"side strap {i}", P, N, 0.0250, 0.0022, lambda t: Ink(t, pal, "web", across=t.s).sew(0.0125 * (1 - np.abs(t.a)), t.s, 0.0022).worn(0.0125 * (1 - np.abs(t.a)), 0.25, 0.002).done(), W=self.by_height)
            self.add(o, mt.mirrored(o))
            black = lambda t: Ink(t, pal, "polymer", pal["mag"]).hole(slab(t.u, t.v, 0.0065, 0.0245, 0.001, (0.0, 0)), 0.0020, 0.6).worn(t.e, 0.28, 0.002).done()
            o = mt.pad(f"side buckle {i}", m.flat(gap + 0.018, 0.0, 0.0105), mt.box(0.0230, 0.0340, 0.004, 2), [(0, -0.003), (0, 0.0046), (0.0016, 0.0064)], black, W=self.by_height)
            self.add(o, mt.mirrored(o))

    def outside(self, P, lift):
        """Move the points of a cord out of the shirt and the plates."""
        x = np.concatenate([self.trunk, *(p.x for p in self.out if "plate" in p.name or "band" in p.name)])
        m = len(self.trunk)
        F = [self.tF[:, [0, 1, 2]], self.tF[:, [0, 2, 3]]]
        for p in self.out:
            if "plate" in p.name or "band" in p.name:
                F.append(p.F + m)
                m += len(p.x)
        tree = c.bvh(x, np.concatenate(F))
        mid = np.array([0, (self.front.at[1] + self.back.at[1]) / 2, 0])
        for _ in range(3):
            for i, p in enumerate(P):
                d = mt.unit((p - mid) * (1, 1, 0))
                h = tree.ray_cast(Vector(p + d * 0.2), Vector(-d), 0.4)[0]
                if h is not None:
                    P[i] = p + d * max((np.array(h) - p) @ d + lift, 0)
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        return P

    def microphone(self):
        """A microphone clipped to his left shoulder strap, and the coiled cord that runs under his arm."""
        pal = self.pal
        P, N = self.strap
        at, n = P[3] * 0.5 + P[2] * 0.5 + (0.004, 0, 0), mt.unit(N[2] + N[3] + (0.1, -0.5, 0))
        m = mt.Flat(at + n * 0.0120, n, P[4] - P[2] + (0.012, 0, 0))
        W = lambda x: np.repeat(self.by_height(at[None]), len(np.atleast_2d(x)), 0)

        def paint(t):
            k = Ink(t, pal, "polymer", "#3a3b3d", rough=0.50)
            on = t.h > 0.024
            d = np.where(on, slab(t.u, t.v, 0.036, 0.034, 0.005, (0, 0.006)), 9)
            k.cut(np.abs(d), 0.0010, 0.0008, 0.40)
            for v in np.arange(-0.006, 0.0195, 0.0042):  # the slots in front of the loudspeaker
                k.cut(np.where(d < -0.003, t.v - v, 9), 0.0013, 0.0014, 0.65)
            k.cut(np.abs(t.h - 0.0165), 0.0011, 0.0009, 0.45)
            k.cut(np.where(on, np.abs(t.v + 0.0230), 9), 0.0010, 0.0008, 0.35)
            return k.worn(np.minimum(t.e + 9 * (t.h < 0.022), np.abs(t.h - 0.027)), 0.26, 0.0026).done()
        ring = mt.round_off([(-0.0235, -0.042), (0.0235, -0.042), (0.0285, -0.016), (0.0290, 0.026), (0.0240, 0.042), (-0.0240, 0.042), (-0.0290, 0.026), (-0.0285, -0.016)], 0.007, 3)
        self.add(mt.pad("microphone", m, ring, [(0.002, -0.004), (0, 0.0020), (0, 0.0235), (0.0036, 0.0290)], paint, W=W, walls=2, scale=1.3))
        black = lambda t: Ink(t, pal, "polymer", "#242527", rough=0.5).done()
        o = mt.pad("talk key", mt.Flat(m(np.array(0.0288), np.array(0.008), np.array(0.0125)), m.x, m.y), mt.box(0.0120, 0.034, 0.004, 2), [(0, -0.003), (0, 0.0022), (0.0012, 0.0034)], black, W=W)
        self.add(o)
        p0, p1 = m(np.array(0.002), np.array(-0.040), np.array(0.012)), m(np.array(0.004), np.array(-0.058), np.array(0.010))
        way = [p0, p1] + [self.front(np.array(u), np.array(v), np.array(h)) for u, v, h in ((0.104, 0.060, 0.020), (0.124, 0.020, 0.016), (0.142, -0.010, 0.004), (0.155, -0.030, -0.018))]
        n = 32
        Q = self.outside(mt.smooth(way, n), 0.0085)
        Q[0] = p0
        r = np.full(n, 0.0062)
        r[:4] = 0.0046, 0.0052, 0.0048, 0.0056  # the sleeve where it leaves the microphone
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
        ang = np.tile(np.arange(6) * np.pi / 3, n)

        def coil(t):
            turn = np.arctan2(t.get("sa"), t.get("ca")) / (2 * np.pi)
            w = np.abs(np.mod(t.get("s") / 0.0040 + turn, 1) - 0.5) * 2  # 0 on the crest of a winding
            on = t.get("s") > L[3]
            k = Ink(t, pal, "polymer", "#2b2c2e", rough=0.42)
            return k.dim(0.60 * step(0.62, 0.98, w) * on).up(0.0019 * np.sqrt(np.clip(1 - w ** 2, 0, 1)) * on).done()
        v, f = shapes.tube(Q, r, 6)
        lab, glue = sew.slit(a.tris(f), 6, n, 3)
        self.add(a.Piece("coiled cord", v, a.tris(f), a.hi(v, f, s=np.repeat(L, 6).astype(np.float32), ca=np.cos(ang).astype(np.float32), sa=np.sin(ang).astype(np.float32)), lab, coil, 1.25, glue, W=self.by_height(v)))

    def belt(self, z, wide=0.046, thick=0.0060):
        """A belt of plain webbing with a black buckle."""
        pal = self.pal
        line = gear.Round(np.concatenate([self.trunk, self.trousers["x"]]), np.array([0, self.hips[1] + 0.004]), z, 0.0030, near=0.026)
        self.waist, inner = mt.Waist(line, thick), mt.Waist(line)

        def paint(t):
            u, v = inner.uv(t.P).T.astype(np.float32)
            e = wide / 2 - np.abs(v)
            k = Ink(t, pal, "web", across=u)
            k.cut(np.abs(np.abs(v) - 0.0115), 0.0008, 0.0003, 0.16)
            for q in (0.052, 0.094):
                k.cut(np.abs(np.abs(u) - q), 0.0012, 0.0010, 0.45).sew(np.where(np.abs(u) < q, q - np.abs(u), 9), v, 0.0030)
            return k.worn(e, 0.30, 0.0026).dust(0.08).done()
        self.add(line.belt("belt", paint, wide, thick, self.pelvis, n=44, scale=1.05))
        half = [(0.0, 0.0200), (0.012, 0.0190), (0.018, 0.0255), (0.0385, 0.0262), (0.0385, -0.0262), (0.018, -0.0255), (0.012, -0.0190), (0.0, -0.0200)]
        ring = mt.round_off(half + [(-q, w) for q, w in half[1:7]][::-1], 0.004, 2)

        def p_buckle(t):
            k = Ink(t, pal, "polymer", "#38393b", rough=0.48)
            k.cut(np.abs(np.abs(t.u) - 0.0155) + 9 * (np.abs(t.v) > 0.020), 0.0012, 0.0012, 0.5)
            k.cut(slab(t.u, t.v, 0.016, 0.030, 0.006), 0.0010, 0.0008, 0.4)
            k.hole(slab(np.abs(t.u), t.v, 0.0055, 0.0400, 0.002, (0.0320, 0)), 0.0026, 0.55)
            return k.worn(np.minimum(t.e, np.abs(t.h - 0.0110)), 0.34, 0.0024).done()
        self.add(mt.pad("belt buckle", mt.Waist(line, thick + 0.0008), ring, [(0, -0.003), (0, 0.0080), (0.0030, 0.0115)], p_buckle, W=self.pelvis, scale=1.2))

    def loops(self, at, paint, wide=0.0170, high=0.064):
        """The loops of the trousers, over the belt. paint(t) = the cloth of the trousers."""
        for i, u in enumerate(at):
            v, h = np.array([-0.5, -0.46, -0.32, 0.0, 0.32, 0.46, 0.5]) * high, np.array([-0.0140, -0.0050, 0.0022, 0.0030, 0.0022, -0.0050, -0.0140])
            P = self.waist(np.full(7, u), v, h)
            self.add(mt.strip(f"belt loop {i}", P, np.repeat(self.waist.line.out(self.waist.angle(u))[None], 7, 0), wide, 0.0022, paint, W=self.pelvis, scale=0.9))

    def snap(self, m, at, h, W):
        """A press stud."""
        v, f = sew.lathe([(0.0062, -0.001), (0.0062, 0.0010), (0.0044, 0.0022), (0.0005, 0.0026)], 10)
        x = m(v[:, 0] + at[0], v[:, 1] + at[1], v[:, 2] + h)
        o = sew.solid("snap", x, sew.outward(x, f), lambda t: Ink(t, self.pal, "polymer", self.pal["buckle"]).done(), 0.8, None)
        o.W = W(x)
        self.add(o)

    def hip_pouches(self, u=0.292, w=0.100, h=0.136, d=0.040, drop=0.020):
        """A soft pouch on each hip, round below, with a lid that a strap and a press stud hold down."""
        pal = self.pal
        ring = mt.round_off([(-w / 2 + 0.004, -h / 2), (w / 2 - 0.004, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], (0.030, 0.030, 0.014, 0.014), 4)
        low = h / 2 - 0.066
        lid = mt.round_off([(-w / 2 - 0.0015, low), (w / 2 + 0.0015, low), (w / 2 + 0.0025, h / 2 + 0.004), (-w / 2 - 0.0025, h / 2 + 0.004)], (0.022, 0.022, 0.016, 0.016), 4)
        puff = lambda k: lambda u, v: k * np.clip(1 - (u / (w / 2)) ** 2, 0, 1) * np.clip(1 - (v / (h / 2)) ** 2, 0, 1)

        def p_box(t):
            k = Ink(t, pal)
            out = np.where(t.h > d * 0.85, t.e, 9)
            k.cut(out - 0.0060, 0.0011, 0.0007, 0.34).sew(out, st.run(t.P), 0.0082)
            k.cut(np.where(t.h < d * 0.85, np.abs(t.h - d * 0.45), 9), 0.0013, 0.0009, 0.34)
            k.up(0.0014 * st.n_(t.P, 30, 865, 3))
            return k.worn(np.abs(t.h - d * 0.93), 0.26, 0.0035).dust(0.14).done()

        def p_lid(t):
            k = Ink(t, pal)
            out = np.where(t.h > d * 0.9, t.e, 9)
            k.over(step(0.0044, 0.0038, out), "web", across=t.u + t.v).cut(out - 0.0046, 0.0010, 0.0006, 0.35).sew(out, t.u + t.v, 0.0066)
            k.up(0.0014 * st.n_(t.P, 28, 866, 3))
            return k.worn(np.minimum(out, np.abs(t.h - d * 1.05)), 0.30, 0.0030).dust(0.08).done()
        for s, side in ((1, "left"), (-1, "right")):
            m = self.waist.flat(s * u, -drop, 0.0)
            self.add(mt.pad(f"hip pouch {side}", m, ring, [(0.003, -0.026), (0.0, -0.004), (-0.0015, d * 0.45), (0.0, d * 0.78), (0.0050, d * 0.95), (0.0130, d)], p_box, W=self.pelvis, walls=3, grid=0.034, rise=puff(0.004)),
                     mt.pad(f"hip lid {side}", m, lid, [(0.0, d * 0.08), (0.0, d * 0.90), (0.0042, d + 0.0040), (0.0120, d + 0.0060)], p_lid, W=self.pelvis, walls=1, grid=0.034, rise=puff(0.005)),
                     mt.pad(f"hip tab {side}", m, mt.round_off([(-0.0115, low - 0.020), (0.0115, low - 0.020), (0.0115, low + 0.032), (-0.0115, low + 0.032)], 0.004, 2), [(0, d - 0.001), (0, d + 0.0098), (0.0012, d + 0.0112)],
                            lambda t: Ink(t, pal, "web", across=t.v).sew(t.e, t.v, 0.0022).worn(t.e, 0.3, 0.002).done(), W=self.pelvis))
            self.snap(m, (0.0, low + 0.009), d + 0.0112, self.pelvis)

    def flags(self, x, F, W, arm, down, round_, patch):
        """The flag on both upper arms, a patch of its own on the flap of the pocket. The stars always lead, so the right arm shows it mirrored."""
        pal, (w, h) = self.pal, (0.090, 0.056)
        for s in (1, -1):
            on = (arm > 0.9) & (x[:, 0] * s > 0) & (np.abs(round_) < 0.12) & (np.abs(down - 0.11) < 0.10)
            m = Sewn(x[on], c.normals(x, F)[on], W[on], patch(round_[on], down[on]), -s)

            def paint(t, s=s):
                k = Ink(t, pal, "web", "#b59a6e", across=t.u + 0.4 * t.v)
                u, v = -t.u * s, t.v  # u to the front of the arm
                inn = t.e > 0.0026
                high = (h - 0.0052) / 13
                f = (h / 2 - 0.0026 - v) / high
                row = np.floor(f)
                dark = step(-0.00025, 0.00025, (0.5 - np.abs(np.mod(f, 2) - 0.5)) * high)  # every other stripe, with soft edges
                k.tint("#47362a", 0.95 * inn * dark)
                wide = 0.40 * (w - 0.0052)
                a_, b_ = (w / 2 - 0.0026 - u) / (wide / 6), (h / 2 - 0.0026 - v) / ((h - 0.0052) * 7 / 13 / 5)
                box = inn & (a_ < 6) & (row < 7)
                k.tint("#474733", 1.0 * box)
                i, j = np.floor(a_), np.floor(b_)
                q = star((a_ - i - 0.5) * wide / 6, (b_ - j - 0.5) * (h - 0.0052) * 7 / 13 / 5 * -1, 0.0023)
                k.tint("#b59a6e", 0.95 * box * step(0.00025, -0.00025, q))
                k.up(0.00030 * (np.mod(row, 2) == 0) * inn).up(0.0005 * step(0.0026, 0.0018, t.e)).cut(np.abs(t.e - 0.0027), 0.0006, 0.0004, 0.35)
                return k.worn(t.e, 0.25, 0.002).done()
            o = mt.pad("flag " + "lr"[s < 0], m, mt.box(w, h, 0.003, 2), [(0, 0.0), (0, 0.0034), (0.0010, 0.0044)], paint, W=m.weights, grid=0.0170, scale=1.5)
            self.add(o)

    def pack(self):
        """A slim pack with round shoulders, as flat as a plate: six rows of webbing, a bound edge, a zip round it, a handle, and a drinking hose down its side."""
        pal, m, D = self.pal, self.back, 0.060
        ring = mt.round_off([(-0.112, -0.182), (0.112, -0.182), (0.128, -0.160), (0.128, 0.080), (0.112, 0.160), (0.070, 0.190), (-0.070, 0.190), (-0.112, 0.160), (-0.128, 0.080), (-0.128, -0.160)], (0.03, 0.03, 0.03, 0.05, 0.05, 0.045, 0.045, 0.05, 0.05, 0.03), 3)
        rows = (0.078, 0.033, -0.012, -0.057, -0.102)

        def paint(t):
            k = Ink(t, pal)
            out = t.h > D * 0.92
            k.zip(np.where(t.v > -0.15, t.h - 0.034, 9), np.where(np.abs(t.u) > 0.100, t.v, t.u), 0.0062)
            u = np.where(out, t.u, 9)
            k.rows(u, t.v, (0.132,), -0.088, 0.088).rows(u, t.v, rows, -0.096, 0.096)
            k.patch(np.where(out, slab(t.u, t.v, 0.038, 0.0235, 0.002, (0, 0.132)), 9), 0.0026, "velcro", "#75715c", sewn=0.0020)
            e = np.where(out, t.e, 9)
            k.cut(e - 0.0150, 0.0014, 0.0008, 0.35).sew(e, st.run(t.P), 0.0172).up(0.0016 * np.exp(-((e - 0.0105) / 0.0026) ** 2))
            k.up(0.0014 * st.n_(t.P, 20, 871, 3) * out)
            return k.worn(np.abs(t.h - D), 0.26, 0.005).dust(0.10).done()
        puff = lambda u, v: 0.006 * np.clip(1 - (u / 0.128) ** 2, 0, 1) * np.clip(1 - (v / 0.19) ** 2, 0, 1)
        self.pad("pack", m, ring, [(0.004, 0.010), (0.0, 0.016), (-0.002, 0.036), (0.002, D - 0.005), (0.0095, D + 0.001), (0.019, D + 0.003)], paint, walls=3, grid=0.049, rise=puff, fine=0.006, scale=1.05)

        for i, v in enumerate((0.062, 0.034)):  # two sliders on his right side, with pullers of cord
            f = mt.Flat(m(np.array(-0.1300), np.array(v), np.array(0.034)), -m.x, m.y)
            self.add(*th.slider(f"pack zip {i}", f, self.by_height, pal, 1.15, long=0.0300, cord="#7d6f52"))

        def tube(name, P, r, k, paint, parts=1):
            v, f = shapes.tube(P, r, k)
            lab, glue = sew.slit(a.tris(f), k, len(P), parts)
            self.add(a.Piece(name, v, a.tris(f), a.hi(v, f), lab, paint, 0.9, glue, W=self.by_height(v)))
        web = lambda t: Ink(t, pal, "web", across=st.run(t.P)).done()
        q = np.linspace(0, np.pi, 11)
        P = m(0.048 * np.cos(q), 0.176 + 0.044 * np.sin(q) ** 0.75, 0.030 + 0.004 * np.sin(q))
        tube("handle", P, np.interp(np.arange(11), [0, 2, 8, 10], [0.0050, 0.0068, 0.0068, 0.0050]), 6, web)
        way = m(np.array([0.078, 0.110, 0.132, 0.1375, 0.1370, 0.1380]), np.array([0.186, 0.172, 0.120, 0.060, 0.010, -0.020]), np.array([0.028, 0.034, 0.040, 0.042, 0.042, 0.046]))
        tube("hose", mt.smooth(way, 14), 0.0052, 6, web, 2)
        tube("hose end", mt.smooth(way[-1] + np.array([(0, 0, 0.008), (0, 0, 0), (0, 0.001, -0.014)]), 4), np.array([0.0070, 0.0078, 0.0078, 0.0050]), 6, lambda t: Ink(t, pal, "polymer", pal["hard"]).done())

    def knees(self):
        """Smooth hard caps with six rivets and a notch on each side."""
        pal, q, knee = self.pal, self.trousers, self.B["calf_l"][1]
        m = bowl(carrier.c_tree(self), np.array([knee[0], knee[1] - 0.05, knee[2] - 0.004]), mt.unit((0.07, -1, 0.06)), (0.050, 0.080), far=0.12)
        t = np.linspace(0, 2 * np.pi, 22, endpoint=False)
        ring = np.stack([0.0660 * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.72 * (1 - 0.05 * np.sin(t)), 0.0930 * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** 0.78], 1)

        def paint(t):
            k = Ink(t, pal, "polymer", pal["cap"], rough=0.58)
            on = t.h > 0.0110
            for s in (1, -1):  # the straps used to go in here
                d = np.where(on, np.hypot(np.maximum(0.052 - s * t.u, 0), (t.v + 0.012)) - 0.0100, 9)
                k.cut(np.abs(d), 0.0016, 0.0014, 0.45).dim(0.18 * step(0.0, -0.001, d)).up(-0.0010 * step(0.0005, -0.0012, d))
            for x, y in ((0.037, 0.062), (0.052, 0.022), (0.043, -0.052)):
                r = np.where(on, np.hypot(np.abs(t.u) - x, t.v - y), 9)
                k.tint(pal["eyelet"], 0.85 * step(0.0044, 0.0038, r)).up(0.0012 * np.sqrt(np.clip(1 - (r / 0.0044) ** 2, 0, 1))).cut(np.abs(r - 0.0049), 0.0009, 0.0008, 0.50)
            k.over(step(0.0090, 0.0080, t.h), "nylon")
            n = np.abs(st.n_(t.P, 55, 733, 2))
            k.tint(pal["pale"], 0.34 * np.exp(-(n / 0.05) ** 2) * step(0.06, 0.0, np.hypot(t.u, t.v)))
            return k.worn(np.minimum(np.abs(t.h - 0.0165), t.e + 9 * ~on), 0.36, 0.0040).dust(0.20).done()
        row = np.zeros(len(self.names))  # half and half, so that joints.py shares it out between shin, knee and thigh like the cloth below
        row[[self.names.index("thigh_l"), self.names.index("calf_l")]] = 0.5
        W = lambda x: np.repeat(row[None], len(x), 0)
        rise = lambda u, v: 0.004 * np.clip(1 - (u / 0.067) ** 2, 0, 1) * np.clip(1 - (v / 0.095) ** 2, 0, 1)
        o = mt.pad("knee cap", m, ring, [(0.0, -0.014), (-0.002, 0.0060), (0.0005, 0.0115), (0.0050, 0.0170), (0.0140, 0.0210)], paint, W=W, grid=0.030, rise=rise, scale=1.1)
        other = mt.mirrored(o)
        other.W = sew.mirror_weights(o.W, self.names)
        self.add(o, other)
