"""The Hunters' forearms and sleeves, in the hand's own axes: +x little finger, +y back of the
hand, -z from the wrist towards the elbow, millimetres.

A part is a tube described by one function of (angle, row). The game's mesh samples it coarsely and
the painter finely, so folds in the shape and folds in the surface always agree.
Places along the arm were measured on the Hunters' own models, so both views of a Hunter match.
"""
import functools
import math

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import map_coordinates

from hands.drape import drape
from hands.gloves import bump, ease, noise

SEAM = -math.pi / 2  # both edges of the texture meet on the palm side

# Measured on the Hunters' own models (art/characters/tools/arms.py), in millimetres. wide and tall: the bare forearm from
# the little finger to the thumb side and from back to palm, at the places in AT, as far as the elbow. hand: how broad
# it is over the knuckles, and how thick the palm. muscle: how clearly the forearm's shapes show. wrists: what the left and
# the right one wear, see worn.py. ink: a tattoo on one arm: the picture in ink/ (its top towards the elbow), how far its middle is
# from the wrist, where round the arm in degrees (90 the back, 180 the thumb side), and its size in millimetres.
AT = (0, 25, 60, 100, 140, 180, 220)
HUNTERS = {
    "marshal": dict(wide=(67.6, 66.8, 69.2, 81.0, 97.9, 105.2, 99.2), tall=(51.6, 55.7, 62.9, 79.1, 100.9, 109.2, 107.4), hand=(95, 41.2), muscle=1.5,
                    skin="#b0856a", bare=-182, veins=.85, hair=3400, hair_color="#5a4230", freckles=.35, age=.55, red=.5,
                    sleeve=dict(kind="shirt", lip=-132, roll=40, layers=1, loose=12, push=(1.26, 1.20, 1.08, 1.0), color="#cbbd9f", inside="#c2b392", dust="#8f7752", stain=.35)),
    "nonna": dict(wide=(64.5, 64.0, 68.0, 76.7, 86.3, 86.7, 87.0), tall=(48.8, 55.5, 64.7, 79.5, 92.6, 95.4, 87.4), hand=(86, 37.3), muscle=.5,
                  skin="#c6987c", bare=-420, veins=.75, hair=320, hair_color="#b7a48c", freckles=1.0, age=1.0, red=.65, sleeve=None),
    "tinker": dict(wide=(61.3, 60.7, 62.9, 71.2, 80.9, 84.7, 81.0), tall=(46.7, 52.5, 62.3, 76.8, 90.3, 95.8, 90.9), hand=(86, 37.0), muscle=1.1,
                   skin="#7a4f37", bare=-224, veins=.25, hair=300, hair_color="#2a1a12", freckles=0, age=.1, red=.1,
                   sleeve=dict(kind="shirt", lip=-190, roll=50, layers=3, loose=8, push=(1.16, 1.12, 1.06, 1.02), color="#345585", inside="#617da4", dust="#1b2230", stain=.8)),
    "harbormaster": dict(wide=(73.0, 71.8, 72.6, 84.3, 103.7, 113.0, 109.5), tall=(54.0, 58.6, 66.7, 82.5, 102.9, 112.6, 115.5), hand=(98, 43.1), muscle=1.4,
                         skin="#bd8d74", bare=-46, veins=.4, hair=0, hair_color="#8a7866", freckles=.5, age=.8, red=.8,
                         sleeve=dict(kind="knit", lip=-14, roll=70, color="#d9ccb0", worn="#8d8068")),
    "gatecrasher": dict(wide=(68.1, 68.1, 71.2, 81.8, 97.8, 107.6, 103.9), tall=(52.4, 57.1, 64.3, 79.1, 101.1, 112.5, 112.0), hand=(95, 41.1), muscle=1.4,
                        skin="#a97a58", bare=-420, veins=.5, hair=3000, hair_color="#2e2018", freckles=.3, age=.3, red=.35, sleeve=None, wrists=("watch", "bracelet")),
    "detective": dict(wide=(68.5, 68.1, 70.3, 81.2, 98.2, 107.3, 103.2), tall=(51.8, 56.3, 63.9, 78.9, 99.3, 109.3, 110.1), hand=(94, 40.7), muscle=1.4,
                      skin="#b98c72", bare=-420, veins=.6, hair=900, hair_color="#8a6a4c", freckles=.9, age=.65, red=.6, sleeve=None),
    "strongman": dict(wide=(69.4, 69.4, 71.8, 83.1, 98.9, 108.1, 107.2), tall=(53.9, 58.5, 64.6, 83.7, 104.2, 117.3, 115.3), hand=(96, 41.5), muscle=1.6,
                      skin="#a26d50", bare=-420, veins=1.0, hair=3200, hair_color="#241a15", freckles=.25, age=.4, red=.4, sleeve=None, seed=31,
                      ink=dict(side="right", picture="weight", at=-176, turn=110, size=92)),
    "lookout": dict(wide=(68.8, 68.7, 71.1, 84.2, 101.5, 110.0, 107.0), tall=(53.1, 57.6, 64.0, 83.7, 106.5, 117.3, 115.6), hand=(95, 41.1), muscle=1.5,
                    skin="#ae7958", bare=-420, veins=.8, hair=1700, hair_color="#2a211c", freckles=.45, age=.6, red=.75, sleeve=None, seed=47,
                    ink=dict(side="left", picture="compass", at=-173, turn=102, size=88)),
    "blackbeard": dict(wide=(69.9, 69.1, 71.1, 82.6, 100.3, 108.8, 103.8), tall=(53.0, 57.4, 64.9, 80.8, 102.4, 111.5, 111.5), hand=(97, 42.3), muscle=1.4,
                       skin="#8f5f43", bare=-62, veins=.5, hair=0, hair_color="#1d1714", freckles=.3, age=.8, red=.5, seed=61,
                       sleeve=dict(kind="coat", lip=-24, cuff=98, color="#1d1917", worn="#7a6149", thong="#a08a63", buttons=(30, 70))),
    "oldcrow": dict(wide=(68.8, 67.4, 69.2, 79.9, 95.1, 102.3, 98.0), tall=(51.5, 55.9, 64.1, 79.5, 98.2, 105.2, 104.6), hand=(96, 41.9), muscle=1.4,
                    skin="#b58466", bare=-58, veins=.6, hair=0, hair_color="#8d8479", freckles=.35, age=.9, red=.7, seed=71,
                    sleeve=dict(kind="overcoat", lip=-12, color="#29292c", weft="#434143", fleck="#8d877f", dust="#665a4f")),
    "noname": dict(wide=(65.8, 65.4, 68.4, 77.9, 90.9, 98.7, 94.3), tall=(51.1, 55.5, 62.4, 76.7, 97.0, 106.3, 102.5), hand=(94, 40.6), muscle=1.4,
                   skin="#a6785b", bare=-60, veins=.5, hair=0, hair_color="#4a3628", freckles=.5, age=.8, red=.4, seed=83,
                   sleeve=dict(kind="striped", lip=-20, cuff=46, loose=9, push=(1.22, 1.16, 1.08, 1.02), color="#717d8a", dark="#3f4d60", pale="#b9bcb9", thread="#a8a89c", horn="#d8cdb4", dust="#7a6a50")),
    "sniper": dict(wide=(68.5, 68.2, 69.9, 78.9, 93.9, 104.5, 102.9), tall=(51.6, 56.0, 62.6, 75.5, 94.6, 106.5, 109.6), hand=(95, 41.2), muscle=1.4,
                   skin="#b08468", bare=-60, veins=.5, hair=0, hair_color="#5a4330", freckles=.35, age=.7, red=.35, seed=97,
                   sleeve=dict(kind="cuffed", lip=-18, cuff=40, loose=10, push=(1.22, 1.16, 1.09, 1.02), color="#bdae9b", print=("#a5917b", "#85684a", "#cdc1b1"), weave="twill", thread="#8f7d5b", tab="button",
                               dust="#a8977c", stain=.25)),
}


def _measure(s, who, which):
    """A measure of the bare forearm anywhere along it, without a crease where it was taken. Past the elbow it stays."""
    q = HUNTERS[who][which]
    return PchipInterpolator((*AT, 260, 430), (*q, q[-1], q[-1]))(np.clip(s, 0, 430))


def _shape(s, a, who):
    """A forearm before it is brought to its measured size."""
    h = HUNTERS[who]
    wide, tall = _measure(s, who, "wide") / 2, _measure(s, who, "tall") / 2
    c, q = np.cos(a), np.sin(a)
    x, y = wide * np.sign(c) * np.abs(c) ** .89, tall * np.sign(q) * np.abs(q) ** .89
    upper, lower, big = ease(95, 190, s), 1 - ease(30, 95, s), h["muscle"]
    turn = lambda at_, w: bump((a - at_ + math.pi) % (2 * math.pi) - math.pi, w)
    x -= upper * 4.2 * big * turn(2.65, .55)                # the long muscle on the thumb side
    y -= upper * 3.0 * big * turn(-1.1, .75)                # the flexors below
    y += upper * 1.8 * big * turn(1.25, .40)                # the extensors on the back
    x += ease(60, 180, s) * 1.6 * turn(.25, .18)            # the bone along the little-finger side
    y -= 1.7 * lower * (turn(-1.38, .16) + .8 * turn(-1.95, .16))  # two tendons
    y += 1.4 * bump(s - 14, 12) * turn(.95, .35)            # the knob of the wrist
    return x, y


@functools.cache
def _sizes(who):
    """What brings the shape at each place to the measured width and height, with its middle on the arm's axis."""
    s, a = np.meshgrid(np.arange(0, 424, 1.0), np.linspace(0, 2 * math.pi, 361), indexing="ij")
    out = [s[:, 0]]
    for q, size in zip(_shape(s, a, who), ("wide", "tall")):
        low, high = q.min(1), q.max(1)
        out += [(low + high) / 2, _measure(s[:, 0], who, size) / (high - low)]
    return out


def outline(z, a, who, gloved=True):
    """The bare forearm at z for angles a. gloved: slimmer where a glove covers it, so a bent wrist never pokes out."""
    s = -np.asarray(z, float)
    x, y = _shape(s, a, who)
    at, *sizes = _sizes(who)
    mx, kx, my, ky = (np.interp(s, at, q) for q in sizes)
    k = .75 + .25 * ease(10, 32, s) if gloved else 1
    return (x - mx) * kx * k + 1.1, (y - my) * ky * k - .6 - 3.0 * ease(60, 200, s)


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
    def __init__(self, rows, seg, who, lift=None, twist=None, loose=None):
        self.rows, self.seg, self.who, self.lift, self.twist = np.array(rows, float), seg, who, lift, twist
        self.long = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(self.rows, axis=0).T))])
        self.moved = None
        if loose:
            start, slack, gap, stiff, seed = loose
            s = np.arange(self.long[start], self.long[-1] + 2.8, 2.8).clip(None, self.long[-1])
            a, sm = np.meshgrid(SEAM + np.linspace(0, 2 * math.pi, 104, endpoint=False), s)
            still = self.at(a, sm, folds=False)
            zs = np.linspace(-430, 0, 300)
            e, n, w, u = (outline(zs, t, who)[k] for t, k in ((0, 0), (math.pi / 2, 1), (math.pi, 0), (-math.pi / 2, 1)))
            room = zs, (e + w) / 2, (n + u) / 2, (e - w) / 2 + gap, (n - u) / 2 + gap
            self.moved = s[0], 2.8, drape(still, room, np.interp(-still[:, 0, 2], *slack), stiff, seed=seed) - still

    def flat(self, a, s):
        """Middle of the cloth without folds, its outward direction, and z."""
        z, off = np.interp(s, self.long, self.rows[:, 0]), np.interp(s, self.long, self.rows[:, 1])
        x, y = outline(np.minimum(z, 0), a, self.who)
        x1, y1 = outline(np.minimum(z, 0), a + 1e-3, self.who)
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
    deep = .36 * h["tall"][0]
    ball = [(9.4 * math.cos(math.radians(t)), -deep * (1 - math.sin(math.radians(t)))) for t in (0, 30, 55, 75)]
    step = 16 if h["sleeve"] else 20
    z = np.linspace(-1, h["bare"], max(4, int(-h["bare"] / step)))
    if h.get("ink"):  # a row at either end of the tattoo
        for end in _ends(h["ink"]):
            z[np.abs(z - end).argmin()] = end
    return Tube(ball + [(k, 0) for k in z], 54, who)


def _ends(ink):
    return ink["at"] + ink["size"] / 2 + 2, ink["at"] - ink["size"] / 2 - 2


def inked(who):
    """Both arms share one sheet, but a tattoo is on one of them. So the skin under it lies on the sheet twice, and the copy
    has the ink. Returns the rows the copy goes from and to, and how much lower on the sheet it lies."""
    tube = bare(who)
    i, j = (int(np.abs(tube.rows[:, 0] - end).argmin()) for end in _ends(HUNTERS[who]["ink"]))
    v0, v1 = _share(who, tube)
    low = v0 + (v1 - v0) * tube.long[i] / tube.long[-1] - .008
    return i, j, math.floor(low * 512) / 512  # whole texels at any size of sheet


def _share(who, tube):
    """The part of the sheet that the skin of a Hunter without sleeves takes. What only one arm needs lies below."""
    h = HUNTERS[who]
    if h.get("ink"):
        near, far = (np.interp(-end, -tube.rows[:, 0], tube.long) for end in _ends(h["ink"]))
        return .996 - .980 * tube.long[-1] / (tube.long[-1] + far - near), .996
    return (.126 if h.get("wrists") else .004), .996


def onto_ink(who, p, n, uv, f):
    """The arm with the tattoo: the same shape, but part of it shows the copy."""
    i, j, lower = inked(who)
    w = bare(who).seg + 1
    first, last = i * w, (j + 1) * w
    f = np.where(((f >= first) & (f < last)).all(1, keepdims=True), f - first + len(p), f)
    p, n, uv = (np.concatenate([q, q[first:last] - np.array(d)]) for q, d in ((p, 0), (n, 0), (uv, (0, lower))))
    used, f = np.unique(f, return_inverse=True)
    return p[used], n[used], uv[used], f.reshape(-1, 3)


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
    return Tube(rows, 52, who, slack, twist, (12, push, 1.6, .4, 1 + len(who)))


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
    return Tube(rows, 60, who, lift, twist, (11, push, 5.5, .4, 4))


@functools.cache
def coat(who):
    """The sleeve of a heavy leather coat: a broad stiff cuff, turned far back and standing off, and the sleeve that comes out from under it."""
    lip, far = HUNTERS[who]["sleeve"]["lip"], HUNTERS[who]["sleeve"]["lip"] - HUNTERS[who]["sleeve"]["cuff"]
    rows = [(lip - 34, 5.5), (lip - 10, 6.5), (lip - 1.2, 8.0), (lip, 9.8), (lip - 1.2, 11.6), (lip - 6, 12.8), (lip - 20, 14.0), (lip - 40, 15.6), (lip - 60, 17.6), (lip - 80, 20.2),
            (far + 3, 22.6), (far + .4, 22.4), (far, 20.9), (far + .8, 19.4), (far + 8, 17.0), (far + 20, 11.5), (far + 12, 9.6), (far + 4, 9.8)]
    z = far + 4
    for step, off in ((6, 10.2), (6, 10.8), *[(6.4, 11.2)] * 14, *[(9, 11)] * 5, (14, 10.5), (20, 10), (28, 10), (36, 10)):
        z -= step
        if z > -414:
            rows.append((z, off))
    rows.append((-420, 10))

    def lift(a, sm, z):
        """Thick leather does not keep to a circle: the far edge of the cuff waves, and dents stay in it."""
        q = noise(around(a, 24, z * .35 + 90), 16).reshape(np.shape(a)) - .5
        on = (sm < turned_back(rows)) * 1.0
        return on * ease(lip - 4, far, z) * (1.9 * np.sin(2 * a + .7) + 1.1 * np.sin(3 * a + 2.1)) + (.5 + 2.2 * on) * q

    def twist(a, sm):
        return (sm < turned_back(rows)) * (2.6 * np.sin(a + .9) + 1.2 * np.sin(2 * a + .2))

    push = (-far, -far + 50, -far + 120, 420), (1.20, 1.16, 1.07, 1.0)
    return Tube(rows, 50, who, lift, twist, (17, push, 2.2, .55, 9))


def overcoat(who):
    """The sleeve of a long wool overcoat: thick and heavy, so it makes few and broad folds, and a plain hem that stands off the glove."""
    lip = HUNTERS[who]["sleeve"]["lip"]
    rows = [(lip - 34, 7.0), (lip - 10, 7.8), (lip - 1.3, 8.4), (lip, 9.9), (lip - 1.3, 11.4), (lip - 5, 12.0), (lip - 11, 11.9), (lip - 18, 11.9), (lip - 26, 12.0)]
    z = lip - 26
    for step, off in ((7, 12), *[(7, 12)] * 17, *[(10, 11.8)] * 7, (14, 11.5), (20, 11), (28, 11), (36, 11)):
        z -= step
        if z > -414:
            rows.append((z, off))
    rows.append((-420, 11))

    def lift(a, sm, z):
        """Wool this thick keeps the dents it was given, and its hem is never quite round."""
        q = noise(around(a, 24, z * .4 + 130), 17).reshape(np.shape(a)) - .5
        return ease(lip - 90, lip, z) * (1.2 * np.sin(2 * a + 1.9) + .8 * np.sin(3 * a + .4)) + 2.0 * q

    def twist(a, sm):
        return 2.2 * np.sin(a + .5) + 1.0 * np.sin(2 * a + 2)

    push = (-lip + 26, -lip + 80, -lip + 170, 420), (1.11, 1.13, 1.08, 1.0)
    return Tube(rows, 56, who, lift, twist, (8, push, 5.5, .8, 23))


def cuffed(who):
    """A long sleeve: a flat cuff that closes round the glove, and above it the cloth that was pushed up."""
    s = HUNTERS[who]["sleeve"]
    lip, loose = s["lip"], s["loose"]
    seam = lip - s["cuff"]
    rows = [(lip - 16, 4.4), (lip - 5, 5.0), (lip - .7, 5.6), (lip, 6.3), (lip - .7, 7.0), (lip - 3, 7.4), (lip - 12, 7.2), (lip - 22, 7.0), (lip - 32, 6.9), (seam + 1.5, 6.9), (seam, 6.4), (seam - 1.5, 7.6)]
    z = seam - 1.5
    for step, off in ((4, loose), (5, loose + 1.5), *[(5.6, loose + 2)] * 18, *[(10.7, loose + 2)] * 6, *[(18, loose + 1.5)] * 4, *[(30, loose + 1)] * 3):
        z -= step
        if z > -412:
            rows.append((z, off))
    rows.append((-420, loose + 1))

    def lift(a, sm, z):
        q = noise(around(a, 23, z * .5 + 20), 14).reshape(np.shape(a)) - .5
        return np.where(z > seam, .9, 1.6) * q

    def twist(a, sm):
        return 2.0 * np.sin(a - .4) + .8 * np.sin(2 * a + 2)

    push = (-seam, -seam + 50, -seam + 130, 420), s["push"]
    return Tube(rows, 50, who, lift, twist, (11, push, 2.4, .4, 2 + len(who)))


def turned_back(rows):
    """How far along the profile the cuff goes, with the side nobody sees."""
    return float(np.hypot(*np.diff(np.array(rows[:15], float), axis=0).T).sum())


STRIP = .036           # of the sheet, at its lower end, for the buttons
BUTTON, ROUND = 8.6, 3.8  # millimetres from the middle to the edge, and how far it stands out


def buttons(who):
    """Pewter buttons on the back of the cuff, where the wearer sees them."""
    s, out = HUNTERS[who]["sleeve"], []
    tube = coat(who)
    for k in s["buttons"]:
        row = np.interp(k, s["lip"] - tube.rows[3:11, 0], tube.long[3:11])
        at = lambda a, l: tube.at(np.array([[a]]), np.array([[l]]))[0, 0]
        a = 2.25
        p, u, v = at(a, row), at(a + .03, row) - at(a - .03, row), at(a, row + 2) - at(a, row - 2)
        u, v = u / np.linalg.norm(u), v / np.linalg.norm(v)
        n = np.cross(u, v)
        n *= np.sign(n @ (p - [0, 0, p[2]]))
        r = np.array([(0, 1), (.3, .955), (.58, .80), (.80, .55), (.95, .22), (1, -.15), (.92, -.7)])
        t = np.linspace(0, 2 * math.pi, 15)[None, :-1]
        rad, high = r[:, :1] * BUTTON, r[:, 1:] * ROUND
        P = p + (rad * np.cos(t))[..., None] * u + (rad * np.sin(t))[..., None] * v + high[..., None] * n
        uv = np.stack([STRIP / 2 + r[:, :1] * np.cos(t) * STRIP * .42, STRIP / 2 + r[:, :1] * np.sin(t) * STRIP * .42], -1)
        m, c = P.shape[:2]
        i, j = (q.reshape(-1) for q in np.meshgrid(np.arange(m - 1), np.arange(c), indexing="ij"))
        q = [i * c + j, i * c + (j + 1) % c, (i + 1) * c + (j + 1) % c, (i + 1) * c + j]
        f = np.concatenate([np.stack([q[0], q[2], q[1]], 1)[i > 0], np.stack([q[0], q[3], q[2]], 1)])
        P = P.reshape(-1, 3)
        side = np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])
        if (side * (P[f].mean(1) - p)).sum() < 0:
            f = f[:, ::-1]
        out.append((P, normals(P, f), uv.reshape(-1, 2), f))
    return out


def parts(who):
    """[(what it is, the tube, its share of the sheet from v0 to v1)]"""
    kind = (HUNTERS[who]["sleeve"] or {}).get("kind")
    skin = bare(who)
    if not kind:
        return [("skin", skin, _share(who, skin))]
    cover = {"shirt": shirt, "knit": knit, "coat": coat, "overcoat": overcoat, "cuffed": cuffed, "striped": cuffed}[kind](who)
    low = STRIP if HUNTERS[who]["sleeve"].get("buttons") else 0
    cut = low + (1 - low) * skin.long[-1] / (skin.long[-1] + cover.long[-1])
    return [("skin", skin, (low + .003, cut - .004)), (kind, cover, (cut + .004, .997))]
