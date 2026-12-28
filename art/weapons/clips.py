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
from clear import FAST, OTHER, Surroundings, make_room, worked
from grasp import frame
from gltf import Glb
from hands import base
from roster.holds import FREE
from roster.moves import MOVES, VIEW
from roster.recoil import RECOIL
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


def bend(u, a, b, start, end):
    """From a to b, leaving and arriving with these speeds."""
    v = 1 - u
    return a * (1 + 2 * u) * v * v + b * (3 - 2 * u) * u * u + start * u * v * v - end * v * u * u


def passing(key):
    """Whether a hand only comes through here: open beside a hold, or out of the picture."""
    return isinstance(key, dict) and (key.get("fingers_like") in ("open", "claw", "hook") or "at" in key)


GRAVITY = 9810  # mm/s²
SUNK = 30  # mm
# the Radian's magazine has a window, so its spent rounds go up out of sight behind the walls of the well instead
TUCKED = {"radian-model-1": 70}  # mm
LEANS = {"glock-18": .40}  # how far a slanted magazine goes ahead for every mm it goes up
ROUNDS = ("mp5", "m4a1-s", "radian-model-1", "ak-47", "desert-eagle", "glock-18")  # these have rounds on show in the magazine
# How a weapon answers what is done to it while one hand holds it: how far it gives, in mm and degrees, for
# every action at full strength. Then it swings back like the weight on a wrist that it is.
GIVES = {
    "magazine-release": dict(pitch=.5, roll=.6), "magazine-out": dict(y=3.5, pitch=1.3, roll=.8), "magazine-hook": dict(y=2.5, z=1, pitch=.5), "magazine-in": dict(y=8, z=2, pitch=2.0, roll=1.4),
    "magazine-knock": dict(y=2, z=-6, pitch=1.5, roll=1.5), "magazine-tap": dict(y=6, pitch=1.6, roll=.8), "magazine-tug": dict(y=-3.5, pitch=-1.0, roll=-.6), "bolt-back": dict(z=5, pitch=.7), "bolt-home": dict(z=-6, pitch=-1.3, roll=-.5), "bolt-lock": dict(z=2, roll=.6),
    "bolt-release": dict(x=3, yaw=-.7, roll=-.8), "bolt-slap": dict(y=-6, pitch=-1.6, roll=1.8), "slide-back": dict(z=5, pitch=1.0), "slide-home": dict(z=-7, pitch=-2.4), "slide-lock": dict(z=2, pitch=.6), "slide-release": dict(x=1.5, y=-1, roll=.4),
    "pump-back": dict(z=5, pitch=.6), "pump-home": dict(z=-6, pitch=-.8), "shell-in": dict(z=-2.5, y=2, pitch=.6), "shell-port": dict(y=-1.5, roll=.4), "shoulder": dict(z=2.5, pitch=-.3), "grab": dict(y=1.5, z=-1.5, pitch=.35),
    "pin-out": dict(x=2, yaw=-.6, roll=.5), "pin-in": dict(x=-3.5, yaw=1.2, roll=-.8), "hinge-open": dict(y=-7, pitch=-2.2, roll=.8), "hinge-shut": dict(y=-6, z=2, pitch=-2.4, roll=-1.2),
}


def give(move, name):
    """What the weapon does at every moment on top of its keys: it gives at each action, sinks a little and
    wanders while only one hand has it. swings: how fast it swings back, in turns a second. hard: how roughly it is handled, 1 being a reload."""
    acts = [(e[0], GIVES[e[1]], e[2] if len(e) > 2 else 1) for e in move.get("events", []) if e[1] in GIVES]
    if not worked(name):
        return lambda t: np.zeros(6)
    swings, calm, hard = 2 * math.pi * move.get("swings", 5.0), .42, move.get("hard", 1)
    ring = swings * math.sqrt(1 - calm * calm)
    top = math.exp(-calm / math.sqrt(1 - calm * calm) * math.acos(calm)) * math.sqrt(1 - calm * calm)  # so that it gives as far as GIVES says

    def at(t):
        out = np.zeros(6)
        for when, how, much in acts:
            if (u := t - when) > 0:
                out += np.array([how.get(c, 0) for c in CHANNELS]) * much * hard * math.exp(-calm * swings * u) * math.sin(ring * u) / top
        # one hand's worth of unrest, that begins and ends with nothing
        free = ease(t / .4) * ease((move["length"] - t) / .4)
        slow = [math.sin(2 * math.pi * f * t + p) for f, p in ((.9, .4), (1.3, 2.1), (.7, 4.0), (1.1, 1.2), (.8, 3.1), (1.7, 5.2))]
        return out + free * np.array([1.6, 1.8, 1.2, .35, .4, .55]) * slow
    return at


def head(frames, move):
    """Where the head turns while a weapon is opened up: it follows the weapon a moment late, and every blow goes through it.
    [(yaw, pitch, roll)] in degrees, one for every frame. Begins and ends with nothing."""
    w = np.array([Rotation.from_matrix(f["W"][:3, :3]).apply([0, 0, 1]).tolist() + f["W"][:3, 3].tolist() for f in frames])
    middle = np.array([(f["W"] @ [0, 180, -100, 1])[:3] for f in frames])
    out, speed, now = [], np.zeros(3), np.zeros(3)
    for i, t in enumerate(np.arange(len(frames)) / FPS):
        fade = ease(t / .25) * ease((move["length"] - t) / .6)
        to = fade * np.clip([-LOOKS[0] * (middle[i, 0] - middle[0, 0]), LOOKS[1] * (middle[i, 1] - middle[0, 1]), LOOKS[2] * (w[i, 0] - w[0, 0])], -4.5, 4.5)
        speed = speed + ((to - now) * NECK ** 2 - 2 * .75 * NECK * speed) / FPS
        now = now + speed / FPS
        d = move["_gives"](t)
        out.append(now + fade * np.array([d[3], d[4], d[5]]) * .28)
    return np.array(out) * move.get("nods", 1)  # nods: how much of that the head takes part in


LOOKS, NECK = (.030, .034, -4.0), 2 * math.pi * 1.5  # degrees for every mm that the weapon goes to the side or up, and for the barrel all the way across


class Rig:
    """One weapon in the hands: turns moves into transforms at any moment."""
    def __init__(self, name):
        self.name, self.around = name, {}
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
        if "falls" in move or "swings" in move:  # nothing heavy stops everywhere at once: it leans in a moment early and points a moment late
            a, b = min(1, t / .1), min(1, max(0, move["length"] - t) / .2)
            d = np.concatenate([d[:3], move["_weapon"](t - .03 * b)[3:5], move["_weapon"](t + .025 * a)[5:]])
        d = d + move["_gives"](t)
        p = np.array(move.get("pivot", self.pivot), float)
        return mat(np.eye(3), p + d[:3]) @ mat(euler(*d[3:]), np.zeros(3)) @ mat(np.eye(3), -p) @ self.base

    def spin(self, move, t):
        """A weapon whirled round a finger or tossed: it turns about a socket while the hand stays."""
        if "spin" not in move:
            return np.eye(4)
        p, d = self.sockets[move["spin"]["about"]], move["_spin"](t)
        return mat(np.eye(3), p + d[:3]) @ mat(euler(*d[3:]), np.zeros(3)) @ mat(np.eye(3), -p)

    def part(self, move, name, t):
        """Movement of a part in the weapon's space, turning about its socket. The rounds on top of a magazine go
        where it goes, and are down inside it until `empty` (s). What rides on another part does its own movement there."""
        for carrier, riders in move.get("rides", {}).items():
            if name in riders:
                return self.part(move, carrier, t) @ self.moved(move, name, t)
        if name == "spare-rounds":
            return self.part(move, "spare", t)
        if name == "rounds":
            spent = np.array([0, TUCKED[self.name], 0]) if self.name in TUCKED else np.array([0, -1, -LEANS.get(self.name, 0)]) * SUNK
            return self.part(move, "magazine", t) @ mat(np.eye(3), spent * (1.0 if t < move.get("empty", 0) else 0.0))
        fall = move.get("falls", {}).get(name)
        if fall and fall["at"] <= t < fall["until"]:
            return self.fall(move, name, fall, t)
        if fall and t >= fall["until"]:  # the next one is already in its first place, not on its way there out of the weapon
            t = max(t, min((k[0] for k in move["parts"][name] if k[0] > fall["until"]), default=t))
        return self.moved(move, name, t)

    def moved(self, move, name, t):
        """The same by its keys alone."""
        d = move["_parts"][name](t) if name in move["_parts"] else np.zeros(6)
        p = move.get("about", {}).get(name, name)
        p = np.array(self.sockets.get(p, np.zeros(3)) if isinstance(p, str) else p, float)
        return mat(np.eye(3), p + d[:3]) @ mat(euler(*d[3:]), np.zeros(3)) @ mat(np.eye(3), -p)

    def fall(self, move, name, how, t):
        """A magazine that is let go of, or thrown. Dropped, it first slides out along the well, then it falls
        through the air on its own. Thrown, it leaves the hand from where it is.
        out: the way out in the weapon's space. well: how far it is guided (mm). push: how fast it starts (mm/s).
        thrown: how fast it leaves the hand, and spin: how it turns in the air, in degrees a second, both in
        view space."""
        start, out, u = self.moved(move, name, how["at"]), np.zeros(3), t - how["at"]
        W0, speed, slid = self.weapon(move, how["at"]), np.array(how.get("thrown", (0, 0, 0)), float), 0
        if "well" in how:
            out = np.array(how["out"], float) / np.linalg.norm(how["out"])
            v, slid = how.get("push", 150), how["well"]
            a = GRAVITY * max(.25, -(W0[:3, :3] @ out)[1])
            free = (-v + math.sqrt(v * v + 2 * a * slid)) / a  # seconds until it has left the well
            if u <= free:
                return mat(np.eye(3), out * (v * u + a * u * u / 2)) @ start
            W0, u = self.weapon(move, how["at"] + free), u - free
            speed = speed + W0[:3, :3] @ out * (v + a * free)
        middle = np.append(how["middle"], 1)
        from_ = W0 @ mat(np.eye(3), out * slid) @ start
        place = (from_ @ middle)[:3] + speed * u + np.array([0, -GRAVITY / 2, 0]) * u * u
        turned = Rotation.from_rotvec(np.array(how["spin"], float) * u, degrees=True).as_matrix() @ from_[:3, :3]
        return np.linalg.inv(self.weapon(move, t)) @ mat(turned, place) @ mat(np.eye(3), -middle[:3])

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
        if spec.get("still") is not None:  # it waits in the picture, where the hold is at that second, while the weapon moves
            M = np.linalg.inv(W) @ self.weapon(move, spec["still"]) @ M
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
        opens, closes = (move["_flows"] and passing(k[1]) for k in (keys[i + 1], keys[i]))
        if opens != closes:  # fingers let go before the hand moves off, and close once it is there
            opts = {**(dict(ease="in", grip="out") if opens else dict(ease="out", grip="in")), **opts}
        e = ease(u, opts.get("ease", "both"))
        p = A[0][:3, 3] * (1 - e) + B[0][:3, 3] * e
        if opens or closes:  # it does not stop at a place it only passes
            e = min(1, max(0, bend(u, 0, 1, float(closes), float(opens))))
            ends = []
            for k, stops in ((i, not closes), (i + 1, not opens)):
                before, after = keys[max(0, k - 1)], keys[min(len(keys) - 1, k + 1)]
                ends.append(np.zeros(3) if stops else (self.reach(move, side, after[1], t, W)[0] - self.reach(move, side, before[1], t, W)[0])[:3, 3] * (t1 - t0) / (after[0] - before[0]))
            p = bend(u, A[0][:3, 3], B[0][:3, 3], *ends)
        R = Slerp([0, 1], Rotation.from_matrix([A[0][:3, :3], B[0][:3, :3]]))(e)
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

    def sample(self, move, name=""):
        """All node transforms over time: {node: (positions in metres, quaternions)}."""
        length = move["length"]
        move["_gives"], move["_flows"] = give(move, name), worked(name)
        move["_weapon"] = track(move.get("weapon", []), length)
        if "spin" in move:
            move["_spin"] = track(move["spin"]["turns"], length)
        move["_elbows"] = {k: track(v, length) for k, v in move.get("elbows", {}).items()}
        move["_parts"] = {k: track(v, length) for k, v in move.get("parts", {}).items()}
        for riders in move.get("rides", {}).values():
            for p in riders:
                move["_parts"].setdefault(p, track([], length))
        if "magazine" in move["_parts"] and self.name in ROUNDS:
            move["_parts"]["rounds"] = None
        if "spare" in move["_parts"]:
            move["_parts"]["spare-rounds"] = None
        n = int(round(length * FPS)) + 1
        times = np.arange(n) / FPS
        out, rest, frames = {}, {}, []

        def put(node, M):
            out.setdefault(node, []).append((M[:3, 3] * .001, Rotation.from_matrix(M[:3, :3]).as_quat()))
        for t in times:
            W = self.weapon(move, t)
            f = dict(W=W, S=self.spin(move, t), parts={p: self.part(move, p, t) for p in move["_parts"] if p[0] != "_"})
            for side in move["hands"]:
                H, angles = self.hand(move, side, t, W)
                v = (W @ H)[:3, 3]
                rest.setdefault(side, (self.base @ self.reach(move, side, self.idle(side), 0, W)[0])[:3, 3] if self.idle(side) else v)
                pull = (v - rest[side]) * move.get("follow", .45)
                if side in move["_elbows"]:
                    pull = pull + move["_elbows"][side](t)[:3]
                f[side] = dict(H=H, angles=angles, fore=self.forearm(side, H, W, pull).as_matrix())
            frames.append(f)
        if worked(name):
            if (kind := "reload" in name) not in self.around:
                self.around[kind] = Surroundings(self, clips=kind or name)
            self.frames = {}
            for side, other in OTHER.items() if any("on" in k[1] for k in move["hands"]["right"]) else [("left", "right")]:  # a right hand that stays on its grip needs no room
                now = self.frames[side] = [dict(f[side], other=f[other], parts=f["parts"], safe=side == "left" and self.at_ease(move, t), gone=self.gone(move, t)) for f, t in zip(frames, times)]
                moved = make_room(self.around[kind], now, self.held(move, side), side, FAST * (3 if "hard" in move else 1))
                print(f"{self.name} {name}: the {side} hand goes up to {moved[0]:.0f} mm out of its way, the forearm turns up to {moved[1]:.0f} degrees", flush=True)
                for f, k in zip(frames, now):
                    f[side] = k
        if "hard" in move:
            for turn in head(frames, move):
                put("head", mat(euler(*turn), np.zeros(3)))
        for f in frames:
            put("weapon", f["W"] @ f["S"])
            back = np.linalg.inv(f["S"])
            for p, M in f["parts"].items():
                put(p, M)
            for side in move["hands"]:
                put(f"{side}-wrist", back @ f[side]["H"])
                turned = {k: (a[0], a[1] * (1 if side == "left" else -1), a[2] * (1 if side == "left" else -1)) for k, a in f[side]["angles"].items()}
                by = {j.name: j for j in self.joints[side]}
                for j in self.joints[side]:
                    if j.parent is None:
                        continue
                    p = by[j.parent]
                    R = f[side]["fore"] if j.name == "forearm" else Rotation.from_euler("YXZ", [turned.get(j.name, (0, 0, 0))[k] for k in (1, 0, 2)], degrees=True).as_matrix()
                    put(f"{side}-{j.name}", mat(p.frame.T @ j.frame @ R, p.frame.T @ (j.pos - p.pos)))
        return times, {k: (np.array([a for a, _ in v]), np.array([b for _, b in v])) for k, v in out.items()}

    @staticmethod
    def at_ease(move, t):
        """Whether the right hand is in its hold with the finger off the trigger, all the way."""
        keys = move["hands"]["right"]
        return any(a[1] == b[1] == "safe" and a[0] <= t <= b[0] for a, b in zip(keys, keys[1:]))

    @staticmethod
    def gone(move, t):
        """The parts that nobody sees at this moment: the old one has fallen, the new one is not in the hand yet."""
        takes = lambda p, end: min((k[0] for k in move["hands"]["left"] if k[0] >= end and isinstance(k[1], dict) and k[1].get("on") == p), default=end)
        out = {p for p, fall in move.get("falls", {}).items() if fall["until"] - .02 <= t < takes(p, fall["until"])}
        if "spare" in move:  # the hand brings the new one while the old one is still in the weapon
            start, end = move["spare"]
            out = {"magazine"} if move["falls"]["magazine"]["until"] - .02 <= t < end else set()
            out |= set() if start <= t < end else {"spare"}
        return out

    @staticmethod
    def held(move, side="left"):
        """The frames in which a hand really has hold of something: from one key to the next with the same hold."""
        real = lambda q: isinstance(q, str) or ("hold" in q and "off" not in q and "fingers_like" not in q)
        same = lambda q: q if isinstance(q, str) else (q["hold"], q.get("on"))
        keys, out = [k for k in move["hands"][side]], set()
        for a, b in zip(keys, keys[1:] + [None]):
            if real(a[1]) or isinstance(a[1], dict) and a[1].get("keep"):
                out.add(round(a[0] * FPS))
                kept = b and isinstance(a[1], dict) and a[1].get("keep")  # on the way to the next key it does not open and is not swung aside
                if kept or b and real(b[1]) and same(a[1]) == same(b[1]):
                    out.update(range(round(a[0] * FPS), round(b[0] * FPS) + 1))
        return out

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
            line /= np.maximum(np.linalg.norm(line, axis=1, keepdims=True), 1e-9)  # half way round there is no line between two turns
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
        times, nodes = rig.sample(move, clip)
        tracks = []
        for node, (p, q) in nodes.items():
            fixed = node not in ("weapon", "left-wrist", "right-wrist") and node.split("-")[0] in ("left", "right")
            if not fixed and node != "head":
                tracks.append((node, "translation", *thin(times, p, .00012)))
            tracks.append((node, "rotation", *thin(times, q, .0011, True)))
        clips[clip] = (move["length"], move.get("events", []), tracks)
    return rig, clips


def add_clips(glb, clips, index):
    for clip, (length, events, tracks) in clips.items():
        glb.clip(clip, [(index[n], w, t, v) for n, w, t, v in tracks if n in index],
                 dict(length=length, events=[dict(time=e[0], name=e[1]) for e in events]))


def main():
    os.makedirs(OUT, exist_ok=True)
    rules = read_rules()
    for name in [a for a in sys.argv[1:] if a in MOVES] or list(MOVES):
        print("\n".join(differences(name, MOVES[name], rules[name])) or f"{name} fits the match rules", flush=True)
        rig, clips = bake(name)
        glb, index = Glb(), {}
        nodes = {n for _, _, tr in clips.values() for n, *_ in tr} - {"weapon", "head"}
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
        if any(n == "head" for _, _, tr in clips.values() for n, *_ in tr):
            index["head"] = glb.node("head")
        add_clips(glb, clips, index)
        path = os.path.join(OUT, name + ".glb")
        glb.save(path, [index[n] for n in ("weapon", "head") if n in index], extras=dict(fov=VIEW[name]["fov"], **({"recoil": RECOIL[name]} if name in RECOIL else {})))
        print(name, {k: (v[0], sum(len(t[2]) for t in v[2])) for k, v in clips.items()}, os.path.getsize(path) // 1024, "KB", flush=True)


if __name__ == "__main__":
    main()
