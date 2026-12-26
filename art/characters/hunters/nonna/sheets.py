"""Nonna's game pieces and how each one is painted."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import fit
import sew
import shapes
import skel
import stuff as st
import where
from hunters.nonna import clothes as nc
from skinpaint import step

PLUM, CREAM, LINEN, BRICK, WOOL = "#523a5c", "#dccfb4", "#d8ccb2", "#a4462a", "#a8321c"


def hangs(x, B):
    """Bone weights for a skirt: it turns with the hips, and from the middle of the thigh down each half follows its leg."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    hip, knee = B["thigh_l"][1][2], B["calf_l"][1][2]
    t = 0.94 * step(hip + 0.03, hip - 0.60 * (hip - knee), x[:, 2])
    left = step(-0.075, 0.075, x[:, 0])
    W = np.zeros((len(x), len(names)))
    W[:, n["pelvis"]], W[:, n["thigh_l"]], W[:, n["thigh_r"]] = 1 - t, t * left, t * (1 - left)
    return W


def cinch(x, skirt, over, who=True, z0=-0.040, z1=-0.008):
    """Bring the cloth near the waist to `over` metres outside the waistline, fully from height z1 on, starting at z0."""
    d = x[:, :2] - skirt["C"]
    r = np.maximum(np.hypot(*d.T), 1e-6)
    line = np.interp(np.mod(np.arctan2(d[:, 0], -d[:, 1]), 2 * np.pi), np.linspace(0, 2 * np.pi, len(skirt["r"]) + 1), np.r_[skirt["r"], skirt["r"][:1]])
    k = step(skirt["w"] + z0, skirt["w"] + z1, x[:, 2]) * who
    y = x.copy()
    y[:, :2] = skirt["C"] + d * (1 + k * ((line + over) / r - 1))[:, None]
    return y


def strip(P, side):
    """A ribbon along the points P. side = half its width, as a vector per point."""
    V = np.concatenate([P - side, P + side])
    i = np.arange(len(P) - 1)
    return V, np.stack([i, i + 1, i + 1 + len(P), i + len(P)], 1)


def bow(at, out, behind, w=0.019):
    """The apron strings, tied behind her back: two loops, two tails and a knot. at = where, out = away from the back, behind(points) = how far the skirt reaches there."""
    side = np.array([-out[1], out[0], 0])
    up = np.array([0, 0, 1.0])
    V, F, m = [], [], 0

    def add(v, f):
        nonlocal m
        V.append(v), F.append(f + m)
        m += len(v)
    for s in (-1, 1):
        t = np.linspace(0, 1, 15)
        a_ = t * 2 * np.pi
        long, fat = 0.098 + 0.007 * s, 0.024
        x = long * np.sin(a_ / 2) ** 1.3 * s
        drop = -0.040 * np.sin(a_ / 2) ** 2 - 0.004 * s
        P = at + side * x[:, None] + out * (0.008 + fat * np.sin(a_ / 2) * (0.5 + 0.5 * np.cos(a_ / 2)) + 0.002 * t)[:, None] + up * drop[:, None]
        width = w * (0.45 + 0.55 * np.sin(a_ / 2))
        lean = up + side * 0.35 * s * np.sin(a_ / 2)[:, None]
        add(*strip(P, lean * width[:, None]))
        t = np.linspace(0, 1, 14)
        long = 0.255 + 0.035 * s
        P = at - up * 0.004 + side * (s * (0.012 + 0.060 * t ** 0.8 + 0.006 * np.sin(5 * t + s)))[:, None] + out * (0.010 + 0.022 * t + 0.004 * np.sin(6 * t + 2 * s))[:, None] - up * (long * t)[:, None]
        P[:, 1] = np.maximum(P[:, 1], behind(P) + 0.007)
        width = w * (0.40 + 0.60 * np.minimum(t * 5, 1))
        turn = side + out * (0.35 * np.sin(4 * t + s))[:, None] + up * 0.16 * s
        add(*strip(P, turn * width[:, None]))
    v, f = sew.lathe([(0.001, -0.017), (0.0085, -0.0135), (0.0110, 0.0), (0.0085, 0.0135), (0.001, 0.017)], 8)
    add(at + out * 0.012 + side * v[:, :1] + out * v[:, 1:2] * 0.9 + up * v[:, 2:], f)
    return np.concatenate(V), np.concatenate(F), len(V[-1])


def glasses(H):
    """Round wire glasses, a little low on the nose."""
    eye = {s: H.joint(f"{s}-eye") for s in "lr"}
    head = c.bvh(*c.surface(H, 1)[:2])
    parts = []
    r = 0.0215
    t = np.linspace(0, 2 * np.pi, 26, endpoint=False)
    y = min(eye["l"][1], eye["r"][1]) - 0.0325
    mid = (eye["l"] + eye["r"]) / 2
    lean = 0.16
    for s, e in eye.items():
        cx = mid[0] + (e[0] - mid[0]) * 1.03
        z = r * np.sin(t)
        parts.append(shapes.tube(np.stack([cx + r * 1.04 * np.cos(t), y + lean * z + 0.10 * np.abs(cx + r * 1.04 * np.cos(t) - mid[0]) ** 1.0 * 0.5, mid[2] - 0.0060 + z], 1), 0.00100, 4, closed=True))
    inner = abs(eye["l"][0] - mid[0]) * 1.03 - r * 1.04
    q = np.linspace(-1, 1, 9)
    parts.append(shapes.tube(np.stack([mid[0] + q * inner, y - 0.0015 * (1 - q ** 2) + 0.05 * inner, mid[2] - 0.002 + 0.0050 * (1 - q ** 2)], 1), 0.00105, 4))
    for k in (1, -1):
        s = "l" if k > 0 else "r"
        x0 = mid[0] + (eye[s][0] - mid[0]) * 1.03 + k * r * 1.04
        # from the rim straight back past the temple, over the ear where it meets the head, and down behind it
        over = np.array([(0.030, 0.0005), (0.050, 0.0045), (0.062, 0.0064), (0.070, 0.0064), (0.078, 0.0044), (0.0855, -0.0010), (0.0905, -0.0100), (0.0930, -0.0210)])
        yz = np.concatenate([np.stack([np.linspace(y + 0.0040, mid[1] + 0.012, 5), np.linspace(mid[2] - 0.0040, mid[2] - 0.0010, 5)], 1), over + mid[1:]])
        far = []
        for y_, z_ in yz:
            on_ear = mid[1] + 0.056 < y_ < mid[1] + 0.088  # there the skull just above the ear counts
            h = head.ray_cast(Vector((mid[0] + k * 0.14, y_, mid[2] + 0.009 if on_ear else z_)), Vector((-k, 0, 0)))[0]
            far.append((h.x - mid[0]) * k + 0.0018 if h else 0)
        far[0] = abs(x0 - mid[0])
        n = 8  # as far as the ear the wire is taut: it touches the head only where it has to
        for i in range(1, n):
            far[i] = max(far[i], *(far[p] + (far[q] - far[p]) * (yz[i, 0] - yz[p, 0]) / (yz[q, 0] - yz[p, 0]) for p in range(i) for q in range(i + 1, n + 1)))
        P = np.column_stack([mid[0] + k * np.array(far), yz])
        parts.append(shapes.tube(P, 0.00100, 4))
    V, T, L, glue, m, n = [], [], [], [], 0, 0
    for v, f in parts:  # each wire is cut open along its length, or it gets no room on the sheet
        t = a.tris(f)
        strips = 1 + len(v) // 60
        lab, g = sew.slit(t, 4, len(v) // 4, strips)
        V.append(v), T.append(t + m), L.append(lab + n)
        glue += [(i + n, j + n) for i, j in g]
        m, n = m + len(v), n + 3 * strips
    return np.concatenate(V), np.concatenate(T), np.concatenate(L), glue


def lobes(H):
    """Where the ears end: one point and the way out for each side."""
    x = c.surface(H, 1)[0]
    e = H.joint("l-eye")
    x = x[(np.abs(x[:, 2] - e[2] + 0.02) < 0.06) & (x[:, 1] > e[1] + 0.05)]
    out = []
    for k in (1, -1):
        q = x[x[:, 0] * k > np.abs(x[:, 0]).max() - 0.0075]
        out.append((q[np.argmin(q[:, 2])], np.array([k, -0.25, 0]) / np.hypot(1, 0.25)))
    return out


def pieces():
    H, B = nc.stand()
    bx, bF, bW = c.surface(H, 1)
    waist, neck = nc.waist(B), B["neck_01"][1]
    top, skirt, apron, shawl, boots, stockings, gloves = (where.load("nonna", k) for k in ("top", "skirt", "apron", "shawl", "boots", "stockings", "gloves"))
    out = []
    CUT.update(waist=waist, neck=neck, C=skirt["C"], B=B, r=skirt["r"])

    def edge_of(d):
        return cKDTree(d["x"][c.border(d["F"], len(d["x"])) > 0])

    def soft(x, r=0.04):
        return sew.blend(x, sew.nearest(bx, x, bW)[0], r)

    # ---- bodice: only what shows below the shawl, and at the neck
    x, F, arm = top["x"], top["F"], top["arm"]
    x = sew.open_armpits(x, top["rest"], B)
    shawl = {**shawl, "W": soft(shawl["x"], 0.05)}
    x, k = fit.tuck(x, F, shawl, 0.0070, 0.06)
    # at the waist it bulges a little over the band
    x = c.relax(cinch(x, skirt, 0.013, arm < 0.3, 0.060, 0.016), F, 3, 0.5)
    x = cinch(x, skirt, 0.009, arm < 0.3, 0.012, 0.004)
    d = edge_of(shawl).query(x)[0]
    G = F[~sew.hidden(F, ((k > 0) & (d > 0.065)) | (x[:, 2] < waist - 0.012))]
    x, G, W, rest, arm = c.compact(x, G, fit.together(x, top["W"], k, shawl, d, np.where(arm < 0.5, -0.004, 0.0), np.where(arm < 0.5, 0.010, 0.030)), top["rest"], arm)
    for side in (1, -1):  # Taken in under the arms, or it comes through the shawl there when an arm goes up.
        off = np.sum(((x - (0.175 * side, -0.05, 1.16)) / (0.09, 0.108, 0.09)) ** 2, 1)
        x[:, 0] -= 0.03 * side * np.maximum(1 - off, 0)
    W = sew.ease_weights(x, G, W, arm < 0.35, jump=0.06, reach=0.03, it=60)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G), arm=arm)
    y, T = a.lighter(x, G, 2380)
    m = y[T].mean(1)
    ra, = sew.nearest(x, m, arm)
    lab = (m[:, 1] > neck[1] + 0.012).astype(int)
    for s, k0 in (("l", 2), ("r", 5)):  # a sleeve opens flat along its underside
        u0, u1 = B["upperarm_" + s][1], B["upperarm_" + s][2]
        ax = (u1 - u0) / np.linalg.norm(u1 - u0)
        e1 = np.array([0.0, 0.0, 1.0]) - ax * ax[2]
        an = np.degrees(np.arctan2((m - u0) @ np.cross(ax, e1 / np.linalg.norm(e1)), (m - u0) @ e1 / np.linalg.norm(e1)))
        lab = np.where((ra > 0.45) & ((m[:, 0] > 0) == (s == "l")), k0 + np.digitize(an, (-60, 60)), lab)
    out.append(a.Piece("bodice", y, T, h, a.tidy(lab, T), p_bodice, 1.0, [(2, 3), (3, 4), (5, 6), (6, 7)], W=sew.nearest(x, y, W)[0]))
    solid = c.bvh(x, G)

    # ---- skirt: gone where the apron covers it
    x, F = cinch(skirt["x"], skirt, 0.004), skirt["F"]
    x, k = fit.tuck(x, F, apron, 0.0035, 0.06)
    d = edge_of(apron).query(x)[0]
    G = F[~sew.hidden(F, (k > 0) & (d > 0.028))]
    x, G, rest, q, th = c.compact(x, G, skirt["rest"], skirt["q"], skirt["theta"])
    around = np.stack([np.sin(th), -np.cos(th)], 1).astype(np.float32)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G), q=q.astype(np.float32), round=around)
    y, T = a.lighter(x, G, 3550)
    m = y[T].mean(1)
    mt, = sew.nearest(x, m, around)
    lab = np.clip((np.mod(np.arctan2(mt[:, 0], -mt[:, 1]) + np.pi, 2 * np.pi) / (np.pi / 2)).astype(int), 0, 3)
    keep = step(waist - 0.10, waist - 0.01, y[:, 2])[:, None]
    out.append(a.Piece("skirt", y, T, h, a.tidy(lab, T), p_skirt, 0.90, W=soft(y) * keep + hangs(y, B) * (1 - keep)))

    # ---- apron with its band and bow
    x, F = cinch(apron["x"], skirt, 0.0095), apron["F"]
    h = a.hi(x, F, rest=apron["rest"], ridge=sew.ridges(x, F), q=apron["q"].astype(np.float32), u=apron["u"].astype(np.float32), th=apron["theta"].astype(np.float32))
    y, T = a.lighter(x, F, 1700)
    keep = step(waist - 0.10, waist - 0.01, y[:, 2])[:, None]
    out.append(a.Piece("apron", y, T, h, np.zeros(len(T), int), p_apron, 1.10, W=soft(y) * keep + hangs(y, B) * (1 - keep)))
    r = np.r_[skirt["r"], skirt["r"][:1]] + 0.0105
    ths = np.linspace(0, 2 * np.pi, len(r))
    v, f, _ = shapes.belt(lambda t: (skirt["C"], np.interp(t, ths, r)), waist - 0.002, w=0.034, t=0.003, n=56)
    ang = np.arctan2(v[f].mean(1)[:, 0], v[f].mean(1)[:, 1] - skirt["C"][1])
    lab = np.tile(np.clip(((ang + np.pi) / (2 * np.pi / 3)).astype(int), 0, 2), 2)
    out.append(a.Piece("band", v, f, a.hi(v, f, rest=v), lab, p_band, 1.0, [(0, 1), (1, 2)], W=soft(v)))
    back = c.bvh(skirt["x"], skirt["F"])
    v, f, knot = bow(np.array([skirt["C"][0], skirt["C"][1] + np.interp(np.pi, ths, r) + 0.002, waist - 0.002]), np.array([0, 1.0, 0]), lambda P: np.array([back.ray_cast(Vector((p[0], 0.6, p[2])), Vector((0, -1, 0)))[0].y for p in P]))
    T = a.tris(f)
    part = np.full(len(v), 4)  # two loops, two tails, the knot
    part[:len(v) - knot] = np.concatenate([np.full(2 * n_, i) for i, n_ in enumerate((15, 14, 15, 14))])
    k = soft(v) * step(waist - 0.10, waist - 0.01, v[:, 2])[:, None]
    out.append(a.Piece("bow", v, T, a.hi(v, f), part[T[:, 0]], p_band, 0.9, W=k + hangs(v, B) * (1 - k.sum(1, keepdims=True))))

    # ---- shawl, with a rolled edge that shows how thick the wool is
    x, F = shawl["x"], shawl["F"]
    h = a.hi(x, F, rest=shawl["rest"], ridge=sew.ridges(x, F, 10), q=shawl["q"].astype(np.float32), s=shawl["s"].astype(np.float32), L=shawl["L"].astype(np.float32))
    y, T = a.lighter(x, F, 3400)
    m = y[T].mean(1)
    ms, = sew.nearest(x, m, shawl["s"])
    lab = a.tidy(np.clip(((ms + 1) * 2).astype(int), 0, 3), T)
    ws = sew.nearest(x, y, shawl["W"])[0]
    out.append(a.Piece("shawl", y, T, h, lab, p_shawl, 1.30, [(0, 1), (1, 2), (2, 3)], W=ws))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0055)
    out.append(a.Piece("shawl edge", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_wooledge, 0.8, W=sew.nearest(y, v, ws)[0]))
    # the brass star holds it where the two ends cross
    over = c.bvh(x, F)
    e = x[(shawl["q"] == 0) & (np.abs(shawl["s"]) == 1)].mean(0)
    hit = [over.ray_cast(Vector((e[0] + r_ * np.sin(t_), -1, e[2] - 0.022 + r_ * np.cos(t_))), Vector((0, 1, 0)))[0] for r_ in (0.010, 0.020) for t_ in np.linspace(0, 2 * np.pi, 12, endpoint=False)]
    P = np.array([q for q in hit if q and q.y < e[1] + 0.03])
    mid = P.mean(0)
    nr = np.linalg.svd(P - mid)[2][2]
    nr = nr * -np.sign(nr[1])
    p = mid + nr * ((P - mid) @ nr).max()  # on the highest folds, so it never sinks in
    bd = sew.badge(0.025)
    o = sew.solid("star", bd[0] @ sew.frame(nr).T + p + nr * 0.001, bd[1], p_star, 1.6, None)
    o.W = np.repeat(sew.nearest(y, np.array(p)[None], ws)[0], len(o.x), 0)
    out.append(o)

    # ---- two buttons between the shawl and the apron
    for i, z in enumerate((waist + 0.040, waist + 0.085)):
        p, nr, *_ = solid.ray_cast(Vector((0.0, -1, z)), Vector((0, 1, 0)))
        if p is None or p.y > skirt["C"][1]:
            continue
        v, f = sew.button()
        o = sew.solid(f"button{i}", v * (0.75, 0.75, 0.9) @ sew.frame(nr).T + np.array(p), f, p_button, 1.0, None)
        o.W = np.repeat(sew.nearest(bx, np.array(p)[None], bW)[0], len(o.x), 0)
        out.append(o)

    # ---- stockings and rubber boots
    x, F = stockings["x"], stockings["F"]
    y, T = a.lighter(x, F, 560)
    m = y[T].mean(1)
    out.append(a.Piece("stockings", y, T, a.hi(x, F, rest=stockings["rest"]), a.tidy((m[:, 0] < 0) * 2 + (m[:, 1] > np.interp(m[:, 2], [0.1, 0.46], [B["foot_l"][1][1], B["calf_l"][1][1]])), T), p_stocking, 0.8,
                       W=sew.nearest(x, y, stockings["W"])[0]))
    for s in (1, -1):
        for kind, count in ((0, 840), (1, 400), (2, 100)):
            me = (boots["kind"] == kind) & (boots["side"] == s)
            x, F = c.compact(boots["x"], boots["F"][me[boots["F"]].all(1)])[:2]
            y, T = a.lighter(x, F, count)
            m = y[T].mean(1)
            if kind == 0:
                h = a.hi(x, F)
                foot, shin = B["foot_l"][1], B["calf_l"][1]
                mid = np.interp(m[:, 2], [foot[2], shin[2]], [foot[0], shin[0]])
                lab = a.tidy((np.abs(m[:, 0]) > np.where(m[:, 2] < 0.10, foot[0] + 0.004, mid)).astype(int), T, 3, 20)
            else:
                T, lab = sew.flat_sides(y, T, open_top=True)
                h = a.hi(y, T)
            w = sew.blend(y, sew.nearest(bx, np.column_stack([y[:, :2], np.maximum(y[:, 2], 0.004)]), bW)[0], 0.03)
            out.append(a.Piece(f"boot{kind}{s}", y, T, h, lab, (p_boot, p_sole, p_sole)[kind], (1.0, 0.6, 0.6)[kind], W=w))
            if kind == 0:
                v, f = sew.rim(y, T, c.normals(y, T), 0.0060)
                out.append(a.Piece(f"boot rim{s}", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_boot, 0.7, W=sew.nearest(y, v, w)[0]))

    v, f, lab, glue = glasses(H)
    out.append(a.Piece("glasses", v, f, a.hi(v, f), lab, p_wire, 0.8, glue, bone="head"))

    for i, (p, d) in enumerate(lobes(H)):  # pearl earrings
        t = np.linspace(0.05, np.pi - 0.05, 7)
        v, f = sew.lathe(np.stack([0.0042 * np.sin(t), -0.0042 * np.cos(t)], 1), 10)
        out.append(sew.solid(f"pearl{i}", v + p + d * 0.0026 + (0, 0, 0.0035), f, p_pearl, 0.8, "head"))

    # ---- gloves on their own sheet, with a rolled cuff
    hand = [sew.glove(gloves, B, p_glove, 2350)]
    for s in "lr":
        el, wr = B["lowerarm_" + s][1], B["hand_" + s][1]
        i = sew.loop(gloves["x"], gloves["F"], el + (wr - el) * 0.5)
        P = gloves["x"][i]
        for _ in range(8):
            P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
        P = P[np.linspace(0, len(P), 26, endpoint=False).astype(int)]
        v, f = shapes.tube(P, 0.0026, 5, closed=True)
        hand.append(a.Piece("cuff " + s, v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), p_cuff, 0.7, W=sew.nearest(gloves["x"], v, gloves["W"])[0]))
    return H, B, out, hand


# ---------------------------------------------------------------- how each piece is painted

def dots(C, U, V, P=0.0215, r=0.0023, col=CREAM):
    """A printed pattern of small dots in staggered rows."""
    row = np.floor(V / P)
    u = np.mod(U / P + 0.5 * np.mod(row, 2), 1) - 0.5
    d = np.hypot(u, np.mod(V / P, 1) - 0.5) * P
    return st.mix(C, col, 0.88 * step(r + 0.0005, r - 0.0004, d))


def dress(t, U, V):
    C, h, r = st.cotton(t, PLUM)
    C = dots(C, U, V)
    rd = t.get("ridge")
    C = st.mix(C, "#8d7596", np.clip(rd * 90, 0, 0.30))  # washed a hundred times: the folds have faded
    C = st.mix(C, "#7b6485", 0.16 * step(0.1, 1.3, st.n_(t.Q, 8, 3, 3)))
    return C, h, r


def p_bodice(t):
    B, w, nk = CUT["B"], CUT["waist"], CUT["neck"]
    x, y, z = t.Q.T
    arm = t.get("arm")
    U = np.where(np.abs(x) < 0.135, x, np.sign(x) * (0.135 + 0.10 + y))  # across the front and back, and on along the sides
    V = z.copy()
    for s in "lr":  # round the sleeve and along it
        u0, u1 = B["upperarm_" + s][1], B["upperarm_" + s][2]
        ax = (u1 - u0) / np.linalg.norm(u1 - u0)
        me = (arm > 0.45) & ((x > 0) == (s == "l"))
        q = t.Q - u0
        e1 = np.cross(ax, (0, 1, 0))
        e1 /= np.linalg.norm(e1)
        U = np.where(me, np.arctan2(q @ np.cross(ax, e1), q @ e1) * 0.062, U)
        V = np.where(me, q @ ax, V)
    C, h, r = dress(t, U, V)
    # the buttoned front, the sleeve seam and the hems
    fr = (t.N[:, 1] < 0) & (arm < 0.4)
    lap = np.where(fr, np.abs(x - 0.016), 9)
    k, g_ = st.stitch(np.where(fr, np.abs(np.abs(x) - 0.0125), 9), z, 0, 0.0030, 0.0007)
    k2, g2 = st.stitch(np.where(arm > 0.5, t.hem, 9), np.abs(U), 0.016, 0.0030, 0.0007)
    k, g_ = np.maximum(k, k2), np.maximum(g_, g2)
    cut = np.maximum(step(0.0014, 0.0003, lap), step(0.0014, 0.0003, np.where(arm > 0.3, t.seam, 9)) * 0.7)
    C = st.shade(C, 1 - 0.35 * cut - 0.12 * g_)
    C = st.mix(C, "#8d7596", 0.55 * k)
    return dict(color=C, rough=r, height=h - 0.0006 * cut + 0.0007 * (fr & (np.abs(x) < 0.016)) - 0.0002 * g_ + 0.0001 * k)


def p_skirt(t):
    s, q = t.get("round"), t.get("q")
    th = np.mod(np.arctan2(s[:, 0], -s[:, 1]), 2 * np.pi)
    n = 8  # cut from eight panels
    g_ = (np.mod(th / (2 * np.pi / n), 1) - 0.5) * 2 * np.pi / n
    rad = np.hypot(t.Q[:, 0], t.Q[:, 1] - CUT["C"][1])
    U, V = g_ * rad, t.Q[:, 2]
    C, h, r = dress(t, U + 0.0107, V)
    seam = (np.pi / n - np.abs(g_)) * rad
    k, e = st.stitch(np.where(q > 0.9, t.hem, 9), th * rad, 0.024, 0.0030, 0.0007)
    cut = step(0.0013, 0.0002, seam)
    C = st.shade(C, 1 - 0.30 * cut - 0.12 * e)
    C = st.mix(C, "#8d7596", 0.55 * k)
    # flour and dust near the hem
    C = st.mix(C, "#a08c78", 0.30 * step(0.80, 1.0, q) * (0.5 + 0.5 * st.n_(t.Q, 24, 5, 3)))
    return dict(color=C, rough=r, height=h - 0.0004 * cut - 0.0002 * e + 0.0001 * k)


def linen(t, U, V, col=LINEN):
    a_, b_ = st.n_(np.stack([U * 1500, V * 90, 0 * U], 1), 1, 1, 2), st.n_(np.stack([U * 90, V * 1500, 0 * U], 1), 1, 2, 2)
    C = st.shade(st.base(t, col), 1 + 0.05 * a_ + 0.05 * b_ + 0.03 * st.n_(t.Q, 12, 3, 3))
    return C, 0.00006 * (a_ + b_), np.full(len(U), 0.92, np.float32)


def p_apron(t):
    th, q = t.get("th"), t.get("q")
    rad = np.hypot(t.Q[:, 0], t.Q[:, 1] - CUT["C"][1])
    U, V = th * rad, CUT["waist"] - t.Q[:, 2]  # across, and down from the band
    C, h, r = linen(t, U, V)
    long = CUT["waist"] - 0.475
    woven = 0.85 + 0.15 * np.sin(U * 2 * np.pi / 0.0012)
    for at, w in ((0.052, 0.0085), (0.070, 0.0026), (0.080, 0.0026)):  # woven stripes above the hem
        C = st.mix(C, BRICK, 0.88 * woven * step(w + 0.0006, w - 0.0002, np.abs(long - V - at)))
    # a deep pocket across the front, its own stripe along the top edge
    w, y0, y1 = 0.105, 0.115, 0.250
    dx, dy = np.abs(U) - w, np.abs(V - (y0 + y1) / 2) - (y1 - y0) / 2
    edge = np.abs(np.where((dx > 0) | (dy > 0), np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)), np.maximum(dx, dy)))
    inside = (dx < 0) & (dy < 0)
    C = st.mix(C, BRICK, 0.88 * woven * inside * step(0.0046, 0.0040, np.abs(V - y0 - 0.016)))
    mouth = inside & (V < y0 + 0.004)
    k, g_ = st.stitch(np.where(inside & (V > y0 + 0.006), edge, 9), U + V, 0.0032, 0.0032, 0.0007)
    k2, g2 = st.stitch(np.where(inside, np.abs(V - y0 - 0.027), 9), U, 0, 0.0032, 0.0007)
    k3, g3 = st.stitch(np.where(inside & (V > y0), np.abs(U - 0.012), 9), V, 0, 0.0032, 0.0007)
    k4, g4 = st.stitch(np.where(q > 0.04, t.hem, 9), U + V, 0.010, 0.0032, 0.0007)
    k, g_ = np.maximum.reduce([k, k2, k3, k4]), np.maximum.reduce([g_, g2, g3, g4])
    C = st.shade(C, 1 - 0.30 * step(0.0013, 0.0003, edge) - 0.25 * mouth - 0.10 * g_)
    C = st.mix(C, "#a99b7e", 0.6 * k)
    h = h + 0.0009 * inside - 0.0008 * mouth - 0.0002 * g_ + 0.0001 * k
    # used every day: a wiped-hands smudge, a splash of tomato, a little flour
    big = st.n_(t.Q, 13, 6, 4, 0.6)
    C = st.mix(C, "#a18a63", 0.15 * step(0.3, 1.5, big + 0.7 * np.exp(-((np.abs(U) - 0.13) / 0.05) ** 2 - ((V - 0.13) / 0.08) ** 2)))
    f1, _, _ = st.c_(t.Q, 34, 9)
    C = st.mix(C, "#9c4a2c", 0.42 * step(0.17, 0.11, f1) * step(0.55, 1.1, st.n_(t.Q, 9, 14, 2)))
    C = st.mix(C, "#e6dcc6", np.clip(t.get("ridge") * 90, 0, 0.35))
    return dict(color=C, rough=r, height=h)


def p_band(t):
    P = t.P - (*CUT["C"], CUT["waist"])
    U, V = np.arctan2(P[:, 0], -P[:, 1]) * 0.17 + P[:, 0] * 0.3, P[:, 2]
    C, h, r = linen(t, U, V)
    k, g_ = st.stitch(t.edge, st.run(t.P), 0.0030, 0.0032, 0.0007)
    C = st.mix(st.shade(C, 1 - 0.10 * g_), "#a99b7e", 0.6 * k)
    C = st.mix(C, "#a18a63", 0.18 * step(0.2, 1.3, st.n_(t.P, 22, 4, 3)))
    return dict(color=C, rough=r, height=h - 0.0002 * g_ + 0.0001 * k)


def p_shawl(t):
    q, s, L = t.get("q"), t.get("s"), t.get("L")
    U, V = s * 0.62, (1 - q) * L  # along the edge, and up from the outer hem
    y, row, col = st.knit(U, V)
    fluff = st.n_(t.Q, 1100, 3, 2)
    big = st.n_(t.Q, 14, 5, 3)
    lot = np.mod(np.sin(row * 12.9898 + col * 78.233) * 43758.5453, 1)  # every stitch a little different
    C = st.shade(st.base(t, WOOL), 1 + 0.07 * big + 0.09 * fluff + 0.10 * (lot - 0.5))
    # two cream stripes and a darker border
    stripe = ((row >= 9) & (row < 12)) | ((row >= 14) & (row < 15))
    C = st.mix(C, "#d8c6a4", 0.90 * stripe * (0.92 + 0.08 * fluff))
    C = st.mix(C, "#7a2416", 0.75 * (row < 5))
    C = st.shade(C, 0.80 + 0.20 * step(0.0, 0.55, y))
    C = st.mix(C, "#cf7a58", np.clip(t.get("ridge") * 60, 0, 0.22) * (~stripe))
    return dict(color=C, rough=np.full(len(C), 0.95, np.float32), height=0.0011 * y + 0.00010 * fluff)


def p_wooledge(t):
    w = st.n_(t.P, 700, 3, 2)
    C = st.shade(st.base(t, "#842a19"), 1 + 0.12 * w)
    return dict(color=C, rough=np.full(len(C), 0.95, np.float32), height=0.0003 * w)


def p_stocking(t):
    x, y, z = t.Q.T
    th = np.arctan2(np.abs(x) - 0.11, -y) * 0.055
    rib = np.abs(np.sin(th * 2 * np.pi / 0.0062 / 2)) ** 0.7
    w = st.n_(t.Q, 900, 6, 2)
    C = st.shade(st.base(t, "#8b8274"), (0.80 + 0.20 * rib) * (1 + 0.08 * w + 0.05 * st.n_(t.Q, 14, 5, 3)))
    return dict(color=C, rough=np.full(len(C), 0.95, np.float32), height=0.0010 * rib + 0.0001 * w)


def p_boot(t):
    x, y, z = t.P.T
    C, h, r = st.rubber(t, "#47532f", "#7f8763", 20)
    foot = CUT["B"]["foot_l"][1]
    # moulded parts: a band round the top, a line up front and back, the toe cap, ribs above the heel
    band = step(0.274, 0.276, z)
    line = step(0.0022, 0.0014, np.abs(np.abs(x) - foot[0] - 0.004 + 0.05 * np.clip(z - 0.1, 0, 1))) * (np.abs(t.N[:, 0]) < 0.75)
    toe = step(-0.150, -0.153, y + 0.35 * np.abs(np.abs(x) - foot[0]) ** 1.2) * (z > 0.012)
    foxing = step(0.024, 0.0225, z)
    ribs = step(0.0, 0.35, np.sin(z * 2 * np.pi / 0.0065)) * step(0.030, 0.034, z) * step(0.066, 0.062, z) * step(0.050, 0.058, y - foot[1] + 0.02)
    h = h + 0.0011 * band + 0.0009 * line + 0.0010 * toe + 0.0013 * foxing + 0.0009 * ribs
    # creases across the ankle where it bends
    w = np.abs(st.n_(t.P * (0.4, 0.8, 1.9), 42, 26, 2))
    cr = np.exp(-(w / 0.11) ** 2) * np.exp(-((z - 0.115) / 0.035) ** 2)
    C = st.shade(C, 1 - 0.20 * cr)
    h = h - 0.0014 * cr
    mud = np.clip(step(0.075, 0.0, z) * (0.55 + 0.65 * st.n_(t.P, 30, 28, 4, 0.6)), 0, 0.85)
    C = st.mix(C, "#7a6447", mud)
    return dict(color=C, rough=np.clip(r + 0.40 * mud, 0, 0.95), height=h + 0.0003 * mud)


def p_sole(t):
    C, h, r = st.rubber(t, "#3a3527", "#7b7256", 30, 0.60)
    side = np.abs(t.N[:, 2]) < 0.6
    a_ = t.P[:, 1] + 0.7 * np.abs(t.P[:, 0])
    tread = step(-0.2, 0.2, np.sin(a_ * 2 * np.pi / 0.012))
    C = st.mix(C, "#7a6447", 0.35 + 0.25 * np.clip(st.n_(t.P, 45, 31, 3), 0, 1))
    return dict(color=C, rough=np.clip(r + 0.15, 0, 0.95), height=h + np.where(side, 0.0005, 0.0016) * tread)


def p_glove(t):
    b = (t.N * t.get("back")).sum(1)
    lat, al, q = t.get("lat"), t.get("along"), t.get("t")
    C, h, r = st.rubber(t, "#dba324", "#efcf86", 40, 0.50)
    # a grip of small raised diamonds on the palm and fingers
    palm = step(-0.15, -0.45, b) * step(0.02, 0.10, al)
    u, v = lat * 0.062, al * 0.085
    P = 0.0042
    d = np.maximum(np.abs(np.mod((u + v) / P, 1) - 0.5), np.abs(np.mod((u - v) / P, 1) - 0.5))
    grip = step(0.46, 0.34, d)
    h = h + 0.0005 * grip * palm
    C = st.mix(C, "#a87a24", 0.30 * palm * (1 - grip))
    # loose rubber folds at the wrist and behind the knuckles
    soft = np.exp(-((al + 0.05) / 0.16) ** 2) + 0.6 * step(1.0, 1.15, al) * step(0.1, 0.5, b)
    w = np.abs(st.n_(np.stack([lat * 0.7, al * 5.5, 0.4 * b], 1), 1.3, 43, 2))
    fold = np.exp(-(w / 0.16) ** 2) * np.clip(soft, 0, 1)
    h = h - 0.0016 * fold
    C = st.shade(C, 1 - 0.12 * fold)
    # rings moulded into the cuff
    ring = step(0.2, 0.7, np.sin(q * 2 * np.pi / 0.030)) * step(0.68, 0.64, q)
    h = h + 0.0007 * ring
    C = st.mix(C, "#8d7650", 0.30 * step(0.2, 1.3, st.n_(t.P, 30, 44, 4, 0.6) + 0.8 * palm))
    return dict(color=C, rough=r, height=h)


def p_cuff(t):
    C, h, r = st.rubber(t, "#dba324", "#efcf86", 40, 0.50)
    return dict(color=C, rough=r, height=h)


def p_star(t):
    return st.metal(t, "#b9924f", "#4a3317", 0.28, 2, 0.60)


def p_wire(t):
    return st.metal(t, "#a98a55", "#5a4426", 0.30, 5, 0.35)


def p_pearl(t):
    return dict(color=st.base(t, "#ddd2c2"), rough=np.full(len(t.P), 0.22, np.float32), height=np.zeros(len(t.P), np.float32))


def p_button(t):
    C = st.shade(st.base(t, "#d9ccb2"), 1 + 0.08 * st.n_(t.P, 240, 4, 3))
    return dict(color=C, rough=np.full(len(C), 0.30, np.float32), height=np.zeros(len(C), np.float32))


CUT = {}


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, body, hand = pieces()
    return H, B, a.sheets(body=(body, res), gloves=(hand, res // 2))
