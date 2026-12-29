"""Make the page where a finished map can be walked through: python art/maps/review/pack_finished.py village MAP.glb BUILD OUT

Published pages cannot fetch a model or make pictures out of its insides, so shapes travel squeezed in a .json and
their pictures as files. Shots made with finish/preview.py go in OUT/img. Needs gltfpack, gltf-transform, esbuild and three.
"""
import base64
import gzip
import html
import importlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from PIL import Image

import pack  # Also makes the map's own scripts loadable.

HERE, ROOT = pack.HERE, pack.ROOT


SAVED = {}  # The file each picture went to, so that two models can share it.


def apart(path, prefix, folder, most):
    """The model without its pictures, which become files no larger than `most` pixels."""
    raw = open(path, "rb").read()
    length = struct.unpack_from("<I", raw, 12)[0]
    doc, body = json.loads(raw[20:20 + length]), raw[28 + length:]
    # The hit shape of a prop has no material, and is only for the game.
    bare = {i for i, m in enumerate(doc["meshes"]) if not any("material" in p for p in m["primitives"])}
    for n in doc["nodes"]:
        if n.get("mesh") in bare:
            del n["mesh"]
    for m in doc["meshes"]:
        m["primitives"] = [p for p in m["primitives"] if "material" in p] or m["primitives"]
    pictures = {}
    for i, image in enumerate(doc.get("images", [])):
        v = doc["bufferViews"][image.pop("bufferView")]
        picture = body[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
        file = SAVED.setdefault((picture, most), f"tex/{prefix}-{i}.webp")
        if file == f"tex/{prefix}-{i}.webp":
            im = Image.open(BytesIO(picture))
            im.thumbnail((most, most), Image.LANCZOS)
            im.save(os.path.join(folder, file), quality=86, method=5)
        image.clear()
        image.update(uri=file, mimeType="image/webp")
        pictures[id(v)] = v
    out, views, moved = bytearray(), [], {}
    for i, v in enumerate(doc["bufferViews"]):
        if id(v) in pictures:
            continue
        out += b"\0" * (-len(out) % 4)
        start = v.get("byteOffset", 0)
        moved[i] = len(views)
        views.append({**v, "byteOffset": len(out)})
        out += body[start:start + v["byteLength"]]
    for a in doc["accessors"]:
        if "bufferView" in a:
            a["bufferView"] = moved[a["bufferView"]]
    out += b"\0" * (-len(out) % 4)
    doc["bufferViews"], doc["buffers"] = views, [dict(byteLength=len(out))]
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    whole = struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(out)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(out), b"BIN\0") + out
    return base64.b64encode(gzip.compress(whole, 9)).decode()


def only(path, to, kind):
    """The same model with nothing but its "far" pieces, its "loose" cloth, its "wheel"s, or its "near" rest."""
    raw = open(path, "rb").read()
    length = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:20 + length])
    nodes = [i for i, n in enumerate(doc["nodes"]) if next((k for k in ("far", "loose", "wheel") if k in n["name"].split()), "near") == kind]
    if not nodes:
        return False
    # gltfpack packs every shape in the file, also those that nothing uses.
    shapes = sorted({doc["nodes"][i]["mesh"] for i in nodes})
    doc["nodes"] = [{**doc["nodes"][i], "mesh": shapes.index(doc["nodes"][i]["mesh"])} for i in nodes]
    doc["meshes"] = [doc["meshes"][i] for i in shapes]
    doc["scenes"][0]["nodes"] = list(range(len(nodes)))
    turns = [t for t in doc.pop("animations", []) if t["channels"][0]["target"]["node"] in nodes]
    for t in turns:
        t["channels"][0]["target"]["node"] = nodes.index(t["channels"][0]["target"]["node"])
    if turns:
        doc["animations"] = turns
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(to, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(raw) - 20 - length) + struct.pack("<I4s", len(text), b"JSON") + text + raw[20 + length:])
    return True


def light_prop(job):
    path, small = job
    subprocess.run(["gltf-transform", "optimize", path, small, "--compress", "false", "--texture-compress", "webp", "--texture-size", "512", "--simplify-ratio", "0.08",
                    "--simplify-error", "0.006", "--instance", "false", "--palette", "false"], check=True, stdout=subprocess.DEVNULL)
    return small


def filled(words):
    """The page itself, with this map's words in it. Pictures from the game come first, once there are any."""
    say = {k: html.escape(v) for k, v in words.pop("page").items()}
    say["game"] = """    <h2>In the game</h2>
    <p class="lead">{gameLead}</p>
    <div class="shots" id="game"></div>
""".format(**say) if "game" in words else ""
    return re.sub(r"\{\{(\w+)\}\}", lambda m: say[m[1]], open(os.path.join(HERE, "finished.html")).read())


def main(name, model, build, out):
    layout = importlib.import_module(name).build()
    words = json.load(open(os.path.join(HERE, name + ".finished.json")))
    for sub in ("lib", "tex", "img"):
        os.makedirs(os.path.join(out, sub), exist_ok=True)
    open(os.path.join(out, "index.html"), "w").write(filled(words))
    objects = pack.sample(name, build, "")[0]
    d = layout.everything()
    page = dict(id=d["id"], sunHeading=layout.sun_heading, solids=[pack.drawn(s) for s in d["solids"] if s["look"] != "unseen"],
                unseen=[dict(shape="box", size=s["size"], at=s["at"]) for s in d["solids"] if s["look"] == "unseen"], lamps=[{**l, "strength": min(l["strength"], words.get("lampMost", 30)) * words.get("lampLight", 1)} for l in d["lamps"] if l["strength"] < 30], objects=objects, waters=d["waters"],
                grounds=[{k: g[k] for k in ("at", "cell", "heights", "cover", "materials", "ceiling") if k in g} for g in d["grounds"]], **words)
    json.dump(page, open(os.path.join(out, "map.json"), "w"), separators=(",", ":"), ensure_ascii=False)
    with tempfile.TemporaryDirectory() as tmp:
        # What is far away is packed on its own, so that its size does not cost what is near its precision.
        parts = {}
        for part in ("near", "far", "loose", "wheel"):
            half, packed = os.path.join(tmp, part + ".glb"), os.path.join(tmp, part + "-packed.glb")
            if not only(model, half, part):
                continue
            # gltfpack drops what it does not know, such as how loose each corner of a cloth hangs, and rounds turning off.
            squeeze = ["gltf-transform", "prune", half, packed, "--keep-attributes", "true"] if part in ("loose", "wheel") else ["gltfpack", "-i", half, "-o", packed, "-km", "-vp", "16", "-vt", "14"]
            subprocess.run(squeeze, check=True, stdout=subprocess.DEVNULL)
            parts[part] = apart(packed, f"{name}-{part}", out, 1024)
        parts["cloth"] = "".join(line for line in open(os.path.join(ROOT, "game", "render", "cloth.h")) if not line.startswith(("#pragma", "#include", "PH_SHARED")))
        json.dump(parts, open(os.path.join(out, name + "-model.json"), "w"))
        folder = os.path.join(ROOT, "content", "props", name)
        props = json.load(open(os.path.join(folder, "props.json")))["props"]
        with ThreadPoolExecutor(3) as pool:
            small = list(pool.map(light_prop, [(os.path.join(folder, p["model"]), os.path.join(tmp, p["id"] + ".glb")) for p in props]))
        json.dump({p["id"]: apart(s, p["id"], out, 512) for p, s in zip(props, small)}, open(os.path.join(out, name + "-things.json"), "w"))
    for file in ("styles.css", "finished.js", "walk.js", "world.js", "cloth.js"):
        shutil.copy(os.path.join(HERE, file), out)
    pack.pack_three(os.path.join(out, "lib"))
    total = sum(os.path.getsize(os.path.join(b, f)) for b, _, fs in os.walk(out) for f in fs)
    print(f"{len(objects)} objects, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:5])
