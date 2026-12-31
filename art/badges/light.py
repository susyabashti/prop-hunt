"""Draws the light of a new level: content/ui/pictures/light.webp.

    python light.py

Shafts of light through dust in the large square, below it the streak that a bright light leaves in a film camera, and a
glowing speck. They are pictures and not made of shapes, because a screen shows steps between faint layers of light on a dark
page. A little noise keeps them smooth. Where each one lies is also in game/ui/catalogue.cpp.
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d

WIDE, STREAK, SPECK = 1024, 128, 128
rng = np.random.default_rng(5)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def shafts():
    y, x = (np.mgrid[0:WIDE, 0:WIDE] + 0.5) / WIDE * 2 - 1
    far, turn = np.hypot(x, y), (np.arctan2(y, x) / (2 * np.pi)) % 1
    n = 4096
    line = np.zeros(n)
    for count, soft, strong in ((23, 26, 1.0), (61, 9, 0.45)):  # Some broad ones and many fine ones, none like the next.
        one = np.zeros(n)
        one[rng.integers(0, n, count)] = rng.uniform(0.3, 1, count)
        one = gaussian_filter1d(one, soft, mode="wrap")
        line += strong * one / one.max()
    line /= line.max()
    out = np.interp(turn * n, np.arange(n + 1), np.append(line, line[0]))
    dust = gaussian_filter(rng.normal(size=(WIDE, WIDE)), 38)
    dust = 0.85 + 0.15 * dust / np.abs(dust).max()
    reach = np.interp((turn * n * 1.0 + 700) % n, np.arange(n), gaussian_filter1d(rng.uniform(0.55, 1.35, n), 60, mode="wrap") * 1.0)
    return out * dust * np.exp(-np.maximum(far - 0.34, 0) * 3.6 / reach) * (1 - smooth(0.72, 1, far)) * smooth(0.02, 0.3, far) + 0.30 * np.exp(-(far / 0.36) ** 2)


def streak():
    y, x = np.mgrid[0:STREAK, 0:WIDE] + 0.5
    x, y = x / WIDE * 2 - 1, y / STREAK * 2 - 1
    thin = 0.018 + 0.05 * np.exp(-(x / 0.12) ** 2)
    core = np.exp(-np.abs(x) * 4.2) * (1 - smooth(0.7, 1, np.abs(x)))
    return core * (np.exp(-(y / thin) ** 2) + 0.28 * np.exp(-(y / 0.22) ** 2)) * (1 - smooth(0.6, 1, np.abs(y)))


def speck():
    y, x = (np.mgrid[0:SPECK, 0:SPECK] + 0.5) / SPECK * 2 - 1
    far = np.hypot(x, y)
    return (np.exp(-(far / 0.16) ** 2) + 0.35 * np.exp(-(far / 0.42) ** 2)) * (1 - smooth(0.7, 1, far))


sheet = np.zeros((WIDE + STREAK + SPECK, WIDE))
a, b, c = shafts(), streak(), speck()
sheet[:WIDE] = a / a.max()
sheet[WIDE:WIDE + STREAK] = b / b.max()
sheet[WIDE + STREAK:, :SPECK] = c / c.max()
alpha = np.clip(sheet * 255 + rng.uniform(-0.5, 0.5, sheet.shape) * (sheet > 0) + 0.5, 0, 255).astype(np.uint8)
hot = np.clip(sheet * 1.3, 0, 1)[..., None] ** 0.8
colour = (np.array([255, 164, 70]) * (1 - hot) + np.array([255, 238, 206]) * hot).astype(np.uint8)  # Fire at the edges, nearly white where it is brightest.
to = Path(__file__).parents[2] / "content/ui/pictures/light.webp"
Image.fromarray(np.dstack([colour, alpha]), "RGBA").save(to, quality=88, alpha_quality=100, method=6)
print(to, to.stat().st_size)
