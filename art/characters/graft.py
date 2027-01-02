"""Put the hair of one model file into another that has the same bones."""
import json
import struct

import numpy as np

KINDS = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class File:
    def __init__(self, path):
        b = open(path, "rb").read()
        n = struct.unpack("<I", b[12:16])[0]
        self.g, blob = json.loads(b[20:20 + n]), b[28 + n:]
        self.views = [bytes(blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]) for v in self.g["bufferViews"]]

    def numbers(self, i):
        a = self.g["accessors"][i]
        t, w = np.dtype(KINDS[a["componentType"]]), WIDE[a["type"]]
        read = lambda q, count, t, w: np.ndarray((count, w), t, self.views[q["bufferView"]], q.get("byteOffset", 0), (self.g["bufferViews"][q["bufferView"]].get("byteStride", t.itemsize * w), t.itemsize))
        x = read(a, a["count"], t, w).copy() if "bufferView" in a else np.zeros((a["count"], w), t)
        if "sparse" in a:  # only the numbers that are not zero are kept
            s = a["sparse"]
            x[read(s["indices"], s["count"], np.dtype(KINDS[s["indices"]["componentType"]]), 1)[:, 0]] = read(s["values"], s["count"], t, w)
        return x

    def write(self, path):
        """Without whatever nothing uses any more."""
        g = self.g
        users = [q for q in (*g["accessors"], *g["images"], *(a["sparse"][k] for a in g["accessors"] if "sparse" in a for k in ("indices", "values"))) if "bufferView" in q]
        used = {q["bufferView"] for q in users}
        at, out = {}, bytearray()
        for i in sorted(used):
            at[i] = len(at)
            g["bufferViews"][i].update(buffer=0, byteOffset=len(out), byteLength=len(self.views[i]))
            out += self.views[i] + bytes(-len(self.views[i]) % 4)
        g["bufferViews"] = [g["bufferViews"][i] for i in sorted(used)]
        for q in users:
            q["bufferView"] = at[q["bufferView"]]
        g["buffers"] = [dict(byteLength=len(out))]
        j = json.dumps(g, separators=(",", ":")).encode()
        j += b" " * (-len(j) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(out)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(out), b"BIN\0") + out)


def hair(path, source):
    a, b = File(path), File(source)
    find = lambda f, what: next(q for q in f.g[what] if q["name"].endswith("-hair"))
    old, new = find(a, "meshes"), find(b, "meshes")
    sa, sb = a.g["skins"][0], b.g["skins"][0]
    bones = [a.g["nodes"][i]["name"] for i in sa["joints"]]
    there = [b.g["nodes"][i]["name"] for i in sb["joints"]]
    p, q = old["primitives"][0], new["primitives"][0]
    # every bone the hair hangs on must rest in the same place in both
    J, W = b.numbers(q["attributes"]["JOINTS_0"]), b.numbers(q["attributes"]["WEIGHTS_0"])
    A, B = a.numbers(sa["inverseBindMatrices"]), b.numbers(sb["inverseBindMatrices"])
    to = np.zeros(len(there), J.dtype)
    for i in np.unique(J[W > 0]):
        to[i] = bones.index(there[i])
        off = np.abs(A[to[i]] - B[i]).max()
        assert off < 1e-3, f"the bone {there[i]} rests elsewhere in {path}, by {off:.4f}"
    extra = old.get("extras", {}).get("targetNames"), new.get("extras", {}).get("targetNames")
    assert extra[0] == extra[1], "other expressions"

    def bring(i, data=None):
        c = b.g["accessors"][i]
        x = b.numbers(i) if data is None else data
        if "bufferView" not in c and "sparse" not in c:  # nothing but zeros
            a.g["accessors"].append(dict(c))
            return len(a.g["accessors"]) - 1
        a.g["bufferViews"].append({})
        a.views.append(x.tobytes())
        a.g["accessors"].append({**{k: v for k, v in c.items() if k not in ("byteOffset", "sparse")}, "bufferView": len(a.views) - 1})
        return len(a.g["accessors"]) - 1
    p["attributes"] = {k: bring(i, np.ascontiguousarray(to[J]) if k == "JOINTS_0" else None) for k, i in q["attributes"].items()}
    p["indices"] = bring(q["indices"])
    p["targets"] = [{k: bring(i) for k, i in t.items()} for t in q["targets"]]

    # its material with the pictures
    place = next(i for i, m in enumerate(a.g["materials"]) if m["name"].endswith("-hair"))
    was, m = a.g["materials"][place], find(b, "materials")

    def picture(use):
        im = b.g["images"][b.g["textures"][use["index"]]["source"]]
        v = b.g["bufferViews"][im["bufferView"]]
        a.g["bufferViews"].append({k: x for k, x in v.items() if k not in ("byteOffset", "byteLength", "buffer")})
        a.views.append(b.views[im["bufferView"]])
        here = next((i for i, q in enumerate(a.g["images"]) if q["name"] == im["name"]), None)
        if here is None:
            here = len(a.g["images"])
            a.g["images"].append({})
            a.g["textures"].append(dict(source=here, sampler=a.g["textures"][was["pbrMetallicRoughness"]["baseColorTexture"]["index"]].get("sampler", 0)))
        a.g["images"][here] = {**im, "bufferView": len(a.views) - 1}
        use["index"] = next(i for i, t in enumerate(a.g["textures"]) if t["source"] == here)
    picture(m["pbrMetallicRoughness"]["baseColorTexture"])
    if "normalTexture" in m:
        picture(m["normalTexture"])
    a.g["materials"][place] = m

    # numbers nobody uses any more leave the file
    used = {sa["inverseBindMatrices"]}
    lists = [(d, k) for x in a.g["meshes"] for r in x["primitives"] for d in (r["attributes"], *r.get("targets", [])) for k in d] + [(r, "indices") for x in a.g["meshes"] for r in x["primitives"]]
    lists += [(s, "inverseBindMatrices") for s in a.g["skins"]] + [(s, k) for c in a.g.get("animations", []) for s in c["samplers"] for k in ("input", "output")]
    used = sorted({d[k] for d, k in lists})
    at = {i: n for n, i in enumerate(used)}
    for d, k in lists:
        d[k] = at[d[k]]
    a.g["accessors"] = [a.g["accessors"][i] for i in used]
    a.write(path)
