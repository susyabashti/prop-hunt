"""What happens in each first-person clip, second by second. Read by clips.py.

VIEW: the resting pose, given as where the eye is in the weapon's own axes (mm) and where it looks
(yaw, pitch, roll), plus where the elbows are in view space. fov is vertical, in degrees.

A clip has a length and tracks of (time, key):
  weapon  shifts (x right, y up, z back, mm) and turns (yaw left, pitch up, roll left, degrees)
          around the pistol grip, in view space
  parts   the same for a moving part, in the weapon's space (+x left, +y up, +z to the muzzle)
  hands   a grip by name, or a grip on a moving part, or a free pose in view space.
          A third entry shapes the way there: arc swings wide, loose opens the fingers mid-way.
  events  moments the game answers with sound, smoke, brass or an ammo count.
"""
from roster.holds import FREE

OFFSCREEN = dict(at=(-150, -330, -200), palm=(.5, .8, -.2), fingers=(.1, .2, -1), angles=FREE["curled"])

VIEW = {
    "ak-47": dict(fov=37.8, eye=(130.5, 278.7, -365), turn=(175.53, -6.746, 2.629), elbows=dict(left=(-105, -400, -110), right=(230, -300, 40))),
    "m4a1-s": dict(fov=50, eye=(158.1, 279.6, -389.5), turn=(171.6, -4.0, .6), elbows=dict(left=(-130, -400, -80), right=(230, -300, 50))),
}


def on(hold, part, **k):
    return dict(hold=hold, on=part, **k)


REST = dict(x=0, y=0, z=0, yaw=0, pitch=0, roll=0)


def fire(kick, parts, about, length=.26, eject=.034, hands=None):
    """A shot: the weapon jumps back by kick (mm), rises, dips past the start and settles."""
    k = kick / 17
    return dict(
        length=length,
        weapon=[(0, {}), (.025, dict(z=17 * k, y=2.5 * k, pitch=1.9 * k, yaw=-.5 * k, roll=-1.3 * k)), (.07, dict(z=10 * k, y=3 * k, pitch=2.2 * k, yaw=.15 * k, roll=.7 * k)),
                (.58 * length, dict(z=-1.6 * k, y=-.6 * k, pitch=-.35 * k, yaw=0, roll=.1 * k)), (length, REST)],
        parts=parts, about=about, hands=hands or dict(left=[(0, "support")], right=[(0, "grip")]), events=[(0, "shot"), *([(eject, "eject")] if eject else [])])


def raised(length=.95):
    """Weapon track of a draw: up from below the frame, past its place, and back."""
    k = length / .95
    return [(0, dict(x=90, y=-330, z=70, yaw=-14, pitch=-46, roll=24)), (.30 * k, dict(x=20, y=-90, z=20, yaw=6, pitch=-9, roll=14)), (.52 * k, dict(x=-6, y=12, z=-6, yaw=2, pitch=4, roll=-5)),
            (.70 * k, dict(x=1, y=-4, z=5, yaw=-.4, pitch=-1, roll=1.6)), (length, REST)]


def draw():
    return dict(
        length=.95, weapon=raised(),
        hands=dict(left=[(0, dict(OFFSCREEN)), (.20, dict(OFFSCREEN)), (.56, "support", dict(arc=(-40, 0, 0), loose=.8)), (.95, "support")], right=[(0, "safe"), (.60, "safe"), (.80, "grip"), (.95, "grip")]),
        events=[(.56, "grab"), (.80, "ready")])


def inspect(far=-190, left=62, right=-150, drop=0):
    """Turn the weapon to show one side, then the other. far: how much further away it is held."""
    return dict(
        length=5.0,
        weapon=[(0, {}), (.75, dict(x=left - 52, y=62 + drop, z=far, yaw=50, pitch=9, roll=12)), (1.1, dict(x=left - 40, y=66 + drop, z=far - 10, yaw=57, pitch=10, roll=16)), (2.0, dict(x=left - 32, y=72 + drop, z=far - 15, yaw=50, pitch=12, roll=28)),
                (2.75, dict(x=right, y=66 + drop, z=far, yaw=-40, pitch=8, roll=-14)), (3.1, dict(x=right - 8, y=70 + drop, z=far - 10, yaw=-52, pitch=9, roll=-16)), (4.0, dict(x=right - 10, y=74 + drop, z=far - 5, yaw=-46, pitch=13, roll=-24)),
                (4.7, dict(x=3, y=-6, z=4, yaw=1, pitch=-1.4, roll=-2)), (5.0, REST)],
        hands=dict(left=[(0, "support")], right=[(0, "grip"), (.25, "safe"), (4.6, "safe"), (4.85, "grip"), (5.0, "grip")]),
        events=[(4.7, "ready")])


def ak47():
    ready = [(0, "grip"), (.16, "safe"), (2.42, "safe"), (2.6, "grip")]
    mag = [(0, {}), (.40, {}), (.54, dict(pitch=-24, y=-2)), (.60, dict(pitch=-26, y=-10)), (.86, dict(pitch=-40, y=-330, z=-60, x=60)), (1.02, dict(pitch=-40, y=-390, z=-60, x=60)),
           (1.34, dict(pitch=-28, y=-60, z=6, x=4)), (1.44, dict(pitch=-24, y=-3, x=0, z=0)), (1.48, dict(pitch=-24, y=0)), (1.60, dict(pitch=0))]
    reload = dict(
        length=2.75,
        weapon=[(0, {}), (.30, dict(x=-34, y=26, z=-30, yaw=7, pitch=11, roll=-20)), (.44, dict(pitch=11, roll=-22)), (.54, dict(y=30, pitch=13, roll=-19)), (.70, dict(y=22, pitch=12, roll=-22)),
                (1.10, dict(x=-38, y=24, pitch=13, roll=-24)), (1.44, dict(y=22, pitch=12, roll=-23)), (1.60, dict(y=34, pitch=15, roll=-17)), (1.70, dict(y=30, pitch=13, roll=-10)),
                (1.96, dict(x=-60, y=20, z=-20, yaw=12, pitch=6, roll=34)), (2.10, dict(x=-56, y=12, z=2, yaw=10, pitch=8, roll=37)), (2.17, dict(x=-60, y=20, z=-26, yaw=12, pitch=4, roll=33)),
                (2.48, dict(x=4, y=-7, z=4, yaw=-1.2, pitch=-1.6, roll=-3)), (2.62, dict(x=-1, y=2, z=0, yaw=.3, pitch=.4, roll=.8)), (2.75, dict(x=0, y=0, z=0, yaw=0, pitch=0, roll=0))],
        parts=dict(magazine=mag, release=[(0, {}), (.38, {}), (.44, dict(pitch=14)), (.62, dict(pitch=14)), (.68, dict(pitch=0)), (1.52, {}), (1.57, dict(pitch=12)), (1.61, dict(pitch=0))],
                   bolt=[(0, {}), (1.97, {}), (2.10, dict(z=-92)), (2.125, dict(z=-92)), (2.165, dict(z=0))]),
        about=dict(magazine=(0, 172, 2)),
        hands=dict(left=[(0, "support"), (.06, "support"), (.36, on("magazine", "magazine"), dict(arc=(-26, -34, 0), loose=.7)), (1.64, on("magazine", "magazine")),
                         (1.96, on("charge", "bolt"), dict(arc=(-60, 46, 10), loose=.6)), (2.115, on("charge", "bolt")),
                         (2.20, on("charge", None, off=(8, 18, -104), turn=(0, -8, 0))), (2.58, "support", dict(arc=(-70, -10, 20), loose=.5)), (2.75, "support")],
                   right=ready),
        events=[(.40, "magazine-release"), (.60, "magazine-out"), (1.44, "magazine-hook"), (1.60, "magazine-in"), (2.10, "bolt-back"), (2.165, "bolt-home"), (2.60, "ready")])
    shot = fire(17, dict(bolt=[(0, {}), (.008, {}), (.040, dict(z=-96)), (.050, dict(z=-96)), (.088, dict(z=0))], trigger=[(0, dict(pitch=13)), (.07, dict(pitch=13)), (.12, dict(pitch=0))]), dict(trigger=(0, 172, -112)))
    return dict(reload=reload, fire=shot, draw=draw(), inspect=inspect())


def m4a1s():
    """Magazine out, magazine in, then the palm on the bolt catch lets the bolt fly home."""
    M = "magazine"
    reload = dict(
        length=2.6,
        weapon=[(0, {}), (.28, dict(x=-24, y=30, z=-24, yaw=6, pitch=12, roll=-22)), (.44, dict(y=34, pitch=14, roll=-24)), (.56, dict(y=24, pitch=11, roll=-20)), (1.10, dict(x=-28, y=26, z=-26, pitch=13, roll=-25)),
                (1.42, dict(y=24, pitch=12, roll=-24)), (1.52, dict(y=36, pitch=15, roll=-19)), (1.64, dict(y=32, pitch=13, roll=-17)), (1.86, dict(x=-20, y=28, z=-20, yaw=8, pitch=11, roll=-14)),
                (1.94, dict(x=-10, y=27, yaw=4.5, pitch=10.5, roll=-9)), (2.06, dict(x=-14, y=24, yaw=5, pitch=9, roll=-10)), (2.36, dict(x=3, y=-6, z=4, yaw=-1, pitch=-1.4, roll=-2)), (2.6, REST)],
        parts=dict(magazine=[(0, {}), (.42, {}), (.58, dict(y=-62, z=-6)), (.82, dict(y=-350, z=-60, x=50, pitch=-14)), (1.02, dict(y=-390, z=-60, x=50, pitch=-14)), (1.34, dict(y=-74, z=-8, x=3, pitch=-3)), (1.52, dict(y=0, z=0, x=0, pitch=0))],
                   bolt=[(0, {}), (.02, dict(z=-88)), (1.925, dict(z=-88)), (1.965, dict(z=0))],
                   catch=[(0, {}), (.36, {}), (.41, dict(x=2.4)), (.56, dict(x=2.4)), (.62, dict(x=0))],
                   **{"bolt-catch": [(0, dict(x=1.4)), (1.90, dict(x=1.4)), (1.93, dict(x=-1.2)), (2.02, dict(x=0))]}),
        hands=dict(left=[(0, "support"), (.05, "support"), (.36, on(M, M), dict(arc=(-26, -30, 0), loose=.7)), (1.56, on(M, M)), (1.92, "slap", dict(arc=(-80, 10, 10), loose=.9)), (1.99, "slap"),
                         (2.36, "support", dict(arc=(-40, -20, 10), loose=.6)), (2.6, "support")],
                   right=[(0, "grip"), (.16, "safe"), (2.2, "safe"), (2.4, "grip")]),
        events=[(.40, "magazine-release"), (.56, "magazine-out"), (1.34, "magazine-hook"), (1.52, "magazine-in"), (1.93, "bolt-release"), (1.965, "bolt-home"), (2.40, "ready")])
    shot = fire(12, dict(bolt=[(0, {}), (.008, {}), (.036, dict(z=-88)), (.044, dict(z=-88)), (.076, dict(z=0))], trigger=[(0, dict(pitch=13)), (.06, dict(pitch=13)), (.11, dict(pitch=0))]), dict(trigger=(0, 146, -170)), length=.24)
    return dict(reload=reload, fire=shot, draw=draw(), inspect=inspect(far=-170))


MOVES = {"ak-47": ak47(), "m4a1-s": m4a1s()}
