"""The inside of a rifle of the AR-15 family: what one sees when its rear pin is out and it swings open at the front pin.

Every function takes places in millimetres in the kit's axes: x along the barrel, the bore at y = 0, z to the ejection side.
Sizes follow the real parts: a bolt carrier 25.4 mm thick, a bore just wide enough for it, pins of 6.3 mm.
"""
import math

import numpy as np

from kit import lathe, plate, skin
from parts import block, turned

CARRIER, BORE = 12.7, 12.95   # radius
SLOT, ROOF = 6.7, 20.9        # the channel above the bore for the charging handle: half its width, and its top
UPPER = ("handle", "suppressor", "front-sight", "assist", "cover", "charge", "bolt", "chambered")  # what the upper receiver takes along when it swings open
LUG = 6.3                     # half the width of the two lugs under the upper receiver


def inward(v, n):
    """Which points of a hollow receiver look inwards, or lie on its cut ends."""
    return (v[:, 1] * n[:, 1] + v[:, 2] * n[:, 2] < -.5) | (np.abs(n[:, 0]) > .9) | (n[:, 1] < -.8) & (v[:, 1] < -16)


def facing_in(v, n):
    """Which points of the two walls of a lower receiver look at each other, or at the upper receiver on top of them."""
    return (v[:, 2] * n[:, 2] < -.5) | (n[:, 1] > .8) & (v[:, 1] > -22)


def off_port(v, n):
    """Which points of a bolt carrier do not show through the ejection port."""
    return n[:, 2] < .35


def turning(profile, *where, **how):
    """A turned part with its small corners cut off in one piece."""
    return lathe(profile, *where, r=0, corners=1, **how)


def hollow(floor, gap, right=None):
    """The inside of the upper receiver at one place, from the lower left round to the lower right: up the wall, round the bore,
    through the channel and back. floor: how far down it goes. gap: half the width of the opening below, next to nothing where
    it is closed. right: ends on the right at this height, where the ejection port cuts through."""
    y0, y1 = -math.sqrt(BORE ** 2 - gap ** 2), math.sqrt(BORE ** 2 - SLOT ** 2)
    low, high = math.atan2(y0, gap), math.atan2(y1, SLOT)
    arc = lambda a, b, n: [(BORE * math.cos(t), BORE * math.sin(t)) for t in np.linspace(a, b, n)]
    left = [(gap, floor), *arc(low, high, 12), (SLOT, ROOF)]
    back = [(SLOT, ROOF), *arc(high, math.asin(right / BORE), 4)] if right is not None else left[::-1]
    return [(-z, y) for z, y in left] + back


def carrier(w, back, shoulder, face, port):
    """The bolt carrier group from its tail to the bolt face. shoulder: where the carrier ends and the bolt comes out of it.
    port: the first and last place that shows through the ejection port, with the notches for the forward assist."""
    waist, r = shoulder - 93, 9.4
    add = lambda zone, *p, **k: w.add(zone, *p, group="bolt", **k)
    add("bright", turning([(waist - 59, r), (back, r), (back, CARRIER, .7), (waist - 59, CARRIER, .3), (waist - 59, r)], seg=36), inside=True)
    for s in (1, -1):  # open above and below, so that the hammer can come through
        a = np.radians(np.linspace(-48, 48, 9))
        ring = [(CARRIER * math.sin(t), CARRIER * math.cos(t)) for t in a] + [(r * math.sin(t), r * math.cos(t)) for t in a[::-1]]
        add("bright", skin([[(x, y, s * z) for y, z in ring] for x in (waist - 60, waist + 1)], 30), inside=True)
    add("bright", turning([(waist + 9, 0), (waist + 9, 4.6), (waist, 4.6, .4), (waist, CARRIER, .4), (shoulder - 1, CARRIER, .5), (shoulder - .6, 9.6, .3), (shoulder + 2, 9.6, .3), (shoulder + 2, 0)], seg=40), inside=off_port)
    add("steel", turning([(waist - 3, 0), (waist - 3, 1.6, .5), (waist - 2.2, 3.6, .3), (waist + 1.5, 3.6, .3), (waist + 1.5, 2.2), (waist + 10, 2.2)], seg=16), inside=True)  # the firing pin
    # the bolt: a neck and eight lugs, one of which is the extractor
    add("bright", turning([(shoulder + 1, 7.3), (face, 7.3, .5), (face, 5.0, .2), (face - 1.6, 5.0, .2), (face - 1.6, 0)], seg=24), inside=off_port)
    star = [(rad * math.sin(a + d), rad * math.cos(a + d)) for a in np.arange(8) * math.pi / 4 + math.pi / 8 for rad, d in ((6.8, -.24), (9.5, -.17), (9.5, .17), (6.8, .24))]
    add("bright", skin([[(x, y, z) for y, z in star] for x in (face - 6.6, face - .3)], 30), inside=off_port)
    # the key on top that takes the gas, with its two screws
    k = shoulder - 86
    add("steel", plate([(k, 10.5, 0), (k, 14.6, 1), (k + 7, 17.4, 2), (k + 42, 17.4, 1.5), (k + 46, 15.5, 1), (k + 46, 10.5, 0)], -4.2, 4.2, .9), inside=True)
    add("steel", turning([(k + 44, 0), (k + 44, 3.6), (k + 58, 3.6, .7), (k + 58, 2.5, .2), (k + 50, 2.4), (k + 50, 0)], (0, 14.6, 0), seg=16), inside=True)
    for x in (k + 13, k + 24):
        add("steel", turning([(17, 0), (17, 3.0), (17.9, 3.0, .4), (17.9, 1.7, .2), (17.0, 1.7, .1), (17.0, 0)], (x, 0, 0), "y", seg=14), inside=True)
    a, b = port
    for i in range(13):
        x = a - 4 + i * 2.35
        add("steel", plate([(x, 1.0, .1), (x + 1.7, 1.0, .1), (x + .5, 5.2, .3), (x - .1, 5.2, .1)], 11.2, 13.0, .15))
    return k + 58


def handle_arm(w, back, nose):
    """The long arm of the charging handle: a channel, open below, that straddles the key and pulls at its front."""
    ring = [(-6.2, 14.2), (-6.2, 20.5), (6.2, 20.5), (6.2, 14.2), (4.8, 14.2), (4.8, 18.7), (-4.8, 18.7), (-4.8, 14.2)]
    w.add("body", skin([[(x, y, z) for z, y in ring] for x in (back, nose)], 30), group="charge", inside=True)
    w.add("body", plate([(nose - .5, 13.2, 1), (nose + 4, 13.2, 1), (nose + 4, 20.5, 1.5), (nose - .5, 20.5, 0)], -6.2, 6.2, .5), group="charge", inside=True)


def chamber(w, x, nose, group):
    """The back of the barrel, as one sees it through the ejection port when the bolt is away, and the tube that brings the gas."""
    w.add("steel", turning([(x + 40, 0), (x + 40, 4.9), (x + 3, 5.2), (x + 2, 6.6, .3), (x, 7.6, .3), (x, BORE + .6)], seg=28), group=group, inside=True)
    w.add("steel", turning([(nose + 5, 0), (nose + 5, 2.3, .4), (x + 1, 2.3)], (0, 14.6, 0), seg=10), group=group, inside=True)


def lugs(w, front, rear, group, r=5.4):
    """The two lugs under the upper receiver that the pins go through. front, rear: the middles of the pins."""
    x, y = rear
    hole = [(x + 3.3 * math.cos(a), y + 3.3 * math.sin(a), None) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
    w.add("body", block([(x - 8.5, y + 9, 0), (x - 8.5, y - 2.5, 4), (x - 4.5, y - 6.6, 3), (x + 4.5, y - 6.6, 3), (x + 8.5, y - 2.5, 4), (x + 8.5, y + 9, 0)], -LUG, LUG, holes=[hole]), group=group, inside=True)
    x, y = front
    w.add("body", block([(x - r, y + 8, 0), (x - r, y - r, r * .98), (x + r, y - r, r * .98), (x + r, y + 8, 0)], -LUG, LUG), group=group, inside=True)


def coil(z0, z1, r, turns, wire):
    """A coil spring as a stack of rings, round the z axis."""
    p, step = [(z0, r - wire)], (z1 - z0) / turns
    for i in range(turns):
        p += [(z0 + step * (i + .5), r, wire * .8), (z0 + step * (i + 1), r - wire, .1)]
    return p


def lock(w, hammer, trigger, selector, floor):
    """What lies in the pocket of the lower receiver: hammer (cocked, a group of its own), its spring, trigger, disconnector and
    the shaft of the selector. Each is given by where its pin is."""
    hx, hy = hammer
    up = [(-4.2, -1, 2), (-4.6, 9, 3), (-6.0, 19, 3), (-3.0, 26.5, 3), (3.4, 27.4, 1), (5.4, 25, .8), (5.2, 12, 4), (5.4, 0, 3), (1.5, -5.4, 3), (-3, -4.6, 3)]
    head = [plate([(hx + a, hy + b, c) for a, b, c in up], -4.7, 4.7, .8), turning([(-5.4, 0), (-5.4, 5.6, .5), (5.4, 5.6, .5), (5.4, 0)], (hx, hy, 0), "z", seg=20)]
    w.add("steel", *(turned(p, 76, (hx, hy, 0)) for p in head), group="hammer", inside=True)
    for s in (1, -1):
        w.add("bright", turning([(s * z, r, *c) for z, r, *c in coil(5.6, 8.3, 5.0, 3, .8)][::s], (hx, hy, 0), "z", seg=18), inside=True)
        w.add("bright", block([(hx - 25, hy - 4.6), (hx + 1, hy - 5.0), (hx + 1, hy - 4.0), (hx - 25, hy - 3.6)], *sorted((s * 6.2, s * 7.2))), inside=True)
    tx, ty = trigger
    w.add("steel", plate([(tx - 14, floor, 0), (tx - 15, ty + 9, 2), (tx - 3, ty + 9.5, 2), (tx + 16, ty + 6, 2), (tx + 17, floor, 0)], -4, 4, .8), inside=True)
    w.add("steel", plate([(tx - 12, ty + 8, 0), (tx - 13, ty + 15, 1.5), (tx - 9, ty + 16.5, 1.5), (tx - 4, ty + 13.5, 2), (tx + 6, ty + 10, 1), (tx + 6, ty + 6, 0)], -1.9, 1.9, .5), inside=True)
    w.add("steel", turning([(-8.8, 0), (-8.8, 4.6), (-4.6, 4.6, .3), (-4.4, 3.2, .3), (4.4, 3.2, .3), (4.6, 4.6, .3), (8.8, 4.6), (8.8, 0)], (*selector, 0), "z", seg=18), inside=True)


def buffer(w, x):
    """The end of the buffer in its tube, just behind the carrier, and the pin that keeps it there. x: the front of its ring."""
    w.add("bright", turning([(x - 2.0, 12.4), (x - 1.2, 12.0, .4), (x - 1.2, 8.6, .3), (x - 2.0, 8.0, .3), (x - 2.0, 0)], seg=32), inside=True)
    w.add("steel", turning([(-14.2, 1.7), (-10.8, 1.7, .8), (-10.2, 0)], (x + .4, 0, 0), "y", seg=12), inside=True)


def cartridge(x, y, z, seg=12):
    """A whole 5.56 mm round that is seen for a moment only, with its base at x: brass, bullet."""
    return (turning([(x, 0), (x, 4.8), (x + 1.2, 4.8), (x + 2.2, 4.1, None), (x + 3.2, 4.8), (x + 36, 4.6, None), (x + 39, 3.2, None), (x + 44, 3.2)], (0, y, z), seg=seg),
            turning([(x + 43.5, 2.8), (x + 47, 2.8, None), (x + 52, 1.8, None), (x + 56.5, .5, None), (x + 57, 0)], (0, y, z), seg=seg))


def chambered(w, face, hidden):
    """A round in the chamber. It rests out of sight, `hidden` mm further ahead, and only the show inspection brings it back:
    in every other clip the bolt may be open on an empty chamber."""
    for zone, part in zip(("accent", "copper"), cartridge(face - 1.4 + hidden, 0, 0, 14)):
        w.add(zone, part, group="chambered", inside=True)
