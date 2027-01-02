"""The American Sniper's game pieces and how each one is painted."""
import numpy as np
from scipy.spatial import cKDTree

import assemble as a
import carrier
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
from hunters.sniper import threads as th
from hunters.sniper.threads import Ink
from ink import slab
from skinpaint import step

# coyote brown gear over sand-coloured cloth, a grey-green pullover, black only where there is rubber, plastic or glass
PAL = dict(nylon="#9a8a6b", web="#a29274", velcro="#8f7e5a", thread="#beae8c", pale="#d3c5a4", dirt="#b09f7e", hard="#8c7d5f", dark="#2f3032", star=("#6f6044", "#c6b68f"), mag="#333437", buckle="#7a6c50",
           cloth="#bcad9a", jersey="#7b7a61", suede="#b5a184", suede_dark="#9c886b", gum="#a8937a", eyelet="#8d7e66", lace="#a8957a", glove="#7f684e", palm="#6b5640", cap="#8a7a56",
           woven=dict(velcro="felt"))
CAMO = ("#bdae9b", "#a5917b", "#85684a", "#cdc1b1")  # the ground, a mid tone, the brown spots, the palest spots
COVER = headgear.cover
LACES = (8, sc.TALL - 0.004)  # how often the laces cross, and how high they go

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
    k = Ink(t, {**PAL, "thread": "#8f7d5b"}, "twill")
    q = 0.00022  # the ink runs a little, so an edge is not a stair
    k.C = k.C / st.base(t, PAL["cloth"]) * np.mean([camo(u + a_, v + b_, seed) for a_, b_ in ((q, q / 2), (-q, -q / 2), (q / 2, -q), (-q / 2, q))], 0)
    return k.crumple(0.9)


def pieces():
    H, B = sc.stand()
    bx, _, bW = c.surface(H, 1)
    names = skel.weights()[1]
    shirt, trousers, boots, gloves = (where.load("sniper", k) for k in ("shirt", "trousers", "boots", "gloves"))
    trousers = {**trousers, "W": tailor.leg_weights(trousers, B, names)}
    # the pullover bunches up behind his belt: take out the folds that lie on one another
    k = step(sc.waist(B) + 0.16, sc.waist(B) + 0.10, shirt["x"][:, 2]) * (shirt["arm"] < 0.3)
    shirt = {**shirt, "x": shirt["x"] + (c.relax(shirt["x"], shirt["F"], 30, 0.6) - shirt["x"]) * k[:, None]}
    shirt["x"] = snug(shirt["x"], shirt["arm"] > 0.9, B)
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
    body = uniform.shirt_pieces(shirt, B, g, lambda t: p_shirt(t, B), lambda t: p_edge(t), 3250, PUFF, over=(waist - 0.006, 0), untied=0)
    straps = [(p.x, p.F) for p in g.out if p.name.startswith("shoulder strap")]
    x, F, al, q = tailor.collar(line, tailor.Under((whole, shirt["F"]), *straps), neck, wide=0.066, point=0.078, start=0.085, stand=0.030, lean=26, lift=0.0060)
    h = a.hi(x, F, al=al.astype(np.float32), q=q.astype(np.float32))
    y, T = a.lighter(x, F, 780)
    body.append(a.Piece("collar", y, T, h, np.zeros(len(T), int), p_collar, 1.1, W=soft(whole, shirt["W"], y)))
    g.front_zip(shirt["x"], shirt["F"], shirt["W"], line[0][2] - 0.004, line[0][2] - 0.075, PAL["jersey"], "jersey")

    # ---- the trousers
    x = tailor.legs_apart(trousers, B, names)
    F = trousers["F"]
    G = F[~sew.hidden(F, x[:, 2] > waist + 0.008)]
    G = G[~tucked(x, trousers["rest"], boots)[G].all(1)]
    x, G, W, rest = c.compact(x, G, trousers["W"], trousers["rest"])
    g.trousers = dict(x=x, F=G, W=W)
    g.__dict__.pop("_legs", None)
    g.knees()
    fastenings(g, shirt, lift, down, round_, B)
    legs = [uniform.trouser_pieces(x, G, W, rest, B, lambda t: p_trousers(t, B), 3150, lambda u, z: step(0.0, -0.004, CARGO(u, z, B)), 0.0080, middle=True)]
    legs += uniform.boot_pieces(boots, B, bx, bW, PAL, lambda t: p_boot(t, B, sc.TALL), uniform.lace_paint(PAL), *LACES, 0.9, 800, lugs=17, lip=0.0100, lace_r=0.0021, hooks=False)
    return H, B, dict(body=body, legs=legs, gear=g.out, gloves=[sew.glove(gloves, B, p_glove, 2400)], hat=headgear.pieces(H))


def snug(x, sleeve, B, free=0.052, more=0.018):
    """The sleeves sag below the forearms while the arms hang. Lifted to a rifle, such a bag of cloth would go through its magazine. So between the elbow and the cuff it keeps only a part of its slack.
    free = how far from the bone nothing changes, more = the most that it stands off beyond that."""
    x = np.array(x, float)
    for s in "lr":
        a_, b_ = B["lowerarm_" + s][1], B["hand_" + s][1]
        way = (b_ - a_) / np.linalg.norm(b_ - a_)
        t = (x - a_) @ way
        out = x - a_ - np.outer(t, way)
        r = np.maximum(np.linalg.norm(out, axis=1), 1e-9)
        k = sleeve & (x[:, 0] * a_[0] > 0) & (r > free - 0.008)
        edge = free - 0.008 * step(0.13, 0.20, t)  # snugger near the cuff
        less = np.where(r > edge, edge + more * (1 - 0.55 * step(0.13, 0.20, t)) * np.tanh((r - edge) / 0.030), r)
        share = step(0.030, 0.090, t) * step(0.330, 0.290, t) * k
        x += out * ((less / r - 1) * share)[:, None]
    return x


def tucked(x, rest, boots):
    """The ends of the trousers that are inside the boots: nobody sees them, and they would come through the leather. Cut off along a smooth line round each leg."""
    low = x[:, 2] < boots["x"][boots["kind"] == 0][:, 2].max() - 0.003
    q = field.upper(boots)
    d, i = cKDTree(q["x"]).query(x)
    out = ((x - q["x"][i]) * c.normals(q["x"], q["F"])[i]).sum(1)
    inside = low & (out < 0.0045)
    gone = np.zeros(len(x), bool)
    for s in (1, -1):
        me = rest[:, 0] * s > 0
        gone |= me & (rest[:, 2] < np.quantile(rest[me & inside][:, 2], 0.985))  # along one thread of the cloth, so what is left ends in a straight hem
    return gone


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
    e = np.where(q > 0.2, t.hem, 9)
    k.sew(e, al * 0.46 + q * 0.07, 0.0055, 0.0030, 0.0007, 0.45).up(0.0006 * step(0.0062, 0.0042, e))  # inside the stitches it is twice as thick
    return k.up(0.0008 * st.n_(t.P, 40, 881, 2)).fade(t.hem, 0.30, 0.0024).done()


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
    k.lap(-rag, z + y, 0.0008)
    # the short zip: open above, closed below the slider
    fr = (y < neck[1]) & (arm < 0.3) & (ax < 0.07)
    low = z < neck[2] - sc.OPEN[0] + 0.006
    e = np.where(fr & ~low & (t.hem < 0.0095), t.hem, 9)  # beside the opening: half of the teeth at the edge, then the tape
    k.zip(np.where(e < 9, e + 0.0002, 9), z, 0.0068, PAL["jersey"], teeth="#4a4a40")
    k.lap(np.where(sleeve, np.abs(round_) - 0.150, -9), down, 0.0006)
    # the slanted pocket on the upper arm, its flap, and the flag on it
    d = np.where(sleeve, POCKET(down, round_), 9)
    k.lap(d, down + round_, 0.0010)
    e = np.where(d < 0.0008, down - 0.150 + 0.16 * round_, 9)
    k.lap(e, round_, 0.0016, shadow=0.36)
    sl = round_ + SLANT * (down - 0.150)
    for s_ in (1, -1):  # where the flap and the pocket pull at the sleeve
        k.tack(np.where(sleeve, sl, 9), down, (s_ * 0.0490, 0.0905), 0.0090, 90).tack(np.where(sleeve, sl, 9), down, (s_ * 0.0485, 0.1620), 0.0080, 90)
    u, v = on_patch(round_, down).T
    k.patch(np.where(sleeve, slab(u, v, 0.098, 0.064, 0.003), 9), 0.0012, "velcro", "#9c8b68", sewn=0.0018)
    # the elbow patch and the cuff with its tab
    p = np.where(sleeve, slab(np.abs(round_) - 0.145, down, 0.140, 0.180, 0.030, (0, elbow + 0.010)), 9)
    k.lap(p, down + round_, 0.0009)
    k.lap(np.where(sleeve, wrist - 0.068 - down, -9), round_, 0.0010)
    tab = np.where(sleeve, slab(round_, down - wrist + 0.036, 0.074, 0.036, 0.008), 9)
    k.lap(tab, round_ + down, 0.0014, (0.0026,), shadow=0.32)
    k.tack(np.where(sleeve, round_, 9), down - wrist + 0.036, (-0.0330, 0.0), 0.0260, 90).slit(np.where(sleeve, round_, 9), down - wrist + 0.036, CUFF, 0.0170)
    k.sew(np.where(sleeve, np.abs(down - wrist + 0.006), 9), round_, 0.0)
    return k.fade(t.hem, 0.35, 0.0026).dust(0.06).done()


CUFF = (0.0235, 0.0)  # the button on the tab of a cuff: round the arm, and up and down from the middle of the tab
FLAPS = ((0.055, 0.0655), (0.161, 0.0655))  # the two buttons on the flap of a thigh pocket: round the leg, and above its middle
HIP = (0.092, -0.0035)  # the button of the pocket behind: across, and above the hip joint
WAY = np.float32([0.84, 0.5426])  # across the opening of a hand pocket, which slants outwards


def hand_pocket(ax, up):
    """Distance to the slanted opening of a hand pocket, and the way along it. up = metres above the hip joint."""
    p, q = ax - 0.102, up - 0.030
    return p * WAY[0] + q * WAY[1], q * WAY[0] - p * WAY[1]


def p_trousers(t, B):
    """Field trousers: a fly, slanted front pockets with zips, a yoke and one flap pocket behind, big pockets on the thighs, double knees, hems drawn in over the boots."""
    x, y, z = t.P.T
    knee, hip = B["calf_l"][1][2], B["thigh_l"][1][2]
    u, r = uniform.on_leg(t.P, B)
    ax, front = np.abs(x), y < B["pelvis"][1][1] - 0.01
    fork = hip - 0.085
    low = z < fork + 0.02
    across = np.abs(t.N[:, 0]) > 0.72
    k = cloth(t, np.where(low, u + np.sign(x) * 2, np.where(across, y + 7, x + 4)), z, 3)
    side = tailor.across(t, tailor.side_line(B))
    d = np.where(t.N[:, 0] * x > -0.02, CARGO(u, z, B), 9)
    k.lap(np.where(d > 0.002, side, -9), z, 0.0008)
    k.lap(np.where((z > fork) & ~front, x, -9), z, 0.0008)  # the seam behind
    inseam = np.where(low & (t.N[:, 0] * x < 0), side, 9)  # straight, unlike the edge of the panels in the light mesh
    k.cut(inseam, 0.0013, 0.0008, 0.40).sew(inseam, z, 0.0026).sew(inseam, z, 0.0074)
    # the fly: his left side lies over the right one, held by a bent double row of stitches
    f = np.where(front & (z > fork), x, 9)
    k.lap(np.where(f < 9, -f - 0.004, -9), z, 0.0017, (0.0030,), shadow=0.38)
    j = np.abs(f - 0.034 + 9.0 * np.clip(fork + 0.060 - z, 0, 1) ** 2 * (z < fork + 0.060) * 4)
    for q in (j, np.abs(j - 0.0052)):
        k.sew(np.where((f > -0.003) & (z > fork + 0.022), q, 9), z * 1.0 + f * (f < 9), 0.0)
    k.up(0.0007 * step(0.036, 0.030, f) * (f > -0.004))
    k.tack(f, z, (0.001, fork + 0.024), 0.0095, 68).tack(f, z, (0.030, fork + 0.056), 0.0090, 48)
    # the zips in the hand pockets
    a_, b_ = hand_pocket(ax, z - hip)
    on = front & (ax > 0.06) & (b_ > -0.080) & (b_ < 0.044)
    k.lap(np.where(front & (ax > 0.05) & (z > hip - 0.05) & (np.abs(b_ + 0.018) < 0.0645), np.abs(a_) * -1 + 0.0066, -9), b_, 0.0009, ())
    k.over(on & (np.abs(a_) < 0.0064), "web", "#a08f6e").weave(None, (on & (np.abs(a_) < 0.0064)).astype(np.float32)).up(-0.0010 * step(0.0066, 0.0056, np.where(on, np.abs(a_), 9)))  # the zip itself lies on this
    for e in (-0.0825, 0.0460):
        k.tack(np.where(front & (ax > 0.05), a_, 9), b_, (0.0, e), 0.0150)
    # behind: a yoke, and one pocket under a flap on his right
    yoke = np.where(~front & (z > fork + 0.06), hip + 0.046 - 0.10 * ax - z, -9)
    k.lap(yoke, u + x, 0.0008)
    lid = np.where(~front & (z > fork) & (x < 0), slab(ax, z, 0.128, 0.040, 0.006, (0.092, hip + 0.004)), 9)
    k.lap(lid, ax + z, 0.0018, (0.0028,), shadow=0.36)
    hx = np.where(~front & (x < 0), ax, 9)
    k.slit(hx, z - hip, HIP, 0.0180, 90)
    for s_ in (1, -1):
        k.tack(hx, z - hip, (0.092 + s_ * 0.0605, 0.0195), 0.0090, 90)
    # the double knee, round below, and a dart that gives the leg its bend
    patch = np.where(np.abs(u) < 0.125, np.maximum(np.abs(u) - 0.104, np.maximum(z - knee - 0.128, knee - 0.118 - z + 3.2 * u ** 2)), 9)
    k.lap(patch, u + z, 0.0010)
    dart = np.where(np.abs(u) > 0.104, z - knee - 0.010 + 0.10 * (np.abs(u) - 0.104), -9)
    k.lap(dart, u, 0.0006, (0.0024,))
    # the pocket on the thigh: a hem all round, two pleats, a flap with slanted ends and two buttons
    k.lap(d, u + z, 0.0012, shadow=0.32)
    pz = z - knee - 0.238
    w = np.where(d < 0.0005, pz - 0.048 + 0.06 * np.abs(u - 0.108), 9)
    for c0 in (0.078, 0.138):
        f = np.where((d < -0.004) & (w < 0), u - c0 + 0.004 * np.sin(z * 22), 9)
        k.cut(np.where(f > -0.001, f - 0.0016, 9), 0.0040, 0.0030, 0.45).lap(np.where(f < 9, f, 9), z, 0.0012, (0.0018,), shadow=0.38)
    k.lap(np.where(w < 9, -w, 9), u, 0.0022, (0.0028, 0.0084), shadow=0.42)
    uu = np.where(d < 0, u, 9)
    for q in FLAPS:
        k.slit(uu, pz, q, 0.0180, 90)
    for s_ in (1, -1):
        k.tack(uu, pz, (0.108 + s_ * 0.0810, 0.0990), 0.0100, 90).tack(uu, pz, (0.108 + s_ * 0.0800, 0.0380), 0.0090, 90).tack(uu, pz, (0.108 + s_ * 0.0790, -0.0990), 0.0090, 90)
    k.sew(t.hem, x + y, 0.0120).sew(t.hem, x + y, 0.0172)
    return k.dust(0.26 * step(0.34, 0.12, z) + 0.04).done()


def fastenings(g, shirt, lift, down, round_, B):
    """Buttons on the cuffs, the thigh pockets and the pocket behind, and the sliders of the zips in the hand pockets. Call it once the trousers are known."""
    q, hip, knee = g.trousers, B["thigh_l"][1][2], B["calf_l"][1][2]
    x, F, W = q["x"], q["F"], q["W"]
    u = uniform.on_leg(x, B)[0]
    front = x[:, 1] < B["pelvis"][1][1] - 0.01
    wrist = uniform.on_arm(shirt["rest"][:2], B)[3]
    out = np.sign(c.normals(x, F)[:, 0] * x[:, 0]) > 0
    x = uniform.raised(x, F, step(0.0, -0.004, CARGO(u, x[:, 2], B)), 0.0080)
    for s in (1, -1):
        me = x[:, 0] * s > 0
        at = np.where((me & out)[:, None], np.stack([u, x[:, 2] - knee - 0.238], 1), 9)
        for i, b in enumerate(FLAPS):
            g.add(th.button(f"flap button {s} {i}", *th.spot(x, F, W, at, b, (0, 0, 1)), PAL, lift=0.0004))
        a_, b_ = hand_pocket(np.abs(x[:, 0]), x[:, 2] - hip)
        at = np.where((me & front)[:, None], np.stack([a_, b_], 1), 9)
        # the zip is a strip of its own, so that its teeth are sharp
        spots = [th.spot(x, F, W, at, (0.0, b), (-s * WAY[1], 0, WAY[0])) for b in np.r_[np.linspace(0.030, -0.0800, 8), -0.0835]]
        rise = np.r_[np.full(len(spots) - 1, 0.0004), -0.0020]  # flat between its welts, and the end goes in under the cloth
        P, N = np.array([m.at + m.z * h for (m, _), h in zip(spots, rise)]), np.array([m.z for m, _ in spots])
        V = np.concatenate([w(np.zeros((1, 3))) for _, w in spots])
        tree = cKDTree(P)

        def teeth(t):
            return Ink(t, PAL, "web", "#a08f6e").zip(t.a * 0.0052, t.s, 0.0062, "#a08f6e", teeth="#75664a", shine=0.5, wide=0.0024, pitch=0.0023).weave(None, np.ones(len(t.P), np.float32)).done()
        g.add(mt.strip(f"pocket zip {s}", P, N, 0.0104, 0.0010, teeth, W=lambda y, tree=tree, V=V: V[tree.query(y)[1]], scale=2.2, parts=1))
        m, w = spots[3]
        m.at = m.at + m.z * 0.0040
        g.add(*th.slider(f"pocket {s}", m, w, PAL, 1.05, col="#4d473c", metal=0.5, long=0.0260))
        on = (shirt["arm"] > 0.9) & (shirt["x"][:, 0] * s > 0)
        at = np.where(on[:, None], np.stack([round_, down - wrist + 0.036], 1), 9)
        g.add(th.button(f"cuff button {s}", *th.spot(lift, shirt["F"], shirt["W"], at, CUFF, (0, 0, 1)), PAL, lift=0.0004))
    at = np.where((~front & (x[:, 0] < 0))[:, None], np.stack([np.abs(x[:, 0]), x[:, 2] - hip], 1), 9)
    g.add(th.button("hip button", *th.spot(x, F, W, at, HIP, (0, 0, 1)), PAL, lift=0.0004))


def p_boot(t, B, high):
    """Suede on the foot, round the laces and at the top, coarse nylon on the shaft in three padded bands, a cap over the toes, a counter round the heel, double stitches, eyelets."""
    k = Ink(t, {**PAL, "thread": "#9c8a69"}, "suede")
    x, y, z = t.P.T
    foot = B["foot_l"][1]
    ax, v = np.abs(x) - foot[0] - 0.004, y - foot[1]
    front = t.N[:, 1] < 0.35
    grow = lambda q, w=0.007: w * np.logaddexp(0, q / w)  # starts softly
    up = (z > 0.055) & (v > -0.108)
    face = np.where(up & front, np.abs(ax) - 0.030 - 0.006 * step(0.10, 0.06, z), 9)
    tongue = np.where(up & front, np.abs(ax) - 0.0105, 9)
    vamp = (z - 0.070 + 1.05 * grow(v + 0.006)) / 1.3  # from the laces back and down to the sole
    heel = (z - 0.104 + 1.05 * grow(0.046 - v)) / 1.3  # from behind forward and down to the sole
    strip = np.where((v > 0.02) & (z > 0.09), np.abs(np.abs(x) - foot[0]) - 0.0125, 9)
    top = high - 0.030 - z
    web = (np.minimum(np.minimum(vamp, heel), np.minimum(face, np.minimum(strip, top))) > 0) & (v > -0.075)
    k.over(web, "sailcloth")
    bands = np.min([np.abs(z - q) for q in (high - 0.062, high - 0.094, high - 0.126, high - 0.162)], 0)
    d = np.where(web, bands, 9)
    k.sew(d, x + y, 0.0, 0.0036).up(0.0030 * np.sqrt(np.clip(d / 0.016, 0, 1)) * web)
    way = x * 0.7 + y + z
    two = (0.0026, 0.0062)
    k.lap(np.where(strip < 9, strip, 9), z, 0.0010, two)
    k.lap(np.where(v > -0.075, vamp, -9), way, 0.0011, two)
    k.lap(heel, way, 0.0012, two)
    k.lap(face, z + y, 0.0011, two)
    k.lap(np.where(z > 0.06, top, 9), x + y, 0.0012, (0.0026,))
    k.lap(np.where(z > 0.022, (v + 0.120 - 6.3 * ax ** 2), 9), x, 0.0010, two)  # the cap over the toes
    k.up(-0.0016 * (tongue < 0)).dim(0.14 * (tongue < 0)).cut(tongue, 0.0018, 0.0012, 0.50)
    # eyelets, where the laces turn
    e = cKDTree(t.spots[0]).query(t.P, workers=4)[0].astype(np.float32)
    ring = step(0.0046, 0.0040, e)
    k.tint(PAL["eyelet"], 0.9 * ring).up(0.0009 * np.sqrt(np.clip(1 - ((e - 0.0031) / 0.0016) ** 2, 0, 1))).hole(e - 0.0017, 0.0012, 0.8).dim(0.22 * step(0.0060, 0.0046, e) * (1 - ring))
    k.m = np.maximum(k.m, 0.7 * ring * (e > 0.0017)).astype(np.float32)
    k.r = (k.r * (1 - ring) + 0.40 * ring).astype(np.float32)
    k.weave(None, ring)
    bend = np.exp(-((v + 0.072) / 0.022) ** 2) * step(0.03, 0.055, z)  # creases across the foot, where it bends with every step
    w = np.sin((v + 0.5 * ax ** 2 * 20 + 0.004 * st.n_(t.P, 40, 681, 2)) * 2 * np.pi / 0.0115)
    k.up(0.0010 * w * bend).dim(0.10 * np.clip(-w, 0, 1) * bend).fade(np.where(w * bend > 0.5, 0.0, 9), 0.12)
    k.tint(PAL["suede_dark"], 0.30 * step(0.3, 1.4, st.n_(t.P, 34, 691, 4, 0.6) + 0.5 * step(0.055, 0.035, z)))
    k.fade(np.where((v < -0.13) & (z < 0.07), 0.0, 9), 0.16)  # the toes get scuffed first
    return k.worn(t.hem, 0.3, 0.003).dust(0.45 * step(0.07, 0.03, z)).done()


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
    k.up(0.0005 * st.n_(t.P, 60, 821, 2))
    strap = np.where(top, np.maximum(np.abs(al - 0.06) * 0.09 - 0.0115, np.abs(lat - 0.5) * 0.07 - 0.032), 9)
    k.patch(strap, 0.0018, "hide", PAL["glove"], sewn=0.0022)
    k.cut(np.abs(al + 0.16) * 0.09, 0.0011, 0.0007, 0.36)
    return k.dust(0.12).done()


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    for shared in (carrier, uniform):  # the straps, the plates and the boots are made there, and get the same cloth and stitches
        shared.Ink = Ink
    H, B, G = pieces()
    return H, B, a.sheets(body=(G["body"], res), legs=(G["legs"], res), gear=(G["gear"], res), gloves=(G["gloves"], res // 2), hat=(G["hat"], res // 2))
