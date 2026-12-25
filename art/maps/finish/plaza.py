"""The finished village plaza, in the look that was approved for it (art/props/settings/plaza.py)."""
import math

import numpy as np

import parts as P
from builder import FACE, Finish, bounds_any
from mesh import Maker, rot_x, rot_y, rot_z

TAU = 2 * math.pi
LOW, UP, CEIL = -3.0, 3.4, 3.05
FIRE = "#ff9a3d"
ROOMS = [  # x0, z0, x1, z1, floor, ceiling, what the floor is made of
    (-20.6, -7.1, -9.9, 5.6, 0, CEIL, "flags"), (-12.0, -14.6, 8.6, -11.5, 0, CEIL, "flags"), (12.4, -9.6, 20.6, -.4, 0, CEIL, "flags"),
    (-20.6, -2.2, -9.9, 5.6, UP, 5.9, "planks"),
    (-20.6, -2.0, -9.9, 10.6, LOW, -.35, "cobbles:dark"), (-9.9, 3.5, 3.5, 5.2, LOW, -.35, "cobbles:dark"), (3.5, 3.0, 11.5, 10.6, LOW, -.35, "flags")]
CUSTOM = {"boat", "bench", "bed", "trunk", "fig", "tuns", "rack", "cupboard", "slide", "trough", "trough rim", "fountain", "stall", "post", "awning", "olive", "kerb", "well roof", "bar",
          "hearth", "table", "panel", "counter", "stove", "shelves", "planter", "vines", "puddle", "oven", "logs", "kiln", "bed for people", "deck", "rail", "ramp"}
WALLS = {"Tavern": "plaster:cream", "Kitchen": "plaster:cream", "Tavern loft": "plaster:cream", "Arcade": "plaster:rose", "Cheese shop": "plaster:rose",
         "Bakery": "plaster:apricot", "Bakery roof": "plaster:apricot"}
RED, PINK, MIXED = ("geranium-red",), ("geranium-pink", "daisy"), ("geranium-red", "geranium-pink")


def look(s, axis, sign, p):
    """What a piece of a wall or floor is covered with."""
    part, kind = s.get("part"), s["look"].split(":")[0]
    if part in CUSTOM or s["look"] == "unseen":
        return None
    if part == "step":
        if s["look"] == "wood" and s["closed"] and axis == (0 if s["down"][1] == "z" else 2):
            return "planks"
        if axis == 1:
            return None if sign > 0 else "stone" if s["look"] != "wood" else None
        return "masonry" if s["look"] == "stone" and s["size"][1] > .25 else None
    room = next((r for r in ROOMS if r[0] < p[0] < r[2] and r[1] < p[2] < r[3] and r[4] - .1 < p[1] < r[5] + .1), None)
    if axis == 1 and sign > 0:
        if part == "tower" or s["area"] == "Roofs":
            return None
        if room:
            return room[6]
        if s["area"] == "Tavern loft":
            return "flags" if p[2] < -2.2 else "planks"      # The open terrace, and the balcony.
        if s["look"] in ("paving:warm",):
            return "flags"
        return {"wood": "planks", "trim": "flags", "stone": "masonry" if s["size"][1] > .5 else "cobbles", "earth": "masonry"}.get(kind, s["look"] if kind == "plaster" else "cobbles")
    if axis == 1:
        if room:
            return "masonry" if room[1] == 3.5 else "planks"
        return "masonry" if kind in ("stone", "paving", "earth") else s["look"] if kind == "plaster" else "planks"
    if s["area"] in ("Tavern loft", "Roofs") and kind == "wood":
        return "plaster:cream"
    if s["area"] == "Gallery" and kind == "paving":
        return "plaster:rose"
    if s["area"] == "Bakery roof" and kind == "paving":
        return "plaster:apricot"
    if s["area"] == "Gallery" and kind == "trim":
        return "plaster:rose"
    return {"paving": "masonry", "earth": "masonry", "stone": "masonry", "trim": "stone", "brick": "brick", "wood": "planks"}.get(kind, s["look"])


def build(layout):
    f = Finish(layout, ROOMS, {})
    f.surfaces(look, [backs(d) for d in layout.drawn if d["shape"] == "box" and d["look"].startswith("plaster")],
               lambda s: s.get("part") not in CUSTOM and not (s.get("part") == "step" and s["look"] == "wood"))
    f.along_walls(lambda p: f.room_at(p) is None and p[1] < 8)
    f.copings(lambda s: s["look"].split(":")[0] in ("stone", "plaster", "trim") and s.get("part") is None)
    f.steps()
    f.rails()
    f.openings(lambda o, sign, outside: wishes(o))
    f.lamps(fires=(FIRE,))
    ceilings(f)
    roofs(f)
    furniture(f)
    square(f)
    puddles(f)
    fires(f)
    fronts(f)
    green(f)
    distance(f)
    return f


def backs(d):
    """The part of a house behind its front, kept a little behind it and rooted in the ground."""
    (w, h, l), (x, y, z) = d["size"], d["at"]
    return {**d, "size": [w - .3, h + 1, l - .3], "at": [x, y - 1, z]}


def wishes(o):
    """What is special about some of the openings."""
    area, at, across = o["area"], round(o["along"], 1), round(o["across"], 1)
    w = dict(wall=WALLS.get(area, "stone" if o["floor"] == "lower" else "plaster:cream"), paint={"Arcade": "olive", "Cheese shop": "olive", "Bakery": "blue"}.get(area, "teal"))
    if o["floor"] == "lower":
        w.update(wall="masonry", rise=.55)
    if area == "Arcade" and o["kind"] == "arch":
        w.update(rise=.62 if across != -11.8 else .5)
    if (area, at) == ("Tavern", 1.2) and across == -9.7:
        w.update(leaf=1, paint="teal")
    if (area, at) == ("Bakery", -3.0):
        w.update(leaf=-1, paint="red")
    if (area, at, across) == ("Tavern", 4.2, -9.7) or area == "Tavern loft" and o["kind"] == "window":
        w.update(flowers=RED if at > 0 else MIXED)
    if (area, at) == ("Cheese shop", 6.0):
        w.update(shutters=False)
    if area == "Bakery" and at == -7.0:
        w.update(shutters=True)
    return w


# ---------------------------------------------------------------- ceilings and roofs


def ceilings(f):
    f.beams((-20.6, -2.1, -13.0, 4.3), CEIL, "x")
    f.beams((-13.0, -2.1, -9.9, 5.6), CEIL, "x")
    f.beams((-20.6, -7.1, -9.9, -2.4), CEIL, "z")
    f.beams((-11.6, -14.6, 2.9, -11.5), CEIL, "z", 1.45, (.16, .19))
    f.beams((3.2, -14.6, 8.6, -11.5), CEIL, "z")
    f.beams((12.4, -9.6, 16.3, -.4), CEIL, "x")
    f.beams((16.6, -9.6, 20.6, -.4), CEIL, "x")
    f.beams((-20.6, -2.2, -9.9, 5.6), 5.9, "z", 1.3, (.16, .20))
    f.beams((-20.6, -2.0, -9.9, 4.3), -.35, "x", 1.3, (.18, .20))
    f.beams((-14.4, 4.3, -9.9, 10.6), -.35, "x", 1.3, (.18, .20))
    f.beams((3.5, 3.0, 11.5, 10.6), -.35, "x", 1.4, (.18, .20))
    f.beams((-12.0, -11.0, -9.5, -7.5), CEIL, "z", .8)


def roofs(f):
    colour = {-13.85: "plaster:rose", -3.8: "plaster:cream", 6.5: "plaster:apricot", 16.6: "plaster:cream"}
    for d in f.layout.drawn:
        if d["shape"] == "gable":
            f.gable(d, colour.get(round(d["at"][0], 2), "plaster:cream"), .602 if d["at"][0] == -15.25 else .32)
        elif d["shape"] == "pyramid":
            f.pyramid(d)
    for i, s in enumerate(s for s in f.solids if s.get("part") == "ramp"):
        k = f.maker(f"ramp{i}")
        w, t, l = s["size"]
        x, y, z, q = s["turn"]
        turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * q), 2 * (x * z + y * q)], [2 * (x * y + z * q), 1 - 2 * (x * x + z * z), 2 * (y * z - x * q)],
                         [2 * (x * z - y * q), 2 * (y * z + x * q), 1 - 2 * (x * x + y * y)]])
        with k.placed(s["at"], turn=turn):
            if s["look"] == "tile":  # People walk on these, so the tiles lie half in and half out of the solid.
                with k.placed((0, t, -l / 2)):
                    P.tiles(k, w, l, lift=-.10, eave=False)
                    P.under_roof(k, w, l, -.10)
            else:
                n = 7
                for j in range(n):
                    k.block((w / n * .98, .07, l), (-w / 2 + w / n * (j + .5), t - .035, 0), "timber", .012, grain="z")
                for u in (-1, 1):
                    k.block((.07, .16, l), (u * (w / 2 + .02), t - .03, 0), "oak", .015, grain="z")


# ---------------------------------------------------------------- furniture


def furniture(f):
    done = 0
    for s in f.solids:
        part, box = s.get("part"), bounds_any(s)
        if part not in CUSTOM or box is None:
            continue
        done += 1
        k = f.maker(f"{part}{done}")
        (lo, hi), at = box, s["at"]
        w, h, d = s["size"]
        # The long side is the front, unless the layout says which side is.
        yaw = FACE[s["face"]] if "face" in s else 0 if w >= d else 90
        a, b = (w, d) if yaw in (0, 180) else (d, w)
        with k.placed(at, yaw):
            if part in ("counter", "bar"):
                P.counter(k, a, h, b, "timber" if s["area"] != "Cheese shop" else "olive")
                if part == "bar":
                    for x in np.arange(-a / 2 + .35, a / 2, .7):
                        k.lathe([(0, 0), (.045, 0), (.045, .03), (.02, .05), (.02, .16), (.05, .20), (0, .22)], "brass", (x, h - .32, b / 2 - .02), 10, rot_x(90))
            elif part == "stall":
                paint = {"red": "red", "green": "olive", "yellow": "timber", "blue": "blue"}[_stripe(f, at)]
                P.counter(k, a, h, b, paint, "timber")
            elif part == "cupboard":
                P.cupboard(k, a, h, b, "oak", {"Tavern": "teal", "Tavern loft": "blue", "Wash house": "olive"}.get(s["area"]))
            elif part == "shelves":
                P.shelves(k, a, h, b, {"Bakery": "bread", "Kitchen": "jars"}.get(s["area"], "mixed"))
            elif part == "table":
                P.draped_table(k, a, h, b, {"Vine terrace": "green"}.get(s["area"], "red" if at[0] > -15 else "blue"))
            elif part == "rack":
                P.rack(k, a, h, b)
            elif part == "panel":
                P.panel(k, a, h, b)
            elif part == "logs":
                P.logs(k, a, h, b)
            elif part == "post":
                post(k, w, h, s["shape"] == "cylinder")
            elif part == "deck":
                deck(k, a, h, b)
            elif part == "bench":
                k.block((a, .16, b), (0, h - .08, 0), "stone", .035, grain="x")
                for x in (-1, 0, 1):
                    k.block((.5, h - .16, b - .10), (x * (a / 2 - .32), (h - .16) / 2, 0), "mossy", .03, skip="+y-y", wonk=.02)
                k.block((a - .3, h - .16, b - .30), (0, (h - .16) / 2, 0), "mossy", .02, skip="+y-y", grain="x")
            elif part in ("bed", "planter", "kerb"):
                stone_bed(k, a, h, b, part)
            elif part == "trough":
                trough(k, a + .3, h + .05, b + .3)
            elif part == "boat":
                boat(k, a, h, b)
            elif part == "tuns":
                with k.placed((0, 0, 0)):
                    n = 3
                    for j in range(n):
                        with k.placed((-a / 2 + a / n * (j + .5), 0, 0)):
                            P.tun(k, min(a / n / 2 - .005, (h - .06) / 2), b)
                    k.block((a, h * .52, b * .5), (0, h * .26, -.1), "oak", .02, skip="-y", grain="x")
                    k.block((a, .16, .16), (0, .08, b / 2 - .25), "timber", .02, skip="-y", grain="x")
                    k.block((a - .5, h - .1, .3), (0, h / 2, -b / 2 + .2), "oak", .02, skip="-y", grain="x")
            elif part == "bed for people":
                P.bed_for_people(k, a, h, b, "blue" if at[0] < -17 else "yellow")


def _stripe(f, at):
    best = min((d for d in f.layout.drawn if d.get("part") == "awning"), key=lambda d: (d["at"][0] - at[0]) ** 2 + (d["at"][2] - at[2]) ** 2)
    return best["look"].split(":")[1]


def post(k, w, h, round_):
    if round_:
        k.lathe([(w * .62, 0), (w * .62, .10), (w * .5, .14), (w * .46, h * .5), (w * .5, h - .06), (w * .5, h)], "timber", sides=10)
    else:
        k.block((w, h, w), (0, h / 2, 0), "timber", .02, skip="-y", grain="y", wonk=.02)
        k.block((w + .06, .14, w + .06), (0, .07, 0), "stone", .02, skip="-y")
        for yaw in (0, 180, 90, 270):
            with k.placed((0, 0, 0), yaw):
                k.beam((0, h - .45, w * .3), (0, h - .02, w * .3 + .40), .07, .07, "timber", .01)


def deck(k, a, h, b):
    n = max(2, round(a / .21))
    for i in range(n):
        k.block((a / n * .965, .05, b), (-a / 2 + a / n * (i + .5), h - .025, 0), "timber", .01, grain="z")
    for z in (-b / 2 + .10, 0, b / 2 - .10):
        k.block((a, h - .05, .13), (0, (h - .05) / 2, z), "oak", .02, skip="+y", grain="x")


def stone_bed(k, a, h, b, part):
    """Low walls of cut stone with a cap, filled with earth if there is room for it and it holds no water."""
    n, r = 2 if h < .7 else 3, k.r
    thick = min(.3, b / 2)
    for yaw, w, d in ((0, a, b), (180, a, b), (90, b, a), (270, b, a)):
        if w < .34:
            continue
        with k.placed((0, 0, 0), yaw):
            for j in range(n):
                x, g = -w / 2, (h - .12) / n
                while x < w / 2 - .02:
                    q = r.uniform(.34, .58)
                    if w / 2 - x - q < .22:
                        q = w / 2 - x
                    k.block((q * .985, g * .97, .16), (x + q / 2, g * (j + .5), d / 2 - .07), "mossy" if part == "kerb" else "stone", .022, skip="-z", wonk=.035, grain="x")
                    x += q
    if b <= .62:
        m = max(1, round(a / .8))
        for i in range(m):
            k.block((a / m * .985, .12, b + .05), (-a / 2 + a / m * (i + .5), h - .055, 0), "stone", .025, wonk=.015, grain="x")
    else:
        for yaw, w, d in ((0, a, b), (180, a, b), (90, b, a), (270, b, a)):
            with k.placed((0, 0, 0), yaw):
                q = w + .05 if yaw in (0, 180) else w - 2 * thick - .02
                m = max(1, round(q / .8))
                for i in range(m):
                    k.block((q / m * .985, .12, thick + .025), (-q / 2 + q / m * (i + .5), h - .055, d / 2 - thick / 2 + .0125), "stone", .025, wonk=.015, grain="x")
        if part == "trough":
            return
        e = .002
        k.quad((-a / 2 + thick, h - .01 - e, b / 2 - thick), (a / 2 - thick, h - .01 - e, b / 2 - thick), (a / 2 - thick, h - .01 - e, -b / 2 + thick), (-a / 2 + thick, h - .01 - e, -b / 2 + thick), "soil")


def trough(k, a, h, b):
    stone_bed(k, a, h - .001, b, "trough")
    t = .3
    k.quad((-a / 2 + t, h - .05, b / 2 - t), (a / 2 - t, h - .05, b / 2 - t), (a / 2 - t, h - .05, -b / 2 + t), (-a / 2 + t, h - .05, -b / 2 + t), "water")
    for x in (-a / 2 + .6, a / 2 - .6):
        k.block((.4, .13, b), (x, h - .06, 0), "timber", .02, grain="z")


def boat(k, a, h, b):
    """A rowing boat, bottom up."""
    x, t = np.linspace(-1, 1, 23), np.linspace(0, 1, 13)
    X, T = np.meshgrid(x, t)
    wide = (1 - np.abs(X) ** 3.2) ** .75 * .5 + .02
    ang = (T - .5) * math.pi
    full = .72
    Z = np.sign(np.sin(ang)) * np.abs(np.sin(ang)) ** full * wide * b
    Y = np.abs(np.cos(ang)) ** .62 * (h - .04) * (1 - .22 * np.abs(X) ** 3)
    pts = np.stack([X * a / 2 * (1 - .03 * np.cos(ang)), Y, Z], -1)
    f = k._on_strip("blue", a, .24)
    for j in range(12):  # Overlapping strakes.
        two = pts[j:j + 2].copy()
        two[0 if j < 6 else 1, :, 2] *= 1.02
        fu = k._on_strip("blue" if j not in (0, 11) else "red", a, .2)
        k.grid(two, "blue", fu((X[:2] + 1) / 2, np.array([[0.], [1]]) * np.ones((2, 23))), flip=True)
    k.block((a * .96, .05, .07), (0, h - .015, 0), "oak", .015, grain="x")
    k.block((a * .98, .06, b * .9), (0, .03, 0), "oak", .015, grain="x")


# ---------------------------------------------------------------- the square


def square(f):
    x, z = 1.2, -1.2
    k = f.maker("fountain")
    rings(f, x, z)
    with k.placed((x, 0, z)):
        n = 16
        for i in range(n):  # The basin: carved blocks with a cap, as wide as the solids behind them.
            with k.placed(yaw=360 * i / n):
                w = TAU * 1.60 / n
                k.block((w * .985, .52, .30), (0, .26, 1.47), "mossy", .03, skip="-y", wonk=.015, grain="x")
                k.block((w * 1.03, .17, .42), (0, .63, 1.465), "stone", .045, wonk=.015, grain="x")
            if i % 2 == 0:
                with k.placed(yaw=360 * (i + .5) / n):
                    k.block((.20, .52, .10), (0, .27, 1.63), "stone", .03, skip="-y-z")
        k.lathe([(1.62, 0), (1.70, .0), (1.69, .06), (1.60, .075)], "mossy", sides=48)
        water(k, 1.33, .56, 5, 40)
        k.turned([(.40, .16), (.42, .34), (.33, .44), (.25, .60), (.22, .86), (.27, 1.06), (.37, 1.16), (.30, 1.20)], "stone", sides=28)
        k.lathe([(.22, 1.17), (.50, 1.25), (.72, 1.38), (.84, 1.54), (.87, 1.63), (.83, 1.66), (.77, 1.64), (.72, 1.59)], "stone", sides=40, wobble=.004)
        for i in range(14):
            t = TAU * i / 14
            k.lathe([(0, -.12), (.07, -.09), (.10, 0), (.07, .09), (0, .12)], "stone", (math.cos(t) * .60, 1.36, math.sin(t) * .60), 8)
        water(k, .76, 1.61, 3, 28)
        k.turned([(.15, 1.55), (.12, 1.72), (.10, 1.88), (.15, 2.00), (.24, 2.05), (.13, 2.09), (.13, 2.11), (.20, 2.20), (.18, 2.32), (.09, 2.42), (.055, 2.47), (.07, 2.52), (0, 2.57)], "stone", sides=22)
        for i in range(4):
            t = TAU * (i + .5) / 4
            c, s = math.cos(t), math.sin(t)
            k.tube([(c * r, y, s * r) for r, y in ((.10, 1.90), (.17, 1.94), (.24, 1.95), (.30, 1.91))], .026, "brass", 8)
            u = np.linspace(0, 1, 9)
            k.tube(np.stack([c * (.30 + .22 * u), 1.91 - .30 * u * u, s * (.30 + .22 * u)], 1), .016, "fall", 6)
        for i in range(8):
            t = TAU * (i + .25) / 8
            c, s = math.cos(t), math.sin(t)
            u = np.linspace(0, 1, 11)
            r = .83 + .22 * np.minimum(1, u * 1.8)
            k.tube(np.stack([c * r, 1.655 - 1.09 * np.maximum(0, u - .06) ** 1.7 * 1.11, s * r], 1), .021, "fall", 6, radii=.8 + .4 * u)
    # Market stalls: the cloth over the counters.
    for i, d in enumerate(d for d in f.layout.drawn if d.get("part") == "awning"):
        k = f.maker(f"stall{i}")
        w, h, l = d["size"]
        with k.placed((d["at"][0], 0, d["at"][2]), 0 if w >= l else 90):
            P.canopy(k, max(w, l), min(w, l), d["look"].split(":")[1])
    # The roof of the dry well, with its wheel.
    d = next(d for d in f.layout.drawn if d.get("part") == "well roof")
    k = f.maker("well")
    w, _, l = d["size"]
    with k.placed(d["at"]):
        for yaw in (0, 180):
            with k.placed(yaw=yaw):
                with k.placed((0, .02, l / 2), turn=rot_y(180) @ rot_x(-28)):
                    P.tiles(k, w, l / 2 / math.cos(math.radians(28)), eave=False)
                    P.under_roof(k, w, l / 2 / math.cos(math.radians(28)))
        P.ridge(k, (-w / 2, l / 2 * .53 + .08, 0), (w / 2, l / 2 * .53 + .08, 0))
        k.beam((-w / 2 + .2, -.06, -l / 2 + .35), (w / 2 - .2, -.06, l / 2 - .35), .10, .12, "timber", .015)
        k.tube(np.array([(.02, -.10, 0), (.02, -.75, .01)]), .014, "linen", 5)
        with k.placed((0, -.22, 0), turn=rot_y(45)):
            t = np.linspace(0, TAU, 17)
            k.tube(np.stack([np.cos(t) * .16, np.sin(t) * .16, 0 * t], 1), .018, "iron", 6)


def rings(f, x, z):
    """Cobbles laid in circles round the fountain, between bands of pale stone."""
    k = f.maker("rings")
    y = .006
    bands = [1.66, 2.80, 3.94]
    for i, (r0, r1) in enumerate(zip(bands, bands[1:])):
        n = 72
        reps = max(1, round(TAU * (r0 + r1) / 2 / 4))
        a = np.linspace(0, TAU, n + 1)
        P_ = np.stack([np.stack([x + np.cos(a) * r, np.full(n + 1, y), z - np.sin(a) * r], 1) for r in (r0 + .10, r1 - .10)])
        uv = np.stack([np.stack([a / TAU * reps, np.full(n + 1, v)], 1) for v in ((r0 + .1) / 4 + .3 * i, (r1 - .1) / 4 + .3 * i)])
        for q in range(0, n, 18):
            k.grid(P_[:, q:q + 19], "cobbles", uv[:, q:q + 19], flip=True)
    for r in bands[1:]:
        n = round(TAU * r / .62)
        for i in range(n):
            t = TAU * (i + .5) / n
            with k.placed((x + math.cos(t) * r, 0, z - math.sin(t) * r), math.degrees(t) + 90):
                k.block((TAU * r / n * .975, .08, .22), (0, -.024 + k.r.uniform(-.003, .003), 0), "stone", .016, skip="-y", wonk=.02, grain="x", taper=1)


def water(k, r, y, rows, sides):
    R, T = np.meshgrid(np.linspace(1, 0, rows * 4), np.linspace(0, TAU, sides + 1), indexing="ij")
    X, Z = np.cos(T) * R * r, np.sin(T) * R * r
    Y = y + .005 * np.sin(X * 11 + 1) * np.cos(Z * 9) + .004 * np.sin(R * 26)
    k.grid(np.stack([X, Y, Z], -1), "water", np.stack([X, Z], -1), flip=True)


def puddles(f):
    """Shallow water between the cobbles, a little smaller than the solid that makes it splash."""
    for i, s in enumerate(s for s in f.solids if s.get("part") == "puddle"):
        k = f.maker(f"puddle{i}")
        w, h, d = s["size"]
        t = np.linspace(0, TAU, 29)
        edge = 1 + .10 * np.sin(t * 3 + i) + .06 * np.sin(t * 5 + 2 * i)
        P_ = np.stack([np.stack([np.cos(t) * edge * r * w / 2, 0 * t + h, np.sin(t) * edge * r * d / 2], 1) for r in (.94, .5, 0)]) + s["at"]
        k.grid(P_, "puddle", P_[..., [0, 2]], flip=True)


# ---------------------------------------------------------------- fires


def recess(k, w, h, d, hole_w, hole_h, sill, deep, wall, stones=True, fire=1.0):
    """The front of a block with an arched hollow in it and a fire inside. The front is +Z, the origin the middle of the foot."""
    z, half = d / 2, hole_w / 2
    rise = min(half, .34)
    R = (half * half + rise * rise) / (2 * rise)
    x = np.linspace(-half, half, 15)
    top = sill + hole_h - R + np.sqrt(np.maximum(R * R - x * x, 0))
    size = P.metres(wall)

    def sheet(X, Y):
        pts = np.stack([X, Y, np.full_like(X, z)], -1)
        k.grid(pts, wall, np.stack([X / size, 1 - Y / size], -1))
    sheet(np.array([[-w / 2, -half], [-w / 2, -half]]), np.array([[0, 0], [h, h]], "f8"))
    sheet(np.array([[half, w / 2], [half, w / 2]]), np.array([[0, 0], [h, h]], "f8"))
    sheet(np.stack([x, x]), np.stack([0 * x, 0 * x + sill]))
    sheet(np.stack([x, x]), np.stack([top, 0 * x + h]))
    outline = np.concatenate([[(-half, sill)], np.stack([x, top], 1), [(half, sill)]])
    back = z - deep
    p = np.stack([np.concatenate([outline, np.full((len(outline), 1), v)], 1) for v in (z, back)])
    s, t = np.meshgrid(np.linspace(0, 2 * half + 2 * hole_h, len(outline)), [0, deep])
    k.grid(p, "soot", np.stack([s, t], -1), flip=True)
    k.quad((-half, sill, z), (half, sill, z), (half, sill, back), (-half, sill, back), "soot")
    k.quad((-half, sill, back), (half, sill, back), (half, sill + hole_h, back), (-half, sill + hole_h, back), "soot")
    if stones:
        P.voussoirs(k, hole_w, sill + hole_h - rise, rise, .06, z - .03, broad=.20)
        n = max(1, round((hole_h - rise) / .24))
        for side in (-1, 1):
            for i in range(n):
                g = (hole_h - rise) / n
                k.block((.22, g * .97, .16), (side * (half + .10), sill + g * (i + .5), z - .03), "trim", .02, wonk=.03, skip="-z")
        k.block((hole_w + .5, .10, .24), (0, sill - .05, z - .06), "trim", .022, skip="-z", grain="x")
    if fire:
        q = k.r
        with k.placed((0, sill, back + deep * .42)):
            for i in range(3):
                k.tube([(-half * .62, .06 + .05 * (i == 1), (i - 1) * .10), (half * .62, .06 + .05 * (i == 1), (i - 1) * .08 + .02)], .05, "bark", 7, caps=True)
            k.quad((-half * .7, .025, .2), (half * .7, .025, .2), (half * .7, .025, -.2), (-half * .7, .025, -.2), "ember")
            for i in range(5):
                a, b = (i - 2) * half * .26, q.uniform(.6, 1) * fire * (1 - abs(i - 2) * .16)
                k.lathe([(0, .04), (.07, .10), (.075, .16), (.045, .28), (.018, .38), (0, .44)], "flame", (0, 0, 0), 8, turn=np.diag([1, b, 1]) @ rot_z(q.uniform(-7, 7)))
                last = k.mesh.parts["flame"][0][-1]
                last += (a, 0, q.uniform(-.06, .06))


def plain_sides(k, w, h, d, wall, top="flags"):
    size = P.metres(wall)
    for yaw, a, b in ((90, d, w), (180, w, d), (270, d, w)):
        with k.placed(yaw=yaw):
            c = [(-a / 2, 0, b / 2), (a / 2, 0, b / 2), (a / 2, h, b / 2), (-a / 2, h, b / 2)]
            k.face(c, wall, uv=np.array([(x / size, 1 - y / size) for x, y, _ in c]))
    k.quad((-w / 2, h, d / 2), (w / 2, h, d / 2), (w / 2, h, -d / 2), (-w / 2, h, -d / 2), top)


def fires(f):
    for s in f.solids:
        part = s.get("part")
        if part not in ("hearth", "oven", "stove", "kiln"):
            continue
        k = f.maker(part + str(s["at"][1]))
        w, h, d = s["size"]
        if part == "kiln":
            if s["at"][1] == 0:
                kiln(Maker("kiln"), f, s["at"])
            continue
        with k.placed(s["at"], FACE[s["face"]]):
            a, b = d, w
            if part == "hearth":
                recess(k, a, h, b, 1.25, 1.15, .28, .62, "plaster:cream", fire=1.2)
                plain_sides(k, a, h, b, "plaster:cream")
                k.block((a + .10, .16, .22), (0, 1.86, b / 2 - .03), "oak", .02, skip="-z", grain="x")
                P_ = np.linspace(-a / 2 + .2, a / 2 - .2, 5)
                for i, x in enumerate(P_):
                    g = .06 + .02 * (i % 2)
                    k.lathe([(0, 0), (g, 0), (g * 1.05, .12), (g * .5, .16), (g * .5, .2), (0, .2)], ("clay:pot", "brass", "blue", "clay:pot", "brass")[i], (x, 1.94, b / 2 - .02), 10)
                P.foot_row(k, a, b)
            elif part == "oven":
                recess(k, a, h, b, 1.05, .66, .86, .75, "brick", fire=.8)
                plain_sides(k, a, h, b, "brick")
                k.block((a + .06, .13, b + .04), (0, h - .055, .0), "stone", .02, skip="-z", grain="x")
                for x in (-1, 1):
                    with k.placed((x * 1.12, .16, b / 2)):
                        k.quad((-.27, 0, .003), (.27, 0, .003), (.27, .5, .003), (-.27, .5, .003), "soot")
                        P.voussoirs(k, .54, .36, .16, 0, -.02, n=5, broad=.13, proud=.05)
            else:
                plain_sides(k, a, h, b, "plaster:cream")
                c = [(-a / 2, 0, b / 2), (a / 2, 0, b / 2), (a / 2, h, b / 2), (-a / 2, h, b / 2)]
                k.face(c, "plaster:cream")
                k.block((a + .06, .09, b + .05), (0, h - .035, .01), "trim", .02, skip="-z", grain="x")
                for x in (-.8, 0, .8):
                    with k.placed((x, .30, b / 2)):
                        k.quad((-.2, 0, .003), (.2, 0, .003), (.2, .34, .003), (-.2, .34, .003), "ember" if x == 0 else "soot")
                        P.voussoirs(k, .40, .22, .14, 0, -.02, n=5, broad=.12, proud=.05)
                P.foot_row(k, a, b)


def kiln(k, f, at):
    k.mesh = f.mesh
    with k.placed(at):
        k.turned([(1.41, 0), (1.41, .18), (1.405, .6), (1.40, 1.1), (1.39, 1.62), (1.34, 1.70), (.97, 1.72), (.96, 1.95), (.90, 2.25), (.74, 2.40), (.34, 2.46), (.30, 2.50), (.28, 3.0), (.33, 3.02), (.33, 3.12), (.22, 3.12), (.2, 2.9)], "brick",
                 sharp=(5, 6, 9, 11, 12), sides=36)
        for r, y in ((1.44, .10), (1.43, 1.60)):
            k.lathe([(r - .03, y - .09), (r, y - .07), (r, y + .07), (r - .03, y + .09)], "stone", sides=36)
        with k.placed(yaw=290):  # The fire mouth looks towards the yard's gate.
            z = 1.40
            k.quad((-.34, .40, z + .012), (.34, .40, z + .012), (.34, 1.0, z + .012), (-.34, 1.0, z + .012), "soot")
            k.quad((-.27, .43, z + .020), (.27, .43, z + .020), (.22, .62, z + .020), (-.22, .62, z + .020), "ember")
            P.voussoirs(k, .72, .82, .30, .10, z - .02, n=7, broad=.18, proud=.04)
            for s in (-1, 1):
                for i in range(3):
                    k.block((.20, .145, .18), (s * .46, .40 + .15 * (i + .5) - .02, z - .0), "trim", .02, wonk=.03)
            k.block((1.15, .10, .26), (0, .36, z + .0), "trim", .02, grain="x")


# ---------------------------------------------------------------- the fronts of the houses


def fronts(f):
    """Windows and doors that are only there to be looked at, awnings, signs, bare bricks, the tower and the dovecote."""
    def on(at, face, seed):
        k = f.maker(f"front{at}{seed}")
        return k, k.placed(at, FACE[face])

    def window(x, y, z, face, w=.85, h=1.1, paint="teal", **more):
        k, place = on((x, y, z), face, "w")
        with place:
            P.closed_window(k, w, h, paint, **more)

    def door(x, y, z, face, w=1.1, h=2.2, paint="teal"):
        k, place = on((x, y, z), face, "d")
        with place:
            P.closed_door(k, w, h, paint)
            k.block((w + .5, .10, .12), (0, .04, .03), "trim", .02, skip="-z-y", grain="x")
    # The back alley: four houses with their own colours of paint.
    for x, y, paint, more in ((-16.9, 3.1, "blue", dict(flowers=RED)), (-14.6, 3.1, "blue", {}), (-12.3, 3.1, "blue", dict(flowers=PINK)), (-10.4, 3.1, "blue", dict(open_=False)),
                              (-8.4, 3.5, "olive", {}), (-6.2, 3.5, "olive", dict(flowers=MIXED)), (.7, 3.5, "olive", dict(glow=True)), (-8.4, 5.4, "olive", dict(open_=False)), (-6.2, 5.4, "olive", {}), (.7, 5.4, "olive", {}),
                              (3.4, 3.2, "teal", dict(flowers=PINK)), (5.6, 3.2, "teal", {}), (7.8, 3.2, "teal", dict(flowers=RED)), (9.9, 3.2, "teal", dict(open_=False)),
                              (12.6, 3.6, "red", {}), (14.8, 3.6, "red", dict(flowers=MIXED)), (17.0, 3.6, "red", dict(glow=True)), (19.4, 3.6, "red", {}),
                              (-14.6, 1.0, "blue", dict(open_=False)), (-6.5, 1.0, "olive", dict(open_=False)), (7.8, 1.0, "teal", dict(glow=True)), (14.0, 1.0, "red", dict(open_=False))):
        window(x, y, -18.5, "+z", paint=paint, **more)
    for x, more in ((-10.0, dict(flowers=RED)), (-4.6, dict(open_=False)), (-1.4, dict(glow=True)), (4.6, dict(open_=False)), (7.0, dict(flowers=PINK))):
        window(x, 1.05, -15.0, "-z", w=.9, h=1.05, paint="olive", **more)
    k, place = on((9.0, 3.22, -15.0), "-z", "band")
    with place:
        P.band(k, 21.0)
    for x, paint in ((-12.0, "blue"), (.6, "olive"), (4.4, "teal"), (12.0, "red")):
        door(x, 0, -18.5, "+z", paint=paint)
    window(-19.9, 3.2, -15.0, "+z", paint="teal", flowers=RED)
    window(-18.0, 3.2, -16.7, "+x", paint="teal")
    window(-3.0, 3.6, -17.0, "+z", w=1.0, paint="blue", flowers=PINK)
    door(-2.2, 0, -17.0, "+z", w=1.0, h=2.1, paint="blue")
    # Round the courts and yards.
    for z, more in ((-17.0, {}), (-14.6, dict(flowers=RED)), (-12.0, dict(open_=False))):
        window(21.0, 3.0, z, "-x", paint="olive", **more)
    for z, more in ((-13.2, dict(flowers=MIXED)), (-10.9, dict(open_=False)), (-8.8, dict(glow=True))):
        window(-20.6, 3.2 if z > -11.5 else 3.1, z, "+x", paint="olive", **more)
    for z, more in ((2.2, dict(open_=False)), (5.0, dict(flowers=RED)), (8.2, {})):
        window(21.0, 2.6, z, "-x", paint="blue", **more)
    # Awnings and the tavern's sign.
    for at, face, w, reach, cloth in (((-9.5, 2.78, -4.8), "+x", 2.5, .95, "red"), ((12.0, 2.82, -7.0), "-x", 2.9, 1.0, "green")):
        k, place = on(at, face, "a")
        with place:
            P.awning(k, w, reach, .42, cloth)
    k, place = on((-9.5, 2.72, 3.05), "+x", "sign")
    with place:
        k.tube([(0, .36, 0), (0, .36, .78)], .018, "iron", 7)
        k.tube([(0, .10, .02), (0, .36, .42)], .010, "iron", 5)
        for z in (.22, .62):
            k.tube([(0, .35, z), (0, .20, z)], .007, "iron", 5)
        k.block((.05, .42, .62), (0, 0, .42), "teal", .02, grain="z")
        for s in (-1, 1):
            k.block((.012, .34, .54), (s * .028, 0, .42), "trim", .004, grain="z")
            k.lathe([(0, -.11), (.07, -.11), (.10, -.03), (.055, .07), (.035, .12), (.05, .14), (0, .14)], "brass", (s * .04, 0, .42), 12)
    # A course of stone between the arcade and the gallery above it.
    k, place = on((-9.5, 3.22, -11.0), "+z", "band")
    with place:
        P.band(k, 18.5)
    # Places where the plaster has come off.
    for i, (at, face) in enumerate((((-9.5, .95, -2.35), "+x"), ((-9.5, 2.35, -1.3), "+x"), ((-9.5, 4.0, 3.3), "+x"), ((12.0, 1.4, -4.9), "-x"), ((12.0, 2.45, -.9), "-x"), ((-8.7, 2.55, -11.0), "+z"), ((3.6, 1.5, -11.0), "+z"),
                                    ((8.2, 2.45, -11.0), "+z"), ((-14.0, 1.4, -7.5), "-z"), ((16.4, 1.6, 0), "+z"), ((-20.6, 1.3, -11.8), "+x"), ((21.0, 1.6, 6.8), "-x"), ((-4.4, 2.1, -17.0), "+z"), ((2.6, 1.5, -18.5), "+z"),
                                    ((-16.2, 1.6, -18.5), "+z"), ((21.0, 1.9, -13.6), "-x"), ((9.0, 1.4, -13.9), "+x"), ((-3.0, 2.4, -15.0), "-z"), ((2.9, 1.2, -15.0), "-z"))):
        k, place = on(at, face, i)
        with place:
            P.bare_bricks(k, ((3, 4, 5, 4, 2), (2, 4, 3), (4, 5, 3, 2))[i % 3])
    # Stone brackets under the tavern's balcony, whose slab is one big carved piece.
    k = f.maker("balcony")
    for z in (-.1, 1.2, 2.5):
        k.block((.62, .30, .20), (-9.5 + .30, CEIL - .15, z), "trim", .035, skip="-x+y", grain="x")
        k.block((.95, .14, .22), (-9.5 + .46, CEIL - .06, z), "trim", .035, skip="-x+y", grain="x")
    # The bell tower.
    s = next(s for s in f.solids if s.get("part") == "tower")
    (lo, hi), top = bounds_any(s), s["at"][1] + s["size"][1]
    x, z = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    for face, at in (("+z", (x, 7.0, hi[2])), ("-z", (x, 7.0, lo[2])), ("+x", (hi[0], 7.0, z)), ("-x", (lo[0], 7.0, z))):
        k, place = on(at, face, "bell")
        with place:
            w, h = 1.15, 1.75
            xs = np.linspace(-w / 2, w / 2, 13)
            head = h - w / 2 + np.sqrt(np.maximum((w / 2) ** 2 - xs ** 2, 0))
            k.grid(np.stack([np.stack([xs, 0 * xs, 0 * xs + .01], 1), np.stack([xs, head, 0 * xs + .01], 1)]), "soot", np.stack([np.stack([xs, 0 * xs], 1), np.stack([xs, head], 1)]))
            P.voussoirs(k, w, h - w / 2, w / 2 - .001, 0, 0, n=9, proud=.07)
            for q in (-1, 1):
                for i in range(3):
                    k.block((.26, (h - w / 2) / 3 * .97, .14), (q * (w / 2 + .11), (h - w / 2) / 3 * (i + .5), 0), "trim", .02, skip="-z", wonk=.03)
            k.block((w + .5, .12, .22), (0, -.05, .02), "trim", .02, skip="-z", grain="x")
            k.lathe([(.36, .32), (.37, .36), (.30, .46), (.25, .66), (.22, .82), (.13, .93), (0, .95)], "brass", (0, .12, .0), 18, arc=1)
            k.beam((-w / 2, 1.16, .05), (w / 2, 1.16, .05), .10, .10, "oak", .015)
    k = f.maker("tower bands")
    for y in (6.5, top - .10):
        for face, at, w in (("+z", (x, y, hi[2]), hi[0] - lo[0]), ("-z", (x, y, lo[2]), hi[0] - lo[0]), ("+x", (hi[0], y, z), hi[2] - lo[2]), ("-x", (lo[0], y, z), hi[2] - lo[2])):
            with k.placed(at, FACE[face]):
                n = round(w / .7)
                for i in range(n):
                    k.block(((w + .16) / n * .985, .17, .16), (-(w + .16) / 2 + (w + .16) / n * (i + .5), 0, .0), "trim", .03, skip="-z", grain="x", wonk=.02)
    # The dovecote, with rows of nest holes.
    s = next(s for s in f.solids if s.get("part") == "dovecote")
    lo, hi = bounds_any(s)
    for face, at, w in (("-x", (lo[0], UP, (lo[2] + hi[2]) / 2), hi[2] - lo[2]), ("+z", ((lo[0] + hi[0]) / 2, UP, hi[2]), hi[0] - lo[0]), ("-z", ((lo[0] + hi[0]) / 2, UP, lo[2]), hi[0] - lo[0])):
        k, place = on(at, face, "doves")
        with place:
            for j in range(3):
                y = 1.0 + .42 * j
                k.block((w - .5, .05, .12), (0, y - .04, .02), "trim", .012, skip="-z", grain="x")
                n = int((w - .7) / .42)
                for i in range(n):
                    cx = (i - (n - 1) / 2) * .42
                    a = np.linspace(0, math.pi, 9)
                    pts = [(cx + .09, y, .008), *[(cx + math.cos(t) * .09, y + .12 + math.sin(t) * .09, .008) for t in a], (cx - .09, y, .008)]
                    k.face(pts, "soot")
    # Washing over the bakery roof and the alley.
    for a, b, n in (((13.0, 5.75, -9.0), (17.6, 5.9, -7.2), 5), ((-9.0, 5.0, -15.0), (-10.5, 5.1, -18.5), 3), ((6.0, 4.9, -15.0), (5.0, 5.0, -18.5), 3)):
        k = f.maker(f"washing{a}")
        P.washing(k, a, b, cloths=n)
        if a[2] == -9.0:
            k.lathe([(.05, 0), (.045, 2.45), (0, 2.5)], "timber", (13.0, UP, -9.0), 8)


# ---------------------------------------------------------------- everything that grows


def green(f):
    vines, pink = ("vine-0", "vine-1"), ("bougainvillea-0", "bougainvillea-1", "vine-1")
    for d in f.layout.drawn:
        part, at, (w, h, l) = d.get("part"), d["at"], d["size"]
        if part == "vines":
            with (k := f.maker(f"vines{at}")).placed((at[0], at[1] - .02, at[2])):
                P.vine_roof(k, w, l, vines if at[1] < 4 else pink)
        elif part in ("olive", "fig"):
            trunk = next(s for s in f.solids if s.get("part") == "trunk" and abs(s["at"][0] - at[0]) < .5 and abs(s["at"][2] - at[2]) < .6)
            y = trunk["at"][1]
            with (k := f.maker(part)).placed(trunk["at"]):
                P.tree(k, trunk["size"][0] / 2, trunk["size"][1] + .1, at[1] - y + h * .5, (w / 2, h / 2, l / 2), ("olive-0", "olive-1") if part == "olive" else vines, 900 if part == "olive" else 420,
                       .62 if part == "olive" else .72, 8 if part == "olive" else 6)
    for s in f.solids:
        if s.get("part") == "planter":
            w, h, l = s["size"]
            k = f.maker(f"planter{s['at']}")
            n = round(l / .30)
            for i in range(n):
                P.bush(k, (s["at"][0], h + .10, s["at"][2] - l / 2 + l / n * (i + .5)), .22, .20, ("herb", "geranium-red") if i % 2 else ("herb", "daisy"), 14)
    climb = [  # A path up a wall, its thickness, what grows, how thickly, and the way out of the wall.
        ([(-9.42, 0, -7.3), (-9.40, .9, -7.25), (-9.42, 1.9, -7.35), (-9.42, 2.9, -7.2), (-9.42, 3.9, -6.6), (-9.42, 4.15, -5.4), (-9.42, 4.0, -4.0)], .05, pink, 60, .55, (1, 0, 0)),
        ([(-11.6, 3.3, -10.94), (-10.6, 3.55, -10.94), (-9.2, 3.45, -10.94), (-7.6, 3.6, -10.94), (-6.0, 3.4, -10.94)], .03, pink, 50, .5, (0, 0, 1)),
        ([(11.94, 0, -.2), (11.92, .9, -.35), (11.94, 1.9, -.2), (11.94, 2.9, -.5), (11.94, 3.7, -1.4), (11.94, 4.0, -3.0)], .045, vines, 50, .5, (-1, 0, 0)),
        ([(-20.54, 0, -14.0), (-20.54, 1.4, -13.9), (-20.54, 2.7, -14.1), (-20.54, 4.0, -13.4), (-20.54, 4.6, -11.9)], .045, ("ivy", "vine-0"), 55, .6, (1, 0, 0)),
        ([(-13.6, LOW, 11.06), (-13.5, LOW + 1.2, 11.06), (-13.7, LOW + 2.4, 11.06), (-14.6, -.1, 11.06), (-16.0, .5, 11.06)], .04, ("ivy", "vine-1"), 60, .6, (0, 0, 1)),
        ([(6.0, .75, 11.08), (7.0, .85, 11.08), (8.6, .75, 11.08), (10.2, .85, 11.08), (11.6, .6, 11.08)], .03, pink, 60, .55, (0, 0, 1)),
        ([(20.94, 0, 10.4), (20.94, 1.4, 10.2), (20.94, 2.6, 10.4), (20.94, 3.6, 9.6), (20.94, 4.2, 8.0)], .045, pink, 55, .55, (-1, 0, 0)),
        ([(20.94, 0, -10.6), (20.94, 1.6, -10.8), (20.94, 3.0, -10.5), (20.94, 4.6, -11.2)], .04, ("ivy", "vine-1"), 60, .6, (-1, 0, 0)),
        ([(-8.9, 0, -15.06), (-9.0, 1.3, -15.06), (-8.8, 2.4, -15.06), (-9.6, 3.0, -15.06), (-11.0, 3.3, -15.06)], .04, pink, 55, .5, (0, 0, -1)),
        ([(-.9, 0, -18.44), (-.7, 1.6, -18.44), (-.9, 3.0, -18.44), (-.3, 4.6, -18.44)], .04, ("ivy", "vine-0"), 55, .5, (0, 0, 1)),
        ([(3.6, LOW, 11.06), (3.7, LOW + 1.4, 11.06), (3.5, LOW + 2.6, 11.06), (4.4, -.2, 11.06), (5.4, .2, 11.06)], .04, ("ivy", "vine-0"), 55, .5, (0, 0, 1))]
    for i, (path, thick, kinds, dense, spread, back) in enumerate(climb):
        P.climber(f.maker(f"climber{i}"), _smooth(path), thick, kinds, dense, spread, back=back, bare=.0 if path[0][1] > 0 else .12)
    # Cypresses that stand outside the walls.
    for i, (x, y, z, h, r) in enumerate(((-23.6, 0, 9.0, 8.4, .95), (-23.2, 0, 7.0, 6.8, .8), (23.6, 0, 12.6, 7.6, .9), (23.0, -3, 15.0, 8.6, .95), (-23.6, -3, 14.0, 8.0, .9), (-23.0, -3, 17.4, 6.4, .8),
                                         (23.6, -5, 21.5, 7.4, .85), (-12.0, -8, 24.0, 6.6, .8), (-10.4, -8, 25.2, 7.4, .85), (14.6, -8, 24.4, 7.0, .8))):
        with (k := f.maker(f"cypress{i}")).placed((x, y, z), 40 * i):
            P.cypress(k, h, r)
    # Grass along the foots of walls.
    k = f.maker("grass")
    for axis, sign, at, a, b, foot, top, _ in f.surface.runs(lambda c: c[7].split(":")[0] in ("plaster", "masonry")):
        mid = np.zeros(3)
        mid[axis], mid[2 - axis], mid[1] = at + sign * .2, (a + b) / 2, foot + .4
        if top - foot < .4 or b - a < .6 or f.room_at(mid) or not f._on_floor(axis, sign, at, (a + b) / 2, foot) or foot > 1:
            continue
        for u in np.arange(a + .2, b - .2, 1.15):
            if k.r.random() < .55:
                p = np.zeros(3)
                p[axis], p[2 - axis], p[1] = at + sign * .10, u + k.r.uniform(-.3, .3), foot
                P.grass(k, p, k.r.integers(3, 6), .09, .24)
    for x, y, z in ((2.9, 0, .55), (3.2, 0, -1.0), (-.6, 0, -2.4), (-3.2, 0, -2.4), (.2, 0, .7), (-1.0, 0, 3.2), (4.6, 0, 1.6), (5.7, 0, 3.8), (5.75, 0, 6.2), (8.25, 0, 4.4), (8.2, 0, 6.15), (-6.0, 0, 3.4),
                    (-3.6, 0, 5.2), (3.0, 0, -7.2), (-1.8, 0, -7.0), (9.4, 0, -6.4), (-7.2, LOW, 14.9), (-5.2, LOW, 13.7), (10.2, LOW, 13.4), (8.6, LOW, 18.2), (6.2, LOW, 16.2), (1.0, LOW, 16.8), (-12.0, LOW, 15.0)):
        for _ in range(2):
            P.grass(k, (x + k.r.uniform(-.2, .2), y, z + k.r.uniform(-.2, .2)), k.r.integers(3, 6), .08, .20)


def _smooth(path, n=5):
    """A Catmull-Rom curve through the points."""
    p = np.array(path, "f8")
    q = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        for t in np.arange(n) / n:
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array([*out, p[-1]])


# ---------------------------------------------------------------- beyond the walls


def _ridges(x, y, seed=11):
    """Worn mountain ridges between 0 and 1: smooth noise folded over, at four sizes."""
    table = np.random.default_rng(seed).random((64, 64))
    total, high, size = 0, .5, 1.0
    for _ in range(4):
        i, j = np.floor(x * size).astype(int), np.floor(y * size).astype(int)
        p, q = x * size - i, y * size - j
        p, q = p * p * (3 - 2 * p), q * q * (3 - 2 * q)
        n = sum(table[(i + a) % 64, (j + b) % 64] * (p if a else 1 - p) * (q if b else 1 - q) for a in (0, 1) for b in (0, 1))
        total, high, size = total + high * (1 - np.abs(2 * n - 1)), high * .5, size * 2.1
    return total


def distance(f):
    """The town below, the sea and the hills. Nobody gets there."""
    k = f.maker("distance")
    q = k.r
    s = 420
    for i in range(4):
        x0, x1 = -s + i * s / 2, -s + (i + 1) * s / 2
        k.quad((x0, -14, s), (x1, -14, s), (x1, -14, 34), (x0, -14, 34), "sea")
    # The slope the town stands on, and the fields round the village.
    def land(x, z):
        away = np.maximum(np.maximum(np.abs(x) - 24, -z - 22), 0)
        down = np.clip((z - 11) / 8.7, 0, 1)
        rough = .4 * np.sin(x * .3) * np.cos(z * .4) + .8 * np.sin(x * .11 + 1) * np.sin(z * .09)
        return -.35 - 2.85 * down * down * (3 - 2 * down) - np.maximum(z - 19.7, 0) * .42 + rough * np.minimum(1, away / 8 + np.maximum(z - 24, 0) / 8) + away * .05
    for xs, zs in ((np.linspace(-110, 110, 45), np.linspace(18.9, 48, 11)), (np.linspace(-110, -22.05, 19), np.linspace(-90, 18.9, 31)), (np.linspace(22.05, 110, 19), np.linspace(-90, 18.9, 31)),
                   (np.linspace(-22.05, 22.05, 12), np.linspace(-90, -19.55, 15))):
        x, z = np.meshgrid(xs, zs)
        k.grid(np.stack([x, land(x, z), z], -1), "far:land", np.stack([x, z], -1) / 8, flip=True)
    for i in range(34):
        x = -58 + i * 3.5 + q.uniform(-1, 1)
        z = 25 + q.uniform(0, 15)
        if abs(x) < 5 and z < 28:
            z += 6
        w, h, d = q.uniform(3, 4.6), q.uniform(3.0, 5.2), q.uniform(3.4, 5)
        y = float(land(np.float64(x), np.float64(z))) - 1.2
        k.block((w, h, d), (x, y + h / 2, z), ("plaster:cream", "plaster:ochre", "plaster:rose", "plaster:apricot")[q.integers(0, 4)], .05, skip="-y")
        rise = w * .24
        for sx in (-1, 1):
            c = [(x + sx * (w / 2 + .3), y + h - .12, z + d / 2 + .3), (x + sx * (w / 2 + .3), y + h - .12, z - d / 2 - .3), (x, y + h + rise, z - d / 2 - .3), (x, y + h + rise, z + d / 2 + .3)]
            k.face(c if sx > 0 else c[::-1], "far:roof")
        for sz in (-1, 1):
            c = [(x - w / 2, y + h, z + sz * d / 2), (x + w / 2, y + h, z + sz * d / 2), (x, y + h + rise, z + sz * d / 2)]
            k.face(c if sz > 0 else c[::-1], "plaster:cream")
        for j in range(2):
            wx = x + (j - .5) * w * .45
            k.quad((wx - .3, y + h * .55, z - d / 2 - .01), (wx - .3, y + h * .55 + .8, z - d / 2 - .01), (wx + .3, y + h * .55 + .8, z - d / 2 - .01), (wx + .3, y + h * .55, z - d / 2 - .01), "pane")
    # Hills on both sides of the bay, and behind the houses.
    for seed, (cx, cz, wide, deep, high, mat) in enumerate(((-190, 120, 150, 110, 46, "far:hill"), (210, 150, 170, 120, 58, "far:hill"), (60, 380, 260, 80, 40, "far:haze"), (-160, 360, 200, 80, 30, "far:haze"),
                                                            (-60, -120, 160, 60, 44, "far:hill"), (90, -140, 170, 70, 56, "far:hill"))):
        u, v = np.meshgrid(np.linspace(-1, 1, 97), np.linspace(-1, 1, 41))
        shape = np.cos(u * math.pi / 2) ** 1.1 * np.cos(v * math.pi / 2) ** 1.3
        rough = .62 + .55 * _ridges(u * 2.4 + seed * 7.3, v * 1.8 + seed * 3.1) + .10 * np.sin(u * 4 + seed)
        k.grid(np.stack([cx + u * wide, -16 + high * shape * rough, cz + v * deep], -1), mat, np.stack([u, v], -1) * 6, flip=True)
