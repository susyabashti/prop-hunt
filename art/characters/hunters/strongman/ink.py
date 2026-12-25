"""The Strongman's tattoos, drawn here: a barrel with a star, bound with rope, and two crossed hand hooks."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from tattoo import done, rope, star

N = 1024


def barrel():
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    y = np.linspace(190, 834, 60)
    half = lambda q: 190 + 62 * (1 - ((q - 512) / 322) ** 2)
    out = [(512 - half(q), q) for q in y] + [(512 + half(q), q) for q in y[::-1]]
    d.polygon(out, fill=40)
    for k in np.linspace(-1, 1, 8)[1:-1]:  # staves
        d.line([(512 + k * half(q), q) for q in y], fill=170, width=6)
    for k, s in ((-1, 1), (1, -1)):  # shade at both sides, in short strokes
        for q in np.arange(205, 825, 15):
            e = 512 + k * (half(q) - 4)
            d.line([(e, q), (e + s * (62 + 26 * np.sin(q * 0.13)), q + 12)], fill=190, width=5)
    for q in (262, 372, 652, 762):  # hoops
        w = half(q) + 10
        d.line([(512 + w * np.sin(t), q + 20 * np.cos(t)) for t in np.linspace(-np.pi / 2, np.pi / 2, 40)], fill=255, width=34)
        d.line([(512 + w * np.sin(t), q + 20 * np.cos(t) - 2) for t in np.linspace(-1.1, 0.6, 30)], fill=90, width=7)
    d.line(out + out[:1], fill=255, width=14)
    d.ellipse((512 - 186, 168, 512 + 186, 214), fill=70, outline=255, width=12)
    d.ellipse((512 - 122, 390, 512 + 122, 634), fill=0, outline=255, width=11)
    star(d, 512, 514, 108, 255)
    star(d, 512, 514, 58, 60)
    t = np.linspace(np.radians(118), np.radians(422), 160)  # a rope round it, open above
    rope(d, np.stack([512 + 420 * np.cos(t), 540 + 420 * np.sin(t)], 1), 46)
    for k in (-1, 1):
        star(d, 512 + k * 250, 108, 44, 235, turn=k * 14)
    star(d, 512, 70, 58, 255)
    return done(im)


def hooks():
    im = Image.new("L", (N, N), 0)
    for k in (1, -1):
        one = Image.new("L", (N, N), 0)
        d = ImageDraw.Draw(one)
        d.rounded_rectangle((372, 120, 652, 196), 36, fill=90, outline=255, width=13)
        for x in range(412, 640, 34):
            d.line([(x, 130), (x - 12, 186)], fill=230, width=6)
        d.line([(512, 196), (512, 640)], fill=255, width=40)
        d.line([(506, 210), (506, 630)], fill=60, width=9)
        t = np.linspace(np.pi, -0.35, 60)
        P = [(642 + 130 * np.cos(a), 640 + 130 * np.sin(a)) for a in t]
        for i in range(len(P) - 1):
            d.line(P[i:i + 2], fill=255, width=int(40 - 26 * i / len(P)))
        d.ellipse((492, 620, 532, 660), fill=255)
        one = one.rotate(k * 34, Image.BICUBIC, center=(512, 512))
        if k < 0:
            cut = one.filter(ImageFilter.MaxFilter(21)).point(lambda v: 255 if v > 60 else 0)
            im.paste(0, mask=cut)
        im = Image.fromarray(np.maximum(np.asarray(im), np.asarray(one)))
    star(ImageDraw.Draw(im), 512, 900, 62, 255)
    return done(im)


if __name__ == "__main__":
    import sys
    Image.fromarray((np.hstack([barrel(), hooks()]) * -255 + 255).astype(np.uint8)).save(sys.argv[1])
