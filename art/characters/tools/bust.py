"""Only the head and hair of a Hunter, for work on the face: python tools/bust.py nonna out.png --yaw 0,40,90 [--size 1024]"""
import argparse
import importlib
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "props")]
import bpy
import numpy as np
from PIL import Image

import assemble
import bare
import beard
import face
import hair
import head as game
import rig
import skel
from kit import build

p = argparse.ArgumentParser()
p.add_argument("who")
p.add_argument("out")
p.add_argument("--yaw", default="0,40")
p.add_argument("--pitch", type=float, default=2)
p.add_argument("--radius", type=float, default=0.155)
p.add_argument("--up", type=float, default=0, help="look this much higher than the eyes")
p.add_argument("--size", type=int, default=1024)
p.add_argument("--picture", default="700,780")
p.add_argument("--samples", type=int, default=16)
p.add_argument("--bald", action="store_true")
p.add_argument("--wear", action="store_true", help="with what hunters/<who>/headgear.py makes")
a = p.parse_args()
size = tuple(int(q) for q in a.picture.split(","))
look = importlib.import_module(f"hunters.{a.who}.body")
build.reset()
sc = bpy.context.scene
H = look.person()
B = skel.relaxed(H)
skin = None
if hasattr(look, "BODY_SKIN"):  # a bare body: show it down to the waist
    skin = bare.Skin(H, B)
    s_, ps, sm = assemble.sheets(skin=([skin.piece(lambda q, w: q[2] > B["thigh_l"][1][2] + 0.02, bare.painter(skin, **{**look.SKIN, **look.BODY_SKIN}))], a.size))["skin"]
    s_.data.materials.append(rig.material("skin", sm["color"], sm["normal"], sm["rough"], skin=True))
o, used, m, _ = game.head(H, a.size, B, lash=hair.lashes(H)[0], body=skin, **look.SKIN)
o.data.materials.append(rig.material("head", m["color"], m["normal"], m["rough"], skin=True))
eye, relief = face.sheet(game.eye_texture(**look.EYES))
wet = rig.material("eyes", eye, relief, rough=np.full(eye.shape[:2], 0.25, np.float32), coat=1.0)
for s in "lr":
    game.eyeball(H, s).data.materials.append(wet)
if not a.bald:
    mat = rig.material("hair", *beard.painted(look), hair=True, value=getattr(look, "HAIR_ROUGH", 0.42), one_sided=getattr(look, "HAIR_ONE_SIDED", False))
    for q in look.hair(H, m["P"], m["N"], m["mask"]):
        q.data.materials.append(mat)
        print(q.name, sum(len(f.vertices) - 2 for f in q.data.polygons), "triangles")
if a.wear:
    o, _, m = assemble.sheets(hat=(importlib.import_module(f"hunters.{a.who}.headgear").pieces(H), a.size))["hat"]
    o.data.materials.append(rig.material("hat", m["color"], m["normal"], m["rough"], m.get("metal")))
beard.one_way()
build.stage(sc)
sc.cycles.transparent_max_bounces = 48  # many layers of hair
c = (H.joint("l-eye") + H.joint("r-eye")) / 2
yaws = [float(q) for q in a.yaw.split(",")]
sheet = Image.new("RGB", (size[0] * len(yaws), size[1]))
with tempfile.TemporaryDirectory() as tmp:
    for i, y in enumerate(yaws):
        f = os.path.join(tmp, f"{i}.png")
        build.shot(sc, f, (0, c[1] + 0.07, c[2] - 0.02 + a.up), a.radius, size, a.samples, y, a.pitch, 85)
        sheet.paste(Image.open(f).convert("RGB"), (size[0] * i, 0))
sheet.save(a.out)
