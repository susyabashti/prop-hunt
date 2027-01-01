"""Draw the finish artwork: python patterns.py [name ...]

Every pattern is original vector art, 2048 x 1024, and repeats left to right. Finishes project
it onto the side of a weapon. Written to build/patterns/<name>.svg and .png.
"""
import math
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build/patterns")
W, H = 2048, 1024
INK = "#231a2b"
FONTS = [os.path.join(HERE, "fonts", f) for f in ("PermanentMarker.ttf", "LilitaOne.ttf")]


def path(pts, close=True):
    return "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + ("Z" if close else "")


def smooth(pts, close=False):
    """Catmull-Rom through points, as an SVG cubic path."""
    p = [tuple(map(float, q)) for q in pts]
    n = len(p)
    g = (lambda i: p[i % n]) if close else (lambda i: p[min(max(i, 0), n - 1)])
    d = f"M{p[0][0]:.1f},{p[0][1]:.1f}"
    for i in range(n if close else n - 1):
        a, b, c, e = g(i - 1), g(i), g(i + 1), g(i + 2)
        d += (f"C{b[0] + (c[0] - a[0]) / 6:.1f},{b[1] + (c[1] - a[1]) / 6:.1f} "
              f"{c[0] - (e[0] - b[0]) / 6:.1f},{c[1] - (e[1] - b[1]) / 6:.1f} {c[0]:.1f},{c[1]:.1f}")
    return d + ("Z" if close else "")


def el(d, fill="none", stroke=None, sw=0, extra=""):
    s = f' stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"' if stroke else ""
    return f'<path d="{d}" fill="{fill}"{s} {extra}/>'


def circ(x, y, r, fill, stroke=None, sw=0):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}"{s}/>'


def wrap(body):
    """Repeat across the seam so the art tiles left to right."""
    return "".join(f'<g transform="translate({dx} 0)">{body}</g>' for dx in (-W, 0, W))


# ------------------------------------------------------------------------------------ Kraken
def walk(x, y, ang, length, bend, n=70):
    """A curve that starts at an angle and curls more and more. bend(t) is turn per pixel."""
    pts, ds = [(x, y)], length / n
    a = math.radians(ang)
    for i in range(n):
        a += bend(i / n) * ds
        x += math.cos(a) * ds; y += math.sin(a) * ds
        pts.append((x, y))
    return np.array(pts)


def tentacle(p, w0, side, cols, w1=7):
    d = np.gradient(p, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
    nn = np.stack([-d[:, 1], d[:, 0]], 1) * side
    t = np.linspace(0, 1, len(p))
    w = (w0 * (1 - t) ** .8 + w1)[:, None]
    a, b = p + nn * w, p - nn * w
    base, dark, light, cup = cols
    tip = [tuple(p[-1] + d[-1] * w1 * 1.4)]
    out = el(smooth([*map(tuple, a[::3]), *tip, *map(tuple, b[::-1][::3])], False) + "Z", base, INK, 11)
    out += el(smooth([*map(tuple, (p - nn * w * .30)[:-2:3]), *map(tuple, (p - nn * w * .93)[:-2][::-1][::3])]) + "Z", dark)
    out += el(smooth([*map(tuple, (p + nn * w * .30)[:-2:3]), *map(tuple, (p + nn * w * .95)[:-2][::-1][::3])]) + "Z", light)
    out += el(smooth(list(map(tuple, (p - nn * w * .05)[3:-14:4]))), stroke="#ffffff", sw=max(4, w0 * .07), extra='opacity=".35"')
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    pos = 14.0
    while pos < s[-1] * .97:
        i = int(np.searchsorted(s, pos)); i = min(i, len(p) - 1)
        r = float(w[i, 0]) * .30
        q = p[i] + nn[i] * w[i] * .64
        out += circ(q[0], q[1], r, cup, INK, max(2, r * .22)) + circ(q[0], q[1], r * .45, dark)
        pos += max(r * 2.35, 7)
    return out


def kraken():
    random.seed(4)
    s = f'<rect width="{W}" height="{H}" fill="#0f4f63"/>'
    # rolling scale-like waves, darker with depth
    tones = [("#2aa39a", "#7fd6c2"), ("#1f8f93", "#5fc2b6"), ("#177786", "#46a7a6"), ("#126073", "#33898f"), ("#0f4f63", "#256f7d")]
    waves = ""
    rows = 9
    for r in range(rows):
        y = 60 + r * 128
        base, line = tones[min(4, r // 2)]
        for i in range(-1, 10):
            x = i * 256 + (128 if r % 2 else 0)
            for k, (rad, f) in enumerate(((150, base), (112, line), (98, base), (62, line), (50, base))):
                waves += circ(x, y + 60, rad, f, INK if k == 0 else None, 6 if k == 0 else 0)
    s += waves
    for _ in range(60):
        x, y, r = random.uniform(0, W), random.uniform(0, H), random.uniform(5, 17)
        s += circ(x, y, r, "none", "#dff5e6", 4) + circ(x - r * .3, y - r * .3, r * .2, "#dff5e6")
    cols = ("#ee5a3c", "#b93430", "#ff8a5b", "#ffe3bd")
    back = ("#c9433a", "#8f2a34", "#e0644a", "#f3cfa8")
    cx, cy = 1040, 430
    g = ""
    for x, y, a, L, b, sd, w in ((cx - 60, cy + 90, 200, 900, lambda t: .0012 + .02 * t ** 4, 1, 62), (cx + 90, cy + 80, -18, 900, lambda t: -.0012 - .02 * t ** 4, -1, 62),
                                 (cx - 20, cy + 60, 150, 820, lambda t: -.0022 - .02 * t ** 4, -1, 56), (cx + 60, cy + 70, 34, 860, lambda t: .0014 + .022 * t ** 4, 1, 56)):
        g += tentacle(walk(x, y, a, L, b), w, sd, back)
    # mantle
    man = [(cx - 40, cy + 120), (cx - 190, cy + 20), (cx - 230, cy - 130), (cx - 150, cy - 280), (cx + 10, cy - 345), (cx + 170, cy - 290), (cx + 250, cy - 140), (cx + 215, cy + 20), (cx + 90, cy + 130)]
    g += el(smooth(man, True), "#ee5a3c", INK, 13)
    g += el(smooth([(cx + 90, cy + 118), (cx + 200, cy + 14), (cx + 236, cy - 140), (cx + 165, cy - 276), (cx + 60, cy - 325), (cx + 130, cy - 180), (cx + 110, cy - 20)], True), "#b93430")
    g += el(smooth([(cx - 206, cy - 110), (cx - 140, cy - 258), (cx - 10, cy - 322), (cx - 80, cy - 240), (cx - 150, cy - 120)], True), "#ff9a68")
    for x, y, r in ((-70, -230, 24), (-20, -270, 15), (-120, -170, 16), (60, -240, 20), (10, -205, 13), (110, -190, 14)):
        g += circ(cx + x, cy + y, r, "#ffc27a", "#b93430", 5)
    for sx in (-1, 1):
        ex, ey = cx + 8 + sx * 96, cy - 56
        g += f'<ellipse cx="{ex}" cy="{ey}" rx="70" ry="62" fill="#ffd34d" stroke="{INK}" stroke-width="12"/>'
        g += f'<ellipse cx="{ex}" cy="{ey + 8}" rx="50" ry="42" fill="#ffa81f"/><ellipse cx="{ex + sx * -6}" cy="{ey}" rx="15" ry="42" fill="{INK}"/>'
        g += circ(ex - 22, ey - 22, 13, "#fff8e2")
        g += el(smooth([(ex - sx * 92, ey + 4), (ex - sx * 40, ey - 40), (ex + sx * 30, ey - 80), (ex + sx * 92, ey - 88), (ex + sx * 70, ey - 118), (ex - sx * 40, ey - 84), (ex - sx * 100, ey - 40)], True), "#b93430", INK, 10)
    for x, y, a, L, b, sd, w in ((cx - 110, cy + 60, 178, 1000, lambda t: -.0007 + .024 * t ** 5, 1, 70), (cx + 130, cy + 60, 6, 1000, lambda t: .0008 - .024 * t ** 5, -1, 70),
                                 (cx - 60, cy + 100, 118, 760, lambda t: .0014 + .022 * t ** 4, 1, 60), (cx + 80, cy + 100, 64, 760, lambda t: -.0016 - .022 * t ** 4, -1, 60),
                                 (cx + 10, cy + 110, 92, 640, lambda t: .003 * math.sin(6 * t) + .02 * t ** 5, 1, 52)):
        g += tentacle(walk(x, y, a, L, b), w, sd, cols)
    g += el(smooth([(cx - 60, cy + 40), (cx + 8, cy + 66), (cx + 80, cy + 40)]), stroke=INK, sw=11)
    return s + wrap(g)


# --------------------------------------------------------------------------------- Plaza tile
def tile():
    cob, cre, ter, sun, tea, ink = "#2459bd", "#fbf1dc", "#d2603a", "#ffc23c", "#1f8f88", "#173a7e"
    T = 128
    def petal(n, r0, r1, w, f, off=0):
        o = ""
        for i in range(n):
            a = 360 / n * i + off
            o += f'<g transform="rotate({a})"><path d="M0,{-r0} C{w},{-(r0 + (r1 - r0) * .35)} {w},{-(r0 + (r1 - r0) * .75)} 0,{-r1} C{-w},{-(r0 + (r1 - r0) * .75)} {-w},{-(r0 + (r1 - r0) * .35)} 0,{-r0}Z" fill="{f}"/></g>'
        return o
    def a():
        o = f'<rect x="-64" y="-64" width="128" height="128" fill="{cre}"/>'
        for q in range(4):
            o += f'<g transform="rotate({q * 90})"><path d="M-64,-64 H-20 A44,44 0 0 1 -64,-20Z" fill="{cob}"/><path d="M-64,-64 H-34 A30,30 0 0 1 -64,-34Z" fill="{sun}"/><path d="M-64,-64 H-46 A18,18 0 0 1 -64,-46Z" fill="{ter}"/></g>'
        return o + petal(8, 8, 50, 13, cob) + petal(8, 8, 40, 7, tea, 22.5) + circ(0, 0, 13, sun, cob, 5)
    def b():
        o = f'<rect x="-64" y="-64" width="128" height="128" fill="{cob}"/>'
        o += f'<path d="M0,-64 L64,0 L0,64 L-64,0Z" fill="{cre}"/><path d="M0,-50 L50,0 L0,50 L-50,0Z" fill="{ter}"/><path d="M0,-41 L41,0 L0,41 L-41,0Z" fill="{cre}"/>'
        o += petal(4, 4, 36, 14, cob) + petal(4, 6, 24, 8, sun, 45) + circ(0, 0, 8, ter)
        for q in range(4):
            o += f'<g transform="rotate({q * 90}) translate(-46 -46)">' + petal(4, 2, 15, 6, sun, 45) + circ(0, 0, 4, cre) + '</g>'
        return o
    s = f'<rect width="{W}" height="{H}" fill="#e9dcc2"/>'
    ga, gb = a(), b()
    for y in range(8):
        for x in range(16):
            s += f'<g transform="translate({x * T + 64} {y * T + 64}) scale(.965)">{ga if (x + y) % 2 else gb}</g>'
    return s


# --------------------------------------------------------------------------------- Clockmaker
def gear(cx, cy, r, n, rot=0, tooth=.13, spokes=5, sw=5, fill="none", col="#eaf4ff"):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n + rot
        q = 2 * math.pi / n
        for da, rr in ((-.27, 1 - tooth), (-.17, 1), (.17, 1), (.27, 1 - tooth)):
            pts.append((cx + r * rr * math.cos(a + da * q), cy + r * rr * math.sin(a + da * q)))
    o = el(path(pts), fill, col, sw)
    o += circ(cx, cy, r * .72, "none", col, sw * .7) + circ(cx, cy, r * .24, "none", col, sw) + circ(cx, cy, r * .1, "none", col, sw * .7)
    for i in range(spokes):
        a = 2 * math.pi * i / spokes + rot
        for off in (-.07, .07):
            nx, ny = -math.sin(a) * r * off, math.cos(a) * r * off
            o += el(f"M{cx + math.cos(a) * r * .24 + nx:.1f},{cy + math.sin(a) * r * .24 + ny:.1f}L{cx + math.cos(a) * r * .71 + nx:.1f},{cy + math.sin(a) * r * .71 + ny:.1f}", stroke=col, sw=sw * .7)
    return o


def clockmaker():
    random.seed(11)
    s = f'<rect width="{W}" height="{H}" fill="#1f4fa8"/>'
    for _ in range(26):
        x, y, r = random.uniform(0, W), random.uniform(0, H), random.uniform(120, 330)
        s += wrap(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="{random.choice(["#2b63c6", "#17408c"])}" opacity=".22"/>')
    for i in range(0, W, 32):
        s += el(f"M{i},0V{H}", stroke="#9cc0f5", sw=3 if i % 128 == 0 else 1.2, extra='opacity=".35"')
    for i in range(0, H, 32):
        s += el(f"M0,{i}H{W}", stroke="#9cc0f5", sw=3 if i % 128 == 0 else 1.2, extra='opacity=".35"')
    w = "#f3f8ff"; gold = "#ffc23c"
    F = "#1d4a9f"
    g = gear(1010, 470, 262, 28, 0, .11, 6, 8, F) + gear(1010, 470, 130, 16, .1, .14, 0, 6, F, gold)
    g += gear(1376, 332, 150, 16, .12, .15, 5, 7, F) + gear(660, 640, 158, 17, .06, .15, 5, 7, F) + gear(520, 372, 122, 13, .2, .17, 4, 7, F)
    g += gear(1640, 560, 214, 23, .03, .12, 6, 8, F) + gear(260, 610, 200, 22, .1, .12, 6, 8, F) + gear(1330, 760, 170, 18, 0, .14, 5, 7, F)
    g += gear(150, 210, 150, 16, .1, .15, 5, 7, F) + gear(1880, 210, 138, 15, .2, .16, 4, 7, F) + gear(900, 900, 120, 13, .1, .16, 4, 6, F) + gear(1920, 860, 130, 14, .2, .16, 5, 6, F) + gear(520, 930, 100, 12, .1, .17, 4, 6, F)
    g += gear(800, 120, 108, 12, .1, .17, 4, 6, F) + gear(1130, 90, 84, 10, .1, .19, 4, 6, F)
    # clock hands and dimension marks in brass
    g += el("M1010,470L1010,262M1010,470L1150,560", stroke=gold, sw=16) + circ(1010, 470, 22, gold, F, 6)
    for x, y, r in ((1010, 470, 300), (1640, 560, 250), (260, 610, 236)):
        g += f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{gold}" stroke-width="5" stroke-dasharray="26 16"/>'
        for k in range(12):
            a = math.pi / 6 * k
            g += el(f"M{x + (r - 14) * math.cos(a):.0f},{y + (r - 14) * math.sin(a):.0f}L{x + (r + 14) * math.cos(a):.0f},{y + (r + 14) * math.sin(a):.0f}", stroke=gold, sw=7)
    for x0, x1, y in ((746, 1274, 806), (1426, 1854, 806), (60, 460, 860), (1226, 1526, 160)):
        g += el(f"M{x0},{y}H{x1}M{x0},{y - 26}V{y + 26}M{x1},{y - 26}V{y + 26}M{x0 + 26},{y - 13}L{x0},{y}L{x0 + 26},{y + 13}M{x1 - 26},{y - 13}L{x1},{y}L{x1 - 26},{y + 13}", stroke=w, sw=5)
    return s + wrap(g)


# ------------------------------------------------------------------------------ Lantern Dragon
def cloud(x, y, k, col, line):
    o = ""
    for dx, dy, r in ((-70, 10, 44), (0, -14, 62), (72, 8, 46), (124, 26, 30), (-122, 28, 28)):
        o += circ(x + dx * k, y + dy * k, r * k, col, line, 7)
    o += f'<rect x="{x - 128 * k}" y="{y + 10 * k}" width="{256 * k}" height="{46 * k}" rx="{23 * k}" fill="{col}"/>'
    for dx, dy, r, f in ((0, -6, 34, 1), (-68, 16, 22, -1), (70, 16, 24, 1)):
        pts = [(x + dx * k + r * k * (1 - t * .8) * math.cos(f * t * 8), y + dy * k + r * k * (1 - t * .8) * math.sin(f * t * 8)) for t in np.linspace(0, 1, 22)]
        o += el(smooth(pts), stroke=line, sw=7)
    return o


def dragon():
    random.seed(2)
    red, deep, gold, cream = "#c5352b", "#8f1f24", "#ffc23c", "#ffeec4"
    s = f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e4502b"/><stop offset=".55" stop-color="{red}"/><stop offset="1" stop-color="{deep}"/></linearGradient></defs><rect width="{W}" height="{H}" fill="url(#bg)"/>'
    c = ""
    for x, y, k in ((180, 170, 1.1), (560, 900, 1.2), (930, 120, .9), (1500, 900, 1.1), (1880, 160, 1.0), (330, 560, .8), (1950, 640, .9), (1180, 960, .8)):
        c += cloud(x, y, k, "#f0803c", "#ffc23c")
    s += wrap(c)
    # body: a long ribbon that swims across the whole piece and meets itself at the seam
    t = np.linspace(0, 1, 260)
    X = 1390 - t * 1560
    Y = 500 + 225 * np.sin(t * 2 * math.pi * 1.6 + .2) * np.clip(.25 + t * 4, 0, 1)
    p = np.stack([X, Y], 1)
    d = np.gradient(p, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
    nn = np.stack([-d[:, 1], d[:, 0]], 1)  # towards the back
    w = 92 * np.clip(1.08 - t, .05, 1) ** .75 * (0.8 + .2 * np.clip(t * 10, 0, 1))
    w = w[:, None]
    g = ""
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    at = lambda q: int(np.clip(np.searchsorted(arc, q), 0, len(p) - 1))
    q = 60.0
    while q < arc[-1] * .97:  # crest
        i, j = at(q), at(q + 52)
        a, b = p[i] + nn[i] * w[i] * .9, p[j] + nn[j] * w[j] * .9
        m = p[at(q + 44)] + nn[at(q + 44)] * (w[i] * 1.0 + 26 + w[i] * .5) - d[i] * -20
        g += el(smooth([tuple(a), tuple((a + m) / 2 + nn[i] * 6), tuple(m), tuple(b)]) + "Z", gold, INK, 8)
        q += 46 * max(.45, float(w[i, 0]) / 92)
    g += el(smooth([*map(tuple, (p + nn * w)[::5]), *map(tuple, (p - nn * w)[::-1][::5])]) + "Z", "#1f8f88", INK, 13)
    # scales
    q = 0.0
    while q < arc[-1] * .96:
        i = at(q)
        r = float(w[i, 0]) * .30
        for k, off in enumerate((.78, .42, .06, -.30)):
            c0 = p[i] + nn[i] * w[i] * off + d[i] * (r * .55 if k % 2 else 0)
            a0 = math.degrees(math.atan2(d[i][1], d[i][0]))
            g += f'<g transform="translate({c0[0]:.1f} {c0[1]:.1f}) rotate({a0:.1f})"><path d="M{-r * .2:.1f},{-r:.1f}A{r:.1f},{r:.1f} 0 0 1 {-r * .2:.1f},{r:.1f}" fill="{"#2fb3a4" if k < 2 else "#23998f"}" stroke="#0d5a54" stroke-width="{max(3, r * .16):.1f}"/></g>'
        q += r * 1.1
    # belly plates
    q = 0.0
    while q < arc[-1] * .95:
        i, j = at(q), at(q + 30 * max(.4, float(w[at(q), 0]) / 92))
        quad = [p[i] - nn[i] * w[i] * .46, p[j] - nn[j] * w[j] * .46, p[j] - nn[j] * w[j] * .97, p[i] - nn[i] * w[i] * .97]
        g += el(path([tuple(v) for v in quad]), cream if int(q / 30) % 2 else "#ffdf9c", "#c98a3a", 4)
        q += 30 * max(.4, float(w[i, 0]) / 92)
    # legs with gold claws
    for q, fl in ((330, 1), (900, 1), (1500, 1)):
        i = at(q); b = p[i] - nn[i] * w[i] * .5
        x, y = b
        leg = [(x + 46, y - 26), (x + 70, y + 50), (x + 26, y + 104), (x + 66, y + 150), (x + 20, y + 166), (x - 30, y + 108), (x - 6, y + 48), (x - 46, y - 10)]
        g += el(smooth(leg, True), "#2fb3a4", INK, 11)
        for k in range(3):
            u, v = x + 14 + k * 24, y + 150 + (k % 2) * 6
            g += el(f"M{u - 11},{v - 6}Q{u + 4},{v + 14} {u + 22},{v + 46}Q{u + 26},{v + 6} {u + 12},{v - 10}Z", gold, INK, 7)
    # head, facing right, sits over the receiver
    hx, hy = 1360, 470
    P = lambda *q: [(hx + a, hy + b) for a, b in q]
    for k in range(7):
        a = -150 + k * 22
        ca, sa = math.cos(math.radians(a + 180)), math.sin(math.radians(a + 180))
        L = 210 - abs(k - 3) * 16
        g += el(smooth([(hx - 30 - ca * 0 + sa * 34, hy - ca * 34), (hx - 30 - abs(ca) * L * .55, hy - sa * L * .5 - 24), (hx - 40 - abs(ca) * L, hy - sa * L * .9), (hx - 30 - abs(ca) * L * .45, hy - sa * L * .5 + 26)], True), gold if k % 2 else "#ff8f2e", INK, 9)
    for off, c in (((26, -34), "#f7d38a"), ((-8, -20), "#ffe9b8")):  # antlers
        x, y = off
        g += el(smooth(P((x, y - 60), (x - 70, y - 150), (x - 170, y - 196), (x - 100, y - 126), (x - 44, y - 40))) + "Z", c, INK, 9)
        g += el(smooth(P((x - 72, y - 146), (x - 66, y - 214), (x - 40, y - 150))) + "Z", c, INK, 8)
    g += el(smooth(P((40, 60), (130, 92), (236, 96), (262, 74), (300, 108), (250, 150), (120, 160), (0, 120), (-40, 60)), True), "#23998f", INK, 12)  # jaw
    g += el(smooth(P((60, 62), (150, 86), (240, 88), (180, 112), (90, 108)), True), "#8f1f24", INK, 6)
    g += el(smooth(P((90, 92), (170, 96), (226, 74), (262, 50), (232, 96), (160, 116)), True), "#ff6b5a", INK, 6)  # tongue
    g += el(smooth(P((-90, 20), (-60, -70), (30, -104), (110, -76), (170, -34), (250, -52), (300, -20), (296, 30), (240, 54), (130, 56), (50, 84), (-50, 90)), True), "#2fb3a4", INK, 13)  # skull and snout
    g += el(smooth(P((130, 40), (236, 38), (282, 10), (290, 30), (240, 52), (130, 54)), True), "#23998f")
    for x in (120, 160, 204, 250):
        g += el(path(P((x - 13, 46), (x + 13, 46), (x + 2, 84))), "#fff6dc", INK, 6)
    for x in (110, 150, 196, 240):
        g += el(path(P((x - 11, 104), (x + 11, 102), (x + 2, 72))), "#fff6dc", INK, 6)
    g += circ(hx + 272, hy - 22, 11, INK) + el(smooth(P((246, -46), (268, -58), (294, -40))), stroke="#0d5a54", sw=9)
    g += f'<ellipse cx="{hx + 62}" cy="{hy - 22}" rx="42" ry="34" fill="#ffd34d" stroke="{INK}" stroke-width="10"/><ellipse cx="{hx + 72}" cy="{hy - 20}" rx="11" ry="26" fill="{INK}"/>' + circ(hx + 50, hy - 34, 8, "#fff")
    g += el(smooth(P((4, -44), (50, -74), (116, -40), (128, -58), (54, -104), (-10, -80)), True), gold, INK, 9)
    g += el(smooth(P((-60, 30), (-30, 60), (-60, 86), (-110, 70), (-100, 36)), True), gold, INK, 9)
    for q in (((288, -6), (360, -50), (420, -20), (470, -76), (520, -60)), ((280, 30), (350, 60), (400, 24), (470, 60), (516, 40))):
        g += el(smooth(P(*q)), stroke=INK, sw=22) + el(smooth(P(*q)), stroke=gold, sw=11)
    # the lantern it is chasing
    lx, ly = 1780, 430
    g += f'<circle cx="{lx}" cy="{ly}" r="150" fill="#ffd97a" opacity=".28"/><circle cx="{lx}" cy="{ly}" r="112" fill="#ffd97a" opacity=".35"/>'
    g += f'<ellipse cx="{lx}" cy="{ly}" rx="76" ry="84" fill="#ffb52e" stroke="{INK}" stroke-width="11"/><ellipse cx="{lx}" cy="{ly}" rx="40" ry="82" fill="#ffe08a" stroke="{INK}" stroke-width="6"/>'
    g += f'<rect x="{lx - 40}" y="{ly - 104}" width="80" height="26" rx="8" fill="{red}" stroke="{INK}" stroke-width="9"/><rect x="{lx - 40}" y="{ly + 76}" width="80" height="26" rx="8" fill="{red}" stroke="{INK}" stroke-width="9"/>'
    g += el(f"M{lx},{ly + 102}V{ly + 170}M{lx - 16},{ly + 110}V{ly + 156}M{lx + 16},{ly + 110}V{ly + 156}M{lx},{ly - 104}V{ly - 160}", stroke=gold, sw=9)
    return s + wrap(g)


# ------------------------------------------------------------------------------------ Bonehead
def skull(k, mood):
    o = el("M-62,-8C-66,-66 -30,-88 0,-88C30,-88 66,-66 62,-8C62,18 46,26 44,40C43,58 34,64 20,64H-20C-34,64 -43,58 -44,40C-46,26 -62,18 -62,-8Z", "#fff1d6", INK, 9)
    o += el("M34,-74C58,-56 62,-30 60,-6C60,14 45,24 43,38C42,54 34,60 22,61C34,40 48,-10 34,-74Z", "#f0cfa4")
    if mood == 0:
        o += circ(-25, -8, 19, INK) + circ(25, -8, 19, INK) + circ(-19, -15, 6, "#fff") + circ(31, -15, 6, "#fff")
    elif mood == 1:
        o += circ(-25, -8, 19, INK) + circ(-19, -15, 6, "#fff") + el("M10,-6Q25,-24 42,-6", stroke=INK, sw=10)
    else:
        for x in (-25, 25):
            o += el(f"M{x - 14},-22L{x + 14},6M{x + 14},-22L{x - 14},6", stroke=INK, sw=11)
    o += el("M0,12L-8,26H8Z", INK, INK, 4)
    o += el("M-26,40H26M-13,32V60M0,32V60M13,32V60", stroke=INK, sw=6)
    if mood == 1:
        o += el("M-4,60C-6,86 26,88 24,60Z", "#ff6b8a", INK, 7)
    if k == 1:  # sailor cap
        o += el("M-62,-52C-70,-96 -30,-104 0,-104C30,-104 70,-96 62,-52C30,-70 -30,-70 -62,-52Z", "#f7f7f2", INK, 8) + el("M-60,-62C-28,-82 28,-82 60,-62L58,-48C28,-66 -28,-66 -58,-48Z", "#2b63c6", INK, 7)
    if k == 2:  # crown
        o += el("M-44,-70L-54,-124L-24,-98L0,-134L24,-98L54,-124L44,-70Z", "#ffc23c", INK, 8) + circ(0, -90, 7, "#e4502b")
    if k == 3:  # flower
        for a in range(5):
            o += circ(-40 + 15 * math.cos(a * 1.257), -70 + 15 * math.sin(a * 1.257), 11, "#e4502b", INK, 4)
        o += circ(-40, -70, 8, "#ffc23c")
    return o


def bonehead():
    random.seed(21)
    s = f'<rect width="{W}" height="{H}" fill="#ff7f6e"/>'
    for i in range(-10, 34):
        s += el(f"M{i * 128},0L{i * 128 - 512},{H}H{i * 128 - 448}L{i * 128 + 64},0Z", "#ff927e")
    g, placed = "", []
    def spot(r, tries=4000):
        for _ in range(tries):
            x, y = random.uniform(0, W), random.uniform(20, H - 20)
            if all(min(abs(x - a), W - abs(x - a)) ** 2 + (y - b) ** 2 > (r + c) ** 2 for a, b, c in placed):
                placed.append((x, y, r)); return x, y
        return None
    n = 0
    for size in (1.75, 1.35, 1.0):
        for _ in range((9, 12, 14)[(1.75, 1.35, 1.0).index(size)]):
            q = spot(88 * size)
            if q:
                g += f'<g transform="translate({q[0]:.0f} {q[1]:.0f}) rotate({random.uniform(-24, 24):.0f}) scale({size})">{skull(n % 4, n % 3)}</g>'
                n += 1
    star = lambda r: path([(r * (1 if i % 2 == 0 else .45) * math.sin(i * math.pi / 5), -r * (1 if i % 2 == 0 else .45) * math.cos(i * math.pi / 5)) for i in range(10)])
    for _ in range(90):
        q = spot(26)
        if q:
            k = random.random()
            c = random.choice(["#ffc23c", "#1f8f88", "#fff1d6", "#2b63c6"])
            r = random.uniform(16, 28)
            g += f'<g transform="translate({q[0]:.0f} {q[1]:.0f}) rotate({random.uniform(0, 70):.0f})">' + (el(star(r), c, INK, 6) if k < .6 else circ(0, 0, r * .55, c, INK, 6)) + "</g>"
    return s + wrap(g)


# ------------------------------------------------------------------------------------- Shard
def shard():
    """Angular splits in four flat colours."""
    from scipy.spatial import Delaunay
    rng = np.random.default_rng(5)
    pts = []
    for y in range(-1, 6):
        for x in range(0, 9):
            pts.append((x * W / 9 + rng.uniform(-90, 90) + (y % 2) * 110, y * H / 4.4 + rng.uniform(-70, 70)))
    pts = np.array(pts)
    allp = np.concatenate([pts - [W, 0], pts, pts + [W, 0]])
    tri = Delaunay(allp)
    cols = ["#e8dcc4", "#23435c", "#2f6f77", "#e4502b"]
    s = f'<rect width="{W}" height="{H}" fill="{cols[1]}"/>'
    base = {}
    for t in tri.simplices:
        c = allp[t].mean(0)
        key = (round(c[0] % W), round(c[1]))
        if key not in base:
            r = random.Random(key[0] * 7919 + key[1]).random()
            base[key] = cols[0] if r < .30 else cols[1] if r < .62 else cols[2] if r < .90 else cols[3]
        s += el(path([tuple(allp[i]) for i in t]), base[key], base[key], 1.5)
    random.seed(3)
    g = ""
    for _ in range(26):  # thin slashes
        x, y, a = random.uniform(0, W), random.uniform(0, H), random.choice([-35, -35, 55])
        L, w = random.uniform(120, 420), random.uniform(6, 20)
        g += f'<g transform="translate({x:.0f} {y:.0f}) rotate({a})"><path d="M0,0H{L:.0f}L{L - w:.0f},{w:.0f}H{-w:.0f}Z" fill="{random.choice(cols)}"/></g>'
    return s + wrap(g)


# -------------------------------------------------------------------------------- Halftone Dusk
def halftone():
    s = f'<defs><linearGradient id="h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff9d4d"/><stop offset=".45" stop-color="#ff6f61"/><stop offset="1" stop-color="#8d4aa8"/></linearGradient></defs><rect width="{W}" height="{H}" fill="url(#h)"/>'
    dots = ""
    p = 32
    for j in range(-1, int(H / (p * .5)) + 2):
        for i in range(-1, W // p + 1):
            x, y = i * p + (p / 2 if j % 2 else 0), j * p * .5
            v = .5 + .5 * math.sin(2 * math.pi * x / W * 2 + 1.1 * math.sin(2 * math.pi * x / W + y / 190)) * math.cos(y / 210 + .6)
            r = p * .47 * max(0, v * 1.15 - .12)
            if r > 1.2:
                dots += circ(x, y, r, "#2a2350")
    return s + dots


# ---------------------------------------------------------------------------------- Alley Tag
def alleytag():
    random.seed(9)
    s = f'<rect width="{W}" height="{H}" fill="#e6d5b8"/>'
    for _ in range(30):
        x, y, r = random.uniform(0, W), random.uniform(0, H), random.uniform(60, 200)
        s += wrap(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="{random.choice(["#22a699", "#ffc23c", "#e4502b", "#2b63c6"])}" opacity=".16"/>')
    g = ""
    cols = ["#e4502b", "#22a699", "#2b63c6", "#7a3fa0", "#2b1d16", "#e08a00"]
    def drip(x, y, c, n):
        return "".join(el(f"M{x + k * 22},{y}V{y + random.uniform(20, 90):.0f}", stroke=c, sw=random.uniform(5, 9)) for k in range(n))
    words = ["HIDE!", "PROP?", "found u", "1-2-3", "NOT A CHAIR", "psst", "WHISTLE", "seek", "8-10!", "BARREL", "MISSED ME", "boo"]
    slots = [(180, 190, 150), (640, 150, 130), (1120, 190, 170), (1640, 170, 140), (320, 470, 170), (900, 470, 190), (1480, 480, 170), (1900, 430, 110), (160, 780, 150), (700, 800, 180), (1230, 780, 140), (1750, 800, 170)]
    for i, (x, y, z) in enumerate(slots):
        c = cols[i % len(cols)]
        r = random.uniform(-12, 10)
        g += f'<g transform="translate({x} {y}) rotate({r:.0f})"><text text-anchor="middle" font-family="Permanent Marker" font-size="{z * .74:.0f}" fill="{c}" stroke="#fff7e3" stroke-width="{z * .10:.0f}" stroke-linejoin="round" paint-order="stroke">{words[i]}</text></g>'
        g += drip(x - 60, y + 16, c, random.randint(1, 4))
    for x, y, c in ((420, 260, cols[5]), (1400, 300, cols[0]), (1000, 640, cols[3]), (1960, 640, cols[1]), (520, 620, cols[2])):
        g += f'<g transform="translate({x} {y}) rotate({random.uniform(-14, 14):.0f})">' + el("M-60,30L-70,-40L-30,-4L0,-56L30,-4L70,-40L60,30Z", stroke=c, sw=15) + "</g>"
    for x, y, c in ((880, 260, cols[1]), (1700, 620, cols[5]), (60, 600, cols[0]), (1080, 930, cols[2]), (430, 930, cols[3]), (1560, 940, cols[4])):
        g += el(smooth([(x - 90, y + 20), (x - 30, y - 30), (x + 20, y + 24), (x + 90, y - 26)]) + f"M{x + 46},{y - 44}L{x + 94},{y - 28}L{x + 74},{y + 20}", stroke=c, sw=15)
    return s + wrap(g)


# -------------------------------------------------------------------------------- Scrollwork
def scroll():
    """Black and white: white is cut into the metal and filled with gold."""
    s = f'<rect width="{W}" height="{H}" fill="#000"/>'
    def leaf(x, y, a, L, w):
        c, q = math.cos(a), math.sin(a)
        R = lambda u, v: (x + u * c - v * q, y + u * q + v * c)
        b = [R(0, 0), R(L * .35, -w), R(L * .8, -w * .55), R(L, w * .25), R(L * .62, w * .42), R(L * .25, w * .5)]
        return el(smooth(b, True), "#fff") + el(smooth([R(L * .08, 0), R(L * .45, -w * .28), R(L * .82, -w * .1)]), stroke="#000", sw=w * .16)
    def spiral(x, y, a0, r0, turn, w0):
        out, n = "", 90
        th = np.linspace(0, 2 * math.pi * 1.75, n)
        rr = r0 * (1 - .84 * (th / th[-1]) ** .8)
        cx, cy = x - r0 * math.cos(a0), y - r0 * math.sin(a0)
        p = np.stack([cx + rr * np.cos(a0 + turn * th), cy + rr * np.sin(a0 + turn * th)], 1)
        d = np.gradient(p, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
        nn = np.stack([-d[:, 1], d[:, 0]], 1)
        w = (w0 * np.linspace(1, .4, n))[:, None]
        out += el(smooth([*map(tuple, (p + nn * w)[::3]), *map(tuple, (p - nn * w)[::-1][::3])]) + "Z", "#fff")
        out += circ(p[-1][0], p[-1][1], w0 * 1.5, "#fff")
        for k in range(5, 50, 8):
            out_dir = p[k] - np.array([cx, cy]); a = math.atan2(d[k][1], d[k][0]) - turn * .85
            f = 1 - k / 90
            out += leaf(p[k][0], p[k][1], a, r0 * .46 * f, r0 * .15 * f * -turn)
        return out
    g = ""
    P = 512
    for j in range(4):
        y0 = 128 + j * 256
        off = P / 2 if j % 2 else 0
        for i in range(4):
            x = i * P + off
            vine = [(x + u * P, y0 + 104 * math.sin(u * 2 * math.pi)) for u in np.linspace(0, 1, 34)]
            g += el(smooth(vine), stroke="#fff", sw=13)
            g += spiral(x + P * .10, y0 + 62, math.pi * .92, 98, -1, 9) + spiral(x + P * .60, y0 - 62, -math.pi * .92, 98, 1, 9)
            for u, sg in ((.44, 1), (.94, -1)):
                bx, by = x + u * P, y0 + 104 * math.sin(u * 2 * math.pi)
                g += leaf(bx, by, sg * .2, 78, 24 * sg) + leaf(bx, by, sg * -1.0, 66, -20 * sg) + leaf(bx, by, sg * 1.35, 62, 20 * sg)
                g += circ(bx, by, 15, "#fff", "#000", 5)
    return s + wrap(g)


def scattered(rng, sizes, tries=3000, gap=1.0):
    """Places for round things that do not touch, biggest first: (x, y, r). Wraps left to right."""
    placed = []
    for r, count in sizes:
        for _ in range(count):
            for _ in range(tries):
                x, y = rng.uniform(0, W), rng.uniform(-r * .3, H + r * .3)
                if all(min(abs(x - a), W - abs(x - a)) ** 2 + (y - b) ** 2 > ((r + c) * gap) ** 2 for a, b, c in placed):
                    placed.append((x, y, r))
                    break
    return placed


def turned(x, y, angle, k, body):
    return f'<g transform="translate({x:.0f} {y:.0f}) rotate({angle:.0f}) scale({k:.3f})">{body}</g>'


# -------------------------------------------------------------------------------- Lemon Grove
def lemon():
    """Lemons, cut and whole, with blossom and leaves on deep green. As on old fruit crates."""
    rng = random.Random(12)
    s = f'<rect width="{W}" height="{H}" fill="#0f4a45"/>'
    leaf = el("M0,0C26,-46 92,-58 150,-8C96,34 34,36 0,0Z", "#2c8a5b", INK, 7) + el("M0,0C26,-46 92,-58 150,-8C100,-22 50,-18 0,0Z", "#47ab6c") + el("M6,-2Q70,-22 138,-9", stroke="#c9e6a0", sw=5)
    whole = el("M-104,4C-98,-12 -88,-16 -78,-24C-54,-68 42,-74 74,-26C84,-16 98,-10 106,2C98,12 84,18 74,28C40,72 -54,70 -78,28C-88,18 -98,16 -104,4Z", "#ffcf2e", INK, 9)
    whole += el("M-78,28C-54,70 40,72 74,28C84,18 98,12 106,2C80,10 70,8 60,20C30,48 -40,48 -78,28Z", "#f0a51c") + el("M-52,-30C-34,-50 0,-54 24,-48", stroke="#fff3b8", sw=12)
    for x, y in ((-20, -12), (12, 10), (40, -14), (-44, 8), (-6, 34), (34, 26)):
        whole += circ(x, y, 4, "#e59a14")
    cut = circ(0, 0, 76, "#ffcf2e", INK, 9) + circ(0, 0, 62, "#fff6d6")
    for i in range(9):
        a, b = (i + .07) * 2 * math.pi / 9, (i + .93) * 2 * math.pi / 9
        m, R = (a + b) / 2, 56
        cut += el(f"M{9 * math.cos(m):.1f},{9 * math.sin(m):.1f}L{R * math.cos(a):.1f},{R * math.sin(a):.1f}Q{R * 1.12 * math.cos(m):.1f},{R * 1.12 * math.sin(m):.1f} {R * math.cos(b):.1f},{R * math.sin(b):.1f}Z", "#ffd84a", "#f0b21e", 3)
        cut += el(f"M{22 * math.cos(m):.1f},{22 * math.sin(m):.1f}L{40 * math.cos(m):.1f},{40 * math.sin(m):.1f}", stroke="#fff3b8", sw=5)
    bloom = "".join(turned(0, 0, i * 72, 1, el("M0,0C-24,-16 -20,-48 0,-54C20,-48 24,-16 0,0Z", "#fffaf0", INK, 6)) for i in range(5)) + circ(0, 0, 11, "#ffcf2e", INK, 5)
    low, top = "", ""
    for i, (x, y, r) in enumerate(scattered(rng, ((96, 30), (60, 26), (34, 50)), gap=.93)):
        a = rng.uniform(0, 360)
        if r == 96:
            for k in range(3):
                low += turned(x, y, a + 120 * k + rng.uniform(-25, 25), 1.15, f'<g transform="translate(40 0)">{leaf}</g>')
            top += turned(x, y, rng.uniform(-40, 40), .95, whole) if i % 5 else turned(x, y, a, 1.1, cut)
        elif r == 60:
            low += turned(x, y, a, .9, leaf) + turned(x, y, a + 160, .9, leaf)
            top += turned(x, y, a, .78, cut) if i % 2 else turned(x, y, a, .95, bloom)
        else:
            top += turned(x, y, a, .55, bloom) if i % 3 == 0 else turned(x, y, a, .5, leaf)
    return s + wrap(low + top)


# ------------------------------------------------------------------------------- High Striker
def striker():
    """The tower of a fairground strength game: red and cream stripes, painted numbers, gold stars."""
    red, cream, gold, blue = "#c9302a", "#f7e6c4", "#ffbf33", "#1f4f86"
    s = f'<rect width="{W}" height="{H}" fill="{cream}"/>'
    step = W / 16
    for i in range(16):
        s += f'<rect x="{i * step:.1f}" y="0" width="{step / 2:.1f}" height="{H}" fill="{red}"/>'
        for x, c in ((i * step, "#8f1f24"), (i * step + step / 2, "#dcc08c")):
            s += f'<rect x="{x:.1f}" y="0" width="9" height="{H}" fill="{c}"/>'
    star = lambda r: path([(r * (1 if i % 2 == 0 else .42) * math.sin(i * math.pi / 5), -r * (1 if i % 2 == 0 else .42) * math.cos(i * math.pi / 5)) for i in range(10)])
    g, band = "", 236
    for row, y in enumerate((118, 512, 906)):
        g += f'<rect x="-4" y="{y - band / 2}" width="{W + 8}" height="{band}" fill="{blue}"/>'
        for sy in (-1, 1):
            g += f'<rect x="-4" y="{y + sy * band / 2 - 13}" width="{W + 8}" height="26" fill="{gold}" stroke="{INK}" stroke-width="7"/>'
            for i in range(32):
                g += circ(i * 64 + 32, y + sy * (band / 2), 7, "#fff3cf", INK, 3)
        for i in range(8):
            x = i * 256 + (128 if row % 2 else 0)
            g += circ(x, y, 84, red, INK, 9) + circ(x, y, 70, "none", gold, 7)
            number = (5, 10, 15, 20, 25, 30, 50, 100)[(i * 3 + row) % 8]
            size = 66 if number == 100 else 88
            for dx, dy, c in ((5, 6, INK), (0, 0, cream)):
                g += f'<text x="{x + dx}" y="{y + size * .35 + dy:.0f}" font-family="Lilita One" font-size="{size}" text-anchor="middle" fill="{c}">{number}</text>'
            g += f'<g transform="translate({x + 128} {y})">{el(star(44), gold, INK, 8)}{el(path([(0, -40), (9, -12), (0, 0), (-9, -12)]), "#fff3cf")}</g>'
    return s + wrap(g)


# --------------------------------------------------------------------------------- Marquetry
def marquetry():
    """Cubes laid from three woods. The grain runs along each piece, which is what makes them stand out."""
    rng = random.Random(8)
    a = W / 16 / 2
    h = a / math.sqrt(3)
    woods = (("#e3b878", "#c8954f"), ("#b5713a", "#8f5226"), ("#5b3120", "#3c1d14"))
    s, lines = f'<rect width="{W}" height="{H}" fill="#3a2115"/>', ""
    for j in range(-1, int(H / (3 * h)) + 2):
        for i in range(-1, 17):
            x, y = (i + (j % 2) / 2) * 2 * a, j * 3 * h
            faces = (((x, y - 2 * h), (x + a, y - h), (x, y), (x - a, y - h)), ((x - a, y - h), (x, y), (x, y + 2 * h), (x - a, y + h)), ((x + a, y - h), (x, y), (x, y + 2 * h), (x + a, y + h)))
            seed = (i % 16) * 97 + j * 13
            for k, face in enumerate(faces):
                base, dark = woods[k]
                own = random.Random(seed * 3 + k)
                s += el(path(face), base, "#2a160e", 3.2) + el(path(face), ("#fff0d0", "#1c0d08")[own.random() < .5], extra=f'opacity="{own.uniform(0, .13):.2f}"')
                p0, p1, p3 = (np.array(face[q]) for q in (0, 1, 3))
                for n in range(7):
                    t = (n + own.uniform(.2, .8)) / 7
                    u, v = own.uniform(.02, .2), own.uniform(.75, .98)
                    bend = own.uniform(-.05, .05)
                    at = lambda q, w: p0 + (p1 - p0) * q + (p3 - p0) * w
                    mid = at((u + v) / 2, t + bend)
                    q0, q1 = at(u, t), at(v, t)
                    lines += f'<path d="M{q0[0]:.1f},{q0[1]:.1f}Q{mid[0]:.1f},{mid[1]:.1f} {q1[0]:.1f},{q1[1]:.1f}" stroke="{dark}" stroke-width="{own.uniform(1.2, 3):.1f}" fill="none" opacity=".6"/>'
    return s + lines


# ------------------------------------------------------------------------------ High Country
def contour():
    """A walking map of hills: a tint for every height, a line for each step, and every fifth one heavier."""
    from skimage.measure import find_contours
    rng = np.random.default_rng(31)
    n, m = 513, 1024
    y, x = np.mgrid[0:n, 0:m] * 1.0
    z = np.zeros((n, m))
    for _ in range(46):
        kx, ky = int(rng.integers(-7, 8)), rng.uniform(-7, 7)
        z += rng.normal() / (1 + .09 * (kx * kx + ky * ky)) ** 1.35 * np.cos(2 * np.pi * (kx * x / m + ky * y / m) + rng.uniform(0, 7))
    z = np.sign(z) * np.abs(z / np.abs(z).max()) ** .9
    z = (z - z.min()) / (z.max() - z.min())
    wide = np.pad(np.concatenate([z, z[:, :1]], 1), 1, constant_values=-1)
    tints = ["#5f7a58", "#7f9463", "#a3a86e", "#c4b87c", "#d9c490", "#d8ab72", "#c48a58", "#a96d48"]
    s = f'<rect width="{W}" height="{H}" fill="{tints[0]}"/>'
    steps = 24
    for i in range(1, steps):
        d = "".join(path([((q[1] - 1) * 2, (q[0] - 1) * 2) for q in c[::2]]) for c in find_contours(wide, i / steps))
        tint = tints[min(len(tints) - 1, i * len(tints) // steps)]
        s += f'<path d="{d}" fill="{tint}" fill-rule="evenodd" stroke="#4a3524" stroke-width="{6 if i % 5 == 0 else 2.4}" stroke-linejoin="round"/>'
    for gx in range(0, W, 256):
        s += f'<rect x="{gx - 1.5}" y="0" width="3" height="{H}" fill="#2b4a66" opacity=".5"/>'
    for gy in range(128, H, 256):
        s += f'<rect x="0" y="{gy - 1.5}" width="{W}" height="3" fill="#2b4a66" opacity=".5"/>'
    return s


# ------------------------------------------------------------------------------- Thunderhead
def storm():
    """A storm over the desert: heaped clouds, lit from below, and forked lightning."""
    rng = random.Random(17)
    s = f'<defs><linearGradient id="st" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#141b3c"/><stop offset=".55" stop-color="#3d3a78"/><stop offset="1" stop-color="#d9684a"/></linearGradient></defs><rect width="{W}" height="{H}" fill="url(#st)"/>'
    for i in range(0, W, 32):
        s += f'<path d="M{i},0L{i - 170},{H}" stroke="#8fa3e0" stroke-width="3" opacity=".22"/>' + f'<path d="M{i + W},0L{i + W - 170},{H}" stroke="#8fa3e0" stroke-width="3" opacity="{.22 if i < 180 else 0}"/>'

    def heap(x, y, k, tone):
        dark, mid, light = tone
        puffs = [(-210, 30, 74), (-120, -26, 96), (0, -74, 124), (126, -30, 100), (214, 26, 78), (-60, 26, 92), (74, 30, 92)]
        o = "".join(circ(x + a * k, y + b * k, (r + 7) * k + 3, INK) for a, b, r in puffs)
        o += "".join(circ(x + a * k, y + b * k, r * k, dark) for a, b, r in puffs)
        o += "".join(circ(x + (a - 8) * k, y + (b - 12) * k, r * .84 * k, mid) for a, b, r in puffs)
        o += "".join(circ(x + (a - 20) * k, y + (b - 30) * k, r * .56 * k, light) for a, b, r in puffs[:5])
        for a, b, r in puffs[:5]:
            pts = [(x + a * k + r * .74 * k * (1 - t * .75) * math.cos(-2.6 + t * 6.5), y + b * k + r * .74 * k * (1 - t * .75) * math.sin(-2.6 + t * 6.5)) for t in np.linspace(0, 1, 18)]
            o += el(smooth(pts), stroke=INK, sw=5 * k + 1, extra='opacity=".55"')
        return o

    def bolt(x, y, k, lean):
        p, q = [(x, y)], random.Random(int(x) * 7 + int(y))
        for i in range(7):
            p.append((p[-1][0] + (lean + (46 if i % 2 else -40) + q.uniform(-14, 14)) * k, p[-1][1] + q.uniform(44, 74) * k))
        fork = [p[3]]
        for i in range(3):
            fork.append((fork[-1][0] + (62 if i % 2 == 0 else 14) * k * (1 if lean >= 0 else -1), fork[-1][1] + 48 * k))
        o = ""
        for line, w in ((fork, .55), (p, 1)):
            d = path(line, False)
            o += el(d, stroke="#ffb52e", sw=42 * k * w, extra='opacity=".28"') + el(d, stroke=INK, sw=27 * k * w) + el(d, stroke="#ffd23f", sw=17 * k * w) + el(d, stroke="#fffbe0", sw=7 * k * w)
        return o
    far, near = ("#2b2f63", "#454b8c", "#6a70b4"), ("#3a3f78", "#7b7fb8", "#f1dfd0")
    g = ""
    for x, y, k in ((150, 250, .8), (620, 120, .9), (1110, 250, .8), (1600, 130, .95), (380, 620, .8), (930, 640, .85), (1420, 600, .8), (1900, 660, .8)):
        g += heap(x, y, k, far)
    for x, y, k, lean in ((300, 330, 1.05, 8), (860, 260, 1.15, -6), (1330, 330, 1.05, 10), (1800, 300, 1.15, -10), (560, 690, .9, 6), (1120, 720, .9, -8), (1650, 690, .9, 6)):
        g += bolt(x, y, k, lean)
    for x, y, k in ((330, 330, .78), (860, 250, .85), (1350, 340, .78), (1830, 280, .85), (90, 880, .95), (640, 900, 1.0), (1180, 890, .95), (1690, 910, 1.0)):
        g += heap(x, y, k, near)
    return s + wrap(g)


# --------------------------------------------------------------------------------- Lumberjack
def plaid():
    """Buffalo check: two colours of yarn, woven 2 over 2, so the squares where they meet are striped."""
    q, red, black = 128, "#b3261e", "#1d1719"
    s = f'<defs><pattern id="tw" width="16" height="16" patternUnits="userSpaceOnUse"><rect width="16" height="16" fill="{red}"/><path d="M-4,12L12,-4M4,20L20,4" stroke="{black}" stroke-width="5.6"/></pattern>'
    s += f'<pattern id="ya" width="16" height="16" patternUnits="userSpaceOnUse"><path d="M-4,12L12,-4M4,20L20,4" stroke="#fff" stroke-width="2.4" opacity=".16"/><path d="M0,16L16,0" stroke="#000" stroke-width="2" opacity=".18"/></pattern></defs>'
    for j in range(H // q):
        for i in range(W // q):
            fill = red if i % 2 == 0 and j % 2 == 0 else black if i % 2 and j % 2 else "url(#tw)"
            s += f'<rect x="{i * q}" y="{j * q}" width="{q}" height="{q}" fill="{fill}"/>'
    s += f'<rect width="{W}" height="{H}" fill="url(#ya)"/>'
    for i in range(W // (2 * q)):  # one fine line of cream through every red square
        s += f'<rect x="{i * 2 * q + q / 2 - 3}" y="0" width="6" height="{H}" fill="#e9d3a8" opacity=".75"/>'
    for j in range(H // (2 * q)):
        s += f'<rect x="0" y="{j * 2 * q + q / 2 - 3}" width="{W}" height="6" fill="#e9d3a8" opacity=".75"/>'
    return s


# ----------------------------------------------------------------------------------- Forager
def forager():
    """A page from a field guide: mushrooms, ferns and acorns on old paper."""
    rng = random.Random(40)
    s = f'<rect width="{W}" height="{H}" fill="#efe0bf"/>'
    for _ in range(46):
        x, y, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(40, 150)
        s += wrap(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="#d9bd85" opacity=".16"/>')

    def stem(w, h, col="#fff3da", shade="#dcc49a"):
        return el(f"M{-w},0C{-w * .8},{h * .5} {-w * 1.3},{h * .8} {-w * 1.5},{h}Q0,{h * 1.16} {w * 1.5},{h}C{w * 1.3},{h * .8} {w * .8},{h * .5} {w},0Z", col, INK, 8) + el(f"M{w * .2},4C{w * .2},{h * .5} {w * .5},{h * .8} {w * .5},{h * 1.02}Q{w},{h} {w * 1.4},{h * .97}C{w * 1.2},{h * .8} {w * .7},{h * .5} {w * .9},4Z", shade)
    agaric = stem(20, 118) + el("M-26,34Q0,54 26,34L32,58Q0,76 -32,58Z", "#fff8e6", INK, 7)
    agaric += el("M-104,6C-100,-72 -44,-106 0,-106C44,-106 100,-72 104,6Q0,38 -104,6Z", "#d8392b", INK, 9) + el("M34,-98C76,-84 100,-52 104,6Q70,20 40,20C70,-20 66,-60 34,-98Z", "#a62420")
    for x, y, r in ((-58, -34, 15), (-22, -76, 13), (18, -42, 17), (62, -46, 12), (-20, -8, 11), (52, 0, 11), (-82, -4, 9), (24, -88, 8)):
        agaric += circ(x, y, r, "#fff6e0", INK, 4)
    bolete = stem(30, 104, "#f3dcae", "#d3b27a") + el("M-96,10C-104,-50 -50,-82 0,-82C50,-82 104,-50 96,10Q84,26 60,24H-60Q-84,26 -96,10Z", "#8a5228", INK, 9) + el("M-90,12Q0,36 90,12L82,26Q0,48 -82,26Z", "#e8c469", INK, 6) + el("M-62,-38C-40,-62 -10,-66 16,-64", stroke="#c98f52", sw=12)
    chant = el("M-18,110C-16,60 -40,20 -92,-34C-70,-58 -44,-44 -20,-52C6,-62 30,-40 52,-50C72,-56 92,-44 96,-30C48,16 20,60 22,110Q2,122 -18,110Z", "#f2a324", INK, 9)
    for k in (-3, -2, -1, 0, 1, 2, 3):
        chant += el(f"M{k * 3},98Q{k * 6},34 {k * 24 + 2},-30", stroke="#c3720f", sw=5)
    acorn = el("M-34,-8C-38,48 -14,72 0,84C14,72 38,48 34,-8Z", "#c98a3c", INK, 8) + el("M8,0C14,40 6,64 0,80C14,72 38,48 34,-4Z", "#a2672a") + el("M-44,-6C-46,-44 46,-44 44,-6Q0,10 -44,-6Z", "#7a4a26", INK, 8) + el("M0,-36Q2,-56 14,-62", stroke=INK, sw=9)
    for a in (-24, -8, 8, 24):
        acorn += el(f"M{a - 7},-22L{a + 7},-8M{a + 7},-22L{a - 7},-8", stroke="#4d2c17", sw=4)

    def fern(length=300, col="#3f7d4a", dark="#275637"):
        o, n = "", 15
        at = lambda t: (length * t, -46 * math.sin(t * 1.9) + 20 * t)
        for i in range(1, n):
            t = i / n
            x, y = at(t)
            size = 74 * math.sin(math.pi * (.16 + .8 * t)) + 8
            for sg in (-1, 1):
                a = sg * 62 + 8 - 26 * t
                o += turned(x, y, a, size / 74, el("M0,0C18,-17 54,-15 76,0C54,13 18,12 0,0Z", col if sg < 0 else dark, INK, 4.5))
        return o + el(smooth([at(t) for t in np.linspace(0, 1, 9)]), stroke="#1f4429", sw=8)
    low, top = "", ""
    for x, y, r in scattered(rng, ((150, 15),), gap=.8):
        low += turned(x, y, rng.uniform(0, 360), .95, f'<g transform="translate(-150 20)">{fern(300, *rng.choice((("#3f7d4a", "#275637"), ("#6f9a4c", "#4c7434"))))}</g>')
    for i, (x, y, r) in enumerate(scattered(rng, ((116, 24), (62, 30), (20, 60)), gap=.92)):
        if r == 116:
            top += turned(x, y, rng.uniform(-28, 28), .98, (agaric, bolete, chant)[i % 3])
        elif r == 62:
            top += turned(x, y, rng.uniform(-50, 50), .74, acorn) if i % 2 else turned(x, y - 14, rng.uniform(-30, 30), .5, (agaric, chant, bolete)[i // 2 % 3])
        else:
            top += circ(x, y, 11, "#b3302a", INK, 5) + circ(x - 3, y - 3, 3, "#ffd9c0")
    return s + wrap(low + top)


# ------------------------------------------------------------------------------------- Gelato
def gelato():
    """An ice cream cone: strawberry on top runs down over cream, which sits in a waffle."""
    rng = random.Random(3)
    s = f'<defs><pattern id="wf" width="64" height="64" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="64" height="64" fill="#e2a45a"/><rect x="7" y="7" width="50" height="50" rx="7" fill="#c9843c"/><path d="M10,54V13Q10,10 13,10H54" stroke="#a8652a" stroke-width="5" fill="none"/><path d="M54,14V54H14" stroke="#f2c27c" stroke-width="4" fill="none"/></pattern></defs>'
    s += f'<rect width="{W}" height="{H}" fill="url(#wf)"/>'

    def run(y, low, high, step, fill, shade, light):
        """One flavour from the top down to y, with drips that hang between low and high further down."""
        n = W // step
        hang = [rng.uniform(low, high) if i % 2 else rng.uniform(-14, 10) for i in range(n)]

        def edge(x):
            i, t = divmod(x / step, 1)
            t = t * t * (3 - 2 * t)
            return y + hang[int(i) % n] * (1 - t) + hang[(int(i) + 1) % n] * t
        drip = lambda dy: path([(-20, -20), *((x, edge(x % W) + dy) for x in range(-20, W + 21, 4)), (W + 20, -20)])
        o = el(drip(30), "#7a4a2a", extra='opacity=".35"') + el(drip(0), shade, INK, 9) + el(drip(-20), fill)
        for i in range(1, n, 2):
            o += el(f"M{i * step - 8},{y + hang[i] * .2:.0f}V{y + hang[i] - 50:.0f}", stroke=light, sw=11)
        return o
    s += run(640, 60, 150, 64, "#fff2d2", "#ecd3a0", "#ffffff") + run(372, 60, 170, 64, "#ff8fb0", "#e2618c", "#ffd0dd")
    g = ""
    for x, y, r in scattered(rng, ((24, 250),), gap=1.02):
        if y < 380:
            g += turned(x, y, rng.uniform(0, 180), 1, f'<rect x="-19" y="-6.5" width="38" height="13" rx="6.5" fill="{rng.choice(("#fff2d2", "#7fd6b0", "#ffd24a", "#5f2f1c", "#6fb7ee"))}" stroke="{INK}" stroke-width="4"/>')
    return s + wrap(g)


PATTERNS = dict(kraken=kraken, tile=tile, clockmaker=clockmaker, dragon=dragon, bonehead=bonehead, shard=shard,
                halftone=halftone, alleytag=alleytag, scroll=scroll, lemon=lemon, striker=striker,
                marquetry=marquetry, contour=contour, storm=storm, plaid=plaid, forager=forager, gelato=gelato)

if __name__ == "__main__":
    import resvg_py
    os.makedirs(OUT, exist_ok=True)
    for name in sys.argv[1:] or PATTERNS:
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">{PATTERNS[name]()}</svg>')
        with open(os.path.join(OUT, name + ".svg"), "w") as f:
            f.write(svg)
        png = bytes(resvg_py.svg_to_bytes(svg_string=svg, font_files=[f for f in FONTS if os.path.exists(f)]))
        with open(os.path.join(OUT, name + ".png"), "wb") as f:
            f.write(png)
        print(name, len(svg) // 1024, "KB svg", len(png) // 1024, "KB png")
