"""Look at a finished Hunter: python tools/show.py marshal out.png --yaw 0,90 --at 0,0,0.95 --radius 1 [--gun ak.glb] [--face laugh] [--flat | --plain]"""
import argparse
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools"), os.path.join(os.path.dirname(HERE), "props"), os.path.join(os.path.dirname(HERE), "fabrics")]
import bpy
from PIL import Image

import draw
import where
from kit import build

p = argparse.ArgumentParser()
p.add_argument("who")
p.add_argument("out")
p.add_argument("--yaw", default="0")
p.add_argument("--pitch", type=float, default=3)
p.add_argument("--at", default="0,0,0.95")
p.add_argument("--radius", type=float, default=1.0)
p.add_argument("--size", default="600,900")
p.add_argument("--samples", type=int, default=24)
p.add_argument("--gun")
p.add_argument("--face")
p.add_argument("--flat", action="store_true", help="colours only, no light")
p.add_argument("--plain", action="store_true", help="light only, no colours")
a = p.parse_args()
size = tuple(int(q) for q in a.size.split(","))
bpy.ops.wm.open_mainfile(filepath=where.out(a.who + ".blend"))
if not a.plain:
    draw.dress(where.out(a.who + ".glb"))
sc = bpy.context.scene
ao = bpy.data.objects[a.who]
sc.frame_set(1)
if a.gun:
    import hold
    ao.animation_data_clear()
    hold.ready(ao, a.gun)
if a.face:
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.shape_keys:
            o.data.shape_keys.animation_data_clear()
            o.data.shape_keys.key_blocks[a.face].value = 1
for m in bpy.data.materials if a.flat or a.plain else ():
    t = m.node_tree
    if a.flat:
        c = next((n for n in t.nodes if n.type == "TEX_IMAGE" and n.image.name.endswith("-color")), None)
        if c:
            e = t.nodes.new("ShaderNodeEmission")
            t.links.new(c.outputs[0], e.inputs[0])
            t.links.new(e.outputs[0], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
    else:
        b = t.nodes["Principled BSDF"].inputs["Base Color"]
        for l in list(b.links):
            t.links.remove(l)
        b.default_value = (.5, .5, .5, 1)
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
build.stage(sc)
sc.cycles.transparent_max_bounces = 48  # many layers of hair
yaws = [float(q) for q in a.yaw.split(",")]
sheet = Image.new("RGB", (size[0] * len(yaws), size[1]))
with tempfile.TemporaryDirectory() as tmp:
    for i, y in enumerate(yaws):
        f = os.path.join(tmp, f"{i}.png")
        build.shot(sc, f, tuple(float(q) for q in a.at.split(",")), a.radius, size, a.samples, y, a.pitch, 85)
        sheet.paste(Image.open(f).convert("RGB"), (size[0] * i, 0))
sheet.save(a.out)
