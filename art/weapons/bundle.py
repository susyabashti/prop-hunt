"""One self-contained first-person file per weapon: python bundle.py [weapon ...]

Joins the weapon, a pair of gloves with sleeves, and the clips into
build/first-person/<weapon>.glb, for testing playback or opening in a viewer:

  weapon                 animated: carries everything in view space, the eye at the origin
    <weapon parts>       magazine, bolt, trigger ... animated
    socket-*             empties
    left, right          skinned glove and sleeve, joints named left-wrist, left-forearm ...

The scene's extras hold fov, the angle from top to bottom that the hold was made for, in degrees.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build/first-person")


def read(path):
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    return json.loads(raw[20:20 + n]), raw[28 + n:]


def join(weapon, hands, clips):
    docs = [read(p) for p in (weapon, hands, clips)]
    out = {"asset": {"version": "2.0", "generator": "prop-hunt weapon kit"}, "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
           "scene": 0, "nodes": [], "meshes": [], "materials": [], "accessors": [], "bufferViews": [], "skins": [], "animations": []}
    body, roots, base = b"", [], []
    for doc, data in docs:
        off = {k: len(out[k]) for k in ("nodes", "meshes", "materials", "accessors", "bufferViews", "skins")}
        base.append(off["nodes"])
        for v in doc["bufferViews"]:
            out["bufferViews"].append({**v, "byteOffset": v.get("byteOffset", 0) + len(body)})
        body += data
        for a in doc["accessors"]:
            out["accessors"].append({**a, "bufferView": a["bufferView"] + off["bufferViews"]})
        out["materials"] += doc.get("materials", [])
        for m in doc.get("meshes", []):
            out["meshes"].append({"name": m["name"], "primitives": [
                {"attributes": {k: i + off["accessors"] for k, i in p["attributes"].items()}, "indices": p["indices"] + off["accessors"], "material": p["material"] + off["materials"]} for p in m["primitives"]]})
        for s in doc.get("skins", []):
            out["skins"].append({**s, "joints": [j + off["nodes"] for j in s["joints"]], "inverseBindMatrices": s["inverseBindMatrices"] + off["accessors"]})
        if doc is docs[2][0]:
            continue
        for n in doc["nodes"]:
            n = {**n, **({"children": [c + off["nodes"] for c in n["children"]]} if "children" in n else {})}
            for k, t in (("mesh", "meshes"), ("skin", "skins")):
                if k in n:
                    n[k] += off[t]
            out["nodes"].append(n)
        roots += [r + off["nodes"] for r in doc["scenes"][0]["nodes"]]
    clip = docs[2][0]
    hub = next(n for n in clip["nodes"] if n["name"] == "weapon")
    out["nodes"].append({"name": "weapon", "translation": hub["translation"], "rotation": hub["rotation"], "children": roots})
    out["scenes"] = [{"nodes": [len(out["nodes"]) - 1], "extras": clip["scenes"][0]["extras"]}]
    where = {n["name"]: i for i, n in enumerate(out["nodes"])}
    acc = len(out["accessors"]) - len(clip["accessors"])
    for a in clip["animations"]:
        chans = [{"sampler": c["sampler"], "target": {**c["target"], "node": where[clip["nodes"][c["target"]["node"]]["name"]]}} for c in a["channels"]]
        out["animations"].append({**a, "channels": chans, "samplers": [{**s, "input": s["input"] + acc, "output": s["output"] + acc} for s in a["samplers"]]})
    out["buffers"] = [{"byteLength": len(body)}]
    js = json.dumps(out, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    return struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(body)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(body), 0x004E4942) + body


def main():
    os.makedirs(OUT, exist_ok=True)
    clips = os.path.join(HERE, "build/clips")
    for name in sys.argv[1:] or [f[:-4] for f in sorted(os.listdir(clips)) if f.endswith(".glb")]:
        data = join(os.path.join(HERE, "build/models", name, name + ".glb"), os.path.join(HERE, "build/hands/field.glb"), os.path.join(clips, name + ".glb"))
        with open(os.path.join(OUT, name + ".glb"), "wb") as fh:
            fh.write(data)
        print(name, len(data) // 1024, "KB")


if __name__ == "__main__":
    main()
