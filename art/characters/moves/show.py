"""Whole movements for places that show one Hunter up close, such as the Hunter picker: the idle with a weapon in one clip,
and what each of them does when they are picked. They begin and end in the first moment of the idle."""
import numpy as np

from arms import along_keys, ease, look, put_hand, trunk
from body import FINGERS, FRONT, UP, carry, part_way, turn, unit
import stand
from where import hunter


def together(body, idle, low):
    """The idle with the arms of another clip, which was made for the same moment and an upright chest."""
    out = []
    for i, P in enumerate(idle):
        C = P.D["spine_03"]
        k = i / (len(idle) - 1) * (len(low) - 1)
        a, b = low[int(k)], low[min(int(k) + 1, len(low) - 1)]
        k -= int(k)
        for n in a.D:
            if n.endswith(("_l", "_r")) and not n.startswith(("thigh", "calf", "foot", "ball", "eye")):
                P.D[n] = C @ a.D["spine_03"].T @ part_way(a.D[n], b.D.get(n, a.D[n]), k)
        R = part_way(a.D["weapon"], b.D["weapon"], k)
        P.D["weapon"] = C @ a.D["spine_03"].T @ R
        grip = lambda q: q.D["hand_r"].T @ (q.weapon - body.place(q, "hand_r"))
        P.weapon = body.place(P, "hand_r") + P.D["hand_r"] @ (grip(a) * (1 - k) + grip(b) * k)
        out.append(P)
    return out


# What they do now and then while nothing happens. Each begins and ends in the first moment of the idle, so the game can put it between two rounds of it.
# at: when, in seconds. over: on to the other leg, from 0 to 1. shrug, dip, chest, head, eyes: as in stand.living(). turned, moved: the weapon, from where it rests across the body.
# up: how far a weapon in one hand is raised to be looked at. blinks: when.
HABITS = dict(
    # A look at the weapon: it comes up and rolls towards the face, the eyes go along it, and it sinks back. Rolled the other way, the left wrist has to bend too far.
    check=dict(at=(0, 0.55, 1.15, 1.9, 2.9, 3.5, 4.1, 4.75, 5.25), over=(0, 0, 0.1, 0.15, 0.15, 0.1, 0, 0, 0), shrug=(0, 0.15, 0.1, 0, 0, 0.1, 0.25, 0, 0), dip=(0, 0.004, 0, 0, 0, 0, 0.006, 0, 0),
               chest=((0, 0, 0), (-2, 0, 0), (-3, 3, 0), (-3, 4, 1), (-3, 3, 1), (-2, 0, 0), (1, 0, 0), (0, 0, 0), (0, 0, 0)),
               head=((0, 0, 0), (-9, 4, 1), (-20, 9, 4), (-23, 12, 6), (-21, 5, 5), (-10, 0, 1), (2, 0, -1), (1, 0, 0), (0, 0, 0)),
               eyes=((0, 0), (4, -14), (8, -16), (10, -18), (0, -18), (0, -4), (0, 2), (0, 0), (0, 0)),
               turned=((0, 0, 0), (9, -2, -4), (21, -8, -14), (25, -10, -19), (22, -8, -12), (13, -4, -5), (-3, 1, 2), (1, 0, -1), (0, 0, 0)),
               moved=((0, 0, 0), (0.005, 0.025, 0.015), (0.015, 0.070, 0.050), (0.020, 0.078, 0.060), (0.015, 0.074, 0.055), (0.010, 0.040, 0.030), (0, -0.008, 0), (0, 0.002, 0), (0, 0, 0)),
               up=(0, 0.3, 0.95, 1, 1, 0.7, 0.05, 0, 0), blinks=(0.5, 3.0, 4.2)),
    # Loosening up: over to the other leg, the shoulders roll, the head goes from side to side, and the weapon is hitched up into a better place.
    loosen=dict(at=(0, 0.6, 1.2, 1.75, 2.3, 2.95, 3.5, 4.2, 4.75, 5.25), over=(0, 0.35, 0.95, 1, 1, 0.95, 0.6, 0.1, 0, 0), shrug=(0, 0.2, 0.9, 1.3, 0.5, 0, 0, 0.2, 0, 0),
                dip=(0, 0.006, 0.004, 0, 0, 0.002, 0.008, 0.004, 0, 0),
                chest=((0, 0, 0), (0, -2, 0), (2, -3, 0), (4, -1, 0), (3, 2, 0), (0, 2, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)),
                head=((0, 0, 0), (-2, 4, 3), (2, 7, 11), (6, 0, 4), (3, -7, -11), (-1, -9, -5), (-1, -3, 0), (1, 0, 0), (0, 0, 0), (0, 0, 0)),
                eyes=((0, 0), (0, -2), (-6, 0), (0, -4), (6, 0), (4, 0), (0, 0), (0, 0), (0, 0), (0, 0)),
                turned=((0, 0, 0), (1, 0, 0), (3, -2, 2), (4, -3, 3), (2, -2, 0), (0, 0, 0), (12, -4, -5), (-4, 2, 2), (1, 0, 0), (0, 0, 0)),
                moved=((0, 0, 0), (0, 0, 0), (0, 0.010, 0), (0, 0.014, 0.004), (0, 0.004, 0), (0, -0.004, 0), (0.008, 0.062, 0.030), (0, -0.012, 0), (0, 0.003, 0), (0, 0, 0)),
                up=(0,) * 10, blinks=(1.2, 2.4, 3.5)))


# Where a weapon in one hand is looked at, as in arms.Weapon.grip(). A pistol keeps pointing at the ground ahead and never at their own legs.
RAISED = dict(pistol=((-0.075, -0.270, 0.330), (0.22, -0.50, 0.84), (0.42, -0.80, -0.42)), mallet=((-0.075, -0.330, 0.345), (0.66, 0.22, 0.72), (0.20, -0.95, 0.24)),
              other=((-0.055, -0.235, 0.330), (0.62, 0.42, 0.66), (0.15, -0.86, 0.48)))


def habit(body, who, name, g, fps=30):
    """g: their weapon, an arms.Weapon."""
    k, ways = HABITS[name], hunter(who).WAYS
    n, moment = k["at"][-1], stand.living(body, who)
    breaths = 2 * np.pi * round(n / (stand.SECONDS / 4)) / n
    keys = lambda what, t: along_keys(k["at"], k[what], t)
    raised = g.grip(*RAISED.get(g.kind, RAISED["other"]), (0, 0, 0)) if g.kind != "long" else None
    poses, arms = [], []
    for i in range(round(n * fps) + 1):
        t = i / fps
        breath = -np.cos(breaths * t)
        P = moment(0, breath, *(float(keys(m, t)) for m in ("over", "shrug", "dip")), *(keys(m, t) for m in ("chest", "head", "eyes")))
        if g.kind == "long":
            arms.append(g.at_rest(ways, stand.SECONDS, 0, g.across, breath, keys("turned", t), keys("moved", t)))
        else:
            P = g.beside(P, *ways["beside"]) if "beside" in ways else g.in_hand(P)
            up = float(keys("up", t))
            if up > 0:
                C, C1 = P.D["spine_03"], raised.D["spine_03"]
                for m in [m for m in P.D if m.endswith("_r") and not m.startswith(("thigh", "calf", "foot", "ball", "eye"))]:
                    P.D[m] = part_way(P.D[m], C @ C1.T @ raised.D[m], up)
                g.in_hand(P)
        poses.append(P)
    if arms:
        poses = together(body, poses, arms)
    return poses, dict(length=n, events=[dict(name="blink", time=t) for t in k["blinks"]])


# What the left hand does is in PICKED in hunters/<id>/__init__.py. Seen from the head: where the wrist goes, where the knuckles point, and the way from the first finger to the last.
# fingers: how far each one closes, in degrees per joint. nod: how the head moves. at: when.

ELBOW = np.array([0.45, -0.90, 0.45])  # Low and ahead, as people greet. Out to the side it lifts the whole sleeve.


def picked(body, who, base, fps=30):
    """base() gives the first moment of the idle with the weapon."""
    k = hunter(who).PICKED
    n = k["length"]
    at0 = body.P0
    along0, across0 = at0["middle_01_l"] - at0["hand_l"], at0["pinky_01_l"] - at0["index_01_l"]
    poses = []
    for i in range(round(n * fps) + 1):
        t = i / fps
        P = base()
        C0, H0 = P.D["spine_03"], P.D["head"]
        w = ease(0.04, k["at"][0], t) * (1 - ease(k["at"][-1], n - 0.05, t))
        nod = float(along_keys([0, *[a for a, _ in k["nod"]], n], [0, *[b for _, b in k["nod"]], 0], t))
        C = look(1.5 * w, 3 * w) @ C0
        head = look(nod, 2 * w, -2 * w) @ H0
        # The weapon stays with the right arm, which moves with the chest.
        D, places = body.solve(P)
        for m in [q for q in P.D if q.endswith(("_l", "_r")) and not q.startswith(("thigh", "calf", "foot", "ball", "eye"))]:
            P.D[m] = C @ C0.T @ D[m]
        grip = D["hand_r"].T @ (P.weapon - places["hand_r"])
        trunk(body, P, C, head)
        P.D["weapon"] = C @ C0.T @ P.D["weapon"]
        P.weapon = body.place(P, "hand_r") + P.D["hand_r"] @ grip
        for s in "lr":
            P.D["eye_" + s] = head @ look(-nod * 0.8, 0)
        if w > 0:
            wrist, points, across = (along_keys(k["at"], k[m], t) for m in ("wrist", "points", "across"))
            size = body.hip / 0.987
            eyes = 0.5 * (body.place(P, "eye_l") + body.place(P, "eye_r"))
            hand = head @ carry(along0, across0, points, across)
            begin, start = body.place(P, "hand_l"), P.D["hand_l"]
            # The elbow sets off from where it is.
            joint, elbow = body.place(P, "upperarm_l"), body.place(P, "lowerarm_l")
            rest = unit((elbow - joint) - unit(begin - joint) * ((elbow - joint) @ unit(begin - joint)))
            # Off the weapon to the outside first, then up.
            goal = begin * (1 - w) + (eyes + head @ (wrist * size)) * w + C @ np.array([0.10, -0.02, 0.05]) * np.sin(np.pi * w) * size
            turned = part_way(start, hand, w)
            D = {"hand_l": turned}
            for f, a in zip(FINGERS + ("thumb",), (*k["fingers"], k["thumb"])):
                q = hand
                for j in (1, 2, 3):
                    m = f"{f}_0{j}_l"
                    q = q @ turn(across0, body.closes * a * (1 if j < 3 else 0.7) * (1 if f != "thumb" or j > 1 else 0))
                    D[m] = turned @ part_way(start.T @ P.D[m], hand.T @ q, w)
            P.D["clavicle_l"] = turn(C @ UP, -6 * w) @ turn(C @ FRONT, 9 * w) @ P.D["clavicle_l"]
            put_hand(body, P, "l", (np.eye(3), np.zeros(3)), goal, D, rest * (1 - w) + C @ ELBOW * w)
        poses.append(P)
    return poses, dict(length=n, faces=[dict(name=k["face"], start=round(k["at"][0] - 0.1, 2), end=round(n - 0.35, 2))])
