"""Remington 870 with a walnut stock and a grooved fore-end, at true size."""
import math

import numpy as np

from kit import Weapon, lathe, loft, plate, rod, skin
from parts import Ref, block, button, limb, rivet, screw, side_plate, trigger, turned
from roster.ak47_inside import hidden


def r870():
    w = Weapon("remington-870", "Remington 870")
    m = Ref(35, 102.3, .2355, tilt=.0065)
    X, Y = m.x, m.y
    L = X(4190)

    # ---- receiver, milled from one block: round top, flat sides, a bevel along the bottom
    W = 15.9
    tops = [(1405, 97), (1450, 83), (1500, 71), (1560, 59), (1620, 50), (1700, 44), (1780, 41), (2182, 38)]
    lows = [(1405, 256), (1812, 262), (1832, 247), (2100, 247), (2124, 271), (2182, 273)]
    px = lambda x: x / m.mm + m.x0

    def at(table, x):
        q = px(x)
        return Y(float(np.interp(q, [a for a, _ in table], [b for _, b in table])), q)

    def section(x, port=None, back=0.0, inset=0.0):
        top, low, line = at(tops, x) - inset, at(lows, x) + inset, Y(212, px(x))
        H = W - inset
        r = min(12.0, (top - line) * .8)
        side = lambda y: (H if y <= top - r else H * max(0.0, 1 - ((y - top + r) / r) ** 2.2) ** (1 / 2.2), y)
        lo, hi = port or (max(line + 2, -8.0), top - r * .55)
        mid = [(4.0, lo), (4.0, (lo + hi) / 2), (4.0, hi)] if port else [side(lo + (hi - lo) * k) for k in (.25, .5, .75)]
        left = [side(max(line + 2, -8.0) + (top - r * .55 - max(line + 2, -8.0)) * k) for k in (0, .25, .5, .75, 1)]
        base = [(9.0, low), (12.0, low + .8), (H - .7, line - 1.6), (H, line)]
        crown = lambda y0: [side(y0 + (top - y0) * k) for k in (.35, .62, .82, .94, .987)] + [(0.0, top)]
        right = base + [side(lo), *mid, side(hi)] + crown(hi)
        lft = base + left + crown(left[-1][1])[:-1]
        slant = lambda y: back * (top - y) / max(1e-6, top - low)
        return [(x + slant(y), y, z) for z, y in right] + [(x + slant(y), y, -z) for z, y in lft[::-1]]

    p0, p1, e = X(1830), X(2126), .03
    pc, ph = Y(91.5, 1980), 10.2
    rings = [section(X(1405), back=6.0, inset=.9), section(X(1409), back=5.6)]
    rings += [section(X(x)) for x in (1450, 1500, 1560, 1620, 1700, 1780, 1812)] + [section(p0 - e)]
    corner = ((0, 3.0), (.8, 5.6), (2.2, 7.6), (4.5, 9.3), (8.2, ph))
    rings += [section(p0 + d, (pc - q, pc + q)) for d, q in corner]
    rings += [section(p1 - d, (pc - q, pc + q)) for d, q in corner[::-1]]
    rings += [section(p1 + e), section(X(2178)), section(X(2182), inset=.9)]
    w.add("body", skin(rings, 32))
    for s in (1, -1):
        for x, y, r in ((1475, 195, 2.9), (1678, 193, 2.3)):
            w.add("steel", button(X(x), Y(y, x), W, r, s, .35, .3))
            w.mark("ring", s, X(x), Y(y, x), r + .3, depth=.35, width=.5)
            w.mark("dot", s, X(x), Y(y, x), r * .42, depth=.4)
        w.mark("line", s, [(X(1440), Y(224, 1440)), (X(2176), Y(224, 2176))], .5, depth=.12, soft=.4)
    w.mark("text", -1, "FP  MODEL 870", X(1960), Y(120, 1960), 4.2, depth=.24)
    w.mark("text", -1, "12 GA.  2 3/4 IN.", X(1960), Y(156, 1960), 2.8, depth=.2)
    w.mark("text", -1, "No. 041718", X(1560), Y(150, 1560), 2.8, depth=.2)
    w.mark("star", -1, X(1760), Y(136, 1760), 3.6, depth=.22)
    # bolt behind the port
    w.add("bright", lathe([(p0 - 40, 0), (p0 - 40, 10.6, .6), (X(2106), 10.6, .8), (X(2106), 9.0, .4), (X(2118), 9.0, .4), (X(2118), 0)], (0, pc - .4, 0)), group="bolt", inside=True)
    w.add("steel", side_plate(m((2046, 52, .6), (2112, 52, .6), (2112, 68, .8), (2050, 68, .6)), 7.6, 2.4, 1, .5, sink=3), group="bolt", inside=True)
    w.add("dark", button(X(2100), Y(85, 2100), 9.9, 2.0, 1, .75, .2), group="bolt", inside=True)
    w.add("steel", side_plate(m((2098, 82, .3), (2128, 82, .3), (2128, 90, .3), (2098, 90, .3)), 9.4, 1.6, 1, .3), group="bolt", inside=True)
    # shell lifter in the loading port
    w.add("dark", plate(m((1836, 236), (2098, 236), (2098, 250), (1836, 250)), -10.4, 10.4, .2))
    w.add("steel", plate(m((1820, 252, 1), (1930, 246, 6), (2000, 247, 3), (2098, 256, 1), (2100, 268, 2), (1990, 268, 6), (1880, 262, 6), (1820, 262, 1)), -9.6, 9.6, .8), group="lifter")

    # ---- trigger plate and guard
    w.add("dark", plate(m((1440, 246, 1), (1836, 240, 1), (1832, 262, 1.4), (1760, 288, 4), (1700, 272, 3), (1440, 270, 2)), -8.6, 8.6, 1.2))
    bow = m((1430, 262, 2), (1700, 262, 1), (1832, 258, 2), (1812, 270, 4), (1742, 292, 12), (1692, 330, 16), (1628, 364, 18), (1562, 383, 18), (1512, 378, 16), (1466, 358, 12), (1442, 326, 10), (1432, 296, 6))
    hole = m((1470, 300, 6), (1484, 272, 5), (1622, 272, 6), (1642, 296, 8), (1636, 320, 8), (1604, 346, 12), (1560, 362, 12), (1514, 361, 10), (1478, 342, 10))
    w.add("dark", plate(bow, -5.8, 5.8, 1.8, holes=[hole]))
    for s in (1, -1):
        w.add("steel", button(X(1455), Y(278, 1455), 5.8, 4.4, s, 2.2, .7), button(X(1455), Y(278, 1455), 8.0, 1.7, s, .3, .3))
    w.add("steel", trigger(m.curve((1512, 266), (1492, 300), (1486, 330), (1500, 360), n=6), 7.4, 3.2, 3.6, 1.3), group="trigger")

    # ---- barrel, bead, magazine tube, clamp and cap
    w.add("steel", lathe([(X(2150), 0), (X(2150), 11.4, .4), (X(2196), 11.4, .6), (X(2200), 10.5, .4), (X(2700), 10.2), (L - .6, 9.9, .8), (L, 9.3, .3), (L, 9.25), (L, 9.2), (L - 40, 9.2, .2), (L - 40, 0)], (0, 0, 0)), group="barrel")
    w.add("steel", rod(X(4085), X(4102), 10.1, 1.5, 0, .4), group="barrel")
    w.add("accent", lathe([(-2.0, 0), (-2.0, .5), (-1.4, 1.5, 1), (0, 2.1, 1), (1.4, 1.5, 1), (2.0, 0)], (X(4094), 12.4, 0), "x", seg=16), group="barrel")
    ty, tr = -29.6, 12.2
    w.add("steel", rod(X(2150), X(3330), ty, tr, 0, .4))
    w.add("steel", plate(m((3296, 96, 2), (3330, 96, 2), (3330, 154, 1), (3296, 154, 1)), -8.4, 8.4, 2.2), group="barrel")
    w.add("steel", lathe([(X(3300), 12.3), (X(3300), 14.2, .8), (X(3330), 14.2, .8), (X(3330), 12.3), (X(3300), 12.3)], (0, ty, 0)), group="barrel")
    w.add("steel", lathe([(X(3332), 0), (X(3332), 13.6, .4), (X(3341), 13.6, .5), (X(3341), 12.8, .2), (X(3345), 12.8, .2), (X(3345), 14.3, .5), (X(3376), 14.3, 1.4), (X(3392), 10.4, 2.5), (X(3394), 0)], (0, ty, 0), scallop=40, scallop_depth=.35, seg=80), group="cap")
    opened(w, X, pc, ty)
    # ---- fore-end with its action bars; all of it slides
    grooves = [2655 + i * 19.6 for i in range(29)]

    def fore(x, grow=0.0, lift=0.0, cut=0.0):
        half = [(0, -51.6 + lift), (8.5, -51.2 + lift), (15.6, -48.4 + lift), (20.4, -43.4), (22.8, -37), (23.6, -30), (23.4, -22), (21.8, -13.6), (18.6, -6), (15.4, -2.2), (12.6, -1.2), (11.0, -2.0), (9.6, -5.6), (6.0, -9.4), (0, -11.1)]
        pts = []
        for i, (z, y) in enumerate(half):
            if i <= 10:
                n = np.array([z, y + 28.0]); n /= np.linalg.norm(n)
                k = grow - (cut if 3 <= i <= 7 else 0)
                z, y = z + n[0] * k * (z > 0), y + n[1] * k
            pts.append((z, y))
        return [(x, y, z) for z, y in pts] + [(x, y, -z) for z, y in pts[-2:0:-1]]

    cuts = [(2555, -2.6, 1.6, 0), (2558, -1.0, .8, 0), (2566, -.2, .3, 0), (2580, 0, 0, 0), (2640, 0, 0, 0)]
    for g in grooves:
        cuts += [(g - 4.6, 0, 0, 0), (g - 2.4, 0, 0, 1.15), (g + 2.4, 0, 0, 1.15), (g + 4.6, 0, 0, 0)]
    cuts += [(3230, 0, 0, 0), (3270, -.4, .4, 0), (3300, -1.6, 1.4, 0), (3314, -3.0, 2.6, 0), (3320, -5.0, 4.0, 0)]
    w.add("furniture", skin([fore(X(x), g, l, c) for x, g, l, c in cuts], 34), group="pump")
    for s in (1, -1):
        bar = m((2060, 131, .8), (2700, 131, .8), (2700, 159, .8), (2236, 159, .8), (2232, 166, .5), (2060, 166, .5))
        w.add("steel", plate(bar, 10.2, 12.8, .5) if s > 0 else plate(bar, -12.8, -10.2, .5), group="pump")
    w.add("steel", lathe([(X(2560), 13.6, .3), (X(2560), 15.4, .4), (X(2590), 15.4, .4), (X(2590), 13.6, .3)], (0, ty, 0)), group="pump")

    # ---- walnut stock
    prof = [(168, 272, 738, 19.4, 13, 11, -4.4), (300, 262, 692, 20.0, 13, 12, -2), (480, 243, 605, 20.0, 13, 12, 0), (680, 223, 520, 19.6, 13, 12, 0), (820, 209, 462, 18.9, 13, 12, 0), (900, 201, 440, 18.3, 13, 12, 0), (960, 193, 440, 17.7, 12, 12, 0),
            (1010, 190, 452, 17.2, 12, 11, 0), (1070, 197, 471, 17.0, 12, 10, 0), (1112, 201, 486, 16.9, 12, 9, 0), (1134, 203, 478, 16.8, 12, 10, 0), (1152, 201, 438, 16.8, 12, 12, 0), (1176, 193, 393, 16.8, 12, 13, 0), (1212, 178, 350, 16.7, 12, 13, 1),
            (1260, 153, 318, 16.5, 12, 13, 2), (1320, 127, 295, 16.4, 12, 12, 4), (1375, 107, 279, 16.3, 11, 11, 7), (1420, 92, 262, 16.2, 11, 9, 9)]
    w.add("furniture", loft([(X(x), (Y(a, x) + Y(b, x)) / 2, (Y(a, x) - Y(b, x)) / 2, z, rt, rb, t) for x, a, b, z, rt, rb, t in prof], steps=3, cap=(.4, .4)))
    # ventilated rubber pad with its thin spacer
    w.add("dark", plate(m((190, 268, 5), (154, 744, 4), (142, 744, 1), (178, 268, 1)), -19.8, 19.8, 1.0))
    pad = m((181, 270, 3), (145, 750, 4), (70, 780, 14), (38, 764, 10), (40, 590, 120), (62, 400, 120), (84, 300, 20), (106, 280, 12))
    w.add("grip", plate(pad, -20.0, 20.0, 4.5))
    for s in (1, -1):
        for i in range(11):
            y = 318 + i * 37
            xc = float(np.interp(y, [300, 420, 600, 700], [118, 104, 91, 88]))
            for j in (0, 1):
                a, b = xc - 23 + j * 24, xc - 3 + j * 24
                up = (i + j) % 2
                w.mark("panel", s, m((a, y + (28 if up else 0)), (b, y + (28 if up else 0)), ((a + b) / 2, y + (0 if up else 28))), depth=1.8, soft=.12)

    # ---- a shell waiting in the tube; the hand brings it in when loading
    sx = X(2215)
    hull = lathe([(sx + 14, 10.1), (sx + 62, 10.1, .3), (sx + 66, 9.6, 1.2), (sx + 67.5, 7.4, 1.0), (sx + 66.4, 3.6, .6), (sx + 65.6, 0)], (0, ty, 0), scallop=6, scallop_depth=.12, seg=36)
    base = lathe([(sx, 0), (sx, 2.6, .1), (sx + .4, 2.6, .1), (sx + .4, 3.2, .1), (sx, 3.4, .1), (sx, 11.1, .3), (sx + 1.6, 11.1, .4), (sx + 2.0, 10.35, .2), (sx + 15.6, 10.35, .3), (sx + 15.8, 10.1)], (0, ty, 0), seg=36)
    w.add("copper", hull, group="shell")
    w.add("accent", base, group="shell")

    w.opened = dict(barrel=(0, 500, 0), cap=(0, 900, 0), bolt=(0, 1300, 0), pump=(0, -900, 0))
    w.sockets = dict(barrel=(X(3620), 0, 0), cap=(X(3362), ty, 0), grip=(X(1290), Y(240, 1290), 0), support=(X(2930), -28, 0), muzzle=(L, 0, 0), eject=(X(1980), pc, 14), magazine=(X(1960), Y(262, 1960), 0), sight=(X(4094), 14, 0), trigger=(X(1488), Y(322, 1488), 0),
                     shell=(sx + 33, ty, 0), pump=(X(2930), -28, 0))
    return w


def opened(w, X, pc, ty):
    """What one sees once the cap is spun off and the barrel pulled out of the receiver."""
    # the threads at the end of the magazine tube, with the disc that keeps the spring in
    ridges = [(X(3330), 0), (X(3330), 11.0)]
    for i in range(6):
        x = X(3334) + i * 1.9
        ridges += [(x, 11.0, .2), (x + .6, 11.8, .3), (x + 1.3, 11.0, .2)]
    hidden(w, "steel", lathe(ridges + [(X(3384), 10.8, .3), (X(3384), 0)], (0, ty, 0), seg=24, corners=1))
    hidden(w, "dark", lathe([(X(3384), 0), (X(3384), 7.6, .2), (X(3384) + .5, 7.4, .2), (X(3384) + .5, 0)], (0, ty, 0), seg=20, corners=1))
    # the hole in the front of the receiver, where the barrel sits
    hidden(w, "dark", lathe([(X(2182), 0), (X(2182), 11.2), (X(2182) + .25, 11.2), (X(2182) + .25, 0)], (0, 0, 0), seg=28, corners=1))
    # the barrel's extension, which the bolt locks into: open on the side of the port
    for a in (-90, -60, -30, 0):  # none on the port side, none where the action bars run
        stave = block([(X(1975), 10.9), (X(2150), 10.9), (X(2150), 12.6), (X(1975), 12.6)], -3.0, 3.0)
        hidden(w, "steel", turned(stave, a, (0, 0, 0), "x"), group="barrel")
    hidden(w, "dark", lathe([(X(2150) - .3, 0), (X(2150) - .3, 10.4), (X(2150), 10.4), (X(2150), 0)], (0, 0, 0), seg=28, corners=1), group="barrel")  # the chamber
    # the face of the bolt: the hollow for the shell's head, the firing pin and the extractor
    y, face = pc - .4, X(2118)
    hidden(w, "dark", lathe([(face, 0), (face, 7.4), (face + .2, 7.4), (face + .2, 0)], (0, y, 0), seg=24, corners=1), group="bolt")
    hidden(w, "bright", lathe([(face + .2, 0), (face + .2, 1.4), (face + .6, 1.2), (face + .6, 0)], (0, y, 0), seg=10, corners=1), group="bolt")
    hidden(w, "steel", block([(face - 3, y - 2.0), (face + 2.2, y - 2.0), (face + 2.2, y + 2.0), (face - 3, y + 2.0)], 8.6, 10.6), group="bolt")
    # the carriage that joins the bolt to the action bars, and the grooves at the bolt's back end
    hidden(w, "steel", block([(X(1900), y - 12.4), (X(2070), y - 12.4), (X(2070), y - 10.2), (X(1900), y - 10.2)], -12.4, 12.4), group="bolt")
    for x in (X(1815) - 24, X(1815) - 16):
        hidden(w, "dark", lathe([(x, 10.3), (x, 10.75, .1), (x + 2.2, 10.75, .1), (x + 2.2, 10.3)], (0, y, 0), seg=28, corners=1), group="bolt")
    # the holes in the ends of the fore-end, seen once it is off the tube
    for x in (X(2555) - .2, X(3320)):
        hidden(w, "dark", lathe([(x, 0), (x, 12.1), (x + .2, 12.1), (x + .2, 0)], (0, -29.6, 0), seg=24, corners=1), group="pump")
