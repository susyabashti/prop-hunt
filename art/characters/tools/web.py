"""Unpack a GLB for the art book page: python tools/web.py build/characters/marshal.glb <page>/models

Writes one .json with the mesh inside, and WebP pictures beside it."""
import base64
import io
import json
import struct
import sys

from PIL import Image

src, folder = sys.argv[1], sys.argv[2]
name = src.split("/")[-1][:-4]
d = open(src, "rb").read()
n = struct.unpack("<I", d[12:16])[0]
g = json.loads(d[20:20 + n])
b = d[20 + n + 8:]
images = {im["bufferView"]: im for im in g.get("images", [])}
blob, views, remap = bytearray(), [], {}
for i, v in enumerate(g["bufferViews"]):
    raw = b[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
    if i in images:
        im = images[i]
        kind = im["name"].split("-")[-1]
        out = im["name"] + ".webp"
        p = Image.open(io.BytesIO(raw))
        if kind == "fabric":  # numbers, which must stay as they are
            p.save(f"{folder}/{out}", lossless=True, quality=100, method=6)
        else:
            p.convert("RGBA" if p.mode == "RGBA" and "hair" in out else "RGB").save(f"{folder}/{out}", quality=88 if kind == "color" else 93 if kind == "normal" else 84, method=4)
        im.pop("bufferView")
        im["uri"], im["mimeType"] = out, "image/webp"
        continue
    while len(blob) % 4:
        blob.append(0)
    remap[i] = len(views)
    views.append({**v, "byteOffset": len(blob)})
    blob += raw
g["bufferViews"] = views
for a in g["accessors"]:
    if "bufferView" in a:
        a["bufferView"] = remap[a["bufferView"]]
    for k in ("indices", "values"):
        if "sparse" in a:
            a["sparse"][k]["bufferView"] = remap[a["sparse"][k]["bufferView"]]
g["buffers"] = [{"byteLength": len(blob), "uri": "data:application/octet-stream;base64," + base64.b64encode(bytes(blob)).decode()}]
json.dump(g, open(f"{folder}/{name}.json", "w"), separators=(",", ":"))
print(name, "mesh", len(blob) // 1024, "KB", [i.get("name") for i in g["images"]])
