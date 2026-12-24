"""The setting for map 3: the harbor tavern and its pier in low evening sun."""
import math

import bpy

from kit import materials as M
from kit import setting, shapes
from kit.bits import aim
from kit.nodes import lin
from kit.setting import begin, finish_group, matrix, stamp
from kit.shapes import (TAU, V, ball, beam, bolt, box, carve, curve, cyl, group, hoop, lathe, moved, plate, ring, rng, rope,
                        rounded, sheet, smooth2d, tube)

SEA = -1.55
GREY, SILVER, TAR = "#a08a70", "#b3a28a", "#55483f"
X0, X1, Y0, Y1 = -4.6, 7.4, -8.5, 7.5  # the deck
LAMPS = []


# ---------------------------------------------------------------- the pier


def deck():
    begin("deck")
    mats = [M.timber(GREY, rough=.78, wear=1.0, bump=1.5), M.timber("#93806a", rough=.8, wear=1.0, bump=1.5), M.timber(SILVER, rough=.8, wear=1.0, bump=1.5)]
    ir = M.iron(tarnish=.9)
    w = .29
    y = Y0
    while y < Y1:
        x = X0 - rng().uniform(0, .10)
        end = X1
        while x < end - .2:
            L = min(rng().uniform(2.6, 4.4), end - x + rng().uniform(0, .10))
            if end - (x + L) < .8:
                L = end - x + rng().uniform(0, .06)
            m = mats[rng().randrange(3)]
            box(L * .996, w * .94, .085, m, (x + L / 2, y + w / 2, -.045 + rng().uniform(-.010, .008)), (rng().uniform(-.8, .8), rng().uniform(-.2, .2), rng().uniform(-.15, .15)), bevel=.018, wonk=.05)
            for e in (.09, L - .09):
                for s in (-1, 1):
                    bolt((x + e, y + w / 2 + s * .08, -.002), ir, .014, h=.4, seg=8)
            x += L
        y += w
    dark = M.timber("#6f5d4b", rough=.85, bump=1.6)
    for yy in (Y0 + .3, -5.2, -2.2, .8, 3.8, 7.1):
        beam((X0 - .15, yy, -.24), (X1, yy, -.24), .24, .30, dark, bevel=.04, wonk=.06)
    for xx in (X0 + .02, X1 - .1):
        beam((xx, Y0, -.13), (xx, Y1, -.13), .14, .24, dark, bevel=.03, wonk=.05)
    # Posts. The ones along the edge stand up through the deck
    wet = M.timber("#5d5145", rough=.55, bump=1.8)
    cap = M.timber("#8f7c66", rough=.8, bump=1.6)
    barn = M.stone("#b9ae97", .85)
    for i, yy in enumerate((-7.6, -4.9, -2.2, .55, 3.3, 6.0)):
        top = .92 + rng().uniform(-.10, .12)
        lathe(rounded([(0, -3.2), (.20, -3.2), (.19, SEA + .55)]), wet, (X0 - .10, yy, 0), seg=18, wobble=.03)
        lathe(rounded([(0, SEA + .5), (.19, SEA + .5), (.175, top - .05, .03), (.12, top, .02), (0, top + .01)]), cap, (X0 - .10, yy, 0), (rng().uniform(-1.5, 1.5), rng().uniform(-1.5, 1.5), 0), seg=18, wobble=.03)
        for k in range(60):
            a = rng().uniform(0, TAU)
            z = SEA + .60 * rng().uniform(0, 1) ** 1.6
            lathe([(0, 0), (.04, 0), (.022, .034), (.012, .034), (0, .02)], barn, (X0 - .10 + math.cos(a) * .19, yy + math.sin(a) * .19, z), (0, 90, math.degrees(a)), scale=rng().uniform(.45, 1.1), seg=8)
        if i % 2 == 0:
            hoop(.185, .030, ir, (X0 - .10, yy, top - .22), n=24, seg=8)
    for xx in (-1.6, 1.4, 4.4):
        for yy in (-7.6, -4.9, -2.2, .55):
            lathe([(0, -3.2), (.17, -3.2), (.16, -.35), (0, -.35)], wet, (xx, yy, 0), seg=14)
    # Slack rope rail between the posts
    fib = M.fibre("#cba56c")
    P = (-7.6, -4.9, -2.2, .55, 3.3, 6.0)
    for a, b in zip(P, P[1:]):
        pts = [(X0 - .10 - .03 * math.sin(math.pi * t), a + (b - a) * t, .70 - .24 * math.sin(math.pi * t)) for t in (i / 12 for i in range(13))]
        rope(pts, .036, fib)
    for yy in P:
        hoop(.20, .036, fib, (X0 - .10, yy, .70), n=24, seg=8)
        hoop(.20, .036, fib, (X0 - .10, yy, .635), (6, 0, 0), n=24, seg=8)
    return finish_group("deck", 1.1, foot=.01)


# ---------------------------------------------------------------- the tavern


def pane_window(x, z, w, h, frame, y=0.0, shutters=None):
    glow = M.glow("#e88a25", 1.25)
    box(w, .03, h, glow, (x, y + .02, z + h / 2), bevel=.004)
    nx, nz = max(2, round(w / .32)), max(2, round(h / .34))
    for i in range(nx + 1):
        t = .075 if i in (0, nx) else .035
        box(t, .10 if i in (0, nx) else .06, h, frame, (x - w / 2 + w * i / nx, y - .01, z + h / 2), bevel=.010)
    for i in range(nz + 1):
        t = .075 if i in (0, nz) else .035
        box(w, .10 if i in (0, nz) else .06, t, frame, (x, y - .01, z + h * i / nz), bevel=.010)
    box(w + .34, .20, .09, frame, (x, y - .06, z - .06), bevel=.022, wonk=.05)
    box(w + .28, .14, .13, frame, (x, y - .03, z + h + .08), bevel=.022, wonk=.05)
    if shutters:
        for s in (-1, 1):
            for k in range(3):
                box(.135, .05, h * .98, shutters, (x + s * (w / 2 + .10 + .14 * k), y - .06, z + h / 2), bevel=.012, wonk=.02)
            for v in (.2, .8):
                box(.42, .035, .085, shutters, (x + s * (w / 2 + .24), y - .10, z + h * v), bevel=.010)


def lantern(x, y, z, hook=True):
    br, ir = M.brass(tarnish=.7), M.iron()
    if hook:
        tube(curve([(x, y + .42, z + .30), (x, y + .2, z + .44), (x, y, z + .32)], 6), .018, ir, seg=8)
        box(.08, .05, .26, ir, (x, y + .43, z + .24), bevel=.012)
    lathe(curve([(0, .27), (.03, .27), (.045, .22), (.12, .17), (.13, .14), (0, .14)], 2), br, (x, y, z), seg=12)
    lathe(rounded([(0, -.17), (.11, -.17, .01), (.12, -.13, .01), (0, -.13)]), br, (x, y, z), seg=16)
    lathe(curve([(0, -.13), (.085, -.13), (.105, 0), (.085, .14), (0, .14)], 3), M.glow("#ffb04a", 7), (x, y, z), seg=18)
    for i in range(4):
        a = TAU * (i + .5) / 4
        tube([(x + math.cos(a) * .10, y + math.sin(a) * .10, z - .14), (x + math.cos(a) * .125, y + math.sin(a) * .125, z), (x + math.cos(a) * .10, y + math.sin(a) * .10, z + .15)], .009, br, seg=6, smooth=2)
    LAMPS.append((x, y, z))


def shingles(w, length, z, y, pitch):
    """A slope of split shingles from the eave (y, z), rising towards +Y."""
    mats = [M.timber("#7f6a55", rough=.85, bump=1.6), M.timber("#94806a", rough=.85, bump=1.6), M.timber("#6b5a4b", rough=.85, bump=1.6)]
    base = matrix((0, y, z), (pitch, 0, 0))
    rows = int(length / .26)
    for r in range(rows):
        x = -w / 2 - rng().uniform(0, .14)
        while x < w / 2:
            sw = rng().uniform(.15, .27)
            box(sw * .95, .46, .034, mats[rng().randrange(3)], matrix=base @ matrix((x + sw / 2, r * .26 + .2 + rng().uniform(-.025, .025), .03 + rng().uniform(0, .008)), (4.5, rng().uniform(-1, 1), rng().uniform(-1.5, 1.5))),
                bevel=.010, wonk=.12, grain="y")
            x += sw
    box(w, length, .06, mats[2], matrix=base @ matrix((0, length / 2, -.03)), bevel=.01)


def tavern():
    begin("tavern")
    boards = [M.timber(TAR, rough=.62, wear=.9, bump=1.3), M.timber("#5f5148", rough=.62, wear=.9, bump=1.3), M.timber("#4b4039", rough=.62, wear=.9, bump=1.3)]
    trim = M.timber("#c0a27a", rough=.7, wear=1.0)
    W, D, H = 7.0, 4.2, 3.0

    def make():
        def wall(w, h, gable=0.0):
            """Overlapping boards on a wall that faces -Y."""
            z, i = .12, 0
            while z < h + gable - .05:
                k = 1.0 if z < h else 1 - (z - h) / gable
                if w * k > .3:
                    box(w * k, .055, .225, boards[rng().randrange(3)], (0, 0, z + .10), (-6, 0, 0), bevel=.012, wonk=.04)
                z += .19
                i += 1
        moved(group(wall, W, H), (0, 0, 0))
        moved(group(wall, D, H, 1.75), (-W / 2, D / 2, 0), (0, 0, -90))
        box(W - .1, D - .1, H, boards[2], (0, D / 2 + .05, H / 2), bevel=.02)
        for x in (-W / 2, W / 2):
            box(.22, .22, H + .06, trim, (x, 0, H / 2), bevel=.035, wonk=.05)
        box(.22, .22, H + .06, trim, (-W / 2, D, H / 2), bevel=.035, wonk=.05)
        box(W + .1, .20, .22, trim, (0, 0, H - .02), bevel=.035, wonk=.04)
        # Windows and the round-topped door
        fr = M.painted("#3b7f86", chips=.35)
        pane_window(-2.2, .95, 1.25, 1.15, trim, -.05, fr)
        pane_window(1.95, .95, 1.55, 1.15, trim, -.05, fr)
        dw, dh = 1.15, 2.2
        dm = M.painted("#a5402f", chips=.4)
        for i in range(5):
            u = (i - 2) * dw / 5
            top = dh - dw / 2 + math.sqrt(max(0, (dw / 2) ** 2 - u * u))
            box(dw / 5 * .97, .09, top, dm, (-.15 + u, -.05, top / 2), bevel=.014)
        for z in (.5, 1.45):
            box(dw * .9, .04, .08, M.iron(), (-.15, -.11, z), bevel=.012)
        lathe(rounded([(0, 0), (.20, 0, .01), (.20, .03, .01), (0, .03)]), M.brass(), (-.15, -.10, 1.62), (90, 0, 0), seg=28)
        cyl(.155, .02, M.glow("#e88a25", 1.25), (-.15, -.125, 1.62), (90, 0, 0), seg=24, bevel=.004)
        k = 9
        r = dw / 2
        for i in range(k):
            a = math.pi * (i + .5) / k
            box((r + .09) * math.pi / k * .98, .16, .16, trim, (-.15 + math.cos(a) * (r + .07), -.05, dh - r + math.sin(a) * (r + .07)), (0, 90 - math.degrees(a), 0), bevel=.022)
        for s in (-1, 1):
            box(.16, .16, dh - r, trim, (-.15 + s * (r + .07), -.05, (dh - r) / 2), bevel=.022)
        # Round window in the gable end, facing the water
        def gable_bits():
            pane_window(.1, .95, 1.3, 1.1, trim, -.05, fr)
            lathe(rounded([(.30, 0), (.42, 0, .02), (.42, .07, .02), (.30, .07, .01)]), M.brass(tarnish=.8), (.0, -.06, 3.35), (90, 0, 0), seg=36)
            cyl(.32, .03, M.glow("#e88a25", 1.25), (0, -.05, 3.35), (90, 0, 0), seg=30, bevel=.004)
            for a in (0, 90):
                box(.62, .05, .035, trim, (0, -.10, 3.35), (0, a, 0), bevel=.008)
        moved(group(gable_bits), (-W / 2, D / 2, 0), (0, 0, -90))
        # Roof
        rise = 1.75
        L = math.hypot(D / 2 + .35, rise * (D / 2 + .35) / (D / 2))
        pitch = math.degrees(math.atan2(rise, D / 2))
        shingles(W + .9, L, H - .22, -.35, pitch)
        moved(group(shingles, W + .9, L, H - .22, -.35, pitch), (0, D, 0), (0, 0, 180))
        rope([(-W / 2 - .45, D / 2, H + rise + .10), (W / 2 + .45, D / 2, H + rise + .10)], .10, M.fibre("#b8935c"))
        for s in (0, 1):  # barge boards on the gable
            y = -.35 if s == 0 else D + .35
            beam((-W / 2 - .46, y, H - .26), (-W / 2 - .46, D / 2, H + rise + .02), .07, .24, trim, up=(1, 0, 0), bevel=.02)
        # Chimney
        br = M.terracotta("#a5654c", dust=.9)
        for r_ in range(13):
            for q in range(4):
                a = q * 90
                c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
                box(.44, .17, .115, br, (1.9 + c * .16, 2.9 + s_ * .16, 3.35 + r_ * .125), (0, 0, a + 90), bevel=.018, wonk=.08)
        box(.74, .74, .12, M.stone("#b3a48c"), (1.9, 2.9, 5.02), bevel=.035)
        lathe(rounded([(.10, 0), (.15, 0, .01), (.12, .32, .01), (.08, .32)]), M.terracotta(), (1.9, 2.9, 5.07), seg=20)
        # Sign: a painted fish on a board
        ir = M.iron()
        tube([(-3.35, -.05, 2.72), (-3.35, -1.05, 2.72)], .024, ir, seg=8)
        tube(curve([(-3.35, -.05, 2.35), (-3.35, -.45, 2.45), (-3.35, -.7, 2.70)], 5), .014, ir, seg=8)
        for y in (-.35, -.90):
            tube([(-3.35, y, 2.72), (-3.35, y, 2.54)], .010, ir, seg=6)
        def sign():
            plate(smooth2d([(-.42, -.22), (0, -.27), (.42, -.22), (.46, 0), (.42, .22), (0, .27), (-.42, .22), (-.46, 0)], 5), .06, M.painted("#27607a", chips=.35), bevel=.014)
            plate(smooth2d([(-.30, 0), (-.16, .10), (.04, .11), (.17, .03), (.30, .12), (.28, 0), (.30, -.12), (.17, -.03), (.04, -.11), (-.16, -.10)], 5), .09, M.painted("#e8b63c", chips=.3), bevel=.012)
        moved(group(sign), (-3.35, -.63, 2.28), (90, 0, 90))
        lantern(-1.10, -.42, 2.15)
        lantern(.80, -.42, 2.15)
        # Step
        box(1.7, .62, .14, M.timber(GREY, bump=1.5), (-.15, -.40, .07), bevel=.03, wonk=.05)
    n0 = len(LAMPS)
    moved(group(make), (3.9, 2.6, 0))
    for i in range(n0, len(LAMPS)):
        x, y, z = LAMPS[i]
        LAMPS[i] = (x + 3.9, y + 2.6, z)
    return finish_group("tavern", 1.5, foot=1.2)


# ---------------------------------------------------------------- gear on the pier


def net(P, nu, nv, r, mat, knots=None):
    """A hanging net: P(u, v) gives the cloth, the cords run on both diagonals."""
    for d in (0, 1):
        for k in range(-nv, nu + 1):
            pts = []
            for j in range(nv * 2 + 1):
                v = j / (nv * 2)
                u = (k + (j / 2 if d == 0 else nv - j / 2)) / nu
                if -1e-6 <= u <= 1 + 1e-6:
                    pts.append(P(min(1, max(0, u)), v))
            if len(pts) > 1:
                tube(pts, r, mat, seg=5)


def gear():
    begin("gear")
    wood = M.timber("#8a7257", rough=.8, bump=1.5)
    cord, blue = M.fibre("#c8a873", contrast=.8), M.fibre("#5f8f95", contrast=.7)
    cork = M.smooth("#c98d52", .85)
    # Net frame on the left
    A, B = (-3.95, 3.0), (-1.35, 4.55)
    for x, y in (A, B):
        lathe(rounded([(0, 0), (.09, 0), (.075, 2.75, .02), (0, 2.75)]), wood, (x, y, 0), seg=14, wobble=.03)
        for s in (-1, 1):
            beam((x + s * .42, y, 0), (x, y, 1.1), .07, .07, wood, bevel=.015)
    beam((A[0] - .22, A[1] - .13, 2.62), (B[0] + .22, B[1] + .13, 2.62), .11, .11, wood, bevel=.025, wonk=.05)

    def drape(u, v):
        x = A[0] + (B[0] - A[0]) * u
        y = A[1] + (B[1] - A[1]) * u
        fold = .13 * math.sin(u * 15) * (0.35 + v) + .06 * math.sin(u * 31 + 1)
        sag = .16 * abs(math.sin(math.pi * u * 3))
        z = 2.62 - sag * (1 - v * .3) - v * (1.95 + .16 * math.sin(u * 5))
        return (x + .5 * fold, y - .06 - .86 * fold - .22 * v * v, max(z, .05))
    net(drape, 24, 18, .0125, cord)
    top = [drape(i / 40, 0) for i in range(41)]
    rope(top, .018, cord)
    rope([drape(i / 40, 1) for i in range(41)], .020, cord)
    for i in range(11):
        p = drape((i + .5) / 11, 0)
        ball(.062, cork, (p[0], p[1] - .02, p[2]), (0, rng().uniform(-20, 20), 30), scale=(1.25, .9, .9), sub=2)
    for i, c in enumerate(("#8fd0c0", "#7fb8d8", "#a8d69a")):
        p = drape(.22 + .27 * i, .55)
        ball(.115, M.glass(c, .06, .9), (p[0] + .02, p[1] - .12, p[2]), sub=3)
        hoop(.118, .010, cord, (p[0] + .02, p[1] - .12, p[2]), n=22, seg=6)
        hoop(.118, .010, cord, (p[0] + .02, p[1] - .12, p[2]), (90, 0, 0), n=22, seg=6)
    # A second net, heaped on the deck
    def heap(u, v):
        a, r = TAU * u, .75 * (1 - v) + .02
        return (6.35 + math.cos(a) * r * 1.15, -3.5 + math.sin(a) * r * .8, .03 + .42 * math.sin(v * math.pi / 2) ** 1.2 + .05 * math.sin(a * 5 + v * 9) + .03 * math.sin(a * 9))
    lathe(curve([(0, .36), (.35, .30), (.62, .12), (.72, .0)], 4), blue, (6.35, -3.5, 0), scale=(1.12, .78, 1), seg=26, wobble=.08)
    net(heap, 34, 12, .012, blue)
    for i in range(8):
        p = heap(i / 8 + .04, .35 + .1 * (i % 3))
        ball(.065, cork, (p[0], p[1], p[2] + .03), scale=(1.25, .9, .9), sub=2)
    # Mast hoist at the edge
    mast = M.timber("#9a7d5c", rough=.75, bump=1.4)
    lathe(rounded([(0, 0), (.14, 0), (.10, 3.9, .02), (0, 3.9)]), mast, (-3.75, -3.35, 0), seg=16, wobble=.02)
    beam((-3.75, -3.35, 2.55), (-5.75, -4.05, 3.75), .11, .13, mast, bevel=.03)
    for z in (.35, 2.45, 3.7):
        hoop(.135, .028, M.iron(), (-3.75, -3.35, z), n=22, seg=8)
    rope([(-3.75, -3.35, 3.80), (-4.75, -3.70, 3.77), (-5.70, -4.03, 3.74)], .020, cord)
    rope([(-5.68, -4.02, 3.68), (-5.68, -4.02, 1.15)], .020, cord)
    lathe(rounded([(0, -.05), (.12, -.05, .01), (.12, .05, .01), (0, .05)]), M.oak(), (-5.68, -4.02, 1.12), (90, 0, 0), seg=20)
    tube(curve([(-5.68, -4.02, 1.02), (-5.68, -4.02, .86), (-5.60, -4.0, .80), (-5.54, -3.98, .88)], 4), .020, M.iron(), seg=8)
    # Lamp strings from the tavern to the mast
    for a, b, sag, n in (((.45, 2.45, 2.95), (-3.75, -3.35, 3.55), .75, 9), ((7.2, 2.4, 2.95), (-3.75, -3.35, 3.35), 1.1, 0)):
        if not n:
            continue
        pts = [tuple(V(*a).lerp(V(*b), t) - V(0, 0, sag * math.sin(math.pi * t))) for t in (i / 24 for i in range(25))]
        tube(pts, .010, M.iron(), seg=6)
        for i in range(n):
            p = pts[int((i + .5) * 24 / n)]
            cyl(.022, .05, M.brass(), (p[0], p[1], p[2] - .055), seg=10, bevel=.004)
            ball(.055, M.glow("#ffc060", 9), (p[0], p[1], p[2] - .10), scale=(1, 1, 1.2), sub=2)
    return finish_group("gear", 1.1, foot=.01)


# ---------------------------------------------------------------- water, boats and distance


def boat(L, W, H, hull, trim, sail):
    """A small moored fishing boat with one mast. Its bow points towards +X."""
    def f(u, v):
        x = (u - .5) * L
        w = W / 2 * (1 - max(0, (u - .45) / .55) ** 2.2) * (1 - max(0, (.18 - u) / .18) ** 2 * .35)
        a = math.pi * v
        lift = .30 * H * (max(0, u - .5) / .5) ** 2 + .10 * H * (max(0, .3 - u) / .3) ** 2
        c = -math.cos(a)
        return (x + .10 * L * max(0, u - .8) * (1 - math.sin(a)), c * w * (.62 + .38 * (1 - math.sin(a)) ** .6), lift + H * (1 - math.sin(a) ** .55))
    sheet(26, 16, f, .05, hull, soft=1)
    for v in (0, 1):
        tube([V(*f(i / 24, v)) + V(0, 0, .02) for i in range(25)], .045, trim, seg=8)
    for t in (.28, .55):
        x = (t - .5) * L
        box(.22, W * .86, .05, trim, (x, 0, H * .74), bevel=.014)
    box(L * .30, W * .55, H * .55, M.painted("cream", chips=.3), (L * .10, 0, H * .95), bevel=.05)
    box(L * .34, W * .62, .06, trim, (L * .10, 0, H * 1.25), bevel=.02)
    for s in (-1, 1):
        cyl(.085, .03, M.brass(), (L * .10, s * W * .28, H * 1.0), (90, 0, 0), seg=18, bevel=.006)
    mast = M.timber("#a07f5a", rough=.6)
    mx = -L * .12
    lathe(rounded([(0, 0), (.055, 0), (.035, 3.4, .01), (0, 3.4)]), mast, (mx, 0, H * .3), seg=12)
    beam((mx, 0, H + .55), (mx - L * .42, 0, H + .72), .06, .07, mast, bevel=.014)
    if sail:  # furled along the boom
        P = [(mx - L * .40 * t - .03, 0, H + .66 + .17 * t) for t in (i / 10 for i in range(11))]
        tube(P, .10, sail, seg=12, radii=[.65 + .45 * math.sin(math.pi * i / 10) ** .6 + .10 * math.sin(i * 2.4) for i in range(11)], smooth=2)
        for i in (2, 5, 8):
            hoop(.115, .012, M.fibre(), P[i], (0, 90, 0), n=18, seg=6)
    for e in ((L * .48, H * 1.30), (-L * .5, H * 1.08)):
        tube([(mx, 0, H * .3 + 3.3), (e[0], 0, e[1])], .009, M.fibre("#8d7a5c"), seg=5)


def boats():
    begin("boats")
    moved(group(boat, 4.4, 1.7, .85, M.painted("#2f7f86", chips=.35), M.timber("#b98f60"), M.canvas("cream")), (-6.55, 1.9, SEA - .22), (2, 0, 82))
    moved(group(boat, 3.8, 1.5, .78, M.painted("#b8492f", chips=.35), M.timber("#b98f60"), M.canvas("#e0b060")), (-9.4, 9.4, SEA - .20), (-2, 0, 35))
    moved(group(boat, 4.2, 1.6, .8, M.painted("#e2d2ac", chips=.35), M.timber("#9b7650"), M.canvas("#c9d8d4")), (-13.5, 5.2, SEA - .20), (2, 0, 110))
    rope([(-5.95, 3.9, SEA + 1.0), (-5.3, 3.6, -.6), (X0 - .1, 3.3, .45)], .03, M.fibre("#cba56c"))
    # A smaller jetty and sheds across the water
    st = M.timber("#9c8a74", rough=.85)
    box(12, 1.6, .16, st, (-14, 15.5, -.35), bevel=.03)
    for i in range(7):
        cyl(.13, 2.6, st, (-19.4 + i * 1.8, 14.8, -2.6), seg=10)
    return finish_group("boats", 1.3, foot=.01)


def fade(c, k, to=(0xee, 0xcf, 0xa6)):
    a = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * k) for x, y in zip(a, to))


def shore():
    begin("shore")
    q = rng()
    flat = lambda c, k: M.smooth(fade(c, k), .95, gradient=0)
    walls = [flat(c, .40) for c in ("#d9b48a", "#c98d62", "#e3cda6", "#a9705a")]
    roofs = [flat(c, .36) for c in ("#8a4f3c", "#6f5a50")]
    glow = M.glow("#ffb050", 1.6)
    for i in range(24):  # the town along the far quay
        x = -30 + i * 1.65 + q.uniform(-.5, .5)
        y = 27 + q.uniform(-1.5, 5) + abs(x + 10) * .08
        w, h = q.uniform(1.7, 2.7), q.uniform(2.6, 5.2)
        z = SEA + .5 + (y - 26) * .22
        box(w, 2.4, h, walls[q.randrange(4)], (x, y, z + h / 2), bevel=.04)
        plate([(-w / 2 - .18, 0), (w / 2 + .18, 0), (0, w * .55)], 2.8, roofs[q.randrange(2)], (x, y, z + h), (90, 0, 0), bevel=.03)
        for u in (-.24, .24):
            for v in (.28, .62):
                box(.34, .08, .5, glow if q.random() < .55 else roofs[1], (x + u * w, y - 1.22, z + h * v), bevel=.01)
    box(46, 2.4, 1.2, flat("#9a8c7a", .4), (-12, 25.2, SEA + .2), bevel=.06)
    # Lighthouse on the headland
    lx, ly = -23.5, 33
    lathe(rounded([(0, 0), (1.5, 0), (1.0, 8.6, .05), (0, 8.6)]), flat("#f2e6cc", .3), (lx, ly, 1.0), seg=28)
    for z0 in (2.0, 5.2):
        r = lambda z: 1.5 - .5 * z / 8.6
        lathe([(r(z0) + .02, z0), (r(z0 + 1.5) + .02, z0 + 1.5)], flat("#c5352b", .32), (lx, ly, 1.0), seg=28)
    lathe(rounded([(0, 8.6), (1.35, 8.6, .04), (1.35, 8.85, .04), (0, 8.85)]), roofs[1], (lx, ly, 1.0), seg=24)
    lathe([(0, 8.85), (.7, 8.85), (.7, 10.2), (0, 10.2)], M.glow("#ffd890", 3.0), (lx, ly, 1.0), seg=18)
    lathe([(0, 11.1), (.95, 10.2), (0, 10.2)], flat("#c5352b", .32), (lx, ly, 1.0), seg=22)
    for k, (yy, base, amp, col) in enumerate(((36, -1.6, 4.2, fade("#7f8a5a", .46)), (62, 0, 7.5, fade("#7c8794", .60)), (100, 4, 13, fade("#8d92a8", .68)))):
        m = M.smooth(col, .95, gradient=0)

        def f(u, v, yy=yy, base=base, amp=amp, k=k):
            x = -140 + 240 * u
            h = (base + amp * (.5 + .5 * math.sin(x * .04 + k * 2.4 + .6)) + amp * .3 * math.sin(x * .10 + k)) * (1 if k else max(0.0, 1 - max(0, x + 6) / 14))
            return (x, yy + 12 * v, SEA - 2 + max(0, h + 2) * math.sin(v * math.pi / 2))
        sheet(90, 6, f, .1, m, soft=0)
    # Gulls
    gm = M.smooth("#f4ead6", .8, gradient=0)
    for x, y, z, s, yaw in ((-6.4, 6.5, 4.9, .55, 30), (-8.8, 9.0, 6.2, .5, -20), (-3.2, 11.0, 6.9, .5, 10)):
        def bird():
            ball(.12, gm, (0, 0, 0), scale=(2.4, .9, .8), sub=2)
            for sd in (-1, 1):
                tube([(0, 0, .03), (-.05, sd * .35, .22), (-.18, sd * .85, .12)], .07, gm, seg=8, smooth=4, flat=.25, radii=[1.3, 1, .25])
            ball(.03, M.smooth("#e8a030", .6), (.30, 0, 0), scale=(2, .7, .7), sub=1)
        moved(group(bird), (x, y, z), (0, -8, yaw), s * 1.6)
    return finish_group("shore", 5.0)


def water():
    """The sea. The game draws it with its own water shader; here it is a rippled mirror."""
    begin("water")

    def f(u, v):
        return (-140 + 280 * u, -14 + 160 * v, SEA)
    sheet(2, 2, f, .01, M.smooth("#ffffff"), soft=0)
    ob = finish_group("water", 1.0)
    m = bpy.data.materials.new("Sea")
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    new, link = t.nodes.new, t.links.new
    b.inputs["Base Color"].default_value = (*lin("#235f69"), 1)
    b.inputs["Roughness"].default_value = .06
    b.inputs["IOR"].default_value = 1.33
    b.inputs["Specular IOR Level"].default_value = .9
    geo = new("ShaderNodeNewGeometry")
    h = None
    for scale, amt, stretch in ((.9, .55, (1.0, 1.9, 1)), (3.2, .30, (1.0, 1.6, 1)), (9.0, .10, (1, 1.4, 1))):
        mp = new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        link(geo.outputs["Position"], mp.inputs[0])
        n = new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, 2
        link(mp.outputs[0], n.inputs[0])
        k = new("ShaderNodeMath")
        k.operation = "MULTIPLY_ADD"
        link(n.outputs[0], k.inputs[0])
        k.inputs[1].default_value = amt
        if h is None:
            k.inputs[2].default_value = 0
        else:
            link(h, k.inputs[2])
        h = k.outputs[0]
    bump = new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .55, .22
    link(h, bump.inputs["Height"])
    link(bump.outputs[0], b.inputs["Normal"])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    return ob


# ---------------------------------------------------------------- the picture


def light(scene):
    """The low Final Frenzy sun from the approved foundations, coming off the water."""
    d = setting.light(scene, sun="#ffd5ad", elevation=18, azimuth=-62, power=4.4, sky=.85, clouds=(.7, .3, .1), warm=True)
    for x, y, z in ((2.8, 2.18, 2.15), (4.7, 2.18, 2.15)):
        L = bpy.data.lights.new("lamp", "POINT")
        L.energy, L.color, L.shadow_soft_size = 22, lin("#ffb050"), .10
        o = bpy.data.objects.new("lamp", L)
        o.location = (x, y - .22, z)
        scene.collection.objects.link(o)
    return d


PLACES = {
    "ship-anchor": [(-3.05, 1.35, 0, 28)],
    "rum-cask": [(6.35, 1.55, 0, -20), (6.75, .55, 0, 15)],
    "rowboat": [(-2.55, -4.95, 0, 62)],
    "fishing-crate": [(1.15, 1.15, 0, 8), (4.95, -.70, 0, -28)],
    "deck-cannon": [(4.35, -2.75, 0, 232)],
    "lobster-traps": [(-3.55, 4.75, 0, 20), (6.55, -1.35, 0, -70)],
    "hemp-rope": [(-1.35, .25, 0, 0)],
    "life-buoy": [(2.55, 1.75, 0, 12)],
    "treasure-chest": [(2.85, -1.10, 0, -14)],
    "porthole-lantern": [(1.00, -.10, 0, 10)],
    "wooden-oar": [(-3.75, -1.65, 0, 70)],
    "ice-bucket": [(.05, 1.75, 0, 0)],
    "message-bottle": [(.15, -2.95, 0, 40)],
    "frying-pan": [(5.6, .95, 0, -30)],
    "brass-compass": [(-.75, -2.05, 0, 10)],
    "grog-mug": [(1.55, -1.75, 0, 40)],
    "sailors-cap": [(-1.75, 1.95, 0, -10)],
    "glass-float": [(-2.15, 2.55, 0, 0), (-2.6, 2.30, 0, 50)],
    "ship-in-a-bottle": [(2.15, -2.65, 0, -8)],
}


MAP = "harbor"
GROUPS = (deck, tavern, gear, boats, shore, water)
PICTURES = {  # camera position, what it looks at, lens in mm
    "hero": dict(eye=(1.6, -8.6, 1.9), at=(-.9, 2.5, 1.45), lens=24, res=(1800, 860), ev=.85),
    "second": dict(eye=(-3.4, -2.6, 1.6), at=(2.6, 2.6, 1.35), lens=30, res=(1120, 800), ev=.85),
    "planks": dict(eye=(-.6, -7.4, 1.3), at=(-.2, -6.0, 0), lens=45),
    "water": dict(eye=(-4.4, -6.4, 1.2), at=(-7.4, -3.0, -1.55), lens=42),
    "tavern": dict(eye=(-.9, -.2, 2.0), at=(.9, 2.6, 2.1), lens=48),
    "amber": dict(eye=(1.0, -.2, 1.6), at=(1.75, 2.6, 1.55), lens=46),
    "nets": dict(eye=(-1.6, 1.4, 1.7), at=(-2.7, 3.7, 1.7), lens=44),
    "posts": dict(eye=(-6.4, -3.9, -.55), at=(-4.75, -2.25, -1.0), lens=48),
    "ropes": dict(eye=(-3.1, -3.3, 1.35), at=(-4.7, -2.3, .72), lens=52),
    "shingles": dict(eye=(1.2, -1.6, 4.6), at=(2.6, 3.4, 3.7), lens=52),
}
