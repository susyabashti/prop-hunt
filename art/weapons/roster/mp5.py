"""MP5 with the sliding stock and slim handguard, at true size."""
import math

import numpy as np

from kit import Weapon, band, lathe, plate, rod, skin, tube
from parts import Ref, across, button, cartridge, column, limb, rivet, screw, side_plate, trigger, turned
from roster import mp5_inside as inside
from roster.ak47_inside import hidden


def mp5():
    w = Weapon("mp5", "MP5")
    m = Ref(135, 392, .2545)
    X, Y = m.x, m.y
    L = X(2885)

    # ---- receiver: one pressed sheet, folded into a tube on top and two rails at the sides
    TOP, R = 40.7, 14.0
    CY = TOP - R

    def wall(y):
        """How far out the side of the receiver is at height y, above its middle."""
        if y >= 28:
            return math.sqrt(max(0.0, R * R - (y - CY) ** 2))
        return float(np.interp(y, [12, 24.6, 26.4, 28], [15.7, 15.5, 14.3, 13.93]))

    slim = [(14.6, -12.4), (16.6, -11.6), (16.7, -1.6), (15.9, -.6), (12.4, -.4), (12.4, 10.3), (15.2, 10.7), (15.7, 11.6)]
    wide = [(8.5, -18.4), (13.2, -16.9), (16.6, -12.6), (17.3, -5), (17.4, -1), (17.4, 5.5), (17.0, 9.6), (16.6, 11.6)]
    arc = [math.radians(a) for a in (24, 38, 52, 66, 80, 90)]

    def section(x, k=0.0, port=None, dent=0.0):
        """Outline at x. k goes from the grooved middle (0) to the full front (1); port is (low, high)."""
        low = [((1 - k) * a[0] + k * b[0], (1 - k) * a[1] + k * b[1]) for a, b in zip(slim, wide)]
        lo, hi = port or (13.4, 31.6)
        s = .9 * k * math.exp(-((x - X(1960)) / 30) ** 4)
        side = lambda y: (wall(y) + s, y)
        dome = [(R * math.cos(a), CY + R * math.sin(a)) for a in arc]
        mid = [(7.0, lo), (7.0, (lo + hi) / 2), (7.0, hi)] if port else [side(24.6), side(26.4), side(28.4)]
        right = low + [side(lo), *mid, side(hi)] + dome
        left = low + [side(13.4), side(24.6), side(26.4), side(28.4), side(31.6)] + dome[:-1]
        return [(x, y, z) for z, y in right] + [(x, y, -z) for z, y in left[::-1]]

    p0, p1, e = X(1700), X(1856), .03
    rings = [section(X(1192)), section(p0 - e)]
    for d, q in ((0, 4.6), (.9, 7.4), (2.4, 8.9), (4.6, 9.8)):
        rings.append(section(p0 + d, port=(22.5 - q, 22.5 + q)))
    for d, q in ((4.6, 9.8), (2.4, 8.9), (.9, 7.4), (0, 4.6)):
        rings.append(section(p1 - d, port=(22.5 - q, 22.5 + q)))
    rings.append(section(p1 + e))
    for x, k in ((1858, 0), (1863, .55), (1872, .9), (1886, 1), (2082, 1), (2092, .98)):
        rings.append(section(X(x), k))
    w.add("body", skin(rings, 30, caps=(False, True)))
    inside.lining(w, rings, CY, p0 - 1)
    # the face of the end cap, the very outline of the receiver: it shuts the tube for as long as the stock is on
    w.add("body", skin([[(x - .8, y, z) for x, y, z in rings[0]], rings[0]], 30), group="stock")
    w.add("body", rod(X(2084), X(2099), CY + 2.4, 10.2, 0, 1.4))
    # bottom of the sheet, weld line and pressed details
    w.add("body", plate(m((1196, 436, 1), (1880, 436, 1), (1880, 446, 1), (1196, 446, 1)), -14.4, 14.4, .4))
    for s in (1, -1):
        for x in (1660, 1945):  # lugs a sight mount claws onto
            w.add("body", side_plate(m((x - 45, 250, 1.6), (x + 45, 250, 1.6), (x + 45, 284, 2.4), (x - 45, 284, 2.4)), 12.4, 2.0, s, 1.2, sink=3))
        w.add("steel", rivet(X(1930), Y(375), 17.6, 3.4, s, 1.4))
        w.mark("ring", s, X(2050), Y(326), 2.7, depth=.3, width=.45)
        w.mark("slot", s, X(2060), Y(424), 7.4, 5.0, depth=.9, soft=.3)
        w.mark("line", s, [(X(1200), Y(289)), (X(1690), Y(289))], .7, depth=.3, soft=.5)
        for x in (1215, 1330, 1450, 1580):  # spot welds
            w.mark("ring", s, X(x), Y(419), 1.7, depth=.1, width=.9)
        # two welds on the ejector side
        for x in (1583, 1648):
            w.mark("dot", s, X(x), Y(317), 1.5, depth=.25)
    w.mark("line", "top", [(X(1230), 0), (X(2080), 0)], .5, depth=.14, soft=.4)
    # the bolt head and carrier behind the port, with a case-hardened colour of their own
    w.add("bright", lathe([(p0, 0), (p0, 12.2, .5), (p1 - 13, 12.2, .8), (p1 - 12.6, 9.4, .4), (p1 + 6, 9.4, .4), (p1 + 6, 0)], (0, 22.4, 0)), group="bolt")
    w.add("steel", plate([(p1 - 30, 19.6, .5), (p1 + 3, 19.6, .5), (p1 + 3, 23.8, .8), (p1 - 26, 23.8, 1)], 9, 12.7, .4), group="bolt")
    for i in range(3):
        w.add("dark", plate([(p0 + 4 + i * 3.4, 26, .2), (p0 + 5.4 + i * 3.4, 26, .2), (p0 + 5.4 + i * 3.4, 31, .2), (p0 + 4 + i * 3.4, 31, .2)], 6, 11.2, .2), group="bolt")

    inside.bolt(w, p0 - 60, p0, p1)
    inside.spring(w, X(1192) + 1.5, p1 + 2)
    inside.chambered(w, p1 + 6, 40)

    # ---- rear sight: a drum of four holes on a ramp
    w.add("steel", column([(TOP - 2.5, X(1226), X(1376), 10.4), (TOP + 1.4, X(1226), X(1376), 10.4), (TOP + 2.6, X(1230), X(1372), 9.4)], r=1.4))
    w.add("steel", plate(m((1232, 226, 1), (1234, 180, 6), (1262, 154, 8), (1304, 160, 5), (1364, 206, 3), (1370, 226, 1)), -8.6, 8.6, 1.8))
    at = (X(1334), Y(172), 0)
    drum = [lathe([(-9.5, 0), (-9.5, 9.2, .6), (8.0, 9.2, .9), (8.0, 6.6, .6), (7.0, 6.2, .3), (7.0, 0)], at, "y", scallop=4, scallop_depth=1.1, seg=48)]
    w.add("steel", *[turned(p, -24, at) for p in drum])
    notch = across(plate([(-1.7, 3.4, .5), (1.7, 3.4, .5), (1.7, 7.2, 1.6), (-1.7, 7.2, 1.6)], -9.0, -8.0, .2)).moved(lambda v: v + np.array(at), lambda n: n)
    w.add("dark", turned(notch, -24, at))
    w.add("steel", *screw(X(1258), Y(196), 8.6, 3.4, 1, 1.0, 20, .8), *screw(X(1258), Y(196), 8.6, 3.4, -1, 1.0, 70, .8))

    # ---- cocking tube, its handle and the front sight
    ty, tr = 29.6, 8.8
    w.add("body", lathe([(X(2094), 0), (X(2094), tr, .4), (X(2196), tr, .3), (X(2198), tr + .5, .3), (X(2474), tr + .5, .3), (X(2476), tr, .3), (X(2574), tr, .4), (X(2576), tr - 1.0, .4), (X(2592), tr - 1.0, .4), (X(2594), tr + .3, .6), (X(2662), tr + .3, .8), (X(2662), 0)], (0, ty, 0)))
    hx = X(2345)
    w.mark("slot", -1, (X(2112) + hx) / 2 + 1, ty + 2.5, hx - X(2112) + 11, 5.2, depth=1.6, soft=.25)
    w.mark("slot", -1, X(2114), ty + 5.0, 7, 9.5, depth=1.6, soft=.25)
    arm = lathe([(4, 0), (4, 4.0, .5), (13, 3.7, 1), (16, 3.4, 1), (22, 4.6, 2), (33, 5.2, 3), (36.5, 3.4, 2.4), (36.5, 0)], (0, 0, 0), "z", seg=28)
    arm = arm.moved(lambda v: np.array([v[0] * (1.0 if v[2] < 17 else 1.25), v[1], -v[2]]), lambda n: np.array([n[0], n[1], -n[2]]))
    arm.f = [(a, c, b) for a, b, c in arm.f]
    arm = turned(arm, 32, (0, 0, 0), "x").moved(lambda v: v + np.array([hx, ty, 0]), lambda n: n)
    w.add("steel", arm, group="charge")
    for i in range(4):
        p = lathe([(22.5 + i * 3, 0), (22.5 + i * 3, 5.0, .3), (23.7 + i * 3, 5.0, .3), (23.7 + i * 3, 0)], (0, 0, 0), "z", seg=22).moved(lambda v: np.array([v[0] * 1.27, v[1] * 1.04, -v[2]]), lambda n: np.array([n[0], n[1], -n[2]]))
        p.f = [(a, c, b) for a, b, c in p.f]
        w.add("steel", turned(p, 32, (0, 0, 0), "x").moved(lambda v: v + np.array([hx, ty, 0]), lambda n: n), group="charge")
    # sight tower: a sleeve on the barrel, one on the tube, a web between and a hooded post
    w.add("steel", lathe([(X(2676), 0), (X(2676), 11.2, 1), (X(2742), 11.2, 1.2), (X(2742), 0)], (0, .4, 0)))
    w.add("steel", lathe([(X(2652), 0), (X(2652), 10.4, 1), (X(2738), 10.4, 2.4), (X(2742), 6.4, 1.5), (X(2742), 0)], (0, ty, 0)))
    w.add("steel", plate(m((2676, 290, 2), (2736, 290, 2), (2744, 330, 5), (2742, 372, 3), (2676, 372, 2)), -7.0, 7.0, 2.4))
    w.add("steel", plate(m((2668, 262, 2), (2668, 214, 4), (2660, 196, 2), (2722, 196, 2), (2730, 214, 4), (2742, 236, 5), (2738, 262, 2)), -5.6, 5.6, 2.2))
    hy = 57.0
    ring = lathe([(X(2654), 8.8, .4), (X(2654), 11.4, .7), (X(2726), 11.4, .9), (X(2726), 8.8, .4)], (0, hy, 0), seg=44)
    w.add("steel", ring, _bore(X(2654), X(2726), hy, 8.8))
    w.add("steel", lathe([(hy - 9.4, 0), (hy - 9.4, 1.8, .2), (hy - 5, 1.5, .4), (hy - 1, 1.1, .2), (hy - 1, 0)], (X(2690), 0, 0), "y", seg=16))
    for s in (1, -1):
        w.add("steel", *screw(X(2708), Y(350), 6.4, 3.4, s, 1.5, 30, .8), button(X(2712), Y(300), 9.6, 2.6, s, .9, .4))

    # ---- barrel with its three lugs
    w.add("steel", lathe([(X(2660), 0), (X(2660), 7.0), (X(2752), 7.0, .4), (X(2752), 7.9, .4), (X(2764), 7.9, .5), (X(2764), 7.0, .3), (X(2880), 7.0, .8), (L, 6.4, .6), (L, 4.5, .4), (L - 24, 4.4, .2), (L - 24, 0)], (0, 0, 0), seg=44))
    for a in (90, 210, 330):
        lug = plate([(X(2768), 5, .3), (X(2802), 5, .3), (X(2802), 9.4, .8), (X(2768), 9.4, .8)], -2.6, 2.6, .6)
        w.add("steel", turned(lug, a - 90, (0, 0, 0), "x"))

    # ---- slim handguard
    def guard(x, g=0.0, rib=1.0):
        half = [(0, -17.6), (8, -17.4), (13.2, -15.2), (16.4, -11.4), (18.0, -6.4), (18.6, -4.4), (18.6 + 1.5 * rib, -3.4), (18.8 + 1.7 * rib, 1.6), (18.6 + 1.5 * rib, 6.8), (18.6, 7.8), (18.2, 12.4), (16.6, 18.4), (13.6, 22.6), (11.4, 24.6), (9.6, 24.8)]
        pts = [(z + g * min(1, z / 6) if z else 0, y + (g if y > 20 else -g if y < -15 else 0)) for z, y in half]
        return [(x, y, z) for z, y in pts] + [(x, y, -z) for z, y in pts[:0:-1]]

    cuts = [(2096, -1.6, 0), (2098, .4, 0), (2101, .9, 0), (2128, .9, 0), (2131, 0, .2), (2140, -.2, 1), (2586, -.2, 1), (2595, 0, .3), (2598, .8, 0), (2674, .5, 0), (2679, -.2, 0), (2681, -1.6, 0)]
    w.add("furniture", skin([guard(X(x), g, r) for x, g, r in cuts], 34))
    for s in (1, -1):
        w.mark("checker", s, m((2146, 304, 1), (2584, 304, 1), (2584, 358, 1), (2146, 358, 1)), 1.9, depth=.55, turn=0, cross=64)
        w.mark("checker", s, m((2146, 411, 1), (2584, 411, 1), (2584, 450, 1), (2146, 450, 1)), 1.9, depth=.55, turn=0, cross=64)
        w.add("steel", *screw(X(2643), Y(333), 17.6, 3.3, s, 1.6, 40, .8))
        w.mark("ring", s, X(2643), Y(333), 4.4, depth=.35, width=.6)
    w.add("dark", rod(X(2100), X(2670), 6, 11))

    # ---- magazine well, spot-welded to the receiver
    w.add("body", plate(m((1786, 440, 1), (1946, 440, 1), (1946, 496, 9), (1958, 566, 2), (1812, 624, 2), (1790, 560, 2)), -14.6, 14.6, 1.6))
    lip = m((1808, 612, 1.6), (1954, 556, 1.6), (1961, 576, 1.8), (1816, 634, 1.8))
    w.add("body", plate(lip, -16.2, 16.2, 1.4))
    w.add("dark", plate(m((1826, 616), (1946, 570), (1949, 580), (1828, 628)), -11.8, 11.8, .2))
    for s in (1, -1):
        w.add("body", side_plate(m((1812, 470, 5), (1926, 470, 5), (1938, 536, 5), (1846, 566, 6), (1814, 540, 6)), 14.6, 1.1, s, 1.2))
        w.mark("ring", s, X(1903), Y(572), 1.7, depth=.15, width=.8)

    # ---- grip frame, one moulded piece
    G = 15.4
    low = m((1178, 446, 1), (1776, 446, 1), (1794, 470, 3), (1812, 628, 2), (1768, 636, 2), (1470, 640, 1), (1284, 640, 1), (1276, 592, 16), (1238, 548, 14), (1180, 522, 4))
    w.add("furniture", plate(low, -G, G, 2.6))
    w.add("furniture", limb([(X(1228), Y(536), X(1500), Y(540), 14.4), (X(1284), Y(636), X(1482), Y(646), 14.6), (X(1268), Y(690), X(1440), Y(738), 14.2), (X(1226), Y(752), X(1408), Y(806), 14.0), (X(1186), Y(806), X(1372), Y(876), 14.2),
                              (X(1148), Y(860), X(1337), Y(940), 14.8), (X(1120), Y(900), X(1313), Y(986), 15.4), (X(1112), Y(913), X(1314), Y(1006), 15.7), (X(1112), Y(919), X(1310), Y(1022), 15.4), (X(1120), Y(924), X(1298), Y(1027), 13.6)], power=2.9, seg=36))
    bow = m.curve((1424, 742), (1460, 768), (1500, 792), (1555, 797), (1612, 793), (1645, 774), (1664, 736), (1692, 652), (1696, 636), n=6)
    w.add("furniture", plate(band(bow, np.interp(np.linspace(0, 1, len(bow)), [0, .3, .6, .8, 1], [4.8, 3.7, 3.7, 4.4, 6.0]), 1.6), -7.2, 7.2, 1.6))
    w.add("furniture", plate(m((1640, 634, 1), (1810, 628, 1), (1806, 650, 3), (1700, 658, 6), (1652, 652, 3)), -9.0, 9.0, 1.6))
    w.mark("panel", 1, m((1200, 460, 2), (1740, 460, 2), (1740, 618, 2), (1330, 618, 8), (1320, 590, 12), (1262, 532, 12), (1200, 508, 3)), depth=.12, soft=.4)
    for s in (1, -1):
        # selector lever and the marks it points at
        px, py = X(1466), Y(538)
        w.add("furniture", side_plate([(X(1398), Y(462), 1.6), (X(1416), Y(457), 1.6), (X(1468), Y(494), 14), (X(1502), Y(532), 10), (X(1496), Y(566), 10), (X(1464), Y(574), 9), (X(1432), Y(552), 9), (X(1412), Y(498), 14)], G, 3.2, s, 1.5), group="selector")
        w.add("bright", side_plate([(X(1460), Y(540), .3), (X(1466), Y(538), .3), (X(1477), Y(564), .3), (X(1471), Y(567), .3)], G + 3.2, .12, s, .05, sink=.4), group="selector")
        w.mark("text", s, "S", X(1470), Y(597), 4.6, depth=.3)
        w.mark("text", s, "1", X(1526), Y(560), 4.2, depth=.3)
        w.mark("text", s, "30", X(1534), Y(518), 4.2, depth=.3)
        # push pins
        w.add("steel", *screw(X(1765), Y(540), G - .4, 5.4, s, 1.5, 0, 0.01), *screw(X(1768), Y(605), G - .6, 3.6, s, 1.4, 30, .9))
        w.add("steel", *screw(X(1125), Y(483), 13.6, 4.4, s, 2.4, 60, .9), group="pin")
        w.mark("ring", s, X(1765), Y(540), 6.4, depth=.5, width=.7)
        w.mark("ring", s, X(1768), Y(605), 4.4, depth=.4, width=.6)
        w.mark("line", s, m((1742, 510), (1746, 574), (1776, 584), (1790, 606), (1788, 626)), .8, depth=.5)
    w.mark("text", -1, "FP-5  9 MM", X(1560), Y(480), 3.4, depth=.2)
    w.mark("text", -1, "No. 0417", X(1572), Y(612), 2.6, depth=.18)
    w.mark("star", -1, X(1350), Y(500), 3.0, depth=.2)
    # trigger and magazine paddle
    w.add("steel", trigger(m.curve((1526, 634), (1524, 672), (1526, 712), (1540, 744), (1558, 760), n=5), 8.4, 3.0, 3.8, 1.4), group="trigger")
    w.add("steel", plate(m((1758, 630, 1), (1778, 630, 1), (1772, 668, 3), (1766, 698, 3), (1754, 706, 3), (1746, 696, 3), (1758, 664, 3)), -6.2, 6.2, 1.2), group="release")
    w.add("steel", rod(X(1752), X(1768), Y(691), 2.6, 0, .6), group="release")

    # ---- curved magazine for thirty rounds
    front = np.array([(X(a), Y(b)) for a, b in ((1937, 520), (1944, 610), (1963, 690), (1990, 770), (2024, 860), (2062, 948), (2104, 1040), (2145, 1132))])
    rear = np.array([(X(a), Y(b)) for a, b in ((1815, 560), (1823, 640), (1841, 730), (1866, 822), (1899, 916), (1939, 1012), (1986, 1110), (2034, 1196))])
    e_ = 2 / 5.0
    a = np.linspace(0, 2 * math.pi, 36, endpoint=False)
    u, z = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** e_ * .5 + .5, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** e_ * 11.3
    # a shallow channel runs down both sides just behind the front edge
    ch = np.exp(-((u - .80) / .045) ** 2) * (np.abs(z) > 8) * 1.1
    zz = z - np.sign(z) * ch
    s_ = np.linspace(0, len(front) - 1, 15)
    fr = np.stack([np.interp(s_, range(len(front)), front[:, k]) for k in (0, 1)], 1)
    rr = np.stack([np.interp(s_, range(len(rear)), rear[:, k]) for k in (0, 1)], 1)
    w.add("magazine", skin([[(q[0] + (p[0] - q[0]) * t, q[1] + (p[1] - q[1]) * t, h) for t, h in zip(u, zz)] for p, q in zip(fr, rr)], 42), group="magazine")
    foot = limb([(X(2030), Y(1192), X(2148), Y(1126), 12.6), (X(2032), Y(1197), X(2152), Y(1131), 13.4), (X(2036), Y(1211), X(2156), Y(1145), 13.4), (X(2040), Y(1216), X(2154), Y(1152), 12.4)], power=5.5, seg=36)
    w.add("steel", foot, group="magazine")
    for s in (1, -1):
        for i in range(3):
            t = 2.2 + i * 1.75
            q = np.array([np.interp(t, range(8), rear[:, k]) for k in (0, 1)]); p = np.array([np.interp(t, range(8), front[:, k]) for k in (0, 1)])
            c = q + (p - q) * .22
            w.mark("ring", s, c[0], c[1], 1.5, depth=.5, width=.8)
    # the top rounds, seen when the magazine is out
    d = np.array([front[0] - rear[0]])[0]; tilt = math.degrees(math.atan2(d[1], d[0]))
    for i, side in enumerate((1, -1)):
        br, bl = cartridge(29.7, 19.2, 4.95, 4.85, 4.5, x=rear[0][0] + .9, y=rear[0][1] + 2.6 - i * 4.6, z=2.4 * side, seg=22)
        o = (rear[0][0], rear[0][1], 0)
        w.add("accent", turned(br, tilt, o), group="rounds"); w.add("copper", turned(bl, tilt, o), group="rounds")

    # ---- end cap and sliding stock: one part, held on by one pin
    stock = lambda zone, *p: w.add(zone, *p, group="stock")
    stock("body", plate(m((1060, 230, 5), (1192, 230, 1.5), (1192, 352, 1), (996, 352, 1.5), (1006, 330, 2)), -14.8, 14.8, 3.0))
    stock("body", plate(m((994, 346, 2), (1200, 346, 2), (1200, 440, 2), (1052, 440, 2), (1000, 432, 3)), -21.6, 21.6, 2.4))
    stock("body", plate(m((1034, 432, 2), (1194, 432, 2), (1190, 520, 3), (1046, 520, 3)), -13.6, 13.6, 2.2))
    stock("body", plate(m((905, 366, 2), (908, 346, 4), (926, 337, 4), (1010, 334, 2), (1010, 366, 2)), -11.0, 11.0, 2.4))
    for s in (1, -1):
        stock("body", side_plate(m((1092, 256, 3), (1162, 256, 3), (1162, 318, 4), (1092, 318, 4)), 14.8, .9, s, 1.0))
        w.mark("line", s, m((1080, 236), (1080, 344)), .9, depth=.4, soft=.4)
        w.mark("line", s, m((1000, 392), (1194, 392)), .5, depth=.12, soft=.3)
        stock("steel", plate(m((262, 372, 2), (1010, 368, 1), (1010, 438, 1), (262, 438, 2)), 16.4, 20.6, 1.1) if s > 0 else plate(m((262, 372, 2), (1010, 368, 1), (1010, 438, 1), (262, 438, 2)), -20.6, -16.4, 1.1))
        w.mark("line", s, m((300, 404), (985, 404)), 4.2, depth=.35, soft=.5)
    # lever that lets the stock slide
    stock("steel", plate(m((974, 440, 1), (1008, 440, 1), (1046, 500, 5), (1040, 528, 6), (1022, 543, 6), (986, 540, 6), (972, 520, 5)), -9.6, 9.6, 1.8))
    for i in range(3):
        w.mark("line", 1, m((982, 496 + i * 13), (1024, 496 + i * 13)), .8, depth=.35)
        w.mark("line", -1, m((982, 496 + i * 13), (1024, 496 + i * 13)), .8, depth=.35)
    levels = [(766, 158, 194, 7.4, 3), (756, 146, 208, 9.6, 4), (735, 138, 221, 11.2, 5), (690, 138, 236, 12.4, 5), (620, 152, 246, 13.2, 5), (545, 163, 254, 14.4, 5), (500, 165, 266, 16.4, 5), (468, 165, 292, 19.4, 5), (440, 165, 322, 21.8, 5),
              (404, 163, 338, 22.8, 5), (366, 161, 342, 22.8, 5), (336, 164, 336, 22.2, 5), (318, 172, 318, 20.8, 5), (302, 186, 262, 18.0, 5), (294, 198, 226, 14.0, 4)]
    stock("furniture", column([(Y(y), X(a_), X(b_), h, r) for y, a_, b_, h, r in levels], k=4, crease=42))
    for i in range(13):  # grip lines across the butt
        y = 380 + i * 24
        back = float(np.interp(y, [366, 440, 545, 620, 690], [161, 165, 163, 152, 138])); half = float(np.interp(y, [366, 440, 468, 545, 690], [19, 18, 15.5, 11, 9]))
        stock("furniture", plate([(X(back) - .7, Y(y) - 1.2, .5), (X(back) + 1.4, Y(y) - 1.2, .1), (X(back) + 1.4, Y(y) + 1.2, .1), (X(back) - .7, Y(y) + 1.2, .5)], -half, half, .6, segs=1))

    # (with a collar under each head, so that the heads are closed seen from behind once the pin is pulled)
    hidden(w, "steel", lathe([(-12.5, 0), (-12.5, 4.6), (-11.9, 4.6), (-11.9, 2.9), (11.9, 2.9), (11.9, 4.6), (12.5, 4.6), (12.5, 0)], (X(1125), Y(483), 0), "z", seg=14), group="pin")
    w.sockets = dict(grip=(X(1290), Y(800), 0), support=(X(2390), 0, 0), muzzle=(L, 0, 0), eject=(X(1778), 22.5, 14), magazine=(X(1888), Y(600), 0), sight=(X(1334), Y(150), 0),
                     charge=(hx, ty + 13, -21), trigger=(X(1526), Y(706), 0), release=(X(1766), Y(640), 0),
                     stock=(X(1090), Y(470), 0), pin=(X(1125), Y(483), -16), carrier=(p0 - 30, 20, 0), spring=(X(1192) + 1.5, inside.TUBE, 0))
    w.opened = dict(stock=(-300, 0, 0), pin=(0, 0, -200), bolt=(0, 600, 0), spring=(0, 1000, 0), chambered=(0, 1400, 0))
    return w


def _bore(x0, x1, y, r, seg=44):
    """The inside wall of a ring."""
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    ring = lambda x: [(x, y + r * math.sin(t), -r * math.cos(t)) for t in a]
    return skin([ring(x0), ring(x1)], 60, caps=(False, False), inward=True)
