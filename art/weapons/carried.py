"""The weapons as other players see them carried: light shapes, of which only two parts move.

light(name) keeps the axes, sockets and texture layout of the full weapon, so both wear the same paint.
Triangles nobody can see from outside go first. The rest are merged where that changes the shape least.

`feed` is what a reload takes out and puts in, and `action` is what moves back and forth. The clips of the Hunters
move both (art/characters/moves), as the clips in first person do.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from bundle import BUILD, read
from gltf import Glb

MOST = 5000  # triangles
MOVING = {
    "mp5": dict(feed=("magazine", "rounds"), action=("charge",)),
    "m4a1-s": dict(feed=("magazine", "rounds"), action=("bolt",)),
    "radian-model-1": dict(feed=("magazine", "rounds"), action=("bolt",)),
    "ak-47": dict(feed=("magazine", "rounds"), action=("bolt",)),
    "remington-870": dict(feed=("shell",), action=("pump",)),
    "desert-eagle": dict(feed=("magazine", "rounds"), action=("slide",)),
    "glock-18": dict(feed=("magazine", "rounds"), action=("slide",)),
}
TYPES = {5126: np.float32, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def numbers(doc, data, index):
    """An accessor as an array, with fractions back at 0 to 1."""
    a = doc["accessors"][index]
    view, kind, n = doc["bufferViews"][a["bufferView"]], np.dtype(TYPES[a["componentType"]]), WIDTH[a["type"]]
    start, step = view.get("byteOffset", 0) + a.get("byteOffset", 0), view.get("byteStride", kind.itemsize * n)
    rows = np.lib.stride_tricks.as_strided(np.frombuffer(data, np.uint8)[start:], (a["count"], step))[:, :kind.itemsize * n]
    out = np.ascontiguousarray(rows).view(kind)
    return out / np.iinfo(kind).max if a.get("normalized") else out


def whole(doc, data, wanted):
    """The wanted parts as one shape: positions, texture places and triangles."""
    P, U, F = [], [], []
    for n in doc["nodes"]:
        for p in doc["meshes"][n["mesh"]]["primitives"] if "mesh" in n and wanted(n["name"]) else ():
            F.append(numbers(doc, data, p["indices"]).reshape(-1, 3).astype(np.int64) + sum(map(len, P)))
            P.append(numbers(doc, data, p["attributes"]["POSITION"]))
            U.append(numbers(doc, data, p["attributes"]["TEXCOORD_0"]))
    return np.concatenate(P), np.concatenate(U), np.concatenate(F)


def seen(p, f, directions=48, apart=.004):
    """Which triangles can be seen from far away: any place on them, from at least one direction."""
    tree = BVHTree.FromPolygons(p.tolist(), f.tolist())
    a, b, c = (p[f[:, k]] for k in range(3))
    n = np.cross(b - a, c - a)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-20
    k = np.arange(directions) + .5
    up, turn = 1 - 2 * k / directions, k * math.pi * (3 - math.sqrt(5))
    ways = np.stack([np.sqrt(1 - up * up) * np.cos(turn), up, np.sqrt(1 - up * up) * np.sin(turn)], 1)
    longest = np.max([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)], 0)

    def visible(i):
        steps = int(np.clip(np.ceil(longest[i] / apart), 2, 12))
        near = [Vector(way) for way in ways[ways @ n[i] > .02]]
        for u in range(steps):
            for v in range(steps - u):
                s, t = (u + 1 / 3) / steps, (v + 1 / 3) / steps
                place = Vector(a[i] + (b[i] - a[i]) * s + (c[i] - a[i]) * t + n[i] * 2e-5)
                if any(tree.ray_cast(place, way)[0] is None for way in near):
                    return True
        return False

    return np.array([visible(i) for i in range(len(f))])


def lighter(name, p, uv, f, ratio):
    """The same shape with fewer triangles, ready for the file."""
    place, at = np.unique(np.round(p, 6), axis=0, return_inverse=True)  # corners that share a place become one
    at = at.reshape(-1)[f]
    real = (at[:, 0] != at[:, 1]) & (at[:, 1] != at[:, 2]) & (at[:, 2] != at[:, 0])
    f, at = f[real], at[real]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata((place * 1000).tolist(), [], at.tolist())
    mesh.uv_layers.new(name="uv").data.foreach_set("uv", uv[f].reshape(-1))
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    less = ob.modifiers.new("less", "DECIMATE")
    less.ratio = ratio
    less.use_collapse_triangulate = True
    done = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    done.set_sharp_from_angle(angle=math.radians(38))
    count = len(done.loops)
    co, corner, normal, uv2 = np.empty(len(done.vertices) * 3), np.empty(count, int), np.empty(count * 3), np.empty(count * 2)
    done.vertices.foreach_get("co", co)
    done.loops.foreach_get("vertex_index", corner)
    done.corner_normals.foreach_get("vector", normal)
    done.uv_layers["uv"].data.foreach_get("uv", uv2)
    rows = np.concatenate([co.reshape(-1, 3)[corner] / 1000, normal.reshape(-1, 3), uv2.reshape(-1, 2)], 1)
    v, tri = np.unique(np.round(rows, 5), axis=0, return_inverse=True)
    bpy.data.objects.remove(ob)
    return v[:, :3], v[:, 3:6], v[:, 6:] * [1, -1] + [0, 1], tri.reshape(-1, 3)


def light(name, path, source=None):
    """Writes the light version of a weapon and returns its triangles. source: the full one, if not the one just built."""
    doc, data = read(source or os.path.join(BUILD, "models", name, name + ".glb"))
    moving = MOVING.get(name, {})
    apart = {part for parts in moving.values() for part in parts}
    shapes = {name: whole(doc, data, lambda n: n not in apart)}
    for part, names in moving.items():
        shapes[part] = whole(doc, data, lambda n: n in names)
    for part, (p, uv, f) in shapes.items():
        shapes[part] = p, uv, f[seen(p, f)]  # each by itself, because the others may be out of the way
    ratio = min(1, 0.99 * MOST / sum(len(f) for _, _, f in shapes.values()))
    glb, nodes, count = Glb(), [], 0
    for part, (p, uv, f) in shapes.items():
        shape = lighter(part, p, uv, f, ratio)
        nodes.append(glb.node(part, mesh=glb.mesh(part, *shape)))
        count += len(shape[3])
    clips = os.path.join(BUILD, "clips", name + ".glb")  # A clip that brings a second magazine says so there.
    if os.path.exists(clips) and any(n["name"] == "spare" for n in read(clips)[0]["nodes"]):  # Two magazines at once, in a fast reload.
        nodes.append(glb.node("spare", mesh=glb.nodes[nodes[list(shapes).index("feed")]]["mesh"]))
    nodes += [glb.node(n["name"], translation=n["translation"]) for n in doc["nodes"] if n["name"].startswith("socket-")]
    glb.save(path, [glb.node("weapon", children=nodes)])
    return count
