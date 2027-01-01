"""Shoes on a finished Hunter: a welt closes the gap between the sole and the leather, and long trousers fall over the shoe instead of through it.
joints.py runs this first, because it adds a few triangles and moves points."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra

import gltf

UP = np.array([0, 1.0, 0])


def pieces(v, F):
    """Which points are one place, and what hangs together."""
    _, spot = np.unique(np.round(v * 2000).astype(int), axis=0, return_inverse=True)
    spot = spot.ravel()
    e = spot[np.concatenate([F[:, :2], F[:, 1:]])]
    return spot, connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (spot.max() + 1,) * 2), directed=False)[1][spot]


def tree(v, F):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons(v.tolist(), F.tolist())


def rims(spot, F):
    """Edges with a face on one side only, in the order of that face."""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    at = spot[e]
    both = {tuple(q) for q in at.tolist()}
    return e[[(b, a) not in both for a, b in at.tolist()]]


def welted(v, F, spot, piece, legs):
    """The strip on top of each sole, from its edge to the leather: which old point each new one copies, where the new ones are, and the new faces."""
    copy, places, faces = [], [], []
    for q in np.unique(piece):
        of = piece == q
        low, high = v[of].min(0), v[of].max(0)
        if high[1] > 0.06 or high[2] - low[2] < 0.2:
            continue  # A sole is flat and as long as the foot.
        leather = tree(v, F[(piece[F[:, 0]] != q) & ~np.isin(piece[F[:, 0]], legs)])
        e = rims(spot, F[of[F[:, 0]]])
        e = e[(v[e][:, :, 1] > low[1] + 0.6 * (high[1] - low[1])).all(1)]
        ring = {}
        for i in np.unique(e):
            middle = np.array([0.5 * (low[0] + high[0]), v[i, 1], np.clip(v[i, 2], low[2] + 0.04, high[2] - 0.05)])
            way = (middle - v[i]) / np.linalg.norm(middle - v[i])
            hit = leather.ray_cast((v[i] + UP * 0.003).tolist(), way.tolist(), 0.04)[3]
            ring[i] = len(copy)
            copy += [i, i]
            places += [v[i], v[i] + way * ((hit or 0.006) + 0.003) + UP * 0.002]
        faces += [f for a, b in e.tolist() for f in ((ring[b], ring[a], ring[a] + 1), (ring[b], ring[a] + 1, ring[b] + 1))]
    return copy, np.array(places), np.array(faces)


def over(v, F, spot, piece, legs):
    """Trousers that reach the shoe end on it, higher in front than at the heel, and lie on the leather. Laces end under them.
    Returns the points, whose place each one took, and which faces are gone."""
    v, took, gone = v.copy(), np.arange(len(v)), np.zeros(len(F), bool)
    shoe = [q for q in np.unique(piece[v[:, 1] < 0.1]) if q not in legs and v[piece == q, 1].max() < 0.4]
    if not shoe or not len(legs):
        return v, took, gone
    hem = lambda p: 0.045 + 0.35 * (p[..., 2] + 0.07)
    cloth = np.isin(piece, legs)
    e = np.concatenate([F[:, :2], F[:, 1:], F[:, [2, 0]]])
    e = e[cloth[e].all(1)]
    long = np.maximum(np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1), 1e-6)
    much = v[:, 1] < hem(v)
    keep = np.unique(spot[cloth & ~much])
    # What hangs lower goes to the nearest point of the hem.
    _, _, to = dijkstra(coo_matrix((long, (spot[e[:, 0]], spot[e[:, 1]])), (spot.max() + 1,) * 2).tocsr(), directed=False, indices=keep, min_only=True, return_predecessors=True)
    first = np.full(spot.max() + 1, -1)
    first[spot[::-1]] = np.arange(len(v))[::-1]
    low = np.nonzero(cloth & much & (to[spot] >= 0))[0]
    took[low] = first[to[spot[low]]]
    edge = np.unique(spot[took[low]])
    for i in first[edge]:
        v[spot == spot[i], 1] = hem(v[i])
    near = tree(v, F[np.isin(piece[F[:, 0]], shoe)])
    for i in np.nonzero(cloth & ~much & (v[:, 1] < 0.20))[0]:
        for _ in range(2):
            at, n, _, d = near.find_nearest(v[i].tolist(), 0.04)
            if at is None:
                break
            at, n = np.array(at), np.array(n)
            deep = (v[i] - at) @ n
            if deep < 0.006 and abs(deep) > 0.7 * d:
                v[i] = at + n * (0.006 + (max(deep, -0.02) - 0.006) * 4 / 26)
    v[low] = v[took[low]]
    for q in np.unique(piece[(v[:, 1] < 0.25) & ~cloth & ~np.isin(piece, shoe)]):
        of = piece[F[:, 0]] == q
        if v[piece == q, 1].max() < 0.3 and near.find_nearest(v[piece == q].mean(0).tolist(), 0.03)[0] is not None:
            gone |= of & (v[F, 1] > hem(v[F]) + 0.004).all(1)
    return v, took, gone


def finish(g, blob, put):
    """Change the parts of a model that hold shoes. put(numbers, kind, target) stores numbers and gives back their place."""
    for p in [p for m in g["meshes"] for p in m["primitives"] if not p.get("targets")]:
        a = p["attributes"]
        F = gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3)
        D = {k: gltf.numbers(g, blob, q).copy() for k, q in a.items()}
        v = D["POSITION"].astype(float)
        spot, piece = pieces(v, F)
        legs = [q for q in np.unique(piece[v[:, 1] < 0.12]) if np.ptp(v[piece == q, 1]) > 0.6]  # tall boots are no trousers
        copy, places, faces = welted(v, F, spot, piece, legs)
        if not copy:
            continue
        v, took, gone = over(v, F, spot, piece, legs)
        for k in ("JOINTS_0", "WEIGHTS_0"):
            D[k] = D[k][took]
        normal = np.tile(UP, (len(copy), 1))
        for k, q in D.items():
            q = np.concatenate([v, places]) if k == "POSITION" else np.concatenate([q, normal if k == "NORMAL" else q[copy]])
            a[k] = put(q.astype(D[k].dtype), f"VEC{q.shape[1]}", 34962)
        n = len(v) + len(places)
        p["indices"] = put(np.concatenate([F[~gone], faces + len(v)]).astype(np.uint32 if n > 65535 else np.uint16).ravel(), "SCALAR", 34963)
        g["accessors"][a["POSITION"]].update(min=np.minimum(v.min(0), places.min(0)).tolist(), max=np.maximum(v.max(0), places.max(0)).tolist())
        print(f"welt of {len(faces)} triangles, trousers over the shoe: {len(legs)}, laces under them: {gone.sum()}")
