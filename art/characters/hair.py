"""Hair as thin ribbons that carry painted strands (hair cards)."""
import bpy
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

import skinpaint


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


# atlas: a 4 x 2 grid of dense locks on top, thin locks, brow hairs and lashes below
DENSE = [(i / 8 + 0.004, 0.502, (i + 1) / 8 - 0.004, 0.998) for i in range(8)]
SOLID = DENSE[7]
THIN = [(i / 8 + 0.004, 0.252, (i + 1) / 8 - 0.004, 0.498) for i in range(8)]
BROW = [(i / 8 + 0.004, 0.127, (i + 1) / 8 - 0.004, 0.248) for i in range(8)]
LASH = [(i / 8 + 0.004, 0.002, (i + 1) / 8 - 0.004, 0.123) for i in range(8)]


def atlas(res=1024, dark="#5b4028", light="#a5794c", grey="#cfc6ba", greys=0.45, seed=4, solid=False, roots=0.03):
    """Paint the strands. solid = the last dense lock has no gaps, for the inside of buns and puffs. Returns RGBA, colour filled in behind the strands so edges stay clean."""
    k = 3
    R = res * k
    rng = np.random.default_rng(seed)
    A = Image.new("L", (R, R), 0)
    G = Image.new("L", (R, R), 128)
    Q = Image.new("L", (R, R), 0)
    da, dg, dq = ImageDraw.Draw(A), ImageDraw.Draw(G), ImageDraw.Draw(Q)

    def cell(c, n, w0, bend, spread, start=0.0, short=0.45, soft=1.0):
        x0, x1, y0, y1 = c[0] * R, c[2] * R, (1 - c[3]) * R, (1 - c[1]) * R
        W, Hh = x1 - x0, y1 - y0
        b0 = rng.normal(0, bend)
        locks = rng.uniform(-0.40, 0.40, max(3, n // 16))
        tone = rng.normal(0, 16, len(locks))
        for _ in range(n):
            j = rng.integers(len(locks))
            r = np.clip(rng.normal(0, spread) if rng.random() < 0.45 else locks[j] + rng.normal(0, 0.05), -0.44, 0.44)
            pull = locks[j] * 0.35 + r * 0.65
            ln = rng.uniform(short, 1.0) if rng.random() < 0.7 else 1.0
            s0 = rng.uniform(0, start)
            t = np.linspace(0, 1, 14)
            x = 0.5 + r * (1 - t ** 1.5) + pull * t ** 1.5 * rng.uniform(0.75, 1.05) + (b0 + rng.normal(0, bend * 0.6)) * t ** 2 + 0.012 * np.sin(t * rng.uniform(4, 9) + rng.uniform(0, 6))
            y = s0 + t * (ln - s0)
            X, Y = x0 + np.clip(x, 0.02, 0.98) * W, y0 + y * Hh * 0.985
            g = int(np.clip(rng.normal(128 + tone[j], 30), 20, 245))
            q = 255 if rng.random() < greys else 0
            for i in range(13):
                w = max(1, int(round(w0 * k * (1 - 0.75 * t[i] ** 1.5))))
                p = [(X[i], Y[i]), (X[i + 1], Y[i + 1])]
                da.line(p, fill=int(255 * soft), width=w)
                dg.line(p, fill=g, width=w)
                dq.line(p, fill=q, width=w)
    for c in DENSE:
        cell(c, 170, 1.15, 0.04, 0.21, roots, 0.45)
    for c in THIN:
        cell(c, 48, 1.05, 0.06, 0.21, 0.12, 0.35)
    for c in BROW:
        cell(c, 15, 1.5, 0.05, 0.20, 0.15, 0.6)
    for i, c in enumerate(LASH):
        cell(c, 3 + i % 2, 2.4, 0.06, 0.24, 0.0, 0.85)
    rs = lambda im: np.asarray(im.resize((res, res), Image.BOX), np.float32) / 255
    a, g, q = rs(A), rs(G), rs(Q)
    c = lambda h: skinpaint.rgb(h).astype(np.float32)
    t = np.clip((g - 0.5) * 1.9 + 0.5, 0, 1)[..., None]
    col = c(dark) * (1 - t) + c(light) * t
    k_ = np.clip(q / np.maximum(a, 0.05), 0, 1)[..., None]
    col = col * (1 - k_) + c(grey) * (0.70 + 0.30 * t) * k_
    # lashes are always dark
    low = np.arange(res)[:, None, None] > res * 0.875
    col = np.where(low, c("#1c120c") * (0.8 + 0.4 * t), col)
    mean = np.where(low, c("#1c120c"), c(dark) * 0.5 + c(light) * 0.5)
    f = np.clip(a * 1.6, 0, 1)[..., None]
    col = col * f + mean * (1 - f)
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


def swept(H, eyes, to, n=420, seed=6, line=skinpaint.HAIRLINE, width=0.013, seg=6, gap=0.004, volume=0.008, edge=0.45, wild=0.05):
    """Long hair combed from the hairline over the head and gathered at the point `to`."""
    S = skinpaint.Sheet(H.P, H.N, H.mask)
    dens = skinpaint.hair_area(S, eyes, line)
    rim = dens * (1 - skinpaint.hair_area(S, eyes, [(a, h + 0.014) for a, h in line]))
    m = int(n * edge)
    u, v = (np.concatenate(q) for q in zip(scatter(H, dens, n - m, seed), scatter(H, rim, m, seed + 1)))
    rng = np.random.default_rng(seed)
    p, nr, *_ = H.at(u, v)
    x = p + nr * 0.0004
    to = np.asarray(to, float)
    left = np.linalg.norm(to - x, axis=1)
    step_ = left * 1.22 / seg
    side = rng.normal(0, wild, n)
    g = gap * rng.uniform(0.6, 1.2, n)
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
        high = 1 + volume / gap * np.sin(np.pi * min(t * 1.05, 1)) * np.clip((x[:, 2] - eyes[2]) / 0.08, 0.15, 1)
        x, k = H.outside(x, g * high * min(1, 0.12 + 1.5 * t))
        out.append(x.copy())
        nrm.append(k)
    C = np.stack(out, 1)
    ok = (skinpaint.from_ear(C, eyes) > 1.15).all(1)  # over and behind the ears, never on them
    return C[ok], np.stack(nrm, 1)[ok], (width * rng.uniform(0.7, 1.2, n))[ok]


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
