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
}


def on(hold, part, **k):
    return dict(hold=hold, on=part, **k)


def ak47():
    held = [(0, "support")]
    grip = [(0, "grip")]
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
    fire = dict(
        length=.26,
        weapon=[(0, {}), (.025, dict(z=11, y=1.5, pitch=1.3, yaw=-.35, roll=-.9)), (.07, dict(z=6, y=1.6, pitch=1.5, yaw=.1, roll=.5)), (.15, dict(z=-1.2, y=-.4, pitch=-.25, yaw=0, roll=.1)), (.26, dict(z=0, y=0, pitch=0, yaw=0, roll=0))],
        parts=dict(bolt=[(0, {}), (.008, {}), (.040, dict(z=-96)), (.050, dict(z=-96)), (.088, dict(z=0))], trigger=[(0, dict(pitch=13)), (.07, dict(pitch=13)), (.12, dict(pitch=0))]),
        about=dict(trigger=(0, 172, -112)),
        hands=dict(left=held, right=grip), events=[(0, "shot"), (.034, "eject")])
    draw = dict(
        length=.95,
        weapon=[(0, dict(x=90, y=-330, z=70, yaw=-14, pitch=-46, roll=24)), (.30, dict(x=20, y=-90, z=20, yaw=6, pitch=-9, roll=14)), (.52, dict(x=-6, y=12, z=-6, yaw=2, pitch=4, roll=-5)), (.70, dict(x=1, y=-4, z=5, yaw=-.4, pitch=-1, roll=1.6)), (.95, dict(x=0, y=0, z=0, yaw=0, pitch=0, roll=0))],
        hands=dict(left=[(0, dict(OFFSCREEN)), (.20, dict(OFFSCREEN)), (.56, "support", dict(arc=(-40, 0, 0), loose=.8)), (.95, "support")], right=[(0, "safe"), (.60, "safe"), (.80, "grip"), (.95, "grip")]),
        events=[(.56, "grab"), (.80, "ready")])
    inspect = dict(
        length=5.0,
        weapon=[(0, {}), (.75, dict(x=-150, y=70, z=-150, yaw=52, pitch=10, roll=14)), (1.1, dict(x=-158, y=74, z=-150, yaw=58, pitch=11, roll=18)), (2.0, dict(x=-150, y=78, z=-150, yaw=50, pitch=13, roll=30)),
                (2.75, dict(x=-120, y=66, z=-170, yaw=-34, pitch=12, roll=-24)), (3.1, dict(x=-116, y=70, z=-176, yaw=-42, pitch=14, roll=-30)), (4.0, dict(x=-122, y=74, z=-170, yaw=-36, pitch=20, roll=-42)),
                (4.7, dict(x=3, y=-6, z=4, yaw=1, pitch=-1.4, roll=-2)), (5.0, dict(x=0, y=0, z=0, yaw=0, pitch=0, roll=0))],
        hands=dict(left=[(0, "support")], right=[(0, "grip"), (.25, "safe"), (4.6, "safe"), (4.85, "grip"), (5.0, "grip")]),
        events=[(4.7, "ready")])
    return dict(reload=reload, fire=fire, draw=draw, inspect=inspect)


MOVES = {"ak-47": ak47()}
