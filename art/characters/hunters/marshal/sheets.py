"""The Marshal's game pieces and how each one is painted."""
import numpy as np
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import fit
import sew
import shapes
import skel
import stuff as st
import where
from hunters.marshal import clothes as mc
from skinpaint import rgb, step


def pieces():
    H, B = mc.stand()
    bx, bF, bW = c.surface(H, 1)
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    waist, neck = B["pelvis"][1], B["neck_01"][1]
    shirt, jeans, vest, scarf, hat, boots, gloves, belt = (where.load("marshal", k) for k in ("shirt", "jeans", "vest", "scarf", "hat", "boots", "gloves", "belt"))
    # the belt is rigid, so what it holds goes with the hips
    held = lambda q, W, off, on: W + step(waist[2] + off, waist[2] + on, q["x"][:, 2:]) * (np.eye(len(names))[n["pelvis"]] - W)
    vest = {**vest, "x": under_belt(vest["x"], vest["F"], belt, waist[2] + 0.10)}
    vest = {**vest, "W": held(vest, sew.stiff(vest["W"], names), 0.14, 0.05)}
    out = []

    # ---- neckerchief first: the shirt has to stay under it
    x, F = seated(scarf, vest, np.array([0, neck[1] - 0.018])), scarf["F"]
    front = np.abs(scarf["theta"] - np.pi) > np.radians(100)  # the rest already lies as it should
    x, _ = fit.tuck(x, F, vest, 0.0045, 0.05, front)
    edge = cKDTree(vest["x"][c.border(vest["F"], len(vest["x"])) > 0]).query(x)[0]
    x = c.relax(x, F, 12, 0.5, hold=step(0.010, 0.024, edge))  # no torn step where it slips under the leather
    x, _ = fit.tuck(x, F, vest, 0.0045, 0.05, front)
    k = fit.tuck(x, F, vest, 0.0045, 0.05)[1]
    F = F[~sew.hidden(F, (k > 0) & (edge > 0.018))]
    tied = c.compact(x, F, scarf["theta"], scarf["q"], scarf["rest"])

    # ---- shirt: only what shows. The vest and the neckerchief press it flat.
    x, F = shirt["x"], shirt["F"]
    x = sew.open_armpits(x, shirt["rest"], B)
    arm = shirt["arm"]
    under = x[:, 2] < B["upperarm_l"][1][2] - 0.06  # The sleeve that hangs beside the armhole is not under the leather.
    x, k = fit.tuck(x, F, vest, 0.0035, 0.09, arm < np.where(under, 0.55, 0.92))
    x, _ = fit.tuck(x, F, dict(x=tied[0], F=tied[1]), 0.0025, 0.03, arm < 0.30)
    stree = c.bvh(x, F)
    rim = vest["x"][c.border(vest["F"], len(vest["x"])) > 0]
    edge, i = cKDTree(rim).query(x)
    # A raised arm pulls the shirt out of the armhole, so there it goes on for a hand's width under the leather.
    hole = (np.abs(rim[i, 0]) > 0.085) & (rim[i, 2] > waist[2] + 0.12)
    x = x - c.normals(x, F) * (0.0045 * k * step(0.012, 0.040, edge))[:, None]
    hide = ((k > 0) & (edge > np.where(hole, 0.055, 0.016))) | (x[:, 2] < waist[2] + 0.03)
    G = sew.largest_parts(F[~sew.hidden(F, hide)], len(x))
    W = fit.together(x, shirt["W"], k, vest, edge, np.where(hole, -0.030, -0.004), 0.004)
    x, G, W, rest, arm, k, edge, hole = c.compact(x, G, W, shirt["rest"], arm, k, edge, hole)
    W = sew.ease_weights(x, G, W, (k > 0) | (edge < 0.02) & hole, reach=0.045, it=70)
    hs = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G), arm=arm, down=np.maximum(fit.frac(x, B, "lowerarm_l"), fit.frac(x, B, "lowerarm_r")) * (arm > 0.5))
    y, T = a.lighter(x, G, 4050)
    m = y[T].mean(1)
    ra, rr = sew.nearest(x, m, arm, rest)
    # sleeves open flat along the underside
    lab = np.where(m[:, 1] < neck[1] + 0.005, 0, 1)
    for s, k0 in (("l", 2), ("r", 5)):
        u0, u1 = B["upperarm_" + s][1], B["upperarm_" + s][2]
        ax = (u1 - u0) / np.linalg.norm(u1 - u0)
        out_ = np.array([1.0 if s == "l" else -1.0, 0, 0.6])
        e1 = out_ - ax * (out_ @ ax)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(ax, e1)
        an = np.degrees(np.arctan2((m - u0) @ e2, (m - u0) @ e1))
        # past the elbow, measure round the forearm instead
        el = B["lowerarm_" + s][1]
        fa = B["lowerarm_" + s][2] - el
        fa = fa / np.linalg.norm(fa)
        f1 = e1 - fa * (e1 @ fa)
        f1 /= np.linalg.norm(f1)
        f2 = np.cross(fa, f1)
        below = (m - el) @ (ax + fa) > 0
        an = np.where(below, np.degrees(np.arctan2((m - el) @ f2, (m - el) @ f1)), an)
        sec = np.where(an < -60, 0, np.where(an < 60, 1, 2))
        me = (ra > 0.42) & ((m[:, 0] > 0) == (s == "l"))
        lab = np.where(me, k0 + sec, lab)
    lab = a.tidy(lab, T)
    out.append(a.Piece("shirt", y, T, hs, lab, p_shirt, 1.0, [(2, 3), (3, 4), (5, 6), (6, 7)], W=sew.nearest(x, y, W)[0]))

    # ---- jeans, tucked into the boots
    x, F = jeans["x"], jeans["F"]
    up = boots["kind"] == 0
    bb = dict(x=boots["x"], F=boots["F"][up[boots["F"]].all(1)])
    x, k = fit.tuck(x, F, bb, 0.0045, 0.05)
    top = 0.335
    hide = (x[:, 2] < top - 0.030) | (x[:, 2] > waist[2] + 0.010)
    G = F[~sew.hidden(F, hide)]
    x, G, W, rest = c.compact(x, G, held(jeans, jeans["W"], -0.085, -0.028), jeans["rest"])
    hj = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G))
    y, T = a.lighter(x, G, 3400)
    m = y[T].mean(1)
    z = m[:, 2]
    kn, hp, an = B["calf_l"][1], B["thigh_l"][1], B["foot_l"][1]
    LEG_SIDE[:] = [an[2], kn[2], hp[2]], [an[1] + 0.004, kn[1] + 0.004, hp[1] + 0.004]
    lab = (m[:, 0] < 0) * 2 + (m[:, 1] > np.interp(z, *LEG_SIDE))
    out.append(a.Piece("jeans", y, T, hj, a.tidy(lab, T), p_jeans, 0.95, W=sew.nearest(x, y, W)[0]))

    # ---- vest
    x, F = vest["x"], vest["F"]
    hv = a.hi(x, F, rest=vest["rest"], ridge=sew.ridges(x, F))
    y, T = a.lighter(x, F, 2250)
    m = y[T].mean(1)
    VEST_SIDE[:] = [waist[2], neck[2] - 0.12, neck[2]], [waist[1] + 0.01, neck[1] + 0.02, neck[1] + 0.012]
    lab = (m[:, 1] > np.interp(m[:, 2], *VEST_SIDE)).astype(int)
    wv = sew.nearest(x, y, vest["W"])[0]
    # inside of the edges, so that the leather has thickness
    N = c.normals(y, T)
    b = c.border(T, len(y)) > 0
    lab = a.tidy(lab, T)
    out.append(a.Piece("vest", y, T, hv, lab, p_vest, 1.15, W=wv))
    N = sew.blend(y, N, 0.012)  # at the sharp corner beside the neck too
    e = sew.rim(y, T, N / np.linalg.norm(N, axis=1, keepdims=True), 0.0045)
    out.append(a.Piece("vest edge", *e, a.hi(e[0], e[1]), np.zeros(len(a.tris(e[1])), int), lambda t: p_edge(t), 0.7, W=sew.nearest(y, e[0], wv)[0]))

    # ---- neckerchief
    x, F, th, q, rest = tied
    hk = a.hi(x, F, rest=rest, q=q.astype(np.float32), s=np.stack([np.sin(th), -np.cos(th)], 1).astype(np.float32), ridge=sew.ridges(x, F))
    y, T = a.lighter(x, F, 2350)
    m = y[T].mean(1)
    th, = sew.nearest(x, m, th)
    th2 = np.mod(th + np.pi, 2 * np.pi)  # cut at the nape
    lab = np.clip((th2 / (2 * np.pi / 3)).astype(int), 0, 2)
    bw = sew.nearest(bx, y, bW)[0].copy()
    dv, iv = cKDTree(vest["x"]).query(y)
    k = step(0.06, 0.025, dv)[:, None]
    bw = sew.blend(y, bw, 0.04) * (1 - k) + vest["W"][iv] * k
    out.append(a.Piece("scarf", y, T, hk, a.tidy(lab, T), p_scarf, 1.1, [(0, 1), (1, 2)], W=bw))

    # ---- hat: a regular mesh taken from the detailed one, the underside of the brim, and the edge between them
    x, F, row = hat["x"], hat["F"], hat["row"]
    N = c.normals(x, F)
    hh = a.hi(x, F, rest=hat["rest"], row=row.astype(np.float32), ridge=sew.ridges(x, F, 8))
    nu = int((row == 0).sum())
    cols = np.arange(0, nu, 4)
    pick = [2, 6, 9, 11, 13, 15, 18, 21, 24, 26, 28, 31, 35, 38, 41]
    ring = lambda r: np.array([x[k * nu + cols] for k in r]).reshape(-1, 3)
    y, T = ring(pick), a.tris(shapes.grid(len(cols), len(pick))[:, ::-1])
    cap = np.stack([np.zeros(len(cols) - 2, int), np.arange(1, len(cols) - 1), np.arange(2, len(cols))], 1)
    T = np.concatenate([T, cap])
    m = y[T].mean(1)
    mr, mt = sew.nearest(x, m, row, hat["theta"])
    r_of = np.repeat(pick, len(cols))
    mr = r_of[T].mean(1)
    mt = np.mod(np.arctan2(m[:, 0] - x[:, 0].mean(), -(m[:, 1] - x[:, 1].mean())) + np.pi, 2 * np.pi)
    lab = np.where(mr < 13, 0, np.where(mr < 26, 1 + np.clip((mt / (2 * np.pi / 3)).astype(int), 0, 2), 4))
    out.append(a.Piece("hat", y, T, hh, lab, p_hat, 1.25, [(1, 2), (2, 3)], bone="head"))
    low = [28, 31, 35, 38, 41]
    un = np.concatenate([(x - N * 0.0028)[k * nu + cols] for k in low])
    uh = (row >= 26)
    ux, uF, ur, urow = c.compact(x - N * 0.0028, F[uh[F].all(1)][:, ::-1], hat["rest"], row)
    out.append(a.Piece("hat under", un, a.tris(shapes.grid(len(cols), len(low))), a.hi(ux, uF, rest=ur, row=urow.astype(np.float32), ridge=np.zeros(len(ux), np.float32)),
                       np.zeros(2 * len(cols) * (len(low) - 1), int), p_hat, 0.9, bone="head"))
    q = np.arange(len(cols))
    ex = np.concatenate([x[41 * nu + cols], (x - N * 0.0028)[41 * nu + cols]])
    eF = np.stack([q + len(q), (q + 1) % len(q) + len(q), (q + 1) % len(q), q], 1)
    out.append(a.Piece("hat edge", ex, a.tris(eF), a.hi(ex, eF), np.tile((q > 0) + (q > 19).astype(int), 2), p_hatedge, 0.8, [(1, 2)], bone="head"))

    # ---- boots
    for s in (1, -1):
        for kind, count in ((0, 820), (1, 180), (2, 90)):
            me = (boots["kind"] == kind) & (boots["side"] == s)
            bxx, bF_, = c.compact(boots["x"], boots["F"][me[boots["F"]].all(1)])[:2]
            y, T = a.lighter(bxx, bF_, count)
            m = y[T].mean(1)
            if kind == 0:
                hb = a.hi(bxx, bF_)
                mid = 0.192 + np.interp(m[:, 2], [0.12, 0.34], [0, -0.012])
                lab = a.tidy((np.abs(m[:, 0]) > mid).astype(int), T, 3, 20)
            else:
                T, lab = sew.flat_sides(y, T, open_top=kind == 2)
                hb = a.hi(y, T)
            bw = sew.nearest(bx, np.column_stack([y[:, :2], np.maximum(y[:, 2], 0.004)]), bW)[0]
            out.append(a.Piece(f"boot{kind}{s}", y, T, hb, lab, (p_boot, p_sole, p_heel)[kind], (1.05, 0.55, 0.75)[kind], W=sew.blend(y, bw, 0.03)))

    # ---- belt, buckle, cartridges, buttons, badge
    x, F = belt["x"], belt["F"]
    nb = len(F) // 5
    lab = np.zeros(len(a.tris(F)), int)
    ang = np.arctan2(x[F].mean(1)[:, 0], (x[F].mean(1)[:, 1] - belt["C"][1]))
    lab = np.tile(np.clip(((ang + np.pi) / (2 * np.pi / 3)).astype(int), 0, 2), 2)
    # drop the inside face
    out.append(a.Piece("belt", x, a.tris(F), a.hi(x, F, rest=x), lab, p_belt, 1.0, [(0, 1), (1, 2)], bone="pelvis"))
    r0 = belt["r"]
    Cc = belt["C"]
    zb = float(belt["z"])

    def at(th, lift):
        r = np.interp(np.mod(th, 2 * np.pi), belt["th"], r0) + lift
        return np.array([Cc[0] + r * np.sin(th), Cc[1] - r * np.cos(th), zb])
    bk = sew.buckle()
    p = at(0.0, 0.0045)
    out.append(sew.solid("buckle", bk[0] @ sew.frame((0, -1, 0)).T + p, bk[1], p_brass, 1.2, "pelvis"))
    for i, th in enumerate(np.radians([62, 71, 80, 89, 98, 107, 116])):
        d = np.array([np.sin(th), -np.cos(th), 0])
        cx, cF = cartridge()
        out.append(sew.solid(f"round{i}", cx + at(th, 0.0078), cF, p_round, 0.8, "pelvis"))
        lx, lF = loop_()
        out.append(sew.solid(f"loop{i}", lx @ sew.frame(d).T + at(th, 0.0045), lF, lambda t: p_edge(t, "#4a2c1b"), 0.6, "pelvis"))
    # vest buttons sit on the front line
    vt = c.bvh(vest["x"], vest["F"])
    from mathutils import Vector
    zs = [*np.linspace(waist[2] + 0.085, waist[2] + 0.212, 4), waist[2] + 0.275, waist[2] + 0.485]
    for i, z_ in enumerate(zs):
        h, nr, *_ = (vt if i < 4 else stree).ray_cast(Vector((0.0, -1, z_)), Vector((0, 1, 0)))
        while h.y > waist[1]:  # through the open neck: lower, until there is leather in front
            z_ -= 0.004
            h, nr, *_ = vt.ray_cast(Vector((0.0, -1, z_)), Vector((0, 1, 0)))
        bt = sew.button()
        if i > 3:
            bt = (bt[0] * 0.62, bt[1])
        o_ = sew.solid(f"button{i}", bt[0] @ sew.frame(nr).T + np.array(h), bt[1], p_horn, 1.0, None)
        o_.W = np.repeat(sew.nearest(vest["x"], np.array(h)[None], vest["W"])[0], len(o_.x), 0)
        out.append(o_)
    h, nr, *_ = vt.ray_cast(Vector((0.107, -1, waist[2] + 0.335)), Vector((0, 1, 0)))
    bd = sew.badge()
    o_ = sew.solid("badge", bd[0] @ sew.frame(nr).T + np.array(h) + np.array(nr) * 0.001, bd[1], p_star, 1.6, None)
    o_.W = np.repeat(sew.nearest(vest["x"], np.array(h)[None], vest["W"])[0], len(o_.x), 0)
    out.append(o_)

    # ---- gloves on their own sheet
    hand = sew.glove(gloves, B, p_glove)
    return H, B, out, [hand]


def seated(scarf, vest, centre, deep=0.020):
    """The neckerchief round the nape and over the shoulders goes on under the leather, so no gap opens between the two."""
    turn = lambda p: np.arctan2(p[..., 0] - centre[0], p[..., 1] - centre[1])  # 0 at the nape
    y = scarf["x"].reshape(-1, int((scarf["q"] == 0).sum()), 3).copy()
    v, F = vest["x"], vest["F"]
    rim = v[c.border(F, len(v)) > 0]
    rim = rim[np.hypot(*(rim[:, :2] - centre).T) < 0.150]
    rim = rim[rim[:, 2] > y[0, :, 2].max() - 0.075]
    b = np.radians(np.arange(-116, 117, 2.0))
    near = np.exp(-((turn(rim)[None] - b[:, None]) / 0.06) ** 2) + 1e-9
    edge = near @ rim / near.sum(1, keepdims=True)
    tree, N = cKDTree(v), c.normals(v, F)
    goal = []
    for p in edge:  # just under the neckline, then a step on under the leather, away from the edge
        i = tree.query_ball_point(p, 0.030)
        d = v[i].mean(0) - p
        d /= np.linalg.norm(d)
        n = N[i].mean(0)
        n -= d * (n @ d)
        n /= np.linalg.norm(n)
        q = p + d * deep
        j = tree.query(q, k=4)[1]
        goal.append((p - n * 0.0065 - d * 0.001, q - n * ((q - v[j].mean(0)) @ n + 0.0065)))
    goal = np.array(goal)
    for _ in range(6):
        goal[1:-1] = (goal[:-2] + 2 * goal[1:-1] + goal[2:]) / 4
    first = int(len(y) * 0.40)  # the roll above stays as it fell
    t = turn(y[-1])
    under, end = (np.stack([np.interp(t, b, goal[:, j, k]) for k in range(3)], 1) for j in (0, 1))
    s = np.linspace(0, 1, len(y) - first)[:, None, None]
    way = np.where(s < 0.5, y[first] + (under - y[first]) * 2 * s, under + (end - under) * (2 * s - 1))
    y[first:] += (way - y[first:]) * step(np.radians(116), np.radians(100), np.abs(t))[None, :, None]
    y = y.reshape(-1, 3)
    # where it dives under the leather, on top of the shoulder, it lies smooth
    calm = np.interp(np.degrees(np.abs(turn(y))), [0, 80, 112, 128], [0.4, 1, 1, 0])
    return c.relax(y, scarf["F"], 12, 0.5, hold=1 - calm)


def under_belt(x, F, belt, start):
    """The gun belt goes over the vest: from the height `start` down, bring the hem to the middle of the belt and hold it in."""
    C, z = belt["C"], float(belt["z"])
    turn = lambda p: np.mod(np.arctan2(p[:, 0] - C[0], -(p[:, 1] - C[1])), 2 * np.pi)
    b = x[(c.border(F, len(x)) > 0) & (x[:, 2] < start)]
    k = np.argsort(turn(b))
    hem = np.interp(turn(x), turn(b)[k], b[k, 2], period=2 * np.pi)
    low = np.clip((start - x[:, 2]) / (start - hem), 0, 1.2)
    y = x.copy()
    y[:, 2] = np.where(low > 0, start - low * (start - z), x[:, 2])
    r = np.hypot(x[:, 0] - C[0], x[:, 1] - C[1])
    most = np.interp(turn(x), belt["th"], belt["r"], period=2 * np.pi) - 0.002
    held = r + step(z + 0.060, z + 0.024, y[:, 2]) * np.minimum(most - r, 0)
    y[:, :2] = C + (x[:, :2] - C) * (held / r)[:, None]
    return y


def cartridge():
    v, f = sew.lathe([(0.0004, -0.0215), (0.0062, -0.0212), (0.0062, -0.0198), (0.0056, -0.0190), (0.0056, 0.0110), (0.0052, 0.0118), (0.0049, 0.0160), (0.0030, 0.0205), (0.0004, 0.0215)], 10)
    return v, f


def loop_(w=0.0155, h=0.019):
    th = np.linspace(-1, 1, 7)
    X = np.stack([th * w / 2, 0 * th, 0.0105 * np.sqrt(np.clip(1 - th ** 4, 0, 1))], 1)
    V = np.concatenate([X + (0, -h / 2, 0), X + (0, h / 2, 0)])
    i = np.arange(6)
    return V, np.stack([i, i + 1, i + 8, i + 7], 1)


# ---------------------------------------------------------------- how each piece is painted

def p_shirt(t):
    C, h, r = st.cotton(t)
    rd = t.get("ridge")
    C = st.mix(C, "#ddd0b4", np.clip(rd * 160, 0, 0.35))
    C = st.mix(C, "#8d7a5c", np.clip(-rd * 130, 0, 0.35))  # dust gathers in the folds
    big = st.n_(t.Q, 6, 21, 4, 0.6)
    down = t.get("down")
    C = st.mix(C, "#8b7450", 0.32 * step(0.1, 1.3, big + 0.8 * step(0.05, 0.4, down)))
    x, y, z = t.P.T
    nk = NECK
    sh = np.where(t.get("arm") > 0.85, np.abs(x) * 1.2 + 0.8 * np.abs(z), np.arctan2(y - nk[1], z - nk[2] + 0.12) * 0.10)
    k, g_ = st.stitch(t.hem, sh, 0.006, 0.0035)
    top = mc.collar_top(y, nk) - z
    band = np.where(np.abs(x) < 0.12, np.abs(top - 0.030), 9)
    near = (np.abs(x) < 0.12) & (top < 0.030)
    fr = (y < nk[1] - 0.02) & ~near
    pl = np.where(fr, np.abs(np.abs(x) - 0.0155), 9)
    k2, g2 = st.stitch(pl, z, 0.0, 0.0035)
    k3, g3 = st.stitch(band, np.arctan2(x, -(y - nk[1])) * 0.07, 0.003, 0.0035)
    k, g_ = np.maximum.reduce([k, k2, k3]), np.maximum.reduce([g_, g2, g3])
    edge = np.maximum(step(0.0016, 0.0003, np.where(fr, np.abs(x - 0.0185), 9)), step(0.0016, 0.0003, band))
    C = st.shade(C, 1 - 0.30 * edge)
    h = h + 0.0010 * (fr & (np.abs(x) < 0.0185)) + 0.0010 * near
    C = st.mix(C, "#a08c66", 0.55 * k)
    h = h - 0.00012 * g_ + 0.00010 * k
    return dict(color=C, rough=r, height=h)


def p_jeans(t):
    Q = t.Q
    t.seam = np.minimum(across(t, LEG_SIDE), np.where(t.P[:, 2] > 0.80, np.abs(t.P[:, 0]) / np.sqrt(np.clip(1 - t.N[:, 0] ** 2, 0.02, 1)), 9))
    x, y, z = Q.T
    rd = t.get("ridge")
    w = mc.stand_z
    ax = np.abs(x)
    front = step(0.01, -0.03, t.N[:, 1])
    legx = np.interp(z, [0.3, 0.54, 0.9], [0.165, 0.150, 0.095])
    thigh = np.exp(-((ax - legx - 0.005) / 0.040) ** 2) * front * np.exp(-((z - 0.72) / 0.17) ** 2)
    knee = np.exp(-((ax - legx) / 0.040) ** 2 - ((z - 0.53) / 0.060) ** 2) * front
    seat = np.exp(-((ax - 0.085) / 0.050) ** 2 - ((z - 0.86) / 0.060) ** 2) * (1 - front)
    # whiskers fan out from the crotch
    a_ = np.arctan2(z - 0.905, ax - 0.005 + 1e-6)
    d_ = np.hypot(z - 0.905, ax)
    wh = np.clip(np.sin(a_ * 17 + 1.2 * st.n_(Q, 14, 5)), 0, 1) ** 2 * step(0.03, 0.06, d_) * step(0.17, 0.09, d_) * front
    C, h, r = st.denim(t, worn=0.42 * thigh + 0.50 * knee + 0.30 * seat + 0.22 * wh, ridge=np.clip(rd * 90, -0.10, 0.25))
    seam = t.seam
    rn = z * 1.04
    # rope-like fading along the thick seams
    rope = 0.5 + 0.5 * np.sin(rn * 700 + 2 * st.n_(Q, 60, 6))
    C = st.mix(C, "#93a3b4", 0.38 * rope * step(0.0090, 0.0015, seam))
    C = st.shade(C, 1 - 0.45 * step(0.0014, 0.0002, seam))
    k, g_ = st.stitch(seam, rn, 0.0065, 0.0042, 0.0009)
    h = h + 0.00045 * step(0.0090, 0.0075, seam) - 0.0006 * step(0.0018, 0.0002, seam) + 0.00012 * rope * step(0.012, 0.0, seam)
    # pockets and fly, drawn on the cloth
    lines = []
    fr = t.N[:, 1] < 0
    top = float(mc.WAIST)
    scoop = st.smooth([(0.150, top - 0.105), (0.120, top - 0.100), (0.092, top - 0.075), (0.082, top - 0.020)])
    d1, s1 = st.line(np.stack([ax, z], 1), scoop)
    d1 = np.where(fr, d1, 9)
    fly = st.smooth([(-0.040, top - 0.005), (-0.040, top - 0.095), (-0.028, top - 0.130), (-0.002, top - 0.142)])
    d2, s2 = st.line(np.stack([x, z], 1), fly)
    d2 = np.where(t.N[:, 1] < -0.45, d2, 9)  # not on the inside of the thighs
    pk = [(0.040, top - 0.075), (0.128, top - 0.070), (0.124, top - 0.165), (0.082, top - 0.198), (0.044, top - 0.170), (0.040, top - 0.075)]
    d3, s3 = st.line(np.stack([ax, z], 1), pk)
    inside = (ax > 0.040) & (ax < 0.128) & (z < top - 0.072) & (z > top - 0.198 + 0.55 * np.abs(ax - 0.084))
    d3 = np.where(~fr, d3, 9)
    arc = st.smooth([(0.046, top - 0.120), (0.064, top - 0.134), (0.084, top - 0.118), (0.104, top - 0.134), (0.123, top - 0.120)])
    d4, s4 = st.line(np.stack([ax, z], 1), arc)
    d4 = np.where(~fr, d4, 9)
    for d, s_, at in ((d1, s1, 0.0), (d1, s1, 0.0060), (d2, s2, 0.0), (d2, s2, 0.0050), (d3, s3, 0.003), (d3, s3, 0.0085), (d4, s4, 0.0)):
        if at and d is d3:
            d = np.where(inside, d, 9)
        kk, gg = st.stitch(d, s_, at, 0.0042, 0.0009)
        k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
    h = h + 0.0009 * (inside & ~fr) * step(0.0, 0.002, d3)
    C = st.mix(C, "#93a3b4", 0.35 * step(0.003, 0.0, d3) + 0.30 * step(0.003, 0.0, d1))
    C = st.shade(C, 1 - 0.25 * g_)
    C = st.mix(C, "#ad7a42", 0.80 * k)
    h = h - 0.00022 * g_ + 0.0003 * k
    # trail dust below the knee
    dust = step(0.62, 0.34, z) * (0.35 + 0.30 * st.n_(Q, 16, 8, 3)) + 0.16 * step(0.2, 1.2, st.n_(Q, 7, 9, 3))
    C = st.mix(C, "#9a8463", np.clip(dust, 0, 0.5))
    return dict(color=C, rough=r, height=h)


def p_vest(t):
    rd = t.get("ridge")
    x, y, z = t.P.T
    t.seam = across(t, VEST_SIDE)
    fr = t.N[:, 1] < 0.1
    wst = float(mc.WAIST)
    wear = 0.75 * step(0.007, 0.0, t.hem) + np.clip(rd * 150, 0, 0.35) + 0.25 * step(0.010, 0.0, t.seam)
    C, h, r = st.leather(t, "#4a2a1a", "#8f6340", wear, 1.0, 0.50, 3)
    k, g_ = st.stitch(t.hem, st.run(t.P), 0.0065, 0.0046, 0.0010)
    k2, g2 = st.stitch(t.seam, st.run(t.P), 0.0060, 0.0046, 0.0010)
    k, g_ = np.maximum(k, k2), np.maximum(g_, g2)
    # the front edge that laps over, two welt pockets, darts and the back yoke
    fold = np.where(fr & (z < wst + 0.262), np.abs(x + 0.014), 9)
    lap = fr & (x > -0.014) & (x < 0.03) & (z < wst + 0.262)
    k3, g3 = st.stitch(np.where(x > -0.014, fold, 9), z, 0.0062, 0.0046, 0.0010)
    ax = np.abs(x)
    we = np.stack([ax, z], 1)
    dw, sw = st.line(we, [(0.058, wst + 0.128), (0.122, wst + 0.138)])
    dw = np.where(fr, dw, 9)
    welt = step(0.0095, 0.0085, dw)
    k4, g4 = st.stitch(dw, sw + 0.3, 0.0085, 0.0046, 0.0010)
    yk, sy = st.line(np.stack([ax, z], 1), st.smooth([(0.0, wst + 0.392), (0.06, wst + 0.402), (0.12, wst + 0.415), (0.20, wst + 0.425)]))
    yk = np.where(fr, 9, yk)
    k5, g5 = st.stitch(np.where(z > wst + 0.392 + 0.16 * ax, yk, 9), sy, 0.0055, 0.0046, 0.0010)
    cb = np.where(fr | (z > wst + 0.392), 9, np.abs(x))
    k6, g6 = st.stitch(cb, z, 0.0050, 0.0046, 0.0010)
    for a_, b_ in ((k3, g3), (k4, g4), (k5, g5), (k6, g6)):
        k, g_ = np.maximum(k, a_), np.maximum(g_, b_)
    cut = np.maximum.reduce([step(0.0016, 0.0003, fold), step(0.0014, 0.0003, np.abs(dw - 0.0095)) * 0.7, step(0.0013, 0.0002, dw), step(0.0016, 0.0003, yk), step(0.0016, 0.0003, cb), step(0.0016, 0.0003, t.seam)])
    C = st.shade(C, 1 - 0.50 * cut)
    C = st.mix(C, "#8f6340", 0.35 * step(0.005, 0.001, fold) * lap + 0.25 * step(0.004, 0.001, np.abs(dw - 0.0085)))
    h = h - 0.0008 * cut + 0.0016 * lap + 0.0010 * welt + 0.0007 * np.where(z > wst + 0.392 + 0.16 * ax, 1, 0) * (~fr) - 0.0004 * g_ + 0.0003 * k
    C = st.shade(C, 1 - 0.30 * g_)
    C = st.mix(C, "#b08a55", 0.85 * k)
    # dust on the shoulders and belly
    C = st.mix(C, "#8d7455", 0.22 * step(0.2, 1.3, st.n_(t.P, 12, 30, 3) + 0.6 * np.clip(t.N[:, 2], 0, 1)))
    return dict(color=C, rough=r + 0.10 * k, height=h)


def across(t, side):
    """Distance along the cloth to the line where front and back are sewn together."""
    d = t.P[:, 1] - np.interp(t.P[:, 2], *side)
    return np.abs(d) / np.sqrt(np.clip(1 - t.N[:, 1] ** 2, 0.02, 1))


def p_edge(t, col="#5a3a26"):
    C, h, r = st.leather(t, col, "#8f6340", 0.35, 0.6, 0.60, 5)
    return dict(color=C, rough=r, height=h)


def p_scarf(t):
    q, s = t.get("q"), t.get("s")
    rd = t.get("ridge")
    th = np.arctan2(s[:, 0], -s[:, 1])  # 0 in front
    L = 0.050 + 0.155 * np.clip(1 - np.abs(th) / np.pi / 0.70, 0, 1) ** 1.15
    U, V = th * (0.080 + 0.62 * q * L), (1 - q) * L
    big = st.n_(t.Q, 10, 2, 3)
    w = st.n_(t.Q, 900, 3, 2)
    C = st.shade(st.base(t, "#a8321c"), 1 + 0.10 * big + 0.06 * w)
    C = st.mix(C, "#c65a3c", np.clip(0.25 + rd * 120, 0, 0.55))
    # printed pattern: a border and rows of small dots with a ring round every other one
    P = 0.021
    row = np.floor(V / P)
    u = np.mod(U / P + 0.5 * np.mod(row, 2), 1) - 0.5
    v = np.mod(V / P, 1) - 0.5
    d = np.hypot(u, v) * P
    odd = np.mod(np.floor(U / P + 0.5 * np.mod(row, 2)) + row, 2)
    dot = step(0.0024, 0.0016, d) + step(0.0010, 0.0005, np.abs(d - 0.0055)) * (odd > 0.5)
    border = step(0.0012, 0.0007, np.abs(V - 0.0085)) + step(0.0024, 0.0019, np.abs(V - 0.0135))
    ink = np.clip(dot * (V > 0.018) + border, 0, 1) * (0.80 + 0.2 * w)
    C = st.mix(C, "#e6d9c2", 0.86 * ink)
    C = st.mix(C, "#7d5a3e", 0.14 * step(0.2, 1.4, st.n_(t.Q, 9, 12, 3)))
    k, g_ = st.stitch(t.hem, st.run(t.P), 0.0040, 0.0035, 0.0008)
    C = st.shade(C, 1 - 0.18 * g_)
    return dict(color=C, rough=np.full(len(C), 0.72, np.float32), height=0.00004 * w - 0.0002 * g_)


def p_hat(t):
    z = t.Q[:, 2]
    row = t.get("row")
    rd = t.get("ridge")
    C, h, r = st.felt(t, "#5f4430")
    band = step(0.0, 0.002, z - 0.0035) * step(0.0295, 0.0275, z) * (row < 27.5) * (row > 12)
    # sweat has darkened the felt above the band, and the crease is rubbed pale
    sweat = step(0.066, 0.030, z + 0.012 * st.n_(t.Q, 22, 7, 3)) * (row < 27) * (row > 12)
    C = st.mix(C, "#3b281b", 0.55 * sweat)
    C = st.mix(C, "#8e6f50", np.clip(rd * 90, 0, 0.30))
    b = t
    Cb, hb, rb = st.leather(b, "#35201a", "#7a553a", 0.8 * step(0.0025, 0.0, np.minimum(np.abs(z - 0.0045), np.abs(z - 0.0285))), 1.0, 0.48, 9)
    th = np.arctan2(t.Q[:, 0], -t.Q[:, 1])
    k, g_ = st.stitch(np.minimum(np.abs(z - 0.0085), np.abs(z - 0.0245)), th * 0.09, 0.0, 0.0036, 0.0007)
    Cb = st.mix(st.shade(Cb, 1 - 0.25 * g_), "#8f7046", 0.75 * k)
    m = band[:, None]
    C = C * (1 - m) + Cb * m
    h = h * (1 - band) + (hb + 0.0015 - 0.0003 * g_ + 0.0002 * k) * band
    r = r * (1 - band) + rb * band
    # stitched brim edge
    e = np.where(row > 27, t.hem, 9)
    k, g_ = st.stitch(e, th * 0.17, 0.007, 0.0046, 0.0010)
    C = st.mix(C, "#3b281b", 0.65 * k + 0.35 * step(0.0045, 0.0, e))
    h = h - 0.0003 * g_
    C = st.mix(C, "#a8906e", 0.20 * step(0.3, 1.4, st.n_(t.Q, 13, 17, 4) + 0.5 * np.clip(t.N[:, 2], 0, 1)))
    return dict(color=C, rough=r, height=h)


def p_hatedge(t):
    C, h, r = st.felt(t, "#4a3424")
    return dict(color=C, rough=r, height=h)


def p_boot(t):
    x, y, z = t.P.T
    toe = step(-0.185, -0.250, y)
    scuff = np.clip(st.n_(t.P * (1, 0.4, 1), 60, 14, 3), 0, 1)
    low = step(0.055, 0.0, z)
    # creases where the foot bends
    v = z + 0.55 * y
    cr = np.exp(-((y + 0.135) / 0.022) ** 2) * step(0.02, 0.05, z)
    an = np.exp(-((z - 0.135) / 0.030) ** 2)
    w1 = np.abs(st.n_(t.P * (0.5, 1.6, 1.0), 85, 15, 2))
    w2 = np.abs(st.n_(t.P * (0.5, 0.6, 1.9), 60, 16, 2))
    crease = np.exp(-(w1 / 0.10) ** 2) * cr + np.exp(-(w2 / 0.10) ** 2) * an
    wear = 0.35 * toe * (0.4 + scuff) + 0.35 * low * scuff + 0.4 * step(0.004, 0.0, t.hem) + 0.25 * crease
    C, h, r = st.leather(t, "#5a3420", "#9a7048", wear, 1.0, 0.42, 6)
    C = st.shade(C, 1 - 0.35 * crease)
    h = h - 0.0011 * crease
    # rows of flame stitching up the shaft
    cx = np.abs(x) - np.interp(z, [0.10, 0.34], [0.192, 0.180])
    side = np.abs(t.N[:, 0]) > 0.0
    s_ = np.where(np.abs(t.N[:, 1]) > np.abs(t.N[:, 0]), cx, 9)
    k = np.zeros(len(z), np.float32)
    g_ = k.copy()
    for j, (off, amp) in enumerate(((0.004, 0.010), (0.010, 0.012))):
        f = np.abs(cx) - (off + 0.006 + amp * (0.5 + 0.5 * np.sin(z * 75 + 0.6 * j)))
        kk, gg = st.stitch(np.where(np.abs(t.N[:, 1]) > 0.45, np.abs(f), 9), z, 0.0, 0.0050, 0.0010)
        kk, gg = kk * step(0.15, 0.165, z), gg * step(0.15, 0.165, z)
        k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
    # toe bug and the vamp seam
    dv, sv = st.line(np.stack([y, z], 1), st.smooth([(0.045, 0.075), (0.0, 0.088), (-0.045, 0.118), (-0.075, 0.150)]))
    k7, g7 = st.stitch(dv, sv, 0.004, 0.0046, 0.0010)
    dt, sty = st.line(np.stack([np.abs(np.abs(x) - 0.196), y], 1), st.smooth([(0.0, -0.205), (0.012, -0.196), (0.022, -0.210), (0.030, -0.232)]))
    dt = np.where(t.N[:, 2] > 0.25, dt, 9)
    k8, g8 = st.stitch(dt, sty, 0.0, 0.0046, 0.0010)
    k9, g9 = st.stitch(t.hem, st.run(t.P), 0.006, 0.0046, 0.0010)
    for a_, b_ in ((k7, g7), (k8, g8), (k9 * (z > 0.2), g9 * (z > 0.2))):
        k, g_ = np.maximum(k, a_), np.maximum(g_, b_)
    C = st.shade(C, 1 - 0.30 * g_ - 0.35 * step(0.0014, 0.0003, dv) - 0.30 * step(0.0014, 0.0002, t.seam) * (z > 0.12))
    C = st.mix(C, "#c39a5c", 0.85 * k)
    h = h - 0.0004 * g_ + 0.0003 * k + 0.0009 * step(0.0, 0.0012, dv) * 0 - 0.0006 * step(0.0014, 0.0003, dv)
    dust = step(0.10, -0.01, z) * (0.40 + 0.35 * st.n_(t.P, 26, 18, 3))
    C = st.mix(C, "#a08a68", np.clip(dust, 0, 0.55))
    return dict(color=C, rough=np.clip(r + 0.30 * np.clip(dust, 0, 1), 0, 0.95), height=h)


def p_sole(t):
    C, h, r = st.leather(t, "#2e2019", "#8a7355", 0.4 * step(0.4, 1.0, np.abs(t.N[:, 2])), 1.0, 0.75, 8)
    k, g_ = st.stitch(t.edge, st.run(t.P), 0.0026, 0.0046, 0.0009)
    C = st.mix(C, "#a68a5c", 0.6 * k * (t.N[:, 2] > 0.6))
    return dict(color=st.mix(C, "#8f7a5c", 0.35), rough=r, height=h)


def p_heel(t):
    C, h, r = st.leather(t, "#3a261b", "#7d6248", 0.2, 1.0, 0.65, 9)
    z = t.P[:, 2]
    l = step(0.16, 0.02, np.abs(np.mod(z / 0.0052, 1) - 0.5) * 1.0)
    C = st.shade(C, 1 - 0.35 * l * (np.abs(t.N[:, 2]) < 0.6))
    return dict(color=st.mix(C, "#8f7a5c", 0.25), rough=r, height=h - 0.0004 * l)


def p_belt(t):
    z = t.P[:, 2] - float(BELT["z"])
    e = 0.021 - np.abs(z)
    C, h, r = st.leather(t, "#3a2115", "#8a5c3a", 0.7 * step(0.004, 0.0, e), 1.0, 0.44, 11)
    th = np.arctan2(t.P[:, 0], -(t.P[:, 1] - BELT["C"][1])) * 0.17
    k, g_ = st.stitch(e, th, 0.0050, 0.0050, 0.0011)
    # stamped basket pattern
    P = 0.0068
    u, v = th / P, z / P
    flip = np.mod(np.floor(u) + np.floor(v), 2) > 0.5
    a_, b_ = np.where(flip, np.mod(u, 1), np.mod(v, 1)), np.where(flip, np.mod(v, 1), np.mod(u, 1))
    st_ = np.sin(a_ * np.pi) * (0.55 + 0.45 * np.abs(np.sin(b_ * 3 * np.pi)))
    m = step(0.0085, 0.0095, e)
    C = st.shade(C, 1 - 0.32 * m * (1 - st_))
    C = st.mix(st.shade(C, 1 - 0.3 * g_), "#b08a55", 0.8 * k)
    return dict(color=C, rough=r + 0.05 * m * (1 - st_), height=h + 0.0005 * m * st_ - 0.0004 * g_)


def p_brass(t):
    return st.metal(t, "#b08a48", "#4a3317", 0.30, 1, 0.55)


def p_star(t):
    r = st.metal(t, "#b9924f", "#4a3317", 0.28, 2, 0.60)
    return r


def p_round(t):
    r = st.metal(t, "#b38b45", "#5a3d1c", 0.26, 3, 0.4)
    tip = t.P[:, 2] - float(BELT["z"]) > 0.0114
    r["color"] = np.where(tip[:, None], rgb("#8b6a52") * 0.9, r["color"]).astype(np.float32)
    return r


def p_horn(t):
    C = st.shade(st.base(t, "#2c1e16"), 1 + 0.35 * st.n_(t.P * (1, 1, 0.3), 260, 4, 3))
    return dict(color=C, rough=np.full(len(C), 0.32, np.float32), height=np.zeros(len(C), np.float32))


def p_glove(t):
    return st.work_glove(t, "#7a5230", "#b58c5a", "#d0b07c")


BELT, VEST_SIDE, LEG_SIDE = {}, [], []
NECK = np.zeros(3)


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    b = where.load("marshal", "belt")
    BELT.update(z=b["z"], C=b["C"])
    H, B, body, hand = pieces()
    NECK[:] = B["neck_01"][1]
    mc.WAIST = B["pelvis"][1][2]
    return H, B, a.sheets(body=(body, res), gloves=(hand, res // 2))
