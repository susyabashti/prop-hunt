"""Does the exported Hunter keep the game's rules? python tools/check.py build/characters/marshal.glb"""
import json, struct, sys
import numpy as np
b = open(sys.argv[1], "rb").read()
n = struct.unpack("<I", b[12:16])[0]
g = json.loads(b[20:20 + n]); bin_ = b[28 + n:]
T = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}; K = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)
def get(i):
    a = g["accessors"][i]; v = g["bufferViews"][a["bufferView"]]; o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    return np.frombuffer(bin_, T[a["componentType"]], a["count"] * K[a["type"]], o).reshape(a["count"], -1)
tri = 0; lo, hi = np.full(3, 9.), np.full(3, -9.)
for m in g["meshes"]:
    for p in m["primitives"]:
        t = g["accessors"][p["indices"]]["count"] // 3; tri += t
        x = get(p["attributes"]["POSITION"]); lo, hi = np.minimum(lo, x.min(0)), np.maximum(hi, x.max(0))
        nr = np.linalg.norm(get(p["attributes"]["NORMAL"]), axis=1)
        w = get(p["attributes"]["WEIGHTS_0"]) if "WEIGHTS_0" in p["attributes"] else None
        print(f"  {m['name']:16s} {g['materials'][p['material']]['name']:16s} {t:6d} triangles {len(x):6d} points, morphs {len(p.get('targets', []))}, unit normals {abs(nr - 1).max() < .02}, weights sum 1 {w is not None and abs((w / (255 if w.dtype == np.uint8 else 65535 if w.dtype == np.uint16 else 1)).sum(1) - 1).max() < .02}, extra weight sets {'WEIGHTS_1' in p['attributes']}")
print("triangles", tri, "of 40000", "OK" if tri <= 40000 else "TOO MANY")
print("size", (hi - lo).round(3), "lowest", lo.round(4), "bones", len(g["skins"][0]["joints"]), "skins", len(g["skins"]))
for i in g["images"]: print("  image", i["name"], i["mimeType"], round(g["bufferViews"][i["bufferView"]]["byteLength"] / 1e6, 2), "MB")
for m in g["materials"]: print("  material", m["name"], m.get("alphaMode"), "two-sided" if m.get("doubleSided") else "", "occlusion" if "occlusionTexture" in m else "", list(m.get("extensions", {})))
for a in g.get("animations", []):
    print("  clip", a["name"], len(a["channels"]), "channels")
    for c in a["channels"]:
        if c["target"]["path"] == "weights":
            s = a["samplers"][c["sampler"]]; nd = g["nodes"][c["target"]["node"]]; names = g["meshes"][nd["mesh"]]["extras"]["targetNames"]
            v = get(s["output"]).reshape(-1, len(names)); print("    ", nd["name"], {k: [round(float(q), 2) for q in (v[:, i].min(), v[:, i].max())] for i, k in enumerate(names)})
print("resting weights", [m.get("weights") for m in g["meshes"] if m.get("weights")])
