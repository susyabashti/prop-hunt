"""Put the approval page together: python page/assemble.py [--stills]

Reads the models, gloves, arms, clips, artwork and plaza from build/ (see the README for the commands that make them)
and writes a complete page to build/page/. --stills also renders every picture the page shows
before the live 3D is ready, with the page's own code (needs node and Playwright).
"""
import base64
import glob
import json
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "../build")
PAGE = os.path.join(BUILD, "page")
ASSETS = os.path.join(PAGE, "assets")
THREE = "0.186.1"


def three_library(out):
    """The four three.js modules the page needs, straight from the published package."""
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["npm", "pack", f"three@{THREE}", "--silent"], cwd=tmp, check=True, stdout=subprocess.DEVNULL)
        with tarfile.open(glob.glob(os.path.join(tmp, "*.tgz"))[0]) as tar:
            tar.extractall(tmp, filter="data")
        src = os.path.join(tmp, "package")
        for path in ("build/three.module.js", "build/three.core.js", "examples/jsm/loaders/GLTFLoader.js",
                     "examples/jsm/utils/BufferGeometryUtils.js", "examples/jsm/utils/SkeletonUtils.js"):
            with open(os.path.join(src, path)) as fh:
                code = fh.read().replace("from '../utils/", "from './")
            with open(os.path.join(out, os.path.basename(path)), "w") as fh:
                fh.write(code)
        shutil.copy(os.path.join(src, "LICENSE"), os.path.join(out, "three-LICENSE.txt"))


def read_hdr(path):
    """Pixels of a Radiance .hdr file as height x width x 4: red, green, blue, exponent."""
    with open(path, "rb") as fh:
        raw = fh.read()
    start = raw.index(b"\n\n") + 2
    end = raw.index(b"\n", start)
    _, h, _, w = raw[start:end].split()
    h, w, p = int(h), int(w), end + 1
    out = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        p += 4  # row header
        for c in range(4):
            x = 0
            while x < w:
                n = raw[p]
                p += 1
                if n > 128:
                    out[y, x:x + n - 128, c] = raw[p]
                    x, p = x + n - 128, p + 1
                else:
                    out[y, x:x + n, c] = np.frombuffer(raw, np.uint8, n, p)
                    x, p = x + n, p + n
    return out


def header(path):
    """The JSON part of a .glb file."""
    with open(path, "rb") as fh:
        size = struct.unpack("<3I2I", fh.read(20))[3]
        return json.loads(fh.read(size))


def without_pictures(raw):
    """A .glb file less the pictures inside it, which the page loads on their own."""
    size = struct.unpack("<I", raw[12:16])[0]
    doc, data, body, place = json.loads(raw[20:20 + size]), raw[28 + size:], b"", {}
    pictures = {i["bufferView"] for i in doc["images"]}
    for i, view in enumerate(doc["bufferViews"]):
        if i not in pictures:
            place[i], start = len(place), view["byteOffset"]
            view["byteOffset"] = len(body)
            body += data[start:start + view["byteLength"]] + b"\0" * (-view["byteLength"] % 4)
    doc["bufferViews"] = [doc["bufferViews"][i] for i in place]
    for item in doc["accessors"]:
        item["bufferView"] = place[item["bufferView"]]
    for key in ("images", "textures", "samplers"):
        del doc[key]
    doc["materials"] = [{"name": m["name"], "pbrMetallicRoughness": {"metallicFactor": m["pbrMetallicRoughness"]["metallicFactor"]}} for m in doc["materials"]]
    doc["buffers"] = [{"byteLength": len(body)}]
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    return struct.pack("<5I", 0x46546C67, 2, 28 + len(js) + len(body), len(js), 0x4E4F534A) + js + struct.pack("<2I", len(body), 0x004E4942) + body


def as_text(path, name, change=bytes, **more):
    """A shared page may only fetch text, pictures and fonts, so models travel as text."""
    with open(path, "rb") as fh:
        glb = base64.b64encode(change(fh.read())).decode()
    with open(os.path.join(ASSETS, name), "w") as fh:
        json.dump({**more, "glb": glb}, fh)


def main():
    os.makedirs(ASSETS, exist_ok=True)
    for path in glob.glob(os.path.join(HERE, "*.js")) + [os.path.join(HERE, f) for f in ("index.html", "weapons.css")]:
        shutil.copy(path, PAGE)
    if not os.path.exists(os.path.join(PAGE, "lib/three.core.js")):
        three_library(os.path.join(PAGE, "lib"))

    for folder in sorted(glob.glob(os.path.join(BUILD, "models/*/"))):
        name = os.path.basename(os.path.dirname(folder))
        masks = Image.open(os.path.join(folder, name + "-masks.png")).filter(ImageFilter.GaussianBlur(.8))
        masks.save(os.path.join(ASSETS, name + "-masks.jpg"), quality=88, subsampling=0)
        Image.open(os.path.join(folder, name + "-detail.png")).save(os.path.join(ASSETS, name + "-detail.webp"), lossless=True)
        as_text(os.path.join(folder, name + ".glb"), name + ".json")
        clips = os.path.join(BUILD, "clips", name + ".glb")
        doc = header(clips)
        as_text(clips, name + "-clips.json", fov=doc["scenes"][0]["extras"]["fov"], clips={a["name"]: a["extras"] for a in doc["animations"]})

    for path in glob.glob(os.path.join(BUILD, "hands/*.glb")):
        cut = os.path.splitext(os.path.basename(path))[0]
        # the blue channel holds zone numbers, so it must come back exactly
        Image.open(os.path.join(BUILD, f"hands/{cut}-masks.png")).save(os.path.join(ASSETS, f"hands-{cut}-masks.webp"), lossless=True)
        Image.open(os.path.join(BUILD, f"hands/{cut}-detail.png")).save(os.path.join(ASSETS, f"hands-{cut}-detail.webp"), quality=92)
        as_text(path, f"hands-{cut}.json")

    for path in glob.glob(os.path.join(BUILD, "arms/*.glb")):
        hunter = os.path.splitext(os.path.basename(path))[0]
        for sheet, quality in (("color", 90), ("normal", 88), ("orm", 84)):
            Image.open(os.path.join(BUILD, f"arms/{hunter}-{sheet}.png")).save(os.path.join(ASSETS, f"arm-{hunter}-{sheet}.webp"), quality=quality)
        as_text(path, f"arm-{hunter}.json", change=without_pictures)

    for path in glob.glob(os.path.join(BUILD, "patterns/*.png")):
        name = os.path.splitext(os.path.basename(path))[0]
        Image.open(path).convert("RGB").save(os.path.join(ASSETS, f"art-{name}.webp"), quality=88)

    light = read_hdr(os.path.join(BUILD, "plaza.hdr"))
    stacked = np.vstack([light[..., :3], np.repeat(light[..., 3:], 3, 2)])
    Image.fromarray(stacked).save(os.path.join(ASSETS, "plaza-light.webp"), lossless=True)
    Image.open(os.path.join(BUILD, "plaza.png")).convert("RGB").save(os.path.join(ASSETS, "plaza.webp"), quality=86)

    if "--stills" in sys.argv:
        shots = os.path.join(ASSETS, "shots")
        os.makedirs(shots, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["node", os.path.join(HERE, "stills.mjs"), PAGE, tmp, "^(?!game-)"], check=True)
            for path in glob.glob(os.path.join(tmp, "*.png")):
                name, picture = os.path.splitext(os.path.basename(path))[0], Image.open(path)
                if name.startswith("side-"):
                    picture = picture.crop(picture.getbbox())
                    picture.thumbnail((700, 700))
                elif name.startswith("sw-"):
                    picture = picture.convert("RGB").resize((128, 128), Image.LANCZOS)
                picture.save(os.path.join(shots, name + ".webp"), quality=85)


if __name__ == "__main__":
    main()
