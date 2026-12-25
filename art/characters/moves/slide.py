"""The slide: down from a sprint, over the ground on one hip, and up into the next step.

It is the slide with one leg folded, the "figure four" that baseball players learn and that Call of Duty's soldiers do. The leg that pushed off last
folds under, with its shin flat on the ground below the other knee. The other leg goes ahead, almost straight, heel low and toes up. They sit on the
hip of the folded leg and lean back about as far as the ground pulls at them. To get up, the heel ahead digs in, the body rolls up over that foot,
and the folded leg comes through as the next step.

Every pose is written for the left leg folded. For the right one it is seen in a mirror."""
import numpy as np
from scipy.interpolate import PchipInterpolator

import gait
from arms import look, trunk
from body import FRONT, LEFT, SIDES, UP, Pose, carry, turn, unit

MIRROR = np.diag([-1.0, 1, 1])
OTHER = dict(l="r", r="l")
DOWN, UP_AGAIN = 0.46, 0.95  # Seconds to go down and settle, and metres to get up.
LEAVES, JOINS = 0.15, 0.66  # Where in the stride of the left leg they leave the sprint, and where they come back to it.

# One moment. hips: place of the pelvis in metres, for a person of the Marshal's size. tilt and chest: bow forward, turn to the left, list to the right.
# For each leg, under = the folded one and ahead = the other: place of the ankle, where the knee points, where the toes point, and what the sole's back faces.
# free and near: the hands when they hold nothing: place of the wrist, where the elbow points, where the fingers point.
FAST = dict(hips=(0.03, 0.205, 0.04), tilt=(-31, 4, -13), chest=(-17, 0, -9), head=(3, 0, -3),
            under=((-0.075, 0.075, 0.42), (0.75, 0.10, 0.62), (-0.92, -0.10, -0.38), (0.30, 0.18, 0.94)),
            ahead=((-0.125, 0.125, 0.835), (-0.10, 1, 0.25), (-0.10, 0.90, 0.42), (0.02, 0.42, -0.90)),
            free=((0.47, 0.17, -0.26), (0.55, 0.35, -0.75), (0.72, -0.25, -0.65)), near=((-0.20, 0.62, 0.30), (-0.85, -0.4, -0.35), (0.35, 0.35, 0.87)))
# Nearly out of speed: the weight comes forward over the folded leg, and the knee ahead bends.
SLOW = dict(FAST, hips=(0.02, 0.225, 0.08), tilt=(-20, 3, -10), chest=(-6, 0, -6), head=(4, 0, -2),
            under=((-0.06, 0.080, 0.36), (0.72, 0.12, 0.68), (-0.86, -0.12, -0.50), (0.42, 0.16, 0.89)),
            ahead=((-0.125, 0.115, 0.800), (-0.08, 1, 0.25), (-0.08, 0.66, 0.75), (0.02, 0.75, -0.66)))


def seen_in_a_mirror(P):
    Q = Pose(MIRROR @ P.at)
    other = lambda n: n[:-1] + OTHER[n[-1]] if n[-2:] in ("_l", "_r") else n
    Q.D = {other(n): MIRROR @ D @ MIRROR for n, D in P.D.items()}
    return Q


def at_the(body, style, p):
    """What a moment of a stride looks like, in the words of FAST."""
    poses, _ = gait.stride(body, style, "forward")
    P = poses[round(p * (len(poses) - 1))]
    D, at = body.solve(P)
    size = body.hip / 0.987

    def leg(s):
        knee, line = at["calf_" + s] - 0.5 * (at["thigh_" + s] + at["foot_" + s]), unit(at["foot_" + s] - at["thigh_" + s])
        return at["foot_" + s] / size, unit(knee - line * (knee @ line)), D["foot_" + s] @ FRONT, D["foot_" + s] @ UP
    hand = lambda s: (at["hand_" + s] / size, unit(at["lowerarm_" + s] - 0.5 * (at["upperarm_" + s] + at["hand_" + s])), D["hand_" + s] @ unit(body.offset("hand_" + s, "middle_01_" + s)))

    def angles(R):
        """bow, turn, list of a turn made by look() or gait.py."""
        f = R @ FRONT
        yaw = np.degrees(np.arctan2(f[0], f[2]))
        R = turn(UP, -yaw) @ R
        bow = np.degrees(np.arcsin(-R[1, 2]))
        R = turn(LEFT, -bow) @ R
        return bow, yaw, np.degrees(np.arctan2(R[1, 0], R[0, 0]))
    return dict(hips=P.at * [1, 1, 1] / size - (body.P0["pelvis"] / size - [0, 1.015, 0.008]), tilt=angles(D["pelvis"]), chest=angles(D["spine_03"]), head=angles(D["head"]),
                under=leg("l"), ahead=leg("r"), free=hand("l"), near=hand("r"))


def change(k, **new):
    return {**k, **{n: tuple(new[n]) for n in new}}


def pose(body, k):
    size = body.hip / 0.987
    # Bigger people have more to sit on. The pelvis goes as high above the ground as in the Marshal, measured in their own size.
    P = Pose(np.asarray(k["hips"], float) * size + (body.P0["pelvis"] - np.array([0, 1.015, 0.008]) * size) * [1, 0, 1])
    lean = lambda a: turn(UP, a[1]) @ turn(LEFT, a[0]) @ turn(FRONT, a[2])
    P.D["pelvis"] = lean(k["tilt"])
    for s, n in (("l", "under"), ("r", "ahead")):
        at, knee, toes, back = (np.asarray(v, float) for v in k[n])
        body.bend(P, "thigh_" + s, "calf_" + s, "foot_" + s, at * size, knee)
        P.D["foot_" + s] = carry(FRONT, UP, toes, back)
    C = lean(k["chest"])
    trunk(body, P, C, lean(k["head"]))
    for s, n in (("l", "free"), ("r", "near")):
        at, elbow, fingers = (np.asarray(v, float) for v in k[n])
        x = SIDES[s]
        P.D["clavicle_" + s] = C @ turn(UP, x * (12 if s == "l" else -6)) @ turn(FRONT, x * 3)
        body.bend(P, "upperarm_" + s, "lowerarm_" + s, "hand_" + s, at * size, elbow)
        along = body.offset("hand_" + s, "middle_01_" + s)
        # The hand turns as little as it can from the forearm.
        arm = P.D["lowerarm_" + s]
        a, b = unit(arm @ along), unit(fingers)
        ax, sin = np.cross(a, b), np.linalg.norm(np.cross(a, b))
        P.D["hand_" + s] = arm if sin < 1e-6 else turn(ax / sin, np.degrees(np.arctan2(sin, a @ b))) @ arm
    body.relax(P)
    for s in "lr":
        body.curl(P, s, 5)
    return P


def through(keys, t):
    """Between moments [(time, words), ...], smoothly."""
    T = [k[0] for k in keys]
    f = lambda v: PchipInterpolator(T, np.array(v, float))(np.clip(t, T[0], T[-1]))
    out = {}
    for n in keys[0][1]:
        v = [k[1][n] for k in keys]
        out[n] = tuple(f([x[i] for x in v]) for i in range(len(v[0]))) if np.ndim(v[0][0]) else tuple(f(v))
    return out


def moments_down(body):
    run = at_the(body, "sprint", LEAVES)
    return [
        (0.00, run),
        # The left foot pushes one last time while the hips already fall, and the right leg shoots ahead.
        (0.07, change(run, hips=(0.01, 0.800, -0.01), tilt=(4, 8, 2), chest=(16, 0, -4), head=(6, 0, 0),
                      under=((0.05, 0.215, -0.47), (0.15, 0.1, 1), (0.05, -0.85, 0.52), (0, 0.52, 0.85)), ahead=((-0.09, 0.40, 0.26), (-0.05, 0.3, 1), (0, -0.05, 1), (0, 1, 0.05)),
                      free=((0.42, 0.98, -0.12), (0.5, 0.1, -0.85), (0.5, -0.65, 0.55)), near=((-0.26, 1.02, 0.26), (-0.8, -0.5, -0.3), (0.3, 0.2, 0.9)))),
        (0.14, change(FAST, hips=(0.02, 0.520, 0.00), tilt=(-14, 9, -6), chest=(-2, 0, -9), head=(5, 0, -3),
                      under=((0.09, 0.235, -0.17), (0.45, 0.0, 0.9), (-0.20, -0.97, -0.10), (0.05, -0.10, 0.99)), ahead=((-0.11, 0.24, 0.70), (-0.05, 0.6, 0.8), (-0.03, 0.55, 0.83), (0, 0.83, -0.55)),
                      free=((0.55, 0.62, -0.20), (0.5, 0.35, -0.8), (0.78, -0.45, -0.25)), near=((-0.24, 0.80, 0.30), (-0.85, -0.4, -0.35), (0.35, 0.3, 0.87)))),
        (0.205, change(FAST, hips=(0.03, 0.275, 0.03), tilt=(-29, 6, -12), chest=(-15, 0, -12), head=(6, 0, -4),
                       under=((0.02, 0.105, 0.20), (0.68, 0.02, 0.72), (-0.66, -0.42, -0.62), (0.25, 0.05, 0.96)), ahead=((-0.12, 0.150, 0.83), (-0.08, 0.95, 0.35), (-0.08, 0.86, 0.50), (0.02, 0.50, -0.86)),
                       free=((0.53, 0.26, -0.27), (0.55, 0.35, -0.75), (0.75, -0.40, -0.52)))),
        # The hip meets the ground and gives. The chest is thrown a little further, and comes back.
        (0.255, change(FAST, hips=(0.03, 0.188, 0.045), tilt=(-34, 4, -15), chest=(-13, 0, -12), head=(10, 0, -4), free=((0.48, 0.135, -0.27), (0.55, 0.35, -0.75), (0.75, -0.18, -0.63)))),
        (0.34, change(FAST, hips=(0.03, 0.214, 0.04), tilt=(-30, 4, -12), chest=(-19, 0, -8), head=(1, 0, -3))),
        (DOWN, FAST),
    ]


def moments_up(body):
    run = at_the(body, "run", JOINS)
    run = change(run, ahead=run["ahead"], under=run["under"])
    foot = lambda u, high, toes, back: ((-0.125 + 0.09 * u, high, SLOW["ahead"][0][2] - UP_AGAIN * u), (-0.05, 0.75 - 0.6 * u, 0.4 + 0.6 * u), toes, back)
    last = run["ahead"]
    flat = ((0.02, 0.0, 1), (0, 1, 0))
    return [
        (0.0, SLOW),
        # The heel digs in and the hips come off the ground, pulled ahead by the speed that is left.
        (0.17, change(SLOW, hips=(0.03, 0.300, 0.115), tilt=(-6, 2, -8), chest=(8, 0, -5), head=(4, 0, -1),
                      under=((-0.02, 0.105, 0.20), (0.62, 0.0, 0.78), (-0.62, -0.62, -0.48), (0.40, -0.10, 0.91)), ahead=foot(0.17, 0.100, (-0.04, 0.22, 0.97), (0, 0.97, -0.22)),
                      free=((0.46, 0.30, -0.16), (0.6, 0.3, -0.75), (0.62, -0.6, -0.5)))),
        (0.40, change(SLOW, hips=(0.0, 0.475, 0.115), tilt=(10, 2, -3), chest=(24, 0, -2), head=(5, 0, 0),
                      under=((0.045, 0.190, -0.21), (0.36, -0.1, 0.93), (-0.12, -0.96, 0.10), (0.05, 0.10, 0.99)), ahead=foot(0.40, 0.094, *flat),
                      free=((0.42, 0.62, 0.02), (0.6, 0.0, -0.8), (0.3, -0.5, 0.8)))),
        (0.70, change(run, hips=(-0.015, 0.755, 0.07), tilt=(19, 3, 3), chest=(31, 0, 0), head=(6, 0, 0),
                      under=((0.065, 0.330, -0.31), (0.12, 0.1, 1), (0, -0.85, 0.52), (0, 0.52, 0.85)), ahead=foot(0.70, 0.094, *flat))),
        (1.0, change(run, ahead=(last[0] * [1, 1, 0] + [0, 0, SLOW["ahead"][0][2] - UP_AGAIN], *last[1:]))),
    ]


def clips(body):
    """name: poses, info. Sliding goes from fast to slow over its clip, and getting up goes by the way made: the foot ahead stays where it is on the ground."""
    down, up = moments_down(body), moments_up(body)
    over = lambda f, n: [f(i / n) for i in range(n + 1)]
    made = dict(
        down=(over(lambda u: pose(body, through(down, u * DOWN)), round(DOWN * 60)), dict(length=DOWN)),
        on=(over(lambda u: pose(body, through([(0, FAST), (1, SLOW)], u)), 8), dict(length=1.0)),
        up=(over(lambda u: pose(body, through(up, u)), 20), dict(length=1.0, way=UP_AGAIN, joins=JOINS)))
    for name, (poses, info) in made.items():
        yield f"slide-{name}-left", poses, info
        yield f"slide-{name}-right", [seen_in_a_mirror(P) for P in poses], info
