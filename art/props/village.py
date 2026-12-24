"""Map 1: Sunlit Mediterranean village plaza. 19 props."""
import math

from kit import materials as M
from kit.bits import (aim, bush, cooper, flower, folded_cloth, handle_arc, orange, scatter_ball, wheel)
from kit.catalog import prop
from kit.shapes import (TAU, V, ball, beam, bolt, box, carve, circle, curve, cyl, group, hoop, lathe,
                        leaf, melt, moved, plate, ring, rng, rope, rounded, sheet, smooth2d, tube)

MAP = "village"
iron, brass, oak, timber = M.iron, M.brass, M.oak, M.timber


# ================================================================== tier 1


@prop(MAP, 1, "market-cart", "Wooden market cart", 200,
      "Sun-bleached timber, iron tyres, and crates of oranges, lemons and tomatoes.",
      "Big and hard to miss, so park it by a stall where a cart makes sense.", "box")
def market_cart():
    wood = timber()
    dark = timber(color="#8a6644")
    L, W, zb = 1.65, 0.92, 0.62
    n = 6
    for i in range(n):
        y = (i - (n - 1) / 2) * W / n
        box(L, W / n * 0.97, 0.055, wood, (0, y, zb), (0, 0, rng().uniform(-.5, .5)), wonk=.12, bevel=.014)
    for y in (-W / 2 + .1, W / 2 - .1):
        box(L + 0.1, 0.09, 0.11, dark, (0, y, zb - .08), bevel=.02)
    for s in (-1, 1):  # sides
        for x in (-.72, 0, .72):
            box(0.075, 0.06, 0.40, dark, (x, s * W / 2, zb + .16), (s * -7, 0, 0), bevel=.014)
        for k, z in enumerate((.12, .25)):
            box(L + .06, 0.045, 0.105, wood, (0, s * (W / 2 + .025 + z * .12), zb + z), (s * -7, 0, rng().uniform(-.6, .6)),
                wonk=.1, bevel=.013)
    for x in (-L / 2, L / 2):  # ends
        box(0.045, W, 0.13, wood, (x, 0, zb + .11), bevel=.013)
    for s in (-1, 1):  # handles
        tube([(L / 2 - .2, s * .36, zb - .08), (L / 2 + .25, s * .36, zb - .05), (L / 2 + .6, s * .35, zb + .06),
              (L / 2 + .74, s * .34, zb + .08)], .036, dark, smooth=3, radii=[1.1, 1.1, 1, .9])
        beam((L / 2 - .08, s * .33, zb - .1), (L / 2 + .06, s * .33, 0.0), .07, .07, dark, bevel=.015)
    beam((L / 2 - .01, -.33, .28), (L / 2 - .01, .33, .28), .05, .05, dark, bevel=.012)
    tube([(-.28, -W / 2 - .16, .44), (-.28, W / 2 + .16, .44)], .038, iron(), seg=10)
    for s in (-1, 1):
        wheel(.44, .085, wood, iron(), (-.28, s * (W / 2 + .13), .44), spokes=8)
        box(.12, .07, .2, dark, (-.28, s * .36, .54), bevel=.018)
    # Produce, heaped in three bays
    for x in (-.27, .27):
        box(.04, W * .92, .14, dark, (x, 0, zb + .09), bevel=.01)
    fruit = [M.smooth("#e8842a", .42), M.smooth("#f0c33a", .4), M.smooth("cherry", .28, coat=.5)]
    for b, (cx, m) in enumerate(zip((-.54, 0, .54), fruit)):
        r = (.075, .068, .07)[b]
        ball(1, m, (cx, 0, zb + .06), scale=(.25, .40, .20), sub=2)
        for i in range(4):
            for j in range(6):
                x = cx + (i - 1.5) * .125 + rng().uniform(-.012, .012)
                y = (j - 2.5) * .145 + (i % 2) * .05 - .02
                h = .25 - ((x - cx) / .25) ** 2 * .07 - (y / .42) ** 2 * .09
                if b == 1:
                    ball(r, m, (x, y, zb + h), (rng().uniform(0, 360), 90, rng().uniform(0, 360)), sub=2,
                         shape=lambda v: V(v.x * .92, v.y * .92, v.z * (1.12 + .16 * abs(v.z) ** 6)))
                else:
                    orange((x, y, zb + h), r, m)
        for i in range(3):
            leaf(M.leafy(vein=.07), .13, .07, (cx + rng().uniform(-.15, .15), rng().uniform(-.3, .3), zb + .29),
                 (rng().uniform(5, 25), 0, rng().uniform(0, 360)))


@prop(MAP, 1, "wine-barrel", "Giant wine barrel", 180,
      "Fourteen oiled oak staves, forged iron hoops, and a brass tap.",
      "The classic hiding spot. The tap shows which way you are facing.", "cylinder")
def wine_barrel():
    H, R = 1.30, .46
    rad = cooper(R, H, oak(), iron(), 14, lid_mat=oak("#a5652f"))
    z = .30
    y = -rad(z) - .02
    lathe(rounded([(0, 0), (.062, 0, .01), (.062, .03, .01), (.034, .04), (.034, .13, .01), (0, .13)]), brass(),
          (0, y, z), (90, 0, 0), seg=20)
    tube([(0, y - .10, z), (0, y - .165, z), (0, y - .185, z - .035), (0, y - .185, z - .075)], .027, brass(), smooth=3)
    lathe(rounded([(0, 0), (.02, 0), (.018, .06), (0, .06)]), brass(), (0, y - .1, z), seg=12)
    tube([(-.055, y - .1, z + .072), (0, y - .1, z + .066), (.055, y - .1, z + .072)], .019, oak("#8a4b2a"), smooth=3,
         radii=[1.2, .85, 1.2])
    cyl(.055, .05, oak("#8a4b2a"), (0, -rad(.72) - .02, .72), (90, 0, 0), bevel=.012, seg=18)
    # Vintage mark, branded into the lid
    hoop(.20, .009, iron(), (0, 0, H * .965), n=28, seg=6, flat=.6)


STRIPE = dict(color="cream", stripe="cherry")


@prop(MAP, 1, "awning-pole", "Striped awning pole", 150,
      "Cherry and cream striped canvas on a timber pole, weighted by a carved stone.",
      "Tall and thin. The canopy hides you from rooftops but not from the street.", "cylinder")
def awning_pole():
    cloth = M.canvas(stripe_width=.17, **STRIPE)
    wood = timber("#9a7450")
    lathe(rounded([(0, 0), (.36, 0, .03), (.36, .1, .04), (.26, .2, .04), (.13, .24, .03), (0, .24)]),
          M.stone(moss=.7), seg=28, wobble=.05)
    tube([(0, 0, .2), (.006, 0, 1.1), (0, 0, 2.12)], .052, wood, smooth=4, seg=12)
    hoop(.058, .018, iron(), (0, 0, .34), n=18, seg=8)
    hoop(.058, .018, brass(), (0, 0, 1.5), n=18, seg=8)
    R, z0, z1, n = .92, 1.66, 2.10, 8

    # Eight panels that sag between the ribs, then a scalloped skirt
    def canopy(u, v):
        a = TAU * u
        k = a / (TAU / n)
        sag = math.sin(math.pi * (k - math.floor(k)))
        if v < .72:
            t = v / .72
            r = .05 + (R - .05) * t
            z = z1 - (z1 - z0) * (t ** 1.25) - sag * .05 * t
        else:
            t = (v - .72) / .28
            r = R + .012 * math.sin(t * 3) + sag * .012
            z = z0 - sag * .05 - t * (.10 + .085 * sag)
        r *= 1 - .035 * sag
        return (r * math.cos(a), r * math.sin(a), z)

    ob = sheet(n * 6, 11, canopy, .018, cloth, soft=0)
    # Stripes run from the peak to the hem: use the angle as the stripe coordinate
    at = ob.data.attributes["gco"].data
    for i, v in enumerate(ob.data.vertices):
        a = math.atan2(v.co.y, v.co.x) % TAU
        at[i].vector = (a / TAU * .34 * n, 0, v.co.z)
    for i in range(n):
        a = TAU * i / n
        c, s = math.cos(a), math.sin(a)
        tube([(c * .05, s * .05, z1 - .02), (c * R * .5, s * R * .5, z1 - .02 - (z1 - z0) * .42), (c * R * .985, s * R * .985, z0 - .015)],
             .016, wood, smooth=3, seg=8)
        beam((c * .05, s * .05, 1.46), (c * R * .5, s * R * .5, z1 - .06 - (z1 - z0) * .42), .026, .026, wood, bevel=.006)
        ball(.024, brass(), (c * R * .99, s * R * .99, z0 - .02), sub=1)
    lathe(curve([(0, 2.06), (.075, 2.08), (.05, 2.13), (.03, 2.15), (.055, 2.2), (.045, 2.25), (0, 2.28)], 3), brass(), seg=18)


GERANIUM = ["#d8344a", "#ee6f86", "#f2a0a6"]


@prop(MAP, 1, "fountain-planter", "Decorative stone fountain planter", 200,
      "Mossy carved limestone, a brass spout, and a mound of geraniums.",
      "Heavy and slow, but it looks like it has been there for a century.", "cylinder")
def fountain_planter():
    st = M.stone("#b9ac98", moss=.9)
    lathe(rounded([(0, 0), (.56, 0, .03), (.56, .12, .05), (.47, .17, .02), (.45, .24, .04), (.28, .30, .06),
                   (.24, .40, .05), (.30, .47, .05), (.60, .60, .09), (.70, .74, .03), (.72, .84, .035), (.63, .85, .03),
                   (.60, .76, .04), (0, .74)], 3), st, seg=48, wobble=.012)
    for i in range(16):
        a = TAU * i / 16
        ball(.085, st, (math.cos(a) * .545, math.sin(a) * .545, .575), (0, 0, math.degrees(a)), scale=(.62, .98, 1.2), sub=2)
    for i in range(8):
        a = TAU * (i + .5) / 8
        box(.05, .10, .10, st, (math.cos(a) * .50, math.sin(a) * .50, .145), (0, -20, math.degrees(a)), bevel=.02)
    lathe(curve([(0, .70), (.15, .74), (.13, .84), (.09, .92), (.12, 1.0), (.10, 1.08), (.05, 1.1)], 4), st, seg=24)
    # Lion-free spout: a simple brass lip on the front
    tube([(0, -.62, .70), (0, -.74, .715), (0, -.80, .68)], .038, brass(), smooth=4)
    hoop(.052, .02, brass(), (0, -.70, .708), (90, 0, 0), n=18, seg=8)
    soil = M.smooth("#5b3a28", .95, bump=2.0)
    lathe(rounded([(0, .83), (.3, .815), (.62, .79)][::-1]), soil, seg=32, wobble=.05)
    lf = M.leafy("#83a843", vein=.12)
    for d in scatter_ball(150):
        if d.z < -.02:
            continue
        r = .46
        p = V(d.x * r, d.y * r, .80 + d.z * .36)
        o = (d + V(rng().uniform(-.3, .3), rng().uniform(-.3, .3), .25)).normalized()
        leaf(lf, .15 * rng().uniform(.8, 1.2), .13, p, aim(o, rng().uniform(-30, 30)), curl=.2)
    ball(1, M.leafy("#5d7a34", tip="#5d7a34"), (0, 0, .80), scale=(.41, .41, .30), sub=3)
    mats = [M.leafy(c, tip="#ffd9c8", rough=.55, vein=.07) for c in GERANIUM]
    heart = M.smooth("#f3c14a", .6)
    for d in scatter_ball(104, 1.0):
        if d.z < .02:
            continue
        r = .53
        p = V(d.x * r, d.y * r, .83 + d.z * .42)
        flower(p, (d.x, d.y, d.z + .35), .098 * rng().uniform(.85, 1.2), mats[rng().randrange(3)], heart)
    for i in range(9):  # trailing over the rim
        a = TAU * (i + .3) / 9
        c, s = math.cos(a), math.sin(a)
        for k in range(4):
            q = (.62 + .13 * min(k, 2) / 2, .86 - .075 * k)
            leaf(lf, .13, .11, (c * q[0], s * q[0], q[1]), aim(V(c, s, -.2 - .3 * k), rng().uniform(-40, 40)), curl=.15)


@prop(MAP, 1, "hay-bale", "Stacked hay bales", 160,
      "Three golden bales tied with hemp twine, with loose straw sticking out.",
      "Soft sound when hit. The loose straw shivers if you move.", "box", "fabric")
def hay_bale():
    hay = M.fibre("#d9ab4a", .9, scale=.8, contrast=1.15)
    straw = [M.fibre("#e6c063", .85), M.fibre("#c9963a", .85)]
    twine = M.fibre("#a5683a", .9)

    def bale(x, y, z, yaw, L=1.15, W=.56, H=.44):
        def lump(v):
            n = .022 * math.sin(v.x * 17 + v.y * 9 + z) + .018 * math.sin(v.y * 23 + v.z * 19) + .014 * math.sin(v.x * 31 - v.z * 27)
            pinch = sum(.030 * math.exp(-((v.x - c) / .035) ** 2) for c in (-.27, .27))
            k = 1 + n - pinch * 1.4
            return V(v.x * (1 + n * .5), v.y * k, v.z * (1 + n - pinch * 1.6))

        def make():
            box(L, W, H, hay, bevel=.07, seg=3, cuts=(22, 9, 8), bend=lump, grain="x")
            for c in (-.27, .27):
                h, w = H / 2 * .985, W / 2 * .985
                q = [(c, y_, z_) for y_, z_ in smooth2d([(-w + .05, -h), (w - .05, -h), (w, -h + .05), (w, h - .05),
                                                       (w - .05, h), (-w + .05, h), (-w, h - .05), (-w, -h + .05)], 3)]
                tube(q, .013, twine, closed=True, seg=7)
                box(.05, .04, .035, twine, (c + .01, -.05, h + .008), (0, 0, 25), bevel=.012)
            for i in range(80):  # loose straw
                f = rng().randrange(5)
                u, v = rng().uniform(-.92, .92), rng().uniform(-.85, .85)
                p, d = [((u * L / 2, -W / 2, v * H / 2), (0, -1, 0)), ((u * L / 2, W / 2, v * H / 2), (0, 1, 0)),
                        ((u * L / 2, v * W / 2, H / 2), (0, 0, 1)), ((-L / 2, u * W / 2, v * H / 2), (-1, 0, 0)),
                        ((L / 2, u * W / 2, v * H / 2), (1, 0, 0))][f]
                p, d = V(*p), V(*d)
                t = V(*(rng().uniform(-1, 1) for _ in range(3)))
                l = rng().uniform(.06, .13)
                a = p - d * .02
                b = p + (d * rng().uniform(.12, .5) + t * .75).normalized() * l
                m = a.lerp(b, .5) + V(0, 0, -.006)
                tube([a, m, b], .0048, straw[i % 2], seg=4, caps=False)
        return moved(group(make), (x, y, z), (0, 0, yaw))

    bale(0, -.30, .22, 2)
    bale(.04, .30, .22, -3)
    bale(-.02, -.02, .655, 14)


@prop(MAP, 1, "oak-table", "Oak dining table", 170,
      "Thick oiled oak planks on trestle legs, with a cobalt-striped linen runner.",
      "Hunters can see under it, so there is no hiding a friend beneath.", "box")
def oak_table():
    top = oak()
    leg = oak("#a5652f")
    L, W, H = 1.75, .86, .80
    for i in range(4):
        y = (i - 1.5) * W / 4
        box(L + rng().uniform(-.03, .03), W / 4 * .985, .075, top, (0, y, H - .037), wonk=.06, bevel=.018, seg=3)
    for s in (-1, 1):
        x = s * (L / 2 - .27)
        box(.11, W * .82, .075, leg, (x, 0, H - .11), bevel=.02, seg=3)
        for t in (-1, 1):
            beam((x, t * .20, H - .12), (x + s * .03, t * .29, .085), .115, .10, leg, up=(0, 1, 0), bevel=.022, seg=3)
        box(.13, W * .92, .10, leg, (x + s * .03, 0, .05), bevel=.028, seg=3)
        box(.05, .07, .13, oak("#8a4b2a"), (s * (L / 2 - .15), 0, .37), (0, 0, 0), bevel=.012, taper=(.8, .8))
    box(L - .24, .095, .11, leg, (0, 0, .37), bevel=.022, seg=3)
    # Linen runner across the middle
    w = .46

    def run(u, v):
        x = (u - .5) * w
        s = (v - .5) * (W + .52)
        h = W / 2 + .012
        top_z = H + .008
        over = max(0, abs(s) - h)
        sg = 1 if s > 0 else -1
        ripple = .016 * math.sin(u * 15 + sg) * min(1, over * 9)
        if over == 0:
            return (x, s, top_z + .002 * math.sin(u * 9 + v * 11))
        bend = min(over, .05)
        return (x * (1 + .05 * over), sg * (h + .018 * min(1, over / .04)) + sg * ripple, top_z - over + .012 * bend)

    sheet(12, 34, run, .010, M.canvas("cream", stripe="cobalt", stripe_width=.057, weave=1.6), soft=0)


# ================================================================== tier 2


def _bands(g, S, base):
    """Cream painted bands and a running wave, as on old oil jars."""
    x, y, z = g.split(g.p)
    a = g.angle(y, x)
    cream = "#efd9b4"

    def band(lo, hi):
        return g.mul(g.step(lo - .004, lo + .004, z), g.step(hi + .004, hi - .004, z))

    wave = g.add(.545, g.mul(g.sin(g.mul(a, 14.0)), .030))
    w = g.step(.017, .010, g.absolute(g.sub(z, wave)))
    m = g.most(g.most(band(.455, .478), band(.612, .635)), w)
    worn = g.step(.30, .48, g.noise(g.p, 11.0, 4.0, .6))
    return g.mix(base, cream, g.mul(g.clamp(m), g.mul(worn, .92)))


@prop(MAP, 2, "amphora", "Terracotta amphora vase", 105,
      "Unglazed clay with throwing rings, two loop handles and a painted wave.",
      "Villages are full of them. Stand in a row of three.", "capsule", "ceramic")
def amphora():
    clay = M.terracotta()
    pr = curve([(0, 0), (.16, 0), (.18, .03), (.15, .075), (.24, .2), (.335, .42), (.30, .62), (.17, .77), (.13, .86),
                (.155, .93), (.20, .955), (.195, 1.0), (.145, .995), (.11, .9), (0, .84)], 5)
    body = M.Recipe("Terracotta", _painted_clay, {})
    lathe(pr, body, seg=44, wobble=.015, raw=True)
    for s in (-1, 1):
        tube([(s * .12, 0, .885), (s * .25, 0, .94), (s * .345, 0, .85), (s * .33, 0, .70), (s * .24, 0, .635)], .036, clay,
             smooth=5, flat=.72, radii=[1.1, .95, .95, 1, 1.25])


def _painted_clay(g, S):
    c = M.P["terracotta"]
    x, y, z = g.split(g.p)
    n = g.noise(g.p, 4.0, 3.0)
    wave = g.sin(g.add(g.mul(z, 95.0), g.mul(n, 3.0)))
    col = g.mix(g.tint(c, -.008, 1.05, .82), g.tint(c, .01, .92, 1.18), g.step(.3, .72, n))
    col = g.mix(col, g.tint(c, -.01, 1.1, .7), g.mul(g.step(.1, 1.0, wave), .2))
    col = _bands(g, S, col)
    M.finish(g, S, col, .82, 0.0, g.add(g.mul(wave, .10), g.mul(n, .4)), 1.0, g.tint(c, .015, .6, 1.6), .9, None, .7,
             crease="#6b3a34")


CRUST = "#c57a32"


def _loaf(g, S):
    """Dark golden crust, pale slashes and a dusting of flour on top."""
    x, y, z = g.split(g.p)
    n = g.noise(g.p, 7.0 / S, 3.0)
    col = g.mix("#a85a22", "#e0a04e", g.step(.3, .72, n))
    top = g.facing_up()
    col = g.mix(col, "#8a4518", g.mul(g.step(.15, .9, top), .40))
    u = g.add(g.mul(z, 1.0 / (S * .21)), g.mul(x, .9 / (S * .5)))
    cut = g.step(.33, .47, g.absolute(g.sub(g.frac(u), .5)))
    cut = g.mul(cut, g.step(.35, .7, top))
    col = g.mix(col, "#f3d9a0", g.mul(cut, .9))
    fl = g.mul(g.step(.46, .66, g.noise(g.p, 12.0 / S, 4.0, .7)), g.step(.2, .85, top))
    col = g.mix(col, "#fbf0da", g.mul(fl, .62))
    M.finish(g, S, col, .78, 0.0, g.sub(g.mul(n, .8), g.mul(cut, 1.4)), 1.6, None, crease="#6a3a22", sss=.1)


def loaf(L, W, H, loc, rot, n=2):
    m = M.Recipe("Bread", _loaf, {})
    return ball(1, m, loc, rot, scale=(W / 2, L / 2, H / 2), sub=3, raw=True, grain="y",
                shape=lambda v: V(v.x, v.y * (1 - .10 * abs(v.x)), v.z if v.z > 0 else v.z * .62))


@prop(MAP, 2, "bread-crate", "Wooden bread crate", 110,
      "Slatted timber crate lined with a checked cloth and stacked with crusty loaves.",
      "A favourite by the bakery door. Out of place on a roof.", "box")
def bread_crate():
    wood = timber()
    L, W, H = .74, .50, .36
    for i in range(5):
        box(L, W / 5 * .94, .028, wood, (0, (i - 2) * W / 5, .03), bevel=.007)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(.062, .062, H + .03, timber("#8a6644"), (sx * (L / 2 - .03), sy * (W / 2 - .03), H / 2 + .015), bevel=.013)
    for i, z in enumerate((.075, .19, .305)):
        for s in (-1, 1):
            box(L + .035, .030, .092, wood, (0, s * (W / 2 + .010), z), (0, rng().uniform(-.8, .8), 0), wonk=.1, bevel=.009)
            box(.030, W - .02, .092, wood, (s * (L / 2 + .010), 0, z), (rng().uniform(-.8, .8), 0, 0), wonk=.1, bevel=.009)
            for t in (-1, 1):
                bolt((t * (L / 2 - .03), s * (W / 2 + .026), z), iron(), .010, (s * -90, 0, 0))

    def check(g, S, base):
        x, y, z = g.split(g.p)
        a = g.step(.23, .27, g.absolute(g.sub(g.frac(g.mul(x, 9.0)), .5)))
        b = g.step(.23, .27, g.absolute(g.sub(g.frac(g.mul(z, 9.0)), .5)))
        return g.mix(g.mix(base, "#d8605a", g.mul(a, .62)), "#c5352b", g.mul(b, .62))

    def drape(u, v):
        x, y = (u - .5) * (L + .20), (v - .5) * (W + .30)
        ex, ey = max(0, abs(x) - (L / 2 - .02)), max(0, abs(y) - (W / 2 - .02))
        e = max(ex, ey)
        z = H + .035 - .07 * (1 - max(abs(x) / (L / 2), abs(y) / (W / 2)) ** 2 if e == 0 else 0)
        k = min(1, e / .05)
        return (math.copysign(min(abs(x), L / 2 + .036), x), math.copysign(min(abs(y), W / 2 + .042 + .012 * math.sin(x * 34) * k), y),
                z - max(0, e - .035) * 1.15 + .008 * math.sin(x * 21 + y * 17))

    sheet(24, 20, drape, .009, M.canvas("cream", pattern=check, weave=1.5), soft=0)
    z = H + .045
    loaf(.40, .21, .19, (-.19, .02, z), (0, 0, 12))
    loaf(.38, .20, .18, (.03, .03, z + .005), (0, 0, -6))
    loaf(.40, .21, .19, (.235, .00, z), (0, 0, 8))
    loaf(.42, .19, .17, (-.06, .02, z + .125), (0, 6, 62))
    loaf(.40, .19, .17, (.15, .05, z + .125), (0, -5, 104))


@prop(MAP, 2, "laundry-basket", "Wicker laundry basket", 100,
      "Woven willow with rope handles, piled with striped and plain linen.",
      "Light and quick for its size. Quiet when it is hit.", "cylinder", "fabric")
def laundry_basket():
    w1, w2 = M.fibre("#c08a4a", .7), M.fibre("#a8723a", .7)
    H, rows, n = .42, 13, 18

    def R(z):
        return .275 + .085 * (z / H) ** .8

    cyl(.27, .03, w2, bevel=.012)
    for i in range(n):
        a = TAU * i / n
        tube([(math.cos(a) * R(z), math.sin(a) * R(z), z) for z in (.01, .15, .3, H)], .012, w2, seg=6)
    for k in range(rows):
        z = .03 + (H - .05) * k / (rows - 1)
        pts = []
        for i in range(n * 3):
            a = TAU * i / (n * 3)
            o = math.cos(a * n / 2 + math.pi * k) * .016
            pts.append((math.cos(a) * (R(z) + o), math.sin(a) * (R(z) + o), z))
        tube(pts, .0175, (w1, w2)[k % 3 == 2], seg=6, closed=True)
    rope(circle(R(H) + .003, 40, H + .012), .027, w1, closed=True, strands=3, pitch=.15, step=.032)
    for s in (-1, 1):
        rope(curve([(s * (R(H) + .01), -.12, H - .05), (s * (R(H) + .055), -.09, H + .06), (s * (R(H) + .065), 0, H + .10),
                    (s * (R(H) + .055), .09, H + .06), (s * (R(H) + .01), .12, H - .05)], 5), .020, w2, pitch=.11)
    lin_ = M.canvas("#f4ead6", weave=1.4)
    blue = M.canvas("#f4ead6", stripe="#5d86c4", stripe_width=.045, weave=1.4)
    ball(1, lin_, (0, 0, H - .01), scale=(.31, .31, .15), sub=4,
         shape=lambda v: v * (1 + .09 * math.sin(v.x * 6 + 1) * math.sin(v.y * 7) + .05 * math.sin(v.x * 13 + v.y * 11)))
    folded_cloth(.33, .24, .11, blue, (-.05, -.04, H + .09), (6, -8, 24))
    folded_cloth(.25, .2, .08, M.canvas("#e08a78", weave=1.4), (.07, .08, H + .10), (-8, 10, -30), 2)

    def tail(u, v):  # a towel hanging over the front
        y0 = -R(H)
        x = (u - .5) * .2 + .07
        s = v * .42
        over = max(0, s - .14)
        return (x + .01 * math.sin(v * 9), y0 + .14 - min(s, .14) - .055 * min(1, over / .06) - .010 * math.sin(u * 13) * min(1, over * 8),
                H + .055 - .02 * math.cos(u * 6) - (over if over > 0 else -.03 * (1 - s / .14)))

    sheet(8, 16, tail, .016, blue, soft=0)


@prop(MAP, 2, "citrus-tree", "Potted citrus tree", 120,
      "A clipped lemon tree in a rolled-rim terracotta pot, with fruit in the leaves.",
      "Hunters aim at the pot, so the ball of leaves takes some of the heat.", "capsule", "ceramic")
def citrus_tree():
    clay = M.terracotta()
    lathe(rounded([(0, 0), (.17, 0, .015), (.245, .30, .01), (.285, .31, .02), (.295, .385, .025), (.245, .39, .015),
                   (.235, .335, .01), (0, .335)], 3), clay, seg=40, wobble=.012)
    hoop(.222, .014, clay, (0, 0, .18), n=40, seg=8)
    ball(1, M.smooth("#5b3a28", .95, bump=2.5), (0, 0, .325), scale=(.235, .235, .04), sub=3)
    bark = M.fibre("#8a6a4a", .85, scale=.5)
    tube([(0, 0, .30), (.025, .01, .48), (-.02, 0, .64), (.0, .0, .82)], .038, bark, smooth=5, radii=[1.35, 1, .95, 1.1])
    for a in (0.4, 2.4, 4.6):
        tube([(-.01, 0, .66), (math.cos(a) * .1, math.sin(a) * .1, .78), (math.cos(a) * .17, math.sin(a) * .17, .92)], .02, bark, smooth=3)
    bush((0, 0, 1.02), .36, 300, .125, M.leafy("#86ad42", vein=.065), .95, fill="#5d7a34")
    lemon = M.smooth("#f4c431", .38, sss=.15)
    for d in scatter_ball(17, 2.0):
        if d.z < -.72:
            continue
        ball(.057, lemon, (d.x * .335, d.y * .335, 1.0 + d.z * .315), (rng().uniform(-25, 25), rng().uniform(-25, 25), 0), sub=2,
             shape=lambda v: V(v.x * .9, v.y * .9, v.z * (1.1 + .2 * abs(v.z) ** 6)))


@prop(MAP, 2, "tavern-chair", "Wooden tavern chair", 110,
      "Painted teal ladder-back with a woven rush seat. Paint has worn off the corners.",
      "Tuck in at a table. A chair facing a wall looks wrong.", "box")
def tavern_chair():
    p = M.painted("teal", chips=.38)
    W, D, zs = .44, .42, .46
    for s in (-1, 1):
        tube([(s * (W / 2 - .02), -D / 2 + .02, zs + .03), (s * (W / 2 - .005), -D / 2 - .005, .22), (s * (W / 2 + .012), -D / 2 - .02, 0)],
             .031, p, smooth=3, radii=[1.1, 1.02, .85])
        tube([(s * (W / 2 + .005), D / 2 + .035, 0), (s * (W / 2 - .02), D / 2 - .01, .45), (s * (W / 2 - .025), D / 2 + .015, .75),
              (s * (W / 2 - .02), D / 2 + .075, 1.02)], .031, p, smooth=4, radii=[.85, 1.05, 1, .85])
        ball(.036, p, (s * (W / 2 - .02), D / 2 + .08, 1.045), sub=2)
        for z in (.15, .29):
            tube([(s * (W / 2 - .0), -D / 2 - .005, z), (s * (W / 2 - .005), D / 2 + .015, z)], .019, p, seg=8)
    tube([(-W / 2, -D / 2 - .006, .22), (W / 2, -D / 2 - .006, .22)], .021, p, seg=8)
    tube([(-W / 2, D / 2 + .015, .22), (W / 2, D / 2 + .015, .22)], .019, p, seg=8)
    for z, h in ((.62, .075), (.77, .08), (.925, .105)):
        y = D / 2 + .005 + (z - .55) * .13
        out = smooth2d([(-W / 2 + .015, -h * .4), (0, -h * .45), (W / 2 - .015, -h * .4), (W / 2 - .015, h * .3), (W * .2, h * .62), (0, h * .75),
                        (-W * .2, h * .62), (-W / 2 + .015, h * .3)], 4)
        plate(out, .028, p, (0, y, z), (82, 0, 0), bevel=.008, grain="x", bend=lambda v: V(v.x, v.y, v.z - .035 * (1 - (v.x / .22) ** 2)))
    rush = M.fibre("#d2a55a", .8, scale=1.2)
    # Rush seat: four woven triangles meeting in the middle
    for side in range(4):
        w_, d_ = (W, D) if side % 2 == 0 else (D, W)
        for i in range(7):
            t = (i + .5) / 7
            half = w_ / 2 * (1 - t) + .008
            y = -d_ / 2 * (1 - t) - .004
            z = zs + .032 - .020 * t
            moved([tube([(-half, y, z - .008), (0, y, z), (half, y, z - .008)], .0195, rush, seg=6, smooth=2)], rot=(0, 0, 90 * side))
    box(W * .92, D * .92, .02, rush, (0, 0, zs + .005), bevel=.006)


@prop(MAP, 2, "copper-washbasin", "Copper washbasin", 125,
      "Hammered copper with a rolled rim, two brass handles, soap and a folded towel.",
      "The loudest medium prop. Every hit rings out across the plaza.", "cylinder", "metal")
def copper_washbasin():
    cu = M.copper()
    pr = [(0, .05), (.20, .05, .02), (.235, .0, .012), (.255, .0, .012), (.26, .055, .03), (.36, .16, .08), (.40, .33, .02), (.435, .345, .015),
          (.445, .365, .012), (.425, .385, .012), (.385, .37, .02), (.345, .18, .08), (.24, .075, .04), (0, .07)]
    lathe(rounded(pr, 4), cu, seg=52)
    for s in (-1, 1):
        tube([(s * .385, -.10, .27), (s * .47, -.085, .285), (s * .505, 0, .30), (s * .47, .085, .285), (s * .385, .10, .27)], .021, brass(),
             smooth=5, radii=[1.25, .9, 1.15, .9, 1.25])
        for t in (-1, 1):
            cyl(.036, .02, brass(), (s * .375, t * .10, .268), (0, s * 90, 0), bevel=.007, seg=16)
    cyl(.352, .012, M.liquid("#9fd4d6", glow=.02, rough=.03, clear=.55), (0, 0, .235), bevel=.002, seg=44)
    linen = M.canvas("#f4ead6", stripe="#c5352b", stripe_width=.05, weave=1.3)

    def towel(u, v):
        s = (v - .5) * .56
        x = -.10 + (u - .5) * .22
        yr = -math.sqrt(max(.0, .418 ** 2 - x * x))
        a = max(-1, min(1, s / .045))
        t = max(0, abs(s) - .045)
        y = yr + math.copysign(.040 * abs(a) ** .8, -s) * 1.0
        inward = -s > 0
        y += (t * .30 if inward else t * .10) * (1 if inward else 1)
        return (x + .006 * math.sin(v * 20), y + .008 * math.sin(u * 14 + v * 3), .405 - .028 * a * a - t * .95)

    sheet(8, 24, towel, .016, linen, soft=0)
    box(.105, .07, .045, M.smooth("#d9d98a", .35, sss=.3), (.13, -.06, .252), (3, 6, 40), bevel=.018, seg=4)


# ================================================================== tier 3


def _cheese(g, S):
    """Red wax outside, pale rind line, golden paste inside."""
    x, y, z = g.split(g.p)
    r = g.length(x, y)
    n = g.noise(g.p, 9.0 / S, 3.0)
    rind = g.most(g.step(.2255, .2275, r), g.step(.0805, .0825, g.absolute(z)))
    halo = g.most(g.step(.205, .226, r), g.step(.062, .080, g.absolute(z)))
    paste = g.mix(g.mix("#f0b63c", "#ffd873", g.step(.3, .7, n)), "#f7e3a0", g.mul(halo, .8))
    wax = g.mix("#a82420", "#d8443a", g.step(.3, .7, n))
    # Maker's mark pressed into the wax on top: two rings and a ring of notches
    mark = g.most(g.step(.0045, .003, g.absolute(g.sub(r, .150))), g.step(.004, .0027, g.absolute(g.sub(r, .085))))
    notch = g.mul(g.step(.018, .012, g.absolute(g.sub(r, .118))), g.step(.2, .5, g.sin(g.mul(g.angle(y, x), 22.0))))
    mark = g.mul(g.most(mark, notch), g.step(.080, .084, z))
    wax = g.mix(wax, "#7c1814", g.mul(mark, .8))
    col = g.mix(paste, wax, rind)
    M.finish(g, S, col, g.fmix(.5, .28, rind), 0.0, g.sub(g.mul(n, .5), mark), .6, g.tint(col, .01, .8, 1.3), None, None, .5, crease="#a05a30", sss=.25)


@prop(MAP, 3, "cheese-wheel", "Cheese wheel", 65,
      "A whole wheel in red wax with one wedge cut out to show the holes.",
      "Rolls downhill. Turn the cut side to the wall to look like a stool.", "cylinder", "fabric")
def cheese_wheel():
    m = M.Recipe("Cheese", _cheese, {})
    R, H = .235, .175
    body = lathe(rounded([(0, -H / 2), (R, -H / 2, .035), (R + .004, 0, .1), (R, H / 2, .035), (0, H / 2)], 4), m, seg=52, raw=True)
    cut = box(.40, .40, .4, m, bevel=0)
    # A wedge of about 55 degrees, facing the front
    cut.data.transform(__import__("mathutils").Matrix(((.46, .46, 0, 0), (-.888, .888, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
                       @ __import__("mathutils").Matrix.Translation((.2, .2, 0)))
    cut.data.transform(__import__("mathutils").Matrix.Rotation(math.radians(-62), 4, "Z"))
    a0 = math.radians(-62)
    holes = []
    for side, t, z, r in ((-1, .11, .02, .024), (-1, .17, -.035, .018), (-1, .06, -.03, .016), (1, .09, -.02, .022), (1, .16, .03, .026),
                          (1, .19, -.04, .014), (-1, .145, .045, .012), (1, .05, .035, .013)):
        a = a0 + side * math.radians(62.6)
        holes.append(ball(r, m, (math.cos(a) * t, math.sin(a) * t, z), sub=3))
    carve(body, [cut] + holes)
    moved([body], (0, 0, H / 2), (0, 0, 0))


@prop(MAP, 3, "rustic-bread", "Loaf of rustic bread", 60,
      "A dark-crusted country loaf with deep slashes and a dusting of flour.",
      "Small, round and slow to roll. Great on a table with real loaves.", "capsule", "fabric")
def rustic_bread():
    def m(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.p, 7.0 / S, 3.0)
        top = g.facing_up()
        col = g.mix("#a5561f", "#dd9a46", g.step(.3, .7, n))
        col = g.mix(col, "#7a3a14", g.mul(g.step(.1, .95, top), .45))
        sl = g.attr("cut", "Fac")
        col = g.mix(col, "#f0cf90", g.step(.25, .75, sl))
        fl = g.mul(g.step(.44, .62, g.noise(g.p, 11.0 / S, 4.0, .7)), g.step(.15, .8, top))
        col = g.mix(col, "#fbf0da", g.mul(g.mul(fl, .72), g.step(.7, .2, sl)))
        crumb = g.noise(g.p, 34.0 / S, 3.0)
        M.finish(g, S, col, .78, 0.0, g.add(g.mul(n, .8), g.mul(g.mul(crumb, sl), .8)), 1.4, "#e8b061", None, None, .5,
                 crease="#5a2e1a")

    q = []

    def shape(v):
        x, y = v.x, v.y
        d = 0
        for k in (-.52, 0, .52):
            u = y - k - x * .38
            w = math.exp(-(u / .085) ** 2)
            lip = math.exp(-((u - .17) / .07) ** 2)
            edge = max(0, 1 - (abs(x) / .80) ** 4) * max(0, v.z) ** .5
            d += (-.13 * w + .055 * lip) * edge
        n = v * (1 + d + .02 * math.sin(x * 9 + y * 5) * math.cos(v.z * 7))
        return V(n.x, n.y * (1 - .10 * n.x * n.x), n.z if n.z > 0 else n.z * .55)

    ob = ball(1, M.Recipe("Bread", m, {}), scale=(.155, .25, .15), sub=5, raw=True, grain="y", shape=shape)
    at = ob.data.attributes.new("cut", "FLOAT", "POINT").data
    for i, vv in enumerate(ob.data.vertices):
        x, y, z = vv.co.x / .155, vv.co.y / .25, vv.co.z / .15
        w = max(math.exp(-((y - k - x * .38) / .10) ** 2) for k in (-.52, 0, .52))
        at[i].value = w * (1 if z > .15 and abs(x) < .72 else 0) * max(0, min(1, (.80 - abs(x)) * 5))


@prop(MAP, 3, "hand-bell", "Brass hand bell", 60,
      "Polished brass with an engraved band and a turned oak handle.",
      "Rings when hit and gives a faint chime when you jump.", "capsule", "metal")
def hand_bell():
    b = brass()
    pr = curve([(0, .30), (.05, .30), (.09, .278), (.115, .2), (.133, .1), (.172, .03), (.19, 0), (.168, -.004), (.14, .03), (.11, .1),
                (.09, .2), (0, .262)], 5)
    lathe(pr, b, seg=48)
    for z, r, t in ((.058, .152, .006), (.175, .121, .005), (.205, .1165, .005)):
        hoop(r, t, b, (0, 0, z), n=40, seg=8)
    for i in range(18):
        a = TAU * i / 18
        ball(.0075, b, (math.cos(a) * .1185, math.sin(a) * .1185, .190), sub=1)
    tube([(0, 0, .22), (0, 0, .04)], .009, iron(), seg=8)
    ball(.034, iron(), (0, 0, .03), sub=2)
    lathe(rounded([(0, .29), (.050, .292, .006), (.050, .318, .008), (.030, .325), (0, .325)]), b, seg=24)
    lathe(curve([(0, .315), (.031, .32), (.028, .345), (.046, .41), (.041, .48), (.030, .52), (.046, .56), (.038, .60), (0, .612)], 4), oak("#9a5a2c"), seg=24)
    hoop(.031, .006, b, (0, 0, .522), n=20, seg=8)


@prop(MAP, 3, "olive-oil-bottle", "Glass olive oil bottle", 50,
      "Green blown glass, golden oil that sloshes, a cork, and a tied paper label.",
      "The oil keeps moving after you stop. Lock early.", "capsule", "glass")
def olive_oil_bottle():
    g_ = M.glass("#a8c98a", rough=.04)
    out = [(0, 0), (.088, 0, .018), (.098, .03, .03), (.098, .20, .04), (.070, .275, .03), (.031, .325, .02), (.029, .40), (.040, .405, .006),
           (.040, .43, .008), (.027, .432)]
    inn = [(.022, .425), (.022, .33, .02), (.060, .272, .03), (.088, .198, .04), (.088, .032, .02), (0, .022)]
    lathe(rounded(out + inn, 2), g_, seg=28)
    lathe(rounded([(0, .025), (.086, .034, .02), (.086, .197, .035), (.0635, .262, .01), (0, .262)], 2),
          M.liquid("#e0a81e", glow=.18, clear=.55), seg=28)
    cork = M.smooth("#c99a62", .9, bump=2.0, mottle=2.0)
    lathe(rounded([(0, .385), (.021, .385), (.023, .43), (.031, .468, .006), (0, .47)]), cork, seg=18, wobble=.04)

    def art(g, S, base):
        x, y, z = g.split(g.p)
        u, v = x, z
        frame = g.mul(g.step(.043, .0445, g.absolute(u)), g.step(.050, .0485, g.absolute(u)))
        fr2 = g.mul(g.step(.043, .0445, g.absolute(v)), g.step(.050, .0485, g.absolute(v)))
        ok = g.mul(g.step(.050, .0485, g.absolute(v)), g.step(.050, .0485, g.absolute(u)))
        col = g.mix(base, "#5d6b2c", g.mul(g.most(frame, fr2), ok))
        ol = g.length(g.mul(g.add(u, .012), 1.0), g.mul(g.sub(v, .004), .72))
        ol2 = g.length(g.mul(g.sub(u, .013), 1.0), g.mul(g.add(v, .006), .72))
        return g.mix(col, "#6b7a2e", g.most(g.step(.0125, .0115, ol), g.step(.0125, .0115, ol2)))

    R = .0995

    def lab(u, v):
        a = (u - .5) * 1.15
        return (R * math.sin(a), -R * math.cos(a), .06 + v * .11)

    ob = sheet(14, 2, lab, .003, M.paper(pattern=art), soft=0)
    at = ob.data.attributes["gco"].data
    for i, v in enumerate(ob.data.vertices):
        a = math.atan2(v.co.x, -v.co.y)
        at[i].vector = (a * R, 0, v.co.z - .115)
    tw = M.fibre("#c9a05c", .9)
    for k in range(3):
        hoop(.0325, .0045, tw, (0, 0, .335 + k * .008), n=20, seg=6)
    for s in (-1, 1):
        tube([(0, -.034, .343), (s * .03, -.046, .355), (s * .034, -.048, .325), (s * .004, -.036, .338)], .004, tw, smooth=4, seg=6)


@prop(MAP, 3, "painted-plate", "Folded-rim ceramic plate", 50,
      "Hand-painted majolica with a deep folded rim and lemons, on a small oak stand.",
      "The most fragile prop in the plaza, and the best on a crowded shelf.", "box", "ceramic", yaw=16, pitch=12, surface=dict(coat=1.0))
def painted_plate():
    def art(g, S, base):
        x, y, z = g.split(g.p)
        r, a = g.length(x, y), g.angle(y, x)
        col = "#f6ecd6"
        petals = g.absolute(g.sin(g.mul(a, 8.0)))
        rim = g.mul(g.step(.120, .124, r), g.step(.98, .90, g.absolute(g.sub(g.mul(g.sub(r, .128), 14.0), g.mul(petals, .8)))))
        col = g.mix(col, "#2b63c6", g.mul(g.step(.150, .152, g.add(r, g.mul(petals, .02))), g.step(.197, .195, r)))
        dots = g.step(.0080, .0070, g.length(g.sub(r, .1255), g.mul(g.sub(g.frac(g.mul(a, 12 / math.pi)), .5), .033)))
        col = g.mix(col, "#e2a93b", dots)
        for rr, w in ((.110, .0035), (.142, .003), (.200, .005)):
            col = g.mix(col, "#1d4aa0", g.step(w, w * .7, g.absolute(g.sub(r, rr))))

        def oval(cx, cy, rx, ry, rot, c, tip=0.0):
            nonlocal col
            cs, sn = math.cos(rot), math.sin(rot)
            dx, dy = g.sub(x, cx), g.sub(y, cy)
            u = g.add(g.mul(dx, cs), g.mul(dy, sn))
            v = g.sub(g.mul(dy, cs), g.mul(dx, sn))
            d = g.length(g.div(u, rx), g.div(v, ry))
            col = g.mix(col, g.tint(c, -.02, 1.1, .62), g.step(1.10, 1.04, d))
            col = g.mix(col, g.mix(g.tint(c, 0.0, .8, 1.25), c, g.step(-.4, .5, g.div(g.add(u, v), rx))), g.step(1.0, .94, d))

        for (cx, cy, rot) in ((-.058, .045, .7), (.062, .040, -.6), (0.0, -.075, 1.57), (-.066, -.030, 2.6), (.066, -.032, .5)):
            oval(cx, cy, .034, .014, rot, "#4f8a3a")
        oval(-.026, .030, .036, .027, .5, "#f2bf2c")
        oval(.030, .010, .036, .027, -.55, "#f6cb3a")
        oval(-.012, -.034, .036, .027, .15, "#eeb422")
        return col

    pr = [(0, .0), (.085, 0, .008), (.09, .012, .006), (.12, .018, .02), (.205, .055, .006), (.200, .064, .005), (.118, .030, .02), (0, .014)]
    pl = lathe(rounded(pr, 3), M.glazed("#f6ecd6", pattern=art, pool=.4), seg=96, raw=True)
    # Fold the rim into sixteen soft pleats
    for v in pl.data.vertices:
        r = math.hypot(v.co.x, v.co.y)
        k = max(0, (r - .118) / .087)
        a = math.atan2(v.co.y, v.co.x)
        v.co.z += .010 * k * math.cos(a * 16)
        f = 1 + .025 * k * math.cos(a * 16)
        v.co.x *= f
        v.co.y *= f
    moved([pl], (0, -.018, .222), (76, 0, 0))
    wood = oak("#a5652f")
    for s in (-1, 1):
        tube([(s * .085, -.085, .043), (s * .085, -.075, .018), (s * .085, 0, .016), (s * .085, .10, .014)], .0145, wood, smooth=3, radii=[.9, 1.1, 1, 1])
        tube([(s * .085, .035, .02), (s * .07, .055, .13), (s * .05, .068, .24)], .0135, wood, smooth=3)
    for y, z, w in ((.06, .15, .074), (.085, .016, .094)):
        tube([(-w, y, z), (w, y, z)], .0125, wood, seg=8)


@prop(MAP, 3, "watering-can", "Watering can", 70,
      "Cobalt enamel over sheet metal with a brass rose. Rims are chipped to the iron.",
      "Bright, so stay near the flower stalls where it belongs.", "box", "metal", yaw=24, surface=dict(coat=.6))
def watering_can():
    e = M.enamel("cobalt")
    lathe(rounded([(0, .0), (.125, 0, .012), (.128, .015, .008), (.120, .025, .004), (.108, .24, .01), (.112, .25, .006), (.112, .262, .006),
                   (.100, .262, .005), (.100, .22, .02), (0, .215)], 3), e, seg=40)
    hoop(.122, .007, e, (0, 0, .055), n=40, seg=8)
    hoop(.1135, .006, e, (0, 0, .19), n=40, seg=8)
    # Half cover over the front of the opening
    lathe(rounded([(0, .285), (.06, .282, .02), (.108, .258)][::-1], 3), e, seg=40)
    tube([(.09, 0, .06), (.18, 0, .115), (.255, 0, .235), (.315, 0, .325)], .030, e, smooth=5, radii=[1.35, 1.05, .8, .7], seg=14)
    lathe(rounded([(0, 0), (.022, 0), (.026, .03, .01), (.062, .075, .006), (.064, .086, .006), (0, .097)], 3), brass(), (.305, 0, .312), (0, 38, 0), seg=26)
    for i in range(14):
        k = i / 14 * TAU * 2.02
        r = .046 if i < 9 else .022
        d = V(math.cos(k * 1.0 if i < 9 else k * 1.6) * r, math.sin(k if i < 9 else k * 1.6) * r, .0905)
        moved([ball(.0052, iron(), d, sub=1)], (.305, 0, .312), (0, 38, 0))
    tube([(-.10, 0, .235), (-.185, 0, .25), (-.225, 0, .17), (-.185, 0, .075), (-.115, 0, .055)], .0165, e, smooth=6, flat=1.3)
    tube([(.075, 0, .262), (.05, 0, .345), (-.03, 0, .365), (-.085, 0, .32), (-.10, 0, .25)], .0155, e, smooth=6, flat=1.3)
    beam((.10, 0, .215), (.245, 0, .235), .010, .018, e, bevel=.003)


@prop(MAP, 3, "roof-tiles", "Cluster of terracotta roof tiles", 75,
      "Seven curved clay tiles in a leaning stack, dusted with lime and a little moss.",
      "At home on every roof and in every builder's corner. Clinks when it lands.", "box", "ceramic")
def roof_tiles():
    def tile(loc, rot, k):
        m = M.terracotta(("#cc8058", "#d58f64", "#bf7450", "#dca077")[k % 4], rings=.2, dust=1.0, moss=.9)
        L, r0, r1, t = .40, .085, .108, .020
        n = 20
        out = [(math.pi * (.04 + .92 * i / n)) for i in range(n + 1)]
        bm_pts = [(math.cos(a), math.sin(a)) for a in out]
        sec = [(c * (1 + t / .1 / 2), s * (1 + t / .1 / 2)) for c, s in bm_pts] + [(c * (1 - t / .1 / 2), s * (1 - t / .1 / 2)) for c, s in bm_pts[::-1]]

        def bend(v):
            f = (v.z + L / 2) / L
            r = r0 + (r1 - r0) * f
            return V(v.x * r, v.y * r, v.z)

        return plate(sec, L, m, loc, rot, bevel=.055 * .1, bend=bend, grain="z", seg=2)

    q = rng()
    for i in range(5):
        tile((q.uniform(-.012, .012), 0, -.012 + i * .037), (90, 0, q.uniform(-7, 7)), i)
    moved(group(lambda: tile((0, 0, 0), (90, 0, 0), 5)), (.165, -.03, -.015), (0, 0, 24))
    moved(group(lambda: tile((0, 0, 0), (0, 0, 0), 6)), (-.165, -.01, .195), (12, 14, 104))
