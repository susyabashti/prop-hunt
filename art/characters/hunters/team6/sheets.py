"""Team 6's game pieces and how each one is painted."""
import numpy as np

import assemble as a
import carrier
import cloth as c
import headwear as hw
import mounts as mt
import sew
import skel
import stuff as st
import tailor
import uniform
import where
from hunters.hiredgun.sheets import head_pieces
from hunters.team6 import clothes as tc
from ink import Ink, slab
from skinpaint import step

# sand from helmet to boots, nylon a little browner, black only where there is glass, rubber or a magazine
PAL = dict(nylon="#8f7d62", web="#9c8a6d", velcro="#84735a", thread="#b5a486", pale="#cdbd9f", dirt="#a8977c", hard="#8c7b62", dark="#2f3032", helmet="#b09e88", cup="#a08d72", strap="#857459", mask="#2b2c2f",
           star=("#54452f", "#c0ae8a"), mag="#3a3b3e", buckle="#85745a", tag="#8c7a5d", cloth="#b5a392", suede="#b39f88", suede_dark="#907c64", gum="#9a8871", eyelet="#8d7e66", lace="#94826a", glove="#6d5640", palm="#5d4936", cap="#917c5f")
CAMO = ("#b9a898", "#a28e7d", "#7c6552", "#c9bcb0")  # the ground, a mid tone, the darkest spots, the palest spots
COVER, TUCK, CALM, MOVES = hw.cover, hw.tuck, hw.calm, ("mask",)

SLANT = 0.16
POCKET = lambda down, round_: slab(round_ + SLANT * (down - 0.150), down, 0.108, 0.158, 0.008, (0.0, 0.158))  # on the sleeve
CARGO = lambda u, z, B: slab(u, z, 0.168, 0.205, 0.010, (0.108, B["calf_l"][1][2] + 0.226))  # on the thigh
CALF = lambda u, z, B: slab(u, z, 0.100, 0.118, 0.008, (0.112, B["calf_l"][1][2] - 0.105))  # on the shin


def camo(u, v, seed=0):
    """Our own desert pattern: small squares in four sand tones, in flat clouds that lie across the cloth. u, v = metres on the cloth."""
    def cells(g):
        return np.stack([np.floor(u / g) * g, np.floor(v / g) * g * 1.5, np.full(len(u), 0.37 * seed)], 1).astype(np.float32)
    small, large = cells(0.0046), cells(0.0069)
    grain = st.n_(small, 170, 801, 1)
    mid = st.n_(large, 40, 802, 3) + 0.30 * grain
    dark = st.n_(small + np.float32([3.1, 1.7, 0]), 56, 803, 3) + 0.34 * st.n_(small, 150, 804, 1)
    light = st.n_(small + np.float32([7.3, 4.1, 0]), 46, 805, 3) + 0.30 * grain
    C = np.broadcast_to(st.rgb(CAMO[0]).astype(np.float32), (len(u), 3)).copy()
    C[light > 0.72] = st.rgb(CAMO[3])
    C[mid > 0.48] = st.rgb(CAMO[1])
    C[dark > 0.90] = st.rgb(CAMO[2])
    return C


def cloth(t, u, v, seed=0):
    """Ripstop cotton with the pattern printed on it."""
    k = Ink(t, PAL, "twill")
    k.C = k.C / st.base(t, PAL["cloth"]) * camo(u, v, seed)
    grid = np.minimum(np.abs(np.mod(u / 0.0055, 1) - 0.5), np.abs(np.mod(v / 0.0055, 1) - 0.5))
    k.up(0.00006 * step(0.06, 0.02, grid))
    return k


def flag(k, d, u, v, w=0.080, h=0.044):
    """The flag on his sleeve, in two tones of brown. u = from its middle to the front of the arm, v = up. The stars always lead."""
    k.patch(d, 0.0014, "nylon", "#a8946f", sewn=0)
    inn = d < -0.0016
    row = np.floor((h / 2 - v) / (h / 13))
    k.tint("#54442f", 0.92 * (inn & (np.mod(row, 2) == 0)))
    box = inn & (u > w / 2 - 0.4 * w) & (row < 7)
    k.tint("#54442f", 1.0 * box)
    a_, b_ = (w / 2 - u) / (0.4 * w / 6), (h / 2 - v) / (h * 7 / 13 / 5)
    k.tint("#a8946f", 0.9 * (box & (np.hypot((np.mod(a_, 1) - 0.5) * 1.0, (np.mod(b_, 1) - 0.5) * 0.9) < 0.27)))
    k.cut(np.abs(d + 0.0012), 0.0008, 0.0005, 0.35)
    thread = np.sin((u + 0.3 * v) * 2 * np.pi / 0.0012)
    return k.up(0.00012 * thread * inn)


def pieces():
    H, B = tc.stand()
    bx, _, bW = c.surface(H, 1)
    names = skel.weights()[1]
    shirt, trousers, boots, gloves = (where.load("team6", k) for k in ("shirt", "trousers", "boots", "gloves"))
    mask, hat = head_pieces(H, PAL, "six")
    trousers = {**trousers, "W": tailor.leg_weights(trousers, B, names)}
    g = carrier.Rig(H, B, shirt, trousers, PAL)
    waist = tc.waist(B)
    g.plates(-0.052)
    g.shoulders()
    g.sides((-0.038, -0.086, -0.134), 0.046, "six")
    g.magazines()
    g.talk()
    g.belt(waist, 0.052, 0.0090, "six")
    g.pouch("front pouch", -0.215, 0.066, 0.104, 0.036, 0.008, 0.50)
    g.pouch("left pouch", 0.180, 0.066, 0.092, 0.034, 0.004, 0.48)
    g.pouch("side pouch", 0.262, 0.066, 0.098, 0.036, 0.006, 0.48)
    g.pouch("back pouch", 0.372, 0.074, 0.100, 0.036, 0.004, 0.48)
    g.pouch("right back pouch", -0.345, 0.074, 0.100, 0.036, 0.004, 0.48)
    g.panel()

    body = uniform.shirt_pieces(shirt, B, g, lambda t: p_shirt(t, B), lambda t: cloth(t, t.Q[:, 0], t.Q[:, 2]).done(), 4700, lambda d, r: 1.5 * step(0.0005, -0.0035, POCKET(d, r)), over=(waist - 0.006, 0))
    x = tailor.legs_apart(trousers, B, names)
    F = trousers["F"]
    G = F[~sew.hidden(F, x[:, 2] > waist + 0.008)]
    x, G, W, rest = c.compact(x, G, trousers["W"], trousers["rest"])
    g.trousers = dict(x=x, F=G, W=W)
    g.__dict__.pop("_legs", None)
    g.knees()
    body.append(uniform.trouser_pieces(x, G, W, rest, B, lambda t: p_trousers(t, B), 5200, lambda u, z: np.maximum(step(0.0, -0.004, CARGO(u, z, B)), 0.7 * step(0.0, -0.004, CALF(u, z, B))), 0.0075))
    body += uniform.boot_pieces(boots, B, bx, bW, PAL, lambda t: uniform.desert_boot(t, B, PAL, 0.225, True, True), uniform.lace_paint(PAL), 6, 0.196, 0.8, 1000, lugs=19)
    return H, B, dict(body=body, gear=g.out, gloves=[sew.glove(gloves, B, p_glove, 2900)], mask=mask, hat=hat)


def p_glove(t):
    """Plain brown leather work gloves: seams along the fingers, a hem and a short strap at the wrist."""
    b = (t.N * t.get("back")).sum(1)
    lat, al = t.get("lat"), t.get("along")
    top = b > 0.25
    k = Ink(t, PAL, "hide", PAL["glove"], worn="#93785a", wear=0.30)
    k.over(step(-0.10, -0.40, b), "hide", PAL["palm"], worn="#8a7054", wear=0.35)
    k.cut(np.where(al > 0.05, t.seam, 9), 0.0011, 0.0006, 0.45).sew(np.where(al > 0.05, t.seam, 9), t.P[:, 2] + 0.5 * t.P[:, 1], 0.0022, 0.0030, 0.0006, 0.5)
    for q in (0.36, 0.64):  # two darts on the back of the hand
        d = np.where(top & (al > 0.35) & (al < 0.95), np.abs(lat - q - 0.06 * (al - 0.6) * np.sign(q - 0.5)) * 0.075, 9)
        k.cut(d, 0.0010, 0.0006, 0.35).sew(d, al * 0.09, 0.0020, 0.0030, 0.0006, 0.4)
    k.cut(np.where(top, np.abs(al - 1.02) * 0.09, 9), 0.0010, 0.0006, 0.35).sew(np.where(top, np.abs(al - 1.02) * 0.09, 9), lat * 0.075, 0.0022, 0.0030, 0.0006, 0.4)
    w = np.abs(st.n_(t.P, 70, 821, 2))
    k.up(-0.0004 * np.exp(-(w / 0.12) ** 2)).dim(0.10 * np.exp(-(w / 0.10) ** 2))
    strap = np.where(top, np.maximum(np.abs(al - 0.08) * 0.09 - 0.009, np.abs(lat - 0.5) * 0.07 - 0.024), 9)
    k.patch(strap, 0.0014, "hide", PAL["glove"], sewn=0.0022)
    return k.dust(0.14).done()


def p_shirt(t, B):
    """A field shirt: a low round collar, shoulder seams, slanted pockets with the flag on both arms, cuffs with a button."""
    x, y, z = t.Q.T
    arm, down, round_ = t.get("arm"), t.get("down"), t.get("round")
    neck, hips = B["neck_01"][1], B["pelvis"][1]
    _, _, elbow, wrist = uniform.on_arm(t.Q[:2], B)
    sleeve = arm > 0.5
    side = np.abs(t.N[:, 0]) > 0.72
    k = cloth(t, np.where(sleeve, round_ + np.sign(x) * 3, np.where(side, y + 5, x)), np.where(sleeve, down, z))
    drop = neck[2] + 0.36 * (y - neck[1]) - z
    collar = -drop + 0.006
    for d, s in ((np.where(arm < 0.95, (arm - 0.50) * 0.10, 9), z + y), (collar, x + y)):
        k.cut(d, 0.0014, 0.0008, 0.40).sew(np.where(d > 0, d, 9), s, 0.0028).sew(np.where(d > 0, d, 9), s, 0.0062)
    fr = (y < neck[1]) & (arm < 0.3)
    k.cut(np.where(fr & (collar < 0), np.abs(x - 0.019), 9), 0.0014, 0.0010, 0.45).sew(np.where(fr & (collar < 0), np.abs(x - 0.019), 9), z, 0.0028)
    under = np.where(sleeve, np.abs(np.abs(round_) - 0.150), 9)
    k.cut(under, 0.0012, 0.0006, 0.35)
    # the pocket on the upper arm
    d = np.where(sleeve, POCKET(down, round_), 9)
    k.cut(d, 0.0016, 0.0010, 0.5).sew(np.where(d < 0, -d, 9), down + round_, 0.0030).sew(np.where(d < 0, -d, 9), down + round_, 0.0066)
    lid = 0.126 - 0.10 * round_
    e = np.where(d < 0, down - lid, 9)
    k.cut(e, 0.0018, 0.0016, 0.55).sew(np.where(e < 0, e, 9), round_, 0.0032).up(0.0014 * (d < 0) * step(0.0005, -0.0015, e))
    u, v = round_ + SLANT * (down - 0.150) + 0.002, 0.096 - down
    c_, s_ = np.cos(0.10), np.sin(0.10)
    u, v = u * c_ + v * s_, -u * s_ + v * c_
    flag(k, np.where(sleeve, slab(u, v, 0.080, 0.044, 0.002), 9), u, v)
    # the elbow patch and the cuff
    p = np.where(sleeve, slab(np.abs(round_) - 0.145, down, 0.140, 0.170, 0.020, (0, elbow + 0.010)), 9)
    k.cut(p, 0.0012, 0.0008, 0.35).sew(np.where(p < 0, -p, 9), down + round_, 0.0028)
    q = np.where(sleeve, down - wrist + 0.062, 9)
    k.cut(q, 0.0016, 0.0010, 0.45).sew(np.where(q > 0, q, 9), round_, 0.0030).sew(np.where(q > 0, q, 9), round_, 0.0066)
    tab = np.where(sleeve, slab(round_, down - wrist + 0.034, 0.060, 0.030, 0.006), 9)
    k.cut(tab, 0.0014, 0.0010, 0.45).sew(np.where(tab < 0, -tab, 9), round_ + down, 0.0026).up(0.0010 * step(0.0, -0.001, tab))
    b = np.where(sleeve, np.hypot(round_ - 0.020, down - wrist + 0.034), 9)
    k.tint("#8c7a62", 0.95 * step(0.0056, 0.0050, b)).up(0.0012 * step(0.0056, 0.0048, b)).cut(np.abs(b - 0.0038), 0.0008, 0.0005, 0.3)
    return k.dust(0.10).done()


def p_trousers(t, B):
    """Field trousers: pockets on thighs and shins, double knees, a yoke behind, hems drawn in over the boots."""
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
    on = t.N[:, 0] * x > -0.02
    d, e = np.where(on, CARGO(u, z, B), 9), np.where(on, CALF(u, z, B), 9)
    out = np.minimum(d, e) > 0.002
    for q in (np.where(out, side, 9), inner):
        k.cut(q, 0.0014, 0.0008, 0.40).sew(q, z, 0.0032).sew(q, z, 0.0070)
    pocket = np.where(front & (ax > 0.085) & (z > fork + 0.05), (ax - 0.104) * 0.85 + (z - hip - 0.030) * 0.55, 9)
    yoke = np.where(~front & (z > fork + 0.06), z - hip - 0.046 + 0.10 * ax, 9)
    lid = np.where(~front & (z > fork), slab(ax, z, 0.120, 0.034, 0.005, (0.094, hip - 0.002)), 9)
    for q in (pocket, yoke):
        k.cut(q, 0.0014, 0.0009, 0.42).sew(np.abs(q), u + x, 0.0030).sew(np.where(q > 0, q, 9), u + x, 0.0070)
    k.cut(lid, 0.0016, 0.0012, 0.5).sew(np.where(lid < 0, -lid, 9), ax, 0.0030).up(0.0014 * step(0.0, -0.001, lid))
    fly = np.where(front & (z > fork + 0.03), np.abs(x - 0.026 + 1.4 * np.clip(fork + 0.065 - z, 0, 1)), 9)
    k.sew(fly, z, 0.0).sew(fly, z, 0.0050)
    patch = np.where(np.abs(u) < 0.11, np.maximum(np.abs(u) - 0.094, np.abs(z - knee + 0.006) - 0.128 + 0.20 * np.abs(u)), 9)  # the double knee
    k.cut(patch, 0.0014, 0.0010, 0.42).sew(np.where(patch < 0, -patch, 9), u + z, 0.0030).sew(np.where(patch < 0, -patch, 9), u + z, 0.0070)
    k.up(0.0012 * st.n_(t.P, 45, 831, 2) * step(0.02, 0.0, np.abs(np.abs(z - knee) - 0.11)))
    for q, at, lids, mid in ((d, knee + 0.226, 0.044, 0.108), (e, knee - 0.105, 0.026, 0.112)):
        k.cut(q, 0.0017, 0.0012, 0.52).sew(np.where(q < 0, -q, 9), u + z, 0.0032).sew(np.where(q < 0, -q, 9), u + z, 0.0072)
        w = np.where(q < 0, z - at - lids - 0.12 * np.abs(u - mid), 9)
        k.cut(w, 0.0020, 0.0018, 0.6).sew(np.where(w > 0, w, 9), u, 0.0034).up(0.0018 * (q < 0) * step(-0.0005, 0.0015, w))
        if q is d:
            for c0 in (mid - 0.030, mid + 0.030):
                f = np.where((q < -0.010) & (w < 0), np.abs(u - c0 + 0.004 * np.sin(z * 22)), 9)
                k.cut(f, 0.0024, 0.0024, 0.5)
        for s in (-0.3, 0.3):
            b = np.where(q < 0, np.hypot(u - mid - s * 0.16, z - at - lids - 0.016), 9)
            k.tint("#8c7a62", 0.9 * step(0.0050, 0.0045, b)).up(0.0010 * step(0.0050, 0.0042, b))
    return k.dust(0.30 * step(0.34, 0.12, z) + 0.06).done()


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, G = pieces()
    return H, B, a.sheets(body=(G["body"], res), gear=(G["gear"], res), gloves=(G["gloves"], res // 2), mask=(G["mask"], res // 2), hat=(G["hat"], res // 2))
