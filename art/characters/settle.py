"""Loose cloth that would cut into what is below it once the arms hang down: python settle.py <model.glb>

A Hunter is made with his arms held away from him, and a poncho follows the arm when it comes down. Here the cloth is pushed clear in the pose
in which he stands at ease (his clip "idle"), and the change is brought back to the pose he is made in. SETTLE in hunters/<name>/__init__.py lists
what, one after the other: pick = which cloth, from its lowest and highest corner; at = where, a function of the points, 0 to 1; gap = how far off it stays;
arms = how much of the arms may be in what it is kept off; under = what that is, if not everything. All with z up, looking along +y at him.
UNSEEN lists what the cloth covers at all times: pick = which pieces, at = where. Those triangles go."""
import json
import os
import struct
import sys

import bpy  # noqa: F401  Before mathutils.
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from where import hunter

KIND = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDE = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)


def matrix(q, t):
    x, y, z, w = q
    M = np.eye(4)
    M[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    M[:3, 3] = t
    return M


def normals(x, F):
    n = np.cross(x[F[:, 1]] - x[F[:, 0]], x[F[:, 2]] - x[F[:, 0]])
    N = np.zeros_like(x)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def dense(F, n=5):
    """Places spread over every triangle: which corners, and how much of each."""
    b = np.array([(i, j, n - i - j) for i in range(n + 1) for j in range(n + 1 - i)]) / n
    return np.repeat(F, len(b), 0), np.tile(b, (len(F), 1))


def main(path):
    raw = bytearray(open(path, "rb").read())
    n = struct.unpack("<I", raw[12:16])[0]
    g = json.loads(raw[20:20 + n])
    blob = memoryview(raw)[28 + n:]

    def get(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        assert "byteStride" not in v
        return np.frombuffer(blob, KIND[a["componentType"]], a["count"] * WIDE[a["type"]], v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(a["count"], -1)
    nodes = g["nodes"]
    every = hunter(nodes[g["scenes"][0]["nodes"][0]]["name"]).SETTLE
    parent = {c: i for i, q in enumerate(nodes) for c in q.get("children", [])}
    local = {i: [q.get("rotation", [0, 0, 0, 1.0]), q.get("translation", [0, 0, 0.0])] for i, q in enumerate(nodes)}
    for ch in next(a for a in g["animations"] if a["name"] == "idle")["channels"]:
        where_ = ("rotation", "translation").index(ch["target"]["path"]) if ch["target"]["path"] in ("rotation", "translation") else None
        if where_ is not None:
            clip = next(a for a in g["animations"] if a["name"] == "idle")
            local[ch["target"]["node"]][where_] = get(clip["samplers"][ch["sampler"]]["output"])[0].astype(float)
    world = lambda i: (world(parent[i]) if i in parent else np.eye(4)) @ matrix(*local[i])
    skin = g["skins"][0]
    back = get(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    bones = np.array([world(j) @ back[k] for k, j in enumerate(skin["joints"])])
    arm = np.array([nodes[j]["name"].split("_")[0] in ("upperarm", "lowerarm", "hand", "elbow", "wrist", "forearm", "shoulder", "thumb", "index", "middle", "ring", "pinky") for j in skin["joints"]])

    X, F, M, A, src, parts = [], [], [], [], [], []
    m = 0
    for mesh in g["meshes"]:
        if mesh["name"].endswith(("-body", "-gear")):
            for p in mesh["primitives"]:
                at = p["attributes"]
                x, w, j = get(at["POSITION"]), get(at["WEIGHTS_0"]).astype(float), get(at["JOINTS_0"]).astype(int)
                w = w / w.sum(1, keepdims=True)
                X.append(x.astype(float)), F.append(get(p["indices"]).reshape(-1, 3).astype(int) + m), M.append(np.einsum("ij,ijkl->ikl", w, bones[j])), A.append((w * arm[j]).sum(1)), src.append((at, m, len(x))), parts.append((p["indices"], len(x)))
                m += len(x)
    X, F, M, A = (np.concatenate(k) for k in (X, F, M, A))
    _, first, same = np.unique(np.round(X / 2e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)  # as one where the sheets are cut
    same = same.ravel()
    x, T, R, a = X[first], same[F], M[first], A[first]
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    near = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(x), len(x)))
    near = ((near + near.T) > 0).astype(float)
    _, lab = connected_components(near, False)
    spread = diags(1 / np.maximum(np.asarray(near.sum(1)).ravel(), 1)) @ near

    up = lambda p: np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)
    box = lambda on: (np.array([x[on, 0].min(), -x[on, 2].max(), x[on, 1].min()]), np.array([x[on, 0].max(), -x[on, 2].min(), x[on, 1].max()]))
    posed, moved = np.einsum("ikl,il->ik", R[:, :3, :3], x) + R[:, :3, 3], np.zeros_like(x)
    boxes = {k: (x[lab == k].min(0), x[lab == k].max(0), (lab == k).sum()) for k in np.unique(lab)}
    for how in every:
        fits = [k for k in boxes if how["pick"](*box(lab == k))]
        cloth = max(fits, key=lambda k: boxes[k][2])
        below = np.isin(lab, [k for k in boxes if "under" not in how or how["under"](*box(lab == k))])
        mine = lab == cloth
        print(f"  settle: a cloth of {mine.sum()} points, {(up(boxes[cloth][1]) - up(boxes[cloth][0])).round(2)} m")
        d, _ = cKDTree(x[mine]).query(x)
        hems = np.zeros(len(x), bool)  # its edge and its tassels go where it goes
        for k, (lo, hi, c) in boxes.items():
            on = lab == k
            if k != cloth and d[on].max() < 0.075 and d[on].min() < 0.006 and (c < 30 or d[on].max() < 0.009):
                hems |= on
        y = posed.copy()
        free = how["at"](up(x)) * mine
        Tc, To = T[mine[T].all(1)], T[~(mine | hems)[T].any(1) & (a[T] < how["arms"]).all(1) & below[T[:, 0]]]
        N = normals(y, To)
        c0, b0 = dense(To)
        P = np.einsum("ijk,ij->ik", y[c0], b0)
        Q = np.einsum("ijk,ij->ik", N[c0], b0)
        tree = cKDTree(P)
        Tc = Tc[(free[Tc] > 0).any(1)]
        c1, b1 = dense(Tc)
        start = y.copy()
        for turn in range(14):
            p = np.einsum("ijk,ij->ik", y[c1], b1)
            d, i = tree.query(p)
            high = ((p - P[i]) * Q[i]).sum(1)
            need = np.clip(how["gap"] - high, 0, 0.04) * (d < 0.05) * np.einsum("ij,ij->i", free[c1], b1)
            if turn in (0, 13):
                print(f"  settle: {int((need > how['gap']).sum())} of {len(p)} places inside, up to {(need.max() - how['gap']) * 1000:.0f} mm")
            most, push = np.zeros(len(x)), np.zeros_like(x)
            for k in range(3):  # each corner goes as far as the worst place on its triangles asks
                order = np.argsort(need)
                ids = c1[order, k]
                better = need[order] > most[ids]
                push[ids[better]], most[ids[better]] = (Q[i] * need[:, None])[order][better], need[order][better]
            move = push.copy()
            for _ in range(3):
                move = spread @ move
            big = np.linalg.norm(push, axis=1) > np.linalg.norm(move, axis=1)
            y = y + np.where(big[:, None], push, move) * np.where(mine, 1, 0)[:, None] * (0.7 if turn < 12 else 1)
            if turn < 11:  # thick cloth has no small bumps
                y = y + (spread @ y - y) * (0.35 * (free > 0) * (np.linalg.norm(y - start, axis=1) > 0.001))[:, None]
        shift = y - start
        tc = cKDTree(start[mine])
        shift[hems] = shift[mine][tc.query(start[hems])[1]]
        posed = posed + shift
        moved += np.einsum("ikl,il->ik", np.linalg.inv(R[:, :3, :3]), shift)
        print(f"  settle: {int((np.linalg.norm(shift, axis=1) > 1e-4).sum())} points moved, up to {np.linalg.norm(shift, axis=1).max() * 1000:.0f} mm")
    before, after = normals(x, T), normals(x + moved, T)
    change = (after - before) * (np.linalg.norm(moved, axis=1) > 1e-4)[:, None]
    for at, m, c in src:
        k = same[m:m + c]
        for key, add in (("POSITION", moved), ("NORMAL", change)):
            v = get(at[key]) + add[k]
            if key == "NORMAL":
                v = v / np.linalg.norm(v, axis=1, keepdims=True)
            acc = g["accessors"][at[key]]
            view = g["bufferViews"][acc["bufferView"]]
            o = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
            blob[o:o + v.size * 4] = v.astype("<f4").tobytes()
            if "min" in acc:
                acc["min"], acc["max"] = v.astype("<f4").min(0).tolist(), v.astype("<f4").max(0).tolist()
    lose = getattr(hunter(nodes[g["scenes"][0]["nodes"][0]]["name"]), "UNSEEN", None)
    if lose:  # what always lies under cloth can only come through it
        out = np.zeros(len(x), bool)
        for q in lose:
            out |= np.isin(lab, [k for k in boxes if q["pick"](*box(lab == k))]) & q["at"](up(x))
        start = 0
        for acc, count in parts:
            f = get(acc).reshape(-1, 3)
            keep = ~out[same[f.astype(int) + start]].all(1)
            a = g["accessors"][acc]
            o = g["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
            left = f[keep].tobytes()
            blob[o:o + len(left)] = left
            a["count"] = int(keep.sum()) * 3
            a.pop("min", None), a.pop("max", None)
            print(f"  settle: {int((~keep).sum())} triangles gone that the cloth always covers")
            start += count
    head = json.dumps(g, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    rest = bytes(raw[20 + n:])
    with open(path + ".new", "wb") as f:
        f.write(b"glTF" + struct.pack("<II", 2, 20 + len(head) + len(rest)) + struct.pack("<I4s", len(head), b"JSON") + head + rest)
    os.replace(path + ".new", path)


if __name__ == "__main__":
    main(sys.argv[1])
