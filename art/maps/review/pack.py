"""Make the page that shows a map's layout: python art/maps/review/pack.py village BUILD OUT

BUILD is a folder where the game was built, for its map_sample tool. OUT becomes a folder that can be served or
published. Needs numpy, trimesh and Pillow, and gltfpack, esbuild and three from npm.
The pictures of each level and of the approved look are taken by hand and go in OUT/img.
"""
import base64
import glob
import html
import importlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
sys.path.insert(0, os.path.join(HERE, ".."))
from glb import Glb  # noqa: E402

SPRINT = 6.6  # Metres a second.
KEEP = ("shape", "size", "at", "turn", "look", "floor", "seeThrough", "part", "ridge")


def light_props(name):
    """The map's props in one small file: a few hundred triangles each, with their colours in the corners."""
    folder = os.path.join(ROOT, "content", "props", name)
    out = Glb()
    material = out.material("prop", rough=0.65, doubleSided=True)
    with tempfile.TemporaryDirectory() as tmp:
        for prop in json.load(open(os.path.join(folder, "props.json")))["props"]:
            small = os.path.join(tmp, prop["id"] + ".glb")
            subprocess.run(["gltfpack", "-i", os.path.join(folder, prop["model"]), "-o", small, "-si", "0.06", "-sa", "-noq", "-kn"], check=True, stdout=subprocess.DEVNULL)
            scene = trimesh.load(small)
            points, normals, colours, faces, count = [], [], [], [], 0
            for node in scene.graph.nodes_geometry:
                turn, key = scene.graph[node]
                mesh = scene.geometry[key]
                if not hasattr(mesh.visual, "material"):
                    continue  # The hit shape has no material.
                normal = mesh.vertex_normals @ np.linalg.inv(turn[:3, :3])
                points.append(trimesh.transform_points(mesh.vertices, turn))
                normals.append(normal / (np.linalg.norm(normal, axis=1, keepdims=True) + 1e-9))
                colours.append(corner_colours(mesh))
                faces.append(mesh.faces + count)
                count += len(mesh.vertices)
            part = out.part(*map(np.concatenate, (points, normals, faces)), material, colour=np.concatenate(colours))
            out.node(prop["id"], out.mesh(prop["id"], [part]))
        path = os.path.join(tmp, "all.glb")
        out.write(path)
        return open(path, "rb").read()


def corner_colours(mesh):
    look = mesh.visual.material
    factor = np.array(look.baseColorFactor if look.baseColorFactor is not None else [255] * 4, float)
    if factor.max() > 1:
        factor /= 255
    colour = np.ones((len(mesh.vertices), 3))
    if getattr(look, "baseColorTexture", None) is not None and mesh.visual.uv is not None:
        picture = np.asarray(look.baseColorTexture.convert("RGB").resize((128, 128)), float) / 255
        uv = mesh.visual.uv % 1
        colour = picture[((1 - uv[:, 1]) * 127.99).astype(int) % 128, (uv[:, 0] * 127.99).astype(int)]
        colour = np.where(colour > 0.04, ((colour + 0.055) / 1.055) ** 2.4, colour / 12.92)
    return np.c_[(np.clip(colour * factor[:3], 0, 1) * 255).round(), np.full(len(colour), 255)]


def pack_three(lib):
    """The parts of three.js the page uses, small and side by side."""
    three = os.path.join(subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, check=True).stdout.strip(), "three")
    for file in ("build/three.module.js", "build/three.core.js", "examples/jsm/controls/OrbitControls.js", "examples/jsm/loaders/GLTFLoader.js",
                 "examples/jsm/utils/BufferGeometryUtils.js", "examples/jsm/utils/SkeletonUtils.js"):
        to = os.path.join(lib, os.path.basename(file))
        subprocess.run(["esbuild", os.path.join(three, file), "--minify", "--legal-comments=inline", "--log-level=error", "--outfile=" + to, "--allow-overwrite"], check=True)
        text = open(to).read().replace("../utils/", "./")
        open(to, "w").write(text)
    shutil.copy(os.path.join(three, "LICENSE"), os.path.join(lib, "LICENSE.txt"))


def drawn(s):
    return {k: s[k] for k in KEEP if k in s and not (k == "turn" and s[k] == [0, 0, 0, 1])}


def sample(name, build, asked):
    """The loose objects of one real round, and a walk for each pair of places asked for, from the game itself."""
    tool = next(p for p in glob.glob(os.path.join(build, "**", "map_sample"), recursive=True) if os.path.isfile(p))
    lines = subprocess.run([tool, name, os.path.join(ROOT, "content")], input=asked, capture_output=True, text=True, check=True).stdout.split("\n")
    return [[l.split()[1], *map(float, l.split()[2:])] for l in lines if l.startswith("object")], [[float(v) for v in l.split()[1:]] for l in lines if l.startswith("route")]


def filled(words):
    """The page itself, with this map's words in it."""
    level = """      <article>
        <img src="img/{floor}.webp" alt="{name}, seen from above" width="900" height="800" loading="lazy">
        <div>
        <h3>{name}</h3>
        <p>{says}</p>
        <dl id="p-{floor}"></dl>
        </div>
      </article>"""
    say = {k: html.escape(v) for k, v in words["page"].items() if k != "questions"}
    say["questions"] = "\n".join(f"        <li>{html.escape(q)}</li>" for q in words["page"]["questions"])
    say.setdefault("lookHeading", "The look you approved goes on top")
    shots = "\n".join(f'      <figure><img src="img/{s["img"]}.webp" alt="{html.escape(s["alt"])}" width="1600" height="900" loading="lazy"><figcaption>{html.escape(s["says"])}</figcaption></figure>' for s in words.get("gallery", []))
    say["gallery"] = f"""<section>
  <div class="wrap">
    <h2>{say.get("galleryHeading", "")}</h2>
    <p class="lead">{say.get("galleryLead", "")}</p>
    <div class="shots">
{shots}
    </div>
  </div>
</section>
""" if shots else ""
    say["levels"] = "\n".join(level.format(**{k: html.escape(v) for k, v in l.items()}) for l in words["levels"])
    return re.sub(r"\{\{(\w+)\}\}", lambda m: say[m[1]], open(os.path.join(HERE, "index.html")).read())


def main(name, build, out):
    layout = importlib.import_module(name).build()
    d = layout.everything()
    words = json.load(open(os.path.join(HERE, name + ".words.json")))
    words["page"]["id"] = name

    # Walk every route in the game. A stop marked "jump" is reached in a straight line instead.
    legs = [(r, a, b) for r, route in enumerate(words["routes"]) for a, b in zip(route["via"], route["via"][1:])]
    objects, walks = sample(name, build, "\n".join(" ".join(map(str, a[:3] + b[:3])) for _, a, b in legs))
    paths = [[] for _ in words["routes"]]
    for (r, a, b), walk in zip(legs, walks):
        jump = len(b) > 3
        if not jump and not walk:
            sys.exit(f"{words['routes'][r]['name']}: there is no way from {a} to {b}")
        paths[r] += [a[:3]] + ([b[:3]] if jump else [walk[i:i + 3] for i in range(0, len(walk), 3)])
    routes = []
    for route, path in zip(words["routes"], paths):
        metres = sum(math.dist(a, b) for a, b in zip(path, path[1:]))
        routes.append(dict(name=route["name"], says=route["says"], metres=round(metres), seconds=round(metres / SPRINT), path=path))

    page = dict(id=d["id"], name=d["name"], lo=d["lo"], hi=d["hi"], sunHeading=layout.sun_heading,
                solids=[drawn(s) for s in d["solids"] if s["look"] != "unseen"],
                unseen=[dict(shape="box", size=s["size"], at=s["at"]) for s in d["solids"] if s["look"] == "unseen"],
                drawn=[drawn(s) for s in d["drawn"]], places=[{k: p[k] for k in ("name", "at", "says", "floor", "loud") if k in p} for p in d["places"]],
                hunters=d["hunters"], props=d["props"], lamps=[l["at"] for l in d["lamps"]], loops=routes, objects=objects, facts=words["facts"],
                levels=words["levels"], open=words["open"], waters=d["waters"])
    if d.get("grounds"):
        # Caves go with the level they are on, and a cave's ceiling comes off with the level above it.
        over = dict(lower="ground", ground="upper", upper="roof")
        caves = words.get("caves", {})
        page["grounds"] = [dict({k: g[k] for k in ("at", "cell", "heights", "cover", "materials", "ceiling") if k in g},
                                **({"floor": over[caves[g["name"].rsplit(" ", 1)[0]]] if g.get("ceiling") else caves[g["name"].rsplit(" ", 1)[0]]} if g["name"].rsplit(" ", 1)[0] in caves else {})) for g in d["grounds"]]

    os.makedirs(os.path.join(out, "lib"), exist_ok=True)
    json.dump(page, open(os.path.join(out, name + ".json"), "w"), separators=(",", ":"), ensure_ascii=False)
    # Published pages cannot fetch a .glb, so it travels inside a .json.
    json.dump(dict(glb=base64.b64encode(light_props(name)).decode()), open(os.path.join(out, name + "-props.json"), "w"))
    open(os.path.join(out, "index.html"), "w").write(filled(words))
    for file in ("styles.css", "app.js", "world.js", "walk.js"):
        shutil.copy(os.path.join(HERE, file), out)
    pack_three(os.path.join(out, "lib"))
    for r in routes:
        print(f"{r['name']}: {r['metres']} m, {r['seconds']} s")
    print(f"{len(objects)} objects")


if __name__ == "__main__":
    main(*sys.argv[1:4])
