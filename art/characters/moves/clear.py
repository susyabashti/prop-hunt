"""Keep a Hunter's left hand out of the weapon while it works it, and the weapon out of the body. The reloads come from the first-person clips, whose hands
are of another size, so the same movement would take thicker fingers through the metal. Here every frame of it is looked at against what moves: the weapon,
its magazine or shell and its bolt, slide or pump."""
import os
from types import SimpleNamespace

import numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates
from scipy.optimize import least_squares

import clasp
import gltf
import joints
from body import FRONT, LEFT, UP, cross, frame, turn, unit

RATE = 30  # Frames looked at in a second. Between those the hand goes over smoothly.
SOFT = 0.0012
# How much the hand would rather stay as it was: wrist (cm), turn of the hand, bend, aside, bend and bend of each finger, thumb. Turns in tenths of a radian.
CALM = np.concatenate([np.full(3, 0.9), np.full(3, 0.9), np.tile([0.30, 1.1, 0.30, 0.40], 4), [0.5, 0.5, 0.5, 0.35, 0.35]])
FAR = np.concatenate([np.full(3, 3.5), np.full(3, 6.0), np.tile([9, 2, 9, 7], 4), [4, 4, 4, 6, 6]])  # And how much at most.
NEAR, MANY = 0.012, 260  # Only points this close to the metal, in metres, can get into it by a small step, and so many of those tell enough.
STEADY = 1.6  # How much it would rather go on as in the frame before, against CALM.


def pieces(path, cache=os.path.join(clasp.HERE, "build", "holds")):
    """The parts of a weapon as others see it, each as a solid: {name of its node: solid}."""
    g, blob = gltf.read(path)
    out = {}
    for q in g["nodes"]:
        if "mesh" in q:
            V, F, n = [], [], 0
            for p in g["meshes"][q["mesh"]]["primitives"]:
                v = gltf.numbers(g, blob, p["attributes"]["POSITION"]).astype(float) + np.array(q.get("translation", (0, 0, 0)), float)
                V.append(v), F.append(gltf.numbers(g, blob, p["indices"]).reshape(-1, 3).astype(int) + n)
                n += len(v)
            os.makedirs(cache, exist_ok=True)
            out[q["name"]] = clasp.Solid.kept(np.concatenate(V), np.concatenate(F), os.path.join(cache, f"{os.path.basename(path)[:-4]}-{q['name']}.npz"))
    return out


def deep(solid, p):
    """How deep points are in a solid, in metres, below 0 outside."""
    return -map_coordinates(solid.d, ((p - solid.at) / solid.fine).T, order=1, mode="nearest")


ARMS = dict(upper=("shoulder", "upperarm", "elbow"), lower=("lowerarm", "forearm", "wrist"), hand=("hand", *clasp.ALL))
AWAY = "head", "eye", "calf", "knee", "foot", "ball"
CLOTH = 0.006  # So much the clothes on the chest give.
ARMPIT = 0.16  # So far from the shoulder an upper arm always touches the body.
BESIDE = 0.008  # And so deep a hand may press into the clothes on the body.


class Skin:
    """Skin and clothes of a Hunter from hips to neck, bent by the bones as the game does it, a point for every 6 mm."""

    def __init__(self, body):
        g, blob = body.g, body.blob
        self.names = [g["nodes"][j]["name"] for j in g["skins"][0]["joints"]]
        V, J, W = [], [], []
        for p in (p for m in g["meshes"] for p in m["primitives"]):
            v, j, w = (gltf.numbers(g, blob, p["attributes"][k]) for k in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
            V.append(v), J.append(j.astype(int)), W.append(w)
        V, J, W = (np.concatenate(q) for q in (V, J, W))
        part = np.array([self.part(n) for n in self.names])[J[np.arange(len(J)), W.argmax(1)]]
        one = np.unique(np.round(V / 0.006), axis=0, return_index=True)[1]
        one = one[part[one] != "away"]
        self.v, self.j, self.w, self.of = V[one].astype(float), J[one], W[one].astype(float), part[one]
        self.rest = np.array([body.P0[n] for n in self.names])

    @classmethod
    def on(cls, body):
        if not hasattr(body, "bent_skin"):
            body.bent_skin = cls(body)
        return body.bent_skin

    @staticmethod
    def part(bone):
        """trunk, away, or a part of an arm with its side."""
        if bone.startswith(AWAY):
            return "away"
        return next((f"{n}_{bone[-1]}" for n, names in ARMS.items() if bone.startswith(names)), "trunk")

    def points(self, D, at):
        """All points by the part they belong to, from the turns and places of the bones."""
        R, o, out = np.stack([D[n] for n in self.names]), np.stack([at[n] for n in self.names]), np.zeros_like(self.v)
        for k in range(self.j.shape[1]):
            j = self.j[:, k]
            out += self.w[:, k, None] * (np.einsum("nij,nj->ni", R[j], self.v - self.rest[j]) + o[j])
        return {n: out[self.of == n] for n in np.unique(self.of)}


class Trunk:
    """How far hips, belly and chest reach round the spine with all that is worn on them: the outermost point for every 2 cm of height and 10 degrees."""
    HIGH, WIDE = 0.02, 36

    def __init__(self, points, at):
        """points: skin and clothes of the trunk. at: places of the bones. Beside the armpits sleeve and body are one, so nothing counts there."""
        self.at, self.up = at["pelvis"], unit(at["neck_01"] - at["pelvis"])
        self.ahead = unit(FRONT - self.up * (self.up @ FRONT))
        self.side = cross(self.up, self.ahead)
        across = at["upperarm_l"] - at["upperarm_r"]
        wide = np.linalg.norm(across)
        points = points[((points - at["upperarm_r"]) @ self.up < -0.12) | (abs((points - (at["upperarm_l"] + at["upperarm_r"]) / 2) @ across) < 0.33 * wide * wide)]
        h, a, r = self.seen(points)
        self.low = np.floor(h.min() / self.HIGH)
        row = np.round(h / self.HIGH - self.low).astype(int)
        far = np.zeros((row.max() + 1, self.WIDE))
        np.maximum.at(far, (row, np.round(a).astype(int) % self.WIDE), r)
        # Wide clothes have few points: gaps get what is round them.
        there = [gaussian_filter1d(gaussian_filter1d(q, 1.5, axis=1, mode="wrap"), 1.0, axis=0, mode="constant") for q in (far, (far > 0).astype(float))]
        low = (np.arange(len(far)) + self.low) * self.HIGH < (at["upperarm_r"] - self.at) @ self.up - 0.12
        far = np.where((far == 0) & low[:, None], there[0] / np.maximum(there[1], 1e-6), far)
        self.far = np.pad(gaussian_filter1d(far, 0.5, axis=1, mode="wrap"), ((0, 0), (1, 1)), mode="wrap")

    def seen(self, p):
        """Height, direction in steps of the outline, and distance from the spine."""
        q = p - self.at
        x, y = q @ self.ahead, q @ self.side
        return q @ self.up, np.arctan2(y, x) / (2 * np.pi) * self.WIDE % self.WIDE, np.hypot(x, y)

    def deep(self, p):
        """How far points are under the outermost clothes, in metres, below 0 outside."""
        h, a, r = self.seen(p)
        row = h / self.HIGH - self.low
        return np.where((row > -1) & (row < len(self.far)), map_coordinates(self.far, (row, a + 1), order=1, mode="nearest") - r, -1.0)


def stands(P, solids, gear, i):
    """Turn, place and shape of each part of the weapon in pose i, in the game's space."""
    R, o = P.D["weapon"], P.weapon
    return [(R @ gear[n][i][0], o + R @ gear[n][i][1], s) if n in gear else (R, o, s) for n, s in solids.items()]


FOLD = 60  # A wrist that has to bend further than this, in degrees, looks broken.
# How much the weapon would rather stay: centimetres, twentieths of a radian to the side and up, and the right elbow where it is, in tenths of a radian.
LOOSE = np.array([0.35, 0.35, 0.35, 0.5, 0.5, 0.25])


class Arm:
    """An arm of a pose when its hand goes elsewhere. The elbow swings round the line from shoulder to hand."""

    def __init__(self, body, P, s):
        self.top, self.joint, self.hand = (body.place(P, f"{n}_{s}") for n in ("upperarm", "lowerarm", "hand"))
        self.long = np.linalg.norm(self.joint - self.top), np.linalg.norm(self.hand - self.joint)
        self.D = [P.D[f"{n}_{s}"] for n in ("upperarm", "lowerarm", "hand")]
        self.axis = unit(body.offset("lowerarm_" + s, "hand_" + s))
        hinge = cross(self.joint - self.top, self.hand - self.joint)
        self.was = [frame(self.joint - self.top, hinge), frame(self.hand - self.joint, hinge)]

    def to(self, hand, swing):
        """Turns of upper arm and forearm against before, and where the elbow is."""
        line = hand - self.top
        d = min(np.linalg.norm(line), 0.998 * sum(self.long))
        line = unit(line)
        side = self.joint - self.top
        side = turn(line, swing) @ unit(side - line * (line @ side))
        x = (self.long[0] ** 2 - self.long[1] ** 2 + d * d) / (2 * d)
        joint = self.top + line * x + side * np.sqrt(max(self.long[0] ** 2 - x * x, 0))
        hand = self.top + line * d
        hinge = cross(side, line)
        return frame(joint - self.top, hinge) @ self.was[0].T, frame(hand - joint, hinge) @ self.was[1].T, joint


def fresh(v):
    """A start for the search. It first tries a step as long as the start itself, so from a tiny one it would get nowhere."""
    return v if np.linalg.norm(v) > 0.5 else np.zeros(len(v))


def room(body, solids, poses, gear, grip, calm, fetched=False, free=None):
    """How the weapon has to move in each pose so that it does not go into the chest or the right arm: metres in the game's space, a turn about the grip, and
    how far the right elbow swings, in degrees. calm: the hold that a clip begins or ends with. It stays as it is. fetched: how far the magazine or shell has to that is on its way from the belt, whatever the arm does.
    free: from 0 to 1 for each pose, whether the left hand may go elsewhere. If not, it goes with the weapon and needs its place before the body as the right one does."""
    solids = {n: s for n, s in solids.items() if n != "action" and (n == ("spare" if "spare" in gear else "feed") or not fetched)}
    poses, gear = [*poses, calm], {n: [*v, (np.eye(3), np.zeros(3))] for n, v in gear.items()}
    held, free = [], [*(np.ones(len(poses) - 1) if free is None else free), 1]
    x, near, arms = np.zeros((len(poses), 6)), [], [Arm(body, P, "r") for P in poses]
    for i, P in enumerate(poses):
        D, at = body.solve(P)
        q = Skin.on(body).points(D, at)
        if fetched:  # The hand that holds it goes with it, and must not end up in the body either.
            held.append((Trunk(q["trunk"], at), q["hand_l"][::4], np.zeros((0, 3)), np.zeros((0, 3))))
        else:
            up = q["upper_r"][::4]
            held.append((Trunk(q["trunk"], at), np.concatenate([q["hand_r"][::4], q["hand_l"][::4] if free[i] < 0.5 else np.zeros((0, 3))]),
                         up[np.linalg.norm(up - at["upperarm_r"], axis=1) > ARMPIT], q["lower_r"][::4]))
        q = [q["trunk"], *(np.zeros((0, 3)) if fetched else q[n] for n in ("upper_r", "lower_r"))]
        found = []
        for R, o, s in (q for q in stands(P, solids, gear, i) if (np.linalg.norm(q[1] - P.weapon) < 0.1) != fetched):
            size = s.fine * np.array(s.d.shape)
            on = lambda q: q[((((q - o) @ R > s.at - 0.10) & ((q - o) @ R < s.at + size + 0.10)).all(1))]
            found.append((on(q[0]), q[1], q[2], R, o, s))
        near.append(found)
    pivot = [P.weapon + P.D["weapon"] @ grip for P in poses]
    aside = lambda x: turn(UP, np.degrees(x[3] / 20)) @ turn(LEFT, np.degrees(x[4] / 20)) if x[3:5].any() else np.eye(3)
    moved = lambda i, x, T: T @ (arms[i].hand - pivot[i]) + pivot[i] + x[:3] * 0.01

    give = [CLOTH, 0.003, BESIDE, BESIDE, BESIDE]

    def into(i, x):
        T, a = aside(x), arms[i]
        A, B, joint = a.to(moved(i, x, T), np.degrees(x[5] / 10))
        d = [np.full(1, -1.0)]
        for chest, up, low, R, o, s in near[i]:
            for q, soft in ((chest, give[0]), ((up - a.top) @ A.T + a.top, give[1]), ((low - a.joint) @ B.T + joint, give[1])):
                d.append(deep(s, ((q - pivot[i] - x[:3] * 0.01) @ T + pivot[i] - o) @ R) - soft)
        if held:
            trunk, hands, up, low = held[i]
            d += [trunk.deep((hands - pivot[i]) @ T.T + pivot[i] + x[:3] * 0.01) - give[2], trunk.deep((up - a.top) @ A.T + a.top) - give[3],
                  trunk.deep((low - a.joint) @ B.T + joint) - give[4]]
        high = max((joint - a.top)[1] + 0.4 * a.long[0], 0)  # Beside the head or before the chest an elbow is out of the way as well, but nobody holds it there.
        strain = max(abs(np.degrees(joints.twist((B @ a.D[1]).T @ T @ a.D[2], a.axis))) - 85, 0) + (0 if fetched else max(body.folded(B @ a.D[1], T @ a.D[2], "r") - FOLD, 0))
        return np.concatenate(d), strain, high + max((joint - a.top)[0], 0)

    # What the calm hold does already, a clip may do as well.
    for chest, up, low, R, o, s in near.pop():
        for k, q in enumerate((chest, np.concatenate([up, low]))):
            give[k] = max(give[k], 0.001 + deep(s, (q - o) @ R).max(initial=0))
    if held:
        trunk, *parts = held.pop()
        for k, q in enumerate(parts, 2):
            give[k] = max(give[k], 0.001 + trunk.deep(q).max(initial=0))
    poses.pop(), arms.pop()
    x = x[:-1]
    far = np.array([14, 14, 14, *([0.01] * 3 if fetched else [9, 9, 20])])
    for back in (False, True, False, True):
        soft = gaussian_filter1d(x, 2.5, axis=0, mode="nearest")
        for i in range(len(poses))[::-1] if back else range(len(poses)):
            before = x[min(max(i + (1 if back else -1), 0), len(x) - 1)]
            if into(i, soft[i])[0].max() < 0.001:
                x[i] = soft[i]
                continue

            def cost(v):
                d, strain, wrong = into(i, v)
                d = np.sort(d)[-60:] if len(d) > 60 else np.pad(d, (60 - len(d), 0), constant_values=-1)
                return np.concatenate([np.maximum(d, 0) * 1000, [strain / 3, 0 if fetched else wrong / 0.01], (v - before) * 0.9, v * LOOSE])
            starts = [soft[i], before] + ([] if fetched else [before + [0, 0, 0, 0, 0, a] for a in (-10, -5, 5, 10)])
            x[i] = min((least_squares(cost, fresh(np.clip(v, -0.99 * far, 0.99 * far)), diff_step=0.02, bounds=(-far, far), max_nfev=6) for v in starts), key=lambda r: r.cost).x
    x = gaussian_filter1d(x, 0.8, axis=0, mode="nearest")
    out = []
    for i, v in enumerate(x):
        T = aside(v)
        A, B, _ = arms[i].to(moved(i, v, T), np.degrees(v[5] / 10))
        out.append((v[:3] * 0.01, T, {} if fetched or np.abs(v).max() < 1e-4 else dict(upperarm_r=A @ arms[i].D[0], lowerarm_r=B @ arms[i].D[1])))
    return out


def beside(body, solids, poses, gear, free, calm):
    """How the left arm has to move in each pose so that hand and forearm stay outside the body: metres in the game's space for the hand, and turns of the
    arm. free: from 0 to 1, whether the hand may go elsewhere, but not into the weapon. calm: as in room()."""
    arms, near = [Arm(body, P, "l") for P in poses], []
    for P in (*poses, calm):
        D, at = body.solve(P)
        q = Skin.on(body).points(D, at)
        up = q["upper_l"][::3]
        near.append((q["hand_l"][::3], q["lower_l"][::3], up[np.linalg.norm(up - at["upperarm_l"], axis=1) > ARMPIT], Trunk(q["trunk"], at)))
    *limbs, trunk = near.pop()
    give = [max(BESIDE, 0.001 + trunk.deep(q).max(initial=0)) for q in limbs]
    x = np.zeros((len(poses), 4))

    def into(i, v):
        a, (hand, low, up, trunk) = arms[i], near[i]
        A, B, joint = a.to(a.hand + v[:3] * 0.01, np.degrees(v[3] / 10))
        d = np.concatenate([trunk.deep(hand + v[:3] * 0.01) - give[0], trunk.deep((low - a.joint) @ B.T + joint) - give[1],
                            trunk.deep((up - a.top) @ A.T + a.top) - give[2]])
        return d, abs(np.degrees(joints.twist((B @ a.D[1]).T @ a.D[2], a.axis)))

    for back in (False, True, False):
        soft = gaussian_filter1d(x, 2.0, axis=0, mode="nearest")
        for i in range(len(poses))[::-1] if back else range(len(poses)):
            far = np.array([*[0.4 + 18 * free[i]] * 3, 12])
            before, start = (np.clip(v, -0.99 * far, 0.99 * far) for v in (x[min(max(i + (1 if back else -1), 0), len(x) - 1)], soft[i]))
            if into(i, start)[0].max() < 0.001:
                x[i] = start
                continue

            hand, weapon = near[i][0], stands(poses[i], solids, gear, i)
            already = [np.maximum(deep(d, (hand - o) @ R), 0) for R, o, d in weapon]

            def cost(v):
                d, twist = into(i, v)
                metal = np.concatenate([np.maximum(deep(d, (hand + v[:3] * 0.01 - o) @ R) - was, 0) for (R, o, d), was in zip(weapon, already)])
                return np.concatenate([np.maximum(np.partition(d, -60)[-60:], 0) * 1000, np.partition(metal, -30)[-30:] * 1000, [max(twist - 85, 0) / 3], (v - before) * 0.9, v * [0.35, 0.35, 0.35, 0.25]])
            out = hand.mean(0) - near[i][3].at  # Deep in the hip, another way out than the nearest can be the better one.
            starts = [start, before, *(np.clip(before + [*unit(out - UP * out[1]) * k, 0], -0.99 * far, 0.99 * far) for k in (4, 8) if free[i] > 0.5)]
            x[i] = min((least_squares(cost, fresh(v), diff_step=0.02, bounds=(-far, far), max_nfev=8) for v in starts), key=lambda r: r.cost).x
    x = gaussian_filter1d(x, 1.0, axis=0, mode="nearest")
    return x[:, :3] * 0.01, np.degrees(x[:, 3] / 10)


def elbows(body, solids, poses, gear, s="r", chest=False, still=None):
    """How far one elbow swings round the line from shoulder to hand in each pose, in degrees, to keep the arm out of the weapon.
    chest: also out of the body, however far it has to swing. For clips that begin or end in the middle of a reload: each has to find the same way.
    still: the pose where it stays, as another clip goes on from there."""
    ways = np.arange(-126, 127, 6) if chest else np.arange(-60, 61, 6)
    price = np.zeros((len(poses), len(ways)))
    for i, P in enumerate(poses):
        D, at = body.solve(P)
        top, hand = at["upperarm_" + s], at["hand_" + s]
        q = Skin.on(body).points(D, at)
        if chest:
            up = q[f"upper_{s}"][::4]
            limb, trunk = np.concatenate([up[np.linalg.norm(up - top, axis=1) > ARMPIT], q[f"lower_{s}"][::4]]), Trunk(q["trunk"], at)
            joint, reach = at["lowerarm_" + s] - top, np.linalg.norm(at["lowerarm_" + s] - top)
        q = np.concatenate([q[f"upper_{s}"], q[f"lower_{s}"]])
        q = q[np.linalg.norm(q - hand, axis=1) > 0.05]  # That close to the hand it is the hand that decides.
        at = stands(P, solids, gear, i)
        for k, a in enumerate(ways):
            T = turn(unit(hand - top), a)
            p = top + (q - top) @ T.T
            much = max(1000 * max(deep(d, (p - o) @ R).max() for R, o, d in at) - 3, 0)
            Q = swung(P, s, T)
            price[i, k] = (much / 3) ** 2 + (a / 30) ** 2 + (max(abs(body.twisted(Q, s)) - 85, 0) / 6) ** 2 + (max(body.folded(Q.D["lowerarm_" + s], Q.D["hand_" + s], s) - FOLD, 0) / 6) ** 2
            if chest:
                J = T @ joint  # Below the shoulder, out at the side, and not before the chest.
                price[i, k] += (max(1000 * trunk.deep(top + (limb - top) @ T.T).max() - 12, 0) / 6) ** 2 + (max(J[1] + 0.4 * reach, 0) / 0.02) ** 2
                price[i, k] += (max((-J if s == "l" else J) @ LEFT + 0.2 * reach, 0) / 0.02) ** 2 + (max(J @ FRONT - 0.5 * reach, 0) / 0.02) ** 2
    if still is not None:
        price[still] = (ways / 3) ** 2
    # The cheapest way through all of them that does not jump.
    step = 0.6 * np.subtract.outer(ways, ways) ** 2 / 36
    total, back = price[0], []
    for row in price[1:]:
        all_ = total[:, None] + step
        back.append(all_.argmin(0))
        total = all_.min(0) + row
    k = [int(total.argmin())]
    for b in back[::-1]:
        k.append(int(b[k[-1]]))
    return gaussian_filter1d(ways[k[::-1]].astype(float), 1.5, mode="nearest")


def elbow_way(body, solids, poses, gear):
    """Where the left elbow is in each pose, in the game's space. The way is chosen for all of them at once: low and at the side, out of the weapon and the
    body, with the forearm turned no further than a real one, and without a jump. Near the shoulder a hand can be reached with the elbow almost anywhere,
    so one pose alone cannot tell. At both ends it stays where it is, so that clips fit together."""
    ways = np.arange(-176, 177, 8)
    price, at_ = np.zeros((len(poses), len(ways))), np.zeros((len(poses), len(ways), 3))
    for i, P in enumerate(poses):
        D, at = body.solve(P)
        top, hand, joint = at["upperarm_l"], at["hand_l"], at["lowerarm_l"]
        points = Skin.on(body).points(D, at)
        q = np.concatenate([points["upper_l"], points["lower_l"]])
        touch = q[np.linalg.norm(q - hand, axis=1) > 0.05][::2]  # That close to the hand it is the hand that decides.
        low, trunk = np.concatenate([points["lower_l"][::3], points["upper_l"][np.linalg.norm(points["upper_l"] - top, axis=1) > ARMPIT][::3]]), Trunk(points["trunk"], at)
        weapon, reach = stands(P, solids, gear, i), np.linalg.norm(joint - top)
        behind = 0.08 + (0.16 * P.fetch if P.hurry else 0)  # Bent forward, the belt is so near that the elbow has to go back.
        for k, a in enumerate(ways):
            T = turn(unit(hand - top), a)
            at_[i, k] = J = top + T @ (joint - top)
            Q = swung(P, "l", T)
            t, fold = body.twisted(Q, "l"), body.folded(Q.D["lowerarm_l"], Q.D["hand_l"], "l")
            price[i, k] = (max(J[1] - top[1] + 0.75 * reach, 0) / 0.07) ** 2 + (max(top[0] - J[0], 0) / 0.10) ** 2 + (max(top[2] - behind - J[2], 0) / 0.06) ** 2 + (max(-t - 82, t - 68, 0) / 9) ** 2 + (max(fold - FOLD, 0) / 9) ** 2 + (a / 60) ** 2
            if i in (0, len(poses) - 1):
                price[i, k] += (a / 8) ** 2
        for k in np.flatnonzero(price[i] < price[i].min() + 40):
            T = turn(unit(hand - top), ways[k])
            into = max(1000 * max(deep(d, (top + (touch - top) @ T.T - o) @ R).max() for R, o, d in weapon) - 3, 0)
            price[i, k] += (into / 3) ** 2 + (max(1000 * trunk.deep(top + (low - top) @ T.T).max() - 12, 0) / 14) ** 2
    total, back = price[0], []
    for i in range(1, len(poses)):
        all_ = total[:, None] + 1.5 * (np.linalg.norm(at_[i - 1][:, None] - at_[i][None], axis=2) / 0.07) ** 2
        back.append(all_.argmin(0))
        total = all_.min(0) + price[i]
    k = [int(total.argmin())]
    for b in back[::-1]:
        k.append(int(b[k[-1]]))
    out = at_[np.arange(len(poses)), k[::-1]]
    soft = gaussian_filter1d(out, 1.3, axis=0, mode="nearest")
    soft[0], soft[-1] = out[0], out[-1]
    return soft


def swung(P, s, T):
    """A pose of which only this arm counts, turned by T, but not the hand."""
    return SimpleNamespace(D={"lowerarm_" + s: T @ P.D["lowerarm_" + s], "hand_" + s: P.D["hand_" + s]})


def slope(v):
    """Which way the axis of a turn goes, as the game's space has it, when its three values v (axis times angle) grow one by one."""
    a, (x, y, z) = np.linalg.norm(v), v
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + 0.5 * K if a < 1e-4 else np.eye(3) + (1 - np.cos(a)) / a ** 2 * K + (a - np.sin(a)) / a ** 3 * K @ K


class Way:
    """The way of one hand along a weapon. hands: (wrist, turns) per frame, seen from the weapon. gear: per moving part its (turn, place) per frame."""

    def __init__(self, hand, solids, hands, gear):
        self.h, self.solids, self.gear, self.hands, self.fits = hand, solids, gear, hands, {}

    def deep(self, i, D, wrist, on=slice(None), ways=None):
        """How deep the points of the hand are in the weapon in frame i, in metres, below 0 outside. ways: how each of them moves with each value of a
        pose, see moving(). Then also how the depth changes with these."""
        p = self.h.shape(D, wrist, on)
        d, grow = np.full(len(p), -1.0), None if ways is None else np.zeros((len(p), ways.shape[2]))
        for name, solid in self.solids.items():
            R, at = self.gear[name][i] if name in self.gear else (np.eye(3), np.zeros(3))
            q = (p - at) @ R
            more = deep(solid, q)
            if ways is not None:
                k = np.nonzero((more > d) & (more > 0))[0]
                half = np.eye(3) * solid.fine / 2
                up = np.stack([deep(solid, q[k] + e) - deep(solid, q[k] - e) for e in half], 1) / solid.fine
                grow[k] = np.einsum("nj,njx->nx", up @ R.T, ways[k])
            d = np.maximum(d, more)
        return d if ways is None else (d, grow)

    def moving(self, i, x, on):
        """How the points of the hand move with each of the 27 values of a pose: points, 3, values."""
        fit, h = self.fit(i), self.h
        D, wrist = fit.pose(x)
        at = h.places(D, wrist)
        over = np.zeros((len(on), 3, 27))
        by = np.einsum("bij,nbj->nbi", D, h.v[on][:, None] - h.rest[None]) + at[None]  # Where each bone alone would take them.
        w = h.w[on]
        over[:, :, :3] = np.eye(3) * 0.01

        def about(axis, joint, bones, k):
            over[:, :, k] = 0.1 * np.einsum("nb,nbi->ni", w[:, bones], np.cross(axis, by[:, bones] - at[joint]))
        for k in range(3):
            about(slope(0.1 * x[3:6])[:, k], 0, slice(0, 16), 3 + k)
        for f in range(4):
            j, across, palm = 1 + 3 * f, unit(h.across) * fit.closes, unit(h.palm)
            about(D[0] @ fit.D0[0].T @ fit.D0[j] @ palm, j, slice(j, j + 3), 7 + 4 * f)
            for k, n in ((6, 0), (8, 1), (9, 2)):
                about(D[j + n] @ across, j + n, slice(j + n, j + 3), k + 4 * f)
        for k in range(3):
            about(D[0] @ fit.D0[0].T @ fit.D0[13] @ slope(0.1 * x[22:25])[:, k], 13, slice(13, 16), 22 + k)
        about(D[14] @ unit(fit.thumb), 14, slice(14, 16), 25), about(D[15] @ unit(fit.thumb), 15, slice(15, 16), 26)
        return over

    def worst(self, x=None):
        return np.array([self.deep(i, *self.pose(i, None if x is None else x[i])).max() for i in range(len(self.hands))])

    def fit(self, i):
        """How a hand bends that starts as in frame i."""
        if i not in self.fits:
            wrist, D = self.hands[i]
            D = np.stack([D[n] for n in self.h.bones])
            fit = clasp.Fit.__new__(clasp.Fit)  # Only for its pose().
            fit.h, fit.D0, fit.wrist0 = self.h, D, np.asarray(wrist, float)
            d = [D[14] @ unit(self.h.rest[15] - self.h.rest[14]), D[13] @ unit(self.h.rest[14] - self.h.rest[13])]
            bend = np.cross(d[1], d[0])
            fit.thumb = D[14].T @ unit(bend) if np.linalg.norm(bend) > 0.05 else self.h.along
            fit.closes = 1 if np.cross(self.h.across, self.h.along) @ self.h.palm > 0 else -1
            self.fits[i] = fit
        return self.fits[i]

    def pose(self, i, x=None):
        return (self.fit(i).D0, self.fit(i).wrist0) if x is None else self.fit(i).pose(x)

    def out(self, i, start, near, much):
        """The least change that takes the hand of frame i out of the metal. near: where it would like to be, and how much, in the terms of CALM."""
        found = [self.search(i, x, near, much) for x in ([start, np.zeros(27)] if np.abs(start).max() > 0.5 else [start])]
        return min(found, key=lambda r: r.cost).x

    def search(self, i, start, near, much):
        d = self.deep(i, *self.pose(i, start))
        on = np.nonzero(d > -NEAR)[0]
        if len(on) > MANY:  # The deepest, and some of all the others.
            on = on[np.argsort(-d[on])]
            on = np.concatenate([on[:MANY // 2], on[MANY // 2::(len(on) - MANY // 2) // (MANY // 2) + 1]])

        def cost(x):
            d = np.maximum(self.deep(i, *self.pose(i, x), on) - SOFT, 0) * 1000
            return np.concatenate([d * (0.7 + 0.25 * d), x * CALM, (x - near) * CALM * much])

        def slopes(x):
            d, grow = self.deep(i, *self.pose(i, x), on, self.moving(i, x, on))
            d = np.maximum(d - SOFT, 0) * 1000
            return np.concatenate([grow * (np.where(d > 0, 0.7 + 0.5 * d, 0) * 1000)[:, None], np.diag(CALM), np.diag(CALM * much)])
        return least_squares(cost, np.clip(start, -0.99 * FAR, 0.99 * FAR), jac=slopes, bounds=(-FAR, FAR), max_nfev=7)

    def solve(self):
        n = len(self.hands)
        x, deep = np.zeros((n, 27)), self.worst()
        if deep.max() < 0.002:
            return x
        for turn in range(3):
            smooth = gaussian_filter1d(x, 1.6, axis=0, mode="nearest") if turn else x
            for i in range(n) if turn % 2 == 0 else range(n - 1, -1, -1):
                last = x[i - 1] if turn == 0 and i else smooth[i]
                if self.deep(i, *self.pose(i, last)).max() < 0.0018 and turn:
                    x[i] = last
                elif deep[i] < 0.0018 and np.abs(last).max() < 0.02:
                    x[i] = 0
                else:
                    x[i] = self.out(i, last, last * (0.7 if turn == 0 else 1), STEADY)
        return x
