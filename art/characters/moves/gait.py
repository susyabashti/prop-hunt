"""Walking and running, one stride per clip: from the left foot meeting the ground until it does so again.

While a foot carries weight it moves back at exactly the speed of the clip, so it stands still on the ground in the game.
How the body leans, rolls and twists over each step, and the path of the free leg, are averages of real runners from the
Carnegie Mellon motion capture database (mocap.cs.cmu.edu, funded by NSF EIA-0196217), checked against film of people
who run with a rifle."""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import brentq

import clear
from body import FRONT, LEFT, SIDES, UP, Pose, carry, part_way, turn, unit

FPS = 30
wave = lambda phase, top=0.0: np.cos(2 * np.pi * (phase - top))


def sway(terms, p):
    """Waves on top of each other. Each is: how often in a stride, how far, and when it is at its most."""
    return sum(far * np.cos(2 * np.pi * often * (p - top)) for often, far, top in terms)


# down: share of the stride a foot is on the ground. straight: how far the leg is stretched when its foot lands and when it leaves; this and the leg's
# length decide how long a step is. drop: hips below standing height. roll: pitch of the foot while it is down (share of that time, degrees), raised heel
# positive. swing: thigh forward, knee bend, foot pitch at moments between leaving and meeting the ground. narrow: from the middle to the line of a foot.
# bent: they bow to where they look, whichever way they go, with the hips this far behind the feet. Without it they lean into the way they go.
# lean: how far the hips and the chest bow forward. nose: how far the head does. arms: swing and bent elbows. fist: how far the hands are closed.
# The rest are waves, see sway(). Turns are in degrees: twist to the left, bow forward, list to the right. Shifts are in metres: up, ahead and to the left.
# What is the same for both steps comes twice in a stride, what the left does and then the right once or three times.
STYLES = dict(
    walk=dict(speed=1.8, down=0.58, straight=(0.990, 0.960), drop=0.036, roll=((0, -20), (0.16, 0), (0.55, 3), (1, 56)),
              swing=((0.33, 4, 62, 52), (0.62, 24, 48, 10), (0.86, 27, 14, -14)), narrow=0.075, lean=(2, 5), nose=1, arms=(20, 24), fist=4,
              up=((2, 0.020, 0.29),), ahead=(), side=((1, 0.022, 0.29),),
              hips=dict(twist=((1, -6, 0.02),), bow=(), list=((1, 4, 0.29),)), chest=dict(twist=((1, 5, 0.03),), bow=((2, 1.2, 0.29),), list=((1, -1.6, 0.29),)), head=((2, 1, 0.70),)),
    jog=dict(speed=3.2, down=0.36, straight=(0.962, 0.980), drop=0.078, roll=((0, -9), (0.15, 0), (0.45, 6), (1, 62)),
             swing=((0.15, -24, 50, 86), (0.32, -4, 82, 98), (0.47, 20, 98, 84), (0.62, 35, 84, 50), (0.77, 39, 56, 16), (0.89, 34, 28, -6)),
             narrow=0.070, lean=(6, 13), nose=4, arms=(26, 82), fist=15,
             up=((2, 0.036, -0.13), (4, 0.002, -0.02)), ahead=((2, 0.016, -0.06),), side=((1, 0.010, 0.30),),
             hips=dict(twist=((1, 4.5, 0.07), (3, 0.6, 0.09)), bow=((2, 1.6, 0.18),), list=((1, 5.0, 0.30), (3, 1.6, 0.12))),
             chest=dict(twist=((1, 8, -0.05), (3, 1.0, 0.10)), bow=((2, 2.0, 0.13), (4, 0.4, -0.09)), list=((1, -3.0, 0.14),)), head=((2, 0.6, 0.30),)),
    run=dict(speed=4.6, down=0.285, straight=(0.960, 0.986), drop=0.074, roll=((0, -6), (0.14, 0), (0.42, 8), (1, 66)),
             swing=((0.15, -28, 54, 96), (0.32, -7, 90, 106), (0.47, 21, 108, 88), (0.62, 38, 100, 58), (0.77, 47, 74, 18), (0.89, 45, 42, -8)),
             narrow=0.055, lean=(11, 20), nose=7, arms=(36, 90), fist=20,
             up=((2, 0.035, -0.13), (4, 0.003, -0.08)), ahead=((2, 0.020, -0.07),), side=((1, 0.012, 0.28),),
             hips=dict(twist=((1, 7.0, 0.12), (3, 1.0, 0.08)), bow=((2, 1.8, 0.19),), list=((1, 7.0, 0.31), (3, 2.0, 0.11))),
             chest=dict(twist=((1, 11, -0.03), (3, 1.4, 0.10)), bow=((2, 3.4, 0.11), (4, 1.0, 0.05)), list=((1, -4.0, 0.15),)), head=((2, 0.8, 0.28),)),
    sprint=dict(speed=6.6, down=0.235, straight=(0.956, 0.990), drop=0.078, roll=((0, 3), (0.2, 3), (0.42, 11), (1, 68)),
                swing=((0.15, -30, 60, 100), (0.32, -5, 104, 110), (0.47, 26, 120, 92), (0.62, 47, 112, 64), (0.77, 57, 82, 26), (0.89, 53, 48, 0)),
                narrow=0.040, lean=(15, 29), nose=10, arms=(50, 94), fist=17,
                up=((2, 0.033, -0.14), (4, 0.004, -0.10)), ahead=((2, 0.018, -0.08),), side=((1, 0.014, 0.26),),
                hips=dict(twist=((1, 8.5, 0.12), (3, 1.2, 0.08)), bow=((2, 2.0, 0.20),), list=((1, 7.5, 0.31), (3, 2.4, 0.11))),
                chest=dict(twist=((1, 14, -0.03), (3, 1.6, 0.10)), bow=((2, 3.8, 0.12), (4, 1.2, 0.05)), list=((1, -6.5, 0.15),)), head=((2, 0.9, 0.28),)),
    # Crouched, after recordings of people who walk like that: the knees never straighten, the back leans far forward, and hips and head hardly go up and
    # down. Lower than those people went, as low as the soldiers in Call of Duty.
    sneak=dict(speed=1.2, down=0.62, straight=(0.730, 0.590), drop=0.425, bent=0.150, roll=((0, -6), (0.14, 0), (0.50, 5), (1, 44)),
               swing=((0.16, 24, 112, 50), (0.38, 50, 118, 36), (0.62, 74, 112, 14), (0.86, 84, 92, -4)), narrow=0.095, lean=(17, 42), nose=1, arms=(12, 62), fist=12,
               up=((2, 0.004, 0.20),), ahead=((2, 0.006, 0.14),), side=((1, 0.030, 0.31),),
               hips=dict(twist=((1, 5, 0.05),), bow=((2, 0.7, 0.10),), list=((1, 1.5, 0.30),)), chest=dict(twist=((1, 3, 0.0),), bow=((2, 0.6, 0.30),), list=((1, -1.2, 0.29),)), head=((2, 0.5, 0.70),)),
    crouch=dict(speed=2.5, down=0.48, straight=(0.770, 0.630), drop=0.415, bent=0.155, roll=((0, -5), (0.13, 0), (0.48, 6), (1, 50)),
                swing=((0.15, 20, 112, 62), (0.36, 48, 124, 48), (0.60, 74, 118, 22), (0.85, 85, 96, -2)), narrow=0.080, lean=(19, 44), nose=2, arms=(20, 74), fist=15,
                up=((2, 0.010, -0.10),), ahead=((2, 0.008, 0.0),), side=((1, 0.018, 0.30),),
                hips=dict(twist=((1, 6.5, 0.06),), bow=((2, 1.0, 0.15),), list=((1, 2.5, 0.30),)), chest=dict(twist=((1, 5, 0.0),), bow=((2, 1.0, 0.20),), list=((1, -1.8, 0.20),)), head=((2, 0.5, 0.40),)),
)
# Going backwards is a forward stride played in reverse, with shorter and flatter steps.
BACK = dict(
    walk=dict(straight=(0.975, 0.955), lean=(1, 2), nose=0, swing=((0.35, 6, 46, 34), (0.64, 20, 38, 6), (0.86, 22, 14, -8))),
    jog=dict(straight=(0.955, 0.960), lean=(1, 4), nose=1, drop=0.085, swing=((0.34, 8, 58, 40), (0.62, 28, 54, 12), (0.87, 30, 24, -6))),
    run=dict(straight=(0.965, 0.975), down=0.31, lean=(1, 5), nose=1, drop=0.085, swing=((0.32, 8, 70, 54), (0.60, 32, 66, 18), (0.86, 36, 28, -6))),
    sneak=dict(lean=(15, 38), nose=1),
    crouch=dict(lean=(16, 39), nose=1),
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
    """How far above the ground the ball, the heel or the toes are, compared with standing on it."""
    p = body.heel[s] if part == "heel" else body.P0["ball_" + s] + FRONT * 0.085 * body.hip if part == "toes" else body.P0[part + s]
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
    calm = 1 - 0.30 * abs(np.sin(np.radians(go - hips)))  # Smaller steps when they go sideways, seen from the hips.

    def hips_at(p):
        up, ahead, side = (sway(k[n], p) for n in ("up", "ahead", "side"))
        P = Pose(body.P0["pelvis"] + size * (UP * (up - k["drop"]) + f * ahead + out * side - FRONT * k.get("bent", 0)))
        bow = k["lean"][0] + sway(k["hips"]["bow"], p)
        P.D["pelvis"] = turn(LEFT if backwards or "bent" in k else np.cross(UP, m), bow) @ turn(UP, hips + sway(k["hips"]["twist"], p)) @ turn(FRONT, sway(k["hips"]["list"], p))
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
            hip = body.place(hips_at(k["down"] + u * up + (0 if s == "l" else 0.5)), "thigh_" + s)
            q = f * (hip @ f + l1 * np.sin(th) - l2 * np.sin(kn - th)) + UP * (hip[1] - l1 * np.cos(th) - l2 * np.cos(kn - th))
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
            under = min(foot_low(body, s, pitch, a, bone) for bone in (("toes", "heel") if "bent" in k else ("ball_", "heel")))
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
    clear.apart(body, poses)
    return poses, dict(length=round(seconds, 4), speed=k["speed"], direction=go, cadence=round(120 / seconds), stretched=round(float(far), 3))


def upper(body, P, k, p, m, backwards, aside):
    """Chest, head and swinging arms."""
    way = LEFT if backwards or "bent" in k else np.cross(UP, m) * [1, 0, 0.45]  # Ahead they lean into the run, sideways much less.
    twist, bow, list_ = (sway(k["chest"][n], p) for n in ("twist", "bow", "list"))
    lean = turn(way, k["lean"][1] * np.linalg.norm(way))
    C = lean @ turn(UP, aside + twist) @ turn(LEFT, bow) @ turn(FRONT, list_)
    H = P.D["pelvis"]
    for n, t in (("spine_01", 0.30), ("spine_02", 0.62), ("spine_03", 1)):
        P.D[n] = part_way(H, C, t)
    head = turn(LEFT, k["nose"] + sway(k["head"], p)) @ turn(UP, 0.12 * twist) @ turn(FRONT, 0.2 * list_)  # The eyes stay on the goal.
    P.D["neck_01"], P.D["head"] = part_way(C, head, 0.5), head
    swing, elbow = k["arms"]
    for s, x in SIDES.items():
        w = x * -wave(p, 0.02)  # Each arm goes forward with the other leg.
        P.D["clavicle_" + s] = C @ turn(UP, x * -8 * w) @ turn(FRONT, x * (2 + 3 * max(w, 0)))
        a = swing * w * (0.8 if w > 0 else 1.0) - (4 if elbow > 60 else 0)  # Forward positive.
        e = elbow + 0.35 * swing * w * (1 if elbow > 60 else 0.6)
        back = max(-w, 0) if elbow > 60 else 0  # Behind them the hand passes beside the hip, and the thumb turns out.
        loose_arm(body, P, s, C, a, e, 9 + 7 * back, 14 - 18 * back)
        forearm = P.D["lowerarm_" + s]
        P.D["hand_" + s] = turn(forearm @ body.offset("lowerarm_" + s, "hand_" + s), x * 56 * back) @ forearm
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
