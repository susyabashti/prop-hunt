"""Small parts that several weapons share: screws, rivets, rails, cartridges, triggers."""
import math

import mapbox_earcut as earcut
import numpy as np

from kit import Part, _strip, area, band, fillet, lathe, mirror_z, pin, plate, skin, spl, thin


class Ref:
    """Reads a side view of the real weapon, taken from a photograph, in true millimetres.

    x0 is the photo column of the rearmost point, axis the row of the bore, mm the size of a pixel.
    tilt is how many rows the bore climbs per column, for photos that are not quite level.
    """
    def __init__(self, x0, axis, mm, flip=False, tilt=0.0):
        self.x0, self.axis, self.mm, self.s, self.tilt = x0, axis, mm, -1 if flip else 1, tilt

    def x(self, x):
        return (x - self.x0) * self.mm * self.s

    def y(self, y, x=0):
        return (self.axis - self.tilt * x - y) * self.mm

    def __call__(self, *pts):
        return [(self.x(p[0]), self.y(p[1], p[0]), *p[2:]) for p in pts]

    def curve(self, *pts, n=8):
        return spl([(self.x(p[0]), self.y(p[1], p[0])) for p in pts], n)


def column(levels, r=2.0, k=3, crease=50, caps=(True, True)):
    """A body stacked upwards from level cuts of (y, x back, x front, half width[, corner radius])."""
    rings = []
    for y, xa, xb, w, *q in levels:
        c = min(q[0] if q else r, w * .98, abs(xb - xa) * .49)
        ring = []
        for cx, cz, a0 in ((xb - c, w - c, 0), (xb - c, -w + c, -90), (xa + c, -w + c, -180), (xa + c, w - c, -270)):
            for i in range(k + 1):
                a = math.radians(a0 + 90 - 90 * i / k)
                ring.append((cx + c * math.cos(a), y, cz + c * math.sin(a)))
        rings.append(ring)
    return skin(rings, crease, caps)


def limb(levels, power=2.6, seg=28, crease=50, caps=(True, True)):
    """A body along a slanted line, from cuts of (x back, y back, x front, y front, half width)."""
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    e, rings = 2 / power, []
    for xb, yb, xf, yf, w in levels:
        c, s = np.cos(a), np.sin(a)
        u, z = np.sign(c) * np.abs(c) ** e * .5 + .5, np.sign(s) * np.abs(s) ** e * w
        rings.append([(xb + (xf - xb) * p, yb + (yf - yb) * p, q) for p, q in zip(u, z)])
    return skin(rings, crease, caps)


def turned(part, degrees, about, axis="z"):
    """Rotate a part about a point."""
    k = math.radians(degrees)
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[axis]
    R = np.eye(3)
    R[i, i] = R[j, j] = math.cos(k)
    R[i, j], R[j, i] = -math.sin(k), math.sin(k)
    p = np.array(about, float)
    return part.moved(lambda v: R @ (np.asarray(v) - p) + p, lambda n: R @ np.asarray(n))


def across(part):
    """Turn a part modelled in the side view so that its x runs along z: for sights, end plates."""
    return part.moved(lambda v: np.array([v[2], v[1], -v[0]]))


def lying(part):
    """Turn a part modelled in the side view so that its y runs along z and its thickness upwards."""
    return part.moved(lambda v: np.array([v[0], v[2], -v[1]]))


def side_plate(outline, z, t, side, bevel=.8, r=1.0, holes=(), sink=2.0, segs=None, back=False):
    """A raised panel on one side. z is the surface it sits on, t how far it stands proud. Give it a back where it
    reaches past what it sits on, or its hollow inside shows."""
    p = plate(outline, z - sink, z + t, bevel, r, holes, back="flat" if back else False, segs=segs)
    return p if side > 0 else mirror_z(p)


def endwall(x, z_y):
    """A flat face across the barrel line at x, looking to the back: the cut end of a shell, given as (z, y) round it."""
    P = np.array(z_y, float)
    tri = earcut.triangulate_float64(P, np.array([len(P)], np.uint32)).reshape(-1, 3)
    turn = lambda a, b, c: (P[b, 1] - P[a, 1]) * (P[c, 0] - P[a, 0]) - (P[b, 0] - P[a, 0]) * (P[c, 1] - P[a, 1])  # the normal's x
    part = Part()
    part.add([(x, y, z) for z, y in P], [(-1, 0, 0)] * len(P), [(int(a), int(b), int(c)) if turn(a, b, c) < 0 else (int(a), int(c), int(b)) for a, b, c in tri], [(z, y) for z, y in P])
    return part


def block(outline, z0, z1, holes=(), ends=(True, True)):
    """A closed shape with sharp rims from z0 to z1: walls, floors and lugs inside a weapon. ends: which faces it has."""
    loops, part = [], Part()
    for k, loop in enumerate([outline, *holes]):
        pts = list(loop)
        loops.append(thin(*fillet(pts if (area([q[:2] for q in pts]) > 0) == (k == 0) else pts[::-1], 0)))
    P = np.concatenate([p for p, _, _ in loops])
    tri = earcut.triangulate_float64(P.astype(np.float64), np.cumsum([len(p) for p, _, _ in loops]).astype(np.uint32)).reshape(-1, 3)
    for on, z, s in ((ends[0], z0, -1), (ends[1], z1, 1)):
        if on:
            turn = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            faces = [(int(a), int(b), int(c)) if (turn(P[a], P[b], P[c]) > 0) == (s > 0) else (int(a), int(c), int(b)) for a, b, c in tri]
            part.add([(x, y, z) for x, y in P], [(0, 0, s)] * len(P), faces, [(x * s, y) for x, y in P])
    for p, n, _ in loops:
        _strip(part, [(p[i], n[i]) for i in range(len(p))] + [(p[0], n[0])], z0, z1)
    return part


def wall(outline, z0, z1, side, bevel=1.3):
    """One side of a hollow body: like a plate outside, with its bevel, and flat inside at z0."""
    deep = z1 - 2 * bevel - 1
    p = plate(outline, deep, z1, bevel, back=False)
    p.v = [(x, y, z0 if abs(z - deep) < 1e-6 else z) for x, y, z in p.v]
    inner = block(outline, z0, z1, ends=(True, False))
    count = inner.isl.count(0)
    p.add(inner.v[:count], inner.n[:count], [t for t in inner.f if max(t) < count], inner.uv[:count])
    return p if side > 0 else mirror_z(p)


def rivet(x, y, z, r, side, h=1.0, seg=None):
    """A domed rivet head."""
    p = lathe([(z - 1, 0), (z - 1, r, .1), (z + h * .25, r, r * .35), (z + h, r * .45, r * .6), (z + h, 0)], (x, y, 0), "z", seg=seg)
    return p if side > 0 else mirror_z(p)


def button(x, y, z, r, side, h=1.2, bevel=.5, seg=None):
    """A flat round head, pin end or push button."""
    p = pin(x, y, z - 1.5, z + h, r, bevel, seg)
    return p if side > 0 else mirror_z(p)


def screw(x, y, z, r, side, h=1.0, turn=25.0, slot=.9, seg=24):
    """A slotted screw head with a real slot cut across it."""
    c = [(x + r * math.cos(a), y + r * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, seg, endpoint=False)]
    k, l = math.radians(turn), r * .82
    d, e = np.array([math.cos(k), math.sin(k)]), np.array([-math.sin(k), math.cos(k)]) * slot / 2
    q = [np.array([x, y]) + a * l * d + b * e for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    head = plate(c, z - 1, z + h, min(.6, r * .2), holes=[[(*p, .1) for p in q]], back=False, segs=2)
    floor = plate([(x + r * .93 * math.cos(a), y + r * .93 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)], z - 1, z + h - .9, .1, back=False, segs=1)
    return [head, floor] if side > 0 else [mirror_z(head), mirror_z(floor)]


def hexnut(x, y, z, r, side, h=1.4, turn=0.0):
    """A hex socket head: a round cap with a six-sided hole."""
    c = [(x + r * math.cos(a), y + r * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)]
    q = [(x + r * .52 * math.cos(a), y + r * .52 * math.sin(a), .1) for a in np.linspace(turn, turn + 2 * math.pi, 6, endpoint=False)]
    head = plate(c, z - 1, z + h, min(.6, r * .2), holes=[q], back=False, segs=2)
    floor = pin(x, y, z - 1.4, z + h - 1.2, r * .8, .1, 16)
    return [head, floor] if side > 0 else [mirror_z(head), mirror_z(floor)]


def picatinny(x0, x1, y, zc=0.0):
    """A standard accessory rail, 21.2 mm wide with 10 mm slots, with its top at y."""
    prof = [(-10.6, -4.2), (-8.2, -6.6), (-8.2, -9.5), (8.2, -9.5), (8.2, -6.6), (10.6, -4.2), (10.6, -3.4), (7.9, 0), (-7.9, 0), (-10.6, -3.4)]
    low = [(z, min(v, -3.0)) for z, v in prof]
    parts, x = [], x0
    ring = lambda p, a: [(a, y + v, zc + z) for z, v in p]
    parts.append(skin([ring(low, x0), ring(low, x1)], 20))
    while x + 4.7 <= x1 + .01:
        parts.append(skin([ring(prof, x), ring(prof, x + 4.7)], 20))
        x += 10.0
    return parts


def trigger(path, w0=7.0, w1=3.2, half=3.2, bevel=1.3):
    n = len(path)
    return plate(band(path, [w0 - (w0 - w1) * i / (n - 1) for i in range(n)], 1.0), -half, half, bevel)


def cartridge(length, case, r_case, r_neck, r_bullet, x=0.0, y=0.0, z=0.0, seg=None):
    """A cartridge lying along +x with its base at x. Returns (brass, bullet)."""
    if r_neck < r_case * .95:
        sh = [(case * .74, r_case * .97, .6), (case * .85, r_neck, .6), (case, r_neck, .2), (case, r_bullet)]
    else:
        sh = [(case, r_neck, .2), (case, r_bullet)]
    brass = lathe([(0, 0), (0, r_case * .5, .2), (.35, r_case * .5, .2), (.35, r_case * .55, .2), (0, r_case * .6, .2), (0, r_case, .3), (1.4, r_case, .2), (1.8, r_case * .86, .2),
                   (2.8, r_case * .86, .2), (3.4, r_case, .3), *sh], (x, y, z), "x", seg=seg)
    bl = length - case
    nose = lathe([(case - .5, r_bullet * .98), (case + bl * .30, r_bullet, 3), (case + bl * .72, r_bullet * .66, 6), (length - .4, r_bullet * .24, 1), (length, 0)], (x, y, z), "x", seg=seg)
    return brass, nose


def steel_ribs(paths, z, side, w=3.0, t=.9):
    """Pressed ribs that run down the side of a magazine."""
    return [side_plate(band(p, w, w * .45), z, t, side, min(w * .42, 1.4), sink=1.0) for p in paths]
