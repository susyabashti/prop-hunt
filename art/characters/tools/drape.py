"""Look at draped clothes before they are cut and painted: python tools/drape.py nonna out.png --yaw 0,90,180 [--pieces skirt,apron]"""
import argparse
import importlib
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "props")]
import bpy
from PIL import Image

import cloth
import skel
import where
from kit import build

p = argparse.ArgumentParser()
p.add_argument("who")
p.add_argument("out")
p.add_argument("--pieces")
p.add_argument("--yaw", default="0,90,180")
p.add_argument("--pitch", type=float, default=5)
p.add_argument("--at", default="0,0,0.8")
p.add_argument("--radius", type=float, default=0.85)
p.add_argument("--picture", default="520,800")
p.add_argument("--samples", type=int, default=8)
a = p.parse_args()
size = tuple(int(q) for q in a.picture.split(","))
build.reset()
H = importlib.import_module(f"hunters.{a.who}.body").person()
skel.relaxed(H)
folder = os.path.dirname(where.out(a.who, "clothes", "x"))
names = a.pieces.split(",") if a.pieces else sorted(f[:-4] for f in os.listdir(folder) if f.endswith(".npz"))
colours = [(.55, .33, .24), (.10, .16, .42), (.62, .56, .42), (.62, .10, .05), (.60, .42, .05), (.12, .20, .08), (.25, .08, .30), (.35, .20, .10), (.3, .3, .3)]
x, F, _ = cloth.surface(H, 1)
for i, (k, d) in enumerate([("body", dict(x=x, F=F)), *((k, where.load(a.who, k)) for k in names)]):
    o = cloth.obj(k, d["x"], d["F"])
    m = bpy.data.materials.new(k)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*colours[i % len(colours)], 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    o.data.materials.append(m)
sc = bpy.context.scene
build.stage(sc)
yaws = [float(q) for q in a.yaw.split(",")]
sheet = Image.new("RGB", (size[0] * len(yaws), size[1]))
with tempfile.TemporaryDirectory() as tmp:
    for i, y in enumerate(yaws):
        f = os.path.join(tmp, f"{i}.png")
        build.shot(sc, f, tuple(float(q) for q in a.at.split(",")), a.radius, size, a.samples, y, a.pitch, 85)
        sheet.paste(Image.open(f).convert("RGB"), (size[0] * i, 0))
sheet.save(a.out)
