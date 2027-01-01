"""Keep a Hunter's left hand out of the weapon while it works it, and the weapon out of the body. The reloads come from the first-person clips, whose hands
are of another size, so the same movement would take thicker fingers through the metal. Here every frame of it is looked at against what moves: the weapon,
its magazine or shell and its bolt, slide or pump."""
import os
from types import SimpleNamespace

import numpy as np
from scipy.ndimage import binary_fill_holes, distance_transform_edt, gaussian_filter1d, map_coordinates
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

    def points(self, D, at, parts=()):
        """All points by the part they belong to, from the turns and places of the bones. parts: only of these, and every third of them."""
        if parts:
            R, o, found = np.stack([D[n] for n in self.names]), np.stack([at[n] for n in self.names]), {}
            o = o - np.einsum("nij,nj->ni", R, self.rest)
            for n in parts:
                i = np.nonzero(self.of == n)[0][::3]
                found[n] = np.einsum("nk,nkij,nj->ni", self.w[i], R[self.j[i]], self.v[i]) + np.einsum("nk,nki->ni", self.w[i], o[self.j[i]])
            return found
        R, o, out = np.stack([D[n] for n in self.names]), np.stack([at[n] for n in self.names]), np.zeros_like(self.v)
        for k in range(self.j.shape[1]):
            j = self.j[:, k]
            out += self.w[:, k, None] * (np.einsum("nij,nj->ni", R[j], self.v - self.rest[j]) + o[j])
        return {n: out[self.of == n] for n in np.unique(self.of)}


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
            held.append((Worn.on(body).now(D, at), q["hand_l"][::4], np.zeros((0, 3)), np.zeros((0, 3))))
        else:
            up = q["upper_r"][::4]
            held.append((Worn.on(body).now(D, at), np.concatenate([q["hand_r"][::4], q["hand_l"][::4] if free[i] < 0.5 else np.zeros((0, 3))]),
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
        near.append((q["hand_l"][::3], q["lower_l"][::3], up[np.linalg.norm(up - at["upperarm_l"], axis=1) > ARMPIT], Worn.on(body).now(D, at)))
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
            limb, trunk = np.concatenate([up[np.linalg.norm(up - top, axis=1) > ARMPIT], q[f"lower_{s}"][::4]]), Worn.on(body).now(D, at)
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
        low, trunk = np.concatenate([points["lower_l"][::3], points["upper_l"][np.linalg.norm(points["upper_l"] - top, axis=1) > ARMPIT][::3]]), Worn.on(body).now(D, at)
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


class Worn:
    """Hips, belly and chest with all that is worn on them, as one solid without a hollow. They hardly bend, so it is made once, standing straight, and each
    half of it goes with its own bone."""
    FINE, TOP, LOW = 0.006, "spine_03", "spine_01"
    CLOSED = 0.045, 0.090  # Gaps narrower than twice this are closed: between two pouches, and, where nothing else shuts it, where the sleeves begin.

    def __init__(self, body):
        g, blob = body.g, body.blob
        names = [g["nodes"][j]["name"] for j in g["skins"][0]["joints"]]
        names = np.array(["leg" if n.startswith("thigh") else Skin.part(n) for n in names])
        spots = []
        for p in (p for m in g["meshes"] for p in m["primitives"]):
            v, j, w = (gltf.numbers(g, blob, p["attributes"][k]) for k in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
            f = gltf.numbers(g, blob, p["indices"]).reshape(-1, 3).astype(int)
            on = names[j[np.arange(len(j)), w.argmax(1)].astype(int)] == "trunk"
            t = v.astype(float)[f[on[f].all(1)]]
            # Points all over each face, close enough together that none of the cells it goes through is missed.
            many = np.ceil(np.linalg.norm(t - np.roll(t, 1, axis=1), axis=2).max(1) / (0.7 * self.FINE)).astype(int)
            for n in np.unique(many):
                a, b = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
                a, b = a[a + b <= n] / max(n, 1), b[a + b <= n] / max(n, 1)
                spots.append(np.einsum("kc,tcx->tkx", np.stack([1 - a - b, a, b], 1), t[many == n]).reshape(-1, 3))
        spots = np.concatenate(spots)
        rs = [int(round(c / self.FINE)) for c in self.CLOSED]
        r = rs[-1]
        at = spots.min(0) - (r + 4) * self.FINE
        cell = np.round((spots - at) / self.FINE).astype(int)
        full = np.zeros(cell.max(0) + r + 5, bool)
        full[tuple(cell.T)] = True
        for k in range(full.shape[1]):  # Slice by slice, from the hips up.
            far, was = distance_transform_edt(~full[:, k]), full[:, k].sum()
            for r in rs if was else ():
                shut = binary_fill_holes(distance_transform_edt(binary_fill_holes(far <= r)) > r)
                if shut.sum() > 3 * was or r == rs[-1]:
                    full[:, k] |= shut
                    break
        self.solid = SimpleNamespace(at=at, fine=self.FINE, d=((distance_transform_edt(~full) - distance_transform_edt(full)) * self.FINE).astype(np.float32))
        self.rest = {n: body.P0[n] for n in (self.TOP, self.LOW)}
        self.middle = 0.5 * (body.P0[self.TOP][1] + body.P0[self.LOW][1])

    @classmethod
    def on(cls, body):
        if not hasattr(body, "worn"):
            body.worn = cls(body)
        return body.worn

    def now(self, D, at):
        """The same for one pose: its deep() only takes the points."""
        return SimpleNamespace(at=at["pelvis"], deep=lambda p: self.deep(p, D, at))

    def deep(self, p, D, at):
        """How deep points are in it, in metres, below 0 outside."""
        top, low = ((p - at[n]) @ D[n] + self.rest[n] for n in (self.TOP, self.LOW))
        k = np.clip((top[:, 1] - self.middle) / 0.10 + 0.5, 0, 1)[:, None]
        return deep(self.solid, top * k + low * (1 - k))


WAYS = np.arange(-100, 101, 10)  # How far an elbow may swing round the line from shoulder to hand, in degrees.


def turned_arm(P, s, T):
    """The same pose with one arm, but not its hand, turned by T."""
    return SimpleNamespace(at=P.at, D={**P.D, **{n + s: T @ P.D[n + s] for n in ("upperarm_", "lowerarm_")}})


def arm_prices(body, solids, poses, s):
    """What each of WAYS would cost for one arm in each pose, so that the arm lies on what is worn on the body and not in it, out of the weapon, and turned no
    further than a real one. The hand stays where it is. Also returns how deep arm and hand would be in the clothes, in metres."""
    price, left, worn, skin = np.zeros((len(poses), len(WAYS))), np.zeros((len(poses), len(WAYS))), Worn.on(body), Skin.on(body)
    far = lambda d: np.partition(np.maximum(d, 0), -max(len(d) // 100, 1))[-max(len(d) // 100, 1)]  # A seam or a strap does not count.
    for i, P in enumerate(poses):
        D, at = body.solve(P)
        top, hand, joint = (at[n + s] for n in ("upperarm_", "hand_", "lowerarm_"))
        palm = far(worn.deep(skin.points(D, at, ("hand_" + s,))["hand_" + s], D, at))
        gun, line, reach = stands(P, solids, {}, 0) if solids else [], unit(hand - top), np.linalg.norm(joint - top)
        for k, a in enumerate(WAYS):
            T = turn(line, a)
            Q = turned_arm(P, s, T)
            E, there = body.solve(Q)
            arm = np.concatenate(list(skin.points(E, there, ("upper_" + s, "lower_" + s)).values()))
            into = far(worn.deep(arm[np.linalg.norm(arm - top, axis=1) > ARMPIT], D, at))
            arm = arm[np.linalg.norm(arm - hand, axis=1) > 0.05]
            metal = max((deep(d, (arm - o) @ R).max() for R, o, d in gun), default=0)
            J, t, fold = T @ (joint - top), body.twisted(Q, s), body.folded(Q.D["lowerarm_" + s], Q.D["hand_" + s], s)
            price[i, k] = (max(into - CLOTH, 0) / 0.010) ** 2 + (max(palm - CLOTH, 0) / 0.006) ** 2 + (max(metal - 0.003, 0) / 0.003) ** 2 + (a / 45) ** 2
            price[i, k] += (max(-t - 82, t - 68, 0) / 9) ** 2 + (max(fold - FOLD, 0) / 9) ** 2 + (max(J[1] - max((joint - top)[1], -0.25 * reach), 0) / 0.05) ** 2
            left[i, k] = max(into, palm)
    return price, left


def elbow_path(body, poses, s):
    """Where one elbow goes in a blow, in each pose, in the game's space. At the ends it stays where it is. In between it goes the way on which upper arm and
    forearm turn the least from one pose to the next, outside what is worn on the body, below the shoulder and no further round than a real forearm."""
    ways, worn = np.arange(-180, 180, 10), Worn.on(body)
    price, at_, turns = np.zeros((len(poses), len(ways))), np.zeros((len(poses), len(ways), 3)), np.zeros((len(poses), len(ways), 2, 3, 3))
    for i, P in enumerate(poses):
        D, at = body.solve(P)
        top, hand, joint = (at[n + s] for n in ("upperarm_", "hand_", "lowerarm_"))
        line, reach = unit(hand - top), np.linalg.norm(joint - top)
        out = (LEFT if s == "l" else -LEFT) @ D["spine_03"].T
        for k, a in enumerate(ways):
            T = turn(line, a)
            J = T @ (joint - top)
            at_[i, k], turns[i, k] = top + J, (T @ P.D["upperarm_" + s], T @ P.D["lowerarm_" + s])
            Q = turned_arm(P, s, T)
            t, fold = body.twisted(Q, s), body.folded(Q.D["lowerarm_" + s], Q.D["hand_" + s], s)
            arm = np.concatenate(list(Skin.on(body).points(*body.solve(Q), ("upper_" + s, "lower_" + s)).values()))
            price[i, k] = (max(worn.deep(arm[np.linalg.norm(arm - top, axis=1) > ARMPIT], D, at).max() - 0.012, 0) / 0.015) ** 2 + (max(-t - 82, t - 68, 0) / 12) ** 2 + (max(fold - FOLD, 0) / 12) ** 2
            price[i, k] += (max(J[1] + 0.1 * reach, 0) / 0.06) ** 2 + (max(-(J @ out) - 0.3 * reach, 0) / 0.06) ** 2
            if i in (0, len(poses) - 1):
                price[i, k] = (a / 2) ** 2
    total, back = price[0], []
    for i in range(1, len(poses)):
        angle = np.degrees(np.arccos(np.clip((np.einsum("kbxy,lbxy->bkl", turns[i - 1], turns[i]) - 1) / 2, -1, 1)))
        all_ = total[:, None] + ((angle / 12) ** 2).sum(0)
        back.append(all_.argmin(0))
        total = all_.min(0) + price[i]
    k = [int(total.argmin())]
    for b in back[::-1]:
        k.append(int(b[k[-1]]))
    out = at_[np.arange(len(poses)), k[::-1]]
    soft = gaussian_filter1d(out, 1.0, axis=0, mode="nearest")
    soft[0], soft[-1] = out[0], out[-1]
    return soft


def hanging(body, P, s, a):
    """Turn a loose arm with its hand so many degrees out from the chest."""
    T = turn(body.turned(P, "spine_03") @ FRONT, a if s == "l" else -a)
    P.D.update({n: T @ d for n, d in P.D.items() if n.endswith("_" + s) and n.startswith(("upperarm", "lowerarm", "hand", *clasp.ALL))})
    return P


def outward(body, poses, s):
    """How far a loose arm has to hang away from what is worn on the body, in degrees, the same all through a movement."""
    worn, skin, ways = Worn.on(body), Skin.on(body), np.arange(0, 28, 3)
    price = np.zeros(len(ways))
    for P in poses[::max(len(poses) // 8, 1)]:
        D, at = body.solve(P)
        for k, a in enumerate(ways):
            Q = hanging(body, SimpleNamespace(at=P.at, D=dict(P.D)), s, a)
            arm = np.concatenate(list(skin.points(*body.solve(Q), [n + s for n in ("upper_", "lower_", "hand_")]).values()))
            into = np.sort(worn.deep(arm[np.linalg.norm(arm - at["upperarm_" + s], axis=1) > ARMPIT], D, at))[-5]
            price[k] = max(price[k], (max(into - BESIDE, 0) / 0.006) ** 2 + (a / 15) ** 2)
    return float(ways[price.argmin()])


def apart(body, poses, sides="lr"):
    """Arms that swing freely hang further out on whoever is wide."""
    for s in sides:
        a = outward(body, poses, s)
        for P in poses if a else ():
            hanging(body, P, s, a)
    return poses


def most(d, share=0.02):
    """How deep the deepest points are, as the mean of a small share of them, so that it changes smoothly."""
    k = max(int(len(d) * share), 4)
    return np.sqrt(np.mean(np.partition(np.maximum(d, 0), -k)[-k:] ** 2))


def strains(body, P, solids, shape, out):
    """What is wrong with a pose that has a weapon in both hands, each about 1 when it starts to show: arms, hand and weapon inside what is worn on the body, arms in
    the weapon, joints turned too far, elbows on the wrong side. shape: points of a long weapon. out: how far an elbow points away from the body at least."""
    D, at = body.solve(P)
    worn, v = Worn.on(body), []
    q = Skin.on(body).points(D, at, [n + s for n in ("upper_", "lower_", "hand_") for s in "lr"])
    if shape is not None:
        v.append(most(worn.deep(shape @ P.D["weapon"].T + P.weapon, D, at) - 0.004, 0.01) / 0.003)
    gun = stands(P, solids, {}, 0)
    for s in "lr":
        top, joint, hand = (at[n + s] for n in ("upperarm_", "lowerarm_", "hand_"))
        arm = np.concatenate([q["upper_" + s], q["lower_" + s]])
        v.append(most(worn.deep(arm[np.linalg.norm(arm - top, axis=1) > ARMPIT], D, at) - 0.004) / 0.003)
        v.append(most(worn.deep(q["hand_" + s], D, at) - 0.002) / 0.002)
        arm = arm[np.linalg.norm(arm - hand, axis=1) > 0.05]
        v.append(max((most(deep(d, (arm - o) @ R) - 0.002, 0.01) for R, o, d in gun), default=0) / 0.003)
        t, fold = body.twisted(P, s), body.folded(P.D["lowerarm_" + s], P.D["hand_" + s], s)
        v += [max(-t - 78, t - 66, 0) / 5, max(fold - 52, 0) / 5]
        J = D["spine_03"].T @ unit(joint - top)
        v += [max(out - (J[0] if s == "l" else -J[0]), 0) / 0.08, max(np.linalg.norm(hand - top) / (np.linalg.norm(joint - top) + np.linalg.norm(hand - joint)) - 0.94, 0) / 0.01]
    return np.array(v)


def into(body, poses):
    """The most that left arm, left hand, right arm and right hand are inside what is worn on the body, in millimetres."""
    out = []
    for P in poses:
        D, at = body.solve(P)
        q = Skin.on(body).points(D, at)
        for s in "lr":
            arm = np.concatenate([q["upper_" + s], q["lower_" + s]])
            out += [Worn.on(body).deep(p, D, at).max() for p in (arm[np.linalg.norm(arm - at["upperarm_" + s], axis=1) > ARMPIT], q["hand_" + s])]
    return np.round(1000 * np.maximum(np.reshape(out, (-1, 4)).max(0), 0)).astype(int).tolist()
