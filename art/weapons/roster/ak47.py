"""AK-47, in its stamped-receiver form, at true size."""
import math

import numpy as np

from kit import Weapon, band, lathe, loft, pin, plate, rect, rod, skin
from parts import Ref, button, cartridge, rivet, screw, side_plate, steel_ribs, trigger, wall
from roster import ak47_inside as ak47_in


def ak47():
    w = Weapon("ak-47", "AK-47")
    m = Ref(132, 378, .2145)
    X, Y = m.x, m.y

    # ---- stamped receiver: a bent sheet box, slightly shallower at the front
    W = 15.9
    out = m((1242, 350, 2), (2360, 336, 1), (2372, 284, 2), (2447, 290, 2), (2447, 490, 2), (1242, 528, 2))
    # the right wall dips where the cases are thrown out, so a round in the chamber can be seen
    port = m((1242, 350, 2), (1985, 341, 3), (2010, 376, 4), (2225, 374, 4), (2250, 339, 3), (2360, 336, 1), (2372, 284, 2), (2447, 290, 2), (2447, 490, 2), (1242, 528, 2))
    for side, outline in ((-1, out), (1, port)):
        part = wall(outline, W - ak47_in.WALL, W, side, 1.0)
        w.add("body", part, inside=ak47_in.facing_in)
        part.tucked = True
    ak47_in.floor(w, m, W - ak47_in.WALL + .15)
    w.stands += [("base", plate(out, -W, W, 1.6)), ("base", plate(m((1262, 512), (2430, 478), (2430, 498), (1262, 540)), -W + 2.4, W - 2.4, 1.0))]
    for s in (1, -1):
        # pressed dimple over the magazine that keeps it from rocking
        w.add("body", side_plate([(X(2070) + 11 * math.cos(a) * (1.0) + (6 if math.cos(a) > 0 else -6), Y(442) + 4.6 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)], W, -.2, s, 1.8, sink=1.6), group="base")
        w.mark("slot", s, X(2070), Y(442), 15, 5.6, depth=1.1, soft=1.3, dirt=False)
        # rivets, each where the real one holds a trunnion or a guard
        for x, y, r in ((1318, 363, 2.9), (1434, 422, 2.9), (2172, 443, 2.8), (2320, 366, 2.9), (2397, 366, 2.9)):
            w.add("steel", rivet(X(x), Y(y), W, r, s, 1.5))
            w.mark("ring", s, X(x), Y(y), r + .7, depth=.18, width=.5)
        w.add("steel", button(X(1903), Y(421), W, 3.1, s, .7, .4))
        # flush axis pins and spot welds
        for x, y, r in ((1642, 484, 2.3), (1818, 456, 2.3), (1880, 486, 2.0)):
            w.mark("ring", s, X(x), Y(y), r, depth=.25, width=.35)
        for x in (1790, 1845, 1905, 2030, 2092, 2250):
            w.mark("ring", s, X(x), Y(396), 1.5, depth=.09, width=.7)
    # rear and front trunnion faces
    w.add("steel", plate(m((1236, 352, 1), (1262, 352, 1), (1262, 524, 1), (1236, 524, 1)), -W + .8, W - .8, .8))
    w.add("steel", plate(m((2352, 300, 1.5), (2445, 278, 2), (2445, 330, 1), (2352, 334, 1)), -W + .5, W - .5, 1.2))
    for s in (1, -1):
        w.mark("ring", s, X(2398), Y(312), 2.6, depth=.3, width=.5)

    # ---- dust cover: pressed sheet with a stepped side, a round roof and cross ribs
    x_rear, x_front = X(1268), X(2352)
    ribs = [X(1718), X(2016), X(2262)]

    def roof(x):
        return float(np.interp(x, [x_rear, X(1290), X(1318), X(1390), X(1412)], [9.5, 16.5, 22.5, 33.2, 34.2]))

    def cover_ring(x, grow=0.0, port=True):
        top, rib = roof(x), sum(math.exp(-((x - c) / 2.1) ** 4) for c in ribs) * 1.0
        slim = float(np.interp(x, [x_rear, X(1300), X(1390)], [13.6, 15.2, 16.0]))
        right = float(np.interp(x, [X(1972), X(1985), X(2005), X(2036)], [7.4, 17, 25, 28.8])) if port else 7.4
        sill = float(np.interp(x, [X(1590), X(1655)], [6.6, 11.6]))
        k = slim + .7
        left = [(-k, 6.8), (-k, 11.2), (-k + .9, 12.2), (-k + .9, 14.8), (-k + 1.1, 16.4)]
        rt = [(k, sill), (k, 13.4), (k - .9, 14.2), (k - .9, 15.2), (k - 1.1, 16.4)]
        shoulder = min(17.0, top - 3)
        n = 21
        dome = []
        for i in range(n):
            a = math.pi * (1 - i / (n - 1))
            c, s_ = math.cos(a), math.sin(a)
            e = 2 / 2.35
            dome.append(((slim - .9 + rib * .8) * math.copysign(abs(c) ** e, c), shoulder + (top - shoulder + rib) * abs(s_) ** e))
        pts = left + dome + rt[::-1]
        ceiling = top - 2.0
        pts = [(z, min(y, ceiling) if i < 5 or i >= 26 else y) for i, (z, y) in enumerate(pts)]
        # the ejection port cuts the right side away
        if right > 7.5:
            lim = right
            fix = []
            for z, y in pts:
                if z > 0 and y < lim:
                    # slide up the roof to the lip of the port
                    t = min(1.0, max(0.0, (lim - shoulder) / max(top - shoulder, .1)))
                    zz = (slim - .9) * (1 - t ** 2.35) ** (1 / 2.35) if lim > shoulder else slim - .9
                    fix.append((zz + .02 * (lim - y) * .1, lim))
                else:
                    fix.append((z, y))
            pts = fix
        pts = [(pts[0][0] + 2.4, pts[0][1]), *pts, (pts[-1][0] - 2.4, pts[-1][1])]  # the pressed edge turns in
        return [(x, y, z) for z, y in pts]

    xs = [x_rear, X(1275), X(1286), X(1300), X(1318), X(1345), X(1372), X(1390), X(1400), X(1412), X(1440), X(1590), X(1622), X(1655), X(1690)]
    for c in ribs:
        xs += [c - 3.4, c - 2.5, c - 1.9, c - 1.2, c, c + 1.2, c + 1.9, c + 2.5, c + 3.4]
    xs += [X(1965), X(1972), X(1979), X(1985), X(1995), X(2005), X(2020), X(2036), X(2120), x_front]
    xs = sorted(xs)
    sheet = skin([cover_ring(x) for x in xs], 46, caps=(True, False), closed=False)
    w.add("body", sheet, group="cover")
    ak47_in.lining(w, cover_ring, xs, sheet, keep=[X(q) for q in (1300, 1965, 1972, 1979, 1985, 1995, 2005, 2020, 2036)])  # its inside, seen through the port and once it is off
    # underside of the roof over the port, so it never looks straight through
    roof_below = skin([[(x, max(y - .9, 7.4), z * .94) for x, y, z in cover_ring(q, port=False) if z <= 9.5][::-1] for q in (X(1700), X(1985), X(2036), x_front - .5)], 60, caps=(False, False), closed=False, inward=True)
    w.add("dark", roof_below, group="cover")
    # rails inside, across the seam between cover and receiver, or a look from the side goes in at one seam and out at the other
    for z, end in ((-14.1, 2340), (13.1, 1650)):
        w.add("dark", plate(m((1300, 326, .1), (end, 326, .1), (end, 366, .1), (1300, 366, .1)), z, z + 1, .1, segs=1))
    w.add("body", side_plate(m((1345, 334, 1.2), (1592, 334, 1.2), (1592, 316, 1.2), (1345, 316, 1.2)), 15.6, 1.2, 1, .8, sink=1, back=True), group="cover")
    for s in (1, -1):
        w.add("body", side_plate(m((1390, 337, 1.8), (2330, 337, 1.8), (2330, 319, 1.8), (1390, 319, 1.8)) if s < 0 else m((1600, 296, .6), (1960, 296, .6), (1960, 290, .6), (1600, 290, .6)), 15.6, .9, s, .7, sink=1, back=True), group="cover")
    # recoil spring guide poking through the back of the cover: the catch you press to open it
    w.add("steel", plate([(x_rear - 4.4, 8.2, .8), (x_rear + 6, 8.2, .5), (x_rear + 6, 17.6, .5), (x_rear - 2.6, 17.6, 1.2)], -5.4, 5.4, .9), group="spring")
    for i in range(5):
        y = 9.4 + i * 1.7
        w.add("steel", plate([(x_rear - 5.2 + i * .34, y, .3), (x_rear - 3, y, .1), (x_rear - 3, y + .9, .1), (x_rear - 5.2 + i * .34, y + .9, .3)], -4.8, 4.8, .35), group="spring")
    ak47_in.spring(w, x_rear, X(1968))

    # ---- bolt carrier with its curved handle
    w.add("dark", plate(m((1980, 340), (2360, 336), (2360, 246), (1980, 246)), -11.0, 6.5, .3), group="blind")
    bolt = []
    for x, hy, hz, yc in ((X(1968), 9.2, 12.2, 20), (X(2336), 9.2, 12.2, 20), (X(2352), 8, 11, 20)):
        bolt.append((x, yc, hy, hz, 8, 4))
    w.add("bright", loft(bolt, cap=(1.5, 1.2), smooth=False), group="bolt")
    w.add("bright", side_plate(m((1990, 322, .8), (2230, 322, .8), (2214, 304, 1.5), (1990, 304, .8)), 12, .9, 1, .5), group="bolt")
    w.add("bright", plate(m((2262, 300, 2), (2352, 300, 2), (2352, 262, 3), (2300, 256, 4), (2272, 270, 4)), 6, 16.4, 1.6), group="bolt")
    hx, hy = X(2334), Y(281)
    ring = lambda z, r, dx, k: [(hx + dx + r * math.cos(a) * .88, hy + r * math.sin(a) * k, z) for a in np.linspace(0, 2 * math.pi, 18, endpoint=False)]
    w.add("steel", skin([ring(*q) for q in ((14, 5.6, 0, 1.25), (16.5, 4.5, 0, 1.2), (20, 3.9, -.3, 1.2), (25, 3.8, -1.2, 1.25), (30, 4.2, -2.6, 1.3), (34, 4.7, -3.6, 1.3), (36.4, 4.3, -4.1, 1.3), (37.6, 2.9, -4.3, 1.3), (37.9, 1.2, -4.3, 1.3))], 60), group="bolt")

    ak47_in.carrier(w, X(1968), X(2352), X(2290), X(3000))
    ak47_in.inside(w, m, X(2290), X(2358), W - ak47_in.WALL)

    # ---- rear sight block, leaf and slider
    blk = m((2358, 238, 1.5), (2374, 206, 1.5), (2392, 200, 1.5), (2560, 196, 2), (2640, 200, 3), (2647, 214, 2), (2647, 312, 1.5), (2446, 312, 1), (2446, 296, 1), (2358, 282, 1.5))
    w.add("steel", plate(blk, -12.8, 12.8, 1.5))
    for s in (1, -1):
        w.add("steel", side_plate(m((2380, 206, 1), (2550, 198, 1), (2560, 186, 1.5), (2546, 170, 3), (2530, 170, 3), (2520, 186, 1), (2380, 196, 1)), 5.6, 3.2, s, .7, sink=0, back=True))
        w.add("steel", button(X(2553), Y(176), 8.6, 1.7, s, .5, .3))
    leaf = m((2322, 184, .5), (2540, 182, .5), (2540, 172, .5), (2470, 168, .5), (2322, 170, .5))
    w.add("steel", plate(leaf, -5.5, 5.5, .5), group="sight")
    notch = [(-6.8, Y(192), .8), (6.8, Y(192), .8), (6.8, Y(146), 1.4), (1.0, Y(146), .3), (1.0, Y(158), .9), (-1.0, Y(158), .9), (-1.0, Y(146), .3), (-6.8, Y(146), 1.4)]
    p = plate(notch, X(2311), X(2325), .5)
    p.moved(lambda v: np.array([v[2], v[1], -v[0]]))
    w.add("steel", p, group="sight")
    w.add("steel", plate(m((2338, 190, 1), (2364, 190, 1), (2364, 160, 1.4), (2338, 160, 1.4)), -7.6, 7.6, .7), group="sight")
    for s in (1, -1):
        w.add("steel", lathe([(6.8, 0), (6.8, 3.7, .2), (10.6, 3.7, .5), (10.6, 0)], (X(2350), Y(168), 0), "z", seg=30, scallop=15, scallop_depth=.45) if s > 0 else
              lathe([(-10.6, 0), (-10.6, 3.7, .5), (-6.8, 3.7, .2), (-6.8, 0)], (X(2350), Y(168), 0), "z", seg=30, scallop=15, scallop_depth=.45), group="sight")
    for i in range(9):
        w.mark("line", "top", [(X(2380) + i * 3.1, -4.6), (X(2380) + i * 3.1, -1.2 if i % 2 else 0.2)], .28, depth=.12)
        if i % 2 == 0:
            w.mark("text", "top", str(8 - i if i < 8 else "D"), X(2380) + i * 3.1, 2.6, 2.4, depth=.14, turn=90)
    # gas tube lock lever, right side
    w.add("steel", rivet(X(2616), Y(187), 12.4, 6.2, 1, 2.4), button(X(2616), Y(187), 12.4, 4.2, -1, 1.0))
    w.add("steel", side_plate(m((2600, 176, 3), (2622, 204, 3), (2556, 236, 2), (2548, 252, 1.5), (2528, 250, 2), (2522, 238, 2), (2536, 214, 2)), 12.6, 1.7, 1, .7, back=True))
    w.mark("text", 1, "П", X(2532), Y(232), 3.2, depth=.2)

    # ---- upper handguard over the gas tube
    def arch(x, r, y0, yc):
        pts = [(-r, y0)] + [(r * math.cos(a), yc + r * 1.02 * math.sin(a)) for a in np.linspace(math.pi, 0, 19)] + [(r, y0)]
        return [(x, y, z) for z, y in pts]
    yc = Y(258)
    up = [(X(2692), 16.2), (X(2700), 17.0), (X(2780), 17.5), (X(2930), 17.7), (X(3080), 17.4), (X(3146), 16.9), (X(3154), 16.2)]
    w.add("furniture", skin([arch(x, r, Y(298) if 2 > abs(0) else 0, yc + (r - 17) * .2) for x, r in up], 50))
    for a, b, r in ((2650, 2694, 16.8), (3152, 3192, 17.2)):
        w.add("steel", skin([arch(X(a), r - .8, Y(300), yc), arch(X(a) + .9, r, Y(300), yc), arch(X(b) - .9, r, Y(300), yc), arch(X(b), r - .8, Y(300), yc)], 30))
    w.add("steel", rod(X(2640), X(3200), Y(256), 9.4, bevel=.6))
    # fluted front end of the gas tube
    w.add("steel", lathe([(X(3190), 0), (X(3190), 9.2, .6), (X(3240), 9.2, 1), (X(3247), 8.6, .6), (X(3385), 8.6, .6), (X(3392), 9.2, 1), (X(3441), 9.2, .5), (X(3441), 0)], (0, Y(256), 0)))
    for a in (0, 60, 120, 180, 240, 300):
        q = lathe([(X(3250), 0), (X(3250), 1.2, .6), (X(3258), 1.7, 1), (X(3376), 1.7, 1), (X(3384), 1.2, .6), (X(3384), 0)], (0, 0, 0), seg=10)
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        q.moved(lambda v, c=c, s_=s_: np.array([v[0], Y(256) + v[1] + 8.3 * s_, v[2] + 8.3 * c]), lambda n: n)
        w.add("steel", q)

    # ---- lower handguard with its palm swell, vents and retainer
    def hg(x, yt, yb, hz, rt, rb):
        return (X(x), (Y(yt) + Y(yb)) / 2, (Y(yt) - Y(yb)) / 2, hz, rt, rb)
    w.add("furniture", loft([hg(2452, 304, 496, 18.6, 3, 11), hg(2480, 303, 520, 20.6, 3, 13), hg(2520, 303, 533, 22.0, 3, 15), hg(2580, 304, 524, 22.4, 3, 15), hg(2640, 305, 508, 21.6, 3, 15),
                             hg(2720, 306, 501, 20.6, 3, 15), hg(2860, 306, 497, 20.2, 3, 15), hg(3020, 306, 490, 19.8, 3, 15), hg(3158, 306, 482, 18.8, 3, 14)], steps=4, cap=(1.4, 1.2)))
    w.add("dark", plate(m((2660, 316), (3152, 316), (3152, 296), (2660, 296)), -14.5, 14.5, .4))
    for s in (1, -1):
        for a in (2738, 2968):
            w.add("dark", side_plate(m((a, 292, 2.6), (a + 118, 292, 2.6), (a + 118, 318, 2.6), (a, 318, 2.6)), 17.2, .9, s, .3, sink=3))
        w.add("steel", button(X(3060), Y(482), 13.4, 1.6, s, 2.0, .4))
    w.add("steel", loft([hg(3160, 304, 478, 18.4, 3, 13), hg(3192, 304, 476, 18.0, 3, 13)], cap=.9, smooth=False))
    w.add("steel", plate(m((3190, 316, 1), (3236, 316, 1.5), (3236, 338, 1), (3190, 338, 1)), 3.6, 9.4, .8))

    # ---- barrel, gas block, front sight, cleaning rod, slant brake
    w.add("steel", lathe([(X(2640), 0), (X(2640), 9.4, .5), (X(3188), 9.4, .5), (X(3244), 9.4, .8), (X(3247), 7.3, .4), (X(4140), 7.3, .4), (X(4140), 0)], (0, 0, 0)))
    gb = m((3441, 222, .6), (3548, 222, 2), (3604, 300, 14), (3680, 334, 4), (3682, 420, 2), (3560, 420, 2), (3558, 336, 3), (3536, 312, 10), (3441, 298, .6))
    w.add("steel", plate(gb, -8.7, 8.7, 3.6, depth=4))
    w.add("steel", lathe([(X(3441), 0), (X(3441), 9.7, .5), (X(3452), 9.7, .4), (X(3453), 9.3, .3), (X(3548), 9.3, .6), (X(3562), 0, .3)], (0, Y(258), 0)))
    w.add("steel", lathe([(X(3558), 0), (X(3558), 9.6, .6), (X(3682), 9.6, .6), (X(3682), 0)], (0, 0, 0)))
    w.add("steel", plate(m((3560, 408, 1), (3682, 408, 1), (3682, 456, 1.4), (3640, 456, 1.4), (3636, 426, 2), (3560, 426, 1.4)), -4.6, 4.6, 1))
    for x in (3590, 3650):
        for s in (1, -1):
            w.add("steel", button(X(x), Y(398), 8.6, 1.5, s, .5, .25))
    fs = m((4016, 344, 2), (4024, 336, 1), (4046, 182, 2), (4058, 150, 3), (4108, 150, 3), (4117, 182, 2), (4124, 336, 1), (4132, 344, 2), (4132, 412, 2), (4122, 444, 2), (4050, 444, 5), (4030, 412, 6))
    hole = m((4046, 310, 1.6), (4056, 264, 2.2), (4108, 264, 2.2), (4112, 310, 1.6))
    w.add("steel", plate(fs, -5.0, 5.0, 1.3, holes=[hole]))
    w.add("steel", lathe([(X(4016), 0), (X(4016), 9.6, .7), (X(4130), 9.6, .7), (X(4130), 0)], (0, 0, 0)))
    cy, ro, ri = 41.6, 8.4, 5.7
    A = np.linspace(math.radians(90 + 36), math.radians(360 + 90 - 36), 30)
    ears = [(ro * math.cos(a), cy + ro * math.sin(a), None if 0 < i < 29 else 1.0) for i, a in enumerate(A)] + [(ri * math.cos(a), cy + ri * math.sin(a), None if 0 < i < 29 else 1.0) for i, a in reversed(list(enumerate(A)))]
    e = plate(ears, X(4048), X(4114), .9)
    e.moved(lambda v: np.array([v[2], v[1], -v[0]]))
    w.add("steel", e, group="front-sight")
    w.add("steel", lathe([(cy - 8, 0), (cy - 8, 2.6, .3), (cy - 3.4, 2.6, .5), (cy - 3.2, 1.15, .2), (cy + 3.2, 1.0, .2), (cy + 3.2, 0)], (X(4082), 0, 0), "y"), group="front-sight")
    for s in (1, -1):
        w.add("steel", button(X(4078), Y(226), 5.0, 4.9, s, .55, .3))
        w.mark("line", s, [(X(4078), Y(226) - 4), (X(4078), Y(226) + 4)], .5, depth=.25)
        w.add("steel", button(X(4040), Y(396), 9.2, 1.5, s, .5, .25), button(X(4106), Y(396), 9.2, 1.5, s, .5, .25))
    w.add("steel", pin(X(4128), Y(334), -1.6, 1.6, 2.4, .5, 14), rod(X(4118), X(4140), Y(332), 1.9, bevel=.5))
    # cleaning rod under the barrel
    w.add("steel", lathe([(X(3190), 0), (X(3190), 2.5, .4), (X(4040), 2.5, .4), (X(4046), 3.4, .4), (X(4088), 3.4, .7), (X(4088), 0)], (0, Y(439), 0)))
    # brake: threaded collar, body and slanted lip
    w.add("steel", lathe([(X(4132), 0), (X(4132), 9.9, .5), (X(4142), 9.9, .4), (X(4143), 8.8, .3), (X(4150), 8.8, .3), (X(4151), 10.9, .7), (X(4222), 10.9, .5), (X(4222), 6.2, .4), (X(4180), 6.2, .3), (X(4180), 0)], (0, 0, 0)), group="brake")
    rows = []
    for t in np.linspace(0, 1, 7):
        r_ = []
        for a in np.linspace(math.radians(200 + 10), math.radians(330), 17):
            tip = X(4220) + (X(4285) - X(4220)) * t * max(0, -math.sin(a)) ** .8
            r_.append((tip, 10.7 * math.sin(a), 10.7 * math.cos(a)))
        rows.append(r_)
    inner = [[(x, y * .64, z * .64) for x, y, z in r_] for r_ in rows]
    lip = [o + i[::-1] for o, i in zip(rows, inner)]
    w.add("steel", skin(lip, 40, caps=(False, True)), group="brake")
    w.add("dark", rod(X(4150), X(4186), 0, 6.1, bevel=.2), group="brake")

    # ---- pressed steel magazine
    s_ = 1.8333
    rear = [(1060 * s_, 268 * s_), (1066 * s_, 300 * s_), (1090 * s_, 420 * s_), (1160 * s_, 560 * s_), (1245 * s_, 650 * s_), (1330 * s_, 712 * s_)]
    front = [(1207 * s_, 268 * s_), (1211 * s_, 300 * s_), (1231 * s_, 352 * s_), (1282 * s_, 450 * s_), (1343 * s_, 520 * s_), (1417 * s_, 583 * s_)]
    r_, f_ = m.curve(*rear), m.curve(*front)
    mix = lambda t, a=0, b=99: [tuple(np.array(p_[:2]) * (1 - t) + np.array(q_[:2]) * t) for p_, q_ in zip(f_, r_)][a:b]
    body = [(*r_[0][:2], 1), *r_[1:-1], (*r_[-1][:2], 2), (*f_[-1][:2], 2), *f_[1:-1][::-1], (*f_[0][:2], 1)]
    w.add("magazine", plate(body, -12.2, 12.2, 2.4), group="magazine")
    fb = mix(.0) + mix(.36)[::-1]
    for s in (1, -1):
        w.add("magazine", side_plate([(p_[0], p_[1], None if 0 < i % len(f_) < len(f_) - 1 else 1.5) for i, p_ in enumerate(mix(.03, 6) + mix(.35, 6)[::-1])], 12.2, .9, s, .9, sink=1), group="magazine")
        w.add("magazine", *steel_ribs([mix(t, 5 if t > .4 else 7, -7) for t in (.47, .61, .75, .88)], 12.1, s, 3.0, 1.1), *steel_ribs([mix(t, 9, -9) for t in (.15,)], 13.0, s, 3.0, .9), group="magazine")
        for k in (-5, -3):
            a, b = np.array(mix(.12)[k]), np.array(mix(.86)[k])
            w.add("magazine", *steel_ribs([[tuple(a + (b - a) * t) for t in np.linspace(0, 1, 6)]], 12.1, s, 2.6, 1.0), group="magazine")
    # floor plate with its rolled lip, and the stiffening spine down the back
    a, b = np.array(f_[-1][:2]), np.array(r_[-1][:2])
    d = (b - a) / np.linalg.norm(b - a); nn = np.array([d[1], -d[0]])
    if nn[1] > 0:
        nn = -nn
    w.add("magazine", plate([(*(a - d * 1.6 - nn * 2.4), .6), (*(b + d * 1.6 - nn * 2.4), .6), (*(b + d * 1.6 + nn * 1.4), .6), (*(a - d * 1.6 + nn * 1.4), .6)], -13.6, 13.6, .8), group="magazine")
    w.add("magazine", plate(band([(p_[0] - 1.2, p_[1] - .8) for p_ in mix(1.0, 2, -1)], 2.6, 1), -4.2, 4.2, 1), group="magazine")
    w.mark("ring", 1, *(a + (b - a) * .5 - nn * 14), 2.4, depth=.2, width=.4)
    # feed lips and the top round, seen while reloading
    tx0, tx1 = r_[0][0], f_[0][0]
    for s in (1, -1):
        w.add("magazine", side_plate([(tx0 + 1, Y(494), .8), (tx1 - 9, Y(494), .8), (tx1 - 13, Y(456), 2), (tx0 + 1, Y(452), 1)], 9.6, 1.8, s, .7, sink=1.2, back=True), group="magazine")
    w.add("steel", plate([(tx0 - 3.4, Y(500), 1), (tx0 + 3, Y(500), 1), (tx0 + 3, Y(478), 1), (tx0 - 3.4, Y(482), 1.6)], -5, 5, .8), plate([(tx1 - 3, Y(500), .6), (tx1 + 2.6, Y(500), .8), (tx1 + 2.6, Y(482), 1.6), (tx1 - 3, Y(480), .6)], -5, 5, .8), group="magazine")
    brass, tip = cartridge(tx1 - tx0 - 5, (tx1 - tx0 - 5) * .69, 5.5, 4.3, 3.95, tx0 + 2.4, Y(470), 0)
    w.add("accent", brass, group="rounds")
    w.add("accent", tip, group="rounds")

    # ---- trigger group
    guard = m.curve((1590, 512), (1580, 590), (1592, 640), (1630, 680), (1700, 688), (1780, 686), (1816, 672), (1826, 640), n=6)
    w.add("steel", plate(band(guard, 2.4, .8), -6.2, 6.2, .8))
    w.add("steel", plate(m((1572, 508, 1), (1640, 508, 1), (1640, 520, 1), (1572, 524, 1)), -8, 8, .8), plate(m((1812, 508, 1), (1914, 504, 1), (1914, 640, 2), (1900, 648, 3), (1826, 648, 2), (1812, 560, 1)), -8.6, 8.6, 1.4))
    for s in (1, -1):
        w.add("steel", button(X(1874), Y(604), 8.6, 1.8, s, .6, .3))
        w.add("steel", rivet(X(1604), Y(511), 7.0, 1.6, s, .8))
    w.add("steel", plate(m((1892, 520, 1), (1912, 520, 1), (1912, 620, 2), (1902, 700, 3), (1888, 706, 1.4), (1876, 690, 1.5), (1890, 620, 4)), -4.4, 4.4, 1.2), group="release")
    tr = m.curve((1650, 500), (1642, 540), (1648, 590), (1668, 626), (1698, 648), n=6)
    w.add("steel", trigger(tr, 6.6, 3.4, 3.4), group="trigger")

    # ---- safety lever: a long stamped arm with a stiffening flange and a finger tab
    lev = m((1534, 360, 6), (1562, 384, 9), (1570, 418, 8), (1534, 434, 9), (1496, 424, 9), (1486, 392, 9), (1504, 364, 7))
    w.add("steel", side_plate(lev, W, 2.6, 1, .8), group="selector")
    arm = m((1556, 366, 5), (1660, 306, 3), (1995, 300, 1.5), (2002, 334, 1.5), (1900, 352, 3), (1560, 434, 6), (1534, 436, 6))
    w.add("steel", side_plate(arm, W, 1.5, 1, .7, back=True), group="selector")
    w.add("steel", side_plate(m((1536, 441, 1), (1536, 433, .6), (1904, 349, 1), (2000, 330, .6), (2002, 338, .6), (1906, 358, 1)), W, 3.6, 1, .8, sink=1.6), group="selector")
    w.add("steel", side_plate(m((1915, 302, 1), (1964, 300, 1), (1970, 332, 1), (1915, 342, 1)), W + 1.4, 1.1, 1, .5, sink=1), group="selector")
    w.add("steel", button(X(1531), Y(394), W + 2.4, 5.6, 1, 1.4, .7), button(X(1531), Y(394), W + 3.4, 3.4, 1, 1.4, .5), group="selector")
    w.add("steel", button(X(1531), Y(394), W, 4.2, -1, .7, .4))

    # ---- moulded pistol grip with chequered panels
    gr = [(1452, 526, 28.4, 12.4, 5, 5, 90), (1450, 560, 28.0, 13.4, 6, 6, 88), (1444, 596, 24.6, 13.6, 8, 8, 80), (1428, 640, 20.4, 13.2, 10, 10, 72), (1410, 700, 18.8, 13.2, 11, 11, 70),
          (1384, 780, 18.4, 13.6, 11, 11, 70), (1358, 860, 18.8, 14.2, 11.5, 11.5, 70), (1342, 916, 19.6, 14.6, 11.5, 11.5, 70), (1332, 950, 19.8, 14.4, 11.5, 11.5, 72)]
    w.add("grip", loft([(X(x), Y(y), h, z, a_, b_, t) for x, y, h, z, a_, b_, t in gr], steps=3, cap=(.8, 5)))
    for s in (1, -1):
        pan = m((1388, 664), (1478, 664), (1492, 690), (1408, 930), (1330, 920), (1316, 900))
        w.mark("checker", s, pan, 1.9, depth=.42, turn=20)
        w.mark("outline", s, pan, 1.0, depth=.35)
    w.add("steel", rivet(X(1330), Y(972), 0, .1, 1, .1))

    # ---- laminated stock, tang screws, steel butt plate
    st = [(1246, 352, 536, 14.6, 5, 8), (1262, 354, 540, 15.4, 6, 9), (1330, 374, 566, 16.2, 9, 11), (1100, 0, 0, 0, 0, 0)]
    prof = [(1244, 350, 538, 14.8, 6, 8), (1200, 356, 548, 15.6, 8, 10), (1130, 376, 566, 16.2, 11, 12), (1040, 398, 592, 17.0, 13, 13), (944, 412, 620, 17.8, 14, 14), (880, 404, 640, 18.4, 14, 14), (800, 394, 664, 18.8, 14, 14),
            (640, 392, 710, 19.4, 13.5, 13.5), (440, 392, 766, 19.9, 13, 13), (260, 394, 814, 20.2, 12.5, 12.5), (178, 395, 834, 20.2, 12, 12)]
    w.add("furniture", loft([(X(x), (Y(a_) + Y(b_)) / 2, (Y(a_) - Y(b_)) / 2, z, rt, rb) for x, a_, b_, z, rt, rb in prof], steps=3, cap=(.6, .4)), group="stock")
    bp = [(178, 394, 836, 20.3, 12, 12), (164, 394, 837, 20.4, 12, 12), (146, 397, 838, 20.2, 12, 12), (134, 404, 838, 19.6, 12, 12)]
    w.add("steel", loft([(X(x), (Y(a_) + Y(b_)) / 2, (Y(a_) - Y(b_)) / 2, z, rt, rb) for x, a_, b_, z, rt, rb in bp], smooth=False, cap=(.8, .4)), group="stock")
    w.add("steel", plate(m((1140, 371, 1), (1200, 352.5, 2), (1240, 346, .6), (1240, 366, 1), (1140, 392, 1)), -6, 6, .6), group="stock")
    # sling swivel on the toe
    w.add("steel", plate(m((520, 744, 2), (620, 716, 2), (628, 730, 2), (524, 760, 2)), -5, 5, 1), group="stock")
    loop = m.curve((548, 752), (520, 790), (556, 818), (620, 800), (630, 764), (606, 736), n=6)
    w.add("steel", plate(band(loop, 2.6, 1), -8, -5.4, 1), plate(band(loop, 2.6, 1), 5.4, 8, 1), group="stock")

    # ---- markings: made-up proof marks and a made-up number
    w.mark("text", -1, "FP-47  0318", X(2290), Y(470), 3.4, depth=.22)
    w.mark("text", -1, "KAL. 7,62", X(2230), Y(392), 3.0, depth=.18)
    w.mark("text", 1, "АВ", X(1960), Y(420), 3.4, depth=.22)
    w.mark("text", 1, "ОД", X(1960), Y(466), 3.4, depth=.22)
    w.mark("line", 1, [(X(1920), Y(429)), (X(1944), Y(429))], .6, depth=.2)
    w.mark("line", 1, [(X(1920), Y(478)), (X(1944), Y(478))], .6, depth=.2)
    w.mark("star", -1, X(2398), Y(470), 2.4, depth=.25)

    w.sockets = dict(grip=(X(1400), Y(720), 0), support=(X(2830), Y(420), 0), muzzle=(X(4222), 0, 0), eject=(X(2160), Y(280), 14),
                     magazine=((tx0 + tx1) / 2, Y(505), 0), sight=(X(2318), Y(150), 0), charge=(hx - 3, hy, 32), trigger=(X(1652), Y(590), 0),
                     cover=((x_rear + x_front) / 2, 26, 0), spring=(x_rear, 14, 0), carrier=((X(1968) + X(2352)) / 2, 20, 0))
    ak47_in.chambered(w, X(2290))
    w.opened = dict(cover=(0, 500, 0), spring=(0, 1000, 0), bolt=(0, 1500, 0), chambered=(0, 2000, 0), blind=(0, -500, 0))
    return w
