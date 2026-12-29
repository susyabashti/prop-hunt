"""What is built into the finished rats' kitchen: the fridge, the cupboards and the sink, the cooker and the larder."""
import math

import numpy as np

from kitchen import COOKER, FRIDGE, HOB, LARDER, SHELF, TABLE, WORK
from mesh import rot_x, rot_y, rot_z
from scullery_kit import (OUT, bottle, cloth, crumbs, curve, drift, frame, icicle, knob, loop, moulding, printed, raised, scattered, screw, sheet, wall_drift, wrap)
from scipy.spatial.transform import Rotation


def build(f):
    parts = {}
    for s in [*f.solids, *f.layout.drawn]:
        parts.setdefault(s.get("part"), []).append(s)
    fridge(f, parts)
    cupboards(f, parts)
    worktop(f, parts)
    cooker(f, parts)
    larder(f, parts)


def on(k, s):
    """The place of a solid, with its foot in the origin and turned as it is."""
    return k.placed(s["at"], turn=Rotation.from_quat(s["turn"]).as_matrix())


# ---------------------------------------------------------------- the fridge

def fridge(f, parts):
    k = f.maker("fridge")
    x0, z0, x1, z1 = FRIDGE
    a, b, back = x0 + .6, x1 - .6, z0 + .6
    m = (x0 + x1) / 2
    # Its front: a rubber edge round both openings, a grille at the foot and rounded steel corners.
    with k.placed((m, 0, z1)):
        for y0, y1 in ((1.4, 12.2), (12.8, 16.4)):
            w = (x1 - x0) / 2 - .6
            pts = [(-w - .16, y0 - .16), (w + .16, y0 - .16), (w + .16, y1 + .16), (-w - .16, y1 + .16)]
            for p, q in zip(pts, pts[1:] + pts[:1]):
                k.tube([(*p, .02), (*q, .02)], .09, "enamel:grey", 8)
        for i in range(17):
            k.block((.30, .62, .10), (-3.8 + i * .475, .62, .03), "enamel:night", .02, turn=rot_x(18), skip="-z")
        k.block((8.5, .16, .16), (0, 1.12, .06), "inox", .04, skip="-z")
        k.block((8.5, .16, .16), (0, .16, .06), "inox", .04, skip="-z")
    for z in (z1 - .5, z0 + .6):         # Feet, half worn away.
        k.lathe([(.34, 0), (.34, .10), (.2, .14)], "enamel:night", (x1 + .02, 0, z), 14)
    for y in (4.4, 8.4, 12.5):           # Seams on its side.
        k.block((.05, .06, 8.4), (x1 + .005, y, (z0 + z1) / 2), "inox:dark", .015, skip="-x")
    k.block((8.7, .16, 8.7), (m, 17.0, (z0 + z1) / 2), "inox", .06, skip="-y")
    # The ways out: bitten edges with frost creeping round them.
    for (y0, y1), (c0, c1) in (((WORK, 11.3), (-17.2, -15.7)), ((12.8, 15.0), (-14.4, -12.9))):
        for c in (c0, c1):
            for y in np.arange(y0 + .1, y1, .26):
                k.block((.70, k.r.uniform(.2, .34), .09), (x1 - .3, y, c + (.02 if c == c0 else -.02)), "frost:snow", .035, turn=rot_x(k.r.uniform(-14, 14)), wonk=.12)
        for c in np.arange(c0 + .1, c1, .24):
            icicle(k, (x1 + .02, y1 + .02, c), k.r.uniform(.12, .5), .075)
            icicle(k, (x1 - .62, y1 + .02, c), k.r.uniform(.2, .6), .075)
    # Its lining: pressed panels, runners for the shelves and frost in every corner.
    for y0, y1 in ((1.4, 12.2), (12.8, 16.4)):
        for wall, (u0, u1), place in (("left", (z0 + .6, z1), lambda u, y: ((a, y, u), 90)), ("right", (z0 + .6, z1), lambda u, y: ((b, y, u), 270)), ("back", (a, b), lambda u, y: ((u, y, back), 0))):
            n, rows = (4, 6) if y1 < 12.5 else (4, 2)
            for i in range(n):
                for j in range(rows):
                    w, h = (u1 - u0) / n, (y1 - y0) / rows
                    u, y = u0 + (i + .5) * w, y0 + (j + .5) * h
                    if wall == "right" and any(c0 - .5 < u < c1 + .5 and q0 - .9 < y < q1 + .9 for (q0, q1), (c0, c1) in (((WORK, 11.3), (-17.2, -15.7)), ((12.8, 15.0), (-14.4, -12.9)))):
                        continue
                    at, yaw = place(u, y)
                    with k.placed(at, yaw):
                        k.block((w - .22, h - .22, .10), (0, 0, .0), "frost", .045, skip="-z", grain="x")
    for y in (3.3, 5.0, 6.9, WORK - .16, 10.6):
        for x in (a + .06, b - .06):
            z = -15.6 if x == b - .06 and WORK < y < 11.3 else -17.3        # One rib ends before the way out to the worktop.
            k.block((.16, .14, -9.9 - z), (x, y - .08, (z - 9.9) / 2), "enamel:ice", .05, grain="z")
    for x, z, w, d, y, h in ((a, back, 2.2, 1.6, 1.4, .3), (b - 2.4, back, 2.4, 1.2, 1.4, .24), (a, -11.2, 1.6, 1.6, 1.4, .16), (a, back, 3.0, 1.8, 12.8, .7), (b - 2.2, back, 2.2, 1.5, 12.8, .6), (b - 1.3, -11.6, 1.3, 1.9, 12.8, .4), (-17.4, -10.7, 2.4, 1.1, 12.8, .22)):
        drift(k, x, z, x + w, z + d, y, h, seed=x + z)
    for u, y, w, h, deep, yaw, at in ((0, 0, 3.4, 2.4, .30, 0, (-17.2, 14.2, back)), (0, 0, 2.8, 2.0, .24, 0, (-13.6, 14.6, back)), (0, 0, 3.6, 2.2, .26, 90, (a, 14.3, -13.6)), (0, 0, 2.8, 3.0, .2, 90, (a, 9.6, -16)),
                                      (0, 0, 3.2, 2.6, .18, 0, (-13.8, 9.8, back)), (0, 0, 2.6, 2.6, .18, 270, (b, 5.6, -16.2)), (0, 0, 3.0, 2.0, .16, 0, (-17.4, 5.6, back))):
        with k.placed(at, yaw):
            wall_drift(k, w, h, deep, seed=at[0] + at[1])
    for x in np.arange(a + .2, b, .30):  # Icicles under the freezer and along its door.
        if not (a < x < a + 1.7):
            icicle(k, (x + k.r.uniform(-.1, .1), 12.22, k.r.uniform(-17.2, -10.2)), k.r.uniform(.2, .9), k.r.uniform(.06, .12))
        icicle(k, (x, 12.24, z1 - .15), k.r.uniform(.25, 1.0), k.r.uniform(.07, .12))
        icicle(k, (x, 16.44, z1 - .15), k.r.uniform(.2, .8), k.r.uniform(.06, .11))
    for s in parts["icicles"]:
        (w, h, d), (x, y, z) = s["size"], s["at"]
        for u in np.arange(-w / 2 + .1, w / 2, .23):
            long = h * k.r.uniform(.25, 1.25) * (.6 + .4 * math.sin(u * 2.7) ** 2)
            icicle(k, (x + u, y + h + .06, z + k.r.uniform(-.04, .04)), long, .05 + long * .07)
    crumbs(k, scattered(k, a, back, b, z1, 1.4, 60), k.r.uniform(.05, .16, 60), "frost:snow")
    crumbs(k, scattered(k, a, back, b, z1, 12.8, 80), k.r.uniform(.06, .24, 80), "frost:snow", 2)
    racks(f.maker("racks"), parts["rack"])
    for s in parts["fridge door"] + parts["freezer door"]:
        with on(k, s):
            fridge_door(k, *s["size"], s["part"] == "fridge door")


def racks(k, pieces):
    """Shelves of bent wire, which one can see through."""
    for s in pieces:
        (w, h, d), (x, y, z) = s["size"], s["at"]
        n = max(2, round(w / .33))
        for i in range(n):
            u = x - w / 2 + (i + .5) * w / n
            k.tube([(u, y + h - .05, z - d / 2), (u, y + h - .05, z + d / 2)], .05, "inox", 6)
        for v in np.linspace(z - d / 2 + .06, z + d / 2 - .06, max(2, round(d / 1.7) + 1)):
            k.tube([(x - w / 2, y + .05, v), (x + w / 2, y + .05, v)], .07, "inox", 8)
        for u in (x - w / 2 + .05, x + w / 2 - .05):
            k.tube([(u, y + .06, z - d / 2), (u, y + .06, z + d / 2)], .06, "inox", 6)


def fridge_door(k, w, h, d, tall):
    """A door 86 centimetres wide. Its steel side faces +Z, its hinge is at -X."""
    k.block((w, h, .34), (0, h / 2, d / 2 - .17), "inox", .14, grain="x")
    for s in (-1, 1):
        k.block((.62, h - .072, d - .268), (s * (w / 2 - .33), h / 2, -.14), "enamel:ice", .08, grain="y", skip="+z")
        k.block((w - .1, .62, d - .26), (0, h / 2 + s * (h / 2 - .34), -.14), "enamel:ice", .08, grain="x", skip="+z")
    q = .12
    pts = [(-w / 2 + q, q), (w / 2 - q, q), (w / 2 - q, h - q), (-w / 2 + q, h - q)]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        k.tube([(*a, -d / 2 + .02), (*b, -d / 2 + .02)], .10, "enamel:grey", 8)
    # The handle, the badge and what is held on by magnets.
    x = w / 2 - .8
    y0, y1 = (6.4, h - .9) if tall else (.7, h - .7)
    k.tube(loop([(x, y0, d / 2), (x, y0 + .1, d / 2 + .42), (x, y0 + .6, d / 2 + .55), (x, (y0 + y1) / 2, d / 2 + .56), (x, y1 - .6, d / 2 + .55), (x, y1 - .1, d / 2 + .42), (x, y1, d / 2)], 5), .19, "inox", 14)
    for y in (y0, y1):
        k.lathe([(.36, 0), (.36, .06), (.28, .12), (.18, .13)], "inox", (x, y, d / 2), 16, OUT)
    if tall:
        printed(k, "badge", (-w / 2 + .7, h - 1.5, d / 2 + .03), (-w / 2 + 3.3, h - 1.5, d / 2 + .03), (-w / 2 + 3.3, h - .75, d / 2 + .03), (-w / 2 + .7, h - .75, d / 2 + .03))
        frame(k, -w / 2 + .64, h - 1.56, -w / 2 + 3.36, h - .69, .09, .06, "inox:brass", .02, d / 2)
        for name, px, py, a, b, tilt, pin in (("note_shop", -1.5, 7.0, 2.0, 3.0, -5, "enamel:red"), ("card", 1.0, 5.2, 2.4, 1.8, 6, "enamel:sun"), ("gingham", -2.3, 3.7, 1.4, 1.4, 11, "enamel:sky")):
            sheet(k, name, a, b, (px, py, d / 2 + .02), .18, tilt=tilt)
            k.lathe([(.18, 0), (.19, .06), (.13, .12), (0, .13)], pin, (px, py + b * .40, d / 2 + .02), 16, OUT)
    # Inside, seen from -Z.
    with k.placed((0, 0, d / 2 - .34), 180):
        n, rows = 4, (6 if tall else 2)
        W, H = w - 1.2, h - 1.2
        k.quad((-W / 2, .55, .0), (W / 2, .55, .0), (W / 2, h - .55, .0), (-W / 2, h - .55, .0), "frost")
        for i in range(n):
            for j in range(rows):
                k.block((W / n - .16, H / rows - .16, .08), (-W / 2 + (i + .5) * W / n, .6 + (j + .5) * H / rows, .02), "frost", .035, skip="-z", grain="x")
        if tall:
            shelves = ((.62, 3.0), (4.1, 2.4), (7.3, 2.7))
            for y, _ in shelves:
                k.block((W, .16, .56), (0, y + .04, .28), "enamel:ice", .05, skip="-x+x")
                for r in (.55, .95):
                    k.tube([(-W / 2, y + r, .53), (W / 2, y + r, .53)], .06, "inox", 8)
                for u in np.linspace(-W / 2 + .3, W / 2 - .3, 6):
                    k.tube([(u, y + .1, .53), (u, y + .95, .53)], .035, "inox", 6)
            stock = (("enamel:cream", "enamel:red", 2.4), ("enamel:sun", "enamel:leaf", 2.0), ("enamel:leaf", "enamel:cream", 2.6), ("enamel:chilli", "enamel:cream", 2.0), ("enamel:cream", "enamel:blue", 2.3))
            for j, (y, _) in enumerate(shelves):
                for i in range(5):
                    if (i, j) in ((1, 1), (4, 2), (3, 0)):
                        continue
                    mat, cap, tall_ = stock[(i * 2 + j * 3) % 5]
                    with k.placed((-W / 2 + .85 + i * 1.42, y + .12, .27), k.r.uniform(-8, 8), scale=(1, 1, .5)):
                        bottle(k, tall_, .50, mat, cap)
                        wrap(k, "gingham", .51, tall_ * .18, tall_ * .46, sides=20)
        else:
            k.block((W, .16, .5), (0, .62, .25), "enamel:ice", .05, skip="-x+x")
            k.tube([(-W / 2, 1.2, .48), (W / 2, 1.2, .48)], .06, "inox", 8)
            for i, (mat, a, b) in enumerate((("enamel:sky", 1.6, 1.0), ("enamel:cream", 1.3, 1.3), ("enamel:chilli", 1.5, .9))):
                k.block((a, b, .34), (-2.2 + i * 2.0, .72 + b / 2, .24), mat, .05, turn=rot_z((-4, 0, 6)[i]))
            for i in range(24):
                icicle(k, (-W / 2 + .2 + i * W / 24, h - .62, .2), k.r.uniform(.1, .6), .06)


# ---------------------------------------------------------------- the cupboards and the worktop

def cupboards(f, parts):
    k = f.maker("cupboards")
    front, m = -11.4, "oakwood"
    with k.placed((0, 0, front)):
        for x0, y0, x1, y1, stile, handle in ((-6.9, 1.32, -4.42, 5.9, .42, (-6.55, 5.2)), (-4.05, 1.32, -.08, 4.62, .5, (-.5, 4.15)), (.0, 1.32, 4.25, 4.62, .5, (.42, 4.15)), (7.9, 1.32, 9.5, 4.62, .32, (8.12, 4.1)),
                                              (-11.3, 6.22, -8.0, 8.4, .34, (-9.65, 7.3)), (-7.9, 6.22, -4.42, 8.4, .34, (-6.15, 7.3)), (1.1, 4.86, 5.25, 8.4, .5, (3.2, 6.6)), (5.35, 4.86, 9.5, 8.4, .5, (7.4, 6.6))):
            raised(k, x0, y0, x1, y1, m, stile, .20, grain="x" if x1 - x0 > y1 - y0 else "y")
            knob(k, *handle, .20, .27)
        for x, y0, y1 in ((-4.23, 1.2, 8.5), (-3.62, 5.0, 8.4)):
            k.block((.30 if x < -4 else .58, y1 - y0, .13), (x, (y0 + y1) / 2, .06), m, .035, grain="y", skip="-z")
        k.block((4.4, .36, .13), (-1.15, 8.24, .06), m, .035, grain="x", skip="-z")
        k.block((21.0, 1.06, .06), (-.9, .56, .02), "enamel:night", .02, grain="x", skip="-z")
        for x0, x1, y0, y1 in ((-10.4, -7.0, 1.2, 6.0), (4.4, 7.8, 1.2, 4.6), (-3.3, 1.0, 5.0, 8.0)):   # Worn edges round what stands open.
            frame(k, x0 - .16, y0 - .13, x1 + .16, y1 + .16, .16, .08, m, .03)
    k.block((.14, 8.3, 6.4), (9.6, 4.2, -14.7), m, .03, grain="y", skip="-x")
    for s in parts["cupboard door"]:
        (w, h, d) = s["size"]
        with on(k, s):
            both(k, w, h, d, m, lambda side: knob(k, side * (w / 2 - .4), h * .62, d / 2, .27))
    # Inside: rails for the shelf, liners, hinges and a small landslide of crumbs.
    for x in (-10.4, 4.4 + 3.4):
        for y in (1.7, 4.2 if x > 0 else 5.4):
            k.block((.34, .5, .10), (x + (-.25 if x < 0 else .25), y, -11.36), "inox:brass", .02)
    k.block((8.39, .012, 5.5), (4.955, 5.0, -14.8), "weave:sun", .004, skip="-y")  # Two sheets, round the opening over the stair.
    k.block((4.81, .012, 3.79), (-1.645, 5.0, -13.945), "weave:sun", .004, skip="-y")
    k.block((6.4, .012, 5.5), (-7.7, 1.205, -14.8), "weave:sage", .004, skip="-y")
    for x0, x1, y, n in ((-10.9, -4.5, 1.2, 60), (-4.0, 9.1, 1.2, 90), (1.4, 9.1, 5.0, 50)):
        crumbs(k, scattered(k, x0, -17.5, x1, -11.6, y, n), k.r.uniform(.04, .13, n), "crust")
    # The pipe under the sink, with its bend, its nuts and a tap to turn the water off.
    for s in parts["pipe"]:
        (w, h, d), at = s["size"], s["at"]
        with k.placed(at):
            r = w / 2
            k.lathe([(r * .82, 0), (r * .82, h)], "inox", sides=18)
            for y in (.0, 1.5, 3.4, h - .35):
                k.turned([(r, y), (r * 1.04, y + .06), (r * 1.04, y + .28), (r, y + .34), (r * .8, y + .34)], "inox:brass", sharp=(1, 2), sides=8)
            k.tube(loop([(0, 2.4, 0), (-.9, 2.35, -.2), (-1.7, 2.1, -.9), (-1.9, 2.0, -2.0), (-1.9, 2.0, -2.8)], 6), .24, "inox", 12)
            k.tube([(-.36, 2.9, .3), (.36, 2.9, .3)], .06, "enamel:red", 6)
    # A bucket's worth of water marks and a spider's old web are left to the light.


def both(k, w, h, d, mat, handle):
    """The leaf of a door that stands open, panelled on both sides."""
    k.block((w, h, d * .5), (0, h / 2, 0), mat, .03, grain="y")
    for yaw, side in ((0, 1), (180, -1)):
        with k.placed((0, 0, 0), yaw):
            raised(k, -w / 2, 0, w / 2, h, mat, .44, d * .30, d * .22)
            if yaw == 0:
                handle(side)


def worktop(f, parts):
    k = f.maker("worktop")
    # A rounded steel edge along the front, a raised lip at the back, a rim round the sink and grooves that drain into it.
    with k.placed((-11.4, WORK, -11.1)):
        moulding(k, 21.0, [(-.02, -.52), (.06, -.50), (.13, -.42), (.15, -.25), (.13, -.08), (.06, 0), (-.02, .012), (-.2, .004)], "inox")
    k.block((21.0, .16, .14), (-.9, WORK + .02, -17.93), "inox", .05)
    x0, z0, x1, z1 = (-9.6, -16.6, -4.0, -12.6)
    pts = [(x0 - .1, z0 - .1), (x1 + .1, z0 - .1), (x1 + .1, z1 + .1), (x0 - .1, z1 + .1)]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        k.tube([(a[0], WORK, a[1]), (b[0], WORK, b[1])], .11, "inox", 10)
    for i in range(9):
        k.block((3.1, .035, .16), (-2.0, WORK + .012, -16.4 + i * .42), "inox", .016, skip="-y", grain="x")
    # The sink: a steel bowl with a plug on a chain, and what is left of the washing-up.
    k.block((5.6, .1, 4.0), (-6.8, 6.40, -14.6), "inox", .02, skip="-y")
    for s in parts["sink water"]:
        (w, h, d), (x, y, z) = s["size"], s["at"]
        P = [[(x - w / 2 + w * i / 14, y + h + .012 * math.sin(i * 1.3 + j) * math.cos(j * 1.1), z + d / 2 - d * j / 10) for i in range(15)] for j in range(11)]
        k.grid(P, "water", np.zeros((11, 15, 2)))
        for cx, cz, r, n in ((-8.7, -15.8, .9, 46), (-5.0, -16.0, .8, 36), (-9.0, -12.9, .5, 16), (-4.5, -14.9, .5, 14)):
            for _ in range(n):           # Suds.
                a, q = k.r.uniform(0, 6.28), r * math.sqrt(k.r.random())
                b = k.r.uniform(.06, .19) * (1.2 - q / r * .5)
                p = (min(max(cx + q * math.cos(a), -9.45), -4.15), y + h - .01, min(max(cz + q * math.sin(a), -16.45), -12.75))
                k.lathe([(b, 0), (b * .86, b * .5), (b * .5, b * .87), (0, b)], "foam", p, 8)
    with k.placed((-6.8, WORK, -16.72)):
        chain = loop([(-2.2, .05, 0), (-2.2, -.5, .16), (-2.0, -1.6, .20), (-2.3, -2.4, .4)], 8)
        for i, p in enumerate(chain):
            k.lathe([(0, -.05), (.05, 0), (0, .05)], "inox", p, 6)
        k.lathe([(.34, 0), (.38, .1), (.30, .2), (0, .22)], "enamel:night", (-2.3, -2.62, .42), 16)
    tap(k, parts)
    for x, z, r in ((-3.0, -12.2, .34), (1.8, -11.9, .22), (5.4, -16.9, .3)):    # Drops that nobody wiped away.
        for _ in range(7):
            a, q = k.r.uniform(0, 6.28), k.r.uniform(.04, .13)
            k.lathe([(q, 0), (q * .8, q * .25), (0, q * .36)], "ice", (x + r * math.cos(a) * 2, WORK, z + r * math.sin(a) * 2), 9)
    at = scattered(k, -3.5, -17.6, 9.4, -11.4, WORK, 90)
    crumbs(k, at, k.r.uniform(.04, .13, 90), "crust")


def tap(k, parts):
    """An old mixer tap with crossed handles, hot and cold."""
    (w, h, d), at = parts["tap"][0]["size"], parts["tap"][0]["at"]
    spout = parts["spout"][0]
    with k.placed(at):
        k.block((w + .5, .22, d), (0, .11, 0), "inox", .10, skip="-y")
        k.turned([(.42, .2), (.36, .34), (.33, .5), (.33, 1.35), (.40, 1.45), (.40, 1.55), (.30, 1.7)], "inox", sharp=(3, 5), sides=22)
        reach = spout["size"][2] + .45
        top = spout["at"][1] - at[1] + spout["size"][1] * .5
        k.tube(loop([(0, 1.5, 0), (0, top + .2, .04), (0, top + .62, .42), (0, top + .66, 1.1), (0, top + .42, reach - .5), (0, top - .02, reach - .12), (0, top - .52, reach)], 7), .27, "inox", 16)
        k.lathe([(.30, -.12), (.33, -.08), (.33, .16), (.27, .2)], "inox", (0, top - .62, reach), 18)
        k.lathe([(0, 0), (.25, .01)], "inox:dark", (0, top - .74, reach), 16)
        k.lathe([(0, -.28), (.07, -.20), (.05, -.08), (0, .02)], "water", (0, top - .82, reach), 8)
        for s, dot in ((-1, "enamel:red"), (1, "enamel:sky")):
            with k.placed((s * (w / 2 + .05), .2, 0)):
                k.turned([(.22, 0), (.2, .5), (.13, .56), (.13, .78)], "inox", sharp=(1, 2), sides=16)
                for a in (20, 110):
                    c, q = math.cos(math.radians(a)) * .42, math.sin(math.radians(a)) * .42
                    k.tube([(-c, .84, -q), (c, .84, q)], .075, "inox", 8, caps=True)
                    for e in (-1, 1):
                        k.lathe([(0, -.1), (.1, 0), (0, .1)], "inox", (e * c, .84, e * q), 8)
                k.lathe([(.17, .84), (.15, .94), (0, .97)], dot, sides=14)


# ---------------------------------------------------------------- the cooker

def cooker(f, parts):
    k = f.maker("cooker")
    x0, z0, x1, z1 = COOKER
    m = (x0 + x1) / 2
    with k.placed((m, 0, z1)):
        w = x1 - x0
        k.block((w - .04, .9, .06), (0, .46, .01), "enamel:night", .02, skip="-z")
        raised(k, -w / 2 + .16, 1.02, w / 2 - .16, 2.92, "inox", .22, .16, grain="x")
        k.tube(loop([(-2.2, 2.3, .12), (-2.1, 2.34, .42), (-1.7, 2.35, .5), (1.7, 2.35, .5), (2.1, 2.34, .42), (2.2, 2.3, .12)], 4), .11, "inox", 10)
        frame(k, -3.28, 3.24, 3.28, 8.36, .18, .10, "enamel:grey", .05)
        # The panel of knobs.
        k.block((w - .1, 1.0, .2), (0, 8.88, .08), "enamel:night", .06, skip="-z")
        for i, x in enumerate((-3.6, -2.45, -1.3, 1.3, 2.45, 3.6)):
            printed(k, "dial", (x - .5, 8.4, .19), (x + .5, 8.4, .19), (x + .5, 9.36, .19), (x - .5, 9.36, .19))
            with k.placed((x, 8.88, .19), turn=rot_z((0, -70, 0, 0, 35, -140)[i])):
                k.turned([(.34, 0), (.33, .10), (.29, .30), (.26, .33), (0, .34)], "inox", sharp=(2,), sides=20, turn=OUT)
                k.block((.10, .56, .12), (0, 0, .36), "inox", .03, skip="-z")
                k.block((.04, .22, .01), (0, .15, .425), "enamel:red", .002, skip="-z")
        printed(k, "badge_cooker", (-.92, 8.64, .19), (.92, 8.64, .19), (.92, 9.16, .19), (-.92, 9.16, .19))
        k.lathe([(.09, 0), (.07, .05), (0, .06)], "glow:red", (0, 8.52, .18), 10, OUT)
    k.block((8.6, .10, .22), (m, HOB - .02, z1 + .02), "inox", .05, grain="x")
    # Inside the oven: runners for the trays, glowing rods and grease.
    for x, s in ((12.6, 1), (18.8, -1)):
        for y in (4.7, 5.6, 6.5):
            if s < 0 and y < 6:
                k.tube([(x + s * .10, y, -11.8), (x + s * .10, y, -10.1)], .06, "inox:dark", 6)
                k.tube([(x + s * .10, y, -16.7), (x + s * .10, y, -13.8)], .06, "inox:dark", 6)
            else:
                k.tube([(x + s * .10, y, -16.7), (x + s * .10, y, -10.1)], .06, "inox:dark", 6)
    rod = [(13.2, 7.9, -10.6)]
    for i in range(5):
        a, b = (13.2, 18.2) if i % 2 == 0 else (18.2, 13.2)
        z = -10.6 - i * 1.4
        rod += [(a, 7.9, z), (b, 7.9, z)]
    k.tube(_round(rod[1:], .5), .10, "hot", 8)
    for x in (14.4, 17.0):
        k.block((.06, .3, 6.0), (x, 8.05, -13.4), "inox:dark", .01)
    crumbs(k, scattered(k, 12.7, -16.7, 18.7, -5.6, 3.4, 90), k.r.uniform(.05, .18, 90), "soot")
    crumbs(k, scattered(k, 12.7, -16.7, 18.7, -5.6, 3.4, 60), k.r.uniform(.05, .15, 60), "crust")
    for s in parts["oven door"]:         # Folded down, so that its glass is part of the floor.
        (w, h, d) = s["size"]
        with on(k, s):
            k.block((w, h, d), (0, h / 2, 0), "enamel:night", .07, grain="x")
            frame_flat(k, -w / 2 + .7, -d / 2 + .7, w / 2 - .7, d / 2 - .9, h)
            k.block((w - 1.7, .014, d - 1.9), (0, h + .006, -.1), "pane", .004, skip="-y")
            k.tube(loop([(-w / 2 + .5, h * .5, d / 2 - .02), (-w / 2 + .5, h * .5 - .1, d / 2 + .38), (-w / 2 + 1, h * .5 - .1, d / 2 + .42), (w / 2 - 1, h * .5 - .1, d / 2 + .42), (w / 2 - .5, h * .5 - .1, d / 2 + .38), (w / 2 - .5, h * .5, d / 2 - .02)], 4), .13, "inox", 10)
    for s in parts["tin leg"]:
        with on(k, s):
            w, h, d = s["size"]
            k.block((w, h, d), (0, h / 2, 0), "inox:dark", .06, grain="y")
    # Four plates of iron. One is still on.
    for i, s in enumerate(parts["hotplate"]):
        w, h, d = s["size"]
        r = w / 2
        with on(k, s):
            k.turned([(r * 1.02, 0), (r * 1.02, h * .5), (r * .96, h * .7)], "inox", sharp=(1,), sides=36)
            rings = [(r * .96, h * .7), (r * .94, h)]
            for q in np.linspace(.88, .26, 8):
                rings += [(r * q, h), (r * (q - .02), h * .72), (r * (q - .05), h * .72), (r * (q - .07), h)]
            k.turned([*rings, (0, h)], "hotter" if i == 2 else "enamel:iron", sharp=tuple(range(1, len(rings))), sides=36)
    at = scattered(k, 11.6, -17.7, 19.8, -10.1, HOB, 40, lambda x, z: all(math.hypot(x - a, z - b) > 1.45 for a in (13.6, 17.7) for b in (-15.9, -12.0)))
    crumbs(k, at, k.r.uniform(.05, .14, 40), "crust")
    for x, z, a, b in ((15.6, -10.8, .7, .4), (12.2, -14.0, .3, .6), (19.3, -13.8, .3, .8)):   # Something boiled over.
        with k.placed((x, HOB, z), scale=(a, 1, b)):
            k.lathe([(1, 0), (.86, .018), (0, .022)], "sauce", sides=18, wobble=.1)


def frame_flat(k, x0, z0, x1, z1, y):
    for a, b in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
        k.tube([(a[0], y, a[1]), (b[0], y, b[1])], .06, "inox:dark", 6)


def _round(points, r):
    from scullery import _rounded
    return _rounded(points, r)


# ---------------------------------------------------------------- the larder

def larder(f, parts):
    k = f.maker("larder")
    x0, z0, x1, z1 = LARDER
    m = "cherrywood"
    with k.placed((0, 0, z0), 180):      # Its front faces the cooker, so X runs the other way.
        for a, b, c, d, stile, handle in ((14.25, .62, 19.85, 6.95, .62, (14.7, 4.4)), (8.75, 8.24, 14.45, 12.95, .6, (14.0, 9.6)), (17.55, 8.24, 19.85, 12.95, .5, None), (8.75, 14.1, 14.2, 17.8, .6, (13.75, 15.0)),
                                          (14.4, 14.1, 19.85, 17.8, .6, (14.85, 15.0)), (8.75, 18.3, 14.2, 22.4, .6, (13.75, 19.0)), (14.4, 18.3, 19.85, 22.4, .6, (14.85, 19.0))):
            raised(k, -c, b, -a, d, m, stile, .22)
            if handle:
                knob(k, -handle[0], handle[1], .22, .30, "inox:brass")
        for y, h in ((7.1, .9), (13.0, .95), (17.95, .3)):
            k.block((11.3, h, .12), (-14.3, y + h / 2, .06), m, .03, grain="x", skip="-z")
        k.block((11.3, .55, .2), (-14.3, .28, .1), m, .04, grain="x", skip="-z-y")
        with k.placed((-20, 24, 0)):
            moulding(k, 11.4, [(0, -1.5), (.12, -1.5), (.16, -1.36), (.3, -1.2), (.72, -.5), (.8, -.3), (.8, 0)], m)
        for a, b, c, d in ((10.2, .4, 14.0, 7.0), (14.6, 8.2, 17.4, 13.0)):
            frame(k, -c - .16, b - .12, -a + .16, d + .16, .16, .08, m, .03)
    # The side that everybody sees, with the calendar.
    with k.placed((x0, 0, 0), 270):      # X runs towards the south.
        for a, b, c, d in ((6.7, 20.4, 17.9, 22.6), (13.95, .7, 17.9, 6.6), (6.7, .7, 13.75, 6.6)):
            raised(k, a, b, c, d, m, .7, .20)
        for a, c in ((6.62, 6.98), (11.66, 11.98), (17.5, 17.98)):
            k.block((c - a, 9.7, .14), ((a + c) / 2, 13.2 if a < 15 else 11.9, .07), m, .035, grain="y", skip="-z")
        k.block((11.3, .7, .2), (12.3, .34, .10), m, .04, grain="x", skip="-z-y")
        with k.placed((6.6, 24, 0)):
            moulding(k, 11.4, [(0, -1.5), (.12, -1.5), (.16, -1.36), (.3, -1.2), (.72, -.5), (.8, -.3), (.8, 0)], m)
        for a, b, c, d in ((12.0, TABLE, 13.8, 10.2), (15.7, SHELF, 17.3, 16.4)):
            for q in (a, c):
                for y in np.arange(b + .15, d, .3):
                    k.block((.10, k.r.uniform(.2, .34), .12), (q + (-.02 if q == a else .02), y, .03), "oakwood:raw", .03, turn=rot_z(k.r.uniform(-9, 9)), wonk=.1, skip="-z")
            k.block((c - a + .2, .10, .14), ((a + c) / 2, d + .02, .03), "oakwood:raw", .03, turn=rot_z(1.5), skip="-z")
    for s in parts["calendar"]:
        (w, h, d), (x, y, z) = s["size"], s["at"]
        with k.placed((x0, y, z), 270):
            k.block((d, h, .11), (0, h / 2, .06), "cardboard:white", .02, skip="-z")
            sheet(k, "calendar", d, h, (0, h / 2, .125), .55, n=10)
            k.tube([(-d / 2 - .1, h - .16, .10), (d / 2 + .1, h - .16, .10)], .12, "inox", 10, caps=True)
            for i in range(19):
                a = np.linspace(-.6, 3.8, 7)
                k.tube([(-d / 2 + .2 + i * (d - .4) / 18, h - .22 + .16 * math.sin(q), .10 + .16 * math.cos(q)) for q in a], .03, "inox", 5)
            k.tube([(-1.2, h, .06), (0, h + .8, .05), (1.2, h, .06)], .035, "linen", 5)
            k.lathe([(.1, 0), (.1, .16), (.2, .2), (.16, .3), (0, .32)], "inox:brass", (0, h + .78, 0), 12, OUT)
    for s in parts["larder door"]:
        (w, h, d) = s["size"]
        with on(k, s):
            both(k, w, h, d, m, lambda side: None)
            with k.placed((0, 0, 0), 180):
                knob(k, w / 2 - .5, h * .6, d / 2, .28, "inox:brass")
    # Shelves lined with paper whose edge is cut into scallops, crumbs, and a string of onions' worth of dust.
    for y in (TABLE, SHELF):
        n = 26
        for i in range(n):
            u0, u1 = 9.12 + i * 10.86 / n, 9.12 + (i + 1) * 10.86 / n
            if 14.6 < (u0 + u1) / 2 < 17.4 and y == TABLE or y == SHELF:
                a = np.linspace(0, math.pi, 7)
                c = (u0 + u1) / 2
                k.face([((u1 - u0) / 2 * math.cos(q) + c, y - .08 - .24 * math.sin(q), z0 + .47) for q in a[::-1]], "weave:red", normal=(0, 0, -1))
    for y, n in ((.4, 80), (TABLE, 60), (SHELF, 50)):
        crumbs(k, scattered(k, 9.2, 7.2, 19.9, 17.9, y, n), k.r.uniform(.04, .14, n), "crust")
    for x, y, z, yaw, name, a, b in ((11.8, 11.0, 17.97, 180, "poster", 1.9, 2.6), (19.97, 17.0 - .6, 12.4, 270, "note_rules", 1.3, 1.9), (13.4, 5.2, 17.97, 180, "wanted", 1.6, 2.1)):
        with k.placed((x, y, z), yaw):
            sheet(k, name, a, b, (0, 0, .03), .14, tilt=3)
