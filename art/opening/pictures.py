"""The two pictures of the opening: python3 art/opening/pictures.py

Writes content/ui/opening/hills.webp, misty mountains as in Chinese ink paintings, the far ones in red and the near ones in green,
and logo.webp, the logo of the studio, its last stroke in green and all others in red. The game mixes the colours itself.
logo.json holds the outlines of the logo's eleven pieces, as in the studio's own kit. Needs NumPy, SciPy, Pillow and Shapely.
"""
import json
import os
import re

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter1d, zoom
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "../../content/ui/opening")
MIDDLE = 878, 475  # Of the logo's drawing.


def noise(w, h, seed, sx, sy, octaves):
    r = np.random.default_rng(seed)
    n, a, total = np.zeros((h, w)), 1, 0
    for k in range(octaves):
        gx, gy = max(2, int(w / sx * 2 ** k) + 3), max(2, int(h / sy * 2 ** k) + 3)
        n += a * zoom(r.random((gy, gx)), (h / (gy - 2.), w / (gx - 2.)), order=1)[:h, :w]
        total += a
        a *= .55
    return n / total


def mountains(w, h, seed, peaks, base, dark, fade):
    """How much ink lies on the paper. Each peak has a middle, a width and a height. The ink fades away downwards."""
    r = np.random.default_rng(seed)
    x, y = np.arange(w), np.mgrid[0:h, 0:w][0].astype(float)
    high = np.zeros(w)
    for middle, wide, tall in peaks:
        high = np.maximum(high, tall * np.exp(-np.abs((x - middle) / wide) ** 2.7))
    rough = gaussian_filter1d(r.standard_normal(w), 6) * 20 + gaussian_filter1d(r.standard_normal(w), 22) * 50 + gaussian_filter1d(r.standard_normal(w), 1.6) * 4
    deep = y - (base - high - rough * np.clip(high / 120, 0, 1))[None]
    inside, below = np.clip(deep / 1.5, 0, 1) * (y <= base), np.clip(deep, 0, None)
    paper = .62 + .6 * noise(w, h, seed + 5, 26, 130, 4) + .35 * np.exp(-below / 9)
    return np.clip(inside * np.exp(-below / fade) * paper * dark, 0, .97)


def hills():
    w, h, base = 2880, 560, 559
    far = [mountains(w, h, 3, [(300, 150, 190), (560, 120, 150), (820, 110, 200), (1080, 130, 150), (1300, 95, 190), (1470, 120, 130), (1700, 130, 170),
                               (1950, 150, 160), (2250, 130, 210), (2600, 150, 180)], base, .30, 95),
           mountains(w, h, 8, [(180, 130, 300), (520, 100, 260), (840, 130, 300), (1040, 75, 235), (1950, 100, 290), (1780, 70, 205), (2140, 95, 345),
                               (2420, 120, 250), (2720, 110, 320)], base, .62, 150)]
    near = mountains(w, h, 13, [(60, 140, 420), (660, 130, 450), (820, 60, 240), (2230, 115, 500), (2070, 55, 225), (2800, 120, 430)], base, .96, 250)
    save([1 - (1 - far[0]) * (1 - far[1]), near], "hills.webp", quality=88)


def rings(path):
    """The outlines of a path in an SVG file, as points."""
    out, p = [], np.zeros(2)
    for command, numbers in re.findall(r"([A-Z])([^A-Z]*)", path):
        v = [float(x) for x in re.findall(r"-?\d+\.?\d*", numbers)]
        if command == "Z":
            continue
        if command in "HV":
            for a in v:
                p = np.array([a, p[1]] if command == "H" else [p[0], a])
                out[-1].append(p)
            continue
        v, n = np.array(v).reshape(-1, 2), {"M": 1, "L": 1, "Q": 2, "C": 3}[command]
        for k in range(0, len(v), n):
            if command == "M" and k == 0:
                out.append([v[0]])
            elif n == 1:
                out[-1].append(v[k])
            else:
                for t in np.linspace(0, 1, 11)[1:]:
                    points = [p, *v[k:k + n]]
                    while len(points) > 1:
                        points = [a * (1 - t) + b * t for a, b in zip(points, points[1:])]
                    out[-1].append(points[0])
            p = v[k + n - 1]
    return [np.array(r) for r in out]


def logo():
    w, h = 2048, 1024
    pieces = []
    with open(os.path.join(HERE, "logo.json")) as f:
        for i, path in enumerate(json.load(f)):  # The second character stands a little further to the right than in the drawing.
            r = [ring + [(28 if i > 4 else 0) - MIDDLE[0], -MIDDLE[1]] for ring in rings(path)]
            r.sort(key=lambda ring: -abs(Polygon(ring).area))  # The outline, then its holes.
            pieces.append(affinity.affine_transform(Polygon(r[0], r[1:]).buffer(0), [1.1, 0, 0, 1.1, w / 2, h / 2]))

    def cover(some):
        picture = Image.new("L", (w * 2, h * 2), 0)
        draw = ImageDraw.Draw(picture)
        whole = unary_union(some)
        for g in getattr(whole, "geoms", [whole]):
            draw.polygon([(x * 2, y * 2) for x, y in g.exterior.coords], fill=255)
            for hole in g.interiors:
                draw.polygon([(x * 2, y * 2) for x, y in hole.coords], fill=0)
        return np.asarray(picture.resize((w, h), Image.BOX), float) / 255

    save([cover(pieces[:10]), cover(pieces[10:])], "logo.webp", lossless=True)


def save(two, name, **how):
    os.makedirs(OUT, exist_ok=True)
    pixels = (np.stack([*two, two[0] * 0], -1) * 255).astype("u1")
    Image.fromarray(pixels).save(os.path.join(OUT, name), **how)
    print(name, pixels.shape[1], "x", pixels.shape[0])


if __name__ == "__main__":
    hills()
    logo()
