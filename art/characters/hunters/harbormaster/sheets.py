"""The Harbormaster's game pieces and how each one is painted."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import pbd
import sew
import shapes
import skel
import stuff as st
import where
from hunters.harbormaster import clothes as hc
from skinpaint import step

Y = np.array([0, 1.0, 0])
CREAM, YELLOW, NAVY, SCARF, ROPE, BRASS, RUBBER = "#d9ccb0", "#c9921c", "#2b3a55", "#a8321c", "#a98a5c", "#b08a48", "#2e3338"


def lantern():
    """A small storm lantern, hanging from its handle at (0, 0, 0). Returns the brass and the glass."""
    tank = sew.lathe([(0.001, -0.178), (0.034, -0.178), (0.037, -0.172), (0.037, -0.152), (0.034, -0.146), (0.022, -0.142), (0.022, -0.134), (0.0285, -0.133), (0.0285, -0.129), (0.020, -0.128)], 14)
    top = sew.lathe([(0.020, -0.072), (0.0270, -0.071), (0.0275, -0.067), (0.020, -0.062), (0.0165, -0.050), (0.0215, -0.049), (0.0215, -0.045), (0.010, -0.036), (0.001, -0.034)], 14)
    parts = [tank, top]
    for s in (1, -1):  # the tubes at the sides
        P = st.smooth([(s * 0.034, 0, -0.158), (s * 0.044, 0, -0.146), (s * 0.044, 0, -0.100), (s * 0.043, 0, -0.064), (s * 0.034, 0, -0.050), (s * 0.018, 0, -0.054)], 2)
        parts.append(shapes.tube(P[::s], 0.0040, 6, up=Y))
    for z in (-0.112, -0.090):  # wires round the glass
        t = np.linspace(0, 2 * np.pi, 16, endpoint=False)
        parts.append(shapes.tube(np.stack([0.0305 * np.cos(t), 0.0305 * np.sin(t), np.full(16, z)], 1), 0.0011, 4, closed=True))
    t = np.linspace(0, np.pi, 13)
    parts.append(shapes.tube(np.stack([0.044 * np.cos(t), 0 * t, -0.060 + 0.060 * np.sin(t)], 1), 0.0016, 5, up=Y))
    v, f, _ = sew.merge(*parts)
    glass = sew.lathe([(0.0205, -0.130), (0.0265, -0.118), (0.0285, -0.103), (0.0265, -0.086), (0.0195, -0.071)], 14)
    return (v, f), glass


def cord(P, r, k=7, closed=False, turns=60.0, name="rope", paint=None, fine=5, up=None, parts=4):
    """A laid rope along P: a smooth tube for the game, and the three strands on its detailed surface. turns = strands per metre."""
    def make(P, k, bumps):
        v, f = shapes.tube(P, r, k, closed=closed, up=up)
        n = len(P)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        an, s = np.tile(np.linspace(0, 2 * np.pi, k, endpoint=False), n), np.repeat(L, k)
        ph = 3 * an + 2 * np.pi * turns * s
        if bumps:
            ce = np.repeat(P, k, 0)
            v = ce + (v - ce) * (0.86 + 0.20 * np.abs(np.cos(ph / 2)) ** 0.7)[:, None]
        return v, f, ph
    m = len(P)
    if closed:
        Q = np.concatenate([P, P[:1]])
        t = np.linspace(0, m, m * fine + 1)[:-1]
    else:
        Q, t = P, np.linspace(0, m - 1, (m - 1) * fine + 1)
    hP = np.stack([np.interp(t, np.arange(len(Q)), Q[:, j]) for j in range(3)], 1)
    hv, hf, ph = make(hP, 24, True)
    v, f, _ = make(P, k, False)
    T = a.tris(f)
    lab, glue = sew.slit(T, k, m, parts)
    return a.Piece(name, v, T, a.hi(hv, hf, ph=np.stack([np.cos(ph), np.sin(ph)], 1).astype(np.float32)), lab, paint or p_rope, 0.75, glue)


def clip():
    """A brass brace clip: an open frame with rounded edges and a bar across, through which the webbing shows."""
    P = [(sew.rounded(0.054, 0.037, 0.008, 3), 0.0), (sew.rounded(0.056, 0.039, 0.009, 3), 0.0016), (sew.rounded(0.053, 0.036, 0.008, 3), 0.0034), (sew.rounded(0.045, 0.028, 0.005, 3), 0.0034), (sew.rounded(0.042, 0.025, 0.004, 3), 0.0016), (sew.rounded(0.042, 0.025, 0.004, 3), -0.0010)]
    V = np.concatenate([np.column_stack([p, np.full(len(p), z)]) for p, z in P])
    bar = shapes.tube(np.array([(-0.022, 0.0015, 0.0016), (0.0, 0.0015, 0.0030), (0.022, 0.0015, 0.0016)]), 0.0024, 6, up=Y)
    return sew.merge((V, shapes.grid(len(P[0][0]), len(P))), bar)[:2]


def pieces():
    H, B = hc.stand()
    bx, bF, bW = c.surface(H, 1)
    waist, neck = hc.waist(B), B["neck_01"][1]
    jumper, oil, boots, gloves, hat = (where.load("harbormaster", k) for k in ("jumper", "oilskins", "boots", "gloves", "hat"))
    C = np.array([0, B["pelvis"][1][1] - 0.004])
    CUT.update(waist=waist, neck=neck, C=C, B=B)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    out = []
    soft = lambda x, r=0.04: sew.blend(x, sew.nearest(bx, x, bW)[0], r)
    weight = lambda p: sew.nearest(bx, np.asarray(p, float)[None], bW)[0]

    def rigid(o, p):
        o.W = np.repeat(weight(p), len(o.x), 0)
        out.append(o)

    # ---- oilskins
    x, F, W, rest = oil["x"], oil["F"], oil["W"], oil["rest"]
    b = c.border(F, len(x)) > 0
    x = c.hem(x, F, 14)
    solid = c.bvh(x, F)
    top = b & (x[:, 2] > waist)
    CUT["rim"] = cKDTree(x[top])
    h = a.hi(x, F, rest=rest, ridge=sew.ridges(x, F))
    y, T = a.lighter(x, F, 4300)
    m = y[T].mean(1)
    kn, hp, an = B["calf_l"][1], B["thigh_l"][1], B["foot_l"][1]
    SIDE[:] = [an[2], kn[2], hp[2], neck[2]], [an[1] + 0.004, kn[1] + 0.004, hp[1] + 0.004, neck[1] + 0.012]
    lab = (m[:, 0] < 0) * 2 + (m[:, 1] > np.interp(m[:, 2], *SIDE))
    lab = np.where(m[:, 2] > waist, 4 + (m[:, 1] > np.interp(m[:, 2], *SIDE)), lab)
    wo = sew.nearest(x, y, W)[0]
    out.append(a.Piece("oilskins", y, T, h, a.tidy(lab, T), p_oil, 0.90, W=wo))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0055)
    out.append(a.Piece("oilskin edge", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_oiledge, 0.6, W=sew.nearest(y, v, wo)[0]))
    ox, oF = x, F

    # ---- jumper: nothing of it is needed under the oilskins
    x, F, arm = jumper["x"], jumper["F"], jumper["arm"]
    deep = (arm < 0.45) & (x[:, 2] < hc.bib_top(x, neck, waist) - 0.055)
    G = F[~deep[F].all(1)]
    x, G, W, rest, arm, cuff = c.compact(x, G, jumper["W"], jumper["rest"], arm, jumper["cuff"])
    G = c.largest(G, len(x))
    k = np.unique(G)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G), arm=arm, cuff=cuff)
    y, T = a.lighter(x, G, 3300)
    m = y[T].mean(1)
    ra, = sew.nearest(x[k], m, arm[k])
    lab = (m[:, 1] > neck[1] + 0.008).astype(int)
    for s, k0 in (("l", 2), ("r", 4)):  # a sleeve opens flat along its underside
        u0, u1 = B["upperarm_" + s][1], B["lowerarm_" + s][2]
        ax = (u1 - u0) / np.linalg.norm(u1 - u0)
        lab = np.where((ra > 0.45) & ((m[:, 0] > 0) == (s == "l")), k0 + ((m - u0) @ np.cross(ax, (0, 1, 0)) * (1 if s == "l" else -1) > 0), lab)
    wj = sew.nearest(x[k], y, W[k])[0]
    out.append(a.Piece("jumper", y, T, h, a.tidy(lab, T), p_knit, 1.0, W=wj))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0060)
    f = f[(v[f].mean(1)[:, 2] > waist + 0.02) | (np.abs(v[f].mean(1)[:, 0]) > 0.30)]
    out.append(a.Piece("jumper edge", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_wool, 0.6, W=sew.nearest(y, v, wj)[0]))
    jx, jF, jarm = jumper["x"], jumper["F"], jumper["arm"]

    # ---- a roll of ribbed knit round the neck
    th = np.linspace(0, 2 * np.pi, 160, endpoint=False)

    # ---- braces: from the bib over the shoulders, crossed on the back
    worn, knit = pbd.Body(jx, c.normals(jx, jF)), c.bvh(jx, jF)
    torso = jx[jarm < 0.62]
    rimx = ox[top]
    for s, k in (("l", 1), ("r", -1)):
        fr, bk = rimx[rimx[:, 1] < neck[1]], rimx[rimx[:, 1] > neck[1]]
        p0 = fr[np.abs(fr[:, 0] - k * 0.108).argmin()] - (0, 0.0045, 0.020)
        p1 = bk[np.abs(bk[:, 0] + k * 0.085).argmin()] + (0, 0.0045, -0.020)
        P, N = sew.taut(torso, k, p0, p1, neck, wide=0.108)
        for _ in range(3):  # soft wool fills most of the hollow under it
            near = np.array([knit.find_nearest(Vector(p))[0] for p in P])
            d = P - near
            L = np.linalg.norm(d, axis=1, keepdims=True)
            free = step(0.015, 0.060, P[:, 2] - np.where(P[:, 1] < neck[1], p0[2], p1[2]))[:, None]
            P = P + free * (near + d / L * np.where(L > 0.007, 0.007 + 0.45 * (L - 0.007), L) - P)
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        for j in np.nonzero(P[:, 2] < np.where(P[:, 1] < neck[1], p0[2], p1[2]) + 0.045)[0]:  # the ends lie on the oilskin
            q, n_ = (np.array(o) for o in solid.find_nearest(Vector(P[j]))[:2])
            on = P[j, 2] < (p0 if P[j, 1] < neck[1] else p1)[2] + 0.018
            P[j] = q + n_ * 0.0040 if on else P[j] + n_ * max(0, 0.0055 - (P[j] - q) @ n_)
        q = worn.push(P, 0)[1]
        N = N + 0.8 * q * (P[:, 2:] > neck[2] - 0.06)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        for _ in range(3):
            N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
        if k < 0:
            P = P + N * (0.0040 * np.exp(-((P[:, 0] / 0.040) ** 2)) * (P[:, 1] > neck[1] + 0.03))[:, None]
        v, f = sew.strap(P, N, 0.038, 0.0030)
        out.append(a.Piece("brace " + s, v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_brace, 0.95, W=sew.blend(v, sew.nearest(jx, v, jumper["W"])[0], 0.03)))
        v, f = clip()
        d = N[2]
        rigid(sew.solid("clip " + s, v @ sew.frame(d).T + P[2] + d * 0.0030, f, p_brass, 1.1, None), P[2])
        if k > 0:  # the star is pinned on the bib, on his left
            o = np.array([0.078, -1.0, p0[2] - 0.070])
            hit, n_, *_ = solid.ray_cast(Vector(o), Vector((0, 1, 0)))
            n_ = np.array(n_) * (-1 if n_[1] > 0 else 1)
            v, f = sew.badge(0.0265)
            rigid(sew.solid("badge", v @ sew.frame(n_).T + np.array(hit) + n_ * 0.0012, f, p_star, 1.6, None), hit)

    # ---- rope round the waist, twice, with a knot and two ends
    ths = np.linspace(-np.pi, np.pi, 145)[:-1]
    def girth(z):
        q = ox[np.abs(ox[:, 2] - z) < 0.016]
        an_, r = np.arctan2(q[:, 0], -(q[:, 1] - C[1])), np.hypot(q[:, 0], q[:, 1] - C[1])
        r = np.array([r[np.abs((an_ - t + np.pi) % (2 * np.pi) - np.pi) < 0.10].max() for t in ths])
        for _ in range(4):
            r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
        return r
    rr, r1 = 0.0078, girth(waist)
    on = lambda t, z, lift: np.stack([(np.interp(np.mod(t + np.pi, 2 * np.pi) - np.pi, np.r_[ths, np.pi], np.r_[r1, r1[:1]]) + lift) * np.sin(t), C[1] - (np.interp(np.mod(t + np.pi, 2 * np.pi) - np.pi, np.r_[ths, np.pi], np.r_[r1, r1[:1]]) + lift) * np.cos(t), waist + z], -1)
    t = np.linspace(0, 2 * np.pi, 56, endpoint=False)
    t0 = -0.42  # the knot sits right of the middle
    for i, (z, w_) in enumerate(((0.0085, 1.0), (-0.0085, 2.3))):
        P = on(t + t0, z + 0.0018 * np.sin(2 * t + w_), rr * 0.80)
        o = cord(P, rr, closed=True, name=f"rope{i}", parts=5)
        o.W = soft(o.x, 0.06)
        out.append(o)
    k0 = on(np.array([t0]), np.array([0.0]), rr * 2.0)[0]
    d = np.array([np.sin(t0), -np.cos(t0), 0])
    side = np.array([np.cos(t0), np.sin(t0), 0])
    q = np.linspace(0, 2 * np.pi, 26, endpoint=False)
    for i, turn in enumerate((0.55, -0.55)):  # the knot: two loops through each other
        P = np.stack([0.019 * np.cos(q), 0.0165 * np.sin(q)], 1) @ np.array([[np.cos(turn), np.sin(turn)], [-np.sin(turn), np.cos(turn)]])
        P = k0 + side * P[:, :1] + np.array([0, 0, 1.0]) * P[:, 1:] + d * (0.0030 + 0.0060 * np.cos(2 * q + i * np.pi))[:, None]
        o = cord(P, rr * 0.92, closed=True, name=f"knot{i}", parts=2, up=d)
        o.W = np.repeat(weight(k0), len(o.x), 0)
        out.append(o)
    names = skel.weights()[1]
    for i, (dx, long) in enumerate(((0.030, 0.215), (-0.022, 0.165))):
        u = np.linspace(0, 1, 11)
        P = k0 + side * (dx * u ** 0.7 + 0.005 * np.sin(4 * u + i))[:, None] - np.array([0, 0, 1.0]) * (long * u + 0.006)[:, None]
        for j, p in enumerate(P):  # it hangs down in front of the cloth
            hit = solid.ray_cast(Vector(p + d * 0.3), Vector(-d))[0]
            if hit is not None:
                P[j] = p + d * max((np.array(hit) - p) @ d + rr * (1.05 if j else 1.6), -0.02)
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        r_ = np.full(11, rr * 0.92)
        o = cord(P, rr * 0.92, name=f"end{i}", parts=1, up=d)
        o.W = soft(o.x, 0.06)
        out.append(o)
        v, f = sew.lathe([(0.0008, -0.017), (0.0085, -0.017), (0.0098, -0.010), (0.0082, 0.002), (0.0070, 0.004)], 9)  # whipped so that it does not fray
        o = sew.solid(f"whip{i}", v + P[-1], f, p_whip, 0.9, None)
        o.W = np.repeat(weight(P[-1]), len(o.x), 0)
        out.append(o)

    # ---- the lantern hangs from the rope on his left
    t1 = 1.85
    d, side = np.array([np.sin(t1), -np.cos(t1), 0]), np.array([np.cos(t1), np.sin(t1), 0])
    (v1, f1), (v2, f2) = lantern()
    hook = on(np.array([t1]), np.array([-0.020]), rr * 1.2)[0]
    low = hook - (0, 0, 0.16)
    hit = solid.ray_cast(Vector(low + d * 0.4), Vector(-d))[0]
    lean = max((np.array(hit) - low) @ d + 0.046 if hit is not None else 0.046, 0.020)  # clear of the leg
    out_ = d * max(lean, 0.030)
    M = np.stack([side, d, np.array([0, 0, 1.0])])
    for name, v, f, paint in (("lantern", v1, f1, p_lantern), ("lantern glass", v2, f2, p_glow)):
        w = v @ M + hook + out_ * np.clip(-v[:, 2:] / 0.06, 0, 1)
        o = sew.solid(name, w, sew.outward(w, f), paint, 1.2, None)
        o.W = np.repeat(weight(hook), len(o.x), 0)
        out.append(o)
    L = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    P = hook + d * (0.002 + 0.010 * np.cos(L))[:, None] + np.array([0, 0, 1.0]) * (0.018 + 0.026 * np.sin(L))[:, None]
    v, f = shapes.tube(P, 0.0026, 5, closed=True)
    o = sew.solid("lantern loop", v, f, p_whip, 0.8, None)
    o.W = np.repeat(weight(hook), len(o.x), 0)
    out.append(o)

    # ---- a striped neckerchief
    skin = [c.bvh(bx, bF), c.bvh(jx, jF)]
    out += sew.scarf(np.array([0, neck[1] - 0.010, neck[2] + 0.016]), skin, [solid, skin[1]], soft, weight, p_scarf, p_tail, drop=0.050, fat=1.18, tails=((0.040, 0.120), (-0.030, 0.095)), knot=0.16, rings=54, round_=11)

    # ---- the knitted hat
    x, F = hat["x"], hat["F"]
    h = a.hi(x, F, kind=hat["kind"].astype(np.float32), t=hat["t"].astype(np.float32), th=np.stack([np.cos(hat["theta"]), np.sin(hat["theta"])], 1).astype(np.float32))
    y, T = a.lighter(x, F, 1250)
    m = y[T].mean(1)
    kd, up = sew.nearest(x, m, hat["kind"].astype(float), hat["t"].astype(float))
    side_ = (m[:, 0] < 0).astype(int)
    out.append(a.Piece("hat", y, T, h, a.tidy(np.where(kd < 0.5, side_, 2 + side_), T, 3, 10), p_hat, 1.0, bone="head"))

    # ---- rubber boots
    for s in (1, -1):
        for kind, count in ((0, 620), (1, 330), (2, 100)):
            me = (boots["kind"] == kind) & (boots["side"] == s)
            x, F = c.compact(boots["x"], boots["F"][me[boots["F"]].all(1)])[:2]
            if kind == 0:  # the shaft is inside the trousers
                x, F = c.compact(x, F[~(x[:, 2] > 0.165)[F].all(1)])[:2]
            y, T = a.lighter(x, F, count)
            m = y[T].mean(1)
            foot = B["foot_l"][1]
            if kind == 0:
                h = a.hi(x, F)
                lab = a.tidy((np.abs(m[:, 0]) > foot[0] + 0.004).astype(int), T, 3, 20)
            else:
                T, lab = sew.flat_sides(y, T, open_top=True)
                h = a.hi(y, T)
            w = sew.blend(y, sew.nearest(bx, np.column_stack([y[:, :2], np.maximum(y[:, 2], 0.004)]), bW)[0], 0.03)
            out.append(a.Piece(f"boot{kind}{s}", y, T, h, lab, (p_boot, p_sole, p_sole)[kind], (0.9, 0.6, 0.6)[kind], W=w))

    # ---- gloves on their own sheet
    hand = [sew.glove(gloves, B, p_glove, 2400)]
    x, F = hand[0].x, hand[0].F
    v, f = sew.rim(x, F, c.normals(x, F), 0.0030)
    hand.append(a.Piece("glove rim", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_gloverim, 0.6, W=sew.nearest(x, v, hand[0].W)[0]))
    return H, B, out, hand


# ---------------------------------------------------------------- how each piece is painted

def cables(U, V, P=0.058, turn=0.068):
    """A cable pattern: ropes of knit that twist, between pairs of ribs on a purl ground. Returns height (0 to 1) and where the ropes are."""
    u = np.mod(U / P + 0.5, 1) - 0.5
    w = 0.145 * np.sin(2 * np.pi * V / turn)
    over = np.cos(2 * np.pi * V / turn) > 0  # which strand lies on top
    s1, s2 = (np.sqrt(np.clip(1 - ((u - q) / 0.125) ** 2, 0, 1)) for q in (w, -w))
    front = np.where(over, s1, s2)
    back = np.where(over, s2, s1)
    rope = np.maximum(front, 0.62 * back)
    rib = np.sqrt(np.clip(1 - ((np.abs(u) - 0.375) / 0.050) ** 2, 0, 1)) * 0.60
    return np.maximum(rope, rib), np.maximum(rope, rib) > 0.12


ELL = np.linspace(-np.pi, np.pi, 721)
ARC = np.r_[0, np.cumsum(np.hypot(np.diff(0.205 * np.sin(ELL)), np.diff(0.150 * np.cos(ELL))))]
ARC = ARC - ARC[360]


def on_jumper(t):
    """Where a texel is on the knitted pieces: across and along the front, the back or a sleeve."""
    B, C, Q = CUT["B"], CUT["C"], t.Q
    arm = t.get("arm")
    U = np.interp(np.arctan2(Q[:, 0] / 0.205, -(Q[:, 1] - CUT["neck"][1]) / 0.150), ELL, ARC)
    V = Q[:, 2].copy()
    for s in "lr":
        m = (arm > 0.45) & ((Q[:, 0] > 0) == (s == "l"))
        p0, p1, p2 = B["upperarm_" + s][1], B["upperarm_" + s][2], B["lowerarm_" + s][2]
        a1, a2 = (p1 - p0) / np.linalg.norm(p1 - p0), (p2 - p1) / np.linalg.norm(p2 - p1)
        L1 = np.linalg.norm(p1 - p0)
        q = Q[m]
        k = step(L1 - 0.07, L1 + 0.07, (q - p0) @ a1)[:, None]
        ax = a1 * (1 - k) + a2 * k
        ax /= np.linalg.norm(ax, axis=1, keepdims=True)
        mid = np.where(((q - p0) @ a1)[:, None] < L1, p0 + a1 * ((q - p0) @ a1)[:, None], p1 + a2 * ((q - p1) @ a2)[:, None])
        d = q - mid
        e1 = np.array([0, 0, 1.0]) - ax * ax[:, 2:]
        e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
        U[m] = np.arctan2((d * np.cross(ax, e1)).sum(1), (d * e1).sum(1)) * 0.0646  # seven cables round a sleeve
        V[m] = -np.where((q - p0) @ a1 < L1, (q - p0) @ a1, L1 + (q - p1) @ a2)
    return U.astype(np.float32), V.astype(np.float32), arm


def wool(t, col, y, seedy=3):
    fluff, big = st.n_(t.Q, 1100, seedy, 2), st.n_(t.Q, 12, seedy + 2, 3)
    C = st.shade(st.base(t, col), 1 + 0.05 * big + 0.07 * fluff)
    return st.shade(C, 0.80 + 0.20 * step(0.0, 0.55, y)), 0.0001 * fluff


def p_knit(t):
    U, V, arm = on_jumper(t)
    rd, cuff = t.get("ridge"), t.get("cuff")
    top = hc.collar_top(t.Q[:, 1], CUT["neck"]) - t.Q[:, 2]
    high, on = cables(U, V)
    y, row, col = st.knit(U, V, 0.0058, 0.0050)
    purl = 0.5 + 0.5 * np.sin(2 * np.pi * V / 0.0050 + np.pi * np.floor(U / 0.0058))
    ribs = np.abs(np.sin(np.pi * U / 0.0115)) ** 0.6
    edge = np.maximum(step(0.45, 0.60, cuff), ((top < 0.052) & (arm < 0.45)) * 1.0)
    relief = np.where(on, 0.45 + 0.55 * y, 0.45 * purl)
    C, h = wool(t, CREAM, relief)
    C = st.shade(C, 1 - 0.16 * (1 - high) * (1 - edge) - 0.18 * (1 - ribs) * edge)
    h = h + (0.0030 * high + 0.0008 * relief) * (1 - edge) + (0.0022 * ribs + 0.0005 * y) * edge
    C = st.mix(C, "#efe6d2", np.clip(rd * 60 + 0.10 * high, 0, 0.28))
    # grey at the cuffs and elbows from years of work, a tar smudge
    dirt = np.clip(0.50 * step(0.35, 1.0, cuff) + 0.25 * step(0.2, 1.4, st.n_(t.Q, 9, 21, 4, 0.6)), 0, 1)
    C = st.mix(C, "#8d8068", 0.45 * dirt)
    f1, _, rr = st.c_(t.Q, 16, 22)
    C = st.mix(C, "#3a3026", 0.45 * step(0.16, 0.08, f1 + 0.05 * st.n_(t.Q, 120, 23, 2)) * (rr > 0.85))
    seam = np.where(arm > 0.2, t.seam, 9)
    return dict(color=C, rough=np.full(len(C), 0.95, np.float32), height=h - 0.0015 * step(0.0035, 0.0, seam))


def p_wool(t):
    C, h = wool(t, "#cdbf9f", 0.5 + 0.5 * np.sin(st.run(t.P) * 2 * np.pi / 0.006))
    return dict(color=C, rough=np.full(len(C), 0.95, np.float32), height=h)


def p_oil(t):
    """Yellow oilskin: cloth under a smooth, slightly sticky coat that cracks and dulls where it bends."""
    x, y, z = t.P.T
    rd, B, w = t.get("ridge"), CUT["B"], CUT["waist"]
    knee = B["calf_l"][1][2]
    big, mid, fine = st.n_(t.Q, 8, 31, 4, 0.6), st.n_(t.Q, 45, 32, 3), st.n_(t.Q, 420, 33, 2)
    C = st.shade(st.base(t, YELLOW), 1 + 0.06 * big + 0.03 * mid)
    C = st.mix(C, "#dfb354", np.clip(rd * 110, 0, 0.40))  # rubbed pale on the folds
    C = st.mix(C, "#8f6212", np.clip(-rd * 90, 0, 0.35))
    f1, f2, _ = st.c_(t.Q, 150, 34)
    crack = step(0.05, 0.0, f2 - f1) * np.clip(rd * 160 + 0.25 * mid, 0, 1)
    C = st.mix(C, "#7d5a1c", 0.55 * crack)
    h = 0.00006 * fine + 0.00012 * mid - 0.00015 * crack
    r = 0.40 + 0.10 * np.clip(big, -0.5, 1) + 0.16 * np.clip(rd * 110, 0, 1) + 0.05 * mid
    # welded and stitched seams: outer and inner leg, middle of the bib, a wide hem at the top
    out_ = np.abs(y - np.interp(z, *SIDE)) / np.sqrt(np.clip(1 - t.N[:, 1] ** 2, 0.08, 1))
    mids = np.where((z > B["thigh_l"][1][2] - 0.06) & ((z < w) | (t.N[:, 1] > 0)), np.abs(x), 9)
    rim = CUT["rim"].query(t.P, workers=4)[0].astype(np.float32)
    seam = np.minimum(out_, mids)
    k, g_ = np.zeros(len(z), np.float32), np.zeros(len(z), np.float32)
    lines = [(seam, z, 0.0050), (seam, z + 0.002, 0.0110), (rim, st.run(t.P), 0.0270)]
    # a chest pocket with a flap, patches on the knees
    fr = t.N[:, 1] < 0.15
    top = CUT["neck"][2] - 0.150
    ax = np.abs(x)
    cx = np.interp(z, [0.1, knee, 0.9], [B["foot_l"][1][0], B["calf_l"][1][0], B["thigh_l"][1][0]])
    boxes = [(np.where(fr & (z > w), np.maximum(np.abs(x + 0.012) - 0.062, np.abs(z - top + 0.128) - 0.058), 9), 1), (np.where(fr, np.maximum(np.abs(ax - cx) - 0.074, np.abs(z - knee + 0.01) - 0.115), 9), 1)]
    raised, flap = np.zeros(len(z), np.float32), np.zeros(len(z), np.float32)
    for d, _ in boxes:
        lines += [(np.where(d < 0, -d, 9), x + z, 0.0035), (np.where(d < 0, -d, 9), x + z, 0.0085)]
        raised = np.maximum(raised, step(0.0004, -0.0006, d))
        seam = np.minimum(seam, np.abs(d))
    fd = np.where(fr & (z > w), np.maximum(np.abs(x + 0.012) - 0.066, np.abs(z - top + 0.088) - 0.021), 9)
    flap = step(0.0004, -0.0006, fd)
    lines.append((np.where(fd < 0, -fd, 9), x + z, 0.0040))
    for d, along, at in lines:
        kk, gg = st.stitch(d, along, at, 0.0040, 0.0009)
        k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
    cut = np.maximum(step(0.0016, 0.0003, np.minimum(seam, np.abs(fd))), step(0.0014, 0.0003, np.abs(rim - 0.030)))
    C = st.mix(st.shade(C, 1 - 0.36 * cut - 0.14 * g_), "#e8dcc0", 0.70 * k)
    h = h + 0.0011 * raised + 0.0012 * flap + 0.0011 * step(0.0302, 0.0292, rim) - 0.0005 * cut - 0.0002 * g_ + 0.0001 * k
    m = np.zeros(len(z), np.float32)
    # a brass press stud on the flap
    d = np.hypot(x + 0.012, z - top + 0.099) + 9 * (~(fr & (z > w)))
    s_ = step(0.0068, 0.0060, d)
    C, m, r = st.mix(C, BRASS, s_), 0.95 * s_, r * (1 - s_) + 0.32 * s_
    h = h + 0.0016 * s_ * np.sqrt(np.clip(1 - (d / 0.0068) ** 2, 0, 1))
    # tar, salt and mud
    f1, _, rr = st.c_(t.Q, 20, 35)
    tar = step(0.18, 0.09, f1 + 0.05 * st.n_(t.Q, 120, 36, 2)) * (rr > 0.76) * (s_ < 0.1)
    C = st.mix(C, "#2c2318", 0.60 * tar)
    C = st.mix(C, "#6e5321", 0.28 * step(0.1, 1.4, st.n_(t.Q, 6, 37, 4, 0.6)))
    mud = np.clip(step(0.42, 0.10, z) * (0.40 + 0.45 * st.n_(t.Q, 20, 38, 4, 0.6)), 0, 0.62)
    C = st.mix(C, "#7a6447", mud)
    salt = np.clip(np.exp(-((z - 0.47 - 0.03 * big) / 0.018) ** 2) * (0.3 + 0.5 * mid), 0, 0.35)
    C = st.mix(C, "#d9d0bb", salt)
    return dict(color=C, rough=np.clip(r + 0.35 * mud + 0.3 * salt, 0.25, 0.95).astype(np.float32), metal=m, height=h)


def p_oiledge(t):
    C = st.mix(st.base(t, "#8c6a2a"), YELLOW, 0.4 + 0.3 * st.n_(t.P, 60, 41, 3))
    return dict(color=C, rough=np.full(len(C), 0.62, np.float32), height=np.zeros(len(C), np.float32))


def p_brace(t):
    """Wide elastic webbing, navy with a thin cream line along each side."""
    s = st.run(t.P) + t.P[:, 2]
    w = np.sin(s * 2 * np.pi / 0.0022)
    C = st.shade(st.base(t, "#2a3446"), 1 + 0.10 * w + 0.08 * st.n_(t.P, 24, 45, 3))
    C = st.mix(C, "#c8bb9c", 0.80 * step(0.0014, 0.0008, np.abs(t.edge - 0.0070)))
    C = st.mix(C, "#6f7480", 0.45 * step(0.003, 0.0, t.edge))
    return dict(color=C, rough=np.full(len(C), 0.88, np.float32), height=0.00018 * w)


def p_rope(t):
    """Manila rope: three strands laid together, hairy and pale where it rubs."""
    q = t.get("ph")
    ph = np.arctan2(q[:, 1], q[:, 0])
    y = np.abs(np.cos(ph / 2)) ** 0.7
    yarn = np.sin(5 * ph + st.n_(t.P, 300, 51, 2))
    hair = st.n_(t.P, 1200, 52, 2)
    C = st.shade(st.base(t, ROPE), 1 + 0.10 * yarn * y + 0.10 * hair + 0.10 * st.n_(t.P, 20, 53, 3))
    C = st.mix(C, "#5a4426", 0.75 * step(0.55, 0.0, y))
    C = st.mix(C, "#cdb485", 0.25 * step(0.8, 1.0, y))
    return dict(color=C, rough=np.full(len(C), 0.92, np.float32), height=0.0004 * yarn * y + 0.0001 * hair)


def p_whip(t):
    w = np.sin(t.P[:, 2] * 2 * np.pi / 0.0021)
    return dict(color=st.shade(st.base(t, "#3a2f24"), 1 + 0.22 * w), rough=np.full(len(w), 0.80, np.float32), height=0.0002 * w)


def p_brass(t):
    return st.metal(t, BRASS, "#4a3317", 0.30, 1, 0.55)


def p_star(t):
    return st.metal(t, "#b9924f", "#4a3317", 0.28, 2, 0.60)


def p_lantern(t):
    r = st.metal(t, "#a8803f", "#33281a", 0.34, 3, 0.80)
    green = np.clip(st.n_(t.P, 90, 61, 3), 0, 1)
    r["color"] = st.mix(r["color"], "#5d7a66", 0.30 * green * step(0.6, 0.2, np.abs(t.N[:, 2])))
    return r


def p_glow(t):
    """Smoked amber glass."""
    z = t.P[:, 2]
    soot = step(0.2, 1.0, (z - z.min()) / max(np.ptp(z), 1e-6) + 0.25 * st.n_(t.P, 90, 62, 3))
    C = st.mix(st.base(t, "#b8782a"), "#3a2a1a", 0.55 * soot)
    return dict(color=C, rough=(0.14 + 0.25 * soot).astype(np.float32), height=np.zeros(len(z), np.float32))


def red(t, U, V, s):
    """Soft red cotton with a pair of cream stripes. s = distance from the middle of the pair, in metres."""
    weave = np.sin(U * 2 * np.pi / 0.0016) * np.sin(V * 2 * np.pi / 0.0016)
    big, fine = st.n_(t.Q, 30, 81, 3), st.n_(t.Q, 700, 82, 2)
    C = st.shade(st.base(t, SCARF), 1 + 0.06 * big + 0.05 * fine + 0.05 * weave)
    C = st.mix(C, "#e6d8bb", 0.88 * step(0.0022, 0.0016, np.abs(s - 0.0062)))
    C = st.mix(C, "#cf7a58", 0.22 * step(0.0030, 0.0, t.hem))
    return C, 0.00010 * weave + 0.00006 * fine


def p_scarf(t):
    g, q = t.get("g"), t.get("th")
    th, an = np.arctan2(q[:, 1], q[:, 0]), np.arctan2(g[:, 1], g[:, 0])
    fold = 0.10 * np.sin(4 * an + 9 * th) + 0.06 * np.sin(7 * an - 14 * th + 1)
    s = np.abs(np.mod(an / (2 * np.pi) + 2 * th / (2 * np.pi), 1) - 0.5) * 0.115  # the stripes wind round the roll
    C, h = red(t, th * 0.095, an * 0.020, s)
    C = st.shade(C, 1 - 0.12 * step(-0.04, -0.14, fold))
    return dict(color=C, rough=np.full(len(C), 0.95, np.float32), height=h)


def p_tail(t):
    C, h = red(t, t.P[:, 0] + 0.3 * t.P[:, 1], t.P[:, 2], t.hem)
    return dict(color=C, rough=np.full(len(C), 0.95, np.float32), height=h)


def p_hat(t):
    q, kind, up = t.get("th"), t.get("kind"), t.get("t")
    th = np.arctan2(q[:, 1], q[:, 0])
    n = np.where(kind < 0.5, 46, 46)
    ribs = np.abs(np.sin(th * n)) ** 0.6
    fade = np.where(kind > 0.5, step(1.0, 0.75, up), 1)  # the ribs run together at the crown
    V = t.P[:, 2] + 0.0
    y, row, col = st.knit(th * 0.098, V, 0.0067, 0.0052)
    C, h = wool(t, NAVY, y, 7)
    C = st.shade(C, 1 - 0.30 * (1 - ribs) * fade)
    C = st.mix(C, "#66758e", np.clip(0.10 + 0.14 * ribs * fade + 0.12 * st.n_(t.P, 20, 71, 3), 0, 0.35))
    return dict(color=C, rough=np.full(len(C), 0.95, np.float32), height=h + (0.0017 * ribs * fade + 0.0006 * y))


def p_boot(t):
    x, y, z = t.P.T
    C, h, r = st.rubber(t, RUBBER, "#6d7178", 20, 0.44)
    foot = CUT["B"]["foot_l"][1]
    toe = step(-0.150, -0.153, y + 0.35 * np.abs(np.abs(x) - foot[0]) ** 1.2) * (z > 0.012)
    fox = step(0.027, 0.0255, z)
    C = st.mix(C, "#c9bfa6", 0.85 * fox)  # a pale band all round, just above the sole
    w = np.abs(st.n_(t.P * (0.4, 0.8, 1.9), 42, 26, 2))
    cr = np.exp(-(w / 0.11) ** 2) * np.exp(-((z - 0.110) / 0.035) ** 2)
    C = st.shade(C, 1 - 0.18 * cr)
    h = h + 0.0010 * toe + 0.0014 * fox - 0.0014 * cr
    mud = np.clip(step(0.070, 0.0, z) * (0.40 + 0.60 * st.n_(t.P, 30, 28, 4, 0.6)), 0, 0.75)
    C = st.mix(C, "#7a6447", mud)
    return dict(color=C, rough=np.clip(r + 0.40 * mud, 0, 0.95), height=h + 0.0003 * mud)


def p_sole(t):
    C, h, r = st.rubber(t, "#b8ad93", "#d8cfb8", 30, 0.66)
    side = np.abs(t.N[:, 2]) < 0.6
    tread = step(-0.2, 0.2, np.sin((t.P[:, 1] + 0.7 * np.abs(t.P[:, 0])) * 2 * np.pi / 0.013))
    C = st.mix(C, "#6f5b40", 0.45 + 0.25 * np.clip(st.n_(t.P, 45, 31, 3), 0, 1))
    return dict(color=C, rough=np.clip(r + 0.15, 0, 0.95), height=h + np.where(side, 0.0005, 0.0016) * tread)


def p_glove(t):
    return st.work_glove(t, "#6e4526", "#a87a4a", "#c9ab74")


def p_gloverim(t):
    C, h, r = st.leather(t, "#5a371e", "#a8794a", 0.35, 0.6, 0.62, 5)
    return dict(color=C, rough=r, height=h)


CUT, SIDE = {}, []


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, body, hand = pieces()
    return H, B, a.sheets(body=(body, res), gloves=(hand, res // 2))
