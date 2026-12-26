"""The show inspection: a weapon opens up in the hands, the way it really comes apart, and snaps shut again.

Read by moves.py as the clip "show" of a weapon. Written like the clips there, with two more things.
rides: {part: the parts it takes along}. A part that rides on another one keeps its own keys, given as if the other had not moved.
Poses are given by what the player should look at, with aim(): which spot of the weapon is where in the picture, and how far away.
"""
import math

import numpy as np
from scipy.spatial.transform import Rotation

from roster import ar15
from roster.keys import OFFSCREEN, REST, VIEW, near, on, settled


def swung(spot, about, pitch):
    """Where a spot of a part is once the part has turned about a pin by so many degrees."""
    return np.array(about) + Rotation.from_euler("X", pitch, degrees=True).apply(np.array(spot, float) - about)


def aim(name, grip, spot, x, y, away, **turn):
    """The pose of a weapon that brings a spot of it to a place in the picture: x to the right and y up, 1 being half the height
    of the picture, away in mm. grip: the weapon's socket "grip", which it turns about. turn: yaw, pitch and roll as in a clip."""
    view = VIEW[name]
    eye, half = Rotation.from_euler("YXZ", view["turn"], degrees=True), math.tan(math.radians(view["fov"] / 2))
    seen = lambda p: eye.inv().apply(np.array(p, float) - view["eye"])
    turned = Rotation.from_euler("YXZ", [turn.get(k, 0) for k in ("yaw", "pitch", "roll")], degrees=True).apply(seen(spot) - seen(grip))
    shift = np.array([x * half * away, y * half * away, -away]) - seen(grip) - turned
    return {**dict(zip("xyz", shift.round(1).tolist())), "yaw": 0, "pitch": 0, "roll": 0, **turn}


def rifle(name, grip, pin, pivot, hammer, chamber=46):
    """A rifle of the AR-15 family. Its rear pin comes out, it swings open at the front pin and hangs there by its own weight, and
    the handle draws the bolt out with the round it holds. grip, pin, pivot: sockets, the last two being the rear and front pin.
    hammer: its pin. chamber: how far ahead the round of the chamber rests in every other clip."""
    U, BORE = "upper", 197.5
    THUMB = {'thumb-metacarpal': (-12.4, 19.7, -10.7), 'thumb-phalanx-proximal': (-4.1, 0, 0), 'thumb-phalanx-distal': (1.2, 0, 0)}  # as in the hold: opened, it would go through the handguard
    see = lambda spot, x, y, away, **turn: aim(name, grip, spot, x, y, away, **turn)
    tail = lambda pitch: swung((0, BORE, pin[2] - 20), pivot, pitch)
    lean = lambda a, **k: {c: a[c] + k.get(c, 0) for c in REST}
    left = see((0, 150, -150), 0, .02, 400, yaw=50, pitch=22, roll=10)
    right = see(pin, -.35, .08, 255, yaw=-42, pitch=6, roll=22)
    look = see(tail(44), -.05, .3, 175, yaw=-14, pitch=47, roll=6)
    rounds = see((0, 165, -120), 0, .12, 165, yaw=-24, pitch=55, roll=-6)
    lock = see((0, 160, -178), .02, .05, 150, yaw=-14, pitch=60, roll=8)  # on to the hammer and its springs
    stand = see(swung((0, BORE, -160), pivot, 68), .12, -.24, 310, yaw=-20, pitch=12, roll=-6)
    port = see(swung((0, BORE, -105), pivot, 68), .1, -.08, 190, yaw=2, pitch=16, roll=-14)  # close to the open chamber
    out, home = 6.95, 8.45  # when the bolt is drawn, and when it is home again
    drawn = lambda rest=0: [(0, dict(z=rest)), (out, dict(z=rest)), (out + .32, dict(z=rest - 50)), (home - .15, dict(z=rest - 50)), (home, dict(z=rest))]
    off = lambda hold, part, *by: on(hold, part, off=by)  # a small part is taken straight from the side, with the fingers already round it
    clear = lambda x, y: near("swing", U, x, y, 0, angles=THUMB)
    BACK = near("safe", None, -46, -4, -6)  # the right hand comes off the grip and goes back to it from the right
    half = {c: (left[c] + right[c]) / 2 for c in REST}
    return dict(
        length=10.75, swings=4.0,
        weapon=[(0, {}), (.55, left), (1.2, lean(left, yaw=5, roll=6, y=6)), (1.44, lean(half, z=-110, y=-10)), (1.7, right), (2.9, lean(right, roll=5, pitch=2)), (3.10, lean(right, pitch=10)), (3.30, lean(look, pitch=-8)), (3.6, look), (4.2, lean(look, pitch=2)), (4.6, rounds), (5.15, lean(rounds, yaw=3, roll=-3)), (5.65, lock), (6.05, lean(lock, yaw=3, roll=3)),
                (6.5, stand), (out, stand), (out + .15, lean(stand, y=-6)), (out + .32, lean(stand, y=5, pitch=2)), (7.45, stand), (7.80, port), (8.12, lean(port, roll=-3)), (home, stand), (home + .15, lean(stand, roll=4)),
                (9.15, lean(right, y=-10)), (9.95, right), (10.17, lean({c: right[c] / 2 for c in REST}, z=-90, y=-10)), (10.35, dict(x=4, y=-7, z=-5, yaw=-1, pitch=-1.7, roll=-2.4)), (10.49, dict(x=-1, y=2, z=4.5, yaw=.2, pitch=.5, roll=.7)), (10.75, REST)],
        about=dict(upper="pivot", hammer=hammer), rides=dict(upper=ar15.UPPER),
        parts=dict(upper=[(0, {}), (3.02, {}), (3.22, dict(pitch=40)), (3.30, dict(pitch=46)), (3.5, dict(pitch=42)), (4.2, dict(pitch=44)), (4.6, dict(pitch=68)), (home + .2, dict(pitch=68)), (8.97, dict(pitch=30)), (9.09, dict(pitch=0))],
                   charge=drawn(), bolt=drawn(), chambered=drawn(-chamber), takedown=[(0, {}), (2.40, {}), (2.62, dict(x=-20)), (9.46, dict(x=-20)), (9.60, dict(x=0))]),
        hands=dict(left=[(0, "support"), (.10, "support"), (.24, near("support", None, 20, -50, 0)), (.60, dict(OFFSCREEN)), (1.2, dict(OFFSCREEN)), (1.65, clear(54, 0)), (1.85, on("swing", U)), (6.2, on("swing", U)), (6.35, clear(54, 0)), (6.65, near("charge", "charge", 60, -20, 4)), (6.80, off("charge", "charge", 12, -6, 2)), (6.85, on("charge", "charge")),
                         (home + .05, on("charge", "charge")), (home + .09, off("charge", "charge", 12, -6, 2)), (home + .15, near("charge", "charge", 60, -20, 4)), (home + .29, clear(54, 0)), (home + .40, on("swing", U)), (9.96, on("swing", U)), (10.08, clear(54, -10)), (10.2, near("support", None, 30, -56, 0)), (10.33, "support"), (10.75, "support")],
                   right=[(0, "grip"), (.15, "safe"), (1.86, "safe"), (1.98, BACK), (2.14, near("pin", None, -58, -4, 0)), (2.26, off("pin", "takedown", -14, 0, 0)), (2.31, on("pin", "takedown")), (2.62, on("pin", "takedown")), (2.66, off("pin", "takedown", -14, 0, 0)), (2.74, near("pin", None, -50, -4, 0)), (2.86, BACK), (2.98, "safe"), (9.09, "safe"), (9.20, BACK), (9.32, near("pin", "takedown", -50, -4, 0)), (9.40, off("pin", "takedown", -14, 0, 0)), (9.45, on("pin", "takedown")), (9.71, on("pin", "takedown")), (9.75, off("pin", "takedown", -14, 0, 0)), (9.83, near("pin", None, -50, -4, 0)), (9.95, BACK), (10.07, "safe"), (10.55, "grip"), (10.75, "grip")]),
        events=[(.20, "hurry", .5), (1.42, "hurry", .7), (1.85, "grab", .5), (2.62, "pin-out"), (3.12, "hurry"), (3.30, "hinge-open"), (4.45, "hurry", .5), (6.85, "grab", .4), (out + .32, "bolt-back"), (home, "bolt-home"), (8.85, "grab", .4), (8.98, "hurry"),
                (9.09, "hinge-shut"), (9.60, "pin-in"), (10.12, "hurry", .6), (10.33, "grab"), (10.4, "shoulder", .6), (10.55, "ready")])
