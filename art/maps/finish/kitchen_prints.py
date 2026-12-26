"""Everything printed or written in the rats' kitchen, on one sheet: python art/maps/finish/kitchen_prints.py OUT

Packages, the calendar, notes, book spines, the clock's face and the newspaper. All of it is drawn here, there is no real
brand on it, and nothing comes from another game. `place(name)` says where a picture lies on the sheet."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIDE = 4096
PICTURES = {}   # name: how to draw it, width, height


def picture(w, h, keep=1.0):
    """Drawn `w` by `h` dots large, and then kept a little smaller if nobody ever sees it from close by."""
    def wrap(fn):
        PICTURES[fn.__name__] = (fn, w, h, keep)
        return fn
    return wrap


def places():
    """The large pictures first, each in the free corner that it fills best, with a little room between them."""
    free, out = [(0, 0, SIDE, SIDE)], {}
    for name, (_, w, h, keep) in sorted(PICTURES.items(), key=lambda i: (-i[1][1] * i[1][2] * i[1][3] ** 2, i[0])):
        w, h = round(w * keep) + 16, round(h * keep) + 16
        x, y = min(((min(fw - w, fh - h), fx, fy) for fx, fy, fw, fh in free if fw >= w and fh >= h))[1:]
        out[name] = (x + 8, y + 8, w - 16, h - 16)
        left = []
        for fx, fy, fw, fh in free:
            if x >= fx + fw or x + w <= fx or y >= fy + fh or y + h <= fy:
                left.append((fx, fy, fw, fh))
                continue
            left += [r for r in ((fx, fy, x - fx, fh), (x + w, fy, fx + fw - x - w, fh), (fx, fy, fw, y - fy), (fx, y + h, fw, fy + fh - y - h)) if r[2] > 0 and r[3] > 0]
        free = [r for i, r in enumerate(left) if not any(q[0] <= r[0] and q[1] <= r[1] and q[0] + q[2] >= r[0] + r[2] and q[1] + q[3] >= r[1] + r[3] and (q != r or j < i) for j, q in enumerate(left) if j != i)]
    return out


def place(name):
    """Left, top, right and bottom of a picture, as parts of the sheet from its top left corner."""
    x, y, w, h = _places[name]
    return x / SIDE, y / SIDE, (x + w) / SIDE, (y + h) / SIDE


def L():
    """The drawing tools and small pictures of the objects' own labels."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "props"))
    import labels
    return labels


def reuse(name):
    def fn(p, q):
        im = L().draw(name)
        p.im.alpha_composite(im.resize(p.im.size, 1))
    return fn


INK, CREAM, RED, GOLD, BLUE, GREEN = "#2b1d16", "#f4e8cb", "#b92d22", "#dfa63a", "#24549b", "#1f6145"


def pineapple(p, x, y, r):
    for a in range(-75, 76, 15):
        t = math.radians(a)
        k = 1.25 if a % 30 == 0 else 1.0
        p.poly([(x - r * .16, y - r * .75), (x + r * .9 * math.sin(t) * k, y - r * .75 - r * .95 * math.cos(t) * k), (x + r * .16, y - r * .75)], "#3c7a34" if a % 30 else "#569c46")
    p.oval(x, y + r * .15, r * .66, r * .95, "#c07f1c"), p.oval(x, y + r * .13, r * .62, r * .90, "#e2a631")
    p.soft(x - r * .2, y - r * .15, r * .3, r * .5, "#ffd97ac0", r * .15)
    for i in range(-5, 6):
        for s in (-1, 1):
            pts = [(x + t * r * .62, y + r * .13 + (i * .27 + s * t * .75) * r * .62) for t in [j / 6 - 1 for j in range(13)]]
            pts = [(a, b) for a, b in pts if ((a - x) / (r * .62)) ** 2 + ((b - y - r * .13) / (r * .90)) ** 2 < .97]
            if len(pts) > 1:
                p.line(pts, "#9b5f14", max(1.5, r * .03))


@picture(1150, 560)
def grove(p, q):
    p.fill("#00000000")
    W, H = p.w, p.h
    ink = "#255c36"
    p.rect(0, 0, W, 112, ink), p.rect(0, H - 92, W, H, ink)
    p.text(W * .40, 58, "SUNNY  GROVE", 92, "#f4e2ae", spread=5), p.text(W * .40, H - 45, "TWELVE SWEET PINEAPPLES", 46, "#f4e2ae", "sans", spread=2)
    for x in (130, 330, 530, 730):
        pineapple(p, x, 312, 118)
    p.oval(965, 286, 148, 148, "#a82a1e"), p.oval(965, 286, 134, 134, "#c93a2b"), p.oval(965, 286, 122, 122, None, "#f4e2ae", 3)
    p.text(965, 276, "RIPE!", 96, "#fff1cf"), p.text(965, 344, "eat me soon", 34, "#fff1cf", "pen")
    for k, x in enumerate((990, 1070)):   # This way up.
        p.poly([(x, 18), (x + 30, 56), (x + 11, 56), (x + 11, 96), (x - 11, 96), (x - 11, 56), (x - 30, 56)], "#f4e2ae")


@picture(620, 1000)
def nib(p, q):
    p.fill("#1b6e35")
    W, H = p.w, p.h
    for i in range(16):
        a = math.tau * i / 16
        p.poly([(310, 660), (310 + 900 * math.cos(a), 660 + 900 * math.sin(a)), (310 + 900 * math.cos(a + .19), 660 + 900 * math.sin(a + .19))], "#237f3f")
    p.rect(24, 24, W - 24, H - 24, None, 36, "#c8e06a", 9)
    for x, y, r, c, d in ((170, 600, 84, "#f0c52e", "#b98a10"), (330, 520, 88, "#e2632b", "#a83d12"), (475, 640, 80, "#8d3fa8", "#5e2374"), (300, 720, 92, "#e23b52", "#a51c31"), (150, 790, 82, "#3aa0d8", "#1d6c9b"), (460, 815, 86, "#f0c52e", "#b98a10"), (310, 880, 62, "#5dbb4a", "#357e27")):
        p.oval(x, y, r, r, d), p.oval(x - 3, y - 4, r * .94, r * .94, c)
        p.soft(x - r * .3, y - r * .35, r * .5, r * .4, "#ffffffb0", r * .2), p.oval(x - r * .38, y - r * .42, r * .20, r * .13, "#ffffff")
    p.text(310, 170, "FIZZY", 196, "#fff3c4", edge=12, edge_c="#0e4321"), p.text(310, 342, "NIBS", 218, "#ffd23c", edge=12, edge_c="#0e4321")
    p.text(310, 946, "SEVEN SOUR SWEETS IN ONE", 31, "#f3f0c8", "sans")


@picture(330, 1000)
def nib_side(p, q):
    p.fill("#1b6e35"), p.rect(20, 20, 310, 980, None, 26, "#c8e06a", 5)
    p.text(165, 110, "FIZZY", 88, "#fff3c4", edge=6, edge_c="#0e4321"), p.text(165, 196, "NIBS", 98, "#ffd23c", edge=6, edge_c="#0e4321")
    p.facts(44, 280, 242, "INSIDE", [("Sour", "very"), ("Sweet", "also"), ("Fizz", "42%"), ("Colours", "7"), ("Rats", "0")], "#0e4321", "#eef3cf")
    p.lines(50, 470, 230, 15, "#c8e06a", q, 18, 5), p.barcode(60, 800, 210, 130, q)


@picture(620, 1050)
def wash(p, q):
    p.fill("#c3271f")
    for i in range(9):
        p.poly([(0, 480 + i * 80), (620, 330 + i * 80), (620, 368 + i * 80), (0, 518 + i * 80)], "#cf3a2b")
    for x, y, r in ((200, 230, 128), (420, 150, 84), (476, 316, 100), (322, 400, 66), (104, 410, 52), (560, 430, 40), (60, 90, 38), (300, 70, 30)):
        p.oval(x, y, r, r, "#dfeaf0"), p.oval(x + r * .04, y + r * .04, r * .90, r * .90, "#f7f8f5")
        p.soft(x + r * .3, y + r * .35, r * .5, r * .4, "#a9d3e6c0", r * .25), p.oval(x - r * .42, y - r * .42, r * .20, r * .13, "#ffffff"), p.oval(x - r * .5, y + r * .1, r * .07, r * .07, "#ffffff")
    p.text(310, 580, "WHISKER", 128, "#ffffff", edge=8, edge_c="#7d120d"), p.text(310, 742, "WASH", 218, "#ffd23c", edge=11, edge_c="#7d120d")
    p.rect(70, 868, 550, 940, "#f7f1e2", 36), p.text(310, 904, "SOAP POWDER", 52, "#7d120d", "sans")
    p.text(310, 992, "clean behind both ears", 38, "#ffe9d6", "pen")


@picture(360, 1050)
def wash_side(p, q):
    p.fill("#c3271f"), p.text(180, 90, "WHISKER", 82, "#ffffff"), p.text(180, 178, "WASH", 116, "#ffd23c")
    p.rect(28, 256, 332, 700, "#f7f1e2", 18)
    for i, t in enumerate(("1. Fill the sink.", "2. Add one spoon.", "3. Mind the spoon.", "4. Scrub.", "5. Shake dry.")):
        p.text(46, 302 + i * 58, t, 30, INK, "sans", anchor="lm")
    p.lines(46, 590, 268, 5, "#9a8a78", q, 20, 5), p.barcode(70, 760, 220, 150, q), p.text(180, 980, "NET WT 6 kg", 40, "#ffe9d6", "sans")


@picture(1000, 1000, 0.9)
def frost(p, q):
    p.fill("#cfeaf0")
    p.rect(0, 0, 1000, 230, "#155e70"), p.text(500, 92, "NORTH WIND", 132, "#eafcff", spread=4), p.text(500, 188, "GARDEN  PEAS", 60, "#8fd3df", spread=8)
    for _ in range(420):
        x, y = q.uniform(20, 980), q.uniform(290, 850)
        if abs(y - 570) > 300 - 40 * math.cos(x / 1000 * math.tau):
            continue
        r = q.uniform(26, 40)
        g = q.randint(110, 165)
        p.oval(x + 3, y + 5, r, r, "#1f4d24"), p.oval(x, y, r, r, (58, g, 52)), p.soft(x - r * .3, y - r * .35, r * .5, r * .4, "#c5f09a90", r * .22)
    for x, y, s in ((90, 330, 40), (905, 300, 52), (930, 840, 36), (60, 830, 44)):   # Snowflakes
        for i in range(6):
            a = math.tau * i / 6
            p.line([(x, y), (x + s * math.cos(a), y + s * math.sin(a))], "#ffffff", 5)
            for t in (-.5, .5):
                p.line([(x + s * .55 * math.cos(a), y + s * .55 * math.sin(a)), (x + s * .85 * math.cos(a + t * .6), y + s * .85 * math.sin(a + t * .6))], "#ffffff", 4)
    p.rect(0, 880, 1000, 1000, "#155e70"), p.text(500, 940, "PICKED AT DAWN.  KEEP FROZEN.", 52, "#eafcff", "sans")


@picture(880, 1990, 0.92)
def calendar(p, q):
    import numpy as np
    from PIL import Image
    from kitchen_sheets import Sheet
    W, H = p.w, p.h
    p.fill("#efeae0"), p.rect(0, 0, W, 46, "#c9c2b1")
    for i in range(22):
        p.rect(24 + i * 39, 10, 40 + i * 39, 36, "#3a352e", 4)
    s = Sheet("earth", 4, 1760)
    y, x = (np.mgrid[0:1760, 0:1760] - 880) / 760
    r2 = x * x + y * y
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    k = 1760 / 4
    # The clouds and the land bend round the ball.
    lon, lat = np.arcsin(np.clip(x / np.sqrt(np.clip(1 - y * y, 1e-3, 1)), -1, 1)), np.arcsin(np.clip(y, -1, 1))
    at = lambda a: a[(880 + lat * k * 1.1).astype(int) % 1760, (880 + lon * k * 1.1).astype(int) % 1760]
    land, cloud, swirl = at(s.noise(1.9, 1.5)), at(s.bent(s.noise(.9, 1.5, (1.6, .8)), [(s.noise(1.2) - .5) * .9, (s.noise(1.2) - .5) * .9])), at(s.noise(.5, 1.3))
    c = np.where((land > .53)[..., None], np.array([104, 112, 58]) + (land[..., None] - .53) * np.array([520, 330, 190]), np.array([14, 52, 118]) + 120 * land[..., None] * np.array([.3, .8, 1]))
    t = np.clip((cloud * .7 + swirl * .3 - .52) * 6, 0, .96)[..., None]
    c = c * (1 - t) + 246 * t
    lit = np.clip(.03 + 1.15 * (x * -.55 + y * -.35 + z * .72), 0, 1.12)[..., None]
    c = c * lit + np.array([70, 130, 220]) * ((1 - z) ** 2.6)[..., None] * (lit * .9 + .05)
    a = np.clip((1 - np.sqrt(r2)) * 380, 0, 1)[..., None]
    halo = np.exp(-np.clip(np.sqrt(r2) - 1, 0, 1) * 26)[..., None] * np.array([46, 96, 180]) * .8 * np.clip(.4 - x[..., None] * .5 - y[..., None] * .4, 0, 1)
    c = c * a + halo * (1 - a) + 6
    star = s.r.random(r2.shape) > .99985
    c[star & (r2 > 1.05)] = 225
    p.im.paste(Image.fromarray(np.clip(c, 0, 255).astype("u1")), (0, 92))
    p.rect(0, 926, W, 938, "#d9d2c2")
    p.text(W / 2, 1020, "DECEMBER", 144, INK, spread=3)
    for i, t in enumerate("MTWTFSS"):
        p.text(94 + 115 * i, 1132, t, 50, "#b5352b" if i == 6 else "#7a6f62", "sans")
    for n in range(1, 32):
        i = n   # The first is a Tuesday, as in 2026.
        x, y = 94 + 115 * (i % 7), 1236 + 128 * (i // 7)
        p.rect(x - 52, y - 58, x + 52, y + 58, None, 4, "#ddd5c4", 2)
        p.text(x, y, str(n), 74, "#b5352b" if i % 7 == 6 else INK, "sans")
        if n < 26:
            p.line([(x - 38 + q.uniform(-6, 6), y - 34), (x + 38, y + 34 + q.uniform(-6, 6))], "#3a5d94", 5)
    x, y = 94 + 115 * (26 % 7), 1236 + 128 * (26 // 7)
    p.line([(x + 60 * math.cos(t) + 3 * math.sin(3 * t), y + 56 * math.sin(t)) for t in [i / 24 * 6.9 for i in range(25)]], "#d23b2e", 9)
    p.text(W / 2, 1912, "cheese day!!", 92, "#2a5fa8", "pen")
    p.line([(640, 1862), (690, 1830), (x - 10, y + 76)], "#2a5fa8", 7)


@picture(860, 860, 0.75)
def clock(p, q):
    c = 430
    p.fill("#e9e5da"), p.oval(c, c, 424, 424, "#f3f0e6"), p.oval(c, c, 398, 398, None, "#c9c2b1", 3)
    for k in range(60):
        t, r = math.radians(k * 6), 352 if k % 5 == 0 else 376
        p.line([(c + 398 * math.sin(t), c - 398 * math.cos(t)), (c + r * math.sin(t), c - r * math.cos(t))], INK, 13 if k % 5 == 0 else 5)
    for k in range(1, 13):
        t = math.radians(k * 30)
        p.text(c + 292 * math.sin(t), c - 292 * math.cos(t), str(k), 96, INK)
    p.text(c, 300, "TICK", 44, "#8a7f70", spread=8), p.text(c, 590, "RED ROCK CLOCK WORKS", 22, "#8a7f70", "sans", spread=1)


def lined(p, c, title, words, q, size=46):
    p.fill(c)
    for y in range(150, p.h, 58):
        p.line([(0, y), (p.w, y)], "#8fa7bd90", 2)
    p.line([(64, 0), (64, p.h)], "#c96a6a90", 3)
    p.text(p.w / 2 + 20, 78, title, 66, "#24324a", "pen")
    for i, t in enumerate(words):
        p.text(84, 180 + i * 58, t, size, "#24324a", "pen", anchor="lm")


@picture(480, 720)
def note_shop(p, q):
    lined(p, "#efe39a", "Shopping", ("cheddar", "crackers", "peas (frozen)", "soap", "more cheddar", "matches", "basil", "a new trap"), q)
    p.line([(80, 642), (330, 630)], "#24324a", 6)
    p.line([(80, 182), (290, 176)], "#24324a", 6)


@picture(520, 760)
def note_rules(p, q):
    lined(p, "#f3f1ea", "House rules", ("Shut the fridge.", "Wipe the worktop.", "No crumbs!", "The trap is NOT", "   a toy.", "Whoever moved the", "   salt: put it back.", "No whistling."), q, 42)


@picture(440, 600)
def note_lost(p, q):
    p.fill("#dfe9ef"), p.text(220, 78, "LOST CORK", 70, "#24324a", "pen")
    p.rect(150, 150, 290, 380, "#c08e58", 14, "#6b4a2a", 4)
    for x, y in ((190, 210), (250, 320), (180, 330), (240, 190)):
        p.oval(x, y, 6, 5, "#6b4a2a")
    p.oval(195, 262, 9, 11, INK), p.oval(245, 262, 9, 11, INK), p.line([(196, 300), (220, 312), (244, 300)], INK, 5)
    p.text(220, 446, "Has a face.", 48, "#24324a", "pen"), p.text(220, 510, "Whistles.", 48, "#24324a", "pen")


@picture(720, 1000, 0.9)
def poster(p, q):
    p.fill("#a8322c"), p.rect(22, 22, 698, 978, None, 6, "#f0d9b0", 6)
    for i in range(20):
        a = math.tau * i / 20
        p.poly([(360, 660), (360 + 306 * math.cos(a), 660 + 306 * math.sin(a)), (360 + 306 * math.cos(a + .16), 660 + 306 * math.sin(a + .16))], "#bb4438")
    p.text(360, 110, "THE BIG", 104, "#f0d9b0"), p.text(360, 238, "CHEESE", 172, "#ffd23c", edge=8, edge_c="#6e1a16"), p.text(360, 364, "BAKE SALE", 104, "#f0d9b0")
    p.poly([(120, 700), (560, 520), (610, 640), (610, 790), (120, 830)], "#c98a1e"), p.poly([(120, 700), (560, 520), (610, 640)], "#f7cf58"), p.poly([(120, 700), (610, 640), (610, 790), (120, 830)], "#eeb236")
    for x, y, r in ((230, 764, 34), (380, 730, 44), (520, 750, 30), (470, 690, 18), (440, 610, 22), (330, 660, 16)):
        p.oval(x, y, r, r * .9, "#b9791a"), p.oval(x + r * .1, y + r * .12, r * .82, r * .74, "#d39326")
    p.text(360, 906, "SATURDAY, BEHIND THE COOKER", 38, "#f0d9b0", "sans"), p.text(360, 950, "bring your own crumbs", 34, "#ffd23c", "pen")


@picture(560, 740)
def wanted(p, q):
    p.fill("#dfc894"), p.soft(90, 660, 160, 120, "#a8844a90", 60), p.soft(500, 80, 150, 90, "#a8844a90", 50)
    p.text(280, 84, "WANTED", 128, "#4a2c18", spread=4), p.text(280, 160, "ALIVE OR CHIPPED", 38, "#4a2c18", "sans", spread=2)
    p.rect(90, 196, 470, 500, "#efe0b8", 0, "#4a2c18", 5)
    p.oval(280, 372, 104, 86, "#24549b"), p.oval(280, 284, 54, 18, "#24549b"), p.oval(280, 258, 14, 14, "#24549b")
    p.line([(372, 392), (416, 350), (430, 308)], "#24549b", 24), p.oval(170, 362, 46, 48, None, "#24549b", 15)
    for x in (250, 312):
        p.oval(x, 356, 12, 15, "#ffffff"), p.oval(x + 3, 359, 6, 8, INK)
    p.line([(232, 330), (264, 342)], INK, 7), p.line([(330, 330), (298, 342)], INK, 7)
    p.text(280, 562, "THE BLUE TEAPOT", 56, "#4a2c18"), p.text(280, 626, "500 crumbs reward", 50, "#a8322c", "pen"), p.lines(110, 672, 340, 2, "#7a5a34", q, 22, 5)


SPINES = (("#8f2a22", "#e8c66a", "CHEESE & TIME"), ("#2f4f7a", "#efe2bf", "SOUPS"), ("#a83a24", "#f3dfa8", "ONE POT"), ("#3f6b45", "#efe2bf", "GREENS"),
          ("#b3452c", "#2b1d16", "RED ROCK BBQ"), ("#d9a02e", "#5a1d16", "BREAD"), ("#7a2a3a", "#e8c66a", "THE ART OF CRUMBS"), ("#5a2f1c", "#efe2bf", "PIES"))


@picture(1376, 900, 0.9)
def spines(p, q):
    from PIL import Image
    for i, (c, ink, t) in enumerate(SPINES):
        x = i * 172
        p.rect(x, 0, x + 172, 900, c)
        for y in (60, 84, 800, 824):
            p.rect(x + 8, y, x + 164, y + 10, ink)
        n = L().Pen(Image.new("RGBA", (1300, 260)))
        n.text(325, 66, t, min(96, 1080 / len(t)), ink)
        p.im.alpha_composite(n.im.rotate(-90, expand=True), (x * 2 + 40, 270))
        L().star_(p, x + 86, 862, 18, ink)


@picture(900, 1170, 0.8)
def news(p, q):
    p.fill("#d8d2c0")
    p.text(450, 88, "THE EVENING CRUMB", 88, INK), p.rect(30, 142, 870, 147, INK), p.text(450, 166, "SATURDAY, 26 DECEMBER          PRICE: ONE WALNUT", 25, INK, "sans"), p.rect(30, 184, 870, 188, INK)
    p.text(450, 254, "TEAPOT SEEN WALKING", 82, INK)
    p.text(450, 318, "Hunters baffled, sugar bowl denies everything", 32, "#4a4236", "sans")
    p.rect(40, 356, 560, 740, "#a49c8a")
    p.poly([(40, 740), (40, 600), (180, 520), (330, 600), (430, 540), (560, 610), (560, 740)], "#6e6758"), p.oval(300, 590, 96, 78, "#3f3a31"), p.oval(300, 512, 46, 15, "#3f3a31"), p.line([(385, 610), (424, 570), (436, 532)], "#3f3a31", 20)
    p.oval(202, 584, 40, 42, None, "#3f3a31", 13), p.line([(270, 664), (262, 712)], "#3f3a31", 12), p.line([(326, 664), (340, 712)], "#3f3a31", 12)
    for x, y, w, n in ((590, 362, 270, 19), (40, 780, 250, 18), (320, 780, 250, 18), (600, 760, 260, 19)):
        p.lines(x, y, w, n, "#5b5446", q, 20, 7)
    p.rect(590, 748, 870, 752, INK)


@picture(1000, 640, 0.85)
def radio(p, q):
    p.fill("#6d3f20")
    p.rect(20, 20, 980, 620, "#855027", 40, "#4a2812", 8), p.rect(560, 70, 930, 250, "#f0dfae", 16, "#3a2010", 8)
    for i in range(23):
        x = 590 + i * 14
        p.rect(x, 170 if i % 4 else 150, x + 3, 200, INK)
    for i, t in enumerate(("54", "70", "90", "120", "160")):
        p.text(596 + i * 76, 126, t, 32, "#8d1f18", "sans")
    p.rect(742, 92, 747, 230, "#d1301f"), p.text(745, 222, "MESA WAVE", 22, INK, "sans")
    p.rect(70, 70, 500, 570, "#c9a765", 26, "#3a2010", 8)
    for i in range(46):
        p.line([(80 + i * 9.2, 80), (80 + i * 9.2, 560)], "#a5813f", 3), p.line([(80, 80 + i * 10.4), (490, 80 + i * 10.4)], "#b9954f", 2)


@picture(460, 700)
def cleaner(p, q):
    p.fill("#f0c52e"), p.rect(24, 24, 436, 676, "#1f8f88", 40), p.poly([(24, 300), (436, 220), (436, 420), (24, 500)], "#f4f1e8")
    p.text(230, 140, "GLEAM", 132, "#fff3c4", edge=7, edge_c="#0d4a46"), p.text(230, 362, "SINK", 128, "#1f8f88")
    p.text(230, 560, "LEMON FRESH", 50, "#fff3c4", "sans"), p.text(230, 624, "not a drink", 42, "#ffd23c", "pen")


@picture(1300, 480, 0.85)
def peaches(p, q):
    p.fill("#e9a23a")
    for k in range(2):
        c = 325 + k * 650
        p.oval(c, 240, 262, 206, "#fbe9c0"), p.oval(c, 240, 248, 192, "#2f6f58")
        for x, y, r in ((c - 86, 210, 84), (c + 78, 216, 90), (c, 270, 88)):
            p.oval(x, y, r, r, "#d9762c"), p.oval(x - 3, y - 4, r * .94, r * .94, "#f0a04a"), p.soft(x + r * .3, y + r * .1, r * .5, r * .6, "#d8482ea0", r * .25), p.line([(x - r * .1, y - r * .9), (x + r * .12, y - r * .2), (x, y + r * .7)], "#c9682a", 5)
        p.rect(c - 300, 356, c + 300, 446, "#8d2f1f", 12), p.text(c, 402, "HALF MOON PEACHES", 62, "#fbe9c0")
    p.rect(0, 0, 1300, 16, "#2f6f58"), p.rect(0, 464, 1300, 480, "#2f6f58")


@picture(1300, 240, 0.8)
def bowl(p, q):
    p.fill("#00000000")
    for k in range(2):
        p.text(325 + k * 650, 120, "MR WHISKERS", 78, "#f4efe0", spread=2)
        for dx in (325,):
            x = (325 + k * 650 + dx) % 1300 or 1260
            p.oval(x, 134, 22, 18, "#f4efe0")
            for i in range(4):
                a = math.radians(-155 + i * 43)
                p.oval(x + 32 * math.cos(a), 134 + 32 * math.sin(a), 9, 11, "#f4efe0")


@picture(700, 420)
def trap(p, q):
    p.fill("#00000000")
    p.text(350, 90, "SNAPPY", 128, "#a8281e", spread=4), p.text(350, 172, "No. 1", 58, "#a8281e")
    L().rat(p, 350, 300, 120, "#a8281e"), p.oval(350, 296, 130, 112, None, "#a8281e", 10), p.line([(262, 214), (438, 378)], "#a8281e", 12)


@picture(1500, 190)
def ruler(p, q):
    p.fill("#e6b53c")
    for i in range(301):
        x = 10 + i * 4.93
        p.rect(x, 0, x + (2.4 if i % 10 else 3.4), 76 if i % 10 == 0 else 56 if i % 5 == 0 else 38, INK)
        if i % 10 == 0 and 0 < i < 290:
            p.text(x + 1, 108, str(i // 10), 46, INK, "sans")
    p.text(1300, 158, "MADE TO MEASURE", 26, "#7a5a1c", "sans"), p.text(60, 156, "cm", 34, INK, "sans")


@picture(260, 320)
def stamp(p, q):
    p.fill("#00000000"), p.rect(8, 8, 252, 312, "#f0e8d4")
    for i in range(13):
        for y in (4, 316):
            p.oval(10 + i * 20, y, 6, 8, "#d8ccb0")
    p.rect(26, 28, 234, 292, "#2f6f88"), p.poly([(26, 240), (70, 170), (120, 170), (130, 210), (180, 150), (222, 150), (234, 200), (234, 292), (26, 292)], "#c5532f"), p.oval(180, 90, 26, 26, "#ffd68a")
    L().rat(p, 104, 226, 50, "#2b1d16"), p.text(72, 58, "5", 52, "#fff"), p.text(130, 276, "CRUMB POST", 24, "#fff", "sans")


@picture(520, 150)
def badge(p, q):
    p.fill("#1c2a33"), p.rect(5, 5, 515, 145, None, 16, "#d9dde0", 5), p.text(290, 78, "POLAR", 104, "#f0f3f5", spread=5)
    for i in range(6):
        a = math.tau * i / 6 + .52
        p.line([(76, 75), (76 + 42 * math.cos(a), 75 + 42 * math.sin(a))], "#8fd3df", 9)


@picture(520, 150)
def badge_cooker(p, q):
    p.fill("#2b1d16"), p.rect(5, 5, 515, 145, None, 16, "#e2a93b", 5), p.text(260, 78, "HOT MESA", 92, "#f3c14a", spread=3)


@picture(260, 260)
def dial(p, q):
    p.fill("#00000000")
    for i in range(10):
        a = math.radians(-225 + i * 30)
        p.line([(130 + 96 * math.cos(a), 130 + 96 * math.sin(a)), (130 + 112 * math.cos(a), 130 + 112 * math.sin(a))], "#f4f1e8", 7)
    p.text(56, 226, "0", 40, "#f4f1e8", "sans"), p.text(208, 226, "9", 40, "#d1301f", "sans")


@picture(900, 450)
def melon(p, q):
    p.fill("#6f9a3c")
    for i in range(9):
        x = i * 100
        for s, c, w in ((0, "#33631f", 34), (7, "#477a2a", 14)):
            pts = [(x + 50 + s + 12 * math.sin(t * .9 + i * 2) + 7 * math.sin(t * 2.3 + i), t * 25) for t in range(19)]
            p.line(pts, c, w)
        p.line([(x + 14 * math.sin(t * .7 + i), t * 25) for t in range(19)], "#9dbd58", 8)


@picture(520, 390)
def card(p, q):
    """A postcard from the desert."""
    p.fill("#f3eee0"), p.rect(16, 16, 504, 374, "#f3b25e")
    p.oval(380, 150, 50, 50, "#fff0bd")
    p.poly([(16, 280), (70, 270), (90, 130), (200, 130), (216, 262), (290, 268), (300, 190), (360, 190), (372, 272), (504, 284), (504, 374), (16, 374)], "#b5492a"), p.rect(16, 318, 504, 374, "#8d3a20")
    p.text(260, 58, "GREETINGS FROM", 40, "#8d1f18"), p.text(260, 340, "RED ROCK", 62, "#fff0bd")


for _n, _s in dict(soup=(1300, 432), jam=(700, 350), matches=(700, 410), biscuits_lid=(560, 560), gingham=(256, 256)).items():
    PICTURES[_n] = (reuse(_n), *_s, 1.0)
_places = places()


def main(out):
    import numpy as np
    from PIL import Image
    sys.path.insert(0, HERE)
    from kitchen_sheets import Sheet, ease
    import random
    labels = L()
    ground = {"grove": "#b98a55", "bowl": "#2a5fa8", "trap": "#c99a5c", "dial": "#8d8f90", "stamp": "#c79b68"}
    sheet = Image.new("RGB", (SIDE, SIDE), "#efe6d2")
    for name, (fn, w, h, _) in PICTURES.items():
        im = Image.new("RGBA", (w * 2, h * 2))
        fn(labels.Pen(im), random.Random(name))
        x, y, small_w, small_h = _places[name]
        back = Image.new("RGBA", im.size, ground.get(name, "#efe6d2"))
        back.alpha_composite(im)
        w, h = small_w, small_h
        small = back.resize((w, h), Image.LANCZOS).convert("RGB")
        sheet.paste(small.resize((w + 12, h + 12)), (x - 6, y - 6))   # A little more on every side, so that nothing else shows at an edge from far off.
        sheet.paste(small, (x, y))
    s = Sheet("prints", 8, 2048)
    fold, old, grit = s.noise(.9, 2.0), s.noise(1.2, 1.4), s.noise(.03, .5)
    crease = s.scratches(120, 1.6, .012)
    a = np.asarray(sheet, "f4") / 255
    up = lambda m: np.asarray(Image.fromarray(m.astype("f4")).resize((SIDE, SIDE), Image.BICUBIC))[..., None]
    a = a * (1 - up(ease(.55, .8, old)) * np.array([.05, .10, .19])) * (1 + (up(grit) - .5) * .07)
    a = a + (1 - a) * up(crease) * .22
    s.save(out, "prints", np.zeros((2048, 2048, 3)), (fold - .5) * .030 - crease * .006 + (grit - .5) * .002, .50 + .16 * ease(.4, .8, old) + crease * .15)
    Image.fromarray((np.clip(a, 0, 1) * 255).astype("u1")).save(f"{out}/prints-colour.webp", quality=88, method=5)
    Image.open(f"{out}/prints-colour.webp").resize((1500, 1500)).save("/tmp/prints.png") if os.environ.get("LOOK") else None


if __name__ == "__main__":
    main(sys.argv[1])
