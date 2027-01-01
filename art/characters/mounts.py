"""Flat things on round ones: pads, pouches, plates and straps are drawn flat, in metres, and then laid on a chest, a helmet or a belt.

A mount turns places on the drawing (u across, v up, h outwards) into places in the room, and back again, so that a painter knows where it is on the drawing."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import sew
import shapes
import shell


def unit(q):
    q = np.asarray(q, float)
    return q / np.linalg.norm(q)


class Flat:
    """A plane at `at` that looks towards `out`."""

    def __init__(self, at, out, up=(0, 0, 1.0)):
        self.at, self.z = np.asarray(at, float), unit(out)
        self.y = unit(np.asarray(up, float) - self.z * (np.asarray(up, float) @ self.z))
        self.x = np.cross(self.y, self.z)

    def __call__(self, u, v, h=0.0):
        u, v, h = np.broadcast_arrays(np.asarray(u, float), v, h)
        return self.at + u[..., None] * self.x + v[..., None] * self.y + h[..., None] * self.z

    def uv(self, P):
        d = P - self.at
        return np.stack([d @ self.x, d @ self.y], 1)


class Front(Flat):
    """Like Flat, but bent: depth(u, v) says how far the surface lies behind the plane."""

    def __init__(self, at, out, depth, up=(0, 0, 1.0)):
        super().__init__(at, out, up)
        self.depth = depth

    def __call__(self, u, v, h=0.0):
        u, v, h = np.broadcast_arrays(np.asarray(u, float), v, h)
        return super().__call__(u, v, h - self.depth(u, v))


class On(Flat):
    """Like Flat, but it follows a surface `tree`, seen along the way out."""

    def __init__(self, tree, at, out, up=(0, 0, 1.0), far=0.05):
        super().__init__(at, out, up)
        self.tree, self.far = tree, far

    def __call__(self, u, v, h=0.0):
        u, v, h = (np.array(q, float) for q in np.broadcast_arrays(np.asarray(u, float), v, h))
        P = super().__call__(u, v, 0.0).reshape(-1, 3)
        D = np.full(len(P), np.nan)
        for i, p in enumerate(P):
            d = self.tree.ray_cast(Vector(p + self.z * self.far), Vector(-self.z), 2 * self.far)[3]
            D[i] = self.far - d if d is not None else np.nan
        D = np.where(np.isfinite(D), D, np.nanmin(D))
        return super().__call__(u, v, D.reshape(u.shape) + h)


class Ball(Flat):
    """The surface `tree` seen from a point inside of it: for a helmet. u and v are metres at the distance r."""

    def __init__(self, tree, middle, out, r, up=(0, 0, 1.0)):
        super().__init__(middle, out, up)
        self.tree, self.r = tree, r

    def __call__(self, u, v, h=0.0):
        u, v, h = (np.array(q, float) for q in np.broadcast_arrays(np.asarray(u, float), v, h))
        d = self.z * self.r + u[..., None] * self.x + v[..., None] * self.y
        d /= np.linalg.norm(d, axis=-1, keepdims=True)
        D = d.reshape(-1, 3)
        R = np.empty(len(D))
        for i, q in enumerate(D):
            hit = self.tree.ray_cast(Vector(self.at + q * 0.4), Vector(-q), 0.4)[3]
            R[i] = 0.4 - hit if hit is not None else np.nan
        R = np.where(np.isfinite(R), R, np.nanmedian(R)) if np.isfinite(R).any() else np.full(len(D), self.r)
        return self.at + d * (R.reshape(u.shape) + h)[..., None]

    def uv(self, P):
        d = P - self.at
        return np.stack([d @ self.x, d @ self.y], 1) / np.maximum(d @ self.z, 1e-3)[:, None] * self.r


class Waist:
    """Round the body at the height of a gear.Round: u = metres along it from the middle of the front, to his left; v = height above it."""

    def __init__(self, line, lift=0.0):
        self.line, self.lift = line, lift
        self.t = np.linspace(-np.pi, np.pi, 721)
        r = line.reach(self.t) + lift
        P = np.stack([r * np.sin(self.t), -r * np.cos(self.t)], 1)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        self.s = L - L[360]

    def angle(self, u):
        return np.interp(u, self.s, self.t)

    def __call__(self, u, v, h=0.0):
        u, v, h = np.broadcast_arrays(np.asarray(u, float), v, h)
        t = self.angle(u)
        r = self.line.reach(t) + self.lift + h
        return np.stack([self.line.C[0] + r * np.sin(t), self.line.C[1] - r * np.cos(t), self.line.z + v], -1)

    def uv(self, P):
        t = np.arctan2(P[:, 0] - self.line.C[0], -(P[:, 1] - self.line.C[1]))
        return np.stack([np.interp(t, self.t, self.s), P[:, 2] - self.line.z], 1)

    def flat(self, u, v=0.0, h=0.0):
        """The plane that touches it at u, for boxes."""
        t = float(self.angle(u))
        return Flat(self(u, v, h), self.line.out(t))


# ---------------------------------------------------------------- drawings

def box(w, h, r=0.006, n=3, at=(0, 0)):
    """A rectangle with round corners."""
    return sew.rounded(w, h, min(r, w / 2 - 1e-4, h / 2 - 1e-4), n) + at


def round_off(P, r=0.008, n=3):
    """The corners of an outline, made round. r = one radius, or one for each corner."""
    P = np.asarray(P, float)
    r = np.broadcast_to(r, len(P))
    out = []
    for i, p in enumerate(P):
        a_, b_ = P[i - 1] - p, P[(i + 1) % len(P)] - p
        la, lb = np.linalg.norm(a_), np.linalg.norm(b_)
        k = min(r[i], 0.45 * la, 0.45 * lb)
        s, e = p + a_ / la * k, p + b_ / lb * k
        t = np.linspace(0, 1, n)[:, None]
        out.append((1 - t) ** 2 * s + 2 * t * (1 - t) * p + t * t * e if k > 1e-4 else p[None])
    return np.concatenate(out)


def dense(P, d, closed=True):
    """The same line with a point at least every d metres, keeping its corners."""
    Q = np.concatenate([P, P[:1]]) if closed else P
    out = [np.linspace(p, q, max(int(np.ceil(np.linalg.norm(q - p) / d)), 1), endpoint=False) for p, q in zip(Q[:-1], Q[1:])]
    return np.concatenate(out if closed else [*out, P[-1:]])


def inwards(P):
    """For every point of an outline, which way is in. Corners count by the width of the offset line, so straight edges stay parallel."""
    e = np.roll(P, -1, 0) - P
    n = np.stack([-e[:, 1], e[:, 0]], 1) / np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
    if (P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]).sum() < 0:
        n = -n
    m = n + np.roll(n, 1, 0)
    k = np.maximum((m * m).sum(1, keepdims=True) / 2, 0.35)
    return m / k


def softer(r, rounds=2):
    """A profile with its corners taken off."""
    r = np.asarray(r, float)
    for _ in range(rounds):
        r = np.concatenate([r[:1], np.stack([0.75 * r[:-1] + 0.25 * r[1:], 0.25 * r[:-1] + 0.75 * r[1:]], 1).reshape(-1, 2), r[-1:]])
    return r


def sheet(mount, ring, prof, grid, rise=None):
    """One closed drawing with its edge profile [(how far in, how high)]. rise(u, v) adds height in the middle. Returns points, triangles, the row of each point, u, v, h."""
    n, way = len(ring), inwards(ring)
    U = [ring + way * i for i, _ in prof]
    H = [np.full(n, h) for _, h in prof]
    F = a.tris(shapes.grid(n, len(prof)))
    last, top = U[-1], prof[-1][1]
    lo, hi = last.min(0), last.max(0)
    p = shell.lattice((lo[0] + grid * 0.5, hi[0]), (lo[1] + grid * 0.5, hi[1]), grid) if grid else np.zeros((0, 2))
    v, f = shell.cut_out(last, [], p, (grid or 1) * 0.55)
    # the first points of the filling are those of the last row
    k = cKDTree(v).query(last)[1]
    new = np.setdiff1d(np.arange(len(v)), k)
    at = np.empty(len(v), int)
    m = n * (len(prof) - 1)
    at[k] = m + np.arange(n)
    at[new] = n * len(prof) + np.arange(len(new))
    U, H = np.concatenate([*U, v[new]]), np.concatenate([*H, np.full(len(new), top)])
    if rise is not None:
        inside = np.r_[np.repeat([0] * (len(prof) - 1) + [1], n), np.ones(len(new))]
        H = H + rise(U[:, 0], U[:, 1]) * inside
    row = np.r_[np.repeat(np.arange(len(prof)), n), np.full(len(new), len(prof))]
    X = mount(U[:, 0], U[:, 1], H)
    F, G = np.asarray(F), at[f]
    G = G[(G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 0] != G[:, 2])]
    up = mount(U[:, 0], U[:, 1], H + 0.001) - X
    for q in (F, G):
        m_ = np.cross(X[q[:, 1]] - X[q[:, 0]], X[q[:, 2]] - X[q[:, 0]])
        if q is G:
            bad = (m_ * up[q].mean(1)).sum(1) < 0
            q[bad] = q[bad][:, ::-1]
        else:  # the sides look away from the middle of the drawing
            e = X[:n].mean(0)
            if (m_ * (X[q].mean(1) - e)).sum() < 0:
                q[:] = q[:, ::-1]
    return X, np.concatenate([F, G]), row, U, H


def pad(name, mount, ring, prof, paint, scale=1.0, grid=0.0, W=None, bone=None, walls=0, rise=None, fine=None):
    """A piece of gear. ring = its outline on the drawing, prof = its edge from the ground up, [(how far in, how high)]; its back stays open.
    walls = how many rows of the profile are its sides, which are unfolded separately when they are high. paint(t) also gets t.u, t.v, t.e (distance to the outline) and t.h."""
    if fine is None:  # small things need a finer drawing, or their edges come out ragged
        bevel = max(q for q, _ in prof) - min(q for q, _ in prof)
        fine = float(np.clip(min(np.ptp(ring, axis=0).min() / 9, 1.2 * bevel if bevel > 0 else 1), 0.0008, 0.006))
    x, F, row, U, h = sheet(mount, ring, prof, grid, rise)
    ring_ = dense(ring, fine)
    hx, hF, _, hU, hh = sheet(mount, ring_, softer(prof), fine * 1.5, rise)
    lab = np.zeros(len(F), int)
    if walls:
        side = row[F].max(1) <= walls
        m = U[F].mean(1) - (ring.max(0) + ring.min(0)) / 2
        size = np.ptp(ring, axis=0) / 2
        q = m / size
        lab = np.where(side, 1 + np.where(np.abs(q[:, 0]) > np.abs(q[:, 1]), np.where(q[:, 0] > 0, 0, 1), np.where(q[:, 1] > 0, 2, 3)), 0)
        lab = np.unique(lab, return_inverse=True)[1].reshape(-1)
    tree = cKDTree(dense(ring, 0.001))

    def painter(t):
        q = mount.uv(t.P)
        t.u, t.v = q[:, 0].astype(np.float32), q[:, 1].astype(np.float32)
        t.e, t.h = tree.query(q, workers=4)[0].astype(np.float32), t.get("h")
        return paint(t)
    if W is not None and np.ndim(W) == 1:
        W = np.repeat(np.asarray(W)[None], len(x), 0)
    elif callable(W):
        W = W(x)
    return a.Piece(name, x, F, a.hi(hx, hF, h=hh.astype(np.float32)), lab, painter, scale, W=W, bone=bone)


def mirrored(p, name=None):
    """The same piece on the other side of the body."""
    M = np.array([-1.0, 1, 1])
    hi = {k: v for k, v in p.hi.items() if k != "tree"}
    hi["x"], hi["N"], hi["F"] = hi["x"] * M, hi["N"] * M, hi["F"][:, ::-1]
    f = p.paint

    class Seen:  # the painter sees the side it knows
        def __init__(self, t):
            self.t, self.P, self.N, self.Q = t, t.P * np.float32(M), t.N * np.float32(M), t.Q * np.float32(M)
            self.hem, self.seam, self.edge, self.piece = t.hem, t.seam, t.edge, t.piece

        def get(self, k):
            return self.t.get(k) * np.float32(M) if k in ("x", "N", "rest") else self.t.get(k)
    return a.Piece(name or p.name + " right", p.x * M, p.F[:, ::-1], hi, p.panel, lambda t: f(Seen(t)), p.scale, p.glue, W=p.W, bone=p.bone, N=None if p.N is None else p.N * M)


def strip(name, P, N, wide, thick, paint, scale=1.0, W=None, bone=None, fine=5, parts=1, edge=0.0012):
    """A strap along P with the way out N: flat, with soft edges. paint(t) also gets t.s (metres along it), t.a (-1 to 1 across it)."""
    def mesh(P, N, prof):
        T = sew.along(P)
        N = N - T * (N * T).sum(1, keepdims=True)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        S = np.cross(N, T)
        w = np.broadcast_to(wide, len(P))[:, None] if np.ndim(wide) == 0 else np.interp(np.linspace(0, 1, len(P)), np.linspace(0, 1, len(wide)), wide)[:, None]
        V = np.concatenate([P + S * (q * w / 2 + np.sign(q) * o) + N * h for q, o, h in prof])
        F = shapes.grid(len(P), len(prof), closed=False)
        if (c.normals(V, F)[len(P):2 * len(P)] * N).sum() < 0:
            F = F[:, ::-1]
        return V, F
    P, N = np.asarray(P, float), np.asarray(N, float)
    if thick < 0.004:
        lo = [(1, 0, 0), (1, -edge * 0.6, thick), (-1, -edge * 0.6, thick), (-1, 0, 0)]
    else:
        lo = [(1, 0, 0), (1, 0, thick * 0.55), (1, -thick * 0.45, thick), (-1, -thick * 0.45, thick), (-1, 0, thick * 0.55), (-1, 0, 0)]
    lo = [(q, o, h) for q, o, h in lo]
    x, F = mesh(P, N, lo)
    t = np.linspace(0, len(P) - 1, (len(P) - 1) * fine + 1)
    g = lambda q: np.stack([np.interp(t, np.arange(len(P)), q[:, j]) for j in range(3)], 1)
    HP, HN = g(P), g(N)
    pr = []
    for (q0, o0, h0), (q1, o1, h1) in zip(lo[:-1], lo[1:]):
        m = 9 if q0 != q1 else 3
        for k in np.linspace(0, 1, m, endpoint=False):
            pr.append((q0 + (q1 - q0) * k, o0 + (o1 - o0) * k if q0 == q1 else (o0 * (1 - k) + o1 * k), h0 + (h1 - h0) * k))
    pr.append(lo[-1])
    hx, hF = mesh(HP, HN, pr)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(HP, axis=0), axis=1))]
    hi = a.hi(hx, hF, s=np.tile(L, len(pr)).astype(np.float32), a=np.repeat([q for q, _, _ in pr], len(HP)).astype(np.float32))
    T = a.tris(F)
    i = np.tile(np.arange(len(P) - 1), len(T) // (len(P) - 1))
    lab = i * parts // (len(P) - 1)

    def painter(t_):
        t_.s, t_.a = t_.get("s"), t_.get("a")
        return paint(t_)
    if W is not None and np.ndim(W) == 1:
        W = np.repeat(np.asarray(W)[None], len(x), 0)
    elif callable(W):
        W = W(x)
    return a.Piece(name, x, T, hi, lab, painter, scale, [(k, k + 1) for k in range(parts - 1)], W=W, bone=bone)


def smooth(P, n, r=0):
    """n points evenly along a soft line through P."""
    import stuff as st
    Q = st.smooth(np.asarray(P, float), 10)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    return np.stack([np.interp(np.linspace(0, L[-1], n), L, Q[:, j]) for j in range(Q.shape[1])], 1)
