"""Thin things that cover a head, cut from a flat drawing: outlines with holes in them, and the shape of the head that they lie on."""
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import gaussian_filter, grey_dilation

import cloth as c
import stuff as st


def closed(p, n):
    """A smooth closed line through p with n points."""
    q = np.concatenate([p[-2:], p, p[:3]])
    f = st.smooth(q, 12)[24:24 + 12 * len(p)]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.concatenate([f, f[:1]]), axis=0), axis=1))]
    f = np.concatenate([f, f[:1]])
    t = np.linspace(0, L[-1], n, endpoint=False)
    return np.stack([np.interp(t, L, f[:, j]) for j in (0, 1)], 1)


def inside(p, q):
    """Which points p lie inside the closed line q."""
    a, b = q, np.roll(q, -1, 0)
    ok = np.zeros(len(p), bool)
    for i in range(0, len(p), 20000):
        x, y = p[i:i + 20000, :1], p[i:i + 20000, 1:]
        hit = (a[:, 1] > y) != (b[:, 1] > y)
        d = np.where(b[:, 1] == a[:, 1], 1e-12, b[:, 1] - a[:, 1])
        ok[i:i + 20000] = (hit & (x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / d + a[:, 0])).sum(1) % 2 == 1
    return ok


def lattice(across, up, grid):
    """Evenly spread points, every other row shifted by half a step."""
    g = np.stack(np.meshgrid(np.arange(across[0], across[1] + 1e-9, grid), np.arange(up[0], up[1] + 1e-9, grid * 0.87)), -1)
    g[1::2, :, 0] += grid / 2
    return g.reshape(-1, 2)


def cut_out(ring, holes, points, near):
    """Triangles that fill the line `ring` without its holes, with these points inside, except those closer than `near` to an edge."""
    loops = [ring, *holes]
    P, E, m = [], [], 0
    for q in loops:
        P.append(q), E.append(np.stack([np.arange(len(q)), (np.arange(len(q)) + 1) % len(q)], 1) + m)
        m += len(q)
    ok = inside(points, ring)
    for q in loops:
        ok &= np.min([np.linalg.norm(points - p, axis=1) for p in q], 0) > near
    for q in holes:
        ok &= ~inside(points, q)
    v, _, f, *_ = delaunay_2d_cdt([Vector(p) for p in np.concatenate([*P, points[ok]])], np.concatenate(E).tolist(), [], 0, 1e-7)
    v, f = np.array(v), np.array([t for t in f if len(t) == 3])
    mid = v[f].mean(1)
    ok = inside(mid, ring)
    for q in holes:
        ok &= ~inside(mid, q)
    f = f[ok]
    a, b = v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]
    area = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    f, area = f[np.abs(area) > 1e-10], area[np.abs(area) > 1e-10]
    return v, np.where((area < 0)[:, None], f[:, ::-1], f)


def hull(H, grid=3.0, face=False, low=-0.150):
    """The head and neck as a distance from the middle of the head, for every direction (up, round), with the ears smoothed in.
    face = keep the shape of the face. low = how far below the eyes the neck still counts. Returns the middle and the distances."""
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    x, F, _ = c.surface(H, 1, lambda p, q: p[2] > eyes[2] + low and abs(p[0]) < 0.10)
    skull, o = c.bvh(*c.compact(x, F)), eyes + (0, 0.095, 0.010)
    az, el = np.radians(np.arange(-180, 180 + grid / 2, grid)), np.radians(np.arange(-81 if face else -72, 90 + grid / 2, grid))
    R, hit = np.zeros((len(el), len(az))), np.zeros((len(el), len(az)))
    for i, e in enumerate(el):
        for j, a in enumerate(az):
            d = np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
            h = skull.ray_cast(Vector(o + d * 0.4), Vector(-d), 0.36)[0]
            hit[i, j] = h is not None
            R[i, j] = np.linalg.norm(np.array(h) - o) if h is not None else 0.070 / max(np.cos(e), 0.3)
    soft = lambda q, s: gaussian_filter(q, s, mode=("nearest", "wrap"))
    if face:  # the eyes and the mouth are holes: go straight across
        k = hit > 0
        R = np.where(k, R, soft(R * k, 2.0) / np.maximum(soft(k.astype(float), 2.0), 1e-3))
    size = lambda d: 2 * int(round(d / grid)) + 1
    ears = np.maximum(R, soft(grey_dilation(R, (size(3), size(6)), mode=("nearest", "wrap")), 3.6 / grid) - 0.001)
    if face:
        k = np.clip((np.abs(np.degrees(az))[None] - 58) / 16, 0, 1) * np.clip((np.degrees(el)[:, None] + 46) / 12, 0, 1)
        R = R * (1 - k) + ears * k
    else:
        R = ears
    return o, RegularGridInterpolator((el, az), R, bounds_error=False, fill_value=None)


def ways(az, el):
    """Directions from the middle of the head."""
    return np.stack([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)], -1)


def ring(o, R, az, z, lift=0.0):
    """Points round the head at these angles and heights, `lift` above it."""
    el = np.zeros(len(az))
    for _ in range(8):
        el = np.arcsin(np.clip((z - o[2]) / (R(np.stack([el, az], 1)) + lift), -0.99, 0.99))
    return o + ways(az, el) * (R(np.stack([el, az], 1)) + lift)[:, None]
