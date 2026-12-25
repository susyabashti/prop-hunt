"""Draw the weapon and glove pictures of the game's menus: python game_pictures.py [name part]

Needs a finished page in build/page. Everything is drawn see-through and twice as large as kept, into
build/game-pictures: each plain weapon and each finish from the side, each pair of gloves on its own, and each pair
around a weapon with every Hunter's arms. Those the menus show also replace the ones in content/ui/pictures. Their
sizes are printed: they must stand in game/ui/catalogue.cpp.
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
OWN_PAIR = 1400, 1120  # The game keeps room for one Hunter's pair, so all of them have this size.


def finished(path, name):
    """Half the size, without the empty border. Colours are weighted by cover, or edges would get a dark rim."""
    large = Image.open(path).convert("RGBa")
    half = large.resize((large.width // 2, large.height // 2), Image.BOX)
    if name.startswith("hands-"):  # Arms and stock go on beyond the edge.
        return half.convert("RGBA")
    border = half.getchannel("a").point(lambda a: 255 * (a > 3)).getbbox()
    if not name.startswith("pair-own-"):
        return half.crop(border).convert("RGBA")
    pair = large.crop([2 * edge for edge in border])
    pair.thumbnail(OWN_PAIR, Image.LANCZOS)
    whole = Image.new("RGBa", OWN_PAIR)
    whole.paste(pair, ((OWN_PAIR[0] - pair.width) // 2, (OWN_PAIR[1] - pair.height) // 2))
    return whole.convert("RGBA")


def main():
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        only = "^game-.*" + "".join(sys.argv[1:2])
        subprocess.run(["node", os.path.join(HERE, "page/stills.mjs"), os.path.join(HERE, "build/page"), tmp, only], check=True)
        for path in sorted(glob.glob(os.path.join(tmp, "*.png"))):
            name = os.path.basename(path).removeprefix("game-").replace(".png", ".webp")
            picture = finished(path, name)
            shown = name.startswith(("hands-", "pair-")) or os.path.exists(os.path.join(MENUS, name))
            for folder in [OUT] + [MENUS] * shown:
                picture.save(os.path.join(folder, name), quality=90, method=6)
            print(f'"{name}", {picture.width}, {picture.height}' + ("  in the menus" if shown else ""))


if __name__ == "__main__":
    main()
