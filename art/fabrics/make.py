"""Makes the close-ups of real cloth and leather that Hunters' clothes are drawn with: python art/fabrics/make.py

Writes content/fabrics/fabrics.jpg, one square under another in the order of FABRICS. Each square repeats without a seam.
Red and green hold how steep the threads are across and up (0.5 is flat, 0 and 1 are 45 degrees), blue how light a thread
is next to its neighbours (0.5 is as light as the cloth itself). So the colour always comes from the Hunter.

Most come from scans by Poly Haven (polyhaven.com), which are free of any rights (CC0). Only the middle of each scan is
kept, in build/fabrics. Weaves without a good scan are made from their threads: which one goes over which."""
import io
import json
import os
import sys
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from fabrics import FABRICS, SIZE

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
KEEP = os.path.join(ROOT, "build/fabrics")
Image.MAX_IMAGE_PIXELS = None


# ---- scans

def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-browser/1.0"}), timeout=100) as r:
        return r.read()


def scan(name):
    """The middle 2048 pixels of a scan: normals and colours, 0 to 1, and how many pixels make a millimetre."""
    path = os.path.join(KEEP, name + ".npz")
    if not os.path.exists(path):
        files = json.loads(fetch(f"https://api.polyhaven.com/files/{name}"))
        across = json.loads(fetch(f"https://api.polyhaven.com/info/{name}"))["dimensions"][0]
        out = {}
        for key, kind in (("normal", "nor_gl"), ("colour", "Diffuse")):
            if kind in files:
                im = Image.open(io.BytesIO(fetch(files[kind]["8k"]["jpg"]["url"]))).convert("RGB")
                w, h = im.size
                out[key] = np.asarray(im.crop((w // 2 - 1024, h // 2 - 1024, w // 2 + 1024, h // 2 + 1024)))
                out["per_mm"] = w / across
        os.makedirs(KEEP, exist_ok=True)
        np.savez(path, **out)
    d = np.load(path)
    return d["normal"] / 255.0, d["colour"] / 255.0 if "colour" in d else None, float(d["per_mm"])


def even(a, far):
    """Without the slow changes over a distance, which would show as a pattern once it repeats."""
    return a - gaussian_filter(a, far)


def repeating(a, side, axis):
    """Cut so that it repeats along an axis: the length where the far edge fits the near one best, and then a soft join."""
    a = np.moveaxis(a, axis, 0)
    join = side // 8
    spread = range(int(side * 0.90), int(side * 1.08))
    near = a[:join, ::3, :2] - a[:join, ::3, :2].mean()
    off = [((a[n:n + join, ::3, :2] - a[n:n + join, ::3, :2].mean() - near) ** 2).mean() for n in spread]
    n = spread[int(np.argmin(off))]
    out = a[:n].copy()
    t = np.linspace(0, 1, join).reshape((-1,) + (1,) * (a.ndim - 1))
    t = t * t * (3 - 2 * t)
    out[:join] = (out[:join] * t + a[n:n + join] * (1 - t)) / np.sqrt(t * t + (1 - t) ** 2)  # as strong in the join as elsewhere
    return np.moveaxis(out, 0, axis)


def from_scan(name, mm, turn=0, far=3.0, light=1.0):
    """A square this many millimetres wide. turn: quarter turns, so that the warp runs up."""
    n, c, per = scan(name)
    slope = -n[..., :2] * 2 + 1
    slope /= np.maximum(n[..., 2:] * 2 - 1, 0.2)
    if c is None:
        shade = -even(gaussian_filter(np.abs(slope).sum(-1), 1.0), far * per)
    else:
        g = c.mean(-1)
        shade = g / np.maximum(gaussian_filter(g, far * per), 0.02) - 1
    slope = np.stack([even(slope[..., k], far * per) for k in (0, 1)], -1)  # here: how fast it rises to the right and up
    a = np.concatenate([slope, light * shade[..., None]], -1)
    for _ in range(turn % 4):  # a quarter turn to the left: what rose to the right now rises up
        a = np.rot90(a)
        a = np.stack([-a[..., 1], a[..., 0], a[..., 2]], -1)
    side = int(mm * per)
    return repeating(repeating(a, side, 0), side, 1)


# ---- weaves made from their threads

def noise(shape, size, seed):
    r = np.random.default_rng(seed).standard_normal(shape)
    r = gaussian_filter(r, size, mode="wrap")
    return r / r.std()


def weave(over, warp=1.0, weft=1.0, across=None, fuzz=0.0, seed=1, size=SIZE, wander=0.06, twist=0.10, pale=(0.0, 0.0), flat=1.0):
    """over: rows by columns, 1 where the thread that runs up lies on top. Gives slopes and light of one repeat.
    warp, weft: how thick the threads are for their place. pale: how much lighter each of the two kinds is."""
    rows, cols = over.shape
    y, x = (np.mgrid[0:size, 0:size] + 0.5) / size
    u = x * cols + wander * noise((size, size), (size / rows * 1.2, 2), seed)
    v = y * rows + wander * noise((size, size), (2, size / cols * 1.2), seed + 1)
    i, j = np.floor(u).astype(int) % cols, np.floor(v).astype(int) % rows
    fu, fv = u - np.floor(u) - 0.5, v - np.floor(v) - 0.5
    # how high each thread runs: up over a crossing, down under the next, in between on its way
    up = over * 2.0 - 1
    def run(a, j_, i_, f, axis):  # along the thread, eased from one crossing to the next
        k = np.where(f > 0, 1, -1)
        nj, ni = ((j_ + k) % rows, i_) if axis == 0 else (j_, (i_ + k) % cols)
        t = np.abs(f)
        return a[j_, i_] * (1 - t) + a[nj, ni] * t
    a, b = run(up, j, i, fv, 0), run(-up, j, i, fu, 1)
    round_ = lambda f, w: np.sqrt(np.maximum(1 - (2 * f / w) ** 2, 0))
    ha = np.where(np.abs(fu) < warp / 2, 0.5 * a + flat * 0.9 * round_(fu, warp), -2)
    hb = np.where(np.abs(fv) < weft / 2, 0.5 * b + flat * 0.9 * round_(fv, weft), -2)
    top = ha >= hb
    h = np.maximum(np.maximum(ha, hb), -0.9)
    ply = np.where(top, np.sin(2 * np.pi * (v * 3.0 + fu * 2.0)), np.sin(2 * np.pi * (u * 3.0 + fv * 2.0)))  # each thread is twisted
    h = h + twist * ply + fuzz * noise((size, size), 1.2, seed + 2)
    thread = np.random.default_rng(seed + 3)
    tone = np.where(top, pale[0] + 0.05 * thread.standard_normal(cols)[i], pale[1] + 0.05 * thread.standard_normal(rows)[j])
    shade = 0.16 * (h - h.mean()) + tone + 0.03 * noise((size, size), 0.8, seed + 4)
    per = size / max(rows, cols)  # pixels to a thread
    h = gaussian_filter(h, per * 0.05 + 0.4, mode="wrap") * per * 0.28
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
    gy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / 2  # rows count down
    return np.stack([gx, gy, shade - shade.mean()], -1)


def plain(n, m=None):
    j, i = np.mgrid[0:m or n, 0:n]
    return (i + j) % 2


def basket(n, k=2):
    j, i = np.mgrid[0:n, 0:n]
    return (i // k + j // k) % 2


def twill(n, m, over=2, under=2, wide=None):
    """Steps up to the right. wide: after so many threads it turns back, which makes herringbone."""
    j, i = np.mgrid[0:m, 0:n]
    s = i if wide is None else np.where((i // wide) % 2 == 0, i % wide, wide - 1 - i % wide)
    return ((j + s) % (over + under) < over).astype(int)


def hairs(size, count, long, seed, lean=0.25):
    """Loose fibres lying on wool: thin soft lines, all over. Returns their height."""
    r = np.random.default_rng(seed)
    out = np.zeros((size, size))
    t = np.linspace(-0.5, 0.5, 90)
    for _ in range(count):
        a = r.normal(np.pi / 2, 0.9)
        bend = r.normal(0, lean)
        L = long * r.uniform(0.5, 1.3)
        x = r.uniform(0, size) + L * (np.cos(a) * t - np.sin(a) * bend * t * t * 4)
        y = r.uniform(0, size) + L * (np.sin(a) * t + np.cos(a) * bend * t * t * 4)
        np.add.at(out, (y.astype(int) % size, x.astype(int) % size), r.uniform(0.4, 1.0))
    return gaussian_filter(out, 0.8, mode="wrap")


def with_hairs(a, count, long, seed, much=1.0):
    h = hairs(len(a), count, long, seed)
    h = (h - h.mean()) / h.std() * much
    g = np.stack([(np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2, (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / 2], -1)
    return np.concatenate([a[..., :2] + g * 0.5, a[..., 2:] + 0.10 * h[..., None]], -1)


def ripstop():
    """Thin nylon with a thicker thread every few millimetres, in both directions, which stops a tear."""
    n = 64
    a = weave(plain(n), twist=0.03, wander=0.03, flat=0.7, seed=5)
    x = (np.arange(SIZE) + 0.5) / SIZE * 4
    f = np.abs(x - np.floor(x) - 0.5)
    bar = np.exp(-(f / 0.055) ** 2)
    beads = 1 + 0.25 * np.sin(2 * np.pi * np.arange(SIZE) / SIZE * n / 2)
    h = np.maximum(bar[None] * beads[:, None], bar[:, None] * beads[None]) * 5.0
    g = np.stack([(np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2, (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / 2], -1)
    return np.concatenate([a[..., :2] * 0.8 + g, a[..., 2:] * 0.7 + 0.02 * (h - h.mean())[..., None]], -1)


def webbing():
    """Nylon strap: thick threads run along it and nearly hide those across."""
    return weave(twill(24, 16, 3, 1, wide=6), weft=0.8, warp=1.12, twist=0.05, wander=0.03, flat=1.0, seed=9)


def rib_knit():
    """Columns of knitted loops, two in front and two behind."""
    n, m = 16, 24
    y, x = (np.mgrid[0:SIZE, 0:SIZE] + 0.5) / SIZE
    u, v = x * n, y * m
    f, k = u - np.floor(u) - 0.5, np.floor(u).astype(int)
    lean = np.abs(f) * 1.1  # the two legs of a loop form a V
    w = (v - lean) - np.floor(v - lean) - 0.5
    leg = np.sqrt(np.maximum(1 - (2 * (np.abs(f) - 0.25) / 0.52) ** 2, 0)) * (0.75 + 0.25 * np.cos(2 * np.pi * w))
    front = 0.5 + 0.5 * np.tanh(3.0 * np.sin(2 * np.pi * (u - 0.5) / 4))
    h = leg * (0.35 + 0.65 * front) + 1.5 * front
    h = h + 0.05 * noise((SIZE, SIZE), 1.0, 3)
    per = SIZE / n
    shade = 0.13 * (h - h.mean())
    h = gaussian_filter(h, 1.2, mode="wrap") * per * 0.22
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2, (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / 2
    return np.stack([gx, gy, shade], -1)


def sprang():
    """Loosely twisted silk threads that cross each other at a slant, over and under, as in the officers' sashes that museums keep."""
    n, m = 14, 10
    y, x = (np.mgrid[0:SIZE, 0:SIZE] + 0.5) / SIZE
    wave = 0.10 * noise((SIZE, SIZE), 30, 5)
    u, v = n * x + m * y + wave, n * x - m * y + 0.10 * noise((SIZE, SIZE), 30, 6)
    fu, fv = u - np.floor(u) - 0.5, v - np.floor(v) - 0.5
    over = np.where((np.floor(u) + np.floor(v)) % 2 == 0, 1.0, -1.0)
    round_ = lambda f: np.sqrt(np.maximum(1 - (2 * f / 1.04) ** 2, 0))
    one, two = round_(fu) + 0.55 * over * np.cos(np.pi * fv), round_(fv) - 0.55 * over * np.cos(np.pi * fu)
    strand = np.where(one > two, np.sin(2 * np.pi * (3 * fu + v)), np.sin(2 * np.pi * (3 * fv + u)))  # the twist of each thread
    h = np.maximum(one, two) + 0.07 * strand + 0.04 * noise((SIZE, SIZE), 1.0, 7)
    shade = 0.13 * (gaussian_filter(h, 0.8, mode="wrap") - h.mean())
    h = gaussian_filter(h, 1.0, mode="wrap") * SIZE / (n + m) * 0.3
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2, (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / 2
    return np.stack([gx, gy, shade], -1)


MADE = {
    "sprang silk": sprang,
    "herringbone": lambda: with_hairs(weave(twill(40, 40, 2, 2, wide=20), twist=0.10, wander=0.05, pale=(0.22, -0.22), seed=2), 4200, 46, 4, 0.9),
    "ripstop": ripstop,
    "cordura": lambda: weave(basket(32), twist=0.10, wander=0.10, fuzz=0.03, flat=0.9, seed=7),
    "webbing": webbing,
    "rib knit": lambda: with_hairs(rib_knit(), 700, 40, 6, 0.35),
}


def square(name):
    f = FABRICS[name]
    a = MADE[name]() if name in MADE else from_scan(**f["scan"])
    if a.shape[:2] != (SIZE, SIZE):
        im = [Image.fromarray(np.tile(a[..., k], (2, 2)).astype(np.float32)).resize((2 * SIZE, 2 * SIZE), Image.LANCZOS) for k in range(3)]
        a = np.stack([np.roll(np.asarray(q)[SIZE // 2:SIZE // 2 + SIZE, SIZE // 2:SIZE // 2 + SIZE], SIZE // 2, (0, 1)) for q in im], -1)
    a = a - a.mean((0, 1))
    a[..., :2] *= f["steep"] / np.sqrt((a[..., :2] ** 2).sum(-1).mean())  # all equally clear to see, as far as the cloth allows
    a[..., 2] *= f["light"] / a[..., 2].std()
    return np.clip(np.concatenate([a[..., :2] * 0.5, a[..., 2:] * 0.5], -1) + 0.5, 0, 1)


if __name__ == "__main__":
    """With names, only those are made again."""
    to = os.path.join(ROOT, "content/fabrics/fabrics.jpg")
    names = [n for n in FABRICS if n in sys.argv[1:]] or list(FABRICS)
    with ThreadPoolExecutor(3) as p:
        list(p.map(scan, {FABRICS[n]["scan"]["name"] for n in names if "scan" in FABRICS[n]}))
    with ProcessPoolExecutor(4) as p:
        made = dict(zip(names, p.map(square, names)))
    if len(made) < len(FABRICS):
        before = np.asarray(Image.open(to)) / 255.0
        made = {n: made[n] if n in made else before[k * SIZE:(k + 1) * SIZE] for k, n in enumerate(FABRICS)}
    os.makedirs(os.path.dirname(to), exist_ok=True)
    Image.fromarray((np.concatenate([made[n] for n in FABRICS]) * 255 + 0.5).astype(np.uint8)).save(to, quality=92, subsampling=0)
    print(to, os.path.getsize(to) // 1024, "KB")
