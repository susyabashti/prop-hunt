"""Surface pictures for the maps, taken straight down on real blocks made of the approved materials.

    python art/maps/finish/sheets.py OUT [sheet ...]

Each sheet becomes three pictures: colour, normal, and occlusion, roughness and metal in one. A sheet repeats
along X without a seam, and along Y too unless it is made of strips. A strip holds one material for long thin
things such as planks and sills, with a narrow band of its worn edge next to it, for bevels.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "props"))

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from kit import bits, build, materials as M, setting, shapes  # noqa: E402
from kit.shapes import V, box, plate, rng  # noqa: E402
from PIL import Image  # noqa: E402

STONE, TRIM = "#b3a48c", "#cbb894"
PAINT = dict(teal="#3f8f88", olive="#7d8a55", blue="#5f86a0", red="#a8543c")
TOYS = dict(sage="#5e7f78", cherry="#c5352b", sun="#e0a63a", cobalt="#2b63c6", leaf="#4c8a4a")
GREY, SILVER, TAR = ("#a08a70", "#93806a"), "#b3a28a", ("#55483f", "#5f5148", "#4b4039")   # The pier's boards and the tavern's.


# ---------------------------------------------------------------- what lies on each sheet


def wave(x, y, w, h, depth=.05):
    """Where a row that starts at height y has wandered to at x, how steeply it runs there, and how wide it is."""
    a = 2 * math.pi * (x / w + y / h)
    return y + depth * math.sin(a), math.degrees(math.atan(depth * 2 * math.pi / w * math.cos(a))), 1 + depth * 2 * math.pi / h * math.cos(a)


def cobbles(w, h):
    """Rounded cobbles in wavy rows, like the approved square."""
    kinds = [M.stone("#b39c7d", .74, chips=.6), M.stone("#a08c74", .72, chips=.7), M.stone("#b8a68c", .76, chips=.6)]
    rows = 14
    places = {}
    for r in range(rows):
        y, cuts = (r + .5) * h / rows, []
        n = 12
        x = rng().uniform(0, .3)
        lengths = np.array([rng().uniform(.8, 1.25) for _ in range(n)])
        for L in lengths / lengths.sum() * w:
            cuts.append((x + L / 2, L))
            x += L
        for cx, L in cuts:
            q = rng()
            key = (q.randrange(4), q.choices(range(3), (5, 3, 2))[0])
            at, tilt, wide = wave(cx, y, w, h)
            places.setdefault(key, []).append(setting.matrix((cx % w, at, -.10 + q.uniform(-.008, .006)),
                                                             (q.uniform(-1.6, 1.6), q.uniform(-1.6, 1.6), tilt + q.uniform(-2.5, 2.5)),
                                                             (L * .96, h / rows * wide * .96, 1)))
    for (_, kind), where in places.items():
        def dome(v):
            e = max(abs(v.x), abs(v.y)) * 2
            return V(v.x, v.y, v.z + (.014 * (1 - e * e) if v.z > 0 else 0))
        b = box(1, 1, .22, kinds[kind], bevel=.09, seg=4, wonk=.14, bend=dome, grain="z")
        for v in b.data.vertices:
            a, c = v.co.x, v.co.y
            v.co.x, v.co.y = a * (1 - .12 * abs(c * 2) ** 3), c * (1 - .12 * abs(a * 2) ** 3)
        setting.stamp([b], where)
    flat(w, h, M.smooth("#6f6250", .95, bump=2.0), -.022)


def flags(w, h):
    """Square clay floor tiles, for roofs that people walk on."""
    n = 8
    kinds = [M.terracotta("#c08a66", dust=.8, rings=0), M.terracotta("#b77b58", dust=.6, rings=0)]
    for i in range(n):
        for j in range(n):
            q = rng()
            box(w / n * .965, h / n * .965, .06, kinds[q.random() < .4], ((i + .5) * w / n, (j + .5) * h / n, -.03 + q.uniform(-.003, .003)),
                (q.uniform(-.5, .5), q.uniform(-.5, .5), q.uniform(-.8, .8)), bevel=.012, seg=3, wonk=.03, grain="z")
    flat(w, h, M.smooth("#8f7c66", .95, bump=1.5), -.012)


def masonry(w, h):
    """Rough courses of field stone, for yards, cellars and the walls above the lane."""
    kinds = [M.stone(STONE, .84, chips=.9, moss=.12), M.stone("#a69579", .84, chips=.9), M.stone("#bfae92", .84, chips=.9)]
    heights = np.array([rng().uniform(.24, .38) for _ in range(12)])
    y = 0
    for H in heights / heights.sum() * h:
        lengths = np.array([rng().uniform(.6, 1.5) for _ in range(7)])
        x = rng().uniform(0, .5)
        for L in lengths / lengths.sum() * w:
            q = rng()
            box(L * .965, H * .94, .24, kinds[q.choices(range(3), (5, 3, 2))[0]], ((x + L / 2) % w, y + H / 2, -.11 + q.uniform(-.012, .012)),
                (q.uniform(-1.5, 1.5), q.uniform(-1.5, 1.5), q.uniform(-1, 1)), bevel=.045, seg=4, wonk=.10, grain="x")
            x += L
        y += H
    flat(w, h, M.smooth("#9c8c76", .95, bump=2.2), -.022)


def brick(w, h):
    kinds = [M.terracotta("#b9785a", dust=.9, rings=0), M.terracotta("#a9664a", dust=.6, rings=0), M.terracotta("#c58a68", dust=.8, rings=0)]
    rows, n = 24, 8
    for r in range(rows):
        for i in range(n):
            q = rng()
            box(w / n * .945, h / rows * .87, .08, kinds[q.randrange(3)], (((i + .5 + (r % 2) * .5) * w / n) % w, (r + .5) * h / rows, -.036 + q.uniform(-.004, .004)),
                (q.uniform(-1, 1), q.uniform(-1, 1), q.uniform(-.6, .6)), bevel=.012, seg=3, wonk=.06, grain="x")
    flat(w, h, M.smooth("#b5a48c", .95, bump=2.0), -.010)


def planks(w, h):
    """Floor boards with staggered ends."""
    n = 10
    wood = [M.timber("#a07a48"), M.timber("#957043")]
    for i in range(n):
        cut = rng().uniform(0, w)
        for k in range(2):
            q = rng()
            box(w / 2 * .996, h / n * .965, .05, wood[q.random() < .5], ((cut + w / 4 + k * w / 2) % w, (i + .5) * h / n, -.025 + q.uniform(-.002, .002)),
                (0, 0, 0), bevel=.007, seg=3, wonk=.02, grain="x")
    flat(w, h, M.smooth("#33261c", .95), -.02)


def boards(w, h):
    """The attic's floor: broad, worn and waxed, nailed down at both ends."""
    wood = [M.oak(c, rough=r, wear=.7) for c, r in (("#98683f", .40), ("#8c5e38", .44), ("#a17046", .42))]
    n = 13
    for i in range(n):
        y, cut, first = (i + .5) * h / n, rng().uniform(0, w), rng().uniform(.42, .58) * w
        for x, length in ((cut, first), (cut + first, w - first)):
            q = rng()
            box(length * .997, h / n * .975, .08, wood[q.randrange(3)], ((x + length / 2) % w, y, -.04 + q.uniform(-.004, .003)), (q.uniform(-.3, .3), 0, 0),
                bevel=.012, wonk=.02, grain="x")
            for end in (x + .07, x + length - .07):
                for side in (-1, 1):
                    shapes.bolt((end % w, y + side * .085, -.001), M.iron(), .011, h=.35, seg=8)
    flat(w, h, M.smooth("#2f211a", .9), -.03)


def paving(w, h):
    """Big dark slabs, a little damp, for cellars and tunnels."""
    kinds = [M.stone(c, .74, chips=.8, wet=.25) for c in ("#8f806c", "#827562", "#998973")]
    heights = np.array([rng().uniform(.48, .80) for _ in range(6)])
    y = 0
    for H in heights / heights.sum() * h:
        lengths = np.array([rng().uniform(.6, 1.2) for _ in range(5)])
        x = rng().uniform(0, .6)
        for L in lengths / lengths.sum() * w:
            q = rng()
            box(L * .975, H * .965, .16, kinds[q.choices(range(3), (5, 3, 2))[0]], ((x + L / 2) % w, y + H / 2, -.08 + q.uniform(-.006, .006)),
                (q.uniform(-.7, .7), q.uniform(-.7, .7), q.uniform(-.6, .6)), bevel=.028, seg=4, wonk=.05, grain="z")
            x += L
        y += H
    flat(w, h, M.smooth("#4f463d", .92, bump=2.2), -.020)


def siding(w, h):
    """The tavern's walls: tarred boards that lie over each other like tiles, so that rain runs off."""
    kinds = [M.timber(c, rough=.62, wear=.9, bump=1.3) for c in TAR]
    n = 20
    for i in range(n):
        cut, first = rng().uniform(0, w), rng().uniform(.40, .60) * w
        for x, length in ((cut, first), (cut + first, w - first)):
            q = rng()
            box(length * .997, h / n * 1.19, .055, kinds[q.randrange(3)], ((x + length / 2) % w, (i + .5) * h / n, -.036), (6, 0, 0), bevel=.012, wonk=.04, grain="x")
            for end in (x + .06, x + length - .06):
                shapes.bolt((end % w, (i + .38) * h / n, -.004), M.iron(tarnish=.9), .010, h=.4, seg=8)
    flat(w, h, M.smooth("#241d19", .9), -.07)


def pier(w, h):
    """The deck of the pier: broad grey boards that sun and salt have split."""
    kinds = [M.timber(c, rough=.79, wear=1.0, bump=1.5) for c in (*GREY, SILVER)]
    n = 14
    for i in range(n):
        y, cut, first = (i + .5) * h / n, rng().uniform(0, w), rng().uniform(.40, .60) * w
        for x, length in ((cut, first), (cut + first, w - first)):
            q = rng()
            box(length * .996, h / n * .94, .085, kinds[q.randrange(3)], ((x + length / 2) % w, y, -.045 + q.uniform(-.010, .006)), (q.uniform(-.8, .8), 0, 0), bevel=.018, wonk=.05, grain="x")
            for end in (x + .08, x + length - .08):
                for side in (-1, 1):
                    shapes.bolt((end % w, y + side * .075, -.002), M.iron(tarnish=.9), .013, h=.4, seg=8)
    flat(w, h, M.smooth("#1f1a17", .95), -.075)


def sand(w, h):
    """Wet sand that the tide has left in ripples, with a few shells and pebbles. `ripples` adds its waves afterwards."""
    flat(w + .2, h + .2, M.smooth("#cfae7d", .80, mottle=1.4, bump=1.6), 0, -.1, -.1)


def ripples(w, h, dots):
    """How high the sand lies, for every dot of its picture. It repeats along both sides."""
    y, x = np.mgrid[0:round(h * dots), 0:round(w * dots)] / dots
    x, y = 2 * math.pi * x / w, 2 * math.pi * (h - y) / h
    bend = 1.5 * np.sin(x + .7) + .9 * np.sin(2 * x + y + 2) + .7 * np.sin(x - 2 * y) + .35 * np.sin(5 * x + 2 * y + 1)
    s = .5 + .5 * np.sin(20 * y + 2 * x + bend)
    strong = .55 + .45 * np.sin(x + 2 * y + .4) * np.sin(2 * x - y + 1.3)
    return .015 * strong * (s ** 1.5 + .12 * np.sin(41 * y - 3 * x + 2 * bend))


def net(w, h):
    """A fishing net, with holes where it has holes."""
    cord = M.fibre("#c8a873", contrast=.8)
    n = 9
    for s in (-1, 1):
        for i in range(-1, 2 * n + 1):
            x = i * w / n
            pts = [(x + s * t * w, t * h, .008 * s * math.sin(t * n * 2 * math.pi)) for t in np.linspace(-.1, 1.1, 61)]
            shapes.tube([(a - (w if s > 0 else 0), b, c) for a, b, c in pts], .0085, cord, seg=6)
    for i in range(2 * n + 1):
        for j in range(2 * n + 1):
            if (i + j) % 2 == 0:
                shapes.ball(.017, cord, (i * w / n / 2, j * h / n / 2, 0), sub=2)


def plaster(w, h):
    """Pale, so that each house can tint it. It runs on past the sides, to keep the edge out of the picture."""
    flat(w + .2, h + .2, M.plaster("#efe3cc", trowel=1.2), 0, -.1, -.1)


STRIPS = {}  # sheet: [(name, bottom, height)] in metres, filled in by `strips`


def strips(sheet, w, rows, edge=.02):
    """Rows of one material each. Every row is a flat face with its worn edge just above it."""
    y, out = 0, []
    for name, mat, height, fills in rows:
        out.append((name, y, height))
        n = max(1, fills)
        for i in range(n):  # A row may hold a few boards that differ in tone, one above the other.
            flat(w, height / n, mat, 0, y + i * height / n, wide=True)
        lying = shapes.cyl(edge * .62, w + 2, mat, (-1, y + height + edge / 2, -edge * .5), (0, 90, 0), seg=20, bevel=0)
        lying["edge"] = 1
        y += height + edge
    STRIPS[sheet] = out


def details(w, h):
    """Everything thin on a house: painted boards, timber, sills, iron and brass."""
    paint = [(k, M.painted(c, chips=.34, wear=1.1), .24, 1) for k, c in PAINT.items()]
    strips("details", w, paint + [("timber", M.timber("#957043"), .24, 1), ("oak", M.oak("#7d4f2c", rough=.6), .24, 1),
                                  ("trim", M.stone(TRIM, .82, chips=.6), .30, 1), ("iron", M.iron(), .05, 1), ("brass", M.brass(tarnish=.6), .04, 1)])


def toys(w, h):
    """The toymaker's paints, the hewn beams of the attic, and the honey-coloured wood of the benches."""
    strips("toys", w, [(k, M.painted(c, chips=.32, wear=1.0), .24, 1) for k, c in TOYS.items()] +
           [("hewn", M.oak("#80522f", rough=.62, wear=1.0, bump=1.5), .34, 1), ("honey", M.oak("#b07543", rough=.42, wear=1.0, bump=1.3), .24, 1)])


def metal(w, h):
    """Broad pieces of metal, for wheels, boilers and vats."""
    strips("metal", w, [("gold", M.brass(tarnish=.95, rough=.32), .62, 1), ("bronze", M.brass("#c98f3a", tarnish=1.0, rough=.38), .40, 1),
                        ("copper", M.copper(), .50, 1), ("black", M.iron(), .34, 1)])


def fabric(w, h):
    strips("fabric", w, [("velvet", M.velvet("#8e2f3a"), .70, 1), ("plush", M.velvet("#1f7a74"), .48, 1), ("felt", M.canvas("#55804a", weave=.5), .48, 1),
                         ("paper", M.paper("#ead7ae"), .24, 1)])


def wharf(w, h):
    """Everything long and thin at the harbor: weathered posts and beams, shingles, white paint, and rope with its strands laid round each other."""
    rough = lambda c, r, b: M.timber(c, rough=r, wear=1.0, bump=b)
    strips("wharf", w, [("grey", rough(GREY[0], .78, 1.5), .30, 1), ("silver", rough(SILVER, .80, 1.5), .24, 1), ("shake", rough("#7f6a55", .85, 1.6), .24, 1), ("tar", rough(TAR[1], .62, 1.3), .24, 1),
                        ("driftwood", rough("#c0a27a", .70, 1.3), .24, 1), ("wet", rough("#5d5145", .55, 1.8), .24, 1), ("white", M.painted("#e6d9bd", chips=.34, wear=1.1), .24, 1),
                        ("rope", M.fibre("#cba56c"), .08, 1)])
    _, y, high = STRIPS["wharf"][-1]
    cord, n = M.fibre("#cba56c"), 31
    for i in range(-5, round(n * 1.3)):                        # Three strands meet again after once round the rope.
        x = i * w / n
        shapes.tube([(x - w / n * .1, y - .003, -.002), (x + 1.5 * w / n, y + high / 2, .002), (x + w / n * 3.1, y + high + .003, -.002)], .0142, cord, seg=10)


def stone(w, h):
    """Smooth carved stone for steps, copings, sills and the fountain."""
    strips("stone", w, [("stone", M.stone("#c2b394", .74, chips=.8), 1.38, 1), ("mossy", M.stone("#b5a688", .74, moss=.6, chips=.8), .56, 1)], .03)


def clay(w, h):
    """The backs of roof tiles: eight tones, side by side."""
    kinds = [M.terracotta("#bf7450", dust=.55, moss=.25), M.terracotta("#c98660", dust=.7), M.terracotta("#b56a48", dust=.5, moss=.4), M.terracotta("#cf9270", dust=.8)]
    for i in range(4):
        for j in range(2):
            flat(w / 4, h / 2, kinds[(i + j * 2) % 4], 0, j * h / 2, i * w / 4, tile=False)


def cloth(w, h):
    """Striped canvas, one colour above the other."""
    for i, (base, stripe) in enumerate((("cream", "#b9473a"), ("cream", "#6f8a5c"), ("cream", "#d49a3a"), ("cream", "#4f7f9c"))):
        flat(w, h / 4, M.canvas(base, stripe=stripe, stripe_width=.2), 0, i * h / 4, wide=True, upright=True)


SPRIGS = {}


def foliage(w, h):
    """Sprays of leaves with holes round them, lit by the game like everything else. Cells of half a metre."""
    green = setting.Foliage()
    q = rng()

    def cell(name, i, j):
        SPRIGS[name] = (i / 4, j / 4, 1 / 4, 1 / 4)
        return (i + .5) * .5, (j + .5) * .5

    def twig(cx, cy, mats, n, length, width, spread=.2, droop=0, blossom=None, stem="#7d5c40"):
        shapes.tube([(cx, cy - .235, -.02), (cx + .01, cy, -.015), (cx, cy + .12, -.02)], .005, M.timber(stem), seg=6)
        for k in range(n):
            t = (k + .5) / n
            side = 1 if k % 2 else -1
            y = cy - .20 + .33 * t
            a = side * (62 - 45 * t) + q.uniform(-14, 14)
            x = cx + side * spread * (1 - .6 * t) * .62 * q.random() ** 1.3
            green.leaf(mats[k % len(mats)], length * q.uniform(.8, 1.15), width, (x, y, q.uniform(-.01, .05)), (q.uniform(-16, 16) - droop, q.uniform(-25, 25), -a), curl=.25)
        for k in range(blossom[1] if blossom else 0):
            x, y = cx + q.gauss(0, .085), cy + q.gauss(.02, .09)
            if abs(x - cx) < .2 and abs(y - cy) < .2:
                blossom[0](x, y)

    olive = [M.leafy("#7f9358", tip="#b9c391", vein=.08), M.leafy("#94a56a", tip="#c9d0a4", vein=.08), M.leafy("#6d8149", tip="#a9b67f", vein=.08)]
    vine = [M.leafy("#6f9440", vein=.10), M.leafy("#7fa348", vein=.10), M.leafy("#5f8436", vein=.10)]
    pine = [M.leafy("#4f7038", tip="#8aa04c", vein=.10), M.leafy("#5e7d3c", tip="#9aac54", vein=.10)]
    herb = [M.leafy("#7f9f42", vein=.10), M.leafy("#6f9440", vein=.10)]
    heart = M.smooth("#f3c14a", .6)

    def petals(colours):
        pet = [M.leafy(c, tip="#ffd9c8", rough=.55, vein=.07) for c in colours]
        return lambda x, y: green.flower((x, y, .07 + q.uniform(0, .03)), (q.uniform(-.3, .3), q.uniform(-.3, .3), 1), .056 * q.uniform(.85, 1.2), pet[q.randrange(len(pet))], heart)

    def bracts(x, y):
        m = [M.leafy(c, tip="#ffb9d2", rough=.6, vein=.05) for c in ("#d83a86", "#e65a9c", "#c42e78")][q.randrange(3)]
        a = q.uniform(0, 360)
        for j in range(3):
            green.leaf(m, .052, .046, (x, y, .08), (30, 0, a + j * 120), curl=.15, fold=.3)

    for i in range(2):
        twig(*cell(f"olive-{i}", i, 0), olive, 48, .10, .027, .27)
        twig(*cell(f"vine-{i}", 2 + i, 0), vine, 22, .105, .085, .20)
        twig(*cell(f"cypress-{i}", i, 1), pine, 90, .10, .035, .22)
        twig(*cell(f"bougainvillea-{i}", 2 + i, 1), vine, 20, .095, .068, .22, blossom=(bracts, 22))
    for i, (name, colours) in enumerate((("geranium-red", ("#d8344a", "#ee6f86")), ("geranium-pink", ("#ee6f86", "#f2a0a6")), ("daisy", ("#f6c445", "#f7e3b2")), ("herb", None))):
        cx, cy = cell(name, i, 2)
        for k in range(95):
            a, r = q.uniform(0, 360), math.sqrt(q.random()) * .15
            green.leaf(herb[k % 2], .085, .06, (cx + r * math.sin(math.radians(a)), cy + r * math.cos(math.radians(a)), q.uniform(-.03, .03) - r * .2), (q.uniform(-20, 20), q.uniform(-20, 20), -a + q.uniform(-70, 70)), curl=.2)
        for k in range(19 if colours else 0):
            a, r = q.uniform(0, 6.28), math.sqrt(q.random()) * .18
            petals(colours)(cx + r * math.cos(a), cy + r * math.sin(a))
    cx, cy = cell("grass", 0, 3)
    for k in range(46):
        x = q.gauss(0, .05)
        green.leaf(herb[k % 2], q.uniform(.18, .38), .022, (cx + x, cy - .23, q.uniform(-.02, .02)), (q.uniform(-10, 10), 0, -x * 190 + q.uniform(-8, 8)), curl=.15)
    cx, cy = cell("ivy", 1, 3)
    for k in range(70):
        a, r = q.uniform(0, 360), math.sqrt(q.random()) * .165
        green.leaf(vine[k % 3], .09, .075, (cx + r * math.sin(math.radians(a)), cy + r * math.cos(math.radians(a)), q.uniform(-.03, .03)), (q.uniform(-15, 15), q.uniform(-15, 15), q.uniform(0, 360)), curl=.2)
    green.write()


SHEETS = {  # name: what lies on it, width and height in metres, pixels, the size its grain is made for, how it repeats
    "cobbles": (cobbles, 4, 4, 2048, 1.0, "both"),
    "flags": (flags, 2.4, 2.4, 1024, 1.0, "both"),
    "masonry": (masonry, 4, 4, 2048, 1.5, "both"),
    "brick": (brick, 2, 2, 1024, 1.0, "both"),
    "planks": (planks, 2.4, 2.4, 1024, 1.5, "both"),
    "boards": (boards, 4, 4, 2048, 1.1, "both"),
    "paving": (paving, 4, 4, 2048, 1.5, "both"),
    "siding": (siding, 4, 4, 2048, 1.3, "both"),
    "pier": (pier, 4, 4, 2048, 1.1, "both"),
    "sand": (sand, 4, 4, 2048, 1.6, "torus"),
    "net": (net, 1, 1, 1024, .5, "holes"),
    "plaster": (plaster, 4, 4, 2048, 2.6, "torus"),
    "details": (details, 2, 2, 2048, 1.0, "blend"),
    "toys": (toys, 2, 2, 2048, 1.0, "blend"),
    "metal": (metal, 2, 2, 2048, 1.0, "blend"),
    "fabric": (fabric, 2, 2, 2048, 1.0, "blend"),
    "wharf": (wharf, 2, 2, 2048, 1.0, "blend"),
    "stone": (stone, 2, 2, 2048, 1.0, "blend"),
    "clay": (clay, 1, 1, 1024, .45, "none"),
    "cloth": (cloth, 2, 2, 1024, 1.0, "blend"),
    "foliage": (foliage, 2, 2, 2048, .5, "cutout"),
}
OVERLAP = .3  # Metres of extra width that a blended sheet fades into its own beginning.


# ---------------------------------------------------------------- taking the pictures


def flat(w, h, mat, z, y=0.0, x=0.0, wide=False, upright=False, tile=True):
    """A flat piece. `wide` runs on past the sheet's right side. The grain runs along X, or along Y if `upright`."""
    more = 1.0 if wide else 0
    ob = plate([(x, y), (x + w + more, y), (x + w + more, y + h), (x, y + h)], .01, mat, (0, 0, z - .005), bevel=0)
    gco = ob.data.attributes["gco"].data
    shift = [rng().uniform(-9, 9) for _ in range(3)]
    for i, v in enumerate(ob.data.vertices):
        c = v.co
        gco[i].vector = (c.x, shift[1], c.y + shift[2]) if upright else (c.y + shift[0], .4, c.x + shift[2])
    ob.data.shade_flat()                                            # Or its normals would bend towards its sides.
    ob["flat"] = 1
    return ob


def onto_torus(ob, w, h):
    """Lay the noise of a flat piece on a torus in four dimensions, where it meets itself at every side."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < .5], context="FACES")
    n = 96
    for axis, size in ((0, w), (1, h)):
        for i in range(1, n):
            co, no = [0, 0, 0], [0, 0, 0]
            co[axis], no[axis] = size * i / n, 1
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
    bm.to_mesh(ob.data)
    bm.free()
    me = ob.data
    extra = me.attributes.new("gcw", "FLOAT", "POINT").data
    gco = me.attributes["gco"].data
    for i, v in enumerate(me.vertices):
        a, b = 2 * math.pi * v.co.x / w, 2 * math.pi * v.co.y / h
        r, s = w / (2 * math.pi), h / (2 * math.pi)
        gco[i].vector = (r * math.cos(a), r * math.sin(a), s * math.cos(b))
        extra[i].value = s * math.sin(b)


def channel(mats, what):
    """Make every material give off one of its own properties, so that a plain picture records it."""
    for m in mats:
        t = m.node_tree
        e = t.nodes.get("EMIT") or t.nodes.new("ShaderNodeEmission")
        e.name = "EMIT"
        for l in list(e.inputs[0].links):
            t.links.remove(l)
        if what == "colour":
            t.links.new(t.nodes["BAKE_COLOR"].outputs[2], e.inputs[0])
        elif what == "orm":
            t.links.new(t.nodes["BAKE_ORM"].outputs[0], e.inputs[0])
        else:
            links = t.nodes["SURFACE"].inputs["Normal"].links
            normal = links[0].from_socket if links else t.nodes.new("ShaderNodeNewGeometry").outputs["Normal"]
            half = t.nodes.new("ShaderNodeVectorMath")
            half.operation = "MULTIPLY_ADD"
            t.links.new(normal, half.inputs[0])
            half.inputs[1].default_value = half.inputs[2].default_value = (.5, .5, .5)
            t.links.new(half.outputs[0], e.inputs[0])
        t.links.new(e.outputs[0], t.nodes["OUT"].inputs[0])


def photograph(scene, w, h, px, samples, alpha=False):
    cam = bpy.data.objects.get("above")
    if not cam:
        cam = bpy.data.objects.new("above", bpy.data.cameras.new("above"))
        scene.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(w, h)
    cam.location = (w / 2, h / 2, 5)
    scene.camera = cam
    r = scene.render
    r.resolution_x, r.resolution_y = round(px * w), round(px * h)
    r.film_transparent = alpha
    r.filter_size = 1.2
    r.image_settings.file_format = "OPEN_EXR"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "16"
    r.filepath = f"/tmp/sheet-{os.getpid()}.exr"
    scene.view_settings.view_transform = "Raw"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(r.filepath)
    im.colorspace_settings.name = "Non-Color"
    a = np.empty(im.size[0] * im.size[1] * 4, "f4")
    im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)[::-1]
    bpy.data.images.remove(im)
    os.remove(r.filepath)
    return a


def save(a, path, srgb=False, quality=92):
    if srgb:
        a = np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype("u1")).save(path, quality=quality, method=5)


def make(name, out, scale=1.0, samples=24):
    lay, w, h, px, size, repeat = SHEETS[name]
    scene = build.reset()
    shapes.begin(name)
    lay(w, h)
    parts = list(shapes._current.parts)
    if repeat == "torus":
        for ob in parts:
            onto_torus(ob, w, h)
    ob = setting.finish_group(name, size, foot=1)
    ob.data.attributes["hgt"].data.foreach_set("value", [1.0] * len(ob.data.vertices))
    mats = [m for m in ob.data.materials if "SURFACE" in m.node_tree.nodes]
    if repeat == "torus":
        for m in mats:
            t = m.node_tree
            w4 = t.nodes.new("ShaderNodeAttribute")
            w4.attribute_name = "gcw"
            for n in list(t.nodes):
                if n.bl_idname == "ShaderNodeTexNoise":
                    n.noise_dimensions = "4D"
                    t.links.new(w4.outputs["Fac"], n.inputs["W"])
    if repeat in ("both", "holes"):  # The same blocks again on every side, so that nothing changes at the seam.
        for dx in (-w, 0, w):
            for dy in (-h, 0, h):
                if dx or dy:
                    c = bpy.data.objects.new("again", ob.data)
                    c.location = (dx, dy, 0)
                    scene.collection.objects.link(c)
    wide = w + (OVERLAP if repeat == "blend" else 0)
    dots = px / w * scale
    pictures = {}
    for what in ("colour", "normal", "orm"):
        channel(mats, what)
        a = photograph(scene, wide, h, dots, samples if what != "normal" else max(4, samples // 2), alpha=repeat in ("cutout", "holes"))
        if repeat == "blend":
            n, extra = round(w * dots), a.shape[1] - round(w * dots)
            t = np.linspace(0, 1, extra)[None, :, None]
            t = t * t * (3 - 2 * t)
            a[:, :extra] = a[:, :extra] * t + a[:, n:n + extra] * (1 - t)
            a = a[:, :n]
        pictures[what] = a
    colour, normal, orm = pictures["colour"], pictures["normal"], pictures["orm"][..., :3]
    os.makedirs(out, exist_ok=True)
    n = normal[..., :3] * 2 - 1
    if name == "plaster":  # Quieter than on a prop, because a wall shows metres of it at once.
        mean = colour[..., :3].mean((0, 1))
        colour[..., :3] = mean + (colour[..., :3] - mean) * .55
    if name == "sand":
        high = ripples(w, h, dots)
        dy, dx = (np.roll(high, -1, i) - np.roll(high, 1, i) for i in (0, 1))
        n[..., :2] += np.stack([-dx, dy], 2) * dots / 2
        low = high / high.max()
        colour[..., :3] *= (.66 + .42 * low)[..., None] * (1, .985, .96)
        orm[..., 1] *= .52 + .55 * low                              # The troughs are still wet.
    if repeat in ("cutout", "holes"):
        alpha = colour[..., 3:]
        clear = np.maximum(alpha, 1e-3)
        rgb = colour[..., :3] / clear
        rgb, n, orm = (spread(x, alpha[..., 0]) for x in (rgb, n / clear, orm / clear))
        n[..., 2] = np.abs(n[..., 2])
        flat_rgb = np.where(rgb <= .0031308, rgb * 12.92, 1.055 * np.maximum(rgb, 1e-9) ** (1 / 2.4) - .055)
        both = np.concatenate([flat_rgb, alpha], 2)
        Image.fromarray((np.clip(both, 0, 1) * 255 + .5).astype("u1")).save(f"{out}/{name}-colour.webp", quality=90, method=5, exact=True)
    else:
        save(colour[..., :3], f"{out}/{name}-colour.webp", srgb=True)
    if name in STRIPS:  # The game's bevels are round already, so their part of the picture is flat.
        for _, y, height in STRIPS[name]:
            a, b = round((h - y - height) * dots), round((h - y - height - .035) * dots)
            n[max(b, 0):a] = (0, 0, 1)
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    save(n * .5 + .5, f"{out}/{name}-normal.webp", quality=93)
    save(orm, f"{out}/{name}-orm.webp", quality=90)
    print(name, "done", flush=True)


def spread(a, alpha, steps=24):
    """Carry colours outwards into the holes, so that small versions of the picture have no dark rims."""
    a, known = a.copy(), alpha > .5
    for _ in range(steps):
        total, count = np.zeros_like(a), np.zeros(known.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k = np.roll(known, (dy, dx), (0, 1))
            total += np.roll(a, (dy, dx), (0, 1)) * k[..., None]
            count += k
        new = ~known & (count > 0)
        a[new] = total[new] / count[new][:, None]
        known |= new
    a[~known] = a[alpha > .5].mean(0)
    return a


if __name__ == "__main__":
    scale = float(os.environ.get("SCALE", 1))
    for sheet in sys.argv[2:] or SHEETS:
        make(sheet, sys.argv[1], scale, int(os.environ.get("SAMPLES", 10)))
