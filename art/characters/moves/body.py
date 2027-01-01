"""A Hunter's skeleton, and poses for it. Everything is in the game's space: +Y up, the Hunter faces +Z, their left is +X.

A pose says how far each bone is turned away from the way the model was built, seen from outside, not from its parent.
Bones it does not name go along with their parent."""
import os
import sys

import numpy as np

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gltf
import joints

UP, FRONT, LEFT = np.eye(3)[1], np.eye(3)[2], np.eye(3)[0]
SIDES = dict(l=1, r=-1)
FINGERS = ("index", "middle", "ring", "pinky")
# An empty hand at rest: how far the first and the second bone of each finger point towards the palm, and towards the little finger. In degrees.
REST = dict(index=((27, -5), (50, -3)), middle=((33, 1), (59, 1)), ring=((37, 7), (65, 5)), pinky=((38, 13), (64, 9)), thumb=((58, -30), (46, -20)))


def unit(v):
    return np.asarray(v, float) / np.linalg.norm(v)


def turn(axis, degrees):
    x, y, z = unit(axis)
    a = np.radians(degrees)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def spin(R):
    """The rotation as one axis times its angle in radians."""
    q = to_quat(R)
    s = np.linalg.norm(q[:3])
    return np.zeros(3) if s < 1e-9 else q[:3] / s * 2 * np.arctan2(s, q[3])


def part_way(A, B, t):
    """From A to B along the shortest turn."""
    v = spin(B @ A.T)
    a = np.linalg.norm(v)
    return A if a < 1e-9 else turn(v, np.degrees(a) * t) @ A


def from_quat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def to_quat(R):
    k = np.array([R[0, 0] - R[1, 1] - R[2, 2], R[1, 1] - R[0, 0] - R[2, 2], R[2, 2] - R[0, 0] - R[1, 1], np.trace(R)])
    i = int(k.argmax())
    s = 0.5 / np.sqrt(k[i] + 1)
    if i == 3:
        q = [(R[2, 1] - R[1, 2]) * s, (R[0, 2] - R[2, 0]) * s, (R[1, 0] - R[0, 1]) * s, 0.25 / s]
    else:
        j, m = (i + 1) % 3, (i + 2) % 3
        q = [0, 0, 0, (R[m, j] - R[j, m]) * s]
        q[i], q[j], q[m] = 0.25 / s, (R[j, i] + R[i, j]) * s, (R[m, i] + R[i, m]) * s
    q = np.array(q)
    return (q if q[3] >= 0 else -q) / np.linalg.norm(q)


def cross(a, b):
    """np.cross for two directions, many times quicker."""
    (x, y, z), (u, v, w) = a.tolist(), b.tolist()
    return np.array([y * w - z * v, z * u - x * w, x * v - y * u])


def frame(a, b):
    """Three axes from a main direction and a second one."""
    a = unit(a)
    b = unit(b - a * (b @ a))
    return np.stack([a, b, cross(a, b)], 1)


def carry(a0, b0, a1, b1):
    """The turn that takes the directions a0, b0 to a1, b1."""
    return frame(np.asarray(a1, float), np.asarray(b1, float)) @ frame(np.asarray(a0, float), np.asarray(b0, float)).T


class Pose:
    def __init__(self, at):
        self.at = np.array(at, float)  # The pelvis.
        self.D = {}
        self.led = None  # In a reload: how far the left hand is led away from where the first-person view has it, seen from the weapon.
        self.fetch = 0  # And how far that is on the way to the belt, up to 1.
        self.hurry = False  # In a fight: bent forward, and quick.


class Body:
    def __init__(self, path):
        self.palms = {}
        self.g, self.blob = gltf.read(path)
        nodes = self.g["nodes"]
        up = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
        joints = {i: k for k, i in enumerate(self.g["skins"][0]["joints"])}
        binds = gltf.numbers(self.g, self.blob, self.g["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
        self.names, self.R0, self.P0, self.parent, self.node = [], {}, {}, {}, {}

        def add(i):
            n = nodes[i]["name"]
            m = np.linalg.inv(binds[joints[i]])
            q, _, r = np.linalg.svd(m[:3, :3])
            self.names.append(n)
            self.node[n], self.R0[n], self.P0[n] = i, q @ r, m[:3, 3]
            self.parent[n] = nodes[up[i]]["name"] if up.get(i) in joints else None
            for c in nodes[i].get("children", []):
                if c in joints:
                    add(c)
        for i in joints:
            if up.get(i) not in joints:
                add(i)
        self.leg = {s: (self.length("thigh_" + s, "calf_" + s), self.length("calf_" + s, "foot_" + s)) for s in "lr"}
        self.arm = {s: (self.length("upperarm_" + s, "lowerarm_" + s), self.length("lowerarm_" + s, "hand_" + s)) for s in "lr"}
        self.hip = self.P0["thigh_l"][1]
        self.heel = {s: self.P0["foot_" + s] * [1, 0, 1] - [0, 0, 0.045] for s in "lr"}  # Where a heel meets the ground.
        self.relaxed = {s: self.at_rest(s) for s in "lr"}
        # Which way a turn about the line through the knuckles closes the left hand: towards the palm, which faces the body.
        self.closes = 1 if np.cross(self.offset("index_01_l", "pinky_01_l"), self.offset("middle_01_l", "middle_02_l")) @ -LEFT > 0 else -1

    def length(self, a, b):
        return np.linalg.norm(self.P0[b] - self.P0[a])

    def offset(self, a, b):
        return self.P0[b] - self.P0[a]

    def at_rest(self, s):
        """How the fingers of an empty hand hang, as turns from the way they were modelled, seen from the hand."""
        along = unit(self.offset("hand_" + s, "middle_01_" + s))
        across = self.offset("index_01_" + s, "pinky_01_" + s)
        across = unit(across - along * (across @ along))
        palm = np.cross(across, along) * SIDES[s]  # Where the palm looks.
        out = {}
        for f, bones in REST.items():
            for i, (bend, aside) in enumerate(bones, 1):
                n = f"{f}_0{i}_{s}"
                u0 = unit(self.offset(n, f"{f}_0{i + 1}_{s}"))
                b, a = np.radians(bend), np.radians(aside)
                u = np.cos(a) * (np.cos(b) * along + np.sin(b) * palm) + np.sin(a) * across
                out[n] = carry(u0, across, u, across)
            out[f"{f}_03_{s}"] = turn(np.cross(along, palm), 12) @ out[f"{f}_02_{s}"]
        return out

    def clear(self, points):
        """How far the nearest of these points is in front of chest and belly, with all they wear. Seen from the bone `spine_03`, in metres."""
        fine, corner, size = 0.01, np.array([-0.35, 0.70]), (70, 100)
        if not hasattr(self, "front"):
            self.front = np.full(size, -9.0)
            names = [self.g["nodes"][j]["name"] for j in self.g["skins"][0]["joints"]]
            arm = np.array([n.endswith(("_l", "_r")) and not n.startswith(("clavicle", "shoulder", "thigh", "hip", "calf", "knee")) for n in names])
            for p in (p for m in self.g["meshes"] for p in m["primitives"]):
                v, j, w, f = (gltf.numbers(self.g, self.blob, k) for k in (*(p["attributes"][k] for k in ("POSITION", "JOINTS_0", "WEIGHTS_0")), p["indices"]))
                f = f.astype(int).reshape(-1, 3)
                f = f[((arm[j] * w).sum(1) < 0.25)[f].all(1)]
                a, b, c = (v[f[:, k]] for k in range(3))
                q = np.concatenate([a, b, c, (a + b) / 2, (b + c) / 2, (a + c) / 2, (a + b + c) / 3])
                at = np.floor((q[:, :2] - corner) / fine).astype(int)
                on = ((at >= 0) & (at < size)).all(1)
                np.maximum.at(self.front, tuple(at[on].T), q[on, 2])
        q = points + self.P0["spine_03"]
        at = np.clip(np.floor((q[:, :2] - corner) / fine).astype(int), 0, np.array(size) - 1)
        return np.sort(q[:, 2] - self.front[tuple(at.T)])[:4].mean()

    def surface(self, *bones):
        """Points about a centimetre apart on all that hangs from these bones, clothes included, seen from the first of them."""
        out, names = [], [self.g["nodes"][j]["name"] for j in self.g["skins"][0]["joints"]]
        ours = np.array([n in bones for n in names])
        for p in (p for m in self.g["meshes"] for p in m["primitives"]):
            v, j, w, f = (gltf.numbers(self.g, self.blob, k) for k in (*(p["attributes"][k] for k in ("POSITION", "JOINTS_0", "WEIGHTS_0")), p["indices"]))
            f = f.astype(int).reshape(-1, 3)
            f = f[((ours[j] * w).sum(1) > 0.6)[f].all(1)]
            a, b, c = (v[f[:, k]] for k in range(3))
            out += [a, b, c, (a + b) / 2, (b + c) / 2, (a + c) / 2, (a + b + c) / 3]
        q = np.concatenate(out)
        return q[np.unique(np.floor(q / 0.01).astype(int), axis=0, return_index=True)[1]] - self.P0[bones[0]]

    def solve(self, pose):
        """Every bone's turn and place."""
        D, P = {}, {}
        for n in self.names:
            p = self.parent[n]
            D[n] = pose.D.get(n, D[p] if p else np.eye(3))
            P[n] = pose.at if n == "pelvis" else self.P0[n] if not p else P[p] + D[p] @ self.offset(p, n)
        if joints.NAMES[0] in self.P0:
            D.update(joints.turns(D, self.P0))
        return D, P

    def place(self, pose, bone):
        """Where one bone starts."""
        way = []
        while bone != "pelvis":
            way.append(bone)
            bone = self.parent[bone]
        at, D = pose.at, pose.D.get("pelvis", np.eye(3))
        up = "pelvis"
        for n in reversed(way):
            at = at + D @ self.offset(up, n)
            D, up = pose.D.get(n, D), n
        return at

    def turned(self, pose, bone):
        while bone:
            if bone in pose.D:
                return pose.D[bone]
            bone = self.parent[bone]
        return np.eye(3)

    def relax(self, pose, sides="lr"):
        """Fingers as they hang when the hand holds nothing."""
        for s in sides:
            hand = self.turned(pose, "hand_" + s)
            for n, D in self.relaxed[s].items():
                pose.D[n] = hand @ D
        return pose

    def curl(self, pose, s, much):
        """Close the fingers further, by about `much` degrees at the knuckles, twice that at the next joint and three times at the last."""
        knuckles = self.turned(pose, "hand_" + s) @ (self.P0["pinky_01_" + s] - self.P0["index_01_" + s])
        for i, f in enumerate(FINGERS):
            for j in (1, 2, 3):
                n = f"{f}_0{j}_{s}"
                pose.D[n] = turn(knuckles, SIDES[s] * much * j * (0.7 + 0.12 * i)) @ pose.D[n]

    def palm(self, s):
        """Which way the palm looks, in the space of the model, and how high the wrist is when it lies flat on something, gloves included."""
        if s not in self.palms:
            n = unit(np.cross(self.offset("hand_" + s, "middle_01_" + s), self.P0["pinky_01_" + s] - self.P0["index_01_" + s]))
            n = n if n @ [-SIDES[s], -0.3, 0] > 0 else -n
            at = self.surface("hand_" + s, *(f"{f}_0{i}_{s}" for f in FINGERS for i in (1, 2)))
            self.palms[s] = n, float(np.percentile(at @ n, 90))
        return self.palms[s]

    def straight(self, s):
        """The fingers of a flat hand, seen from the hand."""
        n, _ = self.palm(s)
        out = {}
        for f in (*FINGERS, "thumb"):
            for i in (1, 2, 3):
                name = f"{f}_0{i}_{s}"
                d = self.P0[f"{f}_0{i + 1}_{s}"] - self.P0[name] if i < 3 else self.R0[name][:, 1]
                level = unit(d) - n * (unit(d) @ n)
                out[name] = carry(unit(d), n, level, n) if f != "thumb" else np.eye(3)
        return out

    def bend(self, pose, upper, lower, end, target, towards):
        """Turn two bones so that `end` lands on target, with the joint between them pointing `towards`. Returns how far it had to stretch, 1 is straight."""
        a, c = self.length(upper, lower), self.length(lower, end)
        S = self.place(pose, upper)
        d = np.asarray(target, float) - S
        n = np.linalg.norm(d)
        far = n / (a + c)
        d = d / n
        n = min(n, (a + c) * 0.9985)
        x = (a * a - c * c + n * n) / (2 * n)
        y = np.sqrt(max(a * a - x * x, 0))
        side = unit(towards - d * (towards @ d))
        J = S + d * x + side * y
        E = S + d * n
        u0, l0 = self.offset(upper, lower), self.offset(lower, end)
        # The hinge, as the model was built. A leg is almost straight there, so its own bend says little.
        h0 = cross(FRONT, u0 + l0) if upper.startswith("thigh") else cross(u0, l0)
        h = cross(side, d)
        pose.D[upper] = carry(u0, h0, J - S, h)
        pose.D[lower] = carry(l0, h0, E - J, h)
        return far

    def twisted(self, pose, s):
        """How far a hand is turned about its forearm, in degrees from the thumb pointing up: palm down is positive, palm up negative."""
        axis = unit(self.offset("lowerarm_" + s, "hand_" + s))
        return SIDES[s] * np.degrees(joints.twist(pose.D["lowerarm_" + s].T @ pose.D["hand_" + s], axis))

    def folded(self, low, hand, s):
        """How far a wrist bends, in degrees, up, down or sideways. low, hand: the turns of forearm and hand."""
        return np.degrees(np.arccos(np.clip(unit(low @ self.offset("lowerarm_" + s, "hand_" + s)) @ unit(hand @ self.offset("hand_" + s, "middle_01_" + s)), -1, 1)))

    def tracks(self, poses, bones, seconds, moves=False):
        """The turns of these bones as the file stores them. poses: one per key, evenly over the clip."""
        t = np.linspace(0, seconds, len(poses))
        got = [self.solve(p) for p in poses]
        out = {}
        for n in bones:
            p = self.parent[n]
            q = []
            for D, _ in got:
                G = D[n] @ self.R0[n]
                L = (D[p] @ self.R0[p]).T @ G if p else G
                k = to_quat(L)
                q.append(-k if q and k @ q[-1] < 0 else k)
            q = np.array(q)
            if np.abs(q - q[0]).max() < 1e-5:
                out[n, "rotation"] = (t[:1], q[:1])
            else:
                out[n, "rotation"] = (t, q)
        if hasattr(poses[0], "weapon"):
            # The weapon hangs on the right hand.
            q, v = [], []
            for p, (D, P) in zip(poses, got):
                G = D["hand_r"] @ self.R0["hand_r"]
                q.append(to_quat(G.T @ p.D["weapon"]))
                v.append(G.T @ (p.weapon - P["hand_r"]))
            for name, a in (("rotation", np.array(q)), ("translation", np.array(v))):
                same = np.abs(a - a[0]).max() < 1e-4
                out["weapon", name] = (t[:1], a[:1]) if same else (t, a)
        if moves:
            p = self.parent["pelvis"]
            v = np.array([self.R0[p].T @ (P["pelvis"] - self.P0[p]) for _, P in got])
            out["pelvis", "translation"] = (t, v)
        return out
