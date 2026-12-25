"""How each material looks up close, painted per texel. Lengths in metres. No light or shadow is painted in."""
import numpy as np

import tex
from skinpaint import rgb, step

TURN = np.linalg.qr(np.array([[0.61, 0.48, -0.63], [-0.29, 0.87, 0.39], [0.74, -0.06, 0.67]]))[0].astype(np.float32)


def n_(p, f, s=0, o=1, g=0.5):
    """Smooth noise, turned and bent a little so that the squares of its grid never show."""
    p = np.asarray(p, np.float32) @ TURN
    if f < 80:
        w = tex.noise(p[None], f * 0.9, s + 71)[0]
        p = p + w[:, None] * np.float32([1, -0.6, 0.4]) * (0.30 / f)
    return tex.noise(p[None], f, s, o, g)[0]


c_ = lambda p, f, s=0: [q[0] for q in tex.cells(np.asarray(p, np.float32)[None], f, s)]


def base(t, col):
    return np.broadcast_to(rgb(col).astype(np.float32), t.P.shape).copy()


def mix(C, col, k):
    c = rgb(col).astype(np.float32) if isinstance(col, str) else col
    return C + (c - C) * np.clip(np.broadcast_to(np.asarray(k, np.float32), len(C)), 0, 1)[:, None]


def shade(C, k):
    return C * k[:, None]


def line(p, pts):
    """Distance of 2D points to a polyline, and how far along it."""
    pts = np.asarray(pts, np.float32)
    best, along = np.full(len(p), 9, np.float32), np.zeros(len(p), np.float32)
    L = 0
    for a, b in zip(pts[:-1], pts[1:]):
        d = b - a
        l = np.hypot(*d)
        s = np.clip(((p - a) @ d) / max(l * l, 1e-12), 0, 1)
        e = np.hypot(*(p - a - s[:, None] * d).T)
        m = e < best
        best, along = np.where(m, e, best), np.where(m, L + s * l, along)
        L += l
    return best, along


def smooth(pts, n=8):
    """A rounded polyline."""
    p = np.asarray(pts, float)
    t = np.linspace(0, len(p) - 1, (len(p) - 1) * n + 1)
    i = np.clip(np.floor(t).astype(int), 0, len(p) - 2)
    f = (t - i)[:, None]
    q = lambda k: p[np.clip(i + k, 0, len(p) - 1)]
    return 0.5 * (2 * q(0) + (q(1) - q(-1)) * f + (2 * q(-1) - 5 * q(0) + 4 * q(1) - q(2)) * f ** 2 + (3 * q(0) - q(-1) - 3 * q(1) + q(2)) * f ** 3)


def stitch(d, along, at=0.0, gap=0.0042, w=0.0009):
    """Thread along a line at distance `at` from it: 1 on the thread, and the little trench round it."""
    e = np.abs(d - at)
    dash = step(0.32, 0.24, np.abs(np.mod(along / gap, 1) - 0.5))
    return step(w, w * 0.45, e) * dash, step(w * 2.6, w * 0.6, e)


def run(P):
    """A length that grows along most seams, for spacing the stitches."""
    return P[:, 2] + 0.62 * np.abs(P[:, 0]) + 0.48 * P[:, 1]


# ---------------------------------------------------------------- the materials

def denim(t, col="#2f4058", fade="#8796a6", dirt="#8a7458", worn=0, ridge=0):
    Q = t.Q
    slub = n_(Q * (1, 1, 0.07), 900, 1, 2) * 0.6 + n_(Q * (0.10, 0.10, 1), 1100, 2) * 0.4
    big = n_(Q, 9, 3, 3)
    C = base(t, col)
    f = np.clip(0.16 + 0.10 * big + 0.13 * slub + worn + 0.9 * ridge, 0, 0.95)
    C = mix(C, fade, f)
    C = shade(C, 1 + 0.10 * slub)
    h = 0.00006 * slub
    return C, h, np.full(len(Q), 0.88, np.float32)


def cotton(t, col="#cbbd9f"):
    Q = t.Q
    w = n_(Q * (1, 1, 0.12), 700, 1) * 0.5 + n_(Q * (0.12, 0.12, 1), 800, 2) * 0.5
    big = n_(Q, 11, 4, 3)
    C = shade(base(t, col), 1 + 0.055 * w + 0.05 * big)
    return C, 0.00005 * w, np.full(len(Q), 0.90, np.float32)


def leather(t, col="#4b2c1c", worn="#8a5c3a", wear=0, grain=1.0, rough=0.50, seed=0, scale=1.0):
    """Full-grain leather: fine cells, stretched creases, rubbed edges."""
    Q = t.P
    f1, f2, r = c_(Q, 520 * scale, seed + 1)
    g1, g2, _ = c_(Q, 230 * scale, seed + 2)
    big = n_(Q, 14, seed + 3, 3)
    mid = n_(Q, 60, seed + 4, 3)
    crack = step(0.10, 0.0, f2 - f1)
    fold = step(0.09, 0.0, g2 - g1) * np.clip(0.4 + mid, 0, 1)
    C = shade(base(t, col), 1 + 0.09 * big + 0.09 * mid)
    k = np.clip(wear + 0.10 * big, 0, 1)
    C = mix(C, worn, k * (0.75 + 0.25 * mid))
    C = shade(C, 1 - 0.22 * crack - 0.12 * fold)
    # scuffs
    sc = step(0.45, 1.3, n_(Q, 95, seed + 7, 4, 0.65)) * step(0.0, 0.9, big + 0.4)
    C = mix(C, worn, 0.30 * sc)
    h = (-0.00007 * crack - 0.00008 * fold + 0.00005 * mid) * grain
    return C, h, np.clip(rough + 0.10 * k + 0.10 * crack + 0.07 * mid + 0.10 * sc, 0.2, 0.95).astype(np.float32)


def felt(t, col="#6a4c34", dust="#a58c6c"):
    Q = t.Q
    f = n_(Q, 900, 1, 2)
    big = n_(Q, 14, 2, 4, 0.6)
    C = shade(base(t, col), 1 + 0.07 * f + 0.10 * big)
    C = mix(C, dust, 0.16 * np.clip(big + 0.2, 0, 1))
    return C, 0.00005 * f, np.full(len(Q), 0.96, np.float32)


def metal(t, col="#b18a48", dark="#4c3518", rough=0.30, seed=0, tarnish=0.5):
    Q = t.P
    big, fine = n_(Q, 120, seed, 3), n_(Q, 900, seed + 1, 2)
    k = np.clip(tarnish * (0.35 + 0.6 * big) + tarnish * 0.7 * step(0.0012, 0.0002, t.edge), 0, 0.9)
    C = mix(base(t, col), dark, k)
    return dict(color=C, rough=(rough + 0.25 * k + 0.05 * fine).astype(np.float32), metal=np.full(len(Q), 1, np.float32) * (1 - 0.35 * k), height=0.00002 * fine)
