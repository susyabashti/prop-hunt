"""The slide: down from a sprint, over the ground on one hip, and up into the next step.

It is the slide with one leg folded, the "figure four" that baseball players learn and that Call of Duty's soldiers do. The left leg folds under,
with its shin flat on the ground below the other knee. The right leg goes ahead, almost straight, heel low and toes up. They sit on the left hip and
lean back about as far as the ground pulls at them. The free left hand steadies them on the ground behind, and the weapon stays up in the right one.
To get up, the heel ahead digs in, the body rolls up over that foot, and the folded leg comes through as the next step. crouch.py has the way
up that ends on one knee."""
import numpy as np
from scipy.interpolate import PchipInterpolator

import gait
import gltf
from body import FINGERS, FRONT, LEFT, SIDES, UP, Pose, carry, part_way, turn, unit
from where import hunter

DOWN, UP_AGAIN = 0.52, 0.95  # Seconds to go down and settle, and metres to get up.
LEAVES, JOINS = dict(left=0.15, right=0.65), 0.66  # Where in a stride they leave the sprint, by the foot that pushes off, and where they come back to it.

# One moment. hips: place of the pelvis in metres, for a person of the Marshal's size. tilt and chest: bow forward, turn to the left, list to the right.
# For each leg, under = the left one, folded, and ahead = the right one: place of the ankle, where the knee points, where the toes point, and what the
# back of the foot faces. free = the left hand, near = the right one with a knife or a mallet: place of the wrist, where the elbow and the fingers point.
# The left hand has one more: how flat it lies on the ground (then its height is that of the palm), and how far its shoulder is pushed up and back, in degrees.
# Leaning on an arm pushes the shoulder up. The hand is beside the hip and not behind it: an arm turns about 50 degrees behind the chest and no further.
FAST = dict(hips=(0.05, 0.145, 0.04), tilt=(-34, 6, -17), chest=(-20, 2, -27), head=(4, 0, -8),
            under=((-0.060, 0.075, 0.42), (0.75, 0.06, 0.62), (-0.92, -0.10, -0.38), (0.30, 0.18, 0.94)),
            ahead=((-0.150, 0.120, 0.905), (-0.12, 1, 0.25), (-0.14, 0.88, 0.45), (0.02, 0.45, -0.88)),
            free=((0.620, 0.0, -0.025), (0.30, -0.10, -1), (1, 0, -0.05), (1, 15, 4)), near=((-0.10, 0.66, 0.30), (-0.85, -0.35, -0.40), (0.30, 0.45, 0.84)))
# Nearly out of speed: the weight comes forward over the folded leg, and the knee ahead bends.
SLOW = dict(FAST, hips=(0.04, 0.152, 0.08), tilt=(-22, 5, -14), chest=(-9, 2, -22), head=(4, 0, -6),
            under=((-0.050, 0.080, 0.36), (0.72, 0.10, 0.68), (-0.86, -0.12, -0.50), (0.42, 0.16, 0.89)),
            ahead=((-0.145, 0.112, 0.840), (-0.10, 1, 0.25), (-0.10, 0.62, 0.78), (0.02, 0.78, -0.62)),
            free=((0.545, 0.0, -0.070), (0.30, 0.20, -1), (0.95, 0, -0.30), (1, 7, 3)))


LOOSE = (0, 3, 12)  # The left arm in the air.


def lean(a):
    """A turn from: bow forward, to the left, list to the right."""
    return turn(UP, a[1]) @ turn(LEFT, a[0]) @ turn(FRONT, a[2])


def at_the(body, style, p):
    """What a moment of a stride looks like, in the words of FAST."""
    poses, _ = gait.stride(body, style, "forward")
    return in_words(body, poses[round(p * (len(poses) - 1))])


def in_words(body, P):
    """A pose in the words of FAST."""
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
                under=leg("l"), ahead=leg("r"), free=(*hand("l"), LOOSE), near=hand("r"))


def change(k, **new):
    return {**k, **{n: tuple(new[n]) for n in new}}


def lowest(body, P, bones):
    """How high the lowest point of the skin and the clothes on these bones is."""
    g, blob = body.g, body.blob
    if not hasattr(body, "skin"):
        parts = [p["attributes"] for m in g["meshes"] for p in m["primitives"] if "JOINTS_0" in p["attributes"]]
        body.skin = [np.concatenate([gltf.numbers(g, blob, a[n])[::3] for a in parts]) for n in ("POSITION", "JOINTS_0", "WEIGHTS_0")]
    at, joints, weights = body.skin
    names = [g["nodes"][i]["name"] for i in g["skins"][0]["joints"]]
    on = np.isin(np.array(names)[joints[np.arange(len(at)), weights.argmax(1)].astype(int)], bones)
    D, A = body.solve(P)
    row, up = np.stack([D[n][1] for n in names]), np.array([A[n][1] - D[n][1] @ body.P0[n] for n in names])
    j, w = joints[on].astype(int), weights[on] / weights[on].sum(1, keepdims=True)
    return float(((np.einsum("ijk,ik->ij", row[j], at[on]) + up[j]) * w).sum(1).min())


def sit(body):
    """How much higher than the Marshal somebody sits, for what they wear and what they have to sit on."""
    who = body.g["nodes"][body.g["scenes"][0]["nodes"][0]]["name"]
    if not hasattr(body, "sits") and hasattr(hunter(who), "SITS"):
        body.sits = hunter(who).SITS  # What hangs lower than they sit is thin and lies on the ground.
    if not hasattr(body, "sits"):
        body.sits = 0.0
        for _ in range(3):
            body.sits -= lowest(body, pose(body, FAST), ["pelvis", "hip_l", "hip_r", "spine_01", "thigh_l", "thigh_r"]) - 0.004
    return body.sits


def pose(body, k):
    size = body.hip / 0.987
    hips = np.asarray(k["hips"], float)
    P = Pose(hips * size + (body.P0["pelvis"] - np.array([0, 1.015, 0.008]) * size) * [1, 0, 1] + UP * sit(body) * np.clip((0.6 - hips[1]) / 0.4, 0, 1))
    P.D["pelvis"] = lean(k["tilt"])
    for s, n in (("l", "under"), ("r", "ahead")):
        at, knee, toes, back = (np.asarray(v, float) for v in k[n])
        body.bend(P, "thigh_" + s, "calf_" + s, "foot_" + s, at * size, knee)
        F = P.D["foot_" + s] = carry(FRONT, UP, toes, back)
        # Toes that push against the ground lie flat on it.
        near = np.clip((0.16 * size - body.place(P, "ball_" + s)[1]) / (0.09 * size), 0, 1) * np.clip(-F[1, 2] * 2.5, 0, 1)
        P.D["ball_" + s] = part_way(F, turn(UP, np.degrees(np.arctan2(F[0, 1], F[2, 1]) if F[1, 1] < 0.5 else np.arctan2(F[0, 2], F[2, 2]))), 0.9 * near) if near > 0 else F
    head = lean(k["head"])
    flat, arm = (*k["free"][3],)[0], body.length("upperarm_l", "lowerarm_l") + body.length("lowerarm_l", "hand_l")
    palm = np.asarray(k["free"][0], float) * size + UP * flat * body.palm("l")[1]

    def leaning(more):
        """Sets the trunk, leaning over to the left by so many degrees more, and says by how many metres the left arm is too short then."""
        C = lean(np.array(k["chest"], float) - [0, 0, more])
        for n, t in (("spine_01", 0.30), ("spine_02", 0.62), ("spine_03", 1)):
            P.D[n] = part_way(P.D["pelvis"], C, t)
        P.D["clavicle_l"] = C @ turn(UP, SIDES["l"] * k["free"][3][2]) @ turn(FRONT, SIDES["l"] * k["free"][3][1])
        return C, np.linalg.norm(palm - body.place(P, "upperarm_l")) - 0.985 * arm

    # In a thick skirt one sits higher. Who cannot reach the ground from there leans over until the hand is on it.
    low, high = 0.0, 30.0 * flat
    if leaning(0)[1] > 0 and high > 0:
        for _ in range(9):
            low, high = (low, 0.5 * (low + high)) if leaning(0.5 * (low + high))[1] < 0 else (0.5 * (low + high), high)
        low = high
    C = leaning(low)[0]
    P.D["neck_01"], P.D["head"] = part_way(C, head, 0.5), head
    for s, n in (("l", "free"), ("r", "near")):
        at, elbow, fingers, (flat, up, aside) = (np.asarray(v, float) for v in (*k[n], (0, 3, -6))[:4])
        x = SIDES[s]
        P.D["clavicle_" + s] = C @ turn(UP, x * aside) @ turn(FRONT, x * up)
        body.bend(P, "upperarm_" + s, "lowerarm_" + s, "hand_" + s, at * size + UP * flat * body.palm(s)[1], elbow)
        along = body.offset("hand_" + s, "middle_01_" + s)
        # The hand turns as little as it can from the forearm.
        arm = P.D["lowerarm_" + s]
        a, b = unit(arm @ along), unit(fingers)
        ax, sin = np.cross(a, b), np.linalg.norm(np.cross(a, b))
        P.D["hand_" + s] = arm if sin < 1e-6 else turn(ax / sin, np.degrees(np.arctan2(sin, a @ b))) @ arm
    body.relax(P)
    for s in "lr":
        body.curl(P, s, 5)
    flat = k["free"][3][0]
    if flat > 0:  # Palm and fingers on the ground.
        along = body.offset("hand_l", "middle_01_l")
        to = np.asarray(k["free"][2], float) * [1, 0, 1]
        H = P.D["hand_l"] = part_way(P.D["hand_l"], carry(along, body.palm("l")[0], to, -UP), flat)
        for n in [n for n in P.D if n.endswith("_l") and n.startswith((*FINGERS, "thumb"))]:
            P.D[n] = part_way(P.D[n], H @ body.straight("l")[n], flat)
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


def moments_down(body, push):
    """push: the foot that is on the ground when it begins."""
    run = at_the(body, "sprint", LEAVES[push])
    arms = lambda free, near, down=LOOSE: dict(free=(free, (0.45, 0.10, -0.90), (0.90, -0.42, 0.10), down), near=(near, (-0.85, -0.4, -0.35), (0.32, 0.3, 0.9)))
    if push == "left":  # One last push while the hips already fall, and the right leg shoots ahead. Then the left knee drops and its foot trails under.
        first = [
            (0.080, change(run, hips=(0.01, 0.800, -0.01), tilt=(4, 8, 0), chest=(15, 0, -8), head=(6, 0, -2),
                          under=((0.05, 0.215, -0.47), (0.15, 0.1, 1), (0.05, -0.85, 0.52), (0, 0.52, 0.85)), ahead=((-0.09, 0.40, 0.26), (-0.05, 0.3, 1), (0, -0.05, 1), (0, 1, 0.05)),
                          **arms((0.44, 0.93, 0.00), (-0.26, 1.02, 0.26), (0, 4, 10)))),
            (0.165, change(FAST, hips=(0.02, 0.520, 0.00), tilt=(-14, 9, -8), chest=(-3, 1, -17), head=(6, 0, -5),
                          under=((0.09, 0.235, -0.17), (0.45, 0.0, 0.9), (-0.20, -0.97, -0.10), (0.05, -0.10, 0.99)), ahead=((-0.11, 0.24, 0.72), (-0.05, 0.6, 0.8), (-0.03, 0.55, 0.83), (0, 0.83, -0.55)),
                          **arms((0.62, 0.56, -0.02), (-0.19, 0.86, 0.32), (0, 6, 9)))),
        ]
    else:  # The right leg pushes off and has to come all the way. The left one is under the body already.
        first = [
            (0.060, change(run, hips=(-0.005, 0.835, -0.01), tilt=(6, 4, -3), chest=(16, 0, -6), head=(6, 0, -2),
                          under=((0.07, 0.40, -0.21), (0.12, 0.1, 1), (0.02, -0.92, 0.38), (0, 0.38, 0.92)), ahead=((-0.06, 0.225, -0.38), (-0.1, 0.1, 1), (-0.02, -0.80, 0.60), (0, 0.60, 0.80)),
                          **arms((0.44, 0.93, 0.00), (-0.26, 1.02, 0.26), (0, 4, 10)))),
            (0.155, change(FAST, hips=(0.02, 0.570, 0.00), tilt=(-10, 6, -8), chest=(0, 1, -15), head=(6, 0, -5),
                          under=((0.10, 0.245, -0.20), (0.40, 0.0, 0.92), (-0.20, -0.97, -0.10), (0.05, -0.10, 0.99)), ahead=((-0.12, 0.31, 0.15), (-0.08, 0.5, 0.86), (-0.03, 0.05, 1), (0, 1, -0.05)),
                          **arms((0.61, 0.62, -0.02), (-0.20, 0.90, 0.32), (0, 6, 9)))),
        ]
    return [(0.00, run), *first,
            (0.240, change(FAST, hips=(0.045, 0.245, 0.03), tilt=(-29, 7, -15), chest=(-17, 2, -27), head=(7, 0, -9),
                           under=((0.02, 0.105, 0.20), (0.68, 0.02, 0.72), (-0.66, -0.42, -0.62), (0.25, 0.05, 0.96)),
                           ahead=((-0.14, 0.150, 0.86 if push == "left" else 0.70), (-0.08, 0.95, 0.35), (-0.08, 0.80, 0.60), (0.02, 0.60, -0.80)), **arms((0.64, 0.17, -0.01), (-0.13, 0.70, 0.31), (0.5, 9, 6)))),
            # The hip meets the ground and gives. The chest is thrown a little further, and comes back.
            (0.300, change(FAST, hips=(0.05, 0.128, 0.045), tilt=(-37, 6, -19), chest=(-17, 2, -31), head=(11, 0, -9),
                           free=((0.630, 0.0, -0.025), (0.30, -0.05, -1), (1, 0, -0.05), (1, 17, 4)), near=((-0.09, 0.60, 0.32), (-0.85, -0.35, -0.40), (0.30, 0.35, 0.88)))),
            (0.390, change(FAST, hips=(0.05, 0.153, 0.04), tilt=(-33, 6, -16), chest=(-22, 2, -26), head=(2, 0, -7), near=((-0.10, 0.68, 0.29), (-0.85, -0.35, -0.40), (0.30, 0.48, 0.82)))),
            (DOWN, FAST)]


def moments_up(body):
    run = at_the(body, "run", JOINS)
    foot = lambda u, high, toes, back: ((-0.145 + 0.107 * u, high, SLOW["ahead"][0][2] - UP_AGAIN * u), (-0.05, 0.75 - 0.6 * u, 0.4 + 0.6 * u), toes, back)
    last = run["ahead"]
    flat = ((0.02, 0.0, 1), (0, 1, 0))
    return [
        (0.0, SLOW),
        # The heel digs in and the hips come off the ground, pulled ahead by the speed that is left.
        (0.17, change(SLOW, hips=(0.04, 0.310, 0.115), tilt=(-7, 3, -9), chest=(8, 1, -13), head=(4, 0, -3),
                      under=((-0.02, 0.105, 0.20), (0.62, 0.0, 0.78), (-0.62, -0.62, -0.48), (0.40, -0.10, 0.91)), ahead=foot(0.17, 0.100, (-0.04, 0.22, 0.97), (0, 0.97, -0.22)),
                      free=((0.52, 0.18, -0.06), (0.5, 0.1, -0.85), (0.80, -0.60, -0.10), (0.1, 6, 8)), near=((-0.18, 0.74, 0.36), (-0.85, -0.4, -0.35), (0.3, 0.3, 0.9)))),
        (0.40, change(SLOW, hips=(0.0, 0.590, 0.115), tilt=(10, 2, -3), chest=(24, 0, -5), head=(5, 0, -1),
                      under=((0.045, 0.225, -0.23), (0.36, -0.1, 0.93), (-0.12, -0.96, 0.10), (0.05, 0.10, 0.99)), ahead=foot(0.40, 0.094, *flat),
                      free=((0.45, 0.60, 0.04), (0.6, 0.0, -0.8), (0.3, -0.5, 0.8), LOOSE), near=((-0.24, 0.86, 0.38), (-0.85, -0.4, -0.35), (0.3, 0.3, 0.9)))),
        (0.70, change(run, hips=(-0.015, 0.790, 0.07), tilt=(19, 3, 3), chest=(31, 0, 0), head=(6, 0, 0),
                      under=((0.065, 0.330, -0.31), (0.12, 0.1, 1), (0, -0.85, 0.52), (0, 0.52, 0.85)), ahead=foot(0.70, 0.094, *flat))),
        (1.0, change(run, ahead=(last[0] * [1, 1, 0] + [0, 0, SLOW["ahead"][0][2] - UP_AGAIN], *last[1:]))),
    ]


def clips(body):
    """name: poses, info. Sliding goes from fast to slow over its clip, and getting up goes by the way made: the foot ahead stays where it is on the ground."""
    up = moments_up(body)
    over = lambda f, n: [f(i / n) for i in range(n + 1)]
    for push in ("left", "right"):
        down = moments_down(body, push)
        yield f"slide-down-{push}", over(lambda u: pose(body, through(down, u * DOWN)), round(DOWN * 60)), dict(length=DOWN)
    yield "slide-on", over(lambda u: pose(body, through([(0, FAST), (1, SLOW)], u)), 8), dict(length=1.0)
    yield "slide-up", over(lambda u: pose(body, through(up, u)), 20), dict(length=1.0, way=UP_AGAIN, joins=JOINS)
