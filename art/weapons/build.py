"""Build game-ready weapons: python build.py [name ...]

For each weapon this writes into build/models/<name>/, or $WEAPONS_OUT/<name>/ to export:
  <name>.glb        metres, +Y up, barrel along +Z, origin at the centre of the base.
                    One node per moving part (magazine, bolt, slide, trigger...), sockets as
                    empty nodes, and a _ZONE vertex attribute that finishes read.
  <name>-masks.png  red: ambient occlusion, green: worn edges, blue: creases.
  <name>-detail.png red and green: slope of stamped and machined detail, blue: how deep it lies.
"""
import json
import os
import sys

import bpy
import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import detail  # noqa: E402
import kit  # noqa: E402
from gltf import Glb  # noqa: E402
from roster import WEAPONS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("WEAPONS_OUT", os.path.join(HERE, "build/models"))
LIGHT = 1024   # baked occlusion
MASK = 2048    # wear masks
DETAIL = 4096  # stamped and machined surface detail
CLEAR = .75    # how much of the light in an opened weapon counts
DIM = .08, .22  # baked light under which a surface of a closed weapon is black, and over which it is left as it is
LOOSE = "magazine", "rounds", "shell"  # parts that players also see outside the weapon


def to_gltf(v):
    """Kit axes (x forward, y up, z right-hand side) to glTF (+Z forward, +Y up)."""
    return np.stack([-v[:, 2], v[:, 1], v[:, 0]], 1)


def write_glb(path, d, origin, sockets, title):
    glb = Glb()
    pos, nor = to_gltf(d["v"] - origin) * 0.001, to_gltf(d["n"])
    children = []
    for gi, g in enumerate(d["groups"]):
        mesh = glb.mesh(g, pos, nor, d["uv"], d["f"][d["group"][d["f"][:, 0]] == gi], zone=d["zone"])
        children.append(glb.node(g, mesh=mesh))
    # A lever on a slide rides with it, so that only a clip that turns the lever has to speak of it.
    if "selector" in d["groups"] and "slide" in d["groups"]:
        lever = children[d["groups"].index("selector")]
        glb.nodes[children[d["groups"].index("slide")]].setdefault("children", []).append(lever)
    children = [c for c in children if not any(c in n.get("children", []) for n in glb.nodes)]
    for k, s in sockets.items():
        children.append(glb.node("socket-" + k, translation=(to_gltf(np.array([s], float) - origin)[0] * 0.001).tolist()))
    glb.save(path, [glb.node(title, children=children)])


def bake_masks(path, d, opened, samples=0, seams=(), scale=1.0, inner=1.0):
    """Bake occlusion and creases on the assembled weapon, and find the edges hands would rub. What comes out of it is baked
    beside it, or the part that sits inside would stay dark in the hand and on the ground. What is seen only in an opened weapon
    is baked a second time with its groups apart (opened: how far each is moved), and most of that light counts. inner: the power
    that light is raised to, below 1 to bring out what lies deep inside."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 2
    sc.cycles.device = "CPU"
    sc.render.bake.margin = 14
    sc.render.bake.use_clear = True

    def obj(name, v, f):
        me = bpy.data.meshes.new(name)
        me.from_pydata((v * 0.001)[:, [0, 2, 1]] * [1, -1, 1], [], f.tolist())
        me.shade_smooth()
        me.normals_split_custom_set_from_vertices((d["n"][:, [0, 2, 1]] * [1, -1, 1]).tolist())
        uv = me.uv_layers.new(name="uv")
        uv.data.foreach_set("uv", d["uv"][f.reshape(-1)].astype(np.float32).reshape(-1))
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    loose = np.isin(d["group"], [i for i, g in enumerate(d["groups"]) if g in LOOSE])
    whole = obj("whole", d["v"] + loose[:, None] * [0, 0, 1000], d["f"])
    if loose.any():
        obj("in place", d["v"], d["f"][loose[d["f"][:, 0]]])  # Not baked, but the well around it stays as dark.

    def run(ob, dist, samples):
        mt = bpy.data.materials.new("m")
        nt = mt.node_tree
        nt.nodes.clear()
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = samples
        ao.inputs["Distance"].default_value = dist * 0.001
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(ao.outputs["AO"], em.inputs[0])
        nt.links.new(em.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0])
        im = bpy.data.images.new("b", LIGHT, LIGHT, float_buffer=True, is_data=True)
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = im
        nt.nodes.active = tx
        ob.data.materials.clear()
        ob.data.materials.append(mt)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="EMIT")
        a = np.empty(LIGHT * LIGHT * 4, np.float32)
        im.pixels.foreach_get(a)
        return a.reshape(LIGHT, LIGHT, 4)[::-1, :, 0]

    from PIL import Image
    grow = lambda a: np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).resize((MASK, MASK), Image.BICUBIC))
    occ, crease = run(whole, 70, max(14, samples)), run(whole, 9, max(12, samples))
    if opened or d["inside"].any():
        apart = np.array([opened.get(g, (0, 0, 0)) for g in d["groups"]], float)[d["group"]]
        shown, hit = detail.raster(d["uv"], d["f"], d["inside"][:, None].astype(np.float32), LIGHT)
        shown = ndimage.maximum_filter(np.where(hit, shown[..., 0], 0), 5)[::-1] * CLEAR
        bpy.data.objects.remove(whole)
        whole = obj("opened", d["v"] + loose[:, None] * [0, 0, 1000] + apart, d["f"])
        # What the closed weapon leaves black cannot be seen until it is open, marked or not: it gets the open one's light too.
        lift = lambda a, b: np.maximum(a * (1 - shown) + b * shown, a + np.clip((DIM[1] - a) / (DIM[1] - DIM[0]), 0, 1) * np.maximum(b * CLEAR - a, 0))
        occ, crease = (lift(a, b ** inner) for a, b in ((occ, run(whole, 70, max(14, samples))), (crease, run(whole, 9, max(12, samples)))))
    if seams:
        # Where two solids of one moulding run into each other, the surface inside bakes black and would bleed out as
        # a dark hairline: carry the light of the surface outside over it.
        from scipy.ndimage import maximum_filter
        P, hit = detail.raster(d["uv"], d["f"], (d["v"] / scale).astype(np.float32), LIGHT)
        band = np.zeros_like(hit)
        for x0, x1 in seams:
            band |= hit & (P[..., 0] > x0) & (P[..., 0] < x1)
        band = band[::-1]
        occ, crease = (np.where(band, maximum_filter(a, 11), a) for a in (occ, crease))
    edge = (np.clip(detail.edges(d, MASK)[::-1], 0, 1) * 255 + .5).astype(np.uint8)
    Image.fromarray(np.stack([grow(occ), edge, grow(crease)], -1)).save(path)


def main():
    info = {}
    names = [a for a in sys.argv[1:] if a in WEAPONS] or list(WEAPONS)
    for name in names:
        w = WEAPONS[name]()
        d = w.mesh()
        lo, hi = d["v"].min(0), d["v"].max(0)
        origin = np.array([(lo[0] + hi[0]) / 2, lo[1], 0.0])
        out = os.path.join(OUT, name)
        os.makedirs(out, exist_ok=True)
        write_glb(os.path.join(out, name + ".glb"), d, origin, w.sockets, w.title)
        if "--no-bake" not in sys.argv:
            bake_masks(os.path.join(out, name + "-masks.png"), d, w.opened, getattr(w, "ao_samples", 0),
                       getattr(w, "seams", ()), w.scale, w.inner_light)
            from PIL import Image
            Image.fromarray(detail.bake(w, d, DETAIL)[::-1]).save(os.path.join(out, name + "-detail.png"))
        meta = {"title": w.title, "triangles": len(d["f"]), "sizeMetres": np.round((hi - lo) * 0.001, 4).tolist(),
                "movingParts": [g for g in d["groups"] if g != "base"]}
        with open(os.path.join(out, name + ".json"), "w") as fh:
            json.dump(meta, fh, indent=1)
        info[name] = meta
        print(name, meta)


main()
