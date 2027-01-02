"""Joints that keep their shape: helper bones between the main ones, and new weights for skin and clothes round every joint.

python joints.py <model.glb> [<out.glb>]

With only two bones at a joint, a bent knee or elbow turns into a hose, a raised shoulder caves in and a turned hand wrings the forearm.
A helper stands half way between the two bones of a joint, and two more spread the turn of the hand along the forearm. They have no will
of their own: turns() derives them from the other bones, and so does game/play/hunter_motion.cpp."""
import os
import sys

import bpy  # noqa: F401  Before mathutils.
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "moves"))
import balance
import shoes
import gltf
from where import hunter

# Name: (bone it hangs from, bone whose place and rest it shares, how much it takes of that bone's turn).
HALF = {"shoulder": ("clavicle", "upperarm", 0.5), "elbow": ("upperarm", "lowerarm", 0.5), "wrist": ("lowerarm", "hand", 0.5),
        "hip": ("pelvis", "thigh", 0.5), "knee": ("thigh", "calf", 0.5)}
# Name: (how far down the forearm, how much of the hand's turn about the forearm).
TWIST = {"forearm_01": (0.45, 0.5), "forearm_02": (0.88, 1.0)}
SIDES = ("l", "r")
MOST = 40000  # Triangles of a Hunter.
_k = np.arange(40) + 0.5
SPHERE = np.stack([np.sqrt(1 - (1 - _k / 20) ** 2) * np.cos(2.4 * _k), 1 - _k / 20, np.sqrt(1 - (1 - _k / 20) ** 2) * np.sin(2.4 * _k)], 1)  # Ways in every direction.
NAMES = [f"{n}_{s}" for s in SIDES for n in (*HALF, *TWIST)]


def unit(v):
    return v / np.linalg.norm(v)


def spin(R):
    """A turn as an axis times its angle."""
    c = np.clip((np.trace(R) - 1) / 2, -1, 1)
    a = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    n = np.linalg.norm(a)
    return a * 0 if n < 1e-9 else a / n * np.arccos(c)


def turn(v):
    a = np.linalg.norm(v)
    if a < 1e-9:
        return np.eye(3)
    x, y, z = v / a
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def twist(R, axis):
    """How far a turn goes round an axis, whatever else it does."""
    w = np.sqrt(max(1 + np.trace(R), 1e-9)) / 2
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (4 * w)
    return (2 * np.arctan2(v @ axis, w) + np.pi) % (2 * np.pi) - np.pi


def turns(D, P0):
    """The turns of the helpers, from those of the other bones. D: turns from the rest, seen from the model. P0: where the bones rest."""
    out = {}
    for s in SIDES:
        low, hand = D["lowerarm_" + s], D["hand_" + s]
        axis = unit(P0["hand_" + s] - P0["lowerarm_" + s])
        a = twist(low.T @ hand, axis)
        for n, (_, much) in TWIST.items():
            out[f"{n}_{s}"] = low @ turn(axis * a * much)
        for n, (up, child, much) in HALF.items():
            U = out["forearm_02_" + s] if n == "wrist" else D[up if up == "pelvis" else f"{up}_{s}"]
            out[f"{n}_{s}"] = U @ turn(spin(U.T @ D[f"{child}_{s}"]) * much)
    return out


def ramp(x, middle, width):
    """0 before a joint, 1 behind it."""
    t = np.clip((x - middle) / width + 0.5, 0, 1)
    return t * t * (3 - 2 * t)


def hinge(v, at, before, after, bends_to, near=0.05, corner=0.011, wide=0.026):
    """How much of each point stays with the bone before a hinge and how much goes with the one behind it. The helper gets the rest.
    bends_to: the side the limb closes to. There the cloth folds softly, and on the other side the joint shows two corners, `corner` metres
    before and behind the hinge and `wide` metres long: the tip of an elbow, or the top and the bottom of a kneecap."""
    axis = unit(unit(at - before) + unit(after - at))
    inner = unit(bends_to - axis * (bends_to @ axis))
    t, side = (v - at) @ axis, np.clip((v - at) @ inner / near, -1, 1) * 0.5 + 0.5
    middle, width = corner + (0.023 - corner) * side, wide + (0.066 - wide) * side
    return 1 - ramp(t, -middle, width), ramp(t, middle, width)


def hanging(v, n, W, faces, names, P0, band=0.0, fall=0.0, tied=False, hung=(), follow=None):
    """Skirts and aprons: pieces that reach down to a knee but do not go round the shin. For each point, whether that is so on the left and on
    the right. And W again, where such a piece goes with the trousers it lies on, without steps from one point to the next. And how far each
    point should come away from what is under it, because cloth on cloth shows through when both move; that begins `band` metres above the hips. fall: how much of what is
    below a knee goes with the shin, or a long skirt stands straight out from the thigh when its wearer sits.
    tied: the hem and what hangs on such a skirt by a shared point, like the ends of a sash, are lifted together with it. hung: x, y, z and
    radius of hard things that hang in front of it and keep their shape. follow takes their points, the three points of the skirt they go
    with and how much of each."""
    _, spot = np.unique(np.round(v * 2000).astype(int), axis=0, return_inverse=True)  # Seams of the texture do not part a piece.
    spot, many = spot.ravel(), spot.max() + 1
    e = np.concatenate([faces[:, :2], faces[:, 1:]])
    _, piece = connected_components(coo_matrix((np.ones(len(e)), (spot[e[:, 0]], spot[e[:, 1]])), (many, many)))
    piece, out, lift = piece[spot], np.zeros((len(v), 2), bool), np.zeros_like(v)
    for k, s in enumerate(SIDES):
        thigh, calf = (W[:, names.index(f"{b}_{s}")] for b in ("thigh", "calf"))
        low = (v[:, 1] < P0["calf_" + s][1] + 0.06) & (thigh + calf > 0.3)
        there = np.bincount(piece[low], minlength=many)
        share = np.bincount(piece[low], (calf / np.maximum(thigh + calf, 1e-9))[low], minlength=many) / np.maximum(there, 1)
        out[:, k] = ((there > 0) & (share < 0.35))[piece]
    loose = out.any(1)
    if loose.any():
        W, legs = W.copy(), [names.index(f"{b}_{s}") for b in ("thigh", "calf") for s in SIDES]
        # Each point takes after those around it, of its own piece or another, so an apron stays on its skirt.
        p, back = np.unique(np.round(v[loose], 4), axis=0, return_inverse=True)
        S = np.zeros((len(p), W.shape[1]))
        S[back.ravel()] = W[loose]
        _, near_by = cKDTree(p).query(p, 14)
        for _ in range(4):
            S = S[near_by].mean(1)
        W[loose] = S[back.ravel()]
        under = ~loose & (W[:, legs].sum(1) > 0.6)
        if under.any():
            far, near = cKDTree(v[under]).query(v[loose], 6)
            U = np.sum(W[under][near] / (far[:, :, None] + 0.002) ** 2, 1)
            U /= U.sum(1, keepdims=True)
            U[:, legs[:2]] += U[:, legs[2:]]
            U[:, legs[2:]] = 0
            k = ramp(far[:, :1], 0.12, 0.05)
            W[loose] = W[loose] * k + U * (1 - k)
            S[back.ravel()] = W[loose]
            for _ in range(2):
                S = S[near_by[:, :9]].mean(1)
            W[loose] = S[back.ravel()]
        for k, s in enumerate(SIDES):
            low = fall * ramp(P0["calf_" + s][1] - v[loose, 1], 0.03, 0.12) * W[loose, legs[k]]
            W[loose, legs[k]] -= low
            W[loose, legs[k + 2]] += low
        for k in np.unique(piece[loose]):
            on, others = piece == k, (piece != k) & (W[:, legs].sum(1) > 0.2)
            far, near = cKDTree(v[others]).query(v[on])
            close = far < 0.03
            if close.any() and np.mean(np.sum((v[on] - v[others][near]) * n[on], 1)[close] > 0) > 0.6:
                lift[on] = 0.006 * ramp(P0["thigh_l"][1] - v[on, 1], -band, 0.12)[:, None] * n[on]
        if tied:  # The hem looks another way than the cloth it ends, so each would be lifted its own way and a gap open between them.
            L = np.zeros((len(p), 3))
            np.add.at(L, back.ravel(), lift[loose])
            L /= np.bincount(back.ravel())[:, None]
            for _ in range(2):
                L = L[near_by[:, :9]].mean(1)
            lift[loose] = L[back.ravel()]
        # Pockets and what is in them go with the cloth they are on.
        far, near = cKDTree(v[loose]).query(v)
        for k in np.unique(piece[~loose & (far < 0.012)]):
            on = piece == k
            if np.quantile(far[on], 0.9) < 0.03:
                W[on], lift[on] = W[loose][near[on]], lift[loose][near[on]]
        if hung:
            from mathutils.bvhtree import BVHTree
            main = np.bincount(piece[loose]).argmax()
            cloth = faces[piece[faces[:, 0]] == main]
            skirt = BVHTree.FromPolygons(v.tolist(), cloth.tolist())
            for *at, r in hung:
                hit, _, f, _ = skirt.find_nearest(at)
                share = np.maximum(np.linalg.lstsq(v[cloth[f]].T, np.array(hit), rcond=None)[0], 0)
                share /= share.sum()
                out_there = np.zeros(many)
                np.maximum.at(out_there, piece, np.linalg.norm(v - at, axis=1))
                on = np.nonzero((out_there < r)[piece])[0]  # whole pieces only, not the belt beside it
                print(len(on), "points hang in front of the skirt")
                lift[on] = share @ lift[cloth[f]]
                follow.append((on, cloth[f], share))
    return out, W, lift


def neighbours(v, faces):
    """Which place each point is at (seams of the texture do not part it), how many places there are, the pairs that share an edge, and a
    matrix that gives each place the mean of those beside it."""
    _, spot = np.unique(np.round(v * 2000).astype(int), axis=0, return_inverse=True)
    spot, many = spot.ravel(), spot.max() + 1
    e = spot[np.concatenate([faces[:, :2], faces[:, 1:], faces[:, ::2]])]
    e = np.unique(np.concatenate([e, e[:, ::-1]]), axis=0)
    beside = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (many, many)).tocsr()
    return spot, many, e, diags(1 / np.maximum(np.asarray(beside.sum(1)).ravel(), 1)) @ beside


def underarm(v, faces, W, names, P0, times):
    """A wide sleeve hangs beside the chest and would part from it in one step, which tears when the arm goes up. Spreads that step over the
    cloth under the arm, `times` points far in each direction."""
    spot, many, e, beside = neighbours(v, faces)
    S, p = np.zeros((many, W.shape[1])), np.zeros((many, 3))
    S[spot], p[spot] = W, v
    free = np.zeros(many)
    chest = S[:, [i for i, n in enumerate(names) if n.startswith(("pelvis", "spine", "neck", "clavicle"))]].sum(1)
    torn = np.unique(e[np.abs(chest[e[:, 0]] - chest[e[:, 1]]) > 0.4])
    every = torn[np.abs(p[torn, 1] - 0.5 * (P0["upperarm_l"][1] + P0["lowerarm_l"][1])) < 0.2]
    for s in SIDES:
        torn = every[(p[every, 0] * P0["upperarm_" + s][0] > 0) & (p[every, 1] < P0["upperarm_" + s][1] - 0.03)]
        if len(torn):
            # Only between arm and chest: the outer side of the sleeve stays with the arm in it.
            a, b = P0["upperarm_" + s], P0["lowerarm_" + s]
            t = np.clip((p - a) @ (b - a) / np.sum((b - a) ** 2), 0, 1)[:, None]
            out = np.sign(a[0]) * np.array([a[1] - b[1], b[0] - a[0], 0])
            inner = 1 - ramp((p - a - t * (b - a)) @ unit(out), -0.005, 0.05)
            free = np.maximum(free, inner * ramp(-cKDTree(p[torn]).query(p)[0], -0.09, 0.05) * ramp(a[1] - p[:, 1], 0.03, 0.03))
    for _ in range(times):
        S += free[:, None] * 0.7 * (beside @ S - S)
    return S[spot]


def gusset(v, faces, W, P0, times):
    """Where the legs of loose trousers meet low down, one step from the left leg to the right one folds the cloth over when the feet part.
    Spreads it `times` points far in each direction."""
    spot, many, _, beside = neighbours(v, faces)
    S, p = np.zeros((many, W.shape[1])), np.zeros((many, 3))
    S[spot], p[spot] = W, v
    free = 1 - ramp(np.linalg.norm((p - (0, P0["thigh_l"][1] - 0.234, 0.005)) / (0.055, 0.13, 0.09), axis=1), 0.825, 0.35)
    for _ in range(times):
        S += free[:, None] * 0.7 * (beside @ S - S)
    return S[spot]


def whole(v, faces, place):
    """The points of the piece of cloth that passes through a place."""
    spot, many, e, _ = neighbours(v, faces)
    piece = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (many, many)), directed=False)[1][spot]
    return piece == piece[np.argmin(np.linalg.norm(v - place, axis=1))]


def over_arm(v, W, faces, names, place, reach, loose):
    """A shawl lies on the sleeves. In front of the armpit it has to go with the arm, or the arm comes through it when it reaches forward.
    place: a point of the shawl. reach: how far from a sleeve that ends. loose: how much further out it lies there, and how far the dress gives way. In metres."""
    if np.linalg.norm(v - place, axis=1).min() > 0.02:
        return v, W  # Gloves and skin have none.
    shawl = whole(v, faces, place)
    sleeve = ~shawl & (W[:, [i for i, k in enumerate(names) if k.startswith(("shoulder", "upperarm", "elbow"))]].sum(1) > 0.6)
    d, k = cKDTree(v[sleeve]).query(v[shawl], 16)
    share = 1 / (d + 0.01) ** 2
    share /= share.sum(1, keepdims=True)
    much = (ramp(-d[:, 0], -0.6 * reach, 0.8 * reach) * ramp(v[shawl, 2], 0.075, 0.07) * ramp(v[shawl, 1], place[1] - 0.08, 0.07))[:, None]  # Not at the back and the hem, which stay on the chest.
    v, W = v.copy(), W.copy()
    W[shawl] = W[shawl] * (1 - much) + np.einsum("ni,nij->nj", share, W[sleeve][k]) * much
    out = np.stack([0.4 * np.sign(v[:, 0]), 0 * v[:, 0], 0.92 + 0 * v[:, 0]], 1)
    v[shawl] += (out * loose)[shawl] * 4 * much * (1 - much)
    under = ~shawl * (1 - ramp(np.linalg.norm(np.abs(v) - (place[0] + 0.01, place[1] - 0.05, place[2] - 0.03), axis=1), 0.055, 0.05))
    v -= out * 1.8 * loose * under[:, None]  # Where the shawl folds as the arm goes down, the dress makes room.
    return v, W


def relaxed(v, n, faces, places):
    """Cloth that lies in a knot from the start, where a sleeve meets a cuff or the chest, pulled smooth. places: x, y, z and radius, the same on both sides."""
    spot, many, _, beside = neighbours(v, faces)
    p, free = np.zeros((many, 3)), np.zeros(many)
    p[spot] = v
    for x, y, z, r in places:
        for side in (1, -1):
            free = np.maximum(free, 1 - ramp(np.linalg.norm(p - (x * side, y, z), axis=1), 0.75 * r, 0.5 * r))
    q = p.copy()
    for _ in range(12):
        q += free[:, None] * 0.6 * (beside @ q - q)
    F, m = spot[faces], np.zeros((many, 3))
    np.add.at(m, F.ravel(), np.repeat(np.cross(q[F[:, 1]] - q[F[:, 0]], q[F[:, 2]] - q[F[:, 0]]), 3, 0))
    m = n * (1 - free[spot, None]) + (m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12))[spot] * free[spot, None]
    return v + (q - p)[spot], m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)


def fringed(v, W, faces, size):
    """Tassels are pieces of their own, so what is decided piece by piece would part them from their cloth. Each goes with the point it hangs on.
    size: how many points a tassel has."""
    spot, many, e, _ = neighbours(v, faces)
    piece = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (many, many)))[1]
    count = np.bincount(piece)
    small = (count[piece] == size)[spot]
    big = np.nonzero((count[piece] > 100)[spot])[0]
    if not small.any() or not len(big):
        return W
    far, near = cKDTree(v[big]).query(v[small])
    W, own = W.copy(), piece[spot[small]]
    order = np.lexsort((far, own))
    first = order[np.unique(own[order], return_index=True)[1]]  # the closest point of each
    W[small] = W[big[near[first]]][np.unique(own, return_inverse=True)[1]]
    return W


def evener(v, n, uv, F):
    """No long, thin triangles: the smallest move of the cloth turns them over, and they show as dark slits. The pair at the longest edge of
    such a one gets the other diagonal, where that keeps the shape, the light and the picture on it."""
    F = F.copy()

    def area(p, t):
        x, y = p[t[1]] - p[t[0]], p[t[2]] - p[t[0]]
        return np.cross(x, y) if len(x) == 3 else x[0] * y[1] - x[1] * y[0]

    def round_(t):
        return np.linalg.norm(area(v, t)) / max(np.sum((v[t] - v[np.roll(t, 1)]) ** 2, 1).max(), 1e-12)

    for _ in range(3):
        at = {(t[k], t[(k + 1) % 3]): i for i, t in enumerate(F.tolist()) for k in range(3)}
        long = np.sum((v[F] - v[np.roll(F, 1, 1)]) ** 2, 2).max(1)
        thin = np.linalg.norm(np.cross(v[F[:, 1]] - v[F[:, 0]], v[F[:, 2]] - v[F[:, 0]]), axis=1) / np.maximum(long, 1e-12)
        fixed, changed = 0, set()
        for i in np.nonzero(thin < 0.2)[0][np.argsort(thin[thin < 0.2])]:
            t = F[i]
            k = int(np.argmax(np.sum((v[t] - v[np.roll(t, -1)]) ** 2, 1)))
            a, b, c = np.roll(t, -k)
            o = at.get((b, a))
            if o is None or i in changed or o in changed:
                continue
            d = next(q for q in F[o] if q != a and q != b)
            one, two = np.array([a, d, c]), np.array([d, b, c])
            if d == c or (c, d) in at or (d, c) in at or min(round_(one), round_(two)) < 1.5 * min(round_(t), round_(F[o])):
                continue
            out = area(v, F[o]) + area(v, t)
            out /= max(np.linalg.norm(out), 1e-12)
            new = [area(v, q) / max(np.linalg.norm(area(v, q)), 1e-12) for q in (one, two)]
            if min(m @ out for m in new) < 0.8 or abs((v[c] - v[d]) @ out) > 0.006 or min((n[q] @ m).min() for q, m in zip((one, two), new)) < 0.6:
                continue
            old = area(uv, F[o])
            if min(area(uv, one) * np.sign(old), area(uv, two) * np.sign(old)) <= 0.02 * abs(old):
                continue
            F[i], F[o] = one, two
            changed |= {i, o}
            fixed += 1
        if not fixed:
            break
    return F


def finer(v, n, more, F, P0, spare, longest=0.022, reach=0.085):
    """Shorter triangles round the knees, where long ones would show as spikes once the knee is bent. more: arrays that go along with the points.
    spare: how many triangles may be added. New points lie on the curve between the two they come from."""
    def places(v):
        _, first, back = np.unique(np.round(v * 20000).astype(int), axis=0, return_index=True, return_inverse=True)
        return first, back.ravel()

    for _ in range(3):
        first, spot = places(v)
        smooth = np.zeros((len(first), 3))
        np.add.at(smooth, spot, n)
        smooth /= np.maximum(np.linalg.norm(smooth, axis=1, keepdims=True), 1e-9)
        score = np.zeros(len(F) * 3)
        E = np.stack([F, F[:, [1, 2, 0]]], 2).reshape(-1, 2)  # Three edges of each triangle.
        for s in SIDES:
            knee, down = P0["calf_" + s], unit(P0["foot_" + s] - P0["thigh_" + s])
            t = (v[E] - knee) @ down
            on = (np.abs(t.mean(1)) < reach) & (np.linalg.norm(v[E].mean(1) - knee, axis=1) < 0.16)
            score = np.where(on, np.maximum(score, np.abs(t[:, 0] - t[:, 1])), score)
        edges, which = np.unique(np.sort(spot[E], 1), axis=0, return_inverse=True)
        which = which.ravel()
        long = np.zeros(len(edges))
        np.maximum.at(long, which, score)
        order = np.argsort(-long)
        order = order[long[order] > longest]
        order = order[np.cumsum(np.bincount(which, minlength=len(edges))[order]) <= spare]
        if not len(order):
            break
        cut = np.isin(which, order)
        pairs, new = np.unique(np.sort(E[cut], 1), axis=0, return_inverse=True)
        a, b = pairs.T
        d, na, nb = v[b] - v[a], smooth[spot[a]], smooth[spot[b]]
        bow = (np.sum(d * na, 1)[:, None] * na - np.sum(d * nb, 1)[:, None] * nb) / 8
        at = np.full(len(E), -1)
        at[cut] = new.ravel() + len(v)
        v = np.concatenate([v, (v[a] + v[b]) / 2 - bow])
        m = n[a] + n[b]
        n = np.concatenate([n, m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)])
        more = [np.concatenate([q, (q[a] + q[b]) / 2]) for q in more]
        out = []
        for (i, j, k), (x, y, z) in zip(F, at.reshape(-1, 3)):  # x is between i and j, y between j and k, z between k and i.
            for _ in range(3):  # Turn it until the first edge is cut and the last is not, if that can be.
                if x >= 0 and (z < 0 or y >= 0):
                    break
                i, j, k, x, y, z = j, k, i, y, z, x
            if x < 0:
                out.append((i, j, k))
            elif y < 0:
                out += [(i, x, k), (x, j, k)]
            elif z < 0:
                out += [(x, j, y), (i, x, y), (i, y, k)]
            else:
                out += [(i, x, z), (x, j, y), (z, y, k), (x, y, z)]
        spare -= len(out) - len(F)
        F = np.array(out)
    return v, n, more, F


def short_sleeves(v, W, faces, names, P0):
    """For each point, on the left and on the right, whether it is on a sleeve that ends near the elbow. Such a cuff hangs on the upper arm."""
    spot, many, e, _ = neighbours(v, faces)
    piece = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (many, many)))[1][spot]
    out = np.zeros((len(v), 2), bool)
    for k, s in enumerate(SIDES):
        arm = W[:, [names.index(f"{b}_{s}") for b in ("upperarm", "lowerarm", "hand")]].sum(1) > 0.5
        fore = P0["hand_" + s] - P0["lowerarm_" + s]
        t = (v - P0["lowerarm_" + s]) @ fore / (fore @ fore)
        has, far = np.bincount(piece[arm], minlength=many) > 0, np.bincount(piece[arm & (t > 0.4)], minlength=many) > 0
        out[:, k] = (has & ~far)[piece]
    return out


def weigh(v, W, names, P0, hang, short):
    """New weights for points at `v` in the rest. W: a column for each of `names`. Returns one for each of names + NAMES. hang: see hanging().
    short: see short_sleeves()."""
    at = {n: i for i, n in enumerate(names)}
    out = np.concatenate([W, np.zeros((len(W), len(NAMES)))], 1)
    new = {n: len(names) + i for i, n in enumerate(NAMES)}
    body = [at[n] for n in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01") if n in at]
    for k, s in enumerate(SIDES):
        i = {n: at[f"{n}_{s}"] for n in ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf")}
        p = {n: P0[f"{n}_{s}"] for n in ("upperarm", "lowerarm", "hand", "thigh", "calf", "foot")}
        # Elbow.
        arm = W[:, i["upperarm"]] + W[:, i["lowerarm"]] + W[:, i["hand"]]
        fore = p["hand"] - p["lowerarm"]
        to = fore - (p["lowerarm"] - p["upperarm"]) * (fore @ (p["lowerarm"] - p["upperarm"])) / np.sum((p["lowerarm"] - p["upperarm"]) ** 2)
        up, low = hinge(v, p["lowerarm"], p["upperarm"], p["hand"], to)
        up, low = np.where(short[:, k], np.maximum(up, 0.4), up), np.where(short[:, k], 0, low)
        upper = arm * up
        out[:, new["elbow_" + s]] = arm * (1 - up - low)
        # Forearm and wrist.
        long = np.linalg.norm(fore)
        t = (v - p["lowerarm"]) @ fore / long
        hand, wrist = ramp(t, long + 0.004, 0.030), ramp(t, long - 0.014, 0.030)
        part = t / long
        (a, _), (b, _) = TWIST.values()
        one, two = np.clip((part - 0.12) / (a - 0.12), 0, 1), np.clip((part - a) / (b - a), 0, 1)
        rest = arm * low * (1 - wrist)
        out[:, i["hand"]] = arm * low * hand
        out[:, new["wrist_" + s]] = arm * low * (wrist - hand)
        out[:, i["lowerarm"]] = rest * (1 - one)
        out[:, new["forearm_01_" + s]] = rest * (one - two)
        out[:, new["forearm_02_" + s]] = rest * two
        # Knee. The boot stays with the shin, and a skirt with the thigh.
        leg = W[:, i["thigh"]] + W[:, i["calf"]]
        up, low = hinge(v, p["calf"], p["thigh"], p["foot"], np.array([0, 0, -1.0]), 0.06, 0.040, 0.050)
        shin = W[:, i["calf"]] / np.maximum(leg, 1e-9)
        up, low = np.where(hang[:, k], 1 - shin, up), np.where(hang[:, k], shin, low)
        thigh = leg * up
        out[:, new["knee_" + s]] = leg * (1 - up - low)
        out[:, i["calf"]] = leg * low
        # Shoulder and hip turn in every direction: what the two bones shared goes to the one between them.
        for joint, mine, col, others in (("shoulder", upper, i["upperarm"], [i["clavicle"], *body]), ("hip", thigh, i["thigh"], body)):
            rest = out[:, others].sum(1)
            a = mine / np.maximum(mine + rest, 1e-9)
            half = (1 - np.abs(2 * a - 1)) * (mine + rest)
            out[:, new[f"{joint}_{s}"]] = half
            out[:, col] = np.maximum(2 * a - 1, 0) * (mine + rest)
            out[:, others] *= (np.maximum(1 - 2 * a, 0) / np.maximum(1 - a, 1e-9))[:, None]
    top = np.sort(out, 1)[:, -4][:, None]
    out[out < np.maximum(top, 0.004)] = 0
    return out / out.sum(1, keepdims=True)


def shut_in(tree, at, n):
    """Whether cloth is all round a point of the skin: most ways out of it first meet the inner side of some cloth."""
    ways = SPHERE[SPHERE @ n > 0.15]
    hits = [tree.ray_cast((at + n * 0.0003).tolist(), w.tolist(), 0.6) for w in ways]
    return sum(h[0] is not None and np.array(h[1]) @ w > 0 for h, w in zip(hits, ways)) > 0.55 * len(ways)


def tucked(parts, names, P0, much):
    """Skin or a shirt under a sleeve, a vest or a scarf: it moves with what covers it, `much` metres further in, so it does not come through when an arm goes up.
    parts: for each primitive its points, normals, weights and faces, if it is cloth (a beard covers nothing), and if it is skin. Changes points and weights."""
    from mathutils.bvhtree import BVHTree
    v, n, W = (np.concatenate([q[k] for q in parts]) for k in range(3))
    start = np.cumsum([0, *(len(q[0]) for q in parts)])
    F = np.concatenate([q[3] + a for q, a in zip(parts, start)])
    bare = np.concatenate([np.full(len(q[0]), q[5]) for q in parts])
    _, spot = np.unique(np.column_stack([np.round(v * 2000).astype(int), bare]), axis=0, return_inverse=True)  # Skin and a glove may touch.
    spot, many = spot.ravel(), spot.max() + 1
    e = spot[np.concatenate([F[:, :2], F[:, 1:]])]
    long = np.linalg.norm(v[np.concatenate([F[:, 0], F[:, 1]])] - v[np.concatenate([F[:, 1], F[:, 2]])], axis=1)
    near_by = coo_matrix((np.maximum(long, 1e-6), (e[:, 0], e[:, 1])), (many, many)).tocsr()
    piece = connected_components(near_by, directed=False)[1][spot]
    cloth = F[np.concatenate([np.full(len(q[3]), q[4]) for q in parts])]
    tree = BVHTree.FromPolygons(v.tolist(), cloth.tolist())
    close = np.min([np.linalg.norm(v - 0.5 * (P0["upperarm_" + s] + P0["lowerarm_" + s]), axis=1) for s in SIDES], 0) < 0.24
    reach = np.where(close, 0.065, 0.035)  # Sleeves can be wide.
    close |= np.min([np.linalg.norm(v - P0["hand_" + s], axis=1) for s in SIDES], 0) < 0.10
    close |= (v[:, 1] > P0["spine_01"][1]) & (v[:, 1] < P0["neck_01"][1] + 0.03) & (np.abs(v[:, 0]) < P0["upperarm_l"][0])
    for i in np.nonzero(close & bare)[0]:  # Skin that is out already goes back in.
        hit, across, k, d = tree.ray_cast((v[i] - n[i] * 0.0003).tolist(), (-n[i]).tolist(), 0.010)
        if hit is not None and not bare[cloth[k, 0]] and np.array(across) @ n[i] > 0.2:
            v[i] -= n[i] * (d + 0.003)
    cover, inside = np.full((len(v), 3), -1), np.zeros(len(v), bool)
    for i in np.nonzero(close)[0]:
        at, far = v[i] + n[i] * 0.0003, reach[i]
        while far > 0:  # What is glued to it, like a button, is no cover.
            hit, across, k, d = tree.ray_cast(at.tolist(), n[i].tolist(), far)
            if hit is None:
                break
            if piece[cloth[k, 0]] != piece[i] and np.array(across) @ n[i] > 0.2:
                cover[i] = cloth[k]
                break
            at, far = np.array(hit) + n[i] * 0.0003, far - d - 0.0003
        if cover[i, 0] < 0 and bare[i]:  # The arm in a wide sleeve that is one hollow with the chest.
            inside[i] = shut_in(tree, v[i], n[i])
    under = np.ones(many, bool)
    np.logical_and.at(under, spot, (cover[:, 0] >= 0) | inside)
    if not under.any():
        return parts
    deep = np.minimum(dijkstra(near_by, directed=False, indices=np.nonzero(~under)[0], min_only=True), 1)[spot]
    wrist = np.min([np.linalg.norm(v - P0["hand_" + s], axis=1) for s in SIDES], 0) < 0.08  # Under a glove right from its opening: a wrist bends sharply.
    k = np.where(cover[:, 0] >= 0, np.where(wrist, ramp(deep, 0.004, 0.006), ramp(deep, 0.022, 0.030)), 0)[:, None]
    # By the nearest of the three corners would step, so all three count by how near they are.
    share = 1 / (np.linalg.norm(v[cover] - v[:, None], axis=2) + 0.002) ** 2
    share /= share.sum(1, keepdims=True)
    W = W * (1 - k) + np.einsum("ni,nij->nj", share, W[cover]) * k
    v = v - n * much * k
    # One point of the cloth has one place, also where its picture has a seam.
    for q in (v, W):
        mean = np.zeros((many, q.shape[1]))
        np.add.at(mean, spot, q)
        q[:] = (mean / np.bincount(spot, minlength=many)[:, None])[spot]
    return [(v[a:b], n[a:b], W[a:b], q[3]) for a, b, q in zip(start, start[1:], parts)]


def unseen(parts, P0):
    """Skin that nobody can look at, deep inside a sleeve, a glove or a shirt, for each of `parts` (see tucked()) a mask of its faces. Left in, it comes
    through the cloth in some movement. How deep it has to be depends on how wide the opening is that one could look into. Also gives new places:
    what stays goes further in behind the opening, because a bent wrist would bring it out."""
    from mathutils.bvhtree import BVHTree
    v, n = (np.concatenate([q[k] for q in parts]) for k in range(2))
    start = np.cumsum([0, *(len(q[0]) for q in parts)])
    cloth = np.concatenate([q[3] + a for q, a in zip(parts, start) if q[4] and not q[5]])
    tree, out = BVHTree.FromPolygons(v.tolist(), cloth.tolist()), []
    for q in parts:
        F = q[3]
        if not q[5]:
            out.append((np.zeros(len(F), bool), q[0]))
            continue
        _, spot = np.unique(np.round(q[0] * 2000).astype(int), axis=0, return_inverse=True)
        spot, many = spot.ravel(), spot.max() + 1
        gap = np.full(len(q[0]), np.inf)
        for i in np.nonzero(q[0][:, 1] < P0["neck_01"][1] + 0.02)[0]:
            if shut_in(tree, q[0][i], q[1][i]):
                gap[i] = min(tree.ray_cast((q[0][i] + q[1][i] * 0.0003).tolist(), q[1][i].tolist(), 0.6)[3] or 1, 0.02)
        wide = np.zeros(many)
        np.maximum.at(wide, spot, gap)
        e = np.concatenate([F[:, :2], F[:, 1:]])
        long = np.linalg.norm(q[0][e[:, 0]] - q[0][e[:, 1]], axis=1)
        near_by = coo_matrix((np.maximum(long, 1e-6), (spot[e[:, 0]], spot[e[:, 1]])), (many, many)).tocsr()
        deep = dijkstra(near_by, directed=False, indices=np.nonzero(np.isinf(wide))[0], min_only=True)
        gone = (deep > 0.012 + wide)[spot[F]].all(1)
        own, v = BVHTree.FromPolygons(q[0].tolist(), F.tolist()), q[0].copy()
        far = np.where(np.min([np.linalg.norm(v - P0["hand_" + s], axis=1) for s in SIDES], 0) < 0.08, 0.009, 0.006)
        for i in np.nonzero((wide[spot] < far) & (deep[spot] > 0.006))[0]:
            thick = own.ray_cast((v[i] - q[1][i] * 0.001).tolist(), (-q[1][i]).tolist(), 0.2)[3] or 0
            v[i] -= q[1][i] * min(far[i] - wide[spot[i]], 0.15 * thick) * ramp(deep[spot[i]], 0.010, 0.008)
        out.append((gone, v))
    return out


def rework(path, out=None):
    """Give a finished model its helpers and new weights, and balance its parts."""
    g, blob = gltf.read(path)
    blob = bytearray(blob)
    skin = g["skins"][0]
    names = [g["nodes"][j]["name"] for j in skin["joints"]]
    if NAMES[0] in names:
        raise SystemExit(f"{path} has its helpers already")
    binds = gltf.numbers(g, blob, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
    M = {n: np.linalg.inv(b) for n, b in zip(names, binds)}
    P0 = {n: m[:3, 3] for n, m in M.items()}

    def put(a, kind, target=None):
        a = np.ascontiguousarray(a)
        blob.extend(b"\0" * (-len(blob) % 4))
        g["bufferViews"].append(dict(buffer=0, byteOffset=len(blob), byteLength=a.nbytes, **(dict(target=target) if target else {})))
        blob.extend(a.tobytes())
        g["accessors"].append(dict(bufferView=len(g["bufferViews"]) - 1, componentType={np.dtype(v): k for k, v in gltf.KINDS.items()}[a.dtype], count=len(a), type=kind))
        return len(g["accessors"]) - 1

    node = {n["name"]: i for i, n in enumerate(g["nodes"])}
    for n in NAMES:
        base, s = n[:-2], n[-1]
        if base in HALF:
            up, child, _ = HALF[base]
            m = M[f"{child}_{s}"].copy()
        else:
            up, m = "lowerarm", M["lowerarm_" + s].copy()
            m[:3, 3] += (P0["hand_" + s] - P0["lowerarm_" + s]) * TWIST[base][0]
        up = up if up == "pelvis" else f"{up}_{s}"
        local = np.linalg.inv(M[up]) @ m
        M[n] = m
        g["nodes"].append(dict(name=n, translation=local[:3, 3].tolist(), rotation=to_quat(local[:3, :3]).tolist()))
        g["nodes"][node[up]].setdefault("children", []).append(len(g["nodes"]) - 1)
        skin["joints"].append(len(g["nodes"]) - 1)
    skin["inverseBindMatrices"] = put(np.stack([np.linalg.inv(M[n]).T.ravel() for n in names + NAMES]).astype(np.float32), "MAT4")
    shoes.finish(g, blob, put)
    how = getattr(hunter(g["nodes"][g["scenes"][0]["nodes"][0]]["name"]), "BALANCE", {})
    done, moved = {}, {}
    spare = MOST - sum(g["accessors"][p["indices"]]["count"] // 3 for m in g["meshes"] for p in m["primitives"])
    for mesh in g["meshes"]:
        for p in mesh["primitives"]:
            a = p["attributes"]
            if not p.get("targets"):
                old = gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3)
                v, n = (gltf.numbers(g, blob, a[k]).astype(float) for k in ("POSITION", "NORMAL"))
                j, w = gltf.numbers(g, blob, a["JOINTS_0"]).astype(int), gltf.numbers(g, blob, a["WEIGHTS_0"]).astype(float)
                W = np.zeros((len(v), len(names)))
                for k in range(4):
                    np.add.at(W, (np.arange(len(v)), j[:, k]), w[:, k])
                F = evener(v, n, gltf.numbers(g, blob, a["TEXCOORD_0"]).astype(float), old)
                rest = [k for k in a if k not in ("POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0")]
                v, n, (W, *more), f = finer(v, n, [W, *(gltf.numbers(g, blob, a[k]).astype(float) for k in rest)], F, P0, spare)
                if len(f) > len(F):
                    spare -= len(f) - len(F)
                    best = np.argsort(-W, 1, kind="stable")[:, :4]
                    w = np.take_along_axis(W, best, 1)
                    best[w == 0] = 0
                    for k, q, kind in (("POSITION", v, "VEC3"), ("NORMAL", n, "VEC3"), ("WEIGHTS_0", w / w.sum(1, keepdims=True), "VEC4"), *((k, q, f"VEC{q.shape[1]}") for k, q in zip(rest, more))):
                        a[k] = put(q.astype(np.float32), kind, 34962)
                    a["JOINTS_0"] = put(best.astype(np.uint8), "VEC4", 34962)
                    g["accessors"][a["POSITION"]].update(min=v.min(0).tolist(), max=v.max(0).tolist())
                if len(f) > len(old) or (f != old).any():
                    p["indices"] = put(f.astype(np.uint32 if len(v) > 65535 else np.uint16).ravel(), "SCALAR", 34963)
            key = (a["POSITION"], a["JOINTS_0"], a["WEIGHTS_0"])
            if key not in done:
                v, j, w = (gltf.numbers(g, blob, k).astype(float) for k in key)
                W = np.zeros((len(v), len(names)))
                for k in range(4):
                    np.add.at(W, (np.arange(len(v)), j[:, k].astype(int)), w[:, k])
                W /= W.sum(1, keepdims=True)
                n = gltf.numbers(g, blob, a["NORMAL"]).astype(float)
                hang, W, lift = hanging(v, n, W, gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3), names, P0, how.get("band", 0.0), how.get("fall", 0.0), "tied" in how, how.get("hung", ()), follow := [])
                if how or lift.any():
                    u, n = balance.move(v + lift, n, W, names, P0, how)
                    if "relax" in how and "targets" not in p:
                        u, n = relaxed(u, n, gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3), how["relax"])
                    if np.abs(u - v).max() > 1e-5:
                        v = u
                        moved[key[0]] = put(u.astype(np.float32), "VEC3", 34962), put(n.astype(np.float32), "VEC3", 34962)
                        g["accessors"][moved[key[0]][0]].update(min=u.min(0).tolist(), max=u.max(0).tolist())
                if "underarm" in how:
                    W = underarm(v, gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3), W, names, P0, how["underarm"])
                W = weigh(v, W, names, P0, hang, short_sleeves(v, W, gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3), names, P0) & ("targets" not in p))
                if "gusset" in how:
                    W = gusset(v, gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3), W, P0, how["gusset"])
                if "held" in how:  # the top of a skirt that a sash or a belt holds: the height above the hips from which it goes with them, and over how much it changes
                    k = ramp(v[:, 1] - P0["thigh_l"][1], *how["held"])[:, None] * hang.any(1)[:, None]
                    W = W * (1 - k)
                    W[:, names.index("pelvis")] += k[:, 0]
                for on, three, share in follow:
                    W[on] = share @ W[three]
                if "hard" in how and "targets" not in p:  # buttons: whatever is smaller than this many metres keeps its shape
                    spot, many, e, _ = neighbours(v, gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3))
                    piece = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (many, many)))[1][spot]
                    low, high = np.full((piece.max() + 1, 3), 9.0), np.full((piece.max() + 1, 3), -9.0)
                    np.minimum.at(low, piece, v), np.maximum.at(high, piece, v)
                    mean = np.zeros((piece.max() + 1, W.shape[1]))
                    np.add.at(mean, piece, W)
                    small = (np.linalg.norm(high - low, axis=1) < how["hard"])[piece]
                    W[small] = (mean / np.bincount(piece)[:, None])[piece[small]]
                    if "sewn" in how:  # and goes exactly where the cloth under it goes, if it lies no farther from it than this
                        sewn_on(v, gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3), W, piece, small, how["sewn"])
                    for k in np.unique(piece[~small]):  # a pocket flap: stiff enough that how it moves changes evenly across it, without a pulled corner
                        if np.linalg.norm(high[k] - low[k]) < how.get("stiff", 0):
                            on = piece == k
                            at = np.column_stack([np.ones(on.sum()), v[on] - low[k]])
                            W[on] = np.clip(at @ np.linalg.lstsq(at, W[on], rcond=None)[0], 0, None)
                            W[on] /= W[on].sum(1, keepdims=True)
                if "over" in how and "targets" not in p:
                    u, W = over_arm(v, W, gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3), names + NAMES, *how["over"])
                    if (u != v).any():
                        moved[key[0]] = put(u.astype(np.float32), "VEC3", 34962), moved.get(key[0], (0, a["NORMAL"]))[1]
                best = np.argsort(-W, 1, kind="stable")[:, :4]
                w = np.take_along_axis(W, best, 1)
                best[w == 0] = 0
                done[key] = put(best.astype(np.uint8), "VEC4", 34962), put(w.astype(np.float32), "VEC4", 34962)
            a["JOINTS_0"], a["WEIGHTS_0"] = done[key]
            a["POSITION"], a["NORMAL"] = moved.get(key[0], (a["POSITION"], a["NORMAL"]))
    some, parts = [p for m in g["meshes"] for p in m["primitives"]], []
    for p in some:
        v, n, j, w = (gltf.numbers(g, blob, p["attributes"][k]).astype(float) for k in ("POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0"))
        W = np.zeros((len(v), len(names + NAMES)))
        for k in range(4):
            np.add.at(W, (np.arange(len(v)), j[:, k].astype(int)), w[:, k])
        parts.append((v, n, W, gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3), "targets" not in p, g["materials"][p["material"]]["name"].endswith(("-head", "-skin"))))
    tidy = tucked(parts, names, P0, how.get("tuck", 0.004))
    if "fringe" in how:
        tidy = [(v, n, W if q[5] else fringed(v, W, F, how["fringe"]), F) for (v, n, W, F), q in zip(tidy, parts)]
    hidden = unseen([(*q, *r[4:]) for q, r in zip(tidy, parts)], P0)
    low = np.array([n.endswith(("_l", "_r")) and n.startswith(("lowerarm", "forearm", "wrist", "hand")) for n in names + NAMES])
    for p, F, q, (gone, _) in zip(some, [q[3] for q in parts], parts, hidden):
        if how.get("wrapped") and q[5]:  # Gloves reach into long sleeves, so no skin of the forearm is ever seen. In a sharp fold it would be.
            gone = gone | (q[2][:, low].sum(1) > 0.5)[F].any(1)
        if gone.any():
            p["indices"] = put(F[~gone].astype(np.uint32 if F.max() > 65535 else np.uint16).ravel(), "SCALAR", 34963)
    for p, (_, _, W, _), (_, v) in zip(some, tidy, hidden):
        a = p["attributes"]
        best = np.argsort(-W, 1, kind="stable")[:, :4]
        w = np.take_along_axis(W, best, 1)
        best[w == 0] = 0
        a["POSITION"], a["JOINTS_0"] = put(v.astype(np.float32), "VEC3", 34962), put(best.astype(np.uint8), "VEC4", 34962)
        a["WEIGHTS_0"] = put((w / w.sum(1, keepdims=True)).astype(np.float32), "VEC4", 34962)
        g["accessors"][a["POSITION"]].update(min=v.min(0).tolist(), max=v.max(0).tolist())
    w = gltf.Writer.__new__(gltf.Writer)
    w.g, w.blob = g, blob
    w.save(out or path)


def sewn_on(v, F, W, piece, small, reach):
    """Each small piece gets the weights of the one place of the large surface that is nearest to its middle. Changes W."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    cloth = F[~small[F].any(1)]
    tree = BVHTree.FromPolygons(v.tolist(), cloth.tolist())
    for k in np.unique(piece[small]):
        on = piece == k
        hit, _, i, far = tree.find_nearest(Vector(v[on].mean(0)))
        if hit is None or far > reach:
            continue
        t = cloth[i]
        share = np.clip(np.linalg.lstsq(np.vstack([v[t].T, np.ones(3)]), np.append(hit, 1.0), rcond=None)[0], 0, None)
        W[on] = share / share.sum() @ W[t]


def to_quat(R):
    from body import to_quat
    return to_quat(R)


if __name__ == "__main__":
    rework(*sys.argv[1:])
