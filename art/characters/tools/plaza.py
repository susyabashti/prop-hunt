"""A Hunter in the approved plaza among the approved props, holding a weapon.

python tools/plaza.py marshal out.png --gun ak.glb --spot=-2.5,0.2,-38 --eye=-2.95,-2.75,1.25 --look=-2,2.2,0.93 --lens 31 --skip copper-washbasin"""
import argparse
import importlib
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools"), os.path.join(os.path.dirname(HERE), "props")]
import bpy
from mathutils import Matrix

import hold
import where
from kit import build, setting

three = lambda s: tuple(float(q) for q in s.split(","))
p = argparse.ArgumentParser()
p.add_argument("who")
p.add_argument("out")
p.add_argument("--gun", required=True)
p.add_argument("--spot", type=three, required=True, help="x, y, degrees")
p.add_argument("--eye", type=three, required=True)
p.add_argument("--look", type=three, required=True)
p.add_argument("--lens", type=float, default=35)
p.add_argument("--size", default="1500,940")
p.add_argument("--samples", type=int, default=28)
p.add_argument("--exposure", type=float, default=0.6)
p.add_argument("--skip", default="", help="props that stand right in front of the camera")
a = p.parse_args()
s = build.reset()
plaza = importlib.import_module("settings.plaza")
for make in plaza.GROUPS:
    make()
for slug, places in plaza.PLACES.items():
    f = os.path.join(where.REPO, "content", "props", plaza.MAP, slug + ".glb")
    if slug not in a.skip.split(",") and os.path.exists(f):
        setting.load_prop(f, places)
plaza.light(s)
with bpy.data.libraries.load(where.out(a.who + ".blend")) as (src, dst):
    dst.objects = list(src.objects)
for o in dst.objects:
    s.collection.objects.link(o)
ao = bpy.data.objects[a.who]
s.frame_set(1)
ao.animation_data_clear()
gun = hold.ready(ao, a.gun)
M = Matrix.Translation((a.spot[0], a.spot[1], 0)) @ Matrix.Rotation(math.radians(a.spot[2]), 4, "Z")
gun["root"].matrix_world = M @ gun["root"].matrix_world
ao.matrix_world = M
s.cycles.transparent_max_bounces = 48
setting.picture(s, a.out, a.eye, a.look, a.lens, tuple(int(q) for q in a.size.split(",")), a.samples, a.exposure)
