"""Bake a prop's materials into three textures and write a game-ready GLB.

The baked prop is one mesh with one material, so it costs one draw call. Glass, liquid and glowing
parts stay separate, because the game draws those with their own shaders and moves the liquid.
"""
import math
import os
import tempfile

import bpy
from mathutils import Matrix

from . import shapes
from .build import assemble, tris
from .catalog import CLUTTER, PROPS

# By tier. Tier 0 is the small loose clutter, which is drawn by the dozen.
SIZE = {0: 256, 1: 2048, 2: 1024, 3: 1024}
TRIANGLES = {0: 300, 1: 12000, 2: 8000, 3: 5000}  # ceilings from docs/architecture/content-pipeline.md


def _only(ob):
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def _split_live(ob):
    """Move glass, liquid and glow faces into their own objects."""
    out = []
    live = [i for i, m in enumerate(ob.data.materials) if m.get("live")]
    if not live:
        return out
    for i in live:
        m = ob.data.materials[i]
        c = ob.copy()
        c.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(c)
        _strip(c, lambda k: k == i)
        c.modifiers.clear()
        c.name = c.data.name = f"{ob.name}-{m.name.split('.')[0].lower()}"
        out.append(c)
    _strip(ob, lambda k: k not in live)
    return out


def _strip(ob, keep):
    """Drop the faces, and the material slots, that `keep` turns down."""
    import bmesh
    slots = [i for i in range(len(ob.data.materials)) if keep(i)]
    mats = [ob.data.materials[i] for i in slots]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in slots], context="FACES")
    for f in bm.faces:
        f.material_index = slots.index(f.material_index)
    index = [f.material_index for f in bm.faces]
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.materials.clear()
    for m in mats:
        ob.data.materials.append(m)
    ob.data.polygons.foreach_set("material_index", index)


def _unwrap(ob, px):
    _only(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=4.0 / px, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


def _slim(ob, ceiling):
    """Remove triangles until the prop is inside its budget, keeping its UVs."""
    n = tris(ob)
    if n > ceiling:
        bpy.context.view_layer.objects.active = ob
        ob.modifiers.clear()
        shapes.modifier(ob, "TRIANGULATE", quad_method="BEAUTY")
        shapes.modifier(ob, "DECIMATE", ratio=ceiling * 0.985 / n, use_collapse_triangulate=True)
        ob.data.shade_smooth()
        m = ob.modifiers.new("n", "WEIGHTED_NORMAL")
        m.keep_sharp = True
        m.weight = 60


def _collision(body, dims):
    """The simple shape that bullets and walls test against. It matches the visible size."""
    w, d, h = dims
    if body == "box":
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, h / 2))
        o = bpy.context.object
        o.scale = (w, d, h)
    elif body == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.5, depth=1, location=(0, 0, h / 2))
        o = bpy.context.object
        o.scale = (w, d, h)
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=0.5, location=(0, 0, 0))
        o = bpy.context.object
        r = max(w, d)
        lying = r > h * 1.15
        for v in o.data.vertices:
            if lying:  # long axis on the floor
                long_x = w >= d
                k, c = (w, d) if long_x else (d, w)
                q = v.co * h
                if long_x:
                    q.y *= c / h
                    q.x += math.copysign((k - h) / 2, v.co.x) if abs(v.co.x) > 1e-6 else 0
                else:
                    q.x *= c / h
                    q.y += math.copysign((k - h) / 2, v.co.y) if abs(v.co.y) > 1e-6 else 0
                q.z += h / 2
            else:
                q = v.co * r
                q.x *= w / r
                q.y *= d / r
                q.z += math.copysign((h - r) / 2, v.co.z) if abs(v.co.z) > 1e-6 else 0
                q.z += h / 2
            v.co = q
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
    o.name = o.data.name = "collision"
    return o


def bake(slug, folder, spp=16, scale=1.0):
    d = PROPS.get(slug) or CLUTTER[slug]
    s = bpy.context.scene
    ob = assemble(shapes.begin(slug) and _build(d), slug, hull=d.get("hull"))
    live = _split_live(ob)
    room = TRIANGLES[d["tier"]]
    glassy = sum(tris(o) for o in live)
    if glassy > room * 0.55:
        for o in live:
            _slim(o, tris(o) * room * 0.55 / glassy)
    px = int(SIZE[d["tier"]] * scale)
    _unwrap(ob, px)
    _slim(ob, room - sum(tris(o) for o in live))
    s.cycles.use_denoising = False
    s.render.bake.margin = max(4, px // 170)
    s.render.bake.margin_type = "EXTEND"
    for o in live:
        o.hide_render = True
    mats = list(ob.data.materials)
    imgs = {}

    def pass_(chan, samples, wire, kind="EMIT"):
        im = bpy.data.images.new(f"{slug}-{chan}", px, px, alpha=False)
        im.colorspace_settings.name = "sRGB" if chan == "color" else "Non-Color"
        imgs[chan] = im
        for m in mats:
            t = m.node_tree
            n = t.nodes.get("TARGET") or t.nodes.new("ShaderNodeTexImage")
            n.name = "TARGET"
            n.image = im
            t.nodes.active = n
            if kind == "EMIT":
                e = t.nodes.get("EMIT") or t.nodes.new("ShaderNodeEmission")
                e.name = "EMIT"
                t.links.new(wire(t), e.inputs[0])
                t.links.new(e.outputs[0], t.nodes["OUT"].inputs[0])
            else:
                t.links.new(t.nodes["SURFACE"].outputs[0], t.nodes["OUT"].inputs[0])
        _only(ob)
        s.cycles.samples = samples
        bpy.ops.object.bake(type=kind, use_clear=True)
        im.pack()

    # Creases and worn corners need many rays, so they are baked once and then read back
    def masks(t):
        c = t.nodes.new("ShaderNodeCombineColor")
        t.links.new(t.nodes["MASK_AO"].outputs[0], c.inputs[0])
        if "MASK_EDGE" in t.nodes:
            t.links.new(t.nodes["MASK_EDGE"].outputs[0], c.inputs[1])
        return c.outputs[0]

    pass_("mask", spp, masks)
    for m in mats:
        t = m.node_tree
        tex = t.nodes.new("ShaderNodeTexImage")
        tex.image = imgs["mask"]
        sep = t.nodes.new("ShaderNodeSeparateColor")
        t.links.new(tex.outputs[0], sep.inputs[0])
        for name, ch in (("MASK_AO", 0), ("MASK_EDGE", 1)):
            if name in t.nodes:
                for l in list(t.nodes[name].outputs[0].links):
                    t.links.new(sep.outputs[ch], l.to_socket)
    pass_("color", 3, lambda t: t.nodes["BAKE_COLOR"].outputs[2])
    pass_("orm", 3, lambda t: t.nodes["BAKE_ORM"].outputs[0])
    pass_("normal", 3, None, "NORMAL")
    ob.data.materials.clear()
    ob.data.materials.append(_flat_material(slug, imgs, d["surface"]))
    for p in ob.data.polygons:
        p.material_index = 0
    for a in ("gco", "rnd", "hgt", "cut"):
        for o in [ob] + live:
            if a in o.data.attributes:
                o.data.attributes.remove(o.data.attributes[a])
    for k in list(ob.keys()):
        if k not in ("dims",):
            del ob[k]
    big = d.get("scale", 1)
    ob.data.transform(Matrix.Scale(big, 4))
    dims = [x * big for x in ob["dims"]]
    del ob["dims"]
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, slug + ".glb")
    hull = _collision(d["body"], dims) if d["body"] else None
    for o in bpy.context.scene.objects:
        o.select_set(o in (ob, hull) or o in live)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=True, export_image_format="JPEG", export_image_quality=92,
                              export_animations=False, export_extras=False)
    return dict(tris=tris(ob) + sum(tris(o) for o in live), size=[round(x, 3) for x in dims], texture=px,
                parts=[o.name for o in live], bytes=os.path.getsize(path))


def _build(d):
    d["build"]()
    return shapes._current


def _flat_material(slug, imgs, surface):
    m = bpy.data.materials.new(slug)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    b.inputs["Coat Weight"].default_value = surface.get("coat", 0)
    b.inputs["Coat Roughness"].default_value = 0.06
    b.inputs["Sheen Weight"].default_value = surface.get("sheen", 0)
    b.inputs["Sheen Roughness"].default_value = 0.5

    def tex(im):
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n.outputs[0]

    t.links.new(tex(imgs["color"]), b.inputs["Base Color"])
    sep = t.nodes.new("ShaderNodeSeparateColor")
    t.links.new(tex(imgs["orm"]), sep.inputs[0])
    t.links.new(sep.outputs[1], b.inputs["Roughness"])
    t.links.new(sep.outputs[2], b.inputs["Metallic"])
    nm = t.nodes.new("ShaderNodeNormalMap")
    t.links.new(tex(imgs["normal"]), nm.inputs["Color"])
    t.links.new(nm.outputs[0], b.inputs["Normal"])
    name = "glTF Material Output"
    g = bpy.data.node_groups.get(name)
    if not g:
        g = bpy.data.node_groups.new(name, "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    gn = t.nodes.new("ShaderNodeGroup")
    gn.node_tree = g
    t.links.new(sep.outputs[0], gn.inputs["Occlusion"])
    return m
