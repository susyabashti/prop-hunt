"""The Tinker's game pieces and how each one is painted."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import fit
import pbd
import sew
import shapes
import skel
import stuff as st
import where
from hunters.tinker import body as body_
from hunters.tinker import clothes as tc
from skinpaint import step

COBALT, CREAM, CANVAS, TAN, STRAP, SCARF, BRASS, STEEL = "#345585", "#dccfb4", "#7f7150", "#7c4825", "#4c2d1c", "#a8321c", "#b08a48", "#83868a"


SLEEVE = [(0.002, -0.004), (0.007, 0.0015), (0.004, 0.0055), (-0.010, 0.0068), (-0.028, 0.0066), (-0.038, 0.0050), (-0.0385, 0.0005)]
LEG = [(0.001, -0.0035), (0.0045, 0.0010), (0.002, 0.0042), (-0.014, 0.0050), (-0.034, 0.0048), (-0.0430, 0.0036), (-0.0435, 0.0004)]


def pocket(solid, C, th0, w, z0, z1, deep, nu=11, nv=9, square=0.0):
    """A leather pocket on the apron, from height z1 (mouth) down to z0. Returns its shape, and where tools stand in it."""
    us, vs = np.linspace(-1, 1, nu), np.linspace(0, 1, nv)
    d = np.array([np.sin(th0), -np.cos(th0), 0.0])
    side = np.array([np.cos(th0), np.sin(th0), 0.0])

    def on(u, z, lift):
        p = np.array([C[0], C[1], z]) + side * u * w / 2 + d * 0.5
        h, n, *_ = solid.ray_cast(Vector(p), Vector(-d))
        return np.array(h) + d * lift
    rows = []
    for v in vs:
        z = z1 + (z0 - z1) * v
        bulge = deep * (1 - 0.75 * v ** 1.6)
        rows.append([on(u, z + 0.004 * (1 - u * u) * (v == 0) * -1, bulge * (1 - np.abs(u) ** 4) * (1 - v ** 9) + 0.0022) for u in us])
    rows.insert(0, [on(u, z1 - 0.003, 0.0004) for u in us])  # the dark inside of the mouth
    V = np.array(rows).reshape(-1, 3)
    F = shapes.grid(nu, nv + 1, closed=False)[:, ::-1]
    n = c.normals(V, F)
    if (n @ d).mean() < 0:
        F = F[:, ::-1]

    def stand(u, lift):  # it leans the way the pocket does
        p = on(u, z1, deep * 0.55)
        up = p - on(u, z1 - 0.055, deep * 0.42)
        up /= np.linalg.norm(up)
        return p + up * lift, side, d, up
    return V, F, stand


def place(v, stand, tilt=0.0):
    """Stand a tool (drawn upright, X across, Y away from the wearer) in a pocket."""
    p, side, d, up = stand
    ca, sa = np.cos(tilt), np.sin(tilt)
    x, y, z = v[:, 0] * ca + v[:, 2] * sa, v[:, 1], -v[:, 0] * sa + v[:, 2] * ca
    return p + side * x[:, None] + d * y[:, None] + up * z[:, None]


def own(P, at):
    """Undo place(): where a point is on the tool itself."""
    p, side, d, up, tilt = at
    x, y, z = np.linalg.inv(np.stack([side, d, up], 1)) @ (P - p).T
    return np.stack([x * np.cos(tilt) - z * np.sin(tilt), y, x * np.sin(tilt) + z * np.cos(tilt)], 1).astype(np.float32)


def screwdriver(r=0.0125):
    handle = sew.lathe([(0.0006, 0.096), (0.0070, 0.0955), (r * 0.92, 0.088), (r, 0.074), (r * 0.98, 0.030), (r * 0.72, 0.014), (r * 0.80, 0.006), (r * 0.62, 0.000)], 10)
    steel = sew.lathe([(0.0062, 0.001), (0.0058, -0.012), (0.0034, -0.013), (0.0034, -0.032)], 7)
    return sew.merge((handle[0], handle[1][:, ::-1]), (steel[0], steel[1][:, ::-1]))


def spanner():
    """The open end of a big spanner and part of its handle."""
    t = np.radians(np.linspace(128, 412, 15))
    o = np.stack([0.0225 * np.cos(t), 0.0225 * np.sin(t)], 1)
    i = np.stack([0.0105 * np.cos(t), 0.0105 * np.sin(t) + 0.0015], 1)
    k = np.radians(15)
    turn = np.array([[np.cos(k), -np.sin(k)], [np.sin(k), np.cos(k)]])
    head = (np.concatenate([o, i]) @ turn.T) + (0, 0.082)
    n, h = len(t), 0.0042
    V = np.concatenate([np.column_stack([head[:, 0], np.full(2 * n, y), head[:, 1]]) for y in (-h, h)])
    q = np.arange(n - 1)
    F = [np.stack([q, q + 1, q + n + 1, q + n], 1), np.stack([q, q + 1, q + n + 1, q + n], 1)[:, ::-1] + 2 * n, np.stack([q, q + 2 * n, q + 2 * n + 1, q + 1], 1), np.stack([q + n, q + n + 1, q + 3 * n + 1, q + 3 * n], 1)]
    for e in (0, n - 1):
        f = np.array([[e, e + n, e + 3 * n, e + 2 * n]])
        F.append(f if e == 0 else f[:, ::-1])
    ribs = [(-0.0095, 0.064), (0.0095, 0.064), (0.0075, 0.030), (0.0075, -0.060), (-0.0075, -0.060), (-0.0075, 0.030)]
    b = np.array(ribs)[::-1]
    W = np.concatenate([np.column_stack([b[:, 0] * (0.8 if y else 1), np.full(6, y), b[:, 1]]) for y in (-0.0032, 0.0032)])
    j = np.arange(6)
    G = [np.stack([j, (j + 1) % 6, (j + 1) % 6 + 6, j + 6], 1), np.array([[0, 5, 4, 1], [1, 4, 3, 2]]), np.array([[0, 5, 4, 1], [1, 4, 3, 2]])[:, ::-1] + 6]
    V, F, _ = sew.merge((V, np.concatenate(F)), (W, np.concatenate(G)))
    n = c.normals(V, F)
    return V, F


def ruler():
    """A folding wooden rule, shut."""
    V, F = [], []
    b = np.array([(-0.0085, -0.05), (0.0085, -0.05), (0.0085, 0.052), (-0.0085, 0.052)])
    parts = []
    for y in (-0.0052, 0.0, 0.0052):
        z = 0.003 * (y != 0)
        v = np.concatenate([np.column_stack([b[:, 0], np.full(4, y + e), b[:, 1] - z]) for e in (-0.0021, 0.0021)])
        parts.append((v, np.array([[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]])))
    return sew.merge(*parts)


def windup_key():
    """The big brass key of a clockwork toy: a butterfly grip, a collar and a square socket. Drawn hanging, grip down."""
    th = np.linspace(0, 2 * np.pi, 15, endpoint=False)
    parts = []
    for s in (1, -1):
        r = 0.0185 * (1 + 0.16 * np.cos(th))
        P = np.stack([s * (0.0205 + r * np.cos(th)), 0 * th, -0.070 + 0.86 * r * np.sin(th)], 1)
        parts.append(shapes.tube(P[::s], 0.0038, 6, closed=True))
    v, f = sew.lathe([(0.0006, -0.079), (0.0058, -0.078), (0.0066, -0.066), (0.0052, -0.056), (0.0078, -0.050), (0.0078, -0.045), (0.0046, -0.041), (0.0046, -0.012), (0.0060, -0.010), (0.0060, 0.004), (0.0030, 0.005)], 9)
    parts.append((v, f))
    return sew.merge(*parts)


def cup(r=0.0265, deep=0.027):
    """One eye of the goggles, looking along +Z: a leather-lined brass cup. Returns the metal and the glass."""
    metal = sew.lathe([(r * 0.97, 0.000), (r * 1.02, 0.010), (r * 0.98, 0.017), (r * 1.10, 0.0175), (r * 1.12, 0.0215), (r * 1.10, deep), (r * 0.98, deep + 0.0012), (r * 0.90, deep - 0.0010), (r * 0.88, deep - 0.0050)], 20)
    glass = sew.lathe([(r * 0.885, deep - 0.0045), (r * 0.60, deep - 0.0024), (r * 0.02, deep - 0.0014)], 20)
    return metal, glass


def pieces():
    H, B = tc.stand()
    bx, bF, bW = c.surface(H, 1)
    waist, neck = tc.waist(B), B["neck_01"][1]
    shirt, trousers, apron, boots, gloves = (where.load("tinker", k) for k in ("shirt", "trousers", "apron", "boots", "gloves"))
    names = skel.weights()[1]
    C = apron["C"]
    CUT.update(waist=waist, neck=neck, C=C, B=B, top=float(apron["top"]))
    out = []
    edge_of = lambda d: cKDTree(d["x"][c.border(d["F"], len(d["x"])) > 0])
    soft = lambda x, r=0.04: sew.blend(x, sew.nearest(bx, x, bW)[0], r)

    def rigid(o, p):
        o.W = np.repeat(sew.nearest(bx, np.asarray(p, float)[None], bW)[0], len(o.x), 0)
        out.append(o)

    # ---- apron: one sheet of leather, cut where the belt hides it
    x, F = apron["x"], apron["F"]
    ha = a.hi(x, F, rest=apron["rest"], ridge=sew.ridges(x, F), u=(apron["u"] * apron["half"]).astype(np.float32), z=apron["z"].astype(np.float32), half=apron["half"].astype(np.float32))
    y, T = a.lighter(x, F, 1900)
    keep = step(waist - 0.10, waist - 0.01, y[:, 2])[:, None]
    wa = soft(y) * keep + hangs(y, trousers) * (1 - keep)
    lab = (y[T].mean(1)[:, 2] < waist).astype(int)
    out.append(a.Piece("apron", y, T, ha, a.tidy(lab, T), p_apron, 1.05, W=wa))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0040)
    out.append(a.Piece("apron edge", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_edge, 0.7, W=sew.nearest(y, v, wa)[0]))
    solid = c.bvh(x, F)
    front = pbd.Body(x, c.normals(x, F))

    def behind(p, m, reach=0.07):
        """Covered by the apron and well away from its edge."""
        d = edge_of(apron).query(p)[0]
        return np.array([d_ > 0.055 and solid.ray_cast(Vector(q), Vector(n_), reach)[0] is not None for q, n_, d_ in zip(p, m, d)])

    # ---- trousers, turned up once over the boots
    x, F = trousers["x"], trousers["F"]
    x, F, W, rest = c.compact(x, F[~(x[:, 2] < 0.158)[F].any(1)], trousers["W"], trousers["rest"])
    b = c.border(F, len(x)) > 0
    x[b & (x[:, 2] < 0.19), 2] = 0.158
    x = c.hem(x, F, 8)
    legs = x, F, W
    x, _ = fit.tuck(x, F, apron, 0.0035, 0.04)
    G = F[~sew.hidden(F,  (x[:, 2] > waist + 0.010) | behind(x, c.normals(x, F)))]
    x, G, W, rest = c.compact(x, G, W, rest)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G))
    y, T = a.lighter(x, G, 2700)
    m = y[T].mean(1)
    kn, hp, an = B["calf_l"][1], B["thigh_l"][1], B["foot_l"][1]
    SIDE[:] = [an[2], kn[2], hp[2]], [an[1] + 0.004, kn[1] + 0.004, hp[1] + 0.004]
    out.append(a.Piece("trousers", y, T, h, a.tidy((m[:, 0] < 0) * 2 + (m[:, 1] > np.interp(m[:, 2], *SIDE)), T), p_trousers, 0.95, W=sew.nearest(x, y, W)[0]))

    x, F, W = legs
    for s in "lr":
        shin = B["calf_" + s][1:3]
        v, f = sew.rolled(x[sew.loop(x, F, shin[1])], x[(x[:, 2] < 0.26) & ((x[:, 0] > 0) == (s == "l"))], shin, LEG, seed=0.4 if s == "l" else 3.0)
        T = a.tris(f)
        out.append(a.Piece("turn-up " + s, v, T, a.hi(v, f), (T.min(1) % 26 >= 13).astype(int), p_turnup, 0.8, [(0, 1)], W=sew.nearest(x, v, W)[0]))

    # ---- shirt
    x, F, arm = shirt["x"], shirt["F"], shirt["arm"]
    x, _ = fit.tuck(x, F, apron, 0.0035, 0.05, arm < 0.5)
    under = (x[:, 2] < waist + 0.004) & (arm < 0.4)
    G = F[~sew.hidden(F, under | (behind(x, c.normals(x, F)) & (arm < 0.4)))]
    sx, sF = x, F
    x, G, W, rest, arm = c.compact(x, G, shirt["W"], shirt["rest"], arm)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G), arm=arm)
    y, T = a.lighter(x, G, 2350)
    m = y[T].mean(1)
    ra, = sew.nearest(x, m, arm)
    lab = (m[:, 1] > neck[1] + 0.008).astype(int)
    for s, k0 in (("l", 2), ("r", 5)):  # a sleeve opens flat along its underside
        u0, u1 = B["upperarm_" + s][1], B["upperarm_" + s][2]
        ax = (u1 - u0) / np.linalg.norm(u1 - u0)
        e1 = np.array([0.0, 0.0, 1.0]) - ax * ax[2]
        an_ = np.degrees(np.arctan2((m - u0) @ np.cross(ax, e1 / np.linalg.norm(e1)), (m - u0) @ e1 / np.linalg.norm(e1)))
        lab = np.where((ra > 0.45) & ((m[:, 0] > 0) == (s == "l")), k0 + np.digitize(an_, (-60, 60)), lab)
    out.append(a.Piece("shirt", y, T, h, a.tidy(lab, T), p_shirt, 1.0, [(2, 3), (3, 4), (5, 6), (6, 7)], W=sew.nearest(x, y, W)[0]))
    for s in "lr":
        end = B["upperarm_" + s][2]
        v, f = sew.rolled(sx[sew.loop(sx, sF, end)], sx[(shirt["arm"] > 0.75) & ((sx[:, 0] > 0) == (s == "l"))], B["upperarm_" + s][1:3], SLEEVE, seed=1.0 if s == "l" else 2.4)
        T = a.tris(f)
        i = T.min(1) % 26
        out.append(a.Piece("roll " + s, v, T, a.hi(v, f), (i >= 13).astype(int), p_roll, 0.9, [(0, 1)], W=sew.nearest(sx, v, shirt["W"])[0]))

    # ---- tool belt over the apron
    ths = np.linspace(-np.pi, np.pi, 145)[:-1]
    around = np.concatenate([apron["x"], sx[shirt["arm"] < 0.3], trousers["x"]])
    r = tc.profile(around, C, waist, ths, near=0.022) + 0.0015
    for _ in range(3):
        r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
    ring = lambda t: np.interp(np.mod(np.asarray(t) + np.pi, 2 * np.pi) - np.pi, np.r_[ths, np.pi], np.r_[r, r[:1]])
    v, f, _ = shapes.belt(lambda t: (C, ring(t)), waist, w=0.046, t=0.0048, n=52)
    ang = np.arctan2(v[f].mean(1)[:, 0], v[f].mean(1)[:, 1] - C[1])
    out.append(a.Piece("belt", v, f, a.hi(v, f), np.tile(np.clip(((ang + np.pi) / (2 * np.pi / 3)).astype(int), 0, 2), 2), p_belt, 1.0, [(0, 1), (1, 2)], W=soft(v, 0.06)))
    on_belt = lambda t, lift: np.array([C[0] + (ring(t) + lift) * np.sin(t), C[1] - (ring(t) + lift) * np.cos(t), waist])
    v, f = sew.buckle()
    p = on_belt(0.0, 0.0045)
    rigid(sew.solid("buckle", v * (0.86, 1.04, 1) @ sew.frame((0, -1, 0)).T + p, f, p_brass, 1.2, None), p)

    # ---- the straps: from the bib over the shoulders, crossed on the back, down to the belt
    worn = pbd.Body(sx, c.normals(sx, sF))
    torso = sx[shirt["arm"] < 0.62]
    for s, k in (("l", 1), ("r", -1)):
        x0 = apron["x"][(apron["z"] > apron["z"].max() - 1e-6) & (np.abs(apron["u"] - 0.84 * k) < 0.012)].mean(0) - (0, 0.0035, 0.026)
        e = on_belt(np.pi - 0.42, 0.0)
        P, N = sew.taut(torso, k, x0, np.array([-k * abs(e[0]), e[1], waist + 0.012]), neck)
        m = worn.push(P, 0)[1]
        N = N + 0.8 * m * (P[:, 2:] > neck[2] - 0.06)  # lies flat on the slope of the shoulder
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        for _ in range(3):
            N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
        if k < 0:  # one strap passes over the other
            P = P + N * (0.0042 * np.exp(-((P[:, 0] / 0.035) ** 2)) * (P[:, 1] > neck[1] + 0.03))[:, None]
        v, f = sew.strap(P, N, 0.034, 0.0036)
        ws = soft(v, 0.05)
        out.append(a.Piece("strap " + s, v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_strap, 0.95, W=ws))
        if k > 0:
            j = np.argmin(np.abs(P[:, 2] - neck[2] + 0.075) + (P[:, 1] > neck[1]))
            v, f = sew.badge(0.0245)
            rigid(sew.solid("badge", v @ sew.frame(N[j]).T + P[j] + N[j] * 0.0042, f, p_star, 1.6, None), P[j])

    # ---- pockets and tools
    top = CUT["top"]
    v, f, slot = pocket(solid, C, 0.0, 0.112, top - 0.155, top - 0.052, 0.026)
    stand = soft(v, 0.05)
    out.append(a.Piece("bib pocket", v, f, a.hi(v, f, z=np.repeat(np.r_[-1.0, np.linspace(0, 1, 9)], 11).astype(np.float32), u=np.tile(np.linspace(-1, 1, 11), 10).astype(np.float32)), np.zeros(len(a.tris(f)), int), p_pocket, 1.05, W=stand))
    for name, make, paint, u, lift, tilt in (("driver", screwdriver, p_driver, -0.62, 0.004, 0.10), ("rule", ruler, p_ruler, 0.12, -0.012, -0.05), ("driver2", lambda: screwdriver(0.0095), p_driver, 0.62, -0.010, -0.12)):
        q = make()
        s_ = slot(u, lift)
        v = place(q[0], s_, tilt)
        o = sew.solid(name, v, sew.outward(v, q[1]), paint, 1.7 if name == "rule" else 1.0, None)
        o.paint = lambda t, paint=paint, at=(*s_, tilt): paint(t, own(t.P, at))
        rigid(o, s_[0])
    v, f, slot = pocket(solid, C, 0.0 - 0.62, 0.125, waist - 0.245, waist - 0.095, 0.020)
    k = step(waist - 0.10, waist - 0.01, v[:, 2])[:, None]
    out.append(a.Piece("hip pocket", v, f, a.hi(v, f, z=np.repeat(np.r_[-1.0, np.linspace(0, 1, 9)], 11).astype(np.float32), u=np.tile(np.linspace(-1, 1, 11), 10).astype(np.float32)), np.zeros(len(a.tris(f)), int), p_pocket, 1.05, W=soft(v) * k + hangs(v, trousers) * (1 - k)))
    v, f = spanner()
    s_ = slot(-0.15, -0.004)
    v = place(v, s_, 0.13)
    o = sew.solid("spanner", v, sew.outward(v, f), p_steel, 0.9, None)
    o.W = np.repeat(hangs(s_[0][None], trousers), len(o.x), 0)
    out.append(o)
    # the key hangs from the belt on her left
    q = windup_key()
    t0 = 1.28
    d, side = np.array([np.sin(t0), -np.cos(t0), 0]), np.array([np.cos(t0), np.sin(t0), 0])
    p = on_belt(t0, 0.0145) - (0, 0, 0.030)
    v = p + side * q[0][:, :1] + d * (q[0][:, 1:2] - 0.02 * 0) + np.array([0, 0, 1.0]) * q[0][:, 2:]
    o = sew.solid("key", v, sew.outward(v, q[1]), p_brass, 1.0, None)
    o.W = np.repeat(sew.nearest(bx, p[None], bW)[0], len(o.x), 0)
    out.append(o)
    L = np.linspace(0, 2 * np.pi, 13, endpoint=False)
    P = p + side * 0.0 + d * (0.0085 * np.cos(L) - 0.004)[:, None] + np.array([0, 0, 1.0]) * (0.017 + 0.030 * np.sin(L))[:, None]
    T_ = sew.along(np.concatenate([P[-1:], P, P[:1]]))[1:-1]
    v = np.concatenate([P + side * 0.007, P - side * 0.007])
    i = np.arange(13)
    f = np.stack([i, (i + 1) % 13, (i + 1) % 13 + 13, i + 13], 1)
    rigid(sew.solid("key loop", v, f, p_edge, 0.7, None), p)

    # ---- scarf, rolled and knotted in front
    body_worn = [c.bvh(bx, bF), c.bvh(sx, sF)]
    out += sew.scarf(np.array([0, neck[1] - 0.004, neck[2] + 0.007]), body_worn, [solid, body_worn[1]], soft, lambda p: sew.nearest(bx, np.asarray(p, float)[None], bW)[0], p_scarf, p_cloth)

    # ---- on her head: goggles pushed up on the hair, two hair ties, a pencil behind the ear
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    skull = c.bvh(bx, bF)
    lean = np.radians(24)  # the strap sits lower at the back
    e_y = np.array([0, np.cos(lean), -np.sin(lean)])
    o0 = eyes + (0, 0.085, 0.0615)

    def band(t_, lift):
        P, N = [], []
        for q in t_:
            d = np.array([np.sin(q), 0, 0]) - e_y * np.cos(q)
            h, m, *_ = skull.ray_cast(Vector(o0 + d * 0.25), Vector(-d))
            P.append(np.array(h) + d * lift), N.append(np.array(m))
        P, N = np.array(P), np.array(N)
        return P, N
    t_ = np.linspace(0.55, 2 * np.pi - 0.55, 40)
    P, N = band(t_, 0.0095)
    for _ in range(3):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    v, f = sew.strap(P, N, 0.021, 0.0028)
    out.append(a.Piece("goggle strap", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_strap, 0.9, bone="head"))
    front_, nf = band([0.0], 0.0)
    look = np.array([0, -np.cos(np.radians(38)), np.sin(np.radians(38))])
    for s, k in (("l", 1), ("r", -1)):
        d = look + np.array([k * 0.20, 0, 0])
        d /= np.linalg.norm(d)
        (v1, f1), (v2, f2) = cup()
        base = band([k * 0.42], 0.004)[0][0]
        base = np.array([k * 0.0335, base[1] - 0.004, base[2] + 0.002])
        M = sew.frame(d).T
        out.append(sew.solid("cup " + s, v1 @ M + base, f1, p_brass, 1.1, "head"))
        out.append(sew.solid("glass " + s, v2 @ M + base, f2, p_glass, 0.9, "head"))
        q = np.array([base + d * 0.020 - (k * 0.0265, 0, 0), front_[0] + look * 0.026 + (0, 0, 0.002)])
        if k > 0:
            left = q[0]
        else:
            P = np.linspace(left, q[0], 7) + look * (0.003 * (1 - np.linspace(-1, 1, 7) ** 2))[:, None]
            v, f = shapes.tube(P, 0.0030, 6)
            out.append(sew.solid("bridge", v, f, p_brass, 0.8, "head"))
    for s, k in (("l", 1), ("r", -1)):
        tie, puff = eyes + body_.TIE * (k, 1, 1), eyes + body_.PUFF * (k, 1, 1)
        d = (puff - tie) / np.linalg.norm(puff - tie)
        M = sew.frame(d)
        g = np.linspace(0, 2 * np.pi, 16, endpoint=False)
        P = tie + d * 0.004 + (np.stack([0.0255 * np.cos(g), 0.0255 * np.sin(g), 0.002 * np.sin(5 * g)], 1) @ M.T)
        v, f = shapes.tube(P, 0.0095 + 0.0016 * np.sin(5 * g + k), 6, closed=True)
        out.append(sew.solid("tie " + s, v, f, p_cloth, 0.9, "head"))

    # ---- lace-up boots
    for s in (1, -1):
        for kind, count in ((0, 800), (1, 300), (2, 100)):
            me = (boots["kind"] == kind) & (boots["side"] == s)
            x, F = c.compact(boots["x"], boots["F"][me[boots["F"]].all(1)])[:2]
            y, T = a.lighter(x, F, count)
            m = y[T].mean(1)
            foot, shin = B["foot_l"][1], B["calf_l"][1]
            if kind == 0:
                h = a.hi(x, F)
                mid_ = np.interp(m[:, 2], [foot[2], shin[2]], [foot[0], shin[0]])
                lab = a.tidy((np.abs(m[:, 0]) > np.where(m[:, 2] < 0.10, foot[0] + 0.004, mid_)).astype(int), T, 3, 20)
            else:
                T, lab = sew.flat_sides(y, T, open_top=True)
                h = a.hi(y, T)
            w = sew.blend(y, sew.nearest(bx, np.column_stack([y[:, :2], np.maximum(y[:, 2], 0.004)]), bW)[0], 0.03)
            out.append(a.Piece(f"boot{kind}{s}", y, T, h, lab, (p_boot, p_sole, p_heel)[kind], (1.0, 0.6, 0.6)[kind], W=w))
            if kind == 0:
                v, f = sew.rim(y, T, c.normals(y, T), 0.0050)
                out.append(a.Piece(f"boot rim{s}", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_edge, 0.7, W=sew.nearest(y, v, w)[0]))
                v, f = laces(c.bvh(x, F), s, foot)
                out.append(a.Piece(f"laces{s}", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_lace, 0.7, W=sew.nearest(y, v, w)[0]))

    # ---- gloves on their own sheet
    hand = [sew.glove(gloves, B, p_glove, 2400)]
    x, F = hand[0].x, hand[0].F
    v, f = sew.rim(x, F, c.normals(x, F), 0.0028)
    hand.append(a.Piece("glove rim", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), lambda t: p_edge(t, "#8f5a30"), 0.6, W=sew.nearest(x, v, hand[0].W)[0]))
    return H, B, out, hand


def laces(boot, s, foot, rows=6):
    """Crossed laces up the front of a boot, and a bow. s = 1 for the left foot."""
    cx = s * (foot[0] + 0.004)

    def on(x, z, lift=0.0014):  # the lacing runs along the instep: look at it from the front and above
        o, d = Vector((cx + x, -0.6 + 0.0, z + 0.40)), Vector((0, 0.78, -0.625))
        h, n, *_ = boot.ray_cast(o, d)
        if h is None:
            h, n = Vector((cx + x, foot[1], z)), Vector((0, -1, 0))
        return np.array(h) + np.array(n) * lift
    level = np.linspace(0.022, 0.150, rows + 1)
    parts = []
    for i in range(rows):
        for k in (1, -1):
            u = np.linspace(-1, 1, 4)
            P = np.array([on(k * 0.0165 * q, level[i] + (level[i + 1] - level[i]) * (q + 1) / 2, 0.0014 + (0.0022 if k > 0 else 0.0004) * (1 - q * q)) for q in u])
            parts.append(shapes.tube(P, 0.0016, 4))
    top = on(0, level[-1], 0.003)
    for k in (1, -1):
        t = np.linspace(0, np.pi, 8)
        P = top + np.stack([k * 0.030 * np.sin(t) ** 1.2, -0.004 - 0.010 * np.sin(t), -0.016 * np.sin(t) ** 2 + 0.006 * np.cos(t)], 1)
        parts.append(shapes.tube(P, 0.0016, 4))
        t = np.linspace(0, 1, 5)
        P = top + np.stack([k * (0.004 + 0.016 * t), -0.005 - 0.012 * np.sin(t * 2.2), -0.040 * t ** 1.3], 1)
        parts.append(shapes.tube(P, 0.0016, 4))
    v, f, _ = sew.merge(*parts)
    return v, f


def hangs(x, legs):
    """Bone weights for the lower half of the apron: it lies on the thighs and goes with them, and never bends at the knee."""
    n = {k: i for i, k in enumerate(skel.weights()[1])}
    W = sew.nearest(legs["x"], x, legs["W"])[0].copy()
    if len(x) > 24:
        W = sew.blend(x, W, 0.035)
    for s in "lr":
        for k in ("calf_", "foot_", "ball_"):
            W[:, n["thigh_" + s]] += W[:, n[k + s]]
            W[:, n[k + s]] = 0
    return W


# ---------------------------------------------------------------- how each piece is painted

def p_shirt(t):
    C, h, r = st.cotton(t, COBALT)
    rd, arm = t.get("ridge"), t.get("arm")
    x, y, z = t.P.T
    nk = CUT["neck"]
    C = st.mix(C, "#7c9cc6", np.clip(rd * 150, 0, 0.42))  # worn pale on the folds
    C = st.mix(C, "#1d3a66", np.clip(-rd * 110, 0, 0.30))
    C = st.mix(C, "#5c7fb0", 0.22 * step(0.0, 1.3, st.n_(t.Q, 7, 61, 4, 0.6)))
    fr = (t.N[:, 1] < 0) & (arm < 0.4)
    top = tc.collar_top(y, nk) - z
    near = (np.abs(x) < 0.12) & (top < 0.030)
    # the buttoned front, and a yoke across the shoulder blades with a pleat below it
    front = np.where(fr & ~near, np.abs(np.abs(x) - 0.0155), 9)
    yk = np.where((t.N[:, 1] > 0.2) & (arm < 0.40), np.abs(z - nk[2] + 0.105 + 0.10 * np.abs(x)), 9)
    pleat = np.where((t.N[:, 1] > 0.2) & (arm < 0.3) & (z < nk[2] - 0.105), np.abs(np.abs(x) - 0.018), 9) + 9 * step(nk[2] - 0.17, nk[2] - 0.24, z)
    k, g_ = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    for d, along in ((front, z), (yk, x)):
        for at in (0.0022, 0.0062):
            kk, gg = st.stitch(d, along, at, 0.0030, 0.0006)
            k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
    cut = np.maximum.reduce([step(0.0016, 0.0003, front), step(0.0016, 0.0003, yk), 0.7 * step(0.0030, 0.0003, pleat), 0.6 * step(0.0014, 0.0003, np.where(arm > 0.35, t.seam, 9))])
    C = st.shade(C, 1 - 0.35 * cut - 0.12 * g_)
    C = st.mix(C, "#a9ab9e", 0.60 * k)
    # a smear of machine oil
    C = st.mix(C, "#1b2233", 0.30 * step(0.75, 1.5, st.n_(t.Q, 21, 66, 4, 0.6)))
    return dict(color=C, rough=r, height=h - 0.0005 * cut - 0.0002 * g_ + 0.0001 * k + 0.0008 * near)


def p_roll(t):
    C, h, r = st.cotton(t, "#617da4")  # the paler inside of the cloth
    fold = st.n_(t.P * (1, 1, 1), 70, 71, 3)
    C = st.mix(C, "#8ea9cb", np.clip(0.20 + 0.25 * fold, 0, 0.5))
    k, g_ = st.stitch(t.hem, st.run(t.P) * 1.4, 0.0075, 0.0032, 0.0008)
    C = st.mix(st.shade(C, 1 - 0.12 * g_), "#c9bd9e", 0.7 * k)
    return dict(color=C, rough=r, height=h + 0.0007 * fold - 0.0002 * g_)


def p_turnup(t):
    C, h, r = st.cotton(t, "#968a68")
    fold = st.n_(t.P, 70, 72, 3)
    k, g_ = st.stitch(t.hem, st.run(t.P) * 1.4, 0.0060, 0.0036, 0.0008)
    C = st.mix(C, "#b5a985", np.clip(0.15 + 0.25 * fold, 0, 0.5))
    C = st.mix(st.shade(C, 1 - 0.12 * g_), "#cbbd98", 0.6 * k)
    C = st.mix(C, "#8d7c5c", 0.30 * step(-0.2, 1.2, st.n_(t.P, 26, 73, 3)))
    return dict(color=C, rough=r, height=h + 0.0006 * fold - 0.0002 * g_)


def across(t, side):
    """Distance along the cloth to the line where front and back are sewn together."""
    d = t.P[:, 1] - np.interp(t.P[:, 2], *side)
    return np.abs(d) / np.sqrt(np.clip(1 - t.N[:, 1] ** 2, 0.08, 1))


def p_trousers(t):
    """Cotton duck: a coarse, tight weave that fades on the folds and holds every stain."""
    x, y, z = t.Q.T
    rd = t.get("ridge")
    B, w = CUT["B"], CUT["waist"]
    knee = B["calf_l"][1][2]
    u = np.arctan2(np.abs(x) - 0.11, -y) * 0.09
    weave = np.sin(u * 2 * np.pi / 0.0011) * np.sin(z * 2 * np.pi / 0.0011)
    slub = st.n_(t.Q * (1, 1, 0.08), 800, 81, 2)
    big = st.n_(t.Q, 9, 82, 3)
    C = st.shade(st.base(t, CANVAS), 1 + 0.05 * slub + 0.06 * big)
    C = st.mix(C, "#a89a76", np.clip(0.10 + rd * 130, 0, 0.45))
    C = st.mix(C, "#554a33", np.clip(-rd * 110, 0, 0.35))
    h = 0.00005 * weave + 0.00005 * slub
    seam = np.minimum(across(t, SIDE), np.where(t.P[:, 2] > B["thigh_l"][1][2] - 0.06, np.abs(t.P[:, 0]), 9))
    ax = np.abs(t.P[:, 0])
    fr = t.N[:, 1] < 0.15
    cx = np.interp(t.P[:, 2], [0.1, knee, 0.9], [B["foot_l"][1][0], B["calf_l"][1][0], B["thigh_l"][1][0]])
    # doubled knees and a seat patch
    dx, dz = np.abs(ax - cx) - 0.064, np.abs(t.P[:, 2] - knee + 0.015) - 0.105
    d1 = np.where(fr, np.abs(np.maximum(dx, dz)), 9)
    in1 = fr & (np.maximum(dx, dz) < 0)
    # a tool pocket on the back of each leg
    dx2, dz2 = np.abs(ax - 0.090) - 0.052, np.abs(t.P[:, 2] - w + 0.150) - 0.068
    d2 = np.where(~fr, np.abs(np.maximum(dx2, dz2)), 9)
    in2 = ~fr & (np.maximum(dx2, dz2) < 0)
    k, g_ = st.stitch(seam, z, 0.0050, 0.0036, 0.0009)
    for d, inside in ((d1, in1), (d2, in2)):
        for at in (0.0028, 0.0078):
            kk, gg = st.stitch(np.where(inside, d, 9), u + z, at, 0.0036, 0.0009)
            k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
    cut = np.maximum.reduce([step(0.0016, 0.0003, seam), step(0.0014, 0.0002, d1), step(0.0014, 0.0002, d2)])
    C = st.shade(C, 1 - 0.40 * cut - 0.12 * g_)
    C = st.mix(C, "#cbbd98", 0.65 * k)
    C = st.mix(C, "#a89a76", 0.22 * in1 * step(-0.4, 1.0, st.n_(t.Q, 24, 83, 3)))
    h = h + 0.0010 * in1 + 0.0009 * in2 - 0.0005 * cut - 0.0002 * g_ + 0.0001 * k
    # oil and dust
    f1, _, rr = st.c_(t.Q, 22, 84)
    C = st.mix(C, "#2f2a22", 0.45 * step(0.20, 0.10, f1 + 0.05 * st.n_(t.Q, 120, 85, 2)) * (rr > 0.66))
    C = st.mix(C, "#9b8b6c", np.clip(step(0.40, 0.18, z) * (0.35 + 0.3 * st.n_(t.Q, 18, 86, 3)), 0, 0.45))
    return dict(color=C, rough=np.full(len(C), 0.90, np.float32), height=h)


def rivets(C, h, r, d, size=0.0042):
    """Small brass rivets where d (distance to the nearest one) is short. Returns colour, height, roughness and metal."""
    k = step(size, size - 0.0006, d)
    C = st.mix(C, BRASS, k)
    ring = step(size + 0.0022, size, d) * (1 - k)
    return st.shade(C, 1 - 0.35 * ring), h + 0.0012 * k * np.sqrt(np.clip(1 - (d / size) ** 2, 0, 1)) - 0.0003 * ring, r * (1 - k) + 0.36 * k, k * 0.95


def p_apron(t):
    u, z, half, rd = t.get("u"), t.get("z"), t.get("half"), t.get("ridge")
    w, top = CUT["waist"], CUT["top"]
    rub = 0.22 * step(0.0, 1.0, st.n_(t.Q, 10, 91, 3)) + np.clip(rd * 140, 0, 0.35) + 0.6 * step(0.006, 0.0, t.hem)
    C, h, r = st.leather(t, TAN, "#b98650", rub, 1.2, 0.56, 92, 0.8)
    low = step(w - 0.05, w - 0.35, z)
    C = st.mix(C, "#5a3219", 0.30 * step(0.1, 1.4, st.n_(t.Q, 6, 93, 4, 0.6) + 0.4 * low))
    # scratches from sharp things, drops of oil, two scorch marks
    q = np.stack([u + 0.25 * z, z - 0.25 * u], 1)
    s1 = np.abs(st.n_(np.stack([q[:, 0] * 60, q[:, 1] * 6, 0 * u], 1), 1, 94, 2))
    s2 = np.abs(st.n_(np.stack([u * 9 - z * 30, u * 40 + z * 9, 0 * u + 3], 1), 1, 95, 2))
    scr = (step(0.020, 0.004, s1) + step(0.016, 0.003, s2)) * step(0.1, 0.9, st.n_(t.Q, 20, 96, 2))
    C = st.mix(C, "#c79a66", 0.45 * np.clip(scr, 0, 1))
    f1, _, rr = st.c_(t.Q, 30, 97)
    drop = step(0.20 * rr, 0.10 * rr, f1 + 0.05 * st.n_(t.Q, 110, 98, 2)) * (rr > 0.80)
    C = st.mix(C, "#3a2114", 0.55 * drop)
    r = r - 0.16 * drop
    for cx, cz, a_ in ((0.10, w - 0.30, 0.016), (-0.05, w - 0.36, 0.011)):
        d = np.hypot(u - cx, z - cz) + 0.003 * st.n_(t.Q, 90, 99, 2)
        C = st.mix(C, "#1c120c", 0.8 * step(a_, a_ * 0.35, d))
    # a turned and double-stitched border
    along = np.where(np.abs(np.abs(u) - half) < 0.03, z, u)
    k, g_ = st.stitch(t.hem, along, 0.0070, 0.0040, 0.0008)
    k2, g2 = st.stitch(t.hem, along + 0.002, 0.0115, 0.0040, 0.0008)
    k, g_ = np.maximum(k, k2), np.maximum(g_, g2)
    C = st.mix(st.shade(C, 1 - 0.28 * g_), "#c9ab74", 0.75 * k)
    h = h - 0.0004 * g_ + 0.0003 * k + 0.0007 * step(0.0165, 0.0150, t.hem) - 0.0003 * np.clip(scr, 0, 1)
    d = np.min([np.hypot(np.abs(u) - 0.082, z - top + v) for v in (0.022, 0.036)], 0)
    C, h, r, m = rivets(C, h, r, d)
    return dict(color=C, rough=r, metal=m, height=h)


def p_edge(t, col="#5b3318"):
    C, h, r = st.leather(t, col, "#a8794a", 0.35, 0.6, 0.62, 5)
    return dict(color=C, rough=r, height=h)


def p_pocket(t):
    u, v = t.get("u"), t.get("z")
    C, h, r = st.leather(t, "#6d3d1e", "#a87646", 0.55 * step(0.10, 0.0, np.abs(v)) + 0.2 * step(0.2, 1.1, st.n_(t.P, 16, 101, 3)), 1.2, 0.52, 102, 0.8)
    inside = v < -0.12
    e = np.minimum((1 - np.abs(u)) * 0.056, np.where(v > 0, (1 - v) * 0.10, 9))
    along = np.where((1 - np.abs(u)) * 0.056 < (1 - v) * 0.10, v * 0.10, u * 0.056)
    k, g_ = st.stitch(np.where(inside, 9, e), along, 0.0040, 0.0040, 0.0008)
    k2, g2 = st.stitch(np.where(inside, 9, np.abs(v) * 0.10), u * 0.056, 0.0075, 0.0040, 0.0008)
    k, g_ = np.maximum(k, k2), np.maximum(g_, g2)
    C = st.mix(st.shade(C, 1 - 0.28 * g_), "#c9ab74", 0.75 * k)
    C = np.where(inside[:, None], C * 0.25, C).astype(np.float32)
    d = np.where(inside, 9, np.hypot((np.abs(u) - 0.87) * 0.056, (v - 0.07) * 0.10))
    C, h, r, m = rivets(C, h - 0.0004 * g_ + 0.0003 * k, r, d, 0.0036)
    return dict(color=C, rough=np.where(inside, 0.9, r).astype(np.float32), metal=m, height=h)


def p_strap(t):
    C, h, r = st.leather(t, STRAP, "#8f6340", 0.55 * step(0.004, 0.0, t.edge) + 0.15 * step(0.2, 1.2, st.n_(t.P, 30, 111, 3)), 1.0, 0.48, 112)
    k, g_ = st.stitch(t.edge, st.run(t.P) + t.P[:, 0], 0.0046, 0.0040, 0.0008)
    C = st.mix(st.shade(C, 1 - 0.28 * g_), "#b8955f", 0.75 * k)
    return dict(color=C, rough=r, height=h - 0.0004 * g_ + 0.0003 * k)


def p_belt(t):
    z = t.P[:, 2] - CUT["waist"]
    e = 0.023 - np.abs(z)
    C, h, r = st.leather(t, "#43261a", "#94683f", 0.7 * step(0.004, 0.0, e) + 0.15 * step(0.2, 1.2, st.n_(t.P, 26, 121, 3)), 1.0, 0.46, 122)
    th = np.arctan2(t.P[:, 0], -(t.P[:, 1] - CUT["C"][1])) * 0.17
    k, g_ = st.stitch(e, th, 0.0050, 0.0050, 0.0011)
    C = st.mix(st.shade(C, 1 - 0.3 * g_), "#c7a56e", 0.8 * k)
    # punched holes with brass eyelets on her left of the buckle
    d = np.min([np.hypot(th - q, z) for q in np.arange(0.052, 0.15, 0.022)], 0)
    hole = step(0.0024, 0.0018, d)
    C, h, r, m = rivets(C, h - 0.0004 * g_, r, d, 0.0044)
    return dict(color=np.where(hole[:, None] > 0.5, 0.012, C).astype(np.float32), rough=r, metal=m * (1 - hole), height=h - 0.0010 * hole)


def printed(t, U, V, rd=0):
    """Orange-red cotton with a small printed pattern of cogs and dots."""
    w = st.n_(t.Q, 900, 3, 2)
    C = st.shade(st.base(t, SCARF), 1 + 0.10 * st.n_(t.Q, 10, 2, 3) + 0.06 * w)
    C = st.mix(C, "#c65a3c", np.clip(0.18 + rd, 0, 0.5))
    P = 0.0165
    row = np.floor(V / P)
    u = np.mod(U / P + 0.5 * np.mod(row, 2), 1) - 0.5
    v = np.mod(V / P, 1) - 0.5
    d, an = np.hypot(u, v) * P, np.arctan2(v, u)
    cog = step(0.0004, -0.0002, np.abs(d - 0.0030) - 0.0010 - 0.0006 * np.sign(np.sin(8 * an)) * (d > 0.0030))
    C = st.mix(C, "#e6d9c2", 0.82 * cog * (0.85 + 0.15 * w))
    return C, 0.00005 * w, np.full(len(U), 0.86, np.float32)


def p_scarf(t):
    g, q = t.get("g"), t.get("th")
    th, an = np.arctan2(q[:, 1], q[:, 0]), np.arctan2(g[:, 1], g[:, 0])
    fold = 0.10 * np.sin(4 * an + 9 * th) + 0.06 * np.sin(7 * an - 14 * th + 1)
    C, h, r = printed(t, th * 0.085, an * 0.016 + 0.0025 * th, np.clip(fold * 1.6, -0.2, 0.3))
    deep = step(-0.04, -0.14, fold)
    C = st.shade(C, 1 - 0.28 * deep)
    return dict(color=C, rough=r, height=h + 0.0010 * np.sin(11 * an + 8 * th))


def p_cloth(t):
    C, h, r = printed(t, t.P[:, 0] + 0.4 * t.P[:, 1], t.P[:, 2] + 0.3 * t.P[:, 1])
    fold = np.sin(st.n_(t.P, 60, 131, 2) * 5)
    k, g_ = st.stitch(t.hem, st.run(t.P), 0.0030, 0.0030, 0.0006)
    return dict(color=st.shade(st.mix(C, "#e0a08a", 0.4 * k), 1 + 0.07 * fold), rough=r, height=h + 0.0008 * fold)


def p_brass(t):
    return st.metal(t, BRASS, "#4a3317", 0.28, 1, 0.55)


def p_star(t):
    return st.metal(t, "#b9924f", "#4a3317", 0.28, 2, 0.60)


def p_steel(t):
    r = st.metal(t, STEEL, "#3a3330", 0.34, 7, 0.55)
    return r


def p_glass(t):
    big = st.n_(t.P, 160, 141, 3)
    return dict(color=st.shade(st.base(t, "#16302f"), 1 + 0.10 * big), rough=np.clip(0.13 + 0.05 * big, 0.1, 0.3).astype(np.float32), height=np.zeros(len(t.P), np.float32))


def p_driver(t, own):
    steel = st.metal(t, STEEL, "#3a3330", 0.30, 8, 0.45)
    an = np.arctan2(own[:, 1], own[:, 0])
    grain = st.n_(own * (1, 1, 0.06), 700, 151, 3)
    C = st.shade(st.base(t, "#a5531f"), 1 + 0.16 * grain)
    C = st.mix(C, "#7d2a18", 0.75 * step(0.080, 0.082, own[:, 2]))  # a dipped, painted end
    k = (own[:, 2] < 0.0006)[:, None]
    flute = np.cos(an * 6) * step(0.026, 0.034, own[:, 2]) * step(0.080, 0.072, own[:, 2])
    return dict(color=np.where(k, steel["color"], C).astype(np.float32), rough=np.where(k[:, 0], steel["rough"], 0.42 + 0.08 * grain).astype(np.float32), metal=np.where(k[:, 0], steel["metal"], 0).astype(np.float32), height=np.where(k[:, 0], 0, 0.0009 * flute).astype(np.float32))


def p_ruler(t, own):
    x, y, z = own.T
    grain = st.n_(own * (1, 1, 0.05), 500, 161, 3)
    C = st.shade(st.base(t, "#c4a566"), 1 + 0.08 * grain)
    mm = np.mod(z / 0.0030, 1)
    n = np.floor(z / 0.0030)
    long = np.where(np.mod(n, 5) == 0, 0.0065, 0.0036)
    tick = step(0.18, 0.10, np.abs(mm - 0.5)) * (x + 0.0085 < long)
    C = st.mix(C, "#2a1d12", 0.85 * tick)
    cap = step(0.044, 0.0445, z)
    C = st.mix(C, BRASS, cap)
    return dict(color=C, rough=(0.45 - 0.1 * cap).astype(np.float32), metal=(0.95 * cap).astype(np.float32), height=0.0003 * cap)


def p_lace(t):
    w = np.sin((t.P[:, 2] + t.P[:, 0]) * 2 * np.pi / 0.0018)
    return dict(color=st.shade(st.base(t, "#b79a6a"), 1 + 0.12 * w), rough=np.full(len(w), 0.9, np.float32), height=0.0002 * w)


def p_boot(t):
    x, y, z = t.P.T
    B = CUT["B"]
    foot = B["foot_l"][1]
    ax = np.abs(x) - foot[0] - 0.004
    toe_y = -0.128
    toe = step(toe_y + 0.002, toe_y - 0.002, y - 0.9 * ax ** 2 * 14 * 0.6)
    scuff = np.clip(st.n_(t.P * (1, 0.4, 1), 60, 14, 3), 0, 1)
    v = z + 0.55 * y
    cr = np.exp(-((y + 0.095) / 0.022) ** 2) * step(0.03, 0.06, z)
    an = np.exp(-((z - 0.120) / 0.030) ** 2)
    w1, w2 = np.abs(st.n_(t.P * (0.5, 1.6, 1.0), 85, 15, 2)), np.abs(st.n_(t.P * (0.5, 0.6, 1.9), 60, 16, 2))
    crease = np.exp(-(w1 / 0.10) ** 2) * cr + np.exp(-(w2 / 0.10) ** 2) * an
    wear = 0.45 * toe * (0.3 + scuff) + 0.35 * step(0.055, 0.0, z) * scuff + 0.4 * step(0.004, 0.0, t.hem) + 0.25 * crease
    C, h, r = st.leather(t, "#54301f", "#9c7049", wear, 1.0, 0.46, 6)
    C = st.shade(C, 1 - 0.32 * crease)
    h = h - 0.0010 * crease
    # the lacing: two rows of eyelets on a facing, the tongue between them
    along = np.where(z > 0.125, z + 0.02, 0.145 - (y + 0.055 - (foot[1] - 0.05)) * -0.75)
    open_ = (t.N[:, 1] < 0.25) & (y < foot[1] + 0.01) & (y > -0.098) & (z > 0.060)
    tongue = open_ & (np.abs(ax) < 0.0085)
    slit = np.where(open_, np.abs(np.abs(ax) - 0.0085), 9)
    C = np.where(tongue[:, None], C * 0.72, C).astype(np.float32)
    lines = [np.where(np.abs(ax) > 0.0085, slit, 9), np.abs(y - 0.9 * ax ** 2 * 14 * 0.6 - toe_y) * np.where(z > 0.022, 1, 99), np.where(z > 0.1, t.seam, 9)]
    k, g_ = np.zeros(len(z), np.float32), np.zeros(len(z), np.float32)
    for d, s_ in zip(lines, (z - y, x, z)):
        for at in (0.0028, 0.0068):
            kk, gg = st.stitch(d, s_, at, 0.0042, 0.0009)
            k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
    k9, g9 = st.stitch(t.hem, st.run(t.P), 0.0055, 0.0042, 0.0009)
    k, g_ = np.maximum(k, k9), np.maximum(g_, g9)
    cut = np.maximum(step(0.0013, 0.0002, slit), step(0.0013, 0.0002, lines[1]))
    C = st.shade(C, 1 - 0.28 * g_ - 0.45 * cut)
    C = st.mix(C, "#b8955f", 0.75 * k)
    h = h - 0.0003 * g_ + 0.0003 * k - 0.0006 * cut + 0.0007 * toe * (z > 0.02) - 0.0012 * tongue
    dust = step(0.10, -0.01, z) * (0.35 + 0.35 * st.n_(t.P, 26, 18, 3))
    C = st.mix(C, "#a08a68", np.clip(dust, 0, 0.5))
    return dict(color=C, rough=np.clip(r + 0.30 * np.clip(dust, 0, 1), 0, 0.95), height=h)


def p_sole(t):
    C, h, r = st.leather(t, "#2b211b", "#8a7355", 0.4 * step(0.4, 1.0, np.abs(t.N[:, 2])), 1.0, 0.78, 8)
    side = np.abs(t.N[:, 2]) < 0.6
    tread = step(-0.2, 0.2, np.sin((t.P[:, 1] + 0.7 * np.abs(t.P[:, 0])) * 2 * np.pi / 0.014))
    return dict(color=st.mix(C, "#8f7a5c", 0.32), rough=r, height=h + np.where(side, 0.0004, 0.0018) * tread)


def p_heel(t):
    return p_sole(t)


def p_glove(t):
    r = st.work_glove(t, "#a0632f", "#cf9a5e", "#5d2f18")
    # darker leather sewn over the fingertips, and a band round the cuff
    al, q = t.get("along"), t.get("t")
    tip = step(1.62, 1.66, al)
    r["color"] = st.mix(r["color"], "#5f3219", 0.80 * tip)
    d = np.abs(q - 0.90) * 0.25
    k, g_ = st.stitch(d, t.get("lat") * 0.07 + t.P[:, 0], 0.0030, 0.0040, 0.0009)
    r["color"] = st.mix(st.shade(r["color"], 1 - 0.30 * g_ - 0.40 * step(0.0013, 0.0003, d)), "#e0c898", 0.8 * k)
    r["height"] = r["height"] - 0.0006 * step(0.0014, 0.0003, d) - 0.0003 * g_ + 0.0006 * (q < 0.90)
    return r


CUT, SIDE = {}, []


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, body, hand = pieces()
    return H, B, a.sheets(body=(body, res), gloves=(hand, res // 2))
