"""Draw the weapon pictures of the game's menus: python game_pictures.py [name part]

Needs a finished page in build/page. Every plain weapon and every finish is drawn from the side, see-through and
twice as large as kept, into build/game-pictures. Those the menus show also replace the ones in
content/ui/pictures. Their sizes are printed: they must stand in game/ui/catalogue.cpp.
"""
import glob
import os
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build/game-pictures")
MENUS = os.path.join(HERE, "../../content/ui/pictures")


def finished(path):
    """Half the size, without the empty border. Colours are weighted by cover, or edges would get a dark rim."""
    picture = Image.open(path).convert("RGBa")
    picture = picture.resize((picture.width // 2, picture.height // 2), Image.BOX).convert("RGBA")
    return picture.crop(picture.getchannel("A").point(lambda a: 255 * (a > 3)).getbbox())


def main():
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        only = "^game-.*" + "".join(sys.argv[1:2])
        subprocess.run(["node", os.path.join(HERE, "page/stills.mjs"), os.path.join(HERE, "build/page"), tmp, only], check=True)
        for path in sorted(glob.glob(os.path.join(tmp, "*.png"))):
            name = os.path.basename(path).removeprefix("game-").replace(".png", ".webp")
            picture = finished(path)
            shown = os.path.exists(os.path.join(MENUS, name))
            for folder in [OUT] + [MENUS] * shown:
                picture.save(os.path.join(folder, name), quality=90, method=6)
            print(f'"{name}", {picture.width}, {picture.height}' + ("  in the menus" if shown else ""))


if __name__ == "__main__":
    main()
