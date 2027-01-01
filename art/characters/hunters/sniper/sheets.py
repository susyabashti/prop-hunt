"""The American Sniper's game pieces and how each one is painted."""
import numpy as np
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import field
import mounts as mt
import sew
import skel
import stuff as st
import tailor
import uniform
import where
from hunters.sniper import clothes as sc
from hunters.sniper import headgear
from hunters.sniper.kit import Rig, soft
from ink import Ink, slab
from skinpaint import step

# coyote brown gear over sand-coloured cloth, a grey-green pullover, black only where there is rubber, plastic or glass
PAL = dict(nylon="#9a8a6b", web="#a29274", velcro="#8f7e5a", thread="#beae8c", pale="#d3c5a4", dirt="#b09f7e", hard="#8c7d5f", dark="#2f3032", star=("#6f6044", "#c6b68f"), mag="#333437", buckle="#7a6c50",
           cloth="#bcad9a", jersey="#7b7a61", suede="#b5a184", suede_dark="#9c886b", gum="#a8937a", eyelet="#8d7e66", lace="#a8957a", glove="#7f684e", palm="#6b5640", cap="#8a7a56")
CAMO = ("#bdae9b", "#a5917b", "#85684a", "#cdc1b1")  # the ground, a mid tone, the brown spots, the palest spots
COVER = headgear.cover

SLANT = 0.22
POCKET = lambda down, round_: slab(round_ + SLANT * (down - 0.150), down, 0.108, 0.150, 0.008, (0.0, 0.160))  # on the sleeve
CARGO = lambda u, z, B: slab(u, z, 0.172, 0.208, 0.012, (0.108, B["calf_l"][1][2] + 0.238))  # on the thigh


PUFF = lambda down, round_: 1.5 * step(0.0005, -0.0035, POCKET(down, round_))


def on_patch(round_, down):
    """Where a spot of the sleeve lies on the patch with the flag: metres to the front and up from its middle."""
    u, v = round_ + SLANT * (down - 0.150) - 0.002, 0.112 - down
    k, s = np.cos(0.20), np.sin(0.20)
    return np.stack([u * k + v * s, -u * s + v * k], -1)


def camo(u, v, seed=0):
    """Our own desert pattern: small squares in four sand tones, brown spots in loose groups on broad pale clouds. u, v = metres on the cloth."""
    def cells(g):
        return np.stack([np.floor(u / g) * g, np.floor(v / g) * g * 1.5, np.full(len(u), 0.37 * seed)], 1).astype(np.float32)
    small, large = cells(0.0042), cells(0.0063)
    grain = st.n_(small, 190, 851, 1)
    mid = st.n_(large, 20, 852, 3) + 0.45 * st.n_(large, 60, 856, 2) + 0.16 * grain
    spots = st.n_(small + np.float32([3.1, 1.7, 0]), 46, 853, 3) + 0.34 * st.n_(small, 120, 854, 1) + 0.42 * st.n_(small + np.float32([2.2, 5.1, 0]), 15, 857, 2)
    pale = st.n_(small + np.float32([7.3, 4.1, 0]), 50, 855, 3) + 0.28 * grain
    C = np.broadcast_to(st.rgb(CAMO[0]).astype(np.float32), (len(u), 3)).copy()
    C[pale > 0.62] = st.rgb(CAMO[3])
    C[mid > 0.50] = st.rgb(CAMO[1])
    C[spots > 0.88] = st.rgb(CAMO[2])
    return C


def cloth(t, u, v, seed=0):
    """Cotton and nylon twill with the pattern printed on it, pale where it folds."""
    k = Ink(t, PAL, "twill")
    k.C = k.C / st.base(t, PAL["cloth"]) * camo(u, v, seed)
    return k.up(0.00005 * np.sin((u + v) * 2 * np.pi / 0.0021))


def pieces():
    H, B = sc.stand()
    bx, _, bW = c.surface(H, 1)
    names = skel.weights()[1]
    shirt, trousers, boots, gloves = (where.load("sniper", k) for k in ("shirt", "trousers", "boots", "gloves"))
    trousers = {**trousers, "W": tailor.leg_weights(trousers, B, names)}
    g = Rig(H, B, shirt, trousers, PAL)
    waist, neck = sc.waist(B), B["neck_01"][1]
    g.plates()
    g.shoulders()
    g.anchors()
    g.sides()
    g.magazines()
    g.microphone()
    g.belt(waist)
    g.loops((-0.112, 0.112, 0.405, -0.405, 0.52), lambda t: cloth(t, t.P[:, 0] + t.P[:, 1], t.P[:, 2], 5).sew(0.0085 * (1 - np.abs(t.a)), t.s, 0.0018).done())
    g.hip_pouches()
    g.pack()

    down, round_, *_ = uniform.on_arm(shirt["rest"], B)
    lift = uniform.raised(shirt["x"], shirt["F"], PUFF(down, round_) * (shirt["arm"] > 0.45), 0.0040)  # the pockets stand off the sleeves
    g.flags(lift, shirt["F"], shirt["W"], shirt["arm"], down, round_, on_patch)

    # ---- the pullover, and its collar, which lies on the straps
    whole, line = shirt["x"], tailor.front_edge(shirt["x"], shirt["F"], neck)
    body = uniform.shirt_pieces(shirt, B, g, lambda t: p_shirt(t, B), lambda t: p_edge(t), 3600, PUFF, over=(waist - 0.006, 0))
    straps = [(p.x, p.F) for p in g.out if p.name.startswith("shoulder strap")]
    x, F, al, q = tailor.collar(line, tailor.Under((whole, shirt["F"]), *straps), neck, wide=0.066, point=0.078, start=0.085, stand=0.030, lean=26, lift=0.0035)
    h = a.hi(x, F, al=al.astype(np.float32), q=q.astype(np.float32))
    y, T = a.lighter(x, F, 640)
    body.append(a.Piece("collar", y, T, h, np.zeros(len(T), int), p_collar, 1.1, W=soft(whole, shirt["W"], y)))
    zip_pull(g, line[0], neck)

    # ---- the trousers
    x = tailor.legs_apart(trousers, B, names)
    F = trousers["F"]
    G = F[~sew.hidden(F, x[:, 2] > waist + 0.008)]
    G = G[~tucked(x, boots)[G].all(1)]
    x, G, W, rest = c.compact(x, G, trousers["W"], trousers["rest"])
    g.trousers = dict(x=x, F=G, W=W)
    g.__dict__.pop("_legs", None)
    g.knees()
    body.append(uniform.trouser_pieces(x, G, W, rest, B, lambda t: p_trousers(t, B), 3850, lambda u, z: step(0.0, -0.004, CARGO(u, z, B)), 0.0080))
    body += uniform.boot_pieces(boots, B, bx, bW, PAL, lambda t: uniform.desert_boot(t, B, PAL, sc.TALL, True, True), uniform.lace_paint(PAL), 8, sc.TALL - 0.030, 0.9, 860, lugs=17)
    return H, B, dict(body=body, gear=g.out, gloves=[sew.glove(gloves, B, p_glove, 2400)], hat=headgear.pieces(H))


def tucked(x, boots):
    """The ends of the trousers that are inside the boots: nobody sees them, and they would come through the leather."""
    low = x[:, 2] < boots["x"][boots["kind"] == 0][:, 2].max() - 0.003
    q = field.upper(boots)
    d, i = cKDTree(q["x"]).query(x)
    out = ((x - q["x"][i]) * c.normals(q["x"], q["F"])[i]).sum(1)
    return low & (out < 0.0045)


def zip_pull(g, at, neck):
    """The slider of the zip where the collar opens, and its puller."""
    m = mt.Flat(at + (0, -0.0030, -0.004), (0, -1, 0.35))
    steel = lambda t: Ink(t, PAL, "polymer", "#6d6a60", rough=0.40).worn(t.e, 0.3, 0.001).done()
    W = lambda x: np.repeat(g.by_height(at[None]), len(x), 0)
    g.add(mt.pad("zip slider", m, mt.box(0.0080, 0.0110, 0.003, 2), [(0, -0.004), (0, 0.0020), (0.0012, 0.0034)], steel, W=W),
          mt.pad("zip puller", m, mt.box(0.0050, 0.0200, 0.002, 2, (0.0005, -0.0135)), [(0, 0.0005), (0, 0.0026), (0.0008, 0.0036)], steel, W=W))


# ---------------------------------------------------------------- how it is painted

def p_edge(t):
    """The turned-in edge: camouflage at the cuffs, green at the neck."""
    arm = np.abs(t.P[:, 0]) > 0.25
    k = cloth(t, t.P[:, 0] + t.P[:, 1], t.P[:, 2])
    return k.over(~arm, "jersey").dim(0.15 * ~arm).done()


def p_collar(t):
    """The same green stretch cloth, doubled: a seam where it folds, a row of stitches round its edge."""
    al, q = t.get("al"), t.get("q")
    k = Ink(t, PAL, "jersey")
    k.sew(np.where(q > 0.2, t.hem, 9), al * 0.46 + q * 0.07, 0.0052, 0.0030, 0.0007, 0.35).cut(np.where(q > 0.2, t.hem - 0.0062, 9), 0.0016, 0.0005, 0.16)
    k.dim(0.10 * step(0.0016, 0.0, t.hem)).up(0.0008 * st.n_(t.P, 40, 881, 2))
    return k.tint(PAL["pale"], 0.10 * step(0.0022, 0.0004, t.hem)).done()


def p_shirt(t, B):
    """Green stretch cloth on the body, camouflage cloth on the shoulders and the sleeves, joined by a slanted seam from the collar to the armpit."""
    x, y, z = t.Q.T
    arm, down, round_ = t.get("arm"), t.get("down"), t.get("round")
    neck = B["neck_01"][1]
    _, _, elbow, wrist = uniform.on_arm(t.Q[:2], B)
    sleeve = arm > 0.5
    ax = np.abs(x)
    drop = neck[2] + 0.36 * (y - neck[1]) - z
    rag = np.where(arm > 0.85, 0.05, ax - 0.088 - 0.50 * np.clip(drop, 0, 1) - 0.25 * np.clip(drop - 0.14, 0, 1))
    k = cloth(t, np.where(sleeve, round_ + np.sign(x) * 3, x + 0.7 * y), np.where(sleeve, down, z))
    k.over(step(0.0003, -0.0003, rag), "jersey")
    d = np.where(arm < 0.9, rag, 9)
    k.cut(d, 0.0014, 0.0008, 0.42).sew(np.where(d > 0, d, 9), z + y, 0.0028).sew(np.where(d > 0, d, 9), z + y, 0.0066)
    # the short zip: open above, closed below the slider
    fr = (y < neck[1]) & (arm < 0.3) & (ax < 0.07)
    low = z < neck[2] - sc.OPEN[0] + 0.006
    k.zip(np.where(fr & low & (drop < 0.22), ax, 9), z, 0.0060, PAL["jersey"])
    e = np.where(fr & ~low, t.hem, 9)
    k.zip(np.where(e < 0.0065, e, 9), z, 0.0050, PAL["jersey"]).sew(np.where(fr & ~low, e, 9), z, 0.0085)
    k.cut(np.where(sleeve, np.abs(np.abs(round_) - 0.150), 9), 0.0012, 0.0006, 0.35)
    # the slanted pocket on the upper arm, its flap, and the flag on it
    d = np.where(sleeve, POCKET(down, round_), 9)
    k.cut(d, 0.0016, 0.0010, 0.5).sew(np.where(d < 0, -d, 9), down + round_, 0.0030).sew(np.where(d < 0, -d, 9), down + round_, 0.0066)
    lid = 0.150 - 0.16 * round_
    e = np.where(d < 0, down - lid, 9)
    k.cut(e, 0.0018, 0.0016, 0.55).sew(np.where(e < 0, -e, 9), round_, 0.0032).up(0.0014 * (d < 0) * step(0.0005, -0.0015, e))
    u, v = on_patch(round_, down).T
    k.patch(np.where(sleeve, slab(u, v, 0.098, 0.064, 0.003), 9), 0.0010, "nylon", "#a8987c", sewn=0.0016)
    # the elbow patch and the cuff with its tab
    p = np.where(sleeve, slab(np.abs(round_) - 0.145, down, 0.140, 0.180, 0.030, (0, elbow + 0.010)), 9)
    k.cut(p, 0.0012, 0.0008, 0.38).sew(np.where(p < 0, -p, 9), down + round_, 0.0028).sew(np.where(p < 0, -p, 9), down + round_, 0.0064)
    q = np.where(sleeve, down - wrist + 0.068, 9)
    k.cut(q, 0.0018, 0.0012, 0.50).sew(np.where(q > 0, q, 9), round_, 0.0030).sew(np.where(q > 0, q, 9), round_, 0.0066).up(0.0008 * step(0.0, 0.001, np.where(sleeve, q, -9)))
    tab = np.where(sleeve, slab(round_, down - wrist + 0.036, 0.074, 0.036, 0.008), 9)
    k.cut(tab, 0.0016, 0.0012, 0.50).sew(np.where(tab < 0, -tab, 9), round_ + down, 0.0026).up(0.0014 * step(0.0, -0.001, tab))
    k.sew(np.where(sleeve, np.abs(down - wrist + 0.006), 9), round_, 0.0)
    return k.dust(0.08).done()


def p_trousers(t, B):
    """Field trousers: slanted front pockets, a yoke and one flap pocket behind, big pockets on the thighs, double knees, hems drawn in over the boots."""
    x, y, z = t.P.T
    knee, hip = B["calf_l"][1][2], B["thigh_l"][1][2]
    u, r = uniform.on_leg(t.P, B)
    ax, front = np.abs(x), y < B["pelvis"][1][1] - 0.01
    fork = hip - 0.085
    low = z < fork + 0.02
    across = np.abs(t.N[:, 0]) > 0.72
    k = cloth(t, np.where(low, u + np.sign(x) * 2, np.where(across, y + 7, x + 4)), z, 3)
    side = tailor.across(t, tailor.side_line(B))
    inner = np.where(z > fork, ax / np.sqrt(np.clip(1 - t.N[:, 0] ** 2, 0.05, 1)), 9)
    d = np.where(t.N[:, 0] * x > -0.02, CARGO(u, z, B), 9)
    for q in (np.where(d > 0.002, side, 9), inner):
        k.cut(q, 0.0014, 0.0008, 0.42).sew(q, z, 0.0032).sew(q, z, 0.0070)
    pocket = np.where(front & (ax > 0.082) & (z > fork + 0.05), (ax - 0.102) * 0.85 + (z - hip - 0.030) * 0.55, 9)
    yoke = np.where(~front & (z > fork + 0.06), z - hip - 0.046 + 0.10 * ax, 9)
    for q in (pocket, yoke):
        k.cut(q, 0.0016, 0.0011, 0.46).sew(np.abs(q), u + x, 0.0030).sew(np.where(q > 0, q, 9), u + x, 0.0070)
    lid = np.where(~front & (z > fork) & (x < 0), slab(ax, z, 0.128, 0.040, 0.006, (0.092, hip + 0.004)), 9)  # one pocket behind, on his right
    k.cut(lid, 0.0018, 0.0014, 0.52).sew(np.where(lid < 0, -lid, 9), ax, 0.0030).up(0.0016 * step(0.0, -0.001, lid))
    fly = np.where(front & (z > fork + 0.03), np.abs(x - 0.026 + 1.4 * np.clip(fork + 0.065 - z, 0, 1)), 9)
    k.sew(fly, z, 0.0).sew(fly, z, 0.0050)
    # the double knee, round below, and a dart that gives the leg its bend
    patch = np.where(np.abs(u) < 0.125, np.maximum(np.abs(u) - 0.104, np.maximum(z - knee - 0.128, knee - 0.118 - z + 3.2 * u ** 2)), 9)
    k.cut(patch, 0.0015, 0.0011, 0.44).sew(np.where(patch < 0, -patch, 9), u + z, 0.0030).sew(np.where(patch < 0, -patch, 9), u + z, 0.0070)
    dart = np.where(np.abs(u) > 0.104, np.abs(z - knee - 0.010 + 0.10 * (np.abs(u) - 0.104)), 9)
    k.cut(dart, 0.0013, 0.0009, 0.36).sew(dart, u, 0.0030)
    # the pocket on the thigh: a hem all round, two pleats, a flap with slanted ends
    k.cut(d, 0.0018, 0.0014, 0.55).sew(np.where(d < 0, -d, 9), u + z, 0.0032).sew(np.where(d < 0, -d, 9), u + z, 0.0074)
    pz = z - knee - 0.238
    w = np.where(d < 0, pz - 0.048 + 0.06 * np.abs(u - 0.108), 9)
    k.cut(w, 0.0022, 0.0020, 0.62).sew(np.where(w > 0, w, 9), u, 0.0034).sew(np.where(w > 0, w, 9), u, 0.0072).up(0.0022 * (d < 0) * step(-0.0005, 0.0015, w))
    for c0 in (0.078, 0.138):
        f = np.where((d < -0.010) & (w < 0), np.abs(u - c0 + 0.004 * np.sin(z * 22)), 9)
        k.cut(f, 0.0026, 0.0026, 0.52).sew(np.where(u > c0, f, 9), z, 0.0062)
    k.tint(PAL["pale"], 0.20 * step(0.0022, 0.0006, np.abs(d + 0.0016)))
    return k.dust(0.30 * step(0.34, 0.12, z) + 0.05).done()


def p_glove(t):
    """Brown gloves of thin leather: pads over the knuckles and the finger joints, a strap at the wrist."""
    b = (t.N * t.get("back")).sum(1)
    lat, al = t.get("lat"), t.get("along")
    top = b > 0.20
    k = Ink(t, PAL, "hide", PAL["glove"], worn="#a68c6b", wear=0.30)
    k.over(step(-0.10, -0.40, b), "hide", PAL["palm"], worn="#94795a", wear=0.35)
    k.cut(np.where(al > 0.05, t.seam, 9), 0.0011, 0.0006, 0.45).sew(np.where(al > 0.05, t.seam, 9), t.P[:, 2] + 0.5 * t.P[:, 1], 0.0022, 0.0030, 0.0006, 0.5)
    for q in (0.02, 0.35, 0.67, 1.00):  # one pad over each knuckle, in a shared frame
        d = np.where(top, slab((lat - q) * 0.066, (al - 0.95) * 0.09, 0.0195, 0.0270, 0.008), 9)
        k.up(0.0034 * np.sqrt(np.clip(-d / 0.0085, 0, 1))).cut(d, 0.0013, 0.0009, 0.48).worn(np.where(d < 0, np.abs(d + 0.006), 9), 0.16, 0.003)
    d = np.where(top, slab((lat - 0.5) * 0.066, (al - 0.95) * 0.09, 0.092, 0.036, 0.011), 9)
    k.cut(d, 0.0011, 0.0007, 0.40).sew(np.where(d > 0, d, 9), lat * 0.07 + al * 0.09, 0.0022, 0.0030, 0.0006, 0.4)
    for q in (1.30, 1.44, 1.58, 1.76, 1.92):  # padded bands over the finger joints
        k.cut(np.where(top, (al - q) * 0.09, 9), 0.0010, 0.0008, 0.38)
    k.up(0.0014 * top * (al > 1.27) * np.abs(np.sin((al - 1.30) / 0.14 * np.pi)))
    d = np.where(top, slab((lat - 0.5) * 0.066, (al - 0.52) * 0.09, 0.050, 0.028, 0.008), 9)
    k.cut(d, 0.0011, 0.0007, 0.36).sew(np.where(d < 0, -d, 9), lat * 0.07 + al * 0.09, 0.0020, 0.0030, 0.0006, 0.4)
    w = np.abs(st.n_(t.P, 70, 821, 2))
    k.up(-0.0004 * np.exp(-(w / 0.12) ** 2)).dim(0.10 * np.exp(-(w / 0.10) ** 2))
    strap = np.where(top, np.maximum(np.abs(al - 0.06) * 0.09 - 0.0115, np.abs(lat - 0.5) * 0.07 - 0.032), 9)
    k.patch(strap, 0.0018, "hide", PAL["glove"], sewn=0.0022)
    k.cut(np.abs(al + 0.16) * 0.09, 0.0011, 0.0007, 0.36)
    return k.dust(0.12).done()


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, G = pieces()
    return H, B, a.sheets(body=(G["body"], res), gear=(G["gear"], res), gloves=(G["gloves"], res // 2), hat=(G["hat"], res // 2))
