"""Map 6: the Rivals' Baths, an old swimming bath shared by a blue club and a red one. 19 props."""
import math

import bmesh

from kit import materials as M
from kit.bits import folded_cloth
from kit.catalog import prop
from kit.shapes import (TAU, V, ball, beam, bolt, box, cyl, group, hoop, lathe, moved, part, plate, ring, rng, rope,
                        rounded, sheet, smooth2d, tube)

MAP = "baths"
BLUE, RED, CREAM, OCHRE = "#1f5f94", "#a8322a", "#f0e4c8", "#d99a2b"
iron, brass, copper, oak, painted = M.iron, M.brass, M.copper, M.oak, M.painted
rubber = lambda c, **k: M.smooth(c, .42, coat=.25, **k)
enamel = lambda c, **k: M.enamel(c, chips=.35, **k)


def slab(w, h, r, n=5):
    """The outline of a rectangle with round corners."""
    return [(sx * (w / 2 - r) + math.cos(a) * r, sy * (h / 2 - r) + math.sin(a) * r)
            for sx, sy, q in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in [(q + i / n) * TAU / 4 for i in range(n + 1)]]


def castor(at, r=.07):
    """A small brass wheel in a fork."""
    x, y = at
    moved(group(lambda: lathe(rounded([(0, -.018), (r, -.018, .006), (r, .018, .006), (0, .018)], 2), M.smooth("#2b2726", .6), seg=26)), (x, y, r), (0, 90, 0))
    for s in (-1, 1):
        box(.008, .03, r * 1.7, brass(), (x + s * .028, y, r * 1.45), bevel=.003)
    cyl(.008, .075, brass(), (x - .0375, y, r), (0, 90, 0), seg=10, bevel=.001)


# ================================================================== large


@prop(MAP, 1, "deck-chair", "Striped deck chair", 155,
      "Blue and cream canvas slung in an oiled frame, faded where people sit.",
      "There is a row of them on either side. Sit in the row, not on the steps.", "box", "fabric", yaw=32, pitch=16)
def deck_chair():
    wood, br = oak("#a9682f", rough=.4), brass()
    for s in (-1, 1):
        beam((s * .36, .62, .03), (s * .36, -.50, .54), .050, .032, wood, bevel=.010)
        beam((s * .325, -.56, .03), (s * .325, .56, 1.16), .050, .032, wood, bevel=.010)
        beam((s * .29, .60, .06), (s * .29, .26, .80), .036, .024, wood, bevel=.007)
        cyl(.016, .09, br, (s * .295, .02, .56), (0, 90 * s, 0), seg=14)
        box(.055, .62, .030, wood, (s * .40, -.05, .70), (4, 0, 0), bevel=.012, seg=3)
        beam((s * .395, -.30, .45), (s * .395, -.30, .70), .034, .026, wood, bevel=.006)
    for y, z, w in ((.58, .04, .70), (-.54, .05, .63), (-.485, .54, .76), (.555, 1.15, .69)):
        cyl(.022, w, wood, (-w / 2, y, z), (0, 90, 0), seg=16)
    cloth = M.canvas(CREAM, stripe=BLUE, stripe_width=.088)

    def sling(u, v):
        y, z = -.485 + 1.04 * v, .54 + .61 * v
        z -= .30 * math.sin(math.pi * v ** .72) * (1 - .10 * math.cos((u - .5) * math.pi))
        return V((u - .5) * .58, y, z + .004 * math.sin(v * 31) * math.sin(u * 7))
    sheet(18, 34, sling, .010, cloth)
    for y, z in ((-.485, .54), (.555, 1.15)):
        cyl(.030, .58, cloth, (-.29, y, z), (0, 90, 0), seg=18)
    ball(1, M.canvas(BLUE), (0, .425, 1.035), (-31, 0, 0), scale=(.22, .055, .10), sub=4, shape=lambda v: V(math.copysign(abs(v.x) ** .6, v.x), v.y, math.copysign(abs(v.z) ** .7, v.z)))


@prop(MAP, 1, "towel-trolley", "Towel trolley", 165,
      "A painted cart on brass castors, stacked with folded towels in both clubs' colours.",
      "The attendant leaves it anywhere. Rolling is quieter than you think.", "box", "wood", yaw=30, pitch=18)
def towel_trolley():
    paint, br = painted(RED, wear=.9), brass()
    L, W = 1.20, .66
    for z in (.22, .74):
        box(L, W, .045, paint, (0, 0, z), bevel=.014, seg=3)
        for s in (-1, 1):
            box(L, .028, .09, paint, (0, s * (W / 2 - .014), z + .055), bevel=.009)
            box(.028, W, .09, paint, (s * (L / 2 - .014), 0, z + .055), bevel=.009)
    for x in (-1, 1):
        for y in (-1, 1):
            box(.055, .055, .72, paint, (x * (L / 2 - .04), y * (W / 2 - .04), .50), bevel=.010)
            ball(.034, br, (x * (L / 2 - .04), y * (W / 2 - .04), .875), sub=3)
            castor((x * (L / 2 - .10), y * (W / 2 - .09)))
    tube([(L / 2 - .02, -.24, .70), (L / 2 + .13, -.24, .86), (L / 2 + .15, 0, .87), (L / 2 + .13, .24, .86), (L / 2 - .02, .24, .70)], .020, br, smooth=5, seg=12)
    r = rng()
    cloth = {k: M.canvas(c, weave=1.8, rough=.95) for k, c in dict(b=BLUE, r=RED, c=CREAM, o=OCHRE).items()}
    for i, order in enumerate(("cbcb", "rcr", "cbob")):
        for j, c in enumerate(order):
            folded_cloth(.33, .48, .085, cloth[c], ((i - 1) * .365 + r.uniform(-.008, .008), r.uniform(-.012, .012), .775 + j * .088), (0, 0, r.uniform(-4, 4)))
    for i, c in enumerate("rcbcr"):  # rolled ones below
        cyl(.092, .50, cloth[c], (-.43 + i * .215, .25, .345), (90, 0, 0), bevel=.03, seg=26)
        hoop(.05, .006, M.canvas(CREAM), (-.43 + i * .215, -.252, .345), (90, 0, 0), n=22, seg=6)


@prop(MAP, 1, "weighing-chair", "Weighing chair", 190,
      "A plush seat hung from a brass balance with a sliding weight and a painted dial.",
      "Swimmers were weighed before every race. It stands wherever there was an argument.", "box", "metal", yaw=28, pitch=14)
def weighing_chair():
    br, green, plush = brass("#c98f35", tarnish=.7), iron("#24544b", tarnish=.4), M.velvet(RED)
    box(.92, .86, .07, green, (0, 0, .055), bevel=.022, seg=3)
    for x in (-1, 1):
        for y in (-1, 1):
            ball(.045, br, (x * .40, y * .37, .03), scale=(1, 1, .7), sub=3)
    lathe(rounded([(0, 0), (.11, 0, .02), (.11, .05, .01), (.055, .10, .03), (.045, .5), (.055, .95, .02), (.075, 1.0, .01), (.075, 1.04, .01), (0, 1.05)], 3), green, (0, .30, .085), seg=30)
    cyl(.026, .34, br, (0, .335, 1.10), seg=18)
    beam((-.44, .30, 1.17), (.44, .30, 1.17), .05, .026, br, bevel=.006)
    for i in range(17):
        box(.004, .004, .025 if i % 4 else .04, M.smooth("#33241a", .6), (-.40 + i * .05, .270, 1.17), bevel=.001)
    cyl(.05, .07, br, (.18, .335, 1.16), (90, 0, 0), seg=26)
    lathe(rounded([(0, 0), (.04, 0, .01), (.055, .06, .02), (.02, .11, .02), (0, .115)], 3), br, (-.43, .30, 1.03), seg=24)
    lathe(rounded([(0, 0), (.150, 0, .012), (.158, .022, .008), (.150, .050, .01), (.132, .042), (0, .042)], 2), br, (0, .325, 1.36), (90, 0, 0), seg=44)

    def dial(g, S, base):
        x, y, z = g.split(g.p)
        r, a = g.length(x, y), g.mul(g.angle(y, x), 24 / TAU)
        tick = g.mul(g.mul(g.step(.098, .100, r), g.step(.122, .120, r)), g.step(.10, .06, g.absolute(g.sub(g.frac(a), .5))))
        return g.mix(g.mix(base, "#231a16", tick), RED, g.mul(g.step(.090, .088, r), g.step(.082, .084, r)))
    moved(group(lambda: (cyl(.131, .004, M.smooth(CREAM, .3, coat=.6, pattern=dial), seg=44, bevel=.001, raw=True), beam((0, -.02, .008), (.055, .085, .008), .010, .003, M.smooth("#231a16", .5), bevel=.001), bolt((0, 0, .005), br, .012))), (0, .284, 1.36), (90, 0, 0))
    # The chair itself
    box(.60, .52, .06, br, (0, -.07, .46), bevel=.018, seg=3)
    ball(1, plush, (0, -.07, .52), scale=(.28, .24, .065), sub=4, shape=lambda v: V(math.copysign(abs(v.x) ** .55, v.x), math.copysign(abs(v.y) ** .55, v.y), v.z))
    plate(smooth2d([(-.25, 0), (.25, 0), (.27, .30), (.16, .44), (-.16, .44), (-.27, .30)], 4), .05, plush, (0, .20, .54), (82, 0, 0), bevel=.02, seg=3)
    tube([(-.27, .20, .52), (-.29, .235, .84), (-.17, .255, 1.0), (.17, .255, 1.0), (.29, .235, .84), (.27, .20, .52)], .017, br, smooth=5, seg=10)
    for s in (-1, 1):
        tube([(s * .28, .20, .74), (s * .33, .0, .76), (s * .32, -.26, .72), (s * .29, -.29, .60), (s * .28, -.27, .48)], .016, br, smooth=4, seg=10)
        for y in (-.27, .13):
            tube([(s * .26, y, .44), (s * .27, y, .10)], .015, br, seg=10)
        ball(.026, br, (s * .32, -.27, .725), sub=3)
    box(.44, .20, .02, br, (0, -.36, .20), bevel=.008)
    for s in (-1, 1):
        tube([(s * .20, -.30, .44), (s * .20, -.36, .21)], .010, br, seg=8)


@prop(MAP, 1, "lobster-float", "Inflatable lobster", 150,
      "A fat red lobster of shiny rubber with stitched seams, two big claws and a valve in its tail.",
      "The red club's mascot. The blue club has let the air out of it eleven times.", "box", "rubber", yaw=30, pitch=26)
def lobster_float():
    red, dark, pale = rubber("#c93a2a"), rubber("#8e2219"), rubber("#f0c9a0")
    ball(1, red, (0, -.12, .24), scale=(.29, .42, .22), sub=4)
    ball(1, pale, (0, -.12, .17), scale=(.25, .37, .165), sub=4)
    for i in range(4):  # tail
        k = 1 - i * .13
        ball(1, red if i % 2 == 0 else dark, (0, .27 + i * .135, .22 - i * .012), scale=(.23 * k, .115, .17 * k), sub=4)
    for i in range(5):
        a = math.radians(-50 + i * 25)
        ball(1, red if i % 2 else dark, (math.sin(a) * .17, .80 + math.cos(a) * .10, .15), (0, 0, -math.degrees(a)), scale=(.062, .14, .042), sub=3)
    for s in (-1, 1):
        tube([(s * .20, -.34, .24), (s * .44, -.42, .27), (s * .50, -.60, .26)], .075, red, smooth=4, radii=[1, .85, .95], seg=16)
        ball(1, red, (s * .47, -.78, .25), (0, 0, s * 12), scale=(.135, .21, .095), sub=4)
        ball(1, dark, (s * .335, -.80, .25), (0, 0, s * -22), scale=(.060, .16, .065), sub=4)
        for i in range(3):
            tube([(s * .24, -.14 + i * .14, .18), (s * .40, -.13 + i * .16, .16), (s * .47, -.09 + i * .18, .05)], .032, dark, smooth=3, radii=[1, .9, .7], seg=10)
        tube([(s * .09, -.48, .33), (s * .11, -.53, .41)], .026, red, seg=12)
        ball(.050, M.smooth("#fbf7ee", .2, coat=.8), (s * .11, -.545, .44), sub=3)
        ball(.024, M.smooth("#181312", .15, coat=1), (s * .115, -.588, .445), sub=3)
        tube([(s * .06, -.51, .28), (s * .16, -.72, .42), (s * .30, -.86, .50)], .010, dark, smooth=4, radii=[1.3, 1, .6], seg=8)
    tube([(.07 * math.cos(a), -.525 + .012 * math.cos(a * 2), .23 + .035 * math.sin(a)) for a in [math.pi + math.pi * i / 10 for i in range(11)]], .007, M.smooth("#5a1510", .5), seg=6)
    tube([(math.cos(a) * .291, -.12 + math.sin(a) * .421, .235) for a in [TAU * i / 48 for i in range(48)]], .009, dark, closed=True, seg=6)
    cyl(.022, .035, pale, (.09, .24, .375), (-15, 20, 0), seg=16)


@prop(MAP, 1, "bath-boiler", "Copper bath boiler", 185,
      "A round copper tank on lion feet with a pressure gauge, a tap and a stovepipe stub.",
      "Warm to the touch, so nobody wonders why one of them is breathing.", "cylinder", "metal", yaw=24, pitch=14)
def bath_boiler():
    cop, br, ir = copper(hammer=.6), brass(), iron()
    lathe(rounded([(0, .16), (.34, .16, .03), (.40, .20, .03), (.40, .42), (.40, 1.02, .02), (.37, 1.10, .04), (.24, 1.20, .05), (.10, 1.235, .02), (.10, 1.36), (.115, 1.365, .006), (.115, 1.39, .006), (.085, 1.392), (.085, 1.25), (0, 1.25)], 4), cop, seg=60)
    for z in (.27, .66, .98):
        ring(.399, .010, .042, br, (0, 0, z), seg=60)
        for i in range(20):
            a = TAU * i / 20
            bolt((math.cos(a) * .409, math.sin(a) * .409, z + .021), br, .010, (0, 90, math.degrees(a)))
    for i in range(3):
        a = TAU * i / 3 + math.pi / 6
        tube([(math.cos(a) * .30, math.sin(a) * .30, .20), (math.cos(a) * .38, math.sin(a) * .38, .12), (math.cos(a) * .35, math.sin(a) * .35, .05), (math.cos(a) * .41, math.sin(a) * .41, .025)], .034, br, smooth=4, radii=[1, 1.1, .8, 1.1], seg=12)
    box(.26, .03, .20, ir, (0, -.405, .46), bevel=.012, seg=3)
    for i in range(4):
        box(.19, .008, .014, M.glow("#ff9a3d", 3.0), (0, -.422, .40 + i * .038), bevel=.002)
    for s in (-1, 1):
        cyl(.012, .06, br, (-.135, -.415, .46 + s * .06 - .03), seg=10)
    tube([(.09, -.43, .46), (.09, -.46, .46), (.09, -.46, .52), (.09, -.43, .52)], .008, br, smooth=2, seg=8)
    moved(group(lambda: (lathe(rounded([(0, 0), (.075, 0, .006), (.080, .028, .008), (.066, .034), (0, .034)], 2), br, seg=34),
                         cyl(.066, .003, M.smooth(CREAM, .3, coat=.7), (0, 0, .034), seg=30, bevel=.0008), beam((0, -.012, .040), (.030, .040, .040), .007, .002, M.smooth("#8d1f18", .5), bevel=.0006))), (0, -.395, .80), (90, 0, 0))
    tube([(.24, -.33, .33), (.29, -.42, .33), (.29, -.46, .32), (.29, -.465, .26)], .020, br, smooth=4, seg=12)
    moved(group(lambda: (cyl(.010, .05, br, seg=8, bevel=.001), tube([(-.045, 0, .05), (.045, 0, .05)], .010, br, seg=8), tube([(0, -.045, .05), (0, .045, .05)], .010, br, seg=8))), (.29, -.42, .345), (0, 0, 20))
    tube([(-.36, .12, .90), (-.46, .15, .90), (-.47, .155, .80), (-.47, .155, .36), (-.44, .145, .28), (-.36, .12, .28)], .020, cop, smooth=4, seg=12)


@prop(MAP, 1, "race-clock", "Race clock on a stand", 160,
      "A big white face with one red hand, in a blue iron stand on wheels.",
      "It is always ten seconds slow. Both clubs have proof.", "box", "metal", yaw=24, pitch=10)
def race_clock():
    blue, br = enamel(BLUE), brass()

    def face(g, S, base):
        x, y, z = g.split(g.p)
        r, a = g.length(x, y), g.angle(y, x)
        fine = g.mul(g.mul(g.step(.325, .328, r), g.step(.355, .352, r)), g.step(.12, .08, g.absolute(g.sub(g.frac(g.mul(a, 60 / TAU)), .5))))
        bold = g.mul(g.mul(g.step(.275, .278, r), g.step(.355, .352, r)), g.step(.07, .055, g.absolute(g.sub(g.frac(g.add(g.mul(a, 12 / TAU), .5)), .5))))
        c = g.mix(base, "#1c2430", g.add(fine, bold))
        return g.mix(c, BLUE, g.mul(g.step(.12, .118, r), g.step(.108, .110, r)))

    def clock():
        lathe(rounded([(0, -.055), (.39, -.055, .02), (.42, -.02, .02), (.42, .05, .012), (.39, .062, .008), (.375, .045), (0, .045)], 3), blue, seg=64)
        cyl(.374, .004, M.smooth("#f7f2e4", .35, coat=.5, pattern=face), (0, 0, .045), seg=64, bevel=.001, raw=True)
        hoop(.392, .012, br, (0, 0, .062), n=64, seg=8)
        beam((.045, -.07, .058), (-.19, .275, .058), .022, .005, M.smooth("#c02b20", .35, coat=.4), bevel=.002)
        beam((-.03, -.04, .064), (.13, .16, .064), .030, .005, M.smooth("#1c2430", .4), bevel=.002)
        lathe(rounded([(0, 0), (.028, 0), (.022, .016, .006), (0, .018)]), br, (0, 0, .062), seg=20)
    moved(group(clock), (0, 0, 1.02), (90, 0, 0))
    for s in (-1, 1):
        tube([(s * .445, .0, 1.02), (s * .445, 0, .62), (s * .36, 0, .30), (s * .36, 0, .13)], .024, blue, smooth=4, seg=12)
        cyl(.034, .05, br, (s * .405, 0, 1.02), (0, s * 90, 0), seg=20)
        beam((s * .36, -.27, .13), (s * .36, .27, .13), .06, .045, blue, bevel=.012)
        for y in (-.25, .25):
            castor((s * .36, y), .055)
    tube([(-.40, 0, .42), (0, 0, .38), (.40, 0, .42)], .018, blue, smooth=5, seg=10)
    tube([(-.36, 0, .15), (.36, 0, .15)], .018, blue, seg=10)
    ball(.036, br, (0, 0, 1.465), sub=3)


# ================================================================== medium


@prop(MAP, 2, "beach-ball", "Striped beach ball", 100,
      "Six panels in blue, cream and ochre with a white cap and a little valve.",
      "Rolls away when it is bumped. So can you.", "capsule", "rubber", yaw=22, pitch=22)
def beach_ball():
    def panels(g, S, base):
        x, y, z = g.split(g.p)
        a = g.mul(g.angle(y, x), 6 / TAU)
        k = g.frac(g.mul(a, 1 / 3))
        c = g.mix(BLUE, CREAM, g.step(.332, .334, k))
        c = g.mix(c, OCHRE, g.step(.665, .667, k))
        seam = g.step(.485, .49, g.absolute(g.sub(g.frac(a), .5)))
        c = g.mix(c, "#6a5a48", g.mul(seam, .55))
        return g.mix(c, "#f7f3e8", g.step(.355, .358, g.absolute(z)))
    R = .38
    ball(R, M.smooth(CREAM, .30, coat=.5, pattern=panels), (0, 0, R), (24, 18, 0), sub=5, raw=True)
    moved(group(lambda: (cyl(.022, .014, rubber("#f7f3e8"), (.10, 0, R * .955), seg=18), cyl(.010, .012, rubber(RED), (.10, 0, R * .955 + .012), seg=12))), (0, 0, R), (24, 18, 0))


@prop(MAP, 2, "mop-bucket", "Mop and bucket", 110,
      "A zinc pail with a wringer, grey suds and a string mop leaning in it.",
      "The floor is always wet and there is always one of these. Perfect.", "cylinder", "metal", yaw=26, pitch=16)
def mop_bucket():
    zinc, wood = M.steel("#a9b0b2", rough=.42, brush=.4, tarnish=.8), oak("#b98348")
    lathe(rounded([(0, .03), (.185, .03), (.19, .0, .008), (.21, .0, .008), (.215, .035, .006), (.275, .40, .008), (.292, .405, .009), (.292, .425, .009), (.265, .425), (.206, .06), (0, .06)], 3), zinc, seg=52)
    for z, r_ in ((.13, .234), (.29, .260)):
        hoop(r_, .007, zinc, (0, 0, z), n=52, seg=6)
    lathe(rounded([(0, .33), (.248, .33), (.248, .325), (0, .325)]), M.smooth("#aebfbf", .12, coat=.9), seg=40)
    r, foam = rng(), M.smooth("#eef4f3", .4, sss=.3)
    for i in range(16):
        a, d = r.uniform(0, TAU), math.sqrt(r.random()) * .21
        ball(r.uniform(.018, .045), foam, (math.cos(a) * d, math.sin(a) * d, .333), scale=(1, 1, .6), sub=2)
    tube([(-.288, 0, .39), (-.27, -.17, .33), (0, -.305, .28), (.27, -.17, .33), (.288, 0, .39)], .009, zinc, smooth=6, seg=8)
    cyl(.018, .13, wood, (-.065, -.305, .28), (0, 90, 0), seg=14)
    for s in (-1, 1):
        bolt((s * .286, 0, .39), zinc, .020, (0, 90 * s, 0))
    top, low = V(.13, .17, 1.12), V(-.03, -.02, .44)
    tube([low, top], .017, wood, seg=14)
    ball(.021, wood, top, sub=3)
    lathe(rounded([(0, 0), (.05, 0, .01), (.045, .05, .01), (.022, .09, .01), (0, .09)], 2), zinc, low - V(.012, .015, .05), (15, 13, 0), seg=22)
    yarn = M.fibre("#d9d2bd", .95)
    for i in range(30):
        a = TAU * i * .382
        k = r.uniform(.7, 1.0)
        tube([(low.x - .01 + math.cos(a) * .03, low.y + math.sin(a) * .03, .41), (low.x + math.cos(a) * .10 * k, low.y + math.sin(a) * .10 * k, .385), (low.x + math.cos(a) * .185 * k, low.y + math.sin(a) * .17 * k, .335)], .013, yarn, smooth=3, seg=6)


@prop(MAP, 2, "bath-stool", "Slatted bath stool", 105,
      "Pale wood slats on four splayed legs, with rubber feet and a hand hole.",
      "One in every shower stall. An empty stall without one looks wrong.", "box", "wood", yaw=30, pitch=20)
def bath_stool():
    wood, foot = M.timber("#c79a62", wear=1.0), rubber("#39322e")
    H = .66
    for i in range(6):
        y = (i - 2.5) * .078
        if i in (2, 3):
            for s in (-1, 1):
                box(.20, .064, .034, wood, (s * .17, y, H), bevel=.010, wonk=.04, grain="x")
        else:
            box(.54, .064, .034, wood, (0, y, H), bevel=.010, wonk=.04, grain="x")
    for x in (-.075, .075):
        box(.03, .15, .03, wood, (x, 0, H), bevel=.008)
    for s in (-1, 1):
        box(.046, .46, .05, wood, (s * .20, 0, H - .042), bevel=.010, grain="y")
        for t in (-1, 1):
            beam((s * .255, t * .235, .02), (s * .195, t * .165, H - .05), .046, .046, wood, bevel=.010)
            cyl(.034, .035, foot, (s * .256, t * .236, .0), seg=18)
            for i in range(2):
                bolt((s * .20, t * (.12 + i * .078), H + .017), brass(), .008)
        beam((s * .232, -.21, .24), (s * .232, .21, .24), .032, .026, wood, bevel=.007)
    beam((-.225, 0, .24), (.225, 0, .24), .032, .026, wood, bevel=.007)


@prop(MAP, 2, "club-trophy", "Challenge trophy", 115,
      "A silver cup with two swan-neck handles, a dolphin on the lid and ribbons in both colours.",
      "Nobody agrees on who won it last. It belongs on any shelf, and also on the floor.", "cylinder", "metal", yaw=20, pitch=12)
def club_trophy():
    si, wood = M.steel("#cfd2d0", rough=.24, brush=.2, tarnish=.55), oak("#54301c", rough=.3)
    lathe(rounded([(0, 0), (.20, 0, .012), (.20, .05, .012), (.175, .065, .008), (.175, .14, .012), (0, .14)], 3), wood, seg=48)
    lathe(rounded([(0, .14), (.125, .14, .01), (.12, .165, .015), (.05, .20, .03), (.032, .27, .02), (.045, .30, .015), (.045, .32, .01), (.03, .335, .01), (.075, .37, .04), (.165, .46, .05), (.195, .60, .05), (.205, .70, .006), (.215, .705, .006), (.215, .72, .006), (0, .72)], 4), si, seg=56)
    lathe(rounded([(0, .72), (.200, .722), (.19, .745, .015), (.09, .80, .04), (.03, .82, .01), (0, .825)], 4), si, seg=48)
    ring(.190, .010, .03, brass(), (0, 0, .575), seg=52)
    for s in (-1, 1):
        tube([(s * .185, 0, .64), (s * .27, 0, .70), (s * .32, 0, .62), (s * .27, 0, .49), (s * .19, 0, .43), (s * .13, 0, .44)], .016, si, smooth=6, radii=[1, 1.1, 1.2, 1, .8, .7], seg=12)
        ball(.024, si, (s * .275, 0, .715), sub=3)
    # The dolphin: a leaping curve with fins
    body = [(-.125, 0, .885), (-.075, 0, .925), (-.005, 0, .940), (.060, 0, .905), (.095, 0, .845)]
    tube(body, .030, si, smooth=6, radii=[.42, 1.15, 1.35, .85, .35], seg=16)
    plate(smooth2d([(0, 0), (.05, .02), (.055, .06), (.02, .045)], 3), .010, si, (-.010, .005, .965), (90, 0, 0), bevel=.003)
    for s in (-1, 1):
        plate(smooth2d([(0, -.012), (.055, -.02), (.065, .005), (.02, .02)], 3), .009, si, (.092, 0, .852), (0, 30, s * 38), bevel=.003)
    for i, (x, h) in enumerate(((-.045, .050), (.0, .085), (.045, .040))):  # the wave below it
        ball(1, si, (x, 0, .815), scale=(.040, .045, h), sub=3)
    for s in (-1, 1):
        ball(.006, M.smooth("#1d1f22", .3), (-.082, s * .030, .930), sub=2)
    moved(group(lambda: plate(slab(.17, .056, .012), .008, brass(), bevel=.003)), (0, -.176, .102), (90, 0, 0))
    for s, c in ((-1, BLUE), (1, RED)):
        def tail(u, v, s=s):
            return V(s * (.265 + .035 * v + (u - .5) * .045), -.035 - .02 * math.sin(v * 7), .60 - v * .30 + .01 * math.sin(u * 5))
        sheet(5, 14, tail, .004, M.velvet(c))
        ball(.030, M.velvet(c), (s * .285, -.022, .61), scale=(1.3, .6, .9), sub=3)


@prop(MAP, 2, "float-stack", "Stack of swim floats", 100,
      "Five cork boards in club colours, piled a little crooked, with worn corners.",
      "Low and wide. Children stack them, so no stack is ever straight.", "box", "wood", yaw=32, pitch=24)
def float_stack():
    r = rng()

    def look(colour):
        def f(g, S, base):
            x, y, z = g.split(g.p)
            n = g.step(.60, .68, g.noise(g.p, 38.0, 3.0, .6))
            c = g.mix(base, "#7b4f2a", g.mul(n, .28))
            return g.mix(c, CREAM, g.mul(g.step(.075, .073, g.absolute(g.sub(y, .02))), g.step(.035, .037, g.absolute(g.sub(y, .02)))))
        return M.smooth(colour, .8, bump=1.8, mottle=1.6, pattern=f)
    out = [(x * (1 - .10 * max(0, y) / .38), y * (1 + .06 * (y > 0))) for x, y in slab(.52, .76, .13, 6)]
    top = [(x * (1 - .55 * max(0, y / .38) ** 2), y) for x, y in out]
    for i, c in enumerate((BLUE, OCHRE, RED, "#4f94b8", "#c9794a")):
        plate(top if i % 2 else out, .088, look(c), (r.uniform(-.025, .025), r.uniform(-.025, .025), .046 + i * .091), (0, 0, r.uniform(-9, 9) + (180 if i % 2 else 0)), bevel=.022, seg=3)
    rope([(.02 + math.cos(a) * .10, -.20 + math.sin(a) * .07, .464 + .022 * math.sin(a)) for a in [TAU * i / 26 for i in range(26)]], .010, M.fibre("#e2cfa0"), strands=3, seg=5, closed=True)


@prop(MAP, 2, "parlour-fern", "Fern in a glazed pot", 100,
      "Arching green fronds over a blue glazed pot on a small iron foot.",
      "Steam keeps them happy, so they stand everywhere. The leaves tremble when you run.", "cylinder", "ceramic", yaw=20, pitch=16)
def parlour_fern():
    def scales(g, S, base):
        x, y, z = g.split(g.p)
        w = g.sin(g.add(g.mul(z, 120.0), g.mul(g.sin(g.mul(g.angle(y, x), 14.0)), 1.6)))
        return g.mix(base, "#8fc0d6", g.mul(g.step(.55, .85, w), .75))
    lathe(rounded([(0, .05), (.13, .05, .02), (.17, .09, .03), (.215, .24, .05), (.225, .34, .02), (.248, .355, .010), (.248, .395, .012), (.215, .398), (.205, .33), (0, .33)], 4), M.glazed("#1c5688", pattern=scales), seg=56)
    lathe(rounded([(0, 0), (.16, 0, .010), (.15, .025, .01), (.12, .05), (0, .05)], 2), iron(), seg=40)
    lathe(rounded([(0, .345), (.205, .345), (.205, .33), (0, .33)]), M.smooth("#3b2a1f", .95, bump=3.0, mottle=2.0), seg=30)
    r = rng()
    green = [M.leafy("#4f8a3a", "#a7c65a", vein=.03), M.leafy("#3c7433", "#86b04c", vein=.03)]
    for i in range(15):
        a, L, up = i * 2.4 + r.uniform(-.2, .2), r.uniform(.30, .42), r.uniform(.30, .62)
        P = [V(math.cos(a) * L * t, math.sin(a) * L * t, .345 + up * 1.7 * t - 1.35 * up * t * t) for t in [j / 11 for j in range(12)]]
        tube(P, .0055, green[1], seg=5, radii=[1.2 - .08 * j for j in range(12)])
        side = V(-math.sin(a), math.cos(a), 0)
        for j in range(1, 11):
            w = .115 * math.sin(math.pi * (j + .8) / 12.2) ** .8
            for s in (-1, 1):
                q, d = P[j], (P[min(11, j + 1)] - P[j - 1]).normalized()
                tip = q + side * s * w + d * w * .35 - V(0, 0, w * .32)
                m_, n_ = q + (tip - q) * .5, d * .020
                plate_pts = [q - n_ * .7, m_ + n_, tip, m_ - n_ * .4]
                bm = bmesh.new()
                vs = [bm.verts.new(p) for p in plate_pts]
                bm.faces.new(vs)
                ex = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
                bmesh.ops.translate(bm, verts=[g for g in ex["geom"] if isinstance(g, bmesh.types.BMVert)], vec=(0, 0, .003))
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                part(bm, green[(i + j) % 2])


# ================================================================== tiny


@prop(MAP, 3, "soap-dish", "Soap in a dish", 55,
      "A worn green bar with a stamped wave, on a ribbed white dish with a few bubbles.",
      "Fits on every ledge and every floor. Slippery company.", "box", "ceramic", yaw=26, pitch=24)
def soap_dish():
    white = M.glazed("#eef0ea", rough=.12)
    out = slab(.45, .27, .075, 7)
    plate(out, .030, white, (0, 0, .028), bevel=.012, seg=3)
    tube([(p[0] * .97, p[1] * .97, .048) for p in out], .014, white, closed=True, seg=8)
    for i in range(7):
        box(.012, .17, .012, white, (-.12 + i * .04, 0, .046), bevel=.005)
    for x in (-1, 1):
        for y in (-1, 1):
            ball(.018, white, (x * .14, y * .08, .012), sub=2)
    soap = M.smooth("#8fb98a", .32, coat=.5, sss=.5)
    ball(1, soap, (0, 0, .098), (0, 0, 7), scale=(.150, .092, .048), sub=5, shape=lambda v: V(math.copysign(abs(v.x) ** .62, v.x), math.copysign(abs(v.y) ** .62, v.y), math.copysign(abs(v.z) ** .75, v.z)))
    pale = M.smooth("#a9cda2", .35, coat=.4)
    for k in (-1, 0, 1):
        tube([(-.085 + .17 * t, k * .026 + .010 * math.sin(t * 13), .1445 - .004 * abs(k)) for t in [i / 24 for i in range(25)]], .0045, pale, seg=5)
    r, foam = rng(), M.smooth("#f7fbfb", .2, coat=.8, sss=.3)
    for i in range(13):
        a = r.uniform(-.6, 2.0)
        ball(r.uniform(.009, .022), foam, (math.cos(a) * .155, math.sin(a) * .095, r.uniform(.058, .085)), sub=2)


@prop(MAP, 3, "race-stopwatch", "Stopwatch", 60,
      "A fat nickel case with a white face, a crown on top and a blue cord.",
      "Lies where the timekeeper dropped it. There are always two, and they disagree.", "cylinder", "metal", yaw=18, pitch=26)
def race_stopwatch():
    ni, ink = M.steel("#c7c5bd", rough=.26, brush=.2), M.smooth("#1d2026", .5)

    def face(g, S, base):
        x, y, z = g.split(g.p)
        r, a = g.length(x, y), g.angle(y, x)
        t = g.mul(g.mul(g.step(.110, .112, r), g.step(.126, .124, r)), g.step(.14, .09, g.absolute(g.sub(g.frac(g.mul(a, 60 / TAU)), .5))))
        b = g.mul(g.mul(g.step(.095, .097, r), g.step(.126, .124, r)), g.step(.07, .05, g.absolute(g.sub(g.frac(g.add(g.mul(a, 12 / TAU), .5)), .5))))
        d = g.length(x, g.add(y, .048))
        small = g.mul(g.step(.029, .028, d), g.step(.025, .026, d))
        return g.mix(g.mix(base, "#1d2026", g.add(t, b)), RED, small)

    def watch():
        lathe(rounded([(0, 0), (.12, 0, .02), (.158, .030, .02), (.158, .055, .015), (.140, .072, .008), (.130, .066), (0, .066)], 4), ni, seg=56)
        cyl(.131, .003, M.smooth("#f6f1e2", .35, coat=.5, pattern=face), (0, 0, .064), seg=48, bevel=.0006, raw=True)
        beam((-.012, -.030, .071), (.040, .095, .071), .007, .002, M.smooth("#b8281e", .4), bevel=.0006)
        beam((0, -.048, .070), (-.016, -.034, .070), .004, .002, ink, bevel=.0005)
        lathe(rounded([(0, 0), (.009, 0), (.007, .006, .002), (0, .007)]), ni, (0, 0, .069), seg=14)
        moved(group(lambda: (cyl(.018, .035, ni, seg=18), lathe(rounded([(0, .033), (.030, .033, .004), (.030, .062, .006), (0, .066)], 2), brass(), seg=26, flute=(18, .05)))), (0, .152, .038), (-90, 0, 0))
        for s in (-1, 1):
            moved(group(lambda: (cyl(.010, .026, ni, seg=12), cyl(.016, .014, ni, (0, 0, .022), seg=16))), (s * .098, .118, .038), (-90, 0, -s * 40))
        hoop(.036, .006, ni, (0, .222, .038), n=26, seg=8)
    moved(group(watch), (0, -.03, 0))
    rope([(.0, .20, .040), (.07, .245, .012), (.17, .20, .010), (.205, .06, .010), (.19, -.10, .010), (.10, -.21, .010), (-.04, -.235, .010), (-.17, -.17, .010), (-.215, -.02, .010), (-.18, .13, .010), (-.08, .235, .012), (0, .20, .042)], .0085, M.fibre(BLUE, .8), strands=2, seg=5)


@prop(MAP, 3, "swim-goggles", "Leather swim goggles", 55,
      "Round sea-green lenses in brass rims, joined by a leather strap.",
      "Look for a bench. Or for somebody who cannot see where they are swimming.", "box", "fabric", yaw=22, pitch=22)
def swim_goggles():
    br, lt = brass(tarnish=.4), M.leather("#7a4424")
    for s in (-1, 1):
        def eye():
            lathe(rounded([(.052, 0), (.080, 0, .010), (.084, .030, .010), (.074, .056, .006), (.064, .056), (.058, .02)], 3), lt, seg=40)
            ring(.060, .018, .020, br, (0, 0, .050), seg=44)
            for i in range(10):
                a = TAU * i / 10
                bolt((math.cos(a) * .070, math.sin(a) * .070, .070), br, .0045)
            lathe(rounded([(0, .064), (.035, .062, .02), (.062, .056), (.062, .050), (0, .056)], 3), M.glass("#3fa39a", rough=.03, clear=.8), seg=36)
        moved(group(eye), (s * .102, -.06, .090), (72, 0, s * 10))
    tube([(-.026, -.095, .098), (0, -.105, .108), (.026, -.095, .098)], .011, br, smooth=3, seg=8)
    P = [(.182, -.045, .090), (.225, .02, .070), (.20, .12, .035), (.09, .165, .026), (-.04, .150, .030), (-.15, .165, .028), (-.225, .09, .045), (-.215, 0, .075), (-.182, -.045, .090)]
    tube(P, .020, lt, smooth=5, outline=[(-.2, -1), (.2, -1), (.2, 1), (-.2, 1)])
    box(.012, .012, .055, br, (.05, .167, .030), (0, 0, 14), bevel=.003)


@prop(MAP, 3, "rolled-towel", "Rolled towel", 55,
      "A tight roll of red and cream stripes with a fringe and a string round it.",
      "On benches, on chairs, under chairs. Always one more than there are swimmers.", "box", "fabric", yaw=34, pitch=20)
def rolled_towel():
    cloth = M.canvas(CREAM, stripe=RED, stripe_width=.085, weave=2.0, rough=.96)
    L, turns, N = .46, 3.6, 90

    def spiral(a):  # just outside the last turn of the towel
        return .022 + .0147 * 1.75 * (2.6 + (a / TAU - .6) % 1) + .014

    def roll(u, v):
        t = v * turns * TAU
        r = .022 + .0147 * t / TAU * 1.75
        return V((u - .5) * L * (1 - .012 * math.sin(t * 1.3)), math.cos(t) * r, .118 + math.sin(t) * r * .93)
    sheet(12, N, roll, .017, cloth)
    fringe = M.fibre(CREAM, .95)
    r = rng()
    for i in range(20):
        x = (i / 19 - .5) * L * .94
        tube([(x, -.095, .062), (x + r.uniform(-.006, .006), -.118, .036), (x + r.uniform(-.012, .012), -.142, .008)], .005, fringe, smooth=2, seg=5)
    for x in (-.12, .12):
        rope([(x, math.cos(a) * spiral(a), .118 + math.sin(a) * spiral(a) * .93) for a in [TAU * i / 30 for i in range(30)]], .006, M.fibre(BLUE, .85), closed=True, strands=2, seg=5)


@prop(MAP, 3, "bath-sponge", "Sea sponge", 50,
      "A golden natural sponge full of holes, soft and a little lopsided.",
      "Weighs nothing and looks like nothing. That is the whole idea.", "capsule", "fabric", yaw=20, pitch=20)
def bath_sponge():
    def look(g, S):
        c, n = g.cells(g.p, 26.0, "F1"), g.noise(g.p, 12.0, 4.0, .6)
        hole = g.step(.34, .16, c)
        col = g.mix(g.mix("#dba44c", "#f0c873", g.step(.35, .7, n)), "#7a4a1c", hole)
        return dict(color=col, rough=.95, height=g.sub(g.mul(n, .5), g.mul(hole, 1.0)), bump=5.0, edge="#f7dc9a", edge_amount=.6, crease="#6d421a")
    sp = M.custom(look)
    lump = lambda v: v * (1 + .085 * math.sin(v.x * 5 + 1) * math.sin(v.y * 6 + 2) + .07 * math.sin(v.z * 7 + v.x * 5) + .035 * math.sin(v.x * 17 + v.y * 13) * math.sin(v.z * 19))
    ball(.165, sp, (0, 0, .135), scale=(1.18, .92, .84), sub=5, shape=lump)
    ball(.085, sp, (.125, -.055, .085), scale=(1, 1, .95), sub=4, shape=lump)
    ball(.075, sp, (-.135, .045, .075), scale=(1, 1, .95), sub=4, shape=lump)


@prop(MAP, 3, "bathing-cap", "Bathing cap", 55,
      "Blue rubber with raised petals all over and a chin strap with a brass button.",
      "Sits like a small dome. Hats on a floor are odd, bathing caps are not.", "cylinder", "rubber", yaw=22, pitch=18)
def bathing_cap():
    blue, pale = rubber(BLUE), rubber("#86b6d2")
    lathe(rounded([(.166, .004), (.176, 0, .004), (.182, .010, .005), (.178, .055, .03), (.160, .130, .05), (.115, .190, .05), (.050, .218, .03), (0, .222)], 5), blue, seg=56)
    lathe(rounded([(.166, .006), (.160, .06), (.10, .16), (0, .185)], 3), M.smooth("#123a5c", .7), seg=40)
    hoop(.178, .007, pale, (0, 0, .012), n=56, seg=8)
    for row, (z, r_, n) in enumerate(((.060, .176, 16), (.105, .166, 14), (.148, .143, 12), (.182, .108, 9), (.206, .065, 6))):
        for i in range(n):
            a = TAU * (i + .5 * (row % 2)) / n
            tilt = 90 - math.degrees(math.atan2(r_, .17)) * .55 - row * 13
            ball(1, pale if (i + row) % 3 == 0 else blue, (math.cos(a) * r_, math.sin(a) * r_, z), (0, tilt, math.degrees(a)), scale=(.030, .026, .010), sub=2)
    ball(.018, pale, (0, 0, .226), scale=(1, 1, .7), sub=3)
    tube([(.168, -.02, .012), (.185, -.10, .008), (.12, -.215, .007), (-.02, -.235, .007), (-.14, -.17, .007), (-.172, -.03, .012)], .012, blue, smooth=5, outline=[(-1, -.3), (1, -.3), (1, .3), (-1, .3)])
    lathe(rounded([(0, 0), (.015, 0), (.013, .006, .002), (0, .008)]), brass(), (.183, -.06, .020), (0, 80, -10), seg=16)


@prop(MAP, 3, "scent-bottle", "Bottle of bath salts", 60,
      "A square cut bottle of violet salts with a glass ball for a stopper and a cream label.",
      "Shelves, basins, window sills. The floor only if somebody is in a hurry.", "box", "glass", yaw=24, pitch=14)
def scent_bottle():
    gl = M.glass("#d6ecec", rough=.03)
    box(.19, .15, .225, gl, (0, 0, .1125), bevel=.020, seg=3)
    r = rng()
    box(.160, .120, .150, M.smooth("#a78bc4", .55, bump=3.0, mottle=2.4, sss=.4), (0, 0, .092), bevel=.014, seg=2)
    for i in range(22):
        ball(r.uniform(.010, .017), M.smooth(("#b79bd2", "#cdb8e2", "#9579b6")[i % 3], .4, sss=.4), (r.uniform(-.062, .062), r.uniform(-.042, .042), .168 + r.uniform(0, .008)), (r.uniform(0, 90), r.uniform(0, 90), 0), sub=1)
    lathe(rounded([(0, .220), (.050, .222, .012), (.034, .240, .01), (.032, .262), (.044, .266, .004), (.044, .278, .004), (0, .279)], 3), gl, seg=32)
    ball(.050, M.glass("#bfe0e6", rough=.02), (0, 0, .322), sub=3)
    ring(.035, .006, .010, M.velvet(RED), (0, 0, .246), seg=30)
    for s in (-1, 1):
        tube([(s * .008, -.040, .251), (s * .040, -.058, .262), (s * .046, -.060, .240), (s * .010, -.046, .246), (s * .034, -.068, .205)], .005, M.velvet(RED), smooth=3, seg=6)

    def label(g, S, base):
        x, y, z = g.split(g.p)
        edge = g.most(g.absolute(x), g.add(g.absolute(y), .021))
        frame = g.mul(g.step(.054, .055, edge), g.step(.059, .058, edge))
        wave = g.step(.0055, .0035, g.absolute(g.sub(y, g.mul(g.sin(g.mul(x, 130.0)), .008))))
        return g.mix(g.mix(base, "#5b3f7c", frame), "#1f5f94", g.mul(wave, g.step(.040, .038, g.absolute(x))))
    moved(group(lambda: plate(slab(.132, .090, .010), .003, M.paper(CREAM, pattern=label), bevel=.0008, raw=True, grain="z")), (0, -.0765, .115), (90, 0, 0))
