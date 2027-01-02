"""The picture of each Hunter on the cards of the inventory, from the waist up: python art/characters/tools/cards.py [id ...]

They are cut out and end at the bottom of the picture, so that they seem to stand behind the line below them. One file holds
all of them, in the order of hunters.json. With names it draws only those, and the others stay as they are. Needs the Python module `bpy`, and takes about 10 seconds for each."""
import argparse
import json
import math
import os
import sys
import tempfile

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy
from mathutils import Euler, Vector
from PIL import Image

import beard

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
CONTENT = os.path.join(ROOT, "content")
SIZE = (520, 400)            # As in hunter_bust() in game/ui/catalogue.cpp, like the next two.
ACROSS = 4
GAP = 16                     # Nothing, above each. Else the row above would shine through at the top when it is drawn small.
AWAY = 5.6                   # As in game/play/hunter_stage.cpp.
# Colour, strength, place as in the game (Y up, the camera along +Z) and softness. Like those of hunter_stage.cpp, but the sun is
# whiter and comes more from the front, because a face is small here.
LAMPS = [("fff0e0", 4.4, (-2.7, 3.0, 4.2), 5), ("ffc48a", 4.2, (2.6, 2.4, -2.6), 2), ("a8c4ff", 3.0, (-2.8, 2.3, -2.7), 2)]
TALL = 0.63                  # Metres from the bottom of the picture to the top.
ABOVE = 0.035                # Left free above the head.
TURNED = -17                 # Degrees. Nobody stands at ease square to the camera.


def colour(text):
    return [((int(text[i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (0, 2, 4)]


def draw(who, out, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(CONTENT, "characters", who["model"]))
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    seen = bpy.context.evaluated_depsgraph_get()
    top, middle = 0, []
    for o in scene.objects:
        if o.type != "MESH" or o.hide_render or not o.parent:
            continue
        m = o.evaluated_get(seen)
        points = [m.matrix_world @ v.co for v in m.data.vertices]
        top = max([top] + [p.z for p in points])
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    head = arm.matrix_world @ arm.pose.bones["head"].head
    turned = Euler((0, 0, math.radians(who.get("turned", TURNED))))
    high = TALL / 2
    at = Vector((0, 0, top + ABOVE - high))
    across = Vector((head.x, head.y, 0))
    across.rotate(turned)
    pivot = bpy.data.objects.new("pivot", None)
    scene.collection.objects.link(pivot)
    for o in list(scene.objects):
        if o is not pivot and o.parent is None:
            o.parent = pivot
    pivot.rotation_euler = turned

    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    camera.location = (across.x * 0.6, -AWAY, at.z)
    camera.rotation_euler = (math.radians(90), 0, 0)
    camera.data.sensor_fit = "VERTICAL"
    camera.data.angle = 2 * math.atan(high / AWAY)
    scene.camera = camera
    for text, strength, (x, y, z), soft in LAMPS:
        lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "SUN"))
        lamp.data.color, lamp.data.energy, lamp.data.angle = colour(text), strength, math.radians(soft * 2)
        lamp.rotation_euler = (Vector((0, 0, 1)) - Vector((x, -z, y))).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lamp)
    world = scene.world = bpy.data.worlds.new("world")
    world.use_nodes = True
    around = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    around.image = bpy.data.images.load(os.path.join(CONTENT, "ui", "light", "plaza-evening.hdr"))
    back = world.node_tree.nodes["Background"]
    back.inputs["Strength"].default_value = 0.8
    world.node_tree.links.new(around.outputs[0], back.inputs["Color"])

    r = scene.render
    r.engine, r.film_transparent = "CYCLES", True
    r.resolution_x, r.resolution_y, r.resolution_percentage = *SIZE, 100
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"
    scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.seed = samples, True, 1
    beard.one_way()
    scene.cycles.transparent_max_bounces = 48    # Many layers of hair.
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = 0.75
    r.filepath = out
    bpy.ops.render.render(write_still=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("only", nargs="*")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--out", default=os.path.join(CONTENT, "ui", "pictures", "hunter-cards.webp"))
    a = p.parse_args()
    with open(os.path.join(CONTENT, "characters", "hunters.json")) as f:
        everybody = json.load(f)["hunters"]
    sheet = Image.new("RGBa", (SIZE[0] * ACROSS, (SIZE[1] + GAP) * -(-len(everybody) // ACROSS)))
    if a.only and os.path.exists(a.out):
        sheet.paste(Image.open(a.out).convert("RGBa"))
    with tempfile.TemporaryDirectory() as folder:
        for i, h in enumerate(everybody):
            if a.only and h["id"] not in a.only:
                continue
            one = os.path.join(folder, h["id"] + ".png")
            draw(h, one, a.samples)
            sheet.paste(Image.open(one).convert("RGBa"), (i % ACROSS * SIZE[0], i // ACROSS * (SIZE[1] + GAP) + GAP))
    sheet.convert("RGBA").save(a.out, quality=90, method=6)


if __name__ == "__main__":
    main()
