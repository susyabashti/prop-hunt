"""Skin of the face and neck: colour, roughness and fine relief, painted on the head sheet.

Every person shares one texture layout, so the places named here (in sheet coordinates) fit everybody.
The face lies on its side: u runs from the crown (0) to the throat (0.8), v from ear to ear, 0.5 is the middle."""
import numpy as np
from PIL import Image, ImageDraw

import tex
from tex import blur, cells, noise

EYE_U, EYE_V = 0.255, 0.085  # v is the distance from the middle
LIP_U = 0.511
HAIRLINE = ((0, 0.070), (22, 0.074), (38, 0.086), (50, 0.078), (62, 0.045), (70, 0.012), (76, -0.036), (86, -0.040), (90, 0.018), (112, 0.016), (117, -0.020), (128, -0.070), (180, -0.088))
SCALP_HAIR = (("#3a281b", 26000, 0.80), ("#7d6047", 15000, 0.62), ("#a89a88", 7000, 0.62))  # colour, strands, strength
rgb = lambda h: (np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0)
lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Sheet:
    def __init__(self, P, N, mask):
        self.P, self.N, self.mask = P, N, mask
        self.res = r = P.shape[0]
        y, x = np.mgrid[0:r, 0:r].astype(np.float32)
        self.u, self.v = (x + 0.5) / r, 1 - (y + 0.5) / r
        self.w = np.abs(self.v - 0.5)

    def spot(self, u, v, su, sv, both=True):
        """A soft patch. v is counted from the middle when `both`."""
        c = self.w if both else self.v
        return np.exp(-((self.u - u) / su) ** 2 - ((c - v) / sv) ** 2)

    def lines(self, L, both=True, wobble=0.0, seed=0):
        rng = np.random.default_rng(seed)
        out = []
        for pts in L:
            p = np.asarray(pts, float)
            for s in ((1, -1) if both else (1,)):
                q = p.copy()
                if both:
                    q[:, 1] = 0.5 + s * p[:, 1]
                q[:, :2] += rng.normal(0, wobble, (len(q), 2))
                q[:, 3] *= rng.uniform(0.7, 1.2) if both else 1
                out.append(q)
        return tex.strokes(self.res, out)


def wrinkles(S, age, seed=1, frown=1.0):
    """Folds and lines in millimetres (positive is deeper). age 0..1."""
    rng = np.random.default_rng(seed)
    W = lambda mm: mm * 0.0055  # line half width in sheet units, about 1 mm
    big, mid, fine = [], [], []
    # forehead: long lines that break and wave
    for k, u in enumerate((0.062, 0.088, 0.113, 0.137, 0.158)):
        v = np.linspace(-0.105, 0.105, 12)
        wave = 0.0016 * np.sin(v * 30 + k * 1.7) + 0.9 * v ** 2 + rng.normal(0, 0.0007, 12)
        d = 0.30 * age * np.clip(1 - (np.abs(v) / 0.112) ** 4, 0, 1) * rng.uniform(0.5, 1.15, 12)
        big.append([(u + a, 0.5 + b, W(0.55), c) for a, b, c in zip(wave, v, d)])
        for _ in range(3):
            a0, ln, o = rng.uniform(-0.1, 0.06), rng.uniform(0.03, 0.07), rng.uniform(-0.011, 0.011)
            fine.append([(u + o + 0.9 * t * t, 0.5 + t, W(0.22), 0.10 * age * s) for t, s in zip(np.linspace(a0, a0 + ln, 5), (0.2, 1, 1, 0.8, 0.1))])
    out = S.lines(big, both=False) + S.lines(fine, both=False)
    # between the brows
    mid += [[(0.158, 0.011, W(0.5), 0.02), (0.180, 0.0125, W(0.7), 0.55 * age * frown), (0.205, 0.0155, W(0.8), 0.75 * age * frown), (0.226, 0.021, W(0.6), 0.15 * age * frown)],
            [(0.176, 0.024, W(0.35), 0.0), (0.195, 0.0225, W(0.4), 0.25 * age * frown), (0.212, 0.026, W(0.35), 0.0)]]
    # crow's feet
    for k, a in enumerate(np.linspace(-38, 46, 7)):
        t = np.radians(a)
        r = np.linspace(0.010, 0.040 + 0.020 * rng.random(), 5)
        bend = 0.25 * (r - 0.01) * np.sign(a)
        mid.append([(EYE_U + 0.010 + q * np.sin(t) * 1.25 + b, 0.108 + q * np.cos(t), W(0.36), 0.36 * age * s) for q, b, s in zip(r, bend, (0.3, 1, 0.9, 0.55, 0.05))])
    # under the eye: bag edge and creases
    for k, (du, dep) in enumerate(((0.030, 0.20), (0.044, 0.30), (0.062, 0.42))):
        mid.append([(EYE_U + du * s, v, W(0.45 + 0.15 * k), dep * age * e) for v, s, e in ((0.046, 0.62, 0.3), (0.060, 0.92, 1), (0.080, 1.05, 1), (0.100, 0.92, 0.7), (0.114, 0.70, 0.1))])
    for _ in range(9):
        a, b = rng.uniform(0.28, 0.33), rng.uniform(0.055, 0.105)
        t = rng.normal(0.3, 0.3)
        mid.append([(a + q * np.sin(t), b + q * np.cos(t), W(0.22), 0.10 * age * s) for q, s in ((-0.012, 0), (-0.004, 1), (0.004, 1), (0.012, 0))])
    # upper lid
    mid += [[(0.226 + 0.6 * (v - 0.085) ** 2 * 14, v, W(0.35), 0.22 * e) for v, e in ((0.052, 0.2), (0.068, 1), (0.085, 1), (0.102, 1), (0.114, 0.3))]]
    # nose to mouth, mouth to jaw
    mid += [[(0.368, 0.044, W(0.7), 0.1), (0.395, 0.054, W(1.0), 0.75 * age), (0.430, 0.066, W(1.1), 0.9 * age), (0.470, 0.080, W(1.0), 0.75 * age), (0.505, 0.088, W(0.8), 0.40 * age), (0.535, 0.092, W(0.6), 0.02)],
            [(0.512, 0.060, W(0.5), 0.15), (0.532, 0.068, W(0.6), 0.45 * age), (0.560, 0.074, W(0.7), 0.50 * age), (0.590, 0.076, W(0.6), 0.05)],
            [(0.400, 0.090, W(0.4), 0.0), (0.440, 0.102, W(0.5), 0.24 * age), (0.490, 0.112, W(0.5), 0.24 * age), (0.540, 0.112, W(0.4), 0.0)]]
    # chin crease and lines above the lip
    mid += [[(0.578, 0.0, W(0.9), 0.38), (0.575, 0.020, W(0.8), 0.32), (0.566, 0.040, W(0.6), 0.05)]]
    for v in np.linspace(0.006, 0.050, 9):
        a = rng.uniform(0.018, 0.030)
        mid.append([(0.470 - a, v * 1.05, W(0.22), 0.0), (0.470 - a * 0.5, v * 1.02, W(0.26), 0.16 * age), (0.474, v, W(0.24), 0.10 * age)])
    out += S.lines([m for m in mid if m], wobble=0.0008, seed=seed)
    # neck
    neck = [[(u + 0.012 * np.cos(v * 9), 0.5 + v, W(0.8), 0.38 * age * e) for v, e in ((-0.17, 0), (-0.10, 0.8), (-0.03, 1), (0.04, 1), (0.11, 0.8), (0.17, 0))] for u in (0.700, 0.735, 0.765)]
    return out + S.lines(neck, both=False, wobble=0.002, seed=seed)


def from_ear(P, eyes, k=1.0):
    """Distance from the nearest ear: below 1 is on the ear itself."""
    lean = 0.18  # the top of the ear sits further back than the lobe
    q = np.stack([np.abs(P[..., 0]) - 0.082, P[..., 1] - eyes[1] - 0.086 - lean * (P[..., 2] - eyes[2] + 0.018), P[..., 2] - eyes[2] + 0.018], -1)
    return np.linalg.norm(q / (0.030, 0.019 * k, 0.035 * k), axis=-1)


def hairs(S, where, count, length, seed, width=1.0, comb=None):
    """Short hairs drawn into the texture. where = density map 0..1, length in sheet units. Returns coverage 0..1."""
    rng = np.random.default_rng(seed)
    r = S.res
    p = np.clip(where * S.mask, 0, 1)
    k = rng.integers(0, r * r, count * 12)
    k = k[rng.random(len(k)) < p.ravel()[k]][:count]
    y, x = np.divmod(k, r)
    im = Image.new("L", (r * 2, r * 2), 0)
    d = ImageDraw.Draw(im)
    u, v = (x + 0.5) / r, 1 - (y + 0.5) / r
    a = comb(u, v) if comb else np.zeros(len(k))
    a = a + rng.normal(0, 0.45, len(k))
    L = length * rng.uniform(0.5, 1.3, len(k)) * r * 2
    x0, y0 = x * 2 + rng.random(len(k)) * 2, y * 2 + rng.random(len(k)) * 2
    x1, y1 = x0 + np.cos(a) * L, y0 - np.sin(a) * L
    g = rng.integers(120, 256, len(k))
    for i in range(len(k)):
        d.line([(x0[i], y0[i]), (x1[i], y1[i])], fill=int(g[i]), width=max(1, int(round(width * 2))))
    return np.asarray(im.resize((r, r), Image.BOX), np.float32) / 255


def combed(N, back=0.8, down=0.75):
    """Which way short hair lies: back over the sides of the head, straight down at the nape."""
    return np.stack([0 * N[..., 0], back * (1 - step(0.25, 0.80, N[..., 1])), np.full(N.shape[:-1], -down)], -1)


def strands(S, where, count, metres, seed, want, spread=0.22, width=1.0, seg=5):
    """Longer hair drawn into the texture, combed along a direction in space. metres = strand length. Returns coverage 0..1."""
    rng = np.random.default_rng(seed)
    P, r = S.P, S.res
    p = (np.clip(where, 0, 1) * S.mask).ravel()
    k = rng.integers(0, r * r, count * 14)
    k = k[rng.random(len(k)) < p[k]][:count]
    y, x = (q.astype(float) for q in np.divmod(k, r))
    want = np.asarray(want, float)
    D = (want.reshape(-1, 3)[k] if want.ndim > 1 else want) + rng.normal(0, spread, (len(k), 3))
    L = metres * rng.uniform(0.6, 1.25, len(k)) / seg
    X, Y = [x + rng.random(len(k))], [y + rng.random(len(k))]
    for _ in range(seg):
        i, j = np.clip(Y[-1].astype(int), 2, r - 3), np.clip(X[-1].astype(int), 2, r - 3)
        a, b = (P[i, j + 1] - P[i, j - 1]) / 2, (P[i + 1, j] - P[i - 1, j]) / 2
        aa, ab, bb, da, db = ((a * a).sum(1), (a * b).sum(1), (b * b).sum(1), (D * a).sum(1), (D * b).sum(1))
        det = np.maximum(aa * bb - ab * ab, 1e-14)
        dx, dy = (da * bb - db * ab) / det, (db * aa - da * ab) / det
        ln = np.sqrt(np.maximum(dx * dx * aa + 2 * dx * dy * ab + dy * dy * bb, 1e-12))
        go = np.clip(np.stack([dx, dy]) / ln * L, -r * 0.03, r * 0.03)
        X.append(X[-1] + go[0]), Y.append(Y[-1] + go[1])
    X, Y = np.stack(X, 1) * 2, np.stack(Y, 1) * 2
    im = Image.new("L", (r * 2, r * 2), 0)
    d = ImageDraw.Draw(im)
    g = rng.integers(130, 256, len(k))
    w = max(1, int(round(width * 2 * r / 2048)))
    for i in range(len(k)):
        d.line(list(zip(X[i], Y[i])), fill=int(g[i]), width=w)
    return np.asarray(im.resize((r, r), Image.BOX), np.float32) / 255 * S.mask


def flesh(P):
    """What skin is like everywhere at these places: relief, pores, fine lines, uneven colour and spots. The face and bare bodies share it."""
    f1, _, rid = cells(P, 760, 5)
    g1, g2, _ = cells(P, 1500, 6)
    a1, _, r1 = cells(P, 170, 51)
    a2, _, r2 = cells(P, 420, 52)
    return dict(n1=noise(P, 70, 11, 3), n2=noise(P, 260, 12, 2), pore=np.exp(-(f1 / 0.26) ** 2) * (0.35 + 0.65 * rid), lines=step(0.14, 0.0, g2 - g1),
                mott=noise(P, 38, 31, 4, 0.6), mot2=noise(P, 140, 32, 3, 0.6), spots=(a1, r1), dots=(a2, r2))


def paint(P, N, mask, scalp=None, eyes=(0, -0.13, 1.69), hairline=HAIRLINE, base="#c99274", age=0.8, red=1.0, sun=1.0, freckles=0.4, stubble=1.0, stubble_color="#4a3a30", lips="#a8665a", seed=3, beard=None, lash=None, scar=True, scalp_hair=SCALP_HAIR, comb=None, folds="#7d3f33", frown=1.0, like=None, full=0.0, brow=None, rim=None, balls=(), white=None, grime=0.0, soot=0.0, lip_hair=None, shaven=None):
    S = Sheet(P, N, mask)
    u, w = S.u, S.w
    R = S.res
    mm = 0.001
    # ---- regions
    nose = np.clip(S.spot(0.375, 0.0, 0.050, 0.042) + 0.6 * S.spot(0.32, 0.0, 0.07, 0.022), 0, 1)
    cheek = S.spot(0.375, 0.135, 0.075, 0.070)
    forehead = step(0.215, 0.17, u) * step(0.20, 0.13, w)
    lid = np.clip(S.spot(EYE_U, EYE_V, 0.040, 0.042) * 1.5, 0, 1)
    socket = S.spot(EYE_U + 0.018, EYE_V - 0.005, 0.055, 0.058)
    q = (w / 0.0575)
    up, lo = 0.470 - full + 0.034 * np.clip(q, 0, 1.4) ** 2.2 + 0.004 * np.exp(-(w / 0.012) ** 2), 0.557 - 0.040 * np.clip(q, 0, 1.4) ** 2.4
    lip = step(up - 0.006, up + 0.004, u) * step(lo + 0.007, lo - 0.004, u) * step(0.064, 0.054, w)
    ear = step(1.25, 0.8, from_ear(P, eyes))
    inside = (u < 0.10) & (S.v < 0.10)
    neck = step(0.66, 0.72, u) * (1 - step(0.85, 0.86, u))
    if beard is None:
        beard = step(0.420, 0.520, u + 0.35 * np.clip(w - 0.10, 0, 1)) * step(0.735, 0.675, u) * step(0.245, 0.200, w)
        beard = np.maximum(beard, step(0.415, 0.440, u) * step(0.080, 0.065, w) * step(0.5, 0.48, u))  # moustache
        side = step(0.262, 0.235, w) * step(0.155, 0.225, w) * step(0.20, 0.42, u) * step(0.60, 0.5, u)
        beard = np.maximum(beard, side) * (1 - lip) * (1 - 0.65 * S.spot(0.572, 0.028, 0.012, 0.018))
    # ---- relief, in metres
    fl = flesh(P)
    n1, n2, pore, lines, mott, mot2 = (fl[k] for k in ("n1", "n2", "pore", "lines", "mott", "mot2"))
    wr = wrinkles(S, age, seed, frown)
    oily = np.clip(1.0 * nose + 0.75 * cheek + 0.45 * forehead + 0.5 * S.spot(0.62, 0, 0.05, 0.07), 0, 1)
    depth = (0.034 + 0.075 * oily) * (1 - lip) * (1 - 0.8 * lid)
    h = -pore * depth - lines * 0.022 * (1 - lip) + 0.055 * n1 * (1 - 0.7 * lid) + 0.016 * n2
    h = h - wr + 0.45 * (blur(wr, R * 0.0045) - blur(wr, R * 0.010))
    # lips: vertical creases
    cr = noise(np.stack([S.u * 9, S.v * 150, 0 * u], -1), 1.0, 21, 2)
    h = np.where(lip > 0, h * (1 - 0.6 * lip) - lip * 0.10 * np.abs(cr), h)
    h *= (~inside)
    # an old scar through the left brow, onto the cheek
    scar_ = tex.strokes(R, [[(0.150, 0.612, 0.0016, 0.0), (0.180, 0.606, 0.0022, 0.9), (0.206, 0.603, 0.0022, 1.0), (0.226, 0.600, 0.0014, 0.0)], [(0.315, 0.606, 0.0014, 0.0), (0.335, 0.611, 0.002, 0.9), (0.362, 0.614, 0.0018, 0.6), (0.378, 0.613, 0.0012, 0.0)]])
    scar = scar_ * scar
    h -= 0.22 * scar
    # ---- colour (worked out in linear light)
    c0 = rgb(base)
    C = np.broadcast_to(c0, P.shape).astype(np.float32).copy()

    own = c0 / rgb(like) if like else 1  # the tints below were chosen on light skin: carry them over to a darker one

    def tint(col, k, skin=False):
        nonlocal C
        t = rgb(col).astype(np.float32) * (own if skin else 1)
        C += (t - C) * np.clip(k, 0, 1)[..., None]
    tint("#d9ab86", 0.45 * forehead + 0.25 * np.clip(mott, 0, 1) * 0.6, True)
    tint("#b5604c", red * (0.40 * nose + 0.30 * cheek * step(0.24, 0.30, u) + 0.40 * ear + 0.18 * S.spot(0.60, 0, 0.05, 0.05) + 0.10 * np.clip(-mott, 0, 1.5) + 0.07 * np.clip(mot2, 0, 1.5)), True)
    tint("#a87a62", 0.30 * socket * (0.8 + 0.2 * mott), True)
    tint("#94685a", 0.22 * S.spot(EYE_U + 0.040, EYE_V - 0.012, 0.022, 0.034) + 0.15 * S.spot(EYE_U, 0.050, 0.02, 0.014), True)
    tint("#c0785f", 0.35 * neck * sun * (0.8 + 0.3 * mott), True)
    # broken veins on the nose and cheeks
    ve = np.abs(noise(P, 240, 41, 2)) + 0.25 * np.abs(noise(P, 520, 42))
    tint("#a03a34", red * 0.55 * step(0.085, 0.0, ve) * np.clip(0.9 * nose + 0.75 * cheek, 0, 1) * step(0.0, 0.9, noise(P, 60, 43)), True)
    # sun spots and freckles
    a1, rr = fl["spots"]
    tint("#8a5638", freckles * 0.75 * step(0.30, 0.12, a1 + 0.10 * mot2) * (rr > 0.72) * (1 - lip) * np.clip(forehead + cheek + 0.35, 0, 1), True)
    a2, r2 = fl["dots"]
    tint("#93603f", freckles * 0.55 * step(0.32, 0.10, a2) * (r2 > 0.62) * (1 - lip), True)
    # pores and folds are darker and redder
    tint("#8a4a3a", 0.30 * pore * oily, True)
    tint(folds, np.clip(wr * 0.75, 0, 0.55), True)
    tint("#e2b79e", 0.55 * scar, True)
    if grime:  # a life outdoors: hollow, dark eyes and cheeks, burnt patches, and dirt that no longer comes off
        patch = step(-0.5, 1.1, noise(P, 45, 88, 4, 0.6))
        tint("#8a2f20", grime * 0.42 * patch * np.clip(0.8 * nose + 0.9 * cheek + 0.5 * forehead, 0, 1))
        tint("#3a1c15", grime * np.clip(0.62 * socket + 0.45 * S.spot(0.445, 0.150, 0.060, 0.060) + 0.35 * step(0.10, 0.17, w) * step(0.30, 0.20, u), 0, 1) * (0.75 + 0.25 * mott) * (1 - 0.3 * lid))
        tint("#3b241a", grime * 0.24 * step(-0.2, 1.5, noise(P, 130, 89, 5, 0.7)))
    if soot:  # smoke that settled round the eyes, thickest along the lids
        near = S.spot(EYE_U, EYE_V, 0.030, 0.050)
        tint("#170d0b", soot * np.clip(0.72 * near ** 1.5 + 0.30 * socket, 0, 0.85) * (0.85 + 0.15 * mott))
    if brow:  # short hairs too fine for cards, under the brows: colour, how much, line of the brow as in hair.brows(), and its half width along it
        col, much, arch, thick = brow
        b = np.array(arch)
        off = np.abs(u - np.interp(w, b[:, 1], b[:, 0])) / np.interp(w, b[:, 1], thick)
        fine = 0.75 + 0.25 * noise(np.stack([S.u * 60 + w * 90, S.v * 420, 0 * u], -1), 1.0, 61, 2)
        tint(col, much * step(1.25, 0.35, off) * step(b[0, 1] - 0.004, b[0, 1] + 0.010, w) * step(b[-1, 1] + 0.006, b[-1, 1] - 0.006, w) * fine)
    if lash is not None:  # the edge of the lids, where the lashes grow
        from scipy.spatial import cKDTree
        roots = lash[:, 0]
        near = mask & (np.linalg.norm(P - roots.mean(0), axis=-1) < 0.075)
        d = np.full(P.shape[:2], 9, np.float32)
        d[near] = cKDTree(roots).query(P[near])[0]
        tint("#3a241c", 0.72 * step(0.0017, 0.0005, d))
    if rim:  # a dark line along the visible edge of the lids: colour, how much above and below, width
        from scipy.ndimage import median_filter
        col, over, under, wide = rim
        for eye in balls:
            q = P - eye
            r, a = np.hypot(q[..., 0], q[..., 2]), np.arctan2(q[..., 2], q[..., 0])
            front = np.nonzero(mask & (q[..., 1] < -0.004) & (N[..., 1] < -0.25) & (r < 0.024))
            part = ((a[front] / np.pi + 1) * 36).astype(int) % 72
            edge = np.array([r[front][part == k].min(initial=0.024) for k in range(72)])
            edge = np.convolve(np.pad(median_filter(edge, 5, mode="wrap"), 2, "wrap"), np.ones(5) / 5, "valid")
            off = np.full(P.shape[:2], 9, np.float32)
            off[front] = r[front] - np.interp(a[front], (np.arange(-1, 73) + 0.5) / 36 * np.pi - np.pi, np.pad(edge, 1, "wrap"))
            tint(col, (under + (over - under) * step(-0.002, 0.002, q[..., 2])) * step(wide, 0.3 * wide, off))
    # lips
    tint(lips, 0.80 * lip * (0.85 + 0.15 * cr))
    tint("#7a3a38", 0.65 * lip * np.exp(-((u - LIP_U) / 0.007) ** 2))
    if white:  # the skin under a full beard is hardly seen
        thick = blur(beard_area(S, eyes).astype(np.float32), 3) * step(0.9, 1.15, from_ear(P, eyes))
        tint(white, 0.72 * thick * (0.85 + 0.15 * mott))
        for sd, (col, n, k) in enumerate(scalp_hair, 51):
            t = strands(S, thick, n, 0.014, sd, (0, -0.1, -1))
            tint(col, k * t)
            h += 0.05 * t
    if lip_hair:  # the roots of a moustache, so that no bare skin shows between its cards: colour of the skin there, then (colour, how many, how strong) for each kind of hair
        dens = tache_area(S, up)
        tint(lip_hair[0], 0.66 * blur(dens, 4) * (0.85 + 0.15 * mott))
        sides = np.stack([np.sign(P[..., 0]) * np.interp(w, [0, 0.02, 0.06, 0.09], [0.15, 0.55, 0.85, 0.35]), 0 * w, np.full(w.shape, -1.0)], -1)
        for sd, (col, n, k) in enumerate(lip_hair[1:], 61):
            t = strands(S, dens, n, 0.0065, sd, sides, 0.18)
            tint(col, k * t)
            h += 0.05 * t
    if shaven:  # beard and moustache of one length, cut down to the skin: colour of the skin there, how strong, and (colour, how many, how strong, metres, on the chin more) for each kind of hair, then (how many, how strong, metres) for the single hairs that stray over cheeks and neck
        col, much, kinds, (few, strong, length) = shaven
        fade = lambda x, k: blur(x.astype(np.float32), k * R / 1024)
        grown = np.maximum(beard_area(S, eyes) * step(0.9, 1.15, from_ear(P, eyes)), tache_area(S, up)) * (1 - lip)
        grown = np.minimum(fade(grown, 7), 1) * (1 - step(0.2, 0.6, lip))
        chin = fade(step(0.580, 0.630, u) * step(0.085, 0.040, w), 8)
        tint(col, much * grown * (0.85 + 0.15 * mott))
        sides = np.stack([np.sign(P[..., 0]) * np.interp(w, [0, 0.02, 0.06, 0.09], [0.15, 0.50, 0.60, 0.20]) * step(0.58, 0.50, u), 0 * w, np.full(w.shape, -1.0)], -1)
        for sd, (col, n, k, metres, more) in enumerate(kinds, 71):
            t = strands(S, grown ** 1.3 * (1 - more + more * chin), n, metres, sd, sides, 0.35, seg=2)
            tint(col, k * t)
            h += 0.05 * t
        around = fade(np.maximum(grown, 0.9 * step(0.670, 0.700, u) * step(0.800, 0.730, u) * step(0.200, 0.140, w)), 26) * (1 - lip) * (1 - ear)  # also down the throat
        t = strands(S, np.clip(around * (1 - grown), 0, 1), few, length, 79, sides, 0.45, seg=2)
        tint(kinds[0][0], strong * t)
        h += 0.05 * t
    # beard shadow and stubble
    if stubble:
        dens = beard * (0.75 + 0.25 * np.clip(mott, -1, 1))
        tint("#7f6a61", 0.36 * stubble * blur(dens.astype(np.float32), 6))
        comb = lambda U, V: np.where(np.abs(V - 0.5) < 0.09, 0.0, 0.0) + (V - 0.5) * 2.2
        hs = hairs(S, dens, int(26000 * stubble), 0.0042, seed + 9, 0.9, comb)
        gray = hairs(S, dens, int(9000 * stubble), 0.0040, seed + 10, 0.9, comb)
        tint(stubble_color, 0.85 * hs)
        tint("#cfc5b8", 0.65 * gray)
        h += 0.05 * np.maximum(hs, gray)
    else:
        hs = gray = 0
    # inside of the mouth and nostrils
    C[inside] = rgb("#823430")
    # scalp under the hair, so no bare skin shines through
    if scalp:
        sc_ = hair_area(S, eyes, hairline, 0.016) * step(eyes[2] - 0.155, eyes[2] - 0.130, P[..., 2])
        tint(scalp, 0.62 * blur((sc_ * step(0.05, 0.75, sc_)).astype(np.float32), 5) * (0.85 + 0.15 * mott))
        way = combed(N) if comb is None else comb(P, eyes)
        for sd, (col, n, k) in enumerate(scalp_hair, 41):
            t = strands(S, sc_ ** 1.5, n, 0.013, sd, way) * step(0.92, 1.05, from_ear(P, eyes))
            tint(col, k * t)
            h += 0.05 * t
    # ---- roughness
    rough = 0.56 - 0.10 * nose - 0.05 * forehead - 0.03 * cheek - 0.12 * lip + 0.05 * neck + 0.05 * n1.clip(-1, 1) + 0.16 * pore + 0.10 * lines + 0.04 * n2.clip(-1, 1) - 0.06 * lid
    rough = np.where(beard > 0.3, rough + 0.05, rough)
    if scalp:
        rough = rough + 0.10 * sc_
    rough[inside] = 0.60
    C = np.clip(C, 0.02, 0.92)
    return dict(color=C, rough=np.clip(rough, 0.25, 0.8).astype(np.float32), height=(h * mm).astype(np.float32), beard=beard, lip=lip, ear=ear, S=S, wr=wr)




def tache_area(S, up=None):
    """Where a moustache grows (1): from under the nose to the edge of the lip, and round the corners of the mouth down to the beard."""
    u, w = S.u, S.w
    if up is None:
        up = 0.470 + 0.034 * np.clip(w / 0.0575, 0, 1.4) ** 2.2
    ragged = noise(S.P, 240, 79, 2) * 0.004
    top = np.interp(w, [0, 0.012, 0.035, 0.060, 0.082], [0.422, 0.418, 0.420, 0.436, 0.470])
    over = step(top - 0.004, top + 0.008, u + ragged) * step(up + 0.001, up - 0.004, u)
    corner = step(0.058, 0.066, w) * step(0.455, 0.475, u + ragged) * step(0.575, 0.555, u)
    return (np.maximum(over, corner) * step(0.092, 0.078, w + ragged) * (1 - 0.20 * step(0.005, 0.0, w)) * S.mask).astype(np.float32)


def beard_area(S, eyes=None):
    """Where a full beard grows (1), without the moustache. With the middle point between the eyes, whiskers join it to the hair in front of the ears."""
    u, w = S.u, S.w
    b = step(0.440, 0.520, u + 0.45 * np.clip(w - 0.085, 0, 1)) * step(0.735, 0.690, u) * step(0.255, 0.225, w)
    mouth = step(0.085, 0.066, w) * step(0.575, 0.545, u)
    if eyes is None:
        side = step(0.268, 0.252, w) * step(0.180, 0.212, w) * step(0.20, 0.26, u) * step(0.62, 0.55, u)
    else:
        P = S.P
        back, up = P[..., 1] - eyes[1], P[..., 2] - eyes[2]
        ragged = noise(P, 190, 78, 2) * 0.0045
        # the front edge comes down before the ear and swings forward over the cheek to the corner of the mouth
        front = np.interp(up, [-0.085, -0.072, -0.060, -0.048, -0.034, -0.015, 0.030], [-0.010, 0.002, 0.018, 0.033, 0.0435, 0.0475, 0.0465])
        side = step(-0.005, 0.007, back - front + ragged) * step(0.082, 0.076, back) * step(-0.105, -0.095, up) * step(0.035, 0.028, up) * (np.abs(S.N[..., 0]) > 0.35)
        cheek = step(0.030, 0.044, np.abs(P[..., 0] - eyes[0])) * step(-0.088, -0.074, up)  # the chin stays full
        b = b * (1 - cheek * step(0.010, -0.004, back - front + ragged + 0.004))
    return np.maximum(b, side) * (1 - mouth) * (1 - 0.8 * S.spot(0.572, 0.028, 0.012, 0.014)) * S.mask


def hair_area(S, eyes, line=HAIRLINE, soft=0.006):
    """Where head hair grows (1). eyes = middle point between the eyes; line = (degrees from the front, height above the eyes)."""
    P = S.P
    a = np.degrees(np.arctan2(np.abs(P[..., 0]), -(P[..., 1] - eyes[1] - 0.085)))
    l = np.array(line)
    edge = np.interp(a, l[:, 0], l[:, 1])
    nz = noise(P, 160, 77, 2) * 0.0035
    return step(-soft, soft, P[..., 2] - eyes[2] - edge + nz) * S.mask * (S.u < 0.86) * step(0.95, 1.15, from_ear(P, eyes))


def tangents(N_low, T_low, sign, n):
    """Normal in space -> the mesh's tangent space."""
    B = np.cross(N_low, T_low) * sign[..., None]
    return np.stack([(n * T_low).sum(-1), (n * B).sum(-1), (n * N_low).sum(-1)], -1)
