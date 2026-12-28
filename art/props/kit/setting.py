"""Map settings: the ground, walls and trees that the props stand in.

A setting is built from the same parts and materials as the props. It is split into groups, and each
group has its own material scale, because a house wall and a cobblestone need grain of different sizes.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

from . import bits, shapes
from .bits import aim
from .nodes import lin
from .shapes import V, begin, part  # noqa: F401  (begin is used by the settings)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def finish_group(name, size, foot=2.4):
    """Join the parts built since `begin` into one object. Nothing is moved."""
    parts = shapes._current.parts
    mats = {}
    for o in parts:
        me = o.data
        a = me.attributes.new("hgt", "FLOAT", "POINT")
        a.data.foreach_set("value", [min(1.0, max(0.0, v.co.z / foot)) for v in me.vertices])
        k = o["mat"]
        if k not in mats:
            mats[k] = shapes.SPECS[k].build(size)
        me.materials.clear()
        me.materials.append(mats[k])
    ob = shapes.join(parts)
    ob.name = ob.data.name = name
    shapes._current.parts = []
    return ob


def matrix(loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    s = scale if hasattr(scale, "__len__") else (scale,) * 3
    return Matrix.LocRotScale(Vector(loc), Euler([math.radians(a) for a in rot], "XYZ"), Vector(s))


def _read(ob):
    me = ob.data
    n, k, f = len(me.vertices), len(me.loops), len(me.polygons)
    co, gco = np.empty(n * 3, "f4"), np.empty(n * 3, "f4")
    me.vertices.foreach_get("co", co)
    me.attributes["gco"].data.foreach_get("vector", gco)
    li, ls = np.empty(k, "i4"), np.empty(f, "i4")
    me.loops.foreach_get("vertex_index", li)
    me.polygons.foreach_get("loop_start", ls)
    return co.reshape(-1, 3), gco.reshape(-1, 3), li, ls


def _mesh(mat_key, co, gco, rnd, li, ls):
    """One part made of many copies, written in one go because a map has tens of thousands of them."""
    me = bpy.data.meshes.new("many")
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.astype("f4").ravel())
    me.loops.add(len(li))
    me.loops.foreach_set("vertex_index", li)
    me.polygons.add(len(ls))
    me.polygons.foreach_set("loop_start", ls)
    me.update(calc_edges=True)
    me.attributes.new("gco", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", gco.astype("f4").ravel())
    me.attributes.new("rnd", "FLOAT", "POINT").data.foreach_set("value", rnd.astype("f4"))
    me.shade_smooth()
    ob = bpy.data.objects.new("many", me)
    ob["mat"] = ob["_spec"] = mat_key
    bpy.context.scene.collection.objects.link(ob)
    shapes._current.parts.append(ob)
    return ob


def _spread(co, gco, li, ls, n):
    """Index arrays for n copies of a mesh."""
    v, k = len(co), len(li)
    step = np.arange(n, dtype="i4")[:, None]
    return (li[None] + step * v).ravel(), (ls[None] + step * k).ravel()


def stamp(parts, places):
    """Repeat some parts at many places. Each copy gets its own colour shift. `places` holds matrices."""
    r = shapes.rng()
    M = np.array([[list(row) for row in m] for m in places], "f8")
    n = len(places)
    rnd = np.array([r.random() for _ in range(n)])
    off = np.array([r.uniform(-9, 9) for _ in range(n)])
    out = []
    for o in parts:
        co, gco, li, ls = _read(o)
        w = np.einsum("nij,vj->nvi", M[:, :3, :3], co) + M[:, None, :3, 3]
        g = np.repeat(gco[None], n, 0)
        g[:, :, 2] += off[:, None]
        L, S = _spread(co, gco, li, ls, n)
        shapes._current.parts.remove(o)
        out.append(_mesh(o["mat"], w.reshape(-1, 3), g.reshape(-1, 3), np.repeat(rnd, len(co)), L, S))
        bpy.data.objects.remove(o)
    return out


class Foliage:
    """Collects thousands of leaves and flowers, then writes each material as one part."""

    def __init__(self):
        self.leaves, self.stamps, self.recipes = {}, {}, {}

    def leaf(self, mat, length, width, loc, rot, curl=0.35, fold=0.25):
        self.recipes[mat.key] = mat
        self.leaves.setdefault((mat.key, curl, fold), []).append((matrix(loc, rot), length, width))

    def flower(self, loc, d, r, petal, heart):
        rot = aim(V(*d).normalized())
        self.recipes[petal.key], self.recipes[heart.key] = petal, heart
        self.stamps.setdefault((petal.key, heart.key), []).append(matrix(loc, rot, r) @ matrix(rot=(-90, 0, 0)))

    def write(self):
        for (key, curl, fold), items in self.leaves.items():
            shapes.leaf(self.recipes[key], 1.0, 1.0, (0, 0, 0), (0, 0, 0), curl, 0.0)
            proto = shapes._current.parts.pop()
            co, gco, li, ls = _read(proto)
            bpy.data.objects.remove(proto)
            L = np.array([i[1] for i in items])[:, None]
            W = np.array([i[2] for i in items])[:, None]
            x, y = co[None, :, 0] * W, co[None, :, 1] * L
            p = np.stack([x, y, co[None, :, 2] * L + fold * x], 2)
            M = np.array([[list(row) for row in i[0]] for i in items], "f8")
            w = np.einsum("nij,nvj->nvi", M[:, :3, :3], p) + M[:, None, :3, 3]
            g = np.stack([p[:, :, 2], p[:, :, 0], p[:, :, 1]], 2)
            r = shapes.rng()
            rnd = np.array([r.random() for _ in items])
            li2, ls2 = _spread(co, gco, li, ls, len(items))
            _mesh(key, w.reshape(-1, 3), g.reshape(-1, 3), np.repeat(rnd, len(co)), li2, ls2)
        for (petal, heart), places in self.stamps.items():
            made = shapes.group(bits.flower, (0, 0, 0), (0, 0, 1), 1.0, self.recipes[petal], self.recipes[heart])
            stamp(made, places)
        self.__init__()


def load_prop(path, copies):
    """Bring a baked prop in and stand it at each place in `copies`: (x, y, z, yaw)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    made = []
    keep = [o for o in new if o.type == "MESH" and not o.name.startswith("collision")]
    for x, y, z, yaw in copies:
        root = bpy.data.objects.new("place", None)
        bpy.context.scene.collection.objects.link(root)
        for o in keep:
            c = o.copy()
            bpy.context.scene.collection.objects.link(c)
            c.parent = root
            c.matrix_parent_inverse = Matrix()
            made.append(c)
        root.location = (x, y, z)
        root.rotation_euler = (0, 0, math.radians(yaw))
    for o in new:
        bpy.data.objects.remove(o)
    return made


def light(scene, sun="#ffe0c5", elevation=34, azimuth=-40, power=3.4, sky=0.9, clouds=(0.3, 0.1, 0.0), warm=False, tones=None):
    """Sun and sky from the approved foundations (Active Hunt), with a soft haze on the horizon.

    `tones` gives a place its own sky: the stops of its colours from the horizon up, the first and the last one first, and the colour of its clouds.
    """
    w = bpy.data.worlds.new("sky")
    scene.world = w
    w.use_nodes = True
    t = w.node_tree
    bg = t.nodes["Background"]
    new, link = t.nodes.new, t.links.new

    def ramp(src, stops):
        r = new("ShaderNodeValToRGB")
        link(src, r.inputs[0])
        e = r.color_ramp.elements
        for i, (p, c, k) in enumerate(stops):
            n = e[i] if i < 2 else e.new(p)
            n.position, n.color = p, (*[x * k for x in lin(c)], 1)
        return r.outputs[0]

    co = new("ShaderNodeTexCoord")
    sep = new("ShaderNodeSeparateXYZ")
    link(co.outputs["Generated"], sep.inputs[0])
    evening = [(0.0, "#ffcf8f", 1.5), (0.9, "#4a6fae", 1.0), (0.07, "#ffc98c", 1.35), (0.18, "#f3c3a0", 1.1), (0.40, "#93a9cc", 1.0)]
    blue = ramp(sep.outputs[2], tones[0] if tones else evening if warm else [(0.0, "#fbe0b4", 1.15), (0.9, "#3f74c4", 1.0), (0.08, "#f6ddbd", 1.1), (0.22, "#b9d0e4", 1.05), (0.42, "#6f9fdc", 1.0)])
    # A few soft, flat-bottomed clouds
    flat = new("ShaderNodeMapping")
    flat.inputs["Scale"].default_value = (1.0, 1.0, 2.7)
    flat.inputs["Location"].default_value = clouds
    link(co.outputs["Generated"], flat.inputs[0])
    n = new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 2.3, 5.0, 0.52
    link(flat.outputs[0], n.inputs[0])
    puff = ramp(n.outputs[0], [(0.52, "#000000", 1), (0.66, "#ffffff", 1)])
    band = ramp(sep.outputs[2], [(0.05, "#000000", 1), (0.80, "#000000", 1), (0.18, "#ffffff", 1), (0.5, "#ffffff", 1)])
    both = new("ShaderNodeMix")
    both.data_type, both.blend_type = "RGBA", "MULTIPLY"
    both.inputs[0].default_value = 1
    link(puff, both.inputs[6])
    link(band, both.inputs[7])
    mix = new("ShaderNodeMix")
    mix.data_type = "RGBA"
    bw = new("ShaderNodeRGBToBW")
    link(both.outputs[2], bw.inputs[0])
    link(bw.outputs[0], mix.inputs[0])
    link(blue, mix.inputs[6])
    mix.inputs[7].default_value = (*[x * 1.25 for x in lin(tones[1] if tones else "#ffd9b0" if warm else "#fff0dc")], 1)
    link(mix.outputs[2], bg.inputs[0])
    bg.inputs[1].default_value = sky
    L = bpy.data.lights.new("sun", "SUN")
    L.energy = power * 1.55
    L.angle = math.radians(1.0)
    L.color = lin(sun)
    o = bpy.data.objects.new("sun", L)
    el, az = math.radians(elevation), math.radians(azimuth)
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(o)
    return d


def picture(scene, path, eye, target, lens=32, res=(1600, 900), spp=64, exposure=0.0, bounces=6, view="ACES 2.0"):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = lens
    cam.data.clip_end = 500
    scene.collection.objects.link(cam)
    cam.location = eye
    cam.rotation_euler = (Vector(eye) - Vector(target)).to_track_quat("Z", "Y").to_euler()
    scene.camera = cam
    r = scene.render
    r.resolution_x, r.resolution_y = res
    r.filepath = path
    r.image_settings.file_format = "PNG"
    c = scene.cycles
    c.samples = spp
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.use_denoising = True
    c.max_bounces = bounces
    c.transparent_max_bounces = 64
    c.diffuse_bounces = 4
    c.sample_clamp_indirect = 4
    v = scene.view_settings
    v.view_transform = view
    v.exposure = exposure
    bpy.ops.render.render(write_still=True)
