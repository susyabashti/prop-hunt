"""Make the files the game uses from the logo kit: python make.py

Reads kit/wide.png and kit/app-icon.png. Writes content/ui/pictures/logo.webp, whose size is printed and must stand in
game/ui/catalogue.cpp, and the barrel of the Mac app's icon in platforms/macos/AppIcon.icon. The drawing stays as it is.
Only its edges are repaired. Needs Pillow, NumPy and SciPy.
"""
import json
import os

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(HERE, "../../content/ui/pictures/logo.webp")
ICON = os.path.join(HERE, "../../platforms/macos/AppIcon.icon")

LOGO_WIDTH = 1650                        # As wide as the main menu shows it on a 5K display.
ROOM, DROP, BLUR, SHADE = 48, 22, 16, 0.4  # The logo's shadow, in pixels of the finished picture.
INK = 0x2B, 0x1D, 0x16                   # kInk in game/ui/theme.h.


def wide_logo():
    """The barrel with the name beside it, cut out cleanly, with a soft shadow below."""
    pixels = np.asarray(Image.open(os.path.join(HERE, "kit/wide.png")).convert("RGBA")).astype(np.float32)
    colour, cover = pixels[..., :3], pixels[..., 3]
    # The kit's drawing is a little see-through all over and has a faint haze around it.
    cover = np.clip((cover - 12) / (240 - 12), 0, 1)

    # Between the two lines of the name are small holes, through which a busy background would show as specks. They get
    # the colour of the outline. The bullet hole in the hat stays a hole: it is the one in the left third.
    holes, _ = ndimage.label(cover < 0.98)
    outside = holes[0, 0]
    outline = np.median(colour[(cover == 1) & (colour.max(-1) < 70)], 0)
    for i, where in enumerate(ndimage.find_objects(holes), 1):
        if i != outside and where[1].start > pixels.shape[1] / 3:
            hole = ndimage.binary_dilation(holes == i, iterations=2)
            colour[hole], cover[hole] = outline, 1

    # Colours count by their cover while the picture shrinks, or the edges would get a rim.
    whole = np.dstack([colour * cover[..., None], cover * 255]).round().astype(np.uint8)
    box = Image.fromarray(whole[..., 3]).getbbox()
    size = LOGO_WIDTH, round(LOGO_WIDTH * (box[3] - box[1]) / (box[2] - box[0]))
    logo = Image.fromarray(whole, "RGBa").resize(size, Image.LANCZOS, box)

    drawn = Image.new("RGBa", (size[0] + 2 * ROOM, size[1] + 2 * ROOM))
    drawn.paste(logo, (ROOM, ROOM))
    shadow = Image.new("L", drawn.size)
    shadow.paste(logo.getchannel("a"), (ROOM, ROOM + DROP))
    shadow = np.asarray(shadow.filter(ImageFilter.GaussianBlur(BLUR))).astype(np.float32) / 255 * SHADE
    front = np.asarray(drawn).astype(np.float32)
    front += np.dstack([shadow * c for c in (*INK, 255)]) * (1 - front[..., 3:] / 255)
    out = Image.fromarray(front.round().clip(0, 255).astype(np.uint8), "RGBa").convert("RGBA")
    out.save(LOGO, quality=92, alpha_quality=100, method=6)
    print("logo.webp", out.size, os.path.getsize(LOGO) // 1000, "KB")


def app_icon():
    """The barrel without its background, which macOS fills in itself: another one when icons are dark."""
    pixels = np.asarray(Image.open(os.path.join(HERE, "kit/app-icon.png")).convert("RGB")).astype(np.float32)
    paper = np.median(pixels[:40, :40].reshape(-1, 3), 0)
    parts, _ = ndimage.label(np.abs(pixels - paper).max(-1) < 14)
    size = ndimage.sum_labels(np.ones(parts.shape), parts, range(parts.max() + 1))
    rim = set(np.unique(np.concatenate([parts[0], parts[:, 0], parts[:, -1]]))) - {0}
    hole = parts[340, 945]  # Through the brim of the hat.
    background = np.isin(parts, [p for p in rim | {hole} if p and size[p] > 60])

    # Next to the background lies the dark outline. A pixel between the two is part of each.
    near = ndimage.binary_dilation(background, iterations=4) & ~background
    dark = np.median(pixels[pixels.max(-1) < 70], 0)
    along = ((pixels - paper) @ (dark - paper)) / ((dark - paper) @ (dark - paper))
    cover = np.where(background, 0, np.where(near, np.clip(along, 0, 1), 1))
    colour = np.where((near & (cover < 1))[..., None] | background[..., None], dark, pixels)

    out = np.dstack([colour, cover * 255]).round().astype(np.uint8)
    Image.fromarray(out, "RGBA").save(os.path.join(ICON, "Assets/barrel.png"), optimize=True)

    def solid(rgb):
        return {"solid": "srgb:" + ",".join(f"{c / 255:.5f}" for c in rgb) + ",1.00000"}

    icon = {
        "fill-specializations": [{"value": solid(paper)}, {"appearance": "dark", "value": solid((0x2B, 0x3D, 0x57))}],
        "groups": [{
            "layers": [{"glass": False, "image-name": "barrel.png", "name": "barrel"}],
            "shadow": {"kind": "none", "opacity": 0},
            "specular": False,
            "translucency": {"enabled": False, "value": 0},
        }],
        "supported-platforms": {"squares": ["macOS"]},
    }
    with open(os.path.join(ICON, "icon.json"), "w") as f:
        json.dump(icon, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    wide_logo()
    app_icon()
