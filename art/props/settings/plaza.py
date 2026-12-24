"""The setting for map 1: a corner of the sunlit Mediterranean village square.

Walls, ground, fountain and planting only. The props are placed on top from their finished models.
"""
import math

from kit import materials as M
from kit import setting, shapes
from kit.bits import aim, scatter_ball
from kit.setting import Foliage, begin, finish_group, matrix, stamp
from kit.shapes import (TAU, V, ball, beam, bolt, box, carve, curve, cyl, group, hoop, lathe, moved, plate, rng,
                        rounded, sheet, smooth2d, tube)

STONE = "#b3a48c"  # world-cobble, warmed by the plaster dust
TRIM = "#cbb894"


# ---------------------------------------------------------------- pieces of a house


def arch(w, h, n=10):
    """An outline with a round top: width w, full height h, standing on y = 0."""
    r = w / 2
    pts = [(-r, 0), (r, 0)]
    for i in range(n + 1):
        a = math.pi * i / n
        pts.append((r * math.cos(a), h - r + r * math.sin(a)))
    return pts


def hole(x, z, w, h, round_top, deep):
    """A cutter for a window or door in a wall that faces -Y."""
    if round_top:
        return plate(arch(w, h), deep * 2, M.plaster(), (x, 0, z), (90, 0, 0), bevel=0)
    return box(w, deep * 2, h, M.plaster(), (x, 0, z + h / 2), bevel=0)


def shutter(x, z, w, h, paint, open_, side):
    """A slatted shutter hinged at x, opening outwards."""
    def make():
        for u in (-1, 1):
            box(.06, .05, h, paint, (w / 2 + u * (w / 2 - .03), 0, h / 2), bevel=.012)
        for v in (.035, .5, .965):
            box(w - .1, .044, .075, paint, (w / 2, 0, h * v), bevel=.01)
        n = max(3, int(h / 2 / .085))
        for half in (0, 1):
            for i in range(n):
                z0 = h * (.035 + half * .465) + .05
                zz = z0 + (h * .465 - .1) * (i + .5) / n
                box(w - .11, .018, .075, paint, (w / 2, 0, zz), (38, 0, 0), bevel=.005)
    g = group(make)
    moved(g, (x, -.05, z), (0, 0, side * open_ if side > 0 else 180 + open_))


def pane(x, z, w, h, warm, round_top=False):
    glassy = M.glow("#e79a42", 1.1) if warm else M.smooth("#3f5872", .08, coat=.6)
    box(w, .02, h, glassy, (x, .17, z + h / 2), bevel=.004)
    wood = M.timber("#8f6b48")
    for u in (-w / 2 + .03, 0, w / 2 - .03):
        box(.055, .06, h, wood, (x + u, .14, z + h / 2), bevel=.012)
    for v in ((.03, h * .52, h - .03) if not round_top else (.03, h * .5)):
        box(w, .055, .055, wood, (x, .14, z + v), bevel=.012)


def window(x, z, w, h, paint, warm=False, flowers=None, open_=14, round_top=False):
    pane(x, z, w, h, warm, round_top)
    trim = M.stone(TRIM, .82, chips=.6)
    box(w + .34, .30, .11, trim, (x, -.05, z - .055), bevel=.03, wonk=.05)
    if not round_top:
        box(w + .30, .14, .17, trim, (x, .0, z + h + .085), bevel=.03, wonk=.05)
    for s in (-1, 1):
        shutter(x + s * (w / 2 + .03), z + .01, w * .52, h - .02, paint, open_, s)
    if flowers:
        box(w * .96, .24, .20, M.terracotta(dust=.8), (x, -.24, z + .06), bevel=.03)
        planting(x, -.25, z + .17, w * .46, flowers)


def planting(x, y, z, half, colour, n=7):
    lf = M.leafy("#7f9f42", vein=.10)
    heart = M.smooth("#f3c14a", .6)
    pet = [M.leafy(c, tip="#ffd9c8", rough=.55, vein=.07) for c in colour]
    for i in range(n):
        cx = x + half * (2 * (i + .5) / n - 1)
        for d in scatter_ball(26, i):
            if d.z < -.35:
                continue
            p = V(cx + d.x * .13, y + d.y * .13, z + .05 + d.z * .13)
            GREEN.leaf(lf, .10, .075, p, aim((d + V(0, 0, -.1)).normalized(), rng().uniform(-40, 40)), curl=.2)
        for d in scatter_ball(11, i * 2.):
            if d.z < -.2 or d.y > .5:
                continue
            p = V(cx + d.x * .17, y + d.y * .18, z + .07 + d.z * .17)
            GREEN.flower(p, (d.x, d.y, d.z + .3), .058 * rng().uniform(.85, 1.2), pet[rng().randrange(len(pet))], heart)


def door(x, w, h, paint, steps=1):
    """A planked, round-topped door with stone blocks around it."""
    dark = M.iron()
    n = 5
    r = w / 2
    for i in range(n):
        u = (i - (n - 1) / 2) * w / n
        top = h - r + math.sqrt(max(0, r * r - u * u)) - .02
        box(w / n * .97, .08, top, paint, (x + u, .16, top / 2), bevel=.014)
    for z in (h * .22, h * .62):
        box(w * .92, .05, .085, dark, (x, .10, z), bevel=.016)
        for i in range(n):
            bolt((x + (i - (n - 1) / 2) * w / n, .075, z), dark, .02, (90, 0, 0))
    hoop(.075, .014, M.brass(), (x + w * .28, .07, h * .44), (90, 0, 0), n=18, seg=8)
    cyl(.045, .04, M.brass(), (x + w * .28, .11, h * .44 + .075), (90, 0, 0), bevel=.01, seg=14)
    trim = M.stone(TRIM, .82, chips=.6)
    k = 7
    for i in range(k):  # the round top
        a = math.pi * (i + .5) / k
        box((r + .11) * math.pi / k * .97, .20, .22, trim, (x + math.cos(a) * (r + .10), -.02, h - r + math.sin(a) * (r + .10)),
            (0, 90 - math.degrees(a), 0), bevel=.028, wonk=.04)
    m = 4
    for s in (-1, 1):
        for i in range(m):
            zh = (h - r) / m
            box(.24 if i % 2 else .32, .20, zh * .97, trim, (x + s * (r + (.12 if i % 2 else .16)), -.02, zh * (i + .5)),
                bevel=.028, wonk=.04)
    for i in range(steps):
        d = .36 * (steps - i)
        box(w + .5 + .25 * (steps - i), d + .1, .13, trim, (x, -d / 2 - .02, .065 + .13 * i), bevel=.03, wonk=.06)


def tiles(w, length, z, y, pitch, seed_mat=None):
    """A roof slope of barrel tiles. It starts at the eave (y, z) and rises towards +Y."""
    clay = [M.terracotta("#bf7450", dust=.55, moss=.25), M.terracotta("#c98660", dust=.7)]
    cols = int(w / .27)
    rows = int(length / .36) + 1
    sp = w / cols

    def one(mat, up):
        def f(u, v):
            a = math.pi * (u * 1.0)
            r = .118 - .016 * v if up else .112
            return (-math.cos(a) * r, v * .44, (math.sin(a) if up else -math.sin(a)) * r * .92)
        return sheet(7, 2, f, .026, mat, soft=0)
    slope = matrix((0, y, z), (pitch, 0, 0))
    for k, mat in enumerate(clay):
        for up in (0, 1):
            places = []
            for c in range(cols + (1 if up else 0)):
                for r in range(rows):
                    if (c * 7 + r * 5 + up) % 3 == 0 and k == 0 or (c * 7 + r * 5 + up) % 3 != 0 and k == 1:
                        continue
                    q = rng()
                    x = -w / 2 + sp * (c + (0 if up else .5))
                    places.append(slope @ matrix((x + q.uniform(-.008, .008), r * .36 + q.uniform(-.02, .02), (.085 if up else .07) + q.uniform(0, .008)),
                                                (2.2 + q.uniform(-1, 1), 0, q.uniform(-2, 2))))
            if places:
                stamp([one(mat, up)], places)
    box(w - .02, length + .02, .07, M.timber("#8f6b48"), matrix=slope @ matrix((0, length / 2, -.03)), bevel=.01)
    n = int(w / .55)
    for i in range(n):  # rafter ends under the eave
        box(.09, .5, .11, M.timber("#8f6b48"), matrix=slope @ matrix((-w / 2 + .15 + (w - .3) * i / max(1, n - 1), .16, -.11)), bevel=.02)


def lantern(x, z, reach=.42):
    br = M.brass(tarnish=.6)
    ir = M.iron()
    box(.09, .05, .30, ir, (x, -.02, z + .05), bevel=.015)
    tube(curve([(x, -.04, z + .16), (x, -reach * .55, z + .30), (x, -reach, z + .21)], 6), .017, ir, seg=8)
    tube(curve([(x, -.04, z - .04), (x, -reach * .35, z + .02), (x, -reach * .5, z + .25)], 5), .012, ir, seg=8)

    def make():
        lathe(curve([(0, .27), (.03, .27), (.04, .235), (.12, .20), (.135, .17), (0, .17)], 2), br, seg=6)
        lathe(rounded([(0, -.16), (.10, -.16, .01), (.115, -.13, .01), (0, -.13)]), br, seg=6)
        ball(.03, br, (0, 0, -.18), sub=1)
        for i in range(6):
            a = TAU * (i + .5) / 6
            beam((math.cos(a) * .105, math.sin(a) * .105, -.13), (math.cos(a) * .118, math.sin(a) * .118, .17), .016, .016, br, bevel=.004)
        lathe([(0, -.125), (.088, -.125), (.10, .16), (0, .16)], M.glow("#ffae4a", 5.0), seg=6)
    moved(group(make), (x, -reach, z - .08))
    GLOWS.append((x, -reach, z - .08))


GLOWS = []
GREEN = Foliage()


def awning(x, z, w, reach, drop, stripe, base="cream", sw=.19):
    """Striped canvas on iron arms, sagging between them, with a scalloped front edge."""
    n = max(2, round(w / 1.0))
    cloth = M.canvas(base, stripe=stripe, stripe_width=sw)
    scal = round(w / (sw * 2)) * 2

    def f(u, v):
        xx = x - w / 2 + w * u
        sag = math.sin(math.pi * ((u * n) % 1.0)) * .05
        if v < .82:
            t = v / .82
            return (xx, -.03 - reach * t, z - drop * t - sag * math.sin(math.pi * t * .9) - .05 * math.sin(math.pi * t))
        t = (v - .82) / .18
        lip = .10 + .10 * abs(math.sin(math.pi * u * scal))
        return (xx, -.03 - reach - .015 * math.sin(t * 3 + u * 9), z - drop - lip * t)
    ob = sheet(scal * 6, 14, f, .016, cloth, soft=0)
    at = ob.data.attributes["gco"].data
    for i, v in enumerate(ob.data.vertices):
        at[i].vector = (v.co.x - (x - w / 2), 0, v.co.y + v.co.z)
    ir = M.iron()
    tube([(x - w / 2, -reach, z - drop - .02), (x + w / 2, -reach, z - drop - .02)], .02, ir, seg=8)
    for i in range(n + 1):
        xx = x - w / 2 + .04 + (w - .08) * i / n
        tube([(xx, -.02, z - .03), (xx, -.05 - reach * .5, z - drop * .5 - .13), (xx, -reach, z - drop - .02)], .015, ir, seg=6)
    for s in (0, 1):
        xx = x - w / 2 + .04 + (w - .08) * s
        tube(curve([(xx, -.02, z - drop - .75), (xx, -reach * .55, z - drop - .5), (xx, -reach * .95, z - drop - .04)], 5), .016, ir, seg=6)


def house(w, d, h, colour, openings, loc, yaw, roof=True, slope=2.2, pitch=24, bricks=()):
    """A plastered house whose front faces -Y before it is turned. `openings` cut the wall."""
    def make():
        lean = .035
        wall = box(w, d, h, M.plaster(colour), (0, d / 2, h / 2), bevel=.10, seg=3, cuts=(max(3, int(w)), 2, max(3, int(h))),
                   bend=lambda v: V(v.x * (1 - lean * (v.z / h + .5)) + .02 * math.sin(v.z * 2.1 + v.x), v.y - .025 * math.sin(v.x * 1.7 + v.z * 1.3),
                                    v.z))
        cut = [hole(*o) for o in openings]
        if cut:
            carve(wall, cut)
        block = M.stone(STONE, .84, chips=.9)
        x = -w / 2 - .02
        while x < w / 2 - .1:  # stone foot, broken by the doors
            bw = min(rng().uniform(.34, .62), w / 2 + .02 - x)
            mid = x + bw / 2
            if not any(o[1] < .3 and abs(mid - o[0]) < o[2] / 2 + bw / 2 + .16 for o in openings):
                bh = rng().uniform(.30, .44)
                box(bw * .97, .16, bh, block, (mid, .02, bh / 2 - .02), bevel=.045, seg=3, wonk=.10)
            x += bw
        for s in (-1, 1):  # corner stones
            z = .4
            i = 0
            while z < h - .35:
                bh = rng().uniform(.24, .32)
                bw = .44 if i % 2 else .28
                if rng().random() < .82:
                    k = 1 - lean * (z / h)
                    box(bw, .12, bh * .96, block, (s * (w / 2 * k - bw / 2 + .035), .025, z + bh / 2), bevel=.04, seg=3, wonk=.09)
                    box(.12, bw * 1.0, bh * .96, block, (s * (w / 2 * k - .02), bw / 2 - .02, z + bh / 2), bevel=.04, seg=3, wonk=.09)
                z += bh
                i += 1
        for bx, bz in bricks:  # plaster fallen away
            br = M.terracotta("#b9785a", dust=.9)
            for r in range(5):
                m = (3, 4, 5, 4, 2)[r]
                for c in range(m):
                    box(.215, .06, .072, br, (bx + (c - (m - 1) / 2 + (r % 2) * .5) * .235, .0, bz + r * .088), bevel=.012, wonk=.08)
        if roof:
            eave = .42
            tiles(w + .5, slope, h - .02, -eave, pitch)
            box(w + .06, .16, .16, M.timber("#8f6b48"), (0, .02, h - .10), bevel=.02)
    return make


# ---------------------------------------------------------------- the square


FOUNTAIN = (0.6, 0.4)


def ground():
    begin("ground")
    st = M.stone("#b39c7d", .74, chips=.6)
    st2 = M.stone("#a08c74", .72, chips=.7)
    cx, cy = FOUNTAIN
    r = 1.78
    places = {}
    while r < 16:
        rw = rng().uniform(.25, .31)
        n = max(12, int(TAU * r / rng().uniform(.31, .38)))
        a0 = rng().uniform(0, TAU)
        for i in range(n):
            a = a0 + TAU * i / n + rng().uniform(-.01, .01) / r
            x, y = cx + math.cos(a) * (r + rw / 2), cy + math.sin(a) * (r + rw / 2)
            if not (-8.6 < x < 8.3 and -9.5 < y < 6.6):
                continue
            L = TAU * r / n
            key = (rng().randrange(5), rng().random() < .3)
            q = rng()
            places.setdefault(key, []).append(matrix((x, y, -.10 + q.uniform(-.009, .007)), (q.uniform(-1.4, 1.4), q.uniform(-1.4, 1.4), math.degrees(a) + q.uniform(-3, 3)),
                                                     (rw * .96, L * .96, 1)))
        r += rw
    for (k, alt), ps in places.items():
        def dome(v):
            e = max(abs(v.x), abs(v.y)) * 2
            return V(v.x, v.y, v.z + (.012 * (1 - e * e) if v.z > 0 else 0))
        b = box(1, 1, .22, st2 if alt else st, bevel=.085, seg=3, wonk=.14, bend=dome, grain="z")
        for v in b.data.vertices:  # corners rounded in plan
            v.co.x *= 1 - .10 * abs(v.co.y * 2) ** 3
            v.co.y *= 1 - .10 * abs(v.co.x * 2) ** 3
        stamp([b], ps)
    box(17.2, 16.4, .2, M.smooth("#6f6250", .95, bump=2.0), (-.1, -1.4, -.122), bevel=.05)
    # Grass and small weeds between the stones, near the walls
    lf = [M.leafy("#7c9440", vein=.08), M.leafy("#8fa04a", vein=.08)]
    for i in range(54):
        side = rng().random()
        if side < .45:
            x, y = rng().uniform(-7.6, 7), 5.35 + rng().uniform(-.12, .12)
        elif side < .75:
            x, y = 6.85 + rng().uniform(-.1, .1), rng().uniform(-6, 5)
        else:
            a = rng().uniform(0, TAU)
            x, y = cx + math.cos(a) * 1.80, cy + math.sin(a) * 1.80
        for k in range(7):
            a = rng().uniform(0, 360)
            GREEN.leaf(lf[k % 2], rng().uniform(.10, .20), .035, (x + rng().uniform(-.06, .06), y + rng().uniform(-.06, .06), -.01), (rng().uniform(45, 80), 0, a), curl=.3)
    GREEN.write()
    return finish_group("ground", .9)


def fountain():
    begin("fountain")
    st = M.stone("#c2b394", .72, moss=.55, chips=.8)
    dark = M.stone("#ab9c80", .7, moss=.7, chips=.8)
    cx, cy = FOUNTAIN

    def make():
        lathe(rounded([(0, 0), (1.78, 0, .03), (1.78, .13, .04), (1.56, .16, .03), (0, .16)]), dark, seg=64, wobble=.01)
        # Basin wall: big carved blocks
        n = 16
        for i in range(n):
            a = TAU * i / n

            def curve_(v, a=a):
                t = v.y / 1.42
                rr = 1.42 + v.x
                return V(math.cos(a + t) * rr, math.sin(a + t) * rr, v.z)
            box(.20, TAU * 1.42 / n * .985, .44, st, bevel=.03, seg=3, cuts=(0, 4, 0), wonk=.02, bend=lambda v, f=curve_: f(V(v.x, v.y, v.z + .36)))
            box(.36, TAU * 1.42 / n * .985, .13, st, bevel=.045, seg=3, cuts=(0, 4, 0), wonk=.03, bend=lambda v, f=curve_: f(V(v.x, v.y, v.z + .625)))
            if i % 2 == 0:
                b = TAU * (i + .5) / n
                box(.10, .20, .42, dark, (math.cos(b) * 1.545, math.sin(b) * 1.545, .35), (0, 0, math.degrees(b)), bevel=.035, seg=3)
        lathe(rounded([(0, .2), (1.36, .2), (1.36, .22), (0, .22)]), M.smooth("#5d8f93", .3), seg=48)
        # Pedestal, bowl and finial
        lathe(curve([(0, .16), (.40, .16), (.42, .34), (.30, .46), (.22, .66), (.19, .92), (.25, 1.10), (.36, 1.18), (.18, 1.22), (0, 1.22)], 4), st, seg=40)
        lathe(curve([(0, 1.18), (.22, 1.20), (.58, 1.34), (.80, 1.52), (.86, 1.60), (.80, 1.63), (.70, 1.56), (.40, 1.46), (0, 1.44)], 4), st, seg=56,
              flute=None, wobble=.006)
        for i in range(14):
            a = TAU * i / 14
            ball(.13, st, (math.cos(a) * .60, math.sin(a) * .60, 1.35), (0, 0, math.degrees(a)), scale=(.9, 1.0, .9), sub=2)
        lathe(curve([(0, 1.44), (.16, 1.46), (.12, 1.66), (.09, 1.84), (.15, 1.96), (.24, 2.02), (.12, 2.06), (0, 2.06)], 4), st, seg=30)
        lathe(curve([(0, 2.02), (.12, 2.04), (.20, 2.14), (.17, 2.28), (.08, 2.38), (.05, 2.44), (.07, 2.50), (0, 2.56)], 4), dark, seg=26)
        for i in range(4):
            a = TAU * (i + .5) / 4
            c, s = math.cos(a), math.sin(a)
            tube(curve([(c * .10, s * .10, 1.86), (c * .22, s * .22, 1.90), (c * .30, s * .30, 1.86)], 4), .03, M.brass(), seg=10)
    moved(group(make), (cx, cy, 0))
    return finish_group("fountain", 1.5)


def water():
    """Water surfaces and streams. The game draws these with its own water shader."""
    begin("water")
    still, falling = M.glass("#8fcfd0", .03), M.glass("#eefaf8", .10)
    cx, cy = FOUNTAIN

    def ripple(v):
        r = math.hypot(v.x, v.y)
        k = sum(.010 * math.sin(26 * math.hypot(v.x - math.cos(a) * .98, v.y - math.sin(a) * .98)) * math.exp(-2.2 * math.hypot(v.x - math.cos(a) * .98, v.y - math.sin(a) * .98))
                for a in (TAU * (i + .5) / 4 for i in range(4)))
        return V(v.x, v.y, v.z + k + .003 * math.sin(v.x * 9 + v.y * 7) + .003 * math.sin(v.x * 5 - v.y * 11) * (r < 1.3))
    lathe([(0, .56)] + [(1.34 * (i + 1) / 40, .56) for i in range(40)], still, seg=96, bend=ripple)
    lathe([(0, 1.585)] + [(.77 * (i + 1) / 16, 1.585) for i in range(16)], still, seg=64)
    for i in range(4):
        a = TAU * (i + .5) / 4
        c, s = math.cos(a), math.sin(a)
        pts = []
        for k in range(12):  # from the spouts into the bowl
            t = k / 11
            rr = .30 + .20 * t
            pts.append((c * rr, s * rr, 1.86 - .285 * t * t))
        tube(pts, .018, falling, seg=8, radii=[1 + .5 * math.sin(k * 1.9) * .25 for k in range(12)])
    for i in range(8):  # over the lip into the basin
        a = TAU * (i + .25) / 8
        c, s = math.cos(a), math.sin(a)
        pts = [(c * (.80 + .20 * min(1, t * 1.8) - .02), s * (.80 + .20 * min(1, t * 1.8) - .02), 1.60 + .03 * math.sin(t * math.pi) * (t < .3) - 1.05 * max(0, t - .08) ** 1.7 * 1.1)
               for t in (k / 13 for k in range(14))]
        tube(pts, .024, falling, seg=8, flat=1.0, radii=[.8 + .35 * math.sin(k * 1.7 + i) * .4 + .03 * k for k in range(14)])
    moved(list(shapes._current.parts), (cx, cy, 0))
    return finish_group("water", 1.0)


TEAL, OLIVE, BLUE = "#3f8f88", "#7d8a55", "#5f86a0"


def houses():
    begin("houses")
    teal, olive, blue = M.painted(TEAL, chips=.28), M.painted(OLIVE, chips=.28), M.painted(BLUE, chips=.28)
    red = M.painted("#a8543c", chips=.3)

    # The tavern, straight ahead
    op = [(-1.35, .0, 1.15, 2.25, True, .28), (.95, .95, 1.35, 1.15, False, .24), (-1.35, 3.1, .85, 1.15, False, .24), (.95, 3.1, .85, 1.15, False, .24)]

    def tavern():
        house(5.2, 3.2, 4.9, "#ead7b4", op, None, None, bricks=((2.05, 2.55), (-2.2, 2.75)))()
        door(-1.35, 1.15, 2.25, teal, 1)
        window(.95, .95, 1.35, 1.15, teal, warm=True, open_=10)
        window(-1.35, 3.1, .85, 1.15, teal, flowers=("#d8344a", "#ee6f86"), open_=16)
        window(.95, 3.1, .85, 1.15, teal, flowers=("#ee6f86", "#f2a0a6"), open_=11)
        awning(.95, 2.75, 2.3, 1.25, .50, "#b9473a")
        lantern(-2.28, 2.35)
        lantern(-.42, 2.35)
        # Hanging sign
        ir = M.iron()
        tube([(2.42, -.02, 2.95), (2.42, -.80, 2.95)], .02, ir, seg=8)
        for y in (-.25, -.65):
            tube([(2.42, y, 2.94), (2.42, y, 2.78)], .008, ir, seg=6)
        plate(smooth2d([(-.30, -.20), (.30, -.20), (.33, 0), (.30, .20), (0, .26), (-.30, .20), (-.33, 0)], 4), .05, M.painted(TEAL, chips=.3),
              (2.42, -.45, 2.52), (90, 0, 90), bevel=.012)
        lathe(curve([(0, -.10), (.06, -.10), (.09, -.02), (.05, .07), (.03, .12), (.045, .14), (0, .14)], 3), M.brass(), (2.385, -.45, 2.52), seg=16)
        GREEN.write()
    moved(group(tavern), (-1.4, 5.5, 0))

    # Passage with an arch, and steps going up behind it
    def passage():
        wall = box(2.3, .55, 3.6, M.plaster("#dcc49c"), (0, .28, 1.8), bevel=.06, seg=3, cuts=(3, 0, 4))
        carve(wall, [plate(arch(1.5, 2.55, 14), 2, M.plaster(), (0, 0, -.02), (90, 0, 0), bevel=0)])
        trim = M.stone(TRIM, .82, chips=.6)
        k = 9
        for i in range(k):
            a = math.pi * (i + .5) / k
            box((.75 + .13) * math.pi / k * .97, .66, .26, trim, (math.cos(a) * .87, .28, 1.80 + math.sin(a) * .87), (0, 90 - math.degrees(a), 0), bevel=.03, wonk=.04)
        for s in (-1, 1):
            for i in range(5):
                box(.26 if i % 2 else .34, .66, .35, trim, (s * (.75 + (.12 if i % 2 else .16)), .28, .36 * (i + .5)), bevel=.03, wonk=.04)
        tiles(2.5, .62, 3.55, -.06, 18)
        for i in range(7):
            box(2.2, .5, .17, M.stone(STONE, .8), (0, 1.0 + i * .42, .085 + i * .17), bevel=.03, wonk=.05)
        box(.4, 4.2, 4.2, M.plaster("#d9c39c"), (-1.3, 2.4, 2.1), bevel=.05, cuts=(0, 4, 4))
        box(.4, 4.2, 4.2, M.plaster("#e3cfa9"), (1.3, 2.4, 2.1), bevel=.05, cuts=(0, 4, 4))
    moved(group(passage), (2.35, 5.6, 0))

    # Ochre house on the corner
    op = [(-.75, .0, 1.05, 2.1, True, .28), (.95, 1.0, .8, 1.05, False, .24), (-.75, 3.15, .95, 1.85, True, .26), (1.0, 3.45, .8, 1.1, False, .24)]

    def corner():
        house(4.2, 3.4, 5.9, "#dfae74", op, None, None, bricks=((-1.55, 1.7),))()
        door(-.75, 1.05, 2.1, olive, 1)
        window(.95, 1.0, .8, 1.05, olive, open_=15)
        window(1.0, 3.45, .8, 1.1, olive, flowers=("#f2a0a6", "#fbe3b0"), open_=12)
        window(-.75, 3.15, .95, 1.85, olive, round_top=True, open_=18)
        # Balcony with an iron rail
        trim = M.stone(TRIM, .82, chips=.6)
        box(2.0, .85, .15, trim, (-.75, -.42, 3.02), bevel=.035, wonk=.04)
        for s in (-1, 1):
            box(.16, .5, .28, trim, (-.75 + s * .7, -.24, 2.80), bevel=.04, taper=(1, 1.4))
        ir = M.iron()
        rail = [(-1.70, -.02, 3.95), (-1.70, -.79, 3.95), (.20, -.79, 3.95), (.20, -.02, 3.95)]
        tube(rail, .024, ir, seg=8)
        tube([(x, y, 3.16) for x, y, _ in rail], .016, ir, seg=8)
        for i in range(15):
            x = -1.70 + 1.9 * i / 14
            tube([(x, -.79, 3.10), (x, -.79, 3.95)], .011, ir, seg=6)
            if i % 2:
                hoop(.055, .009, ir, (x, -.79, 3.55), (90, 0, 0), n=12, seg=6)
        for y in (-.25, -.52):
            for x in (-1.70, .20):
                tube([(x, y, 3.10), (x, y, 3.95)], .011, ir, seg=6)
        lantern(.22, 2.45)
        GREEN.write()
    moved(group(corner), (5.55, 5.35, 0))

    # The baker's house along the right side
    op = [(-1.9, .95, .85, 1.1, False, .24), (.2, .0, 1.1, 2.2, True, .28), (2.1, .95, 1.0, 1.1, False, .24), (-1.9, 3.0, .85, 1.1, False, .24), (.2, 3.0, .85, 1.1, False, .24),
          (2.2, 3.0, .85, 1.1, False, .24)]

    def baker():
        house(6.6, 3.0, 4.6, "#e3c7a4", op, None, None, bricks=((1.15, 2.55),))()
        door(.2, 1.1, 2.2, red, 1)
        window(-1.9, .95, .85, 1.1, blue, open_=15)
        window(2.1, .95, 1.0, 1.1, blue, warm=True, open_=10)
        for x, f in ((-1.9, ("#f2a0a6", "#d8344a")), (.2, None), (2.2, ("#fbe3b0", "#ee6f86"))):
            window(x, 3.0, .85, 1.1, blue, flowers=f, open_=13)
        awning(2.1, 2.70, 2.1, 1.15, .45, "#6f8a5c")
        lantern(-.72, 2.35)
        lantern(3.05, 2.45)
        GREEN.write()
    moved(group(baker), (7.0, .55, 0), (0, 0, -90))
    return finish_group("houses", 2.0)


def wall_and_view():
    """The low wall on the open side, and hazy hills, sea and rooftops beyond it."""
    begin("terrace")
    st = M.stone(STONE, .84, chips=.9, moss=.25)
    cap = M.stone(TRIM, .82, chips=.6)
    y = -9.0
    while y < 5.6:  # low wall along the left side
        z = 0
        for r in range(3):
            L = rng().uniform(.42, .7)
            box(.42, L * .97, .27, st, (-8.25, y + L / 2 + (r % 2) * .15, z + .13), bevel=.05, seg=3, wonk=.09)
            z += .27
        y += .56
    for i in range(12):
        box(.60, 1.20, .13, cap, (-8.25, -8.4 + i * 1.22, .87), bevel=.04, seg=3, wonk=.05)
    x = -8.2
    while x < -4.1:  # and along the back
        for r in range(3):
            L = rng().uniform(.42, .7)
            box(L * .97, .42, .27, st, (x + L / 2 + (r % 2) * .15, 6.0, r * .27 + .13), bevel=.05, seg=3, wonk=.09)
        x += .56
    for i in range(4):
        box(1.12, .60, .13, cap, (-7.7 + i * 1.12, 6.0, .87), bevel=.04, seg=3, wonk=.05)
    return finish_group("terrace", 1.6)


def greens():
    begin("greens")
    # Bougainvillea climbing the tavern corner and over the arch
    lf = M.leafy("#6f9440", vein=.10)
    pink = [M.leafy(c, tip="#ffb9d2", rough=.6, vein=.05) for c in ("#d83a86", "#e65a9c", "#c42e78")]
    bark = M.timber("#7d5c40")
    path = curve([(1.20, 5.40, 0), (1.28, 5.34, .9), (1.12, 5.36, 1.9), (1.30, 5.36, 2.9), (1.7, 5.38, 3.55), (2.6, 5.42, 3.80), (3.3, 5.45, 3.70)], 8)
    tube([tuple(p) if hasattr(p, "__len__") else p for p in path], .045, bark, seg=8, radii=[1.3 - .8 * i / len(path) for i in range(len(path))])
    q = rng()
    for i, p in enumerate(path):
        t = i / len(path)
        if t < .22:
            continue
        n = int(6 + 22 * t)
        R = .14 + .30 * t
        for k in range(n):
            d = V(q.gauss(0, 1), -abs(q.gauss(0, .8)) - .1, q.gauss(0, 1)).normalized()
            c = V(*p) + V(d.x * R * q.uniform(.4, 1), d.y * R * .75 * q.uniform(.4, 1), d.z * R * q.uniform(.4, 1) - .10 * t)
            GREEN.leaf(lf, .13 * q.uniform(.8, 1.2), .085, c, aim((d + V(0, -.2, -.25)).normalized(), q.uniform(-50, 50)), curl=.3)
            if q.random() < .75:
                o = c + d * .06
                rot = aim((d + V(0, -.3, .1)).normalized(), q.uniform(-60, 60))
                m = pink[q.randrange(3)]
                for j in range(3):
                    GREEN.leaf(m, .078, .070, o, (rot[0] + q.uniform(-35, 35), rot[1] + j * 120, rot[2] + q.uniform(-35, 35)), curl=.15, fold=.3)
    # Terracotta pots with herbs and flowers against the walls
    clay = M.terracotta(moss=.35)
    soil = M.smooth("#5b3a28", .95, bump=2.0)
    heart = M.smooth("#f3c14a", .6)
    for (x, y, s, kind) in [(-4.35, 5.15, 1.15, 0), (-.05, 5.12, .8, 1), (3.62, 5.0, 1.0, 2), (3.95, 5.1, .7, 1), (6.75, 2.35, 1.1, 0), (6.6, 1.75, .75, 2),
                            (6.72, -1.55, 1.0, 1)]:
        lathe(rounded([(0, 0), (.20 * s, 0, .02), (.27 * s, .36 * s, .01), (.31 * s, .36 * s, .015), (.31 * s, .44 * s, .015), (.25 * s, .44 * s), (.25 * s, .38 * s), (0, .38 * s)]),
              clay, (x, y, 0), seg=28, wobble=.02)
        cyl(.25 * s, .02, soil, (x, y, .38 * s), seg=20, bevel=.004)
        green = ("#7f9f42", "#93a855", "#6f9440")[kind]
        lm = M.leafy(green, vein=.10)
        for d in scatter_ball(85, x):
            if d.z < -.25:
                continue
            R = .34 * s
            p = V(x + d.x * R, y + d.y * R, .62 * s + d.z * R * .9)
            GREEN.leaf(lm, .15 * s, .085 * s, p, aim((d + V(0, 0, .15)).normalized(), q.uniform(-40, 40)), curl=.25)
        ball(.26 * s, M.leafy("#5d7a34", tip="#5d7a34"), (x, y, .60 * s), sub=2)
        if kind != 1:
            pet = [M.leafy(c, tip="#fff0d8", rough=.55, vein=.07) for c in (("#d8344a", "#ee6f86") if kind == 0 else ("#f6c445", "#f7e3b2"))]
            for d in scatter_ball(46, y):
                if d.z < -.1:
                    continue
                p = V(x + d.x * .43 * s, y + d.y * .43 * s, .64 * s + d.z * .40 * s)
                GREEN.flower(p, (d.x, d.y, d.z + .3), .07 * s * q.uniform(.85, 1.2), pet[q.randrange(2)], heart)
    # Cypress trees behind the wall
    for x, y, h, R in ((-6.9, 8.2, 6.6, .82), (-5.4, 9.6, 7.6, .9), (-9.6, 3.4, 5.6, .74)):
        cm = [M.leafy("#4f7038", tip="#8aa04c", vein=.10), M.leafy("#5e7d3c", tip="#9aac54", vein=.10)]
        tube([(x, y, -1), (x, y, 1.4)], .13, bark, seg=8)
        lathe(curve([(0, .3), (R * .5, .5), (R * .78, h * .3), (R * .58, h * .62), (R * .2, h * .9), (0, h * .98)], 5), M.leafy("#3f5a2e", tip="#3f5a2e"), (x, y, 0), seg=18, wobble=.10)
        n = 620
        for i in range(n):
            t = (i + .5) / n
            a = i * 2.399963
            rr = R * (math.sin(min(1, t * 2.6 + .12) * math.pi / 2)) * (1 - t) ** .62 * 1.05
            p = V(x + math.cos(a) * rr, y + math.sin(a) * rr, .35 + t * h * .97)
            GREEN.leaf(cm[i % 2], .34 * q.uniform(.8, 1.2), .15, p, aim(V(math.cos(a) * .42, math.sin(a) * .42, 1).normalized(), q.uniform(-30, 30)), curl=-.1)
    GREEN.write()
    return finish_group("greens", 1.0, foot=.5)


def distance():
    """Far village, hills and sea, already faded towards the haze colour."""
    begin("distance")
    def fade(c, k):
        a = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
        b = (0xe4, 0xd3, 0xbd)
        return "#%02x%02x%02x" % tuple(round(x + (y - x) * k) for x, y in zip(a, b))
    q = rng()
    wallc = [M.smooth(fade(c, .42), .95, gradient=0) for c in ("#ead7b4", "#dfae74", "#e3c7a4", "#d9b89a")]
    roofc = M.smooth(fade("#bf7450", .35), .95, gradient=0)
    dark = M.smooth(fade("#6c6a70", .35), .9, gradient=0)
    for i in range(26):
        x = -34 + i * 1.75 + q.uniform(-.8, .8)
        y = 24 + q.uniform(-3, 9)
        w, d, h = q.uniform(2.6, 4), 3, q.uniform(2.6, 5.4)
        z = -5 + (y - 20) * .30
        box(w, d, h, wallc[q.randrange(4)], (x, y, z + h / 2), bevel=.05)
        plate([(-w / 2 - .2, 0), (w / 2 + .2, 0), (0, w * .22)], d + .4, roofc, (x, y, z + h), (90, 0, 0), bevel=.03)
        for u in (-.25, .25):
            for v in (.3, .68):
                box(.42, .1, .62, dark, (x + u * w, y - d / 2 - .02, z + h * v), bevel=.01)
    # Bell tower
    box(2.4, 2.4, 10, wallc[0], (-12.5, 27, 2.0), bevel=.05)
    box(2.8, 2.8, .4, wallc[2], (-12.5, 27, 7.1), bevel=.05)
    box(2.1, 2.1, 2.2, wallc[0], (-12.5, 27, 8.4), bevel=.05)
    plate(arch(.9, 1.6), 2.3, dark, (-12.5, 27, 7.5), (90, 0, 0), bevel=.01)
    lathe([(0, 9.4), (1.7, 9.4), (0, 11.4)], roofc, (-12.5, 27, 0), (0, 0, 0), seg=4)
    for k, (yy, base, amp, col) in enumerate(((46, -1.5, 3.2, fade("#8b9560", .45)), (70, 0.5, 5.5, fade("#7f8f80", .62)), (105, 3, 9, fade("#8296ac", .66)))):
        m = M.smooth(col, .95, gradient=0)
        def f(u, v, yy=yy, base=base, amp=amp, k=k):
            x = -110 + 220 * u
            h = base + amp * (.5 + .5 * math.sin(x * .045 + k * 2.1)) + amp * .35 * math.sin(x * .11 + k) + amp * .1 * math.sin(x * .37 + k)
            return (x, yy + 12 * v, -8 + (h + 8) * math.sin(v * math.pi / 2))
        sheet(90, 6, f, .1, m, soft=0)
    box(260, 200, .5, M.smooth("#8fb0b4", .35, gradient=0, bump=0), (0, 106, -6.2), bevel=.05)  # the sea
    return finish_group("distance", 6.0)


# ---------------------------------------------------------------- the picture

PLACES = {  # prop: (x, y, z, yaw), in metres and degrees
    "market-cart": [(-4.35, .55, 0, 208)],
    "wine-barrel": [(-4.85, 5.10, 0, 12), (-5.92, 5.25, 0, -20)],
    "awning-pole": [(-6.65, 2.35, 0, 0)],
    "fountain-planter": [(3.25, 3.75, 0, 10)],
    "hay-bale": [(5.75, -4.15, 0, -72)],
    "oak-table": [(-.55, 3.55, 0, 4)],
    "amphora": [(6.35, 4.55, 0, 20), (5.85, 4.80, 0, 150), (-7.55, 4.6, 0, 60)],
    "bread-crate": [(6.10, -1.15, 0, -84), (6.15, -1.95, 0, -95), (6.12, -1.55, .37, -80)],
    "laundry-basket": [(1.15, 4.70, 0, 30)],
    "citrus-tree": [(6.30, 1.35, 0, 0), (-3.55, 4.75, 0, 80)],
    "tavern-chair": [(-1.35, 2.55, 0, 168), (.35, 2.62, 0, 196), (-6.05, 1.2, 0, 150)],
    "copper-washbasin": [(-2.05, -.70, 0, 15)],
    "cheese-wheel": [(-.85, 3.62, .78, 0)],
    "rustic-bread": [(-.15, 3.48, .78, 24)],
    "hand-bell": [(-1.25, 3.42, .78, 0)],
    "olive-oil-bottle": [(-.48, 3.80, .78, 0)],
    "painted-plate": [(.25, 3.78, .78, -8)],
    "watering-can": [(2.45, 2.75, 0, 215)],
    "roof-tiles": [(5.35, 4.55, 0, 12)],
}


def light(scene):
    """The Active Hunt sun. On this map it comes from the open, seaward side."""
    return setting.light(scene, azimuth=-68, clouds=(0.35, 0.2, 0.0))


MAP = "village"
GROUPS = (ground, fountain, houses, wall_and_view, greens, distance, water)
PICTURES = {  # camera position, what it looks at, lens in mm
    "hero": dict(eye=(-2.6, -8.8, 1.9), at=(.9, 2.5, 1.95), lens=24, res=(1800, 860)),
    "second": dict(eye=(2.9, -1.9, 1.55), at=(-2.4, 4.6, 1.2), lens=30, res=(1120, 800)),
    "cobbles": dict(eye=(-2.4, -4.6, 1.5), at=(-1.7, -3.0, 0), lens=45),
    "plaster": dict(eye=(-3.9, 3.0, 2.95), at=(-3.5, 5.5, 2.85), lens=55),
    "roof": dict(eye=(-3.4, 2.0, 6.3), at=(-2.3, 5.9, 5.3), lens=60),
    "shutters": dict(eye=(-3.4, 2.6, 3.7), at=(-2.9, 5.5, 3.75), lens=62),
    "canvas": dict(eye=(-1.6, 2.4, 2.75), at=(-.5, 4.6, 2.45), lens=50),
    "moss": dict(eye=(-1.5, -2.7, 1.35), at=(.1, -.9, .45), lens=50),
    "lantern": dict(eye=(-2.7, 3.4, 2.4), at=(-1.85, 5.1, 2.3), lens=62),
    "blossom": dict(eye=(1.6, 3.2, 3.3), at=(2.2, 5.3, 3.7), lens=55),
}
