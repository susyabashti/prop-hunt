"""The finished Rivals' Baths: glazed brick in blue and oxblood, a tiled pool, painted iron and brass.

Everything follows real swimming baths of about 1905: brown and coloured dados under white glazed brick, tiled pictures,
cast iron with turned brass, and an iron roof whose glass was taken out for the summer.
"""
import math

import numpy as np

import baths_sheets as prints
import parts as P
from baths import (BLUE_CLUB, BLUE_SHOWERS, BOATS, BOILERS, CEIL, CLUB_DOWN, CLUB_UP, DEEP_BAY, E, LAUNDRY, LEVEL, LOW, N, PASSAGE, PORTHOLES, RED_BAY, RED_DOWN, RED_SHOWERS, RED_UP, S, SAUNA, SHALLOW, SLAB, SLOPE, TICKETS, TOP, UP, W, WARM,
                   WARM_POOL, WARM_ROOM, inner)
from builder import FACE, Finish, _middle, bounds_any
from house import Corners, board, books_in, bunting, course, rug, sides, turned
from mesh import metres, rot_x, rot_y, rot_z
from pier import clinker, stretches

TAU = 2 * math.pi
FLAT = np.array([[1, 0, 0], [0, 1, 0]])
ROW = 4 / 54                                                             # One course of glazed brick.
DADO, BAND, FRIEZE = 15 * ROW, 17 * ROW, 36 * ROW                        # Heights of the bands on the ground floor,
UP_DADO, UP_BAND, UP_FRIEZE = 61 * ROW, 63 * ROW, 80 * ROW               # upstairs,
LOW_DADO, LOW_BAND = -27 * ROW, -26 * ROW                                # and in the cellars.
HEIGHTS = (DADO, BAND, FRIEZE, 38 * ROW, UP_DADO, UP_BAND, UP_FRIEZE, 82 * ROW, LOW_DADO, LOW_BAND, -.45)

ROOMS = [(*inner(BLUE_SHOWERS), 0, CEIL, "deckblue"), (*inner(BLUE_CLUB), 0, CEIL, "boards:warm"), (*inner(BOATS), 0, CEIL, "planks:warm"), (*inner(SAUNA), 0, CEIL, "planks:pine"), (*inner(RED_SHOWERS), 0, CEIL, "deckred"),
         (*inner(TICKETS), 0, CEIL, "deckred"), (*inner(BLUE_CLUB), UP, TOP, "boards:warm"), (*inner(TICKETS), UP, TOP, "boards:warm")]
ROOMS = [(W if r[0] < W + 1 else r[0], N if r[1] < N + 1 else r[1], E if r[2] > E - 1 else r[2], S if r[3] > S - 1 else r[3], *r[4:]) for r in ROOMS]
HALLS = [(WARM_ROOM[0], N, WARM_ROOM[2], -9.8, WARM - .1, CEIL), (PASSAGE[0], 11.3, PASSAGE[2], S, 0, CEIL)]   # Under a roof, but open to both sides' colours.
CELLARS = [(*r, LOW, -SLAB) for r in (BOILERS, LAUNDRY, *PORTHOLES)]
FURNITURE = {"basins", "bench", "boiler", "chimney", "counter", "desk", "filing cabinets", "lockers", "panel", "pillar", "planter", "porthole", "post", "pump", "rail", "rowing boat", "sauna bench", "score board", "shelves", "skylight",
             "stand", "stove", "sun bed", "table", "tank", "ticket desk", "towel stand", "towels", "trophy case", "wash tubs", "pool water", "ramp"}


def side(x):
    return "blue" if x < 0 else "red"


def in_box(p, rects, grow=.1):
    return any(r[0] - grow < p[0] < r[2] + grow and r[1] - grow < p[2] < r[3] + grow and r[4] - .1 < p[1] < r[5] + .1 for r in rects)


def in_pool(p):
    return p[1] < 0 and any(r[0] - .1 < p[0] < r[2] + .1 and r[1] - .1 < p[2] < r[3] + .1 for r in (DEEP_BAY, RED_BAY))


def banded(y, colour, low=0.0):
    """The bands of a wall that stands on the ground, upstairs or in the cellar."""
    dado, band, frieze, top = (DADO, BAND, FRIEZE, 38 * ROW) if low == 0 else (UP_DADO, UP_BAND, UP_FRIEZE, 82 * ROW)
    return f"glaze:{colour}" if y < dado else "glaze:ochre" if y < band else "glaze:cream" if y < frieze else f"glaze:{colour}" if y < top else "glaze:cream"


def look(s, axis, sign, p):
    """What a piece of a wall or floor is covered with."""
    part, kind = s.get("part"), s["look"].split(":")[0]
    if part in FURNITURE:
        return None
    room = next((r for r in ROOMS if r[0] < p[0] < r[2] and r[1] < p[2] < r[3] and r[4] - .1 < p[1] < r[5] + .1), None)
    mine = side(p[0] if abs(p[0]) > .001 else -1)
    if part == "step":
        if axis == 1:
            return None
        return "pooltile:aqua" if in_pool(p) else "glaze:" + mine if s["look"] != "wood" else "oakwood"
    if part in ("under ramp", "landing", "platform"):
        return "pooltile:aqua" if in_pool(p) else "stonework" if axis == 1 else "glaze:cream"
    if in_pool(p) or p[1] < 0 and WARM_POOL[0] - .7 < p[0] < WARM_POOL[2] + .7 and WARM_POOL[1] - .7 < p[2] < WARM_POOL[3] + .7:
        return "pooltile:aqua"
    if axis == 1 and sign > 0:                                           # Floors.
        if p[1] < -.5:
            return "paving:wet"
        if room:
            return room[6]
        if p[1] < 1:
            return "deck" + mine
        return "stonework" if part in ("stall", "basin wall") or p[1] > 4 or part == "outer wall" else "paving:roof"
    if axis == 1:                                                        # Ceilings.
        return "glaze:cream" if p[1] < -.2 else "plaster:white"
    if p[1] < -.2:
        return "glaze:sea" if p[1] < LOW_DADO else "glaze:ochre" if p[1] < LOW_BAND else "glaze:cream"
    if room and room[6] == "planks:pine":
        return "barnwood:pine"
    if room and room[6] == "boards:warm":                                # The club room, the trophies and the office: panels below, paper above.
        return "cherrywood:panel" if p[1] - room[4] < BAND else "clubpaper:" + mine
    return banded(p[1], mine, 0 if p[1] < 3.2 else UP)


def build(layout):
    f = Finish(layout, ROOMS, {})
    f.fine = .0105
    f.surfaces(look, covers=lambda s: "loosely" if s.get("part") == "step" else s.get("part") not in FURNITURE, bands=[(1, y, "walls") for y in HEIGHTS] + [(0, 0.0, "walls"), (0, 0.0)])
    steps(f)
    rails(f)
    f.openings(wishes)
    mouldings(f)
    pool(f)
    slide(f)
    furniture(f)
    ceilings(f)
    f.lamps(kinds=lambda at: (bulkhead, bulkhead_above) if at[1] < 0 else (globe, hanging_globe), roof=lambda p: .6)
    signs(f)
    dressing(f)
    iron_roof(f)
    beyond(f)
    return f


# ---------------------------------------------------------------- walls


def mouldings(f):
    """A rounded tile along the top of every dado, a foot of dark tile, and a little ledge under the ceiling."""
    glazed = lambda c: c[7].startswith("glaze") and _middle(c)[1] > 0
    k = f.maker("panels")
    for low in (0, UP):                                                 # Upright mouldings and a rail over the panels of the club rooms.
        for axis, sign, at, a, b in stretches(f, lambda c: c[7] == "cherrywood:panel", low, low + DADO):
            n = max(1, round((b - a) / .62))
            q = lambda u, y, d: (at + sign * d, y, u) if axis == 0 else (u, y, at + sign * d)
            size = lambda along, high, deep: (deep, high, along) if axis == 0 else (along, high, deep)
            g, hide = "z" if axis == 0 else "x", ("-" if sign > 0 else "+") + "xyz"[axis]
            for y, high, deep in ((low + .09, .18, .03), (low + BAND - .035, .07, .05), (low + BAND - .14, .10, .022)):
                k.block(size(b - a, high, deep), q((a + b) / 2, y, deep / 2), "oakwood", .010, skip=hide, grain=g)
            for i in range(n + 1):
                k.block(size(.09, BAND - .30, .022), q(min(max(a + (b - a) * i / n, a + .045), b - .045), low + (BAND - .02) / 2, .011), "oakwood", .008, skip=hide, grain="y")
    for name, lo, hi, high, deep, mat in (("dado", DADO, BAND, .045, .032, None), ("up dado", UP_DADO, UP_BAND, .045, .032, None), ("foot", 0, .15, .15, .022, "glaze:ink"), ("up foot", UP, UP + .15, .15, .022, "glaze:ink"), ("ledge", FRIEZE - .04, FRIEZE, .05, .040, "glaze:ochre")):
        k = f.maker(name)
        for axis, sign, at, a, b in stretches(f, glazed, lo, hi):
            for u, v in zip(*(lambda c: (c, c[1:]))(np.linspace(a, b, max(1, math.ceil((b - a) / 7)) + 1))):
                y = lo + high / 2 + (0 if "foot" in name else (BAND - DADO) - .02 if "dado" in name else 0)
                m = (u + v) / 2
                q = (at + sign * deep / 2, y, m) if axis == 0 else (m, y, at + sign * deep / 2)
                size = (deep, high, v - u) if axis == 0 else (v - u, high, deep)
                k.block(size, q, mat or "glaze:ochre", .012, skip=("-" if sign > 0 else "+") + "xyz"[axis], grain="z" if axis == 0 else "x")


def frame(k, w, h, t, mat, sill=False):
    """A painted moulding round an opening, on both faces of the wall, and what lines it."""
    for z, yaw in ((0, 0), (-t, 180)):
        with k.placed((0, 0, z), yaw):
            for s in (-1, 1):
                k.block((.13, h, .045), (s * (w / 2 + .055), h / 2, .018), mat, .012, skip="-z-y", grain="y")
                k.block((.16, .22, .06), (s * (w / 2 + .055), .11 + (0 if not sill else -.03), .022), mat, .012, skip="-z-y", grain="y")
            k.block((w + .30, .15, .05), (0, h + .065, .02), mat, .012, skip="-z", grain="x")
            k.block((w + .40, .05, .10), (0, h + .16, .045), mat, .014, skip="-z", grain="x")
            if sill:
                k.block((w + .36, .07, .10), (0, -.035, .035), mat, .014, skip="-z", grain="x")
    for x in (-1, 1):
        k.block((.03, h, t - .006), (x * (w / 2 - .010), h / 2, -t / 2), mat, .003, grain="y")
    k.block((w, .03, t - .006), (0, h - .010, -t / 2), mat, .003, grain="x")
    if sill:
        k.block((w, .03, t - .006), (0, .005, -t / 2), mat, .003, grain="x")


def leaf(k, w, h, paint):
    """A door with glass in its upper half and a brass plate to push, its lower corner at the origin, reaching along +X."""
    k.block((w, h, .045), (w / 2, h / 2, .024), paint, .010, skip="-z", grain="y")
    for u in (.29, .71):
        k.block((w * .34, h * .30, .02), (w * u, h * .24, .05), paint, .016, skip="-z", grain="y")
    k.quad((w * .14, h * .50, .049), (w * .86, h * .50, .049), (w * .86, h * .92, .049), (w * .14, h * .92, .049), "frosted")
    for a, b, c, d in ((.13, .49, .87, .49), (.13, .93, .87, .93), (.13, .49, .13, .93), (.87, .49, .87, .93), (.5, .49, .5, .93), (.13, .80, .87, .80)):
        k.beam((w * a, h * b, .056), (w * c, h * d, .056), .035, .03, paint, .006)
    k.block((.09, .30, .012), (w * .92, h * .47, .052), "brassy", .004, skip="-z")
    k.block((w * .90, .16, .010), (w * .5, .12, .052), "brassy", .003, skip="-z")


def doorway(k, w, h, t, trim, paint, way):
    frame(k, w, h, t, trim)
    if paint:
        with k.placed((way * (w / 2 + .13), .02, .05), scale=(way, 1, 1)):
            leaf(k, min(w - .08, 1.4), h - .08, paint)


def casement(k, w, h, t, trim):
    """A wide window that is always open: its upper lights stay shut, and one can climb through below."""
    frame(k, w, h, t, trim, sill=True)
    n = max(2, round(w / .5))
    top = h - .30
    k.block((w, .045, .05), (0, top, -t / 2), trim, .008, grain="x")
    for i in range(1, n):
        k.block((.035, .28, .04), (-w / 2 + w * i / n, h - .15, -t / 2), trim, .006, grain="y")
    for i in range(n):
        x = -w / 2 + w * i / n
        k.quad((x, top, -t / 2), (x + w / n, top, -t / 2), (x + w / n, h, -t / 2), (x, h, -t / 2), "clear")


def wishes(o, sign, outside):
    area, kind, at = o["area"], o["kind"], o["along"]
    x = at if o["axis"] == "x" else o["across"]
    trim = "enamel:cream"
    if o["area"] == "Sauna":
        return dict(draw=lambda k, w, h, t, *_: doorway(k, w, h, t, "oakwood", "enamel:oxblood" if abs(o["across"]) < 13 else None, 1 if at < -12 else -1))
    if kind == "arch":
        return dict(wall="glaze:cream", rise=.62, stones=True, draw=lambda k, w, h, t, a, b: arcade(k, w, h, t, a, b, side(x)))
    if kind == "window":
        return dict(draw=lambda k, w, h, t, *_: casement(k, w, h, t, trim))
    paint = "enamel:navy" if x < 0 else "enamel:oxblood"
    if o["area"] == "Long passage" and o["thick"] < .25:
        paint = None                                                     # Between the small rooms there is no place for a door to lie open.
    return dict(draw=lambda k, w, h, t, *_: doorway(k, w, h, t, trim, paint, 1 if int(abs(at) * 10) % 2 else -1))


def arcade(k, w, h, t, front, back, colour):
    """An arch of glazed brick with a ring of coloured bricks round it."""
    P.arch(k, w, h, t, "glaze:cream", .62, False, front, back)
    rise, half = .62, w / 2
    P.voussoirs(k, w, h - rise, rise, t, -t / 2, f"glaze:{colour}", broad=.22, proud=.035, n=max(9, round(w / .16)) | 1)
    n = round((h - rise) / (2 * ROW))
    for s in (-1, 1):
        for i in range(n):
            b = .225 if i % 2 else .15
            k.block((b, 2 * ROW * .97, t + .07), (s * (half + b / 2 - .012), 2 * ROW * (i + .5), -t / 2), f"glaze:{colour}" if i % 2 else "glaze:cream", .010, grain="x")


def steps(f):
    """Treads: tiled below the water and stone or oak above it, each with a dark edge that can be seen.

    The side of the flight is drawn by itself. So a tread stands a little proud of it or has no ends of its own, and
    a riser ends just inside: two faces in the very same place would tear one another apart in the game.
    """
    for i, s in enumerate(s for s in f.solids if s.get("part") == "step"):
        k = f.maker(f"step{i}")
        (lo, hi), down = bounds_any(s), s["down"]
        wide, deep = (hi[0] - lo[0], hi[2] - lo[2]) if down[1] == "z" else (hi[2] - lo[2], hi[0] - lo[0])
        with k.placed(((lo[0] + hi[0]) / 2, hi[1], (lo[2] + hi[2]) / 2), FACE[down]):
            if s["look"] == "wood":
                k.block((wide + .012, .045, deep + .047), (0, -.0225, .0115), "cherrywood", .012, grain="x")
                k.block((wide - .01, .185, .03), (0, -.135, deep / 2 - .014), "oakwood", .004, skip="-z", grain="x")
                k.block((wide - .06, .05, deep + .1), (0, -.22, -.02), "oakwood", .010, grain="z")
                k.block((wide - .30, .006, .05), (0, .002, deep / 2 - .02), "brassy", .002, skip="-y", grain="x")
            elif in_pool((np.asarray(lo) + hi) / 2 + (0, 0, 0)):
                k.block((wide, .06, deep + .02), (0, -.03, .002), "pooltile:aqua", .010, grain="x", skip="-x+x")
                k.block((wide + .024, .05, .07), (0, -.022, deep / 2 - .016), "pooltile:marine", .008, grain="x", skip="-z")
                k.block((wide - .02, .20, deep), (0, -.13, -.004), "pooltile:aqua", .003, skip="-y+y", grain="x")
            else:
                k.block((wide + .024, .06, deep + .05), (0, -.03, .008), "stonework", .014, grain="x")
                k.block((wide - .01, .18, .03), (0, -.14, deep / 2 - .016), "glaze:" + side(lo[0]), .004, skip="-z", grain="x")
                k.block((wide - .04, .16, deep), (0, -.13, -.01), "stonework", .003, skip="+y", grain="x")


def rails(f):
    """White iron with a brass hand rail, and a ring between every other pair of bars."""
    posts = Corners()
    for i, s in enumerate(s for s in f.solids if s.get("part") == "rail"):
        k = f.maker(f"rail{i}")
        w, h, d = s["size"]
        (lo, hi) = bounds_any(s)
        y = lo[1]
        a, b = ((lo[0], y, (lo[2] + hi[2]) / 2), (hi[0], y, (lo[2] + hi[2]) / 2)) if w > d else (((lo[0] + hi[0]) / 2, y, lo[2]), ((lo[0] + hi[0]) / 2, y, hi[2]))
        railing(k, a, b, h, posts, "enamel:navy" if lo[0] < -.1 else "enamel:oxblood")


def railing(k, a, b, h, posts, mat):
    a, d, L, _ = course(a, b)
    up = np.array([0, 1., 0])
    k.tube([a + up * (h - .022), a + d * L / 2 + up * (h - .022), a + d * L + up * (h - .022)], .024, "brassy", 8, caps=True)
    for y, r in ((.09, .014), (h - .17, .011)):
        k.tube([a + up * y, a + d * L + up * y], r, mat, 6)
    n = max(1, round(L / 1.75))
    for i in range(n + 1):
        p = a + d * L * i / n
        if posts.free(p):
            k.lathe([(.05, 0), (.05, .02), (.024, .05), (.020, .20), (.028, .24), (.020, .28), (.018, h - .20), (.028, h - .16), (.018, h - .10), (.022, h - .03)], mat, p, 8)
    m = max(2, round(L / .13))
    for i in range(m):
        p = a + d * L * (i + .5) / m
        k.tube([p + up * .09, p + up * (h - .17)], .008, mat, 5)
        if i % 2 == 0 and i + 1 < m:
            t = np.linspace(0, TAU, 11)
            k.tube(p + d * L / m / 2 + up * (h - .10) + np.outer(np.cos(t), d) * .052 + np.outer(np.sin(t), up) * .052, .006, mat, 5)


# ---------------------------------------------------------------- the pool


def flat_picture(k, name, w, h, z=0.0, part=(0, 1)):
    """A picture from the sheet of prints, facing +Z, its middle at the origin."""
    l, t, r, b = prints.place(name)
    l, r = l + (r - l) * part[0], l + (r - l) * part[1]
    k.face([(-w / 2, -h / 2, z), (w / 2, -h / 2, z), (w / 2, h / 2, z), (-w / 2, h / 2, z)], "bathprints", uv=np.array([(l, b), (r, b), (r, t), (l, t)]))


def strip(k, a, b, name, high):
    """A frieze from a to b along a wall that faces the left hand of whoever walks that way, cut where a wave ends."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    L, whole = np.linalg.norm(b - a), high * 1980 / 190
    turn = math.degrees(math.atan2(-(b - a)[2], (b - a)[0]))
    done = 0
    while done < L - .02:
        n = min(whole, L - done)
        with k.placed(a + (b - a) * (done + n / 2) / L, turn):
            flat_picture(k, name, n, high, 0, (0, n / whole))
        done += n


def outline():
    """The edge of the whole pool, both bays together, in the order in which the walls face inwards."""
    (a0, b0, a1, b1), (c0, d0, c1, d1) = DEEP_BAY, RED_BAY
    return [(a0, b1), (c0, b1), (c0, d1), (c1, d1), (c1, d0), (a1, d0), (a1, b0), (a0, b0)]


def pool(f):
    k = f.maker("coping")
    edge = outline()
    for i, (x0, z0) in enumerate(edge):
        x1, z1 = edge[(i + 1) % len(edge)]
        d = np.array([x1 - x0, z1 - z0], "f8")
        L = np.linalg.norm(d)
        d /= L
        out = np.array([-d[1], d[0]])                                   # Away from the water.
        inside = lambda p: any(r[0] < p[0] < r[2] and r[1] < p[1] < r[3] for r in (DEEP_BAY, RED_BAY))
        if inside(np.array([x0, z0]) + d * L / 2 + out * .1):
            out = -out
        n = max(1, round(L / .92))
        for j in range(n):                                              # Rounded stones that lean out over the water a little.
            m = np.array([x0, z0]) + d * L * (j + .5) / n + out * .17
            along = d[0] != 0
            k.block((L / n - .006, .07, .40) if along else (.40, .07, L / n - .006), (m[0], -.013 if along else -.017, m[1]), "stonework", .020, grain="x" if along else "z", skip="-y")
        a, b = (np.array([x0, z0]) - out * .004, np.array([x1, z1]) - out * .004)
        mid = -.045 - .10
        if d[0] * -out[1] - d[1] * -out[0] < 0:        # So that the picture faces the water.
            a, b = b, a
        for part in halves(a, b):
            strip(k, (part[0][0], mid, part[0][1]), (part[1][0], mid, part[1][1]), "frieze blue" if (part[0][0] + part[1][0]) / 2 < 0 else "frieze red", .19)
    # The floor that climbs from the deep bay to the shallow one.
    (p, r), m = SLOPE, metres("pooltile")
    z0, z1, long = DEEP_BAY[1], DEEP_BAY[3], math.hypot(r - p, SHALLOW - LOW)
    k.face([(p, LOW, z1), (r, SHALLOW, z1), (r, SHALLOW, z0), (p, LOW, z0)], "pooltile:aqua", uv=np.array([(0, z1 / m), (long / m, z1 / m), (long / m, z0 / m), (0, z0 / m)]), normal=(LOW - SHALLOW, r - p, 0))
    # Dark lines on the floor to swim along: down the deep bay, up the slope and through the shallow one.
    k = f.maker("lanes")
    for z in (-5.4, -3.6, -1.8, 0):
        lane(k, (DEEP_BAY[0] + 1.0, LOW, z), (SLOPE[0], LOW, z))
        lane(k, (SLOPE[0], LOW, z), (SLOPE[1], SHALLOW, z))
        if z > RED_BAY[1]:
            lane(k, (SLOPE[1], SHALLOW, z), (RED_BAY[2] - 1.0, SHALLOW, z))
    for z in (1.8, 3.6):
        lane(k, (1.9, SHALLOW, z), (RED_BAY[2] - (1.0 if z < 3 else 2.1), SHALLOW, z))  # The second ends before the steps.
    # The warm pool: a rim of stone, and a star in the middle of its floor.
    x0, z0, x1, z1 = WARM_POOL
    with k.placed(((x0 + x1) / 2, WARM + .012, (z0 + z1) / 2), turn=rot_x(-90)):
        flat_picture(k, "lane", 1.7, 1.7)
    for a, b, c, d in ((-5, -15.6, 5, -15.0), (-5, -12.2, 5, -11.6), (-5, -15.0, -4.4, -12.2), (4.4, -15.0, 5, -12.2)):
        along = c - a > d - b
        n = round((c - a if along else d - b) / .9)
        for j in range(n):
            w, e = ((c - a) / n, d - b) if along else (c - a, (d - b) / n)
            m = (a + w * (j + .5), (b + d) / 2) if along else ((a + c) / 2, b + e * (j + .5))
            k.block((w - .006, .05, e - .006), (m[0], -.302, m[1]), "stonework", .014, grain="x" if along else "z", skip="-y")
    # Brass rails to hold on to where the steps go down.
    for x, z, yaw in ((-6.2, -7.0, 0), (-7.0, -7.0, 0)):
        with k.placed((x, 0, z), yaw):
            t = np.linspace(0, math.pi, 13)
            k.tube([(0, 0, -.42), *[(0, .62 + .24 * math.sin(a), -.18 - .24 * math.cos(a)) for a in t], (0, -.35, .06)], .022, "brassy", 8)
            k.lathe([(.05, 0), (.05, .012), (.024, .03)], "brassy", (0, 0, -.42), 12)
    portholes(f)


def halves(a, b):
    """A line cut where the blue half ends and the red one begins."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    if a[0] * b[0] < -1e-6:
        m = a + (b - a) * (a[0] / (a[0] - b[0]))
        return [(a, m), (m, b)]
    return [(a, b)]


def lane(k, a, b, wide=.30):
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    up = np.array([0, .006, 0])
    w = np.array([0, 0, wide / 2])
    L, m = np.linalg.norm(b - a), metres("pooltile")
    k.face([a + w + up, b + w + up, b - w + up, a - w + up], "pooltile:marine", uv=np.array([(0, 0), (L / m, 0), (L / m, -wide / m), (0, -wide / m)]), normal=np.cross(w, b - a))


def portholes(f):
    k = f.maker("portholes")
    for s in f.layout.solids:
        if s.get("part") != "porthole":
            continue
        (w, h, d), (x, y, z) = s["size"], s["at"]
        r = min(w, h) / 2
        for face, yaw in ((1, 0), (-1, 180)):
            with k.placed((x, y + h / 2, z + face * d / 2), yaw):
                corners_filled(k, w, h, r * .90)
                k.lathe([(r * 1.10, 0), (r * 1.10, .02), (r * 1.02, .045), (r * .92, .045), (r * .86, .02), (r * .86, -.05)], "brassy", (0, 0, 0), 32, rot_x(90))
                for i in range(10):
                    a = TAU * (i + .5) / 10
                    k.lathe([(.022, .03), (.022, .052), (.012, .062), (0, .062)], "brassy", (math.cos(a) * r * .99, math.sin(a) * r * .99, .0), 6, rot_x(90))
        with k.placed((x, y + h / 2, z)):
            k.lathe([(r * .87, -d / 2 - .001), (r * .87, d / 2 + .001)][::-1], "brassy", (0, 0, 0), 32, rot_x(90))
            for t in (1, -1):
                k.face([(math.cos(a) * r * .87, math.sin(a) * r * .87, t * .012) for a in np.linspace(0, TAU, 25)[:-1]], "clear", normal=(0, 0, t))


def corners_filled(k, w, h, r):
    """A plate with a round hole over a hole with corners."""
    a = np.linspace(0, TAU, 33)
    ring = np.stack([np.cos(a) * r, np.sin(a) * r, 0 * a + .012], 1)
    reach = 1 / np.maximum(np.abs(np.cos(a)) / (w / 2 + .10), np.abs(np.sin(a)) / (h / 2 + .10))
    out = np.stack([np.cos(a) * reach, np.sin(a) * reach, 0 * a + .012], 1)
    g = np.stack([ring, out])
    k.grid(g, "brassy", g[..., :2] / metres("inox"), flip=True)
    for i in range(4):
        with k.placed(turn=rot_z(90 * i)):
            u, v = (w, h) if i % 2 == 0 else (h, w)
            k.block((u + .20, .03, .02), (0, v / 2 + .10, .004), "brassy", .006, skip="-z", grain="x")


def slide(f):
    """The red slide: a polished trough with rounded sides on white iron legs, and water that runs down it."""
    s = next(s for s in f.solids if s.get("part") == "ramp" and s["look"].startswith("enamel"))
    k = f.maker("slide")
    turn = turned(s)
    w, h, d = s["size"]
    with k.placed(s["at"], turn=turn):
        flat = np.linspace(-1, 1, 9)
        P_ = np.stack([np.stack([flat * w / 2 * .93, h + .004 + .10 * np.abs(flat) ** 6, np.full(9, z)], 1) for z in np.linspace(-d / 2, d / 2, 9)])
        uv = np.stack([P_[..., 0], P_[..., 2]], -1) / metres("enamel")
        k.grid(P_, "enamel:red", uv, flip=True)
        k.block((w - .04, h, d), (0, h / 2 - .01, 0), "enamel:cream", .02, skip="+y", grain="z")
        for z in np.arange(-d / 2 + .5, d / 2 - .3, 1.15):                 # Flanges where the lengths of the slide are bolted together.
            for x in (-1, 1):
                k.block((.05, h + .10, .10), (x * (w / 2 + .012), h / 2 + .03, z), "enamel:iron", .008, grain="y")
                for y in (.25, .75):
                    k.lathe([(.018, 0), (.012, .010), (0, .012)], "brassy", (x * (w / 2 + .037), h * y, z), 8, rot_z(-90 * x))
        for x in (-1, 1):
            k.block((.05, .22, d), (x * (w / 2 - .01), h + .05, 0), "enamel:red", .018, grain="z")
            k.tube([(x * (w / 2 - .01), h + .16, z) for z in np.linspace(-d / 2, d / 2, 5)], .030, "brassy", 8, caps=True)
    foot, top = np.array([6.2, -1.1, 1.0]), np.array([12.0, UP, 1.0])
    for u in (.45, .62, .80):
        p = foot + (top - foot) * u
        for z in (-.55, .55):
            if p[1] - .35 > .1:
                k.lathe([(.09, 0), (.09, .03), (.045, .07), (.040, p[1] - .30), (.07, p[1] - .24)], "enamel:cream", (p[0], 0, p[2] + z), 10)


# ---------------------------------------------------------------- iron and light


def ceilings(f):
    """Iron beams with rivets under every ceiling, painted cream."""
    for r, y, way, every, holes in ((BLUE_SHOWERS, CEIL, "z", 2.0, ()), (BLUE_CLUB, CEIL, "z", 2.1, (CLUB_UP,)), (BOATS, CEIL, "z", 2.2, ()), (RED_SHOWERS, CEIL, "z", 2.0, ()), (TICKETS, CEIL, "z", 2.1, (RED_UP,)),
                                    ((WARM_ROOM[0], N, WARM_ROOM[2], -9.8), CEIL, "x", 2.4, ()), ((PASSAGE[0], 14.1, PASSAGE[2], S), CEIL, "x", 2.4, ()), (BLUE_CLUB, TOP, "z", 2.1, ()), (TICKETS, TOP, "z", 2.1, ())):
        q = (W if r[0] <= W else r[0] + .3, N if r[1] <= N else r[1] + .3, E if r[2] >= E else r[2] - .3, S if r[3] >= S else r[3] - .3) if r[0] in (W, 12) else r
        f.beams(q, y, "x" if way == "z" else "z", every, (.06, .15), "beam", holes)
        f.beams(q, y - .15, "x" if way == "z" else "z", every, (.14, .018), "beam", holes)
    f.beams(BOILERS, -SLAB, "x", 1.7, (.08, .18), "enamel:iron", (CLUB_DOWN,))
    f.beams(LAUNDRY, -SLAB, "x", 1.7, (.08, .18), "enamel:iron", (RED_DOWN,))


def opal(k, r=.12):
    k.lathe([(max(0, r * math.cos(math.radians(a))), r * math.sin(math.radians(a))) for a in np.linspace(-90, 62, 12)], "opal", sides=20)
    k.lathe([(r * .47, r * .86), (r * .56, r * .92), (r * .56, r * 1.1), (r * .3, r * 1.35), (.012, r * 1.5)], "brassy", sides=16)


def globe(k, reach=.34, drop=0):
    """An opal globe on a curled brass arm."""
    k.lathe([(.07, 0), (.07, .012), (.05, .03), (0, .032)], "brassy", (0, .10, 0), 16, rot_x(90))
    t = np.linspace(0, 1, 10)
    k.tube(np.stack([0 * t, .10 + .26 * np.sin(t * math.pi * .55), .03 + (reach - .03) * t], 1), .012, "brassy", 7)
    k.tube([(0, .10 + .26 * math.sin(math.pi * .55), reach), (0, .17, reach)], .012, "brassy", 7)
    with k.placed((0, 0, reach)):
        opal(k)


def hanging_globe(k, drop):
    k.lathe([(0, drop - .04), (.05, drop - .035), (.075, drop), (0, drop)], "brassy", sides=16)
    k.tube([(0, .17, 0), (0, drop - .02, 0)], .010, "brassy", 6)
    opal(k, .14)


def cage(k):
    k.lathe([(.10, -.02), (.10, .02), (.07, .04)], "brassy", (0, 0, 0), 16, rot_x(90))
    k.lathe([(max(0, .075 * math.cos(a)), .04 + .11 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 7)], "opal", (0, 0, 0), 16, rot_x(90))
    for a in range(4):
        t = np.linspace(0, math.pi, 9)
        with k.placed(turn=rot_z(45 * a)):
            k.tube(np.stack([np.cos(t) * .09, 0 * t, .03 + .14 * np.sin(t)], 1), .006, "brassy", 5)


def bulkhead(k, reach=.34, drop=0):
    """A ship's lamp behind a brass cage."""
    k.block((.22, .22, max(.02, reach - .15)), (0, 0, max(.02, reach - .15) / 2), "enamel:iron", .02, skip="-z")
    with k.placed((0, 0, max(.03, reach - .13))):
        cage(k)


def bulkhead_above(k, drop):
    k.tube([(0, .12, 0), (0, drop, 0)], .014, "enamel:iron", 6)
    k.lathe([(0, .06), (.12, .07), (.10, .12), (.03, .15), (0, .15)], "enamel:iron", sides=16)
    with k.placed((0, .07, 0), turn=rot_x(90)):
        cage(k)


def iron_roof(f):
    """Nine arches of riveted iron from wall to wall. In summer the glass is taken out, so only the ribs are left."""
    k = f.maker("arches")
    half, foot, rise = 17.25, UP + 1.2, 7.4
    R = (half ** 2 + rise ** 2) / (2 * rise)
    cy = foot + rise - R
    a0 = math.asin(half / R)
    t = np.linspace(-a0, a0, 41)
    line = lambda r, x: np.stack([np.full_like(t, x), cy + r * np.cos(t), r * np.sin(t)], 1)
    for x in np.linspace(-22.25, 22.25, 10):
        for r, w, d in ((R, .12, .05), (R - .55, .10, .045)):
            p = line(r, x)
            p[:, 1] = np.maximum(p[:, 1], foot)
            for a, b in zip(p[:-1], p[1:]):
                if max(a[1], b[1]) > foot + .01:
                    k.beam(a, b, w, d, "enamel:sage", .003, up=(1, 0, 0) if False else (0, 1, .01), skip="-z+z")
        o, i = line(R, x), line(R - .55, x)
        for j in range(1, 40):                                          # What ties the two together.
            if i[j][1] > foot:
                k.tube([i[j], o[j + (1 if j % 2 else -1)]], .016, "enamel:sage", 4)
    for j in range(2, 40, 4):                                           # Long bars from arch to arch.
        p = line(R, 0)[j]
        k.beam((-22.25, p[1] + .05, p[2]), (22.25, p[1] + .05, p[2]), .05, .07, "enamel:sage", .003)
    for x in (-13.6, 13.6):                                             # Wires with little flags, from one club to the other.
        pass
    k = f.maker("flags")
    for a, b, sag, n in (((-12.2, 6.2, -5.6), (12.2, 5.0, -9.0), 1.0, 40), ((-12.2, 6.2, 5.0), (12.2, 6.2, 5.0), 1.0, 40), ((-11.6, 5.2, 10.9), (12.2, 6.2, 8.6), .9, 38)):
        club_flags(k, a, b, sag, n)


def club_flags(k, a, b, sag, n):
    """Small flags on a line, blue ones at the blue end and red ones at the red."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    t = np.linspace(0, 1, 2 * n + 1)
    p = a + (b - a) * t[:, None] - np.outer(sag * 4 * t * (1 - t), (0, 1, 0))
    k.tube(p, .008, "linen", 5)
    for i in range(n):
        c, d = p[2 * i + 1], p[2 * i + 2] - p[2 * i]
        d /= np.linalg.norm(d)
        out = np.cross(d, (0, 1, 0))
        q = np.array([c - d * .15, c + d * .15, c - (0, .36, 0) + out * k.r.uniform(-.10, .10)])
        for s in (1, -1):
            k.face((q if s > 0 else q[::-1]) - out * .002 * s, ("weave:navy", "weave:cream")[i % 2] if c[0] < 0 else ("weave:oxblood", "weave:cream")[i % 2], slack=(0, 0, .12))


# ---------------------------------------------------------------- furniture that fills its solid


def furniture(f):
    done = 0
    for s in f.solids:
        make = MAKERS.get(s.get("part"))
        if not make:
            continue
        done += 1
        w, h, d = s["size"]
        yaw = FACE[s["face"]] if "face" in s else 0 if w >= d else 90
        a, b = (w, d) if yaw in (0, 180) else (d, w)
        k = f.maker(f"{s['part']}{done}")
        with k.placed(s["at"], yaw):
            make(k, a, h, b, s)


def club(s):
    return "blue" if s["at"][0] < 0 else "red"


def colours(s):
    return ("enamel:navy", "enamel:cream") if club(s) == "blue" else ("enamel:oxblood", "enamel:cream")


def bench(k, w, h, d, s):
    """Slats on cast iron ends, closed below by boards."""
    dark, _ = colours(s)
    n = max(3, round(d / .13))
    for i in range(n):
        k.block((w, .04, d / n - .012), (0, h - .02, -d / 2 + d / n * (i + .5)), "oakwood", .010, grain="x")
    k.block((w - .10, h - .05, d - .10), (0, (h - .05) / 2, 0), dark, .012, skip="-y+y", grain="x")
    for x in np.linspace(-w / 2 + .05, w / 2 - .05, max(2, round(w / 1.3) + 1)):
        k.block((.07, h - .04, d - .02), (x, (h - .04) / 2, 0), "enamel:iron", .014, skip="-y", grain="y")
    for z in (-1, 1):
        k.block((w - .14, .05, .02), (0, h * .5, z * (d / 2 - .045)), "brassy", .006, grain="x")


def basins(k, w, h, d, s):
    """A row of white basins with brass taps, and mirrors on the wall behind them."""
    n = max(2, round(w / .75))
    k.block((w, .10, d), (0, h - .05, 0), "enamel", .022, grain="x")
    k.block((w - .06, h - .10, d - .12), (0, (h - .10) / 2, -.05), "glaze:cream", .010, skip="-y+y", grain="x")
    k.block((w - .06, .10, d - .11), (0, .05, -.05), "glaze:ink", .010, skip="-y", grain="x")
    for i in range(n):
        x = -w / 2 + w / n * (i + .5)
        k.lathe([(.20, .004), (.21, .012), (.19, .014), (.17, .004), (.10, -.03), (0, -.035)][::-1], "enamel", (x, h, .06), 24)
        for q in (-.07, .07):
            k.lathe([(.022, 0), (.018, .05), (.028, .06), (.028, .075), (0, .08)], "brassy", (x + q, h, -.20), 10)
            k.tube([(x + q, h + .06, -.20), (x + q, h + .13, -.17), (x + q, h + .12, -.08), (x + q, h + .08, -.07)], .011, "brassy", 7)
        with k.placed((x, h + .66, -d / 2 + .02)):
            k.lathe([(.25, 0), (0, 0)], "mirror", (0, 0, .012), 28, rot_x(90))
            k.tube(P.arc(0, 0, .26, 0, 360, 28) @ FLAT + (0, 0, .014), .018, "brassy", 7)
    k.block((w, .02, .10), (0, h + .30, -d / 2 + .05), "enamel", .006, grain="x")


def stall(k, w, h, d, s):
    pass


def boiler(k, w, h, d, s):
    """A great riveted boiler lying in brickwork, with fire doors, a gauge and a wheel. Its front is at +Z."""
    c = h * .56
    r = min(w, h * .86) / 2
    hb, size = h * .42, P.metres("brick")
    for yaw, wide, out in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):  # Courses that lie level on all four sides.
        with k.placed((0, 0, 0), yaw):
            k.face([(-wide / 2, 0, out / 2), (wide / 2, 0, out / 2), (wide / 2, hb, out / 2), (-wide / 2, hb, out / 2)], "brick", uv=np.array([(-wide / 2 / size, 1), (wide / 2 / size, 1), (wide / 2 / size, 1 - hb / size), (-wide / 2 / size, 1 - hb / size)]))
    k.block((w + .06, .07, d + .06), (0, hb - .03, 0), "stone", .015)
    with k.placed((0, c, 0), turn=rot_x(90)):
        k.lathe([(0, -d / 2 + .06), (r * .7, -d / 2 + .06), (r, -d / 2 + .16), (r, d / 2 - .16), (r * .96, d / 2 - .10), (r * .7, d / 2 - .02), (0, d / 2)], "coppery", sides=32)
        for y in (-d / 2 + .22, 0, d / 2 - .22):
            k.lathe([(r, y - .05), (r + .018, y - .05), (r + .018, y + .05), (r, y + .05)], "brassy", sides=32)
            for i in range(18):
                a = TAU * i / 18
                k.lathe([(.016, 0), (.012, .012), (0, .016)], "brassy", (math.cos(a) * (r + .016), y, math.sin(a) * (r + .016)), 6, rot_y(-math.degrees(a)) @ rot_z(-90))
    for x in (-r * .42, r * .42):                                       # The fires.
        with k.placed((x, h * .22, d / 2)):
            k.block((.44, .40, .05), (0, 0, .01), "enamel:iron", .02, skip="-z")
            k.quad((-.12, -.10, .037), (.12, -.10, .037), (.12, .02, .037), (-.12, .02, .037), "ember")
            for y in (-.07, -.03, .01):
                k.block((.26, .014, .02), (0, y, .040), "enamel:iron", .003)
            k.tube([(-.05, .12, .04), (0, .12, .08), (.05, .12, .04)], .010, "brassy", 6)
    with k.placed((0, c + r * .35, d / 2 - .02)):
        k.lathe([(.12, 0), (.12, .05), (.10, .06), (.10, .045), (0, .045)], "brassy", (0, 0, 0), 20, rot_x(90))
        k.lathe([(0, .047), (.10, .047)], "dial", (0, 0, 0), 20, rot_x(90))
        k.beam((0, 0, .052), (.05, .05, .052), .012, .006, "enamel:red", .002)
    k.lathe([(r * .30, h - .22), (r * .30, h - .06), (r * .22, h), (0, h)], "coppery", (0, 0, -d * .15), 18)


def pump(k, w, h, d, s):
    """The pump that never stops: a flywheel, a cylinder and pipes on an iron bed."""
    k.block((w, .22, d), (0, .11, 0), "glaze:ink", .02, skip="-y", grain="x")
    k.block((w - .2, .30, d * .62), (0, .36, 0), "enamel:leaf", .03, grain="x")
    with k.placed((w * .30, h * .52, 0), turn=rot_z(90)):
        k.lathe([(0, -.32), (.24, -.32), (.27, -.27), (.24, -.24), (.24, .24), (.27, .27), (.24, .32), (0, .32)], "enamel:leaf", sides=24)
    k.tube([(w * .30 - .3, h * .52, 0), (-w * .22, h * .52, 0)], .03, "inox", 8)
    for z in (-.18, .18):
        k.block((.10, h * .5, .06), (-w * .24, h * .46, z), "enamel:leaf", .014)
    k.block((w * .30, h * .30, d * .8), (-w * .10, h * .30, 0), "enamel:leaf", .03)
    with k.turning(3.2, (0, 0, 0)) if False else k.placed((-w * .24, h * .56, d * .30)):
        r = h * .42
        k.tube(P.arc(0, 0, r, 0, 360, 30) @ FLAT, .035, "enamel:red", 8)
        for i in range(6):
            a = TAU * i / 6
            k.beam((0, 0, 0), (math.cos(a) * r, math.sin(a) * r, 0), .03, .05, "enamel:red", .006)
        k.lathe([(0, -.05), (.07, -.05), (.07, .05), (0, .05)], "brassy", (0, 0, 0), 12, rot_x(90))
    for x, y in ((w * .42, h), (w * .08, h)):
        k.tube([(x, .3, -d * .30), (x, y - .06, -d * .30)], .05, "coppery", 10, caps=True)


def panel(k, w, h, d, s):
    """A low wall of panels with a rail on top, beside a hole in the floor."""
    n = max(1, round(w / .7))
    k.block((w, h - .06, d * .55), (0, (h - .06) / 2, 0), "oakwood", .008, skip="-y", grain="y")
    for z in (-1, 1):
        for i in range(n):
            x = -w / 2 + w / n * (i + .5)
            k.block((w / n - .16, h - .34, .02), (x, h * .48, z * (d * .275 + .006)), "cherrywood", .008, grain="y")
        for y in (.06, h - .12):
            k.block((w, .12, .03), (0, y, z * (d * .275 + .010)), "oakwood", .008, grain="x")
    k.block((w + .02, .06, d + .03), (0, h - .03, 0), "cherrywood", .020, grain="x")


def pillar(k, w, h, d, s):
    """A round pillar of turned iron, on a foot of dark tile."""
    c = colours(s)[0]
    k.block((w, .28, d), (0, .14, 0), "glaze:ink", .02, skip="-y", grain="x")
    r = w / 2
    k.lathe([(r * .92, .28), (r * .92, .34), (r * .72, .42), (r * .66, .52), (r * .60, 1.1), (r * .66, 1.14), (r * .66, 1.20), (r * .58, 1.24), (r * .52, h - .55), (r * .62, h - .50), (r * .62, h - .45), (r * .56, h - .40), (r * .70, h - .22), (r * .98, h - .12)], "enamel:cream", sides=24)
    k.lathe([(r * .665, 1.14), (r * .69, 1.17), (r * .665, 1.20)], "brassy", sides=24)
    k.block((w, .12, d), (0, h - .06, 0), c, .014, grain="x")
    for i in range(12):                                                 # Ribs.
        a = TAU * i / 12
        k.beam((math.cos(a) * r * .60, 1.28, math.sin(a) * r * .60), (math.cos(a) * r * .545, h - .58, math.sin(a) * r * .545), .03, .03, "enamel:cream", .008, up=(math.cos(a), 0, math.sin(a)))


def planter(k, w, h, d, s):
    """A glazed trough of red and pink geraniums."""
    c = "glaze:" + club(s)
    k.block((w, h - .10, d), (0, (h - .10) / 2, 0), "glaze:cream", .012, skip="-y+y", grain="x")
    k.block((w + .02, .16, d + .02), (0, .08, 0), "glaze:ink", .012, skip="-y+y", grain="x")
    k.block((w + .02, .10, d + .02), (0, h * .62, 0), c, .012, skip="-y+y", grain="x")
    for a, b, x, z in ((w, .10, 0, -d / 2 + .05), (w, .10, 0, d / 2 - .05), (.10, d - .2, -w / 2 + .05, 0), (.10, d - .2, w / 2 - .05, 0)):
        k.block((a, .11, b), (x, h - .055, z), "stonework", .018, grain="x" if a > b else "z")
    k.quad((-w / 2 + .09, h - .05, d / 2 - .09), (w / 2 - .09, h - .05, d / 2 - .09), (w / 2 - .09, h - .05, -d / 2 + .09), (-w / 2 + .09, h - .05, -d / 2 + .09), "soil")
    n = round(w * 1.5)
    if s["at"][1] < 1 and "Pool" in s["area"]:                          # Small things may stand on its ends, so the flowers keep to the middle.
        for i in range(2):
            P.bush(k, ((i - .5) * .36, h + .12, 0), .20, .20, ("geranium-red", "geranium-pink"), 20, .20)
        return
    for i in range(n):
        x = -w / 2 + .2 + (w - .4) * i / max(1, n - 1)
        if abs(x) > .22:
            P.bush(k, (x, h + .12, 0), .24, .22, ("geranium-red", "geranium-pink"), 22, .22)


def post(k, w, h, d, s):
    k.lathe([(.15, 0), (.15, .08), (.10, .14), (.085, .5), (.10, .54), (.085, .58), (.075, h - .4), (.10, h - .35), (.085, h - .3), (.15, h)], "enamel:cream", sides=16)
    k.lathe([(.101, .52), (.106, .54), (.101, .56)], "brassy", sides=16)


def lockers(k, w, h, d, s):
    """Tall doors in the club's colours, all of them shut, on both sides."""
    dark, pale = colours(s)
    k.block((w, h - .06, d - .05), (0, (h - .06) / 2 + .03, 0), "enamel:oven", .010, skip="-y", grain="x")
    k.block((w, .10, d - .10), (0, .05, 0), "glaze:ink", .006, skip="-y", grain="x")
    k.block((w + .02, .05, d + .01), (0, h - .025, 0), "enamel:oven", .010, grain="x")
    n = round(w / .44)
    for yaw in (0, 180):
        with k.placed(yaw=yaw):
            for i in range(n):
                x = -w / 2 + w / n * (i + .5)
                k.block((w / n - .02, h - .20, .025), (x, h / 2 + .02, d / 2 - .02), dark if i % 2 else pale, .008, skip="-z", grain="y")
                for j in range(4):
                    k.block((w / n * .5, .012, .010), (x, h - .28 - j * .035, d / 2 - .006), "enamel:iron", .002, skip="-z")
                k.block((.05, .13, .012), (x + w / n * .32, h * .52, d / 2 - .004), "brassy", .004, skip="-z")


def filing(k, w, h, d, s):
    k.block((w, h - .01, d - .03), (0, h / 2 - .005, -.01), "oakwood", .012, skip="-y", grain="y")
    n, m = round(w / .5), 4
    for yaw in (0, 180):
        with k.placed(yaw=yaw):
            for i in range(n):
                for j in range(m):
                    x, y = -w / 2 + w / n * (i + .5), .06 + (h - .10) / m * (j + .5)
                    k.block((w / n - .025, (h - .10) / m - .025, .022), (x, y, d / 2 - .014), "cherrywood", .006, skip="-z", grain="x")
                    k.block((.14, .05, .006), (x, y + .05, d / 2 - .001), "paper", .001, skip="-z")
                    k.tube([(x - .05, y - .04, d / 2 - .002), (x - .04, y - .06, d / 2 + .02), (x + .04, y - .06, d / 2 + .02), (x + .05, y - .04, d / 2 - .002)], .006, "brassy", 5)
    k.block((w + .02, .04, d + .01), (0, h - .02, 0), "cherrywood", .012, grain="x")


def counter(k, w, h, d, s):
    """A bar of dark wood with a brass foot rail and a zinc top."""
    dark, _ = colours(s)
    k.block((w - .04, h - .06, d - .06), (0, (h - .06) / 2, 0), "cherrywood", .010, skip="-y", grain="y")
    n = max(2, round(w / .6))
    for yaw in (0, 180):
        with k.placed(yaw=yaw):
            for i in range(n):
                x = -w / 2 + w / n * (i + .5)
                k.block((w / n - .12, h - .36, .025), (x, h * .48, d / 2 - .03), dark, .010, skip="-z", grain="y")
            for y in (.07, h - .13):
                k.block((w, .12, .035), (0, y, d / 2 - .025), "oakwood", .010, skip="-z", grain="x")
    k.block((w + .04, .06, d + .04), (0, h - .03, 0), "inox", .020, grain="x")
    k.tube([(-w / 2 + .1, .20, d / 2 + .06), (w / 2 - .1, .20, d / 2 + .06)], .020, "brassy", 8, caps=True)
    for x in (-w / 2 + .2, w / 2 - .2):
        k.tube([(x, .20, d / 2 - .02), (x, .20, d / 2 + .06)], .012, "brassy", 6)


def desk(k, w, h, d, s):
    """A clerk's desk with drawers on both sides."""
    counter_top(k, w, h, d, "weave:moss")
    for x in (-1, 1):
        k.block((w * .30, h - .06, d - .08), (x * w * .33, (h - .06) / 2, 0), "cherrywood", .010, skip="-y", grain="y")
        for z in (-1, 1):
            for j in range(3):
                k.block((w * .26, (h - .16) / 3 - .02, .02), (x * w * .33, .07 + (h - .16) / 3 * (j + .5), z * (d / 2 - .035)), "oakwood", .006, grain="x")
                k.lathe([(.010, 0), (.018, .012), (0, .022)], "brassy", (x * w * .33, .07 + (h - .16) / 3 * (j + .5), z * (d / 2 - .025)), 8, rot_x(90 * z))
    k.block((w * .40, h - .10, .03), (0, (h - .10) / 2, 0), "cherrywood", .006, skip="-y", grain="y")
    for z in (-1, 1):                                                   # Closed, so that nobody has to look under it.
        k.block((w * .40, h - .10, .03), (0, (h - .10) / 2, z * (d / 2 - .06)), "cherrywood", .006, skip="-y", grain="y")


def counter_top(k, w, h, d, cloth):
    k.block((w, .06, d), (0, h - .03, 0), "cherrywood", .016, grain="x")
    k.quad((-w / 2 + .10, h + .002, d / 2 - .08), (w / 2 - .10, h + .002, d / 2 - .08), (w / 2 - .10, h + .002, -d / 2 + .08), (-w / 2 + .10, h + .002, -d / 2 + .08), cloth)


def table(k, w, h, d, s):
    if s["area"] == "Laundry":                                          # For folding: thick boards on a closed chest.
        P.slab_top(k, w, d, h, thick=.07, over=.0, mat="honey")
        k.block((w - .10, h - .07, d - .10), (0, (h - .07) / 2, 0), "enamel:cream", .012, skip="-y+y", grain="x")
        for z in (-1, 1):
            for x in np.linspace(-w / 2 + .35, w / 2 - .35, 3):
                k.block((w / 3 - .10, h * .62, .02), (x, h * .46, z * (d / 2 - .045)), "enamel:sky", .008, grain="y")
        return
    counter_top(k, w, h, d, "weave:navy")
    for x in (-1, 1):
        for z in (-1, 1):
            k.lathe([(.05, 0), (.03, .05), (.05, .16), (.035, .24), (.055, h * .62), (.035, h * .72), (.05, h - .06)], "cherrywood", (x * (w / 2 - .10), 0, z * (d / 2 - .10)), 12)
    k.block((w - .16, .14, d - .16), (0, h - .13, 0), "cherrywood", .008, grain="x")
    k.block((w - .20, .03, d - .20), (0, .20, 0), "oakwood", .008, grain="x")


def rowing_boat(k, w, h, d, s):
    """A long, light boat on two trestles, with a seat that slides."""
    a, b = ("weave:navy", "shake")
    hull = ("cobalt", "cobalt", "white", "honey") if "blue" in s["look"] else ("honey", "honey", "white", "cherry")
    for x in (-w * .28, w * .28):
        k.block((.12, .07, d - .10), (x, h * .34, 0), "hewn", .012, grain="z")
        for z in (-1, 1):
            k.beam((x - .14, 0, z * d * .34), (x, h * .34, z * d * .28), .06, .06, "hewn", .010)
            k.beam((x + .14, 0, z * d * .34), (x, h * .34, z * d * .28), .06, .06, "hewn", .010)
    for i, (mat, a_, b_) in enumerate((("weave:navy", 1, 1), ("weave:cream", .94, .9), ("weave:oxblood", .97, .95))):   # Folded sails below, where a Prop could not see out.
        k.block((w * .55 * a_, h * .105, d * .55 * b_), (0, h * (.055 + .107 * i), 0), mat, .04, skip="-y" if i == 0 else "", grain="x")
    with k.placed((0, h * .36, 0)):
        clinker(k, w, d * .98, h * .58, hull, .06)
        for x in (-w * .18, w * .02, w * .22):
            k.block((.22, .035, d * .84), (x, h * .50, 0), "honey", .010, grain="z")
        for z in (-1, 1):
            k.tube([(-w * .30, h * .60, z * d * .20), (w * .34, h * .60, z * d * .28)], .020, "honey", 7, caps=True)
            k.block((.42, .015, .15), (w * .38, h * .60, z * d * .285), "cherry" if "cream" in s["look"] else "cobalt", .005)


def sauna_bench(k, w, h, d, s):
    n = round(d / .11)
    for i in range(n):
        k.block((w, .035, d / n - .02), (0, h - .018, -d / 2 + d / n * (i + .5)), "oakwood:raw", .008, grain="x")
    k.block((w, h - .04, .03), (0, (h - .04) / 2, d / 2 - .03), "oakwood:raw", .006, skip="-y", grain="x")
    m = round((h - .04) / .13)
    for j in range(m):
        k.block((w, .10, .02), (0, (h - .04) / m * (j + .5), d / 2 - .012), "oakwood:pink", .006, skip="-z", grain="x")
    k.block((w - .02, h - .05, d - .06), (0, (h - .05) / 2, -.02), "oakwood:inside", .004, skip="-y", grain="x")


def score_board(k, w, h, d, s):
    """A closed cupboard with a slate on both sides, where the season is kept in chalk."""
    k.block((w, h - .02, d - .10), (0, h / 2 - .01, 0), "enamel:navy", .020, skip="-y", grain="y")
    for yaw in (0, 180):
        with k.placed((0, 0, 0), yaw):
            with k.placed((0, h * .54, d / 2 - .045)):
                flat_picture(k, "scores", min(w - .3, 1.10), 1.10)
                for x in (-1, 1):
                    k.block((.05, 1.20, .04), (x * .57, 0, .005), "brassy", .010, skip="-z", grain="y")
                for y in (-1, 1):
                    k.block((1.20, .05, .04), (0, y * .57, .005), "brassy", .010, skip="-z", grain="x")
    k.block((w + .04, .07, d + .02), (0, h - .035, 0), "oakwood", .020, grain="x")
    k.block((w + .02, .12, d), (0, .06, 0), "glaze:ink", .010, skip="-y", grain="x")


def rope_shelves(k, w, h, d, s):
    """Lane ropes on hooks, folded nets and tins of polish."""
    def ropes(k, w, h, d):
        n = max(1, round(w / .5))
        for i in range(n):
            x = -w / 2 + w / n * (i + .5)
            for j in range(3):
                r = min(.17, h * .42) - j * .02
                k.tube(P.arc(0, 0, r, 0, 360, 18) @ FLAT + (x, r + .02, .02 - j * .06), .024, ("weave:cream", "enamel:red", "enamel:blue")[(i + j) % 3], 7)
    P.shelves(k, w, h, d, ropes, "honey")


def skylight(k, w, h, d, s):
    """A low glass house over the showers, lit from below."""
    k.block((w, .22, d), (0, .11, 0), "glaze:cream", .012, skip="-y", grain="x")
    top, foot = h, .22
    half = d / 2 - .03
    for z in (-1, 1):
        c = [(-w / 2 + .03, foot, z * half), (w / 2 - .03, foot, z * half), (w / 2 - .03, top - .03, 0), (-w / 2 + .03, top - .03, 0)]
        k.face(c if z > 0 else c[::-1], "skyglass", normal=(0, half, z * (top - foot)))
        for x in np.linspace(-w / 2 + .03, w / 2 - .03, max(3, round(w / .4) + 1)):
            k.beam((x, foot, z * half), (x, top - .03, 0), .035, .035, "enamel:sage", .006)
        k.beam((-w / 2, foot + .01, z * (d / 2 - .02)), (w / 2, foot + .01, z * (d / 2 - .02)), .05, .05, "enamel:sage", .008)
    for x in (-1, 1):
        k.face([(x * (w / 2 - .02), foot, -half), (x * (w / 2 - .02), foot, half), (x * (w / 2 - .02), top - .03, 0)], "skyglass", normal=(x, 0, 0))
    k.beam((-w / 2, top - .02, 0), (w / 2, top - .02, 0), .06, .05, "enamel:sage", .010)


def stand(k, w, h, d, s):
    """Long benches for the crowd, in the club's own colour."""
    dark, pale = colours(s)
    k.block((w, h - .05, d - .04), (0, (h - .05) / 2, -.02), dark, .010, skip="-y+y", grain="x")
    n = max(4, round(d / .14))
    for i in range(n):
        k.block((w, .045, d / n - .014), (0, h - .022, -d / 2 + d / n * (i + .5)), "oakwood" if i % 3 else pale, .008, grain="x")
    for x in np.linspace(-w / 2 + .4, w / 2 - .4, round(w / 1.4)):
        k.block((.06, h - .05, .02), (x, (h - .05) / 2, d / 2 - .032), pale, .005, skip="-y-z", grain="y")


def stove(k, w, h, d, s):
    """A stove of black iron under a heap of hot stones, inside a wooden guard."""
    k.block((w - .16, h - .22, d - .16), (0, (h - .22) / 2, 0), "enamel:iron", .03, skip="-y")
    for z in (-1, 1):
        k.quad(*[(x * z, y, z * (d / 2 - .078)) for x, y in ((-.18, .20), (.18, .20), (.18, .42), (-.18, .42))], "ember", normal=(0, 0, z))
    for i in range(26):
        a, r = k.r.uniform(0, TAU), math.sqrt(k.r.random()) * (w / 2 - .20)
        e = k.r.uniform(.08, .13)
        k.lathe([(0, 0), (e * .8, e * .15), (e, e * .5), (e * .7, e * .95), (0, e * 1.1)], "stonework", (math.cos(a) * r, h - .24, math.sin(a) * r), 8, wobble=.12)
    for x in (-1, 1):
        for z in (-1, 1):
            k.block((.06, h - .08, .06), (x * (w / 2 - .03), (h - .08) / 2, z * (d / 2 - .03)), "oakwood:raw", .010, skip="-y", grain="y")
    for yaw in (0, 90, 180, 270):
        with k.placed(yaw=yaw):
            for y in (h * .30, h * .56, h - .12):
                k.block((w, .05, .025), (0, y, d / 2 - .015), "oakwood:raw", .008, grain="x")


def sun_bed(k, w, h, d, s):
    """Cane on a closed frame, with a striped mattress."""
    dark = "weave:navy" if s["at"][0] < 0 else "weave:oxblood"
    k.block((w, h - .16, d), (0, (h - .16) / 2, 0), "enamel:cream", .020, skip="-y", grain="x")
    for i in range(round(w / .15)):
        x = -w / 2 + .075 + i * .15
        for z in (-1, 1):
            k.block((.05, h - .26, .012), (x, (h - .16) / 2, z * (d / 2 + .003)), "enamel:sage", .003, grain="y")
    n = 9
    for i in range(n):
        k.block((w * .74 / n, .13, d - .04), (-w * .11 + w * .74 / n * (i - (n - 1) / 2), h - .10, 0), dark if i % 2 else "weave:cream", .03, grain="z")
    k.block((w * .25, .12, d - .06), (w * .37, h - .06, 0), dark, .05, rot_z(14), grain="z")


def tank(k, w, h, d, s):
    r = w / 2
    k.lathe([(r * .96, 0), (r * .96, .10), (r, .12), (r, h - .20), (r * 1.0, h - .16), (r * .80, h - .06), (r * .2, h), (0, h)], "coppery", sides=36)
    for y in (.16, h * .5, h - .22):
        k.lathe([(r + .001, y - .04), (r + .014, y - .04), (r + .014, y + .04), (r + .001, y + .04)], "brassy", sides=36)
    k.tube([(r * .5, h - .10, r * .5), (r * .5, h + .22, r * .5), (r * 1.10, h + .22, r * .75), (r * 1.10, .02, r * .75)], .04, "coppery", 9)


def ticket_desk(k, w, h, d, s):
    """The desk in the hall: glazed front, marble top, a brass grille with a hole to talk through."""
    k.block((w - .04, h - .06, d - .06), (0, (h - .06) / 2, 0), "glaze:cream", .012, skip="-y+y", grain="x")
    k.block((w - .02, .14, d - .04), (0, .07, 0), "glaze:ink", .010, skip="-y+y", grain="x")
    for z in (-1, 1):
        k.block((w - .02, .15, .02), (0, h * .66, z * (d / 2 - .022)), "glaze:red", .006, grain="x")
    for x in (-1, 1):
        k.block((.02, .15, d - .04), (x * (w / 2 - .012), h * .66, 0), "glaze:red", .006, grain="z")
    k.block((w + .06, .06, d + .06), (0, h - .03, 0), "stonework", .020, grain="x")
    for x in np.linspace(-.55, .55, 12):
        k.tube([(x, h, 0), (x, h + .62, 0)], .009, "brassy", 5)
    for y in (h + .18 if False else h + .02, h + .62):
        k.tube([(-.58, y, 0), (.58, y, 0)], .014, "brassy", 6, caps=True)


def towel_stand(k, w, h, d, s):
    """A cupboard for towels, with some hung over its rails."""
    dark, pale = colours(s)
    k.block((w, h - .30, d - .04), (0, (h - .30) / 2, 0), dark, .015, skip="-y", grain="y")
    for z in (-1, 1):
        for x in (-1, 1):
            k.block((w * .44, h - .46, .02), (x * w * .24, (h - .30) / 2 + .02, z * (d / 2 - .015)), pale, .010, grain="y")
    k.block((w + .02, .05, d), (0, h - .28, 0), "oakwood", .012, grain="x")
    k.block((w - .02, .24, d - .08), (0, h - .15, 0), "weave:cream", .04, grain="x")
    for i, c in enumerate(("weave:oxblood", "weave:cream", "weave:navy")):
        k.block((w / 3 - .03, .30, d - .02), (-w / 3 + i * w / 3, h - .16, 0), c, .03, grain="z")


def towels(k, w, h, d, s):
    """Towels hung out on a line between two posts, down to the ground. The wind moves them."""
    y = s["at"][1]
    foot = -.30
    for x in (-1, 1):
        k.block((.07, h + .42, .07), (x * w / 2, (h + .42) / 2 + foot, 0), "enamel:cream", .012, skip="-y", grain="y")
        k.lathe([(.05, 0), (.06, .04), (.03, .09), (0, .10)], "brassy", (x * w / 2, h + .12, 0), 10)
    k.tube([(-w / 2, h + .02, 0), (w / 2, h + .02, 0)], .010, "linen", 5)
    c = club(s)
    n = round(w / .62)
    kinds = ("weave:navy", "weave:cream", "weave:sky" if False else "weave:blue") if c == "blue" else ("weave:oxblood", "weave:cream", "weave:red")
    for i in range(n):
        x0, x1 = -w / 2 + .06 + (w - .12) * i / n, -w / 2 + .06 + (w - .12) * (i + 1) / n
        u, v = np.meshgrid(np.linspace(0, 1, 9), np.linspace(1, 0, 9))
        P_ = np.stack([x0 + (x1 - x0) * (u * .985 + .0075), .03 + (h - .01) * v, .022 * np.sin(u * 9 + i) * (1 - v)], -1)
        uv = np.stack([u * .6, 1 - v * h], -1)
        P.two_sided(k, P_, kinds[i % 3], uv, slack=(1 - v) * h * .5 if y > 0 else None)


def medal(k, cloth, i):
    """A struck medal on its ribbon, with a star raised on it."""
    k.block((.052, .15, .006), (0, .085, .004), cloth, .001)
    k.block((.012, .15, .003), (0, .085, .008), "weave:cream", .001)
    k.block((.074, .016, .010), (0, .165, .006), "brassy", .003)
    m = ("brassy", "silvery", "coppery")[i % 3]
    k.lathe([(.066, 0), (.068, .008), (.064, .013), (.056, .009), (0, .009)], m, (0, -.06, 0), 28, rot_x(90))
    k.lathe([(0, .0), (.0, .0), (.034, .010), (0, .017)][2:], m, (0, -.06, 0), 5, rot_x(90))
    for a in np.linspace(0, TAU, 24, endpoint=False):
        k.lathe([(.0035, .009), (0, .013)], m, (math.cos(a) * .049, -.06 + math.sin(a) * .049, 0), 5, rot_x(90))


def rosette(k, cloth, i):
    """A winner's rosette: two pleated rings, a button and two tails."""
    for x, a in ((-.028, 10), (.028, -10)):
        with k.placed((x, -.10, .003), turn=rot_z(-a)):
            k.block((.042, .17, .004), (0, 0, 0), cloth, .001)
    for r, z, mat in ((.092, .006, cloth), (.062, .016, "weave:cream")):
        n = 26
        for j in range(n):
            t = [TAU * (j + e) / n for e in (0, .5, 1)]
            p = [(math.cos(u) * r, .03 + math.sin(u) * r, z + (.012 if e == 1 else 0)) for e, u in enumerate(t)]
            c = (0, .03, z + .006)
            k.quad(c, p[0], p[1], c, mat, normal=(0, 0, 1))
            k.quad(c, p[1], p[2], c, mat, normal=(0, 0, 1))
    k.lathe([(.034, .018), (.034, .026), (.028, .032), (0, .034)], "brassy", (0, .03, 0), 22, rot_x(90))


def salver(k, cloth, i):
    """An engraved silver salver with a beaded rim, and its brass label."""
    k.lathe([(.118, .012), (.126, .016), (.122, .021), (.108, .017), (.088, .008), (0, .008)], "silvery", (0, .03, 0), 40, rot_x(90))
    for r in (.052, .074):
        t = np.linspace(0, TAU, 37)
        k.tube(np.stack([np.cos(t) * r, .03 + np.sin(t) * r, np.full(37, .009)], 1), .0016, "brassy", 5)
    for a in np.linspace(0, TAU, 30, endpoint=False):
        k.lathe([(.007, .016), (.005, .022), (0, .024)], "silvery", (math.cos(a) * .121, .03 + math.sin(a) * .121, 0), 6, rot_x(90))
    k.block((.13, .032, .006), (0, -.145, .003), "brassy", .002)
    for y in (-.139, -.151):
        k.block((.09, .003, .002), (0, y, .007), "enamel:iron", .0005)


def photograph(k, cloth, i):
    """A small framed print of a great day at the baths."""
    k.block((.25, .33, .014), (0, 0, .006), "cherrywood", .004)
    k.quad((-.108, -.148, .0135), (.108, -.148, .0135), (.108, .148, .0135), (-.108, .148, .0135), "enamel:cream")
    flat_picture(k, ("race", "ball", "lessons")[i % 3], .18, .25, .0145)


def trophy_case(k, w, h, d, s):
    """Ribbons, medals and silver plates under glass. No cups: those walk about by themselves."""
    k.block((w, h * .50, d), (0, h * .25, 0), "cherrywood", .015, skip="-y", grain="x")
    for z in (-1, 1):
        for x in np.linspace(-w / 2 + .45, w / 2 - .45, 4):
            k.block((.72, h * .32, .02), (x, h * .26, z * (d / 2 + .002)), "oakwood", .010, grain="x")
    k.quad((-w / 2 + .04, h * .505, d / 2 - .04), (w / 2 - .04, h * .505, d / 2 - .04), (w / 2 - .04, h * .505, -d / 2 + .04), (-w / 2 + .04, h * .505, -d / 2 + .04), "velvet")
    for z in (0, 180):                                                  # Two slopes of velvet back to back, so there is something to see from both sides.
        with k.placed((0, h * .51, 0), turn=rot_y(z)), k.placed((0, .012, d / 2 - .06), turn=rot_x(-56)):
            k.block((w - .12, .46, .02), (0, .23, -.012), "weave:navy", .004)
            for i in range(9):
                with k.placed(((i - 4) * (w - .3) / 9, .235, 0), scale=1.25):
                    (medal, rosette, salver, photograph)[(i * 3 + z // 90) % 4](k, ("weave:red", "weave:blue")[(i // 2 + z // 180) % 2], i)
    for z in (-1, 1):                                                   # A glass top in a wooden rim, so that light falls in and the medals show from above.
        k.block((w, .05, .07), (0, h - .025, z * (d / 2 - .035)), "cherrywood", .010, grain="x")
        k.block((.07, .05, d - .14), (z * (w / 2 - .035), h - .025, 0), "cherrywood", .010, grain="z")
    k.quad((-w / 2 + .07, h - .004, d / 2 - .07), (w / 2 - .07, h - .004, d / 2 - .07), (w / 2 - .07, h - .004, -d / 2 + .07), (-w / 2 + .07, h - .004, -d / 2 + .07), "clear")
    for x in np.linspace(-w / 2 + .025, w / 2 - .025, 4):
        for z in (-1, 1):
            k.block((.04, h * .48, .04), (x, h * .73, z * (d / 2 - .02)), "brassy", .008, skip="-y+y", grain="y")
    for z in (-1, 1):
        k.quad(*[(x * z, y, z * (d / 2 - .02)) for x, y in ((-w / 2, h * .5), (w / 2, h * .5), (w / 2, h - .05), (-w / 2, h - .05))], "clear", normal=(0, 0, z))
    for x in (-1, 1):
        k.quad((x * (w / 2 - .02), h * .5, x * d / 2), (x * (w / 2 - .02), h * .5, -x * d / 2), (x * (w / 2 - .02), h - .05, -x * d / 2), (x * (w / 2 - .02), h - .05, x * d / 2), "clear", normal=(x, 0, 0))


def wash_tubs(k, w, h, d, s):
    """Three deep stoneware tubs with brass taps and a washboard."""
    n = 3
    k.block((w, h * .30, d - .10), (0, h * .15, 0), "glaze:ink", .010, skip="-y+y", grain="x")
    for i in range(n):
        x, a = -w / 2 + w / n * (i + .5), w / n - .03
        for sx, sz, u, v in ((0, 1, a, .07), (0, -1, a, .07), (1, 0, .07, d - .14), (-1, 0, .07, d - .14)):
            k.block((u, h * .70, v), (x + sx * (a / 2 - .035), h * .65, sz * (d / 2 - .035)), "enamel", .020, grain="x" if u > v else "z")
        k.quad((x - a / 2, h * .32, d / 2 - .06), (x + a / 2, h * .32, d / 2 - .06), (x + a / 2, h * .32, -d / 2 + .06), (x - a / 2, h * .32, -d / 2 + .06), "enamel")
        k.quad((x - a / 2 + .06, h - .12, d / 2 - .06), (x + a / 2 - .06, h - .12, d / 2 - .06), (x + a / 2 - .06, h - .12, -d / 2 + .06), (x - a / 2 + .06, h - .12, -d / 2 + .06), "foam")
        k.tube([(x, h - .1, -d / 2 + .02), (x, h + .24, -d / 2 + .02), (x, h + .26, -d / 2 + .14), (x, h + .16, -d / 2 + .20)], .018, "brassy", 8)
        k.lathe([(.03, -.01), (.03, .01), (0, .02)], "brassy", (x, h + .29, -d / 2 + .04), 8)
    # Two of its rims carry small objects, so nothing else stands on them.


def chimney(k, w, h, d, s):
    k.block((w, h - .18, d), (0, (h - .18) / 2, 0), "glaze:red", .012, skip="-y", grain="x")
    k.block((w + .10, .10, d + .10), (0, h * .30, 0), "glaze:ochre", .015, grain="x")
    k.block((w + .14, .18, d + .14), (0, h - .09, 0), "stonework", .030, grain="x")
    for x in (-1, 1):
        k.lathe([(.19, h), (.17, h + .10), (.15, h + .50), (.18, h + .55), (.18, h + .62), (.13, h + .62), (.12, h + .30)], "clay:pot", (x * w * .24, 0, 0), 16)


MAKERS = {"basins": basins, "bench": bench, "boiler": boiler, "chimney": chimney, "counter": counter, "desk": desk, "filing cabinets": filing, "lockers": lockers, "panel": panel, "pillar": pillar, "planter": planter, "post": post, "pump": pump,
          "rowing boat": rowing_boat, "sauna bench": sauna_bench, "score board": score_board, "shelves": rope_shelves, "skylight": skylight, "stand": stand, "stove": stove, "sun bed": sun_bed, "table": table, "tank": tank, "ticket desk": ticket_desk,
          "towel stand": towel_stand, "towels": towels, "trophy case": trophy_case, "wash tubs": wash_tubs}


# ---------------------------------------------------------------- signs, pictures and what hangs on the walls


def signs(f):
    def on(at, face, name, w, h, trim="brassy"):
        k = f.maker(f"sign{name}{at}")
        with k.placed(at, FACE[face]):
            flat_picture(k, name, w, h, .022)
            k.block((w, h, .02), (0, 0, .010), "enamel:iron", .004, skip="-z+z")
            if trim:
                for y in (-1, 1):
                    k.block((w + .04, .025, .03), (0, y * h / 2, .015), trim, .006, skip="-z", grain="x")
                for x in (-1, 1):
                    k.block((.025, h, .03), (x * w / 2, 0, .015), trim, .006, skip="-z", grain="y")
    on((-12, 3.02, -.6), "+x", "herons", 3.6, .568)                      # Over the doors on both sides of the pool.
    on((12, 3.02, -1.5), "-x", "lobsters", 3.6, .568)
    on((0, 3.02, 11.0), "-z", "baths", 2.9, .58)
    on((-.2, 3.02, -9.5), "+z", "warm", 2.2, .372)
    on((-12, 2.86, -8.0), "+x", "showers blue", 1.0, .275)
    on((-12, 2.86, 8.0), "+x", "boats", 1.0, .314)
    on((12, 2.86, -5.6), "-x", "showers red", 1.0, .275)
    on((12, 2.86, 7.4), "-x", "tickets", 1.2, .293)
    on((12, 2.86, -10.4), "-x", "sauna", .95, .30)
    on((2.6, 2.86, 11.0), "-z", "apples", 1.6, .32)
    on((12.9, 5.6, 4.0), "-z", "records", 1.0, .275)
    # The tiled pictures: a heron for one half, a lobster for the other.
    for at, face, name in (((-12, 1.75, 1.95), "+x", "heron"), ((12, 1.75, -.9), "-x", "lobster"), ((-4.6 + .55, 1.62, -9.5), "+z", "heron"), ((6.4, 1.62, -9.5), "+z", "lobster"), ((W, 1.75, -13.6), "+x", "heron"), ((E, 1.75, -5.2), "-x", "lobster"),
                           ((-9.8, 1.7, N), "+z", "heron"), ((9.8, 1.7, N), "+z", "lobster"), ((E, 1.75, 14.4), "-x", "lobster")):
        on(at, face, name, .92, 1.50, "stonework")
    for at, face, name in (((-9.6, 1.65, 11.0), "-z", "rules"), ((11.2, 1.65, 11.0), "-z", "race"), ((-12, 1.65, 9.6), "+x", "lessons"), ((12, 1.65, 5.6), "-x", "ball"), ((13.6, 1.65, S), "-z", "race"), ((18.6, 1.65, S), "-z", "rules"), ((-8.0, 1.65, S), "-z", "ball"), ((3.6, 1.65, S), "-z", "lessons"),
                           ((9.0, 1.65, S), "-z", "race"), ((-2.8, 1.65, 14.1), "+z", "rules"), ((7.6, 1.65, 14.1), "+z", "ball")):
        on(at, face, name, .56, .78, "oakwood")
    for at, face, name, w in (((-9 + .0, -.62, -2.5), "+x", "deep", .9), ((9 - .0, -.62, 2.5), "-x", "shallow", 1.0), ((-13.2, -1.2, 5.6), "-z", "boilers", 1.1), ((15.6, -1.2, -5), "+z", "laundry", .8), ((-6.9, 2.4, -9.5), "+z", "no diving", .9), ((5.2, 1.75, 11.0), "-z", "no running", .9)):
        h = {"deep": 200 / 900, "shallow": 200 / 1000, "boilers": 200 / 1200, "laundry": 200 / 800, "no diving": 200 / 900, "no running": 200 / 900}[name] * w
        on(at, face, name, w, h)


def lifebuoy(k):
    t = np.linspace(0, 360, 25)
    ring = P.arc(0, 0, .29, 0, 360, 24) @ FLAT + (0, 0, .09)
    k.tube(ring, .075, "weave:cream", 10)
    for a in (45, 135, 225, 315):
        k.tube(P.arc(0, 0, .29, a - 14, a + 14, 5) @ FLAT + (0, 0, .09), .079, "weave:red", 10)
    k.tube(P.arc(0, 0, .385, 0, 360, 24) @ FLAT + (0, 0, .09), .008, "linen", 5)


def shower(k):
    """A brass rose on a pipe, with two taps, on the wall at the origin's height."""
    for x in (-.09, .09):
        k.tube([(x, .95, .03), (x, 1.15, .03)], .014, "brassy", 7)
        k.lathe([(.04, 0), (.04, .02), (.02, .03), (.02, .05), (0, .055)], "brassy", (x, 1.15, .035), 8, rot_x(90))
    k.tube([(0, 1.15, .03), (0, 2.20, .03), (0, 2.30, .08), (0, 2.31, .30), (0, 2.26, .36)], .014, "brassy", 8)
    k.block((.26, .05, .04), (0, 1.15, .03), "brassy", .012)
    k.lathe([(0, .07), (.03, .06), (.10, .012), (.105, 0), (0, 0)][::-1], "brassy", (0, 2.20, .36), 18, rot_x(8))
    k.lathe([(.05, 0), (.05, .01), (0, .012)], "brassy", (0, .03, .45), 14)
    k.block((.22, .02, .12), (.32, 1.30, .06), "enamel", .008)


def oars(k, n, colour):
    for i in range(n):
        with k.placed((0, .22 * i, .05)):
            k.tube([(-1.5, 0, 0), (1.1, 0, 0)], .020, "honey", 7, caps=True)
            k.block((.62, .17, .020), (1.35, 0, 0), colour, .010, grain="x")
            k.block((.14, .172, .022), (1.45, 0, 0), "white", .004, grain="x")
    for x in (-.9, .6):
        k.block((.05, .22 * n + .1, .035), (x, .22 * (n - 1) / 2, .018), "oakwood", .008, skip="-z", grain="y")


def robes(k, n, seed):
    """Hooks on a board, with bathrobes and towels that hang from some of them."""
    w = n * .34
    k.block((w, .12, .03), (0, .12, .015), "oakwood", .008, skip="-z", grain="x")
    for i in range(n):
        x = -w / 2 + w / n * (i + .5)
        k.tube([(x, .12, .03), (x, .10, .08), (x, .13, .10)], .008, "brassy", 6)
        if (i + seed) % 3 == 2:
            continue
        mat = ("weave:cream", "weave:navy", "weave:oxblood", "weave:sage")[(i + seed) % 4]
        long = .95 if i % 2 else .62
        u, v = np.meshgrid(np.linspace(-1, 1, 11), np.linspace(0, 1, 7))
        P_ = np.stack([x + u * (.05 + .09 * v ** .5), .12 - v * long, .035 + (.055 + .02 * np.cos(u * 8 + i)) * (1 - u ** 4) * (1 - .3 * v)], -1)
        k.grid(P_, mat, np.stack([u * .15, v * long], -1), flip=True)


def dressing(f):
    def at(name, p, face):
        k = f.maker(f"{name}{p}")
        return k, k.placed(p, FACE[face])
    for p, face in (((-12, 1.55, 6.0), "+x"), ((12, 1.55, 10.2), "-x"), ((9.6 + .5, 1.55, 11.0), "-z"), ((-12, 1.55, -4.7), "+x")):
        k, there = at("buoy", p, face)
        with there:
            lifebuoy(k)
            k.block((.05, .10, .10), (0, .30, .05), "brassy", .010)
    for x in (-21.0, -19.0, -17.0, -15.0, -13.0):
        k, there = at("shower", (x, 0, N), "+z")
        with there:
            shower(k)
    for x in (14.6, 16.6, 18.6, 20.4):
        k, there = at("shower", (x, 0, -7.5), "+z")
        if x not in (14.6, 18.6):
            with there:
                shower(k)
    for p, face, n, c in (((W, 1.35, 8.0), "+x", 4, "cobalt"), ((-15.0, 1.35, S), "-z", 4, "cherry"), ((W, 5.0, 2.0), "+x", 2, "cobalt")):
        k, there = at("oars", p, face)
        with there:
            oars(k, n, c)
    # Pipes along the cellar and up through the floor.
    k = f.maker("pipes")
    for y, r, m in ((-.62, .07, "coppery"), (-.80, .045, "enamel:red"), (-.93, .035, "enamel:blue")):
        x0, z0, x1, z1 = BOILERS
        k.tube([(x0 + 1.6, y, z1 - .12), (x1 - .1, y, z1 - .12), (x1 - .1, y, 4.52)], r, m, 10)
        k.tube([(-12.6, y, 4.4 - .10 - .0), (-5.0, y, 4.4 - .10)], r, m, 10)
        k.tube([(-4.9 + .0, y, 4.5), (-4.9, y, 9.3), (14.4, y, 9.3), (14.4, y, 7.5)], r, m, 10)
        for x in np.arange(-3.6, 14, 2.4):
            k.tube(np.stack([0 * np.linspace(0, TAU, 11) + x, y + np.cos(np.linspace(0, TAU, 11)) * (r + .008), 9.3 + np.sin(np.linspace(0, TAU, 11)) * (r + .008)], 1), .010, "enamel:iron", 5)
    # Rugs, and a long mat in the passage.
    for i, (p, w, d, base) in enumerate((((-16.0, 0, .9), 3.0, 2.0, "velvet"), ((-16.0, UP, .85), 2.8, 1.9, "plush"), ((16.2, UP, 8.8), 2.6, 1.8, "velvet"))):
        rug(f.maker(f"rug{i}"), p, w, d, base)
    # A brass gutter in the deck, where the water that spills over runs away.
    k = f.maker("gutter")
    for a, b in (((-9.75, -7.6), (-9.75, 2.6)), ((-2.2, 7.75), (9.6, 7.75)), ((9.75, -2.6), (9.75, 7.6)), ((2.1, -2.75), (9.6, -2.75)), ((-9.6, 2.75), (-2.3, 2.75))):
        a, b = np.array(a), np.array(b)
        L, along = np.abs(b - a).max(), abs(b - a)[0] > .1
        m = (a + b) / 2
        k.block((L, .010, .16) if along else (.16, .010, L), (m[0], .003, m[1]), "enamel:iron", .002, skip="-y", grain="x" if along else "z")
        for i in range(round(L / .09)):
            p = a + (b - a) * (i + .5) / round(L / .09)
            k.block((.05, .006, .15) if along else (.15, .006, .05), (p[0], .010, p[1]), "brassy", .001, skip="-y", grain="z" if along else "x")
    for i, (p, face, n) in enumerate((((-13.4, 1.62, -6.35 - .15), "-z", 4), ((12.3, 1.62, -.9), "+x", 5), ((16.6 - .0, 1.62, -12.6), "-x", 4), ((12.9, 1.62, 3.85 - .15), "-z", 3), ((-20.5, 1.62, 6.3), "+z", 4))):
        k, there = at("hooks", p, face)
        with there:
            robes(k, n, i)
    # Hot pipes with brass collars round the foot of the showers, and a clock over the ticket desk.
    k, there = at("clock", (16.6, 2.42, 4.3), "+z")
    with there:
        k.lathe([(.27, 0), (.27, .05), (.25, .07), (.23, .05)], "cherrywood", (0, 0, 0), 28, rot_x(90))
        k.lathe([(.235, .045), (0, .045)], "dial", (0, 0, 0), 28, rot_x(90))
        for i in range(12):
            a_ = TAU * i / 12
            k.beam((math.sin(a_) * .17, math.cos(a_) * .17, .05), (math.sin(a_) * .21, math.cos(a_) * .21, .05), .012, .006, "enamel:iron", .001)
        for a_, l, w in ((TAU * .25, .15, .016), (0, .19, .010)):
            k.beam((0, 0, .056), (math.sin(a_) * l, math.cos(a_) * l, .056), w, .006, "enamel:iron", .001)


# ---------------------------------------------------------------- beyond the walls


def beyond(f):
    """A seaside town: brick terraces with chimneys, a park, a pier far off and the sea to the south."""
    k = f.maker("town")
    q = k.r
    far = 420
    for x0, x1, z0, z1 in ((-far, W - .5, -far, 60), (E + .5, far, -far, 60), (W - .5, E + .5, -far, N - .5), (W - .5, E + .5, S + .5, 60)):
        k.quad((x0, -.02, z1), (x1, -.02, z1), (x1, -.02, z0), (x0, -.02, z0), "far:grass")
    k.quad((-far, -.6, far), (far, -.6, far), (far, -.6, 60), (-far, -.6, 60), "sea")
    k.quad((-far, -.6, 60), (far, -.6, 60), (far, -.02, 60), (-far, -.02, 60), "far:sand", normal=(0, 0, 1))
    walls = ("brick", "glaze:cream", "plaster:mint", "brick", "plaster:rose", "plaster:dusty")
    n = 0
    for z, x0, x1, back in ((-31, -46, 48, False), (-46, -60, 62, False)):
        x = x0
        while x < x1:
            w = q.uniform(6.5, 9.0)
            terrace(f, (x + w / 2, 0, z), 0, w, 8.5, q.uniform(7.0, 10.0) + (3 if z < -40 else 0), walls[n % 6], n)
            x, n = x + w + (0 if n % 4 else 2.2), n + 1
    for x, yaw in ((-37, 90), (38, 270)):
        z = -20
        while z < 40:
            w = q.uniform(6.5, 9.0)
            terrace(f, (x, 0, z + w / 2), yaw, w, 8.5, q.uniform(6.5, 9.5), walls[n % 6], n)
            z, n = z + w + (0 if n % 3 else 2.6), n + 1
    for i in range(20):                                                 # Trees of the park, between the baths and the sea.
        x, z = q.uniform(-44, 44), q.uniform(24, 52)
        h = q.uniform(4.5, 8.5)
        t = f.maker(f"park{i}")
        with t.placed((x, 0, z)):
            t.tube([(0, 0, 0), (0, h * .5, 0)], .22, "bark", 8)
            for j in range(26):                                         # Many small heaps of leaves look like a tree, one large one does not.
                u, v = q.uniform(0, TAU), q.uniform(0, 1)
                r = h * q.uniform(.07, .125)
                p = (math.cos(u) * h * .23 * math.sqrt(1 - (v * 1.6 - .6) ** 2 * .85), h * (.46 + .46 * v), math.sin(u) * h * .23 * math.sqrt(1 - (v * 1.6 - .6) ** 2 * .85))
                t.lathe([(0, -r * .7), (r * .75, -r * .5), (r, 0), (r * .78, r * .5), (r * .3, r * .8), (0, r * .85)], ("far:leaves", "far:leaves dark", "far:leaves light")[j % 3], p, 8, wobble=.14)
    for i in range(5):
        a = math.pi * (1.08 + .84 * i / 4)
        P.hill(k, (math.cos(a) * 330, -6, math.sin(a) * 330), 190, 80, q.uniform(26, 48), "far:hill", i)
    # The town's pier, a long way off.
    for i in range(16):
        for x in (70, 76):
            k.tube([(x, -.6, 66 + i * 7), (x, 3.2, 66 + i * 7)], .22, "far:iron", 6)
    k.block((9, .5, 118), (73, 3.4, 120), "far:deckwood", .02)
    k.block((16, 5, 16), (73, 6.1, 184), "far:white", .1)
    k.lathe([(9, 8.6), (8.4, 10), (6, 13), (2, 15), (.4, 15.6), (.3, 18), (0, 18)], "far:dome", (73, 0, 184), 20)


def terrace(f, at, yaw, w, d, h, wall, seed):
    """One house of a row, with bay windows, a slate roof and a chimney. Nobody gets there."""
    k = f.maker(f"terrace{seed}")
    size = metres(wall)
    with k.placed(at, yaw):
        for turn, u, v in ((0, w, d), (90, d, w), (270, d, w)):
            with k.placed(yaw=turn):
                c = np.array([(-u / 2, 0, v / 2), (u / 2, 0, v / 2), (u / 2, h, v / 2), (-u / 2, h, v / 2)])
                k.face(c, wall, uv=np.stack([c[:, 0] / size, 1 - c[:, 1] / size], 1))
        for y in np.arange(1.2, h - 1.4, 2.7):
            for x in (-w * .25, w * .25):
                with k.placed((x, y, d / 2)):
                    k.quad((-.5, 0, .02), (.5, 0, .02), (.5, 1.5, .02), (-.5, 1.5, .02), "pane")
                    for a, b, u, v in ((0, 1.56, 1.24, .12), (0, -.05, 1.24, .10), (0, .75, 1.0, .05)):
                        k.block((u, v, .08), (a, b, .03), "far:white", .0, skip="-z")
                    for a in (-.54, 0, .54):
                        k.block((.09 if a else .05, 1.5, .07), (a, .75, .03), "far:white", .0, skip="-z")
        k.block((w, .30, .30), (0, h, d / 2 + .05), "far:white", .02, grain="x")
        rise = 2.0
        for s in (-1, 1):
            k.face([(-w / 2, h, s * (d / 2 + .2)), (w / 2, h, s * (d / 2 + .2)), (w / 2, h + rise, 0), (-w / 2, h + rise, 0)], "far:slate", normal=(0, d / 2, s * rise))
        for s in (-1, 1):
            k.face([(s * w / 2, h, d / 2), (s * w / 2, h, -d / 2), (s * w / 2, h + rise, 0)], wall, normal=(s, 0, 0))
        k.block((.9, 1.6, .7), (w / 2 - .5, h + rise + .1, 0), "brick", .01)
        for x in (-.24, .06, .32):
            k.lathe([(.12, 0), (.10, .5), (.13, .55), (0, .55)], "clay:pot", (w / 2 - .5 + x, h + rise + .9, 0), 8)
