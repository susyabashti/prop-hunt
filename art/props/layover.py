"""Map 7: Frozen Layover, a crashed airliner in the snow. 19 props.

Halfway Airways flies in the 1940s, so luggage, tins and instruments are of that time. The airline is made up."""
import math

import bmesh

from kit import materials as M
from kit.bits import folded_cloth, handle_arc
from kit.catalog import prop
from kit.prints import around, flat
from kit.shapes import (TAU, V, ball, beam, bolt, box, carve, curve, cyl, group, hoop, lathe, moved, part, plate, ring, rng, rope,
                        rounded, sheet, smooth2d, tube)
from labels import path as label

MAP = "layover"
iron, brass, oak, timber, steel, leather = M.iron, M.brass, M.oak, M.timber, M.steel, M.leather
SNOW, RED, CREAM, TEAL, NAVY = "#eef4fa", "#c8402f", "#f0e3c4", "#1f8a90", "#25407a"
FRONT = (90, 0, 0)  # turns something that lies flat so that it faces the front


def snow(rough=.72):
    """Packed snow: white with blue hollows and a grain that sparkles a little."""
    def look(g, S):
        big, fine = g.noise(g.p, 9.0, 3.0, .6), g.noise(g.p, 120.0, 2.0, .6)
        col = g.mix("#d3e2f2", "#fbfdff", g.step(.30, .62, big))
        return dict(color=col, rough=rough, height=g.add(g.mul(big, .8), g.mul(fine, .35)), bump=1.6, edge="#ffffff", edge_amount=.4, crease="#8fb0d6", sss=.25)
    return M.custom(look)


def soft_box(x, y, z, r, mat, loc, puff=.0, cuts=(8, 6, 6), **kw):
    """A stuffed box: its sides bulge outwards."""
    def bulge(v):
        a, b, c = (1 - (v.x / (x / 2)) ** 2), (1 - (v.y / (y / 2)) ** 2), (1 - (v.z / (z / 2)) ** 2)
        a, b, c = max(a, 0), max(b, 0), max(c, 0)
        return V(v.x + math.copysign(puff * b * c, v.x) * abs(v.x) / (x / 2), v.y + math.copysign(puff * a * c, v.y) * abs(v.y) / (y / 2), v.z + math.copysign(puff * a * b, v.z) * abs(v.z) / (z / 2))
    return box(x, y, z, mat, loc, bevel=r, seg=3, cuts=cuts, bend=bulge, **kw)


def frame(a, b, r, n=3):
    """A rectangle with round corners, once round: half width, half height, corner radius."""
    out = []
    for k, (x, y) in enumerate(((a - r, b - r), (r - a, b - r), (r - a, r - b), (a - r, r - b))):
        out += [(x + r * math.cos(math.pi / 2 * (k + i / n)), y + r * math.sin(math.pi / 2 * (k + i / n))) for i in range(n + 1)]
    return out


def buckle(loc, mat, s=.05, rot=FRONT):
    def make():
        tube([(-s / 2, -s / 2, 0), (s / 2, -s / 2, 0), (s / 2, s / 2, 0), (-s / 2, s / 2, 0)], s * .10, mat, closed=True, smooth=0, seg=6)
        tube([(-s / 2, 0, s * .10), (s * .5, 0, s * .16)], s * .07, mat, seg=6)
    moved(group(make), loc, rot)


# ================================================================== large


@prop(MAP, 1, "cabin-trunk", "Cabin trunk", 170,
      "A tall teal wardrobe trunk with oak ribs, brass corners and stickers from places nobody can find.",
      "The hold is full of them. Stand on end, the way they were loaded.", "box", "wood", yaw=28, pitch=12)
def steamer_trunk():
    X, Y, H = 1.04, .60, 1.19
    shell = M.painted("#1f7f86", under="#a5794c", lines=0, chips=.38, rough=.55, pattern=flat(label("trunk_stickers"), .54, .54, (-.085, -.005), both=True))
    br, edge, rib = brass(tarnish=.55), leather("#7a3f20", rough=.5), oak("#b0733c", rough=.5)
    box(X, Y, H - .04, shell, (0, 0, H / 2 + .015), bevel=.02, raw=True, grain="z")
    z0, z1 = .035, H - .005
    for s in (-1, 1):  # leather bound edges
        for t in (-1, 1):
            box(.055, .055, H - .09, edge, (s * (X / 2 - .021), t * (Y / 2 - .021), H / 2 + .015), bevel=.010)
        for z in (z0, z1):
            box(X - .06, .055, .055, edge, (0, s * (Y / 2 - .021), z), bevel=.010)
            box(.055, Y - .06, .055, edge, (s * (X / 2 - .021), 0, z), bevel=.010)
    for z in (.30, .90):  # ribs that run all the way round
        for t in (-1, 1):
            box(X - .05, .026, .062, rib, (0, t * (Y / 2 + .008), z), bevel=.008)
            box(.026, Y - .05, .062, rib, (t * (X / 2 + .008), 0, z), bevel=.008)
            for x in (-.40, -.20, .20, .40):
                bolt((x, t * (Y / 2 + .021), z), br, .011, (90 * (1 if t < 0 else -1), 0, 0), seg=8)
    for a in (-1, 1):  # brass corners: a dome with three wings
        for b in (-1, 1):
            for z, k in ((z0, 1), (z1, -1)):
                x, y = a * (X / 2 - .010), b * (Y / 2 - .010)
                ball(.040, br, (x, y, z), sub=2, scale=(1, 1, 1))
                box(.115, .012, .085, br, (x - a * .045, b * (Y / 2 + .009), z + k * .030), bevel=.005)
                box(.012, .115, .085, br, (a * (X / 2 + .009), y - b * .045, z + k * .030), bevel=.005)
                box(.115, .115, .012, br, (x - a * .045, y - b * .045, z - k * .031), bevel=.005)
    # Lock in the middle and two draw bolts, where the two halves meet
    f = -Y / 2
    box(.030, .012, H - .10, br, (.36, f - .001, H / 2 + .015), bevel=.004)
    for z in (.18, 1.04):
        box(.13, .022, .060, br, (.36, f - .012, z), bevel=.008)
        tube([(.31, f - .030, z), (.35, f - .042, z), (.41, f - .030, z)], .010, br, smooth=2, seg=8)
    plate(smooth2d([(-.075, -.05), (.075, -.05), (.085, .02), (.05, .075), (-.05, .075), (-.085, .02)], 3), .020, br, (.36, f - .012, .60), FRONT, bevel=.005)
    cyl(.026, .020, br, (.36, f - .018, .60), FRONT, bevel=.004, seg=20)
    box(.008, .006, .024, M.smooth("#17130f", .8), (.36, f - .039, .60), bevel=.001)
    # Carrying handles on top and side
    for loc, rot in (((0, 0, H + .012), (0, 0, 0)), ((-X / 2 - .012, 0, .62), (0, -90, 0))):
        def grip():
            for s in (-1, 1):
                box(.07, .065, .014, br, (s * .15, 0, .004), bevel=.004)
                hoop(.022, .007, br, (s * .13, 0, .022), (90, 0, 0), n=16, seg=6)
            handle_arc((-.13, 0, .030), (.13, 0, .030), .050, .020, edge, flat=.6)
        moved(group(grip), loc, rot)


@prop(MAP, 1, "drinks-trolley", "Drinks trolley", 165,
      "A narrow cabin trolley in cream and red with bottles, a stack of glasses and the airline's half sun, half moon.",
      "It rolled down the aisle and stopped. Hunters will push past it.", "box", "metal", yaw=32, pitch=14)
def drinks_trolley():
    X, Y, H = .48, .92, .92  # the narrow side with the door is the front
    body = M.enamel(CREAM, rough=.30, chips=.18, under="steel", pattern=flat(label("halfway_emblem"), .27, .27, (0, .115), both=True))
    red, st, dark = M.enamel(RED, rough=.28, chips=.2, under="steel"), steel(rough=.30, tarnish=.3), M.smooth("#26282d", .75)
    z0 = .125
    box(X, Y, H - .06, body, (0, 0, z0 + H / 2 - .03), bevel=.025, seg=3, raw=True, grain="z")
    box(X + .03, Y + .03, .060, st, (0, 0, z0 + .010), bevel=.014)
    for s in (-1, 1):  # long sides: pressed panels and a red line
        for y in (-.215, .215):
            box(.012, .37, .52, body, (s * (X / 2 + .003), y, z0 + .34), bevel=.005)
        box(.014, Y - .08, .055, red, (s * (X / 2 + .003), 0, z0 + .69), bevel=.005)
        box(.022, .022, H - .12, st, (s * (X / 2 - .006), -Y / 2 - .004, z0 + H / 2 - .03), bevel=.007)
    # Door: two drawers above, a flap with a latch below
    f = -Y / 2
    box(X - .08, .016, .33, body, (0, f - .004, z0 + .21), bevel=.006)
    box(X - .08, .016, .040, red, (0, f - .005, z0 + .725), bevel=.006)
    box(X - .08, .016, .030, red, (0, f - .005, z0 + .345), bevel=.006)
    box(.13, .022, .050, st, (0, f - .016, z0 + .28), bevel=.010)
    box(.090, .020, .020, dark, (0, f - .026, z0 + .28), bevel=.006)
    for s in (-1, 1):
        for z in (.09, .27):
            cyl(.012, .07, st, (s * (X / 2 - .045), f - .012, z0 + z), bevel=.003, seg=12)
    for z in (.10, .13, .16):  # air slots
        box(.18, .006, .010, dark, (0, f - .012, z0 + z), bevel=.002)
    # Top: a red tray with a rail
    top = z0 + H - .06
    box(X + .05, Y + .05, .034, red, (0, 0, top + .012), bevel=.012)
    a, b = X / 2 + .005, Y / 2 + .005
    loop = frame(a, b, .05)
    tube([(x, y, top + .10) for x, y in loop], .009, st, closed=True, seg=8)
    for x, y in ((-a, 0), (a, 0), (-a, -b * .8), (a, -b * .8), (-a, b * .8), (a, b * .8)):
        cyl(.007, .080, st, (x, y, top + .022), bevel=.001, seg=8)
    tube([(-a * .9, f - .02, top - .06), (-a * .8, f - .085, top - .045), (a * .8, f - .085, top - .045), (a * .9, f - .02, top - .06)], .014, st, smooth=4, seg=10)
    # Bottles, shaker, glasses, a cloth
    for x, y, c, cap, h in ((-.12, .28, "#2f7a4a", "#d9a441", 1.0), (.02, .33, "#8f3b1c", "#f0e3c4", .92), (.14, .25, "#2a5fa8", "#c8402f", 1.06), (-.13, .12, "#d99a24", "#2b1d16", .86)):
        def bottle():
            lathe(rounded([(0, 0), (.040, 0, .008), (.040, .165, .03), (.015, .215, .02), (.014, .262), (0, .262)], 3), M.smooth(c, .10, coat=.9, mottle=.5), seg=20)
            cyl(.0175, .030, M.smooth(cap, .4), (0, 0, .252), bevel=.004, seg=14)
            ring(.0402, .0012, .080, M.paper("#f3e7cb"), (0, 0, .050), bevel=.0004, seg=20)
        moved(group(bottle), (x, y, top + .029), scale=h)
    lathe(rounded([(0, 0), (.040, 0, .006), (.050, .13, .006), (.050, .142, .004), (.040, .175, .02), (.022, .195, .005), (.022, .222, .008), (0, .224)], 3), steel(rough=.16, brush=.2, tarnish=.2), (.10, .06, top + .029), seg=28)
    for x, y, n in ((-.13, -.06, 3), (-.02, -.05, 2)):
        for i in range(n):
            lathe(rounded([(0, .004), (.030, .004, .004), (.038, .085), (.035, .085), (.028, .010), (0, .010)], 2), M.glass("#e8f5f6"), (x, y, top + .029 + i * .024), seg=18)
    folded_cloth(.17, .24, .040, M.canvas("#f7efdc", stripe=TEAL, stripe_width=.045), (.08, -.24, top + .029))
    for x in (-.17, .17):  # castors
        for y in (-.36, .36):
            box(.040, .055, .030, st, (x, y, z0 - .020), bevel=.006)
            for s in (-1, 1):
                box(.006, .045, .075, st, (x + s * .021, y + .012, .070), bevel=.002)
            cyl(.050, .032, dark, (x - .016, y + .012, .050), (0, 90, 0), bevel=.010, seg=20)


@prop(MAP, 1, "snowman", "Snowman", 160,
      "Three crooked balls of snow with coal buttons, a carrot, twig arms, a striped scarf and somebody's captain's hat.",
      "Survivors had time on their hands. Turn your face to the door.", "cylinder", "snow", yaw=18, pitch=8)
def snowman():
    w, coal, twig = snow(), M.stone("#2a2b30", rough=.7), timber("#5f452f", rough=.9)

    def lump(k):
        def f(v):
            n = .030 * math.sin(v.x * 6 + k) * math.cos(v.y * 5 - k * 2) + .022 * math.sin(v.z * 9 + v.x * 7 + k * 3) + .012 * math.sin(v.y * 19 + v.z * 13 + k)
            return v * (1 + n)
        return f
    ball(.43, w, (0, 0, .36), scale=(1, .98, .88), sub=3, shape=lump(1))
    ball(.315, w, (.012, .005, .86), scale=(1, .98, .92), sub=3, shape=lump(2.3))
    ball(.225, w, (-.006, -.010, 1.245), scale=(1, 1, .96), sub=3, shape=lump(4.1))
    lathe(rounded([(0, 0), (.47, 0, .01), (.44, .05, .02), (.36, .10, .03), (0, .12)], 3), w, seg=36, wobble=.06)
    q = rng()
    for i in range(7):
        a = q.uniform(0, TAU)
        ball(q.uniform(.03, .06), w, (.43 * math.cos(a), .43 * math.sin(a), .035), sub=2, shape=lump(i))
    for x, z, r in ((-.075, 1.305, .026), (.085, 1.300, .024)):  # eyes
        ball(r, coal, (x, -.222, z), sub=2, scale=(1, .7, 1.05), shape=lump(x * 40))
    for i in range(7):  # mouth
        a = math.radians(212 + i * 19)
        x, z = .115 * math.cos(a), 1.215 + .075 * math.sin(a)
        ball(.0135, coal, (x, -.010 - math.sqrt(max(0, .226 ** 2 - x * x - (z - 1.245) ** 2)), z), sub=1, scale=(1, .7, 1))
    for i in range(3):
        z = .74 + i * .12
        ball(.027, coal, (.012, .005 - math.sqrt(.318 ** 2 - ((z - .86) / .92) ** 2) + .004, z), sub=2, scale=(1, .6, 1), shape=lump(i * 7))
    carrot = [(0, .22)] + [(.004 + .030 * (1 - t) ** .8 + .0022 * (i % 2), .215 * t) for i, t in enumerate([k / 16 for k in range(16, -1, -1)])] + [(0, 0)]
    lathe(carrot[::-1], M.smooth("#e8752a", .55), (.004, -.205, 1.255), (98, 0, 6), seg=18)
    for s, el, turn in ((-1, .16, 0), (1, .34, 1)):  # arms
        a, m, e = V(s * .27, -.02, .93), V(s * .37, -.05, .93 + el * .55), V(s * .44, -.10, .95 + el)
        tube([a, m, e], .013, twig, smooth=4, radii=[1.2, 1, .75], seg=8)
        for dx, dy, dz in ((.075, -.02, .07), (.045, -.07, .10), (.005, .02, .12)):
            tube([e, e + V(s * dx, dy, dz)], .0075, twig, radii=[1, .5], seg=5)
        tube([m, m + V(s * .02, -.03, .09)], .007, twig, radii=[1, .5], seg=5)
    # Scarf
    wool = M.fibre("#c8402f", .95, scale=.7)
    pale = M.fibre("#f3e6c8", .95, scale=.7)
    n = 24
    for i in range(n):
        a0, a1 = TAU * i / n, TAU * (i + 1.06) / n
        z = lambda a: 1.075 + .018 * math.sin(a * 2 + 1)
        tube([(.215 * math.cos(a) - .002, .215 * math.sin(a), z(a)) for a in (a0, (a0 + a1) / 2, a1)], .052, wool if i % 4 < 2 else pale, flat=.62, seg=8)
    for k, (x, l) in enumerate(((.105, .40), (.165, .29))):
        for i in range(int(l / .055)):
            z = 1.055 - i * .055
            y = -.205 - .115 * min(1, i / 3.0) - .010 * k + (.035 * max(0, i - 4) / 3)
            box(.090, .026, .058, wool if i % 2 else pale, (x + .014 * i * (.6 if k else .2), y, z - .03), (-8, 0, -6 + 8 * k), bevel=.010, seg=2, grain="x")
        for j in range(5):
            tube([(x + .014 * 6 * (.6 if k else .2) - .036 + j * .018, y, z - .055), (x + .014 * 6 * (.6 if k else .2) - .038 + j * .019, y - .004, z - .105)], .006, wool, seg=5)
    ball(.055, wool, (.128, -.225, 1.065), sub=2, scale=(1, .75, .9))
    moved(group(captains_hat), (-.012, .004, 1.375), (-9, 7, -6), .92)


def captains_hat(crown=NAVY):
    """A peaked cap, its band's lower edge at zero."""
    cloth, dark = M.canvas(crown, rough=.8, weave=2.2, sheen=0), M.smooth("#15171c", .16, coat=.8)
    gold = brass(rough=.25, tarnish=.25)

    def lean(v):  # the crown stands up in front
        t = max(0, (v.z - .055) / .07)
        return V(v.x * 1.0, v.y * 1.07 - .010 * t, v.z + .030 * t * (-v.y / .2))
    lathe(rounded([(0, .050), (.150, .050), (.152, .060, .01), (.212, .098, .018), (.210, .116, .014), (.16, .126, .02), (0, .128)], 3), cloth, seg=44, bend=lean)
    tube([lean(V(.2125 * math.cos(a), .2125 * math.sin(a), .103)) for a in [TAU * i / 44 for i in range(44)]], .0055, cloth, closed=True, seg=6)
    lathe(rounded([(.150, 0, .004), (.156, .003, .003), (.157, .058, .003), (.150, .060)], 2), M.canvas("#141b2c", weave=2), seg=44, bend=lambda v: V(v.x, v.y * 1.07, v.z))
    for z in (.016, .044):
        tube([(.158 * math.cos(a), .158 * 1.07 * math.sin(a), z) for a in [TAU * i / 44 for i in range(44)]], .0042, gold, closed=True, seg=6)

    def peak(u, v):
        a = math.radians(-90 + (u - .5) * 128)
        r = .150 + .082 * v * math.cos((u - .5) * 2.5) ** .8
        return (r * math.cos(a) * 1.02, r * math.sin(a) * 1.07, .016 - .052 * v ** 1.3 * math.cos((u - .5) * 2.2))
    sheet(12, 3, peak, .006, dark, raw=True)
    tube([(.166 * math.cos(math.radians(a)), .166 * 1.07 * math.sin(math.radians(a)), .021 - .006 * math.cos(math.radians(a + 90))) for a in range(-162, -17, 8)], .0062, gold, flat=.6, seg=8)
    for s in (-1, 1):
        ball(.012, gold, (s * .160, -.052, .024), sub=2)

    def badge():  # the airline's half sun, half moon, with two wings
        lathe(rounded([(0, 0), (.022, 0), (.022, .006, .003), (0, .008)], 2), gold, seg=24)
        lathe(rounded([(0, .004), (.0165, .004), (.0165, .0095, .002), (0, .0105)], 2), M.enamel(RED, chips=0), seg=20)
        for s in (-1, 1):
            for k in range(3):
                box(.044 - k * .009, .008, .005, gold, (s * (.040 - k * .005), .008 - k * .009, .003), (0, 0, s * (10 - k * 7)), bevel=.002)
    moved(group(badge), (0, -.193, .088), (68, 0, 0))


@prop(MAP, 1, "rescue-sled", "Rescue sled", 165,
      "An ash sled on red runners, with a rolled orange blanket and a wooden box strapped on.",
      "Two of them wait outside the station. A third one looks quite normal.", "box", "wood", yaw=38, pitch=20)
def rescue_sled():
    ash, red, st = oak("#c98d4e", rough=.55), M.painted(RED, chips=.4, rough=.5), iron(tarnish=.4)
    L = 1.58  # along Y, the front end curls up
    for s in (-1, 1):
        x = s * .245
        pts = [V(x, .76, .035), V(x, .3, .022), V(x, -.45, .022), V(x, -.66, .055), V(x, -.76, .17), V(x, -.755, .30)]
        tube(pts, .026, red, smooth=6, flat=.75, seg=10)
        tube([p + V(0, 0, -.020 if i < 4 else 0) + V(0, -.016 if i >= 4 else 0, 0) for i, p in enumerate(pts)], .010, st, smooth=6, flat=.6, seg=6)
        for y in (-.42, .02, .50):
            box(.045, .062, .205, ash, (x, y, .135), bevel=.010)
            bolt((x + s * .024, y, .200), st, .012, (0, 90 * s, 0), seg=8)
        beam((x, -.755, .275), (x, .72, .262), .045, .048, ash, bevel=.010)
    for y in (-.42, .02, .50):
        box(.53, .058, .040, ash, (0, y, .232), bevel=.009)
    for i in range(5):  # slats
        box(.088, 1.38, .022, ash, ((i - 2) * .112, .045, .298), bevel=.006)
    tube([(-.27, -.755, .295), (0, -.785, .30), (.27, -.755, .295)], .021, ash, smooth=4, seg=10)
    # Push bar behind
    for s in (-1, 1):
        tube([(s * .245, .68, .27), (s * .245, .74, .52), (s * .235, .77, .74)], .019, ash, smooth=4, seg=10)
    tube([(-.29, .772, .742), (.29, .772, .742)], .021, leather("#6b3a20"), seg=10)
    tube([(-.24, .748, .52), (.24, .748, .52)], .015, ash, seg=8)
    # Load
    crate = timber("#c49a63", rough=.7)
    box(.40, .44, .27, crate, (0, .40, .447), bevel=.008)
    for z in (.36, .447, .534):
        for t in (-1, 1):
            box(.416, .012, .080, crate, (0, .40 + t * .222, z), bevel=.005)
            box(.012, .44, .080, crate, (t * .203, .40, z), bevel=.005)
    for y in (.27, .40, .53):
        box(.42, .122, .016, crate, (0, y, .590), bevel=.005)
    cross = M.painted(RED, chips=.3, lines=.3)
    plate([(-.02, -.06), (.02, -.06), (.02, -.02), (.06, -.02), (.06, .02), (.02, .02), (.02, .06), (-.02, .06), (-.02, .02), (-.06, .02), (-.06, -.02), (-.02, -.02)], .006, cross, (0, .40, .600), bevel=.001)
    wool = M.canvas("#e57a2c", stripe="#f3e6c8", stripe_width=.13, weave=.7, rough=.95)

    def roll():
        r = .118
        lathe(rounded([(0, -.225), (r * .7, -.232, .02), (r, -.215, .02), (r, .215, .02), (r * .7, .232, .02), (0, .225)], 3), wool, seg=30, wobble=.03)
        for s in (-1, 1):
            tube([(math.cos(i * .55) * (.020 + .0033 * i), math.sin(i * .55) * (.020 + .0033 * i), s * .230) for i in range(26)], .006, M.fibre("#b9581c", .95), seg=5)
    for y, z in ((-.05, .425), (-.285, .420)):
        moved(group(roll), (0, y, z), (0, 90, 0))
        for x in (-.12, .12):
            hoop(.121, .010, leather("#6b3a20"), (x, y, z), (0, 90, 0), n=30, seg=6, flat=.45)
    for y in (.29, .51):
        tube([(-.29, y, .29), (-.222, y, .56), (-.205, y, .604), (.205, y, .604), (.222, y, .56), (.29, y, .29)], .014, leather("#6b3a20"), flat=.3, smooth=2, seg=6)
    # Tow rope, coiled over the front
    hemp = M.fibre("#d8b377", .9)
    rope([(-.245, -.73, .315), (-.20, -.60, .335), (0, -.53, .330), (.20, -.60, .335), (.245, -.73, .315)], .013, hemp, strands=3, pitch=.06, seg=5)
    for i in range(3):
        rope([(math.cos(a) * (.115 + i * .012), -.56 + math.sin(a) * (.075 + i * .008), .332 + i * .017) for a in [TAU * k / 20 for k in range(20)]], .012, hemp, closed=True, strands=3, pitch=.07, seg=5)


@prop(MAP, 1, "fuel-drum", "Fuel drum", 180,
      "A yellow steel drum with two rolling rings, a dented side and the airfield's black print.",
      "Fuel stands in groups. A single drum by a wall is a bold choice.", "cylinder", "metal", yaw=22, pitch=20)
def fuel_drum():
    R, H = .405, 1.14
    paint = M.enamel("#e2a92c", rough=.42, chips=.42, under="iron", pattern=flat(label("fuel_marks"), .44, .31, (0, .575), both=True))
    cap = steel("#c5c2b8", rough=.36, tarnish=.6)

    def dent(v):
        a, r = math.atan2(v.y, v.x), math.hypot(v.x, v.y)
        k = 1 - .075 * math.exp(-((a + .55) / .26) ** 2 - ((v.z - .92) / .10) ** 2) - .05 * math.exp(-((a - 1.9) / .3) ** 2 - ((v.z - .22) / .12) ** 2)
        return V(v.x * k, v.y * k, v.z)

    def ridge(z):
        return [(R, z - .040), (R + .008, z - .022, .008), (R + .026, z, .012), (R + .008, z + .022, .008), (R, z + .040)]
    lathe(rounded([(0, .030), (R - .012, .030), (R - .012, .004), (R + .008, .001, .006), (R + .010, .024, .006), (R, .036)] + ridge(.385) + ridge(.765) +
                  [(R, H - .036), (R + .010, H - .024, .006), (R + .008, H - .001, .006), (R - .012, H - .004), (R - .012, H - .028), (0, H - .028)], 3), paint, seg=64, bend=dent, raw=True)
    lathe(rounded([(R - .10, H - .028), (R - .09, H - .020, .004), (R - .07, H - .020, .004), (R - .06, H - .028)], 2), paint, seg=48)
    for x, y, r in ((.10, -.22, .052), (-.13, .22, .030)):  # bungs
        lathe(rounded([(0, 0), (r * 1.35, 0), (r * 1.35, .010, .003), (r, .012), (r, .024, .004), (r * .72, .024, .003), (r * .72, .014), (0, .014)], 2), cap, (x, y, H - .030), seg=28)
        box(r * 1.35, r * .24, .012, cap, (x, y, H - .010), (0, 0, 35), bevel=.003)
    w = snow()  # last night's snow on the lid
    lathe(rounded([(0, 0), (.22, 0, .004), (.20, .026, .02), (.10, .040, .02), (0, .044)], 4), w, (-.10, .13, H - .030), seg=36, wobble=.16, bend=lambda v: V(v.x * 1.05, v.y * .72, v.z))


@prop(MAP, 1, "landing-wheel", "Landing wheel", 175,
      "The airliner's own wheel lying on its side: a thick black tyre, a silver hub and a stub of the axle.",
      "One came off in the crash. Count how many the plane should have.", "cylinder", "rubber", yaw=20, pitch=30)
def landing_wheel():
    R, W = .62, .38
    rub = M.smooth("#26272b", .78, mottle=.7, bump=.8, wear=.4)
    hub, st, red = steel("#c9ccd0", rough=.36, tarnish=.55), iron("#6a6d73", tarnish=.3), M.enamel(RED, chips=.3, under="steel")
    z = W / 2
    side = [(.325, .055), (.345, .030, .01), (.42, .008, .03), (.53, .020, .04), (.590, .065, .03)]
    tread = [(.612, .090, .012)]
    for k in range(4):  # the grooves round the tread
        c = .130 + k * .040
        tread += [(.619, c - .009, .002), (.605, c - .006, .002), (.605, c + .006, .002), (.619, c + .009, .002)]
    pr = side + tread + [(.612, W - .090, .012)] + [(p[0], W - p[1]) + tuple(p[2:]) for p in side[::-1]] + [(.325, .055)]
    lathe(rounded(pr, 3), rub, seg=56)
    for t in (0, 1):  # raised ring and lettering bars on the walls
        zz = .013 if t == 0 else W - .013
        hoop(.50, .006, rub, (0, 0, zz + (.002 if t else -.002)), n=56, seg=4)
        for i in range(3):
            for j in range(9):
                a = TAU * i / 3 + j * .065
                box(.030, .012 + .008 * ((j * 7 + i) % 3), .008, rub, (.455 * math.cos(a), .455 * math.sin(a), zz - .001 + (.003 if t else -.003)), (0, 0, math.degrees(a)), bevel=.002, seg=1)
    # Hub: rim, dish with round holes, bolts
    lathe(rounded([(.300, .050), (.345, .045, .008), (.350, .062, .006), (.325, .085), (.325, W - .085), (.350, W - .062, .006), (.345, W - .045, .008), (.300, W - .050), (.290, W - .10, .02), (.290, .10, .02), (.300, .050)], 2), hub, seg=56)
    dish = lathe(rounded([(0, z - .05), (.292, z - .05), (.292, z + .035, .006), (.24, z + .055, .02), (.14, z + .100, .02), (.105, z + .105), (0, z + .105)], 3), hub, seg=48)
    holes = [cyl(.040, .30, hub, (.205 * math.cos(a), .205 * math.sin(a), z - .10), bevel=.001, seg=22) for a in [TAU * (i + .5) / 8 for i in range(8)]]
    carve(dish, holes)
    for i in range(16):
        a = TAU * i / 16
        cyl(.010, .012, st, (.270 * math.cos(a), .270 * math.sin(a), z + .040), bevel=.002, seg=6)
    for t in (-1, 1):
        lathe(rounded([(0, 0), (.110, 0), (.110, .030, .008), (.086, .040, .006), (.080, .085, .010), (0, .090)], 3), red if t > 0 else hub, (0, 0, z + t * .10), (0 if t > 0 else 180, 0, 0), seg=36)
    for i in range(6):
        a = TAU * i / 6
        cyl(.011, .012, st, (.096 * math.cos(a), .096 * math.sin(a), z + .134), bevel=.002, seg=6)
    lathe(rounded([(0, 0), (.046, 0), (.046, .105, .006), (.040, .112, .004), (.030, .112, .003), (.030, .080), (0, .080)], 2), st, (0, 0, z + .17), seg=26)  # axle, sheared off
    tube([(.045, .02, z + .205), (.13, .05, z + .20), (.24, .02, z + .13), (.30, -.04, z + .15), (.36, -.03, z + .185)], .012, M.smooth("#1c1d20", .6), smooth=4, seg=8)  # brake hose
    cyl(.016, .035, brass(), (.350, -.032, z + .178), (0, 64, 14), bevel=.003, seg=10)


# ================================================================== medium


@prop(MAP, 2, "suitcase", "Suitcase", 105,
      "Tan leather with straps, brass locks and a paper label. A sleeve still hangs out at the side.",
      "Luggage lies everywhere around the wreck. Nobody will claim you.", "box", "fabric", yaw=30, pitch=14)
def suitcase():
    X, Y, H = .76, .24, .52
    hide, dark, br = leather("#b5652f", rough=.5), leather("#5a2f1a", rough=.5), brass(tarnish=.4)
    z = H / 2 + .012
    soft_box(X, Y, H, .035, hide, (0, 0, z), puff=.014, cuts=(10, 4, 8))
    loop = frame(X / 2 - .002, H / 2 - .002, .040)
    for y, r in ((-Y / 2 + .012, .0105), (Y / 2 - .012, .0105), (-.012, .007)):
        tube([(x, y, z + q) for x, q in loop], r, dark, closed=True, seg=8)
    for sx in (-1, 1):
        for sz in (-1, 1):
            for t in (-1, 1):  # corner patches
                o = [(0, 0), (.095, 0), (.080, .045), (.045, .080), (0, .095)]
                pts = [(sx * (X / 2 - .004 - u), sz * (H / 2 - .004 - v)) for u, v in o]
                if sx * sz * -1 < 0:
                    pts = pts[::-1]
                plate(pts, .010, dark, (0, t * (Y / 2 + .002), z), FRONT, bevel=.003)
                for u, v in ((.066, .018), (.018, .066)):
                    bolt((sx * (X / 2 - .004 - u), t * (Y / 2 + .007), z + sz * (H / 2 - .004 - v)), br, .0055, (90 if t < 0 else -90, 0, 0), seg=8)
    for x in (-.235, .235):  # straps
        tube([(x, y, z + q) for y, q in frame(Y / 2 + .021, H / 2 + .012, .045)], .020, dark, closed=True, flat=.22, seg=8)
        buckle((x, -Y / 2 - .029, z + .10), br, .056)
        box(.030, .008, .012, dark, (x, -Y / 2 - .031, z + .035), bevel=.003)
    for x in (-.115, .115):  # locks
        box(.062, .010, .042, br, (x, -Y / 2 - .006, z + H / 2 - .060), bevel=.004)
        cyl(.012, .010, br, (x, -Y / 2 - .010, z + H / 2 - .060), FRONT, bevel=.003, seg=16)
        box(.030, .012, .030, br, (x, -Y / 2 + .000, z + H / 2 - .020), bevel=.004)
    for x in (-.085, .085):
        box(.045, .040, .010, br, (x, 0, z + H / 2 + .006), bevel=.003)
        hoop(.013, .0045, br, (x, 0, z + H / 2 + .018), (90, 0, 0), n=16, seg=6)
    handle_arc((-.085, 0, z + H / 2 + .024), (.085, 0, z + H / 2 + .024), .035, .015, dark, flat=.7)
    plate(frame(.055, .035, .010), .006, M.paper("#f3e7cb", lines=3), (.02, -Y / 2 - .017, z - .055), (90, 0, 5), bevel=.001)

    def sleeve(u, v):  # a shirt sleeve caught in the lid
        x = X / 2 + .004 + .030 * math.sin(min(1, v * 2.2) * math.pi / 2)
        return (x + .010 * math.sin(u * 9 + v * 4), .050 + (u - .5) * .085 * (1 + .35 * v), z + .115 - v * .235 + .004 * math.sin(u * 12))
    sheet(8, 10, sleeve, .010, M.canvas("#5f97c9", stripe="#f3f1e8", stripe_width=.012))


@prop(MAP, 2, "hat-box", "Hat box", 100,
      "Pink and cream stripes, a big navy bow and a lid that never quite closes.",
      "It belongs among the luggage. Out in the snow it glows.", "cylinder", "fabric", yaw=14, pitch=20)
def hat_box():
    R, H = .292, .335
    side = M.paper("#d7788c", rough=.6, pattern=around(label("hat_side"), .004, H - .02, turn=90))
    rose, rib = M.paper("#a9324c", rough=.55), M.velvet("#25407a", rough=.6)
    lathe(rounded([(0, .004), (R, .004, .006), (R, H), (0, H)], 2), side, seg=72, raw=True)
    lathe(rounded([(R - .004, 0), (R + .006, .001, .003), (R + .006, .018, .003), (R - .004, .019)], 2), rose, seg=72)

    def lid():
        top = M.paper("#f6e6d2", rough=.6, pattern=flat(label("halfway_emblem"), .19, .19, (.02, -.155), axes="xy"))
        lathe(rounded([(0, .070), (R + .012, .070), (R + .014, 0, .002), (R + .020, 0, .002), (R + .022, .092, .008), (0, .094)], 3), top, seg=72, raw=True)
        lathe(rounded([(R + .019, .074), (R + .027, .076, .003), (R + .026, .097, .004), (R + .004, .099, .003), (R + .004, .092)], 2), rose, seg=72)
        tube([(r, 0, z) for r, z in ((-R - .029, .0), (-R - .030, .085), (-R + .005, .101), (-.17, .0985), (.17, .0985), (R - .005, .101), (R + .030, .085), (R + .029, .0))], .026, rib, flat=.12, smooth=2, seg=8)  # ribbon over the lid
    moved(group(lid), (0, 0, H - .062), (2.2, -1.2, 0))
    for x in (-1, 1):
        box(.005, .050, H - .05, rib, (x * (R + .004), 0, (H - .05) / 2 + .004), bevel=.002)

    def bow():
        for s in (-1, 1):
            tube([(s * .008, 0, .012), (s * .070, -.018, .060), (s * .125, -.010, .050), (s * .115, .014, .012), (s * .008, 0, .006)], .030, rib, flat=.16, smooth=5, seg=8)
            tube([(s * .006, 0, .010), (s * .050, -.050, .012), (s * .085, -.125, .004)], .027, rib, flat=.14, smooth=4, seg=8)
        ball(.022, rib, (0, 0, .018), sub=2, scale=(1, .9, .8))
    moved(group(bow), (0, .02, H + .040), (2, 0, 10))


@prop(MAP, 2, "jerrycan", "Jerrycan", 115,
      "A flat red can with three handles, a pressed cross on its sides and a clamp on the spout.",
      "They stand beside the generator and the tractor shed. One more is no surprise.", "box", "metal", yaw=30, pitch=14)
def jerrycan():
    X, Y, H = .44, .215, .60
    red, st = M.enamel(RED, rough=.38, chips=.34, under="steel"), steel(rough=.35, tarnish=.6)
    a, k = X / 2, .055
    ring_ = rounded([(0, 0), (a, 0, k), (a, .470, .03), (.105, .560, .03), (-a, .560, k), (-a, 0, k), (0, 0)], 4)
    out = [(q[0], q[1]) for q in ring_[:-1]]
    plate(out, Y, red, (0, 0, .004), FRONT, bevel=.030, seg=3)
    tube([(x, 0, z + .004) for x, z in out], .0085, red, closed=True, seg=8, flat=.8)  # the seam where the two halves are welded
    for t in (-1, 1):  # pressed panel: a frame with a big X
        y = t * (Y / 2 + .0005)
        x0, x1, z0, z1 = -.155, .155, .075, .415
        fr = [(u, v + (z0 + z1) / 2) for u, v in frame((x1 - x0) / 2, (z1 - z0) / 2, .035)]
        tube([(x, y, z) for x, z in fr], .012, red, closed=True, flat=.75, seg=8)
        for a, b in (((x0 + .012, z0 + .012), (x1 - .012, z1 - .012)), ((x0 + .012, z1 - .012), (x1 - .012, z0 + .012))):
            tube([(a[0], y, a[1]), (b[0], y, b[1])], .014, red, flat=.62, seg=8)
    for y in (-.062, 0, .062):  # three handles
        tube([(-.165, y, .555), (-.163, y, .610), (-.140, y, .632), (.020, y, .632), (.045, y, .610), (.052, y, .562)], .0125, red, smooth=3, seg=10)
    for x in (-.163, .047):
        tube([(x, -.064, .590), (x, .064, .590)], .010, red, seg=8)

    def spout():
        cyl(.040, .055, red, (0, 0, -.018), bevel=.006, seg=24)
        ring(.036, .010, .014, st, (0, 0, .030), bevel=.004, seg=24)
        lathe(rounded([(0, .040), (.047, .040, .003), (.047, .060, .006), (.036, .068, .005), (0, .070)], 2), st, seg=26)
        for s in (-1, 1):
            box(.080, .007, .015, st, (-.008, s * .044, .052), (0, 6, 0), bevel=.002)
            cyl(.007, .012, st, (.034, s * .043 - .006, .046), (-90, 0, 0), bevel=.001, seg=10)
        tube([(-.046, -.044, .056), (-.066, -.030, .062), (-.066, .030, .062), (-.046, .044, .056)], .0065, st, smooth=2, seg=8)
        tube([(.030, 0, .064), (.052, 0, .055), (.056, 0, .015)], .006, st, smooth=2, seg=8)
    moved(group(spout), (.158, 0, .528), (0, 30, 0))
    w = snow()
    lathe(rounded([(0, 0), (.05, 0, .003), (.042, .016, .01), (0, .022)], 3), w, (-.125, .002, .570), seg=20, wobble=.15, bend=lambda v: V(v.x * 1.1, v.y * .9, v.z))


@prop(MAP, 2, "field-radio", "Field radio", 115,
      "An olive set with a lit dial, a row of knobs, a wire aerial and a handset on its hook.",
      "It crackles on tables and in tents. You just have to keep quiet.", "box", "metal", yaw=26, pitch=16)
def field_radio():
    X, Y, H = .54, .30, .40
    ol, pan, blk, st = M.enamel("#66774a", rough=.5, chips=.34, under="steel"), M.enamel("#2c312b", rough=.5, chips=.2, under="steel"), M.smooth("#1b1c1f", .35), steel(tarnish=.4)
    z, f = H / 2 + .018, -Y / 2
    box(X, Y, H, ol, (0, 0, z), bevel=.022, seg=3)
    for s in (-1, 1):  # pressed ribs on the sides, feet
        for y in (-.08, 0, .08):
            box(.014, .028, H - .10, ol, (s * (X / 2 + .002), y, z), bevel=.006)
        for t in (-1, 1):
            cyl(.024, .022, blk, (s * .21, t * .10, 0), bevel=.005, seg=16)
    box(X - .05, .016, H - .05, pan, (0, f - .003, z), bevel=.007)
    dial = M.paper("#17201c", rough=.35, pattern=flat(label("radio_dial"), .29, .145))
    box(.290, .010, .145, dial, (-.075, f - .012, z + .085), bevel=.002, raw=True, grain="z")
    for a in ((.305, .014, .012, 0, .078), (.305, .014, .012, 0, -.078), (.012, .014, .165, .152, 0), (.012, .014, .165, -.152, 0)):
        box(a[0], a[1], a[2], st, (-.075 + a[3], f - .016, z + .085 + a[4]), bevel=.004)

    def knob(r, h=.028):
        lathe(rounded([(0, 0), (r * 1.18, 0), (r * 1.15, .006, .002), (r, .008), (r * .94, h, .004), (0, h)], 2), blk, seg=30, flute=(15, .03))
        box(r * .14, r * .9, .003, M.smooth("#f3e7cb", .5), (0, r * .42, h), bevel=.0006, seg=1)
    for x, zz, r, turn in ((.165, .105, .040, 30), (-.175, -.095, .026, 80), (-.095, -.095, .026, -40), (-.015, -.095, .026, 15)):
        moved(moved(group(lambda: knob(r)), rot=(0, 0, turn)), (x, f - .010, z + zz), FRONT)
    for i in range(3):  # switches and a red lamp
        cyl(.009, .010, st, (.135 + i * .032, f - .010, z + .020), FRONT, bevel=.002, seg=12)
        tube([(.135 + i * .032, f - .018, z + .020), (.135 + i * .032, f - .036, z + .020 + (.012 if i % 2 else -.012))], .0045, st, seg=8)
    cyl(.015, .010, st, (.050, f - .010, z - .095), FRONT, bevel=.003, seg=16)
    ball(.012, M.glow("#ff5a2e", 5.0), (.050, f - .020, z - .095), sub=2)
    ring(.062, .010, .012, st, (.155, f - .010, z - .085), FRONT, bevel=.003, seg=30)  # loudspeaker
    for i in range(-3, 4):
        w = math.sqrt(max(0, .062 ** 2 - (i * .017) ** 2)) * 2
        box(w, .006, .007, blk, (.155, f - .014, z - .085 + i * .017), bevel=.002, seg=1)
    # Top: handle, aerial, handset with its curly cord
    top = z + H / 2
    for x in (-.17, .17):
        box(.030, .040, .016, st, (x, .07, top + .004), bevel=.004)
    handle_arc((-.17, .07, top + .010), (.17, .07, top + .010), .050, .012, leather("#5a3a22"), flat=.6)
    cyl(.020, .030, blk, (.215, .095, top - .004), bevel=.006, seg=18)
    tube([(.215, .095, top + .02), (.222, .097, top + .22), (.245, .10, top + .43)], .0048, st, smooth=4, radii=[1.2, .9, .6], seg=8)
    ball(.010, M.smooth(RED, .35), (.245, .10, top + .433), sub=2)

    def handset():
        tube([(-.085, 0, .018), (-.05, 0, .042), (.05, 0, .042), (.085, 0, .018)], .0165, blk, smooth=4, seg=12)
        for s in (-1, 1):
            lathe(rounded([(0, 0), (.034, 0, .005), (.036, .012, .004), (.022, .030, .01), (0, .032)], 3), blk, (s * .092, 0, -.004), (0, s * 14, 0), seg=26)
    moved(group(handset), (-.055, -.055, top + .008), (0, 0, 6))
    n = 90
    tube([(-.150 - .115 * (i / n) + .010 * math.cos(i * .95), -.050 + .015 * math.sin(i * .95) + .02 * math.sin(i / n * 3), top + .016 - (.21 * max(0, i / n - .62) / .38) + .010 * math.sin(i * .95 + 1.5)) if i / n < .8 else (-.150 - .115 * (i / n) - .018 + .009 * math.cos(i * .95), -.050 + .013 * math.sin(i * .95), top + .016 - (.21 * (i / n - .62) / .38)) for i in range(n)], .0036, blk, seg=5)
    cyl(.012, .030, st, (-X / 2 - .022, -.05, top - .205), (0, 90, 0), bevel=.003, seg=12)


@prop(MAP, 2, "parachute-pack", "Parachute pack", 100,
      "An orange canvas pack with cream webbing, a red ring and a ribbon of silk peeping out.",
      "Hang about by the cargo door, where the crew kept theirs.", "box", "fabric", yaw=26, pitch=14)
def parachute_pack():
    X, Y, H = .47, .30, .63
    cv, web, st = M.canvas("#e57a2c", weave=.9), M.canvas("#f0e3c4", weave=1.3), steel(rough=.3, tarnish=.4)
    z = H / 2 + .012
    soft_box(X, Y - .05, H, .06, cv, (0, .015, z), puff=.035, cuts=(10, 6, 12))
    # Four flaps closed over the front, like an envelope
    y = -Y / 2 + .010
    soft_box(X * .80, .05, H * .72, .022, cv, (0, y + .012, z - .01), puff=.014, cuts=(8, 0, 8))
    fx, fz = .172, .215
    for o, d in (([(-fx, fz), (fx, fz), (0, .004)], 0), ([(-fx, -fz), (0, -.004), (fx, -fz)], 0), ([(-fx, fz - .01), (-.004, 0), (-fx, -fz + .01)], .005), ([(fx, fz - .01), (fx, -fz + .01), (.004, 0)], .005)):
        plate(o, .013, cv, (0, y - .038 - d, z - .01), FRONT, bevel=.004)
        n = len(o)
        tube([(q[0], y - .046 - d, z - .01 + q[1]) for q in o], .0042, web, closed=True, smooth=0, seg=6)
    lathe(rounded([(0, 0), (.040, 0), (.040, .010, .004), (.018, .014, .004), (0, .014)], 2), st, (0, y - .048, z - .01), FRONT, seg=26)
    # Ripcord: ring in a pocket, cable to the middle
    red = M.enamel(RED, chips=.15, under="steel")
    tube([(.100 + px, y - .066, z + .120 + pz) for px, pz in frame(.048, .038, .018)], .0085, red, closed=True, seg=8)
    tube([(.100, y - .064, z + .082), (.085, y - .064, z + .05), (.03, y - .066, z + .02), (0, y - .062, z - .01)], .0045, st, smooth=4, seg=6)
    tag = M.paper("#f1e3bd", pattern=flat(label("rip_tag"), .150, .075, both=True))
    box(.150, .005, .075, tag, (-.045, y - .056, z - .140), bevel=.0008, raw=True, grain="z")
    # Harness: straps round the pack, shoulder straps, chest buckle
    for q in (.115, H - .095):
        tube([(px, py + .002, q) for px, py in frame(X / 2 + .012, .186, .085)], .021, web, closed=True, flat=.20, seg=8)
        buckle((-.125, y - .056, q), st, .050)
    for s in (-1, 1):
        tube([(s * .13, .13, .10), (s * .16, .19, .22), (s * .15, .215, .42), (s * .12, .15, H - .01), (s * .11, .06, H + .022), (s * .10, -.04, H + .010)], .022, web, flat=.22, smooth=5, seg=8)
        hoop(.026, .0055, st, (s * .155, .212, .30), (90, 0, 0), n=20, seg=6)
    handle_arc((-.07, .02, H + .010), (.07, .02, H + .010), .055, .013, web, flat=.45)

    def silk(u, v):  # silk that has crept out between two flaps
        t = u - .5
        return (.105 + .055 * v + t * .13 * (.35 + v), y - .040 - .034 * math.sin(v * 2.6) - .011 * math.cos(u * 21) * v, z - .155 - .115 * v + .012 * math.sin(u * 14) * v)
    sheet(12, 5, silk, .005, M.velvet("#f7f3e8", rough=.45))


@prop(MAP, 2, "tea-urn", "Tea urn", 110,
      "A polished copper urn with a brass tap, two handles, a glass gauge and a pot-bellied lid.",
      "The galley and the station both have one. Steam is optional.", "cylinder", "metal", yaw=26, pitch=14)
def tea_urn():
    cu, br, blk = M.copper("#e2844c", rough=.24, hammer=.7, tarnish=.18), brass(rough=.22, tarnish=.35), M.smooth("#1f1c1c", .3, coat=.5)
    lathe(rounded([(0, .035), (.150, .035), (.205, .035, .006), (.215, .050, .008), (.200, .075, .01), (.150, .090, .02), (.140, .110, .01), (0, .110)], 2), br, seg=40)
    for i in range(3):
        a = math.radians(-90 + 60 + 120 * i)
        ball(.028, br, (.180 * math.cos(a), .180 * math.sin(a), .026), sub=2, scale=(1, 1, .92))
    body = [(0, .105), (.140, .105), (.200, .150, .05), (.222, .24, .06), (.222, .42, .06), (.205, .52, .03), (.190, .555, .01), (0, .555)]
    lathe(rounded(body, 3), cu, seg=44)
    for z, r in ((.185, .2115), (.500, .2095)):
        hoop(r, .0085, br, (0, 0, z), n=44, seg=6)
    ring(.186, .016, .018, br, (0, 0, .548), bevel=.006, seg=44)
    lathe(rounded([(0, .560), (.196, .560, .004), (.198, .572, .005), (.165, .598, .03), (.105, .640, .03), (.050, .656, .01), (.045, .668, .008), (0, .670)], 2), cu, seg=44)
    lathe(curve([(0, .664), (.020, .668), (.014, .684), (.026, .700), (.026, .716), (.012, .728), (0, .730)], 2), blk, seg=20)
    for i in range(3):  # vents in the lid
        a = math.radians(-60 + i * 14)
        cyl(.006, .006, blk, (.125 * math.cos(a), .125 * math.sin(a), .620), (0, 30, math.degrees(a)), bevel=.001, seg=10)
    for s in (-1, 1):
        for z in (.33, .43):
            lathe(rounded([(0, 0), (.022, 0), (.020, .008, .003), (.010, .012), (.009, .050), (0, .050)], 2), br, (s * .216, 0, z), (0, 90 * s, 0), seg=16)
        lathe(rounded([(0, -.068), (.012, -.066, .004), (.018, 0, .03), (.012, .066, .004), (0, .068)], 3), blk, (s * .262, 0, .38), seg=20)

    def tap():
        lathe(rounded([(0, 0), (.036, 0), (.034, .010, .003), (.016, .016, .005), (.015, .075), (0, .075)], 2), br, rot=FRONT, seg=20)
        cyl(.021, .055, br, (0, -.078, -.028), bevel=.006, seg=20)
        tube([(0, -.085, -.004), (0, -.115, -.010), (0, -.124, -.048)], .0135, br, smooth=4, seg=12)
        cyl(.008, .030, br, (0, -.078, .022), bevel=.002, seg=12)
        tube([(-.045, -.078, .054), (.045, -.078, .054)], .0095, blk, seg=12)
        ball(.012, blk, (-.047, -.078, .054), sub=2), ball(.012, blk, (.047, -.078, .054), sub=2)
    moved(group(tap), (0, -.196, .165))
    # Water gauge and the airline's plate
    for z in (.265, .465):
        lathe(rounded([(0, 0), (.015, 0), (.013, .022, .003), (0, .024)], 2), br, (0, -.214, z), FRONT, seg=16)
        cyl(.012, .022, br, (0, -.236, z - .011), bevel=.003, seg=14)
    cyl(.0075, .180, M.smooth("#c9772c", .1, coat=1), (0, -.236, .275), bevel=.001, seg=12)
    enamel = M.enamel(CREAM, chips=.1, rough=.25, pattern=flat(label("halfway_emblem"), .098, .098, (0, 0), axes="xy"))
    a = math.radians(-42)
    moved(moved(group(lambda: lathe(rounded([(0, 0), (.050, 0), (.050, .006, .003), (0, .007)], 2), enamel, seg=36, raw=True)), rot=FRONT), (.2255 * math.sin(a), -.2255 * math.cos(a), .355), (0, 0, -42))


# ================================================================== tiny


@prop(MAP, 3, "pilots-cap", "Pilot's cap", 55,
      "Navy cloth, a shiny peak, gold cord and a little winged badge.",
      "On a seat, on a hook, on a snowman. Anywhere but on a pilot.", "cylinder", "fabric", yaw=28, pitch=20)
def pilots_cap():
    moved(group(captains_hat), (0, 0, .040))
    lathe(rounded([(0, .040), (.150, .040), (.150, .046), (0, .046)]), M.canvas("#7a2a2a", weave=2), seg=40, bend=lambda v: V(v.x, v.y * 1.05, v.z))


@prop(MAP, 3, "thermos-flask", "Thermos flask", 60,
      "Teal steel with a cream cup for a lid and a leather strap. Still warm, says the label.",
      "Fits every table, pocket and wing.", "cylinder", "metal", yaw=24, pitch=14)
def thermos_flask():
    teal, cup, st = M.enamel(TEAL, rough=.35, chips=.32, under="steel"), M.enamel(CREAM, rough=.28, chips=.2, under="steel"), steel(rough=.25, tarnish=.3)
    lathe(rounded([(0, 0), (.086, 0, .006), (.092, .010, .004), (.092, .026, .004), (.088, .030)], 1), st, seg=36)
    ridges = []
    for k in range(4):
        z = .235 + k * .014
        ridges += [(.088, z - .005), (.0905, z, .002), (.088, z + .005)]
    lathe(rounded([(.086, .026), (.088, .028)] + ridges + [(.088, .315, .012), (.066, .350, .012), (.063, .362), (0, .362)], 1), teal, seg=36)
    ring(.062, .008, .016, st, (0, 0, .350), bevel=.003, seg=40)
    lathe(rounded([(0, .364), (.072, .364, .003), (.076, .368, .002), (.074, .380), (.066, .468, .012), (.058, .478, .006), (0, .479)], 2), cup, seg=36)
    hoop(.0745, .003, st, (0, 0, .368), n=40, seg=6)
    tube([(.068, 0, .452), (.108, 0, .455), (.116, 0, .425), (.106, 0, .395), (.071, 0, .392)], .0075, cup, smooth=5, flat=.7, seg=8)
    dk = leather("#6b3a20")
    for z in (.060, .200):
        hoop(.0895, .010, dk, (0, 0, z), n=40, seg=8, flat=.35)
    tube([(-.092, 0, .055), (-.104, 0, .13), (-.112, .004, .25), (-.080, .010, .345)], .012, dk, flat=.3, smooth=4, seg=8)
    buckle((-.058, -.073, .200), brass(), .026, (90, 0, -38))
    red = M.enamel(RED, chips=.1)
    ring(.0885, .0012, .012, red, (0, 0, .150), bevel=0, seg=36)
    ring(.0885, .0012, .005, red, (0, 0, .138), bevel=0, seg=36)


@prop(MAP, 3, "flying-goggles", "Flying goggles", 50,
      "Two round amber glasses in brass, brown leather pads and a buckled strap.",
      "Leave them where a pilot would have thrown them.", "box", "glass", yaw=24, pitch=26)
def flying_goggles():
    br, lt = brass(rough=.24, tarnish=.4), leather("#7a4322", rough=.5)
    for s in (-1, 1):
        def cupf():
            lathe(rounded([(.060, 0), (.092, 0, .008), (.096, .020, .01), (.084, .045, .008), (.074, .048), (.060, 0)], 2), lt, seg=28, bend=lambda v: V(v.x * 1.06, v.y * .94, v.z))
            lathe(rounded([(.066, .040), (.084, .040, .003), (.086, .062, .004), (.078, .072, .004), (.068, .070, .002), (.066, .040)], 2), br, seg=32)
            lathe(rounded([(0, .058), (.069, .058), (.069, .061), (.040, .071, .02), (0, .074)], 3), M.glass("#f2b04a", rough=.04, clear=.85), seg=30)
            lathe([(0, .030), (.070, .030)], M.smooth("#3a2416", .5), seg=30)
            for i in range(6):
                a = TAU * i / 6 + .3
                bolt((.0855 * math.cos(a), .0855 * math.sin(a), .053), br, .0048, (0, 90, math.degrees(a)), seg=8)
        moved(group(cupf), (s * .108, 0, .104), (62, 0, s * 9))
    tube([(-.030, -.040, .120), (0, -.052, .128), (.030, -.040, .120)], .010, br, smooth=4, seg=10)
    tube([(-.030, -.020, .098), (0, -.030, .108), (.030, -.020, .098)], .008, lt, smooth=4, seg=8)
    for s in (-1, 1):
        box(.012, .030, .046, br, (s * .206, .004, .092), (20, 0, s * 14), bevel=.004)
    c = curve([V(-.208, .010, .085), V(-.215, .075, .048), V(-.165, .150, .026), V(-.05, .185, .030), V(.06, .165, .026), V(.165, .155, .028), V(.215, .080, .048), V(.208, .010, .085)], 5)

    def strap(u, v):
        t = u * (len(c) - 1)
        i = min(int(t), len(c) - 2)
        p = c[i].lerp(c[i + 1], t - i)
        return p + V(0, .004 * math.sin(v * math.pi), (v - .5) * .040)
    sheet(30, 2, strap, .006, M.canvas("#5b4a34", stripe="#c9a86a", stripe_width=.008, axis=1), soft=0)
    moved(group(lambda: buckle((0, 0, 0), br, .046, (0, 0, 0))), (.055, .173, .028), (-90, 0, -8))


@prop(MAP, 3, "snow-globe", "Snow globe", 50,
      "A tiny airliner over a snowy hill under glass, on a turned oak foot with a brass plate.",
      "A souvenir of the place you are in. Hunters may pick it up and shake it.", "cylinder", "glass", yaw=16, pitch=14)
def snow_globe():
    wood, w = M.painted("#7d4023", under="timber", chips=.05, lines=.12, rough=.3, coat=.6), snow(.5)
    lathe(rounded([(0, 0), (.118, 0, .006), (.120, .018, .008), (.108, .026, .004), (.102, .060, .01), (.106, .072, .005), (.104, .084, .005), (.088, .090), (0, .090)], 2), wood, seg=36)
    pl = M.enamel("#d9a441", chips=0, rough=.3, pattern=flat(label("globe_plate"), .112, .028))

    def plate_at(v):
        a = v.x / .1075
        return V(.1075 * math.sin(a), v.y - .1075 * math.cos(a), v.z)
    box(.112, .004, .028, pl, (0, 0, .043), bevel=.0008, cuts=(12, 0, 0), bend=plate_at, raw=True, grain="z")
    c, R = V(0, 0, .205), .132
    a0 = math.radians(-62)
    lathe([(R * math.cos(a0 + (math.pi / 2 - a0) * i / 14), c.z + R * math.sin(a0 + (math.pi / 2 - a0) * i / 14)) for i in range(14)] + [(0, c.z + R)], M.glass("#eaf7fb", rough=.02), seg=32)
    hoop(.070, .007, brass(tarnish=.3), (0, 0, .092), n=40, seg=8)
    # Inside: hill, trees, a small hut and the airliner
    lathe(curve([(.092, .118), (.100, .135), (.080, .152), (.045, .166), (0, .172)], 4), w, seg=30, wobble=.06)
    lathe([(0, .092), (.066, .092), (.092, .118)], w, seg=30)
    green = M.smooth("#2c6b46", .7)
    for x, y, k in ((-.058, .018, 1.0), (-.036, .046, .8), (.060, .034, .9), (.040, -.036, .55)):
        for i in range(3):
            lathe([(0, 0), (.022 - i * .005, 0), (0, .030)], green, (x, y, .146 + (.010 + i * .015) * k), seg=10, wobble=.05)
        ball(.004, w, (x, y, .146 + .070 * k), sub=1)
    box(.026, .020, .016, M.painted(RED, chips=0), (-.012, -.044, .162), (0, 0, 14), bevel=.002)
    for s in (-1, 1):
        box(.018, .024, .003, w, (-.012 + s * .0065, -.044 + s * .0016, .1745), (0, s * 38, 14), bevel=.001, seg=1)

    def airliner():
        sil, tl = steel("#d5d9dd", rough=.3, tarnish=.1), M.painted(TEAL, chips=0)
        lathe(curve([(0, -.056), (.0095, -.046), (.0125, -.02), (.0125, .015), (.008, .040), (.002, .058), (0, .059)], 3), sil, rot=(0, 90, 0), seg=16)
        plate([(-.010, -.062), (.004, -.062), (.012, 0), (.004, .062), (-.010, .062), (-.014, 0)][::-1], .0035, sil, (-.008, 0, -.004), bevel=.001)
        plate([(-.006, -.024), (.002, -.024), (.006, 0), (.002, .024), (-.006, .024)][::-1], .003, sil, (.050, 0, .003), bevel=.0008)
        plate([(-.012, 0), (.010, 0), (.012, .024), (.004, .026)][::-1], .003, tl, (.048, 0, .003), FRONT, bevel=.0008)
        for y in (-.036, -.019, .019, .036):
            lathe([(0, -.010), (.0042, -.008), (.0042, .006), (0, .009)], tl, (-.014, y, -.003), (0, 90, 0), seg=10)
        ring(.0123, .0006, .004, tl, (-.020, 0, 0), (0, 90, 0), bevel=.0002, seg=16)
    moved(group(airliner), (.010, .008, .250), (8, 12, 28), 1.05)
    tube([(.012, .010, .165), (.012, .009, .245)], .0014, M.smooth("#dfe9ee", .2), seg=6)
    q = rng()
    for i in range(22):  # flakes
        a, r, z = q.uniform(0, TAU), .105 * math.sqrt(q.random()), q.uniform(.18, .30)
        if r ** 2 + (z - c.z) ** 2 < .115 ** 2:
            ball(.0021, M.smooth("#ffffff", .6), (r * math.cos(a), r * math.sin(a), z), sub=1)


@prop(MAP, 3, "flight-compass", "Flight compass", 60,
      "A ship-sized pocket compass with its lid up, a painted rose and a needle that points at the exit.",
      "Lies open on maps and crates. Hunters like to look at it. That is the danger.", "cylinder", "metal", yaw=24, pitch=30)
def brass_compass():
    br, dk = brass(rough=.22, tarnish=.45), M.smooth("#1c222b", .4)
    R = .140
    lathe(rounded([(0, 0), (R - .012, 0, .006), (R, .014, .008), (R, .050, .004), (R + .008, .054, .003), (R + .008, .066, .003), (R - .006, .068, .002), (R - .010, .044), (0, .044)], 2), br, seg=44)
    lathe([(R - .010, .050), (R - .010, .064)], dk, seg=48)
    card = M.paper("#f4ead0", rough=.6, pattern=flat(label("compass_card"), .262, .262, axes="xy"))
    lathe(rounded([(0, .049), (R - .009, .049), (R - .010, .053, .001), (0, .0535)], 2), card, seg=48, raw=True)
    red, st = M.smooth(RED, .3, coat=.6), steel(rough=.2, tarnish=0)
    for s, m in ((1, red), (-1, st)):
        o = [(-.012, 0), (.012, 0), (0, s * .100)]
        plate(o if s > 0 else o[::-1], .0035, m, (0, 0, .0605), (0, 0, -24), bevel=.0008)
    lathe(rounded([(0, .053), (.010, .053), (.009, .066, .003), (0, .068)], 2), br, seg=18)
    lathe(rounded([(R - .012, .066), (R - .004, .066), (R - .004, .076, .003), (R - .012, .075, .002), (R - .012, .066)], 2), br, seg=56)

    def lid():
        lathe(rounded([(0, .018), (R - .040, .016), (R - .004, .010, .01), (R + .006, 0, .002), (R + .008, .004, .002), (R + .002, .022, .010), (R - .040, .031, .01), (0, .034)], 2), br, (0, -R - .010, 0), seg=44)
        for i in range(16):  # a small sun on the inside
            a = TAU * i / 16
            box(.034 if i % 2 else .022, .005, .004, br, (math.cos(a) * .062, -R - .010 + math.sin(a) * .062, .015), (0, 0, math.degrees(a)), bevel=.0012, seg=1)
        lathe(rounded([(0, .018), (.032, .018), (.032, .013, .002), (0, .010)][::-1], 2), br, (0, -R - .010, 0), seg=28)
    moved(group(lid), (0, R + .006, .070), (-112, 0, 0))
    cyl(.009, .070, br, (-.035, R + .006, .062), (0, 90, 0), bevel=.002, seg=14)
    cyl(.012, .026, br, (0, -R + .004, .034), FRONT, bevel=.003, seg=16)
    hoop(.026, .0055, br, (0, -R - .042, .034 - .012), (18, 0, 0), n=26, seg=8)


@prop(MAP, 3, "meal-tray", "Dinner on a tray", 50,
      "Meat balls, peas and mashed potato in a cream tray, with a cup, cutlery and a red pudding.",
      "Nobody finished dinner on this flight. Sit on a folding table.", "box", "ceramic", yaw=26, pitch=32)
def meal_tray():
    X, Y = .46, .33
    tray, china = M.enamel(TEAL, rough=.35, chips=.25, under="steel"), M.glazed("#f6efdf", rough=.14)
    st = steel(rough=.2, tarnish=.15, brush=.4)
    plate(frame(X / 2, Y / 2, .035, 4), .010, tray, (0, 0, .006), bevel=.003)
    tube([(x, y, .018) for x, y in frame(X / 2 - .003, Y / 2 - .003, .035, 4)], .008, tray, closed=True, seg=8)

    def plate_(r):  # a round plate with three walls
        lathe(rounded([(0, .003), (r * .70, 0, .003), (r * .80, .006, .004), (r, .020, .003), (r - .004, .025, .002), (r * .78, .011, .006), (0, .009)], 1), china, seg=36)
        hoop(r * .90, .0016, M.smooth(RED, .2, coat=.8), (0, 0, .0205), n=36, seg=4, flat=.5)
    moved(group(lambda: plate_(.125)), (-.070, -.020, .011))
    p = V(-.070, -.020, .021)
    q = rng()
    brown, gravy = M.fibre("#8a4a26", .55, scale=1.6, contrast=.8), M.smooth("#6b3317", .16, coat=.9)
    lathe(rounded([(0, 0), (.052, 0, .002), (.048, .005, .003), (0, .006)], 3), gravy, p + V(-.036, .022, 0), seg=26, wobble=.14)
    for dx, dy, dz in ((-.060, .030, .018), (-.026, .046, .018), (-.030, .008, .018), (-.044, .028, .042)):
        ball(.021, brown, p + V(dx, dy, dz), sub=2, shape=lambda v: v * (1 + .06 * math.sin(v.x * 9 + dx * 200) * math.sin(v.y * 8 + v.z * 7)))
    mash = M.smooth("#f4dfa0", .6, sss=.2)
    ball(.041, mash, p + V(.044, .036, .010), scale=(1, .9, .72), sub=2, shape=lambda v: v * (1 + .07 * math.sin(v.x * 7 + v.z * 5) * math.cos(v.y * 8)))
    box(.017, .017, .009, M.smooth("#ffd75a", .3, coat=.5), p + V(.044, .034, .040), (6, 4, 24), bevel=.003)
    pea = M.smooth("#5fa83a", .35, coat=.3)
    for i in range(22):
        a, r = q.uniform(0, TAU), .034 * math.sqrt(q.random())
        ball(.0068, pea, p + V(.016 + r * math.cos(a) * 1.25, -.050 + r * math.sin(a) * .8, .006 + (.010 if i % 3 == 0 and r < .022 else 0)), sub=1)
    # Cup with tea, pudding in a glass dish, bread, cutlery
    def cupf():
        lathe(rounded([(0, 0), (.026, 0, .003), (.040, .030, .015), (.043, .060), (.039, .060), (.036, .030, .012), (.022, .006, .004), (0, .006)], 1), china, seg=24)
        lathe([(0, .050), (.0385, .050)], M.liquid("#a5521c", glow=.05), seg=24)
        tube([(.040, 0, .050), (.062, 0, .050), (.064, 0, .026), (.037, 0, .018)], .0052, china, smooth=5, seg=8)
        hoop(.0425, .0014, M.smooth(RED, .2, coat=.8), (0, 0, .053), n=30, seg=5)
    moved(group(cupf), (.140, .088, .012), (0, 0, -25))
    lathe(rounded([(0, 0), (.028, 0, .003), (.044, .026), (.041, .027), (.026, .005), (0, .005)], 1), china, (.140, -.004, .012), seg=24)
    lathe(rounded([(0, .006), (.034, .012), (.031, .040, .006), (.022, .046, .004), (0, .044)], 1), M.smooth("#d8303a", .1, coat=1, sss=.3), (.140, -.004, .012), seg=30, flute=(8, .05))
    ball(.0085, M.smooth("#fff6e2", .5), (.140, -.004, .061), sub=2, scale=(1, 1, .75))
    ball(.034, M.fibre("#c98a43", .6, scale=.5, contrast=.5), (.142, -.092, .034), scale=(1.15, .82, .72), sub=2)

    def cutlery():
        tube([(0, -.072, .003), (0, .010, .006), (0, .030, .004)], .0042, st, flat=.5, smooth=2, seg=8)
        for x in (-.0075, -.0025, .0025, .0075):
            tube([(x, .040, .004), (x, .072, .006)], .0015, st, seg=5)
        box(.019, .018, .003, st, (0, .034, .004), bevel=.0012)
    moved(group(cutlery), (-.212, -.010, .014))
    moved(group(lambda: (tube([(0, -.070, .003), (0, 0, .005)], .0046, st, flat=.5, seg=8), plate(smooth2d([(-.006, 0), (.006, 0), (.007, .055), (.001, .078), (-.005, .070)], 3), .0022, st, (0, 0, .005), bevel=.0006))), (.074, .030, .014), (0, 0, -3))
    folded_cloth(.080, .055, .010, M.canvas("#f7efdc", stripe=RED, stripe_width=.02), (-.160, .127, .012), layers=2)


@prop(MAP, 3, "paper-plane", "Paper aeroplane", 50,
      "Folded from the flight map. The red line still ends in the middle of nowhere.",
      "The only aircraft here that lands well. Lie on the floor as if it just did.", "box", "fabric", yaw=34, pitch=30)
def paper_plane():
    """The nose points to the front. Two wings and a keel, folded the usual way, with the map printed on it."""
    mp = M.paper("#fbf6e6", rough=.75, pattern=flat(label("flight_plan"), .46, .46, (0, 0), axes="xy"))
    L, W = .42, .175

    def sheet_(pts, thick=.0045):
        """A flat piece of stiff paper from corners in space."""
        a, b, c = (V(*p) for p in pts[:3])
        n = (b - a).cross(c - a).normalized() * thick / 2
        bm = bmesh.new()
        up, dn = [bm.verts.new(V(*p) + n) for p in pts], [bm.verts.new(V(*p) - n) for p in pts]
        bm.faces.new(up), bm.faces.new(dn[::-1])
        k = len(pts)
        for i in range(k):
            f = bm.faces.new((dn[i], dn[(i + 1) % k], up[(i + 1) % k], up[i]))
            f.edges[0].seam = True
        bm.normal_update()
        return part(bm, mp, raw=True, axis_seams=True)
    z = .098  # height of the wings
    nose, tail = -L / 2, L / 2
    for s in (-1, 1):
        flip = lambda p: p if s > 0 else p[::-1]
        # Keel: from the fold at the bottom up to the wing
        sheet_(flip([(s * .001, nose + .012, z - .024), (s * .004, tail, .004), (s * .017, tail, z), (s * .004, nose, z + .001)]))
        # Wing, lifted a little at the tip, with a turned up end
        sheet_(flip([(s * .004, nose, z + .001), (s * .017, tail, z), (s * W, tail, z + .030), (s * (W - .004), tail - .11, z + .026)]))
        sheet_(flip([(s * W, tail, z + .030), (s * (W + .004), tail, z + .062), (s * W, tail - .075, z + .052), (s * (W - .004), tail - .11, z + .026)]), .004)
        # Second layer where the corner was folded in
        sheet_(flip([(s * .006, nose + .02, z + .0030), (s * .018, tail - .16, z + .0030), (s * .098, tail - .16, z + .0172)]), .003)
