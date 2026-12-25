"""Workshop mallet: a rawhide-faced hammer from the clockmaker's bench, at true size."""
import math

import numpy as np

from kit import Weapon, lathe, loft, pin, plate
from parts import turned


def mallet():
    w = Weapon("mallet", "Workshop Mallet")
    # head: a turned walnut barrel, a cast collar at each end and faces of rolled hide
    w.add("furniture", lathe([(-40, 0), (-40, 31.4, .5), (-20, 33.6, 40), (0, 34.4, 60), (20, 33.6, 40), (40, 31.4, .5), (40, 0)], seg=72))
    for s in (1, -1):
        flip = lambda q: q if s > 0 else [(-x, *r) for x, *r in q][::-1]
        w.add("accent", lathe(flip([(36, 0), (36, 33.6, .6), (38.5, 34.6, .5), (40.5, 34.6, .5), (41.5, 33.7, .4), (54, 33.7, .4), (55, 34.8, .5), (58, 34.8, .7), (59, 33.4, .4), (59, 0)]), seg=72))
        # the hide is wound like a scroll, so its face shows the turns
        face = [(56, 0), (56, 32.2, .6), (68, 32.6, 3), (72, 30.6, 2.4)]
        r = 29.4
        while r > 3:
            face += [(72.6, r, .4), (72.6, r - 2.6, .4), (71.7, r - 3.0, 0)]
            r -= 3.5
        face += [(72.2, 0)]
        w.add("body", lathe(flip(face), seg=36))
        for k in range(8):
            nail = lathe([(33.0, 0), (33.0, 1.7, .1), (33.9, 1.7, .6), (34.5, .9, .5), (34.5, 0)], (s * 48, 0, 0), "y", seg=14)
            w.add("steel", turned(nail, k * 45 + 22.5, (0, 0, 0), "x"))
        w.mark("text", s, "FP WORKSHOP", 0, 4.4, 5.0, depth=.45)
        w.mark("text", s, "No. 7", 0, -5.4, 4.2, depth=.4)
        w.mark("star", s, -27, 0, 3.4, depth=.4)
        w.mark("star", s, 27, 0, 3.4, depth=.4)

    # hickory handle, oval, wedged into the head
    oval = lambda y, a, b, t=90: (0, y, a, b, min(a, b) * .96, min(a, b) * .96, t)
    w.add("magazine", loft([oval(38, 12.4, 9.6), oval(0, 12.0, 9.4), oval(-60, 11.6, 9.2), oval(-120, 12.4, 10.0)], cap=(1.6, 1), k=8, steps=3))
    w.add("steel", plate([(-9, 38, .4), (9, 38, .4), (9, 40.6, .4), (-9, 40.6, .4)], -1.3, 1.3, .3))
    w.add("steel", loft([oval(-32.5, 14.6, 12.2), oval(-39, 14.6, 12.2)], cap=1.0, smooth=False, k=8))
    # leather strip wound round the grip, each turn lying over the last
    rows, n, y0, pitch = [], 13, -112.0, 10.4
    for i in range(n):
        y = y0 - i * pitch
        g = 1.0 + 1.2 * math.sin(math.pi * i / (n - 1))
        rows += [oval(y, 13.2 + g, 10.8 + g), oval(y - 1.0, 14.5 + g, 12.1 + g), oval(y - pitch * .55, 14.7 + g, 12.3 + g), oval(y - pitch + .9, 14.0 + g, 11.6 + g)]
    rows = [(x, y, a, b, c, d, 90 + 7) for x, y, a, b, c, d, _ in rows]
    w.add("grip", loft(rows, cap=1.2, smooth=False, k=5))
    for s in (1, -1):
        for i in range(n):
            y = y0 - i * pitch - 7.6
            w.mark("line", s, [(-11 + k, y + k * -.12) for k in (0, 22)], .45, depth=.3)
    end = y0 - n * pitch
    for y in (y0 + 3.5, end - 1.0):  # waxed thread that ties the leather off
        for k in range(3):
            w.add("grip", loft([oval(y - k * 2.0, 13.9, 11.6), oval(y - k * 2.0 - .8, 13.9, 11.6)], cap=.5, smooth=False, k=5, capseg=2))
    w.add("magazine", loft([oval(end + 4, 13.2, 10.8), oval(end - 8, 13.6, 11.2)], cap=.5, smooth=False, k=8))
    w.add("accent", loft([oval(end - 8, 15.4, 13.2), oval(end - 17, 16.4, 14.2)], cap=(.8, 4), smooth=False, k=8))
    ring = lambda r, k: [(r * math.cos(a), end - 31 + r * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, k, endpoint=False)]
    w.add("steel", plate(ring(10.4, 40), -1.6, 1.6, 1.4, holes=[ring(7.4, 32)]), pin(0, end - 22.5, -2.6, 2.6, 3.2, .8, 18), group="ring")
    w.sockets = dict(grip=(0, -178, 0), tip=(72, 0, 0), ring=(0, end - 22, 0))
    return w
