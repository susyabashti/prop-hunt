"""What happens in each first-person clip, second by second. Read by clips.py.

VIEW: the resting pose, given as where the eye is in the weapon's own axes (mm) and where it looks
(yaw, pitch, roll), plus where the elbows are in view space. fov is vertical, in degrees.

A clip has a length and tracks of (time, key):
  weapon  shifts (x right, y up, z back, mm) and turns (yaw left, pitch up, roll left, degrees)
          around the pistol grip, in view space
  parts   the same for a moving part, in the weapon's space (+x left, +y up, +z to the muzzle)
  hands   a grip by name, or a grip on a moving part, or a free pose in view space. when: hold the
          part where it is at that second of the clip, instead of following it.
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
import math

from scipy.spatial.transform import Rotation

from roster.holds import FREE, HOLDS
from roster.running import running

OFFSCREEN = dict(at=(-150, -330, -200), palm=(.5, .8, -.2), fingers=(.1, .2, -1), angles=FREE["curled"])

VIEW = {
    "remington-870": dict(fov=50, eye=(165, 250, -410), turn=(174.0, -5, 2), elbows=dict(left=(-190, -380, -100), right=(400, -150, 60))),
    "mallet": dict(fov=50, eye=(250, 189, -313), turn=(153.1, 17.7, -17.3), elbows=dict(left=(-170, -380, -60), right=(270, -430, -40))),
    "karambit": dict(fov=50, eye=(-199, -123, 122), turn=(-75.8, 33.2, -162.2), elbows=dict(left=(-170, -380, -60), right=(260, -420, -60))),
    "desert-eagle": dict(fov=50, eye=(170, 235, -400), turn=(175.2, -4.5, 1), elbows=dict(left=(-170, -380, -60), right=(240, -360, 40))),
    "mp5": dict(fov=50, eye=(215, 322, -425), turn=(175.0, -4.5, 6.0), elbows=dict(left=(-100, -400, -100), right=(330, -380, 50))),
    "ak-47": dict(fov=37.8, eye=(130.5, 278.7, -365), turn=(175.53, -6.746, 2.629), elbows=dict(left=(-105, -400, -110), right=(230, -300, 40))),
    "m4a1-s": dict(fov=50, eye=(158.1, 279.6, -389.5), turn=(171.6, -4.0, .6), elbows=dict(left=(-130, -400, -80), right=(230, -300, 50))),
}


def on(hold, part, **k):
    return dict(hold=hold, on=part, **k)


def near(hold, part, *off, **k):
    """The open hand beside a hold (off: mm in the weapon's space), about to close or just let go."""
    return on(hold, part, off=off, fingers_like="open", **k)


def fetch(t, hold, part):
    """The keys with which a hand takes a part up at t. Until then the hand does not care where the part is: the old one may
    still be falling."""
    return [(t, on(hold, part, when=t)), (t + .004, on(hold, part))]


def both(clip, old_gone, **parts):
    """A reload with rounds left and one with an empty weapon. It is the same movement; empty, the old magazine shows no
    rounds until it is gone, and some parts start somewhere else."""
    return {"reload": clip, "reload-empty": dict(clip, empty=old_gone, parts={**clip["parts"], **parts})}


def cocked(name):
    """The pose a weapon is in while its handle is pulled, and where the elbow goes. The hold was made for these."""
    held = HOLDS[name]["charge"]["held"]
    return {k: v for k, v in held.items() if k != "elbow"}, dict(zip("xyz", held["elbow"]))


def let_go(t, hold, part):
    """The keys with which a hand lets go of a part at t, so that it does not follow the part home."""
    return [(t, on(hold, part)), (t + .004, on(hold, part, when=t))]


REST = dict(x=0, y=0, z=0, yaw=0, pitch=0, roll=0)


def seen(name, pose, x, y, z):
    """A shift given as the player sees it (right, up, back, mm), as shifts of a part while the weapon is held in this pose."""
    turn = Rotation.from_euler("YXZ", [pose[k] for k in ("yaw", "pitch", "roll")], degrees=True) * Rotation.from_euler("YXZ", VIEW[name]["turn"], degrees=True).inv()
    return dict(zip("xyz", turn.inv().apply([x, y, z]).round(1).tolist()))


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
    bolt = [(0, {}), (2.09, {}), (2.21, dict(z=-92)), (2.225, dict(z=-92)), (2.265, dict(z=0))]
    reload = dict(
        length=3.15, about=dict(magazine=(0, 172, 2)), swings=4.6,
        parts=dict(magazine=[(0, {}), (.34, {}), (.40, dict(pitch=-14)), (.48, LEVEL), (.52, dict(pitch=-50, x=2, y=-16, z=8)), (.56, dict(pitch=-55, x=14, y=-32, z=18)), *new], bolt=bolt,
                   release=[(0, {}), (.30, {}), (.34, dict(pitch=14)), (.44, dict(pitch=14)), (.50, dict(pitch=0)), (1.52, {}), (1.56, dict(pitch=12)), (1.59, dict(pitch=0))]),
        falls=dict(magazine=dict(at=.545, until=.90, middle=(0, 90, 20), thrown=(-420, 60, -420), spin=(60, 110, 240))), weapon=weapon,
        elbows=dict(left=[(0, {}), (.30, wide), (1.62, wide), (1.98, over), (2.30, over), (2.76, dict(x=0, y=0, z=0))]),
        hands=dict(left=[(0, "support"), (.04, "support"), (.12, near("support", None, 24, -44, -10)), (.23, near("strip", M, 46, -12, 0), dict(arc=(-20, 0, 0))), (.31, HOLD), (.545, HOLD), (.61, near("strip", M, 90, -10, 0, when=.545)), (.82, dict(OFFSCREEN, at=(-360, -300, -300))), *fetch(.92, "strip", M), (1.63, HOLD),
                         (1.70, near("strip", M, 60, 10, 0)), (1.81, near("charge", None, 90, 40, 60)), (1.93, near("charge", None, -40, 10, 60)), (2.05, on("charge", "bolt")), *let_go(2.215, "charge", "bolt"),
                         (2.32, near("charge", None, -46, 30, -170)), (2.48, near("support", None, 150, 40, -60)), (2.64, near("support", None, 34, -64, 0)), (2.76, "support"), (3.15, "support")],
                   right=[(0, "grip"), (.14, "safe"), (2.74, "safe"), (2.92, "grip")]),
        events=[(.34, "magazine-release"), (.44, "magazine-out"), (.55, "magazine-drop"), (.90, "pouch", .5), (1.40, "magazine-hook"), (1.58, "magazine-in"), (2.21, "bolt-back"), (2.265, "bolt-home"), (2.76, "grab"), (2.82, "shoulder", .6), (2.90, "ready")])
    shot = fire(dict(bolt=[(0, {}), (.008, {}), (.040, dict(z=-96)), (.050, dict(z=-96)), (.088, dict(z=0))], trigger=held(600)), dict(trigger=(0, 172, -112)))
    return {**both(reload, .90), "fire": shot, "draw": draw(.50), "inspect": inspect()}


def m4a1s():
    """The magazine drops out by itself while the left hand is already at the belt. The new one goes in with the first
    finger along its front, gets a push and a tug. Then the hand takes the charging handle at the rear, pulls it all the
    way back and lets it fly, which sends the bolt home whether it was locked open or not."""
    M, OPEN = "magazine", dict(z=-88)
    WORK = dict(yaw=16, pitch=26, roll=-46)
    BELT = lambda *at: seen("m4a1-s", WORK, *at)
    wide = dict(x=-130, y=40, z=-40)
    side, over = cocked("m4a1-s")
    lean = lambda **k: {c: side[c] + k.get(c, 0) for c in side}
    HANDLE = on("charge", "charge")
    reload = dict(
        length=2.98, swings=5.0,
        weapon=[(0, {}), (.10, dict(x=4, y=8, z=-14, yaw=3, pitch=4, roll=-9)), (.24, dict(x=-28, y=54, z=-80, yaw=13, pitch=24, roll=-30)), (.32, dict(x=-24, y=64, z=-76, yaw=11, pitch=29, roll=-34)), (.52, dict(x=-31, y=55, z=-84, yaw=15, pitch=24, roll=-46)),
                (.84, dict(x=-30, y=58, z=-82, **WORK)), (1.19, dict(x=-36, y=53, z=-88, yaw=18, pitch=24, roll=-45)), (1.37, dict(x=-33, y=66, z=-80, yaw=15, pitch=27, roll=-42)), (1.48, dict(y=58, pitch=25, roll=-45)), (1.62, dict(x=-34, y=52, z=-110, yaw=15, pitch=18, roll=-34)),
                (1.90, lean(z=6)), (1.97, lean(z=-6)), (2.09, lean(y=-6, z=22, pitch=4, roll=-2)), (2.16, lean(z=-12, pitch=-4, roll=2)), (2.26, lean(z=2, roll=4)),
                (2.58, dict(x=4, y=-7, z=-4, yaw=-1, pitch=-1.5, roll=-2.6)), (2.72, dict(x=-1, y=1.8, z=4, yaw=.2, pitch=.4, roll=.7)), (2.98, REST)],
        parts=dict(magazine=[(0, {}), (.80, {}), (.82, dict(BELT(-190, -330, 50), pitch=-20, roll=-6)), (1.07, dict(BELT(-104, -112, 10), pitch=-10, roll=-4)), (1.24, dict(y=-74, z=-12, x=1, pitch=-2, roll=0)), (1.295, dict(y=-34, z=-5, x=0, pitch=0)), (1.36, dict(y=1.5, z=0)), (1.40, dict(y=0))],
                   catch=[(0, {}), (.20, {}), (.235, dict(x=2.4)), (.42, dict(x=2.4)), (.47, dict(x=0))],
                   charge=[(0, {}), (1.975, {}), (2.09, dict(z=-86)), (2.105, dict(z=-86)), (2.145, dict(z=0))], bolt=[(0, {}), (1.985, {}), (2.09, OPEN), (2.105, OPEN), (2.145, dict(z=0))]),
        falls=dict(magazine=dict(at=.24, until=.80, out=(0, -1, -.10), well=95, middle=(0, 90, -95), spin=(-120, 40, 90))),
        elbows=dict(left=[(0, {}), (.50, wide), (1.56, wide), (1.88, over), (2.18, over), (2.60, dict(x=0, y=0, z=0))]),
        hands=dict(left=[(0, "support"), (.04, "support"), (.12, near("support", None, 24, -44, -10)), (.42, dict(OFFSCREEN)), *fetch(.82, "insert", M), (1.54, on("insert", M)), (1.61, near("insert", M, 40, 0, 0)),
                         (1.84, near("charge", None, 60, -4, 14)), (1.95, HANDLE, dict(ease="out", grip="out")), *let_go(2.095, "charge", "charge"), (2.21, near("charge", None, 70, -10, -120), dict(ease="both", grip="in")), (2.46, near("support", None, 34, -56, 0), dict(arc=(-60, 0, 0))), (2.58, "support"), (2.98, "support")],
                   right=[(0, "grip"), (.13, "safe"), (2.56, "safe"), (2.74, "grip")]),
        events=[(.235, "magazine-release"), (.33, "magazine-out", .5), (.33, "magazine-drop"), (.76, "pouch", .5), (1.24, "magazine-hook", .6), (1.36, "magazine-in"), (1.49, "magazine-tug"), (2.09, "bolt-back"), (2.145, "bolt-home"), (2.58, "grab"), (2.64, "shoulder", .6), (2.70, "ready")])
    reloads = both(reload, .80, bolt=[(0, OPEN), (2.06, OPEN), (2.09, dict(z=-91)), (2.105, dict(z=-91)), (2.145, dict(z=0))], **{"bolt-catch": [(0, dict(x=1.4)), (2.06, dict(x=1.4)), (2.09, dict(x=0))]})
    trigger = held(600)
    shot, last = (fire(dict(bolt=[(0, {}), (.008, {}), (.038, OPEN), *home], trigger=trigger, **more), dict(trigger=(0, 146, -170)), length=.24)
                  for home, more in (([(.047, OPEN), (.082, dict(z=0))], {}), ([(.24, OPEN)], {"bolt-catch": [(0, {}), (.036, {}), (.050, dict(x=1.4))]})))
    last["events"].append((.05, "bolt-lock"))
    return {**reloads, "fire": shot, "fire-last": last, "draw": draw(.45), "inspect": inspect(far=-170)}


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
        left = [(t - .05, on(M, M), dict(arc=(-52, -30, 13), loose=.7)), *kept, *fetch(u - .40, "insert", M), (u + .29, on("insert", M))]
        return weapon, parts, left, [(t, "magazine-release"), (t + .12, "magazine-out"), (u - .46, "pouch", .5), (u, "magazine-hook", .6), (u + .12, "magazine-in"), (u + .24, "magazine-tug")]

    about = dict(charge=(0, 252.3, 212), release=(0, 146.6, 64.8), magazine=(0, 156, 95))
    weapon, parts, left, events = swap(.96, 1.86)
    reload = dict(
        length=3.40, about=about, swings=5.4,
        weapon=[(0, {}), (.12, dict(x=-10, y=8, z=-16, yaw=-1, pitch=3, roll=3)), (.30, dict(x=-34, y=20, z=-42, yaw=-5, pitch=7, roll=5)), (.44, dict(x=-37, y=12, z=-18, yaw=-3, pitch=9.5, roll=9)), (.52, dict(x=-36, y=20, z=-26, yaw=-4, pitch=8, roll=1)), (.64, dict(x=-42, y=34, z=-38, yaw=0, pitch=11, roll=-12)), *weapon,
                (2.36, dict(x=-36, y=34, z=-42, yaw=-2, pitch=10, roll=-8)), (2.47, dict(x=-34, y=30, z=-38, yaw=-3, pitch=9, roll=-3)), (2.54, dict(x=-31, y=8, z=-34, yaw=-3.5, pitch=2, roll=2)), (2.68, dict(x=-24, y=24, z=-24, yaw=-2, pitch=6, roll=-4)),
                (2.94, dict(x=4, y=-7, z=-4, yaw=1, pitch=-1.6, roll=-2.4)), (3.09, dict(x=-1, y=1.8, z=4, yaw=-.2, pitch=.4, roll=.7)), (3.40, REST)],
        parts=dict(parts, charge=[(0, {}), (.31, {}), (.44, BACK), (.52, NOTCH), (2.50, NOTCH), (2.525, BACK), (2.565, dict(z=0))],
                   bolt=[(0, {}), (.32, {}), (.44, BACK), (2.525, BACK), (2.565, dict(z=0))]),
        falls=dict(magazine=dict(at=1.155, until=1.44, middle=(0, 85, 115), thrown=(-1700, 250, -250), spin=(80, 150, 560))),
        elbows=dict(left=[(0, {}), (.60, {}), (.86, wide), (2.10, wide), (2.40, dict(x=-110, y=-40, z=-30)), (2.60, dict(x=-110, y=-10, z=-30)), (2.94, dict(x=0, y=0, z=0))]),
        hands=dict(left=[(0, "support"), (.03, "support"), (.10, near("support", None, 30, -40, 0)), (.21, near("charge", None, 56, -14, 6)), (.29, on("charge", "charge"), dict(ease="out", grip="out")), *let_go(.53, "charge", "charge"), (.63, near("charge", "charge", 56, 42, 0, when=.53), dict(grip="in")), *left,
                         (2.42, on("slap", None, off=(30, 64, -66), turn=(0, 0, 0)), dict(arc=(-77, 32, 36), loose=.6)), (2.525, on("slap", None, off=(4, -6, -78), turn=(0, 0, 0))), (2.60, on("slap", None, off=(72, -34, -60), turn=(0, 0, 0)), dict(arc=(3, 17, 0), loose=.4)), (2.75, on("support", None, off=(73, -56, -30), fingers_like="open"), dict(arc=(-22, 18, -29), loose=.9)),
                         (2.94, "support", dict(arc=(-20, -20, 0), loose=.35)), (3.40, "support")],
                   right=[(0, "grip"), (.16, "safe"), (2.90, "safe"), (3.10, "grip")]),
        events=[(.44, "bolt-back"), (.52, "bolt-lock"), *events[:2], (1.16, "magazine-drop"), *events[2:], (2.51, "bolt-slap"), (2.565, "bolt-home"), (2.94, "grab"), (3.00, "shoulder", .5), (3.10, "ready")])
    shot = fire(dict(bolt=[(0, {}), (.008, {}), (.030, dict(z=-80)), (.036, dict(z=-80)), (.062, dict(z=0))], trigger=held(780)), dict(trigger=(0, 141, 2)), length=.20, eject=.028)
    return {**both(reload, 1.44), "fire": shot, "draw": draw(.35), "inspect": inspect(far=-150, left=72, right=-130)}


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
    LIFTED, about, HOME = dict(pitch=-14), dict(lifter=(0, 122, -92)), dict(x=0, y=0, z=0, pitch=0, roll=0)
    AWAY = dict(seen("remington-870", TILT, -120, -330, 60), pitch=-16, roll=-8)
    wide = dict(x=-120, y=30, z=-40)
    # Where the hand gets the next shell. The shell itself goes there and back between two clips, never within one, or
    # it would be seen flying.
    FETCH, about = on("load", "_belt"), dict(about, _belt=(0, 129.2, 56.8))
    start = dict(
        length=.35, about=about, swings=5, weapon=[(0, {}), (.12, dict(x=2, y=10, z=-14, yaw=3, pitch=5, roll=-14)), (.29, dict(TILT, y=70, pitch=22.5, roll=-57)), (.35, TILT)],
        parts=dict(_belt=[(0, AWAY)], shell=[(0, {})], lifter=[(0, {}), (.2, {}), (.3, LIFTED)]), elbows=dict(left=[(0, {}), (.35, wide)]),
        hands=dict(left=[(0, PUMP), (.02, PUMP), (.35, FETCH, dict(arc=(-33, -59, 3), loose=.6))], right=[(0, "grip"), (.2, "safe")]), events=[(.33, "pouch", .6)])
    one = dict(
        length=.55, about=about, weapon=[(0, TILT), (.17, dict(y=65, pitch=20.5, roll=-55)), (.26, dict(x=-59, y=69, z=-63, pitch=22, roll=-52)), (.37, dict(x=-61, y=73, z=-69, yaw=17.6, pitch=23.6, roll=-52)), (.45, dict(y=67, z=-62, yaw=17, pitch=21.5, roll=-55)), (.55, TILT)],
        parts=dict(shell=[(0, AWAY), (.13, dict(seen("remington-870", TILT, -46, -74, -34), pitch=-14)), (.21, dict(x=3, y=-32, z=-108, pitch=-11)), (.26, dict(x=0, y=-18, z=-94, pitch=-8)), (.335, dict(x=0, y=-2, z=-58, pitch=0)), (.385, HOME)], _belt=[(0, AWAY)], lifter=[(0, LIFTED)]),
        elbows=dict(left=[(0, wide)]),
        hands=dict(left=[(0, HELD), (.24, HELD), (.345, IN(-26, -72), dict(arc=(-10, 4, 7), loose=.4)), (.395, IN(-30, -66), dict(loose=.4)), (.55, FETCH, dict(arc=(-24, 0, 0), loose=.5))], right=[(0, "safe")]),
        events=[(.24, "shell-port"), (.37, "shell-in"), (.55, "ready")])
    done = dict(
        length=.65, about=about, swings=5, weapon=[(0, TILT), (.34, dict(x=4, y=-7, z=-4, yaw=-1, pitch=-1.6, roll=-3)), (.48, dict(x=-1, y=1.8, z=4, yaw=.2, pitch=.4, roll=.7)), (.65, REST)],
        parts=dict(_belt=[(0, AWAY)], shell=[(0, HOME)], lifter=[(0, LIFTED), (.12, dict(pitch=0))]), elbows=dict(left=[(0, wide), (.34, dict(x=0, y=0, z=0))]),
        hands=dict(left=[(0, FETCH), (.34, PUMP, dict(arc=(-40, -30, 0), loose=.6)), (.65, PUMP)], right=[(0, "safe"), (.14, "safe"), (.36, "grip"), (.65, "grip")]), events=[(.34, "grab"), (.40, "shoulder", .6)])

    # Empty: the pump comes back and stays there, and the gun leans over to the left, so that its open side looks up. The
    # hand reaches under it with a shell lying on the fingers, rolls it in, slides forward and closes the pump.
    PORT, BACK, DOWN = dict(x=-96, y=62, z=-112, yaw=0, pitch=28, roll=33), dict(z=-86), dict(y=-9, z=-50)
    BESIDE, IN_PORT = dict(x=-27, y=29.4, z=-88, pitch=0, roll=0), dict(x=0, y=29.4, z=-88, pitch=0, roll=0)
    BELT = dict(seen("remington-870", PORT, -150, -340, 60), pitch=-10, roll=10)
    LAID, ROLLED = on("support", "shell", off=(27, -29.4, -100)), lambda x, y, z: on("support", None, off=(x, y, z - 188), turn=(0, 0, 0))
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
    return {"reload-start": start, "reload": one, "reload-end": done, "reload-empty": first, "fire": shot, "draw": draw(.50), "inspect": inspect(far=-170, left=66, right=-140)}


def deagle():
    """The right thumb lets the magazine drop while the left hand is already at the belt. The new one goes in with the
    first finger along its front and the palm behind it. When empty the slide is locked back, and the left hand takes it
    from above, pulls and lets it fly while the right hand pushes the pistol forward."""
    M, OPEN = "magazine", dict(z=-50)
    HAND = on("slide", "slide")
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
    back = [(1.65, dict(z=-54)), (1.665, dict(z=-54)), (1.70, dict(z=0))]
    closed, open_ = [(0, {}), (1.555, {}), *back], [(0, OPEN), (1.62, OPEN), *back]
    reload = dict(
        length=2.55, about=about, falls=drop, swings=6, parts=dict(parts, slide=closed, safety=closed, hammer=[(0, {}), (1.56, {}), (1.62, dict(pitch=34)), (1.68, dict(pitch=34)), (1.70, dict(pitch=0))]),
        weapon=[*weapon, (1.28, dict(x=-42, y=58, z=-16, yaw=12, pitch=20, roll=-14)), (1.50, dict(x=-56, y=44, z=-24, yaw=10, pitch=12, roll=16)), (1.58, dict(x=-56, y=42, z=-22, yaw=10, pitch=12, roll=18)), (1.65, dict(x=-54, y=38, z=-34, yaw=9.5, pitch=14, roll=20)),
                (1.72, dict(x=-54, y=40, z=-46, yaw=9, pitch=8, roll=15)), (1.82, dict(x=-44, y=36, z=-34, yaw=8, pitch=9, roll=11)), (2.08, dict(x=3, y=-6, z=-5, yaw=-1, pitch=-1.7, roll=-2)), (2.22, dict(x=-1, y=1.5, z=3, yaw=.2, pitch=.4, roll=.5)), (2.55, REST)],
        elbows=dict(left=[(0, {}), (.36, wide), (1.14, wide), (1.48, dict(x=-190, y=150, z=-130)), (1.74, dict(x=-190, y=150, z=-130)), (2.08, dict(x=0, y=0, z=0))]),
        hands=dict(left=[*left, (1.50, HAND, dict(arc=(-107, -24, 2), loose=1)), *let_go(1.655, "slide", "slide"), (1.77, near("slide", None, 34, 40, -96)), (2.08, "support", dict(arc=(-60, 0, 20), loose=.83)), (2.55, "support")],
                   right=[(0, "grip"), (.14, "safe"), (2.02, "safe"), (2.22, "grip")]),
        events=[*events, (1.65, "slide-back"), (1.70, "slide-home"), (2.08, "grab"), (2.25, "ready")])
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
    return {**both(reload, .55, slide=open_, safety=open_, hammer=[(0, dict(pitch=34)), (1.69, dict(pitch=34)), (1.70, dict(pitch=0))]), "fire": once, "fire-last": last, "draw": draw(.28), "inspect": look}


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
    return dict(fire=slash, draw=draw_, inspect=look)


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
    return dict(fire=swing, draw=draw_, inspect=look)


MOVES = {"mallet": mallet(), "karambit": karambit(), "desert-eagle": deagle(), "remington-870": r870(), "mp5": mp5(), "ak-47": ak47(), "m4a1-s": m4a1s()}
for name, moves in MOVES.items():
    moves.update(running(name, "support" if "reload" in moves else None))
