"""Draw the weapon and glove pictures of the game's menus: python game_pictures.py [name part]

Needs a finished page in build/page. Everything is drawn see-through and twice as large as kept, into
build/game-pictures: each plain weapon from the side, each pair of gloves on its own, and each pair around a weapon
with every Hunter's arms. Those the menus show also replace the ones in content/ui/pictures. Their sizes are printed:
they must stand in game/ui/catalogue.cpp.

Every skin also goes small into a sheet, one sheet for each barrel and skins-plain.webp for the weapons without one.
`python game_pictures.py look-<weapon>` draws the skins of one weapon, and `look-<weapon>--<look>` a single one. Only the sheets
they are in change. Do that for a new weapon and for every new skin, after it is in content/rewards/skins.json.
"""
import glob
import json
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
SKIN = 440, 208  # One weapon in one look.
ACROSS = 4  # Side by side in a sheet.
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


def skins(folder):
    """Put the drawn looks into their sheets. One that is in a sheet stays at its place there. A new one goes to the end of its
    barrel's sheet, so the other sheets do not change. skin-sheets.json says what is where, and the game reads it from there."""
    with open(os.path.join(GAME, "sim/weapons.cpp"), encoding="utf-8") as file:
        weapons = re.findall(r'\.id = "([^"]+)"', file.read().split("Weapon kWeapons[]")[1].split("\n};")[0])
    with open(os.path.join(HERE, "../../content/rewards/skins.json"), encoding="utf-8") as file:
        barrels = {f"{s['weapon']}/{s['look']}": s["barrel"] for s in json.load(file)["skins"]}
    index, sheets = os.path.join(MENUS, "skin-sheets.json"), {}
    if os.path.exists(index):
        with open(index, encoding="utf-8") as file:
            sheets = {s["file"]: s["has"] for s in json.load(file)["sheets"]}
    drawn = {}
    for name in [f"{w}/plain" for w in weapons] + list(barrels):
        path = os.path.join(folder, f"game-look-{name.replace('/', '--')}.png")
        if not os.path.exists(path):
            continue
        sheet = next((file for file, has in sheets.items() if name in has), f"skins-{barrels.get(name, 'plain') or 'old'}.webp")
        if name not in sheets.setdefault(sheet, []):
            sheets[sheet].append(name)
        drawn.setdefault(sheet, {})[sheets[sheet].index(name)] = path
    for sheet, looks in drawn.items():
        picture = Image.new("RGBa", (SKIN[0] * ACROSS, SKIN[1] * -(-len(sheets[sheet]) // ACROSS)))
        if os.path.exists(os.path.join(MENUS, sheet)) and len(looks) < len(sheets[sheet]):
            picture.paste(Image.open(os.path.join(MENUS, sheet)).convert("RGBa"))
        for place, path in looks.items():
            look = Image.open(path).convert("RGBa")
            look = look.crop(look.getchannel("a").point(lambda a: 255 * (a > 3)).getbbox())
            scale = min((SKIN[0] - 2 * SKIN_EDGE) / look.width, (SKIN[1] - 2 * SKIN_EDGE) / look.height)
            look = look.resize((round(look.width * scale), round(look.height * scale)), Image.LANCZOS)
            cell = Image.new("RGBa", SKIN)
            cell.paste(look, ((SKIN[0] - look.width) // 2, (SKIN[1] - look.height) // 2))
            picture.paste(cell, (place % ACROSS * SKIN[0], place // ACROSS * SKIN[1]))
        picture.convert("RGBA").save(os.path.join(MENUS, sheet), quality=88, method=6)
        print(f"{sheet}, {len(looks)} of {len(sheets[sheet])} drawn")
    if drawn:
        rows = ",\n ".join(json.dumps({"file": sheet, "has": has}) for sheet, has in sheets.items())
        with open(index, "w", encoding="utf-8") as file:
            file.write(f'{{"format": 1, "across": {ACROSS}, "cell": {list(SKIN)}, "edge": {SKIN_EDGE},\n"sheets": [\n {rows}\n]}}\n')
    if missing := [n for n in barrels if not any(n in has for has in sheets.values())]:
        print("Not drawn yet: " + ", ".join(missing))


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
