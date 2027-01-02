"""The Hired Gun's game pieces and how each one is painted."""
import numpy as np

import assemble as a
import carrier
import cloth as c
import headwear as hw
import mounts as mt
import sew
import skel
import tailor
import uniform
import where
from hunters.hiredgun import clothes as hc
from ink import Ink, slab
from skinpaint import step

# olive that has gone brown in the sun; only the tag on the pack and the soles are warm
PAL = dict(nylon="#514b3c", web="#605846", velcro="#4c4733", thread="#85795f", pale="#9a8e74", dirt="#8a7a5e", hard="#67624f", dark="#3b3c3e", helmet="#5f5747", cup="#6f6a58", strap="#5a5342", mask="#242527",
           star=("#3f3a2d", "#8a7d5c"), mag="#3d3e41", buckle="#35363a", tag="#d98238", zip="#45413a", teeth="#57534a", cloth="#5d5548", jersey="#8d8073", mesh="#6a6763", quilt="#53574a", suede="#b6926a", suede_dark="#93704c", gum="#a98350", eyelet="#8b8069", lace="#a98d66", glove="#5d5748", palm="#3c3b3a")
COVER, TUCK, CALM, MOVES = hw.cover, hw.tuck, hw.calm, ("mask",)


def head_pieces(H, pal, style):
    bx, _, bW = c.surface(H, 1)
    S, hat = hw.helmet(H, pal, style)
    rim = lambda az: np.degrees(hw.around(H, S.at(az, np.zeros(len(az))))[:, 1]) + 9
    lay, mask = hw.mask(H, lambda p: sew.nearest(bx, p, bW)[0], pal, 0.0 if style == "gun" else 0.0045, rim)
    cups, ear = hw.headset(H, S, pal)
    return mask, [*hat, *hw.glasses(H, lay, pal), *cups, *hw.straps(H, S, lay, pal, mask[0])]


POCKET = lambda down, round_: slab(round_ + 0.20 * (down - 0.140), down, 0.104, 0.160, 0.007, (0.002, 0.140))  # on the sleeve
CARGO = lambda u, z, B: slab(u, z, 0.158, 0.225, 0.010, (0.108, B["calf_l"][1][2] + 0.232))  # on the thigh


def pieces():
    H, B = hc.stand()
    bx, _, bW = c.surface(H, 1)
    names = skel.weights()[1]
    shirt, trousers, boots, gloves = (where.load("hiredgun", k) for k in ("shirt", "trousers", "boots", "gloves"))
    mask, hat = head_pieces(H, PAL, "gun")
    g = carrier.Rig(H, B, shirt, trousers, PAL)
    waist = B["pelvis"][1][2] + 0.046
    g.plates()
    g.shoulders()
    g.sides()
    g.magazines()
    g.radio()
    g.belt(waist)
    g.pouch("tall pouch", -0.205, 0.072, 0.126, 0.040, 0.012, 0.46)
    g.pouch("hip pouch", -0.335, 0.066, 0.105, 0.036, 0.002, 0.46)
    g.pouch("back pouch", 0.352, 0.074, 0.112, 0.036, 0.006, 0.0, (0.022, -0.026))
    g.pouch("side pouch", 0.255, 0.060, 0.078, 0.026, -0.006, 0.55)
    g.lanyard()
    g.pack()
    g.front_zip(shirt["x"], shirt["F"], shirt["W"], uniform.collar_top(B["neck_01"][1][1] - 0.055, B["neck_01"][1], 0.074) - 0.004, B["neck_01"][1][2] - 0.130, PAL["zip"])

    body = uniform.shirt_pieces(shirt, B, g, lambda t: p_shirt(t, B, g), lambda t: Ink(t, PAL, "twill").done(), 4300, lambda d, r: 1.7 * step(0.0005, -0.0035, POCKET(d, r)), over=(waist - 0.006, 0), gloves=gloves)
    W = tailor.leg_weights(trousers, B, names)
    x = tailor.legs_apart({**trousers, "W": W}, B, names)
    F = trousers["F"]
    G = F[~sew.hidden(F, x[:, 2] > waist + 0.008)]
    x, G, W, rest = c.compact(x, G, W, trousers["rest"])
    body.append(uniform.trouser_pieces(x, G, W, rest, B, lambda t: p_trousers(t, B), 4300, lambda u, z: step(0.0, -0.004, CARGO(u, z, B)), 0.0065))
    body += uniform.boot_pieces(boots, B, bx, bW, PAL, lambda t: uniform.desert_boot(t, B, PAL, 0.200), uniform.lace_paint(PAL), 3, 0.092)
    return H, B, dict(body=body, gear=g.out, gloves=glove_pieces(gloves, B), mask=mask, hat=hat)


def glove_pieces(q, B):
    """Full gloves with a hard guard over the knuckles."""
    names = skel.weights()[1]
    out = [sew.glove(q, B, p_glove, 2700)]
    for s in "lr":
        m = (q["x"][:, 0] > 0) == (s == "l")
        x, F, W = c.compact(q["x"], q["F"][m[q["F"]].all(1)], q["W"])
        i, k, hand = (B[f + s][1] for f in ("index_01_", "pinky_01_", "hand_"))
        mid = B["middle_01_" + s][1]
        al = mt.unit(mid - hand)
        out_ = np.cross(al, k - i)
        out_ = mt.unit(out_) * (1 if out_[0] * (1 if s == "l" else -1) > 0 else -1)
        m_ = mt.On(c.bvh(x, F), (i + k) / 2 - al * 0.006 + out_ * 0.02, out_, al, 0.06)
        w = np.linalg.norm(k - i) + 0.014
        flip = np.sign((k - i) @ m_.x)
        slope = (k - i) @ m_.y / np.linalg.norm(k - i) * flip
        ring = mt.round_off([(-w / 2, -0.0125), (-w * 0.2, -0.0150), (w * 0.2, -0.0150), (w / 2, -0.0125), (w / 2, 0.0095), (-w / 2, 0.0095)], 0.011, 3)
        ring[:, 1] += ring[:, 0] * slope
        bump = lambda u, v, w=w: 0.0026 * np.abs(np.cos(np.pi * (u / w * 3.6))) ** 0.7
        row = np.zeros(len(names))
        row[names.index("hand_" + s)] = 1
        out.append(mt.pad("knuckle guard " + s, m_, ring, [(0, -0.003), (0.0004, 0.0030), (0.0030, 0.0058)], p_guard, W=row, grid=0.0125, rise=bump, scale=1.3, fine=0.003))
    return out


def p_guard(t):
    return Ink(t, PAL, "polymer", "#2b2c2e", rough=0.40).worn(t.e, 0.25, 0.002).done()


def p_glove(t):
    """Olive stretch cloth and suede, dark synthetic palms, seams along the fingers, a strap with velcro at the wrist."""
    b = (t.N * t.get("back")).sum(1)
    lat, al = t.get("lat"), t.get("along")
    palm = step(-0.05, -0.30, b)
    k = Ink(t, PAL, "twill", PAL["glove"])
    k.over(palm, "hide", PAL["palm"], worn="#6a6864", wear=0.10)
    k.cut(np.where(al > 0.05, t.seam, 9), 0.0011, 0.0006, 0.45).sew(np.where(al > 0.05, t.seam, 9), t.P[:, 2] + 0.5 * t.P[:, 1], 0.0022, 0.0030, 0.0006, 0.5)
    top = b > 0.25
    frame = np.where(top, slab((lat - 0.5) * 0.066, (al - 0.93) * 0.09, 0.080, 0.036, 0.012), 9)
    k.patch(frame, 0.0008, "nylon", sewn=0.0022)
    for q in (1.28, 1.42, 1.56, 1.74, 1.90):  # padded bands over the finger joints
        k.cut(np.where(top, (al - q) * 0.09, 9), 0.0010, 0.0008, 0.35)
    k.up(0.0012 * top * (al > 1.25) * np.abs(np.sin((al - 1.28) / 0.14 * np.pi)))
    k.cut(np.where(top & (al < 0.72), al - 0.42 - 0.9 * (lat - 0.5) ** 2, 9) * 0.09, 0.0012, 0.0007, 0.4)
    strap = np.abs(al + 0.03) * 0.09 - 0.0125
    k.patch(strap, 0.0020, "web", across=lat * 0.06, along=lat * 0.06 + t.P[:, 1])
    k.patch(np.where(top, slab((lat - 0.62) * 0.062, (al + 0.03) * 0.09, 0.034, 0.021, 0.003), 9), 0.0014, "velcro", sewn=0.002)
    wrinkle = np.abs(st_n(t.P, 75, 701))
    k.up(-0.0005 * np.exp(-(wrinkle / 0.12) ** 2) * palm)
    return k.worn(np.where(top, np.abs(al - 1.06) * 0.03, 9), 0.15, 0.004).done()


def st_n(P, f, s):
    import stuff
    return stuff.n_(P, f, s, 2)


def p_shirt(t, B, g):
    """Stretch cloth on the body; tough cloth on the shoulders, the sleeves and the collar; knitted mesh on the elbows and under the arms."""
    x, y, z = t.Q.T
    arm, down, round_ = t.get("arm"), t.get("down"), t.get("round")
    neck, hips = B["neck_01"][1], B["pelvis"][1]
    _, _, elbow, wrist = uniform.on_arm(t.Q[:2], B)
    sleeve = arm > 0.45
    ax = np.abs(x)
    drop = neck[2] + 0.36 * (y - neck[1]) - z  # below the base of the collar
    collar = -drop - 0.004
    rag = np.where(arm > 0.85, 0.05, ax - 0.062 - 0.50 * np.clip(drop, 0, 1) - 0.25 * np.clip(drop - 0.12, 0, 1))  # the slanted seam from the collar to the armpit
    tough = (rag > 0) | (collar > 0)
    k = Ink(t, PAL, "jersey")
    k.over(tough, "twill")
    under = np.where(~tough & (arm < 0.6), np.maximum(np.abs(y - hips[1] - 0.012) - 0.045, np.abs(z - neck[2] + 0.30) - 0.11), 9)
    k.patch(under, 0.0, "netting", sewn=0.002, u=y, v=z)
    band = np.where(sleeve, np.abs(down - elbow - 0.004) - 0.046, 9)
    k.patch(band, -0.0004, "netting", sewn=0, u=round_ * 1.9, v=down * 1.9)
    k.seam(band, round_, (0.0028, 0.0066))
    for d, s in ((np.where(arm < 0.9, rag, 9), z), (collar, x + y)):
        k.seam(d, s)
    k.cut(np.where(sleeve & (band > 0) & (down > elbow), np.abs(round_ - 0.045), 9), 0.0012, 0.0006, 0.35).sew(np.where(sleeve & (band > 0) & (down > elbow), np.abs(round_ - 0.045), 9), down, 0.0028)
    # the pocket on the upper arm, with its flap
    d = np.where(sleeve, POCKET(down, round_), 9)
    k.patch(d, 0.0006, sewn=0.0028, along=down + round_).sew(-d, down + round_, 0.0066)
    flap = np.where(d < 0, np.abs(down - 0.108), 9)
    k.cut(flap, 0.0016, 0.0014, 0.55).sew(np.where(down < 0.108, flap, 9), round_, 0.0032).up(0.0012 * (d < 0) * step(0.1085, 0.1065, down))
    k.cut(np.where((d < -0.012) & (down > 0.110), np.abs(round_ + 0.20 * (down - 0.135) - 0.026), 9), 0.0016, 0.0012, 0.45)
    # the tab at the wrist
    cuff = np.where(sleeve, np.abs(down - wrist + 0.034) - 0.016, 9)
    k.cut(np.where(sleeve, down - wrist + 0.058, 9), 0.0012, 0.0006, 0.35)
    k.patch(np.where(np.abs(round_) < 0.070, cuff, 9), 0.0020, "twill", sewn=0.0026, along=round_)
    k.patch(np.where(sleeve, slab(round_, down - wrist + 0.034, 0.040, 0.027, 0.003, (0.026, 0)), 9), 0.0014, "velcro", sewn=0.0022)
    # the zip
    fr = (y < neck[1]) & (arm < 0.3) & (drop < 0.20) & (collar < 0.056)
    k.seam(np.where(fr, ax - 0.0085, 9), z, (0.0026,), deep=0.0006, roll=0.0)  # the zip itself is a piece of its own
    return k.dust(0.25 * step(0.3, 1.2, st_n(t.Q, 14, 711))).done()


def p_trousers(t, B):
    """Combat trousers: a yoke at the hips, pockets with pleats on the thighs, quilted knees, seams above and below them."""
    x, y, z = t.P.T
    knee, hip = B["calf_l"][1][2], B["thigh_l"][1][2]
    u, r = uniform.on_leg(t.P, B)
    ax, front = np.abs(x), y < B["pelvis"][1][1] - 0.01
    fork = hip - 0.085
    leg = z < fork + 0.05
    k = Ink(t, PAL, "twill")
    side = tailor.across(t, tailor.side_line(B))
    inner = np.where(z > fork, ax / np.sqrt(np.clip(1 - t.N[:, 0] ** 2, 0.05, 1)), 9)
    d = CARGO(u, z, B)
    d = np.where(t.N[:, 0] * x > -0.02, d, 9)
    pz = z - knee - 0.232
    out = d > 0.002
    for q in (np.where(out, side, 9), inner):
        k.seam(q, z)
    yoke = np.where(front & (z > fork - 0.03), (z - fork - 0.004 - 0.42 * ax - 1.2 * np.clip(ax - 0.12, 0, 1) ** 2) * 0.9, 9)
    back = np.where(~front & (z > fork + 0.06), z - hip - 0.030 + 0.16 * ax, 9)
    pocket = np.where(front & (ax > 0.085) & (yoke > 0), (ax - 0.100) * 0.8 + (z - hip - 0.040) * 0.75, 9)  # the slanted hip pocket
    above = np.where(out, z - knee - 0.108 + 0.010 * np.cos(u / 0.05), 9)
    under = np.where(np.abs(u) < 0.5, z - knee + 0.112 - 0.012 * np.cos(u / 0.05), 9)
    for q in (yoke, back, pocket, above, under, np.where(z < 0.14, z - 0.060, 9)):
        k.seam(q, u + x)
    fly = np.where(front & (z > fork + 0.03), np.abs(x - 0.026 + 1.4 * np.clip(fork + 0.065 - z, 0, 1)), 9)
    k.sew(fly, z, 0.0).sew(fly, z, 0.0050)
    # quilted knees
    q = slab(u - 0.004, z, 0.124, 0.172, 0.012, (0, knee - 0.018))
    k.patch(q, 0.0016, "nylon", PAL["quilt"], sewn=0.0030, along=u + z)
    rows = np.abs(np.mod((z - knee - 0.05 * u ** 2 * 20) / 0.0165, 1) - 0.5) * 0.0165
    inn = step(-0.006, -0.008, q)
    k.cut(np.where(inn > 0.5, 0.00825 - rows, 9), 0.0016, 0.0006, 0.35).up(0.0026 * inn * np.sqrt(np.clip(1 - (rows / 0.0083) ** 2, 0, 1)))
    # pockets on the thighs: a flap, two deep pleats, a hem all round
    k.seam(-d, u + z, deep=0.0012, much=0.5)
    low = pz < 0.066
    k.seam(np.where(d < 0, pz - 0.066, 9), u, (0.0034, 0.0072), deep=0.0018, roll=0.0009, much=0.6).up(0.0018 * (d < 0) * step(0.0655, 0.0675, pz))
    for c0 in (0.080, 0.136):
        e = np.where((d < -0.010) & low, u - c0 + 0.006 * np.sin(pz * 20), 9)
        k.cut(e, 0.0030, 0.0030, 0.62).sew(np.where(e > 0, e, 9), z, 0.0070)
    for s in (-1, 1):  # where the flap closes, a square of stitches shows; bars of thread at the corners
        e = np.where(d < 0, slab(u, pz, 0.030, 0.022, 0.001, (0.108 + s * 0.045, 0.084)), 9)
        k.sew(np.abs(e), u + pz, 0.0)
        k.tack(np.where(d < 0.004, u, 9), pz, (0.108 + s * 0.071, 0.0625), 0.014, 90).tack(np.where(d < 0.004, u, 9), pz, (0.108 + s * 0.066, -0.108), 0.014, 45 * s)
        k.tack(np.where(d < 0.004, u, 9), pz, (0.108 + s * 0.028, -0.104), 0.012, 90)
    k.tack(np.where(front & (ax > 0.06), ax, 9), z, (0.108, hip + 0.033), 0.013, 45).tack(np.where(front, x, 9), z, (0.018, fork + 0.046), 0.013, 50)
    return k.dust(0.35 * step(0.30, 0.05, z) + 0.05).done()


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, G = pieces()
    return H, B, a.sheets(body=([p for p in G["body"] if p.name.startswith("shirt")], res), legs=([p for p in G["body"] if not p.name.startswith("shirt")], res), gear=(G["gear"], res), gloves=(G["gloves"], res // 2), mask=(G["mask"], res // 2), hat=(G["hat"], res // 2))
