"""Map 2: The clockwork toy workshop. 19 props."""
import math

from mathutils import Matrix, Vector

from kit import materials as M
from kit.bits import aim, folded_cloth, handle_arc, scatter_ball
from kit.catalog import prop
from kit.shapes import (TAU, V, ball, beam, bolt, box, carve, circle, curve, cyl, gear, group, hoop, lathe, leaf, melt,
                        moved, plate, ring, rng, rope, rounded, sheet, smooth2d, tube)

MAP = "workshop"
iron, brass, oak, timber, steel = M.iron, M.brass, M.oak, M.timber, M.steel
INK = "#2b1d16"


def star(n, r, r2=None, turn=90):
    r2 = r2 or r * .45
    return [((r if i % 2 == 0 else r2) * math.cos(math.radians(turn) + math.pi * i / n),
             (r if i % 2 == 0 else r2) * math.sin(math.radians(turn) + math.pi * i / n)) for i in range(n * 2)]


# ================================================================== tier 1


def _dapple(g, S, base):
    """Soft grey dapples over cream, like an old fairground horse."""
    d = g.cells(g.p, 9.5, "SMOOTH_F1", .3)
    n = g.noise(g.p, 2.2, 2.0)
    m = g.mul(g.step(.40, .20, d), g.step(.42, .60, n))
    return g.mix(g.mix(base, "#cdb79a", g.step(.45, .7, n)), "#fff3dc", m)


@prop(MAP, 1, "rocking-horse", "Giant wooden rocking horse", 190,
      "Dappled cream paint over carved wood, a cherry saddle, brass studs and a rope mane.",
      "Rocks for a second after you lock, so settle early.", "box", yaw=38)
def rocking_horse():
    coat = M.painted("cream", pattern=_dapple, chips=.30, rough=.42)
    red, blue = M.painted("cherry", chips=.4), M.painted("cobalt", chips=.4)
    any_ = coat

    def blob():
        ball(1, any_, (0, 0, .98), scale=(.44, .235, .25), sub=3)
        ball(1, any_, (-.27, 0, .98), scale=(.24, .24, .26), sub=3)
        ball(1, any_, (.28, 0, 1.0), scale=(.22, .22, .26), sub=3)
        tube([(.30, 0, 1.05), (.47, 0, 1.28), (.58, 0, 1.50)], .15, any_, smooth=4, radii=[1.35, 1.0, .85], seg=14)
        ball(1, any_, (.63, 0, 1.56), (0, 28, 0), scale=(.165, .115, .135), sub=3)
        tube([(.66, 0, 1.56), (.80, 0, 1.44), (.865, 0, 1.375)], .10, any_, smooth=3, radii=[1.05, .80, .86], seg=14)
        for s in (-1, 1):
            tube([(.555, s * .06, 1.66), (.535, s * .078, 1.775)], .036, any_, radii=[1.1, .5], smooth=2)
            tube([(.33, s * .13, .92), (.47, s * .16, .66), (.60, s * .17, .40), (.65, s * .17, .24)], .075, any_, smooth=4,
                 radii=[1.5, 1.0, .72, .82])
            tube([(-.33, s * .13, .92), (-.41, s * .16, .68), (-.55, s * .17, .44), (-.63, s * .17, .24)], .08, any_, smooth=4,
                 radii=[1.65, 1.05, .70, .80])

    melt(group(blob), .021, coat, smooth=9, faces=9000)
    for s in (-1, 1):  # rockers
        def arc(t, o=0):
            a = -math.pi / 2 + t * .72
            R = 1.62
            return (R * math.cos(a) * 1.0, 1.70 + R * math.sin(a) + o)
        pts = [arc(t / 12, .0) for t in range(-12, 13)] + [arc(t / 12, .125 - .03 * abs(t / 12)) for t in range(12, -13, -1)]
        plate(pts, .075, red, (0, s * .19, -.08), (90, 0, 0), bevel=.018, seg=3, grain="x")
        for x in (-.63, .645):
            cyl(.085, .085, M.smooth(INK, .3), (x, s * .17, .165), r2=.066, bevel=.014, seg=18)
        for x in (-.90, -.32, .32, .90):
            z = 1.70 - math.sqrt(1.62 ** 2 - x * x) - .02
            bolt((x, s * .229, z), brass(), .022, (-90 * s, 0, 0))
    for x in (-.84, -.05, .85):
        z = 1.70 - math.sqrt(1.62 ** 2 - x * x) + .03
        box(.11, .44, .05, blue, (x, 0, z), (0, -math.degrees(math.asin(x / 1.62)), 0), bevel=.014, seg=3)
    # Saddle, blanket and girth
    def blanket(u, v):
        a = (v - .5) * 2.5
        x = (u - .5) * .50
        k = 1.0 + .02 * math.sin(u * 9)
        return (x, math.sin(a) * .262 * k, .985 + math.cos(a) * .282 * k)

    sheet(10, 22, blanket, .022, M.canvas("cobalt", stripe="#f3c14a", stripe_width=.062, axis=1, weave=1.2), soft=0)
    melt(group(lambda: (ball(1, red, (0, 0, 1.262), scale=(.20, .155, .050), sub=3), ball(1, red, (-.17, 0, 1.31), scale=(.055, .15, .085), sub=3),
                        ball(1, red, (.155, 0, 1.31), scale=(.05, .075, .075), sub=3))), .012, M.leather("#b03a28"), smooth=6, faces=2600)
    tube([(0, math.sin(a) * .275, .985 + math.cos(a) * .295) for a in [TAU * i / 28 for i in range(28)]], .021, M.leather(), closed=True, flat=.5, seg=8)
    for s in (-1, 1):
        tube([(.0, s * .272, 1.05), (.02, s * .30, .86), (.02, s * .30, .80)], .013, M.leather(), smooth=3)
        hoop(.055, .013, brass(), (.02, s * .302, .745), (90, 0, 90), n=20, seg=8)
        ball(.026, M.smooth("#1c1512", .12, coat=1.0), (.688, s * .098, 1.585), sub=2)
        ball(.0085, M.smooth("#ffffff", .2), (.700, s * .119, 1.597), sub=1)
        ball(.012, M.smooth("#7a4a3a", .5), (.885, s * .040, 1.375), sub=1)
        hoop(.030, .0075, brass(), (.765, s * .098, 1.445), (90, 0, 0), n=16, seg=6)
        tube([(.765, s * .10, 1.475), (.70, s * .118, 1.52), (.60, s * .125, 1.60), (.56, s * .09, 1.665)], .0125, M.leather("#b03a28"), smooth=3, flat=.5)
        tube([(.765, s * .10, 1.445), (.60, s * .16, 1.36), (.35, s * .17, 1.33), (.17, s * .07, 1.33)], .0105, M.leather("#b03a28"), smooth=4, flat=.6)
    tube([(.795, math.cos(a) * .098, 1.448 + math.sin(a) * .09) for a in [TAU * i / 20 for i in range(20)]], .0125, M.leather("#b03a28"), closed=True, flat=.6, seg=8)
    hair = M.fibre("#e0a53e", .8, scale=.7)
    for i in range(11):  # mane
        t = i / 10
        x, z = .645 - .34 * t - .05 * t * t, 1.70 - .46 * t
        for s in (-1, 1):
            j = rng().uniform(-.02, .02)
            tube([(x, 0, z), (x - .05, s * .085, z + .012), (x - .075 + j, s * .155, z - .085), (x - .045 + j, s * .165, z - .19)], .031, hair, smooth=3,
                 radii=[1, 1.15, 1, .35], seg=8)
    for a in (-.05, .0, .05):
        tube([(.655, a, 1.70), (.72, a * 1.4, 1.685), (.755, a * 1.5, 1.60)], .026, hair, smooth=3, radii=[1, 1, .3], seg=8)
    for i in range(7):  # tail
        a = TAU * i / 7
        c, s = math.cos(a) * .035, math.sin(a) * .045
        tube([(-.47, s * .4, 1.09 + c * .4), (-.62, s, 1.12 + c), (-.72, s * 1.7, .96 + c), (-.72, s * 1.9, .70), (-.67, s * .8, .56)], .034, hair, smooth=4,
             radii=[.8, 1.1, 1.2, .9, .25], seg=8)
    hoop(.052, .014, M.leather("#b03a28"), (-.55, 0, 1.115), (0, 80, 0), n=18, seg=8)


def _trunk(L, W, H, cover, slat, strap, label):
    metal = brass()
    box(L, W, H * .70, cover, (0, 0, H * .35), bevel=.03, seg=3, grain="x")
    box(L + .012, W + .012, H * .30, cover, (0, 0, H * .85), bevel=.05, seg=4, grain="x")
    for z in (H * .69,):
        box(L + .03, W + .03, .035, metal, (0, 0, z), bevel=.008)
    for y in (-W * .27, W * .27):  # slats over the lid
        box(L + .02, .085, .034, slat, (0, y, H + .006), bevel=.009)
    for s in (-1, 1):
        for z in (H * .17, H * .52):
            box(L + .02, .03, .075, slat, (0, s * (W / 2 + .008), z), bevel=.009)
        for y in (-W * .27, W * .27):
            box(.03, .085, H * .6, slat, (s * (L / 2 + .006), y, H * .34), bevel=.009)
        # end handles
        tube([(s * (L / 2 + .015), -.085, H * .52), (s * (L / 2 + .055), -.06, H * .50), (s * (L / 2 + .06), 0, H * .49),
              (s * (L / 2 + .055), .06, H * .50), (s * (L / 2 + .015), .085, H * .52)], .018, strap, smooth=4)
        for t in (-1, 1):
            cyl(.028, .018, metal, (s * (L / 2 + .004), t * .088, H * .52), (0, s * 90, 0), bevel=.005, seg=14)
    for x in (-L * .30, L * .30):  # leather straps with buckles
        w = .068
        for y, z, a, b in ((0, H + .026, W + .03, 0), ):
            box(w, W + .05, .014, strap, (x, 0, H + .026), bevel=.004, grain="y")
        for s in (-1, 1):
            box(w, .014, H + .02, strap, (x, s * (W / 2 + .030), H / 2 + .016), bevel=.004, grain="z")
        box(w + .036, .018, .085, metal, (x, -W / 2 - .037, H * .60), bevel=.005)
        box(w - .006, .024, .046, strap, (x, -W / 2 - .037, H * .60), bevel=.004)
        box(.012, .012, .066, metal, (x, -W / 2 - .050, H * .60), bevel=.003)
    for sx in (-1, 1):  # corner caps
        for sy in (-1, 1):
            for z in (.05, H - .045):
                box(.12, .12, .10, metal, (sx * (L / 2 - .042), sy * (W / 2 - .042), z), bevel=.034, seg=4)
                bolt((sx * (L / 2 + .016), sy * (W / 2 - .05), z), metal, .011, (0, sx * 90, 0))
                bolt((sx * (L / 2 - .05), sy * (W / 2 + .016), z), metal, .011, (sy * -90, 0, 0))
    box(.13, .022, .15, metal, (0, -W / 2 - .014, H * .66), bevel=.008)
    cyl(.026, .014, iron(), (0, -W / 2 - .022, H * .63), (90, 0, 0), bevel=.004, seg=14)
    for (x, z, r, c, k) in label:
        cyl(r, .006, M.paper(c), (x, -W / 2 - .001, z), (90, 0, 0), bevel=.001, seg=24) if k == "o" else \
            box(r * 2, .006, r * 1.4, M.paper(c), (x, -W / 2 - .002, z), (0, k, 0), bevel=.001)


@prop(MAP, 1, "steamer-trunk", "Stacked steamer trunks", 180,
      "Teal canvas and red leather trunks with oak slats, brass corners and travel stickers.",
      "A solid block with no gaps. Nobody can see through it.", "box")
def steamer_trunk():
    _trunk(1.20, .66, .58, M.canvas("teal", weave=.8, sheen=.2), oak(), M.leather(),
           [(-.17, .27, .062, "#f0d9a0", "o"), (.17, .22, .07, "#e0693f", 7)])
    moved(group(lambda: _trunk(.88, .50, .40, M.leather("#b5402c", rough=.45), oak("#c98a4c"), M.leather("#6d3a20"),
                               [(.12, .15, .055, "#8fc0b8", -9)])), (-.06, .0, .612), (0, 0, 9))


@prop(MAP, 1, "gear-housing", "Brass gear housing", 200,
      "Meshing brass and copper gears inside a riveted ring, on an oak plinth.",
      "Your gears turn slowly while you move and stop when you lock.", "box", "metal", yaw=20)
def gear_housing():
    br, cu, ir = brass(), M.copper(hammer=0, brush=.3, tarnish=.4), iron()
    wood = oak("#8f5228")
    box(1.10, .52, .13, wood, (0, 0, .065), bevel=.03, seg=3)
    box(.96, .42, .09, wood, (0, 0, .17), bevel=.025, seg=3)
    R, cz = .55, .80
    for y in (-.155, .155):
        moved(group(lambda: ring(R, .075, .06, br, (0, 0, -.03), seg=64, bevel=.014)), (0, y, cz), (90, 0, 0))
        for i in range(20):
            a = TAU * i / 20
            s = 1 if y > 0 else -1
            bolt((math.cos(a) * (R + .037), y + s * .030, cz + math.sin(a) * (R + .037)), br, .017, (-90 * s, 0, 0))
    moved(group(lambda: ring(R + .018, .035, .30, M.enamel("teal", rough=.35), (0, 0, -.15), seg=64)), (0, 0, cz), (90, 0, 0))
    for s in (-1, 1):
        plate([(-.09, 0), (.13, 0), (.10, .20), (.02, .36), (-.05, .36)], .30, ir, (s * .43, 0, .20), (90, 0, 0) if s < 0 else (90, 0, 180), bevel=.02, seg=3)
    moved(group(lambda: cyl(R + .01, .03, M.steel("#6d6a70", rough=.45, brush=.6), seg=56, bevel=.004)), (0, .14, cz), (90, 0, 0))
    # A train of gears that really mesh: the pitch radii touch
    def g_(r, t, w, mat, x, z, y, spokes=5, hub=None, turn=0):
        moved(gear(r, t, w, mat, spokes=spokes, hub_mat=hub), (x, y, z), (90, turn, 0))
    g_(.255, 18, .075, br, -.17, cz - .10, -.03, 6, ir)
    g_(.150, 11, .075, cu, .235, cz - .235, -.03, 4, br, 9)
    g_(.175, 13, .070, ir, .165, cz + .215, -.045, 5, br, 4)
    g_(.105, 8, .070, br, -.185, cz + .315, .03, 4, cu)
    g_(.095, 8, .065, cu, .385, cz + .03, .03, 4, ir, 11)
    for x, z in ((-.17, cz - .10), (.235, cz - .235), (.165, cz + .215)):
        cyl(.022, .36, ir, (x, .16, z), (90, 0, 0), bevel=.006, seg=14)
        moved(star_nut(br), (x, -.115, z), (90, 0, 0))
    for a in (45, 135):  # brace
        beam((math.cos(math.radians(a)) * R, .10, cz + math.sin(math.radians(a)) * R),
             (-math.cos(math.radians(a)) * R, .10, cz - math.sin(math.radians(a)) * R), .055, .025, br, up=(0, 1, 0), bevel=.007)
    # Winding crank and a little pressure dial
    tube([(R + .04, 0, cz), (R + .15, 0, cz)], .030, ir)
    beam((R + .13, 0, cz), (R + .13, 0, cz - .19), .05, .028, br, up=(1, 0, 0), bevel=.01)
    lathe(curve([(0, 0), (.028, .005), (.034, .06), (.024, .11), (0, .12)], 3), M.painted("cherry"), (R + .135, 0, cz - .175), (0, 90, 0), seg=18)
    cyl(.045, .10, br, (0, 0, cz + R + .06), bevel=.012, seg=20)
    moved(group(lambda: (cyl(.105, .05, br, bevel=.014, seg=32), cyl(.086, .054, M.paper("#f4e6c4"), bevel=.002, seg=28))), (0, -.01, cz + R + .245), (90, 0, 0))
    beam((0, -.068, cz + R + .245), (.045, -.068, cz + R + .30), .014, .006, M.smooth("cherry"), up=(0, 1, 0), bevel=.002)


def star_nut(mat):
    return group(lambda: lathe(rounded([(0, 0), (.040, 0), (.040, .022, .006), (0, .026)]), mat, seg=6))


def _seascape(g, S, base):
    """A small oil painting of the harbor at sunset."""
    x, y, z = g.split(g.p)  # x across, z up, metres from the centre
    n = g.noise(g.vec(g.mul(x, 3.0), 0.0, g.mul(z, 14.0)), 2.2, 3.0, .6)
    f = g.noise(g.vec(g.mul(x, 9.0), 0.0, g.mul(z, 9.0)), 3.0, 3.0, .6)
    zz = g.add(z, g.mul(g.sub(n, .5), .05))
    sky = g.mix(g.mix("#f7c15a", "#ee7f4a", g.step(-.02, .12, zz)), "#5f7fb8", g.step(.08, .30, zz))
    sun = g.step(.072, .064, g.length(g.sub(x, .07), g.sub(z, .045)))
    sky = g.mix(sky, "#fff0b8", sun)
    sea = g.mix("#1f6f86", "#f2a95c", g.mul(g.step(.42, .62, n), g.step(.16, .0, g.absolute(g.sub(x, .07)))))
    sea = g.mix(sea, "#174f6b", g.step(-.08, -.30, z))
    col = g.mix(sea, sky, g.step(-.012, -.004, z))
    hill = g.sub(g.mul(g.sin(g.add(g.mul(x, 11.0), 1.4)), .035), .0)
    m = g.mul(g.step(.004, -.004, g.sub(z, g.add(hill, .035))), g.mul(g.step(-.012, -.004, z), g.step(-.02, -.05, x)))
    col = g.mix(col, "#7a4a6a", m)

    def tri(cx, cz, w, h, c):
        nonlocal col
        k = g.div(g.sub(z, cz), h)
        t = g.mul(g.mul(g.step(-.01, .02, k), g.step(1.0, .98, k)), g.step(.004, -.002, g.sub(g.absolute(g.sub(x, cx)), g.mul(g.inv(k), w))))
        col = g.mix(col, c, t)
    tri(-.10, -.085, .062, .17, "#fff1d6")
    tri(-.055, -.085, .035, .12, "#e4502b")
    hull = g.mul(g.step(-.125, -.12, z), g.mul(g.step(-.088, -.094, z), g.step(.085, .078, g.absolute(g.add(x, .085)))))
    col = g.mix(col, "#5a2f1c", hull)
    return g.mix(col, g.tint(col, 0.0, 1.05, 1.35), g.mul(g.step(.5, .75, f), .35))


@prop(MAP, 1, "easel", "Wooden easel", 150,
      "A paint-spotted oak easel holding a half-dry harbor sunset.",
      "Thin from the side. Face the canvas toward the door.", "box", yaw=-24)
def easel():
    w = oak("#c08a50", lines=.8)
    tilt = 10
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))

    def lean(x, z, y=0.0):
        return (x, y * c + z * s - .12, z * c - y * s)

    for k in (-1, 1):
        beam(lean(k * .40, 0), lean(k * .10, 1.72), .062, .045, w, up=(0, 1, 0), bevel=.012, seg=3)
    beam((0, .52, 0), lean(0, 1.58, .03), .058, .045, w, up=(0, 1, 0), bevel=.012, seg=3)
    beam(lean(0, .52, -.02), lean(0, 1.83, -.02), .066, .038, w, up=(0, 1, 0), bevel=.012, seg=3)
    beam(lean(-.36, .34), lean(.36, .34), .062, .038, w, up=(0, 1, 0), bevel=.012, seg=3)
    beam(lean(-.17, 1.45), lean(.17, 1.45), .055, .036, w, up=(0, 1, 0), bevel=.012, seg=3)
    beam(lean(-.43, .60, -.075), lean(.43, .60, -.075), .105, .036, w, up=(0, 0, 1), bevel=.012, seg=3)
    beam(lean(-.43, .632, -.122), lean(.43, .632, -.122), .035, .018, w, up=(0, 0, 1), bevel=.006)
    beam(lean(-.06, 1.415, -.055), lean(.06, 1.415, -.055), .06, .07, w, up=(0, 0, 1), bevel=.012, seg=3)
    for k, z in ((1, .60), (1, 1.45)):
        moved(group(lambda: (cyl(.030, .03, brass(), bevel=.008, seg=16), box(.085, .022, .018, brass(), (0, 0, .034), bevel=.006))),
              lean(0, z - .07, -.045), (90 + tilt, 0, 0))
    # Canvas on stretcher bars
    cw, ch, cz = .84, .74, .632 + .37
    ob = box(cw, .035, ch, M.canvas("cream", pattern=_seascape, weave=1.3, sheen=0.0, rough=.55), bevel=.008, seg=2, raw=True, grain="z")
    moved([ob], lean(0, cz, -.085), (-tilt, 0, 0))
    # Paint daubs on the tray, and a rag
    for x, col in ((-.30, "cherry"), (-.22, "#f2bf2c"), (-.145, "cobalt"), (-.07, "teal")):
        ball(1, M.smooth(col, .12, coat=1.0), lean(x, .622, -.085), scale=(.030, .024, .013), sub=2)
    tube([lean(.05, .634, -.09), lean(.36, .636, -.082)], .0085, M.painted("cherry"), radii=[1.2, .8])
    tube([lean(.05, .634, -.09), lean(.0, .634, -.092)], .013, M.fibre("#e8d9b8"), radii=[1, .4], smooth=2)


@prop(MAP, 1, "velvet-armchair", "Plush velvet armchair", 190,
      "Deep teal velvet with buttoned back, brass studs and turned oak feet.",
      "The quietest large prop. Velvet swallows footsteps and hits.", "box", "fabric", surface=dict(sheen=.8))
def velvet_armchair():
    v = M.velvet("#1c8a80")
    W, D = .98, .90
    fat = dict(seg=5)
    box(W * .92, D * .82, .26, v, (0, .02, .27), bevel=.07, cuts=(4, 4, 1), **fat)  # base

    def cushion(p):
        k = 1 - (p.x / .33) ** 2 * .5 - (p.y / .33) ** 2 * .4
        return V(p.x, p.y, p.z + (.045 * max(0, k) if p.z > 0 else 0))
    box(.62, .66, .19, v, (0, -.065, .485), bevel=.080, cuts=(7, 7, 1), bend=cushion, **fat)

    def backb(p):
        z = p.z + .42
        out = .06 * (z / .84) ** 2
        wing = .10 * (abs(p.x) / .42) ** 3
        return V(p.x * (1 + .10 * math.sin(math.pi * z / .84)), p.y + out - wing * 1.0, p.z + .055 * (1 - (p.x / .42) ** 2) * (z / .84))
    back = box(.80, .20, .84, v, (0, .335, .80), (-7, 0, 0), bevel=.09, cuts=(17, 1, 15), bend=backb, **fat)
    # Button tufting: press dimples into the front face
    m = Matrix.Translation((0, .335, .80)) @ Matrix.Rotation(math.radians(-7), 4, "X")
    dots = [(x, z) for j, z in enumerate((-.10, .07, .24)) for x in ((-.21, 0, .21) if j % 2 == 0 else (-.105, .105))]
    inv = m.inverted()
    for vt in back.data.vertices:
        q = inv @ vt.co
        if q.y < .02:
            d = sum(math.exp(-((q.x - x) ** 2 + (q.z - z) ** 2) / .0032) for x, z in dots)
            q.y += .048 * d
            vt.co = m @ q
    for x, z in dots:
        p = m @ V(x * 1.06, -.082 + .03 * (z / .42), z + .03)
        ball(.017, brass(), (p.x, p.y - .012, p.z), scale=(1, .6, 1), sub=2)
    for s in (-1, 1):  # rolled arms
        box(.185, .74, .30, v, (s * .405, -.03, .48), bevel=.06, cuts=(1, 4, 1), **fat)
        lathe(rounded([(0, -.40), (.115, -.40, .035), (.120, -.2), (.115, .32, .04), (0, .32)], 5), v, (s * .425, -.03, .665), (-90, 0, 0), seg=28, centre_grain=True)
        lathe(rounded([(0, 0), (.080, 0), (.080, .012, .005), (.02, .022), (0, .022)]), brass(), (s * .425, -.428, .665), (90, 0, 0), seg=26)
        for i in range(9):
            z = .20 + i * .040
            if z > .36:
                bolt((s * .468, -.398, z), brass(), .0125, (90, 0, 0))
                bolt((s * .342, -.398, z), brass(), .0125, (90, 0, 0))
        for y in (-.32, .34):
            lathe(curve([(0, 0), (.034, .0), (.040, .03), (.028, .055), (.055, .10), (.050, .16), (0, .165)], 4), oak("#7a4522"), (s * .37, y, 0), seg=20)
    for i in range(16):
        bolt((-.32 + i * .0427, -.352, .165), brass(), .0125, (90, 0, 0))
    ob = box(.36, .15, .36, M.velvet("#d8973a"), (.10, .115, .73), (-20, 14, 8), bevel=.07, seg=5, cuts=(5, 1, 5),
             bend=lambda p: V(p.x * (1 - .16 * (p.z / .18) ** 2 * 0 + .10 * (abs(p.z) / .18) ** 2), p.y * (1.25 - .8 * max(abs(p.x), abs(p.z)) / .18), p.z * (1 + .10 * (abs(p.x) / .18) ** 2)))


@prop(MAP, 1, "giant-toolbox", "Giant toolbox", 185,
      "Chipped cherry enamel, steel latches and an oak carry bar, with tools poking out.",
      "Rattles when you run. The tools make a good crown of clutter.", "box", "metal")
def giant_toolbox():
    red, st = M.enamel("cherry", chips=.42, rough=.28), steel()
    L, W, H = 1.25, .58, .50
    box(L, W, .035, red, (0, 0, .05), bevel=.012)
    for s in (-1, 1):
        box(L, .032, H, red, (0, s * W / 2, .05 + H / 2), bevel=.012, seg=3)
        box(L - .16, .018, H * .52, red, (0, s * (W / 2 + .014), .05 + H * .46), bevel=.009, seg=3)
        plate([(-W / 2 - .012, 0), (W / 2 + .012, 0), (W / 2 + .012, H), (.10, H + .34), (-.10, H + .34), (-W / 2 - .012, H)], .036, red, (s * L / 2, 0, .05),
              (90, 0, 90), bevel=.012, seg=3)
        ring(.052, .016, .05, st, (s * (L / 2 + .022) - .025, 0, .05 + H + .26), (0, 90, 0) if False else (0, 0, 0), seg=22) if False else None
        cyl(.062, .028, st, (s * (L / 2 + .012), 0, .05 + H + .255), (0, s * 90, 0), bevel=.008, seg=22)
        for sy in (-1, 1):
            box(.075, .075, .07, iron(), (s * (L / 2 - .07), sy * (W / 2 - .06), .035), bevel=.018, seg=3)
            box(.13, .040, .13, st, (s * (L / 2 - .045), sy * (W / 2 + .004), .115), bevel=.011)
            box(.040, .13, .13, st, (s * (L / 2 + .004), sy * (W / 2 - .045), .115), bevel=.011)
            for z in (.085, .145):
                bolt((s * (L / 2 - .045), sy * (W / 2 + .024), z), st, .012, (-90 * sy, 0, 0))
        moved(group(lambda: (box(.12, .03, .16, st, bevel=.010, seg=3), box(.075, .035, .09, brass(), (0, -.012, -.055), bevel=.010, seg=3),
                             hoop(.026, .008, st, (0, -.03, -.065), (90, 0, 0), n=16, seg=6))), (s * .31, -W / 2 - .032, .05 + H - .06))
    lathe(curve([(.046, -L / 2 - .01), (.046, -.40), (.040, -.30), (.050, -.18), (.053, 0), (.050, .18), (.040, .30), (.046, .40), (.046, L / 2 + .01)], 4),
          oak(), (0, 0, .05 + H + .255), (0, 90, 0), seg=22)
    # Tray of tools
    box(L - .06, W - .05, .03, M.smooth("#4a3328", .9), (0, 0, .05 + H * .74), bevel=.004)
    z0 = .05 + H * .72
    # hammer
    moved(group(lambda: (tube([(0, 0, -.12), (0, 0, .33)], .026, oak(), radii=[1.2, .9]), cyl(.050, .10, st, (.03, 0, .36), (0, 90, 0), bevel=.012, seg=18),
                         cyl(.036, .07, st, (-.04, 0, .36), (0, 90, 0), bevel=.006, seg=16),
                         plate([(-.15, .03), (-.02, .036), (-.02, -.036), (-.08, -.03), (-.16, -.005)], .05, st, (0, 0, .36), (90, 0, 0), bevel=.010))), (-.36, .10, z0 + .10), (8, 16, 24))
    # wrench
    wr = [(-.030, -.22), (.030, -.22), (.028, .14), (.075, .19), (.082, .27), (.040, .31), (.030, .235), (-.030, .235), (-.040, .31), (-.082, .27), (-.075, .19), (-.028, .14)]
    plate(wr, .034, st, (-.09, -.06, z0 + .18), (78, 0, -18), bevel=.010, seg=3)
    # saw
    sw = [(-.05, -.30)] + [(-.09 - .0 + (.014 if i % 2 else 0), -.26 + i * .030) for i in range(18)] + [(-.03, .28), (.065, .22), (.09, -.30)]
    plate(sw, .012, st, (.36, .08, z0 + .23), (90, 12, 10), bevel=.003)
    # screwdriver and pencil
    moved(group(lambda: (lathe(curve([(0, .30), (.030, .29), (.036, .22), (.030, .14), (.036, .10), (.018, .08), (0, .08)][::-1], 3), M.smooth("#f0b32c", .25, coat=1), seg=18, flute=(8, .05)),
                         tube([(0, 0, -.1), (0, 0, .09)], .010, st))), (.10, .12, z0 + .11), (-10, -14, 0))
    moved(group(lambda: (tube([(0, 0, -.1), (0, 0, .24)], .020, M.painted("#f2bf2c"), seg=6), lathe([(.0198, .24), (.007, .285), (0, .29)], timber("#e6c08a"), seg=12),
                         )), (.20, -.10, z0 + .12), (14, 10, 0))


# ================================================================== tier 2


@prop(MAP, 2, "paint-bucket", "Paint bucket", 110,
      "A steel pail with cobalt paint run thick and glossy over the lid and down the sides.",
      "Leaves a few painted footprints for the first two seconds.", "cylinder", "metal")
def paint_bucket():
    st = steel(rough=.36)
    R0, R1, H = .215, .245, .46
    lathe(rounded([(0, 0), (R0, 0, .012), (R0 + .008, .015, .006), (R0 + .002, .03), (R0 + (R1 - R0) * .32, .15, .003), (R0 + (R1 - R0) * .32 + .010, .158, .004),
                   (R0 + (R1 - R0) * .36, .170, .003), (R1, H - .02), (R1 + .016, H - .014, .006), (R1 + .016, H + .008, .006), (R1 - .01, H + .010), (0, H + .004)], 3), st, seg=48)
    paint = M.smooth("cobalt", .07, coat=1.0, bump=.25, mottle=.8)
    q = rng()
    # Each run of paint has its own length. A smooth curve joins them.
    n = 150
    lens = []
    drops = [(TAU * (i + q.uniform(-.22, .22)) / 10, q.uniform(.10, .33), q.uniform(.12, .17)) for i in range(10)]
    for i in range(n):
        a = TAU * i / n
        L = .045
        for c, l, w in drops:
            d = (a - c + math.pi) % TAU - math.pi
            L = max(L, .045 + l * math.sqrt(max(0, 1 - (d / w) ** 2)) ** .8 if abs(d) < w else 0)
        k = [abs((a - c + math.pi) % TAU - math.pi) / w for c, l, w in drops]
        L += .030 * math.exp(-((min(k) - 1) / .35) ** 2) if min(k) > 1 else .030
        lens.append(L)

    def rad(z):
        return R1 - (R1 - R0) * (H - z) / H

    prof = [(0, .024), (.10, .026), (.19, .022), (.235, .020), (.262, .014), (.272, .002)]
    side = [(t, None) for t in (.10, .25, .45, .65, .82, .93, 1.0)]
    pts = [V(r, H + z) for r, z in prof] + [V(.3, H - .02 - .01 * k) for k in range(len(side))] + [V(.28, H - .2), V(.2, H - .2)]
    ob = lathe(pts, paint, seg=n)
    me = ob.data
    k = 1  # ring 0 is the centre point
    for ring_i in range(1, len(pts)):
        for i in range(n):
            a = TAU * i / n
            v = me.vertices[k]
            k += 1
            j = ring_i - len(prof)
            if j < 0:
                r = pts[ring_i].x
                v.co.z += .004 * math.sin(a * 3 + r * 20)
                continue
            if j < len(side):
                t = side[j][0]
                z = H - lens[i] * t
                fat = .020 + .012 * t * min(1, lens[i] / .15)
                if t > .99:
                    fat *= .45
                r = rad(z) + fat + (.012 if z > H - .025 else 0)
            else:
                z = H - lens[i] * (.99 if j == len(side) else .8)
                r = rad(z) - .01
            v.co = V(r * math.cos(a), r * math.sin(a), z)
    me.update()
    for s in (-1, 1):
        cyl(.030, .025, st, (s * (R1 - .010), 0, H - .09), (0, s * 90, 0), bevel=.008, seg=16)
    tube([(s * .275 if abs(s) == 1 else 0, y, z) for s, y, z in ((-1, 0, H - .09),)] + [(-.285, -.05, H - .06), (-.20, -.24, H + .02), (0, -.315, H + .045), (.20, -.24, H + .02), (.285, -.05, H - .06), (.275, 0, H - .09)],
         .0095, st, smooth=5, seg=8)
    lathe(curve([(0, -.075), (.019, -.07), (.024, 0), (.019, .07), (0, .075)], 4), oak(), (0, -.313, H + .045), (0, 90, 0), seg=16)
    # A brush laid across the lid
    def brush():
        plate(smooth2d([(-.020, -.02), (.020, -.02), (.026, .10), (.017, .17), (.020, .215), (0, .235), (-.020, .215), (-.017, .17), (-.026, .10)], 3), .024, M.painted("cherry"), bevel=.007, seg=3)
        box(.085, .075, .034, st, (0, -.055, 0), bevel=.008, seg=3)
        box(.082, .10, .032, M.fibre("#e9d8b0", scale=1.5), (0, -.135, 0), bevel=.010, cuts=(3, 4, 0), bend=lambda v: V(v.x * (1 - .12 * (v.y < -.02)), v.y, v.z))
        box(.080, .035, .036, paint, (0, -.180, 0), bevel=.013, seg=3)
    moved(group(brush), (.03, .02, H + .052), (4, 0, 118))


def _book(w, d, h, color, art, trim=True, ribbon=None):
    cov = M.leather(color, rough=.48, pebble=.9)
    t = .020
    box(w, d, t, cov, (0, 0, t / 2), bevel=.006, seg=2)
    box(w, d, t, cov, (0, 0, h - t / 2), bevel=.006, seg=2)
    lathe(rounded([(0, -d / 2), (h / 2, -d / 2, .008), (h / 2, d / 2, .008), (0, d / 2)]), cov, (-w / 2 + .010, 0, h / 2), (90, 0, 0), scale=(.42, 1, 1), seg=20)
    box(w - .030, d - .030, h - t * 2 + .004, M.paper(lines=190, axis=2), (.008, 0, h / 2), bevel=.003, grain="z")
    gold = brass(tarnish=.4)
    for y in (-d * .34, -d * .12, d * .12, d * .34):
        tube([(-w / 2 + .010 + math.cos(a) * h * .235 * -1, y, h / 2 + math.sin(a) * h * .53) for a in [math.pi * (-.5 + i / 8) for i in range(9)]], .0085, gold, seg=8)
    if trim:
        for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            for z in (t / 2, h - t / 2):
                plate([(0, 0), (-.075 * sx, 0), (-.052 * sx, -.022 * sy), (-.022 * sx, -.052 * sy), (0, -.075 * sy)][::(1 if sx * sy < 0 else -1)], t + .010, gold,
                      (sx * w / 2 + .003 * sx, sy * d / 2 + .003 * sy, z), bevel=.004)
        for y in (-d * .22, d * .22):  # clasps
            box(.060, .040, .008, gold, (w / 2 - .022, y, h + .003), bevel=.003)
            box(.010, .040, h + .006, gold, (w / 2 + .010, y, h / 2), bevel=.004)
    if art == "star":
        plate(star(5, .085), .010, gold, (.01, 0, h + .003), bevel=.003)
        hoop(.115, .005, gold, (.01, 0, h + .002), n=36, seg=6)
    if art == "moon":
        out = [(.085 * math.cos(a), .085 * math.sin(a)) for a in [math.radians(50 + 260 * i / 16) for i in range(17)]]
        inn = [(.035 + .068 * math.cos(a), .068 * math.sin(a)) for a in [math.radians(285 - 210 * i / 14) for i in range(15)]]
        plate(out + inn[1:-1], .010, gold, (.01, 0, h + .003), bevel=.002)
    if ribbon:
        box(.020, .075, .004, M.velvet(ribbon), (.03, -d / 2 - .025, h * .45), (22, 0, 0), bevel=.001)


@prop(MAP, 2, "spellbooks", "Stack of hardcover spellbooks", 105,
      "Four leather books in cobalt, cherry, teal and plum with brass corners and clasps.",
      "Books belong on benches and shelves. On the floor, stand by a chair leg.", "box", "fabric")
def spellbooks():
    z = 0
    for (w, d, h, c, art, yaw, rib) in ((.50, .62, .130, "cobalt", None, 3, "cherry"), (.46, .56, .105, "#8f2f2a", None, -9, None), (.42, .54, .120, "teal", None, 7, "#e2a93b"),
                                        (.38, .48, .095, "#6a3a6e", "star", -14, "cherry")):
        moved(group(lambda: _book(w, d, h, c, art, True, rib)), (rng().uniform(-.015, .015), rng().uniform(-.01, .01), z), (0, 0, yaw))
        z += h + .002


@prop(MAP, 2, "toy-train-car", "Wooden toy train car", 115,
      "Cobalt carriage, cherry roof and yellow wheels, all chunky painted blocks.",
      "Rolls when it is pushed. Hide on the track with the others.", "box")
def toy_train_car():
    blue, red, yel, cr = M.painted("cobalt"), M.painted("cherry"), M.painted("#f0b32c"), M.painted("cream")
    L, W = .80, .36
    box(L + .05, W + .02, .065, oak(), (0, 0, .175), bevel=.018, seg=3)
    box(L - .04, W - .03, .30, blue, (0, 0, .355), bevel=.028, seg=3)
    box(L - .015, W - .008, .036, yel, (0, 0, .255), bevel=.010, seg=2)
    for s in (-1, 1):
        for i in range(4):
            x = (i - 1.5) * .175
            box(.120, .020, .145, cr, (x, s * (W / 2 - .014), .385), bevel=.018, seg=3)
            box(.086, .024, .108, M.smooth("#2f3f5c", .12, coat=1), (x, s * (W / 2 - .013), .385), bevel=.016, seg=3)

    n = 16
    arc = [(W * .60 * math.sin(a), .105 * math.cos(a)) for a in [math.radians(-90 + 180 * i / n) for i in range(n + 1)]]
    plate([(x, max(z, -.012)) for x, z in arc][::-1], L + .07, red, (0, 0, .515), (90, 0, 90), bevel=.016, seg=3, grain="z")
    for x in (-.2, .2):
        cyl(.036, .05, yel, (x, 0, .600), bevel=.012, seg=18)
        cyl(.050, .020, yel, (x, 0, .642), bevel=.008, seg=18)
    for s in (-1, 1):
        for x in (-.255, .255):
            moved(group(lambda: (lathe(rounded([(0, 0), (.125, 0, .016), (.125, .065, .018), (.075, .068, .01), (.065, .055, .006), (0, .055)], 3), yel, seg=32),
                                 cyl(.045, .080, red, bevel=.012, seg=20), bolt((0, 0, .080), brass(), .020))), (x, s * (W / 2 + .005), .125), (-90 * s, 0, 0))
        tube([(s * (L / 2 + .02), 0, .165), (s * (L / 2 + .07), 0, .165)], .024, oak())
        ball(.044, steel(), (s * (L / 2 + .095), 0, .165), scale=(.7, 1, 1), sub=2)
    for x in (-.255, .255):
        tube([(x, -W / 2, .125), (x, W / 2, .125)], .022, oak())


@prop(MAP, 2, "lantern-cage", "Lantern cage", 105,
      "A brass birdcage lantern with a live candle flame behind hand-blown glass.",
      "Your flame lights nearby walls. In the dark, that gives you away.", "cylinder", "metal")
def lantern_cage():
    b = brass()
    lathe(rounded([(0, 0), (.20, 0, .012), (.215, .022, .010), (.19, .045, .01), (.185, .075, .01), (.205, .085, .006), (.205, .100, .006), (0, .100)], 3), b, seg=40)
    for i in range(3):
        a = TAU * i / 3 + .5
        ball(.030, b, (math.cos(a) * .165, math.sin(a) * .165, .012), sub=2)
    n = 10
    for i in range(n):
        a = TAU * i / n
        pts = [(math.cos(a) * r, math.sin(a) * r, z) for r, z in ((.190, .10), (.200, .22), (.196, .36), (.165, .47), (.10, .545), (.045, .575))]
        tube(pts, .0105, b, smooth=3, seg=8)
    for r, z in ((.205, .20), (.201, .355)):
        hoop(r, .010, b, (0, 0, z), n=40, seg=8)
    lathe(rounded([(0, .56), (.075, .56, .010), (.080, .580, .010), (.045, .610, .01), (.030, .640, .01), (0, .645)], 3), b, seg=26)
    hoop(.048, .012, b, (0, 0, .690), (90, 0, 0), n=26, seg=8)
    lathe(rounded([(.118, .102), (.128, .102), (.128, .420, .02), (.110, .455, .01), (.102, .452), (.118, .415, .02), (.118, .102)], 3), M.glass("#fff0d0", rough=.03), seg=36)
    wax = M.smooth("#f3e3bd", .5, sss=.4)
    lathe(rounded([(0, .10), (.070, .10), (.070, .285, .018), (.045, .290, .01), (.030, .278, .008), (0, .275)], 3), wax, seg=28, wobble=.03)
    for a, l in ((.4, .09), (2.2, .13), (4.3, .06)):
        c, s = math.cos(a), math.sin(a)
        tube([(c * .062, s * .062, .285), (c * .073, s * .073, .26), (c * .073, s * .073, .285 - l)], .011, wax, smooth=3, radii=[.8, .9, 1.25])
    tube([(0, 0, .27), (.003, 0, .305)], .0045, M.smooth("#2a1c18", .9))
    lathe(curve([(0, .298), (.017, .312), (.022, .335), (.014, .368), (.005, .395), (0, .405)], 4), M.glow("#ffb23e", 7.0), seg=18)


@prop(MAP, 2, "nutcracker", "Wooden nutcracker figurine", 120,
      "A toy soldier in cherry and cobalt with a rope beard, brass buttons and a big jaw.",
      "Looks like a person at a glance. Expect panicked shots.", "capsule", yaw=22)
def nutcracker():
    red, blue, ink, gold = M.painted("cherry"), M.painted("cobalt"), M.painted("#2f2a30", under="timber"), brass(tarnish=.3)
    skin = M.painted("#eab890", chips=.12, rough=.4)
    white = M.fibre("#f3ead6", .85, scale=.8, contrast=.6)
    cyl(.20, .055, M.painted("teal"), bevel=.014, seg=36)
    for s in (-1, 1):
        lathe(rounded([(0, .05), (.056, .05, .012), (.054, .20, .01), (.062, .215, .008), (.062, .235, .008), (0, .235)], 3), ink, (s * .065, 0, 0), seg=22)
        ball(1, ink, (s * .066, -.042, .078), scale=(.050, .075, .034), sub=2)
        cyl(.050, .15, blue, (s * .065, 0, .23), bevel=.008, seg=20)
        box(.010, .012, .14, gold, (s * .116, 0, .30), bevel=.003)
    lathe(rounded([(0, .355), (.142, .355, .015), (.128, .47, .02), (.142, .60, .035), (.115, .655, .025), (0, .665)], 4), red, seg=32, scale=(1, .84, 1))
    lathe(rounded([(.120, 0), (.141, 0, .006), (.141, .040, .006), (.120, .040)], 2), M.leather(INK), (0, 0, .455), seg=32, scale=(1, .84, 1))
    box(.056, .022, .050, gold, (0, -.117, .475), bevel=.008, seg=3)
    for z in (.530, .575, .620):
        for s in (-1, 1):
            ball(.0125, gold, (s * .042, -.106 + (z - .53) * .05, z), sub=2)
        tube([(-.042, -.110 + (z - .53) * .05, z), (0, -.122 + (z - .53) * .05, z - .004), (.042, -.110 + (z - .53) * .05, z)], .0055, gold, seg=6)
    for s in (-1, 1):
        ball(1, gold, (s * .148, 0, .632), scale=(.052, .056, .024), sub=2)
        for i in range(7):
            a = math.pi * (i / 6) - math.pi / 2
            tube([(s * (.148 + .046 * math.cos(a)), .050 * math.sin(a), .628), (s * (.150 + .048 * math.cos(a)), .052 * math.sin(a), .592)], .0075, gold, seg=6)
        tube([(s * .150, 0, .60), (s * .172, -.004, .50), (s * .165, -.025, .40)], .040, red, smooth=3, radii=[1.05, .95, .9], seg=14)
        cyl(.041, .030, gold, (s * .165, -.026, .385), bevel=.008, seg=18)
        ball(.040, M.painted("cream"), (s * .163, -.030, .360), sub=2)
    # Head
    lathe(rounded([(0, .655), (.100, .655, .020), (.106, .78, .03), (.098, .845, .02), (0, .85)], 4), skin, seg=30, scale=(1, .92, 1))
    lathe(curve([(0, -.030), (.018, -.020), (.024, 0), (.014, .024), (0, .032)], 3), skin, (0, -.108, .772), (78, 0, 0), seg=14)
    for s in (-1, 1):
        ball(1, M.smooth("#fffaf0", .2, coat=1), (s * .040, -.090, .802), scale=(.020, .012, .024), sub=2)
        ball(1, M.smooth("#1a1a22", .12, coat=1), (s * .038, -.1005, .800), scale=(.010, .006, .013), sub=2)
        tube([(s * .018, -.102, .834), (s * .042, -.104, .846), (s * .066, -.088, .836)], .0095, white, smooth=3, radii=[.8, 1.1, .6])
        ball(1, M.painted("#e07a64", chips=0), (s * .062, -.083, .760), scale=(.017, .010, .014), sub=2)
        tube([(s * .006, -.112, .748), (s * .040, -.112, .752), (s * .074, -.094, .772)], .0135, white, smooth=3, radii=[1, 1.1, .4])
    box(.108, .030, .034, M.smooth("#7a2018", .4), (0, -.088, .716), bevel=.006)
    box(.092, .032, .014, M.smooth("#fbf3df", .3), (0, -.0895, .726), bevel=.003)
    box(.100, .052, .066, skin, (0, -.092, .672), bevel=.010, seg=3)
    for i in range(9):
        t = (i - 4) / 4
        tube([(t * .060, -.112 + .020 * t * t, .688), (t * .062, -.126 + .02 * t * t, .63), (t * .030, -.120, .575 + .035 * t * t)], .016, white, smooth=3, radii=[1, 1.1, .35], seg=8)
    for i in range(12):  # hair at the back
        a = math.pi * (i / 11) * 1.12 - .19
        c, s = math.cos(a), math.sin(a)
        tube([(c * .098, s * .092, .835), (c * .116, s * .110, .75), (c * .112, s * .106, .665)], .019, white, smooth=3, radii=[1, 1.1, .6], seg=8)
    # Hat
    lathe(rounded([(0, .84), (.112, .84, .008), (.116, .90), (.130, 1.02, .018), (.110, 1.035, .01), (0, 1.03)], 3), ink, seg=32)
    hoop(.114, .011, gold, (0, 0, .856), n=36, seg=8)
    hoop(.129, .010, gold, (0, 0, 1.010), n=36, seg=8)
    moved(group(lambda: ring(.090, .055, .012, ink, seg=32, bevel=.004)), (0, -.030, .845), (8, 0, 0))
    plate(star(6, .040, .022), .014, gold, (0, -.128, .945), (84, 0, 0), bevel=.003)
    tube([(0, -.10, 1.02), (0, -.115, 1.09), (0, -.105, 1.15)], .025, M.fibre("#e4502b", scale=.6), smooth=4, radii=[.6, 1.2, .5])
    box(.052, .16, .026, red, (0, .155, .62), (-52, 0, 0), bevel=.008, seg=3)


@prop(MAP, 2, "sewing-mannequin", "Sewing mannequin", 115,
      "A canvas dress form on a turned oak stand, with a tape measure and glass-headed pins.",
      "Person-shaped and person-sized. Stand by the fabric rolls.", "capsule", "fabric", yaw=24)
def sewing_mannequin():
    cloth = M.canvas("#e9cfa2", weave=1.3)
    prof = [(0, .56, 0, 0), (.150, .565, 0, 0), (.178, .60, .0, .02), (.186, .68, 0, .02), (.150, .80, 0, 0), (.132, .87, 0, -.005), (.148, .95, 0, -.02), (.176, 1.05, 0, -.03),
            (.182, 1.12, 0, -.022), (.172, 1.19, 0, .0), (.120, 1.245, 0, .012), (.062, 1.275, 0, .012), (.053, 1.33, 0, .010), (.052, 1.345, 0, .01)]
    pts = curve([(p[0], p[1], p[3]) for p in prof], 4)

    def shape(ob):
        for v in ob.data.vertices:
            z = v.co.z
            y = v.co.y
            depth = .76 if z < 1.2 else .76 + .24 * min(1, (z - 1.2) / .08)
            v.co.y = y * depth
            f = max(0, -math.sin(math.atan2(v.co.y, v.co.x)))
            v.co.y -= .030 * f * math.exp(-((z - 1.075) / .075) ** 2)
            v.co.y += .028 * max(0, math.sin(math.atan2(v.co.y, v.co.x))) * math.exp(-((z - .68) / .10) ** 2)
            sh = math.exp(-((z - 1.17) / .06) ** 2)
            v.co.x *= 1 + .16 * sh
        return ob

    shape(lathe([(p.x, p.y) for p in pts] + [(0, 1.345)], cloth, seg=44))
    seam = M.fibre("#a8432f", .9)
    for a in (-90, -35, -145, 90, 35, 145):  # stitched seams
        r = math.radians(a)
        t = tube([(math.cos(r) * (p.x + .0015), math.sin(r) * (p.x + .0015), p.y) for p in pts[4:]], .0042, seam, seg=6, caps=False)
        shape(t)
    lathe(rounded([(0, 1.335), (.062, 1.335, .006), (.064, 1.352, .006), (.040, 1.366, .006), (.018, 1.374), (.030, 1.396, .012), (.022, 1.420, .01), (0, 1.424)], 3), brass(), seg=26)
    lathe(rounded([(0, .53), (.120, .535, .01), (.150, .560, .006), (0, .575)], 3), oak(), seg=30, scale=(1, .8, 1))
    w = oak("#8a4b2a")
    lathe(curve([(0, .10), (.040, .10), (.044, .16), (.024, .20), (.034, .27), (.040, .32), (.022, .38), (.024, .46), (.040, .50), (.032, .54), (0, .54)], 4), w, seg=22)
    for i in range(3):
        a = TAU * i / 3 + math.radians(-90)
        c, s = math.cos(a), math.sin(a)
        tube([(c * .02, s * .02, .165), (c * .11, s * .11, .150), (c * .205, s * .205, .060), (c * .265, s * .265, .028)], .030, w, smooth=4, radii=[1.15, 1.0, .85, 1.0], flat=1.1)
        ball(1, w, (c * .272, s * .272, .024), scale=(.036, .036, .024), sub=2)

    def ticks(g, S, base):
        x, y, z = g.split(g.p)
        m = g.mul(g.step(.62, .70, g.frac(g.mul(z, 48.0))), g.step(-.004, .001, x))
        big = g.step(.86, .90, g.frac(g.mul(z, 12.0)))
        return g.mix(base, INK, g.clamp(g.add(m, big)))
    tp = M.canvas("#f2bf2c", pattern=ticks, weave=2.5, sheen=0.0)
    # Tape measure looped round the neck, both ends hanging
    path = [(-.095, -.150, .88), (-.098, -.168, 1.0), (-.092, -.172, 1.10), (-.080, -.118, 1.215), (-.062, -.02, 1.292), (0, .068, 1.298), (.062, -.02, 1.292), (.082, -.118, 1.215), (.096, -.172, 1.10), (.094, -.170, 1.02)]
    P = curve([V(*p) for p in path], 6)
    tube(P, .017, tp, outline=[(-1, -.12), (1, -.12), (1, .12), (-1, .12)], caps=False)
    for (x, z, c) in ((.055, .985, "cherry"), (.072, 1.0, "cobalt"), (.062, .965, "#f2bf2c")):
        ball(.0085, M.smooth(c, .1, coat=1), (x, -.135, z), sub=2)


# ================================================================== tier 3


@prop(MAP, 3, "rubber-duck", "Rubber duck", 60,
      "Glossy yellow rubber with an orange beak and a very smug face.",
      "Squeaks when it is hit, and so does every decoy.", "capsule", "rubber", yaw=34, surface=dict(coat=.5))
def rubber_duck():
    y = M.smooth("#f7c21f", .30, coat=.4, sss=.25)

    def blob():
        ball(1, y, (0, 0, .105), scale=(.150, .118, .100), sub=3)
        tube([(-.09, 0, .125), (-.150, 0, .165), (-.178, 0, .215)], .055, y, smooth=3, radii=[1.3, .9, .35], seg=12)
        ball(1, y, (.070, 0, .245), scale=(.093, .088, .088), sub=3)
        ball(1, y, (.065, 0, .165), scale=(.068, .065, .060), sub=3)
        for s in (-1, 1):
            ball(1, y, (-.025, s * .108, .125), (s * -14, 12, s * 8), scale=(.085, .028, .052), sub=3)
            tube([(-.085, s * .115, .140), (-.125, s * .117, .170)], .022, y, radii=[1.1, .4], smooth=2)
        tube([(.035, 0, .325), (.02, 0, .350), (-.005, 0, .356)], .018, y, smooth=3, radii=[1.2, .9, .35])

    melt(group(blob), .0062, y, smooth=7, faces=7000, shape=lambda v: V(v.x, v.y, max(v.z, .012 + .3 * (v.z - .012)) if v.z < .012 else v.z))
    o = M.smooth("#ee7a1e", .32, coat=.3)
    melt(group(lambda: (ball(1, o, (.166, 0, .240), (0, 8, 0), scale=(.042, .050, .016), sub=3), ball(1, o, (.160, 0, .222), (0, -6, 0), scale=(.033, .042, .012), sub=3))), .0045, o, smooth=3, faces=1200)
    for s in (-1, 1):
        ball(1, M.smooth("#fffaf0", .15, coat=1), (.132, s * .051, .276), (0, 0, s * 34), scale=(.012, .019, .024), sub=2)
        ball(1, M.smooth("#17131a", .08, coat=1), (.1425, s * .049, .276), (0, 0, s * 34), scale=(.007, .012, .016), sub=2)
        ball(.0045, M.smooth("#ffffff", .1), (.1505, s * .045, .283), sub=1)
        tube([(.140, s * .030, .306), (.130, s * .053, .309), (.112, s * .070, .300)], .0050, M.smooth("#c98a12", .4), smooth=3)


@prop(MAP, 3, "wind-up-key", "Oversized brass wind-up key", 65,
      "Solid brass with a butterfly bow, ribbed shaft and square socket.",
      "Every machine here has a keyhole, so stand next to one.", "box", "metal", yaw=18)
def wind_up_key():
    b = brass(rough=.24)
    lathe(rounded([(0, 0), (.040, 0, .005), (.046, .012, .006), (.046, .075, .006), (.034, .085, .004), (.028, .092), (.028, .165), (.040, .172, .006), (.044, .188, .006), (.036, .205, .006), (0, .208)], 3), b, seg=28)
    for a in range(4):
        box(.012, .012, .055, iron(), (math.cos(a * math.pi / 2) * .046, math.sin(a * math.pi / 2) * .046, .042), (0, 0, a * 90), bevel=.003)
    for z in (.11, .128, .146):
        hoop(.029, .0055, b, (0, 0, z), n=24, seg=8)
    for s in (-1, 1):
        pts = [(s * .012, 0, .195), (s * .055, 0, .205), (s * .125, 0, .235), (s * .162, 0, .305), (s * .135, 0, .375), (s * .070, 0, .380), (s * .025, 0, .325), (s * .010, 0, .255)]
        tube(pts, .0215, b, smooth=5, closed=True, seg=12)
        ball(.020, b, (s * .110, 0, .412 if False else .398), sub=2)
    ball(1, b, (0, 0, .235), scale=(.036, .030, .050), sub=3)
    plate(star(8, .024, .015), .066, M.smooth("cherry", .1, coat=1), (0, 0, .238), (90, 0, 0), bevel=.005)


@prop(MAP, 3, "glass-inkwell", "Glass inkwell", 50,
      "A thick glass block of cobalt ink with a brass collar and a goose-feather quill.",
      "The quill sways when you move and sticks up when you hide.", "box", "glass", yaw=30)
def glass_inkwell():
    g_ = M.glass("#dcefff", rough=.03)
    n = 8

    def oct_(r):
        return [(r * math.cos(TAU * (i + .5) / n), r * math.sin(TAU * (i + .5) / n)) for i in range(n)]
    lathe(rounded([(0, 0), (.128, 0, .016), (.132, .075, .02), (.070, .128, .016), (.050, .135), (.046, .128), (.066, .118, .015), (.098, .075, .025), (.096, .024, .012), (0, .020)], 3), g_, seg=n * 4, flute=(8, .022))
    lathe(rounded([(0, .0225), (.094, .026, .012), (.096, .072, .008), (0, .073)], 3), M.liquid("#2340a8", glow=.10, rough=.05), seg=32)
    b = brass()
    lathe(rounded([(.040, .126), (.056, .126, .004), (.056, .150, .006), (.062, .156, .004), (.062, .164, .004), (.040, .164), (.040, .126)], 3), b, seg=30)
    moved(group(lambda: (lathe(rounded([(0, .012), (.058, .010), (.060, 0, .003), (.064, .0, .003), (.064, .012, .005), (.040, .032, .012), (.012, .040), (.014, .052, .006), (0, .056)], 3), b, seg=30),)), (0, .098, .205), (-72, 0, 0))
    cyl(.008, .05, b, (-.025, .066, .160), (0, 90, 0), bevel=.002, seg=12)
    # Quill
    q0, q1 = V(.005, -.005, .075), V(-.085, .02, .47)
    tube([q0, V(-.012, .0, .20), V(-.045, .008, .34), q1], .0052, M.smooth("#f2e2c4", .4), smooth=4, radii=[.7, 1.1, .9, .4], seg=8)
    P = curve([q0, V(-.012, 0, .20), V(-.045, .008, .34), q1], 10)
    for s in (-1, 1):
        def vane(u, v):
            t = .40 + .60 * u
            p = P[min(len(P) - 1, int(t * (len(P) - 1)))]
            w = .050 * math.sin(math.pi * min(1, u * .92 + .06)) ** .55 * (1.0 if s < 0 else .68)
            notch = 1 - .32 * max(0, math.sin(u * 26 + s) - .72)
            return (p.x + s * v * w * notch * .88, p.y - v * .012 + .010 * math.sin(v * 3), p.z - v * w * .42)
        sheet(22, 3, vane, .0045, M.fibre("#f7efe0" if s < 0 else "#8fb7d9", .8, scale=.8, contrast=.45), soft=0)


def _top_bands(g, S, base):
    x, y, z = g.split(g.p)
    col = "#c5352b"
    for z0, z1, c in ((.060, .085, "#f2e2c4"), (.085, .118, "#2b63c6"), (.118, .134, "#f0b32c"), (.134, .172, "#1f8f88"), (.172, .186, "#f2e2c4"), (.186, .30, "#c5352b")):
        col = g.mix(col, c, g.mul(g.step(z0 - .0008, z0 + .0008, z), g.step(z1 + .0008, z1 - .0008, z)))
    a = g.angle(y, x)
    r = g.length(x, y)
    d = g.length(g.mul(g.sub(g.frac(g.mul(a, 14 / TAU)), .5), .062), g.sub(z, .1015))
    return g.mix(col, "#fff4de", g.step(.0105, .0092, d))


@prop(MAP, 3, "spinning-top", "Wooden spinning top", 55,
      "Turned wood with bright painted bands, a brass tip and a string-worn stem.",
      "Spins while you sprint, then topples on its side when you lock.", "capsule", yaw=24)
def spinning_top():
    p = M.painted("cherry", pattern=_top_bands, lines=.25, chips=.35, coat=.3, rough=.3)
    pr = rounded([(0, .020), (.018, .022), (.040, .050, .02), (.132, .112, .020), (.150, .150, .022), (.128, .186, .018), (.060, .212, .02), (.030, .232, .012), (0, .234)], 4)

    def make():
        lathe(pr, p, seg=48, raw=True)
        lathe(rounded([(0, 0), (.010, .004, .004), (.020, .034), (0, .036)], 3), brass(), seg=20)
        lathe(curve([(0, .225), (.021, .228), (.017, .26), (.019, .30), (.026, .325), (.018, .342), (0, .345)], 4), oak(), seg=20)
        for k in range(4):
            hoop(.0205, .0045, M.fibre("#e9d8b0"), (0, 0, .245 + k * .0085), n=20, seg=6)
    # Leaning on its widest band and its tip, as a stopped top does
    moved(group(make), rot=(0, 42, -30))


@prop(MAP, 3, "magnifying-glass", "Magnifying glass", 55,
      "A heavy brass rim, a real refracting lens and an oak handle, on a small brass foot.",
      "Hunters looking through your lens see the world upside down.", "box", "glass", yaw=20, pitch=12)
def magnifying_glass():
    b = brass()
    lathe(rounded([(0, 0), (.095, 0, .008), (.100, .014, .008), (.060, .032, .02), (.030, .045, .01), (0, .046)], 3), b, seg=36)
    lathe(curve([(0, .035), (.022, .038), (.027, .07), (.034, .11), (.028, .155), (.020, .175), (0, .178)], 4), oak("#8f5228"), seg=22)
    lathe(rounded([(0, .170), (.026, .170, .004), (.026, .192, .005), (.016, .200, .003), (.014, .232), (0, .232)], 3), b, seg=22)
    cz, R = .352, .118
    moved(group(lambda: (lathe(rounded([(R - .010, 0), (R - .010, -.017, .005), (R + .012, -.017, .006), (R + .012, .017, .006), (R - .010, .017, .005), (R - .010, 0)], 3), b, seg=52),
                         hoop(R + .003, .0065, b, (0, 0, .016), n=48, seg=8), hoop(R + .003, .0065, b, (0, 0, -.016), n=48, seg=8))), (0, 0, cz), (90, 0, 0))
    moved(group(lambda: lathe(curve([(0, -.017), (.06, -.0135), (R - .009, -.004), (R - .008, .0), (R - .009, .004), (.06, .0135), (0, .017)], 4), M.glass("#eaf7ff", rough=.01), seg=44)), (0, 0, cz), (90, 0, 0))
    ball(1, b, (0, 0, .238), scale=(.024, .021, .014), sub=2)


@prop(MAP, 3, "thread-spool", "Coiled spool of thread", 60,
      "Tightly wound cherry thread on an oak spool, with a steel needle tucked in.",
      "Rolls well on its side. Unspools a little when you are hit.", "cylinder", "fabric")
def thread_spool():
    w = oak("#c98a4c")
    for z, s in ((0, 1), (.262, 1)):
        lathe(rounded([(0, 0), (.112, 0, .008), (.128, .012, .010), (.128, .030, .010), (.095, .046 if z == 0 else .04, .008), (0, .046)], 3), w, (0, 0, z if z == 0 else z + .046), (0, 0, 0) if z == 0 else (180, 0, 0), seg=40)
        cyl(.030, .010, iron(), (0, 0, -.001 if z == 0 else z + .037), bevel=.002, seg=18)
    cyl(.055, .25, w, (0, 0, .03), seg=20)
    th = M.fibre("cherry", .62, scale=1.3, contrast=.55, wear=.8)
    # Wound thread: one ridge per turn, slightly uneven, fuller in the middle
    turns, prof_ = 21, [(0, .046)]
    for i in range(turns):
        t = (i + .5) / turns
        r = .089 + .010 * math.sin(math.pi * t) + rng().uniform(-.002, .002)
        z, h = .048 + .212 * t, .212 / turns
        prof_ += [(r - .0045, z - h * .5), (r + .0035, z - h * .24), (r + .0035, z + h * .24)]
    lathe(prof_ + [(.084, .260), (0, .260)], th, seg=26, bend=lambda p: V(p.x, p.y, p.z + .0018 * math.sin(math.atan2(p.y, p.x) + p.z * 40)))
    tube([(.088, .0, .258), (.115, -.05, .245), (.118, -.085, .12), (.125, -.12, .010), (.170, -.135, .008), (.215, -.09, .008), (.20, -.04, .008)], .0050, th, smooth=6, seg=6)
    st = steel(rough=.18, brush=.2)
    a, b = V(-.055, -.112, .045), V(.050, -.100, .318)
    tube([a, a.lerp(b, .5), a.lerp(b, .86)], .0058, st, radii=[.35, 1, 1.05], seg=8)
    tube([a.lerp(b, .86) + V(-.005, 0, .002), a.lerp(b, .93) + V(-.007, 0, .002), b, a.lerp(b, .93) + V(.007, 0, -.002), a.lerp(b, .86) + V(.005, 0, -.002)], .0038, st, smooth=3, seg=8)


@prop(MAP, 3, "brush-jar", "Paintbrush in a jar", 50,
      "A jam jar of teal rinse water with one fat paintbrush leaning on the rim.",
      "The water keeps swirling after you stop. Lock early.", "cylinder", "glass", yaw=26)
def brush_jar():
    g_ = M.glass("#e4f3ee", rough=.03)
    lathe(rounded([(0, 0), (.098, 0, .016), (.104, .02, .012), (.104, .165, .020), (.084, .192, .010), (.084, .200), (.092, .204, .004), (.092, .212, .004), (.084, .216), (.084, .224), (.090, .230, .005), (.078, .234, .004),
                   (.076, .19, .008), (.095, .163, .018), (.095, .022, .012), (0, .016)], 2), g_, seg=28)
    lathe(rounded([(0, .018), (.092, .024, .012), (.0935, .125, .004), (0, .125)], 2), M.liquid("#2f9c96", glow=.14, rough=.04, clear=.6), seg=28)

    def brush():
        lathe(curve([(0, .0), (.012, .003), (.017, .07), (.020, .13), (.014, .20), (.010, .245), (.012, .262), (0, .268)], 4), M.painted("cobalt", chips=.3), seg=18)
        lathe(rounded([(0, -.070), (.018, -.070, .003), (.022, -.050, .003), (.017, 0, .003), (0, .004)], 3), steel(), seg=20)
        hoop(.0205, .0028, steel(), (0, 0, -.047), n=20, seg=6)
        hoop(.0195, .0028, steel(), (0, 0, -.030), n=20, seg=6)
        lathe(curve([(0, -.165), (.006, -.155), (.022, -.115), (.020, -.080), (.016, -.066), (0, -.066)], 4), M.fibre("#e07038", .5, scale=1.0), seg=20, flute=(7, .06))
    moved(group(brush), (-.008, 0, .19), (0, 17, 20))
    # A paper label with a paint swatch
    R = .1062
    ob = sheet(12, 2, lambda u, v: (R * math.sin((u - .5) * 1.1), -R * math.cos((u - .5) * 1.1), .055 + .075 * v), .003, M.paper("#f4e6c4"), soft=0)
    sw = sheet(6, 2, lambda u, v: ((R + .002) * math.sin((u - .5) * .55), -(R + .002) * math.cos((u - .5) * .55), .072 + .040 * v), .003, M.smooth("cherry", .3, coat=.5), soft=0)
