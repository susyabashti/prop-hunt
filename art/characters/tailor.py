"""Clothes that more than one Hunter can wear, cut to the person: a shirt with rolled sleeves, its collar, straight trousers, low shoes."""
import numpy as np
from mathutils import Matrix, Vector
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import cloth as c
import fit
import pbd
import sew
import shapes
import skel
from skinpaint import step

ARM = ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r")


def hands(names):
    return [i for i, k in enumerate(names) if k.split("_")[0] in ("hand", "thumb", "index", "middle", "ring", "pinky")]


def trimmed(x, F, it=40):
    """c.hem, except where the ragged edge has a loose corner: smoothing would throw it far away."""
    y = c.hem(x, F, it)
    far = np.linalg.norm(y - x, axis=1) > 0.020
    y[far] = x[far]
    return y


def sound(F, n):
    """Faces without places where two parts of the edge touch in one point: those grow into spikes when the surface is refined."""
    while True:
        e = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1)
        u, k = np.unique(e[:, 0].astype(np.int64) * n + e[:, 1], return_counts=True)
        u = u[k == 1]
        bad = np.bincount(np.r_[u // n, u % n], minlength=n) > 2
        if not bad.any():
            return c.largest(F, n)
        F = F[~bad[F].any(1)]


def neckline(y, neck, up=-0.004):
    """How high a shirt goes round the neck: low in front, higher at the back."""
    return neck[2] + up + 0.42 * (y - neck[1])


def shirt(H, B, body, bodies, name="shirt", sleeve=0.92, opening=None, count=8000, ease=(0.010, 0.020, 0.016), folds=(0.045, 0.055), seed=51, up=-0.004):
    """A cotton shirt tucked into the trousers, with sleeves that end at `sleeve` of the upper arm. opening = (how far below the neck, half width at the top) of an open front.
    ease = room at the neck, more in the sleeves, more on the body."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    neck, w, hand = B["neck_01"][1], B["pelvis"][1], hands(names)

    def keep(p, q):
        W = skel.weights()[0][q].mean(0)
        if p[2] > neckline(p[1], neck, up) or W[hand].sum() > 0.05:
            return False
        for s in "lr":
            if W[n["lowerarm_" + s]] > 0.45 or (W[n["upperarm_" + s]] > 0.4 and fit.frac(p, B, "upperarm_" + s) > sleeve):
                return False
        return p[2] > w[2] - 0.06 and abs(p[0]) < 0.40
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = trimmed(x, F)
    arm = W[:, [n[k] for k in ARM]].sum(1)
    low = step(w[2] + 0.12, w[2] + 0.02, x[:, 2]) * (1 - arm)
    flat = c.relax(x, F, 45, 0.6)
    room = ease[0] + ease[1] * arm + ease[2] * (1 - arm) * step(neck[2] - 0.05, neck[2] - 0.22, x[:, 2]) * (1 - low)
    a_ = c.relax(flat + c.normals(flat, F) * room[:, None], F, 25, 0.6)
    y, F2 = c.even(c.clear(a_, body, 0.005), F, count, name)
    x, W, arm = c.carry(a_, y, x, W, arm)
    F = F2
    if opening:
        deep, wide = opening
        m = y[F].mean(1)
        v0 = neck[2] - deep
        cut = (m[:, 1] < neck[1]) & (m[:, 2] > v0) & (np.abs(m[:, 0]) < 0.004 + wide * np.clip((m[:, 2] - v0) / deep, 0, 1.4) ** 0.8)
        y, F, x, W, arm = c.compact(y, sound(F[~cut], len(y)), x, W, arm)
        y = trimmed(y, F, 30)
    b = c.border(F, len(x)) > 0
    edge = cKDTree(y[b & (y[:, 2] > neck[2] - 0.20) & (np.abs(y[:, 0]) < 0.11)]).query(y)[0]
    collar = step(0.030, 0.008, edge)
    pin = np.clip(np.maximum.reduce([step(w[2] + 0.015, w[2] - 0.005, y[:, 2]) * (arm < 0.3), 0.9 * collar, 0.8 * b * (arm > 0.5)]), 0, 1)

    def longer(m, d):  # extra length makes the folds
        a = step(0.17, 0.22, np.abs(m[:, 0]))
        return 1 + (folds[0] + (folds[1] - folds[0]) * a + 0.02 * a) * np.where(a > 0.5, np.abs(d[:, 0] * 0.55) + np.abs(d[:, 2] * 0.83), np.abs(d[:, 2])) ** 2 + fit.lived(m, 0.07, 0.030, seed)
    z = pbd.drape(y, F, y, pin, bodies, scale=longer, steps=120, name=name, bend=0.10)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], arm[:, None], W], 1), F)
    z, y, pin, arm, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7], A[:, 8:]
    z = pbd.drape(z, F, y, pin, bodies, scale=longer, steps=55, name=name + ", fine", bend=0.05, self_gap=0.003)
    # the last centimetre of the sleeves curls up: cut it off
    near = cKDTree(y[c.border(F, len(z)) > 0]).query(y)[0] < 0.012
    z, F, W, y, arm = c.compact(z, F[~(near & (arm > 0.5))[F].any(1)], W, y, arm)
    return dict(x=trimmed(z, F, 16), F=F, W=W, rest=y, arm=arm)


class Under:
    """Everything a collar lies on, as one surface."""

    def __init__(self, *layers):
        self.trees = [(c.bvh(x, F), c.normals(x, F), F) for x, F in layers]

    def on(self, p, reach=0.05):
        """The outermost surface next to p: point and normal."""
        best = None
        for tree, N, F in self.trees:
            q, _, i, d = tree.find_nearest(Vector(p), reach)
            if q is None:
                continue
            q, n = np.array(q), N[F[i]].mean(0)
            n /= np.linalg.norm(n)
            h = (p - q) @ n
            if best is None or h < best[2]:
                best = q, n, h
        return best


def collar(edge, under, neck, wide=0.058, point=0.082, start=0.12, stand=0.026, lean=38, lift=0.0045, nu=110, nv=16, seed=0, ring=True):
    """A turned-down collar along the neckline `edge` (points in order, from the front, once round the neck, back to the front).
    wide = its width at the back, point = at its two points, start = where along the edge it begins, stand = how high it rises at the back, lean = how far the points swing to the front.
    ring = False when the neckline is open in front, as on a coat worn unbuttoned, so that nothing crosses the gap.
    Returns points, faces and, for each point, its place along (0 to 1) and across (0 at the neckline)."""
    E = np.concatenate([edge, edge[:1]]) if ring else np.array(edge, float)
    for _ in range(6):
        E[1:-1] = (E[:-2] + 2 * E[1:-1] + E[2:]) / 4
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(E, axis=0), axis=1))]
    t = np.linspace(start, 1 - start, nu)
    P = np.stack([np.interp(t * L[-1], L, E[:, j]) for j in range(3)], 1)
    T = sew.along(P)
    mid = np.array([0, neck[1] - 0.02, 0])
    back = np.sin(np.pi * np.clip((t - start) / (1 - 2 * start), 0, 1))  # 0 in front, 1 at the nape
    rows = np.zeros((nv, nu, 3))
    fall = 6  # rows of the stand and the fold
    for i, p in enumerate(P):
        got = under.on(p, 0.08)
        n = got[1] if got else np.array([0, -1.0, 0])
        d = np.cross(n, T[i])
        away = (p - mid) * (1, 1, 0)
        if d @ away < 0:
            d = -d
        e = min(i, nu - 1 - i) / nu
        swing = np.radians(lean) * step(0.17, 0.0, e)
        ahead = T[i] * (-1 if i < nu / 2 else 1)
        d = d * np.cos(swing) + ahead * np.sin(swing)
        up = np.array([0, 0, 1.0]) * 0.92 - away / max(np.linalg.norm(away), 1e-6) * 0.25
        h = stand * step(0.0, 0.55, back[i]) + 0.004
        out = away / max(np.linalg.norm(away), 1e-6)
        w = wide + (point - wide) * step(0.20, 0.0, e)
        rows[0, i], rows[1, i], rows[2, i] = p - n * 0.001, p + up * h * 0.5, p + up * h * 0.92
        rows[3, i], rows[4, i], rows[5, i] = p + up * (h + 0.0015) + out * 0.0022, p + up * h * 0.95 + out * 0.0055, p + up * h * 0.55 + out * 0.0085
        q, k = p.copy(), d.copy()
        long = max(w - h, 0.012)
        for j in range(fall, nv):
            for _ in range(3):
                q = q + k * long / (nv - fall) / 3
                got = under.on(q, 0.06)
                if got:
                    q = got[0]
                    k = k - got[1] * (k @ got[1])
                    k /= np.linalg.norm(k)
            m = got[1] if got else n
            f = (j - fall + 1) / (nv - fall)
            rows[j, i] = q + m * (lift + 0.0050 * (1 - f) ** 1.5 + 0.0012 * np.sin(9 * t[i] + seed) * f)
    for _ in range(4):  # soft along the collar
        rows[:, 1:-1] = (rows[:, :-2] + 2 * rows[:, 1:-1] + rows[:, 2:]) / 4
    for _ in range(3):  # and across the fold
        rows[2:-1] = (rows[1:-2] + 2 * rows[2:-1] + rows[3:]) / 4
    F = shapes.grid(nu, nv, closed=False)
    x = rows.reshape(-1, 3)
    out = c.normals(x, F)[(nv - 3) * nu:(nv - 2) * nu]
    m = np.array([under.on(p, 0.08)[1] if under.on(p, 0.08) else (0, 0, 1) for p in rows[-3, ::10]])
    if (out[::10] * m).sum() < 0:
        F = F[:, ::-1]
    return x, F, np.tile(t, nv), np.repeat(np.linspace(0, 1, nv), nu)


def swell(x, F, over, OF, rim, reach=0.034, more=0.0035):
    """One surface for a collar that lies on a shirt and on the thick vest over it: the shirt, lifted to the outside of the vest, with a soft slope up to the edge of the vest.
    (On two surfaces a collar would stop at the edge.) x, F = shirt; over, OF = vest; rim = which of the vest's points are its neckline."""
    N, r, tree = c.normals(x, F), over[rim], c.bvh(over, OF)
    i = cKDTree(x).query(r)[1]
    high = np.maximum(((r - x[i]) * N[i]).sum(1), 0) + more
    d, k = cKDTree(r).query(x, k=12)
    w = 1 / np.maximum(d, 0.002) ** 2
    h = (high[k] * w).sum(1) / w.sum(1)
    up = h * step(reach, 0.002, np.sqrt(np.maximum(d[:, 0] ** 2 - h ** 2, 0)))
    near = np.nonzero(d[:, 0] < 0.16)[0]
    for q in near:
        hit = tree.ray_cast(Vector(x[q] - N[q] * 0.002), Vector(N[q]), 0.05)
        if hit[0] is not None:
            up[q] = hit[3] - 0.002 + more
    A = c.neighbours(F, len(x))
    n, least = np.maximum(np.asarray(A.sum(1)).ravel(), 1), up
    for _ in range(6):
        up = np.maximum(A @ up / n, least - 0.0008)
    return x + N * up[:, None]


def front_edge(x, F, neck):
    """The neckline of a shirt or vest, in order, starting at its lowest point in front."""
    b = np.nonzero(c.border(F, len(x)) > 0)[0]
    b = b[(np.abs(x[b, 0]) < 0.02) & (x[b, 1] < neck[1]) & (x[b, 2] > neck[2] - 0.45)]
    i = b[np.abs(x[b, 0]).argmin()] if np.ptp(x[b, 2]) < 0.02 else b[x[b, 2].argmin()]
    q = sew.loop(x, F, x[i])
    p = x[q]
    if p[len(p) // 8, 0] < 0:
        p = np.r_[p[:1], p[1:][::-1]]
    return p


def shoes(H, ease=0.0045, tall=0.205):
    """Low shoes: upper (with the sock in it), sole and heel of both feet. kind 0, 1, 2; side 1 is left."""
    P, F, K, S = [], [], [], []
    m = 0
    b = c.surface(H, 1)[0]
    for s in "lr":
        for kind, (v, f) in enumerate(shapes.rubber_boot(s, b, tall=tall, ease=ease, flare=0.0)):
            P.append(v), F.append(f + m), K.append(np.full(len(v), kind)), S.append(np.full(len(v), 1 if s == "l" else -1))
            m += len(v)
    return dict(x=np.concatenate(P), F=np.concatenate(F), kind=np.concatenate(K), side=np.concatenate(S))


def trousers(H, B, body, bodies, feet=None, name="trousers", top=0.035, count=7200, ease=(0.010, 0.028, 0.012), folds=(0.026, 0.050), drop=0.042, slant=0.018, seed=52, leg=(0.075, 0.077, 0.081), low=0.092):
    """Trousers with straight legs that fall on the shoe. ease = room at the hips, more on the legs, more from the knee down. top = how far above the hips they reach.
    drop = how much longer than the ankle, slant = how much lower the hem is at the heel, leg = its least radius at the hem, the shin and the knee, low = where they end before they fall. feet = the shoes they fall on."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    w, knee, foot = B["pelvis"][1], B["calf_l"][1][2], B["foot_l"][1]
    away = [*hands(names), n["lowerarm_l"], n["lowerarm_r"]]
    x, F, W = c.surface(H, 1, lambda p, q: low < p[2] < w[2] + top and abs(p[0]) < 0.33 and skel.weights()[0][q].mean(0)[away].sum() < 0.1)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = trimmed(x, F)
    flat = c.relax(x, F, 70, 0.6)
    z_ = x[:, 2]
    N = c.normals(flat, F)
    inner = np.clip(-N[:, 0] * np.sign(x[:, 0]), 0, 1) * step(w[2] - 0.05, w[2] - 0.14, z_) * step(0.20, knee, z_)
    room = ease[0] + (ease[1] * step(w[2] - 0.06, w[2] - 0.26, z_) + ease[2] * step(knee + 0.16, knee - 0.12, z_)) * (1 - 0.65 * inner)
    y = c.relax(flat + N * room[:, None], F, 60, 0.6)
    for k in (1, -1):  # below the knee a straight leg does not follow the calf
        m = (y[:, 0] * k > 0) & (y[:, 2] < knee + 0.02)
        J = np.array([B["foot_" + ("l" if k > 0 else "r")][1], B["calf_" + ("l" if k > 0 else "r")][1]])
        cx, cy = (np.interp(y[m, 2], J[:, 2], J[:, q]) for q in (0, 1))
        r = np.hypot(y[m, 0] - cx, y[m, 1] - cy - 0.010)
        want = np.interp(y[m, 2], [0.09, 0.30, knee], leg)
        f = 1 + (np.maximum(want / r, 1) - 1) * step(knee + 0.02, knee - 0.10, y[m, 2])
        y[m, 0], y[m, 1] = cx + (y[m, 0] - cx) * f, cy + 0.010 + (y[m, 1] - cy - 0.010) * f
    y = c.clear(c.relax(y, F, 12, 0.5), body, 0.004)
    z, F2 = c.even(y, F, count, name)
    x, W = c.carry(y, z, x, W)
    y, F = z, F2
    f = np.clip((knee - y[:, 2]) / (knee - low), 0, 1)
    y[:, 2] -= f ** 2 * (drop + slant * np.clip((y[:, 1] - foot[1]) / 0.07, -1, 1))
    pin = step(w[2] + top - 0.030, w[2] + top - 0.008, y[:, 2])
    if feet is not None:
        up = feet["F"][(feet["kind"] == 0)[feet["F"]].all(1)]
        bodies = [*bodies, pbd.Body(feet["x"][feet["kind"] == 0], c.normals(feet["x"], up)[feet["kind"] == 0], reach=0.03)]
    longer = lambda m, d: 1 + (folds[0] + (folds[1] - folds[0]) * step(w[2] - 0.15, knee, m[:, 2]) + 0.030 * step(0.24, 0.13, m[:, 2])) * d[:, 2] ** 2 + fit.lived(m, 0.080, 0.040, seed)
    z = pbd.drape(y, F, y, pin, bodies, scale=longer, steps=120, name=name, bend=0.12)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], W], 1), F)
    z, y, pin, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7:]
    z = pbd.drape(z, F, y, pin, bodies, scale=longer, steps=55, name=name + ", fine", bend=0.08, self_gap=0.003)
    z = trimmed(z, F, 16)
    z[:, 2] = np.maximum(z[:, 2], 0.004)
    return dict(x=z, F=F, W=W, rest=y, pin=pin)


def vest(H, B, body, bodies, cut, name="vest", out=0.024, gap=0.0135, count=5200, bend=0.35, seed=5, longer=0.020):
    """A garment without sleeves over the shirt. cut(points, more) says which faces are cut away; `more` has the height and thickness of the arm."""
    n, w = B["neck_01"][1], B["pelvis"][1]
    names = skel.weights()[1]
    arm = [names.index(k) for k in ARM]
    flat, F, W = fit.torso(H, B)
    y = c.clear(c.relax(flat + c.normals(flat, F) * out, F, 25, 0.6), body, gap)
    y, F2 = c.even(y, F, count, name)
    W, = c.carry(flat, y, W)
    F = F2
    m = y[F].mean(1)
    y, F, W = c.compact(y, sound(F[~((W[F].mean(1)[:, arm].sum(1) > 0.55) | cut(m))], len(y)), W)
    for _ in range(2):
        y = trimmed(y, F)
    y = c.clear(y, body, gap)
    pin = 0.6 * step(n[2] - 0.05, n[2] - 0.01, y[:, 2])
    long_ = lambda q, d: 1.0 + longer * d[:, 2] ** 2 + fit.lived(q, 0.09, longer, seed)
    z = pbd.drape(y, F, y, pin, bodies, gap=gap, scale=long_, steps=110, bend=bend, name=name, self_gap=0.006)
    soft = c.relax(z, F, 40, 0.6)  # nothing of the navel shows through
    k = np.exp(-((z[:, 0] / 0.045) ** 2 + ((z[:, 2] - w[2] - 0.115) / 0.055) ** 2)) * (z[:, 1] < w[1])
    z = z + (soft - z) * np.clip(1.6 * k, 0, 1)[:, None]
    chest = step(0.030, 0.055, np.abs(z[:, 0])) * step(0.195, 0.165, np.abs(z[:, 0])) * np.exp(-((z[:, 2] - n[2] + 0.235) / 0.085) ** 4) * (z[:, 1] < w[1])
    z = c.relax(z, F, 60, 0.6, hold=1 - 0.9 * chest)  # nor the points of the chest
    A, F = c.catmull(np.concatenate([z, y, W], 1), F)
    return dict(x=A[:, :3], rest=A[:, 3:6], W=A[:, 6:], F=F)


def armhole(m, B, thick):
    """Faces inside the armholes of a vest. thick = the radius of the upper arm."""
    sh = B["upperarm_l"][1]
    ax = np.abs(m[:, 0])
    hole = (ax > 0.070 + thick) & (((m[:, 1] - sh[1] - 0.004) / (thick + 0.032)) ** 2 + ((m[:, 2] - sh[2] + 0.050) / (thick + 0.083)) ** 2 < 1)
    return hole | (ax > sh[0] - 0.030) & (m[:, 2] > sh[2] - 0.05)


def spread(Q, arm, B, r=0.074):
    """Where points of a shirt (in the shape it was cut to) lie on flat cloth, for prints and checks: across and along the front, the back or a sleeve. Metres."""
    e = np.linspace(-np.pi, np.pi, 721)
    neck = B["neck_01"][1]
    arc = np.r_[0, np.cumsum(np.hypot(np.diff(0.205 * np.sin(e)), np.diff(0.150 * np.cos(e))))]
    U = np.interp(np.arctan2(Q[:, 0] / 0.205, -(Q[:, 1] - neck[1]) / 0.150), e, arc - arc[360])
    V = Q[:, 2].astype(float).copy()
    for s in "lr":
        m = (arm > 0.45) & ((Q[:, 0] > 0) == (s == "l"))
        p0, p1 = B["upperarm_" + s][1:3]
        ax = (p1 - p0) / np.linalg.norm(p1 - p0)
        q = Q[m] - p0
        e1 = np.array([0, 0, 1.0]) - ax * ax[2]
        e1 /= np.linalg.norm(e1)
        U[m] = np.arctan2(q @ np.cross(ax, e1), q @ e1) * r + (0.71 if s == "l" else 0.37)
        V[m] = -(q @ ax)
    return U, V


def without_legs(W, names, z, waist):
    """Bone weights of a shirt or vest: what lies over the hips follows the hips, never one leg, and the hem stays with the belt when the back bends. z = heights of the points, waist = height of the hips."""
    W = np.array(W, float)
    t = 0.75 * step(waist + 0.17, waist + 0.06, z)
    for i, k in enumerate(names):
        if k.startswith("spine"):
            W[:, names.index("pelvis")] += W[:, i] * t
            W[:, i] *= 1 - t
    legs = [i for i, k in enumerate(names) if k.split("_")[0] in ("thigh", "calf")]
    W[:, names.index("pelvis")] += W[:, legs].sum(1)
    W[:, legs] = 0
    return W


def leg_weights(d, B, names, reach=0.16, it=700):
    """Bone weights of trousers (as trousers() returns them) in which each leg follows only its own bones, and the cloth between the legs stretches evenly instead of tearing."""
    n = {k: i for i, k in enumerate(names)}
    W, y, F = np.array(d["W"], float), d["rest"], d["F"]
    # the crotch: the highest place where the two legs are apart, seen from the hem upwards
    e = np.unique(np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1), axis=0)
    mid = e[(y[e[:, 0], 0] > 0) != (y[e[:, 1], 0] > 0)]
    fork = y[mid[np.argmin(y[mid].mean(1)[:, 2])]].mean(0)
    A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(y), len(y))).tocsr()
    A = A + A.T
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    low = y[:, 2] < fork[2] - 0.004
    b = e[low[e].all(1)]
    _, lab = connected_components(coo_matrix((np.ones(len(b)), (b[:, 0], b[:, 1])), (len(y), len(y))), False)
    side = np.clip(y[:, 0] / 0.03, -1, 1)
    for k in np.unique(lab[low]):
        side[lab == k] = np.sign(y[lab == k, 0].mean())
    free = ~low & (y[:, 2] < fork[2] + 0.10)
    for _ in range(300):  # from one leg to the other in even steps
        side[free] = (A @ side)[free]
    t = step(fork[2] + 0.07, fork[2] + 0.005, y[:, 2])
    for b in ("thigh_", "calf_", "foot_", "ball_"):
        l, r = W[:, n[b + "l"]].copy(), W[:, n[b + "r"]].copy()
        share = (1 - t) * l / np.maximum(l + r, 1e-9) + t * (1 + side) / 2
        W[:, n[b + "l"]], W[:, n[b + "r"]] = (l + r) * share, (l + r) * (1 - share)
    top = y[:, 2].max()  # what the belt holds stays with the hips
    t = 0.9 * step(top - 0.12, top - 0.02, y[:, 2])
    for s in "lr":
        move = W[:, n["thigh_" + s]] * t
        W[:, n["thigh_" + s]] -= move
        W[:, n["pelvis"]] += move
    away = np.linalg.norm((y - fork) * (1.0, 0.55, 0.8), axis=1)
    ease = np.maximum(np.clip(1.5 - 1.5 * away / reach, 0, 1), step(fork[2] - 0.14, fork[2] - 0.08, y[:, 2]) * step(top - 0.034, top - 0.074, y[:, 2]))
    for _ in range(it):  # and the hips bend in a round, not in a crease
        W = W + (A @ W - W) * (0.8 * ease)[:, None]
    return W


# how the thighs turn from the shape the clothes are made in to the way a Hunter stands (moves/stand.py): degrees, and the axis
STANCE = {"l": (17.6, (-0.74, 0.20, 0.64)), "r": (20.1, (-0.38, -0.07, -0.92))}


def legs_apart(d, B, names, gap=0.0055, long=0.34):
    """Trousers (as trousers() returns them, with their last weights) whose legs lie against each other when the Hunter stands, instead of inside each other. Returns the points."""
    x, F, W = np.array(d["x"], float), d["F"], np.asarray(d["W"], float)
    # small folds between the legs would catch on each other: smooth them
    hip = (B["thigh_l"][1] + B["thigh_r"][1]) / 2
    calm = step(0.085, 0.045, np.abs(x[:, 0])) * step(hip[2] - 0.36, hip[2] - 0.28, x[:, 2]) * step(hip[2] - 0.02, hip[2] - 0.07, x[:, 2])
    x = c.relax(x, F, 60, 0.6, hold=1 - calm)
    M, T = np.tile(np.eye(3), (len(names), 1, 1)), np.zeros((len(names), 3))
    for s, (a, ax) in STANCE.items():
        R = np.array(Matrix.Rotation(np.radians(a), 3, Vector(ax).normalized()))
        for b in ("thigh_", "calf_", "foot_", "ball_"):
            i, h = names.index(b + s), B["thigh_" + s][1]
            M[i], T[i] = R, h - R @ h
    Mx = np.einsum("nb,bij->nij", W, M)
    legs = W[:, [names.index(b + s) for s in "lr" for b in ("thigh_", "calf_", "foot_", "ball_")]]
    l, r = legs[:, :4].sum(1), legs[:, 4:].sum(1)
    sign = np.sign(l - r)
    y = np.einsum("nij,nj->ni", Mx, x) + W @ T
    top = y[(l > 0.2) & (r > 0.2)][:, 2].min()  # below this every point is on one leg
    z = np.linspace(top - long, top + 0.01, 36)
    near = lambda k, q: np.abs(y[:, 2] - q) < 0.008 if k is None else (np.abs(y[:, 2] - q) < 0.008) & (sign == k)
    mid = np.array([(y[near(1, q), 0].min() + y[near(-1, q), 0].max()) / 2 for q in z])
    mid = np.convolve(np.pad(mid, 4, mode="edge"), np.ones(9) / 9, "valid")
    A = c.neighbours(F, len(x))
    n = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    on = step(top + 0.03, top - 0.012, y[:, 2]) * step(top - long, top - long + 0.06, y[:, 2])
    deep = np.maximum((np.interp(y[:, 2], z, mid) - y[:, 0]) * sign + gap, 0) * on
    push = deep.copy()
    for _ in range(12):  # the cloth beside it follows
        push = np.maximum(A @ push / n * 0.97, deep)
    back = np.linalg.inv(Mx)
    return x + back[:, :, 0] * (push * sign)[:, None]


def armhole_seam(Q, arm, B, at=-0.004, r=0.088):
    """Distance to the seam between sleeve and body of a shirt (in the shape it was cut to), and the way round it. 9 where there is none."""
    d, way = np.full(len(Q), 9.0, np.float32), np.zeros(len(Q), np.float32)
    for s in "lr":
        p0, p1 = B["upperarm_" + s][1:3]
        ax = (p1 - p0) / np.linalg.norm(p1 - p0)
        e1 = np.array([0, 0, 1.0]) - ax * ax[2]
        e1 /= np.linalg.norm(e1)
        m = (arm > 0.12) & ((Q[:, 0] > 0) == (s == "l"))
        q = Q[m] - p0
        d[m] = np.abs(q @ ax - at)
        way[m] = np.arctan2(q @ np.cross(ax, e1), q @ e1) * r
    return d, way


def sleeve_weights(d, B, names, elbow=0.35):
    """Bone weights of a shirt (as shirt() returns it) whose short sleeves stay round the arm in every pose: towards its end a sleeve follows only the arm, and the forearm only a little."""
    n = {k: i for i, k in enumerate(names)}
    W = np.array(d["W"], float)
    for s in "lr":
        up, lo = n["upperarm_" + s], n["lowerarm_" + s]
        t = step(0.35, 0.70, fit.frac(d["rest"], B, "upperarm_" + s)) * (d["arm"] > 0.45) * ((d["rest"][:, 0] > 0) == (s == "l"))
        bend = W[:, lo] * (1 - (1 - elbow) * t)
        rest = 1 - W[:, up] - W[:, lo]
        other = np.ones(len(names), bool)
        other[[up, lo]] = False
        W[:, other] *= (1 - t)[:, None]
        W[:, lo] = bend
        W[:, up] = 1 - bend - rest * (1 - t)
    return W


def sleeves(m, arm, B, first=2):
    """Panels for the triangles of both sleeves, which open flat along their undersides. Returns the panel numbers (-1 on the body) and which stay joined."""
    lab = np.full(len(m), -1)
    for s, k0 in (("l", first), ("r", first + 3)):
        u0, u1 = B["upperarm_" + s][1:3]
        ax = (u1 - u0) / np.linalg.norm(u1 - u0)
        e1 = np.array([0.0, 0.0, 1.0]) - ax * ax[2]
        e1 /= np.linalg.norm(e1)
        an = np.degrees(np.arctan2((m - u0) @ np.cross(ax, e1), (m - u0) @ e1))
        lab = np.where((arm > 0.45) & ((m[:, 0] > 0) == (s == "l")), k0 + np.digitize(an, (-60, 60)), lab)
    return lab, [(first, first + 1), (first + 1, first + 2), (first + 3, first + 4), (first + 4, first + 5)]


def side_line(B):
    """The outside seam of trousers, as (heights, y)."""
    kn, hp, an = B["calf_l"][1], B["thigh_l"][1], B["foot_l"][1]
    return [an[2], kn[2], hp[2]], [an[1] + 0.004, kn[1] + 0.004, hp[1] + 0.004]


def across(t, side, least=0.05):
    """Distance along the cloth to a side seam given as (heights, y)."""
    d = t.P[:, 1] - np.interp(t.P[:, 2], *side)
    return np.abs(d) / np.sqrt(np.clip(1 - t.N[:, 1] ** 2, least, 1))


def shoe_pieces(d, B, bW, bx, paints, counts=(780, 300, 100), scales=(1.0, 0.55, 0.55)):
    """The game pieces of both shoes or boots. d = shoes(); paints for the upper, the sole and the heel. Also returns the detailed upper and the weights of each side."""
    out, uppers = [], {}
    foot, shin = B["foot_l"][1], B["calf_l"][1]
    import assemble as a
    for s in (1, -1):
        for kind, count in enumerate(counts):
            me = (d["kind"] == kind) & (d["side"] == s)
            x, F = c.compact(d["x"], d["F"][me[d["F"]].all(1)])[:2]
            y, T = a.lighter(x, F, count)
            m = y[T].mean(1)
            if kind == 0:
                h = a.hi(x, F)
                mid = np.interp(m[:, 2], [foot[2], shin[2]], [foot[0], shin[0]])
                lab = a.tidy((np.abs(m[:, 0]) > np.where(m[:, 2] < 0.10, foot[0] + 0.004, mid)).astype(int), T, 3, 20)
            else:
                T, lab = sew.flat_sides(y, T, open_top=True)
                h = a.hi(y, T)
            w = sew.blend(y, sew.nearest(bx, np.column_stack([y[:, :2], np.maximum(y[:, 2], 0.004)]), bW)[0], 0.03)
            out.append(a.Piece(f"shoe{kind}{s}", y, T, h, lab, paints[kind], scales[kind], W=w))
            if kind == 0:
                uppers[s] = x, F, y, T, w
    return out, uppers
