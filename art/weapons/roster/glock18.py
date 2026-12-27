"""Glock 18, third generation, at true size: the selector at the back left of the slide, finger grooves,
a light rail and a 19 round magazine."""
import math

import mapbox_earcut as earcut
import numpy as np

from kit import Part, Weapon, lathe, mirror_z, pin, plate, skin
from parts import Ref, button, cartridge, limb, side_plate
from roster.ak47_inside import hidden

# The side photograph this was read from has the muzzle on the left: 10.9 pixels a millimetre, the bore on row 200
# and the back of the grip in column 2245.
PX = 1 / 10.9
SLIDE_W = 12.75   # half the slide
TOP = 10.4        # top of the slide above the bore


def end_face(x, outline, way, hole=()):
    """A flat face across the gun at x, its (y, z) outline filled in, seen from the front (way 1) or the back (-1)."""
    flat = np.array(list(outline) + list(hole), float)
    ends = [len(outline)] + ([len(flat)] if len(hole) else [])
    tri = earcut.triangulate_float64(flat, np.array(ends, np.uint32)).reshape(-1, 3)
    faces = []
    for a, c, d in tri:
        p, q, r = flat[a], flat[c], flat[d]
        turn = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        faces.append((int(a), int(c), int(d)) if turn * way > 0 else (int(a), int(d), int(c)))
    part = Part()
    part.add([(x, y, z) for y, z in flat], [(way, 0, 0)] * len(flat), faces, flat)
    return part


def glock18():
    w = Weapon("glock-18", "Glock-18")
    m = Ref(2245, 200, PX, flip=True)
    X, Y = m.x, m.y

    def pts(*p):
        """Photo points, each with the radius of its corner in millimetres."""
        return m(*p)

    def mag_x(y):
        """The middle of the magazine at a height: it leans 22 degrees."""
        return 30.7 + (y + 113.8) * .40

    # ---- slide: a box with a bevel along its top, grooves at the back, the port cut out on the right
    b, W = -11.4, SLIDE_W

    def station(x, groove=0.0, inset=0.0, top=TOP, channel=None):
        """channel: (ceiling, left z, right z) of the groove open from below, in which the frame's rails, barrel and spring lie."""
        w_ = SLIDE_W - inset
        half = [(b, w_ - .6 - groove), (b + .6, w_ - groove), (min(8.0, top - 1.3), w_ - groove), (min(8.3, top - 1.1), w_), (top - 1.0, w_ - .25), (top, w_ - 1.6)]
        ring = [(x, y, z) for y, z in half] + [(x, y, -z) for y, z in half[::-1]]
        if channel:
            high, left_z, right_z = channel
            ring += [(x, b, left_z), (x, high, left_z), (x, high, right_z), (x, b, right_z)]
        return ring

    grooves = [(25.2, 27.6), (30.9, 32.8), (35.2, 37.8), (40.9, 43.0), (45.9, 48.2), (51.2, 53.6)]
    REAR, AHEAD, BRIDGE = (-7.2, -9.0, 9.2), (7.6, -9.0, 9.2), 189.0  # the groove underneath, behind the port and ahead of it
    under = dict(channel=REAR)
    rear = [station(12.9, **under)]
    for a, c in grooves:
        rear += [station(a, **under), station(a + .25, .55, **under), station(c - .25, .55, **under), station(c, **under)]
    port0, port1 = 88.8, 117.7
    w.add("body", skin([station(12.2, inset=.7, top=TOP - .5), station(12.9)], 30, caps=(True, False)), group="slide")
    w.add("body", skin(rear + [station(port0, **under)], 30, caps=(False, False)), group="slide")
    w.add("body", end_face(12.9, [(REAR[0], REAR[1]), (b, REAR[1]), (b, REAR[2]), (REAR[0], REAR[2])], 1), group="slide")
    w.add("body", skin([station(port1, channel=AHEAD), station(125, channel=AHEAD), station(BRIDGE, channel=AHEAD)], 30, caps=(False, False)), group="slide")
    w.add("body", end_face(BRIDGE, [(b, AHEAD[1]), (AHEAD[0], AHEAD[1]), (AHEAD[0], AHEAD[2]), (b, AHEAD[2])], -1), group="slide")
    front = [station(BRIDGE), station(193.5), station(196.4, inset=.2, top=TOP - .8), station(197.7, inset=.6, top=TOP - 2.0), station(198.3, inset=1.1, top=TOP - 3.0)]
    w.add("body", skin(front, 30, caps=(False, False)), group="slide")
    mouth = [(6.22 * math.cos(a), 6.22 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 36, endpoint=False)]
    w.add("body", end_face(198.3, [(y, z) for _, y, z in front[-1]], 1, mouth), group="slide")

    # Beside the port the slide goes on with the same outline, so it reads as one piece of steel: the low wall on
    # the right, the whole left side and a strip of the top. The two faces that close the port are cut to match.
    left = [(TOP, -(W - 1.6)), (TOP - 1.0, -(W - .25)), (8.3, -W), (8.0, -W), (b + .6, -W), (b, -(W - .6))]
    low = [(b, W - .6), (b + .6, W), (-3.6, W), (-3.0, W - .8), (-3.0, 9.2)]
    inner = [(-7.2, 9.2), (-7.2, -9.0), (7.2, -9.0), (7.2, -6.4), (TOP, -6.4)]
    wall = low + [(-3.0, 9.2), (b, 9.2)]                                # the low wall on the right, open underneath
    rest = [(b, -9.0), (7.2, -9.0), (7.2, -6.4), (TOP, -6.4)] + left       # the left side and the strip of the top
    for ring in (wall, rest):
        w.add("body", skin([[(x, y, z) for y, z in ring] for x in (port0, port1)], 30, caps=(False, False)), group="slide")
    face = [(-3.6, W), (8.0, W), (8.3, W), (TOP - 1.0, W - .25), (TOP, W - 1.6)] + inner[::-1] + [(-3.0, 9.2), (-3.0, W - .8)]
    for x, way in ((port0, 1), (port1, -1)):
        w.add("body", end_face(x, face, way), group="slide")
    # the far end of the port's hollow as the groove ahead of it sees it, once the slide is off
    w.add("body", end_face(port1 + .05, [(REAR[0], AHEAD[1]), (AHEAD[0], AHEAD[1]), (AHEAD[0], AHEAD[2]), (REAR[0], AHEAD[2])], 1), group="slide")

    # the plate that closes the back of the slide, and the striker behind it
    def block(x0, x1, y0, y1, z0, z1, r=.5):
        c = [(y0 + r, z0), (y1 - r, z0), (y1, z0 + r), (y1, z1 - r), (y1 - r, z1), (y0 + r, z1), (y0, z1 - r), (y0, z0 + r)]
        return skin([[(x, y, z) for y, z in c] for x in (x0, x1)], 30)

    w.add("dark", block(11.85, 12.6, -10.2, 3.4, -7.4, 7.4, 1.2), group="slide")
    w.add("dark", lathe([(11.5, 0), (11.5, 2.4, .5), (12.2, 2.4, .2), (12.2, 0)], (0, -3.5, 0), "x", seg=28), group="slide")

    # the extractor: a steel claw lying in a slot cut behind the port, its hook over the rim of the round
    slot = [(71.0, 1.1, 2.6), (73.0, 4.3, 1.2), (port0, 4.3, .2), (port0, -2.2, .2), (73.0, -2.2, 1.2), (71.0, .9, 2.6)]
    w.add("dark", side_plate(slot, SLIDE_W, .05, 1, .02, sink=.6), group="slide")
    claw = [(73.2, .9, 1.0), (74.6, 2.5, .5), (84.6, 2.5, .3), (86.4, 3.6, .3), (port0 + .3, 3.6, .2), (port0 + .3, -.9, .2), (74.6, -.9, .5), (73.2, .2, 1.0)]
    w.add("steel", side_plate(claw, SLIDE_W, .35, 1, .22, sink=.6), group="slide")
    w.mark("line", 1, [(78.6, 2.5), (78.6, -.9)], .45, depth=.35)

    # ---- sights: a blade with a white dot in front, a notch with a white outline behind
    w.add("dark", plate(pts((145, 90, .3), (168, 47, .5), (213, 47, .5), (232, 90, .3)), -1.75, 1.75, .35), group="slide")
    fx = X(214)
    w.add("bright", lathe([(fx - .3, 0), (fx - .3, .95, .1), (fx + .12, .95, .1), (fx + .12, 0)], (0, 12.4, 0), "x", seg=20), group="slide")
    base = pts((1903, 90, .3), (1912, 62, .5), (2016, 62, .8), (2025, 90, .3))
    w.add("dark", plate(base, -8.6, 8.6, .5), group="slide")
    post = pts((1922, 66, .3), (1938, 40, .5), (1996, 40, .6), (2010, 66, .3))
    for a, c in ((-8.2, -1.9), (1.9, 8.2)):
        w.add("dark", plate(post, a, c, .45), group="slide")
    nx = min(p[0] for p in post) + 1.0
    for y0, y1, z0, z1 in ((11.9, 14.0, -3.0, -2.25), (11.9, 14.0, 2.25, 3.0), (11.9, 12.55, -2.25, 2.25)):
        w.add("bright", block(nx - .35, nx + .25, y0, y1, z0, z1, .12), group="slide")

    # ---- the selector on the back left of the slide, turned up for single shots
    sx, sy = X(1926), Y(220)
    boss = pts((1785, 92, 1), (2060, 92, 1), (2060, 310, .6), (1785, 310, .6))
    w.add("body", side_plate(boss, SLIDE_W - .7, .72, -1, .3, sink=.6), group="slide")
    disc = [(sx + 6.4 * math.cos(a), sy + 6.4 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    w.add("steel", side_plate(disc, SLIDE_W, .75, -1, .35, sink=1.0), group="selector")
    lever = pts((1858, 118, .7), (1884, 106, .7), (1944, 208, .5), (1952, 270, .3), (1941, 292, .3), (1925, 270, .5), (1906, 226, .5))
    w.add("steel", side_plate(lever, SLIDE_W + .6, 1.65, -1, .55, sink=.8), group="selector")
    for px, py in ((1830, 122), (1766, 290), (1801, 290)):
        w.add("steel", button(X(px), Y(py), SLIDE_W - .2, 1.15, -1, .55, .45, seg=16), group="slide")

    # ---- markings: a house mark, the number and the calibre
    w.mark("outline", -1, pts((214, 184, 0), (322, 184, 0), (332, 196, 0), (332, 268, 0), (322, 280, 0), (214, 280, 0), (204, 268, 0), (204, 196, 0)), .45, depth=.2)
    w.mark("text", -1, "FOP", X(268), Y(232), 4.0, depth=.25)
    w.mark("text", -1, "18", X(456), Y(232), 4.0, depth=.25)
    w.mark("text", -1, "PROPVILLE", X(663), Y(232), 3.2, depth=.22)
    w.mark("text", -1, "9x19", X(1030), Y(232), 3.6, depth=.22)
    w.mark("text", 1, "FP 18507", X(1530), Y(262), 2.6, depth=.22)

    # ---- barrel: the square hood that fills the port, then round to the muzzle. It tips as it unlocks, so it is its own part
    w.add("steel", block(port0 + .45, port1 - .45, -7.0, TOP - .25, -8.7, SLIDE_W - 1.5, 1.1), group="barrel")
    w.add("steel", block(93.0, 109.0, -12.6, -6.8, -4.8, 4.8, 1.6), group="barrel")  # the lug under the chamber
    w.add("steel", lathe([(116.5, 0), (116.5, 7.1, .3), (176, 7.1, .5), (178.5, 6.15, .5), (199.8, 6.15, .55), (199.8, 4.8, .3), (199.1, 4.55, .2)], (0, 0, 0), "x", seg=36), group="barrel")
    w.mark("text", "top", "9x19", 103, -1.5, 4.2, depth=.25, turn=180)
    w.add("dark", lathe([(199.1, 4.55, .05), (178, 4.5, .1), (178, 0)], (0, 0, 0), "x", seg=36), group="barrel")
    w.mark("text", 1, "FP 18507", 103, 4.2, 3.0, depth=.22)
    w.mark("line", "top", [(91, 7.5), (115, 7.5)], .5, depth=.2)

    # ---- recoil spring on its rod, seen when the slide is back
    ry = -8.0
    w.add("dark", lathe([(112, 0), (112, 2.0, .3), (198.6, 2.0, .5), (198.6, 0)], (0, ry, 0), "x", seg=14), group="recoil")
    coil = [(130, 0), (130, 2.6, .2)]
    for i in range(27):
        x = 131 + i * 2.45
        coil += [(x, 2.4, .2), (x + .6, 3.35, .35), (x + 1.2, 3.35, .35), (x + 1.8, 2.4, .2)]
    coil += [(197.4, 2.4, .2), (197.4, 0)]
    w.add("steel", lathe(coil, (0, ry, 0), "x", seg=12), group="recoil")
    ring = [(198.45, 0), (198.45, 3.9, .1), (198.45, 3.9, .1), (198.45, 0)]
    w.add("dark", lathe([(197.9, 0), (197.9, 3.9, .1), (198.42, 3.9, .1), (198.42, 2.3, .1), (198.42, 0)], (0, ry, 0), "x", seg=24), group="slide")

    # ---- frame: the dust cover with its rail, cut as the real one is
    def cover(x, low, slot=False, inset=0.0):
        W = 13.8 - inset
        groove_in = W - 1.9
        half = [(-11.4, W - .7), (-12.2, W), (-18.0, W), (-19.0, groove_in), (-21.6, groove_in), (-22.6, W - .5), (max(low + 2.4, -23.2), W - .7), (low, W - 3.2)]
        if slot:
            half = half[:5] + [(-22.0, groove_in), (-23.0, groove_in - .3), (-23.4, W - 3.6)]
        half = [(max(y, low), z) for y, z in half]
        # half-way points at top and bottom, to meet the side plate's rounding facet for facet
        mid = lambda i: tuple((a + b) / 2 for a, b in zip(half[i], half[i + 1]))
        half = [half[0], mid(0), half[1], mid(1), *half[2:6], mid(5), half[6], mid(6), half[7]]
        return [(x, y, z) for y, z in half] + [(x, y, -z) for y, z in half[::-1]]

    # The frame is one moulded piece: going back, the dust cover swells into the side of the frame, its outline and
    # its rail groove running out in a soft sloping step, and carries on under the side plate with the same section.
    # the side plate's own cross-section (rim rounded at 5 mm), a hair proud of it, so no edge of the plate shows
    arc = [(5.17 * math.cos(math.radians(a)), 10.0 + 5.17 * math.sin(math.radians(a))) for a in range(0, 91, 18)]

    def swell(x, t):
        fall = max(0.0, 135.4 - x) * .028  # the frame's underside falls a little going back
        flush = [(-16.65 + y, z) for y, z in arc] + [(-22.36 - fall - y, z) for y, z in arc[::-1]]
        front = cover(x, -27.4)
        half = [((1 - t) * y + t * v, (1 - t) * z + t * u) for (_, y, z), (v, u) in zip(front, flush)]
        return [(x, y, z) for y, z in half] + [(x, y, -z) for y, z in half[::-1]]

    ease = lambda t: t * t * (3 - 2 * t)
    # its last ring dives just under the plate, so the two run into each other
    under = [(x, -19.5 + (y + 19.5) * .97, z * .97) for x, y, z in swell(125.0, 1)]
    cov = [under, swell(128.0, 1), swell(134.0, 1), swell(141.0, 1)] + [swell(x, ease((152.0 - x) / 11.0)) for x in (142.5, 144.0, 145.5, 147.0, 148.5, 150.0, 151.0, 152.0)]
    cov += [cover(171.4, -27.0), cover(171.5, -27.0, True), cover(175.7, -27.0, True), cover(175.8, -27.0),
            cover(190.0, -26.4), cover(193.6, -24.8, inset=.3), cover(196.0, -20.6, inset=.8), cover(197.0, -16.5, inset=1.4)]
    w.add("furniture", skin(cov, 40))
    # trigger guard, square in front with ribs for a finger
    outer = pts((770, 488, 2), (826, 502, 6), (862, 545, 6), (874, 620, 4), (868, 700, 2), (856, 770, 2), (849, 790, 2.5), (862, 815, 1.5), (1010, 818, 2), (1255, 822, 6), (1345, 800, 8),
                (1420, 772, 4), (1470, 700, 2), (1440, 560, 2), (1330, 470, 2), (900, 470, 2))
    hole = pts((930, 590, 6), (948, 540, 6), (1000, 506, 5), (1070, 508, 3), (1262, 530, 2), (1322, 556, 4), (1350, 610, 5), (1348, 690, 6), (1316, 742, 6), (1260, 766, 7),
               (1030, 762, 6), (962, 735, 8), (932, 670, 8))
    w.add("furniture", plate(outer, -6.3, 6.3, 2.0, holes=[hole]))
    for i in range(7):
        py = 592 + i * 25
        px = float(np.interp(py, [590, 620, 700, 770], [873, 874, 868, 856]))
        w.add("furniture", block(X(px) - .5, X(px) + .55, Y(py + 13), Y(py), -4.6, 4.6, .4))

    # the grip: finger grooves in front, the hump of the back strap behind
    grip = pts((769, 327, 6), (2105, 325, 1.2), (2128, 362, 2.4), (2112, 398, 1.2), (2046, 420, 4), (1990, 452, 6), (1962, 510, 5), (1951, 560, 8), (1957, 606, 8), (1982, 700, 9), (2014, 800, 9), (2040, 862, 2), (2083, 942, 6), (2122, 1002, 8),
               (2176, 1102, 9), (2218, 1202, 9), (2242, 1300, 5), (2244, 1345, 3), (2228, 1385, 3), (2186, 1424, 3),
               (2150, 1432, 1), (1722, 1434, 2),
               *[(x, y, 1.4) for x, y in ((1698, 1432), (1681, 1415), (1661, 1391), (1645, 1368), (1634, 1346), (1631, 1328), (1634, 1308), (1635, 1292), (1629, 1272),
                                         (1622, 1248), (1612, 1222), (1601, 1198), (1586, 1173), (1562, 1159), (1547, 1146), (1544, 1128), (1548, 1112), (1551, 1094),
                                         (1552, 1074), (1545, 1056), (1535, 1034), (1522, 1008), (1506, 993), (1484, 981), (1475, 966), (1477, 948), (1481, 932),
                                         (1483, 912), (1478, 892), (1470, 872), (1461, 848), (1450, 826), (1438, 802))],
               (1425, 782, 5), (1392, 770, 5), (1352, 700, 2), (1330, 540, 1), (1250, 532, 1), (1010, 505, 2), (769, 498, 6))
    w.add("furniture", plate(grip, -15.0, 15.0, 5.0, segs=5))
    # the stippled panel on each side, standing a little proud, with a second one to the back strap
    panel = pts((1560, 728, 2), (1620, 714, 2), (1700, 704, 1), (1868, 696, 2), (1905, 735, 3), (1960, 860, 4), (2000, 955, 4), (2068, 1098, 4), (2132, 1210, 3),
                (2150, 1262, 2), (2132, 1290, 1), (1780, 1294, 2), (1748, 1262, 2), (1682, 1122, 3), (1640, 990, 3), (1570, 780, 3))
    for s in (1, -1):
        w.add("grip", side_plate(panel, 15.0, .22, s, .2, sink=1.6))
        w.mark("stipple", s, panel, .55, depth=.17, dirt=False)
        w.mark("outline", s, panel, .35, depth=.25)
        w.mark("outline", s, pts((1876, 1124, 0), (2004, 1124, 0), (2018, 1140, 0), (2018, 1200, 0), (2004, 1214, 0), (1876, 1214, 0), (1862, 1200, 0), (1862, 1140, 0)), .45, depth=.3)
        w.mark("text", s, "FOP", X(1940), Y(1170), 3.6, depth=.3)
        for q in (((1463, 843), (1523, 853), (1560, 937), (1487, 923)), ((1533, 1020), (1597, 1030), (1630, 1120), (1560, 1107)),
                  ((1597, 1193), (1660, 1207), (1700, 1297), (1627, 1283))):
            a, c, d, e = (np.array(p, float) for p in q)

            def at(u, v):
                top, low = a + (c - a) * u, e + (d - e) * u
                return (*(top + (low - top) * v), 0)

            w.mark("panel", s, pts(*[at(u, v) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]), depth=.55, soft=.18)
            for i in range(3):
                for j in range(4):
                    cell = [at((j + du) / 4, (i + dv) / 3) for du, dv in ((.14, .2), (.86, .2), (.86, .8), (.14, .8))]
                    w.mark("panel", s, pts(*cell), depth=-.45, soft=.12, dirt=False)
    # the back strap's squares coming round onto each side
    edge_y = [800, 862, 942, 1002, 1102, 1202, 1300, 1345, 1400]
    edge_x = [2014, 2040, 2083, 2122, 2176, 2218, 2242, 2244, 2215]
    for row in range(866, 1390, 20):
        for k in range(3):
            left, right = (float(np.interp(y, edge_y, edge_x)) - 20 - 20 * k for y in (row, row + 13))
            square = pts((left, row), (left + 13, row), (right + 13, row + 13), (right, row + 13))
            for s in (1, -1):
                w.mark("panel", s, square, depth=.7, soft=.07, dirt=False)
    # ribs down the back strap
    back_y, back_x = [800, 862, 942, 1002, 1102, 1202, 1300], [2014, 2040, 2083, 2122, 2176, 2218, 2242]
    for i in range(12):
        py = 868 + i * 37
        px = float(np.interp(py, back_y, back_x))
        for k in range(8):
            w.add("grip", block(X(px) - .55, X(px) + 1.2, Y(py + 20), Y(py), -8.5 + k * 2.2, -6.9 + k * 2.2, .35))
    w.add("dark", plate(pts((1735, 1420, .5), (2140, 1420, .5), (2140, 1437, .5), (1735, 1437, .5)), -12.6, 12.6, .3))

    for s in (1, -1):
        # pins through the frame
        for px, py, r in ((1243, 372, 2.0), (1226, 452, 2.2)):
            w.add("dark", button(X(px), Y(py), 14.95, r, s, .35, .3, seg=24))
        w.add("dark", button(X(1905), Y(627), 14.7, 2.0, s, .4, .3, seg=20))
        # the raised seat of the takedown tab and the tab with its grooves
        w.add("furniture", side_plate(pts((836, 336, 1), (962, 336, 2), (1010, 448, 1), (880, 448, 2)), 14.9, .45, s, .3, sink=1.2))
        w.add("steel", side_plate(pts((884, 338, .7), (920, 336, .7), (936, 396, .7), (900, 404, .7)), 15.2, 1.1, s, .5, sink=1.2), group="takedown")
        for i in range(3):
            y0 = 348 + i * 16
            w.add("steel", side_plate(pts((887 + i * 3, y0, .2), (922 + i * 3, y0 - 2, .2), (924 + i * 3, y0 + 6, .2), (889 + i * 3, y0 + 8, .2)), 16.2, .45, s, .2, sink=.3), group="takedown")
    w.mark("outline", 1, [(41.8, -15.2), (70.2, -15.2), (70.2, -23.0), (41.8, -23.0)], .45, depth=.3)
    w.mark("text", 1, "MADE IN FISTFUL", 56, -17.4, 1.9, depth=.2)
    w.mark("text", 1, "PROP WORKS, VILLAGE", 56, -20.8, 1.9, depth=.2)

    # slide stop on the left, with its ridges and the fence below it
    stop = pts((1478, 332, 1), (1560, 338, 2), (1590, 356, 2), (1586, 392, 2.5), (1556, 405, 1), (1500, 405, 2.5), (1476, 384, 1.5))
    w.add("steel", side_plate(stop, 15.0, 1.7, -1, .7, sink=1.2), group="slide-stop")
    for py in (355, 372, 388):
        w.add("steel", side_plate(pts((1482, py, .2), (1582, py - 4, .2), (1582, py + 3, .2), (1482, py + 7, .2)), 16.6, .55, -1, .25, sink=.4), group="slide-stop")
    w.add("furniture", side_plate(pts((1442, 404, 1), (1470, 418, 3), (1520, 424, 3), (1575, 420, 3), (1618, 400, 1), (1612, 446, 2), (1458, 448, 3)), 14.9, 1.3, -1, .8, sink=1.2))

    # magazine catch behind the trigger guard
    catch = pts((1446, 688, 1), (1512, 676, 1), (1546, 748, 1), (1478, 762, 1))
    w.add("dark", side_plate(catch, 14.6, 2.2, -1, .7, sink=1.6), group="release")
    for i in range(4):
        dx = i * 16
        w.add("dark", side_plate(pts((1456 + dx, 694 - dx * .18, .2), (1463 + dx, 693 - dx * .18, .2), (1490 + dx, 750 - dx * .2, .2), (1483 + dx, 751 - dx * .2, .2)), 16.4, .55, -1, .2, sink=.4), group="release")

    flat = pts((1418, 692, 2), (1500, 676, 3), (1578, 684, 2), (1592, 746, 2), (1544, 752, 1), (1538, 768, 1), (1436, 772, 2))
    w.add("furniture", side_plate(flat, 14.9, .4, 1, .25, sink=1.4), group="release")
    w.mark("outline", 1, flat, .3, depth=.3)

    # ---- trigger, with its safety blade in the middle of its face
    shoe = pts((1262, 520, 1), (1268, 565, 3), (1283, 615, 4), (1281, 665, 5), (1266, 710, 5), (1244, 742, 2), (1254, 752, 1.5), (1294, 744, 3), (1324, 700, 5), (1343, 645, 4),
               (1350, 600, 2), (1340, 560, 2), (1326, 520, 1))
    w.add("furniture", plate(shoe, -4.4, 4.4, 1.6), group="trigger")
    blade = pts((1262, 590, .4), (1286, 620, 1), (1288, 664, 1), (1270, 712, 2), (1246, 744, .5), (1234, 736, 1), (1251, 700, 3), (1268, 655, 3))
    w.add("steel", plate(blade, -1.15, 1.15, .5), group="trigger")

    # ---- magazine: the box that leans with the grip, its floor plate with two more rounds, the top two on show
    levels = []
    for y in (-112.5, -70.0, -30.0, -14.0):
        c = mag_x(y)
        levels.append((c - 15.8, y + 4.0, c + 14.8, y - 4.0, 10.9))
    w.add("magazine", limb(levels, power=7, seg=36), group="magazine")
    floor = pts((1716, 1446, 1.5), (1800, 1456, 2), (2102, 1446, .5), (2134, 1456, 2), (2140, 1482, 1), (2136, 1572, 3), (2096, 1592, 3), (1860, 1668, 8), (1800, 1678, 4), (1752, 1662, 4),
                (1730, 1622, 3), (1732, 1560, 3), (1716, 1500, 1))
    w.add("magazine", plate(floor, -13.6, 13.6, 3.2), group="magazine")
    for s in (1, -1):
        w.mark("line", s, m((1736, 1470), (2130, 1466)), .55, depth=.35)
        w.mark("dot", s, X(1855), Y(1528), 1.0, depth=.6)
    for y in (-42.0, -55.0, -68.0, -81.0):  # holes down the back to count the rounds by
        c = mag_x(y + 4.0)
        w.add("dark", lathe([(c - 16.2, 0), (c - 16.2, 1.7, .2), (c - 15.0, 1.7, .2), (c - 15.0, 0)], (0, y + 4.0, 0), "x", seg=14), group="magazine")
    for s in (1, -1):  # the lips that hold the top round
        w.add("magazine", block(mag_x(-13) - 14.5, mag_x(-13) + 3.0, -15.0, -11.6, *sorted((s * 6.0, s * 10.2)), .7), group="magazine")
    for i in range(2):
        br, bl = cartridge(29.6, 19.15, 4.95, 4.82, 4.5, x=mag_x(-12) - 14.6, y=-11.8 - i * 6.6, z=(1.5, -1.5)[i], seg=24)
        w.add("accent", br, group="rounds")
        w.add("copper", bl, group="rounds")

    # ---- what is seen once the slide is off: the four rails, the locking block, the ejector and the trigger bar on top of
    # the frame, and under the slide the breech face's pin and the plunger that holds the striker
    def low_box(x0, x1, y0, y1, z0, z1, r=.4):
        return block(x0, x1, y0, y1, z0, z1, r)

    for s in (1, -1):
        for x0, x1 in ((34.0, 48.0), (121.0, 134.0)):
            hidden(w, "steel", low_box(x0, x1, -11.9, -9.9, *sorted((s * 5.6, s * 8.6))))
    hidden(w, "dark", low_box(108.0, 120.0, -11.9, -9.6, -6.4, 6.4, .8))
    hidden(w, "steel", low_box(110.0, 116.0, -10.0, -8.8, -4.0, 4.0, .5))
    hidden(w, "steel", low_box(44.0, 49.0, -11.9, -6.0, -6.6, -5.0))
    hidden(w, "steel", low_box(56.0, 92.0, -11.9, -10.4, 5.4, 7.0))
    hidden(w, "dark", low_box(20.0, 30.0, -11.7, -10.9, -3.0, 3.0, .2))
    hidden(w, "steel", lathe([(REAR[0] - 1.6, 0), (REAR[0] - 1.6, 2.6, .4), (REAR[0] + .2, 2.6), (REAR[0] + .2, 0)], (62.0, 0, 1.5), "y", seg=16), group="slide")
    hidden(w, "dark", low_box(30.0, 56.0, REAR[0] - .5, REAR[0] + .2, -2.2, 2.2, .2), group="slide")

    # the round in the chamber, seen only when the slide throws it out
    brass, ball = cartridge(29.6, 19.15, 4.95, 4.82, 4.5, x=port0 + 1.0, y=0, z=0, seg=18)
    hidden(w, "accent", brass, group="chambered")
    hidden(w, "copper", ball, group="chambered")

    def hollows(P, N, zone):
        """The long soft dish on each side above the panel, where a thumb rests."""
        u, v = (P[..., 0] - X(1680)) / 21.0, (P[..., 1] - Y(606)) / 8.5
        dish = np.clip(1 - u * u - v * v, 0, 1) ** 2
        return np.where((np.abs(N[..., 2]) > .45) & (np.abs(P[..., 2]) > 13.0), -3.0 * dish, 0)

    w.relief, w.relief_dirt = hollows, .07
    w.ao_samples = 192  # long flat faces under the slide show the grain of a coarse shadow bake
    w.seams = [(121.0, 131.0)]  # where the dust cover runs into the side of the frame

    w.opened = dict(slide=(0, 600, 0), barrel=(0, 1100, 0), recoil=(0, 1600, 0), chambered=(0, 2100, 0))
    w.sockets = dict(takedown=(X(910), Y(370), 0), grip=(X(1850), Y(850), 0), support=(X(1830), Y(880), 0), muzzle=(200.0, 0, 0), eject=(103.0, 6.0, 12), magazine=(mag_x(-114), -116.0, 0),
                     sight=(X(1975), Y(40), 0), trigger=(X(1270), Y(660), 0), slide=(X(1850), Y(120), 0), catch=(X(1530), Y(370), -16), selector=(sx, sy, -15))
    return w
