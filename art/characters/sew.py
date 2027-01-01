"""Helpers for cutting draped clothes into game pieces, and small parts that more than one Hunter wears."""
import numpy as np
from scipy.spatial import ConvexHull, cKDTree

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


def largest_parts(F, n, least=2000):
    """Without the scraps left over when hidden cloth is cut away."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2)
    _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), False)
    size = np.bincount(lab[F[:, 0]], minlength=lab.max() + 1)
    return F[size[lab[F[:, 0]]] >= least]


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


def stiff(W, names, keep=0.35):
    """A garment without sleeves follows the arms only a little: the rest goes to the collar bones and the chest."""
    n = {k: i for i, k in enumerate(names)}
    W = np.array(W, float)
    for s in "lr":
        for k in ("upperarm_", "lowerarm_"):
            off = W[:, n[k + s]] * (1 - keep)
            W[:, n[k + s]] -= off
            W[:, n["clavicle_" + s]] += off * 0.4
            W[:, n["spine_03"]] += off * 0.6
    return W


def open_armpits(x, rest, B, reach=0.15, down=0.16):
    """Under a hanging arm the draped sleeve and the side of the garment fold into each other, which tears when the arm goes up. There, go back to the
    shape the garment was cut to, which has a clean armpit."""
    k = np.zeros(len(x))
    for s in "lr":
        a, b = B["upperarm_" + s][1:3]
        m = np.sign(a[0])
        at = a + [0.005 * m, 0, -0.10]
        d = x - at
        d[:, 2] = np.where(d[:, 2] < 0, np.minimum(d[:, 2] + down, 0), d[:, 2])  # a line that hangs down from the armpit
        k = np.maximum(k, np.clip(1.5 - 1.5 * np.linalg.norm(d * [1.0, 0.75, 1.0], axis=1) / reach, 0, 1))
    k = (k * k * (3 - 2 * k))[:, None]
    return x * (1 - k) + rest * k


def ease_weights(x, F, W, hold=None, jump=0.10, reach=0.075, it=260):
    """Where the weights of a garment change from one bone to another within a few threads, such as in an armpit, spread the change over a wider
    piece of cloth, so that it stretches there instead of tearing. hold: points that keep theirs."""
    from scipy.sparse import coo_matrix, diags
    e = np.unique(np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1), axis=0)
    sharp = np.abs(W[e[:, 0]] - W[e[:, 1]]).max(1) > jump
    if not sharp.any():
        return W
    d = cKDTree(x[np.unique(e[sharp])]).query(x)[0]
    move = np.clip(1.6 - 1.6 * d / reach, 0, 1)
    if hold is not None:
        move = move * ~hold
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(x), len(x))).tocsr()
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    W = np.asarray(W, float)
    for _ in range(it):
        W = W + (A @ W - W) * (0.8 * move)[:, None]
    return W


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


def outward(x, F):
    """Turn every closed part of a mesh so that its faces look outwards."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    T = a.tris(F)
    e = np.concatenate([T[:, :2], T[:, 1:]])
    n, part = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(x), len(x))), False)
    mid = np.stack([np.bincount(part, x[:, k], n) for k in range(3)], 1) / np.bincount(part, minlength=n)[:, None]
    p = x - mid[part]
    size = np.bincount(part[T[:, 0]], (np.cross(p[T[:, 0]], p[T[:, 1]]) * p[T[:, 2]]).sum(1), n)
    return np.where((size[part[T[:, 0]]] < 0)[:, None], T[:, ::-1], T)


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


def flat_sides(y, T, open_top=False):
    """Panels for a flat solid: its side, its underside and (unless it is hidden) its top."""
    f = np.cross(y[T[:, 1]] - y[T[:, 0]], y[T[:, 2]] - y[T[:, 0]])
    f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-12)
    lab = np.where(np.abs(f[:, 2]) < 0.6, 0, np.where(f[:, 2] < 0, 1, 2))
    if open_top:
        T, lab = T[lab != 2], lab[lab != 2]
    return T, np.unique(lab, return_inverse=True)[1].reshape(-1)


def glove(g_, B, paint, count=2500):
    """Both gloves as one piece, cut into palm and back. The painter also gets how far a point is along and across the hand."""
    x, F = g_["x"], g_["F"]
    h = a.hi(x, F, rest=g_["rest"], t=g_["t"].astype(np.float32), ridge=ridges(x, F, 6))
    y, T = a.lighter(x, F, count)
    m = y[T].mean(1)
    mn, = nearest(x, m, c.normals(c.relax(x, F, 6, 0.6), F))
    lab = np.zeros(len(T), int)
    back = {}
    lat, along = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    for s, k0 in (("l", 0), ("r", 2)):
        # the back of the hand faces away from the palm: across the knuckles and along the hand
        kn = B["pinky_01_" + s][1] - B["index_01_" + s][1]
        al = B["middle_01_" + s][1] - B["hand_" + s][1]
        d = np.cross(al, kn)
        d /= np.linalg.norm(d)
        if d[0] * (1 if s == "l" else -1) < 0:
            d = -d
        back[s] = d
        q = (x[:, 0] > 0) == (s == "l")
        lat[q] = ((x[q] - B["index_01_" + s][1]) @ kn) / (kn @ kn)
        along[q] = ((x[q] - B["hand_" + s][1]) @ al) / (al @ al)
        lab = np.where((m[:, 0] > 0) == (s == "l"), k0 + ((mn @ d) < 0), lab)
    h["lat"], h["along"] = lat, along
    h["back"] = np.where((x[:, 0] > 0)[:, None], back["l"], back["r"]).astype(np.float32)
    return a.Piece("gloves", y, T, h, a.tidy(lab, T, 5, 30), paint, 1.0, W=nearest(x, y, g_["W"])[0])


def loop(x, F, start):
    """The points of the open edge that passes nearest to `start`, in order."""
    E = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2)
    k = np.sort(E, 1)
    _, inv, cnt = np.unique(k[:, 0].astype(np.int64) * len(x) + k[:, 1], return_inverse=True, return_counts=True)
    e = dict(E[cnt[inv.ravel()] == 1].tolist())
    first = min(e, key=lambda i: ((x[i] - start) ** 2).sum())
    out, i = [first], e[first]
    while i != first and i in e and len(out) < len(e) + 1:
        out.append(i)
        i = e[i]
    return np.array(out)


def along(P):
    """The direction of a line at each of its points."""
    T = np.gradient(P, axis=0)
    return T / np.linalg.norm(T, axis=1, keepdims=True)


def strap(P, N, w, t):
    """A leather strip along P, lying on a surface with normals N. w = width, t = thickness."""
    T = along(P)
    S = np.cross(N, T)
    S /= np.linalg.norm(S, axis=1, keepdims=True)
    rows = [P + S * w / 2, P + S * w * 0.485 + N * t, P - S * w * 0.485 + N * t, P - S * w / 2]
    n = len(P)
    return np.concatenate(rows), g.grid(n, 4, closed=False)[:, ::-1]


def taut(x, side, front, back, neck, wide=0.088, n=44, gap=0.0052):
    """A strap pulled tight from the point `front` over one shoulder to the point `back` on the other side.
    x = points of what is worn under it. Seen from the side, a tight strap is the outline of the body without its hollows."""
    way = lambda y, z: np.where(y < neck[1], side * np.interp(z, [front[2], neck[2] - 0.02], [abs(front[0]), wide]), np.interp(z, [back[2], neck[2] - 0.190, neck[2] - 0.030], [back[0], 0, side * wide]))
    q = x[(np.abs(x[:, 0] - way(x[:, 1], x[:, 2])) < 0.013) & (x[:, 2] > np.where(x[:, 1] < neck[1], front[2] + 0.004, back[2] + 0.004))]
    p = np.concatenate([[front[1:]], [back[1:]], q[:, 1:]])
    h = ConvexHull(p).vertices  # anticlockwise
    h = np.roll(h, -list(h).index(1))
    h = h[:list(h).index(0) + 1][::-1]  # from the front over the top to the back
    if p[h][:, 1].max() < max(front[2], back[2]) + 0.02:
        raise ValueError("the strap went the wrong way round")
    P = p[h]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    P = np.stack([np.interp(np.linspace(0, L[-1], n), L, P[:, j]) for j in range(2)], 1)
    for _ in range(3):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = np.column_stack([np.zeros(n), -T[:, 1], T[:, 0]])
    P = np.column_stack([way(P[:, 0], P[:, 1]), P])
    for _ in range(6):
        P[1:-1, 0] = (P[:-2, 0] + 2 * P[1:-1, 0] + P[2:, 0]) / 4
    return P + N * gap, N


def rolled(ring, near, axis, prof, n=26, seed=1.0):
    """An end of cloth turned up: a soft flat roll round it. ring = points of the edge, near = points of the cloth beside it, axis = (start, end) of the limb,
    prof = (along the limb from the edge, outwards) for every row."""
    u0, u1 = axis
    d = (u1 - u0) / np.linalg.norm(u1 - u0)
    at = ((ring - u0) @ d).mean()
    e1 = np.cross(d, (0, 1, 0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    near = near[np.abs((near - u0) @ d - at + 0.02) < 0.026]
    mid = near.mean(0) - u0
    mid = mid - d * (mid @ d)
    q = near - u0 - mid
    ang, r = np.arctan2(q @ e2, q @ e1), np.hypot(q @ e1, q @ e2)
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    R = np.array([r[np.abs((ang - t + np.pi) % (2 * np.pi) - np.pi) < 0.22].max() for t in th])
    for _ in range(3):
        R = (np.roll(R, 1) + 2 * R + np.roll(R, -1)) / 4
    wob = 0.0014 * np.sin(3 * th + seed) + 0.0009 * np.sin(7 * th)
    V = np.concatenate([u0 + mid + d * (at + h + 0.8 * wob)[:, None] + (e1 * np.cos(th)[:, None] + e2 * np.sin(th)[:, None]) * (R + o + wob * (i > 1))[:, None] for i, (h, o) in enumerate(prof)])
    f = g.grid(n, len(prof))
    if ((V - u0 - mid - d * ((V - u0) @ d)[:, None]) * c.normals(V, f)).sum(1).mean() < 0:
        f = f[:, ::-1]
    return V, f


def merge(*parts):
    V, F, k, m = [], [], [], 0
    for i, (v, f) in enumerate(parts):
        V.append(v), F.append(a.tris(np.asarray(f)) + m), k.append(np.full(len(v), i))
        m += len(v)
    return np.concatenate(V), np.concatenate(F), np.concatenate(k)


def slit(T, k, m, parts):
    """Panels for a tube of m rings with k points each: cut open along its length and into `parts` strips. Returns the panels and what stays joined."""
    j, i = T % k, T // k
    j, i = np.where(np.ptp(j, 1) > 1, k - 1, j.min(1)), np.where(np.ptp(i, 1) > 1, m - 1, i.min(1))
    return (i * parts // m) * 3 + j * 3 // k, [(s * 3 + q, s * 3 + q + 1) for s in range(parts) for q in (0, 1)]


def scarf(mid, neck, chest, soft, rigid, paint, cloth, drop=0.030, fat=1.0, tails=((0.030, 0.092), (-0.026, 0.078)), knot=0.10, rings=34, round_=8):
    """A scarf rolled up, laid round the neck and knotted in front. mid = middle of the ring, drop = how much lower it hangs in front than at the sides.
    neck, chest = surfaces it lies on; soft, rigid = give the weights of points and of one point. tails = (sideways, length) of the ends.
    rings, round_ = points of the game mesh along the roll and around it."""
    from mathutils import Vector
    th = np.linspace(0, 2 * np.pi, 160, endpoint=False)
    R = []
    for t_ in th:
        d = np.array([np.sin(t_), -np.cos(t_), 0.0])
        o = mid + np.array([0, 0, -drop * np.cos(t_)])
        hits = [q[0] for q in (k.ray_cast(Vector(o + d * 0.20), Vector(-d), 0.20) for k in neck) if q[0] is not None]
        R.append(max(((np.array(q) - o) @ d for q in hits), default=0.06))
    R = np.array(R)
    R = np.array([np.roll(R, i)[:17].max() for i in range(8, 8 - 160, -1)])
    for _ in range(30):
        R = (np.roll(R, 1) + 2 * R + np.roll(R, -1)) / 4

    def ring(t_, extra):
        r = np.interp(np.mod(t_, 2 * np.pi), np.r_[th, 2 * np.pi], np.r_[R, R[:1]]) + extra
        return np.stack([mid[0] + r * np.sin(t_), mid[1] - r * np.cos(t_), mid[2] - drop * np.cos(t_)], 1)

    def bundle(m, k):
        t_ = np.linspace(0, 2 * np.pi, m, endpoint=False)
        w = fat * (0.0168 + 0.0018 * np.sin(3 * t_ + 1) - 0.0045 * np.exp(-((np.abs((t_ + np.pi) % (2 * np.pi) - np.pi)) / 0.20) ** 2))
        P = ring(t_, 0.0085 * fat)
        v, f = g.tube(P, w, k, closed=True)
        an, tt, ce = np.tile(np.linspace(0, 2 * np.pi, k, endpoint=False), m), np.repeat(t_, k), np.repeat(P, k, 0)
        fold = 0.10 * np.sin(4 * an + 9 * tt) + 0.06 * np.sin(7 * an - 14 * tt + 1) + 0.05 * np.sin(2 * an + 5 * tt)
        return ce + (v - ce) * (1 + fold)[:, None] * (1, 1, 1.25), f, an, tt
    hv, hf, hg, ht = bundle(220, 40)
    v, f = bundle(rings, round_)[:2]
    T = a.tris(f)
    lab, glue = slit(T, round_, rings, 2)
    out = [a.Piece("scarf", v, T, a.hi(hv, hf, g=np.stack([np.cos(hg), np.sin(hg)], 1).astype(np.float32), th=np.stack([np.cos(ht), np.sin(ht)], 1).astype(np.float32)), lab, paint, 1.0, glue, W=soft(v, 0.05))]
    k0 = ring(np.array([knot]), 0.018 * fat)[0]
    v, f = lathe([(0.001, -0.0165), (0.0100, -0.0130), (0.0142, -0.004), (0.0142, 0.005), (0.0098, 0.0135), (0.001, 0.0160)], 10)
    v = v * (1.25, 0.95, 0.95) * (1 + 0.10 * np.sin(5 * np.arctan2(v[:, 1], v[:, 0]) + 90 * v[:, 2]))[:, None] * fat
    o = solid("knot", v + k0, f, cloth, 0.9, None)
    o.W = np.repeat(rigid(k0), len(o.x), 0)
    out.append(o)
    for i, (dx, long) in enumerate(tails):
        t_ = np.linspace(0, 1, 9)
        P = k0 + np.stack([dx * t_ ** 0.8 + 0.004 * np.sin(5 * t_ + i), 0 * t_, -0.006 - long * t_], 1)
        for j, q in enumerate(P):
            ys = [h[0].y for h in (k.ray_cast(Vector((q[0], -1, q[2])), Vector((0, 1, 0))) for k in chest) if h[0] is not None]
            P[j, 1] = min(min(ys) - 0.0045 - 0.004 * (i == 0), 9) if ys else q[1]
        P[0, 1] = k0[1]
        P[1:-1, 1] = np.minimum(P[1:-1, 1], (P[:-2, 1] + P[2:, 1]) / 2)
        half = np.interp(t_, [0, 0.25, 0.80, 1], [0.0055, 0.0135, 0.0205, 0.0020]) * fat
        across = np.stack([np.full(9, 1.0), -0.35 * np.sin(4 * t_ + 2 * i), np.full(9, 0.25 if i else -0.25)], 1)
        v = np.concatenate([P - across * half[:, None], P + (0, -0.0035, 0), P + across * half[:, None]])
        q = np.arange(8)
        f = np.concatenate([np.stack([q, q + 9, q + 10, q + 1], 1), np.stack([q + 9, q + 18, q + 19, q + 10], 1)])[:, ::-1]
        out.append(a.Piece(f"tail{i}", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), cloth, 1.0, W=soft(v, 0.05)))
    return out


def mirror_weights(W, names):
    """The weights of the same points on the other side of the body."""
    other = [names.index(k[:-2] + {"_l": "_r", "_r": "_l"}[k[-2:]]) if k[-2:] in ("_l", "_r") else i for i, k in enumerate(names)]
    return W[:, other]
