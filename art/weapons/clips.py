"""Bake the first-person animations: python clips.py [weapon ...]

roster/moves.py says what happens and when; the solved grips say how a hand sits on each part.
Every clip is sampled at 60 frames a second, thinned to the keys that matter, and written as glTF
animations:
  build/clips/<weapon>.glb  nodes and clips only. Names match the weapon and glove files, so the
                            same clips drive any glove and any finish.

View space is the camera's: +x right, +y up, -z ahead, the eye at the origin. The "weapon" node
carries the weapon in view space. Moving parts and both wrists are its children.
Clip extras list the events a game reacts to: when a magazine leaves, when a case flies out.
"""
import json
import math
import os
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation, Slerp

import grips
from grasp import frame
from gltf import Glb
from hands import base
from roster.holds import FREE
from roster.moves import MOVES, VIEW
from roster.rules import differences, read as read_rules

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build/clips")
FPS = 60
CHANNELS = ("x", "y", "z", "yaw", "pitch", "roll")
FLEX = 68  # how far a wrist bends, in degrees
ASIDE = 24  # how far the first finger swings out, in degrees, to get round the trigger guard


def euler(yaw, pitch, roll):
    return Rotation.from_euler("YXZ", [yaw, pitch, roll], degrees=True)


def mat(R, p):
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = R.as_matrix() if hasattr(R, "as_matrix") else R, p
    return M


def track(keys, length):
    """Smooth curve through (time, {channel: value}) keys. A missing channel holds its last value."""
    if not keys:
        return lambda t: np.zeros(6)
    if keys[0][0] > 0:
        keys = [(0.0, {})] + list(keys)
    last, rows = dict.fromkeys(CHANNELS, 0.0), []
    for _, k in keys:
        last = {**last, **k}
        rows.append([last[c] for c in CHANNELS])
    T, V = np.array([k[0] for k in keys], float), np.array(rows, float)
    if len(T) == 1:
        return lambda t: V[0]
    f = PchipInterpolator(T, V, axis=0)
    return lambda t: f(min(max(t, T[0]), T[-1]))


def ease(u, kind="both"):
    u = min(1.0, max(0.0, u))
    if kind == "in":
        return u * u * (1.6 - .6 * u)
    if kind == "out":
        return 1 - (1 - u) ** 2 * (1.6 - .6 * (1 - u))
    return u * u * u * (u * (u * 6 - 15) + 10)


class Rig:
    """One weapon in the hands: turns moves into transforms at any moment."""
    def __init__(self, name):
        self.name = name
        view = VIEW[name]
        eye = mat(euler(*view["turn"]), np.array(view["eye"], float))
        self.base = np.linalg.inv(eye)
        self.elbows = {k: np.array(v, float) for k, v in view["elbows"].items()}
        self.holds = json.load(open(grips.FILE))[name]
        self.sockets = grips.weapon_surface(name)[3]
        self.pivot = (self.base @ np.append(self.sockets.get("grip", np.zeros(3)), 1))[:3]
        self.joints = {}
        for side in ("left", "right"):
            s = 1 if side == "left" else -1
            js = []
            for j in base.load(0)[1] if side == "left" else self.joints["left"]:
                fr = j.frame.copy()
                if s < 0:
                    fr = fr * np.array([[-1], [1], [1]]) * np.array([[-1, 1, 1]])
                js.append(base.Joint(j.name, j.parent, j.pos * [s, 1, 1], fr))
            self.joints[side] = js

    def weapon(self, move, t):
        d = move["_weapon"](t)
        p = np.array(move.get("pivot", self.pivot), float)
        return mat(np.eye(3), p + d[:3]) @ mat(euler(*d[3:]), np.zeros(3)) @ mat(np.eye(3), -p) @ self.base

    def spin(self, move, t):
        """A weapon whirled round a finger or tossed: it turns about a socket while the hand stays."""
        if "spin" not in move:
            return np.eye(4)
        p, d = self.sockets[move["spin"]["about"]], move["_spin"](t)
        return mat(np.eye(3), p + d[:3]) @ mat(euler(*d[3:]), np.zeros(3)) @ mat(np.eye(3), -p)

    def part(self, move, name, t):
        """Movement of a part in the weapon's space, turning about its socket."""
        d = move["_parts"][name](t) if name in move["_parts"] else np.zeros(6)
        p = np.array(move.get("about", {}).get(name, self.sockets.get(name, np.zeros(3))), float)
        return mat(np.eye(3), p + d[:3]) @ mat(euler(*d[3:]), np.zeros(3)) @ mat(np.eye(3), -p)

    def reach(self, move, side, spec, t, W):
        """Where a hand is for one key of its track: (matrix in weapon space, finger angles)."""
        if isinstance(spec, str):
            spec = dict(hold=spec)
        if "hold" in spec:
            h = self.holds[spec["hold"]]
            M = mat(Rotation.from_quat(h["rotation"]), np.array(h["position"]) * 1000)
            angles = dict(h["angles"])
        else:
            M = np.linalg.inv(W) @ mat(frame(spec["palm"], spec["fingers"]), np.array(spec["at"], float))
            angles = {}
        if spec.get("off") is not None or spec.get("turn") is not None:
            M = mat(np.eye(3), spec.get("off", (0, 0, 0))) @ M @ mat(euler(*spec.get("turn", (0, 0, 0))), np.zeros(3))
        if spec.get("on"):
            M = self.part(move, spec["on"], spec.get("when", t)) @ M
        for k in ([spec["fingers_like"]] if "fingers_like" in spec else []):
            angles = dict(FREE[k])
        angles.update(spec.get("angles", {}))
        return M, angles

    def hand(self, move, side, t, W):
        keys = move["hands"][side]
        i = max(k for k in range(len(keys)) if keys[k][0] <= t + 1e-9)
        A = self.reach(move, side, keys[i][1], t, W)
        if i + 1 == len(keys):
            return A
        t0, t1 = keys[i][0], keys[i + 1][0]
        opts = keys[i + 1][2] if len(keys[i + 1]) > 2 else {}
        B = self.reach(move, side, keys[i + 1][1], t, W)
        u = (t - t0) / (t1 - t0)
        e = ease(u, opts.get("ease", "both"))
        R = Slerp([0, 1], Rotation.from_matrix([A[0][:3, :3], B[0][:3, :3]]))(e)
        p = A[0][:3, 3] * (1 - e) + B[0][:3, 3] * e
        if "arc" in opts:  # swing wide on the way, in view space
            p = p + W[:3, :3].T @ np.array(opts["arc"], float) * math.sin(math.pi * e)
        loose = 1 - opts.get("loose", 0) * math.sin(math.pi * u)
        g = ease(u, opts.get("grip", "both"))
        angles = {}
        for j in set(A[1]) | set(B[1]):
            a, b = np.array(A[1].get(j, (0, 0, 0)), float), np.array(B[1].get(j, (0, 0, 0)), float)
            c = a * (1 - g) + b * g
            if j == "index-finger-phalanx-proximal" and [keys[i][1], keys[i + 1][1]] in (["grip", "safe"], ["safe", "grip"]):
                c[0] -= ASIDE * math.sin(math.pi * g)
            angles[j] = c * [loose if "thumb" not in j else 1, 1, 1]
        if "keep" in opts:
            a, b, now = (self.bone(side, opts["keep"], m, k) for m, k in (A, B, (mat(R, p), angles)))
            p = p + a * (1 - e) + b * e - now
        return mat(R, p), angles

    def bone(self, side, joint, M, angles):
        """The middle of a finger bone, in the weapon's space."""
        s = 1 if side == "left" else -1
        P = base.pose(self.joints[side], {k: (a[0], a[1] * s, a[2] * s) for k, a in angles.items()})[joint]
        return (M @ P @ [0, 0, 10, 1])[:3]

    def forearm(self, side, H, W, pull):
        """The arm runs from the wrist towards an elbow that follows the hand a little."""
        view = W @ H
        elbow = self.elbows[side] + pull
        d = view[:3, :3].T @ (elbow - view[:3, 3])
        d /= np.linalg.norm(d)
        a = np.array([0, 0, -1.0])
        ax, ang = np.cross(a, d), math.degrees(math.acos(np.clip(a @ d, -1, 1)))
        if np.linalg.norm(ax) < 1e-6:
            return Rotation.identity()
        return Rotation.from_rotvec(ax / np.linalg.norm(ax) * min(ang, FLEX), degrees=True)

    def sample(self, move):
        """All node transforms over time: {node: (positions in metres, quaternions)}."""
        length = move["length"]
        move["_weapon"] = track(move.get("weapon", []), length)
        if "spin" in move:
            move["_spin"] = track(move["spin"]["turns"], length)
        move["_elbows"] = {k: track(v, length) for k, v in move.get("elbows", {}).items()}
        move["_parts"] = {k: track(v, length) for k, v in move.get("parts", {}).items()}
        n = int(round(length * FPS)) + 1
        times = np.arange(n) / FPS
        out = {}

        def put(node, M):
            out.setdefault(node, []).append((M[:3, 3] * .001, Rotation.from_matrix(M[:3, :3]).as_quat()))
        rest = {}
        for i, t in enumerate(times):
            W = self.weapon(move, t)
            S = self.spin(move, t)
            back = np.linalg.inv(S)
            put("weapon", W @ S)
            for p in move["_parts"]:
                put(p, self.part(move, p, t))
            for side in move["hands"]:
                H, angles = self.hand(move, side, t, W)
                v = (W @ H)[:3, 3]
                rest.setdefault(side, (self.base @ self.reach(move, side, self.idle(side), 0, W)[0])[:3, 3] if self.idle(side) else v)
                put(f"{side}-wrist", back @ H)
                pull = (v - rest[side]) * move.get("follow", .45)
                if side in move["_elbows"]:
                    pull = pull + move["_elbows"][side](t)[:3]
                fore = self.forearm(side, H, W, pull)
                turned = {k: (a[0], a[1] * (1 if side == "left" else -1), a[2] * (1 if side == "left" else -1)) for k, a in angles.items()}
                by = {j.name: j for j in self.joints[side]}
                for j in self.joints[side]:
                    if j.parent is None:
                        continue
                    p = by[j.parent]
                    R = fore if j.name == "forearm" else Rotation.from_euler("YXZ", [turned.get(j.name, (0, 0, 0))[k] for k in (1, 0, 2)], degrees=True)
                    put(f"{side}-{j.name}", mat(p.frame.T @ j.frame @ R.as_matrix(), p.frame.T @ (j.pos - p.pos)))
        return times, {k: (np.array([a for a, _ in v]), np.array([b for _, b in v])) for k, v in out.items()}

    def idle(self, side):
        return {"left": "support", "right": "grip"}[side] if {"left": "support", "right": "grip"}[side] in self.holds else None


def thin(times, v, tol, turn=False):
    """Keep only the keys a straight line between neighbours cannot stand in for."""
    if turn:
        v = v.copy()
        for i in range(1, len(v)):  # stay on one side, so blends take the short way
            if v[i] @ v[i - 1] < 0:
                v[i] = -v[i]
    keep, todo = {0, len(v) - 1}, [(0, len(v) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        u = ((times[a + 1:b] - times[a]) / (times[b] - times[a]))[:, None]
        line = v[a] * (1 - u) + v[b] * u
        if turn:
            line /= np.linalg.norm(line, axis=1, keepdims=True)
        e = np.linalg.norm(v[a + 1:b] - line, axis=1)
        k = int(e.argmax())
        if e[k] > tol:
            m = a + 1 + k
            keep.add(m)
            todo += [(a, m), (m, b)]
    k = sorted(keep)
    if len(k) == 2 and np.linalg.norm(v[0] - v[-1]) < tol:
        k = [0]
    return times[k], v[k]


def bake(name):
    """Returns the clips of a weapon: {clip: (length, events, [(node, path, times, values)])}."""
    rig, clips = Rig(name), {}
    for clip, move in MOVES[name].items():
        times, nodes = rig.sample(move)
        tracks = []
        for node, (p, q) in nodes.items():
            fixed = node not in ("weapon", "left-wrist", "right-wrist") and node.split("-")[0] in ("left", "right")
            if not fixed:
                tracks.append((node, "translation", *thin(times, p, .00012)))
            tracks.append((node, "rotation", *thin(times, q, .0011, True)))
        clips[clip] = (move["length"], move.get("events", []), tracks)
    return rig, clips


def add_clips(glb, clips, index):
    for clip, (length, events, tracks) in clips.items():
        glb.clip(clip, [(index[n], w, t, v) for n, w, t, v in tracks if n in index],
                 dict(length=length, events=[dict(time=t, name=e) for t, e in events]))


def main():
    os.makedirs(OUT, exist_ok=True)
    rules = read_rules()
    for name in [a for a in sys.argv[1:] if a in MOVES] or list(MOVES):
        print("\n".join(differences(name, MOVES[name], rules[name])) or f"{name} fits the match rules", flush=True)
        rig, clips = bake(name)
        glb, index = Glb(), {}
        nodes = {n for _, _, tr in clips.values() for n, *_ in tr} - {"weapon"}
        for n in sorted(nodes):
            index[n] = glb.node(n)
        kids = {}
        for side in ("left", "right"):
            for j in rig.joints[side]:
                if j.parent and f"{side}-{j.name}" in index:
                    kids.setdefault(f"{side}-{j.parent}", []).append(f"{side}-{j.name}")
        held = {c for k in kids.values() for c in k}
        for p, cs in kids.items():
            glb.nodes[index[p]]["children"] = [index[c] for c in cs]
        root = mat(np.eye(3), np.zeros(3)) @ rig.base
        index["weapon"] = glb.node("weapon", children=[index[n] for n in sorted(nodes - held)], translation=(root[:3, 3] * .001).tolist(),
                                   rotation=Rotation.from_matrix(root[:3, :3]).as_quat().tolist())
        add_clips(glb, clips, index)
        path = os.path.join(OUT, name + ".glb")
        glb.save(path, [index["weapon"]], extras=dict(fov=VIEW[name]["fov"]))
        print(name, {k: (v[0], sum(len(t[2]) for t in v[2])) for k, v in clips.items()}, os.path.getsize(path) // 1024, "KB", flush=True)


if __name__ == "__main__":
    main()
