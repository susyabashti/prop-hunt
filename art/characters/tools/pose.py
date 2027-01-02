"""Look at Hunters as the game gets them, next to each other, in any clip and with a weapon in their hands.

python tools/pose.py out.jpg build/characters/marshal.glb,build/characters/nonna.glb --yaw 0,60,180
python tools/pose.py out.jpg build/characters/marshal.glb --moves marshal-moves.glb --clip stand+ready-ak-47 --gun content/weapons/carried/ak-47.glb

Clips joined by + lie on top of each other, as in the game: the last one that moves a bone wins."""
import argparse
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path += [os.path.join(os.path.dirname(HERE), "fabrics"), os.path.join(os.path.dirname(HERE), "props"), os.path.join(HERE, "moves"), HERE]
import bpy
import numpy as np
from mathutils import Matrix
from PIL import Image

import beard
import draw
from kit import build
from posing import bindings, gltf, places, with_helpers

p = argparse.ArgumentParser()
p.add_argument("out")
p.add_argument("models")
p.add_argument("--yaw", default="0")
p.add_argument("--pitch", type=float, default=3)
p.add_argument("--at", default="0,0,0.95")
p.add_argument("--radius", type=float, default=1.0)
p.add_argument("--size", default="460,720")
p.add_argument("--samples", type=int, default=12)
p.add_argument("--moves", help="one file with clips for each model")
p.add_argument("--clip", default="idle", help="one for all models, or one for each")
p.add_argument("--seconds", type=float, default=0, help="how far into the clip")
p.add_argument("--gun")
a = p.parse_args()


def bring(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    draw.dress(path)
    beard.one_way()
    return [o for o in bpy.data.objects if o not in before]


UPRIGHT = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])  # the game's space to Blender's


def hold(rig, model, at):
    """Put the skeleton where the clips have it."""
    if rig.animation_data:
        rig.animation_data_clear()
    B = bindings(model)
    want = {n: UPRIGHT @ at[n] @ m @ UPRIGHT.T @ np.array(rig.matrix_world @ rig.data.bones[n].matrix_local) for n, m in B.items() if n in rig.pose.bones}
    back = np.linalg.inv(np.array(rig.matrix_world))
    for b in rig.pose.bones:  # parents come first
        if b.name in want:
            b.matrix = Matrix((back @ want[b.name]).tolist())
            bpy.context.view_layer.update()




def gone(path, name, t):
    """Which magazines nobody sees at that moment of a clip, as the game has it."""
    at = {e["name"]: e["time"] for e in gltf.clip(*gltf.read(path), name)[1].get("events", [])}
    back = at.get("swap", at.get("pouch", 0))
    return dict(feed=at.get("magazine-drop", 99) <= t < back, spare=not at.get("spare", 99) <= t < back)


size = tuple(int(q) for q in a.size.split(","))
models, yaws, clips = a.models.split(","), [float(q) for q in a.yaw.split(",")], a.clip.split(",")
moves = a.moves.split(",") if a.moves else [None] * len(models)
sheet = Image.new("RGB", (size[0] * len(models), size[1] * len(yaws)))
with tempfile.TemporaryDirectory() as tmp:
    for i, path in enumerate(models):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        rig = next(o for o in bring(path) if o.type == "ARMATURE")
        at = places(moves[i] or path, clips[i % len(clips)].split("+"), a.seconds)
        at = with_helpers(at, path)
        sc.frame_set(1)
        hold(rig, path, at)
        if a.gun:
            carried = bring(a.gun)
            for m in {m for o in carried if o.type == "MESH" for m in o.data.materials if m and m.name.startswith("finish")}:
                # The game paints it. Here it only has to be dark.
                next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.03, 0.03, 0.033, 1)
            bpy.context.view_layer.update()
            rest = {o: o.matrix_world.copy() for o in carried}
            for o in sorted(carried, key=lambda o: o.parent is not None):  # Magazine and bolt hang on the weapon, and move on it.
                if o.parent is None or (o.name in ("feed", "action", "spare") and o.name in at):
                    o.matrix_world = Matrix((UPRIGHT @ at[o.name if o.parent and o.name in at else "weapon"] @ UPRIGHT.T).tolist()) @ rest[o]
                    bpy.context.view_layer.update()
                if o.name in ("feed", "spare"):
                    o.hide_render = gone(moves[i] or path, clips[i % len(clips)].split("+")[-1], a.seconds)[o.name]
        for o in bpy.data.objects:  # the importer's own shapes for bones
            o.hide_render = o.name.startswith("Icosphere")
        build.stage(sc)
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.transparent_max_bounces = 48  # many layers of hair
        for k, y in enumerate(yaws):
            f = os.path.join(tmp, "shot.png")
            build.shot(sc, f, tuple(float(q) for q in a.at.split(",")), a.radius, size, a.samples, y, a.pitch, 85)
            sheet.paste(Image.open(f).convert("RGB"), (size[0] * i, size[1] * k))
sheet.save(a.out, quality=92)
