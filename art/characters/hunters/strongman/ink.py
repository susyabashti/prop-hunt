"""The Strongman's tattoos, drawn here: a barrel with a star, bound with rope, and an iron weight with a star."""
import numpy as np
from PIL import Image, ImageDraw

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


def weight():
    """An iron ball weight with a star, its handle bound with cord. One closed, round shape: tattoos are seen small, blurred and from
    every side, so nothing here crosses, and no line ends in a hook."""
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    t = np.linspace(np.radians(118), np.radians(422), 120)  # the ball stands on a flat foot
    ball = np.stack([512 + 316 * np.cos(t), 612 + 316 * np.sin(t)], 1)
    foot = 612 + 316 * np.sin(np.radians(62))
    u = np.linspace(np.pi, 2 * np.pi, 60)  # the handle, one thick bow
    q = np.sign(np.cos(u)) * np.abs(np.cos(u)) ** 0.62
    bow = np.stack([512 + 200 * q, 372 + 252 * -np.abs(np.sin(u)) ** 0.62], 1)
    line = [(312, 470)] + [tuple(k) for k in bow] + [(712, 470)]
    d.line(line, fill=255, width=104, joint="curve")
    d.line(line, fill=70, width=76, joint="curve")
    for k in range(6, 55, 4):  # cord
        c, e = bow[k], bow[min(k + 2, 59)] - bow[k - 2]
        e = e / np.linalg.norm(e)
        n = np.array([-e[1], e[0]])
        d.line([tuple(c + n * 42 - e * 9), tuple(c - n * 42 + e * 9)], fill=240, width=9)
    d.polygon([tuple(k) for k in ball], fill=120)
    for y in np.arange(foot - 14, 330, -17):  # round, by short strokes that get longer toward the edge in the shade
        w = np.sqrt(max(316 ** 2 - (y - 612) ** 2, 0))
        d.line([(512 + w, y), (512 + w - 46 - 70 * np.sin((y - 296) / 620 * np.pi), y - 10)], fill=225, width=8)
        d.line([(512 - w, y), (512 - w + 34, y - 6)], fill=205, width=7)
    d.line([tuple(k) for k in ball] + [tuple(ball[0])], fill=255, width=22, joint="curve")
    d.ellipse((512 - 196, 612 - 196, 512 + 196, 612 + 196), fill=0, outline=255, width=14)
    star(d, 512, 620, 168, 255)
    return done(im)


if __name__ == "__main__":
    import sys
    Image.fromarray((np.hstack([barrel(), weight()]) * -255 + 255).astype(np.uint8)).save(sys.argv[1])
