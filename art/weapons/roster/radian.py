"""Radian Model 1 in .223 Wylde with the 14.5 inch barrel, in Radian Brown, at true size.

Measured from a side picture of the rifle and photographs of the other side. The receivers are hollow and every part
that comes apart or moves is its own group, so the rifle can be opened at its front pin.
"""
import math

import numpy as np

from kit import Weapon, band, lathe, loft, mirror_z, pin, plate, rod, skin
from parts import Ref, block, button, cartridge, limb, lying, picatinny, side_plate, trigger, turned

FRONT_PIN = (427.0, -21.0)
REAR_PIN = (264.6, -21.0)


def rounded(cx, cy, rx, ry, n=20):
    return [(cx + rx * math.cos(a), cy + ry * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]


def onto(p0, p1):
    """How to lay a part modelled flat, as (x, distance from p0, height), on the side of the handguard from p0 to p1,
    both (z, y), going round anticlockwise seen from behind, so that its height faces away from the barrel."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    t = (p1 - p0) / np.linalg.norm(p1 - p0)         # (z, y) across the face
    out = np.array([t[1], -t[0]])                   # (z, y) out of it

    def place(v):
        x, u, d = v
        z, y = p0 + t * u + out * d
        return np.array([x, y, z])

    def turn(n):
        x, u, d = n
        z, y = t * u + out * d
        return np.array([x, y, z])

    return place, turn


def offset(poly, d):
    """A polygon grown by d."""
    p = np.array([q[:2] for q in poly], float)
    way = 1 if np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]) > 0 else -1
    e = np.roll(p, -1, 0) - p
    n = way * np.stack([e[:, 1], -e[:, 0]], 1) / np.linalg.norm(e, axis=1)[:, None]
    m = np.roll(n, 1, 0)
    return p + d * (n + m) / np.maximum(1 + (n * m).sum(1), .5)[:, None]


def mound(poly, h, slope, sink=.6):
    """A raised flat with flanks that run down into the face it stands on. poly is the flat on top, (x, u)."""
    rings = [[(x, u, z) for x, u in offset(poly, d)] for d, z in ((slope, -sink), (slope, 0.0), (slope * .5, h * .55), (slope * .16, h * .9), (0.0, h))]
    return skin(rings, 50, caps=(False, True))


def face(w, p0, p1, x0, x1, holes=(), notch=(), thick=1.8, zone="body", group="upper", bevel=.45):
    """One flat side of the handguard. `holes` are outlines of (x, distance from p0), and `notch` cuts into its front
    end, with its points in the order of that distance."""
    length = math.dist(p0, p1)
    outline = [(x0, 0, .3), (x1, 0, .3), *[(x, u, 1.6) for x, u in notch], (x1, length, .3), (x0, length, .3)]
    plate_ = plate(outline, -thick, 0, bevel, .3, holes=holes, segs=1, back="flat")
    w.add(zone, plate_.moved(*onto(p0, p1)), group=group)


def soft(corners, k=3):
    """A polygon with its corners (x, y, radius) rounded in k points each, to spend few triangles on many windows."""
    out, n = [], len(corners)
    for i, (x, y, r) in enumerate(corners):
        here = np.array([x, y], float)
        before, after = np.array(corners[i - 1][:2], float), np.array(corners[(i + 1) % n][:2], float)
        a = here + (before - here) / np.linalg.norm(before - here) * r
        b = here + (after - here) / np.linalg.norm(after - here) * r
        out += [(*((1 - t) ** 2 * a + 2 * t * (1 - t) * here + t * t * b), None) for t in np.linspace(0, 1, k)]
    return out


def slot(a, b, lo, hi, r=2.6):
    return soft([(a, lo, r), (b, lo, r), (b, hi, r), (a, hi, r)])


def lean(x, lo, hi, shift_lo, shift_hi, w=19.0, r=2.4):
    """A leaning window of the handguard: x of its rear edge, its two heights, and how far each edge stands forward."""
    return soft([(x + shift_lo, lo, r), (x + w + shift_lo, lo, r), (x + w + shift_hi, hi, r), (x + shift_hi, hi, r)])


def radian():
    w = Weapon("radian-model-1", "Radian Model 1")
    # pixels of the pictures, turned into millimetres from the butt and the bore
    full = Ref(112, 170.5, .4003)                  # the owner's picture, whole
    rec = Ref(-1584, 301.5, .13343)                # its receivers, three times as large
    sto = Ref(61.97, 254.9, .14211)                # its stock
    hgd = Ref(-3114, 331.5, .13343)                # the rear of the handguard
    muz = Ref(-4464, 331.5, .13343)                # the muzzle end
    mag = Ref(-3352, -278, .1001)                  # the magazine
    grp = Ref(-1584, -148.5, .13343)               # the pistol grip
    lft = Ref(2657.3, 56, .1616, flip=True)        # a photograph of the left side

    # ------------------------------------------------------------------ upper receiver: a hollow shell round the carrier
    BORE = 13.1
    ux0, uxp0, uxp1, ux1 = 237.0, 340.0, 417.0, 431.0
    TOP = 26.0
    right_out = [(9.0, -15.2), (14.2, -15.2), (15.8, -11.0), (15.8, 6.5), (16.9, 10.0), (16.9, 14.0), (13.2, 18.4), (12.4, 23.5), (10.4, TOP)]

    def arc(a0, a1, n=12):
        return [(BORE * math.cos(math.radians(a)), BORE * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]

    # the inside: the carrier's bore, with the channel of the charging handle above it, open below
    low = math.degrees(math.asin(9.0 / BORE))
    inner = [(9.0, -15.2), *arc(-90 + low, 62, 9), (6.0, 19.6), (-6.0, 19.6), *arc(118, 270 - low, 13), (-9.0, -15.2)]
    left_out = [(-z, y) for z, y in right_out]

    def ring(x, z_y):
        return [(x, y, z) for z, y in z_y]

    closed = right_out + left_out[::-1] + inner[::-1][1:-1]
    for a, b in ((ux0, uxp0), (uxp1, ux1)):
        w.add("body", skin([ring(a, closed), ring(b, closed)], 30), group="upper")
    # beside the ejection port the wall is in two pieces: over it, round the left side and the floor; and under it
    lo, hi = -1.5, 11.5
    port_top = [(16.9, hi), (16.9, 14.0), (13.2, 18.4), (12.4, 23.5), (10.4, TOP)] + left_out[::-1] + \
        [(-9.0, -15.2), *arc(270 - low, 118, 13), (-6.0, 19.6), (6.0, 19.6), (BORE * math.cos(math.radians(62)), BORE * math.sin(math.radians(62))), (math.sqrt(BORE ** 2 - hi ** 2), hi)]
    port_low = [(9.0, -15.2), (14.2, -15.2), (15.8, -11.0), (15.8, lo), (math.sqrt(BORE ** 2 - lo ** 2), lo), (BORE * math.cos(math.radians(-90 + low)), BORE * math.sin(math.radians(-90 + low)))]
    for piece in (port_top, port_low):
        w.add("body", skin([ring(uxp0, piece), ring(uxp1, piece)], 30), group="upper")
    w.add("body", *picatinny(297.0, 430.0, 31.1), group="upper")
    w.add("body", plate([(252, 25.0, 1.5), (297, 25.0, .5), (297, 33.9, .8), (256, 33.9, 2.5)], -10.4, 10.4, 1.0), group="upper")
    # the rail's foot, which closes the gap between shell and rail
    w.add("body", plate([(238, 22.5, .5), (431, 22.5, .5), (431, 26.4, .5), (238, 26.4, .5)], -9.4, 9.4, .6), group="upper")

    # raised frame of the port, the long ridge behind it and the deflector
    r = rec
    w.add("body", side_plate(r((950, 186, 6), (1556, 186, 8), (1556, 322, 3), (950, 322, 3)), 15.7, 1.6, 1, .8, holes=[r((964, 214, 8), (1540, 214, 10), (1540, 302, 2), (964, 302, 2))], sink=1.2), group="upper")

    def wall(y):
        return float(np.interp(y, [-11.0, 6.5, 10.0, 14.0, 18.4, 23.5], [15.8, 15.8, 16.9, 16.9, 13.2, 12.4]))

    across = ((0, 0), (.1, .62), (.24, 1), (.5, 1.04), (.76, 1), (.9, .62), (1, 0))

    def ridge(*stations, across=across):
        """A swell on the right wall. Each station: column, lower and upper row of the picture, height."""
        rings = []
        for u, bot, top, h in stations:
            ys = [r.y(bot + (top - bot) * t) for t, _ in across]
            ring = [(r.x(u), y, wall(y) - .5 + h * k) for (_, k), y in zip(across, ys)]
            rings.append(ring + [(r.x(u), ys[-1], wall(ys[-1]) - 1.8), (r.x(u), ys[0], wall(ys[0]) - 1.8)])
        w.add("body", skin(rings, 30), group="upper")

    # the band under the rail, which dips behind the lettering and rises again over the hollow
    ridge((398, 148, 122, .2), (430, 174, 108, 2.0), (700, 174, 108, 2.2), (770, 168, 108, 3.2), (830, 140, 108, 3.6), (962, 134, 108, 3.0),
          across=((0, 0), (.08, .95), (.3, 1.05), (.6, 1), (.86, .95), (.95, .7), (1, 0)))
    crisp = ((0, 0), (.14, 1), (.86, 1), (1, 0))

    def swell(*stations, w_=10.0):
        """A milled rise on the right wall: flat faced, sloped down to the wall at both edges, with a scoop cut into it.
        Station: column, lower and upper row, height of the face, width of both slopes in rows, depth and rows of the scoop."""
        rings = []
        for u, bot, top, face_z, sb, st, deep, lo, hi in stations:
            if not deep:
                lo, hi = np.linspace(bot - sb, top + st, 6)[[2, 3]]
                a, b = np.linspace(bot - sb, top + st, 6)[[1, 4]]
            else:
                a, b = lo + w_, hi - w_
            rows = [(bot, None), (bot - sb * .4, face_z - .7), (bot - sb, face_z), (a, face_z), (lo, face_z - deep), (hi, face_z - deep),
                    (b, face_z), (top + st, face_z), (top + st * .4, face_z - .7), (top, None)]
            ring = [(r.x(u), r.y(v), wall(r.y(v)) - .6 if z is None else z) for v, z in rows]
            rings.append(ring + [(r.x(u), r.y(top), wall(r.y(top)) - 2.0), (r.x(u), r.y(bot), wall(r.y(bot)) - 2.0)])
        w.add("body", skin(rings, 40), group="upper")

    # the housing of the forward assist swells out of the wall and is highest beside the port, where the deflector is
    swell((590, 346, 254, 18.0, 22, 16, 0, 0, 0), (640, 349, 241, 18.3, 22, 18, 0, 0, 0), (692, 352, 222, 18.8, 24, 20, 0, 0, 0),
          (736, 355, 198, 19.2, 24, 20, 0, 0, 0), (770, 357, 170, 19.7, 24, 22, 0, 0, 0), (800, 358, 150, 20.1, 24, 22, 0, 0, 0),
          (814, 358, 147, 20.2, 24, 20, .01, 262, 196), (832, 358, 145, 20.2, 24, 20, 3.4, 270, 186), (864, 358, 143, 20.2, 24, 20, 3.8, 292, 184),
          (904, 357, 142, 20.2, 24, 20, 3.8, 302, 184), (958, 356, 141, 20.2, 24, 20, 3.8, 306, 184))
    # the round collar at the rear, which ends in a quarter circle, and the upright band on it
    step = [(x, y) for x, y, _ in soft(r((212, 190, .4), (272, 190, .8), (278, 306, 3), (292, 362, 3), (330, 402, 3), (384, 412, .5), (212, 412, .5)), 5)]
    w.add("body", mound(step, 2.2, 2.4, sink=2.0).moved(lambda v: np.array([v[0], v[1], v[2] + 15.0]), lambda n: n), group="upper")
    w.add("body", side_plate(r((196, 176, 4), (296, 176, 6), (312, 250, 20), (340, 316, 30), (404, 404, 4), (196, 404, 4)), 15.4, 1.5, -1, 1.3, sink=1.2), group="upper")
    w.mark("line", -1, r((250, 180), (252, 232), (268, 262), (340, 340), (372, 356), (540, 358)), 1.3, depth=.5, soft=.45, reach=3)
    for s in (1, -1):
        # the long chamfered shelf along both sides, and the step over the front pin
        if s < 0:
            w.add("body", side_plate(r((196, 244, 2), (520, 244, 2), (548, 262, 1), (196, 262, 1)), 15.6, .9, s, .7, sink=1), group="upper")
        w.add("body", side_plate(r((1560, 190, 3), (1648, 190, 3), (1648, 300, 2), (1560, 340, 4)), 15.6, .7, s, .6, sink=1), group="upper")
        if s > 0:
            # the flat that runs back from the forward assist to the collar, and the thin ledge under the bar
            ridge((300, 326, 262, .6), (352, 330, 260, 1.2), (578, 332, 258, 1.2), (596, 320, 270, .3), across=((0, 0), (.3, 1), (.7, 1), (1, 0)))
        w.add("body", side_plate(r((1556, 405, 3), (1648, 405, 3), (1648, 430, 2), (1600, 432, 2)), 12.8, 1.8, s, 1.0, back=True), group="upper")
    # forward assist: a thick crowned head on a plunger, angled back and out, with a cut face
    ay, az = r.y(297), 17.8
    neck = r.x(590)
    knob = lambda zone, part: w.add(zone, turned(part, 24, (neck, ay, az), "y"), group="assist")
    end = neck - 15.6
    knob("steel", lathe([(end, 0), (end, 5.2, .5), (end + 1.4, 7.4, 1.3), (end + 6.4, 7.4, .6), (end + 6.8, 5.4, .3), (end + 8.0, 5.4, .2), (end + 8.2, 6.0, .3), (neck - 1.2, 6.0, .3),
                         (neck - 1.0, 6.9, .3), (neck + 1.5, 6.9, .3), (neck + 1.5, 0)], (0, ay, az), seg=14))
    bore = lathe([(neck + .2, 7.0), (neck + .2, 8.8, 1.2), (neck + 6.0, 8.8), (neck + 6.0, 7.0), (neck + .2, 7.0)], (0, ay, az), seg=18)
    w.add("body", turned(bore, 24, (neck, ay, az), "y"), group="upper")
    for k in range(3):
        a = math.radians(90 + 120 * k)
        c, s_ = math.cos(a), math.sin(a)
        q = plate([(end - .25, -.5, .1), (end + .4, -.5, .1), (end + .4, .5, .1), (end - .25, .5, .1)], .6, 4.6, .15, segs=1)
        knob("dark", q.moved(lambda v, c=c, s_=s_: np.array([v[0], ay + v[2] * c + v[1] * s_, az + v[2] * s_ - v[1] * c]), lambda n, c=c, s_=s_: np.array([n[0], n[2] * c + n[1] * s_, n[2] * s_ - n[1] * c])))
    # the lugs that carry the pins, under the shell
    for x, y in (FRONT_PIN, REAR_PIN):
        lug = [(x - 8, -15.0, 1), (x + 8, -15.0, 1), (x + 6, y - 3, 6), (x - 6, y - 3, 6)]
        w.add("body", plate(lug, -5.0, 5.0, .8, holes=[rounded(x, y, 3.4, 3.4, 12)]), group="upper")

    # dust cover, open and hanging on its hinge rod
    cy_ = r.y(335)
    w.add("steel", rod(r.x(958), r.x(1548), cy_, 1.6, 17.3, .4), group="cover")
    cov = lambda a, b, c, d, rr: r((a, b, rr), (c, b, rr), (c, d, rr), (a, d, rr))
    w.add("steel", plate(cov(968, 340, 1540, 448, 4), 16.2, 17.8, .6), group="cover")
    w.add("steel", side_plate(cov(984, 384, 1528, 430, 6), 17.8, .8, 1, .5, sink=.5), group="cover")
    w.add("steel", plate(cov(1228, 356, 1284, 440, 2), 17.4, 19.6, .7), rod(r.x(1232), r.x(1280), r.y(358), 2.0, 19.0, .5), group="cover")
    w.add("dark", button(r.x(1256), r.y(428), 19.6, 1.5, 1, .2, .15), group="cover")

    # ------------------------------------------------------------------ bolt carrier group, at its true length
    # hollow tail with the firing pin in it, the body, then the bolt head with its lugs
    w.add("bright", lathe([(292, 0), (292, 5.6), (262, 5.6, .3), (262, 9.4, .3), (264, 9.4, .2), (266, 12.6, .6), (312, 12.6, .3), (313, 11.6, .3), (318, 11.6, .3), (319, 12.6, .3), (416, 12.6, .5), (418, 10.2, .4), (418, 0)], (0, 0, 0), seg=24), group="bolt")
    w.add("steel", rod(264, 286, 0, 2.2, 0, .4, seg=10), lathe([(262.6, 0), (262.6, 3.6, .3), (265, 3.6, .3), (265, 0)], (0, 0, 0), seg=14), group="bolt")
    w.add("bright", lathe([(417, 0), (417, 9.6), (426, 9.6, .3), (427, 8.0, .2), (427, 0)], (0, 0, 0), seg=28), group="bolt")
    for k in range(7):
        a = math.radians(-60 + 45 * k)
        q = plate([(425.4, -1.9, .4), (433.2, -1.9, .4), (433.2, 1.9, .4), (425.4, 1.9, .4)], 7.0, 10.6, .4, segs=1)
        c, s_ = math.cos(a), math.sin(a)
        w.add("bright", q.moved(lambda v, c=c, s_=s_: np.array([v[0], v[1] * c + v[2] * s_, v[2] * c - v[1] * s_])), group="bolt")
    w.add("dark", lathe([(426.9, 0), (426.9, 4.8, .2), (427.6, 4.8, .2), (427.6, 0)], (0, 0, 0), seg=16), group="bolt")
    # gas key on top, with its two screws
    w.add("bright", plate([(330, 11.0, .5), (376, 11.0, .5), (376, 16.0, 1.5), (356, 16.2, .5), (330, 16.2, 1.5)], -3.6, 3.6, .8), group="bolt")
    w.add("steel", rod(374, 396, 14.0, 2.4, 0, .4, seg=12), group="bolt")
    for x in (338, 352):
        w.add("dark", lathe([(16.0, 0), (16.0, 2.4, .2), (16.7, 2.4, .2), (16.7, 0)], (x, 0, 0), "y", seg=12), group="bolt")
    # what shows in the port: the flat with its holes, and the notches that the forward assist pushes on
    def drum(u0, u1, top, bot, z):
        """A round step of the carrier as the port shows it: crowned from top to bottom, its ends broken."""
        rings = []
        for u, back in ((u0, 1.3), (u0 + 5, .25), (u0 + 12, 0.0), (u1 - 12, 0.0), (u1 - 5, .25), (u1, 1.3)):
            mid, half = (top + bot) / 2, (bot - top) / 2
            front = [(r.x(u), r.y(mid + half * t), z - back - 3.4 * t * t) for t in (1, .82, .55, .2, -.2, -.55, -.82, -1)]
            rings.append(front + [(r.x(u), r.y(top), 8.0), (r.x(u), r.y(bot), 8.0)])
        w.add("bright", skin(rings, 40), group="bolt")

    # the rear of the carrier, the raised collar over the cam pin and the front, parted by two turned grooves
    drum(968, 1192, 232, 300, 13.4)
    drum(1214, 1384, 218, 302, 14.6)
    drum(1402, 1538, 232, 300, 13.2)
    for u0, u1 in ((1186, 1220), (1378, 1408)):
        w.add("bright", plate(r((u0, 233, .3), (u1, 233, .3), (u1, 300, .3), (u0, 300, .3)), 8.0, 13.2, .4), group="bolt")
    for u, v, rr, z in ((1062, 264, 1.6, 13.5), (1140, 287, 1.7, 12.2), (1293, 243, 1.9, 14.2), (1293, 290, 1.6, 13.0)):
        w.add("dark", button(r.x(u), r.y(v), z, rr, 1, .15, .1, seg=14), group="bolt")
    for i in range(10):
        x = 314 + i * 2.4
        w.add("steel", block([(x, 1.0, 0), (x + 1.7, 1.0, 0), (x + .5, 5.6, 0), (x - .1, 5.6, 0)], 11.6, 13.1), group="bolt")

    # ------------------------------------------------------------------ charging handle: the channel arm and two wings
    u_ = [(5.6, 12.6), (5.6, 19.2), (-5.6, 19.2), (-5.6, 12.6), (-3.9, 12.6), (-3.9, 17.0), (3.9, 17.0), (3.9, 12.6)]
    w.add("steel", skin([[(x, y, z) for z, y in u_] for x in (252.0, 372.0)], 30), group="charge")
    t = [(240.5, 0, 0), (240.5, -22, 3), (244, -27.5, 2), (252, -28.5, 2), (257, -19, 3), (262, -12, 2), (268, -9, 1.5), (268, 9, 1.5), (262, 12, 2), (257, 19, 3), (252, 28.5, 2), (244, 27.5, 2), (240.5, 22, 3)]
    w.add("steel", lying(plate(t, 20.6, 26.2, 1.6)), group="charge")

    for k in (1, -1):
        latch = side_plate(r((216, 96, 3), (302, 92, 4), (304, 160, 3), (216, 162, 4)), 24.0, 6.0, k, 1.0, sink=2.5, back=True)
        w.add("steel", latch, group="charge")
        w.add("steel", side_plate(r((308, 96, 4), (378, 104, 8), (378, 150, 8), (308, 160, 4)), 21.0, 4.0, k, 1.4, sink=1.5, back=True), group="charge")
        for i in range(5):
            w.add("steel", side_plate(r((222 + i * 11, 98, .5), (228 + i * 11, 98, .5), (228 + i * 11, 156, .5), (222 + i * 11, 156, .5)), 30.0, .7, k, .25, sink=.3, segs=1), group="charge")

    # ------------------------------------------------------------------ handguard: eight flat sides with real windows
    HX0, HX1 = 431.0, 785.0
    pts = dict(top_r=(10.6, 24.5), up_r=(20.0, 9.5), low_r=(20.0, -8.5), bot_r=(12.0, -21.0))
    mirror = lambda p: (-p[0], p[1])
    sides = [(491, 501), (506, 538.5), (546, 578.5), (586, 618.5), (626, 658), (665.5, 698), (705.5, 737.5), (745.5, 776)]
    for s in (1, -1):
        def side_of(a, b):
            return (a, b) if s > 0 else (mirror(b), mirror(a))

        def f(a, b, holes, notch=()):
            length = math.dist(a, b)
            if s < 0:
                holes = [[(x, length - u, rr) for x, u, rr in h] for h in holes]
                notch = [(x, length - u) for x, u in notch][::-1]
            face(w, *side_of(a, b), HX0, HX1, holes, notch)

        def raised(a, b, outline, t, zone="body", slope=1.5):
            length = math.dist(a, b)
            part = mound([(x, u if s > 0 else length - u) for x, u in outline], t * .72, slope * 1.5)
            part = part.moved(lambda v, length=length: np.array([max(v[0], HX0 + .2), min(max(v[1], 0.0), length), v[2]]), lambda n: n)
            w.add(zone, part.moved(*onto(*side_of(a, b))), group="upper")

        def screw(a, b, x, u, t):
            length = math.dist(a, b)
            at = (x, u if s > 0 else length - u)
            w.add("dark", button(*at, t - 1.0, 2.5, 1, .5, .2, seg=8).moved(*onto(*side_of(a, b))), group="upper")
            ring = lathe([(0, 2.5), (0, 3.7, .5), (t, 3.7, .5), (t, 2.5), (0, 2.5)], (at[0], at[1], 0), "z", seg=8)
            w.add("body", ring.moved(*onto(*side_of(a, b))), group="upper")

        # side: the M-LOK slots
        f(pts["low_r"], pts["up_r"], [slot(a, b, 5.4, 12.7) for a, b in sides])
        # upper slant: windows that lean forward at the top, the last cut open to the front. t runs from the side face upwards
        f(pts["up_r"], pts["top_r"], [lean(492.4 + k * 21.8, .9, 12.6, 0, 3.4) for k in range(13)],
          notch=[(785.0, 1.4), (779.0, 3.4), (777.0, 6.8), (779.4, 10.6), (785.0, 12.6)])
        # lower slant: windows that lean the other way. t runs from the bottom face upwards
        f(pts["bot_r"], pts["low_r"], [lean(492.4 + k * 21.8, 3.4, 13.4, 1.9, 0) for k in range(13)],
          notch=[(785.0, 3.0), (779.4, 4.8), (777.0, 8.6), (779.0, 12.0), (785.0, 13.6)])
        # the sculpted rear: the ribs that carry the clamp screws, flared where they grow out of the side face
        low = math.dist(pts["bot_r"], pts["low_r"])
        for x in (449.8, 471.2):
            raised(pts["up_r"], pts["top_r"], [(x - 6.4, -.4), (x + 6.4, -.4), (x + 3.3, 3.4), (x + 3.3, 12.6), (x - 3.3, 12.6), (x - 3.3, 3.4)], 2.1)
            screw(pts["up_r"], pts["top_r"], x, 13.6, 1.2)
            raised(pts["bot_r"], pts["low_r"], [(x - 6.4, low + .4), (x - 3.3, low - 3.4), (x - 3.3, 3.0), (x + 3.3, 3.0), (x + 3.3, low - 3.4), (x + 6.4, low + .4)], 2.1)
            screw(pts["bot_r"], pts["low_r"], x, 2.2, 1.2)
        # the ridges along the edges of the side face, out of which all of them grow
        raised(pts["up_r"], pts["top_r"], [(432.0, -.2), (489.0, -.2), (485.0, 1.7), (432.0, 1.7)], 1.0, slope=1.4)
        raised(pts["bot_r"], pts["low_r"], [(432.0, low - 1.7), (485.0, low - 1.7), (489.0, low + .2), (432.0, low + .2)], 1.0, slope=1.4)
        # the long land behind them, the block between them and the ramp that runs down to the windows
        raised(pts["up_r"], pts["top_r"], [(431.6, .2), (442.6, .2), (445.6, 3.0), (445.6, 12.0), (431.6, 12.0)], 1.3, slope=2.0)
        raised(pts["up_r"], pts["top_r"], [(455.6, 1.6), (465.4, 1.6), (465.4, 11.0), (455.6, 11.0)], 1.1, slope=1.8)
        raised(pts["up_r"], pts["top_r"], [(477.0, .2), (492.0, .2), (480.0, 12.4), (477.0, 12.4)], 1.2, slope=1.9)
        raised(pts["bot_r"], pts["low_r"], [(431.6, 2.8), (445.6, 2.8), (445.6, low - 3.0), (442.6, low - .2), (431.6, low - .2)], 1.3, slope=2.0)
        raised(pts["bot_r"], pts["low_r"], [(455.6, 3.8), (465.4, 3.8), (465.4, low - 1.6), (455.6, low - 1.6)], 1.1, slope=1.8)
        raised(pts["bot_r"], pts["low_r"], [(477.0, 2.4), (480.0, 2.4), (492.0, low - .2), (477.0, low - .2)], 1.2, slope=1.9)
    face(w, pts["top_r"], mirror(pts["top_r"]), HX0, HX1)
    face(w, mirror(pts["bot_r"]), pts["bot_r"], HX0, HX1, [slot(a, b, 8.4, 15.6) for a, b in sides[1:]])
    w.add("body", *picatinny(431.0, 782.0, 31.1), group="upper")
    w.add("body", plate([(431, 22.0, .5), (783, 22.0, .5), (783, 25.6, .5), (431, 25.6, .5)], -9.6, 9.6, .5), group="upper")
    for s in (1, -1):
        # end of the rail, the lines along the side face, and the bosses of the four clamp bolts
        for y in (9.5, -8.5):
            w.add("body", rod(HX0 + .5, HX1 - .5, y, 1.0, s * 19.6, .5, seg=8), group="upper")

    # ------------------------------------------------------------------ barrel, gas block, gas tube
    w.add("steel", lathe([(431, 0), (431, 15.2, .6), (456, 15.2, .6), (457, 12.6, .4), (470, 12.6, .6), (470, 0)], (0, 0, 0), seg=24, scallop=12, scallop_depth=.8), group="upper")
    w.add("steel", lathe([(468, 0), (468, 11.4, .6), (512, 11.4, 2), (530, 9.0, 2), (660, 9.0, .5), (666, 9.6, .3), (700, 9.6, .3), (701, 8.6, .5), (786, 8.6, .5), (786, 0)], (0, 0, 0), seg=20), group="upper")
    w.add("steel", lathe([(666, 0), (666, 11.8, .6), (693, 11.8, .6), (693, 0)], (0, 0, 0), seg=24), group="upper")
    w.add("steel", plate([(668, 6.0, 1), (692, 6.0, 1), (692, 16.0, 2.5), (668, 16.0, 2.5)], -5.6, 5.6, 1.6), group="upper")
    w.add("steel", rod(431, 670, 13.6, 2.3, 0, .4, seg=10), group="upper")
    for i in range(3):
        x = 672 + i * 6.0
        w.add("dark", lathe([(x, 11.6), (x, 12.05, .1), (x + 1.6, 12.05, .1), (x + 1.6, 11.6)], (0, 0, 0), seg=10), group="upper")

    # ------------------------------------------------------------------ muzzle device: flash hider with three prongs
    m_ = muz
    prof = [(785.0, 0), (785.0, 10.2, .4), (m_.x(1462), 10.2, .4), (m_.x(1462), 13.0, 1.0), (m_.x(1500), 13.0, .6), (m_.x(1510), 10.6, .4), (m_.x(1534), 10.6, .3), (m_.x(1534), 9.2, .3),
            (m_.x(1578), 9.2, .3), (m_.x(1580), 12.0, .8), (m_.x(1640), 12.0, .8), (m_.x(1650), 9.8, .5), (m_.x(1705), 9.4, .3), (m_.x(1705), 4.6, .2), (m_.x(1640), 4.4), (m_.x(1640), 0)]
    w.add("steel", lathe(prof, (0, 0, 0), seg=16), group="upper")
    # the taper pin and its tongue, which lie along the lower flank of the muzzle device
    w.add("steel", block(m_((1512, 373, 0), (1596, 372, 0), (1612, 364, 0), (1628, 376, 0), (1612, 388, 0), (1596, 381, 0), (1512, 382, 0)), 9.0, 13.0), group="upper")
    for mid in (90, 270):                           # two prongs, so that daylight shows through the slot from the side
        a = np.radians(np.linspace(mid - 70, mid + 70, 9))
        prong = [(9.3 * math.cos(q), 9.3 * math.sin(q)) for q in a] + [(5.4 * math.cos(q), 5.4 * math.sin(q)) for q in a[::-1]]
        w.add("steel", skin([[(x, y, z) for z, y in prong] for x in (m_.x(1700), 851.4)] + [[(852.6, y * .94, z * .94) for z, y in prong]], 40), group="upper")
    for s in (1, -1):
        w.add("dark", button(m_.x(1610), -7.4, 10.8, 2.0, s, .4, .3, seg=4), group="upper")

    # ------------------------------------------------------------------ lower receiver: walls round an open top
    wall = r((192, 415, 1), (1040, 415, 0), (1040, 665, 0), (625, 665, 2), (600, 652, 3), (420, 658, 4), (396, 652, 6), (367, 583, 8), (318, 541, 6), (196, 535, 6))
    for s in (1, -1):
        w.add("body", side_plate(wall, 9.4, 2.4, s, 1.0, sink=0, back=True))
    well = r((1040, 415, 0), (1600, 415, 1), (1648, 432, 2), (1622, 500, 6), (1590, 512, 2), (1590, 640, 3), (1574, 780, 2), (1596, 792, 2), (1590, 808, 2), (1040, 904, 2))
    # the well in three levels, as the light falls on it: the floor of the pockets and of the J-shaped channel, the upper
    # the raised frame with its five pockets; left of the hooked groove the face stays flush with the receiver
    raised_frame = r((1236, 462, 2.0), (1564, 462, .8), (1572, 503, .8), (1574, 575, 1.2), (1566, 776, .8), (1586, 790, .5), (1052, 872, .8),
                     (1042, 692, 1.4), (1046, 676, .8), (1140, 676, 1.2), (1176, 700, 2.4), (1178, 760, 3.6), (1205, 782, 4.0), (1236, 762, 3.6))
    pockets = [r((1270, 512, 2.6), (1462, 512, 2.6), (1460, 614, 2.6), (1270, 630, 2.6)), r((1497, 512, 2.0), (1552, 512, 1.2), (1550, 608, 1.2), (1497, 606, 2.0)),
               r((1270, 672, 2.6), (1462, 656, 2.6), (1460, 778, 2.2), (1270, 804, 2.2)), r((1497, 652, 2.0), (1550, 649, 1.2), (1548, 760, 1.2), (1497, 768, 2.0)),
               r((1060, 690, 2.0), (1137, 690, 2.2), (1139, 826, 1.6), (1060, 842, 1.6))]
    for s in (1, -1):
        w.add("body", side_plate(well, 11.7, 0.1, s, .1, sink=2.0, back=True, segs=1))
        w.add("body", side_plate(raised_frame, 12.0, 1.7, s, 1.15, holes=pockets, sink=.8, segs=1))
    # the broad slope that runs down onto the flared lip
    for s in (1, -1):
        slope = mound([(r.x(u), r.y(v)) for u, v in ((1056, 874), (1556, 791), (1558, 798), (1058, 882))], 1.7, 3.0, sink=1.0)
        slope = slope.moved(lambda v: np.array([v[0], v[1], v[2] + 12.0]), lambda n: n)
        w.add("body", slope if s > 0 else mirror_z(slope))
    # flared mouth of the well
    lip = r((1022, 878, 1.5), (1592, 782, 1.5), (1604, 806, 2), (1030, 908, 2))
    for s in (1, -1):
        w.add("body", side_plate(lip, 12.6, 1.6, s, 1.2, sink=1.4, back=True))
    # the front face of the well, a solid wall with shallow ridges
    w.add("body", block(r((1540, 500, 0), (1584, 500, 0), (1584, 782, 0), (1540, 789, 0)), -10.5, 10.5))
    for i in range(7):
        w.add("body", block(r((1580, 505 + i * 40, 0), (1591, 511 + i * 40, 0), (1591, 523 + i * 40, 0), (1580, 527 + i * 40, 0)), -9.0, 9.0))
    # bosses of the front pin, the pin and the rear pin
    fx, fy = FRONT_PIN
    for s in (1, -1):
        boss = rounded(fx, fy, 7.4, 7.4, 24)
        w.add("body", side_plate(boss, 6.0, 7.6, s, 1.4, sink=0, back=True))
        w.add("steel", button(fx, fy, 13.6, 5.4, s, .7, .5, seg=24))
        w.add("copper", button(fx, fy, 14.3, 3.6, s, .5, .4, seg=20))
        w.add("dark", button(fx, fy, 14.8, 1.3, s, .1, .08, seg=8))
    w.add("steel", lathe([(-12, 0), (-12, 3.2, .4), (12, 3.2, .4), (12, 0)], (fx, fy, 0), "z", seg=14))
    rx_, ry_ = REAR_PIN
    for s in (1, -1):
        w.add("steel", button(rx_, ry_, 11.8, 5.0, s, .9, .5, seg=24), group="takedown")
        w.add("copper", button(rx_, ry_, 12.7, 3.6, s, .5, .4, seg=20), group="takedown")
        w.add("dark", button(rx_, ry_, 13.2, 1.2, s, .1, .08, seg=8), group="takedown")
    w.add("steel", lathe([(-10, 0), (-10, 3.0, .4), (10, 3.0, .4), (10, 0)], (rx_, ry_, 0), "z", seg=14), group="takedown")
    # trigger guard, built into the lower, and the flat skeleton trigger
    guard = r((622, 655, 1), (1042, 655, 1), (1042, 872, 2), (996, 916, 4), (828, 948, 6), (790, 930, 4), (696, 892, 6), (592, 912, 2), (622, 800, 6))
    w.add("body", plate(guard, -6.6, 6.6, 1.3, holes=[r((700, 672, 5), (1000, 668, 3), (1037, 700, 3), (1037, 850, 4), (995, 886, 5), (830, 912, 4), (800, 906, 2), (700, 858, 8), (664, 800, 6), (668, 730, 8))]))
    tr = r((754, 640, 0), (856, 640, 0), (850, 680, 1), (833, 700, 1), (819, 742, 1), (815, 779, 1.5), (818, 800, 1.5), (838, 833, .5), (854, 867, .8), (850, 876, .8), (825, 874, .8), (800, 862, 1), (779, 833, 1), (765, 804, 1.5), (758, 767, 1), (750, 725, 1), (746, 704, 1))
    w.add("steel", plate(tr, -3.0, 3.0, .45, holes=[r((765, 700, 1), (804, 688, 1), (812, 700, 1), (798, 775, 1.5), (794, 798, 1.5), (775, 800, 1.5), (767, 779, 1.5), (760, 721, 1))]), group="trigger")
    # hammer and its springs in the pocket, and the buffer's tip behind
    hm = [(303, -38, 2), (318, -38, 2), (320, -30, 3), (316, -16, 3), (308, -15.6, 2), (304, -22, 4)]
    w.add("steel", plate(hm, -3.6, 3.6, .8), group="hammer")
    for s in (1, -1):
        for i in range(3):
            z = s * (4.8 + i * 1.4)
            w.add("bright", lathe([(z - .35, 4.2), (z - .35, 4.9, .1), (z + .35, 4.9, .1), (z + .35, 4.2)], (309, -33, 0), "z", seg=6), group="hammer")
    w.add("steel", lathe([(-9.4, 0), (-9.4, 2.4, .3), (9.4, 2.4, .3), (9.4, 0)], (309, -33, 0), "z", seg=10), group="hammer")
    w.add("bright", lathe([(232, 0), (232, 11.6, .6), (241, 11.6, 1.5), (246, 7.0, 1.5), (246, 0)], (0, 0, 0), seg=24))
    # the pins of trigger and hammer, the small button under the bolt release, and both ends of the selector's axle
    for s in (1, -1):
        w.add("steel", button(r.x(766), r.y(592), 11.8, 2.2, s, .35, .2, seg=14))
    w.add("steel", button(309, -33, 11.8, 2.2, -1, .35, .2, seg=14))

    # ------------------------------------------------------------------ controls, right side
    # The lever is modelled on single shots, as a player carries it: the paddle down and the nub up. In the owner's
    # picture it is on safe, the paddle to the rear; a quarter turn further on, forward, is automatic.
    sx, sy = r.x(555), r.y(548)
    w.add("steel", button(sx, sy, 11.8, 6.6, 1, 1.8, .8, seg=24), group="selector")
    paddle = side_plate(r((448, 545, 6), (466, 532, 3), (520, 528, 2), (560, 538, 2), (560, 562, 2), (520, 574, 2), (466, 566, 3)), 13.4, 3.0, 1, 1.0, sink=1.2)
    w.add("steel", turned(paddle, 90, (sx, sy, 0)), group="selector")
    w.add("dark", button(sx, sy, 16.4, 1.6, 1, .2, .15, seg=12), group="selector")
    for dy in (-3.9, -1.9, 1.9, 3.9):
        flute = plate([(sx - 4.6, sy + dy - .45, .2), (sx + 4.6, sy + dy - .45, .2), (sx + 4.6, sy + dy + .45, .2), (sx - 4.6, sy + dy + .45, .2)], 13.0, 14.2, .25, segs=1)
        w.add("steel", turned(flute, 90, (sx, sy, 0)), group="selector")
    face_ = side_plate(r((454, 545, 4), (470, 536, 3), (512, 533, 3), (530, 550, 4), (512, 569, 3), (470, 564, 3)), 16.0, .5, 1, .3, sink=.5)
    w.add("copper", turned(face_, 90, (sx, sy, 0)), group="selector")
    # the right-hand bolt release under the port, a long paddle
    w.add("steel", side_plate(r((842, 424, 8), (964, 428, 4), (970, 450, 2), (1200, 452, 3), (1200, 490, 3), (968, 494, 2), (962, 508, 4), (842, 505, 10)), 11.8, 2.6, 1, 1.0, sink=1), group="bolt-catch")
    for i in range(5):
        w.add("steel", plate(r((852, 438 + i * 12.5, .3), (952, 438 + i * 12.5, .3), (952, 445 + i * 12.5, .3), (852, 445 + i * 12.5, .3)), 14.0, 14.9, .3, segs=1), group="bolt-catch")
    w.add("steel", button(r.x(920), r.y(534), 11.8, 2.4, 1, .9, .4, seg=14), group="bolt-catch")
    # magazine release: a ridged button in its fence
    w.add("body", side_plate(r((962, 505, 1.5), (1085, 505, 1.5), (1085, 632, 3), (962, 632, 3)), 11.4, 2.0, 1, 1.0, holes=[r((988, 510, 3), (1062, 510, 3), (1062, 624, 3), (988, 624, 3))]))
    w.add("steel", side_plate(r((996, 516, 9), (1056, 516, 9), (1056, 618, 9), (996, 618, 9)), 11.6, 2.6, 1, .9, sink=1.4), group="catch")
    for i in range(6):
        w.add("steel", plate(r((1004, 524 + i * 15, .3), (1048, 524 + i * 15, .3), (1048, 531 + i * 15, .3), (1004, 531 + i * 15, .3)), 13.8, 14.8, .3, segs=1), group="catch")

    w.add("copper", button(r.x(1026), r.y(567), 14.6, 2.0, 1, .6, .4, seg=14), group="catch")

    # ------------------------------------------------------------------ controls, left side, from the photograph
    l = lft
    w.add("steel", side_plate(l((462, 82, 5), (506, 74, 3), (545, 92, 5), (540, 148, 3), (516, 154, 2), (516, 214, 2), (532, 218, 3), (532, 246, 4), (472, 246, 4), (472, 216, 3), (486, 208, 2), (484, 152, 2), (462, 140, 4)), 12.0, 2.6, -1, .9, sink=1), group="bolt-catch")
    for i in range(5):
        w.add("steel", plate(l((470, 90 + i * 12, .3), (536, 90 + i * 12, .3), (536, 96 + i * 12, .3), (470, 96 + i * 12, .3)), -15.4, -14.4, .3, segs=1), group="bolt-catch")
    w.add("steel", button(l.x(501), l.y(232), 14.0, 2.4, -1, .9, .4, seg=14), group="bolt-catch")
    w.add("steel", side_plate(l((300, 256, 4), (322, 254, 2), (326, 264, 2), (448, 264, 2), (450, 252, 3), (568, 256, 6), (570, 316, 6), (520, 322, 4), (448, 318, 3), (444, 296, 3), (324, 296, 2), (322, 320, 3), (300, 318, 4)), 11.8, 2.8, -1, 1.0, sink=1), group="catch")
    for i in range(4):
        w.add("steel", plate(l((456, 265 + i * 13, .3), (516, 265 + i * 13, .3), (516, 272 + i * 13, .3), (456, 272 + i * 13, .3)), -15.4, -14.4, .3, segs=1), group="catch")
    ax_, ay_ = l.x(893), l.y(252)
    w.add("steel", button(ax_, ay_, 11.8, 6.6, -1, 1.8, .8, seg=24), group="selector")
    paddle = side_plate(l((880, 236, 3), (962, 236, 4), (1006, 242, 5), (1008, 270, 5), (968, 290, 3), (924, 286, 3), (890, 268, 3)), 13.4, 3.0, -1, 1.0, sink=1.2)
    w.add("steel", turned(paddle, 90, (ax_, ay_, 0)), group="selector")
    w.add("dark", button(ax_, ay_, 16.4, 1.6, -1, .2, .15, seg=12), group="selector")
    # three bullets in a row mark automatic, a quarter turn behind single
    for s, ref, (u, v) in ((1, r, (452, 505)), (-1, l, (990, 205))):
        for i in range(3):
            x, y, k = ref.x(u), ref.y(v) + (i - 1) * 3.2, 1 if s > 0 else -1
            w.mark("line", s, [(x - 2.4 * k, y - .9), (x + .6 * k, y - .9), (x + 2.4 * k, y), (x + .6 * k, y + .9), (x - 2.4 * k, y + .9), (x - 2.4 * k, y - .9)], .35, depth=.18)
    for u, v in ((580, 238), (712, 285)):
        w.add("steel", button(l.x(u), l.y(v), 11.8, 2.3, -1, .35, .2, seg=14))

    # ------------------------------------------------------------------ markings, made up, and the two safety pictures
    w.mark("text", 1, "FISTFUL  MODEL 1", r.x(595), r.y(140), 4.0, depth=.2)
    w.mark("text", 1, "AMBI", r.x(1160), r.y(570), 4.4, depth=.2)
    w.mark("text", -1, "FISTFUL", l.x(680), l.y(178), 5.0, depth=.25)
    w.mark("text", -1, "OF PROPS  .223 WYLDE", l.x(680), l.y(208), 2.4, depth=.18)
    for s, ref, safe, fire in ((1, r, (585, 478), (640, 550)), (-1, l, (864, 192), (815, 252))):
        for (u, v), crossed in ((safe, False), (fire, True)):
            x, y = ref.x(u), ref.y(v)
            k = 1 if s > 0 else -1
            w.mark("line", s, [(x - 3.2 * k, y - 1.7), (x + .8 * k, y - 1.7), (x + 3.4 * k, y), (x + .8 * k, y + 1.7), (x - 3.2 * k, y + 1.7), (x - 3.2 * k, y - 1.7)], .45, depth=.2)
            if crossed:
                w.mark("line", s, [(x - 1.8, y - 3.0), (x + .6, y + 3.0)], .5, depth=.2)

    # ------------------------------------------------------------------ pistol grip, moulded polymer
    g = grp
    #  the back strap's point and the front strap's, level by level as the side picture shows them, and half the width
    cuts = [((214, 640), (600, 649), 10.6), ((232, 662), (615, 668), 12.8),
            ((270, 695), (630, 722), 13.0), ((293, 748), (630, 776), 13.4), ((283, 798), (631, 840), 14.6), ((256, 834), (628, 892), 15.2), ((228, 882), (590, 908), 15.2),
            ((206, 932), (556, 952), 15.0), ((176, 1010), (524, 1040), 15.2), ((142, 1100), (498, 1124), 15.4), ((116, 1184), (478, 1204), 15.6),
            ((96, 1240), (456, 1288), 15.8), ((76, 1300), (437, 1356), 16.0), ((58, 1354), (432, 1396), 16.0), ((62, 1362), (452, 1434), 16.4), ((76, 1368), (432, 1456), 15.4)]
    # the grip itself, level by level down to the heel
    top = [((206, 540), (316, 537), 9.6), ((196, 556), (348, 556), 11.8), ((200, 590), (380, 596), 12.4), ((214, 636), (500, 642), 12.6)]
    levels = top + cuts[1:]
    w.add("grip", limb([(r.x(bu), r.y(bv), r.x(fu), r.y(fv), wd) for (bu, bv), (fu, fv), wd in levels], power=3.0, seg=24))
    # the shelf of the grip behind the trigger guard, under the receiver
    w.add("grip", plate(r((430, 642, 1), (600, 648, .5), (614, 690, 2.0), (430, 694, 1)), -12.2, 12.2, 3.0))
    for k, out in ((0, -1), (1, 1)):          # the sharp teeth of the back strap and of the front one
        us, vs = zip(*[c[k] for c in cuts[3:-2]])
        for v in range(int(vs[0]) + 10, int(vs[-1]) - 20, 24):
            u, u1 = np.interp(v, vs, us) - out * 2.5, np.interp(v + 14, vs, us) - out * 2.5
            w.add("grip", block(r((u, v, 0), (u1, v + 14, 0), (np.interp(v + 9, vs, us) + out * 2.6, v + 9, 0)), -4.5, 4.5))
    w.add("dark", plate(g((206, 926, 1), (340, 961, 1), (337, 976, 1), (203, 941, 1)), -6.0, 6.0, .5))
    pan = g((300, 405), (525, 445), (392, 905), (128, 868))
    for s in (1, -1):
        w.mark("checker", s, pan, 1.35, depth=.42, soft=2.2, cross=90, reach=3)
        # the line where the palm swell meets the textured sides
        w.mark("line", s, r((262, 846), (340, 868), (460, 880), (560, 866), (612, 848)), 1.6, depth=.35, soft=.8, reach=4)
    fronts, backs = [p[1] for p in cuts[9:17]], [p[0] for p in cuts[9:17]]
    for i in range(27):
        # ridges down the front and back straps, pressed into the sides beside them
        v = 940 + i * 16
        front_u = float(np.interp(v, [q[1] for q in fronts], [q[0] for q in fronts]))
        back_u = float(np.interp(v, [q[1] for q in backs], [q[0] for q in backs]))
        for side in (1, -1):
            w.mark("line", side, r((front_u - 22, v + 2), (front_u - 5, v + 6)), .7, depth=.45, reach=4)
            if v <= 1340:
                w.mark("line", side, r((back_u + 5, v + 2), (back_u + 22, v + 6)), .7, depth=.45, reach=4)

    # ------------------------------------------------------------------ magazine: the ribbed polymer 30-round one, windowed
    front = [(818, -140), (830, 430), (860, 700), (892, 930), (926, 1100), (962, 1210), (978, 1400)]
    rear = [(150, -140), (178, 520), (228, 800), (278, 1050), (330, 1300), (366, 1452)]
    body = [(*front[0], 1), *[(u, v) for u, v in front[1:]], (996, 1415, 2), (382, 1542, 2), *[(u, v) for u, v in rear[::-1][:-1]], (*rear[0], 1)]
    hole = mag((368, 560, 3), (390, 542, 3), (426, 548, 3), (512, 1184, 3), (494, 1214, 3), (466, 1208, 3))
    w.add("magazine", plate(mag(*[(p[0], p[1], p[2] if len(p) > 2 else 6) for p in body]), -10.8, 10.8, 1.3, holes=[hole]), group="magazine")
    w.add("dark", plate(mag((330, 520, 1), (480, 520, 1), (560, 1240, 1), (430, 1240, 1)), -5.0, 5.0, .4), group="magazine")
    floor = mag((362, 1456, 3), (996, 1346, 3), (1008, 1418, 6), (390, 1582, 6))
    w.add("magazine", plate(floor, -12.8, 12.8, 2.0), group="magazine")
    w.add("magazine", plate(mag((370, 1438, 1), (988, 1330, 1), (990, 1352, 1), (372, 1462, 1)), -11.8, 11.8, .6), group="magazine")
    for s in (1, -1):
        for q in (((466, 532), (744, 512), (772, 708), (494, 732)), ((500, 788), (776, 766), (804, 952), (532, 975)), ((540, 1028), (804, 1000), (828, 1190), (584, 1218)),
                  ((236, 540), (330, 536), (342, 750), (262, 758)), ((268, 800), (356, 792), (380, 1000), (306, 1012)), ((318, 1060), (412, 1048), (436, 1226), (362, 1240)),
                  ((772, 500), (814, 497), (834, 690), (794, 696))):
            w.add("magazine", side_plate(mag(*[(u, v, 2.2) for u, v in q]), 10.7, .8, s, .6, sink=.6, segs=1), group="magazine")
        for rib in (((790, 440), (818, 700), (852, 930), (888, 1100), (924, 1210), (940, 1320)), ((196, 470), (234, 700), (276, 920), (320, 1130), (364, 1360))):
            w.add("magazine", side_plate(band(mag(*[(u, v, 1) for u, v in rib]), 2.2, .6), 10.7, .7, s, .5, sink=.6, segs=1, back=True), group="magazine")
        # the window with its frame; the rounds show through it
        frame = mag((346, 552, 22), (382, 522, 22), (440, 530, 16), (532, 1192, 16), (500, 1236, 20), (452, 1228, 20))
        w.add("magazine", side_plate(frame, 10.7, .9, s, .6, holes=[hole], sink=.5), group="magazine")
        # the near row of rounds lying behind the window, and the follower under them
        for i in range(6):
            v = 600 + i * 100
            u = 398 + (v - 590) * .137
            y = mag((u, v))[0][1]
            w.add("accent", rod(mag((u - 46, v))[0][0], mag((u + 52, v))[0][0], y, 4.2, s * 7.0, .8, seg=6), group="rounds")
        w.add("steel", plate(mag((432, 1152, 1), (500, 1146, 1), (510, 1196, 1), (442, 1202, 1)), min(s * 6.0, s * 9.6), max(s * 6.0, s * 9.6), .5, segs=1), group="magazine")
        for bx in range(4):
            for i in range(3):
                for j in range(5):
                    u, v = 452 + bx * 86 + i * 20 + j * 3.4, 1345 - bx * 16 + j * 20 - i * 3.6
                    w.mark("panel", s, mag((u, v), (u + 12, v - 2), (u + 14, v + 12), (u + 2, v + 14)), depth=.5, reach=2)
    # the lips and the top round, seen in the open lower
    tx0, tx1 = 352.5, 416.0
    for s in (1, -1):
        w.add("magazine", side_plate([(tx0, -18.0, .6), (tx1 - 16, -18.0, .6), (tx1 - 20, -13.6, 1.5), (tx0, -13.0, 1)], 6.6, 1.4, s, .5, sink=1.0, back=True), group="magazine")
    brass, tip = cartridge(57.4, 44.7, 4.8, 3.2, 2.85, tx0 + 3, -14.0, 1.4, seg=10)
    w.add("accent", brass, group="rounds")
    w.add("accent", tip, group="rounds")

    # ------------------------------------------------------------------ buffer tube, castle nut and end plate
    w.add("steel", lathe([(178, 0), (178, 14.4), (236, 14.4), (236, 0)], (0, 0, 0), seg=30))
    w.add("steel", lathe([(184, 14.2), (184, 15.0, .3), (232, 15.0, .3), (232, 14.2)], (0, 0, 0), seg=30, scallop=6, scallop_depth=1.1))
    w.add("steel", lathe([(sto.x(1640), 0), (sto.x(1640), 16.4, .6), (sto.x(1712), 16.4, .6), (sto.x(1712), 0)], (0, 0, 0), seg=40, scallop=8, scallop_depth=1.0))
    w.add("steel", plate(sto((1690, 140, 3), (1752, 140, 4), (1752, 470, 8), (1728, 494, 4), (1690, 480, 3)), -13.4, 13.4, 1.2))
    for s in (1, -1):
        w.add("dark", button(sto.x(1716), sto.y(440), 13.4, 3.2, s, .3, .2, seg=14))

    # ------------------------------------------------------------------ stock: the skeleton collapsible one
    s_ = sto
    sc = lambda u, a, b, hz, rt, rb: (s_.x(u), (s_.y(a) + s_.y(b)) / 2, (s_.y(a) - s_.y(b)) / 2, hz, rt, rb)
    w.add("furniture", loft([sc(124, 134, 266, 19.0, 7, 2), sc(180, 138, 266, 19.4, 7, 2), sc(440, 141, 266, 19.4, 7, 2), sc(700, 143, 266, 19.4, 7, 2), sc(950, 145, 266, 19.4, 7, 2), sc(1100, 146, 266, 19.4, 7, 2), sc(1200, 147, 266, 19.4, 6.4, 2), sc(1280, 148, 266, 19.0, 6.4, 2), sc(1346, 148, 266, 18.4, 6.4, 2)], steps=2, cap=(1.2, 1.2), smooth=False), group="stock")
    # the wall across its front, where the tube goes in, so that an eye at the butt never looks into an empty shell
    w.add("furniture", plate([(178.6, -14.0, .6), (180.2, -14.0, .6), (180.2, 14.6, 3), (178.6, 14.6, 3)], -17.4, 17.4, .4, segs=1), group="stock")
    # under it the two walls with nothing between them but the slots, so that daylight shows through
    w.add("furniture", plate(s_((124, 260, 1), (1346, 260, 1), (1346, 356, 2), (124, 352, 2)), -19.2, 19.2, 1.6,
                             holes=[s_((215, 276, 1), (247, 276, 1), (247, 322, 1), (215, 322, 1)), s_((290, 278, 3), (506, 278, 3), (506, 318, 3), (290, 318, 3))]), group="stock")
    w.add("grip", plate(s_((68, 134, 4), (112, 130, 4), (128, 150, 4), (152, 520, 20), (170, 1102, 4), (112, 1106, 6), (104, 1000, 20), (90, 620, 60), (66, 300, 20)), -20.6, 20.6, 3.0), group="stock")
    w.add("furniture", plate(s_((112, 132, 2), (172, 136, 2), (196, 520, 8), (228, 1000, 6), (232, 1100, 2), (170, 1102, 2), (152, 520, 8)), -19.4, 19.4, 1.6), group="stock")
    web = s_((180, 345, 2), (1340, 352, 2), (1340, 470, 3), (1180, 486, 10), (1090, 540, 6), (940, 668, 6), (380, 1040, 6), (346, 1100, 8), (215, 1108, 4), (185, 900, 4))
    w.add("furniture", plate(web, -8.4, 8.4, 1.6, holes=[
        s_((306, 560, 14), (356, 520, 6), (402, 488, 4), (470, 420, 10), (828, 418, 8), (864, 470, 8), (850, 540, 10), (400, 866, 16), (320, 870, 10), (298, 810, 12)),
        s_((232, 548, 6), (272, 548, 6), (280, 790, 6), (240, 790, 6)),
        s_((462, 852, 8), (648, 716, 8), (672, 744, 8), (486, 878, 8)),
        s_((236, 1002, 8), (306, 1000, 8), (306, 1040, 8), (236, 1042, 8)),
        rounded(s_.x(345), s_.y(490), 4.6, 4.6, 16)]), group="stock")
    w.add("furniture", plate(s_((300, 440, 8), (395, 440, 8), (400, 540, 8), (300, 545, 4)), -11.0, 11.0, 1.4, holes=[rounded(s_.x(345), s_.y(490), 5.2, 5.2, 16)]), group="stock")
    # its thicker edges
    for path, wd in (([(230, 1096), (400, 1018), (940, 650), (1095, 530), (1200, 490), (1340, 478)], 4.6), ([(200, 560), (214, 900), (232, 1080)], 3.6)):
        w.add("furniture", plate(band(s_.curve(*path, n=3), wd, 1.4), -10.4, 10.4, 1.4), group="stock")
    # the sleeve over the tube and the two levers
    w.add("furniture", plate(s_((915, 470, 3), (1070, 362, 4), (1345, 362, 3), (1350, 500, 2), (1180, 505, 6), (1090, 556, 4), (940, 665, 4), (912, 640, 3)), -13.2, 13.2, 2.4), group="stock")
    w.add("furniture", plate(s_((508, 470, 4), (600, 430, 3), (750, 402, 3), (752, 376, 3), (950, 372, 3), (952, 412, 3), (866, 428, 2), (860, 478, 3), (828, 470, 2), (640, 512, 4), (526, 548, 4)), -10.6, 10.6, 1.6), group="stock")
    for i in range(7):
        u = 540 + i * 15
        w.add("furniture", plate(s_((u, 480 - i * 3, .5), (u + 8, 478 - i * 3, .5), (u + 14, 530 - i * 3, .5), (u + 6, 532 - i * 3, .5)), -11.4, 11.4, .4, segs=1), group="stock")
    for i in range(9):
        u, v = 935 + i * 16, 652 - i * 11
        w.add("furniture", plate(s_((u, v, .5), (u + 9, v - 6, .5), (u + 21, v + 9, .5), (u + 12, v + 15, .5)), -8.8, 8.8, .5, segs=1), group="stock")
    w.add("steel", button(s_.x(788), s_.y(410), 10.6, 3.4, 1, .6, .4, seg=16), button(s_.x(788), s_.y(410), 10.6, 3.4, -1, .6, .4, seg=16), group="stock")
    for s in (1, -1):
        for u0, v0, u1, v1 in ((932, 278, 1148, 320),):
            w.add("dark", side_plate(s_((u0, v0, 4), (u1, v0, 4), (u1, v1, 4), (u0, v1, 4)), 19.3, .2, s, .15, sink=.8), group="stock")
        w.mark("slot", s, s_.x(718), s_.y(303), 51.0, 3.4, depth=.3, soft=.25, reach=2)
        w.mark("text", s, "FP  CAGE 1X23", s_.x(718), s_.y(303), 2.4, depth=.4, reach=3)

    w.sockets = dict(grip=(g.x(345), g.y(610), 0), support=(575.0, 0, 0), muzzle=(852.6, 0, 0), eject=(378.0, 5.0, 15), magazine=(384.0, -100.0, 0),
                     sight=(330.0, 42.0, 0), charge=(248.0, 23.0, 0), trigger=(r.x(792), r.y(800), 0), catch=(l.x(502), l.y(112), -15), pivot=(fx, fy, 0),
                     # the lever's axle, and where the right thumb finds the left paddle on single and on automatic
                     selector=(ax_, ay_, 0),
                     # the bolt release on the right, over the magazine button, where the trigger finger reaches it
                     paddle=(r.x(890), r.y(466), 15.5))
    w.sockets.update({"lever": (ax_, ay_ - 15.0, -16.5), "lever-auto": (ax_ + 8.0, ay_ - 11.0, -16.5)})
    return w
