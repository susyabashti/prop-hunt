"""Read and write GLB files, as far as skeletons and movement need it."""
import json
import struct

import numpy as np

KINDS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)


def read(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n]), b[28 + n:]


def numbers(g, blob, i):
    a = g["accessors"][i]
    v = g["bufferViews"][a["bufferView"]]
    w = WIDTH[a["type"]]
    return np.frombuffer(blob, KINDS[a["componentType"]], a["count"] * w, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, w)


def clip(g, blob, name):
    """Node name -> (times, turns or None, places or None) of one animation, sampled where its keys are."""
    a = next(q for q in g["animations"] if q["name"] == name)
    out = {}
    for c in a["channels"]:
        s, path = a["samplers"][c["sampler"]], c["target"]["path"]
        if path not in ("rotation", "translation"):
            continue
        out.setdefault(g["nodes"][c["target"]["node"]]["name"], {})[path] = (numbers(g, blob, s["input"])[:, 0], numbers(g, blob, s["output"]))
    return out, a.get("extras", {})


class Writer:
    """Collects nodes and clips and writes them as one GLB."""

    def __init__(self, nodes, roots, name):
        self.g = dict(asset=dict(version="2.0", generator="prop-hunt moves"), scene=0, scenes=[dict(name=name, nodes=roots)], nodes=nodes,
                      animations=[], accessors=[], bufferViews=[], buffers=[])
        self.blob, self.seen = bytearray(), {}

    def put(self, a, kind):
        a = np.ascontiguousarray(a, np.float32)
        key = (kind, a.tobytes())
        if key not in self.seen:
            self.g["bufferViews"].append(dict(buffer=0, byteOffset=len(self.blob), byteLength=a.nbytes))
            acc = dict(bufferView=len(self.g["bufferViews"]) - 1, componentType=5126, count=len(a), type=kind)
            if kind == "SCALAR":
                acc["min"], acc["max"] = [float(a.min())], [float(a.max())]
            self.g["accessors"].append(acc)
            self.blob += key[1]
            self.seen[key] = len(self.g["accessors"]) - 1
        return self.seen[key]

    def clip(self, name, tracks, extras):
        """tracks: (node, "rotation" or "translation") -> (times, values)."""
        a = dict(name=name, channels=[], samplers=[], extras=extras)
        for (node, path), (t, v) in tracks.items():
            a["samplers"].append(dict(input=self.put(t, "SCALAR"), output=self.put(v, "VEC4" if path == "rotation" else "VEC3"), interpolation="LINEAR"))
            a["channels"].append(dict(sampler=len(a["samplers"]) - 1, target=dict(node=node, path=path)))
        self.g["animations"].append(a)

    def save(self, path):
        self.g["buffers"] = [dict(byteLength=len(self.blob))]
        j = json.dumps(self.g, separators=(",", ":")).encode()
        j += b" " * (-len(j) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(self.blob)) + struct.pack("<I4s", len(j), b"JSON") + j)
            f.write(struct.pack("<I4s", len(self.blob), b"BIN\0") + self.blob)
