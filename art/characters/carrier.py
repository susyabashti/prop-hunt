"""What soldiers wear on the body: a plate carrier with magazines, straps and side bands, a radio, a padded belt with pouches, and what hangs behind: a day pack or a flat panel.
Sizes follow real ones: plates of 25 by 30 cm, webbing of 25 mm in rows 50 mm apart, sewn every 38 mm, magazines of 60 by 26 mm."""
import numpy as np
from mathutils import Vector

import assemble as a
import cloth as c
import gear
import mounts as mt
import sew
import shapes
import skel
import stuff as st
from ink import Ink, slab
from skinpaint import step

UP = np.array([0, 0, 1.0])


def star(u, v, r=0.016, at=(0, 0)):
    """Distance to a five-pointed star: below 0 inside."""
    x, y = u - at[0], v - at[1]
    q = np.hypot(x, y)
    t = np.abs(np.mod(np.arctan2(x, y) + np.pi / 5, 2 * np.pi / 5) - np.pi / 5)
    p = np.stack([q * np.cos(t), q * np.sin(t)], 1)
    a_, b_ = np.array([r, 0.0]), 0.42 * r * np.array([np.cos(np.pi / 5), np.sin(np.pi / 5)])
    e = b_ - a_
    n = np.array([-e[1], e[0]]) / np.linalg.norm(e)
    return ((p - a_) @ n * np.sign(n[0] + 1e-9)).astype(np.float32)


class Rig:
    """Collects the gear of one soldier. shirt, trousers = the draped clothes it lies on; B = bones; W, x = weights of the body."""

    def __init__(self, H, B, shirt, trousers, pal, top=0.095, tall=0.350):
        self.H, self.B, self.pal, self.out = H, B, pal, []
        self.bx, _, self.bW = c.surface(H, 1)
        names = self.names = skel.weights()[1]
        trunk = shirt["arm"] < 0.35
        F = shirt["F"]
        self.trunk, self.tF = c.compact(shirt["x"], F[trunk[F].all(1)])[:2]
        self.tree = c.bvh(self.trunk, self.tF)
        self.neck, self.hips = B["neck_01"][1], B["pelvis"][1]
        self.hi, self.lo = self.neck[2] - top, self.neck[2] - top - tall
        # the plates and all that is fixed on them move as one: their weights depend on the height alone
        keep = [i for i, k in enumerate(names) if k in ("pelvis", "spine_01", "spine_02", "spine_03")]
        mid = np.abs(self.bx[:, 0]) < 0.10
        z = np.linspace(self.hips[2] - 0.05, self.neck[2] + 0.05, 40)
        T = np.array([self.bW[mid & (np.abs(self.bx[:, 2] - q) < 0.02) & (self.bx[:, 2] < self.neck[2] - 0.03)][:, keep].mean(0) if q < self.neck[2] - 0.05 else np.zeros(len(keep)) for q in z])
        for i in range(1, len(T)):
            if T[i].sum() < 0.3:
                T[i] = T[i - 1]
        T = T / T.sum(1, keepdims=True)
        self.z, self.T, self.keep = z, T, keep
        self.front, self.back = self.stiff(-1), self.stiff(1)
        self.trousers = trousers

    def by_height(self, x):
        """Weights of things on the plates."""
        x = np.atleast_2d(x)
        W = np.zeros((len(x), len(self.names)))
        for j, i in enumerate(self.keep):
            W[:, i] = np.interp(x[:, 2], self.z, self.T[:, j])
        return W

    def pelvis(self, x):
        W = np.zeros((len(np.atleast_2d(x)), len(self.names)))
        W[:, self.names.index("pelvis")] = 1
        return W

    def stiff(self, s, curve=1.15, clear=0.0050):
        """A smooth, hard surface in front of the chest (s = -1) or behind the back (1), as a mount. u = 0 in the middle, v = 0 at mid height."""
        zm = (self.hi + self.lo) / 2
        g = np.stack(np.meshgrid(np.linspace(-0.105, 0.105, 15), np.linspace(self.lo + 0.01, self.hi - 0.01, 22)), -1).reshape(-1, 2)
        y = []
        for x_, z_ in g:
            h = self.tree.ray_cast(Vector((x_, s, z_)), Vector((0, -s, 0)))[0]
            y.append(h.y if h is not None else np.nan)
        y = np.array(y)
        ok = np.isfinite(y)
        g, y = g[ok], y[ok]
        v = g[:, 1] - zm
        A = np.stack([np.ones(len(v)), v, v * v], 1)
        w = y + s * curve * g[:, 0] ** 2
        k = np.linalg.lstsq(A, w, rcond=None)[0]
        k[2] = np.clip(k[2], -0.5, 0.5)
        k[0] += s * ((w - A @ k) * s).max() + s * clear
        fn = lambda u, v: -s * (k[1] * v + k[2] * v * v) + curve * np.clip(u, -0.16, 0.16) ** 2
        return mt.Front((0, k[0], zm), (0, s, 0), fn)

    def pad(self, name, mount, ring, prof, paint, W=None, **how):
        self.out.append(mt.pad(name, mount, ring, prof, paint, W=W or self.by_height, **how))
        return self.out[-1]

    def add(self, *ps):
        self.out += ps

    # -------- the carrier

    PLATE = np.array([(-0.088, -0.175), (0.088, -0.175), (0.130, -0.140), (0.132, 0.055), (0.072, 0.170), (-0.072, 0.170), (-0.132, 0.055), (-0.130, -0.140)])

    def plates(self, star_=0.050):
        ring = mt.round_off(self.PLATE, (0.02, 0.02, 0.03, 0.05, 0.016, 0.016, 0.05, 0.03), 3)
        prof = [(0.006, -0.034), (0.0, -0.026), (0.0, 0.0090), (0.0035, 0.0140), (0.0110, 0.0165)]
        pal = self.pal

        def p_front(t):
            k = Ink(t, pal)
            k.patch(slab(t.u, t.v, 0.060, 0.024, 0.003, (0, 0.152)), 0.0016, "web", along=t.u, across=t.u)
            k.rows(t.u, t.v, (0.032, -0.018, -0.068, -0.118), -0.126, 0.126)
            d = slab(t.u, t.v, 0.166, 0.068, 0.004, (0, 0.092))
            k.patch(d, 0.0022, "velcro", along=t.u + t.v)
            if star_ is not None:  # the star every Hunter wears, here sewn in the colours of the cloth
                e = slab(t.u, t.v, 0.046, 0.046, 0.023, (star_, 0.092))
                k.patch(e, 0.0014, "nylon", pal["star"][0], sewn=0)
                k.tint(pal["star"][1], 0.55 * step(0.0016, 0.0008, np.abs(e + 0.0016)))
                s = star(t.u, t.v, 0.0175, (star_, 0.092))
                thread = 0.5 + 0.5 * np.sin((t.u * 0.8 + t.v) * 2 * np.pi / 0.0011)
                k.tint(pal["star"][1], step(0.0003, -0.0003, s) * (0.75 + 0.25 * thread)).up(0.0006 * step(0.0004, -0.0008, s))
            return self.bound(k, t)

        def p_back(t):
            k = Ink(t, pal)
            k.rows(t.u, t.v, (0.082, 0.032, -0.018, -0.068, -0.118), -0.126, 0.126)
            return self.bound(k, t)
        for name, m, p, g in (("front plate", self.front, p_front, 0.052), ("back plate", self.back, p_back, 0.0)):
            self.pad(name, m, ring, prof, p, grid=g)

    def bound(self, k, t, w=0.0095):
        """Edges bound with tape, and sides of cloth."""
        rim = step(0.0100, 0.0125, t.h) * step(w, w - 0.0006, t.e)
        k.over(rim, "web", across=t.u + t.v).up(0.0008 * rim).cut(np.where(t.h > 0.011, np.abs(t.e - w), 9), 0.0010, 0.0006, 0.4).sew(np.where(t.h > 0.011, w - t.e, 9), st.run(t.P), 0.0021, 0.0036)
        return k.worn(np.abs(t.h - 0.0140), 0.25, 0.0025).done()

    def shoulders(self, wide=0.058, thick=0.0115):
        """Padded straps from the front plate over the shoulders to the back plate."""
        pal = self.pal
        f, b = self.front(np.array(0.058), np.array(0.150), np.array(0.010)), self.back(np.array(-0.066), np.array(0.140), np.array(0.008))
        mid = np.array([0, (f[1] + b[1]) / 2, self.neck[2] - 0.15])
        m = self.trunk[self.tF].mean(1)
        tree = c.bvh(self.trunk, self.tF[~((np.abs(m[:, 0]) < 0.078) & (m[:, 2] > self.neck[2] - 0.012 + 0.36 * (m[:, 1] - self.neck[1])))])  # without the collar, which stands free between the straps
        xs = lambda y: np.interp(y, [f[1], mid[1] - 0.02, mid[1] + 0.04, b[1]], [f[0], 0.104, 0.104, b[0]])
        t0, t1 = (np.arctan2(q[1] - mid[1], q[2] - mid[2]) for q in (f, b))
        th = np.linspace(t0, t1, 61)
        P = []
        for q in th:
            d = np.array([0, np.sin(q), np.cos(q)])
            best = 0.03
            for o in np.linspace(-0.5, 0.5, 5) * wide * 0.9:
                y = mid[1]
                for _ in range(4):
                    h = tree.ray_cast(Vector(np.array([xs(y) + o, mid[1], mid[2]]) + d * 0.5), Vector(-d), 0.5)[3]
                    y = mid[1] + d[1] * (0.5 - h if h is not None else 0.1)
                best = max(best, 0.5 - h if h is not None else 0)
            P.append(mid * (0, 1, 1) + d * (best + 0.0035))
        P = np.array(P)
        P[0], P[-1] = f * (0, 1, 1), b * (0, 1, 1)
        from scipy.spatial import ConvexHull
        h = ConvexHull(P[:, 1:]).vertices
        h = np.sort(h[(h >= 0)])
        P = P[h]
        P = mt.smooth(P, 15)
        for _ in range(2):
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        P[:, 0] = xs(P[:, 1])
        T = sew.along(P)
        near = np.array([tree.find_nearest(Vector(q))[1] for q in P])
        N = np.cross(T, (1.0, 0, 0))
        N *= np.sign((N * (P - mid)).sum(1, keepdims=True))
        N = N * 0.6 + 1.6 * near * step(0.05, 0.03, np.array([tree.find_nearest(Vector(q))[3] for q in P]))[:, None] * step(self.hi - 0.04, self.hi + 0.02, P[:, 2])[:, None]  # it lies as steep as the shoulder
        for _ in range(4):
            N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
        N -= T * (N * T).sum(1, keepdims=True)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        O = np.array([-0.5, -0.25, 0, 0.25, 0.5])
        for _ in range(5):  # it settles on the shoulder, and rolls until it lies as the shoulder slopes
            S, drop, roll = np.cross(N, T), np.zeros(len(P)), np.zeros(len(P))
            for i in range(1, len(P) - 1):
                h = [tree.ray_cast(Vector(P[i] + S[i] * o * wide + N[i] * 0.06), Vector(-N[i]), 0.2)[3] for o in O]
                there = np.array([q is not None for q in h])
                if there.sum() > 2:
                    roll[i] = np.polyfit(O[there] * wide, np.array([q for q in h if q is not None]), 1)[0]
            for _ in range(2):
                roll[1:-1] = (roll[:-2] + 2 * roll[1:-1] + roll[2:]) / 4
            N = N + S * np.clip(roll, -0.5, 0.5)[:, None] * 0.8
            N /= np.linalg.norm(N, axis=1, keepdims=True)
            S = np.cross(N, T)
            for i in range(1, len(P) - 1):
                h = [tree.ray_cast(Vector(P[i] + S[i] * o * wide + N[i] * 0.06), Vector(-N[i]), 0.2)[3] for o in (-0.5, -0.25, 0, 0.25, 0.5)]
                drop[i] = min((q for q in h if q is not None), default=0.06) - 0.06 - 0.0025
            drop = drop * np.where(drop > 0, step(self.hi - 0.01, self.hi + 0.05, P[:, 2]), 1)
            drop[1:-1] = np.minimum(drop[1:-1], (drop[:-2] + 2 * drop[1:-1] + drop[2:]) / 4)
            P = P - N * drop[:, None]
        arm = self.names.index("clavicle_l")

        def W(x):
            w = self.by_height(x)
            k = 0.45 * step(self.hi - 0.02, self.neck[2] - 0.04, x[:, 2])
            w = w * (1 - k)[:, None]
            w[:, arm] += k
            return w
        L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()

        def paint(t):
            k = Ink(t, pal)
            x, s = t.a * wide / 2, t.s
            k.sew(wide / 2 - np.abs(x) - 0.001, s, 0.0048)
            d = np.abs(x) - 0.0190  # a band of webbing down the middle, doubled at the front
            k.patch(np.where(t.get("h_") > thick * 0.8, d, 9), 0.0016, "web", along=s, across=s)
            for q in np.arange(0.018, L - 0.01, 0.040):  # held down every 40 mm
                e = np.maximum(np.abs(s - q) - 0.0042, d)
                k.patch(np.where(t.get("h_") > thick * 0.8, e, 9), 0.0012, "web", sewn=0, across=x)
            return k.worn(np.abs(wide / 2 - np.abs(x)), 0.22, 0.003).done()
        for i, m, u, v in ((0, self.front, 0.058, (0.131, 0.158)), (-1, self.back, -0.066, (0.126, 0.154))):  # both ends are sewn flat on the plates
            e = [m(np.array(u), np.array(q_), np.array(0.0150)) for q_ in v]
            P, N = (np.concatenate([[e[0], e[1]], P[1:]]), np.concatenate([[m.z, m.z * 0.8 + N[0] * 0.2], N[1:]])) if i == 0 else (np.concatenate([P[:-1], [e[1], e[0]]]), np.concatenate([N[:-1], [m.z * 0.8 + N[-1] * 0.2, m.z]]))
        for _ in range(2):
            N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
        q = mt.strip("shoulder strap", P, N, wide, thick, paint, W=W, parts=2)
        # the height of each point of the detailed strap above the shirt side
        base = np.stack([np.interp(np.linspace(0, len(P) - 1, (len(P) - 1) * 5 + 1), np.arange(len(P)), P[:, j]) for j in range(3)], 1)
        nn = np.stack([np.interp(np.linspace(0, len(P) - 1, (len(P) - 1) * 5 + 1), np.arange(len(P)), N[:, j]) for j in range(3)], 1)
        m = len(q.hi["x"]) // len(base)
        q.hi["h_"] = ((q.hi["x"] - np.tile(base, (m, 1))) * np.tile(nn, (m, 1))).sum(1).astype(np.float32)
        self.add(q, mt.mirrored(q))
        self.strap = P, N
        for i, big in ((2, 1), (4, 0)):  # ladder buckles
            m = mt.Flat(P[i] + N[i] * thick, N[i], P[i + 1] - P[i - 1])
            o = mt.pad(f"ladder {i}", m, mt.box(0.0485, 0.0165, 0.004, 2), [(0, -0.001), (0, 0.0045), (0.0016, 0.0062)],
                       lambda t: Ink(t, pal, "polymer", pal["hard"]).hole(slab(t.u, t.v, 0.037, 0.0032, 0.001, (0, 0.0012)), 0.002, 0.65).worn(t.e, 0.3, 0.002).done(), W=lambda x, p=P[i]: np.repeat(W(p[None]), len(x), 0))
            self.add(o, mt.mirrored(o))

    def sides(self, rows=(-0.055, -0.140), high=0.046, style="gun"):
        """Bands round the sides that hold both plates together."""
        pal = self.pal
        ring = [self.front(np.array([u]), np.array([v]), np.array([0.008])) for u in (-0.131, 0.131) for v in np.linspace(-0.17, 0.05, 36)]
        ring += [self.back(np.array([u]), np.array([v]), np.array([0.008])) for u in (-0.131, 0.131) for v in np.linspace(-0.17, 0.05, 36)]
        X = np.concatenate([self.trunk, *ring])
        C = np.array([0, (self.front.at[1] + self.back.at[1]) / 2])
        zm = self.front.at[2]
        for i, v in enumerate(rows):
            line = gear.Round(X, C, zm + v, 0.0015, near=0.026)
            m = mt.Waist(line)
            f, b = self.front(np.array([0.112]), np.array([v]), np.array([0.012]))[0], self.back(np.array([-0.118]), np.array([v]), np.array([0.010]))[0]
            s0, s1 = m.uv(np.array([f, b]))[:, 0]
            w = s1 - s0
            ring_ = mt.dense(mt.box(w, high, 0.004, 2, ((s0 + s1) / 2, 0)), 0.026)

            def paint(t, s0=s0, s1=s1):
                k = Ink(t, pal)
                k.rows(t.u, t.v, (0.0,), s0 + 0.004, s1 - 0.004, high=0.036 if style == "gun" else 0.030, lift=0.0022, off=s0 + 0.018)
                for q in (s0 + 0.030, s0 + 0.058, s0 + 0.118, s1 - 0.060):  # webbing loops standing up
                    k.patch(np.where(t.h > 0.006, slab(t.u, t.v, 0.0125, high - 0.004, 0.002, (q, 0)), 9), 0.0024, "web", sewn=0, across=t.v)
                return k.worn(np.abs(t.h - 0.0085), 0.22, 0.002).done()
            o = mt.pad(f"side band {i}", m, ring_, [(0.0, -0.002), (0.0, 0.0065), (0.0020, 0.0090)], paint, W=self.by_height, grid=0.0)
            self.add(o, mt.mirrored(o))
            for q in (s0 + 0.030, s1 - 0.034):  # a slide that stands out
                f_ = m.flat(q, 0.0, 0.0085)
                o = mt.pad(f"slide {i} {q:.2f}", f_, mt.box(0.0150, high + 0.005, 0.004, 2), [(0, -0.003), (0, 0.0042), (0.0018, 0.0060)],
                           lambda t: Ink(t, pal, "web", across=t.v).cut(np.abs(t.v) - 0.019, 0.001, 0.0008, 0.5).worn(t.e, 0.25, 0.002).done(), W=self.by_height, scale=0.9)
                self.add(o, mt.mirrored(o))

    def magazines(self, at=(-0.0785, 0.0, 0.0785), low=-0.176, high=0.132, lean=4.5, flaps=False):
        """Three open pouches low on the front plate with a magazine in each."""
        pal, m = self.pal, self.front

        def p_pouch(t, x0):
            k = Ink(t, pal)
            u, v = t.u - x0, t.v - low - high / 2
            out = t.h > 0.046
            k.rows(np.where(out, u, 9), v, (0.018, -0.030), -0.034, 0.034, off=0.0)
            k.patch(np.where(out, slab(u, v, 0.074, 0.012, 0.001, (0, high / 2 - 0.007)), 9), 0.0010, "web", across=u)
            k.cut(np.where(out, 0.0335 - np.abs(u), 9), 0.0010, 0.0006, 0.35).sew(np.where(out, 0.0335 - np.abs(u), 9), v, 0.0020)
            for q in (0.024, 0.036):  # elastic in the sides
                k.cut(np.where(out, 9, np.abs(t.h - q)), 0.0012, 0.0008, 0.3)
            return k.worn(np.minimum(np.abs(t.h - 0.052), t.e + 9 * (t.h < 0.04)), 0.24, 0.0030).done()

        def p_mag(t, x0, z0):
            k = Ink(t, pal, "polymer", pal["mag"])
            q = np.radians(lean)
            x, y = t.u - x0, t.v - z0
            u, v = x * np.cos(q) - y * np.sin(q), x * np.sin(q) + y * np.cos(q)
            top = t.h > 0.038
            d = np.where(top, slab(u, v, 0.0400, 0.110, 0.004, (0, -0.0220)), 9)  # the pressed field in its side, and the ribs for the fingers below
            k.up(-0.0009 * step(0.0006, -0.0008, d)).cut(d, 0.0009, 0.0002, 0.25)
            rib = np.abs(np.mod((v + 0.004) / 0.0075, 1) - 0.5) * 0.0075
            k.up(0.0008 * step(0.0020, 0.0012, rib) * step(-0.002, -0.003, d) * (v < 0.002)).dim(0.18 * step(0.0026, 0.0019, rib) * step(0.0013, 0.0019, rib) * (d < -0.002) * (v < 0.002))
            k.cut(np.where(top, v - 0.0395, 9), 0.0009, 0.0006, 0.35)
            return k.worn(np.minimum(t.e, np.abs(t.h - 0.042)), 0.30, 0.0022).done()

        def p_end(t, x0):
            return Ink(t, pal, "polymer", pal["mag"]).cut(np.abs(t.h - 0.030), 0.0010, 0.0008, 0.4).worn(np.minimum(t.e, np.abs(t.h - 0.046)), 0.35, 0.0022).done()
        for i, x0 in enumerate(at):
            self.pad(f"mag pouch {i}", m, mt.box(0.0725, high, 0.009, 3, (x0, low + high / 2)), [(0.001, 0.010), (0.0, 0.016), (0.0, 0.0460), (0.0035, 0.0530), (0.0100, 0.0555)], lambda t, x0=x0: p_pouch(t, x0), walls=2, scale=1.05)
            z0 = low + high + 0.012
            q = np.radians(lean)
            R = np.array([[np.cos(q), np.sin(q)], [-np.sin(q), np.cos(q)]])
            o = mt.box(0.0590, 0.112, 0.004, 2) @ R + (x0, z0)
            self.pad(f"mag {i}", m, o, [(0, 0.014), (0, 0.0395), (0.0022, 0.0420)], lambda t, x0=x0, z0=z0: p_mag(t, x0, z0), walls=1, scale=1.05)
            o = (mt.box(0.0645, 0.0150, 0.003, 2) + (0.0006, 0.0575)) @ R + (x0, z0)
            self.pad(f"mag end {i}", m, o, [(0, 0.011), (0, 0.0440), (0.0022, 0.0465)], lambda t, x0=x0: p_end(t, x0), walls=1)

    def radio(self):
        """A radio with a stub aerial, high on the left."""
        pal = self.pal
        at = self.front(np.array(0.114), np.array(0.100), np.array(0.004))
        m = mt.Flat(at, (0.30, -1, 0.02))
        W = lambda x: np.repeat(self.by_height(at[None]), len(np.atleast_2d(x)), 0)

        def paint(t):
            k = Ink(t, pal, "polymer", "#333537")
            on = (np.abs(t.u) < 0.0165) & (t.h > 0.026)
            for z in np.arange(-0.012, 0.021, 0.0055):
                k.cut(np.where(on, t.v - z, 9), 0.0015, 0.0014, 0.55)
            k.cut(np.where(t.h > 0.02, slab(t.u, t.v, 0.044, 0.050, 0.006, (0, 0.003)), 9), 0.0009, 0.0006, 0.35)
            k.cut(np.abs(t.h - 0.012), 0.0010, 0.0008, 0.4)
            return k.worn(np.minimum(t.e + 9 * (t.h < 0.02), np.abs(t.h - 0.029)), 0.28, 0.0025).done()
        ring = mt.round_off([(-0.020, -0.042), (0.020, -0.042), (0.027, -0.030), (0.027, 0.034), (0.022, 0.042), (-0.022, 0.042), (-0.027, 0.034), (-0.027, -0.030)], 0.005, 2)
        self.add(mt.pad("radio", m, ring, [(0, -0.010), (0, 0.0250), (0.0040, 0.0310)], paint, W=W, walls=1, scale=1.1))
        dark = lambda t: Ink(t, pal, "polymer", "#27282a").done()

        def post(name, prof, u, v, h, n=7):
            x, f = sew.lathe(prof, n)
            x = x[:, [0, 2, 1]] * (1, 1, -1)
            x = m(x[:, 0] + u, x[:, 1] + v, x[:, 2] + h)
            f = sew.outward(x, f)
            lab, glue = sew.slit(f, n, len(prof), 1)
            self.add(a.Piece(name, x, f, a.hi(x, f), lab, dark, 0.9, glue, W=W(x)))
        post("aerial", [(0.0072, -0.004), (0.0078, 0.004), (0.0074, 0.022), (0.0056, 0.026), (0.0052, 0.085), (0.0056, 0.087), (0.0054, 0.128), (0.0006, 0.131)], 0.011, 0.042, 0.010)
        post("knob", [(0.0060, -0.002), (0.0062, 0.009), (0.0006, 0.0105)], -0.011, 0.042, 0.011)
        post("plug", [(0.0006, -0.030), (0.0042, -0.029), (0.0052, -0.012), (0.0080, -0.008), (0.0080, 0.004)], 0.004, -0.042, 0.011)

    # -------- the belt

    def tools(self, x0=-0.0785, low=-0.170, high=0.108):
        """An open pouch on the plate with two lamps and a light stick in it."""
        pal, m = self.pal, self.front

        def paint(t):
            k = Ink(t, pal)
            u, v, out = t.u - x0, t.v - low - high / 2, t.h > 0.034
            k.patch(np.where(out, slab(u, v, 0.072, 0.014, 0.001, (0, high / 2 - 0.008)), 9), 0.0012, "web", across=u)
            k.patch(np.where(out, slab(u, v, 0.072, 0.020, 0.001, (0, -0.012)), 9), 0.0016, "web", across=u)
            k.cut(np.where(out, np.abs(u) - 0.0300, 9), 0.0010, 0.0006, 0.35).sew(np.where(out, 0.0300 - np.abs(u), 9), v, 0.0020)
            return k.worn(np.minimum(np.abs(t.h - 0.040), t.e + 9 * (t.h < 0.03)), 0.28, 0.0030).done()
        self.pad("tool pouch", m, mt.box(0.0700, high, 0.012, 3, (x0, low + high / 2)), [(0.001, 0.010), (0.0, 0.016), (0.0, 0.0350), (0.0045, 0.0420), (0.0110, 0.0445)], paint, walls=2, scale=1.05)
        W = lambda at: (lambda x: np.repeat(self.by_height(at[None]), len(np.atleast_2d(x)), 0))
        for i, (u, r, tall, col, rough, top) in enumerate(((-0.020, 0.0125, 0.046, "#29292b", 0.42, "#151517"), (0.0075, 0.0115, 0.036, "#2f2f31", 0.42, "#151517"), (0.0270, 0.0070, 0.052, "#a9c24a", 0.30, "#7f9a35"))):
            o = m(np.array(x0 + u), np.array(low + high - 0.004), np.array(0.027))
            v, f = sew.lathe([(r * 0.94, -0.012), (r * 0.94, tall * 0.50), (r, tall * 0.54), (r, tall - 0.0015), (r * 0.90, tall), (r * 0.80, tall - 0.0022), (0.0006, tall - 0.0026)], 10)
            x = v @ sew.frame(mt.unit((0.08 * (i - 1), 0.03, 1))).T + o
            f = sew.outward(x, f)
            lab, glue = sew.slit(f, 10, 7, 1)

            def p_tube(t, o=o, col=col, top=top, tall=tall, rough=rough, r=r):
                k = Ink(t, pal, "polymer", col, rough=rough)
                h = t.P[:, 2] - o[2]
                a_ = np.arctan2(t.P[:, 1] - o[1], t.P[:, 0] - o[0])
                k.cut(np.abs(np.mod(h / 0.0032, 1) - 0.5) * 0.0032 + 9 * (h > tall * 0.45), 0.0008, 0.0007, 0.35).cut(np.where(h > tall * 0.60, np.abs(np.mod(a_ / 0.52, 1) - 0.5) * 0.52 * r, 9), 0.0010, 0.0008, 0.30)
                end = np.abs(t.N[:, 2]) > 0.8
                return k.tint(top, 0.8 * end).worn(np.abs(h - tall), 0.35, 0.0016).done()
            self.add(a.Piece(f"lamp {i}", x, f, a.hi(x, f), lab, p_tube, 1.0, glue, W=W(o)(x)))

    def belt(self, z, wide=0.058, thick=0.0100, style="gun"):
        pal = self.pal
        x = np.concatenate([self.trunk, self.trousers["x"]])
        C = np.array([0, self.hips[1] + 0.004])
        line = gear.Round(x, C, z, 0.0020, near=0.030)
        m = self.waist = mt.Waist(line, thick)
        inner = mt.Waist(line)

        def paint(t):
            q = inner.uv(t.P)
            u, v = q[:, 0].astype(np.float32), q[:, 1].astype(np.float32)
            k = Ink(t, pal)
            e = wide / 2 - np.abs(v)
            k.over(step(0.0062, 0.0056, e), "web", across=u).sew(e, u, 0.0044)
            k.patch(np.abs(v) - 0.0205, 0.0022, "web", along=u, across=u)
            on = np.abs(u) > 0.065
            near = np.abs(np.mod(u / 0.046 + 0.5, 1) - 0.5) * 0.046
            k.patch(np.where(on, np.maximum(near - 0.0085, np.abs(v) - 0.0255), 9), 0.0024, "web", sewn=0.0026 if style == "gun" else 0, along=v, across=v)
            return k.worn(e, 0.28, 0.0030).done()
        o = line.belt("belt", paint, wide, thick, self.pelvis, n=44, scale=1.05)
        self.add(o)
        # a side-release buckle
        b = mt.Waist(line, thick + 0.0010)
        half = [(0.0, 0.0165), (0.011, 0.0150), (0.017, 0.0215), (0.043, 0.0225), (0.043, -0.0225), (0.017, -0.0215), (0.011, -0.0150), (0.0, -0.0165)]
        ring = mt.round_off(half[:7] + [half[7]] + [(-q, w) for q, w in half[1:7]][::-1], 0.004, 2)

        def p_buckle(t):
            k = Ink(t, pal, "polymer", pal["buckle"])
            k.cut(np.abs(np.abs(t.u) - 0.0195) + 9 * (np.abs(t.v) > 0.016), 0.0011, 0.0010, 0.5)
            k.hole(slab(np.abs(t.u), t.v, 0.0070, 0.0340, 0.002, (0.0365, 0)), 0.0026, 0.65)
            k.cut(slab(t.u, t.v, 0.020, 0.024, 0.010), 0.0010, 0.0008, 0.4)
            return k.worn(np.minimum(t.e, np.abs(t.h - 0.0115)), 0.34, 0.0024).done()
        self.add(mt.pad("belt buckle", b, ring, [(0, -0.003), (0, 0.0085), (0.0030, 0.0120)], p_buckle, W=self.pelvis, scale=1.2))

    def pouch(self, name, u, w, h, d, drop=0.0, flap=0.5, webs=()):
        """A pouch on the belt: a box with a lid. u = where on the belt, drop = how much lower than the belt its middle hangs."""
        pal = self.pal
        m = self.waist.flat(u, -drop, 0.0)
        ring = mt.box(w, h, 0.011, 3)

        def paint(t):
            k = Ink(t, pal)
            out = t.h > d * 0.8
            if webs:
                k.rows(np.where(out, t.u, 9), t.v, webs, -w / 2 + 0.003, w / 2 - 0.003)
            k.cut(np.where(out, t.e - 0.0050, 9), 0.0010, 0.0006, 0.3).sew(np.where(out, t.e, 9), st.run(t.P), 0.0072)
            k.cut(np.where(out, 9, np.abs(t.h - d * 0.30)), 0.0012, 0.0008, 0.3)
            return k.worn(np.abs(t.h - d * 0.93), 0.24, 0.0035).done()
        self.add(mt.pad(name, m, ring, [(0.001, -0.030), (0.0, -0.006), (0.0, d * 0.80), (0.0040, d * 0.95), (0.0110, d)], paint, W=self.pelvis, walls=2, grid=0.0))
        if not flap:
            return m
        fh = h * flap
        low = h / 2 - fh + 0.004
        lid = mt.round_off([(-w / 2 - 0.002, low), (w / 2 + 0.002, low), (w / 2 + 0.002, h / 2 + 0.003), (-w / 2 - 0.002, h / 2 + 0.003)], (0.010, 0.010, 0.010, 0.010), 3)

        def p_lid(t):
            k = Ink(t, pal)
            out = t.h > d * 0.9
            k.sew(np.where(out, t.e, 9), t.u + t.v, 0.0042).sew(np.where(out, t.e, 9), t.u + t.v, 0.0078)
            k.over(step(0.0024, 0.0018, t.e) * out, "web", across=t.u + t.v)
            k.patch(np.where(out, slab(t.u, t.v, 0.022, 0.020, 0.002, (0, low + 0.011)), 9), 0.0012, "web", across=t.v)
            return k.worn(np.minimum(t.e + 9 * ~out, np.abs(t.h - d * 1.05)), 0.30, 0.0030).done()
        self.add(mt.pad(name + " lid", m, lid, [(0.0, d * 0.10), (0.0, d * 0.92), (0.0036, d + 0.0042), (0.0100, d + 0.0058)], p_lid, W=self.pelvis, walls=1))
        return m

    def lanyard(self, u0=0.118, u1=0.205, deep=0.118):
        """A steel ring and a snap hook on the belt, and a coiled line that hangs in a bow."""
        pal = self.pal
        ring = self.waist(np.array(u0), np.array(-0.030), np.array(0.006))
        t = np.linspace(0, 2 * np.pi, 12, endpoint=False)
        o = self.waist.line.out(self.waist.angle(u0))
        e = np.cross(UP, o)
        W = lambda x: self.pelvis(x)
        steel = lambda t_: st.metal(t_, "#7b7a76", "#3b3732", 0.40, 7, 0.45)

        def tube(name, P, r, k, paint, parts=2, closed=False, **hi):
            v, f = shapes.tube(P, r, k, closed=closed)
            lab, glue = sew.slit(a.tris(f), k, len(P), parts)
            self.add(a.Piece(name, v, a.tris(f), a.hi(v, f, **{q: np.repeat(w, k).astype(np.float32) for q, w in hi.items()}), lab, paint, 0.8, glue, W=W(v)))
        tube("ring", ring + e * (0.0125 * np.sin(t))[:, None] + UP * (0.0125 * np.cos(t))[:, None] + o * 0.003, 0.0019, 5, steel, closed=True)
        p = ring - UP * 0.012 + o * 0.004
        hook = p + e * np.array([0, 0.007, 0.0085, 0.007, 0.0, -0.007, -0.0085, -0.007])[:, None] + UP * (np.array([0.004, 0.0, -0.009, -0.022, -0.030, -0.022, -0.009, 0.0]))[:, None]
        tube("hook", hook, 0.0021, 5, steel, closed=True)
        end = self.waist(np.array(u1), np.array(-0.022), np.array(0.010))
        q = np.linspace(0, 1, 7)[:, None]
        way = (p - UP * 0.029) * (1 - q) + end * q
        way[:, 2] -= deep * (1 - np.abs(2 * q[:, 0] - 1) ** 2.4)
        n = 46
        P = mt.smooth(way, n)
        for i, x in enumerate(P):  # outside of the trousers
            d = np.r_[mt.unit((x - np.r_[self.waist.line.C, 0])[:2]), 0]
            h = c_tree(self).ray_cast(Vector(x + d * 0.3), Vector(-d), 0.5)
            if h[0] is not None:
                P[i] = x + d * max((np.array(h[0]) - x) @ d + 0.0125, 0)
        for _ in range(3):
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        r = 0.0088 * np.where(np.arange(n) % 2 == 0, 1.0, 0.80)
        r[[0, -1]] = 0.004
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]

        def coil(t_):
            k = Ink(t_, pal, "polymer", pal["web"], rough=0.5)
            w = np.abs(np.sin(t_.get("s") * np.pi / (L[-1] / (n - 1) * 2) + np.pi / 2))
            k.dim(0.50 * step(0.45, 0.05, w)).up(0.0010 * w)
            return k.done()
        tube("coil", P, r, 6, coil, parts=3, s=L)

    # -------- behind

    def pack(self):
        """A day pack with two compartments, straps down its sides and an orange tag on the zip."""
        pal, m = self.pal, self.back
        body = mt.round_off([(-0.100, -0.232), (0.100, -0.232), (0.126, -0.200), (0.130, 0.060), (0.110, 0.168), (0.058, 0.214), (-0.058, 0.214), (-0.110, 0.168), (-0.130, 0.060), (-0.126, -0.200)], 0.045, 3)
        D = 0.112

        def p_body(t):
            k = Ink(t, pal)
            u, v, h = t.u, t.v, t.h
            out = h > D * 0.90
            for q in (0.034, 0.072):  # the two compartments close with zips all the way round
                k.zip(np.where((h > 0.012) & (v > -0.19), h - q, 9), st.run(t.P), 0.0060)
            k.cut(np.abs(h - D * 0.86), 0.0022, 0.0012, 0.35).up(0.0016 * np.exp(-((h - D * 0.86 - 0.004) / 0.0022) ** 2))
            z = 0.090 - 0.55 * np.clip(np.abs(u) - 0.045, 0, 1) * 0.30
            on = out & (np.abs(u) < 0.088)
            d = np.where(on, v - z, 9)
            k.zip(d, u, 0.0062).cut(np.where(on, v - z - 0.0120, 9), 0.0012, 0.0008, 0.35).sew(np.where(on, np.abs(v - z - 0.0120), 9), u, 0.0026)
            k.up(0.0014 * st.n_(t.P, 22, 551, 3) * out)
            return k.worn(np.abs(h - D), 0.22, 0.006).done()
        puff = lambda s, w, h, at: (lambda u, v: s * np.clip(1 - (u / w) ** 2, 0, 1) * np.clip(1 - ((v - at) / h) ** 2, 0, 1))
        self.pad("pack", m, body, [(0.012, 0.014), (0.0, 0.024), (-0.004, 0.056), (0.0, D * 0.86), (0.012, D), (0.030, D + 0.008)], p_body, walls=3, grid=0.060, rise=puff(0.010, 0.13, 0.22, -0.02), fine=0.008, scale=0.95)
        pocket = mt.round_off([(-0.088, -0.226), (0.088, -0.226), (0.104, -0.200), (0.106, -0.045), (0.070, 0.004), (-0.070, 0.004), (-0.106, -0.045), (-0.104, -0.200)], 0.036, 3)
        E = D + 0.006

        def p_pocket(t):
            k = Ink(t, pal)
            out = t.h > E + 0.024
            k.rows(np.where(out, t.u, 9), t.v, (-0.085, -0.130, -0.175), -0.096, 0.096)
            k.zip(np.where((t.h < E + 0.028) & (t.v > -0.16), t.h - E - 0.018, 9), st.run(t.P), 0.0058)
            k.cut(np.where(out, t.e - 0.0100, 9), 0.0016, 0.0010, 0.35).up(0.0014 * np.exp(-((t.e - 0.006) / 0.0026) ** 2) * out)
            k.up(0.0012 * st.n_(t.P, 24, 561, 3) * out * (t.v > -0.06))
            return k.worn(np.abs(t.h - E - 0.030), 0.24, 0.005).done()
        self.pad("pack pocket", m, pocket, [(0.0, E - 0.020), (0.0, E + 0.0240), (0.0060, E + 0.0310), (0.0160, E + 0.0340)], p_pocket, walls=1, grid=0.060, rise=puff(0.007, 0.11, 0.12, -0.11), scale=1.0)
        W = self.by_height
        # pulls on the zips: two cords above, an orange tag below
        for i, u in enumerate((-0.030, -0.012)):
            self.puller(f"pull {i}", mt.Flat(m(np.array(u), np.array(0.088), np.array(D + 0.0165)), (0, 1, -0.05)), W, lean=0.05 * (i * 2 - 1), cord=True)
        p = m(np.array(0.066), np.array(-0.028), np.array(E + 0.0345))
        f = mt.Flat(p, (0, 1, 0.02))
        self.puller("tag pull", f, W, tab=False)
        self.add(mt.pad("orange tag", f, mt.box(0.0135, 0.052, 0.002, 2, (0.0, -0.034)), [(0, -0.006), (0, 0.0022), (0.0008, 0.0034)],
                        lambda t: Ink(t, pal, "web", pal["tag"], across=t.v).sew(t.e, t.v, 0.0022, much=0.3).cut(np.where(np.abs(t.u) < 0.005, np.abs(t.v + 0.054), 9), 0.001, 0.0006, 0.3).done(), W=W, scale=1.1))
        # the grab handle
        a0, a1 = (m(np.array(s * 0.046), np.array(0.200), np.array(0.030)) for s in (-1, 1))
        q = np.linspace(0, np.pi, 11)
        mid, half = (a0 + a1) / 2, (a0 - a1) / 2
        P = mid + half * np.cos(q)[:, None] + UP * (0.046 * np.sin(q) ** 0.8)[:, None]
        v, g = shapes.tube(P, np.interp(np.arange(11), [0, 2, 8, 10], [0.0050, 0.0062, 0.0062, 0.0050]), 6)
        lab, glue = sew.slit(a.tris(g), 6, 11, 1)
        self.add(a.Piece("handle", v, a.tris(g), a.hi(v, g), lab, lambda t: Ink(t, pal, "web", across=t.P[:, 0]).done(), 0.9, glue, W=W(v)))
        # straps that pull the sides together
        for j, (z, w0) in enumerate(((0.088, 0.1245), (-0.010, 0.1335), (-0.130, 0.1325))):
            hh = np.linspace(0.006, 0.094, 7)
            X = m(np.full(7, -w0), np.full(7, z), hh)
            X[[0, -1], 0] -= 0.004
            s = mt.strip(f"pack strap {j}", X, np.tile([1.0, 0, 0.0], (7, 1)), 0.0235, 0.0022, lambda t: Ink(t, pal, "web", across=t.s).sew((1 - np.abs(t.a)) * 0.0117, t.s, 0.0026, much=0.4).done(), W=W)
            f = mt.Flat(X[3] + (0.002, 0, 0), (1, 0, 0))
            b = mt.pad(f"pack buckle {j}", f, mt.round_off([(-0.022, -0.0145), (0.022, -0.0145), (0.022, 0.0145), (0.006, 0.0145), (0.002, 0.0115), (-0.002, 0.0145), (-0.022, 0.0145)], 0.003, 2), [(0, -0.002), (0, 0.0068), (0.0024, 0.0092)],
                       lambda t: Ink(t, pal, "polymer", pal["hard"]).cut(t.u - 0.004, 0.0010, 0.0009, 0.5).cut(np.abs(t.u + 0.008), 0.0009, 0.0007, 0.4).worn(t.e, 0.3, 0.002).done(), W=W)
            self.add(s, b, mt.mirrored(s), mt.mirrored(b))


    def panel(self):
        """A flat square bag on the back plate: a zip across its top and webbing below."""
        pal, m, D = self.pal, self.back, 0.056
        ring = mt.round_off([(-0.112, -0.176), (0.112, -0.176), (0.118, -0.160), (0.118, 0.120), (0.104, 0.142), (-0.104, 0.142), (-0.118, 0.120), (-0.118, -0.160)], (0.024, 0.024, 0.02, 0.03, 0.024, 0.024, 0.03, 0.02), 3)

        def paint(t):
            k = Ink(t, pal)
            out = t.h > D * 0.92
            k.zip(np.where(t.v > -0.15, t.h - 0.032, 9), st.run(t.P), 0.0058)
            on = out & (np.abs(t.u) < 0.088)
            k.zip(np.where(on, t.v - 0.104, 9), t.u, 0.0070).cut(np.where(on, t.v - 0.1165, 9), 0.0012, 0.0008, 0.35).sew(np.where(on, np.abs(t.v - 0.1165), 9), t.u, 0.0026)
            k.patch(np.where(out, slab(t.u, t.v, 0.150, 0.030, 0.003, (0, 0.070)), 9), 0.0014, "velcro", along=t.u + t.v)
            k.rows(np.where(out, t.u, 9), t.v, (0.034, -0.004, -0.042, -0.080, -0.118), -0.100, 0.100)
            k.cut(np.where(out, t.e - 0.0120, 9), 0.0014, 0.0008, 0.35).sew(np.where(out, t.e, 9), st.run(t.P), 0.0142).up(0.0014 * np.exp(-((t.e - 0.008) / 0.0024) ** 2) * out)
            return k.worn(np.abs(t.h - D), 0.24, 0.005).done()
        puff = lambda u, v: 0.005 * np.clip(1 - (u / 0.12) ** 2, 0, 1) * np.clip(1 - ((v + 0.015) / 0.16) ** 2, 0, 1)
        self.pad("back panel", m, ring, [(0.004, 0.010), (0.0, 0.016), (-0.002, 0.034), (0.002, D - 0.004), (0.009, D + 0.002), (0.018, D + 0.004)], paint, walls=3, grid=0.050, rise=puff, fine=0.006, scale=1.0)
        for i, u in enumerate((-0.016, 0.006)):
            self.puller(f"pull {i}", mt.Flat(m(np.array(u), np.array(0.102), np.array(D + 0.0105)), (0, 1, -0.03)), self.by_height, lean=0.06 * (i * 2 - 1), cord=True)

    def puller(self, name, f, W, lean=0.0, cord=False, tab=True, size=1.0, col="#4b4a46"):
        """The slider of a zip, as a real one is made: a plate with a waist, a bridge over it, and a tab with a hole that hangs from the bridge; with a loop of cord on it where gloves must find it."""
        pal, q = self.pal, size
        metal = lambda t: self._metal(t, col)
        plate = mt.round_off(np.array([(-0.0030, -0.0062), (0.0030, -0.0062), (0.0036, -0.0010), (0.0052, 0.0046), (0.0036, 0.0066), (-0.0036, 0.0066), (-0.0052, 0.0046), (-0.0036, -0.0010)]) * q, 0.0012 * q, 2)
        self.add(mt.pad(name + " plate", f, plate, [(0, -0.004), (0, 0.0016 * q), (0.0009 * q, 0.0024 * q)], metal, W=W, scale=1.5))
        self.add(mt.pad(name + " bridge", f, mt.box(0.0026 * q, 0.0094 * q, 0.0010 * q, 2, (0, 0.0002)), [(0, 0.0010 * q), (0, 0.0040 * q), (0.0008 * q, 0.0052 * q)], metal, W=W, scale=1.5))
        if not tab:
            return
        turn = np.array([[np.cos(lean), np.sin(lean)], [-np.sin(lean), np.cos(lean)]])
        L = 0.0200 * q
        ring = mt.round_off(np.array([(-0.0022, 0.0015), (0.0022, 0.0015), (0.0024, -0.008), (0.0033, -0.012), (0.0033, -0.0205), (-0.0033, -0.0205), (-0.0033, -0.012), (-0.0024, -0.008)]) * q, 0.0012 * q, 2) @ turn

        def p_tab(t):
            c_, s_ = np.cos(lean), np.sin(lean)
            u, v = t.u * c_ + t.v * s_, -t.u * s_ + t.v * c_
            k = self._metal(t, col, raw=True)
            k.hole(slab(u, v, 0.0030 * q, 0.0052 * q, 0.0014 * q, (0, -0.0165 * q)), 0.0008, 0.85)
            return k.cut(slab(u, v, 0.0022 * q, 0.0065 * q, 0.0008 * q, (0, -0.0060 * q)), 0.0006, 0.0004, 0.35).done()
        self.add(mt.pad(name + " tab", f, ring, [(0, 0.0028 * q), (0, 0.0044 * q), (0.0006 * q, 0.0050 * q)], p_tab, W=W, scale=1.7))
        if cord:
            at = np.array([0, -L * 0.86]) @ turn
            for s_ in (-1, 1):
                self.add(mt.pad(f"{name} cord {s_}", f, mt.box(0.0024, 0.0200, 0.0011, 2, (at[0] + s_ * 0.0015, at[1] - 0.0085)), [(0, 0.0012), (0, 0.0036), (0.0008, 0.0046)], lambda t: Ink(t, pal, "web", across=(t.v + 0.6 * np.abs(t.u)) * 1.3).done(), W=W, scale=1.1))
            self.add(mt.pad(f"{name} grip", f, mt.box(0.0082, 0.0175, 0.0022, 2, (at[0], at[1] - 0.0245)), [(0, -0.001), (0, 0.0044), (0.0014, 0.0060)],
                            lambda t: Ink(t, pal, "polymer", pal["hard"]).cut(np.abs(np.mod((t.v - at[1]) / 0.0042, 1) - 0.5) * 0.0042 + 9 * (np.abs(t.u - at[0]) > 0.0030), 0.0007, 0.0006, 0.35).worn(t.e, 0.3, 0.0015).done(), W=W, scale=1.2))

    def _metal(self, t, col, raw=False):
        """Painted zinc, rubbed to bare metal at its edges."""
        k = Ink(t, self.pal, "polymer", col, rough=0.40)
        k.m = np.full(len(t.P), 0.75, np.float32)
        k.tint("#a39f95", 0.55 * step(0.0009, 0.0, t.e))
        return k if raw else k.done()

    def front_zip(self, x, F, W, top, low, col, side_kind="twill"):
        """The zip at the throat as a piece of its own, so that its teeth are sharp: a strip laid on the shirt from the top of the collar down, and its puller. top, low = heights."""
        pal = self.pal
        tree = c.bvh(x, F)
        z = np.linspace(top, low, 17)
        P, N = [], []
        for h in z:
            q = tree.ray_cast(Vector((0, -0.6, h)), Vector((0, 1, 0)), 1.0)
            if q[0] is not None:
                P.append(q[0]), N.append(q[1])
        P, N = np.array(P), np.array(N)
        N[:, 0] = 0
        N *= -np.sign(N[:, 1:2])
        for _ in range(3):
            P[1:-1], N[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4, (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        w = lambda v: sew.nearest(x, v, W)[0]

        def paint(t):
            k = Ink(t, pal, side_kind)
            return k.zip(t.a * 0.0085, t.s, 0.0050, col, pitch=0.0021, half=0.0021).done()
        self.add(mt.strip("front zip", P + N * 0.0006, N, 0.0170, 0.0016, paint, W=w, scale=2.3, parts=1))
        i = 1
        T = P[i] - P[i + 1]
        self.puller("front pull", mt.Flat(P[i] + N[i] * 0.0030, N[i], T / np.linalg.norm(T)), lambda v, p=P[i]: np.repeat(w(p[None]), len(np.atleast_2d(v)), 0), lean=0.10)

    def loops(self, at, paint, wide=0.0135, thick=0.0125, tall=0.037):
        """Belt loops of the trousers, over the belt. at = where round the waist."""
        line = mt.Waist(self.waist.line)
        v = np.array([tall, tall - 0.004, tall - 0.008, 0.012, -0.012, 0.008 - tall, 0.004 - tall, -tall])
        h = np.array([0.0030, 0.0065, thick, thick + 0.0012, thick + 0.0012, thick, 0.0065, 0.0030])
        for i, u in enumerate(at):
            P = line(np.full(8, u), v, h)
            o = line(np.array([u]), np.array([0.0]), np.array([1.0]))[0] - line(np.array([u]), np.array([0.0]), np.array([0.0]))[0]
            self.add(mt.strip(f"belt loop {i}", P, np.tile(o, (8, 1)), wide, 0.0022, paint, W=self.pelvis, scale=1.3))

    def talk(self):
        """A box with a large button high on his left, and its cable: over the shoulder and down behind, and down to the radio at his side."""
        pal = self.pal
        at = self.front(np.array(0.060), np.array(0.112), np.array(0.013))
        m = mt.Flat(at, (0.12, -1, 0.05), (0.10, 0, 1))
        W = lambda x: np.repeat(self.by_height(at[None]), len(np.atleast_2d(x)), 0)

        def paint(t):
            k = Ink(t, pal, "polymer", "#2f3032")
            d = np.where(t.h > 0.014, slab(t.u, t.v, 0.024, 0.030, 0.008, (0, -0.004)), 9)
            k.cut(d, 0.0016, 0.0014, 0.55).up(0.0012 * step(0.0, -0.003, d))
            for z in (-0.010, -0.004, 0.002):
                k.cut(np.where(d < -0.004, t.v - z, 9), 0.0010, 0.0007, 0.3)
            return k.cut(np.abs(t.h - 0.009), 0.0010, 0.0008, 0.4).worn(np.minimum(t.e + 9 * (t.h < 0.012), np.abs(t.h - 0.018)), 0.22, 0.0022).done()
        self.add(mt.pad("talk button", m, mt.box(0.036, 0.060, 0.008, 3), [(0, -0.004), (0, 0.0160), (0.0030, 0.0200)], paint, W=W, walls=1, scale=1.1))
        rubber = lambda t: Ink(t, pal, "polymer", "#242527", rough=0.55).done()

        def cable(name, P, r, parts):
            v, f = shapes.tube(P, r, 5)
            lab, glue = sew.slit(a.tris(f), 5, len(P), parts)
            self.add(a.Piece(name, v, a.tris(f), a.hi(v, f), lab, rubber, 0.8, glue, W=self.by_height(v)))
        P, N = self.strap
        up = [m(np.array(0.004), np.array(0.028), np.array(0.008)), m(np.array(0.010), np.array(0.052), np.array(0.012))]
        up += [P[i] * (1, 1, 1) + N[i] * 0.0165 + (0.006, 0, 0) for i in range(5, len(P) - 4, 2)]
        up += [P[i] + N[i] * h + (x, 0, 0) for i, h, x in ((-5, 0.0165, 0.012), (-4, 0.0125, 0.0315), (-3, 0.0025, 0.0315), (-2, -0.0050, 0.012))]  # its end goes in under the strap
        cable("cable up", mt.smooth(up, 26), 0.0030, 2)
        lo = [m(np.array(0.002), np.array(-0.028), np.array(0.008)), m(np.array(0.006), np.array(-0.050), np.array(0.010))]
        lo += [self.front(np.array(u), np.array(v), np.array(h)) for u, v, h in ((0.092, 0.040, 0.019), (0.118, -0.002, 0.018), (0.128, -0.030, 0.010), (0.131, -0.052, 0.002))]
        cable("cable down", mt.smooth(lo, 14), 0.0030, 2)

    def leg(self, z, lift=0.0020):
        """A line round his right thigh at the height z."""
        x = self.trousers["x"]
        a0, a1 = self.B["thigh_r"][1], self.B["calf_r"][1]
        mid = a0 + (a1 - a0) * (a0[2] - z) / (a0[2] - a1[2])
        return gear.Round(x[x[:, 0] < -0.012], mid, z, lift, near=0.020)

    def thigh(self, x, top=None):
        """Weights of what is strapped to his right thigh. Above the height `top` it hangs on the belt more and more."""
        W = np.zeros((len(np.atleast_2d(x)), len(self.names)))
        k = 0 if top is None else step(top, top + 0.07, np.atleast_2d(x)[:, 2])
        W[:, self.names.index("thigh_r")], W[:, self.names.index("pelvis")] = 1 - k, k
        return W

    def holster(self, z):
        """A holster strapped to the right thigh with a pistol in it, and a sheath behind it. z = the height of its middle: a little above the fork of the trousers, so that the strap below it has room.
        Sizes of real ones: a shell of 150 mm, a slide of 25 mm, a thigh strap of 45 mm."""
        pal = {**self.pal, "dark": "#262627"}
        line = self.leg(z)
        t0 = np.radians(-97)  # a little to the front of his side
        o = mt.unit(line.out(t0))
        at = line.at(t0) + o * 0.0045
        axis = mt.unit(self.B["thigh_r"][1] - self.B["calf_r"][1])
        flat = mt.Flat(at, o, axis)
        bent = mt.Front(at, o, lambda u, v: 4.2 * u * u, axis)
        W = self.thigh
        hard = lambda name, m, ring, prof, paint, **how: self.add(mt.pad(name, m, ring, prof, paint, W=how.pop("W", W), **how))

        def web(t):
            k = Ink(t, pal, "web", "#2c2b29", across=t.P[:, 1] + t.P[:, 0])
            v = np.abs(t.P[:, 2] - t.zz)
            return k.sew(0.0215 - v, t.P[:, 0] + t.P[:, 1], 0.0030, much=0.45).worn(0.0220 - v, 0.25, 0.0020).done()
        for i, dz in enumerate((-0.052,)):
            l = self.leg(z + dz, 0.0040)

            def strap(t, h=z + dz):
                t.zz = h
                return web(t)
            self.add(l.belt(f"thigh strap {i}", strap, 0.045, 0.0032, W, n=30, scale=0.9))
            q = np.radians(-22)
            f = mt.Flat(l.at(q, 0.0030), l.out(q))
            hard(f"thigh buckle {i}", f, mt.round_off([(-0.027, -0.0165), (-0.006, -0.0165), (-0.002, -0.0125), (0.002, -0.0165), (0.027, -0.0165), (0.027, 0.0165), (0.002, 0.0165), (-0.002, 0.0125), (-0.006, 0.0165), (-0.027, 0.0165)], 0.003, 2), [(0, -0.004), (0, 0.0062), (0.0026, 0.0092)],
                 lambda t: Ink(t, pal, "polymer").hole(slab(np.abs(t.u), t.v, 0.0050, 0.0240, 0.002, (0.0205, 0)), 0.002, 0.7).cut(np.abs(t.u), 0.0010, 0.0009, 0.5).worn(np.minimum(t.e, np.abs(t.h - 0.009)), 0.34, 0.002).done(), scale=1.1)

        def p_plate(t):
            k = Ink(t, pal, "polymer")
            for a_ in (-1, 1):
                for v in (0.052, 0.014, -0.024, -0.060):
                    k.hole(slab(t.u, t.v, 0.0050, 0.0240, 0.0024, (a_ * 0.0425, v)), 0.0026, 0.75)
            return k.worn(t.e, 0.40, 0.0024).done()
        hard("leg plate", bent, mt.dense(mt.round_off([(-0.040, -0.088), (0.040, -0.088), (0.053, -0.066), (0.053, 0.058), (0.036, 0.088), (-0.036, 0.088), (-0.053, 0.058), (-0.053, -0.066)], 0.012, 3), 0.03), [(0, -0.010), (0, 0.0040), (0.0020, 0.0060)], p_plate, grid=0.024, scale=1.0)

        def p_shell(t):
            k = Ink(t, pal, "polymer", "#2b2b2c", rough=0.48)
            out = t.h > 0.030
            k.cut(np.where(out, 9, np.abs(t.h - 0.018)), 0.0011, 0.0011, 0.55)
            d = np.where(out, slab(t.u, t.v, 0.0240, 0.150, 0.007, (0.006, -0.010)), 9)  # the shape of the slide pressed into it
            k.up(0.0018 * step(0.0010, -0.0018, d)).cut(d, 0.0012, 0.0004, 0.28)
            g = np.where(out, slab(t.u, t.v, 0.0300, 0.0300, 0.012, (-0.0165, 0.030)), 9)  # and the guard of the trigger
            k.up(0.0014 * step(0.0010, -0.0018, g)).cut(g, 0.0012, 0.0004, 0.28)
            for at_ in ((0.0235, 0.046), (0.0195, -0.040), (-0.0120, -0.040)):
                k.screw(np.where(out, t.u, 9), t.v, at_, 0.0036)
            for v in np.arange(-0.062, -0.045, 0.0052):
                k.cut(np.where(out & (d > 0.001), t.v - v, 9), 0.0012, 0.0010, 0.4)
            return k.worn(np.minimum(np.abs(t.h - 0.034), t.e + 9 * (t.h < 0.03)), 0.42, 0.0026).done()
        hard("holster", flat, mt.round_off([(-0.0200, -0.082), (0.0240, -0.082), (0.0300, -0.070), (0.0310, 0.060), (0.0220, 0.068), (-0.0060, 0.064), (-0.0330, 0.050), (-0.0350, 0.020), (-0.0230, -0.006), (-0.0230, -0.074)], 0.006, 2), [(0, 0.002), (0, 0.0290), (0.0026, 0.0345), (0.0070, 0.0365)], p_shell, walls=1, scale=1.25)

        def p_slide(t):
            k = Ink(t, pal, "polymer", "#39393b", rough=0.34)
            k.m = np.full(len(t.P), 0.55, np.float32)
            return k.cut(np.abs(np.mod((t.v - 0.002) / 0.0036, 1) - 0.5) * 0.0036 + 9 * (t.v < 0.070), 0.0009, 0.0009, 0.55).worn(np.minimum(t.e, np.abs(t.h - 0.029)), 0.45, 0.0016).done()
        hard("pistol slide", flat, mt.box(0.0240, 0.048, 0.0025, 2, (0.0070, 0.078)), [(0, 0.006), (0, 0.0270), (0.0022, 0.0295)], p_slide, walls=1, scale=1.3)

        def p_grip(t):
            k = Ink(t, pal, "polymer", "#2a2a2b", rough=0.66)
            d = np.where(t.h > 0.025, t.e - 0.0060, -9)
            k.up(0.0005 * st.n_(t.P, 560, 741, 1) * step(0.0, 0.001, d)).cut(np.where(t.h > 0.02, np.abs(t.e - 0.0060), 9), 0.0008, 0.0004, 0.25)
            k.cut(t.u + 0.0890 - 0.36 * (t.v - 0.105), 0.0010, 0.0010, 0.6)  # where the magazine ends
            return k.worn(np.minimum(t.e, np.abs(t.h - 0.029)), 0.30, 0.0020).done()
        hard("pistol grip", flat, mt.round_off([(0.000, 0.060), (0.000, 0.0995), (-0.022, 0.1030), (-0.090, 0.1300), (-0.1030, 0.1260), (-0.0900, 0.0850), (-0.0560, 0.0770), (-0.030, 0.0620)], (0.002, 0.004, 0.008, 0.005, 0.005, 0.006, 0.010, 0.008), 2), [(0.0040, 0.0035), (0, 0.0080), (0, 0.0245), (0.0040, 0.0300)], p_grip, walls=2, scale=1.25)
        hard("holster hood", flat, mt.box(0.0330, 0.0120, 0.004, 2, (0.0070, 0.094)), [(0, 0.004), (0, 0.0330), (0.0020, 0.0355)], lambda t: Ink(t, pal, "polymer").screw(np.where(t.h > 0.03, t.u, 9), t.v, (0.0175, 0.094), 0.0030).worn(t.e, 0.4, 0.002).done(), walls=1)

        # up to the belt
        u_ = mt.Waist(self.waist.line, 0.0)
        s0 = float(np.interp(t0, u_.t, u_.s))
        top = u_(np.array(s0), np.array(0.020), np.array(0.0125))
        low = bent(np.array(0.0), np.array(0.060), np.array(0.0065))
        q = np.linspace(0, 1, 6)[:, None]
        X = top * (1 - q) + low * q
        tree = c_tree(self)
        for i, p in enumerate(X):
            h = tree.ray_cast(Vector(p + o * 0.2), Vector(-o), 0.3)[3]
            if h is not None:
                X[i] = p + o * max(0.2 - h + 0.006, 0)
        X[1:-1] = (X[:-2] + 2 * X[1:-1] + X[2:]) / 4

        def p_drop(t):
            k = Ink(t, pal, "web", "#2c2b29", across=t.s)
            return k.sew((1 - np.abs(t.a)) * 0.0220, t.s, 0.0032, much=0.45).tack(t.a * 0.022, t.s, (0, t.s.max() - 0.020), 0.030).worn((1 - np.abs(t.a)) * 0.022, 0.25, 0.002).done()
        self.add(mt.strip("holster strap", X, np.tile(o, (len(X), 1)), 0.044, 0.0030, p_drop, W=lambda x: self.thigh(x, z + 0.095)))

        # a long sheath hangs behind it
        t1 = np.radians(-142)
        b = self.leg(z + 0.004)
        o1 = mt.unit(b.out(t1))
        m = mt.Flat(b.at(t1) + o1 * 0.004, o1, axis + o1 * 0.06)

        def p_sheath(t):
            k = Ink(t, pal, "nylon", "#2a2928")
            out = t.h > 0.020
            k.sew(np.where(out, t.e, 9), t.u + t.v, 0.0035, much=0.45)
            k.patch(np.where(out, slab(t.u, t.v, 0.060, 0.022, 0.002, (0, -0.020)), 9), 0.0014, "web", "#31302d", sewn=0.0022, across=t.u)
            return k.worn(np.abs(t.h - 0.025), 0.26, 0.003).done()
        hard("sheath", m, mt.box(0.0400, 0.150, 0.007, 3, (0, 0.000)), [(0, -0.012), (0, 0.0200), (0.0030, 0.0255), (0.0085, 0.0280)], p_sheath, walls=1)
        hard("sheath flap", m, mt.round_off([(-0.021, 0.036), (0.021, 0.036), (0.021, 0.079), (-0.021, 0.079)], 0.006, 2), [(0, 0.010), (0, 0.0270), (0.0028, 0.0310)], lambda t: Ink(t, pal, "nylon", "#2a2928").sew(np.where(t.h > 0.02, t.e, 9), t.u + t.v, 0.0035, much=0.45).patch(np.where(t.h > 0.02, slab(t.u, t.v, 0.018, 0.018, 0.002, (0, 0.049)), 9), 0.0010, "velcro", "#242322", sewn=0).worn(t.e, 0.26, 0.002).done(), walls=1)

    def knees(self):
        """Hard caps over the knees, with a raised shield, rivets and a soft rim."""
        pal, q, B = self.pal, self.trousers, self.B
        knee = B["calf_l"][1]
        f = c_tree(self)
        out = mt.unit((0.07, -1, 0.06))
        m = mt.On(f, (knee[0], knee[1] - 0.05, knee[2] - 0.004), out, far=0.12)
        ring = mt.round_off([(-0.050, -0.086), (0.050, -0.086), (0.064, -0.050), (0.066, 0.040), (0.056, 0.084), (-0.056, 0.084), (-0.066, 0.040), (-0.064, -0.050)], 0.030, 3)

        def paint(t):
            k = Ink(t, pal, "polymer", pal["cap"], rough=0.62)
            d = t.e - 0.0155
            on = t.h > 0.010
            k.cut(np.where(on, d, 9), 0.0016, 0.0012, 0.35).up(0.0022 * step(0.0, 0.0030, np.where(on, d, -9)))
            for v in (0.030, -0.040):
                k.cut(np.where(on & (d > 0.004), np.abs(t.v - v - 0.25 * t.u ** 2 * 20), 9), 0.0014, 0.0010, 0.25)
            for x, y in ((0.047, 0.058), (0.054, -0.016), (0.041, -0.068)):
                r = np.hypot(np.abs(t.u) - x, t.v - y) * 0.75
                k.tint(pal["eyelet"], 0.85 * step(0.0042, 0.0036, np.where(on, r, 9))).up(0.0010 * np.sqrt(np.clip(1 - (np.where(on, r, 9) / 0.0042) ** 2, 0, 1))).cut(np.where(on, np.abs(r - 0.0046), 9), 0.0008, 0.0006, 0.45)
            k.over(step(0.0075, 0.0068, t.h), "nylon")
            n = np.abs(st.n_(t.P, 55, 733, 2))
            k.tint(pal["pale"], 0.30 * np.exp(-(n / 0.05) ** 2) * (d > 0) * step(0.05, 0.0, np.abs(t.v)))
            return k.worn(np.minimum(np.abs(t.h - 0.0150), np.abs(d - 0.002)), 0.34, 0.0030).dust(0.18).done()
        row = np.zeros(len(self.names))  # half and half, so that joints.py shares it out between shin, knee and thigh like the cloth below
        row[[self.names.index("thigh_l"), self.names.index("calf_l")]] = 0.5
        W = lambda x: np.repeat(row[None], len(x), 0)
        rise = lambda u, v: 0.007 * np.clip(1 - (u / 0.066) ** 2, 0, 1) * np.clip(1 - (v / 0.09) ** 2, 0, 1)
        o = mt.pad("knee cap", m, ring, [(0.0, -0.006), (-0.002, 0.0070), (0.0005, 0.0095), (0.0040, 0.0150), (0.0120, 0.0185)], paint, W=W, grid=0.030, rise=rise, scale=1.1)
        other = mt.mirrored(o)
        other.W = sew.mirror_weights(o.W, self.names)
        self.add(o, other)


def c_tree(rig):
    if not hasattr(rig, "_legs"):
        rig._legs = c.bvh(rig.trousers["x"], rig.trousers["F"])
    return rig._legs
