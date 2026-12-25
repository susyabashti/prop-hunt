"""Helpers for cutting draped clothes into game pieces, and small parts that more than one Hunter wears."""
import numpy as np
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import shapes as g


def ridges(x, F, it=14):
    """How far each point sticks out of its surroundings (folds and edges rub pale)."""
    return (((x - c.relax(x, F, it, 0.6)) * c.normals(x, F)).sum(1)).astype(np.float32)


def hidden(F, points, least=300):
    """Faces that can go because all their points are out of sight. Small patches stay, so no holes appear in the open."""
    m = points[F].all(1)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    G = F[m]
    n = len(points)
    e = np.stack([G, np.roll(G, -1, 1)], 2).reshape(-1, 2)
    _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), False)
    size = np.bincount(lab[G[:, 0]], minlength=lab.max() + 1)
    out = np.zeros(len(F), bool)
    out[np.nonzero(m)[0][size[lab[G[:, 0]]] >= least]] = True
    return out


def nearest(src, x, *vals):
    d, i = cKDTree(src).query(x, k=1)
    return [v[i] for v in vals]


def blend(x, W, r):
    """Soften weights between neighbouring points."""
    t = cKDTree(x)
    d, i = t.query(x, k=min(24, len(x)))
    w = np.exp(-(d / r) ** 2)
    w /= w.sum(1, keepdims=True)
    return np.einsum("nk,nkj->nj", w, W[i])


def frame(n):
    """Rotation that turns +Z to n and keeps +Y up."""
    n = np.asarray(n, float) / np.linalg.norm(n)
    y = np.array([0, 0, 1.0]) - n * n[2]
    y /= np.linalg.norm(y)
    return np.stack([np.cross(y, n), y, n], 1)


def rim(x, F, N, t):
    """A strip that turns the open edge inwards."""
    E = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2)
    k = np.sort(E, 1)
    u, inv, cnt = np.unique(k[:, 0].astype(np.int64) * len(x) + k[:, 1], return_inverse=True, return_counts=True)
    e = E[cnt[inv.ravel()] == 1]
    used, r = np.unique(e, return_inverse=True)
    r = r.reshape(-1, 2)
    m = len(used)
    # inwards: against the normal, and a little under the garment
    X = np.concatenate([x[used], x[used] - N[used] * t])
    return X, np.stack([r[:, 1], r[:, 0], r[:, 0] + m, r[:, 1] + m], 1)


def lathe(prof, n=12, axis="z"):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    V = np.concatenate([np.stack([r * np.cos(th), r * np.sin(th), np.full(n, z)], 1) for r, z in prof])
    return V, g.grid(n, len(prof))


def rounded(w, h, r, n=4):
    P = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        t = np.radians(a0 + np.linspace(0, 90, n))
        P.append(np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], 1))
    return np.concatenate(P)


def solid(name, x, F, paint, scale, bone):
    """A small hard part: split into panels where its faces turn sharply."""
    T = a.tris(F)
    return a.Piece(name, x, T, a.hi(x, T), np.zeros(len(T), int), paint, scale, bone=bone)


def button():
    return lathe([(0.0088, 0.0), (0.0088, 0.0022), (0.0078, 0.0034), (0.0062, 0.0030), (0.0052, 0.0022), (0.0004, 0.0021)], 12)


def buckle():
    """An oval-cornered plate with a raised rim."""
    P = [(rounded(0.070, 0.050, 0.016), 0.0), (rounded(0.070, 0.050, 0.016), 0.0030), (rounded(0.067, 0.047, 0.0145), 0.0042), (rounded(0.061, 0.041, 0.0115), 0.0042),
         (rounded(0.0585, 0.0385, 0.0102), 0.0026), (rounded(0.030, 0.018, 0.008), 0.0040), (rounded(0.002, 0.001, 0.0004), 0.0044)]
    V = np.concatenate([np.column_stack([p, np.full(len(p), z)]) for p, z in P])
    return V, g.grid(len(P[0][0]), len(P))


def badge(r=0.027):
    """A six-pointed star with a ball on each tip and a raised ring."""
    V, F = [], []
    m = 0

    def add(v, f):
        nonlocal m
        V.append(v), F.append(np.asarray(f) + m)
        m += len(v)
    t = np.radians(90 + 30 * np.arange(12))
    rr_ = np.where(np.arange(12) % 2 == 0, r, r * 0.56)
    o = np.stack([rr_ * np.cos(t), rr_ * np.sin(t)], 1)
    rows = [np.column_stack([o, 0 * t]), np.column_stack([o, 0 * t + 0.0016]), np.column_stack([o * 0.93, 0 * t + 0.0023]), np.column_stack([o * 0.02, 0 * t + 0.0034])]
    add(np.concatenate(rows), g.grid(12, 4))
    v, f = lathe([(r * 0.50, 0.0022), (r * 0.50, 0.0040), (r * 0.44, 0.0044), (r * 0.39, 0.0036)], 18)
    add(v, f)
    for a_ in t[::2]:
        v, f = lathe([(0.0030, 0.0), (0.0032, 0.0018), (0.0023, 0.0037), (0.0003, 0.0044)], 7)
        add(v + (r * 1.03 * np.cos(a_), r * 1.03 * np.sin(a_), 0), f)
    return np.concatenate(V), np.concatenate(F)
