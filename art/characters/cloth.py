"""Surfaces for clothes: cut from the body, subdivided, smoothed, evened out, and kept clear of what is under them."""
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

import human


def surface(H, level=1, keep=None):
    """The body as a smooth surface. Returns points, quads, skin weights and the base mesh's texture coordinates."""
    import skel
    f, ft = human.part("body")
    _, vt, *_ = human.base()
    if keep is not None:
        k = [i for i, q in enumerate(f) if keep(H.x[q].mean(0), q)]
        f, ft = [f[i] for i in k], [ft[i] for i in k]
    used = np.unique(np.concatenate(f))
    r = np.full(human.N, -1)
    r[used] = np.arange(len(used))
    W, names = skel.weights()
    x, F = H.x[used], np.array([[r[i] for i in q] for q in f])
    A = np.concatenate([x, W[used]], 1)
    for _ in range(level):
        A, F = catmull(A, F)
    return A[:, :3], F, A[:, 3:]


def catmull(A, F):
    """One Catmull-Clark step on quads, carrying any attributes."""
    n = len(A)
    fc = A[F].mean(1)
    E = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2)
    key = np.sort(E, 1)
    u, inv, cnt = np.unique(key[:, 0] * n + key[:, 1], return_inverse=True, return_counts=True)
    ends = np.stack([u // n, u % n], 1)
    mid = A[ends].mean(1)
    face_of = np.repeat(np.arange(len(F)), 4)
    acc = np.zeros((len(u), A.shape[1]))
    np.add.at(acc, inv, fc[face_of])
    border = cnt == 1
    ep = np.where(border[:, None], mid, (mid * 2 + acc) / 4)
    val = np.zeros(n)
    Q, R = np.zeros_like(A), np.zeros_like(A)
    np.add.at(Q, F.ravel(), np.repeat(fc, 4, 0))
    np.add.at(val, F.ravel(), 1)
    ev = np.zeros(n)
    for c in range(2):
        np.add.at(R, ends[:, c], mid)
        np.add.at(ev, ends[:, c], 1)
    val, ev = np.maximum(val, 1)[:, None], np.maximum(ev, 1)[:, None]
    vp = (Q / val + 2 * R / ev + (val - 3) * A) / val
    bs = np.zeros_like(A)
    bn = np.zeros(n)
    for c in range(2):
        np.add.at(bs, ends[border][:, c], A[ends[border][:, 1 - c]])
        np.add.at(bn, ends[border][:, c], 1)
    b = bn >= 2
    vp[b] = 0.75 * A[b] + 0.125 * bs[b]
    e = inv.reshape(-1, 4) + n
    c = np.arange(len(F)) + n + len(u)
    G = np.stack([np.stack([F[:, k], e[:, k], c, e[:, k - 1]], 1) for k in range(4)], 1).reshape(-1, 4)
    return np.concatenate([vp, ep, fc]), G


def compact(x, F, *extra):
    used = np.unique(F)
    r = np.full(len(x), -1)
    r[used] = np.arange(len(used))
    return (x[used], r[F], *[e[used] for e in extra])


def normals(x, F):
    n = np.zeros_like(x)
    F = np.asarray(F)
    last = F.shape[1] - 1  # triangles or quads
    a = np.cross(x[F[:, 2]] - x[F[:, 0]], x[F[:, 3]] - x[F[:, 1]]) if last == 3 else np.cross(x[F[:, 1]] - x[F[:, 0]], x[F[:, 2]] - x[F[:, 0]])
    for k in range(last + 1):
        np.add.at(n, F[:, k], a)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def neighbours(F, n):
    from scipy.sparse import coo_matrix
    E = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2)
    E = np.concatenate([E, E[:, ::-1]])
    A = coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (n, n)).tocsr()
    A.data[:] = 1
    return A


def border(F, n):
    E = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1).astype(np.int64)
    u, c = np.unique(E[:, 0] * n + E[:, 1], return_counts=True)
    b = np.zeros(n, bool)
    b[(u[c == 1] // n)] = b[(u[c == 1] % n)] = True
    return b


def relax(x, F, it=10, k=0.5, hold=None):
    """Even out the surface."""
    A = neighbours(F, len(x))
    d = np.asarray(A.sum(1)).ravel()
    b = border(F, len(x))
    x = x.copy()
    for _ in range(it):
        m = A @ x / d[:, None]
        w = np.full(len(x), k)
        w[b] = 0.0
        if hold is not None:
            w = w * (1 - hold)
        x += (m - x) * w[:, None]
    return x


def crossings(x, F):
    """Pairs of faces that go through each other."""
    t, F = bvh(x, F), np.asarray(F)
    o = np.array(t.overlap(t), int).reshape(-1, 2)
    o = o[o[:, 0] < o[:, 1]]
    return o[~(F[o[:, 0]][:, :, None] == F[o[:, 1]][:, None]).any((1, 2))]


def untie(x, F, rounds=80):
    """Where a fold goes through its neighbour, smooth it until both lie side by side. The rest stays as it is."""
    A = neighbours(F, len(x))
    d = np.asarray(A.sum(1)).ravel()
    x = x.copy()
    for _ in range(rounds):
        o = crossings(x, F)
        if not len(o):
            break
        k = np.zeros(len(x))
        k[np.asarray(F)[o].ravel()] = 1
        for _ in range(3):
            k = np.maximum(k, 0.75 * A.multiply(k[None]).max(1).toarray().ravel())
        for _ in range(4):
            x += (A @ x / d[:, None] - x) * (0.6 * k)[:, None]
    return x


def hem(x, F, it=40):
    """Turn a ragged cut edge into a smooth line."""
    n = len(x)
    E = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1).astype(np.int64)
    u, c = np.unique(E[:, 0] * n + E[:, 1], return_counts=True)
    e = np.stack([u[c == 1] // n, u[c == 1] % n], 1)
    x = x.copy()
    for k in range(it):
        s, m = np.zeros_like(x), np.zeros(n)
        for a, b in ((0, 1), (1, 0)):
            np.add.at(s, e[:, a], x[e[:, b]])
            np.add.at(m, e[:, a], 1)
        i = m > 0
        x[i] += (s[i] / m[i][:, None] - x[i]) * (0.6 if k % 2 == 0 else -0.35 if k < it - 6 else 0.4)
    return x


def largest(F, n, at_least=0.05):
    """Drop loose scraps: keep connected pieces with at least this share of the faces."""
    from scipy.sparse.csgraph import connected_components
    _, lab = connected_components(neighbours(F, n), directed=False)
    fl = lab[F[:, 0]]
    c = np.bincount(fl)
    return F[c[fl] >= at_least * len(F)]


def even(x, F, count, name="even", seed=1):
    """The same surface as evenly sized quads."""
    o = obj(name, x, F)
    for q in bpy.context.view_layer.objects:
        q.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.quadriflow_remesh(target_faces=count, use_mesh_symmetry=False, use_preserve_sharp=False, use_preserve_boundary=True, smooth_normals=False, seed=seed)
    me = o.data
    y = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", y)
    G = [list(p.vertices) for p in me.polygons]
    bad = sum(len(g) != 4 for g in G)
    G = np.array([g if len(g) == 4 else (g + [g[-1]])[:4] for g in G])
    bpy.data.objects.remove(o)
    print(f"{name}: {len(G)} even quads, {bad} odd ones", flush=True)
    return y.reshape(-1, 3), G


def carry(x, y, *a, k=4):
    """Copy values from points x to points y."""
    from scipy.spatial import cKDTree
    d, i = cKDTree(x).query(y, k=k)
    w = 1 / np.maximum(d, 1e-6) ** 2
    w /= w.sum(1, keepdims=True)
    return [np.einsum("nk,nk...->n...", w, v[i]) for v in a]


def bvh(x, F):
    return BVHTree.FromPolygons(x.tolist(), F.tolist())


def clear(x, tree, gap):
    """Push points out until they are at least `gap` from a surface."""
    x = x.copy()
    g = np.broadcast_to(gap, len(x))
    for i, p in enumerate(x):
        q, n, _, _ = tree.find_nearest(p)
        if q is None:
            continue
        q, n = np.array(q), np.array(n)
        h = (p - q) @ n
        if h < g[i]:
            x[i] = p + n * (g[i] - h)
    return x


def obj(name, x, F):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(x).tolist(), [], np.asarray(F).tolist())
    me.update()
    me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o
