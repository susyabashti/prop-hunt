"""The Lookout's tattoos, drawn here: a band of rope, waves and eyes round the arm, and a compass star."""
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
    N = 1024
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    for r, w in ((420, 14), (380, 7), (214, 9)):
        d.ellipse((512 - r, 512 - r, 512 + r, 512 + r), outline=255, width=w)
    for k in range(72):
        a = np.radians(k * 5)
        r = 352 if k % 6 else 330
        d.line([(512 + r * np.cos(a), 512 + r * np.sin(a)), (512 + 380 * np.cos(a), 512 + 380 * np.sin(a))], fill=235, width=5 if k % 6 else 10)
    for big, (r, base, off) in enumerate(((300, 66, 45), (470, 92, 0))):
        for k in range(4):
            a = np.radians(off + 90 * k)
            u, v = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
            o = np.array([512.0, 512])
            tip = o + u * r
            s, q = o + (u + v) / np.sqrt(2) * base, o + (u - v) / np.sqrt(2) * base
            d.polygon([tuple(tip), tuple(s), tuple(o)], fill=255)
            d.polygon([tuple(tip), tuple(q), tuple(o)], fill=45)
            d.line([tuple(tip), tuple(q), tuple(o), tuple(tip), tuple(s)], fill=255, width=9, joint="curve")
    d.ellipse((488, 488, 536, 536), fill=0, outline=255, width=9)
    return done(im)


if __name__ == "__main__":
    import sys
    a, b = band(), compass()
    out = np.zeros((1024, 2560), np.float32)
    out[256:768, :1536], out[:, 1536:] = a, b
    Image.fromarray((255 - out * 255).astype(np.uint8)).save(sys.argv[1])
