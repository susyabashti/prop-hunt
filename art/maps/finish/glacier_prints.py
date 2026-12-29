"""Everything printed or written on Frozen Layover, on one sheet: python art/maps/finish/glacier_prints.py OUT

The airline's name and emblem, the cockpit's dials, posters, and the weather station's maps, clocks and paper rolls. All of
it is drawn here. Halfway Airways is made up, and so is every place it flies to. `place(name)` says where a picture lies.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "..", "props"))  # At the end: a map and its props have the same name there.
import labels as L  # noqa: E402

SIDE = 2048
PICTURES = {}   # name: how to draw it, width, height
INK, CREAM, RED, GOLD, TEAL, NIGHT = "#2b1d16", "#f4e8cb", "#c23a2b", "#e2a93b", "#1f7f86", "#22355c"


def picture(w, h):
    def wrap(fn):
        PICTURES[fn.__name__] = (fn, w, h)
        return fn
    return wrap


def places():
    """Rows from the top, the highest pictures first, each with a little room around it."""
    out, x, y, row = {}, 0, 0, 0
    for name, (_, w, h) in sorted(PICTURES.items(), key=lambda i: (-i[1][2], -i[1][1], i[0])):
        if x + w + 12 > SIDE:
            x, y, row = 0, y + row, 0
        out[name] = (x + 6, y + 6, w, h)
        x, row = x + w + 12, max(row, h + 12)
    assert y + row <= SIDE, f"the sheet is {y + row} high"
    return out


def place(name):
    """Left, top, right and bottom of a picture, as parts of the sheet from its top left corner."""
    x, y, w, h = _places[name]
    return x / SIDE, y / SIDE, (x + w) / SIDE, (y + h) / SIDE


@picture(2036, 190)
def title(p, q):
    p.text(1018, 96, "HALFWAY AIRWAYS", 190, NIGHT, spread=17)


@picture(420, 420)
def emblem(p, q):
    L.halfway(p, 210, 210, 206)


@picture(560, 130)
def number(p, q):
    p.text(280, 66, "HW-0.5", 150, NIGHT, "sans")


def dial(p, x, y, r, q, numbers=True, face="#15181a", ink="#efe6c8", hand="#f2ead2"):
    p.oval(x, y, r, r, "#8b8f90"), p.oval(x, y, r * .92, r * .92, "#2c3032"), p.oval(x, y, r * .84, r * .84, face)
    n = q.choice((8, 10, 12))
    for i in range(n * 2 + 1):
        a = math.radians(135 + 270 * i / (n * 2))
        k = .62 if i % 2 == 0 else .70
        p.line([(x + math.cos(a) * r * k, y + math.sin(a) * r * k), (x + math.cos(a) * r * .79, y + math.sin(a) * r * .79)], ink, r * .045)
        if numbers and i % 4 == 0 and r > 26:
            p.text(x + math.cos(a) * r * .46, y + math.sin(a) * r * .46, str(i // 2), r * .22, ink, "sans")
    a = math.radians(q.uniform(135, 405))
    p.line([(x - math.cos(a) * r * .15, y - math.sin(a) * r * .15), (x + math.cos(a) * r * .66, y + math.sin(a) * r * .66)], hand, r * .07)
    p.oval(x, y, r * .10, r * .10, "#6a6e70")


def horizon(p, x, y, r):
    """The ground stands where the sky should be, and a little askew."""
    p.oval(x, y, r, r, "#8b8f90"), p.oval(x, y, r * .92, r * .92, "#2c3032"), p.oval(x, y, r * .82, r * .82, "#5fa3c4")
    t = [math.radians(a) for a in range(-14, 167, 6)]
    p.poly([(x + math.cos(a) * r * .82, y + math.sin(a) * r * .82) for a in t], "#7a5234")
    p.line([(x + math.cos(t[0]) * r * .82, y + math.sin(t[0]) * r * .82), (x + math.cos(t[-1]) * r * .82, y + math.sin(t[-1]) * r * .82)], CREAM, r * .05)
    p.line([(x - r * .5, y), (x - r * .18, y), (x, y + r * .12), (x + r * .18, y), (x + r * .5, y)], GOLD, r * .09)


@picture(1240, 290)
def panel(p, q):
    """The pilots' dials: the same six in front of each, and the engines' in the middle."""
    p.fill("#33413f"), p.rect(6, 6, 1234, 284, None, 16, "#1d2625", 4)
    for side in (0, 1):
        for i in range(6):
            x, y = 80 + side * 810 + (i % 3) * 135, 78 + (i // 3) * 134
            horizon(p, x, y, 58) if i == 1 else dial(p, x, y, 58, q)
    for i in range(12):
        dial(p, 506 + (i % 4) * 76, 62 + (i // 4) * 82, 35, q)
    for x in (470, 770):
        for y in range(40, 270, 46):
            p.oval(x, y, 7, 7, q.choice((RED, "#4fae62", GOLD, "#5b6664")))


@picture(780, 290)
def switches(p, q):
    """Overhead: row upon row of small switches, and one that nobody knows."""
    p.fill("#3a4644"), p.rect(6, 6, 774, 284, None, 12, "#1d2625", 4)
    for j in range(5):
        for i in range(24):
            x, y = 36 + i * 31, 34 + j * 50
            p.rect(x - 9, y - 11, x + 9, y + 15, "#222a29", 3)
            up = q.random() < .6
            p.rect(x - 3, y - (10 if up else 1), x + 3, y + (3 if up else 12), "#d8d4c4", 3)
            p.rect(x - 8, y + 19, x + 8, y + 22, "#cfd3c4", 1)
    p.rect(610, 118, 700, 176, GOLD, 6), p.text(655, 147, "THIS ONE?", 14, INK, "sans")


@picture(620, 440)
def weather_map(p, q):
    p.fill("#ece3c8"), p.rect(8, 8, 612, 432, None, 0, INK, 2)
    land = [(60, 440), (90, 330), (170, 300), (200, 210), (290, 190), (330, 110), (430, 90), (470, 150), (560, 140), (612, 200), (612, 440)]
    p.poly(land, "#cdd3a6"), p.line(land, "#6d7a52", 3)
    for cx, cy, n, sign, c in ((190, 130, 5, "H", "#24549b"), (420, 290, 6, "L", RED)):
        for i in range(1, n):
            r = 22 + i * 27
            p.line([(cx + math.cos(a / 20 * math.pi) * r * (1.25 + .10 * math.sin(a / 10 * math.pi + i)), cy + math.sin(a / 20 * math.pi) * r * .8) for a in range(41)], "#5b6672", 2)
        p.text(cx, cy, sign, 52, c)
    front = [(60 + i * 26, 250 + 46 * math.sin(i / 3.2)) for i in range(21)]
    p.line(front, "#24549b", 5)
    for x, y in front[1::3]:
        p.poly([(x - 11, y), (x + 11, y), (x, y + 17)], "#24549b")
    p.rect(394, 364, 600, 420, "#f7f1df", 4, INK, 2), p.text(497, 392, "SNOW, LATER SNOW", 18, INK, "sans")


@picture(330, 440)
def clouds(p, q):
    p.fill("#f1ead6"), p.rect(8, 8, 322, 432, None, 0, NIGHT, 3), p.text(165, 38, "KNOW YOUR CLOUDS", 28, NIGHT)
    for i, name in enumerate(("FLUFFY", "FLAT", "TALL", "THAT ONE")):
        x, y = 16 + (i % 2) * 152, 66 + (i // 2) * 182
        p.rect(x, y, x + 146, y + 146, ("#6fa9cf", "#8cb7cc", "#4d86b4", "#5b6f86")[i])
        for _ in range(16):
            a, b = {0: (34, 20), 1: (56, 5), 2: (18, 46), 3: (40, 24)}[i]
            p.oval(x + 73 + q.gauss(0, a * .5), y + 78 + q.gauss(0, b * .5), a * .42, min(a, b + 9) * .5, "#ffffff" if i < 3 else "#39424e")
        if i == 3:
            p.poly([(x + 70, y + 88), (x + 90, y + 88), (x + 80, y + 108), (x + 94, y + 108), (x + 62, y + 142), (x + 72, y + 114), (x + 60, y + 114)], GOLD)
        p.text(x + 73, y + 163, name, 23, INK, "sans")


def face(p, x, y, r, h, m, name):
    p.oval(x, y, r, r, "#3a2a1e"), p.oval(x, y, r * .9, r * .9, "#f6efdc")
    for i in range(12):
        a = math.tau * i / 12
        p.line([(x + math.cos(a) * r * .72, y + math.sin(a) * r * .72), (x + math.cos(a) * r * .84, y + math.sin(a) * r * .84)], INK, 5 if i % 3 == 0 else 3)
    for a, l, w in ((h / 12 + m / 720, .46, 7), (m / 60, .70, 4)):
        a = math.tau * a - math.pi / 2
        p.line([(x, y), (x + math.cos(a) * r * l, y + math.sin(a) * r * l)], INK, w)
    p.oval(x, y, 6, 6, RED), p.text(x, y + r + 24, name, 28, CREAM, "sans")


@picture(620, 240)
def clocks(p, q):
    p.fill("#5b3d28"), p.rect(6, 6, 614, 234, None, 8, "#3a2618", 5)
    for i, (h, m, name) in enumerate(((10, 10, "THERE"), (4, 0, "HERE (TEA)"), (7, 5, "HALFWAY"))):
        face(p, 110 + i * 200, 102, 80, h, m, name)


@picture(700, 150)
def roll(p, q):
    """Paper from a barograph, with the moment the plane came down."""
    p.fill("#f3edd8")
    for i in range(1, 12):
        p.line([(0, i * 12.5), (700, i * 12.5)], "#e0a58c", 1)
    for i in range(1, 28):
        p.line([(i * 25, 0), (i * 25, 150)], "#e0a58c", 2 if i % 4 == 0 else 1)
    y, pts = 70, []
    for x in range(0, 700, 4):
        y += q.gauss(0, 1.1) + (70 - y) * .02
        pts.append((x, y + (45 * math.sin((x - 430) / 3) * math.exp(-(x - 430) / 22) if x > 430 else 0)))
    p.line(pts, "#3d3aa0", 3), p.text(545, 24, "WHAT WAS THAT?", 25, "#3d3aa0", "pen")


@picture(330, 440)
def poster_sea(p, q):
    p.fill(GOLD), p.rect(14, 14, 316, 426, "#7cc4cf")
    p.oval(240, 110, 46, 46, "#f8df94"), p.poly([(14, 260), (120, 170), (200, 250), (316, 200), (316, 330), (14, 330)], "#3f8c63")
    p.rect(14, 300, 316, 372, "#1f7f86")
    for i in range(9):
        p.line([(20 + i * 34, 318 + (i % 3) * 16), (44 + i * 34, 318 + (i % 3) * 16)], "#bfe5e4", 4)
    p.poly([(60, 300), (170, 300), (150, 326), (80, 326)], RED), p.poly([(112, 296), (112, 214), (160, 290)], CREAM)
    p.rect(14, 372, 316, 426, CREAM), p.text(165, 399, "PORT MAYBE", 42, NIGHT)


@picture(330, 440)
def poster_moon(p, q):
    p.fill(CREAM), p.rect(14, 14, 316, 426, NIGHT)
    L.halfway(p, 165, 150, 108, words=False)
    p.poly([(14, 372), (90, 262), (140, 330), (214, 240), (316, 372)], "#dfeaf2"), p.poly([(214, 240), (316, 372), (190, 372)], "#a9c3d6")
    p.rect(14, 356, 316, 426, RED), p.text(165, 379, "WE GET YOU", 30, CREAM), p.text(165, 408, "HALFWAY", 34, "#f9d873")


@picture(760, 330)
def route(p, q):
    """Every flight ends in the middle."""
    p.fill("#dcead8"), p.rect(10, 10, 750, 320, "#a9d0d4", 0, NIGHT, 4)
    for pts in ([(40, 60), (190, 40), (250, 120), (200, 230), (120, 290), (60, 200)], [(470, 60), (640, 40), (720, 130), (700, 270), (560, 290), (500, 190)], [(330, 230), (400, 215), (420, 270), (350, 285)]):
        soft = [(x + q.uniform(-8, 8), y + q.uniform(-8, 8)) for a, b in zip(pts, pts[1:] + pts[:1]) for x, y in (a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))]
        p.poly(soft, "#f0dfae"), p.line(soft + soft[:1], "#a5834a", 2)
    ends = [(120, 100, "ELSEWHERE"), (150, 220, "PORT MAYBE"), (610, 90, "NEARLY"), (620, 230, "FAR ENOUGH")]
    for x, y, name in ends:
        p.line([(x + (370 - x) * t / 20, y + (160 - y) * t / 20 - 50 * math.sin(t / 20 * math.pi)) for t in range(21)], RED, 4)
        p.oval(x, y, 7, 7, NIGHT), p.text(x, y + 20, name, 22, NIGHT)
    p.oval(370, 160, 15, 15, RED), p.oval(370, 160, 8, 8, CREAM), p.text(370, 192, "HALFWAY", 28, RED)


@picture(230, 90)
def way_out(p, q):
    p.rect(2, 2, 228, 88, "#1f6145", 10), p.rect(8, 8, 222, 82, None, 6, CREAM, 3), p.text(115, 46, "EXIT, MIND SNOW", 21, CREAM, "sans")


@picture(330, 130)
def bar_sign(p, q):
    p.rect(2, 2, 328, 128, NIGHT, 18), p.rect(10, 10, 320, 120, None, 12, GOLD, 4)
    p.text(165, 52, "THE HOLD BAR", 44, "#f9d873"), p.text(165, 95, "last orders at landing", 24, CREAM, "pen")


@picture(230, 230)
def crate(p, q):
    p.text(115, 40, "MAYBE FRAGILE", 27, INK, "sans"), p.rect(30, 62, 200, 66, INK)
    for x in (78, 152):
        p.poly([(x, 84), (x + 26, 118), (x + 10, 118), (x + 10, 160), (x - 10, 160), (x - 10, 118), (x - 26, 118)], INK)
    p.rect(30, 172, 200, 176, INK), p.text(115, 200, "HALFWAY FIELD", 26, INK, "sans")


@picture(230, 330)
def scale(p, q):
    """A thermometer that ran out of numbers."""
    p.rect(2, 2, 228, 328, "#f6f0dc", 12, INK, 3), p.rect(106, 26, 124, 268, "#e9dfc3", 9, INK, 2)
    p.oval(115, 286, 24, 24, RED, INK, 2), p.rect(111, 220, 119, 280, RED)
    for i in range(12):
        y = 40 + i * 19
        p.line([(130, y), (148 if i % 2 else 158, y)], INK, 2)
        if i % 2 == 0:
            p.text(164, y, ("MILD", "FRESH", "COLD", "COLDER", "BRR", "TEA!")[i // 2], 15, INK, "sans", anchor="lm")


_places = places()


def main(out):
    q = random.Random(5)
    sheet = Image.new("RGBA", (SIDE, SIDE))
    for name, (fn, w, h) in PICTURES.items():
        im = Image.new("RGBA", (w * 2, h * 2))
        fn(L.Pen(im), q)
        x, y, *_ = _places[name]
        sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y))
    # Behind clear dots lies the colour of the letters, or their edges turn black when seen from afar.
    a = np.asarray(sheet).copy()
    clear = a[..., 3] < 30
    a[clear, :3] = (34, 53, 92)
    os.makedirs(out, exist_ok=True)
    Image.fromarray(a).save(f"{out}/airline-colour.webp", quality=86, method=5, exact=True)
    flat = np.zeros((256, 256, 3), "u1")
    Image.fromarray(flat + np.array([128, 128, 255], "u1")).save(f"{out}/airline-normal.webp", quality=80)
    Image.fromarray(flat + np.array([255, 120, 0], "u1")).save(f"{out}/airline-orm.webp", quality=80)


if __name__ == "__main__":
    main(sys.argv[1])
