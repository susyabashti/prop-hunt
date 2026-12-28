"""Surfaces that only Redrock Gulch has: python art/maps/finish/town_sheets.py OUT [sheet ...]

Worked out as pictures in a minute, like those of `kitchen_sheets.py`. `clapboard` and `barnwood` are drawn pale, so that
every house can tint them. `signs` holds what is painted over the doors and the posters, all drawn here. Its letters are
Rye by Sorkin Type, under the Open Font License (art/maps/fonts).
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from kitchen_sheets import Sheet, ease, mix

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "fonts", "Rye.ttf")


def boards(s, n, upright, joints, wobble=.006):
    """Boards side by side: where across a board each dot lies (0 to 1), a number for each board, and how far the next end is."""
    a, b = (s.x, s.y) if upright else (s.y, s.x)
    a = a + (s.noise(1.6, 1.8, (1, .3) if upright else (.3, 1)) - .5) * wobble * 2
    u = a / s.m * n
    row = np.floor(u).astype(int) % n
    cut, tone = s.r.random((n, joints)) * s.m / joints * .5 + np.arange(joints) * s.m / joints, s.r.random((n, joints)).astype("f4")
    end, which = np.full(s.x.shape, 9., "f4"), np.zeros(s.x.shape, int)
    past = np.full(s.x.shape, -1.)
    for j in range(joints):
        c = cut[row, j]
        d = (b - c) % s.m
        end = np.minimum(end, np.minimum(d, s.m - d))
        which = np.where((past < 0) | (d < past), j, which)
        past = np.where(past < 0, d, np.minimum(past, d))
    return u % 1, row, tone[row, which], end, b


def grain(s, upright):
    fine = s.noise(.035, .7, (1, .03) if upright else (.03, 1))
    wide = s.noise(.16, 1.2, (1, .08) if upright else (.08, 1))
    line = ease(.10, .02, np.abs((wide * 7 + fine * .8) % 1 - .5))
    return fine, wide, line


def clapboard(s):
    """Boards that lie over each other, painted once and baked by the sun ever since. White, to be tinted."""
    u, row, tone, end, _ = boards(s, 18, False, 2)
    u = 1 - u                                                            # 0 at the lower edge of a board, 1 where the next lies over it.
    fine, wide, line = grain(s, False)
    old = s.noise(.30, 1.1, (.35, 1))
    worn = ease(.65, .71, old * .72 + fine * .26 + ease(.16, .0, u) * .12 + ease(.05, .0, end) * .22)
    rim = ease(.59, .65, old * .72 + fine * .26 + ease(.16, .0, u) * .12 + ease(.05, .0, end) * .22) - worn
    c = mix("#cfcabd", "#efebdf", .25 + .4 * tone + .3 * fine)
    c = mix(c, "#a99f8c", line * .16)
    c = mix(c, "#fffdf2", rim * .5)
    bare = mix(mix("#8d7c66", "#b09c80", fine), "#5f5140", line * .55)
    c = c + (bare - c) * (worn * .9)[..., None]
    shadow = ease(.80, .99, u)                                           # Under the edge of the board above.
    seam = ease(.006, .002, end)
    c = mix(c, "#4a4034", np.clip(shadow * .62 + seam * .8, 0, .9))
    nail = ease(.014, .009, np.hypot(end - .05, (u - .13) * s.m / 18))
    c = mix(c, "#6b4430", nail * .85)
    c = mix(c, "#8a6a4a", ease(.03, .0, np.abs(end - .05)) * ease(.13, .0, u) * .35)
    high = (1 - u) * .020 - ease(.05, .0, u) * .006 - line * .0010 - worn * .0014 - seam * .010 + (tone - .5) * .004 + (fine - .5) * .001
    return c, high, .62 + .2 * worn + .1 * (fine - .5), 0.0, 1 - .55 * shadow - .3 * seam


def barnwood(s):
    """Upright planks of uneven width that never saw a plane. Pale, to be tinted."""
    u, row, tone, end, _ = boards(s, 20, True, 1, .012)
    fine, wide, line = grain(s, True)
    gap = ease(.045, .015, np.minimum(u, 1 - u))
    c = mix(mix("#a09a8e", "#e6e0d2", .10 + .62 * tone + .25 * fine), "#6f675a", line * .62)
    c = mix(c, "#f4efe2", ease(.6, .8, wide) * .3)
    knot = ease(.030, .010, s.cells(26)[0])
    c = mix(c, "#4b4034", knot * .8)
    c = mix(c, "#2a231d", gap * .92)
    nail = np.zeros(s.x.shape, "f4")
    for y in (.35, 2.05, 3.65):
        nail = np.maximum(nail, ease(.014, .009, np.hypot((np.abs(u - .5) - .26) * s.m / 20, s.y - y)))
    c = mix(c, "#59402f", nail * .9)
    split = ease(.012, .003, np.abs(wide - .5)) * ease(.62, .75, s.noise(.8, 1.4))
    c = mix(c, "#3a3028", split * .7)
    return c, (tone - .5) * .012 - gap * .022 - line * .0022 - split * .004 - nail * .002 + (fine - .5) * .002, .82 + .1 * (fine - .5), 0.0, 1 - .7 * gap


def dirt(s):
    """The street: ochre earth, trodden hard and cracked by the sun, with pebbles and two old wheel tracks."""
    soft, mid, grit = s.noise(2.4, 1.8), s.noise(.45, 1.3), s.noise(.03, .4)
    push = [(s.noise(.4, 1.3) - .5) * .16, (s.noise(.4, 1.3) - .5) * .16]
    a1, a2, one = s.cells(300, push)
    b1, b2, two = s.cells(2300, push)
    dry = ease(.44, .62, soft)                                           # Only where water stood is it cracked.
    crack = ease(.026, .006, a2 - a1) * dry
    small = ease(.013, .003, b2 - b1) * dry * ease(.45, .7, mid)
    c = mix("#a9713c", "#d39a58", .1 + .5 * mid + .5 * (soft - .2))
    c = mix(c, "#e2b478", dry * (.25 + .3 * one))
    c = mix(c, "#8f5a30", ease(.60, .8, s.noise(1.1, 1.5)) * .45)
    c = c * (1 + (grit - .5) * .34)[..., None]
    c = mix(c, "#5a3820", np.clip(crack * .85 + small * .5, 0, .9))
    p1, _, kind = s.cells(2600)
    size = .008 + .024 * kind ** 5
    stone = ease(size, size * .72, p1) * (kind > .45)
    c = mix(c, np.where((kind > .72)[..., None], np.array([.42, .20, .11]), np.array([.46, .33, .22])), stone * .85)
    high = (soft - .5) * .05 + (mid - .5) * .022 + (grit - .5) * .004 - crack * .016 - small * .006 + stone * np.sqrt(np.clip(1 - (p1 / size) ** 2, 0, 1)) * size * .7 + dry * (one - .5) * .006
    return c, high, .93, 0.0, 1 - .5 * crack - .25 * small


def redrock(s):
    """Red sandstone in layers, as wind and floods have left it."""
    bend = (s.noise(3.0, 2.0) - .5) * .5 + (s.noise(.5, 1.4) - .5) * .07
    y = s.y + bend
    turn = 2 * np.pi * y / s.m
    layer = .5 + .20 * np.sin(5 * turn + 1) + .15 * np.sin(11 * turn + 2.2) + .10 * np.sin(23 * turn) + .06 * np.sin(47 * turn + .6)
    grit, rough = s.noise(.03, .5), s.noise(.35, 1.3)
    c = mix("#8f3a22", "#d47a4a", layer)
    c = mix(c, "#e8a878", ease(.74, .86, layer) * .65)
    c = mix(c, "#6d2a1a", ease(.30, .18, layer) * .7)
    c = c * (1 + (grit - .5) * .25 + (rough - .5) * .35)[..., None]
    f1, f2, one = s.cells(60, [(s.noise(.6, 1.4) - .5) * .4, (s.noise(.6, 1.4) - .5) * .4])
    crack = ease(.030, .006, f2 - f1)
    c = mix(c, "#45190f", crack * .7)
    ledge = ease(.35, .65, layer)
    return c, ledge * .06 + (rough - .5) * .05 + (one - .5) * .05 - crack * .04 + (grit - .5) * .004, .90, 0.0, .72 + .28 * ledge - .4 * crack


def canvas(s):
    """Heavy cotton that has been out in all weathers, with a seam and a few stains."""
    n = 220
    u, v = s.x / s.m * n, s.y / s.m * n
    weave = .5 + .5 * np.sin(u * 2 * np.pi) * np.sin(v * 2 * np.pi)
    old, soft, fine = s.noise(.9, 1.4), s.noise(.3, 1.6), s.noise(.02, .4)
    c = mix("#cdbd98", "#efe5cd", .3 + .3 * weave + .4 * soft)
    c = mix(c, "#a98a5c", ease(.60, .85, old) * .45)
    ring = ease(.03, .0, np.abs(old - .63))
    c = mix(c, "#8f6f46", ring * .18)
    seam = np.minimum(np.abs(s.x - .5), np.abs(s.x - 1.5))
    line = ease(.020, .012, seam)
    stitch = ease(.004, .002, np.abs(seam - .012)) * (np.sin(s.y * 2 * np.pi * 40) > 0)
    c = mix(c, "#8b7450", line * .15 + stitch * .5)
    return c, (soft - .5) * .020 + weave * .0006 + line * .003 + (fine - .5) * .0006, .9


def haystack(s):
    """Loose hay from close by: thousands of stalks, the lower ones in the shade of the upper ones."""
    side, over, r = len(s.x), 2, random.Random(11)
    top = side * over
    colour, height = Image.new("RGB", (top, top), "#6e5127"), Image.new("L", (top, top), 0)
    c, h = ImageDraw.Draw(colour), ImageDraw.Draw(height)
    tones = [(214, 176, 98), (196, 154, 78), (226, 194, 122), (178, 134, 62), (204, 170, 104), (166, 142, 78)]
    for i in range(9000):
        up = i / 9000
        a, long = r.gauss(0, .75) + (math.pi / 2 if r.random() < .25 else 0), top * r.uniform(.05, .16)
        x, y, thick = r.uniform(0, top), r.uniform(0, top), r.choice((5, 6, 7, 9))
        dx, dy, shade = math.cos(a) * long / 2, math.sin(a) * long / 2, .50 + .52 * up
        tone = tuple(int(min(255, v * shade * r.uniform(.92, 1.06))) for v in r.choice(tones))
        for ox in (-top, 0, top):                                       # What sticks out on one side comes in on the other.
            for oy in (-top, 0, top):
                line = (x + ox - dx, y + oy - dy, x + ox + dx, y + oy + dy)
                if max(line[0], line[2]) < 0 or min(line[0], line[2]) > top or max(line[1], line[3]) < 0 or min(line[1], line[3]) > top:
                    continue
                c.line(line, fill=tone, width=thick), h.line(line, fill=int(40 + 200 * up), width=thick)
    small = lambda im: np.asarray(im.resize((side, side), Image.BOX), "f4") / 255
    return small(colour) ** 2.2, small(height) * .012, .92


# ---------------------------------------------------------------- signs

SIDE = 4096
INK, CREAM, RED, GOLD, GREEN, BLUE = "#2b1d16", "#f1e2bd", "#a5291f", "#e0a53a", "#1f5a45", "#254e80"
BOARDS = [  # name, words, width and height in dots, ground, letters, their edge
    ("saloon", "SALOON", 1500, 400, "#8e2219", "#f3c34e", "#3a0f0a"), ("hotel", "HOTEL", 1500, 400, "#1f4f63", "#f4e3b4", "#0f2730"), ("bank", "BANK", 1500, 400, "#efe0ba", "#1f4a38", "#d9a441"),
    ("sheriff", "SHERIFF", 1300, 330, "#3a2a20", "#f0dfb4", "#1a120d"), ("barber", "BARBER", 1300, 330, "#f1e6cb", "#a5291f", "#254e80"), ("undertaker", "UNDERTAKER", 1500, 330, "#26231f", "#e6dcc3", "#000000"),
    ("groceries", "GROCERIES", 1500, 330, "#2c5c3c", "#f3dc9c", "#12301d"), ("general", "GENERAL STORE", 1800, 330, "#c7852e", "#33190e", "#f0c46c"), ("assay", "ASSAY OFFICE", 1500, 300, "#d9b26a", "#4a2413", "#f3dfae"),
    ("livery", "LIVERY STABLE", 1500, 300, "#6a4a32", "#f1d9a2", "#2c1a10"), ("gulch", "REDROCK GULCH", 1800, 300, "#7c5636", "#f4e2b8", "#2c1a10"), ("mine", "DANGER  OLD MINE", 1300, 260, "#cbb58c", "#8e2219", "#cbb58c"),
    ("rooms", "ROOMS  50¢", 700, 240, "#f0e2bf", "#2b1d16", "#f0e2bf"), ("baths", "HOT BATHS", 700, 240, "#254e80", "#f6ecd0", "#122a48"), ("nocredit", "NO CREDIT", 700, 240, "#2b1d16", "#f0dfb4", "#2b1d16")]
WANTED = [("boot", "THE LEFT BOOT", "$500"), ("cactus", "PRICKLY PETE", "$750"), ("teapot", "THE BLUE KETTLE", "$300"), ("hat", "NOBODY  (A HAT)", "$1000"), ("barrel", "ROLLIN' ROSA", "$900")]


def place(name):
    """Left, top, right and bottom of a sign, as parts of the sheet from its top left corner."""
    x, y, w, h = _places[name]
    return x / SIDE, y / SIDE, (x + w) / SIDE, (y + h) / SIDE


def _lay():
    out, x, y, row = {}, 12, 12, 0
    for name, w, h in sorted([(b[0], b[2], b[3]) for b in BOARDS] + [("wanted " + w[0], 560, 760) for w in WANTED] + [("swing", 560, 760)], key=lambda i: -i[2]):
        if x + w + 12 > SIDE:
            x, y, row = 12, y + row + 24, 0
        out[name] = (x, y, w, h)
        x, row = x + w + 24, max(row, h)
    assert y + row < SIDE
    return out


_places = _lay()


def words(d, box, text, fill, edge=None, wide=8):
    """As large as the box allows, in its middle."""
    x0, y0, x1, y1 = box
    size = 20
    fits = lambda q: (lambda b: b[2] - b[0] < x1 - x0 and b[3] - b[1] < y1 - y0)(ImageFont.truetype(FONT, q).getbbox(text, stroke_width=wide if edge else 0))
    while fits(size + 4):
        size += 4
    d.text(((x0 + x1) / 2, (y0 + y1) / 2), text, font=ImageFont.truetype(FONT, size), fill=fill, anchor="mm", stroke_width=wide if edge else 0, stroke_fill=edge)


def board(d, w, h, ground, ink, edge, text):
    d.rectangle((0, 0, w, h), fill=ground)
    for i, c in ((14, ink), (24, ground), (30, ink)):
        d.rounded_rectangle((i, i, w - i, h - i), 26, fill=c)
    d.rounded_rectangle((36, 36, w - 36, h - 36), 22, fill=ground)
    for x in (70, w - 70):                                              # A star on either side.
        if w > 1000 and len(text) < 12:
            star(d, x + (40 if x < w / 2 else -40), h / 2, h * .13, ink)
    side = 190 if w > 1000 and len(text) < 12 else 60
    words(d, (side, 52, w - side, h - 52), text, ink, edge)


def star(d, x, y, r, c):
    d.polygon([(x + math.sin(math.pi * i / 5) * r * (1 if i % 2 == 0 else .42), y - math.cos(math.pi * i / 5) * r * (1 if i % 2 == 0 else .42)) for i in range(10)], fill=c)


def wanted(d, w, h, what, who, price):
    d.rectangle((0, 0, w, h), fill="#dcc08a")
    d.rectangle((16, 16, w - 16, h - 16), outline=INK, width=5)
    words(d, (40, 30, w - 40, 160), "WANTED", INK)
    d.rectangle((80, 180, w - 80, 520), fill="#c9a86d", outline=INK, width=6)
    x, y, k = w / 2, 350, INK
    if what == "boot":
        d.polygon([(x - 80, y - 130), (x + 10, y - 140), (x + 16, y + 30), (x + 120, y + 70), (x + 130, y + 110), (x - 90, y + 115), (x - 70, y + 20)], fill=k)
        d.rectangle((x - 90, y + 112, x - 40, y + 140), fill=k)
    elif what == "cactus":
        for a, b, c, e in ((-32, -130, 32, 130), (-110, -40, -70, 50), (70, -80, 110, 20)):
            d.rounded_rectangle((x + a, y + b, x + c, y + e), 26, fill=k)
        d.rounded_rectangle((x - 110, y + 14, x, y + 54), 18, fill=k), d.rounded_rectangle((x, y - 16, x + 110, y + 24), 18, fill=k)
        d.polygon([(x - 80, y + 90), (x + 80, y + 90), (x + 56, y + 150), (x - 56, y + 150)], fill=k)
    elif what == "teapot":
        d.ellipse((x - 90, y - 70, x + 90, y + 110), fill=k), d.ellipse((x - 20, y - 110, x + 20, y - 70), fill=k)
        d.polygon([(x + 70, y + 60), (x + 150, y - 60), (x + 120, y - 70), (x + 60, y)], fill=k), d.arc((x - 160, y - 40, x - 50, y + 80), 60, 300, fill=k, width=22)
    elif what == "hat":
        d.ellipse((x - 170, y + 30, x + 170, y + 90), fill=k)
        d.polygon([(x - 84, y + 60), (x - 70, y - 90), (x - 20, y - 70), (x + 20, y - 70), (x + 70, y - 90), (x + 84, y + 60)], fill=k), d.rectangle((x - 82, y + 20, x + 82, y + 36), fill="#c9a86d")
    else:
        d.polygon([(x - 70, y - 130), (x + 70, y - 130), (x + 105, y), (x + 70, y + 130), (x - 70, y + 130), (x - 105, y)], fill=k)
        for q in (-80, 76):
            d.rectangle((x - 100, y + q, x + 100, y + q + 14), fill="#c9a86d")
    for e in (-34, 34):                                                 # Two eyes give each of them away.
        yy = y + (0 if what != "boot" else -70) + (-20 if what == "hat" else 0)
        xx = x + e * (1 if what not in ("boot", "cactus") else .5) - (30 if what == "boot" else 0)
        d.ellipse((xx - 17, yy - 17, xx + 17, yy + 17), fill="#f4e8cb"), d.ellipse((xx - 3, yy - 6, xx + 11, yy + 8), fill=k)
    words(d, (40, 536, w - 40, 600), who, INK)
    words(d, (90, 610, w - 90, 720), price, "#8e2219")


def signs(out):
    sheet = Image.new("RGB", (SIDE, SIDE), "#8a6a48")

    def put(name, fn, *a):
        x, y, w, h = _places[name]
        im = Image.new("RGB", (w, h))
        fn(ImageDraw.Draw(im), w, h, *a)
        sheet.paste(im.resize((w + 12, h + 12)), (x - 6, y - 6))
        sheet.paste(im, (x, y))
    for name, text, _, _, ground, ink, edge in BOARDS:
        put(name, board, ground, ink, edge, text)
    for w in WANTED:
        put("wanted " + w[0], wanted, *w)

    def notice(d, w, h):
        d.rectangle((0, 0, w, h), fill="#ead9ae"), d.rectangle((16, 16, w - 16, h - 16), outline="#8e2219", width=6)
        for i, (t, c) in enumerate((("TONIGHT", INK), ("GRAND", "#8e2219"), ("HIDE AND SEEK", INK), ("AT SUNDOWN", INK), ("BRING A HAT", "#254e80"))):
            words(d, (44, 40 + i * 138, w - 44, 160 + i * 138), t, c)
    put("swing", notice)
    s = Sheet("signs", 8, 2048)
    old, fine = s.noise(.5, 1.3, (.4, 1)), s.noise(.05, .8, (.05, 1))
    worn = ease(.60, .68, old * .7 + fine * .32)
    up = lambda m: np.asarray(Image.fromarray(m.astype("f4")).resize((SIDE, SIDE), Image.BICUBIC))[..., None]
    a = np.asarray(sheet, "f4") / 255
    a = a * (1 + (up(fine) - .5) * .16)
    a = a + (np.array([.56, .44, .32]) * (1 + (up(fine) - .5) * .5) - a) * up(worn) * .62
    s.save(out, "signs", np.zeros((2048, 2048, 3)), (fine - .5) * .004 - worn * .003, .55 + .3 * worn)
    Image.fromarray((np.clip(a, 0, 1) * 255).astype("u1")).save(f"{out}/signs-colour.webp", quality=80, method=5)


SHEETS = dict(clapboard=(4, clapboard), barnwood=(4, barnwood), dirt=(8, dirt), redrock=(8, redrock), canvas=(2, canvas, 1024), haystack=(1.5, haystack, 768))


def make(name, out):
    if name == "signs":
        return signs(out)
    metres, draw, *dots = SHEETS[name]
    s = Sheet(name, metres, *dots)
    s.save(out, name, *draw(s))
    if name in ("dirt", "redrock", "haystack"):  # Grains or stalks all over: twice the size of other sheets, for nothing anybody would see.
        bumps = f"{out}/{name}-normal.webp"
        Image.open(bumps).save(bumps, quality=76, method=5)


if __name__ == "__main__":
    for sheet in sys.argv[2:] or [*SHEETS, "signs"]:
        make(sheet, sys.argv[1])
