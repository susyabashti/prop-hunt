"""Which pieces are inside out? python tools/facing.py marshal

Compares how open the air is in front of and behind every face."""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import where

who = sys.argv[1]
bpy.ops.wm.open_mainfile(filepath=where.out(who + ".blend"))
bpy.data.objects[who].data.pose_position = "REST"
rng = np.random.default_rng(1)
D = rng.normal(size=(24, 3))
D /= np.linalg.norm(D, axis=1, keepdims=True)
V, F = [], []
obs = [o for o in bpy.data.objects if o.type == "MESH" and "hair" not in o.name]
for o in obs:
    k = len(V)
    V += [o.matrix_world @ v.co for v in o.data.vertices]
    F += [[i + k for i in p.vertices] for p in o.data.polygons]
tree = BVHTree.FromPolygons(V, F)


def air(c, n):
    d = D * np.where(D @ n < 0, -1, 1)[:, None]
    p = Vector(c + n * 0.0015)
    return np.mean([tree.ray_cast(p, Vector(q), 0.3)[0] is None for q in d])


for o in obs:
    me = o.data
    x = np.array([o.matrix_world @ v.co for v in me.vertices])
    key = {}
    lab = np.array([key.setdefault(tuple(np.round(p, 5)), len(key)) for p in x])  # points split at texture seams count as one
    up = list(range(len(key)))

    def find(a):
        while up[a] != a:
            up[a] = up[up[a]]
            a = up[a]
        return a
    for p in me.polygons:
        r = find(lab[p.vertices[0]])
        for i in p.vertices[1:]:
            up[find(lab[i])] = r
    comp = np.array([find(lab[p.vertices[0]]) for p in me.polygons])
    for c in np.unique(comp):
        ids = np.where(comp == c)[0]
        pick = rng.choice(ids, min(60, len(ids)), replace=False)
        f = [air(np.array(o.matrix_world @ me.polygons[i].center), np.array(me.polygons[i].normal)) for i in pick]
        b = [air(np.array(o.matrix_world @ me.polygons[i].center), -np.array(me.polygons[i].normal)) for i in pick]
        ctr = x[[v for i in ids[:400] for v in me.polygons[i].vertices]].mean(0).round(2)
        if np.mean(b) > np.mean(f) + 0.03 or len(ids) > 300:
            print("PIECE", o.name, len(ids), ctr, "front %.2f back %.2f" % (np.mean(f), np.mean(b)), "INSIDE OUT" if np.mean(b) > np.mean(f) + 0.03 else "", "worst share %.2f" % np.mean(np.array(b) > np.array(f) + 0.2))
