"""The setting for map 2: the oversized attic of the clockwork toy workshop.

The room is open towards the camera, like a stage. Sun comes in through the tall arched window and
the two roof windows, and the pale beams are thin glowing shapes, which is how the game draws them too.
"""
import math

import bpy

from kit import materials as M
from kit import setting, shapes
from kit.nodes import lin
from kit.setting import begin, finish_group, matrix, stamp
from kit.shapes import (TAU, V, ball, beam, bolt, box, carve, curve, cyl, gear, group, hoop, lathe, moved, plate, ring,
                        rng, rope, rounded, sheet, smooth2d, tube)

W, BACK, FRONT = 6.8, 5.4, -7.5  # half width, back wall, open side
KNEE, RIDGE = 2.1, 6.9  # height of the side walls and of the ridge
BEAM, BOARD, DARK = "#80522f", "#a06a3c", "#5f3d27"
ARCH = (-.2, .95, 3.0, 4.1)  # the big window: x, sill, width, height
SKYLIGHTS = ((-1.1, 1.75), (2.7, 1.75))  # along the left slope: y, length


def arch(w, h, n=16):
    r = w / 2
    return [(-r, 0), (r, 0)] + [(r * math.cos(math.pi * i / n), h - r + r * math.sin(math.pi * i / n)) for i in range(n + 1)]


def slope(x):
    """Roof height above a point across the room."""
    return RIDGE - (RIDGE - KNEE) * abs(x) / W


# ---------------------------------------------------------------- the room


def floor():
    begin("floor")
    mats = [M.oak("#9a6a40", rough=.36, wear=.7), M.oak("#8a5c36", rough=.40, wear=.7), M.oak("#a9774a", rough=.38, wear=.7)]
    w = .30
    n = int(2 * W / w)
    for i in range(n):
        x = -W + w * (i + .5)
        y = FRONT - rng().uniform(0, 1.4)
        while y < BACK:
            L = rng().uniform(1.7, 3.1)
            m = mats[rng().randrange(3)]
            box(w * .975, L * .995, .08, m, (x, y + L / 2, -.04 + rng().uniform(-.004, .003)), (0, rng().uniform(-.3, .3), 0), bevel=.012, wonk=.02)
            for e in (.07, L - .07):
                for s in (-1, 1):
                    bolt((x + s * .085, y + e, -.001), M.iron(), .011, h=.35, seg=8)
            y += L
    box(2 * W + .4, BACK - FRONT + 2, .06, M.smooth("#2f211a", .9), (0, (BACK + FRONT) / 2, -.12), bevel=.01)
    return finish_group("floor", 1.1, foot=.01)


def shell():
    begin("shell")
    hewn = M.oak(BEAM, rough=.62, wear=1.0, bump=1.5)
    plaster = M.plaster("#dcc49c")
    deck = [M.timber("#8a6445", rough=.7), M.timber("#7b5739", rough=.7)]
    x0, sill, ww, wh = ARCH
    # Gable wall with the arched window cut out
    wall = plate([(-W - .1, 0), (W + .1, 0), (W + .1, KNEE), (0, RIDGE + .1), (-W - .1, KNEE)], .30, plaster, (0, BACK + .15, 0), (90, 0, 0), bevel=.01)
    carve(wall, [plate([(x + x0, y + sill) for x, y in arch(ww, wh)], 2, M.plaster(), (0, BACK, 0), (90, 0, 0), bevel=0)])
    for s in (-1, 1):  # side walls
        box(.3, BACK - FRONT, KNEE + .1, plaster, (s * (W + .15), (BACK + FRONT) / 2, KNEE / 2), bevel=.02, cuts=(0, 10, 2))
        box(.42, BACK - FRONT, .55, hewn, (s * (W + .12), (BACK + FRONT) / 2, KNEE + .12), bevel=.04)
        for i in range(5):  # panelling
            z = .12 + i * .235
            box(.05, BACK - FRONT, .225, M.painted("#5e7f78", chips=.32, rough=.5), (s * (W - .02), (BACK + FRONT) / 2, z), bevel=.012, wonk=.02)
        box(.12, BACK - FRONT, .09, hewn, (s * (W - .04), (BACK + FRONT) / 2, 1.30), bevel=.02)
    for i in range(5):
        z = .12 + i * .235
        box(2 * W, .05, .225, M.painted("#5e7f78", chips=.32, rough=.5), (0, BACK - .02, z), bevel=.012, wonk=.02) if z < sill - .1 else None
    # Window surround, bars and sill
    r = ww / 2
    trim = M.oak("#94623a", rough=.5, wear=1.0)
    k = 13
    for i in range(k):
        a = math.pi * (i + .5) / k
        box((r + .11) * math.pi / k * .985, .26, .24, trim, (x0 + math.cos(a) * (r + .10), BACK - .03, sill + wh - r + math.sin(a) * (r + .10)),
            (0, 90 - math.degrees(a), 0), bevel=.03, wonk=.02)
    for s in (-1, 1):
        box(.24, .26, wh - r, trim, (x0 + s * (r + .10), BACK - .03, sill + (wh - r) / 2), bevel=.03)
    box(ww + .8, .62, .13, trim, (x0, BACK - .20, sill - .06), bevel=.035)
    bar = M.oak("#7c5030", rough=.5)
    for x in (-.75, 0, .75):
        top = wh - r + math.sqrt(max(0, r * r - x * x))
        box(.075, .09, top, bar, (x0 + x, BACK + .12, sill + top / 2), bevel=.014)
    for z in (.85, 1.7, wh - r):
        box(ww, .09, .075, bar, (x0, BACK + .12, sill + z), bevel=.014)
    for a in (45, 135):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        beam((x0, BACK + .12, sill + wh - r), (x0 + c * r, BACK + .12, sill + wh - r + s * r), .07, .08, bar, bevel=.014)
    # Timber frame on the gable
    for x in (-4.6, 4.2):
        box(.30, .22, slope(x) - .1, hewn, (x, BACK - .06, slope(x) / 2), bevel=.045, wonk=.10, cuts=(0, 0, 4))
    beam((-W, BACK - .05, KNEE + .55), (-ww / 2 + x0 - .3, BACK - .05, KNEE + .55), .24, .26, hewn, bevel=.04, wonk=.08)
    beam((ww / 2 + x0 + .3, BACK - .05, KNEE + .55), (W, BACK - .05, KNEE + .55), .24, .26, hewn, bevel=.04, wonk=.08)
    # Rafters, ties and ridge
    for y in (BACK - .35, 3.75, .85, -2.05, -4.95):
        for s in (-1, 1):
            beam((s * (W - .02), y, KNEE - .25), (s * .02, y, RIDGE - .30), .26, .34, hewn, up=(0, 1, 0), bevel=.05, wonk=.10)
            beam((s * (W - .12), y, .0), (s * (W - .12), y, KNEE), .26, .26, hewn, bevel=.05, wonk=.08)
            beam((s * (W - .15), y, 1.35), (s * (W - 1.35), y, slope(W - 1.35) - .42), .16, .18, hewn, up=(0, 1, 0), bevel=.03, wonk=.06)
            bolt((s * 2.9, y - .14, slope(2.9) - .33), M.iron(), .05, (90, 0, 0), seg=8)
        if y < BACK - 1:
            beam((-3.35, y, 4.42), (3.35, y, 4.42), .24, .30, hewn, bevel=.045, wonk=.08)
            beam((0, y, 4.45), (0, y, RIDGE - .35), .22, .22, hewn, bevel=.04, wonk=.06)
    beam((0, FRONT + 1.2, RIDGE - .22), (0, BACK, RIDGE - .22), .34, .34, hewn, bevel=.05)
    # Roof boards. The left slope leaves two openings for roof windows
    L = math.hypot(W, RIDGE - KNEE)
    ang = math.degrees(math.atan2(RIDGE - KNEE, W))
    rows = 26
    for s in (-1, 1):
        for i in range(rows):
            t = (i + .5) / rows
            x, z = s * W * (1 - t), KNEE + (RIDGE - KNEE) * t + .16
            spans = [(FRONT + 1.2, BACK + .3)]
            if s < 0 and .30 < t < .74:
                spans = [(FRONT + 1.2, SKYLIGHTS[0][0] - .02), (SKYLIGHTS[0][0] + SKYLIGHTS[0][1], SKYLIGHTS[1][0] - .8), (SKYLIGHTS[1][0] - .8 + SKYLIGHTS[1][1], BACK + .3)]
            for a, b in spans:
                box(L / rows * .985, b - a, .05, deck[i % 2], (x, (a + b) / 2, z), (0, s * ang, 0), bevel=.010, wonk=.02, grain="y")
    for y0, ly in ((SKYLIGHTS[0][0], SKYLIGHTS[0][1]), (SKYLIGHTS[1][0] - .8, SKYLIGHTS[1][1])):
        for t in (.30, .52, .74):
            x, z = -W * (1 - t), KNEE + (RIDGE - KNEE) * t + .13
            box(.10, ly, .11, trim, (x, y0 + ly / 2, z), (0, -ang, 0), bevel=.02)
        for y in (y0, y0 + ly / 2, y0 + ly):
            beam((-W * .70, y, KNEE + (RIDGE - KNEE) * .30 + .13), (-W * .26, y, KNEE + (RIDGE - KNEE) * .74 + .13), .10, .09, trim, up=(0, 1, 0), bevel=.02)
    return finish_group("shell", 1.8, foot=.5)


# ---------------------------------------------------------------- machinery and furniture


def machinery():
    begin("machinery")
    br, old = M.brass(tarnish=.95, rough=.32), M.brass("#c98f3a", tarnish=1.0, rough=.38)
    ir, hewn = M.iron(), M.oak(BEAM, rough=.62, bump=1.5)
    y = BACK - .55

    def g(x, z, r, t, mat, spokes, yy=y, w=.17, turn=0):
        moved(gear(r, t, w, mat, spokes=spokes, hub_mat=ir), (x, yy, z), (90, turn, 0))
        cyl(r * .10 + .03, .9, ir, (x, yy + .55, z), (90, 0, 0), bevel=.012, seg=16)
        for i in range(spokes):
            a = TAU * (i + .5) / spokes + math.radians(turn)
            bolt((x + math.cos(a) * r * .80, yy - w / 2, z + math.sin(a) * r * .80), ir, .022 + .012 * r, (90, 0, 0), seg=8)
    g(4.55, 2.95, 1.42, 30, br, 6, w=.22)
    g(2.72, 3.55, .52, 11, old, 5, yy=y - .02, turn=8)
    g(5.95, 1.45, .62, 13, old, 5, yy=y - .10, turn=5)
    g(3.05, 1.55, .78, 16, br, 5, yy=y - .28, w=.16, turn=4)
    g(-3.65, 4.05, .74, 16, old, 6, yy=y + .05, turn=3)
    g(-2.62, 4.78, .46, 10, br, 5, yy=y + .02, turn=9)
    for a, b in (((1.95, y + .18, 1.55), (6.6, y + .18, 1.55)), ((2.2, y + .24, 3.5), (6.1, y + .24, 3.5))):
        beam(a, b, .16, .20, hewn, bevel=.03, wonk=.06)
    # Drive shaft along the roof with a belt down to the bench
    tube([(-4.7, 3.0, 3.38), (4.9, 3.0, 3.38)], .045, M.steel(), seg=12)
    for x in (-3.1, 1.4, 3.6):
        lathe(rounded([(0, -.07), (.28, -.07, .015), (.24, 0), (.28, .07, .015), (0, .07)]), M.oak("#94623a"), (x, 3.0, 3.38), (0, 90, 0), seg=32)
    for s in (-1, 1):
        tube([(-3.1, 3.0 + s * .25, 3.38), (-3.1, 3.25 + s * .16, 1.55)], .03, M.leather(), seg=8, flat=.35)
    lathe(rounded([(0, -.06), (.17, -.06, .012), (.14, 0), (.17, .06, .012), (0, .06)]), br, (-3.1, 3.25, 1.52), (0, 90, 0), seg=28)
    return finish_group("machinery", 1.4, foot=.01)


def bench(L, D, H, drawers=2):
    top, leg = M.oak("#b07543", rough=.42, wear=1.0, bump=1.3), M.oak("#8a5a34", rough=.5, wear=1.0)
    n = 3
    for i in range(n):
        box(L, D / n * .985, .115, top, (0, (i - (n - 1) / 2) * D / n, H - .058), bevel=.022, wonk=.03)
    for x in (-L / 2 + .22, L / 2 - .22):
        for y in (-D / 2 + .14, D / 2 - .14):
            box(.17, .17, H - .11, leg, (x, y, (H - .11) / 2), bevel=.03, wonk=.04)
        beam((x, -D / 2 + .14, .22), (x, D / 2 - .14, .22), .10, .12, leg, bevel=.02)
    box(L - .3, D - .30, .06, leg, (0, 0, .30), bevel=.014)
    box(L - .4, .06, .17, leg, (0, -D / 2 + .10, H - .21), bevel=.014)
    for i in range(drawers):
        w = (L - .7) / drawers
        x = -L / 2 + .35 + w * (i + .5)
        box(w * .94, .05, .145, top, (x, -D / 2 + .055, H - .21), bevel=.018)
        ball(.028, M.brass(), (x, -D / 2 + .01, H - .21), sub=2)


def furniture():
    begin("furniture")
    br, ir = M.brass(), M.iron()
    moved(group(bench, 4.4, 1.15, .92, 4), (-3.95, 4.35, 0))
    moved(group(bench, 2.9, 1.0, .92, 3), (4.75, 2.6, 0), (0, 0, -90 + 6))
    moved(group(bench, 2.2, .95, .92, 2), (-5.95, -1.6, 0), (0, 0, 92))
    # Vise on the long bench
    def vise():
        box(.34, .16, .14, ir, (0, 0, .07), bevel=.025)
        for y in (-.09, .10):
            box(.30, .06, .20, ir, (0, y, .20), bevel=.018)
        tube([(0, -.36, .16), (0, .05, .16)], .026, M.steel(), seg=10)
        tube([(-.14, -.34, .16), (.14, -.34, .16)], .014, M.steel(), seg=8)
    moved(group(vise), (-2.35, 3.92, .92))
    # Tool board over the bench
    box(2.0, .06, .95, M.oak("#94623a", rough=.55), (-5.35, BACK - .1, 1.92), bevel=.02)
    for i in range(6):  # chisels and screwdrivers
        x = -6.15 + i * .20
        lathe(rounded([(0, 0), (.030, 0, .008), (.036, .10, .01), (.022, .17, .006), (0, .17)]), M.painted(("cherry", "teal", "#e0a63a")[i % 3], chips=.4), (x, BACK - .19, 2.02), seg=14)
        box(.030, .012, .26, M.steel(), (x, BACK - .19, 1.89), bevel=.004)
    for i, x in enumerate((-4.86, -4.58)):  # hammers
        box(.03, .03, .50, M.oak(), (x, BACK - .18, 1.84), bevel=.008)
        box(.20, .07, .075, M.steel(), (x, BACK - .18, 2.11), bevel=.014)
    hoop(.16, .018, M.steel(), (-5.35, BACK - .17, 1.72), (90, 0, 0), n=28, seg=8)
    # Toy shelves along the left wall
    paint = M.painted("#b9543d", chips=.35)
    def shelves():
        for x in (-1.25, 0, 1.25):
            box(.07, .42, 2.0, paint, (x, 0, 1.0), bevel=.014)
        for z in (.06, .62, 1.18, 1.74):
            box(2.6, .44, .06, paint, (0, 0, z), bevel=.012)
        cols = ["cherry", "teal", "#e8b63c", "cobalt", "#e27d3a", "cream", "#6d9a58"]
        for z in (.09, .65, 1.21, 1.77):
            x = -1.12
            while x < 1.1:
                k = rng().randrange(4)
                c = cols[rng().randrange(7)]
                w = rng().uniform(.14, .26)
                if abs(x + w / 2) < .12:
                    x += .14
                    continue
                m = M.painted(c, chips=.3)
                if k == 0:
                    box(w, .24, rng().uniform(.18, .34), m, (x + w / 2, 0, z + .13), (0, 0, rng().uniform(-9, 9)), bevel=.014)
                elif k == 1:
                    ball(w * .5, M.smooth(c, .3, coat=.6), (x + w / 2, 0, z + w * .5), sub=3)
                elif k == 2:
                    for j in range(3):
                        s = .13 - j * .012
                        box(s, s, s, M.painted(cols[(j * 3 + rng().randrange(7)) % 7], chips=.3), (x + w / 2, 0, z + .065 + j * .125), (0, 0, rng().uniform(-20, 20)), bevel=.012)
                else:
                    lathe(curve([(0, 0), (w * .42, 0), (w * .46, .08), (w * .28, .16), (w * .2, .2), (w * .26, .27), (w * .2, .34), (0, .36)], 3), m, (x + w / 2, 0, z), seg=20)
                x += w + rng().uniform(.03, .10)
    moved(group(shelves), (-W + .36, 1.55, 0), (0, 0, 90))
    # Ladder up to the beams
    wd = M.timber("#a9835c")
    for s in (-1, 1):
        beam((5.65 + s * .02, -1.55 + s * .24, 0), (4.35 + s * .02, -1.75 + s * .24, 4.55), .06, .10, wd, bevel=.014)
    for i in range(12):
        t = .06 + i * .078
        x, yy, z = 5.65 - 1.3 * t, -1.55 - .2 * t, 4.55 * t
        tube([(x, yy - .25, z), (x, yy + .25, z)], .024, wd, seg=8)
    return finish_group("furniture", 1.2, foot=1.0)


def soft():
    begin("soft")
    # Woven rug
    def rugged(g, S, base):
        x, y, z = g.split(g.p)
        def band(v, a, b):
            t = g.absolute(v)
            return g.mul(g.step(a - .01, a + .01, t), g.sub(1.0, g.step(b - .01, b + .01, t)))
        u, v = g.sub(x, 1.75), g.sub(z, 1.2)
        col = base
        ed = g.most(g.sub(g.absolute(u), 1.75), g.sub(g.absolute(v), 1.2))
        for a, b, c in ((-.16, -.07, "cream"), (-.42, -.36, "#e0a63a"), (-.50, -.46, "teal")):
            m = g.mul(g.step(a - .008, a + .008, ed), g.sub(1.0, g.step(b - .008, b + .008, ed)))
            col = g.mix(col, M.hexof(c), m)
        d = g.add(g.absolute(g.sub(g.frac(g.mul(u, 1.6)), .5)), g.absolute(g.sub(g.frac(g.mul(v, 1.6)), .5)))
        inner = g.sub(1.0, g.step(-.58, -.56, ed))
        col = g.mix(col, "#e0a63a", g.mul(inner, g.mul(g.step(.30, .32, d), g.sub(1.0, g.step(.37, .39, d)))))
        col = g.mix(col, M.hexof("teal"), g.mul(inner, g.sub(1.0, g.step(.15, .17, d))))
        return col
    cloth = M.canvas("#a63c34", weave=.55, pattern=rugged, sheen=.5)
    a = math.radians(8)
    def rug(u, v):
        x, y = (u - .5) * 3.5, (v - .5) * 2.4
        return (-.35 + x * math.cos(a) - y * math.sin(a), .15 + x * math.sin(a) + y * math.cos(a), .016 + .008 * math.sin(x * 4 + y * 3) * (abs(u - .5) > .4))
    sheet(40, 28, rug, .022, cloth, soft=0)
    for s in (0, 1):
        for i in range(46):
            x, y, z = rug(s, (i + .5) / 46)
            d = 1 if s else -1
            tube([(x, y, z), (x + d * .07, y + rng().uniform(-.01, .01), .012), (x + d * .13, y + rng().uniform(-.02, .02), .008)], .009, M.fibre("#ead9b4"), seg=5)
    # Velvet cushions
    def cushion(c, loc, rot, s=.52):
        def puff(v):
            e = max(abs(v.x), abs(v.y))
            k = 1 - .16 * (abs(v.x) ** 2 + abs(v.y) ** 2) / 2 + .10 * (abs(v.x * v.y))
            return V(v.x * k, v.y * k, v.z * (1.0 - .72 * e ** 4))
        def make():
            box(2, 2, .62, M.velvet(c), bevel=.12, seg=3, cuts=(9, 9, 1), bend=puff, grain="y")
            pts = [(.92 * math.copysign(abs(math.cos(t)) ** .22, math.cos(t)), .92 * math.copysign(abs(math.sin(t)) ** .22, math.sin(t)), 0) for t in (TAU * i / 48 for i in range(48))]
            tube(pts, .042, M.fibre("#e0b054"), closed=True, seg=8)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    ball(.10, M.fibre("#e0b054"), (sx * .98, sy * .98, 0), sub=2)
            ball(.09, M.brass(), (0, 0, .30), scale=(1, 1, .5), sub=2)
        moved(group(make), loc, rot, s / 2)
    cushion("#7d2f5e", (-3.55, -.55, .10), (4, 3, 20), .62)
    cushion("#1f7a74", (-3.35, -.42, .25), (-8, 9, 55), .56)
    cushion("#c9922e", (-4.02, -.30, .27), (62, 0, 30), .52)
    # Spilled paint
    for (x, y, s, c, seed) in ((1.55, -1.75, .62, "cobalt", 1), (2.35, -2.25, .20, "cobalt", 4), (.98, -2.32, .13, "cobalt", 6), (-1.75, 2.55, .34, "#e8b63c", 9)):
        pts = []
        for i in range(14):
            t = TAU * i / 14
            r = s * (1 + .30 * math.sin(t * 3 + seed) + .16 * math.sin(t * 5 + seed * 2))
            pts.append((r * math.cos(t) * 1.25, r * math.sin(t) * .85))
        plate(smooth2d(pts, 5), .020, M.smooth(c, .06, coat=1.0, bump=.1, gradient=0), (x, y, .008), bevel=.009, seg=3)
    # Bunting between the ties
    flag = [M.canvas(c) for c in ("cherry", "cream", "teal", "#e0a63a")]
    for y, z, sag in ((.80, 4.18, .55), (3.68, 4.18, .45)):
        P = [(-3.2 + 6.4 * i / 28, y - .18, z - sag * math.sin(math.pi * i / 28)) for i in range(29)]
        tube(P, .010, M.fibre("#cdb48a"), seg=6)
        for i in range(14):
            x, yy, zz = P[i * 2 + 1]
            plate([(-.13, 0), (.13, 0), (0, -.30)], .012, flag[i % 4], (x, yy, zz), (90 + rng().uniform(-8, 8), 0, 0), bevel=.003)
    return finish_group("soft", 1.0, foot=.01)


LAMPS = [(-3.9, 3.95, 2.62), (4.6, 2.35, 2.62), (-.3, .55, 3.10)]


def lights():
    begin("lights")
    for x, y, z in LAMPS:
        tube([(x, y, z + .2), (x, y, slope(x) if abs(x) > 3.3 else 4.35)], .012, M.iron(), seg=6)
        lathe(curve([(.03, .24), (.05, .20), (.06, .14), (.20, .06), (.27, -.03), (.265, -.045), (.18, .04), (.05, .11), (.0, .11)], 4), M.enamel("teal", chips=.4), (x, y, z), seg=36)
        ball(.075, M.glow("#ffc36a", 16), (x, y, z - .01), sub=3)
    return finish_group("lights", .8, foot=.01)


SUN = dict(azimuth=-146, elevation=36)


def beams():
    """Pale sunbeams from each window. Additive shapes, no thickness and no cost to shadow."""
    begin("beams")
    az, el = math.radians(SUN["azimuth"]), math.radians(SUN["elevation"])
    d = V(-math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), -math.sin(el))
    m = M.smooth("#ffffff")
    x0, sill, ww, wh = ARCH

    def shaft(a, b, reach):
        """A sheet of light that hangs from the edge a to b and falls along the sun."""
        def f(u, v):
            p = V(*a).lerp(V(*b), u) + d * reach * v
            return tuple(p)
        ob = sheet(1, 8, f, .001, m, soft=0)
        at = ob.data.attributes["gco"].data
        n = len(at)
        for i in range(n):
            c = ob.data.vertices[i].co
            t = (c - V(*a)).dot(d) / reach
            e = V(*b) - V(*a)
            u = (c - V(*a) - d * reach * t).dot(e) / e.dot(e)
            at[i].vector = (u, t, rng().random())
    for i in range(7):
        x = x0 - ww / 2 + ww * (i + .5) / 7
        top = wh - ww / 2 + math.sqrt(max(0, (ww / 2) ** 2 - (x - x0) ** 2))
        shaft((x, BACK, sill), (x, BACK, sill + top), 8.5)
    for y0, ly in ((SKYLIGHTS[0][0], SKYLIGHTS[0][1]), (SKYLIGHTS[1][0] - .8, SKYLIGHTS[1][1])):
        for i in range(4):
            y = y0 + ly * (i + .5) / 4
            shaft((-W * .70, y, KNEE + (RIDGE - KNEE) * .30), (-W * .26, y, KNEE + (RIDGE - KNEE) * .74), 7.0)
    ob = finish_group("beams", 1.0)
    # Swap in the light material: brightest at the window, soft at the edges
    mat = bpy.data.materials.new("Sunbeam")
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    new, link = t.nodes.new, t.links.new
    at = new("ShaderNodeAttribute")
    at.attribute_name = "gco"
    sep = new("ShaderNodeSeparateXYZ")
    link(at.outputs["Vector"], sep.inputs[0])

    def op(kind, a, b):
        n = new("ShaderNodeMath")
        n.operation = kind
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs[0]
    u, v = sep.outputs[0], sep.outputs[1]
    edge = op("MINIMUM", op("MULTIPLY", op("MULTIPLY", u, op("SUBTRACT", 1.0, u)), 7.0), 1.0)
    fade = op("MULTIPLY", op("POWER", op("MAXIMUM", op("SUBTRACT", 1.0, v), 0.0), 1.4), op("MINIMUM", op("MULTIPLY", v, 9.0), 1.0))
    em = new("ShaderNodeEmission")
    em.inputs[0].default_value = (*lin("#ffd9a0"), 1)
    link(op("MULTIPLY", op("MULTIPLY", edge, fade), 0.034), em.inputs[1])
    tr = new("ShaderNodeBsdfTransparent")
    add = new("ShaderNodeAddShader")
    link(em.outputs[0], add.inputs[0])
    link(tr.outputs[0], add.inputs[1])
    out = new("ShaderNodeOutputMaterial")
    link(add.outputs[0], out.inputs[0])
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for k in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission"):
        setattr(ob, k, False)
    return ob


# ---------------------------------------------------------------- the picture


def light(scene):
    """Active Hunt sun through the windows, with cool sky fill from the open side."""
    d = setting.light(scene, power=6.5, sky=1.0, clouds=(0.1, 0.4, 0.0), **SUN)
    for (x, y, z) in LAMPS:
        L = bpy.data.lights.new("lamp", "SPOT")
        L.energy, L.color, L.spot_size, L.spot_blend, L.shadow_soft_size = 130, lin("#ffbf70"), math.radians(125), .7, .10
        o = bpy.data.objects.new("lamp", L)
        o.location = (x, y, z - .10)
        scene.collection.objects.link(o)
    A = bpy.data.lights.new("fill", "AREA")  # what the rest of the attic would bounce back
    A.energy, A.color, A.size = 330, lin("#ffdfb8"), 9
    o = bpy.data.objects.new("fill", A)
    o.location = (1.0, FRONT - 1.5, 5.0)
    o.rotation_euler = (math.radians(62), 0, 0)
    scene.collection.objects.link(o)
    return d


TOP = .92
PLACES = {
    "rocking-horse": [(-.35, .25, .03, 28)],
    "steamer-trunk": [(-5.75, -3.55, 0, 74)],
    "gear-housing": [(3.05, 4.05, 0, 0)],
    "easel": [(1.55, 3.55, 0, -14)],
    "velvet-armchair": [(-3.15, 1.35, 0, 38)],
    "giant-toolbox": [(4.15, -.35, 0, -52)],
    "paint-bucket": [(2.05, -1.25, 0, 20), (5.05, -2.55, 0, 200)],
    "spellbooks": [(-2.35, -1.55, 0, 24), (-5.55, 4.45, TOP, 8)],
    "toy-train-car": [(3.35, .85, 0, -22), (4.75, 3.25, TOP, 80)],
    "lantern-cage": [(-1.95, 4.30, TOP, 0), (-4.55, -1.15, 0, 30)],
    "nutcracker": [(-3.15, 4.55, TOP, 12), (2.65, 2.35, 0, -30)],
    "sewing-mannequin": [(.85, 4.30, 0, 14)],
    "rubber-duck": [(-4.55, 4.05, TOP, 30)],
    "wind-up-key": [(4.55, 2.55, TOP, -70)],
    "glass-inkwell": [(-5.15, 4.05, TOP, 10)],
    "spinning-top": [(-1.35, -2.35, 0, 0), (4.70, 1.95, TOP, 0)],
    "magnifying-glass": [(-3.75, 4.05, TOP, 20)],
    "thread-spool": [(-2.95, 4.00, TOP, 0), (-5.95, -1.95, TOP, 0)],
    "brush-jar": [(4.45, 1.65, TOP, 0), (-5.85, -1.25, TOP, 0)],
}


MAP = "workshop"
GROUPS = (floor, shell, machinery, furniture, soft, lights, beams)
PICTURES = {  # camera position, what it looks at, lens in mm
    "hero": dict(eye=(1.5, -6.4, 1.75), at=(-.45, 2.5, 1.95), lens=25, res=(1800, 860), ev=1.05),
    "second": dict(eye=(-1.6, .9, 1.65), at=(-3.9, 4.6, 1.15), lens=30, res=(1120, 800), ev=1.15),
    "boards": dict(eye=(2.4, -4.6, 1.3), at=(2.9, -3.0, 0), lens=45, ev=1.2),
    "beams": dict(eye=(-1.0, -2.0, 3.0), at=(-3.6, 1.2, 4.3), lens=40, ev=1.5),
    "gears": dict(eye=(3.2, 1.6, 2.6), at=(4.2, 4.9, 2.7), lens=40, ev=1.3),
    "window": dict(eye=(-1.2, 2.4, 2.6), at=(-.2, 5.4, 3.3), lens=36, ev=.4),
    "velvet": dict(eye=(-2.6, -2.4, 1.2), at=(-3.6, -.45, .18), lens=48, ev=1.2),
    "paint": dict(eye=(2.7, -3.9, 1.1), at=(1.75, -1.8, .05), lens=45, ev=1.1),
    "shelves": dict(eye=(-4.2, 1.2, 1.3), at=(-6.4, 1.55, 1.05), lens=34, ev=1.9),
    "rug": dict(eye=(1.7, -2.0, 1.2), at=(.65, -.35, 0), lens=48, ev=1.1),
}
