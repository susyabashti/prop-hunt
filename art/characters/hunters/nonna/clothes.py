"""Nonna's clothes: how each piece is cut and how it falls."""
import numpy as np
from scipy.spatial import cKDTree

import cloth as c
import fit
import pbd
import shapes
import skel
import where
from hunters.nonna import body as body_
from skinpaint import step

ORDER = [[["top"], ["skirt"], ["boots", "gloves", "stockings"]], [["apron"], ["shawl"]]]


def stand():
    H = body_.person()
    return H, skel.relaxed(H)


def waist(B):
    """Where the apron is tied."""
    return B["pelvis"][1][2] + 0.135


def profile(body, B, z, th, hull=False):
    """How far the body reaches out from its middle line at height z, in every direction."""
    C = np.array([0, B["pelvis"][1][1] - 0.004])
    q = body[(np.abs(body[:, 2] - z) < 0.012) & (np.abs(body[:, 0]) < 0.215)]
    a, r = np.arctan2(q[:, 0], -(q[:, 1] - C[1])), np.hypot(q[:, 0], q[:, 1] - C[1])
    out = np.array([np.max(r[np.abs((a - t + np.pi) % (2 * np.pi) - np.pi) < 0.16], initial=0.02) for t in th])
    if hull:  # cloth does not follow the hollows
        p = np.stack([out * np.sin(th), -out * np.cos(th)], 1)
        n = np.stack([np.sin(th), -np.cos(th)], 1)
        far = (p @ n.T).max(0)
        out = np.array([np.min(far / np.maximum(n @ k, 1e-3) + 1e3 * (n @ k < 0.15)) for k in n])
    return C, out


def top(H, B, body, bodies):
    """The upper half of a cotton house dress: round neck, short sleeves, a little loose above the waist."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    neck, w = B["neck_01"][1], waist(B)
    line = lambda p: neck[2] - 0.016 + 0.40 * (p[..., 1] - neck[1]) + 4.6 * np.clip(np.abs(p[..., 0]), 0, 0.09) ** 2  # a round neck that closes at the sides

    def keep(p, q):
        W = skel.weights()[0][q].mean(0)
        if p[2] > line(p):
            return False
        for s in "lr":
            if W[n["lowerarm_" + s]] > 0.30 or W[n["hand_" + s]] > 0.05 or (W[n["upperarm_" + s]] > 0.4 and fit.frac(p, B, "upperarm_" + s) > 0.80):
                return False
        return p[2] > w - 0.022 and abs(p[0]) < 0.30
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    arm = W[:, [n["upperarm_l"], n["upperarm_r"], n["lowerarm_l"], n["lowerarm_r"]]].sum(1)
    flat = c.relax(x, F, 60, 0.6)
    N = c.normals(flat, F)
    low = step(w + 0.09, w, x[:, 2]) * (1 - arm)
    ease = 0.010 + 0.014 * arm + 0.012 * (1 - arm) * step(neck[2] - 0.06, neck[2] - 0.20, x[:, 2]) * (1 - low)
    a_ = c.relax(flat + N * ease[:, None], F, 25, 0.6)
    y, F2 = c.even(c.clear(a_, body, 0.005), F, 5200, "top")
    x, W, arm = c.carry(a_, y, x, W, arm)
    F = F2
    b = c.border(F, len(x))
    collar = step(0.045, 0.020, line(x) - x[:, 2]) * (np.abs(x[:, 0]) < 0.11)
    cuff = b * (arm > 0.5)
    pin = np.clip(np.maximum.reduce([step(w + 0.012, w - 0.004, x[:, 2]) * (arm < 0.3), 0.85 * collar, 0.8 * cuff]), 0, 1)

    def longer(m, d):
        a = step(0.15, 0.19, np.abs(m[:, 0]))
        return 1 + 0.045 * np.abs(d[:, 2]) ** 2 + 0.02 * a * np.abs(d[:, 1]) + fit.lived(m, 0.07, 0.030, 11)
    z = pbd.drape(y, F, y, pin, bodies, scale=longer, steps=110, name="top", bend=0.10)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], arm[:, None], W], 1), F)
    z, y, pin, arm, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7], A[:, 8:]
    z = pbd.drape(z, F, y, pin, bodies, scale=longer, steps=50, name="top, fine", bend=0.05, self_gap=0.003)
    k = step(0.040, 0.018, line(z) - z[:, 2]) * (np.abs(z[:, 0]) < 0.12)
    k = np.maximum(k, 0.8 * step(0.030, 0.008, cKDTree(z[c.border(F, len(z)) > 0]).query(z)[0]) * (arm > 0.5))  # no flared sleeve ends
    z = c.relax(c.hem(z, F, 24), F, 20, 0.5, hold=1 - k)
    # the last centimetre of the sleeves curls up: cut it off
    near = cKDTree(y[c.border(F, len(z)) > 0]).query(y)[0] < 0.013
    z, F, W, y, arm = c.compact(z, F[~(near & (arm > 0.5))[F].any(1)], W, y, arm)
    z = c.hem(z, F, 16)
    return dict(x=z, F=F, W=W, rest=y, arm=arm)


def skirt(H, B, body, bodies, nu=216, nv=62):
    """Gathered at the waist, falling to the middle of the shin."""
    bx = c.surface(H, 1)[0]
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    w, low = waist(B), 0.355
    zs = np.linspace(w, low, nv)
    C, r0 = profile(bx, B, w, th, hull=True)
    most, rows = r0 + 0.009, []
    rng = np.random.default_rng(4)
    ph = rng.uniform(0, 2 * np.pi, 3)
    wave = 0.55 * np.sin(17 * th + ph[0]) + 0.35 * np.sin(23 * th + ph[1]) + 0.30 * np.sin(11 * th + ph[2])
    for i, z in enumerate(zs):
        t = (w - z) / (w - low)
        if z > B["pelvis"][1][2] - 0.12:
            _, r = profile(bx, B, z, th, hull=True)
            most = np.maximum(most, r + 0.012 * min(1, t * 8))
        for _ in range(3):
            most = (np.roll(most, 1) + 2 * most + np.roll(most, -1)) / 4
        r = most + 0.062 * t ** 1.1 + 0.013 * wave * np.clip(t * 5, 0, 1) * (0.55 + 0.45 * t)
        rows.append(np.stack([r * np.sin(th), C[1] - r * np.cos(th), np.full(nu, z)], 1))
    P = np.concatenate(rows)
    F = shapes.grid(nu, nv)[:, ::-1]
    q = np.repeat(np.linspace(0, 1, nv), nu)
    pin = step(0.030, 0.004, q)
    longer = lambda m, d: 1 + 0.05 * (1 - d[:, 2] ** 2) + fit.lived(m, 0.10, 0.02, 21)
    m = int((zs > B["pelvis"][1][2] - 0.16).sum()) * nu
    under = P[:m] - 0.012 * np.stack([np.sin(np.tile(th, m // nu)), -np.cos(np.tile(th, m // nu)), np.zeros(m)], 1)  # a petticoat: no hollow behind
    under = pbd.Body(under, c.normals(under, F[F.max(1) < m]))
    x = pbd.drape(P, F, P, pin, [*bodies, under], gap=0.006, scale=longer, steps=120, iters=12, bend=0.10, self_gap=0.006, name="skirt")
    return dict(x=x, F=F, rest=P, q=q, theta=np.tile(th, nv), C=C, r=r0, w=w)


def apron(H, B, body, bodies, nu=110, nv=50):
    """A linen apron tied over the skirt."""
    s = where.load("nonna", "skirt")
    n = int((s["q"] == 0).sum())
    X = s["x"].reshape(-1, n, 3)
    C, w = s["C"], float(s["w"])
    half = np.radians(82)
    th = np.linspace(-half, half, nu)
    rows = []
    zs = np.linspace(w + 0.006, 0.475, nv)
    R = np.hypot(X[..., 0], X[..., 1] - C[1])
    ang = np.mod(np.arctan2(X[..., 0], -(X[..., 1] - C[1])), 2 * np.pi)
    grid_t = np.linspace(-np.pi, np.pi, 181)
    prof = []
    for a, r, z in zip(ang, R, X[..., 2]):
        k = np.argsort(np.where(a > np.pi, a - 2 * np.pi, a))
        a_ = np.where(a > np.pi, a - 2 * np.pi, a)[k]
        v = np.interp(grid_t, a_, r[k], period=2 * np.pi)
        v = np.array([v[max(0, i - 6):i + 7].max() for i in range(len(v))])  # lies on the tops of the folds
        for _ in range(8):
            v = (np.roll(v, 1) + 2 * v + np.roll(v, -1)) / 4
        prof.append(v)
    prof, pz = np.array(prof), X[..., 2].mean(1)
    for i, z in enumerate(zs):
        k = np.interp(-z, -pz, np.arange(len(pz)))
        a, f = int(k), k - int(k)
        r = np.interp(th, grid_t, prof[a] * (1 - f) + prof[min(a + 1, len(prof) - 1)] * f)
        t = i / (nv - 1)
        r = r + 0.007 + 0.004 * t * np.sin(9 * th + 0.7) * np.clip(t * 4, 0, 1)
        g = th * (1 - 0.03 * t)
        rows.append(np.stack([C[0] + r * np.sin(g), C[1] - r * np.cos(g), np.full(nu, z)], 1))
    P = np.concatenate(rows)
    F = shapes.grid(nu, nv, closed=False)[:, ::-1]
    q = np.repeat(np.linspace(0, 1, nv), nu)
    pin = step(0.035, 0.004, q)
    under = pbd.Body(s["x"], c.normals(s["x"], s["F"]))
    longer = lambda m, d: 1 + 0.012 * np.abs(d[:, 0]) + fit.lived(m, 0.09, 0.022, 31)
    x = pbd.drape(P, F, P, pin, [under], gap=0.0055, scale=longer, steps=110, iters=12, bend=0.16, self_gap=0.005, name="apron")
    return dict(x=x, F=F, rest=P, q=q, u=np.tile(np.linspace(-1, 1, nu), nv), theta=np.tile(th, nv))


def shawl(H, B, body, bodies, nu=170, nv=42, end=184, wide=0.10, hold=1.0, upto=0.60, drop=0.028, back=0.135, flat=0.30, neck=0.086, cap=0.025):
    """A knitted wool shawl: a wide triangle round the shoulders, crossed on the chest and held by a brass star."""
    n = B["neck_01"][1]
    t_ = where.load("nonna", "top")
    under = [*bodies, pbd.Body(t_["x"], c.normals(t_["x"], t_["F"]))]
    s = np.linspace(-1, 1, nu)  # from the right front end round the nape to the left front end
    a = np.abs(s)
    turn = np.radians(np.interp(a, [0, 0.35, 0.62, 0.85, 1], [0, 70, 108, 146, end])) * np.sign(s)  # 0 at the nape
    front = step(0.55, 1.0, a)
    rx, ry = neck + (0.078 - neck) * front, 0.066 + 0.045 * front
    path = np.stack([rx * np.sin(turn), n[1] + 0.012 + ry * np.cos(turn), n[2] + 0.028 - 0.030 * step(0.25, 0.6, a) - 0.115 * front], 1)
    path[:, 1] -= 0.035 * front
    solid = c.bvh(t_["x"], t_["F"]), c.bvh(*c.surface(H, 1)[:2])

    def over(p):  # how high the shoulder is at this place
        if abs(p[0]) < 0.060 or not -0.075 < p[1] - n[1] < 0.095:
            return -9
        return max((h[0].z for h in (k.ray_cast((p[0], p[1], n[2] + 0.055), (0, 0, -1)) for k in solid) if h[0]), default=-9)
    for i in np.flatnonzero((a > 0.12) & (a < 0.70)):
        path[i, 2] = np.clip(over(path[i]) + 0.009, path[i, 2] - drop, path[i, 2] + 0.03)
    for i in np.flatnonzero(a > 0.80):  # and the ends lie on the chest
        h = solid[0].ray_cast((path[i, 0], -1, path[i, 2]), (0, 1, 0))[0]
        path[i, 1] = h.y - 0.011 - (0.009 if s[i] > 0 else 0) if h else path[i, 1]
    for _ in range(10):
        path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
    L = 0.255 + back * np.clip(1 - a / 0.42, 0, 1) ** 1.1 - 0.060 * front
    out = np.stack([np.sin(turn), np.cos(turn), 0 * s], 1)
    out[:, 0] = np.where(front > 0.5, np.sign(s) * np.maximum(np.abs(out[:, 0]), wide), out[:, 0])
    fall = (flat + (0.88 - flat) * front + 0.25 * step(0.35, 0.10, a))[:, None]  # nearly flat over the shoulders, steep in front
    rows = []
    for q in np.linspace(0, 1, nv):
        d = (q * L)[:, None]
        roll = 0.012 * np.sin(np.pi * np.clip(q * 6, 0, 1))
        rows.append(path + out * (0.004 + roll + d * np.sqrt(1 - fall ** 2)) + np.array([0, 0, -1]) * d * fall)
    P = np.concatenate(rows)
    F = shapes.grid(nu, nv, closed=False)
    q, S = np.repeat(np.linspace(0, 1, nv), nu), np.tile(s, nv)
    pin = np.maximum(hold * step(0.10, 0.02, q) * step(upto + 0.10, upto - 0.10, np.abs(S)), 1.0 * step(0.93, 0.98, np.abs(S)) * step(0.10, 0.03, q))
    longer = lambda m, d: 1 + 0.02 * np.abs(d[:, 0]) + fit.lived(m, 0.08, 0.03, 41)
    up = np.array([max(over(p) + 0.009 - p[2], 0) for p in P]).reshape(nv, nu)  # it starts on top of the shoulders, not in them
    for _ in range(6):
        up = np.maximum(up, (np.roll(up, 1, 0) + np.roll(up, -1, 0) + np.roll(up, 1, 1) + np.roll(up, -1, 1)) / 4)
    start = P + up.reshape(-1, 1) * (0, 0, 1)
    out_ = np.zeros(len(P))
    for i in np.flatnonzero(np.abs(S) > 0.62):  # and in front of the chest
        h = solid[0].ray_cast((start[i, 0], -1, start[i, 2]), (0, 1, 0))[0]
        out_[i] = max(start[i, 1] - h.y + 0.012 + (0.010 if S[i] > 0 else 0), 0) if h else 0
    out_ = out_.reshape(nv, nu)
    for _ in range(6):
        m = out_.copy()
        m[1:-1, 1:-1] = np.maximum(m[1:-1, 1:-1], (out_[:-2, 1:-1] + out_[2:, 1:-1] + out_[1:-1, :-2] + out_[1:-1, 2:]) / 4)
        out_ = m
    start = start - out_.reshape(-1, 1) * (0, 1, 0)
    x = pbd.drape(start, F, P, pin, under, gap=0.0065, scale=longer, steps=130, iters=12, bend=0.20, self_gap=0.0075, name="shawl", gravity=1.3)
    # wool is limp: press the edge that stands up beside the neck down onto the shoulder
    high = np.array([min(over(p), 9) for p in x])
    level = step(0.085, 0.045, np.abs(x[:, 1] - n[1] - 0.005))  # not down the back or the chest
    press = np.where(high > 0, np.clip(x[:, 2] - high - 0.010, 0, cap), 0) * step(0.50, 0.15, q) * level
    press = press.reshape(nv, nu)
    for _ in range(12):
        press[1:-1, 1:-1] = (press[1:-1, 1:-1] * 4 + press[:-2, 1:-1] + press[2:, 1:-1] + press[1:-1, :-2] + press[1:-1, 2:]) / 8
        press[0] = press[1]
    x = c.hem(x - press.reshape(-1, 1) * (0, 0, 1), F, 40)
    x = c.relax(x, F, 14, 0.5, hold=1 - step(0.6, 0.2, q))
    for tree in solid:
        x = c.clear(x, tree, 0.006)
    x = c.hem(x, F, 12)
    return dict(x=c.relax(x, F, 2, 0.5), F=F, rest=P, q=q, s=S, L=np.tile(L, nv))


def boots(H, B, body, bodies):
    P, F, K, S = [], [], [], []
    m = 0
    b = c.surface(H, 1)[0]
    for s in "lr":
        for kind, (v, f) in enumerate(shapes.rubber_boot(s, b, tall=0.300)):
            P.append(v), F.append(f + m), K.append(np.full(len(v), kind)), S.append(np.full(len(v), 1 if s == "l" else -1))
            m += len(v)
    return dict(x=np.concatenate(P), F=np.concatenate(F), kind=np.concatenate(K), side=np.concatenate(S))


def stockings(H, B, body, bodies):
    """Thick wool stockings between the boots and the hem."""
    x, F, W = c.surface(H, 1, lambda p, q: 0.262 < p[2] < 0.56 and abs(p[0]) < 0.24)
    x, F, W = c.compact(x, F, W)
    y = c.relax(x, F, 4, 0.5)
    return dict(x=y + c.normals(y, F) * 0.0030, F=F, W=W, rest=y)


def gloves(H, B, body, bodies):
    """Rubber washing-up gloves that reach half way up the forearm."""
    return fit.gloves(H, B, thick=0.0018, loose=0.0085, start=0.50, full=(0.92, 0.52))
