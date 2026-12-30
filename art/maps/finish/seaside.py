"""The finished Coral Lido: painted plaster in mint and coral, white rails, terrazzo, a pool of glass mosaic and the sea.

Everything follows the open-air pools that seaside towns built in the 1930s: flat roofs to lie on, round corners, stripes
that run along the walls, porthole doors and railings like those of a ship. What stands in the rooms is in `seaside_things.py`.
"""
import math

import numpy as np

import parts as P
import seaside_sheets as prints
from bathhouse import arcade, bulkhead, bulkhead_above, casement, globe, halves, hanging_globe, lifebuoy, robes, shower
from builder import FACE, Finish, _middle, bounds_any
from house import Corners, course, turned
from lido import (BASIN, CABINS, CAFE, CEIL, CELLAR, DEEP, E, HALL, HALL_DOWN, LAUNDRY, LOCKERS, LOW, N, OPEN, PARLOUR, PASSAGES, PUMPS, ROOF, S, SEA, SEA_BED, SHALLOW, SHORE, SHOWERS, SLAB, SLOPE, T, TOP, UP, W, inner)
from mesh import metres, rot_x, rot_y, rot_z
from pier import stretches

TAU = 2 * math.pi
DARK = dict(mint="deep", coral="wine", cream="ochre")
PALE = dict(mint="mint", coral="coral", cream="cream")

ROOMS = [(*inner(HALL), 0, CEIL, "terrazzo:cream", "hall"), (*inner(SHOWERS)[:2], SHOWERS[2], inner(SHOWERS)[3], 0, CEIL, "terrazzo:mint", "showers"), (LOCKERS[0], *inner(LOCKERS)[1:], 0, CEIL, "terrazzo:coral", "lockers"), (*inner(CABINS), 0, CEIL, "planks:pine", "cabins"),
         (*inner(CAFE), 0, CEIL, "terrazzo:coral", "cafe"), (inner(PARLOUR)[0], PARLOUR[1], *inner(PARLOUR)[2:], 0, CEIL, "terrazzo:cream", "parlour"), (*inner(HALL), UP, TOP, "parquet:warm", "lounge"), (*inner(CAFE), UP, TOP, "parquet:warm", "ballroom"),
         (*PUMPS, LOW, -SLAB, "terrazzo:grey", "pumps"), (*LAUNDRY, LOW, -SLAB, "terrazzo:grey", "laundry"), (*CELLAR, LOW, -SLAB, "terrazzo:grey", "ice"), *((*p, LOW, -SLAB, "terrazzo:grey", "passage") for p in PASSAGES)]
STYLES = {  # From the floor up: how high each band reaches, and what it is made of.
    "hall": ((1.2, "fingertile:cream"), (1.4, "fingertile:ochre"), (9, "stucco:cream")), "lounge": ((.9, "cherrywood:panel"), (9, "stucco:cream")),
    "showers": ((2.0, "fingertile:mint"), (2.2, "fingertile:deep"), (9, "stucco:white")), "lockers": ((2.0, "fingertile:coral"), (2.2, "fingertile:wine"), (9, "stucco:white")),
    "cabins": ((1.2, "clapboard:lido"), (9, "clapboard:white")), "cafe": ((1.2, "cherrywood:panel"), (9, "stucco:rose")), "parlour": ((1.4, "fingertile:white"), (1.6, "fingertile:wine"), (9, "stucco:coral")),
    "ballroom": ((.9, "cherrywood:panel"), (9, "stucco:night")), "pumps": ((1.2, "fingertile:deep"), (1.4, "fingertile:ochre"), (9, "stucco:cream")), "laundry": ((1.6, "fingertile:mint"), (9, "stucco:white")),
    "ice": ((9, "fingertile:ice"),), "passage": ((1.0, "fingertile:deep"), (9, "stucco:cream"))}
OUTSIDE = ((.36, "dark"), (.42, "white"), (2.50, "own"), (2.58, "dark"), (9, "white"))
HEIGHTS = sorted({round(base + h, 3) for base in (0, UP) for h, _ in OUTSIDE[:-1]} | {round((LOW if name in ("pumps", "laundry", "ice", "passage") else UP if name in ("lounge", "ballroom") else 0) + h, 3) for name, bands in STYLES.items() for h, _ in bands[:-1]} | {-SLAB, SHALLOW})
FURNITURE = {"bandstand", "bench", "boiler", "cabin front", "cabin wall", "café table", "counter", "fountain", "ice blocks", "ice counter", "jetty", "lockers", "notice board", "paddling water", "panel", "planter", "pool water", "post", "pump", "raft", "rail",
             "ramp", "rock", "shelves", "skylight", "sofa", "stage", "sun bed", "table", "tank", "tent back", "tent side", "ticket desk", "towel stand", "towels", "wash tubs"}


def side(p):
    """Which half of the house a place belongs to. The hall between them is cream."""
    if abs(p[0]) < 4.1 and p[2] < -9.9:
        return "cream"
    return "mint" if p[0] < 0 else "coral"


def in_pool(p):
    return LOW - .1 < p[1] < 0 and any(r[0] - .1 < p[0] < r[2] + .1 and r[1] - .1 < p[2] < r[3] + .1 for r in BASIN)


def band(bands, y):
    return next(mat for top, mat in bands if y < top)


def look(s, axis, sign, p):
    """What a piece of a wall or floor is covered with."""
    part, kind = s.get("part"), s["look"].split(":")[0]
    if part in FURNITURE:
        return None
    if kind == "sand" or part == "under ramp" and kind in ("sand", "planks"):
        return "sand" if axis == 1 else None
    if part == "breakwater":
        return "gneiss:shore"
    if in_pool(p):
        if part == "step" and axis == 1:
            return None
        if axis == 1:
            return ("mosaic:lagoon" if p[1] < -2 else "mosaic:aqua") if sign > 0 else None
        return "mosaic:aqua" if p[1] > SHALLOW else "mosaic:lagoon"
    room = next((r for r in ROOMS if r[0] - .01 < p[0] < r[2] + .01 and r[1] - .01 < p[2] < r[3] + .01 and r[4] - .1 < p[1] < r[5] + .1), None)
    mine = side(p)
    if axis == 1 and sign > 0:                                           # Floors.
        if part == "step":
            return None
        if part in ("stall", "sea wall"):
            return "stonework"
        if room:
            return room[6]
        return "terrazzo:deck" if p[1] > 1 else "terrazzo:cream" if p[0] > 12 and p[2] < -7 else f"terrazzo:{mine}"
    if axis == 1:
        return "stucco:night" if room and room[7] == "ballroom" else "stucco:white"
    if part == "step":
        return "cherrywood:panel" if s["look"] == "wood" else f"stucco:{PALE[mine]}"
    if part == "sea wall":
        return "stucco:cream" if p[1] > .5 else "stucco:" + DARK[mine]
    if part == "stall":
        return "fingertile:white"
    if room:
        return band(STYLES[room[7]], p[1] - room[4])
    if p[1] < 0:
        return "stucco:cream"
    if part in ("bridge", "balcony", "platform") or CEIL < p[1] < UP or p[1] > TOP:
        return "stucco:white"
    if part in ("landing", "under ramp"):
        return f"stucco:{mine}" if p[1] > .36 else "stucco:" + DARK[mine]
    kind = band(OUTSIDE, p[1] - (0 if p[1] < UP else UP))
    return "stucco:" + {"dark": DARK[mine], "white": "white", "own": mine}[kind]


def build(layout):
    import seaside_things as things
    f = Finish(layout, ROOMS, {})
    f.fine = .0105
    f.surfaces(look, covers=lambda s: "loosely" if s.get("part") == "step" else s.get("part") not in FURNITURE, bands=[(1, y, "walls") for y in HEIGHTS] + [(0, 0.0), (0, -4.0, "walls"), (0, 4.0, "walls"), (0, 0.0, "walls")])
    steps(f)
    rails(f)
    f.openings(wishes)
    mouldings(f)
    pool(f)
    shore(f)
    things.furniture(f)
    f.lamps(kinds=lambda at: (bulkhead, bulkhead_above) if at[1] < 0 else (globe, hanging_globe), roof=lambda p: .6)
    signs(f)
    things.dressing(f)
    things.big_letters(f)
    beyond(f)
    return f


# ---------------------------------------------------------------- walls


def mouldings(f):
    """Stripes that stand out of the walls: three along every roof edge, one over the foot, and wood round the panelled rooms."""
    outdoors = lambda c: not f.room_at(np.array(_middle(c))) and c[7].startswith("stucco") and _middle(c)[1] > 0 and c[8].get("part") not in ("step", "under ramp", "sea wall")

    def along(name, wanted, lo, hi, rows, mat):
        k = f.maker(name)
        for axis, sign, at, a, b in stretches(f, wanted, lo, hi):
            if b - a < .06:
                continue
            for u, v in zip(*(lambda c: (c, c[1:]))(np.linspace(a, b, max(1, math.ceil((b - a) / 7)) + 1))):
                for y, high, deep in rows:
                    m = (u + v) / 2
                    q = (at + sign * deep / 2, y, m) if axis == 0 else (m, y, at + sign * deep / 2)
                    size = (deep, high, v - u) if axis == 0 else (v - u, high, deep)
                    c = mat(side((q[0], y, q[2]))) if callable(mat) else mat
                    k.block(size, q, c, .016, skip=("-" if sign > 0 else "+") + "xyz"[axis], grain="z" if axis == 0 else "x")
    for y in (CEIL, TOP):
        along(f"roof edge {y}", outdoors, y + .06, y + .34, [(y + .07, .05, .045), (y + .19, .05, .06), (y + .32, .06, .09)], lambda c: "enamel:" + {"mint": "deep", "coral": "coral", "cream": "ochre"}[c])
    for y in (0, UP):
        along(f"foot line {y}", outdoors, y + .37, y + .41, [(y + .39, .05, .028)], "enamel:cream")
    for y, name in ((0, "cafe"), (UP, "lounge"), (UP, "ballroom")):
        top = STYLES[name][0][0]
        inside = lambda c, name=name: c[7] == "cherrywood:panel" and (f.room_at(np.array(_middle(c))) or [None] * 8)[7] == name
        along(f"rail {name}", inside, y + .02, y + top - .02, [(y + top - .03, .06, .05), (y + .07, .14, .03)], "oakwood")
        k = f.maker(f"panels {name}")
        for axis, sign, at, a, b in stretches(f, inside, y + .02, y + top - .02):
            n = max(1, round((b - a) / .55))
            for i in range(n + 1):
                u = min(max(a + (b - a) * i / n, a + .035), b - .035)
                k.block((.022, top - .20, .07) if axis == 0 else (.07, top - .20, .022), (at + sign * .011, y + .14 + (top - .20) / 2, u) if axis == 0 else (u, y + .14 + (top - .20) / 2, at + sign * .011), "oakwood", .006,
                        skip=("-" if sign > 0 else "+") + "xyz"[axis], grain="y")


def frame(k, w, h, t, trim, outer, sill=False):
    """Two smooth bands round an opening on both faces of the wall, the outer one coloured, and what lines it."""
    for z, yaw in ((0, 0), (-t, 180)):
        with k.placed((0, 0, z), yaw):
            for s in (-1, 1):
                k.block((.09, h + (.05 if sill else 0), .05), (s * (w / 2 + .035), h / 2, .020), trim, .016, skip="-z-y", grain="y")
                k.block((.05, h + .08, .035), (s * (w / 2 + .105), h / 2 + .04, .014), outer, .012, skip="-z-y", grain="y")
            k.block((w + .16, .09, .05), (0, h + .035, .020), trim, .016, skip="-z", grain="x")
            k.block((w + .26, .05, .035), (0, h + .105, .014), outer, .012, skip="-z", grain="x")
            if sill:
                k.block((w + .34, .06, .12), (0, -.03, .045), trim, .020, skip="-z", grain="x")
    for x in (-1, 1):
        k.block((.03, h, t - .006), (x * (w / 2 - .010), h / 2, -t / 2), trim, .003, grain="y")
    k.block((w, .03, t - .006), (0, h - .010, -t / 2), trim, .003, grain="x")
    if sill:
        k.block((w, .03, t - .006), (0, .005, -t / 2), trim, .003, grain="x")


def leaf(k, w, h, paint, stripe):
    """A door like those of a ship, with a round window in a brass ring, its lower corner at the origin, reaching along +X."""
    k.block((w, h, .045), (w / 2, h / 2, .024), paint, .014, skip="-z", grain="y")
    r = min(.24, w * .30)
    k.lathe([(r * 1.18, .045), (r * 1.18, .060), (r * 1.08, .074), (r * .98, .066), (r * .94, .050)], "brassy", (w / 2, h * .68, 0), 26, rot_x(90))
    k.lathe([(r * .95, .049), (0, .052)], "frosted", (w / 2, h * .68, 0), 26, rot_x(90))
    for i, y in enumerate((.42, .46, .50)):                              # Three lines across, as on the walls.
        k.block((w - .08, .022, .010), (w / 2, h * y, .050), stripe, .004, skip="-z", grain="x")
    k.block((w - .10, .20, .008), (w / 2, .14, .050), "brassy", .003, skip="-z")
    k.tube([(w * .90, h * .40, .045), (w * .90, h * .40, .10), (w * .90, h * .54, .10), (w * .90, h * .54, .045)], .012, "brassy", 7)


def doorway(k, w, h, t, trim, outer, paint, stripe, way):
    frame(k, w, h, t, trim, outer)
    if paint:
        with k.placed((way * (w / 2 + .15), .02, .05), scale=(way, 1, 1)):
            leaf(k, min(w - .08, 1.3), h - .08, paint, stripe)


CLOSED_IN = {(2, -11.0), (2, -15.7), (2, -13.4), (2, -10.95)}             # Between rooms a wall has no place for a door to lie open against.


def wishes(o, sign, outside):
    p = (o["along"], o["sill"], o["across"]) if o["axis"] == "x" else (o["across"], o["sill"], o["along"])
    mine = "coral" if p[0] > 4 or p[0] > 0 and p[2] > -9 else "mint" if p[0] < -4 else "cream"
    outer = "enamel:" + {"mint": "deep", "coral": "coral", "cream": "ochre"}[mine]
    if o["kind"] == "arch":
        return dict(wall="stucco:" + mine, rise=.62, stones=True, draw=lambda k, w, h, t, a, b: portal(k, w, h, t, a, b, mine))
    if o["kind"] == "window":
        return dict(draw=lambda k, w, h, t, *_: window(k, w, h, t, outer))
    axis = 0 if o["axis"] == "x" else 2
    paint = None if (axis, o["along"]) in CLOSED_IN else {"mint": "enamel:mint", "coral": "enamel:coral", "cream": "enamel:cream"}[mine]
    left = {("Changing cabins", -5.6), ("Changing cabins", 6.8), ("Café", 16.0), ("Ballroom", -4.4), ("Showers", -9.6)}   # On which side the wall has room for the open door.
    return dict(draw=lambda k, w, h, t, *_: doorway(k, w, h, t, "stucco:white", outer, paint, "enamel:cream" if mine != "cream" else "enamel:ochre", -1 if (o["area"], o["along"]) in left else 1))


def window(k, w, h, t, outer):
    """A wide window that stands open, with narrow bars across its upper lights."""
    frame(k, w, h, t, "stucco:white", outer, sill=True)
    top = h - .30
    k.block((w, .045, .05), (0, top, -t / 2), "enamel:cream", .008, grain="x")
    n = max(2, round(w / .5))
    for i in range(1, n):
        k.block((.035, .28, .04), (-w / 2 + w * i / n, h - .15, -t / 2), "enamel:cream", .006, grain="y")
    k.quad((-w / 2, top, -t / 2), (w / 2, top, -t / 2), (w / 2, h, -t / 2), (-w / 2, h, -t / 2), "clear")


def portal(k, w, h, t, front, back, mine):
    """The two great entrances: an arch with three stripes round it, each further out than the one inside it."""
    P.arch(k, w, h, t, f"stucco:{mine}", .62, False, front, back)
    rise, half = .62, w / 2
    R = (half * half + rise * rise) / (2 * rise)
    cy, a = h - R, math.asin(half / R)
    for z, yaw in ((0, 0), (-t, 180)):
        with k.placed((0, 0, z), yaw):
            for i, (mat, wide, deep) in enumerate((("stucco:white", .10, .07), ("enamel:" + DARK[mine], .07, .055), ("stucco:white", .05, .035))):
                off = (.03, .12, .19)[i]
                q = np.linspace(-a, a, 15)
                arc = np.stack([np.sin(q) * (R + off), cy + np.cos(q) * (R + off), 0 * q + deep / 2 - .004], 1)
                foot = [(-half - off, y, deep / 2 - .004) for y in (0, (h - rise) / 2)]
                line = [*foot, *arc, *[(-x, y, d) for x, y, d in foot[::-1]]]
                for u, v in zip(line, line[1:]):
                    k.beam(u, v, deep, wide, mat, .014, up=(0, 0, 1) if False else np.cross((0, 0, 1), np.subtract(v, u)))


def steps(f):
    """Treads: mosaic in the pool, terrazzo in the open and oak indoors, each with an edge that can be seen. See `bathhouse.steps`."""
    for i, s in enumerate(s for s in f.solids if s.get("part") == "step"):
        k = f.maker(f"step{i}")
        (lo, hi), down = bounds_any(s), s["down"]
        wide, deep = (hi[0] - lo[0], hi[2] - lo[2]) if down[1] == "z" else (hi[2] - lo[2], hi[0] - lo[0])
        mid = (lo + hi) / 2
        mine = side(mid)
        with k.placed((mid[0], hi[1], mid[2]), FACE[down]):
            if s["look"] == "wood":
                k.block((wide + .012, .045, deep + .047), (0, -.0225, .0115), "cherrywood", .012, grain="x")
                k.block((wide - .01, .19, .03), (0, -.137, deep / 2 - .014), "enamel:cream", .004, skip="-z", grain="x")
                k.block((wide - .06, .05, deep + .1), (0, -.22, -.02), "cherrywood", .010, grain="z")
                k.block((wide - .30, .006, .05), (0, .002, deep / 2 - .02), "brassy", .002, skip="-y", grain="x")
            elif in_pool((mid[0], min(mid[1], -.1), mid[2])) and hi[1] < 0 and lo[1] > LOW + .5:
                k.block((wide, .06, deep + .02), (0, -.03, .002), "mosaic:cream", .010, grain="x", skip="-x+x")
                k.block((wide + .024, .05, .07), (0, -.022, deep / 2 - .016), "mosaic:marine", .008, grain="x", skip="-z")
                k.block((wide - .02, .20, deep), (0, -.13, -.004), "mosaic:aqua", .003, skip="-y+y", grain="x")
            else:
                k.block((wide + .024, .06, deep + .05), (0, -.03, .008), "stonework", .014, grain="x")
                k.block((wide - .01, .18, .03), (0, -.14, deep / 2 - .016), "fingertile:" + DARK[mine], .004, skip="-z", grain="x")
                k.block((wide - .04, .16, deep), (0, -.13, -.01), "stonework", .003, skip="+y", grain="x")


def rails(f):
    """Rails like those of a ship: white tubes one above the other, and a painted one to lean on."""
    posts = Corners()
    for i, s in enumerate(s for s in f.solids if s.get("part") == "rail"):
        k = f.maker(f"rail{i}")
        w, h, d = s["size"]
        lo, hi = bounds_any(s)
        y = lo[1]
        a, b = ((lo[0], y, (lo[2] + hi[2]) / 2), (hi[0], y, (lo[2] + hi[2]) / 2)) if w > d else (((lo[0] + hi[0]) / 2, y, lo[2]), ((lo[0] + hi[0]) / 2, y, hi[2]))
        railing(k, a, b, h, posts, "enamel:deep" if lo[0] < -1.3 else "enamel:coral" if lo[0] > 1.3 else "enamel:ochre")


def railing(k, a, b, h, posts, mat):
    a, d, L, _ = course(a, b)
    up = np.array([0, 1., 0])
    k.tube([a + up * (h - .026), a + d * L / 2 + up * (h - .026), a + d * L + up * (h - .026)], .030, mat, 9, caps=True)
    for y in (.12, .30, .48, .66):
        k.tube([a + up * y, a + d * L + up * y], .013, "enamel:cream", 6)
    n = max(1, round(L / 1.35))
    for i in range(n + 1):
        p = a + d * L * i / n
        if posts.free(p):
            k.lathe([(.060, 0), (.060, .02), (.026, .05), (.022, .08), (.022, h - .05)], "enamel:cream", p, 9)
            for y in (.12, .30, .48, .66):
                k.lathe([(.021, y - .024), (.031, y - .012), (.031, y + .012), (.021, y + .024)], "enamel:cream", p, 8)


# ---------------------------------------------------------------- the pool


def picture(k, name, w, h=None, z=0.0, part=(0, 1)):
    """A picture from the sheet of prints, facing +Z, its middle at the origin."""
    h = h or w * prints.shape(name)
    l, t, r, b = prints.place(name)
    l, r = l + (r - l) * part[0], l + (r - l) * part[1]
    k.face([(-w / 2, -h / 2, z), (w / 2, -h / 2, z), (w / 2, h / 2, z), (-w / 2, h / 2, z)], "lidoprints", uv=np.array([(l, b), (r, b), (r, t), (l, t)]))


def strip(k, a, b, name, high):
    """A frieze from a to b along a wall that faces the right hand of whoever walks that way, cut where a wave ends."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    L, whole = np.linalg.norm(b - a), high / prints.shape(name)
    turn = math.degrees(math.atan2(-(b - a)[2], (b - a)[0]))
    done = 0
    while done < L - .02:
        n = min(whole, L - done)
        with k.placed(a + (b - a) * (done + n / 2) / L, turn):
            picture(k, name, n, high, 0, (0, n / whole))
        done += n


def outline():
    """The stepped edge of the pool, so that the water lies to the right of whoever walks round it."""
    (a0, b0, a1, b1), (c0, d0, c1, d1), (e0, f0, e1, f1) = BASIN
    return [(a0, b1), (a0, b0), (c0, b0), (c0, d0), (e0, d0), (e0, f0), (e1, f0), (e1, d0), (c1, d0), (c1, b0), (a1, b0), (a1, b1), (c1, b1), (c1, d1), (e1, d1), (e1, f1), (e0, f1), (e0, d1), (c0, d1), (c0, b1)]


GAPS = [((-3, 6.5), (3, 6.5)), ((-9, 1.75), (-9, 3.45))]                  # Where stairs leave the pool.


def pool(f):
    k = f.maker("coping")
    edge = outline()
    for i, (x0, z0) in enumerate(edge):
        x1, z1 = edge[(i + 1) % len(edge)]
        a, b = np.array([x0, z0], "f8"), np.array([x1, z1], "f8")
        L = np.linalg.norm(b - a)
        d = (b - a) / L
        out = np.array([d[1], -d[0]])                                   # Away from the water, which lies to the right.
        cuts = [0, L]
        for p, q in GAPS:
            p, q = np.array(p, "f8"), np.array(q, "f8")
            if abs((p - a) @ out) < .01 and abs((q - a) @ out) < .01 and 0 <= (p - a) @ d <= L:
                cuts = [0, *sorted(((p - a) @ d, (q - a) @ d)), L]
        for u, v in zip(cuts[::2], cuts[1::2]):
            along = d[0] != 0
            n = max(1, round((v - u) / .85))
            for j in range(n):                                          # Rounded stones that lean out over the water a little.
                m = a + d * (u + (v - u) * (j + .5) / n) + out * .17
                k.block(((v - u) / n - .006, .07, .40) if along else (.40, .07, (v - u) / n - .006), (m[0], -.013 if along else -.017, m[1]), "stonework", .020, grain="x" if along else "z", skip="-y")
            p, q = a + d * u - out * .004, a + d * v - out * .004
            for g, h in halves((p[0], p[1]), (q[0], q[1])):
                strip(k, (g[0], -.16, g[1]), (h[0], -.16, h[1]), "waves mint" if (g[0] + h[0]) / 2 < 0 else "waves coral", .19)
    # The floor that climbs from the deep end to the shallow one.
    (p, r), m = SLOPE, metres("mosaic")
    long = math.hypot(r - p, SHALLOW - LOW)
    k.face([(-9, LOW, p), (-9, SHALLOW, r), (9, SHALLOW, r), (9, LOW, p)], "mosaic:aqua", uv=np.array([(-9 / m, 0), (-9 / m, -long / m), (9 / m, -long / m), (9 / m, 0)]), normal=(0, r - p, LOW - SHALLOW))
    # Lines to swim along, and the octopus that only shows on the day when the pool is empty.
    k = f.maker("lanes")
    for x in (-7.2, -5.4, -3.6, 3.6, 5.4, 7.2):
        z0 = -3.0 if abs(x) > 6 else -4.4 if abs(x) > 5 else -5.8
        for a, b in (((x, LOW, z0), (x, LOW, p)), ((x, LOW, p), (x, SHALLOW, r)), ((x, SHALLOW, r), (x, SHALLOW, 4.2 if abs(x) > 3.7 else 4.4))):
            lane(k, a, b)
    l, t, r_, b = prints.place("octopus")
    ring = np.linspace(0, TAU, 49)[:-1]
    c, half = np.array([(l + r_) / 2, (t + b) / 2]), np.array([(r_ - l) / 2, (b - t) / 2]) * .984
    k.face([(math.cos(a) * 2.32, LOW + .008, -4.05 - math.sin(a) * 2.32) for a in ring], "lidoprints", uv=np.array([c + half * (math.cos(a), -math.sin(a)) for a in ring]), normal=(0, 1, 0))
    drain(k, (5.2, LOW + .010, -5.6)), drain(k, (-7.9, SHALLOW + .010, 2.0))
    # What is left of the water.
    for i, s in enumerate(s for s in f.solids if s.get("part") == "pool water"):
        (w, h, d), (x, y, z) = s["size"], s["at"]
        k.quad((x - w / 2, y + h - .006, z + d / 2), (x + w / 2, y + h - .006, z + d / 2), (x + w / 2, y + h - .006, z - d / 2), (x - w / 2, y + h - .006, z - d / 2), "film")
    # Rails of bright steel beside the stairs that leave the pool.
    for x, z, yaw in ((-3.25, 6.5, 0), (3.25, 6.5, 0), (-9.0, 1.5, -90), (-9.0, 3.72, -90)):
        if z > 3.6 and x < -8:
            continue
        with k.placed((x, 0, z), yaw):
            t = np.linspace(0, math.pi, 13)
            k.tube([(0, 0, .52), *[(0, .58 + .24 * math.sin(a), .24 + .28 * math.cos(a)) for a in t], (0, -.5, -.05)], .022, "inox", 8)
            k.lathe([(.05, 0), (.05, .012), (.024, .03)], "inox", (0, 0, .52), 12)


def lane(k, a, b, wide=.24):
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    up, w = np.array([0, .006, 0]), np.array([wide / 2, 0, 0])
    L, m = np.linalg.norm(b - a), metres("mosaic")
    k.face([a - w + up, b - w + up, b + w + up, a + w + up], "mosaic:marine", uv=np.array([(0, 0), (0, L / m), (wide / m, L / m), (wide / m, 0)]), normal=np.cross(b - a, w))


def drain(k, at):
    x, y, z = at
    k.block((.44, .012, .44), (x, y, z), "inox", .004, skip="-y")
    for i in range(7):
        k.block((.36, .004, .022), (x, y + .007, z - .15 + i * .05), "enamel:iron", .001, skip="-y", grain="x")


# ---------------------------------------------------------------- where the land ends


def shore(f):
    """The beach under water, darker where the waves wet it, and the sea floor that goes on beyond the edge of the map."""
    k = f.maker("shore")
    m = metres("sand")
    drop = (0 - SEA_BED) / (18.8 - SHORE)
    height = lambda z: np.where(z < SHORE, 0, np.where(z > 18.8, SEA_BED, -(z - SHORE) * drop))
    x = np.linspace(W, E, 41)
    wave = lambda t, a: a * np.sin(x * .9 + t) + a * .6 * np.sin(x * 2.1 + t * 2)
    lines = [0 * x + SHORE, 15.15 + wave(1, .07), 15.42 + wave(2, .06), 15.95 + wave(3, .03), 0 * x + 18.8]
    for a, b, mat in zip(lines, lines[1:], ("sand", "sand:damp", "sand:wet", "sand:sea")):
        rows = np.linspace(0, 1, 2)[:, None]
        z = a + (b - a) * rows
        Q = np.stack([np.broadcast_to(x, z.shape), height(z), z], -1)
        k.grid(Q, mat, np.stack([Q[..., 0] / m, Q[..., 2] / m], -1), flip=True)
    k.quad((W, SEA_BED + .004, S), (E, SEA_BED + .004, S), (E, SEA_BED + .004, 18.8), (W, SEA_BED + .004, 18.8), "sand:sea")
    # Outside the floats the floor drops away, until the water is too deep to see through. Further out a flat sea will do.
    far, end = 420, S + OPEN
    z = np.array([S, S + 3, S + 7, S + 13, S + 22, end])
    y = np.array([SEA_BED - .01, -2.3, -3.9, -6.2, DEEP + .1, DEEP + .1])
    x = np.linspace(-OPEN, OPEN, 13)
    Q = np.stack([np.broadcast_to(x, (6, 13)), np.broadcast_to(y[:, None], (6, 13)), np.broadcast_to(z[:, None], (6, 13))], -1)
    k.grid(Q, "far:bed", np.stack([Q[..., 0] / m, Q[..., 2] / m], -1), flip=True)
    k.quad((OPEN, DEEP, end), (-OPEN, DEEP, end), (-OPEN, SEA, end), (OPEN, SEA, end), "sea")
    for s in (-1, 1):                                                   # Along the shore on both sides.
        a, b = sorted((s * 20.5, s * OPEN))
        k.quad((a, SEA_BED - .01, S), (b, SEA_BED - .01, S), (b, -.5, 17), (a, -.5, 17), "far:bed")
        k.quad((s * OPEN, DEEP, 15 if s > 0 else end), (s * OPEN, DEEP, end if s > 0 else 15), (s * OPEN, SEA, end if s > 0 else 15), (s * OPEN, SEA, 15 if s > 0 else end), "sea", normal=(-s, 0, 0))
        a, b = sorted((s * OPEN, s * far))
        k.quad((a, SEA - .004, far), (b, SEA - .004, far), (b, SEA - .004, 15.6), (a, SEA - .004, 15.6), "sea")
    k.quad((-OPEN, SEA - .004, far), (OPEN, SEA - .004, far), (OPEN, SEA - .004, end), (-OPEN, SEA - .004, end), "sea")


def beyond(f):
    """A white town on green hills behind the wall, palms along the front, and sails on the sea."""
    k = f.maker("coast")
    q = k.r
    far = 420
    k.quad((-far, -.03, N - .5), (far, -.03, N - .5), (far, -.03, -far), (-far, -.03, -far), "far:grass")
    for s in (-1, 1):
        a, b = sorted((s * 20.5, s * far))
        k.quad((a, -.03, 13), (b, -.03, 13), (b, -.03, N - .5), (a, -.03, N - .5), "far:grass")
        k.quad((a, -.5, 17), (b, -.5, 17), (b, -.03, 13), (a, -.03, 13), "far:sand", normal=(0, 1, .1))
    n = 0
    walls = ("far:white", "far:mint", "far:white", "far:coral", "far:cream", "far:white")
    for row, (z, y) in enumerate(((-29, 0), (-39, 2.0), (-52, 5.5), (-68, 10))):
        x = -62 + row * 3
        while x < 62:
            w, d, h = q.uniform(5, 9), 7, q.uniform(5, 9.5)
            if abs(x + w / 2) < 14:                                      # Behind the great letters the town stays low, so that they stand against the sky.
                h = min(h, 1.3 + .155 * (21 - z) - y - (2.4 if n % 3 == 0 else 0))
            villa(f, (x + w / 2, y - 1.5, z), 0, w, d, h + 1.5, walls[n % 6], n)
            x, n = x + w + q.uniform(.8, 3.4), n + 1
    for s in (-1, 1):
        for i in range(6):
            w, h = q.uniform(5, 8), q.uniform(4.5, 8)
            villa(f, (s * 34, 0, -20 + i * 7.5), -90 * s, w * .8, 7, h, walls[n % 6], n)
            n += 1
    for i in range(7):                                                  # Hills, and a headland on either side of the bay.
        P.hill(k, (-190 + i * 62, -4, -150 - 26 * (i % 2)), 90, 60, q.uniform(26, 46), "far:hill", i)
    for s in (-1, 1):
        P.hill(k, (s * 190, -5, 60), 110, 60, 30, "far:hill", 20 + s), P.hill(k, (s * 300, -6, 170), 120, 60, 38, "far:haze", 30 + s)
    from seaside_things import palm
    for i, (x, z, h) in enumerate(((-24, -8, 7.0), (-24.4, 2, 8.0), (-23.6, 10, 6.4), (24, -14, 7.4), (24.2, -4, 6.6), (23.8, 6, 8.0), (-15, -21, 8.4), (-4, -21.6, 7.2), (6, -21, 8.6), (15, -21.4, 7.4), (-31, 13, 7.5), (31, 12, 7.0))):
        t = f.maker(f"street palm {i}")
        with t.placed((x, 0, z), 50 * i):
            palm(t, h, 14, 7)
    for i, (x, z, s, c) in enumerate(((-34, 66, 1.0, "far:coral"), (22, 92, 1.2, "far:white"), (58, 74, .9, "far:mint"), (-86, 128, 1.4, "far:white"), (6, 160, 1.6, "far:cream"), (104, 150, 1.4, "far:white"))):
        with k.placed((x, SEA, z), 40 * i + 20, scale=s):               # Small boats.
            k.lathe([(0, 0), (.8, .1), (1.2, .7), (1.25, .8), (0, .8)], "far:white", sides=10, turn=np.diag([2.4, 1, 1.]))
            k.tube([(0, .8, 0), (0, 8.4, 0)], .07, "far:iron", 5)
            for u, v, m in ((-.15, -2.7, c), (.2, 2.6, "far:white")):
                for g in (1, -1):
                    k.face([(u, 1.4, 0), (v, 1.5, .3), (u, 8.2, 0)], m, normal=(0, 0, g))


def villa(f, at, yaw, w, d, h, wall, seed):
    """A house by the sea that nobody gets to: flat roof, rows of windows, awnings."""
    k = f.maker(f"villa{seed}")
    q = k.r
    with k.placed(at, yaw):
        k.block((w, h, d), (0, h / 2, 0), wall, .01, skip="-y-z")
        k.block((w + .3, .22, d + .3), (0, h, 0), "far:white", .01, skip="-z")
        if seed % 3 == 0:
            k.block((w * .5, 2.2, d * .6), (w * .15, h + 1.1, 0), wall, .01, skip="-y-z"), k.block((w * .5 + .3, .2, d * .6 + .3), (w * .15, h + 2.2, 0), "far:roof", .01, skip="-z")
        cloth = ("far:coral", "far:mint", "far:cream")[seed % 3]
        n = max(2, round(w / 1.9))
        for y in np.arange(h - 1.9, 1.2, -2.6):
            for i in range(n):
                x = -w / 2 + w / n * (i + .5)
                k.quad((x - .42, y, d / 2 + .02), (x + .42, y, d / 2 + .02), (x + .42, y + 1.3, d / 2 + .02), (x - .42, y + 1.3, d / 2 + .02), "pane")
                k.block((1.05, .10, .10), (x, y - .06, d / 2 + .04), "far:white", .0, skip="-z")
                if q.random() < .45:
                    k.quad((x - .55, y + .85, d / 2 + .55), (x + .55, y + .85, d / 2 + .55), (x + .55, y + 1.42, d / 2 + .02), (x - .55, y + 1.42, d / 2 + .02), cloth)


# ---------------------------------------------------------------- signs and pictures


def signs(f):
    def on(at, face, name, w, trim="brassy", deep=.022):
        k = f.maker(f"sign{name}{at}")
        h = w * prints.shape(name)
        with k.placed(at, FACE[face]):
            picture(k, name, w, h, deep)
            k.block((w, h, deep - .002), (0, 0, (deep - .002) / 2), "enamel:iron", .004, skip="-z+z")
            if trim:
                for y in (-1, 1):
                    k.block((w + .04, .025, .03), (0, y * h / 2, .015), trim, .006, skip="-z", grain="x")
                for x in (-1, 1):
                    k.block((.025, h, .03), (x * w / 2, 0, .015), trim, .006, skip="-z", grain="y")
    south, west, east = -10.0, -14.0, 13.5                               # The three house fronts round the pool.
    on((0, 2.80, south), "+z", "sea open", 1.9)
    on((-9.6, 2.74, south), "+z", "showers", 1.25), on((9.6, 2.74, south), "+z", "lockers", 1.25)
    on((west, 2.74, .2), "+x", "cabins", 1.2), on((-18.9, 1.75, 9.0), "+z", "sun deck", 1.3)
    on((east, 2.80, -4.6), "-x", "cafe", 1.15), on((east, 2.76, 5.4), "-x", "ice cream", 1.45), on((18.2, 2.74, 8.0), "+z", "ice cream", 1.4), on((15.95, 2.74, 8.0), "+z", "tea", 1.2)
    on((east, UP + 2.42, -2.9), "-x", "ballroom", 1.35)
    on((0, UP - .1, -4.9), "+z", "no diving", 1.25)
    on((10.4, 1.38, 14.14), "+z", "lifeguard", 1.3)
    on((-3.6, -.66, -6.5), "+z", "deep", .9), on((3.6, -.66, -6.5), "+z", "deep", .9), on((9.0, -.66, 2.6), "-x", "shallow", .9), on((-7.0, -.66, 5.0), "-z", "shallow", .8)
    on((2.1, -1.35, -6.5), "+z", "pumps", 1.0), on((-9.0, -1.25, -.95), "+x", "laundry", .9), on((18.4, -.95, -6.0), "+z", "cold", 1.4)
    on((0, 1.95, N + T), "+z", "tickets", 1.1)
    # The mosaics: divers on the bathers' side, fish on the guests'.
    for at, face, name in (((west, 1.46, -2.7), "+x", "diver"), ((west, 1.46, 3.5), "+x", "diver"), ((-4.62, 1.46, south), "+z", "diver"), ((4.62, 1.46, south), "+z", "fish"), ((east, 1.46, 3.55), "-x", "fish"),
                           ((W, 1.55, -13.8), "+x", "diver"), ((E, 1.55, -9.2), "-x", "fish"), ((-16.6, 1.5, N), "+z", "diver"), ((16.1, 1.6, N), "+z", "fish"), ((W, 1.5, 11.8), "+x", "diver"), ((E, 1.5, 11.6), "-x", "fish")):
        on(at, face, name, 1.12, "enamel:cream")
    on((18.1, UP + 1.72, -6.7), "+z", "sunrise", 2.9)
    on((19.7, 1.72, 6.7), "-x", "flavours", 1.05), on((14.0, 1.75, -6.7), "+z", "menu", .62, "oakwood")
    for at, face, name in (((-1.9, 1.75, N + T), "+z", "swim"), ((1.55, 1.75, N + T), "+z", "dance"), ((-3.7, 1.78, -12.9), "+x", "hours"), ((3.7, 1.75, -10.8), "-x", "rules"), ((-11.3, 1.5, south), "+z", "rules"),
                           ((11.35, 1.5, south), "+z", "dance"), ((east, 1.5, -6.4), "-x", "dance"), ((-14.3, 1.75, -3.0), "-x", "dive"), ((-14.3, 1.75, 3.6), "-x", "swim"), ((11.7, 1.75, -12.6), "-x", "dive"),
                           ((19.7, 1.75, -5.0), "-x", "dance"), ((13.8, UP + 1.75, -5.9), "+x", "swim"), ((-3.7, UP + 1.75, -11.4), "+x", "dive"), ((14.0, 1.6, 8.0), "+z", "swim")):
        on(at, face, name, .58, "oakwood")
