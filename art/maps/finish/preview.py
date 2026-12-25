"""Pictures of a finished map, in the light of the approved art book, with some of its props standing in it.

    python art/maps/finish/preview.py village MAP.glb OUT [view ...]

SCALE and SPP in the environment make quick, small pictures.
"""
import importlib
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(HERE, "..", "..", "props")]

import bpy  # noqa: E402
from kit import build, setting  # noqa: E402
from settings.render import finish  # noqa: E402

sys.path.insert(0, os.path.dirname(HERE))  # The maps, before the folders of props that have the same names.

VIEWS = {  # Eye, what it looks at, both in the map's own metres, and the lens in mm.
    "village": {
        "square": ((8.8, 2.0, 1.5), (-3.0, 2.3, -5.0), 18), "tavern": ((2.5, 1.62, 3.6), (-9.5, 2.3, -1.2), 24), "arcade": ((-3.6, 1.62, 1.0), (-2.0, 2.4, -11.0), 22),
        "bakery": ((1.4, 1.62, 3.0), (12.0, 2.2, -4.0), 24), "lane": ((-8.5, -1.4, 14.6), (4.0, -1.2, 11.5), 22), "sea": ((-1.0, 5.0, -12.2), (2.0, .5, 14.0), 20),
        "taproom": ((-11.0, 1.62, 4.6), (-19.0, 1.2, -.4), 18), "cellar": ((-11.0, -1.4, 9.6), (-18.5, -2.0, -.5), 18), "loft": ((-10.6, 5.0, 4.6), (-18.0, 4.2, -1.0), 18),
        "alley": ((8.4, 1.62, -16.2), (-6.0, 2.3, -17.0), 22), "court": ((11.0, 1.62, -17.0), (17.5, 1.9, -9.8), 20), "potter": ((13.0, 1.62, 9.6), (19.0, 1.5, 2.0), 20),
        "yard": ((-13.0, 1.62, -14.0), (-18.0, 1.8, -8.0), 20), "roof": ((13.0, 5.0, -1.2), (18.0, 4.3, -8.0), 20), "gallery": ((-11.0, 5.0, -12.0), (6.0, 4.6, -13.2), 20),
        "wash": ((4.2, -1.4, 9.4), (9.0, -2.2, 3.6), 18), "above": ((24, 26, 27), (-1, 0, -2), 30), "cobbles": ((-2.2, 1.5, 3.0), (-.6, 0, 1.0), 40), "terrace": ((-10.2, 1.62, 9.9), (-17.0, 1.2, 6.2), 20),
        "bakehouse": ((17.3, 1.62, -1.2), (19.4, 1.1, -6.2), 18), "fountain": ((-2.4, 1.5, 2.2), (1.2, 1.0, -1.2), 30), "flowers": ((-7.0, 2.0, 4.6), (-9.5, 1.3, 4.2), 40),
        "eaves": ((-7.2, 4.6, 5.2), (-9.5, 5.6, 2.2), 30), "stalls": ((-1.8, 1.62, -3.4), (-6.5, 1.2, -6.0), 26)}}


def turned(p):
    return p[0], -p[2], p[1]


def main(name, model, out, wanted):
    layout = importlib.import_module(name).build()
    s = build.reset()
    bpy.ops.import_scene.gltf(filepath=model)
    # Props stand where a round could put them.
    folder = os.path.join(ROOT, "content", "props", name)
    q = random.Random(4)
    props = json.load(open(os.path.join(folder, "props.json")))["props"]
    places = {}
    for spot in layout.spots:
        fits = [p for p in props if p["tier"] in spot["tiers"]]
        p = q.choice(fits)
        x, y, z = spot["at"]
        places.setdefault(p["id"], []).append((*turned((x, y - .35, z)), -spot["yaw"] + q.uniform(-20, 20)))
        if min(spot["tiers"]) < 3 and q.random() < .8:
            a, t = q.uniform(0, 6.28), q.choice([p for p in props if p["tier"] == 3])
            places.setdefault(t["id"], []).append((*turned((x + 1.0 * math.cos(a), y - .35, z + 1.0 * math.sin(a))), q.uniform(0, 360)))
    if not os.environ.get("BARE"):
        for slug, where in places.items():
            setting.load_prop(os.path.join(folder, slug + ".glb"), where)
    setting.light(s, azimuth=180 - layout.sun_heading, clouds=(.35, .2, 0))
    for l in layout.lamps:
        data = bpy.data.lights.new("lamp", "POINT")
        data.energy, data.shadow_soft_size = 26 * l["strength"] * (l["radius"] / 5) ** 2, .06
        data.color = [((int(l["colour"][i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 for i in (1, 3, 5)]
        ob = bpy.data.objects.new("lamp", data)
        ob.location = turned(l["at"])
        ob.visible_shadow = True
        s.collection.objects.link(ob)
    for o in bpy.data.objects:  # Lamp glass must not hold its own light in.
        if o.type == "MESH" and any(m and m.name.split(".")[0] in ("glow", "flame", "ember") for m in o.data.materials):
            o.visible_shadow = False
    scale, spp = float(os.environ.get("SCALE", 1)), int(os.environ.get("SPP", 48))
    os.makedirs(out, exist_ok=True)
    for view in wanted or VIEWS[name]:
        eye, at, lens = VIEWS[name][view]
        dim = {"taproom": 2.3, "cellar": 2.4, "loft": 1.4, "wash": 1.8, "bakehouse": 2.6, "potter": .5}.get(view, 0)
        setting.picture(s, "/tmp/preview.png" if not os.environ.get("TAG") else f"/tmp/preview{os.environ['TAG']}.png", turned(eye), turned(at), lens, (int(1600 * scale), int(900 * scale)), spp, .75 + dim)
        finish(s.render.filepath, os.path.join(out, view + ".webp"))
        print("view", view, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
