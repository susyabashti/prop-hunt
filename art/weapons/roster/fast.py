"""The reloads of a Hunter in a fight, two for each gun: `reload-fast` and `reload-rush`. Read by moves.py.

They follow film of people who do this for sport or teach it: the stock leaves the shoulder no longer than it must, the old
magazine is let fall, thrown away or knocked out, and nobody looks after it. Both take the same time, which is the one in
the match rules. The keys are those of moves.py, and two things come on top:

  spare         from when until when a second magazine is on show. The hand brings it while the old one is still in the
                weapon and knocks that one out. Its part is called `spare` and has the axes of `magazine`. At the event
                `spare` it comes into the picture, at `swap` it is home and `magazine` stands in for it again
  magazine-drop as always: the old one is on its own from here

A fall has to end a moment before the key in which the new magazine lies at the belt. A fall that ends right at that key skips it, and
the new one hangs in the air at its next place until its time comes.
"""
from roster.keys import LOOSENED, OFFSCREEN, REST, both, chambered, cocked, fetch, go_on, jump, let_go, near, on, retimed, runs, seen, settled

HOME = dict(x=0, y=0, z=0, yaw=0, pitch=0, roll=0)
NOWHERE = dict(x=0, y=0, z=0)


def quicker(clip, k):
    """The same clip with every time multiplied by k."""
    return retimed(clip, lambda t: t * k)


def ak47():
    """Fast: the new magazine comes up behind the old one, strikes the catch and sends the old one flying off its front lip.
    It goes in with the same sweep. Then the rifle is thrown over onto its left side and the handle torn back.
    Rush: the old magazine is ripped out and flung away. The left hand stays on the new one and carries the rifle by it,
    while the right hand leaves the grip and rips the handle back."""
    M, LEVEL = "magazine", dict(pitch=-47)
    BELT = lambda *at: seen("ak-47", dict(yaw=18, pitch=28, roll=-50), *at)
    wide = dict(x=-160, y=60, z=-60)
    side, over = cocked("ak-47")
    lean = lambda **k: {c: side[c] + k.get(c, 0) for c in side}
    end = [(1.92, dict(x=6, y=-11, z=-9, yaw=-1.6, pitch=-2.6, roll=-4)), (2.07, dict(x=-1.5, y=3, z=7, yaw=.4, pitch=.8, roll=1.2)), (2.35, REST)]

    KNOCK = lambda **k: on("knock", "spare", **k)
    fast = dict(
        length=2.35, about=dict(magazine=(0, 172, 2), spare=(0, 172, 2)), swings=5.2, spare=(.42, 1.12),
        weapon=[(0, {}), (.07, dict(x=5, y=7, z=-18, yaw=3, pitch=4, roll=-15)), (.20, dict(x=-10, y=38, z=-138, yaw=22, pitch=30, roll=-55)), (.29, dict(x=-2, y=30, z=-144, yaw=18, pitch=26, roll=-48)), (.54, dict(x=-4, y=31, z=-140, yaw=19, pitch=27, roll=-51)),
                (.63, dict(x=-1, y=26, z=-137, yaw=17, pitch=24, roll=-46)), (.71, dict(x=-14, y=35, z=-152, yaw=24, pitch=31, roll=-54)), (.86, dict(x=-8, y=25, z=-147, yaw=20, pitch=25, roll=-47)), (1.01, dict(x=-3, y=38, z=-138, yaw=17, pitch=30, roll=-51)), (1.09, dict(x=-8, y=33, z=-138, yaw=18, pitch=25, roll=-36)),
                (1.31, lean(roll=-4)), (1.38, lean(z=-8, roll=2)), (1.48, lean(x=5, y=-9, z=28, pitch=4, roll=7)), (1.55, lean(z=-14, pitch=-4, roll=-4)), (1.63, lean(roll=-12)), *end],
        parts=dict(magazine=[(0, {}), (.62, {}), (.645, dict(pitch=-13)), (.70, dict(pitch=-44, y=-5, z=8)), (1.085, HOME)],
                   spare=[(.42, dict(BELT(-150, -330, 60), pitch=-6, roll=-10)), (.55, dict(x=20, y=-104, z=-108, pitch=2, roll=-4)), (.625, dict(x=3, y=-54, z=-72, pitch=3, roll=0)), (.70, dict(x=2, y=-70, z=-32, pitch=-22)), (.79, dict(x=3, y=-26, z=-4, pitch=-50)), (.86, dict(LEVEL, x=0, y=0, z=0)), (.92, dict(pitch=-30)), (1.01, HOME)],
                   bolt=[(0, {}), (1.375, {}), (1.48, dict(z=-92)), *runs(1.49, dict(z=-92))],
                   release=[(0, {}), (.61, {}), (.63, dict(pitch=14)), (.72, dict(pitch=14)), (.77, dict(pitch=0)), (.96, {}), (.99, dict(pitch=12)), (1.02, dict(pitch=0))]),
        falls=dict(magazine=dict(at=.70, until=1.08, middle=(0, 90, 20), thrown=(-420, 420, -1050), spin=(430, 60, 120))),
        elbows=dict(left=[(0, {}), (.26, wide), (1.05, wide), (1.31, over), (1.55, over), (1.92, NOWHERE)]),
        hands=dict(left=[(0, "support"), (.02, "support"), (.08, near("support", None, 44, -34, 14)), (.15, near("support", None, 120, -90, 0)), (.29, dict(OFFSCREEN)), *fetch(.42, "knock", "spare"), (1.04, KNOCK()),
                         (1.10, near("knock", "spare", 60, 20, 0)), (1.18, near("charge", None, 150, 20, 40)), (1.27, near("charge", None, -40, 10, 60)), (1.36, on("charge", "bolt")), *let_go(1.485, "charge", "bolt"),
                         (1.57, near("charge", None, -46, 30, -170)), (1.70, near("support", None, 150, 40, -60)), (1.82, near("support", None, 34, -64, 0)), (1.92, "support"), (2.35, "support")],
                   right=[(0, "grip"), (.10, "safe"), (1.94, "safe"), (2.10, "grip")]),
        events=[(.38, "pouch", .5), (.42, "spare"), (.625, "magazine-knock"), (.66, "magazine-out", .5), (.70, "magazine-drop"), (.86, "magazine-hook"), (1.01, "magazine-in"), (1.12, "swap"), (1.48, "bolt-back"), (1.59, "bolt-home"), (1.92, "grab"), (1.98, "shoulder"), (2.10, "ready")])

    HOLD = on("strip", M)
    open_side = dict(x=-52, y=36, z=-150, yaw=13, pitch=11, roll=27)
    tip = lambda **k: {c: open_side[c] + k.get(c, 0) for c in open_side}
    rush = dict(
        length=2.35, about=dict(magazine=(0, 172, 2)), swings=5.2,
        weapon=[(0, {}), (.07, dict(x=5, y=9, z=-20, yaw=4, pitch=5, roll=-16)), (.18, dict(x=-6, y=28, z=-138, yaw=19, pitch=25, roll=-50)), (.25, dict(x=-2, y=34, z=-140, yaw=18, pitch=29, roll=-55)), (.35, dict(x=-18, y=20, z=-152, yaw=24, pitch=20, roll=-40)), (.48, dict(x=-3, y=33, z=-140, yaw=18, pitch=29, roll=-52)),
                (.78, dict(x=0, y=28, z=-138, yaw=17, pitch=28, roll=-51)), (.96, dict(x=-10, y=24, z=-148, yaw=21, pitch=24, roll=-46)), (1.08, dict(x=-3, y=38, z=-138, yaw=17, pitch=30, roll=-51)), (1.15, dict(x=-12, y=35, z=-140, yaw=18, pitch=25, roll=-36)),
                (1.34, tip(roll=-3)), (1.39, tip(z=-6, roll=1)), (1.48, tip(x=6, y=-10, z=34, yaw=-2, pitch=6, roll=5)), (1.55, tip(z=-16, pitch=-4, roll=-4)), (1.68, tip(z=4, pitch=1, roll=-6)), *end],
        parts=dict(magazine=[(0, {}), (.22, {}), (.26, dict(pitch=-14)), (.32, LEVEL), (.36, dict(pitch=-54, x=12, y=-28, z=16)),
                             (.66, dict(BELT(-150, -330, 60), pitch=-30, roll=-10)), (.82, dict(BELT(-90, -120, 10), pitch=-52, roll=-8)), (.92, dict(pitch=-49, x=3, y=-7, z=1, roll=0)), (.96, dict(LEVEL, x=0, y=0, z=0)), (1.01, dict(pitch=-30)), (1.08, dict(pitch=0))],
                   bolt=[(0, {}), (1.385, {}), (1.48, dict(z=-92)), *runs(1.49, dict(z=-92))],
                   release=[(0, {}), (.19, {}), (.22, dict(pitch=14)), (.30, dict(pitch=14)), (.35, dict(pitch=0)), (1.04, {}), (1.07, dict(pitch=12)), (1.10, dict(pitch=0))]),
        falls=dict(magazine=dict(at=.36, until=.655, middle=(0, 90, 20), thrown=(-1500, 520, -520), spin=(90, 160, 520))),
        elbows=dict(left=[(0, {}), (.19, wide), (1.66, wide), (1.92, NOWHERE)]),
        hands=dict(left=[(0, "support"), (.02, "support"), (.07, near("support", None, 24, -44, -10)), (.14, near("strip", M, 46, -12, 0), dict(arc=(-20, 0, 0))), (.20, HOLD), (.36, HOLD), (.42, near("strip", M, 80, -60, 0, when=.36)), (.57, dict(OFFSCREEN, at=(-290, -255, -430))), *fetch(.66, "insert", M), (1.70, on("insert", M)),
                         (1.76, on("insert", M, off=(50, -6, 10), angles=LOOSENED)), (1.85, near("support", None, 34, -64, 0)), (1.94, "support"), (2.35, "support")],
                   right=[(0, "grip"), (.10, "safe"), (1.10, "safe"), (1.25, near("bolt", None, -34, 14, 26)), (1.36, on("bolt", "bolt")), *let_go(1.485, "bolt", "bolt"), (1.56, near("bolt", None, -44, 6, -150)), (1.74, "safe"), (1.94, "safe"), (2.10, "grip")]),
        events=[(.22, "magazine-release"), (.30, "magazine-out"), (.36, "magazine-drop"), (.665, "pouch", .5), (.96, "magazine-hook"), (1.08, "magazine-in"), (1.48, "bolt-back"), (1.59, "bolt-home"), (1.74, "grab", .6), (1.94, "grab"), (1.98, "shoulder"), (2.10, "ready")])
    # a round is in the chamber: no handle, the rifle goes straight back
    way = lambda t: (t, dict(x=-3, y=18, z=-78, yaw=8, pitch=12, roll=-20))
    round_in = dict(fast=chambered(fast, 1.04, [(1.09, dict(x=-8, y=33, z=-138, yaw=18, pitch=25, roll=-38)), way(1.20)], [(1.09, near("knock", "spare", 50, 6, 0)), (1.21, near("support", None, 40, -60, -20)), (1.32, "support")], 1.32, 1.5),
                    rush=chambered(rush, 1.10, [(1.14, dict(x=-11, y=32, z=-134, yaw=17, pitch=24, roll=-38)), way(1.22)], [(1.10, on("insert", M)), (1.15, on("insert", M, off=(46, -6, 10), angles=LOOSENED)), (1.23, near("support", None, 36, -60, 0)), (1.32, "support")], 1.32, 1.5))
    return {**both(round_in["fast"], fast, 1.08, "reload-fast"), **both(round_in["rush"], rush, .66, "reload-rush")}


def m4a1s(name="m4a1-s", middle=(0, 90, -95)):
    """Fast: a flick of the rifle sends the magazine flying while the hand is on its way to the belt, and the new one is slammed in.
    Rush: the hand rips the old magazine out and throws it away.
    Empty, the bolt is locked back. The palm goes on up from the new magazine and strikes the bolt catch, and the bolt runs home:
    in the fast one the rifle is thrown over so that the open port looks up, in the rush the player sees the palm."""
    M, OPEN = "magazine", dict(z=-88)
    WORK = dict(yaw=16, pitch=26, roll=-46)
    BELT = lambda *at: seen(name, WORK, *at)
    wide = dict(x=-130, y=40, z=-40)
    new = lambda t: [(t - .35, dict(BELT(-190, -330, 50), pitch=-20, roll=-6)), (t - .18, dict(BELT(-104, -112, 10), pitch=-10, roll=-4)), (t - .07, dict(y=-74, z=-12, x=1, pitch=-2, roll=0)), (t - .035, dict(y=-34, z=-5, x=0, pitch=0)), (t, dict(y=1.5, z=0)), (t + .04, dict(y=0))]

    fast = dict(
        length=2.12, swings=5.4,
        weapon=[(0, {}), (.08, dict(x=12, y=9, z=-28, yaw=-3, pitch=6, roll=13)), (.21, dict(x=-36, y=62, z=-90, yaw=19, pitch=29, roll=-66)), (.29, dict(x=-22, y=50, z=-76, yaw=11, pitch=21, roll=-38)), (.43, dict(x=-34, y=62, z=-85, yaw=17, pitch=29, roll=-51)),
                (.66, dict(x=-29, y=54, z=-81, yaw=15, pitch=25, roll=-45)), (.80, dict(x=-37, y=49, z=-89, yaw=18, pitch=23, roll=-44)), (.91, dict(x=-31, y=73, z=-78, yaw=15, pitch=30, roll=-43)), (1.01, dict(x=-33, y=56, z=-86, yaw=16, pitch=24, roll=-40))],
        parts=dict(magazine=[(0, {}), (.52, {}), *new(.90)], catch=[(0, {}), (.13, {}), (.15, dict(x=2.4)), (.30, dict(x=2.4)), (.34, dict(x=0))]),
        falls=dict(magazine=dict(at=.155, until=.545, out=(0, -1, -.10), well=95, push=900, middle=middle, spin=(-160, 60, 260))),
        elbows=dict(left=[(0, {}), (.30, wide)]),
        hands=dict(left=[(0, "support"), (.02, "support"), (.08, near("support", None, 24, -50, -20)), (.25, dict(OFFSCREEN)), *fetch(.55, "insert", M), (.97, on("insert", M))],
                   right=[(0, "grip"), (.10, "safe")]),
        events=[(.15, "magazine-release"), (.22, "magazine-out"), (.225, "magazine-drop"), (.555, "pouch", .5), (.83, "magazine-hook", .6), (.90, "magazine-in")])

    HOLD = on(M, M)
    rush = dict(
        length=2.12, swings=5.4,
        weapon=[(0, {}), (.07, dict(x=5, y=9, z=-20, yaw=4, pitch=6, roll=-12)), (.18, dict(x=-26, y=50, z=-84, yaw=13, pitch=26, roll=-40)), (.24, dict(x=-24, y=62, z=-78, yaw=12, pitch=29, roll=-46)), (.33, dict(x=-40, y=44, z=-96, yaw=20, pitch=19, roll=-32)), (.46, dict(x=-29, y=62, z=-82, yaw=15, pitch=29, roll=-49)),
                (.74, dict(x=-30, y=56, z=-82, **WORK)), (.88, dict(x=-36, y=50, z=-88, yaw=18, pitch=24, roll=-44)), (.98, dict(x=-32, y=72, z=-79, yaw=15, pitch=30, roll=-43)), (1.07, dict(x=-34, y=55, z=-86, yaw=16, pitch=25, roll=-40))],
        parts=dict(magazine=[(0, {}), (.20, {}), (.235, dict(y=-26, z=-3)), (.29, dict(y=-100, z=-14, pitch=-4)), (.34, dict(x=60, y=-122, z=-16, pitch=-8, roll=10)), (.60, dict(x=60)), *new(.97)],
                   catch=[(0, {}), (.16, {}), (.19, dict(x=2.4)), (.32, dict(x=2.4)), (.36, dict(x=0))]),
        falls=dict(magazine=dict(at=.34, until=.615, middle=middle, thrown=(-1500, 60, -300), spin=(60, 120, 480))),
        elbows=dict(left=[(0, {}), (.20, wide)]),
        hands=dict(left=[(0, "support"), (.02, "support"), (.07, near("support", None, 24, -44, -10)), (.13, near(M, M, 40, -22, 28)), (.19, HOLD), (.34, HOLD), (.36, near(M, M, 10, -60, 0, when=.34)), (.41, near(M, M, 96, -6, -16, when=.34)), (.54, dict(OFFSCREEN)), *fetch(.62, "insert", M), (1.04, on("insert", M))],
                   right=[(0, "grip"), (.10, "safe")]),
        events=[(.19, "magazine-release"), (.27, "magazine-out"), (.34, "magazine-drop"), (.625, "pouch", .5), (.90, "magazine-hook", .6), (.97, "magazine-in")])
    way = lambda t: (t, dict(x=-14, y=24, z=-52, yaw=8, pitch=13, roll=-20))
    round_in = lambda clip, t: chambered(clip, t, [way(t + .12)], [(t + .05, near("insert", M, 46, 2, 0)), (t + .15, near("support", None, 34, -58, -6)), (1.22, "support")], 1.22, 1.5)

    PORT = dict(x=-60, y=66, z=-66, yaw=-13, pitch=32, roll=52)  # the open port looks at the player
    lean = lambda **k: {c: PORT[c] + k.get(c, 0) for c in PORT}
    LEFT = dict(x=-34, y=56, z=-90, yaw=17, pitch=23, roll=-32)
    seen_left = lambda **k: {c: LEFT[c] + k.get(c, 0) for c in LEFT}
    strike = lambda t, weapon, leave=[(1.03, near("insert", M, 52, 10, -4))]: dict(
        length=2.12, weapon=[*weapon, *settled(1.72, 1.4)[:2], (2.12, REST)], elbow=[(1.40, wide), (1.70, NOWHERE)], right=[(1.72, "safe"), (1.90, "grip")],
        left=[*leave, (t - .09, on("slap", None, off=(84, 6, -6))), (t, "slap", dict(ease="in")), (t + .05, "slap"), (t + .15, on("slap", None, off=(56, -30, 40))), (1.58, near("support", None, 34, -56, 0)), (1.72, "support"), (2.12, "support")],
        parts={"bolt": [(t, {}), (t + .10, {})], "bolt-catch": [(t - .01, {}), (t, {})]}, events=[(t, "bolt-release"), (t + .10, "bolt-home"), (1.72, "grab"), (1.76, "shoulder"), (1.90, "ready")])
    # the flick now goes over the other side first, for a glance at the empty port
    glance = dict(fast, weapon=[(0, {}), (.09, dict(x=-24, y=46, z=-22, yaw=-6, pitch=15, roll=40)), *fast["weapon"][2:]])
    fast_empty = go_on(glance, .97, **strike(1.26, [(1.17, lean(x=6, y=-6, roll=-8)), (1.255, lean(x=-6, y=2, roll=3)), (1.30, lean(x=12, y=4, z=-6, yaw=4, roll=-5)), (1.37, lean(x=4, y=-5, z=12, pitch=3, roll=2)), (1.48, lean(x=10, y=-14, pitch=-5, roll=-12))]))
    rush_empty = go_on(rush, 1.04, **strike(1.26, [(1.19, seen_left(x=-5, roll=-4)), (1.25, seen_left(x=-8, roll=-6)), (1.30, seen_left(x=14, y=-3, yaw=-6, roll=12)), (1.37, seen_left(x=6, y=-5, z=14, yaw=-3, pitch=3, roll=7)), (1.47, seen_left(x=12, y=-14, z=20, yaw=-8, pitch=-6, roll=13))],
                                       leave=[(1.03, near("insert", M, 30, -40, 0)), (1.09, near("insert", M, 60, -10, 0))]))
    open_ = lambda t: {"bolt": [(0, OPEN), *runs(t, OPEN)], "bolt-catch": [(0, dict(x=1.4)), (t - .015, dict(x=1.4)), (t, dict(x=-1)), (t + .06, dict(x=0))]}
    return {**both(round_in(fast, .97), fast_empty, .55, "reload-fast", **open_(1.26)), **both(round_in(rush, 1.04), rush_empty, .62, "reload-rush", **open_(1.26))}


def radian(name="radian-model-1", middle=(0, 90, -95)):
    """The Radian's two, after how a carbine is run in a fight, told apart at a glance.
    Fast: the rifle snaps up beside the face with its muzzle high, and a flick of the wrist throws the magazine away across
    the picture. The new one is slammed home. Empty, this rifle has a second bolt release on its right side: the left hand
    goes straight on to the handguard and the trigger finger lets the bolt run.
    Rush: rolled right over, the hand rips the old magazine out and flings it. Empty, the rifle is driven forward and the
    left hand tears the charging handle back and lets it fly."""
    M, OPEN = "magazine", dict(z=-88)
    wide = dict(x=-130, y=40, z=-40)
    UP = dict(yaw=15, pitch=36, roll=-54)
    BELT = lambda work, *at: seen(name, work, *at)
    new = lambda t, work: [(t - .33, dict(BELT(work, -190, -330, 50), pitch=-20, roll=-6)), (t - .17, dict(BELT(work, -104, -112, 10), pitch=-10, roll=-4)), (t - .065, dict(y=-74, z=-12, x=1, pitch=-2, roll=0)),
                           (t - .03, dict(y=-34, z=-5, x=0, pitch=0)), (t, dict(y=1.5, z=0)), (t + .04, dict(y=0))]
    way = lambda t: (t, dict(x=-22, y=34, z=-44, yaw=6, pitch=14, roll=-18))
    round_in = lambda clip, t: chambered(clip, t, [way(t + .12)], [(t + .03, on("insert", M, angles=LOOSENED)), (t + .08, on("insert", M, off=(36, -22, 34), angles=LOOSENED)), (t + .15, near("support", None, 34, -58, -6)), (1.22, "support")], 1.22, 1.6)
    catch_out = lambda t: [(0, {}), (t - .02, {}), (t, dict(x=2.4)), (t + .15, dict(x=2.4)), (t + .19, dict(x=0))]
    home = lambda t: {"bolt": [(0, OPEN), *runs(t, OPEN)], "bolt-catch": [(0, dict(x=1.4)), (t - .015, dict(x=1.4)), (t, dict(x=-1)), (t + .06, dict(x=0))]}

    # --- Fast: the flick ---
    fast = dict(
        length=2.12, swings=6.5,
        weapon=[(0, {}), (.06, dict(x=6, y=8, z=-18, yaw=3, pitch=4, roll=12)), (.18, dict(x=-64, y=86, z=-58, yaw=11, pitch=40, roll=-50)), (.235, dict(x=-60, y=90, z=-58, yaw=7, pitch=42, roll=-24)),
                (.31, dict(x=-90, y=80, z=-65, yaw=22, pitch=34, roll=-78)), (.41, dict(x=-70, y=86, z=-62, yaw=14, pitch=38, roll=-50)), (.66, dict(x=-70, y=84, z=-66, **UP)),
                (.83, dict(x=-74, y=78, z=-70, yaw=17, pitch=33, roll=-52)), (.92, dict(x=-66, y=108, z=-60, yaw=12, pitch=44, roll=-48)), (1.02, dict(x=-72, y=84, z=-68, yaw=16, pitch=34, roll=-52))],
        parts=dict(magazine=[(0, {}), (.55, {}), *new(.90, UP)], catch=catch_out(.19)),
        falls=dict(magazine=dict(at=.235, until=.57, out=(0, -1, -.10), well=95, push=1300, thrown=(-1300, 650, -200), middle=middle, spin=(-60, 90, 560))),
        elbows=dict(left=[(0, {}), (.28, wide)]),
        hands=dict(left=[(0, "support"), (.02, "support"), (.09, near("support", None, 24, -50, -20)), (.27, dict(OFFSCREEN)), *fetch(.57, "insert", M), (.97, on("insert", M))],
                   right=[(0, "grip"), (.08, "safe")]),
        events=[(.19, "magazine-release"), (.25, "magazine-out", .5), (.26, "magazine-drop"), (.59, "pouch", .5), (.83, "magazine-hook", .6), (.90, "magazine-in")])
    # --- Rush: the hand rips it out ---
    OVER = dict(yaw=14, pitch=22, roll=-76)
    rush = dict(
        length=2.12, swings=6.2,
        weapon=[(0, {}), (.06, dict(x=5, y=9, z=-20, yaw=4, pitch=6, roll=-14)), (.17, dict(x=-52, y=72, z=-84, yaw=10, pitch=22, roll=-70)), (.24, dict(x=-60, y=82, z=-82, yaw=13, pitch=28, roll=-84)),
                (.33, dict(x=-72, y=58, z=-98, yaw=22, pitch=14, roll=-56)), (.46, dict(x=-56, y=80, z=-84, yaw=13, pitch=26, roll=-82)), (.74, dict(x=-58, y=74, z=-84, **OVER)),
                (.90, dict(x=-62, y=68, z=-90, yaw=17, pitch=18, roll=-70)), (.99, dict(x=-54, y=94, z=-78, yaw=12, pitch=30, roll=-72)), (1.08, dict(x=-60, y=72, z=-86, yaw=15, pitch=20, roll=-68))],
        parts=dict(magazine=[(0, {}), (.20, {}), (.235, dict(y=-26, z=-3)), (.29, dict(y=-100, z=-14, pitch=-4)), (.34, dict(x=60, y=-122, z=-16, pitch=-8, roll=10)), (.60, dict(x=60)), *new(.97, OVER)],
                   catch=catch_out(.19)),
        falls=dict(magazine=dict(at=.34, until=.62, middle=middle, thrown=(-1700, 250, -300), spin=(60, 130, 560))),
        elbows=dict(left=[(0, {}), (.20, wide)]),
        hands=dict(left=[(0, "support"), (.02, "support"), (.07, near("support", None, 24, -44, -10)), (.13, near(M, M, 40, -22, 28)), (.19, on(M, M)), (.34, on(M, M)), (.375, on(M, M, off=(20, -30, 34), when=.34)), (.43, on(M, M, off=(60, -120, 0), angles=LOOSENED, when=.34)), (.53, dict(OFFSCREEN)),
                         *fetch(.62, "insert", M), (1.04, on("insert", M))],
                   right=[(0, "grip"), (.09, "safe")]),
        events=[(.19, "magazine-release"), (.27, "magazine-out"), (.34, "magazine-drop"), (.625, "pouch", .5), (.90, "magazine-hook", .6), (.97, "magazine-in")])

    # Empty, the flick: a glance at the open port first. Then the rifle turns its port to the eyes and the finger strikes.
    t = 1.30
    SHOW = dict(x=-60, y=90, z=-80, yaw=30, pitch=38, roll=75)
    show = lambda **k: {c: SHOW[c] + k.get(c, 0) for c in SHOW}
    glance = dict(fast, weapon=[(0, {}), (.085, dict(x=-20, y=46, z=-24, yaw=-6, pitch=16, roll=34)), *fast["weapon"][2:]])
    fast_empty = go_on(glance, .97, 2.12,
                       [(1.12, dict(x=-66, y=92, z=-74, yaw=20, pitch=38, roll=22)), (t - .05, show(roll=6, yaw=3)), (t + .04, show(z=8, yaw=-4, pitch=-6, roll=-5)),
                        (t + .13, show(pitch=2, roll=1)), (t + .23, dict(x=-44, y=54, z=-50, yaw=10, pitch=18, roll=26)), *settled(1.70, 1.6)[:2], (2.12, REST)],
                       [(1.00, on("insert", M, angles=LOOSENED)), (1.05, on("insert", M, off=(36, -22, 34), angles=LOOSENED)), (1.20, near("support", None, 34, -58, -6)), (1.38, "support"), (2.12, "support")],
                       right=[(1.02, "safe"), (1.16, near("paddle", None, -16, -6, 0)), (t, "paddle", dict(ease="in")), (t + .08, "paddle"), (t + .22, "safe"), (1.72, "safe"), (1.90, "grip")],
                       events=[(t, "bolt-release"), (t + .10, "bolt-home"), (1.70, "grab"), (1.76, "shoulder"), (1.90, "ready")])
    # Empty, the rush: rifle out in front, the handle torn back and let fly.
    t = 1.40
    RACK = dict(x=-72, y=56, z=-190, yaw=38, pitch=17, roll=10)
    lean = lambda **k: {c: RACK[c] + k.get(c, 0) for c in RACK}
    rush_empty = go_on(rush, 1.04, 2.12,
                       [(1.22, lean(z=6, roll=-6)), (t - .12, lean()), (t - .02, lean(z=16, pitch=4, roll=5)), (t + .06, lean(z=-22, pitch=-5, roll=-6)), (t + .18, dict(x=-40, y=40, z=-100, yaw=18, pitch=9, roll=2)), *settled(1.70, 1.4)[:2], (2.12, REST)],
                       [(1.07, on("insert", M, angles=LOOSENED)), (1.11, on("insert", M, off=(36, -20, 34), angles=LOOSENED)), (1.17, near("charge", None, 60, -14, 10)), (t - .13, on("charge", "charge"), dict(ease="out", grip="out")), *let_go(t, "charge", "charge"), (1.52, near("charge", None, 90, -30, -130), dict(ease="both", grip="in")),
                        (1.68, near("support", None, 40, -56, -20)), (1.78, "support"), (2.12, "support")],
                       right=[(1.72, "safe"), (1.90, "grip")],
                       parts={"charge": [(t - .12, {}), (t - .03, dict(z=-88)), *runs(t, dict(z=-88))]},
                       events=[(t - .03, "bolt-back"), (t + .10, "bolt-home"), (1.74, "grab"), (1.78, "shoulder"), (1.90, "ready")])
    return {**both(round_in(fast, .97), fast_empty, .57, "reload-fast", **home(1.30)), **both(round_in(rush, 1.04), rush_empty, .62, "reload-rush", **home(1.40))}


def mp5():
    """Fast: the handle goes back into its notch and the hand down to the belt. The new magazine strikes the paddle behind the
    old one, which drops out, and takes its place. Then the slap.
    Rush: the old magazine is torn out and flung away under a closed bolt, the new one is slammed in, and only then the hand
    pulls the handle all the way back and lets it fly."""
    M, BACK, NOTCH = "magazine", dict(z=-84), dict(z=-86, roll=-34)
    WORK = dict(yaw=13, pitch=21, roll=-44)
    BELT = lambda *at: seen("mp5", WORK, *at)
    wide = dict(x=-130, y=40, z=-40)
    about = dict(charge=(0, 252.3, 212), release=(0, 146.6, 64.8), magazine=(0, 156, 95), spare=(0, 156, 95))
    end = [(1.98, dict(x=5, y=-10, z=-7, yaw=1.4, pitch=-2.4, roll=-3.4)), (2.13, dict(x=-1.4, y=2.6, z=6, yaw=-.3, pitch=.7, roll=1)), (2.42, REST)]
    held = lambda t: [(t, dict(x=-60, y=80, z=-58, yaw=12, pitch=19, roll=-42)), (t + .10, dict(x=-63, y=86, z=-61, yaw=13, pitch=22, roll=-46))]

    fast = dict(
        length=2.42, about=about, swings=5.8, spare=(.62, 1.32),
        weapon=[(0, {}), (.08, dict(x=-12, y=10, z=-20, yaw=-2, pitch=4, roll=5)), (.19, dict(x=-32, y=18, z=-42, yaw=-5, pitch=7, roll=6)), (.29, dict(x=-37, y=9, z=-10, yaw=-3, pitch=10, roll=11)), (.35, dict(x=-36, y=20, z=-26, yaw=-4, pitch=8, roll=0)), *held(.50),
                (.77, dict(x=-60, y=80, z=-58, yaw=12, pitch=19, roll=-42)), (.86, dict(x=-68, y=90, z=-66, yaw=15, pitch=24, roll=-49)), (1.02, dict(x=-66, y=78, z=-64, yaw=14, pitch=19, roll=-43)), (1.16, dict(x=-62, y=96, z=-56, yaw=12, pitch=24, roll=-41)), (1.26, dict(x=-58, y=76, z=-56, yaw=9, pitch=19, roll=-34)),
                (1.47, dict(x=-36, y=36, z=-42, yaw=-2, pitch=11, roll=-8)), (1.56, dict(x=-34, y=32, z=-38, yaw=-3, pitch=10, roll=-2)), (1.62, dict(x=-31, y=2, z=-32, yaw=-3.5, pitch=0, roll=3)), (1.74, dict(x=-24, y=25, z=-24, yaw=-2, pitch=6, roll=-4)), *end],
        parts=dict(charge=[(0, {}), (.19, {}), (.29, BACK), (.35, NOTCH), (1.585, NOTCH), *runs(1.59, BACK)], bolt=[(0, {}), (.20, {}), (.29, BACK), *runs(1.59, BACK)],
                   release=[(0, {}), (.76, {}), (.785, dict(pitch=-10)), (.90, dict(pitch=-10)), (.95, dict(pitch=0))], magazine=[(0, {}), (1.285, HOME)],
                   spare=[(.62, dict(BELT(-160, -300, 40), pitch=-10, roll=-6)), (.71, dict(x=24, y=-120, z=-80, pitch=2, roll=-6)), (.785, dict(x=5, y=-50, z=-62, pitch=3, roll=0)), (.86, dict(x=88, y=-88, z=-50, pitch=3, roll=-7)), (.95, dict(x=66, y=-106, z=-22, pitch=3, roll=-5)), (1.04, dict(x=1, y=-72, z=-9, pitch=3, roll=0)), (1.085, dict(x=0, y=-34, z=-3, pitch=1)), (1.14, dict(y=1.5, z=0, pitch=0)), (1.18, dict(y=0))]),
        falls=dict(magazine=dict(at=.79, until=1.28, out=(0, -1, -.1), well=60, push=1100, middle=(0, 85, 115), thrown=(-160, 0, -420), spin=(120, 40, 60))),
        elbows=dict(left=[(0, {}), (.36, {}), (.56, wide), (1.24, wide), (1.48, dict(x=-110, y=-40, z=-30)), (1.70, dict(x=-110, y=-10, z=-30)), (1.98, NOWHERE)]),
        hands=dict(left=[(0, "support"), (.02, "support"), (.07, near("support", None, 30, -40, 0)), (.13, near("charge", None, 56, -14, 6)), (.18, on("charge", "charge"), dict(ease="out", grip="out")), *let_go(.355, "charge", "charge"), (.42, near("charge", "charge", 56, 20, 0, when=.355), dict(grip="in")), (.52, dict(OFFSCREEN)),
                         *fetch(.62, "insert", "spare"), (1.21, on("insert", "spare")), (1.28, near("insert", "spare", 30, 30, 0)), (1.50, on("slap", None, off=(30, 76, -66), turn=(0, 0, 0)), dict(arc=(-60, 30, 30), loose=.6)), (1.60, on("slap", None, off=(4, -6, -78), turn=(0, 0, 0)), dict(ease="in")), (1.66, on("slap", None, off=(72, -40, -60), turn=(0, 0, 0)), dict(arc=(3, 17, 0), loose=.4)),
                         (1.80, on("support", None, off=(73, -56, -30), fingers_like="open"), dict(arc=(-22, 18, -29), loose=.9)), (1.98, "support", dict(arc=(-20, -20, 0), loose=.35)), (2.42, "support")],
                   right=[(0, "grip"), (.12, "safe"), (1.98, "safe"), (2.20, "grip")]),
        events=[(.29, "bolt-back"), (.35, "bolt-lock"), (.59, "pouch", .5), (.62, "spare"), (.785, "magazine-release"), (.84, "magazine-out"), (.84, "magazine-drop"), (1.04, "magazine-hook", .6), (1.14, "magazine-in"), (1.32, "swap"), (1.59, "bolt-slap"), (1.69, "bolt-home"), (1.98, "grab"), (2.03, "shoulder"), (2.20, "ready")])

    HOLD = on(M, M)
    aside = dict(x=-66, y=34, z=-52, yaw=-6, pitch=9, roll=4)
    lean = lambda **k: {c: aside[c] + k.get(c, 0) for c in aside}
    rush = dict(
        length=2.42, about=about, swings=5.8,
        weapon=[(0, {}), (.08, dict(x=-14, y=16, z=-20, yaw=3, pitch=6, roll=-14)), *held(.17), (.35, dict(x=-72, y=70, z=-68, yaw=17, pitch=16, roll=-36)), (.48, dict(x=-60, y=89, z=-58, yaw=12, pitch=24, roll=-48)), (.76, dict(x=-62, y=82, z=-60, **WORK)), (.92, dict(x=-68, y=76, z=-65, yaw=15, pitch=18, roll=-42)), (1.04, dict(x=-63, y=97, z=-56, yaw=12, pitch=24, roll=-41)), (1.14, dict(x=-64, y=78, z=-60, yaw=8, pitch=18, roll=-32)),
                (1.36, lean(z=4)), (1.43, lean(z=-6)), (1.54, lean(x=2, y=-9, z=30, pitch=5, roll=5)), (1.61, lean(z=-14, pitch=-5, roll=-3)), (1.70, lean(z=2, roll=-5)), *end],
        parts=dict(magazine=[(0, {}), (.20, {}), (.26, dict(y=-60, z=-7, pitch=3)), (.32, dict(BELT(-84, -76, 4), pitch=-4)), (.58, dict(BELT(-190, -340, 50), pitch=-20, roll=-6)), (.64, dict(BELT(-190, -340, 50), pitch=-20, roll=-6)), (.80, dict(BELT(-100, -112, 10), pitch=-9, roll=-4)), (.94, dict(y=-72, z=-9, x=1, pitch=3, roll=0)), (.985, dict(y=-34, z=-3, x=0, pitch=1)), (1.03, dict(y=1.5, z=0, pitch=0)), (1.07, dict(y=0))],
                   release=[(0, {}), (.16, {}), (.19, dict(pitch=-10)), (.30, dict(pitch=-10)), (.34, dict(pitch=0))], charge=[(0, {}), (1.42, {}), (1.54, BACK), *runs(1.55, BACK)], bolt=[(0, {}), (1.43, {}), (1.54, BACK), *runs(1.55, BACK)]),
        falls=dict(magazine=dict(at=.33, until=.60, middle=(0, 85, 115), thrown=(-1900, 260, -300), spin=(80, 150, 640))),
        elbows=dict(left=[(0, {}), (.18, wide), (1.12, wide), (1.36, NOWHERE)]),
        hands=dict(left=[(0, "support"), (.02, "support"), (.08, near("support", None, 34, -46, -20)), (.13, near(M, M, 70, -28, 0)), (.18, HOLD), (.33, HOLD), (.36, near(M, M, 10, -60, 0, when=.33)), (.41, near(M, M, 90, -20, 0, when=.33)), (.54, dict(OFFSCREEN, at=(-270, -370, -440))), *fetch(.64, "insert", M), (1.10, on("insert", M)), (1.16, near("insert", M, 30, 30, 0)),
                         (1.32, near("charge", None, 60, -14, 10)), (1.41, on("charge", "charge"), dict(ease="out", grip="out")), *let_go(1.545, "charge", "charge"), (1.65, near("charge", None, 66, -6, -110), dict(ease="both", grip="in")), (1.84, near("support", None, 40, -56, -20)), (1.98, "support"), (2.42, "support")],
                   right=[(0, "grip"), (.12, "safe"), (1.98, "safe"), (2.20, "grip")]),
        events=[(.19, "magazine-release"), (.26, "magazine-out"), (.33, "magazine-drop"), (.61, "pouch", .5), (.94, "magazine-hook", .6), (1.03, "magazine-in"), (1.54, "bolt-back"), (1.65, "bolt-home"), (1.98, "grab"), (2.03, "shoulder"), (2.20, "ready")])
    # a round is in the chamber: the handle stays where it is
    way = lambda t: (t, dict(x=-24, y=28, z=-30, yaw=4, pitch=10, roll=-14))
    straight = jump(fast, .05, .45, -.30)
    straight["hands"]["left"][2:3] = [(.08, near("support", None, 34, -46, -20)), (.14, near(M, M, 68, -28, 0))]
    fast_in = chambered(straight, .91, [(.97, dict(x=-58, y=76, z=-56, yaw=9, pitch=19, roll=-34)), way(1.13)], [(.98, near("insert", "spare", 60, -20, 0)), (1.18, near("support", None, 40, -56, -20)), (1.32, "support")], 1.32, 1.4)
    rush_in = chambered(rush, 1.10, [(1.13, dict(x=-60, y=76, z=-56, yaw=9, pitch=18, roll=-34)), way(1.23)], [(1.15, near("insert", M, 60, -20, 0)), (1.23, near("support", None, 38, -56, -20)), (1.32, "support")], 1.32, 1.4)
    return {**both(fast_in, fast, 1.28, "reload-fast"), **both(rush_in, rush, .60, "reload-rush")}


def deagle():
    """Fast: the pistol is snapped over so that the magazine flies out, and straight back for the new one.
    Rush: the pistol lies flat on its side with the butt towards the other hand, which slams the magazine home from the left and
    goes straight on over the slide."""
    M, OPEN = "magazine", dict(z=-50)
    HAND = on("slide", "slide")
    wide = dict(x=-110, y=40, z=-40)
    about = dict(hammer=(0, 110, -104), safety=(0, 0, 0))
    end = [(1.44, dict(x=4, y=-9, z=-8, yaw=-1.4, pitch=-2.6, roll=-3)), (1.57, dict(x=-1.4, y=2.4, z=5, yaw=.3, pitch=.7, roll=.8)), (1.85, REST)]
    back = [(1.08, dict(z=-54)), (1.09, dict(z=-54)), (1.125, dict(z=0))]
    closed, open_ = [(0, {}), (.985, {}), *back], [(0, OPEN), (1.05, OPEN), *back]
    hammer = [(0, {}), (.99, {}), (1.05, dict(pitch=34)), (1.11, dict(pitch=34)), (1.125, dict(pitch=0))]
    rack = dict(x=-56, y=43, z=-24, yaw=10, pitch=12, roll=18)
    lean = lambda **k: {c: rack[c] + k.get(c, 0) for c in rack}
    racked = [(.93, lean(roll=-3)), (1.00, lean(y=2, z=2)), (1.08, lean(x=3, y=-6, z=-14, pitch=3, roll=4)), (1.14, lean(x=2, y=-3, z=-34, yaw=-1, pitch=-6, roll=-3)), (1.22, lean(x=8, y=-6, z=-16, pitch=-4, roll=-8))]
    press = [(0, {}), (.05, {}), (.08, dict(x=-1.6)), (.20, dict(x=-1.6)), (.24, dict(x=0))]

    def made(work, flick, drop, belt, reach):
        BELT = lambda *at: seen("desert-eagle", work, *at)
        near_, far = belt
        return dict(
            length=1.85, about=about, swings=6.5, falls=dict(magazine=dict(drop, until=.385, middle=(0, 62, -71))), weapon=[(0, {}), *flick, *racked, *end],
            parts=dict(slide=closed, safety=closed, hammer=hammer, release=press,
                       magazine=[(0, {}), (.36, {}), (.39, dict(BELT(*far), pitch=-24, roll=-10)), (.51, dict(BELT(*near_), pitch=-12, roll=-5)), (.595, dict(x=1, y=-78, z=-20.4, pitch=-2, roll=0)), (.63, dict(x=0, y=-46, z=-12, pitch=0)), (.675, dict(y=1, z=0)), (.71, dict(y=0))]),
            elbows=dict(left=[(0, {}), (.24, wide), (.72, wide), (.94, dict(x=-190, y=150, z=-130)), (1.15, dict(x=-190, y=150, z=-130)), (1.44, NOWHERE)]),
            hands=dict(left=[(0, "support"), (.02, "support"), (.24, dict(OFFSCREEN), dict(arc=(-60, 0, 10), loose=.7)), *fetch(.39, M, M), (.72, on(M, M)), (.96, HAND, dict(arc=reach, loose=1)), *let_go(1.085, "slide", "slide"), (1.18, near("slide", None, 34, 40, -96)), (1.44, "support", dict(arc=(-60, 0, 20), loose=.83)), (1.85, "support")],
                       right=[(0, "grip"), (.08, "safe"), (1.40, "safe"), (1.60, "grip")]),
            events=[(.08, "magazine-release"), (.14, "magazine-out"), (.15, "magazine-drop"), (.395, "pouch", .4), (.595, "magazine-hook", .5), (.675, "magazine-in"), (1.08, "slide-back"), (1.125, "slide-home"), (1.44, "grab"), (1.60, "ready")])

    fast = made(dict(yaw=13, pitch=27, roll=-30),
                [(.06, dict(x=8, y=22, z=2, yaw=-4, pitch=8, roll=16)), (.15, dict(x=-40, y=86, z=-14, yaw=16, pitch=27, roll=-52)), (.23, dict(x=-30, y=80, z=-6, yaw=10, pitch=21, roll=-20)), (.34, dict(x=-37, y=89, z=-13, yaw=13, pitch=27, roll=-32)),
                 (.56, dict(x=-40, y=82, z=-15, yaw=14, pitch=25, roll=-29)), (.68, dict(x=-36, y=107, z=-8, yaw=12, pitch=32, roll=-25)), (.76, dict(x=-42, y=84, z=-14, yaw=13, pitch=24, roll=-20))],
                dict(at=.085, out=(0, -1, -.26), well=88, push=1100, spin=(-120, 40, 200)), ((-52, -130, 24), (-150, -320, 60)), (-107, -24, 2))
    rush = made(dict(yaw=16, pitch=16, roll=-74),
                [(.07, dict(x=-10, y=34, z=8, yaw=3, pitch=13, roll=-6)), (.15, dict(x=-24, y=76, z=0, yaw=8, pitch=27, roll=-14)), (.25, dict(x=-34, y=82, z=-10, yaw=14, pitch=22, roll=-56)), (.35, dict(x=-32, y=78, z=-12, yaw=16, pitch=16, roll=-77)),
                 (.55, dict(x=-36, y=76, z=-14, yaw=16, pitch=16, roll=-73)), (.68, dict(x=-14, y=84, z=-10, yaw=19, pitch=18, roll=-78)), (.76, dict(x=-34, y=74, z=-14, yaw=15, pitch=17, roll=-62))],
                dict(at=.085, out=(0, -1, -.26), well=88, push=700, spin=(-90, 30, 60)), ((-120, -46, 24), (-300, -230, 60)), (-100, 30, 2))
    empty = dict(slide=open_, safety=open_, hammer=[(0, dict(pitch=34)), (1.11, dict(pitch=34)), (1.125, dict(pitch=0))])
    # a round is in the chamber: up from below straight into the hold
    round_in = lambda clip: chambered(clip, .72, [(.78, dict(x=-38, y=78, z=-14, yaw=12, pitch=22, roll=-19))], [(.77, near(M, M, 14, -34, -6)), (.92, "support", dict(arc=(-40, -20, 10), loose=.8))], .92, 1.3)
    # the thumb of the hand that comes back presses the catch, and the slide runs home
    t = 1.12
    thumb = go_on(fast, .72, 1.85, [(.80, dict(x=-42, y=80, z=-16, yaw=13, pitch=23, roll=-19)), (1.02, dict(x=-34, y=50, z=-16, yaw=10, pitch=15, roll=-15)), (t, dict(x=-34, y=48, z=-14, yaw=10, pitch=14, roll=-17)), (t + .10, dict(x=-33, y=47, z=-15, yaw=10, pitch=14, roll=-16)), (t + .15, dict(x=-31, y=43, z=-2, yaw=9, pitch=9, roll=-12)), (t + .24, dict(x=-27, y=42, z=-12, yaw=8, pitch=13, roll=-11)), *settled(1.44, 1.2)[:2], (1.85, REST)],
                  [(.77, near(M, M, 14, -34, -6)), (1.00, on("catch", None, off=(5, 7, -2)), dict(arc=(-40, -20, 10), loose=.8)), (t, "catch"), (t + .12, "catch"), (1.40, "support"), (1.85, "support")], [(1.02, NOWHERE)], [(1.40, "safe"), (1.60, "grip")],
                  events=[(1.00, "grab"), (t, "slide-release"), (t + .10, "slide-home"), (1.60, "ready")])
    home = [(0, OPEN), *runs(t, OPEN)]
    return {**both(round_in(fast), thumb, .39, "reload-fast", slide=home, safety=home, hammer=[(0, dict(pitch=34))]), **both(round_in(rush), rush, .39, "reload-rush", **empty)}


def glock():
    """Three tactical reloads of the Glock, told apart at a glance. In the Desert Eagle's measures, like the rest of its
    moves: moves.glock() fits them to the shorter slide and the leaning magazine.
    Fast: as in the John Wick films. The pistol snaps up beside the face with its muzzle high, a flick of the wrist throws
    the magazine out to the left, across the picture, the next one is driven up from below, and it is punched out again. Empty, the right
    thumb lets the slide run while its left side still faces the eyes.
    Rush: as soldiers do it. Up to the eyes and rolled so that the well looks at the other hand, the magazine falls free,
    the new one is seated with the heel of the hand. Empty, the hand comes over the top and rips the slide back.
    Race: as in competition. The pistol hardly leaves the line of sight and nothing swings. Empty, the thumb of the other
    hand takes the catch as it closes round the grip."""
    M, OPEN = "magazine", dict(z=-50)
    HAND = on("slide", "slide")
    wide, about = dict(x=-110, y=40, z=-40), dict(hammer=(0, 110, -104), safety=(0, 0, 0))
    press = lambda t: [(0, {}), (t - .03, {}), (t, dict(x=-1.6)), (t + .12, dict(x=-1.6)), (t + .16, dict(x=0))]

    def reload(length, work, drop, weapon, belt, comes, home, hands, events, right=((0, "grip"), (.06, "safe")), slide=((0, {}),), elbow=()):
        BELT = lambda *at: seen("desert-eagle", work, *at)
        under, far = belt
        magazine = [(0, {}), (drop["until"] - .02, {}), (drop["until"] + .006, dict(BELT(*far), pitch=-22, roll=-10)), (comes, dict(BELT(*under), pitch=-10, roll=-5)),
                    (home - .075, dict(x=1, y=-72, z=-20, pitch=-2, roll=0)), (home - .045, dict(x=0, y=-42, z=-12, pitch=0)), (home, dict(y=1, z=0)), (home + .035, dict(y=0))]
        return dict(length=length, about=about, swings=7, falls=dict(magazine=dict(drop, middle=(0, 62, -71))), weapon=[(0, {}), *weapon],
                    parts=dict(slide=list(slide), safety=list(slide), release=press(drop["at"] - .02), magazine=magazine),
                    elbows=dict(left=[(0, {}), (.18, wide), (home, wide), *elbow]), hands=dict(left=hands, right=list(right)), events=events)

    def pair(name, change, chambered_end, emptied):
        """change: the magazine change up to the moment it is home. The two ends go on from there."""
        return both(chambered_end(change), emptied(change), change["falls"]["magazine"]["until"], name, **emptied(change)["parts"])

    # --- Fast: the flick ---
    work = dict(yaw=18, pitch=50, roll=-42)
    wick = reload(
        1.0, work, dict(at=.185, until=.34, push=1500, thrown=(-900, 900, -200), spin=(40, 120, 620)),
        [(.045, dict(x=2, y=-6, z=10, pitch=-3, roll=-6)), (.11, dict(x=-60, y=66, z=66, yaw=6, pitch=56, roll=-4)), (.155, dict(x=-62, y=72, z=66, yaw=4, pitch=60, roll=14)),
         (.215, dict(x=-88, y=84, z=62, yaw=22, pitch=38, roll=-78)), (.30, dict(x=-78, y=82, z=78, yaw=18, pitch=48, roll=-46)), (.40, dict(x=-80, y=84, z=82, **work)),
         (.50, dict(x=-79, y=78, z=82, yaw=18, pitch=48, roll=-41)), (.56, dict(x=-77, y=100, z=78, yaw=17, pitch=58, roll=-35))],
        ((-60, -120, 30), (-170, -330, 80)), .41, .54,
        [(0, "support"), (.03, "support"), (.19, dict(OFFSCREEN), dict(arc=(-60, 0, 10), loose=.7)), *fetch(.346, M, M), (.57, on(M, M))],
        [(.165, "magazine-release"), (.185, "magazine-out", .5), (.185, "magazine-drop"), (.35, "pouch", .4), (.465, "magazine-hook", .5), (.54, "magazine-in")])
    # --- Rush: the soldier's ---
    work = dict(yaw=16, pitch=12, roll=-80)
    soldier = reload(
        1.0, work, dict(at=.13, out=(0, -1, -.26), well=88, push=1600, spin=(-60, 30, 40), until=.29),
        [(.05, dict(x=-20, y=22, z=2, yaw=3, pitch=8, roll=-26)), (.13, dict(x=-92, y=92, z=-30, yaw=14, pitch=14, roll=-84)), (.22, dict(x=-98, y=98, z=-34, **work)),
         (.44, dict(x=-99, y=96, z=-33, yaw=17, pitch=11, roll=-82)), (.53, dict(x=-96, y=92, z=-32, **work)), (.585, dict(x=-72, y=106, z=-30, yaw=19, pitch=16, roll=-72))],
        ((-120, -60, 10), (-330, -260, 60)), .43, .57,
        [(0, "support"), (.03, "support"), (.20, dict(OFFSCREEN), dict(arc=(-170, 40, 10), loose=.7)), *fetch(.296, M, M), (.62, on(M, M))],
        [(.11, "magazine-release"), (.17, "magazine-out", .5), (.17, "magazine-drop"), (.30, "pouch", .4), (.495, "magazine-hook", .5), (.57, "magazine-in")])
    # --- Race: the competitor's ---
    work = dict(yaw=10, pitch=14, roll=-28)
    race = reload(
        .95, work, dict(at=.11, out=(0, -1, -.26), well=88, push=1900, spin=(-30, 20, 30), until=.28),
        [(.05, dict(x=-30, y=34, z=0, yaw=4, pitch=6, roll=-14)), (.12, dict(x=-84, y=86, z=-6, yaw=9, pitch=14, roll=-28)), (.20, dict(x=-88, y=90, z=-8, **work)),
         (.42, dict(x=-88, y=90, z=-8, **work)), (.50, dict(x=-86, y=101, z=-8, yaw=10, pitch=18, roll=-26))],
        ((-55, -105, 20), (-190, -300, 50)), .37, .48,
        [(0, "support"), (.02, "support"), (.17, dict(OFFSCREEN), dict(arc=(-170, 40, 10), loose=.6)), *fetch(.286, M, M), (.52, on(M, M))],
        [(.09, "magazine-release"), (.14, "magazine-out", .5), (.14, "magazine-drop"), (.29, "pouch", .4), (.405, "magazine-hook", .5), (.48, "magazine-in")])

    # A round is in the chamber: straight back into the hold and out to the line of sight.
    def punch(t, far):
        """The last keys: thrust out a little past where it rests, and back."""
        return [(t, far), (t + .09, dict(x=3, y=-5, z=-22, yaw=-1, pitch=-4, roll=4)), (t + .19, dict(x=-1, y=2, z=4, yaw=.3, pitch=1, roll=-1)), (t + .34, REST)]

    def ends(change, keys, left, ready, grab, right):
        out = dict(change, length=ready + .16, weapon=[*change["weapon"], *keys], hands=dict(left=[*change["hands"]["left"], *left], right=right))
        out["elbows"] = dict(left=[*change["elbows"]["left"], (ready - .12, dict(x=0, y=0, z=0))])
        return dict(out, events=[*change["events"], (grab, "grab"), (ready, "ready")])

    RIGHT = lambda back: [(0, "grip"), (.06, "safe"), (back - .12, "safe"), (back, "grip")]
    wick_in = lambda c: ends(c, [(.76, dict(x=-98, y=96, z=-56, yaw=6, pitch=4, roll=34)), (.86, dict(x=-108, y=100, z=-106, yaw=4, pitch=0, roll=42)), (.93, dict(x=-104, y=98, z=-96, yaw=4, pitch=1, roll=40)), (1.04, dict(x=-10, y=6, z=-12, pitch=-2, roll=4)), (1.16, REST)],
                             [(.60, on(M, M)), (.76, "support", dict(arc=(-40, -10, 10), loose=.7)), (1.16, "support")], 1.0, .76, RIGHT(.90))
    soldier_in = lambda c: ends(c, [(.68, dict(x=-70, y=86, z=-34, yaw=12, pitch=14, roll=-40)), *punch(.82, dict(x=-6, y=6, z=-34, yaw=1, pitch=-3, roll=4))],
                                [(.66, on(M, M)), (.80, "support", dict(arc=(-40, -20, 10), loose=.7)), (1.16, "support")], 1.0, .80, RIGHT(.90))
    race_in = lambda c: ends(c, [(.62, dict(x=-70, y=66, z=-40, yaw=6, pitch=4, roll=-8)), (.72, dict(x=-8, y=6, z=-46, pitch=-2, roll=2)), (.82, dict(x=-1, y=1, z=3, pitch=.6)), (.95, REST)],
                             [(.55, on(M, M)), (.70, "support", dict(arc=(-30, -16, 8), loose=.6)), (1.16, "support")], 1.0, .70, RIGHT(.80))

    home = lambda t: [(0, OPEN), *runs(t, OPEN)]
    # Empty, after the flick: the right thumb drops the catch while the left side can be seen, and the pistol goes forward with its slide home.
    def wick_empty(c):
        out = ends(c, [(.63, dict(x=-80, y=86, z=66, yaw=15, pitch=46, roll=-38)), (.72, dict(x=-80, y=84, z=62, yaw=14, pitch=43, roll=-36)), (.76, dict(x=-80, y=82, z=54, yaw=13, pitch=36, roll=-30)), (.93, dict(x=-108, y=100, z=-106, yaw=4, pitch=0, roll=42)),
                       (1.08, dict(x=-100, y=96, z=-92, yaw=4, pitch=1, roll=38)), (1.24, dict(x=-6, y=4, z=-10, pitch=-1, roll=2)), (1.45, REST)],
                   [(.60, on(M, M)), (.90, "support", dict(arc=(-60, -20, 20), loose=.8)), (1.46, "support")], 1.3, .90, [(0, "grip"), (.06, "safe"), (.55, "safe"), (.60, "stop"), (.68, "stop"), (.80, "safe"), (1.08, "safe"), (1.20, "grip")])
        t = .62
        return dict(out, parts=dict(out["parts"], slide=home(t), safety=home(t), hammer=[(0, dict(pitch=34))]), events=sorted(out["events"] + [(t, "slide-release"), (t + .10, "slide-home")], key=lambda e: e[0]))

    # Empty, the soldier's: over the top, back hard and let fly.
    rack = dict(x=-70, y=76, z=-86, yaw=10, pitch=12, roll=10)
    lean = lambda **k: {c: rack[c] + k.get(c, 0) for c in rack}
    def soldier_empty(c):
        back = [(0, OPEN), (.90, OPEN), (.96, dict(z=-58)), (.975, dict(z=-58)), (1.015, dict(z=0))]
        out = ends(c, [(.72, lean(roll=-6)), (.88, lean()), (.96, lean(z=14, pitch=4, roll=4)), (1.02, lean(z=-20, pitch=-5, roll=-4)), (1.14, dict(x=-20, y=22, z=-40, yaw=4, pitch=0, roll=2)), (1.26, dict(x=1, y=-2, z=4, pitch=.8)), (1.45, REST)],
                   [(.62, on(M, M)), (.67, near(M, M, -30, -40, 0)), (.87, HAND, dict(arc=(-100, 30, 2), loose=.4)), *let_go(.975, "slide", "slide"), (1.08, near("slide", None, 34, 40, -96)), (1.26, "support", dict(arc=(-60, 0, 20), loose=.8)), (1.46, "support")], 1.3, 1.26, RIGHT(1.22))
        out["elbows"] = dict(left=[*c["elbows"]["left"], (.80, dict(x=-150, y=90, z=-90)), (1.04, dict(x=-150, y=90, z=-90)), (1.26, dict(x=0, y=0, z=0))])
        return dict(out, parts=dict(out["parts"], slide=back, safety=back, hammer=[(0, dict(pitch=34))]), events=sorted(out["events"] + [(.96, "slide-back"), (1.015, "slide-home")], key=lambda e: e[0]))

    # Empty, the competitor's: the thumb of the hand that comes back rides the catch down.
    def race_empty(c):
        t = .74
        out = ends(c, [(.62, dict(x=-80, y=80, z=-26, yaw=8, pitch=10, roll=-16)), (t + .10, dict(x=-64, y=64, z=-52, yaw=6, pitch=6, roll=-8)), (t + .15, dict(x=-62, y=62, z=-46, yaw=6, pitch=1, roll=-6)), (.98, dict(x=-6, y=4, z=-36, pitch=-2, roll=2)),
                       (1.10, dict(x=-1, y=1, z=3, pitch=.6)), (1.28, REST)],
                   [(.55, on(M, M)), (t - .04, on("catch", None, off=(14, 9, -2)), dict(arc=(-30, -16, 8), loose=.7)), (t, "catch"), (t + .12, "catch"), (1.00, "support"), (1.46, "support")], 1.3, .70, RIGHT(1.10))
        return dict(out, parts=dict(out["parts"], slide=home(t), safety=home(t), hammer=[(0, dict(pitch=34))]), events=sorted(out["events"] + [(t, "slide-release"), (t + .10, "slide-home")], key=lambda e: e[0]))

    return {**pair("reload-fast", wick, wick_in, wick_empty), **pair("reload-rush", soldier, soldier_in, soldier_empty), **pair("reload-race", race, race_in, race_empty)}


def r870(shells, first):
    """Shells ram in one after another. shells(pose, comes) makes the clips for the tube with the gun held like this, and first is the
    calm first shell of an empty gun.
    Fast: the gun stays high with its muzzle up. The first shell goes over the top into the open port.
    Rush: the gun lies belly up on the shoulder, so that the tube looks at the hand. The first shell comes from below."""
    PUMP, BACK, DOWN = on("support", "pump"), dict(z=-86), dict(y=-9, z=-50)
    PORT = dict(x=-70, y=26, z=-128, yaw=9, pitch=9, roll=27)
    BESIDE, IN_PORT = dict(x=-29, y=29.4, z=-88, pitch=0, yaw=0, roll=0), dict(x=0, y=29.4, z=-88, pitch=0, yaw=0, roll=0)
    BELT = dict(seen("remington-870", PORT, -220, -330, 40), pitch=-10, roll=10)
    HELD = on("port", "shell")
    over = dict(x=-150, y=170, z=-60)
    lean = lambda **k: {c: PORT[c] + k.get(c, 0) for c in PORT}
    top = dict(
        length=1.15, about=dict(lifter=(0, 122, -92), _belt=(0, 129.2, 56.8)), swings=5.4,
        weapon=[(0, {}), (.05, dict(x=-4, y=4, z=-12, yaw=1, pitch=3, roll=5)), (.12, dict(x=-20, y=10, z=-10, yaw=3, pitch=8, roll=12)), (.22, dict(x=-54, y=26, z=-100, yaw=7, pitch=12, roll=20)), (.36, lean(y=4, roll=3)), (.48, lean()), (.56, lean(y=-9, pitch=-3, roll=5)), (.63, lean(y=2, roll=-2)),
                (.75, dict(x=-50, y=24, z=-84, yaw=5, pitch=11, roll=16)), (.83, dict(x=-34, y=18, z=-84, yaw=3, pitch=4, roll=9)), (.98, dict(x=4, y=-7, z=-5, yaw=-1, pitch=-1.8, roll=-2)), (1.07, dict(x=-1, y=2, z=4, yaw=.2, pitch=.5, roll=.6)), (1.15, REST)],
        parts=dict(shell=[(0, {}), (.03, {}), (.05, dict(y=-30, z=-420)), (.07, BELT), (.29, BELT), (.41, dict(x=70, y=112, z=-92, pitch=0, roll=0)), (.455, dict(x=6, y=92, z=-90, pitch=0, roll=0)), (.50, dict(BESIDE, x=-31, y=48)), (.525, BESIDE), (.55, dict(BESIDE, x=-15)), (.575, IN_PORT), (.77, IN_PORT), (.835, dict(IN_PORT, z=-20)), (.95, dict(IN_PORT, z=-20)), (.96, HOME)],
                   pump=[(0, {}), (.04, {}), (.12, BACK), (.765, BACK), (.84, dict(z=0))], bolt=[(0, {}), (.04, {}), (.12, DOWN), (.765, DOWN), (.84, dict(y=0, z=0))]),
        elbows=dict(left=[(0, {}), (.14, {}), (.30, dict(x=-120, y=60, z=-40)), (.42, over), (.60, over), (.75, NOWHERE)]),
        hands=dict(left=[(0, PUMP), (.13, PUMP), (.29, HELD, dict(arc=(-80, -30, 10), loose=.7)), (.55, HELD), (.554, on("port", "shell", when=.55)), (.60, near("port", "shell", 14, 48, 20, when=.55)), (.645, near("port", "shell", 126, 30, 50, when=.55)), (.70, near("support", "pump", 64, -58, -30)), (.76, PUMP), (1.15, PUMP)],
                   right=[(0, "grip"), (.10, "safe"), (.74, "safe"), (.85, "grip")]),
        events=[(.12, "pump-back"), (.27, "pouch", .6), (.565, "shell-chamber"), (.84, "pump-home"), (.85, "ready"), (.95, "shoulder", .5)])
    out = {}
    for name, pose, comes, elbow, one in (("reload-fast", dict(x=-56, y=84, z=-70, yaw=15, pitch=31, roll=-62), (-52, -66, -34), dict(x=-120, y=30, z=-40), top),
                                          ("reload-rush", dict(x=-84, y=60, z=-128, yaw=9, pitch=15, roll=-100), (-92, -6, -34), dict(x=-190, y=-60, z=-240), quicker(first, .85 / 1.10))):
        start, shell, done = shells(pose, comes, elbow)
        if one is not top:  # the gun rolls over so far that the hand has to be out from under it first, and back only when it has come round
            start["weapon"][1:2] = [(.13, dict(x=-4, y=14, z=-14, yaw=3, pitch=5, roll=-4)), (.21, dict(x=-44, y=48, z=-60, yaw=7, pitch=11, roll=-58))]
            start["hands"]["left"][2:2] = [(.10, near("support", "pump", 46, -40, -10))]
            done["weapon"][1:1] = [(.12, dict(x=-40, y=40, z=-50, yaw=5, pitch=8, roll=-48)), (.22, dict(x=-6, y=10, z=-14, yaw=1, pitch=2, roll=-6))]
            done["hands"]["left"][1:1] = [(.26, near("support", "pump", 46, -46, -14))]
        out |= {name + "-start": quicker(start, .25 / .35), name: quicker(shell, .40 / .55), name + "-end": quicker(done, .75), name + "-empty": one}
    return out
