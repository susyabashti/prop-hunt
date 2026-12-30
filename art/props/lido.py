"""Map 8: the Coral Lido, an open-air swimming bath by the sea. 19 props."""
import math

from kit import materials as M
from kit.catalog import prop
from kit.shapes import TAU, V, ball, beam, box, cyl, group, hoop, lathe, moved, plate, rng, rope, rounded, sheet, smooth2d, tube

MAP = "lido"
CORAL, MINT, CREAM, LEMON, SEA, NAVY = "#e8654d", "#7fd0b4", "#f5e8cb", "#f3c33f", "#2f9fb0", "#27435f"
brass, iron, oak, painted, enamel = M.brass, M.iron, M.oak, M.painted, M.enamel
gloss = lambda c, **k: M.smooth(c, .30, coat=.3, **k)
matt = lambda c, **k: M.smooth(c, .62, **k)


def round_slab(w, h, r, n=5):
    """The outline of a rectangle with round corners."""
    return [(sx * (w / 2 - r) + math.cos(a) * r, sy * (h / 2 - r) + math.sin(a) * r)
            for sx, sy, q in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in [(q + i / n) * TAU / 4 for i in range(n + 1)]]


def spoked(R, at, mat, hub, n=10):
    """A wheel that stands upright and turns about X."""
    def make():
        hoop(R - .025, .025, mat, n=36, seg=10)
        cyl(.045, .08, hub, (0, 0, -.04), seg=18)
        for i in range(n):
            a = TAU * i / n
            tube([(math.cos(a) * .03, math.sin(a) * .03, 0), (math.cos(a) * (R - .03), math.sin(a) * (R - .03), 0)], .008, hub, seg=6)
    moved(group(make), (at[0], at[1], R), (0, 90, 0))


# ================================================================== large


@prop(MAP, 1, "ice-cream-cart", "Ice cream cart", 180,
      "A mint box on two big wheels, with three brass lids and a little scalloped roof.",
      "Everybody looks at it, and nobody expects it to look back.", "box", "wood", yaw=32, pitch=14)
def ice_cream_cart():
    body, trim, br = painted(MINT, wear=.6), painted(CREAM, wear=.7), brass()
    box(1.16, .64, .56, body, (0, 0, .58), bevel=.05, seg=4)
    box(1.24, .72, .05, trim, (0, 0, .88), bevel=.018, seg=3)
    box(1.20, .68, .05, trim, (0, 0, .30), bevel=.018, seg=3)
    for s in (-1, 1):
        plate(round_slab(.86, .30, .06), .022, trim, (0, s * .325, .58), (90, 0, 0), bevel=.007)
    for s in (-1, 1):
        moved(group(lambda: spoked(.29, (0, 0, 0), painted(CORAL), br)), (.22, s * .40, 0), (0, 0, 90))
    for x in (-.36, 0, .36):
        lathe(rounded([(0, .90), (.135, .90, .008), (.135, .925, .01), (.09, .985, .03), (0, 1.0)]), br, (x, 0, 0), seg=28)
        ball(.026, br, (x, 0, 1.015), sub=2)
    for x in (-.52, .52):
        for y in (-.28, .28):
            cyl(.016, .66, br, (x, y, .90), seg=12)

    def roof(u, v):
        x, y = (u - .5) * 1.36, (v - .5) * .88
        edge = max(abs(u - .5), abs(v - .5)) * 2
        drop = .05 * (1 + math.cos(u * TAU * 7)) if abs(v - .5) > .46 else .05 * (1 + math.cos(v * TAU * 4)) if abs(u - .5) > .46 else 0
        return V(x, y, 1.70 - .17 * abs(v - .5) * 2 - (.05 + drop if edge > .9 else 0))
    sheet(56, 20, roof, .014, M.canvas(CREAM, stripe=CORAL, stripe_width=.097))
    tube([(-.58, -.24, .72), (-.78, -.24, .80), (-.80, 0, .81), (-.78, .24, .80), (-.58, .24, .72)], .020, br, smooth=5, seg=12)
    for y in (-.2, .2):
        beam((-.44, y, .30), (-.44, y, .0), .05, .05, trim, bevel=.012)
    lathe(rounded([(0, 0), (.05, .14, .01), (0, .15)]), M.fibre("#d79a4c", .7), (.50, -.345, .56), seg=18)
    ball(.055, gloss("#f6b6b0"), (.50, -.345, .725), sub=3)


@prop(MAP, 1, "wicker-beach-chair", "Hooded beach chair", 170,
      "A wicker seat for two with a deep hood, lined in mint stripes.",
      "Turn the hood towards the Hunters and there is nothing to see but basket.", "box", "wood", yaw=30, pitch=14)
def wicker_beach_chair():
    cane, dark = M.fibre("#d9ae69", .7, scale=.6, contrast=1.6), M.fibre("#a87840", .74, scale=.7)
    cloth = M.canvas(CREAM, stripe=MINT, stripe_width=.07)
    W, D = 1.16, .80
    box(W, D, .40, cane, (0, 0, .24), bevel=.04, seg=3)
    for s in (-1, 1):
        plate(smooth2d([(-.40, .40), (.40, .40), (.42, 1.10), (.30, 1.46), (.02, 1.56), (-.22, 1.46), (-.34, 1.12), (-.20, .74), (-.40, .68)], 4), .05, cane, (s * (W / 2 - .025), 0, 0), (90, 0, 90), bevel=.014)
        box(.09, .44, .06, dark, (s * (W / 2 - .01), -.18, .72), bevel=.022, seg=3)

    def shell(u, v):
        a = -.12 + v * 1.86
        return V((u - .5) * (W - .08), .39 - .74 * max(0, math.sin((a - .55) * 1.05)) * (a > .55), .42 + 1.11 * min(1, math.sin(min(a, 1.5) * 1.02 + .02) + .10))
    sheet(12, 30, shell, .036, cane)
    box(W - .13, .60, .13, cloth, (0, -.04, .50), bevel=.055, seg=4)
    box(W - .13, .12, .56, cloth, (0, .25, .84), (-9, 0, 0), bevel=.05, seg=4)
    for z in (.10, .36):
        box(W + .03, D + .03, .04, dark, (0, 0, z), bevel=.016, seg=2)
    for x in (-.45, .45):
        for y in (-.30, .30):
            cyl(.04, .06, dark, (x, y, 0), seg=14)
        ball(.022, brass(), (x, -D / 2 - .012, .24), sub=2)


@prop(MAP, 1, "jukebox", "Jukebox", 190,
      "Cherry wood and chrome round an arch of coloured light tubes, with a grille of shells.",
      "It belongs in the ballroom. On the beach it needs a very good story.", "box", "wood", yaw=26, pitch=12, surface=dict(coat=.3))
def jukebox():
    wood, chrome = painted("#8d2f2a", rough=.3, wear=.35), M.steel("#cfd3cf", rough=.22, tarnish=.15)
    arch = lambda w, h, n=16: [(-w / 2, 0), (w / 2, 0)] + [(math.cos(TAU / 2 * i / n) * w / 2, h - w / 2 + math.sin(TAU / 2 * i / n) * w / 2) for i in range(n + 1)]
    plate(arch(.96, 1.50), .58, wood, (0, 0, .04), (90, 0, 0), bevel=.05, seg=4)
    box(1.02, .64, .10, wood, (0, 0, .05), bevel=.02, seg=3)
    for r, c, k in ((.415, "#ffb43c", 5), (.345, "#ef5b48", 5)):
        pts = [(-r, -.32, .20)] + [(-r, -.32, .98 + .0)] + [(math.cos(TAU / 2 - TAU / 2 * i / 12) * r, -.32, 1.02 + math.sin(TAU / 2 * i / 12) * r) for i in range(13)] + [(r, -.32, .98), (r, -.32, .20)]
        tube(pts, .030, gloss(c), seg=12)
        for s in (-1, 1):
            for z in (.24, .92):
                cyl(.040, .04, chrome, (s * r, -.32, z), seg=16, bevel=.008)
    plate(arch(.56, .50), .03, gloss(NAVY), (0, -.295, .90), (90, 0, 0), bevel=.008)
    lathe(rounded([(0, 0), (.17, 0, .004), (.17, .012, .004), (0, .012)]), matt("#1b1a1c"), (0, -.318, 1.13), (90, 0, 0), seg=36)
    cyl(.05, .016, gloss(LEMON), (0, -.328, 1.13), (90, 0, 0), seg=20)
    box(.60, .06, .11, chrome, (0, -.32, .83), (-18, 0, 0), bevel=.014, seg=3)
    for i in range(9):
        box(.042, .02, .035, gloss((CREAM, CORAL, MINT)[i % 3]), (-.23 + i * .0575, -.362, .845), (-18, 0, 0), bevel=.008)
    for i in range(7):
        a = math.radians(-60 + i * 20)
        beam((0, -.31, .22), (math.sin(a) * .27, -.31, .30 + math.cos(a) * .36), .030, .030, chrome, bevel=.010)
    lathe(rounded([(0, 0), (.055, 0, .012), (.05, .03, .012), (0, .035)]), brass(), (0, -.31, .23), (90, 0, 0), seg=20)


@prop(MAP, 1, "surfboard", "Surfboard in the sand", 155,
      "A tall board with a coral stripe, planted in a tub of sand.",
      "Thin from the side and a barn door from the front. Know which way you face.", "box", "wood", yaw=24, pitch=8)
def surfboard():
    deck = lambda c: M.smooth(c, .28, coat=.4)
    half = [(.0, 1.86), (.10, 1.78), (.20, 1.56), (.265, 1.20), (.28, .86), (.255, .50), (.19, .24), (.12, .12)]
    line = smooth2d(half + [(-x, y) for x, y in reversed(half[1:])], 4)
    bow = lambda v: V(v.x, v.y, v.z - .10 * ((v.y - .9) / .95) ** 2)
    moved(group(lambda: (plate(line, .062, deck(CREAM), bevel=.024, seg=4, bend=bow),
                         plate(smooth2d([(.0, 1.80), (.05, 1.6), (.06, .9), (.045, .22), (-.045, .22), (-.06, .9), (-.05, 1.6)], 4), .068, deck(CORAL), bevel=.004, bend=bow),
                         [plate(smooth2d([(s * .10, 1.62), (s * .155, 1.58), (s * .215, 1.0), (s * .20, .45), (s * .165, .45), (s * .175, 1.0)], 4), .067, deck(SEA), bevel=.004, bend=bow) for s in (-1, 1)])), (0, .03, .02), (86, 0, 0))
    lathe(rounded([(0, .0), (.30, 0, .03), (.36, .30, .02), (.33, .31, .01), (.31, .24), (0, .24)]), painted(MINT, wear=.9), seg=40)
    for z, r in ((.07, .325), (.23, .352)):
        hoop(r, .013, iron(), (0, 0, z), n=40, seg=8)
    ball(1, M.stone("#e6c585", chips=.2), (0, 0, .235), scale=(.315, .315, .075), sub=4, shape=lambda v: v * (1 + .05 * math.sin(v.x * 9 + v.y * 6)))


@prop(MAP, 1, "popcorn-machine", "Popcorn machine", 175,
      "A glass case full of popcorn on a coral stand with a gold crown.",
      "The popcorn never runs out and never moves. Neither should you.", "box", "metal", yaw=30, pitch=12)
def popcorn_machine():
    red, br, cream = enamel(CORAL, chips=.2), brass(), enamel(CREAM, chips=.2)
    box(.74, .62, .58, red, (0, 0, .37), bevel=.03, seg=3)
    plate(round_slab(.52, .34, .05), .02, cream, (0, -.315, .38), (90, 0, 0), bevel=.006)
    box(.80, .68, .06, br, (0, 0, .69), bevel=.016, seg=3)
    for x in (-.35, .35):
        for y in (-.29, .29):
            box(.045, .045, .72, red, (x, y, 1.07), bevel=.010)
            cyl(.05, .08, iron(), (x * .9, y * .9, 0), seg=16)
    box(.80, .68, .10, red, (0, 0, 1.47), bevel=.03, seg=3)
    lathe(rounded([(.0, .0), (.33, 0, .02), (.24, .10, .05), (.08, .17, .03), (0, .18)]), cream, (0, 0, 1.515), seg=36, flute=(12, .035))
    ball(.045, br, (0, 0, 1.73), sub=3)
    r = rng()
    ball(1, matt("#f3dc93"), (0, 0, .72), scale=(.32, .26, .26), sub=4, shape=lambda v: v * (1 + .05 * math.sin(v.x * 21 + v.y * 15) * math.sin(v.z * 19 + v.y * 9)))
    for i in range(90):
        a, d = i * 2.39996, math.sqrt((i + .5) / 90)
        x, y = math.cos(a) * d * .30, math.sin(a) * d * .245
        ball(r.uniform(.026, .036), matt(("#fbedbd", "#f6dd8c", "#fff6da")[i % 3]), (x, y, .73 + .25 * math.sqrt(max(0, 1 - d * d))), (r.uniform(0, 180), r.uniform(0, 180), 0), sub=1, shape=lambda v: v * (1 + .3 * math.sin(v.x * 5) * math.cos(v.y * 6)))
    lathe(rounded([(0, 0), (.13, 0, .03), (.15, .15, .01), (.13, .15), (.11, .04), (0, .04)]), br, (.05, .02, 1.19), (0, 14, 0), seg=28)
    cyl(.012, .14, br, (.05, .02, 1.30), seg=10)
    for y, d in ((-.30, 1), (.30, -1)):
        box(.66, .008, .70, M.glass("#fbfffd", clear=.99), (0, y, 1.07), bevel=.002)
    for x in (-.36, .36):
        box(.008, .54, .70, M.glass("#fbfffd", clear=.99), (x, 0, 1.07), bevel=.002)


@prop(MAP, 1, "potted-palm", "Potted palm", 160,
      "A bushy little palm in a scalloped mint pot.",
      "There are planters all round the terrace. One more is no surprise.", "cylinder", "ceramic", yaw=20, pitch=10)
def potted_palm():
    lathe(rounded([(0, 0), (.24, 0, .03), (.33, .34, .06), (.36, .44, .02), (.33, .46, .012), (.30, .40), (0, .40)]), M.glazed(MINT, rough=.2), seg=48, flute=(16, .025))
    hoop(.352, .018, M.glazed(CREAM, rough=.2), (0, 0, .435), n=48, seg=8)
    ball(1, M.stone("#5b4032", chips=.4), (0, 0, .395), scale=(.29, .29, .05), sub=3)
    r, bark = rng(), M.fibre("#8d6a45", .9, scale=1.2)
    for i in range(7):
        lathe(rounded([(0, 0), (.075 - i * .003, 0, .01), (.092 - i * .004, .075, .012), (0, .08)]), bark, (.012 * i * .6, 0, .40 + i * .068), seg=16)
    for i in range(15):
        a = i * 2.39996
        up, L = .95 - .055 * i, r.uniform(.52, .62)
        green = M.leafy(("#3f8a4a", "#579c4b", "#2f7a4c")[i % 3], tip="#a9c85a")

        def frond(u, v, a=a, up=up, L=L):
            d, side = v * L, (u - .5) * .20 * math.sin(math.pi * min(1, v * .93 + .07)) ** .6 * (1 + .22 * math.cos(v * TAU * 9))
            z = .88 + d * up - .95 * d * d - abs(u - .5) * .10
            c, s = math.cos(a), math.sin(a)
            return V(.03 + c * d - s * side, s * d + c * side, z)
        sheet(4, 22, frond, .007, green)


# ================================================================== medium


@prop(MAP, 2, "sandcastle", "Sandcastle", 105,
      "Four towers and a keep of damp sand, with a paper flag on top.",
      "On the beach it is perfect. Anywhere else somebody had a very big bucket.", "box", "stone", yaw=30, pitch=22)
def sandcastle():
    sand, damp = M.stone("#dfb66d", chips=.15), M.stone("#c79a55", chips=.15)
    lump = lambda k: (lambda v: V(v.x * (1 + .02 * math.sin(v.z * 40 + k)), v.y * (1 + .02 * math.sin(v.z * 33 + k)), v.z))
    ball(1, damp, (0, 0, .0), scale=(.46, .46, .10), sub=4, shape=lambda v: V(v.x * (1 + .06 * math.sin(v.y * 7)), v.y * (1 + .05 * math.sin(v.x * 8)), max(v.z, 0)))

    def tower(x, y, z, r, h, m):
        lathe(rounded([(0, 0), (r * 1.18, 0, .01), (r, h, .008), (r * .74, h, .004), (r * .74, h - .02), (0, h - .02)]), m, (x, y, z), seg=28, bend=lump(x * 9))
        for i in range(6):
            a = TAU * i / 6
            box(r * .42, r * .30, r * .40, m, (x + math.cos(a) * r * .86, y + math.sin(a) * r * .86, z + h + r * .16), (0, 0, math.degrees(a) + 90), bevel=.008)
    for x in (-.27, .27):
        for y in (-.27, .27):
            tower(x, y, .04, .095, .30, sand)
    for s in (-1, 1):
        box(.42, .09, .20, sand, (0, s * .27, .15), bevel=.02, seg=3)
        box(.09, .42, .20, sand, (s * .27, 0, .15), bevel=.02, seg=3)
    tower(0, 0, .06, .16, .44, damp)
    plate([(-.045, 0), (.045, 0), (.045, .09), (.03, .125), (0, .14), (-.03, .125), (-.045, .09)], .02, M.stone("#6d4b2b"), (0, -.318, .06), (90, 0, 0), bevel=.004)
    cyl(.007, .28, oak(), (0, 0, .46), seg=8)
    plate([(0, 0), (.15, .045), (0, .09)], .006, M.paper(CORAL), (.004, 0, .64), (90, 0, 0), bevel=.001)
    for i in range(7):
        a = i * 2.4
        ball(.020, gloss((CREAM, "#f0a894")[i % 2]), (math.cos(a) * .39, math.sin(a) * .39, .055), scale=(1, .8, .5), sub=2)


@prop(MAP, 2, "picnic-basket", "Picnic basket", 110,
      "Honey-coloured wicker with a coral checked cloth hanging out.",
      "It smells of peaches. Hunters get hungry too.", "box", "wood", yaw=30, pitch=20)
def picnic_basket():
    cane, dark = M.fibre("#c98f4b", .72, scale=.6, contrast=1.7), M.fibre("#8f5c2d", .74, scale=.7)
    box(.70, .46, .34, cane, (0, 0, .19), bevel=.04, seg=3, taper=(1.07, 1.09), cuts=(9, 6, 7), bend=lambda v: V(v.x * (1 + .012 * math.sin(v.z * 90)), v.y * (1 + .015 * math.sin(v.z * 90)), v.z))
    for z, k in ((.035, .985), (.355, 1.09)):
        tube([(x * k, y * k, z) for x, y in round_slab(.72, .48, .06)], .022, dark, closed=True, seg=8)
    for s in (-1, 1):
        box(.37, .49, .035, cane, (s * .19, 0, .388), (0, s * 3, 0), bevel=.014, seg=3)
        for y in (-.14, .14):
            box(.09, .035, .012, M.leather("#7c4526"), (s * .06, y, .412), bevel=.004)
    tube([(0, -.27, .20), (0, -.275, .46), (0, -.17, .66), (0, 0, .72), (0, .17, .66), (0, .275, .46), (0, .27, .20)], .022, dark, smooth=5, seg=10, flat=.7)

    def cloth(u, v):
        x = -.27 + u * .34
        d = v * .36
        return V(x + .012 * math.sin(v * 9 + u * 5), -.18 - min(d, .085) - .012 * math.sin(u * 19) * v, .418 - max(0, d - .085) * .98 - .01 * math.cos(u * 12))
    check = lambda g, S, c: g.mix(c, M.hexof(CREAM), g.mul(.5, g.add(g.step(.24, .26, g.absolute(g.sub(g.frac(g.div(g.split(g.p)[0], .07)), .5))), g.step(.24, .26, g.absolute(g.sub(g.frac(g.div(g.split(g.p)[2], .07)), .5))))))
    sheet(18, 22, cloth, .008, M.canvas(CORAL, pattern=check))


@prop(MAP, 2, "gramophone", "Wind-up gramophone", 115,
      "A square oak box with a crank and a great coral horn.",
      "The horn points wherever you look, so look away from the door.", "box", "wood", yaw=34, pitch=14)
def gramophone():
    wood, br = oak("#9a5a2c", rough=.35), brass()
    box(.50, .50, .20, wood, (0, 0, .13), bevel=.02, seg=3)
    box(.56, .56, .045, wood, (0, 0, .025), bevel=.016, seg=3)
    box(.54, .54, .03, wood, (0, 0, .24), bevel=.012, seg=3)
    cyl(.205, .018, iron(), (-.02, -.02, .255), seg=40, bevel=.005)
    lathe(rounded([(0, 0), (.195, 0, .003), (.195, .010, .003), (0, .010)]), matt("#1d1b1d"), (-.02, -.02, .273), seg=44)
    cyl(.062, .003, gloss(LEMON), (-.02, -.02, .283), seg=24, bevel=.001)
    tube([(.0, .21, .26), (.0, .22, .40), (.0, .20, .48), (.0, .12, .54)], .028, br, smooth=5, seg=12)
    tube([(.0, .20, .43), (.07, .10, .40), (.08, .02, .34), (.07, -.02, .30)], .014, br, smooth=5, seg=10)
    cyl(.035, .03, br, (.07, -.035, .30), (80, 0, 0), seg=18)
    horn = [(.028, 0), (.040, .12), (.066, .24), (.125, .36), (.215, .44), (.275, .465), (.283, .458), (.215, .425), (.115, .345), (.055, .23), (.028, .11), (.016, 0)]
    lathe(rounded(horn + [horn[0]], 1), enamel(CORAL, chips=.1), (0, .13, .53), (52, 0, 0), seg=48, flute=(8, .035))
    tube([(.25, .06, .13), (.32, .06, .13), (.32, .06, .22), (.37, .06, .22)], .011, br, seg=8)
    ball(.024, wood, (.385, .06, .22), scale=(1.3, 1, 1), sub=2)


@prop(MAP, 2, "cool-box", "Cool box", 120,
      "Mint enamel, a cream lid and a bottle opener on the side.",
      "Heavy, square and dull. In a hunt those are compliments.", "box", "metal", yaw=30, pitch=20)
def cool_box():
    m, c, st = enamel(MINT, chips=.3), enamel(CREAM, chips=.25), M.steel(rough=.28)
    box(.72, .46, .40, m, (0, 0, .24), bevel=.035, seg=4)
    box(.75, .49, .10, c, (0, 0, .485), bevel=.03, seg=4)
    box(.74, .48, .035, st, (0, 0, .425), bevel=.008)
    box(.70, .44, .04, st, (0, 0, .02), bevel=.01)
    box(.09, .03, .11, st, (0, -.245, .43), bevel=.010, seg=3)
    for s in (-1, 1):
        box(.02, .16, .05, st, (s * .368, 0, .33), bevel=.007)
        tube([(s * .375, -.10, .33), (s * .41, -.09, .27), (s * .415, 0, .255), (s * .41, .09, .27), (s * .375, .10, .33)], .013, st, smooth=4, seg=10)
    plate(smooth2d([(-.17, 0), (-.08, .06), (.05, .062), (.13, .01), (.20, .06), (.19, 0), (.20, -.06), (.13, -.01), (.05, -.062), (-.08, -.06)], 3), .012, c, (0, -.232, .22), (90, 0, 0), bevel=.003)
    ball(.010, matt(NAVY), (-.11, -.240, .235), sub=2)
    box(.012, .05, .08, st, (.366, -.15, .20), bevel=.004)


@prop(MAP, 2, "table-fan", "Electric fan", 100,
      "Four mint blades in a round cage on a heavy cream foot.",
      "It should be turning. Hope that nobody feels warm.", "box", "metal", yaw=28, pitch=10)
def table_fan():
    c, st, br = enamel(CREAM, chips=.2), M.steel(rough=.25), brass()
    lathe(rounded([(0, 0), (.20, 0, .02), (.19, .05, .03), (.07, .09, .03), (.045, .24, .01), (0, .24)]), c, seg=40)
    cyl(.018, .02, br, (0, -.12, .068), (18, 0, 0), seg=14)
    lathe(rounded([(0, -.11), (.06, -.10, .02), (.085, 0, .02), (.07, .10, .02), (0, .11)]), c, (0, .06, .42), (90, 0, 0), seg=28)
    box(.05, .06, .12, c, (0, .05, .29), bevel=.015, seg=3)

    def head():
        for z, R in ((.0, .262), (.045, .275), (.09, .262)):
            hoop(R, .008, st, (0, 0, z), n=44, seg=8)
        for k, z0 in ((1, .09), (-1, .0)):
            for i in range(18):
                a = TAU * i / 18
                q = lambda r, z: (math.cos(a) * r, math.sin(a) * r, z)
                tube([q(.04, z0 + k * .045), q(.16, z0 + k * .040), q(.262, z0)], .0045, st, seg=6, smooth=3)
            cyl(.05, .012, br if k > 0 else st, (0, 0, z0 + k * .045 - .006), seg=20)
        for i in range(4):
            a = TAU * i / 4
            plate(smooth2d([(.03, -.03), (.12, -.085), (.215, -.075), (.235, .0), (.18, .075), (.07, .05)], 3), .008, enamel(MINT, chips=.1), (0, 0, .045), (0, 0, math.degrees(a)), bevel=.002, bend=lambda v: V(v.x, v.y, v.z + v.y * .30))
        cyl(.035, .06, br, (0, 0, .015), seg=18)
    moved(group(head), (0, -.055, .42), (84, 0, 0))


@prop(MAP, 2, "megaphone", "Lifeguard's megaphone", 100,
      "A big coral and cream speaking horn, standing on its wide end.",
      "The lifeguard leaves it everywhere. Try not to whistle through it.", "cylinder", "metal", yaw=30, pitch=14)
def megaphone():
    red, cream, br = enamel(CORAL, chips=.35), enamel(CREAM, chips=.3), brass()
    lathe(rounded([(.245, .015), (.27, 0, .01), (.275, .03, .01), (.215, .20)], 2) + [(.205, .20), (.245, .015)], red, seg=44)
    lathe([(.216, .20), (.150, .40), (.140, .40), (.206, .20), (.216, .20)], cream, seg=44)
    lathe([(.151, .40), (.088, .60), (.078, .60), (.141, .40), (.151, .40)], red, seg=44)
    for z, r in ((.20, .217), (.40, .152), (.60, .089)):
        hoop(r, .010, br, (0, 0, z), n=40, seg=8)
    lathe(rounded([(.052, .60), (.088, .60, .004), (.075, .64, .01), (.105, .70, .012), (.092, .705, .006), (.055, .645), (.052, .60)], 2), br, seg=36)
    tube([(.0, -.180, .31), (.0, -.265, .36), (.0, -.255, .47), (.0, -.125, .50)], .017, M.leather("#7c4526"), smooth=5, seg=10)
    rope([(math.cos(TAU * i / 40) * (.112 + .0006 * i), math.sin(TAU * i / 40) * (.112 + .0006 * i), .555 - .0011 * i) for i in range(60)], .010, M.fibre(CREAM), seg=6)


# ================================================================== tiny


@prop(MAP, 3, "sand-bucket", "Bucket and spade", 60,
      "A lemon-yellow tin bucket with a red spade stuck in the sand.",
      "Children leave them all over the beach, and so will you.", "box", "metal", yaw=30, pitch=20)
def sand_bucket():
    y, red = enamel(LEMON, chips=.35, under="steel"), painted(CORAL)
    lathe(rounded([(0, 0), (.105, 0, .008), (.15, .25, .006), (.157, .262, .005), (.143, .258), (.135, .21), (0, .21)]), y, seg=36)
    ball(1, M.stone("#e2bd78", chips=.2), (0, 0, .205), scale=(.135, .135, .045), sub=3)
    hoop(.112, .006, enamel(SEA, chips=.2), (0, 0, .045), n=36, seg=6)
    for s in (-1, 1):
        ball(.014, M.steel(), (s * .152, 0, .235), sub=2)
    tube([(-.155, 0, .235), (-.13, -.09, .285), (0, -.145, .30), (.13, -.09, .285), (.155, 0, .235)], .006, M.steel(), smooth=5, seg=8)
    beam((.02, .03, .18), (.055, .06, .44), .024, .024, red, bevel=.008)
    beam((.005, .075, .44), (.105, .045, .44), .026, .026, red, bevel=.010)
    ball(.020, M.glazed("#f2a48f"), (0, -.135, .13), scale=(1.4, .5, 1.4), sub=2)


@prop(MAP, 3, "beach-sandals", "Beach sandals", 55,
      "A pair of mint rubber sandals with coral straps, one leaning on the other.",
      "One pair by the water is normal. A pair that follows you is not.", "box", "fabric", yaw=30, pitch=28)
def beach_sandals():
    outline = smooth2d([(-.055, -.15), (.045, -.155), (.062, -.05), (.068, .07), (.040, .155), (-.02, .165), (-.066, .10), (-.052, -.03)], 4)

    def one():
        plate(outline, .030, M.smooth(MINT, .6), (0, 0, .016), bevel=.009, seg=3)
        plate([(x * .93, y * .95) for x, y in outline], .012, M.smooth(CREAM, .7), (0, 0, .036), bevel=.004)
        for s in (-1, 1):
            tube([(-.005, .095, .038), (s * .025, .065, .080), (s * .056, .0, .072), (s * .060, -.045, .034)], .011, gloss(CORAL), smooth=4, seg=10, flat=.6)
        ball(.012, gloss(CORAL), (-.005, .098, .046), sub=2)
    moved(group(one), (-.075, 0, 0), (0, 0, 8))
    moved(group(one), (.080, .02, .028), (0, -24, -16))


@prop(MAP, 3, "pinwheel", "Paper pinwheel", 50,
      "Coral, lemon and mint sails on a striped stick, stuck in a ball of sand.",
      "It turns in the wind, so an unmoving one is only just believable.", "box", "wood", yaw=24, pitch=10)
def pinwheel():
    ball(1, M.stone("#dfb66d", chips=.2), (0, 0, .0), scale=(.10, .10, .065), sub=3, shape=lambda v: V(v.x, v.y, max(0, v.z)))
    for i in range(8):
        cyl(.011, .046, painted((CREAM, CORAL)[i % 2]), (0, .012, .04 + i * .044), seg=12, bevel=.001)
    for i in range(6):
        c = M.paper((CORAL, LEMON, MINT)[i % 3])

        def sail(u, v):
            r = .165 * v
            a = (u - .15) * .95 * (1 - .15 * v)
            return V(math.cos(a) * r, math.sin(a) * r, .045 * math.sin(u * math.pi / 2) * v + .004)
        moved([sheet(8, 8, sail, .004, c)], (0, -.012, .385), (90, i * 60, 0))
    ball(.018, brass(), (0, -.022, .385), sub=2)


@prop(MAP, 3, "sundae", "Ice cream sundae", 50,
      "Three scoops in a tall footed glass with a cherry and a wafer.",
      "It never melts, which ought to make somebody think.", "cylinder", "glass", yaw=28, pitch=14)
def sundae():
    lathe(rounded([(0, 0), (.075, 0, .006), (.07, .012, .006), (.016, .03, .01), (.014, .075, .01), (.05, .11, .02), (.092, .215, .01), (.098, .225, .004), (.088, .222), (.045, .118), (0, .10)]), M.smooth("#cfe6de", .08, coat=.6), seg=36, flute=(12, .02))
    for (x, y, z), c in zip(((-.040, -.022, .235), (.042, -.018, .235), (0, .036, .245), (0, .0, .300)), ("#f4a79c", "#f6e3b0", "#9ed8bd", "#f7ead0")):
        ball(.056, M.smooth(c, .5, sss=.1), (x, y, z), sub=3, shape=lambda v: v * (1 + .05 * math.sin(v.x * 11 + v.z * 7) * math.sin(v.y * 13)))
    lathe(rounded([(0, 0), (.046, .0, .01), (.036, .022, .01), (0, .032)]), gloss("#6b3520"), (0, 0, .328), seg=24, flute=(5, .22))
    ball(.021, gloss("#c61f2b"), (0, 0, .374), sub=3)
    tube([(0, 0, .39), (.008, 0, .415), (.026, 0, .432)], .003, M.fibre("#5b7a34"), smooth=3, seg=6)
    box(.052, .008, .13, M.fibre("#d79a4c", .7), (.052, .035, .335), (-14, 22, 0), bevel=.003)


@prop(MAP, 3, "box-camera", "Box camera", 70,
      "Black leather, a brass lens and a strap, set down for just a moment.",
      "The one who came back for it is still looking.", "box", "metal", yaw=32, pitch=18)
def box_camera():
    lea, br, st = M.leather("#2c2829", pebble=1.4), brass(), M.steel(rough=.25)
    box(.27, .14, .17, lea, (0, 0, .090), bevel=.014, seg=3)
    for z in (.008, .180):
        box(.28, .15, .016, st, (0, 0, z), bevel=.006, seg=3)
    box(.09, .10, .045, st, (0, 0, .208), bevel=.010, seg=3)
    plate(round_slab(.055, .028, .006), .006, gloss(NAVY), (0, -.052, .209), (90, 0, 0), bevel=.001)
    lathe(rounded([(0, 0), (.066, 0, .004), (.066, .03, .006), (.052, .034, .004), (.052, .062, .006), (.040, .064, .003), (.034, .040), (0, .036)]), br, (0, -.068, .092), (90, 0, 0), seg=36)
    ball(1, gloss("#2a3e63"), (0, -.106, .092), scale=(.034, .014, .034), sub=3)
    for x, r in ((.10, .020), (-.10, .024)):
        cyl(r, .02, br if x > 0 else st, (x, 0, .186), seg=20)
    for s in (-1, 1):
        hoop(.013, .0035, br, (s * .147, 0, .15), (90, 0, 0), n=16, seg=6)
    tube([(-.150, 0, .14), (-.19, -.03, .05), (-.15, -.12, .010), (0, -.165, .008), (.15, -.12, .010), (.19, -.03, .05), (.150, 0, .14)], .008, M.leather("#7c4526"), smooth=5, seg=8, flat=.45)


@prop(MAP, 3, "lemonade", "Glass of lemonade", 50,
      "Tall, cold and yellow, with a slice on the rim and a striped straw.",
      "Every table in the café has one. Choose a table.", "cylinder", "glass", yaw=28, pitch=14)
def lemonade():
    lathe(rounded([(0, 0), (.062, 0, .008), (.078, .235, .005), (.070, .238, .003), (.066, .20), (0, .20)]), M.smooth("#f6d65a", .10, coat=.6), seg=36, flute=(10, .012))
    lathe(rounded([(.071, .205), (.0775, .205, .002), (.080, .262, .004), (.073, .262, .003), (.071, .205)], 2), M.smooth("#d9ece4", .08, coat=.6), seg=36)
    for x, y, a in ((-.028, .01, 20), (.026, -.022, 50), (.012, .034, 5)):
        box(.042, .042, .042, M.smooth("#eaf6f0", .1, coat=.5), (x, y, .212), (a, a * .7, a), bevel=.008, seg=3)

    def slice_():
        cyl(.046, .012, M.smooth(LEMON, .4), seg=28, bevel=.004)
        for i in range(8):
            a = TAU * i / 8
            plate([(.007, 0), (.036, -.011), (.038, 0), (.036, .011)], .015, M.smooth("#fbe998", .25, sss=.1), (0, 0, .006), (0, 0, math.degrees(a)), bevel=.002)
    moved(group(slice_), (-.078, -.012, .285), (90, 0, 20))
    for i in range(7):
        k = .035 * i
        cyl(.008, .036, M.smooth((CORAL, CREAM)[i % 2], .4), (.024 + k * .22, .018, .19 + k), (0, 12, 0), seg=12, bevel=.001)


@prop(MAP, 3, "sun-cream", "Bottle of sun cream", 55,
      "A squat orange bottle with a sun on the label and a white cap.",
      "Somebody always forgets theirs on the edge of the pool.", "box", "rubber", yaw=26, pitch=14)
def sun_cream():
    m = M.smooth("#ef8b32", .38, coat=.2)
    box(.17, .09, .235, m, (0, 0, .122), bevel=.036, seg=5)
    lathe(rounded([(0, 0), (.036, 0, .004), (.034, .02, .004), (0, .02)]), m, (0, 0, .236), seg=26)
    cyl(.041, .062, M.smooth(CREAM, .4), (0, 0, .252), seg=30, bevel=.008, flute=(18, .02))
    plate(round_slab(.125, .150, .018), .006, M.smooth(CREAM, .5), (0, -.0445, .122), (90, 0, 0), bevel=.002)
    cyl(.026, .006, M.smooth(LEMON, .4), (0, -.0465, .135), (90, 0, 0), seg=24, bevel=.001)
    for i in range(10):
        a = TAU * i / 10
        beam((math.cos(a) * .031, -.049, .135 + math.sin(a) * .031), (math.cos(a) * .044, -.049, .135 + math.sin(a) * .044), .007, .004, M.smooth(CORAL, .4), bevel=.001)
    box(.09, .004, .012, M.smooth(SEA, .4), (0, -.0485, .070), bevel=.001)
