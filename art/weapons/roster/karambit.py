"""Karambit: a full-tang claw knife with a finger ring, at true size."""
import math

import numpy as np

from kit import Weapon, blade, plate, rod
from parts import Ref, hexnut, side_plate


def karambit():
    w = Weapon("karambit", "Karambit")
    m = Ref(560, 400, .355, flip=True)
    X, Y = m.x, m.y
    cx, cy = X(492), Y(352)
    circle = lambda r, n: [(cx + r * math.cos(a), cy + r * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]

    # ---- blade: hollow ground, with a swedge along the back
    spine = m.curve((306, 88), (258, 64), (196, 50), (128, 56), (72, 80), (26, 126), n=9)
    edge = m.curve((288, 176), (252, 142), (206, 114), (148, 101), (86, 106), (26, 126), n=9)
    w.add("body", blade(spine, edge, half=2.7, grind=.40, thin=.12, false_edge=.16))
    # ---- tang, with grip notches along the spine for the thumb
    notch, back = [], m.curve((306, 88), (322, 98), (340, 110), (358, 122), n=6)
    for i in range(len(back) - 1):
        a, b = np.array(back[i][:2]), np.array(back[i + 1][:2])
        d = (b - a) / np.linalg.norm(b - a); n = np.array([d[1], -d[0]])
        n = n if n[1] > 0 else -n
        notch += [(*a, .15), (*(a + (b - a) * .55), .15), (*(a + (b - a) * .60 - n * .9), .15), (*(a + (b - a) * .97 - n * .9), .15)]
    arc = [(cx + 18.6 * math.cos(math.radians(a)), cy + 18.6 * math.sin(math.radians(a)), None) for a in range(88, 389, 6)]  # all the way round the ring
    han = [(X(288), Y(176), 1.5), (X(296), Y(120), 3)] + notch + m.curve((358, 122), (402, 150), (440, 194), (466, 246), (488, 296), n=6) + arc + \
        m.curve((441, 326), (430, 306), (418, 282), (398, 270), (392, 250), (380, 230), (358, 224), (353, 206), (340, 190), (318, 188), (300, 196), (290, 190), n=4)
    w.add("body", plate(han, -2.7, 2.7, .7, holes=[circle(13.4, 56)]))

    # ---- scales: milled composite over thin liners
    hs = m((306, 184, 5), (308, 150, 12), (330, 112, 9)) + m.curve((334, 113), (360, 131), (398, 156), (432, 200), (458, 250), (474, 286), n=5)[1:-1] + m((474, 296, 6), (460, 312, 6), (446, 310, 4)) + \
        m.curve((446, 310), (432, 294), (420, 272), (402, 260), (397, 242), (384, 220), (362, 214), (358, 197), (344, 180), (322, 180), n=4)[1:-1]
    grown = plate(hs, -3.5, 3.5, .3)
    c = np.mean([p[:2] for p in hs], 0)
    grown.moved(lambda v: np.array([c[0] + (v[0] - c[0]) * 1.012, c[1] + (v[1] - c[1]) * 1.012, v[2]]), lambda n: n)
    w.add("accent", grown)
    for s in (1, -1):
        w.add("grip", side_plate(hs, 3.4, 4.3, s, 2.4, sink=.4, segs=4))
        pan = m((330, 170, 3), (334, 128, 4), (396, 166, 8), (430, 210, 8), (456, 274, 5), (446, 288, 4), (428, 262, 6), (408, 246, 4), (398, 224, 6), (372, 202, 4), (356, 178, 6))
        w.mark("stripes", s, pan, 2.1, depth=.55, turn=62)
        w.mark("outline", s, pan, .6, depth=.35)
        for x, y in ((337, 148), (400, 200), (450, 285)):
            w.add("steel", *hexnut(X(x), Y(y), 7.5, 3.1, s, .55, .3))
            w.mark("ring", s, X(x), Y(y), 3.7, depth=.35, width=.5)
        # maker's marks and a slot that lightens the blade
        w.mark("text", s, "FISTFUL", X(236), Y(92), 3.1, depth=.16, turn=(16 if s > 0 else -16))
        w.mark("text", s, "440C", X(214), Y(104), 1.8, depth=.14, turn=(12 if s > 0 else -12))
    w.sockets = dict(grip=(X(395), Y(206), 0), ring=(cx, cy, 0), tip=(X(28), Y(124), 0))
    return w
