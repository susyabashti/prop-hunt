"""First-person clips for running and sliding: sprint, sprint-raised, slide-down, slide and slide-up. Read by moves.py.

They follow what others see (art/characters/moves), second by second: a stride of 0.61 s, 0.52 s from the run
down to the ground with the hip landing at 0.30 s, and 0.25 s up again. The keys are those of moves.py.

  sprint         one stride, over and over. It starts when the left foot meets the ground
  sprint-raised  the other way to run with a long gun: upright in the right hand beside the head, magazine outward,
                 with the first finger off the trigger and the left arm swinging free
  slide-down     from the sprint to the ground. The left hand goes down beside the body
  slide          on the hip with the weapon in the right hand, over and over
  slide-up       back into the sprint

A weapon is heavy, so it hangs behind the body: it sinks after each foot lands and swings after the shoulders.
"""
import math

from roster.holds import FREE

STRIDE, DOWN, LANDS, UP = .61, .52, .30, .25
AXES = ("x", "y", "z", "yaw", "pitch", "roll")

# Where a weapon is carried on the run, as shifts and turns from the resting pose, and how much of the swing it takes.
# With `pump` the arms swing, because one hand is enough to carry it. `raised` is the upright run, and `fist` is how far
# ahead the left hand then comes up: further where the view is narrow. Players shoot from the hip in a slide, so there
# the muzzle stays about where it is at rest, right of the middle.
PLACES = {
    "ak-47": dict(run=dict(x=-14, y=42, z=-160, yaw=47, pitch=-24, roll=14), slide=dict(x=-12, y=22, z=-60, yaw=-4.5, pitch=-1, roll=17),
                  raised=dict(x=130, y=-15, z=-450, yaw=-50, pitch=68, roll=2), fist=-480),
    "m4a1-s": dict(run=dict(x=-14, y=36, z=-175, yaw=47, pitch=-24, roll=14), slide=dict(x=-12, y=12, z=-70, yaw=-6, pitch=1.5, roll=17),
                   raised=dict(x=107, y=30, z=-305, yaw=-50, pitch=68, roll=2), fist=-350),
    "radian-model-1": dict(run=dict(x=-14, y=36, z=-175, yaw=47, pitch=-24, roll=14), slide=dict(x=-12, y=12, z=-70, yaw=-6, pitch=1.5, roll=17),
                   raised=dict(x=107, y=30, z=-305, yaw=-50, pitch=68, roll=2), fist=-350),
    "mp5": dict(run=dict(x=-14, y=30, z=-60, yaw=47, pitch=-24, roll=14), slide=dict(x=-12, y=20, z=-10, yaw=-3.5, pitch=1.5, roll=17),
                raised=dict(x=92, y=46, z=-150, yaw=-50, pitch=68, roll=2), fist=-350),
    "remington-870": dict(run=dict(x=-14, y=26, z=-70, yaw=47, pitch=-20, roll=14), slide=dict(x=-12, y=18, z=-20, yaw=-3, pitch=0, roll=17),
                          raised=dict(x=101, y=-37, z=-248, yaw=-50, pitch=68, roll=2), fist=-350),
    "glock-18": dict(pump=True, run=dict(x=-10, y=-44, z=10, yaw=16, pitch=4, roll=16), slide=dict(x=-12, y=13, z=0, yaw=-2, pitch=2, roll=17)),
    "desert-eagle": dict(pump=True, run=dict(x=-10, y=-44, z=10, yaw=16, pitch=4, roll=16), slide=dict(x=-12, y=13, z=0, yaw=-2, pitch=2, roll=17)),
    "karambit": dict(pump=True, run=dict(x=-10, y=-40, z=10, yaw=10, pitch=0, roll=0), slide=dict(x=-10, y=6, z=0, yaw=4, pitch=0, roll=14)),
    "mallet": dict(pump=True, run=dict(x=-10, y=-50, z=10, yaw=10, pitch=0, roll=0), slide=dict(x=-10, y=0, z=0, yaw=4, pitch=0, roll=14)),
}


def wave(p, often, top):
    return math.cos(2 * math.pi * often * (p - top))


def shift(place, **by):
    return {k: place.get(k, 0) + by.get(k, 0) for k in AXES}


def carried(place, p):
    """A long gun across the chest at p of a stride. Twice in a stride it sinks, once it swings to each side."""
    return shift(place, x=-20 * wave(p, 1, .10), y=15 * wave(p, 2, -.05) + 3 * wave(p, 4, 0), z=6 * wave(p, 2, .02),
                 yaw=5.5 * wave(p, 1, .075), pitch=2.4 * wave(p, 2, -.09), roll=3.2 * wave(p, 1, .22))


def upright(place, p):
    """The same in one hand with the muzzle up: it rocks with the arm, forward with the left leg."""
    ahead = wave(p, 1, .02)
    return shift(place, x=-10 * wave(p, 1, .10), y=10 * ahead + 12 * wave(p, 2, -.05), z=-14 * ahead, yaw=3 * wave(p, 1, .10), pitch=-3.5 * ahead, roll=2.5 * wave(p, 1, .20))


def pumped(place, p):
    """The right arm swings forward with the left leg, up into the picture, and back out of it."""
    ahead = wave(p, 1, .02)
    return shift(place, x=-34 * ahead, y=70 * ahead + 12 * wave(p, 2, -.05), z=-60 * ahead, yaw=10 * ahead, pitch=20 * ahead, roll=6 * ahead)


def looped(length, at, steps=30):
    return [(length * i / steps, at(i / steps)) for i in range(steps + 1)]


def running(name, held):
    """held: the hold of the left hand, or None if the weapon needs only one hand."""
    how = PLACES[name]
    run, slide, one = how["run"], how["slide"], how.get("pump")
    carry = pumped if one else carried
    right = "safe" if name not in ("karambit", "mallet") else "grip"
    # Out of the picture the palm stays turned in a little: never more than 150 degrees from the hold, or the game, which
    # brings the hand back from anywhere, would not know which way round is shorter.
    ground = dict(at=(-330, -420, -120), palm=(.8, -.6, 0), fingers=(-.3, -.45, -.85), angles=FREE["open"])
    away = dict(at=(-230, -250, -260), palm=(.95, -.3, -.1), fingers=(-.25, -.4, -.88), angles=FREE["open"])  # Half way round, thumb up.
    back, ahead = dict(at=(-260, -430, -60), palm=(1, 0, 0), fingers=(0, -.5, -.85), angles=FREE["fist"]), dict(at=(-150, -170, -330), palm=(.93, -.1, .3), fingers=(.35, .45, -.82), angles=FREE["fist"])
    left = held or ground
    if one:  # It swings with the right leg.
        held = None
    swings = [(0, back), (.52 * STRIDE, ahead), (STRIDE, back)]
    sprint = dict(length=STRIDE, weapon=looped(STRIDE, lambda p: carry(run, p)), hands=dict(left=swings if one else [(0, left)], right=[(0, right)]), events=[])
    down = dict(
        length=DOWN,
        weapon=[(0, carry(run, .15)), (.15, shift(slide, y=24, z=-6, yaw=17, pitch=2, roll=-2)), (.24, shift(slide, y=13, yaw=4, pitch=3, roll=-1)), (LANDS + .02, shift(slide, y=-36, z=10, yaw=-1, pitch=-9, roll=5)),
                (.41, shift(slide, y=7, pitch=2.5, roll=-1.5)), (DOWN, shift(slide))],
        hands=dict(left=[(0, left), (.13, away, dict(loose=.5)), (.24, ground), (DOWN, ground)] if held else [(0, ground)], right=[(0, right)]), events=[])
    on = dict(length=1.0, weapon=looped(1.0, lambda p: shift(slide, x=1.5 * wave(p, 1, .25), y=2.2 * wave(p, 2, .125), pitch=.7 * wave(p, 2, .375), roll=.8 * wave(p, 1, .75)), 16),
              hands=dict(left=[(0, ground)], right=[(0, right)]), events=[])
    up = dict(length=UP, weapon=[(0, shift(slide)), (.08, shift(slide, y=-14, pitch=-5)), (UP, carry(run, .66))],
              hands=dict(left=[(0, ground), (.05, ground), (.13, away), (.22, left, dict(loose=.5)), (UP, left)] if held else [(0, ground)], right=[(0, right)]), events=[])
    clips = {"sprint": sprint, "slide-down": down, "slide": on, "slide-up": up}
    if "raised" in how:
        swings[1] = (.52 * STRIDE, dict(ahead, at=(-160, -130, how["fist"])))
        clips["sprint-raised"] = dict(length=STRIDE, weapon=looped(STRIDE, lambda p: upright(how["raised"], p)), hands=dict(left=swings, right=[(0, right)]), elbows=dict(right=[(0, dict(x=-20, y=-40, z=-40))]), events=[])
    return clips
