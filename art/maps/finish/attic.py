"""The finished toy workshop, in the look that was approved for it (art/props/settings/attic.py)."""
import math
from collections import defaultdict

import numpy as np

import parts as P
from builder import FACE, Finish, bounds_any, timber_frame
from mesh import rot_x, rot_y, rot_z
from workshop import (BOILER, BOILER_DOORS, BRUSH_STAIR, CHUTE, ENGINE, HALL_STAIR, HIGH, LIBRARY_STAIR, LOW, OFFICE_STAIR, PACKING, PASSAGES, PIT, ROOF,
                      SEWING_STAIR, SHOP_STAIR, SLAB, STORE, UP, VOID)

TAU = 2 * math.pi
CEIL = UP - SLAB
FIRE = "#ff9a3d"
HALL, WING = 8.0, 8.4                    # The inner faces of the hall's side walls, and of the wings' walls behind them.
OUTER = 18.6, 13.6                       # The inner faces of the outer walls.
ROOMS = [(-19, -14, 19, 14, LOW, -SLAB, "paving"), (-19, -14, 19, 14, 0, CEIL, "boards"), (-19, -14, 19, 14, UP, 12, "planks:warm")]
TOYS = ("cherry", "sun", "cobalt", "leaf", "sage")
HALL_RISE, WING_RISE = 4.2, 4.0
SKYLIGHT = .30, .74                      # How far up a slope a roof window begins and ends.


def look(s, axis, sign, p):
    """What a piece of a wall or floor is covered with."""
    part, kind = s.get("part"), s["look"].split(":")[0]
    if part == "step":                   # The sides of a flight. Its treads are made by `Finish.steps`.
        return "planks:dark" if axis == (0 if s["down"][1] == "z" else 2) else None
    if part == "neighbour":
        return None if axis == 1 else s["look"]
    if part:
        return None
    if kind == "brick":
        return "brick"
    if kind == "paving":
        return "paving"
    if kind == "wood":
        return next(r[6] for r in ROOMS if r[4] - .1 < p[1] < r[5] + .1) if axis == 1 and sign > 0 else "planks:dark" if axis == 1 else "planks"
    if axis == 1 and sign > 0 and p[1] > UP:
        return "planks:dark"
    return plaster(p[0], p[2])


def plaster(x, z):
    """The hall is warm grey, the makers' rooms in the west are cream, and the rooms in the east are apricot."""
    if abs(x) > 19 or abs(z) > 14:
        return "plaster:cream"
    return "plaster:tan" if abs(x) < 8.2 else "plaster:cream" if x < 0 else "plaster:apricot"


def paint(x, y, z):
    """Every part of the house has its own colour of panelling, which helps people to know where they are."""
    if abs(x) < 8.2:
        return "sage"
    return ("red" if y < UP else "olive") if x < 0 else ("blue" if y < UP else "teal")


def build(layout):
    f = Finish(layout, ROOMS, {})
    f.surfaces(look, covers=lambda s: s.get("part") in (None, "neighbour"))
    panelling(f)
    f.steps()
    railings(f)
    f.openings(wishes)
    ceilings(f)
    roofs(f)
    furniture(f)
    slides(f)
    works(f)
    hall(f)
    lofts(f)
    rugs(f)
    on_walls(f)
    lamps(f)
    town(f)
    return f


# ---------------------------------------------------------------- walls


def covered(f):
    """How high each stretch of plastered wall stands on its floor: axis, sign, plane, from, to, floor, height."""
    planes = defaultdict(list)
    for axis, sign, at, a0, a1, b0, b1, mat, s in f.surface.cells:
        if axis != 1 and mat.startswith("plaster") and s.get("part") is None:
            along, up = ((b0, b1), (a0, a1)) if axis == 0 else ((a0, a1), (b0, b1))
            planes[axis, sign, at].append((*along, *up))
    for (axis, sign, at), cells in planes.items():
        if abs(at) > (18.7 if axis == 0 else 13.7):
            continue
        for floor in (0, UP):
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


def panelling(f):
    """Painted boards along the foot of every wall, a rail above them, and hewn posts from there to the ceiling."""
    wide, n = .15, 8
    for axis, sign, at, floor, row in covered(f):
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


# ---------------------------------------------------------------- openings


def wishes(o, sign, outside):
    if o["floor"] == "lower":
        return dict(wall="brick", rise=.5)
    if o["kind"] == "door":
        return {}
    if o["kind"] == "arch":
        return dict(wall="plaster:tan", draw=lambda *a: timber_arch(*a, ("plaster:tan", "plaster:cream" if o["across"] < 0 else "plaster:apricot"), -1 if o["across"] > 0 else 1))
    if o["kind"] == "great window":
        return dict(wall="plaster:cream", draw=great_window)
    return dict(draw=lambda k, w, h, t, *_: window(k, w, h, t, o["kind"] == "glass"))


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


def great_window(k, w, h, t, front, back):
    """The tall window at the end of the hall, with a round head."""
    r = w / 2
    P.arch(k, w, h, t, "plaster:cream", r - .001, False, front, back)
    P.voussoirs(k, w, h - r, r - .001, t, -t / 2, mat="oak", n=21, broad=.30, proud=.08)
    for s in (-1, 1):
        k.block((.32, h - r, t + .16), (s * (w / 2 + .14), (h - r) / 2, -t / 2), "oak", .03, wonk=.01, grain="y")
    k.block((w + .9, .14, .62), (0, -.07, -t - .06), "oak", .035, grain="x")
    z = -t / 2
    head = lambda x: h - r + math.sqrt(max(0, r * r - x * x))
    for x in np.linspace(-r, r, 7)[1:-1]:
        k.block((.075, head(x), .09), (x, head(x) / 2, z), "hewn", .014, skip="-y+y", grain="y")
    for y in (.95, 1.9, h - r):
        k.block((w, .075, .09), (0, y, z), "hewn", .014, skip="-x+x", grain="x")
    for a in (30, 60, 120, 150):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        k.beam((c * .9, h - r + s * .9, z), (c * r, h - r + s * r, z), .06, .07, "hewn", .012)
    t_ = np.radians(np.linspace(0, 180, 13))
    k.tube(np.stack([np.cos(t_) * .9, h - r + np.sin(t_) * .9, 0 * t_ + z], 1), .035, "hewn", 6)
    x = np.linspace(-r, r, 25)
    pts = [(-r, 0, z), (r, 0, z), *[(r * math.cos(q), h - r + r * math.sin(q), z) for q in np.linspace(0, math.pi, 25)]]
    k.face(pts, "clear", normal=(0, 0, 1))


# ---------------------------------------------------------------- ceilings and roofs


def ceilings(f):
    for (x0, z0, x1, z1), way, holes in ((ENGINE, "x", (PIT, HALL_STAIR)), (STORE, "x", (SEWING_STAIR,)), (BOILER, "z", ()), (PACKING, "x", (LIBRARY_STAIR, CHUTE))):
        f.beams((x0, z0, x1, z1), -SLAB, way, 1.35, (.20, .22), "hewn", holes)
    w, d = OUTER
    for rect, way, holes in (((-w, -d, -WING, -9.6), "z", (BRUSH_STAIR,)), ((-w, -9.2, -WING, 1.8), "x", (VOID,)), ((-w, 2.2, -WING, d), "x", ()), ((-HALL, -d, HALL, -10.4), "z", ()),
                             ((WING, -d, w, -6.0), "x", (OFFICE_STAIR,)), ((WING, -5.6, w, 2.6), "x", ()), ((WING, 3.0, w, d), "x", (SHOP_STAIR,)),
                             ((-HALL, -10, -5.6, 6.4), "x", ()), ((5.6, -10, HALL, 6.4), "x", ()), ((-5.6, -10, 5.6, -8), "z", ())):
        f.beams(rect, CEIL, way, 1.25, (.16, .16), "hewn", holes)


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
        k.mesh.put("far:roof", c, [out] * 4, uv, [t[::-1] for t in turn])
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


def hall_roof(x):
    """How high the boards of the hall's roof are, whose ridge runs north to south."""
    return HIGH + HALL_RISE * (1 - abs(x) / 9.0) - .02


def wing_roof(z):
    """The same for the wings, whose ridges run east to west."""
    return ROOF + WING_RISE * (1 - abs(z) / 14.5) - .02


def roofs(f):
    """Open rafters over the hall and the lofts. Nobody can climb above the walls, so all of this is only seen from below."""
    tan, dark = "plaster:tan", "hewn"
    # The hall. Its ridge runs north to south. `slope` runs along X, so this is made a quarter turn round.
    k = f.maker("hall roof")
    under, rise, ridge = hall_roof, HALL_RISE, HIGH + HALL_RISE
    bays = [-9.9, -7.0, -4.1, -1.2, 1.7, 4.6, 7.5, 10.4, 13.4]
    glass = [(-6.85, -4.25), (-1.05, 1.55), (4.75, 7.35)]
    with k.placed(yaw=90):                                          # X of the roof is -Z of the map, and its Z is X.
        flip = [(-b, -a) for a, b in reversed(glass)]
        for s in (-1, 1):
            slope(k, (s * 8.42, under(8.42)), (0, ridge - .02), -14.2, 14.2, flip)
    for z in bays:
        for s in (-1, 1):
            k.beam((s * 8.2, under(8.2) - .16, z), (0, ridge - .20, z), .22, .30, dark, .04, up=(0, 1, 0), wonk=.04)
            k.beam((s * 4.6, HIGH + .08, z), (s * 3.0, under(3.0) - .30, z), .15, .16, dark, .025, wonk=.03)
        k.block((16.2, .32, .24), (0, HIGH + .02, z), dark, .04, wonk=.03, grain="x")
        k.block((.22, rise - .5, .22), (0, HIGH + .15 + (rise - .5) / 2, z), dark, .035, wonk=.03, grain="y")
        for s in (-1, 1):                                          # Curved brackets where the tie meets the wall.
            k.beam((s * 7.98, HIGH - 1.05, z), (s * 6.9, HIGH - .10, z), .15, .18, dark, .025, wonk=.03)
    for s in (-1, 1):
        for x in (3.0, 6.0):
            for a, b in ((-14, 0), (0, 14)):
                k.block((.18, .20, b - a), (s * x, under(x) - .12, (a + b) / 2), dark, .03, grain="z", wonk=.02)
        for a in np.arange(-14, 14, 7.0):
            k.block((.46, .56, 7.0), (s * 8.2, HIGH + .24, a + 3.5), dark, .04, grain="z")
    for a in np.arange(-14, 14, 7.0):
        k.block((.26, .34, 7.0), (0, ridge - .24, a + 3.5), dark, .04, grain="z")
    for z, s, foot in ((-10.0, 1, HIGH), (-10.4, -1, HIGH), (13.6, -1, HIGH), (-13.6, 1, ROOF)):   # The walls go on up to the roof.
        gable_wall(k, z, s, 8.3, foot, under, tan)
    k.block((16, .30, .56), (0, HIGH + .02, -10.2), dark, .04, grain="x")
    # The wings. Their ridges run east to west.
    rise = WING_RISE
    for s, wall in ((-1, "plaster:cream"), (1, "plaster:apricot")):
        k = f.maker(f"wing roof{s}")
        x0, x1 = sorted((s * WING, s * 19.0))
        mid = (x0 + x1) / 2
        for side, panes in ((1, [(mid - 3.9, mid - 1.5), (mid + 1.3, mid + 3.7)]), (-1, [(mid - 1.2, mid + 1.2)])):
            slope(k, (side * 13.95, wing_roof(13.95)), (0, ROOF + rise - .02), x0, x1, panes)
        for x in np.linspace(x0 + .3, x1 - .55, 6):
            for side in (-1, 1):
                k.beam((x, wing_roof(13.8) - .12, side * 13.8), (x, ROOF + rise - .14, 0), .18, .24, dark, .035, up=(0, 1, 0), wonk=.03)
        for z in (-11.4, -8.2, -2.8, .2, 5.4, 9.2):
            y = min(wing_roof(z) - .55, ROOF + .95)
            k.block((x1 - x0 - .4, .28, .24), (mid - s * .2, y, z), dark, .04, wonk=.03, grain="x")
            for q in (-2.6, 2.6):
                top = wing_roof(z) - .16
                k.block((.18, top - y, .18), (mid + q, (y + top) / 2, z), dark, .03, wonk=.03, grain="y")
                k.beam((mid + q + math.copysign(.9, q), y + .1, z), (mid + q, min(top, y + 1.0), z), .13, .14, dark, .02)
        for side in (-1, 1):
            k.block((x1 - x0, .40, .42), (mid, ROOF + .16, side * 13.82), dark, .04, grain="x")
        k.block((x1 - x0, .30, .26), (mid, ROOF + rise - .20, 0), dark, .04, grain="x")
        for x, face, w in ((s * WING, s, wall), (s * 18.6, -s, wall)):
            top = [(x, max(wing_roof(z), ROOF), z) for z in np.linspace(-14, 14, 15)]
            for a, b in zip(top, top[1:]):
                side_wall(k, x, face, a, b, ROOF if abs(x) > 10 else HIGH, w)
            k.block((.12, .28, 28), (x + face * .02, ROOF + .02, 0), dark, .03, grain="z")
        for z in (1.2, -5.2 if s > 0 else -9.4, 2.8):                 # Beams along the tops of the walls between the lofts.
            if (s < 0 and z == 1.2) or (s > 0 and z in (-5.2, 2.8)):
                k.block((x1 - x0, .16, .46), (mid, ROOF + .02, z), dark, .03, grain="x")


def gable_wall(k, z, face, half, foot, under, wall):
    """The top of a wall across the hall, from height `foot` up to its roof."""
    size = P.metres(wall)
    x = np.linspace(-half, half, 13)
    for a, b in zip(x, x[1:]):
        c = np.array([(a, foot, z), (b, foot, z), (b, under(b), z), (a, under(a), z)])
        uv = np.stack([c[:, 0] * face / size, 1 - c[:, 1] / size], 1)
        k.mesh.put(wall, c, [(0, 0, face)] * 4, uv, [[0, 1, 2], [0, 2, 3]] if face > 0 else [[0, 2, 1], [0, 3, 2]])


def side_wall(k, x, face, a, b, foot, wall):
    if max(a[1], b[1]) <= foot + .01:
        return
    size = P.metres(wall)
    c = np.array([(x, foot, a[2]), (x, foot, b[2]), (x, max(b[1], foot), b[2]), (x, max(a[1], foot), a[2])])
    uv = np.stack([-c[:, 2] * face / size, 1 - c[:, 1] / size], 1)
    k.mesh.put(wall, c, [(face, 0, 0)] * 4, uv, [[0, 2, 1], [0, 3, 2]] if face > 0 else [[0, 1, 2], [0, 2, 3]])


# ---------------------------------------------------------------- railings


def railings(f):
    corners = Corners()
    for i, s in enumerate(s for s in f.solids if s.get("part") == "rail"):
        k = f.maker(f"rail{i}")
        w, h, d = s["size"]
        box = bounds_any(s)
        if box is not None:
            (lo, hi), y = box, box[0][1]
            a, b = ((lo[0], y, (lo[2] + hi[2]) / 2), (hi[0], y, (lo[2] + hi[2]) / 2)) if w > d else (((lo[0] + hi[0]) / 2, y, lo[2]), ((lo[0] + hi[0]) / 2, y, hi[2]))
        else:
            z = turned(s)[:, 2]
            a, b = np.array(s["at"]) - z * d / 2, np.array(s["at"]) + z * d / 2
        kind = s["look"]
        if kind == "brass":
            brass_rail(k, a, b, h, corners)
        elif kind.startswith("paint"):
            slide_rail(k, a, b, h)
        elif w == 11.2:
            rope_rail(k, a, b, h)
        else:
            wooden_rail(k, a, b, h, corners)


def turned(s):
    x, y, z, q = s["turn"]
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * q), 2 * (x * z + y * q)], [2 * (x * y + z * q), 1 - 2 * (x * x + z * z), 2 * (y * z - x * q)],
                     [2 * (x * z - y * q), 2 * (y * z + x * q), 1 - 2 * (x * x + y * y)]])


def _way(a, b):
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    flat = np.linalg.norm((b - a)[[0, 2]])
    return a, (b - a) / flat, flat, 0 if abs((b - a)[0]) < abs((b - a)[2]) else 90


UPWARDS = np.array([0, 1., 0])


class Corners(list):
    """Where posts stand, so that two railings that meet share one."""

    def free(self, p):
        if any(np.abs(p - q).max() < .12 for q in self):
            return False
        self.append(p)
        return True


def wooden_rail(k, a, b, h, corners):
    a, d, L, yaw = _way(a, b)
    k.beam(a + UPWARDS * (h - .035), a + d * L + UPWARDS * (h - .035), .085, .07, "honey", .018)
    k.beam(a + UPWARDS * .10, a + d * L + UPWARDS * .10, .05, .06, "hewn", .010)
    posts = max(1, round(L / 1.9))
    for i in range(posts + 1):
        if not corners.free(a + d * L * i / posts):
            continue
        with k.placed(a + d * L * i / posts, yaw):
            k.block((.095, h + .03, .095), (0, (h + .03) / 2, 0), "hewn", .012, skip="-y", grain="y")
            k.block((.12, .05, .12), (0, h + .045, 0), "honey", .015)
    n = max(2, round(L / .15))
    for i in range(n):
        p = a + d * L * (i + .5) / n
        k.lathe([(.013, .12), (.022, .22), (.016, .34), (.024, .50), (.014, .72), (.018, h - .06)], "honey", p, 6)


def brass_rail(k, a, b, h, corners):
    a, d, L, yaw = _way(a, b)
    for y, r in ((h - .03, .030), (h * .55, .016), (.14, .016)):
        k.tube([a + UPWARDS * y, a + d * L / 2 + UPWARDS * y, a + d * L + UPWARDS * y], r, "gold", 9, caps=True)
    posts = max(1, round(L / 1.3))
    for i in range(posts + 1):
        if corners.free(a + d * L * i / posts):
            k.turned([(.055, 0), (.055, .03), (.028, .06), (.022, h * .5), (.030, h * .55), (.022, h * .6), (.024, h - .05), (.042, h - .02), (.045, h + .02), (0, h + .055)], "gold", at=a + d * L * i / posts, sides=10)


def slide_rail(k, a, b, h):
    a, d, L, yaw = _way(a, b)
    k.beam(a + UPWARDS * (h - .04), a + d * L + UPWARDS * (h - .04), .06, .08, "sun", .018)
    posts = max(1, round(L / 1.1))
    for i in range(posts + 1):
        p = a + d * L * (i * .98 + .01 * posts) / posts
        k.block((.055, h, .055), p + UPWARDS * (h / 2 - .02), "sun", .012, grain="y")


def rope_rail(k, a, b, h):
    a, d, L, yaw = _way(a, b)
    posts = 6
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


def furniture(f):
    done = 0
    for s in f.solids:
        part, box = s.get("part"), bounds_any(s)
        make = MAKERS.get(part)
        if not make or box is None:
            continue
        done += 1
        w, h, d = s["size"]
        yaw = FACE[s["face"]] if "face" in s else 0 if w >= d else 90   # The long side is the front, unless the layout says which side is.
        a, b = (w, d) if yaw in (0, 180) else (d, w)
        k = f.maker(f"{part}{done}")
        with k.placed(s["at"], yaw):
            make(k, a, h, b, s)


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


def painted_cupboard(k, w, h, d, s):
    P.cupboard(k, w, h, d, "oak", paint(s["at"][0], s["at"][1], s["at"][2]))


def toys_in(k, w, h, d):
    """Blocks, boxes and balls in a place on a shelf."""
    r, x = k.r, -w / 2 + .03
    while True:
        kind, s = r.integers(0, 4), r.uniform(.12, .20)
        if x + s > w / 2 - .02:
            return
        c, z = TOYS[r.integers(0, 4)], r.uniform(-.03, .03)
        if kind == 0:
            k.block((s, min(h * .8, r.uniform(.16, .30)), .2), (x + s / 2, 0, z), c, .012, rot_y(r.uniform(-8, 8)), foot=True, skip="-y")
        elif kind == 1:
            q, n = .105, min(3, int(h / .11))
            s = q
            for j in range(n):
                k.block((q, q, q), (x + s / 2, q * j + j * .002, z), TOYS[(j * 3 + r.integers(0, 5)) % 5], .010, rot_y(r.uniform(-20, 20)), foot=True, skip="-y")
        elif kind == 2:
            q = min(s / 2, h * .4)
            t = np.linspace(-90, 90, 8)
            k.lathe([(max(q * math.cos(math.radians(e)), 0), q + q * math.sin(math.radians(e))) for e in t], c, (x + s / 2, 0, z), 12)
        else:
            q, e = s * .42, min(1, h * .9 / .36)
            k.lathe([(0, 0), (q, 0), (q * 1.1, .08 * e), (q * .66, .16 * e), (q * .48, .2 * e), (q * .62, .27 * e), (q * .5, .34 * e), (0, .36 * e)], c, (x + s / 2, 0, z), 12)
        x += s + r.uniform(.03, .08)


def pots_in(k, w, h, d):
    """Jars of paint, with the colour showing on their lids."""
    r, x = k.r, -w / 2 + .05
    while x < w / 2 - .12:
        s, e, c = r.uniform(.055, .075), min(h * .75, r.uniform(.14, .24)), TOYS[r.integers(0, 5)]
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


def rolls_in(k, w, h, d):
    """Bolts of cloth in a pile, their ends to the front."""
    r = k.r
    q = .062
    n, y = int(w / (2 * q)), q
    while y + q < h:
        for i in range(n - (round(y / q) // 2) % 2):
            c = ("velvet", "plush", "felt", "paper", "cherry", "cobalt", "sun")[r.integers(0, 7)]
            x = -w / 2 + q + (w - 2 * q) * i / max(1, n - 1) + (q if (round(y / q) // 2) % 2 else 0)
            z = r.uniform(-.03, .01)
            k.lathe([(q * .97, -d / 2 + .02), (q * .97, d / 2 + z), (q * .28, d / 2 + z - .004)], c, (x, y, 0), 10, rot_x(90))
            k.lathe([(q * .28, d / 2 + z - .01), (q * .28, d / 2 + z + .012), (0, d / 2 + z + .012)], "honey", (x, y, 0), 8, rot_x(90))
        y += q * 1.78


def drawers_in(k, w, h, d):
    """Small drawers for screws and springs."""
    n, m = max(2, round(w / .27)), 2
    for i in range(n):
        for j in range(m):
            x, y = -w / 2 + w / n * (i + .5), h / m * (j + .5)
            k.block((w / n - .012, h / m - .012, .06), (x, y + .004, d / 2 - .05), "honey", .008, skip="-z", grain="x")
            knob(k, x, y, d / 2 - .022, .014)


STOCK = {"Paint room": pots_in, "Brush store": pots_in, "Storeroom": drawers_in, "Engine room": drawers_in, "Clock room": drawers_in}


def shelves(k, w, h, d, s):
    x, y, z = s["at"]
    P.shelves(k, w, h, d, STOCK.get(s["area"], toys_in), paint(x, y, z) if y >= 0 else "hewn")
    with k.placed((0, 0, -d / 2 + .02), 180):                       # The back, for shelves in the middle of a room.
        P.boards(k, w - .02, h - .06, max(2, round(w / .3)), "hewn", z=.032)


def bookcase(k, w, h, d, s):
    if d < .65:
        P.shelves(k, w, h, d, books_in, "honey")
        return
    for yaw in (0, 180):                                           # Books on both sides, back to back.
        with k.placed(yaw=yaw):
            with k.placed((0, 0, d / 4)):
                P.shelves(k, w, h, d / 2, books_in, "honey")


def cloth_shelves(k, w, h, d, s):
    P.shelves(k, w, h, d, rolls_in, "red")


def closed_table(k, w, h, d, s, body="hewn", top="honey"):
    P.counter(k, w, h, d, body, top)


def cutting_table(k, w, h, d, s):
    closed_table(k, w, h, d, s, "sage")
    n = round(w / .1)                                               # A tape measure along the front edge.
    for i in range(n):
        k.block((w / n, .004, .05), (-w / 2 + w / n * (i + .5), h + .001, d / 2 - .05), "sun" if i % 2 else "paper", .001, skip="-y", grain="x")


def desk(k, w, h, d, s):
    if s["area"] == "Library":
        closed_table(k, w, h, d, s, "hewn", "hewn")
        k.block((w - .22, .006, d - .22), (0, h + .002, 0), "felt", .002, skip="-y", grain="x")
    else:
        closed_table(k, w, h, d, s)


def platform(k, w, h, d, s):
    """A boarded floor on panelled sides."""
    n = max(2, round(d / .30))
    for i in range(n):
        g = (d + .05) / n
        parts = max(1, round(w / 2.6))
        cuts = np.linspace(-w / 2 - .025, w / 2 + .025, parts + 1)
        cuts[1:-1] += k.r.uniform(-.6, .6, parts - 1)
        for a, b in zip(cuts, cuts[1:]):
            k.block((b - a - .004, .05, g * .985), ((a + b) / 2, h - .025, -d / 2 - .025 + g * (i + .5)), "honey", .008, grain="x")
    c = paint(*s["at"])
    for i, a in sides(k, w, d):
        k.quad((-a / 2, 0, -.03), (a / 2, 0, -.03), (a / 2, h - .05, -.03), (-a / 2, h - .05, -.03), c)
        m = max(1, round(a / .9))
        for j in range(m + 1):
            k.block((.10, h - .05, .04), (-a / 2 + .05 + (a - .10) * j / m, (h - .05) / 2, -.014), "hewn", .010, skip="-z-y+y", grain="y")
        for y in (.05, h - .10):
            k.block((a - .1, .10, .035), (0, y, -.016), "hewn", .010, skip="-z", grain="x")


def cushion(k, w, d, y, high, mat="velvet"):
    """A long buttoned cushion lying on top of something."""
    n = max(1, round(w / .85))
    for i in range(n):
        g = w / n
        u, v = np.meshgrid(np.linspace(-1, 1, 17), np.linspace(-1, 1, 13))
        puff = (1 - np.abs(u) ** 6) ** .5 * (1 - np.abs(v) ** 6) ** .5
        dimple = sum(np.exp(-((u - a) ** 2 * (g / 2) ** 2 + (v - b) ** 2 * (d / 2) ** 2) / .004) for a in (-.45, .45) for b in (-.4, .4))
        Y = y + high * puff - .028 * dimple
        X, Z = u * (g / 2 - .004), v * d / 2
        f = k._on_strip(mat, g, d)
        with k.placed((-w / 2 + g * (i + .5), 0, 0)):
            k.grid(np.stack([X, Y, Z], -1), mat, f((u + 1) / 2, (v + 1) / 2), flip=True)
            for a in (-.45, .45):
                for b in (-.4, .4):
                    k.lathe([(.018, 0), (.016, .008), (0, .012)], "brass", (a * g / 2, y + high - .030, b * d / 2), 8)


def cushioned(k, w, h, d, s):
    P.counter(k, w, h - .10, d, paint(*s["at"]), "oak")
    cushion(k, w + .02, d + .02, h - .11, .115)


def curtain(k, w, h, d, s=None, mat="velvet"):
    """Heavy cloth in deep folds that fill the solid, on a brass rod."""
    n = max(30, round(w / .028))
    x = np.linspace(-w / 2, w / 2, n + 1)
    y = np.linspace(0, h - .03, 6)[:, None]
    wave = np.sin(x * TAU / .24 + .8 * np.sin(x * 2.3))
    fall = k._on_strip(mat, w, .6)
    u, v = np.meshgrid(np.linspace(0, 1, n + 1), y[:, 0] / h)
    for z in (1, -1):
        deep = d / 2 * (.70 + .30 * wave * z) * (1 - .10 * (y / h) ** 3)
        pts = np.stack([np.broadcast_to(x, (6, n + 1)), np.broadcast_to(y, (6, n + 1)) + .012, z * deep], -1)
        k.grid(pts, mat, fall(u, v), flip=z < 0)
    for e in (-1, 1):
        k.quad((e * w / 2, .012, -d / 2 * .8), (e * w / 2, .012, d / 2 * .8), (e * w / 2, h - .03, d / 2 * .75), (e * w / 2, h - .03, -d / 2 * .75), mat, normal=(e, 0, 0))
    k.quad((-w / 2, h - .035, d / 2 * .8), (w / 2, h - .035, d / 2 * .8), (w / 2, h - .035, -d / 2 * .8), (-w / 2, h - .035, -d / 2 * .8), mat)
    k.tube([(-w / 2 - .06, h + .012, 0), (0, h + .012, 0), (w / 2 + .06, h + .012, 0)], .022, "brass", 8, caps=True)
    m = round(w / .27)
    for i in range(m):
        t = np.linspace(0, TAU, 9)
        k.tube(np.stack([0 * t - w / 2 + w / m * (i + .5), h + .008 + np.cos(t) * .036, np.sin(t) * .036], 1), .007, "brass", 5)


def backdrop(k, w, h, d, s):
    """A painted sea in three rows of wooden waves under a paper sky."""
    k.block((w, h, d * .55), (0, h / 2, -d * .2), "sage", .008, grain="x")
    z = d * .075 + .002
    k.quad((-w / 2 + .05, .05, z), (w / 2 - .05, .05, z), (w / 2 - .05, h - .05, z), (-w / 2 + .05, h - .05, z), "paper")
    t = np.linspace(0, TAU, 21)[:-1]
    k.face([(w * .24 + math.cos(a) * .2, h * .74 + math.sin(a) * .2, z + .006) for a in t], "sun")
    for j, (y, c, high) in enumerate(((.62, "teal", .07), (.44, "blue", .09), (.26, "cobalt", .11))):
        x = np.linspace(-w / 2 + .05, w / 2 - .05, 49)
        top = y + high * np.abs(np.sin(x * TAU / (.62 + .1 * j) + j))
        zz = z + .012 * (j + 1)
        uv = k._on_strip(c, w, .24)
        q, v = np.meshgrid((x + w / 2) / w, [0, 1])
        k.grid(np.stack([np.stack([x, 0 * x + .05, 0 * x + zz], 1), np.stack([x, top, 0 * x + zz], 1)]), c, uv(q, v))
    for x in (-1, 1):
        k.block((.08, h, .12), (x * (w / 2 - .03), h / 2, 0), "sun", .014, skip="-y", grain="y")
    k.block((w + .04, .09, .13), (0, h - .045, 0), "sun", .014, grain="x")


def bench(k, w, h, d, s):
    P.counter(k, w, h, d, paint(*s["at"]), "honey")


def bed(k, w, h, d, s):
    P.bed_for_people(k, w, h, d, "blue" if s["at"][0] < 12 else "red")


def low_wall(k, w, h, d, s):
    P.panel(k, w, h, d, "hewn")


def post(k, w, h, d, s):
    k.block((w, h, d), (0, h / 2, 0), "hewn", .03, skip="-y", grain="y", wonk=.03)
    k.block((w + .07, .16, d + .07), (0, .08, 0), "oak", .02, skip="-y", grain="x")
    k.block((w + .10, .09, d + .10), (0, h - .045, 0), "oak", .02, grain="x")
    for yaw in (0, 180):
        with k.placed(yaw=yaw + 90):
            k.beam((0, h - .62, w * .3), (0, h - .06, w * .3 + .50), .11, .13, "hewn", .02)


def tie_beam(k, w, h, d, s):
    for a, b in ((-w / 2, 0), (0, w / 2)):
        k.block((b - a, h, d), ((a + b) / 2, h / 2, 0), "hewn", .035, grain="x", skip="-x" if b > a and a == 0 else "+x")
    for x in np.arange(-w / 2 + .8, w / 2, 1.6):
        for z in (-1, 1):
            k.lathe([(.035, 0), (.03, .018), (0, .024)], "black", (x, h * .5, z * d / 2), 8, rot_x(90 * z))
    for e in (-1, 1):
        k.block((.10, h + .05, d + .06), (e * w * .25, h / 2, 0), "black", .012, grain="y")


def bridge(k, w, h, d, s):
    n = round(w / .24)
    for i in range(n):
        k.block((w / n * .93, .05, d - .02), (-w / 2 + w / n * (i + .5), h - .025, 0), "honey" if i % 3 else "hewn", .010, rot_y(k.r.uniform(-.8, .8)), grain="z")
    for z in (-1, 1):
        for y in (.045,):
            k.tube([(-w / 2, y, z * (d / 2 - .10)), (0, y, z * (d / 2 - .10)), (w / 2, y, z * (d / 2 - .10))], .045, "linen", 8)
    k.quad((-w / 2, h - .052, -d / 2 + .02), (w / 2, h - .052, -d / 2 + .02), (w / 2, h - .052, d / 2 - .02), (-w / 2, h - .052, d / 2 - .02), "hewn")


# ---------------------------------------------------------------- the toys that are part of the house


def building_blocks(k, w, h, d, s):
    """A wall of painted blocks as big as suitcases."""
    rows = 4
    g = (h - .0) / rows
    n = max(1, round(w / .52))
    for j in range(rows):
        cuts = np.linspace(-w / 2, w / 2, n + 1)
        if j % 2 and n > 1:
            cuts = np.concatenate([[-w / 2], (cuts[:-1] + cuts[1:]) / 2, [w / 2]])
        for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
            c = "cherry" if (i + j) % 4 else ("sun", "cobalt")[(i + j) // 4 % 2]
            k.block((b - a - .006, g - .006, d), ((a + b) / 2, g * (j + .5), 0), c, .022, grain="x")
    m = max(1, round(w / .42))
    for i in range(m):                                              # Low battlements, so that nobody takes cover behind air.
        if i % 2 == 0:
            k.block((w / m * .92, .07, d + .02), (-w / 2 + w / m * (i + .5), h + .034, 0), "sun", .016, skip="-y", grain="x")


def castle_tower(k, w, h, d, s):
    r = w / 2
    y, rows = 0, 5
    for j in range(rows):
        g = (h - .16) / rows
        k.turned([(r - .05, y + .002), (r - .022, y + .002), (r, y + .024), (r, y + g - .024), (r - .022, y + g - .002), (r - .05, y + g - .002)], "cobalt" if j % 2 else "sun", sharp=(1, 2, 3, 4), sides=28)
        y += g
    k.lathe([(r - .04, 0), (r - .04, h - .1)], "hewn", sides=20)
    k.turned([(r - .03, y - .01), (r + .05, y + .02), (r + .06, y + .05), (r + .06, h), (0, h)], "cherry", sharp=(3,), sides=28)
    for i in range(8):
        t = TAU * i / 8
        with k.placed((math.cos(t) * (r - .03), h - .002, math.sin(t) * (r - .03)), 90 - math.degrees(t)):
            k.block((.20, .08, .14), (0, .038, 0), "cherry", .014, skip="-y")
    k.lathe([(.022, h), (.018, h + .95), (.03, h + .97), (.03, h + 1.0), (0, h + 1.03)], "brass", sides=8)
    t = np.linspace(0, 1, 9)
    X = np.stack([.02 + .5 * t, 0 * t, .05 * np.sin(t * 5)], 1)
    P._cloth(k, np.stack([X + (0, h + .90, 0) - np.outer(t, (0, .13, 0)), X + (0, h + .62, 0) + np.outer(t, (0, .13, 0))]), "red" if s["at"][0] < 0 else "blue", .5, .3)


def castle_keep(k, w, h, d, s):
    k.block((w, h - .14, d), (0, (h - .14) / 2, 0), "cobalt", .03, skip="-y", grain="y")
    k.block((w + .07, .10, d + .07), (0, .05, 0), "sun", .02, skip="-y", grain="x")
    k.block((w + .10, .15, d + .10), (0, h - .075, 0), "cherry", .025, grain="x")
    for i, a in sides(k, w, d):
        k.block((a * .92, .07, .02), (0, h * .60, .005), "sun", .008, skip="-z", grain="x")
        for x in (-.26, .26):                                        # Two windows, and a gate at the front.
            arch_shape(k, x, h * .66, .20, .28, .006, "soot", "sun")
        if i % 2 == 0:
            arch_shape(k, 0, .10, .46, .72, .006, "hewn", "sun")
        for x in (-1, 1):
            k.block((a * .22, .06, .12), (x * a * .32, h + .028, -.05), "cherry", .014, skip="-y", grain="x")


def arch_shape(k, x, y, w, h, z, fill, frame):
    """A flat round-headed door or window with a raised frame."""
    r = w / 2
    t = np.linspace(0, math.pi, 13)
    k.face([(x - r, y, z), (x + r, y, z), *[(x + r * math.cos(a), y + h - r + r * math.sin(a), z) for a in t]], fill)
    path = [(x + r, y, z), *[(x + r * math.cos(a), y + h - r + r * math.sin(a), z) for a in t], (x - r, y, z)]
    k.tube(path, .022, frame, 6)


def dolls_house(k, w, h, d, s):
    """Three storeys under a steep roof that is cut off flat."""
    wall = 1.52
    k.block((w - .06, wall, d - .06), (0, wall / 2, 0), "sun", .02, skip="-y+y", grain="x")
    k.block((w, .12, d), (0, .06, 0), "hewn", .015, skip="-y", grain="x")
    for y in (.80, wall):
        k.block((w + .02, .07, d + .02), (0, y, 0), "paper", .015, grain="x")
    inset = .10
    for i, a in sides(k, w, d):
        deep = d if i % 2 == 0 else w
        y0, y1 = wall + .035, h - .05
        n = 5
        for j in range(n):                                          # Rows of shingles.
            u0, u1 = j / n, (j + 1) / n
            z0, z1 = .02 - inset * u0, .0 - inset * u1
            e0, e1 = a / 2 - inset * u0 + .015, a / 2 - inset * u1
            k.quad((-e0, y0 + (y1 - y0) * u0, z0), (e0, y0 + (y1 - y0) * u0, z0), (e1, y0 + (y1 - y0) * u1, z1), (-e1, y0 + (y1 - y0) * u1, z1), "cherry")
        m = max(2, round(a / .55))
        for j in range(m):
            x = -a / 2 + a / m * (j + .5)
            if i == 0 and j == m // 2:
                arch_shape(k, x, .12, .34, .58, -.022, "leaf", "paper")
            else:
                doll_window(k, x, .30, -.025)
            doll_window(k, x, 1.00, -.025)
            if j % 2 == 0:
                with k.placed((x, y0 + .06, -.055)):
                    k.block((.26, .34, .12), (0, .17, 0), "sun", .012, skip="-z")
                    doll_window(k, 0, .05, .062, .15, .20)
    k.block((w - 2 * inset + .05, .06, d - 2 * inset + .05), (0, h - .03, 0), "hewn", .015, grain="x")


def doll_window(k, x, y, z, w=.24, h=.34):
    k.quad((x - w / 2, y, z + .003), (x + w / 2, y, z + .003), (x + w / 2, y + h, z + .003), (x - w / 2, y + h, z + .003), "pane")
    for u in (-1, 0, 1):
        k.block((.022, h, .016), (x + u * w / 2, y + h / 2, z + .006), "paper", .004, skip="-z", grain="y")
    for v in (0, .5, 1):
        k.block((w + .03, .022, .018), (x, y + h * v, z + .007), "paper", .004, skip="-z", grain="x")


def railway_table(k, w, h, d, s):
    P.counter(k, w, h - .02, d, "leaf", "hewn")
    k.block((w - .06, .024, d - .06), (0, h - .010, 0), "felt", .006, skip="-y", grain="x")


def railway(f):
    """A track that runs round the horseshoe and back, on the three tables."""
    tables = [s for s in f.solids if s.get("part") == "railway table"]
    if len(tables) != 3:
        return
    k = f.maker("railway")
    lo, hi = (np.array([fn(b[i][j] for b in map(bounds_any, tables)) for j in range(3)]) for i, fn in ((0, min), (1, max)))
    inner = bounds_any(next(s for s in tables if s["size"][2] > s["size"][0]))
    y = hi[1] + .004
    x0, x1, z0, z1, xi, zi0, zi1 = lo[0] + .25, hi[0] - .25, lo[2] + .25, hi[2] - .25, inner[0][0] + .25, inner[0][2] - .25, inner[1][2] + .25
    path = round_corners([(x0, z0), (x1, z0), (x1, z1), (x0, z1), (x0, zi1), (xi, zi1), (xi, zi0), (x0, zi0)], .24)
    d = np.roll(path, -1, 0) - path
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(d, axis=1))])
    ring = np.concatenate([path, path[:1]])
    at = lambda q: np.stack([np.interp(q % L[-1], L, ring[:, i]) for i in (0, 1)], -1)
    n = round(L[-1] / .115)
    for i in range(n):
        p, q = at(L[-1] * i / n), at(L[-1] * i / n + .02)
        with k.placed((p[0], y, p[1]), math.degrees(math.atan2(q[0] - p[0], q[1] - p[1]))):
            k.block((.19, .014, .045), (0, .007, 0), "hewn", .003, skip="-y", grain="x")
    s = np.linspace(0, L[-1], round(L[-1] / .07) + 1)
    p, q = at(s), at(s + .01)
    side = np.stack([(q - p)[:, 1], -(q - p)[:, 0]], 1)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    for u in (-1, 1):
        r = p + side * .062 * u
        k.tube(np.stack([r[:, 0], 0 * s + y + .020, r[:, 1]], 1), .008, "black", 5)


def round_corners(points, r, n=5):
    p, out = np.array(points, "f8"), []
    for a, b, c in zip(np.roll(p, 1, 0), p, np.roll(p, -1, 0)):
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        for t in np.linspace(0, 1, n + 1):
            out.append((1 - t) ** 2 * (b + u * r) + 2 * t * (1 - t) * b + t * t * (b + v * r))
    return np.array(out)


# ---------------------------------------------------------------- machinery


def gear(k, r, teeth, deep, mat, spokes=6, solid=False, hub="black", rim=.80):
    """A toothed wheel that faces +Z, its middle at the origin. A `solid` one has a plate behind its spokes."""
    face = rot_x(90)
    tooth = .16 * r ** .5
    ro, ri, z = r - tooth, r * rim - tooth * .3, deep / 2
    k.turned([(ri, -z), (ro - .01, -z), (ro, -z + .01), (ro, z - .01), (ro - .01, z), (ri + .01, z), (ri, z - .01), (ri, -z)], mat, sharp=(1, 2, 3, 4, 5, 6), sides=max(24, teeth * 2), turn=face)
    for i in range(teeth):
        a = 360 * i / teeth
        with k.placed(turn=rot_z(a)):
            k.block((tooth + .03, TAU * ro / teeth * .52, deep * .96), (ro + tooth / 2 - .015, 0, 0), mat, min(.012, tooth * .15), skip="-x", grain="z")
    for i in range(spokes):
        with k.placed(turn=rot_z(360 * i / spokes)):
            k.block((ri - r * .10 + .04, r * .13 + .02, deep * .62), ((ri + r * .10) / 2, 0, 0), mat, .014, skip="-x+x", grain="x")
            k.lathe([(.022 + .012 * r, 0), (.018 + .010 * r, .02), (0, .026)], hub, (ro * .5 + ri * .5, 0, z), 8, face)
    for q in (1, -1):
        k.turned([(r * .22, -.002), (r * .22, z * .8), (r * .19, z * 1.1), (r * .11, z * 1.15), (r * .11, z * 1.55), (r * .085, z * 1.7), (0, z * 1.7)], hub if q > 0 or solid else mat, sharp=(1, 3, 4), sides=20, turn=rot_x(90 * q))
    if solid:
        k.lathe([(ri + .02, -z * .35), (ri + .02, z * .35)], mat, sides=24, turn=face)
        for q in (-1, 1):
            t = np.linspace(0, TAU, 33)
            k.grid(np.stack([np.stack([np.cos(t) * e, np.sin(t) * e, 0 * t + q * z * .35], 1) for e in (ri + .02, r * .12)]), "bronze", ring_uv(k, "bronze", ri, t), flip=q > 0)


def ring_uv(k, mat, r, t):
    f = k._on_strip(mat, TAU * r * .7, .4)
    u, v = np.meshgrid(np.abs(2 * t / TAU - 1), [0, 1])
    return f(u, v)


def works(f):
    """The shaft and wheels of the great clock, which come up from the engine room through the hall."""
    k = f.maker("works")
    for s in f.solids:
        part, (w, h, _) = s.get("part"), s["size"]
        if part == "gear":
            with k.placed(np.array(s["at"]) + (0, h / 2, 0), turn=rot_x(-90)):
                gear(k, w / 2 + .06, 30 if w > 2.5 else 22, h, "gold", 6, solid=True)
        elif part == "shaft":
            with k.placed(s["at"]):
                k.lathe([(w / 2, 0), (w / 2, h)], "black", sides=16)
                for y in np.arange(.5, h, 1.15):
                    k.turned([(w / 2, y - .09), (w / 2 + .05, y - .07), (w / 2 + .05, y + .07), (w / 2, y + .09)], "gold", sharp=(1, 2), sides=18)
        elif part == "shaft foot":
            with k.placed(s["at"]):
                k.turned([(w / 2, 0), (w / 2, h * .45), (w / 2 - .05, h * .5), (w / 2 - .05, h - .05), (w / 2 - .10, h), (0, h)], "black", sharp=(1, 2, 3, 4), sides=28)
                k.turned([(w * .30, h - .01), (w * .30, h + .05), (w * .2, h + .07)], "gold", sharp=(1,), sides=22)
                for i in range(10):
                    a = TAU * i / 10
                    k.lathe([(.04, 0), (.034, .025), (0, .03)], "gold", (math.cos(a) * w * .40, h - .005, math.sin(a) * w * .40), 6)
        elif part == "vat":
            with k.placed(s["at"]):
                vat(k, w / 2, h)
        elif part == "castle tower":
            with k.placed(s["at"]):
                castle_tower(k, w, h, w, s)


def vat(k, r, h):
    """A copper kettle with iron hoops and a lid of boards."""
    k.turned([(r - .10, 0), (r - .03, .06), (r, .16), (r, h - .16), (r + .04, h - .14), (r + .05, h - .06), (r + .02, h - .02), (r - .05, h - .02)], "copper", sharp=(2, 3, 5), sides=44)
    for y in (.22, h * .55):
        k.turned([(r, y - .045), (r + .025, y - .04), (r + .025, y + .04), (r, y + .045)], "black", sharp=(1, 2), sides=44)
    for i in range(26):
        a = TAU * i / 26
        k.lathe([(.02, 0), (.017, .014), (0, .018)], "gold", (math.cos(a) * (r + .024), .22, math.sin(a) * (r + .024)), 6, rot_y(-math.degrees(a)) @ rot_z(-90))
    n = 8
    q = r - .05
    for i in range(n):
        x = -q + 2 * q / n * (i + .5)
        half = math.sqrt(max(q * q - (abs(x) - q / n * .2) ** 2, .05)) - .02
        k.block((2 * q / n * .985, .05, half * 2), (x, h - .025, 0), "honey", .010, grain="z")
    for z in (-q * .5, q * .5):
        k.block((q * 1.55, .035, .12), (0, h + .015, z), "hewn", .010, skip="-y", grain="x")


def engine(k, w, h, d, s):
    """A squat steam engine: an iron block with ribs, a flywheel set into its long side, and brass pipes."""
    k.block((w, h * .30, d), (0, h * .15, 0), "black", .03, skip="-y", grain="x")
    k.block((w - .10, h * .72, d - .10), (0, h * .62, 0), "leaf", .04, grain="x")
    k.block((w, .09, d), (0, h - .045, 0), "black", .025, grain="x")
    for i, a in sides(k, w, d):
        for x in np.linspace(-a / 2 + .08, a / 2 - .08, 3 if a < 2 else 4):
            k.block((.09, h * .62, .06), (x, h * .62, -.03), "black", .014, skip="-z", grain="y")
        for x in np.linspace(-a / 2 + .15, a / 2 - .15, round(a / .24)):
            k.lathe([(.024, 0), (.02, .016), (0, .02)], "gold", (x, h * .22, 0), 7, rot_x(90))
        if i % 2 == 0:
            with k.placed((-a * .16, h * .62, -.02)):
                gear(k, h * .30, 18, .08, "gold", 5)
            with k.placed((a * .30, h * .66, -.03)):
                dial(k, .16)
        else:
            for x in (-.34, 0, .34):
                k.tube([(x, h * .34, .0), (x, h * .5, .02), (x, h * .74, .02), (x, h * .90, .0)], .045, "copper", 9)


def dial(k, r):
    """A pressure gauge."""
    k.turned([(r, -.02), (r, .04), (r - .02, .05), (r - .035, .035)], "gold", sharp=(1, 2), sides=20, turn=rot_x(90))
    t = np.linspace(0, TAU, 21)[:-1]
    k.face([(math.cos(a) * (r - .03), math.sin(a) * (r - .03), .034) for a in t], "dial")
    k.beam((-.02, -.02, .040), (r * .5, r * .45, .040), .012, .006, "cherry", .002, up=(0, 0, 1))
    for i in range(7):
        a = math.radians(-30 + 40 * i)
        k.beam((math.cos(a) * r * .62, math.sin(a) * r * .62, .038), (math.cos(a) * r * .74, math.sin(a) * r * .74, .038), .009, .005, "soot", .002, up=(0, 0, 1))


def boiler(k, w, h, d, s):
    """A brick housing with the iron front of the boiler in it, a fire behind bars, and gauges."""
    size = P.metres("brick")
    for i, a in sides(k, w, d):
        k.face([(-a / 2, 0, -.02), (a / 2, 0, -.02), (a / 2, h, -.02), (-a / 2, h, -.02)], "brick", uv=np.array([(-a / 2 / size, 1), (a / 2 / size, 1), (a / 2 / size, 1 - h / size), (-a / 2 / size, 1 - h / size)]))
        for x in (-1, 1):
            k.block((.12, h, .05), (x * (a / 2 - .05), h / 2, -.012), "black", .012, skip="-z-y", grain="y")
        k.block((a, .12, .05), (0, h - .06, -.008), "black", .012, skip="-z", grain="x")
    k.quad((-w / 2, h, d / 2 - .02), (w / 2, h, d / 2 - .02), (w / 2, h, -d / 2 + .02), (-w / 2, h, -d / 2 + .02), "black")
    with k.placed((0, 0, d / 2 - .02)):
        r = min(w, h) * .43
        with k.placed((0, h * .54, 0)):
            k.turned([(r, -.02), (r, .05), (r - .05, .07), (r - .16, .07), (r - .18, .05), (0, .055)], "black", sharp=(1, 2, 3, 4), sides=44, turn=rot_x(90))
            for i in range(18):
                a = TAU * i / 18
                k.lathe([(.03, 0), (.025, .02), (0, .026)], "gold", (math.cos(a) * (r - .10), math.sin(a) * (r - .10), .068), 7, rot_x(90))
            with k.placed((0, r * .46, .06)):
                dial(k, .19)
            for x in (-1, 1):
                k.tube([(x * r * .52, r * .1, .05), (x * r * .52, r * .1, .13), (x * r * .52, r * .5, .13), (x * r * .30, r * .5, .10)], .022, "copper", 8)
            with k.placed((0, -r * .30, .062)):
                k.quad((-.36, -.20, .002), (.36, -.20, .002), (.36, .20, .002), (-.36, .20, .002), "ember")
                k.quad((-.30, -.20, .004), (.30, -.20, .004), (.22, -.03, .004), (-.22, -.03, .004), "flame")
                for x in np.linspace(-.36, .36, 8):
                    k.block((.032, .42, .035), (x, 0, .014), "black", .008, grain="y")
                for y in (-.21, .21):
                    k.block((.84, .06, .045), (0, y, .014), "black", .012, grain="x")
    for x in (-w * .32, w * .32):                                    # Pipes up to the ceiling.
        k.lathe([(.11, h - .02), (.11, h + .06), (.075, h + .08), (.075, -SLAB - LOW)], "copper", (x, 0, -d * .12), 14)


def coal(k, w, h, d, s):
    for i, a in sides(k, w, d):
        P.boards(k, a, h - .10, 3, "hewn", z=.0, upright=False, thick=.05)
        for x in (-1, 1):
            k.block((.10, h - .06, .07), (x * (a / 2 - .05), (h - .06) / 2, -.02), "hewn", .012, skip="-z-y", grain="y")
    r = k.r
    nx, nz = round(w / .17), round(d / .17)
    k.quad((-w / 2, h - .16, d / 2 - .04), (w / 2, h - .16, d / 2 - .04), (w / 2, h - .16, -d / 2 + .04), (-w / 2, h - .16, -d / 2 + .04), "soot")
    for i in range(nx):
        for j in range(nz):
            x, z = -w / 2 + .13 + (w - .26) * i / (nx - 1), -d / 2 + .13 + (d - .26) * j / (nz - 1)
            q = r.uniform(.13, .20)
            k.block((q, q * .8, q), (x + r.uniform(-.03, .03), h - q * .4 + r.uniform(-.05, .01), z + r.uniform(-.03, .03)), "soot", q * .22,
                    rot_y(r.uniform(0, 90)) @ rot_x(r.uniform(-25, 25)), wonk=.12)


def pendulum_case(k, w, h, d, s):
    """The case of the great clock, with its pendulum behind glass."""
    k.block((w - .06, h, d - .06), (0, h / 2, 0), "hewn", .02, skip="-y", grain="y")
    k.block((w, .18, d), (0, .09, 0), "oak", .02, skip="-y", grain="x")
    k.block((w + .04, .16, d + .04), (0, h - .08, 0), "oak", .03, grain="x")
    for i, a in sides(k, w, d):
        n = 3 if a > 2 else 1
        g = (a - .12) / n
        for j in range(n):
            x = -a / 2 + .06 + g * (j + .5)
            wide = g - .16
            if n == 3 and j == 1:
                k.quad((x - wide / 2, .30, -.026), (x + wide / 2, .30, -.026), (x + wide / 2, h - .28, -.026), (x - wide / 2, h - .28, -.026), "pane")
                k.block((.035, h - 1.15, .012), (x, h * .62, -.018), "gold", .004, skip="-z", grain="y")
                k.turned([(.26, -.01), (.26, .014), (.22, .03), (0, .034)], "gold", at=(x, .72, -.024), sharp=(1, 2), sides=30, turn=rot_x(90))
            else:
                k.block((wide, h * .40, .03), (x, h * .30, -.018), "oak", .012, skip="-z", grain="y")
                k.block((wide, h * .34, .03), (x, h * .73, -.018), "oak", .012, skip="-z", grain="y")
            for u in (-1, 1):
                k.block((.05, h - .5, .04), (x + u * (wide / 2 + .015), h / 2, -.012), "honey", .010, skip="-z", grain="y")
            for y in (.27, h - .25):
                k.block((wide + .08, .05, .04), (x, y, -.012), "honey", .010, skip="-z", grain="x")


def clockwork(k, w, h, d, s):
    """The works behind the clock's face: a dark plate in an iron frame, covered with wheels on both sides."""
    k.block((w - .04, h - .04, d * .5), (0, h / 2, 0), "black", .02, grain="x")
    for x in (-1, 0, 1):
        k.block((.14, h, d - .06), (x * (w / 2 - .07), h / 2, 0), "hewn", .02, skip="-y", grain="y")
    for y in (.08, h - .08):
        k.block((w, .16, d - .04), (0, y, 0), "hewn", .02, grain="x")
    z = d / 4 + .055
    for yaw in (0, 180):
        with k.placed(yaw=yaw):
            for x, y, r, teeth, mat, turn in ((-.98, 1.18, .60, 24, "gold", 0), (-.20, 1.62, .36, 14, "bronze", 7), (.36, 1.02, .52, 20, "gold", 3), (1.12, 1.42, .44, 16, "bronze", 5),
                                              (-.32, .62, .34, 13, "copper", 9), (1.10, .56, .34, 13, "gold", 2), (.42, 1.80, .25, 10, "copper", 4)):
                with k.placed((x, y, z), turn=rot_z(turn)):
                    gear(k, r, teeth, .085, mat, 5)


MAKERS = {"workbench": workbench, "cupboard": painted_cupboard, "shelves": shelves, "bookcase": bookcase, "cloth shelves": cloth_shelves, "table": desk, "cutting table": cutting_table,
          "counter": lambda k, w, h, d, s: closed_table(k, w, h, d, s, "cobalt"), "podium": platform, "stage": platform, "window seat": cushioned, "cushion bench": cushioned, "curtain": curtain, "backdrop": backdrop,
          "bench": bench, "bed for people": bed, "panel": low_wall, "post": post, "tie beam": tie_beam, "bridge": bridge, "rack": lambda k, w, h, d, s: P.rack(k, w, h, d, "hewn"),
          "castle wall": building_blocks, "castle keep": castle_keep, "doll's house": dolls_house, "railway table": railway_table,
          "engine": engine, "boiler": boiler, "coal": coal, "pendulum case": pendulum_case, "clockwork": clockwork}


# ---------------------------------------------------------------- slides


def slides(f):
    """The toy slide and the toy chute: a polished bed, closed down to the floor on both sides."""
    for i, s in enumerate(s for s in f.solids if s.get("part") == "ramp"):
        k = f.maker(f"slide{i}")
        w, t, L = s["size"]
        m, main = turned(s), s["look"].split(":")[1]
        bed, side = ("cobalt", "cherry") if main == "blue" else ("cherry", "cobalt")
        with k.placed(s["at"], turn=m):
            n = max(3, round(w / .24))
            for j in range(n):
                k.block((w / n, .06, L), (-w / 2 + w / n * (j + .5), t - .03, 0), bed, .004, grain="z", skip="-y")
            for u in (-1, 1):
                k.block((.05, .20, L), (u * (w / 2 - .005), t - .09, 0), "sun", .014, grain="z")
        top = np.array(s["at"]) + m[:, 1] * (t - .10)
        low, high = top - m[:, 2] * L / 2, top + m[:, 2] * L / 2
        if low[1] > high[1]:
            low, high = high, low
        along = (high - low) * (1, 0, 1)
        run = np.linalg.norm(along)
        foot, yaw = min(q["at"][1] for q in f.solids if q.get("part") == "under ramp" and q["look"] == s["look"]), math.degrees(math.atan2(along[0], along[2]))
        with k.placed((low[0], foot, low[2]), yaw):                  # +Z runs uphill.
            rise = lambda z: low[1] - foot + (high[1] - low[1]) * z / run
            n = round(run / .24)
            for u in (-1, 1):
                x = u * (w / 2 - .03)
                for j in range(n):
                    z0, z1 = run * j / n + .003, run * (j + 1) / n - .003
                    c = [(x, 0, z0), (x, 0, z1), (x, rise(z1), z1), (x, rise(z0), z0)]
                    k.face(c[::-1] if u > 0 else c, side if j % 4 else "sun")
                    k.quad((x - u * .01, 0, z1), (x - u * .01, 0, z1 + .006), (x - u * .01, rise(z1), z1 + .006), (x - u * .01, rise(z1), z1), "soot", normal=(u, 0, 0))
            k.quad((w / 2 - .03, 0, run), (-w / 2 + .03, 0, run), (-w / 2 + .03, rise(run), run), (w / 2 - .03, rise(run), run), side)


# ---------------------------------------------------------------- what hangs on the walls and from the rafters


def hall(f):
    k = f.maker("great clock")
    with k.placed((0, 6.15, -10.0)):                                 # The clock looks down the hall.
        r = 1.35
        k.turned([(r + .16, -.02), (r + .16, .10), (r + .10, .16), (r + .02, .16), (r, .09)], "gold", sharp=(1, 2, 3), sides=56, turn=rot_x(90))
        t = np.linspace(0, TAU, 57)[:-1]
        k.face([(math.cos(a) * (r + .01), math.sin(a) * (r + .01), .085) for a in t], "dial")
        k.turned([(r * .62, .085), (r * .62, .10), (r * .60, .10), (r * .60, .085)], "gold", sharp=(1, 2), sides=48, turn=rot_x(90))
        for i in range(60):
            with k.placed(turn=rot_z(6 * i)):
                if i % 5 == 0:
                    k.block((.075 if i % 15 else .11, .27, .022), (0, r * .80, .092), "cobalt", .008, skip="-z", grain="y")
                else:
                    k.block((.014, .06, .012), (0, r * .93, .090), "soot", .003, skip="-z")
        for turn, long, wide, z in ((-38, .74, .085, .125), (128, 1.10, .060, .150)):   # About twenty past ten.
            with k.placed(turn=rot_z(turn)):
                k.block((wide, long, .02), (0, long / 2 - .14, z), "black", .006, grain="y", taper=1)
                k.lathe([(wide * 1.3, -.01), (wide * 1.3, .012), (0, .014)], "black", (0, long * .62, z), 14, rot_x(90))
        k.lathe([(.10, .08), (.10, .17), (.06, .19), (0, .19)], "gold", sides=20, turn=rot_x(90))
        for i in range(12):
            a = TAU * (i + .5) / 12
            k.lathe([(.035, 0), (.03, .03), (0, .036)], "black", (math.cos(a) * (r + .09), math.sin(a) * (r + .09), .155), 8, rot_x(90))
        for x, y, q, teeth, mat, turn in ((-2.55, -.40, .62, 20, "gold", 3), (-3.42, .25, .48, 16, "bronze", 0), (2.62, -.30, .68, 22, "gold", 0), (3.60, .28, .54, 18, "bronze", 6), (2.75, .82, .42, 14, "copper", 4), (-2.55, .72, .46, 15, "copper", 8)):
            with k.placed((x, y + .35, .14), turn=rot_z(turn)):
                gear(k, q, teeth, .13, mat, 5)
    # The big wheels beside the great window, as in the approved picture.
    k = f.maker("window wheels")
    with k.placed((0, 0, OUTER[1]), 180):
        for x, y, r, teeth, mat, turn, deep in ((-4.75, 5.70, 1.32, 30, "gold", 0, .22), (-6.55, 4.55, .72, 16, "bronze", 5, .16), (-6.78, 6.62, .84, 18, "gold", 8, .16), (-3.50, 7.35, .50, 11, "bronze", 3, .15),
                                               (4.80, 6.05, 1.10, 25, "gold", 0, .20), (6.45, 5.25, .72, 16, "bronze", 4, .16), (6.40, 7.00, .60, 13, "gold", 2, .15), (3.62, 4.70, .56, 12, "copper", 8, .15)):
            with k.placed((x, y, .20), turn=rot_z(turn)):
                gear(k, r, teeth, deep, mat, 6)
                k.lathe([(r * .08, -.2), (r * .08, .05)], "black", sides=12, turn=rot_x(90))
        for x, s in ((-5.4, -1), (5.4, 1)):
            for y in (4.2, 7.1):
                k.block((4.6, .22, .16), (x, y, .06), "hewn", .03, skip="-z", grain="x", wonk=.03)
    # A drive shaft under the rafters, with belts down to the two benches.
    k = f.maker("drive")
    y = HIGH - .55
    for z, x0, x1, wheels in ((-2.6, -7.9, 7.9, (-4.65, 0, 4.2)), (9.0, -7.9, 7.9, (-3.5, 3.5))):
        k.tube([(x0, y, z), (0, y, z), (x1, y, z)], .045, "black", 10)
        for x in wheels:
            k.turned([(.09, -.10), (.36, -.10), (.38, -.085), (.33, 0), (.38, .085), (.36, .10), (.09, .10)], "honey", at=(x, y, z), sharp=(1, 2, 4, 5), sides=30, turn=rot_z(-90))
        for x in (x0 + .1, -2.2, 2.2, x1 - .1):
            k.block((.12, .75, .16), (x, y + .24, z), "black", .015, grain="y")
    for x in (-4.65, 4.2):                                          # Loose loops of belt that end well above anybody's head.
        t = np.linspace(0, TAU, 33)
        loop = np.stack([0 * t + x, y - .78 + np.cos(t) * 1.15, -2.6 + np.sin(t) * .36], 1)
        k.tube(loop, .028, "oak", 7)
    # Bunting between the galleries.
    for i, (a, b, sag) in enumerate((((-7.9, 6.9, -6.4), (7.9, 6.9, -4.2), .9), ((-7.9, 7.0, 2.6), (7.9, 7.0, 4.4), .95), ((-7.9, 6.9, 8.4), (7.9, 7.1, 6.0), .9))):
        bunting(f.maker(f"bunting{i}"), a, b, sag, 26)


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
            k.face((q if s > 0 else q[::-1]) + np.cross(q[1] - q[0], q[2] - q[0]) * 0 - out * .002 * s, ("cherry", "paper", "plush", "sun")[i % 4])


def lofts(f):
    railway(f)
    # Kites that dry under the roof of the kite loft.
    for i, (x, y, z, yaw, tilt, colours) in enumerate(((-15.6, 7.3, -9.6, 20, 35, ("cherry", "paper")), (-11.2, 7.6, -10.2, -30, 25, ("cobalt", "sun")), (-13.4, 7.9, -5.6, 65, 40, ("sun", "cherry")),
                                                       (-10.2, 7.7, -3.2, 10, 30, ("leaf", "paper")), (-16.6, 7.8, -3.4, -50, 38, ("plush", "sun")), (-13.0, 8.1, -.9, 150, 28, ("paper", "cobalt")))):
        k = f.maker(f"kite{i}")
        with k.placed((x, y, z), turn=rot_y(yaw) @ rot_x(-tilt)):
            kite(k, .75 + .1 * (i % 3), colours)
        k.tube([(x, y, z), (x + .02, y + 2.4 - .16 * abs(z) * .5, z)], .006, "linen", 4)
    # The inventor's flying machine.
    k = f.maker("flying machine")
    with k.placed((13.4, 7.15, -1.7), turn=rot_y(-62) @ rot_x(-6)):
        flying_machine(k)
    for p in ((12.6, 7.4, -1.3), (14.2, 7.4, -2.1)):
        k.tube([p, (p[0], 9.4, p[2])], .010, "linen", 5)
    # The front of the puppet theatre, above anybody's head.
    k = f.maker("theatre")
    s = next((s for s in f.solids if s.get("part") == "stage"), None)
    if s:
        (w, h, d), at = s["size"], np.array(s["at"])
        with k.placed((at[0], ROOF - .10, at[2] - d / 2 + .10)):
            with k.placed(yaw=180):
                k.block((w, .42, .14), (0, .20, 0), "cherry", .02, grain="x")
                k.block((w + .06, .08, .20), (0, .44, 0), "gold", .018, grain="x")
                k.block((w + .02, .05, .18), (0, 0, 0), "gold", .014, grain="x")
                n = 9
                for i in range(n):
                    t = np.linspace(0, math.pi, 9)
                    g = w / n
                    for z, q in ((.075, 1), (-.075, -1)):
                        c = [(-w / 2 + g * (i + .5) + math.cos(a) * g / 2 * q, -.02 - math.sin(a) * .16, z) for a in t]
                        k.face(c[::-1], "velvet", normal=(0, 0, q))


def kite(k, s, colours):
    """Two colours on crossed sticks, with a tail."""
    top, bottom, left, right, mid = (0, s * .62, 0), (0, -s, 0), (-s * .56, 0, .05), (s * .56, 0, .05), (0, 0, 0)
    for i, (a, b) in enumerate(((top, left), (left, bottom), (bottom, right), (right, top))):
        for z in (1, -1):
            tri = np.array([mid, a, b], "f8") + (0, 0, .004 * z)
            k.face(tri if np.cross(tri[1] - tri[0], tri[2] - tri[0])[2] * z > 0 else tri[::-1], colours[i % 2])
    k.tube([top, mid, bottom], .010, "honey", 5)
    k.tube([left, (0, 0, .012), right], .010, "honey", 5)
    t = np.linspace(0, 1, 15)
    tail = np.stack([.12 * np.sin(t * 9) * t, -s - t * 1.1, .10 * np.cos(t * 7) * t], 1)
    k.tube(tail, .006, "linen", 4)
    for i in range(3, 15, 3):
        for u in (-1, 1):
            c = tail[i]
            for z in (1, -1):
                tri = np.array([c, c + (u * .10, .05, 0), c + (u * .10, -.05, 0)]) + (0, 0, .002 * z)
                k.face(tri if np.cross(tri[1] - tri[0], tri[2] - tri[0])[2] * z > 0 else tri[::-1], colours[i % 2])


def flying_machine(k):
    """A slender hull of ribs with two bat's wings and a propeller. Its nose points along +Z."""
    z = np.linspace(-1.5, 1.4, 15)
    r = .30 * np.sin(np.clip((z + 1.5) / 2.9, .02, .98) * math.pi) ** .55
    k.lathe(np.stack([r, z], 1), "honey", sides=14, turn=rot_x(90))
    for q, e in zip(z[1:-1:2], r[1:-1:2]):
        k.lathe([(e, q - .02), (e + .018, q - .015), (e + .018, q + .015), (e, q + .02)], "hewn", sides=14, turn=rot_x(90))
    span = 2.1
    for s in (-1, 1):
        ribs = [np.array([(0, .16, .55), (s * span * .5, .52, .75), (s * span, .34, .55)]), np.array([(0, .14, .1), (s * span * .45, .40, -.05), (s * span * .92, .20, -.32)]),
                np.array([(0, .12, -.35), (s * span * .35, .28, -.62), (s * span * .70, .06, -.95)]), np.array([(0, .10, -.75), (s * span * .2, .16, -1.0), (s * span * .38, .0, -1.32)])]
        t = np.linspace(0, 1, 8)[:, None]
        lines = [(1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c for a, b, c in ribs]
        for line in lines:
            k.tube(line, .020, "hewn", 6, radii=np.linspace(1.2, .5, 8))
        G = []
        for a, b in zip(lines, lines[1:]):
            for u in np.linspace(0, 1, 5)[:-1]:
                G.append(a * (1 - u) + b * u - np.array([0, .06, 0]) * math.sin(u * math.pi))
        G = np.array([*G, lines[-1]])
        f = k._on_strip("paper", 2.0, .24)
        u, v = np.meshgrid(np.linspace(0, 1, 8), np.linspace(0, 1, len(G)))
        for lift, flip in ((.004, s > 0), (-.004, s < 0)):
            k.grid(G + (0, lift, 0), "paper", f(u, v), flip=flip)
    k.lathe([(.09, 0), (.08, .08), (0, .14)], "gold", (0, 0, 1.38), 14, rot_x(90))
    for i in range(3):
        with k.placed((0, 0, 1.44), turn=rot_z(120 * i + 15)):
            k.block((.13, .62, .022), (0, .36, 0), "cherry", .010, rot_y(18), grain="y")


def on_walls(f):
    """Flat things that hang on the walls: drawings of toys, boards with tools, and a cuckoo clock."""
    for i, (at, face, make) in enumerate((
            ((9.95, 1.95, -13.6), "+z", plans), ((12.3, 1.95, -13.6), "+z", plans), ((18.6, 1.95, -9.4 + 2.2), "-x", plans), ((8.4, 1.95, -10.0), "+x", plans),
            ((-18.6, 1.95, -6.6 + 3.9), "+x", tools), ((-13.4, 1.95, -9.2), "+z", tools), ((-12.2, 1.95, 1.8), "-z", tools),
            ((-18.6, UP + 1.95, -9.1), "+x", tools), ((-8.4, UP + 1.95, -10.4), "-x", plans), ((18.6, UP + 1.95, 1.4), "-x", plans), ((18.6, UP + 1.95, -6.6), "-x", plans), ((12.9, UP + 1.95, -5.4), "-z", plans),
            ((10.8, 1.95, -5.6), "+z", plans), ((18.6, 1.95, -4.2), "-x", plans), ((8.4, 1.95, 2.0 - .2), "+x", plans), ((18.6, 1.95, 8.6), "-x", plans), ((-18.6, 1.95, 9.0), "+x", plans),
            ((-12.4, 1.95, 2.2), "+z", plans), ((-8.4, 1.95, 1.0), "-x", tools), ((-8.4, UP + 1.95, 7.9), "-x", plans), ((-12.6, UP + 1.95, 1.4), "+z", plans), ((14.0, UP + 1.95, 3.0), "+z", plans), ((8.4, UP + 1.95, 7.1), "+x", tools))):
        k = f.maker(f"on the wall{i}")
        with k.placed(at, FACE[face]):
            make(k)


def plans(k):
    """Two or three drawings of toys, pinned up."""
    n = int(k.r.integers(2, 4))
    for i in range(n):
        w, h = ((.52, .68), (.62, .46), (.42, .56))[k.r.integers(0, 3)]
        with k.placed(((i - (n - 1) / 2) * .68, k.r.uniform(-.07, .07), 0), turn=rot_z(k.r.uniform(-3, 3))):
            blue = k.r.random() < .45
            k.block((w, h, .008), (0, 0, .006), "blue" if blue else "paper", .002, skip="-z", grain="x")
            ink = "dial" if blue else "soot"
            draw(k, (wheel, tower_drawing, boat_drawing)[k.r.integers(0, 3)], min(w, h) * .36, ink)
            for x in (-1, 1):
                k.lathe([(.012, 0), (.010, .008), (0, .012)], "cherry", (x * (w / 2 - .03), h / 2 - .03, .010), 7, rot_x(90))


def draw(k, what, s, ink):
    for line in what():
        p = np.asarray(line, "f8") * s
        for a, b in zip(p, p[1:]):
            d = b - a
            L = np.linalg.norm(d)
            if L > 1e-6:
                e = np.array([-d[1], d[0]]) / L * .0035
                k.quad((*(a - e), .0112), (*(b - e), .0112), (*(b + e), .0112), (*(a + e), .0112), ink, normal=(0, 0, 1))


def _ring(x, y, r, n=18):
    return P.arc(x, y, r, 0, 360, n)


def wheel():
    """A toothed wheel."""
    a = np.linspace(0, TAU, 49)
    r = np.where(np.arange(49) // 2 % 2, 1.0, .84)
    return [np.stack([np.cos(a) * r, np.sin(a) * r], 1), _ring(0, 0, .58), _ring(0, 0, .16), *[[(math.cos(t) * .16, math.sin(t) * .16), (math.cos(t) * .58, math.sin(t) * .58)] for t in np.linspace(0, TAU, 7)[:-1]],
            [(-1.1, -1.18), (1.1, -1.18)]]


def tower_drawing():
    """A castle."""
    top = [(x + d, y) for i, x in enumerate(np.linspace(-.4, .24, 3)) for d, y in ((0, .5), (0, .7), (.16, .7), (.16, .5))]
    return [[(-.4, -1), (-.4, .5), *top, (.4, .5), (.4, -1), (-.4, -1)], [(-1, -1), (-1, 0), (-.4, 0)], [(1, -1), (1, 0), (.4, 0)], [(-1, -1), (1, -1)], [(0, .7), (0, 1.1), (.3, 1), (0, .9)],
            [(-.16, -1), *P.arc(0, -.62, .16, 180, 0, 8), (.16, -1)], _ring(0, .15, .13, 12)]


def boat_drawing():
    return [[(-1, -.3), (-.6, -.8), (.6, -.8), (1, -.3), (-1, -.3)], [(0, -.3), (0, 1)], [(.06, .95), (.8, -.15), (.06, -.15), (.06, .95)], [(-.06, .75), (-.6, -.15), (-.06, -.15), (-.06, .75)],
            np.stack([np.linspace(-1.1, 1.1, 21), -1 + .06 * np.sin(np.linspace(0, 14, 21))], 1)]


def tools(k):
    """A board with a toymaker's tools on it, as in the approved picture."""
    k.block((1.7, .85, .035), (0, 0, .015), "honey", .010, skip="-z", grain="x")
    z = .045
    for i in range(6):                                              # Chisels and screwdrivers.
        x = -.74 + i * .14
        k.lathe([(0, 0), (.020, 0), (.024, .07), (.015, .12), (0, .125)], TOYS[(i * 2) % 3], (x, .10, z), 8)
        k.block((.020, .19, .010), (x, .01, z), "black", .003, grain="y")
    k.block((1.0, .03, .03), (-.38, .10, .045), "hewn", .006, skip="-z", grain="x")
    for x in (.22, .44):                                            # Hammers.
        k.block((.026, .42, .026), (x, -.02, z), "oak", .006, grain="y")
        k.block((.16, .055, .045), (x, .20, z), "black", .010, grain="x")
    k.tube(P.arc(.68, .06, .10, 0, 360, 20) @ np.array([[1, 0, 0], [0, 1, 0]]) + (0, 0, z - .005), .012, "black", 6)
    for x, h in ((-.66, .26), (-.40, .20), (-.14, .24)):            # Saws, hung by their handles.
        k.face([(x - .03, -.12, .038), (x - .02, -.12 - h, .038), (x + .05, -.12 - h, .038), (x + .09, -.12, .038)], "black", normal=(0, 0, 1))
        k.block((.13, .05, .022), (x + .03, -.10, .044), "cherry", .010, skip="-z", grain="x")


def rugs(f):
    for i, (x, y, z, w, d, yaw, base) in enumerate(((0, 0, -1.6, 3.4, 2.2, 0, "velvet"), (12.0, 0, -10.6, 3.0, 2.0, 0, "plush"), (12.85, 0, -2.1, 1.7, 2.9, 0, "velvet"), (-12.9, UP, -11.6 + 3.0, 3.0, 1.9, 0, "velvet"),
                                                    (14.6, UP, 5.6, 3.2, 1.5, 0, "plush"), (12.1, UP, -8.0, 3.2, 1.9, 0, "velvet"))):
        rug(f.maker(f"rug{i}"), (x, y, z), w, d, base)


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


def lamps(f):
    """Green enamel shades, on the walls and from the ceilings. In the cellars they are iron lanterns."""
    f.lamps((FIRE,), lambda at: (wall_shade, hanging_shade) if at[1] > 0 else (P.lantern, P.hanging_lantern),
            lambda at: (hall_roof(at[0]) if abs(at[0]) < 8.2 else wing_roof(at[2])) - at[1])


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


# ---------------------------------------------------------------- the street outside


def town(f):
    """The fronts of the houses across the street, their roofs, and the cobbles far below."""
    names = ("teal", "olive", "blue", "red")
    for i, s in enumerate(s for s in f.solids if s.get("part") == "neighbour"):
        k = f.maker(f"house{i}")
        (w, h, d), (x, y, z) = s["size"], s["at"]
        face = ("-z" if z > 0 else "+z") if abs(z) > abs(x) * 14 / 19 and abs(z) > 27 else ("-x" if x > 0 else "+x")
        wide, deep = (w, d) if face[1] == "z" else (d, w)
        front = {"-z": (x, 0, z - d / 2), "+z": (x, 0, z + d / 2), "-x": (x - w / 2, 0, z), "+x": (x + w / 2, 0, z)}[face]
        with k.placed(front, FACE[face]):
            n = max(2, round(wide / 2.5))
            for floor in (-5.4, -2.0, 1.4, 4.4):
                if floor + 1.8 > y + h:
                    continue
                for j in range(n):
                    pick = k.r.integers(0, 8)
                    with k.placed((-wide / 2 + wide / n * (j + .5), floor, 0)):
                        P.closed_window(k, .95, 1.35, names[i % 4], glow=pick == 0, open_=pick not in (1, 2), flowers=("geranium-red", "geranium-pink") if pick == 3 and floor > 0 else None, far=True)
            for u in (3.15 + (i % 3) * .2, -3.4):
                k.block((wide, .18, .09), (0, u - .6, .03), "trim", .02, skip="-z", grain="x")
            k.block((wide + .5, .26, .30), (0, y + h - .10, .02), "trim", .03, skip="-z", grain="x")
            with k.placed((0, y + h, -deep / 2)):
                town_roof(k, wide + .5, deep + .8, 3.4)
    k = f.maker("street")
    size = P.metres("cobbles")
    for x0, z0, x1, z1 in ((-40, 14, 40, 27), (-40, -27, 40, -14), (-32, -14, -19, 14), (19, -14, 32, 14)):
        c = [(x0, -9, z1), (x1, -9, z1), (x1, -9, z0), (x0, -9, z0)]
        k.face(c, "cobbles", uv=np.array([(p[0] / size, p[2] / size) for p in c]))


def town_roof(k, w, d, rise):
    """Rows of round tiles, plain enough for something thirty steps away. The ridge runs along X."""
    cols, rows = round(w / .36), 6
    u = np.linspace(-w / 2, w / 2, cols * 2 + 1)
    bump = .075 * (np.arange(len(u)) % 2)
    for s in (1,):                                                   # Nobody sees the far side.
        for j in range(rows):
            t0, t1 = j / rows, (j + 1) / rows
            line = lambda t, lift: np.stack([u * s, rise * t + bump + lift, 0 * u + s * d / 2 * (1 - t)], 1)
            P_ = np.stack([line(t0, .07), line(t1, .03)])
            k.grid(P_, "far:roof", P_[..., [0, 2]])
            edge = np.stack([line(t0, -.02), line(t0, .07)])
            k.grid(edge, "far:roof", edge[..., [0, 1]])
    k.tube([(-w / 2, rise + .06, 0), (0, rise + .06, 0), (w / 2, rise + .06, 0)], .15, "far:roof", 8)
    for x in (-w * .28, w * .22):
        k.block((.75, 1.7, .55), (x, rise * .62 + .85, d * .16), "brickred", .02, skip="-y", grain="x")
        k.block((.90, .12, .70), (x, rise * .62 + 1.72, d * .16), "trim", .03, grain="x")
