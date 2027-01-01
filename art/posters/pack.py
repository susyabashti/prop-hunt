"""Puts the finished papers, portraits and the stamp into one picture for the game.

    python pack.py out                   # Writes content/ui/pictures/posters.webp.

Where each of them is in there is also in game/ui/catalogue.cpp.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter as soft

from portraits import WANTED

HERE = Path(__file__).resolve().parent
TO = HERE.parents[1] / "content/ui/pictures/posters.webp"
WHOLE = (2512, 2104)
SMALL, LARGE, STAMP = (408, 312), (500, 382), (460, 200)
RED = (168, 30, 22)


def stamp() -> Image.Image:
    """What a wanted poster gets once it is done: red ink from a rubber stamp that did not touch everywhere."""
    fine, dice = 3, np.random.default_rng(12)
    wide, high = STAMP[0] * fine, STAMP[1] * fine
    ink = Image.new("L", (wide, high))
    draw = ImageDraw.Draw(ink)
    draw.rounded_rectangle([12, 12, wide - 12, high - 12], 54, outline=255, width=27)
    draw.rounded_rectangle([54, 54, wide - 54, high - 54], 27, outline=255, width=8)
    size = 10
    while draw.textbbox((0, 0), "CAUGHT", font=ImageFont.truetype(HERE / "rye.ttf", size))[2] < wide * 0.84:
        size += 2
    draw.text((wide / 2, high / 2), "CAUGHT", 255, ImageFont.truetype(HERE / "rye.ttf", size), anchor="mm")
    ink = soft(np.asarray(ink) / 255, 1.5)
    worn = soft(dice.normal(size=ink.shape), 4) * 10 + soft(dice.normal(size=ink.shape), 40) * 60
    ink *= np.clip(1.25 - 0.55 * np.clip(worn, 0, 1.9), 0.06, 1) * (1 - 0.15 * dice.random(ink.shape))
    out = np.zeros((high, wide, 4))
    out[..., :3], out[..., 3] = RED, np.clip(ink, 0, 1) * 232
    return Image.fromarray(out.round().astype("uint8")).resize(STAMP, Image.LANCZOS)


if __name__ == "__main__":
    out, whole = Path(sys.argv[1]), Image.new("RGBA", WHOLE)
    x = 0
    for name in ("small-1", "small-2", "small-3", "big"):
        paper = Image.open(out / f"paper-{name}.png")
        whole.paste(paper, (x, 0))
        x += paper.width
    for i, name in enumerate(WANTED):
        # Four below the small papers, six in the next row, and then the five large ones.
        at, size = ((i * SMALL[0], 878), SMALL) if i < 4 else (((i - 4) * SMALL[0], 1194), SMALL) if i < 10 else (((i - 10) * LARGE[0], 1508), LARGE)
        whole.paste(Image.open(out / f"portrait-{name}.png").resize(size, Image.LANCZOS), at)
    whole.paste(stamp(), (0, 1894))
    whole.save(TO, quality=90, method=6)
    print(whole.size, TO.stat().st_size // 1000, "KB")
