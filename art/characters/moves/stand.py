"""Standing. Nobody stands still: they breathe, shift their weight from one leg to the other, look around and move their hands.
The feet stay where they are the whole time."""
import numpy as np

from arms import ease, look, trunk
import clear
from body import FINGERS, FRONT, LEFT, SIDES, UP, Pose, carry, turn, unit
from gait import foot_at
from where import hunter

FEET = dict(l=(0.120, 0.045, 11), r=(0.130, -0.055, -20))  # To the side, ahead, and which way the toes point.
SECONDS = 14.0
# With a weapon up they stand like someone who expects a push: feet apart, the left one ahead, knees soft, hips turned away and a little forward.
READY = dict(l=(0.160, 0.190, -3), r=(0.200, -0.175, -46))
READY_SECONDS = 5.6

# How a Hunter stands around is in WAYS in hunters/<id>/__init__.py. first: the leg that carries them at the start. looks: when they turn to look at something, how far to the left and up in degrees.
# beside: how far the arm with a short weapon is off the body and that hand turned out, in degrees, where a wide skirt would swallow it.
# wide: how far their arms are away from the body. hands: when a hand moves its fingers. shrug: when they roll their shoulders. sway: how much they move.


def feet(body, P, places=FEET):
    """Both feet in their places. Returns how far the longer leg is stretched."""
    size, far = body.hip / 0.987, []
    for s, (x, z, way) in places.items():
        ball = np.array([SIDES[s] * x, 0, z]) * size + turn(UP, way) @ (body.P0["ball_" + s] - body.P0["foot_" + s]) * [1, 0, 1]
        a, P.D["foot_" + s] = foot_at(body, s, 0.0, way, ball)
        far.append(body.bend(P, "thigh_" + s, "calf_" + s, "foot_" + s, a, turn(UP, way * 0.8 + SIDES[s] * 3) @ FRONT))
    return max(far)


def hang(body, P, s, C, wide=11, forward=1.0, elbow=17, inward=26, curl=0.0):
    """An arm hanging beside the body, the back of the hand turned a little to the front."""
    x = SIDES[s]
    out = turn(FRONT, x * wide) @ turn(LEFT, -forward)
    u = out @ -UP
    hinge = out @ turn(UP, -x * 12) @ LEFT
    l = turn(FRONT, -x * wide * 0.35) @ turn(hinge, -elbow) @ u
    u0, l0 = body.offset(f"upperarm_{s}", f"lowerarm_{s}"), body.offset(f"lowerarm_{s}", f"hand_{s}")
    P.D["upperarm_" + s] = C @ carry(u0, np.cross(u0, l0), u, np.cross(u, l))
    L = C @ carry(l0, np.cross(u0, l0), l, np.cross(u, l))
    ax = C @ unit(l)
    P.D["lowerarm_" + s] = turn(ax, x * inward * 0.6) @ L
    P.D["hand_" + s] = turn(ax, x * inward) @ L
    body.relax(P, s)
    if curl:
        body.curl(P, s, curl)


def hips(body, P, x, z, drop, places=FEET):
    """Stand as tall as the feet and the turned hips allow, then `drop` lower."""
    size, low, high = body.hip / 0.987, -0.12, 0.04
    P.at = body.P0["pelvis"] + np.array([x, 0, z]) * size
    for _ in range(18):
        y = (low + high) / 2
        P.at[1] = body.P0["pelvis"][1] + y
        low, high = (y, high) if feet(body, P, places) < 0.9965 else (low, y)
    P.at[1] = body.P0["pelvis"][1] + low - drop * size
    feet(body, P, places)


def stand(body, arms=True, weight=0.0, breath=0.0, drop=0.0, chest=(0, 0, 0), head=(0, 0, 0), eyes=(0, 0), drift=(0, 0), shrug=0.0, wide=11, curl=None, forward=0.0):
    """One moment. weight: 1 all on the left leg, -1 all on the right. breath: from -1 out to 1 in. chest, head: pitch, yaw, roll. eyes: yaw, pitch, seen from the head."""
    P = Pose(body.P0["pelvis"])
    P.D["pelvis"] = turn(UP, -3 + 3.0 * weight) @ turn(FRONT, 3.4 * weight) @ turn(LEFT, 1.0)
    hips(body, P, 0.044 * weight + drift[0], -0.004 + drift[1], drop)
    C = look(1.0 + 0.9 * breath + chest[0], -1.5 * weight + chest[1], 1.6 * weight + chest[2])
    trunk(body, P, C, look(head[0] + 0.3 * breath, head[1], head[2]))
    if any(eyes):
        for s in "lr":
            P.D["eye_" + s] = P.D["head"] @ look(eyes[1], eyes[0])
    if arms:
        for s, x in SIDES.items():
            P.D["clavicle_" + s] = C @ turn(UP, x * 5 * shrug) @ turn(FRONT, x * (0.4 + 1.1 * breath + 7 * shrug))
            hang(body, P, s, C, wide=wide + 0.6 * breath - x * 1.2 * weight, forward=forward + 0.5 * breath + 5 * drift[1] * 10, elbow=17 + 1.2 * breath + 5 * shrug,
                 curl=(curl or {}).get(s, 0))
        outside(body, P, "stand")
    return P


def outside(body, P, name):
    """Hanging arms lie on what is worn on the hips and not in it. How far out they have to hang for that is found once for each way to stand."""
    if not hasattr(body, "hangs"):
        body.hangs = {}
    for s in "lr":
        if (name, s) not in body.hangs:
            body.hangs[name, s] = clear.outward(body, [P], s)
        if body.hangs[name, s]:
            clear.hanging(body, P, s, body.hangs[name, s])


def stance(body, arms=False, t=0.0, drop=0.0, chest=(0, 0, 0), head=(0, 0, 0), wide=16, forward=3.0):
    """Ready for anything. The weapon turns the chest, so here it looks straight ahead. t: a moment in the small movements of someone who stands like this."""
    a = 2 * np.pi * t / READY_SECONDS
    breath, slow = -np.cos(2 * a) + 1, np.sin(a)
    P = Pose(body.P0["pelvis"])
    P.D["pelvis"] = turn(UP, -27 + 1.2 * slow) @ turn(LEFT, 6 + 0.4 * slow) @ turn(FRONT, 0.5 * slow)
    hips(body, P, -0.012 + 0.008 * slow, 0.022 + 0.004 * np.sin(2 * a), 0.026 + drop - 0.0015 * breath, READY)
    C = look(-1.0 - chest[0] + 0.5 * breath, chest[1], chest[2])
    trunk(body, P, C, look(*head))
    if arms:
        for s, x in SIDES.items():
            P.D["clavicle_" + s] = C @ turn(FRONT, x * 0.4)
            hang(body, P, s, C, wide=wide, forward=forward, elbow=24)
        outside(body, P, "ready")
    return P


def round_and_round(t, seed, seconds):
    """A slow drift that comes back to where it began. From about -1 to 1."""
    r = np.random.default_rng(seed)
    return sum(np.sin(2 * np.pi * (k * t / seconds + r.random())) * a for k, a in ((2, 0.45), (3, 0.35), (5, 0.25), (7, 0.15)))


def idle(body, who, fps=30):
    """The living loop."""
    moment = living(body, who)
    blinks = sorted([at + 0.02 for at, *_ in hunter(who).WAYS["looks"]] + [2.6, 8.0, 13.2])
    return [moment(i / fps) for i in range(round(SECONDS * fps) + 1)], dict(length=SECONDS, events=[dict(name="blink", time=round(float(q), 3)) for q in blinks])


def living(body, who):
    """moment(t): how they stand at a time of the living loop. More can be added to one moment: breath instead of the loop's own, `over` to the other leg from 0 to 1,
    shrug, dip in metres, chest and head in degrees as in stand(), eyes in degrees to the left and up."""
    w, T = hunter(who).WAYS, SECONDS
    a, b = w["shifts"]
    side = 1 if w["first"] == "l" else -1
    looks = w["looks"]
    seed = sum(map(ord, who))

    def gaze(t, lag, takes):
        """Where they look at time t, `lag` seconds late, each turn taking so long."""
        now = np.array(looks[-1][1:], float)
        for (at, yaw, pitch) in [(at - T, *to) for at, *to in looks] + list(looks):  # What the last loop began goes on in this one.
            k = ease(at + lag, at + lag + takes, t)
            now = now + (np.array([yaw, pitch], float) - now) * k
        return now

    def moment(t, breath=None, over=0.0, shrug=0.0, dip=0.0, chest=(0, 0, 0), head=(0, 0, 0), eyes=(0, 0)):
        more, breath = (over, shrug, dip, chest, head, eyes), -np.cos(2 * np.pi * t * 4 / T) if breath is None else breath
        # On to the other leg and back. Each shift takes a good second.
        weight = side * (0.92 - 1.84 * ease(a, a + 1.25, t) + 1.84 * ease(b, b + 1.35, t))
        dip = np.exp(-((t - a - 0.6) / 0.35) ** 2) + np.exp(-((t - b - 0.65) / 0.35) ** 2)
        full, head, chest = gaze(t, 0, 0.07), gaze(t, 0.05, 0.62), gaze(t, 0.16, 1.0)
        turned = 0.80 * head
        drift = [0.004 * w["sway"] * round_and_round(t, seed + q, T) for q in (0, 1)]
        nod = [0.8 * w["sway"] * round_and_round(t, seed + q, T) for q in (2, 3, 4)]
        shrug = np.exp(-((t - w["shrug"]) / 0.42) ** 2)
        over, shrugs, lower, leans, nods, sees = more
        curl = {s: 9 * sum(np.exp(-((t - at - 0.5 * q) / 0.22) ** 2) for h, at in w["hands"] if h == s for q in (0, 1)) + 2.0 * round_and_round(t, seed + 7 + (s == "l"), T) for s in "lr"}
        weight *= 1 - 2 * over
        return stand(body, weight=weight, breath=breath, drop=0.006 * dip + lower, chest=(leans[0], 0.20 * chest[0] + leans[1], leans[2]), wide=w["wide"], shrug=0.8 * shrug + shrugs,
                     drift=drift, curl=curl,
                     head=(-1.5 + turned[1] + nod[0] + nods[0], turned[0] + 1.2 * nod[1] + nods[1], 0.10 * turned[0] * 0.6 - 0.9 * weight + 0.7 * nod[2] + nods[2]),
                     eyes=tuple(np.clip(full - turned + sees, -24, 24)))

    return moment
