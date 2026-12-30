"""Surfaces that only the Coral Lido has: python art/maps/finish/seaside_sheets.py OUT [sheet ...]

Painted plaster, glazed tiles that stand on end, pool mosaic, terrazzo and a herringbone floor, worked out as pictures in
a minute, like those of `kitchen_sheets.py`. They follow what the open-air pools of the 1930s were made of. All but the wood
are drawn white, so that one sheet serves the mint side, the coral side and the cream hall between them. `lidoprints`
holds every sign, poster and mosaic picture, all drawn here. Its letters are Limelight by Sorkin Type, under the Open Font
License (art/maps/fonts).
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from baths_sheets import curve, glazed, laid, stroke
from kitchen_sheets import Sheet, ease, mix

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "fonts", "Limelight.ttf")


def stucco(s):
    """Smooth plaster under many coats of paint, white, to be tinted: trowel strokes, hairlines, and a few places where an older coat shows."""
    sweep, broad, grit = s.noise(.35, 1.3, (.35, 1)), s.noise(2.2, 1.6), s.noise(.012, .5)
    c = mix("#d9d4c8", "#efebe0", .25 + .55 * sweep + .20 * (broad - .5))
    crack = ease(.0075, .0015, np.abs(s.noise(1.1, 1.25) - .5)) * ease(.60, .72, s.noise(1.6, 1.4))
    flake = ease(.735, .75, s.noise(.45, 1.15)) * ease(.55, .7, broad)
    edge = ease(.70, .735, s.noise(.45, 1.15)) * 0
    c = mix(c, "#f7f0df", flake * .75)
    c = mix(c, "#8d8676", crack * .55)
    run = ease(.62, .85, s.noise(.8, 1.3, (1, .14)))
    c = mix(c, "#b0a690", run * .16)
    high = (sweep - .5) * .0016 + (broad - .5) * .004 + (grit - .5) * .0003 - crack * .0010 - flake * .0007 + edge
    return c, high, .60 + .12 * (sweep - .5) + .10 * flake + .06 * (grit - .5), 0.0, 1 - .3 * crack


def fingertile(s):
    """Narrow glazed tiles standing on end, one exactly above the other, white, to be tinted. Each came out of the kiln a little different."""
    edge, u, v, one, two, *_ = laid(s, 4 / 72, 4 / 20, 0, .0008)
    gap, rim, craze, chip, high = glazed(s, edge, u, v, one, two, .0024, .010)
    pool = s.noise(.05, 1.6)
    c = mix("#bcbcb0", "#f7f6ee", .18 + .58 * one + .28 * pool)
    c = mix(c, "#fffffa", rim * .45)
    c = mix(c, "#a89a80", craze * .15 + chip * .6)
    c = mix(c, "#8f8b7f", gap * .80)
    return c, high, .12 + .07 * pool + .5 * np.maximum(gap, chip), 0.0, 1 - .5 * gap


def mosaic(s):
    """Small glass tiles for the pool, white, to be tinted. No two are alike, and some are far deeper in colour than the rest."""
    edge, u, v, one, two, *_ = laid(s, .05, .05, 0, .0010)
    gap = ease(.0024, .0010, edge)
    rim = ease(.007, .0024, edge)
    lost = (two > .992).astype("f4")
    c = mix("#9fb0b0", "#f2f5f0", .08 + .86 * one ** .8)
    c = mix(c, "#6f8f98", (two < .07) * .55)
    c = mix(c, "#ffffff", rim * .30)
    scale = ease(.55, .80, s.noise(1.2, 1.4))                          # Where water stood and dried.
    c = mix(c, "#e6e6da", scale * .28)
    gap = np.maximum(gap, lost)
    c = mix(c, "#b8b7a8", gap * .85)
    high = -rim ** 2 * .0009 - gap * .0016 + ((one - .5) * u + (two - .5) * v) * .0008
    return c, high, .14 + .08 * one + .40 * gap + .14 * scale, 0.0, 1 - .3 * gap


def terrazzo(s):
    """Chips of marble in tinted cement, ground flat, in squares of a metre between thin strips of brass. White, to be tinted."""
    a1, a2, one = s.cells(70000)
    big1, big2, two = s.cells(9000)
    small, large = ease(.0015, .0032, a2 - a1) * (one > .45), ease(.003, .007, big2 - big1) * (two > .66)
    grit, soft = s.noise(.012, .5), s.noise(1.3, 1.6)
    c = mix("#cfc9ba", "#e6e0d1", .55 * soft + .45 * grit)
    for chip, pick, lo, hi, tones in ((small, one, .45, 1, ("#fbf7ec", "#a69d8c", "#8e8a80", "#f3e6cc")), (large, two, .66, 1, ("#fffaf0", "#9b9284", "#e0b99a", "#c9cfc4"))):
        for i, tone in enumerate(tones):
            c = mix(c, tone, chip * (np.clip(((pick - lo) / (hi - lo) * 4).astype(int), 0, 3) == i) * .85)
    line = np.minimum(np.minimum(s.x % 1, 1 - s.x % 1), np.minimum(s.y % 1, 1 - s.y % 1))
    brass = ease(.0060, .0040, line)
    tone = s.r.random((4, 4)).astype("f4")[(s.y.astype(int)) % 4, (s.x.astype(int)) % 4]
    c = c * (.93 + .12 * tone)[..., None]
    crack = ease(.0060, .0010, np.abs(s.noise(1.0, 1.2) - .5)) * (tone > .72)
    c = mix(c, "#6f685b", crack * .6)
    c = mix(c, "#b98f45", brass)
    worn = ease(.52, .80, s.noise(1.8, 1.5))
    c = mix(c, "#a89f8b", worn * .16)
    high = (soft - .5) * .0012 + (grit - .5) * .0003 - crack * .001 + brass * .0004
    return c, high, .36 + .14 * worn + .10 * (grit - .5) - .10 * np.maximum(small, large) - .06 * brass, brass * .7


def parquet(s):
    """Oak blocks laid in herringbone, oiled, danced on for years."""
    w, n = .10, 5                                                      # A block is n times as long as it is wide.
    a, b = (s.x + s.y) / math.sqrt(2), (s.x - s.y) / math.sqrt(2)
    unit = s.m / math.sqrt(2) / round(s.m / math.sqrt(2) / w / (2 * n)) / (2 * n)
    i, j = np.floor(a / unit).astype(int), np.floor(b / unit).astype(int)
    u, v = a / unit - i, b / unit - j
    k = (i - j) % (2 * n)
    flat = k < n                                                       # Lies along a, or else along b.
    along = np.where(flat, k + u, (2 * n - 1 - k) + v)
    across = np.where(flat, v, u)
    whole = round(s.m / math.sqrt(2) / unit)
    first = np.where(flat, i - k, i), np.where(flat, j, j - (2 * n - 1 - k))
    # The pattern comes back after s.m along X or along Y, which is (whole, whole) or (whole, -whole) in i and j.
    p, q = first[0] + first[1], first[0] - first[1]
    table = s.r.random((3, 2 * whole, 2 * whole)).astype("f4")
    one, two, three = (table[t][p % (2 * whole), q % (2 * whole)] for t in range(3))
    edge = np.minimum(np.minimum(across, 1 - across), np.minimum(along, n - along)) * unit
    gap = ease(.0018, .0007, edge)
    fibre = np.where(flat, s.noise(.5, .9, (1, 1)), s.noise(.5, .9, (1, 1)))
    ring = np.sin((across * 5 + two * 40 + (fibre - .5) * 5 + np.sin(along * .9 + three * 9) * .8) * 3.1) * .5 + .5
    hair = s.noise(.010, .5)
    c = mix("#8f5f34", "#c8925a", .15 + .60 * one + .25 * ring * (.4 + .6 * three))
    c = mix(c, "#6a4325", ease(.72, .95, ring) * .28 + (hair - .5) * .25)
    worn = ease(.50, .78, s.noise(1.6, 1.5))
    c = mix(c, "#d3ab7a", worn * .20)
    c = mix(c, "#2c1c10", gap * .85)
    high = -gap * .0014 + ((one - .5) * (across - .5)) * .0012 + (ring - .5) * .00025
    return c, high, .30 + .16 * worn + .10 * (hair - .5) + .3 * gap, 0.0, 1 - .4 * gap


# ---------------------------------------------------------------- pictures and words

SIDE = 4096
CREAM, MINT, DEEP, CORAL, WINE, GOLD, INK, SEA, NIGHT, SUN, SAND = "#f6ead0", "#8fcfb6", "#1f6f66", "#ea7059", "#a53a30", "#d9a441", "#1d3238", "#3f9fae", "#17465a", "#f2bf4e", "#e8cf9f"
SIGNS = [  # name, words, width and height in dots, ground, letters
    ("showers", "SHOWERS", 1100, 230, DEEP, CREAM), ("cabins", "CABINS", 1000, 230, DEEP, CREAM), ("sun deck", "TO THE SUN DECK", 1300, 200, DEEP, CREAM), ("laundry", "LAUNDRY", 900, 200, CREAM, DEEP),
    ("lockers", "LOCKERS", 1100, 230, WINE, CREAM), ("cafe", "CAFÉ", 800, 230, WINE, CREAM), ("ice cream", "ICE CREAM", 1300, 260, CREAM, WINE), ("ballroom", "BALLROOM", 1200, 230, WINE, SUN), ("tea", "TEA TERRACE", 1200, 200, WINE, CREAM),
    ("tickets", "TICKETS", 900, 220, CREAM, WINE), ("sea open", "THE SEA IS OPEN", 1500, 230, NIGHT, CREAM), ("pumps", "PUMP ROOM", 1000, 200, CREAM, INK), ("cold", "ICE  MIND THE DOOR", 1200, 200, CREAM, NIGHT),
    ("deep", "DEEP  3 M", 900, 200, CREAM, NIGHT), ("shallow", "SHALLOW", 900, 200, CREAM, WINE), ("no diving", "NO DIVING TODAY", 1300, 200, CORAL, CREAM), ("lifeguard", "LIFEGUARD", 1000, 200, CORAL, CREAM), ("beach", "TO THE BEACH", 1200, 200, NIGHT, CREAM)]
PANELS = [("cleaning", 620, 860), ("swim", 620, 860), ("dance", 620, 860), ("dive", 620, 860), ("rules", 620, 860), ("flavours", 900, 1100), ("menu", 620, 860), ("hours", 620, 860),
          ("diver", 1100, 1500), ("fish", 1100, 1500), ("octopus", 1500, 1500), ("sunrise", 1500, 760), ("waves mint", 1980, 190), ("waves coral", 1980, 190)]
SCALE = dict(octopus=.86, diver=.72, fish=.72, sunrise=.80, flavours=.78)   # How large they are on the sheet, as parts of the size they are drawn in.


def _lay():
    out, x, y, row = {}, 12, 12, 0
    for name, w, h in sorted([(b[0], round(b[2] * .8), round(b[3] * .8)) for b in SIGNS] + [(n, round(w * SCALE.get(n, .9)), round(h * SCALE.get(n, .9))) for n, w, h in PANELS], key=lambda i: (-i[2] // 60, -i[1])):
        if x + w + 12 > SIDE:
            x, y, row = 12, y + row + 24, 0
        out[name] = (x, y, w, h)
        x, row = x + w + 24, max(row, h)
    assert y + row < SIDE, y + row
    return out


_places = _lay()
_drawn = {n: (w, h) for n, w, h in [(b[0], b[2], b[3]) for b in SIGNS] + PANELS}


def place(name):
    """Left, top, right and bottom of a picture, as parts of the sheet from its top left corner."""
    x, y, w, h = _places[name]
    return x / SIDE, y / SIDE, (x + w) / SIDE, (y + h) / SIDE


def shape(name):
    return _places[name][3] / _places[name][2]


def words(d, box, text, fill, shade=None):
    """As large as the box allows, in its middle."""
    x0, y0, x1, y1 = box
    size = 16
    fits = lambda q: (lambda b: b[2] - b[0] < x1 - x0 and b[3] - b[1] < y1 - y0)(ImageFont.truetype(FONT, q).getbbox(text))
    while fits(size + 4):
        size += 4
    f = ImageFont.truetype(FONT, size)
    b = f.getbbox(text)
    at = ((x0 + x1) / 2 - (b[0] + b[2]) / 2, (y0 + y1) / 2 - (b[1] + b[3]) / 2)
    if shade:
        d.text((at[0] + size * .05, at[1] + size * .05), text, font=f, fill=shade)
    d.text(at, text, font=f, fill=fill)


def sign(d, w, h, text, ground, ink):
    """Enamel with rounded ends and three thin lines that run round them."""
    d.rectangle((0, 0, w, h), fill=ground)
    for i, wide in ((14, 8), (30, 4), (42, 3)):
        d.rounded_rectangle((i, i, w - i, h - i), h / 2 - i, outline=ink, width=wide)
    words(d, (h * .55, 54, w - h * .55, h - 54), text, ink)


def poster(d, w, h, ground, lines, scene=None, rim=CREAM):
    d.rectangle((0, 0, w, h), fill=rim)
    d.rectangle((22, 22, w - 22, h - 22), fill=ground)
    if scene:
        scene()
        for box in ((0, 0, w, 22), (0, h - 22, w, h), (0, 0, 22, h), (w - 22, 0, w, h)):
            d.rectangle(box, fill=rim)
    for (y0, y1), text, c, *shade in lines:
        words(d, (50, y0, w - 50, y1), text, c, *shade)


def rays(d, x, y, far, colours, n=24, start=180, end=360):
    for i in range(n):
        a, b = (start + (end - start) * (i + q) / n for q in (0, 1))
        d.pieslice((x - far, y - far, x + far, y + far), a, b + .4, fill=colours[i % len(colours)])


def sea(d, w, y0, y1, colours, rows=4):
    for i in range(rows):
        x = np.linspace(0, w, 160)
        top = y0 + (y1 - y0) * i / rows + np.sin(x / w * math.tau * (2.5 + i * .5) + i * 1.9) * (y1 - y0) / rows * .22
        d.polygon([*zip(x, top), (w, y1), (0, y1)], fill=colours[i % len(colours)])


def poly(d, *lines, fill):
    d.polygon([tuple(p) for p in np.concatenate([curve(*l) for l in lines])], fill=fill)


def plunge(d, x, y, s, suit, cap, skin="#c98a5e"):
    """Somebody diving, head down, arms together: x, y are the finger tips and s is the length from there to the toes."""
    at = lambda *p: [(x + a * s, y - b * s) for a, b in p]
    stroke(d, curve(*at((0, 0), (.04, .16), (.09, .30))), .050 * s, skin, lambda t: .7 + .5 * t)
    for k in (.0, .035):
        stroke(d, curve(*at((.16 + k, .56), (.20 + k, .76), (.30 + k * 1.3, .99))), .060 * s, skin, lambda t: 1.2 - .75 * t)
    poly(d, at((.045, .28), (.06, .42), (.115, .60)), at((.115, .60), (.17, .62), (.225, .58)), at((.225, .58), (.19, .42), (.155, .27)), at((.155, .27), (.10, .25), (.045, .28)), fill=suit)
    q = at((.075, .235))[0]
    d.ellipse((q[0] - .042 * s, q[1] - .048 * s, q[0] + .042 * s, q[1] + .048 * s), fill=skin)
    d.pieslice((q[0] - .047 * s, q[1] - .053 * s, q[0] + .047 * s, q[1] + .053 * s), 0, 180, fill=cap)


def bird(d, x, y, s, c):
    for k in (-1, 1):
        stroke(d, curve((x, y), (x + k * .45 * s, y - .34 * s), (x + k * s, y - .10 * s)), .13 * s, c, lambda t: 1.2 - .9 * t)


def cleaning(d, w, h):
    def scene():
        d.rectangle((0, 330, w, h), fill=SEA)
        for x in range(0, w, 62):
            d.line((x, 330, x, h), fill="#6fbcc4", width=4)
        for y in range(330, h, 62):
            d.line((0, y, w, y), fill="#6fbcc4", width=4)
        stroke(d, curve((420, 330), (330, 520), (250, 640)), 22, GOLD)      # A broom and a bucket.
        d.polygon([(200, 610), (300, 660), (250, 740), (140, 680)], fill=WINE)
        d.polygon([(390, 560), (530, 560), (505, 720), (415, 720)], fill=CORAL)
        d.arc((395, 480, 525, 640), 180, 360, fill=INK, width=9)
    poster(d, w, h, CREAM, [((50, 150), "POOL CLOSED", WINE), ((165, 235), "for its yearly bath", INK), ((250, 315), "please swim in the sea", DEEP), ((765, 820), "back on Friday", CREAM)], scene, DEEP)


def swim(d, w, h):
    def scene():
        rays(d, w / 2, 470, 700, (SUN, "#f7d67d"))
        d.ellipse((190, 350, 430, 590), fill=CORAL)
        sea(d, w, 480, 700, (SEA, "#2f8495", NIGHT))
        d.polygon([(330, 470), (330, 260), (460, 455)], fill=CREAM), d.polygon([(318, 470), (318, 300), (230, 460)], fill=MINT)
        d.polygon([(215, 478), (480, 478), (440, 525), (255, 525)], fill=WINE)
        d.rectangle((0, 690, w, h), fill=NIGHT)
    poster(d, w, h, "#f7d67d", [((45, 170), "SWIM IN", WINE), ((180, 240), "THE REAL SEA", NIGHT), ((715, 775), "free, wet and open all day", CREAM), ((785, 825), "at the coral lido", SUN)], scene)


def dance(d, w, h):
    def scene():
        rays(d, w / 2, 640, 900, (WINE, "#8c2c26"), 20)
        d.pieslice((60, 390, w - 60, 890), 180, 360, fill=GOLD), d.pieslice((90, 420, w - 90, 860), 180, 360, fill=NIGHT)
        for x, c, k in ((255, CREAM, 1), (365, CORAL, -1)):                 # Two dancers made of three strokes each.
            d.ellipse((x - 30, 425, x + 30, 485), fill=SAND)
            stroke(d, curve((x, 490), (x + 14 * k, 560), (x, 630)), 58, c)
            stroke(d, curve((x, 505), (310, 520 if k > 0 else 535), (310 + 60 * k, 500)), 18, SAND)
        d.polygon([(330, 600), (400, 600), (450, 690), (310, 690)], fill=CORAL)
        for x in (232, 270):
            stroke(d, [(x, 620 + i) for i in range(70)], 20, INK)
        d.rectangle((0, 688, w, h), fill=NIGHT)
    poster(d, w, h, WINE, [((45, 165), "TEA DANCE", SUN), ((178, 238), "in the ballroom", CREAM), ((252, 312), "SUNDAYS AT FOUR", CREAM), ((715, 775), "music from a machine", CREAM), ((785, 825), "cake from the café", SUN)], scene)


def dive(d, w, h):
    def scene():
        d.polygon([(0, 260), (290, 260), (290, 292), (0, 292)], fill=CREAM), d.rectangle((60, 292, 100, h), fill=CREAM)
        for i in range(8):
            d.rectangle((60, 330 + i * 52, 100, 338 + i * 52), fill=MINT)
        plunge(d, 410, 690, 430, CORAL, SUN)
        sea(d, w, 690, h, (SEA, "#2f8495", NIGHT), 3)
    poster(d, w, h, MINT, [((45, 160), "LEARN TO DIVE", DEEP), ((172, 228), "feet last, please", INK), ((780, 828), "Tuesdays, once there is water", CREAM)], scene)


def rules(d, w, h):
    lines = ["Shower first.", "No running on the edge.", "No diving into the empty end.", "Sandcastles stay outside.", "Do not feed the furniture.", "If a chair moves, tell nobody.", "Last one out turns off the sea."]
    poster(d, w, h, CREAM, [((50, 125), "HOUSE RULES", WINE)] + [((165 + i * 92, 213 + i * 92), t, INK) for i, t in enumerate(lines)], rim=CORAL)


def hours(d, w, h):
    def scene():
        rays(d, w / 2, h, 400, (SUN, CORAL), 18)
        d.pieslice((190, h - 130, 430, h + 110), 180, 360, fill=CREAM)
    poster(d, w, h, NIGHT, [((50, 140), "OPEN", SUN), ((165, 235), "from sunrise", CREAM), ((245, 315), "to the last towel", CREAM), ((350, 410), "bathers left, guests right", MINT)], scene, GOLD)


def menu(d, w, h):
    rows = [("tea", "2"), ("tea, iced", "3"), ("lemonade", "3"), ("crab sandwich", "5"), ("sandwich, no crab", "4"), ("cake of the day", "4"), ("cake of yesterday", "2")]
    d.rectangle((0, 0, w, h), fill=GOLD), d.rectangle((20, 20, w - 20, h - 20), fill="#24332f")
    words(d, (60, 50, w - 60, 140), "TODAY", SUN)
    f = ImageFont.truetype(FONT, 42)
    for i, (a, b) in enumerate(rows):
        d.text((64, 190 + i * 86), a, font=f, fill="#ece7d6"), d.text((w - 96, 190 + i * 86), b, font=f, fill="#f1b7a4")
        d.line((64, 250 + i * 86, w - 64, 250 + i * 86), fill="#4c605a", width=3)


def flavours(d, w, h):
    kinds = [("vanilla", "#f5e6b8"), ("strawberry", "#ef8f93"), ("pistachio", "#a9c77d"), ("lemon", "#f6dc5c"), ("chocolate", "#6d4027"), ("mint", "#8fd6bd"), ("peach", "#f4ae7c"), ("blackcurrant", "#6b3a63"), ("coconut", "#fbf6e8"), ("caramel", "#c98434"), ("melon", "#f08a6a"), ("sea salt", "#9cc9dc")]
    d.rectangle((0, 0, w, h), fill=WINE), d.rectangle((24, 24, w - 24, h - 24), fill=CREAM)
    words(d, (70, 50, w - 70, 170), "TWELVE FLAVOURS", WINE)
    f = ImageFont.truetype(FONT, 34)
    for i, (name, c) in enumerate(kinds):
        x, y = 175 + i % 3 * 275, 290 + i // 3 * 200
        d.polygon([(x - 38, y + 18), (x + 38, y + 18), (x, y + 108)], fill="#d49a4c")
        for k in (-20, 6):
            d.line((x - 30 + k + 18, y + 24, x + 6 + k * .4, y + 90), fill="#a86f2e", width=4)
        d.ellipse((x - 48, y - 58, x + 48, y + 34), fill=c, outline=INK, width=4)
        b = f.getbbox(name)
        d.text((x - (b[2] - b[0]) / 2, y + 108), name, font=f, fill=INK)


def tesserae(d, w, h, step, ink):
    for x in np.arange(step, w - 2, step):
        d.line((x, 0, x, h), fill=ink, width=2)
    for y in np.arange(step, h - 2, step):
        d.line((0, y, w, y), fill=ink, width=2)


def frame(d, w, h, a, b):
    """Drawn last, over whatever ran past the edge of the picture."""
    for i, j, c in ((0, 38, a), (38, 62, b)):
        for box in ((i, i, w - i, j), (i, h - j, w - i, h - i), (i, i, j, h - i), (w - j, i, w - i, h - i)):
            d.rectangle(box, fill=c)


def diver(d, w, h):
    """The mosaic of the bathers' side: a swimmer who dives from the sun into the sea."""
    d.rectangle((0, 0, w, h), fill="#bfe3d6")
    rays(d, 760, 420, 900, ("#d7efe2", "#bfe3d6"), 36, 0, 360)
    d.ellipse((620, 280, 900, 560), fill=SUN)
    plunge(d, 340, 1080, 900, CORAL, CREAM)
    for i, (y, c) in enumerate(((1040, "#58b3b8"), (1130, SEA), (1230, "#2a7f92"), (1330, NIGHT))):
        x = np.linspace(62, w - 62, 200)
        d.polygon([*zip(x, y + 34 * np.sin(x / 95 + i * 1.7)), (w - 62, h - 62), (62, h - 62)], fill=c)
        d.line([*zip(x, y + 34 * np.sin(x / 95 + i * 1.7))], fill=CREAM, width=9)
    for x, y, s in ((220, 300, 90), (380, 200, 60), (480, 330, 46)):
        bird(d, x, y, s, DEEP)
    frame(d, w, h, DEEP, GOLD)
    tesserae(d, w, h, 25, "#7f9b93")


def fish(d, w, h):
    """The mosaic of the guests' side: three fish among branches of coral."""
    d.rectangle((0, 0, w, h), fill=NIGHT)
    for i in range(5):
        x = np.linspace(62, w - 62, 200)
        y = 180 + i * 250 + 26 * np.sin(x / 120 + i)
        d.line([*zip(x, y)], fill="#2a6a80", width=16)
    r = np.random.default_rng(5)

    def branch(x, y, a, long, wide, c):
        if wide < 9:
            return
        e = (x + math.cos(a) * long, y - math.sin(a) * long)
        stroke(d, curve((x, y), ((x + e[0]) / 2 + r.uniform(-12, 12), (y + e[1]) / 2), e, n=24), wide, c)
        for q in (-.45, .42):
            branch(*e, a + q + r.uniform(-.12, .12), long * .80, wide * .74, c)
    branch(270, 1420, 1.45, 210, 58, CORAL), branch(820, 1430, 1.70, 240, 62, "#f08f72"), branch(560, 1440, 1.55, 130, 40, SUN)
    for x, y, s, c, e, k in ((640, 400, 1.0, SUN, CORAL, 1), (400, 700, .78, MINT, CREAM, -1), (740, 880, .62, CREAM, CORAL, 1)):
        at = lambda *p: [(x + a * 230 * s * k, y - b * 230 * s) for a, b in p]
        poly(d, at((-.72, 0), (-.1, .46), (.86, .02)), at((.86, .02), (-.1, -.44), (-.72, 0)), fill=c)
        d.polygon(at((-.60, 0), (-1.12, .40), (-.98, 0), (-1.12, -.40)), fill=e)
        for u, half in ((-.30, .30), (.02, .40), (.32, .32)):
            stroke(d, curve(*at((u, half), (u + .08, 0), (u, -half))), 30 * s, e)
        q = at((.60, .10))[0]
        d.ellipse((q[0] - 20 * s, q[1] - 20 * s, q[0] + 20 * s, q[1] + 20 * s), fill=INK), d.ellipse((q[0] - 7 * s, q[1] - 10 * s, q[0] + 5 * s, q[1] + 2 * s), fill=CREAM)
    for x, y, s in ((880, 250, 26), (920, 330, 16), (200, 480, 22), (230, 420, 13)):
        d.ellipse((x - s, y - s, x + s, y + s), outline=CREAM, width=7)
    frame(d, w, h, WINE, GOLD)
    tesserae(d, w, h, 25, "#27505e")


def octopus(d, w, h):
    """The great medallion on the floor of the pool, which only shows on the one day of the year when it is empty."""
    m = w / 2
    d.rectangle((0, 0, w, h), fill="#8fd0d2")
    for r, c in ((740, NIGHT), (700, GOLD), (676, "#57b2bb"), (560, "#6fc0c6"), (430, "#8bd0d1")):
        d.ellipse((m - r, m - r, m + r, m + r), fill=c)
    for i in range(48):                                                # A rim of little waves.
        a = math.tau * i / 48
        p = lambda q, r: (m + math.cos(a + q) * r, m + math.sin(a + q) * r)
        d.polygon([p(0, 706), p(.10, 706), p(.075, 736)], fill=CREAM)
    for i in range(8):
        a = math.tau * (i + .5) / 8 + math.pi / 2
        k = 1
        at = lambda r, q: (m + math.cos(a + q * k) * r, m + 70 + math.sin(a + q * k) * r * .93)
        arm = curve(at(90, 0), at(260, .10), at(400, -.10), at(520, .06), at(585, .30), at(520, .42), at(480, .28))
        stroke(d, arm, 108, WINE, lambda t: 1.06 - .80 * t), stroke(d, arm, 84, CORAL, lambda t: 1.06 - .80 * t)
        for j in range(12, len(arm) - 30, 17):
            t = j / len(arm)
            s = 15 * (1.1 - .8 * t)
            u = arm[j + 1] - arm[j]
            n = np.array([-u[1], u[0]]) / max(np.linalg.norm(u), 1e-6) * 22 * (1.06 - .8 * t) * k
            q = arm[j] + n
            d.ellipse((q[0] - s, q[1] - s, q[0] + s, q[1] + s), fill="#f7c0a4", outline=WINE, width=3)
    poly(d, [(m - 130, m + 110), (m - 215, m - 110), (m, m - 300)], [(m, m - 300), (m + 215, m - 110), (m + 130, m + 110)], [(m + 130, m + 110), (m, m + 170), (m - 130, m + 110)], fill=WINE)
    poly(d, [(m - 116, m + 100), (m - 198, m - 108), (m, m - 284)], [(m, m - 284), (m + 198, m - 108), (m + 116, m + 100)], [(m + 116, m + 100), (m, m + 156), (m - 116, m + 100)], fill="#f08068")
    for x, y, s in ((-90, -170, 26), (40, -210, 20), (100, -120, 24), (-20, -120, 16)):
        d.ellipse((m + x - s, m + y - s, m + x + s, m + y + s), fill="#f6a58c")
    for k in (-1, 1):
        x = m + k * 74
        d.ellipse((x - 46, m - 20, x + 46, m + 72), fill=CREAM, outline=WINE, width=8)
        d.rounded_rectangle((x - 30, m + 14, x + 30, m + 40), 12, fill=INK)
    stroke(d, curve((m - 36, m + 104), (m, m + 124), (m + 36, m + 104)), 11, WINE)
    tesserae(d, w, h, 25, "#5f979c")


def sunrise(d, w, h):
    """For the wall behind the bandstand: a gilded sun that rises from the waves."""
    d.rectangle((0, 0, w, h), fill=WINE)
    rays(d, w / 2, h - 90, 1000, (SUN, CORAL, "#f7d998", CORAL), 40)
    for r, c in ((290, WINE), (270, GOLD), (240, "#f9dc8c")):
        d.pieslice((w / 2 - r, h - 90 - r, w / 2 + r, h - 90 + r), 180, 360, fill=c)
    sea(d, w, h - 130, h, (SEA, NIGHT), 2)
    d.rectangle((0, 0, w, h), outline=GOLD, width=22)


def frieze(d, w, h, ground, ink, foam):
    """A row of curling waves for the pool's edge and the walls."""
    d.rectangle((0, 0, w, h), fill=ground), d.rectangle((0, 0, w, 14), fill=GOLD), d.rectangle((0, h - 14, w, h), fill=GOLD)
    step = w / 9
    for i in range(-1, 10):
        x = i * step
        stroke(d, curve((x, h - 34), (x + step * .34, h - 60), (x + step * .56, 58), (x + step * .90, 58), (x + step * .90, 104), (x + step * .70, 98)), 24, ink, lambda t: 1.2 - .6 * t)
        d.ellipse((x + step * 1.02, 44, x + step * 1.02 + 20, 64), fill=foam)
    d.rectangle((0, h - 40, w, h - 26), fill=ink)
    tesserae(d, w, h, 27.5, "#7d8a80")


def lidoprints(out):
    sheet = Image.new("RGB", (SIDE, SIDE), "#cfc7b2")

    def put(name, fn, *a):
        x, y, w, h = _places[name]
        im = Image.new("RGB", _drawn[name])
        fn(ImageDraw.Draw(im), *im.size, *a)
        im = im.resize((w, h), Image.LANCZOS)
        sheet.paste(im.resize((w + 12, h + 12)), (x - 6, y - 6))
        sheet.paste(im, (x, y))
    for name, text, _, _, ground, ink in SIGNS:
        put(name, sign, text, ground, ink)
    for name, fn, *a in (("cleaning", cleaning), ("swim", swim), ("dance", dance), ("dive", dive), ("rules", rules), ("flavours", flavours), ("menu", menu), ("hours", hours), ("diver", diver), ("fish", fish), ("octopus", octopus),
                         ("sunrise", sunrise), ("waves mint", frieze, MINT, DEEP, CREAM), ("waves coral", frieze, "#f3a48c", WINE, CREAM)):
        put(name, fn, *a)
    s = Sheet("lidoprints", 8, 1024)
    up = lambda m, size: np.asarray(Image.fromarray(m.astype("f4")).resize(size, Image.BICUBIC))
    fine = s.noise(.05, .8)
    a = np.asarray(sheet, "f4") / 255 * (1 + (up(fine, (SIDE, SIDE)) - .5) * .10)[..., None]
    half = (SIDE // 2, SIDE // 2)
    rough = np.full((SIDE // 2, SIDE // 2), .24, "f4")
    for name in ("cleaning", "swim", "dance", "dive", "rules", "menu", "hours", "flavours", "sunrise"):   # Paper, slate and painted cloth do not shine.
        x, y, w, h = (v // 2 for v in _places[name])
        rough[y - 3:y + h + 3, x - 3:x + w + 3] = .85
    rough = rough + .08 * (up(fine, half) - .5)
    wave = up(s.noise(.12, 2), half)
    dy, dx = np.gradient(wave * 1.6)
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    save = lambda q, what, quality: Image.fromarray((np.clip(q, 0, 1) * 255 + .5).astype("u1")).save(f"{out}/lidoprints-{what}.webp", quality=quality, method=5)
    save(a, "colour", 84), save(n * .5 + .5, "normal", 80), save(np.stack([np.ones_like(rough), rough, 0 * rough], -1), "orm", 78)
    print("lidoprints done", flush=True)


SHEETS = dict(stucco=(4, stucco), fingertile=(4, fingertile), mosaic=(2, mosaic), terrazzo=(4, terrazzo), parquet=(4, parquet))


def make(name, out):
    if name == "lidoprints":
        return lidoprints(out)
    metres, draw = SHEETS[name]
    s = Sheet(name, metres)
    s.save(out, name, *draw(s))


if __name__ == "__main__":
    for sheet in sys.argv[2:] or [*SHEETS, "lidoprints"]:
        make(sheet, sys.argv[1])
