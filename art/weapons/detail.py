"""Shallow surface detail: stamped text, machining marks, chequering, seams and spot welds.

Every weapon lists its marks with `Weapon.mark`. They are projected onto the surface and written
to a texture that finishes read: red and green hold the slope, blue holds how deep a texel lies.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "Marking.ttf")
SCALE = 24  # stencil pixels per millimetre
SLOPE = 1.6  # slope stored as full red or green


def raster(uv, tris, attrs, size):
    """Interpolate vertex attributes into texture space. Returns the filled image and its mask."""
    out = np.zeros((size, size, attrs.shape[1]), np.float32)
    hit = np.zeros((size, size), bool)
    p = uv[tris] * size - .5
    lo, hi = np.floor(p.min(1)).astype(int), np.ceil(p.max(1)).astype(int)
    span = (hi - lo).max(1) + 1
    area = (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0])
    good = np.abs(area) > 1e-9

    def fill(t, x, y):
        a, b, c = p[t, 0], p[t, 1], p[t, 2]
        w1 = ((x - a[:, :1]) * (c[:, 1:] - a[:, 1:]) - (y - a[:, 1:]) * (c[:, :1] - a[:, :1])) / area[t, None]
        w2 = ((y - a[:, 1:]) * (b[:, :1] - a[:, :1]) - (x - a[:, :1]) * (b[:, 1:] - a[:, 1:])) / area[t, None]
        w0 = 1 - w1 - w2
        slack = -1.5 / np.sqrt(np.abs(area[t, None]) + 1e-6)
        inside = (w0 >= slack) & (w1 >= slack) & (w2 >= slack) & (x >= 0) & (y >= 0) & (x < size) & (y < size)
        i, j = np.nonzero(inside)
        q = tris[t[i]]
        out[y[i, j], x[i, j]] = attrs[q[:, 0]] * w0[i, j, None] + attrs[q[:, 1]] * w1[i, j, None] + attrs[q[:, 2]] * w2[i, j, None]
        hit[y[i, j], x[i, j]] = True

    # small triangles go through in batches of one box size, long ones each in their own box
    edge, last = 4, 0
    while edge <= 128:
        pick = np.where(good & (span <= edge) & (span > last))[0]
        oy, ox = (g.ravel() for g in np.mgrid[0:edge, 0:edge])
        for s in range(0, len(pick), max(1, 4_000_000 // (edge * edge))):
            t = pick[s:s + max(1, 4_000_000 // (edge * edge))]
            fill(t, lo[t, 0, None] + ox, lo[t, 1, None] + oy)
        edge, last = edge * 2, edge
    for t in np.where(good & (span > last))[0]:
        oy, ox = (g.ravel()[None] for g in np.mgrid[lo[t, 1]:hi[t, 1] + 1, lo[t, 0]:hi[t, 0] + 1])
        fill(np.array([t]), ox, oy)
    return out, hit


def edges(d, size, reach=1.1):
    """How much of an edge each texel is: 1 on a sharp outside corner, fading out over about a
    millimetre on the faces around it. Bends tighter than about 2 mm count as edges."""
    from scipy.spatial import cKDTree
    v, n, f = d["v"], d["n"], d["f"]
    p, q = v[f], n[f]
    bend = np.zeros(len(f))
    for a, b in ((0, 1), (1, 2), (2, 0)):
        dp, dn = p[:, b] - p[:, a], q[:, b] - q[:, a]
        l = np.linalg.norm(dp, axis=1)
        bend = np.maximum(bend, np.where(l > 1e-5, (dp * dn).sum(1) / np.maximum(l * l, 1e-9), 0))
    size_ = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
    strength = np.clip((bend - .22) / .75, 0, 1) ** .7
    hot = np.where((strength > .02) & (size_ > 1e-6))[0]
    # sample points over the bent faces, close enough together to act as a surface
    pts, val = [], []
    rng = np.random.default_rng(3)
    count = np.minimum(np.ceil(size_[hot] / .12).astype(int) + 2, 400)
    for i, k in zip(hot, count):
        r = rng.random((k, 2)); r[:, 0] = np.sqrt(r[:, 0])
        bary = np.stack([1 - r[:, 0], r[:, 0] * (1 - r[:, 1]), r[:, 0] * r[:, 1]], 1)
        pts.append(bary @ p[i]); val.append(np.full(k, strength[i]))
    pts, val = np.concatenate(pts), np.concatenate(val)
    img, hit = raster(d["uv"], f, v.astype(np.float32), size)
    tree = cKDTree(pts)
    dist, idx = tree.query(img[hit], k=3, distance_upper_bound=reach * 3, workers=-1)
    good = np.isfinite(dist)
    e = np.where(good, val[np.minimum(idx, len(val) - 1)] * np.exp(-(np.where(good, dist, 9) / reach) ** 2 * 1.2), 0).max(1)
    out = np.zeros((size, size), np.float32)
    out[hit] = e
    # carry values past the island borders so filtering never pulls in empty texels
    for _ in range(4):
        gap = out == 0
        up = np.maximum.reduce([np.roll(out, 1, 0), np.roll(out, -1, 0), np.roll(out, 1, 1), np.roll(out, -1, 1)])
        out = np.where(gap & ~hit, up, out)
    return out


def _font(px, name=None):
    return ImageFont.truetype(name or FONT, px)


class Stencil:
    """A small height picture on a plane, in millimetres."""
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0 = x0, y0
        self.w, self.h = max(2, int((x1 - x0) * SCALE)), max(2, int((y1 - y0) * SCALE))
        self.im = Image.new("L", (self.w, self.h), 0)
        self.d = ImageDraw.Draw(self.im)

    def px(self, x, y):
        return ((x - self.x0) * SCALE, self.h - (y - self.y0) * SCALE)

    def done(self, soft):
        return np.asarray(self.im.filter(ImageFilter.GaussianBlur(soft * SCALE)), np.float32) / 255


def draw(kind, args, opts):
    """Returns a Stencil and its picture for one mark."""
    soft = opts.get("soft", .09)
    pad = 1 + soft * 3
    if kind == "text":
        text, x, y, h = args
        f = _font(int(h * SCALE / .72), opts.get("font"))
        l, t, r, b = f.getbbox(text)
        tile = Image.new("L", (r - l + 8, b - t + 8), 0)
        ImageDraw.Draw(tile).text((4 - l, 4 - t), text, 255, font=f)
        if opts.get("turn"):
            tile = tile.rotate(opts["turn"], expand=True)
        w, hh = tile.width / SCALE, tile.height / SCALE
        s = Stencil(x - w / 2 - pad, y - hh / 2 - pad, x + w / 2 + pad, y + hh / 2 + pad)
        s.im.paste(tile, (int(pad * SCALE), int(pad * SCALE)))
    elif kind == "line":
        pts, width = args
        P = np.array(pts, float)
        lo, hi = P.min(0) - width - pad, P.max(0) + width + pad
        s = Stencil(*lo, *hi)
        q = [s.px(*p) for p in P]
        k = max(1, int(width * SCALE))
        s.d.line(q, 255, k, joint="curve")
        for x, y in (q[0], q[-1]):
            s.d.ellipse((x - k / 2, y - k / 2, x + k / 2, y + k / 2), 255)
    elif kind == "outline":
        pts, width = args
        P = np.array([p[:2] for p in pts] + [pts[0][:2]], float)
        return draw("line", (P, width), opts)
    elif kind == "ring":
        x, y, r = args
        k = opts.get("width", .5)
        s = Stencil(x - r - k - pad, y - r - k - pad, x + r + k + pad, y + r + k + pad)
        a, b = s.px(x - r - k / 2, y + r + k / 2), s.px(x + r + k / 2, y - r - k / 2)
        s.d.ellipse((*a, *b), outline=255, width=max(1, int(k * SCALE)))
    elif kind == "dot":
        x, y, r = args
        s = Stencil(x - r - pad, y - r - pad, x + r + pad, y + r + pad)
        s.d.ellipse((*s.px(x - r, y + r), *s.px(x + r, y - r)), 255)
    elif kind == "slot":
        x, y, w, h = args
        s = Stencil(x - w / 2 - pad, y - h / 2 - pad, x + w / 2 + pad, y + h / 2 + pad)
        s.d.rounded_rectangle((*s.px(x - w / 2, y + h / 2), *s.px(x + w / 2, y - h / 2)), h / 2 * SCALE, 255)
    elif kind == "panel":
        P = np.array([p[:2] for p in args[0]], float)
        s = Stencil(*(P.min(0) - pad), *(P.max(0) + pad))
        s.d.polygon([s.px(*p) for p in P], 255)
    elif kind == "star":
        x, y, r = args
        s = Stencil(x - r - pad, y - r - pad, x + r + pad, y + r + pad)
        s.d.polygon([s.px(x + (r if i % 2 == 0 else r * .42) * math.cos(math.pi / 2 + i * math.pi / 5),
                          y + (r if i % 2 == 0 else r * .42) * math.sin(math.pi / 2 + i * math.pi / 5)) for i in range(10)], 255)
    elif kind in ("checker", "stripes", "stipple"):
        P = np.array([p[:2] for p in args[0]], float)
        pitch = args[1]
        s = Stencil(*(P.min(0) - pad), *(P.max(0) + pad))
        s.d.polygon([s.px(*p) for p in P], 255)
        area = s.done(.25)
        yy, xx = np.mgrid[0:s.h, 0:s.w] / SCALE
        a = math.radians(opts.get("turn", 45))
        if kind == "stipple":
            rng = np.random.default_rng(7)
            n = Image.fromarray((rng.random((int(s.h / SCALE / pitch * 2) + 2, int(s.w / SCALE / pitch * 2) + 2)) * 255).astype(np.uint8)).resize((s.w, s.h), Image.BICUBIC)
            return s, area * np.clip((np.asarray(n, np.float32) / 255 - .5) * 2.2 + .5, 0, 1)
        saw = lambda t: 1 - np.abs(((t / pitch) % 1) - .5) * 2
        u = saw(xx * math.cos(a) + yy * math.sin(a))
        if kind == "stripes":
            return s, area * np.clip(u * 1.8 - .4, 0, 1)
        b = math.radians(opts.get("cross", 60)) + a
        v = saw(xx * math.cos(b) + yy * math.sin(b))
        return s, area * np.clip(np.maximum(u, v) * 2.6 - 1.6, 0, 1)
    else:
        raise ValueError(kind)
    return s, s.done(soft)


def bake(w, d, size):
    """Turn a weapon's marks into the detail texture (uint8, size x size x 3)."""
    zone, part = d["zone"].astype(float), d["part"].astype(float)
    img, hit = raster(d["uv"], d["f"], np.concatenate([d["v"] / w.scale, d["n"], zone[:, None], part[:, None]], 1).astype(np.float32), size)
    P, N = img[..., :3], img[..., 3:6]
    H = np.zeros((size, size), np.float32)
    grime = np.zeros((size, size), np.float32)  # how deep, for marks narrow enough to hold dirt
    for kind, side, args, opts in w.marks:
        s, pic = draw(kind, args, opts)
        flat = hit & ((N[..., 1] > .6) if side == "top" else (N[..., 1] < -.6) if side == "bottom" else (N[..., 2] * side > .45))
        x, y = P[..., 0], (P[..., 2] if side in ("top", "bottom") else P[..., 1])
        sx, sy = (x - s.x0) * SCALE, s.h - (y - s.y0) * SCALE
        ok = flat & (sx >= 0) & (sy >= 0) & (sx < s.w - 1) & (sy < s.h - 1)
        if not ok.any():
            print("  mark missed the surface:", kind, side, args[:1])
            continue
        i, j = np.nonzero(ok)
        # keep only the outermost surface under the stencil, so nothing prints on hidden parts
        lift = np.abs(P[i, j, 1 if side in ("top", "bottom") else 2])
        if side == "top":
            lift = P[i, j, 1]
        near = opts.get("reach", 2.5)
        keep = lift > np.percentile(lift, 99) - near
        i, j = i[keep], j[keep]
        u, v = sx[i, j], sy[i, j]
        if side == -1 and kind == "text":  # seen from the other side, so it still reads the right way round
            u = s.w - 1 - u
        a, b = u.astype(int), v.astype(int)
        fu, fv = u - a, v - b
        a1, b1 = np.minimum(a + 1, s.w - 1), np.minimum(b + 1, s.h - 1)
        val = (pic[b, a] * (1 - fu) + pic[b, a1] * fu) * (1 - fv) + (pic[b1, a] * (1 - fu) + pic[b1, a1] * fu) * fv
        H[i, j] -= val * opts.get("depth", .15)
        if opts.get("dirt", True):
            grime[i, j] += val * opts.get("depth", .15)
    if hasattr(w, "relief"):
        r = np.where(hit, w.relief(P, N, img[..., 6]), 0).astype(np.float32)
        H += r
        grime -= np.minimum(r, 0) * getattr(w, "relief_dirt", 1.0)  # a broad hollow holds less dirt than a scratch
    step = d["texel"] / (size / 2048)  # texels per millimetre at this size
    gx = np.zeros_like(H); gy = np.zeros_like(H)
    gx[:, 1:-1] = (H[:, 2:] - H[:, :-2]) / 2 * step
    gy[1:-1] = (H[2:] - H[:-2]) / 2 * step
    inner = hit.copy()
    inner[1:-1, 1:-1] &= hit[:-2, 1:-1] & hit[2:, 1:-1] & hit[1:-1, :-2] & hit[1:-1, 2:]
    gx, gy = np.where(inner, gx, 0), np.where(inner, gy, 0)
    deep = np.clip(.5 + grime * 1.6, 0, 1)
    return (np.clip(np.stack([gx / SLOPE * .5 + .5, gy / SLOPE * .5 + .5, deep], -1), 0, 1) * 255 + .5).astype(np.uint8)
