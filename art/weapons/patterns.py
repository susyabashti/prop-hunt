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
# ------------------------------------------------------------------------------------ Butterflies
def butterfly(cx, cy, size, turn):
    """One lit butterfly seen from above: pink wings with darker veins inside a pale rim. size: its span in pixels."""
    k = size / 200
    fore = [(4, -6), (22, -48), (58, -76), (92, -78), (100, -60), (86, -30), (62, -8), (30, 2)]
    hind = [(5, 2), (40, 6), (66, 24), (68, 50), (52, 66), (32, 60), (16, 40), (6, 18)]
    wings = [[(side * x, y) for x, y in w] for side in (1, -1) for w in (fore, hind)]
    shapes = [smooth(w, True) for w in wings]
    out = "".join(el(d, "#ffc4f2", "#ffc4f2", 17) for d in shapes)      # the rim
    out += "".join(el(d, "#f0309f", "#8d0f74", 3.5) for d in shapes)    # the wing
    for side in (1, -1):
        for (x, y), bend in (((84, -68), -8), ((88, -44), -4), ((62, -16), 2), ((38, -58), -10), ((56, 48), 6), ((36, 52), 8), ((56, 24), 2)):
            start = (5, -4) if y < 0 else (5, 8)
            mid = ((start[0] + x) / 2, (start[1] + y) / 2 + bend)
            out += el(smooth([(side * start[0], start[1]), (side * mid[0], mid[1]), (side * x, y)]), stroke="#9c1280", sw=4)
        for x, y, r in ((80, -63, 7), (73, -44, 4.5), (52, 48, 6)):
            out += circ(side * x, y, r, "#ffd9f7")
    out += el(smooth([(0, -20), (7, -4), (4, 32), (0, 44), (-4, 32), (-7, -4)], True), "#ff8fdc", "#7a0c66", 3)
    for side in (1, -1):
        out += el(smooth([(side * 3, -20), (side * 14, -40), (side * 30, -52)]), stroke="#ffc4f2", sw=5)
        out += circ(side * 31, -53, 5, "#ffc4f2")
    return f'<g transform="translate({cx} {cy}) rotate({turn}) scale({k})">{out}</g>'


def butterflies():
    """A loose flight of them round the middle, which finishes put on the part players look at. Black is bare.
    The picture is 600 mm wide on a rifle: 3.4 pixels to the millimetre."""
    mm = W / 600
    body = f'<rect width="{W}" height="{H}" fill="#000000"/>'
    # millimetres from the middle (x to the muzzle's side of the art, y up), span, turn
    for x, y, span, turn in ((-6, 6, 50, -18), (-52, -14, 28, 22), (40, -8, 23, -34), (-34, 30, 15, -40), (70, 14, 17, 16), (-92, 8, 20, 34), (14, -30, 13, 28)):
        body += butterfly(W / 2 + x * mm, H / 2 - y * mm, span * mm, turn)
    return body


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


PATTERNS = dict(kraken=kraken, tile=tile, clockmaker=clockmaker, dragon=dragon, bonehead=bonehead, shard=shard,
                halftone=halftone, alleytag=alleytag, scroll=scroll, butterflies=butterflies)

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
