"""Crouching: down on one knee, waiting there, and up again. And into it out of a slide. Moving crouched is in gait.py.

Standing still a Hunter kneels as riflemen do: one foot flat ahead, the other knee on the ground with the toes tucked under, and the body a little
forward over both. Most of the time the left foot is ahead, on the side of the hand under the barrel. After a slide it is the right one."""
import numpy as np

import gait
import slide
from arms import ease, look, trunk
from body import FRONT, LEFT, SIDES, UP, Pose, turn
from stand import READY, hang, stance

SECONDS = 5.6
INTO_CROUCH = 0.62  # Metres from the end of a slide to one knee.
# hips: place of the pelvis. tilt: bow, turn to the left, list to the right. chest and head: bow. A foot: where its ball is to the side and ahead, which
# way the toes point, and how far the heel is up. In metres and degrees, for a person of the Marshal's size.
DOWN = dict(
    left=dict(hips=(0.004, 0.478, -0.095), tilt=(9, -17, 1), chest=22, head=0, l=(0.156, 0.325, -3, 0), r=(-0.172, -0.425, -9, 63)),
    right=dict(hips=(0.002, 0.478, -0.118), tilt=(9, 11, -1), chest=22, head=0, l=(0.156, -0.425, 8, 63), r=(-0.165, 0.310, -9, 0)))


def standing(body, ahead):
    """Where they come from, in the words of DOWN: the stance, or the same with the other foot ahead."""
    size = body.hip / 0.987
    P = stance(body)
    feet = {}
    for s, (x, z, way) in READY.items():
        ball = np.array([SIDES[s] * x, 0, z]) + turn(UP, way) @ (body.P0["ball_" + s] - body.P0["foot_" + s]) * [1, 0, 1] / size
        feet[s] = (ball[0], ball[2], way, 0)
    hips = (P.at - body.P0["pelvis"] * [1, 0, 1]) / size
    if ahead == "right":
        feet = {s: (-feet[o][0], feet[o][1], -feet[o][2], 0) for s, o in ("lr", "rl")}
        return dict(hips=tuple(hips * [-1, 1, 1]), tilt=(6, 20, 0), chest=1, head=0, **feet)
    return dict(hips=tuple(hips), tilt=(6, -27, 0), chest=1, head=0, **feet)


def pose(body, k, arms=True, breath=0.0, sway=(0, 0)):
    size = body.hip / 0.987
    P = Pose(body.P0["pelvis"] * [1, 0, 1] + (np.array(k["hips"]) + [sway[0], 0.0, sway[1]]) * size)
    bow, yaw, list_ = k["tilt"]
    P.D["pelvis"] = turn(UP, yaw) @ turn(LEFT, bow) @ turn(FRONT, list_)
    for s in "lr":
        x, z, way, heel = k[s][:4]
        a, P.D["foot_" + s] = gait.foot_at(body, s, heel, way, np.array([x, 0, z]) * size)
        a = a + UP * (k[s][4] if len(k[s]) > 4 else 0) * size
        body.bend(P, "thigh_" + s, "calf_" + s, "foot_" + s, a, turn(UP, way * 0.7 + SIDES[s] * 5) @ FRONT)
        if heel > 0:
            P.D["ball_" + s] = turn(UP, way) @ turn(LEFT, heel * (1 - min(heel / 20, 1)))
    C = look(-k["chest"] + 0.7 * breath)
    trunk(body, P, C, look(-k["head"] + 0.3 * breath))
    if arms:
        for s, x in SIDES.items():
            P.D["clavicle_" + s] = C @ turn(FRONT, x * (0.4 + 0.9 * breath))
            hang(body, P, s, C, wide=18, forward=20, elbow=42)
    return P


def settled(body, ahead):
    """The end of the way down, with the hips as high as it takes for the knee to rest on the ground."""
    k, back = dict(DOWN[ahead]), "r" if ahead == "left" else "l"
    size = body.hip / 0.987
    low, high = 0.36, 0.60
    for _ in range(16):
        y = (low + high) / 2
        k["hips"] = (k["hips"][0], y, k["hips"][2])
        low, high = (y, high) if slide.lowest(body, pose(body, k, arms=False), ["knee_" + back]) < -0.003 * size else (low, y)
    return k


def part(body, ahead, u):
    """How they are at u of the way down, from 0 to 1. The foot behind steps back while the weight comes off it."""
    if not hasattr(body, "kneels"):
        body.kneels = {a: (standing(body, a), settled(body, a)) for a in DOWN}
    a, b = body.kneels[ahead]
    mix = lambda n, t: tuple(np.asarray(a[n], float) * (1 - t) + np.asarray(b[n], float) * t)
    bow = ease(0, 0.9, u) + 0.30 * np.sin(np.pi * u)  # The chest dips ahead on the way, down as well as up.
    k = dict(hips=mix("hips", u), tilt=mix("tilt", ease(0, 1, u)), chest=a["chest"] + (b["chest"] - a["chest"]) * bow, head=a["head"] + (b["head"] - a["head"]) * u)
    back, front = ("r", "l") if ahead == "left" else ("l", "r")
    k[front] = mix(front, ease(0, 1, u))
    t = ease(0.06, 0.80, u)
    (x, z, way, _), heel = mix(back, t), b[back][3] * ease(0.0, 0.62, u)
    k[back] = (x, z, way, heel, 0.050 * np.sin(np.pi * np.clip((u - 0.06) / 0.74, 0, 1)) ** 1.5)
    return k


def moments_low(body):
    """Out of the slide into the crouch: the body rolls up over the folded leg, whose knee is on the ground already, with the right foot flat ahead."""
    last = slide.in_words(body, pose(body, part(body, "right", 1.0)))
    (x, y, z), sits = last["hips"], slide.sit(body) / (body.hip / 0.987)
    last["hips"] = (x, (y - 1.5 * sits) / (1 - 2.5 * sits), z)  # slide.pose() lifts whoever sits higher, less so the higher they are.
    ahead = slide.SLOW["ahead"][0]
    there = last["ahead"][0]

    def foot(u, high, toes, back):
        """The right foot at u of the way. It stands still on the ground, so seen from them it comes back evenly."""
        return (ahead[0] + (there[0] - ahead[0]) * u, high, ahead[2] + (there[2] - ahead[2]) * u), (-0.10, 0.9 - 0.4 * u, 0.3 + 0.6 * u), toes, back
    return [
        (0.0, slide.SLOW),
        # The heel digs in, and the hips come up and forward over the shin on the ground.
        (0.30, slide.change(slide.SLOW, hips=(0.045, 0.235, 0.075), tilt=(-7, 5, -9), chest=(10, 1, -13), head=(5, 0, -3),
                      under=((0.020, 0.095, 0.14), (0.66, 0.02, 0.75), (-0.62, -0.50, -0.60), (0.52, -0.06, 0.85)), ahead=foot(0.30, 0.104, (-0.05, 0.25, 0.97), (0, 0.97, -0.25)),
                      free=((0.52, 0.16, -0.08), (0.5, 0.1, -0.85), (0.80, -0.60, -0.10), (0.1, 6, 8)), near=((-0.18, 0.66, 0.34), (-0.85, -0.4, -0.35), (0.3, 0.3, 0.9)))),
        (0.65, slide.change(last, hips=(0.022, 0.412, -0.010), tilt=(9, 7, -4), chest=(27, 0, -5), head=(5, 0, -1),
                      under=((0.110, 0.145, -0.19), (0.42, -0.25, 0.87), (-0.12, -0.86, 0.10), (0.10, 0.10, 0.99)), ahead=foot(0.65, last["ahead"][0][1], *last["ahead"][2:]))),
        (1.0, last),
    ]


def clips(body):
    """name: poses, info. The way down goes by how far down they are, not by time, so that they can change their mind."""
    for ahead in DOWN:
        yield f"kneel-{ahead}", [pose(body, part(body, ahead, u)) for u in np.linspace(0, 1, 25)], dict(length=1.0)
        k, poses = part(body, ahead, 1.0), []
        for t in np.linspace(0, SECONDS, 57):
            a = 2 * np.pi * t / SECONDS
            poses.append(pose(body, k, breath=-np.cos(2 * a), sway=(0.006 * np.sin(a), 0.005 * np.sin(2 * a + 1))))
        yield f"kneeling-{ahead}", poses, dict(length=SECONDS)
    low = moments_low(body)
    yield "slide-low", [slide.pose(body, slide.through(low, u)) for u in np.linspace(0, 1, 21)], dict(length=1.0, way=INTO_CROUCH)
