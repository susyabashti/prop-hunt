"""The Detective's game pieces and how each one is painted."""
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
from hunters.detective import clothes as dc
from hunters.detective import headgear
from skinpaint import step

BLUE, CANVAS, WEB, BRASS, STEEL, DARK = "#5f7f9f", "#5d4a34", "#3f3427", "#b08a48", "#83868a", "#34322f"
SLEEVE = [(0.002, -0.004), (0.007, 0.0016), (0.004, 0.0060), (-0.010, 0.0074), (-0.030, 0.0072), (-0.044, 0.0056), (-0.0445, 0.0006)]
COVER, TUCK, CALM, MOVES = headgear.cover, headgear.tuck, headgear.calm, ("balaclava",)  # the skin under the wool, how it lies and moves there, and what moves with it


def pieces():
    H, B = dc.stand()
    bx, bF, bW = c.surface(H, 1)
    waist, neck = B["pelvis"][1], B["neck_01"][1]
    shirt, vest, trousers, boots, gloves = (where.load("detective", k) for k in ("shirt", "vest", "trousers", "boots", "gloves"))
    names = skel.weights()[1]
    CUT.update(waist=waist, neck=neck, B=B)
    out = []
    v = vest["x"]
    down = 0.014 * step(waist[2] + 0.19, waist[2] + 0.07, v[:, 2]) * step(neck[1] - 0.04, neck[1] + 0.05, v[:, 1])
    vest = {**vest, "x": v - down[:, None] * (0, 0, 1), "W": tailor.without_legs(sew.stiff(vest["W"], names), names, vest["rest"][:, 2], waist[2])}  # the back reaches the belt

    # ---- shirt: only what shows
    shirt["W"] = tailor.without_legs(tailor.sleeve_weights(shirt, B, names), names, shirt["rest"][:, 2], waist[2])
    trousers["W"] = tailor.leg_weights(trousers, B, names)
    trousers["x"] = tailor.legs_apart(trousers, B, names)
    x, F, arm = shirt["x"], shirt["F"], shirt["arm"]
    x = sew.open_armpits(x, shirt["rest"], B)
    under = x[:, 2] < B["upperarm_l"][1][2] - 0.06
    x, k = fit.tuck(x, F, vest, 0.0040, 0.09, arm < np.where(under, 0.55, 0.92))
    whole = x.copy()
    rim = vest["x"][c.border(vest["F"], len(vest["x"])) > 0]
    edge, i = cKDTree(rim).query(x)
    hole = (np.abs(rim[i, 0]) > 0.085) & (rim[i, 2] > waist[2] + 0.12)
    x = x - c.normals(x, F) * (0.0045 * k * step(0.012, 0.040, edge))[:, None]
    hide = ((k > 0) & (edge > np.where(hole | (x[:, 2] < waist[2] + 0.15), 0.055, 0.018))) | (x[:, 2] < waist[2] - 0.004)
    ends = {s: shirt["x"][sew.loop(shirt["x"], shirt["F"], B["upperarm_" + s][2])] for s in "lr"}
    past = np.zeros(len(x), bool)  # the raw edge of the sleeve stays inside the rolled end
    for s in "lr":
        u0, u1 = B["upperarm_" + s][1:3]
        d = (u1 - u0) / np.linalg.norm(u1 - u0)
        past |= (arm > 0.6) & ((x[:, 0] > 0) == (s == "l")) & ((x - u0) @ d > ((ends[s] - u0) @ d).mean() - 0.012)
    G = sew.largest_parts(F[~sew.hidden(F, hide) & ~past[F].any(1)], len(x), 400)
    W = fit.together(x, shirt["W"], k, vest, edge, np.where(hole, -0.030, -0.004), 0.004)
    x, G, W, rest, arm, k, edge, hole = c.compact(x, G, W, shirt["rest"], arm, k, edge, hole)
    W = sew.ease_weights(x, G, W, (k > 0) | (edge < 0.02) & hole, reach=0.045, it=70)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G), arm=arm)
    y, T = a.lighter(x, G, 3000)
    m = y[T].mean(1)
    lab, glue = tailor.sleeves(m, sew.nearest(x, m, arm)[0], B)
    lab = np.where(lab < 0, (m[:, 1] > neck[1] + 0.005).astype(int), lab)
    out.append(a.Piece("shirt", y, T, h, a.tidy(lab, T), p_shirt, 1.0, glue, W=sew.nearest(x, y, W)[0]))
    for s in "lr":
        ax = B["upperarm_" + s][1:3]
        own = (shirt["arm"] > 0.75) & ((shirt["x"][:, 0] > 0) == (s == "l"))  # not the body beside the arm
        v, f = sew.rolled(ends[s], shirt["x"][own], ax, SLEEVE, seed=0.3 if s == "l" else 2.0)
        T = a.tris(f)
        out.append(a.Piece("rolled sleeve " + s, v, T, a.hi(v, f), (T.min(1) % 26 >= 13).astype(int), p_roll, 0.85, [(0, 1)], W=sew.nearest(shirt["x"][own], v, shirt["W"][own])[0]))

    tree = c.bvh(whole, shirt["F"])
    for i, z in enumerate((neck[2] - 0.098, neck[2] - 0.172)):
        q, n, *_ = tree.ray_cast(Vector((0.001, -1, z)), Vector((0, 1, 0)))
        v, f = sew.button()
        o = sew.solid(f"button{i}", v * 0.60 @ sew.frame(n).T + np.array(q), f, p_button, 0.8, None)
        o.W = np.repeat(sew.nearest(whole, np.array(q)[None], shirt["W"])[0], len(o.x), 0)
        out.append(o)

    # ---- load vest
    x, F = vest["x"], vest["F"]
    hv = a.hi(x, F, rest=vest["rest"], ridge=sew.ridges(x, F))
    y, T = a.lighter(x, F, 2300)
    m = y[T].mean(1)
    SIDE[:] = [waist[2], neck[2] - 0.12, neck[2]], [waist[1] + 0.01, neck[1] + 0.02, neck[1] + 0.012]
    wv = sew.nearest(x, y, vest["W"])[0]
    out.append(a.Piece("vest", y, T, hv, a.tidy((m[:, 1] > np.interp(m[:, 2], *SIDE)).astype(int), T), p_vest, 1.15, W=wv))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0070)
    out.append(a.Piece("vest edge", v, f, a.hi(v, f), np.zeros(2 * len(f), int), p_binding, 0.7, W=sew.nearest(y, v, wv)[0]))
    vt = c.bvh(x, F)
    soft = gear.nearest_weights((vest["x"], vest["W"]), (whole[shirt["arm"] < 0.4], shirt["W"][shirt["arm"] < 0.4]), (trousers["x"], trousers["W"]))

    def rigid(o, p):
        o.W = np.repeat(soft(np.asarray(p, float)[None]), len(o.x), 0)
        out.append(o)
    # pouches: two high on the chest, two pairs below, one on each side
    C = np.array([0, waist[1] + 0.005])
    low = float(waist[2]) + 0.045
    for i, (th, w, z0, z1, deep, tongue) in enumerate(((0.47, 0.066, 0.052, 0.185, 0.031, 0.10), (-0.47, 0.066, 0.052, 0.185, 0.031, 0.10), (0.98, 0.066, 0.052, 0.185, 0.031, 0.10), (-0.98, 0.066, 0.052, 0.185, 0.031, 0.10),
                                                      (-0.60, 0.105, 0.225, 0.310, 0.022, 0.14))):
        sack, lid = gear.pouch(vt, C, th, w, waist[2] + z0, waist[2] + z1, deep, 0.42 if i < 4 else 0.50, tongue)
        for name, (v, f, u_, v_), p in ((f"pouch {i}", sack, p_pouch), (f"flap {i}", lid, p_flap)):
            mid = v.mean(0)
            o = a.Piece(name, v, f, a.hi(v, f, u=u_, v=v_), np.zeros(len(a.tris(f)), int), p, 1.0, W=None)
            rigid(o, vest["x"][cKDTree(vest["x"]).query(mid)[1]])
            o.paint = lambda t, p=p, s=(w / 2, z1 - z0): p(t, *s)
        q = lid[0].reshape(-1, 8, 3)[4][3:5].mean(0)
        n = np.array([np.sin(th), -np.cos(th), 0.0])
        v, f = sew.lathe([(0.0062, 0.0), (0.0060, 0.0014), (0.0048, 0.0026), (0.0022, 0.0020), (0.0004, 0.0021)], 9)
        o = sew.solid(f"snap {i}", v @ sew.frame(n).T + q - (0, 0, 0.006 if i < 4 else 0.002) + n * 0.0006, f, p_dull, 0.8, None)
        rigid(o, vest["x"][cKDTree(vest["x"]).query(q)[1]])

    # the zip: teeth down the front, a slider and its tab
    zs = np.linspace(low + 0.004, neck[2] - 0.222, 14)
    P, N = [], []
    for z in zs:
        q, n, *_ = vt.ray_cast(Vector((0.0, -1, z)), Vector((0, 1, 0)))
        if q is not None and q.y < waist[1]:  # not through the open neck
            P.append(np.array(q)), N.append(np.array(n))
    P, N = np.array(P), np.array(N)
    for _ in range(3):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
    v, f = sew.strap(P, N, 0.011, 0.0022)
    out.append(a.Piece("zip", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_zip, 1.0, W=soft(v)))
    v, f = zip_tab()
    rigid(sew.solid("zip tab", v @ sew.frame(N[-1] * (1, 1, 0)).T + P[-1] + N[-1] * 0.0022, sew.outward(v, f), p_brass, 1.0, None), P[-1])

    # quilted pads on the front of both shoulders, each with four webbing loops
    for s, k in (("l", 1), ("r", -1)):
        g = []
        us, vs = np.linspace(-1, 1, 8), np.linspace(0, 1, 9)
        for v_ in vs:
            for u in us:
                z = neck[2] - 0.092 - 0.106 * v_
                x_ = k * (0.1115 + u * 0.0262)
                q, n = min((k_.ray_cast(Vector((x_, -1, z)), Vector((0, 1, 0)))[:2] for k_ in (vt, tree)), key=lambda t: t[0].y if t[0] is not None else 9)
                e = min(1 - abs(u), 2 * v_, 2 * (1 - v_))
                g.append(np.array(q) + np.array(n) * (0.0075 * step(0.0, 0.16, e) + 0.0006))
        g = np.array(g)
        f = shapes.grid(8, 9, closed=False)
        if c.normals(g, f)[:, 1].mean() > 0:
            f = f[:, ::-1]
        w = soft(g, 0.03)
        out.append(a.Piece("pad " + s, g, f, a.hi(g, f, v=np.repeat(vs, 8).astype(np.float32), u=np.tile(us, 9).astype(np.float32)), np.zeros(len(a.tris(f)), int), p_pad, 1.1, W=w))
        N = c.normals(g, f).reshape(9, 8, 3)
        G = g.reshape(9, 8, 3)
        PAD[s] = G, N
        for i, (r, q0) in enumerate(((2, 1), (4, 1), (2, 4), (4, 4))):
            pq = G[r:r + 2, q0:q0 + 3].mean((0, 1))
            n = N[r:r + 2, q0:q0 + 3].mean((0, 1))
            v, f = loop_()
            rigid(sew.solid(f"loop {s}{i}", v @ sew.frame(n).T + pq + n * 0.0008, f, p_loop, 0.8, None), pq)

    # ---- a brass magnifying glass hangs from the left pad
    G, N = PAD["l"]
    p, n = G[6, 3], np.array([0.10, -1.0, 0.0])
    n /= np.linalg.norm(n)
    M = sew.frame(n).T
    tip = Vector(p + n * 0.2 - np.array([0, 0, 0.085]))
    q = vt.ray_cast(tip, Vector(-n), 0.3)[0]
    lean = np.arctan2((p - np.array(q)) @ n if q is not None else 0.0, 0.085)  # it lies on the chest
    turn = np.array([[1, 0, 0], [0, np.cos(lean), np.sin(lean)], [0, -np.sin(lean), np.cos(lean)]])
    metal, glass, grip = magnifier()
    for name, (v, f), paint, sc in (("magnifier", metal, p_brass, 1.1), ("lens", glass, p_lens, 0.8), ("magnifier grip", grip, p_wood, 1.0)):
        v = v @ turn @ M + p + n * 0.010
        rigid(sew.solid(name, v, f, paint, sc, None), G[5, 3])

    # ---- a notebook with a pencil, pushed behind the flap of the chest pouch, and handcuffs on the belt
    th = -0.60
    d, side = np.array([np.sin(th), -np.cos(th), 0]), np.array([np.cos(th), np.sin(th), 0])
    q = vt.ray_cast(Vector(np.array([C[0], C[1], waist[2] + 0.335]) + d * 0.5), Vector(-d))[0]
    at = np.array(q) + d * 0.0100
    for name, (v, f), paint in (("notebook", box(0.078, 0.013, 0.105), p_book), ("pencil", pencil(), p_pencil)):
        v = v + ((0, 0, 0) if name == "notebook" else (0.047, 0.001, 0.018))
        y = np.radians(4)
        v = np.stack([v[:, 0] * np.cos(y) + v[:, 2] * np.sin(y), v[:, 1], -v[:, 0] * np.sin(y) + v[:, 2] * np.cos(y)], 1)
        w = at - (0, 0, 0.012) + side * v[:, :1] - d * v[:, 1:2] + np.array([0, 0, 1.0]) * v[:, 2:]
        o = sew.solid(name, w, sew.outward(w, f), None, 1.0, None)
        inv = np.linalg.inv(np.stack([side, -d, [0, 0, 1.0]], 1))
        o.paint = lambda t, paint=paint, inv=inv: paint(t, ((t.P - at + (0, 0, 0.012)) @ inv.T).astype(np.float32))
        rigid(o, np.array(q) - (0, 0, 0.05))

    # ---- trousers
    x, F = trousers["x"], trousers["F"]
    G = F[~sew.hidden(F, x[:, 2] > waist[2] + 0.016)]
    x, G, W, rest = c.compact(x, G, trousers["W"], trousers["rest"])
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G))
    y, T = a.lighter(x, G, 3000)
    m = y[T].mean(1)
    LEG[:] = tailor.side_line(B)
    out.append(a.Piece("trousers", y, T, h, a.tidy((m[:, 0] < 0) * 2 + (m[:, 1] > np.interp(m[:, 2], *LEG)), T), p_trousers, 0.92, W=sew.nearest(x, y, W)[0]))

    # ---- belt below the vest, handcuffs on it
    torso = np.concatenate([shirt["x"][shirt["arm"] < 0.3], trousers["x"]])
    belt = gear.Round(torso, C, waist[2] + 0.002, 0.0020)
    CUT["belt"] = belt
    out.append(belt.belt("belt", p_belt, 0.044, 0.0046, soft))
    v, f = sew.buckle()
    rigid(sew.solid("buckle", v * (0.80, 1.0, 1) @ sew.frame(belt.out(0)).T + belt.at(0, 0.0044), f, p_dull, 1.1, None), belt.at(0))
    hips = c.bvh(np.concatenate([trousers["x"], x]), np.concatenate([trousers["F"], G + len(trousers["x"])]))
    hang = hangs(B)
    for i, (t0, dz) in enumerate(((1.36, 0.0), (1.52, 0.012))):
        d, side = belt.out(t0), np.array([np.cos(t0), np.sin(t0), 0])
        an = np.linspace(0, 2 * np.pi, 17, endpoint=False)
        P = belt.at(t0, 0.0125 + 0.006 * i) + side * (0.0285 * np.sin(an))[:, None] + np.array([0, 0, 1.0]) * (-0.044 - dz + 0.0330 * np.cos(an))[:, None]
        for j, p in enumerate(P):
            q = hips.ray_cast(Vector(p + d * 0.2), Vector(-d), 0.4)[0]
            if q is not None:
                P[j] = p + d * max((np.array(q) - p) @ d + 0.0045, 0)
        o = gear.tubing(f"handcuff {i}", P, 0.0036, p_steel, 6, True)
        o.W = np.repeat(hang(P.mean(0)[None]), len(o.x), 0)
        out.append(o)
    v, f = box(0.020, 0.0020, 0.060)
    o = sew.solid("cuff strap", v @ np.stack([np.array([np.cos(1.42), np.sin(1.42), 0]), belt.out(1.42), [0, 0, 1.0]]) + belt.at(1.42, 0.0062) - (0, 0, 0.004), sew.outward(v, f), lambda t: p_edge(t), 0.8, None)
    rigid(o, belt.at(1.42))

    # ---- collar over the vest
    line = tailor.front_edge(whole, shirt["F"], neck)
    pads = [(PAD[s][0].reshape(-1, 3), shapes.grid(8, 9, closed=False) if s == "l" else shapes.grid(8, 9, closed=False)[:, ::-1]) for s in "lr"]
    pads = [(v, f if c.normals(v, f)[:, 1].mean() < 0 else f[:, ::-1]) for v, f in pads]
    top = vest["x"][(np.abs(vest["x"][:, 0]) < 0.11) & (vest["x"][:, 2] > neck[2] - 0.03)]
    slope = tailor.swell(whole, shirt["F"], vest["x"], vest["F"], sew.loop(vest["x"], vest["F"], top[np.abs(top[:, 0]).argmin()]))
    x, F, al, q = tailor.collar(line, tailor.Under((slope, shirt["F"]), *pads), neck, wide=0.066, point=0.084, start=0.095, stand=0.030, lean=24, lift=0.0055, seed=2)
    y, T = a.lighter(x, F, 860)
    out.append(a.Piece("collar", y, T, a.hi(x, F, al=al.astype(np.float32), q=q.astype(np.float32)), np.zeros(len(T), int), p_collar, 1.0, W=soft(y, 0.05)))

    # ---- boots
    more, uppers = tailor.shoe_pieces(boots, B, bW, bx, (p_boot, p_sole, p_sole), (740, 280, 90))
    out += more
    for s, (x, F, y, T, w) in uppers.items():
        v, f = gear.laces(c.bvh(x, F), s, B["foot_l"][1], 0.018, 0.115, 5)
        out.append(a.Piece(f"laces{s}", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_lace, 0.7, W=sew.nearest(y, v, w)[0]))

    hand = fingers.pieces(gloves, H, B, lambda t: fingers.leather(t, "#232120", "#5f564c", "#7d7265", studs="#8d8f92"), lambda t: fingers.skin(t, "#b98c72"), lambda t: fingers.edge(t))
    head = lambda p: sew.nearest(bx, p, bW)[0]
    return H, B, out, hand, headgear.balaclava(H, head), [*headgear.hat(H), *headgear.pipe(H)]


def hangs(B):
    from hunters.gatecrasher.sheets import hangs as of
    return of(None, B)


def box(w, t, h, bevel=0.0012):
    """A block with softened edges, standing on the origin's middle. X across, Y through, Z up."""
    q = sew.rounded(w, h, 0.004, 2)
    r = sew.rounded(w - 2 * bevel, h - 2 * bevel, 0.0034, 2)
    n = len(q)
    V = np.concatenate([np.column_stack([p[:, 0], np.full(n, y), p[:, 1]]) for p, y in ((r, -t / 2), (q, -t / 2 + bevel), (q, t / 2 - bevel), (r, t / 2))])
    F = np.concatenate([a.tris(shapes.grid(n, 4)), [[0, i, i + 1] for i in range(1, n - 1)], [[3 * n, 3 * n + i + 1, 3 * n + i] for i in range(1, n - 1)]])
    return V, F


def pencil():
    v, f = sew.lathe([(0.0034, -0.03), (0.0034, 0.058), (0.0035, 0.0585), (0.0035, 0.066), (0.0030, 0.0675), (0.0004, 0.068)], 6)
    return v, f


def zip_tab():
    v, f = box(0.0085, 0.0016, 0.021)
    q, g = box(0.0100, 0.0050, 0.0085)
    v, f, _ = sew.merge((v - (0, 0, 0.012), f), (q, g))
    return v[:, [0, 2, 1]] * (1, 1, -1), f


def loop_(w=0.021, h=0.0085):
    """A loop of webbing that stands off the pad. X across, Y up, Z out."""
    th = np.linspace(-1, 1, 6)
    X = np.stack([th * w / 2, 0 * th, 0.0058 * np.sqrt(np.clip(1 - np.abs(th) ** 4, 0, 1))], 1)
    V = np.concatenate([X + (0, -h / 2, 0), X + (0, h / 2, 0)])
    i = np.arange(5)
    return V, np.stack([i, i + 1, i + 7, i + 6], 1)


def magnifier(r=0.0265):
    """A folding glass that hangs from a ring. X across, Y up, Z away from the wearer; the ring is at the origin."""
    at = lambda v, y: v + (0, y, 0)
    rim = sew.lathe([(r * 0.90, -0.0036), (r, -0.0040), (r * 1.06, -0.0020), (r * 1.06, 0.0020), (r, 0.0040), (r * 0.90, 0.0036)], 22)
    t = np.linspace(0, 2 * np.pi, 10, endpoint=False)
    ring = shapes.tube(np.stack([0.0075 * np.cos(t), 0.0075 * np.sin(t) - 0.0062, 0 * t], 1), 0.0014, 5, closed=True, up=np.array([0, 0, 1.0]))
    v, f = sew.lathe([(0.0004, -0.047), (0.0050, -0.0465), (0.0054, -0.044), (0.0046, -0.041), (0.0052, -0.0385), (0.0040, -0.037), (0.0004, -0.0368)], 8)
    collar = v[:, [0, 2, 1]] * (1, 1, -1), f
    v, f = sew.lathe([(0.0004, -0.0140), (0.0040, -0.0136), (0.0044, -0.0120), (0.0040, -0.0108), (0.0004, -0.0106)], 8)
    cap = v[:, [0, 2, 1]] * (1, 1, -1), f
    v, f, _ = sew.merge((at(rim[0], -0.047 - r), rim[1]), (ring[0], sew.outward(*ring)), (collar[0], sew.outward(*collar)), (cap[0], sew.outward(*cap)))
    glass = sew.lathe([(r * 0.905, 0.0008), (r * 0.60, 0.0026), (r * 0.02, 0.0034)], 22)
    g, gf = sew.lathe([(0.0036, -0.0380), (0.0052, -0.0340), (0.0056, -0.0250), (0.0046, -0.0160), (0.0036, -0.0130)], 9)
    g = g[:, [0, 2, 1]] * (1, 1, -1)
    return (v, f), (at(glass[0], -0.047 - r), glass[1]), (g, gf[:, ::-1] if ((g - g.mean(0)) * c.normals(g, gf)).sum() < 0 else gf)


# ---------------------------------------------------------------- how each piece is painted

def chambray(t, U, V, rd=0):
    """Blue cloth with white threads across it."""
    w1, w2 = np.sin(U * 2 * np.pi / 0.0011), np.sin(V * 2 * np.pi / 0.0011)
    slub = st.n_(np.stack([U * 0.08, V, 0 * U], 1), 900, 301, 2) * 0.6 + st.n_(np.stack([U, V * 0.08, 0 * U], 1), 900, 302, 2) * 0.6
    big = st.n_(t.Q, 9, 303, 3)
    C = st.shade(st.base(t, BLUE), 1 + 0.05 * w1 * w2 + 0.09 * slub + 0.05 * big)
    C = st.mix(C, "#a9bccb", np.clip(0.10 + rd, 0, 0.45))
    return C, 0.00004 * slub, np.full(len(U), 0.88, np.float32)


def p_shirt(t):
    arm, rd = t.get("arm"), t.get("ridge")
    U, V = tailor.spread(t.Q, arm, CUT["B"])
    C, h, r = chambray(t, U, V, rd * 130)
    C = st.mix(C, "#3d5571", np.clip(-rd * 110, 0, 0.34))
    x, y, z = t.Q.T
    n = CUT["neck"]
    fr = (t.N[:, 1] < 0) & (arm < 0.4)
    front = np.where(fr, np.abs(np.abs(x) - 0.0155), 9)
    yoke = np.where((t.N[:, 1] > 0.2) & (arm < 0.4), np.abs(z - n[2] + 0.105 + 0.10 * np.abs(x)), 9)
    k, g = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    seam, round_ = tailor.armhole_seam(t.Q, arm, CUT["B"])
    for d, s_ in ((front, z), (yoke, x), (seam, round_)):
        for at in (0.0024, 0.0064):
            kk, gg = st.stitch(d, s_, at, 0.0030, 0.0007)
            k, g = np.maximum(k, kk), np.maximum(g, gg)
    cut = np.maximum.reduce([step(0.0016, 0.0003, front), step(0.0016, 0.0003, yoke), 0.8 * step(0.0014, 0.0003, seam)])
    C = st.mix(st.shade(C, 1 - 0.34 * cut - 0.12 * g), "#cdd6da", 0.6 * k)
    C = st.mix(C, "#40566e", 0.16 * step(0.4, 1.4, st.n_(t.Q, 13, 304, 4, 0.6)))
    return dict(color=C, rough=r, height=h - 0.0005 * cut - 0.0002 * g + 0.0001 * k)


def p_roll(t):
    C, h, r = chambray(t, st.run(t.P), t.P[:, 0] - t.P[:, 1])
    C = st.mix(C, "#b9c8d2", 0.42)
    fold = st.n_(t.P, 70, 71, 3)
    k, g = st.stitch(t.hem, st.run(t.P) * 1.4, 0.0070, 0.0030, 0.0008)
    k2, g2 = st.stitch(t.hem, st.run(t.P) * 1.4, 0.0230, 0.0030, 0.0008)
    k, g = np.maximum(k, k2), np.maximum(g, g2)
    C = st.mix(st.shade(C, 1 - 0.14 * g + 0.05 * fold), "#eef0ec", 0.6 * k)
    return dict(color=C, rough=r, height=h + 0.0007 * fold - 0.0002 * g)


def p_collar(t):
    al, q = t.get("al"), t.get("q")
    C, h, r = chambray(t, al * 0.46, q * 0.075, 0.05)
    k, g = st.stitch(np.where(q > 0.2, t.hem, 9), al * 0.46 + q * 0.07, 0.0055, 0.0030, 0.0008)
    C = st.mix(st.shade(C, 1 - 0.16 * g), "#cdd6da", 0.6 * k)
    C = st.mix(C, "#a9bccb", 0.30 * step(0.0022, 0.0, t.hem))
    return dict(color=C, rough=r, height=h - 0.0002 * g)


def canvas(t, U, V, rd=0, col=CANVAS):
    """Heavy waxed cotton: a tight weave, rubbed pale on every edge."""
    w = np.sin(U * 2 * np.pi / 0.0014) * np.sin(V * 2 * np.pi / 0.0014)
    slub, big, mid = st.n_(t.P, 900, 311, 2), st.n_(t.P, 11, 312, 3), st.n_(t.P, 55, 313, 3)
    C = st.shade(st.base(t, col), 1 + 0.08 * w + 0.06 * slub + 0.08 * big)
    C = st.mix(C, "#9a8360", np.clip(0.08 + 0.10 * big + 0.06 * mid + rd, 0, 0.5))
    C = st.mix(C, "#2f261b", 0.26 * step(0.3, 1.4, st.n_(t.P, 20, 314, 4, 0.6)))
    return C, 0.00008 * w + 0.00005 * slub, np.clip(0.80 + 0.06 * mid, 0.6, 0.95).astype(np.float32)


THREAD = "#b9a27a"


def sewn(t, C, h, d, along, at, thread=THREAD):
    k, g = st.stitch(d, along, at, 0.0038, 0.0010)
    return st.mix(st.shade(C, 1 - 0.24 * g), thread, 0.72 * k), h - 0.0004 * g + 0.0002 * k


def p_vest(t):
    x, y, z = t.Q.T
    w, n = float(CUT["waist"][2]), CUT["neck"]
    rd = t.get("ridge")
    C, h, r = canvas(t, x + 0.5 * y, z, np.clip(rd * 130, -0.05, 0.3) + 0.28 * step(0.006, 0.0, t.hem))
    fr = t.P[:, 1] < np.interp(t.P[:, 2], *SIDE)
    ax = np.abs(x)
    side = tailor.across(t, SIDE)
    # three bands of webbing all the way round, sewn down every four centimetres; on the back a drag handle and quilting
    row = np.min([np.abs(z - w - q) for q in (0.075, 0.120, 0.165)], 0)
    web = step(0.0125, 0.0119, row) * (z < w + 0.19)
    U = np.where(fr, x, 0.5 - x)
    Cw = st.shade(st.base(t, WEB), 1 + 0.10 * np.sin(z * 2 * np.pi / 0.0016) + 0.07 * st.n_(t.P, 700, 321, 2))
    Cw = st.mix(Cw, "#8a7350", 0.30 * step(0.0025, 0.0, np.abs(row - 0.0122)))
    C = np.where(web[:, None] > 0.5, Cw, C).astype(np.float32)
    h = h + 0.0011 * web
    tack = np.abs(np.mod(U / 0.038, 1) - 0.5) * 0.038
    C = st.mix(C, THREAD, 0.55 * web * step(0.0012, 0.0006, np.abs(tack)) * step(0.0105, 0.0100, row))
    C = st.shade(C, 1 - 0.38 * step(0.0020, 0.0002, np.abs(row - 0.0127)) * (z < w + 0.19))
    yoke = np.where(fr, np.abs(z - (n[2] - 0.185) - 0.05 * ax), np.abs(z - (n[2] - 0.120)))
    zipside = np.where(fr & (z < n[2] - 0.215), np.abs(ax - 0.014), 9)
    quilt = np.where(~fr & (z < n[2] - 0.130) & (z > w + 0.205), np.minimum(np.abs(np.mod((x + z) / 0.052, 1) - 0.5), np.abs(np.mod((x - z) / 0.052, 1) - 0.5)) * 0.052 * 0.7, 9)
    cut = np.maximum.reduce([step(0.0016, 0.0003, side), step(0.0016, 0.0003, yoke), step(0.0014, 0.0003, zipside)])
    C, h = st.shade(C, 1 - 0.40 * cut), h - 0.0006 * cut
    for d, s_, at in ((t.hem, st.run(t.P), 0.0085), (yoke, x, 0.0035), (yoke, x, 0.0080), (zipside, z, 0.0030), (side, z, 0.0050)):
        C, h = sewn(t, C, h, d, s_, at)
    C, h = sewn(t, C, h, quilt, x * 2, 0.0)
    h = h - 0.0016 * np.exp(-(quilt / 0.0040) ** 2)
    return dict(color=C, rough=r, height=h)


def p_binding(t):
    w = np.sin(st.run(t.P) * 2 * np.pi / 0.0018)
    C = st.shade(st.base(t, WEB), 1 + 0.14 * w + 0.08 * st.n_(t.P, 60, 331, 3))
    return dict(color=st.mix(C, "#8a7350", 0.25 * step(0.0020, 0.0, t.hem)), rough=np.full(len(w), 0.86, np.float32), height=0.00012 * w)


def p_pouch(t, half, high):
    u, v = t.get("u"), t.get("v")
    C, h, r = canvas(t, u * half, v * high, 0.30 * step(0.84, 0.99, np.abs(u)) + 0.25 * step(0.88, 0.99, v))
    e = (1 - np.abs(u)) * half
    C, h = sewn(t, C, h, e, v * high, 0.0050)
    C, h = sewn(t, C, h, (1 - v) * high, u * half, 0.0090)
    pleat = np.abs(np.abs(u) * half - half * 0.42)
    C = st.shade(C, 1 - 0.32 * step(0.0026, 0.0003, pleat))
    return dict(color=C, rough=r, height=h - 0.0009 * step(0.0026, 0.0002, pleat))


def p_flap(t, half, high):
    u, v = t.get("u"), t.get("v")
    C, h, r = canvas(t, u * half + 0.3, v * high, 0.34 * step(0.0055, 0.0, t.hem) + 0.08)
    C, h = sewn(t, C, h, t.hem, st.run(t.P) + t.P[:, 0], 0.0048)
    C, h = sewn(t, C, h, t.hem, st.run(t.P) + t.P[:, 0], 0.0092)
    band = step(0.0105, 0.0100, np.abs(u) * half)
    C = np.where(band[:, None] > 0.5, st.shade(st.base(t, WEB), 1 + 0.12 * np.sin(v * high * 2 * np.pi / 0.0016)), C).astype(np.float32)
    C = st.shade(C, 1 - 0.35 * step(0.0014, 0.0002, np.abs(np.abs(u) * half - 0.0104)))
    return dict(color=C, rough=r, height=h + 0.0009 * band)


def p_pad(t):
    """Quilted in bars across the shoulder."""
    u, v = t.get("u"), t.get("v")
    C, h, r = canvas(t, u * 0.03, v * 0.12, 0.22 * step(0.006, 0.0, t.hem), "#4a3b2a")
    q = np.abs(np.mod(v * 8, 1) - 0.5) * 0.015
    C, h = sewn(t, C, h, 0.0075 - q, u * 0.03, 0.0)
    C, h = sewn(t, C, h, t.hem, st.run(t.P), 0.0040)
    return dict(color=st.shade(C, 1 - 0.18 * step(0.0040, 0.0, 0.0075 - q)), rough=r, height=h + 0.0024 * np.sqrt(np.clip(1 - (q / 0.0078) ** 2, 0, 1)))


def p_loop(t):
    w = np.sin((t.P[:, 2] + 0.4 * t.P[:, 0]) * 2 * np.pi / 0.0015)
    C = st.shade(st.base(t, "#a9977a"), 1 + 0.12 * w)
    return dict(color=st.mix(C, "#6f6048", 0.4 * step(0.0014, 0.0, t.edge)), rough=np.full(len(w), 0.84, np.float32), height=0.00015 * w)


def p_zip(t):
    x, z = t.P[:, 0], t.P[:, 2]
    r = st.metal(t, "#a88a52", "#4a3317", 0.32, 1, 0.5)
    on = np.abs(x) < 0.0032
    tooth = np.mod(z / 0.0030 + 0.5 * (x > 0), 1) < 0.52
    C = st.shade(st.base(t, "#2c241b"), 1 + 0.12 * np.sin(z * 2 * np.pi / 0.0014))
    m = on & tooth
    return dict(color=np.where(m[:, None], r["color"], C * np.where(on, 0.4, 1)[:, None]).astype(np.float32), rough=np.where(m, r["rough"], 0.85).astype(np.float32), metal=np.where(m, r["metal"], 0).astype(np.float32), height=(0.0009 * m).astype(np.float32))


def p_brass(t):
    return st.metal(t, BRASS, "#4a3317", 0.27, 1, 0.50)


def p_dull(t):
    return st.metal(t, "#6f6552", "#2e281e", 0.40, 4, 0.60)


def p_steel(t):
    return st.metal(t, STEEL, "#3a3330", 0.26, 7, 0.40)


def p_button(t):
    C = st.shade(st.base(t, "#cfc8b8"), 1 + 0.10 * st.n_(t.P, 300, 345, 2))
    return dict(color=C, rough=np.full(len(C), 0.25, np.float32), height=np.zeros(len(C), np.float32))


def p_lens(t):
    big = st.n_(t.P, 160, 341, 2)
    return dict(color=st.shade(st.base(t, "#7f8f90"), 1 + 0.06 * big), rough=np.full(len(big), 0.07, np.float32), metal=np.full(len(big), 0.25, np.float32), height=np.zeros(len(big), np.float32))


def p_wood(t):
    grain = st.n_(t.P * (1, 1, 0.12), 500, 351, 3)
    return dict(color=st.shade(st.base(t, "#2a1a12"), 1 + 0.30 * grain), rough=np.full(len(grain), 0.30, np.float32), height=0.00004 * grain)


def p_book(t, own):
    """A worn pocket book: dark red covers, paper between them, an elastic band."""
    x, y, z = own.T
    C, h, r = st.leather(t, "#5a2026", "#9a5a50", 0.5 * step(0.0030, 0.0, np.minimum(0.039 - np.abs(x), 0.0525 - np.abs(z))), 0.8, 0.50, 361)
    paper = (np.abs(y) < 0.0045) & (np.maximum(np.abs(x) - 0.036, np.abs(z) - 0.049) > 0) & (x > -0.036)
    P = st.shade(st.base(t, "#d8cbae"), 1 + 0.12 * np.sin(y * 2 * np.pi / 0.0007))
    C = np.where(paper[:, None], P, C)
    band = np.abs(x - 0.024) < 0.0030
    C = np.where(band[:, None], st.base(t, "#1f1d1c"), C).astype(np.float32)
    return dict(color=C, rough=np.where(paper, 0.9, r).astype(np.float32), height=(h + 0.0006 * band - 0.0008 * paper).astype(np.float32))


def p_pencil(t, own):
    z = own[:, 2]
    C = st.base(t, "#c98f2c")
    C = np.where((z > 0.076)[:, None], st.base(t, "#9a9a94"), C)
    C = np.where((z > 0.0845)[:, None], st.base(t, "#b06a62"), C).astype(np.float32)
    return dict(color=C, rough=np.full(len(z), 0.45, np.float32), height=np.zeros(len(z), np.float32))


def p_edge(t, col="#2f2119"):
    C, h, r = st.leather(t, col, "#7a5a3e", 0.35, 0.6, 0.55, 5)
    return dict(color=C, rough=r, height=h)


def p_trousers(t):
    """Charcoal work trousers: tight twill, thigh pockets with flaps, doubled knees."""
    x, y, z = t.Q.T
    rd = t.get("ridge")
    B, w = CUT["B"], float(CUT["waist"][2])
    knee = B["calf_l"][1][2]
    ax = np.abs(x)
    cx = np.interp(z, [0.08, knee, B["thigh_l"][1][2]], [B["foot_l"][1][0], B["calf_l"][1][0], B["thigh_l"][1][0] + 0.02])
    cy = np.interp(z, *LEG)
    u = np.arctan2(ax - cx, -(y - cy)) * 0.080
    tw = np.sin((u + z * 1.6) * 2 * np.pi / 0.0018)
    slub, big = st.n_(t.Q * (1, 1, 0.10), 800, 371, 2), st.n_(t.Q, 9, 372, 3)
    C = st.shade(st.base(t, DARK), 1 + 0.07 * tw + 0.07 * slub + 0.08 * big)
    C = st.mix(C, "#77726a", np.clip(0.08 + rd * 140, 0, 0.45))
    C = st.shade(C, 1 - np.clip(-rd * 90, 0, 0.30))
    h = 0.00006 * tw
    top = w + 0.014
    fr = t.N[:, 1] < 0.10
    side = np.minimum(tailor.across(t, LEG), np.where(t.P[:, 2] > B["thigh_l"][1][2] - 0.05, np.abs(t.P[:, 0]), 9))
    # thigh pockets sit on the side seam; u runs from the front crease outwards
    pu, pz = u - 0.118, z - (knee + 0.225)
    pocket = np.maximum(np.abs(pu) - 0.066, np.abs(pz) - 0.085)
    flap = np.maximum(np.abs(pu) - 0.070, np.maximum(pz - 0.098, 0.040 - pz - 0.010 * np.cos(np.clip(pu / 0.070, -1, 1) * np.pi)))
    knee_ = np.where(fr, np.maximum(np.abs(u) - 0.062, np.abs(z - knee + 0.010) - 0.105), 9)
    slant = np.where(fr & (z > top - 0.15), st.line(np.stack([ax, z], 1), [(0.105, top), (0.152, top - 0.150)])[0], 9)
    seat = np.where(fr, 9, np.maximum(np.abs(ax - 0.088) - 0.055, np.abs(z - top + 0.150) - 0.062))
    k, g = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    inside = lambda d: np.where(d < 0, -d, 9)
    for d, s_ in ((inside(pocket), u + z), (inside(flap), u + z), (inside(knee_), u + z), (slant, z), (inside(seat), u + z), (side, z)):
        for at in (0.0028, 0.0078):
            kk, gg = st.stitch(d, s_, at, 0.0036, 0.0009)
            k, g = np.maximum(k, kk), np.maximum(g, gg)
    kk, gg = st.stitch(t.hem, u, 0.014, 0.0036, 0.0009)
    k, g = np.maximum(k, kk * (z < 0.5)), np.maximum(g, gg * (z < 0.5))
    cut = np.maximum.reduce([step(0.0016, 0.0003, side), step(0.0015, 0.0003, np.abs(pocket)) * (flap > 0), step(0.0016, 0.0003, np.abs(flap)), step(0.0014, 0.0002, np.abs(knee_)), step(0.0015, 0.0003, slant), step(0.0014, 0.0002, np.abs(seat))])
    C = st.mix(st.shade(C, 1 - 0.42 * cut - 0.14 * g), "#8d8574", 0.55 * k)
    h = h + 0.0011 * (pocket < 0) + 0.0013 * (flap < 0) + 0.0008 * (knee_ < 0) + 0.0008 * (seat < 0) - 0.0005 * cut - 0.0002 * g
    but = np.hypot(pu, pz - 0.052)
    C = st.mix(C, "#1b1917", 0.9 * step(0.0072, 0.0066, but))
    C = st.mix(C, "#8a7c62", np.clip(step(0.30, 0.08, z) * (0.16 + 0.26 * st.n_(t.Q, 20, 373, 3)) + 0.18 * (knee_ < 0) * step(-0.2, 1.0, st.n_(t.Q, 26, 374, 3)), 0, 0.42))
    return dict(color=C, rough=np.full(len(C), 0.88, np.float32), height=(h + 0.0012 * step(0.0072, 0.0060, but)).astype(np.float32))


def p_belt(t):
    b = CUT["belt"]
    e = 0.022 - np.abs(t.P[:, 2] - b.z)
    C, h, r = st.leather(t, "#2f2119", "#7a5a3e", 0.7 * step(0.004, 0.0, e) + 0.15 * step(0.2, 1.2, st.n_(t.P, 26, 121, 3)), 1.0, 0.44, 122)
    th = np.arctan2(t.P[:, 0] - b.C[0], -(t.P[:, 1] - b.C[1])) * 0.17
    C, h = sewn(t, C, h, e, th, 0.0046, "#a88a5c")
    return dict(color=C, rough=r, height=h)


def p_lace(t):
    w = np.sin((t.P[:, 2] + t.P[:, 1]) * 2 * np.pi / 0.0018)
    return dict(color=st.shade(st.base(t, "#6b573c"), 1 + 0.14 * w), rough=np.full(len(w), 0.9, np.float32), height=0.0002 * w)


def p_boot(t):
    """Brown lace-up boots with a capped toe."""
    x, y, z = t.P.T
    foot = CUT["B"]["foot_l"][1]
    ax = np.abs(x) - foot[0] - 0.004
    toe = y + 0.128 - 9 * ax ** 2
    scuff = np.clip(st.n_(t.P * (1, 0.4, 1), 60, 14, 3), 0, 1)
    cr, an = np.exp(-((y + 0.095) / 0.022) ** 2) * step(0.03, 0.06, z), np.exp(-((z - 0.125) / 0.030) ** 2)
    w1, w2 = np.abs(st.n_(t.P * (0.5, 1.6, 1.0), 85, 15, 2)), np.abs(st.n_(t.P * (0.5, 0.6, 1.9), 60, 16, 2))
    crease = np.exp(-(w1 / 0.10) ** 2) * cr + np.exp(-(w2 / 0.10) ** 2) * an
    wear = 0.45 * step(0.002, -0.002, toe) * (0.3 + scuff) + 0.35 * step(0.055, 0.0, z) * scuff + 0.4 * step(0.004, 0.0, t.hem) + 0.25 * crease
    C, h, r = st.leather(t, "#3f281b", "#8a6240", wear, 1.0, 0.42, 6)
    face = np.where((t.N[:, 1] < 0.35) & (y > -0.098) & (y < foot[1] + 0.03) & (z > 0.055), np.abs(ax) - 0.030, 9)
    slit = np.where(face < 0, np.abs(np.abs(ax) - 0.0085), 9)
    heel = np.where(z < 0.085, np.abs(y - foot[1] - 0.030 + 0.3 * (z - 0.05)), 9)
    collar = np.abs(z - 0.165)
    lines = [np.abs(face), np.abs(toe) * np.where(z > 0.022, 1, 99), heel, collar, np.where(z > 0.1, t.seam, 9)]
    k, g = np.zeros(len(z), np.float32), np.zeros(len(z), np.float32)
    for d, s_ in zip(lines, (z - y, x, z, x + y, z)):
        for at in (0.0028, 0.0068):
            kk, gg = st.stitch(d, s_, at, 0.0040, 0.0009)
            k, g = np.maximum(k, kk), np.maximum(g, gg)
    cut = np.maximum.reduce([step(0.0014, 0.0002, d) for d in (lines[0], lines[1], heel, collar, slit)])
    C = st.shade(C, 1 - 0.26 * g - 0.45 * cut - 0.32 * crease)
    C = st.mix(C, "#a88a5c", 0.70 * k)
    dust = step(0.10, -0.01, z) * (0.30 + 0.35 * st.n_(t.P, 26, 18, 3))
    C = st.mix(C, "#8a7a5e", np.clip(dust, 0, 0.45))
    h = h - 0.0010 * crease - 0.0003 * g + 0.0002 * k - 0.0006 * cut + 0.0007 * (toe < 0) * (z > 0.02) + 0.0007 * (face < 0) * (np.abs(ax) > 0.0085)
    return dict(color=C, rough=np.clip(r + 0.30 * np.clip(dust, 0, 1), 0, 0.95), height=h.astype(np.float32))


def p_sole(t):
    C, h, r = st.leather(t, "#231d19", "#7d6b52", 0.4 * step(0.4, 1.0, np.abs(t.N[:, 2])), 1.0, 0.78, 8)
    side = np.abs(t.N[:, 2]) < 0.6
    tread = step(-0.2, 0.2, np.sin((t.P[:, 1] + 0.7 * np.abs(t.P[:, 0])) * 2 * np.pi / 0.014))
    return dict(color=st.mix(C, "#8a7a5e", 0.28), rough=r, height=(h + np.where(side, 0.0004, 0.0018) * tread).astype(np.float32))


CUT, SIDE, LEG, PAD = {}, [], [], {}


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, body, hand, wool, hat = pieces()
    return H, B, a.sheets(body=(body, res), gloves=(hand, res // 2), balaclava=(wool, res // 2), hat=(hat, res // 2))
