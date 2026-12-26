"""Put an approved Hunter in the game: python tools/release.py marshal

Copies build/characters/<id>.glb to content/characters/ and writes what the game needs to know about it in hunters.json.
Only run it for a Hunter whose look has been approved."""
import json
import os
import shutil
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
OUT = os.path.join(ROOT, "content/characters")
ORDER = ("marshal", "nonna", "tinker", "harbormaster")  # in the picker; newer ones follow
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from where import hunter


def facts(path, who):
    b = open(path, "rb").read()
    g = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
    parts = [(m, p) for m in g["meshes"] for p in m["primitives"]]
    at = [g["accessors"][p["attributes"]["POSITION"]] for _, p in parts]
    w, h, d = (round(max(a["max"][k] for a in at) - min(a["min"][k] for a in at), 3) for k in range(3))
    faces = next(m["extras"]["targetNames"] for m, _ in parts if m["name"] == who + "-head")
    return {"id": who, "name": hunter(who).NAME, "model": who + ".glb", "sizeMetres": {"width": w, "depth": d, "height": h},
            "triangles": sum(g["accessors"][p["indices"]]["count"] // 3 for _, p in parts), "textureSize": 2048,
            "expressions": faces, "clips": [a["name"] for a in g.get("animations", [])]}


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    book = os.path.join(OUT, "hunters.json")
    have = {q["id"]: q for q in json.load(open(book))["hunters"]} if os.path.exists(book) else {}
    for who in sys.argv[1:]:
        source = os.path.join(ROOT, "build/characters", who + ".glb")
        have[who] = {**have.get(who, {}), **facts(source, who)}  # The words of the screen for choosing one are written there by hand.
        shutil.copyfile(source, os.path.join(OUT, who + ".glb"))
        print(have[who])
    with open(book, "w") as f:
        json.dump({"hunters": [have[k] for k in (*ORDER, *(k for k in have if k not in ORDER)) if k in have]}, f, indent=1)
        f.write("\n")
