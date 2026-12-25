"""Make the finished model of a map: python art/maps/finish/make.py village SHEETS [OUT]

SHEETS is the folder that sheets.py filled. Everything is sorted into squares of 8 metres on each storey, with one
piece for each material in a square, so that the game can skip what is out of view.
"""
import importlib
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from glb import Glb  # noqa: E402

FINISH = dict(village="plaza", workshop="attic", harbor="pier")
STOREYS = dict(village=(-.36, 3.04), workshop=(-.36, 3.04), harbor=(-.36, 3.04))
SQUARE = 8.0
SHINY = {"plaster:ice": .22, "sand:wet": .09}  # How rough these are, as a part of what their sheet says.
CUTOUTS = dict(foliage=.45, net=.3)  # Sheets with holes, and how solid a dot must be to be drawn.
SHEETS = ("cobbles", "flags", "masonry", "brick", "planks", "boards", "paving", "plaster", "details", "toys", "metal", "fabric", "stone", "clay", "cloth", "foliage", "siding", "pier", "sand", "wharf", "net")


def linear(c):
    v = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


PLASTER = linear("#efe3cc")
WALLS = dict(cream="#ead9b8", rose="#dfae96", ochre="#dfae74", apricot="#e8c294", tan="#dcc49c", sage="#b9c0a0", blue="#a9bcc0")
TINTS = {"cobbles": (1.10, 1.03, .95), "cobbles:dark": (.80, .76, .74), "planks:dark": (.62, .52, .46), "planks:warm": (.95, .84, .74),
         "paving:warm": (1.04, .98, .90), "pier:warm": (1.10, 1.0, .88), "plaster:ice": (.62, .98, 1.16), "sand:wet": (.42, .45, .46), **{"plaster:" + k: linear(c) / PLASTER for k, c in WALLS.items()}}
PLAIN = {  # Colour, roughness, metal, and light given off.
    "glow": ("#ffcf86", .5, 0, ("#ffae4a", 5.0)), "pane": ("#2f4a63", .10, 0, None), "ember": ("#5a1e0c", .9, 0, ("#ff5a14", 3.0)), "flame": ("#ffb04a", .8, 0, ("#ff9430", 7.0)),
    "soot": ("#2b2522", .95, 0, None), "soil": ("#5b3f2c", .95, 0, None), "linen": ("#eee4cf", .9, 0, None), "crust": ("#c98a45", .75, 0, None), "cutwood": ("#d2a873", .85, 0, None),
    "leafcore": ("#38502a", .9, 0, None), "dial": ("#efe2c4", .35, 0, None), "water": ("#3f8a8e", .04, 0, None), "sea": ("#2f7288", .16, 0, None), "puddle": ("#4a4438", .03, 0, None),"crushed ice": ("#dcebee", .35, 0, None),
    "far:land": ("#8d8a5e", .95, 0, None), "far:roof": ("#bd7a58", .9, 0, None), "far:hill": ("#8f9a80", 1, 0, None), "far:haze": ("#a3adad", 1, 0, None)}


def materials(g, sheets, used):
    out = {}
    for name in sorted(used):
        sheet = "foliage" if name == "Grass" else name.split(":")[0]  # The game sways whatever is called Grass.
        if sheet in SHEETS:
            files = [f"{sheets}/{sheet}-{what}.webp" for what in ("colour", "normal", "orm")]
            more = dict(alphaMode="MASK", alphaCutoff=CUTOUTS[sheet], doubleSided=True) if sheet in CUTOUTS else {}
            out[name] = g.material(name, (*TINTS.get(name, (1, 1, 1)), 1), SHINY.get(name, 1), 1, files, **more)
        elif name == "fall":
            out[name] = g.material(name, (.80, .93, .92, .45), .05, 0, alphaMode="BLEND")
        elif name == "clear":  # Glass in a window. The sun shines through whatever is see-through.
            out[name] = g.material(name, (.86, .93, .92, .10), .04, 0, alphaMode="BLEND")
        else:
            c, rough, metal, light = PLAIN[name]
            more = {}
            if light:
                more = dict(emissiveFactor=[round(float(v), 4) for v in linear(light[0])], extensions=dict(KHR_materials_emissive_strength=dict(emissiveStrength=light[1])))
            out[name] = g.material(name, (*linear(c), 1), rough, metal, **more)
    return out


def main(name, sheets, out):
    f = importlib.import_module(FINISH[name]).build(importlib.import_module(name).build())
    low, up = STOREYS[name]
    groups = defaultdict(list)
    for mat, p, n, uv, t in f.mesh.pieces():
        mid = (p.min(0) + p.max(0)) / 2
        far = abs(mid[0]) > 27 or mid[2] > 21 or mid[2] < -24
        square = ("far", 0, 0) if far else (int(mid[1] > low) + int(mid[1] > up), int((mid[0] + 60) // SQUARE), int((mid[2] + 60) // SQUARE))
        floor = 0.0
        if mat == "Grass":  # The game bends grass by its height above the ground, so its own zero lies on its floor.
            floor = round(float(p[:, 1].min()) + .004, 2)
            square = (f"at {floor}", *square[1:])
        groups[square, mat].append((p - (0, floor, 0), n, uv, t))
    g = Glb()
    made = materials(g, sheets, {m for _, m in groups})
    count, corners, per = 0, 0, defaultdict(int)
    for (square, mat), pieces in sorted(groups.items(), key=lambda i: (str(i[0][0]), i[0][1])):
        first, tri = 0, []
        for p, _, _, t in pieces:
            tri.append(t + first)
            first += len(p)
        p, n, uv = (np.concatenate([q[i] for q in pieces]) for i in range(3))
        assert np.isfinite(p).all() and np.isfinite(uv).all() and np.isfinite(n).all(), (square, mat)
        t = np.concatenate(tri)
        uv = uv - np.floor(uv.min(0))
        title = f"{mat} {' '.join(map(str, square))}"
        g.node(title, g.mesh(title, [g.part(p, n, t, made[mat], uv)]), (0, float(square[0][3:]) if mat == "Grass" else 0, 0))
        count += len(t)
        corners += len(p)
        per[mat] += len(t)
    g.write(out)
    print(f"{name}: {count:,} triangles, {corners:,} corners, {len(groups)} pieces, {len(made)} materials, {os.path.getsize(out) / 1e6:.1f} MB")
    print("  " + ", ".join(f"{m} {c:,}" for m, c in sorted(per.items(), key=lambda i: -i[1])))


if __name__ == "__main__":
    name, sheets = sys.argv[1:3]
    main(name, sheets, sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "..", "..", "..", "content", "maps", name, "map.glb"))
