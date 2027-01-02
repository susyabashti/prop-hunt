"""No Name's game pieces and how each one is painted."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import field
import fingers
import fit
import gear
import sew
import shapes
import skel
import stuff as st
import tailor
import where
from hunters.blackbeard.sheets import hat_pieces, knot as pirate_knot, sleeve_panels, tin_star
from hunters.noname import clothes as nc
from hunters.noname import body as look
from skinpaint import step

ME = nc.ME
WOOL, WEAVE, PIPE, FLEECE = "#3d2a20", "#d9ccae", "#8a6540", "#dccba6"
SUEDE, RUBBED, BRASS = "#7d5530", "#b38b58", "#a8833f"
UP = np.array([0, 0, 1.0])


# ---------------------------------------------------------------- shapes

def fleece(P, N, r, seed, k=5, fine=3):
    """A thick lumpy roll of sheep's wool along the closed line P: its game mesh, and the same with its curls. r = one radius for each point, N = the way out."""
    from scipy.ndimage import zoom
    m = len(P)
    wrap = lambda q, f: np.stack([np.interp(np.arange(m * f) / f, np.arange(m + 1), np.r_[q[:, j], q[:1, j]]) for j in range(q.shape[1])], 1)

    def roll(P, N, r, k):
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        A = N - T * (N * T).sum(1, keepdims=True)
        A /= np.linalg.norm(A, axis=1, keepdims=True)
        D = np.cross(T, A)
        th = np.linspace(0, 2 * np.pi, k, endpoint=False)
        V = P[:, None] + (A[:, None] * np.cos(th)[None, :, None] * 0.85 + D[:, None] * np.sin(th)[None, :, None]) * r[:, None, None]
        f = shapes.grid(k, len(P))
        last = (len(P) - 1) * k + np.arange(k)
        f = np.concatenate([f, np.stack([last, np.roll(last, -1), np.roll(np.arange(k), -1), np.arange(k)], 1)])
        v = V.reshape(-1, 3)
        if ((v - np.repeat(P, k, 0)) * c.normals(v, f)).sum() < 0:
            f = f[:, ::-1]
        return v, f
    rng = np.random.default_rng(seed)
    lump = r * rng.uniform(0.93, 1.07, m)
    v, f = roll(P, N, lump, k)
    hv, hf = roll(wrap(P, fine), wrap(N, fine), wrap(lump[:, None], fine)[:, 0], 14)
    return v, f, hv, hf


def evenly(p, gap):
    """Points at even distances along a closed line."""
    q = np.concatenate([p, p[:1]])
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.linspace(0, L[-1], max(int(L[-1] / gap), 8), endpoint=False)
    q = np.stack([np.interp(t, L, q[:, j]) for j in range(3)], 1)
    for _ in range(2):
        q = (np.roll(q, 1, 0) + 2 * q + np.roll(q, -1, 0)) / 4
    return q


def tassels(P, D, N, long, r=0.0039, seed=5):
    """Twisted ends of yarn that hang from the points P in the direction D. N = the way out of the cloth. Returns points, faces, which tassel each face is on, and the place along each."""
    rng = np.random.default_rng(seed)
    n = len(P)
    S = np.cross(D, N)
    S /= np.linalg.norm(S, axis=1, keepdims=True)
    M = np.cross(S, D)
    th = np.linspace(0, 2 * np.pi, 4)  # three sides, cut open along one edge
    V, Q = [], []
    bow = rng.normal(0, 0.007, (n, 2))
    for t, k in ((0.0, 0.95), (0.5, 1.10), (1.0, 0.62)):
        mid = P + D * (long * t)[:, None] + (S * bow[:, :1] + M * bow[:, 1:]) * t ** 1.5
        V.append(mid[:, None] + (S[:, None] * np.cos(th)[None, :, None] + M[:, None] * np.sin(th)[None, :, None]) * r * k)
        Q.append(np.full((n, 4), t))
    V, Q = np.stack(V, 1), np.stack(Q, 1)  # tassel, ring, side
    i = np.arange(n)[:, None, None] * 12 + np.arange(2)[None, :, None] * 4 + np.arange(3)[None, None]
    F = np.stack([i, i + 1, i + 5, i + 4], -1).reshape(-1, 4)
    v = V.reshape(-1, 3)
    mid = np.repeat(V.mean(2), 4, 1).reshape(-1, 3)
    if ((v - mid) * c.normals(v, F)).sum() < 0:
        F = F[:, ::-1]
    return v, F, np.repeat(np.arange(n), 6), Q.ravel()


def spread(W, F, n, times, hold=None):
    """Weights that change slowly along the cloth."""
    from scipy.sparse import diags
    A = c.neighbours(F, n)
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    W = np.asarray(W, float)
    k = 1.0 if hold is None else (1 - hold)[:, None]
    for _ in range(times):
        W = W + (A @ W - W) * 0.8 * k
    return W


def give(W, names, frm, to, much):
    """Move a part of the weight from some bones to another."""
    W = W.copy()
    for k in frm:
        w = W[:, names.index(k)] * much
        W[:, names.index(k)] -= w
        W[:, names.index(to)] += w
    return W


# ---------------------------------------------------------------- the pieces

def pieces():
    H = look.person()
    B = skel.relaxed(H)
    o = field.Outfit(H, B)
    names = o.names
    shirt, vest, trousers, poncho, fold, boots, gloves, hat = (where.load(ME, k) for k in ("shirt", "vest", "trousers", "poncho", "fold", "boots", "gloves", "hat"))
    w, neck, hips = nc.waist(B), B["neck_01"][1], B["pelvis"][1]
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    pelvis = np.eye(len(names))[names.index("pelvis")]
    held = lambda x, W, off, on: W + step(w + off, w + on, x[:, 2:]) * (pelvis - W)  # what the belt holds goes with the hips
    HERE.update(B=B, w=w, neck=neck, tall=hips[2] - 1.036)
    HERE["foot"] = B["foot_l"][1]

    # ---- hat
    for q in hat_pieces(hat):
        q.paint = p_hatedge if q.name == "hat edge" else p_hat
        o.out.append(q)
    tree, t0 = c.bvh(hat["x"], hat["F"]), np.radians(38)
    ring = hat["x"][hat["row"] == 24]
    mid = ring.mean(0)
    d = np.array([np.sin(t0), -np.cos(t0), 0])
    hit, nr, *_ = tree.ray_cast(Vector(mid + d * 0.128 + (0, 0, 0.006)), Vector(-d))
    nr = np.array(nr) * np.sign(np.array(nr) @ d)
    c_, r_ = np.array([(-1, -0.8), (-0.8, -1), (0.8, -1), (1, -0.8), (1, 0.8), (0.8, 1), (-0.8, 1), (-1, 0.8)]) * (0.0125, 0.0140), 0.0017
    frame_ = shapes.tube(np.column_stack([c_, np.full(8, 0.0012)]), np.full(8, r_), 5, closed=True, up=(0, 0, 1.0))
    prong = shapes.tube(np.array([(-0.0125, 0, 0.0024), (0, 0, 0.0034), (0.0130, 0, 0.0030)]), 0.0013, 4, up=(0, 1.0, 0))
    v, f = sew.merge(frame_, prong)[:2]
    o.solid("hat buckle", v @ sew.frame(nr).T + np.array(hit) + nr * 0.0010, f, p_brass, 1.2, "head")

    # ---- vest: suede, and the fleece that shows at its edges
    vW = held(vest["x"], tailor.without_legs(sew.stiff(vest["W"], names), names, vest["rest"][:, 2], hips[2]), 0.10, 0.02)
    vest = {**vest, "W": vW}
    vx, vF = vest["x"], vest["F"]
    cover = [c.bvh(d_["x"], d_["F"]) for d_ in (poncho, fold)]

    def covered(p, n, far=0.05):
        """How much room there is under the poncho, in metres (far = none above)."""
        out = np.full(len(p), far)
        for i, (q, m) in enumerate(zip(p, n)):
            for tree in cover:
                h = tree.ray_cast(Vector(q - m * 0.004), Vector(m), far)
                if h[0] is not None:
                    out[i] = min(out[i], h[3] - 0.004)
        return out
    vN0 = c.normals(vx, vF)
    edge_ = poncho["x"][poncho["u"] < 0.002]
    deep = (covered(vx, vN0, 0.06) < 0.059) * step(0.008, 0.050, cKDTree(edge_).query(vx)[0])  # what the poncho covers lies closer to him, so that it stays there
    deep = spread(deep[:, None].astype(float), vF, len(vx), 10)[:, 0]
    vx = vx - vN0 * (0.0480 * deep)[:, None]
    vest["x"] = vx
    h = a.hi(vx, vF, rest=vest["rest"], ridge=sew.ridges(vx, vF))
    away = (covered(vx, vN0, 0.09) < 0.088) & (cKDTree(edge_).query(vx)[0] > 0.045) & (vx[:, 1] < neck[1] + 0.03)
    y, T = a.lighter(*c.compact(vx, vF[~sew.hidden(vF, away)])[:2], 1100)  # without what lies deep under the front of the poncho, where it could only come through
    m = y[T].mean(1)
    side = HERE["side"] = [hips[2], neck[2] - 0.12, neck[2]], [hips[1] + 0.010, neck[1] + 0.02, neck[1] + 0.012]
    wv = sew.nearest(vx, y, vW)[0]
    o.out.append(a.Piece("vest", y, T, h, a.tidy((m[:, 1] > np.interp(m[:, 2], *side)).astype(int), T), p_vest, 1.15, W=wv))
    vN, sh = c.normals(vx, vF), B["upperarm_l"][1]
    low_front = vx[(np.abs(vx[:, 0]) < 0.06) & (vx[:, 1] < hips[1]) & (vx[:, 2] < w + 0.10)]
    starts = (low_front[low_front[:, 0].argmin()], sh + (-0.03, 0, -0.10), sh * (-1, 1, 1) + (0.03, 0, -0.10))
    for j, p0 in enumerate(starts):
        q = sew.loop(vx, vF, p0)
        P = evenly(vx[q], 0.0205 if j == 0 else 0.0240)
        N = sew.nearest(vx, P, vN)[0]
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        room = covered(P, N)
        r = np.clip((room + 0.006) * 0.55, 0.0032, 0.0200 if j == 0 else 0.0150)
        r = np.where((room < 0.045) & (cKDTree(edge_).query(P)[0] > 0.020), 0.0034, r)
        for _ in range(3):
            r = np.minimum(r, (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4)
        P = P - N * (0.0150 - r)[:, None] * 0.6
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
        P = P + np.cross(T / np.linalg.norm(T, axis=1, keepdims=True), N) * (np.random.default_rng(40 + j).uniform(-0.10, 0.10, len(P)) * r)[:, None]
        v, f, hv, hf = fleece(P, N, r, 20 + j)
        T = a.tris(f)
        k, mm = 5, len(P)
        jj, ii = T % k, T // k
        jj = np.where(np.ptp(jj, 1) > 1, k - 1, jj.min(1))
        ii = np.where(np.ptp(ii, 1) > 1, mm - 1, ii.min(1))
        parts = 18 if j == 0 else 6
        lab = ii * parts // mm
        # cut open along the inside, where nobody looks
        lab = lab * 2 + (jj >= 3)
        seen = np.array([max(r[i], r[(i + 1) % mm]) > 0.0050 for i in range(mm)])[ii]  # not what lies flat under the poncho
        if seen.sum() < 40:
            continue
        T, lab = T[seen], lab[seen]
        o.out.append(a.Piece(f"fleece{j}", v, T, a.hi(hv, hf), lab, p_fleece, 1.1, [(2 * i, 2 * i + 1) for i in range(parts)], W=sew.nearest(vx, v, vW)[0]))

    # ---- shirt: only what shows
    x, F, arm, along = shirt["x"], shirt["F"], shirt["arm"], shirt["along"]
    x = sew.open_armpits(x, shirt["rest"], B)
    bunch = step(0.54, 0.70, along) * step(0.90, 0.84, along) * (arm > 0.6) * (x[:, 0] > 0)
    x = c.relax(x, F, 90, 0.6, hold=1 - bunch)  # above the cuff the sleeve gathers, but does not fall over it: so few triangles would tear there
    under = x[:, 2] < B["upperarm_l"][1][2] - 0.06
    x, k = fit.tuck(x, F, vest, 0.0065, 0.09, arm < np.where(under, 0.55, 0.92))
    whole = x.copy()
    rim = vx[c.border(vF, len(vx)) > 0]
    edge, i = cKDTree(rim).query(x)
    hole = (np.abs(rim[i, 0]) > 0.085) & (rim[i, 2] > w + 0.08)
    x = x - c.normals(x, F) * (0.0035 * k * step(0.012, 0.040, edge))[:, None]
    hide = ((k > 0) & (edge > np.where(hole, 0.055, 0.022))) | (x[:, 2] < w - 0.012) & (arm < 0.4) | (along > 0.955) & (arm > 0.5)
    below = (arm > 0.35) & (x[:, 0] < 0) & (cKDTree(poncho["x"][-int((poncho["q"] == 0).sum()):]).query(x)[0] > 0.022)  # the sleeve under the poncho is thinner, so that it stays there
    below = spread(below[:, None].astype(float), F, len(x), 14)[:, 0]
    x = x - c.normals(x, F) * (0.021 * below)[:, None]
    px, pN = poncho["x"], c.normals(poncho["x"], poncho["F"])
    _, i = cKDTree(px).query(x)
    out_ = ((x - px[i]) * pN[i]).sum(1) + 0.009  # and nothing of it comes through
    in_ = (arm > 0.35) & (x[:, 0] < 0) & (cKDTree(px[-int((poncho["q"] == 0).sum()):]).query(x)[0] > 0.014) & (out_ < 0.05)
    x = x - pN[i] * (np.maximum(out_, 0) * in_)[:, None]
    G = sew.largest_parts(F[~sew.hidden(F, hide)], len(x), 400)
    sW = tailor.without_legs(shirt["W"], names, shirt["rest"][:, 2], hips[2])
    sW = shirt["W"] + (held(x, sW, 0.10, 0.02) - shirt["W"]) * step(0.45, 0.15, arm)[:, None]
    W = fit.together(x, sW, k, vest, edge, np.where(hole, -0.030, -0.004), 0.004)
    shirtW = W
    x, G, W, rest, arm, along, k, edge, hole = c.compact(x, G, W, shirt["rest"], arm, along, k, edge, hole)
    W = sew.ease_weights(x, G, W, (k > 0) | (edge < 0.02) & hole, reach=0.045, it=70)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G), arm=arm.astype(np.float32), along=along.astype(np.float32))
    y, T = a.lighter(x, G, 1840)
    m = y[T].mean(1)
    lab = sleeve_panels(m, sew.nearest(x, m, arm)[0], B)
    lab = np.where(lab < 0, (m[:, 1] > neck[1] + 0.005).astype(int), lab)
    ws = sew.nearest(x, y, W)[0]
    o.out.append(a.Piece("shirt", y, T, h, a.tidy(lab, T, 4, 15), p_shirt, 1.0, [(2, 3), (3, 4), (5, 6), (6, 7)], W=ws))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0035)
    f = f[sew.nearest(x, v[f].mean(1), along)[0] > 0.80]  # only the ends of the sleeves show
    o.add("shirt edge", v, f, lambda t: dict(zip(("color", "height", "rough"), cotton(t, "#5f6a75")), cloth="cotton canvas"), 0.5, W=sew.nearest(y, v, ws)[0])
    sx, sF, sw_ = x, G, W

    # buttons down the front and on the cuffs
    tree = c.bvh(whole, shirt["F"])
    for i, z in enumerate(np.linspace(w + 0.075, neck[2] - 0.085, 5)):
        hit, nr, *_ = tree.ray_cast(Vector((0.001, -1, z)), Vector((0, 1, 0)))
        o.solid(f"button{i}", button()[0] @ sew.frame(nr).T + np.array(hit), button()[1], p_horn, 0.9, at=hit)
        o.out[-1].W = np.repeat(sew.nearest(whole, np.array(hit)[None], shirtW)[0], len(o.out[-1].x), 0)
    for s in "lr":
        u0, u1 = B["lowerarm_" + s][1:3]
        ax = (u1 - u0) / np.linalg.norm(u1 - u0)
        out_ = np.array([0.9 if s == "l" else -0.9, 0.15, -0.5])
        out_ -= ax * (out_ @ ax)
        out_ /= np.linalg.norm(out_)
        for g in (0.918,) if s == "l" else ():  # the poncho covers the other cuff
            c0 = u0 + (u1 - u0) * g
            hit, nr, *_ = tree.ray_cast(Vector(c0 + out_ * 0.12), Vector(-out_))
            if hit is not None:
                o.solid(f"cuff button{s}{g}", button()[0] @ sew.frame(nr).T + np.array(hit) + np.array(nr) * 0.0016, button()[1], p_horn, 0.9, at=hit)
                o.out[-1].W = np.repeat(sew.nearest(whole, np.array(hit)[None], shirtW)[0], len(o.out[-1].x), 0)

    # ---- jeans, boots, belt
    trousers["W"] = tailor.leg_weights(trousers, B, names)
    trousers["x"] = tailor.legs_apart(trousers, B, names)
    x, F = trousers["x"], trousers["F"]
    G = F[~sew.hidden(F, x[:, 2] > w + 0.012)]
    x, G, W, rest = c.compact(x, G, trousers["W"], trousers["rest"])
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G))
    y, T = a.lighter(x, G, 2060)
    m = y[T].mean(1)
    HERE["leg"] = tailor.side_line(B)
    jw = sew.nearest(x, y, W)[0]
    o.out.append(a.Piece("trousers", y, T, h, a.tidy((m[:, 0] < 0) * 2 + (m[:, 1] > np.interp(m[:, 2], *HERE["leg"])), T), p_jeans, 0.95, W=jw))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0040)
    o.add("trouser edge", v, f, lambda t: dict(zip(("color", "height", "rough"), denim(t, worn=0.2)), cloth="denim"), 0.5, W=sew.nearest(y, v, jw)[0])
    o.out += tailor.shoe_pieces(boots, B, o.W, o.x, (p_boot, p_sole, p_heel), (540, 170, 90), (1.0, 0.55, 0.7))[0]
    round_ = np.concatenate([x[x[:, 2] > w - 0.10], sx[(arm < 0.3) & (sx[:, 2] < w + 0.05)]])
    fixed = lambda v: np.repeat(pelvis[None], len(v), 0)
    at = o.belt(round_, w, lambda t: dict(field.belt_leather(t, "#3b2417", "#8a6240", "#7c6242", holes=1, seed=412), cloth="leather"), wide=0.047, thick=0.0050, n=32, name="belt", W=fixed)
    v, f = field.prongs(0.068, 0.062, 1)
    o.on("buckle", v, f, p_brass, at(0.0, 0.0008), (0, -1, 0))
    o.out[-1].W, o.out[-1].bone = None, "pelvis"
    v, f = loop_strip(0.016, 0.053, 0.0032)
    for i, t_ in enumerate((0.34, -0.62, 1.55, -1.55, 2.6, -2.6)):
        d = np.array([np.sin(t_), -np.cos(t_), 0])
        keep = i == 0
        o.solid(f"belt loop{i}", v @ sew.frame(d).T + at(t_, 0.0002 if keep else -0.0022), f, p_belt_edge if keep else p_loop, 0.7, "pelvis")

    # ---- neckerchief: cotton, rolled and knotted in front
    skin = c.bvh(o.x, o.F)
    cx, cF = fold["x"], fold["F"]
    rigid = lambda p: sew.nearest(o.x, np.asarray(p, float)[None], o.W)[0]
    tie = where.load(ME, "scarf")
    x, F, part = tie["x"], tie["F"], tie["part"]
    here = (part[F] == 0).all(1)
    nu_, nv_ = tie["size"]
    bx, bF, brest, bv, bth = c.compact(x, F[here], tie["rest"], tie["v"], tie["th"])
    hh = a.hi(bx, bF, rest=brest, ridge=sew.ridges(bx, bF, 4), th=np.stack([np.sin(bth), np.cos(bth)], 1).astype(np.float32), v=bv.astype(np.float32))
    cols, rows_ = np.arange(0, nu_, 5), np.array([0, 3, 7, 11, 15, 19, 23, 27, 31, 35, 39])
    y = bx[(rows_[:, None] * nu_ + cols).ravel()]
    T = a.tris(shapes.grid(len(cols), len(rows_)))
    T = T if (c.normals(y, T) * sew.nearest(bx, y, hh["N"])[0]).sum() > 0 else T[:, ::-1]
    y, T = a.lighter(y, T, 760)
    m = y[T].mean(1)
    o.out.append(a.Piece("scarf", y, T, hh, a.tidy(((np.arctan2(m[:, 0], -(m[:, 1] - neck[1] + 0.02)) % (2 * np.pi)) > np.pi).astype(int), T), p_scarf, 1.1, [(0, 1)], W=o.soft(y, 0.05)))
    for j in (1, 2):
        ex, eF, er = c.compact(x, F[(part[F] == j).all(1)], tie["rest"])
        y, T = a.lighter(ex, eF, 110)
        o.out.append(a.Piece(f"scarf end{j}", y, T, a.hi(ex, eF, rest=er - tie["knot"], ridge=sew.ridges(ex, eF, 3)), np.zeros(len(T), int), p_scarf_end, 1.1, W=np.repeat(rigid(tie["knot"]), len(y), 0)))
    for n_, (v, f, more) in enumerate(pirate_knot(72, 84)):  # one turn lies across, the other is pulled over it
        q = v[:, [0, 2, 1]] * (1, -1, 1) * 0.42 + tie["knot"]
        f = f[:, ::-1] if (c.normals(q, f) * (q - q.mean(0))).sum() < 0 else f
        y, T = a.lighter(q, f, 210)
        o.out.append(a.Piece(f"scarf knot{n_}", y, T, a.hi(q, f, ridge=sew.ridges(q, f, 3), fold=more), np.zeros(len(T), int), p_scarf_end, 1.1, W=np.repeat(rigid(tie["knot"]), len(y), 0)))

    # ---- the poncho. Its weights change slowly from the chest to the arm: a blanket is one piece
    lie = gear.nearest_weights((whole, shirt["W"]), (vx, vW))
    arm_l = [k for k in names if k in ("upperarm_l", "lowerarm_l", "hand_l")]

    def mantle(x, F, left, fore, times):
        W = np.asarray(lie(x), float)
        W = tailor.without_legs(W, names, np.full(len(x), hips[2] + 0.5), hips[2])
        W = give(W, names, arm_l, "spine_03", left)
        W = give(W, names, ["hand_r"], "lowerarm_r", 1.0)
        W = give(W, names, ["lowerarm_r"], "upperarm_r", fore)
        W = spread(W, F, len(x), times)
        return W / W.sum(1, keepdims=True)
    x, F = poncho["x"], poncho["F"]
    pw = mantle(x, F, 0.92, 0.45, 480)
    nu = int((poncho["q"] == 0).sum())
    hem = x[-nu:]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(hem, axis=0), axis=1))]
    line = fold["x"][np.abs(fold["v"] - 1) < 1e-6]  # the lower edge of the fold
    turn = lambda p: np.arctan2(p[:, 0] - MID[0], -(p[:, 1] - neck[1] - MID[1]))
    i = np.argsort(turn(line))
    edge_ = np.interp(turn(x), turn(line)[i], line[i, 2], period=2 * np.pi)
    gone = sew.hidden(F, (x[:, 2] > edge_ + 0.028) | (poncho["s"] < 0.118))  # under the fold
    G = F[~gone]
    gx, G, gw, rest, u_, e_ = c.compact(x, G, pw, poncho["rest"], poncho["u"], poncho["low"] - poncho["s"])
    h = a.hi(gx, G, rest=rest, ridge=sew.ridges(gx, G, 16), u=u_.astype(np.float32), up=e_.astype(np.float32))
    y, T = a.lighter(gx, G, 2420)
    mu, = sew.nearest(gx, y[T].mean(1), u_)
    yw = sew.nearest(gx, y, gw)[0]
    o.out.append(a.Piece("poncho", y, T, h, a.tidy(np.clip((mu * 4).astype(int), 0, 3), T), p_poncho, 0.90, W=yw))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0070)
    o.add("poncho edge", v, f, p_pipe, 0.5, W=sew.nearest(y, v, yw)[0])
    n = int(L[-1] / 0.0132)
    t_ = (np.arange(n) + 0.5) / n * L[-1]
    t_ = t_ + np.random.default_rng(3).uniform(-0.002, 0.002, n)
    pick = lambda q: np.stack([np.interp(t_, L, q[:, j]) for j in range(q.shape[1])], 1)
    N = c.normals(x, F)
    down = hem - x[-nu - nu:-nu]
    down /= np.linalg.norm(down, axis=1, keepdims=True)
    D = pick(down) * 0.35 - UP * 0.8 + np.random.default_rng(4).normal(0, 0.07, (n, 3))
    D /= np.linalg.norm(D, axis=1, keepdims=True)
    v, f, lab, q = tassels(pick(hem) - pick(down) * 0.006, D, pick(N[-nu:]), np.random.default_rng(6).uniform(0.046, 0.064, n))
    o.out.append(a.Piece("fringe", v, f, a.hi(v, f, q=q.astype(np.float32)), np.repeat(lab, 2), p_fringe, 0.62, W=np.repeat(pick(pw[-nu:]), 12, 0)))

    # ---- and the part that is folded round the shoulders
    x, F = fold["x"], fold["F"]
    fw = mantle(x, F, 0.0, 0.9, 40)
    th = fold["theta"]
    cols = int((fold["v"] == fold["v"][0]).sum())  # how far along the cloth each thread is
    row = np.abs(fold["v"].reshape(-1, cols)[:, 0] - 0.5).argmin()
    ring = x.reshape(-1, cols, 3)[row]
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))]
    zero = lambda deg: np.interp(np.radians(deg), th[:cols], arc)
    HERE["strokes"] = []
    for deg in (-41, 25, 168):  # where the strokes sit: place, the way along the cloth there, and how far along it is
        k = np.abs(np.degrees(th[:cols]) - deg).argmin()
        way = ring[(k + 6) % cols] - ring[k - 6]
        HERE["strokes"].append((ring[k], way / np.linalg.norm(way), zero(deg), np.radians(deg)))
    h = a.hi(x, F, rest=fold["rest"], ridge=sew.ridges(x, F, 16), arc=np.tile(arc, len(x) // cols).astype(np.float32), v=fold["v"].astype(np.float32), rim=np.where(fold["v"] <= 1, cKDTree(x[np.abs(fold["v"] - 1) < 1e-6]).query(x)[0], 0.02).astype(np.float32), cs=np.stack([np.sin(th), np.cos(th)], 1).astype(np.float32))
    y, T = a.lighter(x, F, 1620)
    m = y[T].mean(1)
    an = np.mod(np.arctan2(m[:, 0] - x[:, 0].mean(), -(m[:, 1] - x[:, 1].mean())) + np.pi, 2 * np.pi)  # cut at the nape
    o.out.append(a.Piece("fold", y, T, h, a.tidy(np.clip((an / (np.pi / 2)).astype(int), 0, 3), T), p_fold, 0.95, W=sew.nearest(x, y, fw)[0]))

    # ---- the brass star every Hunter wears, on the left of his vest
    tree = c.bvh(vx, vF)
    hit, nr, *_ = tree.ray_cast(Vector((0.118, -1, neck[2] - 0.235)), Vector((0, 1, 0)))
    v, f = tin_star(0.021)
    o.solid("star", v @ sew.frame(nr).T + np.array(hit), f, field.star, 1.3, at=hit)
    o.out[-1].W = np.repeat(sew.nearest(vx, np.array(hit)[None], vW)[0], len(v), 0)

    hand = fingers.pieces(gloves, H, B, lambda t: dict(fingers.leather(t, "#4a3121", "#94704a", "#a58a5c", seed=23), cloth="leather"), lambda t: fingers.skin(t, "#9f6a46", age=0.9, dirt=0.40), lambda t: dict(fingers.edge(t, "#3a281c", "#8a6a48"), cloth="leather"), 1080, 1120)
    return H, B, o.out, hand


def button(r=0.0056):
    return sew.lathe([(r, 0.0), (r, 0.0014), (r * 0.70, 0.0023), (0.0004, 0.0018)], 7)


def loop_strip(w, h, t):
    """A short strap that stands on its edge lines: a belt loop."""
    k = np.array([-0.5, -0.46, -0.30, 0.0, 0.30, 0.46, 0.5]) * h
    z = np.array([-0.004, t, t * 1.5, t * 1.6, t * 1.5, t, -0.004])
    v = np.concatenate([np.stack([np.full(7, s * w / 2), k, z], 1) for s in (-1, 1)])
    i = np.arange(6)
    return v, np.stack([i, i + 7, i + 8, i + 1], 1)


# ---------------------------------------------------------------- how each piece is painted

HERE = {}
MID = (-0.02, 0.012)  # the middle of the poncho, from his own middle and from his neck


def wool(t, col=WOOL):
    """Heavy blanket wool, woven and brushed, paler where it rubs."""
    Q = t.Q
    fuzz, mid, big = st.n_(Q, 700, 301, 3, 0.65), st.n_(Q * (1, 1, 0.4), 160, 302, 3), st.n_(Q, 8, 303, 3)
    C = st.shade(st.base(t, col), 1 + 0.05 * fuzz + 0.08 * mid + 0.10 * big)
    rd = t.get("ridge")
    C = st.mix(C, "#6b4c3a", np.clip(0.05 + rd * 60 + 0.10 * np.clip(fuzz, 0, 1), 0, 0.38))
    C = st.shade(C, 1 - np.clip(-rd * 70, 0, 0.35))
    C = st.mix(C, "#7d6549", 0.20 * step(0.3, 1.3, st.n_(Q, 11, 305, 4)))  # trail dust
    return C, 0.00004 * fuzz, np.full(len(Q), 0.95, np.float32), fuzz


def woven(C, h, k, fuzz, col=WEAVE):
    """Pale yarn in the cloth where k is 1, with a soft edge."""
    k = np.clip(k * (0.97 + 0.04 * fuzz), 0, 1)
    return st.mix(C, st.shade(np.broadcast_to(st.rgb(col).astype(np.float32), C.shape), 1 + 0.04 * fuzz), 0.96 * k), h + 0.0004 * k


def stairs(mid, low, high, half, steps):
    """The outline of a hill made of steps, as a line: from its left foot over the top to its right foot."""
    x, z = np.linspace(-half, 0, steps + 1), np.linspace(low, high, steps + 1)
    left = [(x[0], z[0])]
    for i in range(steps):
        left += [(x[i], z[i + 1]), (x[i + 1], z[i + 1])]
    left = np.array(left)
    right = left[::-1][1:] * (-1, 1)
    return np.concatenate([left, right]) + (mid, 0)


def bar(x, z, x0, z0, w, h, soft=0.0007):
    """An upright stroke: 1 inside."""
    return step(soft, -soft, np.maximum(np.abs(x - x0) - w / 2, np.abs(z - z0) - h / 2))


def p_poncho(t):
    C, h, r, fuzz = wool(t)
    u, up = t.get("u"), t.get("up")
    wob = 0.0003 * st.n_(t.Q, 40, 311)
    k = np.zeros(len(u), np.float32)
    # short strokes, scattered like rain: our own count and places
    X, z = t.Q[:, 0] - MID[0], t.Q[:, 2] - HERE["tall"]
    Y = t.Q[:, 1] - HERE["neck"][1] - MID[1]
    th, far = np.arctan2(X, -Y), np.hypot(X, Y)
    th = np.where((th > 0) & (u > 0.5), th - 2 * np.pi, th)
    at = lambda deg: (th - np.radians(deg)) * far + wob
    for deg, h_ in ((24, 1.375), (-12, 1.400), (-27, 1.265), (-50, 1.350), (-46, 1.150), (-70, 1.245), (-90, 1.350), (-98, 1.190), (-139, 1.190), (-152, 1.395), (-164, 1.055), (-172, 1.275), (-189, 1.420), (-199, 1.165), (-214, 1.330)):
        k = np.maximum(k, bar(at(deg), z, 0, h_, 0.0072, 0.054))
    # hills of steps over the hem, at the front corner, on the arm and at the point behind: each one of another size, with a stroke inside
    for deg, top, high, half, n in ((-54, 1.095, 0.130, 0.084, 4), (-86, 1.135, 0.084, 0.060, 3), (-147, 0.985, 0.155, 0.096, 5)):
        P = np.stack([at(deg), z + wob], 1)
        d, _ = st.line(P, stairs(0, top - high, top, half, n))
        k = np.maximum(k, step(0.0050, 0.0036, d))
        k = np.maximum(k, bar(P[:, 0], P[:, 1], 0, top - 0.060, 0.0066, 0.034))
    k = k * step(0.008, 0.012, up)
    C, h = woven(C, h, k, fuzz)
    edge = np.where(up > 0.012, t.hem, 9)  # a cord is sewn along the front and the back edge
    C = st.mix(C, PIPE, 0.85 * step(0.0052, 0.0036, edge))
    C = st.mix(C, WEAVE, 0.75 * step(0.0045, 0.0025, np.where(up < 0.02, up, 9)))  # the knots of the fringe
    return dict(color=C, rough=r, height=h + 0.0009 * step(0.0055, 0.0030, edge), cloth="tweed")


def p_fold(t):
    C, h, r, fuzz = wool(t)
    v, rim, cs = t.get("v"), t.get("rim"), t.get("cs")
    th = np.arctan2(cs[:, 0], cs[:, 1])
    along = t.get("arc") + 0.0003 * st.n_(t.Q, 40, 312)
    k = np.zeros(len(v), np.float32)
    away = np.abs(np.degrees(th)) < 176  # not where the first thread meets the last
    onarm = np.abs(np.degrees(th) - 88) < 45
    lines = [(t.P[:, 1] - HERE["neck"][1] - 0.012 + along - t.get("arc"), onarm, 0.58, 1)]  # over the arm they run down the arm
    for spot, way, q, deg in HERE["strokes"]:  # elsewhere straight down, as the cloth was woven, and only a little with its folds
        lines.append((0.8 * ((t.P - spot) @ way) + 0.2 * (along - q), away & ~onarm & (np.cos(th - deg) > 0.8), *((0.70, 0.72) if 0 < deg < 1 else (0.58, 1))))  # on his left the cloth folds over higher up
    for x, where_, mid, size in lines:  # three strokes side by side, the middle one longer
        for j, long in ((-1, 0.34), (0, 0.46), (1, 0.34)):
            k = np.maximum(k, step(0.0012, -0.0010, np.abs(x - j * 0.0175) - 0.0042) * step(0.02, 0.0, np.abs(v - mid) - long * size / 2) * where_)
    C, h = woven(C, h, k, fuzz)
    pipe = step(0.0070, 0.0056, rim) * (v < 1.02)
    C = st.mix(C, PIPE, 0.88 * pipe)
    return dict(color=C, rough=r, height=h + 0.0012 * pipe, cloth="tweed")


def p_pipe(t):
    fuzz = st.n_(t.P, 500, 321, 2)
    return dict(color=st.shade(st.base(t, "#4a3222"), 1 + 0.15 * fuzz), rough=np.full(len(fuzz), 0.93, np.float32), height=0.00003 * fuzz, cloth="tweed")


def p_fringe(t):
    """Loose ends of pale yarn, twisted."""
    q = t.get("q")
    tw = 0.5 + 0.5 * np.sin(t.P[:, 2] * 2 * np.pi / 0.0075 + (t.P[:, 0] + t.P[:, 1]) * 700)
    C = st.shade(st.base(t, "#c4b18c"), 0.66 + 0.40 * tw + 0.08 * st.n_(t.P, 400, 331, 2))
    C = st.mix(C, "#7d6748", 0.38 * step(0.45, 1.0, q) * (0.6 + 0.4 * st.n_(t.P, 50, 332, 2)))
    C = st.mix(C, WOOL, 0.45 * step(0.10, 0.0, q))
    return dict(color=C, rough=np.full(len(C), 0.94, np.float32), height=0.0006 * tw, cloth="wool")


def p_fleece(t):
    """Sheep's wool: tight round curls that sit side by side, yellowed, grey where hands touch it."""
    P = t.P + 0.0016 * np.stack([st.n_(t.P, 120, 340 + i, 2) for i in range(3)], 1)
    f1, f2, each = st.c_(P, 150, 341)
    g1, g2, _ = st.c_(P + 0.3, 330, 342)
    curl, small = np.sqrt(np.clip(1 - (f1 / 0.72) ** 2, 0, 1)), np.sqrt(np.clip(1 - (g1 / 0.75) ** 2, 0, 1))
    gap = step(0.16, 0.0, f2 - f1)  # the dark between two curls
    high = 0.72 * curl + 0.28 * small
    C = st.shade(st.base(t, FLEECE), 0.74 + 0.34 * high + 0.10 * (each - 0.5))
    C = st.mix(C, "#9a8562", 0.34 * gap * (1 - 0.5 * small))
    C = st.mix(C, "#8d7a5e", 0.25 * step(0.1, 1.2, st.n_(t.P, 14, 343, 3)))
    return dict(color=C, rough=np.full(len(C), 0.97, np.float32), height=0.0030 * curl + 0.0009 * small, cloth=[("wool", 0.8)])


def p_vest(t):
    """Suede that was smooth once: dark where it is greasy, pale and cracked where it bends."""
    rd = t.get("ridge")
    x, y, z = t.P.T
    w, neck = HERE["w"], HERE["neck"]
    big, mid = st.n_(t.P, 9, 351, 4, 0.6), st.n_(t.P, 34, 352, 4, 0.62)
    nap = st.n_(t.P, 800, 353, 2)
    fine, scrape = st.n_(t.P, 120, 356, 4, 0.66), st.n_(t.P * (1, 1, 0.35), 55, 357, 4, 0.66)
    C = st.shade(st.base(t, SUEDE), 1 + 0.12 * big + 0.07 * mid + 0.05 * fine)
    C = st.mix(C, RUBBED, np.clip(0.34 * step(0.1, 1.5, scrape + 0.5 * big) + 0.14 * step(0.2, 1.3, fine) + rd * 110, 0, 0.7))
    C = st.mix(C, "#54361f", 0.34 * step(0.0, 1.7, -mid - 0.8 * big + 0.4 * fine))
    f1, f2, rr = st.c_(t.P * (1, 1, 0.7), 46, 354)
    crack = step(0.055, 0.0, f2 - f1) * step(0.0, 0.7, st.n_(t.P, 13, 355, 3) + 0.25)
    C = st.mix(C, "#c29a68", 0.30 * crack)
    d = tailor.across(t, HERE["side"])
    fr = t.N[:, 1] < 0.1
    yk, sy = st.line(np.stack([np.abs(x), z], 1), st.smooth([(0.0, neck[2] - 0.165), (0.08, neck[2] - 0.150), (0.20, neck[2] - 0.130)]))
    yk = np.where(fr, 9, yk)
    px, pz = np.abs(np.abs(x) - 0.118), z - w - 0.125
    pocket = np.where(fr, np.abs(pz + 0.10 * (np.abs(x) - 0.118)) + 9 * (px > 0.045), 9)
    cut = np.maximum.reduce([step(0.0018, 0.0003, d), step(0.0018, 0.0003, yk), step(0.0018, 0.0004, pocket)])
    ks, gs = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    for q, s_, off in ((d, z, 0.0060), (yk, sy, 0.0060), (pocket, x, 0.0065)):
        k, g = st.stitch(q, s_, off, 0.0058, 0.0012)
        ks, gs = np.maximum(ks, k), np.maximum(gs, g)
    C = st.mix(st.shade(C, 1 - 0.5 * cut - 0.28 * gs), "#b9986a", 0.75 * ks)
    return dict(color=C, rough=np.full(len(C), 0.86, np.float32), height=0.00001 * nap - 0.00025 * crack - 0.0008 * cut - 0.0004 * gs + 0.0003 * ks, cloth="suede")


def cotton(t, col):
    """Cotton in large: its threads come from the fabric."""
    return st.shade(st.base(t, col), 1 + 0.05 * st.n_(t.Q, 11, 4, 3)), np.zeros(len(t.Q), np.float32), np.full(len(t.Q), 0.90, np.float32)


def denim(t, worn=0.0, ridge=0.0):
    """Old denim in large: how it fades."""
    f = np.clip(0.14 + 0.10 * st.n_(t.Q, 9, 3, 3) + 0.07 * st.n_(t.Q * (1, 1, 0.15), 260, 1, 3) + worn + 0.9 * ridge, 0, 0.95)
    return st.mix(st.base(t, "#33414f"), "#8b979f", f), np.zeros(len(t.Q), np.float32), np.full(len(t.Q), 0.88, np.float32)


def striped(C, x, fuzz):
    """Fine upright stripes of washed-out blue and grey, never quite even."""
    p = x / 0.0105
    a_, b_ = np.abs(np.mod(p, 1) - 0.5), np.abs(np.mod(p + 0.31, 1) - 0.5)
    C = st.mix(C, "#3f4d60", 0.62 * step(0.36, 0.41, a_) * (0.8 + 0.3 * fuzz))
    C = st.mix(C, "#b9bcb9", 0.42 * step(0.43, 0.465, b_))
    return C


BLUE = "#717d8a"


def p_shirt(t):
    C, h, r = cotton(t, BLUE)
    rd, arm, along = t.get("ridge"), t.get("arm"), t.get("along")
    B, neck = HERE["B"], HERE["neck"]
    U, V = tailor.spread(t.Q, arm, B)
    for s in "lr":  # past the elbow the stripes run along the forearm
        m = (arm > 0.45) & ((t.Q[:, 0] > 0) == (s == "l")) & (along > 0)
        p0, p1 = B["lowerarm_" + s][1:3]
        ax = (p1 - p0) / np.linalg.norm(p1 - p0)
        b0, b1 = B["upperarm_" + s][1:3]
        bx = (b1 - b0) / np.linalg.norm(b1 - b0)
        e1 = UP - bx * bx[2]
        e1 /= np.linalg.norm(e1)
        f2 = np.cross(bx, e1)
        g1 = e1 - ax * (e1 @ ax)
        g1 /= np.linalg.norm(g1)
        g2 = np.cross(ax, g1)
        q = t.Q[m] - p0
        U[m] = np.arctan2(q @ g2, q @ g1) * 0.074 + (0.71 if s == "l" else 0.37)
        V[m] = 0.3 + q @ ax
    fuzz = st.n_(t.Q, 300, 361, 2)
    cuff = (along > 0.795) & (arm > 0.5)
    C = striped(C, np.where(cuff, V, U) + 0.0005 * fuzz, fuzz)
    C = st.mix(C, "#a9b0b4", np.clip(rd * 150, 0, 0.32))
    C = st.mix(C, "#3b4048", np.clip(-rd * 140, 0, 0.42))
    C = st.mix(C, "#7a6a50", 0.24 * step(0.1, 1.3, st.n_(t.Q, 8, 362, 4, 0.6) + 0.5 * step(0.5, 0.95, along)))
    x, y, z = t.P.T
    fr = (y < neck[1] - 0.02) & (arm < 0.2)
    pl = np.where(fr, np.abs(np.abs(x) - 0.0150), 9)
    cl = np.where(arm > 0.5, np.abs(along - 0.795) * 0.27, 9)
    d, way = tailor.armhole_seam(t.Q, arm, B)
    k, g = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    for q, s_, off in ((pl, z, 0.0), (cl, U, 0.0035), (np.where(cuff, t.hem, 9), U, 0.0050), (d, way, 0.0040)):
        kk, gg = st.stitch(q, s_, off, 0.0034, 0.0008)
        k, g = np.maximum(k, kk), np.maximum(g, gg)
    cut = np.maximum.reduce([step(0.0015, 0.0003, np.where(fr, np.abs(x - 0.0180), 9)), step(0.0015, 0.0003, cl), step(0.0015, 0.0003, d)])
    C = st.mix(st.shade(C, 1 - 0.42 * cut - 0.20 * g), "#a8a89c", 0.5 * k)
    h = h + 0.0010 * (fr & (np.abs(x) < 0.0180)) + 0.0012 * cuff - 0.0005 * cut - 0.00015 * g
    return dict(color=C, rough=r, height=h, cloth="cotton canvas")


def p_scarf(t):
    """Black cotton, washed until it is grey along the folds, with a narrow hem."""
    rd, v = t.get("ridge"), t.get("v")
    C, h, r = cotton(t, "#29292c")
    C = st.mix(C, "#5c5c60", np.clip(0.10 + rd * 60 + 0.10 * st.n_(t.P, 60, 371, 3), 0, 0.5))
    C = st.shade(C, 1 - np.clip(-rd * 90, 0, 0.45))
    C = st.mix(C, "#6e5f4a", 0.14 * step(0.3, 1.3, st.n_(t.P, 22, 372, 3)))
    edge = np.minimum(v, 1 - v)
    line = np.exp(-((edge - 0.075) / 0.012) ** 2)
    return dict(color=st.shade(C, 1 - 0.25 * line), rough=r, height=h - 0.0003 * line, cloth="cotton twill")


def p_scarf_end(t):
    C, h, r = cotton(t, "#29292c")
    rd = t.get("ridge")
    C = st.mix(C, "#5c5c60", np.clip(0.10 + rd * 50 + 0.35 * step(0.003, 0.0, t.hem), 0, 0.5))
    line = np.exp(-((t.hem - 0.0042) / 0.0005) ** 2)
    return dict(color=st.shade(C, 1 - np.clip(-rd * 70, 0, 0.45) - 0.25 * line), rough=r, height=h - 0.0003 * line, cloth="cotton canvas")


def p_hat(t):
    """Dark felt: rubbed brown at the edges, a ring of old sweat, and a narrow leather band with a strap end."""
    row, rd, z = t.get("row"), t.get("ridge"), t.Q[:, 2]
    th = np.arctan2(t.get("th")[:, 0], -t.get("th")[:, 1])
    th = np.where(np.abs(t.Q[:, 0]) + np.abs(t.Q[:, 1]) > 0.02, np.arctan2(t.Q[:, 0], -t.Q[:, 1]), th)
    C, h, r = st.felt(t, "#2e211b", "#6b5240")
    C = st.mix(C, "#543d2e", 0.42 * step(0.0, 1.2, st.n_(t.Q, 20, 381, 4, 0.62)))
    worn = np.clip(rd * 110, 0, 0.45) + 0.55 * step(0.010, 0.0, t.hem) * step(-0.5, 0.7, st.n_(t.Q, 60, 382, 3)) * (row > 27)
    top = np.exp(-((row - 12.5) / 1.3) ** 2) * step(-0.4, 0.8, st.n_(t.Q, 45, 383, 3))
    C = st.mix(C, "#80624a", np.clip(worn + 0.42 * top, 0, 0.6))
    sweat = np.exp(-((z - 0.030 - 0.006 * np.sin(th * 3) - 0.005 * st.n_(t.Q, 30, 384, 2)) / 0.0040) ** 2) * (row < 26) * (row > 12)
    C = st.mix(C, "#6f5b47", 0.30 * sweat)
    C = st.mix(C, "#8b7458", 0.18 * step(0.3, 1.3, st.n_(t.Q, 12, 385, 4) + 0.5 * np.clip(t.N[:, 2], 0, 1)))  # dust
    on = (row < 26.6) * (row > 12)
    band = step(0.0250, 0.0240, z) * step(0.0005, 0.0015, z + 0.001) * on
    Cb, hb, rb = st.leather(t, "#4e3120", "#9a7350", 0.8 * step(0.0028, 0.0, np.minimum(np.abs(z - 0.0245), np.abs(z - 0.0015))), 1.0, 0.50, 386)
    s = (th - np.radians(38)) * 0.100  # from the buckle on his left
    tip = step(0.0008, 0.0, np.maximum(np.abs(z - 0.0125) - 0.0105 * np.clip((0.050 - s) / 0.010, 0, 1) ** 0.5, -s)) * (s < 0.050) * (s > 0.0)
    line = np.exp(-((s - 0.050) / 0.0016) ** 2)
    holes = np.min([np.hypot(s - q, z - 0.0125) for q in (0.022, 0.031, 0.040)], 0)
    k, g = st.stitch(np.minimum(np.abs(z - 0.0045), np.abs(z - 0.0208)), th * 0.1, 0.0, 0.0044, 0.0008)
    Cb = st.mix(st.shade(Cb, 1 - 0.25 * g - 0.45 * line), "#8f7046", 0.65 * k)
    Cb = np.where((holes < 0.0016)[:, None], 0.015, Cb)
    m = band[:, None]
    C, h, r = C * (1 - m) + Cb * m, h * (1 - band) + (hb + 0.0018 + 0.0010 * tip - 0.0002 * g) * band, r * (1 - band) + rb * band
    C = st.shade(C, 1 - 0.35 * step(0.0300, 0.0245, z) * (z > 0.0245) * on)
    return dict(color=C.astype(np.float32), rough=r, height=h, cloth=[("felt", 1.0), ("leather", band)])


def p_hatedge(t):
    C, h, r = st.felt(t, "#4a3628")
    return dict(color=st.mix(C, "#80624a", 0.5 * step(-0.2, 0.8, st.n_(t.P, 60, 387, 3))), rough=r, height=h, cloth="felt")


def p_jeans(t):
    """Blue jeans that were washed in rivers: grey where they fade, brown where he wipes his hands and kneels."""
    Q, leg, w = t.Q, HERE["leg"], HERE["w"]
    B = HERE["B"]
    hip, kn = B["thigh_l"][1], B["calf_l"][1]
    t.seam = np.minimum(tailor.across(t, leg), np.where(t.P[:, 2] > hip[2] - 0.16, np.abs(t.P[:, 0]) / np.sqrt(np.clip(1 - t.N[:, 0] ** 2, 0.02, 1)), 9))
    x, y, z = Q.T
    rd = t.get("ridge")
    ax = np.abs(x)
    front = step(0.01, -0.03, t.N[:, 1])
    legx = np.interp(z, [0.1, kn[2], hip[2]], [B["foot_l"][1][0], kn[0], hip[0] - 0.02])
    thigh = np.exp(-((ax - legx - 0.005) / 0.045) ** 2) * front * np.exp(-((z - hip[2] + 0.24) / 0.17) ** 2)
    knee = np.exp(-((ax - legx) / 0.045) ** 2 - ((z - kn[2] + 0.005) / 0.070) ** 2) * front
    seat = np.exp(-((ax - 0.085) / 0.055) ** 2 - ((z - hip[2] + 0.09) / 0.065) ** 2) * (1 - front)
    a_ = np.arctan2(z - hip[2] + 0.055, ax - 0.005 + 1e-6)
    d_ = np.hypot(z - hip[2] + 0.055, ax)
    wh = np.clip(np.sin(a_ * 17 + 1.2 * st.n_(Q, 14, 5)), 0, 1) ** 2 * step(0.03, 0.06, d_) * step(0.18, 0.09, d_) * front
    C, h, r = denim(t, worn=0.10 + 0.34 * thigh + 0.38 * knee + 0.26 * seat + 0.20 * wh, ridge=np.clip(rd * 90, -0.12, 0.28))
    seam = t.seam
    rn = z * 1.04
    rope = 0.5 + 0.5 * np.sin(rn * 700 + 2 * st.n_(Q, 60, 6))
    C = st.mix(C, "#98a2a8", 0.34 * rope * step(0.0090, 0.0015, seam))
    C = st.shade(C, 1 - 0.45 * step(0.0014, 0.0002, seam))
    k, g_ = st.stitch(seam, rn, 0.0065, 0.0042, 0.0009)
    k = np.maximum(k, st.stitch(np.where(z < 0.25, t.hem, 9), ax + y, 0.0120, 0.0042, 0.0010)[0])
    h = h + 0.00045 * step(0.0090, 0.0075, seam) - 0.0006 * step(0.0018, 0.0002, seam) + 0.00012 * rope * step(0.012, 0.0, seam)
    fr, top = t.N[:, 1] < 0, w - 0.020
    d1, s1 = st.line(np.stack([ax, z], 1), st.smooth([(0.155, top - 0.090), (0.122, top - 0.085), (0.094, top - 0.062), (0.084, top - 0.005)]))
    d1 = np.where(fr & (z < top - 0.008), d1, 9)
    d2, s2 = st.line(np.stack([x, z], 1), st.smooth([(-0.040, top - 0.000), (-0.040, top - 0.110), (-0.028, top - 0.145), (-0.002, top - 0.158)]))
    d2 = np.where(t.N[:, 1] < -0.45, d2, 9)
    pk = [(0.038, top - 0.060), (0.128, top - 0.055), (0.124, top - 0.155), (0.082, top - 0.190), (0.042, top - 0.160), (0.038, top - 0.060)]
    d3, s3 = st.line(np.stack([ax, z], 1), pk)
    inside = (ax > 0.040) & (ax < 0.127) & (z < top - 0.057) & (z > top - 0.190 + 0.72 * np.abs(ax - 0.083)) & ~fr
    d3 = np.where(~fr, d3, 9)
    # a small pocket for a watch in the right one, the seam under the waistband, and the yoke over the seat
    watch = np.where(fr & (x < -0.088) & (x > -0.134), np.abs(z - top + 0.040), 9)
    band = np.abs(z - w + 0.0300)
    yoke = np.where(fr, 9, np.abs(z - top + 0.040 - 0.030 * np.clip(1 - ax / 0.15, 0, 1)))
    for d, s_, at in ((d1, s1, 0.0025), (d1, s1, 0.0085), (d2, s2, 0.0), (d2, s2, 0.0060), (d3, s3, 0.003), (np.where(inside, d3, 9), s3, 0.0090), (watch, x, 0.0025), (watch, x, 0.0070), (band, x + y, 0.0), (yoke, x, 0.0025), (yoke, x, 0.0085)):
        kk, gg = st.stitch(d, s_, at, 0.0042, 0.0009)
        k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
    h = h + 0.0009 * inside * step(0.0, 0.002, d3)
    C = st.mix(C, "#98a2a8", 0.35 * step(0.003, 0.0, d3) + 0.30 * step(0.003, 0.0, d1))
    fly = np.where(t.N[:, 1] < -0.45, np.abs(x - 0.002), 9) * (z > top - 0.150) + 9 * (z <= top - 0.150)
    cut = np.maximum.reduce([step(0.0016, 0.0004, q) for q in (d1, yoke, band + 0.0006, watch, fly)])
    C = st.shade(C, 1 - 0.42 * cut)
    h = h - 0.0006 * cut + 0.0008 * step(0.0, 0.0015, x + 0.040) * step(0.004, 0.001, x - 0.0) * (fly < 9) * fr
    # where a seam ends it is sewn through many times
    tack = np.zeros(len(x), np.float32)
    for px, pz, lean in ((-0.026, top - 0.147, 0.9), (-0.040, top - 0.086, 0.0)):
        u_, v_ = (x - px) * np.cos(lean) + (z - pz) * np.sin(lean), -(x - px) * np.sin(lean) + (z - pz) * np.cos(lean)
        tack = np.maximum(tack, step(0.0062, 0.0055, np.abs(u_)) * step(0.0015, 0.0010, np.abs(v_)) * (t.N[:, 1] < -0.45))
    C = st.mix(st.shade(C, 1 - 0.30 * g_), "#b58a50", 0.85 * np.maximum(k, tack))
    h = h - 0.00022 * g_ + 0.0003 * k + 0.0005 * tack
    # copper rivets at the corners of the pockets
    rv = np.full(len(x), 9.0)
    for px, pz, side in ((0.150, top - 0.087, True), (0.0865, top - 0.014, True), (0.043, top - 0.0625, False), (0.1235, top - 0.060, False)):
        rv = np.minimum(rv, np.where(fr == side, np.hypot(ax - px, z - pz), 9))
    for px in (-0.0905, -0.1315):
        rv = np.minimum(rv, np.where(fr, np.hypot(x - px, z - top + 0.0445), 9))
    copper = step(0.0050, 0.0043, rv)
    C = st.shade(C, 1 - 0.45 * step(0.0075, 0.0048, rv) * (1 - copper))
    worn = np.clip(0.5 + 0.5 * st.n_(t.P, 500, 395, 2), 0, 1)
    C = st.mix(st.mix(C, "#a8663c", copper), "#5d4a32", copper * (0.45 * (1 - worn) + 0.5 * np.exp(-((rv - 0.0030) / 0.0006) ** 2)))
    h = h + copper * (0.0012 * np.sqrt(np.clip(1 - (rv / 0.0050) ** 2, 0, 1)) - 0.0004 * np.exp(-((rv - 0.0030) / 0.0006) ** 2))
    # dirt: old stains on the thighs and knees, dust further down
    stain = st.n_(Q * (1, 1, 0.6), 15, 391, 4, 0.6)
    dirt = 0.62 * thigh * step(-0.5, 0.8, stain) + 0.55 * knee * step(-0.6, 0.6, stain) + step(0.45, 0.12, z) * (0.30 + 0.28 * stain) + 0.22 * step(0.3, 1.2, st.n_(Q, 6, 392, 4))
    C = st.mix(C, "#7f6847", np.clip(dirt, 0, 0.55) * (1 - copper))
    twist = np.clip(np.sin((ax * 1.0 + y) * 420 + t.hem * 500), 0, 1) * step(0.014, 0.004, t.hem) * (z < 0.25)  # a hem that twisted in the wash fades in slanting stripes
    C = st.mix(C, "#9aa4aa", 0.45 * twist)
    return dict(color=C, rough=r * (1 - copper) + 0.42 * copper, height=h, metal=copper.astype(np.float32), cloth=[("denim", 1.0), (None, copper)])


def p_boot(t):
    """Brown boots, scuffed pale at the toe, creased over the instep and the ankle."""
    x, y, z = t.P.T
    f = HERE["foot"]
    yy = y - f[1]
    toe = step(-0.160, -0.245, yy)
    scuff = np.clip(st.n_(t.P * (1, 0.4, 1), 60, 14, 3), 0, 1)
    bend, ankle = np.exp(-((yy + 0.125) / 0.026) ** 2) * step(0.02, 0.05, z), np.exp(-((z - 0.135) / 0.034) ** 2)
    w1, w2 = np.abs(st.n_(t.P * (0.5, 1.6, 1.0), 85, 15, 2)), np.abs(st.n_(t.P * (0.5, 0.6, 1.9), 60, 16, 2))
    crease = np.exp(-(w1 / 0.11) ** 2) * bend + np.exp(-(w2 / 0.11) ** 2) * ankle
    C, h, r = st.leather(t, "#4f3222", "#a07a55", 0.60 * toe * (0.4 + scuff) + 0.40 * step(0.055, 0.0, z) * scuff + 0.28 * crease + 0.14, 0.4, 0.56, 401)
    C = st.mix(C, "#2e1c13", 0.35 * step(0.1, 1.2, st.n_(t.P, 18, 402, 4)))
    C, h = st.shade(C, 1 - 0.35 * crease), h - 0.0012 * crease
    d, s = st.line(np.stack([yy, z], 1), st.smooth([(0.050, 0.075), (0.005, 0.088), (-0.040, 0.118), (-0.070, 0.150)]))
    cut = np.maximum(step(0.0015, 0.0003, d), step(0.0014, 0.0003, np.where(z > 0.12, t.seam, 9)))
    k, g = st.stitch(d, s, 0.0042, 0.0046, 0.0010)
    k2, g2 = st.stitch(np.where(z > 0.12, t.seam, 9), z, 0.0045, 0.0046, 0.0010)
    k, g = np.maximum(k, k2), np.maximum(g, g2)
    side = np.abs(np.abs(x) - f[0] - 0.012)
    d3, s3 = st.line(np.stack([side, yy], 1), st.smooth([(0.0, -0.196), (0.012, -0.178), (0.022, -0.150), (0.040, -0.128)]))
    d3 = np.where((t.N[:, 2] > 0.15) & (z > 0.03), d3, 9)
    for at in (0.0, 0.0042):  # two rows of stitches over the toes
        k3, g3 = st.stitch(d3, s3, at, 0.0042, 0.0010)
        k, g = np.maximum(k, k3), np.maximum(g, g3)
    C = st.mix(st.shade(C, 1 - 0.45 * cut - 0.28 * g), "#a58458", 0.75 * k)
    dust = step(0.11, -0.01, z) * (0.38 + 0.35 * st.n_(t.P, 26, 18, 3))
    C = st.mix(C, "#98805c", np.clip(dust, 0, 0.5))
    return dict(color=C, rough=np.clip(r + 0.25 * np.clip(dust, 0, 1), 0, 0.95), height=h - 0.0006 * cut - 0.0003 * g + 0.0003 * k, cloth="worn leather")


def p_sole(t):
    C, h, r = st.leather(t, "#33241a", "#8a7355", 0.4 * step(0.4, 1.0, np.abs(t.N[:, 2])), 1.0, 0.78, 8)
    k, g = st.stitch(t.edge, st.run(t.P), 0.0026, 0.0046, 0.0009)
    C = st.mix(C, "#a68a5c", 0.6 * k * (t.N[:, 2] > 0.6))
    return dict(color=st.mix(C, "#8f7a5c", 0.32), rough=r, height=h, cloth="leather")


def p_heel(t):
    C, h, r = st.leather(t, "#3a271b", "#7d6248", 0.2, 1.0, 0.68, 9)
    l = step(0.16, 0.02, np.abs(np.mod(t.P[:, 2] / 0.0052, 1) - 0.5))  # layers of leather
    return dict(color=st.mix(st.shade(C, 1 - 0.35 * l * (np.abs(t.N[:, 2]) < 0.6)), "#8f7a5c", 0.25), rough=r, height=h - 0.0004 * l, cloth="leather")


def p_brass(t):
    return st.metal(t, BRASS, "#4a3317", 0.34, 1, 0.65)


def p_horn(t):
    return dict(color=st.shade(st.base(t, "#c9bda2"), 1 + 0.12 * st.n_(t.P, 300, 411, 2)), rough=np.full(len(t.P), 0.40, np.float32), height=np.zeros(len(t.P), np.float32))


def p_loop(t):
    return dict(zip(("color", "height", "rough"), denim(t, worn=0.15)), cloth="denim")


def p_belt_edge(t):
    return dict(field.hide(t, "#3b2417", "#8a6240"), cloth="leather")


GEAR = ("hat", "belt", "buckle", "shoe", "star", "button", "cuff button", "scarf", "fleece")


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}. Hat, leather, metal, neckerchief and fleece have a sheet of their own, so that everything is sharper up close."""
    H, B, body, hand = pieces()
    gear_ = [q for q in body if q.name.startswith(GEAR) and not q.name.startswith("belt loop")]
    body = [q for q in body if not any(q is g for g in gear_)]
    return H, B, a.sheets(body=(body, res, 0.0016), gear=(gear_, res, 0.0016), gloves=(hand, res // 2, 0.0025))
