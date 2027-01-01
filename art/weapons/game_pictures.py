"""Draw the weapon and glove pictures of the game's menus: python game_pictures.py [name part]

Needs a finished page in build/page. Everything is drawn see-through and twice as large as kept, into
build/game-pictures: each plain weapon from the side, each pair of gloves on its own, and each pair around a weapon
with every Hunter's arms. Those the menus show also replace the ones in content/ui/pictures. Their sizes are printed:
they must stand in game/ui/catalogue.cpp.

Every weapon in every finish that fits it goes into one picture, weapon-skins.webp: a row for each weapon, which begins with
the plain one and has its finishes in the order of the game's list. `python game_pictures.py look-<weapon>` draws only one row
and leaves the others as they are. Do that for a new weapon, and for every weapon that got a new finish.
"""
import glob
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build/game-pictures")
MENUS = os.path.join(HERE, "../../content/ui/pictures")
GAME = os.path.join(HERE, "../../game")
OWN_PAIR = 1400, 1120  # The game keeps room for one Hunter's pair, so all of them have this size.
SKIN = 440, 208  # One weapon in one finish, kSkinCell in game/ui/catalogue.cpp.
SKIN_EDGE = 2  # Empty all around, so that no neighbour shows when it is drawn smaller.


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


def ids(path, table, pattern):
    """What a pattern finds in a table of the game's code, in its order. Mostly ids."""
    with open(os.path.join(GAME, path), encoding="utf-8") as file:
        return re.findall(pattern, file.read().split(table)[1].split("\n};")[0])


def skins(folder):
    """Put the drawn looks into the one picture. Those that were not drawn stay as they are."""
    weapons = ids("sim/weapons.cpp", "Weapon kWeapons[]", r'\.id = "([^"]+)"')
    finishes = ids("ui/catalogue.cpp", "Finish kFinishes[]", r'\n    \{"([^"]+)"')
    home = dict(ids("progress/skins.cpp", "SkinKind kSkins[]", r'\n    \{"([^"]+)", "([^"]*)"'))
    rows = [["plain"] + [f for f in finishes if home[f] in ("", weapon)] for weapon in weapons]
    sheet = Image.new("RGBa", (SKIN[0] * max(map(len, rows)), SKIN[1] * len(weapons)))
    path = os.path.join(MENUS, "weapon-skins.webp")
    if os.path.exists(path):  # New weapons are always added at the end.
        sheet.paste(Image.open(path).convert("RGBa"))
    drawn = 0
    for row, weapon in enumerate(weapons):
        for column, finish in enumerate(rows[row]):
            look = os.path.join(folder, f"game-look-{weapon}--{finish}.png")
            if not os.path.exists(look):
                continue
            picture = Image.open(look).convert("RGBa")
            picture = picture.crop(picture.getchannel("a").point(lambda a: 255 * (a > 3)).getbbox())
            scale = min((SKIN[0] - 2 * SKIN_EDGE) / picture.width, (SKIN[1] - 2 * SKIN_EDGE) / picture.height)
            picture = picture.resize((round(picture.width * scale), round(picture.height * scale)), Image.LANCZOS)
            cell = Image.new("RGBa", SKIN)
            cell.paste(picture, ((SKIN[0] - picture.width) // 2, (SKIN[1] - picture.height) // 2))
            sheet.paste(cell, (column * SKIN[0], row * SKIN[1]))
            drawn += 1
    if drawn:
        sheet.convert("RGBA").save(path, quality=88, method=6)
        print(f"weapon-skins.webp, {drawn} of {sum(map(len, rows))} drawn")


def main():
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        only = "^game-.*" + "".join(sys.argv[1:2])
        subprocess.run(["node", os.path.join(HERE, "page/stills.mjs"), os.path.join(HERE, "build/page"), tmp, only], check=True)
        skins(tmp)
        for path in sorted(set(glob.glob(os.path.join(tmp, "*.png"))) - set(glob.glob(os.path.join(tmp, "game-look-*")))):
            name = os.path.basename(path).removeprefix("game-").replace(".png", ".webp")
            picture = finished(path, name)
            shown = name.startswith(("hands-", "pair-")) or os.path.exists(os.path.join(MENUS, name))
            for folder in [OUT] + [MENUS] * shown:
                picture.save(os.path.join(folder, name), quality=90, method=6)
            print(f'"{name}", {picture.width}, {picture.height}' + ("  in the menus" if shown else ""))


if __name__ == "__main__":
    main()
