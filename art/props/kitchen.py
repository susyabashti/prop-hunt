"""Map 4: The rats' kitchen. 19 props, each ten times its real size, because players there are as small as rats."""
import math

import bmesh

from kit import materials as M
from kit.bits import scatter_ball
from kit.catalog import prop
from kit.prints import around, boxed, flat
from kit.shapes import (TAU, V, ball, beam, bolt, box, carve, curve, cyl, group, hoop, lathe, leaf, moved, part, plate,
                        ring, rng, rounded, tube)
from labels import path as label

MAP = "kitchen"
steel = M.steel


def folded(verts, faces, mat, bevel=.012, **kw):
    """A shape folded from card, given corner by corner."""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if bevel:
        bmesh.ops.bevel(bm, geom=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() > .2], offset=bevel, segments=2,
                        profile=.5, affect="EDGES", clamp_overlap=True)
    return part(bm, mat, axis_seams=True, raw=True, **kw)


def seam(r, z, h=.045, lip=.022):
    """The rolled rim of a tin."""
    return [(r - lip, z - h / 2, .008), (r + lip * .5, z - h / 2, .012), (r + lip * .5, z + h / 2, .014), (r - lip * 1.2, z + h / 2, .010)]


def ripple(g, S, base):
    """Paper that has been wet once and handled often."""
    n = g.noise(g.p, 2.6, 3.0, .6)
    return g.mix(base, g.tint(base, -.012, 1.12, .84), g.mul(g.step(.52, .72, n), .55))


def then(*patterns):
    def pattern(g, S, base):
        for f in patterns:
            base = f(g, S, base)
        return base
    return pattern


# ================================================================== large


@prop(MAP, 1, "soup-tin", "Tin of tomato soup", 170,
      "Ribbed steel with a paper label all the way round and a ring to pull.",
      "The label faces one way. Turn it to the room before you lock.", "cylinder", "metal", yaw=18, pitch=14)
def soup_tin():
    st, H, R = steel("#c3c5c8", rough=.26, brush=.35, tarnish=.18), 1.25, .485
    pr = [(0, .035), (R - .045, .035), (R - .035, .012, .01)] + seam(R, .024) + [(R - .012, .07)]
    for i in range(3):
        z = .085 + i * .022
        pr += [(R - .002, z), (R - .014, z + .011)]
    pr += [(R - .008, .16), (R - .008, H - .16)]
    for i in range(3):
        z = H - .145 + i * .022
        pr += [(R - .014, z), (R - .002, z + .011)]
    pr += [(R - .012, H - .07)] + seam(R, H - .024) + [(R - .05, H - .055, .012), (R - .085, H - .055), (R - .10, H - .043), (R - .115, H - .055),
                                                      (R - .19, H - .055), (R - .205, H - .047), (R - .22, H - .055), (0, H - .055)]
    lathe(rounded(pr, 2), st, seg=64)
    paper = M.paper("#f0e2c4", rough=.52, pattern=then(around(label("soup"), .13, H - .13), ripple))

    def crumple(v):
        a = math.atan2(v.y, v.x)
        k = 1 + .006 * math.sin(a * 5 + v.z * 7) * math.sin(v.z * 9 + a * 2) - .05 * math.exp(-(((a - .75) / .22) ** 2 + ((v.z - .36) / .13) ** 2))
        return V(v.x * k, v.y * k, v.z)
    rows = [(R - .014, .135)] + [(R + .001, .131 + (H - .262) * i / 12) for i in range(13)] + [(R - .014, H - .135)]
    lathe(rows, paper, seg=72, raw=True, bend=crumple)
    a = math.radians(98)  # where the label overlaps itself
    beam((math.cos(a) * (R + .003), math.sin(a) * (R + .003), .133), (math.cos(a) * (R + .003), math.sin(a) * (R + .003), H - .133), .03, .006,
         M.paper("#e9d9b6", rough=.6), up=(-math.sin(a), math.cos(a), 0), bevel=.002)
    # The ring to pull
    z = H - .046
    bolt((0, -.17, z), st, .036, h=.5, seg=16)
    moved(group(lambda: (hoop(.105, .016, st, (0, .10, .010), n=28, seg=8, flat=.7), box(.10, .15, .016, st, (0, -.045, .006), bevel=.006, seg=2))), (0, -.10, z + .012), (4, 0, 0))
    lathe([(0, .0), (.030, .0), (.034, .012), (.020, .020), (0, .021)], st, (0, -.17, z + .012), seg=14)


@prop(MAP, 1, "milk-carton", "Carton of milk", 165,
      "Folded card with a gable top, a cow looking out and a missing teapot on the side.",
      "Tall and flat-sided. Stand it in a corner of the worktop.", "box", "fabric", yaw=24, pitch=12)
def milk_carton():
    w, H = .47, 1.36
    card = dict(rough=.42)

    def belly(v):
        k = math.sin(math.pi * max(0, min(1, v.z / H + .5)))
        fx, fy = v.x / w, v.y / w
        return V(v.x + .020 * k * math.copysign(1 - fy * fy, v.x) * (abs(fx) > .9), v.y + .020 * k * math.copysign(1 - fx * fx, v.y) * (abs(fy) > .9), v.z)
    box(w * 2, w * 2, H, M.paper("#f4f1e8", pattern=boxed(label("milk"), w, w, -H / 2, H / 2), **card), (0, 0, H / 2), bevel=.016, seg=2, cuts=(6, 6, 8),
        bend=belly, raw=True, grain="z")
    z, zt, g = H - .008, 1.80, .30
    top = M.paper("#24549b", pattern=flat(label("milk_top"), .92, .42, (0, H + .20), both=True), **card)
    q = .014
    folded([(-w, -w, z), (w, -w, z), (w, w, z), (-w, w, z), (-w, -q, zt), (w, -q, zt), (w, q, zt), (-w, q, zt), (w - g, 0, zt - .10), (-w + g, 0, zt - .10)],
           [(0, 1, 5, 4), (2, 3, 7, 6), (1, 8, 5), (2, 6, 8), (1, 2, 8), (0, 4, 9), (3, 9, 7), (0, 9, 3), (5, 8, 6), (4, 7, 9), (4, 5, 6, 7), (3, 2, 1, 0)], top, .008)
    fin = M.paper("#f4f1e8", **card)
    box(w * 2, .040, .20, fin, (0, 0, zt + .085), bevel=.008, cuts=(8, 0, 2), bend=lambda v: V(v.x, v.y + .010 * math.sin(v.x * 5) * (v.z > 0), v.z))
    for dz in (.045, .125):
        box(w * 2 - .02, .046, .016, M.paper("#d5dcea", **card), (0, 0, zt + dz), bevel=.005)
    # A blue cap on the front slope
    s = math.degrees(math.atan2(zt - z, w))
    cap = M.smooth("#1f55a5", .32, coat=.3)
    moved(group(lambda: (lathe(rounded([(0, 0), (.165, 0), (.165, .022, .008), (.135, .032, .008), (.135, .05)]), M.smooth("#f3f1ea", .4), seg=32),
                         lathe(rounded([(.128, .036), (.134, .040), (.128, .135, .016), (.095, .140, .012), (.088, .128), (0, .128)]), cap, seg=48, flute=(24, .018)))),
          (.0, -w * .52, z + (zt - z) * .48), (90 - (90 - s), 0, 0))


@prop(MAP, 1, "teapot", "Blue teapot", 160,
      "Deep blue glaze over a round belly, with a painted band and a lid that never quite fits.",
      "Its spout points at whoever looks. Hunters know that it is wanted.", "box", "ceramic", yaw=-22, pitch=16, surface=dict(coat=.9))
def teapot():
    blue = M.glazed("#1f4f9e", pool=.7)

    def belly(z):
        t = (z - .52) / .50
        return .70 * math.sqrt(max(.0, 1 - abs(t) ** 2.25)) if abs(t) < 1 else 0

    def band(g, S, base):
        """A cream band with a row of painted flowers, and thin gold lines."""
        x, y, z = g.split(g.p)
        a = g.mul(g.angle(y, x), 13 / TAU)
        u, v = g.mul(g.sub(g.frac(a), .5), TAU * .70 / 13), g.sub(z, .53)
        col = g.mix(base, "#f3e7c9", g.step(.112, .106, g.absolute(v)))
        col = g.mix(col, "#dca13a", g.mul(g.step(.132, .128, g.absolute(v)), g.step(.114, .118, g.absolute(v))))
        r, t = g.length(u, v), g.angle(v, u)
        petals = g.step(.004, -.004, g.sub(r, g.mul(.062, g.add(.72, g.mul(.28, g.sin(g.mul(t, 5.0)))))))
        col = g.mix(col, "#c5392d", petals)
        col = g.mix(col, "#f2bd3c", g.step(.021, .016, r))
        u2 = g.mul(g.sub(g.frac(g.add(a, .5)), .5), TAU * .70 / 13)
        lf = g.length(g.mul(g.sub(g.absolute(u2), .030), 1.0), g.mul(v, 2.1))
        return g.mix(col, "#2f7a46", g.step(.034, .029, lf))
    pr = [(0, .035), (.30, .035), (.33, .0, .02), (.40, .0, .02), (.415, .05)]
    pr += [(max(.42, belly(z)), z) for z in [.075 + i * .0355 for i in range(25)]] + [(.40, .985), (.385, 1.02, .012), (.35, 1.02, .01), (.34, .95), (0, .93)]
    lathe(rounded(pr, 3), M.glazed("#1f4f9e", pool=.7, pattern=band), seg=64, raw=True)
    # The lid sits a little askew
    lid = [(0, -.015), (.33, -.015), (.335, .015), (.385, .02, .01), (.39, .045, .012), (.34, .085), (.24, .135), (.12, .165), (.055, .175), (.05, .20), (.075, .225),
           (.105, .27), (.10, .325), (.06, .36), (0, .37)]
    moved(group(lambda: lathe(rounded(lid[:6]) + curve(lid[6:], 3), blue, seg=48)), (.012, .0, 1.015), (1.5, -2.5, 20))
    ring(.386, .012, .012, M.glazed("#dca13a", pool=.3), (0, 0, 1.0), seg=48)
    tube([(.52, 0, .28), (.74, 0, .40), (.86, 0, .60), (.93, 0, .82), (1.08, 0, 1.00)], .105, blue, smooth=5, radii=[1.65, 1.25, .92, .74, .72], seg=16, caps=False)
    moved(group(lambda: (hoop(.075, .018, blue, n=24, seg=8), cyl(.068, .01, M.smooth("#0c1220", .7), (0, 0, -.012), bevel=.001, seg=20))), (1.083, 0, 1.004), (0, 41, 0))
    tube([(-.60, 0, .86), (-.80, 0, .985), (-1.02, 0, .90), (-1.06, 0, .62), (-.92, 0, .36), (-.66, 0, .27)], .066, blue, smooth=5, radii=[1.35, 1.0, .95, .95, .9, 1.25], flat=1.25, seg=14)
    ball(.05, blue, (-.90, 0, 1.0), scale=(1.5, 1.1, .8), sub=2)


@prop(MAP, 1, "biscuit-tin", "Tin of butter biscuits", 180,
      "A wide printed tin with a desert sunset on its lid and a few honest scratches.",
      "Low and wide. Everybody checks it for biscuits, nobody for you.", "cylinder", "metal", yaw=20, pitch=26, surface=dict(coat=.3))
def biscuit_tin():
    gold = M.brass("#d9a441", rough=.24, tarnish=.3)
    R, H, L = .925, .58, .27
    side = M.enamel("#b02a20", rough=.27, chips=.24, under="steel", pattern=around(label("biscuits_side"), .055, H))
    lathe(rounded([(0, .03), (R - .06, .03), (R - .045, 0, .012), (R, 0, .02), (R, .045, .01), (R - .012, .055), (R - .012, H), (R - .06, H), (R - .06, .3), (0, .3)], 3), side, seg=84, raw=True)
    lid = M.enamel("#b02a20", rough=.25, chips=.26, under="steel", pattern=then(around(label("biscuits_side"), H - .03 + .02, H + L - .045),
                   lambda g, S, b: g.mix(b, flat(label("biscuits_lid"), 1.80, 1.80, axes="xy")(g, S, b), g.step(H + L - .036, H + L - .030, g.split(g.p)[2]))))
    z = H + L
    lathe(rounded([(R - .02, H - .02), (R + .018, H - .02, .008), (R + .018, H + .012, .008), (R + .008, H + .02), (R + .008, z - .03, .034), (R - .055, z, .02), (R - .075, z - .018, .012),
                   (R - .11, z - .018), (R - .13, z - .004, .012), (.62, z + .004), (.60, z + .016, .01), (.50, z + .020), (0, z + .026)], 3), lid, seg=84, raw=True)
    hoop(R + .016, .012, gold, (0, 0, H - .02), n=84, seg=8)
    hoop(R + .002, .011, gold, (0, 0, z - .012), n=84, seg=8)


@prop(MAP, 1, "egg-box", "Box of six eggs", 150,
      "Grey moulded pulp with rounded cups, a tab in front and a hen on the label.",
      "It has cups below and domes above, and the front tab gives your facing away.", "box", "fabric", yaw=24, pitch=24)
def egg_box():
    def felt(g, S):
        n, f = g.noise(g.p, 3.2, 4.0, .6), g.noise(g.p, 46.0, 3.0, .7)
        bits = g.step(.70, .76, g.noise(g.p, 24.0, 2.0, .5))
        c = g.mix(g.mix("#8f8a80", "#b3ada0", g.step(.3, .7, n)), "#c9c3b4", g.mul(g.step(.45, .75, f), .5))
        c = g.mix(c, "#6a7a92", g.mul(bits, .55))
        return dict(color=c, rough=.95, height=g.add(g.mul(f, .55), g.mul(n, .5)), bump=1.0, edge="#cfc8b8", edge_amount=.6, crease="#5a5148")
    pulp = M.custom(felt)
    P = [(x, y) for x in (-.50, 0, .50) for y in (-.25, .25)]

    def humps(v, up, k, soft):
        return sum(math.exp(-(((v.x - x) / soft) ** 4 + ((v.y - y) / soft) ** 4)) for x, y in P) * k * up
    # Cups below
    for x, y in P:
        lathe(rounded([(0, .025), (.10, .025), (.12, 0, .02), (.165, 0, .03), (.215, .30, .03), (.24, .33), (0, .33)], 3), pulp, (x, y, 0), seg=8, rot=(0, 0, 22.5), centre_grain=True)
    box(1.40, .90, .12, pulp, (0, 0, .24), bevel=.03, seg=2)
    box(1.62, 1.10, .05, pulp, (0, 0, .345), bevel=.022, seg=3)
    # The lid, with a dome over every egg

    def dome(v):
        z = v.z + .15
        return V(v.x * (1 - .10 * (z / .3)), v.y * (1 - .14 * (z / .3)), v.z + (humps(V(v.x, v.y, 0), 1, .050, .20) if v.z > .1 else 0))
    box(1.56, 1.03, .30, pulp, (0, 0, .53), bevel=.09, seg=4, cuts=(23, 15, 2), bend=dome)
    box(1.61, 1.09, .045, pulp, (0, 0, .392), bevel=.02, seg=3)
    for x in (-.52, .52):  # stiffening folds
        for s in (-1, 1):
            beam((x, s * .535, .41), (x * .95, s * .468, .64), .15, .035, pulp, up=(0, s, 0), bevel=.014)
    box(.34, .05, .17, pulp, (0, -.556, .36), (6, 0, 0), bevel=.02, seg=3)  # tab
    box(.15, .035, .055, pulp, (0, -.585, .375), (6, 0, 0), bevel=.014)
    for x in (-.4, .4):
        tube([(x - .13, .55, .37), (x + .13, .55, .37)], .022, pulp)
    ob = box(1.00, .50, .008, M.paper("#f3ead2", rough=.6, pattern=then(flat(label("eggs"), 1.0, .50, axes="xy"), ripple)), bevel=.002, raw=True, grain="z", cuts=(24, 12, 0),
             bend=lambda v: V(v.x, v.y, v.z + humps(v, 1, .050, .21)))
    moved([ob], (0, 0, .686), (0, 0, 1.2))


@prop(MAP, 1, "tea-caddy", "Tea caddy", 175,
      "Green enamel with gold lines, desert roses and a hinged lid.",
      "Square and solid. The knob on top is the first thing a Hunter sees.", "box", "metal", yaw=28, pitch=16, surface=dict(coat=.4))
def tea_caddy():
    w, H = .49, 1.02
    gold = M.brass("#d9a441", rough=.24, tarnish=.35)
    green = M.enamel("#1d5a41", rough=.22, chips=.2, under="steel", pattern=boxed(label("tea"), w, w, -H / 2 + .02, H / 2 - .02))
    box(w * 2, w * 2, H, green, (0, 0, H / 2 + .04), bevel=.045, seg=4, raw=True, grain="z")
    box(w * 2 + .045, w * 2 + .045, .06, gold, (0, 0, .04), bevel=.018, seg=3)
    for x in (-1, 1):
        for y in (-1, 1):
            ball(.055, gold, (x * .42, y * .42, .035), scale=(1, 1, .75), sub=2)
    z = H + .04
    plain = M.enamel("#1d5a41", rough=.22, chips=.3, under="steel")
    box(w * 2 + .05, w * 2 + .05, .035, gold, (0, 0, z), bevel=.012, seg=3)
    box(w * 2 + .02, w * 2 + .02, .13, plain, (0, 0, z + .075), bevel=.03, seg=3)
    box(w * 2 - .02, w * 2 - .02, .17, plain, (0, 0, z + .20), bevel=.05, seg=5, taper=(.62, .62))
    for s in (-1, 1):
        for t in (-1, 1):  # gold cords along the lid's corners
            tube([(s * .465, t * .465, z + .13), (s * .30, t * .30, z + .272)], .013, gold)
    box(.60, .60, .018, gold, (0, 0, z + .288), bevel=.007)
    lathe(rounded([(0, 0), (.085, 0), (.085, .012, .005), (.035, .028, .01), (.032, .052), (.072, .082, .02), (.078, .118, .025), (.045, .155, .02), (0, .16)], 3), gold, (0, 0, z + .294), seg=28)
    for x in (-.28, .28):  # hinges behind
        tube([(x - .075, w + .022, z), (x + .075, w + .022, z)], .024, gold)
    box(.15, .022, .15, gold, (0, -w - .020, z + .005), bevel=.008, seg=2)  # catch
    lathe([(0, .0), (.030, .0), (.034, .014), (.022, .026), (0, .028)], gold, (0, -w - .030, z - .025), (90, 0, 0), seg=16)


# ================================================================== medium


@prop(MAP, 2, "mug", "Striped mug", 110,
      "White glaze with two blue bands, half full of tea, with the bag still in.",
      "The string of the tea bag swings for a moment after you lock.", "box", "ceramic", yaw=-26, pitch=22, surface=dict(coat=.9))
def mug():
    def bands(g, S, base):
        x, y, z = g.split(g.p)
        m = g.most(g.mul(g.step(.215, .221, z), g.step(.335, .329, z)), g.mul(g.step(.62, .626, z), g.step(.74, .734, z)))
        thin = g.most(g.step(.008, .005, g.absolute(g.sub(z, .365))), g.step(.008, .005, g.absolute(g.sub(z, .59))))
        return g.mix(base, "#1f55a5", g.mul(g.most(m, thin), g.step(.400, .406, g.length(x, y))))
    glaze = M.glazed("#efeadd", pool=.45, pattern=bands)
    lathe(rounded([(0, .03), (.30, .03), (.315, 0, .012), (.365, 0, .02), (.415, .055, .04), (.43, .20), (.43, .90), (.425, .945, .02), (.392, .945, .02), (.385, .86), (.38, .12, .06), (0, .10)], 4), glaze, seg=56, raw=True)
    tube([(.40, 0, .775), (.60, 0, .80), (.725, 0, .66), (.715, 0, .42), (.60, 0, .265), (.40, 0, .235)], .058, M.glazed("#efeadd", pool=.45), smooth=5, radii=[1.3, 1, .95, .95, 1, 1.3], flat=1.35, seg=14)

    def brew(g, S):
        x, y, z = g.split(g.p)
        r = g.length(x, y)
        n = g.noise(g.p, 5.0, 3.0)
        c = g.mix("#6e2c0c", "#9c4a16", g.step(.20, .37, r))
        return dict(color=g.mix(c, "#c98548", g.mul(g.step(.55, .72, n), .35)), rough=.06, height=n, bump=.1, crease_amount=.2)
    lathe(rounded([(0, .66), (.383, .66), (.386, .668), (0, .664)]), M.custom(brew), seg=40, raw=True)
    tube([(-.26, -.12, .655), (-.33, -.155, .80), (-.374, -.178, .935), (-.392, -.187, .962), (-.424, -.201, .945), (-.445, -.212, .84), (-.447, -.213, .60)], .0065, M.fibre("#eee6d2"), smooth=4, seg=6)
    tag = M.paper("#c23a2b", rough=.6, pattern=lambda g, S, b: g.mix(b, "#f4e8cb", g.step(.052, .046, g.length(g.split(g.p)[0], g.split(g.p)[2]))))
    moved([box(.17, .010, .20, tag, bevel=.003, raw=True, grain="z")], (-.460, -.219, .505), (0, 4, -64.5))


@prop(MAP, 2, "jam-jar", "Jar of strawberry jam", 105,
      "Eight-sided glass, dark red jam with whole berries, and a checked lid.",
      "Glass looks clear from far off. The jam does not.", "cylinder", "glass", yaw=20, pitch=16)
def jam_jar():
    H = .80
    oct_ = dict(seg=48)

    def eight(v, k=.055):
        a = math.atan2(v.y, v.x)
        t = (a % (TAU / 8)) - TAU / 16
        f = min(1.0, math.cos(TAU / 16) / math.cos(t) + .012)
        s = max(0, min(1, (v.z - .03) / .06)) * max(0, min(1, (.66 - v.z) / .08))
        q = 1 - (1 - f) * s
        return V(v.x * q, v.y * q, v.z)
    lathe(rounded([(0, .022), (.27, .022), (.30, 0, .015), (.345, .0, .03), (.38, .05, .03), (.38, .62, .05), (.30, .73, .05), (.295, H, .0), (.268, H), (.268, .72, .04), (.352, .60, .05), (.352, .07, .04), (0, .055)], 3),
          M.glass("#e4f1ea", rough=.04), bend=eight, **oct_)

    def fruit(g, S):
        n, b = g.noise(g.p, 4.0, 3.0), g.cells(g.p, 5.0, "SMOOTH_F1", .4)
        seeds = g.step(.13, .09, g.cells(g.p, 26.0, "F1"))
        c = g.mix("#860a1c", "#cc1f38", g.step(.25, .6, g.inv(b)))
        c = g.mix(c, "#e2485a", g.mul(g.step(.55, .75, n), .5))
        return dict(color=g.mix(c, "#e2a95a", g.mul(seeds, .75)), rough=.18, height=g.inv(b), bump=1.4, crease_amount=.35)
    lathe(rounded([(0, .062), (.30, .062), (.343, .10, .04), (.343, .585, .05), (.262, .70, .02), (0, .715)], 3), M.custom(fruit), bend=eight, **oct_)
    moved([lathe([(.372, .085), (.387, .088), (.387, .30), (.387, .512), (.372, .515)], M.paper("#fbf2dc", rough=.55, pattern=then(around(label("jam"), .06, .54, turn=90), ripple)), raw=True, seg=48,
                 bend=lambda v: eight(v) * 1.0 if False else V(*[c * k for c, k in zip(eight(v), (1.004, 1.004, 1))]))], (0, 0, 0))
    lid = M.enamel("#c62f3a", rough=.3, chips=.16, under="steel", pattern=flat(label("gingham"), .70, .70, axes="xy"))
    lathe(rounded([(.30, H - .075), (.338, H - .075, .008), (.345, H - .05, .01), (.338, H - .03), (.338, H + .085, .03), (.29, H + .092, .01), (.27, H + .083, .01), (0, H + .088)], 3), lid, seg=72, raw=True, flute=(36, .006))


@prop(MAP, 2, "salt-shaker", "Salt shaker", 100,
      "Fluted white china with blue letters and a steel cap full of holes.",
      "Slim and tall. Stand near the hob, where salt belongs.", "cylinder", "ceramic", yaw=20, pitch=16, surface=dict(coat=.7))
def salt_shaker():
    glaze = M.glazed("#f0ece0", pool=.5, pattern=around(label("salt"), .10, .60, turn=90))
    pr = [(0, .02), (.21, .02), (.225, 0, .01), (.265, 0, .02), (.285, .035, .02), (.278, .09), (.255, .22), (.228, .42), (.205, .60), (.198, .70, .01), (.185, .72), (0, .72)]
    lathe(rounded(pr, 3), glaze, seg=72, raw=True, flute=(12, .014))
    st = steel("#c4c6c9", rough=.2, brush=.3, tarnish=.2)
    lathe(rounded([(.19, .672), (.222, .672, .008), (.226, .70, .008), (.216, .712), (.216, .80, .015), (.232, .815, .012), (.232, .838, .012), (.214, .85), (.196, .92, .03), (.13, .985, .04), (0, 1.0)], 4), st, seg=48)
    hole = M.smooth("#15130f", .8)
    for n, a0, r, z in ((1, 0, 0, .998), (6, 0, .075, .9905), (9, .2, .135, .968)):
        for i in range(n):
            a = TAU * i / n + a0
            d = V(math.cos(a) * r, math.sin(a) * r, z)
            t = 0 if r == 0 else (9 if r < .1 else 33)
            lathe([(0, .004), (.0135, .004), (.017, -.004)], hole, d, (0, t, math.degrees(a)), seg=10)
    for i in range(22):  # grains that missed the plate
        a, z = rng().uniform(0, TAU), rng().choice((.853, .842))
        box(.011, .011, .009, M.smooth("#ffffff", .4), (math.cos(a) * .219, math.sin(a) * .219, z), (0, 0, rng().uniform(0, 90)), bevel=.002, seg=1)


@prop(MAP, 2, "drink-can", "Can of orange pop", 100,
      "Bright printed metal with a dented side, a steel top and a tab.",
      "Loud colours. Hide it among other loud things.", "cylinder", "metal", yaw=16, pitch=16, surface=dict(coat=.35))
def drink_can():
    st = steel("#c6c8cb", rough=.2, brush=.35, tarnish=.08)
    H = 1.22

    def dent(v):
        a = math.atan2(v.y, v.x)
        k = 1 - .13 * math.exp(-(((a - .55) / .42) ** 2 + ((v.z - .74) / .085) ** 2)) - .03 * math.exp(-(((a + 2.6) / .3) ** 2 + ((v.z - .4) / .1) ** 2))
        return V(v.x * k, v.y * k, v.z)
    lathe(rounded([(0, .055), (.19, .035), (.225, 0, .012), (.250, 0, .015), (.30, .075, .03), (.33, .10, .02)], 3), st, seg=56)
    wall = [(.328, .098), (.333, .12)] + [(.333, .12 + .94 * i / 26) for i in range(1, 27)] + [(.326, 1.085)]
    lathe(wall, M.enamel("#e8741c", rough=.24, chips=.10, under="steel", pattern=around(label("pop"), .10, 1.075, turn=90)), seg=64, raw=True, bend=dent)
    lathe(rounded([(.327, 1.083), (.285, 1.165, .02), (.272, 1.175), (.283, 1.19, .008), (.283, H, .012), (.262, H, .008), (.252, 1.165, .012), (.235, 1.165, .008), (.228, 1.182, .008), (0, 1.182)], 3), st, seg=56)
    z = 1.186
    # The mouth: scored metal that is pressed in, so nobody has drunk from it yet
    moved(group(lambda: (hoop(.085, .006, st, (0, -.115, 0), n=26, seg=6), )), (0, 0, z), (0, 0, 0), (1, .92, 1))
    bolt((0, 0, z), st, .030, h=.5, seg=14)
    tab = group(lambda: (plate([(.068 * math.cos(a) * (1 if math.sin(a) > 0 else .82), .062 + .115 * math.sin(a)) for a in [TAU * i / 26 for i in range(26)]], .012, st, bevel=.004),
                         hoop(.040, .010, st, (0, .105, .004), n=20, seg=6)))
    moved(tab, (0, -.03, z + .020), (3, 0, 0))


@prop(MAP, 2, "yoghurt-pot", "Pot of strawberry yoghurt", 100,
      "White plastic with printed berries and a foil lid that curls up at the tab.",
      "Light and pale, at home in the fridge and nowhere else.", "cylinder", "rubber", yaw=22, pitch=20)
def yoghurt_pot():
    white = M.smooth("#f4f0e8", .34, coat=.2, sss=.05, pattern=around(label("yoghurt"), .07, .70, turn=90))
    lathe(rounded([(0, .035), (.235, .035), (.25, 0, .012), (.268, 0, .012), (.275, .05, .01), (.268, .062), (.350, .70), (.345, .715), (.352, .73), (.383, .735, .008), (.383, .762, .008), (0, .762)], 3), white, seg=60, raw=True)
    foil = steel("#c9c9c9", rough=.30, brush=.0, tarnish=0)

    def curl(v):
        r = math.hypot(v.x, v.y)
        a = math.atan2(v.y, v.x)
        d = max(0, -v.y - .33)
        lift = max(0, (-v.y + v.x * .25) - .24) ** 1.7 * 1.6
        return V(v.x, v.y + lift * .25, v.z + lift + .006 * math.sin(a * 26) * (r > .33) + .004 * math.sin(v.x * 21) * math.cos(v.y * 17))
    outline = []
    for i in range(72):
        a = TAU * i / 72
        r = .388
        d = abs((a - 1.5 * math.pi))
        r += .15 * math.exp(-(d / .20) ** 4)
        outline.append((r * math.cos(a), r * math.sin(a)))
    bm = bmesh.new()
    rings = [[bm.verts.new((x * k, y * k, 0)) for x, y in outline] for k in (1, .93, .84, .72, .55, .3)]
    for A, B in zip(rings, rings[1:]):
        for i in range(72):
            j = (i + 1) % 72
            bm.faces.new((A[i], A[j], B[j], B[i]))
    bm.faces.new(rings[-1])
    low = bmesh.ops.duplicate(bm, geom=bm.faces[:])
    down = [e for e in low["geom"] if isinstance(e, bmesh.types.BMVert)]
    for v in down:
        v.co.z = -.008
    edge = low["vert_map"]
    for i in range(72):
        j = (i + 1) % 72
        a, b = rings[0][i], rings[0][j]
        bm.faces.new((b, a, edge[a], edge[b]))
    part(bm, M.steel("#cfcfcf", rough=.32, brush=0, tarnish=0) if False else M.custom(_foil), (0, 0, .772), bend=curl, raw=True, axis_seams=True)


def _foil(g, S):
    x, y, z = g.split(g.p)
    n = g.noise(g.p, 9.0, 3.0, .6, .8)
    c = flat(label("yoghurt_lid"), .74, .74, axes="xy")(g, S, "#cfcdca")
    under = g.step(-.003, -.005, z)
    print_ = g.mul(g.inv(under), g.step(.372, .366, g.length(x, y)))
    return dict(color=g.mix("#cfcdca", c, print_), rough=g.fmix(.30, .36, print_), metal=g.fmix(.95, .35, print_), height=n, bump=.6, crease_amount=.4, gradient=0)


@prop(MAP, 2, "dish-sponge", "Dish sponge", 105,
      "Yellow foam with big pores and a scratchy green side, still a little wet.",
      "The softest thing in the sink. Hits on it make no sound at all.", "box", "fabric", yaw=30, pitch=26)
def dish_sponge():
    def foam(g, S):
        a, b = g.cells(g.p, 9.0, "F1"), g.cells(g.p, 23.0, "F1")
        big = g.mul(g.step(.34, .24, a), g.step(.42, .55, g.noise(g.p, 4.0, 1.0)))
        small = g.step(.40, .25, b)
        n = g.noise(g.p, 2.6, 3.0)
        c = g.mix(g.mix("#d9a821", "#f0ca43", g.step(.3, .7, n)), "#8f6410", g.clamp(g.add(g.mul(big, .85), g.mul(small, .42))))
        return dict(color=c, rough=.9, height=g.inv(g.add(g.mul(big, 1.0), g.mul(small, .45))), bump=1.7, edge="#f7dd7a", edge_amount=.6, crease="#7a5320")

    def scour(g, S):
        f, k = g.noise(g.p, 60.0, 4.0, .75, 1.5), g.noise(g.p, 5.0, 2.0)
        c = g.mix(g.mix("#163f2b", "#2c7a4c", g.step(.35, .65, f)), "#7fae7a", g.mul(g.step(.62, .8, k), .35))
        return dict(color=c, rough=.92, height=f, bump=1.3, edge="#5d9a6a", edge_amount=.7, crease="#1d3324")

    def soft(v):
        # The waist to hold it by, a bow from drying, and one corner that has been scrubbed away
        k = 1 - .10 * math.exp(-(v.x / .16) ** 2)
        c = max(0, (v.x / .55 + v.y / .36) - 1.45)
        return V(v.x - c * .10, v.y * k - c * .08, v.z + .055 * (v.x / .55) ** 2 - .012)
    box(1.10, .72, .27, M.custom(foam), (0, 0, .15), bevel=.045, seg=3, cuts=(18, 10, 4), bend=lambda v: V(*(soft(v) + V(0, 0, 0))))
    box(1.105, .725, .085, M.custom(scour), (0, 0, .322), bevel=.024, seg=2, cuts=(18, 10, 0), bend=lambda v: V(*(soft(v) + V(0, 0, 0))))
    for i in range(26):  # loose fibres
        x, y = rng().uniform(-.5, .5), rng().choice((-1, 1)) * .36
        z = .33 + .055 * (x / .55) ** 2
        k = 1 - .10 * math.exp(-(x / .16) ** 2)
        tube([(x, y * k * .98, z), (x + rng().uniform(-.02, .02), y * k * 1.05, z + rng().uniform(-.02, .03))], .004, M.smooth("#3d8a58", .8), seg=4)


# ================================================================== tiny


@prop(MAP, 3, "wine-cork", "Wine cork", 55,
      "Real cork with dark pits, a stain at one end and the cellar's rat burnt into it.",
      "Roll into a gap between the tiles and you are gone.", "cylinder", "wood", yaw=14, pitch=22)
def wine_cork():
    def bark(g, S):
        n = g.noise(g.p, 9.0, 4.0, .62)
        pits = g.mul(g.step(.30, .16, g.cells(g.stretch(1, 1, 1.9), 16.0, "F1")), g.step(.42, .56, g.noise(g.p, 11.0, 2.0)))
        veins = g.step(.62, .74, g.noise(g.stretch(1.6, .5, .5), 22.0, 3.0, .6))
        z = g.split(g.p)[2]
        c = g.mix(g.mix("#a9743f", "#d8ab72", g.step(.3, .7, n)), "#4a2a16", g.clamp(g.add(g.mul(pits, .9), g.mul(veins, .5))))
        c = around(label("cork"), .015, .445, turn=90)(g, S, c)
        wine = g.step(.385, .455, g.add(z, g.mul(g.sub(n, .5), .07)))
        return dict(color=g.mix(c, "#5e1226", g.mul(wine, .85)), rough=.86, height=g.sub(g.mul(n, .5), pits), bump=1.4, edge="#e6c493", edge_amount=.5, crease="#5b3626")
    lathe(rounded([(0, 0), (.122, 0, .012), (.118, .15), (.114, .28), (.119, .452, .014), (0, .455)], 4), M.custom(bark), seg=40, raw=True, wobble=.02)


@prop(MAP, 3, "sugar-lump", "Sugar lump", 50,
      "A pressed white cube that sparkles, with one corner nibbled off.",
      "The smallest block in the kitchen. White on white tiles is best.", "box", "ceramic", yaw=32, pitch=26)
def sugar_lump():
    def grains(g, S):
        k, i = g.cells(g.p, 78.0, "F1"), g.cell_id(g.p, 78.0)
        n = g.noise(g.p, 7.0, 3.0)
        c = g.mix(g.mix("#d9d2c3", "#f5f1e8", g.step(.05, .5, i)), "#c7bca8", g.mul(g.step(.35, .7, k), .5))
        return dict(color=g.mix(c, "#cfc4b0", g.mul(g.step(.55, .75, n), .35)), rough=g.fmix(.75, .22, g.step(.80, .88, i)), height=g.sub(g.mul(n, .8), g.mul(k, .9)), bump=1.8, edge="#ffffff",
                    edge_amount=.4, crease="#a8957c")

    def worn(v):
        d = max(0, (v.x / .17 + v.y / .13 + v.z / .11) - 2.05)
        q = v * (1 - .30 * d)
        return q + V(math.sin(v.y * 60) * .002, math.sin(v.z * 70) * .002, math.sin(v.x * 55) * .002)
    box(.34, .26, .22, M.custom(grains), (0, 0, .11), bevel=.022, seg=3, cuts=(10, 8, 7), bend=worn, centre_grain=True)
    for i in range(16):
        a = rng().uniform(0, TAU)
        r = rng().uniform(.0, .05)
        box(.016, .014, .012, M.custom(grains), (math.copysign(.17, math.cos(a)) + math.cos(a) * r, math.sin(a) * (.13 + r), .006), (0, 0, rng().uniform(0, 90)), bevel=.003, seg=1)


@prop(MAP, 3, "bottle-caps", "Stack of bottle caps", 65,
      "Three crimped caps in red, gold and blue, with cork inside and a bend from the opener.",
      "Three colours in one small stack. Line up with the others along a wall.", "cylinder", "metal", yaw=20, pitch=26, surface=dict(coat=.4))
def bottle_caps():
    teeth = 21
    for i, c in enumerate(("#b92d22", "#d9a02e", "#24549b")):
        def print_(g, S, base, k=i):
            x, y, z = g.split(g.p)
            u = g.add(g.div(x, .30), .5)
            col, a = g.image(label("caps"), g.div(g.add(k, g.clamp(u)), 4.0), g.add(g.div(y, .30), .5))
            return g.mix(base, col, g.mul(g.step(.128, .124, g.length(x, y)), g.step(.055, .060, z)))
        mat = M.enamel(c, rough=.25, chips=.26, under="steel", pattern=print_)

        def crimp(v):
            t = max(0, min(1, (.062 - v.z) / .062))
            a = math.atan2(v.y, v.x)
            k = 1 + .062 * t * math.cos(a * teeth)
            bent = .022 * max(0, (v.x + v.y * .3) / .17 - .55) ** 2 * (2 - i % 2) * (i != 1)
            return V(v.x * k, v.y * k, v.z + bent)
        obs = group(lambda: (lathe(rounded([(0, .066), (.110, .069), (.140, .066, .012), (.158, .040, .012), (.176, .0), (.170, -.001), (.150, .036), (.135, .052), (0, .055)], 3), mat, seg=teeth * 4, raw=True, bend=crimp),
                             lathe([(0, .046), (.128, .046), (.130, .054)], M.paper("#c79a62"), seg=24)))
        moved(obs, (.012 * (i - 1), .010 * ((i * 2) % 3 - 1), .056 * i), ((0, 0, 0), (2, 1.5, 0), (-1.5, 3, 0))[i], 1)
        moved(obs, (0, 0, 0), (0, 0, 0))


@prop(MAP, 3, "matchbox", "Box of matches", 60,
      "A printed yellow sleeve, a worn striking side and a drawer that stands open.",
      "The open drawer points your way. Leave it towards the wall.", "box", "wood", yaw=-30, pitch=28)
def matchbox():
    L, W, H = .54, .36, .16
    sleeve = M.paper("#e2ae2c", rough=.55, pattern=then(flat(label("matches"), L, W, axes="xy"), ripple))
    t = .012
    box(L, W, t, sleeve, (0, 0, H - t / 2), bevel=.004, raw=True, grain="z", cuts=(6, 4, 0), bend=lambda v: V(v.x, v.y, v.z - .006 * math.cos(v.y / W * math.pi) * (1 + v.x)))
    box(L, W, t, M.paper("#e2ae2c", rough=.6), (0, 0, t / 2), bevel=.004)

    def strike(g, S):
        k, s = g.cells(g.p, 170.0, "F1"), g.noise(g.stretch(1, 1, .12), 30.0, 3.0, .7)
        c = g.mix("#3a1f1c", "#5c322a", g.step(.2, .6, k))
        return dict(color=g.mix(c, "#b98a5a", g.mul(g.step(.55, .72, s), .75)), rough=.95, height=g.inv(k), bump=.8, edge="#c9a070")
    for s in (-1, 1):
        box(L, t, H, M.custom(strike), (0, s * (W / 2 - t / 2), H / 2), bevel=.004, grain="x")
    card = M.paper("#d9c7a2", rough=.8)
    pull = .17
    x0, x1 = -L / 2 + pull + .005, L / 2 + pull
    zi, w = t + .004, W / 2 - t - .006
    box(x1 - x0, w * 2, .010, card, ((x0 + x1) / 2, 0, zi + .005), bevel=.002)
    for s in (-1, 1):
        box(x1 - x0, .010, H - 2 * t - .012, card, ((x0 + x1) / 2, s * (w - .005), H / 2 - .003), bevel=.003)
    box(.010, w * 2, H - 2 * t - .012, M.paper("#e2ae2c", rough=.6), (x1 - .005, 0, H / 2 - .003), bevel=.003)
    stick, head = M.timber("#e0bf8a", rough=.8, lines=.4), M.smooth("#b52a20", .7)
    for i in range(17):
        y = -w + .024 + (i % 9) * .0355
        z = zi + .022 + (i // 9) * .021
        d = rng().uniform(-.012, .012)
        if abs(y) > w - .02:
            continue
        xh = x1 - .040 + rng().uniform(-.012, .006)
        box(.40, .017, .017, stick, (xh - .20, y + d * .5, z), (0, 0, d * 60), bevel=.003, seg=1)
        ball(.0165, head, (xh, y + d * .5 + d * .2, z), scale=(1.5, 1, 1), sub=1)


@prop(MAP, 3, "egg", "Brown egg", 50,
      "A warm brown shell with fine pores and darker freckles, lying on its side.",
      "Rocks once when it is touched. Lie down beside the egg box.", "capsule", "ceramic", yaw=24, pitch=20)
def egg():
    def shell(g, S):
        n, p = g.noise(g.p, 4.0, 3.0), g.cells(g.p, 58.0, "F1")
        f = g.mul(g.step(.24, .12, g.cells(g.p, 14.0, "F1")), g.step(.50, .62, g.noise(g.p, 7.0, 2.0)))
        f2 = g.mul(g.step(.26, .16, g.cells(g.p, 33.0, "F1")), g.step(.48, .60, g.noise(g.p, 9.0, 2.0)))
        c = g.mix("#b87a50", "#dca880", g.step(.3, .7, n))
        c = g.mix(c, "#7a4526", g.clamp(g.add(g.mul(f, .75), g.mul(f2, .6))))
        return dict(color=c, rough=.46, height=g.sub(g.mul(n, .4), g.mul(g.step(.3, .1, p), .25)), bump=.5, crease_amount=.5, sss=.05)
    ball(1, M.custom(shell), (0, 0, .195), (0, 0, 0), scale=(.29, .205, .20), sub=4, shape=lambda v: V(v.x, v.y * (1 - .13 * v.x), v.z * (1 - .13 * v.x)))


@prop(MAP, 3, "cheese-wedge", "Wedge of cheese", 70,
      "Golden cheese with round holes, a wax rind and a bite that nobody admits to.",
      "Every rat looks here first. That may be why it works.", "box", "fabric", yaw=-34, pitch=26)
def cheese_wedge():
    def body(g, S):
        n, f = g.noise(g.p, 3.5, 3.0), g.noise(g.p, 30.0, 3.0, .6)
        ao = g.ao()
        c = g.mix(g.mix("#d9942a", "#f2be4c", g.step(.3, .7, n)), "#b26a18", g.mul(g.step(.85, .35, ao), .6))
        return dict(color=c, rough=g.add(.42, g.mul(f, .2)), height=g.add(g.mul(n, .6), g.mul(f, .15)), bump=.6, edge="#f9dc8a", edge_amount=.6, crease="#9a5a1c", sss=.06)
    h, r, a = .29, .58, math.radians(23)
    pts = [(-.27, 0)] + [(-.27 + r * math.cos(t), r * math.sin(t)) for t in [(-a + 2 * a * i / 10) for i in range(11)]]
    ob = plate(pts, h, M.custom(body), (0, 0, h / 2), bevel=.012, seg=2)
    q = [(-.02, -.085, h, .055), (.13, .06, h + .012, .07), (.20, -.10, h + .01, .04), (-.12, .015, h + .008, .035), (.05, -.150, .12, .062), (.17, -.185, .20, .045), (-.07, -.095, .19, .034),
         (.05, .150, .17, .066), (.18, .195, .09, .045), (-.10, .080, .08, .035), (-.285, .0, .27, .085), (-.255, .05, .30, .05), (-.25, -.05, .30, .05)]
    any_ = M.custom(body)
    cut = [group(lambda x=x, y=y, z=z, k=k: ball(k, any_, (x, y, z), scale=(1.1, 1, .95), sub=3))[0] for x, y, z, k in q]
    carve(ob, cut)
    wax = M.smooth("#b5281f", .30, coat=.4)
    R = r + .004
    bm = bmesh.new()
    rows = []
    for i in range(15):
        t = -a - .004 + (2 * a + .008) * i / 14
        rows.append([bm.verts.new((-.27 + k * math.cos(t), k * math.sin(t), z)) for k, z in ((R - .006, -.0), (R + .016, .010), (R + .020, .04), (R + .020, h - .04), (R + .016, h - .008), (R - .006, h + .003))])
    for A, B in zip(rows, rows[1:]):
        for j in range(6):
            bm.faces.new((A[j], A[(j + 1) % 6], B[(j + 1) % 6], B[j]))
    bm.faces.new(rows[0]), bm.faces.new(rows[-1])
    part(bm, wax, axis_seams=True)


@prop(MAP, 3, "walnut", "Walnut", 60,
      "A wrinkled shell in two halves with a proud seam and a pointed tip.",
      "Every one looks a little different, so nobody counts them.", "capsule", "wood", yaw=30, pitch=22)
def walnut():
    def husk(g, S):
        n = g.noise(g.p, 7.0, 3.0, .6)
        w = g.absolute(g.sub(g.noise(g.p, 9.0, 1.0, .4, .7), .5))
        line = g.step(.075, .0, w)
        c = g.mix(g.mix("#94632f", "#c99a5e", g.step(.3, .7, n)), "#6b421f", g.mul(line, .6))
        return dict(color=c, rough=.66, height=g.sub(g.mul(n, .5), g.mul(line, .8)), bump=1.5, edge="#dcb27a", edge_amount=.8, crease="#4a2a18")
    from mathutils import noise

    def shape(v):
        w = noise.noise(V(v.x * 3.2, v.y * 3.2, v.z * 3.2) + V(3, 1, 7))
        g = -abs(noise.noise(V(v.x * 4.4, v.y * 4.4, v.z * 4.4))) * .10
        ridge = .055 * math.exp(-(v.y / .085) ** 2)
        tip = .10 * max(0, v.x - .80) / .2
        return v * (1 + .045 * w + g + ridge + tip)
    ball(1, M.custom(husk), (0, 0, .150), (0, 0, 0), scale=(.195, .160, .155), sub=4, shape=shape)
