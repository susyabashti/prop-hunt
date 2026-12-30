"""The weather station of Frozen Layover, the camp beside the plane and what the crew has dug.

The station is after the wooden observatories on the summits of the Alps: tarred boards, white frames, red shutters, a heavy
roof of snow, and instruments that write the weather on rolls of paper.
"""
import math

import numpy as np

import parts as P
import town
from airliner import framed, printed, seat
from builder import CORNER, FACE, _middle, bounds_any, boxed_in
from glacier_land import cap, icicles, lumps, snow_heap, snow_strip
from house import Corners, bunting, hanging_shade, post, rug, turned, wall_shade, wooden_rail
from layover import CELLAR, CELLAR_DOWN, FL, HOLD, SLAB, STATION, STATION_UP, TOP, UP, T, river
from mesh import metres, rot_x, rot_y, rot_z
from pier import clad

TAU = 2 * math.pi
X0, Z0, X1, Z1 = STATION
INSIDE = (X0 + T, Z0 + T, X1 - T, Z1 - T)
CEILING = UP - SLAB
CELLAR_ROOM = (X0 + .4, 12.0, X1 - .3, Z1 - .3)
TRIM, SHUTTER = "white", "cherry"
ROOMS = [(*INSIDE, FL, CEILING, "barnwood:floor"), (*INSIDE, UP, TOP, "barnwood:floor"), (*CELLAR_ROOM, CELLAR, -SLAB, "barnwood:floor"), (-13.9, 13.3, -13.4, 15.3, CELLAR, -SLAB, "barnwood:floor"),
         (-13.4, 13.3, .95, 15.3, CELLAR, -SLAB, "trodden:tunnel"), (-.95, 12.4, .95, 14.0, CELLAR, -.1, "trodden:tunnel"), (-.95, 11.2, .95, 12.4, CELLAR, .35, "trodden:tunnel")]
WELL = (*CELLAR_DOWN, CELLAR, FL, "")                                       # The stairs down, through the floor.
NOT_WALLS = {"deck", "rail", "post", "canopy", "tent wall", "fire", "snow wall", "mast", "generator", "shelves", "coal", "instrument bench", "map table", "stove", "panel", "bunks", "desk", "instrument screen"}


def look(s, axis, sign, p):
    """The flat walls and floors of the station, its cellar and the tunnel."""
    part, kind = s.get("part"), s["look"]
    if part in NOT_WALLS:
        return None
    room = next((r for r in (*ROOMS, WELL) if r[0] - .02 < p[0] < r[2] + .02 and r[1] - .02 < p[2] < r[3] + .02 and r[4] - .12 < p[1] < r[5] + .12), None)
    if part == "step":
        return "barnwood:tar" if boxed_in(s, axis, sign) else None
    if part == "under ramp":
        return "snowblock:tunnel" if axis != 1 else None
    if part == "cellar rock":
        return ("barnwood:floor" if sign > 0 else "barnwood:tar") if room and axis == 1 else "masonry" if room else None
    if part == "tunnel":
        return ("trodden:tunnel" if axis == 1 and sign > 0 else "snowblock:tunnel") if room else None
    if axis == 1:
        if sign > 0:
            if room or X0 < p[0] < X1 and Z0 < p[2] < Z1 and abs(p[1] - UP) < .15:                # Also in the doorways.
                return "barnwood:floor"
            return None
        return "barnwood:pale" if room else "barnwood:tar"
    if kind == "timber:pale":
        return "barnwood:pale"
    if kind in ("timber:tar", "wood:floor", "snow"):
        return "barnwood:pale" if room else "barnwood:tar"
    return None


def indoors(cell):
    p = _middle(cell)
    return any(r[0] < p[0] < r[2] and r[1] < p[2] < r[3] and r[4] - .1 < p[1] < r[5] + .1 for r in ROOMS)


# ---------------------------------------------------------------- walls, windows and the roof


def trimmings(f):
    k = f.maker("corners")
    for sx, x in ((-1, X0), (1, X1)):
        for sz, z in ((-1, Z0), (1, Z1)):
            with k.placed((x, 0, z), CORNER[sx, sz]):
                k.block((.20, TOP, .20), (-.07, TOP / 2, -.07), TRIM, .014, grain="y", skip="-y")
    outer = lambda c: c[7] == "barnwood:tar" and not indoors(c) and _middle(c)[1] > -.1
    clad(f, "foot", outer, 0, .22, "stone", .06)
    clad(f, "storey", outer, UP - .20, UP + .02, TRIM, .05, over=.04)
    clad(f, "eaves", outer, TOP - .06, TOP + .16, TRIM, .06, over=.05)
    pale = lambda c: c[7] == "barnwood:pale" and indoors(c)
    for floor in (FL, UP):
        clad(f, "skirting", pale, floor, floor + .16, "hewn", .03)
        clad(f, "wall rail", pale, floor + .98, floor + 1.06, "hewn", .03)


def wishes(o, sign, outside):
    """What each opening gets. Those of the plane are drawn with its skin."""
    if o["area"] not in ("Weather station", "Observer's loft"):
        return dict(draw=lambda *_: None)
    if o["kind"] == "window":
        return dict(draw=lambda k, w, h, t, *_: window(k, w, h, t))
    if not outside:
        return dict(draw=lambda k, w, h, t, *_: town.frame(k, w, h, t, "hewn"))
    side = 1 if int(o["along"] * 10) % 2 else -1
    return dict(draw=lambda k, w, h, t, *_: doorway(k, w, h, t, side, o["floor"] == "ground"))


def window(k, w, h, t):
    town.casement(k, w, h, t, TRIM, SHUTTER)
    snow_strip(k, (-w / 2 - .18, .035, .06), (w / 2 + .18, .035, .06), .13, .07)
    snow_strip(k, (-w / 2 - .22, h + .205, .05), (w / 2 + .22, h + .205, .05), .14, .09)


def doorway(k, w, h, t, side, low):
    town.frame(k, w, h, t, TRIM)
    up = .22 if low else .02
    with k.placed((side * (w / 2 + .15), up, .055), scale=(side, 1, 1)):
        town.leaf(k, w - .08, h - up - .06, SHUTTER)
    snow_strip(k, (-w / 2 - .22, h + .205, .05), (w / 2 + .22, h + .205, .05), .14, .10)
    icicles(k, (-w / 2 - .2, h + .165, .085), (w / 2 + .2, h + .165, .085), .16, .11)


def roof(f):
    """Boards under half a metre of snow that hangs over the eaves, with a row of icicles."""
    for d in f.layout.drawn:
        if d["shape"] != "gable":
            continue
        (long, rise, span), (x, y, z) = d["size"], d["at"]
        k = f.maker("station roof")
        with k.placed((x, y, z)):
            half, over = span / 2, .16
            e = long / 2 + over
            # The snow, from one eave over the ridge to the other.
            line = [(half - .06, -.03), (half + over, .0), (half + over + .10, .16), (half + over - .02, .36)]
            line += [(half * q, rise * (1 - q) + .42 + .05 * math.sin(q * 9)) for q in np.linspace(.92, .10, 8)] + [(0, rise + .47)]
            line = np.array(line + [(-a, b) for a, b in line[-2::-1]])
            n = 22
            u = np.linspace(-e, e, n + 1)
            G = np.stack([np.broadcast_to(u[:, None], (n + 1, len(line))), np.broadcast_to(line[:, 1], (n + 1, len(line))), np.broadcast_to(line[:, 0], (n + 1, len(line)))], -1).astype("f8")
            soft = lumps(G * (1, 1, 1), 1.5, 5, 2)
            deep = np.clip((np.arange(len(line)) - .5) / 2, 0, 1) * np.clip((len(line) - 1.5 - np.arange(len(line))) / 2, 0, 1)
            G[..., 1] += soft * .07 * deep
            G[..., 2] += soft * .05 * np.sign(G[..., 2]) * deep
            low = 1 - .30 * np.exp(-((e - np.abs(u)) / .16) ** 2)                        # Rounded at both ends.
            base = rise * (1 - np.abs(line[:, 0]) / half)
            G[..., 1] = base + (G[..., 1] - base) * low[:, None]
            arc = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
            uv = np.stack([np.broadcast_to(u[:, None], (n + 1, len(line))), np.broadcast_to(arc, (n + 1, len(line)))], -1) / metres("snow")
            mid = len(line) // 2
            k.grid(G, "snow", uv, flip=np.cross(G[4, mid + 1] - G[4, mid], G[5, mid] - G[4, mid])[1] < 0)
            for s, row in ((-1, G[0]), (1, G[-1])):                                      # The cut end of the snow.
                under = np.stack([row[:, 0], np.minimum(row[:, 1], base - .02), row[:, 2]], 1)
                S = np.stack([row, under])
                k.grid(S, "snow", S[..., [2, 1]] / metres("snow"), flip=np.cross(S[0, mid + 1] - S[0, mid], S[1, mid] - S[0, mid])[0] * s < 0)
            pitch = math.degrees(math.atan2(rise, half))
            slope = math.hypot(half, rise)
            for q in (-1, 1):
                k.quad((-e, -.05, q * (half + .1)), (e, -.05, q * (half + .1)), (e, rise - .05, 0), (-e, rise - .05, 0), "barnwood:tar", normal=(0, -1, -q * .1))
                k.block((e * 2, .16, .05), (0, -.06, q * (half + .11)), TRIM, .012, grain="x")
                icicles(k, (-e, -.12, q * (half + .16)), (e, -.12, q * (half + .16)), .62, .15)
                for a in np.linspace(-e + .3, e - .3, 12):
                    k.block((.09, .14, .5), (a, -.10, q * (half - .14)), "tar", .012, rot_x(q * pitch), grain="z")
            for s in (-1, 1):                                                           # The boarded ends, with a window under the ridge.
                g, w2 = s * (long / 2 - .394), half - .4  # Just outside the wall below.
                c = np.array([(g, -.42, s * w2), (g, -.42, -s * w2), (g, rise * .4 / half - .05, -s * w2), (g, rise - .05, 0), (g, rise * .4 / half - .05, s * w2)])
                size = metres("barnwood:tar")
                k.face(c, "barnwood:tar", uv=np.stack([-c[:, 2] * s / size, 1 - c[:, 1] / size], 1), normal=(s, 0, 0))
                for q in (-1, 1):
                    k.beam((s * (e - .03), -.10, q * (half + .08)), (s * (e - .03), rise - .02, 0), .05, .22, TRIM, .012)
                with k.placed((g, rise * .40, 0), 90 * s):
                    k.lathe([(.30, 0), (0, 0)], "pane", (0, 0, .012), 20, rot_x(90))
                    a = np.linspace(0, TAU, 21)
                    k.tube(np.stack([np.cos(a) * .32, np.sin(a) * .32, 0 * a + .02], 1), .04, TRIM, 6)
                    k.beam((-.3, 0, .02), (.3, 0, .02), .03, .03, TRIM, .005)
                    k.beam((0, -.3, .02), (0, .3, .02), .03, .03, TRIM, .005)
    k = f.maker("on the roof")
    with k.placed((-14.4, TOP, 11.2)):                                                  # The stove's pipe, with a hat.
        k.lathe([(.13, 0), (.13, 3.5), (.15, 3.52), (.15, 3.58), (.13, 3.6), (.13, 3.72)], "iron", sides=14)
        k.lathe([(0, 3.86), (.27, 3.80), (.26, 3.84), (0, 3.98)], "iron", sides=14)
        for a in (0, 120, 240):
            k.beam((math.cos(math.radians(a)) * .12, 3.66, math.sin(math.radians(a)) * .12), (math.cos(math.radians(a)) * .16, 3.86, math.sin(math.radians(a)) * .16), .02, .02, "iron", .003)
        cap(k, .44, .44, 3.86, .12)
    top = TOP + .4 + 2.3 + .45
    with k.placed((-22.2, top - .1, 13.75)):                                            # Four cups that turn in the wind, and a vane.
        k.tube([(0, -.2, 0), (0, 1.5, 0)], .028, "iron", 8, caps=True)
        with k.turning(3.2, (0, 1.5, 0)) if hasattr(k, "turning") else k.placed((0, 1.5, 0)):
            for a in range(4):
                with k.placed((0, 0, 0), a * 90):
                    k.tube([(0, 0, 0), (.30, 0, 0)], .010, "iron", 5)
                    k.lathe([(0, .058), (.045, .045), (.068, 0), (.075, 0), (.05, .055), (0, .07)], "cherry", (.33, 0, 0), 12, rot_x(90))
    with k.placed((-18.6, top - .1, 13.75)):
        k.tube([(0, -.2, 0), (0, 1.3, 0)], .024, "iron", 8, caps=True)
        with k.placed((0, 1.15, 0), 35):
            k.tube([(-.45, 0, 0), (.48, 0, 0)], .014, "iron", 6)
            k.face([(-.45, .02, 0), (-.72, .17, 0), (-.66, 0, 0), (-.72, -.17, 0), (-.45, -.02, 0)], "sun")
            k.face([(-.45, -.02, 0), (-.72, -.17, 0), (-.66, 0, 0), (-.72, .17, 0), (-.45, .02, 0)], "sun")
            k.lathe([(0, -.01), (.045, 0), (0, .13)], "sun", (.46, 0, 0), 8, rot_z(-90))


def timbers(f):
    f.beams(INSIDE, CEILING, "z", 1.25, (.14, .17), "hewn", (STATION_UP,))
    f.beams(INSIDE, TOP, "z", 1.5, (.16, .19), "hewn")
    f.beams(CELLAR_ROOM, -SLAB, "z", 1.4, (.18, .20), "tar", (CELLAR_DOWN,))
    k = f.maker("tunnel props")
    for x in np.arange(-12.6, -1.4, 2.3):                                               # Cabin panels and cases hold up the snow.
        with k.placed((x, CELLAR, 14.3), 90):
            for s in (-1, 1):
                k.block((.13, 2.32, .15), (s * .95, 1.16, 0), ("driftwood", "hewn")[k.r.integers(0, 2)], .02, rot_z(s * 1.2), skip="-y", grain="y", wonk=.04)
            k.block((2.0, .14, .17), (0, 2.37, 0), "driftwood", .02, grain="x", wonk=.03)
    t = np.linspace(0, 1, 40)
    k.tube(np.stack([-13.2 + 12.2 * t, -.52 - .09 * np.abs(np.sin(t * math.pi * 5.3)), 0 * t + 13.42], 1), .009, "black", 5)


def steps(f):
    """Wooden flights. Those of the plane are made of metal, in airliner.py."""
    every = f.solids
    f.solids = [s for s in every if s.get("part") != "step" or s["look"] == "wood"]
    f.steps(lambda s: ("honey", "hewn") if f.room_at((s["at"][0], s["at"][1] + s["size"][1] + .05, s["at"][2])) else ("driftwood", "tar"))
    f.solids = every
    k = f.maker("snow on the steps")
    for s in every:                                                                     # Trodden in the middle, a little snow left at the sides.
        if s.get("part") == "step" and s["look"] == "wood" and s["at"][1] > -.5 and not f.room_at((s["at"][0], s["at"][1] + s["size"][1] + .05, s["at"][2])):
            (w, h, d), (x, y, z) = s["size"], s["at"]
            for e in (-1, 1):
                if s["down"][1] == "x":
                    snow_strip(k, (x - w / 2, y + h, z + e * (d / 2 - .09)), (x + w / 2, y + h, z + e * (d / 2 - .09)), .18, .05)
                else:
                    snow_strip(k, (x + e * (w / 2 - .09), y + h, z - d / 2), (x + e * (w / 2 - .09), y + h, z + d / 2), .18, .05)
    k = f.maker("way down to the tunnel")
    for s in f.solids:
        if s.get("part") == "ramp" and s["look"] == "snow:path":
            w, t, long = s["size"]
            with k.placed(s["at"], turn=turned(s)):
                k.quad((-w / 2, t, long / 2), (w / 2, t, long / 2), (w / 2, t, -long / 2), (-w / 2, t, -long / 2), "trodden:tunnel", normal=(0, 1, 0))
                for z in np.arange(-long / 2 + .25, long / 2, .42):
                    k.block((1.5, .04, .13), (0, t + .008, z), ("driftwood", "grey")[k.r.integers(0, 2)], .008, wonk=.04, grain="x")


def rails(f):
    corners = Corners()
    for i, s in enumerate(s for s in f.solids if s.get("part") == "rail"):
        k = f.maker(f"rail{i}")
        w, h, d = s["size"]
        lo, hi = bounds_any(s)
        a, b = ((lo[0], lo[1], (lo[2] + hi[2]) / 2), (hi[0], lo[1], (lo[2] + hi[2]) / 2)) if w > d else (((lo[0] + hi[0]) / 2, lo[1], lo[2]), ((lo[0] + hi[0]) / 2, lo[1], hi[2]))
        if s["look"] == "brass":
            a, b = np.array(a), np.array(b)
            up = np.array([0, 1., 0])
            k.tube([a + up * (h - .02), b + up * (h - .02)], .024, "gold", 9, caps=True)
            k.tube([a + up * .5, b + up * .5], .014, "gold", 7)
            n = max(1, round(np.linalg.norm(b - a) / .9))
            for j in range(n + 1):
                p = a + (b - a) * j / n
                k.lathe([(.05, 0), (.05, .015), (.018, .03), (.018, h - .03)], "gold", p, 10)
            continue
        wooden_rail(k, a, b, h, corners, "red", TRIM)
        snow_strip(k, np.array(a) + (0, h, 0), np.array(b) + (0, h, 0), .11, .07)


def lamps(f):
    """Enamel lamps in the station and the tunnel, lanterns in the caves and the tent, milk glass in the hold."""
    every = f.layout.lamps
    f.layout.lamps = [l for l in every if l["at"][0] < X1 and l["at"][2] > Z0 or l["at"][0] < -1 and l["at"][1] < 0 and l["at"][2] > 13]
    f.lamps(kinds=lambda at: (wall_shade, hanging_shade))
    f.layout.lamps = every
    roofs = {name[:-8]: t for name, t, ceiling in f.layout.grounds if ceiling}
    for i, l in enumerate(every):
        x, y, z = l["at"]
        k = f.maker(f"lantern{i}")
        above = None
        for name, x0, z0, x1, z1 in (("grotto", 19, -10, 27, 3), ("shelter", 13, 10, 24, 21)):
            if l["colour"] in ("#ffd6a0", "#ffbe78") and x0 < x < x1 and z0 < z < z1:
                above = roofs[name].at(x, z) - y
        if l["colour"] == "#ffbe78" and abs(x - 10) < .1:
            above = .48
        if above is not None:
            with k.placed((x, y, z)):
                P.hanging_lantern(k, max(.34, above))
        if abs(x) < .1 and abs(y - .55) < .01:
            with k.placed((x, .945, z)):
                k.lathe([(0, -.10), (.10, -.085), (.15, -.04), (.16, 0)], "glow", sides=18)
                k.lathe([(.158, -.02), (.19, -.03), (.20, 0)], "gold", sides=18)


# ---------------------------------------------------------------- furniture: the origin is the middle of its foot, its front at +Z


def rolls(k, w, h, d):
    """Forty years of weather, on paper."""
    r, y = .075, .075
    while y + r < h:
        for x in np.arange(-w / 2 + r + .02, w / 2 - r, r * 2.06):
            if k.r.random() < .9:
                long = d * k.r.uniform(.78, .95)
                k.lathe([(r * .96, 0), (r * .96, long - .02), (r * .9, long - .004), (.02, long - .01), (.018, long), (0, long)], ("linen", "paper", "linen", "dial")[k.r.integers(0, 4)], (x, y - .006, -d / 2), 9, rot_x(90))
        y += r * 1.95


def shelves(k, w, h, d, s):
    P.shelves(k, w, h, d, rolls, "hewn")


def coal(k, w, h, d, s):
    """A bin of boards, filled to the brim."""
    from glacier_land import lump
    e = h * .62
    for yaw, a, b in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
        with k.placed((0, 0, 0), yaw):
            with k.placed((0, 0, b / 2 - .05)):
                P.boards(k, a, e, max(2, round(e / .2)), "tar", upright=False)
                for x in (-a / 2 + .06, a / 2 - .06):
                    k.block((.10, e + .05, .05), (x, e / 2, .035), "hewn", .01, skip="-z-y", grain="y")
    lump(k, (0, e * .5, 0), (w * .51, h - e * .5, d * .51), "gneiss:coal", 7, 22, 11, .13, .5)
    for _ in range(26):
        x, z = k.r.uniform(-w * .4, w * .4), k.r.uniform(-d * .38, d * .38)
        top = e * .5 + (h - e * .5) * (1 - (abs(x) / w * 1.7) ** 3 - (abs(z) / d * 1.7) ** 3) ** .5 - .05
        lump(k, (x, top, z), k.r.uniform(.05, .10, 3), "gneiss:coal", k.r.integers(99), 6, 4, .22, .6)


def bench_body(k, w, h, d, top="honey", body="barnwood:pale"):
    P.counter(k, w, h, d, "hewn", top)


def barograph(k):
    """A drum of paper under glass, and the pen that writes on it. Fixed to the bench."""
    k.block((.46, .05, .26), (0, .025, 0), "timber", .012, grain="x")
    k.lathe([(.068, 0), (.068, .16), (0, .16)], "paper", (-.08, .06, 0), 18)
    k.lathe([(.072, 0), (.072, .012)], "brass", (-.08, .055, 0), 18)
    k.lathe([(.072, 0), (.072, .012), (0, .014)], "brass", (-.08, .215, 0), 18)
    for i in range(5):
        k.lathe([(0, 0), (.035, .004), (.028, .012), (.035, .02), (0, .024)], "brass", (.13, .055 + i * .021, 0), 12)
    k.beam((.13, .17, .02), (-.02, .13, .072), .008, .006, "black", .001)
    for x, z in ((-.21, -.11), (.21, -.11), (-.21, .11), (.21, .11)):
        k.block((.014, .22, .014), (x, .16, z), "brass", .002)
    k.block((.44, .014, .24), (0, .275, 0), "timber", .004)
    for a, b in (((-.21, .11), (.21, .11)), ((.21, .11), (.21, -.11)), ((.21, -.11), (-.21, -.11)), ((-.21, -.11), (-.21, .11))):
        k.quad((a[0], .05, a[1]), (b[0], .05, b[1]), (b[0], .27, b[1]), (a[0], .27, a[1]), "clear")


def instrument_bench(k, w, h, d, s):
    bench_body(k, w, h, d)
    for x in (-w * .33, w * .02):
        with k.placed((x, h, -.10)):
            barograph(k)
    with k.placed((w * .34, h, -.12)):                                                  # A seismograph: a weight on an arm, and a wide drum.
        k.block((.62, .05, .40), (0, .025, 0), "black", .010)
        k.lathe([(.11, -.24), (.11, .24)], "paper", (0, .18, .04), 20, rot_z(90))
        for x in (-.25, .25):
            k.lathe([(0, 0), (.118, 0), (.118, .014), (0, .014)], "brass", (x, .18, .04), 20, rot_z(90))
            k.block((.03, .20, .10), (x * 1.08, .12, .04), "black", .006)
        k.tube([(0, .05, -.14), (0, .42, -.14), (0, .42, .02), (.05, .30, .05)], .009, "brass", 6)
    with k.placed((-w * .15, h + .004, .18), turn=rot_x(-90)):
        printed(k, "roll", .62, .133, .002)


def map_table(k, w, h, d, s):
    bench_body(k, w, h, d, "honey")
    with k.placed((0, h + .004, 0), turn=rot_x(-90)):
        printed(k, "weather_map", w * .72, w * .72 * .62, .003)
    k.block((.5, .008, .04), (.30, h + .012, .28), "sun", .002, rot_y(14), grain="x")
    for x, z in ((-w * .36, -.24), (w * .36, -.25), (-w * .36, .25)):
        k.lathe([(.022, 0), (.022, .018), (.010, .03), (0, .034)], "brass", (x, h + .004, z), 10)


def stove(k, w, h, d, s):
    """A tiled stove with an iron door. It fills its corner, and its pipe goes up through both floors."""
    k.block((w, .16, d), (0, .08, 0), "stone", .03, skip="-y")
    k.block((w - .06, h - .30, d - .06), (0, .16 + (h - .30) / 2, 0), "leaf", .03)
    n, m = max(3, round(w / .22)), max(3, round((h - .3) / .22))
    for yaw, a, b in ((0, w, d), (90, d, w), (270, d, w)):
        with k.placed((0, 0, 0), yaw):
            for i in range(n):
                for j in range(m):
                    x, y = -a / 2 + .03 + (a - .06) * (i + .5) / n, .16 + (h - .30) * (j + .5) / m
                    if yaw == 0 and abs(x) < .27 and y < .72:
                        continue
                    k.block(((a - .06) / n - .012, (h - .30) / m - .012, .03), (x, y, b / 2 - .018), "enamel:leaf", .012, skip="-z")
    k.block((w, .10, d), (0, h - .09, 0), "enamel:leaf", .03, grain="x")
    k.block((w - .10, .05, d - .10), (0, h - .02, 0), "iron", .012)
    with k.placed((0, .44, d / 2 - .01)):
        k.block((.50, .50, .05), (0, 0, .0), "iron", .012, skip="-z")
        k.quad((-.17, -.12, .028), (.17, -.12, .028), (.17, .10, .028), (-.17, .10, .028), "ember")
        k.quad((-.13, -.12, .030), (.13, -.12, .030), (.09, .0, .030), (-.09, .0, .030), "flame")
        for x in np.linspace(-.15, .15, 6):
            k.block((.018, .24, .02), (x, -.01, .036), "iron", .004, grain="y")
        for y in (-.15, .13):
            k.block((.42, .03, .03), (0, y, .036), "iron", .005, grain="x")
        k.lathe([(0, 0), (.012, 0), (.012, .04), (.024, .05), (.02, .07), (0, .075)], "brass", (.20, .0, .02), 10, rot_x(90))
    up = CEILING - FL
    k.lathe([(.13, h - .02), (.13, h + .04), (.105, h + .05), (.105, up - .12), (.15, up - .11), (.15, up)], "iron", (0, 0, -.12), 16)
    k.lathe([(.11, up * .7), (.12, up * .7 + .01), (.12, up * .7 + .05), (.11, up * .7 + .06)], "iron", (0, 0, -.12), 16)


def bunks(k, w, h, d, s):
    """A box bed: a curtain below, and above it a bed that somebody has made very neatly."""
    lie = h - .34
    for x in (-w / 2 + .04, w / 2 - .04):
        k.block((.08, h, d), (x, h / 2, 0), "hewn", .015, skip="-y", grain="y")
    k.block((w - .1, .10, d), (0, lie - .05, 0), "honey", .012, grain="x")
    k.block((w - .1, .16, .04), (0, lie + .05, d / 2 - .02), "honey", .010, grain="x")
    k.block((w - .1, .12, d - .1), (0, .06, 0), "hewn", .012, skip="-y", grain="x")
    x = np.linspace(-w / 2 + .09, w / 2 - .09, 46)
    y = np.linspace(lie - .11, .10, 4)
    X, Y = np.meshgrid(x, y)
    G = np.stack([X, Y, d / 2 - .05 + .022 * np.sin(X * 38) * (1.1 - .3 * Y)], -1)
    P._cloth(k, G[::-1], "red", w, lie, both=False)
    k.tube([(-w / 2 + .06, lie - .12, d / 2 - .04), (w / 2 - .06, lie - .12, d / 2 - .04)], .010, "brass", 6)
    k.block((w - .18, .14, d - .10), (0, lie + .07, -.02), "linen", .05, grain="x")
    k.block((.44, .12, d * .62), (-w / 2 + .36, lie + .19, -.02), "linen", .055, rot_z(7), grain="z")
    k.block((w * .60, .07, d - .07), (w * .16, lie + .155, -.02), "weave:navy", .03, grain="x")
    k.block((.16, .085, d - .06), (-w * .10, lie + .16, -.02), "weave:sun", .03, grain="z")


def desk(k, w, h, d, s):
    bench_body(k, w, h, d)
    with k.placed((-.12, h + .004, .06), turn=rot_x(-90)):
        printed(k, "roll", .70, .15, .003)
    with k.placed((w * .30, h, -.20)):                                                  # A lamp to read by, and pens.
        k.lathe([(0, 0), (.075, 0), (.07, .015), (.012, .025), (.012, .26)], "brass", sides=14)
        k.lathe([(.13, .24), (.055, .36), (.02, .37)], "enamel:leaf", sides=16)
        k.lathe([(0, .25), (.10, .25)], "glow", sides=14)


def panel(k, w, h, d, s):
    P.panel(k, w, h, d, "hewn")


def screen(k, w, h, d, s):
    """The white box with louvres that every weather station has. The thermometers inside stay in the shade."""
    k.block((w - .12, h - .24, d - .12), (0, h / 2 - .02, 0), "driftwood", .01, skip="-y")
    for x in (-w / 2 + .05, w / 2 - .05):
        for z in (-d / 2 + .05, d / 2 - .05):
            k.block((.09, h - .08, .09), (x, (h - .08) / 2, z), "white", .012, skip="-y", grain="y")
    for yaw, a, b in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
        with k.placed((0, 0, 0), yaw):
            for y in (.05, h - .14):
                k.block((a - .1, .10, .05), (0, y, b / 2 - .04), "white", .010, grain="x")
            for y in np.arange(.14, h - .20, .075):
                k.block((a - .16, .075, .012), (0, y, b / 2 - .045), "white", .003, rot_x(38), grain="x")
    k.block((w + .10, .06, d + .10), (0, h - .05, 0), "white", .02, grain="x")
    cap(k, w + .06, d + .06, h - .02, .16)
    with k.placed((0, h * .55, d / 2 + .0)):
        printed(k, "scale", .16, .23, .012)
        k.block((.20, .27, .014), (0, 0, .003), "red", .004)


def deck_post(k, w, h, d, s):
    if h > 2.7 and s["area"] == "Camp":
        k.lathe([(w * .36, 0), (w * .30, h * .5), (w * .30, h + .22), (0, h + .24)], "driftwood", sides=9, wobble=.05)
        return
    post(k, w, h, d, s, "tar", "tar")


# ---------------------------------------------------------------- the camp


def silk(k, w, h, d, s):
    """Parachute silk over ropes: panels of orange and white that hang a little between the poles."""
    n, m = round(w / .16), round(d / .16)
    x, z = np.linspace(-w / 2 - .12, w / 2 + .12, n + 1), np.linspace(-d / 2 - .12, d / 2 + .12, m + 1)
    X, Z = np.meshgrid(x, z)
    u, v = np.abs(X) / (w / 2), np.abs(Z) / (d / 2)
    Y = h + .02 + .26 * (1 - np.clip(u, 0, 1) ** 2) * (1 - np.clip(v, 0, 1) ** 2) + .025 * np.sin(X * 5 + Z * 2) - np.clip(np.maximum(u, v) - .98, 0, 1) * 1.6
    stripes = 7
    at = np.round(np.linspace(0, n, stripes + 1)).astype(int)
    for i, (a, b) in enumerate(zip(at, at[1:])):
        G = np.stack([X, Y, Z], -1)[:, a:b + 1][::-1]
        P.two_sided(k, G, "canvas:silk" if i % 2 == 0 else "canvas", G[..., [0, 2]] / metres("canvas"), .010)
    for e in (-1, 1):
        k.tube([(-w / 2 - .1, h - .02, e * (d / 2 + .1)), (w / 2 + .1, h - .02, e * (d / 2 + .1))], .013, "driftwood", 6)
    cap(k, w * .34, d * .26, h + .24, .09)


def silk_wall(k, w, h, d, s):
    x, y = np.linspace(-w / 2, w / 2, round(w / .10) + 1), np.linspace(h, .0, 8)
    X, Y = np.meshgrid(x, y)
    G = np.stack([X, Y, .035 * np.sin(X * 7.5) * (1.2 - Y / h) + .02 * np.sin(X * 17 + 1)], -1)
    n = len(x) - 1
    at = np.round(np.linspace(0, n, max(3, round(w / .75)) + 1)).astype(int)
    for i, (a, b) in enumerate(zip(at, at[1:])):
        g = G[:, a:b + 1][::-1]
        P.two_sided(k, g, "canvas:silk" if i % 2 == 0 else "canvas", g[..., [0, 1]] / metres("canvas"), .014)
    snow_strip(k, (-w / 2, .06, .10), (w / 2, .06, .10), .34, .24)
    snow_strip(k, (-w / 2, .06, -.10), (w / 2, .06, -.10), .34, .24)


def fire(k, w, h, d, s):
    """A ring of stones, half-burnt logs and flames."""
    from glacier_land import lump
    r = w / 2
    for i in range(11):
        a = TAU * i / 11
        lump(k, (math.cos(a) * (r - .12), h - .36, math.sin(a) * (r - .12)), (.19, .30 + k.r.uniform(-.03, .06), .17), "gneiss", i, 9, 6, .16, .6)
    k.lathe([(r - .12, -.08), (r - .15, .0), (0, .02)], "soot", (0, h - .20, 0), 18)
    k.lathe([(r * .55, -.02), (r * .45, .02), (0, .055)], "ember", (0, h - .20, 0), 14, wobble=.2)
    for i in range(6):
        a = TAU * i / 6 + .3
        k.beam((math.cos(a) * r * .72, h - .14, math.sin(a) * r * .72), (math.cos(a) * .05, h + .26, math.sin(a) * .05), .09, .09, "soot" if i % 2 else "bark", .03)
    for i in range(9):
        a, q = k.r.uniform(0, TAU), k.r.uniform(0, r * .34)
        e = k.r.uniform(.5, 1.0) * (1 - q / r)
        k.lathe([(0, 0), (.07, .08), (.085, .18), (.05, .36), (.018, .52), (0, .62)], "flame", (math.cos(a) * q, h - .16, math.sin(a) * q), 7, np.diag([1, e, 1]) @ rot_z(k.r.uniform(-7, 7)))
    # A tripod with the soup.
    top = (0, h + 1.02, 0)
    for i in range(3):
        a = TAU * i / 3 + .9
        k.tube([(math.cos(a) * r * .92, h - .25, math.sin(a) * r * .92), top, (-math.cos(a) * .06, h + 1.14, -math.sin(a) * .06)], .018, "driftwood", 6, caps=True)


def snow_wall(k, w, h, d, s):
    """Cut blocks in courses, as for a snow house."""
    rows = max(2, round(h / .42))
    for j in range(rows):
        n = max(1, round(w / .62))
        shift = .5 if j % 2 else 0
        edges = np.clip([(-w / 2) + w * (i + shift - .5 * (j % 2 > 0) * (i == 0)) / n for i in range(n + 1 + (j % 2))], -w / 2, w / 2)
        for a, b in zip(edges, edges[1:]):
            if b - a > .08:
                k.block((b - a - .008, h / rows - .006, d * k.r.uniform(.96, 1.02)), ((a + b) / 2, h / rows * (j + .5), k.r.uniform(-.01, .01)), "snowblock", .035, wonk=.03)
    cap(k, w * .98, d * .92, h - .02, .09)
    snow_strip(k, (-w / 2, .12, d / 2), (w / 2, .12, d / 2), .34, .20)
    snow_strip(k, (-w / 2, .12, -d / 2), (w / 2, .12, -d / 2), .34, .20)


def generator(k, w, h, d, s):
    """The station's own power: an engine in a red case, with its tank on top."""
    k.block((w - .04, .14, d - .04), (0, .07, 0), "iron", .02, skip="-y")
    k.block((w - .10, h - .42, d - .10), (0, .14 + (h - .42) / 2, 0), "enamel:red", .035)
    k.block((w - .04, .07, d - .04), (0, h - .28, 0), "enamel:red", .02)
    for yaw, a, b in ((0, w, d), (180, w, d)):
        with k.placed((0, 0, 0), yaw):
            for y in np.arange(.34, h - .50, .075):
                k.block((a * .46, .045, .03), (-a * .18, y, b / 2 - .04), "iron", .008, rot_x(28), grain="x")
            with k.placed((a * .28, h * .48, b / 2 - .05)):
                k.block((.30, .40, .03), (0, 0, .006), "black", .010, skip="-z")
                for q in (-.09, .09):
                    k.lathe([(.058, 0), (0, 0)], "dial", (0, q, .024), 16, rot_x(90))
                    k.lathe([(.058, 0), (.07, .004), (.07, .014), (.06, .016)], "brass", (0, q, .018), 16, rot_x(90))
                    k.beam((0, q, .026), (.03, q + .03, .026), .006, .003, "red", .001)
    k.lathe([(0, -w * .36), (.13, -w * .35), (.15, -w * .32), (.15, w * .32), (.13, w * .35), (0, w * .36)], "enamel:sun", (0, h - .14, -.08), 18, rot_z(90) @ np.diag([1, 1, 1.]))
    k.tube([(w * .40, h - .3, -d * .28), (w * .40, h + .32, -d * .28), (w * .46, h + .46, -d * .28)], .038, "iron", 9)
    cap(k, w * .5, d * .3, h + .0, .08)


def mast(f):
    """A lattice of iron, red and white, with a lamp at its top and guy ropes."""
    legs = [s for s in f.solids if s.get("part") == "mast"]
    k = f.maker("mast")
    feet = [np.array([s["at"][0], s["at"][1], s["at"][2]], "f8") for s in legs]
    low, high = max(p[1] for p in feet), min(s["at"][1] + s["size"][1] for s in legs)
    n = 9
    at = lambda i, y: np.array([feet[i][0], y, feet[i][2]])
    for j in range(n):
        a, b = low + (high - low) * j / n, low + (high - low) * (j + 1) / n
        mat = "enamel:red" if j % 2 == 0 else "white"
        for i in range(3):
            foot = feet[i][1] if j == 0 else a
            k.block((.13, b - foot, .13), (feet[i][0], (foot + b) / 2, feet[i][2]), mat, .02, grain="y")
            o = (i + 1) % 3
            k.beam(at(i, b), at(o, b), .06, .06, mat, .008)
            k.beam(at(i, a), at(o, b), .045, .045, mat, .006, up=(0, 1, .01))
            k.beam(at(o, a), at(i, b), .045, .045, mat, .006, up=(0, 1, .01))
    mid = sum(feet) / 3
    top = np.array([mid[0], high, mid[2]])
    k.tube([top - (0, .3, 0), top + (0, 2.2, 0)], .035, "white", 8, caps=True)
    for y in (.5, 1.1, 1.7):
        k.tube([top + (-.55 + y * .15, y, 0), top + (.55 - y * .15, y, 0)], .014, "iron", 6, caps=True)
    k.lathe([(0, 0), (.06, 0), (.095, .03), (.095, .16), (.07, .24), (0, .26)], "glow:red", top + (0, 2.2, 0), 14)
    k.lathe([(.11, 0), (.12, .02), (.11, .04), (0, .04)], "iron", top + (0, 2.17, 0), 12)
    ground = f.layout.land.at
    for a in (100, 215, 335):
        x, z = mid[0] + 5.2 * math.cos(math.radians(a)), mid[2] + 2.9 * math.sin(math.radians(a))
        x, z = min(26, max(-26, x)), min(21.2, max(-21, z))
        k.tube([top - (0, .2, 0), (x, ground(x, z) - .05, z)], .011, "iron", 5)
        k.block((.10, .34, .10), (x, ground(x, z) + .08, z), "driftwood", .015, grain="y")
    t = np.linspace(0, 1, 18)[:, None]                                                 # The wire to the station.
    a, b = top + (0, 1.1, 0), np.array([X1 - .3, TOP + 1.2, Z1 - 1.8])
    k.tube(a + (b - a) * t - (0, 1, 0) * (1.6 * t * (1 - t)), .009, "black", 5)


def slide(f):
    """Snow that came down from the ledge and lies on the plane's nose, as wide as the roof and flat to walk on."""
    k = f.maker("snow slide")
    for s in f.solids:
        if s.get("part") != "snow slide":
            continue
        w, h, d = s["size"]
        x, y, z = s["at"]
        n = 20
        u = np.linspace(-1, 1, 23)
        rows = []
        for v in np.linspace(-1, 1, n + 1):
            wide = w / 2 + .10 + .16 * math.sin(v * 5.1) + .10 * math.sin(v * 11 + 1)
            high = h + .015 if v < .86 else h + .015 - (v - .86) * 1.4
            e = np.abs(u)
            side = np.clip((e - .80) / .20, 0, 1)
            rows.append(np.stack([np.sign(u) * (np.minimum(e, .80) / .80 * (wide - .12) + np.sin(side * math.pi / 2) * .20), high - (1 - np.cos(side * math.pi / 2)) * .62 + .015 * np.sin(u * 7 + v * 9) * (1 - side), np.full(23, v * d / 2 + .08)], 1))
        G = np.array(rows) + (x, y, z)
        over = np.concatenate([np.zeros((n + 1, 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), 1)], 1)   # Along the snow, also where it hangs down.
        uv = np.stack([over - over[:, 11:12], G[..., 2]], -1) / metres("snow")
        k.grid(G, "snow", uv, flip=np.cross(G[3, 12] - G[3, 11], G[4, 11] - G[3, 11])[1] < 0)
        icicles(k, (x - w / 2 - .08, y - .25, z - 1), (x - w / 2 - .08, y - .25, z + d / 2 - .2), .45, .2)
        icicles(k, (x + w / 2 + .08, y - .25, z - 1), (x + w / 2 + .08, y - .25, z + d / 2 - .2), .45, .2)


def dressing(f):
    """Pictures on the walls, drifts along the station and flags in the camp."""
    k = f.maker("station walls")
    at = lambda x, y, z, yaw: k.placed((x, y, z), yaw)
    with at(-23.69, 1.95, 9.75, 90):
        printed(k, "scale", .22, .32, .02)
        k.block((.27, .37, .018), (0, 0, .008), "hewn", .006)
    with at(-18.2, 1.95, 9.31, 0):
        framed(k, "clouds", 1.0, .72, "hewn")
    with at(-22.3, 1.95, 14.59, 180):
        framed(k, "weather_map", 1.25, .78, "hewn")
    with at(-22.4, 1.95, 14.81, 0):
        framed(k, "clouds", .9, .65, "hewn")
    with at(-13.81, 1.95, 11.4, 270):
        framed(k, "poster_moon", .54, .72, "hewn")
    with at(-18.4, UP + 1.55, 9.31, 0):
        framed(k, "poster_sea", .54, .72, "hewn")
    with at(-22.0, UP + 1.55, 18.19, 180):
        framed(k, "route", 1.5, .65, "hewn")
    with at(-13.81, UP + 1.55, 12.0, 270):
        framed(k, "roll", 1.3, .28, "hewn")
    rug(f.maker("rug"), (-16.6, UP, 13.9), 2.6, 1.9, "cherry")
    rug(f.maker("rug below"), (-21.4, FL, 11.3), 1.9, 2.3, "teal")
    k = f.maker("drifts")
    # Snow the wind has pushed against the walls, but not in front of a door.
    for a, b in (((X0 - .02, 0, Z0 - .06), (-17.0, 0, Z0 - .06)), ((-15.0, 0, Z0 - .06), (X1, 0, Z0 - .06)), ((X0 - .06, 0, Z0), (X0 - .06, 0, Z1)), ((-22.2, 0, Z1 + .06), (X1, 0, Z1 + .06)), ((X1 + .06, 0, 16.1), (X1 + .06, 0, Z1))):
        snow_strip(k, a, b, .85, .27)
    k = f.maker("flags")
    ground = f.layout.land.at
    top = lambda x, z: ground(x, z) + 2.7
    bunting(k, (7.6, top(7.6, 15.0) - .1, 14.85), (12.6, top(12.6, 15.0) - .1, 14.85), .24, 13)
    # A windsock over the deck.
    with k.placed((-13.1, UP, 5.5)):
        k.tube([(0, -.2, 0), (0, 3.4, 0)], .035, "white", 8, caps=True)
        rows = []
        for i in range(9):
            c, r = i / 8, .20 - .10 * i / 8
            a = np.linspace(0, TAU, 13)
            rows.append(np.stack([np.full(13, .05 + c * 1.35), 3.25 - .42 * c ** 1.5 + np.sin(a) * r, np.cos(a) * r + .05 * math.sin(c * 6)], 1))
        G = np.array(rows)
        for i in range(4):
            P.two_sided(k, G[i * 2:i * 2 + 3], "canvas:silk" if i % 2 == 0 else "canvas", np.stack(np.meshgrid(np.linspace(0, .6, 13), np.linspace(0, .2, 3)), -1), .006)


MAKERS = {"shelves": shelves, "coal": coal, "instrument bench": instrument_bench, "map table": map_table, "stove": stove, "bunks": bunks, "desk": desk, "panel": panel, "instrument screen": screen, "post": deck_post,
          "canopy": silk, "tent wall": silk_wall, "fire": fire, "snow wall": snow_wall, "generator": generator}


def build(f):
    trimmings(f), f.openings(wishes), roof(f), timbers(f), steps(f), rails(f), town.walks(f), mast(f), slide(f), lamps(f), dressing(f)
