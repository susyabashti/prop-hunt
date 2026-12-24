"""Render the pictures of a map setting with the finished props standing in it.

    python art/props/settings/render.py plaza [picture ...] --props content/props --out <page>/img

Settings: plaza, attic, pier. Without names it renders every picture that the setting lists.
"""
import argparse
import importlib
import os
import sys
import tempfile
import time

from PIL import Image, ImageEnhance

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kit import build, setting  # noqa: E402


def finish(png, webp):
    """The small lift in colour and contrast that the live viewer also has."""
    im = ImageEnhance.Color(Image.open(png).convert("RGB")).enhance(1.14)
    ImageEnhance.Contrast(im).enhance(1.05).save(webp, quality=86, method=5)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("setting", choices=("plaza", "attic", "pier"))
    ap.add_argument("pictures", nargs="*")
    ap.add_argument("--props", default="content/props", help="folder with the baked props, one folder per map")
    ap.add_argument("--out", required=True)
    ap.add_argument("--spp", type=int, default=26, help="light samples per pixel")
    ap.add_argument("--scale", type=float, default=1.0, help="picture size, for quick checks")
    ap.add_argument("--threads", type=int, default=0)
    a = ap.parse_args()
    s = build.reset()
    if a.threads:
        s.render.threads_mode, s.render.threads = "FIXED", a.threads
    mod = importlib.import_module(f"settings.{a.setting}")
    for make in mod.GROUPS:
        make()
    for slug, places in mod.PLACES.items():
        path = os.path.join(a.props, mod.MAP, slug + ".glb")
        if os.path.exists(path):
            setting.load_prop(path, places)
        else:
            print("no model yet for", slug)
    mod.light(s)
    os.makedirs(a.out, exist_ok=True)
    for name in a.pictures or mod.PICTURES:
        p, t = mod.PICTURES[name], time.time()
        w, h = p.get("res", (320, 320))
        with tempfile.TemporaryDirectory() as tmp:
            png = os.path.join(tmp, "picture.png")
            setting.picture(s, png, p["eye"], p["at"], p["lens"],
                            (int(w * a.scale), int(h * a.scale)), a.spp, p.get("ev", .9))
            finish(png, os.path.join(a.out, f"{mod.MAP}-{name}.webp"))
        print("picture", name, f"{time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
