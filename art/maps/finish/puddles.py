"""The picture of the puddles on a map: water that stands between the stones, and damp stone round it."""
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

SIDE = 512                         # Dots along one puddle. Four of them share a sheet.
WIDER = 1.25                       # The picture is larger than the solid that splashes, because the stone round it is damp.
STONE = np.array([52, 47, 42.])     # Damp stone.
MIRROR = np.array([160, 167, 174.])  # Water is a dim mirror here. Real water shows far less of the sky from where people stand.
HIDES = .74                        # How much of the ground water hides, seen from above. The game hides more at a slant.
DAMP = .42                         # How much damp stone hides, as a part of that.


def cell(i):
    """Where puddle `i` lies on the sheet: the left and top of its square, and how wide that is."""
    return i % 2 / 2, i // 2 / 2, 1 / 2


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def heights(mesh, sheets, at, size):
    """How high the ground stands under each dot, from 0 in the deepest joint to 1, or more where a kerb sticks out of it."""
    out, top = np.ones((SIDE, SIDE)), np.full((SIDE, SIDE), -np.inf)
    looks = {}
    scale = np.array([SIDE / (size[0] * WIDER), SIDE / (size[1] * WIDER)])
    for mat, p, n, uv, tri in mesh.pieces():
        flat = (p[:, [0, 2]] - (at[0], at[2])) * scale + SIDE / 2
        if mat in ("puddle", "Grass") or (flat.max(0) < 0).any() or (flat.min(0) > SIDE).any() or abs(p[:, 1] - at[1]).min() > .06:
            continue
        sheet = mat.split(":")[0]
        if sheet not in looks:
            path = f"{sheets}/{sheet}-orm.webp"
            looks[sheet] = np.asarray(Image.open(path))[..., 0] / 255. if os.path.exists(path) else None
        for t in np.asarray(tri).reshape(-1, 3):
            (a, b, c), y = flat[t], p[t, 1]
            area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if abs(area) < 1e-6 or n[t, 1].min() < .9 or abs(y - at[1]).max() > .06:
                continue
            lo, hi = np.maximum(np.floor(np.min((a, b, c), 0)), 0).astype(int), np.minimum(np.ceil(np.max((a, b, c), 0)) + 1, SIDE).astype(int)
            if (hi <= lo).any():
                continue
            v, u = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]] + .5
            k = ((u - a[0]) * (c[1] - a[1]) - (v - a[1]) * (c[0] - a[0])) / area
            l = ((b[0] - a[0]) * (v - a[1]) - (b[1] - a[1]) * (u - a[0])) / area
            high = y[0] + k * (y[1] - y[0]) + l * (y[2] - y[0])
            here = (slice(lo[1], hi[1]), slice(lo[0], hi[0]))
            inside = (k >= 0) & (l >= 0) & (k + l <= 1) & (high > top[here])
            if not inside.any():
                continue
            if high[inside].max() > at[1] + .012 or looks[sheet] is None:
                value = np.full(k.shape, 1.6)
            else:
                q = uv[t[0]] + k[..., None] * (uv[t[1]] - uv[t[0]]) + l[..., None] * (uv[t[2]] - uv[t[0]])
                look = looks[sheet]
                value = look[(q[..., 1] % 1 * look.shape[0]).astype(int) % look.shape[0], (q[..., 0] % 1 * look.shape[1]).astype(int) % look.shape[1]]
            out[here][inside], top[here][inside] = value[inside], high[inside]
    low, high = np.percentile(out[out <= 1], (4, 80))
    return np.where(out > 1, out, smooth(.62, .95, (out - low) / max(high - low, .05)))  # A joint is darkest beside a stone, not where it is deepest.


def draw(mesh, sheets, places, folder):
    """`places` are the middle of each puddle on the ground and its size. Returns the files for colour, normal and surface."""
    assert len(places) <= 4, "a sheet holds four puddles"
    colour, surface = np.zeros((SIDE * 2, SIDE * 2, 4), "u1"), np.zeros((SIDE * 2, SIDE * 2, 3), "u1")
    colour[..., :3], surface[...] = STONE, (255, 110, 0)
    for i, (at, size) in enumerate(places):
        r = np.random.default_rng(70 + i)
        noise = sum(gaussian_filter(r.standard_normal((SIDE, SIDE)), s) * s * k for s, k in ((60, 1.), (28, .7), (12, .35)))
        v, u = (np.mgrid[:SIDE, :SIDE] + .5) / SIDE * 2 - 1
        far = np.hypot(u, v) * WIDER + noise * .22                       # 1 at the rim of the solid.
        ground = gaussian_filter(heights(mesh, sheets, at, size), 1.2)
        deep = 1.5 * (.98 - far) - .75 * (ground - .35)                  # The water reaches farthest in the joints.
        water = smooth(0, .16, deep)
        damp = smooth(1.20, .85, far + .10 * ground) * (ground < 1.3)
        a = np.maximum(water, damp * DAMP) * smooth(1, .93, np.maximum(abs(u), abs(v)))
        y, x = i // 2 * SIDE, i % 2 * SIDE
        colour[y:y + SIDE, x:x + SIDE, 3] = np.round(a * 255)
        colour[y:y + SIDE, x:x + SIDE, :3] = np.round(STONE + (MIRROR - STONE) * water[..., None])
        surface[y:y + SIDE, x:x + SIDE, 1] = np.round((.42 + (.03 - .42) * water) * 255)
        surface[y:y + SIDE, x:x + SIDE, 2] = np.round(water * 255)
    files = [os.path.join(folder, f"puddles-{what}.webp") for what in ("colour", "normal", "orm")]
    Image.fromarray(colour).save(files[0], quality=88, alpha_quality=92, method=6, exact=True)
    Image.new("RGB", (8, 8), (128, 128, 255)).save(files[1], lossless=True)
    Image.fromarray(surface).save(files[2], quality=88, method=6)
    return files
