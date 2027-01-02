"""Turn the draped, high-detail clothes into light game meshes with panels, texture space and bone weights."""
import os
import sys

import bpy
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

import cloth as c
import tex

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../fabrics"))
import sheet as fabric


METHOD = "MINIMUM_STRETCH"
STEPS = 1000  # After the usual 10 a long coat is still laid out up to five times too long in places, and its weave is smeared. Takes a minute.


def tris(F):
    F = np.asarray(F)
    return F if F.shape[1] == 3 else np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])


def object_(name, x, F):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(x).tolist(), [], np.asarray(F).tolist())
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def evaluate(o):
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = e.to_mesh()
    x = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", x)
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", T)
    e.to_mesh_clear()
    return x.reshape(-1, 3).astype(float), T.reshape(-1, 3)


def lighter(x, F, count, name="low"):
    """Fewer triangles, spent where the surface bends."""
    T = tris(F)
    if len(T) <= count:
        return x, T
    o = object_(name, x, T)
    m = o.modifiers.new("d", "DECIMATE")
    m.ratio = count / len(T)
    m.use_collapse_triangulate = True
    y, G = evaluate(o)
    bpy.data.objects.remove(o)
    return y, G


def along_middle(y, T, x, near=0.0055):
    """The same light mesh with edges along the seam in the middle (x = 0), so that the seam and the edge of the panels run straight. x = the points of the detailed surface."""
    y, T = np.array(y, float), np.asarray(T)
    tree = cKDTree(x[np.abs(x[:, 0]) < 0.012])

    def onto(q):
        q = np.array(q, float)
        q[:, 0] = 0
        q[:, 1:] = tree.data[tree.query(q)[1]][:, 1:]
        return q
    k = np.abs(y[:, 0]) < near
    old, y[k] = y[k].copy(), onto(y[k])
    far = np.linalg.norm(y[k] - old, axis=1) > 2 * near
    y[np.flatnonzero(k)[far]] = old[far]
    side = np.sign(y[:, 0]) * (np.abs(y[:, 0]) > 1e-9)
    E = np.unique(np.sort(T[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1), axis=0)
    E = E[side[E[:, 0]] * side[E[:, 1]] < 0]
    if not len(E):
        return y, T
    w = y[E[:, 0], 0] / (y[E[:, 0], 0] - y[E[:, 1], 0])
    cut = onto(y[E[:, 0]] + (y[E[:, 1]] - y[E[:, 0]]) * w[:, None])
    at = {tuple(e): len(y) + i for i, e in enumerate(E.tolist())}
    out = []
    for t in T.tolist():
        ring = []
        for i in range(3):
            p, q = t[i], t[(i + 1) % 3]
            ring.append(p)
            m = at.get((min(p, q), max(p, q)))
            if m is not None:
                ring.append(m)
        if len(ring) == 4:  # one corner is on the seam already
            i = next(i for i, p in enumerate(ring) if p >= len(y))
            ring = ring[i:] + ring[:i]
            out += [ring[:3], [ring[0], ring[2], ring[3]]]
        elif len(ring) == 5:
            i = next(i for i in range(5) if ring[i] >= len(y) and ring[(i + 2) % 5] >= len(y))
            r = ring[i:] + ring[:i]  # r[0], r[1], r[2] = the corner that stands alone, between both cuts
            out += [r[:3], [r[0], r[2], r[3]], [r[0], r[3], r[4]]]
        else:
            out.append(ring)
    return np.concatenate([y, cut]), np.array(out)


class Piece:
    """One garment. x, F: game mesh. hi: dict with the detailed surface (x, F, N and any values per point)."""

    def __init__(self, name, x, F, hi, panels, paint, scale=1.0, glue=(), W=None, bone=None, N=None, grain=None):
        self.name, self.x, self.F, self.hi, self.paint, self.scale, self.W, self.bone = name, np.asarray(x, float), tris(F), hi, paint, scale, W, bone
        self.panel = np.asarray(panels)  # number per triangle
        self.grain = grain  # the way its threads run, if that is not up
        self.own = {}  # values per corner of the game mesh, for what has to run exactly along its triangles
        self.N = N  # normals of the points, where it has to meet another mesh without a visible seam
        self.glue = {frozenset(q) for q in glue}  # neighbouring panels that stay joined on the sheet
        assert len(self.panel) == len(self.F), name


def hi(x, F, **more):
    return dict(x=np.asarray(x, float), F=np.asarray(F), N=c.normals(np.asarray(x, float), np.asarray(F)), **more)


def again(o, L):
    """Now and then METHOD fails on a panel and leaves it without any room on the sheet. Those are flattened once more, in the simpler way."""
    bpy.ops.object.mode_set(mode="OBJECT")
    me = o.data
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].uv.foreach_get("vector", uv)
    uv = uv.reshape(-1, 3, 2)
    (ax, ay), (bx, by) = (uv[:, 1] - uv[:, 0]).T, (uv[:, 2] - uv[:, 0]).T
    bad = np.bincount(L, np.abs(ax * by - ay * bx)) < 1e-9
    me.polygons.foreach_set("select", bad[L])
    me.update()
    bpy.ops.object.mode_set(mode="EDIT")
    if bad[np.unique(L)].any():
        bpy.ops.uv.unwrap(method="CONFORMAL", margin=0.0)
    bpy.ops.mesh.select_all(action="SELECT")


def lay_flat(me, X, F, L):
    """Now and then Blender cannot unfold a panel and leaves it without a place on the picture, so it would stay black. Such a panel is seen from the front instead."""
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].uv.foreach_get("vector", uv)
    uv = uv.reshape(-1, 3, 2).astype(float)
    e, g = uv[:, 1:] - uv[:, :1], X[F[:, 1:]] - X[F[:, :1]]
    flat, n = np.abs(e[:, 0, 0] * e[:, 1, 1] - e[:, 0, 1] * e[:, 1, 0]), np.cross(g[:, 0], g[:, 1])
    size = np.linalg.norm(n, axis=1)
    lost = [i for i in np.unique(L) if flat[L == i].sum() < 1e-3 * size[L == i].sum() * flat.sum() / size.sum()]
    for i in lost:
        m = L == i
        z = n[m].sum(0) / np.linalg.norm(n[m].sum(0))
        x = np.cross((0, 0, 1.0) if abs(z[2]) < 0.9 else (0, 1.0, 0), z)
        x /= np.linalg.norm(x)
        uv[m] = X[F[m]] @ np.stack([x, np.cross(z, x)], 1) * np.sqrt(flat.sum() / size.sum())
    if lost:
        print(f"{me.name}: {len(lost)} panels laid flat by hand", [tuple(np.round(X[F[L == i]].mean((0, 1)), 3)) for i in lost])
        me.uv_layers[0].uv.foreach_set("vector", uv.astype(np.float32).ravel())


def finer(h, size=0.0015):
    """The same detailed surface with points this close together everywhere, so that lines and edges on large triangles are drawn straight.
    Everything known per point is spread over the triangles between them."""
    x, F = h["x"], tris(h["F"])
    area = 0.5 * np.linalg.norm(np.cross(x[F[:, 1]] - x[F[:, 0]], x[F[:, 2]] - x[F[:, 0]]), axis=1)
    f = np.repeat(np.arange(len(F)), np.ceil(area / size ** 2).astype(int) + 3)
    n = np.arange(len(f)) + 1
    a, b = np.mod(n * 0.7548776662, 1), np.mod(n * 0.5698402910, 1)  # evenly spread, and the same every time
    over = a + b > 1
    a, b = np.where(over, 1 - a, a), np.where(over, 1 - b, b)
    w = np.stack([1 - a - b, a, b], 1)
    out = {k: np.einsum("pk,pk...->p...", w, np.asarray(v, float)[F[f]]) if isinstance(v, np.ndarray) and k != "F" and len(v) == len(x) else v for k, v in h.items() if k != "tree"}
    out["N"] /= np.maximum(np.linalg.norm(out["N"], axis=1, keepdims=True), 1e-12)
    return dict(out, F=np.arange(len(f) // 3 * 3).reshape(-1, 3))


def crisp(x, F, flat=40):
    """Directions per corner for a hard thing with few triangles: flat faces stay flat, rounded ones round, and edges sharp."""
    F = tris(F)
    a = np.cross(x[F[:, 1]] - x[F[:, 0]], x[F[:, 2]] - x[F[:, 0]])
    n = a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
    _, same = np.unique(np.round(x * 1e6).astype(np.int64), axis=0, return_inverse=True)
    same = same.ravel()[F]
    at = [[] for _ in range(same.max() + 1)]
    for f, q in enumerate(same):
        for v in q:
            at[v].append(f)
    N = np.zeros((len(F), 3, 3))
    for f, q in enumerate(same):
        for k, v in enumerate(q):
            near = np.array(at[v])
            near = near[n[near] @ n[f] > np.cos(np.radians(flat))]
            N[f, k] = a[near].sum(0) if len(near) else a[f]
    return N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)


def rims(x, F, flat=40):
    """Points along the sharp edges of a hard thing, where hands and holsters rub it bright."""
    F = tris(F)
    n = np.cross(x[F[:, 1]] - x[F[:, 0]], x[F[:, 2]] - x[F[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    _, one, same = np.unique(np.round(x * 1e6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    e = np.sort(np.stack([G := same.ravel()[F], np.roll(G, -1, 1)], 2).reshape(-1, 2), 1)
    order = np.lexsort(e.T)
    e, f = e[order], np.repeat(np.arange(len(F)), 3)[order]
    k = np.nonzero((e[1:] == e[:-1]).all(1) & ((n[f[1:]] * n[f[:-1]]).sum(1) < np.cos(np.radians(flat))))[0]
    a, b = x[one[e[k, 0]]], x[one[e[k, 1]]]
    return (a[:, None] + (b - a)[:, None] * np.linspace(0, 1, 60)[None, :, None]).reshape(-1, 3)


def on_corners(p, k):
    """One value of the detailed surface, taken at the corners of the game mesh. A line drawn from it cannot fray where cloth folds over itself."""
    t = Texels(p.x, p, None, None, c.normals(p.x, p.F))
    return t.get(k)[p.F]


def unwrap(pieces, name, margin=0.004, res=2048):
    """Join the pieces, cut along the panel borders, flatten and pack. Returns the object and, per corner, its piece."""
    X, F, L, S = [], [], [], []
    m = p0 = 0
    for k, p in enumerate(pieces):
        X.append(p.x), F.append(p.F + m), L.append(p.panel + p0), S.append(np.full(len(p.F), k))
        m += len(p.x)
        p0 += int(p.panel.max()) + 1
    X, F, L, S = np.concatenate(X), np.concatenate(F), np.concatenate(L), np.concatenate(S)
    o = object_(name, X, F)
    me = o.data
    E = {}
    ek = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1)
    lab = np.repeat(L, 3)
    code = ek[:, 0].astype(np.int64) * len(X) + ek[:, 1]
    order = np.argsort(code)
    code, lab = code[order], lab[order]
    same = code[1:] == code[:-1]
    glue = set()
    p0 = 0
    for p in pieces:
        glue |= {(min(q) + p0) * 100000 + max(q) + p0 for q in p.glue}
        p0 += int(p.panel.max()) + 1
    lo, hi_ = np.minimum(lab[1:], lab[:-1]), np.maximum(lab[1:], lab[:-1])
    cut = same & (lo != hi_) & ~np.isin(lo.astype(np.int64) * 100000 + hi_, list(glue) or [-1])
    seam = set(code[1:][cut].tolist())
    ev = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = np.sort(ev.reshape(-1, 2), 1)
    ec = ev[:, 0].astype(np.int64) * len(X) + ev[:, 1]
    me.edges.foreach_set("use_seam", np.array([q in seam for q in ec.tolist()]))
    me.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = o
    for q in bpy.context.view_layer.objects:
        q.select_set(q is o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method=METHOD, margin=0.0, iterations=STEPS)
    again(o, L)
    bpy.ops.object.mode_set(mode="OBJECT")
    lay_flat(me, X, F, L)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    sc = np.array([p.scale for p in pieces])
    if np.ptp(sc) > 0:
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].uv.foreach_get("vector", uv)
        uv = uv.reshape(-1, 2) * np.repeat(sc[S], 3)[:, None]
        me.uv_layers[0].uv.foreach_set("vector", uv.astype(np.float32).ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=margin, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    me.shade_smooth()
    # Large triangles count more: a sliver folded under the rest must not turn the surface away.
    n = c.normals(X, F)
    m = 0
    for p in pieces:
        if p.N is not None:
            n[m:m + len(p.x)] = p.N
        m += len(p.x)
    me.normals_split_custom_set_from_vertices(n.tolist())
    return o, S, L


def tidy(lab, F, rounds=6, least=40):
    """Clean panel borders: small stray patches join their neighbours."""
    F, lab = np.asarray(F), np.asarray(lab).copy()
    k = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1)
    code = k[:, 0].astype(np.int64) * (F.max() + 1) + k[:, 1]
    o = np.argsort(code)
    same = code[o][1:] == code[o][:-1]
    t = np.repeat(np.arange(len(F)), 3)[o]
    a, b = t[1:][same], t[:-1][same]
    n = int(lab.max()) + 1
    for _ in range(rounds):
        v = np.zeros((len(F), n))
        v[np.arange(len(F)), lab] += 1.01
        np.add.at(v, (a, lab[b]), 1)
        np.add.at(v, (b, lab[a]), 1)
        lab = v.argmax(1)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    for _ in range(3):
        m = lab[a] == lab[b]
        cn, comp = connected_components(coo_matrix((np.ones(m.sum()), (a[m], b[m])), (len(F), len(F))), False)
        size = np.bincount(comp)
        small = size[comp] < least
        if not small.any():
            break
        for q in np.unique(comp[small]):
            me = comp == q
            nb = np.concatenate([lab[b[me[a] & ~me[b]]], lab[a[me[b] & ~me[a]]]])
            if len(nb):
                lab[me] = np.bincount(nb).argmax()
    return lab


def corner_uv(o):
    uv = np.empty(len(o.data.loops) * 2, np.float32)
    o.data.uv_layers[0].uv.foreach_get("vector", uv)
    return uv.reshape(-1, 2)


class Texels:
    """What a painter gets: the texels of one piece, with the detailed surface looked up under each of them."""

    def __init__(self, P, piece, edge, panel, facing=None):
        self.P, self.piece, self.panel = P, piece, panel
        h = piece.hi
        if h.get("by_facing"):  # tight folds: a point that faces another way counts as this much farther off, so none is taken from the next fold
            t, P = cKDTree(np.hstack([h["x"], h["by_facing"] * h["N"]])), np.hstack([P, h["by_facing"] * facing])
        else:
            t = h.setdefault("tree", cKDTree(h["x"]))
        d, i = t.query(P, k=8, workers=4)
        w = np.exp(-(d / np.maximum(0.62 * d[:, 4:5], 1e-5)) ** 2) + 1e-9  # smooth between the points, no blocks
        self.i, self.w = i, (w / w.sum(1, keepdims=True)).astype(np.float32)
        self.N = self.get("N")
        self.N /= np.maximum(np.linalg.norm(self.N, axis=1, keepdims=True), 1e-6)
        self.Q = self.get("rest") if "rest" in h else self.get("x")
        self.edge = edge  # distance to the nearest panel seam or hem

    own = {}

    def get(self, k):
        if k in self.own:
            return self.own[k]
        v = np.asarray(self.piece.hi[k], np.float32)
        return np.einsum("nk,nk...->n...", self.w, v[self.i])


def seams(piece):
    """Points along panel borders and hems of a piece, finely spaced."""
    F = piece.F
    k = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2)
    lab = np.repeat(piece.panel, 3)
    s = np.sort(k, 1)
    code = s[:, 0].astype(np.int64) * len(piece.x) + s[:, 1]
    order = np.argsort(code)
    c_, l_, e_ = code[order], lab[order], s[order]
    first = np.r_[True, c_[1:] != c_[:-1]]
    idx = np.nonzero(first)[0]
    cnt = np.diff(np.r_[idx, len(c_)])
    two = np.minimum(idx + 1, len(c_) - 1)
    hem = cnt == 1
    la, lb = np.minimum(l_[idx], l_[two]), np.maximum(l_[idx], l_[two])
    seam = (cnt >= 2) & (la != lb) & ~np.array([frozenset((a, b)) in piece.glue for a, b in zip(la.tolist(), lb.tolist())], bool)
    out = []
    for m, n in ((hem, 40), (seam, 8)):  # a hem needs its points close together, or stitches beside it come out scalloped
        e = e_[idx[m]]
        t = np.linspace(0, 1, n + 1)[:-1]
        a, b = piece.x[e[:, 0]], piece.x[e[:, 1]]
        out.append((a[:, None] + (b - a)[:, None] * t[None, :, None]).reshape(-1, 3) if len(e) else np.zeros((0, 3)))
    return out  # hems, seams


def straight(q, r=0.020, rounds=3):
    """Panel borders zigzag along the triangles; the sewn line itself runs smooth."""
    if len(q) < 50:
        return q
    q = q[::2]
    for _ in range(rounds):
        t = cKDTree(q)
        d, i = t.query(q, k=min(160, len(q)), distance_upper_bound=r, workers=4)
        w = np.where(np.isfinite(d), np.exp(-(d / (r * 0.6)) ** 2), 0)
        e = np.concatenate([q, [[0, 0, 0]]])
        q = np.einsum("nk,nkj->nj", w, e[np.minimum(i, len(q))]) / w.sum(1, keepdims=True)
    return q


def paint(o, S, L, pieces, res):
    """All maps of one sheet."""
    me = o.data
    uv = corner_uv(o)
    n = len(S)
    X = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", X)
    F = np.empty(n * 3, np.int32)
    me.loops.foreach_get("vertex_index", F)
    vals = np.concatenate([X.reshape(-1, 3)[F], np.repeat(S, 3)[:, None], np.repeat(L, 3)[:, None]], 1).astype(np.float32)
    img, mask = tex.raster(uv, np.arange(n * 3).reshape(-1, 3), vals, res)
    P, sid, lid = img[..., :3], np.rint(img[..., 3]).astype(int), np.rint(img[..., 4]).astype(int)
    N = np.zeros_like(P)
    face = tex.raster(uv, np.arange(n * 3).reshape(-1, 3), c.normals(X.reshape(-1, 3), F.reshape(-1, 3))[F].astype(np.float32), res)[0] if any(p.hi.get("by_facing") for p in pieces) else None
    color, rough, metal, height = np.zeros_like(P), np.full((res, res), 0.8, np.float32), np.zeros((res, res), np.float32), np.zeros((res, res), np.float32)
    number, strong = np.zeros((res, res), np.float32), np.zeros((res, res), np.float32)  # which fabric, and how strong
    p0 = 0
    for k, p in enumerate(pieces):
        m = mask & (sid == k)
        if m.any():
            hem, seam = seams(p)
            seam = straight(seam)
            d = [cKDTree(q).query(P[m], workers=4)[0].astype(np.float32) if len(q) else np.full(m.sum(), 9, np.float32) for q in (hem, seam)]
            t = Texels(P[m], p, None, lid[m] - p0, None if face is None else face[m])
            t.own = {}
            for name, v in p.own.items():
                e = np.zeros((n, 3, *v.shape[2:]), np.float32)
                e[np.asarray(S) == k] = v
                t.own[name] = tex.raster(uv, np.arange(n * 3).reshape(-1, 3)[np.asarray(S) == k], e.reshape(n * 3, -1), res)[0][m].reshape(-1, *v.shape[2:])
            if "N" in t.own:
                t.N = t.own["N"] / np.maximum(np.linalg.norm(t.own["N"], axis=1, keepdims=True), 1e-6)
            t.at, t.res = m, res  # where these texels are on the sheet, for painters that draw lines on it
            t.hem, t.seam, t.edge = d[0], d[1], np.minimum(*d)
            r = p.paint(t)
            N[m], color[m], rough[m], metal[m], height[m] = t.N, r["color"], r["rough"], r.get("metal", 0), r.get("height", 0)
            number[m], strong[m] = fabric.layers(r.get("cloth"), int(m.sum()))
        p0 += int(p.panel.max()) + 1
    import head as game
    import skinpaint
    Nl, Tl, sg, m2 = game.frame_maps(o, res)
    # where the detailed cloth folds under itself, the nearest detail can face away: trust the game mesh there
    side = (N * Nl).sum(-1)[..., None]
    k = np.clip((side - 0.25) / 0.35, 0, 1)
    N = N * k + Nl * (1 - k)
    nn = N - np.clip(tex.gradient(P, height, mask), -1.5, 1.5)
    nn /= np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-6)
    t = skinpaint.tangents(Nl, Tl, sg, nn)
    t /= np.maximum(np.linalg.norm(t, axis=-1, keepdims=True), 1e-6)
    t[..., 2] = np.maximum(t[..., 2], 0.08)
    t[~m2] = (0, 0, 1)
    k = m2 & mask
    f = lambda a: tex.pad(a, k, 6)
    return dict(color=f(np.clip(color, 0.012, 0.92)), normal=f(t * 0.5 + 0.5), rough=f(np.clip(rough, 0.12, 0.98)), metal=f(metal), mask=k, P=P, **woven(X.reshape(-1, 3), F.reshape(-1, 3), uv, S, pieces, number, strong, res))


def woven(X, F, uv, S, pieces, number, strong, res):
    """The picture that says which fabric is where, see art/fabrics/sheet.py. Half as large as the others is enough."""
    if not number.any():
        return {}
    turn, wide = fabric.grains(X, F, uv.reshape(-1, 3, 2), np.asarray(S), [p.grain for p in pieces])
    img, hit = tex.raster(uv, np.arange(len(uv)).reshape(-1, 3), np.repeat(np.stack([turn, wide], 1), 3, 0).astype(np.float32), res)
    a = fabric.picture(number, strong, img[..., 0], img[..., 1]).astype(np.float32)
    far = distance_transform_edt(~hit, return_distances=False, return_indices=True)  # spots between the islands take after the nearest
    return dict(fabric=a[far[0], far[1]][::2, ::2].astype(np.uint8))


def sheets(**groups):
    """Flatten and paint: name=(pieces, sheet size) -> name: (object, pieces, pictures)."""
    out = {}
    for name, (ps, res, *margin) in groups.items():  # margin = the room between two parts on the sheet, as a share of it
        o, S, L = unwrap(ps, name, *margin)
        uv = corner_uv(o).reshape(-1, 3, 2)
        e, f = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        area = 0.5 * np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]).sum()
        print(f"{name}: {sum(len(p.F) for p in ps)} triangles, {area:.0%} of the sheet used", flush=True)
        for p in ps:
            if len(p.F) > 300:
                print("   ", p.name, len(p.F))
        out[name] = (o, ps, paint(o, S, L, ps, res))
    return out
