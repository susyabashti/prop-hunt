"""Draws the light that turns behind a new level: content/ui/pictures/rays.webp.

    python rays.py

It is a picture and not made of shapes, because a screen shows steps between faint layers of light on a dark page. A little
noise in the picture keeps it smooth.
"""
from pathlib import Path

import numpy as np
from PIL import Image

SIZE, RAYS = 1024, 14

y, x = np.mgrid[0:SIZE, 0:SIZE] + 0.5
x, y = x / SIZE * 2 - 1, y / SIZE * 2 - 1
far, turn = np.hypot(x, y), np.arctan2(y, x) / (2 * np.pi) * RAYS
rng = np.random.default_rng(1)
light = np.zeros_like(far)
for i in range(RAYS):
    wide = 0.26 if i % 2 else 0.15                 # Shares of the room that each one has.
    off = np.abs((turn - i + RAYS / 2) % RAYS - RAYS / 2)
    edge = np.clip((wide - off) / 0.07 + 0.5, 0, 1)
    long = 1.0 if i % 2 else 0.86
    light = np.maximum(light, edge * edge * (3 - 2 * edge) * np.clip(1 - far / long, 0, 1) ** 1.25)
light *= np.clip((far - 0.05) / 0.2, 0, 1)
alpha = np.clip(light * 255 + rng.uniform(-0.5, 0.5, far.shape) + 0.5, 0, 255).astype(np.uint8)
warm = np.clip(far * 1.5, 0, 1)[..., None]
colour = (np.array([255, 236, 170]) * (1 - warm) + np.array([255, 176, 58]) * warm).astype(np.uint8)
to = Path(__file__).parents[2] / "content/ui/pictures/rays.webp"
Image.fromarray(np.dstack([colour, alpha]), "RGBA").save(to, quality=88, alpha_quality=100, method=6)
print(to, to.stat().st_size)
