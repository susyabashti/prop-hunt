"""The paper of the wanted posters: old, curled at the corners and held by a nail. What is printed on every one of them is
on it already: the heading and the frame around the portrait. Needs Blender as a Python module.

    python paper.py out                  # Or only some: python paper.py out small-1 big
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, gaussian_filter as soft, zoom

HERE = Path(__file__).resolve().parent
INK = np.array([43, 29, 22]) / 255
EDGE = 18  # Points of room on every side, for the shadow. This and the sizes below are also in game/ui/posters.cpp.
FINE = 4   # Pixels in a point while it is made, and 2 in the finished picture.
# Width and height, the frame of the portrait, the heading's height and where it stands, in points; the colour of the paper.
SMALL = ((260, 402), (28, 76, 204, 156), 40, 44, (0.935, 0.835, 0.650))
BIG = ((332, 560), (30, 104, 272, 208), 58, 60, (0.950, 0.745, 0.395))
# The seed of each, and how much its corners curl: top left, top right, bottom right, bottom left.
PAPERS = {"small-1": (SMALL, 3, (0.1, 0.25, 1.0, 0.35)), "small-2": (SMALL, 8, (0.3, 0.1, 0.4, 0.9)), "small-3": (SMALL, 21, (0.15, 0.35, 0.75, 0.2)), "big": (BIG, 5, (0.2, 0.3, 0.9, 0.5))}


def clouds(shape, size, dice):
    """Soft random patches of about this size, from -1 to 1."""
    small = dice.normal(size=(int(shape[0] / size) + 4, int(shape[1] / size) + 4))
    out = zoom(small, (shape[0] / (small.shape[0] - 3), shape[1] / (small.shape[1] - 3)), order=3)[: shape[0], : shape[1]]
    return np.clip(out / 2, -1, 1)


def print_on(kind, seed, path):
    (wide, high), frame, tall, at, colour = kind
    dice = np.random.default_rng(seed)
    shape = (high * FINE, wide * FINE)
    rows, columns = np.mgrid[0 : shape[0], 0 : shape[1]] / FINE
    # Worn at the edge, with a few small tears.
    rough = 1.3 * clouds(shape, 9 * FINE, dice) + 0.8 * clouds(shape, 2.5 * FINE, dice)
    near = np.minimum.reduce([columns, wide - columns, rows, high - rows])
    tears = np.zeros(shape)
    for _ in range(3):
        side, along, deep = dice.integers(4), dice.uniform(0.12, 0.88), dice.uniform(3, 9)
        x, y = [(along * wide, 0), (along * wide, high), (0, along * high), (wide, along * high)][side]
        across = (columns - x if side < 2 else rows - y) + 0.35 * near + 1.2 * clouds(shape, 5 * FINE, dice)
        tears = np.maximum(tears, np.clip(deep - np.abs(across) * np.where(across > 0, 1.4, 5), 0, None))
    solid = near + rough - 2 - tears > 0
    away = distance_transform_edt(solid) / FINE

    paper = np.array(colour) * (1 + 0.045 * clouds(shape, 60 * FINE, dice) + 0.03 * clouds(shape, 14 * FINE, dice) + 0.022 * clouds(shape, 0.7 * FINE, dice) + 0.012 * dice.normal(size=shape))[..., None]
    burnt = np.exp(-away / 16) * (0.85 + 0.5 * clouds(shape, 30 * FINE, dice)) + 0.5 * np.exp(-away / 1.6)
    paper *= 1 - np.clip(burnt, 0, 1)[..., None] * np.array([0.26, 0.42, 0.62])
    for _ in range(3):  # Something wet stood here, or fell on it.
        x, y, r = dice.uniform(0, wide), dice.uniform(0, high), dice.uniform(14, 46)
        ring = np.hypot(columns - x, rows - y) + 1.2 * clouds(shape, 30 * FINE, dice)
        paper *= 1 - (0.08 * np.exp(-(((ring - r) / 1.4) ** 2)) + 0.045 * (ring < r))[..., None] * np.array([0.6, 0.9, 1.2])
    for _ in range(70):
        x, y, r = dice.uniform(0, wide), dice.uniform(0, high), dice.uniform(0.25, 0.8)
        box = np.s_[max(int((y - 2) * FINE), 0) : int((y + 2) * FINE), max(int((x - 2) * FINE), 0) : int((x + 2) * FINE)]
        paper[box] *= 1 - 0.35 * np.clip(r - np.hypot(columns[box] - x, rows[box] - y) + 0.3, 0, 1)[..., None]

    # Pressed on with wood type: the ink is thin where the wood was worn.
    ink = Image.new("L", shape[::-1])
    draw = ImageDraw.Draw(ink)
    size = 10
    while draw.textbbox((0, 0), "WANTED", font=ImageFont.truetype(HERE / "rye.ttf", size))[2] < frame[2] * FINE * 0.985 and size < tall * FINE * 1.25:
        size += 1
    font = ImageFont.truetype(HERE / "rye.ttf", size)
    draw.text((wide * FINE / 2, at * FINE), "WANTED", 255, font, anchor="mm")
    x, y, w, h = frame
    for grow, line in ((0, 2.2), (-4, 0.8)):
        draw.rectangle([(x - grow) * FINE, (y - grow) * FINE, (x + w + grow) * FINE, (y + h + grow) * FINE], outline=255, width=round(line * FINE))
    ink = soft(np.asarray(ink) / 255, 0.5)
    ink *= np.clip(1.02 - 0.5 * np.clip(clouds(shape, 1.6 * FINE, dice) + 0.5 * clouds(shape, 20 * FINE, dice) - 0.25, 0, 1) - 0.08 * dice.random(shape), 0, 1)
    paper = paper * (1 - 0.97 * ink[..., None]) + INK * 0.8 * ink[..., None]
    paper[(columns > x) & (columns < x + w) & (rows > y) & (rows < y + h)] *= np.array([1.02, 1.03, 1.06])
    Image.fromarray((np.dstack([np.clip(paper, 0, 1), solid]) * 255).round().astype("uint8")).save(path)


def material(name):
    one = bpy.data.materials.new(name)
    one.use_nodes = True
    return one, one.node_tree.nodes, one.node_tree.links


def draw(name, out):
    kind, seed, corners = PAPERS[name]
    wide, high = kind[0]
    print_on(kind, seed, out / f"print-{name}.png")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising = "CYCLES", 64, True
    scene.render.film_transparent, scene.view_settings.view_transform = True, "Standard"
    scene.render.resolution_x, scene.render.resolution_y = (wide + 2 * EDGE) * 2, (high + 2 * EDGE) * 2

    # The sheet, in points: a little wavy, folded once each way long ago, and rolled up at the corners.
    dice = np.random.default_rng(seed + 100)
    step = 2
    across, down = wide // step + 1, high // step + 1
    y, x = np.mgrid[0:down, 0:across].astype(float) * step
    z = 2.2 + 1.6 * clouds(x.shape, 45, dice) + 0.5 * clouds(x.shape, 12, dice)
    z += 1.5 * np.exp(-np.abs(y - high * 0.52) / 5) + 1.1 * np.exp(-np.abs(x - wide * 0.49) / 5)
    z *= 1 - 0.95 * np.exp(-((np.hypot(x - wide / 2, y - 13) / 16) ** 2))  # The nail holds it to the wall.
    u, v = x / wide, 1 - y / high
    for curl, (side, end) in zip(corners, ((-1, -1), (1, -1), (1, 1), (-1, 1))):
        reach, roll = 20 + 44 * curl, 15 + 7 * (1 - curl)
        angle = math.atan2(end, side * (0.8 + 0.3 * dice.random()))
        way = np.array([math.cos(angle), math.sin(angle)])
        far = (x - (wide if side > 0 else 0)) * way[0] + (y - (high if end > 0 else 0)) * way[1] + reach
        turned = np.clip(far / roll, 0, None) * (0.35 + 0.65 * curl)
        moved = np.where(far > 0, roll / (0.35 + 0.65 * curl) * np.sin(turned) - far, 0)
        x, y, z = x + moved * way[0], y + moved * way[1], z + np.where(far > 0, roll / (0.35 + 0.65 * curl) * (1 - np.cos(turned)), 0)
    points = np.stack([x - wide / 2, high / 2 - y, z], -1).reshape(-1, 3)
    faces = [(r * across + c, (r + 1) * across + c, (r + 1) * across + c + 1, r * across + c + 1) for r in range(down - 1) for c in range(across - 1)]
    mesh = bpy.data.meshes.new("sheet")
    mesh.from_pydata(points.tolist(), [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    places = mesh.uv_layers.new()
    corner = np.array([loop.vertex_index for loop in mesh.loops])
    places.data.foreach_set("uv", np.stack([u.reshape(-1)[corner], v.reshape(-1)[corner]], -1).reshape(-1))
    sheet = bpy.data.objects.new("sheet", mesh)
    scene.collection.objects.link(sheet)
    paper, nodes, links = material("paper")
    picture = nodes.new("ShaderNodeTexImage")
    picture.image = bpy.data.images.load(str((out / f"print-{name}.png").resolve()))
    surface = nodes["Principled BSDF"]
    surface.inputs["Roughness"].default_value, surface.inputs["Specular IOR Level"].default_value = 0.9, 0.12
    links.new(picture.outputs["Color"], surface.inputs["Base Color"])
    links.new(picture.outputs["Alpha"], surface.inputs["Alpha"])
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value, grain.inputs["Detail"].default_value = 0.35, 8
    where = nodes.new("ShaderNodeTexCoord")
    links.new(where.outputs["Object"], grain.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.35, 0.8
    links.new(grain.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs[0], surface.inputs["Normal"])
    mesh.materials.append(paper)

    # A nail with a round head, and for the big one a star of brass.
    iron, nodes, _ = material("iron")
    shine = nodes["Principled BSDF"].inputs
    big = name == "big"
    shine["Base Color"].default_value = (1.0, 0.66, 0.22, 1) if big else (0.16, 0.14, 0.13, 1)
    shine["Metallic"].default_value, shine["Roughness"].default_value = 0.6 if big else 1, 0.35 if big else 0.42
    top = (0, high / 2 - 13, 3)
    if big:
        tips = [((15 if i % 2 == 0 else 6.6) * math.sin(math.pi * i / 5), (15 if i % 2 == 0 else 6.6) * math.cos(math.pi * i / 5)) for i in range(10)]
        star = bpy.data.meshes.new("star")
        star.from_pydata([(a, b, 0) for a, b in tips] + [(a * 0.96, b * 0.96, 1.2) for a, b in tips] + [(0, 0, 5)], [], [(i, (i + 1) % 10, 10 + (i + 1) % 10, 10 + i) for i in range(10)] + [(10 + i, 10 + (i + 1) % 10, 20) for i in range(10)])
        star.materials.append(iron)
        head = bpy.data.objects.new("star", star)
        scene.collection.objects.link(head)
        head.location, head.rotation_euler[2] = top, 0.1
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=3 if big else 5, location=(top[0], top[1], top[2] + (4 if big else 0)))
    head = bpy.context.object
    head.scale[2] = 0.55
    bpy.ops.object.shade_smooth()
    head.data.materials.append(iron)

    bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 0, 0))
    bpy.context.object.is_shadow_catcher = True

    scene.world = bpy.data.worlds.new("world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.95, 0.97, 1, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.42
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.angle, sun.color = 2.6, 0.16, (1, 0.95, 0.86)
    lamp = bpy.data.objects.new("sun", sun)
    scene.collection.objects.link(lamp)
    lamp.rotation_euler = Vector((0.55, -0.75, -1)).to_track_quat("-Z", "Y").to_euler()
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    camera.location = (0, 0, 500)
    camera.data.type, camera.data.ortho_scale, camera.data.clip_end = "ORTHO", max(wide, high) + 2 * EDGE, 1000
    scene.camera = camera
    scene.render.filepath = str(out / f"paper-{name}.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    for name in sys.argv[2:] or PAPERS:
        draw(name, Path(sys.argv[1]))
        print(name)
