"""Work in texture space: turn a mesh with UVs into maps of position and normal, one value per texel."""
import numpy as np


def raster(uv, tri, vals, res):
    """uv (n,2) in 0..1, tri (m,3), vals (n,k) -> image (res,res,k) and a mask. Row 0 is the top of the picture."""
    k = vals.shape[1]
    out = np.zeros((res * res, k), np.float32)
    hit = np.zeros(res * res, bool)
    P = np.stack([uv[:, 0] * res - 0.5, (1 - uv[:, 1]) * res - 0.5], 1)
    T = P[tri]
    lo = np.floor(T.min(1)).astype(int)
    hi = np.ceil(T.max(1)).astype(int)
    size = (hi - lo).max(1) + 1
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    ok = np.abs(det) > 1e-9
    for s0, s1 in ((0, 4), (4, 8), (8, 16), (16, 32), (32, 64), (64, 128), (128, 4096)):
        pick = np.nonzero(ok & (size > s0) & (size <= s1))[0]
        if not len(pick):
            continue
        n = min(s1, int(size[pick].max()))
        gy, gx = np.mgrid[0:n, 0:n]
        gx, gy = gx.ravel(), gy.ravel()
        step = max(1, int(3e7 // (len(gx) * 8)))
        for q in range(0, len(pick), step):
            i = pick[q:q + step]
            X, Y = lo[i, 0][:, None] + gx, lo[i, 1][:, None] + gy
            dx, dy = X - a[i, 0][:, None], Y - a[i, 1][:, None]
            d = det[i][:, None]
            u = (dx * (c[i, 1] - a[i, 1])[:, None] - (c[i, 0] - a[i, 0])[:, None] * dy) / d
            v = ((b[i, 0] - a[i, 0])[:, None] * dy - dx * (b[i, 1] - a[i, 1])[:, None]) / d
            e = 1e-3
            inn = (u >= -e) & (v >= -e) & (u + v <= 1 + e) & (X >= 0) & (Y >= 0) & (X < res) & (Y < res)
            r, col = np.nonzero(inn)
            idx = Y[r, col] * res + X[r, col]
            w = np.stack([1 - u[r, col] - v[r, col], u[r, col], v[r, col]], 1).astype(np.float32)
            t = tri[i[r]]
            out[idx] = vals[t[:, 0]] * w[:, :1] + vals[t[:, 1]] * w[:, 1:2] + vals[t[:, 2]] * w[:, 2:]
            hit[idx] = True
    return out.reshape(res, res, k), hit.reshape(res, res)


def pad(img, mask, px=8):
    """Grow the painted islands outward so mip-maps do not bleed."""
    img, m = img.copy(), mask.copy()
    for _ in range(px):
        acc = np.zeros_like(img, np.float32)
        cnt = np.zeros(m.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            s = np.roll(m, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * (s[..., None] if img.ndim == 3 else s)
            cnt += s
        new = ~m & (cnt > 0)
        img[new] = acc[new] / (cnt[new][:, None] if img.ndim == 3 else cnt[new])
        m |= new
    return img


def gradient(P, h, mask):
    """Slope of a height map (metres) along the surface, as a vector in space."""
    def d(a, ax):
        f, b = np.roll(a, -1, ax), np.roll(a, 1, ax)
        mf, mb = np.roll(mask, -1, ax) & mask, np.roll(mask, 1, ax) & mask
        if a.ndim == 3:
            mf, mb = mf[..., None], mb[..., None]
        n = mf.astype(np.float32) + mb
        return (np.where(mf, f - a, 0) + np.where(mb, a - b, 0)) / np.maximum(n, 1)
    Pu, Pv, hu, hv = d(P, 1), d(P, 0), d(h, 1), d(h, 0)
    E, F, G = (Pu * Pu).sum(-1), (Pu * Pv).sum(-1), (Pv * Pv).sum(-1)
    D = np.maximum(E * G - F * F, 1e-16)
    a, b = (G * hu - F * hv) / D, (E * hv - F * hu) / D
    return a[..., None] * Pu + b[..., None] * Pv


def noise(P, freq, seed=0, octaves=1, gain=0.5):
    """Smooth value noise in space, about -1 to 1."""
    rng = np.random.default_rng(seed)
    out = np.zeros(P.shape[:-1], np.float32)
    amp = 1.0
    for o in range(octaves):
        G = rng.standard_normal((32, 32, 32)).astype(np.float32)
        q = P * freq * 2 ** o + rng.uniform(0, 32, 3)
        i = np.floor(q).astype(np.int32)
        f = (q - i).astype(np.float32)
        f = f * f * f * (f * (f * 6 - 15) + 10)
        i &= 31
        j = (i + 1) & 31
        x0, y0, z0, x1, y1, z1 = i[..., 0], i[..., 1], i[..., 2], j[..., 0], j[..., 1], j[..., 2]
        fx, fy, fz = f[..., 0], f[..., 1], f[..., 2]
        l = lambda a, b, t: a + (b - a) * t
        out += amp * l(l(l(G[x0, y0, z0], G[x1, y0, z0], fx), l(G[x0, y1, z0], G[x1, y1, z0], fx), fy),
                       l(l(G[x0, y0, z1], G[x1, y0, z1], fx), l(G[x0, y1, z1], G[x1, y1, z1], fx), fy), fz)
        amp *= gain
    return out


def cells(P, freq, seed=0):
    """Distance to the nearest and second nearest scattered point (F1, F2) and a random number per cell."""
    rng = np.random.default_rng(seed)
    J = rng.random((32, 32, 32, 3)).astype(np.float32)
    q = (P * freq).astype(np.float32)
    i = np.floor(q).astype(np.int32)
    f = q - i
    f1 = np.full(P.shape[:-1], 9, np.float32)
    f2 = f1.copy()
    rid = np.zeros(P.shape[:-1], np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = J[(i[..., 0] + dx) & 31, (i[..., 1] + dy) & 31, (i[..., 2] + dz) & 31]
                e = c + np.array([dx, dy, dz], np.float32) - f
                d = np.sqrt((e * e).sum(-1))
                nearer = d < f1
                f2 = np.where(nearer, f1, np.minimum(f2, d))
                rid = np.where(nearer, c[..., 0], rid)
                f1 = np.where(nearer, d, f1)
    return f1, f2, rid


def blur(a, s):
    """Gaussian blur, s in texels."""
    n = max(1, int(s * 2.6))
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / s) ** 2).astype(np.float32)
    k /= k.sum()
    pad_ = [(n, n), (n, n)] + [(0, 0)] * (a.ndim - 2)
    b = np.pad(a, pad_, mode="edge")
    c = np.zeros_like(b)
    for j, w in enumerate(k):
        c += w * np.roll(b, j - n, 0)
    d = np.zeros_like(b)
    for j, w in enumerate(k):
        d += w * np.roll(c, j - n, 1)
    return d[n:-n, n:-n]


def strokes(res, lines, uv0=(0, 0), uvk=1.0):
    """Distance field of soft lines drawn in UV space. lines: [(points [(u,v,width,depth)…])]. Returns summed depth image."""
    out = np.zeros((res, res), np.float32)
    for pts in lines:
        p = np.asarray(pts, float)
        # smooth the polyline
        t = np.linspace(0, len(p) - 1, len(p) * 8)
        i = np.clip(np.floor(t).astype(int), 0, len(p) - 2)
        f = (t - i)[:, None]
        q = lambda k: p[np.clip(i + k, 0, len(p) - 1)]
        c = 0.5 * (2 * q(0) + (q(1) - q(-1)) * f + (2 * q(-1) - 5 * q(0) + 4 * q(1) - q(2)) * f ** 2 + (3 * q(0) - q(-1) - 3 * q(1) + q(2)) * f ** 3)
        c[:, 0] = (c[:, 0] - uv0[0]) * uvk * res
        c[:, 1] = (1 - (c[:, 1] - uv0[1]) * uvk) * res
        w = np.maximum(c[:, 2] * uvk * res, 0.35)
        m = w.max() * 3 + 2
        x0, x1 = int(max(0, c[:, 0].min() - m)), int(min(res, c[:, 0].max() + m))
        y0, y1 = int(max(0, c[:, 1].min() - m)), int(min(res, c[:, 1].max() + m))
        if x1 <= x0 or y1 <= y0:
            continue
        Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        best = np.full(X.shape, 1e9, np.float32)
        val = np.zeros(X.shape, np.float32)
        for k in range(len(c) - 1):
            ax, ay, bx, by = c[k, 0], c[k, 1], c[k + 1, 0], c[k + 1, 1]
            dx, dy = bx - ax, by - ay
            s = np.clip(((X - ax) * dx + (Y - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            ww = w[k] + (w[k + 1] - w[k]) * s
            d = np.hypot(X - ax - s * dx, Y - ay - s * dy) / ww
            nearer = d < best
            best = np.where(nearer, d, best)
            val = np.where(nearer, c[k, 3] + (c[k + 1, 3] - c[k, 3]) * s, val)
        out[y0:y1, x0:x1] += val * np.exp(-best ** 2)
    return out
