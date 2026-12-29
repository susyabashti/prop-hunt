"""The finished Redrock Gulch: painted boards that the sun has peeled, shingles, red rock and cracked earth."""
import math

import numpy as np

import parts as P
import town_sheets as signs
from builder import CORNER, FACE, Finish, _middle, bounds_any, boxed_in
from gulch import (ADIT, ASSAY, ASSAY_UP, BANK, BANK_DOWN, BARBER, BARN, CEIL, E, FL, GROCER, GROCER_UP, HATCH, HAY_DROP, HOTEL, HOTEL_CELLAR, HOTEL_DOWN, HOTEL_UP, HOUSE, LOW, MINE, N, S, SALOON, SALOON_CELLAR, SALOON_DOWN, SALOON_UP, SHERIFF, SLAB,
                   STABLE, STABLE_UP, STORE, TOP, TUNNELS, UNDERTAKER, UNDERTAKER_UP, UP, VAULT, W, inner)
from house import UPWARDS, Corners, board, books_in, post, rug, sides, turned, wall_place, wooden_rail, workbench
from mesh import metres, rot_x, rot_y, rot_z
from town_rooms import dress
from pier import clad, covered_cargo, great_casks, lining, rock, shakes, stack

TAU = 2 * math.pi
FLAT = np.array([[1, 0, 0], [0, 1, 0]])
CAVES = [MINE, *TUNNELS]
CELLARS = [SALOON_CELLAR, VAULT, HOTEL_CELLAR]
HOUSES = {  # Rooms upstairs or not, what it is painted with outside and inside, and its trimmings.
    "Sheriff": (SHERIFF, False, "clapboard:plum", "barnwood:honey", "white"), "Saloon": (SALOON, True, "clapboard:cream", "wallpaper:rose", "cherry"), "Barber": (BARBER, False, "clapboard:sky", "barnwood:mint", "white"),
    "Undertaker": (UNDERTAKER, True, "clapboard:white", "barnwood:grey", "tar"), "Bank": (BANK, False, "clapboard:sage", "wallpaper:green", "white"), "Assay office": (ASSAY, True, "barnwood:log", "barnwood:honey", "hewn"),
    "Grocer": (GROCER, True, "clapboard:white", "barnwood:cream", "leaf"), "Stable": (STABLE, True, "barnwood:grey", "barnwood:grey", "white"), "Dark house": (HOUSE, True, "clapboard:plum", "wallpaper:dusk", "olive"),
    "Hotel": (HOTEL, True, "clapboard:rose", "wallpaper:sky", "teal"), "General store": (STORE, False, "clapboard:ochre", "barnwood:honey", "white")}
UPSTAIRS = {"Saloon rooms": "Saloon", "Undertaker's rooms": "Undertaker", "Log house": "Assay office", "Grocer's loft": "Grocer", "Hayloft": "Stable", "Shuttered room": "Dark house", "Hotel rooms": "Hotel", "Barber's roof": "Barber", "Sheriff's roof": "Sheriff",
            "Bank roof": "Bank", "Store roof": "General store", "Jail alley": "Sheriff", "Barn loft": "Barn", "Long balcony": "Stable"}
ROOMS = [(*inner(r), 0 if name == "Stable" else FL, 2.75 if name == "General store" else CEIL, "boards:warm" if name in ("Hotel", "Bank") else "planks:warm") for name, (r, *_) in HOUSES.items() if name != "Stable"]
ROOMS += [(*inner(STABLE), 0, CEIL, "dirt:straw"), (-5.7, -18.2, 2.7, -14.8, UP, 6.4, "planks:warm"), (-.1, -19.6, 2.7, -18.2, UP, 6.4, "planks:warm"), (*inner(BARN), 0, 6.4, "dirt:straw"), (-20.8, -4.6, -16.3, -4.4, FL, CEIL, "planks:warm")]
ROOMS += [(*inner(r), UP, TOP, "boards" if name != "Stable" else "planks:warm") for name, (r, up, *_) in HOUSES.items() if up]
ROOMS += [(*r, LOW, -SLAB, "dirt:mine") for r in CAVES] + [(*r, LOW, -SLAB, "paving:warm") for r in CELLARS]
NOT_WALLS = {"rail", "post", "boardwalk", "sign", "panel", "shelves", "counter", "vault shelves", "table", "tuns", "stage", "gallows post", "gallows beam", "sack", "wagon", "wagon cover", "cart", "trough", "trough water", "cell bed", "desk", "gun rack",
             "crates", "deck", "bar", "back bar", "piano", "card table", "bed for people", "barber's shelf", "barber's chair", "bathtub", "barber's pole", "workbench", "coffin", "upright coffins", "cupboard", "tombstone", "cross", "dead tree", "teller",
             "great safe", "hay", "hearth", "front desk", "sheet", "outhouse", "trunk", "pine", "rock", "lintel", "logs", "gate post", "gate beam", "skull", "pit prop", "ore heap", "tank", "ramp", "bars"}


def owner(s, p):
    """Which house a wall belongs to."""
    if s["area"] in HOUSES or s["area"] == "Barn":
        return s["area"]
    return UPSTAIRS.get(s["area"])


def look(s, axis, sign, p):
    """What a piece of a wall or floor is covered with."""
    part, kind = s.get("part"), s["look"].split(":")[0]
    if part in NOT_WALLS:
        return None
    room = next((r for r in ROOMS if r[0] < p[0] < r[2] and r[1] < p[2] < r[3] and r[4] - .1 < p[1] < r[5] + .1), None)
    cave = p[1] < -SLAB + .06 and any(r[0] - .1 < p[0] < r[2] + .1 and r[1] - .1 < p[2] < r[3] + .1 for r in (*CAVES, ADIT))
    if part == "step":
        return ("planks:dark" if s["look"] == "wood" else "masonry") if boxed_in(s, axis, sign) else None
    if part == "under ramp":
        return "redrock" if kind == "earth" else None if axis == 1 else "clapboard:ochre"
    if part == "fence":
        return "barnwood:fence"
    if axis == 1 and sign > 0:
        if room:
            return room[6]
        if p[1] > 5.5:
            return "barnwood:roof"
        if kind == "earth":
            return "dirt"
        return "barnwood:roof" if p[1] > 2.5 else "planks:dark"
    if axis == 1:
        if cave:
            return "redrock:mine"
        return "planks:dark"
    if p[1] < -SLAB and kind == "earth" or p[1] < 0 and kind == "earth":
        return "redrock:mine" if cave or not room else "masonry"
    if kind == "timber":
        name = owner(s, p)
        if name == "Barn":
            return "barnwood:red" if not room else "barnwood:grey"
        if name in HOUSES:
            return HOUSES[name][2 if not room else 3]
        return "clapboard:cream"
    return "planks:dark"


def indoors(cell):
    p = _middle(cell)
    return any(r[0] < p[0] < r[2] and r[1] < p[2] < r[3] and r[4] - .1 < p[1] < r[5] + .1 for r in ROOMS)


def build(layout):
    f = Finish(layout, ROOMS, {})
    f.fine = .0105  # Twelve houses of boards are a great many boxes.
    f.surfaces(look, covers=lambda s: "loosely" if s.get("part") == "step" else s.get("part") not in NOT_WALLS)
    f.steps(lambda s: ("honey", "hewn") if f.room_at((s["at"][0], s["at"][1] + s["size"][1] + .05, s["at"][2])) else ("driftwood", "tar"))
    railings(f)
    f.openings(wishes)
    trimmings(f)
    walks(f)
    ramps(f)
    roofs(f)
    ceilings(f)
    furniture(f)
    over_the_doors(f)
    rocks(f)
    dressing(f)
    dress(f)
    f.lamps()
    beyond(f)
    return f


# ---------------------------------------------------------------- walls


def trimmings(f):
    """Boards up the corners of every house, along its foot and under its roof, and a skirting indoors."""
    k = f.maker("corners")
    for name, (rect, up, wall, _, trim) in [*HOUSES.items(), ("Barn", (BARN, True, "barnwood:red", "", "white"))]:
        mine = lambda c, name=name, wall=wall: c[7] == wall and owner(c[8], None) == name and not indoors(c)
        top = {"Barn": 6.4, "General store": 2.75}.get(name, TOP if up else UP)
        for sx, x in ((-1, rect[0]), (1, rect[2])):
            for sz, z in ((-1, rect[1]), (1, rect[3])):
                near = [(x - sx * .1, z + sz * .1), (x + sx * .1, z - sz * .1), (x + sx * .1, z + sz * .1)]
                if any(r[0] < a < r[2] and r[1] < b < r[3] for a, b in near for r in [h[0] for h in HOUSES.values()] + [BARN]) or not (W < x + sx * .1 < E and N < z + sz * .1 < S):
                    continue
                with k.placed((x, 0, z), CORNER[sx, sz]):
                    k.block((.20, top, .20), (-.07, top / 2, -.07), trim, .014, grain="y", skip="-y")
        clad(f, f"foot {name}", mine, 0, .22, "tar" if trim != "tar" else "wet", .035)
        clad(f, f"eaves {name}", mine, top - .22, top, trim, .06, over=.05)
        if up and name not in ("Barn", "Stable"):
            clad(f, f"storey {name}", mine, UP - .16, UP + .06, trim, .05, over=.04)
    # The false fronts end in a moulding on brackets, which is what makes them grand.
    for s in f.solids:
        if s.get("part") != "false front":
            continue
        name = owner(s, None) or UPSTAIRS.get(s["area"])
        trim = HOUSES[name][4]
        (lo, hi) = bounds_any(s)
        wide = 0 if hi[0] - lo[0] > hi[2] - lo[2] else 2
        if hi[1] - lo[1] < .5 and hi[1] < 5 or hi[1] < 4.9:
            continue
        a, b, mid = lo[wide], hi[wide], (lo[2 - wide] + hi[2 - wide]) / 2
        with k.placed((mid, hi[1], (a + b) / 2) if wide == 2 else ((a + b) / 2, hi[1], mid), 90 if wide == 2 else 0):
            w, deep = b - a, hi[2 - wide] - lo[2 - wide]
            k.block((w + .30, .12, deep + .42), (0, .06, 0), trim, .025, grain="x")
            k.block((w + .16, .12, deep + .24), (0, -.05, 0), trim, .03, grain="x")
            for q in (-1, 1):
                for x in np.linspace(-w / 2 + .15, w / 2 - .15, max(2, round(w / .62))):
                    k.block((.10, .26, .14), (x, -.22, q * (deep / 2 + .05)), trim, .02, grain="y", taper=(1, 1.4))
    skirting = lambda c: indoors(c) and c[7].split(":")[0] in ("wallpaper", "clapboard", "barnwood")
    for floor in (FL, UP):
        clad(f, "skirting", skirting, floor, floor + .16, "hewn", .03)
    papered = lambda c: indoors(c) and c[7].startswith("wallpaper")
    for floor in (FL, UP):
        clad(f, "rail", papered, floor + .92, floor + 1.0, "hewn", .045)
        for i in range(4):
            clad(f, f"dado{i}", papered, floor + .16 + i * .19, floor + .16 + (i + 1) * .19, "honey" if i % 2 else "hewn", .022)


# ---------------------------------------------------------------- openings


def wishes(o, sign, outside):
    name = o["area"] if o["area"] in HOUSES or o["area"] == "Barn" else UPSTAIRS.get(o["area"], "Saloon")
    trim = HOUSES[name][4] if name in HOUSES else "white"
    kind, at = o["kind"], o["along"]
    if name in ("Stable", "Barn") and kind == "arch":
        return dict(draw=lambda k, w, h, t, *_: barn_doors(k, w, h, t, trim))
    if kind == "window":
        if o["sill"] == 0:                                                  # A gap in a false front, to climb through onto the porch.
            return dict(draw=lambda k, w, h, t, *_: frame(k, w, h, t, trim, sill=True))
        paint = {"Hotel": "teal", "Dark house": "olive", "Grocer": "leaf", "Saloon": "cherry", "Bank": "sage", "Undertaker": "tar", "Sheriff": "red", "Assay office": "hewn"}.get(name, "teal")
        return dict(draw=lambda k, w, h, t, *_: casement(k, w, h, t, trim, paint if outside else None))
    if not outside:
        return dict(draw=lambda k, w, h, t, *_: frame(k, w, h, t, "hewn"))
    paint = {"Saloon": "cherry", "Sheriff": "red", "Barber": "cobalt", "Undertaker": "tar", "Bank": "leaf", "Assay office": "hewn", "Grocer": "leaf", "Dark house": "olive", "Hotel": "teal", "General store": "red"}.get(name, "timber")
    main = name == "Saloon" and o["axis"] == "z" and o["sill"] == 0
    return dict(draw=lambda k, w, h, t, *_: swing_doors(k, w, h, t, trim) if main else doorway(k, w, h, t, trim, paint, 1 if int(at * 10) % 2 else -1, o["floor"] != "ground"))


def frame(k, w, h, t, mat, sill=False):
    for z, yaw in ((0, 0), (-t, 180)):
        with k.placed((0, 0, z), yaw):
            for s in (-1, 1):
                k.block((.15, h, .05), (s * (w / 2 + .065), h / 2, .018), mat, .010, skip="-z-y", grain="y")
            k.block((w + .36, .17, .055), (0, h + .075, .02), mat, .010, skip="-z", grain="x")
            k.block((w + .46, .055, .11), (0, h + .185, .045), mat, .012, skip="-z", grain="x")
            if sill:
                k.block((w + .40, .08, .10), (0, -.034, .03), mat, .014, skip="-z", grain="x")
    lining(k, w, h, t, mat)
    if sill:
        k.block((w, .03, t), (0, .005, -t / 2), mat, .004, grain="x")


def leaf(k, w, h, paint, glass=True):
    """A panelled door, its lower corner at the origin, reaching along +X."""
    k.block((w, h, .045), (w / 2, h / 2, .024), paint, .008, skip="-z", grain="y")
    rows = ((.10, .36), (.42, .54)) + (() if glass else ((.60, .94),))
    for a, b in rows:
        for u in (.29, .71):
            k.block((w * .34, h * (b - a), .02), (w * u, h * (a + b) / 2, .05), paint, .016, skip="-z", grain="y")
    if glass:
        k.quad((w * .12, h * .60, .048), (w * .88, h * .60, .048), (w * .88, h * .93, .048), (w * .12, h * .93, .048), "pane")
        for a, b, c, d in ((.12, .60, .88, .60), (.12, .93, .88, .93), (.12, .60, .12, .93), (.88, .60, .88, .93), (.5, .60, .5, .93)):
            k.beam((w * a, h * b, .055), (w * c, h * d, .055), .035, .03, paint, .006)
    k.lathe([(0, 0), (.014, 0), (.014, .03), (.03, .045), (.026, .07), (0, .078)], "brass", (w * .90, h * .47, .045), 12, rot_x(90))


def doorway(k, w, h, t, trim, paint, side, bare):
    """A way in, with its door folded back flat against the wall."""
    frame(k, w, h, t, trim)
    if not bare:
        with k.placed((side * (w / 2 + .15), FL + .02, .055), scale=(side, 1, 1)):
            leaf(k, w - .08, h - FL - .08, paint)


def swing_doors(k, w, h, t, trim):
    """The saloon's: two short doors of slats, pushed open against the posts."""
    frame(k, w, h, t, trim)
    for s in (-1, 1):
        with k.placed((s * (w / 2 - .02), 0, .04), 0, turn=rot_y(-s * 68), scale=(1, 1, 1)):
            b, lo, hi = w / 2 - .10, FL + .48, FL + 1.55
            for x in (.03, b):
                k.block((.07, hi - lo, .04), (-s * x, (lo + hi) / 2, 0), "cherry", .010, grain="y")
            arch = lambda x: hi - .05 + .13 * math.sin(math.pi * x / b)
            for y in (lo + .04, (lo + hi) / 2):
                k.block((b, .08, .04), (-s * b / 2, y, 0), "cherry", .010, grain="x")
            k.beam((-s * .03, arch(0), 0), (-s * b * .5, arch(b / 2), 0), .04, .09, "cherry", .010)
            k.beam((-s * b * .5, arch(b / 2), 0), (-s * b, arch(b), 0), .04, .09, "cherry", .010)
            for y in np.arange(lo + .11, hi - .04, .062):
                if abs(y - (lo + hi) / 2) > .05:
                    k.block((b - .06, .05, .012), (-s * b / 2, y, 0), "red", .003, rot_x(-32), grain="x")
            for y in (lo + .12, hi - .15):
                k.lathe([(.018, -.06), (.018, .06)], "brass", (0, y, 0), 8)


def casement(k, w, h, t, trim, paint):
    """A window whose lower half is pushed up, so that people can climb through."""
    frame(k, w, h, t, trim, sill=True)
    for y in (h - .05, h - .28):
        k.block((w, .05, .05), (0, y, -t / 2), trim, .008, grain="x")
    for x in np.linspace(-w / 2, w / 2, 4):
        k.block((.035, .28, .04), (x, h - .16, -t / 2), trim, .006, grain="y")
    k.quad((-w / 2, h - .28, -t / 2), (w / 2, h - .28, -t / 2), (w / 2, h, -t / 2), (-w / 2, h, -t / 2), "clear")
    if paint:
        for s in (-1, 1):
            with k.placed((s * (w / 2 + .15), .01, .01)):
                P.shutter(k, min(.5, w * .40), h - .02, paint, s)


def barn_doors(k, w, h, t, trim):
    """Planks and a big white cross, slid open along an iron rail."""
    frame(k, w, h, t, trim)
    k.block((w * 2 + .5, .07, .035), (0, h + .30, .06), "iron", .008, grain="x")
    half = w / 2 + .04
    for s in (-1, 1):
        with k.placed((s * (w / 2 + .14 + half / 2), .03, .05)):
            n = max(3, round(half / .20))
            for i in range(n):
                k.block((half / n * .97, h + .12, .035), (-half / 2 + half / n * (i + .5), h / 2 + .06, .02), "red", .007, skip="-z", grain="y")
            for y in (.10, h * .5, h + .04):
                k.block((half, .14, .03), (0, y, .05), trim, .008, skip="-z", grain="x")
            for x in (-1, 1):
                k.block((.12, h + .10, .028), (x * (half / 2 - .06), h / 2 + .06, .048), trim, .008, skip="-z", grain="y")
            for a, b in ((.17, h * .5 - .07), (h * .5 + .07, h - .03)):
                k.beam((-half / 2 + .1, a, .046), (half / 2 - .1, b, .046), .024, .11, trim, .006, up=(0, 1, .01))
            for x in (-half * .32, half * .32):
                k.block((.05, .30, .02), (x, h + .16, .07), "iron", .005)
                k.lathe([(.02, -.02), (.055, -.018), (.055, .018), (.02, .02)], "iron", (x, h + .33, .085), 14, rot_x(90))


# ---------------------------------------------------------------- walks, porches and roofs


def walks(f):
    """Boardwalks, balconies and planks from roof to roof: every board is there."""
    for i, s in enumerate(s for s in f.solids if s.get("part") in ("boardwalk", "deck", "stage")):
        k = f.maker(f"walk{i}")
        (w, h, d), part = s["size"], s["part"]
        along_x = w >= d
        long, wide = (w, d) if along_x else (d, w)
        across = part != "deck" or wide > 1.4                            # Boards lie across a walk, and along a bridge.
        with k.placed(s["at"], 0 if along_x else 90):
            if across:
                n = max(2, round(long / .235))
                for j in range(n):
                    k.block((long / n * .965, .05, wide + k.r.uniform(-.015, .03)), (-long / 2 + long / n * (j + .5), h - .025 + k.r.uniform(-.004, .002), 0), ("driftwood", "grey", "silver", "driftwood")[k.r.integers(0, 4)], .010, wonk=.02, grain="z")
                for z in (-1, 1):
                    k.block((long, h - .05, .07), (0, (h - .05) / 2, z * (wide / 2 - .05)), "tar" if part == "boardwalk" else "driftwood", .012, skip="+y", grain="x")
                if part != "boardwalk":
                    k.quad((-long / 2, .012, wide / 2), (-long / 2, .012, -wide / 2), (long / 2, .012, -wide / 2), (long / 2, .012, wide / 2), "planks:dark")
                    for x in np.linspace(-long / 2 + .1, long / 2 - .1, max(2, round(long / 1.2))):
                        k.block((.09, .12, wide - .1), (x, -.05, 0), "tar", .012, grain="z")
            else:
                n = max(3, round(wide / .27))
                for j in range(n):
                    e = k.r.uniform(0, .10, 2)
                    k.block((long + e.sum(), h * .9, wide / n * .95), ((e[0] - e[1]) / 2, h * .53, -wide / 2 + wide / n * (j + .5)), ("driftwood", "grey", "silver")[k.r.integers(0, 3)], .012, wonk=.02, grain="x")
                for x in (-long * .36, long * .36):
                    k.block((.12, .07, wide + .04), (x, -.02, 0), "tar", .012, grain="z")


def ramps(f):
    """Porch roofs and other leaning roofs: split shingles on rafters."""
    for i, s in enumerate(s for s in f.solids if s.get("part") == "ramp"):
        if s["look"].startswith("earth"):
            k, (w, t, long) = f.maker("way down"), s["size"]
            with k.placed(s["at"], turn=turned(s)):
                k.quad((-w / 2, t, long / 2), (w / 2, t, long / 2), (w / 2, t, -long / 2), (-w / 2, t, -long / 2), "dirt:mine")
                for q in (-.42, .42):                                    # Rails for the ore carts.
                    k.block((.05, .05, long), (q, t + .02, 0), "iron", .010, grain="z")
                for z in np.arange(-long / 2 + .3, long / 2, .62):
                    k.block((1.3, .05, .16), (0, t + .004, z), "tar", .012, wonk=.05, grain="x")
            continue
        k = f.maker(f"porch{i}")
        w, t, long = s["size"]
        with k.placed(s["at"], turn=turned(s)):
            with k.placed((0, t - .075, -long / 2)):
                shakes(k, w + .16, long)
            k.quad((-w / 2, t - .07, -long / 2 + .02), (w / 2, t - .07, -long / 2 + .02), (w / 2, t - .07, long / 2), (-w / 2, t - .07, long / 2), "planks:warm", normal=(0, -1, 0))
            if s["area"] == "Store roof":
                continue
            for x in np.linspace(-w / 2 + .06, w / 2 - .06, max(2, round(w / .85))):
                k.block((.08, .10, long), (x, t - .12, 0), "driftwood", .012, grain="z", skip="+y")
            k.block((w + .10, .15, .05), (0, t - .10, -long / 2 + .01), "white" if s["area"] not in ("Wagon yard",) else "driftwood", .012, grain="x")
            for x in (-1, 1):
                k.block((.04, .14, long + .02), (x * (w / 2 + .03), t - .09, 0), "white" if s["area"] not in ("Wagon yard",) else "driftwood", .010, grain="z")


def roofs(f):
    for d in f.layout.drawn:
        if d["shape"] == "gable":
            wall = {"Undertaker's rooms": "clapboard:white", "Grocer's loft": "clapboard:white", "Shuttered room": "clapboard:plum", "Barn loft": "barnwood:red"}[d["area"]]
            shingled(f, d, wall, "white")
        elif d["shape"] == "pyramid":
            k = f.maker(f"little roof{d['at']}")
            (w, rise, dd), at = d["size"], d["at"]
            with k.placed(at):
                for yaw in (0, 90, 180, 270):
                    slope, pitch = math.hypot(w / 2, rise), math.degrees(math.atan2(rise, w / 2))
                    with k.placed((0, 0, 0), yaw):
                        c = np.array([(-w / 2, 0, w / 2), (w / 2, 0, w / 2), (0, rise, 0)])
                        k.face(c, "barnwood:shingle", uv=np.array([(0, .3), (w / 4, .3), (w / 8, 0)]))
    k = f.maker("chimneys")
    for x, y, z, h in ((-22.6, TOP, 2.6, 1.7), (-1.5, TOP + .4, -12.0, 1.9), (9.0, TOP, -4.4, 1.6), (14.0, TOP + .6, 20.0, 2.0), (-19.6, UP, 16.4, 1.7)):
        with k.placed((x, y, z)):
            k.block((.62, h, .62), (0, h / 2, 0), "brick", .01, skip="-y", grain="x")
            k.block((.76, .12, .76), (0, h, 0), "brick", .02, grain="x")
            k.lathe([(.14, 0), (.13, .32), (.10, .32), (.09, 0)], "black", (0, h + .05, 0), 12)


def shingled(f, piece, wall, trim):
    """A pitched roof of split shingles on a house of boards."""
    (w, rise, d), (x, y, z) = piece["size"], piece["at"]
    k = f.maker(f"shingles{x}{z}")
    long, span = (w, d) if piece["ridge"] == "x" else (d, w)
    with k.placed((x, y, z), 0 if piece["ridge"] == "x" else 90):
        slope, pitch = math.hypot(span / 2, rise), math.degrees(math.atan2(rise, span / 2))
        for yaw in (0, 180):
            with k.placed((0, 0, 0), yaw):
                with k.placed((0, 0, span / 2), turn=rot_y(180) @ rot_x(-pitch)):
                    shakes(k, long, slope)
                    P.under_roof(k, long, slope, .03, .55, tiled=False)
        for q in (-1, 1):
            k.block((long, .035, .20), (0, rise + .075, q * .075), "wet", .008, rot_x(q * pitch), grain="x")
        size = metres(wall)
        for s in (-1, 1):
            e, half = long / 2 - .32, span / 2 - .32
            c = np.array([(s * e, -.35, s * half), (s * e, -.35, -s * half), (s * e, rise * .32 / (span / 2) - .06, -s * half), (s * e, rise - .06, 0), (s * e, rise * .32 / (span / 2) - .06, s * half)])
            k.face(c, wall, uv=np.stack([-c[:, 2] * s / size, 1 - c[:, 1] / size], 1), normal=(s, 0, 0))
            for q in (-1, 1):
                k.beam((s * (long / 2 - .014), -.10, q * (span / 2 + .01)), (s * (long / 2 - .014), rise - .06, 0), .05, .20, trim, .012)  # A little proud of the roof's own edge.
            if rise > 1.5:                                               # A little round window under the ridge.
                with k.placed((s * e, rise * .42, 0), 90 * s):
                    k.lathe([(0, 0), (.24, 0)], "pane", (0, 0, .012), 20, rot_x(90))
                    k.tube(P.arc(0, 0, .26, 0, 360, 20) @ FLAT + (0, 0, .02), .035, trim, 6)
                    for a, b in (((-.24, 0), (.24, 0)), ((0, -.24), (0, .24))):
                        k.beam((*a, .02), (*b, .02), .03, .03, trim, .005)


def ceilings(f):
    for name, holes in (("Sheriff", ()), ("Saloon", (SALOON_UP,)), ("Barber", ()), ("Undertaker", (UNDERTAKER_UP,)), ("Bank", ()), ("Assay office", (ASSAY_UP,)), ("Grocer", (GROCER_UP,)), ("Stable", (STABLE_UP, HAY_DROP)), ("Dark house", ()), ("Hotel", (HOTEL_UP,))):
        rect, up, _, _, _ = HOUSES[name]
        r = inner(rect)
        way = "x" if r[2] - r[0] < r[3] - r[1] else "z"
        f.beams(r, CEIL, way, 1.2, (.13, .15), "hewn", holes)
        if up:
            f.beams(r, TOP, way, 1.5, (.15, .18), "hewn")
    f.beams(inner(STORE), 2.75, "z", 1.1, (.12, .12), "hewn")
    f.beams(inner(BARN), 6.4, "z", 1.5, (.18, .24), "tar")
    f.beams(SALOON_CELLAR, -SLAB, "x", 1.3, (.18, .20), "tar", (SALOON_DOWN,))
    f.beams(VAULT, -SLAB, "z", 1.3, (.18, .20), "tar", (BANK_DOWN,))
    f.beams(HOTEL_CELLAR, -SLAB, "x", 1.3, (.18, .20), "tar", (HOTEL_DOWN,))
    # Old timbers hold up the tunnels and the mine.
    k = f.maker("props")
    for x0, z0, x1, z1 in TUNNELS:
        way = 0 if x1 - x0 > z1 - z0 else 1
        a, b, c0, c1 = (x0, x1, z0, z1) if way == 0 else (z0, z1, x0, x1)
        for c in np.arange(a + .5, b - .2, 2.1):
            with k.placed((c, LOW, (c0 + c1) / 2) if way == 0 else ((c0 + c1) / 2, LOW, c), 90 if way == 0 else 0):
                half, h = (c1 - c0) / 2, -SLAB - LOW
                for s in (-1, 1):
                    k.block((.17, h - .16, .19), (s * (half - .04), (h - .16) / 2, 0), "tar", .03, rot_z(s * 1.5), skip="-y", grain="y", wonk=.05)
                k.block((half * 2, .19, .21), (0, h - .10, 0), "tar", .03, grain="x", wonk=.04)
    f.beams(MINE, -SLAB, "x", 1.9, (.22, .24), "tar")


# ---------------------------------------------------------------- railings and furniture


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
        if s["area"] in ("Back lot", "Main street", "North street", "Covered wagon"):
            split_rails(k, a, b, h, corners)
        elif s["area"] in ("Long balcony", "Log house"):
            wooden_rail(k, a, b, h, corners, "sun" if s["area"] == "Long balcony" else "honey", "white" if s["area"] == "Long balcony" else "hewn")
        else:
            wooden_rail(k, a, b, h, corners, "driftwood", "grey")


def split_rails(k, a, b, h, corners):
    """The corral, and rails to tie a horse to: rough poles through rough posts."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    n = max(1, round(np.linalg.norm(b - a) / 1.9))
    for i in range(n + 1):
        p = a + (b - a) * i / n
        if corners.free(p):
            k.turned([(.085, -.1), (.078, h * .5), (.074, h + .06), (.05, h + .11), (0, h + .12)], "driftwood", at=p, sides=9, sharp=(2,), wobble=.05)
    for y in (h - .10, h * .58, h * .24) if n > 1 else (h - .10,):
        t = np.linspace(0, 1, 2 * n + 1)[:, None]
        k.tube(a + (b - a) * t + UPWARDS * y + k.r.normal(0, .012, (2 * n + 1, 3)), .045, ("grey", "silver")[k.r.integers(0, 2)], 8, caps=True)


def furniture(f):
    done = 0
    for s in [*f.solids, *f.layout.drawn]:
        part = s.get("part")
        make = MAKERS.get(part)
        if not make or s["shape"] in ("gable", "pyramid"):
            continue
        done += 1
        w, h, d = s["size"]
        yaw = FACE[s["face"]] if "face" in s else 0 if w >= d else 90
        a, b = (w, d) if yaw in (0, 180) else (d, w)
        k = f.maker(f"{part}{done}")
        with k.placed(s["at"], yaw):
            make(k, a, h, b, {**s, "braces": f.braces(s)} if part == "post" else s)


def porch_post(k, w, h, d, s):
    """Square at the foot, turned above, with a bracket on either side of its head."""
    if s["area"] in ("Water tower", "Gallows", "Mine entrance", "Wagon yard"):
        return post(k, w, h, d, s, "tar" if s["area"] == "Mine entrance" else "driftwood", "grey")
    white = "white" if s["area"] not in ("Undertaker", "Assay office", "Long balcony", "Bank") else {"Undertaker": "tar", "Assay office": "hewn", "Long balcony": "sun", "Bank": "white"}[s["area"]]
    k.block((w, .95, d), (0, .475, 0), white, .012, skip="-y", grain="y")
    k.block((w + .05, .06, d + .05), (0, .95, 0), white, .014)
    k.block((w * .74, h - .95, d * .74), (0, .95 + (h - .95) / 2, 0), white, .022, skip="-y", grain="y")
    k.block((w + .04, .08, d + .04), (0, h - .42, 0), white, .014)
    for yaw in s["braces"]:
        with k.placed((0, 0, 0), yaw):
            t = np.linspace(0, math.pi / 2, 6)
            k.tube(np.stack([0 * t, h - .38 + .36 * np.sin(t), .04 + .36 * (1 - np.cos(t))], 1), .026, white, 6)
            k.beam((0, h - .06, .03), (0, h - .06, .46), .05, .06, white, .010)


def bottles(k, w, h, d):
    """What stands on the shelf behind a bar."""
    x = -w / 2 + .05
    while x < w / 2 - .05:
        r, t = k.r.uniform(.032, .045), min(h * .92, k.r.uniform(.20, .30))
        mat = ("glow", "copper", "leaf", "bronze", "olive", "wet")[k.r.integers(1, 6)]
        k.lathe([(0, 0), (r, 0), (r, t * .55), (r * .35, t * .76), (r * .35, t), (0, t)], mat, (x, 0, k.r.uniform(-.03, .05)), 9)
        x += r * 2 + k.r.uniform(.012, .05)


def parcels(k, w, h, d):
    """Tins, boxes and sacks in a shop."""
    x = -w / 2 + .04
    while x < w / 2 - .10:
        a, t = k.r.uniform(.12, .24), min(h * .9, k.r.uniform(.14, .32))
        if x + a > w / 2:
            break
        if k.r.random() < .5:
            k.block((a * .94, t, d * .6), (x + a / 2, t / 2, 0), ("red", "sun", "teal", "paper", "leaf", "cobalt", "honey")[k.r.integers(0, 7)], .012, skip="-y", wonk=.02)
        else:
            k.lathe([(0, 0), (a * .42, 0), (a * .42, t), (0, t)], ("copper", "cherry", "sage", "bronze")[k.r.integers(0, 4)], (x + a / 2, 0, 0), 12)
        x += a


def back_bar(k, w, h, d, s):
    """Bottles in front of a mirror, between columns."""
    P.cupboard(k, w, .95, d, "cherry")
    k.block((w, h - .96, .05), (0, .95 + (h - .96) / 2, -d / 2 + .03), "hewn", .008, grain="x")
    k.quad((-w * .30, 1.12, -d / 2 + .07), (w * .30, 1.12, -d / 2 + .07), (w * .30, h - .22, -d / 2 + .07), (-w * .30, h - .22, -d / 2 + .07), "mirror")
    for y in (1.12, h - .22):
        k.block((w * .62, .05, .04), (0, y, -d / 2 + .08), "gold", .012, grain="x")
    for x in (-w * .305, w * .305):
        k.block((.05, h - 1.30, .04), (x, 1.12 + (h - 1.34) / 2, -d / 2 + .08), "gold", .012, grain="y")
    for x in (-w / 2 + .07, w / 2 - .07):
        k.turned([(.055, .95), (.055, 1.02), (.035, 1.06), (.045, 1.5), (.035, h - .25), (.055, h - .20), (.055, h - .12)], "cherry", at=(x, 0, .02), sides=10)
    k.block((w + .08, .12, d + .04), (0, h - .06, 0), "cherry", .03, grain="x")
    for y in (.98, 1.42):
        for q in (-1, 1):
            with k.placed((q * w * .405, y, 0)):
                if y > 1:
                    k.block((w * .17, .03, .18), (0, -.015, 0), "cherry", .006)
                bottles(k, w * .16, .38, .2)


def bar(k, w, h, d, s):
    P.counter(k, w, h, d, "cherry", "honey")
    n = max(2, round(w / .8))
    for i in range(n):
        with k.placed((-w / 2 + w / n * (i + .5), h * .5, d / 2 + .004)):
            k.block((w / n * .66, h * .50, .02), (0, 0, 0), "cherry", .02, skip="-z", grain="y")
            k.block((w / n * .40, h * .32, .02), (0, 0, .014), "sun", .014, skip="-z", grain="y")
    k.tube([(-w / 2 + .1, .18, d / 2 + .06), (w / 2 - .1, .18, d / 2 + .06)], .022, "brass", 8, caps=True)
    for x in np.linspace(-w / 2 + .5, w / 2 - .5, 3):
        k.lathe([(0, 0), (.032, 0), (.036, .09), (.030, .09), (.028, .02), (0, .02)], "bronze", (x + k.r.uniform(-.1, .1), h, k.r.uniform(-.1, .1)), 10)


def piano(k, w, h, d, s):
    k.block((w, h - .06, d * .55), (0, (h - .06) / 2, -d * .22), "hewn", .015, skip="-y", grain="x")
    k.block((w + .06, .06, d * .62), (0, h - .03, -d * .20), "honey", .018, grain="x")
    k.block((w, .16, d * .48), (0, .66, d * .25), "hewn", .015, grain="x")
    k.quad((-w / 2 + .10, .7415, d * .49 - .03), (w / 2 - .10, .7415, d * .49 - .03), (w / 2 - .10, .7415, d * .20), (-w / 2 + .10, .7415, d * .20), "linen")
    n = 35
    for i in range(n):
        x = -w / 2 + .10 + (w - .20) * (i + .5) / n
        k.block((.002, .003, d * .28), (x + (w - .2) / n / 2, .742, d * .33), "black", 0, skip="-y")
        if i % 7 not in (2, 6):
            k.block((.020, .018, d * .17), (x + (w - .2) / n / 2, .75, d * .27), "black", .003, skip="-y")
    for x in (-1, 1):
        k.turned([(.05, 0), (.05, .05), (.03, .10), (.05, .30), (.035, .55), (.05, .60)], "honey", at=(x * (w / 2 - .06), 0, d * .42), sides=10)
        k.block((w * .30, h * .30, .02), (x * w * .24, h * .72, d * .06), "honey", .012, skip="-z", grain="y")
        k.tube([(x * w * .36, h * .74, d * .06), (x * w * .36, h * .72, d * .16), (x * w * .36, h * .80, d * .18)], .008, "brass", 6)
        k.lathe([(.018, 0), (.016, .10), (0, .11)], "linen", (x * w * .36, h * .80, d * .18), 8)
    k.block((w * .28, .22, .015), (0, h * .74, d * .10), "paper", .003, rot_x(-14))


def round_table(k, w, h, d, s, cloth=None):
    """A card table under green felt, its foot as wide as a barrel, so that nobody can hide in it."""
    r = min(w, d) / 2
    k.lathe([(0, h - .055), (r * 1.02, h - .055), (r * 1.06, h - .03), (r * 1.02, h), (r * .92, h + .002)], "honey", sides=30)
    k.lathe([(r * .92, h + .002), (0, h + .002)], cloth or "plush", sides=30)
    k.lathe([(r * .66, 0), (r * .70, .06), (r * .58, .12), (r * .52, h * .5), (r * .60, h - .10), (r * .74, h - .05)], "hewn", sides=16)
    for i in range(3):
        a = k.r.uniform(0, TAU)
        for j in range(3):
            k.block((.062, .002, .088), (math.cos(a + j * .16) * r * .55, h + .004 + j * .002, math.sin(a + j * .16) * r * .55), "linen", 0, rot_y(-math.degrees(a) + 90 + j * 12))


def barrel_table(k, w, h, d, s):
    P.slab_top(k, w, d, h, mat="honey", n=max(3, round(d / .22)))
    k.block((w - .16, h - .08, d - .16), (0, (h - .08) / 2, 0), "hewn", .02, skip="-y+y", grain="x")
    for x in (-1, 1):
        for z in (-1, 1):
            k.block((.09, h - .06, .09), (x * (w / 2 - .06), (h - .06) / 2, z * (d / 2 - .06)), "hewn", .012, skip="-y", grain="y")


def strongboxes(k, w, h, d, s):
    """Rows of iron doors with brass numbers."""
    k.block((w, h, d - .06), (0, h / 2, -.03), "black", .012, skip="-y", grain="x")
    n, m = max(2, round(w / .36)), max(3, round(h / .32))
    for i in range(n):
        for j in range(m):
            x, y = -w / 2 + w / n * (i + .5), h / m * (j + .5)
            k.block((w / n * .90, h / m * .88, .035), (x, y, d / 2 - .035), ("iron", "wet", "sage")[(i * 3 + j) % 3], .012, skip="-z")
            k.lathe([(0, 0), (.030, 0), (.026, .012), (0, .016)], "brass", (x + w / n * .24, y, d / 2 - .018), 10, rot_x(90))
            k.block((.07, .035, .006), (x - w / n * .18, y + h / m * .2, d / 2 - .016), "brass", .002, skip="-z")


def great_safe(k, w, h, d, s):
    k.block((w, h - .10, d - .10), (0, (h - .10) / 2 + .10, -.05), "olive", .05, grain="x")
    k.block((w + .04, .12, d), (0, .06, 0), "iron", .03, skip="-y")
    k.block((w * .84, h * .80, .09), (0, h * .52, d / 2 - .08), "olive", .03, skip="-z", grain="y")
    for q in (.94, .80):
        t = P.arc(0, 0, 1, 45, 405, 4) @ FLAT * (w * .84 * q * .62, h * .80 * q * .62, 1) + (0, h * .52, d / 2 - .032)
        k.tube(t, .008, "gold", 5)
    k.lathe([(0, 0), (.13, 0), (.12, .03), (.05, .045), (.05, .08), (0, .09)], "brass", (0, h * .66, d / 2 - .035), 24, rot_x(90))
    with k.placed((0, h * .42, d / 2 + .04)):
        k.tube(P.arc(0, 0, .17, 0, 360, 24) @ FLAT, .018, "brass", 8)
        for a in np.radians((0, 60, 120, 180, 240, 300)):
            k.tube([(0, 0, 0), (math.cos(a) * .25, math.sin(a) * .25, 0)], .013, "brass", 6, caps=True)
        k.lathe([(.045, -.08), (.045, .02), (0, .035)], "brass", (0, 0, 0), 14, rot_x(90))


def teller(k, w, h, d, s):
    """The counter, and brass bars above it that eyes go through."""
    P.counter(k, w, h, d, "olive", "honey")


def shelf(stock, mat="hewn"):
    return lambda k, w, h, d, s: P.shelves(k, w, h, d, stock, mat)


def gun_rack(k, w, h, d, s):
    k.block((w, h, d * .5), (0, h / 2, -d * .25), "hewn", .012, skip="-y", grain="y")
    k.block((w, .5, d), (0, .25, 0), "hewn", .012, skip="-y", grain="x")
    for y in (.72, 1.35):
        k.block((w, .07, .12), (0, y, d * .06), "honey", .010, grain="x")
    n = max(3, round(w / .14))
    for i in range(n):
        x = -w / 2 + w / n * (i + .5)
        k.block((.028, .42, .075), (x, .72, d * .16), "honey", .010, rot_x(-4), grain="y")
        k.tube([(x, .90, d * .15), (x, h - .10, d * .10)], .011, "black", 6, caps=True)


def crates(k, w, h, d, s):
    """Two or three crates side by side, one with its lid ajar."""
    n = max(1, round(w / .85))
    for i in range(n):
        a, hh = w / n * .97, h * (1 if i % 2 == 0 else .97)
        with k.placed((-w / 2 + w / n * (i + .5), 0, 0)):
            k.block((a - .06, hh - .03, d - .06), (0, hh / 2, 0), "shake", .01, skip="-y", grain="x")
            for _, side in sides(k, a, d):
                m = max(3, round(hh / .2))
                for j in range(m):
                    k.block((side - .02, hh / m * .94, .03), (0, hh / m * (j + .5), -.018), ("shake", "driftwood")[(i + j) % 2], .008, skip="-z", grain="x", wonk=.03)
                for x in (-1, 1):
                    k.block((.09, hh, .035), (x * (side / 2 - .05), hh / 2, .002), "driftwood", .010, skip="-z-y", grain="y")
                k.beam((-side / 2 + .1, .12, .004), (side / 2 - .1, hh - .12, .004), .03, .085, "driftwood", .008)
            P.slab_top(k, a, d, hh, thick=.035, over=.005, mat="shake", n=max(3, round(d / .2)))


def hay(k, w, h, d, s):
    """Loose hay, heaped up against the boards."""
    n, m = max(8, round(w / .11)), max(8, round(d / .11))
    u, v = np.meshgrid(np.linspace(-1, 1, n + 1), np.linspace(-1, 1, m + 1))
    # Points crowd towards the rim, where the sides are steep.
    u, v = np.sign(u) * (1 - (1 - np.abs(u)) ** 1.35), np.sign(v) * (1 - (1 - np.abs(v)) ** 1.35)

    def top(u, v):
        edge = np.clip((1 - np.maximum(np.abs(u), np.abs(v))) * 3.4, 0, 1) ** .55
        return edge, h * edge * (.86 + .14 * np.cos(u * 2.2) * np.cos(v * 1.9)) + .05 * np.sin(u * 17 + v * 5) * np.sin(v * 13) * edge
    edge, y = top(u, v)
    y = np.maximum(y + k.r.uniform(-.05, .05, u.shape) * edge, 0)
    x, z, rough = u * w / 2 * (1.02 - .06 * edge), v * d / 2 * (1.02 - .06 * edge), (edge > 0) & (edge < 1)
    x, z = x + k.r.uniform(-.04, .04, u.shape) * rough, z + k.r.uniform(-.04, .04, u.shape) * rough
    # The picture runs on down the sides instead of being stretched over them.
    down, side = h - y, np.abs(u) * w > np.abs(v) * d
    uv = np.stack([x + np.sign(u) * down * side, z + np.sign(v) * down * ~side], -1) / P.metres("haystack")
    k.grid(np.stack([x, y, z], -1), "haystack", uv, flip=True)
    for i in range(int(110 * w * d) + 90):
        a, b = k.r.uniform(-.96, .96, 2)
        if i % 2:                                                       # Half of the stalks stick out of its sides.
            rim = k.r.uniform(.74, .99) * k.r.choice((-1, 1))
            a, b = (rim, b) if k.r.random() < d / (w + d) else (a, rim)
        p = np.array([a * w / 2, float(top(a, b)[1]) * .98 + .01, b * d / 2])
        q = k.r.normal(0, .13, 3) * (1, .6, 1)
        k.tube([p - q, p + q + (0, .02, 0)], .007, ("straw", "sun", "honey", "straw")[k.r.integers(0, 4)], 3)


def bath(k, w, h, d, s):
    """A copper tub with a rolled rim, full of suds."""
    a = np.linspace(0, TAU, 33)
    ring = lambda q, y: np.stack([np.cos(a) * w / 2 * q, 0 * a + y, np.sin(a) * d / 2 * q], 1)
    P_ = [ring(.70, .08), ring(.80, .14), ring(.92, h * .5), ring(.98, h - .06), ring(1.0, h)]
    f = k._on_strip("copper", 2.0, .5)
    s_, t_ = np.meshgrid(np.linspace(0, 1, 33), np.linspace(0, 1, 5))
    k.grid(np.array(P_)[:, ::-1], "copper", f(s_, t_), closed_u=True)
    k.grid(np.array([ring(.96, h), ring(.93, h - .15)])[:, ::-1], "copper", f(s_[:2], t_[:2] * .3), closed_u=True)
    k.tube(ring(.98, h), .028, "copper", 8)
    k.face(ring(.93, h - .12)[:-1], "foam", normal=(0, 1, 0))
    for i in range(26):
        q, r = k.r.uniform(0, TAU), math.sqrt(k.r.random()) * .74
        b = k.r.uniform(.05, .11)
        k.lathe([(b, 0), (b * .9, b * .5), (b * .5, b * .85), (0, b)], "foam", (math.cos(q) * r * w / 2, h - .13, math.sin(q) * r * d / 2), 9)
    for x in (-1, 1):
        for z in (-1, 1):
            k.lathe([(0, 0), (.05, 0), (.06, .04), (.03, .10), (.05, .16)], "brass", (x * w * .30, 0, z * d * .28), 9)


def barber_chair(k, w, h, d, s):
    """Red leather and iron on one fat foot."""
    r = w / 2
    k.lathe([(0, 0), (r * .80, 0), (r * .80, .05), (r * .5, .09), (.09, .13), (.09, .34), (r * .4, .38)], "iron", sides=20)
    k.block((r * 1.5, .16, r * 1.45), (0, .46, .02), "velvet", .06)
    k.block((r * 1.4, .72, .13), (0, .84, -r * .72), "velvet", .055, rot_x(-10))
    k.block((r * .62, .17, .11), (0, h + .12, -r * .84), "velvet", .05)
    for x in (-1, 1):
        k.block((.08, .06, r * 1.3), (x * r * .84, .70, 0), "hewn", .025)
        k.tube([(x * r * .84, .68, r * .45), (x * r * .84, .45, r * .45), (x * r * .6, .40, r * .3)], .016, "brass", 7)
    k.block((r * 1.0, .03, .22), (0, .14, r * .95), "iron", .010, rot_x(-14))


def barber_pole(k, w, h, d, s):
    r = w / 2 * .78
    t = np.linspace(0, 1, 13)
    a = np.linspace(0, TAU, 25)
    for i in range(6):                                                   # Six bands wound twice round it.
        q = np.linspace(TAU * i / 6, TAU * (i + 1) / 6, 5)
        G = np.array([[(math.cos(b + u * TAU * 1.5) * r, u * h, math.sin(b + u * TAU * 1.5) * r) for b in q[::-1]] for u in t])
        mat = ("cherry", "white", "cobalt", "white", "cherry", "white")[i]
        s_, t_ = np.meshgrid(np.linspace(0, 1, 5), t)
        k.grid(G, mat, k._on_strip(mat, h, .15)(t_, s_))
    for y, sgn in ((0, -1), (h, 1)):
        k.lathe([(0, 0), (r * 1.4, 0), (r * 1.4, .06), (r * .8, .10), (r * .9, .16), (0, .24)], "gold", (0, y, 0), 16, np.diag([1, sgn, 1.0]) if sgn > 0 else rot_x(180))
    k.beam((0, h * .5, 0), (-.25, h * .5, 0), .04, .04, "iron", .006)


def coffin(k, w, h, d, s, lid=True):
    """Six sides of clean pine."""
    pts = [(-w / 2, -d * .28), (-w * .22, -d / 2), (w / 2, -d * .24), (w / 2, d * .24), (-w * .22, d / 2), (-w / 2, d * .28)]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:] + pts[:1]):
        k.beam((x0, h * .45, z0), (x1, h * .45, z1), .035, h * .86, "shake", .008)
    k.face([(x, h * .90, z) for x, z in pts], "wet" if not lid else "shake", normal=(0, 1, 0))
    if lid:
        for (x0, z0), (x1, z1) in zip(pts, pts[1:] + pts[:1]):
            k.beam((x0 * 1.02, h - .02, z0 * 1.04), (x1 * 1.02, h - .02, z1 * 1.04), .07, .045, "driftwood", .010)
        k.block((w * .30, .02, .06), (-w * .20, h - .02, 0), "brass", .005), k.block((.06, .02, d * .42), (-w * .20, h - .02, 0), "brass", .005)


def upright_coffins(k, w, h, d, s):
    n = max(2, round(w / .72))
    k.block((w, h * .9, d * .3), (0, h * .45, -d * .34), "wet", .01, skip="-y", grain="y")
    for i in range(n):
        x = -w / 2 + w / n * (i + .5)
        a = w / n * .92
        out = [(-a * .28, 0), (a * .28, 0), (a / 2, h * .70), (a * .30, h * .985), (-a * .30, h * .985), (-a / 2, h * .70)]
        k.face([(x + p, q, d / 2 - .03) for p, q in out], ("shake", "driftwood")[i % 2], normal=(0, 0, 1))
        for (x0, y0), (x1, y1) in zip(out, out[1:] + out[:1]):
            k.beam((x + x0, y0 + .02, d / 2 - .12), (x + x1, y1 - .01, d / 2 - .12), .22, .04, "driftwood", .010, up=(0, 0, 1))
        k.block((.07, a * 1.05, .02), (x, h * .62, d / 2 - .016), "tar", .005, skip="-z"), k.block((a * .5, .07, .02), (x, h * .72, d / 2 - .016), "tar", .005, skip="-z")


def tombstone(k, w, h, d, s):
    r = k.r
    with k.placed((0, 0, 0), turn=rot_z(r.uniform(-7, 7)) @ rot_x(r.uniform(-6, 6))):
        out = [(-w / 2, -.1), (w / 2, -.1)] + [tuple(p) for p in P.arc(0, h - w / 2, w / 2, 0, 180, 10)]
        for z, n in ((d / 2, 1), (-d / 2, -1)):
            k.face([(x, y, z) for x, y in out], "stone", normal=(0, 0, n))
        for (x0, y0), (x1, y1) in zip(out[1:], out[2:] + out[:1]):
            m = np.array([(x0 + x1) / 2, (y0 + y1) / 2 - h * .4, 0])
            k.quad((x0, y0, d / 2), (x1, y1, d / 2), (x1, y1, -d / 2), (x0, y0, -d / 2), "stone", normal=m)
        k.block((.05, .26, .012), (0, h * .62, d / 2 + .002), "mossy", .003, skip="-z"), k.block((.17, .05, .012), (0, h * .66, d / 2 + .002), "mossy", .003, skip="-z")
    k.block((w + .22, .14, 1.0), (0, .02, .55), "stone", .05, wonk=.04, skip="-y")


def cross(k, w, h, d, s):
    with k.placed((0, 0, 0), turn=rot_z(k.r.uniform(-9, 9))):
        k.block((.11, h, .07), (0, h / 2, 0), "grey", .014, wonk=.05, skip="-y", grain="y")
        k.block((.62, .11, .06), (0, h * .70, .035), "grey", .014, wonk=.05, grain="x")


def trough(k, w, h, d, s):
    """Boards round standing water, for the horses."""
    for z in (-1, 1):
        for j in range(3):
            k.block((w, h / 3 * .95, .06), (0, h / 3 * (j + .5), z * (d / 2 - .03)), ("grey", "driftwood", "silver")[j], .012, skip="-y" if j == 0 else "", grain="x", wonk=.03)
    for x in (-1, 1):
        k.block((.06, h * .96, d - .1), (x * (w / 2 - .08), h * .48, 0), "driftwood", .012, skip="-y", grain="z")
        for q in (-1, 1):
            k.block((.09, h + .06, .05), (x * (w / 2 - .22), h / 2, q * (d / 2 + .02)), "tar", .012, skip="-y", grain="y")
    k.quad((-w / 2 + .08, h - .13, d / 2 - .05), (w / 2 - .08, h - .13, d / 2 - .05), (w / 2 - .08, h - .13, -d / 2 + .05), (-w / 2 + .08, h - .13, -d / 2 + .05), "water")


def spoked(k, x, z, r, side):
    """A tall wheel, leaning on nothing: rim, tyre, spokes and hub."""
    with k.placed((x, r, z), 0 if side > 0 else 180):
        t = np.linspace(0, TAU, 25)
        k.tube(np.stack([np.cos(t) * (r - .055), np.sin(t) * (r - .055), 0 * t], 1), .045, "red", 7)
        k.tube(np.stack([np.cos(t) * (r - .015), np.sin(t) * (r - .015), 0 * t], 1), .022, "iron", 6)
        for i in range(12):
            a = TAU * i / 12
            k.beam((math.cos(a) * .08, math.sin(a) * .08, 0), (math.cos(a) * (r - .07), math.sin(a) * (r - .07), 0), .035, .045, "red", .008)
        k.lathe([(.05, -.12), (.11, -.10), (.13, 0), (.10, .10), (.06, .18), (0, .19)], "hewn", (0, 0, 0), 14, rot_x(90))


def wagon(k, w, h, d, s):
    """The box of a covered wagon, closed below by its toolboxes, on four wheels."""
    k.block((w - .1, h * .52, d * .62), (0, h * .32, 0), "tar", .02, skip="-y", grain="x")
    for z in (-1, 1):
        for j in range(3):
            k.block((w, h * .17, .05), (0, h * .52 + h * .165 * (j + .5), z * (d / 2 - .12)), ("teal", "teal", "blue")[j], .012, grain="x", wonk=.02)
    for x in (-1, 1):
        for j in range(3):
            k.block((.05, h * .17, d - .26), (x * (w / 2 - .05), h * .52 + h * .165 * (j + .5), 0), "teal", .012, grain="z")
    for x, r in ((-w * .31, .48), (w * .29, .60)):
        for z in (-1, 1):
            spoked(k, x, z * (d / 2 - .02), r, z)
        k.beam((x, r, -d / 2), (x, r, d / 2), .08, .08, "hewn", .015)
    k.beam((-w / 2, .5, 0), (-w / 2 - .55, .30, 0), .09, .09, "driftwood", .02)


def wagon_cover(k, w, h, d, s):
    """Patched canvas over five hoops, drawn together at both ends."""
    a, u = np.linspace(0, math.pi, 17), np.linspace(-1, 1, 21)
    sag = lambda x: 1 - .035 * np.abs(np.sin((x + 1) * 2 * math.pi)) ** .8
    G = np.array([[(x * w / 2 * 1.03, max(-.10, math.sin(q) ** .72 * h * sag(x)) + (.0 if 0 < q < math.pi else -.16), math.cos(q) * (abs(math.cos(q)) ** -.35 if abs(math.cos(q)) > .01 else 1) * (d / 2 - .04) * (.98 + .03 * sag(x))) for x in u] for q in a])
    P.two_sided(k, G, "canvas", np.stack(np.meshgrid(np.linspace(0, w / 2, 21), np.linspace(0, 1.4, 17)), -1), .012)
    for x in (-1, 1):                                                    # The ends are drawn in to a dark hole.
        e = np.array([[(x * w / 2 * (1.03 - .10 * q), h * .46 + (p[1] - h * .46) * (1 - q * .72), p[2] * (1 - q * .72)) for p in G[:, 0]] for q in np.linspace(0, 1, 6)])
        fold = 1 + .10 * np.sin(np.arange(17) * 2.4)[None, :] * np.linspace(0, 1, 6)[:, None]
        e[..., 2] *= fold
        k.grid(e, "canvas", np.stack(np.meshgrid(np.linspace(0, 1, 17), np.linspace(0, .5, 6)), -1), flip=x < 0)
        k.face([(x * w / 2 * .94, h * .46 + (p[1] - h * .46) * .28, p[2] * .28) for p in G[:, 0]], "soot", normal=(x, 0, 0))
    for x in np.linspace(-.96, .96, 5):
        k.tube(np.array([(x * w / 2 * 1.03, max(-.1, math.sin(q) ** .72 * h) + .012, math.cos(q) * (abs(math.cos(q)) ** -.35 if abs(math.cos(q)) > .01 else 1) * (d / 2 - .015)) for q in a]), .012, "rope", 5)


def cart(k, w, h, d, s):
    """A freight cart, loaded and roped down."""
    k.block((w - .1, h * .40, d * .56), (0, h * .24, 0), "tar", .02, skip="-y", grain="x")
    n = round(w / .24)
    for i in range(n):
        k.block((w / n * .96, .06, d), (-w / 2 + w / n * (i + .5), h * .50, 0), ("driftwood", "grey")[i % 2], .010, grain="z")
    with k.placed((0, h * .53, 0)):
        covered_cargo(k, w - .5, h * .45, d - .25, s)
    for x in (-w * .30, w * .30):
        for z in (-1, 1):
            spoked(k, x, z * (d / 2 + .02), .43, z)
    for z in (-.35, .35):
        k.beam((-w / 2, h * .42, z), (-w / 2 - .7, .16, z), .07, .07, "driftwood", .015)


def sacks(k, w, h, d, s):
    """A flour sack at the end of a rope. Nothing else hangs in this town."""
    k.lathe([(0, 0), (w * .42, .03), (w * .54, h * .20), (w * .50, h * .50), (w * .34, h * .72), (w * .13, h * .82), (w * .17, h * .90), (w * .22, h * .96), (0, h * .94)], "canvas", sides=18, wobble=.05)
    k.tube(P.arc(0, 0, w * .14, 0, 360, 12) @ np.array([[1, 0, 0], [0, 0, 1]]) + (0, h * .82, 0), .016, "rope", 6)
    k.tube([(0, h * .82, 0), (.01, h * 1.4, 0), (0, h + 1.05, 0)], .017, "rope", 7)


def logs(k, w, h, d, s):
    P.logs(k, w, h, d)


def outhouse(k, w, h, d, s):
    """Boards, a door, and a moon cut into it."""
    n = 6
    for i, a in sides(k, w - .06, d - .06):
        for j in range(n):
            k.block((a / n * .97, h, .04), (-a / 2 + a / n * (j + .5), h / 2, .0), ("grey", "driftwood", "silver")[(i + j) % 3], .010, skip="-z-y", grain="y", wonk=.03)
        for x in (-1, 1):
            k.block((.09, h, .05), (x * a / 2, h / 2, .02), "driftwood", .012, skip="-y", grain="y")
    with k.placed((0, .06, d / 2 - .01)):
        P.door_leaf(k, w * .62, h - .30, "teal", 4, round_top=False)
        a = np.radians(np.linspace(60, 300, 14))
        moon = np.concatenate([np.stack([np.cos(a), np.sin(a)], 1), np.stack([np.cos(a[::-1]) * .62 + .30, np.sin(a[::-1]) * .86], 1)]) * .09
        k.mesh.put("soot", [(x, y + h * .68, .058) for x, y in moon], np.tile((0, 0, 1.), (28, 1)), moon, [t for i in range(13) for t in ([i, 27 - i, i + 1], [i + 1, 27 - i, 26 - i])] + [t[::-1] for i in range(13) for t in ([i, 27 - i, i + 1], [i + 1, 27 - i, 26 - i])])


def hearth(k, w, h, d, s):
    k.block((w - .016, h - .008, d * .55), (0, h / 2 - .004, -d * .22), "masonry", .02, skip="-y", grain="x")
    for x in (-1, 1):
        k.block((w * .22, h * .74, d), (x * w * .39, h * .37, 0), "masonry", .03, skip="-y", grain="x")
    k.block((w + .16, .12, d + .10), (0, h * .78, .02), "hewn", .025, grain="x")
    k.block((w, h * .20, d * .8), (0, h * .90, -d * .10), "masonry", .02, grain="x")
    k.quad((-w * .28, .02, -d * .02 + .012), (w * .28, .02, -d * .02 + .012), (w * .28, h * .72, -d * .02 + .012), (-w * .28, h * .72, -d * .02 + .012), "soot")
    for i in range(3):
        k.tube([(-w * .2, .07 + (i == 2) * .1, d * .1 + (i % 2) * .16), (w * .2, .08 + (i == 2) * .1, d * .12 + (i % 2) * .14)], .05, "bark", 8, caps=True)
    for i in range(7):
        x = k.r.uniform(-.16, .16) * w
        k.lathe([(.035, 0), (.05, .06), (.02, .16), (0, k.r.uniform(.2, .32))], "flame", (x, .12, d * .16), 7)


def tank(k, w, h, d, s):
    """The water tank: rusty corrugated iron under a pointed hat."""
    r, n = w / 2, 132
    a = np.linspace(0, TAU, n + 1)
    rib = 1 + .014 * np.sin(np.arange(n + 1) * TAU / 4)
    y = np.linspace(.10, h - .02, 6)
    G = np.array([[(math.cos(q) * r * .985 * b, v, math.sin(q) * r * .985 * b) for q, b in zip(a[::-1], rib[::-1])] for v in y])
    s_, t_ = np.meshgrid(np.linspace(0, TAU * r / 4, n + 1), y / 4)
    k.grid(G, "barnwood:tin", np.stack([s_, t_], -1), closed_u=True)
    for v in (.12, h * .36, h * .68, h - .05):
        k.tube(P.arc(0, 0, r * 1.01, 0, 360, 40) @ np.array([[1, 0, 0], [0, 0, 1]]) + (0, v, 0), .022, "iron", 6)
    k.lathe([(0, .10), (r, .10)], "tar", sides=24)
    with k.placed((0, h - .02, 0)):
        for i in range(12):
            q = TAU * i / 12
            p0, p1 = (np.array([math.cos(b) * (r + .16), 0, math.sin(b) * (r + .16)]) for b in (q, q + TAU / 12))
            top, m = np.array([0, .95, 0]), np.array([math.cos(q + TAU / 24), 1.4, math.sin(q + TAU / 24)])
            k.face([p0, top, p1], "barnwood:shingle", uv=np.array([(0, .4), (.15, 0), (.3, .4)]), normal=m)
            k.face([p0, top, p1], "planks:dark", uv=np.array([(0, .4), (.15, 0), (.3, .4)]), normal=-m)
        k.lathe([(.05, .90), (.07, .98), (.03, 1.05), (.06, 1.12), (0, 1.2)], "iron", sides=10)
    k.tube([(r * .7, .3, r * .7), (r * .95, .25, r * .95), (r * 1.05, -.3, r * 1.05)], .06, "iron", 9)


def ore(k, w, h, d, s):
    """Broken rock with a glint of gold in it."""
    k.block((w - .3, h * .7, d - .3), (0, h * .35, 0), "redrock:mine", .1, wonk=.06, skip="-y")
    for _ in range(int(26 * w * d) + 10):
        a, b = k.r.uniform(-1, 1, 2)
        e = k.r.uniform(.13, .24)
        top = h * (1 - .75 * max(abs(a), abs(b)) ** 2)
        y = max(e * .4, k.r.uniform(.4, 1) * top - e * .5)
        rock(k, (a * (w / 2 - e * .8), y, b * (d / 2 - e * .8)), np.array((e, e * .75, e * .85)) * .8, "gold" if k.r.random() < .10 else "redrock:mine")


def skull(k, w, h, d, s):
    """A longhorn's, bleached white. It looks along +Z or away from it, over the gate."""
    for face in (0, 180):
        with k.placed((0, h * .45, 0), face):
            k.block((.30, .24, .12), (0, .12, .02), "plaster:bone", .05, taper=1.05)
            k.block((.15, .34, .11), (0, -.13, .03), "plaster:bone", .045, taper=1.7)
            for x in (-1, 1):
                k.lathe([(0, 0), (.045, 0)], "soot", (x * .085, .09, .083), 12, rot_x(90))
                k.lathe([(0, 0), (.018, 0)], "soot", (x * .035, -.24, .092), 8, rot_x(90))
    for x in (-1, 1):
        t = np.linspace(0, 1, 9)
        k.tube(np.stack([x * (.14 + .62 * t), h * .45 + .16 + .05 * np.sin(t * 3) + .34 * t ** 2.4, 0 * t], 1), .048, "plaster:bone", 9, radii=1.05 - .92 * t)


def pine_tree(k, w, h, d, s):
    """A pine: rings of dark sprays that hang a little, each ring wider than the one above. The origin is where the needles begin."""
    q, n = k.r, 900
    prof = lambda t: w / 2 * (1 - t) ** .85 * (.80 + .20 * np.abs(np.sin(t * 22)))
    t = np.linspace(0, .98, 24)
    k.lathe(np.stack([prof(t) * .66, t * h * 1.05], 1), "leafcore", sides=12)
    t = (np.arange(n) + .5) / n
    t = 1 - np.sqrt(1 - t)
    a = np.arange(n) * 2.399963
    out = np.stack([np.cos(a), 0 * a, np.sin(a)], 1)
    p = out * prof(t)[:, None] * .86 + np.stack([0 * t, t * h * 1.08, 0 * t], 1)
    size = (.80 - .42 * t) * q.uniform(.85, 1.2, n)
    ups = out + (0, -.28, 0) + q.normal(0, .10, (n, 3))
    k.cards(p - P.unit_rows(ups) * size[:, None] * .35, ups, out * .3 + (0, 1, 0), size, [P.SPRIGS[f"cypress-{i % 2}"] for i in range(n)], shade=P.unit_rows(out + (0, .5, 0)))


def dead_tree(k, w, h, d, s):
    q = k.r

    def limb(p, way, long, r, deep):
        t = np.linspace(0, 1, 7)[:, None]
        bow = q.normal(0, .22, 3) * long
        path = p + way * long * t + bow * t * (1 - t) + np.array([0, .10, 0]) * long * t * t
        k.tube(path, r, "silver", 9 if deep == 0 else 6, radii=1 - .55 * t[:, 0], caps=True)
        if deep < 3:
            for i in range(3 if deep == 0 else 2):
                a, u = q.uniform(0, TAU), q.uniform(.55, 1)
                side = way + np.array([math.cos(a), q.uniform(-.1, .4), math.sin(a)]) * .95
                limb(path[round(u * 6)], side / np.linalg.norm(side), long * q.uniform(.42, .6), r * .50, deep + 1)
    limb(np.array([0, -.2, 0.]), np.array([.10, 1, .05]), h * .72, w * .48, 0)


def sheet_out(k, w, h, d, s):
    """A bed sheet on the line. It reaches the ground, so nobody can see past it."""
    n, m = round(w / .07), 14
    u, v = np.meshgrid(np.linspace(-1, 1, n + 1), np.linspace(1, 0, m + 1))
    fold = (.035 * np.sin(u * w * 4.6 + .6 * np.sin(v * 3)) + .012 * np.sin(u * w * 12)) * (1.25 - .7 * v)
    x, y = u * w / 2, .02 + v * (h - .05)
    slack = .30 * (1 - v) ** .7 * np.cos(u * math.pi / 2)
    mat = "canvas:red" if s["look"].endswith("red") else "canvas"
    for z in (1, -1):
        k.grid(np.stack([x, y, fold + z * .010], -1), mat, np.stack([(x + 9) / 2, y / 2], -1), flip=z > 0, slack=slack)
    for e in (-1, 1):
        k.turned([(.055, 0), (.05, h * .6), (.042, h + .10), (0, h + .12)], "driftwood", at=(e * (w / 2 + .10), 0, 0), sides=9, wobble=.04)
    k.tube([(-w / 2 - .10, h, 0), (0, h - .025, 0), (w / 2 + .10, h, 0)], .010, "rope", 5)
    for x in np.linspace(-w / 2 + .1, w / 2 - .1, max(3, round(w / .5))):
        k.block((.022, .09, .035), (x, h - .02, 0), "honey", .005)


def board_sign(k, w, h, d, s):
    """A painted board over a door, on the side that looks at the street."""
    name = {"SALOON": "saloon", "HOTEL": "hotel", "BANK": "bank", "SHERIFF": "sheriff", "BARBER": "barber", "UNDERTAKER": "undertaker", "GROCERIES": "groceries", "GENERAL STORE": "general", "ASSAY OFFICE": "assay"}[s["says"]]
    x, y, z = s["at"]
    away = {"SALOON": 90, "BARBER": 90, "UNDERTAKER": 90, "SHERIFF": 90, "BANK": 180, "GROCERIES": 180, "ASSAY OFFICE": 180}.get(s["says"], 0)
    here = 0 if s["size"][0] >= s["size"][2] else 90
    with k.placed((0, h / 2, 0), away - here):
        painted(k, name, w, h, both=s["says"] != "BANK")


def painted(k, name, w, h, both=False, thick=.05):
    l, t, r, b = signs.place(name)
    k.block((w, h, thick), (0, 0, 0), "hewn", .008, skip="+z" + ("-z" if both else ""), grain="x")
    for yaw in (0, 180) if both else (0,):
        with k.placed(yaw=yaw):
            k.face([(-w / 2, -h / 2, thick / 2), (w / 2, -h / 2, thick / 2), (w / 2, h / 2, thick / 2), (-w / 2, h / 2, thick / 2)], "signs", uv=np.array([(l, b), (r, b), (r, t), (l, t)]))
            for y in (-1, 1):
                k.block((w + .06, .05, .035), (0, y * h / 2, thick / 2 + .005), "hewn", .010, skip="-z", grain="x")
            for x in (-1, 1):
                k.block((.05, h, .035), (x * w / 2, 0, thick / 2 + .005), "hewn", .010, skip="-z", grain="y")


def bars(k, w, h, d, s):
    """Iron bars of a cell."""
    for x in np.arange(-w / 2 + .06, w / 2, .125):
        k.tube([(x, 0, 0), (x, h, 0)], .016, "iron", 7)
    for y in (.03, h * .5, h - .03) if h > 1 else (.03, h - .03):
        k.block((w, .05, .035), (0, y, 0), "iron", .008, grain="x")


def cell_bed(k, w, h, d, s):
    k.block((w, .10, d), (0, h - .16, 0), "hewn", .02, grain="x")
    k.block((w, h - .2, .05), (0, (h - .2) / 2, d / 2 - .03), "hewn", .012, skip="-y", grain="x")
    k.block((w - .06, .13, d - .05), (0, h - .06, 0), "linen", .05, grain="x")
    k.block((w * .55, .03, d + .01), (w * .18, h + .01, 0), "felt", .012, wonk=.02, grain="z")


def desk(k, w, h, d, s):
    workbench(k, w, h, d, body="hewn", top="honey")
    k.block((.34, .012, .24), (-.1, h + .012, .02), "paper", .002, rot_y(8))
    k.lathe([(0, 0), (.05, 0), (.04, .05), (.02, .06), (0, .06)], "black", (w * .32, h, -.1), 10)


def front_desk(k, w, h, d, s):
    P.counter(k, w, h, d, "teal", "honey")
    k.lathe([(0, 0), (.06, 0), (.055, .02), (.02, .05), (0, .055)], "brass", (w * .3, h, 0), 14)
    k.block((.42, .05, .30), (-w * .1, h + .03, 0), "paper", .012)


MAKERS = {"post": porch_post, "back bar": back_bar, "bar": bar, "piano": piano, "card table": round_table, "table": barrel_table, "vault shelves": strongboxes, "great safe": great_safe, "teller": teller, "gun rack": gun_rack, "crates": crates, "hay": hay,
          "bathtub": bath, "barber's chair": barber_chair, "barber's pole": barber_pole, "coffin": coffin, "upright coffins": upright_coffins, "tombstone": tombstone, "cross": cross, "trough": trough, "wagon": wagon, "wagon cover": wagon_cover, "cart": cart,
          "sack": sacks, "logs": logs, "outhouse": outhouse, "hearth": hearth, "tank": tank, "ore heap": ore, "skull": skull, "pine": pine_tree, "dead tree": dead_tree, "sheet": sheet_out, "sign": board_sign, "bars": bars, "cell bed": cell_bed, "desk": desk,
          "front desk": front_desk, "tuns": great_casks, "workbench": lambda k, w, h, d, s: workbench(k, w, h, d, body="grey", top="driftwood"), "panel": lambda k, w, h, d, s: P.panel(k, w, h, d, "hewn"),
          "shelves": lambda k, w, h, d, s: P.shelves(k, w, h, d, "jars" if s["at"][1] < 0 else parcels, "hewn"), "barber's shelf": lambda k, w, h, d, s: (P.cupboard(k, w, h, d, "honey", "white"), mirror(k, w, h, d)),
          "counter": lambda k, w, h, d, s: P.counter(k, w, h, d, "tar" if s["at"][1] < 0 else "leaf" if s["area"] == "Grocer" else "red", "honey"), "cupboard": lambda k, w, h, d, s: P.cupboard(k, w, h, d, "hewn", "olive"),
          "bed for people": lambda k, w, h, d, s: P.bed_for_people(k, w, h, d, ("red", "blue", "yellow", "green")[int(abs(s["at"][0] * 3)) % 4]), "trunk": lambda k, w, h, d, s: k.tube([(0, -.2, 0), (.03, h * .5, 0), (0, h, 0)], w * .5, "bark", 12, radii=[1.25, .85, .5]),
          "pit prop": lambda k, w, h, d, s: post(k, w, h, d, {**s, "braces": [0, 90, 180, 270]}, "tar", "tar"), "gallows post": lambda k, w, h, d, s: k.block((w, h, d), (0, h / 2, 0), "driftwood", .02, skip="-y", grain="y", wonk=.02),
          "gallows beam": lambda k, w, h, d, s: k.block((w + .3, h, d), (0, h / 2, 0), "driftwood", .025, grain="x", wonk=.02), "lintel": lambda k, w, h, d, s: k.block((w + .4, h + .06, d + .1), (0, h / 2, 0), "tar", .035, grain="x", wonk=.04),
          "gate post": lambda k, w, h, d, s: k.turned([(.17, 0), (.15, h * .5), (.14, h), (.09, h + .06), (0, h + .07)], "driftwood", sides=11, sharp=(2,), wobble=.04), "gate beam": lambda k, w, h, d, s: k.tube([(-w / 2, h / 2, 0), (0, h / 2 + .04, 0), (w / 2, h / 2, 0)], .13, "driftwood", 11, caps=True)}


def mirror(k, w, h, d):
    with k.placed((0, h + .62, -d / 2 + .04)):
        k.quad((-w * .40, -.42, .02), (w * .40, -.42, .02), (w * .40, .42, .02), (-w * .40, .42, .02), "mirror")
        for a, b in (((-.41, -.44), (.41, -.44)), ((-.41, .44), (.41, .44)), ((-.41, -.44), (-.41, .44)), ((.41, -.44), (.41, .44))):
            k.beam((a[0] * w, a[1], .02), (b[0] * w, b[1], .02), .05, .06, "gold", .014)
    for x in np.linspace(-w * .42, w * .42, 7):
        r = k.r.uniform(.028, .045)
        k.lathe([(0, 0), (r, 0), (r, .10), (r * .4, .15), (r * .4, .19), (0, .20)], ("cobalt", "leaf", "bronze", "cherry", "sun")[k.r.integers(0, 5)], (x, h, d * .2), 9)


# ---------------------------------------------------------------- red rock and what lies about


def crag(k, x0, z0, x1, z1, high, seed, bulge=.55, step=.8):
    """The outside of a block of rock, broken into ledges. Its corners stay where the layout has them, and it only leans outwards."""
    rows = [(0, .35), (high * .25, .20), (high * .28, .42), (high * .55, .10), (high * .58, .34), (high * .84, .02), (high * .88, .22), (high, -.10)]
    pts = []
    for (ax, az), (bx, bz) in zip(((x0, z1), (x1, z1), (x1, z0), (x0, z0)), ((x1, z1), (x1, z0), (x0, z0), (x0, z1))):
        n = max(2, round(math.hypot(bx - ax, bz - az) / step))
        for i in range(n):
            pts.append((ax + (bx - ax) * i / n, az + (bz - az) * i / n))
    pts = np.array(pts)
    mid = np.array([(x0 + x1) / 2, (z0 + z1) / 2])
    out = np.stack([np.clip((pts[:, 0] - mid[0]) / (x1 - x0) * 2, -1, 1) ** 5, np.clip((pts[:, 1] - mid[1]) / (z1 - z0) * 2, -1, 1) ** 5], 1)
    r = np.random.default_rng(seed)
    grid = []
    for y, lean in rows:
        j = r.uniform(-.5, .5, len(pts))
        e = pts + out * (np.maximum(0, lean + j * .30) * bulge)[:, None]
        grid.append(np.stack([e[:, 0], y + r.uniform(-.06, .06, len(pts)) * (0 < y < high), e[:, 1]], 1))
    G = np.array(grid)
    G = np.concatenate([G, G[:, :1]], 1)
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([pts, pts[:1]]), axis=0), axis=1))])
    uv = np.stack([np.broadcast_to(along / 8, G.shape[:2]), 1 - G[..., 1] / 8], -1)
    k.grid(G, "redrock", uv, sharp=True)
    k.face(G[-1][:-1], "redrock", uv=G[-1][:-1][:, [0, 2]] / 8, normal=(0, 1, 0))


def rocks(f):
    """The hill with the mine in it, closer to a mountain than to the four blocks that it is."""
    k = f.maker("mine hill")
    for i, s in enumerate(s for s in f.solids if s.get("part") == "rock"):
        lo, hi = bounds_any(s)
        if lo[1] < .1:
            crag(k, lo[0], lo[2], hi[0], hi[2], hi[1], 40 + i, .30)
        else:
            k.block((hi[0] - lo[0] + .1, hi[1] - lo[1], hi[2] - lo[2]), (lo + hi) / 2, "redrock", .06, wonk=.03)
    for x, y, z, e in ((20.2, 3.6, -11.6, 1.0), (24.2, 3.6, -12.2, 1.2), (22.2, 3.7, -13.4, 1.3), (20.6, 3.6, -16.4, 1.4), (23.6, 3.6, -18.0, 1.7), (21.2, 3.6, -20.2, 1.5), (19.3, .2, -10.2, .5), (24.6, .2, -9.5, .5), (19.0, .1, -13.2, .45), (19.1, .1, -18.4, .55)):
        rock(k, (x, y, z), np.array((e, e * .72, e * .9)), "redrock")
    # The frame round the way in, and rails that come out of it.
    k = f.maker("rails")
    for q in (-.42, .42):
        k.block((.05, .06, 3.2), (22.2 + q, .03, -8.4), "iron", .010, grain="z")
    for z in np.arange(-9.8, -6.9, .62):
        k.block((1.3, .05, .16), (22.2, .012, z), "tar", .012, wonk=.05, grain="x")
    with k.placed((22.2, 3.12, -9.62)):
        painted(k, "mine", 1.9, .40)


def over_the_doors(f):
    """Signs that hang into the street, posters, and a clock that always says noon."""
    def on(at, face, name, w, h, both=False):
        k = f.maker(f"sign{name}{at}")
        with k.placed(at, FACE[face]):
            painted(k, name, w, h, both, .035)
    on((-6.07, 2.95, -.9), "-x", "livery", 1.5, .32)
    on((E - .32, 3.05, 7.6), "-x", "gulch", 2.6, .45)
    on((-16.0, 4.9, -7.5), "+x", "baths", 1.4, .48)
    on((8.9, 4.0, 3.02), "+z", "rooms", 1.3, .45)
    on((-18.0, 2.75, -4.17), "+z", "nocredit", 1.2, .41)
    for i, (at, face, name) in enumerate((((-16.98, 1.75, 13.1), "+x", "wanted boot"), ((-16.98, 1.70, 13.65), "+x", "wanted cactus"), ((-16.98, 1.75, 16.3), "+x", "wanted hat"), ((-15.98, 1.7, -3.9), "+x", "wanted barrel"), ((-15.98, 1.72, 3.9), "+x", "swing"),
                                          ((-8.7, 1.7, 13.98), "-z", "wanted teapot"), ((3.9, 1.75, 13.98), "-z", "wanted boot"), ((5.8, 1.7, 3.02), "+z", "swing"), ((17.6, 1.7, 2.52), "+z", "wanted cactus"), ((-6.02, 1.8, 2.2), "-x", "wanted hat"),
                                          ((-6.02, 1.75, -8.3), "-x", "swing"), ((-22.6, 1.9, 12.98), "-z", "wanted barrel"), ((-24.68, 1.9, 16.2), "+x", "wanted teapot"))):
        k = f.maker(f"poster{i}")
        l, t, r, b = signs.place(name)
        w, h, z = .44, .60, .012
        with k.placed(at, FACE[face]):
            with k.placed((0, 0, 0), turn=rot_z(k.r.uniform(-4, 4))):
                k.face([(-w / 2, -h / 2, z), (w / 2, -h / 2, z), (w / 2, h / 2, z), (-w / 2, h / 2, z)], "signs", uv=np.array([(l, b), (r, b), (r, t), (l, t)]))
                for x in (-1, 1):
                    k.lathe([(0, 0), (.010, 0), (0, .008)], "iron", (x * w * .42, h * .44, z), 7, rot_x(90))


def dressing(f):
    k = f.maker("grass")
    for axis, sign, at, a, b, foot, top, _ in f.surface.runs(lambda c: c[7].split(":")[0] in ("clapboard", "barnwood", "redrock")):
        mid = np.zeros(3)
        mid[axis], mid[2 - axis], mid[1] = at + sign * .2, (a + b) / 2, foot + .4
        if top - foot < .4 or b - a < .6 or abs(foot) > .1 or f.room_at(mid) or not f._on_floor(axis, sign, at, (a + b) / 2, foot):
            continue
        for u in np.arange(a + .2, b - .2, 1.0):
            if k.r.random() < .5:
                p = np.zeros(3)
                p[axis], p[2 - axis], p[1] = at + sign * .12, u + k.r.uniform(-.3, .3), foot
                P.grass(k, p, k.r.integers(3, 6), .10, .22)
    k = f.maker("washing")
    P.washing(k, (5.4, 5.3, -6.2), (3.2, 5.2, -13.4), cloths=4)
    P.washing(k, (-16.2, 5.0, 5.2), (-16.2, 5.0, 8.8), cloths=3)
    for i, (at, w, d, base) in enumerate((((-22.6, UP, 1.2), 1.4, 2.2, "velvet"), ((7.6, UP, 0), 1.9, 1.5, "plush"), ((8.9, FL, 1.4), 2.4, 1.4, "velvet"), ((-2.4, UP, -11.4), 2.0, 1.3, "velvet"), ((-8.6, FL, 15.4), 2.4, 1.3, "velvet"))):
        rug(f.maker(f"rug{i}"), at, w, d, base)
    # A flag on the bank, and strings of small flags over the street for the day of the great game.
    k = f.maker("bunting")
    from house import bunting
    for a, b, n in (((-14.0, 4.2, 4.6), (-7.6, 4.0, 4.4), 14), ((-7.0, 4.5, 14.0), (3.8, 4.35, 4.6), 22), ((8.0, 4.6, 14.0), (8.0, 4.4, 3.0), 22)):
        bunting(k, a, b, .5, n)


# ---------------------------------------------------------------- beyond the fence


def beyond(f):
    """Mesas in the evening sun, tall cacti, and the last houses of the town."""
    k = f.maker("desert")
    q = k.r
    far, near = 420, 26
    for x0, x1, z0, z1 in ((-far, W - .5, -far, far), (E + .5, far, -far, far), (W - .5, E + .5, -far, N - .5), (W - .5, E + .5, S + .5, far)):
        k.quad((x0, -.02, z1), (x1, -.02, z1), (x1, -.02, z0), (x0, -.02, z0), "far:desert")
    for i in range(17):                                                  # Mesas all round, some near and some far.
        a = TAU * i / 17 + q.uniform(-.08, .08)
        r = q.uniform(170, 330)
        mesa(k, math.cos(a) * r, math.sin(a) * r, q.uniform(44, 120), q.uniform(36, 60), r * q.uniform(.13, .24), i)
    for i in range(70):
        a, r = q.uniform(0, TAU), q.uniform(38, 130)
        x, z = math.cos(a) * r, math.sin(a) * r
        if i % 3 == 0:
            cactus(k, x, 0, z, q.uniform(3.2, 6.5))
        else:
            e = q.uniform(.6, 1.6)
            k.lathe([(e, 0), (e * 1.1, e * .35), (e * .8, e * .8), (e * .35, e * 1.05), (0, e * 1.1)], "far:brush", (x, 0, z), 8, wobble=.12)
    for i in range(26):
        a, r = q.uniform(0, TAU), q.uniform(34, 90)
        e = q.uniform(.8, 3.0)
        rock(k, (math.cos(a) * r, e * .3, math.sin(a) * r), np.array((e, e * .6, e * .8)), "redrock")
    for x, z, w, d, h, wall in ((-33, -8, 8, 9, 5.6, "clapboard:sage"), (-34, 6, 9, 8, 6.4, "clapboard:rose"), (-32.5, 20, 7, 8, 5, "barnwood:grey"), (34, -12, 9, 8, 5.2, "barnwood:log"), (35, 16, 8, 9, 6, "clapboard:cream"), (2, 30, 10, 8, 5.8, "clapboard:sky"),
                                 (-14, 31, 8, 8, 6.4, "barnwood:red"), (15, 31, 9, 8, 5.2, "clapboard:plum"), (-12, -33, 9, 8, 5.4, "clapboard:ochre"), (8, -34, 8, 8, 6.2, "barnwood:grey")):
        far_house(f, x, z, w, d, h, wall)
    for x, z in ((-6, -28), (1, -29.5), (6, -27.5), (12, -28.5), (17, -28), (-1.5, -33), (29, -20), (30.5, -5), (-29.5, -20), (22, 28)):
        k = f.maker(f"tree{x}")
        with k.placed((x, 0, z)):
            k.tube([(0, -.3, 0), (0, 3, 0)], .28, "bark", 9)
        with k.placed((x, 1.4, z)):
            pine_tree(k, q.uniform(4.2, 5.6), q.uniform(7, 10.5), 5, None)


def mesa(k, x, z, w, d, high, seed):
    """A table of rock: a skirt of rubble, then steep walls broken by ledges. Every layer has the same outline, a little smaller."""
    r, base = np.random.default_rng(seed + 90), 0
    n = 44
    a = np.linspace(0, TAU, n + 1)
    turn = r.uniform(0, math.pi)
    outline = 1 + sum(r.uniform(.03, .10) / i ** .5 * np.sin(i * a + r.uniform(0, TAU)) for i in (2, 3, 5, 7, 11))
    square = 1 / np.maximum(np.abs(np.cos(a)), np.abs(np.sin(a))) ** .6

    def ring(e, y, rough=0.0):
        j = r.uniform(-rough, rough, n)
        q = e * outline * square * (1 + np.append(j, j[0]))
        u, v = w / 2 * q * np.cos(a), -d / 2 * q * np.sin(a)
        return np.stack([x + u * math.cos(turn) - v * math.sin(turn), 0 * a + y, z + u * math.sin(turn) + v * math.cos(turn)], 1)
    layers = [(.34, 1.42, 1.06, "far:cliff light"), (.30, 1.0, .985, "far:cliff"), (.07, .97, .955, "far:cliff light"), (.20, .93, .915, "far:cliff"), (.09, .90, .87, "far:cliff light")]
    last = None
    for share, foot, head, mat in layers:
        lo, hi = ring(foot, base, .02), ring(head, base + high * share, .012)
        if last is not None:
            k.grid([last, lo], "far:cliff light", np.zeros((2, n + 1, 2)), closed_u=True)
        k.grid([lo, hi], mat, np.zeros((2, n + 1, 2)), closed_u=True, sharp=True)
        base, last = base + high * share, hi
    k.grid([last, ring(0, base)], "far:cliff light", np.zeros((2, n + 1, 2)), closed_u=True)


def cactus(k, x, y, z, h):
    r, up, q = h * .07, k.r.uniform(.30, .5), k.r.uniform(.25, .4)
    turn = k.r.uniform(0, 180)
    with k.placed((x, y, z), turn):
        top = lambda a, b, c, long: k.lathe([(c, 0), (c, long - c), (c * .8, long - c * .4), (c * .4, long - .05 * c), (0, long)], "far:cactus", (a, b, 0), 10)
        top(0, 0, r, h)
        for s, a, b in ((-1, up, q), (1, up + .14, q * .75)):
            px = s * h * .19
            k.tube([(0, h * a, 0), (px * .8, h * a, 0), (px, h * (a + .04), 0), (px, h * (a + .12), 0)], r * .72, "far:cactus", 9)
            top(px, h * (a + .10), r * .72, h * b)


def far_house(f, x, z, w, d, h, wall):
    """A house of the town that nobody gets to: boards, a roof and lit windows on the side of the map."""
    k = f.maker(f"far house{x}{z}")
    yaw = (90 if x < W else 270) if abs(x) > 27 else (180 if z > 0 else 0)
    a, b = (d, w) if yaw in (90, 270) else (w, d)
    with k.placed((x, 0, z), yaw):
        size = metres(wall)
        for turn, u, v in ((0, a, b), (90, b, a), (270, b, a)):
            with k.placed(yaw=turn):
                c = np.array([(-u / 2, 0, v / 2), (u / 2, 0, v / 2), (u / 2, h, v / 2), (-u / 2, h, v / 2)])
                k.face(c, wall, uv=np.stack([c[:, 0] / size, 1 - c[:, 1] / size], 1))
        for i in range(max(2, round(a / 2.6))):
            n = max(2, round(a / 2.6))
            u = -a / 2 + a / n * (i + .5)
            for y in (1.1, 3.6) if h > 5.5 else (max(1.1, h - 2.2),):
                with k.placed((u, y, b / 2)):
                    k.quad((-.42, 0, .015), (.42, 0, .015), (.42, 1.2, .015), (-.42, 1.2, .015), "glow" if (i + int(y) + int(x)) % 3 == 0 else "pane")
                    for s in (-1, 1):
                        k.block((.10, 1.32, .05), (s * .46, .6, .02), "white", .008, skip="-z", grain="y")
                    for t in (0, .6, 1.2):
                        k.block((1.0, .08 if t != .6 else .04, .06), (0, t, .02), "white", .008, skip="-z", grain="x")
        for s in (-1, 1):
            k.block((.16, h, .16), (s * a / 2, h / 2, b / 2), "white", .01, grain="y")
        rise = 1.9
        for s in (-1, 1):
            c = np.array([(-a / 2 - .3, h - .05, s * (b / 2 + .35)), (a / 2 + .3, h - .05, s * (b / 2 + .35)), (a / 2 + .3, h + rise, 0), (-a / 2 - .3, h + rise, 0)])
            k.face(c, "barnwood:shingle", uv=np.stack([c[:, 0] / 4, np.array([.6, .6, 0, 0])], 1), normal=(0, 1, s * .4))
        for s in (-1, 1):
            c = np.array([(s * a / 2, h - .05, b / 2), (s * a / 2, h - .05, -b / 2), (s * a / 2, h + rise - .1, 0)])
            k.face(c, wall, uv=np.stack([c[:, 2] / size, 1 - c[:, 1] / size], 1), normal=(s, 0, 0))
