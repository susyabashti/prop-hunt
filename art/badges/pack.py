"""Puts the finished pictures of the level badges and the barrel where the menus find them.

    python run.py levels 640 96 out 1 2 3 ...     # Draws badges, see README.md.
    python pack.py out                            # Writes content/ui/pictures/level-badges.webp and barrel.webp.

`level-badges.webp` has eight badges in a row and five rows, level 1 first. The sizes are in game/ui/catalogue.cpp.
"""
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
TO = HERE.parents[1] / "content/ui/pictures"
ACROSS, DOWN, CELL = 8, 5, 320
BARREL = 720


def badges(folder: Path) -> None:
    all_of_them = Image.new("RGBA", (ACROSS * CELL, DOWN * CELL))
    for level in range(1, ACROSS * DOWN + 1):
        one = Image.open(folder / f"levels-{level}.png").convert("RGBA").resize((CELL, CELL), Image.LANCZOS)
        all_of_them.paste(one, ((level - 1) % ACROSS * CELL, (level - 1) // ACROSS * CELL))
    all_of_them.save(TO / "level-badges.webp", quality=88, method=6)
    print("level-badges.webp", all_of_them.size)


def barrel() -> None:
    picture = Image.open(HERE / "barrel.png").convert("RGBA").resize((BARREL, BARREL), Image.LANCZOS)
    picture.save(TO / "barrel.webp", quality=90, method=6)
    print("barrel.webp", picture.size)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        badges(Path(sys.argv[1]))
    barrel()
