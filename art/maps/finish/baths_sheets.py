"""Surfaces that only the Rivals' Baths have: python art/maps/finish/baths_sheets.py OUT [sheet ...]

Glazed bricks, pool tiles and the tiled deck, worked out as pictures in a minute, like those of `kitchen_sheets.py`.
`glaze` and `pooltile` are drawn white, so that one sheet serves both clubs. They follow what the swimming baths of about
1905 were really lined with: white and coloured glazed brick in running bond, small square tiles below the water, and
encaustic tiles underfoot. `bathprints` holds the tiled pictures, the friezes, the enamel signs and the posters, all
drawn here. Its letters are Federo by Cyreal, under the Open Font License (art/maps/fonts).
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from kitchen_sheets import Sheet, ease, mix

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "fonts", "Federo.ttf")


def laid(s, wide, high, shift=.5, wobble=.0012):
    """Tiles in rows: how far each dot is from the nearest edge of its tile, in metres, where on the tile it is (-1 to 1), and two numbers for each tile."""
    x = s.x + (s.noise(.7, 1.6) - .5) * wobble * 2
    y = s.y + (s.noise(.7, 1.6) - .5) * wobble * 2
    rows, cols = round(s.m / high), round(s.m / wide)
    row = np.floor(y / high).astype(int) % rows
    across = x / wide + shift * (row % 2)
    col = np.floor(across).astype(int) % cols
    u, v = across % 1, y / high % 1
    edge = np.minimum(np.minimum(u, 1 - u) * wide, np.minimum(v, 1 - v) * high)
    a, b = s.r.random((2, rows, cols)).astype("f4")
    return edge, u * 2 - 1, v * 2 - 1, a[row, col], b[row, col], row, col


def glazed(s, edge, u, v, one, two, joint, round_):
    """What all glazed tiles share: a joint, a pillowed edge, a slight lean of each tile, crazing and chips."""
    gap = ease(joint, joint * .45, edge)
    rim = ease(round_, joint, edge)
    f1, f2, _ = s.cells(5200)
    craze = ease(.0024, .0005, f2 - f1) * ease(.56, .72, s.noise(.9, 1.4))
    chip = ease(.035, .015, s.cells(420)[0] + edge * 2.2 + (s.noise(.03, .6) - .5) * .02) * (1 - gap)
    high = -rim ** 2 * .0022 - gap * .0030 + ((one - .5) * u + (two - .5) * v) * .0011 + (s.noise(.06, 2.2) - .5) * .0006 - chip * .0012
    return gap, rim, craze, chip, high


def glaze(s):
    """Glazed brick, white, to be tinted. The glaze is thin along the edges and thick in the middle, so the colour is not even."""
    edge, u, v, one, two, *_ = laid(s, 4 / 18, 4 / 54)
    gap, rim, craze, chip, high = glazed(s, edge, u, v, one, two, .0032, .011)
    pool = s.noise(.05, 1.6)
    c = mix("#c3beb1", "#f8f5ec", .24 + .50 * one + .30 * pool)
    c = mix(c, "#fffef8", rim * .45)
    c = mix(c, "#a89a80", craze * .30)
    c = mix(c, "#b59a78", chip * .85)
    run = ease(.60, .80, s.noise(.9, 1.3, (.16, 1)))                     # Where water has run down for a century.
    c = mix(c, "#a99c84", run * .22)
    c = mix(c, "#8b8474", gap * .92)
    return c, high, .13 + .06 * pool + .55 * np.maximum(gap, chip) + .12 * run, 0.0, 1 - .55 * gap


def pooltile(s):
    """Small square tiles for below the water, white, to be tinted. Pale joints, and here and there a tile that was replaced."""
    edge, u, v, one, two, *_ = laid(s, .16, .16, 0, .0007)
    gap, rim, craze, chip, high = glazed(s, edge, u, v, one, two, .0028, .008)
    c = mix("#d3dbd8", "#f2f6f3", .15 + .6 * one + .25 * s.noise(.8))
    c = mix(c, "#b9c8c5", (two > .97) * .45)
    c = mix(c, "#ffffff", rim * .3)
    c = mix(c, "#bcae92", chip * .7)
    c = mix(c, "#7f9390", gap * .85)
    c = mix(c, "#9a9c8c", gap * ease(.45, .75, s.noise(1.0, 1.4)) * .7)
    return c, high * .8, .16 + .05 * s.noise(.2) + .45 * np.maximum(gap, chip), 0.0, 1 - .35 * gap


def stonework(s):
    """Pale artificial stone for copings and treads: fine chips of marble in cement, rubbed smooth by bare feet."""
    a1, a2, one = s.cells(9000)
    chip = ease(.0035, .0055, a2 - a1) * (one > .35)
    grit, soft = s.noise(.012, .5), s.noise(.7, 1.6)
    c = mix("#c9bfa9", "#ded6c3", .5 * soft + .5 * grit)
    kinds = np.select([one > .92, one > .80, one > .62], [2, 1, 0], 3)
    for i, tone in enumerate(("#f1ebdd", "#a79f92", "#8c6a56", "#d6ccb8")):
        c = mix(c, tone, chip * (kinds == i) * .8)
    c = mix(c, "#8f8571", ease(.62, .82, s.noise(1.1, 1.4)) * .30)
    return c, (soft - .5) * .002 + (grit - .5) * .0004, .42 + .12 * (grit - .5) + .12 * ease(.5, .8, soft), 0.0


def clubpaper(s):
    """Wallpaper of overlapping scales, printed in two tones of one colour. Pale, to be tinted."""
    wide, high = .20, .10
    rows, cols = round(s.m / high), round(s.m / wide)
    ring, tone = np.full(s.x.shape, 9., "f4"), np.zeros(s.x.shape, "f4")
    table = s.r.random((rows, cols)).astype("f4")
    first = np.floor(s.y / high).astype(int)
    for back in (-1, 0, 1):                                             # A scale lies over the ones above it.
        row = first + back
        off = (row % 2) * .5
        col = np.floor(s.x / wide - off + .5).astype(int)
        d = np.hypot(s.x - (col + off) * wide, s.y - row * high)
        mine = (d < wide * .5) & (s.y >= row * high - 1e-6)
        ring, tone = np.where(mine, d / (wide * .5), ring), np.where(mine, table[row % rows, col % cols], tone)
    ring = np.minimum(ring, 1)
    line = np.maximum.reduce([ease(.07, .03, np.abs(ring - r)) for r in (.94, .66, .36)])
    fibre, old = s.noise(.01, .5), s.noise(.9, 1.5)
    c = mix("#d6d0c1", "#ebe6da", .35 + .3 * tone + .25 * fibre)
    c = mix(c, "#b9ad93", line * .75)
    c = mix(c, "#fbf5e4", ease(.16, .10, ring) * .8)
    c = c * (1 - .14 * ease(.55, .8, old))[..., None]
    return c, line * .0004 + (fibre - .5) * .0003, .70 - .22 * line, 0.0


def deck(dark, light, dot):
    def draw(s):
        """Encaustic floor tiles, laid cornerwise in two colours, with a small tile at every crossing. Matt, and worn along the middle."""
        turn = (s.x + s.y) / np.float32(1), (s.x - s.y)
        side = .25                                                      # Along X and Y from one crossing to the next, twice.
        a, b = turn[0] / side, turn[1] / side
        i, j = np.floor(a).astype(int), np.floor(b).astype(int)
        u, v = a % 1, b % 1
        edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) * side / np.sqrt(2)
        n = round(s.m / side)
        # The pattern comes back after s.m along X and along Y, which is (n, n) and (n, -n) in i and j.
        ii, jj = (i + j) // 2 % n, (i - j) // 2 % n
        half = (i + j) % 2
        table = s.r.random((2, n, n, 2)).astype("f4")
        one, two = table[0][ii, jj, half], table[1][ii, jj, half]
        cu, cv = np.minimum(u, 1 - u), np.minimum(v, 1 - v)
        small = (cu + cv) * side / np.sqrt(2)                           # From the crossing: a small tile that stands square to the walls.
        inset = ease(.0418, .0402, small)
        gap = np.maximum(ease(.0022, .0010, edge) * (1 - inset), ease(.0024, .0012, np.abs(small - .041) / np.sqrt(2)))
        grit, soft = s.noise(.018, .5), s.noise(.9, 1.5)
        field = np.where((half == 0)[..., None], mix(dark[0], dark[1], one * .7 + grit * .3), mix(light[0], light[1], one * .7 + grit * .3))
        c = field + (mix(dot, dot, one) - field) * inset[..., None]
        c = c * (1 + (soft - .5) * .22 + (two - .5) * .10)[..., None]
        crack = ease(.0020, .0006, np.abs(s.noise(.5, 1.2) - .5) * .12) * (two > .90) * (1 - inset)
        c = mix(c, "#3a352e", crack * .7)
        c = mix(c, "#6f675a", gap * .85)
        wet = ease(.60, .74, s.noise(1.6, 1.5))                          # Damp patches, darker and shining.
        c = c * (1 - .28 * wet)[..., None]
        high = -gap * .0016 - crack * .001 + ((one - .5) * (u - .5) + (two - .5) * (v - .5)) * .0016 + (grit - .5) * .0004 * (1 - wet)
        return c, high, .46 + .16 * (grit - .5) + .2 * gap - .30 * wet, 0.0, 1 - .4 * gap
    return draw


# ---------------------------------------------------------------- pictures and words

SIDE = 4096
NAVY, SKY, CREAM, GOLD, OXBLOOD, CORAL, INK, REED, SEA = "#16304e", "#6fa3bd", "#efe6cf", "#c8952f", "#6f1d17", "#c9452f", "#20262c", "#4c7050", "#2f7d8a"
SIGNS = [  # name, words, width and height in dots, ground, letters
    ("herons", "THE BLUE HERONS", 1900, 300, NAVY, CREAM), ("lobsters", "THE RED LOBSTERS", 1900, 300, OXBLOOD, CREAM), ("baths", "RIVALS' BATHS", 1900, 380, CREAM, NAVY),
    ("tickets", "TICKETS", 900, 220, CREAM, OXBLOOD), ("sauna", "SAUNA", 700, 220, OXBLOOD, CREAM), ("showers blue", "SHOWERS", 800, 220, NAVY, CREAM), ("showers red", "SHOWERS", 800, 220, OXBLOOD, CREAM),
    ("boats", "BOATS", 700, 220, NAVY, CREAM), ("warm", "THE WARM POOL", 1300, 220, CREAM, SEA), ("deep", "DEEP  9 FT", 900, 200, CREAM, NAVY), ("shallow", "SHALLOW  4 FT", 1000, 200, CREAM, OXBLOOD), ("no diving", "NO DIVING", 900, 200, CREAM, CORAL),
    ("no running", "NO RUNNING", 900, 200, CREAM, CORAL), ("apples", "TOFFEE APPLES", 1200, 240, CREAM, OXBLOOD), ("records", "RECORDS", 800, 220, CREAM, OXBLOOD), ("boilers", "BOILERS  KEEP OUT", 1200, 200, CREAM, CORAL), ("laundry", "LAUNDRY", 800, 200, CREAM, NAVY)]
PANELS = [("heron", 760, 1240), ("lobster", 760, 1240), ("race", 620, 860), ("lessons", 620, 860), ("ball", 620, 860), ("rules", 620, 860), ("scores", 900, 900), ("frieze blue", 1980, 190), ("frieze red", 1980, 190), ("lane", 600, 600)]


def place(name):
    """Left, top, right and bottom of a picture, as parts of the sheet from its top left corner."""
    x, y, w, h = _places[name]
    return x / SIDE, y / SIDE, (x + w) / SIDE, (y + h) / SIDE


def _lay():
    out, x, y, row = {}, 12, 12, 0
    for name, w, h in sorted([(b[0], b[2], b[3]) for b in SIGNS] + PANELS, key=lambda i: (-i[2], -i[1])):
        if x + w + 12 > SIDE:
            x, y, row = 12, y + row + 24, 0
        out[name] = (x, y, w, h)
        x, row = x + w + 24, max(row, h)
    assert y + row < SIDE, y + row
    return out


_places = _lay()


def words(d, box, text, fill, spread=0):
    """As large as the box allows, in its middle."""
    x0, y0, x1, y1 = box
    size = 16
    fits = lambda q: (lambda b: b[2] - b[0] < x1 - x0 and b[3] - b[1] < y1 - y0)(ImageFont.truetype(FONT, q).getbbox(text))
    while fits(size + 4):
        size += 4
    f = ImageFont.truetype(FONT, size)
    b = f.getbbox(text)
    d.text(((x0 + x1) / 2 - (b[0] + b[2]) / 2, (y0 + y1) / 2 - (b[1] + b[3]) / 2), text, font=f, fill=fill)


def sign(d, w, h, text, ground, ink):
    """Enamel on iron: two thin lines round the words, with hollow corners."""
    d.rectangle((0, 0, w, h), fill=ground)
    for i, wide in ((14, 9), (32, 3)):
        r = 34 - i * .4
        d.rectangle((i, i, w - i, h - i), outline=ink, width=wide)
        for x, y in ((i, i), (w - i, i), (i, h - i), (w - i, h - i)):
            d.ellipse((x - r, y - r, x + r, y + r), fill=ground, outline=ink, width=wide)
    d.rectangle((0, 0, 13, h), fill=ground), d.rectangle((w - 13, 0, w, h), fill=ground), d.rectangle((0, 0, w, 13), fill=ground), d.rectangle((0, h - 13, w, h), fill=ground)
    words(d, (90, 52, w - 90, h - 52), text, ink)


def curve(*p, n=40):
    """A smooth line through points."""
    p = np.asarray(p, "f8")
    q = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, n)[:, None]
        a, b, c, e = q[i - 1:i + 3]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t ** 2 + (3 * b - a - 3 * c + e) * t ** 3))
    return np.concatenate(out)


def stroke(d, line, wide, fill, taper=lambda t: 1):
    for i, (x, y) in enumerate(line):
        r = wide / 2 * taper(i / max(1, len(line) - 1))
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def waves(d, x0, x1, y, high, rows, colours):
    for i in range(rows):
        x = np.linspace(x0, x1, 200)
        top = y + i * high + np.sin((x - x0) / (x1 - x0) * math.tau * 3 + i * 1.6) * high * .28
        d.polygon([*zip(x, top), (x1, y + rows * high + high), (x0, y + rows * high + high)], fill=colours[i % len(colours)])
        d.line([*zip(x, top)], fill=CREAM, width=7)


def tiled(d, w, h, ground, edge):
    """The frame that both tiled pictures have, and an arch over the scene."""
    d.rectangle((0, 0, w, h), fill=edge)
    d.rectangle((40, 40, w - 40, h - 40), fill=GOLD), d.rectangle((52, 52, w - 52, h - 52), fill=CREAM)
    d.pieslice((76, 76, w - 76, w - 76), 180, 360, fill=ground), d.rectangle((76, w / 2, w - 76, h - 76), fill=ground)


def joints(d, w, h, step=124):
    for x in np.arange(step, w - 4, step):
        d.line((x, 0, x, h), fill="#8c8674", width=4)
    for y in np.arange(step, h - 4, step):
        d.line((0, y, w, y), fill="#8c8674", width=4)


def heron(d, w, h):
    tiled(d, w, h, "#bcd3d2", NAVY)
    d.ellipse((430, 180, 620, 370), fill="#f3dc9c")
    for x, top, lean in ((130, 430, -20), (175, 330, 12), (215, 520, 24), (590, 560, -16), (632, 440, 14), (560, 700, 20)):  # Reeds.
        stroke(d, curve((x, 1010), (x + lean * .4, (1010 + top) / 2), (x + lean, top)), 15, REED)
        d.ellipse((x + lean - 15, top - 80, x + lean + 15, top + 20), fill="#6b4526")
    for x in (372, 432):                                               # Legs, one of them bent.
        stroke(d, curve((x, 760), (x + (4 if x < 400 else 40), 880), (x + (0 if x < 400 else -6), 1010)), 14, GOLD)
    d.polygon([tuple(p) for p in np.concatenate([curve((250, 700), (330, 590), (450, 560), (520, 620)), curve((520, 620), (500, 740), (390, 800), (250, 700))])], fill="#3f6f93")
    d.polygon([tuple(p) for p in np.concatenate([curve((210, 760), (330, 650), (470, 620)), curve((470, 620), (440, 720), (330, 780), (210, 760))])], fill=NAVY)
    stroke(d, curve((495, 610), (560, 520), (470, 430), (420, 350), (470, 280)), 58, "#dfe9e6", lambda t: 1.15 - .45 * t)
    d.ellipse((430, 235, 520, 315), fill="#dfe9e6")
    d.polygon([(505, 255), (690, 292), (508, 296)], fill=GOLD)
    d.polygon([(500, 244), (400, 214), (318, 236), (410, 246), (450, 268)], fill=NAVY)
    d.ellipse((474, 256, 494, 276), fill=INK)
    waves(d, 76, w - 76, 985, 52, 3, (SEA, "#4c93a4", NAVY))
    d.rectangle((0, h - 76, w, h), fill=NAVY), d.rectangle((40, h - 52, w - 40, h - 40), fill=GOLD)
    d.rectangle((0, 1100, 76, h), fill=NAVY), d.rectangle((w - 76, 1100, w, h), fill=NAVY)
    joints(d, w, h)


def lobster(d, w, h):
    tiled(d, w, h, "#e9cf9d", OXBLOOD)
    waves(d, 76, w - 76, 300, 190, 4, ("#7fb0ae", "#5b9a9c", SEA, "#25606c"))
    x = w / 2
    for s in (-1, 1):
        for i, y in enumerate((560, 620, 680, 740)):                    # Legs.
            stroke(d, curve((x + s * 60, y), (x + s * (170 + i * 6), y + 10 + i * 18), (x + s * (220 - i * 8), y + 80 + i * 22)), 17, OXBLOOD, lambda t: 1.1 - .6 * t)
        stroke(d, curve((x + s * 50, 520), (x + s * 150, 470), (x + s * 190, 390)), 42, CORAL)
        d.polygon([tuple(p) for p in np.concatenate([curve((x + s * 170, 410), (x + s * 110, 300), (x + s * 165, 190), (x + s * 190, 270)), curve((x + s * 190, 270), (x + s * 250, 190), (x + s * 268, 320), (x + s * 205, 420))])], fill=CORAL)
        stroke(d, curve((x + s * 26, 440), (x + s * 60, 300), (x + s * 20, 180), (x + s * 40, 120)), 9, OXBLOOD, lambda t: 1.2 - .8 * t)
        d.ellipse((x + s * 42 - 14, 432, x + s * 42 + 14, 460), fill=INK)
    d.polygon([tuple(p) for p in np.concatenate([curve((x, 420), (x + 92, 500), (x + 78, 700), (x, 740)), curve((x, 740), (x - 78, 700), (x - 92, 500), (x, 420))])], fill=CORAL)
    for i in range(6):                                                 # The tail, ring by ring.
        b, y = 80 - i * 7, 725 + i * 48
        d.rounded_rectangle((x - b, y, x + b, y + 56), 26, fill=CORAL if i % 2 else "#b23a28", outline=OXBLOOD, width=6)
    for a in (-58, -30, 0, 30, 58):
        c, e = math.sin(math.radians(a)), math.cos(math.radians(a))
        d.ellipse((x + c * 95 - 38, 1040 + e * 55 - 38, x + c * 95 + 38, 1040 + e * 55 + 44), fill=CORAL, outline=OXBLOOD, width=6)
    stroke(d, curve((x, 440), (x, 720)), 7, OXBLOOD)
    d.rectangle((0, h - 76, w, h), fill=OXBLOOD), d.rectangle((40, h - 52, w - 40, h - 40), fill=GOLD)
    d.rectangle((0, 1000, 76, h), fill=OXBLOOD), d.rectangle((w - 76, 1000, w, h), fill=OXBLOOD)
    joints(d, w, h)


def poster(d, w, h, ground, ink, lines, draw=None):
    d.rectangle((0, 0, w, h), fill=ground), d.rectangle((18, 18, w - 18, h - 18), outline=ink, width=5), d.rectangle((30, 30, w - 30, h - 30), outline=ink, width=2)
    for (y0, y1), text, c in lines:
        words(d, (54, y0, w - 54, y1), text, c)
    if draw:
        draw()


def swimmer(d, x, y, s, cap, skin="#e2b58c"):
    """Head and one arm above a wave."""
    stroke(d, curve((x - 10 * s, y + 30 * s), (x - 70 * s, y - 40 * s), (x - 130 * s, y + 10 * s)), 26 * s, skin)
    d.ellipse((x - 36 * s, y - 36 * s, x + 36 * s, y + 36 * s), fill=skin)
    d.pieslice((x - 40 * s, y - 42 * s, x + 40 * s, y + 38 * s), 180, 360, fill=cap)


def race(d, w, h):
    def draw():
        waves(d, 40, w - 40, 420, 62, 3, (SEA, "#4c93a4", NAVY))
        swimmer(d, 240, 416, .9, NAVY), swimmer(d, 450, 470, .9, CORAL)
    poster(d, w, h, "#f0dfb2", INK, (((56, 150), "GRAND RACE", OXBLOOD), ((165, 225), "HERONS & LOBSTERS", INK), ((670, 740), "SATURDAY AT THREE", INK), ((760, 815), "tea is served whoever wins", OXBLOOD)), draw)


def lessons(d, w, h):
    def draw():
        waves(d, 40, w - 40, 500, 50, 2, (SEA, NAVY))
        d.ellipse((210, 330, 410, 530), outline=CORAL, width=46)
        for a in (45, 135, 225, 315):
            d.arc((210, 330, 410, 530), a - 12, a + 12, fill=CREAM, width=46)
    poster(d, w, h, "#cfe0dc", NAVY, (((56, 150), "LEARN TO SWIM", NAVY), ((165, 220), "with Miss Pike", INK), ((680, 750), "TUESDAYS", NAVY), ((765, 815), "bring your own towel", INK)), draw)


def ball(d, w, h):
    def draw():
        for i, c in enumerate((CORAL, CREAM, SEA, CREAM, GOLD, CREAM)):
            d.pieslice((180, 280, 440, 540), i * 60, i * 60 + 60, fill=c, outline=INK, width=4)
    poster(d, w, h, "#7b2a22", CREAM, (((56, 150), "WATER POLO", CREAM), ((165, 225), "TONIGHT", GOLD), ((600, 670), "nobody has ever", CREAM), ((680, 750), "found the ball", CREAM), ((770, 815), "admission one penny", GOLD)), draw)


def rules(d, w, h):
    lines = ["No running.", "No bombing from the slide.", "No hiding in the towels.", "No boats in the warm pool.", "Lobsters use the east door.", "Herons use the west door.", "Whoever shouts goes home."]
    poster(d, w, h, CREAM, INK, [((50, 130), "RULES OF THE BATHS", OXBLOOD)] + [((165 + i * 92, 215 + i * 92), t, INK) for i, t in enumerate(lines)])


def scores(d, w, h):
    d.rectangle((0, 0, w, h), fill="#22332c"), d.rectangle((14, 14, w - 14, h - 14), outline=GOLD, width=8)
    words(d, (60, 40, w - 60, 130), "THIS SEASON", CREAM)
    for x, t, c in ((250, "HERONS", SKY), (650, "LOBSTERS", "#e08a72")):
        words(d, (x - 170, 170, x + 170, 240), t, c)
    r = np.random.default_rng(3)
    for x in (250, 650):                                               # Matches won, in chalk, five to a bundle.
        for i in range(17):
            u, v = i % 5, i // 5
            if u < 4:
                d.line((x - 120 + u * 46 + r.uniform(-4, 4), 300 + v * 135, x - 122 + u * 46 + r.uniform(-4, 4), 400 + v * 135), fill="#e9e6da", width=9)
            else:
                d.line((x - 150, 390 + v * 135, x + 60, 312 + v * 135), fill="#e9e6da", width=9)
    d.line((w / 2, 170, w / 2, h - 60), fill="#e9e6da", width=5)


def frieze(d, w, h, ground, ink):
    """Rolling waves, six to a metre and a half, for the band along the walls."""
    d.rectangle((0, 0, w, h), fill=ground), d.rectangle((0, 0, w, 16), fill=GOLD), d.rectangle((0, h - 16, w, h), fill=GOLD)
    step = w / 12
    for i in range(-1, 13):
        x, y = i * step, h - 34
        t = np.linspace(0, 1, 60)
        body = curve((x, y), (x + step * .30, y - 50), (x + step * .52, y - 112), (x + step * .86, y - 104), (x + step * .92, y - 62), (x + step * .72, y - 52))
        stroke(d, body, 20, ink, lambda t: 1.15 - .55 * t)
    d.rectangle((0, h - 38, w, h - 28), fill=ink)
    for i in range(25):
        d.line((i * w / 24, 0, i * w / 24, h), fill="#8c8674", width=3)


def lane(d, w, h):
    """A mosaic medallion for the floor of the warm pool: half a heron's sky, half a lobster's sea."""
    d.rectangle((0, 0, w, h), fill="#dfe6e0")
    d.ellipse((20, 20, w - 20, h - 20), fill=GOLD)
    d.pieslice((40, 40, w - 40, h - 40), 90, 270, fill=NAVY), d.pieslice((40, 40, w - 40, h - 40), 270, 450, fill=OXBLOOD)
    for i in range(16):
        a = math.tau * i / 16
        r0, r1 = 90, 230 if i % 2 == 0 else 160
        d.polygon([(w / 2 + math.cos(a) * r1, h / 2 + math.sin(a) * r1), (w / 2 + math.cos(a + .17) * r0, h / 2 + math.sin(a + .17) * r0), (w / 2 + math.cos(a - .17) * r0, h / 2 + math.sin(a - .17) * r0)], fill=CREAM)
    d.ellipse((w / 2 - 80, h / 2 - 80, w / 2 + 80, h / 2 + 80), fill=GOLD)
    for v in np.arange(0, w, 20):
        d.line((v, 0, v, h), fill="#b9b7a8", width=2), d.line((0, v, w, v), fill="#b9b7a8", width=2)


def bathprints(out):
    sheet = Image.new("RGB", (SIDE, SIDE), "#cfc7b2")

    def put(name, fn, *a):
        x, y, w, h = _places[name]
        im = Image.new("RGB", (w, h))
        fn(ImageDraw.Draw(im), w, h, *a)
        sheet.paste(im.resize((w + 12, h + 12)), (x - 6, y - 6))
        sheet.paste(im, (x, y))
    for name, text, _, _, ground, ink in SIGNS:
        put(name, sign, text, ground, ink)
    for name, fn, *a in (("heron", heron), ("lobster", lobster), ("race", race), ("lessons", lessons), ("ball", ball), ("rules", rules), ("scores", scores), ("frieze blue", frieze, NAVY, CREAM), ("frieze red", frieze, OXBLOOD, CREAM), ("lane", lane)):
        put(name, fn, *a)
    s = Sheet("bathprints", 8, 2048)
    fine = s.noise(.05, .8)
    up = lambda m: np.asarray(Image.fromarray(m.astype("f4")).resize((SIDE, SIDE), Image.BICUBIC))[..., None]
    a = np.asarray(sheet, "f4") / 255 * (1 + (up(fine) - .5) * .10)
    rough = np.full((2048, 2048), .24, "f4")
    for name in ("race", "lessons", "ball", "rules", "scores"):        # Paper and slate do not shine.
        x, y, w, h = (v // 2 for v in _places[name])
        rough[y - 3:y + h + 3, x - 3:x + w + 3] = .85
    s.save(out, "bathprints", np.zeros((2048, 2048, 3)), (s.noise(.12, 2) - .5) * .003, rough + .08 * (fine - .5))
    Image.fromarray((np.clip(a, 0, 1) * 255).astype("u1")).save(f"{out}/bathprints-colour.webp", quality=84, method=5)


SHEETS = dict(clubpaper=(2, clubpaper), stonework=(2, stonework), glaze=(4, glaze), pooltile=(4, pooltile), deckblue=(3, deck(("#16304e", "#24507a"), ("#cbbf9f", "#ddd2b6"), "#b8872f")), deckred=(3, deck(("#571713", "#86281f"), ("#cdbc98", "#dfd0ae"), "#2b3640")))


def make(name, out):
    if name == "bathprints":
        return bathprints(out)
    metres, draw = SHEETS[name]
    s = Sheet(name, metres)
    s.save(out, name, *draw(s))


if __name__ == "__main__":
    for sheet in sys.argv[2:] or [*SHEETS, "bathprints"]:
        make(sheet, sys.argv[1])
