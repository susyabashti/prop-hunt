"""Build game-ready weapons: python build.py [name ...]

For each weapon this writes into build/models/<name>/, or $WEAPONS_OUT/<name>/ to export:
  <name>.glb        metres, +Y up, barrel along +Z, origin at the centre of the base.
                    One node per moving part (magazine, bolt, slide, trigger...), sockets as
                    empty nodes, and a _ZONE vertex attribute that finishes read.
  <name>-masks.png  red: ambient occlusion, green: worn edges, blue: creases.
"""
import json
import os
import struct
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guns  # noqa: E402
import kit  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("WEAPONS_OUT", os.path.join(HERE, "build/models"))
MASK = 1024


def to_gltf(v):
    """Kit axes (x forward, y up, z right-hand side) to glTF (+Z forward, +Y up)."""
    return np.stack([-v[:, 2], v[:, 1], v[:, 0]], 1)


def write_glb(path, d, origin, sockets, title):
    pos = to_gltf(d["v"] - origin) * 0.001
    nor = to_gltf(d["n"])
    blobs, views, accs, nodes, meshes = [], [], [], [], []
    size = 0

    def push(arr, target, **acc):
        nonlocal size
        raw = arr.tobytes()
        stride = arr.strides[0] if arr.ndim == 2 else None
        views.append({"buffer": 0, "byteOffset": size, "byteLength": len(raw), "target": target,
                      **({"byteStride": stride} if stride and target == 34962 else {})})
        accs.append({"bufferView": len(views) - 1, "count": len(arr), **acc})
        raw += b"\0" * (-len(raw) % 4)
        blobs.append(raw)
        size += len(raw)
        return len(accs) - 1

    for gi, g in enumerate(d["groups"]):
        f = d["f"][d["group"][d["f"][:, 0]] == gi]
        u, inv = np.unique(f, return_inverse=True)
        inv = inv.reshape(-1).astype(np.uint32)
        p = pos[u].astype(np.float32)
        n4 = np.zeros((len(u), 4), np.int16)
        n4[:, :3] = np.round(np.clip(nor[u], -1, 1) * 32767)
        uv = np.round(np.clip(d["uv"][u] * [1, -1] + [0, 1], 0, 1) * 65535).astype(np.uint16)
        zone = np.zeros((len(u), 4), np.uint8)
        zone[:, 0] = d["zone"][u]
        attrs = {
            "POSITION": push(p, 34962, componentType=5126, type="VEC3", min=p.min(0).tolist(), max=p.max(0).tolist()),
            "NORMAL": push(n4, 34962, componentType=5122, type="VEC3", normalized=True),
            "TEXCOORD_0": push(uv, 34962, componentType=5123, type="VEC2", normalized=True),
            "_ZONE": push(zone, 34962, componentType=5121, type="VEC4"),
        }
        meshes.append({"name": g, "primitives": [{"attributes": attrs, "material": 0,
                       "indices": push(inv, 34963, componentType=5125, type="SCALAR")}]})
        nodes.append({"name": g, "mesh": len(meshes) - 1})
    for k, s in sockets.items():
        q = to_gltf(np.array([s], float) - origin)[0] * 0.001
        nodes.append({"name": "socket-" + k, "translation": q.tolist()})
    root = {"name": title, "children": list(range(len(nodes)))}
    nodes.append(root)
    doc = {"asset": {"version": "2.0", "generator": "prop-hunt weapon kit"},
           "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
           "scene": 0, "scenes": [{"nodes": [len(nodes) - 1]}], "nodes": nodes, "meshes": meshes,
           "materials": [{"name": "finish", "pbrMetallicRoughness": {"metallicFactor": 0.6, "roughnessFactor": 0.45}}],
           "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": size}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    body = b"".join(blobs)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(body)))
        fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        fh.write(struct.pack("<II", len(body), 0x004E4942) + body)


def bake_masks(path, d):
    """Bake occlusion and creases on the assembled weapon, and edges on the parts pulled apart."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 2
    sc.cycles.device = "CPU"
    sc.render.bake.margin = 10
    sc.render.bake.use_clear = True

    def obj(name, v):
        me = bpy.data.meshes.new(name)
        me.from_pydata((v * 0.001)[:, [0, 2, 1]] * [1, -1, 1], [], d["f"].tolist())
        me.shade_smooth()
        me.normals_split_custom_set_from_vertices((d["n"][:, [0, 2, 1]] * [1, -1, 1]).tolist())
        uv = me.uv_layers.new(name="uv")
        uv.data.foreach_set("uv", d["uv"][d["f"].reshape(-1)].astype(np.float32).reshape(-1))
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    whole = obj("whole", d["v"])
    apart = d["v"].copy()
    apart[:, 2] += d["part"] * 400.0
    pieces = obj("pieces", apart)

    def run(ob, other, inside, dist, samples):
        other.hide_render, ob.hide_render = True, False
        mt = bpy.data.materials.new("m")
        nt = mt.node_tree
        nt.nodes.clear()
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.inside, ao.samples = inside, samples
        ao.inputs["Distance"].default_value = dist * 0.001
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(ao.outputs["AO"], em.inputs[0])
        nt.links.new(em.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0])
        im = bpy.data.images.new("b", MASK, MASK, float_buffer=True, is_data=True)
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = im
        nt.nodes.active = tx
        ob.data.materials.clear()
        ob.data.materials.append(mt)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="EMIT")
        a = np.empty(MASK * MASK * 4, np.float32)
        im.pixels.foreach_get(a)
        return a.reshape(MASK, MASK, 4)[::-1, :, 0]

    occ = run(whole, pieces, False, 70, 14)
    crease = run(whole, pieces, False, 9, 12)
    edge = 1 - run(pieces, whole, True, 6, 14)
    rgb = np.stack([occ, np.clip(edge * 1.6, 0, 1), crease], -1)
    out = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
    from PIL import Image
    Image.fromarray(out).save(path)


def main():
    info = {}
    names = [a for a in sys.argv[1:] if a in guns.WEAPONS] or list(guns.WEAPONS)
    for name in names:
        w = guns.WEAPONS[name]()
        d = w.mesh()
        lo, hi = d["v"].min(0), d["v"].max(0)
        origin = np.array([(lo[0] + hi[0]) / 2, lo[1], 0.0])
        out = os.path.join(OUT, name)
        os.makedirs(out, exist_ok=True)
        write_glb(os.path.join(out, name + ".glb"), d, origin, w.sockets, w.title)
        if "--no-bake" not in sys.argv:
            bake_masks(os.path.join(out, name + "-masks.png"), d)
        meta = {"title": w.title, "triangles": len(d["f"]), "sizeMetres": np.round((hi - lo) * 0.001, 4).tolist(),
                "movingParts": [g for g in d["groups"] if g != "base"]}
        with open(os.path.join(out, name + ".json"), "w") as fh:
            json.dump(meta, fh, indent=1)
        info[name] = meta
        print(name, meta)


main()
