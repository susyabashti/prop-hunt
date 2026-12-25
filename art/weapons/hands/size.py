"""One pair of gloves for hands of different sizes.

Every cut is drawn on the same bare hand (base.py) and then brought to two sizes, a slim one and a broad one. The file
holds the slim glove and, as the shape "broad", the way to the other. The game and the page mix the two for each Hunter.

A glove grows on the back, at the sides and at the wrist. The palm side stays where it is and fingers keep their length,
so every grip that was solved for one size holds for all.
"""
import numpy as np

from hands.arm import HUNTERS
from hands.base import FINGERS, LINKS
from hands.gloves import ease

SLIM, BROAD = "tinker", "harbormaster"
BREADTH, DEPTH, WRIST = 81.0, 36.0, (52.8, 37.7)  # of the bare hand: over the knuckles, through the palm, at the wrist
FINGER = 9.0  # how thick a finger is, from its middle


def fit(v, n, hand, own, at, who):
    """The glove v for the hand of `who`. n: outward directions, hand: a gloves.Hand, own: each finger's share of a point."""
    (breadth, depth), wrist = HUNTERS[who]["hand"], (HUNTERS[who]["wide"][0], HUNTERS[who]["tall"][0])
    x, y, z = v.T
    more, on = breadth / BREADTH - 1, own.sum(1).clip(0, 1)
    near = 1 - ease(5, 62, z)                                # 1 at the wrist, 0 at the knuckles
    wide = more + (wrist[0] / WRIST[0] - 1 - more) * near
    middle = -10 + 11 * near
    root = np.array([at[LINKS[f][0 if f == "thumb" else 1]][0] for f in FINGERS])
    # the palm spreads, and each finger moves along with its knuckle
    dx = (x - middle) * wide * (1 - on) + (own * (root - middle[:, None])).sum(1) * wide
    # the back of the hand rises, the wrist grows all round
    back = ease(-.3, .7, n[:, 1]) * (1 - on)
    up = back * .8 * (depth - DEPTH) * (1 - near) * (1 - .45 * ease(66, 98, z))
    swell = (y + .8) * (wrist[1] / WRIST[1] - 1) * np.where(y > -.8, 1 - ease(8, 56, z), 1 - ease(0, 28, z)) * (1 - on)
    # fingers grow everywhere but on the pad
    thick = (FINGER * more * on * (1 - ease(1.6, 2.5, hand.side)))[:, None] * n
    return v + np.stack([dx, up + swell, 0 * z], 1) + thick
