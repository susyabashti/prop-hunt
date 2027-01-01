"""Things more than one Hunter carries: straps and belts round the body, pouches, bands round a limb, chains, laces, shotgun shells."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import sew
import shapes
from hunters.tinker.clothes import profile
from skinpaint import step


class Round:
    """A closed line round the body at the height z, stretched over the points x. C = its middle."""

    def __init__(self, x, C, z, lift=0.0015, near=0.022, smooth=3):
        self.C, self.z, self.th = np.asarray(C, float)[:2], float(z), np.linspace(-np.pi, np.pi, 145)[:-1]
        r = profile(x, self.C, z, self.th, near=near) + lift
        for _ in range(smooth):
            r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
        self.r = r

    def reach(self, t):
        return np.interp(np.mod(np.asarray(t) + np.pi, 2 * np.pi) - np.pi, np.r_[self.th, np.pi], np.r_[self.r, self.r[:1]])

    def at(self, t, lift=0.0):
        r = self.reach(t) + lift
        return np.array([self.C[0] + r * np.sin(t), self.C[1] - r * np.cos(t), self.z])

    def out(self, t):
        return np.array([np.sin(t), -np.cos(t), 0.0])

    def belt(self, name, paint, w, t, soft, n=52, scale=1.0):
        """A strap along this line, as a piece."""
        v, f, _ = shapes.belt(lambda q: (self.C, self.reach(q)), self.z, w=w, t=t, n=n)
        m = v[f].mean(1)
        ang = np.arctan2(m[:, 0] - self.C[0], m[:, 1] - self.C[1])
        lab = np.tile(np.clip(((ang + np.pi) / (2 * np.pi / 3)).astype(int), 0, 2), 2)
        return a.Piece(name, v, f, a.hi(v, f), lab, paint, scale, [(0, 1), (1, 2)], W=soft(v))

    def tight(self):
        """The same line as the shared code wants it for a garment that a belt holds in."""
        return dict(C=self.C, z=self.z, th=np.mod(self.th, 2 * np.pi)[np.argsort(np.mod(self.th, 2 * np.pi))], r=self.r[np.argsort(np.mod(self.th, 2 * np.pi))])


def pouch(solid, C, th, w, z0, z1, deep, flap=0.45, tongue=0.0):
    """A box-shaped pouch with a flap, sewn on whatever `solid` is, at the angle th. Returns (points, faces, u, v) of the pouch and of its flap.
    u runs from -1 to 1 across, v from 0 at the top to 1 at the bottom. tongue = how much longer the flap is in its middle."""
    d, side = np.array([np.sin(th), -np.cos(th), 0.0]), np.array([np.cos(th), np.sin(th), 0.0])

    def on(u, z, lift):
        p = np.array([C[0], C[1], z]) + side * u * w / 2 + d * 0.5
        h = solid.ray_cast(Vector(p), Vector(-d))[0]
        return np.array(h) + d * lift if h is not None else np.full(3, np.nan)
    us = np.array([-1, -0.95, -0.62, -0.22, 0.22, 0.62, 0.95, 1])
    base = np.array([[on(u, z, 0) @ d for u in us] for z in np.linspace(z1, z0, 5)])
    base = np.where(np.isfinite(base), base, np.nanmedian(base))
    flat = np.polynomial.polynomial.polyfit(np.linspace(0, 1, 5), base.mean(1), 1)  # its front is flatter than the body

    def put(u, v, lift, stiff=0.6):
        z = z1 + (z0 - z1) * v
        near = np.array([np.interp(u, us, [np.interp(v, np.linspace(0, 1, 5), base[:, k]) for k in range(len(us))])])[0]
        r = near + lift if lift < 0.002 else near * (1 - stiff) + stiff * (flat[0] + flat[1] * v) + lift
        r = max(r, near + 0.0006)
        p = np.array([C[0], C[1], z]) + side * u * w / 2
        return p + d * (r - p @ d)

    def mesh(vs, lifts, ends=None):
        U, V, P = [], [], []
        for i, (v, l) in enumerate(zip(vs, lifts)):
            for u in us:
                v_ = v if ends is None or i == 0 else v * (1 + ends * (1 - u * u))
                P.append(put(u * (1.0 if ends is None else 1.03), v_, l if abs(u) < 0.99 else 0.0008 if ends is None else l * 0.45)), U.append(u), V.append(v_)
        P = np.array(P)
        F = shapes.grid(len(us), len(vs), closed=False)
        if (c.normals(P, F) @ d).mean() < 0:
            F = F[:, ::-1]
        return P, F, np.array(U, np.float32), np.array(V, np.float32)
    box = mesh([0.0, 0.015, 0.10, 0.5, 0.90, 0.985, 1.0], [0.0008, deep * 0.80, deep, deep * 1.05, deep, deep * 0.80, 0.0008])
    lid = mesh([-0.05, -0.02, 0.03, 0.12, flap * 0.62, flap, flap + 0.004], [0.0012, deep * 0.55, deep + 0.0022, deep + 0.0036, deep * 1.05 + 0.0040, deep * 1.05 + 0.0034, deep + 0.0010], tongue)
    return box, lid


def band(x, axis, f, w, t, n=22, loose=0.0008):
    """A band round a limb. axis = (start, end) of the limb, f = how far along it, w = width, t = thickness. Returns points, faces and at(angle, lift) -> (point, outwards)."""
    u0, u1 = (np.asarray(q, float) for q in axis)
    L = np.linalg.norm(u1 - u0)
    d = (u1 - u0) / L
    e1 = np.cross(d, (0, 1.0, 0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    s = (x - u0) @ d
    p = x[(np.abs(s - f * L) < 0.007) & (np.linalg.norm(x - u0 - d * s[:, None], axis=1) < 0.09)]
    mid = p.mean(0)
    mid = mid + d * (f * L - (mid - u0) @ d)
    q = p - mid
    an, r = np.arctan2(q @ e2, q @ e1), np.hypot(q @ e1, q @ e2)
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    R = np.array([r[np.abs((an - k + np.pi) % (2 * np.pi) - np.pi) < 0.30].max(initial=0.02) for k in th]) + loose
    for _ in range(2):
        R = (np.roll(R, 1) + 2 * R + np.roll(R, -1)) / 4
    out = lambda k: e1 * np.cos(k) + e2 * np.sin(k)
    rows = [np.array([mid + d * h * w + out(k) * (R_ + o * t) for k, R_ in zip(th, R)]) for o, h in ((0, -0.5), (0.9, -0.46), (1.0, 0.0), (0.9, 0.46), (0, 0.5))]
    v, F = np.concatenate(rows), shapes.grid(n, 5)
    if ((v - mid) * c.normals(v, F)).sum(1).mean() < 0:
        F = F[:, ::-1]
    return v, F, lambda k, lift=0.0: (mid + out(k) * (np.interp(np.mod(k, 2 * np.pi), np.r_[th, 2 * np.pi], np.r_[R, R[:1]]) + lift), out(k)), d


def tubing(name, P, r, paint, k=6, closed=False, beads=None, parts=4, scale=0.75, fine=6):
    """A cord or chain along P. beads = length of a link; the painter gets `s`, the length along it."""
    P = np.asarray(P, float)
    v, f = shapes.tube(P, r, k, closed=closed)
    Q = np.concatenate([P, P[:1]]) if closed else P
    t = np.linspace(0, len(Q) - 1, (len(Q) - 1) * fine + 1)[:-1 if closed else None]
    H = np.stack([np.interp(t, np.arange(len(Q)), Q[:, j]) for j in range(3)], 1)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(H, axis=0), axis=1))]
    hv, hf = shapes.tube(H, r, 14, closed=closed)
    T = a.tris(f)
    lab, glue = sew.slit(T, k, len(P), parts)
    return a.Piece(name, v, T, a.hi(hv, hf, s=np.repeat(L, 14).astype(np.float32), turn=np.tile(np.linspace(0, 2 * np.pi, 14, endpoint=False), len(H)).astype(np.float32)), lab, paint, scale, glue)


def links(t, col, dark, long=0.0062, rough=0.26):
    """A metal chain: every second link stands on its edge."""
    import stuff as st
    r = st.metal(t, col, dark, rough, 5, 0.45)
    s = t.get("s") / long
    k = np.abs(np.mod(s, 1) - 0.5) * 2
    gap = step(0.80, 0.98, k)
    hole = step(0.42, 0.20, k) * (np.mod(np.floor(s), 2) > 0.5)
    r["color"] = st.shade(r["color"], 1 - 0.62 * np.maximum(gap, 0.75 * hole))
    r["height"] = r["height"] - 0.0010 * gap - 0.0006 * hole
    return r


def laces(shoe, s, foot, low=0.022, high=0.150, rows=6, r=0.0016, bow=1.0):
    """Crossed laces up the front of a boot or shoe, and a bow. s = 1 for the left foot; low, high = heights of the lacing above the ground, measured in front of the shin."""
    cx = s * (foot[0] + 0.004)

    def on(x, z, lift=0.0014):  # the lacing runs along the instep: look at it from the front and above
        h, n, *_ = shoe.ray_cast(Vector((cx + x, -0.6, z + 0.40)), Vector((0, 0.78, -0.625)))
        if h is None:
            h, n = Vector((cx + x, foot[1], z)), Vector((0, -1, 0))
        return np.array(h) + np.array(n) * lift
    level = np.linspace(low, high, rows + 1)
    parts = []
    for i in range(rows):
        for k in (1, -1):
            P = np.array([on(k * 0.0165 * q, level[i] + (level[i + 1] - level[i]) * (q + 1) / 2, 0.0014 + (0.0022 if k > 0 else 0.0004) * (1 - q * q)) for q in np.linspace(-1, 1, 4)])
            parts.append(shapes.tube(P, r, 4))
    top = on(0, level[-1], 0.003)
    for k in (1, -1):
        for n, x_, y_, z_ in ((8, lambda t: 0.030 * np.sin(np.pi * t) ** 1.2, lambda t: 0.010 * np.sin(np.pi * t), lambda t: -0.016 * np.sin(np.pi * t) ** 2 + 0.006 * np.cos(np.pi * t)),
                              (5, lambda t: 0.004 + 0.016 * t, lambda t: 0.012 * np.sin(2.2 * t), lambda t: -0.036 * t ** 1.3)):
            t = np.linspace(0, 1, n)
            P = [on(k * bow * x, level[-1] + 0.75 * bow * z, 0.0030 + 0.5 * y) for x, y, z in zip(x_(t), y_(t), z_(t))]
            parts.append(shapes.tube(np.array(P), r, 4))
    v, f, _ = sew.merge(*parts)
    return v, f


def lace_holes(shoe, s, foot, low, high, rows, side=0.0165):
    """Where the laces of laces() turn: there the eyelets are."""
    cx, out = s * (foot[0] + 0.004), []
    for z in np.linspace(low, high, rows + 1):
        for k in (1, -1):
            h = shoe.ray_cast(Vector((cx + k * side, -0.6, z + 0.40)), Vector((0, 0.78, -0.625)))[0]
            if h is not None:
                out.append(np.array(h))
    return np.array(out)


def shell(r=0.0101, long=0.058):
    """A shotgun shell, brass end up: it hangs in its loop with the crimped end down."""
    h = long / 2
    return sew.lathe([(0.0004, -h + 0.0012), (r * 0.55, -h), (r * 0.96, -h + 0.0010), (r, -h + 0.004), (r, h - 0.0175), (r * 1.03, h - 0.0170), (r * 1.03, h - 0.0018), (r * 1.14, h - 0.0016), (r * 1.14, h), (r * 0.42, h), (0.0004, h - 0.0008)], 12)


def holder(r=0.0113, w=0.026, h=0.024):
    """The elastic or leather loop that holds a shell on a belt."""
    th = np.linspace(-1, 1, 7)
    X = np.stack([th * w / 2, 0 * th, (r * 2) * np.sqrt(np.clip(1 - np.abs(th) ** 3.2, 0, 1))], 1)
    V = np.concatenate([X + (0, -h / 2, 0), X + (0, h / 2, 0)])
    i = np.arange(6)
    return V, np.stack([i, i + 1, i + 8, i + 7], 1)


def nearest_weights(*worn):
    """Bone weights for things that lie on clothes: those of the cloth under them. worn = (points, weights) of every layer."""
    X, W = np.concatenate([q[0] for q in worn]), np.concatenate([q[1] for q in worn])
    tree = cKDTree(X)

    def soft(v, r=0.04):
        w = W[tree.query(v)[1]]
        return sew.blend(v, w, r) if len(v) > 24 else w
    return soft
