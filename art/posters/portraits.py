"""The Props on the wanted posters, drawn in ink like the engravings on old ones. Needs Blender as a Python module.

    python portraits.py out              # Or only some: python portraits.py out pistol big-hide
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image
from scipy.ndimage import gaussian_filter as soft
from scipy.ndimage import sobel

PROPS = Path(__file__).resolve().parents[2] / "content/props"
INK = (43, 29, 22)
WIDE, HIGH = 408, 312  # Of a finished one. A big one is drawn larger.
# Who is on which poster, in the order of poster_table() in game/progress/posters.cpp: the Prop, how far it is turned in
# degrees, and how large it is. The first ten are on small posters.
WANTED = {
    "pistol": ("gulch/whiskey-bottle", 20, 1), "hide": ("village/laundry-basket", 30, 1), "catch": ("gulch/cowboy-boot", -62, 1), "decoys": ("workshop/rocking-horse", -58, 1),
    "frenzy": ("village/hand-bell", 24, 1), "escape": ("harbor/rum-cask", 32, 1), "help": ("gulch/banjo", 12, 1), "tiny": ("workshop/rubber-duck", -12, 0.92),
    "melee": ("gulch/potted-cactus", 15, 1), "match": ("baths/club-trophy", 20, 1),
    "big-rounds": ("harbor/treasure-chest", 32, 1), "big-catch": ("workshop/nutcracker", 28, 1), "big-hide": ("gulch/iron-safe", 30, 1),
    "big-matches": ("harbor/deck-cannon", 48, 1), "big-survive": ("lido/gramophone", 32, 1),
}


def light(x, y, z, size, power):
    data = bpy.data.lights.new("light", "AREA")
    data.size, data.energy = size, power
    one = bpy.data.objects.new("light", data)
    bpy.context.scene.collection.objects.link(one)
    one.location = (x, y, z)
    one.rotation_euler = (-Vector((x, y, z))).to_track_quat("-Z", "Y").to_euler()


def fill(camera, look, points, large):
    """Points the camera so that all of it is seen, in the middle and as large as there is room."""
    look = np.array(look)
    at = points @ look[:3, :3].T + look[:3, 3]
    x, y = at[:, 0] / -at[:, 2], at[:, 1] / -at[:, 2]
    wide, high = x.max() - x.min(), y.max() - y.min()
    whole = max(wide, high * WIDE / HIGH) * 1.05 / large
    camera.lens_unit, camera.angle = "FOV", 2 * math.atan(whole / 2)
    camera.shift_x, camera.shift_y = (x.max() + x.min()) / 2 / whole, (y.max() + y.min()) / 2 / whole


def draw(name: str, path: Path, wide: int) -> None:
    """The Prop in its own colours, with the light from one side."""
    file, turn, large = WANTED[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising = "CYCLES", 20, True
    scene.render.film_transparent, scene.view_settings.view_transform = True, "Standard"
    scene.render.resolution_x, scene.render.resolution_y = wide, wide * HIGH // WIDE
    scene.world = bpy.data.worlds.new("world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.30
    bpy.ops.import_scene.gltf(filepath=str(PROPS / f"{file}.glb"))
    meshes = []
    for one in list(bpy.data.objects):
        if one.type == "MESH" and not one.name.startswith("collision"):
            meshes.append(one)
        elif one.type == "MESH":
            bpy.data.objects.remove(one)
    bpy.context.view_layer.update()
    around = Matrix.Rotation(math.radians(turn), 4, "Z")
    at = np.array([around @ one.matrix_world @ v.co for one in meshes for v in one.data.vertices])
    low, high = at.min(0), at.max(0)
    size = 2 / max(high[2] - low[2], (high[0] - low[0]) * HIGH / WIDE)
    place = Matrix.Scale(size, 4) @ Matrix.Translation(-Vector((low + high) / 2)) @ around
    for one in meshes:
        whole = place @ one.matrix_world
        one.parent, one.matrix_world = None, whole
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    camera.location = (0, -9, 2.6)
    camera.rotation_euler = (-camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    fill(camera.data, camera.matrix_basis.inverted(), np.concatenate([[tuple(one.matrix_world @ v.co) for v in one.data.vertices] for one in meshes]), large)
    light(-4, -4, 5, 1.6, 620), light(5, -2, 1.5, 2, 60)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def engrave(path: Path, spacing: float) -> Image.Image:
    """Lines that swell where it is dark, a second set across them in the shadows, and an outline."""
    picture = np.asarray(Image.open(path).convert("RGBA")).astype(float) / 255
    inside = picture[..., 3]
    grey = (picture[..., :3] @ [0.30, 0.55, 0.15]) * inside + (1 - inside)
    body = inside > 0.5
    low, high = np.percentile(grey[body], [3, 97])
    tone = np.clip((grey - low) / (high - low), 0, 1) ** 0.85
    tone = np.clip(tone + 0.9 * (tone - soft(tone, 5)), 0, 1)
    rows, columns = np.mgrid[0:tone.shape[0], 0:tone.shape[1]].astype(float)
    bend = soft(tone, 7) * spacing * 2.4  # They follow the shape a little.

    def lines(angle, dark):
        along = (columns * math.sin(angle) + rows * math.cos(angle) + bend) / spacing
        wave = np.abs((along % 1) - 0.5) * 2  # 0 in the middle of a line.
        return np.clip((dark - wave) * spacing * 0.5 + 0.5, 0, 1) * (dark > 0.03)

    dark = 1 - tone
    ink = np.maximum(lines(0.42, np.clip(dark * 1.08 - 0.06, 0, 0.94)), lines(-0.75, np.clip(dark * 1.5 - 0.86, 0, 0.6)))
    edge = np.hypot(sobel(soft(tone, 0.8), 0), sobel(soft(tone, 0.8), 1))
    ink = np.maximum(ink, np.clip(edge * 0.55 - 0.45, 0, 1)) * inside
    rim = np.clip(np.hypot(sobel(soft(inside, 0.9), 0), sobel(soft(inside, 0.9), 1)) * 0.9 - 0.3, 0, 1)
    ink = np.maximum(ink, rim)
    out = np.zeros((*ink.shape, 4))
    out[..., :3], out[..., 3] = INK, np.clip(ink, 0, 1) * 235
    return Image.fromarray(out.round().astype("uint8"))


if __name__ == "__main__":
    out = Path(sys.argv[1])
    for name in sys.argv[2:] or WANTED:
        big = name.startswith("big-")
        wide = WIDE * 4 // 3 if big else WIDE
        draw(name, out / f"prop-{name}.png", wide * 2)
        engrave(out / f"prop-{name}.png", 9.5).resize((wide, wide * HIGH // WIDE), Image.LANCZOS).save(out / f"portrait-{name}.png")
        print(name)
