"""The finished rats' kitchen: the room, what is inside its walls, the window and the slopes. Everything is ten times life size.

The fitted furniture is in scullery_fittings.py, what stands about in scullery_things.py.
"""
import math

import numpy as np

import scullery_fittings as fittings
import scullery_things as things
from builder import Finish, bounds_any
from kitchen import COOKER, FAR_E, FAR_N, FAR_W, FRIDGE, HOB, LARDER, SHELF, SILL, TOP, WORK
from mesh import rot_x, rot_y, rot_z
from parts import two_sided
from scullery_kit import (CORNICE, OUT, SKIRTING, cloth, crumbs, drift, frame, icicle, knob, loop, moulding, printed, raised, scattered, screw, sheet)
from scipy.spatial.transform import Rotation

W, E, N, S = -20.0, 20.0, -18.0, 18.0
STRUCTURE = ("lino", "wall", "ceiling", "fridge", "cupboard", "worktop", "cooker", "larder", "under ramp", None)
BRICK_FACES = {(2, 1): -20.9, (0, -1): 22.9, (0, 1): -23.9}   # The outer shell of the hollow walls, seen from inside them.
SINK = (-9.6, -16.6, -4.0, -12.6)


def inside(p, box, slack=0.0):
    x0, z0, x1, z1 = box
    return x0 + slack < p[0] < x1 - slack and z0 + slack < p[2] < z1 - slack


def look(s, axis, sign, p):
    """What a piece of a wall, a floor or a large cupboard is covered with. `p` lies a little in front of it."""
    part = s.get("part")
    if part == "lino":
        return "oakwood:raw" if axis == 1 and sign > 0 and not (W < p[0] < E and p[2] > N) else None if axis == 1 and sign > 0 else "soot"
    if part == "ceiling":
        return "plaster:white" if axis == 1 else "plaster:cream"
    if part == "wall":
        if inside(p, LARDER) and p[1] < 18:
            return "wallpaper"
        if W < p[0] < E and N < p[2] < S:
            return "plaster:mint"
        if not (FAR_W < p[0] < FAR_E and FAR_N < p[2] < 18.6):
            return "plaster:cream"
        if -6 < p[0] < 6 and SILL < p[1] < 21 and p[2] < -17.9:
            return "plaster:mint"
        if axis == 1:
            return "oakwood:raw"
        at = BRICK_FACES.get((axis, sign))
        return "plaster:mortar" if at is not None and abs(p[axis] - .05 * sign - at) < .02 else "plaster:dusty"
    if part == "fridge":
        return "frost" if inside(p, FRIDGE, .02) else "inox"
    if part == "cupboard":
        if inside(p, SINK, -.02) and p[1] > 6.3:
            return "inox"
        return "oakwood" if axis == 2 and sign > 0 and p[2] > -11.42 or p[0] > 9.55 or p[0] < -11.35 else "oakwood:inside"
    if part == "worktop":
        return "inox"
    if part == "cooker":
        return "enamel:oven" if 12.55 < p[0] < 18.85 and 3.35 < p[1] < 8.25 and p[2] < -9.95 else "inox"
    if part == "larder":
        if inside(p, LARDER, .05):
            return "cherrywood:inside" if axis == 1 else "wallpaper"
        return "cherrywood"
    if part == "under ramp":
        return "oakwood:raw" if s["look"] == "planks" and axis == 1 and sign < 0 else None
    if part is None and s["look"] == "planks":
        return "oakwood:raw"
    return None


def build(layout):
    f = Finish(layout, [(W, N, E, S, 0, TOP, "lino")], {})
    f.surfaces(look, covers=lambda s: s.get("part") in STRUCTURE)
    lino(f)
    in_the_walls(f)
    trims(f)
    window(f)
    outside(f)
    slopes(f)
    lamps(f)
    fittings.build(f)
    things.build(f)
    return f


# ---------------------------------------------------------------- the floor

def lino(f):
    """Tiles of 33 centimetres, each a different part of the sheet, a few of them lifted or cracked."""
    k = f.maker("lino")
    step = (E - W) / 12
    hidden = [(FRIDGE[0], FRIDGE[1], FRIDGE[2], FRIDGE[3]), (-11.4, -18, 9.6, -11.4), COOKER, LARDER]
    for i in range(12):
        for j in range(11):
            x0, z0 = W + i * step, N + j * step
            x1, z1 = x0 + step, min(z0 + step, S)
            if any(h[0] <= x0 + .01 and h[1] <= z0 + .01 and h[2] >= x1 - .01 and h[3] >= z1 - .01 for h in hidden):
                continue
            light = (i + j) % 2
            top = .006 if light else 0
            m = ((x0 + x1) / 2, top - .04, (z0 + z1) / 2)
            k.block((x1 - x0 - .014, .08, z1 - z0 - .014), m, "linolight" if light else "linodark", .016, grain="xz"[int(k.r.integers(2))], skip="-y",
                    turn=rot_y(k.r.uniform(-.12, .12)) @ rot_x(k.r.uniform(-.05, .05)))
    k.quad((W - .4, -.03, S), (E + .4, -.03, S), (E + .4, -.03, N - .4), (W - .4, -.03, N - .4), "soot")
    clear = lambda x, z: not any(h[0] < x < h[2] and h[1] < z < h[3] for h in hidden) and not (abs(x) < 6 and abs(z) < 7 and k.r.random() < .7)
    for mat, n, low, high, fine in (("crust", 260, .04, .13, 1), ("cardboard:white", 90, .03, .07, 1), ("crust", 40, .12, .24, 2)):
        at = scattered(k, W + .2, -11.2, E - .2, S - .2, .006, n, clear)
        crumbs(k, at, k.r.uniform(low, high, n), mat, fine)
    # Crumbs collect along the foot of the furniture and in the gap beside the cooker.
    at = [(k.r.uniform(-11, 9.4), .006, -11.3 + abs(k.r.normal(0, .3))) for _ in range(110)] + [(k.r.uniform(9.75, 11.3), .006, k.r.uniform(-17.8, -10)) for _ in range(120)]
    at += [(k.r.uniform(11.5, 19.8), .006, -9.8 + abs(k.r.normal(0, .3))) for _ in range(60)] + [(8.5 - abs(k.r.normal(0, .3)), .006, k.r.uniform(6.8, 17.8)) for _ in range(50)]
    crumbs(k, at, k.r.uniform(.05, .17, len(at)), "crust")
    # Fluff.
    for _ in range(9):
        x, z = k.r.uniform(9.9, 11.2), k.r.uniform(-17.6, -11)
        for _ in range(7):
            a = k.r.uniform(0, 6.28, 4)
            k.tube(loop([(x + .22 * math.cos(q) * k.r.uniform(.4, 1.1), .05 + .14 * k.r.random(), z + .22 * math.sin(q) * k.r.uniform(.4, 1.1)) for q in a], 3), .012, "soot", 3)


# ---------------------------------------------------------------- what the rats see: brick, laths, pipes and wires

def in_the_walls(f):
    bricks(f)
    laths(f)
    k = f.maker("in the walls")
    holes = [o for o in MOUSE_HOLES]
    for x, y, z, yaw, w, h, t in holes:
        with k.placed((x, y, z), yaw):
            gnawed(k, w, h, t)
    # Copper pipes and a cable run behind the sink, and through the east wall.
    pipes = [([(-6.0, 8.1, -20.55), (4.0, 8.1, -20.55), (4.4, 7.8, -20.55), (4.4, 1.2, -20.55), (4.8, .8, -20.55), (11.4, .8, -20.55)], .17),
             ([(22.55, 6.1, -7.6), (22.55, 6.1, 17.2)], .2), ([(22.55, 5.55, -7.6), (22.55, 5.55, 17.2)], .2), ([(-23.6, 3.9, 13.4), (-23.6, 16.2, 13.4)], .2)]
    for pts, r in pipes:
        k.tube(_rounded(pts, .4), r, "inox:copper", 10)
        for a, b in zip(pts, pts[1:]):
            a, b = np.array(a), np.array(b)
            for t in np.arange(1.2, np.linalg.norm(b - a) - .6, 3.4):
                p = a + (b - a) / np.linalg.norm(b - a) * t
                d = (b - a) / np.linalg.norm(b - a)
                k.tube([p - d * .16, p + d * .16], r * 1.35, "inox", 10, caps=True)
    for pts, mat in (([(20.75, 2.9, 11.2), (20.8, 5.9, 7.5), (20.78, 5.0, 3.0), (20.8, 6.1, -1.0), (20.78, 5.6, -5.6)], "enamel:red"), ([(20.8, 6.2, 11.2), (20.85, 6.25, 4.0), (20.8, 5.7, 0), (20.85, 6.3, -5.6)], "soot"),
                     ([(-6.0, 10.2, -18.75), (-3, 10.6, -18.72), (0, 9.7, -18.75), (4.0, 10.4, -18.72)], "soot"), ([(-20.75, 5.4, 6.0), (-20.8, 8.4, 9.0), (-20.75, 9.0, 12.0), (-20.8, 12.6, 17.2)], "soot")):
        k.tube(loop(pts, 7), .075, mat, 6)
    nest(f)


MOUSE_HOLES = [(10.75, 0, N, 0, 1.7, 2.6, .5), (E, 0, -.3, -90, 1.8, 2.6, .5), (E, .4, 9.8, -90, 1.6, 2.5, .5), (E, 3.4, -12.8, -90, 1.6, 2.4, .5), (W, 0, 13.8, 90, 1.6, 2.5, .5), (W, SHELF, 16.6, 90, 1.6, 2.4, .5),
               (2.4, 5, -17.6, 0, 1.6, 2.3, .4), (-4.9, WORK, N, 0, 1.6, 2.1, .5), (12.35, HOB, N, 0, 1.5, 2.3, .5)]


def gnawed(k, w, h, t):
    """A hole that rats have made in plaster, seen from the room: a ragged edge, broken plaster and the ends of the laths."""
    r = k.r
    for s in (-1, 1):                    # The upper corners, never gnawed away quite as far.
        n = 5
        a = np.linspace(0, math.pi / 2, n)
        c = .42
        P = np.array([(s * (w / 2 - c + c * math.sin(q)), h - c + c * math.cos(q)) for q in a]) + r.uniform(-.03, .03, (n, 2))
        P[0], P[-1] = (s * (w / 2 - c), h), (s * w / 2, h - c)
        for z, nz in ((.02, 1), (-t, -1)):
            for p, q in zip(P, P[1:]):
                k.face([(*p, z), (*q, z), (s * (w / 2 + .01), h + .01, z)], "plaster:mint", normal=(0, 0, nz))
        for p, q in zip(P, P[1:]):
            m = np.array([*(p + q), 0]) / 2
            k.quad((*p, .02), (*q, .02), (*q, -t), (*p, -t), "plaster:dusty", normal=(np.array([0, h * .4, 0]) - m))
    spots = [(s * (w / 2 + r.uniform(.02, .10)), y) for s in (-1, 1) for y in np.arange(.15, h - .2, .27)] + [(x, h + r.uniform(.02, .1)) for x in np.arange(-w / 2 + .1, w / 2, .27)]
    for x, y in spots:                   # Bare filler where the paint came off.
        k.block((r.uniform(.24, .44), r.uniform(.24, .44), .10), (x, y, .015), "plaster:dusty", .03, turn=rot_z(r.uniform(0, 90)), wonk=.12, skip="-z")
    for s in (-1, 1):
        for y in np.arange(.35, h - .3, .52):
            k.block((r.uniform(.10, .26), .30, .10), (s * (w / 2 - .02), y, -t * .55), "oakwood:raw", .02, wonk=.1, grain="x")
    n = 26
    crumbs(k, [(r.normal(0, w * .42), 0, abs(r.normal(0, .45))) for _ in range(n)], r.uniform(.06, .22, n), "plaster:dusty")


def bricks(f):
    """The outer wall seen from inside: bricks of 21 by 6.5 centimetres, ten times as large."""
    k = f.maker("bricks")
    long, high, gap = 2.1, .65, .10
    for axis, sign, at, a0, a1, b0, b1, mat, _ in list(f.surface.cells):
        if mat != "plaster:mortar":
            continue
        (u0, u1), (v0, v1) = ((b0, b1), (a0, a1)) if axis == 0 else ((a0, a1), (b0, b1))
        for row in range(int(v0 // (high + gap)), int(v1 // (high + gap)) + 1):
            y0, y1 = max(v0, row * (high + gap)), min(v1, row * (high + gap) + high)
            if y1 - y0 < .08:
                continue
            shift = (row % 2) * (long + gap) / 2
            for c in range(int((u0 - shift) // (long + gap)), int((u1 - shift) // (long + gap)) + 1):
                x0, x1 = max(u0, c * (long + gap) + shift), min(u1, c * (long + gap) + shift + long)
                if x1 - x0 < .08:
                    continue
                r = np.random.default_rng(abs(hash((axis, row, c))) % 2**32)
                deep = r.uniform(.05, .09)
                p = np.zeros(3)
                p[1], p[2 - axis], p[axis] = (y0 + y1) / 2, (x0 + x1) / 2, at + sign * deep / 2
                size = (x1 - x0, y1 - y0, deep)
                yaw = {(2, 1): 0, (0, 1): 90, (0, -1): 270}[axis, sign]
                k.block(size, p, ("plaster:brick", "plaster:brick", "plaster:brick dark", "plaster:brick pale")[r.integers(4)], .03, turn=rot_y(yaw), skip="-z", grain="x")


def laths(f):
    """The back of the plaster of the room: thin strips of wood with plaster squeezed out between them."""
    k = f.maker("laths")
    for axis, sign, at, a0, a1, b0, b1, mat, _ in list(f.surface.cells):
        if mat != "plaster:dusty" or axis == 1:
            continue
        room_side = axis == 2 and sign < 0 and abs(at + 18.5) < .02 or axis == 0 and abs(abs(at) - 20.5) < .02 and sign == (1 if at > 0 else -1)
        if not room_side:
            continue
        (u0, u1), (v0, v1) = ((b0, b1), (a0, a1)) if axis == 0 else ((a0, a1), (b0, b1))
        for row in range(int(v0 // .5), int(v1 // .5) + 1):
            y0, y1 = max(v0, row * .5), min(v1, row * .5 + .40)
            if y1 - y0 < .06:
                continue
            p = np.zeros(3)
            p[1], p[2 - axis], p[axis] = (y0 + y1) / 2, (u0 + u1) / 2, at + sign * .03
            k.block((u1 - u0, y1 - y0, .06), p, "oakwood:raw", .012, turn=rot_y({(2, -1): 180, (0, 1): 90, (0, -1): 270}[axis, sign]), skip="-z-x+x", grain="x")
            if row % 2 and u1 - u0 > 1:   # A wisp of plaster that ran through the gap.
                n = max(1, int((u1 - u0) / 1.6))
                q = np.repeat(p[None], n, 0)
                q[:, 1], q[:, 2 - axis], q[:, axis] = y1 + .04, k.r.uniform(u0 + .2, u1 - .2, n), at + sign * .06
                crumbs(k, q, k.r.uniform(.14, .34, n), "plaster:dusty")


def nest(f):
    """Where the rats live: a stamp on the wall, a cotton reel, a row of coloured bulbs and buttons for plates."""
    k = f.maker("nest")
    with k.placed((22.84, 2.6, 13.2), -90):
        sheet(k, "stamp", 1.05, 1.3, (0, 0, .03), tilt=-3)
        frame(k, -.68, -.8, .68, .8, .13, .1, "cherrywood", .03)
    with k.placed((22.84, 3.5, 9.4), -90):
        sheet(k, "card", 1.9, 1.4, (0, 0, .03), .16, tilt=4)
        for x in (-.8, .8):
            screw(k, x, .55, .02, .07, "inox:copper", 30)
    with k.placed((20.52, 3.6, 13.2), 90):
        sheet(k, "gingham", 1.6, 1.5, (0, 0, .04), .2, tilt=-2)
    with k.placed((22.5, 0, 14.55)):      # The reel stands beside the bed, against the wall.
        reel(k, .36, .8, "enamel:red")
    with k.placed((22.62, 0, 13.6)):
        reel(k, .26, .52, "enamel:sun")
    wire = loop([(20.62, 5.6, 6.6), (20.62, 4.9, 8.4), (20.62, 5.5, 10.2), (20.62, 4.8, 12.6), (20.62, 5.7, 15.0), (20.62, 5.1, 17.3)], 9)
    k.tube(wire, .03, "enamel:leaf", 5)
    for i, p in enumerate(wire[3::5]):
        fairy(k, p, ("glow", "glow:red", "glow:green", "glow:blue")[i % 4])
    for i, (x, z) in enumerate(((21.0, 16.9), (21.55, 17.1), (20.9, 16.3))):
        k.lathe([(.26, 0), (.27, .05), (.22, .08), (.20, .05), (0, .05)], ("enamel:sky", "enamel:cream", "enamel:red")[i], (x, 0, z), 18)
        for a in range(4):
            t = a * math.pi / 2 + .78
            k.lathe([(.035, .051), (0, .052)], "soot", (x + .07 * math.cos(t), 0, z + .07 * math.sin(t)), 8)
    with k.placed((21.7, .004, 14.9), 0):
        rag = [[(x, .012 + .012 * math.sin(x * 5 + z * 3), z) for x in np.linspace(-.75, .75, 9)] for z in np.linspace(1.1, -1.1, 9)]
        cloth(k, rag, "weave:red", thick=.006)


def reel(k, r, h, thread):
    k.turned([(r, 0), (r, h * .10), (r * .60, h * .16), (r * .60, h * .84), (r, h * .90), (r, h), (0, h)], "oakwood", sharp=(1, 2, 3, 4, 5), sides=20)
    k.lathe([(r * .62, h * .16), (r * .86, h * .20), *[(r * (.88 + .02 * (i % 2)), h * (.20 + .60 * i / 14)) for i in range(15)], (r * .62, h * .84)], thread, sides=20)
    k.lathe([(r * .22, h + .004), (0, h + .005)], "soot", sides=10)


def fairy(k, p, mat):
    """A small coloured lamp on a wire."""
    k.lathe([(.05, -.02), (.055, -.12), (.05, -.13)][::-1], "enamel:leaf", p, 8)
    k.lathe([(0, -.38), (.035, -.34), (.07, -.25), (.075, -.18), (.05, -.12)], mat, p, 10)


def _rounded(points, r):
    """A line with its corners rounded off."""
    P = [np.array(p, "f8") for p in points]
    out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        q = min(r, np.linalg.norm(a - b) / 2.01, np.linalg.norm(c - b) / 2.01)
        for t in np.linspace(0, 1, 5):
            out.append(b + u * q * (1 - t) ** 2 + v * q * t ** 2)
    return np.array([*out, P[-1]])


# ---------------------------------------------------------------- mouldings, tiles and what is on the walls

def trims(f):
    k = f.maker("trims")
    with k.placed((8.6, 0, S), 180):
        moulding(k, 28.6, SKIRTING, "cherrywood")
    with k.placed((9.6, 0, N), 0):
        moulding(k, .28, SKIRTING, "cherrywood")
    for at, yaw, long in (((W, TOP, N), 0, 40), ((W, TOP, S), 90, 36), ((8.6, TOP, S), 180, 28.6), ((E, TOP, N), 270, 24.6)):
        with k.placed(at, yaw):
            for a in np.arange(0, long, 6):
                with k.placed((a, 0, 0)):
                    moulding(k, min(6, long - a), CORNICE, "plaster:white", ends=False)
    # White tiles over the worktop and the cooker. One is gone, and one is cracked.
    k = f.maker("tiles")
    gone = [((-5.7, -4.1), (WORK, 11.1)), ((11.6, 13.1), (HOB, 11.7))]
    wide, high = 1.6, 1.08
    for row in range(3):
        y = WORK + row * high
        for i in range(-1, 20):
            x0, x1 = -11.4 + i * wide + (row % 2) * wide / 2, -11.4 + (i + 1) * wide + (row % 2) * wide / 2
            x0, x1 = max(x0, -11.4), min(x1, 20)
            y0, y1 = y if x0 < 11.3 else max(y, HOB), y + high
            if y1 > SILL - .3 and x0 < 6.6 and x1 > -6.6:
                y1 = SILL - .3 if x1 > -6.6 and x0 < 6.6 else y1
            if x1 - x0 < .1 or y1 - y0 < .12:
                continue
            for (a, b), (c, d) in gone:
                if x0 < b and x1 > a and y0 < d and y1 > c:
                    if x0 < a:
                        x1 = a
                    elif x1 > b:
                        x0 = b
                    else:
                        x1 = x0
            if x1 - x0 < .1:
                continue
            k.block((x1 - x0 - .05, y1 - y0 - .05, .09), ((x0 + x1) / 2, (y0 + y1) / 2, N + .035 + k.r.uniform(-.006, .006)), "enamel:cream" if k.r.random() > .13 else "enamel:sage", .03, skip="-z",
                    grain="x", turn=rot_y(k.r.uniform(-.25, .25)))
    for x in (-3.72, 13.7):              # A strip of the tile's own glaze where it broke.
        for i in range(5):
            k.block((k.r.uniform(.14, .3), k.r.uniform(.12, .26), .07), (x + (.0 if x < 0 else -.55) + k.r.uniform(-.25, .1), WORK + .3 + i * .42 + .4 * (x > 0), N + .03), "enamel:cream", .02, turn=rot_z(k.r.uniform(0, 90)), wonk=.12, skip="-z")
    drawn = {}
    for s in f.layout.drawn:
        drawn.setdefault(s.get("part"), []).append(s)
    k = f.maker("wainscot")
    for s in drawn["wainscot"]:
        (w, h, d), (x, y, z) = s["size"], s["at"]
        east = x > 0
        with k.placed((E if east else W, y, z), 270 if east else 90):
            wainscot(k, d, h, y == 0)
    for s in drawn["door frame"]:
        d, z = s["size"][2], s["at"][2]
        with k.placed((W, 0, z), 90):
            for side in (-1, 1):
                with k.placed((side * (d / 2 - .5), 0, 0)):
                    k.block((1.0, 1.5, .44), (0, .75, .22), "cherrywood", .04, skip="-z-y", grain="y")
                    k.block((.92, 18.0, .26), (0, 10.5, .13), "cherrywood", .05, skip="-z-y", grain="y")
                    for q in (-.26, 0, .26):
                        k.block((.12, 18.0, .10), (q, 10.5, .29), "cherrywood", .045, skip="-z-y", grain="y")
            k.block((d + .3, 1.1, .34), (0, 19.1, .17), "cherrywood", .05, skip="-z", grain="x")
            with k.placed((-d / 2 - .3, 20.6, 0)):
                moulding(k, d + .6, [(0, -.95), (.36, -.95), (.4, -.8), (.62, -.45), (.7, -.4), (.7, -.12), (.6, 0), (0, 0)], "cherrywood")
    for s in drawn["kitchen door"]:
        with k.placed((W + .2, s["at"][1], s["at"][2]), 90):
            kitchen_door(k, s["size"][2], s["size"][1])
    for s in drawn["cork board"]:
        with k.placed((E, s["at"][1], s["at"][2]), 270):
            cork_board(k, s["size"][2], s["size"][1])
    for s in drawn["clock"]:
        with k.placed((s["at"][0], s["at"][1], S), 180):
            clock(k, s["size"][0] / 2)
    for s in drawn["ceiling light"]:
        with k.placed((s["at"][0], TOP, s["at"][2])):
            ceiling_light(k, s["size"][0], s["size"][2], s["size"][1])
    for (x, y, z), yaw, kind in (((E, 6.2 + 5.2, 3.0), 270, "none"), ((W, 11.6, 4.0), 90, "switch"), ((8.4, 10.9 + .9, N), 0, "socket"), ((-2, 3.6, S), 180, "socket")):
        with k.placed((x, y, z), yaw):
            if kind != "none":
                wall_plate(k, kind)


def wainscot(k, long, high, foot):
    """Panelling of dark wood up to the height of a chair's back. It faces +Z, its foot in the middle of the origin."""
    k.quad((-long / 2, 0, .03), (long / 2, 0, .03), (long / 2, high - .3, .03), (-long / 2, high - .3, .03), "cherrywood:seam")
    low = 1.14 if foot else 0
    if foot:
        with k.placed((-long / 2, 0, 0)):
            moulding(k, long, SKIRTING, "cherrywood")
    k.block((long, .5, .13), (0, low + .22, .065), "cherrywood", .03, grain="x", skip="-z-x+x")
    k.block((long, .6, .13), (0, high - .62, .065), "cherrywood", .03, grain="x", skip="-z-x+x")
    with k.placed((-long / 2, high, 0)):
        moulding(k, long, [(0, -.42), (.13, -.42), (.18, -.34), (.18, -.24), (.32, -.14), (.36, -.1), (.36, -.03), (.32, 0), (0, 0)], "cherrywood")
    n = max(1, round(long / 2.7))
    step = long / n
    top, bottom = high - .92, low + .47
    for i in range(n + 1):
        w = .5 if 0 < i < n else .42
        x = -long / 2 + i * step + (.21 if i == 0 else -.21 if i == n else 0)
        k.block((w, top - bottom + .04, .13), (x, (top + bottom) / 2, .065), "cherrywood", .03, grain="y", skip="-z-y+y")
    for i in range(n):
        c, w, h = -long / 2 + (i + .5) * step, step - .62, top - bottom - .14
        with k.placed((c, (top + bottom) / 2, .03)):
            k.block((w, .10, h), (0, 0, .0), "cherrywood", .008, turn=OUT, taper=(1 - .5 / w, 1 - .5 / h), grain="z", skip="-y")


def kitchen_door(k, w, h):
    """The oak door of the room, shut. Light comes in under it."""
    k.block((w - .06, h, .10), (0, h / 2, .05), "oakwood:seam", .02, skip="-z")
    for x0, x1, y0, y1 in ((-w / 2 + .03, 0, .1, 6.6), (0, w / 2 - .03, .1, 6.6), (-w / 2 + .03, 0, 6.6, h - .1), (0, w / 2 - .03, 6.6, h - .1)):
        raised(k, x0, y0, x1, y1, "oakwood", .62, .2, .06)
    for x in (-w / 2 + .33, w / 2 - .33):
        k.block((.62, h - .02, .24), (x, h / 2, .16), "oakwood", .05, grain="y", skip="-z")
    k.block((1.0, 3.6, .07), (w / 2 - .95, 8.6, .32), "inox:brass", .05, skip="-z")
    knob(k, w / 2 - .95, 9.3, .34, .56, "inox:brass")
    k.lathe([(.16, 0), (0, .004)], "soot", (w / 2 - .95, 7.75, .36), 14, OUT)
    k.block((.13, .42, .006), (w / 2 - .95, 7.5, .36), "soot", .001, skip="-z")
    for x, y in ((-.36, 7.05), (.36, 7.05), (-.36, 10.15), (.36, 10.15)):
        screw(k, w / 2 - .95 + x, y, .35, .09, "inox:brass", 40 * x)
    for y in (2.4, h - 2.4):
        k.block((.5, 1.8, .05), (-w / 2 + .3, y, .30), "inox:brass", .02, skip="-z")
        k.tube([(-w / 2 + .02, y - .95, .32), (-w / 2 + .02, y + .95, .32)], .13, "inox:brass", 10, caps=True)
    k.quad((-w / 2, -.235, .04), (w / 2, -.235, .04), (w / 2, .0, .04), (-w / 2, .0, .04), "daylight")


def cork_board(k, w, h):
    """Everybody's notes, pinned up."""
    k.quad((-w / 2 + .3, .3, .10), (w / 2 - .3, .3, .10), (w / 2 - .3, h - .3, .10), (-w / 2 + .3, h - .3, .10), "corkboard")
    frame(k, -w / 2, 0, w / 2, h, .46, .30, "oakwood", .07)
    notes = (("note_rules", -5.0, 4.6, 2.5, 3.6, -4), ("note_shop", -2.1, 4.4, 2.3, 3.4, 3), ("wanted", .7, 4.4, 2.6, 3.4, -2), ("poster", 4.1, 4.3, 3.5, 4.9, 2.5),
             ("note_lost", -2.4, 1.55, 1.5, 2.0, 7), ("card", -4.7, 1.6, 2.5, 1.85, 5), ("stamp", .9, 1.5, .95, 1.15, -9))
    pins = ("enamel:red", "enamel:sun", "enamel:sky", "enamel:leaf")
    for i, (name, x, y, a, b, tilt) in enumerate(notes):
        z = .115 + i * .004
        sheet(k, name, a, b, (x, y, z), .30 if b > 2 else .12, tilt=tilt)
        with k.placed((x, y, z), turn=rot_z(tilt)):
            for px in ((0,) if b < 3.5 else (-a * .44, a * .44)):
                k.lathe([(.05, .02), (.05, .10), (.13, .13), (.10, .20), (.09, .34), (.14, .40), (.13, .45), (0, .47)], pins[(i + (px > 0)) % 4], (px, b * .46, 0), 14, OUT)
    for x, y in ((2.0, 1.2), (5.6, 1.0), (6.0, 7.2), (-6.0, 1.0)):
        k.lathe([(.05, .02), (.05, .10), (.13, .13), (.10, .20), (.09, .34), (.14, .40), (.13, .45), (0, .47)], pins[int(abs(x)) % 4], (x, y, .10), 14, OUT)


def clock(k, r):
    """The time is five past four, when the light comes in like this."""
    k.turned([(r * .98, 0), (r, .1), (r, .34), (r * .96, .44), (r * .90, .46), (r * .87, .40), (r * .87, .30)], "enamel:red", sharp=(3,), sides=48, turn=OUT)
    a = np.linspace(0, 2 * math.pi, 41)
    import kitchen_prints as prints
    l, t, rr, b = prints.place("clock")
    c, half = np.array([(l + rr) / 2, (t + b) / 2]), np.array([rr - l, b - t]) / 2 * .985
    P = np.concatenate([[(0, 0, .30)], np.stack([r * .88 * np.cos(a), r * .88 * np.sin(a), 0 * a + .30], 1)])
    uv = np.concatenate([[c], c + np.stack([np.cos(a), -np.sin(a)], 1) * half])
    k.mesh.put("prints", P, np.tile((0, 0, 1), (len(P), 1)), uv, [[0, i, i + 1] for i in range(1, 41)])
    for turn, long, wide, mat in ((-122.5, r * .46, .16, "soot"), (-30, r * .72, .11, "soot"), (-210, r * .78, .035, "enamel:red")):
        with k.placed((0, 0, .33 if long < 1.2 else .36 if wide > .05 else .39), turn=rot_z(turn)):
            k.block((wide, long * 1.18, .025), (0, long * .41, 0), mat, .008, skip="-z", taper=.55)
    k.lathe([(.13, 0), (.12, .08), (0, .09)], "enamel:red", (0, 0, .36), 14, OUT)


def ceiling_light(k, w, d, h):
    k.block((w, .34, d), (0, -.17, 0), "enamel:cream", .08, skip="+y")
    for s in (-1, 1):
        k.block((.5, .42, d * .8), (s * (w / 2 - .3), -.5, 0), "enamel:cream", .08)
        for z in (-d * .22, d * .22):
            k.tube([(s * (w / 2 - .55), -.55, z), (s * (w / 2 - .85), -.55, z)], .22, "inox", 14, caps=True)
    for z in (-d * .22, d * .22):
        k.tube([(-w / 2 + .85, -.55, z), (0, -.55, z), (w / 2 - .85, -.55, z)], .19, "daylight", 14)
    k.tube([(w / 2 - 1.2, -.3, d * .4), (w / 2 - 1.2, -2.4, d * .4)], .02, "linen", 5)
    k.lathe([(0, -.22), (.09, -.14), (.05, 0)], "enamel:cream", (w / 2 - 1.2, -2.4, d * .4), 10)


def wall_plate(k, kind):
    k.block((1.0 if kind == "switch" else 1.5, 1.5 if kind == "switch" else 1.0, .12), (0, 0, .06), "enamel:cream", .05, skip="-z")
    for s in (-1, 1):
        x, y = (0, s * .58) if kind == "switch" else (s * .62, 0)
        screw(k, x, y, .11, .07, "inox", 25 * s)
        if kind == "socket":
            for q in (-.10, .10):
                k.block((.05, .2, .006), (s * .32 + q, .06, .122), "soot", .001, skip="-z")
            k.lathe([(.05, 0), (0, .004)], "soot", (s * .32, -.19, .12), 10, OUT)
    if kind == "switch":
        k.block((.26, .5, .2), (0, .06, .16), "enamel:cream", .03, turn=rot_x(-16))


# ---------------------------------------------------------------- the window and what is behind it

def window(f):
    k = f.maker("window")
    wood = "oakwood:pink"
    x0, x1, y0, y1, z = -6.0, 6.0, SILL, 21.0, -19.19
    with k.placed((0, 0, -19.6)):
        frame(k, x0, y0, x1, y1, .42, .72, wood, .06, back=True)
        for cx in (-3, 3):               # Two sashes with a bar across each.
            frame(k, cx - 2.62, y0 + .38, cx + 2.62, y1 - .38, .42, .46, wood, .06, .04, True)
            k.block((4.5, .30, .36), (cx, 16.25, .27), wood, .06, grain="x", skip="-x+x")
        k.block((.44, y1 - y0 - .8, .62), (0, (y0 + y1) / 2, .32), wood, .06, grain="y", skip="-y+y")
        k.block((.34, .22, .16), (.34, 15.0, .58), "inox:brass", .03)
        k.beam((.36, 15.0, .70), (.36, 16.1, .76), .16, .10, "inox:brass", .04, up=(0, 0, 1))
    for lo, hi in ((-5.4, -.6), (.6, 5.4)):
        for a, b, n in ((-19.45, -19.45, 1), (-19.47, -19.47, -1)):
            c = [(lo, y0 + .7, a), (hi, y0 + .7, a), (hi, y1 - .7, a), (lo, y1 - .7, a)]
            k.face(c, "clear", normal=(0, 0, n))
    k.block((13.2, .30, 3.6), (0, SILL - .142, -18.9), "oakwood:pink", .06, grain="x", skip="-x+x-z")   # The board of the sill, right into the opening.
    k.block((13.0, .5, .22), (0, SILL - .5, -17.88), "oakwood:pink", .05, grain="x", skip="-z")
    with k.placed((0, 0, N)):            # The casing on the wall.
        for s in (-1, 1):
            k.block((.72, y1 - y0 + .2, .26), (s * 6.32, (y0 + y1) / 2 + .1, .12), wood, .06, grain="y", skip="-z")
            k.block((.16, y1 - y0 + .2, .1), (s * 6.32, (y0 + y1) / 2 + .1, .27), wood, .045, grain="y", skip="-z")
        k.block((14.0, .8, .30), (0, y1 + .42, .15), wood, .06, grain="x", skip="-z")
        k.block((14.5, .2, .46), (0, y1 + .92, .23), wood, .06, grain="x", skip="-z")
    # The rod, its ends and the curtains.
    y, zz = 22.35, -17.45
    k.tube([(-8.7, y, zz), (0, y, zz), (8.7, y, zz)], .13, "inox:brass", 12)
    for s in (-1, 1):
        k.lathe([(.12, 0), (.24, .1), (.26, .3), (.14, .46), (.18, .56), (.12, .7), (0, .74)], "inox:brass", (s * 8.7, y, zz), 14, rot_z(-90 * s))
        k.tube([(s * 7.0 * 1.0, y, zz), (s * 7.0, y, -18)], .09, "inox:brass", 8)
        k.block((.5, .9, .08), (s * 7.0, y, -17.95), "inox:brass", .03, skip="-z")
    for s in f.layout.drawn:
        if s.get("part") == "curtain":
            (w, h, d), (x, y0, z0) = s["size"], s["at"]
            curtain(k, x, y0, z0, w, h - .1, -1 if x < 0 else 1)
    crumbs(k, [(k.r.uniform(-5.5, 5.5), SILL, k.r.uniform(-19, -17.5)) for _ in range(24)], k.r.uniform(.04, .1, 24), "crust")


def curtain(k, x, y0, z, w, h, side):
    """Blue cloth in deep folds, tied back at a third of its height."""
    cols, rows, folds = 45, 22, 6
    s, t = np.meshgrid(np.linspace(-1, 1, cols), np.linspace(0, 1, rows))
    tie = .36
    narrow = 1 - .52 * np.exp(-((t - tie) / .11) ** 2) - .10 * (t < tie) * (1 - t / tie) * 0
    wide = np.where(t > tie, 1.0 - .1 * (1 - t), 1.0 + .10 * (tie - t) / tie)
    lean = side * .55 * np.exp(-((t - tie) / .16) ** 2)
    phase = s * folds * math.pi + .5 * np.sin(t * 4)
    z, deep = z + .12, .19 * (.75 + .25 * np.sin(s * 5 + 1)) * (1 - .35 * np.exp(-((t - tie) / .08) ** 2))
    P = np.stack([x + lean + s * w / 2 * narrow * wide, y0 + t * h + .05 * np.cos(phase) * (t < .02), z + deep * np.sin(phase)], -1)
    slack = .20 * np.clip(1 - t / .30, 0, 1) ** 1.3 + .10 * np.clip((t - .45) * 4, 0, 1) * np.clip((.97 - t) * 5, 0, 1)
    along = np.broadcast_to(s * w * 1.1, s.shape)
    uv = np.stack([along, -t * h], -1)
    two_sided(k, P, "weave:blue", uv, .02, slack)
    tp = [(x + lean[8, 0] + math.cos(a) * w * .30, y0 + tie * h + .10 * math.sin(a) - .05, z + math.sin(a) * .36) for a in np.linspace(0, 2 * math.pi, 17)]
    band = np.array([[(p[0], p[1] + q, p[2]) for p in tp[::-1]] for q in (-.22, 0, .22)])
    cloth(k, band, "weave:sun")
    k.tube([(x + side * w * .3, y0 + tie * h, z), (x + side * 1.0, y0 + tie * h + .3, -17.8), (x + side * 1.0, y0 + tie * h + .3, -18)], .05, "weave:sun", 6)
    for i in range(7):
        px = x - w * .44 + i * w * .88 / 6
        a = np.linspace(0, 2 * math.pi, 13)
        k.tube([(px, 22.35 - .06 + .2 * math.cos(q), -17.45 + .2 * math.sin(q)) for q in a], .03, "inox:brass", 5)


def outside(f):
    """A desert evening behind the glass: a fence, a cactus and red rocks, as on the packages in the larder."""
    k = f.maker("outside")
    y = 1.0
    k.quad((-220, y, -22), (220, y, -22), (220, y, -260), (-220, y, -260), "far:sand")
    k.block((13, .4, 2.6), (0, SILL - .35, -22.2), "far:stone", .05, skip="+z")
    for x, z, w, h, d, tiers in ((-62, -190, 58, 62, 30, 4), (28, -215, 46, 74, 30, 4), (84, -230, 30, 48, 26, 3), (-128, -235, 60, 40, 30, 3), (150, -220, 70, 34, 30, 3), (0, -240, 26, 40, 20, 3)):
        base = 0
        for i in range(tiers):           # Layers of rock, each a little narrower, over a foot of rubble.
            hh = h * (.34, .30, .22, .14)[i]
            q = 1.0 - .07 * i
            foot = 1.55 if i == 0 else 1.06
            n = 18
            a = np.linspace(0, 2 * math.pi, n + 1)
            r = np.random.default_rng(int(abs(x) * 7 + i))
            rough = np.append(j := r.uniform(.86, 1.08, n), j[0])
            sq = 1 / np.maximum(np.abs(np.cos(a)), np.abs(np.sin(a))) ** .72
            ring = lambda m, yy: np.stack([x + w / 2 * m * rough * sq * np.cos(a), 0 * a + yy, z - d / 2 * m * rough * sq * np.sin(a)], 1)
            P = [ring(q * foot, y + base), ring(q, y + base + hh), ring(0, y + base + hh)]
            for lo, hi in zip(P, P[1:]):
                k.grid([lo, hi], ("far:mesa", "far:mesa light")[i % 2], np.zeros((2, n + 1, 2)), closed_u=True)
            base += hh
    for i in range(16):                  # The fence of the yard.
        x = -44 + i * 5.8
        k.block((3.6, 11 + .4 * math.sin(i * 2.1), .5), (x, y + 5.4, -52), "far:fence", .1, wonk=.03, taper=.8 if i % 5 else .9)
    for h in (4, 9):
        k.block((96, 1.2, .5), (0, y + h, -52.6), "far:fence", .08)
    for x, z, h in ((13, -72, 30), (-34, -84, 24)):
        cactus(k, x, y, z, h)
    for x, z, r in ((-9, -70, 5), (24, -64, 4), (-22, -66, 3.4), (3, -80, 6)):
        k.lathe([(r, 0), (r * 1.1, r * .35), (r * .8, r * .8), (r * .35, r * 1.05), (0, r * 1.1)], "far:brush", (x, y, z), 9, wobble=.12)


def cactus(k, x, y, z, h):
    r = h * .075
    round_top = lambda a, b, c, long: k.lathe([(c, 0), (c, long - c), (c * .8, long - c * .4), (c * .4, long - .05 * c), (0, long)], "far:cactus", (a, b, z), 12)
    round_top(x, y, r, h)
    for s, a, up in ((-1, .42, .36), (1, .55, .26)):
        px = x + s * h * .2
        k.tube(_rounded([(x, y + h * a, z), (px, y + h * a, z), (px, y + h * (a + .12), z)], h * .07), r * .72, "far:cactus", 10)
        round_top(px, y + h * (a + .10), r * .72, h * up)


# ---------------------------------------------------------------- slopes

def slopes(f):
    boxes = [s for s in f.solids if s.get("part") == "under ramp"]
    for i, s in enumerate(s for s in f.solids if s.get("part") == "ramp"):
        k = f.maker(f"slope{i}")
        M = Rotation.from_quat(s["turn"]).as_matrix()
        w, t, long = s["size"]
        at, up = np.array(s["at"]), M[:, 2]
        run, rise = long * math.hypot(up[0], up[2]), long * up[1]
        yaw = math.degrees(math.atan2(up[0], up[2]))
        foot = at - up * long / 2
        mine = []
        for b in boxes:
            q = rot_y(-yaw) @ (np.array(b["at"]) - foot)
            if abs(q[0]) < .05 and 0 < q[2] < run and q[1] + b["size"][1] < q[2] / run * rise + .3:
                mine.append(b["at"][1])
        with k.placed(at, turn=M):
            board(k, s["look"], w, t, long)
        if mine:
            under = min(mine) - foot[1]
            with k.placed(foot, yaw):
                wedge(k, s["look"], w - .06, run, rise, min(under, 0) if under < .3 else under)


def wedge(k, look, w, run, rise, under):
    """What closes the room under a slope, from its foot at the origin up along +Z."""
    mat = {"planks": "oakwood:raw", "wood": "oakwood:board", "ice": "frost:snow", "enamel:white": "enamel:cream", "paint:yellow": "oakwood", "steel:dark": "enamel:night"}[look]
    pts = [(z, y) for z, y in ((0, under), (run, under), (run, rise), (0, 0))]
    if under > -.02:
        pts = [(max(0, under / rise * run), under), (run, under), (run, rise)]
    for s in (-1, 1):
        k.face([(s * w / 2, y, z) for z, y in pts], mat, normal=(s, 0, 0))
    k.quad((-w / 2, under, run), (w / 2, under, run), (w / 2, rise, run), (-w / 2, rise, run), mat, normal=(0, 0, 1))
    if under < -.02:
        k.quad((-w / 2, under, 0), (w / 2, under, 0), (w / 2, 0, 0), (-w / 2, 0, 0), mat, normal=(0, 0, -1))
    if look in ("planks", "wood"):       # Posts along both sides, so that it looks carpentered.
        for z in np.arange(run * .22, run - .1, .95):
            h = z / run * rise - under - .04
            if h > .25:
                for s in (-1, 1):
                    k.block((.07, h, .16), (s * (w / 2 + .02), under + h / 2, z), mat, .015, grain="y", skip="-y+y")


def board(k, look, w, t, long):
    """The slope itself, on the origin, going up along +Z."""
    r = k.r
    if look == "planks":
        n = 3
        for i in range(n):
            k.block((w / n - .03, t, long + .06), (-w / 2 + (i + .5) * w / n, t / 2, 0), "oakwood:raw", .025, grain="z", wonk=.03)
        for z in np.arange(-long / 2 + .5, long / 2 - .2, .72):
            k.block((w * .9, .06, .16), (r.uniform(-.03, .03), t + .025, z), "oakwood:match", .02, turn=rot_y(r.uniform(-2.5, 2.5)), grain="x", skip="-y")
            for s in (-.38, 0, .38):
                k.lathe([(.035, 0), (.02, .015), (0, .018)], "soot", (s * w, t + .054, z), 6)
    elif look == "wood":
        k.block((w, t, long + .04), (0, t / 2, 0), "oakwood:board", min(.06, t * .4), grain="z")
        if w > 1.3:
            hole = (0, t + .004, long / 2 - .42)
            k.lathe([(.18, 0), (0, .002)], "soot", hole, 18)
            k.lathe([(.24, -.02), (.23, .012), (.18, .004)], "oakwood", hole, 18)
        for _ in range(int(9 * w * long / 6)):   # The marks of knives.
            a, q = r.uniform(-28, 28), r.uniform(.3, 1.0)
            k.block((q, .004, .007), (r.uniform(-.3, .3) * w, t + .001, r.uniform(-.42, .30) * long), "oakwood:inside", .001, turn=rot_y(a), skip="-y")
    elif look == "ice":
        k.block((w, t, long + .05), (0, t / 2, 0), "frost:snow", .07, wonk=.10, grain="z")
        for s in (-1, 1):
            for z in np.arange(-long / 2 + .2, long / 2, .34):
                icicle(k, (s * w * .47, .02, z), r.uniform(.12, .42), .06)
    elif look == "steel:wire":
        k.block((w - .08, t * .6, long), (0, t * .3, 0), "inox:dark", .02, grain="z")
        for x in np.linspace(-w / 2 + .04, w / 2 - .04, 11):
            k.tube([(x, t - .045, -long / 2), (x, t - .045, long / 2)], .045, "inox", 6)
        for z in np.linspace(-long / 2 + .1, long / 2 - .1, 6):
            k.tube([(-w / 2, t - .10, z), (w / 2, t - .10, z)], .05, "inox", 6)
    elif look == "enamel:white":         # The oven's enamel tray, now a slide into the washing-up.
        k.block((w, t, long + .04), (0, t / 2, 0), "enamel:cream", .05, grain="z")
        for s in (-1, 1):
            k.tube([(s * w * .47, t + .02, -long / 2), (s * w * .47, t + .02, long / 2)], .055, "enamel:blue", 8)
    elif look == "steel:dark":
        k.block((w, t, long + .04), (0, t / 2, 0), "enamel:night", .04, grain="z")
        for s in (-1, 1):
            k.tube([(s * w * .485, t + .03, -long / 2), (s * w * .485, t + .03, long / 2)], .06, "inox:dark", 8)
        at = [(r.uniform(-.42, .42) * w, t, r.uniform(-.45, .45) * long) for _ in range(50)]
        crumbs(k, at, r.uniform(.05, .15, 50), "crust")
    elif look == "paint:yellow":
        k.block((w, t, long + .04), (0, t / 2, 0), "paint:sun", .02, grain="z")
        y, e = t + .004, long / 2
        printed(k, "ruler", (-w / 2 + .03, y, -e), (-w / 2 + .03, y, e), (w / 2 - .03, y, e), (w / 2 - .03, y, -e), (.02, 0, .46, 1))


# ---------------------------------------------------------------- light

def lamps(f):
    """A small bulb wherever the map has a lamp. The tubes under the ceiling are part of the ceiling's light."""
    for i, l in enumerate(f.layout.lamps):
        x, y, z = l["at"]
        if l["strength"] > 30 or tuple(l["at"]) == (-15.4, 5.4, -9.8):  # Those, and the glow that falls out of the fridge, have no bulb of their own.
            continue
        k = f.maker(f"lamp{i}")
        up = f.height_above(np.array(l["at"])) or .4
        if l["colour"] == "#5fe0ea":     # The lamp of the fridge: a frosted glass on its back wall.
            with k.placed((x, y, -17.4)):
                k.block((1.5, .7, .10), (0, 0, .05), "enamel:cream", .04, skip="-z")
                k.block((1.25, .5, .3), (0, 0, .2), "glow:cold", .1, skip="-z")
                for s in (-1, 1):
                    k.tube([(s * .35, -.32, .06), (s * .35, -.30, .40), (s * .35, .30, .40), (s * .35, .32, .06)], .03, "inox", 5)
        elif l["colour"] == "#ff9a3d":   # The lamp of the oven.
            with k.placed((x, y, -16.8)):
                k.lathe([(.5, 0), (.5, .08), (.42, .12)], "inox", turn=OUT, sides=20)
                k.lathe([(.4, .06), *[(.4 * math.cos(q), .14 + .27 * math.sin(q)) for q in np.linspace(0, math.pi / 2, 9)]], "glow", turn=OUT, sides=32)
        else:
            with k.placed((x, y, z)):
                k.tube([(0, .2, 0), (.05, up * .5 + .1, .03), (0, up, 0)], .035, "soot", 6)
                k.turned([(.13, .02), (.14, .16), (.10, .24), (.04, .28)], "enamel:cream", sharp=(1,), sides=14)
                glass = [(.185 * math.sin(q), -.18 - .185 * math.cos(q)) for q in np.linspace(0, 2.0, 12)]
                k.lathe([*glass, (.135, -.05), (.108, 0), (.09, .04)], "glow", sides=28)
