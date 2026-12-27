"""Desert Eagle with the six-inch barrel, at true size."""
import math

import numpy as np

from kit import Weapon, lathe, mirror_z, pin, plate, skin
from parts import Ref, button, cartridge, limb, screw, side_plate, trigger, turned
from roster import deagle_inside as inside


def deagle():
    w = Weapon("desert-eagle", "Desert Eagle")
    m = Ref(48, 128, .2484)
    X, Y = m.x, m.y
    W = 15.9

    def soft(*pts):
        """Photo points with generous corner radii, given in half pixels."""
        return m(*[(x, y, *(r * m.mm * 2.2 for r in q)) for x, y, *q in pts])

    # ---- slide: a solid block at the back, two arms reaching forward beside the barrel
    low = Y(189)

    def block(x, top, inset=0.0):
        H = W - inset
        sh = max(top - 6.4, low + .5)
        chamfer = min(5.2, (top - low) * .7)
        half = [(H - .5, low), (H, low + .5), (H, sh), (H - .35, sh + .9), (H - chamfer, top - .5), (H - chamfer - 1.0, top)]
        return [(x, y, z) for z, y in half] + [(x, y, -z) for z, y in half[::-1]]

    prof = [(160, 184, .6), (163, 176, 0), (184, 122, 0), (206, 99, 0), (232, 72, 0), (238, 68.6, 0), (244, 68, 0), (512, 68, 0), (516, 69, .5), (518, 71, 1.0)]
    w.add("body", skin([block(X(x), Y(y), i) for x, y, i in prof], 24), group="slide")
    arm = lambda x0, x1: [[(x, y, z) for (y, z, x) in ((Y(125), 12.4, x0), (Y(143), W, x0), (Y(147), W, x0), (Y(187), W, x0), (Y(189), W - .5, x0), (Y(189), 12.4, x0))],
                          [(x, y, z) for (y, z, x) in ((Y(125), 12.4, x1 - 3.6), (Y(143), W, x1 - 2.4), (Y(147), W, x1 - 2.0), (Y(187), W, x1), (Y(189), W - .5, x1), (Y(189), 12.4, x1))]]
    a_ = skin(arm(X(566), X(1040)), 20)
    w.add("body", a_, mirror_z(a_), group="slide")
    # the sweep where the block meets the arms
    sw = [skin([[(X(x), y, z) for y, z in ((Y(189), 12.4), (Y(189), W), (Y(t + 14), W), (Y(t), 12.4))] for x, t in ((518, 84), (522, 95), (528, 106), (538, 117), (552, 124), (566, 126))], 40)]
    w.add("body", sw[0], mirror_z(sw[0]), group="slide")
    for s in (1, -1):
        for i in range(8):  # slanted grooves for the fingers
            x = 214 + i * 20.5
            w.mark("line", s, [(X(x - 13), Y(187)), (X(x + 9), Y(139 if i < 6 else 118))], 1.0, depth=.5, soft=.12)
        for i in range(8):
            x = 383 + i * 20.5
            w.mark("line", s, [(X(x - 13), Y(187)), (X(x + 13), Y(96))], 1.0, depth=.5, soft=.12)
        w.mark("line", s, m((186, 184), (240, 78)), .6, depth=.25)
    w.mark("text", 1, "FISTFUL OF PROPS", X(760), Y(157), 3.4, depth=.28)
    w.mark("text", 1, ".50 CALIBRE PISTOL", X(760), Y(175), 2.6, depth=.25)
    w.mark("text", -1, "DESERT EAGLE  .50", X(770), Y(166), 4.2, depth=.28)
    w.mark("star", -1, X(985), Y(166), 2.6, depth=.28)
    # firing pin plate at the back
    w.add("dark", plate(m((156, 188, .5), (166, 158, .5), (172, 158, .5), (166, 188, .5)), -4.4, 4.4, .4), group="slide")

    # ---- safety, on both sides
    for s in (1, -1):
        px, py = X(258), Y(107)
        w.add("steel", side_plate(soft((258, 78, 29), (300, 84, 40), (330, 86, 8), (346, 104, 8), (338, 126, 8), (296, 127, 30), (262, 136, 28), (230, 122, 24), (230, 92, 24)), W, 2.0, s, .7, sink=1, back=True), group="safety")
        w.add("steel", *screw(px, py, W + 1.6, 3.4, s, 1.3, 35, .9), group="safety")
        pad = side_plate(soft((334, 76, 8), (350, 84, 5), (344, 112, 4), (310, 141, 3), (302, 139, 2), (316, 104, 6)), W + 1.0, 5.2, s, 1.2, sink=1, back=True)
        w.add("steel", pad, group="safety")
        for i in range(6):
            t = i / 5
            c = np.array([332 - 10 * t, 86 + 30 * t])
            w.add("steel", side_plate(m((c[0] - 9, c[1] - 1.6, .2), (c[0] + 12, c[1] + 4.6, .2), (c[0] + 11, c[1] + 7.6, .2), (c[0] - 10, c[1] + 1.4, .2)), W + 6.0, .45, s, .2, sink=.4, back=True), group="safety")
        w.add("copper", button(X(309), Y(136), W, 1.3, s, .12, .05), group="slide")
        w.mark("ring", s, X(332), Y(141), 1.4, depth=.3, width=.6)

    # ---- hammer and rear sight
    w.add("steel", plate(soft((135, 126, 5), (141, 121, 2), (166, 124, 8), (187, 131, 3), (190, 150, 2), (172, 192, 3), (158, 190, 3), (152, 164, 8), (138, 143, 4)), -4.2, 4.2, 1.0), group="hammer")
    for i in range(6):
        w.add("steel", plate([(X(140 + i * 5.2), Y(122 + i * .5), .1), (X(142.4 + i * 5.2), Y(119.6 + i * .5), .2), (X(144.6 + i * 5.2), Y(122 + i * .5), .1), (X(142 + i * 5.2), Y(127), .1)], -4.0, 4.0, .15, segs=1), group="hammer")
    base = m((249, 70, .6), (252, 64, .8), (290, 64, 1), (294, 70, .6))
    w.add("dark", plate(base, -8.8, 8.8, .5), group="slide")
    for a, b in ((-8.8, -1.8), (1.8, 8.8)):
        w.add("dark", plate(m((250, 66, .4), (252, 59, .6), (270, 60, 2), (288, 64, 2), (288, 68, .4)), a, b, .4), group="slide")
    for s in (1, -1):
        w.add("steel", *screw(X(268), Y(66), 8.8, 1.3, s, .5, 80, .5), group="slide")

    # ---- barrel: round at the chamber, a tall ridge in front, a full block at the muzzle
    rnd = [(0, 10.8), (3.0, 10.4), (5.4, 9.35), (8.2, 7.0), (10.2, 3.6), (10.8, -1), (10.8, -9), (10.4, -14.6), (8, -15.2), (0, -15.2)]
    mid = [(0, 11.2), (4.4, 11.2), (5.0, 10.7), (6.1, 7.0), (12.2, 1.0), (12.2, -4), (12.2, -9), (12.2, -14.6), (9, -15.2), (0, -15.2)]
    end = [(0, 11.2), (4.4, 11.2), (5.0, 10.7), (6.1, 7.0), (15.6, -2.9), (15.9, -4.0), (15.9, -13.4), (14.8, -20), (12.0, -29.6), (0, -30.6)]
    lerp = lambda a, b, t: [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for p, q in zip(a, b)]
    ring = lambda x, h, g=0.0: [((x(y) if callable(x) else x), y - g * (1 if y > 0 else -1), max(0.0, z - g)) for z, y in h] + [((x(y) if callable(x) else x), y - g * (1 if y > 0 else -1), -max(0.0, z - g)) for z, y in h[-2:0:-1]]
    nose = lambda y, back=0.0: X(float(np.interp(128 - y / m.mm, [83, 122, 144, 178, 251], [1124, 1143, 1146, 1139, 1119]))) - back
    face = X(518) + .05  # the back of the barrel lies against the front of the slide
    rings = [ring(face, rnd), ring(X(636), rnd), ring(X(652), lerp(rnd, mid, .3)), ring(X(668), lerp(rnd, mid, .62)), ring(X(686), lerp(rnd, mid, .88)), ring(X(706), mid), ring(X(1043), mid), ring(X(1043) + .02, end),
             ring(lambda y: nose(y, .9), end), ring(lambda y: nose(y), end, .9)]
    bore = 6.4
    behind = np.array([(y, z) for _, y, z in rings[0]])
    behind = np.unwrap(np.arctan2(behind[:, 0], behind[:, 1]))
    open_back = lambda r, x: [(x, r * math.sin(a), r * math.cos(a)) for a in behind]
    pts = np.array([(y, z) for _, y, z in ring(0.0, end, .9)])
    around = np.unwrap(np.arctan2(pts[:, 0], pts[:, 1]))
    circle = lambda r, back=None: [((nose(r * math.sin(a)) if back is None else X(1140) - back), r * math.sin(a), r * math.cos(a)) for a in around]
    rings += [circle(bore + .9), circle(bore, 1.2), circle(bore, 34)]
    w.add("steel", skin(inside.recess(open_back, face) + rings, 26), group="barrel")
    for i in range(8):  # slots of the sight rail
        w.mark("slot", "top", X(716 + i * 41), 0, 4.2, 9.4, depth=1.3, soft=.12)
    w.mark("line", 1, m((1046, 190), (1132, 190)), .7, depth=.35)
    w.mark("line", -1, m((1046, 190), (1132, 190)), .7, depth=.35)
    for s in (1, -1):
        w.mark("dot", s, X(1096), Y(197), 2.6, depth=.9, soft=.25)
    w.add("dark", plate(m((1068, 86, .5), (1072, 75, 1), (1086, 73, 1.4), (1099, 84, .6)), -1.7, 1.7, .4), group="barrel")

    # ---- what is seen once it is apart
    inside.bolt(w, X(518))
    inside.chambered(w, X(518))
    inside.springs(w, X(518) + .5, X(1040))
    inside.rails(w, X(170), X(1060))
    inside.underside(w, X(170), X(512))

    # ---- frame
    beam = soft((49, 238, 4), (76, 214, 12), (156, 190, 2), (1086, 190, .8), (1070, 251, 3), (742, 258, 26), (672, 280, 26), (650, 300, 6), (610, 268, 8), (580, 254, 10), (512, 254, 14), (478, 286, 14), (466, 330, 4), (300, 330, 4), (222, 330, 6), (199, 302, 14), (166, 285, 12), (64, 283, 4))
    w.add("body", plate(beam, -W + .5, W - .5, 2.6))
    bow = soft((470, 300, 4), (480, 284, 10), (512, 252, 14), (580, 252, 12), (612, 262, 6), (690, 262, 4), (672, 282, 24), (640, 322, 10), (634, 376, 6), (624, 386, 4), (478, 386, 16), (440, 400, 14), (420, 380, 4), (440, 320, 4))
    hole = soft((466, 326, 20), (480, 286, 30), (514, 258, 30), (580, 257, 24), (606, 286, 26), (613, 330, 6), (608, 346, 6), (540, 350, 40), (492, 342, 20))
    w.add("body", plate(bow, -6.6, 6.6, 2.2, holes=[hole]))
    w.add("body", plate(soft((430, 250, 4), (476, 250, 4), (470, 300, 14), (452, 344, 12), (442, 396, 14), (418, 472, 90), (397, 573, 30), (398, 598, 8), (340, 598, 2), (330, 300, 4)), -13.6, 13.6, 4.6))
    w.add("body", plate(soft((76, 577, 6), (180, 574, 2), (396, 572, 3), (400, 600, 8), (413, 632, 5), (404, 641, 3), (130, 638, 6), (92, 618, 8), (79, 602, 5)), -W, W, 2.0))
    w.mark("text", 1, "FP 50417", X(374), Y(221), 3.6, depth=.3)
    w.add("dark", plate(m((150, 632, 1), (394, 632, 1), (394, 642, 1), (150, 642, 1)), -10.6, 10.6, .3))
    for s in (1, -1):
        # barrel lock and magazine button: the lever that turns is on the right, the pin that frees it on the left
        lock = "lever" if s > 0 else "lock"
        w.add("steel", side_plate(m((558, 198, 2), (628, 196, 2), (639, 206, 2), (639, 216, 2), (566, 216, 2)), W - .6, 3.4, s, .8, sink=1), group=lock)
        for i in range(3):
            w.add("steel", side_plate(m((562, 200 + i * 5, .2), (632, 200 + i * 5, .2), (632, 202.6 + i * 5, .2), (562, 202.6 + i * 5, .2)), W + 2.6, .5, s, .2, sink=.4), group=lock)
        w.add("steel", side_plate(soft((604, 214, 3), (650, 214, 6), (656, 226, 6), (636, 248, 9), (610, 250, 9), (600, 232, 6)), W - .6, 1.2, s, .5, sink=1), group=lock)
        w.add("steel", button(X(619), Y(239), W + .6, 2.4, s, .8, .4), group=lock)
        w.add("steel", *screw(X(436), Y(321), W - .8, 2.9, s, 1.5, 0, .9), group="release")
        w.mark("slot", s, X(418), Y(318), 9.0, 3.4, depth=.6, soft=.2)
        w.mark("ring", s, X(480), Y(226), 1.7, depth=.25, width=.5)
    # rubber grip that wraps round the back
    rub = soft((252, 205, 6), (302, 204, 2), (306, 232, 2), (420, 236, 3), (415, 296, 8), (388, 317, 10), (399, 346, 10), (372, 460, 160), (346, 572, 4), (76, 575, 6), (80, 530, 16), (118, 455, 90), (180, 356, 60), (205, 318, 30), (222, 262, 24))
    w.add("grip", plate(rub, -16.9, 16.9, 5.0, segs=5))
    pan = soft((250, 246, 2), (402, 250, 2), (398, 288, 3), (370, 316, 4), (381, 346, 4), (356, 452, 4), (329, 542, 3), (240, 528, 20), (118, 540, 3), (124, 512, 4), (212, 336, 10))
    for s in (1, -1):
        w.mark("stipple", s, pan, 1.5, depth=.42)
        w.add("grip", side_plate([(X(275) + 9.6 * math.cos(a), Y(388) + 9.6 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)], 16.9, .55, s, .4))
        w.mark("star", s, X(275), Y(388), 6.4, depth=.45)
        w.mark("ring", s, X(275), Y(388), 8.2, depth=.3, width=.6)
    # trigger
    w.add("steel", trigger(m.curve((520, 248), (500, 276), (492, 312), (507, 345), n=6), 8.6, 3.0, 3.7, 1.4), group="trigger")

    # ---- magazine
    tilt = lambda y: 371 + (630 - y) * .262
    lv = [(X(tilt(y) - 176), Y(y + 6), X(tilt(y)), Y(y), 10.0) for y in (214, 420, 636)]
    w.add("magazine", limb(lv, power=6, seg=36), group="magazine")
    w.add("steel", plate(soft((142, 640, 3), (400, 634, 8), (412, 644, 10), (411, 668, 10), (396, 682, 12), (168, 684, 8), (150, 666, 4)), -12.6, 12.6, 1.8), group="magazine")
    w.mark("dot", 1, X(328), Y(660), 1.9, depth=.7)
    w.mark("dot", -1, X(328), Y(660), 1.9, depth=.7)
    for i in range(2):
        br, bl = cartridge(40.0, 32.6, 6.9, 6.7, 6.35, x=X(tilt(206) - 170), y=Y(206) - 1.0 - i * 9.5, z=(1.6, -1.6)[i], seg=26)
        w.add("accent", br, group="rounds"); w.add("copper", bl, group="rounds")

    w.sockets = dict(grip=(X(268), Y(420), 0), support=(X(300), Y(430), 0), muzzle=(X(1146), 0, 0), eject=(X(470), Y(75), 10), magazine=(X(282), Y(645), 0), sight=(X(268), Y(56), 0),
                     trigger=(X(494), Y(312), 0), slide=(X(330), Y(110), 0), hammer=(X(176), Y(186), 0),
                     barrel=(X(760), 0, 0), lever=(X(619), Y(239), W), pin=(X(619), Y(239), -W))
    w.opened = dict(barrel=(0, 500, 0), slide=(0, 900, 0), recoil=(0, 1300, 0), chambered=(0, 1700, 0))
    return w
