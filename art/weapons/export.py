"""Write the game's files to content/weapons/: python export.py [weapon ...]

Run it after everything in build/ is made (see the README). With names it writes only these weapons and looks.json, and
only they and the gloves have to be in build/. For each weapon:

  <weapon>.glb            its parts, sockets, both hands' bones and every clip. No hands: the game adds gloves and arms
  <weapon>-marks.jpg      red occlusion, green edges, blue crevices
  <weapon>-detail.png     red and green slope, blue depth of engraving, pins and seams
  carried/<weapon>.glb    a light version for the weapons other players hold
  gloves/<model>.glb      a pair of gloves, with -marks.png (blue holds zone numbers) and -detail.jpg
  arms/<hunter>.glb       a Hunter's forearms and sleeves, with finished pictures inside
  patterns/<art>.png      artwork the finishes put on
  looks.json              materials, finishes, gloves and wear, from page/data.js
"""
import glob
import io
import json
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageFilter

from bundle import BUILD, HERE, animated, read, write
from carried import light

OUT = os.path.join(HERE, "../../content/weapons")
ARM_SHEETS = ("color", "normal", "surface")


def name_of(path):
    return os.path.splitext(os.path.basename(path))[0]


def jpeg(picture, quality):
    out = io.BytesIO()
    picture.convert("RGB").save(out, "JPEG", quality=quality, subsampling=0)
    return out.getvalue()


def save(path, raw):
    with open(os.path.join(OUT, path), "wb") as fh:
        fh.write(raw)


def weapon(name):
    bones, extras = animated(name, lambda b: b.add(os.path.join(BUILD, "hands/work.glb"), shapes=False))
    bones.save(os.path.join(OUT, name + ".glb"), bones.named("weapon"), extras)
    folder = os.path.join(BUILD, "models", name)
    save(name + "-marks.jpg", jpeg(Image.open(os.path.join(folder, name + "-masks.png")).filter(ImageFilter.GaussianBlur(.8)), 92))
    shutil.copy(os.path.join(folder, name + "-detail.png"), os.path.join(OUT, name + "-detail.png"))
    count = light(name, os.path.join(OUT, "carried", name + ".glb"))
    print(f"{name}: {bones.triangles():,} triangles, carried {count:,}")


def arms(path):
    """The same file with JPEG pictures, which take a third of the room, and with names on them."""
    doc, data = read(path)
    sheets = {image["bufferView"]: i for i, image in enumerate(doc["images"])}
    body = b""
    for i, view in enumerate(doc["bufferViews"]):
        raw = data[view.get("byteOffset", 0):][:view["byteLength"]]
        if i in sheets:
            raw = jpeg(Image.open(io.BytesIO(raw)), 95)
        view.update(byteOffset=len(body), byteLength=len(raw))
        body += raw + b"\0" * (-len(raw) % 4)
    doc["images"] = [{**image, "mimeType": "image/jpeg", "name": f"{name_of(path)}-arm-{sheet}"} for image, sheet in zip(doc["images"], ARM_SHEETS)]
    write(os.path.join(OUT, "arms", os.path.basename(path)), doc, body)


def looks():
    """Finishes and materials, with where the middle of each weapon is and how large it is, in millimetres."""
    out = json.loads(subprocess.run(["node", os.path.join(HERE, "page/looks.mjs")], check=True, capture_output=True, text=True).stdout)
    with open(os.path.join(OUT, "looks.json")) as fh:
        before = {item["id"]: item for item in json.load(fh)["weapons"]}
    for item in out["weapons"]:
        model = os.path.join(BUILD, "models", item["id"], item["id"] + ".glb")
        if not os.path.exists(model):
            item.update({k: before[item["id"]][k] for k in ("middle", "size")})
            continue
        doc, _ = read(model)
        boxes = [doc["accessors"][p["attributes"]["POSITION"]] for m in doc["meshes"] for p in m["primitives"]]
        low, high = ([pick(b[key][k] for b in boxes) * 1000 for k in range(3)] for pick, key in ((min, "min"), (max, "max")))
        item["middle"] = [round((low[k] + high[k]) / 2, 2) for k in range(3)]
        item["size"] = [round(high[k] - low[k], 2) for k in range(3)]
    with open(os.path.join(OUT, "looks.json"), "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")


def main():
    for folder in ("carried", "gloves", "arms", "patterns"):
        os.makedirs(os.path.join(OUT, folder), exist_ok=True)
    looks()
    for name in sys.argv[1:]:
        weapon(name)
    if sys.argv[1:]:
        return
    for path in sorted(glob.glob(os.path.join(BUILD, "clips/*.glb"))):
        weapon(name_of(path))
    for path in sorted(glob.glob(os.path.join(BUILD, "hands/*.glb"))):
        model = name_of(path)
        shutil.copy(path, os.path.join(OUT, "gloves", model + ".glb"))
        shutil.copy(os.path.join(BUILD, f"hands/{model}-masks.png"), os.path.join(OUT, f"gloves/{model}-marks.png"))
        save(f"gloves/{model}-detail.jpg", jpeg(Image.open(os.path.join(BUILD, f"hands/{model}-detail.png")), 95))
    for path in sorted(glob.glob(os.path.join(BUILD, "arms/*.glb"))):
        arms(path)
    for path in sorted(glob.glob(os.path.join(BUILD, "patterns/*.png"))):
        Image.open(path).convert("RGB").save(os.path.join(OUT, "patterns", os.path.basename(path)))
    print(f"{sum(os.path.getsize(p) for p in glob.glob(os.path.join(OUT, '**/*.*'), recursive=True)) / 1e6:.0f} MB in content/weapons")


if __name__ == "__main__":
    main()
