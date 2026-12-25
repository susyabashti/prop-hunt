"""What some Hunters wear on their wrists: a round watch and a thin gold bracelet.

They share the lowest strip of the Hunter's sheet, STRIP of its height. Shapes are in the hand's own axes and in
millimetres, for the left hand. Relief is in millimetres too, and no light is painted into the colour.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from hands import arm
from hands.gloves import bump, ease, noise

STRIP = .118
# Where each thing lies on the strip, as (left, bottom, width, height) at 2048 texels, and its size in millimetres.
CELLS = {"dial": ((6, 4, 230, 230), (27.4, 27.4)), "strap": ((246, 4, 1160, 112), (212, 20.4)), "chain": ((246, 126, 1160, 108), (214, 12.6)),
         "case": ((1418, 4, 622, 112), (101, 25.4)), "brass": ((1418, 126, 108, 108), (12, 12))}
WATCH = -60.0  # the middle of the watch, from the wrist
DIAL = 13.7


def place(cell, u, v):
    """u and v from 0 to 1 inside a cell, as places on the whole sheet."""
    (x, y, w, h), _ = CELLS[cell]
    return np.stack([(x + np.asarray(u) * w) / 2048, (y + np.asarray(v) * h) / 2048], -1)


def grid(P, cell, inside, u=None, v=None):
    """A sheet of points, rows by columns, with smooth normals that look away from the points `inside`."""
    m, n = P.shape[:2]
    a, b = np.meshgrid(np.linspace(0, 1, n) if u is None else u, np.linspace(0, 1, m) if v is None else v)
    i = (np.arange(m - 1)[:, None] * n + np.arange(n - 1)).reshape(-1)
    f = np.concatenate([np.stack([i, i + 1, i + n + 1], 1), np.stack([i, i + n + 1, i + n], 1)])
    p = P.reshape(-1, 3)
    f = f[np.linalg.norm(np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), axis=1) > 1e-6]
    k = arm.normals(p, f)
    if (k * (p - np.broadcast_to(inside, P.shape).reshape(-1, 3))).sum() < 0:
        f, k = f[:, ::-1], -k
    return p, k, place(cell, a, b).reshape(-1, 2), f


def block(corners):
    """A small part with six flat sides. corners: four round one end, then four round the other."""
    c, out = np.array(corners, float), []
    for side in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        q = c[list(side)]
        out.append(grid(np.array([[q[0], q[1]], [q[3], q[2]]]), "brass", c.mean(0), u=(.2, .5), v=(.2, .5)))
    return joined(out)


def joined(parts):
    start = np.cumsum([0] + [len(q[0]) for q in parts])
    return tuple(np.concatenate(q) for q in ([p for p, *_ in parts], [n for _, n, *_ in parts], [uv for *_, uv, _ in parts], [f + s for (*_, f), s in zip(parts, start)]))


def turned(rows, seg, cell, at, axis, right, up):
    """A shape from the lathe: rows of (radius, height), standing on `at`."""
    a = np.linspace(0, 2 * math.pi, seg + 1)
    r, h = np.array(rows, float).T
    P = at + axis * h[:, None, None] + r[:, None, None] * (np.sin(a)[:, None] * right + np.cos(a)[:, None] * up)
    along = np.concatenate([[0], np.cumsum(np.hypot(np.diff(r), np.diff(h)))])
    return grid(P, cell, at + axis * h.mean(), v=along / along[-1])


def watch(who):
    """Twelve o'clock lies towards the little finger and three towards the hand, as on every left wrist."""
    band = arm.Tube([(WATCH + z, off) for z, off in ((8.8, .2), (8.6, 1.4), (7.8, 2.0), (0, 2.3), (-7.8, 2.0), (-8.6, 1.4), (-8.8, .2))], 44, who)
    p, uv, f = band.mesh(0, 1)
    parts = [(p, arm.normals(p, f), place("strap", uv[:, 0], uv[:, 1]), f)]
    top = lambda z: np.array([0, float(arm.outline(np.array(z), np.array(math.pi / 2), who)[1]), z])
    right = top(WATCH + 9) - top(WATCH - 9)
    right /= np.linalg.norm(right)
    up = np.array([1.0, 0, 0])
    axis = np.cross(right, up)
    at = top(WATCH) + axis * 1.6 + up * 1.1
    # the glass, lightly domed, with the dial printed under it
    r, a = np.array([0, 5.0, 10.0, DIAL]), np.linspace(0, 2 * math.pi, 41)
    P = at + axis * (7.0 - .75 * (r / DIAL) ** 2)[:, None, None] + r[:, None, None] * (np.sin(a)[:, None] * right + np.cos(a)[:, None] * up)
    q, n, _, f = grid(P, "dial", at)
    flat = np.stack([(q - at) @ right, (q - at) @ up], 1) / (2 * DIAL) + .5
    parts.append((q, n, place("dial", *flat.T), f))
    parts.append(turned([(DIAL, 6.25), (13.95, 6.95), (14.5, 7.35), (15.3, 7.15), (15.95, 6.4), (16.1, 5.5), (16.1, 2.4), (15.5, 1.3), (13.0, .6), (0, .6)], 40, "case", at, axis, right, up))
    parts.append(turned([(1.3, 0), (1.95, .5), (1.95, 2.5), (1.6, 2.9), (0, 3.0)], 12, "brass", at + axis * 3.9 + right * 15.8, right, up, axis))
    for x in (1, -1):
        for z in (6.6, -6.6):  # lugs, down to the strap
            ends = []
            for out, high, low, wide in ((13.2, 5.4, 1.6, 1.5), (19.4, .6, -1.9, 1.15)):
                ends += [at + up * x * out + right * (z + dz * wide) + axis * h for dz, h in ((-1, high), (1, high), (1, low), (-1, low))]
            parts.append(block(ends))
    # the buckle, on the inside of the wrist
    low = np.array([1.1, float(arm.outline(np.array(WATCH), np.array(-math.pi / 2), who)[1]) - 2.9, WATCH])
    t, s = np.linspace(0, 2 * math.pi, 21), np.linspace(0, 2 * math.pi, 7)
    corner = lambda q: np.sign(q) * np.abs(q) ** .45
    ring = np.stack([6.2 * corner(np.cos(t)), 0 * t, 10.6 * corner(np.sin(t))], -1)
    out = ring / np.linalg.norm(ring, axis=1, keepdims=True)
    P = low + ring + 1.15 * (np.cos(s)[:, None, None] * out + np.sin(s)[:, None, None] * np.array([0, -1.0, 0]))
    parts.append(grid(P, "brass", low + ring))
    return joined(parts)


def bracelet(who):
    """A chain that lies on the back of the wrist and hangs a little loose below it."""
    a, s = np.linspace(0, 2 * math.pi, 61) + arm.SEAM, np.linspace(0, 2 * math.pi, 9)
    z = -52 + 4.5 * np.sin(a + .4)
    x, y = arm.outline(z, a, who)
    x1, y1 = arm.outline(z, a + 1e-3, who)
    n = np.stack([y1 - y, x - x1, 0 * x], -1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    line = np.stack([x, y, z], -1) + n * (2.9 - 1.3 * np.sin(a))[:, None]
    P = line + 1.6 * np.cos(s)[:, None, None] * n + 2.35 * np.sin(s)[:, None, None] * np.array([0, 0, 1.0])
    return grid(P, "chain", line)


MADE = {"watch": watch, "bracelet": bracelet}


def rgb(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def spots(x, y, scale, shift=0.0):
    return noise(np.stack([x.ravel(), y.ravel(), np.full(x.size, shift)], 1), scale).reshape(x.shape)


def brass(x, y, colour="#c9a35a", dull=.30):
    """Worn metal: fine scratches, and tarnish in patches."""
    old, fine = spots(x, y, 5, 3), spots(x, y * 9, 2.2, 8)
    col = rgb(colour) * (.86 + .18 * old + .06 * fine)[..., None]
    return dict(col=col, h=.012 * fine, rough=dull + .16 * ease(.5, .9, old) + .06 * fine, metal=np.ones(x.shape), ao=np.ones(x.shape))


def dial(x, y):
    """Cream enamel, a minute track, twelve batons and blued hands at eight minutes past ten."""
    k, n = 4, x.shape[0]
    size = n * k
    mm = size / (x[0, -1] - x[0, 0] + x[0, 1] - x[0, 0])
    ink = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(ink)
    at = lambda turn, r: (size / 2 + mm * r * math.sin(turn), size / 2 + mm * r * math.cos(turn))
    for m in range(60):
        d.line([at(m * math.pi / 30, 11.9), at(m * math.pi / 30, 12.6)], fill=190, width=round(.13 * mm))
    for r in (11.9, 12.6):
        d.ellipse([size / 2 - r * mm, size / 2 - r * mm, size / 2 + r * mm, size / 2 + r * mm], outline=190, width=round(.11 * mm))
    marks = Image.new("L", (size, size), 0)
    e = ImageDraw.Draw(marks)

    def baton(turn, r0, r1, w0, w1, to):
        side = lambda r, w: (at(turn, r)[0] + mm * w * math.cos(turn), at(turn, r)[1] - mm * w * math.sin(turn))
        to.polygon([side(r0, -w0), side(r1, -w1), side(r1, w1), side(r0, w0)], fill=255)
    for m in range(12):
        baton(m * math.pi / 6, 9.1 if m % 3 else 8.2, 11.3, .34 if m % 3 else .5, .34 if m % 3 else .5, e)
    needles = Image.new("L", (size, size), 0)
    g = ImageDraw.Draw(needles)
    hour, minute = 2 * math.pi * (10 + 8 / 60) / 12, 2 * math.pi * 8 / 60
    baton(hour, -1.6, 7.0, .42, .30, g), baton(minute, -1.8, 10.8, .34, .20, g), baton(2 * math.pi * 35 / 60, -2.6, 11.6, .10, .07, g)
    g.ellipse([size / 2 - .85 * mm, size / 2 - .85 * mm, size / 2 + .85 * mm, size / 2 + .85 * mm], fill=255)
    small = lambda im: np.asarray(im.resize((n, n), Image.BOX), np.float32) / 255
    ink, marks, needles = small(ink), small(marks), small(needles)
    r = np.hypot(x - DIAL, y - DIAL)
    col = rgb("#e9dcbc") * (1 - .10 * ease(8, 13.5, r) - .05 * spots(x, y, 3.5))[..., None]
    for cover, shade in ((ink, "#4a3a2a"), (marks, "#8a6a34"), (needles, "#1c2740")):
        col = col + (rgb(shade) - col) * cover[..., None]
    rim = ease(13.0, 13.4, r)
    col = col * (1 - .7 * rim)[..., None]
    return dict(col=col, h=np.zeros(x.shape), rough=np.full(x.shape, .07) + .05 * ease(.6, .9, spots(x, y, 4, 6)), metal=np.zeros(x.shape), ao=1 - .35 * rim)


def strap(x, y):
    """Brown leather, sewn along both edges, with its loose end held down beside the buckle."""
    w = CELLS["strap"][1][1]
    edge = np.minimum(y, w - y)
    grain, soft = spots(x, y, 1.1), spots(x, y, 9, 4)
    pores = ease(.70, .95, spots(x, y, .55, 9))
    col = rgb("#5b3622") * (.80 + .30 * soft + .14 * grain)[..., None]
    h = .06 * grain - .05 * pores + .15 * (soft - .5)
    h -= .30 * bump(edge - 3.3, .5)
    dash = np.abs((x / 2.7) % 1 - .5) < .33
    sewn = bump(edge - 3.3, .32) * dash
    h += .24 * sewn
    col = col + (rgb("#cdb48c") - col) * np.clip(sewn * 1.2, 0, 1)[..., None] * .85
    # worn paler along the edges, darker where the raw side shows
    rub = bump(edge - 1.9, .8) * (.35 + .65 * spots(x, y, 4, 13))
    col = col + (rgb("#a37a52") - col) * (.5 * rub)[..., None]
    col = col * (1 - .55 * ease(1.3, .5, edge))[..., None]
    # holes on one side of the buckle, and the loop that keeps the end down on the other
    far = CELLS["strap"][1][0] - x
    for k in range(4):
        hole = ease(1.0, .7, np.hypot(x - 11 - 6.5 * k, y - w / 2))
        h, col = h - .8 * hole, col * (1 - .85 * hole)[..., None]
    loop = ease(13, 13.5, far) * ease(18.5, 18, far)
    h += .7 * loop
    tail = ease(26, 25.6, far)
    h += .5 * tail * (edge > .8)
    return dict(col=col * (1 - .12 * loop)[..., None], h=h, rough=.62 - .14 * rub + .06 * grain, metal=np.zeros(x.shape), ao=1 - .45 * ease(1.6, .3, edge))


def chain(x, y):
    """Flat links, each lying over the next at a slant."""
    long, w = CELLS["chain"][1]
    count = 36
    turn = y / w * 2 * math.pi
    t = (x / long * count + .30 * np.sin(turn)) % 1
    out = brass(x, y, "#dcae4c", .20)
    link = np.sqrt(np.clip(1 - np.abs(2 * t - 1) ** 2.6, 0, 1))
    slot = ease(.30, .18, np.hypot((t - .5) * 1.15, (np.abs(np.cos(turn)) - 1) * 1.6))
    out["h"] = out["h"] + .95 * link - .55 * slot
    deep = np.clip(ease(.62, .15, link) + .75 * slot, 0, 1)
    out["col"] = out["col"] * (1 - .72 * deep)[..., None]
    out["rough"], out["ao"] = out["rough"] + .25 * deep, 1 - .62 * deep
    return out


PAINT = {"dial": dial, "strap": strap, "chain": chain, "case": lambda x, y: brass(x, y, "#c9a35a", .24), "brass": brass}


def sheet(size):
    """Colour, normal and occlusion-roughness-metal pictures of the strip, lowest row first."""
    k, rows = size / 2048, int(round(STRIP * size))
    col, nor, orm = np.zeros((rows, size, 3)), np.zeros((rows, size, 3)), np.ones((rows, size, 3)) * [1, 1, 0]
    nor[..., 2] = 1
    for name, paint in PAINT.items():
        (x, y, w, h), (wide, tall) = CELLS[name]
        x0, y0, x1, y1 = (int(round(q * k)) for q in (x - 4, y - 4, x + w + 4, y + h + 4))  # a little over the edge
        mx, my = np.meshgrid(((np.arange(x0, x1) + .5) / k - x) / w * wide, ((np.arange(y0, y1) + .5) / k - y) / h * tall)
        out = paint(mx, my)
        gy, gx = np.gradient(out["h"], tall / h / k, wide / w / k)
        n = np.stack([-gx, -gy, np.ones_like(gx)], -1)
        at = slice(y0, y1), slice(x0, x1)
        col[at], nor[at] = out["col"], n / np.linalg.norm(n, axis=-1, keepdims=True)
        orm[at] = np.stack([out["ao"], out["rough"], out["metal"]], -1)
    return col, nor, orm
