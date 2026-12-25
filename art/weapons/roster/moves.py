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
  elbows  shifts of an elbow in view space, for when an arm would cross the picture
  events  moments the game answers with sound, smoke, brass or an ammo count.

Clips of a gun: draw, fire, inspect, reload (a round is still in the chamber) and reload-empty (the
bolt has to be worked too). fire-last leaves the bolt or slide locked back, on guns that do that.
A gun loaded shell by shell has reload-start, reload for one shell, and an end: reload-end, or
reload-end-empty with the pump. "ready" is when the player can act again. It has to fall where the
match rules put it, and clips.py checks that. The clips for running and sliding are in running.py.
"""
import math

from roster.holds import FREE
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


REST = dict(x=0, y=0, z=0, yaw=0, pitch=0, roll=0)


def follow(trigger):
    """The right hand while the trigger moves: the finger stays on it."""
    return [(t, "pull" if turn["pitch"] else "grip") for t, turn in trigger]


def fire(kick, parts, about, length=.26, eject=.034, climb=1.0):
    """A shot: the weapon jumps back by kick (mm), rises, dips past the start and settles.
    climb: how much harder than a rifle it rises, for a pistol with nothing behind it."""
    k, c = kick / 17, kick / 17 * climb
    return dict(
        length=length,
        weapon=[(0, {}), (.025, dict(z=17 * k, y=2.5 * c, pitch=1.9 * c, yaw=-.5 * k, roll=-1.3 * k)), (.07, dict(z=10 * k, y=3 * c, pitch=2.2 * c, yaw=.15 * k, roll=.7 * k)),
                (.58 * length, dict(z=-1.6 * k, y=-.6 * k, pitch=-.35 * k, yaw=0, roll=.1 * k)), (length, REST)],
        parts=parts, about=about, hands=dict(left=[(0, "support")], right=follow(parts["trigger"])), events=[(0, "shot"), *([(eject, "eject")] if eject else [])])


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
    """The magazine rocks out and back in on its front lip. When empty, the bolt is pulled and let go."""
    mag = [(0, {}), (.40, {}), (.54, dict(pitch=-24, y=-2)), (.60, dict(pitch=-26, y=-10)), (.86, dict(pitch=-40, y=-330, z=-60, x=60)), (1.02, dict(pitch=-40, y=-390, z=-60, x=60)),
           (1.34, dict(pitch=-28, y=-60, z=6, x=4)), (1.44, dict(pitch=-24, y=-3, x=0, z=0)), (1.48, dict(pitch=-24, y=0)), (1.60, dict(pitch=0))]
    swap = dict(
        weapon=[(0, {}), (.30, dict(x=-34, y=26, z=-30, yaw=7, pitch=11, roll=-20)), (.44, dict(pitch=11, roll=-22)), (.54, dict(y=30, pitch=13, roll=-19)), (.70, dict(y=22, pitch=12, roll=-22)),
                (1.10, dict(x=-38, y=24, pitch=13, roll=-24)), (1.44, dict(y=22, pitch=12, roll=-23)), (1.60, dict(y=34, pitch=15, roll=-17))],
        parts=dict(magazine=mag, release=[(0, {}), (.38, {}), (.44, dict(pitch=14)), (.62, dict(pitch=14)), (.68, dict(pitch=0)), (1.52, {}), (1.57, dict(pitch=12)), (1.61, dict(pitch=0))]),
        left=[(0, "support"), (.06, "support"), (.36, on("magazine", "magazine"), dict(arc=(-48, -23, 16), loose=.81)), (1.66, on("magazine", "magazine"))],
        events=[(.40, "magazine-release"), (.60, "magazine-out"), (1.44, "magazine-hook"), (1.60, "magazine-in")])
    about = dict(magazine=(0, 172, 2))
    reload = dict(
        length=2.60, about=about, parts=swap["parts"],
        weapon=[*swap["weapon"], (1.72, dict(y=30, pitch=13, roll=-14)), (2.22, dict(x=4, y=-6, z=4, yaw=-1, pitch=-1.5, roll=-2.4)), (2.42, dict(x=-1, y=1.6, z=0, yaw=.3, pitch=.4, roll=.7)), (2.60, REST)],
        hands=dict(left=[*swap["left"], (2.22, "support", dict(arc=(-64, -39, 19), loose=.83)), (2.60, "support")], right=[(0, "grip"), (.16, "safe"), (2.20, "safe"), (2.40, "grip")]),
        events=[*swap["events"], (2.22, "grab"), (2.40, "ready")])
    empty = dict(
        length=3.10, about=about, parts=dict(swap["parts"], bolt=[(0, {}), (2.11, {}), (2.27, dict(z=-92)), (2.30, dict(z=-92)), (2.34, dict(z=0))]),
        weapon=[*swap["weapon"], (1.72, dict(y=30, pitch=13, roll=-10)), (2.08, dict(x=-60, y=20, z=-20, yaw=12, pitch=6, roll=34)), (2.27, dict(x=-56, y=12, z=2, yaw=10, pitch=8, roll=37)), (2.345, dict(x=-60, y=20, z=-26, yaw=12, pitch=4, roll=33)),
                (2.46, dict(x=-58, y=20, z=-20, yaw=11, pitch=6, roll=31)), (2.80, dict(x=4, y=-7, z=4, yaw=-1.2, pitch=-1.6, roll=-3)), (2.95, dict(x=-1, y=2, z=0, yaw=.3, pitch=.4, roll=.8)), (3.10, REST)],
        hands=dict(left=[*swap["left"], (2.08, on("charge", "bolt"), dict(arc=(-91, 57, 81), loose=.15)), (2.29, on("charge", "bolt")),
                         (2.40, on("charge", None, off=(9, 20, -103), turn=(0, -8, 0)), dict(arc=(-42, 8, 16), loose=.13)), (2.62, on("support", None, off=(89, -63, -30), fingers_like="open"), dict(arc=(-128, 58, 35))), (2.84, "support", dict(arc=(-20, -20, 0), loose=1)), (3.10, "support")],
                   right=[(0, "grip"), (.16, "safe"), (2.70, "safe"), (2.90, "grip")]),
        events=[*swap["events"], (2.27, "bolt-back"), (2.34, "bolt-home"), (2.84, "grab"), (2.90, "ready")])
    shot = fire(17, dict(bolt=[(0, {}), (.008, {}), (.040, dict(z=-96)), (.050, dict(z=-96)), (.088, dict(z=0))], trigger=[(0, dict(pitch=13)), (.07, dict(pitch=13)), (.12, dict(pitch=0))]), dict(trigger=(0, 172, -112)))
    return {"reload": reload, "reload-empty": empty, "fire": shot, "draw": draw(.50), "inspect": inspect()}


def m4a1s():
    """Magazine out, magazine in. When empty the bolt is locked back, and the palm on the bolt catch
    lets it fly home."""
    M, OPEN = "magazine", dict(z=-88)
    swap = dict(
        weapon=[(0, {}), (.28, dict(x=-46, y=58, z=-40, yaw=9, pitch=14, roll=-27)), (.44, dict(y=64, pitch=16, roll=-29)), (.56, dict(y=53, pitch=13, roll=-25)), (1.10, dict(x=-50, y=57, z=-42, pitch=15, roll=-30)),
                (1.42, dict(y=53, pitch=14, roll=-29)), (1.52, dict(y=68, pitch=17, roll=-24)), (1.64, dict(y=58, pitch=14, roll=-20))],
        parts=dict(magazine=[(0, {}), (.42, {}), (.58, dict(y=-62, z=-6)), (.82, dict(y=-350, z=-60, x=50, pitch=-14)), (1.02, dict(y=-390, z=-60, x=50, pitch=-14)), (1.34, dict(y=-74, z=-8, x=3, pitch=-3)), (1.52, dict(y=0, z=0, x=0, pitch=0))],
                   catch=[(0, {}), (.36, {}), (.41, dict(x=2.4)), (.56, dict(x=2.4)), (.62, dict(x=0))]),
        left=[(0, "support"), (.05, "support"), (.36, on(M, M), dict(arc=(-59, -25, 46), loose=.6)), (1.58, on(M, M))],
        events=[(.40, "magazine-release"), (.56, "magazine-out"), (1.34, "magazine-hook"), (1.52, "magazine-in")])
    reload = dict(
        length=2.50, parts=swap["parts"],
        weapon=[*swap["weapon"], (2.12, dict(x=3, y=-6, z=4, yaw=-1, pitch=-1.4, roll=-2)), (2.30, dict(x=-1, y=1.4, z=0, yaw=.2, pitch=.3, roll=.5)), (2.50, REST)],
        hands=dict(left=[*swap["left"], (2.12, "support", dict(arc=(-50, -46, 70), loose=.69)), (2.50, "support")], right=[(0, "grip"), (.16, "safe"), (2.10, "safe"), (2.30, "grip")]),
        events=[*swap["events"], (2.12, "grab"), (2.30, "ready")])
    empty = dict(
        length=3.00,
        weapon=[*swap["weapon"], (1.98, dict(x=-20, y=28, z=-20, yaw=8, pitch=11, roll=-14)), (2.07, dict(x=-10, y=27, yaw=4.5, pitch=10.5, roll=-9)), (2.20, dict(x=-14, y=24, yaw=5, pitch=9, roll=-10)),
                (2.62, dict(x=3, y=-6, z=4, yaw=-1, pitch=-1.4, roll=-2)), (2.80, dict(x=-1, y=1.4, z=0, yaw=.2, pitch=.3, roll=.5)), (3.00, REST)],
        parts=dict(swap["parts"], bolt=[(0, OPEN), (2.055, OPEN), (2.095, dict(z=0))], **{"bolt-catch": [(0, dict(x=1.4)), (2.03, dict(x=1.4)), (2.06, dict(x=-1.2)), (2.16, dict(x=0))]}),
        hands=dict(left=[*swap["left"], (2.05, "slap", dict(arc=(-80, 10, 10), loose=.9)), (2.13, "slap"), (2.62, "support", dict(arc=(-38, -25, 10), loose=.66)), (3.00, "support")],
                   right=[(0, "grip"), (.16, "safe"), (2.60, "safe"), (2.80, "grip")]),
        events=[*swap["events"], (2.06, "bolt-release"), (2.095, "bolt-home"), (2.62, "grab"), (2.80, "ready")])
    trigger = [(0, dict(pitch=13)), (.06, dict(pitch=13)), (.11, dict(pitch=0))]
    shot, last = (fire(12, dict(bolt=[(0, {}), (.008, {}), (.038, OPEN), *home], trigger=trigger, **more), dict(trigger=(0, 146, -170)), length=.24)
                  for home, more in (([(.047, OPEN), (.082, dict(z=0))], {}), ([(.24, OPEN)], {"bolt-catch": [(0, {}), (.036, {}), (.050, dict(x=1.4))]})))
    last["events"].append((.05, "bolt-lock"))
    return {"reload": reload, "reload-empty": empty, "fire": shot, "fire-last": last, "draw": draw(.45), "inspect": inspect(far=-170)}


def mp5():
    """The magazine swaps. When empty, the handle first goes back and up into its notch, and a slap
    sends the bolt home at the end."""
    M, BACK = "magazine", dict(z=-84)

    def swap(t):
        """Magazine out and in, starting at t. Returns the weapon, part and hand keys and the events."""
        weapon = [(t - .04, dict(x=-64, y=84, z=-46, yaw=9, pitch=17, roll=-29)), (t + .12, dict(y=72, pitch=14, roll=-26)), (t + .60, dict(x=-68, y=78, z=-48, pitch=17, roll=-31)), (t + .92, dict(y=73, pitch=15, roll=-28)),
                  (t + 1.04, dict(y=90, pitch=18, roll=-23)), (t + 1.16, dict(x=-60, y=74, z=-42, yaw=5, pitch=13, roll=-17))]
        parts = dict(release=[(0, {}), (t - .04, {}), (t, dict(pitch=-10)), (t + .14, dict(pitch=-10)), (t + .20, dict(pitch=0))],
                     magazine=[(0, {}), (t, {}), (t + .14, dict(y=-58, z=-8, pitch=4)), (t + .36, dict(y=-350, z=-50, x=50, pitch=-14)), (t + .54, dict(y=-390, z=-50, x=50, pitch=-14)),
                               (t + .86, dict(y=-72, z=-10, x=3, pitch=4)), (t + 1.04, dict(y=0, z=0, x=0, pitch=0))])
        left = [(t, on(M, M), dict(arc=(-52, -30, 13), loose=.76)), (t + 1.08, on(M, M))]
        return weapon, parts, left, [(t, "magazine-release"), (t + .14, "magazine-out"), (t + .86, "magazine-hook"), (t + 1.04, "magazine-in")]

    about = dict(charge=(0, 252.3, 212), release=(0, 146.6, 64.8), magazine=(0, 156, 95))
    weapon, parts, left, events = swap(.32)
    reload = dict(
        length=2.08, about=about, parts=parts,
        weapon=[(0, {}), *weapon, (1.78, dict(x=3, y=-6, z=4, yaw=.8, pitch=-1.2, roll=1)), (1.92, dict(x=-1, y=1.4, z=0, yaw=-.2, pitch=.3, roll=-.4)), (2.08, REST)],
        hands=dict(left=[(0, "support"), (.03, "support"), *left, (1.80, "support", dict(arc=(-46, -35, 24), loose=.6)), (2.08, "support")], right=[(0, "grip"), (.16, "safe"), (1.72, "safe"), (1.90, "grip")]),
        events=[*events, (1.80, "grab"), (1.90, "ready")])
    weapon, parts, left, events = swap(.75)
    empty = dict(
        length=2.80, about=about,
        weapon=[(0, {}), (.28, dict(x=-30, y=20, z=-34, yaw=-4, pitch=6, roll=-6)), (.41, dict(x=-32, y=14, z=-16, yaw=-3, pitch=8, roll=-4)), (.50, dict(x=-32, y=18, z=-24, pitch=7, roll=-9)), *weapon,
                (2.12, dict(x=-30, y=30, z=-30, yaw=-4, pitch=7, roll=-4)), (2.21, dict(y=14, pitch=2, roll=-1)), (2.32, dict(x=-20, y=20, z=-16, yaw=-2, pitch=5, roll=-3)), (2.56, dict(x=3, y=-6, z=4, yaw=.8, pitch=-1.2, roll=1)), (2.80, REST)],
        parts=dict(parts, charge=[(0, {}), (.29, {}), (.42, BACK), (.49, dict(z=-86, roll=-34)), (2.15, dict(z=-86, roll=-34)), (2.175, dict(z=-84, roll=0)), (2.22, dict(z=0))],
                   bolt=[(0, {}), (.30, {}), (.42, dict(z=-84)), (2.175, dict(z=-84)), (2.22, dict(z=0))]),
        hands=dict(left=[(0, "support"), (.03, "support"), (.26, on("charge", "charge"), dict(arc=(-87, -18, -2), loose=.98)), (.50, on("charge", "charge")), (.57, on("charge", None, off=(26, 10, -80), turn=(0, 0, 0))), *left,
                         (2.09, on("slap", None, off=(14, 44, -78), turn=(0, 0, 0)), dict(arc=(-77, 32, 36), loose=.6)), (2.175, on("slap", None, off=(4, -6, -78), turn=(0, 0, 0))), (2.25, on("slap", None, off=(78, -28, -60), turn=(0, 0, 0)), dict(arc=(3, 17, 0), loose=.46)), (2.40, on("support", None, off=(73, -56, -30), fingers_like="open"), dict(arc=(-22, 18, -29), loose=.9)),
                         (2.56, "support", dict(arc=(-20, -20, 0), loose=.35)), (2.80, "support")],
                   right=[(0, "grip"), (.16, "safe"), (2.40, "safe"), (2.60, "grip")]),
        events=[(.42, "bolt-back"), (.49, "bolt-lock"), *events, (2.16, "bolt-slap"), (2.22, "bolt-home"), (2.56, "grab"), (2.60, "ready")])
    shot = fire(9, dict(bolt=[(0, {}), (.008, {}), (.030, dict(z=-80)), (.036, dict(z=-80)), (.062, dict(z=0))], trigger=[(0, dict(pitch=13)), (.05, dict(pitch=13)), (.09, dict(pitch=0))]), dict(trigger=(0, 141, 2)), length=.20, eject=.028)
    return {"reload": reload, "reload-empty": empty, "fire": shot, "draw": draw(.35), "inspect": inspect(far=-150, left=72, right=-130)}


def r870():
    """Shells go in one at a time from below. The pump throws the empty out and brings the next one up."""
    PUMP = on("support", "pump")
    HELD, IN = on("load", "shell"), lambda y, z: on("load", None, off=(2, y, z), turn=(0, 0, 0))
    AWAY = dict(x=70, y=-330, z=-150, pitch=-20)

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
        weapon=[(0, {}), (.03, dict(z=30, y=6, pitch=4.4, yaw=-.9, roll=-2.4)), (.09, dict(z=17, y=8, pitch=5.4, yaw=.2, roll=1.2)), *body, (.72, dict(x=1, y=-1.5, z=2, pitch=.3, yaw=0, roll=.6)), (.88, REST)],
        parts=dict(pump=slide, bolt=bolt, lifter=lift, trigger=trigger), about=dict(trigger=(0, 118, -147), lifter=(0, 122, -92)),
        hands=dict(left=[(0, PUMP), (.88, PUMP)], right=follow(trigger)), events=[(0, "shot"), (.24, "pump-back"), (.35, "eject"), (.53, "pump-home"), (.72, "ready")])

    # Between shells the gun stays tipped over, with the next shell in the hand below the picture.
    TILT = dict(x=-58, y=52, z=-40, yaw=16, pitch=17, roll=-42)
    LIFTED, about = dict(pitch=-14), dict(lifter=(0, 122, -92))
    start = dict(
        length=.35, about=about, weapon=[(0, {}), (.28, dict(TILT, y=54, roll=-43)), (.35, TILT)],
        parts=dict(shell=[(0, {}), (.10, {}), (.11, AWAY)], lifter=[(0, {}), (.2, {}), (.3, LIFTED)]),
        hands=dict(left=[(0, PUMP), (.02, PUMP), (.35, HELD, dict(arc=(-33, -59, 3), loose=.6))], right=[(0, "grip"), (.2, "safe")]), events=[])
    one = dict(
        length=.48, about=about, weapon=[(0, TILT), (.15, TILT), (.21, dict(y=56, pitch=18.2, roll=-40)), (.30, dict(y=59, z=-44, pitch=19, roll=-41)), (.46, TILT)],
        parts=dict(shell=[(0, AWAY), (.14, dict(x=4, y=-50, z=-112, pitch=-12)), (.20, dict(x=0, y=-24, z=-98, pitch=-9)), (.28, dict(x=0, y=-2, z=-62, pitch=0)), (.32, dict(x=0, y=0, z=0, pitch=0)), (.45, dict(x=0, y=0, z=0, pitch=0)), (.46, AWAY)], lifter=[(0, LIFTED)]),
        hands=dict(left=[(0, HELD), (.18, HELD), (.30, IN(-26, -72), dict(arc=(-17, 4, 7), loose=.55)), (.33, IN(-32, -74), dict(loose=.55)), (.48, on("load", "shell", when=0), dict(arc=(-14, 0, 0)))], right=[(0, "safe")]),
        events=[(.20, "shell-port"), (.30, "shell-in"), (.48, "ready")])
    done = dict(
        length=.60, about=about, weapon=[(0, TILT), (.36, dict(x=3, y=-6, z=4, yaw=-1, pitch=-1.2, roll=3)), (.48, dict(x=-1, y=1, z=0, yaw=0, pitch=.2, roll=-.5)), (.60, REST)],
        parts=dict(shell=[(0, AWAY), (.30, AWAY), (.31, dict(x=0, y=0, z=0, pitch=0))], lifter=[(0, LIFTED), (.12, dict(pitch=0))]),
        hands=dict(left=[(0, HELD), (.34, PUMP, dict(arc=(-40, -30, 0), loose=.6)), (.60, PUMP)], right=[(0, "safe"), (.14, "safe"), (.34, "grip"), (.60, "grip")]), events=[(.34, "grab")])
    slide, bolt, lift, rock = rack(.26)
    pumped = dict(
        length=.90, about=about, weapon=[(0, TILT), (.24, dict(x=-10, y=12, z=-10, yaw=3, pitch=4, roll=-6)), *rock, (.74, dict(x=1, y=-2, z=2, yaw=0, pitch=.2, roll=.5)), (.90, REST)],
        parts=dict(shell=[(0, AWAY), (.20, AWAY), (.21, dict(x=0, y=0, z=0, pitch=0))], pump=slide, bolt=bolt, lifter=[(0, LIFTED), (.1, dict(pitch=0)), *lift]),
        hands=dict(left=[(0, HELD), (.24, PUMP, dict(arc=(-40, -30, 0), loose=.6)), (.90, PUMP)], right=[(0, "safe"), (.52, "safe"), (.72, "grip"), (.90, "grip")]),
        events=[(.28, "pump-back"), (.55, "pump-home")])
    return {"reload-start": start, "reload": one, "reload-end": done, "reload-end-empty": pumped, "fire": shot, "draw": draw(.50), "inspect": inspect(far=-170, left=66, right=-140)}


def deagle():
    """The magazine drops free and a fresh one is pushed home. When empty the slide is locked back, and
    a short overhand tug lets it go."""
    M, OUT, OPEN = "magazine", dict(x=60, y=-330, z=-130, pitch=-12), dict(z=-50)
    HAND = on("slide", "slide")
    swap = dict(
        weapon=[(0, {}), (.20, dict(x=-28, y=56, z=-20, yaw=8, pitch=14, roll=-18)), (.32, dict(x=-30, y=64, pitch=17, roll=-21)), (.74, dict(x=-32, y=60, z=-24, yaw=9, pitch=15, roll=-24)), (1.04, dict(y=56, pitch=14, roll=-22)),
                (1.14, dict(y=72, pitch=17, roll=-18))],
        parts=dict(magazine=[(0, {}), (.22, {}), (.30, dict(y=-46, z=-12)), (.47, dict(y=-330, z=-86, pitch=-10)), (.48, OUT), (.66, OUT), (.97, dict(x=6, y=-96, z=-26, pitch=-3)), (1.05, dict(x=0, y=-52, z=-13.6, pitch=0)), (1.14, dict(y=0, z=0))],
                   release=[(0, {}), (.16, {}), (.20, dict(x=-1.6)), (.32, dict(x=-1.6)), (.36, dict(x=0))]),
        left=[(0, "support"), (.08, "support"), (.36, dict(OFFSCREEN), dict(arc=(-40, -10, 0), loose=.6)), (.57, on(M, M)), (1.16, on(M, M))],
        events=[(.20, "magazine-release"), (.28, "magazine-out"), (1.05, "magazine-hook"), (1.14, "magazine-in")])
    about = dict(hammer=(0, 110, -104), safety=(0, 0, 0))
    reload = dict(
        length=1.90, about=about, parts=swap["parts"],
        weapon=[*swap["weapon"], (1.26, dict(y=52, z=-18, pitch=12, roll=-12)), (1.58, dict(x=3, y=-5, z=4, yaw=-1, pitch=-1.4, roll=-2)), (1.73, dict(x=-1, y=1.2, z=0, yaw=.2, pitch=.4, roll=.5)), (1.90, REST)],
        hands=dict(left=[*swap["left"], (1.58, "support", dict(arc=(-46, -20, 0), loose=.7)), (1.90, "support")], right=[(0, "grip"), (.14, "safe"), (1.50, "safe"), (1.70, "grip")]),
        events=[*swap["events"], (1.58, "grab"), (1.70, "ready")])
    slide = [(0, OPEN), (1.50, OPEN), (1.57, dict(z=-54)), (1.59, dict(z=-54)), (1.625, dict(z=0))]
    empty = dict(
        length=2.20, about=about, parts=dict(swap["parts"], slide=slide, safety=slide, hammer=[(0, dict(pitch=34)), (1.605, dict(pitch=34)), (1.65, dict(pitch=0))]),
        weapon=[*swap["weapon"], (1.25, dict(y=54, z=-20, pitch=12, roll=-13)), (1.46, dict(x=-44, y=26, z=-24, yaw=10, pitch=4, roll=14)), (1.58, dict(x=-42, y=21, z=-6, yaw=9, pitch=7, roll=16)),
                (1.64, dict(x=-44, y=26, z=-28, yaw=9, pitch=1, roll=13)), (1.92, dict(x=3, y=-5, z=4, yaw=-1, pitch=-1.4, roll=-2)), (2.05, dict(x=-1, y=1.2, z=0, yaw=.2, pitch=.4, roll=.5)), (2.20, REST)],
        elbows=dict(left=[(0, {}), (1.16, {}), (1.44, dict(x=-190, y=150, z=-130)), (1.72, dict(x=-190, y=150, z=-130)), (1.96, dict(x=0, y=0, z=0)), (2.20, REST)]),
        hands=dict(left=[*swap["left"], (1.46, HAND, dict(arc=(-107, -24, 2), loose=1)), (1.58, HAND), (1.68, on("slide", None, off=(20, 26, -76), turn=(0, 0, 0)), dict(loose=.6)), (1.94, "support", dict(arc=(-60, 0, 20), loose=.83)), (2.20, "support")],
                   right=[(0, "grip"), (.14, "safe"), (1.80, "safe"), (2.00, "grip")]),
        events=[*swap["events"], (1.57, "slide-back"), (1.625, "slide-home"), (1.94, "grab"), (2.00, "ready")])
    trigger, turns = [(0, dict(pitch=13)), (.07, dict(pitch=13)), (.12, dict(pitch=0))], dict(about, trigger=(0, 104, -26))

    def shot(slide, hammer, more=()):
        clip = fire(24, dict(slide=slide, safety=slide, hammer=[(0, {}), (.012, {}), (.040, dict(pitch=34)), *hammer], trigger=trigger), turns, length=.38, eject=.046, climb=2.9)
        clip["events"] += more
        return clip

    back = [(0, {}), (.010, {}), (.050, dict(z=-54))]
    once = shot([*back, (.066, dict(z=-54)), (.115, dict(z=0))], [(.09, dict(pitch=34)), (.13, dict(pitch=0))])
    last = shot([*back, (.075, OPEN)], [], [(.075, "slide-lock")])
    look = inspect(far=-70, left=40, right=-86, drop=-14)
    look["hands"]["left"] = [(0, "support"), (.05, "support"), (.55, dict(OFFSCREEN), dict(arc=(-30, -20, 0), loose=.5)), (4.1, dict(OFFSCREEN)), (4.72, "support", dict(arc=(-40, 0, 0), loose=.8)), (5.0, "support")]
    return {"reload": reload, "reload-empty": empty, "fire": once, "fire-last": last, "draw": draw(.28), "inspect": look}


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
