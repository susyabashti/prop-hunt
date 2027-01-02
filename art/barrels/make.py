"""Paints the barrel of the logo anew for every entry of content/rewards/barrels.json: content/ui/pictures/barrels.webp.

    node emblems.cjs            # Only after an emblem was changed.
    python make.py

They stand in rows of four, in the order of that list. parts.png says what is hat (80), wood (160) and band (240) in
art/badges/barrel.png. A barrel without an entry in paint.json keeps the colors of the logo.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
CELL, ACROSS = 640, 4

LOGO = np.asarray(Image.open(ROOT / "art/badges/barrel.png").convert("RGBA")).astype(float) / 255
PART = np.asarray(Image.open(HERE / "parts.png")) // 80
LIGHT = LOGO[..., :3] @ [0.299, 0.587, 0.114]
HUE, FULL, BRIGHT = np.moveaxis(np.asarray(Image.fromarray((LOGO[..., :3] * 255).astype("uint8")).convert("HSV")).astype(float) / 255, -1, 0)
ROW, COLUMN = np.mgrid[0:1024, 0:1024]
EYES = (HUE > 0.11) & (HUE < 0.17) & (BRIGHT > 0.85) & (ROW > 330) & (ROW < 430) & (COLUMN > 520) & (COLUMN < 710)
TEAL = (PART != 3) & (HUE > 0.38) & (HUE < 0.58) & (FULL > 0.3)


def ramp(stops: list[str], light: np.ndarray) -> np.ndarray:
    """Dark, middle and light, below them the ink of the outlines."""
    colors = np.array([[0.17, 0.05, 0.03], *[[int(s[i : i + 2], 16) / 255 for i in (1, 3, 5)] for s in stops]])
    return np.stack([np.interp(light, [0, 0.33, 0.55, 0.8], colors[:, j]) for j in range(3)], -1)


def barrel(paint: dict | None, emblem: Image.Image) -> Image.Image:
    whole = LOGO.copy()
    if paint:
        new = np.select([(PART == 1)[..., None], (PART == 2)[..., None]], [ramp(paint["hat"], LIGHT * 1.18), ramp(paint["wood"], LIGHT)], ramp(paint["band"], LIGHT))
        new[EYES], new[TEAL] = LOGO[EYES][:, :3], ramp(paint["band"], LIGHT)[TEAL]
        ink = np.clip((LIGHT - 0.13) / 0.12, 0, 1)[..., None]
        whole[..., :3] = LOGO[..., :3] * (1 - ink) + new * ink
    picture = Image.fromarray((np.clip(whole, 0, 1) * 255).astype("uint8"), "RGBA")
    size = 256
    picture.alpha_composite(emblem.convert("RGBA").resize((size, size), Image.LANCZOS), (497 - size // 2, 664 - size // 2))
    return picture


if __name__ == "__main__":
    kinds = json.loads((ROOT / "content/rewards/barrels.json").read_text())["barrels"]
    paints = json.loads((HERE / "paint.json").read_text())
    sheet = Image.new("RGBA", (ACROSS * CELL, -(-len(kinds) // ACROSS) * CELL))
    for i, kind in enumerate(kinds):
        one = barrel(paints.get(kind["id"]), Image.open(HERE / f"emblems/{kind['id']}.png"))
        sheet.paste(one.resize((CELL, CELL), Image.LANCZOS), (i % ACROSS * CELL, i // ACROSS * CELL))
    sheet.save(ROOT / "content/ui/pictures/barrels.webp", quality=90, method=6)
    print("barrels", sheet.size)
