"""Joints that keep their shape: helper bones between the main ones, and new weights for skin and clothes round every joint.

python joints.py <model.glb> [<out.glb>]

With only two bones at a joint, a bent knee or elbow turns into a hose, a raised shoulder caves in and a turned hand wrings the forearm.
A helper stands half way between the two bones of a joint, and two more spread the turn of the hand along the forearm. They have no will
of their own: turns() derives them from the other bones, and so does game/play/hunter_motion.cpp."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "moves"))
import balance
import gltf
from where import hunter

# Name: (bone it hangs from, bone whose place and rest it shares, how much it takes of that bone's turn).
HALF = {"shoulder": ("clavicle", "upperarm", 0.5), "elbow": ("upperarm", "lowerarm", 0.5), "wrist": ("lowerarm", "hand", 0.5),
        "hip": ("pelvis", "thigh", 0.5), "knee": ("thigh", "calf", 0.5)}
# Name: (how far down the forearm, how much of the hand's turn about the forearm).
TWIST = {"forearm_01": (0.45, 0.5), "forearm_02": (0.88, 1.0)}
SIDES = ("l", "r")
NAMES = [f"{n}_{s}" for s in SIDES for n in (*HALF, *TWIST)]


def unit(v):
    return v / np.linalg.norm(v)


def spin(R):
    """A turn as an axis times its angle."""
    c = np.clip((np.trace(R) - 1) / 2, -1, 1)
    a = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    n = np.linalg.norm(a)
    return a * 0 if n < 1e-9 else a / n * np.arccos(c)


def turn(v):
    a = np.linalg.norm(v)
    if a < 1e-9:
        return np.eye(3)
    x, y, z = v / a
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def twist(R, axis):
    """How far a turn goes round an axis, whatever else it does."""
    w = np.sqrt(max(1 + np.trace(R), 1e-9)) / 2
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (4 * w)
    return (2 * np.arctan2(v @ axis, w) + np.pi) % (2 * np.pi) - np.pi


def turns(D, P0):
    """The turns of the helpers, from those of the other bones. D: turns from the rest, seen from the model. P0: where the bones rest."""
    out = {}
    for s in SIDES:
        low, hand = D["lowerarm_" + s], D["hand_" + s]
        axis = unit(P0["hand_" + s] - P0["lowerarm_" + s])
        a = twist(low.T @ hand, axis)
        for n, (_, much) in TWIST.items():
            out[f"{n}_{s}"] = low @ turn(axis * a * much)
        for n, (up, child, much) in HALF.items():
            U = out["forearm_02_" + s] if n == "wrist" else D[up if up == "pelvis" else f"{up}_{s}"]
            out[f"{n}_{s}"] = U @ turn(spin(U.T @ D[f"{child}_{s}"]) * much)
    return out


def ramp(x, middle, width):
    """0 before a joint, 1 behind it."""
    t = np.clip((x - middle) / width + 0.5, 0, 1)
    return t * t * (3 - 2 * t)


def hinge(v, at, before, after, bends_to, near=0.05, corner=0.011, wide=0.026):
    """How much of each point stays with the bone before a hinge and how much goes with the one behind it. The helper gets the rest.
    bends_to: the side the limb closes to. There the cloth folds softly, and on the other side the joint shows two corners, `corner` metres
    before and behind the hinge and `wide` metres long: the tip of an elbow, or the top and the bottom of a kneecap."""
    axis = unit(unit(at - before) + unit(after - at))
    inner = unit(bends_to - axis * (bends_to @ axis))
    t, side = (v - at) @ axis, np.clip((v - at) @ inner / near, -1, 1) * 0.5 + 0.5
    middle, width = corner + (0.023 - corner) * side, wide + (0.066 - wide) * side
    return 1 - ramp(t, -middle, width), ramp(t, middle, width)


def weigh(v, W, names, P0):
    """New weights for points at `v` in the rest. W: a column for each of `names`. Returns one for each of names + NAMES."""
    at = {n: i for i, n in enumerate(names)}
    out = np.concatenate([W, np.zeros((len(W), len(NAMES)))], 1)
    new = {n: len(names) + i for i, n in enumerate(NAMES)}
    body = [at[n] for n in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01") if n in at]
    for s in SIDES:
        i = {n: at[f"{n}_{s}"] for n in ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf")}
        p = {n: P0[f"{n}_{s}"] for n in ("upperarm", "lowerarm", "hand", "thigh", "calf", "foot")}
        # Elbow.
        arm = W[:, i["upperarm"]] + W[:, i["lowerarm"]] + W[:, i["hand"]]
        fore = p["hand"] - p["lowerarm"]
        to = fore - (p["lowerarm"] - p["upperarm"]) * (fore @ (p["lowerarm"] - p["upperarm"])) / np.sum((p["lowerarm"] - p["upperarm"]) ** 2)
        up, low = hinge(v, p["lowerarm"], p["upperarm"], p["hand"], to)
        upper = arm * up
        out[:, new["elbow_" + s]] = arm * (1 - up - low)
        # Forearm and wrist.
        long = np.linalg.norm(fore)
        t = (v - p["lowerarm"]) @ fore / long
        hand, wrist = ramp(t, long + 0.004, 0.030), ramp(t, long - 0.014, 0.030)
        k = t / long
        (a, _), (b, _) = TWIST.values()
        one, two = np.clip((k - 0.12) / (a - 0.12), 0, 1), np.clip((k - a) / (b - a), 0, 1)
        rest = arm * low * (1 - wrist)
        out[:, i["hand"]] = arm * low * hand
        out[:, new["wrist_" + s]] = arm * low * (wrist - hand)
        out[:, i["lowerarm"]] = rest * (1 - one)
        out[:, new["forearm_01_" + s]] = rest * (one - two)
        out[:, new["forearm_02_" + s]] = rest * two
        # Knee. The boot stays with the shin.
        leg = W[:, i["thigh"]] + W[:, i["calf"]]
        up, low = hinge(v, p["calf"], p["thigh"], p["foot"], np.array([0, 0, -1.0]), 0.06, 0.036, 0.040)
        thigh = leg * up
        out[:, new["knee_" + s]] = leg * (1 - up - low)
        out[:, i["calf"]] = leg * low
        # Shoulder and hip turn in every direction: what the two bones shared goes to the one between them.
        for joint, mine, col, others in (("shoulder", upper, i["upperarm"], [i["clavicle"], *body]), ("hip", thigh, i["thigh"], body)):
            rest = out[:, others].sum(1)
            a = mine / np.maximum(mine + rest, 1e-9)
            half = (1 - np.abs(2 * a - 1)) * (mine + rest)
            out[:, new[f"{joint}_{s}"]] = half
            out[:, col] = np.maximum(2 * a - 1, 0) * (mine + rest)
            out[:, others] *= (np.maximum(1 - 2 * a, 0) / np.maximum(1 - a, 1e-9))[:, None]
    top = np.sort(out, 1)[:, -4][:, None]
    out[out < np.maximum(top, 0.004)] = 0
    return out / out.sum(1, keepdims=True)


def rework(path, out=None):
    """Give a finished model its helpers and new weights, and balance its parts."""
    g, blob = gltf.read(path)
    blob = bytearray(blob)
    skin = g["skins"][0]
    names = [g["nodes"][j]["name"] for j in skin["joints"]]
    if NAMES[0] in names:
        raise SystemExit(f"{path} has its helpers already")
    binds = gltf.numbers(g, blob, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
    M = {n: np.linalg.inv(b) for n, b in zip(names, binds)}
    P0 = {n: m[:3, 3] for n, m in M.items()}

    def put(a, kind, target=None):
        a = np.ascontiguousarray(a)
        blob.extend(b"\0" * (-len(blob) % 4))
        g["bufferViews"].append(dict(buffer=0, byteOffset=len(blob), byteLength=a.nbytes, **(dict(target=target) if target else {})))
        blob.extend(a.tobytes())
        g["accessors"].append(dict(bufferView=len(g["bufferViews"]) - 1, componentType={np.dtype(v): k for k, v in gltf.KINDS.items()}[a.dtype], count=len(a), type=kind))
        return len(g["accessors"]) - 1

    node = {n["name"]: i for i, n in enumerate(g["nodes"])}
    for n in NAMES:
        base, s = n[:-2], n[-1]
        if base in HALF:
            up, child, _ = HALF[base]
            m = M[f"{child}_{s}"].copy()
        else:
            up, m = "lowerarm", M["lowerarm_" + s].copy()
            m[:3, 3] += (P0["hand_" + s] - P0["lowerarm_" + s]) * TWIST[base][0]
        up = up if up == "pelvis" else f"{up}_{s}"
        local = np.linalg.inv(M[up]) @ m
        M[n] = m
        g["nodes"].append(dict(name=n, translation=local[:3, 3].tolist(), rotation=to_quat(local[:3, :3]).tolist()))
        g["nodes"][node[up]].setdefault("children", []).append(len(g["nodes"]) - 1)
        skin["joints"].append(len(g["nodes"]) - 1)
    skin["inverseBindMatrices"] = put(np.stack([np.linalg.inv(M[n]).T.ravel() for n in names + NAMES]).astype(np.float32), "MAT4")
    how = getattr(hunter(g["nodes"][g["scenes"][0]["nodes"][0]]["name"]), "BALANCE", {})
    done, moved = {}, {}
    for mesh in g["meshes"]:
        for p in mesh["primitives"]:
            a = p["attributes"]
            key = (a["POSITION"], a["JOINTS_0"], a["WEIGHTS_0"])
            if key not in done:
                v, j, w = (gltf.numbers(g, blob, k).astype(float) for k in key)
                W = np.zeros((len(v), len(names)))
                for k in range(4):
                    np.add.at(W, (np.arange(len(v)), j[:, k].astype(int)), w[:, k])
                W /= W.sum(1, keepdims=True)
                if how:
                    u, n = balance.move(v, gltf.numbers(g, blob, a["NORMAL"]).astype(float), W, names, P0, how)
                    if np.abs(u - v).max() > 1e-5:
                        v = u
                        moved[key[0]] = put(u.astype(np.float32), "VEC3", 34962), put(n.astype(np.float32), "VEC3", 34962)
                        g["accessors"][moved[key[0]][0]].update(min=u.min(0).tolist(), max=u.max(0).tolist())
                W = weigh(v, W, names, P0)
                best = np.argsort(-W, 1, kind="stable")[:, :4]
                w = np.take_along_axis(W, best, 1)
                best[w == 0] = 0
                done[key] = put(best.astype(np.uint8), "VEC4", 34962), put(w.astype(np.float32), "VEC4", 34962)
            a["JOINTS_0"], a["WEIGHTS_0"] = done[key]
            a["POSITION"], a["NORMAL"] = moved.get(key[0], (a["POSITION"], a["NORMAL"]))
    w = gltf.Writer.__new__(gltf.Writer)
    w.g, w.blob = g, blob
    w.save(out or path)


def to_quat(R):
    from body import to_quat
    return to_quat(R)


if __name__ == "__main__":
    rework(*sys.argv[1:])
