"""Pictures of the small loose things lying in the finished maps, for the review page.

    python art/props/settings/loose.py village --out PAGE/img [view ...] [--root CHECKOUT]

It uses the maps' own light, so it needs the finished map.glb. A few props stand on their spots for company.
"""
import argparse
import importlib
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../.."))

VIEWS = {  # Eye and what it looks at, in the map's metres, the lens in mm, and how much longer the picture is lit.
    "village": {"stall": ((-2.8, 1.10, -3.3), (-4.2, .10, -5.0), 24, 0), "terrace": ((-11.6, .95, 7.95), (-12.95, .02, 6.85), 24, .7)},
    "workshop": {"castle": ((-.70, 1.15, 3.55), (-1.75, .08, 4.75), 22, 2.0), "sewing": ((-12.8, 1.60, 7.9), (-13.8, .86, 6.95), 26, 2.4)},
    "harbor": {"taproom": ((-3.95, 1.40, -1.75), (-5.2, .78, -2.7), 24, 2.0), "cabin": ((-3.45, 2.55, 7.75), (-4.0, 1.88, 8.68), 28, 2.2)},
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map", choices=VIEWS)
    ap.add_argument("views", nargs="*")
    ap.add_argument("--out", required=True)
    ap.add_argument("--root", default=ROOT, help="the checkout whose maps are used")
    ap.add_argument("--model", help="the finished map, if it is not in content/maps")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--spp", type=int, default=40)
    a = ap.parse_args()
    sys.path[:0] = [os.path.join(a.root, "art/maps/finish"), os.path.join(a.root, "art/maps"), os.path.dirname(HERE)]
    import bpy
    from mathutils import Euler, Matrix, Quaternion
    preview = importlib.import_module("preview")
    from kit import build, setting
    from settings.render import finish

    # The maps and the props have files of the same names. The layout is the one with a build().
    sys.path.insert(0, os.path.join(a.root, "art/maps"))
    sys.modules.pop(a.map, None)
    layout = importlib.import_module(a.map).build()
    s = build.reset()
    bpy.ops.import_scene.gltf(filepath=a.model or os.path.join(a.root, "content/maps", a.map, "map.glb"))
    for m in bpy.data.materials:
        if m.use_nodes and m.name not in ("foliage", "Grass", "clear", "fall", "net"):
            preview.from_the_front(m)

    views = a.views or list(VIEWS[a.map])
    looked = [VIEWS[a.map][v][1] for v in views]
    folder, q = os.path.join(ROOT, "content/props", a.map), random.Random(7)
    props = json.load(open(os.path.join(folder, "props.json")))["props"]
    places = {}
    for spot in layout.spots:
        x, y, z = spot["at"]
        if min(abs(x - t[0]) + abs(z - t[2]) + 3 * abs(y - .35 - t[1]) for t in looked) < 9:
            p = q.choice([p for p in props if p["tier"] in spot["tiers"]])
            places.setdefault(p["id"], []).append((*preview.turned((x, y - .35, z)), -spot["yaw"] + q.uniform(-20, 20)))
    for slug, where in places.items():
        setting.load_prop(os.path.join(folder, slug + ".glb"), where)

    up = Matrix.Rotation(1.5707963, 4, "X")   # From the game's axes to Blender's.
    copies = {}
    for t in json.load(open(os.path.join(ROOT, "content/maps", a.map, "clutter.json")))["things"]:
        if t["id"] not in copies:
            copies[t["id"]] = setting.load_prop(os.path.join(ROOT, "content/clutter", t["id"] + ".glb"), [(0, 0, 0, 0)])[0]
            copies[t["id"]].parent.location.z = -99
        x, y, z, w = t.get("turn", (0, 0, 0, 1))
        turn = Quaternion((w, x, y, z)).to_matrix().to_4x4() if "turn" in t else Euler((0, t["yaw"] * 3.14159265 / 180, 0)).to_matrix().to_4x4()
        c = copies[t["id"]].copy()
        s.collection.objects.link(c)
        c.parent = None
        c.matrix_world = up @ Matrix.Translation(t["at"]) @ turn @ up.inverted()

    setting.light(s, azimuth=180 - layout.sun_heading, clouds=(.35, .2, 0))
    for l in layout.lamps:
        data = bpy.data.lights.new("lamp", "POINT")
        data.energy, data.shadow_soft_size = 26 * l["strength"] * (l["radius"] / 5) ** 2, .06
        data.color = [((int(l["colour"][i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 for i in (1, 3, 5)]
        ob = bpy.data.objects.new("lamp", data)
        ob.location = preview.turned(l["at"])
        s.collection.objects.link(ob)
    for o in bpy.data.objects:   # Lamp glass must not hold its own light in.
        if o.type == "MESH" and any(m and m.name.split(".")[0] in ("glow", "flame", "ember", "clear") for m in o.data.materials):
            o.visible_shadow = False
    if a.map != "village":
        s.cycles.use_fast_gi, s.cycles.fast_gi_method, s.cycles.ao_bounces_render = True, "ADD", 2
        s.world.light_settings.ao_factor, s.world.light_settings.distance = .10, 2.5
    os.makedirs(a.out, exist_ok=True)
    for v in views:
        eye, at, lens, dim = VIEWS[a.map][v]
        png = os.path.join(a.out, f"{a.map}-{v}.png")
        setting.picture(s, png, preview.turned(eye), preview.turned(at), lens, (int(1600 * a.scale), int(900 * a.scale)), a.spp, .75 + dim)
        finish(png, os.path.join(a.out, f"small-{a.map}-{v}.webp"))
        os.remove(png)
        print("picture", a.map, v, flush=True)


if __name__ == "__main__":
    main()
