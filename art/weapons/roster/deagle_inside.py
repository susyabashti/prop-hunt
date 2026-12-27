"""The inside of a Desert Eagle: what one sees once its barrel is lifted off and its slide drawn forward.

Places are in millimetres in the kit's axes: x along the barrel, the bore at y = 0, z to the ejection side.
After Magnum Research's operating instructions: the lock on the right side turns while its pin is pushed in from the
left, the barrel comes off forward and up, and the slide goes off the front with the two recoil springs hanging under
it. The bolt turns in the slide, like a rifle's, and stands out of its front into the back of the barrel.
"""
import math

from kit import lathe, rod
from parts import block, cartridge, turned
from roster.ak47_inside import coil, hidden

BOLT, CHAMBER = 10.0, 52.0  # how far behind its back face the bolt and the chamber reach into the barrel
SPRINGS, APART = -12.8, 6.4  # where the two recoil springs lie, under the chamber and beside each other


def recess(circle, x0):
    """The rings that open the back of the barrel: the hole the bolt locks into, and the chamber ahead of it."""
    return [circle(7.05, x0 + CHAMBER), circle(7.05, x0 + BOLT + .6), circle(9.6, x0 + BOLT), circle(9.6, x0 + .5), circle(10.0, x0)]


def bolt(w, face):
    """The rotating bolt, standing out of the front of the slide: a round body with its lugs at the head."""
    hidden(w, "bright", lathe([(-1, 0), (-1, 8.4, .2), (BOLT - .6, 8.4, .6), (BOLT - .2, 7.8, .2), (BOLT - .2, 0)], (face, 0, 0), "x", seg=20), group="slide")
    for k in range(6):
        lug = block([(face + BOLT - 8.0, 7.6), (face + BOLT - 1.0, 7.6), (face + BOLT - .4, 9.3), (face + BOLT - 7.0, 9.3)], -2.1, 2.1)
        hidden(w, "steel", turned(lug, 15 + k * 60, (face, 0, 0), "x"), group="slide")
    hidden(w, "dark", block([(face - 1, 8.3), (face + BOLT, 8.3), (face + BOLT, 9.0), (face - 1, 9.0)], -1.0, 1.0), group="slide")  # the extractor


def chambered(w, face):
    """The round in the chamber, against the bolt face."""
    brass, ball = cartridge(40.0, 32.6, 6.9, 6.7, 6.35, x=face + BOLT + .1, seg=18)
    hidden(w, "accent", brass, group="chambered")
    hidden(w, "copper", ball, group="chambered")


def springs(w, back, front):
    """The two recoil springs on their rods, held together by the plate at the back. They leave with the slide."""
    add = lambda zone, *p: hidden(w, zone, *p, group="recoil")
    for z in (-APART, APART):
        add("steel", rod(back + 2, front, SPRINGS, 1.3, z=z, bevel=.3, seg=8))
        add("bright", lathe(coil(back + 4, front - 6, 2.4, 44, .65), (0, SPRINGS, z), seg=6, corners=1))
        add("steel", lathe([(front - 4, 0), (front - 4, 2.4, .3), (front, 2.4, .3), (front, 0)], (0, SPRINGS, z), seg=10))
    add("steel", block([(back - .5, -15.1), (back + 3, -15.1), (back + 3, -10.2), (back - .5, -10.2)], -9.0, 9.0))


def rails(w, x0, x1):
    """The two rails on top of the frame that the slide runs on."""
    for s in (-1, 1):
        hidden(w, "steel", block([(x0, -15.4), (x1, -15.4), (x1, -14.3), (x0, -14.3)], *sorted((9.0 * s, 10.8 * s))))


def underside(w, x0, x1):
    """The grooves the rails run in, seen on the slide once it is off."""
    for s in (-1, 1):
        hidden(w, "dark", block([(x0, -15.28), (x1, -15.28), (x1, -15.1), (x0, -15.1)], *sorted((3.0 * s, 8.4 * s))), group="slide")
