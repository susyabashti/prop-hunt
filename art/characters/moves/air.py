"""Off the ground: the jump, the fall and the landing. The game lifts the Hunter; here the hips stay at the height where they stand."""
import numpy as np

import stand
from arms import along_keys, look, trunk
from body import FRONT, SIDES, UP, LEFT, Pose, turn
from gait import loose_arm

# Pushed off with the left leg, then the knees come up; from there on they hang ready for the ground.
# For each leg: thigh ahead, knee bent, toes down. For each arm: ahead, elbow bent, away from the body. All in degrees.
PUSHED = dict(l=(-14, 8, 48), r=(34, 62, 24), arm_l=(26, 48, 24), arm_r=(-20, 40, 26), lean=(7, -4))
TUCKED = dict(l=(20, 58, 26), r=(46, 74, 14), arm_l=(20, 58, 38), arm_r=(4, 52, 40), lean=(8, 3))
FALLING = dict(l=(9, 34, 24), r=(22, 40, 18), arm_l=(14, 44, 40), arm_r=(6, 42, 44), lean=(5, 8))


def between(a, b, k):
    return {n: np.array(a[n], float) * (1 - k) + np.array(b[n], float) * k for n in a}


def pose(body, k, wave=(0.0, 0.0)):
    P = Pose(body.P0["pelvis"] - UP * 0.01)
    P.D["pelvis"] = look(k["lean"][0] * 0.5, 0, 1.2 * wave[0])
    for s, x in SIDES.items():
        thigh, knee, toes = k[s]
        th, kn = np.radians(thigh + 3 * wave[1] * x), np.radians(knee + 4 * wave[0] * x)
        l1, l2 = body.leg[s]
        way = turn(UP, x * 7)
        goal = body.place(P, "thigh_" + s) + way @ (FRONT * (l1 * np.sin(th) - l2 * np.sin(kn - th)) - UP * (l1 * np.cos(th) + l2 * np.cos(kn - th))) + LEFT * x * 0.018
        body.bend(P, "thigh_" + s, "calf_" + s, "foot_" + s, goal, way @ FRONT)
        P.D["foot_" + s] = way @ turn(LEFT, toes)
    C = look(k["lean"][0], 0, 1.5 * wave[1])
    trunk(body, P, C, look(k["lean"][1], 0, 0))
    for s, x in SIDES.items():
        forward, elbow, out = k["arm_" + s]
        P.D["clavicle_" + s] = C @ turn(FRONT, x * 0.16 * out)
        loose_arm(body, P, s, C, forward + 3 * wave[0], elbow + 3 * wave[1], out + 4 * wave[1] * x)
    body.relax(P)
    for s in "lr":
        body.curl(P, s, 8)
    return P


def jump(body, fps=60, seconds=0.32):
    n = round(seconds * fps)
    ease = lambda t: t * t * (3 - 2 * t)
    return [pose(body, between(PUSHED, TUCKED, ease(i / n))) for i in range(n + 1)], dict(length=seconds)


def reach(body, fps=30, seconds=0.30):
    """From the top of the jump to the way down."""
    n = round(seconds * fps)
    ease = lambda t: t * t * (3 - 2 * t)
    return [pose(body, between(TUCKED, FALLING, ease(i / n))) for i in range(n + 1)], dict(length=seconds)


def fall(body, fps=20, seconds=1.6):
    n = round(seconds * fps)
    w = lambda t, k, a: np.sin(2 * np.pi * (k * t + a))
    return [pose(body, FALLING, (0.6 * w(i / n, 1, 0) + 0.4 * w(i / n, 2, 0.3), 0.6 * w(i / n, 1, 0.3) + 0.4 * w(i / n, 3, 0.1))) for i in range(n + 1)], dict(length=seconds)


def land(body, fps=60, seconds=0.50):
    """Into the knees and up again, to the stance."""
    out = []
    for i in range(round(seconds * fps) + 1):
        t = i / fps
        at = [0, 0.09, 0.16, 0.34, seconds]
        k = lambda *v: float(along_keys(at, v, t))
        P = stand.stance(body, arms=True, drop=k(0.028, 0.128, 0.113, 0.018, 0), chest=(k(4, 13, 12, 3, 0), 0, 0), head=(k(-2, -5, -3, 0, 0), 0, 0), wide=k(30, 26, 22, 18, 16), forward=k(4, 10, 8, 4, 3))
        out.append(P)
    return out, dict(length=seconds)
