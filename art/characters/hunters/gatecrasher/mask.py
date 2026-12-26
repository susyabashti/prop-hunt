"""The Gatecrasher's mask: a hard white shell over the whole face, vented, with a sun painted on the brow by hand."""
import numpy as np
from mathutils import Vector
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import gaussian_filter, grey_dilation

import assemble as a
import cloth as c
import sew
import shell
import stuff as st
from skinpaint import step

R0 = 0.088  # metres on the flat drawing per radian round the head
EYE = np.array([(-0.0235, 0.0030), (-0.0170, 0.0105), (-0.0040, 0.0128), (0.0110, 0.0118), (0.0215, 0.0065), (0.0240, -0.0010), (0.0175, -0.0095), (0.0040, -0.0130), (-0.0120, -0.0110), (-0.0215, -0.0050)])
EYE_AT = (0.0335, 0.0005)
AT = np.zeros(3)  # the middle of the drawing: between the eyes, 9 cm in
OUTLINE = [(0.000, 0.0890), (0.030, 0.0870), (0.060, 0.0780), (0.085, 0.0600), (0.101, 0.0350), (0.107, 0.0050), (0.104, -0.0300), (0.094, -0.0620), (0.078, -0.0880), (0.056, -0.1080), (0.030, -0.1190), (0.000, -0.1225)]


def vents():
    """Middle, half length, half width and lean of every slot, for one half (x > 0) or on the middle line."""
    out = []
    for b in (90, 52):  # short slots between the rays of the sun
        r = np.radians(b)
        out.append((0.058 * np.cos(r), 0.004 + 0.066 * np.sin(r), 0.0075, 0.0026, r))
    out.append((0.0095, -0.0420, 0.0046, 0.0026, np.radians(62)))  # nostrils
    for i, (x, y) in enumerate(((0.0000, -0.0640), (0.0130, -0.0655), (0.0260, -0.0640), (0.0385, -0.0590))):  # a row at the mouth
        out.append((x, y, 0.0062, 0.0027, np.radians(90 - 7 * i)))
    for i, (x, y) in enumerate(((0.0065, -0.0855), (0.0195, -0.0845), (0.0320, -0.0795))):
        out.append((x, y, 0.0040, 0.0027, np.radians(90 - 9 * i)))
    for i in range(4):  # cheeks: a fan that opens toward the ears
        r = np.radians(-4 - 17 * i)
        out.append((0.036 + 0.036 * np.cos(r), -0.018 + 0.036 * np.sin(r), 0.0058, 0.0026, r))
    return out


def slot(x, y, l, w, lean, n):
    """Points round a slot with round ends."""
    k = n // 2
    a = np.concatenate([np.linspace(-np.pi / 2, np.pi / 2, k), np.linspace(np.pi / 2, 3 * np.pi / 2, k)])
    p = np.stack([np.where(np.arange(2 * k) < k, l - w, w - l) + w * np.cos(a), w * np.sin(a)], 1)
    r = np.array([[np.cos(lean), np.sin(lean)], [-np.sin(lean), np.cos(lean)]])
    return p @ r + (x, y)


class Shell:
    """Where the shell is, for a point of the drawing: x round the head, y up from the eyes."""

    def __init__(self, H, skull, gap=0.0065):
        e = (H.joint("l-eye") + H.joint("r-eye")) / 2
        self.o = e + (0, 0.090, 0)
        self.a, self.z = np.linspace(-1.75, 1.75, 121), np.linspace(-0.150, 0.115, 107)
        R = np.zeros((len(self.z), len(self.a)))
        for i, z in enumerate(self.z):
            for j, a in enumerate(self.a):
                d = np.array([np.sin(a), -np.cos(a), 0])
                h = skull.ray_cast(Vector(self.o + (0, 0, z) + d * 0.30), Vector(-d), 0.30)[0]
                R[i, j] = (np.array(h) - self.o)[:2] @ d[:2] if h is not None else 0.03
        # an egg that holds the face, then as close to the face as a stiff shell gets
        A, Z = np.meshgrid(self.a, self.z)
        egg = np.interp(np.abs(A), [0, 0.5, 1.0, 1.5, 1.75], [0.106, 0.102, 0.091, 0.083, 0.081]) * np.clip(1 - np.abs((Z + 0.012) / 0.215) ** 2.6, 0, 1) ** 0.5
        need = gaussian_filter(grey_dilation(R, 5), 1.5, mode="nearest") + gap - 0.0010
        S = np.maximum(need, egg)
        for _ in range(14):
            S = np.maximum(gaussian_filter(S, 5.0, mode="nearest"), need)
        self.R = gaussian_filter(S, 1.6, mode="nearest")
        ridge = 0.0022 * np.exp(-(A * R0 / 0.010) ** 2) * np.exp(-((Z + 0.012) / 0.024) ** 2)  # a soft bridge for the nose
        brow = 0.0026 * np.exp(-((Z - 0.022 - 0.010 * np.cos(A * 3)) / 0.0085) ** 2) * step(1.15, 0.8, np.abs(A))
        chin = 0.0030 * np.exp(-((Z + 0.098) / 0.014) ** 2) * np.exp(-(A * R0 / 0.026) ** 2)
        self.R = self.R + ridge + brow + chin

    def at(self, p, lift=0.0):
        f = RegularGridInterpolator((self.z, self.a), self.R, method="cubic")
        a = p[:, 0] / R0
        d = np.stack([np.sin(a), -np.cos(a), 0 * a], 1)
        return self.o + d * (f(np.stack([p[:, 1], a], 1)) + lift)[:, None] + np.stack([0 * a, 0 * a, p[:, 1]], 1)


def sheet(grid, eye_n, slot_n, rim_n, eye=1.0):
    """Triangles of the drawing with all openings cut out; with eye > 1 only those for the eyes, that much larger. Returns points, triangles and the open edges as loops."""
    half = np.array(OUTLINE)
    ring = shell.closed(np.concatenate([half, (half * (-1, 1))[1:-1][::-1]]), rim_n)
    holes = [shell.closed(EYE * (k * eye, eye) + (k * EYE_AT[0], EYE_AT[1]), eye_n) for k in (1, -1)]
    for x, y, l, w, lean in vents() if eye == 1 else ():
        q = slot(x, y, l, w, lean, slot_n)
        holes += [q, q * (-1, 1)] if abs(x) > 1e-6 else [q]
    p, f = shell.cut_out(ring, holes, shell.lattice((-0.108, 0.108), (-0.124, 0.092), grid), 0.42 * grid)
    return p, f, [ring, *holes]


def build(H, skull):
    """The shell for the game and its detailed surface, both as (points, triangles, place on the drawing)."""
    s = Shell(H, skull)
    out = []
    for grid, a, b, d in ((0.0125, 14, 8, 44), (0.0022, 60, 24, 220)):
        p, f, loops = sheet(grid, a, b, d)
        out.append((s.at(p), f, p, loops))
    return s, *out


def flat(P):
    """Where points lie on the drawing."""
    return np.arctan2(P[:, 0] - AT[0], AT[1] - P[:, 1]) * R0, P[:, 2] - AT[2]


def over_hair(a):
    """How high above the eyes the head strap runs, at the angle a from the front."""
    return np.interp(np.abs(a), [1.0, 1.35, 1.75, 2.4, np.pi], [0.034, 0.041, 0.040, 0.022, 0.010])


def straps(s, H, lift=0.0070):
    """An elastic band round the head and one over the crown, on top of the hair."""
    out = []

    o, R = shell.hull(H)

    def lay(way):  # way: directions from the middle of the head
        P = o + way * (R(np.stack([np.arcsin(way[:, 2]), np.arctan2(way[:, 0], -way[:, 1])], 1)) + lift)[:, None]
        for _ in range(4):
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        return P
    a_ = np.linspace(1.13, 2 * np.pi - 1.13, 34)
    turn = (a_ + np.pi) % (2 * np.pi) - np.pi
    d = shell.ring(o, R, turn, over_hair(turn) + s.o[2]) - o
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    P = lay(d)
    N = d * (1, 1, 0.25)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    P[[0, -1]] = s.at(np.array([[turn[0] * R0, over_hair(turn[0])], [turn[-1] * R0, over_hair(turn[-1])]]), -0.004)
    P[[1, -2]] = (P[[0, -1]] + P[[2, -3]]) / 2
    v, f = sew.strap(P, N, 0.024, 0.0022)
    out.append(a.Piece("mask strap", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), elastic, 0.8, bone="head"))
    e = np.radians(np.linspace(34, 172, 22))
    P2 = lay(np.stack([0 * e, -np.cos(e), np.sin(e)], 1))
    T = sew.along(P2)
    N2 = np.stack([0 * e, -T[:, 2], T[:, 1]], 1)
    P2[0] = s.at(np.array([[0, 0.083]]), -0.0035)[0]
    v, f = sew.strap(P2, N2, 0.020, 0.0022)
    out.append(a.Piece("crown strap", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), elastic, 0.8, bone="head"))
    k = len(P) // 2
    v, f = sew.buckle()
    out.append(sew.solid("mask buckle", v * (0.50, 0.62, 0.8) @ sew.frame((N[k] + N[k - 1]) / 2).T + (P[k] + P[k - 1]) / 2 + N[k] * 0.0022, f, brass, 0.9, "head"))
    for p in ((1.115, 0.036), (-1.115, 0.036), (0, 0.0832)):  # rivets hold the bands
        q = np.array([[p[0] * R0, p[1]]])
        n = (s.at(q, 0.01) - s.at(q))[0] / 0.01
        v, f = sew.lathe([(0.0052, 0.0), (0.0050, 0.0010), (0.0036, 0.0021), (0.0004, 0.0026)], 9)
        out.append(sew.solid("rivet", v @ sew.frame(n).T + s.at(q)[0], f, brass, 0.9, "head"))
    return out


def lining(s, thick=0.0052, wide=1.42):
    """Dark padding behind the shell, so that only the eyes are seen."""
    p, f, _ = sheet(0.021, 14, 4, 30, wide)
    p = p * 0.975
    return a.Piece("mask padding", s.at(p, -thick), f, a.hi(s.at(p, -thick), f), np.zeros(len(f), int), felt, 0.45, bone="head")


def cover(H, x):
    """The points of the head that nobody sees behind the mask."""
    e = (H.joint("l-eye") + H.joint("r-eye")) / 2
    u, v = np.arctan2(x[:, 0], e[1] + 0.090 - x[:, 1]) * R0, x[:, 2] - e[2]
    p = np.stack([u, v], 1)
    half = np.array(OUTLINE)
    ring = np.concatenate([half, (half * (-1, 1))[1:-1][::-1]])
    ok = shell.inside(p, ring * 0.86) & (np.abs(u) < 0.082) & (v > -0.088)
    for k in (1, -1):
        d = p - (k * EYE_AT[0], EYE_AT[1])
        ok &= (d[:, 0] / 0.043) ** 2 + (d[:, 1] / 0.030) ** 2 > 1
    return ok


def calm(H):
    """How much every point of the body still moves with the face: all of it at the eyes, nothing where the shell would be in the way."""
    d = np.min([np.linalg.norm(H.x - H.joint(f"{s}-eye"), axis=1) for s in "lr"], 0)
    return step(0.040, 0.024, d)


def pieces(H, skull):
    """The shell, its cut edges, the padding behind it and the bands that hold it."""
    s, low, high = build(H, skull)
    AT[:] = s.o
    out = [a.Piece("mask", low[0], low[1], a.hi(high[0], high[1]), np.zeros(len(low[1]), int), paint, 1.35, bone="head")]
    v, f = walls(s, low[3])
    out.append(a.Piece("mask edge", v, f, a.hi(v, f), np.zeros(2 * len(f), int), cut, 0.8, bone="head"))
    return [*out, lining(s), *straps(s, H)]


def walls(s, loops, thick=0.0042):
    """The cut edges: a strip from the outside inwards, round every opening."""
    V, F, m = [], [], 0
    for i, q in enumerate(loops):
        n = len(q)
        V += [s.at(q), s.at(q, -thick * (1.6 if i == 0 else 1.0))]
        j = np.arange(n)
        F.append(np.stack([j, (j + 1) % n, (j + 1) % n + n, j + n], 1) + m)
        area = 0.5 * (q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum()
        if (area > 0) == (i == 0):  # the rim looks outwards, the openings look inwards
            F[-1] = F[-1][:, ::-1]
        m += 2 * n
    return np.concatenate(V), np.concatenate(F)


IVORY, SUN, CORAL, INK, RESIN = "#d9d0ba", "#d9962a", "#c4513a", "#22344f", "#8a6a3e"


def paint(t):
    """Ivory gel coat, brushed colours, chips down to the resin."""
    x, y = flat(t.P)
    ax = np.abs(x)
    big, mid, fine = st.n_(t.P, 22, 101, 3), st.n_(t.P, 110, 102, 3), st.n_(t.P, 700, 103, 2)
    C = st.shade(st.base(t, IVORY), 1 + 0.035 * big + 0.015 * fine)
    C = st.mix(C, "#a88f63", np.clip(0.20 * step(0.0, 1.2, big + 0.6 * mid) + 0.35 * step(0.016, 0.0, t.hem) * step(-0.6, 0.8, mid), 0, 0.5))
    wob = 0.0005 * mid + 0.00015 * fine  # an unsteady hand
    streak = st.n_(np.stack([x + 0.3 * y, (y - 0.3 * x) * 0.12, 0 * x], 1), 1500, 104, 2)
    dry = 1 - 0.75 * step(0.5, 1.5, streak + 0.9 * st.n_(t.P, 45, 112, 2))  # here and there the brush ran dry
    on = np.zeros(len(x), np.float32)

    def brush(col, d, k=0.92):
        nonlocal C, on
        m = step(0.0006, -0.0006, d + wob) * dry
        C = st.mix(C, col, k * m)
        on = np.maximum(on, m)
    # the sun rises between the brows: a half disc and rays
    cx, cy = 0.0, 0.026
    r, a = np.hypot(x, y - cy), np.degrees(np.arctan2(y - cy, x))
    up = y > cy - 0.001
    brush(SUN, np.where(up, r - 0.0165, 9))
    brush(IVORY, np.where(up, np.abs(r - 0.0120) - 0.0009, 9), 0.8)
    for i, b in enumerate(np.linspace(8, 172, 9)):
        long = 0.052 if i % 2 == 0 else 0.041
        off = (a - b + 180) % 360 - 180
        half = np.interp(r, [0.0195, 0.0235, long], [0.0010, 0.0036, 0.0003])
        brush(SUN if i % 2 == 0 else CORAL, np.where((r > 0.0195) & (r < long) & up, np.abs(np.radians(off)) * r - half, 9))
    # ink round the eyes, drawn out to a point at the temples, and three strokes under each
    ex, ey = ax - EYE_AT[0], y - EYE_AT[1]
    e = np.sqrt((ex / 0.0255) ** 2 + (ey / 0.0140) ** 2)
    ring = (e - 1.0) * 0.0150 - 0.0040 - 0.0022 * step(0.0, 0.02, ex)
    wing = np.maximum(np.abs(ey - 0.0055 - 0.42 * (ex - 0.022)) - np.interp(ex, [0.018, 0.046], [0.0075, 0.0004]), np.where(ex > 0.012, -1, 9))
    brush(INK, np.minimum(ring, wing))
    for i, (sx, long) in enumerate(((-0.0105, 0.012), (0.0, 0.021), (0.0105, 0.014))):
        q = np.clip((-ey - 0.0195) / long, 0, 1)
        brush(CORAL if i == 1 else INK, np.where((-ey > 0.0195) & (-ey < 0.0195 + long), np.abs(ex - sx - 0.08 * sx) - 0.0023 * (1 - 0.65 * q), 9))
    # two coral bars on the chin
    for z0 in (-0.1000, -0.1060):
        brush(CORAL if z0 > -0.103 else INK, np.where(ax < 0.030 + (z0 + 0.10) * 0.8, np.abs(y - z0 - 0.10 * ax ** 1.6 * 10) - 0.0016, 9))
    # chips, scratches and cracks
    f1, _, rr = st.c_(t.P, 95, 105)
    near = step(0.007, 0.0, t.hem)
    chip = step(0.15, 0.10, f1 + 0.10 * fine * 0.4) * (rr > 0.90) + step(0.35, 0.75, near * (0.55 + 0.55 * mid)) * step(0.0045, 0.0015, t.hem)
    chip = np.clip(chip, 0, 1)
    g1, g2, _ = st.c_(t.P * (1, 1, 0.12), 130, 106)
    scratch = step(0.022, 0.0, g2 - g1) * step(0.5, 1.2, st.n_(t.P, 34, 107, 2))
    h1, h2, _ = st.c_(t.P, 48, 108)
    craze = step(0.014, 0.0, h2 - h1) * step(0.35, 1.0, st.n_(t.P, 17, 109, 2))
    C = st.mix(C, RESIN, 0.80 * chip)
    C = st.mix(C, "#f0e9d8", 0.45 * scratch * (1 - chip))
    C = st.mix(C, "#6b573a", 0.55 * craze)
    edge = step(0.0030, 0.0, t.hem)
    C = st.shade(C, 1 - 0.20 * edge)
    h = 0.00025 * on * (0.7 + 0.3 * fine) - 0.00055 * chip - 0.00015 * scratch - 0.0002 * craze - 0.0004 * edge + 0.00010 * mid
    rough = 0.34 + 0.12 * on + 0.35 * chip + 0.20 * scratch + 0.06 * mid + 0.10 * step(0.2, 1.2, big)
    return dict(color=C, rough=np.clip(rough, 0.2, 0.9).astype(np.float32), height=h)


def cut(t):
    """The thickness of the shell, seen in the openings."""
    C = st.mix(st.base(t, "#7a6340"), "#3a2f22", 0.5 + 0.3 * st.n_(t.P, 140, 111, 2))
    return dict(color=C, rough=np.full(len(C), 0.7, np.float32), height=np.zeros(len(C), np.float32))


def felt(t):
    C, h, r = st.felt(t, "#1d1a19", "#3a332c")
    return dict(color=C, rough=r, height=h)


def elastic(t):
    """Woven elastic: ribs along the band, gone soft and dusty."""
    e = t.edge
    rib = np.sin(e * 2 * np.pi / 0.0022)
    w = np.sin(st.run(t.P) * 2 * np.pi / 0.0016)
    C = st.shade(st.base(t, "#20293a"), 1 + 0.12 * rib + 0.06 * w)
    C = st.mix(C, "#7d7566", 0.18 * step(0.0, 1.3, st.n_(t.P, 40, 121, 3)) + 0.25 * step(0.0022, 0.0, e))
    return dict(color=C, rough=np.full(len(C), 0.88, np.float32), height=0.00025 * rib + 0.00006 * w)


def brass(t):
    return st.metal(t, "#b08a48", "#4a3317", 0.30, 1, 0.55)
