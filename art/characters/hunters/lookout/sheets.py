"""The Lookout's game pieces and how each one is painted."""
import numpy as np
from scipy.spatial import cKDTree

import assemble as a
import bare
import cloth as c
import fingers
import fit
import field
import sew
import shapes
import skel
import stuff as st
import where
from hunters.lookout import body as look
from hunters.lookout import clothes as lc
from hunters.lookout import ink
from skinpaint import step

ORANGE, CREAM, SLATE = "#b23a1b", "#e0c9a0", "#2c3133"
STRAP = 0.020  # width of the strap of the binoculars
SIDE = []


def binoculars():
    """Hanging upright, the eyepieces up; the side towards the chest at y = 0, the middle at x = 0, the lugs of the strap at z = 0. Returns bodies, rubber rings and glass."""
    body, rubber, glass = [], [], []
    for s in (1, -1):
        x = s * 0.036
        put = lambda q, x=x: (q[0] + (x, 0.030, 0), q[1])
        body.append(put(sew.lathe([(0.0200, -0.134), (0.0268, -0.133), (0.0268, -0.112), (0.0225, -0.106), (0.0195, -0.066), (0.0205, -0.054)], 14)))
        rubber.append(put(sew.lathe([(0.0262, -0.1345), (0.0288, -0.1335), (0.0290, -0.1170), (0.0272, -0.1155)], 14)))
        glass.append(put(sew.lathe([(0.0004, -0.1290), (0.0145, -0.1300), (0.0245, -0.1320)], 14)))
        # the housing of the prisms, wider towards the middle
        P = sew.rounded(0.046, 0.044, 0.013, 3)
        rows = [(0.80, -0.0600), (1.0, -0.0555), (1.02, -0.0300), (1.0, -0.0060), (0.80, -0.0020)]
        v = np.concatenate([np.column_stack([P * k, np.full(len(P), z)]) for k, z in rows]) + (s * 0.034, 0.028, 0)
        body.append((v, shapes.grid(len(P), len(rows))))
        body.append((np.column_stack([P * 0.80, np.full(len(P), -0.0020)]) + (s * 0.034, 0.028, 0), np.stack([np.zeros(10, int), np.arange(1, 11), np.arange(2, 12)], 1)))
        rubber.append((sew.lathe([(0.0150, -0.0030), (0.0155, 0.0080), (0.0178, 0.0100), (0.0182, 0.0210), (0.0160, 0.0225), (0.0120, 0.0190)], 12)[0] + (s * 0.032, 0.026, 0), shapes.grid(12, 6)))
        glass.append((sew.lathe([(0.0125, 0.0190), (0.0070, 0.0175), (0.0004, 0.0170)], 12)[0] + (s * 0.032, 0.026, 0), shapes.grid(12, 3)))
        t = np.linspace(-np.pi / 2, np.pi / 2, 5)
        body.append(shapes.tube(np.stack([s * (0.056 + 0.006 * np.cos(t)), np.full(5, 0.026), -0.012 + 0.007 * np.sin(t)], 1)[::s], 0.0016, 4))
    body.append((sew.lathe([(0.0004, -0.0900), (0.0062, -0.0895), (0.0062, -0.0100), (0.0095, -0.0090), (0.0095, 0.0040), (0.0062, 0.0050), (0.0004, 0.0050)], 10)[0] + (0, 0.030, 0), shapes.grid(10, 7)))
    for z in (-0.078, -0.022):  # the two arms of the hinge
        P = sew.rounded(0.046, 0.014, 0.004, 2)
        body.append((np.concatenate([np.column_stack([P, np.full(len(P), z + q)]) for q in (-0.006, 0.006)]) + (0, 0.032, 0), shapes.grid(len(P), 2)))
    return tuple(sew.merge(*q)[:2] for q in (body, rubber, glass))


def flare_pistol():
    """Only what looks out of the holster: a wooden grip and a stubby brass frame, the barrel pointing down along -z."""
    P = np.array([(0, 0.000, 0.000), (0, 0.004, 0.020), (0, 0.018, 0.040), (0, 0.040, 0.058), (0, 0.062, 0.068), (0, 0.070, 0.070)])
    prof = [(0.012, 0.017), (0.013, 0.018), (0.0135, 0.018), (0.014, 0.019), (0.015, 0.021), (0.011, 0.016)]
    T = sew.along(P)
    rows = []
    for p, t, (w, d) in zip(P, T, prof):
        n = np.cross((1.0, 0, 0), t)
        o = sew.rounded(2 * w, 2 * d, w * 0.8, 3)
        rows.append(p + o[:, :1] * (1.0, 0, 0) + o[:, 1:] * n)
    v = np.concatenate([*rows, P[-1:] + T[-1:] * 0.002])
    k = len(rows[0])
    i = np.arange(k)
    e = (len(P) - 1) * k
    f = np.concatenate([a.tris(shapes.grid(k, len(P))), np.stack([e + i, e + (i + 1) % k, np.full(k, len(v) - 1)], 1)])
    fr = sew.rounded(0.026, 0.040, 0.010, 3)
    frame = np.concatenate([np.column_stack([fr * q, np.full(len(fr), z)]) for q, z in ((1.0, -0.060), (1.0, 0.004), (0.8, 0.010))]) - (0, 0.004, 0)
    return (v, sew.outward(v, f)), (frame, sew.outward(frame, shapes.grid(len(fr), 3)))


def pieces():
    H = look.person()
    B = skel.relaxed(H)
    trousers, boots, gloves, band, tank, vest = (where.load("lookout", k) for k in ("trousers", "boots", "gloves", "headband", "tank", "vest"))
    o = field.Outfit(H, B)
    skin = bare.Skin(H, B)
    H.bare = skin
    w, neck, pelvis, sh = lc.waist(B), B["neck_01"][1], B["pelvis"][1], B["upperarm_l"][1]
    names = o.names
    n = {k: i for i, k in enumerate(names)}
    arm = [i for i, k in enumerate(names) if k.split("_")[0] in ("upperarm", "lowerarm", *field.HAND)]
    hand = [i for i, k in enumerate(names) if k.split("_")[0] in field.HAND]

    def shows(p, q):
        if q[hand].sum() > 0.6:
            return False
        if q[arm].sum() > 0.5:
            return fit.frac(p, B, "lowerarm_l" if p[0] > 0 else "lowerarm_r") < 0.97
        return p[2] > neck[2] - 0.165 and (p[1] < neck[1] or p[2] > neck[2] - 0.10) or abs(p[0]) > 0.105 and p[2] > sh[2] - 0.215
    bodyskin = skin.piece(shows, bare.painter(skin, look.SKIN["base"], look.SKIN["like"], **{k: look.SKIN[k] for k in ("red", "sun", "freckles")}, **look.BODY_SKIN,
                                              marks=[dict(at=("u", 0.60, 70), side=-1, size=0.062, picture=ink.band(), band=True), dict(at=("l", 0.34, 78), side=1, size=0.088, picture=ink.compass())],
                                              scars=[(1, [("u", 0.40, 60), ("u", 0.47, 78), ("u", 0.52, 100)])]))

    # ---- headband, tied behind the left ear
    x, F = band["x"], band["F"]
    th = np.stack([np.cos(band["theta"]), np.sin(band["theta"])], 1).astype(np.float32)
    y, T = a.lighter(x, F, 760)
    m = y[T].mean(1)
    o.out.append(a.Piece("headband", y, T, a.hi(x, F, th=th, t=band["t"].astype(np.float32)), a.tidy((m[:, 0] < 0).astype(int), T, 3, 10), p_band, 2.0, bone="head"))
    k = band["knot"]
    out = k - (H.joint("l-eye") + H.joint("r-eye")) / 2 - (0, 0.090, 0)
    out[2] = 0
    out /= np.linalg.norm(out)
    side = np.cross(out, field.UP)
    t = np.linspace(0, 1, 7)
    v, f = sew.lathe([(0.0004, -0.013), (0.0085, -0.011), (0.0118, -0.004), (0.0115, 0.005), (0.0080, 0.011), (0.0004, 0.013)], 9)
    o.solid("knot", v @ np.stack([side, out, field.UP], 1).T + k + out * 0.004, f, p_knot, 1.0, bone="head")
    for i, (q, long_, wide) in enumerate(((1, 0.105, 0.028), (-0.7, 0.082, 0.026))):  # the two loose ends
        P = k + out * 0.010 + side * (q * (0.006 + 0.026 * np.sin(1.4 * t)))[:, None] + out * (0.018 * np.sin(2.2 * t))[:, None] - field.UP * (long_ * t ** 1.2)[:, None]
        N = out + side * 0.5 * q * np.sin(2.6 * t)[:, None]
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        W_ = wide * np.interp(t, [0, 0.25, 0.8, 1], [0.35, 0.9, 1.0, 0.75])
        T_ = sew.along(P)
        S = np.cross(N, T_)
        S /= np.linalg.norm(S, axis=1, keepdims=True)
        v = np.concatenate([P + S * (W_ * e / 2)[:, None] + N * (0.003 * (1 - e * e)) for e in (-1, 0, 1)])
        o.add(f"tail{i}", v, shapes.grid(7, 3, closed=False), p_knot, 1.0, bone="head")

    # ---- padded vest: stiff, so it moves as few bones as possible
    vx, vF = vest["x"], vest["F"]
    vW = sew.stiff(vest["W"], names)
    y, T = a.lighter(vx, vF, 1950)
    m = y[T].mean(1)
    SIDE[:] = [pelvis[2], neck[2] - 0.12, neck[2]], [pelvis[1] + 0.01, neck[1] + 0.02, neck[1] + 0.012]
    wv = sew.nearest(vx, y, vW)[0]
    o.out.append(a.Piece("vest", y, T, a.hi(vx, vF, rest=vest["rest"], ridge=sew.ridges(vx, vF)), a.tidy((m[:, 1] > np.interp(m[:, 2], *SIDE)).astype(int), T), lambda t: p_vest(t, w, neck), 1.1, W=wv))
    e = sew.rim(y, T, c.normals(y, T), 0.0125)
    o.add("vest edge", *e, p_binding, 0.8, W=sew.nearest(y, e[0], wv)[0])

    # ---- tank top, as far as it shows
    x, F = tank["x"], tank["F"]
    over = dict(x=vx, F=vF)
    x, k = fit.tuck(x, F, over, 0.0145, 0.09)
    x = np.where((k > 0)[:, None] & (((x - tank["x"]) ** 2).sum(1) < 0.012 ** 2)[:, None], x, tank["x"])
    edge = cKDTree(vx[c.border(vF, len(vx)) > 0]).query(x)[0]
    G = sew.largest_parts(F[~sew.hidden(F, (k > 0) & (edge > 0.050) | (x[:, 2] < w - 0.012))], len(x))
    x, G, W, rest = c.compact(x, G, fit.together(x, tank["W"], k, dict(x=vx, W=vW), edge, 0.0, 0.05), tank["rest"])
    y, T = a.lighter(x, G, 800)
    m = y[T].mean(1)
    o.out.append(a.Piece("tank", y, T, a.hi(x, G, rest=rest, ridge=sew.ridges(x, G)), a.tidy((m[:, 1] > np.interp(m[:, 2], *SIDE)).astype(int), T, 4, 12), p_tank, 1.0, W=sew.nearest(x, y, W)[0]))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0020)
    v, f = c.compact(v, f[cKDTree(tank["x"][c.border(tank["F"], len(tank["x"])) > 0]).query(v[f].mean(1))[0] < 0.012])  # only where the cloth really ends
    o.add("tank edge", v, f, lambda t: st_cloth(t, "#8a8266"), 0.5, W=sew.nearest(x, v, W)[0])

    # ---- trousers and boots
    knee = B["calf_l"][1][2]
    camo = ["#4a4936", "#6b6447", "#2f3027", "#7c7152"]
    tx, tF, tW = o.trousers(trousers, w - 0.004, lambda t: field.canvas(t, o, w, camo, thread="#8d835f", patches=False, cargo=0.150, seed=231, size=0.085), 2720)
    o.boots(boots, lambda t: field.boot_leather(t, B, "#4a3020", "#94704a", "#b8955f", high=0.215, seed=16), field.boot_sole, lambda t: field.hide(t, "#4a3020", "#94704a"), lambda t: field.lace(t, "#8c774f"), laces=6)

    # ---- belt with a square buckle, pouches and shells
    top = tx[tx[:, 2] > w - 0.10]
    at = o.belt(np.concatenate([top, tank["x"][np.abs(tank["x"][:, 2] - w) < 0.05]]), w, p_webbing, wide=0.050, thick=0.0045, name="belt")
    v, f = field.prongs(0.060, 0.062, 1)
    o.on("buckle", v, f, lambda t: field.steel(t, "#6f706c", 0.42, 0.7), at(0.0, 0.0004), (0, -1, 0))
    o.shells(at, 0.40, lambda t, z: field.shell(t, z, "#a3301c"), field.brass, p_webbing_plain, n=4)
    cloth_ = lambda t: field.pouch_paint(t, "#5a5540", "#a39a77", "#a39a77", cloth=True, stud="#5d5b57", seed=171)
    o.pouch(at, -0.62, 0.074, 0.108, 0.034, cloth_, drop=0.034, name="pouch a", flap=0.42)
    o.pouch(at, 1.25, 0.110, 0.120, 0.046, cloth_, drop=0.040, name="pouch b")
    o.pouch(at, 2.75, 0.135, 0.100, 0.044, cloth_, drop=0.026, name="pouch c")

    # ---- a holster on the right thigh for the flare pistol
    hip = B["thigh_r"][1]
    of = {k: i for i, k in enumerate(skel.weights()[1])}
    right = (tW[:, of["thigh_r"]] > tW[:, of["thigh_l"]]) & (tW[:, of["thigh_r"]] > 0.5)
    leg, own = tx[right], lambda v: sew.blend(v, sew.nearest(tx[right], v, tW[right])[0], 0.03)
    for i, z in enumerate((hip[2] - 0.165, hip[2] - 0.255)):
        q = leg[np.abs(leg[:, 2] - z) < 0.05]
        at2 = o.belt(q, z, p_webbing_plain, wide=0.026, thick=0.0030, n=20, name=f"thigh strap {i}", leg=True, gap=0.0005, W=own)
        if i == 0:
            p = o.pouch(at2, -1.62, 0.088, 0.190, 0.036, lambda t: field.pouch_paint(t, "#33231a", "#8a6342", "#a88a5a", stud=None, seed=151), drop=0.034, name="holster", flap=0)
    p, d, e_ = p
    (gv, gf), (fv, ff) = flare_pistol()
    M = np.stack([d, np.cross(field.UP, d), field.UP], 1)
    spot = p + d * 0.019 + field.UP * 0.098
    o.solid("grip", gv @ M.T + spot, sew.outward(gv @ M.T, gf), lambda t: field.wood(t, "#5b3a22"), 1.0, at=p)
    o.solid("frame", fv @ M.T + spot, sew.outward(fv @ M.T, ff), field.brass, 0.9, at=p)
    P = np.array([at(-1.62, 0.002, -0.02), at(-1.62, 0.006, -0.06), p + field.UP * 0.085 - d * 0.001])  # it hangs from the belt
    v, f = sew.strap(st.smooth(P, 3), np.repeat(d[None], 7, 0), 0.030, 0.0030)
    o.add("hanger", v, f, p_webbing_plain, 0.8, W=o.soft(v, 0.05))

    # ---- binoculars on the chest
    lie = [c.bvh(vx, vF), c.bvh(tank["x"], tank["F"])]
    z0 = neck[2] - 0.205
    y0 = min(r[0][1] for t_ in lie for x_ in (-0.045, 0, 0.045) for z_ in (0, -0.06, -0.12) for r in [t_.ray_cast((x_, -1, z0 + z_), (0, 1, 0))] if r[0] is not None)
    spot = np.array([0.006, y0 - 0.004, z0])
    lean = np.radians(5)
    R = np.array([[np.cos(lean), 0, np.sin(lean)], [0, -1, 0], [-np.sin(lean), 0, np.cos(lean)]])  # y of the model points away from the chest
    spine = np.eye(len(names))[n["spine_03"]]
    for name, (v, f), paint in zip(("binoculars", "rubber", "glass"), binoculars(), (p_shellcoat, p_rubber, p_glass)):
        v = v @ R.T + spot
        T = sew.outward(v, f) if name != "glass" else a.tris(f)[:, ::-1]
        o.out.append(a.Piece(name, v, T, a.hi(v, T), np.zeros(len(T), int), paint, 1.0, W=np.repeat(spine[None], len(v), 0)))
    solid = np.concatenate([skin.x, vx, tank["x"]])
    far = c.bvh(solid, np.concatenate([a.tris(skin.F[(skin.W[:, arm].sum(1) < 0.35)[skin.F].all(1)]), a.tris(vF) + len(skin.x), a.tris(tank["F"]) + len(skin.x) + len(vx)]))
    ends = [np.array([s * 0.062, 0.028, -0.010]) @ R.T + spot for s in (1, -1)]
    o.hang(far, ends, (0, neck[1] + 0.062, neck[2] + 0.022), STRAP, 0.0026, lambda t: field.sling_leather(t, STRAP, "#2a211c", "#7a5d43", "#8f7a55", seed=212))

    # ---- a brass star on the left of the vest
    tree = c.bvh(vx, vF)
    h, nr, *_ = tree.ray_cast((0.118, -1, neck[2] - 0.135), (0, 1, 0))
    v, f = sew.badge(0.0225)
    s_ = o.on("star", v, f, field.star, np.array(h), np.array(nr), lift=0.0006)
    s_.W = np.repeat(sew.nearest(vx, np.array(h)[None], vW)[0], len(s_.x), 0)

    hand_ = fingers.pieces(gloves, H, B, lambda t: fingers.leather(t, "#4b3a28", "#94784f", "#b39c6e", studs="#6d6c68"), lambda t: fingers.skin(t, "#ad7b5a", age=0.8, dirt=0.35), fingers.edge)
    return H, B, bodyskin, o.out, hand_


# ---------------------------------------------------------------- how each piece is painted

def st_cloth(t, col):
    C = st.shade(st.base(t, col), 1 + 0.08 * st.n_(t.P, 900, 21, 2))
    return dict(color=C, rough=np.full(len(C), 0.92, np.float32), height=np.zeros(len(C), np.float32))


def p_band(t):
    """Printed cotton: a row of suns between two lines of waves. The print is our own."""
    q, up = t.get("th"), t.get("t")
    s = np.arctan2(q[:, 1], q[:, 0]) / (2 * np.pi)  # once round
    fold = st.n_(t.Q * (1, 1, 1.6), 60, 31, 3)
    weave = np.sin(t.P[:, 2] * 2 * np.pi / 0.0011) * np.sin(s * 2 * np.pi * 520)
    C = st.shade(st.base(t, ORANGE), 1 + 0.08 * fold + 0.03 * weave)
    n = 22
    u = np.mod(s * n, 1) - 0.5
    x, z = u * 0.60 / n, (up - 0.5) * 0.044
    r, an = np.hypot(x, z), np.arctan2(z, x)
    sun = step(0.0006, 0.0, np.abs(r - 0.0050) - 0.0007) + step(0.0032, 0.0026, r) + step(0.0004, 0.0, np.abs(r - 0.0083) - 0.0014) * step(0.35, 0.6, np.cos(an * 10))
    wave = step(0.0005, 0.0, np.abs(np.abs(z) - 0.0150 - 0.0016 * np.sin(s * n * 6 * np.pi)) - 0.0006)
    dots = step(0.0018, 0.0012, np.hypot((np.mod(s * n + 0.5, 1) - 0.5) * 0.60 / n, np.abs(z) - 0.0065))
    ink_ = np.clip(sun + wave + dots, 0, 1) * step(-0.9, 0.2, st.n_(t.P, 700, 33, 2) + 0.4)
    C = st.mix(C, CREAM, 0.80 * ink_)
    C = st.mix(C, "#5d2413", 0.35 * step(0.1, 1.2, st.n_(t.P, 26, 34, 3)))
    crease = np.exp(-(np.abs(np.sin(up * 9 + 1.3 * fold)) / 0.22) ** 2)
    C = st.shade(C, 1 - 0.22 * crease)
    return dict(color=C, rough=np.full(len(C), 0.90, np.float32), height=-0.0007 * crease + 0.0004 * fold + 0.00004 * weave)


def p_knot(t):
    fold = st.n_(t.P * (1, 1, 0.5), 190, 35, 3)
    C = st.shade(st.base(t, ORANGE), 1 + 0.16 * fold)
    f1, _, _ = st.c_(t.P, 70, 36)
    C = st.mix(C, CREAM, 0.70 * step(0.22, 0.17, f1))
    C = st.shade(C, 1 - 0.25 * step(0.003, 0.0, t.hem))
    return dict(color=C, rough=np.full(len(C), 0.90, np.float32), height=0.0007 * fold)


def p_tank(t):
    """Ribbed cotton jersey, washed thin."""
    u = np.arctan2(t.Q[:, 0], -t.Q[:, 1] + 0.02) * 0.15
    rib = np.abs(np.sin(u * np.pi / 0.0030)) ** 0.7
    big, fluff = st.n_(t.Q, 11, 41, 3), st.n_(t.P, 1000, 42, 2)
    C = st.shade(st.base(t, "#968d6e"), 1 + 0.06 * big + 0.05 * fluff)
    C = st.shade(C, 1 - 0.16 * (1 - rib))
    rd = t.get("ridge")
    C = st.mix(C, "#c0b898", np.clip(rd * 110, 0, 0.35))
    C = st.mix(C, "#5f583f", np.clip(-rd * 110, 0, 0.35))
    wet = np.exp(-((t.Q[:, 2] - t.Q[:, 2].max() + 0.16) / 0.07) ** 2 - (t.Q[:, 0] / 0.05) ** 2) * step(-0.6, 0.6, st.n_(t.Q, 40, 43, 3))
    C = st.shade(C, 1 - 0.25 * wet)
    k, g_ = st.stitch(t.hem, st.run(t.P), 0.0085, 0.0034, 0.0007)
    C = st.mix(st.shade(C, 1 - 0.18 * g_ - 0.25 * step(0.0014, 0.0003, np.abs(t.hem - 0.0110))), "#c0b898", 0.5 * k)
    C = st.mix(C, "#4a4030", 0.35 * step(0.55, 1.4, st.n_(t.Q, 14, 44, 4, 0.6)))
    return dict(color=C, rough=0.92 - 0.1 * wet, height=0.0004 * rib + 0.0004 * step(0.0112, 0.0104, t.hem) - 0.0002 * g_)


def p_vest(t, w, neck):
    """Heavy canvas over padding: quilted shoulders and back, channels across the chest, two flat pockets, webbing that closes it."""
    x, y, z = t.P.T
    d = np.abs(y - np.interp(z, *SIDE)) / np.sqrt(np.clip(1 - t.N[:, 1] ** 2, 0.02, 1))
    fr = t.N[:, 1] < 0.1
    ax, rd = np.abs(x), t.get("ridge")
    weave = np.sin(z * 2 * np.pi / 0.0018) * np.sin((x + 0.6 * y) * 2 * np.pi / 0.0018)
    big, slub = st.n_(t.P, 9, 51, 3), st.n_(t.P * (1, 1, 0.2), 700, 52, 2)
    C = st.shade(st.base(t, SLATE), 1 + 0.08 * big + 0.07 * slub + 0.03 * weave)
    pale, dark = "#6c7068", "#15181a"
    C = st.mix(C, pale, np.clip(0.05 + rd * 110, 0, 0.35) + 0.30 * step(0.006, 0.0, t.hem))
    h = 0.00006 * weave
    # channels of padding: high on the chest and over the whole back
    yoke = neck[2] - 0.075
    pocket = np.maximum(np.abs(ax - 0.112) - 0.050, np.abs(z - (w + 0.150)) - 0.052)
    flap = np.maximum(np.abs(ax - 0.112) - 0.053, np.abs(z - (w + 0.192)) - 0.017)
    run = np.where(fr, z - yoke, z - neck[2] + 0.02)
    pitch = np.where(fr, 0.026, 0.040)
    v = np.mod(run / pitch, 1)
    quilt = (fr & (z > w + 0.226) & (z < yoke + 0.110) | ~fr & (z > w + 0.120)) & (t.hem > 0.012) & (d > 0.012)
    puffed = np.sqrt(np.clip(1 - (2 * v - 1) ** 2, 0, 1))
    line = np.where(quilt, np.minimum(v, 1 - v) * pitch, 9)
    k, g_ = st.stitch(line, x + y, 0.0, 0.0042, 0.0009)
    C = st.shade(C, 1 - 0.35 * step(0.0060, 0.0, line) * quilt)
    C = st.mix(C, pale, 0.14 * quilt * step(0.80, 1.0, puffed))
    h = h + 0.0036 * quilt * puffed
    for dist, on, high in ((pocket, fr, 0.0014), (flap, fr, 0.0026)):
        inside = on & (dist < 0)
        e = np.where(on, np.abs(dist), 9)
        for q in (0.0030, 0.0080):
            kk, gg = st.stitch(np.where(inside & ((high > 0.002) | (z < w + 0.172)), e, 9), x + z, q, 0.0040, 0.0009)
            k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
        C = np.where(inside[:, None], st.shade(st.base(t, "#353b3b"), 1 + 0.08 * big + 0.07 * slub + 0.03 * weave), C).astype(np.float32)
        C = st.shade(C, 1 - 0.55 * step(0.0014, 0.0002, e) - 0.25 * step(0.007, 0.0, np.where(on & ~inside, e, 9)))
        C = st.mix(C, pale, 0.28 * step(0.003, 0.0, np.where(inside, e, 9)))
        h = np.where(inside, 0.0, h) + high * step(0.0, 0.0025, np.where(inside, e, -1))
    # webbing: two rows across the front below the pockets, and one down each shoulder
    for q in (w + 0.112,):
        e = 0.0125 - np.abs(z - q)
        on = fr & (e > 0) & (t.hem > 0.004)
        web = np.sin((x + y) * 2 * np.pi / 0.0032) * np.sin(z * 2 * np.pi / 0.0042)
        C = np.where(on[:, None], st.shade(st.base(t, "#4a4a3c"), 1 + 0.16 * web + 0.05 * big), C).astype(np.float32)
        C = st.shade(C, 1 - 0.5 * step(0.0016, 0.0002, np.abs(e)) * fr)
        h = np.where(on, 0.0017 + 0.00025 * web, h)
    for q in (0.0055, 0.0105):
        kk, gg = st.stitch(t.hem, st.run(t.P), q, 0.0044, 0.0009)
        k, g_ = np.maximum(k, kk), np.maximum(g_, gg)
    side = step(0.0016, 0.0003, d)
    C = st.shade(C, 1 - 0.28 * g_ - 0.45 * side)
    C = st.mix(C, "#8f8b74", 0.65 * k)
    # studs on the flaps
    m = np.zeros(len(C), np.float32)
    rough = np.full(len(C), 0.90, np.float32)
    C, h, rough, m = field.studs(C, h - 0.0003 * g_ + 0.0002 * k, rough, np.where(fr, np.hypot(ax - 0.112, z - w - 0.181), 9), 0.0062, "#5d5e59")
    dust = step(0.2, 1.4, st.n_(t.P, 12, 55, 4, 0.6) + 0.7 * np.clip(t.N[:, 2], 0, 1))
    C = st.mix(C, "#8b7c62", 0.30 * dust)
    return dict(color=C, rough=rough, metal=m, height=h - 0.0006 * side)


def p_binding(t):
    """The rounded edge of the padding, bound with tape."""
    C = st.shade(st.base(t, "#3f443f"), 1 + 0.10 * st.n_(t.P, 60, 61, 3) + 0.05 * np.sin(st.run(t.P) * 2 * np.pi / 0.0016))
    C = st.mix(C, "#77786c", 0.35 * step(0.003, 0.0, t.edge))
    return dict(color=C, rough=np.full(len(C), 0.9, np.float32), height=np.zeros(len(C), np.float32))


def webbing(t, col, e):
    s = np.arctan2(t.P[:, 0], -t.P[:, 1]) * 0.17
    web = np.sin(s * 2 * np.pi / 0.0034) * np.sin(t.P[:, 2] * 2 * np.pi / 0.0046)
    C = st.shade(st.base(t, col), 1 + 0.16 * web + 0.08 * st.n_(t.P, 14, 71, 3))
    C = st.mix(C, "#a39a77", 0.40 * step(0.003, 0.0, e) + 0.10 * step(0.2, 1.2, st.n_(t.P, 30, 72, 3)))
    return C, 0.00025 * web


def p_webbing(t):
    e = (0.5 - np.abs(t.get("h"))) * t.get("w")
    C, h = webbing(t, "#4c4a38", e)
    k, g_ = st.stitch(e, st.run(t.P), 0.0040, 0.0036, 0.0009)
    C = st.mix(st.shade(C, 1 - 0.2 * g_), "#a39a77", 0.6 * k)
    return dict(color=C, rough=np.full(len(C), 0.88, np.float32), height=h - 0.0002 * g_)


def p_webbing_plain(t):
    C, h = webbing(t, "#3f3e31", t.edge)
    return dict(color=C, rough=np.full(len(C), 0.88, np.float32), height=h)


def p_shellcoat(t):
    """Pebbled black covering with paint worn off the edges."""
    f1, _, _ = st.c_(t.P, 900, 81)
    C = st.shade(st.base(t, "#24272a"), 1 + 0.10 * st.n_(t.P, 60, 82, 3))
    worn = step(0.0030, 0.0, t.edge) * step(-0.2, 0.8, st.n_(t.P, 130, 83, 3))
    C = st.mix(C, "#8d8a80", 0.75 * worn)
    return dict(color=C, rough=0.55 - 0.15 * worn, metal=(0.8 * worn).astype(np.float32), height=0.00018 * (1 - np.clip(f1 * 2, 0, 1)))


def p_rubber(t):
    C, h, r = st.rubber(t, "#1d1e1f", "#55544f", 85, 0.62)
    return dict(color=C, rough=r, height=h)


def p_glass(t):
    big = st.n_(t.P, 60, 91, 2)
    C = st.mix(st.base(t, "#1d2238"), "#5a2c3c", np.clip(0.4 + 0.4 * big, 0, 1))  # the coating shimmers red and blue
    return dict(color=C, rough=np.full(len(C), 0.10, np.float32), height=np.zeros(len(C), np.float32))


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, skin, body, hand = pieces()
    return H, B, a.sheets(skin=([skin], res), body=(body, res), gloves=(hand, res // 2))
