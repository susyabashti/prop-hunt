"""Tools to draw tattoos: white lines on black, which bare.painter() puts into the skin."""
import numpy as np
from PIL import ImageFilter


def done(im, soft=2.2):
    """Old ink: the lines have spread a little."""
    return np.asarray(im.filter(ImageFilter.GaussianBlur(soft)), np.float32) / 255


def star(d, x, y, r, fill, inner=0.42, turn=0):
    t = np.radians(-90 + turn + 36 * np.arange(10))
    rr = np.where(np.arange(10) % 2 == 0, r, r * inner)
    d.polygon([(x + q * np.cos(a), y + q * np.sin(a)) for q, a in zip(rr, t)], fill=fill)


def rope(d, pts, w):
    """A laid rope: two edges and slanted strands."""
    P = np.asarray(pts, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    s = np.arange(0, L[-1], w * 0.62)
    Q = np.stack([np.interp(s, L, P[:, j]) for j in range(2)], 1)
    T = np.gradient(Q, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    S = np.stack([-T[:, 1], T[:, 0]], 1)
    d.line([tuple(p) for p in Q], fill=0, width=int(w))
    for k in (-0.5, 0.5):
        d.line([tuple(p) for p in Q + S * k * w], fill=255, width=8)
    for q, t, n in zip(Q, T, S):
        d.line([tuple(q - n * w * 0.42 - t * w * 0.30), tuple(q + t * w * 0.02), tuple(q + n * w * 0.42 + t * w * 0.30)], fill=235, width=8)
