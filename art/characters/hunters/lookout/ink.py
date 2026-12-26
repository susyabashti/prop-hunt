"""The Lookout's tattoos, drawn here: a band of rope, waves and eyes round the arm, and a pocket compass."""
import numpy as np
from PIL import Image, ImageDraw

from tattoo import done, rope, star


def band():
    """It closes on itself: the right edge goes on at the left."""
    W, H = 1536, 512
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for y in (54, 458):
        rope(d, [(x, y) for x in np.linspace(-60, W + 60, 80)], 52)
    for y in (104, 408):
        d.rectangle((0, y - 9, W, y + 9), fill=255)
    n = 6
    p = W / n
    for i in range(-1, n + 1):
        c = (i + 0.5) * p
        t = np.linspace(-1, 1, 30)
        lid = 74 * np.cos(t * np.pi / 2) ** 0.8
        eye = [(c + q * 100, 256 - k) for q, k in zip(t, lid)] + [(c + q * 100, 256 + k) for q, k in zip(t[::-1], lid)]
        d.polygon(eye, fill=30)
        d.line(eye + eye[:1], fill=255, width=13)
        d.ellipse((c - 46, 210, c + 46, 302), fill=255)
        d.ellipse((c - 15, 228, c + 15, 258), fill=0)
        for k in (-1, 1):
            a = c + p / 2
            tri = [(a - 62, 256 + k * 134), (a + 62, 256 + k * 134), (a, 256 + k * 28)]
            d.polygon(tri, fill=225)
            d.polygon([(a - 24, 256 + k * 118), (a + 24, 256 + k * 118), (a, 256 + k * 76)], fill=0)
            for q in (-0.62, -0.31, 0, 0.31, 0.62):
                d.line([(c + q * 100, 256 + k * (92 + 14 * (1 - abs(q)))), (c + q * 122, 256 + k * 128)], fill=215, width=9)
    return done(im, 1.8)


def compass():
    """A pocket compass with one needle. Not a compass rose: seen small, its four long points in a ring turn into a cross."""
    N = 1024
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    x, y = 512, 590
    d.ellipse((x - 92, 26, x + 92, 210), outline=255, width=26)  # the ring it hangs on
    d.rectangle((x - 46, 176, x + 46, 236), fill=120, outline=255, width=13)
    d.ellipse((x - 392, y - 392, x + 392, y + 392), fill=105, outline=255, width=20)
    d.ellipse((x - 318, y - 318, x + 318, y + 318), fill=0, outline=255, width=12)
    for k in range(48):  # the milled edge
        a = np.radians(k * 7.5)
        d.line([(x + 334 * np.cos(a), y + 334 * np.sin(a)), (x + 374 * np.cos(a), y + 374 * np.sin(a))], fill=225, width=8)
    for k in range(36):
        a = np.radians(k * 10)
        r = 284 if k % 3 else 266
        d.line([(x + r * np.cos(a), y + r * np.sin(a)), (x + 306 * np.cos(a), y + 306 * np.sin(a))], fill=235, width=6 if k % 3 else 11)
    a = np.radians(-62)
    u, v = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
    o = np.array([x, y], float)
    tip, end, s, q = o + u * 252, o - u * 252, o + v * 62, o - v * 62
    d.polygon([tuple(tip), tuple(s), tuple(q)], fill=255)
    d.polygon([tuple(end), tuple(s), tuple(q)], fill=50)
    d.line([tuple(end), tuple(s), tuple(q), tuple(end), tuple(s)], fill=255, width=11, joint="curve")
    d.ellipse((x - 26, y - 26, x + 26, y + 26), fill=0, outline=255, width=9)
    return done(im)


if __name__ == "__main__":
    import sys
    a, b = band(), compass()
    out = np.zeros((1024, 2560), np.float32)
    out[256:768, :1536], out[:, 1536:] = a, b
    Image.fromarray((255 - out * 255).astype(np.uint8)).save(sys.argv[1])
