"""The weapon roster. Shapes are read off photographs of the real weapons, then restyled:
barrels are shortened, bodies made taller and about 1.4 to 1.5 times thicker, and every edge
rounded, to match chunky Hunters with oversized hands.
"""
import math

import numpy as np

from kit import (Part, Weapon, band, blade, lathe, loft, mirror_z, pin, plate, rect, rod, spl, tube)


class Map:
    """Turns photo coordinates into styled millimetres."""
    def __init__(self, xs, xt, axis, ky, mm, flip=None):
        self.xs, self.xt, self.axis, self.ky, self.mm, self.flip = xs, xt, axis, ky, mm, flip

    def x(self, x):
        if self.flip is not None:
            x = self.flip - x
        return float(np.interp(x, self.xs, self.xt)) * self.mm

    def y(self, y):
        return (self.axis - y) * self.ky * self.mm

    def __call__(self, *pts):
        return [(self.x(p[0]), self.y(p[1]), *p[2:]) for p in pts]

    def curve(self, *pts, n=8):
        return spl([(self.x(p[0]), self.y(p[1])) for p in pts], n)


def screw(x, y, z, r, side, slot=True):
    """A domed screw or pin head on a side face."""
    a, b = (z - 2, z + 1.8) if side > 0 else (-z - 1.8, -z + 2)
    return pin(x, y, a, b, r, 1.2, seg=20)


def side_plate(outline, z, t, side, bevel=1.4, r=2.0, holes=(), sink=3.0):
    """A raised panel on one side. z is the surface it sits on, t how far it stands proud."""
    p = plate(outline, z - sink, z + t, bevel, r, holes, back=False)
    return p if side > 0 else mirror_z(p)


def rail(x0, x1, y, w=11.0, pitch=10.0, h=4.0):
    """Picatinny-style rail, chunky: a base and square teeth."""
    parts = [plate(rect(x0, x1, y - 3, y + 1.5, 1), -w * .72, w * .72, 1.0)]
    n = int((x1 - x0) // pitch)
    off = (x1 - x0 - (n - .5) * pitch) / 2
    for i in range(n):
        a = x0 + off + i * pitch
        parts.append(plate(rect(a, a + pitch * .52, y - 1, y + h, 1.2), -w, w, 1.3, segs=3))
    return parts


# ------------------------------------------------------------------------------------ AK-47
def ak47():
    w = Weapon("ak-47", "AK-47")
    m = Map([50, 355, 745, 885, 985, 1150], [0, 262, 640, 772, 838, 960], 150, 1.24, 0.80, flip=1200)
    # receiver with the dimple over the magazine
    out = m((513, 124, 3), (842, 124, 5), (852, 152, 4), (842, 197, 6), (660, 197, 3), (513, 190, 5))
    dimple = m((526, 157, 5), (626, 157, 5), (626, 181, 5), (526, 181, 5))
    w.add("body", plate(out, -21, 21, 3.2, holes=[dimple]))
    w.add("body", plate(m((520, 150), (632, 150), (632, 186), (520, 186)), -18.5, 18.5, .5))
    # dust cover
    X, Y = m.x, m.y
    top, bot = Y(100), Y(140)
    mid, half = (top + bot) / 2, (top - bot) / 2
    w.add("body", loft([(X(540), mid, half, 19.5, 15, 2), (X(700), mid, half, 19.5, 15, 2),
                        (X(806), mid, half, 19.5, 15, 2), (X(828), mid - 4, half - 4, 18, 13, 2),
                        (X(844), mid - 11, half - 11, 15, 8, 2)], cap=3, smooth=False), group="cover")
    for x in (590, 690, 765):
        w.add("body", loft([(X(x), mid + .8, half + .9, 20.8, 15.5, 2), (X(x) - 9, mid + .8, half + .9, 20.8, 15.5, 2)],
                           cap=2.2, smooth=False), group="cover")
    # bolt and handle in the ejection port
    w.add("dark", side_plate(m((556, 112, 4), (672, 112, 4), (672, 139, 4), (556, 139, 4)), 19.2, .8, 1, .5))
    w.add("steel", side_plate(m((566, 116, 4), (654, 116, 4), (654, 136, 4), (566, 136, 4)), 19.6, 2.2, 1, 1.6), group="bolt")
    w.add("steel", pin(X(584), Y(126), 18, 40, 5.2, 2), pin(X(584), Y(126), 33, 44, 7.2, 3), group="bolt")
    # rear sight block and leaf
    w.add("steel", plate(m((456, 104, 4), (470, 96, 4), (522, 96, 4), (522, 188, 4), (456, 188, 4)), -20, 20, 3.4))
    w.add("steel", plate(m((474, 98), (548, 84, 3), (550, 92, 2), (482, 104)), -8, 8, 1.6))
    w.add("steel", plate(m((536, 78, 2), (550, 78, 2), (550, 95), (536, 95)), -11, -4, 1.4),
          plate(m((536, 78, 2), (550, 78, 2), (550, 95), (536, 95)), 4, 11, 1.4))
    w.add("accent", pin(X(520), Y(92), -12, 12, 3.6, 1.2))
    # wooden handguards
    def hg(x, yt, yb, hz, rt, rb):
        return (X(x), (Y(yt) + Y(yb)) / 2, (Y(yt) - Y(yb)) / 2, hz, rt, rb)
    w.add("furniture", loft([hg(500, 134, 190, 24, 6, 16), hg(470, 134, 192, 25.5, 6, 17), hg(430, 134, 187, 25, 6, 16),
                             hg(380, 134, 183, 23, 6, 15), hg(322, 134, 180, 22, 6, 14)], cap=(3, 4)))
    w.add("furniture", loft([hg(452, 98, 130, 19, 15, 4), hg(385, 97, 130, 20, 15, 4), hg(322, 99, 130, 19, 15, 4)], cap=(3, 4)))
    w.add("dark", plate(m((450, 126), (322, 126), (322, 140), (450, 140)), -15, 15, .5))
    # steel end cap that holds the wood
    w.add("steel", plate(m((300, 131, 4), (322, 131, 3), (322, 184, 5), (300, 178, 6)), -22, 22, 3))
    # grip scallop screws on the handguard
    for s in (1, -1):
        w.add("furniture", side_plate(m((486, 150, 6), (350, 150, 6), (350, 156, 6), (486, 160, 6)), 22.5, 2.0, s, 2.0))
    # gas tube, block, barrel, sight, rod
    w.add("steel", rod(X(330), X(210), Y(114), 8.6))
    for x in (300, 286, 272, 258):
        w.add("dark", pin(X(x), Y(114), -9.2, 9.2, 2.6, .6, 14))
    w.add("steel", plate(m((230, 100, 6), (212, 104, 5), (184, 138, 5), (178, 162, 5), (226, 166, 5), (232, 140, 4)), -13, 13, 3.2))
    w.add("steel", rod(X(320), X(74), Y(148), 9.6))
    w.add("steel", plate(m((108, 134, 4), (102, 128, 6), (94, 86, 4), (68, 86, 4), (64, 134, 4), (66, 164, 5), (108, 164, 5)),
                         -10.5, 10.5, 2.8, holes=[m((92, 124, 4), (86, 104, 5), (78, 104, 5), (76, 124, 4))]))
    w.add("steel", plate(m((92, 88), (68, 88), (66, 74, 4), (94, 74, 4)), -11, 11, 3.4))
    w.add("accent", pin(X(80), Y(81), -11.8, 11.8, 4.2, 1.2))
    w.add("steel", rod(X(320), X(92), Y(170), 3.4, bevel=1))
    w.add("steel", lathe([(X(72), 0), (X(72), 12.6, 2), (X(60), 12.6, 2), (X(58), 10.6, 1), (X(56), 12.6, 2), (X(42), 12.6, 2.2),
                          (X(42), 6, 1), (X(58), 6, .3), (X(58), 0)], (0, Y(148), 0)))
    w.add("dark", rod(X(62), X(55), Y(148), 5.9, bevel=.3))
    # magazine: the banana curve, with three ribs that follow it
    rear = [(658, 186), (650, 236), (626, 294), (584, 352), (528, 404)]
    front = [(574, 186), (566, 226), (542, 274), (506, 316), (466, 346)]
    r_, f_ = m.curve(*rear), m.curve(*front)
    ro = [(*r_[0][:2], 3), *r_[1:-1], (*r_[-1][:2], 6), (*f_[-1][:2], 6), *f_[1:-1][::-1], (*f_[0][:2], 3)]
    w.add("magazine", plate(ro, -14.5, 14.5, 3.6), group="magazine")
    mix = lambda t, a=0, b=99: [tuple(np.array(p[:2]) * (1 - t) + np.array(q[:2]) * t) for p, q in zip(f_, r_)][a:b]
    for t in (.2, .42, .64):
        w.add("magazine", plate(band(mix(t, 3, -4), 7, 3.4), -17.6, 17.6, 2.6, segs=3), group="magazine")
    w.add("magazine", plate(band(mix(.88, 1, -2), 8, 3), -16.4, 16.4, 2.4, segs=3), group="magazine")
    a, b = np.array(f_[-1][:2]), np.array(r_[-1][:2])
    d = (b - a) / np.linalg.norm(b - a); nn = np.array([d[1], -d[0]])
    if nn[1] > 0: nn = -nn
    foot = [(*(a - d * 4 - nn * 7), 3), (*(b + d * 4 - nn * 7), 3), (*(b + d * 4 + nn * 5), 4), (*(a - d * 4 + nn * 5), 4)]
    w.add("magazine", plate(foot, -18, 18, 3.4), group="magazine")
    # trigger group
    guard = m.curve((690, 192), (686, 226), (694, 240), (722, 243), (748, 240), (758, 206), n=8)
    w.add("steel", plate(band(guard, 6.2), -9, 9, 2.2))
    w.add("steel", plate(m((664, 196), (686, 196), (684, 226, 4), (678, 246, 4), (668, 246, 4), (666, 226, 4)), -8, 8, 2.4), group="release")
    tr = m.curve((736, 194), (737, 212), (730, 226), (720, 232), n=6)
    w.add("accent", plate(band(tr, [9 - 5 * i / (len(tr) - 1) for i in range(len(tr))], 1.6), -5, 5, 2), group="trigger")
    # selector lever
    lev = m((770, 154, 9), (782, 164, 9), (770, 176, 9), (756, 172, 6), (610, 152, 4), (604, 144, 3), (640, 143, 4), (752, 154, 6))
    w.add("steel", side_plate(lev, 21, 3.2, 1, 1.8), group="selector")
    w.add("steel", screw(X(768), Y(165), 24, 5.2, 1), group="selector")
    for x, y in ((664, 182), (686, 177), (735, 186), (824, 160), (540, 142)):
        for s in (1, -1):
            w.add("accent", screw(X(x), Y(y), 21, 4.3, s))
    # grip
    ax = [(790, 200), (797, 238), (812, 284), (826, 326)]
    t = [-10, -16, -18, -18]
    hh = [22, 20.5, 23, 25]
    w.add("grip", loft([(X(x), Y(y), h, z, 13, 13, 90 + tt) for (x, y), tt, h, z in zip(ax, t, hh, [16, 17.5, 19, 19.5])], cap=(2, 7), k=7))
    w.add("steel", plate(m((744, 192, 3), (840, 192, 3), (836, 206, 3), (750, 208, 3)), -16, 16, 2.4))
    # stock: steel tang, wooden body, steel butt plate
    w.add("steel", plate(m((838, 136, 4), (878, 150, 4), (872, 204, 5), (838, 196, 5)), -17, 17, 3))
    st = [(872, 152, 204, 17), (925, 164, 226, 19), (965, 160, 243, 20.5), (1040, 171, 276, 21.5), (1136, 182, 318, 22)]
    w.add("furniture", loft([(X(x), (Y(a) + Y(b)) / 2, (Y(a) - Y(b)) / 2, z, 15, 15) for x, a, b, z in st], cap=(3, 3), k=7))
    w.add("steel", loft([(X(1134), (Y(180) + Y(320)) / 2, (Y(180) - Y(320)) / 2, 22.8, 15, 15),
                         (X(1150), (Y(182) + Y(323)) / 2, (Y(182) - Y(323)) / 2, 22.8, 15, 15)], cap=4, smooth=False, k=7))
    for s in (1, -1):
        w.add("accent", screw(X(905), Y(190), 17.5, 5.5, s))
    w.sockets = dict(grip=(X(800), Y(240), 0), support=(X(420), Y(180), 0), muzzle=(X(42), Y(148), 0),
                     eject=(X(610), Y(126), 24), magazine=(X(615), Y(195), 0), sight=(X(543), Y(78), 0))
    return w


# ---------------------------------------------------------------------------------- M4A1-S
def m4a1s():
    w = Weapon("m4a1-s", "M4A1-S")
    m = Map([10, 285, 595, 866, 960, 1300], [40, 285, 610, 850, 915, 1165], 118, 1.22, 0.71)
    X, Y = m.x, m.y
    # upper receiver
    w.add("body", plate(m((306, 88, 6), (588, 88, 5), (592, 158, 4), (300, 158, 4), (300, 112, 5)), -19, 19, 5, depth=6))
    # lower receiver and flared magazine well in one plate
    low = m((288, 144, 6), (590, 144, 3), (588, 168, 4), (574, 176, 4), (572, 246, 4), (466, 254, 4), (462, 206, 6),
            (398, 206, 5), (384, 214, 6), (312, 214, 6), (296, 190, 8), (286, 172, 6))
    w.add("body", plate(low, -17, 17, 3))
    w.add("body", plate(m((464, 180, 5), (576, 180, 5), (576, 232, 4), (462, 238, 4)), -20, 20, 3.4))
    w.add("body", plate(m((458, 230, 4), (580, 224, 4), (580, 242, 4), (458, 252, 4)), -21.5, 21.5, 3))
    # ejection port with the bolt showing
    w.add("dark", side_plate(m((446, 106, 5), (586, 106, 5), (586, 140, 5), (446, 140, 5)), 19, .7, 1, .4))
    w.add("steel", side_plate(m((452, 111, 4), (576, 111, 4), (576, 130, 4), (452, 130, 4)), 19.2, 1.9, 1, 1.5), group="bolt")
    for x in (470, 484, 498):
        w.add("dark", side_plate(m((x, 113, 1), (x + 6, 113, 1), (x + 6, 128, 1), (x, 128, 1)), 21, .4, 1, .3), group="bolt")
    w.add("body", side_plate(m((448, 141, 4), (584, 141, 4), (584, 163, 4), (448, 163, 4)), 18, 3.6, 1, 1.8))
    w.add("steel", side_plate(m((508, 146, 3), (520, 146, 3), (520, 160, 3), (508, 160, 3)), 21, 2.6, 1, 1.2))
    # brass deflector and forward assist
    w.add("body", side_plate(m((408, 92, 6), (446, 98, 5), (446, 140, 4), (424, 134, 6)), 18, 7, 1, 4))
    w.add("steel", lathe([(0, 0), (0, 7, 1.5), (16, 7, 1.5), (16, 0)], (X(398), Y(128), 19), "200"))
    # charging handle
    w.add("steel", plate(m((286, 86, 3), (316, 86, 3), (316, 102, 3), (286, 102, 3)), -16, 16, 2.4))
    # carry handle: one arched plate with the grip hole
    ch = m((322, 90, 4), (326, 62, 6), (322, 44, 5), (330, 18, 6), (372, 14, 6), (398, 24, 8), (566, 36, 9), (588, 52, 8), (590, 90, 4))
    hole = m((398, 74, 8), (404, 48, 9), (548, 54, 9), (562, 74, 8))
    w.add("body", plate(ch, -10.5, 10.5, 4, holes=[hole]), group="handle")
    w.add("body", plate(m((320, 76, 4), (592, 76, 4), (592, 92, 3), (320, 92, 3)), -14.5, 14.5, 3.2), group="handle")
    w.add("steel", pin(X(350), Y(32), 9, 17, 9, 2), pin(X(350), Y(32), 15, 18.6, 3.2, .8, 16), group="handle")
    w.add("steel", plate(m((332, 8, 3), (344, 8, 3), (344, 24), (332, 24)), -10, -4, 1.5), plate(m((332, 8, 3), (344, 8, 3), (344, 24), (332, 24)), 4, 10, 1.5), group="handle")
    for x in (386, 560):
        w.add("accent", pin(X(x), Y(79), -18.5, -13, 6.8, 1.8), group="handle")
        w.add("accent", pin(X(x), Y(79), 13, 16.4, 3.6, 1), group="handle")
    # delta ring and ribbed handguard
    w.add("steel", lathe([(X(588), 0), (X(588), 21, 2), (X(604), 24, 2), (X(626), 29.5, 3), (X(634), 27, 2), (X(634), 0)], (0, Y(122), 0)))
    prof = [(X(630), 0), (X(630), 27, 3)]
    a, b, n = X(638), X(858), 9
    for i in range(n):
        x0 = a + (b - a) * i / n; p = (b - a) / n
        prof += [(x0 + p * .06, 27.5, 1.2), (x0 + p * .2, 31, 2), (x0 + p * .8, 31, 2), (x0 + p * .94, 27.5, 1.2)]
    prof += [(X(864), 27, 3), (X(864), 0)]
    hg = lathe(prof, (0, Y(124), 0), seg=28)
    w.add("furniture", hg)
    w.add("dark", plate(m((636, 121.5), (860, 121.5), (860, 126.5), (636, 126.5)), -31.6, 31.6, .8))
    w.add("steel", lathe([(X(860), 0), (X(860), 25, 2), (X(872), 23, 2), (X(872), 0)], (0, Y(124), 0)))
    # barrel, front sight tower, suppressor
    w.add("steel", rod(X(860), X(1040), Y(118), 9.4))
    fs = m((874, 108, 4), (880, 94, 5), (926, 18, 5), (944, 18, 5), (948, 108, 4), (944, 142, 5), (878, 142, 5))
    fh = m((896, 92, 4), (926, 46, 4), (932, 92, 4))
    w.add("steel", plate(fs, -9.5, 9.5, 2.8, holes=[fh]))
    w.add("accent", pin(X(934), Y(28), -10.5, 10.5, 3.6, 1.2))
    w.add("steel", lathe([(X(884), 0), (X(884), 14, 2), (X(938), 14, 2), (X(938), 0)], (0, Y(118), 0)))
    s0, s1 = X(1000), X(1300)
    w.add("body", lathe([(s0, 0), (s0, 14, 2), (s0 + 8, 16, 2), (s0 + 9, 20.5, 2.5), (s0 + 26, 20.5, 1), (s0 + 27.5, 19, .8), (s0 + 30.5, 19, .8),
                          (s0 + 32, 20.5, 1), (s1 - 22, 20.5, 1), (s1 - 20.5, 19, .8), (s1 - 17.5, 19, .8), (s1 - 16, 20.5, 1),
                          (s1, 20.5, 4), (s1, 8.5, 1.2), (s1 - 20, 8.5, .2), (s1 - 20, 0)], (0, Y(118), 0), seg=48), group="suppressor")
    w.add("dark", rod(s1 - 22, s1 - 12, Y(118), 8.3, bevel=.2), group="suppressor")
    w.add("accent", lathe([(s0 + 12, 0), (s0 + 12, 21.4, 1), (s0 + 17, 21.4, 1), (s0 + 17, 0)], (0, Y(118), 0), seg=36), group="suppressor")
    # magazine
    f_ = m.curve((474, 232), (474, 270), (482, 326), (504, 404)); r_ = m.curve((566, 232), (566, 270), (574, 320), (594, 380))
    o = [(*f_[0][:2], 2), *f_[1:-1], (*f_[-1][:2], 5), (*r_[-1][:2], 5), *r_[1:-1][::-1], (*r_[0][:2], 2)]
    w.add("magazine", plate(o, -13.5, 13.5, 3.2), group="magazine")
    mix = lambda t, a, b: [tuple(np.array(p[:2]) * (1 - t) + np.array(q[:2]) * t) for p, q in zip(f_, r_)][a:b]
    for t in (.24, .5, .76):
        w.add("magazine", plate(band(mix(t, 4, -4), 9, 3.6), -16.2, 16.2, 2.6, segs=3), group="magazine")
    p, q = np.array(f_[-1][:2]), np.array(r_[-1][:2]); d = (q - p) / np.linalg.norm(q - p); nn = np.array([d[1], -d[0]])
    w.add("magazine", plate([(*(p - d * 3 + nn * 6), 3), (*(q + d * 4 + nn * 6), 3), (*(q + d * 4 - nn * 5), 4), (*(p - d * 3 - nn * 5), 4)], -17, 17, 3.2), group="magazine")
    # trigger group and controls
    guard = m.curve((392, 206), (398, 236), (420, 252), (450, 252), (470, 246))
    w.add("body", plate(band(guard, 6), -8.5, 8.5, 2.2))
    tr = m.curve((418, 198), (420, 214), (414, 230), (404, 240), n=6)
    w.add("accent", plate(band(tr, [9 - 5 * i / (len(tr) - 1) for i in range(len(tr))], 1.6), -5, 5, 2), group="trigger")
    w.add("steel", side_plate(m((450, 176, 5), (470, 176, 5), (470, 200, 5), (450, 200, 5)), 17, 4.5, 1, 2))
    for s in (1, -1):
        w.add("accent", screw(X(330), Y(160), 17, 5.2, s), screw(X(578), Y(158), 17, 5.2, s))
        w.add("steel", screw(X(362), Y(180), 17, 6.5, s), screw(X(404), Y(188), 17, 3.4, s))
        w.add("steel", side_plate(m((358, 176, 3), (386, 176, 3), (386, 184, 3), (358, 184, 3)), 17.5, 4, s, 1.6), group="selector")
    # grip
    w.add("grip", loft([(X(346), Y(208), 23, 15, 12, 12, 72), (X(334), Y(240), 22, 17, 13, 13, 70), (X(318), Y(284), 22.5, 18, 14, 14, 70),
                        (X(300), Y(328), 25, 18.5, 14, 14, 74)], cap=(2, 6), k=7))
    w.add("grip", loft([(X(354), Y(252), 8, 12, 7, 7, 70), (X(350), Y(263), 10, 13.5, 9, 9, 70), (X(345), Y(276), 8, 12, 7, 7, 70)], cap=2.5))
    # buffer tube and collapsing stock
    w.add("steel", rod(X(310), X(150), Y(132), 15.5))
    w.add("steel", lathe([(X(292), 0), (X(292), 21, 2), (X(272), 21, 2), (X(272), 0)][::-1], (0, Y(132), 0)))
    st = m((14, 104, 7), (262, 104, 8), (270, 118, 6), (270, 160, 7), (214, 170, 6), (176, 172, 8), (98, 246, 10), (74, 262, 10), (56, 296, 6), (30, 296, 6))
    so = m((66, 186, 7), (150, 176, 7), (92, 226, 6), (64, 240, 6))
    w.add("furniture", plate(st, -17, 17, 6, holes=[so], depth=7), group="stock")
    w.add("furniture", loft([(X(34), Y(131), 24, 23, 17, 13), (X(258), Y(131), 23, 22.5, 17, 13)], cap=5, smooth=False), group="stock")
    for s in (1, -1):
        for x in (60, 112, 164, 216):
            w.add("furniture", side_plate(m((x, 134, 3), (x + 40, 134, 3), (x + 40, 143, 3), (x, 143, 3)), 22.2, 1.6, s, 1.5, sink=2), group="stock")
    w.add("dark", loft([(X(14), (Y(100) + Y(298)) / 2, (Y(100) - Y(298)) / 2, 19, 10, 10, -4), (X(26), (Y(100) + Y(298)) / 2, (Y(100) - Y(298)) / 2, 19, 10, 10, -4)], cap=4, smooth=False), group="stock")
    w.add("steel", plate(m((150, 168, 3), (212, 168, 3), (206, 200, 4), (188, 196, 4), (150, 206, 4)), -8, 8, 2.2), group="stock")
    w.sockets = dict(grip=(X(325), Y(255), 0), support=(X(745), Y(166), 0), muzzle=(s1, Y(118), 0), eject=(X(515), Y(121), 22),
                     magazine=(X(520), Y(245), 0), sight=(X(338), Y(12), 0))
    return w


# ------------------------------------------------------------------------------------- MP5
def mp5():
    w = Weapon("mp5", "MP5")
    m = Map([55, 400, 840, 1085, 1160], [110, 385, 800, 1025, 1090], 157, 1.2, 0.66)
    X, Y = m.x, m.y
    mid = lambda a, b: (Y(a) + Y(b)) / 2
    hf = lambda a, b: (Y(a) - Y(b)) / 2
    # receiver: pressed steel, rounded top, two long pressed grooves
    w.add("body", loft([(X(398), mid(92, 186), hf(92, 186), 19, 15, 8), (X(838), mid(92, 186), hf(92, 186), 19, 15, 8)], cap=(4, 3), smooth=False))
    w.add("body", plate(m((398, 128, 4), (420, 88, 6), (486, 88, 6), (486, 178, 4), (398, 178, 4)), -21, 21, 4))
    for s in (1, -1):
        w.add("body", side_plate(m((500, 122, 3), (668, 122, 3), (668, 131, 3), (500, 131, 3)), 18.6, 2.4, s, 2, sink=2))
        w.add("body", side_plate(m((500, 148, 3), (752, 148, 3), (752, 158, 3), (500, 158, 3)), 18.6, 2.4, s, 2, sink=2))
        w.add("accent", screw(X(772), Y(150), 18.6, 5, s), screw(X(450), Y(192), 18, 5.5, s))
        w.add("steel", screw(X(822), Y(170), 20.2, 4.4, s), screw(X(822), Y(130), 20.2, 3, s))
    w.add("body", plate(m((800, 100, 5), (842, 100, 5), (842, 184, 6), (800, 184, 6)), -20.4, 20.4, 3))
    w.add("dark", side_plate(m((676, 106, 6), (748, 106, 6), (748, 138, 6), (676, 138, 6)), 18.8, 1.0, 1, .8))
    w.add("steel", side_plate(m((682, 111, 5), (742, 111, 5), (742, 129, 5), (682, 129, 5)), 19, 2.4, 1, 1.7), group="bolt")
    # cocking tube and handle
    w.add("body", rod(X(832), X(1068), Y(103), 11.5))
    w.add("steel", pin(X(900), Y(100), -30, -8, 4.6, 1.5), pin(X(900), Y(100), -36, -24, 8, 3), group="bolt")
    # slim ribbed handguard
    hgx = [(838, 21), (860, 23), (900, 24.5), (980, 24.5), (1040, 23.5), (1072, 21)]
    w.add("furniture", loft([(X(x), mid(116, 186), hf(116, 186) * (1.05 if 880 < x < 1050 else 1), z, 10, 16) for x, z in hgx], cap=3.5))
    for s in (1, -1):
        for i in range(8):
            x = 868 + i * 23
            w.add("furniture", side_plate(m((x, 126, 3), (x + 13, 126, 3), (x + 13, 176, 3), (x, 176, 3)), 23.6, 2.6, s, 2, sink=3))
    # ring front sight
    c = (X(1078), Y(74))
    ring = [(c[0] + 17.5 * math.cos(a), c[1] + 17.5 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    inner = [(c[0] + 10.5 * math.cos(a), c[1] + 10.5 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 32, endpoint=False)]
    r = plate(ring, -5, 5, 3.4, holes=[inner], depth=4.4)
    r.moved(lambda p: np.array([p[2] + c[0], p[1], -(p[0] - c[0])]), lambda n: np.array([n[2], n[1], -n[0]]))
    w.add("steel", r)
    w.add("steel", plate(m((1060, 96, 4), (1094, 96, 4), (1098, 168, 5), (1066, 184, 5), (1058, 184, 4)), -13, 13, 3.2))
    w.add("accent", plate(m((1075, 78, 1), (1081, 78, 1), (1081, 98, 1), (1075, 98, 1)), -2.4, 2.4, .9))
    # barrel with three-lug muzzle
    B = Y(157)
    e = X(1160)
    w.add("steel", lathe([(X(1080), 0), (X(1080), 12, 2), (X(1108), 12, 2), (X(1110), 9.4, 1), (e - 22, 9.4, 1), (e - 21, 12, 1.6), (e - 12, 12, 1.6), (e - 11, 10, 1),
                          (e, 10, 2), (e, 5.6, .8), (e - 18, 5.6, .2), (e - 18, 0)], (0, B, 0)))
    w.add("dark", rod(e - 20, e - 9, B, 5.5, bevel=.2))
    # drum rear sight
    w.add("steel", plate(m((488, 94), (494, 70, 6), (512, 62, 6), (552, 80, 5), (556, 94)), -13, 13, 3))
    w.add("steel", lathe([(-9, 0), (-9, 12.5, 2), (9, 12.5, 2), (9, 0)], (X(526), Y(66), 0), "60", seg=36))
    w.add("accent", pin(X(526), Y(66), -13.6, 13.6, 4, 1.2))
    # grip frame: one moulded piece
    fr = m((404, 176, 5), (722, 176, 3), (722, 254, 5), (690, 258, 5), (590, 258, 6), (566, 300, 10), (548, 340, 14), (528, 410, 8), (444, 368, 8),
           (478, 316, 16), (512, 262, 12), (494, 220, 14), (404, 214, 7))
    w.add("grip", plate(fr, -18, 18, 7, depth=8))
    w.add("grip", loft([(X(552), Y(262), 21, 17, 13, 13, 66), (X(530), Y(306), 22, 20, 15, 15, 64), (X(508), Y(350), 23, 21, 15, 15, 63),
                        (X(490), Y(384), 25, 20, 14, 14, 62)], cap=(2, 5), k=7))
    gd = m.curve((572, 296), (586, 316), (618, 322), (652, 318), (668, 296), (680, 258))
    w.add("grip", plate(band(gd, 7), -9, 9, 2.6))
    tr = m.curve((612, 250), (614, 268), (610, 288), (622, 304), n=6)
    w.add("accent", plate(band(tr, [9 - 5 * i / (len(tr) - 1) for i in range(len(tr))], 1.6), -5, 5, 2), group="trigger")
    for s in (1, -1):
        lv = m((560, 186, 7), (572, 184, 7), (606, 222, 5), (598, 232, 5), (566, 204, 7))
        w.add("steel", side_plate(lv, 18, 3.6, s, 1.8), group="selector")
        w.add("accent", screw(X(571), Y(195), 21, 4.4, s), screw(X(704), Y(216), 18, 5, s))
        w.add("steel", screw(X(704), Y(242), 18, 4, s))
        w.add("furniture", side_plate(m((622, 196, 5), (686, 196, 5), (686, 236, 5), (622, 236, 5)), 17.6, 1.6, s, 1.6, sink=2))
    w.add("steel", plate(m((696, 256, 3), (716, 256, 3), (708, 284, 4), (698, 284, 4)), -6, 6, 1.8), group="release")
    # magazine well and curved magazine
    w.add("body", plate(m((718, 184, 3), (786, 184, 4), (786, 236, 5), (728, 256, 5), (718, 238, 4)), -18.5, 18.5, 3.4))
    for s in (1, -1):
        w.add("body", side_plate(m((734, 192, 6), (774, 192, 6), (772, 226, 6), (738, 230, 6)), 18.2, 2, s, 2, sink=2))
    f_ = m.curve((730, 240), (738, 300), (768, 390), (818, 486)); r_ = m.curve((778, 230), (786, 290), (816, 372), (862, 460))
    o = [(*f_[0][:2], 2), *f_[1:-1], (*f_[-1][:2], 4), (*r_[-1][:2], 4), *r_[1:-1][::-1], (*r_[0][:2], 2)]
    w.add("magazine", plate(o, -13, 13, 3.4), group="magazine")
    mix = lambda t, a, b: [tuple(np.array(p[:2]) * (1 - t) + np.array(q[:2]) * t) for p, q in zip(f_, r_)][a:b]
    for t in (.36, .72):
        w.add("magazine", plate(band(mix(t, 4, -3), 7, 3), -15.4, 15.4, 2.4, segs=3), group="magazine")
    p, q = np.array(f_[-1][:2]), np.array(r_[-1][:2]); d = (q - p) / np.linalg.norm(q - p); nn = np.array([d[1], -d[0]])
    w.add("magazine", plate([(*(p - d * 3 + nn * 5), 3), (*(q + d * 3 + nn * 5), 3), (*(q + d * 3 - nn * 5), 3), (*(p - d * 3 - nn * 5), 3)], -16.5, 16.5, 3), group="magazine")
    # sliding stock: two rails and a fat butt
    for z in (-17.5, 17.5):
        w.add("steel", loft([(X(110), Y(161), 8.4, 5, 4.4, 4.4), (X(402), Y(161), 8.4, 5, 4.4, 4.4)], cap=2, smooth=False, zc=z), group="stock")
    w.add("body", plate(m((352, 132, 6), (404, 132, 4), (404, 190, 6), (352, 186, 6)), -22, 22, 4))
    bt = m((66, 120, 8), (96, 114, 8), (136, 128, 8), (138, 168, 10), (112, 200, 14), (98, 262, 16), (90, 300, 8), (72, 310, 8), (52, 294, 8), (62, 200, 14))
    w.add("furniture", plate(bt, -21, 21, 7, depth=9), group="stock")
    w.sockets = dict(grip=(X(530), Y(310), 0), support=(X(955), Y(180), 0), muzzle=(e, B, 0), eject=(X(712), Y(120), 21),
                     magazine=(X(750), Y(245), 0), sight=(X(526), Y(52), 0))
    return w


# --------------------------------------------------------------------------- Remington 870
def remington870():
    w = Weapon("remington-870", "Remington 870")
    m = Map([20, 408, 625, 745, 935, 1175], [120, 430, 640, 690, 875, 1050], 70, 1.32, 0.80)
    X, Y = m.x, m.y
    mid = lambda a, b: (Y(a) + Y(b)) / 2
    hf = lambda a, b: (Y(a) - Y(b)) / 2
    # receiver: humped back, rounded top
    w.add("body", loft([(X(404), mid(76, 118), hf(76, 118), 17, 12, 6), (X(424), mid(64, 120), hf(64, 120), 19.5, 15, 6), (X(455), mid(56, 121), hf(56, 121), 21, 17, 6),
                        (X(500), mid(54, 121), hf(54, 121), 21, 17, 6), (X(560), mid(54, 121), hf(54, 121), 21, 17, 6), (X(622), mid(54, 121), hf(54, 121), 21, 17, 6)], cap=(3, 3), k=7))
    w.add("dark", side_plate(m((520, 62, 9), (614, 62, 7), (614, 86, 7), (532, 86, 9)), 20.4, 1.2, 1, .8, sink=6))
    w.add("steel", side_plate(m((527, 66, 7), (608, 66, 5), (608, 82, 5), (536, 82, 7)), 20.6, 2.6, 1, 1.8), group="bolt")
    w.add("accent", side_plate(m((556, 70, 3), (594, 70, 3), (594, 78, 3), (556, 78, 3)), 22.4, 1.8, 1, 1.4), group="bolt")
    w.add("steel", loft([(X(456), Y(52), 2.4, 6, 2, 2), (X(612), Y(52), 2.4, 6, 2, 2)], cap=1.5, smooth=False))
    for s in (1, -1):
        w.add("accent", screw(X(424), Y(101), 19.4, 5, s), screw(X(482), Y(101), 20.6, 4, s))
    w.add("body", plate(m((612, 58, 5), (640, 58, 5), (640, 120, 5), (612, 120, 5)), -20, 20, 4))
    # barrel over magazine tube
    e = X(1175)
    w.add("steel", lathe([(X(620), 0), (X(620), 15.5, 2), (X(660), 13.2, 6), (e, 13.2, 3), (e, 9.4, 1), (e - 30, 9.4, .2), (e - 30, 0)], (0, Y(70), 0), seg=44))
    w.add("dark", rod(e - 32, e - 16, Y(70), 9.2, bevel=.2))
    w.add("steel", lathe([(X(620), 0), (X(620), 12.4, 2), (X(1104), 12.4, 1.5), (X(1106), 14.4, 2), (X(1150), 14.4, 3.6), (X(1150), 0)], (0, Y(104), 0), seg=40))
    w.add("steel", plate(m((1056, 84, 3), (1088, 84, 3), (1088, 92, 3), (1056, 92, 3)), -9, 9, 2))
    w.add("steel", lathe([(X(1056), 0), (X(1056), 17, 2), (X(1088), 17, 2), (X(1088), 0)], (0, Y(70), 0), seg=40), lathe([(X(1056), 0), (X(1056), 16.4, 2), (X(1088), 16.4, 2), (X(1088), 0)], (0, Y(104), 0), seg=40))
    w.add("steel", plate(m((1112, 60), (1118, 46, 4), (1140, 44, 3), (1148, 60)), -4.5, 4.5, 1.8))
    w.add("accent", lathe([(0, 0), (0, 4.4, 2), (5, 4.4, 2), (5, 0)], (X(1130) - 2, Y(43), 0), "x", seg=20))
    # pump: fat ribbed walnut, slides on the tube
    p0, p1 = X(742), X(938)
    rows = []
    n = 9
    rows.append((p0 + 2, 22, 19))
    for i in range(n):
        a = p0 + 14 + (p1 - p0 - 30) * i / n; q = (p1 - p0 - 30) / n
        rows += [(a, 24.4, 24.6), (a + q * .22, 27, 27.6), (a + q * .72, 27, 27.6)]
    rows += [(p1 - 14, 24.4, 24.6), (p1 - 6, 24.4, 23.6)]
    w.add("furniture", loft([(x, Y(104) + 1.5, hy, hz, 13, 18) for x, hy, hz in rows], cap=(4, 5), smooth=False, k=7), group="pump")
    w.add("steel", lathe([(p1 - 6, 0), (p1 - 6, 19, 2), (p1 + 8, 19, 2.5), (p1 + 8, 0)], (0, Y(104), 0), seg=40), group="pump")
    for s in (1, -1):
        w.add("steel", side_plate([(X(630), Y(100), 2), (p0 + 8, Y(100), 2), (p0 + 8, Y(108), 2), (X(630), Y(108), 2)], 13, 3, s, 1.4), group="pump")
    # trigger group
    gd = m.curve((416, 118), (412, 136), (424, 150), (452, 154), (482, 146), (502, 122))
    w.add("steel", plate(band(gd, 6.6), -9.5, 9.5, 2.4))
    w.add("steel", plate(m((408, 114, 3), (516, 114, 3), (510, 126, 4), (412, 126, 4)), -13, 13, 3))
    tr = m.curve((446, 120), (448, 130), (442, 140), (433, 146), n=6)
    w.add("accent", plate(band(tr, [9 - 5 * i / (len(tr) - 1) for i in range(len(tr))], 1.6), -5, 5, 2), group="trigger")
    # walnut stock: one soft body with a pistol wrist, narrow at the receiver and fat at the pad
    top = m.curve((424, 74), (396, 77), (352, 86), (300, 93), (180, 96), (52, 100), n=6)
    low = m.curve((52, 229), (150, 198), (238, 168), (280, 160), (308, 172), n=6)
    knob = m((330, 190, 16), (352, 180, 14))
    neck = m.curve((366, 156), (384, 136), (424, 120), n=5)
    o = [(*top[0][:2], 3), *top[1:-1], (*top[-1][:2], 3), (*low[0][:2], 3), *low[1:-1], *knob, *neck[:-1], (*neck[-1][:2], 3)]
    body = plate(o, -21, 21, 12, depth=17, segs=7)
    wide = lambda x: float(np.interp(x, [X(52), X(200), X(340), X(424)], [1.1, 1.05, .9, .78]))
    body.moved(lambda p: np.array([p[0], p[1], p[2] * wide(p[0])]), lambda n: n)
    w.add("furniture", body, group="stock")
    w.add("accent", loft([(X(56), mid(99, 229), hf(99, 229), 23.6, 15, 15), (X(48), mid(99, 230), hf(99, 230), 23.6, 15, 15)], cap=1.2, smooth=False, k=7), group="stock")
    w.add("grip", loft([(X(47), mid(99, 231), hf(99, 231), 24, 15, 15), (X(24), mid(101, 234), hf(101, 234), 23.4, 15, 15)], cap=(1, 6), smooth=False, k=7), group="stock")
    w.sockets = dict(grip=(X(352), Y(120), 0), support=((p0 + p1) / 2, Y(120), 0), muzzle=(e, Y(70), 0), eject=(X(566), Y(74), 24),
                     magazine=(X(560), Y(122), 0), sight=(X(1130), Y(42), 0))
    return w


# ---------------------------------------------------------------------------- Desert Eagle
def desert_eagle():
    w = Weapon("desert-eagle", "Desert Eagle")
    m = Map([48, 520, 1145], [70, 520, 1040], 130, 1.08, 0.33)
    X, Y = m.x, m.y
    # fixed barrel: tall, with flat angled flanks and a top rail
    bar = m((512, 92, 3), (1128, 88, 4), (1146, 124, 5), (1134, 186, 4), (1118, 250, 6), (1062, 254, 4), (1058, 204, 2), (512, 204, 2))
    w.add("body", plate(bar, -14, 14, 6, depth=5), group="barrel")
    w.add("body", *rail(X(664), X(1112), Y(86), w=9.6, pitch=11.5, h=3.6), group="barrel")
    w.add("dark", lathe([(X(1140) - 8, 0), (X(1140) - 8, 7.4, .3), (X(1140) + .6, 7.4, .6), (X(1140) + .6, 0)], (0, Y(140), 0), seg=32), group="barrel")
    w.add("steel", lathe([(X(1140) - 9, 7.2, .3), (X(1140) - 9, 10.8, .5), (X(1140) + 1.6, 10.8, 1.6), (X(1140) + 1.6, 7.2, 1)], (0, Y(140), 0), seg=36), group="barrel")
    w.add("steel", plate(m((1070, 84), (1076, 70, 4), (1096, 66, 3), (1108, 84)), -3.6, 3.6, 1.4), group="barrel")
    w.add("accent", pin(X(1091), Y(73), -4.4, 4.4, 2.3, .8, 16), group="barrel")
    w.add("steel", pin(X(1096), Y(198), -14.6, 14.6, 4, 1.2, 20), group="barrel")
    # slide: big block at the back, long arms either side of the barrel
    sl = m((158, 190, 4), (164, 160, 5), (236, 72, 8), (516, 68, 6), (520, 116, 9), (540, 134, 8), (1026, 128, 5), (1044, 190, 4))
    w.add("body", plate(sl, -18.5, 18.5, 4), group="slide")
    for s in (1, -1):
        for i in range(8):
            x = 206 + i * 38
            w.add("body", side_plate(m((x, 182, 2), (x + 17, 182, 2), (x + 17 + 30, 96, 2), (x + 30, 96, 2)), 18.4, 2.2, s, 1.6, sink=2) if i > 3 else
                  side_plate(m((x, 182, 2), (x + 17, 182, 2), (x + 17 + 10, 152, 2), (x + 10, 152, 2)), 18.4, 2.2, s, 1.6, sink=2), group="slide")
        sf = m((232, 118, 9), (250, 90, 9), (286, 88, 9), (318, 74, 6), (344, 78, 6), (340, 108, 6), (300, 140, 6), (244, 136, 9))
        w.add("steel", side_plate(sf, 18.4, 4.2, s, 2), group="safety")
        w.add("accent", screw(X(262), Y(112), 21.8, 4.6, s), group="safety")
        w.add("body", side_plate(m((556, 144, 4), (1018, 138, 4), (1026, 180, 4), (556, 182, 4)), 18.2, 1.6, s, 1.6, sink=2), group="slide")
    w.add("dark", side_plate(m((404, 72, 4), (512, 72, 4), (508, 88, 3), (408, 88, 3)), 17.6, 1.1, 1, .5), group="slide")
    w.add("steel", plate(m((250, 72), (254, 54, 4), (288, 54, 4), (296, 72)), -12, -3.4, 1.6), plate(m((250, 72), (254, 54, 4), (288, 54, 4), (296, 72)), 3.4, 12, 1.6), group="slide")
    # hammer
    w.add("steel", plate(m((168, 190, 3), (150, 168, 4), (128, 150, 4), (130, 124, 5), (152, 118, 5), (170, 138, 5), (196, 180, 3)), -5.5, 5.5, 1.8), group="hammer")
    # frame with trigger guard
    fr = m((46, 240, 6), (72, 214, 8), (160, 196, 6), (1086, 190, 4), (1066, 254, 6), (770, 256, 24), (690, 272, 20), (650, 304, 14), (638, 386, 8),
           (500, 388, 10), (440, 400, 14), (420, 470, None), (402, 566, 8), (386, 590, 6), (90, 590, 8), (92, 540, 8), (206, 318, 16), (176, 290, 14), (118, 280, 14), (62, 284, 6))
    gh = m((452, 262, 12), (506, 236, 12), (590, 242, 12), (612, 282, 10), (608, 346, 10), (500, 350, 12), (456, 330, 14))
    w.add("body", plate(fr, -14, 14, 3.6, holes=[gh]))
    for x, y, r in ((436, 322, 5), (478, 226, 3.2)):
        for s in (1, -1):
            w.add("accent", screw(X(x), Y(y), 14, r, s))
    for s in (1, -1):
        w.add("steel", side_plate(m((556, 194, 3), (640, 194, 3), (644, 224, 4), (620, 250, 7), (596, 240, 6), (590, 216, 3), (556, 216, 3)), 14, 4, s, 1.8), group="release")
    tr = m.curve((520, 236), (494, 262), (484, 300), (508, 346), n=6)
    w.add("accent", plate(band(tr, [8.6 - 5 * i / (len(tr) - 1) for i in range(len(tr))], 1.4), -4.6, 4.6, 1.8), group="trigger")
    # wrap-around grip with thumb swell
    gp = m((256, 206, 7), (300, 206, 6), (312, 240, 5), (422, 244, 7), (398, 322, 8), (352, 570, 8), (84, 578, 8), (104, 498, 14), (206, 322, 14))
    w.add("grip", plate(gp, -20.5, 20.5, 6.5, depth=9))
    for s in (1, -1):
        w.add("accent", screw(X(278), Y(384), 20, 9.5, s))
        w.add("grip", screw(X(278), Y(384), 21.4, 6.2, s))
    # magazine base
    w.add("magazine", plate(m((80, 582, 5), (396, 582, 5), (414, 640, 6), (404, 680, 6), (164, 684, 7), (82, 632, 7)), -17, 17, 4), group="magazine")
    w.sockets = dict(grip=(X(260), Y(400), 0), support=(X(330), Y(470), 0), muzzle=(X(1142), Y(140), 0), eject=(X(456), Y(76), 14),
                     magazine=(X(240), Y(585), 0), sight=(X(270), Y(52), 0))
    return w


# -------------------------------------------------------------------------------- Karambit
def karambit():
    w = Weapon("karambit", "Karambit")
    m = Map([0, 560], [0, 560], 150, 1.0, 0.56, flip=560)
    X, Y = m.x, m.y
    spine = m.curve((316, 84), (262, 62), (196, 50), (128, 56), (72, 78), (28, 120), n=8)
    edge = m.curve((290, 186), (254, 146), (206, 114), (148, 100), (86, 104), (28, 120), n=8)
    w.add("body", blade(spine, edge, half=5.6), group="blade")
    for i, x in enumerate((258, 276)):
        w.add("dark", pin(X(x), Y(84 + i * 10), -5.9, 5.9, 3.0, .6, 20), group="blade")
    # tang that shows as a bright line around the handle, with a brass guard
    back = [(312, 82), (346, 110), (398, 146), (440, 194), (474, 252), (504, 306)]
    han = m((290, 196, 5), (278, 172, 5), (306, 84, 6)) + m.curve(*back)[1:-1] + m((506, 312, 6), (470, 318, 5), (430, 306, 4)) +         m.curve((430, 306), (418, 280), (398, 268), (392, 250), (380, 228), (358, 222), (354, 204), (340, 186), (318, 184), (290, 196))[1:-1]
    w.add("steel", plate(han, -4, 4, 1.6))
    hs = m((302, 188, 5), (296, 168, 5), (320, 100, 6)) + m.curve((322, 100), (350, 122), (396, 156), (434, 200), (466, 254), (490, 300))[1:-1] +         m((488, 304, 5), (464, 306, 5), (438, 296, 4)) + m.curve((438, 296), (426, 270), (408, 256), (402, 240), (390, 218), (368, 210), (362, 194), (346, 176), (322, 176), (302, 188))[1:-1]
    w.add("grip", plate(hs, -12.5, 12.5, 6, depth=8.5))
    w.add("accent", plate(m((276, 176, 5), (300, 78, 5), (322, 90, 5), (300, 190, 5)), -10.5, 10.5, 3.2))
    for x, y in ((350, 146), (398, 196), (438, 254)):
        for s in (1, -1):
            w.add("accent", screw(X(x), Y(y), 12.5, 5, s))
            w.add("dark", pin(X(x), Y(y), *((14, 14.6) if s > 0 else (-14.6, -14)), 2, .2, 16))
    # finger ring
    cx, cy = X(470), Y(346)
    R = [(cx + 27 * math.cos(a), cy + 27 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
    r = [(cx + 16.5 * math.cos(a), cy + 16.5 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    w.add("body", plate(R, -7, 7, 4.6, holes=[r], depth=6), group="ring")
    w.sockets = dict(grip=(X(395), Y(200), 0), ring=(cx, cy, 0), tip=(X(28), Y(118), 0))
    return w


# ---------------------------------------------------------------------------------- Mallet
def mallet():
    w = Weapon("mallet", "Workshop Mallet")
    # head: a turned barrel of oak between two brass bands, faced with painted caps
    prof = [(-74, 0), (-74, 39, 3), (-52, 42, 6), (0, 45, 40), (52, 42, 6), (74, 39, 3), (74, 0)]
    w.add("furniture", lathe(prof, (0, 0, 0), "x", seg=56))
    for s in (1, -1):
        b = [(s * 46, 0), (s * 46, 45.5, 2.4), (s * 60, 45, 2.4), (s * 60, 0)]
        w.add("accent", lathe(b if s > 0 else b[::-1], (0, 0, 0), "x", seg=56))
        c = [(s * 68, 0), (s * 68, 43, 3), (s * 88, 41, 7), (s * 90, 0)]
        w.add("body", lathe(c if s > 0 else c[::-1], (0, 0, 0), "x", seg=56))
        for a in range(0, 360, 60):
            p = pin(0, 0, 43.5, 47.6, 3.4, 1.4, 16)
            ca, sa = math.cos(math.radians(a + 30)), math.sin(math.radians(a + 30))
            R = lambda q, ca=ca, sa=sa: np.array([q[0], q[1] * ca - q[2] * sa, q[1] * sa + q[2] * ca])
            p.moved(lambda q, R=R, s=s: R(q) + np.array([s * 53, 0, 0]), R)
            w.add("steel", p)
    # handle
    w.add("furniture", loft([(0, 62, 14, 13, 11, 11, 90), (0, 0, 14, 13, 11, 11, 90), (0, -60, 14, 13, 11, 11, 90), (0, -100, 15, 14, 12, 12, 90)], cap=(4, 2), k=7))
    w.add("steel", plate([(-7, 58, 1), (7, 58, 1), (7, 68, 1), (-7, 68, 1)], -3, 3, 1))
    w.add("steel", loft([(0, -42, 19, 18, 15, 15, 90), (0, -52, 18, 17, 14, 14, 90)], cap=2.5, smooth=False, k=7))
    rows = []
    n = 11
    for i in range(n):
        y0 = -96 - i * 12.4
        rows += [(0, y0, 15.2, 14.4, 12, 12, 90), (0, y0 - 3.2, 18, 17, 14, 14, 90), (0, y0 - 9, 18, 17, 14, 14, 90)]
    rows.append((0, -96 - n * 12.4, 15.2, 14.4, 12, 12, 90))
    w.add("grip", loft(rows, cap=2, smooth=False, k=7))
    yb = -96 - n * 12.4
    w.add("accent", loft([(0, yb + 2, 20, 19, 16, 16, 90), (0, yb - 12, 21.5, 20.5, 17, 17, 90)], cap=5, smooth=False, k=7))
    R = [(17 * math.cos(a), yb - 28 + 17 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    r = [(10 * math.cos(a), yb - 28 + 10 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 32, endpoint=False)]
    w.add("steel", plate(R, -4, 4, 3, holes=[r], depth=3.6), group="ring")
    w.sockets = dict(grip=(0, -165, 0), tip=(90, 0, 0))
    return w


WEAPONS = {"mp5": mp5, "m4a1-s": m4a1s, "ak-47": ak47, "remington-870": remington870,
           "desert-eagle": desert_eagle, "karambit": karambit, "mallet": mallet}
