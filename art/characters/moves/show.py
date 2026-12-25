"""Whole movements for places that show one Hunter up close, such as the Hunter picker: the idle with a weapon in one clip,
and what each of them does when they are picked. They begin and end in the first moment of the idle."""
import numpy as np

from arms import along_keys, ease, look, put_hand, trunk
from body import FINGERS, FRONT, UP, carry, part_way, turn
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
            put_hand(body, P, "l", (np.eye(3), np.zeros(3)), goal, D, C @ (np.array([0.85, -0.75, 0.10]) * (1 - w) + ELBOW * w))
        poses.append(P)
    return poses, dict(length=n, faces=[dict(name=k["face"], start=round(k["at"][0] - 0.1, 2), end=round(n - 0.35, 2))])
