"""Skeleton and skinning of a person, from the CC0 'game engine' rig of MakeHuman (53 bones)."""
import functools
import json

import numpy as np

import human

RIG = human.MH + "/rigs/standard/"


@functools.lru_cache(None)
def _files():
    r = json.load(open(RIG + "rig.game_engine.json"))
    w = json.load(open(RIG + "weights.game_engine.json"))["weights"]
    return r.get("bones", r), w


@functools.lru_cache(None)
def _cubes():
    _, _, f, _, g = human.base()
    out = {}
    for q, n in zip(f, g):
        if n.startswith("joint-"):
            out.setdefault(n, set()).update(q)
    return {k: np.array(sorted(v)) for k, v in out.items()}


def bones(x):
    """name -> (parent, head, tail) for the points x of a whole base mesh."""
    B, _ = _files()

    def at(e):
        return x[_cubes()[e["cube_name"]]].mean(0) if e["strategy"] == "CUBE" else x[e["vertex_indices"]].mean(0)
    out = {k: (b["parent"], at(b["head"]), at(b["tail"])) for k, b in B.items()}
    done, order = set(), []
    while len(order) < len(out):
        for k, b in out.items():
            if k not in done and (not b[0] or b[0] in done):
                order.append(k)
                done.add(k)
    return {k: out[k] for k in order}


@functools.lru_cache(None)
def weights():
    """(19158, 53) skin weights and the bone order."""
    B, W = _files()
    names = list(B)
    M = np.zeros((human.N, len(names)), np.float32)
    for i, n in enumerate(names):
        a = np.array(W.get(n, []), float).reshape(-1, 2)
        M[a[:, 0].astype(int), i] = a[:, 1]
    s = M.sum(1)
    M[s > 0] /= s[s > 0][:, None]
    return M, names


def turn(axis, deg):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    t = np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def matrices(B, pose):
    """World transform of every bone. pose: bone -> rotation matrix in world axes, about the bone's head."""
    M = {}
    for k, (p, h, _) in B.items():
        R = pose.get(k, np.eye(3))
        L = np.eye(4)
        L[:3, :3] = R
        L[:3, 3] = h - R @ h
        M[k] = (M[p] @ L) if p else L
    return M


def skin(x, W, names, M):
    T = np.einsum("vb,bij->vij", W, np.stack([M[n] for n in names]))
    loose = W.sum(1) < 1e-6
    T[loose] = np.eye(4)
    return np.einsum("vij,vj->vi", T[:, :3, :3], x) + T[:, :3, 3]


def relaxed(H, arm=17, elbow=6, curl=8):
    """Lower the arms a little so clothes are cut for a natural stance. Changes H.x, keeps the turns in H.bend and returns the bones."""
    B = bones(H.x)
    W, names = weights()
    pose = {}
    for s, k in (("l", 1), ("r", -1)):
        pose["upperarm_" + s] = turn((0, 1, 0), k * arm)
        d = B["lowerarm_" + s][2] - B["lowerarm_" + s][1]
        pose["lowerarm_" + s] = turn(np.cross(d, (0, -1, 0)), elbow)
    H.bend = matrices(B, pose)
    H.x = skin(H.x, W, names, H.bend)
    return bones(H.x)
