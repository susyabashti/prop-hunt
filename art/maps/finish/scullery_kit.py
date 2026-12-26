"""Small parts that the finished kitchen is put together from: prints, panelled fronts, mouldings, crumbs and ice."""
import math

import numpy as np

import kitchen_prints as prints
from mesh import rot_x, rot_y, rot_z
from parts import two_sided

TAU = 2 * math.pi
OUT = rot_x(90)                          # Turns what stands on the ground so that it stands on a wall facing +Z.


# ---------------------------------------------------------------- prints

def printed(k, name, bl, br, tr, tl, crop=(0, 0, 1, 1)):
    """A picture from the printed sheet on four corners, seen from the front. `crop` is a part of it, from its top left corner."""
    l, t, r, b = prints.place(name)
    u0, v0, u1, v1 = l + (r - l) * crop[0], t + (b - t) * crop[1], l + (r - l) * crop[2], t + (b - t) * crop[3]
    return k.face([bl, br, tr, tl], "prints", uv=np.array([(u0, v1), (u1, v1), (u1, v0), (u0, v0)]))


def sheet(k, name, w, h, at=(0, 0, 0), curl=0.0, crop=(0, 0, 1, 1), n=6, back="cardboard:white", tilt=0.0):
    """A piece of paper facing +Z, `at` its middle, whose lower corners curl forward."""
    l, t, r, b = prints.place(name)
    s, v = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, n + 1))
    bend = curl * ((1 - v) ** 2.5 * (.5 + .5 * np.abs(2 * s - 1) ** 2))
    P = np.stack([(s - .5) * w, (v - .5) * h, bend], -1)
    a = crop[0] + s * (crop[2] - crop[0]), crop[1] + (1 - v) * (crop[3] - crop[1])
    with k.placed(at, turn=rot_z(tilt)):
        k.grid(P, "prints", np.stack([l + a[0] * (r - l), t + a[1] * (b - t)], -1))
        if curl:
            k.grid(P - (0, 0, .012), back, P[..., :2] / 2, flip=True)


def wrap(k, name, r, y0, y1, turn=0.0, crop=(0, 0, 1, 1), sides=40, arc=1.0, rows=None):
    """A label round something that stands on the origin. Its middle faces +Z, or `turn` degrees further round.

    `r` is one radius, or a function of the height.
    """
    l, t, rr, b = prints.place(name)
    a = np.linspace(-arc / 2, arc / 2, sides + 1) * TAU - math.pi / 2 + math.radians(turn)
    y = np.linspace(y0, y1, rows or (2 if not callable(r) else 9))
    rad = np.array([r(v) if callable(r) else r for v in y])[:, None]
    P = np.stack([rad * np.cos(a), np.broadcast_to(y[:, None], (len(y), len(a))), -rad * np.sin(a)], -1)
    s, v = np.meshgrid(np.linspace(crop[0], crop[2], sides + 1), np.linspace(crop[3], crop[1], len(y)))
    k.grid(P, "prints", np.stack([l + s * (rr - l), t + v * (b - t)], -1), closed_u=arc == 1)


def carton(k, w, h, d, front=None, side=None, back=None, top=None, mat="cardboard", bevel=.035, lift=.006):
    """A closed box of card with prints on its sides."""
    k.block((w, h, d), mat=mat, bevel=bevel, foot=True, grain="x", skip="-y")
    e = bevel
    for name, yaw, wide, deep in ((front, 0, w, d), (side, 90, d, w), (back or front, 180, w, d), (side, 270, d, w)):
        if name:
            with k.placed((0, 0, 0), yaw):
                x, z = wide / 2 - e, deep / 2 + lift
                printed(k, name, (-x, e, z), (x, e, z), (x, h - e, z), (-x, h - e, z))
    if top:
        x, z = w / 2 - e, d / 2 - e
        printed(k, top, (-x, h + lift, z), (x, h + lift, z), (x, h + lift, -z), (-x, h + lift, -z))


# ---------------------------------------------------------------- joinery

def frame(k, x0, y0, x1, y1, wide, deep, mat, bevel=.04, z=0.0, back=False):
    """Four boards round an opening, whose outside is x0, y0, x1, y1. They stand on Z and face +Z, and have a `back` if anyone can see it."""
    skip = "" if back else "-z"
    m = (y0 + y1) / 2
    for x in (x0 + wide / 2, x1 - wide / 2):
        k.block((wide, y1 - y0, deep), (x, m, z + deep / 2), mat, bevel, grain="y", skip=skip)
    for y in (y0 + wide / 2, y1 - wide / 2):
        k.block((x1 - x0 - 2 * wide + .02, wide, deep), ((x0 + x1) / 2, y, z + deep / 2), mat, bevel, grain="x", skip=skip + "-x+x")


def raised(k, x0, y0, x1, y1, mat="oakwood", stile=.42, deep=.14, z=0.0, grain="y"):
    """A panelled front: a frame with a field that stands out in its middle."""
    frame(k, x0, y0, x1, y1, stile, deep, mat, z=z)
    w, h = x1 - x0 - 2 * stile, y1 - y0 - 2 * stile
    if min(w, h) < .15:
        return
    c = ((x0 + x1) / 2, (y0 + y1) / 2)
    k.quad(*[(c[0] + sx * w / 2, c[1] + sy * h / 2, z + .012) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], mat + ":seam")
    gap, slope = .05, min(.34, w * .2, h * .2)
    a, b = np.array([w / 2 - gap, h / 2 - gap]), np.array([w / 2 - gap - slope, h / 2 - gap - slope])
    f = lambda q, t: [(c[0] + sx * q[0], c[1] + sy * q[1], z + t) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    low, high = f(a, .02), f(b, deep * .86)
    for i in range(4):
        j = (i + 1) % 4
        k.quad(low[i], low[j], high[j], high[i], mat)
    k.block((2 * b[0], 2 * b[1], .05), (*c, z + deep * .86 - .012), mat, .014, grain=grain, skip="-z")


def knob(k, x, y, z, r=.20, mat="enamel:cream"):
    """A round handle on a short neck, facing +Z."""
    k.lathe([(r * .62, 0), (r * .62, r * .12), (r * .34, r * .25), (r * .34, r * .7), (r * .8, r * .95), (r, r * 1.35), (r * .92, r * 1.75), (r * .55, r * 1.98), (0, r * 2.05)], mat, (x, y, z), 20, OUT)


def moulding(k, length, profile, mat, ends=True):
    """A strip along X from 0 to `length`, with an outline of (out, up) points from its foot to its top. It faces +Z."""
    pts = np.asarray(profile, "f8")
    for a, b in zip(pts, pts[1:]):
        if np.abs(a - b).max() < 1e-6:
            continue
        k.quad((0, a[1], a[0]), (length, a[1], a[0]), (length, b[1], b[0]), (0, b[1], b[0]), mat)
    if ends:
        for x, n in ((0, (-1, 0, 0)), (length, (1, 0, 0))):
            k.face([(x, y, z) for z, y in pts], mat, normal=n)


def curve(r0, y0, r1, y1, n=5, hollow=False):
    """Points of a quarter round from (r0, y0) to (r1, y1)."""
    t = np.linspace(0, math.pi / 2, n)
    a, b = (np.sin(t), 1 - np.cos(t)) if not hollow else (1 - np.cos(t), np.sin(t))
    return [(r0 + (r1 - r0) * u, y0 + (y1 - y0) * v) for u, v in zip(a, b)]


SKIRTING = [(0, 0), (.16, 0), (.16, .82), (.13, .86), (.13, .92), *curve(.13, .92, .04, 1.12), (0, 1.14)]
CORNICE = [(0, -1.5), (.10, -1.5), (.14, -1.38), (.14, -1.28), *curve(.14, -1.28, .78, -.42, 7), (.78, -.34), (.92, -.28), (.98, -.14), (.98, 0)]


def screw(k, x, y, z, r=.09, mat="inox", turn=0.0):
    k.lathe([(r, 0), (r * .95, r * .28), (r * .6, r * .46), (0, r * .5)], mat, (x, y, z), 12, OUT)
    k.block((r * 1.3, r * .22, .012), (x, y, z + r * .5), "soot", .002, turn=rot_z(turn), skip="-z")


# ---------------------------------------------------------------- crumbs, drops and ice

def _lump(n=1, seed=3):
    """A rough little stone of 8 or 32 faces, about as wide as 1, with its uvs."""
    P = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], "f8")
    T = [(2, 4, 0), (2, 0, 5), (2, 5, 1), (2, 1, 4), (3, 0, 4), (3, 5, 0), (3, 1, 5), (3, 4, 1)]
    if n > 1:
        P, mids, out = P.tolist(), {}, []

        def mid(a, b):
            key = min(a, b), max(a, b)
            if key not in mids:
                v = np.add(P[a], P[b])
                P.append((v / np.linalg.norm(v)).tolist())
                mids[key] = len(P) - 1
            return mids[key]
        for a, b, c in T:
            x, y, z = mid(a, b), mid(b, c), mid(c, a)
            out += [(a, x, z), (x, b, y), (z, y, c), (x, y, z)]
        P, T = np.array(P), out
    r = np.random.default_rng(seed)
    N = P.copy()
    P = P * r.uniform(.32, .52, (len(P), 1))
    return P, N, P[:, [0, 2]] * .06 + .4, np.array(T)


def crumbs(k, places, sizes, mat, fine=1, flat=.7):
    """Small rough bits. `places` are where they lie."""
    places, sizes = np.asarray(places, "f8").reshape(-1, 3), np.broadcast_to(sizes, len(places))
    turns = [rot_y(a) @ rot_z(b) @ np.diag([s, s * flat, s * c]) for a, b, s, c in zip(k.r.uniform(0, 360, len(places)), k.r.uniform(-25, 25, len(places)), sizes, k.r.uniform(.6, 1, len(places)))]
    k.stamp(_lump(fine), mat, turns, places + np.stack([0 * sizes, sizes * flat * .3, 0 * sizes], 1), k.r.uniform(-.3, .3, (len(places), 2)))


def scattered(k, x0, z0, x1, z1, y, n, clear=lambda x, z: True):
    """Random places on a floor, more of them near its edges, as crumbs are."""
    out = []
    while len(out) < n:
        x, z = k.r.uniform(x0, x1), k.r.uniform(z0, z1)
        if clear(x, z):
            out.append((x, y, z))
    return out


def icicle(k, at, length, r, mat="ice"):
    n = 5
    t = np.linspace(0, 1, n)
    prof = [(max(r * (1 - v) ** .8 * (1 + .12 * math.sin(v * 17 + length * 9)), .004), -length * v) for v in t][::-1]
    k.lathe(prof, mat, at, 7, wobble=.12)


def drift(k, x0, z0, x1, z1, y, high, mat="frost:snow", n=(10, 8), seed=0.0):
    """Frost that has grown on a floor, deepest in its middle, thin at its edges."""
    s, t = np.meshgrid(np.linspace(0, 1, n[0] + 1), np.linspace(0, 1, n[1] + 1))
    edge = np.clip(np.minimum(np.minimum(s, 1 - s), np.minimum(t, 1 - t)) * 4, 0, 1)
    e = 1 + .10 * np.sin(np.arctan2(t - .5, s - .5) * 5 + seed) * (edge < .01)
    P = np.stack([x0 + (x1 - x0) * (.5 + (s - .5) * e), y + .008 + high * edge ** .6 * (.6 + .4 * np.sin(s * 9 + seed) * np.sin(t * 7 + 2 * seed)), z0 + (z1 - z0) * (.5 + (t - .5) * e)], -1)
    k.grid(P, mat, P[..., [0, 2]] / 4, flip=True)


def wall_drift(k, w, h, deep, mat="frost:snow", n=(10, 8), seed=0.0):
    """The same on a wall that faces +Z, with its foot in the middle of the origin."""
    with k.placed((0, 0, 0), turn=OUT):
        drift(k, -w / 2, -h, w / 2, 0, 0, deep, mat, n, seed)


# ---------------------------------------------------------------- pots, bottles and cloth

def bottle(k, h, r, mat, cap="enamel:red", neck=.32, sides=20, label=None, band=(.18, .52)):
    n = r * neck
    body = [(r * .86, 0), (r, r * .12), (r, h * .58), *[(n + (r - n) * math.cos(t) ** .8, h * .58 + h * .20 * math.sin(t)) for t in np.linspace(.2, 1.5, 6)], (n, h * .90)]
    k.turned(body, mat, sharp=(1,), sides=sides)
    k.turned([(n * 1.35, h * .88), (n * 1.35, h * .985), (n * 1.2, h), (0, h)], cap, sharp=(2,), sides=sides)
    if label:
        wrap(k, label, r + .008, h * band[0], h * band[1], sides=sides)


def loop(points, n=8):
    """A smooth line through some points."""
    P = np.asarray(points, "f8")
    Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    out = []
    for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:]):
        for t in np.arange(n) / n:
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array([*out, P[-1]])


def cloth(k, P, mat, slack=None, metres=1.0, thick=.02):
    """A sheet of cloth through a grid of points, seen from both sides."""
    P = np.asarray(P, "f8")
    along = np.concatenate([np.zeros((len(P), 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), axis=1)], 1)
    up = np.concatenate([np.zeros((1, P.shape[1])), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), axis=0)], 0)
    uv = np.stack([along / metres, 1 - up / metres], -1)
    two_sided(k, P, mat, uv, thick, slack)


def tassels(k, a, b, out, n, long, mat):
    a, b, out = np.asarray(a, "f8"), np.asarray(b, "f8"), np.asarray(out, "f8")
    for i in range(n):
        p = a + (b - a) * (i + .5) / n
        q = p + out * long * k.r.uniform(.8, 1.1) + (b - a) / np.linalg.norm(b - a) * k.r.uniform(-.06, .06)
        k.tube([p, (p + q) / 2 + (0, .02, 0), q], .035, mat, 5, radii=(1.2, 1, .7))
