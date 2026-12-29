"""Finds surfaces that lie in the very same place, which tear one another apart in the game: python3 doubles.py MAP.glb

Two faces in one plane that look the same way both want the same pixels, and each wins some of them. The previews don't
show it. Each line of the answer is how large they are together, both materials, which way they face, and a place.
"""
import json
import struct
import sys
from collections import defaultdict

import numpy as np

KINDS, WIDE = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}, dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4)
SAME = .0008  # Closer than this many metres is the same plane.


def triangles(path):
    raw = open(path, "rb").read()
    n = struct.unpack_from("<I", raw, 12)[0]
    doc, body = json.loads(raw[20:20 + n]), raw[28 + n:]

    def numbers(i):
        a = doc["accessors"][i]
        v, t, c = doc["bufferViews"][a["bufferView"]], np.dtype(KINDS[a["componentType"]]), WIDE[a["type"]]
        step = v.get("byteStride") or c * t.itemsize
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        rows = np.arange(a["count"])[:, None] * step + np.arange(c * t.itemsize)
        return np.frombuffer(body, "u1", (a["count"] - 1) * step + c * t.itemsize, start)[rows].copy().view(t).reshape(-1, c)
    shapes, looks = [], []
    for node in doc["nodes"]:
        if "mesh" not in node or "rotation" in node or "scale" in node or "far" in node.get("name", "").split():
            continue
        for p in doc["meshes"][node["mesh"]]["primitives"]:
            if "material" in p:
                t = (numbers(p["attributes"]["POSITION"]).astype("f8") + node.get("translation", (0, 0, 0)))[numbers(p["indices"]).ravel().astype(int)].reshape(-1, 3, 3)
                shapes.append(t)
                looks += [doc["materials"][p["material"]]["name"]] * len(t)
    return np.concatenate(shapes), np.array(looks)


def doubles(path):
    t, looks = triangles(path)
    c = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    size = np.linalg.norm(c, axis=1)
    facing, size = c / np.maximum(size[:, None], 1e-12), size / 2
    found = defaultdict(list)
    for axis in range(3):
        flat = [i for i in range(3) if i != axis]
        for sign in (-1, 1):
            some = np.where((facing[:, axis] * sign > .9999) & (size > .002))[0]
            plane = np.round(t[some][:, :, axis].mean(1) / SAME).astype(int)
            for one in np.unique(plane):
                m = some[plane == one]
                q = t[m][:, :, flat]
                spots = q.mean(1) + (q[:, 0] - q.mean(1)) * .13  # A point in each triangle, to be looked for in all the others.
                for s in range(0, len(m), 400):
                    x = spots[s:s + 400, None]
                    side = [(b[..., 0] - a[..., 0]) * (x[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (x[..., 0] - a[..., 0])
                            for a, b in ((q[None, :, i], q[None, :, (i + 1) % 3]) for i in range(3))]
                    within = np.all([v > 1e-6 for v in side], 0) | np.all([v < -1e-6 for v in side], 0)
                    for i, j in zip(*np.where(within)):
                        if i + s != j:
                            pair = tuple(sorted((str(looks[m[i + s]]), str(looks[m[j]]))))
                            found[pair, "-+"[sign > 0] + "xyz"[axis]].append((min(size[m[i + s]], size[m[j]]), t[m[i + s]].mean(0)))
    return sorted(((sum(a for a, _ in v), *k, max(v, key=lambda e: e[0])[1]) for k, v in found.items()), key=lambda e: -e[0])


if __name__ == "__main__":
    for area, pair, way, at in doubles(sys.argv[1]):
        print(f"{area:7.2f} m2  {way}  {pair[0]} and {pair[1]}, such as at {', '.join(f'{v:.2f}' for v in at)}")
