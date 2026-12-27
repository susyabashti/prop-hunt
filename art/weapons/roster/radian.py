"""Radian Model 1 in .223 Wylde with the 14.5 inch barrel, in Radian Brown, at true size.

Measured from a side picture of the rifle and photographs of the other side. The receivers are hollow and every part
that comes apart or moves is its own group, so the rifle can be opened at its front pin.
"""
import math

import numpy as np

from kit import Weapon, band, lathe, loft, mirror_z, pin, plate, rod, skin
from roster import ar15
from parts import Ref, block, button, cartridge, endwall, limb, lying, picatinny, side_plate, trigger, turned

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


def ease(e):
    e = min(1.0, max(0.0, e))
    return e * e * (3 - 2 * e)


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
    inner = [(9.0, -15.2), *arc(-90 + low, 62, 11), (6.0, 19.6), (-6.0, 19.6), *arc(118, 270 - low, 13), (-9.0, -15.2)]
    # The left wall, from a photograph: a long flat sunk panel leans in from the height of the bore up to the band under the rail
    left_side = [(9.0, -15.2), (13.4, -15.2), (15.5, -8.0), (15.8, 5.5), (12.2, 19.1), (13.9, 19.5), (12.6, 23.5), (10.4, TOP)]
    left_out = [(-z, y) for z, y in left_side]

    def ring(x, z_y):
        return [(x, y, z) for z, y in z_y]

    def shell(a, b, z_y, crease):
        """One stretch of the hollow receiver: the outline runs round the outside and back along the inside."""
        for inward in (False, True):
            part = skin([ring(a, z_y), ring(b, z_y)], crease, inward=inward)
            left_ = min(z for _, _, z in part.v)
            if sum(n[2] for v, n in zip(part.v, part.n) if v[2] < left_ + .01) < 0:      # the wall farthest left has to look left
                return part

    # behind the port the right wall is cut back under the rail, comes out to a ridge at the height of the bore and goes in again
    right_rear = [(9.0, -15.2), (13.5, -15.2), (13.7, -14.4), (16.5, -2.9), (13.8, 6.2), (13.3, 13.0), (13.0, 18.4), (12.4, 23.5), (10.4, TOP)]
    for a, b, side in ((ux0, uxp0, right_rear), (uxp1, ux1, right_out)):
        whole = side + left_out[::-1] + inner[::-1][1:-1]
        w.add("body", shell(a, b, whole, 13), group="upper")
        if a == ux0:  # its back face, round the carrier and the handle: seen only once the rifle is open
            w.add("body", endwall(a, whole), group="upper")
    # beside the ejection port the wall is in two pieces: over it, round the left side and the floor; and under it
    lo, hi = -1.5, 11.5
    port_top = [(16.9, hi), (16.9, 14.0), (13.2, 18.4), (12.4, 23.5), (10.4, TOP)] + left_out[::-1] + \
        [(-9.0, -15.2), *arc(270 - low, 118, 13), (-6.0, 19.6), (6.0, 19.6), (BORE * math.cos(math.radians(62)), BORE * math.sin(math.radians(62))), (math.sqrt(BORE ** 2 - hi ** 2), hi)]
    port_low = [(9.0, -15.2), (14.2, -15.2), (15.8, -11.0), (15.8, lo), (math.sqrt(BORE ** 2 - lo ** 2), lo), (BORE * math.cos(math.radians(-90 + low)), BORE * math.sin(math.radians(-90 + low)))]
    for piece in (port_top, port_low):
        w.add("body", shell(uxp0, uxp1, piece, 13), group="upper")
    w.add("body", *picatinny(301.6, 430.0, 31.1), group="upper")
    w.add("body", plate([(252, 25.0, 1.5), (280, 25.0, .5), (280, 31.2, 1.2), (256, 31.2, 2.0)], -10.5, 10.5, 1.0), group="upper")
    w.add("body", plate([(279, 25.0, .5), (296.6, 25.0, .5), (296.6, 31.1, .3), (279, 31.1, .3)], -9.6, 9.6, .5, segs=1), group="upper")
    w.add("body", block([(296, 25.0, 0), (302, 25.0, 0), (302, 28.0, 0), (296, 28.0, 0)], -8.2, 8.2), group="upper")
    # the rail's foot, which closes the gap between shell and rail
    w.add("body", plate([(238, 22.5, .5), (431, 22.5, .5), (431, 26.4, .5), (238, 26.4, .5)], -9.4, 9.4, .6), group="upper")

    # raised frame of the port, the long ridge behind it and the deflector
    r = rec
    w.add("body", side_plate(r((950, 186, 6), (1556, 186, 8), (1556, 322, 3), (950, 322, 3)), 15.7, 1.6, 1, .8, holes=[r((964, 214, 8), (1540, 214, 10), (1540, 302, 2), (964, 302, 2))], sink=1.2), group="upper")

    def wall(y):
        """How far out the right wall stands behind the port."""
        return float(np.interp(y, [-14.4, -2.9, 6.2, 13.0, 18.4, 23.5], [13.7, 16.5, 13.8, 13.3, 13.0, 12.4]))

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
    ridge((300, 158, 108, 2.4), (400, 163, 108, 2.6), (440, 170, 108, 2.8), (480, 173, 108, 2.8), (735, 174, 108, 2.8), (762, 168, 108, 2.9), (790, 152, 108, 3.1), (815, 141, 108, 3.3), (840, 138, 108, 3.4), (962, 137, 108, 3.4),
          across=((0, 0), (.08, .95), (.3, 1.05), (.6, 1), (.86, .95), (.95, .7), (1, 0)))
    # The housing of the forward assist: a box that leans out to the rear, square to its plunger, and runs in towards the
    # wall. Then the deflector stands out of it as a wedge: a steep face to the rear, a rounded ridge, and a hollow front
    # that falls away to the port. Under both runs the bar of the housing.
    # Station: column; lower edge, top of the bar, foot and head of the outer face, root under the rail; height of bar and of face
    rings = []
    for u, vb, vm, vl, vt, vr, zb, zf, soft_ in (
            (581, 346, 316, 296, 254, 238, 28, 28.5, 0), (606, 347, 316, 296, 247, 231, 26.4, 26.9, 0), (640, 349, 315, 295, 237, 222, 24.5, 25, 0), (680, 351, 314, 294, 220, 206, 22.5, 23, 0),
            (715, 353, 312, 293, 198, 188, 21.1, 21.5, 0), (738, 354, 311, 292, 183, 172, 20.4, 20.7, 0), (753, 355, 310, 291, 173, 162, 20.1, 20.4, 0), (790, 357, 309, 284, 160, 150, 19.8, 28.3, .6),
            (806, 359, 308, 262, 158, 148, 19.7, 30.6, .8), (813, 359, 308, 255, 157, 146, 19.7, 31.2, 1), (820, 360, 308, 252, 157, 146, 19.6, 31.2, 1), (827, 360, 308, 252, 157, 146, 19.6, 30.6, 1),
            (842, 360, 308, 257, 157, 146, 19.5, 28, 1), (862, 361, 308, 265, 157, 146, 19.4, 25.2, 1), (885, 363, 308, 275, 157, 145, 19.2, 22.5, 1), (912, 364, 308, 287, 157, 144, 19, 20.4, 0.8), (936, 366, 308, 297, 157, 143, 18.8, 19.2, 0.4), (958, 367, 308, 301, 157, 142, 18.6, 18.5, 0)):
        lean_ = min(1.0, max(0.0, (640 - u) / 59.0)) * 49 / 12.5       # how far the end face leans, in columns per millimetre
        root, k = wall(r.y(vr)), soft_
        ring = [(vb + 1, 13.6), (vb, zb - 1.3), (vb - 3, zb - .4), (vb - 8, zb), (vm, zb), (vl + 4 * k, zf - .4 - 2.2 * k), (vl - 1 * k, zf - .15 - .75 * k), (vl - 7 - 4 * k, zf),
                ((vl + vt) / 2, zf), (vt + 6 + 6 * k, zf), (vt + 2, zf - .3 - .7 * k), (vt - 3, zf - 1.3 - 1.3 * k), (vr, root + .2), (vr - 2, root - 2)]
        rings.append([(r.x(u - lean_ * (zf - z)), r.y(v), z) for v, z in ring])
    w.add("body", skin(rings, 30), group="upper")
    # the thin ledge under it, with its pin hole
    w.add("body", side_plate(r((534, 377, .5), (846, 377, .5), (846, 384, .5), (534, 384, .5)), 14.4, 1.2, 1, .3, sink=.6, segs=1), group="upper")
    w.add("dark", button(r.x(671), r.y(369), 14.9, .4, 1, .15, .1, seg=10), group="upper")
    # The round collar at the rear: a barrel shape whose front edge falls to the wall in a band that bends forward and runs out
    # over the pin. Its lower end is part of the lower receiver.
    def collar(v):
        return float(np.interp(v, [176, 200, 235, 270, 305, 345, 385, 415, 450, 500, 540], [15.4, 17.2, 18.4, 18.9, 18.8, 18.3, 17.0, 15.7, 14.4, 12.9, 12.0]))

    def wall_left(y):
        return float(np.interp(y, [-15.2, -8.0, 5.5, 19.1], [13.4, 15.5, 15.8, 12.2]))

    def collars(rows, inside, group, side=1):
        rings = []
        for v, u0, u1, low_ in rows:
            z, y = collar(v), r.y(v)
            rings.append([(r.x(189), y, inside), (r.x(189), y, z - 1.0), (r.x(196), y, z), (r.x(u0), y, z), (r.x(u1), y, low_), (r.x(u1), y, inside)])
        w.add("body", skin([[(x, y, z * side) for x, y, z in ring] for ring in rings], 22), group=group)

    collar_rows = ((172, 282, 315), (200, 282, 315), (235, 282, 315), (270, 282, 315), (285, 282, 316), (303, 283, 323), (325, 289, 340), (345, 299, 354), (365, 313, 369), (385, 332, 384), (400, 355, 393), (412, 390, 399))
    collars([(v, u0, u1, wall(r.y(v)) + .06) for v, u0, u1 in collar_rows], 11.5, "upper")
    collars([(v, u0, u1, wall_left(r.y(v)) + .06) for v, u0, u1 in collar_rows], 11.5, "upper", -1)
    for s in (1, -1):
        # the front swells out until it is flush with the handguard
        back_ = [(13.4, -14.9), (15.7, -11.0), (15.7, 6.5), (16.8, 10.2), (16.8, 14.0), (13.1, 18.4), (12.3, 23.6)]
        front_ = [(15.8, -14.9), (19.9, -8.6), (19.9, 9.4), (19.9, 9.6), (17.4, 13.6), (14.4, 18.4), (11.2, 23.6)]
        if s < 0:                                   # on the left it is a long wedge that ends in a step
            back_ = [(13.4, -14.9), (15.4, -8.0), (16.8, -3.9), (16.8, 8.7), (16.4, 10.2), (14.7, 18.4), (12.8, 23.6)]
        hidden = [(11.0, 23.6), (12.0, 18.4), (13.6, 12.0), (13.6, -11.0), (13.0, -14.9)]
        w.add("body", skin([[(x, y, s * z) for z, y in list(q) + hidden] for x, q in ((419.0 if s > 0 else 388.0, back_), (431.2, front_))], 24), group="upper")
        w.add("body", side_plate(r((1556, 405, 3), (1648, 405, 3), (1648, 430, 2), (1600, 432, 2)), 12.8, 1.8, s, 1.0, back=True), group="upper")
    # forward assist: a thick crowned head on a plunger, angled back and out, with a cut face
    ay, az = r.y(300), 20.6
    neck = r.x(556)
    knob = lambda zone, part: w.add(zone, turned(part, 24, (neck, ay, az), "y"), group="assist")
    end = neck - 11.4
    knob("steel", lathe([(end, 0), (end, 5.4, .5), (end + 1.4, 7.4, 1.0), (end + 5.0, 7.4, .5), (end + 6.0, 5.3, .3), (neck + 5, 5.3, .3), (neck + 5, 0)], (0, ay, az), seg=18))
    for k in range(3):
        a = math.radians(90 + 120 * k)
        c, s_ = math.cos(a), math.sin(a)
        q = plate([(end - .25, -.5, .1), (end + .4, -.5, .1), (end + .4, .5, .1), (end - .25, .5, .1)], .6, 4.6, .15, segs=1)
        knob("dark", q.moved(lambda v, c=c, s_=s_: np.array([v[0], ay + v[2] * c + v[1] * s_, az + v[2] * s_ - v[1] * c]), lambda n, c=c, s_=s_: np.array([n[0], n[2] * c + n[1] * s_, n[2] * s_ - n[1] * c])))
    # the lugs that carry the pins, under the shell: seen only once the rifle is open
    ar15.lugs(w, FRONT_PIN, REAR_PIN, "upper")

    # dust cover, open and hanging on its hinge rod
    cy_ = r.y(335)
    w.add("steel", rod(r.x(958), r.x(1548), cy_, 1.6, 17.3, .4), group="cover")
    # it hangs from its rod and leans out by forty degrees, as it does when nothing pushes it
    def cov(a, b, c, d, rr):
        return [(r.x(u), cy_ - (v - 335) * .13343 * 1.28, q) for u, v, q in ((a, b, rr), (c, b, rr), (c, d, rr), (a, d, rr))]

    c_, s_ = math.cos(math.radians(38)), math.sin(math.radians(38))
    hang = lambda part: part.moved(lambda v: np.array([v[0], cy_ + (v[1] - cy_) * c_ + (v[2] - 17.3) * s_, 17.3 - (v[1] - cy_) * s_ + (v[2] - 17.3) * c_]),
                                   lambda n: np.array([n[0], n[1] * c_ + n[2] * s_, n[2] * c_ - n[1] * s_]))
    cover = lambda zone, *parts: w.add(zone, *map(hang, parts), group="cover")
    cover("steel", plate(cov(968, 338, 1540, 448, 5), 16.6, 17.9, .5))
    cover("steel", side_plate(cov(984, 374, 1524, 436, 5), 17.8, .9, 1, .6, sink=.5))
    cover("steel", rod(r.x(972), r.x(1536), cy_ - 3.0, .8, 18.0, .3, seg=8))
    cover("steel", plate(cov(1228, 352, 1284, 440, 2), 17.6, 19.8, .7), rod(r.x(1232), r.x(1280), cy_ - 1.6, 2.0, 18.6, .5))
    cover("dark", button(r.x(1256), cy_ - 14.6, 19.8, 1.5, 1, .2, .15))

    # ------------------------------------------------------------------ bolt carrier group, at its true length
    # hollow tail with the firing pin in it, the body, then the bolt head with its lugs
    w.add("bright", lathe([(292, 0), (292, 9.4), (240, 9.4, .3), (240, 12.6, .7), (312, 12.6, .3), (313, 11.6, .3), (318, 11.6, .3), (319, 12.6, .3), (416, 12.6, .5), (418, 10.2, .4), (418, 0)], (0, 0, 0), seg=18), group="bolt")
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
        w.add("steel", side_plate(r((212, 86, 1.5), (262, 86, 1), (262, 160, 1), (212, 160, 1.5)), 24.0, 5.4, k, .6, sink=2.5, back=True, segs=1), group="charge")
        w.add("dark", side_plate(r((258, 92, 1), (306, 92, 1), (306, 154, 1), (258, 154, 1)), 24.0, 3.6, k, .4, sink=2.5, back=True, segs=1), group="charge")
        w.add("steel", side_plate(r((302, 86, 1.5), (374, 86, 1.5), (374, 158, 1.5), (302, 158, 1.5)), 22.0, 6.2, k, .9, sink=2.5, back=True, segs=2), group="charge")
        w.add("copper", side_plate(r((311, 94, 1), (366, 94, 1), (366, 150, 1), (311, 150, 1)), 28.0, .35, k, .2, sink=.4, segs=1), group="charge")
        w.add("steel", side_plate(r((370, 104, 2), (404, 102, 2), (416, 116, 2), (416, 140, 2), (404, 152, 2), (370, 150, 2)), 19.0, 5.6, k, 1.0, sink=1.5, back=True, segs=1), group="charge")
        for i in range(5):
            w.add("steel", side_plate(r((215 + i * 9.4, 88, .4), (219.6 + i * 9.4, 88, .4), (219.6 + i * 9.4, 158, .4), (215 + i * 9.4, 158, .4)), 29.3, .8, k, .2, sink=.3, segs=1), group="charge")

    # ------------------------------------------------------------------ handguard: eight flat sides with real windows
    HX0, HX1 = 431.0, 785.0
    pts = dict(top_r=(10.6, 24.5), up_r=(20.0, 9.5), low_r=(20.0, -8.5), bot_r=(12.0, -21.0))
    mirror = lambda p: (-p[0], p[1])
    JOINT = 491.2                                   # where the milled rear of the handguard goes over into its windows
    sides = [(491.6, 501), (506, 538.5), (546, 578.5), (586, 618.5), (626, 658), (665.5, 698), (705.5, 737.5), (745.5, 776)]
    for s in (1, -1):
        def side_of(a, b):
            return (a, b) if s > 0 else (mirror(b), mirror(a))

        def f(a, b, holes, notch=()):
            length = math.dist(a, b)
            if s < 0:
                holes = [[(x, length - u, rr) for x, u, rr in h] for h in holes]
                notch = [(x, length - u) for x, u in notch][::-1]
            face(w, *side_of(a, b), HX0, HX1, holes, notch)

        def f_front(a, b, holes, notch):
            length = math.dist(a, b)
            if s < 0:
                holes = [[(x, length - u, rr) for x, u, rr in h] for h in holes]
                notch = [(x, length - u) for x, u in notch][::-1]
            face(w, *side_of(a, b), JOINT - .9, HX1, holes, notch)

        # side: the M-LOK slots
        f(pts["low_r"], pts["up_r"], [slot(a, b, 5.4, 12.7) for a, b in sides])
        # upper slant: windows that lean forward at the top, the last cut open to the front. t runs from the side face upwards
        f_front(pts["up_r"], pts["top_r"], [lean(492.6 + k * 21.8, 1.4, 13.4, 0, 3.4) for k in range(13)],
          notch=[(785.0, 1.4), (779.0, 3.4), (777.0, 6.8), (779.4, 10.6), (785.0, 12.6)])
        # lower slant: windows that lean the other way. t runs from the bottom face upwards
        f_front(pts["bot_r"], pts["low_r"], [lean(492.6 + k * 21.8, 3.4, 13.4, 1.9, 0) for k in range(13)],
          notch=[(785.0, 3.0), (779.4, 4.8), (777.0, 8.6), (779.0, 12.0), (785.0, 13.6)])
        # The milled rear. On both slants a deep hollow is cut round the ribs that carry the clamp bolts, and between the ribs a
        # low block is left standing. Seen from the outside: (x, distance from the lower edge of the slant, depth).
        for a, b, lower in ((pts["up_r"], pts["top_r"], False), (pts["bot_r"], pts["low_r"], True)):
            length, deep = math.dist(a, b), 3.3
            lo_, hi_ = (-9.0, length - 1.5) if lower else (1.5, 14.4)
            slant = lambda t: min(1.0, max(0.0, (t - 1.5) / 12.0)) if not lower else 1 - min(1.0, max(0.0, (t - 1.5) / 12.0))

            def depth(x, t):
                crest = 484.6 + 5.8 * slant(t)
                hollow = min(ease((x - 444.6) / 1.9), ease((crest - x) / 3.8), ease((t - lo_) / 1.7), ease((hi_ - t) / 1.7))
                ribs_ = max(ease(1 - (abs(x - c) - 2.95) / 2.1) for c in (451.0, 472.4))
                mid = min(ease(1 - (abs(x - 461.9) - 2.5) / 2.4), ease(1 - (abs(t - (8.2 if lower else 9.2)) - (2.2 if lower else 2.8)) / 2.3)) * .82
                return -deep * hollow * (1 - max(ribs_, mid))

            def start(x):
                """The lower edge, which lies higher over the bolts than under the windows."""
                return 3.4 * ease((JOINT - x) / 15.0) if lower else 0.0

            xs = [HX0 + .1, 444.6, 445.5, 446.5, 447.3, 448.05, 453.95, 455.2, 456.8, 458.2, 459.4, 464.4, 465.6, 467.0, 468.2, 469.45, 475.35, 476.8, 478.4]
            ts = [.7, 1.4, 4.2, 5.0, 5.9, 8.2, 10.4, 11.4, 12.4, 13.2, 14.0] if lower else [1.5, 2.3, 3.2, 4.2, 5.4, 6.4, 9.2, 12.0, 12.8, 13.6, 14.4]
            rings = []
            for i in range(len(xs) + 4):
                ring = []
                for t in [None, *ts, length]:
                    if i < len(xs):
                        x = xs[i]
                    else:
                        crest = 484.6 + 5.8 * slant(t if t is not None else 0.0)
                        x = [crest - 3.8, crest - 1.9, crest, JOINT][i - len(xs)]
                    first = start(x)
                    q = first if t is None else first + (t - 0.0) * (length - first) / length
                    ring.append((x, q, depth(x, q) + .04))
                rings.append(ring + [(ring[-1][0], length, -5.4), (ring[0][0], ring[0][1], -5.4)])
            part = skin(rings, 40).moved(*onto(a, b))
            w.add("body", part if s > 0 else mirror_z(part), group="upper")
            # the bolts' holes in the upper and lower end of the ribs
            for c in (451.0, 472.4):
                t = 5.2 if lower else 14.0
                hole = plate([(c + 3.3 * math.cos(q), t + 1.7 * math.sin(q), None) for q in np.linspace(0, 2 * math.pi, 14, endpoint=False)], -1.0, .12, .1, segs=1, back=False).moved(*onto(a, b))
                w.add("dark", hole if s > 0 else mirror_z(hole), group="upper")
    face(w, pts["top_r"], mirror(pts["top_r"]), HX0, HX1)
    under = lambda x: 3.4 * ease((JOINT - x) / 15.0)
    slope_ = (np.array(pts["low_r"]) - np.array(pts["bot_r"])) / math.dist(pts["bot_r"], pts["low_r"])
    w.add("body", skin([[(x, pts["bot_r"][1] + under(x) * slope_[1], z) for z in (k, -k)] + [(x, pts["bot_r"][1] + under(x) * slope_[1] + 1.6, z) for z in (-k, k)]
                        for x in (HX0 + .1, 476.2, 480.0, 484.0, 488.0, JOINT) for k in (pts["bot_r"][0] + under(x) * slope_[0],)], 40), group="upper")
    face(w, mirror(pts["bot_r"]), pts["bot_r"], JOINT, HX1, [slot(a, b, 8.4, 15.6) for a, b in sides[1:]])
    w.add("body", block([(429.8, 22.0, 0), (431.8, 22.0, 0), (431.8, 28.0, 0), (429.8, 28.0, 0)], -8.0, 8.0), group="upper")
    w.add("body", *picatinny(431.6, 782.0, 31.1), group="upper")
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
    prof = [(785.0, 0), (785.0, 10.2, .4), (789.5, 10.2, .4), (789.6, 9.4), (790.0, 12.0, .3), (791.0, 12.9, .3), (793.3, 13.2, .3), (795.7, 11.6, .3), (795.9, 9.3, .2), (800.2, 9.3, .2), (800.4, 11.7, .4),
            (808.0, 11.7, .4), (815.0, 10.2, .4), (815.2, 9.4, .2), (823.0, 9.4, .3), (823.0, 4.6, .2), (814.4, 4.4), (814.4, 0)]
    w.add("steel", lathe(prof, (0, 0, 0), seg=16), group="upper")
    # the taper pin and its tongue, which lie along the lower flank of the muzzle device
    w.add("steel", block(m_((1470, 373, 0), (1596, 372, 0), (1612, 364, 0), (1628, 376, 0), (1612, 388, 0), (1596, 381, 0), (1470, 382, 0)), 8.0, 11.9), group="upper")
    for mid in (90, 270):                           # two prongs, so that daylight shows through the slot from the side
        a = np.radians(np.linspace(mid - 70, mid + 70, 9))
        prong = [(9.3 * math.cos(q), 9.3 * math.sin(q)) for q in a] + [(5.4 * math.cos(q), 5.4 * math.sin(q)) for q in a[::-1]]
        w.add("steel", skin([[(x, y, z) for z, y in prong] for x in (m_.x(1700), 851.4)] + [[(852.6, y * .94, z * .94) for z, y in prong]], 40), group="upper")
    for s in (1, -1):
        w.add("dark", button(m_.x(1610), -7.4, 10.8, 2.0, s, .4, .3, seg=4), group="upper")

    # ------------------------------------------------------------------ lower receiver: walls round an open top
    # The right and the left wall end where the pocket of bolt release and magazine release begins.
    A = lambda *pts: l_((*[(.72 * p[0] - 106, .72 * p[1] + 5, *p[2:]) for p in pts],))      # a crop of the photograph of the left side
    l_ = lambda pts: lft(*pts)
    rear = r((625, 665, 2), (600, 652, 3), (420, 658, 4), (396, 652, 6), (367, 583, 8), (318, 541, 6), (196, 535, 6), (192, 415, 1))
    wall_r = r((822, 415, 0), (822, 482, 4), (838, 494, 4), (862, 504, 5), (884, 509, 3), (884, 538, 6), (898, 553, 4), (944, 554, 5), (955, 568, 4), (955, 604, 3), (930, 612, 3), (930, 665, 0))
    wall_l = [(A((925, 238))[0][0], r.y(415), 0), *A((925, 465, 1)), (r.x(930), A((925, 465))[0][1], 0), (r.x(930), r.y(665), 0)]
    PANEL = 14.7                                    # how far the raised part over the magazine stands out
    for s, edge in ((1, wall_r), (-1, wall_l)):
        w.add("body", side_plate(edge + rear, 9.4, 2.4, s, .8, sink=0, back=True))
        w.add("body", side_plate(r((800, 415, 0), (1130, 415, 0), (1130, 668, 0), (800, 668, 0)), 8.6, 1.2, s, .1, sink=0, back=True, segs=1))
    collars([(v, u0, u1, 11.87) for v, u0, u1 in ((416, 270, 392), (440, 268, 385), (470, 262, 372), (500, 250, 352), (534, 240, 330))], 10.5, "base")
    well = r((1040, 415, 0), (1600, 415, 1), (1600, 504, 2), (1580, 527, 6), (1548, 566, 12), (1547, 734, 6), (1562, 776, 3), (1586, 809, 2), (1040, 904, 2))
    # The well in three levels: the pockets, the ribs between them, and over both the raised part that comes down from the
    # receiver and ends in a tongue
    ribs = r((1251, 516, 2.2), (1262, 506, .5), (1497, 506, .5), (1497, 608, 4.5), (1538, 605, .8),
              (1539, 650, .8), (1497, 653, 4.5), (1497, 765, 4.5), (1558, 756, .5), (1562, 765, .5), (1050, 851, .8), (1048, 841, .5), (1137, 826, 4.0), (1132, 693, 4.0), (1062, 692, .5), (1060, 686, .5), (1156, 686, 3.0), (1166, 700, 3.0), (1166, 768, 4.0), (1190, 796, 4.0), (1226, 796, 4.0), (1251, 768, 4.0))
    pockets = [r((1270, 512, 2.6), (1462, 512, 2.6), (1460, 614, 2.6), (1270, 630, 2.6)),
               r((1270, 672, 2.6), (1462, 656, 2.6), (1460, 772, 2.2), (1270, 800, 2.2))]
    for s in (1, -1):
        w.add("body", side_plate(well, 11.7, 0.1, s, .1, sink=2.0, back=True, segs=1))
        w.add("body", side_plate(ribs, 12.0, .95, s, .7, holes=pockets, sink=.8, segs=1))
    tongue = r((1238, 520, 2.2), (1238, 762, 3.2), (1222, 784, 3.4), (1194, 784, 3.4), (1178, 762, 3.2), (1178, 706, 4.0), (1160, 676, 4.0), (930, 676, .5))
    raised_r = r((1085, 415, .6), (1596, 415, .6), (1646, 430, 2), (1628, 494, 4), (1590, 504, 1), (1252, 504, 2.2)) + tongue + \
        r((930, 640, 1), (948, 620, 2), (956, 634, 1), (1085, 634, 3), (1085, 498, .6), (1196, 498, 2.4), (1204, 473, 2.4), (1196, 446, 2.4), (1085, 446, .6))
    w.add("body", side_plate(raised_r, 12.0, PANEL - 12.0, 1, 1.0, sink=2.0, back=True))
    ledge = r.y(442)                                # on the left its top edge lies lower and leaves a dark ledge under the seam
    top_l = [(r.x(1646), ledge - .4, 2), (r.x(1600), ledge, .6), (A((925, 238))[0][0], ledge, .6)] + A( (925, 292, 1), (795, 292, 2.4), (775, 312, 2.4), (775, 358, .6), (606, 358, .6), (606, 338, 2.0), (590, 316, 2.0)) + [(r.x(1590), r.y(504), 1), (r.x(1628), r.y(494), 4)]
    low_l = A((607, 452, .6), (775, 452, .6), (792, 467, 2), (928, 467, .6)) + tongue[:0:-1]
    for part in (top_l, low_l):
        w.add("body", side_plate(part, 12.0, PANEL - 12.0, -1, 1.0, sink=2.0, back=True))
    for s in (1, -1):
        # where the raised part runs out on the receiver, over the trigger
        flare = [[(r.x(u), r.y(v), s * z) for v, z in ((v0, 11.0), (v0, h - .5), (v0 + 4, h), (662, h), (668, h - .8), (668, 11.0))] for u, v0, h in ((786, 652, 11.7), (840, 640, 12.5), (900, 632, 13.7), (938, 630, PANEL))]
        w.add("body", skin(flare, 40))
        # the broad slope that runs down onto the flared mouth
        mouth = []
        for u, k in ((1018, .05), (1024, .4), (1034, .8), (1048, 1.0), (1566, 1.0), (1576, .92), (1588, .72), (1598, .3), (1601, .05)):
            d = -(u - 1052) * .171
            at_front = 784 if u > 1575 else 0             # where the lip stands free its slope is cut away
            mouth.append([(r.x(u), r.y(max(v + d, at_front + (v - 840) * .02)), s * (11.6 + (z - 11.6) * k)) for v, z in ((840, 10.0), (840, 11.9), (866, 12.0), (875, 12.7), (880, 13.9), (882, 15.0), (902, 15.0), (907, 14.3), (907, 10.0))])
        w.add("body", skin(mouth, 28))
    w.add("body", plate(r((1562, 789, .6), (1600, 786, .8), (1601, 808, .8), (1562, 815, .6)), -11.6, 11.6, .7, segs=1))
    # The front of the well, a solid wall with rounded corners that sweeps forward at its top into the boss of the front pin
    # and steps out over the lip. Each level: row, where the flat side ends, where the front stands.
    front = []
    for v, c, f in ((494, 1590, 1628), (505, 1588, 1618), (516, 1584, 1599), (526, 1580, 1586), (538, 1564, 1575), (550, 1555, 1567), (566, 1549, 1562),
                    (734, 1547, 1562), (756, 1555, 1562), (773, 1562, 1580), (778, 1564, 1580), (780, 1564, 1569), (800, 1566, 1570)):
        half = [(1540, 11.7), (c, 11.7), (c + (f - c) * .55, 10.6), (c + (f - c) * .9, 9.2), (f, 7.6)]
        front.append([(r.x(u), r.y(v), z) for u, z in half] + [(r.x(u), r.y(v), -z) for u, z in half[::-1]])
    w.add("body", skin(front, 35))
    # and the ridges across it
    for v0, v1 in ((570, 583), (592, 623), (633, 663), (674, 705), (715, 749)):
        w.add("body", block(r((1558, v0 - 4, 0), (1569, v0, 0), (1569, v1 - 4, 0), (1561, v1 + 2, 0), (1558, v1 + 2, 0)), -7.8, 7.8))
    # bosses of the front pin, the pin and the rear pin
    fx, fy = FRONT_PIN
    def mint(s, x, y, z, rr, group="base"):
        """The flat head of a take-down pin: a dark ring round a grey face with a star on it."""
        w.add("dark", button(x, y, z - .7, rr + .55, s, .7, .3, seg=16), group=group)
        w.add("copper", button(x, y, z - .6, rr, s, .8, .5, seg=16), group=group)
        star = [(x + rr * (.55 if i % 2 == 0 else .23) * math.sin(i * math.pi / 5), y + rr * (.55 if i % 2 == 0 else .23) * math.cos(i * math.pi / 5)) for i in range(11)]
        w.mark("line", s, star, .4, depth=.25)

    for s in (1, -1):
        w.add("body", side_plate(rounded(fx, fy, 6.6, 6.6, 20), 6.0, 7.6, s, 1.4, sink=0, back=True))
        mint(s, fx, fy, PANEL + .1, 5.4)
    w.add("steel", lathe([(-12, 0), (-12, 3.2, .4), (12, 3.2, .4), (12, 0)], (fx, fy, 0), "z", seg=14))
    rx_, ry_ = REAR_PIN
    for s in (1, -1):
        mint(s, rx_, ry_, 12.6, 4.4, "takedown")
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
            w.add("bright", lathe([(z - .35, 4.2), (z - .35, 4.9, .1), (z + .35, 4.9, .1), (z + .35, 4.2), (z - .35, 4.2)], (309, -33, 0), "z", seg=6), group="hammer")
    w.add("steel", lathe([(-9.4, 0), (-9.4, 2.4, .3), (9.4, 2.4, .3), (9.4, 0)], (309, -33, 0), "z", seg=10), group="hammer")
    w.add("bright", lathe([(226, 0), (226, 11.6, .6), (235, 11.6, 1.5), (239.6, 7.0, 1.5), (239.6, 0)], (0, 0, 0), seg=24))
    # the pin of the trigger, which shows on both sides
    for s in (1, -1):
        w.add("steel", button(r.x(766), r.y(592), 11.8, 2.2, s, .35, .2, seg=14))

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
    w.add("steel", side_plate(r((842, 424, 8), (964, 428, 4), (970, 450, 2), (1200, 452, 3), (1200, 490, 3), (968, 494, 2), (962, 508, 4), (842, 505, 10)), 11.8, 2.6, 1, 1.0, back=True, sink=1), group="bolt-catch")
    for i in range(5):
        w.add("steel", plate(r((852, 438 + i * 12.5, .3), (952, 438 + i * 12.5, .3), (952, 445 + i * 12.5, .3), (852, 445 + i * 12.5, .3)), 14.0, 14.9, .3, segs=1), group="bolt-catch")
    w.add("steel", side_plate(r((891, 518, 10), (947, 518, 11), (947, 547, 11), (891, 547, 10)), 11.4, 2.6, 1, .8, back=True, sink=1), group="bolt-catch")
    # magazine release: a ridged button in the pocket
    w.add("steel", side_plate(r((996, 516, 9), (1056, 516, 9), (1056, 618, 9), (996, 618, 9)), 11.6, 2.6, 1, .9, sink=1.4), group="catch")
    for i in range(6):
        w.add("steel", plate(r((1004, 524 + i * 15, .3), (1048, 524 + i * 15, .3), (1048, 531 + i * 15, .3), (1004, 531 + i * 15, .3)), 13.8, 14.8, .3, segs=1), group="catch")

    w.add("copper", button(r.x(1026), r.y(567), 14.6, 2.0, 1, .6, .4, seg=14), group="catch")

    # ------------------------------------------------------------------ controls, left side, from the photograph
    l = lft
    # the bolt release: a smooth paddle that lies on the upper receiver, on a stem that runs down over the ledge
    w.add("steel", side_plate(l((484, 144, 1), (512, 144, 1), (512, 212, 2), (532, 216, 3), (532, 246, 4), (472, 246, 4), (472, 216, 3), (484, 212, 2)), 12.0, 2.4, -1, .7, back=True, sink=1), group="bolt-catch")
    w.add("steel", side_plate(l((467, 90, 3), (482, 72, 3), (546, 73, 4), (583, 108, 4), (580, 138, 3), (566, 150, 3), (472, 150, 3), (467, 140, 2)), 14.6, 3.2, -1, 1.5, back=True, sink=2.6), group="bolt-catch")
    w.mark("line", -1, l((458, 128), (458, 86), (478, 62), (549, 63), (592, 104), (592, 112)), 1.0, depth=.4, soft=.4, reach=3)
    w.add("steel", button(l.x(501), l.y(232), 14.0, 2.4, -1, .9, .4, seg=14), group="bolt-catch")
    w.add("steel", side_plate(l((300, 256, 4), (322, 254, 2), (326, 264, 2), (448, 264, 2), (450, 252, 3), (568, 256, 6), (570, 316, 6), (520, 322, 4), (448, 318, 3), (444, 296, 3), (324, 296, 2), (322, 320, 3), (300, 318, 4)), 11.8, 2.8, -1, 1.0, sink=1), group="catch")
    w.add("steel", side_plate(l((454, 258, 3), (514, 258, 3), (514, 302, 5), (506, 311, 4), (454, 311, 3)), 14.4, .9, -1, .5, sink=.6, segs=1), group="catch")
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
    for u, v in ((580, 238),):
        w.add("steel", button(l.x(u), l.y(v), 11.8, 2.3, -1, .35, .2, seg=14))

    # ------------------------------------------------------------------ markings, made up, and the two safety pictures
    w.mark("text", 1, "FISTFUL  MODEL 1", r.x(595), r.y(140), 3.9, depth=.32)
    w.mark("text", 1, "AMBI", r.x(1160), r.y(566), 4.2, depth=.32)
    w.mark("text", -1, "FISTFUL", l.x(680), l.y(177), 4.8, depth=.25)
    w.mark("text", -1, "OF PROPS  .223 WYLDE", l.x(680), l.y(211), 2.4, depth=.18)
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
    top = [((206, 541), (300, 539), 10.2), ((194, 552), (330, 552), 11.8), ((191, 590), (364, 594), 12.6), ((197, 630), (386, 634), 12.6), ((206, 644), (394, 647), 12.6), ((214, 652), (590, 653), 12.4), ((222, 660), (606, 660), 12.6)]
    levels = top + cuts[1:]
    w.add("grip", limb([(r.x(bu), r.y(bv), r.x(fu), r.y(fv), wd) for (bu, bv), (fu, fv), wd in levels], power=3.0, seg=24))
    for k, out in ((0, -1), (1, 1)):          # the sharp teeth of the back strap and of the front one
        us, vs = zip(*[c[k] for c in cuts[3:-2]])
        for v in range(int(vs[0]) + 10, int(vs[-1]) - 20, 24):
            u, u1 = np.interp(v, vs, us) - out * 2.5, np.interp(v + 14, vs, us) - out * 2.5
            w.add("grip", block(r((u, v, 0), (u1, v + 14, 0), (np.interp(v + 9, vs, us) + out * 2.6, v + 9, 0)), -4.5, 4.5))
    w.add("dark", plate(g((206, 926, 1), (340, 961, 1), (337, 976, 1), (203, 941, 1)), -6.0, 6.0, .5))
    pan = g((300, 405), (525, 445), (392, 905), (128, 868))
    for s in (1, -1):
        w.mark("checker", s, pan, 1.5, depth=.3, soft=5.0, cross=90, reach=3)
        # the line where the palm swell meets the textured sides
        w.mark("line", s, r((262, 846), (340, 868), (460, 880), (560, 866), (612, 848)), 3.0, depth=.25, soft=2.4, reach=4)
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
    w.add("magazine", plate(mag(*[(p[0], p[1], p[2] if len(p) > 2 else 6) for p in body]), -10.3, 10.3, 1.3, holes=[hole]), group="magazine")
    w.add("dark", plate(mag((330, 520, 1), (480, 520, 1), (560, 1240, 1), (430, 1240, 1)), -5.0, 5.0, .4), group="magazine")
    floor = mag((362, 1456, 1.5), (996, 1346, 1.5), (1010, 1424, 2.5), (384, 1580, 2.5))
    w.add("magazine", plate(floor, -12.8, 12.8, 1.2), group="magazine")
    w.add("magazine", plate(mag((370, 1438, 1), (988, 1330, 1), (990, 1352, 1), (372, 1462, 1)), -11.8, 11.8, .6), group="magazine")
    for s in (1, -1):
        # the ribs that stand round the sunk panels and the window
        panels = [mag(*[(u, v, 2.2) for u, v in q]) for q in (
            ((476, 532), (744, 512), (772, 708), (504, 732)), ((510, 788), (776, 766), (804, 952), (540, 975)), ((548, 1028), (804, 1000), (828, 1190), (584, 1218)),
            ((226, 540), (326, 536), (346, 750), (256, 758)), ((264, 800), (352, 792), (378, 1000), (302, 1012)), ((314, 1060), (400, 1048), (426, 1226), (358, 1240)))]
        net = mag((184, 460, 2), (822, 440, 2), (827, 500, 1), (851, 690, 1), (883, 920, 1), (917, 1100, 1), (952, 1210, 1), (964, 1334, 1), (370, 1438, 1), (336, 1290, 1), (286, 1050, 1), (236, 800, 1))
        w.add("magazine", side_plate(net, 10.2, 1.3, s, .6, holes=[*panels, hole], sink=.5, segs=1), group="magazine")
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
                    w.mark("panel", s, mag((u, v), (u + 13, v - 2), (u + 15, v + 13), (u + 2, v + 15)), depth=.8, reach=2)
    # the steps down the front and the back of its shell
    for line, way, rows in ((front, 1, (735, 975, 1205)), (rear, -1, (770, 1025, 1255))):
        along = lambda v: float(np.interp(v, [q[1] for q in line], [q[0] for q in line]))
        for v in rows:
            w.add("magazine", block(mag((along(v) - way * 12, v - 2, 0), (along(v) + way * 9, v, 0), (along(v + 90) + way * 5, v + 90, 0), (along(v + 190), v + 190, 0), (along(v + 190) - way * 12, v + 190, 0)), -9.6, 9.6), group="magazine")
    # the lips and the top round, seen in the open lower
    tx0, tx1 = 352.5, 416.0
    for s in (1, -1):
        w.add("magazine", side_plate([(tx0, -18.0, .6), (tx1 - 16, -18.0, .6), (tx1 - 20, -13.6, 1.5), (tx0, -13.0, 1)], 6.6, 1.4, s, .5, sink=1.0, back=True), group="magazine")
    brass, tip = cartridge(57.4, 44.7, 4.8, 3.2, 2.85, tx0 + 3, -14.0, 1.4, seg=10)
    w.add("accent", brass, group="rounds")
    w.add("accent", tip, group="rounds")

    # ------------------------------------------------------------------ buffer tube, castle nut and end plate
    w.add("steel", lathe([(178, 0), (178, 14.4), (236, 14.4), (236, 0)], (0, 0, 0), seg=30))
    w.add("steel", lathe([(181, 13.8), (181, 15.6, .4), (200.6, 15.6, .8), (200.6, 13.8), (181, 13.8)], (0, 0, 0), seg=40, scallop=10, scallop_depth=1.7))
    w.add("steel", lathe([(212.6, 14.2), (212.6, 14.9, .2), (213.4, 14.9, .2), (213.4, 14.2), (212.6, 14.2)], (0, 0, 0), seg=24))
    w.add("steel", lathe([(sto.x(1640), 0), (sto.x(1640), 16.4, .6), (sto.x(1712), 16.4, .6), (sto.x(1712), 0)], (0, 0, 0), seg=40, scallop=8, scallop_depth=1.0))
    w.add("steel", plate([(q[0] if q[0] < 233 else 237.4, *q[1:]) for q in sto((1690, 140, 3), (1752, 140, 1.5), (1752, 486, 1.5), (1728, 494, 2), (1690, 480, 3))], -13.4, 13.4, 1.2))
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
    w.add("furniture", plate(s_((300, 440, 8), (395, 440, 8), (400, 540, 8), (300, 545, 4)), -10.4, 10.4, 1.4, holes=[rounded(s_.x(345), s_.y(490), 5.2, 5.2, 16)]),
          lathe([(-11.8, 4.9), (-11.8, 7.6, .6), (11.8, 7.6, .6), (11.8, 4.9), (-11.8, 4.9)], (s_.x(345), s_.y(490), 0), "z", seg=16), group="stock")
    # the rims round the big opening and round the slot of the strut, between which the strut is sunk
    for hole_, wide in ((s_((306, 560, 5), (356, 520, 5), (402, 488, 4), (470, 420, 6), (828, 418, 6), (864, 470, 6), (850, 540, 8), (400, 866, 10), (320, 870, 8), (298, 810, 8)), 2.4), (s_((232, 548, 4), (272, 548, 4), (280, 790, 4), (240, 790, 4)), 1.4)):
        rim, hole_ = ([(*q, h[2]) for q, h in zip(offset(hole_, d), hole_)] for d in (wide, -.35))
        w.add("furniture", plate(rim, -9.5, 9.5, .6, holes=[hole_], segs=1), group="stock")
    # the fine ribs of the butt pad
    for i in range(58):
        v = 210 + i * 14.6
        u = float(np.interp(v, [140, 520, 1100], [128, 152, 170]))
        for s in (1, -1):
            w.mark("line", s, s_((u - 7, v), (u + 7, v)), .8, depth=.4, reach=3)
    # its thicker edges
    for path, wd in (([(230, 1096), (400, 1018), (940, 650), (1095, 530), (1200, 490), (1340, 478)], 4.6), ([(200, 560), (214, 900), (232, 1080)], 3.6)):
        w.add("furniture", plate(band(s_.curve(*path, n=3), wd, 1.4), -10.4, 10.4, 1.4), group="stock")
    # the sleeve over the tube and the two levers
    w.add("furniture", plate(s_((915, 470, 3), (1070, 362, 4), (1345, 362, 3), (1350, 500, 2), (1180, 505, 6), (1090, 556, 4), (940, 665, 4), (912, 640, 3)), -13.2, 13.2, 2.4), group="stock")
    w.add("furniture", plate(s_((508, 470, 4), (600, 430, 3), (750, 402, 3), (752, 376, 3), (950, 372, 3), (952, 412, 3), (866, 428, 2), (860, 478, 3), (828, 470, 2), (640, 512, 4), (526, 548, 4)), -10.6, 10.6, 1.6), group="stock")
    for i in range(7):
        u = 540 + i * 15
        w.add("furniture", block(s_((u, 480 - i * 3, 0), (u + 8, 478 - i * 3, 0), (u + 14, 530 - i * 3, 0), (u + 6, 532 - i * 3, 0)), -11.3, 11.3), group="stock")
    for i in range(9):
        u, v = 935 + i * 16, 652 - i * 11
        w.add("furniture", block(s_((u, v, 0), (u + 9, v - 6, 0), (u + 21, v + 9, 0), (u + 12, v + 15, 0)), -8.8, 8.8), group="stock")
    w.add("steel", button(s_.x(788), s_.y(410), 10.6, 3.4, 1, .6, .4, seg=16), button(s_.x(788), s_.y(410), 10.6, 3.4, -1, .6, .4, seg=16), group="stock")
    for s in (1, -1):
        for u0, v0, u1, v1 in ((932, 278, 1148, 320),):
            w.add("dark", side_plate(s_((u0, v0, 4), (u1, v0, 4), (u1, v1, 4), (u0, v1, 4)), 19.3, .2, s, .15, sink=.8), group="stock")
        w.mark("slot", s, s_.x(718), s_.y(303), 51.0, 3.4, depth=.3, soft=.25, reach=2)
        w.mark("text", s, "FP  CAGE 1X23", s_.x(718), s_.y(303), 2.4, depth=.4, reach=3)

    w.sockets = dict(grip=(g.x(345), g.y(610), 0), support=(575.0, 0, 0), muzzle=(852.6, 0, 0), eject=(378.0, 5.0, 15), magazine=(384.0, -100.0, 0),
                     sight=(330.0, 42.0, 0), charge=(248.0, 23.0, 0), trigger=(r.x(792), r.y(800), 0), catch=(l.x(502), l.y(112), -15), pivot=(fx, fy, 0), takedown=(*REAR_PIN, 13.4),
                     # the lever's axle, and where the right thumb finds the left paddle on single and on automatic
                     selector=(ax_, ay_, 0),
                     # the bolt release on the right, over the magazine button, where the trigger finger reaches it
                     paddle=(r.x(890), r.y(466), 15.5))
    # what only the show inspection sees once the rifle is open: the back of the barrel with its gas tube, and the round in it
    ar15.chamber(w, 429.4, 392.0, "upper")
    ar15.chambered(w, 427.8, 46)
    w.rides = {"upper": tuple(g for g in ar15.UPPER if any(group == g for _, group, _ in w.parts))}
    for zone, group, part in w.parts:  # what is in the dark until then: the carrier, and the walls round its bore
        if group == "bolt":
            part.inside = ar15.off_port
        elif group == "upper" and zone == "body" and not part.inside and max(v[0] for v in part.v) <= 432:
            part.inside = ar15.inward
    w.opened = {**dict.fromkeys(("upper", *w.rides["upper"]), (0, 500, 0)), "charge": (0, 1000, 0), "bolt": (0, 1500, 0), "chambered": (0, 2000, 0)}

    w.seams = [(247.0, 266.0), (338.0, 342.0), (388.0, 408.0), (416.5, 421.0), (489.6, 492.4)]  # the rear collar, where the front of the receiver swells out, the joint with the windows
    w.sockets.update({"lever": (ax_, ay_ - 15.0, -16.5), "lever-auto": (ax_ + 8.0, ay_ - 11.0, -16.5)})
    return w
