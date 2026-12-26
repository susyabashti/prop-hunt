"""The inside of an AK-47: what one sees once its cover, recoil spring and bolt carrier are taken out.

Places are in millimetres in the kit's axes: x along the barrel, the bore at y = 0, z to the ejection side.
"""
import math

import numpy as np

from kit import Part, lathe, plate, rod, skin
from parts import block, cartridge


def hidden(w, zone, *parts, **how):
    """Adds what a hand can only reach once the weapon is open. Reloads are baked as if it were not there."""
    for part in parts:
        part.tucked = True
    w.add(zone, *parts, inside=True, **how)

WALL = 2.2  # how thick the sheet of the receiver is, with the rails welded to it


def facing_in(v, n):
    """Which points of the two walls look at each other."""
    return v[:, 2] * n[:, 2] < -.5


def floor(w, m, half):
    """The floor of the receiver. The piece over the magazine well is hidden until the weapon is opened."""
    at = lambda x, a, b: a + (b - a) * (x - 1262) / (2430 - 1262)
    for a, b, group in ((1262, 1945, "base"), (1945, 2212, "blind"), (2212, 2430, "base")):
        part = block(m(*((x, at(x, *ys), .3) for x, ys in ((a, (512, 478)), (b, (512, 478)), (b, (540, 498)), (a, (540, 498))))), -half, half)
        part.tucked = True  # in one piece as far as the hands know
        w.add("body", part, group=group)


def back_of(sheet, upto, deep):
    """The faces of a sheet behind `upto`, seen from the other side and `deep` further in: the same triangles, so never proud of it."""
    part = Part()
    for island in sorted(set(sheet.isl)):
        faces = [f for f in sheet.f if sheet.isl[f[0]] == island and max(sheet.v[i][0] for i in f) <= upto]
        used = sorted({i for f in faces for i in f})
        if used:
            at = {i: k for k, i in enumerate(used)}
            part.add([np.array(sheet.v[i]) - deep * np.array(sheet.n[i]) for i in used], [-np.array(sheet.n[i]) for i in used],
                     [(at[a], at[c], at[b]) for a, b, c in faces], [sheet.uv[i] for i in used])
    return part


def lining(w, ring, xs, sheet, keep=()):
    """The inside of the cover: the same sheet 1.1 mm further in, from the turned-in edge on one side to the other.
    At the back the roof slopes too steeply for that, and the sheet itself is shown from behind."""
    def few_of(x):
        outer = ring(x)
        return [outer[0], *outer[1:6], *outer[7:-7:3], *outer[-6:-1], outer[-1]]  # a third as many points round the dome, since it is only glimpsed

    def inner(x):
        outer = few_of(x)
        return [outer[0], *((x, y - 1.1 if y > 10 else y + .2, z - math.copysign(min(1.1, abs(z)), z)) for x, y, z in outer[1:-1]), outer[-1]]
    hidden(w, "dark", back_of(sheet, keep[0] + .01, .35), group="cover")
    xs = [x for x in xs if x >= keep[0]]
    few = [xs[0]]
    for x in xs[1:-1]:
        if x - few[-1] > 9 or x in keep:  # keep: where the port is cut, or the lining would stick out past the lip
            few.append(x)
    hidden(w, "dark", skin([inner(x) for x in (*few, xs[-1])], 46, caps=(False, False), closed=False, inward=True), group="cover")
    front = xs[-1]
    hidden(w, "steel", skin([few_of(front), inner(front)], 60, caps=(False, False), closed=False), group="cover")


def coil(x0, x1, r, turns, wire):
    """A coil spring as a stack of rings."""
    p, step = [(x0, r - 2 * wire)], (x1 - x0) / turns
    for i in range(turns):
        p += [(x0 + step * (i + .5), r, wire * .7), (x0 + step * (i + 1), r - 2 * wire, .1)]
    return p


def spring(w, back, carrier):
    """The recoil spring on its guide. Its end is the button that keeps the cover on."""
    add = lambda zone, *p: hidden(w, zone, *p, group="spring")
    add("steel", block([(back + 4, 9), (back + 12, 11), (back + 12, 19), (back + 4, 17)], -4.6, 4.6))
    add("steel", rod(back + 9, carrier + 40, 17, 2.3, bevel=.3, seg=8))
    add("bright", lathe(coil(back + 17, carrier + 3, 5.0, 12, 1.25), (0, 17, 0), seg=6, corners=1))
    add("steel", lathe([(back + 12, 0), (back + 12, 5.4, .3), (back + 17.5, 5.4, .3), (back + 17.5, 0)], (0, 17, 0), seg=10))


def carrier(w, back, front, face, tip):
    """What the carrier takes with it below and ahead: the bolt with its lugs, and the long stroke piston.
    back, front: the ends of the carrier. face: the bolt face. tip: the head of the piston."""
    add = lambda zone, *p, **k: hidden(w, zone, *p, group="bolt", **k)
    add("bright", plate([(back + 22, 5.6, 1), (front - 26, 5.6, 1), (front - 26, 12, 0), (back + 22, 12, 0)], -7.4, 7.4, 1.4))
    add("dark", lathe([(back - .4, 0), (back - .4, 5.6), (back + 2, 5.6), (back + 2, 0)], (0, 19, 0), seg=10))  # where the spring goes in
    # the bolt: body, cam stud, two lugs, the extractor and the face that holds the base of a round
    add("bright", lathe([(face - 62, 0), (face - 62, 3.0, .5), (face - 56, 3.0, .3), (face - 55, 6.6, .5), (face - 20, 6.6, .4), (face - 19, 8.2, .4), (face, 8.2, .6), (face, 5.9, .2), (face - 1.6, 5.9, .2), (face - 1.6, 0)], seg=12, corners=1))
    add("steel", lathe([(0, 0), (0, 3.4, .4), (11, 3.4, .6), (11, 0)], (face - 40, 0, 0), "y", seg=8))
    for s in (1, -1):
        add("bright", block([(face - 10, -3.4), (face - .4, -3.4), (face - .4, 3.4), (face - 10, 3.4)], *sorted((s * 7.6, s * 10.6))))
    add("steel", block([(face - 24, 3), (face - 2, 5.4), (face + .6, 4.4), (face - 1, 7.6), (face - 24, 7.6)], 3.4, 6.8))
    add("dark", lathe([(face - 1.7, 0), (face - 1.7, 1.2), (face - 1.4, 0)], seg=10))
    # the piston: a collar, the rod, and its head with two grooves
    y = 26.0
    add("steel", lathe([(front - 2, 0), (front - 2, 7.2, .6), (front + 7, 7.2, 1), (front + 12, 5.0, .6), (tip - 26, 5.0, .6), (tip - 24, 6.7, .5), (tip - 17, 6.7, .3), (tip - 16.4, 5.3, .2),
                        (tip - 5, 5.3, .2), (tip - 4.4, 6.7, .3), (tip - .8, 6.7, .8), (tip, 4.6, .4), (tip, 0)], (0, y, 0), seg=10, corners=1))


def inside(w, m, face, front, half):
    """What stays in the receiver: the two trunnions with the chamber, the cocked hammer, pins and the shaft of the selector."""
    X, Y = lambda x: m((x, 378))[0][0], lambda y: m((132, y))[0][1]
    add = lambda zone, *p, **k: hidden(w, zone, *p, **k)
    # the front trunnion, round the chamber
    add("steel", lathe([(face, 6.0), (face, 9.0, .5), (front - .3, 9.0), (front - .3, 6.0), (face, 6.0, .5)], seg=12))
    for s in (1, -1):
        add("steel", block([(face, -20), (front - .3, -20), (front - .3, 8.6), (face + 2, 8.6), (face, 6)], *sorted((s * 8.4, s * half))))
    add("steel", block([(face, -20), (front - .3, -20), (front - .3, -8.4), (face, -8.4)], -8.6, 8.6))
    add("dark", lathe([(front - .9, 0), (front - .9, 6.05), (front - .6, 0)], seg=14))
    add("bright", block([(face - 9, -20), (face, -20), (face, -6.6), (face - 9, -16)], -6.5, 6.5))  # the feed ramp
    # the rear trunnion, with the slot the spring guide sits in
    rear = X(1262)
    for s in (1, -1):
        add("steel", block([(rear, -26), (rear + 15, -26), (rear + 15, 0), (rear + 9, 6), (rear, 6)], *sorted((s * 4.8, s * half))))
    add("steel", block([(rear, -26), (rear + 15, -26), (rear + 15, 2), (rear, 2)], -5.0, 5.0))
    # the hammer, lying cocked, on its pin
    hx, hy = X(1800), Y(456)
    add("steel", block([(hx + 5, hy - 5), (hx + 6, hy + 5), (hx - 6, hy + 11), (hx - 19, hy + 15.5), (hx - 25, hy + 14), (hx - 21, hy + 7), (hx - 8, hy + 3), (hx - 5, hy - 5)], -4.6, 4.6))
    for x, y in ((X(1642), Y(484)), (hx, hy)):
        add("bright", lathe([(-half, 0), (-half, 2.4), (half, 2.4), (half, 0)], (x, y, 0), "z", seg=8))
    add("steel", lathe([(-half, 0), (-half, 3.6), (half, 3.6), (half, 0)], (X(1531), Y(394), 0), "z", seg=10))
    add("steel", block([(X(1610), Y(516)), (X(1600), Y(470)), (X(1660), Y(466)), (X(1700), Y(500)), (X(1700), Y(516))], -3.6, 3.6))


def chambered(w, face):
    """A round in the chamber. It rests out of sight, 46 mm further ahead, and only the show inspection brings it back:
    in every other clip the bolt may be open on an empty chamber."""
    brass, tip = cartridge(52, 38.7, 5.6, 4.3, 3.95, face + 46 - 1.4, 0, 0, seg=8)
    hidden(w, "accent", brass, group="chambered")
    hidden(w, "copper", tip, group="chambered")
