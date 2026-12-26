"""The show inspection: a weapon opens up in the hands, the way it really comes apart, and snaps shut again.

Read by moves.py as the clip "show" of a weapon. Written like the clips there, with two more things.
rides: {part: the parts it takes along}. A part that rides on another one keeps its own keys, given as if the other had not moved.
Poses are given by what the player should look at, with aim(): which spot of the weapon is where in the picture, and how far away.
"""
import math

import numpy as np
from scipy.spatial.transform import Rotation

from roster import ar15
from roster.keys import OFFSCREEN, REST, VIEW, near, on


def swung(spot, about, pitch):
    """Where a spot of a part is once the part has turned about a pin by so many degrees."""
    return np.array(about) + Rotation.from_euler("X", pitch, degrees=True).apply(np.array(spot, float) - about)


def facing(name, barrel, top, last=None):
    """The turn that points the barrel and the top of a weapon these ways, as the player sees it: x right, y up, z back.
    last: the turn before, so that the weapon goes the short way round."""
    b, t = (np.array(q, float) for q in (barrel, top))
    b, side = b / np.linalg.norm(b), np.cross(t, b)
    side /= np.linalg.norm(side)
    to = np.stack([side, np.cross(b, side), b], 1)
    turn = (Rotation.from_matrix(to) * Rotation.from_euler("YXZ", VIEW[name]["turn"], degrees=True)).as_euler("YXZ", degrees=True)
    if last:
        turn = [a + 360 * round((last[c] - a) / 360) for a, c in zip(turn, ("yaw", "pitch", "roll"))]
    return dict(zip(("yaw", "pitch", "roll"), (float(round(a, 1)) for a in turn)))


def aim(name, grip, spot, x, y, away, **turn):
    """The pose of a weapon that brings a spot of it to a place in the picture: x to the right and y up, 1 being half the height
    of the picture, away in mm. grip: the weapon's socket "grip", which it turns about. turn: yaw, pitch and roll as in a clip."""
    view = VIEW[name]
    eye, half = Rotation.from_euler("YXZ", view["turn"], degrees=True), math.tan(math.radians(view["fov"] / 2))
    seen = lambda p: eye.inv().apply(np.array(p, float) - view["eye"])
    turned = Rotation.from_euler("YXZ", [turn.get(k, 0) for k in ("yaw", "pitch", "roll")], degrees=True).apply(seen(spot) - seen(grip))
    shift = np.array([x * half * away, y * half * away, -away]) - seen(grip) - turned
    return {**dict(zip("xyz", shift.round(1).tolist())), "yaw": 0, "pitch": 0, "roll": 0, **turn}


def lean(pose, **k):
    """A pose moved and turned a little further."""
    return {c: pose[c] + k.get(c, 0) for c in REST}


def thrown(t0, t1, a, b, wind=.05, over=.07):
    """The keys of a heavy thing that is thrown from one pose to the next. It swings back first, is fastest half way, goes too
    far and comes back. wind, over: how far, as a share of the way."""
    way = lambda u: {c: a[c] + (b[c] - a[c]) * u for c in REST}
    set_off = t0 + min(.07, (t1 - t0) * .3)
    return [(t0, a), (set_off, way(-wind)), (set_off + (t1 - set_off) * .5, way(.58)), (t1, way(1 + over)), (t1 + .09, way(1 - over * .4)), (t1 + .20, b)]


def rifle(name, grip, pin, pivot, chamber=46):
    """A rifle of the AR-15 family, handled the way a soldier does who has done it a thousand times. The handle is torn back for a
    look at the brass, the forward assist is hit, the rear pin is slammed out, and the rifle breaks open at the front pin. The
    bolt is torn out with the round it holds and rammed home, the rifle is thrown shut and the pin slammed in again.
    Every throw is over in a quarter of a second and then there is something to see. No hand waits for the other.
    grip, pin, pivot: sockets, the last two being the rear and front pin. chamber: how far ahead the round of the chamber rests
    in every other clip."""
    U, BORE = "upper", 197.5
    tail = lambda pitch: swung((0, BORE, pin[2] - 20), pivot, pitch)
    see = lambda spot, x, y, away, barrel, top, last=None: aim(name, grip, spot, x, y, away, **facing(name, barrel, top, last))
    WIDE, FULL = 44, 70  # how far it swings open, in degrees
    left = see((0, 168, -140), .04, -.10, 325, (-.42, .80, -.42), (.80, .50, .32))
    port = see((-8, 205, -175), .10, -.02, 215, (-.36, .36, -.86), (-.78, .55, .30))
    brass = see((-14, 203, -108), .02, .02, 245, (-.36, .52, -.78), (-.88, -.16, .34), port)
    side = see((14, 178, -190), .06, -.04, 255, (-.58, .42, -.70), (.70, .66, .26))
    look = see(tail(WIDE), -.02, .16, 178, (-.42, .62, -.66), (.16, .80, .58))
    rounds = see((0, 176, -130), .0, -.06, 170, (-.62, .48, -.62), (.20, .70, .68), look)
    stand = see(swung((0, BORE, -185), pivot, FULL), .0, .02, 270, (-.36, .34, -.87), (.12, .93, .34), look)
    barrel_in = see(swung((0, BORE, -175), pivot, FULL), -.02, -.34, 265, (-.30, .28, -.91), (-.16, .93, .34), look)
    shut = lean(port, x=14, y=-6, yaw=-4, roll=6)

    CHECK, SEEN, ASSIST, OUT, OPEN, CLOSER, STAND = 1.94, 2.70, 3.24, 3.92, 4.60, 5.56, 6.46
    TORN, HOME, SHUT, IN, BACK = 7.02, 7.80, 8.38, 8.80, 9.54
    weapon = [*thrown(0, .38, REST, left), (1.18, lean(left, yaw=4, roll=5, y=5)),
              *thrown(1.34, 1.70, lean(left, yaw=5, roll=6, y=6), port), (CHECK - .03, lean(port, y=-6)), (CHECK + .08, lean(port, x=5, y=10, z=14, pitch=4)), (CHECK + .30, lean(brass, y=6, pitch=2)), (CHECK + .40, brass), (SEEN - .08, lean(brass, roll=5, z=6)), (SEEN + .06, lean(port, z=-12, y=-8, pitch=-3)), (SEEN + .2, port),
              (ASSIST - .04, lean(port, x=62, y=-34, z=-20, yaw=2)), *thrown(ASSIST + .12, ASSIST + .42, lean(port, x=58, y=-30, z=-14), side),
              (OUT + .16, side), (OUT + .34, lean(side, y=-34, z=10, pitch=-17, roll=5)), (OPEN - .06, lean(look, y=-22, pitch=-14, z=-10)), (OPEN + .06, lean(look, y=14, pitch=7)), (OPEN + .17, lean(look, y=-5, pitch=-3)), (OPEN + .30, look),
              *thrown(CLOSER - .16, CLOSER + .12, lean(look, yaw=3, roll=-3), rounds), (CLOSER + .62, lean(rounds, yaw=4, roll=-6, z=8)),
              *thrown(STAND - .20, STAND + .12, lean(rounds, yaw=5, roll=-7, z=9), stand), (TORN - .05, lean(stand, y=-8, roll=3)), (TORN + .08, lean(stand, y=16, x=-6, pitch=5, roll=7)), (TORN + .22, lean(barrel_in, y=5)), (HOME - .10, lean(barrel_in, roll=-4)),
              (HOME + .02, lean(stand, y=-14, pitch=-5, roll=-4)), (HOME + .14, lean(stand, y=4, pitch=2)), (HOME + .30, lean(stand, y=18, z=10, pitch=9, roll=6)), (SHUT - .03, lean(shut, y=2, z=26, pitch=-7, roll=-12)), (SHUT + .09, lean(shut, y=9, pitch=4, roll=5)), (SHUT + .20, lean(shut, x=20, y=-8)),
              (IN - .05, lean(shut, x=66, y=-30, z=-10, roll=-3)), (IN + .25, lean(shut, roll=4, z=6)), (IN + .36, lean(shut, z=-16, y=-4)), (IN + .43, lean(shut, z=16, y=3)),
              *thrown(IN + .46, BACK, lean(shut, z=6), REST, over=.05)[:-1], (BACK + .22, REST), (BACK + .7, REST)]
    pull = lambda rest=0: [(0, dict(z=rest)), (CHECK, dict(z=rest)), (CHECK + .06, dict(z=rest - 34)), (SEEN, dict(z=rest - 34)), (SEEN + .05, dict(z=rest)),
                           (TORN, dict(z=rest)), (TORN + .08, dict(z=rest - 66)), (HOME - .06, dict(z=rest - 66)), (HOME, dict(z=rest))]
    off = lambda hold, part, *by: on(hold, part, off=by)
    claw = lambda hold, part, *by: dict(hold=hold, on=part, off=by, fingers_like="claw")
    hook = lambda hold, part, *by: dict(hold=hold, on=part, off=by, fingers_like="hook")
    FREED = dict(claw("safe", None, -16, 2, -52), angles={"thumb-metacarpal": (-14, 0, -6)})  # the thumb comes back over the grip first
    HIT, QUICK = dict(ease="in"), dict(ease="out")
    left_hand = [(0, "support"), (.05, "support"), (.13, claw("support", None, 10, -56, -4)), (.30, dict(OFFSCREEN)), (1.42, dict(OFFSCREEN)), (1.66, claw("yank", "charge", 50, -16, -30)), (1.80, on("yank", "charge")),
                 (SEEN, on("yank", "charge")), (SEEN + .004, on("yank", "charge", when=SEEN)), (SEEN + .08, hook("yank", None, 34, 0, -52)), (SEEN + .24, claw("support", None, 10, -62, 4)), (SEEN + .34, "support"),
                 (OUT - .34, "support"), (OUT - .16, off("ram", None, 58, -44, -30)), (OUT, on("ram", None), HIT), (OUT + .05, on("ram", None)), (OUT + .13, off("ram", None, 44, 6, 20), QUICK), (OUT + .26, claw("swing", U, 40, 8, 0)), (OUT + .38, on("swing", U)),
                 (STAND - .02, on("swing", U)), (STAND + .13, hook("swing", U, 52, 12, -20)), (STAND + .30, hook("yank", "charge", 56, 2, 10)), (STAND + .42, on("yank", "charge")),
                 (HOME + .05, on("yank", "charge")), (HOME + .14, hook("yank", "charge", 56, 2, 10)), (HOME + .28, hook("swing", U, 52, 12, -20)), (HOME + .38, on("swing", U)),
                 (IN + .33, on("swing", U)), (IN + .41, claw("swing", U, 52, 10, 0)), (IN + .50, claw("support", None, 10, -58, 0)), (IN + .60, "support"), (BACK + .7, "support")]
    right_hand = [(0, "grip"), (.10, "safe"), (SEEN + .28, "safe"), (SEEN + .35, FREED), (SEEN + .43, off("assist", None, -34, -4, -80)), (ASSIST, on("assist", "assist"), HIT), (ASSIST + .05, on("assist", "assist")), (ASSIST + .13, off("assist", None, -30, -6, -60), QUICK), (ASSIST + .21, FREED), (ASSIST + .32, "safe"),
                  (SHUT + .12, "safe"), (SHUT + .19, FREED), (SHUT + .28, off("slam", None, -70, -34, -60)), (IN, on("slam", "takedown"), HIT), (IN + .05, on("slam", "takedown")), (IN + .13, off("slam", None, -46, -34, -40), QUICK), (IN + .23, FREED), (IN + .31, "safe"), (BACK + .3, "safe"), (BACK + .45, "grip"), (BACK + .7, "grip")]
    return dict(
        length=BACK + .7, swings=5.2, hard=2.2, weapon=weapon, about=dict(upper="pivot"), rides=dict(upper=ar15.UPPER),
        parts=dict(upper=[(0, {}), (OPEN - .10, {}), (OPEN, dict(pitch=WIDE + 5)), (OPEN + .09, dict(pitch=WIDE - 6)), (OPEN + .18, dict(pitch=WIDE + 1)), (OPEN + .28, dict(pitch=WIDE)), (CLOSER - .1, dict(pitch=WIDE)), (CLOSER + .14, dict(pitch=FULL + 3)), (CLOSER + .28, dict(pitch=FULL)),
                          (SHUT - .16, dict(pitch=FULL)), (SHUT - .06, dict(pitch=FULL * .55)), (SHUT, dict(pitch=0))],
                   charge=pull(), bolt=pull(), chambered=pull(-chamber), takedown=[(0, {}), (OUT, {}), (OUT + .02, dict(x=-20)), (IN - .01, dict(x=-20)), (IN + .01, dict(x=0))], assist=[(0, {}), (ASSIST - .01, {}), (ASSIST + .01, dict(z=3)), (ASSIST + .08, dict(z=0))]),
        hands=dict(left=left_hand, right=right_hand),
        events=[(.06, "hurry", 1), (1.42, "hurry", 1), (1.79, "grab", 1), (1.79, "slap", .6), (CHECK + .06, "bolt-back", 1), (SEEN + .05, "bolt-home", 1), (SEEN + .34, "grab", 1), (SEEN + .34, "slap", .6), (ASSIST, "slap", 1), (ASSIST + .2, "hurry", .7), (OUT, "pin-out", 1), (OUT + .36, "grab", .8), (OPEN - .10, "hurry", 1), (OPEN, "hinge-open", 1),
                (CLOSER - .1, "hurry", .8), (STAND - .1, "hurry", .8), (STAND + .41, "grab", 1), (STAND + .41, "slap", .6), (TORN + .08, "bolt-back", 1), (HOME, "bolt-home", 1), (HOME + .38, "grab", .8), (SHUT - .14, "hurry", 1), (SHUT, "hinge-shut", 1), (SHUT, "slap", .8), (IN, "pin-in", 1), (IN + .31, "grab", 1), (IN + .58, "grab", 1), (IN + .58, "slap", .6), (BACK - .2, "hurry", .8), (BACK, "shoulder", 1), (BACK + .45, "ready")])
