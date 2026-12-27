"""The inside of an MP5: what one sees once the stock is pulled off and the bolt group drawn out of the back.

Places are in millimetres in the kit's axes: x along the barrel, the bore of the muzzle at y = 0, z to the ejection side.
After the H&K armorer's manual: the carrier has the tube of the recoil spring welded on top, the bolt head carries the
two locking rollers, and the spring rides on its own guide rod that bears against the end of the stock.
"""
import numpy as np

from kit import lathe, plate, rod, skin
from parts import block, cartridge
from roster.ak47_inside import coil, hidden

AXIS, TUBE = 22.4, 33.0  # the bolt head, and the tube of the spring above it
SHEET = 1.2


def lining(w, rings, CY, upto):
    """The inside of the receiver, seen from behind once the stock and the bolt group are out: a plain tube inside the sheet
    with the rim of the sheet round its mouth. It stops at `upto`, short of the port and its hollow."""
    half, over = 11.4, 12.6  # inside every outline of the sheet, its grooves too

    def inner(ring):
        out = []
        for x, y, z in ring:
            z = min(half, max(-half, z))
            out.append((x, min(CY + (over ** 2 - z ** 2) ** .5, max(2.0, y)), z))
        return out
    tube = [inner(r) for r in rings if r[0][0] < upto]
    tube.append([(upto, y, z) for _, y, z in tube[-1]])
    hidden(w, "dark", skin(tube, 30, caps=(False, True), inward=True), group="base")
    hidden(w, "steel", skin([rings[0], inner(rings[0])], 60, caps=(False, False)), group="base")


def bolt(w, back, p0, p1):
    """What comes out with the bolt head: the carrier behind it, the rollers, and the spring's tube on top.
    back: the rear end of the carrier. p0, p1: the ends of the port."""
    add = lambda zone, *p: hidden(w, zone, *p, group="bolt")
    # the carrier: a flat sided block, a rail either side at the bottom, and the tail that rides over the hammer
    add("steel", plate([(back, 11, 1.5), (p0 + 1, 11, 1), (p0 + 1, 30.5, 1.5), (back + 6, 30.5, 1.5), (back, 26, 2)], -9.6, 9.6, 1.8))
    add("bright", block([(back, 11), (p0 + 1, 11), (p0 + 1, 15), (back, 15)], -12.0, 12.0))
    add("steel", block([(back, 6.5), (back + 14, 6.5), (back + 18, 11.5), (back, 11.5)], -5.0, 5.0))
    for x in (back + 14, back + 26):
        add("dark", block([(x, 17), (x + 2.2, 17), (x + 2.2, 27), (x, 27)], -9.75, 9.75))
    add("dark", lathe([(p1 - 13.4, 0), (p1 - 13.4, 12.35), (p1 - 12.2, 12.35), (p1 - 12.2, 0)], (0, AXIS, 0), seg=28))
    for s in (1, -1):  # the two rollers that lock it
        add("bright", lathe([(17.6, 0), (17.6, 3.3, .5), (27.2, 3.3, .5), (27.2, 0)], (p1 - 2.5, 0, s * 9.6), "y", seg=14))
    # the tube of the recoil spring, welded along the top
    tip = p1 + 58
    add("steel", lathe([(back, 4.9), (back, 6.4, .5), (tip - 2, 6.4, .3), (tip, 5.4, .6), (tip, 0), (tip - 3, 0), (tip - 3, 4.9)], (0, TUBE, 0), seg=18))
    add("dark", lathe([(back + 60, 0), (back + 60, 4.9), (back + 60.4, 0)], (0, TUBE, 0), seg=18))
    add("dark", block([(back + 4, 29), (p0 - 4, 29), (p0 - 4, 30.6), (back + 4, 30.6)], -6.2, 6.2))


def spring(w, end, front):
    """The recoil spring on its guide rod. end: the end of the rod, against the stock. front: deep inside the tube."""
    add = lambda zone, *p: hidden(w, zone, *p, group="spring")
    add("steel", lathe([(end, 0), (end, 3.4, .8), (end + 3, 5.2, .6), (end + 7, 5.2, .5), (end + 7, 0)], (0, TUBE, 0), seg=14))
    add("steel", rod(end + 6, front, TUBE, 1.7, bevel=.2, seg=8))
    add("bright", lathe(coil(end + 7, front, 4.6, 30, .8), (0, TUBE, 0), seg=8, corners=1))


def chambered(w, face, ahead):
    """A 9 x 19 round. It rests out of sight, `ahead` further on, and only the show inspection brings it back."""
    brass, tip = cartridge(29.7, 19.2, 4.95, 4.85, 4.5, face + ahead - 1.0, AXIS, 0, seg=14)
    hidden(w, "accent", brass, group="chambered")
    hidden(w, "copper", tip, group="chambered")
