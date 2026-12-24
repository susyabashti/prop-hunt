"""Collect everything the review page needs into one folder.

    python art/props/review/pack.py <folder with baked props> <page folder> [maps, such as village,harbor]

The page folder then holds the page itself, `catalog.json` and the parts of three.js that the live
viewer uses. `optimise.mjs` adds the models, `pictures.mjs` the pictures of the props, and
`settings/render.py` the pictures of the maps. Run this again after `pictures.mjs`, because the
line-up it draws is listed in the catalog.
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bpy  # noqa: E402,F401  (first: it makes bmesh importable)
import harbor  # noqa: E402,F401
import village  # noqa: E402,F401
import workshop  # noqa: E402,F401
from kit.catalog import PROPS  # noqa: E402

TIERS = [
    dict(tier=1, name="Large", hp=[150, 200], about="Heavy cover that is hard to miss. The most health, the slowest to move, and the hardest to place well."),
    dict(tier=2, name="Medium", hp=[100, 125], about="The everyday clutter of the map. Quick enough to run, big enough to take a few hits."),
    dict(tier=3, name="Tiny", hp=[50, 75], about="Small, fast and fragile. Easy to lose on a crowded table."),
]

THREE = {  # what the page loads from the three package, and where it goes under lib/three
    "build/three.module.min.js": "three.module.min.js",
    "build/three.core.min.js": "three.core.min.js",
    "examples/jsm/loaders/GLTFLoader.js": "loaders/GLTFLoader.js",
    "examples/jsm/libs/meshopt_decoder.module.js": "libs/meshopt_decoder.module.js",
    "examples/jsm/utils/BufferGeometryUtils.js": "utils/BufferGeometryUtils.js",
    "LICENSE": "LICENSE.txt",
}

MAPS = [
    dict(id="village", short="Village plaza", name="Sunlit Mediterranean village plaza",
         mood="Warm terracotta roofs, striped awnings, cobbles laid in rings around a stone fountain, flower stalls and glowing brass lanterns.",
         setting="Walls, cobbles and wood stay calm and dusty. The props carry the strong colours, but nothing in the light or the outlines gives a hidden player away.",
         heroAlt="The village plaza in afternoon sun, with a fountain, a market cart and three plastered houses",
         secondAlt="A closer view across the plaza",
         materials=[("cobbles", "Worn cobbles"), ("plaster", "Lime plaster over brick"), ("roof", "Terracotta tiles"), ("shutters", "Chipped painted wood"),
                    ("canvas", "Striped canvas"), ("moss", "Mossy limestone"), ("lantern", "Brass and warm glass"), ("blossom", "Leaves and blossom")]),
    dict(id="workshop", short="Toy workshop", name="Clockwork toy workshop",
         mood="An oversized attic full of warm oak benches, slow brass gears, spilled paint and velvet, cut by sunbeams from tall arched windows.",
         setting="Dark oak and dusty plaster hold the room together, so painted toys and polished brass can sit in it without shouting.",
         heroAlt="The attic workshop with sunbeams falling across workbenches and giant gears",
         secondAlt="A closer view of the workshop",
         materials=[("boards", "Oiled floorboards"), ("beams", "Hewn oak beams"), ("gears", "Aged brass gears"), ("window", "Old window glass"),
                    ("velvet", "Velvet cushions"), ("paint", "Spilled gloss paint"), ("shelves", "Painted toy shelves"), ("rug", "Woven rug")]),
    dict(id="harbor", short="Harbor pier", name="Golden-hour harbor tavern and pier",
         mood="Creaking salt-worn planks over glittering water, nets that sway in the breeze, and a tavern with amber windows.",
         setting="Silvered timber and sea colours stay soft. Brass, rope and red paint give the props their place.",
         heroAlt="The harbor pier at golden hour, with a tavern, boats and nets",
         secondAlt="A closer view along the pier",
         materials=[("planks", "Salt-worn planks"), ("water", "Harbor water"), ("tavern", "Tarred tavern boards"), ("amber", "Amber windows"),
                    ("nets", "Hanging nets"), ("posts", "Barnacled posts"), ("ropes", "Mooring rope"), ("shingles", "Split shingles")]),
]


def main():
    baked, page = sys.argv[1:3]
    ready = sys.argv[3].split(",") if len(sys.argv) > 3 else [m["id"] for m in MAPS]
    os.makedirs(page, exist_ok=True)
    for f in ("index.html", "styles.css", "app.js", "views.js", "stage.js"):
        shutil.copy(os.path.join(HERE, f), page)
    for src, dst in THREE.items():
        dst = os.path.join(page, "lib", "three", dst)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy(os.path.join(HERE, "node_modules", "three", src), dst)
    out = []
    for m in MAPS:
        i = m["id"]
        m = dict(m, props=[], materials=[dict(name=n, src=f"img/{i}-{k}.webp") for k, n in m["materials"]],
                 hero=f"img/{i}-hero.webp", second=f"img/{i}-second.webp")
        if i in ready:
            for p in json.load(open(os.path.join(baked, i, "props.json")))["props"]:
                d = PROPS[p["id"]]
                m["props"].append(dict(p, look=d["look"], tell=d["tell"], yaw=d["yaw"], pitch=d["pitch"]))
            line = os.path.join(page, "img", f"{i}-line.json")
            if os.path.exists(line):
                m["line"] = json.load(open(line))
        out.append(m)
    with open(os.path.join(page, "catalog.json"), "w") as f:
        json.dump(dict(tiers=TIERS, maps=out), f, indent=1)


if __name__ == "__main__":
    main()
