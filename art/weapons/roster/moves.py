"""What happens in each first-person clip, second by second. Read by clips.py.

VIEW: the resting pose, given as where the eye is in the weapon's own axes (mm) and where it looks
(yaw, pitch, roll), plus where the elbows are in view space. fov is vertical, in degrees.

A clip has a length and tracks of (time, key):
  weapon  shifts (x right, y up, z back, mm) and turns (yaw left, pitch up, roll left, degrees)
          around the pistol grip, in view space
  parts   the same for a moving part, in the weapon's space (+x left, +y up, +z to the muzzle)
  hands   a grip by name, or a grip on a moving part, or a free pose in view space. when: hold the
          part where it is at that second of the clip, instead of following it. still: stay where the
          grip is at that second, for a hand that waits for the weapon to come to it.
          A third entry shapes the way there: arc swings wide, loose opens the fingers mid-way, and keep
          names a bone that stays where it is while the hand turns round it.
          a part whose name begins with _ is no part of the weapon, only a place for a hand to go to
  empty   until when the old magazine is on show with nothing left in it
  elbows  shifts of an elbow in view space, for when an arm would cross the picture
  events  moments the game answers with sound, smoke, brass or an ammo count.

Clips of a gun: draw, fire, inspect, reload (a round is still in the chamber) and reload-empty (the
bolt has to be worked too). fire-last leaves the bolt or slide locked back, on guns that do that.
A gun loaded shell by shell has reload-start, reload for one shell, and reload-end. Its reload-empty is
for the first shell alone, which goes straight into the chamber. "ready" is when the player can act again. It has to fall where the
match rules put it, and clips.py checks that. The clips for running and sliding are in running.py.
"""
import copy
import math

import numpy as np
from scipy.spatial.transform import Rotation, Slerp

from roster import fast, show
from roster.holds import FREE
from roster.pendulum import Knife
from roster.show import aim, lean, thrown
from roster.keys import LOOSENED, OFFSCREEN, REST, VIEW, both, brisk, chambered, cocked, fetch, go_on, gripped, jump, let_go, near, on, runs, seen, settled
from roster.running import running


def follow(trigger):
    """The right hand while the trigger moves: the finger stays on it."""
    return [(t, "pull" if turn["pitch"] else "grip") for t, turn in trigger]


def held(rate):
    """A trigger that stays back until the next shot of a burst is due. rate: shots a minute."""
    return [(0, dict(pitch=13)), (60 / rate + .02, dict(pitch=13)), (60 / rate + .07, dict(pitch=0))]


def fire(parts, about, length=.26, eject=.034):
    """A shot: only what the weapon itself does. How it jumps in the hands is in recoil.py."""
    return dict(length=length, parts=parts, about=about, hands=dict(left=[(0, "support")], right=follow(parts["trigger"])), events=[(0, "shot"), *([(eject, "eject")] if eject else [])])


def raised(ready):
    """Weapon track of a draw: up from below the frame, on target when ready, then it settles."""
    k = ready / .55
    return [(0, dict(x=50, y=-180, z=44, yaw=-8, pitch=-30, roll=26)), (.22 * k, dict(x=14, y=-46, z=14, yaw=5, pitch=-6, roll=13)), (.42 * k, dict(x=-6, y=12, z=-6, yaw=2, pitch=4, roll=-5)),
            (.64 * k, dict(x=1, y=-4, z=5, yaw=-.4, pitch=-1, roll=1.6)), (.95 * k, REST)]


def draw(ready):
    weapon = raised(ready)
    length = math.ceil(weapon[-1][0] * 60) / 60
    return dict(
        length=length, weapon=weapon,
        hands=dict(left=[(0, dict(OFFSCREEN)), (.36 * ready, dict(OFFSCREEN)), (ready, "support", dict(arc=(-69, 11, 0), loose=.8)), (length, "support")],
                   right=[(0, "safe"), (.6 * ready, "safe"), (ready, "grip"), (length, "grip")]),
        events=[(ready, "grab"), (ready, "ready")])


def inspect(far=-190, left=62, right=-150, drop=0, under=dict(x=90, y=-60, z=-420)):
    """Turn the weapon to show one side, then the other. far: how much further away it is held.
    under: where the left elbow goes so that arm stays behind the weapon."""
    return dict(
        length=5.0,
        weapon=[(0, {}), (.75, dict(x=left - 52, y=62 + drop, z=far, yaw=50, pitch=9, roll=12)), (1.1, dict(x=left - 40, y=66 + drop, z=far - 10, yaw=57, pitch=10, roll=16)), (2.0, dict(x=left - 32, y=72 + drop, z=far - 15, yaw=50, pitch=12, roll=28)),
                (2.75, dict(x=right, y=66 + drop, z=far, yaw=-40, pitch=8, roll=-14)), (3.1, dict(x=right - 8, y=70 + drop, z=far - 10, yaw=-52, pitch=9, roll=-16)), (4.0, dict(x=right - 10, y=74 + drop, z=far - 5, yaw=-46, pitch=13, roll=-24)),
                (4.7, dict(x=3, y=-6, z=4, yaw=1, pitch=-1.4, roll=-2)), (5.0, REST)],
        elbows=dict(left=[(0, {}), (2.0, {}), (2.75, under), (4.0, under), (4.7, dict(x=0, y=0, z=0)), (5.0, REST)]),
        hands=dict(left=[(0, "support")], right=[(0, "grip"), (.25, "safe"), (4.6, "safe"), (4.85, "grip"), (5.0, "grip")]),
        events=[(4.7, "ready")])


def ak47():
    """The magazine swings out on its front lip and is thrown clear, and the new one goes back in the same way. Then
    the rifle rolls onto its left side, so that the bolt handle looks up. The left hand comes over the top cover, hooks
    the handle, tears it all the way back and lets the bolt run home by itself."""
    M, HOLD = "magazine", on("strip", "magazine")
    LEVEL, BELT = dict(pitch=-47), lambda *at: seen("ak-47", dict(yaw=18, pitch=28, roll=-50), *at)
    wide = dict(x=-160, y=60, z=-60)  # the elbow, so that the arm comes in from the side
    side, over = cocked("ak-47")
    lean = lambda **k: {c: side[c] + k.get(c, 0) for c in side}
    # The rifle comes back into the shoulder's hollow with the magazine turned towards the hand.
    weapon = [(0, {}), (.12, dict(x=6, y=10, z=-26, yaw=4, pitch=5, roll=-14)), (.30, dict(x=-4, y=26, z=-140, yaw=18, pitch=25, roll=-47)), (.38, dict(y=30, pitch=27, roll=-50)), (.50, dict(x=-10, y=22, z=-146, yaw=20, pitch=23, roll=-45)),
              (.72, dict(x=-2, y=32, z=-142, yaw=18, pitch=28, roll=-49)), (1.06, dict(x=2, y=28, z=-138, yaw=17, pitch=29, roll=-52)), (1.32, dict(x=-6, y=24, z=-146, yaw=20, pitch=26, roll=-48)), (1.44, dict(x=-12, y=26, z=-150, yaw=21, pitch=24, roll=-46)),
              (1.58, dict(x=-4, y=34, z=-140, yaw=18, pitch=28, roll=-50)), (1.70, dict(x=-10, y=30, z=-138, yaw=18, pitch=24, roll=-34)),
              (1.98, lean(roll=-4)), (2.08, lean(z=-8, roll=1)), (2.21, lean(x=4, y=-8, z=26, pitch=3, roll=5)), (2.30, lean(z=-10, pitch=-3, roll=-3)), (2.40, lean(z=2, roll=-8)),
              (2.76, dict(x=5, y=-8, z=-6, yaw=-1.2, pitch=-1.8, roll=-3)), (2.90, dict(x=-1, y=2, z=5, yaw=.3, pitch=.5, roll=.8)), (3.15, REST)]
    new = [(.92, dict(BELT(-150, -330, 60), pitch=-30, roll=-10)), (1.17, dict(BELT(-90, -120, 10), pitch=-52, roll=-8)), (1.34, dict(pitch=-49, x=3, y=-7, z=1, roll=0)), (1.40, dict(LEVEL, x=0, y=0, z=0)), (1.48, dict(pitch=-30)), (1.58, dict(pitch=0))]
    bolt = [(0, {}), (2.09, {}), (2.21, dict(z=-92)), *runs(2.225, dict(z=-92))]
    reload = dict(
        length=3.15, about=dict(magazine=(0, 172, 2)), swings=4.6,
        parts=dict(magazine=[(0, {}), (.34, {}), (.40, dict(pitch=-14)), (.48, LEVEL), (.52, dict(pitch=-50, x=2, y=-16, z=8)), (.56, dict(pitch=-55, x=14, y=-32, z=18)), *new], bolt=bolt,
                   release=[(0, {}), (.30, {}), (.34, dict(pitch=14)), (.44, dict(pitch=14)), (.50, dict(pitch=0)), (1.52, {}), (1.56, dict(pitch=12)), (1.59, dict(pitch=0))]),
        falls=dict(magazine=dict(at=.545, until=.90, middle=(0, 90, 20), thrown=(-420, 60, -420), spin=(60, 110, 240))), weapon=weapon,
        elbows=dict(left=[(0, {}), (.30, wide), (1.62, wide), (1.98, over), (2.30, over), (2.76, dict(x=0, y=0, z=0))]),
        hands=dict(left=[(0, "support"), (.04, "support"), (.12, near("support", None, 24, -44, -10)), (.23, near("strip", M, 46, -12, 0), dict(arc=(-20, 0, 0))), (.31, HOLD), (.545, HOLD), (.61, near("strip", M, 90, -10, 0, when=.545)), (.82, dict(OFFSCREEN, at=(-310, -300, -420))), *fetch(.92, "insert", M), (1.63, on("insert", M)),
                         (1.70, on("insert", M, off=(60, 10, 0), angles=LOOSENED)), (1.81, near("charge", None, 150, 20, 40)), (1.93, near("charge", None, -40, 10, 60)), (2.05, on("charge", "bolt")), *let_go(2.215, "charge", "bolt"),
                         (2.32, near("charge", None, -46, 30, -170)), (2.48, near("support", None, 150, 40, -60)), (2.64, near("support", None, 34, -64, 0)), (2.76, "support"), (3.15, "support")],
                   right=[(0, "grip"), (.14, "safe"), (2.74, "safe"), (2.92, "grip")]),
        events=[(.34, "magazine-release"), (.44, "magazine-out"), (.55, "magazine-drop"), (.90, "pouch", .5), (1.40, "magazine-hook"), (1.58, "magazine-in"), (2.21, "bolt-back"), (2.325, "bolt-home"), (2.76, "grab"), (2.82, "shoulder", .6), (2.90, "ready")])
    shot = fire(dict(bolt=[(0, {}), (.008, {}), (.040, dict(z=-96)), (.050, dict(z=-96)), (.088, dict(z=0))], trigger=held(600)), dict(trigger=(0, 172, -112)))
    round_in = chambered(reload, 1.63, [(1.70, dict(x=-7, y=30, z=-128, yaw=16, pitch=23, roll=-38)), (1.80, dict(x=-2, y=16, z=-70, yaw=7, pitch=11, roll=-19))],
                         [(1.66, on("insert", M, angles=LOOSENED)), (1.70, on("insert", M, off=(52, -4, 0), angles=LOOSENED)), (1.81, near("support", None, 38, -58, -10)), (1.94, "support")], 1.94)
    return {**both(round_in, reload, .90), **fast.ak47(), "fire": shot, "draw": draw(.50), "inspect": inspect(),
            "show": show.ak("ak-47", sockets=dict(grip=(0, 127.4, -173.4), cover=(0, 226.8, -85.5), spring=(0, 214.8, -201.8), carrier=(0, 220.8, -10.4)))}


def m4a1s(name="m4a1-s", middle=(0, 90, -95), pivot=(0, 146, -170)):
    """The magazine drops out by itself while the left hand is already at the belt. The new one goes in with the first
    finger along its front, gets a push and a tug. An empty rifle has its bolt locked back. The player first glances at the open
    port, and at the end the palm strikes the bolt catch from the other side and the bolt runs home."""
    M, OPEN = "magazine", dict(z=-88)
    # how the hand comes off a seated magazine: it stays in the shape it gripped with, it does not fan out
    leave = lambda *off: on("insert", M, off=off, angles=LOOSENED)
    unclench = lambda t: [(t, on("insert", M, angles=LOOSENED))]
    WORK = dict(yaw=16, pitch=26, roll=-46)
    BELT = lambda *at: seen(name, WORK, *at)
    wide = dict(x=-130, y=40, z=-40)
    change = dict(
        length=1.54, swings=5.0,
        weapon=[(0, {}), (.10, dict(x=4, y=8, z=-14, yaw=3, pitch=4, roll=-9)), (.24, dict(x=-28, y=54, z=-80, yaw=13, pitch=24, roll=-30)), (.32, dict(x=-24, y=64, z=-76, yaw=11, pitch=29, roll=-34)), (.52, dict(x=-31, y=55, z=-84, yaw=15, pitch=24, roll=-46)),
                (.84, dict(x=-30, y=58, z=-82, **WORK)), (1.19, dict(x=-36, y=53, z=-88, yaw=18, pitch=24, roll=-45)), (1.37, dict(x=-33, y=66, z=-80, yaw=15, pitch=27, roll=-42)), (1.48, dict(y=58, pitch=25, roll=-45))],
        parts=dict(magazine=[(0, {}), (.80, {}), (.82, dict(BELT(-190, -330, 50), pitch=-20, roll=-6)), (1.07, dict(BELT(-104, -112, 10), pitch=-10, roll=-4)), (1.24, dict(y=-74, z=-12, x=1, pitch=-2, roll=0)), (1.295, dict(y=-34, z=-5, x=0, pitch=0)), (1.36, dict(y=1.5, z=0)), (1.40, dict(y=0))],
                   catch=[(0, {}), (.20, {}), (.235, dict(x=2.4)), (.42, dict(x=2.4)), (.47, dict(x=0))]),
        falls=dict(magazine=dict(at=.24, until=.80, out=(0, -1, -.10), well=95, middle=middle, spin=(-120, 40, 90))),
        elbows=dict(left=[(0, {}), (.50, wide)]),
        hands=dict(left=[(0, "support"), (.04, "support"), (.12, near("support", None, 24, -44, -10)), (.42, dict(OFFSCREEN)), *fetch(.82, "insert", M), (1.54, on("insert", M))], right=[(0, "grip"), (.13, "safe")]),
        events=[(.235, "magazine-release"), (.33, "magazine-out", .5), (.33, "magazine-drop"), (.76, "pouch", .5), (1.24, "magazine-hook", .6), (1.36, "magazine-in"), (1.49, "magazine-tug")])
    round_in = chambered(change, 1.54, [(1.68, dict(x=-20, y=34, z=-58, yaw=9, pitch=16, roll=-26))], [*unclench(1.575), (1.62, leave(36, -22, 34)), (1.70, near("support", None, 34, -58, -6)), (1.82, "support")], 1.82)

    PORT = dict(x=-64, y=62, z=-66, yaw=-17, pitch=37, roll=52)  # the open port looks at the player
    lean = lambda **k: {c: PORT[c] + k.get(c, 0) for c in PORT}
    LATER, t = .28, 2.18
    late = jump(change, .01, .20, LATER)
    glance = dict(late, weapon=[(0, {}), (.20, lean(x=6, y=-8, roll=-4)), (.27, lean()), (.38, lean(x=-2, y=2, roll=1)), *late["weapon"][1:]], hands=dict(late["hands"], left=[(0, "support"), (.36, "support"), (.45, near("support", None, 24, -44, -10)), (.70, dict(OFFSCREEN)), *late["hands"]["left"][2:]]))
    empty = go_on(glance, 1.54 + LATER, 2.98,
                  [(t - .10, lean(x=4, y=-6, roll=-6)), (t - .005, lean(x=-5, y=2, roll=2)), (t + .05, lean(x=9, y=4, z=-5, yaw=3, roll=-4)), (t + .12, lean(x=3, y=-4, z=8, pitch=2, roll=1)), (t + .24, lean(x=8, y=-10, z=-2, pitch=-3, roll=-6)), *settled(2.56)[:2], (2.98, REST)],
                  [*unclench(1.855), (1.90, leave(36, -20, 32)), (t - .12, on("slap", None, off=(76, 6, -6))), (t, "slap", dict(ease="in")), (t + .10, "slap"), (t + .20, on("slap", None, off=(52, -28, 36))), (2.44, near("support", None, 34, -56, 0)), (2.56, "support"), (2.98, "support")],
                  [(2.30, wide), (2.54, dict(x=0, y=0, z=0))], [(2.54, "safe"), (2.70, "grip")], events=[(t, "bolt-release"), (t + .10, "bolt-home"), (2.56, "grab"), (2.62, "shoulder", .6), (2.70, "ready")])
    reloads = both(round_in, empty, .80 + LATER, bolt=[(0, OPEN), *runs(t, OPEN)], **{"bolt-catch": [(0, dict(x=1.4)), (t - .015, dict(x=1.4)), (t, dict(x=-1)), (t + .06, dict(x=0))]})
    trigger = held(600)
    shot, last = (fire(dict(bolt=[(0, {}), (.008, {}), (.038, OPEN), *home], trigger=trigger, **more), dict(trigger=pivot), length=.24)
                  for home, more in (([(.047, OPEN), (.082, dict(z=0))], {}), ([(.24, OPEN)], {"bolt-catch": [(0, {}), (.036, {}), (.050, dict(x=1.4))]})))
    last["events"].append((.05, "bolt-lock"))
    # The show inspection was made on the M4A1-S. The Radian opens the same way, with its own pins, grip and bore.
    pins = {"m4a1-s": dict(grip=(0, 91.1, -238.5), pin=(-13.4, 174.3, -231.5), pivot=(0, 173.4, -56.7)),
            "radian-model-1": dict(grip=(0, 84.2, -169.2), pin=(-13.4, 164.4, -162.0), pivot=(0, 164.4, 0.4), bore=185.4, drop=.2,
                                   riders=("assist", "cover", "charge", "bolt", "chambered"))}  # no carrying handle, can or front sight of its own
    shows = {"show": show.rifle(name, **pins[name])}
    return {**reloads, **fast.m4a1s(name, middle), "fire": shot, "fire-last": last, "draw": draw(.45), "inspect": inspect(far=-170), **shows}


def fire_modes():
    """The safety lever turned by the right thumb, between single shots, where it rests, and automatic."""
    AUTO, BACK = dict(pitch=-90), dict(pitch=0)

    def turn(from_, to, grips):
        return dict(length=.30, weapon=[(0, {}), (.08, dict(x=-52, y=44, z=-60, yaw=9, pitch=10, roll=-32)), (.20, dict(x=-52, y=44, z=-60, yaw=9, pitch=10, roll=-32)), (.30, REST)],
                    parts=dict(selector=[(0, from_), (.05, from_), (.12, to), (.30, to)]),
                    hands=dict(left=[(0, "support")], right=[(0, "grip"), (.05, grips[0]), (.12, grips[1]), (.19, grips[1]), (.30, "grip")]),
                    events=[(.12, "selector"), (.28, "ready")])

    return {"to-auto": turn(BACK, AUTO, ("lever", "lever-auto")), "to-single": turn(AUTO, BACK, ("lever-auto", "lever"))}


def mp5():
    """The handle first goes back and up into its notch, because a magazine does not go in well under a closed bolt. The
    thumb pushes the paddle behind the magazine as the hand pulls it and flings it away to the left. At the end the hand
    comes down on the handle from above, which sends the bolt home."""
    M, BACK, NOTCH = "magazine", dict(z=-84), dict(z=-86, roll=-34)
    WORK = dict(yaw=13, pitch=21, roll=-44)
    BELT = lambda *at: seen("mp5", WORK, *at)
    wide = dict(x=-130, y=40, z=-40)

    def swap(t, u):
        """The old magazine leaves at t, the new one touches the opening at u."""
        weapon = [(t - .08, dict(x=-62, y=80, z=-60, yaw=12, pitch=19, roll=-42)), (t, dict(y=85, pitch=21.5, roll=-46)), (t + .13, dict(x=-66, y=76, z=-64, yaw=14.5, pitch=18, roll=-41)), (t + .30, dict(x=-60, y=86, z=-58, yaw=12, pitch=22.5, roll=-46)),
                  (u - .34, dict(x=-62, y=82, z=-60, **WORK)), (u - .05, dict(x=-68, y=78, z=-65, yaw=15, pitch=19, roll=-43)), (u + .13, dict(x=-64, y=91, z=-58, yaw=13, pitch=22, roll=-40)), (u + .24, dict(y=83, pitch=20, roll=-42))]
        parts = dict(release=[(0, {}), (t - .05, {}), (t, dict(pitch=-10)), (t + .13, dict(pitch=-10)), (t + .18, dict(pitch=0))],
                     magazine=[(0, {}), (t + .01, {}), (t + .13, dict(y=-70, z=-8, pitch=3)), (t + .21, dict(BELT(-84, -76, 4), pitch=-4)), (t + .48, dict(BELT(-190, -340, 50), pitch=-20, roll=-6)),
                               (u - .40, dict(BELT(-190, -340, 50), pitch=-20, roll=-6)), (u - .17, dict(BELT(-100, -112, 10), pitch=-9, roll=-4)), (u, dict(y=-72, z=-9, x=1, pitch=3, roll=0)), (u + .055, dict(y=-34, z=-3, x=0, pitch=1)), (u + .12, dict(y=1.5, z=0, pitch=0)), (u + .16, dict(y=0))])
        kept = [(t + .20, on(M, M)), (t + .42, dict(OFFSCREEN, at=(-250, -390, -430)), dict(arc=(-150, 60, 0), loose=.95))]
        left = [(t - .05, on(M, M), dict(arc=(-52, -30, 13), loose=.7)), *kept, *fetch(u - .40, "insert", M), (u + .29, on("insert", M)), (u + .33, on("insert", M, angles=LOOSENED))]
        return weapon, parts, left, [(t, "magazine-release"), (t + .12, "magazine-out"), (u - .46, "pouch", .5), (u, "magazine-hook", .6), (u + .12, "magazine-in"), (u + .24, "magazine-tug")]

    about = dict(charge=(0, 252.3, 212), release=(0, 146.6, 64.8), magazine=(0, 156, 95))
    weapon, parts, left, events = swap(.96, 1.86)
    reload = dict(
        length=3.40, about=about, swings=5.4,
        weapon=[(0, {}), (.12, dict(x=-10, y=8, z=-16, yaw=-1, pitch=3, roll=3)), (.30, dict(x=-34, y=20, z=-42, yaw=-5, pitch=7, roll=5)), (.44, dict(x=-37, y=12, z=-18, yaw=-3, pitch=9.5, roll=9)), (.52, dict(x=-36, y=20, z=-26, yaw=-4, pitch=8, roll=1)), (.64, dict(x=-42, y=34, z=-38, yaw=0, pitch=11, roll=-12)), *weapon,
                (2.36, dict(x=-36, y=34, z=-42, yaw=-2, pitch=10, roll=-8)), (2.47, dict(x=-34, y=30, z=-38, yaw=-3, pitch=9, roll=-3)), (2.54, dict(x=-31, y=8, z=-34, yaw=-3.5, pitch=2, roll=2)), (2.68, dict(x=-24, y=24, z=-24, yaw=-2, pitch=6, roll=-4)),
                (2.94, dict(x=4, y=-7, z=-4, yaw=1, pitch=-1.6, roll=-2.4)), (3.09, dict(x=-1, y=1.8, z=4, yaw=-.2, pitch=.4, roll=.7)), (3.40, REST)],
        parts=dict(parts, charge=[(0, {}), (.31, {}), (.44, BACK), (.52, NOTCH), (2.50, NOTCH), *runs(2.525, BACK)],
                   bolt=[(0, {}), (.32, {}), (.44, BACK), *runs(2.525, BACK)]),
        falls=dict(magazine=dict(at=1.155, until=1.44, middle=(0, 85, 115), thrown=(-1700, 250, -250), spin=(80, 150, 560))),
        elbows=dict(left=[(0, {}), (.60, {}), (.86, wide), (2.10, wide), (2.40, dict(x=-110, y=-40, z=-30)), (2.60, dict(x=-110, y=-10, z=-30)), (2.94, dict(x=0, y=0, z=0))]),
        hands=dict(left=[(0, "support"), (.03, "support"), (.10, near("support", None, 30, -40, 0)), (.21, near("charge", None, 56, -14, 6)), (.29, on("charge", "charge"), dict(ease="out", grip="out")), *let_go(.53, "charge", "charge"), (.63, near("charge", "charge", 56, 42, 0, when=.53), dict(grip="in")), *left,
                         (2.42, on("slap", None, off=(30, 64, -66), turn=(0, 0, 0)), dict(arc=(-77, 32, 36), loose=.6)), (2.525, on("slap", None, off=(4, -6, -78), turn=(0, 0, 0))), (2.60, on("slap", None, off=(72, -34, -60), turn=(0, 0, 0)), dict(arc=(3, 17, 0), loose=.4)), (2.75, on("support", None, off=(73, -56, -30), fingers_like="open"), dict(arc=(-22, 18, -29), loose=.9)),
                         (2.94, "support", dict(arc=(-20, -20, 0), loose=.35)), (3.40, "support")],
                   right=[(0, "grip"), (.16, "safe"), (2.90, "safe"), (3.10, "grip")]),
        events=[(.44, "bolt-back"), (.52, "bolt-lock"), *events[:2], (1.16, "magazine-drop"), *events[2:], (2.525, "bolt-slap"), (2.625, "bolt-home"), (2.94, "grab"), (3.00, "shoulder", .5), (3.10, "ready")])
    shot = fire(dict(bolt=[(0, {}), (.008, {}), (.030, dict(z=-80)), (.036, dict(z=-80)), (.062, dict(z=0))], trigger=held(780)), dict(trigger=(0, 141, 2)), length=.20, eject=.028)
    # a round is in the chamber: straight to the magazine
    weapon, parts, left, events = swap(.42, 1.32)
    fall = dict(reload["falls"]["magazine"], at=.615, until=.90)
    round_in = chambered(
        dict(reload, weapon=[(0, {}), (.14, dict(x=-24, y=32, z=-34, yaw=4, pitch=9, roll=-16)), *weapon], parts=parts, falls=dict(magazine=fall), elbows=dict(left=[(0, {}), (.32, wide)]),
             hands=dict(left=[(0, "support"), (.03, "support"), (.12, near("support", None, 34, -44, -16)), (.26, near(M, M, 50, -8, 0)), *left], right=[(0, "grip"), (.16, "safe")]), events=[*events[:2], (.62, "magazine-drop"), *events[2:]]),
        1.61, [(1.70, dict(x=-54, y=66, z=-52, yaw=10, pitch=18, roll=-32)), (1.84, dict(x=-22, y=26, z=-28, yaw=4, pitch=9, roll=-13))],
        [(1.68, on("insert", M, off=(44, 4, 0), angles=LOOSENED)), (1.84, near("support", None, 38, -54, -16)), (1.97, "support")], 1.97)
    return {**both(round_in, reload, 1.44), **fast.mp5(), "fire": shot, "draw": draw(.35), "inspect": inspect(far=-150, left=72, right=-130),
            "show": show.mp5("mp5", sockets=dict(grip=(0, 105.9, -56.4), magazine=(0, 156.8, 95.8), carrier=(0, 229.7, 17.7), stock=(0, 189.8, -107.3)))}


def r870():
    """Shells go in one at a time from below, each pushed home with the thumb. An empty gun gets its first one through the
    open port on its side, so that it can fire at once, and only then the tube is filled."""
    PUMP = on("support", "pump")
    HELD, IN = on("load", "shell"), lambda y, z: on("load", None, off=(2, y, z), turn=(0, 0, 0))

    def rack(t):
        """Pump back and forward, starting at t. Returns the pump, bolt, lifter and weapon keys."""
        slide, bolt = ([(t, {}), (t + .13, back), (t + .16, back), (t + .29, dict(y=0, z=0))] for back in (dict(z=-86), dict(y=-9, z=-50)))
        lift = [(t + .05, {}), (t + .16, dict(pitch=-9)), (t + .27, dict(pitch=0))]
        body = [(t + .02, dict(z=2, pitch=.6)), (t + .13, dict(x=8, y=-4, z=14, pitch=2.6, yaw=-1.6, roll=5)), (t + .20, dict(x=5, y=2, z=6, pitch=2, roll=4)), (t + .30, dict(x=-3, y=3, z=-12, pitch=-1.2, yaw=.8, roll=-2))]
        return slide, bolt, lift, body

    slide, bolt, lift, body = rack(.24)
    trigger = [(0, dict(pitch=13)), (.12, dict(pitch=13)), (.18, dict(pitch=0))]
    shot = dict(
        length=.88,
        weapon=[(0, {}), (.22, {}), *body, (.72, dict(x=1, y=-1.5, z=2, pitch=.3, yaw=0, roll=.6)), (.88, REST)],
        parts=dict(pump=slide, bolt=bolt, lifter=lift, trigger=trigger), about=dict(trigger=(0, 118, -147), lifter=(0, 122, -92)),
        hands=dict(left=[(0, PUMP), (.88, PUMP)], right=follow(trigger)), events=[(0, "shot"), (.24, "pump-back"), (.35, "eject"), (.53, "pump-home"), (.72, "ready")])

    # Between shells the gun stays tipped over, with the next shell in the hand below the picture.
    TILT = dict(x=-60, y=66, z=-62, yaw=17, pitch=21, roll=-54)
    LIFTED, HOME = dict(pitch=-14), dict(x=0, y=0, z=0, pitch=0, roll=0)
    # Where the hand gets the next shell. The shell itself goes there and back between two clips, never within one, or
    # it would be seen flying.
    FETCH, about = on("load", "_belt"), dict(lifter=(0, 122, -92), _belt=(0, 129.2, 56.8))

    def shells(TILT, comes=(-46, -74, -34), wide=dict(x=-120, y=30, z=-40)):
        """The clips for the shells that go into the tube, with the gun held like this: before them, one of them, after them.
        comes: from where the hand comes to the opening, as the player sees it. wide: how far the elbow is held out."""
        AWAY = dict(seen("remington-870", TILT, -120, -330, 60), pitch=-16, roll=-8)
        lean = lambda **k: {c: TILT[c] + k.get(c, 0) for c in TILT}
        start = dict(
            length=.35, about=about, swings=5, weapon=[(0, {}), (.12, dict(x=2, y=10, z=-14, yaw=3, pitch=5, roll=-14)), (.29, lean(y=4, pitch=1.5, roll=-3)), (.35, TILT)],
            parts=dict(_belt=[(0, AWAY)], shell=[(0, {})], lifter=[(0, {}), (.2, {}), (.3, LIFTED)]), elbows=dict(left=[(0, {}), (.35, wide)]),
            hands=dict(left=[(0, PUMP), (.02, PUMP), (.35, FETCH, dict(arc=(-33, -59, 3), loose=.6))], right=[(0, "grip"), (.2, "safe")]), events=[(.33, "pouch", .6)])
        one = dict(
            length=.55, about=about, weapon=[(0, TILT), (.17, lean(y=-1, pitch=-.5, roll=-1)), (.26, lean(x=1, y=3, z=-1, pitch=1, roll=2)), (.37, lean(x=-1, y=7, z=-7, yaw=.6, pitch=2.6, roll=2)), (.45, lean(x=-1, y=1, pitch=.5, roll=-1)), (.55, TILT)],
            parts=dict(shell=[(0, AWAY), (.13, dict(seen("remington-870", TILT, *comes), pitch=-14)), (.21, dict(x=3, y=-32, z=-108, pitch=-11)), (.26, dict(x=0, y=-18, z=-94, pitch=-8)), (.335, dict(x=0, y=-2, z=-58, pitch=0)), (.385, HOME)], _belt=[(0, AWAY)], lifter=[(0, LIFTED)]),
            elbows=dict(left=[(0, wide)]),
            hands=dict(left=[(0, HELD), (.20, HELD), (.28, on("load", "shell", off=(0, -4, 0))), (.31, on("load", "shell", off=(0, -10, -4))),  # the thumb follows the shell in
                             (.345, IN(-30, -52), dict(arc=(-10, 4, 7), loose=.4)), (.395, IN(-36, -44), dict(loose=.4)), (.55, FETCH, dict(arc=(-24, 0, 0), loose=.5))], right=[(0, "safe")]),
            events=[(.24, "shell-port"), (.37, "shell-in"), (.55, "ready")])
        done = dict(
            length=.65, about=about, swings=5, weapon=[(0, TILT), (.34, dict(x=4, y=-7, z=-4, yaw=-1, pitch=-1.6, roll=-3)), (.48, dict(x=-1, y=1.8, z=4, yaw=.2, pitch=.4, roll=.7)), (.65, REST)],
            parts=dict(_belt=[(0, AWAY)], shell=[(0, HOME)], lifter=[(0, LIFTED), (.12, dict(pitch=0))]), elbows=dict(left=[(0, wide), (.34, dict(x=0, y=0, z=0))]),
            hands=dict(left=[(0, FETCH), (.34, PUMP, dict(arc=(-40, -30, 0), loose=.6)), (.65, PUMP)], right=[(0, "safe"), (.14, "safe"), (.36, "grip"), (.65, "grip")]), events=[(.34, "grab"), (.40, "shoulder", .6)])
        return start, one, done

    # Empty: the pump comes back and stays there, and the gun leans over to the left, so that its open side looks up. The
    # hand reaches under it with a shell lying on the fingers, rolls it in, slides forward and closes the pump.
    PORT, BACK, DOWN = dict(x=-96, y=62, z=-112, yaw=0, pitch=28, roll=33), dict(z=-86), dict(y=-9, z=-50)
    BESIDE, IN_PORT = dict(x=-27, y=29.4, z=-88, pitch=0, roll=0), dict(x=0, y=29.4, z=-88, pitch=0, roll=0)
    BELT = dict(seen("remington-870", PORT, -150, -340, 60), pitch=-10, roll=10)
    LAID, ROLLED = on("cradle", "shell"), lambda x, y, z: on("support", None, off=(x, y, z - 188), turn=(0, 0, 0))
    first = dict(
        length=1.50, about=about, swings=5,
        weapon=[(0, {}), (.08, dict(x=-4, y=4, z=-10, yaw=1, pitch=2, roll=5)), (.18, dict(x=-18, y=12, z=-4, yaw=1, pitch=6.5, roll=12)), (.28, dict(x=-46, y=32, z=-50, yaw=1, pitch=14, roll=20)), (.43, dict(PORT, y=66, pitch=30, roll=36)), (.60, PORT), (.76, dict(y=66, pitch=29.5, roll=31)), (.83, dict(y=59, pitch=27, roll=35)), (.90, dict(y=60, pitch=27, roll=32)),
                (.99, dict(x=-70, y=46, z=-78, yaw=1, pitch=19, roll=24)), (1.08, dict(x=-44, y=32, z=-66, yaw=1, pitch=10, roll=15)), (1.27, dict(x=4, y=-6, z=-3, yaw=-1, pitch=-1.4, roll=2)), (1.37, dict(x=-1, y=1.6, z=3, yaw=.2, pitch=.4, roll=-.6)), (1.50, REST)],
        parts=dict(shell=[(0, {}), (.03, {}), (.06, dict(y=-30, z=-420)), (.09, BELT), (.50, BELT),  # back through the stock, so that nobody sees it go
                           (.66, dict(x=-34, y=-70, z=-96, pitch=-6, roll=4)), (.75, dict(BESIDE, x=-30, y=26)), (.78, BESIDE), (.83, IN_PORT), (1.00, IN_PORT), (1.075, dict(IN_PORT, z=-20)), (1.25, dict(IN_PORT, z=-20)), (1.26, HOME)],
                   pump=[(0, {}), (.07, {}), (.17, BACK), (.99, BACK), (1.08, dict(z=0))], bolt=[(0, {}), (.07, {}), (.17, DOWN), (.99, DOWN), (1.08, dict(y=0, z=0))]),
        hands=dict(left=[(0, PUMP), (.20, PUMP), (.50, LAID, dict(arc=(-90, -50, 10), loose=.7)), (.78, LAID), (.84, ROLLED(10, 0, 0), dict(loose=.2)), (.89, ROLLED(2, -12, 20), dict(loose=.3)), (.985, PUMP), (1.50, PUMP)],
                   right=[(0, "grip"), (.14, "safe"), (1.00, "safe"), (1.10, "grip")]),
        events=[(.17, "pump-back"), (.46, "pouch", .6), (.82, "shell-chamber"), (1.08, "pump-home"), (1.10, "ready"), (1.22, "shoulder", .5)])
    start, one, done = shells(TILT)
    return {"reload-start": start, "reload": one, "reload-end": done, "reload-empty": first, **fast.r870(shells, first), "fire": shot, "draw": draw(.50), "inspect": inspect(far=-170, left=66, right=-140),
            "show": show.r870("remington-870", sockets=dict(grip=(0, 124.4, -194.1), shell=(0, 129.2, 56.8), barrel=(0, 158.8, 354.6), cap=(0, 129.2, 293.9), pump=(0, 130.8, 192.2)))}


def deagle():
    """The right thumb lets the magazine drop while the left hand is already at the belt. The new one goes in with the
    first finger along its front and the palm behind it. When empty the slide is locked back. The left hand closes round
    the grip again, its thumb presses the slide catch, and the slide runs home."""
    M, OPEN = "magazine", dict(z=-50)
    WORK = dict(yaw=13, pitch=27, roll=-30)
    BELT = lambda *at: seen("desert-eagle", WORK, *at)
    wide = dict(x=-110, y=40, z=-40)
    weapon = [(0, {}), (.10, dict(x=-6, y=14, z=6, yaw=3, pitch=6, roll=-7)), (.22, dict(x=-30, y=80, z=-6, yaw=10, pitch=22, roll=-24)), (.31, dict(x=-32, y=92, z=-10, yaw=12, pitch=29, roll=-28)), (.44, dict(x=-37, y=86, z=-14, yaw=13, pitch=26, roll=-32)), (.62, dict(x=-36, y=89, z=-12, **WORK)),
              (.90, dict(x=-40, y=84, z=-15, yaw=14, pitch=25, roll=-29)), (1.05, dict(x=-37, y=102, z=-10, yaw=13, pitch=30, roll=-26)), (1.15, dict(y=92, pitch=27, roll=-28))]
    magazine = [(.60, dict(BELT(-150, -320, 60), pitch=-24, roll=-10)), (.80, dict(BELT(-52, -130, 24), pitch=-12, roll=-5)), (.94, dict(x=1, y=-78, z=-20.4, pitch=-2, roll=0)), (.99, dict(x=0, y=-46, z=-12, pitch=0)), (1.05, dict(y=1, z=0)), (1.09, dict(y=0))]
    parts = dict(magazine=[(0, {}), (.55, {}), *magazine], release=[(0, {}), (.16, {}), (.20, dict(x=-1.6)), (.34, dict(x=-1.6)), (.38, dict(x=0))])
    drop = dict(magazine=dict(at=.20, until=.55, out=(0, -1, -.26), well=88, middle=(0, 62, -71), spin=(-90, 30, 60)))
    left = [(0, "support"), (.06, "support"), (.34, dict(OFFSCREEN), dict(arc=(-60, 0, 10), loose=.7)), *fetch(.60, M, M), (1.13, on(M, M))]
    events = [(.20, "magazine-release"), (.29, "magazine-out", .5), (.29, "magazine-drop"), (.56, "pouch", .4), (.94, "magazine-hook", .5), (1.05, "magazine-in")]
    about = dict(hammer=(0, 110, -104), safety=(0, 0, 0))
    change = dict(length=1.13, about=about, falls=drop, swings=6, parts=parts, weapon=[*weapon], elbows=dict(left=[(0, {}), (.36, wide), (1.13, wide)]), hands=dict(left=left, right=[(0, "grip"), (.14, "safe")]), events=events)
    round_in = chambered(change, 1.15, [(1.27, dict(x=-24, y=52, z=-14, yaw=8, pitch=16, roll=-16))], [(1.19, near(M, M, 14, -36, -6)), (1.42, "support", dict(arc=(-50, -20, 10), loose=.8))], 1.42)
    t = 1.72
    held = dict(x=-36, y=52, z=-18, yaw=10, pitch=15, roll=-17)
    lean = lambda **k: {c: held[c] + k.get(c, 0) for c in held}
    empty = go_on(change, 1.15, 2.55, [(1.30, dict(x=-40, y=74, z=-18, yaw=12, pitch=21, roll=-20)), (1.55, lean(y=2, roll=2)), (t, lean()), (t + .10, lean(y=-1, z=-1)), (t + .15, lean(x=2, y=-4, z=8, pitch=-4, roll=3)), (t + .26, lean(x=5, y=-5, z=2, yaw=-2, pitch=-1, roll=5)), *settled(2.08)[:2], (2.55, REST)],
                  [(1.19, near(M, M, 14, -36, -6)), (1.54, on("catch", None, off=(6, 8, -2)), dict(arc=(-50, -20, 10), loose=.8)), (t, "catch"), (t + .14, "catch"), (2.02, "support"), (2.55, "support")], [(1.52, dict(x=0, y=0, z=0))], [(2.02, "safe"), (2.22, "grip")],
                  events=[(1.54, "grab"), (t, "slide-release"), (t + .10, "slide-home"), (2.10, "shoulder", .5), (2.25, "ready")])
    home = [(0, OPEN), *runs(t, OPEN)]
    trigger, turns = [(0, dict(pitch=13)), (.07, dict(pitch=13)), (.12, dict(pitch=0))], dict(about, trigger=(0, 104, -26))

    def shot(slide, hammer, more=()):
        clip = fire(dict(slide=slide, safety=slide, hammer=[(0, {}), (.012, {}), (.040, dict(pitch=34)), *hammer], trigger=trigger), turns, length=.38, eject=.046)
        clip["events"] += more
        return clip

    back = [(0, {}), (.010, {}), (.050, dict(z=-54))]
    once = shot([*back, (.066, dict(z=-54)), (.115, dict(z=0))], [(.09, dict(pitch=34)), (.13, dict(pitch=0))])
    last = shot([*back, (.075, OPEN)], [], [(.075, "slide-lock")])
    look = inspect(far=-70, left=40, right=-86, drop=-14)
    look["hands"]["left"] = [(0, "support"), (.05, "support"), (.55, dict(OFFSCREEN), dict(arc=(-30, -20, 0), loose=.5)), (4.1, dict(OFFSCREEN)), (4.72, "support", dict(arc=(-40, 0, 0), loose=.8)), (5.0, "support")]
    return {**both(round_in, empty, .55, slide=home, safety=home, hammer=[(0, dict(pitch=34))]), **fast.deagle(), "fire": once, "fire-last": last, "draw": draw(.28), "inspect": look,
            "show": show.deagle("desert-eagle", sockets=dict(grip=(0, 65.6, -82.0), barrel=(0, 138.1, 40.2), slide=(0, 142.6, -66.6), magazine=(0, 9.7, -78.5),
                                                              eject=(-10, 151.3, -31.8), lever=(-15.9, 110.5, 5.2), pin=(15.9, 110.5, 5.2)))}


def glock():
    """The same handling as the Desert Eagle, which is how a Glock is really reloaded too, fitted to this pistol: a shorter
    slide that takes the selector lever with it, a barrel that drops at its back as it unlocks, no hammer, a slide stop
    that stands up while the slide is held open, and a magazine that leans 22 degrees."""
    TRAVEL, LEAN, MIDDLE, BORE = .72, .40, (0, 63, -52), (0, 135, 96)
    clips = {}
    # it has fast reloads of its own, three of them. A look inside goes by its own parts, so the Desert Eagle's is left out
    source = {**{name: clip for name, clip in deagle().items() if name != "show"}, **fast.glock()}
    for name, clip in source.items():
        clip = gripped(copy.deepcopy(clip))
        parts = clip.get("parts", {})
        parts.pop("hammer", None)
        parts.pop("safety", None)
        if "about" in clip:
            clip["about"] = {k: v for k, v in clip["about"].items() if k not in ("hammer", "safety")}
            if "trigger" in clip["about"]:
                clip["about"]["trigger"] = (0, 106, -13)
        if "magazine" in parts:
            parts["magazine"] = [(t, dict(d, z=round(d["y"] * LEAN, 1)) if abs(d.get("x", 1)) <= 1 and d.get("y", 0) < 0 else d, *more) for t, d, *more in parts["magazine"]]
        if "magazine" in clip.get("falls", {}):
            clip["falls"]["magazine"] = dict(clip["falls"]["magazine"], out=(0, -1, -LEAN), well=96, middle=MIDDLE)
        if "slide" in parts:
            slide = [(t, {k: round(v * TRAVEL, 1) for k, v in d.items()}) for t, d, *_ in parts["slide"]]
            parts["slide"] = slide  # the selector lever rides on it
            clip["rides"] = dict(slide=["spring"])  # its front end does. Its rod stays with the barrel
            barrel = []
            for (t, d), (u, e) in zip(slide, [*slide[1:], slide[-1]]):
                a, b = d.get("z", 0), e.get("z", 0)
                barrel.append((t, a))
                barrel += sorted((t + (u - t) * (z - a) / (b - a), z) for z in (-3, -6) if min(a, b) < z < max(a, b))
            parts["barrel"] = [(t, dict(z=max(z, -3), pitch=round(-2.4 * min(1, -z / 6), 2))) for t, z in barrel]
            clip["about"] = dict(clip.get("about", {}), barrel=BORE)
            held, let_go = dict(y=1.6), [t for t, what, *_ in clip.get("events", []) if what in ("slide-release", "slide-back")]
            if slide[0][1].get("z", 0) < -30 and let_go:
                parts["slide-stop"] = [(0, held), (let_go[0], held), (let_go[0] + .03, dict(y=0))]
            elif name == "fire-last":
                parts["slide-stop"] = [(0, {}), (.055, {}), (.075, held)]
        clips[name] = clip

    # Full auto. Down is auto: the right thumb turns the lever on the back of the slide while the pistol rolls to show it.
    AUTO, shown = dict(pitch=70), dict(x=-14, y=22, z=8, yaw=8, pitch=6, roll=-34)
    for name, turned, begins, ends, thumb in (("to-auto", AUTO, {}, AUTO, ("lever", "lever-down")), ("to-single", {}, AUTO, {}, ("lever-down", "lever"))):
        clips[name] = dict(length=.30, weapon=[(0, {}), (.075, shown), (.215, shown), (.30, REST)], about={}, parts=dict(selector=[(0, begins), (.105, begins), (.135, ends)]),
                           hands=dict(left=[(0, "support"), (.30, "support")], right=[(0, "grip"), (.075, thumb[0]), (.105, thumb[0]), (.135, thumb[1]), (.145, thumb[1]), (.215, "grip"), (.30, "grip")]),
                           events=[(.12, "selector"), (.30, "ready")])
    # At 1,200 a minute a shot has a twentieth of a second: the same shot, much quicker, with the trigger held back.
    held = [(0, dict(pitch=13))]
    once, k = clips["fire"], .38
    quick = {name: [(round(key[0] * k, 4), *key[1:]) for key in rows] for name, rows in once["parts"].items()}
    clips["fire-auto"] = dict(once, length=round(once["length"] * k, 4), parts=dict(quick, trigger=held), hands=dict(left=[(0, "support")], right=follow(held)),
                              events=[(round(e[0] * k, 4), *e[1:]) for e in once["events"]])
    clips["show"] = show.glock("glock-18", sockets=dict(grip=(0, 75.8, -63.7), slide=(0, 142.8, -63.7), magazine=(0, 19.5, -69.3), eject=(-12.0, 141.5, 3.0),
                                                        takedown=(0, 119.9, 22.5)))
    return clips


def karambit():
    """The knife whirls round the index finger on its ring; the other fingers open to let it pass."""
    AWAY = [(0, dict(OFFSCREEN))]
    HOOKED = dict(keep="index-finger-phalanx-intermediate", loose=.9)  # the ring stays on this bone
    # The blade is up and can cut at .25. The whirl plays on after that unless a swing cuts it short.
    draw_ = dict(
        length=.92, spin=dict(about="ring", turns=[(0, dict(pitch=-760)), (.08, dict(pitch=-720)), (.58, dict(pitch=0)), (.92, dict(pitch=0))]),
        weapon=[(0, dict(x=70, y=-300, z=40, yaw=-20, pitch=-30, roll=-30)), (.21, dict(x=-6, y=20, z=-20, yaw=6, pitch=10, roll=10)), (.52, dict(x=-10, y=20, z=-14, yaw=8, pitch=7, roll=12)), (.68, dict(x=2, y=-8, z=6, yaw=-3, pitch=-3, roll=-5)), (.92, REST)],
        hands=dict(left=AWAY, right=[(0, "open"), (.48, "open"), (.64, "grip", HOOKED), (.92, "grip")]), events=[(.08, "whirl"), (.25, "ready"), (.64, "catch")])
    slash = dict(
        length=.48,
        weapon=[(0, {}), (.04, dict(x=46, y=34, z=8, yaw=-22, pitch=8, roll=-26)), (.12, dict(x=-120, y=34, z=-120, yaw=34, pitch=4, roll=30)), (.18, dict(x=-250, y=-20, z=-90, yaw=62, pitch=-8, roll=52)), (.32, dict(x=-60, y=-60, z=10, yaw=16, pitch=-8, roll=12)), (.48, REST)],
        hands=dict(left=AWAY, right=[(0, "grip")]), events=[(.03, "swing"), (.10, "hit"), (.48, "ready")])
    look = dict(
        length=4.6, spin=dict(about="ring", turns=[(0, {}), (2.35, {}), (3.30, dict(pitch=1080)), (4.6, dict(pitch=1080))]),
        weapon=[(0, {}), (.45, dict(x=-70, y=52, z=-20, yaw=18, pitch=14, roll=22)), (1.10, dict(x=-76, y=58, z=-26, yaw=30, pitch=20, roll=30)), (1.55, dict(x=-60, y=60, z=-20, yaw=-30, pitch=8, roll=-24)), (2.15, dict(x=-56, y=62, z=-26, yaw=-38, pitch=4, roll=-30)),
                (2.45, dict(x=-60, y=50, z=-10, yaw=6, pitch=10, roll=6)), (3.25, dict(x=-62, y=54, z=-14, yaw=10, pitch=12, roll=10)), (3.45, dict(x=-54, y=40, z=-4, yaw=4, pitch=6, roll=2)), (4.1, dict(x=2, y=-5, z=3, yaw=-1, pitch=-2, roll=-2)), (4.6, REST)],
        hands=dict(left=AWAY, right=[(0, "grip"), (2.15, "grip"), (2.40, "open", HOOKED), (3.22, "open"), (3.38, "grip", HOOKED), (4.6, "grip")]), events=[(2.40, "whirl"), (3.38, "catch"), (4.1, "ready")])
    return dict(fire=slash, draw=draw_, inspect=look, show=karambit_show())


def karambit_show():
    """A soldier looks the knife over: its flat close to the eye and one hard pull along the blade to wipe it. Then it is
    thrown out on the ring and snapped back, whirled twice, tossed over into the other grip for two cuts, and put back on
    the finger with the other hand. Whenever the fingers let it go it swings or flies as its weight and the hand's way
    make it (roster/pendulum.py)."""
    GRIP, RING, MIDDLE = np.array((0, 70.4, -39.0)), np.array((0, 18.6, -73.4)), np.array((0, 74, -27.0))  # two sockets, as exported, and the middle of the knife
    FINGER = np.array((.97, -.11, .22)) * 54  # along the straight first finger of "open", far enough for the ring to clear its tip
    PALM = np.array((-.5, .59, -.63))         # where the palm of "forward" faces, in the knife's axes
    knife = Knife("karambit", GRIP, RING, MIDDLE)
    claw = lambda hold, part, *by: dict(hold=hold, on=part, off=by, fingers_like="claw")
    pose = lambda x, y, away, **turn: aim("karambit", GRIP, GRIP, x, y, away, **turn)
    A = pose(.14, .02, 255, yaw=-21, pitch=-29, roll=32)      # the flat of the blade to the eye
    C = pose(.20, -.20, 300, yaw=8, pitch=4, roll=0)           # offered to the other hand, the blade out to the left
    B = dict(x=-86, y=68, z=-30, yaw=36, pitch=-30, roll=0)    # the finger level and across, so that the knife swings upright in full view
    F = pose(.26, -.34, 300, yaw=-125, pitch=34, roll=-111)    # the fist the other way round, the blade up
    E = pose(.14, -.22, 268, yaw=35, pitch=6, roll=-105)       # and its flat to the eye
    cos, sin = math.cos(math.radians(B["yaw"])), math.sin(math.radians(B["yaw"]))
    to = lambda x=0, y=0, z=0, **k: lean(B, x=x * cos + z * sin, y=y, z=z * cos - x * sin, **k)  # x: across the finger

    TOSS, CATCH = 4.94, 5.28
    weapon = [*thrown(.05, .32, REST, A), (.62, lean(A, x=-6, y=4, yaw=6, roll=3)), *thrown(.80, 1.04, lean(A, x=-8, y=4, yaw=7, roll=4), C),
              # it gives to the pull on the blade and springs back
              (1.26, C), (1.52, lean(C, x=-24, y=-8, yaw=8, roll=-6)), (1.64, lean(C, x=5, y=2, yaw=-3)), (1.76, C),
              # up and to the right, then whipped down and to the left: the knife goes over the top
              (2.00, B), (2.14, to(x=53, y=90, roll=4)), (2.28, to(x=-110, y=-90, roll=60)), (2.46, to(x=80, y=7, roll=40)), (2.80, to(x=80, y=7, roll=40)),
              # and a snap the other way brings it back into the fist
              (2.94, to(x=-33, y=0, roll=20)), (3.08, to(x=80, y=-56, roll=-20)), (3.26, to(x=-63, y=55, roll=22)), (3.45, B)]
    # two small circles of the hand whirl it
    size, rate, phase, rock = 50.8, 2.86, .93, 7.1
    for t in np.arange(3.49, 4.81, .04):
        much = min(1, (t - 3.45) / .18) * max(0, min(1, (4.70 - t) / .22))
        a = 2 * math.pi * rate * (t - 3.45) + phase
        weapon.append((round(float(t), 4), to(x=size * much * math.cos(a), y=-size * much * math.sin(a), roll=rock * much * math.sin(a))))
    weapon += [(4.84, to(y=-70, z=10)), (TOSS - .05, to(y=-105, z=14)), (TOSS, to(y=-30, z=10)), (TOSS + .08, to(x=60, y=-55, z=26)),  # the finger draws back out of the ring and the hand drops clear
               (CATCH - .08, lean(F, y=10, pitch=4)), (CATCH, F), (CATCH + .09, lean(F, y=-62, pitch=-12)), (5.50, F),
               # two cuts, both from high on the right down to the left with the inner edge first, each stopped hard
               (5.64, lean(F, x=96, y=70, z=30, yaw=-30, roll=-34)), (5.68, lean(F, x=100, y=72, z=30, yaw=-32, roll=-36)), (5.78, lean(F, x=-188, y=-26, z=-120, yaw=44, roll=42)),
               (5.84, lean(F, x=-168, y=-20, z=-96, yaw=38, roll=36)), (5.98, lean(F, x=-70, y=62, z=-20, yaw=4, roll=4)), (6.10, lean(F, x=56, y=82, z=10, yaw=-24, roll=-30)),
               (6.14, lean(F, x=60, y=86, z=10, yaw=-25, roll=-32)), (6.24, lean(F, x=-162, y=-64, z=-130, yaw=36, roll=46)), (6.30, lean(F, x=-148, y=-54, z=-106, yaw=32, roll=40)),
               (6.50, F), (6.62, F), *thrown(6.66, 6.90, F, C)[1:], (7.30, C), (7.52, lean(C, x=-6, y=-6)), (7.66, lean(C, y=4)), (7.82, C),
               (8.08, dict(x=4, y=-7, z=4, yaw=-2, pitch=-3, roll=-3)), (8.40, REST)]
    weapon.sort(key=lambda k: k[0])
    ELBOW = dict(x=230, y=-40, z=0)  # the elbow stays out on its own side while the fist crosses over
    elbows = dict(right=[(0, {}), (5.68, dict(x=0, y=0, z=0)), (5.78, ELBOW), (5.98, dict(x=60, y=0)), (6.14, dict(x=0, y=0)), (6.24, ELBOW), (6.50, dict(x=0, y=0, z=0))])

    out = knife.swing(weapon, 2.06, 2.57)            # thrown out
    back = knife.swing(weapon, 2.86, 3.28, 180)      # snapped back
    whirl = knife.swing(weapon, 3.49, 4.50, damping=.9)
    caught = 720
    toss = [(t, {**d, "pitch": d["pitch"] + caught}) for t, d in knife.toss(weapon, TOSS, CATCH, 0)]
    spin = [(0, {}), (2.02, {}), *[(t, dict(pitch=a)) for t, a in out], (2.61, dict(pitch=187)), (2.66, dict(pitch=180)), (2.84, dict(pitch=180)),  # stopped by the thumb
            *[(t, dict(pitch=a)) for t, a in back], (3.32, dict(pitch=0)), (3.47, dict(pitch=0)), *[(t, dict(pitch=a)) for t, a in whirl], (4.53, dict(pitch=caught)),
            (TOSS - .01, dict(pitch=caught)), *toss]
    last = dict(toss[-1][1], x=0, y=0, z=0)
    spin += [(CATCH + .01, last), (8.40, last)]

    # The right hand's keys name no part ("on"), so that clips.py leaves its way alone: it makes no room here, the knife is in it.
    # aside: the open fist held back from the knife, against the way its palm faces
    aside = lambda mm, fingers="claw": dict(hold="forward", off=(-PALM * mm).round(1).tolist(), fingers_like=fingers,
                                            angles={"thumb-metacarpal": (-14, -18, -6), "thumb-phalanx-proximal": (-4, 0, 0), "thumb-phalanx-distal": (-6, 0, 0)})  # the thumb out of the way
    HOOKED = dict(keep="index-finger-phalanx-intermediate", loose=.9, grip="out")
    CLOSING = dict(keep="index-finger-phalanx-intermediate", loose=.9, grip="in")
    off = lambda *mm, fingers="claw": dict(hold="open", off=mm, fingers_like=fingers)
    below = dict(at=(240, -340, -220), palm=(-.6, .75, -.2), fingers=(-.3, .2, -.9), angles=FREE["curled"])  # out of the picture, to come from behind
    squeeze = dict(hold="open", angles={"index-finger-phalanx-intermediate": (22, 0, 0), "index-finger-phalanx-distal": (48, 0, 0)})  # the first finger hooks tight on the ring
    right = [(0, "grip"), (1.94, "grip"), (2.08, "open", HOOKED), (2.50, "open"), (2.58, squeeze), (2.82, squeeze), (2.90, "open"), (3.20, "open"), (3.31, "grip", CLOSING),
             (3.42, "grip"), (3.52, "open", HOOKED), (4.44, "open"), (4.54, "grip", CLOSING), (4.86, "grip"),
             (4.95, "open", HOOKED), (5.12, aside(74)), (CATCH - .06, aside(36, "open")), (CATCH, "forward"),
             # the other hand has the blade: the fist opens, comes round behind and the finger goes back through the ring
             (6.96, "forward"), (7.08, aside(36, "open")), (7.24, below), (7.40, off(*(-FINGER * 1.5 + (-20, -16, 0)).round(1).tolist())),
             (7.52, off(*(-FINGER).round(1).tolist(), fingers="open")), (7.66, "open"), (7.76, "grip", CLOSING), (8.40, "grip")]
    left = [(0, dict(OFFSCREEN)), (.66, dict(OFFSCREEN)), (.98, claw("pinch", None, -30, -40, -10)), (1.16, on("pinch", None)), (1.28, on("pinch", None)),
            # one hard pull, handle to tip
            (1.44, on("pinch", None, off=(0, -5, 22)), dict(ease="in")), (1.56, on("pinch", None, off=(0, -19, 56))), (1.68, claw("pinch", None, -24, -44, 76)), (1.98, dict(OFFSCREEN)),
            (6.52, dict(OFFSCREEN)), (6.80, claw("pinch", None, -30, -40, -10)), (6.94, on("pinch", None)), (7.80, on("pinch", None)), (7.94, claw("pinch", None, -30, -40, -10)), (8.20, dict(OFFSCREEN))]
    events = [(.06, "hurry"), (.34, "grab"), (.82, "hurry"), (1.04, "grab"), (1.17, "grab"), (1.30, "wipe"), (1.82, "hurry"),
              (2.14, "hurry"), (2.30, "whirl"), (2.60, "catch"), (2.61, "grab"), (2.96, "whirl"), (3.31, "catch"), (3.32, "grab"),
              (3.62, "whirl"), (4.04, "whirl"), (4.53, "catch"), (4.54, "grab"), (TOSS, "toss"), (CATCH, "catch"), (CATCH + .01, "grab"),
              (5.70, "swing"), (5.78, "grab"), (6.16, "swing"), (6.24, "grab"), (6.68, "hurry"), (6.94, "grab"), (7.76, "catch"), (7.78, "grab"), (8.14, "ready")]
    return dict(length=8.40, hard=1.6, nods=.72, spin=dict(about="ring", turns=spin), weapon=weapon, elbows=elbows, hands=dict(left=left, right=right), events=events)


def mallet():
    AWAY = [(0, dict(OFFSCREEN))]
    draw_ = dict(
        length=.72,
        weapon=[(0, dict(x=80, y=-360, z=60, yaw=-10, pitch=-50, roll=-34)), (.19, dict(x=8, y=-40, z=10, yaw=4, pitch=8, roll=-8)), (.31, dict(x=-6, y=16, z=-10, yaw=4, pitch=-9, roll=9)), (.46, dict(x=1, y=-5, z=4, yaw=-1, pitch=3, roll=-3)), (.72, REST)],
        parts=dict(ring=[(0, dict(roll=30)), (.24, dict(roll=-26)), (.40, dict(roll=16)), (.54, dict(roll=-7)), (.72, dict(roll=0))]),
        hands=dict(left=AWAY, right=[(0, "grip")]), events=[(.35, "ready")])
    swing = dict(
        length=.80,
        weapon=[(0, {}), (.09, dict(x=26, y=70, z=70, yaw=-8, pitch=38, roll=-20)), (.125, dict(x=22, y=76, z=74, yaw=-8, pitch=42, roll=-20)), (.195, dict(x=-70, y=40, z=-150, yaw=16, pitch=-34, roll=16)), (.24, dict(x=-96, y=-20, z=-170, yaw=20, pitch=-48, roll=20)),
                (.32, dict(x=-92, y=-16, z=-150, yaw=18, pitch=-43, roll=18)), (.58, dict(x=-10, y=-18, z=-10, yaw=2, pitch=-6, roll=2)), (.80, REST)],
        parts=dict(ring=[(0, {}), (.12, dict(roll=26)), (.24, dict(roll=-40)), (.38, dict(roll=22)), (.56, dict(roll=-8)), (.74, dict(roll=0))]),
        hands=dict(left=AWAY, right=[(0, "grip")]), events=[(.10, "swing"), (.20, "hit"), (.80, "ready")])
    look = dict(
        length=4.4, spin=dict(about="grip", turns=[(0, {}), (2.57, {}), (2.85, dict(y=170, pitch=-170)), (3.15, dict(y=0, pitch=-360)), (4.4, dict(y=0, pitch=-360))]),
        weapon=[(0, {}), (.50, dict(x=-56, y=30, z=-40, yaw=58, pitch=4, roll=10)), (1.15, dict(x=-60, y=36, z=-46, yaw=74, pitch=8, roll=14)), (1.65, dict(x=-60, y=30, z=-40, yaw=-20, pitch=16, roll=6)), (2.25, dict(x=-62, y=32, z=-44, yaw=-34, pitch=22, roll=2)),
                (2.50, dict(x=-60, y=-24, z=-50, yaw=-4, pitch=4, roll=8)), (2.62, dict(x=-60, y=10, z=-50, yaw=0, pitch=4, roll=8)), (3.10, dict(x=-58, y=0, z=-46, yaw=0, pitch=4, roll=8)), (3.24, dict(x=-50, y=-26, z=-40, yaw=2, pitch=-4, roll=7)), (3.9, dict(x=2, y=-6, z=3, yaw=-1, pitch=-2, roll=-2)), (4.4, REST)],
        hands=dict(left=AWAY, right=[(0, "grip"), (2.42, "grip"), (2.57, "open"), (2.85, on("open", None, off=(-107, -59, -33)), dict(arc=(12, 11, 27))), (3.05, "open", dict(arc=(32, 58, -20))), (3.18, "grip"), (4.4, "grip")]), events=[(2.60, "toss"), (3.18, "catch"), (3.9, "ready")])
    return dict(fire=swing, draw=draw_, inspect=look, show=mallet_show())


def mallet_show():
    """A soldier tries the mallet before he trusts it: both faces to the eye, two blows into the other palm, the second
    harder, two short wrenches at the head, a toss end over end and two practice blows."""
    GRIP, HEAD = np.array((0, 110.6, 0)), np.array((0, 288.6, 0))  # the socket "grip" as exported, and the middle of the head
    ROUND = np.array((0, 240.0, 0))                                 # what it turns about in the air, near the head where the weight is
    pose = lambda x, y, away, **turn: aim("mallet", GRIP, HEAD, x, y, away, **turn)
    A = pose(.02, .04, 330, yaw=182, pitch=4, roll=-41)      # one face
    B = pose(.10, .06, 330, yaw=-57, pitch=25, roll=0)       # the other
    P = pose(-.10, -.30, 430, yaw=42, pitch=-25, roll=-4)    # the face down on the other palm
    T = lean(REST, x=-60, y=-10, z=-10)                      # to throw it from
    eye = Rotation.from_euler("YXZ", VIEW["mallet"]["turn"], degrees=True)

    def flight(t0, t1, high, turns, up):
        """End over end: up and down again, turning about a spot near the head. up: which way that is, in the mallet's axes."""
        keys = []
        for u in np.linspace(0, 1, 13):
            deg = turns * 360 * u
            d = (np.eye(3) - Rotation.from_euler("X", deg, degrees=True).as_matrix()) @ (ROUND - GRIP) + np.array(up) * high * 4 * u * (1 - u)
            keys.append((round(t0 + (t1 - t0) * u, 4), dict(x=float(d[0]), y=float(d[1]), z=float(d[2]), pitch=float(deg))))
        return keys

    up = (Rotation.from_euler("YXZ", [T[c] for c in ("yaw", "pitch", "roll")], degrees=True) * eye.inv()).inv().apply((0, 1, 0))
    def wrench(of, deg):
        """The pose turned in the picture about the middle of the handle: the head goes one way and the fist the other."""
        R = Rotation.from_euler("YXZ", [of[c] for c in ("yaw", "pitch", "roll")], degrees=True)
        Q = Rotation.from_euler("Z", deg, degrees=True)
        arm = eye.inv().apply(np.array((0, 200.0, 0)) - GRIP)
        shift = np.array([of[c] for c in "xyz"]) + R.apply(arm) - (Q * R).apply(arm)
        turn = [a + 360 * round((of[c] - a) / 360) for a, c in zip((Q * R).as_euler("YXZ", degrees=True), ("yaw", "pitch", "roll"))]
        return dict(zip(("x", "y", "z", "yaw", "pitch", "roll"), (float(v) for v in (*shift, *turn))))

    one, other = wrench(P, 17), wrench(P, -15)
    wound = dict(x=-6, y=34, z=-20, yaw=-8, pitch=34, roll=-20)
    blow = dict(x=-78, y=34, z=-105, yaw=16, pitch=-34, roll=16)
    # each blow drives the palm down with it, and both spring back
    weapon = [*thrown(.05, .32, REST, A), (.72, lean(A, x=-4, y=3, yaw=7, roll=3)), *thrown(.74, .92, lean(A, x=-4, y=3, yaw=7, roll=3), B)[:-2], (1.08, B),
              (1.28, lean(P, y=90, pitch=16)), (1.36, lean(P, y=100, pitch=18)), (1.44, P), (1.49, lean(P, y=-45)), (1.62, P), (1.66, P),
              (1.74, lean(P, y=122, pitch=22)), (1.78, lean(P, y=128, pitch=23)), (1.85, P), (1.90, lean(P, y=-58)), (2.05, P), (2.09, P),
              # the other hand closes round the head: wrenched one way and the other, stopping dead
              (2.44, P), (2.51, one), (2.62, one), (2.69, other), (2.80, other), (2.88, P), (2.96, P),
              *thrown(2.98, 3.24, P, T), (3.52, lean(T, y=-46, pitch=-8)), (3.60, lean(T, y=30, pitch=6)), (3.72, T), (4.16, T), (4.23, lean(T, y=-30, pitch=-7)), (4.36, lean(T, y=4)),
              # two practice blows at the air
              (4.60, wound), (4.66, lean(wound, y=5, pitch=4)), (4.76, blow), (4.82, lean(blow, x=-26, y=-58, z=-20, yaw=4, pitch=-14, roll=4)), (4.92, lean(blow, x=-20, y=-50, z=-16, pitch=-10)),
              (5.10, lean(wound, x=10)), (5.15, lean(wound, x=10, y=5, pitch=4)), (5.25, blow), (5.31, lean(blow, x=-26, y=-58, z=-20, yaw=4, pitch=-14, roll=4)), (5.44, lean(blow, x=-20, y=-50, z=-16, pitch=-10)),
              (5.90, dict(x=2, y=-8, z=4, yaw=-1, pitch=-3, roll=-2)), (6.20, REST)]
    spin = [(0, {}), (3.595, dict(x=0, y=0, z=0, pitch=0)), *flight(3.60, 4.10, 170, -1, up), (4.11, dict(x=0, y=0, z=0, pitch=-360)), (6.20, dict(pitch=-360))]
    # The right hand's keys name no part ("on"), so that clips.py leaves its way alone. aside: the open fist held off to the
    # side of its palm (+x), clear of the handle that swings past.
    aside = lambda mm, down=0: dict(hold="grip", off=(np.array((-mm, 0, 0)) - np.array(up) * down).round(1).tolist(), fingers_like="open",
                                   angles={"thumb-metacarpal": (-14, -18, -6), "thumb-phalanx-proximal": (-4, 0, 0), "thumb-phalanx-distal": (-6, 0, 0)})  # the thumb out of the way
    right = [(0, "grip"), (3.44, "grip"), (3.54, aside(26)), (3.63, aside(70, 20)), (3.94, aside(70, 30)), (4.10, aside(56)), (4.15, aside(18)), (4.20, "grip"), (6.20, "grip")]
    # the other palm waits in the picture where the face comes down
    down = -(Rotation.from_euler("YXZ", [P[c] for c in ("yaw", "pitch", "roll")], degrees=True) * eye.inv()).inv().apply((0, 1, 0))
    under = dict(hold="palm", still=1.44)
    below = lambda mm: dict(under, off=(down * mm).round(1).tolist(), fingers_like="open")
    aside_left = -(Rotation.from_euler("YXZ", [P[c] for c in ("yaw", "pitch", "roll")], degrees=True) * eye.inv()).inv().apply((1, 0, 0))
    off = lambda mm: (np.array((.5, .72, -.48)) * mm).round(1).tolist()  # out of "head" against the way its palm faces
    wrap = lambda mm: dict(hold="head", off=off(mm), fingers_like="open", angles={"thumb-metacarpal": (-14, -18, -6), "thumb-phalanx-distal": (-6, 0, 0)})
    give = lambda mm: dict(under, off=(down * mm).round(1).tolist())
    half_shut = dict(wrap(85), fingers_like="claw")
    left = [(0, dict(OFFSCREEN)), (.94, dict(OFFSCREEN)), (1.20, below(50)), (1.34, under), (1.44, under), (1.49, give(48)), (1.62, under),
            (1.85, under), (1.90, give(62)), (2.05, under), (2.09, below(85)), (2.18, wrap(85)), (2.26, wrap(45)), (2.34, on("head", None)), (2.90, on("head", None)),
            (2.96, wrap(70)), (3.04, dict(half_shut, off=(np.array(off(85)) + aside_left * 110 + down * 60).round(1).tolist())), (3.14, dict(OFFSCREEN))]
    events = [(.06, "hurry"), (.34, "grab"), (.76, "hurry"), (.94, "grab"), (1.18, "hurry"), (1.44, "thwack"), (1.85, "thwack"), (2.34, "grab"), (2.51, "creak"), (2.69, "creak"),
              (2.98, "hurry"), (3.60, "toss"), (4.18, "catch"), (4.20, "grab"), (4.68, "swing"), (4.80, "grab"), (5.17, "swing"), (5.29, "grab"), (6.00, "ready")]
    return dict(length=6.20, hard=1.5, nods=.75, spin=dict(about="grip", turns=spin), weapon=weapon, hands=dict(left=left, right=right), events=events)


def wider(clips, **more):
    """The same clips with the open hand coming to a hold from further out (mm to add, by hold), past a broader handguard."""
    def key(row):
        t, to, *rest = row
        if isinstance(to, dict) and to.get("hold") in more and "off" in to:
            to = dict(to, off=tuple(a + b for a, b in zip(to["off"], more[to["hold"]])))
        return (t, to, *rest)
    CLEAR = dict(support=(12, -30, -6))

    def eased(rows):
        """Next to the handguard the fingers open first and close last, or the first of them cuts its corner."""
        named = lambda to: to if isinstance(to, str) else to.get("hold") if "off" not in to else None
        out = []
        for row in rows:
            for a, b, part in ((out[-1], row, .3), (row, out[-1], .7)) if out else ():
                hold = named(a[1])
                if hold in CLEAR and isinstance(b[1], dict) and b[1].get("hold") == hold and "off" in b[1]:
                    out.append((round(out[-1][0] + (row[0] - out[-1][0]) * part, 3), dict(b[1], off=CLEAR[hold])))
                    break
            out.append(row)
        return out
    return {name: dict(c, hands={side: eased([key(r) for r in rows]) for side, rows in c["hands"].items()}) if "hands" in c else c for name, c in clips.items()}


MOVES = {"mallet": mallet(), "karambit": karambit(), "desert-eagle": {name: gripped(clip) if "reload" in name else clip for name, clip in deagle().items()}, "glock-18": glock(), "remington-870": r870(), "mp5": mp5(), "ak-47": ak47(), "m4a1-s": m4a1s(),
         # the same rifle underneath, so the same handling: its own magazine and trigger
         "radian-model-1": {**wider(m4a1s("radian-model-1", (0, 90, -42), (0, 138, -105)), support=(6, -20, -20), magazine=(20, -4, 6)),
                            **wider(fast.radian("radian-model-1", (0, 90, -42)), support=(6, -20, -20), magazine=(20, -4, 6)), **fire_modes()}}
# The way to the belt, where nobody sees the hand: from when until when it is written above, with a round in the chamber and empty,
# and how long it takes. A new magazine is home 0.5 (in a fight) to 0.8 s after the old one dropped, or the reload seems to wait.
TRIPS = {
    "m4a1-s": {"reload": ((.34, 1.04), (.62, 1.32), .32), "reload-fast": ((.24, .72), (.24, .72), .28), "reload-rush": ((.40, .80), (.40, .80), .24)},
    "ak-47": {"reload": ((.60, 1.30), (.60, 1.30), .42), "reload-rush": ((.42, .90), (.42, .90), .28)},
    "mp5": {"reload": ((.72, 1.15), (1.26, 1.69), .26), "reload-rush": ((.41, .80), (.41, .80), .24)},
    "desert-eagle": {"reload": ((.30, .80), (.30, .80), .30), "reload-fast": ((.16, .51), (.16, .51), .24), "reload-rush": ((.16, .51), (.16, .51), .24)},
    "radian-model-1": {"reload": ((.34, 1.04), (.62, 1.32), .32)},
    "glock-18": {"reload": ((.30, .80), (.30, .80), .30)},
}
for name, trips in TRIPS.items():
    for clip, (loaded, emptied, trip) in trips.items():
        MOVES[name].update({clip: brisk(MOVES[name][clip], *loaded, trip), clip + "-empty": brisk(MOVES[name][clip + "-empty"], *emptied, trip)})
for name, moves in MOVES.items():
    moves.update(running(name, "support" if "reload" in moves else None))
