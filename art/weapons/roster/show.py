"""The show inspection: a weapon opens up in the hands, the way it really comes apart, and snaps shut again.

Read by moves.py as the clip "show" of a weapon. Written like the clips there, with two more things.
rides: {part: the parts it takes along}. A part that rides on another one keeps its own keys, given as if the other had not moved.
Poses are given by what the player should look at, with aim(): which spot of the weapon is where in the picture, and how far away.
"""
import math

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation, Slerp

from roster import ar15
from roster.keys import OFFSCREEN, REST, VIEW, cocked, fetch, let_go, near, on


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


def rifle(name, grip, pin, pivot, chamber=46, bore=197.5, riders=ar15.UPPER, drop=0):
    """A rifle of the AR-15 family, handled the way a soldier does who has done it a thousand times. The handle is torn back for a
    look at the brass, the forward assist is hit, the rear pin is slammed out, and the rifle breaks open at the front pin. The
    bolt is torn out with the round it holds and rammed home, the rifle is thrown shut and the pin slammed in again.
    Every throw is over in a quarter of a second and then there is something to see. No hand waits for the other.
    grip, pin, pivot: sockets, the last two being the rear and front pin. bore: how high the barrel lies. drop: how much lower it is held while the bolt is out, so that the handle stays in the picture. chamber: how far ahead the round of the chamber rests
    in every other clip."""
    # Every place below is measured on the M4A1-S. Another rifle of the family has its receiver where its own rear pin is.
    off_by = np.subtract(pin, (-13.4, 174.3, -231.5))
    at = lambda x, y, z: tuple(np.add((x, y, z), off_by))
    U, BORE = "upper", bore
    tail = lambda pitch: swung((0, BORE, pin[2] - 20), pivot, pitch)
    see = lambda spot, x, y, away, barrel, top, last=None: aim(name, grip, spot, x, y, away, **facing(name, barrel, top, last))
    WIDE, FULL = 44, 70  # how far it swings open, in degrees
    left = see(at(0, 168, -140), .04, -.10, 325, (-.42, .80, -.42), (.80, .50, .32))
    port = see(at(-8, 205, -175), .10, -.02, 215, (-.36, .36, -.86), (-.78, .55, .30))
    brass = see(at(-14, 203, -108), .02, .02, 245, (-.36, .52, -.78), (-.88, -.16, .34), port)
    side = see(at(14, 178, -190), .06, -.04, 255, (-.58, .42, -.70), (.70, .66, .26))
    look = see(tail(WIDE), -.02, .16, 178, (-.42, .62, -.66), (.16, .80, .58))
    rounds = see(at(0, 176, -130), .0, -.06, 170, (-.62, .48, -.62), (.20, .70, .68), look)
    stand = see(swung((0, BORE, -185 + off_by[2]), pivot, FULL), .0, .02, 270, (-.36, .34, -.87), (.12, .93, .34), look)
    barrel_in = see(swung((0, BORE, -175 + off_by[2]), pivot, FULL), -.02, -.34 - drop, 265, (-.30, .28, -.91), (-.16, .93, .34), look)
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
        length=BACK + .7, swings=5.2, hard=2.2, weapon=weapon, about=dict(upper="pivot"), rides=dict(upper=riders),
        parts=dict(upper=[(0, {}), (OPEN - .10, {}), (OPEN, dict(pitch=WIDE + 5)), (OPEN + .09, dict(pitch=WIDE - 6)), (OPEN + .18, dict(pitch=WIDE + 1)), (OPEN + .28, dict(pitch=WIDE)), (CLOSER - .1, dict(pitch=WIDE)), (CLOSER + .14, dict(pitch=FULL + 3)), (CLOSER + .28, dict(pitch=FULL)),
                          (SHUT - .16, dict(pitch=FULL)), (SHUT - .06, dict(pitch=FULL * .55)), (SHUT, dict(pitch=0))],
                   charge=pull(), bolt=pull(), chambered=pull(-chamber), takedown=[(0, {}), (OUT, {}), (OUT + .02, dict(x=-20)), (IN - .01, dict(x=-20)), (IN + .01, dict(x=0))], assist=[(0, {}), (ASSIST - .01, {}), (ASSIST + .01, dict(z=3)), (ASSIST + .08, dict(z=0))]),
        hands=dict(left=left_hand, right=right_hand),
        events=[(.06, "hurry", 1), (1.42, "hurry", 1), (1.79, "grab", 1), (1.79, "slap", .6), (CHECK + .06, "bolt-back", 1), (SEEN + .05, "bolt-home", 1), (SEEN + .34, "grab", 1), (SEEN + .34, "slap", .6), (ASSIST, "slap", 1), (ASSIST + .2, "hurry", .7), (OUT, "pin-out", 1), (OUT + .36, "grab", .8), (OPEN - .10, "hurry", 1), (OPEN, "hinge-open", 1),
                (CLOSER - .1, "hurry", .8), (STAND - .1, "hurry", .8), (STAND + .41, "grab", 1), (STAND + .41, "slap", .6), (TORN + .08, "bolt-back", 1), (HOME, "bolt-home", 1), (HOME + .38, "grab", .8), (SHUT - .14, "hurry", 1), (SHUT, "hinge-shut", 1), (SHUT, "slap", .8), (IN, "pin-in", 1), (IN + .31, "grab", 1), (IN + .58, "grab", 1), (IN + .58, "slap", .6), (BACK - .2, "hurry", .8), (BACK, "shoulder", 1), (BACK + .45, "ready")])


# ---- the AK-47: nothing on it swings open, so three parts come off in the other hand and go back

def track(keys):
    """The weapon's keys as a curve, the same one clips.py draws."""
    times, rows, last = [], [], dict(REST)
    for t, k in keys:
        last = {**last, **k}
        times.append(t)
        rows.append([last[c] for c in REST])
    return PchipInterpolator(times, rows, axis=0)


class Carried:
    """Parts that leave the weapon. Where they go is given as the player sees it, while the weapon keeps moving underneath, so
    their keys, which are in the weapon's space, are worked out for every frame."""
    def __init__(self, name, grip, weapon, length):
        view = VIEW[name]
        self.curve, self.length = track(weapon), length
        eye = np.eye(4)
        eye[:3, :3], eye[:3, 3] = Rotation.from_euler("YXZ", view["turn"], degrees=True).as_matrix(), view["eye"]
        self.base = np.linalg.inv(eye)
        self.pivot = (self.base @ np.append(grip, 1))[:3]

    def weapon(self, t):
        d = self.curve(t)
        a, b = min(1, t / .1), min(1, max(0, self.length - t) / .2)  # as clips.py lets a heavy weapon swing
        d = np.concatenate([d[:3], self.curve(max(0, t - .03 * b))[3:5], self.curve(min(self.length, t + .025 * a))[5:]])
        to, out, back = np.eye(4), np.eye(4), np.eye(4)
        to[:3, 3], back[:3, 3] = self.pivot + d[:3], -self.pivot
        out[:3, :3] = Rotation.from_euler("YXZ", d[3:], degrees=True).as_matrix()
        return to @ out @ back @ self.base

    def path(self, about, stops):
        """Keys for a part that turns about `about`. stops: [(t, where)] or [(t, where, ease)], where being either a shift and
        turn in the weapon's space, written like any key, or (spot, barrel, top): where `about` is in view space (mm), and the
        ways in which the part's barrel and top direction point there."""
        about = np.array(about, float)

        def placed(where, t):
            if isinstance(where, dict):
                return (np.array([where.get(c, 0) for c in "xyz"], float),
                        Rotation.from_euler("YXZ", [where.get(c, 0) for c in ("yaw", "pitch", "roll")], degrees=True))
            spot, barrel, top = (np.array(q, float) for q in where)
            b = barrel / np.linalg.norm(barrel)
            side = np.cross(top, b)
            side /= np.linalg.norm(side)
            into = np.linalg.inv(self.weapon(t))
            turn = Rotation.from_matrix(into[:3, :3] @ np.stack([side, np.cross(b, side), b], 1))
            return (into @ np.append(spot, 1))[:3] - about, turn

        keys, before = [], None
        for i in range(int(round(self.length * 60)) + 1):
            t = i / 60
            k = max([j for j, s in enumerate(stops) if s[0] <= t + 1e-9], default=0)
            a, b = stops[k], stops[min(k + 1, len(stops) - 1)]
            u = 0 if b[0] <= a[0] else min(1, max(0, (t - a[0]) / (b[0] - a[0])))
            kind = b[2] if len(b) > 2 else "both"
            e = u * u if kind == "in" else 1 - (1 - u) ** 2 if kind == "out" else u * u * (3 - 2 * u)
            (p0, r0), (p1, r1) = placed(a[1], t), placed(b[1], t)
            shift = p0 * (1 - e) + p1 * e
            turn = Slerp([0, 1], Rotation.concatenate([r0, r1]))(e).as_euler("YXZ", degrees=True)
            if before is not None:  # the short way round from the frame before
                turn = turn + 360 * np.round((before - turn) / 360)
            before = turn
            keys.append((t, dict(zip(("x", "y", "z", "yaw", "pitch", "roll"), (float(v) for v in (*shift.round(2), *turn.round(2)))))))
        return keys


def ak(name, sockets, chamber=46):
    """An AK-47 cleared and stripped by someone who has done it a thousand times. The magazine is torn out, the handle pulled and
    the round in the chamber flies out. The catch is struck and the cover torn off, the spring pulled out, and the carrier ripped
    back and up with its long piston. That is held up to the light and rammed home, spring and cover follow, the cover is slapped
    down, the magazine slammed back in and the right hand racks it."""
    grip = sockets["grip"]
    half = math.tan(math.radians(VIEW[name]["fov"] / 2))
    view = lambda x, y, away: (x * half * away, y * half * away, -away)  # as in aim
    at = lambda x, y, z=0: (-z, y + 200.8, x - 445.4)  # from the millimetres of roster/ak47.py
    see = lambda spot, x, y, away, barrel, top, last=None: aim(name, grip, spot, x, y, away, **facing(name, barrel, top, last))

    left = see(at(360, 0), .02, -.06, 335, (-.44, .78, -.44), (.80, .52, .30))
    open_ = see(at(330, 25), -.02, -.14, 315, (-.60, .50, -.62), (.10, .76, .64), left)
    held, over = cocked(name)
    clear = lean(held, x=-22, y=4, z=66, yaw=12, pitch=15, roll=-10)  # as in the reload, but near and steep
    breech = see(at(400, 10), -.30, -.40, 265, (-.38, .64, -.67), (.12, .72, .68), open_)  # steep and large
    close = see(at(300, 25), .02, -.08, 290, (-.58, .60, -.55), (-.08, .72, .69), open_)
    feed = see(at(360, 0), .04, -.02, 330, (-.46, .72, -.52), (.66, .66, .36), close)  # the well looks down to the left hand
    rack = see(at(350, 10), .02, -.06, 300, (-.42, .38, -.82), (-.76, .58, .30), close)

    MAG, BRASS, SEEN, CATCH, OFF, AWAY, SPRING, OUT, CARRIER, RIP, SHOW = .34, 1.40, 1.78, 2.62, 2.84, 3.10, 3.42, 3.74, 4.10, 4.22, 4.74
    BACK, IN, HOME, BACKSPRING, SEAT, COVER, DOWN, LOAD, RACK, FREE_, END = 5.66, 5.92, 6.18, 6.66, 6.88, 7.34, 7.62, 8.28, 8.96, 9.14, 9.82

    weapon = [*thrown(0, .30, REST, left)[:-2], (MAG + .08, lean(left, yaw=3, roll=-5)), (MAG + .18, lean(left, y=-7, pitch=-4, roll=4)), (MAG + .34, lean(left, y=5)),
              *thrown(.82, 1.14, lean(left, yaw=4, roll=6, y=4), clear)[:-1], (BRASS - .05, clear), (BRASS + .08, lean(clear, z=18, pitch=4, roll=5)), (BRASS + .24, lean(clear, z=6, y=4)), (SEEN - .02, lean(clear, y=4, roll=-6)), (SEEN + .09, lean(clear, z=-16, y=-8, pitch=-4, roll=-3)), (SEEN + .22, clear),
              *thrown(CATCH - .50, CATCH - .15, clear, open_)[:-1], (CATCH - .04, lean(open_, x=46, z=-20, roll=-6)), (CATCH + .06, lean(open_, x=50, y=-18, z=-20, pitch=-5, roll=-8)), (OFF + .10, lean(open_, x=8, y=14, pitch=6, roll=4)), (AWAY + .1, lean(open_, yaw=3)),
              (SPRING, lean(open_, roll=-5)), (OUT - .02, lean(open_, roll=-6)), (OUT + .14, lean(open_, y=-8, z=16, pitch=-3)), (CARRIER - .1, lean(open_, yaw=-4, roll=4)),
              (RIP, lean(open_, y=4)), (RIP + .12, lean(open_, z=26, y=-14, pitch=-8, roll=10)), *thrown(RIP + .18, SHOW, lean(open_, z=18, y=-8), breech, over=.1), (BACK - .06, lean(breech, yaw=5, roll=-6, x=6)),
              *thrown(BACK, IN - .02, lean(breech, yaw=5, roll=-6), close, over=.1)[:-1], (HOME, lean(close, y=-5)), (HOME + .08, lean(close, z=-24, y=-8, pitch=-5, roll=4)), (HOME + .2, close),
              (BACKSPRING, lean(close, roll=5)), (SEAT, lean(close, y=-4, z=-12)), (SEAT + .16, lean(close, y=3, z=2)), (COVER - .1, lean(close, yaw=-3, roll=-4, pitch=3)),
              (DOWN - .08, lean(close, x=48, y=8, z=-20, pitch=4, roll=-6)), (DOWN + .07, lean(close, x=54, y=-24, z=-20, pitch=-7, roll=-8)), (DOWN + .18, lean(close, y=8, pitch=3, roll=6)), (DOWN + .28, close),
              *thrown(DOWN + .30, LOAD - .20, close, feed)[:-2], (LOAD - .05, feed), (LOAD + .06, lean(feed, y=16, z=6, pitch=5, roll=-6)), (LOAD + .17, lean(feed, y=-3)),
              *thrown(LOAD + .20, RACK - .10, feed, rack)[:-2], (RACK - .01, rack), (RACK + .07, lean(rack, z=26, y=4, pitch=3, roll=-5)), (FREE_ - .02, lean(rack, z=18, roll=-3)), (FREE_ + .11, lean(rack, z=-16, y=-7, pitch=-4, roll=3)), (FREE_ + .22, rack),
              *thrown(FREE_ + .24, END, rack, REST, over=.05)[:-1], (END + .2, REST), (END + .5, REST)]
    length = END + .5
    carried = Carried(name, grip, weapon, length)

    # the magazine: rocked out on its front lip, carried off, and slammed back in the same way
    well = (0, 172, 2)
    stowed = (view(-1.25, -2.40, 330), (-.50, .10, -.86), (.10, .99, .10))
    magazine = carried.path(well, [(0, {}), (MAG + .08, {}), (MAG + .14, dict(pitch=-14)), (MAG + .22, dict(pitch=-47)), (MAG + .28, dict(pitch=-54, x=10, y=-30, z=16)), (MAG + .52, stowed, "in"),
                                   (LOAD - .50, stowed), (LOAD - .14, dict(pitch=-52, x=6, y=-60, z=-6), "out"), (LOAD - .06, dict(pitch=-49, x=3, y=-7, z=1)), (LOAD, dict(pitch=-47)), (LOAD + .07, dict(pitch=-24)), (LOAD + .13, {}, "in"), (length, {})])
    release = [(0, {}), (MAG, {}), (MAG + .06, dict(pitch=14)), (MAG + .22, dict(pitch=14)), (MAG + .30, {}), (LOAD, {}), (LOAD + .04, dict(pitch=12)), (LOAD + .12, {}), (length, {})]

    # the cover: the catch is struck, its back jumps up, and it is torn off; later it comes back and is slapped down
    hinge = np.array((0, 8, 112))  # its front end, from its middle
    mid = np.array(sockets["cover"])
    park = lambda spot: (spot, (0, 0, -1), (0, 1, 0))
    away = park((-330, -380, -240))
    up = lambda pitch: swung(mid, mid + hinge, pitch) - mid  # as a shift of the middle
    tipped = lambda pitch: dict(zip("xyz", up(pitch).round(1).tolist()), pitch=pitch)
    cover = carried.path(mid, [(0, {}), (CATCH + .05, {}), (CATCH + .14, tipped(13), "out"), (OFF, tipped(16)), (OFF + .07, {**tipped(16), "y": tipped(16)["y"] + 105, "z": tipped(16)["z"] - 20}, "out"), (OFF + .11, {**tipped(16), "x": 75, "y": tipped(16)["y"] + 115, "z": tipped(16)["z"] - 20}), (OFF + .17, (view(-.45, .30, 300), (-.45, .15, -.88), (.30, .92, .24)), "in"), (AWAY, away),
                               (SEAT + .32, away), (COVER - .02, (view(-.22, .34, 290), (-.60, .42, -.68), (.10, .84, .53)), "out"), (DOWN - .12, tipped(14)), (DOWN - .06, tipped(9)), (DOWN, {}, "in"), (length, {})])

    # the recoil spring: in, up out of its slot, and back out of the carrier
    seat = sockets["spring"]
    spring = carried.path(seat, [(0, {}), (CATCH + .02, {}), (CATCH + .05, dict(z=4)), (CATCH + .2, {}), (SPRING, {}), (SPRING + .08, dict(z=9)), (SPRING + .15, dict(y=16, z=4), "out"), (OUT, dict(y=30, z=-92), "in"),
                                 (OUT + .22, (view(-.62, -.10, 300), (-.80, .35, -.48), (.20, .92, .33)), "out"), (CARRIER - .1, away, "in"),
                                 (HOME + .2, away), (BACKSPRING - .14, (view(-.50, .02, 290), (-.75, .30, -.59), (.20, .93, .3)), "out"), (BACKSPRING, dict(y=30, z=-92)), (SEAT - .08, dict(y=16, z=4)), (SEAT, {}, "in"), (length, {})])

    # the carrier: back to the end of the receiver, up out of it, held up and turned, and back the same way
    bolt = carried.path(sockets["carrier"], [(0, {}), (BRASS, {}), (BRASS + .09, dict(z=-92), "in"), (SEEN, dict(z=-92)), (SEEN + .07, {}, "in"),
                                             (RIP, {}), (RIP + .08, dict(z=-135, y=5), "in"), (RIP + .12, dict(z=-156, y=13)), (RIP + .2, dict(y=44, z=-156), "out"),
                                             (SHOW - .08, (view(0.24, 0.17, 285), (-0.90, 0.36, 0.01), (.12, .42, .90)), "out"), (SHOW + .28, (view(0.21, 0.19, 280), (-0.88, 0.40, -0.01), (.06, .50, .86))),
                                             (SHOW + .50, (view(0.20, 0.19, 275), (-0.86, 0.40, -0.05), (.12, .66, .74))), (BACK - .06, (view(0.18, 0.20, 275), (-0.85, 0.41, -0.06), (.14, .68, .72))),
                                             (IN - .08, dict(y=46, z=-156), "out"), (IN - .01, dict(z=-156, y=13), "in"), (IN + .05, dict(z=-135, y=5)), (HOME - .12, dict(z=-120)), (HOME, {}, "in"),
                                             (RACK, {}), (RACK + .1, dict(z=-92), "in"), (FREE_, dict(z=-92)), (FREE_ + .1, {}, "in"), (length, {})])
    # the round that was in the chamber comes back with the bolt, is thrown out spinning, and the next one is out of sight
    ridden = [(t, dict(z=(k["z"] if t >= BRASS else 0) - chamber)) for t, k in bolt if t <= BRASS + .09]
    at_port = dict(z=-92 - chamber)
    fly = carried.path((0, 200.8, 88), [(0, dict(z=-chamber)), (BRASS + .09, at_port), (BRASS + .11, dict(x=-6, y=9, z=-118)), (BRASS + .13, dict(x=-15, y=18, z=-100)), (BRASS + .16, dict(x=-38, y=28, z=-100)), (BRASS + .2, (view(.10, .34, 270), (.2, .7, -.7), (.9, -.3, -.3)), "out"),
                                         (BRASS + .3, (view(.62, .52, 262), (.8, -.5, -.3), (.2, .2, .96))), (BRASS + .5, (view(1.5, -.2, 250), (-.3, -.9, .3), (.9, -.3, .1)), "in"), (BRASS + .52, {}), (length, {})])
    chambered = [(t, ridden[i][1] if i < len(ridden) else k) for i, (t, k) in enumerate(fly)]
    blind = [(0, {}), (CATCH + .04, {}), (CATCH + .05, dict(y=-4000)), (DOWN - .02, dict(y=-4000)), (DOWN - .01, dict(y=0)), (length, {})]

    claw = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="claw", **k)
    hook = lambda hold, part, *by: dict(hold=hold, on=part, off=by, fingers_like="hook")
    HIT, QUICK = dict(ease="in"), dict(ease="out")
    FREED = dict(claw("safe", None, -16, 2, -52), angles={"thumb-metacarpal": (-14, 0, -6)})
    M = "magazine"
    left_hand = [(0, "support"), (.04, "support"), (.12, near("support", None, 24, -44, -10)), (.23, near("strip", M, 46, -12, 0), dict(arc=(-20, 0, 0))), (MAG, on("strip", M), HIT), (MAG + .52, on("strip", M)),
                 *let_go(MAG + .54, "strip", M), (MAG + .66, near("strip", M, 90, 0, 10, when=MAG + .54)),
                 (BRASS - .34, near("haul", "bolt", 100, 50, 50)), (BRASS - .22, near("haul", "bolt", -40, 40, 40)), (BRASS - .15, claw("haul", "bolt", -50, 40, -10)), (BRASS - .08, claw("haul", "bolt", -8, 22, -4)), (BRASS, on("haul", "bolt")), (SEEN - .04, on("haul", "bolt")), *let_go(SEEN, "haul", "bolt"),
                 (SEEN + .1, hook("haul", None, -46, 30, -60)), (CATCH - .27, claw("seat", "cover", 170, -90, -10)), (CATCH - .09, claw("seat", "cover", 80, 0, -20)), (CATCH + .03, on("seat", "cover"), dict(ease="in", arc=(30, 0, 0))), (CATCH + .06, on("seat", "cover")),
                 (CATCH + .12, claw("seat", "cover", 60, -6, -20), QUICK), (CATCH + .19, claw("cover", "cover", 0, 34, -30)), (OFF - .01, on("cover", "cover")), (AWAY, on("cover", "cover")),
                 (AWAY + .12, claw("cover", "cover", 0, 34, -30)), (SPRING - .14, claw("spring", "spring", 40, 36, -50)), (SPRING, on("spring", "spring")), (SPRING + .12, on("spring", "spring")), (OUT + .22, on("spring", "spring")), (CARRIER - .1, on("spring", "spring")),
                 (CARRIER + .02, claw("carrier", "bolt", 30, 60, -20)), (RIP - .02, on("carrier", "bolt"), HIT), (RIP + .10, on("carrier", "bolt", off=(0, 10, -4))), (RIP + .18, on("carrier", "bolt")), (HOME - .14, on("carrier", "bolt")), (HOME - .05, on("carrier", "bolt", off=(0, 12, -8))), (HOME + .02, on("carrier", "bolt", off=(0, 12, -8))),
                 (HOME + .09, claw("carrier", None, 30, 60, -40)), (HOME + .22, on("spring", "spring")),
                 (BACKSPRING - .14, on("spring", "spring")), (SEAT + .02, on("spring", "spring")),
                 (SEAT + .12, hook("spring", None, 30, 40, -60)), (SEAT + .28, on("cover", "cover")), (DOWN - .14, on("cover", "cover")),
                 (DOWN - .09, claw("seat", "cover", 75, 10, -25)), (DOWN, on("seat", "cover"), dict(ease="in", arc=(30, 0, 0))), (DOWN + .03, on("seat", "cover")),
                 (DOWN + .10, claw("seat", "cover", 70, -10, -10), QUICK), (LOAD - .56, near("strip", M, 90, -10, 0, when=LOAD - .56)), *fetch(LOAD - .48, "strip", M), (LOAD + .15, on("strip", M)),
                 (LOAD + .21, near("strip", M, 60, 10, 0)), (LOAD + .31, near("support", None, 34, -64, 0)), (LOAD + .40, "support"), (length, "support")]
    right_hand = [(0, "grip"), (.10, "safe"), (RACK - .24, "safe"), (RACK - .18, FREED, dict(arc=(-40, 0, -10))), (RACK - .10, claw("bolt", "bolt", -50, 10, -50)), (RACK - .01, on("bolt", "bolt")), (FREE_ - .04, on("bolt", "bolt")), *let_go(FREE_, "bolt", "bolt"),
                  (FREE_ + .12, hook("bolt", None, -50, 20, -130)), (FREE_ + .34, FREED), (FREE_ + .46, "safe"), (END - .1, "safe"), (END + .1, "grip"), (length, "grip")]
    # the right elbow drops while its hand is at the handle, or the forearm would lie across what there is to see
    low = dict(x=50, y=-170, z=-40)
    elbow = [(0, {}), (RACK - .22, {}), (RACK - .02, low), (FREE_ + .08, low), (FREE_ + .55, dict(x=0, y=0, z=0)), (length, {})]
    wide = dict(x=-160, y=60, z=-60)  # for the magazine, so that the arm comes in from the side
    high = [(0, {}), (MAG - .04, wide), (MAG + .50, wide), (BRASS - .1, over), (SEEN + .05, over), (CATCH - .3, wide), (CATCH + .06, wide), (OFF, dict(x=0, y=0, z=0)), (RIP - .1, {}), (SHOW - .2, dict(x=260, y=130, z=-20)), (BACK + .1, dict(x=260, y=130, z=-20)), (HOME + .2, dict(x=0, y=0, z=0)), (LOAD - .5, {}), (LOAD - .1, wide), (LOAD + .2, wide), (LOAD + .5, dict(x=0, y=0, z=0)), (length, {})]  # the left one comes over the top, as in the reload, and from the right with the carrier
    events = [(.06, "hurry", 1), (MAG, "grab", 1), (MAG + .06, "magazine-release", 1), (MAG + .16, "magazine-out", 1), (MAG + .50, "pouch", .5),
              (.90, "hurry", 1), (BRASS - .02, "grab", 1), (BRASS - .02, "slap", .6), (BRASS + .08, "bolt-back", 1), (SEEN + .07, "bolt-home", 1), (SEEN + .2, "hurry", .6), (CATCH - .3, "hurry", .7),
              (CATCH + .03, "catch", 1), (CATCH + .03, "slap", .8), (OFF, "cover-off", 1), (OFF, "grab", .6), (SPRING - .02, "grab", .8), (SPRING + .1, "spring-out", 1), (CARRIER - .1, "hurry", .8), (RIP - .02, "grab", 1), (RIP - .02, "slap", .6), (RIP + .1, "carrier-out", 1),
              (SHOW - .1, "hurry", .8), (BACK, "hurry", 1), (IN, "carrier-in", 1), (HOME, "bolt-home", .8), (BACKSPRING - .16, "grab", .8), (SEAT, "spring-in", 1), (COVER - .12, "grab", .8), (DOWN, "cover-on", 1), (DOWN, "slap", 1),
              (DOWN + .34, "hurry", .8), (LOAD - .46, "pouch", .5), (LOAD, "magazine-hook", 1), (LOAD + .13, "magazine-in", 1), (LOAD + .13, "slap", 1),
              (RACK - .02, "grab", 1), (RACK + .1, "bolt-back", 1), (FREE_ + .1, "bolt-home", 1), (FREE_ + .46, "grab", .8), (END - .2, "hurry", .8), (END, "shoulder", 1), (END + .3, "ready")]
    return dict(length=length, swings=5.2, hard=2.2, weapon=weapon, elbows=dict(left=high, right=elbow),
                about=dict(bolt="carrier", cover="cover", spring="spring", chambered=(0, 200.8, 88), magazine=well),
                parts=dict(bolt=bolt, chambered=chambered, cover=cover, spring=spring, blind=blind, magazine=magazine, release=release),
                hands=dict(left=left_hand, right=right_hand), events=sorted(events, key=lambda e: e[0]))


# ---- the Remington 870: the cap spins off, the barrel comes out, and the bare bolt is slammed to and fro

def r870(name, sockets):
    """An 870 taken down by someone who has done it a thousand times. The pump is ripped back and the shell flies. The cap is
    spun off the magazine tube, the barrel is pulled out of the receiver and held up to the light. A thumb presses the shell latch
    and the fore-end rips forward off the tube with its bars and the bolt, to be turned over in the hand. Back on it goes, in goes
    the barrel, on goes the cap, a shell is thrown into the open port and the gun is shut."""
    grip = sockets["grip"]
    half = math.tan(math.radians(VIEW[name]["fov"] / 2))
    view = lambda x, y, away: (x * half * away, y * half * away, -away)
    at = lambda x, y, z=0: (-z, y + 158.8, x - 489.6)  # from the millimetres of roster/r870.py
    see = lambda spot, x, y, away, barrel, top, last=None: aim(name, grip, spot, x, y, away, **facing(name, barrel, top, last))

    def rolled(top, barrel, degrees):
        """The top of a part once it has rolled about its barrel by so many degrees."""
        b = np.array(barrel, float) / np.linalg.norm(barrel)
        return tuple(Rotation.from_rotvec(b * degrees, degrees=True).apply(top))

    # How the gun and the parts are held. Where the left hand holds something up, the way it points is chosen so that the
    # wrist stays straight: muzzle up for the gun, muzzle to the right for what has come off it.
    UP, UPTOP = (-.35, .86, -.35), (.34, .47, .82)
    left = see(at(470, -20), .06, .0, 470, (-.72, .34, -.60), (.40, .91, .12))  # the left flank, muzzle up
    rack = see(at(470, -10), .12, -.04, 440, (-.78, .22, -.58), (-.42, .80, .42), left)  # rolled over, so that the shell is seen to fly
    port = see(at(455, 0), .06, -.08, 360, (-.55, .74, -.38), (-.83, -.55, .10), rack)  # the open side towards the eye
    front = see(at(760, -30), -.10, -.08, 345, (-.62, .40, -.68), (.14, .92, .37), left)  # the far end brought in, for the cap
    stripped = see(at(520, -20), .32, -.46, 420, (-.22, .50, -.84), (.10, .86, .50), front)  # low and ahead, under the barrel
    action = see(at(560, -20), .30, -.82, 500, (-.55, .76, -.35), UPTOP, stripped)  # muzzle up: the fore-end leaves upwards
    level = see(at(640, -10), .02, -.24, 390, (-.80, .12, -.58), (-.20, .90, .45), action)  # laid flat, to run the barrel on
    slam = see(at(520, -10), .02, -.14, 380, (-.55, .74, -.38), (.17, .55, .82), port)  # to drive the fore-end home
    PORT = port

    PULL, FLY, TURNED, CAP, SPUN, OFF, AWAY = .62, .70, 1.16, 1.66, 2.14, 2.22, 2.42
    GRAB, DRAW, OUT, SHOWN, ROLL, ROLL2, GONE = 2.74, 2.82, 2.98, 3.38, 3.74, 4.08, 4.28
    SLIDE, CLEAR, HELDUP, TWIST, TURNBACK, LINEUP, HOMEA, OPENED = 4.72, 4.98, 5.34, 5.86, 6.36, 6.60, 6.76, 6.98
    FETCH, LINE, SEATED, POCKET, CAPPED, SCREW, TIGHT = 7.26, 7.54, 7.74, 7.88, 8.12, 8.16, 8.64
    UPSHELL, PRESENT, TOSS, IN, SHUT, END = 9.00, 9.32, 9.62, 9.74, 10.22, 11.00
    weapon = [*thrown(0, .30, REST, left)[:-2],
              *thrown(PULL - .2, PULL - .03, left, rack)[:-2], (PULL, rack), (PULL + .08, lean(rack, z=18, pitch=5, roll=6)), (PULL + .2, lean(rack, z=-6, pitch=-2)),
              *thrown(FLY + .18, TURNED, rack, port)[:-1], (TURNED + .2, lean(port, roll=7, y=4)),
              *thrown(TURNED + .22, CAP - .1, port, front)[:-1], (SPUN, lean(front, roll=-3)), (OFF, lean(front, z=-8)),
              (GRAB - .06, front), (DRAW, lean(front, pitch=2)), (OUT + .03, lean(front, z=-46, pitch=-4, roll=5)),
              *thrown(OUT + .05, SHOWN - .02, front, stripped)[:-1], (ROLL, lean(stripped, y=8, roll=5)), (ROLL2, lean(stripped, roll=-4)), (GONE, stripped),
              *thrown(GONE + .06, SLIDE - .04, stripped, action)[:-2], (SLIDE, action), (CLEAR, lean(action, z=-34, pitch=-4, roll=6)), (CLEAR + .16, lean(action, z=6, pitch=2)), (HELDUP, action),
              (TWIST, lean(action, roll=10, y=8)), (TURNBACK, lean(action, roll=-6)), (LINEUP, lean(action, y=4)), (HOMEA + .02, lean(action, z=-30, y=-10, pitch=-6, roll=5)), (HOMEA + .12, lean(action, z=8, pitch=2)),
              (OPENED, lean(action, z=16, pitch=5, roll=-5)), (OPENED + .06, action),
              *thrown(OPENED + .08, FETCH + .04, action, level)[:-2], (LINE, lean(level, y=4)), (SEATED + .02, lean(level, y=-30, pitch=-5, roll=4)), (SEATED + .13, lean(level, y=6, pitch=2)), (SEATED + .2, level),
              *thrown(SEATED + .22, SCREW - .1, level, front)[:-2], (SCREW, front), (TIGHT, lean(front, roll=4)), (TIGHT + .04, front),
              *thrown(TIGHT + .06, PRESENT - .06, front, PORT)[:-1], (TOSS, lean(PORT, roll=-4)), (IN + .02, lean(PORT, y=-14, pitch=-4, roll=6)), (IN + .1, lean(PORT, y=4, roll=-3)),
              *thrown(IN + .12, SHUT - .14, PORT, slam)[:-2], (SHUT - .1, slam), (SHUT + .03, lean(slam, z=-60, y=-30, pitch=-13, roll=11)), (SHUT + .14, lean(slam, z=22, y=10, pitch=6, roll=-6)), (SHUT + .26, slam),
              *thrown(SHUT + .3, END - .1, slam, REST, over=.05)[:-1], (END + .2, REST)]
    length = END + .2
    carried = Carried(name, grip, weapon, length)
    keys = lambda about, stops: carried.path(about, stops)
    shown = lambda x, y, away, barrel, top: (view(x, y, away), barrel, top)

    # the pump and the bolt behind it. Ripped open for the shell, then off the front together and back, and open again for the last one.
    OPEN = dict(z=-86)
    R, FLAT = (.97, .15, -.15), (.01, -.74, -.67)
    pump = keys(sockets["pump"], [(0, {}), (PULL - .01, {}), (PULL + .09, OPEN, "in"), (SLIDE, OPEN), (CLEAR, dict(z=322), "in"), (CLEAR + .08, dict(z=350), "out"), (CLEAR + .18, dict(y=44, z=372)),
                                  (HELDUP, shown(.02, .22, 420, R, FLAT), "out"), (TWIST - .2, shown(.02, .23, 415, R, FLAT)),
                                  (TWIST, shown(.02, .30, 400, (.93, .36, .06), rolled(FLAT, R, 34))), (TWIST + .14, shown(.02, .29, 402, (.93, .36, .06), rolled(FLAT, R, 34))),
                                  (TURNBACK, shown(-.02, .18, 440, (.90, .12, -.40), rolled(FLAT, R, -26))), (LINEUP - .09, dict(y=42, z=372)), (LINEUP, dict(z=345), "out"), (HOMEA, {}, "in"),
                                  (OPENED - .11, {}), (OPENED, OPEN, "in"), (SHUT - .1, OPEN), (SHUT, {}, "in"), (length, {})])
    LOCKED = dict(y=-9, z=36)  # the bolt drops and stops short of the bars: given as it rides on the pump
    bolt = [(0, {}), (PULL - .01, {}), (PULL + .09, LOCKED), (SLIDE, LOCKED), (SLIDE + .14, dict(y=0, z=0)), (OPENED - .11, {}), (OPENED, LOCKED), (SHUT - .1, LOCKED), (SHUT, dict(y=0, z=0)), (length, {})]
    lifter = [(0, {}), (PULL + .03, {}), (PULL + .12, dict(pitch=-9)), (PULL + .26, {}), (length, {})]

    # the shell: from the chamber out of the side; a new one from the belt, held up beside the open port and thrown in
    CHAMBER = dict(x=0, y=29.6, z=-22.4)
    BACKED = dict(x=0, y=29.6, z=-68)
    BESIDE, IN_PORT = dict(x=-29, y=29.4, z=-88), dict(x=0, y=29.4, z=-88)
    SHOWNUP = dict(x=-150, y=34, z=-92)
    spent = sockets["shell"]
    waist = (view(-.9, -2.1, 320), (-.5, .2, -.84), (.1, .98, .1))
    out = keys(spent, [(0, {}), (.2, {}), (.22, CHAMBER), (PULL - .01, CHAMBER), (FLY, BACKED, "in"), (FLY + .03, dict(x=-24, y=34, z=-70)),
                       (FLY + .16, (view(.30, .42, 330), (.2, .7, -.7), (.9, -.3, -.3)), "out"), (FLY + .32, (view(.86, .50, 320), (.9, -.3, -.3), (.2, .2, .96))),
                       (FLY + .55, (view(1.9, -.3, 300), (-.3, -.9, .3), (.9, -.3, .1)), "in"), (FLY + .58, dict(y=-4000)), (UPSHELL - .02, dict(y=-4000)), (UPSHELL, waist),
                       (PRESENT, SHOWNUP, "out"), (TOSS - .06, dict(SHOWNUP, x=-158)), (TOSS + .06, BESIDE, "in"), (IN, IN_PORT), (IN + .06, IN_PORT), (SHUT - .1, IN_PORT), (SHUT, dict(IN_PORT, z=-20), "in"), (SHUT + .01, {}), (length, {})])

    # the cap: closed in the fist and spun off with three hard turns of the wrist, pocketed; later spun on again
    cap_at = sockets["cap"]
    pocket = (view(-1.5, -2.3, 330), (-.3, .2, -.93), (-.1, .97, .1))
    turns = lambda n, z: dict(x=0, y=0, z=z, yaw=0, pitch=0, roll=n * 360.0)
    cap = [(0, {}), (CAP, turns(0, 0)), (CAP + .10, turns(1, 4)), (CAP + .16, turns(1, 4)), (CAP + .26, turns(2, 9)), (CAP + .32, turns(2, 9)), (CAP + .42, turns(3, 14)), (SPUN, turns(3, 14))]
    away = keys(cap_at, [(0, dict(z=14)), (SPUN + .02, dict(z=14)), (OFF, dict(z=30), "in"), (OFF + .07, dict(y=-34, z=50)), (AWAY, pocket, "in"),
                         (POCKET, pocket), (CAPPED - .08, dict(y=-34, z=52), "out"), (CAPPED, dict(z=18)), (SCREW, dict(z=14)), (length, dict(z=14))])
    on_again = [(SCREW, turns(3, 14)), (SCREW + .10, turns(2, 9)), (SCREW + .16, turns(2, 9)), (SCREW + .26, turns(1, 4)), (SCREW + .32, turns(1, 4)), (SCREW + .42, turns(0, 0)), (length, turns(0, 0))]
    cap = cap + [(t, k) for t, k in away if SPUN < t < SCREW] + on_again

    # the barrel: straight out of the receiver, flipped into the light, turned over, taken aside; later dropped on and driven home
    B, TOP = (.95, .25, -.15), (.10, -.75, -.65)
    aside = (view(-2.7, -1.7, 420), (.9, .3, -.3), TOP)
    ready = (view(-2.2, -1.9, 420), (-.80, .12, -.58), (-.20, .90, .45))  # out of view, turned the way it will go on
    barrel = keys(sockets["barrel"], [(0, {}), (DRAW - .02, {}), (OUT, dict(z=96), "in"), (OUT + .08, dict(y=64, z=135), "out"),
                                      (SHOWN, shown(.06, .20, 440, B, TOP), "out"), (ROLL - .16, shown(.06, .20, 438, B, TOP)),
                                      (ROLL, shown(.06, .30, 400, (.86, .50, .08), rolled(TOP, B, 36))), (ROLL + .12, shown(.06, .29, 402, (.86, .50, .08), rolled(TOP, B, 36))),
                                      (ROLL2, shown(.02, .14, 430, (.95, .02, -.32), rolled(TOP, B, -30))), (GONE - .06, shown(.02, .15, 430, (.95, .06, -.30), rolled(TOP, B, -28))),
                                      (GONE + .08, shown(-1.1, .20, 430, B, TOP), "in"), (GONE + .24, aside), (FETCH - .22, ready), (FETCH, ready), (LINE - .09, dict(y=60, z=170), "out"), (LINE, dict(y=24, z=128)), (LINE + .1, dict(z=92)), (SEATED, {}, "in"), (length, {})])

    claw = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="claw", **k)
    hook = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="hook", **k)
    PUMP, HIT = on("support", "pump"), dict(ease="in")
    held = lambda **k: on("cap", "_wrist", off=(0, 0, 10), **k)  # "_wrist" turns about the axis of the cap and takes the hand along
    flick = lambda t0: [(t0, -55), (t0 + .10, 4), (t0 + .16, -55), (t0 + .26, 4), (t0 + .32, -55), (t0 + .42, 4)]
    wrist = [(t, dict(roll=r)) for t, r in [(0, 0), (CAP - .08, -55), *flick(CAP)[1:], (SPUN, 0), (SCREW - .1, -55), *flick(SCREW)[1:], (TIGHT + .02, 0), (length, 0)]]
    left_hand = [(0, PUMP), (FLY + .5, PUMP), (TURNED + .2, PUMP),
                 (CAP - .18, claw("cap", "cap", 10, -44, 20), dict(arc=(-20, -20, 0))), (CAP - .02, held(), HIT), (SPUN - .01, held()), (SPUN, on("cap", "cap")),
                 (OFF + .07, on("cap", "cap")), (AWAY, on("cap", "cap")), *let_go(AWAY + .004, "cap", "cap"),
                 (GRAB - .14, hook("barrel", "barrel", 30, -60, -20, when=GRAB)), (GRAB, on("barrel", "barrel"), dict(ease="out")),
                 (GONE + .2, on("barrel", "barrel")), *let_go(GONE + .21, "barrel", "barrel"),
                 (SLIDE - .03, PUMP, HIT), (OPENED + .03, PUMP),
                 (FETCH - .1, on("barrel", "barrel", when=FETCH - .1), dict(arc=(-40, -90, -20))), (FETCH - .096, on("barrel", "barrel")), (SEATED + .04, on("barrel", "barrel")), *let_go(SEATED + .06, "barrel", "barrel"),
                 (SEATED + .12, hook("barrel", "barrel", 30, -60, -30, when=SEATED + .06)),
                 (POCKET - .02, claw("cap", "cap", 10, -44, 20)), (POCKET + .06, on("cap", "cap", when=POCKET + .06)), (POCKET + .064, on("cap", "cap")), (CAPPED, on("cap", "cap")),
                 (SCREW - .02, held()), (TIGHT + .02, held()),
                 (UPSHELL - .02, on("toss", "shell", when=UPSHELL)), (UPSHELL, on("toss", "shell")), (TOSS - .05, on("toss", "shell")), (TOSS - .046, on("toss", "shell", when=TOSS - .05)),
                 (TOSS + .03, on("toss", "shell", off=(20, 0, 0), when=TOSS - .05), HIT), (TOSS + .16, claw("toss", "shell", -70, -30, -20, when=TOSS - .05)), (SHUT - .2, claw("support", "pump", 14, -46, -10), dict(arc=(-90, -90, -30))), (SHUT - .11, PUMP, HIT), (length, PUMP)]
    right_hand = [(0, "grip"), (.10, "safe"), (SHUT + .3, "safe"), (SHUT + .5, "grip"), (length, "grip")]
    far = dict(x=-40, y=-150, z=50)
    elbow = [(0, {}), (CAP - .3, {}), (CAP, far), (GONE + .1, far), (SLIDE, far), (SEATED + .06, far), (SCREW, far), (TIGHT, far), (UPSHELL, far), (TOSS, far), (SHUT - .14, {}), (length, {})]
    elbow = [(t, {"x": 0, "y": 0, "z": 0, **k}) for t, k in elbow]
    events = [(.06, "hurry", 1), (PULL + .05, "pump-back", 1), (FLY + .02, "shell-port", .8), (TURNED, "hurry", .7), (CAP - .02, "grab", .8), (CAP + .02, "cap-off", 1), (AWAY - .1, "pouch", .5),
              (GRAB, "grab", 1), (DRAW + .06, "barrel-off", 1), (SHOWN - .2, "hurry", .7), (ROLL - .1, "hurry", .6), (ROLL2 - .14, "hurry", .6), (GONE + .02, "hurry", 1),
              (SLIDE - .06, "latch", 1), (SLIDE - .02, "grab", 1), (CLEAR - .06, "action-off", 1), (HELDUP + .1, "hurry", .6), (TWIST - .12, "hurry", .7), (HOMEA - .06, "action-on", 1), (OPENED - .02, "pump-back", .9),
              (FETCH, "grab", .8), (SEATED - .02, "barrel-on", 1), (POCKET, "pouch", .5), (SCREW + .02, "cap-on", 1), (UPSHELL - .06, "pouch", .6),
              (IN - .02, "shell-chamber", 1), (SHUT, "pump-home", 1), (SHUT, "slap", .7), (END - .3, "shoulder", 1), (END, "ready")]
    return dict(length=length, swings=5.2, hard=2.2, weapon=weapon, elbows=dict(left=elbow),
                about=dict(shell="shell", barrel="barrel", cap="cap", pump="pump", _wrist="cap", lifter=(0, 122, -92)),
                rides=dict(pump=["bolt"]),
                parts=dict(pump=pump, bolt=bolt, lifter=lifter, shell=out, cap=cap, barrel=barrel, _wrist=wrist),
                hands=dict(left=left_hand, right=right_hand), events=sorted(events, key=lambda e: e[0]))


def mp5(name, sockets):
    """An MP5 stripped by someone who knows it cold. The magazine is torn out, the handle ripped back so that the round flies,
    and let go. The pin is yanked, the stock ripped off the back. The handle is ripped back once more, the muzzle flicks up and
    the bolt group drops out of the back into the waiting hand. It is turned in the light with its spring let out, pushed back,
    slammed home with the heel of the hand, the stock driven on and the pin struck in. Magazine, handle into its notch, and the
    slap that every one of them knows."""
    grip = sockets["grip"]
    half = math.tan(math.radians(VIEW[name]["fov"] / 2))
    view = lambda x, y, away: (x * half * away, y * half * away, -away)  # as in aim
    at = lambda x, y, z=0: (-z, y + 209.7, x - 350.3)  # from the millimetres of roster/mp5.py
    see = lambda spot, x, y, away, barrel, top, last=None: aim(name, grip, spot, x, y, away, **facing(name, barrel, top, last))

    left = see(at(430, 0), .02, -.05, 390, (-.55, .68, -.48), (.72, .60, .34))  # the left side, for the magazine and the handle
    rear = see(at(280, 10), .02, .10, 440, (-.62, .60, -.50), (.66, .70, .28), left)  # as the magazine side, so that the hand can work under the back of it
    tipped = see(at(330, 20), -.20, .34, 390, (-.30, .90, -.30), (.62, .46, .64), rear)  # the muzzle flicked up
    wide_of = see(at(420, 0), -.74, -.04, 460, (-.45, .84, -.30), (.76, .50, .42), tipped)  # out of the way of the bolt group
    load = see(at(300, 25), -.08, -.02, 320, (-.76, .42, -.50), (.42, .90, .14), rear)  # muzzle up and near, the back of it open to the group
    feed = see(at(430, -20), .06, .0, 370, (-.46, .72, -.52), (.66, .66, .36), load)
    rack = see(at(480, 30), .0, -.02, 360, (-.46, .46, -.76), (.62, .78, .10), feed)

    MAG, YANK, LET, LATCH, GRAB, RIP, AWAY, BACK, FLICK, OUT, CATCH = .34, 1.20, 1.40, 1.94, 2.38, 2.43, 2.76, 3.40, 3.54, 3.64, 3.84
    SHOWN, IN, PART, DRIVE, HOME, STOCK, SEAT, PIN, LOAD, NOTCH, SLAP, END = 4.22, 5.34, 5.68, 5.88, 5.98, 6.30, 6.66, 6.76, 7.56, 8.18, 8.64, 9.36

    weapon = [*thrown(0, .30, REST, left)[:-2], (MAG + .08, lean(left, yaw=3, roll=-5)), (MAG + .18, lean(left, y=-7, pitch=-4, roll=4)), (MAG + .34, lean(left, y=5)),
              (YANK - .1, lean(left, yaw=4, roll=6, x=-6)), (YANK + .08, lean(left, z=14, pitch=4, roll=4)), (LET + .1, lean(left, z=-10, y=-6, pitch=-4, roll=-4)),
              *thrown(LET + .14, LATCH - .08, left, rear)[:-1], (LATCH + .06, lean(rear, x=-14, roll=-5)), (LATCH + .2, rear), (GRAB, lean(rear, yaw=-3)),
              (RIP + .08, lean(rear, x=-22, pitch=3, roll=5)), (RIP + .22, lean(rear, x=8, y=4)), (AWAY + .14, rear),
              (BACK - .08, lean(rear, roll=6, y=4)), (BACK + .04, lean(rear, x=-10, z=8)), *thrown(BACK + .06, OUT, lean(rear, x=-8), tipped, over=.14)[:-1], (OUT + .1, lean(tipped, y=-12)),
              *thrown(CATCH + .02, SHOWN, lean(tipped, y=-6), wide_of)[:-1], (SHOWN + .3, lean(wide_of, roll=4)), (IN - .7, lean(wide_of, yaw=4)),
              *thrown(IN - .5, IN - .06, wide_of, load)[:-1], (PART, load), (DRIVE - .06, lean(load, y=4)), (HOME, lean(load, z=-30, y=-14, pitch=-7, roll=4)), (HOME + .08, lean(load, z=6, y=4, pitch=2)),
              *thrown(HOME + .12, STOCK, load, rear)[:-2], (SEAT - .1, rear), (SEAT + .05, lean(rear, x=-26, y=-6, pitch=-4, roll=-4)), (SEAT + .14, lean(rear, x=4, y=3)),
              (PIN + .05, lean(rear, x=-6, roll=-5)), (PIN + .15, lean(rear, x=3, roll=2)), (PIN + .25, rear),
              *thrown(PIN + .3, LOAD - .34, rear, feed)[:-2], (LOAD - .05, feed), (LOAD + .06, lean(feed, y=16, z=6, pitch=5, roll=-6)), (LOAD + .17, lean(feed, y=-3)),
              *thrown(LOAD + .2, NOTCH - .14, feed, rack)[:-2], (NOTCH - .02, rack), (NOTCH + .08, lean(rack, z=18, pitch=3, roll=-5)), (SLAP - .14, lean(rack, roll=2)), (SLAP - .02, lean(rack, x=-6, y=2)),
              (SLAP + .05, lean(rack, x=10, y=-10, z=-6, pitch=-6, roll=-6)), (SLAP + .16, lean(rack, y=4, pitch=2, roll=2)), (SLAP + .26, rack),
              *thrown(SLAP + .3, END, rack, REST, over=.05)[:-1], (END + .2, REST), (END + .5, REST)]
    length = END + .5
    carried = Carried(name, grip, weapon, length)

    # the magazine: the paddle pushed, the magazine ripped out and flung away; the new one comes up from the belt
    well = sockets["magazine"]
    gone, waist = (view(-1.5, -1.9, 330), (-.3, .2, -.93), (-.1, .97, .1)), (view(-1.2, -2.3, 330), (-.5, .1, -.86), (.1, .99, .1))
    magazine = carried.path(well, [(0, {}), (MAG + .06, {}), (MAG + .16, dict(y=-70, z=-8, pitch=3)), (MAG + .28, dict(y=-92, z=-26, x=20, pitch=-10, roll=-10), "out"), (MAG + .52, gone, "in"),
                                   (LOAD - .52, waist), (LOAD - .2, dict(y=-96, z=-14, x=6, pitch=-8, roll=-4), "out"), (LOAD - .08, dict(y=-72, z=-9, x=1, pitch=3)), (LOAD, dict(y=-72, z=-9, x=1, pitch=3)),
                                   (LOAD + .055, dict(y=-34, z=-3, pitch=1)), (LOAD + .12, dict(y=1.5)), (LOAD + .16, {}), (length, {})])
    release = [(0, {}), (MAG, {}), (MAG + .05, dict(pitch=-10)), (MAG + .18, dict(pitch=-10)), (MAG + .24, {}), (length, {})]

    mid = sockets["carrier"]
    keys = lambda stops: carried.path(mid, stops)  # plain shifts that speed up or slow down

    # the handle: ripped back and let go; ripped back once more and let go; at the end back into its notch and slapped home
    PULL, TURNED = dict(z=-84), dict(z=-86, roll=-34)
    charge = keys([(0, {}), (YANK - .02, {}), (YANK + .1, PULL, "in"), (LET, PULL), (LET + .07, {}, "in"),
              (BACK - .02, {}), (BACK + .1, PULL, "in"), (BACK + .2, PULL), (BACK + .27, {}, "in"),
              (NOTCH - .1, {}), (NOTCH + .02, PULL, "out"), (NOTCH + .1, TURNED), (SLAP - .005, TURNED), (SLAP + .012, PULL), (SLAP + .1, {}, "in"), (length, {})])
    bolt_at = [(0, {}), (YANK - .01, {}), (YANK + .1, PULL, "in"), (LET, PULL), (LET + .07, {}, "in")]

    # the bolt group: back with the handle, out of the receiver as the muzzle flicks up, turned in the hand, and home again
    shown = lambda x, y, away, barrel, top: (view(x, y, away), barrel, top)
    bolt = carried.path(mid, [*bolt_at,
                              (BACK, {}), (BACK + .1, PULL, "in"), (OUT, PULL), (CATCH - .03, dict(z=-264), "in"), (CATCH + .01, dict(z=-268)), (CATCH + .13, dict(z=-268, x=95), "out"),
                              (SHOWN, shown(.08, -.13, 265, (-.95, .16, -.26), (.05, .72, .69)), "out"), (SHOWN + .24, shown(.11, -.09, 245, (-.82, .30, -.49), (.05, .62, .78))),
                              (SHOWN + .46, shown(.12, -.08, 250, (-.86, .38, -.34), (-.05, .80, .60))), (IN - .66, shown(.11, -.08, 250, (-.80, .45, -.40), (.20, .66, .72))),
                              (IN - .44, shown(.0, -.12, 270, (-.90, .10, -.42), (.08, .98, .14))), (IN - .24, dict(z=-278, x=70), "both"), (IN - .14, dict(z=-278)), (IN - .05, dict(z=-200)), (PART, dict(z=-130)), (DRIVE, dict(z=-130)), (HOME, {}, "in"),
                              (SLAP - .3, {}), (NOTCH - .1, {}), (NOTCH + .02, PULL, "out"), (NOTCH + .1, PULL), (SLAP + .012, PULL), (SLAP + .1, {}, "in"), (length, {})])
    held_by_stock = lambda stops: [(t, dict(z=84 if back else 0), *e) for t, back, *e in stops]
    spring = [*held_by_stock([(0, False), (YANK - .01, False), (YANK + .1, True, "in"), (LET, True), (LET + .07, False, "in")]), (CATCH + .06, {}), (CATCH + .18, dict(z=-92), "out"), (DRIVE - .02, dict(z=-92)), (DRIVE + .05, {}), *held_by_stock([(NOTCH - .1, False), (NOTCH + .02, True, "out"), (SLAP + .012, True), (SLAP + .1, False, "in"), (length, False)])]
    spring = keys(spring)

    # the round that was in the chamber comes back with the bolt and is thrown out spinning
    chamber = 40
    ridden = [(t, dict(z=k["z"] - chamber if "z" in k else -chamber)) for t, k, *_ in [(0, {}), (YANK - .01, {}), (YANK + .05, dict(z=-42))]]
    fly = carried.path(at(478, 22.4), [(0, dict(z=-chamber)), (YANK - .01, dict(z=-chamber)), (YANK + .05, dict(z=-chamber - 44), "in"),
                                       (YANK + .10, dict(x=-34, y=10, z=-chamber - 46)), (YANK + .22, (view(.16, .42, 280), (.2, .7, -.7), (.9, -.3, -.3)), "out"),
                                       (YANK + .38, (view(.66, .50, 270), (.8, -.5, -.3), (.2, .2, .96))), (YANK + .60, (view(1.6, -.3, 260), (-.3, -.9, .3), (.9, -.3, .1)), "in"), (YANK + .62, dict(y=-4000)), (length, dict(y=-4000))])
    chambered = fly

    # the pin, then the stock: ripped off the back and taken away, later driven on again. The pin goes with it, and is struck home.
    held = sockets["stock"]
    off = (view(-2.7, -1.5, 360), (-.6, .5, -.62), (.6, .78, .1))
    below = (view(-1.55, -1.75, 360), (-.6, .5, -.62), (.6, .78, .1))
    stock = carried.path(held, [(0, {}), (RIP, {}), (RIP + .06, dict(z=-46, x=24), "in"), (RIP + .14, dict(z=-100, y=18, x=75)), (AWAY, dict(z=-125, y=50, x=160, yaw=-10)), (AWAY + .26, off, "in"),
                                (AWAY + .5, below), (STOCK - .2, below), (STOCK + .04, dict(z=-135, y=5, x=95, yaw=-5), "out"), (SEAT - .12, dict(z=-95, y=4, x=55)), (SEAT - .05, dict(z=-55, x=22)), (SEAT, {}, "in"), (length, {})])
    pin = [(0, {}), (LATCH, {}), (LATCH + .1, dict(x=34)), (PIN - .03, dict(x=34)), (PIN + .03, {}), (length, {})]
    pin = keys(pin)

    claw = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="claw", **k)
    hook = lambda hold, part, *by: dict(hold=hold, on=part, off=by, fingers_like="hook")
    HIT, QUICK = dict(ease="in"), dict(ease="out")
    M = "magazine"
    left_hand = [(0, "support"), (.04, "support"), (.12, near("support", None, 24, -44, -10)), (.23, near("magazine", M, 50, -12, 0), dict(arc=(-20, 0, 0))), (MAG, on("magazine", M), HIT), (MAG + .28, on("magazine", M)),
                 *let_go(MAG + .30, "magazine", M), (MAG + .56, near("magazine", M, 100, 40, 44, when=MAG + .30)),
                 (YANK - .36, claw("charge", "charge", 90, 30, 10)), (YANK - .12, claw("charge", "charge", 40, 4, 8)), (YANK - .01, on("charge", "charge"), dict(ease="in", grip="out")), (YANK + .12, on("charge", "charge")),
                 *let_go(LET, "charge", "charge"), (LET + .12, claw("charge", "charge", 30, -40, -50, when=LET)),
                 (LATCH - .26, claw("latch", "pin", 40, -70, -30), dict(arc=(0, -90, 0))), (LATCH - .02, on("latch", "pin"), dict(ease="in")), (LATCH + .12, on("latch", "pin")), *let_go(LATCH + .16, "latch", "pin"),
                 (LATCH + .28, hook("stock", "stock", 30, -70, -30)), (GRAB, on("stock", "stock"), dict(ease="in")), (RIP + .1, on("stock", "stock")), (AWAY + .26, on("stock", "stock")),
                 (AWAY + .3, dict(OFFSCREEN)),
                 (BACK - .24, claw("charge", "charge", 90, 20, 0)), (BACK - .03, on("charge", "charge"), dict(ease="in")), (BACK + .12, on("charge", "charge")),
                 *let_go(BACK + .16, "charge", "charge"), (OUT - .02, claw("group", "bolt", 30, -80, -50)), (OUT + .1, on("group", "bolt", when=CATCH - .03)), (CATCH - .03, on("group", "bolt"), dict(ease="out", grip="out")),
                 (IN - .1, on("group", "bolt")), (PART, on("group", "bolt")), *let_go(PART + .02, "group", "bolt"),
                 (DRIVE - .1, claw("drive", "spring", 0, 10, -50)), (DRIVE - .005, on("drive", "spring"), dict(ease="in")), (HOME + .03, on("drive", "spring")), *let_go(HOME + .04, "drive", "spring"),
                 (STOCK - .24, dict(OFFSCREEN)), (STOCK - .2, on("stock", "stock")), (PIN + .04, on("stock", "stock")), *let_go(PIN + .06, "stock", "stock"),
                 (PIN + .2, claw("stock", None, 20, -90, -80)),
                 *fetch(LOAD - .42, "insert", M), (LOAD + .29, on("insert", M)),
                 (NOTCH - .24, claw("charge", "charge", 56, -14, 6)), (NOTCH - .1, on("charge", "charge"), dict(ease="out", grip="out")), *let_go(NOTCH + .13, "charge", "charge"),
                 (NOTCH + .24, claw("charge", "charge", 56, 42, 0, when=NOTCH + .13), dict(grip="in")),
                 (SLAP - .12, on("slap", None, off=(30, 64, -66), turn=(0, 0, 0)), dict(arc=(-77, 32, 36), loose=.6)), (SLAP, on("slap", None, off=(4, -6, -78), turn=(0, 0, 0))), (SLAP + .08, on("slap", None, off=(72, -34, -60), turn=(0, 0, 0)), dict(arc=(3, 17, 0), loose=.4)),
                 (SLAP + .34, on("support", None, off=(40, -80, -40), fingers_like="hook"), dict(arc=(-22, 18, -29), loose=.9)), (SLAP + .54, "support", dict(arc=(-20, -20, 0), loose=.35)), (length, "support")]
    right_hand = [(0, "grip"), (.12, "safe"), (END - .1, "safe"), (END + .1, "grip"), (length, "grip")]
    wide = dict(x=-130, y=40, z=-40)
    under = dict(x=-40, y=-60, z=-120)  # the forearm comes up from below and the right, so that the back of the gun stays in sight
    elbow = [(0, {}), (MAG - .04, wide), (MAG + .5, wide), (YANK - .1, {}), (LET + .1, {}), (LATCH - .1, under), (AWAY + .1, under), (BACK - .1, {}), (CATCH - .1, {}), (IN - .5, {}), (IN - .1, under), (PIN + .08, under),
             (LOAD - .4, wide), (LOAD + .2, wide), (NOTCH, {}), (length, {})]
    elbow = sorted([(t, {"x": 0, "y": 0, "z": 0, **k}) for t, k in elbow], key=lambda e: e[0])
    drop = dict(x=-80, y=-220, z=-120)  # the right elbow goes down and out of the way of the bolt group as it slides out and back
    clear_of = [(t, {"x": 0, "y": 0, "z": 0, **k}) for t, k in [(0, {}), (BACK, {}), (OUT - .02, drop), (CATCH + .14, drop), (CATCH + .46, {}), (IN - .5, {}), (IN - .3, drop), (IN - .1, drop), (IN + .16, {}), (length, {})]]
    events = [(.06, "hurry", 1), (MAG, "grab", 1), (MAG + .06, "magazine-release", 1), (MAG + .14, "magazine-out", 1), (MAG + .5, "pouch", .5),
              (YANK - .02, "grab", 1), (YANK + .1, "bolt-back", 1), (LET + .08, "bolt-home", 1), (LATCH - .02, "grab", .8), (LATCH + .07, "pin-out", 1), (GRAB - .02, "grab", 1), (RIP + .02, "stock-off", 1), (RIP + .02, "slap", .7),
              (AWAY + .2, "hurry", .8), (BACK - .03, "grab", 1), (BACK + .1, "bolt-back", 1), (OUT + .06, "carrier-out", 1), (CATCH, "grab", 1), (CATCH + .14, "spring-out", 1), (SHOWN + .2, "hurry", .7), (IN - .5, "hurry", 1),
              (IN - .06, "carrier-in", 1), (DRIVE, "slap", 1), (HOME, "bolt-home", 1), (STOCK - .2, "hurry", .8), (SEAT, "stock-on", 1), (SEAT, "slap", 1), (PIN, "pin-in", 1),
              (LOAD - .46, "pouch", .5), (LOAD, "magazine-hook", .8), (LOAD + .12, "magazine-in", 1), (LOAD + .24, "magazine-tug", .8), (NOTCH - .1, "grab", .8), (NOTCH, "bolt-back", 1), (NOTCH + .1, "bolt-lock", 1),
              (SLAP, "bolt-slap", 1), (SLAP, "slap", 1), (SLAP + .1, "bolt-home", 1), (END - .2, "hurry", .8), (END, "shoulder", 1), (END + .3, "ready")]
    return dict(length=length, swings=5.2, hard=2.2, weapon=weapon, elbows=dict(left=elbow, right=clear_of),
                about=dict(bolt="carrier", stock="stock", chambered=at(478, 22.4), magazine=well, charge=(0, 252.3, 212), release=(0, 146.6, 64.8)),
                rides=dict(bolt=["spring"], stock=["pin"]),
                parts=dict(bolt=bolt, spring=spring, chambered=chambered, stock=stock, pin=pin, charge=charge, magazine=magazine, release=release),
                hands=dict(left=left_hand, right=right_hand), events=sorted(events, key=lambda e: e[0]))


def deagle(name, sockets):
    """A Desert Eagle stripped the way Magnum Research tells it, by someone who has done it a thousand times. The magazine is
    torn out and the slide ripped back so that the round flies. The pin is pinched in and the lock swung, and the barrel pulled
    forward, lifted off and held up to look into. The slide is drawn off the front with its springs and bolt. Back it goes,
    the barrel drops onto it, the lock snaps shut, a magazine is slammed home and the slide racked."""
    grip, barrel_mid, slide_mid = sockets["grip"], sockets["barrel"], sockets["slide"]
    half = math.tan(math.radians(VIEW[name]["fov"] / 2))
    view = lambda x, y, away: (x * half * away, y * half * away, -away)
    at = lambda x, y, z=0: (-z, y + 138.1, x - 136.6)  # from the millimetres of roster/deagle.py
    see = lambda spot, x, y, away, barrel, top, last=None: aim(name, grip, spot, x, y, away, **facing(name, barrel, top, last))

    left = see(at(140, 0), .02, .18, 320, (-.55, .55, -.62), (.68, .72, .12))  # the left side, for the magazine and the slide
    lock = see(at(170, -20), .04, .02, 320, (-.70, .55, -.45), (-.55, -.20, .81), left)  # rolled over, the right side and its lever up
    off = see(at(150, 0), .24, -.10, 330, (-.45, .60, -.66), (.30, .84, .44), lock)  # lower and to the right, to leave room for what came off
    drawn = see(at(100, -20), .16, .04, 340, (-.90, .30, -.30), (.10, .70, .70), off)  # flat and sideways: the slide is seen to leave
    fit = see(at(160, 0), .12, .0, 300, (-.74, .54, -.40), (.36, .78, .51), drawn)  # muzzle up and rolled towards the eye, to set the slide and barrel on
    feed = see(at(60, -60), .06, .02, 330, (-.45, .74, -.50), (.66, .62, .42), left)
    rack = see(at(140, 20), .06, .02, 330, (-.80, .15, -.58), (.0, 1.0, .25), feed)  # sideways, so that the round is seen to fly

    MAG, YANK, PULL, LET, PINCH, TURN, GRAB, FWD, UP = .34, 1.10, 1.20, 1.36, 1.84, 1.98, 2.46, 2.62, 2.80
    SHOWN, LOOK, SIDE, AWAY, TAKE, SFWD, SUP, SHOW, TUMBLE, BACK, SET, SHUT = 3.08, 3.36, 3.62, 3.84, 4.16, 4.30, 4.42, 4.84, 5.36, 5.86, 6.02, 6.12
    FETCH, SEATED, LOCK, CLOSE, LOAD, RACK, BACK2, LET2, END = 6.40, 6.82, 7.36, 7.48, 8.16, 8.64, 8.76, 8.84, 9.36
    weapon = [*thrown(0, .30, REST, left)[:-2], (MAG + .10, lean(left, roll=-6, pitch=3)), (MAG + .30, lean(left, y=4)),
              *thrown(MAG + .42, YANK - .1, left, rack)[:-2], (YANK - .03, rack),
              (PULL + .03, lean(rack, z=14, pitch=5, roll=4)), (LET + .12, lean(rack, z=-8, pitch=-4, roll=-4)),
              *thrown(LET + .14, PINCH - .08, rack, lock)[:-1], (TURN + .02, lean(lock, roll=8, pitch=3)), (TURN + .14, lean(lock, roll=-3)), (GRAB - .1, lock),
              *thrown(GRAB - .06, FWD - .04, lock, off)[:-2], (UP, lean(off, y=-8, pitch=-3)), (SHOWN, off), (LOOK, lean(off, roll=13, y=14, pitch=5)), (SIDE, lean(off, roll=-10, yaw=5)), (AWAY, lean(off, yaw=12, y=-8)),
              *thrown(AWAY + .02, TAKE - .02, off, drawn)[:-1], (SFWD + .02, lean(drawn, z=16, pitch=4)), (SUP + .1, lean(drawn, y=-10)), (SHOW - .1, lean(drawn, y=-60, z=14)), (TUMBLE, lean(drawn, roll=8, y=-64, z=14)), (TUMBLE + .14, lean(drawn, roll=-4, y=-62, z=10)),
              *thrown(TUMBLE + .24, BACK, drawn, fit)[:-1], (SET, lean(fit, y=4)), (SHUT + .02, lean(fit, z=-18, x=4, pitch=-3)), (SHUT + .14, lean(fit, z=6)), (SHUT + .24, fit),
              (SEATED - .1, lean(fit, y=10, pitch=3)), (SEATED + .03, lean(fit, y=-22, pitch=-7, roll=4)), (SEATED + .16, lean(fit, y=5, pitch=2)), (SEATED + .24, fit),
              *thrown(SEATED + .3, LOCK - .06, fit, lock)[:-1], (CLOSE + .02, lean(lock, roll=-9, pitch=-3)), (CLOSE + .14, lean(lock, roll=3)),
              *thrown(CLOSE + .18, LOAD - .34, lock, feed)[:-2], (LOAD - .06, feed), (LOAD + .06, lean(feed, y=16, z=6, pitch=5, roll=-6)), (LOAD + .17, lean(feed, y=-3)),
              *thrown(LOAD + .2, RACK - .12, feed, rack)[:-2], (RACK, rack), (BACK2 + .03, lean(rack, z=18, pitch=5, roll=-5)), (LET2 + .12, lean(rack, z=-8, pitch=-4, roll=4)),
              *thrown(LET2 + .16, END, rack, REST, over=.05)[:-1], (END + .2, REST), (END + .5, REST)]
    length = END + .5
    carried = Carried(name, grip, weapon, length)
    keys = lambda about, stops: carried.path(about, stops)

    # the magazine: let drop by the thumb and torn away by the left hand; the new one comes up from the belt
    well = sockets["magazine"]
    gone, waist = (view(-1.5, -3.2, 320), (-.3, .2, -.93), (-.1, .97, .1)), (view(-1.3, -2.3, 320), (-.5, .1, -.86), (.1, .99, .1))
    magazine = keys(well, [(0, {}), (MAG + .06, {}), (MAG + .18, dict(y=-55, z=-14, pitch=2), "in"), (MAG + .30, dict(y=-112, z=-29, x=26, pitch=-10, roll=-12), "out"), (MAG + .56, gone, "in"),
                           (LOAD - .52, waist), (LOAD - .2, dict(y=-150, z=-39, x=8, pitch=-8, roll=-4), "out"), (LOAD - .08, dict(y=-84, z=-22, x=1, pitch=1)), (LOAD, dict(y=-84, z=-22, x=1, pitch=1)),
                           (LOAD + .055, dict(y=-40, z=-10)), (LOAD + .12, dict(y=1.5)), (LOAD + .16, {}), (length, {})])
    release = [(0, {}), (MAG - .1, {}), (MAG - .05, dict(x=-1.6)), (MAG + .16, dict(x=-1.6)), (MAG + .22, {}), (length, {})]

    # the slide: ripped back and let go; later drawn off the front, shown, set back on; racked at the end
    BACKED = dict(z=-54)
    rack_keys = lambda t0, t1, t2: [(t0 - .01, {}), (t1, BACKED, "in"), (t2, BACKED), (t2 + .08, {}, "in")]
    shown = lambda x, y, away, barrel, top: (view(x, y, away), barrel, top)
    slide = keys(slide_mid, [(0, {}), *rack_keys(YANK, PULL + .02, LET), (TAKE, {}), (SFWD, dict(z=60), "in"), (SUP, dict(y=50, z=70), "out"),
                             (SHOW, shown(-.24, .13, 310, (0.94, -0.17, 0.31), (0.03, -0.84, -0.54)), "out"), (SHOW + .22, shown(-.20, .11, 296, (0.94, -0.17, 0.31), (0.25, -0.28, -0.93))),
                             (TUMBLE - .12, shown(-.26, .14, 302, (0.94, -0.17, 0.31), (0.31, -0.01, -0.95))), (TUMBLE + .12, shown(-.22, .11, 310, (0.94, -0.17, 0.31), (0.19, -0.50, -0.85))),
                             (BACK - .14, dict(y=85, z=78), "in"), (BACK, dict(y=50, z=70), "out"), (SET, dict(z=60)), (SHUT, {}, "in"), (RACK - .02, {}), *rack_keys(RACK, BACK2 + .02, LET2), (length, {})])

    # the round from the chamber goes back with the slide and flies out over the top
    eject = sockets["eject"]
    fly = keys(eject, [(0, {}), (YANK - .01, {}), (PULL - .02, dict(z=-34), "in"), (PULL + .03, dict(z=-40, y=18, x=-6)),
                       (PULL + .15, (view(.20, .46, 260), (.2, .7, -.7), (.9, -.3, -.3)), "out"), (PULL + .30, (view(.70, .52, 250), (.8, -.5, -.3), (.2, .2, .96))),
                       (PULL + .52, (view(1.6, -.2, 240), (-.3, -.9, .3), (.9, -.3, .1)), "in"), (PULL + .54, dict(y=-4000)), (length, dict(y=-4000))])

    # the lock: the pin goes in from the left, the lever swings down and back, and later shut again
    swing = dict(pitch=-115)
    lever = keys(sockets["lever"], [(0, {}), (TURN, {}), (TURN + .16, swing), (CLOSE, swing), (CLOSE + .15, {}), (length, {})])
    pin_in = [(0, {}), (TURN - .08, {}), (TURN - .02, dict(x=-2.2)), (TURN + .14, dict(x=-2.2)), (TURN + .2, {}), (length, {})]

    # the barrel: forward, up and out, turned in the light, flung aside; later dropped on again and drawn home
    spot = (view(-2.6, -1.6, 320), (-.6, .5, -.62), (.6, .78, .1))
    barrel = keys(barrel_mid, [(0, {}), (FWD - .10, {}), (FWD, dict(z=14), "in"), (UP, dict(y=45, z=18), "out"),
                               (SHOWN, shown(-.18, .17, 310, (-.72, .34, -.60), (.10, .95, .30)), "out"), (LOOK - .14, shown(-.16, .18, 300, (-.84, .50, -.20), (.34, .76, .55))),
                               (LOOK + .12, shown(-.15, .17, 302, (-.95, .30, -.06), (.28, .95, .12))), (SIDE, shown(-.19, .18, 302, (-.97, .12, -.21), (-.04, .93, .37))),
                               (AWAY - .14, shown(-.26, .20, 300, (-.94, .28, -.19), (-.20, .90, .39))), (AWAY + .12, spot, "in"),
                               (FETCH - .2, spot), (SEATED - .14, dict(y=46, z=20), "out"), (SEATED - .05, dict(y=0, z=14), "in"), (SEATED, {}, "in"), (length, {})])

    hammer = [(0, {}), (YANK, {}), (PULL, dict(pitch=34)), (END - .1, dict(pitch=34)), (END + .05, {}), (length, {})]

    claw = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="claw", **k)
    hook = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="hook", **k)
    HIT = dict(ease="in")
    M = "magazine"
    left_hand = [(0, "support"), (.04, "support"), (.20, claw("magazine", M, 50, -40, 0), dict(arc=(-20, 0, 0))), (MAG + .18, on("magazine", M), HIT), (MAG + .30, on("magazine", M)),
                 *let_go(MAG + .32, "magazine", M), (MAG + .50, claw("magazine", M, 90, 20, 30, when=MAG + .32)),
                 (YANK - .24, hook("slide", "slide", -15, -80, 5)), (YANK - .01, on("slide", "slide"), dict(ease="in")), (LET, on("slide", "slide")),
                 *let_go(LET + .004, "slide", "slide"), (LET + .12, hook("slide", "slide", 15, -120, -45, when=LET)),
                 (PINCH - .20, hook("lever", "lever", 20, -55, 20)), (PINCH, on("lever", "lever"), dict(ease="in")), (TURN + .05, on("lever", "lever")), *let_go(TURN + .055, "lever", "lever"), (TURN + .22, hook("lever", "lever", 30, -70, 10, when=TURN + .05)),
                 (GRAB - .14, hook("barrel", "barrel", 30, -10, -5)), (GRAB, on("barrel", "barrel"), dict(ease="out")), (AWAY + .02, on("barrel", "barrel")),
                 *let_go(AWAY + .03, "barrel", "barrel"),
                 (AWAY + .12, hook("barrel", "barrel", 20, -60, -10, when=AWAY + .03)),
                 (TAKE, on("slide", "slide"), dict(ease="in")), (SHUT + .04, on("slide", "slide")), *let_go(SHUT + .06, "slide", "slide"), (SHUT + .13, hook("slide", "slide", -30, 30, -30, when=SHUT + .06)),
                 (SHUT + .20, dict(OFFSCREEN)),
                 (FETCH - .16, on("barrel", "barrel", when=FETCH)), (FETCH, on("barrel", "barrel")), (SEATED + .03, on("barrel", "barrel")), *let_go(SEATED + .05, "barrel", "barrel"),
                 (SEATED + .11, hook("barrel", "barrel", 25, -50, -10, when=SEATED + .05)), (SEATED + .24, hook("support", None, 50, -60, -20)),
                 (LOCK - .10, hook("lever", "lever", 30, -70, 10)), (LOCK, on("lever", "lever"), dict(ease="in")), (CLOSE + .05, on("lever", "lever")), *let_go(CLOSE + .055, "lever", "lever"),
                 *fetch(LOAD - .42, "magazine", M), (LOAD + .16, on("magazine", M)), *let_go(LOAD + .18, "magazine", M),
                 (RACK - .18, hook("slide", "slide", -15, -80, 5)), (RACK, on("slide", "slide"), dict(ease="in")), (LET2, on("slide", "slide")), *let_go(LET2 + .004, "slide", "slide"),
                 (LET2 + .18, claw("support", None, 60, -30, -20)), (LET2 + .40, "support", dict(arc=(-20, -20, 0), loose=.35)), (length, "support")]
    # (the trigger finger leaves the frame while the lever turns: it would hide it)
    right_hand = [(0, "grip"), (.12, "safe"), (PINCH - .24, "safe"), (PINCH - .08, "grip"), (TURN + .36, "grip"), (TURN + .52, "safe"),
                  (LOCK - .24, "safe"), (LOCK - .08, "grip"), (CLOSE + .36, "grip"), (CLOSE + .52, "safe"), (END - .1, "safe"), (END + .1, "grip"), (length, "grip")]
    wide = dict(x=-120, y=40, z=-40)
    low = dict(x=60, y=-150, z=-60)  # the elbow of the hand that reaches over the top to the lock
    under = dict(x=120, y=-140, z=-60)
    elbow = [(0, {}), (AWAY + .02, under), (TAKE + .04, under), (TAKE + .3, {}), (PINCH - .24, low), (TURN + .18, low), (TURN + .4, {}), (MAG - .06, wide), (MAG + .5, wide), (YANK - .1, {}), (LOAD - .5, {}), (LOAD - .3, wide), (LOAD + .2, wide), (LOAD + .4, {}), (length, {})]
    elbow = sorted([(t, {"x": 0, "y": 0, "z": 0, **k}) for t, k in elbow], key=lambda e: e[0])
    events = [(.06, "hurry", 1), (MAG - .05, "magazine-release", 1), (MAG + .12, "magazine-out", 1), (MAG + .17, "grab", 1), (MAG + .5, "pouch", .5),
              (YANK - .02, "grab", 1), (PULL, "slide-back", 1), (LET + .07, "slide-home", 1), (PINCH - .02, "grab", .8), (TURN, "lock-turn", 1),
              (GRAB - .02, "grab", 1), (FWD + .04, "barrel-off", 1), (SHOWN, "hurry", .7), (LOOK + .2, "hurry", .6), (AWAY, "hurry", 1),
              (TAKE - .02, "grab", 1), (SFWD, "slide-off", 1), (SHOW + .1, "hurry", .6), (TUMBLE - .1, "hurry", .7), (SHUT - .03, "slide-on", 1),
              (FETCH, "grab", .8), (SEATED - .02, "barrel-on", 1), (SEATED, "slap", .7), (LOCK - .02, "grab", .8), (CLOSE, "lock-turn", 1), (CLOSE + .08, "slap", .8),
              (LOAD - .46, "pouch", .5), (LOAD, "magazine-hook", .8), (LOAD + .12, "magazine-in", 1),
              (RACK - .02, "grab", .8), (BACK2, "slide-back", 1), (LET2 + .07, "slide-home", 1), (END - .2, "hurry", .8), (END, "shoulder", 1), (END + .3, "ready")]
    return dict(length=length, swings=5.2, hard=2.2, weapon=weapon, elbows=dict(left=elbow),
                about=dict(slide="slide", safety="slide", barrel="barrel", recoil="slide", chambered="eject", lever="lever", lock="pin",
                           hammer=(0, 110, -104), magazine=well, release=(0, 90, -40)),
                rides=dict(slide=["safety", "recoil"]),
                parts=dict(slide=slide, barrel=barrel, chambered=fly, lever=lever, lock=pin_in, hammer=hammer, magazine=magazine, release=release),
                hands=dict(left=left_hand, right=right_hand), events=sorted(events, key=lambda e: e[0]))


def glock(name, sockets):
    """A Glock stripped the way its maker tells it, fast. The magazine is torn out and the slide ripped back so that the round
    flies. The thumb locks it open and the pistol is rolled over for a look into the empty chamber, then the slide is let run
    home. The trigger clicks, the two tabs of the slide lock are pinched down and the slide is pushed off the front with the
    barrel and spring in it. It is turned over and looked into, run back onto the frame, a magazine slammed home and the slide
    racked."""
    grip, slide_mid = sockets["grip"], sockets["slide"]
    half = math.tan(math.radians(VIEW[name]["fov"] / 2))
    view = lambda x, y, away: (x * half * away, y * half * away, -away)
    at = lambda x, y, z=0: (-z, y + 135.5, x - 100.0)  # from the millimetres of roster/glock18.py
    see = lambda spot, x, y, away, barrel, top, last=None: aim(name, grip, spot, x, y, away, **facing(name, barrel, top, last))

    left = see(at(110, 0), .02, .18, 300, (-.55, .55, -.62), (.68, .72, .12))  # the left side, for the magazine and the slide
    lock = see(at(120, -15), .02, .08, 290, (-.80, .34, -.50), (.36, .93, .06), left)  # the tabs in the picture
    off = see(at(100, 0), .18, .02, 370, (-.97, .10, -.20), (-.30, .55, .78), lock)  # lower and to the right, to leave room for what came off
    drawn = see(at(70, -20), .26, .08, 390, (-.98, .08, -.18), (-.30, .55, .78), off)  # flat and sideways: the slide is seen to leave
    fit = see(at(110, 0), -.08, .14, 440, (-.90, .42, -.10), (.30, .70, .65), drawn)
    feed = see(at(40, -60), .06, .02, 320, (-.45, .74, -.50), (.66, .62, .42), left)
    rack = see(at(85, 10), .02, .12, 330, (-.88, .12, -.46), (-.30, .42, .86), feed)  # sideways with its top to the eye: the port is seen to open
    chamber = see(at(78, 0), .04, .10, 185, (-.46, .46, -.76), (-.36, .52, .77), rack)  # looking down and forward into the open port

    MAG, YANK, PULL, LOCK, EYE, RUN, CLICK, PINCH, DOWN, TAKE, SFWD, SUP = .34, 1.08, 1.18, 1.38, 1.74, 2.50, 2.90, 3.16, 3.32, 3.64, 3.80, 3.94
    SHOW, TUMBLE, LOOK, BACK, SET, SHUT, LOAD, RACK, BACK2, LET2, END = 4.22, 4.72, 5.04, 5.56, 5.64, 5.78, 6.56, 7.04, 7.16, 7.32, 7.84
    weapon = [*thrown(0, .30, REST, left)[:-2], (MAG + .10, lean(left, roll=-6, pitch=3)), (MAG + .30, lean(left, y=4)),
              *thrown(MAG + .40, YANK - .1, left, rack)[:-2], (YANK - .03, rack),
              (PULL + .03, lean(rack, z=14, pitch=5, roll=4)), (LOCK, lean(rack, z=3, pitch=1)),
              *thrown(LOCK + .05, EYE, rack, chamber)[1:-1], (EYE + .34, lean(chamber, yaw=-5, roll=7, pitch=-3)), (RUN - .02, lean(chamber, yaw=4, roll=-4, y=2)),
              (RUN + .11, lean(chamber, z=-9, pitch=-4, roll=-2)), *thrown(RUN + .14, CLICK - .12, chamber, rack)[1:-2],
              (CLICK - .04, lean(rack, y=6)), (CLICK + .03, lean(rack, y=4, pitch=-2)),
              *thrown(CLICK + .06, PINCH - .12, rack, lock)[:-1], (DOWN + .04, lean(lock, roll=5, pitch=2)), (DOWN + .08, lock),
              *thrown(DOWN + .10, TAKE - .04, lock, off)[:-2], (TAKE, off),
              *thrown(TAKE + .02, SFWD - .02, off, drawn)[:-2], (SFWD + .04, lean(drawn, z=16, pitch=4)), (SUP + .1, lean(drawn, y=-12)), (SHOW - .1, lean(drawn, x=40, y=-58, z=50)),
              (TUMBLE, lean(drawn, roll=8, x=46, y=-62, z=56)), (LOOK, lean(drawn, roll=-4, x=42, y=-60, z=50)),
              *thrown(LOOK + .10, BACK, drawn, fit)[:-2], (SET, lean(fit, y=4)), (SHUT - .09, fit), (SHUT + .02, lean(fit, z=18, pitch=7, roll=6)), (SHUT + .15, lean(fit, z=-12, pitch=-5, roll=-3)), (SHUT + .26, fit),
              *thrown(SHUT + .30, LOAD - .34, fit, feed)[:-2], (LOAD - .06, feed), (LOAD + .06, lean(feed, y=16, z=6, pitch=5, roll=-6)), (LOAD + .17, lean(feed, y=-3)),
              *thrown(LOAD + .2, RACK - .1, feed, rack)[:-2], (RACK, rack), (BACK2 + .03, lean(rack, z=18, pitch=5, roll=-5)), (LET2 + .12, lean(rack, z=-8, pitch=-4, roll=4)),
              *thrown(LET2 + .16, END, rack, REST, over=.05)[:-1], (END + .2, REST), (END + .5, REST)]
    length = END + .5
    carried = Carried(name, grip, weapon, length)
    keys = lambda about, stops: carried.path(about, stops)

    HIDDEN = ((0, -300, 700), (0, 0, -1), (0, 1, 0))  # behind the eye

    # the magazine: let drop by the thumb and torn away by the left hand; the new one comes up from the belt. It leans
    well, lean22 = sockets["magazine"], .40
    out = lambda y, **k: dict(y=y, z=round(y * lean22, 1), **k)
    gone, waist = (view(-1.5, -3.2, 320), (-.3, .2, -.93), (-.1, .97, .1)), (view(-1.3, -2.3, 320), (-.5, .1, -.86), (.1, .99, .1))
    def fall(t0):
        p0, v, down = (26, -112, -112 * lean22), (217, -475, -190), (-.36, -.72, -.55)
        for k in (.04, .08, .12, .16, .20, .24, .28):
            yield t0 + k, dict(x=round(p0[0] + v[0] * k + 4905 * k * k * down[0], 1), y=round(p0[1] + v[1] * k + 4905 * k * k * down[1], 1), z=round(p0[2] + v[2] * k + 4905 * k * k * down[2], 1),
                               pitch=round(-10 - 90 * k, 1), roll=round(-12 - 160 * k, 1)), "linear"
    magazine = keys(well, [(0, {}), (MAG + .06, {}), (MAG + .18, out(-55, pitch=2), "in"), (MAG + .30, out(-112, x=26, pitch=-10, roll=-12), "out"), *fall(MAG + .30),
                           (MAG + .62, HIDDEN), (LOAD - .68, HIDDEN), (LOAD - .66, gone), (LOAD - .52, waist), (LOAD - .2, out(-150, x=8, pitch=-8, roll=-4), "out"), (LOAD - .08, out(-84, x=1, pitch=1)), (LOAD, out(-84, x=1, pitch=1)),
                           (LOAD + .055, out(-40)), (LOAD + .12, out(1.5)), (LOAD + .16, {}), (length, {})])
    release = [(0, {}), (MAG - .1, {}), (MAG - .05, dict(x=-1.6)), (MAG + .16, dict(x=-1.6)), (MAG + .22, {}), (length, {})]

    # the slide: ripped back and let go; drawn back a hair for the lock and pushed off the front, shown, run back on; racked
    BACKED, OPEN, HAIR = dict(z=-40), dict(z=-37.5), dict(z=-4)
    rack_keys = lambda t0, t1, t2: [(t0 - .01, {}), (t1, BACKED, "in"), (t2, BACKED), (t2 + .08, {}, "in")]
    shown = lambda x, y, away, barrel, top: (view(x, y, away), barrel, top)
    slide = keys(slide_mid, [(0, {}), (YANK - .01, {}), (PULL + .02, BACKED, "in"), (LOCK, BACKED), (LOCK + .03, OPEN, "in"), (RUN + .02, OPEN), (RUN + .10, {}, "in"), (PINCH + .02, {}), (PINCH + .09, HAIR), (TAKE, HAIR), (SFWD, dict(z=62), "in"), (SUP, dict(y=50, z=72), "out"),
                             # turned over: the underside, with the spring and the barrel in it, towards the eye
                             (SHOW, shown(-.22, .14, 270, (.93, -.20, .30), (-.05, -.55, -.83)), "out"), (SHOW + .25, shown(-.19, .13, 258, (.94, -.17, .31), (.10, -.38, -.92))),
                             (TUMBLE, shown(-.21, .14, 260, (.95, -.04, .30), (.06, -.46, -.89))), (LOOK, shown(-.19, .12, 266, (.93, .12, .34), (.08, -.40, -.91))),
                             (BACK - .14, dict(y=60, z=80), "in"), (BACK, dict(z=62), "out"), (SET, dict(z=40)), (SHUT, BACKED, "in"), (SHUT + .08, BACKED), (SHUT + .14, {}, "in"), (RACK - .02, {}), *rack_keys(RACK, BACK2 + .02, LET2), (length, {})])

    # The barrel and the rod of the spring go along only as far as the lug lets them: 3 mm, and the barrel's back tips down. That
    # is what opens the chamber. Off the frame they lie in the slide.
    bore, middle = np.array((0, 135.5, 96.0)), np.array(slide_mid, float)
    barrel, rod = [], []
    for t, d in slide:
        back = d["z"] if t < TAKE or t >= SET else 0
        if back > -.01:
            barrel.append((t, d)), rod.append((t, d))
            continue
        z, tip = max(back, -3), -2.4 * min(1, -back / 6)
        shift = bore - middle - Rotation.from_euler("X", tip, degrees=True).apply(bore - middle)
        barrel.append((t, dict(x=0, y=float(shift[1]), z=float(shift[2] + z), pitch=tip)))
        rod.append((t, dict(z=z)))
    stop = [(0, {}), (LOCK - .06, {}), (LOCK, dict(y=1.6)), (RUN, dict(y=1.6)), (RUN + .03, {}), (length, {})]

    # the round from the chamber goes back with the slide, held by its rim, until the ejector knocks it out to the right. In the
    # end the top one of the magazine takes its place: pushed forward by the slide, up the ramp and into the chamber
    NEXT = dict(x=-1.5, y=-11.8, z=-33.0)
    fly = keys(sockets["eject"], [(0, {}), (YANK - .01, {}), (PULL - .005, dict(z=-26), "in"), (PULL + .02, dict(z=-34, y=5, x=-6, yaw=-38)),
                                  (PULL + .15, (view(.20, .46, 250), (.2, .7, -.7), (.9, -.3, -.3)), "out"), (PULL + .30, (view(.70, .52, 240), (.8, -.5, -.3), (.2, .2, .96))),
                                  (PULL + .52, (view(1.6, -.2, 230), (-.3, -.9, .3), (.9, -.3, .1)), "in"), (PULL + .54, HIDDEN), (BACK2 - .001, HIDDEN), (BACK2, NEXT),
                                  (LET2 + .025, NEXT), (LET2 + .05, dict(x=-1, y=-10, z=-24.5, pitch=-5)), (LET2 + .066, dict(y=-4, z=-12.5, pitch=-7)), (LET2 + .08, {}), (length, {})])
    trigger = [(0, {}), (CLICK - .14, {}), (CLICK, dict(pitch=13)), (CLICK + .14, dict(pitch=13)), (CLICK + .22, {}), (length, {})]
    down = dict(y=-3.5)
    tabs = [(0, {}), (DOWN - .06, {}), (DOWN, down), (SHUT - .02, down), (SHUT + .03, {}), (length, {})]

    claw = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="claw", **k)
    hook = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="hook", **k)
    M = "magazine"
    curl = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="curled", **k)
    lifted = {"index-finger-phalanx-proximal": (-10, -8, 0), "index-finger-phalanx-intermediate": (8, 0, 0)}
    left_hand = [(0, "support"), (.04, "support"), (.20, curl("bring", M, 50, -40, 0), dict(arc=(-20, 0, 0))), (MAG + .18, on("bring", M), dict(ease="in")), (MAG + .30, on("bring", M)),
                 *let_go(MAG + .32, "bring", M), (MAG + .46, hook("bring", M, 70, -70, 40, when=MAG + .32)),
                 (YANK - .18, curl("rack", "slide", 40, -30, 40)), (YANK - .01, on("rack", "slide"), dict(ease="in")), (LOCK + .03, on("rack", "slide")),
                 *let_go(LOCK + .034, "rack", "slide"), (LOCK + .16, hook("rack", "slide", 15, -110, -45, when=LOCK)), (EYE + .06, "support", dict(arc=(-20, -20, 0))), (CLICK + .02, "support"),
                 (PINCH - .16, hook("tabs", "takedown", 20, -50, 20)), (PINCH, on("tabs", "takedown"), dict(ease="in")), (DOWN + .08, on("tabs", "takedown", keep=True)), (DOWN + .15, on("tabs", "takedown", off=(45, -30, 30), keep=True)), (TAKE - .08, curl("carry", "slide", 45, 45, 10, keep=True)),
                 (TAKE, on("carry", "slide"), dict(ease="in")), (SHOW - .28, on("carry", "slide", keep=True)), (SHOW - .15, curl("flip", "slide", 0, 16, 0, keep=True)), (SHOW - .02, on("flip", "slide")), (LOOK + .04, on("flip", "slide", keep=True)),
                 (BACK - .10, on("carry", "slide")), (SHUT + .08, on("carry", "slide")), *let_go(SHUT + .09, "carry", "slide"), (SHUT + .28, dict(OFFSCREEN)),
                 *fetch(LOAD - .42, "bring", M), (LOAD + .005, on("bring", M)), (LOAD + .04, on("bring", M, angles=lifted)), (LOAD + .09, on("seat", M)), (LOAD + .16, on("seat", M)), *let_go(LOAD + .18, "seat", M),
                 (RACK - .20, curl("rack", "slide", 95, -70, 30, keep=True)), (RACK - .09, curl("rack", "slide", 66, 46, 10, keep=True)), (RACK, on("rack", "slide"), dict(ease="in")), (LET2, on("rack", "slide")), *let_go(LET2 + .004, "rack", "slide"),
                 (LET2 + .18, hook("support", None, 40, -70, -10)), (LET2 + .40, "support", dict(arc=(-20, -20, 0), loose=.35)), (length, "support")]
    right_hand = [(0, "grip"), (.12, "safe"), (PULL + .02, "safe"), (LOCK - .04, "stop"), (LOCK + .06, "stop"), (LOCK + .2, "safe"), (RUN - .16, "safe"), (RUN - .04, "stop"), (RUN + .05, "stop"), (CLICK - .24, "safe"), (CLICK - .14, "grip"), (CLICK, "pull"), (CLICK + .14, "pull"), (CLICK + .22, "grip"), (CLICK + .34, "safe"),
                  (END - .1, "safe"), (END + .1, "grip"), (length, "grip")]
    wide = dict(x=-200, y=60, z=-40)
    under = dict(x=0, y=0, z=0)
    low_l = dict(x=-90, y=-150, z=0)
    lower_l = dict(x=-120, y=-240, z=0)
    elbow = [(0, {}), (MAG - .06, wide), (MAG + .5, wide), (YANK - .1, {}), (PINCH - .26, under), (DOWN + .06, under), (TAKE, low_l), (SHOW - .2, low_l), (SHOW, {}), (LOOK - .1, {}), (BACK - .2, low_l), (SHUT - .1, lower_l), (SHUT + .1, lower_l), (SHUT + .3, {}), (LOAD - .3, wide), (LOAD + .2, wide), (LOAD + .4, {}), (length, {})]
    elbow = sorted([(t, {"x": 0, "y": 0, "z": 0, **k}) for t, k in elbow], key=lambda e: e[0])
    low = dict(x=60, y=-90, z=0)  # the right elbow sinks while the other hand is over the slide, so its thumb passes above
    lower = [(t, {"x": 0, "y": 0, "z": 0, **k}) for t, k in [(0, {}), (YANK - .2, {}), (YANK - .02, low), (LOCK + .1, low), (LOCK + .34, {}), (RACK - .2, {}), (RACK - .02, low), (LET2 + .1, low), (LET2 + .34, {}), (length, {})]]
    events = [(.06, "hurry", 1), (MAG - .05, "magazine-release", 1), (MAG + .12, "magazine-out", 1), (MAG + .17, "grab", 1), (MAG + .5, "pouch", .5),
              (YANK - .02, "grab", 1), (PULL, "slide-back", 1), (LOCK - .01, "slide-lock", 1), (EYE - .1, "hurry", .7), (RUN, "slide-release", 1), (RUN + .10, "slide-home", 1), (RUN + .16, "hurry", .7), (CLICK, "dry", 1), (PINCH - .02, "grab", .8), (DOWN, "lock-down", 1),
              (TAKE - .02, "grab", 1), (SFWD, "slide-off", 1), (SHOW + .1, "hurry", .6), (TUMBLE - .1, "hurry", .7), (LOOK + .1, "hurry", .6), (SET, "slide-on", 1), (SHUT - .02, "slide-back", 1), (SHUT + .12, "slide-home", 1),
              (LOAD - .46, "pouch", .5), (LOAD, "magazine-hook", .8), (LOAD + .12, "magazine-in", 1),
              (RACK - .02, "grab", .8), (BACK2, "slide-back", 1), (LET2 + .07, "slide-home", 1), (END - .2, "hurry", .8), (END, "shoulder", 1), (END + .3, "ready")]
    return dict(length=length, swings=5.2, hard=2.2, weapon=weapon, elbows=dict(left=elbow, right=lower),
                about=dict(slide="slide", barrel="slide", recoil="slide", chambered="eject", **{"slide-stop": "catch"}, takedown="takedown", trigger=(0, 106, -13), magazine=well, release=(0, 90, -40)),
                rides=dict(slide=["spring"]),
                parts=dict(slide=slide, barrel=barrel, recoil=rod, chambered=fly, **{"slide-stop": stop}, trigger=trigger, takedown=tabs, magazine=magazine, release=release),
                hands=dict(left=left_hand, right=right_hand), events=sorted(events, key=lambda e: e[0]))
