"""The brass counter that goes on a weapon at its fifth level: a case, black enamel behind the numbers, and the numbers 0 to 9.

    python make.py            writes content/weapons/parts/catch-counter.glb
    python make.py picture.png 0482   also draws it

Needs bpy 5.3.1. In millimetres here and metres in the file. It lies on its back: +X along the numbers, +Y up, and +Z out of the
weapon. The weapon's side is at 0, and the case goes a little into it, because no weapon is quite flat."""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "../../..")
WIDE, HIGH, OUT, IN = 46.0, 15.0, 3.6, 5.0
CELL, TALL, BACK = 7.9, 10.4, 1.7   # A number's place, and how far out the enamel lies.
FONT = os.path.join(HERE, "../fonts/LilitaOne.ttf")


def material(name, colour, metal, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = m.use_backface_culling = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*[(int(colour[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)], 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rough
    return m


def rounded(w, h, r, n=5):
    return [(sx * (w / 2 - r) + r * math.cos(a), sy * (h / 2 - r) + r * math.sin(a)) for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)))
            for a in [math.pi / 2 * (k + i / n) for i in range(n + 1)]]


def star(x, y, big, small, n=5):
    return [(x + r * math.sin(math.pi * i / n), y + r * math.cos(math.pi * i / n)) for i in range(2 * n) for r in [small if i % 2 else big]]


def raised(name, outlines, low, high, bevel, mat):
    """A flat shape with holes, from `low` to `high`, with its edges broken."""
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions, c.fill_mode = "2D", "FRONT"
    c.extrude, c.bevel_depth, c.bevel_resolution, c.offset = (high - low) / 2 - bevel, bevel, 1, -bevel
    for points in outlines:
        s = c.splines.new("POLY")
        s.points.add(len(points) - 1)
        s.use_cyclic_u = True
        for p, (x, y) in zip(s.points, points):
            p.co = (x, y, 0, 1)
    return solid(name, c, (low + high) / 2, mat)


def solid(name, curve, middle, mat):
    curve.fill_mode = "FRONT"
    o = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(o)
    o.location.z = middle
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mesh.transform(o.matrix_world)
    bpy.data.objects.remove(o)
    mesh.materials.clear()
    mesh.materials.append(mat)
    mesh.name = name
    out = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(out)
    return out


def join(name, parts):
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    parts[0].name = parts[0].data.name = name
    return parts[0]


def number(n, mat):
    c = bpy.data.curves.new(str(n), "FONT")
    c.body, c.font, c.size = str(n), bpy.data.fonts.load(FONT, check_existing=True), 10
    c.align_x, c.align_y, c.resolution_u = "CENTER", "CENTER", 3
    c.extrude, c.bevel_depth, c.bevel_resolution, c.offset = .30, .12, 0, -.12
    o = solid(f"number-{n}", c, BACK + .3, mat)
    lo, hi = [min(v.co[i] for v in o.data.vertices) for i in (0, 1)], [max(v.co[i] for v in o.data.vertices) for i in (0, 1)]
    tall = 7.9 / (hi[1] - lo[1])
    for v in o.data.vertices:
        v.co.x, v.co.y = (v.co.x - (lo[0] + hi[0]) / 2) * min(tall, 6.3 / (hi[0] - lo[0])), (v.co.y - (lo[1] + hi[1]) / 2) * tall
    o.data.name = o.name
    return o


def make():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    brass, enamel, cream = material("counter-brass", "C79A45", 1, .30), material("counter-enamel", "15130F", 0, .22), material("counter-numbers", "F3E7C8", 0, .38)
    window = rounded(4 * CELL + .6, TALL, 1.2, 3)
    parts = [raised("case", [rounded(WIDE, HIGH, 3), window], -IN, OUT, .55, brass),
             raised("lip", [rounded(4 * CELL + 2.4, TALL + 1.8, 2, 3), rounded(4 * CELL + .8, TALL + .2, 1.2, 3)], OUT - .4, OUT + .55, .25, brass)]
    for i in (-1, 0, 1):
        x = i * CELL
        parts.append(raised("bar", [[(x - .28, -TALL / 2 - .2), (x + .28, -TALL / 2 - .2), (x + .28, TALL / 2 + .2), (x - .28, TALL / 2 + .2)]], BACK - .5, OUT - .5, .1, brass))
    for side in (-1, 1):
        parts.append(raised("star", [star(side * 20.0, 0, 2.1, .95)], OUT - .3, OUT + .55, .2, brass))
    case = join("case", parts)
    plate = raised("enamel", [[(x, y) for x, y in ((-16.6, -5.6), (16.6, -5.6), (16.6, 5.6), (-16.6, 5.6))]], BACK - .6, BACK, .05, enamel)
    return [case, plate] + [number(n, cream) for n in range(10)]


def export(things, path):
    from mathutils import Matrix
    # glTF turns what is up here into what is up there. The case must come out lying as it does here.
    turn = Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(.001, 4)
    for o in things:
        o.data.transform(turn)
        for p in o.data.polygons:
            p.use_smooth = False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_normals=True, export_texcoords=False, export_yup=True, export_animations=False)
    print(path, os.path.getsize(path), "bytes,", {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in things})


def draw(things, path, shown):
    s = bpy.context.scene
    cells = [things[2 + int(d)].copy() for d in shown]
    for i, o in enumerate(cells):
        o.location.x = (i - 1.5) * CELL
        s.collection.objects.link(o)
    for o in things[2:]:
        o.hide_render = True
    s.render.engine, s.cycles.samples, s.cycles.use_denoising = "CYCLES", 48, True
    s.render.resolution_x, s.render.resolution_y = 1200, 600
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    t = s.world.node_tree
    sky = t.nodes.new("ShaderNodeTexEnvironment")
    sky.image = bpy.data.images.load(os.path.join(ROOT, "content/ui/light/plaza-day.hdr"))
    t.links.new(sky.outputs[0], t.nodes["Background"].inputs[0])
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.lens, cam.location, cam.rotation_euler = 70, (-28, -34, 96), (.34, -.27, .05)
    cam.data.clip_end = 1000
    s.collection.objects.link(cam)
    s.camera = cam
    s.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    made = make()
    if len(sys.argv) > 2:
        draw(made, sys.argv[1], sys.argv[2])
        made = make()
    export(made, os.path.join(ROOT, "content/weapons/parts/catch-counter.glb"))
