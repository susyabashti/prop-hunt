"""One self-contained first-person file per weapon: python bundle.py [--hunter marshal] [--gloves work] [weapon ...]

Joins the weapon, a pair of gloves, a Hunter's arms and the clips into
build/first-person/<weapon>.glb, for testing playback or opening in a viewer:

  weapon                 animated: carries everything in view space, the eye at the origin
    <weapon parts>       magazine, bolt, trigger ... animated
    socket-*             empties
    left, right          bones named left-wrist, left-forearm ..., and on them:
      left-glove         the glove
      left-arm           the forearm and sleeve, with finished textures

The scene's extras hold fov, the angle from top to bottom that the hold was made for, in degrees.
"""
import argparse
import json
import os
import struct

from hands.arm import HUNTERS

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
OWN_GLOVES = {"nonna": "rubber"}  # every other Hunter wears the leather work gloves
KINDS = ("nodes", "meshes", "materials", "accessors", "bufferViews", "skins", "images", "textures", "samplers", "animations")


def read(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    n = struct.unpack("<I", raw[12:16])[0]
    return json.loads(raw[20:20 + n]), raw[28 + n:]


def write(path, doc, body):
    doc = {**doc, "buffers": [{"byteLength": len(body)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(body)))
        fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        fh.write(struct.pack("<II", len(body), 0x004E4942) + body)


def skeleton(path):
    """The nodes of a file that carry no shape, and nothing else."""
    src, _ = read(path)
    kept = [i for i, n in enumerate(src["nodes"]) if "mesh" not in n]
    nodes = [{**src["nodes"][i], "children": [kept.index(c) for c in src["nodes"][i].get("children", ()) if c in kept]} for i in kept]
    return {"nodes": nodes, "scenes": [{"nodes": [kept.index(r) for r in src["scenes"][0]["nodes"]]}], "accessors": [], "bufferViews": []}


class Bundle:
    def __init__(self):
        self.doc, self.body = {k: [] for k in KINDS}, b""

    def named(self, name):
        return [n["name"] for n in self.doc["nodes"]].index(name)

    def add(self, path, bones=(), shapes=True):
        """Copy a file in. Nodes named in bones are taken from what is already here. Returns its roots.
        Without shapes, only the nodes that carry none are copied: the skeleton."""
        src, data = read(path) if shapes else (skeleton(path), b"")
        off = {k: len(self.doc[k]) for k in KINDS}

        def moved(item, **kinds):
            return {**item, **{k: item[k] + off[kind] for k, kind in kinds.items() if k in item}}

        def each(p, by):
            more = {"targets": [{k: i + by for k, i in t.items()} for t in p["targets"]]} if "targets" in p else {}
            return {"attributes": {k: i + by for k, i in p["attributes"].items()}, **more}

        def material(m):
            pbr = {k: moved(v, index="textures") if isinstance(v, dict) else v for k, v in m["pbrMetallicRoughness"].items()}
            return {**{k: moved(v, index="textures") if k.endswith("Texture") else v for k, v in m.items()}, "pbrMetallicRoughness": pbr}

        where, new = [], off["nodes"]
        for n in src["nodes"]:
            known = n["name"] in bones
            where.append(self.named(n["name"]) if known else new)
            new += not known
        for i, n in enumerate(src["nodes"]):
            children = [where[c] for c in n.get("children", ())]
            if where[i] < off["nodes"]:
                have = self.doc["nodes"][where[i]]
                have["children"] = have.get("children", []) + [c for c in children if c >= off["nodes"]]
            else:
                self.doc["nodes"].append({**moved(n, mesh="meshes", skin="skins"), **({"children": children} if children else {})})
        for v in src["bufferViews"]:
            self.doc["bufferViews"].append({**v, "byteOffset": v.get("byteOffset", 0) + len(self.body)})
        self.body += data
        self.doc["accessors"] += [moved(a, bufferView="bufferViews") for a in src["accessors"]]
        self.doc["images"] += [moved(a, bufferView="bufferViews") for a in src.get("images", ())]
        self.doc["textures"] += [moved(t, source="images", sampler="samplers") for t in src.get("textures", ())]
        self.doc["samplers"] += src.get("samplers", [])
        self.doc["materials"] += [material(m) for m in src.get("materials", ())]
        for m in src.get("meshes", ()):
            self.doc["meshes"].append({**m, "primitives": [
                {**moved(p, indices="accessors", material="materials"), **each(p, off["accessors"])} for p in m["primitives"]]})
        for s in src.get("skins", ()):
            self.doc["skins"].append({**moved(s, inverseBindMatrices="accessors"), "joints": [where[j] for j in s["joints"]]})
        for a in src.get("animations", ()):
            self.doc["animations"].append({**a, "samplers": [moved(s, input="accessors", output="accessors") for s in a["samplers"]],
                                           "channels": [{**c, "target": {**c["target"], "node": where[c["target"]["node"]]}} for c in a["channels"]]})
        return [where[r] for r in src["scenes"][0]["nodes"] if where[r] >= off["nodes"]]

    def triangles(self):
        return sum(self.doc["accessors"][p["indices"]]["count"] // 3 for m in self.doc["meshes"] for p in m["primitives"])

    def save(self, path, root, extras):
        write(path, {"asset": {"version": "2.0", "generator": "prop-hunt weapon kit"}, "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
                     "scene": 0, "scenes": [{"nodes": [root], "extras": extras}], **{k: v for k, v in self.doc.items() if v}}, self.body)


def animated(name, hands):
    """A weapon with its clips. hands(bundle) adds what holds it and returns the roots."""
    path = os.path.join(BUILD, "clips", name + ".glb")
    clip, _ = read(path)
    hub = next(n for n in clip["nodes"] if n["name"] == "weapon")
    b = Bundle()
    parts = b.add(os.path.join(BUILD, "models", name, name + ".glb")) + hands(b)
    # a new magazine that comes on show beside the old one is the same shape once more
    for spare, part in (("spare", "magazine"), ("spare-rounds", "rounds")):
        if any(n["name"] == spare for n in clip["nodes"]):
            like = b.named(part)
            b.doc["meshes"].append({**b.doc["meshes"][b.doc["nodes"][like]["mesh"]], "name": spare})
            b.doc["nodes"].append({**b.doc["nodes"][like], "name": spare, "mesh": len(b.doc["meshes"]) - 1})
            next(n for n in b.doc["nodes"] if like in n.get("children", ()))["children"].append(len(b.doc["nodes"]) - 1)
    if any(n["name"] == "head" for n in clip["nodes"]):  # the turn of the player's head in a clip, which has no shape
        b.doc["nodes"].append({"name": "head"})
        parts = [*parts, len(b.doc["nodes"]) - 1]
    b.doc["nodes"].append({"name": "weapon", "translation": hub["translation"], "rotation": hub["rotation"], "children": parts})
    b.add(path, bones=[n["name"] for n in clip["nodes"]])
    return b, clip["scenes"][0]["extras"]


def main():
    clips = os.path.join(BUILD, "clips")
    ask = argparse.ArgumentParser()
    ask.add_argument("weapons", nargs="*", default=[f[:-4] for f in sorted(os.listdir(clips)) if f.endswith(".glb")])
    ask.add_argument("--hunter", choices=HUNTERS, default="marshal")
    ask.add_argument("--gloves", help="work, rubber, field, driver or fingerless. Left out, the Hunter's own")
    ask = ask.parse_args()
    out = os.path.join(BUILD, "first-person")
    os.makedirs(out, exist_ok=True)

    def hands(b):
        roots = b.add(os.path.join(BUILD, "hands", (ask.gloves or OWN_GLOVES.get(ask.hunter, "work")) + ".glb"))
        with open(os.path.join(HERE, "../../content/weapons/looks.json")) as fh:
            breadth = next(h["breadth"] for h in json.load(fh)["hunters"] if h["id"] == ask.hunter)
        for m in b.doc["meshes"]:
            if "broad" in m.get("extras", {}).get("targetNames", ()):
                m["weights"] = [breadth]
        b.add(os.path.join(BUILD, "arms", ask.hunter + ".glb"), bones=[f"{s}{k}" for s in ("left", "right") for k in ("", "-wrist", "-forearm")])
        return roots

    for name in ask.weapons:
        b, extras = animated(name, hands)
        path = os.path.join(out, name + ".glb")
        b.save(path, b.named("weapon"), extras)
        print(f"{name}: {b.triangles():,} triangles, {os.path.getsize(path) // 1024:,} KB")


if __name__ == "__main__":
    main()
