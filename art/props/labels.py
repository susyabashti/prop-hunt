"""Everything printed on the packages of the kitchen, drawn here. No real brand, and nothing taken from another game.

`labels.path("soup")` draws a picture once and gives its file. Run `python art/props/labels.py OUT` to look at them all."""
import math
import os
import random
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
FOLDER = os.path.join(tempfile.gettempdir(), f"prop-hunt-labels-{os.getpid()}")
LABELS = {}
INK, CREAM, RED, GOLD, BLUE, GREEN = "#2b1d16", "#f4e8cb", "#b92d22", "#dfa63a", "#24549b", "#1f6145"


def label(w, h):
    def wrap(fn):
        LABELS[fn.__name__] = (fn, w, h)
        return fn
    return wrap


def draw(name):
    """Drawn at twice the size and made smaller, for smooth outlines."""
    fn, w, h = LABELS[name]
    im = Image.new("RGBA", (w * 2, h * 2))
    fn(Pen(im), random.Random(name))
    return im.resize((w, h), Image.LANCZOS)


def path(name):
    os.makedirs(FOLDER, exist_ok=True)
    p = os.path.join(FOLDER, name + ".png")
    if not os.path.exists(p):
        draw(name).save(p)
    return p


class Pen:
    """Drawing in the picture's own pixels, at twice the size."""

    def __init__(self, im):
        self.im, self.d = im, ImageDraw.Draw(im)
        self.w, self.h = im.width // 2, im.height // 2

    @staticmethod
    def _2(pts):
        return [(x * 2, y * 2) for x, y in pts]

    def fill(self, c):
        self.d.rectangle((0, 0, self.im.width, self.im.height), fill=c)

    def rect(self, x0, y0, x1, y1, c=None, r=0, line=None, w=1):
        self.d.rounded_rectangle((x0 * 2, y0 * 2, x1 * 2, y1 * 2), r * 2, fill=c, outline=line, width=int(w * 2))

    def oval(self, x, y, rx, ry, c=None, line=None, w=1):
        self.d.ellipse(((x - rx) * 2, (y - ry) * 2, (x + rx) * 2, (y + ry) * 2), fill=c, outline=line, width=int(w * 2))

    def poly(self, pts, c):
        self.d.polygon(self._2(pts), fill=c)

    def line(self, pts, c, w=2):
        self.d.line(self._2(pts), fill=c, width=int(w * 2), joint="curve")

    def text(self, x, y, t, size, c, font="lilita", edge=0, edge_c=INK, anchor="mm", spread=0):
        f = ImageFont.truetype(os.path.join(ROOT, {"lilita": "content/ui/fonts/lilita-one.ttf", "sans": "content/ui/fonts/nunito-800.ttf",
                                                   "pen": "art/weapons/fonts/PermanentMarker.ttf"}[font]), int(size * 2))
        if spread:
            wide = [f.getlength(ch) + spread * 2 for ch in t]
            at = x * 2 - (sum(wide) - spread * 2) / 2
            for ch, k in zip(t, wide):
                self.d.text((at, y * 2), ch, font=f, fill=c, anchor="lm", stroke_width=int(edge * 2), stroke_fill=edge_c)
                at += k
        else:
            self.d.text((x * 2, y * 2), t, font=f, fill=c, anchor=anchor, stroke_width=int(edge * 2), stroke_fill=edge_c)

    def arc_text(self, x, y, r, t, size, c, middle=-90, step=None, font="lilita", inward=False):
        """Text bent around a circle. `middle` is where its middle stands, in degrees."""
        f = ImageFont.truetype(os.path.join(ROOT, {"lilita": "content/ui/fonts/lilita-one.ttf", "sans": "content/ui/fonts/nunito-800.ttf"}[font]), int(size * 2))
        wide = [f.getlength(ch) * 1.06 for ch in t]
        at = -sum(wide) / 2
        for ch, k in zip(t, wide):
            a = math.radians(middle) + (-1 if inward else 1) * (at + k / 2) / (r * 2)
            tile = Image.new("RGBA", (int(size * 5), int(size * 5)))
            ImageDraw.Draw(tile).text((tile.width / 2, tile.height / 2), ch, font=f, fill=c, anchor="mm")
            tile = tile.rotate(-math.degrees(a) - 90 + (180 if inward else 0), Image.BICUBIC)
            self.im.alpha_composite(tile, (max(0, int((x + r * math.cos(a)) * 2 - tile.width / 2)), max(0, int((y + r * math.sin(a)) * 2 - tile.height / 2))))
            at += k

    def soft(self, x, y, rx, ry, c, blur):
        """A soft patch of colour, for shading a drawing."""
        lay = Image.new("RGBA", self.im.size, c[:7] + "00")
        ImageDraw.Draw(lay).ellipse(((x - rx) * 2, (y - ry) * 2, (x + rx) * 2, (y + ry) * 2), fill=c)
        self.im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur * 2)))

    def barcode(self, x, y, w, h, q):
        self.rect(x, y, x + w, y + h, "#ffffff")
        at = x + w * .06
        while at < x + w * .92:
            k = q.choice((1, 1, 2, 3)) * w / 95
            self.rect(at, y + h * .08, at + k, y + h * .78, "#1b1b1b")
            at += k + q.choice((1, 1, 2)) * w / 95
        self.text(x + w / 2, y + h * .885, " ".join(str(q.randint(0, 9)) for _ in range(11)), h * .15, "#1b1b1b", "sans")

    def facts(self, x, y, w, title, rows, c=INK, paper="#ffffff"):
        h = 34 + 22 * len(rows)
        self.rect(x, y, x + w, y + h, paper, 0, c, 2)
        self.text(x + w / 2, y + 17, title, 21, c, "sans")
        for i, (a, b) in enumerate(rows):
            yy = y + 34 + 22 * i
            self.line([(x + 4, yy), (x + w - 4, yy)], c, 1)
            self.text(x + 8, yy + 11, a, 15, c, "sans", anchor="lm")
            self.text(x + w - 8, yy + 11, b, 15, c, "sans", anchor="rm")

    def lines(self, x, y, w, n, c, q, gap=16, thick=4):
        """Small print that cannot be read."""
        for i in range(n):
            at = x
            end = x + w * (1 if i < n - 1 else .6)
            while at < end - 6:
                k = min(q.uniform(8, 38), end - at)
                self.rect(at, y + i * gap, at + k, y + i * gap + thick, c, 1)
                at += k + 6


# ---------------------------------------------------------------- drawings


def tomato(p, x, y, r):
    p.oval(x, y, r * 1.12, r, "#8e1c14")
    p.oval(x, y - r * .03, r * 1.09, r * .96, "#d23a22")
    p.soft(x - r * .35, y - r * .3, r * .55, r * .42, "#ff8a5ac8", r * .18)
    p.soft(x + r * .4, y + r * .45, r * .6, r * .35, "#7d1710b0", r * .2)
    p.oval(x - r * .45, y - r * .42, r * .16, r * .09, "#ffe3cf")
    for i in range(6):
        a = math.tau * i / 6 + .3
        c, s = math.cos(a), math.sin(a) * .45
        p.poly([(x - s * r * .14, y - r * .82 + c * r * .1), (x + c * r * .62, y - r * .78 + s * r * .7), (x + s * r * .14, y - r * .82 - c * r * .1)], "#2f6f34" if i % 2 else "#4a8f3f")
    p.line([(x, y - r * .8), (x + r * .06, y - r * 1.12)], "#3c6b2c", r * .1)


def leaf_(p, x, y, l, turn, c="#3f8a3c", vein="#b9d79a"):
    a = math.radians(turn)
    u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    at = lambda s, t: (x + u[0] * s * l + v[0] * t * l, y + u[1] * s * l + v[1] * t * l)
    p.poly([at(s / 10, .24 * math.sin(math.pi * (s / 10) ** .8)) for s in range(11)] + [at(s / 10, -.24 * math.sin(math.pi * (s / 10) ** .8)) for s in range(10, -1, -1)], c)
    p.line([at(.03, 0), at(.92, 0)], vein, max(1, l * .022))
    for s in (.25, .42, .6, .75):
        for t in (-1, 1):
            p.line([at(s, 0), at(s + .11, t * .15)], vein, max(1, l * .014))


def berry(p, x, y, r):
    pts = [(x + r * math.sin(t) * (1.0 if math.cos(t) > 0 else .98) * (1 - .22 * max(0, -math.cos(t)) ** 2), y - r * 1.05 * math.cos(t) + (r * .22 if math.cos(t) < -.5 else 0)) for t in [math.tau * i / 40 for i in range(40)]]
    p.poly(pts, "#b3192d")
    p.soft(x - r * .3, y - r * .25, r * .45, r * .5, "#f0566ac0", r * .2)
    for j in range(-3, 4):
        for i in range(-3, 4):
            sx, sy = x + (i + .5 * (j % 2)) * r * .3, y + j * r * .3
            if (sx - x) ** 2 + (sy - y) ** 2 < (r * .78) ** 2:
                p.oval(sx, sy, r * .035, r * .06, "#ffd98a")
    for i in range(7):
        a = math.radians(-160 + i * 23)
        leaf_(p, x, y - r * .85, r * .62, math.degrees(a), "#3f8a3c")


def star_(p, x, y, r, c, n=5, inner=.42, turn=-90):
    p.poly([(x + (r if i % 2 == 0 else r * inner) * math.cos(math.radians(turn) + math.pi * i / n), y + (r if i % 2 == 0 else r * inner) * math.sin(math.radians(turn) + math.pi * i / n)) for i in range(n * 2)], c)


def rat(p, x, y, s, c):
    """The mark of the house: a sitting rat with a long tail, facing right."""
    p.oval(x, y, s * .42, s * .5, c)
    p.oval(x + s * .30, y - s * .46, s * .30, s * .22, c)
    p.poly([(x + s * .42, y - s * .62), (x + s * .78, y - s * .40), (x + s * .42, y - s * .30)], c)
    p.oval(x + s * .10, y - s * .70, s * .16, s * .17, c)
    p.oval(x + s * .30, y + s * .46, s * .28, s * .08, c)
    p.line([(x - s * .30, y + s * .40), (x - s * .75, y + s * .44), (x - s * .95, y + s * .15), (x - s * .80, y - s * .10), (x - s * .62, y + s * .02)], c, s * .07)


def mesas(p, y, w, h, far, near):
    """Red rocks along the ground, wrapping from the left edge to the right."""
    for c, tops in ((far, ((.02, .10, .75), (.24, .07, .5), (.41, .13, .9), (.66, .08, .6), (.86, .09, .8))), (near, ((.13, .08, .45), (.33, .06, .3), (.56, .10, .5), (.77, .07, .38), (.97, .05, .3)))):
        for x, k, t in tops:
            for off in (-1, 0, 1):
                a, b = (x + off - k) * w, (x + off + k) * w
                g = (b - a) * .13
                p.poly([(a - g * 2, y), (a + g * .2, y - h * t * .45), (a + g * .6, y - h * t), (b - g * .6, y - h * t), (b - g * .2, y - h * t * .45), (b + g * 2, y)], c)
        p.rect(0, y - 1, w, y + h * .1, c)


# ---------------------------------------------------------------- the packages


@label(2048, 680)
def soup(p, q):
    W, H = p.w, p.h
    p.fill(RED)
    for x in range(0, W, 32):  # fine stripes top and bottom
        p.rect(x, 0, x + 10, H, "#a92419")
    p.rect(0, 168, W, H - 150, CREAM)
    for y in (160, H - 158):
        p.rect(0, y, W, y + 9, GOLD)
    for y in (180, H - 134 - 34):
        p.rect(0, y, W, y + 3, RED)
    c = W / 2
    p.oval(c, H / 2 + 8, 268, 268, GOLD)
    p.oval(c, H / 2 + 8, 256, 256, GREEN)
    p.oval(c, H / 2 + 8, 240, 240, None, "#8fbf7a", 3)
    p.arc_text(c, H / 2 + 8, 206, "OLD MESA KITCHENS", 40, "#f7e6b4")
    leaf_(p, c - 60, H / 2 + 40, 150, 200)
    leaf_(p, c + 60, H / 2 + 40, 150, -20)
    leaf_(p, c - 20, H / 2 + 60, 130, 160, "#2f7434")
    tomato(p, c, H / 2 - 22, 96)
    p.poly([(c - 330, H - 208), (c + 330, H - 208), (c + 300, H - 164), (c + 330, H - 120), (c - 330, H - 120), (c - 300, H - 164)], INK)
    p.text(c, H - 166, "TOMATO SOUP", 74, "#ffe9b0")
    p.text(c, H - 60, "THICK  AND  HEARTY", 44, "#f7e6b4", "sans", spread=5)
    p.text(c - 560, 84, "OLD MESA", 92, "#f7e6b4", spread=4)
    p.text(c + 560, 84, "OLD MESA", 92, "#f7e6b4", spread=4)
    for s in (-1, 1):  # a second tomato pair at the sides
        x = c + s * 500
        tomato(p, x, H / 2 + 6, 62)
        leaf_(p, x + 40, H / 2 + 40, 90, 25)
        for k in range(3):
            star_(p, x - 60 + k * 60, H / 2 + 128, 15, RED)
    x = 60
    p.facts(x, 205, 230, "IN A BOWL", [("Tomatoes", "nine"), ("Basil", "plenty"), ("Salt", "a pinch"), ("Corks", "none"), ("Energy", "for hours")], INK, "#fff8e6")
    p.text(x + 115, 420, "Heat slowly. Serve", 21, INK, "sans")
    p.text(x + 115, 446, "with a grilled cheese.", 21, INK, "sans")
    p.barcode(W - 270, 215, 200, 150, q)
    p.lines(W - 270, 385, 200, 6, "#6b4a3a", q)
    p.text(W - 170, H - 70, "NET WT 1.2 kg", 34, "#f7e6b4", "sans")


@label(2048, 740)
def milk(p, q):
    """Four sides: front, right, back, left."""
    W, H, s = p.w, p.h, 512
    p.fill("#f6f3ea")
    for k in range(4):
        x = k * s
        # A meadow with a wavy blue sky
        for i, (c, y, a) in enumerate((("#2f66b3", 430, 16), ("#24549b", 456, 20))):
            p.poly([(x, H)] + [(x + t * s / 24, y + a * math.sin(t / 24 * math.tau + i * 1.4)) for t in range(25)] + [(x + s, H)], c)
        if k % 2 == 0:
            c = x + s / 2
            p.text(c, 100, "MEADOW", 104, "#24549b", spread=1)
            p.text(c, 168, "FRESH  EVERY  MORNING", 28, "#c23a2b", "sans", spread=2)
            # A cow looking out
            p.oval(c, 330, 118, 96, "#ffffff", "#2b2b33", 5)
            p.oval(c - 128, 282, 44, 22, "#2b2b33"), p.oval(c + 128, 282, 44, 22, "#ffffff", "#2b2b33", 5)
            for t in (-1, 1):
                p.poly([(c + t * 60, 246), (c + t * 86, 206), (c + t * 94, 262)], "#d9c08a")
            p.oval(c - 62, 296, 52, 50, "#2b2b33")
            p.oval(c, 392, 88, 50, "#efb0a4", "#2b2b33", 5)
            for t in (-1, 1):
                p.oval(c + t * 32, 386, 10, 15, "#8a4038")
                p.oval(c + t * 50, 312, 14, 18, "#ffffff" if t < 0 else "#2b2b33")
                p.oval(c + t * 50, 315, 8, 11, "#2b2b33")
                p.oval(c + t * 50 - 3, 309, 3, 4, "#ffffff")
            p.line([(c - 26, 418), (c, 428), (c + 26, 418)], "#8a4038", 5)
            p.text(c, 560, "MILK", 170, "#ffffff", edge=8, edge_c="#173a70")
            p.text(c, 686, "WHOLE - 10 LITRES", 34, "#dfe9fb", "sans", spread=2)
        elif k == 1:
            p.facts(x + 70, 60, 372, "PER GLASS", [("Calcium", "lots"), ("Protein", "enough"), ("Sugar", "a little"), ("Cream", "on top"), ("Moustache", "guaranteed")], "#24549b")
            p.barcode(x + 126, 258, 260, 140, q)
            for i, t in enumerate(("Shake well.", "Keep in the fridge.", "Close its door.")):
                p.text(x + s / 2, 540 + i * 48, t, 36, "#ffffff", "sans")
        else:
            p.text(x + s / 2, 82, "HAVE YOU SEEN", 46, "#c23a2b")
            p.text(x + s / 2, 128, "THIS TEAPOT?", 46, "#c23a2b")
            p.rect(x + 116, 170, x + 396, 400, "#fbf6e6", 8, "#24549b", 4)
            p.oval(x + 256, 306, 74, 62, "#24549b")
            p.oval(x + 256, 244, 40, 14, "#24549b"), p.oval(x + 256, 226, 10, 10, "#24549b")
            p.line([(x + 322, 320), (x + 352, 290), (x + 362, 262)], "#24549b", 16)
            p.oval(x + 176, 300, 34, 34, None, "#24549b", 11)
            p.text(x + s / 2, 540, "LAST SEEN BESIDE", 40, "#ffffff", "sans")
            p.text(x + s / 2, 590, "THE STOVE. MOVES", 40, "#ffffff", "sans")
            p.text(x + s / 2, 640, "WHEN NOBODY LOOKS.", 40, "#ffffff", "sans")


@label(1024, 360)
def milk_top(p, q):
    p.fill("#24549b")
    for x, y, r in ((120, 110, 46), (262, 240, 34), (904, 110, 46), (762, 240, 34), (70, 270, 26), (954, 270, 26), (300, 70, 24), (724, 70, 24)):  # daisies
        for i in range(9):
            a = math.tau * i / 9
            p.oval(x + r * .66 * math.cos(a), y + r * .66 * math.sin(a), r * .30, r * .30, "#f6f3ea")
        p.oval(x, y, r * .36, r * .36, "#f1b933")
    p.text(512, 320, "OPEN  HERE", 50, "#f6f3ea", "sans", spread=6)


@label(2048, 180)
def biscuits_side(p, q):
    W, H = p.w, p.h
    p.fill("#b02a20")
    mesas(p, H - 20, W, 105, "#cf5a36", "#8d1f18")
    p.rect(0, 0, W, 12, GOLD), p.rect(0, H - 12, W, H, GOLD)
    p.rect(0, 16, W, 19, "#f7e1a0"), p.rect(0, H - 19, W, H - 16, "#f7e1a0")
    for k in range(3):
        x = (k + .5) * W / 3
        p.rect(x - 216, 34, x + 216, H - 34, CREAM, 56, GOLD, 5)
        p.text(x, H / 2 + 3, "SUNDOWN BISCUITS", 44, "#8d1f18")
        x += W / 6
        p.oval(x, H / 2, 46, 46, "#d9983f"), p.oval(x, H / 2, 38, 38, "#eab863")
        for i in range(8):
            a = math.tau * i / 8
            p.oval(x + 26 * math.cos(a), H / 2 + 26 * math.sin(a), 5, 5, "#a86a24")
        p.oval(x, H / 2, 12, 12, "#b92d22")


@label(1024, 1024)
def biscuits_lid(p, q):
    p.fill("#b02a20")
    c = 512
    p.oval(c, c, 496, 496, GOLD), p.oval(c, c, 478, 478, "#8d1f18"), p.oval(c, c, 466, 466, None, "#f0cf7a", 3)
    for i in range(48):
        a = math.tau * i / 48
        p.oval(c + 440 * math.cos(a), c + 440 * math.sin(a), 9, 9, "#f0cf7a")
    p.oval(c, c, 412, 412, "#f1b45a")
    for i in range(11):  # evening sky in rings of colour, with the sun half down
        t = i / 10
        p.oval(c, c + 60, 400 * (1 - t * .75), 400 * (1 - t * .75), (int(240 + 13 * t), int(150 + 70 * t), int(74 + 70 * t)))
    p.oval(c, c + 60, 96, 96, "#fff0bd")
    tile = Image.new("RGBA", p.im.size)
    t = Pen(tile)
    mesas(t, 700, 1024, 200, "#c5532f", "#8d2f1f")
    t.rect(0, 700, 1024, 1024, "#7a2519")
    for i in range(9):
        t.oval(c, 760 + i * 32, 420 - i * 10, 8, "#983422")
    mask = Image.new("L", p.im.size)
    ImageDraw.Draw(mask).ellipse([v * 2 for v in (c - 410, c - 410, c + 410, c + 410)], fill=255)
    clear = Image.new("RGBA", p.im.size)
    p.im.alpha_composite(Image.composite(tile, clear, mask))
    p.oval(c, c, 412, 412, None, GOLD, 9)
    p.arc_text(c, c, 340, "SUNDOWN", 128, "#7a2519")
    p.poly([(200, 716), (824, 716), (790, 770), (824, 824), (200, 824), (234, 770)], CREAM)
    p.text(c, 768, "BUTTER BISCUITS", 74, "#8d1f18")
    p.text(c, 866, "TWICE BAKED, ONCE HIDDEN", 29, "#f7d58f", "sans", spread=1)


@label(1024, 512)
def eggs(p, q):
    p.fill("#f3ead2")
    p.rect(14, 14, 1010, 498, None, 26, RED, 9)
    p.oval(230, 262, 178, 178, "#f1b933")
    for i in range(24):
        a = math.tau * i / 24
        p.poly([(230 + 178 * math.cos(a - .07), 262 + 178 * math.sin(a - .07)), (230 + 214 * math.cos(a), 262 + 214 * math.sin(a)), (230 + 178 * math.cos(a + .07), 262 + 178 * math.sin(a + .07))], "#f1b933")
    # A hen in one line of ink
    p.oval(222, 292, 102, 76, "#8d3a20"), p.oval(306, 210, 46, 46, "#8d3a20")
    p.poly([(270, 190), (342, 236), (300, 320), (200, 300)], "#8d3a20")
    p.poly([(140, 300), (76, 206), (128, 222), (124, 178), (176, 246)], "#6d2a16")
    p.poly([(346, 200), (384, 218), (346, 230)], "#e59a2c")
    for x in (288, 306, 324):
        p.oval(x, 166, 13, 16, "#d1301f")
    p.oval(344, 244, 9, 16, "#d1301f")
    p.oval(316, 204, 8, 8, "#fff"), p.oval(318, 205, 4, 4, INK)
    p.oval(206, 290, 52, 34, "#6d2a16")
    p.line([(200, 366), (196, 404), (178, 410)], "#e59a2c", 8), p.line([(244, 366), (248, 404), (232, 410)], "#e59a2c", 8)
    p.text(702, 150, "SIX", 150, RED)
    p.text(702, 290, "FRESH EGGS", 88, INK)
    p.text(702, 372, "FROM HAPPY HENS", 40, "#6b4a3a", "sans", spread=2)
    p.rect(520, 414, 884, 466, GREEN, 26)
    p.text(702, 440, "HANDLE WITH CARE", 33, "#f7e6b4", "sans")


@label(2048, 512)
def tea(p, q):
    """Four sides of the caddy."""
    p.fill("#1d5a41")
    for k in range(4):
        x = k * 512
        for i in range(-2, 12):  # a quiet pattern of leaves behind everything
            for j in range(6):
                leaf_(p, x + 20 + i * 52 + (j % 2) * 26, 30 + j * 92, 40, -60 if (i + j) % 2 else -120, "#236a4c", "#2f7a59")
        p.rect(x + 22, 14, x + 490, 498, None, 20, GOLD, 6)
        p.rect(x + 34, 26, x + 478, 486, None, 14, "#f0cf7a", 2)
        c = x + 256
        for sx in (-1, 1):
            for sy in (-1, 1):
                star_(p, c + sx * 196, 256 + sy * 204, 13, GOLD, 4, .3)
        if k % 2 == 0:
            p.oval(c, 256, 168, 196, GOLD), p.oval(c, 256, 158, 186, CREAM), p.oval(c, 256, 148, 176, None, "#1d5a41", 2)
            for i, (r, col) in enumerate(((76, "#c9425a"), (56, "#de6a7d"), (36, "#ee99a2"), (17, "#c9425a"))):  # the desert rose
                n = 7 - i
                for j in range(n):
                    a = math.tau * j / n + i * .5
                    p.oval(c + r * .55 * math.cos(a), 226 + r * .55 * math.sin(a), r * .56, r * .5, col, "#9c2b42", 1.5)
            p.oval(c, 226, 12, 11, "#f3c14a")
            for a in (28, 152, 60, 120):
                leaf_(p, c + 40 * math.cos(math.radians(a)), 226 + 50 * math.sin(math.radians(a)), 62, a)
            p.text(c, 346, "DESERT ROSE", 45, "#1d5a41")
            p.text(c, 388, "TEA", 50, "#b92d22", spread=8)
        else:
            p.oval(c, 190, 116, 116, GOLD), p.oval(c, 190, 108, 108, "#1d5a41")
            rat(p, c - 6, 206, 96, "#f0cf7a")
            p.text(c, 352, "FIVE MINUTES", 40, "#f0cf7a")
            p.text(c, 396, "IN THE POT, NO MORE", 28, "#f0cf7a", "sans")


@label(1024, 512)
def jam(p, q):
    """Twice around the jar, so that one side always shows."""
    for k in range(2):
        x = k * 512
        p.rect(x + 40, 40, x + 472, 472, "#fbf2dc", 44, "#b3192d", 7)
        p.rect(x + 56, 56, x + 456, 456, None, 32, "#b3192d", 2)
        for i in range(0, 400, 50):  # a checked cloth along the foot
            for j in range(2):
                p.rect(x + 56 + i, 396 + j * 25, x + 81 + i, 421 + j * 25, "#d9576a" if j == 0 else "#f0b7bd")
                p.rect(x + 81 + i, 396 + j * 25, x + 106 + i, 421 + j * 25, "#f0b7bd" if j == 0 else "#fbf2dc")
        berry(p, x + 206, 190, 62), berry(p, x + 312, 204, 52)
        p.text(x + 256, 322, "STRAWBERRY", 62, "#8f1225")
        p.text(x + 256, 368, "grandma's no. 7", 36, "#3a5f2f", "pen")


@label(512, 512)
def gingham(p, q):
    p.fill("#c62f3a")
    for i in range(0, 512, 64):
        for j in range(0, 512, 64):
            a, b = (i // 64) % 2, (j // 64) % 2
            p.rect(i, j, i + 63, j + 63, ("#fbf2e6", "#e58d90", "#c62f3a")[a + b])
    for i in range(0, 512, 8):
        p.line([(i, 0), (i, 512)], "#ffffff18", 1), p.line([(0, i), (512, i)], "#00000012", 1)


@label(1024, 420)
def salt(p, q):
    for k in range(2):
        c = 256 + k * 512
        p.text(c, 160, "SALT", 190, BLUE)
        p.line([(c - 170, 268), (c - 60, 268)], BLUE, 5), p.line([(c + 60, 268), (c + 170, 268)], BLUE, 5)
        star_(p, c, 268, 26, BLUE, 6, .55)
    for y in (346, 372):
        p.rect(0, y, 1024, y + 12, BLUE)
    p.rect(0, 30, 1024, 36, BLUE)


@label(1024, 560)
def pop(p, q):
    W, H = p.w, p.h
    p.fill("#e8741c")
    for i in range(13):  # rays
        x = i * W / 12
        p.poly([(x, 0), (x + 46, 0), (x + 46 - 90, H), (x - 90, H)], "#f08a2c")
    p.rect(0, 0, W, 26, "#fff3d6"), p.rect(0, H - 26, W, H, "#2a6f77")
    for k in range(2):
        c = 256 + k * 512
        p.oval(c, 288, 200, 200, "#fff3d6"), p.oval(c, 288, 188, 188, "#2a6f77")
        p.oval(c, 288, 120, 120, "#f5a53a"), p.oval(c, 288, 108, 108, "#ffd68a")
        for i in range(9):
            a = math.tau * i / 9
            p.poly([(c + 14 * math.cos(a), 288 + 14 * math.sin(a)), (c + 98 * math.cos(a + .27), 288 + 98 * math.sin(a + .27)), (c + 103 * math.cos(a), 288 + 103 * math.sin(a)), (c + 98 * math.cos(a - .27), 288 + 98 * math.sin(a - .27))], "#ee8a25")
        p.arc_text(c, 288, 153, "ORANGE", 50, "#fff3d6")
        p.arc_text(c, 288, 153, "REAL  BUBBLES", 25, "#ffd68a", 90, font="sans", inward=True)
        p.text(c, 290, "POP!", 132, "#fff", edge=10, edge_c="#b3401a")
    for i in range(26):
        x, y, r = q.uniform(0, W), q.uniform(40, H - 40), q.uniform(3, 9)
        p.oval(x, y, r, r, None, "#ffd68a", 2)
    p.barcode(474, 420, 96, 76, q)


@label(1024, 440)
def yoghurt(p, q):
    p.fill("#fbf7f0")
    p.poly([(0, 440)] + [(x, 270 + 26 * math.sin(x / 1024 * math.tau * 4)) for x in range(0, 1025, 16)] + [(1024, 440)], "#e58aa2")
    p.poly([(0, 440)] + [(x, 316 + 22 * math.sin(x / 1024 * math.tau * 4 + 1.5)) for x in range(0, 1025, 16)] + [(1024, 440)], "#cf5676")
    for k in range(2):
        c = 256 + k * 512
        p.text(c, 78, "CLOUD", 104, "#b5304f", spread=2)
        p.text(c, 146, "strawberry yoghurt", 40, "#5a7f3c", "pen")
        berry(p, c - 88, 272, 60), berry(p, c + 78, 284, 68), berry(p, c - 4, 318, 58)
        p.text(c + 256, 210, "TOP  SHELF", 34, "#b5304f", "sans") if k == 0 else p.barcode(16, 130, 130, 92, q)


@label(512, 512)
def yoghurt_lid(p, q):
    p.fill("#d6d3cf")
    p.oval(256, 256, 236, 236, "#cf5676"), p.oval(256, 256, 214, 214, "#fbf7f0")
    berry(p, 256, 214, 84)
    p.text(256, 368, "CLOUD", 72, "#b5304f")
    p.arc_text(256, 256, 190, "PEEL ME", 34, "#cf5676")


@label(1024, 600)
def matches(p, q):
    p.fill("#e2ae2c")
    p.rect(20, 20, 1004, 580, None, 10, "#8d1f18", 12), p.rect(42, 42, 982, 558, "#f3d680", 4, "#8d1f18", 3)
    for i in range(28):
        a = math.tau * i / 28
        p.poly([(512, 340), (512 + 900 * math.cos(a - .05), 340 + 900 * math.sin(a - .05)), (512 + 900 * math.cos(a + .05), 340 + 900 * math.sin(a + .05))], "#edbf4c")
    p.rect(0, 0, 1024, 20, "#e2ae2c"), p.rect(0, 580, 1024, 600, "#e2ae2c"), p.rect(0, 0, 20, 600, "#e2ae2c"), p.rect(1004, 0, 1024, 600, "#e2ae2c")
    p.rect(20, 20, 1004, 580, None, 10, "#8d1f18", 12)
    # A match burning before the setting sun
    p.oval(512, 340, 150, 150, "#c8432a")
    p.rect(496, 250, 528, 520, "#e9cfa0", 4, "#7a4a24", 4)
    for s, c in ((1.0, "#8d1f18"), (.82, "#ee7a26"), (.5, "#ffe08a")):
        p.poly([(512 + s * 62 * math.sin(t) * (1 - .55 * max(0, math.cos(t))), 226 - s * (78 * math.cos(t) + 34 * max(0, math.cos(t)) ** 3)) for t in [math.tau * i / 40 for i in range(40)]], c)
    p.text(250, 180, "RED", 128, "#8d1f18"), p.text(774, 180, "ROCK", 128, "#8d1f18")
    p.text(230, 430, "SAFETY", 78, "#8d1f18"), p.text(790, 430, "MATCHES", 78, "#8d1f18")
    p.text(230, 500, "FORTY  STICKS", 32, INK, "sans"), p.text(790, 500, "STRIKE  GENTLY", 32, INK, "sans")


@label(512, 512)
def cork(p, q):
    """Burnt into the cork, on both sides."""
    burnt = "#4a2413"
    for c in (128, 384):
        rat(p, c - 4, 150, 78, burnt)
        p.text(c, 268, "OLD MESA", 40, burnt)
        p.text(c, 312, "CELLARS", 34, burnt)
        p.line([(c - 80, 344), (c + 80, 344)], burnt, 3)
        p.text(c, 380, "1999", 52, burnt)


@label(1024, 256)
def caps(p, q):
    """Three tops: cola, gold and blue."""
    for k, (c, t, ring_) in enumerate(((RED, "MESA", CREAM), ("#d9a02e", "POP!", "#8d1f18"), (BLUE, "FIZZ", CREAM), (GREEN, "ROOT", CREAM))):
        x = 128 + k * 256
        p.rect(k * 256, 0, k * 256 + 256, 256, c)
        p.oval(x, 128, 106, 106, None, ring_, 7)
        p.text(x, 122, t, 76, ring_)
        for i in (-1, 0, 1):
            star_(p, x + i * 34, 182, 12, ring_)


# ---------------------------------------------------------------- Halfway Airways (Frozen Layover)

TEAL, NIGHT, SKY = "#1f7f86", "#22355c", "#8fc7d6"


def halfway(p, x, y, r, words=True):
    """The airline's emblem: a sun and a moon that share one face, because the flight is always half done."""
    p.oval(x, y, r, r, CREAM), p.oval(x, y, r * .95, r * .95, TEAL)
    k = r * (.60 if words else .84)
    p.oval(x, y, k * 1.06, k * 1.06, CREAM)
    left = Image.new("RGBA", p.im.size)
    t = Pen(left)
    t.oval(x, y, k, k, "#f0b23a")
    for i in range(24):
        a = math.tau * i / 24
        c, s, w = math.cos(a), math.sin(a), .10
        t.poly([(x + math.cos(a - w) * k * .60, y + math.sin(a - w) * k * .60), (x + c * k * .94, y + s * k * .94), (x + math.cos(a + w) * k * .60, y + math.sin(a + w) * k * .60)], "#c8402f")
    t.oval(x, y, k * .56, k * .56, "#f9d873")
    right = Image.new("RGBA", p.im.size)
    t = Pen(right)
    t.oval(x, y, k, k, NIGHT)
    t.oval(x, y, k * .56, k * .56, "#f3ead0")
    for a, d, z in ((-60, .78, .07), (-25, .74, .05), (8, .82, .08), (38, .75, .05), (66, .80, .06)):
        star_(t, x + math.cos(math.radians(a)) * d * k, y + math.sin(math.radians(a)) * d * k, z * k, "#f9e7a8", 4, .35)
    for dx, dy, z in ((.22, -.22, .09), (.36, .12, .07), (.16, .30, .06)):
        t.oval(x + dx * k, y + dy * k, z * k, z * k, "#d8cba6")
    mask = Image.new("L", p.im.size)
    ImageDraw.Draw(mask).rectangle((0, 0, int(x * 2), p.im.height), fill=255)
    p.im.alpha_composite(Image.composite(left, right, mask))
    p.line([(x, y - k), (x, y + k)], CREAM, r * .025)
    p.oval(x - k * .20, y - k * .06, k * .045, k * .07, INK)
    p.line([(x + k * .13, y - k * .05), (x + k * .20, y - k * .01), (x + k * .27, y - k * .05)], INK, k * .035)
    p.line([(x + math.cos(math.radians(a)) * k * .24, y + k * .08 + math.sin(math.radians(a)) * k * .16) for a in range(20, 161, 10)], INK, k * .035)
    if words:
        p.arc_text(x, y, r * .785, "HALFWAY", r * .24, CREAM)
        p.arc_text(x, y, r * .785, "AIRWAYS", r * .24, CREAM, middle=90, inward=True)


@label(512, 512)
def halfway_emblem(p, q):
    halfway(p, 256, 256, 250)


@label(1024, 1024)
def trunk_stickers(p, q):
    halfway(p, 250, 250, 190)
    p.rect(560, 90, 950, 350, "#f1e3bd", 14), p.rect(576, 106, 934, 334, "#d9694a", 6)
    p.poly([(576, 334), (680, 170), (745, 250), (815, 140), (934, 334)], "#f6f3ea")
    p.poly([(745, 250), (815, 140), (934, 334), (790, 334)], "#b9d3dc")
    p.text(755, 306, "MOUNT NEARLY", 40, NIGHT)
    p.oval(280, 730, 185, 120, "#f1e3bd"), p.oval(280, 730, 172, 108, NIGHT)
    p.text(280, 690, "GRAND HOTEL", 40, "#f0cf7a"), p.text(280, 740, "ELSEWHERE", 52, CREAM), star_(p, 280, 795, 20, "#f0cf7a")
    p.poly([(590, 560), (960, 560), (915, 700), (960, 840), (590, 840), (635, 700)], "#1f6145")
    p.text(775, 660, "PORT MAYBE", 52, CREAM), p.text(775, 730, "BY SEA OR SO", 30, "#f0cf7a", "sans")
    p.lines(700, 770, 150, 2, "#a8c7b2", q)


@label(1024, 768)
def fuel_marks(p, q):
    p.text(512, 170, "HALFWAY FIELD", 104, INK, "sans", spread=2)
    p.rect(90, 262, 934, 278, INK)
    p.text(512, 410, "AVIATION SPIRIT", 92, INK, "sans"), p.text(512, 560, "100", 200, "#a5281d", "sans")
    p.text(512, 705, "KEEP WARM  -  KEEP FLAMES AWAY", 42, INK, "sans")


@label(1024, 512)
def radio_dial(p, q):
    p.fill("#17201c"), p.rect(14, 14, 1010, 498, None, 20, "#c9b98a", 5)
    p.rect(60, 70, 964, 330, "#f2dc9a", 16)
    for i in range(41):
        x = 100 + i * 20.6
        p.line([(x, 170), (x, 230 if i % 5 else 262)], INK, 4 if i % 5 else 6)
        if i % 5 == 0:
            p.text(x, 124, str(30 + i // 5 * 10), 40, INK, "sans")
    p.line([(100, 170), (924, 170)], INK, 4)
    p.line([(612, 84), (612, 316)], "#c8301f", 8)
    p.text(512, 298, "MEGACYCLES", 30, "#7a5a2a", "sans", spread=5)
    p.text(512, 420, "CAN ANYBODY HEAR US?", 50, "#e9d9a8", "sans")


@label(1024, 1024)
def compass_card(p, q):
    c = 512
    p.fill("#1c222b"), p.oval(c, c, 505, 505, "#f4ead0"), p.oval(c, c, 470, 470, None, INK, 5), p.oval(c, c, 392, 392, None, INK, 4)
    for i in range(72):
        a = math.tau * i / 72
        r0 = 392 if i % 2 == 0 else 430
        p.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + 470 * math.sin(a), c - 470 * math.cos(a))], INK, 7 if i % 6 == 0 else 3)
    for k, (n, col) in enumerate((("NE", NIGHT), ("SE", NIGHT), ("SW", NIGHT), ("NW", NIGHT))):
        a = math.radians(45 + 90 * k)
        for s, cc in ((1, NIGHT), (-1, SKY)):
            p.poly([(c, c), (c + 250 * math.sin(a), c - 250 * math.cos(a)), (c + 95 * math.sin(a + s * .785), c - 95 * math.cos(a + s * .785))], cc)
    for k in range(4):
        a = math.radians(90 * k)
        for s, cc in ((1, "#a5281d"), (-1, "#e8826a")):
            p.poly([(c, c), (c + 320 * math.sin(a), c - 320 * math.cos(a)), (c + 90 * math.sin(a + s * .785), c - 90 * math.cos(a + s * .785))], cc)
        p.text(c + 356 * math.sin(a), c - 356 * math.cos(a), "NESW"[k], 74, INK, edge=5, edge_c="#f4ead0")


@label(2048, 512)
def hat_side(p, q):
    p.fill("#d7788c")
    for i in range(32):
        p.rect(i * 64, 0, i * 64 + 32, 512, "#f6e6d2")
    for x in (512, 1536):
        p.oval(x + 512 - 512, 270, 330, 165, "#f6e6d2", "#a9324c", 8), p.oval(x, 270, 306, 141, None, "#a9324c", 3)
        p.text(x, 240, "MOONLIGHT", 94, "#a9324c"), p.text(x, 330, "HATS FOR LONG FLIGHTS", 38, NIGHT, "sans")


@label(512, 256)
def rip_tag(p, q):
    p.fill("#f1e3bd"), p.rect(8, 8, 504, 248, None, 6, "#a5281d", 6)
    p.text(256, 78, "PULL ONCE", 70, "#a5281d", "sans"), p.text(256, 140, "PACKED ON A MONDAY", 32, INK, "sans")
    p.lines(70, 180, 370, 2, "#7a6a50", q, 24, 6)


@label(1024, 256)
def globe_plate(p, q):
    p.fill("#d9a441"), p.rect(14, 14, 1010, 242, None, 20, INK, 6)
    p.text(512, 95, "GREETINGS FROM", 66, INK, "sans"), p.text(512, 178, "THE ICE CAVE", 88, INK)


@label(1024, 1024)
def flight_plan(p, q):
    """A flight map: the paper aeroplane is folded from it."""
    p.fill("#fbf6e6")
    for i in range(1, 16):
        p.line([(i * 64, 0), (i * 64, 1024)], "#c9dde2", 2), p.line([(0, i * 64), (1024, i * 64)], "#c9dde2", 2)
    for y, h, col in ((250, 70, "#bcd6b0"), (640, 100, "#bcd6b0"), (880, 60, "#bcd6b0")):
        p.poly([(x, y + h * math.sin(x * .011 + y) + 22 * math.sin(x * .043)) for x in range(0, 1025, 32)] + [(x, y + 150 + h * .6 * math.sin(x * .013 + y * 2)) for x in range(1024, -1, -32)], col)
    pts = [(90 + i * 21, 900 - i * 19 + 90 * math.sin(i * .16)) for i in range(41)]
    for a, b in list(zip(pts, pts[1:]))[::2]:
        p.line([a, b], "#c8301f", 12)
    x, y = pts[20]
    p.line([(x - 34, y - 34), (x + 34, y + 34)], "#c8301f", 14), p.line([(x - 34, y + 34), (x + 34, y - 34)], "#c8301f", 14)
    p.text(x + 60, y + 70, "WE ARE HERE", 54, "#24549b", "pen", anchor="lm")


if __name__ == "__main__":
    os.makedirs(sys.argv[1], exist_ok=True)
    for n in LABELS:
        draw(n).save(os.path.join(sys.argv[1], n + ".png"))
