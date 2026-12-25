"""Put the approval page together: python page/assemble.py [--stills]

Reads the models, gloves, clips, artwork and plaza from build/ (see the README for the commands that make them)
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


def as_text(path, name, **more):
    """A shared page may only fetch text, pictures and fonts, so models travel as text."""
    with open(path, "rb") as fh:
        glb = base64.b64encode(fh.read()).decode()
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
            subprocess.run(["node", os.path.join(HERE, "stills.mjs"), PAGE, tmp], check=True)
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
