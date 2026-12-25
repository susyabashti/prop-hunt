"""Finish a prop, preview it, bake it and export it."""
import json
import math
import os

import bpy
from mathutils import Vector

from . import shapes
from .nodes import lin

LIGHT = {"sun": "#ffe0c5", "elevation": 34, "azimuth": -40, "sky": "#6e7fa8", "ground": "#bf9a72"}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.view_settings.view_transform = "Standard"
    return s


def assemble(prop, name, size=None, hull=None):
    """Join the parts into one object that stands on the floor at the origin. `hull` keeps the parts where
    they are sideways, and is then the size that the game is told."""
    parts = prop.parts
    lo = Vector((min(v.co[i] for o in parts for v in o.data.vertices) for i in range(3)))
    hi = Vector((max(v.co[i] for o in parts for v in o.data.vertices) for i in range(3)))
    shift = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    if hull:
        shift.x = shift.y = 0
    H = hi.z - lo.z
    S = size or max(hi - lo)
    mats = {}
    for o in parts:
        me = o.data
        n = len(me.vertices)
        a = me.attributes.new("hgt", "FLOAT", "POINT")
        a.data.foreach_set("value", [(v.co.z - lo.z) / H for v in me.vertices])
        me.transform(__import__("mathutils").Matrix.Translation(shift))
        k = o["mat"]
        if k not in mats:
            mats[k] = shapes.SPECS[k].build(S)
        me.materials.clear()
        me.materials.append(mats[k])
    ob = shapes.join(parts)
    ob.name = ob.data.name = name
    m = ob.modifiers.new("n", "WEIGHTED_NORMAL")
    m.keep_sharp = True
    m.weight = 60
    dims = Vector(hull) if hull else hi - lo
    ob["dims"] = [dims.x, dims.y, dims.z]
    return ob


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


# ---------------------------------------------------------------- preview


def stage(scene, floor=True):
    """The approval light from the design system: Active Hunt, 4800 K, from the front left."""
    w = bpy.data.worlds.new("sky")
    scene.world = w
    w.use_nodes = True
    t = w.node_tree
    bg = t.nodes["Background"]
    co = t.nodes.new("ShaderNodeTexCoord")
    sep = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(co.outputs["Generated"], sep.inputs[0])
    ramp = t.nodes.new("ShaderNodeValToRGB")
    mr = t.nodes.new("ShaderNodeMapRange")
    mr.inputs[1].default_value = -1
    t.links.new(sep.outputs[2], mr.inputs[0])
    t.links.new(mr.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.40, (*[c * 0.6 for c in lin(LIGHT["ground"])], 1)
    e[1].position, e[1].color = 1.0, (*lin("#5f86c9"), 1)
    m = e.new(0.53)
    m.color = (*[c * 1.15 for c in lin("#f3d9b8")], 1)
    m = e.new(0.68)
    m.color = (*lin("#9db4d8"), 1)
    t.links.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.9
    L = bpy.data.lights.new("sun", "SUN")
    L.energy = 4.6
    L.angle = math.radians(1.2)
    L.color = lin(LIGHT["sun"])
    o = bpy.data.objects.new("sun", L)
    el, az = math.radians(LIGHT["elevation"]), math.radians(LIGHT["azimuth"])
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(o)
    if floor:
        me = bpy.data.meshes.new("floor")
        k = 60
        me.from_pydata([(-k, -k, 0), (k, -k, 0), (k, k, 0), (-k, k, 0)], [], [(0, 1, 2, 3)])
        f = bpy.data.objects.new("floor", me)
        fm = bpy.data.materials.new("floor")
        fm.use_nodes = True
        fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*lin("#cdb594"), 1)
        fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        me.materials.append(fm)
        scene.collection.objects.link(f)


def shot(scene, path, centre, radius, res=(640, 640), spp=48, yaw=28, pitch=16, lens=60):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = lens
    scene.collection.objects.link(cam)
    ya, pi_ = math.radians(yaw), math.radians(pitch)
    d = Vector((math.sin(ya) * math.cos(pi_), -math.cos(ya) * math.cos(pi_), math.sin(pi_)))
    fov = 2 * math.atan(18 / lens) * min(1, res[1] / res[0])
    cam.location = Vector(centre) + d * radius / math.sin(fov / 2)
    cam.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    scene.camera = cam
    r = scene.render
    r.resolution_x, r.resolution_y = res
    r.filepath = path
    r.image_settings.file_format = "PNG"
    r.image_settings.compression = 30
    scene.cycles.samples = spp
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.view_settings.view_transform = "AgX" if False else "Standard"
    scene.view_settings.exposure = -0.35
    bpy.ops.render.render(write_still=True)
