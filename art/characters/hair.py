"""Hair as thin ribbons that carry painted strands (hair cards)."""
import bpy
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

import skinpaint
import tex


class Head:
    """The surface hair grows on: look-ups from sheet coordinates to space."""

    def __init__(self, P, N, mask):
        self.P, self.N, self.mask, self.res = P, N, mask, P.shape[0]
        k = np.nonzero(mask.ravel())[0][::11]
        self.pts, self.nrm = P.reshape(-1, 3)[k], N.reshape(-1, 3)[k]
        self.tree = cKDTree(self.pts)

    def at(self, u, v):
        r = self.res
        x, y = np.clip((np.asarray(u) * r).astype(int), 1, r - 2), np.clip(((1 - np.asarray(v)) * r).astype(int), 1, r - 2)
        return self.P[y, x].astype(float), self.N[y, x].astype(float), self.P[y, x + 1] - self.P[y, x - 1], self.P[y - 1, x] - self.P[y + 1, x], self.mask[y, x]

    def direction(self, u, v, du, dv):
        """A direction drawn on the sheet, as a unit vector in space."""
        _, n, a, b, _ = self.at(u, v)
        unit = lambda q: q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)
        d = unit(a) * np.asarray(du)[:, None] + unit(b) * np.asarray(dv)[:, None]
        return unit(d - n * (d * n).sum(1, keepdims=True))

    def outside(self, x, gap):
        d, i = self.tree.query(x)
        n, c = self.nrm[i], self.pts[i]
        h = ((x - c) * n).sum(1)
        return x + n * np.maximum(gap - h, 0)[:, None], n


def grow(H, u, v, d, length, seg=4, lift=0.5, gravity=0.3, gap=0.0012, curl=0.0, seed=0, stiff=0.6, jitter=0.12):
    """Walk every strand from its root. d = starting direction in space."""
    rng = np.random.default_rng(seed)
    p, n, *_ = H.at(u, v)
    L = np.broadcast_to(length, (len(p),)).astype(float)
    x = p + n * 0.0004
    d = d + rng.normal(0, jitter, d.shape)
    out, nr = [x.copy()], [n]
    side = np.cross(d, n)
    ph = rng.uniform(0, 6.28, len(p))
    for s in range(1, seg + 1):
        t = s / seg
        q = d * 1.0 + n * lift * (1 - t) ** 1.5 + np.array([0, 0, -1.0]) * gravity * t + side * curl * np.sin(ph + t * 5)[:, None]
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        x = x + q * (L / seg)[:, None]
        x, m = H.outside(x, gap * (1 + 2 * t) if np.isscalar(gap) else gap * (0.4 + 0.6 * t))
        d = stiff * q + (1 - stiff) * (q - m * (q * m).sum(1, keepdims=True))
        out.append(x.copy())
        nr.append(m)
    return np.stack(out, 1), np.stack(nr, 1)


def ribbons(name, C, Nm, width, cell, mat=None, seed=0, twist=0.35, taper=0.55, puff=0.7):
    """Cards along strands C (m, seg+1, 3). cell: atlas cells (u0, v0, u1, v1) to pick from; roots sit at v1."""
    rng = np.random.default_rng(seed)
    m, k = C.shape[:2]
    T = np.gradient(C, axis=1)
    T /= np.maximum(np.linalg.norm(T, axis=2, keepdims=True), 1e-9)
    W = np.cross(T, Nm)
    W /= np.maximum(np.linalg.norm(W, axis=2, keepdims=True), 1e-9)
    F = np.cross(W, T)
    a = rng.normal(0, twist, (m, 1, 1))
    W = W * np.cos(a) + F * np.sin(a)
    t = np.linspace(0, 1, k)[None, :, None]
    w = np.broadcast_to(np.asarray(width, float).reshape(-1, 1, 1), (m, 1, 1)) * (1 - taper * t ** 2) * 0.5
    V = np.stack([C - W * w, C + W * w], 2).reshape(-1, 3)
    nr = np.cross(W, T)
    nr *= np.sign((nr * Nm).sum(2, keepdims=True))
    nr = nr * (1 - puff) + Nm * puff
    nr /= np.linalg.norm(nr, axis=2, keepdims=True)
    NV = np.repeat(nr[:, :, None], 2, 2).reshape(-1, 3)
    cells = np.asarray(cell, float)[rng.integers(0, len(cell), m)]
    flip = rng.random(m) < 0.5
    u0, u1 = np.where(flip, cells[:, 2], cells[:, 0]), np.where(flip, cells[:, 0], cells[:, 2])
    tv = cells[:, 3][:, None] + (cells[:, 1] - cells[:, 3])[:, None] * t[0, :, 0][None]
    UV = np.stack([np.stack([np.repeat(u0[:, None], k, 1), tv], -1), np.stack([np.repeat(u1[:, None], k, 1), tv], -1)], 2).reshape(-1, 2)
    i = (np.arange(m)[:, None] * 2 * k + np.arange(k - 1)[None] * 2).ravel()
    Fc = np.stack([i, i + 1, i + 3, i + 2], 1)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], Fc.tolist())
    l = me.uv_layers.new(name="UVMap")
    l.uv.foreach_set("vector", UV[Fc.ravel()].astype(np.float32).ravel())
    me.update()
    me.shade_smooth()
    me.normals_split_custom_set_from_vertices(NV.tolist())
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o["per"] = 2 * k  # points per card
    if mat:
        me.materials.append(mat)
    return o


def both(C, Nm, width):
    """Strands with a second card behind each, for hair whose material shows only front faces."""
    return np.concatenate([C, C]), np.concatenate([Nm, -Nm]), np.concatenate([width, width])


# atlas: a 4 x 2 grid of dense locks on top, thin locks, brow hairs and lashes below
DENSE = [(i / 8 + 0.004, 0.502, (i + 1) / 8 - 0.004, 0.998) for i in range(8)]
SOLID = DENSE[7]
PLAITS = 12  # pairs of locks in the painted plait, atlas(plait=True)
THIN = [(i / 8 + 0.004, 0.252, (i + 1) / 8 - 0.004, 0.498) for i in range(8)]
BROW = [(i / 8 + 0.004, 0.127, (i + 1) / 8 - 0.004, 0.248) for i in range(8)]
LASH = [(i / 8 + 0.004, 0.002, (i + 1) / 8 - 0.004, 0.123) for i in range(8)]


def atlas(res=1024, dark="#5b4028", light="#a5794c", grey="#cfc6ba", greys=0.45, seed=4, solid=False, roots=0.03, coils=(), paler=None, waves=0, plait=False, strands=None, clump=0.0, tips=0.0):
    """Paint the strands. solid = the last dense lock has no gaps, for the inside of buns and puffs. coils = numbers of the dense locks that are tight curls. paler = (numbers, dark, light): dense and thin locks of another colour, for hair and a beard that differ. waves = how strongly dense and thin locks wave, 0 = straight. plait = the last dense lock is a plait, for braids.
    strands = (how many, how wide) for each dense and each thin lock, 16 pairs: few and wide strands stay single hairs from a few steps away, many fine ones close into a flat strip. clump = how far the dense locks come together in a point (1). tips = over how much of its length a lock ends, so that its tip is not cut straight. Returns RGBA, colour filled in behind the strands so edges stay clean."""
    k = 3
    R = res * k
    rng = np.random.default_rng(seed)
    A = Image.new("L", (R, R), 0)
    G = Image.new("L", (R, R), 128)
    Q = Image.new("L", (R, R), 0)
    da, dg, dq = ImageDraw.Draw(A), ImageDraw.Draw(G), ImageDraw.Draw(Q)

    def cell(c, n, w0, bend, spread, start=0.0, short=0.45, soft=1.0, wave=0.0, point=0.0):
        x0, x1, y0, y1 = c[0] * R, c[2] * R, (1 - c[3]) * R, (1 - c[1]) * R
        W, Hh = x1 - x0, y1 - y0
        b0, knots = rng.normal(0, bend), 40 if wave else 14
        locks = rng.uniform(-0.40, 0.40, max(3, n // 16))
        tone = rng.normal(0, 16, len(locks))
        if wave:
            bow = rng.uniform(0, 6.28, len(locks)), rng.uniform(15, 27, len(locks))
        for _ in range(n):
            j = rng.integers(len(locks))
            r = np.clip(rng.normal(0, spread) if rng.random() < 0.45 else locks[j] + rng.normal(0, 0.05), -0.44, 0.44)
            pull = (locks[j] * 0.35 + r * 0.65) * (1 - point)
            ln = rng.uniform(short, 1.0) if rng.random() < 0.7 else 1.0
            if tips and ln > 1 - tips:
                ln = 1 - tips * rng.random() ** 0.6
            s0 = rng.uniform(0, start)
            t = np.linspace(0, 1, knots)
            x = 0.5 + r * (1 - t ** 1.5) + pull * t ** 1.5 * rng.uniform(0.75, 1.05) + (b0 + rng.normal(0, bend * 0.6)) * t ** 2 + 0.012 * np.sin(t * rng.uniform(4, 9) + rng.uniform(0, 6))
            y = s0 + t * (ln - s0)
            if wave:
                x = x + wave * np.clip(t * 4, 0, 1) * (np.sin(bow[0][j] + y * bow[1][j] + rng.normal(0, 0.5)) + 0.4 * np.sin(y * rng.uniform(30, 55) + rng.uniform(0, 6)))
            X, Y = x0 + np.clip(x, 0.02, 0.98) * W, y0 + y * Hh * 0.985
            g = int(np.clip(rng.normal(128 + tone[j], 30), 20, 245))
            q = 255 if rng.random() < greys else 0
            for i in range(knots - 1):
                w = max(1, int(round(w0 * k * (1 - 0.75 * t[i] ** 1.5) * (min(1, 0.35 + 6 * t[i]) if strands else 1))))
                p = [(X[i], Y[i]), (X[i + 1], Y[i + 1])]
                da.line(p, fill=int(255 * soft), width=w)
                dg.line(p, fill=g, width=w)
                dq.line(p, fill=q, width=w)

    def coil(c, n=46, turns=11, wide=0.085):
        """A clump of tightly coiled hair that opens toward the tips."""
        x0, x1, y0, y1 = c[0] * R, c[2] * R, (1 - c[3]) * R, (1 - c[1]) * R
        t = np.linspace(0, 1, 150)
        for _ in range(n):
            a, b = rng.uniform(-0.16, 0.16), rng.uniform(-0.36, 0.36)
            ln, r = rng.uniform(0.45, 0.97), wide * rng.uniform(0.6, 1.25)
            ph = 2 * np.pi * (turns * rng.uniform(0.8, 1.2) * ln * t + rng.random()) + 0.6 * np.sin(t * rng.uniform(5, 12))
            grow_ = np.clip(t * 5, 0.25, 1)
            x = 0.5 + a * (1 - t) + b * t ** 0.8 + r * grow_ * np.sin(ph) + 0.03 * np.sin(t * rng.uniform(3, 7) + rng.uniform(0, 6))
            y = ln * t + 0.035 * grow_ * np.cos(ph)
            X, Y = x0 + np.clip(x, 0.02, 0.98) * (x1 - x0), y0 + np.clip(y, 0, 0.985) * (y1 - y0)
            g, q = int(np.clip(rng.normal(120, 22), 20, 240)), 255 if rng.random() < greys else 0
            for i in range(149):
                p, w = [(X[i], Y[i]), (X[i + 1], Y[i + 1])], max(1, int(round((1.9 - 0.7 * t[i]) * k)))
                near = np.cos(ph[i])  # the turns nearest the eye catch the light
                da.line(p, fill=255, width=w)
                dg.line(p, fill=int(np.clip(g + 46 * near, 5, 250)), width=w)
                dq.line(p, fill=q, width=w)
    for i, c in enumerate(DENSE):
        coil(c) if i in coils else cell(c, *(strands[i] if strands else (170, 1.15)), 0.04, 0.21, roots, 0.45, wave=waves, point=clump)
    for i, c in enumerate(THIN):
        cell(c, *(strands[8 + i] if strands else (48, 1.05)), 0.06, 0.21, max(0.12, roots), 0.35, wave=0.4 * waves if strands else waves)
    for c in BROW:
        cell(c, 15, 1.5, 0.05, 0.20, 0.15, 0.6)
    for i, c in enumerate(LASH):
        cell(c, 3 + i % 2, 2.4, 0.06, 0.24, 0.0, 0.85)
    rs = lambda im: np.asarray(im.resize((res, res), Image.BOX), np.float32) / 255
    a, g, q = rs(A), rs(G), rs(Q)
    c = lambda h: skinpaint.rgb(h).astype(np.float32)
    t = np.clip((g - 0.5) * 1.9 + 0.5, 0, 1)[..., None]
    col = c(dark) * (1 - t) + c(light) * t
    mean = np.broadcast_to(c(dark) * 0.5 + c(light) * 0.5, col.shape)
    if paler:
        here = np.zeros((res, res, 1), bool)
        for i in paler[0]:
            x0, x1 = (int(round(q * res / 8)) for q in (i, i + 1))
            here[:res * 3 // 4, x0:x1] = True  # both rows of this number
        col, mean = np.where(here, c(paler[1]) * (1 - t) + c(paler[2]) * t, col), np.where(here, c(paler[1]) * 0.5 + c(paler[2]) * 0.5, mean)
    k_ = np.clip(q / np.maximum(a, 0.05), 0, 1)[..., None]
    col = col * (1 - k_) + c(grey) * (0.70 + 0.30 * t) * k_
    # lashes are always dark
    low = np.arange(res)[:, None, None] > res * 0.875
    col = np.where(low, c("#1c120c") * (0.8 + 0.4 * t), col)
    mean = np.where(low, c("#1c120c"), mean)
    f = np.clip(a * 1.6, 0, 1)[..., None]
    col = col * f + mean * (1 - f)
    for i in coils:  # deep inside a puff it is dark
        x0, x1, y0, y1 = (int(round(q * res)) for q in (DENSE[i][0], DENSE[i][2], 1 - DENSE[i][3], 1 - DENSE[i][1]))
        col[y0:y1, x0:x1] *= np.interp(np.linspace(0, 1, y1 - y0), [0, 0.35, 0.8], [0.30, 0.55, 1])[:, None, None]
    if plait:
        x0, x1, y0, y1 = (int(round(q * res)) for q in (SOLID[0], SOLID[2], 1 - SOLID[3], 1 - SOLID[1]))
        u = np.linspace(-1, 1, x1 - x0)[None].repeat(y1 - y0, 0)
        v = np.linspace(0, PLAITS, y1 - y0)[:, None]
        p = v + np.where(u < 0, 0.0, 0.5) + 0.62 * (1 - np.abs(u)) ** 1.3 + 0.10 * u * np.sin(np.pi * np.abs(u))  # each lock comes from the outside and dives under in the middle
        f, lock = np.mod(p, 1), np.floor(p) + 50 * (u < 0)
        hairs = tex.noise(np.stack([f * 5.5 + lock * 7.3, np.abs(u) * 0.7 + lock, 0 * f], -1).reshape(1, -1, 3), 2.2, seed + 70, 3)[0].reshape(f.shape)
        high = np.sin(np.pi * f) ** 0.7
        m = np.clip(0.16 + 0.60 * high + 0.34 * hairs * high, 0, 1)[..., None]
        col[y0:y1, x0:x1] = (c(dark) * (1 - m) + c(light) * 1.25 * m) * (0.18 + 0.90 * high[..., None])
        a[y0:y1, x0:x1] = 1
    if solid:
        c0 = SOLID
        a[int((1 - c0[3]) * res):int((1 - c0[1]) * res), int(c0[0] * res):int(c0[2] * res)] = 1
    # roots are darker, tips lighter
    return np.concatenate([np.clip(col, 0.02, 0.95), np.clip(a * 1.25, 0, 1)[..., None]], 2)


# ---------------------------------------------------------------- growing areas, in sheet coordinates (w = distance from the middle)

def scatter(H, dens, n, seed):
    rng = np.random.default_rng(seed)
    r = H.res
    p = np.clip(dens, 0, 1) * H.mask
    # even out by real area
    A = np.linalg.norm(np.cross(np.gradient(H.P, axis=1), np.gradient(H.P, axis=0)), axis=2)
    # at the borders of the sheet's islands the neighbours are elsewhere: take the size from further in
    m = H.mask
    inner = (m & np.roll(m, 2, 0) & np.roll(m, -2, 0) & np.roll(m, 2, 1) & np.roll(m, -2, 1)).astype(np.float32)
    A = np.where(inner > 0, A, 0).astype(np.float32)
    A = np.where(inner > 0, A, skinpaint.blur(A, 6) / np.maximum(skinpaint.blur(inner, 6), 1e-3))
    p = (p * A).ravel()
    k = rng.choice(r * r, n, replace=False, p=p / p.sum())
    y, x = np.divmod(k, r)
    return (x + 0.5) / r, 1 - (y + 0.5) / r


def brows(H, n=130, length=0.0120, seed=1, arch=((0.207, 0.026), (0.190, 0.055), (0.186, 0.085), (0.196, 0.112), (0.208, 0.130)), thick=(0.0125, 0.0125, 0.010, 0.0075, 0.004), width=0.0034):
    rng = np.random.default_rng(seed)
    a = np.array(arch)
    out = []
    for s in (1, -1):
        t = np.sort(rng.beta(1.0, 1.15, n)) * (len(a) - 1)
        i = np.arange(len(a))
        u0, w0, th = np.interp(t, i, a[:, 0]), np.interp(t, i, a[:, 1]), np.interp(t, i, thick)
        off = rng.uniform(-1, 1, n)
        u, w = u0 + off * th, w0 + rng.normal(0, 0.002, n)
        # inner hairs stand up, the rest sweep outward and meet along the arch
        f = t / (len(a) - 1)
        du = np.interp(f, [0, 0.12, 0.35, 0.7, 1], [-1.0, -0.75, -0.30, 0.15, 0.45]) - 0.45 * off
        dv = np.interp(f, [0, 0.12, 0.35, 0.7, 1], [0.25, 0.7, 1.0, 1.0, 0.9])
        v = 0.5 + s * w
        d = H.direction(u, v, du, s * dv)
        L = length * np.interp(f, [0, 0.15, 0.6, 1], [0.75, 1.0, 0.95, 0.65]) * rng.uniform(0.75, 1.2, n)
        C, Nm = grow(H, u, v, d, L, 2, 0.55, 0.05, 0.0010, seed=seed + s, jitter=0.10)
        out.append((C, Nm, width * rng.uniform(0.7, 1.15, n)))
    return [np.concatenate(q) for q in zip(*out)]


def moustache(H, n=330, length=0.030, seed=2, top=0.418, low=0.470, half=0.066, droop=1.0, width=0.0062, thick=0.010):
    """A full chevron moustache that hides the upper lip and hangs over the corners of the mouth."""
    rng = np.random.default_rng(seed)
    out = []
    for s in (1, -1):
        m = n // 2
        w = rng.random(m) ** 0.95 * half * 1.02 - 0.0015
        t = np.abs(w) / half
        up = top + 0.022 * t ** 2.2 - 0.006 * np.exp(-(w / 0.012) ** 2) * -1
        lo = low + 0.024 * t ** 2
        h = rng.random(m)
        u = up + (lo - up) * h
        v = 0.5 + s * w
        du = 1.0 - 0.10 * t
        dv = 0.22 + 0.75 * t * (1 - 0.35 * h)
        d = H.direction(u, v, du, s * dv)
        L = length * (0.72 + 0.55 * t) * rng.uniform(0.75, 1.12, m) * (1.0 - 0.38 * h)
        lay = thick * (1 - h) ** 0.7 * (0.55 + 0.45 * rng.random(m)) * (1 - 0.45 * t ** 3)
        C, Nm = grow(H, u, v, d, L, 4, 0.75, 0.42 * droop, lay + 0.0012, seed=seed + s, jitter=0.07, stiff=0.75)
        out.append((C, Nm, width * rng.uniform(0.7, 1.2, m)))
    return [np.concatenate(q) for q in zip(*out)]


def beard(H, eyes, n=600, chin=0.070, cheek=0.030, seed=5, width=0.0125, thick=0.013, wave=0.10, area=None, seg=4):
    """A full beard: long under the chin, shorter toward the ears, hanging clear of the neck. chin, cheek = lengths in metres.
    area = a function of the head's sheet that says where, to grow the beard in parts."""
    S = skinpaint.Sheet(H.P, H.N, H.mask)
    grows = skinpaint.beard_area(S, eyes)
    u, v = scatter(H, grows * (0.60 + 0.40 * skinpaint.step(0.13, 0.20, S.w)) * (area(S) if area else 1), n, seed)
    w = np.abs(v - 0.5)
    rng = np.random.default_rng(seed)
    p, nr, *_ = H.at(u, v)
    front = skinpaint.step(0.200, 0.040, w)  # 1 in the middle, 0 at the sideburns
    under = skinpaint.step(0.630, 0.700, u)  # on the throat
    d = np.stack([0.10 * np.sign(p[:, 0]) * (1 - front) - 1.2 * p[:, 0] * front, -0.18 - 0.85 * under * (0.4 + 0.6 * front), np.full(n, -1.0) + 0.25 * under], 1)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    L = (cheek + (chin - cheek) * front ** 1.2) * np.interp(u, [0.42, 0.55, 0.64, 0.73], [0.75, 0.95, 1.0, 0.80]) * rng.uniform(0.75, 1.12, n)
    # short and thin where it begins, on the cheek and before the ear
    y = np.clip(((1 - v) * S.res).astype(int), 0, S.res - 1), np.clip((u * S.res).astype(int), 0, S.res - 1)
    full = skinpaint.step(0.35, 1.0, skinpaint.blur(grows.astype(np.float32), S.res / 110)[y]) * skinpaint.step(0.010, -0.050, p[:, 2] - eyes[2])
    full = np.maximum(full, skinpaint.step(0.60, 0.95, front))
    L = L * (0.40 + 0.60 * full)
    width = width * (0.55 + 0.45 * full)
    lay = thick * (0.35 + 0.65 * rng.random(n)) * (0.28 + 0.72 * front) * (0.45 + 0.55 * full)
    C, Nm = grow(H, u, v, d, L, seg, 0.55, 0.45, lay + 0.0015, curl=wave, seed=seed, jitter=0.09, stiff=0.8)
    Nm = Nm + np.array([0, -0.35, 0]) * np.linspace(0, 1, Nm.shape[1])[None, :, None]  # the loose ends face forward
    ok = (skinpaint.from_ear(C, eyes) > 1.10).all(1)
    return C[ok], (Nm / np.linalg.norm(Nm, axis=2, keepdims=True))[ok], (width * (0.60 + 0.40 * front) * rng.uniform(0.7, 1.2, n))[ok]


def sides(H, eyes, n=560, length=0.030, seed=3, line=skinpaint.HAIRLINE, width=0.010, lift=0.18, back=0.8, gap=0.003, below=None, hat=None):
    """Head hair combed back over the ears and down the neck."""
    S = skinpaint.Sheet(H.P, H.N, H.mask)
    dens = skinpaint.hair_area(S, eyes, line)
    if below is not None:
        dens = dens * skinpaint.step(below + 0.012, below - 0.012, H.P[..., 2])
    u, v = scatter(H, dens, n, seed)
    p, nr, *_ = H.at(u, v)
    rng = np.random.default_rng(seed)
    want = skinpaint.combed(nr, back) + rng.normal(0, 0.12, (n, 3))
    d = want - nr * (want * nr).sum(1, keepdims=True)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    L = length * rng.uniform(0.7, 1.2, n)
    # trimmed short round the ears and at the neck
    ear = skinpaint.from_ear(p, eyes)
    L = L * np.clip(0.40 + 0.60 * skinpaint.step(1.0, 1.9, ear), 0, 1)
    L = L * (0.55 + 0.45 * skinpaint.step(-0.075, -0.030, p[:, 2] - eyes[2]))  # clipped short at the nape
    g = gap * rng.uniform(0.3, 1.2, n)
    C, Nm = grow(H, u, v, d, L, 3, lift, 0.25, g, curl=0.10, seed=seed, jitter=0.06)
    ok = (skinpaint.from_ear(C, eyes) > 1.22).all(1)  # nothing grows in or on the ears
    if hat is not None:  # nor through the hat
        x, m = hat
        k = cKDTree(x).query(C)[1]
        out = ((C - x[k]) * m[k]).sum(-1)
        ok &= (out < -0.004).all(1)
    return C[ok], Nm[ok], (width * rng.uniform(0.7, 1.2, n))[ok]


def swept(H, eyes, to, n=420, seed=6, line=skinpaint.HAIRLINE, width=0.013, seg=6, gap=0.004, volume=0.008, edge=0.45, wild=0.05, part=0, low=0.45):
    """Long hair combed from the hairline over the head and gathered at the point `to`.
    low = how high the lower third of the locks lies, next to the rest. part = half the width of a parting in the middle: then each half is gathered on its own side, at `to` and its mirror image."""
    S = skinpaint.Sheet(H.P, H.N, H.mask)
    dens = skinpaint.hair_area(S, eyes, line)
    if part:
        dens = dens * skinpaint.step(part * 0.7, part * 1.3, np.abs(H.P[..., 0]))
    rim = dens * (1 - skinpaint.hair_area(S, eyes, [(a, h + 0.014) for a, h in line]))
    m = int(n * edge)
    u, v = (np.concatenate(q) for q in zip(scatter(H, dens, n - m, seed), scatter(H, rim, m, seed + 1)))
    rng = np.random.default_rng(seed)
    p, nr, *_ = H.at(u, v)
    x = p + nr * 0.0004
    to = np.asarray(to, float)
    if part:
        to = np.stack([np.sign(x[:, 0]) * to[0], np.full(n, to[1]), np.full(n, to[2])], 1)
    left = np.linalg.norm(to - x, axis=1)
    step_ = left * 1.22 / seg
    side = rng.normal(0, wild, n)
    g = gap * rng.uniform(0.6, 1.2, n)
    lift = volume * np.where(rng.random(n) < 0.35, low, 1)  # a lower layer fills the room under the raised one
    out, nrm = [x.copy()], [nr]
    for s in range(1, seg + 1):
        t = s / seg
        d = to - x
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        m_ = nrm[-1]
        d = d - m_ * (d * m_).sum(1, keepdims=True) * 0.9
        d += np.cross(d, m_) * (side * (1 - 1.6 * t))[:, None]
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        go = np.minimum(step_, np.linalg.norm(to - x, axis=1))
        x = x + d * go[:, None]
        high = lift * np.sin(np.pi * min(t * 1.05, 1)) * np.clip((x[:, 2] - eyes[2]) / 0.08, 0.15, 1)
        x, k = H.outside(x, (g + high) * min(1, 0.12 + 1.5 * t))
        out.append(x.copy())
        nrm.append(k)
    C = np.stack(out, 1)
    ok = (skinpaint.from_ear(C, eyes) > 1.15).all(1)  # over and behind the ears, never on them
    return C[ok], np.stack(nrm, 1)[ok], (width * rng.uniform(0.7, 1.2, n))[ok]


def tousled(H, eyes, whorl, n=420, length=0.075, seed=7, line=skinpaint.HAIRLINE, width=0.013, gap=0.006, volume=0.012, wild=0.25, edge=0.30, front=0.0, band=None):
    """Hair of a hand's width that falls away from the whorl as it likes, one lock over the other. front = how much of it is pushed back from the forehead (0 to 1).
    band = points and normals of a cloth tied round the head: nothing grows under it, and what comes from above falls over it."""
    S = skinpaint.Sheet(H.P, H.N, H.mask)
    dens = skinpaint.hair_area(S, eyes, line)
    rim = dens * (1 - skinpaint.hair_area(S, eyes, [(a, h + 0.014) for a, h in line]))
    m = int(n * edge)
    u, v = (np.concatenate(q) for q in zip(scatter(H, dens, n - m, seed), scatter(H, rim, m, seed + 1)))
    rng = np.random.default_rng(seed)
    p, nr, *_ = H.at(u, v)
    far = p - whorl
    d = far - nr * (far * nr).sum(1, keepdims=True)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    brow = skinpaint.step(eyes[1] + 0.055, eyes[1] + 0.015, p[:, 1]) * front
    back = np.stack([np.sign(p[:, 0]) * 0.75, np.full(n, 0.75), np.full(n, 0.35)], 1)
    d = d * (1 - brow[:, None]) + back * brow[:, None]
    # neighbours lean the same way, so that locks form
    lean = np.sin(p @ (61.0, 43.0, 0.0) + 2.1 * np.sin(p @ (0.0, 57.0, 71.0)))
    side = np.cross(nr, d)
    d = d + side * (wild * (0.8 * lean + 0.6 * rng.normal(0, 1, n)))[:, None]
    ear = skinpaint.from_ear(p, eyes)
    L = length * rng.uniform(0.65, 1.15, n) * (0.45 + 0.55 * skinpaint.step(0.9, 1.7, ear)) * (0.62 + 0.38 * skinpaint.step(-0.075, -0.020, p[:, 2] - eyes[2]))
    lay = gap * rng.uniform(0.5, 1.2, n) + volume * np.clip((p[:, 2] - eyes[2]) / 0.09, 0.1, 1) * rng.uniform(0.25, 1.0, n)
    C, Nm = grow(H, u, v, d, L, 4, 0.20, 0.40, lay, curl=0.22, seed=seed, jitter=0.07, stiff=0.80)
    ok = (skinpaint.from_ear(C, eyes) > 1.02).all(1)
    if band is not None:
        x, m = band
        dist, k = cKDTree(x).query(C)
        ok &= dist[:, 0] > 0.0115
        out = ((C - x[k]) * m[k]).sum(-1)
        push = np.where(dist < 0.024, np.maximum(0.0035 - out, 0), 0)
        push = np.maximum(push, 0.5 * np.maximum(np.c_[push[:, 1:], push[:, -1:]], np.c_[push[:, :1], push[:, :-1]]))
        push[:, 0] = 0
        C = C + m[k] * push[..., None]
    return C[ok], Nm[ok], (width * rng.uniform(0.65, 1.2, n))[ok]


def cap(H, eyes, to, line=skinpaint.HAIRLINE, gap=0.004, volume=0.008, n=26, rings=7, far=0.26):
    """A closed layer under swept(), so that a gap between two locks shows hair and never their undersides."""
    S = skinpaint.Sheet(H.P, H.N, H.mask)
    k = np.nonzero(H.mask.ravel())[0][::11]
    grows = skinpaint.hair_area(S, eyes, line).ravel()[k]
    # walk from the bun straight over the head in every direction until the hair ends
    x0, m0 = H.outside(np.asarray(to, float)[None], 0)
    x0 = x0 - m0 * ((x0 - H.pts[H.tree.query(x0)[1]]) * m0).sum(1, keepdims=True)
    e1 = np.cross(m0, (1.0, 0, 0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(m0, e1)
    a = np.linspace(0, 2 * np.pi, n + 1)[:-1, None]
    d, x = np.cos(a) * e1 + np.sin(a) * e2, np.repeat(x0, n, 0)
    step_, path, dens = 0.004, [x], [np.ones(n)]
    for _ in range(int(far / step_)):
        x = x + d * step_
        i = H.tree.query(x)[1]
        m = H.nrm[i]
        x = x - m * ((x - H.pts[i]) * m).sum(1, keepdims=True)
        d = d - m * (d * m).sum(1, keepdims=True)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        path.append(x)
        dens.append(grows[i])
    path, dens = np.stack(path, 1), np.stack(dens, 1)
    out = dens < 0.6
    end = np.where(out.any(1), out.argmax(1), out.shape[1]) - 3  # stop a little inside the hairline
    end = np.minimum(end, np.roll(np.minimum(np.roll(end, 1), np.roll(end, -1)) + 8, 0)).clip(2)
    X, M = [], []
    for r in range(rings + 1):
        f = end * r / rings
        i = np.floor(f).astype(int)
        q = path[np.arange(n), i] + (path[np.arange(n), np.minimum(i + 1, path.shape[1] - 1)] - path[np.arange(n), i]) * (f - i)[:, None]
        t = 1 - r / rings  # 0 at the hairline, 1 at the bun, as in swept()
        high = volume * 0.86 * np.sin(np.pi * min(t * 1.05, 1)) * np.clip((q[:, 2] - eyes[2]) / 0.08, 0.15, 1)
        q, m = H.outside(q, (gap * 0.5 + high) * min(1, 0.05 + 1.5 * t))
        X.append(q)
        M.append(m)
    X, M = np.stack(X, 1), np.stack(M, 1)
    X, M = np.concatenate([X, X[:1]]), np.concatenate([M, M[:1]])
    i = np.arange(n)[:, None] * (rings + 1) + np.arange(rings)[None]
    F = np.stack([i, i + 1, i + rings + 2, i + rings + 1], -1).reshape(-1, 4)
    c, u = SOLID, np.abs((np.arange(n + 1) / 2 + 0.5) % 2 - 1)  # there and back, half a lock per step
    v = np.linspace(0.06, 0.94, rings + 1)
    uv = np.stack(np.broadcast_arrays(c[0] + (c[2] - c[0]) * (0.06 + 0.88 * u[:, None]), c[1] + (c[3] - c[1]) * v[None]), -1)
    return X.reshape(-1, 3), M.reshape(-1, 3), F, uv.reshape(-1, 2)


def bun(centre, axis, r, n=120, seed=8, width=0.012, seg=8, depth=0.78, turns=0.62):
    """Hair wound round an axis. Returns the strands, and the closed shape inside them as (points, normals, faces, uv)."""
    rng = np.random.default_rng(seed)
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    e1 = np.cross(axis, (1, 0, 0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(axis, e1)

    def at(phi, th, k=1.0):
        # a coil: a flattened ball with a spiral groove
        w = 1 + 0.075 * np.cos(2 * (phi + 5.2 * th)) * np.sin(th) ** 0.5
        q = np.stack([np.sin(th) * np.cos(phi), np.sin(th) * np.sin(phi), np.cos(th) * depth], -1) * (r * w * k)[..., None]
        m = np.stack([np.sin(th) * np.cos(phi), np.sin(th) * np.sin(phi), np.cos(th) / depth], -1)
        m /= np.linalg.norm(m, axis=-1, keepdims=True)
        M = np.stack([e1, e2, axis])
        return np.asarray(centre) + q @ M, m @ M
    t = np.linspace(0, 1, seg + 1)[None]
    p0 = rng.uniform(0, 2 * np.pi, (n, 1))
    th = np.arccos(rng.uniform(-0.35, 0.96, (n, 1)))
    phi = p0 + 2 * np.pi * turns * t * rng.uniform(0.7, 1.1, (n, 1))
    C, Nm = at(phi, np.clip(th - 0.38 * t, 0.06, 3), 1 + rng.uniform(-0.01, 0.055, (n, 1)) * np.ones_like(t))
    a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 21), np.linspace(0.02, 2.2, 10))
    X, M = at(a, b, 0.985 * np.ones_like(a))
    i = np.arange(9)[:, None] * 21 + np.arange(20)[None]
    F = np.stack([i, i + 21, i + 22, i + 1], -1).reshape(-1, 4)
    c = SOLID
    uv = np.stack([c[0] + (c[2] - c[0]) * (0.1 + 0.8 * b / 2.2), c[1] + (c[3] - c[1]) * (0.12 + 0.8 * np.abs(a / np.pi - 1))], -1)
    return (C, Nm, width * rng.uniform(0.7, 1.2, n)), (X.reshape(-1, 3), M.reshape(-1, 3), F, uv.reshape(-1, 2))


def puff(centre, r, n=150, seed=9, width=0.030, seg=3, core=0.80, tall=1.0):
    """A round puff of coiled hair. Returns the strands, and the closed shape inside them like bun()."""
    rng = np.random.default_rng(seed)
    i = np.arange(n) + 0.5
    z, a = 1 - 2 * i / n, np.pi * (1 + 5 ** 0.5) * i
    d = np.stack([np.sqrt(1 - z ** 2) * np.cos(a), np.sqrt(1 - z ** 2) * np.sin(a), z], 1) + rng.normal(0, 0.10, (n, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    side = np.cross(d, rng.normal(0, 1, (n, 3)))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    t = np.linspace(0, 1, seg + 1)[None, :, None]
    k = r * rng.uniform(0.93, 1.07, (n, 1, 1))
    # out of the middle, then leaning over so that the clumps overlap like shingles
    C = d[:, None] * k * (0.62 + 0.42 * np.sin(t * 1.35)) + side[:, None] * k * 0.34 * t ** 1.4
    ax = np.array([1, 1, tall])
    Nm = C / np.linalg.norm(C, axis=2, keepdims=True)
    p, q = np.meshgrid(np.linspace(0, 2 * np.pi, 19), np.linspace(0.02, np.pi - 0.02, 11))
    M = np.stack([np.sin(q) * np.cos(p), np.sin(q) * np.sin(p), np.cos(q)], -1)
    lump = 1 + 0.05 * np.sin(5 * p + 3 * q) * np.sin(q) + 0.04 * np.sin(3 * p - 7 * q) * np.sin(q)
    j = np.arange(10)[:, None] * 19 + np.arange(18)[None]
    F = np.stack([j, j + 19, j + 20, j + 1], -1).reshape(-1, 4)
    c = SOLID
    uv = np.stack([c[0] + (c[2] - c[0]) * (0.1 + 0.8 * q / np.pi), c[1] + (c[3] - c[1]) * (0.12 + 0.8 * np.abs(p / np.pi - 1))], -1)
    X = M * (r * core * lump)[..., None] * ax
    return (np.asarray(centre) + C * ax, Nm, width * rng.uniform(0.8, 1.2, n)), (np.asarray(centre) + X.reshape(-1, 3), M.reshape(-1, 3), F, uv.reshape(-1, 2))


def solid(name, X, M, F, uv):
    """A closed shape in the hair's own material."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(X.tolist(), [], F.tolist())
    me.uv_layers.new(name="UVMap").uv.foreach_set("vector", uv[F.ravel()].astype(np.float32).ravel())
    me.update()
    me.shade_smooth()
    me.normals_split_custom_set_from_vertices(M.tolist())
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def lashes(person, seed=5, n=20, long=1.0, width=0.0036):
    """Lashes on all four lids, following the lash strips of the base mesh."""
    import human as hm
    rng = np.random.default_rng(seed)
    out = []
    for s in "lr":
        eye = person.joint(f"{s}-eye")
        for k, lift in (("1", 1), ("2", -1)):
            f, _ = hm.part(f"helper-{s}-eyelashes-{k}")
            i = np.unique(np.concatenate(f))
            x = person.x[i]
            up = np.sign(x[:, 2].mean() - eye[2])
            q = np.linspace(x[:, 0].min() + 0.0012, x[:, 0].max() - 0.0008, n)
            d = np.linalg.norm(x - eye, axis=1)
            roots, tips = [], []
            for a in q:
                near = np.abs(x[:, 0] - a) < 0.0022
                roots.append(x[near][d[near].argmin()])
                tips.append(x[near][d[near].argmax()])
            smooth = lambda z: np.stack([np.convolve(np.pad(z[:, c], 2, "edge"), np.ones(5) / 5, "valid") for c in range(3)], 1)
            R, T = smooth(np.array(roots)), smooth(np.array(tips))
            t = np.linspace(0, 1, 4)[None, :, None]
            v = (T - R) * long * rng.uniform(0.75, 1.1, (n, 1)) * (1.0 if up > 0 else 0.7) + rng.normal(0, 0.0006, (n, 3))
            C = R[:, None] + v[:, None] * t + np.array([0, 0, up]) * 0.0022 * long * (t ** 2)
            Nm = np.repeat((np.cross(np.gradient(R, axis=0), v) * 1.0)[:, None], 4, 1)
            Nm = Nm / np.maximum(np.linalg.norm(Nm, axis=2, keepdims=True), 1e-9)
            Nm = Nm * np.where(Nm[..., 1:2] > 0, -1.0, 1.0)
            Nm = Nm + np.array([0, -0.2, 0])
            out.append((C, Nm, np.full(n, width) * (1.0 if up > 0 else 0.75)))
    return [np.concatenate(q) for q in zip(*out)]
