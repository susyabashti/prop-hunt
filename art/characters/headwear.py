"""What soldiers wear on their heads: a cut-out cloth mask, wrap-around glasses, a helmet cut high over the ears with rails, a headset with a microphone, and chin straps.
The sizes follow real ones: a shell of 7 mm that stands 12 mm off the head, rails of 30 mm, ear cups of 60 by 90 mm, straps of 19 mm."""
import numpy as np
from scipy.interpolate import CubicSpline
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import mounts as mt
import sew
import shapes
import shell
import stuff as st
from hunters.detective.headgear import K, Skull, bottom
from ink import Ink, slab
from skinpaint import step

UP = np.array([0, 0, 1.0])


def eyes_of(H):
    return (H.joint("l-eye") + H.joint("r-eye")) / 2


# ---------------------------------------------------------------- the helmet

class Shell:
    """The outside of the helmet: round(az) goes round it, s from 0 at the rim to 1 at the top."""
    RIM = np.array([(0, 0.0215), (28, 0.0210), (48, 0.0200), (60, 0.0270), (74, 0.0400), (88, 0.0455), (102, 0.0420), (116, 0.0230), (130, -0.0040), (148, -0.0240), (180, -0.0310)])

    def __init__(self, H, lift=0.0210, head=None):
        self.eyes, self.head = eyes_of(H), head
        x = c.surface(H, 1)[0]
        q = x[x[:, 2] > self.eyes[2] + 0.030]
        self.A, self.B, self.top = np.abs(q[:, 0]).max() + lift, np.ptp(q[:, 1]) / 2 + lift * 0.95, q[:, 2].max() + lift * 1.02
        self.mid = np.array([0, (q[:, 1].min() + q[:, 1].max()) / 2, self.eyes[2] + 0.030])

    def rim(self, az):
        d = np.abs(np.degrees((np.asarray(az, float) + np.pi) % (2 * np.pi) - np.pi))
        k = np.arange(0, 181.0)
        z = np.interp(k, *self.RIM.T)
        z = np.convolve(np.pad(z, 9, mode="reflect"), np.hanning(21)[1:-1] / np.hanning(21).sum(), "valid")
        return self.eyes[2] + np.interp(d, k, z)

    def at(self, az, s, out=0.0):
        az, s = np.broadcast_arrays(np.asarray(az, float), np.asarray(s, float))
        zr = self.rim(az)
        z = zr + (self.top - zr) * np.sin(s * np.pi / 2)
        k = np.clip((z - self.mid[2]) / (self.top - self.mid[2]), 0, 1)
        r = (1 - k ** 2.25) ** (1 / 2.1) - 0.045 * np.clip((self.mid[2] - z) / 0.07, 0, 1) ** 2 * (np.cos(az) < 0)
        r = np.maximum(r, 0.012)
        flare = 0.0030 * np.exp(-(z - zr) / 0.012)  # the rim turns out a little
        d = np.stack([np.sin(az), -np.cos(az), 0 * az], -1)
        P = self.mid * (1, 1, 0) + d * np.stack([self.A * r + flare, self.B * r + flare, 0 * r], -1)
        P[..., 2] = z
        return P + d * np.asarray(out)[..., None]

    def mesh(self, n, rows, inner=True):
        az = np.linspace(-np.pi, np.pi, n, endpoint=False)
        R = []
        if inner:
            b = self.at(az, 0)
            lip, wall, seal = b + (0, 0, 0.0004) - self._out(az) * 0.0080, b + (0, 0, 0.012) - self._out(az) * 0.0110, self.skull(b, SEAL, -0.0030)
            R = [seal, wall * 0.42 + seal * 0.58 + (0, 0, 0.0035), wall, lip]  # the padding: from the rim up and in, until it lies on the mask, so that nobody looks past it
        R += [self.at(az, np.full(n, s)) for s in rows]
        x = np.concatenate([*R, self.at(np.zeros(1), np.ones(1))])
        F = a.tris(shapes.grid(n, len(R)))
        e, t = n * (len(R) - 1), len(x) - 1
        i = np.arange(n)
        F = np.concatenate([F, np.stack([e + i, e + (i + 1) % n, np.full(n, t)], 1)])
        m = np.cross(x[F[:, 1]] - x[F[:, 0]], x[F[:, 2]] - x[F[:, 0]])
        if (m[-n:, 2]).sum() < 0:
            F = F[:, ::-1]
        return x, F, np.r_[np.repeat(np.arange(len(R)), n), len(R)]

    def _out(self, az):
        return np.stack([np.sin(az), -np.cos(az), 0 * az], -1)

    def climb(self, b, up):
        """Where the head under the rim points b is `up` metres higher than they are: (round, up) as the mask is drawn."""
        d = b - self.head.o
        az, el = np.arctan2(d[:, 0], -d[:, 1]), np.radians(np.linspace(-40, 75, 116))
        z = np.array([self.head.lay(np.stack([az, np.full(len(az), e)], 1), 0.003)[:, 2] for e in el])
        return np.stack([az, [np.interp(h, np.maximum.accumulate(z[:, i]), el) for i, h in enumerate(b[:, 2] + up)]], 1)

    def skull(self, b, up, lift):
        return self.head.lay(self.climb(b, up), lift)

    def mask_top(self, az):
        """How high the mask goes under the padding, in degrees: well above the line where they meet."""
        q = np.linspace(-np.pi, np.pi, 121)
        t = self.climb(self.at(q, 0 * q), SEAL + 0.014)
        i = np.argsort(t[:, 0])
        return np.minimum(np.degrees(np.interp(az, t[i, 0], t[i, 1], period=2 * np.pi)), 57)


SEAL = 0.027  # how far above the rim the padding meets the head


def helmet(H, pal, style="six", head=None):
    """The shell and what is fixed on it. style: "fast" = a painted shell with air holes and a square of velcro on each side; "six" = many small squares of velcro, a weight pouch behind."""
    S = Shell(H, head=head or Skull(H))
    hx, hF, _ = S.mesh(200, np.linspace(0, 0.985, 56))
    tree = c.bvh(*S.mesh(160, np.linspace(0, 0.985, 44), False)[:2])
    x, F, row = S.mesh(52, [0, 0.05, 0.20, 0.38, 0.55, 0.72, 0.87])
    m = x[F].mean(1)
    inside = row[F].max(1) <= 4
    lab = np.where(inside, 3 + (m[:, 1] > S.mid[1]), np.where(np.abs(m[:, 0]) < 0.052, 0, np.where(m[:, 0] > 0, 1, 2)))
    ball = lambda out, r=0.11: mt.Ball(tree, S.mid, out, r)
    front, back, top = ball((0, -1, 0.42)), ball((0, 1, 0.02)), mt.Ball(tree, S.mid, (0, 0.10, 1), 0.10, (0, -1, 0))
    left = ball((1, 0.06, 0.20))
    patches = [(top, (0, 0.010), (0.056, 0.050), 0.006)]
    vents = []
    if style == "fast":
        patches = [(left, (-0.004, 0.064), (0.070, 0.036), 0.007), (back, (0, 0.078), (0.080, 0.030), 0.006), (top, (0, -0.022), (0.044, 0.062), 0.007)]
        vents = [(top, (s * u, v), turn * s) for s in (-1, 1) for u, v, turn in ((0.029, 0.066, 62), (0.047, 0.024, 74), (0.046, -0.034, 104), (0.026, -0.078, 118))]
    else:
        patches += [(left, (-0.004, 0.064), (0.060, 0.030), 0.005), (left, (0.064, 0.038), (0.034, 0.036), 0.005), (left, (-0.060, 0.050), (0.026, 0.026), 0.005), (back, (0, 0.078), (0.088, 0.024), 0.005)]
    az_ = lambda P: np.arctan2((P[:, 0]) / S.A, -(P[:, 1] - S.mid[1]) / S.B)
    rails = rail_line(S)

    def paint(t):
        P = t.P * np.float32([1, 1, 1])
        Q = np.abs(P) * np.float32([1, 0, 0]) + P * np.float32([0, 1, 1])
        inn = (t.N * np.column_stack([P[:, 0], P[:, 1] - S.mid[1], 0 * P[:, 2]])).sum(1) < 0
        k = Ink(t, pal, "coat", pal.get("helmet"))
        az, z = az_(P), P[:, 2] - S.rim(az_(P)).astype(np.float32)
        bead = 0.0085 if style == "fast" else 0.0055
        k.cut(np.where(inn, 9, np.abs(z - bead)), 0.0008, 0.0008, 0.30)
        if style == "fast":  # a dark rubber edge, a raised line over it, and oblong holes for air with a soft lip
            rim = step(bead, bead - 0.0006, z) * ~inn
            k.tint(pal["rim"], 0.94 * rim).up(0.0007 * np.exp(-((z - bead - 0.0028) / 0.0014) ** 2) * ~inn)
            k.r = (k.r * (1 - rim) + 0.72 * rim).astype(np.float32)
            for mount, at, turn in vents:
                q = mount.uv(P)
                d = np.where(((P - mount.at) @ mount.z > 0.02) & ~inn, slab(q[:, 0], q[:, 1], 0.0300, 0.0105, 0.0051, at, turn), 9)
                k.up(0.0008 * np.exp(-((d - 0.0022) / 0.0015) ** 2) - 0.0040 * step(0.0008, -0.0022, d)).dim(0.90 * step(0.0002, -0.0016, d))
                k.tint(pal["pale"], 0.25 * np.exp(-((d - 0.0014) / 0.0009) ** 2))
            scratch = np.abs(st.n_(P * np.float32([1, 0.35, 1]), 120, 541, 2))  # thin scratches and a few chips from use
            k.tint(pal["pale"], 0.34 * np.exp(-(scratch / 0.018) ** 2) * step(0.5, 1.1, st.n_(P, 24, 542, 3)) * ~inn).dust(0.10)
        for mount, at, (w, h), r in patches:
            p = (Q if mount is left else P) - mount.at
            ahead = p @ mount.z > 0.02
            q = mount.uv(Q if mount is left else P)
            d = np.where(ahead & ~inn, slab(q[:, 0], q[:, 1], w, h, r, at), 9)
            k.patch(d, 0.0013, "velcro", sewn=0)
        # inside: soft pads, side by side, in dark cloth
        pad = np.abs(np.mod(az / 0.42 + 0.5, 1) - 0.5) * 0.42 * 0.11
        k.over(inn * step(0.0035, 0.0050, z), "jersey", "#232325").up(0.0030 * inn * step(0.0, 0.009, pad)).dim(inn * (0.30 * step(0.0030, 0.0005, pad) + 0.55 * step(0.006, 0.026, z)))
        k.worn(np.where(inn, 9, np.abs(z)), 0.12 if style == "fast" else 0.30, 0.0035)
        return k.done()
    out = [a.Piece("helmet", x, F, a.hi(hx, hF), a.tidy(lab, F, 2, 8), paint, 1.0, [(0, 1), (0, 2)], bone="head")]
    hard = lambda name, mount, ring, prof, p, **how: mt.pad(name, mount, ring, prof, p, bone="head", **how)

    # the mount for night glasses: a plate, a frame on it, a dark socket, two lugs
    fast = style == "fast"

    def p_plate(t):
        k = Ink(t, pal, "polymer", pal["hard"] if fast else None)
        k.hole(slab(t.u, t.v, 0.020, 0.026, 0.004, (0, 0.002)), 0.0030, 0.6).screw(t.u, t.v, (0, 0.0225), 0.0030).screw(t.u, t.v, (-0.018, -0.020), 0.0030).screw(t.u, t.v, (0.018, -0.020), 0.0030)
        return k.worn(t.e, 0.30, 0.002).done()
    sh = mt.round_off([(-0.033, -0.034), (0.033, -0.034), (0.026, -0.010), (0.029, 0.016), (0.017, 0.031), (-0.017, 0.031), (-0.029, 0.016), (-0.026, -0.010)] if fast else [(-0.026, -0.027), (0.026, -0.027), (0.026, 0.012), (0.015, 0.030), (-0.015, 0.030), (-0.026, 0.012)], 0.005, 2)
    out.append(hard("shroud", front, sh, [(0, -0.003), (0, 0.0048), (0.0018, 0.0066)], p_plate, scale=1.3))
    fr = mt.round_off([(-0.0155, -0.018), (0.0155, -0.018), (0.0155, 0.014), (0.010, 0.019), (-0.010, 0.019), (-0.0155, 0.014)], 0.003, 2)

    def p_frame(t):
        k = Ink(t, pal, "polymer", "#242527")
        return k.hole(slab(t.u, t.v, 0.0185, 0.0235, 0.003, (0, -0.001)), 0.0030, 0.75).cut(t.v + 0.006, 0.0008, 0.0006).worn(t.e, 0.35, 0.002).done()
    out.append(hard("shroud frame", front, fr, [(0, 0.004), (0, 0.0120), (0.0014, 0.0135)], p_frame, scale=1.3))
    p_dark = lambda t: Ink(t, pal, "polymer", "#2a2b2d").cut(t.v, 0.0008, 0.0006).worn(t.e, 0.30, 0.002).done()
    if fast:  # the foot of the night glasses, folded up, and behind it a short post for a light
        out.append(hard("foot", front, mt.round_off([(-0.014, 0.030), (0.014, 0.030), (0.018, 0.050), (0.013, 0.066), (-0.013, 0.066), (-0.018, 0.050)], 0.004, 2), [(0, -0.002), (0, 0.0090), (0.0022, 0.0118)], lambda t: Ink(t, pal, "polymer", "#242527").hole(slab(t.u, t.v, 0.0120, 0.0075, 0.002, (0, 0.042)), 0.0026, 0.75).cut(t.v - 0.0535, 0.0010, 0.0009, 0.5).screw(t.u, t.v, (0, 0.0590), 0.0030).worn(t.e, 0.34, 0.002).done(), scale=1.2))
        for s in (-1, 1):
            out.append(hard(f"foot arm {s}", front, mt.box(0.0060, 0.034, 0.002, 2, (s * 0.0200, 0.044)), [(0, -0.002), (0, 0.0130), (0.0014, 0.0146)], p_dark))
        post = ball((0, 0.80, 1))
        out.append(hard("post foot", post, mt.box(0.020, 0.026, 0.004, 2), [(0, -0.002), (0, 0.0040), (0.0018, 0.0058)], p_dark))
        out.append(hard("post", post, mt.box(0.0085, 0.0110, 0.003, 2), [(0, 0.003), (0, 0.0190), (-0.0022, 0.0205), (-0.0022, 0.0250), (0.0010, 0.0266)], p_dark))
    for s in () if fast else (-1, 1):
        out.append(hard(f"lug {s}", front, mt.box(0.0085, 0.026, 0.002, 2, (s * 0.0315, -0.004)), [(0, -0.002), (0, 0.0078), (0.0016, 0.0094)], p_dark))

    # rails over the ears
    low, high = rails
    ring = mt.round_off(np.concatenate([low, high[::-1]]), 0.006, 2)

    def p_rail(t):
        k = Ink(t, pal, "polymer", pal["hard"], rough=0.60)
        s, d = along_line((low + high) / 2, t.u, t.v)
        L = np.linalg.norm(np.diff((low + high) / 2, axis=0), axis=1).sum()
        slot = np.hypot(np.maximum(np.abs(np.mod(s / 0.0125, 1) - 0.5) * 0.0125 - 0.0032, 0), np.maximum(np.abs(d - 0.0015) - 0.0028, 0)) - 0.0010
        k.hole(np.where((s > 0.020) & (s < L - 0.055), slot, 9), 0.0022, 0.72)
        k.cut(np.abs(d + 0.0085), 0.0009, 0.0008, 0.4)
        for q in (0.010, L - 0.040, L - 0.012):
            i = np.argmin(np.abs(np.r_[0, np.cumsum(np.linalg.norm(np.diff((low + high) / 2, axis=0), axis=1))] - q))
            k.screw(t.u, t.v, ((low + high) / 2)[i], 0.0042)
        return k.worn(t.e, 0.30, 0.0022).done()
    r = hard("rail", left, ring, [(0, -0.003), (0, 0.0058), (0.0024, 0.0082)], p_rail, scale=1.15)
    out += [r, mt.mirrored(r)]
    cleat = ball((np.sin(0.80), -np.cos(0.80), 0.06))
    r = hard("cleat", cleat, mt.box(0.017, 0.024, 0.004, 2, (0, 0.004)), [(0, -0.002), (0, 0.0075), (0.0025, 0.0105)], lambda t: Ink(t, pal, "polymer", "#2b2c2e").hole(slab(t.u, t.v, 0.0085, 0.0050, 0.002, (0, 0.006)), 0.002).worn(t.e, 0.3, 0.002).done())
    out += [r, mt.mirrored(r)]

    # behind: a flat pouch with weights
    if not fast:
        def p_pouch(t):
            k = Ink(t, pal)
            top = t.h > 0.008
            k.sew(np.where(top, t.e, 9), t.u + t.v, 0.0035).cut(np.where(top, t.v - 0.012, 9), 0.0012, 0.0010, 0.45).sew(np.where(top, np.abs(t.v - 0.012), 9), t.u, 0.0026)
            k.patch(np.where(top, slab(t.u, t.v, 0.062, 0.022, 0.003, (0, -0.008)), 9), 0.0010, "velcro", sewn=0)
            return k.worn(t.e, 0.25, 0.0025).done()
        out.append(hard("weight pouch", ball((0, 1, 0.10)), mt.box(0.112, 0.056, 0.009, 3), [(0, -0.004), (0, 0.0090), (0.0040, 0.0130)], p_pouch, grid=0.028))
    return S, out


def rail_line(S):
    """The lower and the upper edge of a rail, on the drawing of the left side."""
    tree = c.bvh(*S.mesh(160, np.linspace(0, 0.985, 44), False)[:2])
    left = mt.Ball(tree, S.mid, (1, 0.06, 0.20), 0.11)
    az = np.radians([50, 60, 72, 86, 100, 113, 125, 137])
    hi_ = np.array([0.027, 0.030, 0.031, 0.030, 0.030, 0.030, 0.028, 0.024])

    def up(z):  # from the height above the rim to the place on the shell
        P = []
        for q, h in zip(az, z):
            s = np.linspace(0, 1, 200)
            X = S.at(np.full(200, q), s)
            L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]
            P.append(X[np.argmin(np.abs(L - h))])
        return left.uv(np.array(P))
    return up(np.full(len(az), 0.0055)), up(hi_)


def along_line(P, u, v):
    """Metres along a line on the drawing, and the signed distance to it."""
    p = np.stack([u, v], 1)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    best, s, d = np.full(len(p), 9.0), np.zeros(len(p)), np.zeros(len(p))
    for i in range(len(P) - 1):
        e = P[i + 1] - P[i]
        l = np.linalg.norm(e)
        q = (p - P[i]) @ e / l
        k = np.clip(q, 0 if i else -9, l if i < len(P) - 2 else 9)
        g = np.linalg.norm(p - P[i] - k[:, None] * e / l, axis=1)
        m = g < best
        side = np.sign((p - P[i]) @ np.array([-e[1], e[0]]))
        best[m], s[m], d[m] = g[m], (L[i] + k)[m], (g * side)[m]
    return s.astype(np.float32), d.astype(np.float32)


# ---------------------------------------------------------------- the mask

SLOT = (41.0, 12.0, 4.0, 11.0)  # the opening for the eyes: half width, half height, how far above the eyes its middle is, in degrees, and how far it reaches up over the nose. H.slot = another one


def slot(H, n, grow=0.0):
    o, S = eyes_of(H) + (0, 0.095, 0.010), getattr(H, "slot", SLOT)
    e = H.joint("l-eye") + (0, -0.013, 0) - o
    mid = np.degrees(np.arctan2(e[2], np.hypot(e[0], e[1]))) + S[2]
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    f = lambda q: np.sign(q) * np.abs(q) ** 0.72
    az, el = (S[0] + grow) * f(np.cos(t)), (S[1] + grow) * f(np.sin(t))
    el = el + np.where(el < 0, S[3] * np.exp(-(az / 11.0) ** 2), 0)  # the mask reaches up over the nose
    return np.radians(np.stack([az, mid + el], 1))


def mask(H, weights, pal, folds=0.0, top=None, head=None, bound=False):
    """A thin cloth mask with one opening for the eyes. folds = how deep it bunches round the neck. top(az) = how high it reaches, in degrees. bound = a rolled edge round the opening, where no glasses hide it."""
    head = head or Skull(H)
    o = head.o

    def lay(ae, lift=0.0030):
        az, el = ae[:, 0], ae[:, 1]
        down = np.maximum(np.radians(-58) - el, 0) * K
        q = 2 * np.pi * down / 0.0135 + 0.9 * np.sin(2 * az + 0.6) + 1.3 * np.sin(az - 1)
        w = folds * step(0.0, 0.012, down) * (0.65 + 0.35 * np.sin(q) + 0.30 * np.sin(0.53 * q + 3 * az))
        return head.lay(ae, lift + w)

    def sheet(fine):
        grid, side, along = (0.0044, 46, 150) if fine else (0.0145, 13, 46)
        hole = slot(H, 96 if fine else 34)
        az = np.linspace(-np.pi, np.pi, along)
        low, high = np.radians(bottom(az) - (13 if folds else 0)), np.radians(top(az))
        up = np.linspace(low[0], high[0], side)
        edge = np.concatenate([np.stack([az, low], 1), np.stack([0 * up + np.pi, up], 1)[1:], np.stack([az[::-1], high[::-1]], 1)[1:], np.stack([0 * up - np.pi, up[::-1]], 1)[1:-1]])
        p = shell.lattice((-np.pi * K, np.pi * K), (np.radians(-112) * K, np.radians(60) * K), grid)
        if folds and not fine:  # the folds need rows
            p = np.concatenate([p[p[:, 1] > np.radians(-60) * K], shell.lattice((-np.pi * K, np.pi * K), (np.radians(-112) * K, np.radians(-61) * K), 0.0165) * (1, 1)])
        if not fine:
            q = shell.lattice((-0.62 * K, 0.62 * K), (np.radians(-66) * K, np.radians(0) * K), grid * 0.56)  # the nose, the mouth and the chin
            p = np.concatenate([p[~((np.abs(p[:, 0]) < 0.66 * K) & (np.abs(p[:, 1] - np.radians(-33) * K) < np.radians(35) * K))], q])
        v, f = shell.cut_out(edge * K, [hole * K], p, grid * (0.5 if fine else 0.26))
        ae = v / K
        x = lay(ae)
        i = np.arange(len(x))
        l, r = np.nonzero(ae[:, 0] < -np.pi + 1e-6)[0], np.nonzero(ae[:, 0] > np.pi - 1e-6)[0]
        i[r] = l[cKDTree(x[l]).query(x[r])[1]]
        return c.compact(x, i[f])[:2]
    hx, hF = sheet(True)
    x, F = sheet(False)
    m = x[F].mean(1) - o

    def paint(t):
        """Thin jersey: fine ribs, a seam over the nose and one under the jaw."""
        d = t.P - o.astype(np.float32)
        az, el = np.arctan2(d[:, 0], -d[:, 1]), np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))
        U = az * 0.108
        slub, big = st.n_(t.P, 900, 511, 2), st.n_(t.P, 20, 512, 3)
        rib = np.sin(U * 2 * np.pi / 0.0021)
        C = st.shade(st.base(t, pal["mask"]), 1 + 0.05 * slub + 0.06 * rib + 0.08 * big)
        k = Ink(t, pal, "jersey", pal["mask"])
        k.C, k.h, k.r = C, 0.00006 * slub + 0.00008 * rib, np.full(len(U), 0.93, np.float32)
        side = np.abs(np.abs(U) - 0.60 * 0.108 - 0.10 * np.maximum(-el - 0.5, 0) * 0.108)
        low = el < -0.20
        for q in (np.where(low, side, 9), np.where((el < -0.62) | (np.abs(U) > 0.065), np.abs(el + 0.98) * 0.11, 9)):
            k.cut(q, 0.0010, 0.0005, 0.30)
            a_, g = st.stitch(q, U + el * 0.1, 0.0022, 0.0026, 0.0006)
            k.tint("#5b5c5e", 0.35 * a_).up(0.0002 * a_)
        k.tint("#54565a", np.clip(0.06 + 0.10 * big, 0, 0.3)).dust(0.10)
        h = t.hem
        k.up(0.0008 * step(0.0050, 0.0030, h)).cut(np.abs(h - 0.0050), 0.0008, 0.0004, 0.3)
        return k.done()
    out = [a.Piece("mask", x, F, a.hi(hx, hF), (np.abs(np.arctan2(m[:, 0], -m[:, 1])) > 1.75).astype(int), paint, 1.0, W=weights(x))]
    if bound:
        q = slot(H, 34)
        v, f = shapes.tube(lay(q, 0.0022), 0.0019, 5, closed=True, up=np.array([0, -1.0, 0.2]))
        lab, glue = sew.slit(a.tris(f), 5, len(q), 2)
        out.append(a.Piece("mask edge", v, a.tris(f), a.hi(v, f), lab, lambda t: Ink(t, pal, "jersey", pal["mask"]).done(), 1.0, glue, W=weights(v)))
    return lay, out


def around(H, x):
    d = x - eyes_of(H) - (0, 0.095, 0.010)
    return np.stack([np.arctan2(d[:, 0], -d[:, 1]), np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))], 1)


def cover(H, x):
    """Everything but the skin round the eyes is hidden for good: under the mask, the sleeves and the gloves."""
    d = x - eyes_of(H) - (0, 0.095, 0.010)
    return ~(shell.inside(around(H, x), slot(H, 60, 5.0)) & (d[:, 1] < 0) & (np.linalg.norm(d, axis=1) < 0.2))


def tuck(H, x):
    """The skin at the edge of the opening lies a little deeper, away from the cloth."""
    d = x - eyes_of(H) - (0, 0.095, 0.010)
    p, e = around(H, x), slot(H, 90)
    far = cKDTree(e).query(p)[0] * K
    k = step(0.0045, 0.0005, np.where(shell.inside(p, e), far, 0))
    return x - d / np.linalg.norm(d, axis=1, keepdims=True) * (0.0035 * k)[:, None]


def calm(H, x=None):
    """Glasses press on the brow, so only the jaw and the cheeks move, and the cloth holds them back."""
    x = H.x if x is None else x
    el = np.degrees(around(H, x)[:, 1])
    return 0.15 + 0.45 * step(-12, -30, el)


# ---------------------------------------------------------------- glasses

def glasses(H, lay, pal):
    """Wrap-around glasses with one dark shield, a bar along its top and flat arms."""
    eyes = eyes_of(H)
    R = 0.078
    bend = lambda u, v: R - np.sqrt(np.maximum(R * R - np.clip(u, -0.074, 0.074) ** 2, 1e-6)) + 0.10 * -v
    half = np.array([(0, 0.0165), (0.016, 0.0190), (0.034, 0.0198), (0.054, 0.0168), (0.0655, 0.0095), (0.0675, 0.000), (0.061, -0.0115), (0.047, -0.0205), (0.031, -0.0215), (0.019, -0.0155), (0.0115, -0.0045), (0.005, 0.0015)])
    def round_(p, n):  # the same outline without corners
        k = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        return CubicSpline(k, p)(np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(k)), k))
    half = round_(half, 22)
    ring = np.concatenate([half, (half * (-1, 1))[1:][::-1]])
    g = np.stack(np.meshgrid(np.radians(np.linspace(-50, 50, 41)), np.radians(np.linspace(-22, 14, 25))), -1).reshape(-1, 2)
    P = np.concatenate([lay(g, 0.0034), c.surface(H, 1)[0]])
    p = P - eyes
    on = shell.inside(p[:, [0, 2]], ring) & (p[:, 1] < 0.05)
    ahead = (p[on, 1] - bend(p[on, 0], p[on, 2])).min()
    at = eyes + (0, ahead - 0.0035, 0)
    m = mt.Front(at, (0, -1, 0), bend)

    def p_lens(t):
        k = Ink(t, pal, "polymer", "#0a0b0d", rough=0.08)
        k.h = k.h * 0
        k.C = st.shade(st.base(t, "#0b0c0f"), 1 + 0.25 * step(-0.02, 0.02, t.v))
        k.r = (0.08 + 0.05 * np.clip(st.n_(t.P, 40, 521, 3), 0, 1)).astype(np.float32)
        return k.done()
    frame = lambda t: Ink(t, pal, "polymer", "#1c1d1f", rough=0.42).done()
    out = [mt.pad("lens", m, ring, [(0, -0.0012), (0, 0.0004), (0.0014, 0.0016)], p_lens, grid=0.016, bone="head")]
    top = half[:np.argmax(half[:, 0])]
    line = np.concatenate([(top * (-1, 1))[1:][::-1], top])
    bar = np.concatenate([line + (0, 0.0012), (line - np.stack([0.10 * line[:, 0], np.full(len(line), 0.0052)], 1))[::-1]])
    out.append(mt.pad("frame", m, bar, [(0, -0.0034), (0, 0.0020), (0.0012, 0.0034)], frame, bone="head"))
    a0 = m(np.array(0.0660), np.array(0.0045), np.array(0.0))
    far = np.array([0.084, eyes[1] + 0.078, eyes[2] + 0.010])
    L = a0 + (far - a0) * np.linspace(0, 1, 8)[:, None]
    skin = np.array([lay(around(H, q[None]), 0.0052)[0] for q in L])
    L[:, 0] = np.maximum(L[:, 0], skin[:, 0])
    L[1:-1] = (L[:-2] + 2 * L[1:-1] + L[2:]) / 4
    N = np.cross(sew.along(L), UP)
    N *= np.sign(N[:, :1])
    arm = mt.strip("arm", L, N, 0.0085, 0.0032, frame, bone="head", parts=1)
    return out + [arm, mt.mirrored(arm)]


# ---------------------------------------------------------------- the headset and the straps

def headset(H, S, pal, side=1):
    """Ear cups on the rails, and a microphone on the left one."""
    eyes = S.eyes
    x = c.surface(H, 1)[0]
    q = x[(x[:, 0] > 0.070) & (np.abs(x[:, 2] - eyes[2] + 0.015) < 0.05)]
    ear = np.array([q[:, 0].max(), q[q[:, 0] > q[:, 0].max() - 0.010][:, 1].mean(), eyes[2] - 0.016])
    m = mt.Flat(ear + (-0.006, 0.002, 0), (1, 0.04, -0.05))
    o = sew.rounded(0.059, 0.088, 0.0285, 6)
    o[:, 0] *= 1 - 0.10 * step(0, 0.044, o[:, 1])

    def p_cup(t):
        k = Ink(t, pal, "polymer", pal["cup"], rough=0.58)
        soft = step(-0.0045, -0.0055, t.h)
        k.tint("#232426", soft * 0.96)
        k.r = (k.r * (1 - soft) + 0.72 * soft).astype(np.float32)
        k.cut(t.h + 0.0050, 0.0012, 0.0012, 0.6).cut(t.h - 0.0060, 0.0008, 0.0006, 0.35)
        d = slab(t.u, t.v, 0.034, 0.053, 0.008, (0, 0.000))
        k.up(0.0014 * step(0.0005, -0.0012, d)).cut(d, 0.0011, 0.0006, 0.35)
        k.screw(t.u, t.v, (0, 0.0330), 0.0030).screw(t.u, t.v, (0.0, -0.0335), 0.0030)
        for z in (-0.010, -0.004, 0.002, 0.008):
            k.cut(np.where(np.abs(t.u) < 0.010, t.v - z, 9), 0.0010, 0.0008, 0.5)
        return k.worn(np.abs(t.h - 0.020), 0.12, 0.004).done()
    hard = lambda *q, **how: mt.pad(*q, bone="head", **how)
    cup = hard("ear cup", m, o[::1], [(0.0030, -0.032), (0.0000, -0.024), (0.0015, -0.0055), (0.0, -0.0040), (0.0, 0.0085), (0.0045, 0.0165), (0.0130, 0.0210)], p_cup, grid=0.022, scale=1.1, walls=4)
    dark = lambda t: Ink(t, pal, "polymer", "#2a2b2d").cut(t.v - 0.046, 0.0008, 0.0006).worn(t.e, 0.3, 0.002).done()
    fork = hard("cup arm", m, mt.round_off([(-0.0125, 0.032), (0.0125, 0.032), (0.0085, 0.062), (-0.0085, 0.062)], 0.003, 2), [(0, -0.010), (0, 0.0085), (0.002, 0.0110)], dark)
    out = [cup, fork, mt.mirrored(cup), mt.mirrored(fork)]
    # the boom: from the lower front of the left cup along the cheek to the corner of the mouth
    joint = m(np.array(-0.021), np.array(-0.018), np.array(0.016))
    lip = np.array([0.026, eyes[1] - 0.062, eyes[2] - 0.071])
    way = mt.smooth([joint, joint + (0.004, -0.026, -0.008), (0.098, eyes[1] + 0.000, eyes[2] - 0.050), (0.068, eyes[1] - 0.046, eyes[2] - 0.066), lip], 11)
    v, f = shapes.tube(way, np.r_[0.0034, 0.0030, np.full(9, 0.0021)], 5)
    lab, glue = sew.slit(a.tris(f), 5, len(way), 2)
    out.append(a.Piece("boom", v, a.tris(f), a.hi(v, f), lab, lambda t: Ink(t, pal, "polymer", "#1f2022", rough=0.5).done(), 0.8, glue, bone="head"))
    v, f = sew.lathe([(0.0006, -0.0125), (0.0062, -0.0105), (0.0092, -0.0035), (0.0092, 0.0040), (0.0060, 0.0110), (0.0006, 0.0125)], 9)
    M = sew.frame(mt.unit(way[-1] - way[-2]))

    def foam(t):
        k = Ink(t, pal, "velcro", "#191a1b")
        return k.done()
    out.append(sew.solid("foam", v @ M.T + lip, sew.outward(v, f), foam, 0.9, "head"))
    k = hard("boom joint", m, mt.box(0.016, 0.016, 0.0075, 3, (-0.021, -0.018)), [(0, 0.006), (0, 0.0190), (0.002, 0.0210)], lambda t: Ink(t, pal, "polymer", "#242527").screw(t.u, t.v, (-0.021, -0.018), 0.0035).done())
    return [*out, k], ear


def straps(H, S, lay, pal, mask):
    """The chin strap: two bands on each side that meet under the ear and go under the chin."""
    def rim_el(az):
        return np.degrees(around(H, S.at(np.array([az]), np.array([0.0])))[0, 1])
    deg = np.array
    a_ = np.concatenate([[(64, rim_el(np.radians(64)) + 5)], [(65, -6), (64, -24), (57, -42), (44, -52), (24, -57), (0, -57.5)]])
    b_ = np.concatenate([[(138, rim_el(np.radians(132)) + 4)], [(126, -20), (112, -36), (92, -46), (70, -47.5), (57, -43)]])

    def web(t):
        k = Ink(t, pal, "web", pal["strap"], across=t.s)
        e = (1 - np.abs(t.a)) * 0.0090
        return k.sew(e, t.s, 0.0024, 0.0034, 0.0007, 0.4).worn(e, 0.2, 0.0016).done()

    under = c.bvh(mask.x, mask.F)

    def laid(name, q, n, lift, wide=0.0185, mid=False):
        p = mt.smooth(q, n)
        if mid:
            p = np.concatenate([p, (p * (-1, 1))[:-1][::-1]])
        r = np.radians(p)
        low = 0.0042 * step(-50, -62, p[:, 1])  # over the folds of the mask under the chin
        X = lay(r, lift)
        X = X + (X - S.mid) / np.linalg.norm(X - S.mid, axis=1, keepdims=True) * low[:, None]
        e = 0.02
        N = np.cross(lay(r + (e, 0), lift) - lay(r - (e, 0), lift), lay(r + (0, e), lift) - lay(r - (0, e), lift))
        N *= np.sign((N * (X - S.mid)).sum(1, keepdims=True))
        for _ in range(3):
            N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
            X[1:-1] = (X[:-2] + 2 * X[1:-1] + X[2:]) / 4
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        side = np.cross(N, np.gradient(X, axis=0))
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        up = np.zeros(len(X))  # its whole width lies on the mask, also where that has folds
        for a_ in np.linspace(-0.5, 0.5, 7):
            for i, q in enumerate(X + side * a_ * wide):
                hit = under.ray_cast(Vector(q + N[i] * 0.014), Vector(-N[i]), 0.014)
                if hit[0] is not None:
                    up[i] = max(up[i], (np.array(hit[0]) - q) @ N[i] + 0.0012)
        for _ in range(2):
            up = np.maximum(up, np.convolve(np.pad(up, 1, mode="edge"), (0.25, 0.5, 0.25), "valid"))
        X = X + N * up[:, None]
        return mt.strip(name, X, N, wide, 0.0018, web, bone="head"), X, N / np.linalg.norm(N, axis=1, keepdims=True)
    front, X, N = laid("chin strap", a_, 10, 0.0056, mid=True)
    rear, _, _ = laid("nape strap", b_, 9, 0.0052)
    out = [front, rear, mt.mirrored(rear)]
    i = 5
    flat = mt.Flat(X[i] + N[i] * 0.001, N[i], X[i - 1] - X[i + 1])
    clip = mt.pad("chin buckle", flat, mt.round_off([(-0.0125, -0.015), (0.0125, -0.015), (0.0105, 0.0), (0.0125, 0.015), (-0.0125, 0.015), (-0.0105, 0.0)], 0.003, 2), [(0, -0.002), (0, 0.0048), (0.0018, 0.0066)],
                  lambda t: Ink(t, pal, "polymer", "#2a2b2d").cut(t.v - 0.002, 0.001, 0.0009, 0.5).cut(np.abs(t.u) - 0.0065, 0.0008, 0.0006).worn(t.e, 0.3, 0.002).done(), bone="head")
    return [*out, clip]


def head_pieces(H, pal, style):
    """Everything on the head of a soldier: (mask, hat). "six" has glasses and a headset, "fast" has neither."""
    bx, _, bW = c.surface(H, 1)
    head = Skull(H)
    S, hat = helmet(H, pal, style, head)
    lay, cloth = mask(H, lambda p: sew.nearest(bx, p, bW)[0], pal, 0.0045, S.mask_top, head, bound=style == "fast")
    if style == "six":
        hat += [*glasses(H, lay, pal), *headset(H, S, pal)[0]]
    return cloth, [*hat, *straps(H, S, lay, pal, cloth[0])]
