"""Walking and running, one stride per clip: from the left foot meeting the ground until it does so again.

While a foot carries weight it moves back at exactly the speed of the clip, so it stands still on the ground in the game.
The numbers follow measured human strides: how long a foot stays down, how far the knee and hip bend, how the hips turn and drop."""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import brentq

from body import FRONT, LEFT, SIDES, UP, Pose, carry, part_way, turn, unit

FPS = 30
wave = lambda phase, top=0.0: np.cos(2 * np.pi * (phase - top))

# down: share of the stride a foot is on the ground. straight: how far the leg is stretched when its foot lands and when it leaves; this and the leg's
# length decide how long a step is. drop, bounce: hips below standing height, and half of their rise and fall. roll: pitch of the foot while it is down
# (share of that time, degrees), raised heel positive. swing: thigh forward, knee bend, foot pitch at moments between leaving and meeting the ground.
# lean, twist, list, shift: the body. arms: swing and bent elbows. fist: how far the hands are closed.
STYLES = dict(
    walk=dict(speed=1.8, down=0.58, straight=(0.990, 0.960), drop=0.036, bounce=0.020, roll=((0, -20), (0.16, 0), (0.55, 3), (1, 56)),
              swing=((0.33, 4, 62, 52), (0.62, 24, 48, 10), (0.86, 27, 14, -14)), lean=4, twist=6, chest=5, list=4, shift=0.022, narrow=0.075, arms=(20, 24), fist=4, nod=1.0),
    jog=dict(speed=3.2, down=0.37, straight=(0.965, 0.980), drop=0.075, bounce=0.020, roll=((0, -9), (0.15, 0), (0.45, 5), (1, 56)),
             swing=((0.33, 6, 78, 72), (0.62, 32, 72, 26), (0.87, 35, 28, -8)), lean=11, twist=6, chest=4, list=3.5, shift=0.014, narrow=0.075, arms=(24, 78), fist=15, nod=1.2),
    run=dict(speed=4.6, down=0.275, straight=(0.975, 0.990), drop=0.060, bounce=0.034, roll=((0, -7), (0.14, 0), (0.42, 6), (1, 62)),
             swing=((0.30, 4, 92, 88), (0.60, 36, 92, 40), (0.86, 42, 38, -4)), lean=15, twist=7, chest=8, list=4, shift=0.010, narrow=0.060, arms=(34, 88), fist=20, nod=1.6),
    sprint=dict(speed=6.6, down=0.215, straight=(0.965, 0.994), drop=0.062, bounce=0.028, roll=((0, 6), (0.2, 4), (0.42, 10), (1, 66)),
                swing=((0.28, 3, 112, 104), (0.58, 48, 108, 48), (0.85, 55, 48, 4)), lean=20, twist=10, chest=11, list=4, shift=0.006, narrow=0.045, arms=(48, 92), fist=17, nod=1.6),
)
# Going backwards is a forward stride played in reverse, with shorter and flatter steps.
BACK = dict(
    walk=dict(straight=(0.975, 0.955), lean=2, swing=((0.35, 6, 46, 34), (0.64, 20, 38, 6), (0.86, 22, 14, -8))),
    jog=dict(straight=(0.955, 0.960), lean=3, drop=0.085, swing=((0.34, 8, 58, 40), (0.62, 28, 54, 12), (0.87, 30, 24, -6))),
    run=dict(straight=(0.965, 0.975), down=0.31, lean=3, drop=0.085, bounce=0.026, swing=((0.32, 8, 70, 54), (0.60, 32, 66, 18), (0.86, 36, 28, -6))),
)
# Which way the hips, the feet and the chest turn for each way of going. Weapons are held at the right shoulder, so there is less room to turn left.
WAYS = {"forward": (0, 0, 0, 0), "forward-left": (45, 24, 34, 6), "left": (90, 34, 52, 11), "back-left": (135, -30, -38, -6),
        "back": (180, 0, 0, 0), "back-right": (-135, 24, 34, 6), "right": (-90, -44, -58, -11), "forward-right": (-45, -28, -37, -6)}


def foot_at(body, s, pitch, heading, ball):
    """Ankle and turn of a foot whose ball (or heel, when the toes are up) stays where it is."""
    F = turn(UP, heading)
    R = F @ turn(LEFT, pitch)
    a = body.P0["foot_" + s]
    b = body.P0["ball_" + s] * [1, 0, 1]
    if pitch >= 0:  # Over the ball, which sits a little above the ground.
        pivot, at = body.P0["ball_" + s], np.asarray(ball, float) + UP * body.P0["ball_" + s][1]
    else:
        pivot, at = body.heel[s], np.asarray(ball, float) + F @ (body.heel[s] - b)
    return at + R @ (a - pivot), R


def foot_low(body, s, pitch, ankle, part):
    """How far above the ground the ball or the heel is, compared with standing on it."""
    p = body.heel[s] if part == "heel" else body.P0[part + s]
    return (ankle + turn(LEFT, pitch) @ (p - body.P0["foot_" + s]))[1] - p[1]


def stride(body, style, way):
    """One stride as a list of poses, its seconds and its speed."""
    k = dict(STYLES[style])
    go, hips, feet, chest = WAYS[way]
    backwards = abs(go) > 100
    if backwards:
        k.update(BACK[style])
    size = body.hip / 0.987
    m = turn(UP, go) @ FRONT  # Where they are going.
    f = -m if backwards else m  # Where the legs think they are going.
    out = turn(UP, 90) @ f  # Left of that.
    roll = PchipInterpolator(*np.array(k["roll"]).T)
    l1, l2 = np.mean(list(body.leg.values()), 0)
    high = body.hip - k["drop"] * size
    calm = 1 - 0.30 * abs(np.sin(np.radians(go - hips)))  # Smaller steps when they go sideways, seen from the hips.
    low = k["down"] / 2  # When the left foot is right under the body.

    def hips_at(p):
        up = wave(2 * p, 2 * low) * (1 if style == "walk" else -1)  # A runner is lowest over the foot, a walker highest.
        P = Pose(body.P0["pelvis"] + UP * size * (k["bounce"] * up - k["drop"]) + out * k["shift"] * wave(p, low))
        lean = turn(LEFT, 0.45 * k["lean"]) if backwards else turn(np.cross(UP, m), 0.45 * k["lean"])
        P.D["pelvis"] = lean @ turn(UP, hips - k["twist"] * wave(p, 0.02)) @ turn(FRONT, k["list"] * wave(p, low))
        return P

    apart = {s: SIDES[s] * 0.055 * (turn(UP, hips) @ LEFT @ f) for s in "lr"}  # The leading hip carries its foot ahead.

    def on_ground(s, x, pitch):
        return foot_at(body, s, pitch, feet, f * (x + apart[s]) + out * SIDES[s] * k["narrow"] * size)[0]

    def reach(p, x, pitch):
        """How far a leg is stretched with the ball of its foot at x. The longer of the two sides counts."""
        return max(np.linalg.norm(on_ground(s, x, pitch) - body.place(hips_at(p + q), "thigh_" + s)) / sum(body.leg[s]) for s, q in (("l", 0), ("r", 0.5)))
    ahead = brentq(lambda x: reach(0, x, roll(0)) - k["straight"][0], 0.15, 1.2)
    behind = brentq(lambda x: reach(k["down"], x, roll(1)) - k["straight"][1], -1.2, 0.0)
    travel = ahead - behind
    seconds = travel / k["speed"] / k["down"]
    n = round(seconds * FPS)

    def down(s, u):
        """The foot on the ground, u from 0 to 1."""
        pitch = float(roll(u))
        return on_ground(s, ahead - travel * u, pitch), pitch

    paths = {}
    for s in "lr":
        e = 1e-3
        a0, a1 = down(s, 0)[0], down(s, 1)[0]
        v0, v1 = (down(s, e)[0] - a0) / (e * k["down"]), (a1 - down(s, 1 - e)[0]) / (e * k["down"])
        up = 1 - k["down"]
        t, pts, pit = [0.0], [a1], [roll(1.0)]
        for u, thigh, knee, pitch in k["swing"]:
            th, kn = np.radians(thigh * (1 if thigh < 10 else calm)), np.radians(knee * calm)
            q = f * (l1 * np.sin(th) - l2 * np.sin(kn - th) + apart[s] * 0.6) + UP * (high - l1 * np.cos(th) - l2 * np.cos(kn - th))
            t.append(u * up), pts.append(q + out * SIDES[s] * (k["narrow"] + 0.012) * size), pit.append(pitch * calm if pitch > 0 else pitch)
        t.append(up), pts.append(a0), pit.append(roll(0.0))
        v0 = v0 * [0.8, 0, 0.8] - UP * (0.9 if style != "walk" else 0.35) * seconds
        paths[s] = (CubicSpline(t, np.array(pts), bc_type=((1, v1), (1, v0))), PchipInterpolator(t, pit))

    def leg(P, s, p):
        p = (p - (0 if s == "l" else 0.5)) % 1
        F = turn(UP, feet)
        if p < k["down"]:
            u = p / k["down"]
            a, pitch = down(s, u)
            toes = F if pitch > 0 else None
        else:
            u = p - k["down"]
            a, pitch = paths[s][0](u), float(paths[s][1](u))
            # Neither toe nor heel drags over the ground.
            up = np.sin(np.pi * u / (1 - k["down"])) ** 0.7 * 0.045 * size
            under = min(foot_low(body, s, pitch, a, bone) for bone in ("ball_", "heel"))
            a = a + UP * 0.012 * size * np.logaddexp(0, (up - under) / (0.012 * size))
            fade = np.clip(1 - u / 0.10, 0, 1)
            toes = F @ turn(LEFT, pitch * (1 - 0.95 * fade) + 0.0) if fade > 0 and pitch > 0 else None
        R = F @ turn(LEFT, pitch)
        knee = unit(turn(UP, feet * 0.75 + hips * 0.25 + SIDES[s] * 5) @ FRONT)
        far = body.bend(P, "thigh_" + s, "calf_" + s, "foot_" + s, a, knee)
        P.D["foot_" + s] = R
        if toes is not None:
            P.D["ball_" + s] = toes
        return far

    poses, far = [], 0
    for i in range(n + 1):
        p = i / n
        p = 1 - p + k["down"] if backwards else p  # Reversed, a stride starts where it would have ended.
        P = hips_at(p)
        far = max(far, leg(P, "l", p), leg(P, "r", p))
        upper(body, P, k, p, m, backwards, chest)
        poses.append(P)
    return poses, dict(length=round(seconds, 4), speed=k["speed"], direction=go, cadence=round(120 / seconds), stretched=round(float(far), 3))


def upper(body, P, k, p, m, backwards, aside):
    """Chest, head and swinging arms."""
    into = np.cross(UP, m) * [1, 0, 0.45]  # Ahead they lean into the run, sideways much less.
    lean = turn(into, k["lean"] * 0.8 * np.linalg.norm(into)) @ turn(LEFT, k["lean"] * 0.2) if not backwards else turn(LEFT, k["lean"])
    breath = turn(LEFT, 1.2 * wave(2 * p, k["down"]))
    C = lean @ breath @ turn(UP, aside + k["chest"] * wave(p, 0.03)) @ turn(FRONT, -0.35 * k["list"] * wave(p, k["down"] / 2))
    H = P.D["pelvis"]
    for n, t in (("spine_01", 0.30), ("spine_02", 0.62), ("spine_03", 1)):
        P.D[n] = part_way(H, C, t)
    head = turn(LEFT, 0.30 * k["lean"] + k["nod"] * wave(2 * p, k["down"] + 0.12)) @ turn(UP, 0.12 * k["chest"] * wave(p, 0.03))
    P.D["neck_01"], P.D["head"] = part_way(C, head, 0.5), head
    swing, elbow = k["arms"]
    for s, x in SIDES.items():
        w = x * -wave(p, 0.02)  # Each arm goes forward with the other leg.
        P.D["clavicle_" + s] = C @ turn(UP, x * -8 * w) @ turn(FRONT, x * (2 + 3 * max(w, 0)))
        a = swing * w * (0.8 if w > 0 else 1.0) - (4 if elbow > 60 else 0)  # Forward positive.
        e = elbow + 0.35 * swing * w * (1 if elbow > 60 else 0.6)
        loose_arm(body, P, s, C, a, e)
    body.relax(P)
    for s in "lr":
        body.curl(P, s, k["fist"])


def loose_arm(body, P, s, C, forward, elbow, out=9, inward=14):
    """An arm that hangs from the shoulder. forward: swing of the upper arm. elbow: how far it is bent, in degrees."""
    x = SIDES[s]
    u = turn(LEFT, -forward) @ turn(FRONT, x * out) @ -UP
    hinge = turn(LEFT, -forward) @ turn(FRONT, x * out) @ turn(UP, -x * inward) @ LEFT
    l = turn(hinge, -elbow) @ u
    b = body.offset
    u0, l0 = b(f"upperarm_{s}", f"lowerarm_{s}"), b(f"lowerarm_{s}", f"hand_{s}")
    P.D["upperarm_" + s] = C @ carry(u0, np.cross(u0, l0), u, np.cross(u, l))
    P.D["lowerarm_" + s] = C @ carry(l0, np.cross(u0, l0), l, np.cross(u, l))
