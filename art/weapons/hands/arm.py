"""The four Hunters' forearms and sleeves, in the hand's own axes: +x little finger, +y back of the
hand, -z from the wrist towards the elbow, millimetres.

A part is a tube described by one function of (angle, row). The game's mesh samples it coarsely and
the painter finely, so folds in the shape and folds in the surface always agree.
Places along the arm were measured on the Hunters' own models, so both views of a Hunter match.
"""
import math

import numpy as np
from scipy.ndimage import map_coordinates

from hands.drape import drape
from hands.gloves import bump, ease, noise

SEAM = -math.pi / 2  # both edges of the texture meet on the palm side

# girth: how thick the forearm is next to the shared hand. Colours come from the Hunters' own values.
HUNTERS = {
    "marshal": dict(girth=1.0, skin="#b0856a", bare=-172, veins=.85, hair=2600, hair_color="#5a4230", freckles=.35, age=.55, red=.5,
                    sleeve=dict(kind="shirt", lip=-128, roll=40, layers=1, loose=9, push=(1.32, 1.24, 1.08, 1.0), color="#cbbd9f", inside="#c2b392", dust="#8f7752", stain=.35)),
    "nonna": dict(girth=.92, skin="#c6987c", bare=-420, veins=.75, hair=260, hair_color="#b7a48c", freckles=1.0, age=1.0, red=.65, sleeve=None),
    "tinker": dict(girth=.90, skin="#7a4f37", bare=-240, veins=.25, hair=240, hair_color="#2a1a12", freckles=0, age=.1, red=.1,
                   sleeve=dict(kind="shirt", lip=-199, roll=50, layers=3, loose=7, push=(1.2, 1.14, 1.06, 1.02), color="#345585", inside="#617da4", dust="#1b2230", stain=.8)),
    "harbormaster": dict(girth=1.05, skin="#bd8d74", bare=-46, veins=.4, hair=0, hair_color="#8a7866", freckles=.5, age=.8, red=.8,
                         sleeve=dict(kind="knit", lip=-14, roll=70, color="#d9ccb0", worn="#8d8068")),
}


def outline(z, a, girth=1.0):
    """The bare forearm at z for angles a."""
    s = -np.asarray(z, float)
    at = [0, 25, 60, 100, 140, 180, 220, 260, 300, 420]
    wide = np.interp(s, at, [23.0, 24.4, 26.8, 30.6, 34.8, 39.0, 42.2, 43.2, 43.0, 43.5])
    tall = np.interp(s, at, [15.5, 17.0, 20.2, 24.8, 29.6, 34.0, 37.2, 38.6, 39.4, 41.0])
    k = (1 + (girth - 1) * ease(15, 80, s)) * (.80 + .20 * ease(8, 34, s))  # slimmer inside the glove, so a bent wrist never pokes out
    c, q = np.cos(a), np.sin(a)
    x, y = wide * np.sign(c) * np.abs(c) ** .89, tall * np.sign(q) * np.abs(q) ** .89
    upper, lower = ease(110, 215, s), 1 - ease(30, 95, s)
    turn = lambda at_, w: bump((a - at_ + math.pi) % (2 * math.pi) - math.pi, w)
    x -= upper * 4.6 * turn(2.65, .55)                      # the long muscle on the thumb side
    y -= upper * 3.2 * turn(-1.1, .75)                      # the flexors below
    x += ease(60, 180, s) * 1.6 * turn(.25, .18)            # the bone along the little-finger side
    y -= 1.7 * lower * (turn(-1.38, .16) + .8 * turn(-1.95, .16))  # two tendons
    y += 1.1 * bump(s - 14, 12) * turn(.95, .35)            # the knob of the wrist
    return x * k + 1.1, y * k - .6 - 3.0 * ease(60, 200, s)


def normals(p, f):
    """Smooth normals that also join across the cut along the arm."""
    key = np.unique(np.round(p, 2), axis=0, return_inverse=True)[1].reshape(-1)
    face = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    sums = np.zeros((key.max() + 1, 3))
    for k in range(3):
        np.add.at(sums, key[f[:, k]], face)
    n = sums[key]
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


class Tube:
    """rows: the profile, from the hand backwards, as (z, distance from the skin).
    lift: extra height along the surface as a function of (angle, row, z). loose: see drape()."""
    def __init__(self, rows, seg, girth, lift=None, twist=None, loose=None):
        self.rows, self.seg, self.girth, self.lift, self.twist = np.array(rows, float), seg, girth, lift, twist
        self.long = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(self.rows, axis=0).T))])
        self.moved = None
        if loose:
            start, slack, gap, stiff, seed = loose
            s = np.arange(self.long[start], self.long[-1] + 2.8, 2.8).clip(None, self.long[-1])
            a, sm = np.meshgrid(SEAM + np.linspace(0, 2 * math.pi, 104, endpoint=False), s)
            still = self.at(a, sm, folds=False)
            zs = np.linspace(-430, 0, 300)
            e, n, w, u = (outline(zs, t, girth)[k] for t, k in ((0, 0), (math.pi / 2, 1), (math.pi, 0), (-math.pi / 2, 1)))
            room = zs, (e + w) / 2, (n + u) / 2, (e - w) / 2 + gap, (n - u) / 2 + gap
            self.moved = s[0], 2.8, drape(still, room, np.interp(-still[:, 0, 2], *slack), stiff, seed=seed) - still

    def flat(self, a, s):
        """Middle of the cloth without folds, its outward direction, and z."""
        z, off = np.interp(s, self.long, self.rows[:, 0]), np.interp(s, self.long, self.rows[:, 1])
        x, y = outline(np.minimum(z, 0), a, self.girth)
        x1, y1 = outline(np.minimum(z, 0), a + 1e-3, self.girth)
        n = np.stack([y1 - y, x - x1, 0 * x], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
        return np.stack([x + n[..., 0] * off, y + n[..., 1] * off, z + (self.twist(a, s) if self.twist else 0)], -1), n, z

    def folds(self, a, s):
        """How far the folds move each spot."""
        if self.moved is None:
            return np.zeros((*np.shape(a), 3))
        s0, step, d = self.moved
        d = np.concatenate([d[:, -3:], d, d[:, :4]], 1)
        at = [(s - s0) / step, ((a - SEAM) / (2 * math.pi) % 1) * 104 + 3]
        return np.stack([map_coordinates(d[..., k], at, order=3, mode="nearest") for k in range(3)], -1) * (s > s0)[..., None]

    def at(self, a, s, folds=True):
        p, n, z = self.flat(a, s)
        if folds:
            p = p + self.folds(a, s)
            if self.lift:
                p = p + n * self.lift(a, s, z)[..., None]
        return p

    def mesh(self, v0, v1):
        """Vertices, texture places and triangles. The tube fills the sheet from v0 (hand end) to v1."""
        A, S = np.meshgrid(np.linspace(0, 1, self.seg + 1), self.long)
        P = self.at(SEAM + A * 2 * math.pi, S).reshape(-1, 3)
        uv = np.stack([A, v0 + (v1 - v0) * S / self.long[-1]], -1).reshape(-1, 2)
        i = (np.arange(len(self.long) - 1)[:, None] * (self.seg + 1) + np.arange(self.seg)).reshape(-1)
        w = self.seg + 1
        return P, uv, np.concatenate([np.stack([i, i + w + 1, i + 1], 1), np.stack([i, i + w, i + w + 1], 1)])


def around(a, r, *rest):
    """A place for noise that joins up all the way round."""
    return np.stack([np.cos(a) * r, np.sin(a) * r, *rest], -1).reshape(-1, 3)


def bare(who):
    """Skin. A round end closes the wrist, so a sharply bent hand never shows a gap."""
    h = HUNTERS[who]
    ball = [(9.4 * math.cos(math.radians(t)), -22 * (1 - math.sin(math.radians(t)))) for t in (6, 30, 55, 75)]
    step = 16 if h["sleeve"] else 20
    z = np.linspace(-1, h["bare"], max(4, int(-h["bare"] / step)))
    return Tube(ball + [(k, 0) for k in z], 54, h["girth"])


def shirt(who):
    """A work shirt pushed up the arm: the end is turned back, and the cloth bunches up behind it."""
    h = HUNTERS[who]
    s = h["sleeve"]
    lip, roll, loose, n = s["lip"], s["roll"], s["loose"], s["layers"]
    t = 1.1 + 1.1 * n  # how thick the turned-back part is
    o = loose - 2
    rows = [(lip - 26, o - 3), (lip - 8, o - .5), (lip - 1.3, o + .6), (lip, o + t * .5), (lip - .8, o + t + .4), (lip - 4, o + t + 1.6), (lip - 13, o + t + 2.0),
            (lip - 24, o + t + 2.2), (lip - roll + 5, o + t + 2.4), (lip - roll + .8, o + t + 2.1), (lip - roll, o + t + 1.0), (lip - roll + .8, o + 1.0), (lip - roll - 2, o + .2)]
    z = lip - roll - 2
    for step, off in ((4, 1.8), (5, 3.0), *[(5.6, 3.4)] * 15, *[(9, 3.2)] * 4, (14, 3), (20, 2.6), (28, 2.4), (36, 2)):
        z -= step
        if z > -414:
            rows.append((z, o + off))
    rows.append((-420, o + 2))
    edge = lip - roll

    def slack(a, sm, z):
        shape = np.shape(a)
        q = noise(around(a, 21, z * .5 + 40), 15).reshape(shape) - .5
        return np.where(sm < 24, 1.4, np.where(z > edge - .5, 2.6 if n == 1 else 1.5, .8)) * q

    def twist(a, sm):
        return (3.4 if n == 1 else 2.2) * np.sin(a - .6) + 1.1 * np.sin(2 * a + 1)

    push = (-edge, -edge + 60, -edge + 130, 420), s["push"]
    return Tube(rows, 52, h["girth"], slack, twist, (12, push, 1.6, .4, 1 + len(who)))


CABLES, CELL = 6, 50.0  # ropes round the sleeve, and how wide one repeat is in millimetres


def rope(x, y):
    """Two strands of knit twisting round each other. Returns height, and the place across and along the strand."""
    best, across = np.full(np.shape(x), -9.0), np.zeros(np.shape(x))
    for k in (0, 1):
        t = y / 21.0 * math.pi + k * math.pi
        c = 4.9 * np.tanh(1.9 * np.sin(t)) / .956
        d = (x - c) / 5.7
        h = 2.5 * np.sqrt(np.clip(1 - d * d, 0, 1)) + 1.1 * np.cos(t) - 6 * (np.abs(d) >= 1)
        best, across = np.where(h > best, h, best), np.where(h > best, x - c, across)
    return best, across


def cable_cell(a, z):
    """Where a spot lies in the pattern: across the repeat (from its middle) and along the arm."""
    q = (a - SEAM) / (2 * math.pi) * CABLES
    return (q - np.floor(q) - .5) * CELL, z


def knit(who):
    """A fisherman's jumper: a ribbed cuff over the glove, then cables."""
    h = HUNTERS[who]
    lip, roll = h["sleeve"]["lip"], h["sleeve"]["roll"]
    rows = [(lip - 16, 4.6), (lip - 5, 5.6), (lip - .9, 6.4), (lip, 7.8), (lip - .9, 9.2), (lip - 4, 10.0), (lip - 12, 9.6), (lip - 24, 8.8), (lip - 38, 8.0), (lip - 52, 7.4), (lip - 62, 7.4), (lip - roll, 8.4)]
    z = lip - roll
    for step, off in ((6, 11.5), (7, 13.6), (8, 14.6), *[(9.5, 14.6)] * 9, *[(13, 14)] * 6, *[(21, 13)] * 6):
        z -= step
        if z > -414:
            rows.append((z, off))
    rows.append((-420, 13))

    def lift(a, sm, z):
        x, y = cable_cell(a, z)
        r = np.clip(rope(x, y)[0], 0, None)
        soft = noise(around(a, 26, z * .55 + 70), 15).reshape(np.shape(a)) - .5
        return ease(lip - roll, lip - roll - 14, z) * r * .85 + 2.4 * soft

    def twist(a, sm):
        return 1.8 * np.sin(a + .4)

    push = (-lip + roll, -lip + roll + 50, 420), (1.22, 1.16, 1.06)
    return Tube(rows, 60, h["girth"], lift, twist, (11, push, 5.5, .4, 4))


def parts(who):
    """[(what it is, the tube, its share of the sheet from v0 to v1)]"""
    kind = (HUNTERS[who]["sleeve"] or {}).get("kind")
    skin = bare(who)
    if not kind:
        return [("skin", skin, (.004, .996))]
    cover = shirt(who) if kind == "shirt" else knit(who)
    cut = skin.long[-1] / (skin.long[-1] + cover.long[-1])
    return [("skin", skin, (.003, cut - .004)), (kind, cover, (cut + .004, .997))]
