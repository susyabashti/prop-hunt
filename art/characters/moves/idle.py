"""Give a finished model the way that Hunter stands, with blinks, in place of the clips it has: python moves/idle.py <model.glb>"""
import json
import struct
import os
import sys

import numpy as np

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gltf
import stand
from body import Body

LID = ((-0.09, 0), (0, 1), (0.04, 1), (0.20, 0))  # Down fast, up slowly.


def without_clips(g, blob):
    """The model with its clips gone, and with them every number that only they used."""
    g.pop("animations", None)
    used = {}
    keep = lambda i: used.setdefault(i, len(used))
    for m in g["meshes"]:
        for p in m["primitives"]:
            p["indices"] = keep(p["indices"])
            for part in (p["attributes"], *p.get("targets", [])):
                for k in part:
                    part[k] = keep(part[k])
    for s in g["skins"]:
        s["inverseBindMatrices"] = keep(s["inverseBindMatrices"])
    g["accessors"] = [g["accessors"][i] for i in used]
    views, out = {}, bytearray()

    def view(i):
        if i not in views:
            v = g["bufferViews"][i]
            out.extend(b"\0" * (-len(out) % 4))
            at, start = v.get("byteOffset", 0), len(out)
            out.extend(blob[at:at + v["byteLength"]])
            views[i] = (len(views), {**v, "byteOffset": start})
        return views[i][0]

    for a in g["accessors"]:
        for part in (a, *(a.get("sparse", {}).get(k) for k in ("indices", "values"))):
            if part and "bufferView" in part:
                part["bufferView"] = view(part["bufferView"])
    for im in g.get("images", []):
        im["bufferView"] = view(im["bufferView"])
    g["bufferViews"] = [v for _, v in views.values()]
    out.extend(b"\0" * (-len(out) % 4))
    return out


def main(path):
    b = Body(path)
    g, blob = gltf.read(path)
    who = g["nodes"][g["scenes"][0]["nodes"][0]]["name"]
    node = {n["name"]: i for i, n in enumerate(g["nodes"])}
    w = gltf.Writer.__new__(gltf.Writer)
    w.g, w.seen = g, {}
    w.blob = without_clips(g, blob)
    g["animations"] = []
    poses, info = stand.idle(b, who)
    bones = [n for n in (g["nodes"][i]["name"] for i in g["skins"][0]["joints"]) if n in b.P0 and n != who]
    w.clip("idle", {(node[n], p): v for (n, p), v in b.tracks(poses, bones, info["length"], True).items()}, info)
    # The events say when they blink. Two looks close together share one blink.
    blinks = []
    for e in info.pop("events"):
        if not blinks or e["time"] - blinks[-1] > 0.35:
            blinks.append(e["time"])
    # Every expression is written, resting at 0, so nothing is left hanging.
    keys = [(0.0, 0.0), *((t + dt, v) for t in blinks for dt, v in LID), (info["length"], 0.0)]
    a = g["animations"][0]
    for i, n in enumerate(g["nodes"]):
        names = g["meshes"][n["mesh"]].get("extras", {}).get("targetNames") if "mesh" in n else None
        if names:
            v = np.zeros((len(keys), len(names)))
            v[:, names.index("blink")] = [k for _, k in keys]
            a["samplers"].append(dict(input=w.put([t for t, _ in keys], "SCALAR"), output=w.put(v.ravel(), "SCALAR"), interpolation="LINEAR"))
            a["channels"].append(dict(sampler=len(a["samplers"]) - 1, target=dict(node=i, path="weights")))
    w.save(path)
    print(who, "stands for", info["length"], "seconds,", len(a["channels"]), "channels,", round((28 + len(w.blob) + len(json.dumps(g))) / 1e6, 1), "MB")


if __name__ == "__main__":
    main(sys.argv[1])
