"""M4A1-S: the carbine with its carry handle, ribbed handguard and a long suppressor, at true size."""
import math

import numpy as np

from kit import Weapon, band, lathe, loft, pin, plate, rod, skin
from parts import Ref, block, button, cartridge, column, lying, picatinny, rivet, screw, side_plate, steel_ribs, trigger, wall
from roster import ar15


def m4a1s():
    w = Weapon("m4a1-s", "M4A1-S")
    m = Ref(30, 395, .2325, tilt=.0132)
    X, Y = m.x, m.y

    # What swings up when the rear pin is out: everything in the group "upper", and with it these.
    w.rides = {"upper": ar15.UPPER}
    PIVOT, PIN = (X(1742), Y(476, 1742)), (X(990), Y(482, 990))
    seam = lambda x: Y(455.6, 30 + x / m.mm)

    # ---- upper receiver: a round tube with flat sides below and a rail on top, hollow and open below
    px0, px1 = X(1335), X(1705)
    r, top = 15.4, 21.9
    a = [r * math.sin(t) for t in np.radians(np.linspace(-62, 44, 13)) if r * math.sin(t) < -3]
    edge = lambda y: (math.sqrt(r * r - y * y), y)
    lo = -2.6
    flank = lambda y: (max(edge(y)[0], 10.8), y)   # The tube narrows again towards the seam: no further than its wall is thick.

    def side(x, hi=9.0):
        """One side of the outline, from below up to the port and from there to the top."""
        return ([(11.3, seam(x)), (11.3, -15.6), *map(flank, a), edge(lo)],
                [edge(hi), edge(min(r * .69, max(hi + .1, r * .62))), (10.7, 11.6), (10.7, top)])

    def upper(x, gap, port=None):
        """The whole outline at x, outside and inside. port: only what is above the ejection port, open up to this height."""
        low, high = side(x)
        left = [(-z, y) for z, y in [*low, *high]]
        right = side(x, port)[1] if port else low + high
        return [(x, y, z) for z, y in right + left[::-1] + ar15.hollow(seam(x), gap, port)]

    def below(x, gap):
        """The strip of the right side below the port."""
        inner = [(ar15.BORE * math.cos(t), ar15.BORE * math.sin(t)) for t in np.linspace(math.asin(lo / ar15.BORE), math.asin(-math.sqrt(1 - (gap / ar15.BORE) ** 2)), 5)]
        return [(x, y, z) for z, y in side(x)[0] + inner + [(gap, seam(x))]]

    CLOSED, REAR, WELL = .01, 8.4, 9.9   # half the width of the opening below
    corner = ((0, 5.0), (1.0, 8.4), (2.6, 9.9), (4.6, 10.4))
    lug = PIN[0] + 8.5
    w.add("body", skin([upper(X(868), CLOSED), upper(lug, CLOSED)], 34), skin([upper(lug, REAR), upper(px0, REAR)], 34),
          skin([upper(px0 + dx, WELL, hi) for dx, hi in corner] + [upper(px1 - dx, WELL, hi) for dx, hi in corner[::-1]], 34),
          skin([below(px0, WELL), below(px1, WELL)], 34), skin([upper(px1, CLOSED), upper(X(1758), CLOSED)], 34), group="upper", inside=ar15.inward)
    ar15.lugs(w, PIVOT, PIN, "upper")
    ar15.chamber(w, px1 + 1.6, px1 - 38, "upper")
    w.add("body", *picatinny(X(955), X(1752), 31.0), group="upper")
    # raised frame around the port and the seam between the receivers
    for s in (1, -1):
        w.add("body", side_plate(m((868, 446, .4), (1758, 446, .4), (1758, 456, .4), (868, 456, .4)), 11.3, .5, s, .3, sink=1, back=True), group="upper")
    # forward assist: housing that grows out of the receiver, and its ribbed button
    ay, az = Y(384, 1000), 19.4
    def outside(part):
        """Cut flat where it would reach into the bore."""
        return part.moved(lambda v: np.array([v[0], v[1], max(v[2], 13.3)]), lambda n: n)
    w.add("body", outside(lathe([(X(888), 0), (X(888), 8.0, .8), (X(1060), 8.0, 2), (X(1150), 5.6, 8), (X(1215), 0, 6)], (0, ay, az))), group="upper")
    w.add("steel", outside(lathe([(X(858), 0), (X(858), 6.6, 1.4), (X(884), 7.0, .5), (X(884), 5.2, .3), (X(896), 5.2)], (0, ay, az), corners=1)), group="assist")
    for i in range(5):
        w.add("steel", plate([(X(856), ay - 4.4 + i * 2.0, .3), (X(866), ay - 4.4 + i * 2.0, .1), (X(866), ay - 3.6 + i * 2.0, .1), (X(856), ay - 3.6 + i * 2.0, .3)], az - 4.2, az + 4.2, .25), group="assist")
    # case deflector
    w.add("body", skin([[(X(1222), Y(p, 1222), z) for p, z in ((376, 13), (292, 13), (300, 14), (366, 15))],
                        [(X(1262), Y(p, 1262), z) for p, z in ((382, 13), (286, 11), (300, 19.4), (364, 22.4))],
                        [(X(1300), Y(p, 1300), z) for p, z in ((368, 13), (284, 11), (298, 20.4), (350, 22.8))],
                        [(X(1338), Y(p, 1338), z) for p, z in ((330, 13), (284, 11), (296, 15.4), (322, 16.2))]], 30), group="upper")
    # bolt carrier: the notches in the port are what the forward assist pushes on
    nose = ar15.carrier(w, X(868) + 3.2, px1 - 12, px1 + 1, (px0, px1))
    for x, y in ((1462, 356), (1546, 344), (1546, 370)):
        w.add("dark", button(X(x), Y(y, x), 12.0, 1.3, 1, .75, .15), group="bolt")
    # dust cover hanging open on its hinge rod
    hy = Y(405, 1520)
    w.add("steel", rod(X(1312), X(1772), hy, 1.7, 14.6, .4), group="cover")
    w.add("steel", rod(X(1470), X(1560), hy, 2.6, 14.6, .5), group="cover")
    cov = lambda a, b, c, d, r: [(X(a), Y(b, 1520), r), (X(c), Y(b, 1520), r), (X(c), Y(d, 1520), r), (X(a), Y(d, 1520), r)]
    w.add("steel", plate(cov(1336, 412, 1704, 500, 2.4), 13.6, 15.0, .5), group="cover")
    for a, b in ((1346, 1484), (1556, 1696)):
        w.add("steel", side_plate(cov(a, 422, b, 492, 2.6), 15.0, .8, 1, .5, sink=.6), group="cover")
    w.add("steel", plate(cov(1500, 432, 1540, 484, 1.0), 14.4, 17.2, .7), rod(X(1503), X(1537), Y(446, 1520), 1.8, 17, .5), group="cover")

    # ---- charging handle
    cy = 25.4
    t = [(X(890), 0, 0), (X(890), -21, 2.2), (X(922), -23, 1.6), (X(930), -13, 2), (X(962), -9, 2), (X(1010), -7.2, 1), (X(1010), 7.2, 1), (X(962), 9, 2), (X(930), 13, 2), (X(922), 18, 1.6), (X(890), 17, 2.2)]
    w.add("body", lying(plate(t, cy - 4.6, cy + 3.8, 1.0)), group="charge")
    w.add("body", plate([(X(896), 16.5, 2), (X(896), 21.5, 0), (X(1000), 21.5, 0), (X(1000), 14.2, 0), (X(910), 14.2, 2)], -6.2, 6.2, .6), group="charge")
    ar15.handle_arm(w, X(990), nose)
    # latch, left side, with grip lines
    w.add("steel", lying(plate([(X(884), 14.5, 1), (X(884), 25.5, 1.6), (X(902), 27, 1.2), (X(944), 17.5, 2), (X(1000), 12.5, 1), (X(1000), 9.5, 1), (X(930), 11, 1)], cy - 3.2, cy + 2.6, .7)), group="charge")
    for i in range(5):
        w.add("steel", plate([(X(886) + i * 1.7, cy - 2.6, .1), (X(886) + i * 1.7 + .8, cy - 2.6, .1), (X(886) + i * 1.7 + .8, cy + 2.0, .1), (X(886) + i * 1.7, cy + 2.0, .1)], -27.4 + i * .9, -24 + i * .4, .2), group="charge")

    # ---- lower receiver
    H = 11.4
    low = m((900, 455, 1), (1760, 455, 2), (1764, 494, 5), (1716, 510, 5), (1712, 684, 1), (1392, 758, 1), (1390, 640, 1), (1388, 612, 1), (964, 612, 1), (960, 588, 10), (922, 548, 10), (862, 543, 4), (862, 470, 2))
    # Two walls, and between them the floors under three pockets: for the lock and the rear lug, for the magazine, for the front lug.
    under, y0 = PIN[1] - 7.6, PIVOT[1] - 6.4
    lock, lug0, lug1, well_back = -41.0, PIN[0] - 11, PIN[0] + 12, X(1398) - 4.6
    w.add("body", *(wall(low, 10.0, H, s) for s in (1, -1)), inside=ar15.facing_in)
    w.add("body", block([(X(900), Y(455, 900)), (X(862), Y(470, 862), 2), (X(862), Y(543, 862), 4), (X(922), Y(548, 922), 10), (X(960), Y(588, 960), 10), (X(964), Y(612, 964), 1), (X(1388), Y(612, 1388), 1), (X(1390), Y(640, 1390), 1), (X(1392), Y(758, 1392), 1),
                         (X(1712), Y(684, 1712), 1), (X(1716), Y(510, 1716), 5), (X(1763), y0 - .4, 1), (X(1763), y0), (PIVOT[0] - 5.9, y0), (PIVOT[0] - 5.9, seam(PIVOT[0]) - .4), (PIVOT[0] - 7.6, seam(PIVOT[0]) - .4), (PIVOT[0] - 7.6, -60), (X(1398) - 1, -60), (X(1398) - 1, seam(well_back) - .6),
                         (well_back, seam(well_back) - .6), (well_back, lock), (lug1, lock), (lug1, under), (lug0, under), (lug0, seam(lug0))], -10.0, 10.0, ends=(False, False)), inside=True)
    for s in (1, -1):
        w.add("body", block([(lug0, under), (lug1, under), (lug1, lock), (well_back, lock), (well_back, seam(well_back) + .15), (lug0, seam(lug0) + .15)], *sorted((s * 8.6, s * 10.0))), inside=True)
        w.add("body", block([(lug0, under), (lug1, under), (lug1, seam(lug1) + .15), (lug0, seam(lug0) + .15)], *sorted((s * 6.5, s * 8.6))), inside=True)
    ar15.lock(w, (X(1318), Y(522, 1318)), (X(1218), Y(560, 1218)), (X(1085), Y(536, 1085)), lock)
    # the ring that the buffer tube screws into, and the skirt of the upper receiver in front of it
    ring = X(868) - .2
    w.add("body", lathe([(ring - 4, 12.4), (X(846), 12.4), (X(846), 17.2, 1.2), (ring, 17.2, .3), (ring, 12.8, .5), (ring - 4, 12.4)], (0, .4, 0), corners=1))
    ar15.buffer(w, ring)
    arc = np.radians(np.linspace(51, -231, 22))
    w.add("body", skin([[(x, .4 + R * math.sin(t), R * math.cos(t)) for t in arc] + [(x, .4 + 14.6 * math.sin(t), 14.6 * math.cos(t)) for t in arc[::-1]] for x, R in ((X(868), 17.2), (X(903), 17.2), (X(907), 16.9), (X(940), 14.7))], 30), group="upper")
    well = m((1428, 516, 2), (1708, 516, 2), (1708, 684, 1), (1410, 756, 1))
    w.add("body", *(wall(well, 10.8, 12.9, s, 1.0) for s in (1, -1)))
    lip = m((1396, 742, 1.2), (1722, 664, 1.2), (1724, 682, 1.4), (1400, 760, 1.4))
    w.add("body", plate(lip, -14.2, 14.2, 1.3))
    w.add("dark", plate(m((1424, 748), (1700, 680), (1700, 690), (1424, 760)), -10.4, 10.4, .2))
    for s in (1, -1):
        # reinforcing step at the back of the well
        w.add("body", side_plate(m((1406, 500, 2), (1462, 500, 4), (1452, 610, 3), (1440, 652, 5), (1428, 610, 3), (1406, 594, 3)), H, 2.4, s, 1.6))
        w.add("body", side_plate(m((1716, 458, 2), (1758, 458, 3), (1758, 494, 5), (1716, 500, 3)), H, 1.2, s, .8, back=True))
        w.add("steel", rivet(X(1742), Y(476, 1742), H + 1, 5.0, s, 1.6))
        w.mark("ring", s, X(1190), Y(560, 1190), 2.0, depth=.25, width=.35)
    # right side: magazine button inside its fence, rear pin, selector end, pins
    w.add("body", side_plate(m((1332, 502, 2), (1420, 502, 2), (1420, 596, 2), (1332, 596, 3)), H, 2.5, 1, 1.0, holes=[m((1346, 514, 4), (1408, 514, 4), (1408, 584, 4), (1346, 584, 4))]))
    w.add("steel", side_plate(m((1358, 524, 3.6), (1396, 524, 3.6), (1396, 574, 3.6), (1358, 574, 3.6)), H, 2.6, 1, .8), group="catch")
    for i in range(4):
        w.add("steel", side_plate([(X(1362), Y(532 + i * 11, 1377), .2), (X(1392), Y(532 + i * 11, 1377), .2), (X(1392), Y(536 + i * 11, 1377), .2), (X(1362), Y(536 + i * 11, 1377), .2)], H + 2.6, .5, 1, .25, sink=.4), group="catch")
    w.add("steel", rivet(X(990), Y(482, 990), H, 5.8, 1, 2.6), lathe([(-H - 1.5, 0), (-H - 1.5, 3.0, .5), (H + .5, 3.0)], (*PIN, 0), "z", seg=16), group="takedown")
    w.add("steel", button(X(1085), Y(536, 1085), H, 5.2, 1, .9, .4))
    w.mark("line", 1, [(X(1072), Y(530, 1072)), (X(1088), Y(537, 1088))], .9, depth=.35)
    for x, y, r in ((1218, 560, 2.3), (1318, 522, 2.3)):
        for s in (1, -1):
            w.add("steel", button(X(x), Y(y, x), H, r, s, .5, .25))
    # left side: rear pin, selector lever, bolt catch, magazine catch
    w.add("steel", lathe([(-H - 1.2, 3.1), (-H - 1.2, 5.4, .5), (-H + 1.5, 5.4)], (*PIN, 0), "z"))
    sx, sy = X(1085), Y(536, 1085)
    w.add("steel", button(sx, sy, H, 6.2, -1, 2.6, .8), side_plate([(sx - 3.6, sy - 4.2, 3), (sx + 5, sy - 3.4, 3), (sx + 23, sy + 1.6, 2), (sx + 23, sy + 6.6, 2), (sx + 4, sy + 5, 4), (sx - 4, sy + 4.2, 3)], H, 3.4, -1, 1.1), group="selector")
    for i in range(6):
        w.add("steel", side_plate([(sx + 11 + i * 1.9, sy + 0.2 + i * .35, .1), (sx + 11.9 + i * 1.9, sy + .3 + i * .35, .1), (sx + 11.9 + i * 1.9, sy + 4.6 + i * .2, .1), (sx + 11 + i * 1.9, sy + 4.5 + i * .2, .1)], H + 3.4, .45, -1, .2, sink=.4), group="selector")
    bx = X(1400)
    w.add("steel", side_plate([(bx - 3.6, Y(470, 1400), 1.2), (bx + 5.6, Y(470, 1400), 1.2), (bx + 5.6, Y(506, 1400), 2), (bx + 3, Y(556, 1400), 2), (bx - 3, Y(556, 1400), 2), (bx - 3.6, Y(500, 1400), 2)], H + .4, 2.6, -1, .9),
          side_plate([(bx - 5.4, Y(462, 1400), 2), (bx + 7.4, Y(462, 1400), 2), (bx + 7.4, Y(496, 1400), 2), (bx - 5.4, Y(496, 1400), 2)], H + 2.0, 2.4, -1, 1.0), group="bolt-catch")
    for i in range(5):
        y = Y(468, 1400) - i * 1.45
        w.add("steel", side_plate([(bx - 4.4, y - .7, .1), (bx + 6.4, y - .7, .1), (bx + 6.4, y, .1), (bx - 4.4, y, .1)], H + 4.4, .45, -1, .2, sink=.4), group="bolt-catch")
    w.add("steel", side_plate(m((1352, 530, 3.4), (1450, 522, 3.4), (1450, 556, 3.4), (1352, 562, 3.4)), H + .8, 1.8, -1, .8), group="catch")
    # markings, all made up
    for text, y, h in (("M4A1-S", 552, 4.4), ("CAL. 5,56 MM", 580, 3.2), ("FP 0417-S", 604, 3.2)):
        w.mark("text", -1, text, X(1580), Y(y, 1580), h, depth=.22)
    w.mark("star", -1, X(1580), Y(638, 1580), 3.4, depth=.22)
    for text, x, y in (("SAFE", 1150, 541), ("SEMI", 1085, 497), ("AUTO", 1018, 541)):
        w.mark("text", 1, text, X(x), Y(y, x), 2.5, depth=.2)
        w.mark("text", -1, text, X(2170 - x), Y(y - (12 if text != "SEMI" else 4), x), 2.5, depth=.2)
    w.mark("text", 1, "C", X(1098), Y(310, 1098), 2.6, depth=.2)
    w.mark("text", 1, "A", X(1152), Y(310, 1152), 2.6, depth=.2)

    # trigger guard and trigger
    guard = m((1130, 608, 1), (1404, 606, 1), (1404, 752, 3), (1384, 756, 3), (1160, 752, 4), (1130, 742, 3))
    w.add("body", plate(guard, -6.4, 6.4, 1.2, holes=[m((1156, 622, 7), (1240, 614, 1), (1340, 614, 1), (1394, 640, 8), (1398, 716, 5), (1376, 735, 2), (1180, 735, 6), (1156, 712, 7))]))
    for s in (1, -1):
        w.add("body", side_plate(m((1130, 608, 1), (1172, 608, 3), (1160, 660, 6), (1170, 742, 4), (1132, 742, 2)), 6.4, 3.0, s, 1.2, back=True))
        w.add("steel", button(X(1386), Y(736, 1386), 6.2, 2.2, s, .8, .3))
        w.mark("ring", s, X(1150), Y(728, 1150), 1.2, depth=.4, width=.5)
    tr = m.curve((1262, 596), (1236, 618), (1218, 652), (1222, 690), (1246, 722), n=6)
    w.add("steel", trigger(tr, 5.6, 3.0, 3.6), group="trigger")

    # ---- moulded pistol grip with one finger rest
    gr = [(1046, 612, 19.6, 11.8, 5, 5, 90), (1042, 660, 20.4, 13.0, 7, 7, 82), (1010, 742, 21.2, 14.6, 10, 9, 66), (970, 820, 22.0, 15.2, 11, 10, 61), (928, 890, 22.2, 15.4, 11, 10, 60),
          (890, 955, 22.8, 15.6, 11, 10, 60), (866, 1000, 23.6, 15.8, 11, 10, 62), (858, 1034, 24.0, 15.4, 11, 10, 66)]
    w.add("grip", loft([(X(x), Y(y, x), h, z, a, b, t_) for x, y, h, z, a, b, t_ in gr], steps=2, cap=(.8, 2.4)))
    for x, y, r, h in ((1070, 850, 7.0, 10.6), (1056, 836, 7.6, 11.4), (1050, 862, 7.4, 11.4)):
        w.add("grip", pin(X(x), Y(y, x), -h, h, r, 5.2, 18))
    pan = m((952, 742), (1034, 768), (1050, 800), (944, 1004), (812, 986), (816, 950))
    for s in (1, -1):
        w.mark("checker", s, pan, 1.6, depth=.38, turn=-14, cross=62)

    # ---- carry handle with its rear sight
    out = m((948, 262, .6), (950, 238, 2), (984, 142, 3), (1004, 132, 2), (1122, 126, 2), (1146, 66, 6), (1180, 60, 6), (1560, 86, 10), (1704, 100, 12), (1754, 132, 8), (1757, 262, .8))
    gap = m((1204, 202, 4), (1196, 150, 7), (1226, 113, 9), (1640, 114, 12), (1700, 134, 12), (1714, 202, 5))
    w.add("body", plate(out, -8.0, 8.0, 2.4, holes=[gap]), group="handle")
    foot = lambda a, b: m((a, 210, 2), (b, 210, 2), (b, 262, 1.4), (a, 262, 1.4))
    for s in (1, -1):
        w.add("body", side_plate(m((952, 226, 1), (1757, 214, 1), (1757, 250, .8), (952, 258, .8)), 8.0, 3.0, s, .9, back=True), group="handle")
        for a, b in ((1128, 1244), (1640, 1757)):
            w.add("body", side_plate(foot(a, b), 9.0, 4.4, s, 1.3, back=True), group="handle")
    for x in (1186, 1700):
        w.add("steel", *screw(X(x), Y(232, x), 13.2, 3.8, 1, 1.0, 40, .8), group="handle")
        kn = lathe([(-23.5, 0), (-23.5, 7.4, .9), (-15.6, 7.4, .6), (-15.6, 4.4, .3), (-12.6, 4.4), (-12.6, 0)], (X(x), Y(232, x), 0), "z", scallop=20, scallop_depth=.45, seg=40, corners=1)
        w.add("steel", kn, group="handle")
    # sight housing: two ears around the aperture, wheels for height and windage
    for s in (1, -1):
        w.add("body", side_plate(m((1002, 138, 2), (1002, 56, 4), (1016, 42, 4), (1096, 40, 5), (1128, 66, 5), (1132, 138, 2)), 5.8, 6.6, s, 1.1, sink=0, back=True), group="handle")
    w.add("body", plate(m((1000, 142, 1), (1128, 138, 1), (1128, 104, 1), (1000, 104, 1)), -11.8, 11.8, .8), group="handle")
    w.add("body", plate(m((984, 208, 1), (1130, 206, 1), (1130, 196, 1), (984, 196, 1)), -11.4, 11.4, .7), plate(m((1108, 208, 1), (1136, 208, 1), (1136, 134, 1), (1108, 134, 1)), -11.4, 11.4, .7), plate(m((968, 208, 1), (996, 208, 1), (1004, 134, 1), (990, 134, 1)), -11.4, 11.4, .7), group="handle")
    ex, ey = X(1056), Y(178, 1056)
    w.add("steel", lathe([(ey - 2.9, 0), (ey - 2.9, 13.4, .6), (ey + 2.9, 13.4, .6), (ey + 2.9, 0)], (ex, 0, 0), "y", scallop=22, scallop_depth=.5, seg=44, corners=1), group="handle")
    kx, ky = X(1056), Y(94, 1056)
    w.add("steel", lathe([(12, 0), (12, 8.6, .4), (15.6, 8.6, .5), (15.6, 9.6, .4), (20.4, 9.6, .8), (20.4, 5, .5), (19.6, 4.6, .3), (19.6, 0)], (kx, ky, 0), "z", scallop=16, scallop_depth=.5, seg=32), *screw(kx, ky, 19.6, 3.2, 1, .8, 70, .8), group="handle")
    w.add("steel", button(kx, ky, 12.2, 4.6, -1, 1.4, .5), group="handle")
    ap = lathe([(-1.2, 1.5), (-1.2, 5.0, .4), (1.4, 5.0, .4), (1.4, 1.5, .2), (-1.2, 1.5)], (X(1070), Y(74, 1070), 0))
    w.add("steel", ap, plate(m((1064, 138, .3), (1076, 138, .3), (1076, 88, .3), (1064, 88, .3)), -4.0, 4.0, .3), group="handle")
    for i in range(9):
        w.mark("line", 1, [(X(1010) + i * 1.5, Y(146, 1010)), (X(1010) + i * 1.5, Y(150 + 4 * (i % 2 == 0), 1010))], .22, depth=.12, reach=2)

    # ---- delta ring and handguard
    dr = [(X(1762), 0, 0), (X(1762), 20, .5), (X(1784), 20, .3), (X(1785), 27.6, .8)]
    for i in range(5):
        x = X(1792) + i * 2.75
        r = 27.4 - i * .48
        dr += [(x, r, 0), (x + .5, r - .6, None), (x + 1.1, r - .6, None), (x + 1.6, r, 0)]
    w.add("steel", lathe(dr + [(X(1858), 24.6, .8), (X(1862), 21, .5), (X(1880), 21)], (0, 0, 0), seg=32, corners=1), group="upper")
    hx0, hx1, n = X(1873), X(2590), 12
    A = [math.radians(d) for d in (0, 4.5, 7, 9, 20, 32, 45, 58, 70, 80, 90, 100, 110, 122, 135, 148, 160, 171, 173, 175.5)]
    A = A + [a + math.pi for a in A]

    def guard_ring(x, lift):
        k = (x - hx0) / (hx1 - hx0)
        hh, hz = 34.6 - 1.4 * k, 31.0 - 1.0 * k
        ring = []
        for a in A:
            c, s = math.cos(a), math.sin(a)
            q = abs(math.degrees(math.atan2(abs(s), abs(c))))
            up = 0 if q < 7.5 else lift if q > 8.5 else lift * .1
            ex_ = 2 / 2.12
            ring.append((x, (hh + up) * math.copysign(abs(s) ** ex_, s), (hz + up - (.9 if q < 2 else 0)) * math.copysign(abs(c) ** ex_, c)))
        return ring
    rg, pitch = [guard_ring(hx0, -5.0), guard_ring(hx0 + .9, -1.6), guard_ring(hx0 + 2.4, -.2)], (hx1 - hx0 - 7) / n
    for i in range(n):
        a, b = hx0 + 3.4 + i * pitch + .9, hx0 + 3.4 + (i + 1) * pitch - .9
        rg += [guard_ring(a, 0), guard_ring(a + 1.0, 1.2), guard_ring(b - 1.0, 1.2), guard_ring(b, 0)]
    rg += [guard_ring(hx1 - 2.0, -.4), guard_ring(hx1 - .7, -2.2), guard_ring(hx1, -6.0)]
    w.add("furniture", skin(rg, 40), group="upper")
    w.add("steel", lathe([(X(2582), 0), (X(2582), 23.5, .5), (X(2598), 23.5, 1.2), (X(2604), 19, 1), (X(2622), 19, 1), (X(2622), 0)], (0, 0, 0), seg=32, corners=1), group="upper")

    # ---- barrel and front sight tower
    w.add("steel", lathe([(X(2600), 0), (X(2600), 9.2), (X(2990), 9.2, 1.5), (X(3012), 7.4, 1.5), (X(3108), 7.4, .3), (X(3109), 9.4, .4), (X(3260), 9.4), (X(3260), 0)], (0, 0, 0), corners=1), group="upper")
    fs = m((2624, 316, 2), (2624, 276, 3), (2752, 96, 4), (2776, 100, 1), (2816, 100, 1), (2826, 112, 2), (2834, 318, 2))
    tri = m((2668, 262, 3), (2752, 136, 4), (2800, 136, 3), (2806, 262, 3))
    w.add("steel", plate(fs, -5.0, 5.0, 1.5, holes=[tri]), group="upper")
    for s in (1, -1):
        w.add("steel", side_plate(m((2752, 122, 2), (2768, 62, 4), (2788, 52, 5), (2812, 54, 4), (2822, 76, 3), (2826, 122, 2)), 3.6, 3.2, s, .8, sink=0, back=True), group="upper")
        for x in (2650, 2812):
            w.add("steel", button(X(x), Y(401, x), 6.2, 1.8, s, .7, .3), group="upper")
        w.add("steel", button(X(2700), Y(290, 2700), 4.6, 2.6, s, .6, .4), group="upper")
    w.add("steel", lathe([(Y(120, 2795), 0), (Y(120, 2795), 2.4, .3), (Y(88, 2795), 2.4, .4), (Y(86, 2795), 1.0, .2), (Y(60, 2795), .9, .2), (Y(60, 2795), 0)], (X(2795), 0, 0), "y"), group="front-sight")
    for a, b in ((2622, 2680), (2784, 2838)):
        w.add("steel", lathe([(X(a), 0), (X(a), 12.0, 1.0), (X(b), 12.0, 1.0), (X(b), 0)], (0, 0, 0), corners=1), group="upper")
        w.add("steel", plate(m((a, 390, 1), (b, 390, 1), (b, 412, 2), (a, 412, 2)), -6.2, 6.2, 1.2), group="upper")
    # gas tube collar, sling swivel and lug under the tower
    w.add("steel", plate(m((2700, 330, 1), (2760, 330, 1), (2760, 392, 1), (2700, 392, 1)), -10.4, 10.4, 1.4), group="upper")
    w.add("steel", plate(m((2786, 410, 1), (2832, 410, 1), (2840, 424, 1), (2868, 424, 1.6), (2868, 446, 1.6), (2830, 448, 1), (2822, 464, 1.6), (2788, 464, 1.6)), -4.8, 4.8, 1.0), group="upper")
    w.add("steel", plate(m((2626, 412, 2), (2664, 412, 2), (2662, 452, 4), (2634, 456, 4)), -4.2, 4.2, 1.0, holes=[m((2636, 430, 1.4), (2652, 430, 1.4), (2650, 446, 1.4), (2638, 446, 1.4))]), group="upper")

    # ---- suppressor: locking collar, tube with two rolled seams, crowned front cap
    s0, R = X(3140), 18.6
    sup = [(s0, 0), (s0, 12.5, .8), (s0 + 4, 12.5, .4), (s0 + 4, 15.8, .8), (s0 + 20, 15.8, .8), (s0 + 20, 14.4, .3), (s0 + 22, 14.4, .3), (s0 + 22, R - 1.2, .8), (s0 + 27, R, 2)]
    L = s0 + 186
    for x in (s0 + 34, L - 26):
        sup += [(x, R, 0), (x + .4, R - .6, None), (x + 1.4, R - .6, None), (x + 1.8, R, 0)]
    sup += [(L - 3.2, R, 2.4), (L, R - 3.4, .8), (L, 11, .6), (L - 2.4, 9.4, .6), (L - 2.4, 4.4, .5), (L - 26, 4.2), (L - 26, 0)]
    w.add("steel", lathe(sup, (0, 0, 0), seg=36, corners=1), group="suppressor")
    for i in range(24):
        a = 2 * math.pi * i / 24
        q = plate([(s0 + 6, -.55, .3), (s0 + 18, -.55, .3), (s0 + 18, .55, .3), (s0 + 6, .55, .3)], 15.4, 16.5, .35, segs=1)
        c, s = math.cos(a), math.sin(a)
        q.moved(lambda v, c=c, s=s: np.array([v[0], v[1] * c + v[2] * s, v[2] * c - v[1] * s]))
        w.add("steel", q, group="suppressor")
    for i in range(6):
        a = 2 * math.pi * i / 6 + .3
        w.add("dark", lathe([(L - 1, 0), (L - 1, 1.3, .1), (L + .12, 1.3, .1), (L + .12, 0)], (0, 13.4 * math.sin(a), 13.4 * math.cos(a)), seg=12), group="suppressor")
    w.add("accent", lathe([(s0 + 29, R - .2), (s0 + 29, R + .35, .2), (s0 + 32.4, R + .35, .2), (s0 + 32.4, R - .2)], (0, 0, 0), seg=36, corners=1), group="suppressor")
    for s in (1, -1):
        w.mark("text", s, "S-556  QUIET", s0 + 78, 1.6, 4.2, depth=.16, reach=9)
        w.mark("text", s, "FIRE ONLY WITH COLLAR LOCKED", s0 + 78, -3.4, 2.2, depth=.12, reach=9)

    # ---- magazine: pressed aluminium
    rear = [(1398, 470), (1404, 640), (1414, 780), (1432, 880), (1466, 1030), (1516, 1216)]
    front = [(1694, 470), (1696, 600), (1704, 700), (1718, 850), (1750, 1000), (1790, 1146)]
    r_, f_ = m.curve(*rear), m.curve(*front)
    mix = lambda t, a=0, b=99: [tuple(np.array(p[:2]) * (1 - t) + np.array(q[:2]) * t) for p, q in zip(f_, r_)][a:b]
    body = [(*r_[0][:2], 1), *r_[1:-1], (*r_[-1][:2], 2), (*f_[-1][:2], 2), *f_[1:-1][::-1], (*f_[0][:2], 1)]
    w.add("magazine", plate(body, -10.4, 10.4, 2.2), group="magazine")
    for s in (1, -1):
        w.add("magazine", side_plate([(*p, None if 0 < i < 30 else 1.2) for i, p in enumerate(mix(.035, 10) + mix(.24, 10)[::-1])], 10.4, .8, s, .7, sink=1), group="magazine")
        w.add("magazine", *steel_ribs([mix(t, 10, -2) for t in (.52, .78, .87)], 10.35, s, 2.0, .85), group="magazine")
        w.add("magazine", side_plate([(*p, None if 0 < i < 30 else 1.2) for i, p in enumerate(mix(.92, 10) + mix(.985, 10)[::-1])], 10.4, .7, s, .6, sink=1), group="magazine")
    a, b = np.array(f_[-1][:2]), np.array(r_[-1][:2])
    d = (b - a) / np.linalg.norm(b - a); nn = np.array([d[1], -d[0]])
    nn = -nn if nn[1] > 0 else nn
    w.add("steel", plate([(*(a - d * 1.6 - nn * 1.0), .5), (*(b + d * 1.6 - nn * 1.0), .5), (*(b + d * 1.6 + nn * 1.8), .5), (*(a - d * 1.6 + nn * 1.8), .5)], -11.6, 11.6, .7), group="magazine")
    w.mark("text", -1, "30", *(a + (b - a) * .55 - nn * 9), 4.0, depth=.15, turn=-16)
    tx0, tx1 = r_[0][0], f_[0][0]
    for s in (1, -1):
        w.add("magazine", side_plate([(tx0 + 1, Y(480, 1400), .8), (tx1 - 14, Y(480, 1400), .8), (tx1 - 17, Y(452, 1400), 2), (tx0 + 1, Y(448, 1400), 1)], 8.4, 1.3, s, .6, sink=1.0, back=True), group="magazine")
    brass, tip = cartridge(tx1 - tx0 - 7, (tx1 - tx0 - 7) * .78, 4.8, 3.2, 2.85, tx0 + 3, Y(458, 1500), 2.2)
    w.add("accent", brass, group="rounds")
    w.add("copper", tip, group="rounds")
    w.add("dark", block([(tx0 + 1.5, Y(470, 1398) - 1), (tx1 - 1.5, Y(470, 1694) - 1), (tx1 - 1.5, Y(470, 1694) + .3), (tx0 + 1.5, Y(470, 1398) + .3)], -8.2, 8.2), group="magazine", inside=True)
    for s in (1, -1):  # the lips that hold the rounds down
        w.add("magazine", block([(tx0 + 1, Y(452, 1400) + .2), (tx1 - 18, Y(452, 1560) + .6), (tx1 - 18, Y(452, 1560) + 1.5), (tx0 + 1, Y(452, 1400) + 1.1)], *sorted((s * 6.4, s * 9.4))), group="magazine", inside=True)
    for zone, part in zip(("accent", "copper"), ar15.cartridge(tx0 + 3, Y(458, 1500) - 4.8, -3.4)):
        w.add(zone, part, group="rounds", inside=True)  # the next one, on the other side
    ar15.chambered(w, px1 + 1, 46)

    # ---- buffer tube, castle nut and sliding stock
    w.add("body", lathe([(X(700), 0), (X(700), 14.8), (X(860), 14.8), (X(860), 0)], (0, 0, 0)))
    w.add("steel", lathe([(X(797), 0), (X(797), 17.0, .5), (X(804), 17.0, .4), (X(804), 17.8, .4), (X(838), 17.8, .6), (X(838), 0)], (0, 0, 0), seg=48, scallop=8, scallop_depth=.7, corners=1))
    w.add("steel", plate(m((840, 306, 3), (858, 306, 3), (858, 538, 3), (840, 538, 3)), -13.6, 13.6, 1.2))
    sc = lambda x, a, b, hz, rt, rb: (X(x), (Y(a, x) + Y(b, x)) / 2, (Y(a, x) - Y(b, x)) / 2, hz, rt, rb)
    w.add("furniture", loft([sc(62, 302, 508, 19.2, 13, 6), sc(92, 304, 506, 20.0, 14, 6), sc(128, 311, 502, 20.4, 15, 5), sc(300, 310, 501, 20.4, 15, 5), sc(600, 308, 500, 20.6, 15, 5), sc(778, 307, 499, 20.8, 15, 5), sc(796, 309, 497, 20.2, 14, 5)], steps=1, cap=(.8, 1.2)), group="stock")
    for s in (1, -1):
        for x0 in (86, 217, 348, 480, 612):
            for y in (415, 446, 477):
                w.mark("slot", s, X(x0 + 58), Y(y, x0 + 58), 27, 3.4, depth=.9, soft=.32)
    w.add("furniture", column([(Y(886, 105), X(98), X(140), 8.6), (Y(800, 85), X(80), X(150), 11), (Y(640, 60), X(58), X(108), 15.5), (Y(500, 45), X(42), X(92), 18.2), (Y(330, 36), X(34), X(82), 19.0), (Y(306, 40), X(38), X(82), 17.6)], r=3.2), group="stock")
    for i in range(16):
        y = 316 + i * 34
        xr = float(np.interp(y, [306, 330, 500, 640, 800, 886], [38, 34, 42, 58, 80, 98]))
        hw = float(np.interp(y, [306, 330, 500, 640, 800, 886], [15, 16, 15.4, 12.6, 8.4, 6]))
        w.add("furniture", plate([(X(xr) - .9, Y(y, xr) - 1.6, .6), (X(xr) + 1.5, Y(y, xr) - 1.6, .1), (X(xr) + 1.5, Y(y, xr) + 1.6, .1), (X(xr) - .9, Y(y, xr) + 1.6, .6)], -hw, hw, .7, segs=1), group="stock")
    web = m((80, 494, 1), (646, 494, 1), (646, 560, 3), (600, 566, 4), (470, 560, 8), (312, 664, 4), (276, 672, 5), (190, 790, 4), (134, 886, 4), (110, 880, 2), (70, 640, 2))
    w.add("furniture", plate(web, -8.6, 8.6, 1.6, holes=[m((100, 512, 2.4), (258, 512, 2.4), (258, 536, 2.4), (106, 536, 2.4))]), group="stock")
    lever = m((312, 640, 2), (388, 596, 6), (470, 545, 7), (606, 543, 6), (636, 562, 3), (640, 612, 2), (474, 616, 8), (312, 728, 3))
    w.add("furniture", plate(lever, -11.8, 11.8, 2.0), group="stock")
    w.add("steel", lathe([(Y(556, 526), 0), (Y(556, 526), 5.4, .8), (Y(498, 526), 5.4, .5), (Y(498, 526), 0)], (X(526), 0, 0), "y"), lathe([(Y(654, 526), 0), (Y(654, 526), 5.0, 1), (Y(612, 526), 5.0, .5), (Y(612, 526), 0)], (X(526), 0, 0), "y"), group="stock")
    w.add("steel", plate(m((156, 852, 5), (196, 838, 5), (232, 874, 5), (222, 912, 5), (172, 918, 5), (148, 884, 5)), -1.7, 1.7, .9, holes=[m((166, 864, 3), (194, 854, 3), (218, 878, 3), (212, 900, 3), (176, 904, 3), (162, 884, 3))]), group="stock")
    w.add("steel", plate(band(m.curve((160, 800), (168, 826), (170, 856), n=3), 3.4, 1), -1.7, 1.7, .9), group="stock")

    # The inner end of the bolt catch, which the empty magazine lifts in front of the bolt.
    w.add("steel", plate([(well_back + .6, -40, 0), (well_back + .6, seam(well_back) - 1.2, .6), (well_back + 3.6, seam(well_back) - 1.2, .6), (well_back + 3.6, -40, 0)], -9.8, -4.6, .4), group="bolt-catch", inside=True)
    w.opened = {**dict.fromkeys(("upper", *w.rides["upper"]), (0, 500, 0)), "charge": (0, 1000, 0), "bolt": (0, 1500, 0), "chambered": (0, 2000, 0)}

    w.sockets = dict(grip=(X(960), Y(840, 960), 0), support=(X(2230), 0, 0), muzzle=(L, 0, 0), eject=(X(1520), Y(350, 1520), 14), magazine=((tx0 + tx1) / 2, Y(740, 1560), 0),
                     sight=(X(1070), Y(74, 1070), 0), charge=(X(910), cy, 0), trigger=(X(1222), Y(676, 1222), 0), catch=(bx, Y(486, 1400), -15),
                     pivot=(*PIVOT, 0), takedown=(*PIN, H + 2))
    return w
