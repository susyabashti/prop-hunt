"""Find skin or a shirt that comes through what lies over it while a Hunter moves.

python tools/through.py build/characters/marshal.glb marshal-show.glb marshal-moves.glb [--only picked,reload] [--steps 6]

A point counts when something covered it while standing still, nothing covers it now, and that cover is just behind it."""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path += [os.path.join(HERE, "moves"), HERE]
import bpy  # noqa: F401  Before mathutils.
import numpy as np
from mathutils.bvhtree import BVHTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

import gltf
from posing import bindings, places, read, with_helpers

FAR = 0.035


def load(path):
    """Points, normals, weights and faces of all parts together, and the names of the bones."""
    g, blob = read(path)
    names = [g["nodes"][j]["name"] for j in g["skins"][0]["joints"]]
    v, n, W, F = [], [], [], []
    for m in g["meshes"]:
        for p in m["primitives"]:
            a = p["attributes"]
            q, r, j, w = (gltf.numbers(g, blob, a[k]).astype(float) for k in ("POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0"))
            U = np.zeros((len(q), len(names)))
            for k in range(4):
                np.add.at(U, (np.arange(len(q)), j[:, k].astype(int)), w[:, k])
            F.append(gltf.numbers(g, blob, p["indices"]).astype(int).reshape(-1, 3) + sum(map(len, v)))
            v.append(q), n.append(r), W.append(U)
    return (*map(np.concatenate, (v, n, W, F)), names)


def with_middles(v, F):
    """The points, and the middle of every face."""
    return np.concatenate([v, v[F].mean(1)])


def covers(v, n, F, piece, which):
    """What lies over these points: the piece, or -1."""
    tree, out = BVHTree.FromPolygons(v[:F.max() + 1].tolist(), F.tolist()), np.full(len(v), -1)
    for i in which:
        at, far = v[i] + n[i] * 0.0002, FAR
        while far > 0:
            hit, across, k, d = tree.ray_cast(at.tolist(), n[i].tolist(), far)
            if hit is None:
                break
            if piece[F[k, 0]] != piece[i] and np.array(across) @ n[i] > 0.2:
                out[i] = piece[F[k, 0]]
                break
            at, far = np.array(hit) + n[i] * 0.0002, far - d - 0.0002
    return out, tree


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("moves", nargs="+")
    p.add_argument("--only", default="", help="clips whose names begin so")
    p.add_argument("--steps", type=int, default=6)
    a = p.parse_args()
    v, n, W, F, names = load(a.model)
    B = bindings(a.model)
    _, spot = np.unique(np.round(v * 2000).astype(int), axis=0, return_inverse=True)
    spot, many = spot.ravel(), spot.max() + 1
    e = spot[np.concatenate([F[:, :2], F[:, 1:]])]
    piece = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (many, many)), directed=False)[1][spot]
    everywhere, piece = with_middles(v, F), np.concatenate([piece, piece[F[:, 0]]])
    cover, _ = covers(everywhere, with_middles(n, F), F, piece, range(len(everywhere)))
    under = np.nonzero(cover >= 0)[0]
    print(f"{len(under)} of {len(everywhere)} points are covered")
    for path in a.moves:
        g, blob = read(path)
        for c in g["animations"]:
            if a.only and not c["name"].startswith(tuple(a.only.split(","))):
                continue
            long = max(k[q][0][-1] for k in gltf.clip(g, blob, c["name"])[0].values() for q in k)
            clips = [c["name"]] if c["name"].split("-")[0] in ("idle", "picked", "stand", "walk", "jog", "run", "sprint") else ["stand", c["name"]]
            found = {}
            for t in np.linspace(0, long, a.steps):
                at = with_helpers(places(path, clips, t), a.model)
                M = np.stack([at[b] @ B[b] for b in names])
                T = np.einsum("nb,bij->nij", W, M)
                u = np.einsum("nij,nj->ni", T[:, :3, :3], v) + T[:, :3, 3]
                m = np.einsum("nij,nj->ni", T[:, :3, :3], n)
                u, m = with_middles(u, F), with_middles(m, F)
                m /= np.linalg.norm(m, axis=1, keepdims=True)
                now, tree = covers(u, m, F, piece, under)
                for i in under[now[under] < 0]:
                    at_, far = u[i] - m[i] * 0.0002, 0.012
                    while far > 0:
                        hit, across, k, d = tree.ray_cast(at_.tolist(), (-m[i]).tolist(), far)
                        if hit is None:
                            break
                        if piece[F[k, 0]] == cover[i]:
                            if found.get(i, (0,))[0] < 0.012 - far + d:
                                found[i] = 0.012 - far + d, t
                            break
                        at_, far = np.array(hit) - m[i] * 0.0002, far - d - 0.0002
            if found:
                i, (deep, when) = np.array(list(found)), np.array(list(found.values())).T
                pairs, which = np.unique(np.stack([piece[i], cover[i]], 1), axis=0, return_inverse=True)
                spots = [f"{np.sum(which == k)} at {' '.join(f'{x:.2f}' for x in everywhere[i[which == k]].mean(0))} ({1000 * deep[which == k].max():.0f} mm, {when[which == k][np.argmax(deep[which == k])]:.2f} s)" for k in range(len(pairs))]
                print(f"{c['name']:26} {len(i):4}: " + ", ".join(sorted(spots, key=lambda q: -int(q.split()[0]))[:6]))

main()
