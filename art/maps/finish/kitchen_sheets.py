"""Surfaces that only the rats' kitchen has: python art/maps/finish/kitchen_sheets.py OUT [sheet ...]

There everything is ten times life size, so the grain of wood is as wide as a thumb and single threads of a cloth can be
counted. These sheets are worked out as pictures, without Blender, in a minute or two. Each has a colour, a normal and an
occlusion, roughness and metal picture like the sheets of `sheets.py`, and repeats along both sides without a seam.
What is printed, such as packages, notes and the calendar, is on the sheet `prints`, drawn by `kitchen_prints.py`.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

SIZE = 2048


def lin(c):
    v = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


def ease(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    a, b = (lin(c) if isinstance(c, str) else np.asarray(c, "f4") for c in (a, b))
    return a + (b - a) * np.asarray(t, "f4")[..., None]


class Sheet:
    def __init__(self, name, metres, n=SIZE):
        self.n, self.m = n, metres
        self.r = np.random.default_rng(sum(map(ord, name)) * 77)
        self.y, self.x = (np.mgrid[0:n, 0:n] / n * metres).astype("f4")   # Metres, from the top left corner.

    def noise(self, size, rough=1.8, stretch=(1, 1)):
        """Soft noise from 0 to 1 whose largest shapes are `size` metres. `stretch` below 1 draws them out along X or Y."""
        f = np.fft.fftfreq(self.n, self.m / self.n).astype("f4")
        fx, fy = f[None, :self.n // 2 + 1] / stretch[0], f[:, None] / stretch[1]
        q = np.sqrt(fx * fx + fy * fy) * size
        amp = np.where(q > 0, 1 / (1 + q ** 2) ** (rough / 2 + .5), 0) * (1 - np.exp(-(q * 1.4) ** 4))
        a = np.fft.irfft2(np.fft.rfft2(self.r.standard_normal((self.n, self.n)).astype("f4")) * amp, s=(self.n, self.n)).astype("f4")
        return np.clip(.5 + a / a.std() / 5, 0, 1)

    def bent(self, a, by):
        """A picture pushed about by two others, in metres."""
        k = self.n / self.m
        return map_coordinates(a, [self.y * k + by[0] * k, self.x * k + by[1] * k], order=1, mode="grid-wrap").astype("f4")

    def cells(self, count, bend=(0, 0)):
        """Distance to the nearest of `count` points, to the second nearest, and a number from 0 to 1 for each cell. `bend` pushes the picture about."""
        p = self.r.random((count, 2)) * self.m
        tree = cKDTree(p, boxsize=self.m)
        q = np.stack([(self.y + bend[0]) % self.m, (self.x + bend[1]) % self.m], -1).reshape(-1, 2) % self.m
        d, i = tree.query(q, k=2, workers=-1)
        return (*(d[:, j].reshape(self.n, self.n).astype("f4") for j in (0, 1)), self.r.random(count).astype("f4")[i[:, 0]].reshape(self.n, self.n))

    def scratches(self, count, long, wide=.0022, turn=None):
        """Fine lines, a little bent, that run on over the sides. How deep they are, from 0 to 1."""
        from PIL import ImageDraw
        n, big = self.n, 2
        im = Image.new("L", (n * big, n * big))
        d = ImageDraw.Draw(im)
        for _ in range(count):
            a = self.r.uniform(0, np.pi) if turn is None else self.r.normal(turn, .12)
            l, bow = self.r.uniform(.2, 1) * long, self.r.normal(0, .06)
            p, t = self.r.random(2) * self.m, np.linspace(-.5, .5, 9)
            line = np.stack([p[0] + np.cos(a) * l * t - np.sin(a) * bow * l * t * t * 4, p[1] + np.sin(a) * l * t + np.cos(a) * bow * l * t * t * 4], 1) * n * big / self.m
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if (np.abs(line.mean(0) + np.array([dx, dy]) * n * big - n * big / 2) < n * big / 2 + long * n * big / self.m).all():
                        d.line([tuple(q + np.array([dx, dy]) * n * big) for q in line], fill=int(self.r.uniform(70, 255)), width=max(1, round(wide * n * big / self.m)))
        return np.asarray(im.resize((n, n), Image.BOX), "f4") / 255

    def save(self, out, name, colour, high, rough, metal=0.0, hollow=1.0, alpha=None):
        """`high` is in metres. `hollow` is how open the surface is, for occlusion."""
        os.makedirs(out, exist_ok=True)
        k = self.n / self.m
        dy, dx = ((np.roll(high, -1, i) - np.roll(high, 1, i)) * k / 2 for i in (0, 1))
        n = np.stack([-dx, dy, np.ones_like(dx)], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        full = lambda v: np.broadcast_to(np.asarray(v, "f4"), high.shape)
        c = np.clip(colour, .015, .88)
        c = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
        put = lambda a, what, q: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype("u1")).save(f"{out}/{name}-{what}.webp", quality=q, method=5)
        put(c, "colour", 90)
        put(n * .5 + .5, "normal", 84)
        put(np.stack([full(hollow), full(rough), full(metal)], -1), "orm", 80)
        print(name, "done", flush=True)


# ---------------------------------------------------------------- the surfaces


def lino(s, light):
    """One floor tile's worth of marbled vinyl, walked on for years. The game's tiles each show another piece of it."""
    warp = [(s.noise(2.2, 2.2) - .5) * 1.5, (s.noise(2.2, 2.2) - .5) * 1.5]
    fine = [(s.noise(.5, 2.0) - .5) * .30, (s.noise(.5, 2.0) - .5) * .30]
    a = s.bent(s.noise(1.5, 1.7, (.7, 1.6)), [warp[0] + fine[0], warp[1] + fine[1]])
    b = s.bent(s.noise(.8, 1.6), [warp[1] + fine[0], warp[0] - fine[1]])
    vein = ease(.075, .0, np.abs(a - .5)) * ease(.35, .6, b)
    thin = ease(.028, .0, np.abs(b - .52)) * ease(.40, .55, a)
    cloud, grit, wear = s.noise(1.4), s.noise(.05, 1.0), s.noise(2.6, 1.6)
    if light:
        c = mix("#b9c5a6", "#d9dfc6", ease(.3, .7, a))
        c = mix(c, "#8ea58c", vein * .75)
        c = mix(c, "#6f8a78", thin * .55)
        c = mix(c, "#ecefdd", ease(.62, .8, b) * .6)
    else:
        c = mix("#15120f", "#2c2621", ease(.3, .75, a))
        c = mix(c, "#6b6055", vein * .60)
        c = mix(c, "#a89c8a", thin * .42)
        c = mix(c, "#0c0a09", ease(.6, .85, b) * .6)
    c = c * (1 + (grit - .5) * .16)[..., None]
    scuff = s.scratches(190, 1.3, .0035) * .8 + s.scratches(60, .5, .010) * .5
    c = mix(c, "#7d7160" if light else "#8b7f70", np.clip(scuff * ease(.35, .7, wear), 0, 1) * (.35 if light else .30))
    dirt = ease(.56, .80, wear) * ease(.45, .65, s.noise(.3, 1.4))
    c = mix(c, "#7a6a50" if light else "#3b3027", dirt * .28)
    high = -scuff * .0009 + (cloud - .5) * .010 + (grit - .5) * .0004 - ease(.80, .92, s.noise(.06, 1.2)) * .0012
    s_rough = .20 + .22 * ease(.35, .75, wear) + scuff * .18 + dirt * .25 + (grit - .5) * .08
    return c, high, s_rough


def inox(s):
    """Brushed steel, along X, with wipe marks, old scratches and small dents."""
    fine, long_ = s.noise(.012, .4, (.02, 1)), s.noise(.05, .7, (.03, 1))
    smear = s.bent(s.noise(.9, 1.5, (.5, 1.5)), [(s.noise(1.0) - .5) * .5, (s.noise(1.0) - .5) * .5])
    cut = s.scratches(130, 1.0, .0024) + s.scratches(260, .6, .0018, 0)
    drops = s.cells(260)[0]
    spot = ease(.055, .048, drops) * ease(.030, .046, drops) * ease(.5, .7, s.noise(1.5))
    c = mix("#97989a", "#c9c9c7", .25 + .5 * fine + .25 * long_)
    c = mix(c, "#a39a8c", ease(.55, .8, smear) * .35)
    c = mix(c, "#e9e9e6", np.clip(cut, 0, 1) * .5)
    c = mix(c, "#cfcac0", spot * .35)
    high = (fine - .5) * .0009 - np.clip(cut, 0, 1) * .0012 + (s.noise(1.3, 2.6) - .5) * .020
    rough = .27 + .20 * (fine - .5) + .20 * ease(.45, .8, smear) + .12 * np.clip(cut, 0, 1) + spot * .15
    return c, high, rough, .96 - .35 * ease(.62, .85, smear) * .5


def frost(s):
    """The inside of the fridge: ribbed plastic, half hidden under frost that has grown in feathers."""
    rib = np.abs((s.x / .5) % 1 - .5) * 2                     # 1 in the groove between two ribs.
    groove = ease(.88, .98, rib)
    big, mid = s.noise(1.6, 1.6), s.noise(.35, 1.4)
    f1, f2, one = s.cells(300, [(mid - .5) * .22, (s.noise(.35, 1.4) - .5) * .22])
    feather = np.abs(((s.x * np.cos(one * 6.28) + s.y * np.sin(one * 6.28)) * 16 + (mid - .5) * 6) % 1 - .5) * 2
    ice = ease(.42, .66, big * .75 + mid * .25 + groove * .10)
    crystal = ice * (.62 + .38 * feather) * (.80 + .20 * ease(0, .05, f2 - f1))
    c = mix("#4fa9b3", "#79cdd2", ease(.3, .7, mid) * .6)
    c = mix(c, "#2f7f8d", groove * .75)
    c = mix(c, "#e4f6f7", np.clip(crystal * .95 + ice * .15, 0, 1))
    drip = ease(.72, .86, s.noise(.35, 1.2, (3.5, .22)))
    c = mix(c, "#a9dde2", drip * .35)
    high = -groove * .030 + (1 - rib ** 6) * .006 + ice * (.012 + .006 * feather + .004 * ease(0, .07, f2 - f1)) + (mid - .5) * .006 * ice
    return c, high, .24 + .42 * crystal + .10 * ice - .10 * drip, 0.0, 1 - .35 * groove


def wood(s, dark, colours, lines, pores):
    """Varnished boards seen from ten times as near: broad waves of grain, dark pores and a soft gloss."""
    low, deep, light, pore, red = colours
    sway = (s.noise(2.4, 2.4, (.28, 1.0)) - .5) * 2.0 + (s.noise(.5, 2.0, (.12, 1)) - .5) * .12
    v = s.y / s.m * lines + sway * lines * .42
    ring = v % 1
    late = ease(.35, .93, ring) * ease(1.0, .95, ring)                    # Each ring darkens slowly and ends sharply.
    fibre, broad = s.noise(.030, .5, (.018, 1)), s.noise(1.6, 1.6, (.25, 1))
    c = mix(low, light, .30 + .55 * broad)
    c = mix(c, deep, late * (.34 + .30 * broad))
    c = c * (1 + (fibre - .5) * .55)[..., None]
    dash = ease(.70, .80, s.noise(.020, .3, (.045, 1))) * ease(.45, .75, late + .25)
    c = mix(c, pore, dash * pores)
    c = mix(c, red, ease(.6, .85, s.noise(2.8, 1.4)) * .30)
    knock = s.scratches(26, .5, .008) * .9
    c = mix(c, light, knock * .35)
    high = -dash * .0032 * pores + (fibre - .5) * .0014 - late * .0012 + (broad - .5) * .006 - knock * .003
    worn = ease(.55, .8, s.noise(1.8, 1.5))
    return c, high, (.30 if not dark else .26) + dash * .22 + worn * .16 + (fibre - .5) * .10 + knock * .2


def oakwood(s):
    return wood(s, False, ("#b97a26", "#84480f", "#d99c3c", "#4f2a0a", "#a85e1a"), 7, 1.0)


def cherrywood(s):
    return wood(s, True, ("#8c3a1c", "#53200f", "#ad5227", "#35130a", "#74261a"), 9, .65)


def paint(s):
    """Thick old gloss paint on wood, white so that the game can tint it: brush strokes, drips, chips down to the wood."""
    brush, soft = s.noise(.05, .6, (.03, 1)), s.noise(1.5, 1.8)
    n = s.noise(.22, 1.1)
    chip = ease(.925, .933, n * .8 + s.noise(.05, 1.2) * .25)
    rim = ease(.913, .925, n * .8 + s.noise(.05, 1.2) * .25) - chip
    crack = ease(.014, .004, np.abs(s.bent(s.noise(.5, 1.6, (.35, 1.2)), [(brush - .5) * .06, (soft - .5) * .1]) - .5)) * ease(.60, .75, soft)
    c = mix("#dcd8cd", "#f1eee4", .35 + .4 * brush + .25 * soft)
    c = mix(c, "#a08c6c", crack * .6)
    c = mix(c, "#8a5e38", chip)
    c = mix(c, "#fffdf4", rim * .5)
    c = mix(c, "#b7a98e", ease(.68, .9, s.noise(.9, 1.4)) * .30)
    return c, (brush - .5) * .0026 - chip * .005 - crack * .0015 + (soft - .5) * .006, .34 + .10 * (brush - .5) + chip * .4 + crack * .2


def enamel(s):
    """White enamel or glaze to be tinted: glossy, faintly wavy, crazed in places, with chips that show dark iron."""
    f1, f2, one = s.cells(900)
    n = s.noise(.28, 1.2)
    small = s.noise(.05, 1.0)
    chip = ease(.925, .933, n * .85 + small * .2)
    ring = ease(.905, .925, n * .85 + small * .2) - chip
    craze = ease(.0035, .0008, f2 - f1) * ease(.60, .74, s.noise(1.2, 1.5))
    c = mix("#e6e3d9", "#f6f4ec", s.noise(1.1))
    c = mix(c, "#b9a988", craze * .35)
    c = mix(c, "#a5663a", ring * .7)
    c = mix(c, "#2b2422", chip)
    speck = ease(.86, .90, s.noise(.018, .4))
    c = mix(c, "#8d8576", speck * .35)
    return c, (s.noise(.9, 2.6) - .5) * .010 - chip * .004 + (small - .5) * .0004, .10 + .05 * n + chip * .55 + craze * .05, 0.0


def cardboard(s):
    """Brown card, with the waves of its middle layer showing through and paper fibres in it."""
    wave = .5 + .5 * np.sin(s.x / s.m * 2 * np.pi * 34)
    fibre = s.noise(.03, .7, (.25, 1)) * .5 + s.noise(.03, .7, (1, .25)) * .5
    blot, fine = s.noise(.8, 1.5), s.noise(.012, .4)
    c = mix("#9f7547", "#c79b68", .2 + .5 * fibre + .3 * blot)
    c = mix(c, "#8a6238", wave * .13)
    bits = ease(.78, .86, s.noise(.025, .5, (.4, 1)))
    c = mix(c, "#6a4a2c", bits * .45)
    c = mix(c, "#e0bd8c", ease(.8, .9, s.noise(.03, .6, (1, .4))) * .5)
    crease = s.scratches(16, 1.4, .007)
    c = mix(c, "#dcbd92", crease * .45)
    dent = s.noise(.5, 2.2)
    return c, wave * .0022 + (fibre - .5) * .0022 - crease * .005 + (dent - .5) * .02, .86 + .08 * (fine - .5)


def corkboard(s):
    f1, f2, one = s.cells(5200)
    g1, g2, two = s.cells(26000)
    c = mix("#9a6230", "#d6a262", np.where(one > .5, one, two))
    c = mix(c, "#4d2c14", np.where(one > .90, .75, 0))
    edge = ease(.010, .001, f2 - f1)
    c = mix(c, "#6d421f", edge * .55)
    hole = ease(.013, .009, s.cells(160)[0])
    c = mix(c, "#2c180b", hole)
    fine = s.noise(.01, .3)
    c = c * (1 + (fine - .5) * .3)[..., None]
    return c, (one - .5) * .005 - edge * .005 + (two - .5) * .002 - hole * .012, .88, 0.0, 1 - .3 * edge - .5 * hole


def weave(s):
    """Plain cloth to be tinted. A thread is a finger wide, over one and under the next."""
    n = 80                                                              # Threads across the sheet, an even number.
    jog = (s.noise(.5, 1.8) - .5) * .020, (s.noise(.5, 1.8) - .5) * .020
    u, v = (s.x + jog[0]) / s.m * n, (s.y + jog[1]) / s.m * n
    over = (np.floor(u) + np.floor(v)) % 2 == 0
    across, down = np.abs(u % 1 - .5) * 2, np.abs(v % 1 - .5) * 2
    warp = np.sqrt(np.clip(1 - across ** 2, 0, 1)) * np.where(over, 1 - .30 * down ** 2, .25 * down ** 2)
    weft = np.sqrt(np.clip(1 - down ** 2, 0, 1)) * np.where(over, .25 * across ** 2, 1 - .30 * across ** 2)
    high = np.maximum(warp, weft)
    ply = .5 + .5 * np.sin(np.where(warp > weft, (v * 2.5 + u * 1.2), (u * 2.5 - v * 1.2)) * 2 * np.pi)
    each = s.r.random((2, n)).astype("f4")
    tone = np.where(warp > weft, each[0][np.floor(u).astype(int) % n], each[1][np.floor(v).astype(int) % n])
    fuzz, fade = s.noise(.02, .5), s.noise(1.2, 1.5)
    c = mix("#a9a59b", "#f0ede4", .15 + .55 * high + .16 * ply + .16 * tone + .2 * (fuzz - .5) + .16 * (fade - .5))
    return c, high * .0045 + ply * .0008 + (fuzz - .5) * .0015, .88 + .06 * (fuzz - .5), 0.0, .55 + .45 * high


def wallpaper(s):
    """Faded stripes and sprigs, for the inside of the larder. One sprig is as long as an arm."""
    from PIL import ImageDraw, ImageFilter
    n = s.n
    im = Image.new("RGB", (n, n), "#c9b48a")
    d = ImageDraw.Draw(im)
    w = n / 8
    for i in range(8):
        d.rectangle((i * w, 0, i * w + w * .5, n), fill="#bfa97c")
        for k in (.5, 1):
            d.rectangle((i * w + w * k - 5, 0, i * w + w * k + 5, n), fill="#9d8558")
    for i in range(8):
        for j in range(4):
            cx, cy = (i + .25) * w, (j + (.25 if i % 2 else .75)) * n / 4
            for off in (-n, 0, n):
                y = cy + off
                d.line([(cx, y + 150), (cx + 10, y + 60), (cx, y)], fill="#6f7a4c", width=9)
                for a, b in ((-1, 95), (1, 55), (-1, 20)):
                    d.polygon([(cx + 4, y + b), (cx + a * 34, y + b - 30), (cx + a * 62, y + b - 22), (cx + a * 36, y + b - 2)], fill="#7f8a58")
                for r, col in ((46, "#a65a48"), (33, "#bd7460"), (19, "#d6a07f"), (8, "#8b3f34")):
                    for q in range(6):
                        t = q * np.pi / 3 + r
                        d.ellipse((cx + r * .5 * np.cos(t) - r * .55, y - 20 + r * .5 * np.sin(t) - r * .55, cx + r * .5 * np.cos(t) + r * .55, y - 20 + r * .5 * np.sin(t) + r * .55), fill=col)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), "f4") / 255
    c = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    old, damp, fibre = s.noise(1.3, 1.4), s.noise(2.6, 1.6), s.noise(.02, .4)
    c = mix(c, "#b39a6c", .18 + .35 * ease(.4, .75, old))
    ring = ease(.05, .01, np.abs(damp - .62))
    c = mix(c, "#7a5c34", ease(.60, .66, damp) * .28 + ring * .22)
    c = c * (1 + (fibre - .5) * .14)[..., None]
    seam = ease(.012, .003, np.abs(s.x - s.m / 2))
    c = mix(c, "#6f5a38", seam * .5)
    return c, (old - .5) * .012 + (fibre - .5) * .001 - seam * .003 + ease(.62, .8, damp) * .006, .82




SHEETS = dict(linodark=(4, lambda s: lino(s, False)), linolight=(4, lambda s: lino(s, True)), inox=(4, inox), frost=(4, frost), oakwood=(4, oakwood), cherrywood=(4, cherrywood),
              paint=(4, paint), enamel=(2, enamel), cardboard=(2, cardboard, 1024), corkboard=(2, corkboard, 1024), weave=(1, weave, 1024),
              wallpaper=(4, wallpaper))


def make(name, out):
    metres, draw, *dots = SHEETS[name]
    s = Sheet(name, metres, *dots)
    s.save(out, name, *draw(s))


if __name__ == "__main__":
    for sheet in sys.argv[2:] or SHEETS:
        make(sheet, sys.argv[1])
