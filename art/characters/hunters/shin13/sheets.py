"""Shin 13's game pieces and how each one is painted."""
import numpy as np

import assemble as a
import carrier
import cloth as c
import fingers
import headwear as hw
import mounts as mt
import patches
import sew
import skel
import stuff as st
import tailor
import uniform
import where
from hunters.shin13 import clothes as sc
from ink import Ink, slab
from skinpaint import step

# three colours: olive cloth bleached by sun and salt, a tan helmet and boots, and everything that carries something in black
OLIVE = dict(nylon="#5a5440", web="#666048", velcro="#4f4a38", thread="#857c60")
PAL = dict(nylon="#2f2e2b", web="#3a3935", velcro="#232322", thread="#56534b", pale="#8f8a7c", dirt="#8a7a5e", hard="#333335", dark="#2c2d2f", helmet="#a08a6a", rim="#332c25", strap="#6d6148", mask="#1e1f21",
           star=("#3b3a35", "#8d8978"), mag="#303134", buckle="#29292b", zip="#33312b", teeth="#5b574c", cloth="#726e56", jersey="#726e56", knee="#48423a", suede="#a58a64", suede_dark="#80684a", gum="#93795a", eyelet="#5f5440", lace="#a68a5e", glove="#242527", palm="#1f1f20",
           folds=1.7)
HELMET = dict(PAL, hard="#98815f", velcro="#81714f", thread="#9a865e", pale="#d3bd97", web=PAL["strap"], nylon="#81714f")
COVER, TUCK, CALM, MOVES = hw.cover, hw.tuck, hw.calm, ("mask",)
SLOT = (38.0, 11.0, 3.0, 5.0)  # bare from the brows to the bridge of the nose

SLANT = 0.10
POCKET = lambda down, round_: slab(round_ + SLANT * (down - 0.160), down, 0.112, 0.172, 0.008, (0.0, 0.160))  # on the sleeve
LID = lambda round_: 0.128 - 0.20 * np.abs(round_ - 0.004)  # its flap, which hangs in a point
CARGO = lambda u, z, B: slab(u, z, 0.158, 0.215, 0.010, (0.108, B["calf_l"][1][2] + 0.236))  # on the thigh


def pieces():
    H, B = sc.stand()
    H.slot = SLOT
    bx, _, bW = c.surface(H, 1)
    names = skel.weights()[1]
    shirt, trousers, boots, gloves = (where.load("shin13", k) for k in ("shirt", "trousers", "boots", "gloves"))
    mask, hat = hw.head_pieces(H, HELMET, "fast")
    trousers = {**trousers, "W": tailor.leg_weights(trousers, B, names)}
    x = uniform.into_boots(tailor.legs_apart(trousers, B, names), boots, 0.215)
    F = trousers["F"]
    waist = sc.waist(B)
    G = F[~sew.hidden(F, x[:, 2] > waist + 0.008)]
    x, G, W, rest = c.compact(x, G, trousers["W"], trousers["rest"])
    g = carrier.Rig(H, B, shirt, dict(x=x, F=G, W=W), PAL)
    g.plates()
    g.shoulders()
    g.sides()
    g.magazines((0.0, 0.0785))
    g.radio()
    g.belt(waist)
    g.holster(float(trousers["fork"]) + 0.012)
    g.pouch("left pouch", 0.205, 0.072, 0.116, 0.038, 0.010, 0.46, (-0.030,))
    g.pouch("back pouch", 0.352, 0.078, 0.108, 0.038, 0.006, 0.48)
    g.pouch("right back pouch", -0.372, 0.074, 0.100, 0.036, 0.004, 0.48)
    g.pal = {**PAL, **OLIVE}  # two pouches came from another set
    g.tools()
    g.pouch("olive pouch", 0.285, 0.062, 0.120, 0.040, 0.018, 0.40, (-0.020, -0.046))
    g.pal = PAL
    g.panel()
    g.front_zip(shirt["x"], shirt["F"], shirt["W"], uniform.collar_top(B["neck_01"][1][1] - 0.055, B["neck_01"][1], 0.026) - 0.004, B["neck_01"][1][2] - 0.130, PAL["zip"])

    hand = fingers.pieces(gloves, H, B, p_glove, lambda t: fingers.skin(t, "#b58a6e", age=0.7, dirt=0.45), lambda t: Ink(t, PAL, "jersey", "#1b1b1c").done(), 1900, 1000)
    near = dict(x=gloves["gx"], F=gloves["gF"])
    body = uniform.shirt_pieces(shirt, B, g, lambda t: p_shirt(t, B), lambda t: Ink(t, PAL, "twill").done(), 4700, lambda d, r: 1.5 * step(0.0005, -0.0035, POCKET(d, r)), over=(waist - 0.006, 0), gloves=near)
    g.add(*patches.on_sleeves("flag", body[0], B, patches.il_flag(), (0.080, 0.052), 0.080, -6.0, 7.0, scale=2.8))
    body.append(uniform.trouser_pieces(x, G, W, rest, B, lambda t: p_trousers(t, B), 5000, lambda u, z: step(0.0, -0.004, CARGO(u, z, B)), 0.0065))
    body += uniform.boot_pieces(boots, B, bx, bW, PAL, lambda t: uniform.desert_boot(t, B, PAL, 0.215, True), uniform.lace_paint(PAL), 6, 0.186, 0.8, 1000)
    return H, B, dict(body=body, gear=g.out, gloves=hand, mask=mask, hat=hat)


def p_glove(t):
    """Black stretch cloth on the back, thin synthetic suede in the palm, a padded panel over the knuckles, a wide strap at the wrist, hemmed cuts."""
    b = (t.N * t.get("back")).sum(1)
    lat, al, s, on = t.get("lat"), t.get("along"), t.get("s"), t.get("f") > -0.5
    palm = step(-0.05, -0.30, b)
    top = b > 0.25
    k = Ink(t, PAL, "twill", PAL["glove"])
    k.over(palm, "suede", PAL["palm"])
    k.cut(np.where(al > 0.05, t.seam, 9), 0.0011, 0.0006, 0.45).sew(np.where(al > 0.05, t.seam, 9), t.P[:, 2] + 0.5 * t.P[:, 1], 0.0022, 0.0030, 0.0006, 0.5)
    k.cut(np.where(al > 0.4, t.hem - 0.0052, 9), 0.0009, 0.0006, 0.4).sew(np.where(al > 0.4, t.hem, 9), st.run(t.P), 0.0038, 0.0030, 0.0006, 0.5)
    pad = np.where(top, slab((lat - 0.5) * 0.066, (al - 0.90) * 0.09, 0.074, 0.032, 0.010), 9)
    k.patch(pad, 0.0020, "hide", "#2a2a2c", worn="#6a6864", wear=0.25, sewn=0.0020)
    k.up(0.0011 * step(0.0, -0.003, pad) * np.abs(np.cos(np.pi * lat * 2.0)) ** 0.6)
    for c0 in (0.20, 0.50, 0.80):  # seams that run back from the knuckles
        d = np.where(top & (al > 0.24) & (al < 0.72), np.abs(lat - c0 + 0.10 * (c0 - 0.5) * (1 - al)) * 0.066, 9)
        k.cut(d, 0.0009, 0.0005, 0.35).sew(d, al * 0.09, 0.0018, 0.0030, 0.0006, 0.45)
    bend = np.where(on & (b > 0.1), np.abs(s - 1.0), 9) * 0.03  # creases over the joints
    k.up(-0.0005 * np.exp(-(bend / 0.0016) ** 2)).up(-0.0004 * np.exp(-((bend - 0.0040) / 0.0014) ** 2))
    strap = np.abs(al - 0.03) * 0.09 - 0.0135
    k.patch(strap, 0.0020, "web", "#2c2c2c", across=lat * 0.06, along=lat * 0.06 + t.P[:, 1])
    k.patch(np.where(top, slab((lat - 0.60) * 0.062, (al - 0.03) * 0.09, 0.036, 0.022, 0.003), 9), 0.0016, "velcro", "#1f1f1f", sewn=0.002)
    w = np.abs(st.n_(t.P, 75, 701, 2))
    k.up(-0.0005 * np.exp(-(w / 0.12) ** 2) * palm)
    return k.worn(np.where(top, np.abs(pad), 9), 0.16, 0.003).dust(0.16).done()


def p_shirt(t, B):
    """A field shirt: shoulder seams, a large field of black loop on each arm under a pointed flap, black bands on the forearm, a double elbow, a cuff that closes with velcro."""
    x, y, z = t.Q.T
    arm, down, round_ = t.get("arm"), t.get("down"), t.get("round")
    neck = B["neck_01"][1]
    _, _, elbow, wrist = uniform.on_arm(t.Q[:2], B)
    sleeve = arm > 0.5
    k = Ink(t, PAL, "twill").creased(0.9, on=step(0.0, 0.05, np.abs(z - neck[2])))
    drop = neck[2] + 0.36 * (y - neck[1]) - z
    collar = -drop + 0.004
    for d, s in ((np.where(arm < 0.95, (arm - 0.50) * 0.10, 9), z + y), (collar, x + y)):
        k.seam(d, s, (0.0028, 0.0064))
    fr = (y < neck[1]) & (arm < 0.3)
    k.seam(np.where(fr & (drop < 0.20), np.abs(x) - 0.0085, 9), z, (0.0026,), deep=0.0006, roll=0.0)  # the zip itself is a piece of its own
    under = np.where(sleeve, np.abs(np.abs(round_) - 0.150), 9)
    k.cut(under, 0.0012, 0.0006, 0.35).sew(under, down, 0.0026)
    # the pocket on the upper arm, its black field and its flap
    d = np.where(sleeve, POCKET(down, round_), 9)
    k.seam(-d, down + round_, (0.0030, 0.0066), deep=0.0012, much=0.5)
    e = down - LID(round_)
    field = np.where(sleeve, np.maximum(slab(round_ + SLANT * (down - 0.160), down, 0.098, 0.190, 0.007, (0.0, 0.143)), -e - 0.002), 9)
    k.patch(field, 0.0012, "velcro", sewn=0.0030, along=down + round_)
    lid = np.where(d < 0.004, e, 9)
    k.seam(-lid, round_, (0.0032, 0.0070), deep=0.0022, roll=0.0011, much=0.65).up(0.0020 * (d < 0.004) * step(0.0005, -0.0015, e))
    k.dim(0.35 * step(0.006, 0.0, np.where((e > 0) & (d < 0), e, 9)))  # its shadow
    # a double elbow, and two black bands beyond it
    p = np.where(sleeve, slab(np.abs(round_) - 0.145, down, 0.150, 0.165, 0.022, (0, elbow + 0.004)), 9)
    k.seam(-p, down + round_, (0.0028, 0.0064), deep=0.0010)
    for at, lo, hi in ((elbow + 0.112, -0.060, 0.075), (elbow - 0.062, 0.030, 0.082)):
        q = np.where(sleeve, slab(round_, down, hi - lo, 0.030, 0.002, ((lo + hi) / 2, at)), 9)
        k.patch(q, 0.0016, "velcro", sewn=0.0024, along=round_ + down)
    along_ = np.where(sleeve & (down > elbow + 0.03) & (down < wrist - 0.075), np.abs(round_ - 0.048), 9)
    k.seam(along_, down, (0.0030, 0.0066), deep=0.0008)
    # the cuff
    q = np.where(sleeve, down - wrist + 0.066, 9)
    k.seam(q, round_, (0.0030, 0.0066), deep=0.0012)
    tab = np.where(sleeve, slab(round_, down - wrist + 0.036, 0.120, 0.034, 0.004, (0.012, 0)), 9)
    k.patch(tab, 0.0018, "velcro", sewn=0.0026, along=round_)
    k.patch(np.where(sleeve, slab(round_, down - wrist + 0.036, 0.044, 0.030, 0.006, (-0.036, 0)), 9), 0.0022, "twill", sewn=0.0028, along=round_ + down)
    for a_ in (-1, 1):
        k.tack(np.where(sleeve, round_, 9), down, (a_ * 0.053 + 0.005, 0.088), 0.012, 90).tack(np.where(sleeve, round_, 9), down, (a_ * 0.050 - 0.008, 0.240), 0.013, 45 * a_)
    salt = step(0.4, 1.3, st.n_(t.Q, 14, 711, 3))
    return k.dust(0.28 * salt + 0.06).done()


def p_trousers(t, B):
    """Combat trousers: a yoke at the hips, pockets with a deep flap on the thighs, dark padded knees, a black tab beside each shin."""
    x, y, z = t.P.T
    knee, hip = B["calf_l"][1][2], B["thigh_l"][1][2]
    u, r = uniform.on_leg(t.P, B)
    ax, front = np.abs(x), y < B["pelvis"][1][1] - 0.01
    fork = hip - 0.085
    k = Ink(t, PAL, "twill").creased()
    side = tailor.across(t, tailor.side_line(B))
    inner = np.where(z > fork, ax / np.sqrt(np.clip(1 - t.N[:, 0] ** 2, 0.05, 1)), 9)
    d = np.where(t.N[:, 0] * x > -0.02, CARGO(u, z, B), 9)
    pz = z - knee - 0.236
    out = d > 0.002
    for q in (np.where(out, side, 9), inner):
        k.seam(q, z)
    yoke = np.where(front & (z > fork - 0.03), (z - fork - 0.004 - 0.42 * ax - 1.2 * np.clip(ax - 0.12, 0, 1) ** 2) * 0.9, 9)
    back = np.where(~front & (z > fork + 0.06), z - hip - 0.030 + 0.16 * ax, 9)
    pocket = np.where(front & (ax > 0.085) & (yoke > 0), (ax - 0.100) * 0.8 + (z - hip - 0.040) * 0.75, 9)  # the slanted hip pocket
    above = np.where(out, z - knee - 0.112 + 0.010 * np.cos(u / 0.05), 9)
    under = np.where(np.abs(u) < 0.5, z - knee + 0.118 - 0.012 * np.cos(u / 0.05), 9)
    for q in (yoke, back, pocket, above, under):
        k.seam(q, u + x)
    fly = np.where(front & (z > fork + 0.03), np.abs(x - 0.026 + 1.4 * np.clip(fork + 0.065 - z, 0, 1)), 9)
    k.sew(fly, z, 0.0).sew(fly, z, 0.0050)
    # the knees: a dark panel of tough nylon with a pad pressed up in its middle
    v = z - knee + 0.006
    wide = 0.118 + 0.16 * v
    q = np.where(np.abs(u) < 0.11, slab(u * 0.118 / wide, v, 0.118, 0.190, 0.012), 9)
    k.patch(q, 0.0016, "nylon", PAL["knee"], sewn=0.0030, along=u + z)
    p = np.where(np.abs(u) < 0.11, slab(u * 0.118 / wide, v, 0.078, 0.142, 0.012), 9)
    k.up(0.0050 * step(0.0020, -0.0100, p)).cut(p, 0.0016, 0.0012, 0.45).sew(np.where(p > 0, p, 9), u + z, 0.0024)
    for w in (0.030, -0.030):
        k.cut(np.where(p < -0.003, np.abs(v - w), 9), 0.0018, 0.0020, 0.40)
    k.tint(PAL["pale"], 0.16 * step(-0.002, -0.012, p) * np.clip(0.4 + st.n_(t.P, 40, 712, 3), 0, 1))
    # a black tab on the outside of the shin
    tab = np.where(np.abs(u) < 0.5, slab(u, v, 0.052, 0.040, 0.003, (0.118, -0.118)), 9)
    k.patch(tab, 0.0018, "velcro", sewn=0.0026, along=u + z)
    # pockets on the thighs: a deep flap, two pleats, a hem all round
    k.seam(-d, u + z, deep=0.0012, much=0.5)
    low = pz < 0.040
    k.seam(np.where(d < 0, pz - 0.040, 9), u, (0.0034, 0.0072), deep=0.0022, roll=0.0011, much=0.65).up(0.0022 * (d < 0) * step(0.0395, 0.0415, pz))
    k.dim(0.30 * step(0.007, 0.0, np.where((d < 0) & low, 0.040 - pz, 9)))
    for c0 in (0.080, 0.136):
        e = np.where((d < -0.010) & low, u - c0 + 0.006 * np.sin(pz * 20), 9)
        k.cut(e, 0.0030, 0.0030, 0.62).sew(np.where(e > 0, e, 9), z, 0.0070)
    for s in (-1, 1):
        k.tack(np.where(d < 0.004, u, 9), pz, (0.108 + s * 0.071, 0.0365), 0.014, 90).tack(np.where(d < 0.004, u, 9), pz, (0.108 + s * 0.066, -0.101), 0.014, 45 * s)
        k.tack(np.where(d < 0.004, u, 9), pz, (0.108 + s * 0.028, -0.097), 0.012, 90)
    k.tack(np.where(front & (ax > 0.06), ax, 9), z, (0.108, hip + 0.033), 0.013, 45).tack(np.where(front, x, 9), z, (0.018, fork + 0.046), 0.013, 50)
    return k.dust(0.50 * step(0.34, 0.05, z) + 0.28 * step(0.02, -0.01, q) * 0.5 + 0.06).done()


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, G = pieces()
    return H, B, a.sheets(body=([p for p in G["body"] if p.name.startswith("shirt")], res), legs=([p for p in G["body"] if not p.name.startswith("shirt")], res), gear=(G["gear"], res), gloves=(G["gloves"], res // 2), mask=(G["mask"], res // 2), hat=(G["hat"], res))
