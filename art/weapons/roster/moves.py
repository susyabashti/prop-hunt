"""What happens in each first-person clip, second by second. Read by clips.py.

VIEW: the resting pose, given as where the eye is in the weapon's own axes (mm) and where it looks
(yaw, pitch, roll), plus where the elbows are in view space. fov is vertical, in degrees.

A clip has a length and tracks of (time, key):
  weapon  shifts (x right, y up, z back, mm) and turns (yaw left, pitch up, roll left, degrees)
          around the pistol grip, in view space
  parts   the same for a moving part, in the weapon's space (+x left, +y up, +z to the muzzle)
  hands   a grip by name, or a grip on a moving part, or a free pose in view space.
          A third entry shapes the way there: arc swings wide, loose opens the fingers mid-way.
  elbows  shifts of an elbow in view space, for when an arm would cross the picture
  events  moments the game answers with sound, smoke, brass or an ammo count.
"""
from roster.holds import FREE

OFFSCREEN = dict(at=(-150, -330, -200), palm=(.5, .8, -.2), fingers=(.1, .2, -1), angles=FREE["curled"])

VIEW = {
    "remington-870": dict(fov=50, eye=(165, 250, -410), turn=(174.0, -5, 2), elbows=dict(left=(-190, -380, -100), right=(260, -300, 50))),
    "mallet": dict(fov=50, eye=(250, 189, -313), turn=(153.1, 17.7, -17.3), elbows=dict(left=(-170, -380, -60), right=(270, -430, -40))),
    "karambit": dict(fov=50, eye=(-199, -123, 122), turn=(-75.8, 33.2, -162.2), elbows=dict(left=(-170, -380, -60), right=(260, -420, -60))),
    "desert-eagle": dict(fov=50, eye=(170, 235, -400), turn=(175.2, -4.5, 1), elbows=dict(left=(-170, -380, -60), right=(240, -360, 40))),
    "mp5": dict(fov=50, eye=(215, 322, -425), turn=(175.0, -4.5, 6.0), elbows=dict(left=(-100, -400, -100), right=(260, -300, 50))),
    "ak-47": dict(fov=37.8, eye=(130.5, 278.7, -365), turn=(175.53, -6.746, 2.629), elbows=dict(left=(-105, -400, -110), right=(230, -300, 40))),
    "m4a1-s": dict(fov=50, eye=(158.1, 279.6, -389.5), turn=(171.6, -4.0, .6), elbows=dict(left=(-130, -400, -80), right=(230, -300, 50))),
}


def on(hold, part, **k):
    return dict(hold=hold, on=part, **k)


REST = dict(x=0, y=0, z=0, yaw=0, pitch=0, roll=0)


def fire(kick, parts, about, length=.26, eject=.034, hands=None, climb=1.0):
    """A shot: the weapon jumps back by kick (mm), rises, dips past the start and settles.
    climb: how much harder than a rifle it rises, for a pistol with nothing behind it."""
    k, c = kick / 17, kick / 17 * climb
    return dict(
        length=length,
        weapon=[(0, {}), (.025, dict(z=17 * k, y=2.5 * c, pitch=1.9 * c, yaw=-.5 * k, roll=-1.3 * k)), (.07, dict(z=10 * k, y=3 * c, pitch=2.2 * c, yaw=.15 * k, roll=.7 * k)),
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


def mp5():
    """Handle back and up into its notch, magazine out and in, then a slap sends the bolt home."""
    M, BACK = "magazine", dict(z=-84)
    reload = dict(
        length=2.9,
        weapon=[(0, {}), (.30, dict(x=-30, y=20, z=-34, yaw=-4, pitch=6, roll=-6)), (.42, dict(x=-32, y=14, z=-16, yaw=-3, pitch=8, roll=-4)), (.52, dict(x=-32, y=18, z=-24, pitch=7, roll=-9)),
                (.74, dict(x=-26, y=34, z=-30, yaw=4, pitch=14, roll=-20)), (.90, dict(y=24, pitch=11, roll=-17)), (1.40, dict(x=-28, y=28, z=-30, pitch=14, roll=-21)), (1.74, dict(y=24, pitch=12, roll=-19)),
                (1.84, dict(y=38, pitch=15, roll=-15)), (1.98, dict(y=30, z=-28, yaw=-2, pitch=9, roll=-8)), (2.20, dict(x=-30, y=30, z=-30, yaw=-4, pitch=7, roll=-4)), (2.29, dict(y=14, pitch=2, roll=-1)),
                (2.40, dict(x=-20, y=20, z=-16, yaw=-2, pitch=5, roll=-3)), (2.68, dict(x=3, y=-6, z=4, yaw=.8, pitch=-1.2, roll=1)), (2.9, REST)],
        parts=dict(charge=[(0, {}), (.30, {}), (.44, BACK), (.52, dict(z=-86, roll=-34)), (2.23, dict(z=-86, roll=-34)), (2.255, dict(z=-84, roll=0)), (2.30, dict(z=0))],
                   bolt=[(0, {}), (.31, {}), (.44, dict(z=-84)), (2.255, dict(z=-84)), (2.30, dict(z=0))],
                   release=[(0, {}), (.76, {}), (.80, dict(pitch=-10)), (.94, dict(pitch=-10)), (1.0, dict(pitch=0))],
                   magazine=[(0, {}), (.80, {}), (.94, dict(y=-58, z=-8, pitch=4)), (1.16, dict(y=-350, z=-50, x=50, pitch=-14)), (1.34, dict(y=-390, z=-50, x=50, pitch=-14)),
                             (1.66, dict(y=-72, z=-10, x=3, pitch=4)), (1.84, dict(y=0, z=0, x=0, pitch=0))]),
        about=dict(charge=(0, 252.3, 212), release=(0, 146.6, 64.8), magazine=(0, 156, 95)),
        hands=dict(left=[(0, "support"), (.03, "support"), (.27, on("charge", "charge"), dict(arc=(-40, 20, 0), loose=.7)), (.53, on("charge", "charge")), (.60, on("charge", None, off=(26, 10, -80), turn=(0, 0, 0))),
                         (.80, on(M, M), dict(arc=(-30, -30, 0), loose=.6)), (1.88, on(M, M)), (2.17, on("slap", None, off=(14, 44, -78), turn=(0, 0, 0)), dict(arc=(-60, 30, 20), loose=.8)),
                         (2.255, on("slap", None, off=(4, -6, -78), turn=(0, 0, 0))), (2.33, on("slap", None, off=(24, -52, -70), turn=(0, 0, 0))), (2.68, "support", dict(arc=(-30, -30, 0), loose=.5)), (2.9, "support")],
                   right=[(0, "grip"), (.16, "safe"), (2.5, "safe"), (2.7, "grip")]),
        events=[(.44, "bolt-back"), (.52, "bolt-lock"), (.80, "magazine-release"), (.94, "magazine-out"), (1.66, "magazine-hook"), (1.84, "magazine-in"), (2.24, "bolt-slap"), (2.30, "bolt-home"), (2.70, "ready")])
    shot = fire(9, dict(bolt=[(0, {}), (.008, {}), (.030, dict(z=-80)), (.036, dict(z=-80)), (.062, dict(z=0))], trigger=[(0, dict(pitch=13)), (.05, dict(pitch=13)), (.09, dict(pitch=0))]), dict(trigger=(0, 141, 2)), length=.20, eject=.028)
    return dict(reload=reload, fire=shot, draw=draw(), inspect=inspect(far=-150, left=72, right=-130))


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
    shot = dict(
        length=.88,
        weapon=[(0, {}), (.03, dict(z=30, y=6, pitch=4.4, yaw=-.9, roll=-2.4)), (.09, dict(z=17, y=8, pitch=5.4, yaw=.2, roll=1.2)), *body, (.72, dict(x=1, y=-1.5, z=2, pitch=.3, yaw=0, roll=.6)), (.88, REST)],
        parts=dict(pump=slide, bolt=bolt, lifter=lift, trigger=[(0, dict(pitch=13)), (.12, dict(pitch=13)), (.18, dict(pitch=0))]), about=dict(trigger=(0, 118, -147), lifter=(0, 122, -92)),
        hands=dict(left=[(0, PUMP), (.88, PUMP)], right=[(0, "grip")]), events=[(0, "shot"), (.24, "pump-back"), (.35, "eject"), (.53, "pump-home"), (.72, "ready")])

    TILT = dict(x=-58, y=52, z=-40, yaw=16, pitch=17, roll=-42)

    def reload(shells, begin=.42, each=.56, close=.86):
        end = begin + shells * each
        body = [(0, {}), (begin * .75, TILT)]
        shell, left = [(0, {}), (.10, {}), (.11, AWAY)], [(0, PUMP), (.04, PUMP), (begin - .04, HELD, dict(arc=(-20, -60, 0), loose=.7))]
        events = []
        for i in range(shells):
            t = begin + i * each
            shell += [(t, AWAY), (t + .20, dict(x=4, y=-50, z=-112, pitch=-12)), (t + .28, dict(x=0, y=-24, z=-98, pitch=-9)), (t + .36, dict(x=0, y=-2, z=-62, pitch=0)), (t + .40, dict(x=0, y=0, z=0, pitch=0))]
            left += [(t, HELD), (t + .28, HELD), (t + .38, IN(-26, -72)), (t + .43, IN(-32, -74))]
            body += [(t + .22, TILT), (t + .29, dict(y=56, pitch=18.2, roll=-40)), (t + .38, dict(y=59, z=-44, pitch=19, roll=-41)), (t + .50, TILT)]
            events += [(t + .28, "shell-port"), (t + .38, "shell-in")]
            if i + 1 < shells:
                shell += [(t + .52, dict(x=0, y=0, z=0, pitch=0)), (t + .53, AWAY)]
                left += [(t + each - .02, HELD, dict(arc=(-10, -30, 0)))]
        t = end + .22
        slide, bolt, lift, rock = rack(t)
        left += [(t - .02, PUMP, dict(arc=(-40, -30, 0), loose=.6)), (end + close, PUMP)]
        body += [(t - .02, dict(x=-10, y=12, z=-10, yaw=3, pitch=4, roll=-6)), *rock, (end + .70, dict(x=1, y=-2, z=2, yaw=0, pitch=.2, roll=.5)), (end + close, REST)]
        return dict(length=end + close, weapon=body, parts=dict(shell=shell, pump=slide, bolt=bolt, lifter=[(0, {}), (.2, {}), (.3, dict(pitch=-14)), (end, dict(pitch=-14)), (end + .1, {}), *lift]), about=dict(lifter=(0, 122, -92)),
                    hands=dict(left=left, right=[(0, "grip"), (.2, "safe"), (end + .5, "safe"), (end + .68, "grip")]),
                    events=[*events, (t + .02, "pump-back"), (t + .29, "pump-home"), (end + .70, "ready")])

    return dict(reload=reload(4), fire=shot, draw=draw(), inspect=inspect(far=-170, left=66, right=-140))


def deagle():
    """The empty magazine drops free, a fresh one is pushed home, and the slide is racked overhand."""
    M, OUT = "magazine", dict(x=60, y=-330, z=-130, pitch=-12)
    HAND = on("slide", "slide")
    reload = dict(
        length=2.35,
        weapon=[(0, {}), (.22, dict(x=-22, y=32, z=-14, yaw=7, pitch=14, roll=-16)), (.34, dict(x=-24, y=38, pitch=17, roll=-19)), (.80, dict(x=-26, y=34, z=-18, yaw=8, pitch=15, roll=-22)), (1.12, dict(y=30, pitch=14, roll=-20)),
                (1.24, dict(y=46, pitch=17, roll=-16)), (1.36, dict(y=36, z=-16, pitch=12, roll=-12)), (1.60, dict(x=-44, y=26, z=-24, yaw=10, pitch=4, roll=14)), (1.76, dict(x=-42, y=20, z=2, yaw=9, pitch=8, roll=16)),
                (1.83, dict(x=-44, y=26, z=-26, yaw=9, pitch=1, roll=13)), (2.12, dict(x=3, y=-5, z=4, yaw=-1, pitch=-1.4, roll=-2)), (2.35, REST)],
        parts=dict(magazine=[(0, {}), (.24, {}), (.32, dict(y=-46, z=-12)), (.50, dict(y=-330, z=-86, pitch=-10)), (.51, OUT), (.72, OUT), (1.06, dict(x=6, y=-96, z=-26, pitch=-3)), (1.14, dict(x=0, y=-52, z=-13.6, pitch=0)), (1.24, dict(y=0, z=0))],
                   release=[(0, {}), (.18, {}), (.22, dict(x=-1.6)), (.34, dict(x=-1.6)), (.38, dict(x=0))],
                   slide=[(0, {}), (1.62, {}), (1.76, dict(z=-54)), (1.785, dict(z=-54)), (1.82, dict(z=0))], safety=[(0, {}), (1.62, {}), (1.76, dict(z=-54)), (1.785, dict(z=-54)), (1.82, dict(z=0))],
                   hammer=[(0, {}), (1.64, {}), (1.72, dict(pitch=34)), (1.80, dict(pitch=34)), (1.84, dict(pitch=0))]),
        about=dict(hammer=(0, 110, -104), safety=(0, 0, 0)), elbows=dict(left=[(0, {}), (1.26, {}), (1.56, dict(x=-190, y=150, z=-130)), (1.9, dict(x=-190, y=150, z=-130)), (2.2, dict(x=0, y=0, z=0)), (2.35, REST)]),
        hands=dict(left=[(0, "support"), (.10, "support"), (.40, dict(OFFSCREEN), dict(arc=(-40, -10, 0), loose=.6)), (.62, on(M, M)), (1.26, on(M, M)), (1.60, HAND, dict(arc=(-80, 40, 20), loose=.6)), (1.775, HAND),
                         (1.88, on("slide", None, off=(20, 26, -76), turn=(0, 0, 0))), (2.18, "support", dict(arc=(-60, 0, 20), loose=.6)), (2.35, "support")],
                   right=[(0, "grip"), (.16, "safe"), (1.95, "safe"), (2.12, "grip")]),
        events=[(.22, "magazine-release"), (.30, "magazine-out"), (1.14, "magazine-hook"), (1.24, "magazine-in"), (1.76, "slide-back"), (1.82, "slide-home"), (2.12, "ready")])
    travel = [(0, {}), (.010, {}), (.050, dict(z=-54)), (.066, dict(z=-54)), (.115, dict(z=0))]
    shot = fire(24, dict(slide=travel, safety=travel, hammer=[(0, {}), (.012, {}), (.040, dict(pitch=34)), (.09, dict(pitch=34)), (.13, dict(pitch=0))], trigger=[(0, dict(pitch=13)), (.07, dict(pitch=13)), (.12, dict(pitch=0))]),
                dict(trigger=(0, 104, -26), hammer=(0, 110, -104), safety=(0, 0, 0)), length=.38, eject=.046, climb=2.9)
    look = inspect(far=-70, left=40, right=-86, drop=-14)
    look["hands"]["left"] = [(0, "support"), (.05, "support"), (.55, dict(OFFSCREEN), dict(arc=(-30, -20, 0), loose=.5)), (4.1, dict(OFFSCREEN)), (4.72, "support", dict(arc=(-40, 0, 0), loose=.8)), (5.0, "support")]
    return dict(reload=reload, fire=shot, draw=draw(), inspect=look)


def karambit():
    """The knife whirls round the index finger on its ring; the other fingers open to let it pass."""
    AWAY = [(0, dict(OFFSCREEN))]
    draw_ = dict(
        length=1.0, spin=dict(about="ring", turns=[(0, dict(pitch=-760)), (.10, dict(pitch=-720)), (.66, dict(pitch=0)), (1.0, dict(pitch=0))]),
        weapon=[(0, dict(x=70, y=-300, z=40, yaw=-20, pitch=-30, roll=-30)), (.30, dict(x=-6, y=24, z=-20, yaw=6, pitch=10, roll=10)), (.60, dict(x=-10, y=18, z=-14, yaw=8, pitch=7, roll=12)), (.76, dict(x=2, y=-8, z=6, yaw=-3, pitch=-3, roll=-5)), (1.0, REST)],
        hands=dict(left=AWAY, right=[(0, "open"), (.56, "open"), (.72, "grip"), (1.0, "grip")]), events=[(.10, "whirl"), (.72, "catch"), (.76, "ready")])
    slash = dict(
        length=.50,
        weapon=[(0, {}), (.05, dict(x=46, y=34, z=8, yaw=-22, pitch=8, roll=-26)), (.15, dict(x=-120, y=34, z=-120, yaw=34, pitch=4, roll=30)), (.22, dict(x=-250, y=-20, z=-90, yaw=62, pitch=-8, roll=52)), (.36, dict(x=-60, y=-60, z=10, yaw=16, pitch=-8, roll=12)), (.50, REST)],
        hands=dict(left=AWAY, right=[(0, "grip")]), events=[(.04, "swing"), (.13, "hit"), (.46, "ready")])
    look = dict(
        length=4.6, spin=dict(about="ring", turns=[(0, {}), (2.35, {}), (3.30, dict(pitch=1080)), (4.6, dict(pitch=1080))]),
        weapon=[(0, {}), (.45, dict(x=-70, y=52, z=-20, yaw=18, pitch=14, roll=22)), (1.10, dict(x=-76, y=58, z=-26, yaw=30, pitch=20, roll=30)), (1.55, dict(x=-60, y=60, z=-20, yaw=-30, pitch=8, roll=-24)), (2.15, dict(x=-56, y=62, z=-26, yaw=-38, pitch=4, roll=-30)),
                (2.45, dict(x=-60, y=50, z=-10, yaw=6, pitch=10, roll=6)), (3.25, dict(x=-62, y=54, z=-14, yaw=10, pitch=12, roll=10)), (3.45, dict(x=-54, y=40, z=-4, yaw=4, pitch=6, roll=2)), (4.1, dict(x=2, y=-5, z=3, yaw=-1, pitch=-2, roll=-2)), (4.6, REST)],
        hands=dict(left=AWAY, right=[(0, "grip"), (2.15, "grip"), (2.40, "open"), (3.22, "open"), (3.38, "grip"), (4.6, "grip")]), events=[(2.40, "whirl"), (3.38, "catch"), (4.1, "ready")])
    return dict(fire=slash, draw=draw_, inspect=look)


def mallet():
    AWAY = [(0, dict(OFFSCREEN))]
    draw_ = dict(
        length=.90,
        weapon=[(0, dict(x=80, y=-360, z=60, yaw=-10, pitch=-50, roll=-34)), (.32, dict(x=8, y=-40, z=10, yaw=4, pitch=8, roll=-8)), (.48, dict(x=-6, y=16, z=-10, yaw=4, pitch=-9, roll=9)), (.66, dict(x=1, y=-5, z=4, yaw=-1, pitch=3, roll=-3)), (.90, REST)],
        parts=dict(ring=[(0, dict(roll=30)), (.40, dict(roll=-26)), (.60, dict(roll=16)), (.75, dict(roll=-7)), (.90, dict(roll=0))]),
        hands=dict(left=AWAY, right=[(0, "grip")]), events=[(.70, "ready")])
    swing = dict(
        length=.66,
        weapon=[(0, {}), (.10, dict(x=26, y=70, z=70, yaw=-8, pitch=38, roll=-20)), (.14, dict(x=22, y=76, z=74, yaw=-8, pitch=42, roll=-20)), (.22, dict(x=-70, y=40, z=-150, yaw=16, pitch=-34, roll=16)), (.27, dict(x=-96, y=-20, z=-170, yaw=20, pitch=-48, roll=20)),
                (.34, dict(x=-92, y=-16, z=-150, yaw=18, pitch=-43, roll=18)), (.52, dict(x=-10, y=-18, z=-10, yaw=2, pitch=-6, roll=2)), (.66, REST)],
        parts=dict(ring=[(0, {}), (.14, dict(roll=26)), (.27, dict(roll=-40)), (.40, dict(roll=22)), (.55, dict(roll=-8)), (.66, dict(roll=0))]),
        hands=dict(left=AWAY, right=[(0, "grip")]), events=[(.12, "swing"), (.23, "hit"), (.56, "ready")])
    look = dict(
        length=4.4, spin=dict(about="grip", turns=[(0, {}), (2.55, {}), (2.85, dict(y=170, pitch=-170)), (3.15, dict(y=0, pitch=-360)), (4.4, dict(y=0, pitch=-360))]),
        weapon=[(0, {}), (.50, dict(x=-56, y=30, z=-40, yaw=58, pitch=4, roll=10)), (1.15, dict(x=-60, y=36, z=-46, yaw=74, pitch=8, roll=14)), (1.65, dict(x=-60, y=30, z=-40, yaw=-20, pitch=16, roll=6)), (2.25, dict(x=-62, y=32, z=-44, yaw=-34, pitch=22, roll=2)),
                (2.50, dict(x=-60, y=-24, z=-50, yaw=-4, pitch=4, roll=8)), (2.62, dict(x=-60, y=10, z=-50, yaw=0, pitch=4, roll=8)), (3.10, dict(x=-58, y=0, z=-46, yaw=0, pitch=4, roll=8)), (3.24, dict(x=-50, y=-26, z=-40, yaw=2, pitch=-4, roll=7)), (3.9, dict(x=2, y=-6, z=3, yaw=-1, pitch=-2, roll=-2)), (4.4, REST)],
        hands=dict(left=AWAY, right=[(0, "grip"), (2.55, "grip"), (2.68, "open"), (3.08, "open"), (3.18, "grip"), (4.4, "grip")]), events=[(2.60, "toss"), (3.18, "catch"), (3.9, "ready")])
    return dict(fire=swing, draw=draw_, inspect=look)


MOVES = {"mallet": mallet(), "karambit": karambit(), "desert-eagle": deagle(), "remington-870": r870(), "mp5": mp5(), "ak-47": ak47(), "m4a1-s": m4a1s()}
