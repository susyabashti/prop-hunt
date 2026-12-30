"""Where the counter goes on each weapon: writes content/weapons/parts/catch-counter.json.

    python place.py                 all of them
    python place.py OUT ak-47 ...   also draws these, as seen in first person and from the side, into the folder OUT

A weapon's place is given below in millimetres: how far ahead of the middle, how high, and how large the counter is. The side
of the weapon is felt out there, and the counter lies flat on it, on whichever part of the weapon that is."""
import json
import math
import os
import struct
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
WEAPONS = os.path.join(HERE, "../../../content/weapons/")
WIDE, HIGH = 46, 15
PLACES = {  # Ahead, up, size, then degrees that it is turned, and which side of the weapon.
    "ak-47": (-92, 197, 1.2, 0, 1),
    "mp5": (53, 173, 1.0, 0, 1),
    "m4a1-s": (-155, 198, 1.1, 0, 1),
    "radian-model-1": (-83, 175, 1.05, 0, 1),
    "remington-870": (-74, 143, 1.2, 0, 1),
    "desert-eagle": (-41, 137, .85, 0, 1),
    "glock-18": (-19, 135, .85, 0, 1),
    "karambit": (18, 110, .5, 202, -1),
    "mallet": (0, 293, 1.25, 0, 1),
}
AXES = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()  # From the axes of the files to Blender's.


def load(weapon):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path = f"{WEAPONS}{weapon}.glb"
    bpy.ops.import_scene.gltf(filepath=path)
    for o in bpy.data.objects:
        if o.animation_data:
            o.animation_data_clear()
    bpy.context.view_layer.update()
    data = open(path, "rb").read()
    fov = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
    fov = next((s["extras"]["fov"] for s in fov["scenes"] if "fov" in s.get("extras", {})), 54)
    hands = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
    return [o for o in bpy.data.objects if o.type == "MESH" and o not in hands and o.visible_get()], hands, fov


def find(weapon, parts):
    ahead, up, size, turn, side = PLACES[weapon]
    frame = bpy.data.objects["base"].matrix_world @ AXES
    skin = []
    for o in parts:
        to = frame.inverted() @ o.matrix_world
        o.data.calc_loop_triangles()
        skin.append((o, BVHTree.FromPolygons([to @ v.co for v in o.data.vertices], [t.vertices[:] for t in o.data.loop_triangles])))
    out = Vector((side, 0, 0))
    right = Matrix.Rotation(math.radians(turn), 3, out) @ Vector((0, 0, -side))
    above = out.cross(right)
    middle = Vector((0, up / 1000, ahead / 1000))
    felt = []
    for i in range(-4, 5):
        for j in range(-3, 4):
            a, b = i / 4 * WIDE / 2 * size / 1000, j / 3 * HIGH / 2 * size / 1000
            at = middle + right * a + above * b
            hits = [(h[0], o) for o, tree in skin if (h := tree.ray_cast(at + out * .3, -out))[0]]
            if hits:
                p, o = max(hits, key=lambda h: h[0].x * side)
                if p.x * side > 0:
                    felt.append((a, b, p.x * side, o))
    assert len(felt) > 50, (weapon, len(felt))
    # How the side leans up and down. Along the weapon the counter stays straight.
    n = len(felt)
    mb, mx = sum(f[1] for f in felt) / n, sum(f[2] for f in felt) / n
    lean = sum((f[1] - mb) * (f[2] - mx) for f in felt) / sum((f[1] - mb) ** 2 for f in felt)
    lean = 0 if abs(lean) < .03 else max(-.5, min(.5, lean))
    outward = (out - above * lean).normalized()
    above = outward.cross(right).normalized()
    # As far out as the side is in most places, so that nothing pokes through the enamel.
    far = sorted(f[2] - lean * f[1] for f in felt)
    level = far[int(.9 * (n - 1))]
    at = middle + out * level
    owner = max({f[3] for f in felt}, key=lambda o: sum(f[3] is o for f in felt))
    place = Matrix.Translation(at) @ Matrix((right, above, outward)).transposed().to_4x4() @ Matrix.Scale(size, 4)
    own = (owner.matrix_world @ AXES).inverted() @ frame @ place
    print(f"{weapon}: on {owner.name}, {level * 1000:.1f} mm out, leans {math.degrees(math.atan(lean)):.0f} degrees, the side lies {(level - far[0]) * 1000:.1f} mm deeper at most, {(far[-1] - level) * 1000:.1f} mm higher")
    return owner, own, frame @ place


def draw(weapon, place, hands, fov, out, shown="0482"):
    s = bpy.context.scene
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=WEAPONS + "parts/catch-counter.glb")
    things = {o.name: o for o in bpy.data.objects if o not in old}
    for name, o in things.items():
        o.hide_render = name.startswith("number")
        o.matrix_world = place @ AXES.inverted() @ Matrix.Identity(4)
    for i, d in enumerate(shown):
        o = things[f"number-{d}"].copy()
        o.hide_render = False
        s.collection.objects.link(o)
        o.matrix_world = place @ Matrix.Translation(((i - 1.5) * .0079, 0, 0)) @ AXES.inverted()
    s.render.engine, s.cycles.samples, s.cycles.use_denoising = "CYCLES", 8, True
    s.render.resolution_x, s.render.resolution_y = 800, 500
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (.55, .6, .7, 1)
    light = bpy.data.objects.new("l", bpy.data.lights.new("l", "SUN"))
    light.data.energy, light.rotation_euler = 3, (.6, -.7, 0)
    s.collection.objects.link(light)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.sensor_fit, cam.data.angle, cam.data.clip_start = "VERTICAL", math.radians(fov), .01
    cam.rotation_euler = (math.pi / 2, 0, 0)
    s.collection.objects.link(cam)
    s.camera = cam
    s.render.filepath = os.path.abspath(f"{out}/{weapon}-held.png")
    bpy.ops.render.render(write_still=True)
    for o in hands:
        o.hide_render = True
    cam.data.type, cam.data.ortho_scale = "ORTHO", .16
    for name, way in (("close", Matrix()), ("behind", Matrix.Rotation(math.pi, 4, "Y"))):  # Nothing may stick out behind.
        cam.matrix_world = Matrix.Translation(place.translation) @ place.to_3x3().normalized().to_4x4() @ way @ Matrix.Translation((0, 0, .3))
        s.render.filepath = os.path.abspath(f"{out}/{weapon}-{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    where = {}
    for weapon in sys.argv[2:] or PLACES:
        parts, hands, fov = load(weapon)
        owner, own, world = find(weapon, parts)
        where[weapon] = {"part": owner.name, "at": [round(v, 5) for v in own.translation], "right": [round(v, 5) for v in own.to_3x3().col[0].normalized()],
                         "up": [round(v, 5) for v in own.to_3x3().col[1].normalized()], "size": PLACES[weapon][2]}
        if len(sys.argv) > 2:
            draw(weapon, world, hands, fov, sys.argv[1])
    if len(sys.argv) < 3:
        with open(WEAPONS + "parts/catch-counter.json", "w") as f:
            f.write('{"format": 1, "weapons": {\n' + ",\n".join(f'  "{w}": {json.dumps(p)}' for w, p in where.items()) + "\n}}\n")
