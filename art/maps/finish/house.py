"""What houses have inside: panelled walls, open roofs, wooden railings, workbenches, shelves, lampshades and rugs.

Like in parts.py, most are made round the origin with their front towards +Z.
"""
import math
from collections import defaultdict

import numpy as np

import parts as P
from mesh import rot_x

TAU = 2 * math.pi
UPWARDS = np.array([0, 1., 0])
SKYLIGHT = .30, .74                      # How far up a slope a roof window begins and ends.
PAINTS = ("cherry", "sun", "cobalt", "leaf", "sage")


# ---------------------------------------------------------------- walls and openings


def covered(f, floors, indoors):
    """How high each stretch of plastered wall stands on its floor: axis, sign, plane, from, to, floor, height.

    `indoors(cell)` says which pieces of the walls count.
    """
    planes = defaultdict(list)
    for c in f.surface.cells:
        axis, sign, at, a0, a1, b0, b1, mat, s = c
        if axis != 1 and mat.startswith("plaster") and s.get("part") is None and indoors(c):
            along, up = ((b0, b1), (a0, a1)) if axis == 0 else ((a0, a1), (b0, b1))
            planes[axis, sign, at].append((*along, *up))
    for (axis, sign, at), cells in planes.items():
        for floor in floors:
            edges = sorted({round(float(v), 4) for c in cells for v in c[:2]})
            row = []
            for a, b in zip(edges, edges[1:]):
                top = floor
                for _, _, lo, hi in sorted((c for c in cells if c[0] < (a + b) / 2 < c[1]), key=lambda c: c[2]):
                    if lo <= top + .01:
                        top = max(top, hi)
                if top > floor + .01:
                    row.append((a, b, top - floor))
            yield axis, sign, at, floor, row


def merged(row, high):
    """The stretches of a row that are at least `high`, joined."""
    out = []
    for a, b, h in row:
        if h < high - .01:
            continue
        if out and a - out[-1][1] < .01:
            out[-1][1] = b
        else:
            out.append([a, b])
    return out


def panelling(f, paint, floors, indoors):
    """Painted boards along the foot of every wall, a rail above them, and hewn posts from there to the ceiling.

    `paint(x, y, z)` is the colour in each part of the house.
    """
    wide, n = .15, 8
    for axis, sign, at, floor, row in covered(f, floors, indoors):
        k = f.maker(f"panels{axis}{sign}{at}{floor}")

        def lay(a, b, y, high, deep, mat, bevel):
            m, h = (a + b) / 2, floor + y + high / 2
            size, mid = ((deep, high, b - a), (at + sign * deep / 2, h, m)) if axis == 0 else ((b - a, high, deep), (m, h, at + sign * deep / 2))
            k.block(size, mid, mat, bevel, skip="+-"[sign > 0] + "xyz"[axis], grain="z" if axis == 0 else "x")

        def colour(m):
            x, z = (at + sign * .1, m) if axis == 0 else (m, at + sign * .1)
            return paint(x, floor, z)
        for j in range(n):
            for a, b in merged(row, wide * (j + 1)):
                parts = max(1, round((b - a) / 2.8))
                cuts = np.linspace(a, b, parts + 1)
                cuts[1:-1] += k.r.uniform(-.5, .5, parts - 1)
                for u, v in zip(cuts, cuts[1:]):
                    with k.placed(*wall_place(axis, sign, at, u, v, floor + wide * j)):
                        board(k, v - u - .003, wide, .026, colour((a + b) / 2))
        for a, b in merged(row, 1.2):
            lay(a, b, wide * n, .075, .045, "hewn", .012)
        for a, b in merged(row, 2.2):
            top = min(h for u, v, h in row if u > a - .01 and v < b + .01 and h > 2.19)
            if b - a < .8:
                continue
            posts = max(1, round((b - a) / 2.7))
            for i in range(posts):
                c = a + (b - a) * (i + .5) / posts
                y = wide * n + .075
                m = ((at + sign * .035, floor + (y + top) / 2, c) if axis == 0 else (c, floor + (y + top) / 2, at + sign * .035))
                k.block((.07, top - y, .17) if axis == 0 else (.17, top - y, .07), m, "hewn", .018, skip="-y" + "+-"[sign > 0] + "xyz"[axis], wonk=.03, grain="y")


def wall_place(axis, sign, at, a, b, y):
    """The middle of a stretch of wall, and which way it faces."""
    m = (a + b) / 2
    return ((at, y, m), 90 * sign) if axis == 0 else ((m, y, at), 0 if sign > 0 else 180)


def board(k, w, h, deep, mat, edge=.009):
    """A board lying flat against a wall, its lower middle at the origin, with both long edges planed off."""
    f, x = k._on_strip(mat, w, h), w / 2
    for (y0, z0), (y1, z1), n in (((edge + .002, deep), (h - edge - .002, deep), (0, 0, 1)), ((.002, deep - edge), (edge + .002, deep), (0, -.7, .7)), ((h - edge - .002, deep), (h - .002, deep - edge), (0, .7, .7))):
        k.quad((-x, y0, z0), (x, y0, z0), (x, y1, z1), (-x, y1, z1), mat, normal=n) if n[1] else \
            k.face([(-x, y0, z0), (x, y0, z0), (x, y1, z1), (-x, y1, z1)], mat, uv=f(np.array([0, 1, 1, 0.]), np.array([y0, y0, y1, y1]) / h))
    for s in (-1, 1):
        k.quad((s * x, .002, 0), (s * x, .002, deep - .003), (s * x, h - .002, deep - .003), (s * x, h - .002, 0), mat, normal=(s, 0, 0))


def window(k, w, h, t, glazed):
    """A timber frame on both sides, a sill to climb over, and bars and glass if it looks outside."""
    for z, yaw in ((0, 0), (-t, 180)):
        with k.placed((0, 0, z), yaw):
            for s in (-1, 1):
                k.block((.12, h + .02, .05), (s * (w / 2 + .05), h / 2, .01), "oak", .010, skip="-z", grain="y")
            k.block((w + .34, .15, .06), (0, h + .065, .012), "oak", .012, skip="-z", grain="x")
            k.block((w + .36, .07, .09), (0, -.035, .015), "oak", .014, skip="-z", grain="x")
    for s in (-1, 1):
        k.block((.03, h, t), (s * (w / 2 - .005), h / 2, -t / 2), "oak", .004, grain="y", skip="-y")
    k.block((w, .03, t), (0, -.005, -t / 2), "oak", .004, grain="x")
    k.block((w, .03, t), (0, h - .005, -t / 2), "oak", .004, grain="x")
    if glazed:
        for x in np.linspace(-w / 2, w / 2, 4)[1:-1]:
            k.block((.045, h, .05), (x, h / 2, -t / 2), "hewn", .008, skip="-y+y", grain="y")
        for y in (h * .36, h * .70):
            k.block((w, .04, .045), (0, y, -t / 2), "hewn", .008, skip="-x+x", grain="x")
        for s in (-1, 1):
            k.block((.06, h, .07), (s * (w / 2 - .03), h / 2, -t / 2), "hewn", .008, grain="y")
        k.quad((-w / 2, 0, -t / 2), (w / 2, 0, -t / 2), (w / 2, h, -t / 2), (-w / 2, h, -t / 2), "clear")


def timber_arch(k, w, h, t, front, back, walls, side):
    """A wide way between two rooms under a bent beam, made of short pieces like the approved window."""
    rise = .5
    if side < 0:
        front, back = back, front
    P.arch(k, w, h, t, walls[0], rise, False, front, back)
    P.voussoirs(k, w, h - rise, rise, t, -t / 2, mat="hewn", n=9, broad=.19, proud=.045)
    for s in (-1, 1):
        k.block((.21, h - rise + .02, t + .09), (s * (w / 2 + .085), (h - rise) / 2, -t / 2), "hewn", .02, wonk=.02, grain="y", skip="-y")


# ---------------------------------------------------------------- roofs, seen from inside


def slope(k, foot, top, x0, x1, windows=(), rows=.27):
    """One side of a roof, seen from inside. `foot` and `top` are (across, height), and it runs from x0 to x1 along X.

    `windows` are stretches along X where glass lies between SKYLIGHT's two heights.
    """
    (a, y0), (b, y1) = foot, top
    length = math.hypot(b - a, y1 - y0)
    d = np.array([0, (y1 - y0) / length, (b - a) / length])        # Up the slope.
    out = np.array([0, abs(d[2]), -d[1] * np.sign(d[2])])           # Away from the room.
    at = lambda x, t, lift=0: np.array([x, y0, a]) + d * length * t + out * lift
    size = P.metres("planks")

    def sheet(u0, u1, t0, t1):
        c = [at(u0, t0), at(u1, t0), at(u1, t1), at(u0, t1)]
        uv = [(u / size, t * length / size) for u, t in ((u0, t0), (u1, t0), (u1, t1), (u0, t1))]
        n = np.cross(c[1] - c[0], c[2] - c[0])
        turn = [[0, 1, 2], [0, 2, 3]] if np.dot(n, out) < 0 else [[0, 2, 1], [0, 3, 2]]
        k.mesh.put("planks:dark", c, [-out] * 4, uv, turn)
        c = [p + out * .16 for p in c]
        if t1 == 1:                                                 # Both outer sides meet above the ridge.
            c[2:] = [p + d * .16 * abs(d[1] / d[2]) for p in c[2:]]
        k.mesh.put(OUTSIDE, c, [out] * 4, uv, [t[::-1] for t in turn])
    lo, hi = SKYLIGHT
    edges = [x0, *[e for w in windows for e in w], x1]
    cuts = lambda u, v: np.linspace(u, v, max(1, math.ceil((v - u) / 7.9)) + 1)
    for t0, t1 in ((0, lo), (hi, 1)) if windows else ((0, .5), (.5, 1)):
        c = cuts(x0, x1)
        for u, v in zip(c, c[1:]):
            sheet(u, v, t0, t1)
    if windows:
        for u, v in zip(edges[::2], edges[1::2]):
            if v - u > .01:
                sheet(u, v, lo, hi)
        for u, v in windows:
            for x in (u, v):
                k.beam(at(x, lo - .01, .02), at(x, hi + .01, .02), .10, .24, "oak", .015, up=out)
            for x in ((2 * u + v) / 3, (u + 2 * v) / 3):
                k.beam(at(x, lo, .03), at(x, hi, .03), .06, .09, "oak", .010, up=out)
            for t in (lo, (lo + hi) / 2, hi):
                k.beam(at(u, t, .02), at(v, t, .02), .10 if t in SKYLIGHT else .06, .24 if t in SKYLIGHT else .08, "oak", .012, up=out)
            c = [at(u, lo, .07), at(v, lo, .07), at(v, hi, .07), at(u, hi, .07)]
            k.face(c if np.dot(np.cross(c[1] - c[0], c[2] - c[0]), out) < 0 else c[::-1], "clear")


# The game draws the side of a face that it looks at, and leaves out the other one. That goes for shadows too, where it
# looks from the sun. So a wall or a roof that is only seen from inside needs a plain outer side as well, or the sun
# shines through it.
OUTSIDE = "far:roof"


def _outer(c, deep):
    """The corners of a wall's outer side, just inside what the layout has there. Its top reaches past the outer side of the roof."""
    return c - deep + np.sign(deep) * .008 + np.array([(0, 0, 0), (0, 0, 0), (0, .4, 0), (0, .4, 0)])


def gable_wall(k, z, face, half, foot, under, wall, deep=.4):
    """The top of a wall across the hall, from height `foot` up to its roof. Its outer side is `deep` behind it."""
    size = P.metres(wall)
    x = np.linspace(-half, half, 13)
    for a, b in zip(x, x[1:]):
        c = np.array([(a, foot, z), (b, foot, z), (b, under(b), z), (a, under(a), z)])
        uv = np.stack([c[:, 0] * face / size, 1 - c[:, 1] / size], 1)
        turn = [[0, 1, 2], [0, 2, 3]] if face > 0 else [[0, 2, 1], [0, 3, 2]]
        k.mesh.put(wall, c, [(0, 0, face)] * 4, uv, turn)
        if deep:
            k.mesh.put(OUTSIDE, _outer(c, (0, 0, face * deep)), [(0, 0, -face)] * 4, uv, [t[::-1] for t in turn])


def side_wall(k, x, face, a, b, foot, wall, deep=.4):
    if max(a[1], b[1]) <= foot + .01:
        return
    size = P.metres(wall)
    c = np.array([(x, foot, a[2]), (x, foot, b[2]), (x, max(b[1], foot), b[2]), (x, max(a[1], foot), a[2])])
    uv = np.stack([-c[:, 2] * face / size, 1 - c[:, 1] / size], 1)
    turn = [[0, 2, 1], [0, 3, 2]] if face > 0 else [[0, 1, 2], [0, 2, 3]]
    k.mesh.put(wall, c, [(face, 0, 0)] * 4, uv, turn)
    k.mesh.put(OUTSIDE, _outer(c, (face * deep, 0, 0)), [(-face, 0, 0)] * 4, uv, [t[::-1] for t in turn])


# ---------------------------------------------------------------- railings


def turned(s):
    """The way a leaning solid is turned, as a matrix."""
    x, y, z, q = s["turn"]
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * q), 2 * (x * z + y * q)], [2 * (x * y + z * q), 1 - 2 * (x * x + z * z), 2 * (y * z - x * q)],
                     [2 * (x * z - y * q), 2 * (y * z + x * q), 1 - 2 * (x * x + y * y)]])


def course(a, b):
    """A railing from a to b: its start, one metre along it, its length on the ground, and which way it faces."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    flat = np.linalg.norm((b - a)[[0, 2]])
    return a, (b - a) / flat, flat, 0 if abs((b - a)[0]) < abs((b - a)[2]) else 90


class Corners(list):
    """Where posts stand, so that two railings that meet share one."""

    def free(self, p):
        if any(np.abs(p - q).max() < .12 for q in self):
            return False
        self.append(p)
        return True


def wooden_rail(k, a, b, h, corners, top="honey", body="hewn"):
    a, d, L, yaw = course(a, b)
    k.beam(a + UPWARDS * (h - .035), a + d * L + UPWARDS * (h - .035), .085, .07, top, .018)
    k.beam(a + UPWARDS * .10, a + d * L + UPWARDS * .10, .05, .06, body, .010)
    posts = max(1, round(L / 1.9))
    for i in range(posts + 1):
        if not corners.free(a + d * L * i / posts):
            continue
        with k.placed(a + d * L * i / posts, yaw):
            k.block((.095, h + .03, .095), (0, (h + .03) / 2, 0), body, .012, skip="-y", grain="y")
            k.block((.12, .05, .12), (0, h + .045, 0), top, .015)
    n = max(2, round(L / .15))
    for i in range(n):
        p = a + d * L * (i + .5) / n
        k.lathe([(.013, .12), (.022, .22), (.016, .34), (.024, .50), (.014, .72), (.018, h - .06)], top, p, 6)


def rope_rail(k, a, b, h):
    a, d, L, yaw = course(a, b)
    posts = max(1, round(L / 1.87))
    for i in range(posts + 1):
        with k.placed(a + d * L * (.006 + .988 * i / posts), yaw):
            k.block((.09, h + .04, .09), (0, (h + .04) / 2, 0), "hewn", .014, skip="-y", grain="y")
    t = np.linspace(0, 1, 9)
    for i in range(posts):
        for y, r, sag in ((h - .04, .026, .07), (h * .62, .015, .06), (h * .30, .015, .05)):
            p = a + d * L * (.006 + .988 * (i + t[:, None]) / posts) + UPWARDS * (y - sag * 4 * t * (1 - t))[:, None]
            k.tube(p, r, "linen", 6)
        for j in range(1, 8):                                     # Cords between the ropes.
            u = j / 8
            p = a + d * L * (.006 + .988 * (i + u) / posts)
            e = 4 * u * (1 - u)
            k.tube([p + UPWARDS * (h * .30 - .05 * e), p + UPWARDS * (h - .04 - .07 * e)], .008, "linen", 4)


# ---------------------------------------------------------------- furniture that fills its solid


def sides(k, a, b):
    """Set down in the middle of each side of a box in turn, with that side's width and which one it is."""
    for i, (yaw, w, d) in enumerate(((0, a, b), (90, b, a), (180, a, b), (270, b, a))):
        with k.placed(yaw=yaw):
            with k.placed((0, 0, d / 2)):
                yield i, w


def knob(k, x, y, z, r=.02):
    k.lathe([(r * .5, 0), (r * .5, r * .7), (r, r * 1.2), (r * .8, r * 2), (0, r * 2.3)], "brass", (x, y, z), 8, rot_x(90))


def workbench(k, w, h, d, s=None, body="hewn", top="honey"):
    """A thick top on a closed chest with a row of drawers above doors."""
    P.slab_top(k, w, d, h, thick=.105, over=.03, mat=top, n=max(2, round(d / .34)))
    low = h - .10
    for i, a in sides(k, w, d):
        n = max(1, round(a / .85))
        k.quad((-a / 2, 0, -.035), (a / 2, 0, -.035), (a / 2, low, -.035), (-a / 2, low, -.035), body)
        for j in range(n + 1):
            k.block((.12, low, .07), (-a / 2 + .06 + (a - .12) * j / n, low / 2, -.035), body, .014, skip="-z-y", grain="y", wonk=.02)
        k.block((a - .1, .11, .05), (0, .055, -.022), body, .012, skip="-z-y", grain="x")
        if i:
            P.boards(k, a - .14, low - .12, max(2, round(a / .24)), body, z=-.012)
            continue
        for j in range(n):
            g = (a - .12) / n
            x = -a / 2 + .06 + g * (j + .5)
            k.block((g - .15, .17, .045), (x, low - .115, -.015), top, .012, skip="-z", grain="x")
            knob(k, x, low - .115, .006)
            for u in (-1, 1):
                e = (g - .16) / 2
                k.block((e - .006, low - .38, .035), (x + u * e / 2, .13 + (low - .38) / 2, -.018), top, .010, skip="-z", grain="y")
                knob(k, x + u * .045, .13 + (low - .38) * .62, -.002, .015)


def pots_in(k, w, h, d):
    """Jars of paint, with the colour showing on their lids."""
    r, x = k.r, -w / 2 + .05
    while x < w / 2 - .12:
        s, e, c = r.uniform(.055, .075), min(h * .75, r.uniform(.14, .24)), PAINTS[r.integers(0, 5)]
        k.lathe([(0, 0), (s, 0), (s * 1.05, .02), (s * 1.05, e * .7), (s * .8, e * .82)], "clay:pot", (x + s, 0, 0), 10)
        k.lathe([(s * .8, e * .82), (s * .95, e * .84), (s * .95, e), (0, e)], c, (x + s, 0, 0), 10)
        x += s * 2 + r.uniform(.015, .05)


def books_in(k, w, h, d, rows=1):
    """Books, standing close together."""
    r, x = k.r, -w / 2 + .01
    colours, high = ("cherry", "hewn", "cobalt", "leaf", "sage", "red", "teal", "oak"), h - .04
    while x < w / 2 - .05:
        if r.random() < .07 and x < w / 2 - .3:                      # A few lying down.
            y = 0
            for _ in range(r.integers(2, 5)):
                t = r.uniform(.035, .055)
                if y + t < high:
                    k.block((.25, t, .19), (x + .135, y + t / 2, d / 2 - .125), colours[r.integers(0, 8)], .006, skip="-y-z", grain="x")
                y += t
            x += .28
            continue
        t, e, back = r.uniform(.030, .062), high * r.uniform(.70, .98), r.uniform(.02, .05)
        c = colours[r.integers(0, 8)]
        z = d / 2 - back
        k.block((t * .97, e, .20), (x + t / 2, e / 2, z - .10), c, .006, skip="-y-z", grain="y")
        if t > .042:
            for y in (e * .16, e * .80):
                k.block((t, .010, .01), (x + t / 2, y, z - .002), "brass", .002, skip="-z-x+x")
        x += t


def drawers_in(k, w, h, d):
    """Small drawers for screws and springs."""
    n, m = max(2, round(w / .27)), 2
    for i in range(n):
        for j in range(m):
            x, y = -w / 2 + w / n * (i + .5), h / m * (j + .5)
            k.block((w / n - .012, h / m - .012, .06), (x, y + .004, d / 2 - .05), "honey", .008, skip="-z", grain="x")
            knob(k, x, y, d / 2 - .022, .014)


def post(k, w, h, d, s, body="hewn", ends="oak"):
    k.block((w, h, d), (0, h / 2, 0), body, .03, skip="-y", grain="y", wonk=.03)
    k.block((w + .07, .16, d + .07), (0, .08, 0), ends, .02, skip="-y", grain="x")
    k.block((w + .10, .09, d + .10), (0, h - .045, 0), ends, .02, grain="x")
    for yaw in s["braces"]:
        with k.placed(yaw=yaw):
            k.beam((0, h - .62, w * .3), (0, h - .06, w * .3 + .50), .11, .13, body, .02)


# ---------------------------------------------------------------- things on walls and floors


def bunting(k, a, b, sag, n):
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    t = np.linspace(0, 1, 2 * n + 1)
    p = a + (b - a) * t[:, None] - np.outer(sag * 4 * t * (1 - t), (0, 1, 0))
    k.tube(p, .010, "linen", 5)
    for i in range(n):
        c, d = p[2 * i + 1], p[2 * i + 2] - p[2 * i]
        d /= np.linalg.norm(d)
        lean = k.r.uniform(-.10, .10)
        out = np.cross(d, (0, 1, 0))
        q = np.array([c - d * .15, c + d * .15, c - (0, .36, 0) + out * lean])
        for s in (1, -1):
            k.face((q if s > 0 else q[::-1]) + np.cross(q[1] - q[0], q[2] - q[0]) * 0 - out * .002 * s, ("cherry", "paper", "plush", "sun")[i % 4], slack=(0, 0, .12))


def draw(k, what, s, ink):
    for line in what():
        p = np.asarray(line, "f8") * s
        for a, b in zip(p, p[1:]):
            d = b - a
            L = np.linalg.norm(d)
            if L > 1e-6:
                e = np.array([-d[1], d[0]]) / L * .0035
                k.quad((*(a - e), .0112), (*(b - e), .0112), (*(b + e), .0112), (*(a + e), .0112), ink, normal=(0, 0, 1))


def ring_line(x, y, r, n=18):
    return P.arc(x, y, r, 0, 360, n)


def boat_drawing():
    return [[(-1, -.3), (-.6, -.8), (.6, -.8), (1, -.3), (-1, -.3)], [(0, -.3), (0, 1)], [(.06, .95), (.8, -.15), (.06, -.15), (.06, .95)], [(-.06, .75), (-.6, -.15), (-.06, -.15), (-.06, .75)],
            np.stack([np.linspace(-1.1, 1.1, 21), -1 + .06 * np.sin(np.linspace(0, 14, 21))], 1)]


def tools(k):
    """A board with a toymaker's tools on it, as in the approved picture."""
    k.block((1.7, .85, .035), (0, 0, .015), "honey", .010, skip="-z", grain="x")
    z = .045
    for i in range(6):                                              # Chisels and screwdrivers.
        x = -.74 + i * .14
        k.lathe([(0, 0), (.020, 0), (.024, .07), (.015, .12), (0, .125)], PAINTS[(i * 2) % 3], (x, .10, z), 8)
        k.block((.020, .19, .010), (x, .01, z), "black", .003, grain="y")
    k.block((1.0, .03, .03), (-.38, .10, .045), "hewn", .006, skip="-z", grain="x")
    for x in (.22, .44):                                            # Hammers.
        k.block((.026, .42, .026), (x, -.02, z), "oak", .006, grain="y")
        k.block((.16, .055, .045), (x, .20, z), "black", .010, grain="x")
    k.tube(P.arc(.68, .06, .10, 0, 360, 20) @ np.array([[1, 0, 0], [0, 1, 0]]) + (0, 0, z - .005), .012, "black", 6)
    for x, h in ((-.66, .26), (-.40, .20), (-.14, .24)):            # Saws, hung by their handles.
        k.face([(x - .03, -.12, .038), (x - .02, -.12 - h, .038), (x + .05, -.12 - h, .038), (x + .09, -.12, .038)], "black", normal=(0, 0, 1))
        k.block((.13, .05, .022), (x + .03, -.10, .044), "cherry", .010, skip="-z", grain="x")


def rug(k, at, w, d, base):
    """A woven rug: bands round a field of diamonds. No two colours lie on top of each other."""
    y, other = .012, "plush" if base == "velvet" else "velvet"
    with k.placed(at):
        rings, inset = [(base, .10), ("paper", .07), (base, .16), ("sun", .05), (other, .05)], 0
        for mat, wide in rings:
            a0, a1, b0, b1 = w / 2 - inset, w / 2 - inset - wide, d / 2 - inset, d / 2 - inset - wide
            for sx, sz in ((1, 1), (-1, -1)):
                k.quad((-a0 * sx, y, b0 * sz), (a0 * sx, y, b0 * sz), (a1 * sx, y, b1 * sz), (-a1 * sx, y, b1 * sz), mat, normal=(0, 1, 0))
                k.quad((a0 * sx, y, b0 * sz), (a0 * sx, y, -b0 * sz), (a1 * sx, y, -b1 * sz), (a1 * sx, y, b1 * sz), mat, normal=(0, 1, 0))
            inset += wide
        a, b = w / 2 - inset, d / 2 - inset
        n, m = max(1, round(2 * a / .52)), max(1, round(2 * b / .52))
        for i in range(n):
            for j in range(m):
                g, h = 2 * a / n, 2 * b / m
                cx, cz = -a + g * (i + .5), -b + h * (j + .5)
                ring = lambda s: [np.array(p) for p in ((cx + g / 2 * s, y, cz), (cx, y, cz - h / 2 * s), (cx - g / 2 * s, y, cz), (cx, y, cz + h / 2 * s))]
                box = [np.array(p) for p in ((cx + g / 2, y, cz + h / 2), (cx + g / 2, y, cz - h / 2), (cx - g / 2, y, cz - h / 2), (cx - g / 2, y, cz + h / 2))]
                big, mid, small = ring(.98), ring(.80), ring(.42)
                for q in range(4):
                    k.face([big[q], box[(q + 1) % 4], big[(q + 1) % 4]], base, normal=(0, 1, 0))
                    k.face([mid[q], big[q], big[(q + 1) % 4], mid[(q + 1) % 4]], "sun", normal=(0, 1, 0))
                    k.face([small[q], mid[q], mid[(q + 1) % 4], small[(q + 1) % 4]], base, normal=(0, 1, 0))
                k.face(small, other, normal=(0, 1, 0))
        for s in (-1, 1):                                           # Fringes, and an edge with some thickness.
            c = int(d / .05)
            for i in range(c):
                z = -d / 2 + d / c * (i + .5)
                k.tube([(s * w / 2, y - .004, z), (s * (w / 2 + .05), .006, z + k.r.uniform(-.008, .008)), (s * (w / 2 + .10), .004, z + k.r.uniform(-.015, .015))], .006, "linen", 4)


# ---------------------------------------------------------------- light


def shade(k):
    """An enamel lampshade, its bulb at the origin."""
    prof = [(.265, -.045), (.27, -.03), (.21, .05), (.10, .12), (.055, .16), (.05, .22), (.03, .24)]
    k.lathe(prof, "leaf", sides=24)
    k.lathe([(.05, .10), (.095, .10), (.20, .035), (.258, -.043)][::-1], "dial", sides=24)
    k.mesh.parts["dial"][1][-1] *= -1
    k.mesh.parts["dial"][3][-1] = k.mesh.parts["dial"][3][-1][:, ::-1]
    k.lathe([(.05, .22), (.055, .235), (.03, .27), (0, .28)], "brass", sides=12)
    t = np.linspace(-90, 60, 7)
    k.lathe([(max(0, .072 * math.cos(math.radians(a))), .01 + .072 * math.sin(math.radians(a))) for a in t], "glow", sides=12)


def hanging_shade(k, drop):
    k.lathe([(0, drop - .03), (.05, drop - .03), (.06, drop), (0, drop)], "black", sides=10)
    k.tube([(0, .25, 0), (0, drop - .02, 0)], .010, "black", 5)
    shade(k)


def wall_shade(k, reach=.34, drop=0):
    k.lathe([(.075, 0), (.075, .02), (.04, .035), (0, .035)], "black", (0, .16, 0), 14, rot_x(90))
    t = np.linspace(0, 1, 10)
    k.tube(np.stack([0 * t, .16 + .26 * np.sin(t * math.pi * .62), .03 + (reach - .03) * t ** .8], 1), .014, "black", 7)
    k.tube([(0, .25, reach), (0, .16 + .26 * math.sin(math.pi * .62), reach)], .014, "black", 7)
    with k.placed((0, 0, reach)):
        shade(k)
