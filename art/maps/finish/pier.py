"""The finished harbor tavern and pier, in the look that was approved for it (art/props/settings/pier.py)."""
import math

import numpy as np

import parts as P
from builder import CORNER, FACE, Finish, _middle, bounds_any, boxed_in, outer_corners
from harbor import DECK, HOLD, ICE, ICE_ARCH, ICE_STAIR, LOW, MARKET_UP, PIER_STAIR, QUAY, RUM, RUM_ARCH, RUM_STAIR, SLAB, TAVERN_UP, TOP, TOWER_HATCH, TRAPDOOR, TUNNEL, UP
from house import (UPWARDS, Corners, board, books_in, course, draw, merged, panelling, post, pots_in, rope_rail, rug, sides, turned, wall_place, wooden_rail,
                   workbench)
from mesh import metres, rot_x, rot_y, rot_z

TAU = 2 * math.pi
CEIL = UP - SLAB
SEA = LOW - .25
BEACON = "#ffd27a"
CABIN = -6.6, 4.4, -2.6, 9.2
SHED = 13.0, -9.8, 21.0, QUAY
ROOMS = [  # x0, z0, x1, z1, floor, ceiling, what the floor is made of
    *[(*r, LOW, -SLAB, "paving") for r in (RUM, TUNNEL, ICE, RUM_ARCH, ICE_ARCH)],
    (-12.6, -9.8, -2.4, -1.2, 0, CEIL, "boards"), (-12.6, -9.8, -2.4, -1.2, UP, TOP, "boards"),
    (3.0, -9.8, 13.0, -1.2, 0, CEIL, "paving:warm"), (3.0, -9.8, 13.0, -1.2, UP, TOP, "boards"),
    (*SHED, 0, TOP, "planks:warm"), (-21.0, -9.8, -16.0, -1.0, 0, CEIL, "boards"), (-2.0, -13.6, 2.8, -11.1, 0, 2.7, "paving:warm"), (4.8, 12.9, 9.6, 15.2, 0, 2.6, "pier"),
    (-20.4, 10.7, -16.0, 15.2, 0, CEIL, "pier"), (*CABIN, DECK, UP - .2, "boards"), (-6.6, 4.4, 6.6, 9.2, HOLD, DECK - .2, "planks:dark")]
ALONG_Z = ((-9.5, 10.9, 9.5, 15.2, 0), (-14.0, -1.2, -2.4, 1.3, UP), (-20.4, 10.7, -14.0, 15.2, 0))   # Decks where people walk along X, so their boards lie along Z.
DRAWN = {"rail", "pile", "rocks", "wreck", "shallows", "tuns", "rack", "cupboard", "sail", "workbench", "bollards", "counter", "shelves", "bar", "table", "panel", "post", "fish stall",
         "hull on blocks", "net chest", "cargo", "mast", "bulwark", "wheel", "stacked timber", "bed for people", "bridge", "flag chest", "great lamp", "ice blocks", "ramp"}


def look(s, axis, sign, p):
    """What a piece of a wall or floor is covered with."""
    part, kind = s.get("part"), s["look"].split(":")[0]
    if part in DRAWN:
        return None
    if part == "step":
        return ("planks:dark" if s["look"] == "wood" else "masonry") if boxed_in(s, axis, sign) else None
    if part == "under ramp":
        return "planks:dark" if axis != 1 or sign > 0 else None  # One can look between the boards of the slipway.
    room = next((r for r in ROOMS if r[0] < p[0] < r[2] and r[1] < p[2] < r[3] and r[4] - .1 < p[1] < r[5] + .1), None)
    if axis == 1 and sign > 0:
        if s["area"] == "Roofs" or p[1] > 2.6 and s["area"] in ("Bait hut", "Smokehouse") or p[1] > 5.1:
            return None
        if room:
            return room[6]
        if kind == "planks" or s["area"] == "Signal deck":
            if s["area"] in ("Ship's deck", "Quarterdeck"):
                return "pier:warm"
            return "pier:z" if any(a < p[0] < c and b < p[2] < d and abs(p[1] - y) < .2 for a, b, c, d, y in ALONG_Z) else "pier"
        return {"sand": "sand", "paving": "paving:warm" if p[2] > -9.8 else "cobbles:dark", "stone": "paving:warm", "plaster": s["look"], "brick": "brick"}.get(kind, "planks:dark")
    if axis == 1:
        return "masonry" if p[1] < -.3 and kind in ("stone", "paving") else s["look"] if kind in ("plaster", "brick") else "planks:dark"
    if kind == "timber":
        return "siding" if not room or s["area"] in ("Boat shed", "Bait hut") else "plaster:cream"
    if kind == "plaster":
        return s["look"] if not room else "siding" if s["area"] == "Boat shed" or p[0] > 13 else "plaster:tan"
    if kind == "hull" and room and p[1] > DECK:
        return "planks:warm"
    return {"sand": "sand", "stone": "masonry", "paving": "masonry", "brick": "brick"}.get(kind, "planks:dark")


def indoors(cell):
    return any(r[0] < p[0] < r[2] and r[1] < p[2] < r[3] and r[4] - .1 < p[1] < r[5] + .1 for p in [_middle(cell)] for r in ROOMS)


def paint(x, y, z):
    """Every house has its own colour of panelling, which helps people to know where they are."""
    if x < -15.9:
        return "red" if z > 0 else "blue"
    return ("teal" if y < UP else "olive") if x < -2 else ("blue" if y < UP else "teal")


def build(layout):
    f = Finish(layout, ROOMS, {})
    f.surfaces(look, covers=lambda s: "loosely" if s.get("part") == "step" else s.get("part") not in DRAWN)
    f.along_walls(lambda p: not f.room_at(p) and p[1] < 8)
    f.copings(lambda s: s["look"] == "stone" and s.get("part") is None and s["at"][1] == 0)
    f.shallows("shallows", "sand:wet")
    panelling(f, paint, (0, UP), indoors)
    f.steps(lambda s: ("honey", "hewn") if f.room_at((s["at"][0], s["at"][1] + s["size"][1] + .05, s["at"][2])) else ("grey", "tar"))
    ramps(f)
    railings(f)
    f.openings(wishes)
    timbers(f)
    ceilings(f)
    roofs(f)
    furniture(f)
    piers(f)
    quay_wall(f)
    ship(f)
    lighthouse(f)
    fronts(f)
    dressing(f)
    f.lamps(fires=(BEACON,))
    distance(f)
    return f


# ---------------------------------------------------------------- walls


def stretches(f, wanted, lo, hi):
    """Where the pieces of wall that are `wanted` cover all of the height from `lo` to `hi`: axis, sign, plane, from, to."""
    planes = {}
    for c in f.surface.cells:
        axis, sign, at, a0, a1, b0, b1 = c[:7]
        if axis != 1 and wanted(c):
            along, up = ((b0, b1), (a0, a1)) if axis == 0 else ((a0, a1), (b0, b1))
            planes.setdefault((axis, sign, at), []).append((*along, *up))
    for (axis, sign, at), cells in planes.items():
        edges = sorted({round(float(v), 4) for c in cells for v in c[:2]})
        row = []
        for a, b in zip(edges, edges[1:]):
            top = lo
            for _, _, y0, y1 in sorted((c for c in cells if c[0] < (a + b) / 2 < c[1]), key=lambda c: c[2]):
                if y0 <= top + .01:
                    top = max(top, y1)
            row.append((a, b, top - lo))
        for a, b in merged(row, hi - lo):
            yield axis, sign, at, a, b


def clad(f, name, wanted, lo, hi, mat, deep=.04, longest=3.4, over=0.0):
    """One row of boards along every wanted stretch of wall. They reach `over` past its ends."""
    k = f.maker(f"{name}{lo}")
    for axis, sign, at, a, b in stretches(f, wanted, lo, hi):
        a, b = a - over, b + over
        n = max(1, round((b - a) / longest))
        cuts = np.linspace(a, b, n + 1)
        cuts[1:-1] += k.r.uniform(-.5, .5, n - 1)
        for u, v in zip(cuts, cuts[1:]):
            with k.placed(*wall_place(axis, sign, at, u, v, lo)):
                board(k, v - u - .004, hi - lo, deep, mat)


def timbers(f):
    """The pale frame of the tarred houses: posts at their corners, a beam at every storey, and stones along their feet."""
    outside = lambda c: c[7] == "siding" and not indoors(c)
    runs = [r for r in f.surface.runs(outside) if r[4] - r[3] > .12]
    k = f.maker("frame")
    for axis, sign, at, a, b, foot, top, _ in runs:
        if top - foot > .5 and f._on_floor(axis, sign, at, (a + b) / 2, foot) and foot < 1:
            with k.placed(*wall_place(axis, sign, at, a, b, foot)):
                with k.placed((-(b - a) / 2, 0, 0)):
                    P.foot_stones(k, b - a, high=(.16, .24))
    for x, z, sx, sz, low, high in outer_corners(runs):
        with k.placed((x, low, z), CORNER[sx, sz]):
            k.block((.24, high - low, .24), (-.06, (high - low) / 2, -.06), "driftwood", .03, grain="y", wonk=.03, skip="-y")
    storey = lambda c: c[8]["look"] in ("wood", "planks") and not c[8].get("part") and not indoors(c)
    clad(f, "storey", storey, CEIL, UP, "driftwood", .07, over=.06)
    clad(f, "eaves", outside, TOP - .24, TOP, "driftwood", .06, over=.05)


# ---------------------------------------------------------------- openings


def wishes(o, sign, outside):
    area, kind, at = o["area"], o["kind"], round(o["along"], 1)
    if kind == "arch" and o["floor"] == "lower":
        return dict(draw=vault)
    if kind == "breach":
        return dict(draw=breach)
    if kind == "gate":
        return dict(draw=gate)
    if area == "Tavern" and kind == "arch":
        return dict(wall="siding", draw=tavern_door)
    if area == "Smokehouse":
        return dict(wall="brick", rise=.2) if kind == "door" else dict(draw=lambda k, w, h, t, *_: casement(k, w, h, t, None))
    if kind == "window":
        colour = {"Tavern": "teal", "Tavern rooms": "teal", "Bait hut": "teal", "Harbor office": "red", "Lamp tower": "red", "Fish market": "white", "Net loft": "white"}.get(area)
        side = {-10.4: -1, -4.2: 1}.get(at, 0) if area == "Tavern" else 0
        return dict(draw=lambda k, w, h, t, *_: casement(k, w, h, t, colour if outside else None, side))
    wall = {"Fish market": "plaster:blue", "Net loft": "plaster:blue", "Harbor office": "plaster:cream", "Lamp tower": "plaster:cream"}.get(area)
    if wall and outside and o["across"] < 12:
        return dict(wall=wall, draw=lambda k, w, h, t, front, back: P.arch(k, w, h, t, wall, .5 if kind == "arch" else .24, True, front, back, "plaster:tan", .010))  # The boards along the walls go round the corner, over the stones.
    return dict(draw=lambda k, w, h, t, *_: frame(k, w, h, t))


def vault(k, w, h, t, front, back):
    """A passage between the cellars: rings of cut stone at its ends and wherever it is long, under a round ceiling."""
    P.arch(k, w, h, t, "masonry", .5, False, front, back)
    n = max(2, 1 + round(t / 1.75))
    for i in range(n):
        z = -.17 - (t - .34) * i / (n - 1)
        P.voussoirs(k, w, h - .5, .5, .34, z)
        with k.placed((0, 0, z + .17)):
            P.jambs(k, w, h - .5, .34)


def frame(k, w, h, t, mat="driftwood"):
    """Posts and a beam round a doorway."""
    for z, yaw in ((0, 0), (-t, 180)):
        with k.placed((0, 0, z), yaw):
            for s in (-1, 1):
                k.block((.16, h, .06), (s * (w / 2 + .07), h / 2, .018), mat, .014, skip="-z-y", grain="y", wonk=.02)
            k.block((w + .44, .20, .07), (0, h + .09, .02), mat, .016, skip="-z", grain="x", wonk=.02)
    lining(k, w, h, t, mat)


def lining(k, w, h, t, mat):
    n = max(1, math.ceil(t / .24))
    for i in range(n):
        z = -t / n * (i + .5)
        for s in (-1, 1):
            k.block((.03, h, t / n - .004), (s * (w / 2 - .005), h / 2, z), mat, .004, grain="y", skip="-y")
        k.block((w, .03, t / n - .004), (0, h - .005, z), mat, .004, grain="x")


def casement(k, w, h, t, colour, side=0):
    """A window to climb through, framed in pale wood. Its shutters lie open against the outer wall, or on one `side` only."""
    frame(k, w, h, t)
    k.block((w, .03, t), (0, .005, -t / 2), "driftwood", .004, grain="x")
    for z, yaw in ((0, 0), (-t, 180)):
        with k.placed((0, 0, z), yaw):
            k.block((w + .46, .10, .11), (0, -.05, .02), "driftwood", .02, skip="-z", grain="x", wonk=.02)
    for s in ((side,) if side else (-1, 1)) if colour else ():
        with k.placed((s * (w / 2 + .16), .01, 0)):
            P.shutter(k, w * .46, h - .02, colour, s)


def tavern_door(k, w, h, t, front, back):
    """The round-topped way in, with both halves of its red door folded back against the wall."""
    rise = .55
    P.arch(k, w, h, t, "siding", rise, False, front, back, "plaster:cream")
    r, cy, _ = P.voussoirs(k, w, h - rise, rise, t, -t / 2, mat="driftwood", n=9, broad=.20, proud=.055)
    for s in (-1, 1):
        k.block((.22, h - rise + .02, t + .11), (s * (w / 2 + .09), (h - rise) / 2, -t / 2), "driftwood", .025, wonk=.03, grain="y", skip="-y")
    half, n = w / 2 - .02, 4
    for s in (-1, 1):
        with k.placed((s * (w / 2 + .21), .02, .008), scale=(s, 1, 1)):
            for i in range(n):                                      # The hinges are next to the opening, so the tallest board is furthest away.
                u = half / n * (i + .5)
                top = cy + math.sqrt(r * r - (w / 2 - u) ** 2) - .04
                k.block((half / n * .975, top, .04), (u, top / 2, .022), "red", .009, skip="-z-y")
            for y in (.45, h - rise - .25):
                k.block((half * .96, .085, .014), (half / 2, y, .048), "iron", .004, skip="-z")
                for i in range(n):
                    k.block((.03, .03, .012), (half / n * (i + .5), y, .058), "iron", .006, skip="-z")
            k.tube(P.arc(half - .14, 1.05, .05, 0, 360, 14) @ np.array([[1, 0, 0], [0, 1, 0]]) + (0, 0, .056), .009, "brass", 6)


def gate(k, w, h, t, front, back):
    """A wide way for boats and cargo, under a heavy beam."""
    for z, yaw in ((0, 0), (-t, 180)):
        with k.placed((0, 0, z), yaw):
            for s in (-1, 1):
                k.block((.24, h, .07), (s * (w / 2 + .10), h / 2, .02), "driftwood", .022, skip="-z-y", grain="y", wonk=.02)
                k.beam((s * (w / 2 - .02), h - .75, .02), (s * (w / 2 - .75), h - .02, .02), .12, .07, "driftwood", .015)
            k.block((w + .70, .30, .08), (0, h + .13, .025), "driftwood", .025, skip="-z", grain="x", wonk=.02)
    lining(k, w, h, t, "driftwood")


def breach(k, w, h, t, front, back):
    """A hole that a rock made: broken planks, and the ribs behind them."""
    n = round(h / .24)
    for s in (-1, 1):
        for j in range(n):
            deep = k.r.uniform(.02, .08)
            k.block((deep + .10, h / n * .96, t + .02), (s * (w / 2 + .05 - deep / 2), h / n * (j + .5), -t / 2), ("tar", "wet", "teal")[k.r.integers(0, 2) if j < n - 2 else 2], .012, wonk=.10, grain="x")
        k.block((.16, h + .1, .10), (s * (w / 2 + .12), h / 2, -t - .03), "tar", .02, grain="y")
    m = round(w / .2)
    for i in range(m):
        deep = k.r.uniform(.03, .12)
        k.block((w / m * .97, deep + .06, t), (-w / 2 + w / m * (i + .5), h + .03 - deep / 2, -t / 2), "wet", .012, wonk=.12, grain="y")


# ---------------------------------------------------------------- ceilings and roofs


def ceilings(f):
    f.beams(RUM, -SLAB, "x", 1.35, (.20, .22), "tar", (RUM_STAIR, TRAPDOOR))
    f.beams(ICE, -SLAB, "x", 1.35, (.20, .22), "tar", (ICE_STAIR,))
    f.beams((-12.2, -9.4, -2.8, -1.6), CEIL, "z", 1.2, (.16, .18), "tar", (TAVERN_UP,))
    f.beams((3.4, -9.4, 12.6, -1.6), CEIL, "z", 1.25, (.16, .18), "tar", (MARKET_UP,))
    f.beams((-21.0, -9.4, -16.4, -1.4), CEIL, "x", 1.15, (.15, .17), "tar")
    f.beams((13.0, -9.4, 21.0, -7.0), CEIL, "z", 1.15, (.16, .18), "tar")
    f.beams((13.0, -7.0, 14.6, 1.6), CEIL, "x", 1.15, (.16, .18), "tar")
    f.beams((-20.1, 11.0, -16.3, 14.9), CEIL, "x", 1.0, (.15, .16), "tar")
    f.beams((-14.0, -1.2, -2.4, 1.3), CEIL, "z", 1.15, (.14, .16), "grey")
    for x0, x1 in ((-12.2, -2.8), (3.4, 12.6)):
        f.beams((x0, -9.4, x1, -1.6), TOP, "z", 1.45, (.18, .22), "tar")
        f.beams((x0, -9.4, x1, -1.6), TOP - .20, "x", 3.9, (.22, .20), "tar")
    f.beams((13.0, -9.4, 21.0, 1.6), TOP, "x", 1.9, (.24, .30), "tar")
    f.beams((13.0, -9.4, 21.0, 1.6), TOP - .28, "z", 2.8, (.20, .16), "tar")
    f.beams((5.0, 13.1, 9.4, 15.0), 2.6, "z", .9, (.10, .12), "tar")
    f.beams((-1.7, -13.3, 2.5, -11.4), 2.7, "z", .9, (.12, .14), "tar")
    f.beams((-6.4, 4.6, -2.8, 9.0), UP - .2, "z", .9, (.12, .12), "driftwood")
    f.beams((-5.7, 4.7, 5.5, 8.9), DECK - .2, "z", .95, (.18, .20), "tar", ((-.2, 4.75, 3.7, 6.05),))


def roofs(f):
    houses = {("Roofs", -7.5): "siding", ("Roofs", 7.85): "plaster:blue", ("Roofs", 17.2): "siding", ("Roofs", 7.2): "siding", ("Roofs", .4): "brick", ("Roofs", -17.8): "plaster:rose",
              ("Roofs", -9.5): "plaster:cream", ("Roofs", -.5): "plaster:ochre", ("Roofs", 8.25): "plaster:apricot", ("Roofs", 17.05): "plaster:rose"}
    for d in f.layout.drawn:
        if d["shape"] != "gable":
            continue
        wall = houses[d["area"], round(d["at"][0], 2)]
        if d["look"] == "shingle":
            shingled(f, d, wall)
        else:
            f.gable(d, wall, unseen=(180,))
    # Chimneys, one of them over the smokehouse.
    for i, (x, y, z, h) in enumerate(((-4.6, 7.6, -6.4, 1.6), (9.6, 7.4, -6.6, 1.5), (1.4, 3.3, -12.6, 1.5))):
        k = f.maker(f"chimney{i}")
        with k.placed((x, y, z)):
            k.block((.72, h, .72), (0, h / 2, 0), "brick", .01, skip="-y+y", grain="x")
            k.block((.90, .14, .90), (0, h, 0), "trim", .035, grain="x")
            k.lathe([(.12, 0), (.16, .02), (.13, .30), (.10, .32), (.07, .30)], "clay:pot", (0, h + .06, 0), 12)


def shingled(f, piece, wall):
    """A pitched roof of split shingles, with a rope along its ridge as in the approved picture."""
    (w, rise, d), (x, y, z) = piece["size"], piece["at"]
    k = f.maker(f"shingles{x}{z}")
    long, span = (w, d) if piece["ridge"] == "x" else (d, w)
    with k.placed((x, y, z), 0 if piece["ridge"] == "x" else 90):
        slope, pitch = math.hypot(span / 2, rise), math.degrees(math.atan2(rise, span / 2))
        unseen = 0 if piece["ridge"] == "z" or z > 10 else 180      # The slope towards the edge of the map.
        for yaw in (0, 180):
            with k.placed((0, 0, 0), yaw):
                with k.placed((0, 0, span / 2), turn=rot_y(180) @ rot_x(-pitch)):
                    if yaw == unseen:
                        n = round(slope / .27)
                        for j in range(n):
                            a, b = slope / n * j, slope / n * (j + 1) + .03
                            k.quad((-long / 2, .055, a), (-long / 2, .02, b), (long / 2, .02, b), (long / 2, .055, a), "grey")
                    else:
                        shakes(k, long, slope)
                    P.under_roof(k, long, slope, .03, .62, tiled=False)
        t = np.linspace(-long / 2, long / 2, max(2, round(long / 1.5)))
        k.tube(np.stack([t, 0 * t + rise + .10, 0 * t], 1), .085, "rope", 9, caps=True)
        size = metres(wall)
        e, half = long / 2 - .42, span / 2 - .42
        for s in (-1, 1):
            c = np.array([(s * e, -.35, s * half), (s * e, -.35, -s * half), (s * e, rise * .42 / (span / 2) - .06, -s * half), (s * e, rise - .06, 0), (s * e, rise * .42 / (span / 2) - .06, s * half)])
            k.face(c, wall, uv=np.stack([-c[:, 2] * s / size, 1 - c[:, 1] / size], 1), normal=(s, 0, 0))
            for q in (-1, 1):                                       # Boards along the edges of the gable.
                k.beam((s * (long / 2 - .02), -.12, q * (span / 2 + .01)), (s * (long / 2 - .02), rise - .10, 0), .06, .24, "driftwood", .015)


def _shake():
    """One shingle, lying along +Z from its lower end: its top, its two sides and the end that shows."""
    x, z, y = .5, 1.0, 1.0
    P_, N, U, T = [], [], [], []
    for c, n in (([(-x, y, 0), (x, y, 0), (x, y, z), (-x, y, z)], (0, 1, 0)), ([(-x, 0, 0), (x, 0, 0), (x, y, 0), (-x, y, 0)], (0, 0, -1)),
                 ([(-x, 0, 0), (-x, y, 0), (-x, y, z), (-x, 0, z)], (-1, 0, 0)), ([(x, 0, 0), (x, y, 0), (x, y, z), (x, 0, z)], (1, 0, 0))):
        i = len(P_)
        P_ += c
        N += [n] * 4
        U += [(p[2] if n[2] == 0 else p[1] * .06, p[0] + .5 if n[0] == 0 else p[1] * .1) for p in c]
        front = np.dot(np.cross(np.subtract(c[1], c[0]), np.subtract(c[2], c[0])), n) > 0
        T += [[i, i + 1, i + 2], [i, i + 2, i + 3]] if front else [[i, i + 2, i + 1], [i, i + 3, i + 2]]
    return np.array(P_, "f8"), np.array(N, "f8"), np.array(U, "f8"), np.array(T)


SHAKE = _shake()
GREYS = ((0, .30), (0, .30), (0, .30), (0, .30), (.32, .24), (.58, .24))   # Where the grey, silver and brown rows lie on the sheet of the harbor's timber.


def shakes(k, width, length, patch=6.0):
    """A slope of split shingles. Like `parts.tiles` it starts at the origin, is `width` wide along X and climbs along +Z."""
    r, rows = k.r, max(1, round(length / .27))
    step, piles = length / rows, {}
    for j in range(rows):
        x = -width / 2
        while x < width / 2 - .02:
            w = r.uniform(.16, .29)
            if width / 2 - x - w < .12:
                w = width / 2 - x
            piles.setdefault(int((x + width / 2) // patch), []).append((x + w / 2, w, j))
            x += w
    p, n, uv, t = SHAKE
    for pile in piles.values():
        places, turns, shift = [], [], []
        for x, w, j in pile:
            long = min(.50, length - j * step + .03)
            places.append((x, r.uniform(.028, .040), j * step + r.uniform(-.025, .02)))
            turns.append(rot_y(r.uniform(-1.4, 1.4)) @ rot_x(4.2 + r.uniform(-.7, .9)) @ np.diag([w * .955, .034, long]))
            low, high = GREYS[r.integers(0, 6)]
            shift.append((r.uniform(0, 1), 1 - (low + r.uniform(.003, high - .233)) / 2 - .115))
        k.stamp((p, n, uv * (.25, .115), t), "wharf", turns, places, shift)


def ramps(f):
    """Gangplanks and the slipway: boards from end to end, with cleats across them to stop feet from sliding."""
    for i, s in enumerate(s for s in f.solids if s.get("part") == "ramp"):
        k = f.maker(f"ramp{i}")
        w, t, l = s["size"]
        broad = w > 3
        with k.placed(s["at"], turn=turned(s)):
            n = max(3, round(w / .28))
            for j in range(n):
                k.block((w / n * .975, .07, l), (-w / 2 + w / n * (j + .5), t - .035, 0), "wet" if broad else ("grey", "silver")[j % 2], .012, grain="z", wonk=.02)
            for u in (-1, 1):
                k.block((.08, .15, l), (u * (w / 2 + .02), t - .055, 0), "tar" if broad else "driftwood", .015, grain="z")
            m = round(l / .55)
            for j in range(m):
                k.block((w - .10, .022, .06), (0, t + .008, -l / 2 + l / m * (j + .5)), "driftwood" if not broad else "grey", .006, grain="x", skip="-y")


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
        if s["look"] == "iron":
            P.rail(k, a, b, h)
        elif s["look"] == "wood":
            wooden_rail(k, a, b, h, corners, "driftwood", "grey")
        elif a[1] > 1:
            rope_rail(k, a, b, h)
        else:
            slack_rope(k, a, b, h, corners)


def slack_rope(k, a, b, h, corners):
    """The edge of the pier: thick posts with two slack ropes between them."""
    a, d, L, _ = course(a, b)
    a, L = a + d * .07, L - .14
    n = max(1, round(L / 1.7))
    for i in range(n + 1):
        p = a + d * L * i / n
        if not corners.free(p):
            continue
        k.turned([(.086, -.30), (.082, h * .5), (.080, h - .02), (.066, h + .03), (0, h + .05)], "grey", at=p, sides=11, sharp=(2,), wobble=.03)
        for y in (h - .16, h - .125, h * .5, h * .5 - .035):
            t = np.linspace(0, TAU, 15)
            k.tube(p + np.stack([np.cos(t) * .092, 0 * t + y, np.sin(t) * .092], 1), .019, "rope", 6)
    t = np.linspace(0, 1, 11)[:, None]
    for i in range(n):
        for y, sag in ((h - .14, .13), (h * .5 - .02, .11)):
            p = a + d * L * (i + t) / n + UPWARDS * (y - sag * 4 * t * (1 - t))
            k.tube(p, .021, "rope", 7)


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
            make(k, a, h, b, {**s, "braces": f.braces(s)} if part == "post" else s)


def sail(k, w, h, d, s):
    """Canvas hung up to dry between two posts. It reaches the ground, so nobody can see past it."""
    colour = s["look"].split(":")[1]
    for e in (-1, 1):
        k.lathe([(.055, 0), (.050, h - .05), (.035, h + .03), (0, h + .04)], "grey", (e * (w / 2 - .02), 0, 0), 9)
        for y in (h - .10, h * .5, .16):
            t = np.linspace(0, TAU, 11)
            k.tube(np.stack([e * (w / 2 - .02) + np.cos(t) * .064, 0 * t + y, np.sin(t) * .064], 1), .012, "rope", 5)
    k.tube([(-w / 2 - .04, h - .02, 0), (0, h - .03, 0), (w / 2 + .04, h - .02, 0)], .032, "driftwood", 8, caps=True)
    n, m = round(w / .07), 12
    u, v = np.meshgrid(np.linspace(-1, 1, n + 1), np.linspace(1, 0, m + 1))
    fold = .030 * np.sin(u * w * 5.5 + .8 * np.sin(v * 3)) + .012 * np.sin(u * w * 13 + v * 2)
    x, y = u * (w / 2 - .07), .015 + v * (h - .07) - .025 * np.abs(np.sin(u * w * 2.4)) * v
    slack = .35 * (1 - v) ** .6 * np.cos(u * math.pi / 2)
    for z in (1, -1):
        p = np.stack([x, y, fold * (1.1 - .6 * v) + z * .012], -1)
        on_cloth = lambda: sewn_on(k, p, slack, z)
        if colour == "cream":
            for a in range(0, n, 9):                                # Canvas is sewn from several lengths, and its seams show.
                part = p[:, a:a + 10]
                f = k._on_strip("paper", h, .24)
                q, r = np.meshgrid(np.linspace(0, 1, part.shape[1]), np.linspace(0, 1, m + 1))
                k.grid(part, "paper", f(r, q), flip=z > 0, slack=slack[:, a:a + 10])
                if a:
                    k.tube(part[:, 0] + (0, 0, z * .005), .006, "rope", 4)
                    on_cloth()
            for y0, step in ((h * .72, .34), (h * .36, .34)):       # Rows of short ropes to tie it up with, on a band of stronger cloth.
                j = round((1 - y0 / h) * m)
                k.grid(np.stack([p[j] + (0, .05, z * .006), p[j] - (0, .05, -z * .006)]), "paper", k._on_strip("paper", w, .1)(*np.meshgrid(np.linspace(0, 1, n + 1), [1, 0])), flip=z > 0, slack=np.stack([slack[j]] * 2))
                for q in np.arange(3, n - 2, round(step / .07)):
                    k.tube([p[j, q] + (0, 0, z * .014), p[j, q] + (0, -.02, z * .034), p[j, q] + (.01, -.20, z * .032), p[j, q] + (-.01, -.30, z * .036)], .009, "rope", 5, caps=True)
                    on_cloth()
        else:
            row = ("red", "green", "yellow", "blue").index(colour)
            uv = np.stack([(u + 1) * w / 4, 1 - (row * .25 + .012 + (1 - v) * .22)], -1)
            k.grid(p, "cloth", uv, flip=z > 0, slack=slack)
    for i in range(round(w / .30)):                                 # Rings along the top.
        t = np.linspace(0, TAU, 9)
        cx = -w / 2 + .18 + (w - .36) * i / max(1, round(w / .30) - 1)
        k.tube(np.stack([0 * t + cx, h - .05 + np.cos(t) * .045, np.sin(t) * .045], 1), .008, "rope", 5)


def sewn_on(k, P, slack, side):
    """Makes the rope that was made last move with the cloth P behind it, by giving it that cloth's normals and slack."""
    n = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)).reshape(-1, 3)
    n *= side * np.sign(n[:, 2:]) / np.linalg.norm(n, axis=1, keepdims=True)
    part = k.mesh.parts["wharf"]
    near = np.argmin(np.linalg.norm(part[0][-1][:, None] - P.reshape(-1, 3)[None], axis=2), axis=1)
    part[1][-1], part[5][-1] = n[near], slack.ravel()[near]


def stack(k, w, h, d, mats):
    """Squared timbers in a pile, their ends to the sides."""
    rows, n = max(2, round(h / .21)), max(2, round(d / .23))
    g, q = h / rows, d / n
    for j in range(rows):
        for i in range(n):
            e = k.r.uniform(0, .10, 2)
            k.block((w - e.sum(), g * .97, q * .96), ((e[0] - e[1]) / 2, g * (j + .5), -d / 2 + q * (i + .5)), mats[k.r.integers(0, len(mats))], .016, wonk=.03, grain="x")
    for x in (-w * .30, w * .30):
        k.block((.06, h + .02, d + .03), (x, h / 2 + .01, 0), "rope", .02, grain="y", skip="-y")


def covered_cargo(k, w, h, d, s):
    """Cargo under a tarpaulin, roped down."""
    k.block((w - .02, h - .03, d - .02), (0, (h - .03) / 2, 0), "felt", .07, wonk=.03, skip="-y", grain="x")
    n = max(1, round(w / .7))
    for i in range(n):
        x = -w / 2 + w / n * (i + .5)
        k.tube([(x, .02, d / 2 + .012), (x, h * .5, d / 2 + .018), (x, h - .09, d / 2 + .010), (x, h - .02, d / 2 - .07), (x, h - .01, 0), (x, h - .02, -d / 2 + .07), (x, h - .09, -d / 2 - .010), (x, h * .5, -d / 2 - .018),
                (x, .02, -d / 2 - .012)], .019, "rope", 7)
    k.tube([(-w / 2 - .012, .02, 0), (-w / 2 - .018, h * .5, 0), (-w / 2 - .010, h - .09, 0), (-w / 2 + .07, h - .012, 0), (0, h, 0), (w / 2 - .07, h - .012, 0), (w / 2 + .010, h - .09, 0), (w / 2 + .018, h * .5, 0),
            (w / 2 + .012, .02, 0)], .019, "rope", 7)


def great_casks(k, w, h, d, s):
    """Casks as big as a wagon, lying side by side in a cradle."""
    n = 3
    for j in range(n):
        with k.placed((-w / 2 + w / n * (j + .5), 0, 0)):
            P.tun(k, min(w / n / 2 - .005, (h - .06) / 2), d)
    k.block((w, h * .52, d * .5), (0, h * .26, -.1), "tar", .02, skip="-y", grain="x")
    k.block((w, .16, .16), (0, .08, d / 2 - .25), "grey", .02, skip="-y", grain="x")
    k.block((w - .5, h - .1, .3), (0, h / 2, -d / 2 + .2), "tar", .02, skip="-y", grain="x")


def bar(k, w, h, d, s):
    P.counter(k, w, h, d, "red", "honey")
    k.tube([(-w / 2 + .1, .20, d / 2 + .05), (0, .20, d / 2 + .05), (w / 2 - .1, .20, d / 2 + .05)], .022, "brass", 8, caps=True)
    for x in np.linspace(-w / 2 + .2, w / 2 - .2, 5):
        k.block((.035, .06, .08), (x, .20, d / 2 + .02), "brass", .008)


def fish_stall(k, w, h, d, s):
    """A closed counter with a rim round a bed of crushed ice."""
    P.counter(k, w, h - .02, d, "blue" if s["at"][2] > -5 else "teal", "white")
    for i, a in sides(k, w, d):
        k.block((a - (.12 if i % 2 else 0), .05, .06), (0, h - .005, -.02), "white", .012, grain="x")
    x, z = np.meshgrid(np.linspace(-w / 2 + .05, w / 2 - .05, round(w / .09)), np.linspace(d / 2 - .05, -d / 2 + .05, round(d / .09)))
    y = h - .010 + .012 * np.sin(x * 9 + z * 5) * np.sin(z * 11 - x * 3) + k.r.uniform(-.004, .004, x.shape)
    k.grid(np.stack([x, y, z], -1), "crushed ice", np.stack([x, z], -1))


def ice_blocks(k, w, h, d, s):
    """Ice cut from a lake, bedded in straw."""
    rows, n, m = max(2, round(h / .55)), max(1, round(w / .75)), max(1, round(d / .70))
    g = (h - .04) / rows
    for j in range(rows):
        for i in range(n):
            for q in range(m):
                k.block((w / n - .025, g - .02, d / m - .025), (-w / 2 + w / n * (i + .5), .04 + g * (j + .5), -d / 2 + d / m * (q + .5)), "plaster:ice", .05, wonk=.02)
        k.block((w - .05, .03, d - .05), (0, .04 + g * j - .004, 0), "rope", .01, grain="x")
    k.block((w - .06, h - .10, d - .06), (0, h / 2, 0), "plaster:ice", .02)


def bollards(k, w, h, d, s):
    """Two posts to tie a ship to, joined by a beam and wound with rope."""
    k.block((w, h * .52, d - .14), (0, h * .26, 0), "tar", .04, wonk=.03, skip="-y", grain="x")
    for e in (-1, 1):
        k.turned([(d * .40, 0), (d * .36, h * .78), (d * .43, h * .82), (d * .43, h * .93), (d * .34, h), (0, h + .01)], "grey", at=(e * (w / 2 - d * .42), 0, 0), sides=14, sharp=(1, 2, 3, 4), wobble=.02)
        for j in range(5):
            t = np.linspace(0, TAU, 19)
            r = d * .385
            k.tube(np.stack([e * (w / 2 - d * .42) + np.cos(t) * r, 0 * t + h * .52 + j * .046, np.sin(t) * r], 1), .025, "rope", 7)


def bridge(k, w, h, d, s):
    n = round(w / .23)
    for i in range(n):
        k.block((w / n * .94, .05, d - .02), (-w / 2 + w / n * (i + .5), h - .025, 0), ("grey", "silver", "driftwood")[k.r.integers(0, 3)], .010, rot_y(k.r.uniform(-.8, .8)), grain="z")
    for z in (-1, 1):
        k.block((w, h - .05, .10), (0, (h - .05) / 2, z * (d / 2 - .10)), "tar", .014, grain="x")
    k.quad((-w / 2, h - .052, -d / 2 + .02), (w / 2, h - .052, -d / 2 + .02), (w / 2, h - .052, d / 2 - .02), (-w / 2, h - .052, d / 2 - .02), "tar")


def boulders(k, w, h, d, s):
    """A heap of rocks, wet and green at the foot, round a core that nobody can see through."""
    r, parts = k.r, max(1, math.ceil(w / 7))
    for i in range(parts):
        k.block((w / parts - .16 / parts, h - .22, d - .16), (-w / 2 + w / parts * (i + .5), (h - .22) / 2, 0), "mossy", .08, wonk=.02, skip="-y")
    size = min(.95, max(.55, h * .62))
    n, m = max(1, round(w / size / .78)), max(1, round(d / size / .78))
    rows = max(1, round(h / size / .80))
    for j in range(rows):
        for i in range(n):
            for q in range(m):
                if 0 < i < n - 1 and 0 < q < m - 1 and j < rows - 1:
                    continue
                e = np.array([w / n, h / rows, d / m]) * r.uniform(1.0, 1.22, 3) / 2
                c = np.array([-w / 2 + w / n * (i + .5), h / rows * (j + .5), -d / 2 + d / m * (q + .5)])
                for a, reach in ((0, w / 2), (2, d / 2)):           # Kept inside the solid, but for a hand's breadth.
                    c[a] = np.clip(c[a], -reach - .05 + e[a], reach + .05 - e[a]) if e[a] < reach else 0
                    e[a] = min(e[a], reach + .05)
                c[1] = min(c[1], h + .04 - e[1])
                rock(k, c, e, "mossy" if j == 0 and r.random() < .7 else "stone")


def rock(k, at, half, mat):
    """One rock, broken along flat faces."""
    r = k.r
    turn = rot_y(r.uniform(-26, 26)) @ rot_x(r.uniform(-9, 9)) @ rot_z(r.uniform(-9, 9))
    k.block(np.asarray(half) * 2, at, mat, min(half) * r.uniform(.28, .5), turn, wonk=.13)


def pile(k, w, h, d, s):
    """A post of the pier. The tide has left it dark and furred with weed up to where the water stands."""
    r, wet = w / 2, 1.15 + k.r.uniform(-.1, .1)
    k.lathe([(r + .02, 0), (r, .3), (r - .01, wet)], "wet", sides=14, wobble=.03)
    k.lathe([(r - .01, wet), (r - .02, h)], "grey", sides=14, wobble=.03)
    n = 26
    a, y = k.r.uniform(0, TAU, n), wet * k.r.uniform(0, 1, n) ** .7
    for t, q in zip(a, y):                                          # Barnacles.
        e = k.r.uniform(.018, .034)
        k.lathe([(e, 0), (e * .5, e * .8), (e * .3, e * .7)], "trim", (math.cos(t) * (r - .012), q, -math.sin(t) * (r - .012)), 6, rot_y(math.degrees(t)) @ rot_z(-90))
    for q in (wet + .25, h - .22):
        t = np.linspace(0, TAU, 17)
        k.tube(np.stack([np.cos(t) * (r + .004), 0 * t + q, np.sin(t) * (r + .004)], 1), .026, "iron" if q > wet + 1 else "rope", 6)


def bulwark(k, w, h, d, s):
    """The low wall round the ship's deck: red outside, white inside, with a broad rail."""
    x, _, z = s["at"]
    long = s["size"][0] >= s["size"][2]
    outer = (0 if z > 6.8 else 180) if long else 0                  # The long side is the front, and the east end faces +X.
    for yaw, mat in ((outer, "red"), (outer + 180, "white")):
        with k.placed(yaw=yaw):
            P.boards(k, w, h - .04, 4, mat, z=d / 2, upright=False)
    for e in (-1, 1):
        k.block((.10, h - .03, d + .05), (e * (w / 2 - .05), (h - .03) / 2, 0), "driftwood", .014, skip="-y", grain="y")
    k.block((w + .04, .075, d + .13), (0, h - .025, 0), "driftwood", .02, grain="x")


def ships_wheel(k, w, h, d, s):
    """The wheel in front of the locker that holds the compass."""
    P.cupboard(k, w - .04, h * .60, d - .06, "honey", "red")
    y, r = h * .62, h * .36
    with k.placed((0, y, d / 2 - .13)):
        k.lathe([(0, -.03), (r * .82, -.03), (r * .82, 0), (0, 0)], "hewn", sides=24, turn=rot_x(90))
        t = np.linspace(0, TAU, 25)
        for q, e in ((r * .84, .034), (r * .30, .022)):
            k.tube(np.stack([np.cos(t) * q, np.sin(t) * q, 0 * t + .03], 1), e, "honey", 8)
        for i in range(8):
            a = TAU * i / 8
            c, e = math.cos(a), math.sin(a)
            k.tube([(c * .05, e * .05, .03), (c * r * .8, e * r * .8, .03), (c * r * .95, e * r * .95, .03), (c * r * 1.16, e * r * 1.16, .03)], .017, "honey", 7, radii=[1, 1.1, .8, 1.3], caps=True)
        k.lathe([(0, 0), (.085, 0), (.075, .05), (.04, .07), (0, .075)], "brass", sides=14, turn=rot_x(90))


def clinker(k, L, W, H, colours, rise=.16):
    """A small boat's hull of overlapping boards, its keel along X at the origin. `colours` are listed from the keel up."""
    x = np.linspace(-1, 1, 21)
    wide = (1 - np.abs(x) ** 2.8) ** .8 + .015
    n = len(colours)

    def line(t):
        a = t * math.pi / 2
        y = H * (.26 * np.abs(x) ** 4 * (1 - t) + (1 - math.cos(a)) ** .72 * (1 + rise * np.abs(x) ** 3))
        return np.stack([x * L / 2 * (1 - .10 * (1 - t)), y, wide * W / 2 * math.sin(a) ** .62], 1)
    for i, c in enumerate(colours):
        lo, hi = line(i / n), line((i + 1) / n)
        lo = lo + (0, 0, .014) if i else lo
        f = k._on_strip(c, L, .2)
        s, t = np.meshgrid((x + 1) / 2, [0, 1])
        for side in (1, -1):
            k.grid(np.stack([lo, hi]) * (1, 1, side), c, f(s, t), flip=side < 0)
    top = line(1)
    for side in (1, -1):
        k.tube(top * (1, 1, side) + (0, .01, 0), .032, "driftwood", 7)
    s, t = np.meshgrid(x, [1, -1])
    deck = np.stack([np.broadcast_to(x * L / 2, (2, 21)), np.broadcast_to(top[:, 1] - H * .16, (2, 21)), t * wide * W / 2], -1)
    f = k._on_strip("driftwood", L, .24)
    k.grid(deck, "driftwood", f((s + 1) / 2, (t + 1) / 2))
    k.beam((-L * .45, H * .10, 0), (L * .45, H * .10, 0), .07, .16, "tar", .012)
    for e in (-1, 1):
        k.beam((e * L * .44, H * .18, 0), (e * L * .502, H * (1 + rise) + .04, 0), .07, .10, "driftwood", .012, up=(1, 0, 0))


def boat_on_blocks(k, w, h, d, s):
    """A boat being mended, bottom up on its blocks, and closed below."""
    k.block((w - .5, .34, d - .5), (0, .17, 0), "tar", .03, skip="-y", grain="x")
    for x in (-w * .28, w * .28):
        k.block((.26, .40, d - .12), (x, .20, 0), "driftwood", .025, wonk=.03, skip="-y", grain="z")
    with k.placed((0, h + .02, 0), turn=rot_x(180)):
        clinker(k, w, d, h - .32, ("teal", "teal", "white", "cherry", "cherry", "cherry"), .04)
    for z in (-1, 1):
        k.block((w - .25, .30, .05), (0, .38, z * (d / 2 - .20)), "cherry", .01, grain="x")


def small_shelves(k, w, h, d, s):
    P.shelves(k, w, h, d, books_in if s["area"] == "Harbor office" else pots_in if s["area"] == "Tavern rooms" else "jars", "honey")


def bed(k, w, h, d, s):
    P.bed_for_people(k, w, h, d, "blue" if s["look"] == "wood" else "red")


MAKERS = {"sail": sail, "pile": pile, "stacked timber": lambda k, w, h, d, s: stack(k, w, h, d, ("silver", "driftwood", "grey")), "wreck": lambda k, w, h, d, s: stack(k, w, h, d, ("wet", "tar", "grey")),
          "cargo": covered_cargo, "tuns": great_casks, "bar": bar, "fish stall": fish_stall, "ice blocks": ice_blocks, "bollards": bollards, "bridge": bridge, "rocks": boulders, "bulwark": bulwark,
          "wheel": ships_wheel, "hull on blocks": boat_on_blocks, "shelves": small_shelves, "bed for people": bed,
          "workbench": lambda k, w, h, d, s: workbench(k, w, h, d, body="grey", top="driftwood"), "counter": lambda k, w, h, d, s: P.counter(k, w, h, d, "blue", "honey"),
          "cupboard": lambda k, w, h, d, s: P.cupboard(k, w, h, d, "driftwood", paint(*s["at"]) if s["at"][1] >= 0 else "teal"), "rack": lambda k, w, h, d, s: P.rack(k, w, h, d, "tar"),
          "table": lambda k, w, h, d, s: P.draped_table(k, w, h, d, "blue" if s["at"][0] < -7 else "red"), "panel": lambda k, w, h, d, s: P.panel(k, w, h, d, "driftwood"),
          "post": lambda k, w, h, d, s: post(k, w, h, d, s, "driftwood", "grey"), "net chest": lambda k, w, h, d, s: P.counter(k, w, h, d, "teal", "driftwood"),
          "flag chest": lambda k, w, h, d, s: P.counter(k, w, h, d, "red", "driftwood")}


# ---------------------------------------------------------------- under the piers and along the quay


def piers(f):
    """What carries the piers: joists under the boards, a heavy beam over every row of posts, and knees between them."""
    f.beams((-14, QUAY, -9.5, 10.9), -.25, "z", 1.1, (.16, .20), "tar")
    f.beams((9.5, QUAY, 14, 10.9), -.25, "z", 1.1, (.16, .20), "tar")
    f.beams((-14, 10.9, 14, 15.2), -.25, "x", 1.05, (.16, .20), "tar", (PIER_STAIR,))
    f.beams((-20.4, 10.7, -14, 15.2), -.25, "x", 1.1, (.16, .20), "tar", (TOWER_HATCH,))
    k = f.maker("cross beams")
    rows = [((x, z), (y, z)) for x, y in ((-13.4, -10.1), (10.1, 13.4)) for z in (4.4, 8.2)]
    rows += [((x, 11.5), (x, 14.7)) for x in (-13.4, -9.2, -4.6, 5.0, 9.2, 13.4)] + [((x, 11.1), (x, 14.8)) for x in (-20.0, -16.4)]
    for a, b in rows:
        a, b = np.array((a[0], -.57, a[1])), np.array((b[0], -.57, b[1]))
        d = (b - a) / np.linalg.norm(b - a)
        k.beam(a - d * .42, b + d * .42, .24, .24, "wet", .03, wonk=.02)
        for p, s in ((a, 1), (b, -1)):
            k.beam(p + d * s * .20 - UPWARDS * .56, p + d * s * .78 - UPWARDS * .06, .13, .15, "tar", .02)
    edge = lambda c: c[8]["look"] == "planks" and c[8]["area"] == "West pier" and not c[8].get("part")
    clad(f, "pier edge", edge, -.25, 0, "grey", .05)


def quay_wall(f):
    """Green stones where the tide stands, big flat stones along the edge, and iron rings for the boats."""
    k = f.maker("tide")
    for axis, sign, at, a, b, foot, top, _ in f.surface.runs(lambda c: c[7] == "masonry" and not indoors(c)):
        if abs(foot - LOW) < .05 and top - foot > .8 and b - a > .1:
            with k.placed(*wall_place(axis, sign, at, a, b, foot)):
                with k.placed((-(b - a) / 2, 0, 0)):
                    P.foot_stones(k, b - a, "mossy", .06, (.45, .95))
    k = f.maker("quay edge")
    for a, b in ((-9.46, 9.46), (-14.7, -14.04)):
        n = max(1, round((b - a) / 1.05))
        for i in range(n):
            k.block(((b - a) / n * .99, .30, .56), (a + (b - a) / n * (i + .5), -.142 + k.r.uniform(-.002, .003), QUAY - .22), "stone", .028, wonk=.012, grain="x")
    for x in (-6.4, -3.2, 2.2, 5.4):
        with k.placed((x, -.62, QUAY)):
            k.lathe([(.07, 0), (.07, .02), (.03, .04), (.03, .06), (0, .065)], "iron", sides=12, turn=rot_x(90))
            t = np.linspace(0, TAU, 19)
            k.tube(np.stack([np.cos(t) * .11, np.sin(t) * .11 - .11, 0 * t + .045], 1), .016, "iron", 7)


# ---------------------------------------------------------------- the ship


HULL = [("wet", 4), ("tar", 7), ("teal", 3), ("white", 1), ("driftwood", 1)]        # Its rows of planks from the sand up to the deck.


def ship(f):
    x0, x1, z0, z1 = -6.6, 6.6, 4.4, 9.2
    aboard = ("Ship's hold", "Ship's deck", "Captain's cabin", "Quarterdeck")
    outer = lambda c: c[8]["area"] in aboard and not c[8].get("part") and not indoors(c) and min(abs(c[2] - v) for v in ((x0, x1) if c[0] == 0 else (z0, z1))) < .02
    rows = [m for m, n in HULL for _ in range(n)]
    g = (DECK - LOW) / len(rows)
    for i, m in enumerate(rows):
        clad(f, f"strake {i}", outer, LOW + g * i, LOW + g * (i + 1) - .004, m, .035 + .012 * (i % 2) + (.03 if m == "driftwood" else 0), 3.6, .03)
    cabin = lambda c: c[8]["area"] == "Captain's cabin" and not c[8].get("part") and not indoors(c)
    g = (UP - .2 - DECK) / 9
    for i in range(9):
        clad(f, f"cabin {i}", cabin, DECK + g * i, DECK + g * (i + 1) - .004, "red" if i in (0, 8) else "driftwood", .03, 2.4)
    k = f.maker("ship")
    for x in (x0, x1):                                              # Posts at the corners, and in the middle of both ends.
        for z in (z0, z1):
            top = UP - .2 if x < 0 else DECK
            k.block((.20, top - LOW, .20), (x - math.copysign(.045, x), (top + LOW) / 2, z - math.copysign(.045, z - 6.8)), "tar", .03, skip="-y", grain="y")
        k.block((.16, DECK - LOW, .34), (x, (DECK + LOW) / 2, 6.8 if x > 0 else 7.9), "tar", .03, skip="-y", grain="y")
    for z, face in ((z0, "-z"), (z1, "+z")):                        # Closed gun ports.
        for x in (-5.4, -4.0, -2.6, 2.4, 3.8, 5.2):
            with k.placed((x, -.32, z), FACE[face]):
                k.block((.56, .50, .05), (0, .25, .055), "red", .012, skip="-z", grain="x")
                for q in (-1, 1):
                    k.block((.05, .20, .014), (q * .16, .40, .085), "iron", .004, skip="-z")
                t = np.linspace(0, TAU, 13)
                k.tube(np.stack([np.cos(t) * .045, np.sin(t) * .045 + .10, 0 * t + .09], 1), .009, "iron", 6)
    hold = lambda c: c[8]["area"] == "Ship's hold" and not c[8].get("part") and indoors(c)
    for axis, sign, at, a, b in stretches(f, hold, HOLD, DECK - .2):    # Her ribs, seen from inside.
        if axis == 2 and b - a > .4:
            n = max(1, round((b - a) / .95))
            for i in range(n):
                k.block((.17, DECK - .2 - HOLD, .09), (a + (b - a) * (i + .5) / n, (DECK - .2 + HOLD) / 2, at + sign * .035), "tar", .02, skip="-y+y", grain="y", wonk=.03)
    # The stern: a lit window, her name's board, and two great lanterns.
    with k.placed((x0 - .03, DECK + 1.0, 7.95), 270):
        P.closed_window(k, .74, .82, "red", glow=True)
    for z in (z0 + .06, z1 - .06):
        with k.placed((x0 - .02, UP, z)):
            k.tube([(0, .2, 0), (0, 1.0, 0), (0, 1.42, 0)], .028, "iron", 8)
            with k.placed((0, 1.66, 0), scale=(1.5, 1.5, 1.5)):
                P.lamp(k)
    rig(f)


def rig(f):
    s = next(s for s in f.solids if s.get("part") == "mast")
    (x, y, z), high = s["at"], s["size"][1]
    k, r, top = f.maker("rig"), s["size"][0] / 2, y + high
    line = lambda a, b, e=.013, sag=0.0: k.tube(np.asarray(a) + (np.asarray(b, "f8") - a) * np.linspace(0, 1, 9)[:, None] - np.outer(sag * 4 * np.linspace(0, 1, 9) * (1 - np.linspace(0, 1, 9)), (0, 1, 0)), e, "rope", 5)
    k.lathe([(r, y), (r, UP + 1.5), (r * .92, UP + 3.4), (r * .74, top - .1), (r * .4, top), (0, top + .01)], "driftwood", (x, 0, z), 18)
    for h in (HOLD + .3, HOLD + 2.8, DECK + .35, DECK + 1.9, UP + .5, UP + 2.2):
        k.lathe([(r + .001, h - .05), (r + .014, h - .045), (r + .014, h + .045), (r + .001, h + .05)], "iron", (x, 0, z), 18)
    for j in range(9):
        t = np.linspace(0, TAU, 19)
        k.tube(np.stack([x + np.cos(t) * (r + .018), 0 * t + DECK + 1.0 + j * .042, z + np.sin(t) * (r + .018)], 1), .022, "rope", 6)
    for h, half, fat in ((UP + 3.15, 2.75, .20), (UP + 4.75, 1.75, .14)):       # Two yards with their sails rolled up.
        k.tube([(x + .33, h, z + half * v) for v in (-1, -.55, 0, .55, 1)], .085, "grey", 10, radii=[.55, .85, 1, .85, .55], caps=True)
        v = np.linspace(-.88, .88, 33)
        roll = fat * (1 - .45 * np.abs(v) ** 3) * (1 + .16 * np.cos(v * half * TAU / .62))
        k.tube(np.stack([0 * v + x + .33, h + .06 + roll * .8, z + v * half], 1), 1, "paper", 12, radii=roll, caps=True)
        for q in np.arange(-half * .8, half * .81, .62):
            t = np.linspace(0, TAU, 15)
            e = fat * (1 - .45 * abs(q / half) ** 3) * .87
            k.tube(np.stack([x + .33 + np.cos(t) * (e + .012), h + .02 + e * .9 + np.sin(t) * (e + .075), 0 * t + z + q], 1), .014, "rope", 5)
        for q in (-1, 1):
            line((x, h + 1.0, z), (x + .33, h + .03, z + q * half * .96))
    nest = UP + 4.05                                                # The crow's nest.
    k.turned([(.20, nest - .16), (.52, nest), (.60, nest + .02), (.60, nest + .06), (.55, nest + .06), (.60, nest + .58), (.64, nest + .60), (.64, nest + .66), (.58, nest + .66), (.52, nest + .07), (0, nest + .07)],
             "honey", at=(x, 0, z), sides=16, sharp=(1, 2, 3, 4, 5, 6, 7, 8, 9))
    head, tip = np.array((x, top - .35, z)), np.array((9.9, 3.45, 5.15))
    k.tube([(5.95, 1.72, 5.15), (7.9, 2.58, 5.15), tip], .10, "grey", 11, radii=[1.15, 1, .6], caps=True)            # The spar over her bow.
    for h in (.35, .62):
        k.lathe([(.125, -.05), (.128, 0), (.125, .05)], "iron", (5.95 + 3.95 * h, 1.72 + 1.73 * h, 5.15), 12, rot_z(-66))
    line(head, tip - (.2, .08, 0), .016)
    line(head - (0, 1.0, 0), (7.9, 2.62, 5.15), .014)
    line(head, (-6.57, UP + .97, z), .016)
    line(tip - (.1, .05, 0), (6.62, .55, 6.4), .014)
    for a, b, side in ((-.15, 1.25, 4.40), (1.95, 3.35, 9.20)):     # Shrouds, with their steps of thin rope.
        feet = [np.array((v, DECK + .92, side)) for v in np.linspace(a, b, 4)]
        ends = [head + (.10, -.9, math.copysign(.12, side - z)) for _ in feet]
        for p, q in zip(feet, ends):
            line(p, q, .015)
            k.lathe([(0, -.05), (.035, -.03), (.04, 0), (.035, .03), (0, .05)], "tar", p + (q - p) * .03, 8)
        for i in range(1, 15):
            t = i / 17
            k.tube([p + (q - p) * t for p, q in zip(feet, ends)], .009, "rope", 4)
    k.tube([(x, top, z), (x, top + .7, z)], .02, "driftwood", 6, caps=True)
    u, v = np.meshgrid(np.linspace(0, 1, 13), np.linspace(-1, 1, 3))
    flag = np.stack([x + .02 + 1.5 * u, top + .50 + v * .16 * (1 - .75 * u), z + .13 * np.sin(u * 7) * u + .1 * u], -1)
    k.grid(flag, "cherry", k._on_strip("cherry", 1.5, .2)(u, (v + 1) / 2), slack=1.5 * u)
    k.grid(flag - (0, 0, .004), "cherry", k._on_strip("cherry", 1.5, .2)(u, (v + 1) / 2), flip=True, slack=1.5 * u)
    for i, (h, to, sag) in enumerate(((UP + 3.7, (-6.6, 6.02, .22), .55), (UP + 3.7, (6.4, 6.0, -.58), .75), (UP + 3.5, (5.0, 4.02, 13.9), .55), (UP + 3.6, (-17.2, UP + 2.35, 12.6), .75))):
        lights(f.maker(f"lights{i}"), (x, h, z), to, sag)


def lights(k, a, b, sag, every=.62):
    """A string of small lamps."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    n = max(3, round(np.linalg.norm(b - a) / every))
    t = np.linspace(0, 1, 2 * n + 1)
    p = a + (b - a) * t[:, None] - np.outer(sag * 4 * t * (1 - t), UPWARDS)
    k.tube(p, .010, "tar", 5)
    for q in p[1::2]:
        k.lathe([(.020, -.02), (.022, -.075), (.014, -.08)][::-1], "brass", q, 7)
        k.lathe([(0, -.17), (.028, -.155), (.042, -.125), (.032, -.095), (.018, -.075)], "glow", q, 8)


# ---------------------------------------------------------------- the lamp tower


def lighthouse(f):
    s = next(s for s in f.solids if s.get("part") == "great lamp")
    k, r, high = f.maker("great lamp"), s["size"][0] / 2, s["size"][1]
    with k.placed(s["at"]):
        k.turned([(r + .03, 0), (r + .03, .10), (r - .02, .12), (r - .02, .46), (r + .04, .48), (r + .04, .57), (r - .10, .58), (0, .58)], "red", sides=32, sharp=(1, 2, 3, 4, 5, 6))
        k.lathe([(r - .06, .57), (r - .06, high - .16)], "clear", sides=32)
        n = 8
        for i in range(n):
            c, e = math.cos(TAU * (i + .5) / n) * (r - .04), math.sin(TAU * (i + .5) / n) * (r - .04)
            k.block((.06, high - .72, .06), (c, (high + .42) / 2, e), "brass", .010, rot_y(-360 * (i + .5) / n), skip="-y+y", grain="y")
        t = np.linspace(0, TAU, 33)
        for h in (.60, 1.36, high - .18):
            k.tube(np.stack([np.cos(t) * (r - .045), 0 * t + h, np.sin(t) * (r - .045)], 1), .026, "brass", 7)
        k.lathe([(0, .74), (.14, .76), (.22, .92), (.27, 1.16), (.22, 1.42), (.14, 1.58), (0, 1.60)], "glow", sides=20)
        for j, (h, q) in enumerate(((.72, .30), (.88, .40), (1.04, .46), (1.30, .46), (1.46, .40), (1.62, .30))):         # The rings of its lens.
            k.lathe([(q - .025, h - .02), (q + .012, h - .025), (q + .025, h), (q + .012, h + .025), (q - .025, h + .02), (q - .03, h), (q - .025, h - .02)], "brass", sides=28)
        k.lathe([(.20, .58), (.16, .66), (.10, .72), (0, .74)], "brass", sides=16)
        top = high - .16
        k.lathe([(0, top), (r + .28, top)], "tar", sides=32)
        k.turned([(r + .28, top), (r + .31, top + .03), (r + .31, top + .10), (r + .25, top + .13), (r * .74, top + .62), (r * .34, top + 1.05), (.12, top + 1.30), (.12, top + 1.42), (.19, top + 1.46), (.19, top + 1.52), (0, top + 1.60)], "red",
                 sides=32, sharp=(1, 2, 3, 6, 7, 8, 9))
        k.lathe([(0, -.10), (.07, -.07), (.10, 0), (.07, .07), (0, .10)], "brass", (0, top + 1.68, 0), 14)
        k.tube([(0, top + 1.75, 0), (0, top + 2.35, 0)], .014, "iron", 6, caps=True)
        k.tube([(-.36, top + 2.12, .10), (.40, top + 2.12, -.11)], .012, "iron", 6, caps=True)
        k.face([(.40, top + 2.02, -.108), (.62, top + 2.12, -.17), (.40, top + 2.22, -.108)], "iron")
        k.face([(.40, top + 2.02, -.108), (.40, top + 2.22, -.108), (.62, top + 2.12, -.17)], "iron")
    walls = lambda c: c[8]["area"] == "Lamp tower" and c[7].startswith("plaster") and not indoors(c)
    clad(f, "tower band", walls, 2.42, 2.98, "red", .045, 2.6, .045)
    clad(f, "tower ledge", walls, 2.98, CEIL, "driftwood", .07, 2.6, .07)
    clad(f, "tower ledge", walls, 2.34, 2.42, "driftwood", .07, 2.6, .07)


# ---------------------------------------------------------------- the fronts of the houses


def fronts(f):
    def on(at, face, seed=""):
        k = f.maker(f"front{at}{seed}")
        return k, k.placed(at, FACE[face])

    def window(x, y, z, face, w=.85, h=1.1, paint="teal", **more):
        k, place = on((x, y, z), face, "w")
        with place:
            P.closed_window(k, w, h, paint, **more)
    # The back lane: five houses with their own colours of paint.
    for x, y, paint, more in ((-19.9, 3.4, "blue", {}), (-16.0, 3.4, "blue", dict(glow=True)), (-15.6, 1.0, "blue", dict(open_=False)),
                              (-12.4, 3.3, "olive", dict(open_=False)), (-9.5, 3.3, "olive", dict(glow=True)), (-6.6, 3.3, "olive", {}), (-12.4, 5.3, "olive", {}), (-9.5, 5.3, "olive", {}), (-6.6, 5.3, "olive", dict(open_=False)),
                              (-7.4, 1.0, "olive", {}), (-3.7, 3.4, "teal", dict(glow=True)), (.4, 3.75, "teal", {}), (2.9, 3.75, "teal", dict(open_=False)),
                              (5.5, 3.3, "white", {}), (8.3, 3.3, "white", dict(open_=False)), (11.0, 3.3, "white", dict(glow=True)), (5.5, 5.4, "white", dict(open_=False)), (8.3, 5.4, "white", {}), (11.0, 5.4, "white", {}),
                              (5.2, 1.0, "white", dict(glow=True)), (14.0, 3.5, "red", dict(open_=False)), (16.9, 3.5, "red", {}), (19.6, 3.5, "red", dict(glow=True)), (18.9, 1.0, "red", {})):
        window(x, y, -13.6, "+z", paint=paint, **more)
    for x, paint in ((-20.0, "blue"), (-10.2, "olive"), (-3.8, "teal"), (10.7, "white"), (14.0, "red")):
        k, place = on((x, 0, -13.6), "+z", "d")
        with place:
            P.closed_door(k, 1.05, 2.15, paint)
            k.block((1.55, .10, .12), (0, .04, .03), "trim", .02, skip="-z-y", grain="x")
    for i, (at, face) in enumerate((((-17.0, 2.5, -13.6), "+z"), ((-5.6, 2.2, -13.6), "+z"), ((12.0, 1.5, -13.6), "+z"), ((20.6, 2.4, -13.6), "+z"), ((3.0, 2.6, -8.9), "-x"), ((13.0, 1.3, .9), "+x"), ((-16.0, 2.3, -1.9), "+x"),
                                    ((-21.0, 2.2, -9.0), "-z"))):
        k, place = on(at, face, i)
        with place:
            P.bare_bricks(k, ((3, 4, 5, 4, 2), (2, 4, 3), (4, 5, 3, 2))[i % 3])
    # The fish market: a striped awning, a fish for a sign, and the beam that lifts nets into the loft.
    k, place = on((5.3, 2.98, -1.2), "+z", "awning")
    with place:
        P.awning(k, 3.5, 1.0, .40, "blue")
    k, place = on((7.15, 2.62, -1.2), "+z", "sign")
    with place:
        k.tube([(0, .30, 0), (0, .30, .40), (0, .30, 1.02)], .018, "iron", 7, caps=True)
        k.tube([(0, .02, .02), (0, .30, .45)], .011, "iron", 6)
        for z in (.32, .84):
            k.tube([(0, .30, z), (0, .08, z)], .007, "iron", 5)
        with k.placed((0, .0, .58), 90):
            fish(k, .78, "teal")
    k, place = on((8.4, 5.78, -1.2), "+z", "hoist")
    with place:
        k.block((.17, .20, 1.25), (0, 0, .55), "driftwood", .025, grain="z", skip="-z")
        k.beam((0, -.55, .02), (0, -.08, .62), .10, .10, "driftwood", .015)
        with k.placed((0, -.24, 1.0), 90):
            k.lathe([(.04, -.03), (.11, -.028), (.085, 0), (.11, .028), (.04, .03)], "iron", sides=16, turn=rot_x(90))
        k.tube([(0, -.10, 1.0), (0, -.24, 1.0)], .02, "iron", 6)
        k.tube([(-.10, -.24, 1.0), (-.10, -.44, 1.0)], .016, "rope", 6, caps=True)
        k.tube(P.arc(-.10, -.51, .06, 90, -160, 9) @ np.array([[1, 0, 0], [0, 1, 0]]) + (0, 0, 1.0), .012, "iron", 6, caps=True)
    # The tavern's sign hangs from its balcony, over the way to the red door.
    k, place = on((-7.2, 2.62, 1.24), "+z", "sign")
    with place:
        for x in (-.62, .62):
            k.tube([(x, .44, 0), (x, .22, 0)], .008, "iron", 5)
        for face in (0, 180):
            with k.placed(yaw=face):
                k.block((1.62, .46, .03), (0, 0, .015), "teal", .012, skip="-z", grain="x")
                for y in (-.205, .205):
                    k.block((1.66, .05, .02), (0, y, .034), "honey", .008, skip="-z", grain="x")
                with k.placed((-.28, .0, .035), scale=(1, 1, .35)):
                    fish(k, .62, "white")
                k.lathe([(0, 0), (.09, 0), (.10, .01), (.115, .20), (.10, .21), (0, .21)], "honey", (.42, -.12, .036), 14, np.diag([1, 1, .2]))
                k.tube(P.arc(.55, -.02, .055, -90, 90, 8) @ np.array([[1, 0, 0], [0, 1, 0]]) + (0, 0, .045), .012, "honey", 6)
    # The harbor office: an anchor over its door, and a mast with signal flags.
    k, place = on((-18.8, 2.46, -1.0), "+z", "anchor")
    with place:
        k.block((.80, .52, .04), (0, .28, .02), "blue", .014, skip="-z", grain="x")
        z = .052
        flat = np.array([[1, 0, 0], [0, 1, 0]])
        k.tube([(0, .10, z), (0, .43, z)], .016, "brass", 7, caps=True)
        k.tube([(-.10, .37, z), (.10, .37, z)], .013, "brass", 7, caps=True)
        k.tube(P.arc(0, .465, .032, 0, 360, 12) @ flat + (0, 0, z), .009, "brass", 6)
        k.tube(P.arc(0, .26, .16, 200, 340, 12) @ flat + (0, 0, z), .015, "brass", 7, caps=True)
    k = f.maker("flag mast")
    pole = np.array((-21.25, 5.0, -5.4))
    k.lathe([(.075, 0), (.06, 2.0), (.04, 4.2), (0, 4.24)], "white", pole, 10)
    k.lathe([(0, -.06), (.05, -.04), (.065, 0), (.05, .04), (0, .06)], "brass", pole + (0, 4.27, 0), 10)
    signals(k, pole + (0, 4.0, 0), (-13.25, 8.7, -5.1), .55, 10)
    signals(k, pole + (0, 3.8, 0), (-20.98, UP + .95, -1.0), .10, 5)


def fish(k, long, mat):
    """A plump fish that looks along +X, flat enough for a sign."""
    t = np.linspace(0, 1, 11)
    r = .185 * long * np.sin(np.pi * np.clip(t * 1.02, 0, 1) ** .72) ** .85 + .022 * long
    r[[0, -1]] = .002
    k.lathe(np.stack([r, (t - .5) * long * .86], 1)[::1], mat, (long * .06, 0, 0), 12, rot_z(-90) @ np.diag([1, 1, .42]))
    e = long * .012
    for s in (1, -1):
        for c in ([(-.34, 0), (-.56, .17), (-.50, 0), (-.56, -.17)], [(-.02, .15), (-.20, .25), (-.24, .12)], [(.02, -.14), (-.14, -.24), (-.16, -.12)]):
            k.face([(x * long, y * long, s * e) for x, y in c], mat, normal=(0, 0, s))
        k.lathe([(.026 * long, 0), (.022 * long, .012 * long), (0, .018 * long)], "brass", (long * .31, long * .045, s * long * .045), 8, rot_x(90 * s))
        k.tube([(long * .20, long * .10, s * long * .066), (long * .175, 0, s * long * .082), (long * .20, -long * .10, s * long * .066)], .006 * long, "brass", 5)


def signals(k, a, b, sag, n):
    """Signal flags on a line: rectangles in two colours."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    t = np.linspace(0, 1, 2 * n + 1)
    p = a + (b - a) * t[:, None] - np.outer(sag * 4 * t * (1 - t), UPWARDS)
    k.tube(p, .009, "rope", 5)
    d = (b - a) / np.linalg.norm(b - a)
    flat = np.array((d[0], 0, d[2])) / max(np.hypot(d[0], d[2]), 1e-6)
    out = np.cross(flat, UPWARDS)
    w, h = .46, .38
    for i, c in enumerate(p[1::2]):
        base, mark = (("cherry", "white"), ("sun", "cobalt"), ("white", "cobalt"), ("cobalt", "white"), ("sun", "cherry"), ("white", "cherry"))[i % 6]
        lean = k.r.uniform(-.10, .10)
        at = lambda x, y, e: c + flat * x * w + UPWARDS * (y * h - .02) + out * (lean * -y + e)
        def sheet(corners, mat, s, off):
            """A rectangle in small pieces, so that it can wave."""
            (x0, y0), (x1, y1) = corners[0], corners[2]
            X, Y = np.meshgrid(np.linspace(x0, x1, 2 + round((x1 - x0) * 4)), np.linspace(y1, y0, 2 + round((y1 - y0) * 3)))
            P_ = np.stack([at(x, y, off * s) for x, y in zip(X.ravel(), Y.ravel())]).reshape(*X.shape, 3)
            f = k._on_strip(mat, w * (x1 - x0), h * (y1 - y0))
            k.grid(P_, mat, f((X - x0) / (x1 - x0), (Y - y0) / (y1 - y0)), flip=s > 0, slack=-1.2 * h * Y)
        for s in (1, -1):
            sheet(((-.5, -1), (.5, -1), (.5, 0), (-.5, 0)), base, s, .002)
            shape = (((-.22, -.75), (.22, -.75), (.22, -.25), (-.22, -.25)), ((-.5, -.68), (.5, -.68), (.5, -.32), (-.5, -.32)), ((-.5, -1), (.0, -1), (.0, 0), (-.5, 0)))[i % 3]
            sheet(shape, mark, s, .005)


# ---------------------------------------------------------------- nets, charts and rugs


def net(k, w, h, folds=.03):
    """A fishing net on two pegs, its corks along the top. The origin is the middle of its lower edge."""
    u, v = np.meshgrid(np.linspace(-1, 1, 25), np.linspace(1, 0, 9))
    hang = .16 * h * (1 - u * u) + .03 * h * np.cos(u * 9)
    y = v * (h - hang) - (1 - v) * .05 * h * np.cos(u * 7)
    wide = w / 2 * (.88 + .12 * v)
    k.grid(np.stack([u * wide, y, .038 + folds * np.sin(u * w * 6 + v * 2) * (.4 + .6 * (1 - v))], -1), "net", np.stack([u * w / 2 * 1.15, (1 - v) * h * 1.15], -1), flip=True, slack=-.25 * h * (1 - v))
    line = np.stack([u[0] * w / 2, h - hang[0], 0 * u[0] + .045], 1)
    k.tube(line, .013, "rope", 6)
    for i in range(1, 24, 2):
        k.lathe([(.012, -.045), (.030, -.035), (.034, 0), (.030, .035), (.012, .045)], "honey" if i % 4 == 1 else "cherry", line[i], 8, rot_z(90))
    for s in (-1, 1):
        k.lathe([(.022, 0), (.022, .05), (.03, .055), (.03, .075), (0, .08)], "grey", (s * w / 2, h, 0), 8, rot_x(90))


def swag(k, x0, z0, x1, z1, y, sag):
    """A net slung under a ceiling."""
    u, v = np.meshgrid(np.linspace(0, 1, 19), np.linspace(0, 1, 19))
    x, z = x0 + (x1 - x0) * u, z0 + (z1 - z0) * v
    drop = sag * (np.sin(math.pi * u) * np.sin(math.pi * v)) ** .7 + .05 * np.sin(u * 14) * np.sin(math.pi * v)
    k.grid(np.stack([x, y - drop, z], -1), "net", np.stack([x, z], -1) * 1.1, slack=1.5 * drop)
    for a, b in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
        k.tube([(a[0], y, a[1]), ((a[0] + b[0]) / 2, y - .02, (a[1] + b[1]) / 2), (b[0], y, b[1])], .014, "rope", 5)


def chart(k, w, h):
    """A framed chart of the bay."""
    k.block((w, h, .03), (0, 0, .015), "paper", .004, skip="-z", grain="x")
    for s in (-1, 1):
        k.block((.06, h + .10, .05), (s * w / 2, 0, .02), "honey", .012, skip="-z", grain="y")
        k.block((w + .10, .06, .05), (0, s * h / 2, .02), "honey", .012, skip="-z", grain="x")
    r, half = k.r, w / 2 - .06
    x = np.linspace(-half, half, 40)
    lines = []
    for j in range(3):
        y = h * (.22 - .05 * j) + h * .07 * np.sin(x * 5 / w + r.uniform(0, 6)) + h * .035 * np.sin(x * 21 / w + r.uniform(0, 6))
        lines.append(np.stack([x, np.clip(y, -h / 2 + .06, h / 2 - .06)], 1))
    c = np.array((half * .55, -h * .24))
    for i in range(8):
        a, q = TAU * i / 8, h * (.17 if i % 2 == 0 else .10)
        lines.append([c, c + q * np.array((math.cos(a), math.sin(a)))])
    lines.append(np.array(P.arc(*c, h * .11, 0, 360, 20)))
    lines.append(np.array([(-half * .8, -h * .30), (-half * .45, -h * .16), (-half * .1, -h * .22), (half * .2, -h * .02)]))
    with k.placed((0, 0, .0215)):
        draw(k, lambda: lines, 1, "tar")


def dressing(f):
    for i, (at, face, w, h) in enumerate((((-2.4, .9, -2.45), "+x", 1.5, 1.7), ((3.0, .8, -2.15), "-x", 1.5, 1.8), ((14.4, .7, -9.8), "-z", 2.0, 1.9), ((19.6, .8, -9.8), "-z", 1.8, 1.8), ((-3.6, -1.95, QUAY), "+z", 2.6, 1.3),
                                          ((3.6, -2.0, QUAY), "+z", 2.2, 1.3), ((-21.0, .8, -11.6), "+x", 2.2, 1.9), ((21.0, .6, -5.0), "-x", 2.4, 1.9))):
        k = f.maker(f"net{i}")
        with k.placed(at, FACE[face]):
            net(k, w, h)
    k = f.maker("swags")
    for r in ((3.7, -9.1, 6.3, -5.4), (6.6, -5.2, 9.4, -2.0), (8.8, -9.2, 11.0, -6.2)):
        swag(k, *r, TOP - .34, .26)
    swag(k, 14.9, -4.6, 18.6, -1.0, TOP - .5, .55)
    for i, (at, face, w, h) in enumerate((((-21.0, 1.95, -5.9), "+x", 1.7, 1.05), ((-6.4, DECK + 1.45, 8.05), "+x", 1.1, .75), ((-16.4, 1.55, -5.5), "-x", 1.0, .7), ((-2.8, UP + 1.5, -7.6), "-x", 1.3, .85))):
        k = f.maker(f"chart{i}")
        with k.placed(at, FACE[face]):
            chart(k, w, h)
    for i, (at, w, d, base) in enumerate((((-4.7, DECK, 6.6), 2.0, 1.5, "velvet"), ((-5.0, UP, -4.4), 2.4, 1.8, "plush"), ((-18.2, 0, -5.6), 2.0, 2.4, "plush"), ((-10.2, UP, -8.3), 1.8, 1.3, "velvet"))):
        rug(f.maker(f"rug{i}"), at, w, d, base)
    lights(f.maker("terrace"), (-12.4, 2.86, 1.12), (-2.6, 2.86, 1.12), .16, .55)
    lights(f.maker("market"), (3.2, 2.86, -.62), (12.4, 2.86, -.62), .20, .55)
    k = f.maker("smoked fish")                                       # Fish on rods, high in the smoke.
    for z in (-13.0, -12.5, -11.9):
        k.tube([(-1.68, 2.50, z), (.4, 2.49, z), (2.48, 2.50, z)], .016, "shake", 6)
        for x in np.arange(-1.45, 2.4, .27):
            if abs(x - .4) > .3:
                with k.placed((x, 2.31, z + k.r.uniform(-.01, .01)), turn=rot_y(k.r.uniform(60, 120)) @ rot_z(90)):
                    fish(k, k.r.uniform(.30, .36), "bronze")
    k = f.maker("washing")
    P.washing(k, (-9.6, 5.25, -9.85), (-10.6, 5.3, -13.6), cloths=3)
    P.washing(k, (6.8, 5.3, -9.85), (7.4, 5.3, -13.6), cloths=3)
    k = f.maker("grass")
    for axis, sign, at, a, b, foot, top, _ in f.surface.runs(lambda c: c[7].split(":")[0] in ("plaster", "masonry", "siding")):
        mid = np.zeros(3)
        mid[axis], mid[2 - axis], mid[1] = at + sign * .2, (a + b) / 2, foot + .4
        if top - foot < .4 or b - a < .6 or f.room_at(mid) or not f._on_floor(axis, sign, at, (a + b) / 2, foot) or abs(foot) > .1 or mid[2] > -9.6:
            continue
        for u in np.arange(a + .2, b - .2, 1.1):
            if k.r.random() < .55:
                p = np.zeros(3)
                p[axis], p[2 - axis], p[1] = at + sign * .10, u + k.r.uniform(-.3, .3), foot
                P.grass(k, p, k.r.integers(3, 6), .09, .22)


# ---------------------------------------------------------------- beyond the rocks


def distance(f):
    """The bay with its boats, the rest of the town, and the far shore. Nobody gets there."""
    k = f.maker("distance")
    q, s = k.r, 430
    calm = lambda x, z: np.clip(np.minimum(72 - np.abs(x), 62 - z) / 12, 0, 1)  # So that the waves meet the flat sea far out.
    wave = lambda x, z: SEA + calm(x, z) * (.035 * np.sin(x * 1.1 + .6 * np.sin(z * .7)) * np.sin(z * 1.7 + .4 * np.sin(x * .5)) + .03 * np.sin(x * .47 + z * .8) + .02 * np.sin(z * 2.9 - x * .9))
    for x0, x1, z0, z1 in [(a, a + 24, 16.7, 62) for a in range(-72, 72, 24)] + [(21.45, 46, QUAY, 17), (46, 72, QUAY, 17), (-46, -21.45, QUAY, 17), (-72, -46, QUAY, 17)]:
        x, z = np.meshgrid(np.linspace(x0, x1, round((x1 - x0) / .8) + 1), np.linspace(z0, z1, round((z1 - z0) / .55) + 1))
        k.grid(np.stack([x, wave(x, z), z], -1), "sea", np.stack([x, z], -1), flip=True)
    for x0, x1, z0, z1 in ((-s, -72, -60, 62), (72, s, -60, 62), (-s, 0, 62, s), (0, s, 62, s)):
        k.quad((x0, SEA, z1), (x1, SEA, z1), (x1, SEA, z0), (x0, SEA, z0), "sea")
    for i in range(46):                                             # Rocks on the sea's side of the wall.
        e = q.uniform(.5, 1.0)
        rock(k, (-22 + 44 * (i + q.uniform(0, 1)) / 46, SEA + .1, 17.3 + q.uniform(0, 1.3)), np.array((e, e * q.uniform(.5, .8), e * q.uniform(.7, 1))), "mossy" if i % 3 else "stone")
    for side in (-1, 1):                                            # The quay goes on along the bay, with more houses.
        a, b = sorted((side * 21.45, side * 80))
        k.quad((a, -.01, QUAY), (b, -.01, QUAY), (b, -.01, -40), (a, -.01, -40), "paving:warm")
        k.quad((a, SEA - .3, QUAY), (b, SEA - .3, QUAY), (b, -.01, QUAY), (a, -.01, QUAY), "masonry")
        for i in range(12):
            e = q.uniform(.5, 1.1)
            rock(k, (side * (22.2 + i * 1.3), SEA + .05, QUAY + q.uniform(.3, 1.4)), np.array((e, e * .7, e * .9)), "mossy")
        x = side * 26.5
        while abs(x) < 78:
            w = q.uniform(5, 7.5)
            x += side * w / 2
            far_house(k, x, 0, q.uniform(-11, -8), w, q.uniform(5, 8), 7, near=abs(x) < 50, side=-side if abs(x) < 34 else 0)
            x += side * (w / 2 + q.uniform(.2, 2))
    for row in range(4):                                            # The town climbs the hill behind the lane.
        x = -64 + q.uniform(0, 5)
        while x < 64:
            w = q.uniform(5, 8)
            far_house(k, x + w / 2, row * 3.4 - 1, -28 - row * 9 + q.uniform(-1.5, 1.5), w, q.uniform(6.4, 9), 6.5, foot=2.5)
            x += w + q.uniform(.3, 3.4)

    def under(town, beside, behind):
        """Heights for a hill with houses on it: `town(z)` under them. Further `beside` and `behind` them, from 0 to 1, it is as wild as it likes."""
        def shaped(x, y, z):
            wild = np.clip(np.maximum(beside(x), behind(z)), 0, 1)
            return town(z) + (y - town(z)) * wild * wild * (3 - 2 * wild)
        return shaped
    P.hill(k, (0, -8, -86), 190, 62, 44, "far:hill", 3, under(lambda z: np.maximum((-28 - z) / 9 * 3.4, 0) - .7, lambda x: (np.abs(x) - 68) / 16, lambda z: (-60 - z) / 24))
    boats(f)
    # Over the water: a small town, and a lighthouse on the last rock, near the evening sun.
    for i in range(40):
        x = -46 + i * 3.4 + q.uniform(-1, 1)
        far_house(k, x, SEA + q.uniform(-.6, .6) + 1.2 * (i % 3), 132 + 6 * (i % 3) + q.uniform(-1, 1), q.uniform(4, 5.5), q.uniform(4.5, 7), 5, (-1,), foot=1.6)
    beside, behind = lambda x: np.abs(x - 22) / 50 - 1.5, lambda z: (z - 149) / 50
    shores = {0: under(lambda z: SEA + .3 + np.where(z > 128, .2, .6) * (z - 128), beside, behind),  # The first hill carries the town and begins under water, in front of it.
              1: under(lambda z: SEA - 3 + 0 * z, beside, behind)}                                    # The second stays below the first there.
    for seed, (cx, cz, wide, deep, high, mat) in enumerate(((20, 196, 130, 72, 26, "far:hill"), (150, 190, 120, 80, 44, "far:hill"), (-190, 60, 80, 90, 30, "far:hill"), (210, 40, 90, 110, 46, "far:hill"), (60, 400, 300, 70, 62, "far:haze"),
                                                            (-230, 380, 200, 70, 34, "far:haze"))):
        P.hill(k, (cx, SEA - 2, cz), wide, deep, high, mat, seed + 5, shores.get(seed))
    x, z = -84, 104
    for i in range(16):
        e = q.uniform(2.2, 5)
        rock(k, (x + q.uniform(-9, 9), SEA + .2, z + q.uniform(-6, 6)), np.array((e, e * .6, e)), "stone")
    with k.placed((x, SEA + 2, z)):
        k.lathe([(2.6, 0), (2.3, 3.5), (2.1, 6)], "plaster:cream", sides=20)
        k.lathe([(2.1, 6), (1.9, 8.5), (1.75, 10.5)], "red", sides=20)
        k.lathe([(1.75, 10.5), (1.6, 13), (1.5, 15)], "plaster:cream", sides=20)
        k.turned([(1.5, 15), (2.1, 15.3), (2.1, 15.6), (1.2, 15.65)], "driftwood", sides=20, sharp=(1, 2))
        k.lathe([(1.1, 15.6), (1.1, 17.6)], "glow", sides=14)
        k.lathe([(1.5, 17.6), (1.4, 17.8), (.7, 18.8), (0, 19.4)], "red", sides=16)


def far_house(k, x, y, z, w, h, d, ways=(1,), near=False, side=0, foot=0.0):
    """A house of the town, with windows towards the bay. `ways` are the sides along Z that have them.

    A `near` one has shutters with some depth, stones along its foot and a cornice, and perhaps windows on a `side` along X as well.
    On a slope the walls go down `foot` metres further, so that no house hangs over the ground below it.
    """
    k.block((w, h + foot, d), (x, y + (h - foot) / 2, z), ("plaster:cream", "plaster:ochre", "plaster:rose", "plaster:apricot", "plaster:blue")[k.r.integers(0, 5)], .05, skip="-y")
    north = -1 in ways                                               # These get their windows below, not the two that a roof brings along.
    P.far_house_top(k, x, y, z, w, h, d, 0 if north else 2)
    if north:
        k.r.uniform(size=4)                                          # As many as those two would have used, so that the town stays the same.
    colour = ("teal", "blue", "olive", "red")[int(abs(x)) % 4]
    if near:
        for yaw, wide, deep in ((0, w, d), *(((90 * side) % 360, d, w),) * bool(side)):
            with k.placed((x, y, z), yaw):
                n = max(2, round(wide / 1.9))
                for j in range(max(1, int((h - 1) // 2.6))):
                    for i in range(n):
                        with k.placed((wide * ((i + .5) / n - .5), 1.1 + 2.6 * j, deep / 2)):
                            P.closed_window(k, .8, 1.15, colour, glow=k.r.random() < .2, open_=k.r.random() < .75, far=True)
                with k.placed((-wide / 2, 0, deep / 2)):
                    P.foot_stones(k, wide)
                with k.placed((-wide / 2, h - .35, deep / 2)):
                    P.band(k, wide)
        return
    for s in ways:
        n = max(2, round(w / 1.9))
        for j in range(max(1, int((h - 1) // 2.6))):
            for i in range(n):
                cx, cy, e = x + w * ((i + .5) / n - .5), y + 1.1 + 2.6 * j, z + s * (d / 2 + .02)
                k.face([(cx - .38, cy, e), (cx + .38, cy, e), (cx + .38, cy + 1.15, e), (cx - .38, cy + 1.15, e)], "glow" if k.r.random() < .18 else "pane", normal=(0, 0, s))
                for q in (-1, 1):
                    k.face([(cx + q * .60 - .20, cy, e), (cx + q * .60 + .20, cy, e), (cx + q * .60 + .20, cy + 1.15, e), (cx + q * .60 - .20, cy + 1.15, e)], colour, normal=(0, 0, s))


def boats(f):
    """Fishing boats at anchor, and sails further out."""
    for i, (x, z, yaw, L, colours) in enumerate(((-14.5, 21.4, 14, 5.6, ("tar", "teal", "teal", "white", "cherry")), (1.5, 24.0, -20, 6.4, ("tar", "cobalt", "cobalt", "cobalt", "white")), (13.0, 21.0, 32, 5.2, ("tar", "sun", "sun", "white", "teal")),
                                                 (27.5, 12.0, 80, 5.8, ("tar", "cherry", "cherry", "white", "cobalt")), (-29, 11.0, 100, 6.0, ("tar", "white", "white", "teal", "teal")), (-6, 38.0, 60, 6.6, ("tar", "cherry", "white", "white", "teal")))):
        k = f.maker(f"boat{i}")
        with k.placed((x, SEA - .42, z), turn=rot_y(yaw) @ rot_z(1.5 * (-1) ** i)):
            W, H = L * .34, L * .24
            clinker(k, L, W, H, colours, .34)
            k.block((L * .24, H * .95, W * .52), (-L * .20, H * 1.18, 0), colours[-1] if colours[-1] != "white" else "honey", .03, skip="-y", grain="x")
            k.block((L * .29, .07, W * .62), (-L * .20, H * 1.68, 0), "white", .02, grain="x")
            for s in (-1, 1):
                k.quad((-L * .28, H * 1.25, s * (W * .26 + .004)), (-L * .12, H * 1.25, s * (W * .26 + .004)), (-L * .12, H * 1.55, s * (W * .26 + .004)), (-L * .28, H * 1.55, s * (W * .26 + .004)), "pane", normal=(0, 0, s))
            mast = L * .82
            k.lathe([(.06, H * .8), (.045, mast), (0, mast + .02)], "driftwood", (L * .10, 0, 0), 8)
            k.beam((L * .10, H * 1.55, 0), (-L * .34, H * 2.35, 0), .06, .06, "driftwood", .01)
            for a, b in (((L * .10, mast - .05, 0), (L * .49, H * 1.30, 0)), ((L * .10, mast - .05, 0), (-L * .48, H * 1.25, 0)), ((L * .10, mast * .9, 0), (-L * .34, H * 2.35, 0))):
                k.tube([a, tuple((np.array(a) + b) / 2 - (0, .04, 0)), b], .011, "rope", 4)
    k = f.maker("sails")
    for x, z, s in ((-34, 74, 1), (26, 92, 1.2), (-70, 128, 1.3), (64, 66, 1)):
        with k.placed((x, SEA, z), 25 if x < 0 else -30, scale=(s, s, s)):
            k.block((6, .9, 1.8), (0, .4, 0), "tar", .3, grain="x")
            k.lathe([(.08, .5), (.05, 8.6)], "driftwood", (.6, 0, 0), 7)
            for c in ([(.4, 1.3, 0), (.5, 8.3, 0), (-3.0, 1.5, 0)], [(.8, 1.3, 0), (.7, 7.8, 0), (3.0, 1.2, 0)]):
                k.face(c, "paper", normal=(0, 0, 1))
                k.face(c, "paper", normal=(0, 0, -1))
