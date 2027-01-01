"""Puts the finished pictures of the badges and the barrel where the menus find them.

    python run.py levels 640 96 out 1 2 3 ...     # Draws badges, see README.md.
    python pack.py out                            # Writes the sheets below, and barrel.webp, to content/ui/pictures.
                                                  # Levels drawn 800 wide or more also get a file each, for the reveal.

Only the sheets whose pictures are all in that folder are written. How many there are in a row, and in which order, is also in
game/ui/catalogue.cpp.
"""
import json
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
TO = HERE.parents[1] / "content/ui/pictures"
BARREL = 720
LARGE = 800
EARNED = "quick-draw posse bullseye close-shave old-school last-second bounty ghost last-standing nerves close-call fox".split()  # As in game/sim/honours.h.
GIFTS = "lemon button gull-feather toy-block small-cog apple marble seashell gold-leaf pencil cork clay-cup vine-leaf wood-shaving tin-mug gold-coin".split()  # As in game/sim/prop_looks.cpp.
BARRELS = [b["id"] for b in json.loads((HERE.parents[1] / "content/rewards/barrels.json").read_text())["barrels"]]
SHEETS = {  # The pictures of each, in rows of so many, so many pixels wide.
    "level-badges": ([f"levels-{n}" for n in range(1, 41)], 8, 320),
    "weapon-badges": ([f"mastery-{n}" for n in range(1, 21)], 5, 320),
    "earned-badges": ([f"earned-{name}" for name in EARNED], 4, 440),
    "barrel-badges": ([f"series-{barrel}" for barrel in BARRELS], 4, 440),  # A mixed barrel has none, so its place stays empty.
    "year-badges-2027": ([f"year-2027-{n}" for n in range(1, 6)], 5, 960),
}


def sheet(name: str, folder: Path) -> None:
    pictures, across, cell = SHEETS[name]
    files = [folder / f"{picture}.png" for picture in pictures]
    missing = [f.name for f in files if not f.exists()]
    if missing and (name != "barrel-badges" or len(missing) == len(files)):
        print(name, "is left as it is, without", ", ".join(missing[:3]))
        return
    whole = Image.new("RGBA", (across * cell, -(-len(files) // across) * cell))
    for i, f in enumerate(files):
        if f.name in missing:
            print(name, "has nothing for", f.stem)
            continue
        one = Image.open(f).convert("RGBA").resize((cell, cell), Image.LANCZOS)
        whole.paste(one, (i % across * cell, i // across * cell))
    whole.save(TO / f"{name}.webp", quality=88, method=6)
    print(name, whole.size)


def gifts(folder: Path) -> None:
    """Two rows of small things, and below them the barrel they are tried out on, twice as large."""
    files = [folder / f"gifts-{name}.png" for name in [*GIFTS, "barrel"]]
    if not all(f.exists() for f in files):
        return
    cell, whole = 320, Image.new("RGBA", (2560, 1280))
    for i, f in enumerate(files):
        size = cell if i < len(GIFTS) else 2 * cell
        whole.paste(Image.open(f).convert("RGBA").resize((size, size), Image.LANCZOS), (i % 8 * cell, i // 8 * cell))
    whole.save(TO / "prop-gifts.webp", quality=88, method=6)
    print("prop-gifts", whole.size)


def spin(folder: Path) -> None:
    """The barrel once around its own axis, in sixteen steps."""
    files = [folder / f"gifts-barrel@{step}.png" for step in range(16)]
    if not all(f.exists() for f in files):
        return
    cell, whole, rim = 400, Image.new("RGBA", (1600, 1600)), []
    for i, f in enumerate(files):
        picture = Image.open(f).convert("RGBA").resize((cell, cell), Image.LANCZOS)
        # The tap moves the middle of the model away from the barrel's own, so the rim says where that is.
        left, _, right, _ = picture.crop((0, 0, cell, cell // 4)).getchannel("A").point(lambda a: 255 * (a > 128)).getbbox()
        rim.append((left + right) / 2)
        still = picture.transform(picture.size, Image.AFFINE, (1, 0, rim[i] - rim[0], 0, 1, 0), Image.BICUBIC)
        whole.paste(still, (i % 4 * cell, i // 4 * cell))
    whole.save(TO / "barrel-spin.webp", quality=86, method=6)
    print("barrel-spin", whole.size)


def large(folder: Path) -> None:
    """The badges of the levels again, each in a file of its own: a new one fills half the screen when it is reached."""
    for f in folder.glob("levels-*.png"):
        picture = Image.open(f).convert("RGBA")
        if picture.width < LARGE:
            continue                               # Drawn for the sheet.
        picture.resize((LARGE, LARGE), Image.LANCZOS).save(TO / f"level-{f.stem.split('-')[1]}.webp", quality=86, method=6)


def seat(folder: Path) -> None:
    """What a new level's badge is locked into, and beside it the collar that turns."""
    files = [folder / f"seat-{part}.png" for part in ("seat", "collar")]
    if not all(f.exists() for f in files):
        return
    whole = Image.new("RGBA", (1800, 900))
    for i, f in enumerate(files):
        whole.paste(Image.open(f).convert("RGBA").resize((900, 900), Image.LANCZOS), (i * 900, 0))
    whole.save(TO / "level-seat.webp", quality=90, method=6)
    print("level-seat", whole.size)


def barrel() -> None:
    picture = Image.open(HERE / "barrel.png").convert("RGBA").resize((BARREL, BARREL), Image.LANCZOS)
    picture.save(TO / "barrel.webp", quality=90, method=6)
    print("barrel", picture.size)


if __name__ == "__main__":
    for folder in sys.argv[1:]:
        for name in SHEETS:
            sheet(name, Path(folder))
        gifts(Path(folder))
        spin(Path(folder))
        large(Path(folder))
        seat(Path(folder))
    barrel()
