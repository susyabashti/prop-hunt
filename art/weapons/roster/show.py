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
from roster.keys import OFFSCREEN, REST, VIEW, cocked, let_go, near, on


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
    """An AK-47 cleared and stripped by someone who has done it a thousand times. The handle is pulled for a look at the brass, the
    catch is struck and the cover torn off, the spring pulled out, and the carrier ripped back and up with its long piston. That
    is held up to the light, rammed home again, spring and cover follow, the cover is slapped down and the right hand racks it.
    The magazine stays in, so its top round shows in the open rifle."""
    grip = sockets["grip"]
    half = math.tan(math.radians(VIEW[name]["fov"] / 2))
    view = lambda x, y, away: (x * half * away, y * half * away, -away)  # as in aim
    at = lambda x, y, z=0: (-z, y + 200.8, x - 445.4)  # from the millimetres of roster/ak47.py
    see = lambda spot, x, y, away, barrel, top, last=None: aim(name, grip, spot, x, y, away, **facing(name, barrel, top, last))

    left = see(at(360, 0), .02, -.06, 335, (-.44, .78, -.44), (.80, .52, .30))
    open_ = see(at(330, 25), -.02, -.14, 315, (-.60, .50, -.62), (.10, .76, .64), left)
    held, over = cocked(name)
    clear = lean(held, x=-22, y=4, z=66, yaw=12, pitch=15, roll=-10)  # as in the reload, but near and steep
    breech = see(at(400, 10), -.34, -.50, 300, (-.46, .46, -.76), (.14, .80, .58), open_)
    close = see(at(300, 25), .04, -.12, 330, (-.70, .40, -.59), (-.08, .80, .60), open_)
    rack = see(at(350, 10), .02, -.06, 300, (-.42, .38, -.82), (-.76, .58, .30), close)

    BRASS, SEEN, CATCH, OFF, AWAY, SPRING, OUT, CARRIER, RIP, SHOW = 1.72, 2.12, 3.10, 3.34, 3.66, 4.10, 4.44, 4.92, 5.04, 5.55
    BACK, IN, HOME, BACKSPRING, SEAT, COVER, DOWN, RACK, FREE_, END = 6.40, 6.66, 6.92, 7.46, 7.68, 8.28, 8.56, 9.22, 9.40, 10.10

    weapon = [*thrown(0, .36, REST, left), (1.02, lean(left, yaw=4, roll=6, y=5)),
              *thrown(1.10, 1.46, lean(left, yaw=5, roll=7, y=6), clear)[:-1], (BRASS - .05, clear), (BRASS + .08, lean(clear, z=18, pitch=4, roll=5)), (BRASS + .24, lean(clear, z=6, y=4)), (SEEN - .02, lean(clear, y=4, roll=-6)), (SEEN + .09, lean(clear, z=-16, y=-8, pitch=-4, roll=-3)), (SEEN + .22, clear),
              *thrown(CATCH - .50, CATCH - .15, clear, open_)[:-1], (CATCH - .03, lean(open_, x=-36, z=-50, roll=30)), (CATCH + .06, lean(open_, x=-40, y=-18, z=-50, pitch=-5, roll=34)), (OFF + .10, lean(open_, y=14, pitch=6, roll=4)), (AWAY + .1, lean(open_, yaw=3)),
              (SPRING, lean(open_, roll=-5)), (OUT - .02, lean(open_, roll=-6)), (OUT + .14, lean(open_, y=-8, z=16, pitch=-3)), (CARRIER - .1, lean(open_, yaw=-4, roll=4)),
              (RIP, lean(open_, y=4)), (RIP + .12, lean(open_, z=22, y=-10, pitch=-6, roll=8)), *thrown(RIP + .2, SHOW, lean(open_, z=16, y=-6), breech), (BACK - .06, lean(breech, yaw=5, roll=-6, x=6)),
              *thrown(BACK, IN - .02, lean(breech, yaw=5, roll=-6), close, over=.04)[:-1], (HOME, lean(close, y=-5)), (HOME + .08, lean(close, z=-18, y=-4, pitch=-3)), (HOME + .2, close),
              (BACKSPRING, lean(close, roll=5)), (SEAT, lean(close, y=-4, z=-12)), (SEAT + .16, lean(close, y=3, z=2)), (COVER - .1, lean(close, yaw=-3, roll=-4, pitch=3)),
              (DOWN - .08, lean(close, x=-30, y=8, z=-40, pitch=4, roll=28)), (DOWN + .07, lean(close, x=-34, y=-24, z=-40, pitch=-7, roll=32)), (DOWN + .18, lean(close, y=8, pitch=3, roll=8)), (DOWN + .28, close),
              *thrown(DOWN + .32, RACK - .12, close, rack)[:-2], (RACK - .01, rack), (RACK + .07, lean(rack, z=26, y=4, pitch=3, roll=-5)), (FREE_ - .02, lean(rack, z=18, roll=-3)), (FREE_ + .11, lean(rack, z=-16, y=-7, pitch=-4, roll=3)), (FREE_ + .22, rack),
              *thrown(FREE_ + .24, END, rack, REST, over=.05)[:-1], (END + .2, REST), (END + .5, REST)]
    length = END + .5
    carried = Carried(name, grip, weapon, length)

    # the cover: the catch is struck, its back jumps up, and it is torn off; later it comes back and is slapped down
    hinge = np.array((0, 8, 112))  # its front end, from its middle
    mid = np.array(sockets["cover"])
    park = lambda spot: (spot, (0, 0, -1), (0, 1, 0))
    away = park((-330, -380, -240))
    up = lambda pitch: swung(mid, mid + hinge, pitch) - mid  # as a shift of the middle
    tipped = lambda pitch: dict(zip("xyz", up(pitch).round(1).tolist()), pitch=pitch)
    cover = carried.path(mid, [(0, {}), (CATCH + .05, {}), (CATCH + .14, tipped(13), "out"), (OFF, tipped(16)), (OFF + .15, (view(-.45, .30, 300), (-.45, .15, -.88), (.30, .92, .24)), "in"), (AWAY, away),
                               (SEAT + .32, away), (COVER - .02, (view(-.22, .34, 290), (-.60, .42, -.68), (.10, .84, .53)), "out"), (DOWN - .12, tipped(14)), (DOWN - .06, tipped(9)), (DOWN, {}, "in"), (length, {})])

    # the recoil spring: in, up out of its slot, and back out of the carrier
    seat = sockets["spring"]
    spring = carried.path(seat, [(0, {}), (CATCH + .02, {}), (CATCH + .05, dict(z=4)), (CATCH + .2, {}), (SPRING, {}), (SPRING + .08, dict(z=9)), (SPRING + .15, dict(y=16, z=4), "out"), (OUT, dict(y=30, z=-92), "in"),
                                 (OUT + .22, (view(-.62, -.10, 300), (-.80, .35, -.48), (.20, .92, .33)), "out"), (CARRIER - .1, away, "in"),
                                 (HOME + .3, away), (BACKSPRING - .14, (view(-.50, .02, 290), (-.75, .30, -.59), (.20, .93, .3)), "out"), (BACKSPRING, dict(y=30, z=-92)), (SEAT - .08, dict(y=16, z=4)), (SEAT, {}, "in"), (length, {})])

    # the carrier: back to the end of the receiver, up out of it, held up and turned, and back the same way
    bolt = carried.path(sockets["carrier"], [(0, {}), (BRASS, {}), (BRASS + .09, dict(z=-92), "in"), (SEEN, dict(z=-92)), (SEEN + .07, {}, "in"),
                                             (RIP, {}), (RIP + .11, dict(z=-156), "in"), (RIP + .2, dict(y=44, z=-156), "out"),
                                             (SHOW - .08, (view(.16, .06, 330), (-.90, .36, -.24), (.12, .42, .90)), "out"), (SHOW + .28, (view(.14, .08, 325), (-.88, .40, -.26), (.06, .50, .86))),
                                             (SHOW + .50, (view(.14, .08, 320), (-.80, .44, -.42), (.30, .93, -.22))), (BACK - .06, (view(.12, .10, 320), (-.78, .46, -.44), (.34, .90, -.28))),
                                             (IN - .08, dict(y=46, z=-150), "out"), (IN, dict(z=-156), "in"), (HOME - .12, dict(z=-140)), (HOME, {}, "in"),
                                             (RACK, {}), (RACK + .1, dict(z=-92), "in"), (FREE_, dict(z=-92)), (FREE_ + .1, {}, "in"), (length, {})])
    # the round that was in the chamber comes back with the bolt, is thrown out spinning, and the next one is out of sight
    ridden = [(t, dict(z=(k["z"] if t >= BRASS else 0) - chamber)) for t, k in bolt if t <= BRASS + .09]
    at_port = dict(z=-92 - chamber)
    fly = carried.path((0, 200.8, 88), [(0, dict(z=-chamber)), (BRASS + .09, at_port), (BRASS + .2, (view(.10, .34, 270), (.2, .7, -.7), (.9, -.3, -.3)), "out"),
                                         (BRASS + .3, (view(.62, .52, 262), (.8, -.5, -.3), (.2, .2, .96))), (BRASS + .5, (view(1.5, -.2, 250), (-.3, -.9, .3), (.9, -.3, .1)), "in"), (BRASS + .52, dict(z=-chamber)), (length, dict(z=-chamber))])
    chambered = [(t, ridden[i][1] if i < len(ridden) else k) for i, (t, k) in enumerate(fly)]
    blind = [(0, {}), (CATCH + .04, {}), (CATCH + .05, dict(y=-4000)), (DOWN - .02, dict(y=-4000)), (DOWN - .01, dict(y=0)), (length, {})]

    off = lambda hold, part, *by: on(hold, part, off=by)
    claw = lambda hold, part, *by, **k: dict(hold=hold, on=part, off=by, fingers_like="claw", **k)
    hook = lambda hold, part, *by: dict(hold=hold, on=part, off=by, fingers_like="hook")
    HIT, QUICK = dict(ease="in"), dict(ease="out")
    FREED = dict(claw("safe", None, -16, 2, -52), angles={"thumb-metacarpal": (-14, 0, -6)})
    left_hand = [(0, "support"), (.05, "support"), (.13, claw("support", None, 10, -56, -4)), (.30, dict(OFFSCREEN)), (.86, dict(OFFSCREEN)), (1.16, dict(OFFSCREEN, at=(-330, -40, -300))),
                 (1.36, claw("charge", "bolt", -60, 60, -10)), (BRASS - .08, claw("charge", "bolt", -8, 22, -4)), (BRASS, on("charge", "bolt")), (SEEN - .04, on("charge", "bolt")), *let_go(SEEN, "charge", "bolt"),
                 (SEEN + .1, hook("charge", None, -46, 30, -60)), (CATCH - .16, claw("seat", "cover", 20, 28, -26)), (CATCH + .03, on("seat", "cover"), HIT), (CATCH + .09, on("seat", "cover")),
                 (CATCH + .17, claw("cover", "cover", 0, 34, -30)), (OFF - .02, on("cover", "cover")), (AWAY, on("cover", "cover")),
                 (AWAY + .18, dict(OFFSCREEN)), (SPRING - .18, claw("spring", "spring", 40, 36, -50)), (SPRING, on("spring", "spring")), (OUT + .22, on("spring", "spring")), (CARRIER - .1, on("spring", "spring")),
                 (CARRIER + .02, claw("carrier", "bolt", 30, 60, -20)), (RIP - .02, on("carrier", "bolt"), HIT), (HOME + .02, on("carrier", "bolt")),
                 (HOME + .12, claw("carrier", None, 30, 60, -40)), (HOME + .3, on("spring", "spring")),
                 (BACKSPRING - .14, on("spring", "spring")), (SEAT + .02, on("spring", "spring")),
                 (SEAT + .14, hook("spring", None, 30, 40, -60)), (SEAT + .32, on("cover", "cover")), (DOWN - .14, on("cover", "cover")),
                 (DOWN - .09, claw("seat", "cover", 10, 60, 0)), (DOWN, on("seat", "cover"), HIT), (DOWN + .07, on("seat", "cover")),
                 (DOWN + .17, claw("seat", "cover", 20, 64, 30)), (DOWN + .27, claw("support", None, 60, -10, -10)), (DOWN + .4, "support"), (length, "support")]
    right_hand = [(0, "grip"), (.10, "safe"), (RACK - .46, "safe"), (RACK - .36, FREED, dict(arc=(-40, 0, -10))), (RACK - .2, claw("bolt", "bolt", -50, 10, -50)), (RACK - .01, on("bolt", "bolt")), (FREE_ - .04, on("bolt", "bolt")), *let_go(FREE_, "bolt", "bolt"),
                  (FREE_ + .12, hook("bolt", None, -50, 20, -130)), (FREE_ + .34, FREED), (FREE_ + .46, "safe"), (END - .1, "safe"), (END + .1, "grip"), (length, "grip")]
    # the right elbow drops while its hand is at the handle, or the forearm would lie across what there is to see
    low = dict(x=50, y=-170, z=-40)
    elbow = [(0, {}), (RACK - .42, {}), (RACK - .05, low), (FREE_ + .08, low), (FREE_ + .55, dict(x=0, y=0, z=0)), (length, {})]
    high = [(0, {}), (1.2, {}), (BRASS - .1, over), (SEEN + .05, over), (CATCH - .2, dict(x=0, y=0, z=0)), (RIP - .1, {}), (SHOW - .2, dict(x=260, y=130, z=-20)), (BACK + .1, dict(x=260, y=130, z=-20)), (HOME + .2, dict(x=0, y=0)), (length, {})]  # the left one comes over the top, as in the reload, and from the right with the carrier
    events = [(.06, "hurry", 1), (1.16, "hurry", 1), (BRASS - .02, "grab", 1), (BRASS - .02, "slap", .6), (BRASS + .08, "bolt-back", 1), (SEEN + .07, "bolt-home", 1), (SEEN + .2, "hurry", .6), (CATCH - .3, "hurry", .7),
              (CATCH + .03, "catch", 1), (OFF, "cover-off", 1), (OFF, "grab", .6), (SPRING - .02, "grab", .8), (SPRING + .1, "spring-out", 1), (CARRIER - .1, "hurry", .8), (RIP - .02, "grab", 1), (RIP - .02, "slap", .6), (RIP + .1, "carrier-out", 1),
              (SHOW - .1, "hurry", .8), (BACK, "hurry", 1), (IN, "carrier-in", 1), (HOME, "bolt-home", .8), (BACKSPRING - .16, "grab", .8), (SEAT, "spring-in", 1), (COVER - .12, "grab", .8), (DOWN, "cover-on", 1), (DOWN, "slap", 1),
              (DOWN + .36, "grab", .8), (RACK - .02, "grab", 1), (RACK + .1, "bolt-back", 1), (FREE_ + .1, "bolt-home", 1), (FREE_ + .46, "grab", .8), (END - .2, "hurry", .8), (END, "shoulder", 1), (END + .3, "ready")]
    return dict(length=length, swings=5.2, hard=2.2, weapon=weapon, elbows=dict(left=high, right=elbow),
                about=dict(bolt="carrier", cover="cover", spring="spring", chambered=(0, 200.8, 88)),
                parts=dict(bolt=bolt, chambered=chambered, cover=cover, spring=spring, blind=blind),
                hands=dict(left=left_hand, right=right_hand), events=sorted(events, key=lambda e: e[0]))
