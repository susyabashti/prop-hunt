"""The Gatecrasher's game pieces and how each one is painted."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import fingers
import fit
import gear
import sew
import shapes
import skel
import stuff as st
import tailor
import where
from hunters.gatecrasher import clothes as gc
from hunters.gatecrasher import mask
from hunters.marshal.sheets import under_belt
from skinpaint import step

CORAL, CREAM, SUN, GREEN, INK, TAN, BRASS, STONE = "#c4604a", "#e6d8bd", "#d9962a", "#2f5642", "#25324b", "#7a4826", "#b08a48", "#b3a88f"
SLEEVE = [(0.002, -0.004), (0.008, 0.0018), (0.005, 0.0066), (-0.012, 0.0082), (-0.036, 0.0080), (-0.055, 0.0062), (-0.0555, 0.0006)]
COVER, CALM = mask.cover, mask.calm  # the skin behind the mask, and how much of the face still moves there


def pieces():
    H, B = gc.stand()
    bx, bF, bW = c.surface(H, 1)
    waist, neck = B["pelvis"][1], B["neck_01"][1]
    shirt, vest, trousers, shoes, gloves = (where.load("gatecrasher", k) for k in ("shirt", "vest", "trousers", "shoes", "gloves"))
    names = skel.weights()[1]
    CUT.update(waist=waist, neck=neck, B=B)
    out = []

    # ---- the belt goes round first: everything else is cut to it
    C = np.array([0, waist[1] + 0.005])
    low = np.concatenate([shirt["x"][shirt["arm"] < 0.3], trousers["x"]])
    belt = gear.Round(low, C, waist[2] + 0.042, 0.0065)
    CUT["belt"] = belt
    vest = {**vest, "x": under_belt(vest["x"], vest["F"], belt.tight(), waist[2] + 0.13), "W": tailor.without_legs(sew.stiff(vest["W"], names), names, vest["rest"][:, 2], waist[2])}

    # ---- shirt: only what shows
    shirt["W"] = tailor.without_legs(tailor.sleeve_weights(shirt, B, names), names, shirt["rest"][:, 2], waist[2])
    trousers["W"] = tailor.leg_weights(trousers, B, names)
    trousers["x"] = tailor.legs_apart(trousers, B, names)
    x, F, arm = shirt["x"], shirt["F"], shirt["arm"]
    x = sew.open_armpits(x, shirt["rest"], B)
    under = x[:, 2] < B["upperarm_l"][1][2] - 0.06
    x, k = fit.tuck(x, F, vest, 0.0035, 0.09, arm < np.where(under, 0.55, 0.92))
    whole = x.copy()
    rim = vest["x"][c.border(vest["F"], len(vest["x"])) > 0]
    edge, i = cKDTree(rim).query(x)
    hole = (np.abs(rim[i, 0]) > 0.085) & (rim[i, 2] > waist[2] + 0.12)
    x = x - c.normals(x, F) * (0.0045 * k * step(0.012, 0.040, edge))[:, None]
    hide = ((k > 0) & (edge > np.where(hole, 0.055, 0.018))) | (x[:, 2] < waist[2] + 0.030)
    ends = {s: (shirt["x"][sew.loop(shirt["x"], shirt["F"], B["upperarm_" + s][2])]) for s in "lr"}
    past = np.zeros(len(x), bool)  # the raw edge of the sleeve stays inside the turned-up end
    for s in "lr":
        u0, u1 = B["upperarm_" + s][1:3]
        d = (u1 - u0) / np.linalg.norm(u1 - u0)
        past |= (arm > 0.6) & ((x[:, 0] > 0) == (s == "l")) & ((x - u0) @ d > ((ends[s] - u0) @ d).mean() - 0.012)
    G = sew.largest_parts(F[~sew.hidden(F, hide) & ~past[F].any(1)], len(x))
    W = fit.together(x, shirt["W"], k, vest, edge, np.where(hole, -0.030, -0.004), 0.004)
    x, G, W, rest, arm, k, edge, hole = c.compact(x, G, W, shirt["rest"], arm, k, edge, hole)
    W = sew.ease_weights(x, G, W, (k > 0) | (edge < 0.02) & hole, reach=0.045, it=70)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G), arm=arm)
    y, T = a.lighter(x, G, 3500)
    m = y[T].mean(1)
    ra, = sew.nearest(x, m, arm)
    lab, glue = tailor.sleeves(m, ra, B)
    lab = np.where(lab < 0, (m[:, 1] > neck[1] + 0.005).astype(int), lab)
    out.append(a.Piece("shirt", y, T, h, a.tidy(lab, T), p_shirt, 1.0, glue, W=sew.nearest(x, y, W)[0]))
    for s in "lr":
        ax = B["upperarm_" + s][1:3]
        own = (shirt["arm"] > 0.75) & ((shirt["x"][:, 0] > 0) == (s == "l"))  # not the body beside the arm
        v, f = sew.rolled(ends[s], shirt["x"][own], ax, SLEEVE, seed=1.0 if s == "l" else 2.4)
        T = a.tris(f)
        out.append(a.Piece("turned-up sleeve " + s, v, T, a.hi(v, f), (T.min(1) % 26 >= 13).astype(int), p_roll, 0.85, [(0, 1)], W=sew.nearest(shirt["x"][own], v, shirt["W"][own])[0]))

    # ---- waistcoat
    x, F = vest["x"], vest["F"]
    hv = a.hi(x, F, rest=vest["rest"], ridge=sew.ridges(x, F))
    y, T = a.lighter(x, F, 2100)
    m = y[T].mean(1)
    SIDE[:] = [waist[2], neck[2] - 0.12, neck[2]], [waist[1] + 0.01, neck[1] + 0.02, neck[1] + 0.012]
    wv = sew.nearest(x, y, vest["W"])[0]
    out.append(a.Piece("vest", y, T, hv, a.tidy((m[:, 1] > np.interp(m[:, 2], *SIDE)).astype(int), T), p_vest, 1.1, W=wv))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0040)
    out.append(a.Piece("vest edge", v, f, a.hi(v, f), np.zeros(2 * len(f), int), p_vestedge, 0.7, W=sew.nearest(y, v, wv)[0]))
    vt = c.bvh(x, F)
    for i, z in enumerate(np.linspace(waist[2] + 0.092, waist[2] + 0.238, 4)):
        q, n, *_ = vt.ray_cast(Vector((0.002, -1, z)), Vector((0, 1, 0)))
        if q is None or q.y > waist[1]:
            continue
        v, f = sew.button()
        o = sew.solid(f"button{i}", v * 0.85 @ sew.frame(n).T + np.array(q), f, p_horn, 0.9, None)
        o.W = np.repeat(sew.nearest(x, np.array(q)[None], vest["W"])[0], len(o.x), 0)
        out.append(o)

    # ---- trousers
    x, F = trousers["x"], trousers["F"]
    G = F[~sew.hidden(F, x[:, 2] > waist[2] + 0.030)]
    x, G, W, rest = c.compact(x, G, trousers["W"], trousers["rest"])
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G))
    y, T = a.lighter(x, G, 3000)
    m = y[T].mean(1)
    LEG[:] = tailor.side_line(B)
    out.append(a.Piece("trousers", y, T, h, a.tidy((m[:, 0] < 0) * 2 + (m[:, 1] > np.interp(m[:, 2], *LEG)), T), p_trousers, 0.92, W=sew.nearest(x, y, W)[0]))

    # ---- harness: two shoulder straps crossed on the back, one strap round the chest, the belt with shells
    soft = gear.nearest_weights((vest["x"], vest["W"]), (whole[shirt["arm"] < 0.4], shirt["W"][shirt["arm"] < 0.4]), (trousers["x"], trousers["W"]))

    def rigid(o, p):
        o.W = np.repeat(soft(np.asarray(p, float)[None]), len(o.x), 0)
        out.append(o)
    torso = np.concatenate([vest["x"], whole[shirt["arm"] < 0.55]])
    over = tailor.Under((vest["x"], vest["F"]), (whole, shirt["F"]))
    lie = []
    for s, k in (("l", 1), ("r", -1)):
        P, N = sew.taut(torso, k, belt.at(k * 0.62, 0.001) + (0, 0, 0.012), belt.at(np.pi + k * 0.45, 0.001) + (0, 0, 0.012), neck, wide=0.106)
        m = np.array([(over.on(p, 0.08) or (0, n_, 0))[1] for p, n_ in zip(P, N)])
        N = N + 0.9 * m * step(neck[2] - 0.12, neck[2] - 0.04, P[:, 2:])
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        for _ in range(3):
            N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
        far = np.array([max((over.on(p, 0.08) or (0, 0, 0.004))[2] - 0.004, 0) for p in P])
        far[[0, -1]] = 0
        for _ in range(4):
            far[1:-1] = (far[:-2] + 2 * far[1:-1] + far[2:]) / 4
        P = P - N * (0.78 * far * step(neck[2] - 0.05, neck[2] - 0.13, P[:, 2]))[:, None]  # the strap round the chest pulls them in
        if k < 0:  # one strap passes over the other
            P = P + N * (0.0042 * np.exp(-((P[:, 0] / 0.035) ** 2)) * (P[:, 1] > neck[1] + 0.03))[:, None]
        v, f = sew.strap(P, N, 0.038, 0.0036)
        lie.append((v, f))
        out.append(a.Piece("strap " + s, v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_strap, 0.95, W=soft(v)))
        j = np.argmin(np.abs(P[:, 2] - neck[2] + 0.115) + 9 * (P[:, 1] > neck[1]))
        STRAPS[s] = P, N, j
        v, f = slide(0.050, 0.030)
        rigid(sew.solid("strap buckle " + s, v @ frame_along(N[j], sew.along(P)[j]).T + P[j] + N[j] * 0.0036, f, p_brass, 1.0, None), P[j])
    chest = gear.Round(np.concatenate([torso, *(q[0][q[0][:, 2] < neck[2] - 0.2] for q in lie)]), np.array([0, neck[1] - 0.005]), neck[2] - 0.318, 0.001)
    out.append(chest.belt("chest strap", p_strap, 0.032, 0.0034, soft, 44, 0.9))
    v, f = sew.buckle()
    rigid(sew.solid("chest buckle", v * (0.66, 0.86, 1) @ sew.frame(chest.out(0)).T + chest.at(0, 0.0034), f, p_brass, 1.1, None), chest.at(0))
    out.append(belt.belt("belt", p_belt, 0.050, 0.0048, soft))
    v, f = sew.buckle()
    rigid(sew.solid("buckle", v * (0.94, 1.14, 1.1) @ sew.frame(belt.out(0)).T + belt.at(0, 0.0045), f, p_buckle, 1.4, None), belt.at(0))
    r, w = 0.0101, 0.0255
    turn = np.r_[0, np.cumsum([w / belt.reach(0.95 + i * 0.13) for i in range(5)])]
    for i, t in enumerate(0.92 + turn):
        M = sew.frame(belt.out(t)).T
        v, f = gear.shell()
        o = sew.solid(f"shell{i}", v + belt.at(t, 0.0050 + r) + (0, 0, 0.004), f, p_shell, 0.85, None)
        SHELLS.append(belt.at(t)[2] + 0.004)
        rigid(o, belt.at(t))
        v, f = gear.holder()
        rigid(sew.solid(f"holder{i}", v @ M + belt.at(t, 0.0046) - (0, 0, 0.003), f, lambda t: p_edge(t, "#5a3520"), 0.6, None), belt.at(t))
    hips = c.bvh(np.concatenate([trousers["x"], vest["x"]]), np.concatenate([trousers["F"], vest["F"] + len(trousers["x"])]))
    box, lid = gear.pouch(hips, C, -1.02, 0.098, waist[2] - 0.070, waist[2] + 0.052, 0.030, 0.52, 0.10)
    hang = hangs(trousers, B)
    for name, (v, f, u_, v_), p in (("pouch", box, p_pouch), ("pouch flap", lid, p_flap)):
        out.append(a.Piece(name, v, f, a.hi(v, f, u=u_, v=v_), np.zeros(len(a.tris(f)), int), p, 1.0, W=np.repeat(hang(v.mean(0)[None]), len(v), 0)))
    p = lid[0].reshape(-1, 8, 3)[4][3:5].mean(0)
    n = belt.out(-1.02)
    v, f = sew.button()
    rigid(sew.solid("pouch stud", v * 0.7 @ sew.frame(n).T + p + n * 0.001, f, p_brass, 0.8, None), p)
    out[-1].W = np.repeat(hang(box[0].mean(0)[None]), len(v), 0)

    # ---- a sheath with a short pry bar on the left strap
    P, N, _ = STRAPS["l"]
    front = P[:, 1] < neck[1]
    at = lambda z: np.array([np.interp(z, P[front, 2], P[front, j]) for j in range(3)])
    top, end = at(neck[2] - 0.150), at(neck[2] - 0.300)
    d = (top - end) / np.linalg.norm(top - end)
    n = np.interp(neck[2] - 0.22, P[front, 2], N[front, 1])
    n = np.array([0.12, n, 0.0])
    n = n - d * (n @ d)
    n /= np.linalg.norm(n)
    M = np.stack([np.cross(d, n), n, d], 1)
    for name, (v, f), p in (("sheath", scabbard(), p_sheath), ("pry bar", pry_bar(), p_pry)):
        v = v @ M.T + top + n * 0.0045
        o = sew.solid(name, v, sew.outward(v, f), p, 1.1, None)
        o.paint = lambda t, p=p: p(t, ((t.P - top - n * 0.0045) @ M).astype(np.float32))
        rigid(o, (top + end) / 2)

    # ---- the open collar lies on everything
    line = tailor.front_edge(whole, shirt["F"], neck)
    lay = tailor.Under((whole, shirt["F"]), (vest["x"], vest["F"]), *lie)
    x, F, al, q = tailor.collar(line, lay, neck, wide=0.060, point=0.086, start=0.150, stand=0.022, lean=34, lift=0.0040)
    h = a.hi(x, F, al=al.astype(np.float32), q=q.astype(np.float32))
    y, T = a.lighter(x, F, 620)
    out.append(a.Piece("collar", y, T, h, np.zeros(len(T), int), p_collar, 1.0, W=soft(y, 0.05)))

    # ---- a gold chain with a small key
    skin = c.bvh(bx, bF)
    cloth_ = c.bvh(whole, shirt["F"])

    def on(x_, z, lift):
        ys = [q[0].y for q in (k.ray_cast(Vector((x_, -1, z)), Vector((0, 1, 0))) for k in (skin, cloth_)) if q[0] is not None]
        return np.array([x_, min(ys) - lift, z])
    u = np.linspace(-1, 1, 25)
    P = np.array([on(0.062 * np.sin(q * 1.35) / np.sin(1.35), neck[2] - 0.012 - 0.078 * np.cos(q * np.pi / 2) ** 0.9, 0.0022) for q in u])
    free = P[:, 1].copy()
    for _ in range(25):  # it hangs in one curve and never follows a fold
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        P[:, 1] = np.minimum(P[:, 1], free)
    o = gear.tubing("chain", P, 0.0019, lambda t: gear.links(t, "#c79a45", "#5c4118"), k=5)
    o.W = soft(o.x)
    out.append(o)
    v, f = key()
    p = P[12] + (0, -0.0012, -0.002)
    rigid(sew.solid("key", v + p, sew.outward(v, f), p_gold, 1.0, None), p)

    # ---- wrists: a watch on the left, a chain on the right
    fore = {s: B["lowerarm_" + s][1:3] for s in "lr"}
    left, right = bx[bx[:, 0] > 0], bx[bx[:, 0] < 0]
    v, f, on_, d = gear.band(left, fore["l"], 0.715, 0.017, 0.0024)
    arm = lambda v: sew.nearest(bx, v, bW)[0]
    out.append(a.Piece("watch strap", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_watchstrap, 0.8, W=arm(v)))
    # the face sits on the back of the wrist
    kn, al_ = B["pinky_01_l"][1] - B["index_01_l"][1], B["middle_01_l"][1] - B["hand_l"][1]
    b = np.cross(al_, kn)
    b = b if b[0] > 0 else -b
    t = max(np.linspace(0, 2 * np.pi, 73), key=lambda q: on_(q)[1] @ b)
    p, n = on_(t, 0.0018)
    M = np.stack([np.cross(d, n), d, n], 1)
    v, f = sew.lathe([(0.0165, 0.0), (0.0175, 0.0024), (0.0172, 0.0062), (0.0150, 0.0074), (0.0140, 0.0066)], 18)
    o = sew.solid("watch", v @ M.T + p, f, p_gold, 1.0, None)
    o.W = np.repeat(arm(p[None]), len(o.x), 0)
    out.append(o)
    v, f = sew.lathe([(0.0142, 0.0066), (0.0004, 0.0067)], 18)
    o = sew.solid("dial", v @ M.T + p, f, None, 1.4, None)
    o.paint = lambda t: p_dial(t, ((t.P - p) @ M).astype(np.float32))
    o.W = np.repeat(arm(p[None]), len(o.x), 0)
    out.append(o)
    v, f, on_, d = gear.band(right, fore["r"], 0.735, 0.0065, 0.0038, 24, 0.0016)
    s_ = np.tile(np.linspace(0, 2 * np.pi, 24, endpoint=False), 5)
    out.append(a.Piece("bracelet", v, f, a.hi(v, f, turn=np.stack([np.cos(s_), np.sin(s_)], 1).astype(np.float32)), np.zeros(len(a.tris(f)), int), p_bracelet, 0.8, W=arm(v)))

    # ---- shoes
    more, uppers = tailor.shoe_pieces(shoes, B, bW, bx, (p_shoe, p_sole, p_sole), (700, 260, 90))
    out += more
    for s, (x, F, y, T, w) in uppers.items():
        v, f = gear.laces(c.bvh(x, F), s, B["foot_l"][1], 0.012, 0.074, 4, 0.0015, 0.85)
        out.append(a.Piece(f"laces{s}", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_lace, 0.7, W=sew.nearest(y, v, w)[0]))

    hand = [sew.glove(gloves, B, lambda t: fingers.leather(t, "#5f5c57", "#9c958a", "#35322f"), 2400)]
    x, F = hand[0].x, hand[0].F
    v, f = sew.rim(x, F, c.normals(x, F), 0.0026)
    hand.append(a.Piece("glove rim", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), lambda t: fingers.edge(t, "#4f4c48", "#8d867b"), 0.6, W=sew.nearest(x, v, hand[0].W)[0]))
    face = mask.pieces(H, c.bvh(bx, bF))
    return H, B, out, hand, face


def hangs(legs, B):
    """Weights for what hangs from the belt on the hip: the pelvis and a little of the thigh, never the knee."""
    n = {k: i for i, k in enumerate(skel.weights()[1])}

    def hang(p):
        W = np.zeros((len(p), len(n)))
        W[:, n["pelvis"]] = 0.72
        for i, q in enumerate(p):
            W[i, n["thigh_l" if q[0] > 0 else "thigh_r"]] = 0.28
        return W
    return hang


def frame_along(n, d):
    """Rotation that turns +Z to n and +Y to the direction d."""
    d = d - n * (d @ n)
    d /= np.linalg.norm(d)
    return np.stack([np.cross(d, n), d, n], 1)


def slide(w, h, bar=0.0040, t=0.0030):
    """A square metal slide with a bar in the middle: the buckle of a strap."""
    parts = []
    for x0, x1, y0, y1 in ((-w / 2, w / 2, h / 2 - bar, h / 2), (-w / 2, w / 2, -h / 2, -h / 2 + bar), (-w / 2, -w / 2 + bar, -h / 2, h / 2), (w / 2 - bar, w / 2, -h / 2, h / 2), (-w / 2, w / 2, -bar / 2, bar / 2)):
        q = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        i = 0.0008
        r = np.array([(x0 + i, y0 + i), (x1 - i, y0 + i), (x1 - i, y1 - i), (x0 + i, y1 - i)])
        parts.append((np.concatenate([np.column_stack([q, np.zeros(4)]), np.column_stack([q, np.full(4, t * 0.6)]), np.column_stack([r, np.full(4, t)])]), np.concatenate([shapes.grid(4, 3), [[8, 9, 10, 11]]])))
    v, f, _ = sew.merge(*parts)
    return v, sew.outward(v, f)


def scabbard(w=0.036, long=0.160, deep=0.0105):
    """A flat leather sheath hanging down from the origin, open at the top. X across, Y away from the wearer."""
    z = np.array([0.004, 0.0, -0.02, -0.08, -long + 0.03, -long + 0.008, -long])
    half = np.array([0.52, 0.55, 0.52, 0.47, 0.38, 0.26, 0.10]) * w
    fat = np.array([0.92, 1.0, 1.0, 0.95, 0.8, 0.6, 0.3]) * deep
    th = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    V = np.concatenate([np.stack([h * np.sign(np.cos(th)) * np.abs(np.cos(th)) ** 0.55, 0.5 * deep + 0.5 * f * np.sign(np.sin(th)) * np.abs(np.sin(th)) ** 0.75, 0 * th + q], 1) for q, h, f in zip(z, half, fat)])
    return V, shapes.grid(14, len(z))


def pry_bar():
    """The end of a short pry bar that looks out of its sheath: a flat bar that bends into a split claw."""
    t = np.linspace(0, 1, 9)
    P = np.stack([0 * t, 0.0052 - 0.030 * step(0.62, 1.0, t) ** 1.5, -0.030 + 0.098 * t - 0.012 * step(0.8, 1.0, t)], 1)
    T = sew.along(P)
    N = np.stack([0 * t, -T[:, 2], T[:, 1]], 1)
    w = np.interp(t, [0, 0.7, 1], [0.0080, 0.0085, 0.0125])
    h = np.interp(t, [0, 0.75, 1], [0.0034, 0.0032, 0.0010])
    X = np.array([1.0, 0, 0])
    rows = [P + X * (q * w)[:, None] + N * (r * h)[:, None] for q, r in ((-1, -0.6), (-0.75, -1), (0.75, -1), (1, -0.6), (1, 0.6), (0.75, 1), (-0.75, 1), (-1, 0.6))]
    V = np.stack(rows, 1).reshape(-1, 3)
    n = len(V)
    F = np.concatenate([a.tris(shapes.grid(8, 9)), [[n - 8, n - 8 + i, n - 7 + i] for i in range(1, 7)]])
    return V, F


def key():
    """A small gold key that hangs by its ring."""
    ring = shapes.tube(np.stack([0.0062 * np.cos(q := np.linspace(0, 2 * np.pi, 11, endpoint=False)), 0 * q, -0.0065 + 0.0062 * np.sin(q)], 1), 0.0014, 5, closed=True)
    v, f = sew.lathe([(0.0004, -0.0335), (0.0017, -0.0330), (0.0017, -0.0135), (0.0026, -0.0130), (0.0026, -0.0118), (0.0004, -0.0115)], 6)
    parts = [ring, (v, f)]
    for z in (-0.0310, -0.0262):
        b = np.array([(0.0008, z - 0.0014), (0.0072, z - 0.0014), (0.0072, z + 0.0014), (0.0008, z + 0.0014)])
        q = np.concatenate([np.column_stack([b[:, 0], np.full(4, y), b[:, 1]]) for y in (-0.0011, 0.0011)])
        parts.append((q, np.array([[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]])))
    return sew.merge(*parts)[:2]


# ---------------------------------------------------------------- how each piece is painted

def dice(i, j, k):
    q = np.sin(i * 127.1 + j * 311.7 + k * 74.7) * 43758.5453
    return q - np.floor(q)


def holiday(t, U, V, seed=0.0):
    """The print: cream blossoms with yellow hearts on coral, over palm leaves in green and ink."""
    U, V = np.asarray(U, float), np.asarray(V, float)
    w = st.n_(t.Q, 900, 3, 2)
    wob = 0.0008 * st.n_(t.Q, 160, 31, 2)
    U, V = U + wob, V + 0.7 * wob
    C = st.shade(st.base(t, CORAL), 1 + 0.06 * st.n_(t.Q, 9, 32, 3) + 0.03 * w)
    ink = np.zeros(len(U), np.float32)
    for layer, (P, col) in enumerate(((0.105, INK), (0.098, GREEN))):
        i0, j0 = np.floor(U / P + 0.37 * layer), np.floor(V / P + 0.61 * layer)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                i, j = i0 + di, j0 + dj
                k = seed + 10 * layer
                cu, cv = (i + 0.5 - 0.37 * layer + 0.5 * (dice(i, j, k + 1) - 0.5)) * P, (j + 0.5 - 0.61 * layer + 0.5 * (dice(i, j, k + 2) - 0.5)) * P
                an = 2 * np.pi * dice(i, j, k + 3)
                L = 0.050 + 0.016 * dice(i, j, k + 4)
                x, y = (U - cu) * np.cos(an) + (V - cv) * np.sin(an), -(U - cu) * np.sin(an) + (V - cv) * np.cos(an)
                y = y + 5.0 * (x * x - 0.0008)  # a bent rib
                s = np.clip(x / L, -1, 1)
                wide = 0.021 * np.sqrt(np.clip(1 - s * s, 0, 1)) * (1 - 0.35 * s) * (np.abs(x) < L)
                b = np.abs(y)
                q = np.mod(x / 0.0088 - b / 0.0125, 1)
                frond = np.abs(q - 0.5) * 2  # 0 in the middle of a frond, 1 in the gap
                cut = 1 - 0.75 * step(0.50, 0.95, frond) * step(0.10, 0.45, b / np.maximum(wide, 1e-4))
                m = step(0.0005, -0.0004, b - wide * cut) * (wide > 1e-4)
                C = st.mix(C, col, 0.92 * m)
                C = st.mix(C, "#7f9a6d" if layer else "#5d7090", m * (0.75 * step(0.0011, 0.0005, b) + 0.38 * step(0.32, 0.08, frond)))
                ink = np.maximum(ink, m)
    P = 0.088
    i0, j0 = np.floor(U / P), np.floor(V / P)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            i, j = i0 + di, j0 + dj
            on = dice(i, j, seed + 41) < 0.80
            cu, cv = (i + 0.5 + 0.55 * (dice(i, j, seed + 42) - 0.5)) * P, (j + 0.5 + 0.55 * (dice(i, j, seed + 43) - 0.5)) * P
            R = 0.027 + 0.014 * dice(i, j, seed + 44)
            du, dv = U - cu, V - cv
            r = np.hypot(du, dv) / R
            sec = 2 * np.pi / 5
            th = np.arctan2(dv, du) + 6.28 * dice(i, j, seed + 45) + 0.35 * r
            ph = np.mod(th, sec) / sec - 0.5
            rim = 0.60 + 0.40 * np.sqrt(np.clip(np.cos((ph + 0.06) * np.pi), 0, 1))
            m = step(0.02, -0.02, r - rim) * on
            petal = st.mix(st.base(t, CREAM), "#e0a68d", 0.60 * step(-0.10, -0.46, ph) + 0.45 * step(rim - 0.10, rim, r))
            petal = st.mix(petal, SUN, step(0.52, 0.10, r + 0.25 * np.abs(ph)))
            petal = st.mix(petal, "#b55a32", 0.70 * step(0.10, 0.02, r) + 0.45 * step(0.475, 0.495, np.abs(ph)) * step(0.05, 0.2, r))
            C = C + (petal - C) * m[:, None]
            ink = np.maximum(ink, m)
    # the dye is thin on the thread
    C = st.mix(C, "#e9d9c2", 0.07 + 0.06 * np.clip(w, -1, 1))
    return C.astype(np.float32), 0.00004 * w, np.full(len(U), 0.82, np.float32) - 0.05 * ink


def folds(C, rd, light=0.30, dark=0.30):
    C = st.mix(C, "#f0e2cf", np.clip(rd * 120, 0, light))
    return st.shade(C, 1 - np.clip(-rd * 90, 0, dark))


def p_shirt(t):
    U, V = tailor.spread(t.Q, t.get("arm"), CUT["B"])
    C, h, r = holiday(t, U, V)
    C = folds(C, t.get("ridge"))
    arm = t.get("arm")
    x, y, z = t.Q.T
    yoke = np.where((t.N[:, 1] > 0.2) & (arm < 0.4), np.abs(z - CUT["neck"][2] + 0.105 + 0.10 * np.abs(x)), 9)
    k, g = st.stitch(yoke, x, 0.0030, 0.0032, 0.0007)
    cut = np.maximum(step(0.0015, 0.0003, yoke), 0.5 * step(0.0014, 0.0003, np.where(arm > 0.35, t.seam, 9)))
    C = st.mix(st.shade(C, 1 - 0.32 * cut - 0.12 * g), CREAM, 0.6 * k)
    return dict(color=C, rough=r, height=h - 0.0005 * cut - 0.0002 * g)


def p_roll(t):
    """The wrong side of the cloth: the print shows through, pale."""
    x, y, z = t.P.T
    C, h, r = holiday(t, np.arctan2(z - 1.25, y) * 0.07 + x, z + 0.4 * x, 7.0)
    C = st.mix(C, "#e8cdb8", 0.70)
    fold = st.n_(t.P, 70, 71, 3)
    C = st.mix(C, "#f1e0cf", np.clip(0.10 + 0.25 * fold, 0, 0.5))
    k, g = st.stitch(t.hem, st.run(t.P) * 1.4, 0.0085, 0.0032, 0.0008)
    C = st.mix(st.shade(C, 1 - 0.14 * g), "#c9745d", 0.55 * k)
    return dict(color=C, rough=r, height=h + 0.0007 * fold - 0.0002 * g)


def p_collar(t):
    al, q = t.get("al"), t.get("q")
    C, h, r = holiday(t, al * 0.46, q * 0.075, 3.0)
    k, g = st.stitch(np.where(q > 0.2, t.hem, 9), al * 0.46 + q * 0.07, 0.0050, 0.0032, 0.0007)
    C = st.mix(st.shade(C, 1 - 0.16 * g - 0.10 * step(0.0014, 0.0, t.hem)), CREAM, 0.55 * k)
    return dict(color=C, rough=r, height=h - 0.0002 * g)


def p_vest(t):
    """Ink-blue twill in front and behind, brown leather over the ribs, sewn on with a raised seam."""
    x, y, z = t.Q.T
    w, n = CUT["waist"][2], CUT["neck"][2]
    rd = t.get("ridge")
    ax = np.abs(x)
    fr = t.P[:, 1] < np.interp(t.P[:, 2], *SIDE)
    side = tailor.across(t, SIDE)
    # twill
    tw = np.sin((np.where(fr, x, x) + z) * 2 * np.pi / 0.0017)
    slub, big = st.n_(t.Q, 900, 1, 2), st.n_(t.Q, 10, 2, 3)
    C = st.shade(st.base(t, INK), 1 + 0.10 * tw + 0.05 * slub + 0.10 * big)
    C = st.mix(C, "#55688a", np.clip(0.10 + rd * 140, 0, 0.45))
    h = 0.00006 * tw
    r = np.full(len(x), 0.86, np.float32)
    # leather
    line = 0.112 + 0.022 * step(w + 0.24, w + 0.06, z) * 0.6 + 0.010 * np.sin((z - w) * 9)
    d = (ax - line) / np.sqrt(np.clip(1 - t.N[:, 0] ** 2, 0.15, 1))
    skin = fr & (d > 0)
    Cl, hl, rl = st.leather(t, TAN, "#b07c4b", 0.25 * step(0.0, 1.0, st.n_(t.P, 13, 41, 3)) + np.clip(rd * 150, 0, 0.3) + 0.5 * step(0.005, 0.0, t.hem), 1.0, 0.50, 42)
    m = skin[:, None]
    C, h, r = np.where(m, Cl, C), np.where(skin, hl + 0.0009, h), np.where(skin, rl, r)
    dl = np.where(fr, np.abs(d), 9)
    k, g = st.stitch(np.where(skin, dl, 9), z, 0.0045, 0.0044, 0.0010)
    k2, g2 = st.stitch(np.where(skin, dl, 9), z + 0.002, 0.0100, 0.0044, 0.0010)
    k3, g3 = st.stitch(t.hem, st.run(t.P), 0.0060, 0.0040, 0.0009)
    k, g = np.maximum.reduce([k, k2, k3]), np.maximum.reduce([g, g2, g3])
    # the lap of the front, two welt pockets, the back seam and its yoke
    top = w + 0.262
    lap = np.where(fr & (z < top), np.abs(x + 0.014), 9)
    pocket = np.maximum(np.abs(ax - 0.066) - 0.032, np.abs(z - w - 0.128 - 0.10 * (ax - 0.066)) - 0.0065)
    welt = fr & (pocket < 0)
    dp = np.where(fr, np.abs(pocket), 9)
    back = np.where(fr, 9, ax)
    k4, g4 = st.stitch(np.where(x > -0.014, lap, 9), z, 0.0055, 0.0036, 0.0008)
    k5, g5 = st.stitch(np.where(welt, dp, 9), x + z, 0.0020, 0.0032, 0.0007)
    k, g = np.maximum.reduce([k, k4, k5]), np.maximum.reduce([g, g4, g5])
    cut = np.maximum.reduce([step(0.0015, 0.0003, lap), step(0.0012, 0.0002, dp), step(0.0014, 0.0003, back), step(0.0016, 0.0003, dl), step(0.0014, 0.0003, side)])
    C = st.shade(C, 1 - 0.45 * cut - 0.20 * g)
    C = st.mix(C, np.where(m, st.base(t, "#d9b98a"), st.base(t, "#8b95a8")), 0.75 * k)
    h = h + 0.0012 * (fr & (x > -0.014) & (x < 0.03) & (z < top)) + 0.0008 * welt - 0.0007 * cut - 0.0003 * g + 0.0002 * k
    C = st.mix(C, "#8a7d68", 0.14 * step(0.3, 1.4, st.n_(t.P, 12, 43, 3) + 0.6 * np.clip(t.N[:, 2], 0, 1)))
    return dict(color=C.astype(np.float32), rough=r.astype(np.float32), height=h.astype(np.float32))


def p_vestedge(t):
    C, h, r = st.leather(t, "#2a2a33", "#5c5f6b", 0.3, 0.6, 0.75, 5)
    return dict(color=C, rough=r, height=h)


def p_edge(t, col="#5b3318"):
    C, h, r = st.leather(t, col, "#a8794a", 0.35, 0.6, 0.62, 5)
    return dict(color=C, rough=r, height=h)


def p_trousers(t):
    """Pale summer cloth with a fine stripe and a pressed crease."""
    x, y, z = t.Q.T
    rd = t.get("ridge")
    B, w = CUT["B"], CUT["waist"][2]
    ax = np.abs(x)
    cx = np.interp(z, [0.08, B["calf_l"][1][2], B["thigh_l"][1][2]], [B["foot_l"][1][0], B["calf_l"][1][0], B["thigh_l"][1][0] + 0.02])
    cy = np.interp(z, *LEG)
    u = np.arctan2(ax - cx, -(y - cy)) * 0.080
    slub = st.n_(t.Q * (1, 1, 0.10), 800, 51, 2)
    big = st.n_(t.Q, 8, 52, 3)
    C = st.shade(st.base(t, STONE), 1 + 0.045 * slub + 0.05 * big)
    line = np.abs(np.mod(u / 0.0165 + 0.5, 1) - 0.5) * 0.0165
    C = st.mix(C, "#857d6d", 0.55 * step(0.0017, 0.0006, line) * (0.9 + 0.1 * slub))
    C = st.mix(C, "#d8cfba", np.clip(0.05 + rd * 130, 0, 0.40))
    C = st.mix(C, "#7d735e", np.clip(-rd * 110, 0, 0.32))
    h = 0.00005 * slub
    crease = np.abs(u) * (z < w - 0.10) + 9 * (z >= w - 0.10)
    C = st.mix(C, "#ddd4bf", 0.45 * step(0.0028, 0.0004, crease))
    h = h + 0.0009 * np.exp(-(crease / 0.0022) ** 2)
    fr = t.N[:, 1] < 0.10
    side = np.minimum(tailor.across(t, LEG), np.where(t.P[:, 2] > B["thigh_l"][1][2] - 0.05, np.abs(t.P[:, 0]), 9))
    top = w + 0.030
    slant = st.line(np.stack([ax, z], 1), [(0.105, top), (0.152, top - 0.150)])[0]
    slant = np.where(fr & (z > top - 0.15), slant, 9)
    welt = np.maximum(np.abs(ax - 0.088) - 0.055, np.abs(z - top + 0.105) - 0.006)
    dw = np.where(fr, 9, np.abs(welt))
    fly = np.where(fr & (z > top - 0.17), np.abs(x + 0.036 - 0.03 * step(top - 0.12, top - 0.17, z)), 9)
    k, g = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    for d, s_, at in ((slant, z, 0.0040), (dw, x + z, 0.0020), (fly, z, 0.0), (t.hem, u, 0.030)):
        kk, gg = st.stitch(d, s_, at, 0.0032, 0.0007)
        k, g = np.maximum(k, kk), np.maximum(g, gg)
    cut = np.maximum.reduce([step(0.0015, 0.0003, side), step(0.0014, 0.0003, slant), step(0.0013, 0.0002, dw)])
    C = st.mix(st.shade(C, 1 - 0.36 * cut - 0.12 * g), "#d9cfb8", 0.5 * k)
    h = h - 0.0005 * cut - 0.0002 * g + 0.0007 * (~fr & (welt < 0))
    # the hems have been through a garden
    C = st.mix(C, "#7a6a4d", np.clip(step(0.26, 0.05, z) * (0.22 + 0.32 * st.n_(t.Q, 22, 53, 3)), 0, 0.45))
    C = st.mix(C, "#5b6a45", 0.16 * step(0.55, 1.3, st.n_(t.Q, 14, 54, 4, 0.6)) * np.exp(-((z - B["calf_l"][1][2]) / 0.07) ** 2) * fr)
    return dict(color=C, rough=np.full(len(C), 0.86, np.float32), height=h)


def p_strap(t):
    C, h, r = st.leather(t, TAN, "#b98650", 0.55 * step(0.004, 0.0, t.edge) + 0.18 * step(0.2, 1.2, st.n_(t.P, 30, 111, 3)), 1.0, 0.46, 112)
    k, g = st.stitch(t.edge, st.run(t.P) + t.P[:, 0], 0.0046, 0.0040, 0.0009)
    C = st.mix(st.shade(C, 1 - 0.28 * g), "#dcc093", 0.8 * k)
    return dict(color=C, rough=r, height=h - 0.0004 * g + 0.0003 * k)


def p_belt(t):
    b = CUT["belt"]
    e = 0.025 - np.abs(t.P[:, 2] - b.z)
    C, h, r = st.leather(t, "#5b3219", "#a87443", 0.7 * step(0.004, 0.0, e) + 0.15 * step(0.2, 1.2, st.n_(t.P, 26, 121, 3)), 1.0, 0.44, 122)
    th = np.arctan2(t.P[:, 0] - b.C[0], -(t.P[:, 1] - b.C[1])) * 0.17
    k, g = st.stitch(e, th, 0.0050, 0.0050, 0.0011)
    C = st.mix(st.shade(C, 1 - 0.3 * g), "#d2b17c", 0.8 * k)
    d = np.min([np.hypot(th - q, t.P[:, 2] - b.z) for q in np.arange(-0.15, -0.045, 0.022)], 0)
    hole = step(0.0026, 0.0018, d) * (t.N[:, 1] < 0)
    # a tooled line of small suns
    s = np.mod(th / 0.026, 1) - 0.5
    rr, an = np.hypot(s * 0.026, t.P[:, 2] - b.z), np.arctan2(t.P[:, 2] - b.z, s * 0.026)
    sun = np.maximum(step(0.0042, 0.0036, rr), step(0.35, 0.65, np.cos(9 * an)) * (rr > 0.0055) * (rr < 0.0096)) * (np.abs(th) > 0.17)
    C = st.shade(C, 1 - 0.30 * sun)
    return dict(color=np.where(hole[:, None] > 0.5, 0.012, C).astype(np.float32), rough=r, height=h - 0.0004 * g - 0.0010 * hole - 0.0005 * sun)


def p_pouch(t):
    u, v = t.get("u"), t.get("v")
    C, h, r = st.leather(t, "#6a3d20", "#a87646", 0.45 * step(0.80, 0.98, np.abs(u)) + 0.3 * step(0.85, 0.98, v) + 0.15, 1.1, 0.50, 102)
    k, g = st.stitch((1 - np.abs(u)) * 0.049, v * 0.12, 0.0062, 0.0040, 0.0009)
    k2, g2 = st.stitch((1 - v) * 0.12, u * 0.049, 0.0080, 0.0040, 0.0009)
    k, g = np.maximum(k, k2), np.maximum(g, g2)
    return dict(color=st.mix(st.shade(C, 1 - 0.28 * g), "#d2b17c", 0.75 * k), rough=r, height=h - 0.0004 * g)


def p_flap(t):
    C, h, r = st.leather(t, "#74431f", "#b98650", 0.6 * step(0.004, 0.0, t.hem) + 0.18, 1.1, 0.47, 103)
    k, g = st.stitch(t.hem, st.run(t.P) + t.P[:, 0], 0.0050, 0.0040, 0.0009)
    return dict(color=st.mix(st.shade(C, 1 - 0.28 * g), "#d2b17c", 0.78 * k), rough=r, height=h - 0.0004 * g + 0.0003 * k)


def p_sheath(t, own):
    C, h, r = st.leather(t, "#a1672f", "#d29c5c", 0.4 * step(0.4, 1.0, np.abs(own[:, 0]) / 0.018) + 0.15, 1.0, 0.45, 104)
    half = np.interp(-own[:, 2], [0, 0.13, 0.16], [0.0192, 0.0137, 0.004])
    d = np.where(own[:, 1] < 0.004, half - np.abs(own[:, 0]), 9)
    k, g = st.stitch(d, own[:, 2], 0.0036, 0.0036, 0.0009)
    band = step(0.0125, 0.0115, np.abs(own[:, 2] + 0.022))
    C = st.shade(C, 1 - 0.45 * step(0.0020, 0.0004, np.abs(np.abs(own[:, 2] + 0.022) - 0.012)))
    inside = own[:, 2] > 0.0030
    C = st.mix(st.shade(C, 1 - 0.28 * g), "#efd9ac", 0.8 * k)
    return dict(color=np.where(inside[:, None], C * 0.3, C).astype(np.float32), rough=r, height=h - 0.0004 * g + 0.0012 * band)


def p_pry(t, own):
    steel = st.metal(t, "#83868a", "#3a3330", 0.32, 8, 0.45)
    chip = step(0.35, 0.75, st.n_(t.P, 210, 105, 3) * 0.5 + step(0.052, 0.066, own[:, 2]) * 1.3 + 0.35 * step(0.0012, 0.0, t.edge))
    k = chip[:, None]
    C = st.shade(st.base(t, "#c1452f"), 1 + 0.05 * st.n_(t.P, 60, 106, 3))
    return dict(color=(C * (1 - k) + steel["color"] * k).astype(np.float32), rough=(0.38 * (1 - chip) + steel["rough"] * chip).astype(np.float32), metal=(steel["metal"] * chip).astype(np.float32), height=-0.0002 * chip)


def p_brass(t):
    return st.metal(t, BRASS, "#4a3317", 0.28, 1, 0.55)


def p_buckle(t):
    """The sun of the mask again, raised on the plate."""
    r = p_brass(t)
    x, y = t.P[:, 0], t.P[:, 2] - CUT["belt"].z + 0.006
    d, an = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    off = np.abs((an + 11.25) % 22.5 - 11.25)
    ray = (d > 0.0105) & (d < 0.0215) & (off < np.interp(d, [0.0105, 0.0215], [7.5, 1.5])) & (y > 0)
    sun = np.maximum(step(0.0092, 0.0084, d) * (y > 0), ray) * (t.N[:, 1] < -0.6)
    r["color"] = st.mix(st.shade(r["color"], 1 - 0.35 * (1 - sun) * (np.abs(x) < 0.030) * (np.abs(y - 0.006) < 0.019) * (t.N[:, 1] < -0.8)), "#d4a85c", 0.55 * sun)
    r["height"] = r["height"] + 0.0007 * sun
    return r


def p_gold(t):
    return st.metal(t, "#c79a45", "#5c4118", 0.24, 2, 0.35)


def p_shell(t):
    """Coral-red plastic with a brass head."""
    r = st.metal(t, "#b38b45", "#5a3d1c", 0.26, 3, 0.4)
    z = t.P[:, 2] - SHELLS[0]
    hull = z < 0.029 - 0.0172
    ribs = np.sin(np.arctan2(t.N[:, 1], t.N[:, 0]) * 24)
    m = hull[:, None]
    C = st.shade(st.base(t, "#b0392a"), 1 + 0.10 * ribs)
    return dict(color=np.where(m, C, r["color"]).astype(np.float32), rough=np.where(hull, 0.42, r["rough"]).astype(np.float32), metal=np.where(hull, 0, r["metal"]).astype(np.float32), height=np.where(hull, 0.00015 * ribs, 0).astype(np.float32))


def p_horn(t):
    C = st.shade(st.base(t, "#3a2a1d"), 1 + 0.35 * st.n_(t.P * (1, 1, 0.3), 260, 4, 3))
    return dict(color=C, rough=np.full(len(C), 0.32, np.float32), height=np.zeros(len(C), np.float32))


def p_watchstrap(t):
    C, h, r = st.leather(t, "#3a241a", "#7a5236", 0.35 * step(0.003, 0.0, t.hem), 1.0, 0.46, 61)
    k, g = st.stitch(t.hem, st.run(t.P) * 1.3, 0.0024, 0.0028, 0.0006)
    return dict(color=st.mix(C, "#b8955f", 0.7 * k), rough=r, height=h - 0.0002 * g)


def p_dial(t, own):
    x, y = own[:, 0], own[:, 1]
    r, an = np.hypot(x, y), np.arctan2(x, y)
    C = st.base(t, "#e2d7bf")
    tick = np.abs(np.mod(an / (np.pi / 6) + 0.5, 1) - 0.5) * (np.pi / 6) * r
    C = st.mix(C, "#22242c", step(0.0006, 0.0003, tick) * (r > 0.0098) * (r < 0.0122))
    for q, long, w in ((2.2, 0.0070, 0.0007), (5.5, 0.0105, 0.0005)):
        d = np.abs(x * np.cos(q) - y * np.sin(q)) + 9 * ((x * np.sin(q) + y * np.cos(q) < -0.0015) | (x * np.sin(q) + y * np.cos(q) > long))
        C = st.mix(C, "#22242c", step(w, w * 0.5, d))
    C = st.mix(C, SUN, step(0.0013, 0.0010, r))
    return dict(color=C, rough=np.full(len(x), 0.14, np.float32), height=np.zeros(len(x), np.float32))


def p_bracelet(t):
    q = t.get("turn")
    s = np.arctan2(q[:, 1], q[:, 0]) / (2 * np.pi) * 34
    r = st.metal(t, "#c79a45", "#5c4118", 0.24, 6, 0.35)
    k = np.abs(np.mod(s, 1) - 0.5) * 2
    gap = step(0.72, 0.96, k)
    r["color"] = st.shade(r["color"], 1 - 0.6 * gap)
    r["height"] = r["height"] - 0.0010 * gap
    return r


def p_lace(t):
    w = np.sin((t.P[:, 2] + t.P[:, 1]) * 2 * np.pi / 0.0016)
    return dict(color=st.shade(st.base(t, "#d9ccb0"), 1 + 0.12 * w), rough=np.full(len(w), 0.9, np.float32), height=0.0002 * w)


def p_shoe(t):
    """Two-tone shoes: cream, with brown at the toe, the heel and the laces. Above the shoe a knitted sock."""
    x, y, z = t.P.T
    foot = CUT["B"]["foot_l"][1]
    ax = np.abs(x) - foot[0] - 0.004
    top = 0.088 + 0.016 * step(foot[1] + 0.02, foot[1] + 0.07, y) + 0.020 * step(foot[1] - 0.02, foot[1] - 0.07, y)
    sock = z > top
    toe = y - 0.75 * (0.03 - np.abs(ax)) * step(0.030, 0.0, np.abs(ax)) * -1 - (-0.128)  # a wing tip that points back in the middle
    heel = (foot[1] + 0.026) - y + 0.35 * (z - 0.05)
    face = np.maximum(np.abs(ax) - np.interp(y, [-0.11, foot[1]], [0.020, 0.036]), np.maximum(-0.112 - y, y - foot[1] - 0.012))
    face = np.where((z > 0.040) & (t.N[:, 1] < 0.45), face, 9)
    d = np.minimum.reduce([toe, heel, face])
    brown = (d < 0) & ~sock
    scuff = np.clip(st.n_(t.P * (1, 0.4, 1), 60, 14, 3), 0, 1)
    cr = np.exp(-((y + 0.098) / 0.020) ** 2) * step(0.03, 0.055, z)
    crease = np.exp(-(np.abs(st.n_(t.P * (0.5, 1.6, 1.0), 85, 15, 2)) / 0.10) ** 2) * cr
    wear = 0.40 * step(-0.17, -0.21, y) * (0.3 + scuff) + 0.30 * step(0.045, 0.0, z) * scuff + 0.25 * crease
    C1, h1, r1 = st.leather(t, "#d8ccb2", "#a8977a", wear, 0.8, 0.42, 6)
    C2, h2, r2 = st.leather(t, "#6b3a1d", "#a8733f", wear, 1.0, 0.36, 7)
    m = brown[:, None]
    C, h, r = np.where(m, C2, C1), np.where(brown, h2 + 0.0007, h1), np.where(brown, r2, r1)
    k, g = st.stitch(np.where(brown, np.abs(d), 9), st.run(t.P) + 0.5 * t.P[:, 1], 0.0032, 0.0034, 0.0008)
    k2, g2 = st.stitch(np.where(brown, np.abs(d), 9), st.run(t.P) + 0.5 * t.P[:, 1] + 0.0017, 0.0062, 0.0034, 0.0008)
    k, g = np.maximum(k, k2), np.maximum(g, g2)
    # a row of punched holes along the brown edge
    s = st.run(t.P) + 0.5 * t.P[:, 1]
    dot = step(0.0014, 0.0009, np.hypot(np.where(brown, np.abs(d), 9) - 0.0095, (np.mod(s / 0.0075, 1) - 0.5) * 0.0075))
    slit = np.where((np.abs(ax) < 0.02) & (t.N[:, 1] < 0.45) & (y > -0.095) & (y < foot[1] + 0.01) & (z > 0.05), np.abs(np.abs(ax) - 0.0075), 9)
    cut = np.maximum(step(0.0013, 0.0002, np.abs(d)), step(0.0014, 0.0003, slit))
    C = st.shade(C, 1 - 0.24 * g - 0.40 * cut - 0.30 * crease - 0.70 * dot)
    C = st.mix(C, "#e6d6b4", 0.7 * k)
    h = h - 0.0003 * g - 0.0006 * cut - 0.0009 * crease - 0.0009 * dot
    dust = step(0.06, -0.01, z) * (0.35 + 0.35 * st.n_(t.P, 26, 18, 3))
    C = st.mix(C, "#93805e", np.clip(dust, 0, 0.45))
    # the sock
    yarn, _, _ = st.knit(np.arctan2(x - np.sign(x) * foot[0], -(y - foot[1])) * 0.045, z, 0.0030, 0.0026)
    Cs = st.shade(st.base(t, INK), 0.70 + 0.45 * yarn)
    Cs = st.mix(Cs, CORAL, 0.9 * (np.abs(np.mod(z / 0.030, 1) - 0.5) < 0.10))
    m = sock[:, None]
    lip = step(0.0030, 0.0, np.abs(z - top))
    return dict(color=(np.where(m, Cs, C) * (1 - 0.35 * lip[:, None])).astype(np.float32), rough=np.where(sock, 0.92, np.clip(r + 0.25 * np.clip(dust, 0, 1), 0, 0.95)).astype(np.float32), height=np.where(sock, 0.0004 * yarn - 0.0022, h).astype(np.float32))


def p_sole(t):
    C, h, r = st.leather(t, "#4a2f1d", "#8a6a48", 0.4 * step(0.4, 1.0, np.abs(t.N[:, 2])), 1.0, 0.62, 8)
    k, g = st.stitch(t.edge, st.run(t.P), 0.0026, 0.0040, 0.0009)
    C = st.mix(C, "#cbb58c", 0.6 * k * (t.N[:, 2] > 0.6))
    return dict(color=st.mix(C, "#93805e", 0.20), rough=r, height=h)


CUT, SIDE, LEG, STRAPS, SHELLS = {}, [], [], {}, []


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, body, hand, face = pieces()
    return H, B, a.sheets(body=(body, res), gloves=(hand, res // 2), mask=(face, res // 2))
