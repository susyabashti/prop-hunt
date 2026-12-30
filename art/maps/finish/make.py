"""Make the finished model of a map: python art/maps/finish/make.py village SHEETS [OUT]

SHEETS is the folder that sheets.py filled. Everything is sorted into squares on each storey, with one
piece for each material in a square, so that the game can skip what is out of view. Wheels that turn are apart.
"""
import importlib
import os
import sys
import tempfile
from collections import defaultdict

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import puddles  # noqa: E402
from glb import Glb  # noqa: E402

FINISH = dict(village="plaza", workshop="attic", harbor="pier", kitchen="scullery", gulch="town", baths="bathhouse", layover="glacier", lido="seaside")
STOREYS = dict(village=(-.36, 3.04), workshop=(-.36, 3.04), harbor=(-.36, 3.04), kitchen=(4.9, 12.7), gulch=(-.36, 3.04), baths=(-.36, 3.04), layover=(-.36, 3.04), lido=(-.36, 3.04))
SQUARE = dict(kitchen=14.0)  # Metres, 8 where nothing is said. The kitchen is one large room, seen as a whole.
SHINY = {"plaster:ice": .22, "sand:wet": .09}  # How rough these are, as a part of what their sheet says.
CUTOUTS = dict(foliage=.45, net=.3, airline=.5)  # Sheets with holes, and how solid a dot must be to be drawn.
SHEETS = ("cobbles", "flags", "masonry", "brick", "planks", "boards", "paving", "plaster", "details", "toys", "metal", "fabric", "stone", "clay", "cloth", "foliage", "siding", "pier", "sand", "wharf", "net",
          "linodark", "linolight", "inox", "frost", "oakwood", "cherrywood", "paint", "wallpaper", "enamel", "cardboard", "corkboard", "weave", "prints",
          "clapboard", "barnwood", "dirt", "redrock", "signs", "canvas", "haystack",
          "glaze", "pooltile", "deckblue", "deckred", "bathprints", "stonework", "clubpaper",
          "snow", "trodden", "snowblock", "riverice", "blueice", "alclad", "gneiss", "seatcloth", "airline",
          "stucco", "fingertile", "mosaic", "terrazzo", "parquet", "lidoprints")


def linear(c):
    v = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


PLASTER = linear("#efe3cc")
WALLS = dict(cream="#ead9b8", rose="#dfae96", ochre="#dfae74", apricot="#e8c294", tan="#dcc49c", sage="#b9c0a0", blue="#a9bcc0")
TINTS = {"cobbles": (1.10, 1.03, .95), "cobbles:dark": (.80, .76, .74), "planks:dark": (.62, .52, .46), "planks:warm": (.95, .84, .74),
         "paving:warm": (1.04, .98, .90), "pier:warm": (1.10, 1.0, .88), "plaster:ice": (.62, .98, 1.16), "sand:wet": (.42, .45, .46), **{"plaster:" + k: linear(c) / PLASTER for k, c in WALLS.items()}}
WHITES = {  # The kitchen's paint, enamel and cloth are drawn white and coloured here.
    "enamel": dict(red="#c22d22", chilli="#a83a24", sun="#eeb530", sky="#5aa6c9", leaf="#2f7a3f", blue="#1f4f9e", cream="#f4eedd", sage="#a9bd9c", ice="#dff1f4", grey="#7c8285", night="#23262b", oven="#53616e", iron="#1c1b1b", clay="#c26a42", ember="#a85a1e"),
    "paint": dict(sun="#eec03c"),
    "weave": dict(blue="#2f58b4", red="#b8322a", sun="#e2a93b", sage="#9fb294", cream="#f1e8d2", teal="#1f7f86", velvet="#8e1c28", oxblood="#8f2a22", navy="#2f4f7a", rust="#a83a24", moss="#3f6b45", brick="#b3452c")}
TINTS |= {f"{sheet}:{name}": linear(c) / .82 for sheet, row in WHITES.items() for name, c in row.items()}
TINTS |= {"plaster:" + k: linear(c) / PLASTER for k, c in dict(mint="#b3c49a", white="#efeade", dusty="#a89f8f", mortar="#8d8577", brick="#9c4f38").items()}
TINTS |= {"plaster:brick dark": linear("#7c3d2d") / PLASTER, "plaster:brick pale": linear("#b0664a") / PLASTER,
          "oakwood:raw": (.84, 1.04, 2.9), "oakwood:board": (.98, .96, 1.25), "oakwood:match": (1.18, 1.22, 2.0), "oakwood:pink": (.98, .62, .95), "oakwood:inside": (.80, .80, 1.05), "oakwood:seam": (.34, .29, .24),
          "cherrywood:seam": (.36, .30, .28), "cherrywood:inside": (.70, .68, .66), "inox:brass": (1.35, .92, .36), "inox:copper": (1.30, .58, .36), "inox:dark": (.30, .30, .32), "inox:seam": (.25, .25, .27),
          "frost:snow": (3.2, 1.45, 1.35), "cardboard:white": (1.55, 1.85, 2.5), "cardboard:edge": (.78, .74, .70)}
CLAP, BARN, DIRT, ROCK, FLOWERS = (linear(c) for c in ("#dcd8cb", "#c3bcae", "#c98f52", "#b75c3a", "#c0ac80"))  # About how light these sheets are.
TINTS |= {"clapboard:" + k: linear(c) / CLAP for k, c in dict(white="#e4dfd0", cream="#e6cf9c", plum="#7d5663", sage="#8fa283", rose="#cf8e78", sky="#8db0b8", mint="#b9cbb0", ochre="#cf9444").items()}
TINTS |= {"barnwood:" + k: linear(c) / BARN for k, c in dict(grey="#a39c90", log="#8c5a36", red="#a63a28", honey="#b98d5c", mint="#a9c4ae", cream="#dcc699", fence="#a98055", roof="#8c8378", shingle="#7d5c48", tin="#a9988c").items()}
TINTS |= {"dirt:mine": linear("#7d4a30") / DIRT, "dirt:straw": linear("#c49a56") / DIRT, "redrock:mine": linear("#8a4a34") / ROCK, "boards:warm": (1.05, .92, .80), "canvas:red": linear("#c2422f") / linear("#ded2b8")}
TINTS |= {"wallpaper:" + k: linear(c) / FLOWERS for k, c in dict(rose="#c98f78", green="#9fae7c", sky="#9ab4b2", dusk="#8d7a86").items()}
TINTS |= {"plaster:bone": linear("#efe6d2") / PLASTER}
WHITE_TILE = linear("#e8e4da")
TINTS |= {"glaze:" + k: linear(c) / WHITE_TILE for k, c in dict(cream="#efe6cf", blue="#1b4468", red="#74231c", ochre="#c28a34", ink="#2a2f36", sea="#3f7f83").items()}
TINTS |= {"pooltile:" + k: linear(c) / WHITE_TILE for k, c in dict(aqua="#a9d8d6", marine="#1c3a63").items()}
TINTS |= {"clubpaper:" + k: linear(c) / linear("#e4dfd2") for k, c in dict(blue="#6f93ab", red="#b4685a").items()}
TINTS |= {"barnwood:pine": linear("#d8b78a") / BARN, "planks:pine": (1.0, 1.02, .98), "cherrywood:panel": (.92, .88, .86)}
TINTS |= {"paving:wet": (.62, .62, .64), "paving:roof": (1.02, .97, .92), "enamel:navy": linear("#24456f") / .82, "enamel:oxblood": linear("#7f2720") / .82}
SHINY |= {"paving:wet": .55}
TINTS |= {"foliage:fir": (.62, .86, .92), "alclad:white": (1.25, 1.27, 1.30), "alclad:dark": (.42, .45, .50), "alclad:cream": (1.30, 1.18, .92), "alclad:red": (1.05, .17, .11), "alclad:teal": (.10, .42, .46), "alclad:floor": (.62, .64, .66), "alclad:green": (.46, .60, .52),
          "barnwood:tar": linear("#574a40") / BARN, "barnwood:pale": linear("#d6c8aa") / BARN, "barnwood:floor": linear("#98826a") / BARN, "canvas:silk": linear("#e8772e") / linear("#ded2b8"), "seatcloth:leather": (.55, .36, .30), "gneiss:coal": (.16, .16, .17),
          "gneiss:cellar": (1.25, 1.18, 1.10), "snowblock:tunnel": (.96, 1.0, 1.04), "trodden:tunnel": (.94, .98, 1.03)}
SHINY |= {"frost:snow": 1.4, "oakwood:raw": 1.7, "plaster:brick": 1.0}
# The Coral Lido: one sheet each for plaster, tiles, mosaic and terrazzo, in the colours of its two sides.
LIDO = dict(mint="#86c9ae", coral="#ec8168", cream="#f1dcae", white="#f4eddd", deep="#1e6e65", wine="#9c352c", ochre="#d39a3c", rose="#eab79f", night="#1c4456", ice="#a9d3df", ink="#24343b")
TINTS |= {"stucco:" + k: linear(c) / linear("#e4dfd3") for k, c in LIDO.items()}
TINTS |= {"fingertile:" + k: linear(c) / linear("#dcdbd0") for k, c in LIDO.items()}
TINTS |= {"mosaic:" + k: linear(c) / linear("#c6d0cf") for k, c in dict(aqua="#6fcbd0", lagoon="#35a3b5", marine="#174f6b", cream="#f0e8d2").items()}
TINTS |= {"terrazzo:" + k: linear(c) / linear("#cbc4b5") for k, c in dict(mint="#a5cfb8", coral="#e6a48c", cream="#e9dbb9", grey="#a7a59a", deck="#e0d0ac").items()}
TINTS |= {"weave:mint": linear("#7fc9ab") / .82, "weave:coral": linear("#ea6f55") / .82, "enamel:mint": linear("#86c9ae") / .82, "enamel:coral": linear("#e8674e") / .82, "enamel:deep": linear("#1e6e65") / .82, "enamel:wine": linear("#9c352c") / .82, "enamel:ochre": linear("#d39a3c") / .82,
          "clapboard:lido": linear("#8fcdb3") / CLAP, "gneiss:shore": (1.45, 1.25, 1.05), "barnwood:palm": linear("#a5896a") / BARN, "sand:damp": (.72, .72, .72), "sand:sea": (.86, .92, .88), "parquet:warm": (1.28, 1.0, .68)}
SHINY |= {"sand:damp": .5}
# How much of a metal these are. Pure metal shows only what it mirrors, and indoors the game's one picture for that is too
# dark: whole walls of steel turn black. Half of it is lit like paint.
METAL = {"inox": .5, "inox:dark": .5, "inox:seam": .5, "inox:brass": .8, "inox:copper": .8, "alclad": .5, "alclad:dark": .3, "alclad:white": 0, "alclad:cream": 0, "alclad:red": 0, "alclad:teal": 0, "alclad:green": 0, "alclad:floor": .4}
PLAIN = {  # Colour, roughness, metal, and light given off.
    "glow": ("#ffcf86", .5, 0, ("#ffae4a", 5.0)), "pane": ("#2f4a63", .10, 0, None), "ember": ("#5a1e0c", .9, 0, ("#ff5a14", 3.0)), "flame": ("#ffb04a", .8, 0, ("#ff9430", 7.0)),
    "soot": ("#2b2522", .95, 0, None), "soil": ("#5b3f2c", .95, 0, None), "linen": ("#eee4cf", .9, 0, None), "crust": ("#c98a45", .75, 0, None), "cutwood": ("#d2a873", .85, 0, None),
    "leafcore": ("#38502a", .9, 0, None), "dial": ("#efe2c4", .35, 0, None), "water": ("#3f8a8e", .04, 0, None), "sea": ("#2f7288", .16, 0, None), "crushed ice": ("#dcebee", .35, 0, None),
    "far:land": ("#8d8a5e", .95, 0, None), "far:roof": ("#bd7a58", .9, 0, None), "far:hill": ("#8f9a80", 1, 0, None), "far:haze": ("#a3adad", 1, 0, None),
    "glow:cold": ("#e8fbff", .4, 0, ("#a9e6ff", 5.0)), "glow:red": ("#ff6a50", .4, 0, ("#ff3a22", 4.0)), "glow:green": ("#8cff9a", .4, 0, ("#3adf5a", 3.0)), "glow:blue": ("#8fc0ff", .4, 0, ("#3f86ff", 4.0)),
    "daylight": ("#fff6e4", .5, 0, ("#fff1d6", 5.0)), "hot": ("#7a2412", .8, 0, ("#ff4a10", 3.5)), "hotter": ("#3a1a14", .7, 0, ("#ff3a0c", .55)), "ice": ("#d9f3f8", .12, 0, None), "foam": ("#f4fafa", .35, 0, None),
    "sauce": ("#a3271a", .25, 0, None), "butter": ("#f2d06a", .45, 0, None), "lentils": ("#c9702e", .7, 0, None), "newsprint": ("#cfc8b5", .95, 0, None), "tape": ("#c99a52", .25, 0, None), "straw": ("#d9b56a", .85, 0, None), "basil": ("#4e8a34", .5, 0, None),
    "far:sand": ("#d59a66", 1, 0, None), "far:stone": ("#cdb396", .9, 0, None), "far:mesa": ("#a9482e", 1, 0, None), "far:mesa light": ("#c4633f", 1, 0, None), "far:fence": ("#e3d3b8", .9, 0, None),
    "mirror": ("#b4c4c6", .12, .35, None), "far:desert": ("#cf8f55", 1, 0, None), "far:cliff": ("#94503f", 1, 0, None), "far:cliff light": ("#b0705a", 1, 0, None),
    "brassy": ("#c9983f", .30, .75, None), "coppery": ("#b8622f", .30, .75, None), "silvery": ("#a7b0b5", .20, .8, None), "beam": ("#e6dcc4", .45, 0, None), "far:leaves dark": ("#476b3c", 1, 0, None), "far:leaves light": ("#7a9a55", 1, 0, None),
    "opal": ("#fff4de", .25, 0, ("#ffe2b0", 3.2)), "frosted": ("#cfdcdc", .35, 0, None), "skyglass": ("#9fb9bd", .08, 0, None),
    "far:grass": ("#7f9a5c", 1, 0, None), "far:leaves": ("#5f8248", 1, 0, None), "far:slate": ("#5b6570", .9, 0, None), "far:white": ("#e9e4d8", .8, 0, None), "far:iron": ("#4d5a60", .9, 0, None), "far:deckwood": ("#a08a6c", .9, 0, None), "far:dome": ("#7fa39a", .7, 0, None),
    "far:cactus": ("#5f8248", .9, 0, None), "far:brush": ("#8a8a4c", 1, 0, None),
    "leafcore:palm": ("#4d8a3a", .5, 0, None), "leafcore:palm light": ("#84ad4a", .5, 0, None), "leafcore:palm dark": ("#386b34", .55, 0, None),
    "lacquer:sun": ("#f0b32c", .28, 0, None), "lacquer:coral": ("#e4604a", .3, 0, None), "lacquer:cream": ("#f1e4c6", .3, 0, None),
    "far:bed": ("#a89163", .9, 0, None), "far:mint": ("#a9d6c0", .9, 0, None), "far:coral": ("#ea9079", .9, 0, None), "far:cream": ("#f0dfb8", .9, 0, None),
    "far:snow": ("#d8e6f4", .9, 0, None), "far:rock": ("#8592a3", 1, 0, None)}


# Sheets that cover little of a map need half as many points along each side. It saves the game 4 MB of memory for each picture.
HALF = {"layover": ("fabric", "enamel", "stone", "metal")}


def materials(g, sheets, used, wet, half=(), folder=""):
    """`wet` are the files for the puddles. The sheets in `half` go into `folder` first, at half their size."""
    out = {}
    for name in sorted(used):
        sheet = "foliage" if name == "Grass" else name.split(":")[0]  # The game sways whatever is called Grass.
        if sheet in SHEETS:
            files = [f"{sheets}/{sheet}-{what}.webp" for what in ("colour", "normal", "orm")]
            if sheet in half:
                small = [os.path.join(folder, os.path.basename(file)) for file in files]
                for file, to in zip(files, small):
                    im = Image.open(file)
                    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(to, quality=92, method=5)
                files = small
            more = dict(alphaMode="MASK", alphaCutoff=CUTOUTS[sheet], doubleSided=True) if sheet in CUTOUTS else {}
            out[name] = g.material(name, (*TINTS.get(name, (1, 1, 1)), 1), SHINY.get(name, 1), METAL.get(name, 1), files, **more)
        elif name == "puddle":
            out[name] = g.material(name, (1, 1, 1, puddles.HIDES), 1, 1, wet, alphaMode="BLEND")
        elif name == "fall":
            out[name] = g.material(name, (.80, .93, .92, .45), .05, 0, alphaMode="BLEND")
        elif name == "film":  # A hand of water over tiles.
            out[name] = g.material(name, (.16, .62, .68, .09), .03, 0, alphaMode="BLEND")
        elif name == "Water":  # The game draws its own water here.
            out[name] = g.material(name, (.35, .70, .72, .6), .05, 0, alphaMode="BLEND")
        elif name == "clear":  # Glass in a window. The sun shines through whatever is see-through.
            out[name] = g.material(name, (.86, .93, .92, .10), .04, 0, alphaMode="BLEND")
        else:
            c, rough, metal, light = PLAIN[name]
            more = {}
            if light:
                more = dict(emissiveFactor=[round(float(v), 4) for v in linear(light[0])], extensions=dict(KHR_materials_emissive_strength=dict(emissiveStrength=light[1])))
            out[name] = g.material(name, (*linear(c), 1), rough, metal, **more)
    return out


def joined(pieces):
    """Several pieces (positions, normals, uvs, slack, triangles) as one."""
    first, tri = 0, []
    for p, *_, t in pieces:
        tri.append(t + first)
        first += len(p)
    p, n, uv, slack = (np.concatenate([q[i] for q in pieces]) for i in range(4))
    assert np.isfinite(p).all() and np.isfinite(uv).all() and np.isfinite(n).all()
    return p, n, np.concatenate(tri), uv - np.floor(uv.min(0)), slack


def all_the_way_round(turn, back):
    """Nine turns as x, y, z, w that take something once round its own Z, beginning and ending at `turn`, a 3 x 3 matrix."""
    out = (Rotation.from_matrix(turn) * Rotation.from_euler("z", np.arange(9)[:, None] * (-45 if back else 45), degrees=True)).as_quat()
    for i in range(1, 9):  # Each has two ways to write it. Neighbours have to agree, or what is between them goes the long way.
        out[i] *= 1 if out[i] @ out[i - 1] > 0 else -1
    return out


def main(name, sheets, out):
    f = importlib.import_module(FINISH[name]).build(importlib.import_module(name).build())
    low, up = STOREYS[name]
    side = SQUARE.get(name, 8.0)
    groups = defaultdict(list)
    for (mat, p, n, uv, t), slack in zip(f.mesh.pieces(), f.mesh.slacks()):
        mid = (p.min(0) + p.max(0)) / 2
        far = abs(mid[0]) > 27 or mid[2] > 21 or mid[2] < -24
        square = ("far", 0, 0) if far else (int(mid[1] > low) + int(mid[1] > up), int((mid[0] + 60) // side), int((mid[2] + 60) // side))
        floor = 0.0
        if mat == "Grass":  # The game bends grass by its height above the ground, so its own zero lies on its floor.
            floor = round(float(p[:, 1].min()) + .004, 2)
            square = (f"at {floor}", *square[1:])
        groups[square, mat, bool(slack.any())].append((p - (0, floor, 0), n, uv, slack, t))
    g = Glb()
    with tempfile.TemporaryDirectory() as folder:
        wet = puddles.draw(f.mesh, sheets, f.wet, folder) if f.wet else None
        made = materials(g, sheets, {m for _, m, _ in groups} | {mat for wheel, *_ in f.mesh.wheels for mat in wheel.parts}, wet, HALF.get(name, ()), folder)
    count, corners, per = 0, 0, defaultdict(int)
    for (square, mat, loose), pieces in sorted(groups.items(), key=lambda i: (str(i[0][0]), *i[0][1:])):
        p, n, t, uv, slack = joined(pieces)
        title = f"{mat} {' '.join(map(str, square))}{' loose' * loose}"
        g.node(title, g.mesh(title, [g.part(p, n, t, made[mat], uv, slack=slack if loose else None)]), (0, float(square[0][3:]) if mat == "Grass" else 0, 0))
        count += len(t)
        corners += len(p)
        per[mat] += len(t)
    # What turns has a node of its own at its axle, and an animation that takes it round once.
    for i, (wheel, at, turn, seconds) in enumerate(f.mesh.wheels):
        parts = defaultdict(list)
        for (mat, *piece, t), slack in zip(wheel.pieces(), wheel.slacks()):
            parts[mat].append((*piece, slack, t))
        shapes = []
        for mat, pieces in sorted(parts.items()):
            p, n, t, uv, _ = joined(pieces)
            shapes.append(g.part(p, n, t, made[mat], uv))
            count += len(t)
            corners += len(p)
            per[mat] += len(t)
        keys = all_the_way_round(turn, seconds < 0)
        node = g.node(f"wheel {i}", g.mesh(f"wheel {i}", shapes), at, keys[0])
        g.turning(f"wheel {i}", node, np.linspace(0, abs(seconds), 9), keys)
    g.write(out)
    print(f"{name}: {count:,} triangles, {corners:,} corners, {len(groups)} pieces, {len(f.mesh.wheels)} wheels, {len(made)} materials, {os.path.getsize(out) / 1e6:.1f} MB")
    print("  " + ", ".join(f"{m} {c:,}" for m, c in sorted(per.items(), key=lambda i: -i[1])))


if __name__ == "__main__":
    name, sheets = sys.argv[1:3]
    main(name, sheets, sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "..", "..", "..", "content", "maps", name, "map.glb"))
