"""Glove cuts. Each one is a set of fields over the bare hand: how thick the glove is, which
material a spot is made of, and the seams, stitches, pads and creases in it.

Everything is described in the hand's own axes (see base.py), so a cut is drawn once and follows
the hand into any grip.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import map_coordinates

from hands.base import FINGERS, LINKS, THUMB_BACK, unit

ZONES = ["main", "panel", "pad", "trim", "lining", "metal", "thread", "skin", "nail"]
Z = {n: i for i, n in enumerate(ZONES)}
_rng = np.random.default_rng(11)
_grid = _rng.random((32, 32, 32)).astype(np.float32)


def noise(p, scale):
    """Smooth noise from 0 to 1. scale is the size of a lump in millimetres."""
    q = np.stack([p[:, i] / scale[i] if np.ndim(scale) else p[:, i] / scale for i in range(3)])
    return map_coordinates(_grid, q.astype(np.float32), order=1 if len(p) > 3_000_000 else 3, mode="grid-wrap")


def ease(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bump(x, width):
    return np.exp(-(x / width) ** 2)


class Sheet:
    """A drawing on the flat of the hand, seen from the back (+1) or the palm (-1)."""
    X0, X1, Z0, Z1, PX = -105.0, 75.0, -40.0, 205.0, 14

    def __init__(self):
        self.im = Image.new("L", (int((self.X1 - self.X0) * self.PX), int((self.Z1 - self.Z0) * self.PX)), 0)
        self.d = ImageDraw.Draw(self.im)

    def px(self, p):
        return ((p[0] - self.X0) * self.PX, (p[1] - self.Z0) * self.PX)

    def line(self, pts, w, value=255):
        q = [self.px(p) for p in pts]
        k = max(1, int(w * self.PX))
        self.d.line(q, value, k, joint="curve")
        for x, y in (q[0], q[-1]):
            self.d.ellipse((x - k / 2, y - k / 2, x + k / 2, y + k / 2), value)
        return self

    def stitch(self, pts, w=.62, on=2.3, off=1.1, value=255):
        P = np.array(pts, float)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        t = .4
        while t + on < s[-1]:
            a = [np.interp(u, s, P[:, 0]) for u in np.linspace(t, t + on, 4)]
            b = [np.interp(u, s, P[:, 1]) for u in np.linspace(t, t + on, 4)]
            self.line(list(zip(a, b)), w, value)
            t += on + off
        return self

    def poly(self, pts, value=255):
        self.d.polygon([self.px(p) for p in pts], value)
        return self

    def dot(self, x, z, r, value=255):
        a, b = self.px((x - r, z - r)), self.px((x + r, z + r))
        self.d.ellipse((*a, *b), value)
        return self

    def at(self, p, soft=0.0):
        a = np.asarray(self.im.filter(ImageFilter.GaussianBlur(soft * self.PX)) if soft else self.im, np.float32) / 255
        return map_coordinates(a, [(p[:, 2] - self.Z0) * self.PX, (p[:, 0] - self.X0) * self.PX], order=1, mode="constant")


def curve(pts, n=14):
    """Smooth path through points."""
    p = np.array(pts, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        for k in range(n):
            t = k / n
            a, b, c, d = p[i - 1:i + 3]
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return [tuple(q) for q in out] + [tuple(p[-2])]


def beside(pts, off):
    """The same path moved sideways."""
    p = np.array(pts, float)
    d = unit(np.gradient(p, axis=0))
    return [tuple(q) for q in p + np.stack([d[:, 1], -d[:, 0]], 1) * off]


class Hand:
    """What a cut needs to know about every point: which finger it is on, how far along, which side."""
    def __init__(self, at, p, n, own):
        """own: how much of each point belongs to each finger, one column per finger."""
        self.p, self.n = p, n
        k = len(p)
        self.finger, self.on = own.argmax(1), own.max(1)
        self.t, self.len, self.r, self.phi = np.zeros(k, np.float32), np.ones(k, np.float32), np.ones(k, np.float32) * 9, np.zeros(k, np.float32)
        self.knots = np.zeros((k, 3), np.float32)  # distance along to the knuckle, middle and end joints
        for i, f in enumerate(FINGERS):
            m = self.finger == i
            if not m.any():
                continue
            ch = np.array([at[b] for b in (LINKS[f] if f == "thumb" else LINKS[f][1:])])
            seg = np.linalg.norm(np.diff(ch, axis=0), axis=1)
            cum = np.concatenate([[0], np.cumsum(seg)])
            q = p[m]
            best, t_, rad, ang = np.full(len(q), 1e9), np.zeros(len(q)), np.zeros(len(q)), np.zeros(len(q))
            for j in range(3):
                z = unit(ch[j + 1] - ch[j])
                back = THUMB_BACK if f == "thumb" else np.array([0, 1.0, 0])
                x = unit(np.cross(back, z)); y = np.cross(z, x)
                rel = q - ch[j]
                s = rel @ z
                lo, hi = (-60 if j == 0 else 0), (seg[j] if j < 2 else 60)
                sc = np.clip(s, lo, hi)
                d = np.linalg.norm(rel - sc[:, None] * z, axis=1)
                take = d < best
                best[take] = d[take]; t_[take] = cum[j] + s[take]
                rad[take] = np.hypot(rel[take] @ x, rel[take] @ y); ang[take] = np.arctan2(rel[take] @ x, rel[take] @ y)
            self.t[m], self.r[m], self.phi[m], self.len[m] = t_, rad, ang, cum[-1]
            self.knots[m] = cum[:3]
        self.back = n[:, 1]
        self.side = np.abs(self.phi)

    def seam(self, phi0, a, b):
        """Distance in millimetres to a line along the finger at angle phi0, live from a to b along it."""
        d = (self.side - phi0) * self.r
        gate = ease(.55, .85, self.on) * (1 - ease(12, 15, self.r)) * ease(a - 1, a, self.t) * (1 - ease(b, b + 1.5, self.t))  # it runs out before the web
        return d, gate


def creases(h, out, amount=1.0):
    """Folds where the fingers bend, and slack leather between thumb and palm."""
    p = h.p
    wob = noise(p, 5.0) - .5
    H = out["h"]
    palm = ease(1.2, 2.1, h.side) * (h.on > .55)
    backs = (1 - ease(.6, 1.35, h.side)) * (h.on > .55)
    for j, (k, w) in enumerate(((0, 1.2), (1, 1.0), (2, .8))):
        d = h.t - h.knots[:, k] + wob * 3.0
        if j:
            H -= amount * .75 * bump(d, .9) * palm * w
            H -= amount * .40 * bump(d + 3.4, .7) * palm * w * noise(p + 9, 7)
            H -= amount * .40 * bump(d - 3.2, .7) * palm * w * noise(p + 19, 7)
            for o, a in ((-3.6, .28), (0, .42), (3.4, .30), (6.6, .16), (-7, .14)):
                H -= amount * a * bump(d + o, .55) * backs * (.4 + 1.1 * noise(p + 31 + o, 4))
    # long soft wrinkles that run around the thumb root and across the palm
    q = p + 6 * np.stack([noise(p + 3, 17), noise(p + 7, 17), noise(p + 11, 17)], 1)
    ridge = 1 - np.abs(noise(q, np.array([22, 22, 7.0])) - .5) * 2
    loose = (1 - ease(.4, .9, h.on * (h.finger > 0))) * (.55 + .45 * (h.back < .3))
    H += amount * .55 * (ridge ** 3 - .3) * loose
    fine = 1 - np.abs(noise(q * 1.7 + 40, np.array([9, 9, 4.0])) - .5) * 2
    H += amount * .16 * (fine ** 4 - .2) * loose


def stitched_seam(h, out, phi0, a, b, dash=True):
    d, g = h.seam(phi0, a, b)
    out["h"] -= (.62 * bump(d, .55) - .34 * bump(np.abs(d) - 1.5, 1.1)) * g
    out["dirt"] = np.maximum(out["dirt"], bump(d, .45) * g)
    if dash:
        for s in (1, -1):
            on = (np.abs(((h.t / 3.3) % 1) - .5) < .34)
            k = (np.abs(d - s * 1.75) < .30) & on & (g > .5)
            out["zone"][k] = Z["thread"]
            out["h"] += .22 * bump(d - s * 1.75, .34) * on * g


def base_fields(h):
    n = len(h.p)
    return dict(h=np.zeros(n, np.float32), form=np.zeros(n, np.float32), zone=np.zeros(n, np.uint8), dirt=np.zeros(n, np.float32))


def full_finger(h, tip=1.0):
    """Everyday thickness of a lined leather glove."""
    f = np.full(len(h.p), 1.5, np.float32)
    f += h.on * (.55 + .5 * ease(0, 40, h.t))
    f += tip * 1.0 * h.on * ease(h.len - 16, h.len + 2, h.t)
    return f


def draw_on(h, out, sheet, back, depth, soft, zone=None, form=0.0, thresh=.5, dirt=0.0):
    side = np.where(h.back > .12, 1, -1) if back == 1 else np.where(h.back < -.02, -1, 1)
    v = sheet.at(h.p, soft) * (side == back)
    out["h"] += depth * v
    out["form"] += form * v
    if zone:
        out["zone"][v > thresh] = Z[zone]
    if dirt:
        out["dirt"] = np.maximum(out["dirt"], v * dirt)
    return v


def panel(h, out, side, pts, zone, raise_=.5, form=.8, thread=True, inset=1.7):
    """A piece sewn on top: a raised patch with a row of stitches just inside its edge."""
    loop = curve([*pts, pts[0]], 10)
    draw_on(h, out, Sheet().poly(loop), side, raise_, .22, zone, form)
    draw_on(h, out, Sheet().line(loop, .5), side, -.35, .12, dirt=.8)
    if thread:
        c = np.mean(pts, 0)
        p = np.array(loop)
        d = unit(c - p)
        inner = [tuple(q) for q in p + d * inset]
        draw_on(h, out, Sheet().line(inner, .7), side, -.22, .18)
        draw_on(h, out, Sheet().stitch(inner), side, .30, .07, "thread", thresh=.45)


def strap(h, out, z0, z1, zone="trim", raise_=1.0, tab=(-6, 22)):
    """A band around the wrist with a snap on the back."""
    z = h.p[:, 2] + 2.0 * np.sin(h.p[:, 0] * .035)
    band = ease(z0, z0 + .9, z) * (1 - ease(z1 - .9, z1, z)) * (h.on < .4)
    out["h"] += raise_ * band * .7
    out["form"] += raise_ * band * .9
    out["zone"][band > .5] = Z[zone]
    for e in (z0, z1):
        out["h"] -= .35 * bump(z - e, .5) * (h.on < .4)
        out["dirt"] = np.maximum(out["dirt"], bump(z - e, .5) * (h.on < .4))
    ang = np.arctan2(h.p[:, 0], h.p[:, 1] + 14) * 30
    for e in (z0 + 1.9, z1 - 1.9):
        dash = np.abs(((ang / 3.3) % 1) - .5) < .34
        k = (np.abs(z - e) < .30) & dash & (h.on < .4)
        out["zone"][k] = Z["thread"]
        out["h"] += .22 * bump(z - e, .34) * dash * (h.on < .4)
    if tab:
        x0, x1 = tab
        c = (z0 + z1) / 2
        s = Sheet().poly(curve([(x0, z0 - 1.2), (x1, z0 - 1.2), (x1 + 4, c), (x1, z1 + 1.2), (x0, z1 + 1.2)], 8))
        draw_on(h, out, s, 1, .55, .15, zone, .7)
        draw_on(h, out, Sheet().line(curve([(x0, z0 - 1.2), (x1, z0 - 1.2), (x1 + 4, c), (x1, z1 + 1.2), (x0, z1 + 1.2)], 8), .5), 1, -.4, .1, dirt=.9)
        cx = x1 - 4
        draw_on(h, out, Sheet().dot(cx, c, 4.4), 1, .55, .12, "metal", .3)
        draw_on(h, out, Sheet().dot(cx, c, 2.7), 1, -.45, .2)
        draw_on(h, out, Sheet().line([(cx + 4.9 * math.cos(a), c + 4.9 * math.sin(a)) for a in np.linspace(0, 6.3, 40)], .5), 1, -.35, .1, dirt=1)


def field(h):
    """Field glove: lined leather, padded knuckles, reinforced palm, snap strap."""
    out = base_fields(h)
    out["form"] += full_finger(h)
    creases(h, out)
    stitched_seam(h, out, 1.72, 6, h.len - 6)
    # knuckle guard: four soft lobes under one sewn-on piece
    arc = [(-37, 77), (-34, 98), (-22, 105), (-1, 107), (20, 101), (40, 90), (47, 79), (43, 66), (22, 74), (0, 77), (-20, 74)]
    panel(h, out, 1, arc, "panel", .5, .9)
    for x, z in ((-23, 91), (-1.5, 92), (17.5, 86), (35.5, 76)):
        draw_on(h, out, Sheet().dot(x, z, 7.6), 1, .5, 2.0, None, 1.5)
    # stretch ribs over the middle joints
    d = h.t - h.knots[:, 1]
    fade = (1 - ease(8.4, 9.5, np.abs(d))) * (1 - ease(1.0, 1.12, h.side)) * (h.on > .6) * (h.finger > 0)
    out["h"] += (.55 * np.abs(np.sin(d * math.pi / 3.1)) ** .7 - .1) * fade
    out["form"] += .5 * fade
    out["dirt"] = np.maximum(out["dirt"], fade * (np.abs(np.sin(d * math.pi / 3.1)) < .25))
    out["zone"][fade > .5] = Z["panel"]
    # centre seam down the back and the thumb gusset
    for path in ([(-33, 74), (-26, 52), (-19, 30), (-14, 12)], [(30, 68), (25, 46), (19, 26), (15, 12)]):
        c = curve(path)
        draw_on(h, out, Sheet().line(c, .5), 1, -.5, .16, dirt=.8)
        draw_on(h, out, Sheet().line(beside(c, 1.8), 1.6).line(beside(c, -1.8), 1.6), 1, .22, .5)
        draw_on(h, out, Sheet().stitch(beside(c, 1.9)).stitch(beside(c, -1.9)), 1, .3, .07, "thread", thresh=.45)
    # palm: a patch across the grip and one on the heel
    panel(h, out, -1, [(-34, 84), (-12, 92), (14, 90), (38, 76), (40, 60), (16, 66), (-10, 68), (-32, 64)], "pad", .5, .7)
    panel(h, out, -1, [(12, 52), (36, 52), (36, 26), (24, 10), (8, 14), (8, 34)], "pad", .5, .9)
    # fingertip pads
    d = h.t - h.knots[:, 2]
    tipz = (d > 2) & (h.side > 1.95) & (h.on > .6)
    out["zone"][tipz] = Z["pad"]
    out["h"] -= .5 * bump(d - 2, .5) * (h.side > 1.9) * (h.on > .6)
    strap(h, out, -13, 7)
    return out


def driver(h):
    """Driving glove: thin, unlined, open knuckles, punched air holes, fine hand stitching."""
    out = base_fields(h)
    out["form"] += full_finger(h, .4) * .62
    creases(h, out, .8)
    stitched_seam(h, out, 1.72, 4, h.len - 5)
    # open knuckles with a rolled edge
    holes = ((-23, 92, 6.6), (-1.5, 93.5, 7.0), (17.5, 87, 6.6), (35.5, 76.5, 5.8))
    for x, z, r in holes:
        s = draw_on(h, out, Sheet().dot(x, z, r), 1, -1.1, .18, "skin", -1.0)
        ring = [(x + (r + 1.1) * math.cos(a), z + (r + 1.1) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 48)]
        draw_on(h, out, Sheet().line(ring, 1.9), 1, .4, .35, "trim", .35)
        draw_on(h, out, Sheet().stitch([(x + (r + 3.1) * math.cos(a), z + (r + 3.1) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 48)], .5, 1.7, .9), 1, .25, .07, "thread", thresh=.45)
    # three raised lines on the back
    for x0, x1 in ((-24, -13), (-1.5, 0), (19, 12)):
        c = curve([(x0, 80 if x0 < 10 else 74), ((x0 + x1) / 2, 56), (x1, 30)])
        draw_on(h, out, Sheet().line(c, 1.5), 1, .75, .35, None, .5)
        draw_on(h, out, Sheet().stitch(beside(c, 1.3), .45, 1.9, 1.0).stitch(beside(c, -1.3), .45, 1.9, 1.0), 1, .2, .07, "thread", thresh=.45)
    # punched holes along the fingers and the palm
    d = h.t - (h.knots[:, 1] + h.knots[:, 0]) / 2 - 2
    u = np.stack([h.phi * h.r / 3.6, d / 3.6], 1)
    q = np.abs(((u + .5) % 1) - .5) * 3.6
    dots = (np.hypot(q[:, 0], q[:, 1]) < .75) & (np.abs(d) < 11) & (h.side < .85) & (h.on > .7) & (h.finger > 0)
    out["h"] -= .8 * dots
    out["dirt"] = np.maximum(out["dirt"], dots * 1.0)
    s = Sheet()
    for i in range(9):
        for j in range(7):
            s.dot(-16 + i * 5 + (j % 2) * 2.5, 38 + j * 4.4, .8)
    draw_on(h, out, s, -1, -.8, .05, dirt=1.6)
    # keyhole at the back of the wrist, closed by a slim strap
    draw_on(h, out, Sheet().poly(curve([(-2, 27), (9, 24), (12, 14), (4, 9), (-6, 12), (-7, 21)], 10)), 1, -1.0, .15, "skin", -.8)
    draw_on(h, out, Sheet().line(curve([(-2, 27), (9, 24), (12, 14), (4, 9), (-6, 12), (-7, 21), (-2, 27)], 10), 1.4), 1, .35, .3, "trim", .3)
    strap(h, out, -12, 3, raise_=.7, tab=(-8, 18))
    return out


def crop(h, out, cut, keep):
    """End the fingers of a glove at `cut` along each of them, with a sewn hem and bare skin beyond.
    keep: the creases, which the skin shows too, only softer."""
    bare = ease(-.35, .35, h.t - cut) * (h.on > .5)
    out["form"] = out["form"] * (1 - bare) + .35 * bare
    d = cut - h.t
    hem = ease(0, .8, d) * (1 - ease(5.2, 6, d)) * (h.on > .5)
    out["h"] += .5 * hem
    out["form"] += .7 * hem
    out["zone"][hem > .5] = Z["trim"]
    for e in (1.5, 4.4):
        dash = np.abs(((h.phi * h.r / 3.0) % 1) - .5) < .33
        k = (np.abs(d - e) < .28) & dash & (h.on > .5)
        out["zone"][k] = Z["thread"]
        out["h"] += .2 * bump(d - e, .32) * dash * (h.on > .5)
    out["h"] -= .3 * bump(d - 5.9, .5) * (h.on > .5)
    skin_ = bare > .5
    out["zone"][skin_] = Z["skin"]
    out["h"] = np.where(skin_, keep * .5, out["h"])
    out["dirt"] = np.where(skin_, 0, out["dirt"])
    # nails
    e = h.t - (h.len - 4.0)
    nail = (np.abs(h.phi) * h.r < 5.2 - .0 * e) & (e > -7.5) & (e < 6.0 - .10 * (h.phi * h.r) ** 2) & (h.on > .6)
    out["zone"][nail & skin_] = Z["nail"]
    lip = bump(np.abs(h.phi) * h.r - 5.4, .55) * (e > -8) * (e < 5) + bump(e + 7.6, .6) * (np.abs(h.phi) * h.r < 5.4)
    out["h"] += np.where(skin_, .35 * np.clip(lip, 0, 1), 0)
    out["dirt"] = np.maximum(out["dirt"], np.where(skin_, .35 * bump(np.abs(h.phi) * h.r - 5.1, .3) * (e > -7.5) * (e < 4), 0))


def fingerless(h):
    """Workshop glove: cropped fingers, heavy cotton, leather palm, bare fingertips."""
    out = base_fields(h)
    cut = np.where(h.finger == 0, h.knots[:, 1] + 13, h.knots[:, 1] + 1.0) + .8 * np.sin(h.phi * 2)
    out["form"] += full_finger(h) + .5
    creases(h, out, 1.0)
    keep = out["h"].copy()
    stitched_seam(h, out, 1.72, 4, cut - 5)
    crop(h, out, cut, keep)
    panel(h, out, 1, [(-34, 74), (-30, 98), (-1, 105), (38, 92), (45, 78), (40, 64), (0, 72)], "panel", .45, .8)
    c = curve([(-24, 72), (-18, 48), (-13, 24), (-11, 12)])
    for path in (c, curve([(28, 66), (22, 44), (17, 24), (15, 12)])):
        draw_on(h, out, Sheet().line(path, .5), 1, -.45, .16, dirt=.8)
        draw_on(h, out, Sheet().stitch(beside(path, 1.7)).stitch(beside(path, -1.7)), 1, .28, .07, "thread", thresh=.45)
    panel(h, out, -1, [(-36, 82), (-12, 90), (14, 88), (40, 74), (42, 40), (30, 14), (8, 12), (-6, 34), (-14, 60)], "pad", .5, .8)
    strap(h, out, -13, 8, raise_=.8, tab=(-10, 20))
    return out


def thumb_seam(h, out):
    """A keystone thumb seam, front and back, ending short of the web, where a seam would smear round the fold."""
    for path, side in (([(-29, 58), (-27, 46), (-22, 30), (-17, 18)], 1), ([(-20, 62), (-12, 54), (-6, 40), (-8, 20)], -1)):
        c = curve(path)
        draw_on(h, out, Sheet().line(c, .5), side, -.5, .16, dirt=.8)
        draw_on(h, out, Sheet().line(beside(c, 1.6), 1.4), side, .22, .5)
        draw_on(h, out, Sheet().stitch(beside(c, 1.7), .5, 2.2, 1.2), side, .26, .07, "thread", thresh=.45)


def work(h):
    """The Hunters' own work glove: soft leather, three stitched points on the back, gathered at the wrist."""
    out = base_fields(h)
    out["form"] += full_finger(h, .5) * .72
    creases(h, out, 1.15)
    stitched_seam(h, out, 1.72, 5, h.len - 5)
    # three points: the leather is pinched into a ridge and sewn through
    for pts in ([(-24, 84), (-19, 62), (-13, 38)], [(-1.5, 88), (-1, 64), (0, 36)], [(20, 81), (16, 60), (11, 38)]):
        c = curve(pts)
        draw_on(h, out, Sheet().line(c, 1.7), 1, .85, .42, None, .55)
        draw_on(h, out, Sheet().line(beside(c, 1.7), .5).line(beside(c, -1.7), .5), 1, -.40, .16, dirt=.6)
        draw_on(h, out, Sheet().stitch(beside(c, .9), .5, 2.2, 1.2).stitch(beside(c, -.9), .5, 2.2, 1.2), 1, .24, .07, "thread", thresh=.45)
    thumb_seam(h, out)
    # a second layer of leather where a tool sits in the palm
    panel(h, out, -1, [(-24, 82), (-10, 90), (14, 88), (38, 75), (40, 58), (18, 60), (-8, 65), (-22, 68)], "panel", .4, .6)
    # elastic at the wrist gathers the leather into small pleats
    z = h.p[:, 2] + 1.6 * np.sin(h.p[:, 0] * .05)
    ang = np.arctan2(h.p[:, 0], h.p[:, 1] + 1)
    puff = np.sin(ang * 23 + 3.4 * (noise(h.p, 9.0) - .5) * 2)
    loose = 1 - ease(.2, .5, h.on)
    pinch = (bump(z - 5, 8.5) + .35 * bump(z + 9, 7)) * loose
    out["h"] += .85 * pinch * puff
    out["form"] -= .5 * bump(z - 5, 6) * loose
    out["dirt"] = np.maximum(out["dirt"], .55 * pinch * ease(.2, 1, -puff))
    for e in (2.6, 7.4):
        out["h"] -= .5 * bump(z - e, .7) * loose
        dash = np.abs(((ang * 28 / 3.0) % 1) - .5) < .34
        k = (np.abs(z - e) < .32) & dash & (h.on < .3)
        out["zone"][k] = Z["thread"]
        out["h"] += .25 * bump(z - e, .36) * dash * loose
    # oil and dust gather at the fingertips and in the palm
    tip = ease(h.len - 26, h.len - 2, h.t) * (h.on > .5) * (.45 + .55 * noise(h.p, 5.0))
    out["dirt"] = np.maximum(out["dirt"], .42 * tip)
    return out


BETWEEN = [(-13, 80), (-10, 58), (-7, 35)], [(8, 79), (7, 57), (4, 34)], [(26, 71), (20, 53), (13, 33)]  # lines on the back, from between the knuckles


def wrist_seam(h, out, at, rows=(-1.7, 1.7)):
    """Where the cuff is set on: a groove right round the wrist with a row of stitches on either side."""
    z = h.p[:, 2] + 1.6 * np.sin(h.p[:, 0] * .05) - at
    loose = 1 - ease(.2, .5, h.on)
    ang = np.arctan2(h.p[:, 0], h.p[:, 1] + 1) * 28
    out["h"] -= .55 * bump(z, .5) * loose
    out["dirt"] = np.maximum(out["dirt"], .8 * bump(z, .45) * loose)
    for e in rows:
        dash = np.abs(((ang / 2.7) % 1) - .5) < .33
        out["zone"][(np.abs(z - e) < .28) & dash & (h.on < .3)] = Z["thread"]
        out["h"] += .22 * bump(z - e, .34) * dash * loose


def thin(h):
    """The Gatecrasher's glove: one thin layer of leather that shows every crease, three lines on the back, a short cuff."""
    out = base_fields(h)
    out["form"] += full_finger(h, .4) * .55
    out["form"] += .9 * ease(14, -6, h.p[:, 2]) * (1 - h.on)  # room for the wrist to bend
    creases(h, out, 1.3)
    stitched_seam(h, out, 1.72, 5, h.len - 5)
    # the leather is pinched along each line and sewn through
    for pts in BETWEEN:
        c = curve(pts)
        draw_on(h, out, Sheet().line(c, 1.3), 1, .60, .34, None, .40)
        draw_on(h, out, Sheet().line(beside(c, 1.35), .45).line(beside(c, -1.35), .45), 1, -.40, .14, dirt=.7)
        draw_on(h, out, Sheet().stitch(beside(c, 1.35), .45, 1.7, 1.0).stitch(beside(c, -1.35), .45, 1.7, 1.0), 1, .22, .07, "thread", thresh=.45)
    thumb_seam(h, out)
    # soft leather gathers a little where the wrist bends
    z = h.p[:, 2]
    fold = 1 - np.abs(noise(h.p + 60, np.array([26, 26, 5.0])) - .5) * 2.6
    out["h"] += .55 * np.clip(fold, 0, 1) ** 3 * bump(z - 9, 11) * (1 - ease(.2, .5, h.on))
    wrist_seam(h, out, -2)
    tip = ease(h.len - 24, h.len - 2, h.t) * (h.on > .5) * (.4 + .6 * noise(h.p, 5.0))
    out["dirt"] = np.maximum(out["dirt"], .22 * tip)
    return out


STUDS = [(-23.0, 86.5), (-1.8, 87.0), (17.2, 80.0), (34.6, 69.0)]  # just behind the knuckles, where the back of the hand still holds them


def cropped(h):
    """The Strongman's glove: plain leather cropped at the middle joints, a wide band at the wrist."""
    out = base_fields(h)
    cut = np.where(h.finger == 0, h.knots[:, 1] + 11, h.knots[:, 1] - 1.0) + .8 * np.sin(h.phi * 2)
    out["form"] += full_finger(h, 0) * .85
    out["form"] += .8 * ease(14, -6, h.p[:, 2]) * (1 - h.on)
    creases(h, out, 1.15)
    keep = out["h"].copy()
    stitched_seam(h, out, 1.72, 4, cut - 6)
    crop(h, out, cut, keep)
    for pts in BETWEEN:
        c = curve(pts)
        draw_on(h, out, Sheet().line(c, .5), 1, -.5, .15, dirt=.8)
        draw_on(h, out, Sheet().line(beside(c, 1.5), 1.3).line(beside(c, -1.5), 1.3), 1, .20, .4)
        draw_on(h, out, Sheet().stitch(beside(c, 1.6), .5, 2.1, 1.2).stitch(beside(c, -1.6), .5, 2.1, 1.2), 1, .26, .07, "thread", thresh=.45)
    thumb_seam(h, out)
    panel(h, out, -1, [(-24, 82), (-10, 90), (14, 88), (38, 75), (40, 58), (18, 60), (-8, 65), (-22, 68)], "panel", .4, .6)
    strap(h, out, -14, 9, raise_=.9, tab=None)
    return out


def studded(h):
    """The same glove for the Detective and the Lookout, with a steel stud behind each knuckle."""
    out = cropped(h)
    for x, z in STUDS:
        r = np.hypot(h.p[:, 0] - x, h.p[:, 2] - z) + 9 * (h.back < .1)
        dome = np.sqrt(np.clip(1 - (r / 5.4) ** 2, 0, 1))
        out["form"] += 1.9 * ease(6.2, 4.2, r) * (.55 + .45 * dome)
        out["h"] += 1.1 * dome - .45 * bump(r - 6.0, .7)
        out["zone"][r < 5.4] = Z["metal"]
        out["dirt"] = np.maximum(np.where(r < 5.0, 0, out["dirt"]), bump(r - 5.8, .5))
    return out


def rubber(h):
    """Nonna's washing-up glove: soft moulded rubber with a grip on the palm side."""
    out = base_fields(h)
    out["form"] += .9 + .5 * h.on + .7 * h.on * ease(h.len - 14, h.len + 2, h.t)
    out["form"] += 1.3 * ease(48, 12, h.p[:, 2]) * (1 - h.on)  # loose where the hand bends
    creases(h, out, .62)
    slack = noise(h.p, np.array([26, 26, 11.0])) - .5
    out["h"] += .9 * slack * (1 - ease(.4, .9, h.on))
    # raised lozenges
    x, z = np.where(h.on > .6, h.phi * h.r, h.p[:, 0]), np.where(h.on > .6, h.t, h.p[:, 2])
    row = z / 3.0
    fx, fz = np.abs((x / 4.2 + .5 * (np.floor(row) % 2)) % 1 - .5) * 2, np.abs(row % 1 - .5) * 2
    grip = ease(.98, .60, fx + fz * .8)
    where = np.where(h.on > .6, ease(1.75, 2.0, h.side) * ease(3, 9, h.t), ease(-.45, -.75, h.back) * ease(12, 20, h.p[:, 2]))
    out["h"] += .34 * grip * where
    out["dirt"] = np.maximum(out["dirt"], .10 * where * ease(.3, 0, grip))
    # the faint line where the two halves of the mould met
    d, g = h.seam(1.57, 4, h.len + 4)
    out["h"] += .22 * bump(d, .45) * g
    return out


def leather_cuff(p, outside, along, hem=-33.2):
    """The short loose end of the work glove: a turned hem, sewn down. outside: 1 on the outer face, 0 on the lining.
    along: millimetres from where the cuff is sewn on. hem: how far up the arm the seam of the turned hem runs."""
    n = len(p)
    out = dict(h=.14 * noise(p, 3.0) + .5 * (noise(p, np.array([7, 7, 22.0])) - .5), dirt=np.zeros(n, np.float32), zone=np.where(outside > .5, Z["main"], Z["lining"]).astype(np.uint8))
    ang = np.arctan2(p[:, 0] - 1, (p[:, 1] + 1) * 1.3)
    z = p[:, 2]
    out["h"] -= .42 * bump(z - hem, .5) * outside
    dash = (np.abs(((ang * 27 / 3.0) % 1) - .5) < .34) * outside
    out["zone"][(np.abs(z - hem + 1.2) < .32) & (dash > 0)] = Z["thread"]
    out["h"] += .24 * bump(z - hem + 1.2, .34) * dash
    out["dirt"] = np.maximum(.5 * bump(z - hem, .45) * outside, .5 * (1 - outside))
    # where it is sewn to the glove
    for e in (4.0, 6.0):
        out["h"] -= .34 * bump(along - e, .8) * outside
        out["zone"][(np.abs(along - e) < .32) & (dash > 0)] = Z["thread"]
        out["h"] += .30 * bump(along - e, .34) * dash
    return out


def rubber_cuff(p, outside, along):
    """The long cuff of the rubber glove, ending in a rolled bead."""
    z = p[:, 2]
    fold = noise(p, np.array([24, 24, 6.5])) - .5
    ring = 1 - np.abs(noise(p + 40, np.array([30, 30, 9.0])) - .5) * 3
    out = dict(h=1.3 * fold * bump(z + 34, 22) + .5 * np.clip(ring, 0, 1) ** 3 * bump(z + 36, 26) + .10 * noise(p, 6.0), dirt=np.zeros(len(p), np.float32),
               zone=np.where(outside > .5, Z["main"], Z["lining"]).astype(np.uint8))
    out["h"] = np.where(z > -118.5, out["h"], 0)
    for e in (-117.8,):
        out["dirt"] = np.maximum(out["dirt"], .5 * bump(z - e, .7) * outside)
    out["dirt"] = np.maximum(out["dirt"], .5 * (1 - outside))
    return out


CUTS = {"field": field, "driver": driver, "fingerless": fingerless, "work": work, "rubber": rubber, "thin": thin, "studded": studded, "cropped": cropped}
# Gloves with a longer cuff: its painter, its profile from the hand backwards as
# (z, distance from the arm), and how far it is sewn over the glove.
CUFFS = {
    "thin": (lambda *at: leather_cuff(*at, hem=-28.5), [(-25, 2.1), (-29, 2.5), (-33, 2.8), (-37.4, 3.0), (-38.6, 2.9), (-38.8, 2.3), (-36.5, 1.7), (-28, 1.4), (-14, .5)], 1.6),
    "studded": (leather_cuff, [(-25, 2.7), (-29, 3.0), (-33, 3.2), (-36.8, 3.4), (-38.0, 3.3), (-38.2, 2.6), (-36, 1.9), (-28, 1.5), (-14, .5)], 2.0),
    "cropped": (lambda *at: leather_cuff(*at, hem=-41.2), [(-25, 2.7), (-31, 3.0), (-38, 3.2), (-44.8, 3.4), (-46.0, 3.3), (-46.2, 2.6), (-44, 1.9), (-30, 1.5), (-14, .5)], 2.0),
    "work": (leather_cuff, [(-25, 2.0), (-29, 2.5), (-33, 3.0), (-36.5, 3.5), (-37.8, 3.4), (-38, 2.6), (-36, 1.9), (-28, 1.5), (-14, .5)], 2.2),
    "rubber": (rubber_cuff, [(-26, 2.2), (-30, 3.0), (-34, 2.2), (-38, 2.9), (-43, 2.2), (-49, 2.9), (-58, 2.9), (-70, 3.3), (-84, 3.8), (-98, 4.3), (-111, 4.8), (-117.5, 5.0),
                             (-119, 6.2), (-121, 7.2), (-123.2, 7.2), (-125, 6.0), (-125, 4.4), (-122, 3.2), (-112, 2.6), (-96, 2.0), (-80, 1.6), (-62, 1.0), (-42, .6), (-20, .2)], 0),
}
