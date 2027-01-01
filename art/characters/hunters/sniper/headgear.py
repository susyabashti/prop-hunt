"""What the American Sniper wears on his head: a washed cotton cap, back to front, and dark wrap-around glasses.
The cap follows real ones: six panels that stand 16 cm from the button to the edge, a bill of 7 cm, and the strap with its little buckle, which is on his forehead here."""
import numpy as np
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import mounts as mt
import sew
import shapes
import shell
import stuff as st
from headwear import UP, around, eyes_of
from hunters.detective.headgear import Hat, Skull, out_from, panel as _panel
from hunters.sniper.threads import Ink
from ink import slab
from skinpaint import step

PAL = dict(cap="#9a8867", thread="#54452f", pale="#c4b28d", dirt="#9c8766", dark="#1b1c1e", web="#9a8867", nylon="#9a8867")
ARCH, HIGH = 28.0, 34.0  # the opening over the strap: half its width and its height, in degrees on the crown
BILL = 78.0  # half the width of the bill, in degrees round the head
TAPE = 0.0150  # the strap


class Cap(Hat):
    """The crown and the bill. az = 0 is his forehead, so the bill is at 180 degrees."""

    def __init__(self, H):
        super().__init__(H)
        self.top = self.eyes[2] + 0.1360
        self.edge[:, :2] = self.mid + (self.edge[:, :2] - self.mid) * 0.958  # it sits closer than a felt hat

    def height(self, az):
        return 0.0300 + 0.0235 * np.cos(az) + 0.0050 * np.cos(2 * az)

    def arch(self, n):
        """The edge of the opening, from one end of the strap to the other, as (round, up) in degrees."""
        t = np.linspace(0, np.pi, n)
        return np.stack([-ARCH * np.cos(t), HIGH * np.sin(t) ** 0.72], 1)

    @staticmethod
    def flat(az, up):
        """The crown laid flat, seen from above, in metres."""
        r = 0.150 * (1 - np.asarray(up) / 90)
        return np.stack([r * np.sin(az), -r * np.cos(az)], -1)

    def mesh(self, n, m, grid):
        """The crown with its opening: points, triangles, and their (round, up)."""
        q = np.radians(np.linspace(ARCH, 360 - ARCH, n))
        b = self.arch(m)[1:-1]
        ring = np.concatenate([self.flat(q, 0 * q), self.flat(np.radians(b[:, 0]), b[:, 1])])
        v, f = shell.cut_out(ring, [], shell.lattice((-0.15, 0.15), (-0.15, 0.15), grid), grid * 0.5)
        az, up = np.arctan2(v[:, 0], -v[:, 1]), 90 * (1 - np.linalg.norm(v, axis=1) / 0.150)
        up = np.maximum(up, 0)
        x = self.crown(az, up)
        return x, out_from(x, f, self.o), az, up

    def shade(self):
        """The whole crown without its opening, for hair that has to stay under it."""
        az, up = (q.ravel() for q in np.meshgrid(np.radians(np.arange(-180, 180, 3.0)), np.arange(0, 90, 3.0)))
        k = ~((np.abs(np.degrees(az)) < ARCH * np.sqrt(np.clip(1 - (up / HIGH) ** 2.8, 0, 1))) & (up > 7))
        x = self.crown(az, up)
        d = x - self.o
        return x[k], (d / np.linalg.norm(d, axis=1, keepdims=True))[k]

    def bill(self, s, u, under=False):
        """s = -1 to 1 along the edge of the crown, u = 0 at the crown to 1 at the rim."""
        az = np.pi + np.radians(BILL) * np.asarray(s, float)
        b = self.base((az + np.pi) % (2 * np.pi) - np.pi)
        long = 0.0700 * (1 - np.abs(s) ** 3.0) ** 0.62 + 0.0008
        back = long * u * 0.80
        P = b + np.stack([-0.10 * np.sign(s) * 0 * back, back, 0 * back], -1)
        P[..., 0] *= 1 + 0.02 * np.sin(np.pi * u)
        P[..., 2] += 0.0015 - 0.50 * long * u - 3.2 * P[..., 0] ** 2 * np.clip(u, 0, 1) ** 0.8 - 0.0032 * under
        return P


def front_hair(S, eyes, line, cap):
    """Short hair combed back from the forehead, for the opening over the strap."""
    import hair as h
    import skinpaint
    P = S.P
    dens = skinpaint.hair_area(skinpaint.Sheet(S.P, S.N, S.mask), eyes, line) * step(0.070, 0.055, np.abs(P[..., 0])) * (P[..., 1] < eyes[1] + 0.055) * (P[..., 2] > eyes[2] + 0.06)
    u, v = h.scatter(S, dens, 120, 81)
    p, n, *_ = S.at(u, v)
    rng = np.random.default_rng(81)
    d = np.stack([0.3 * np.sign(p[:, 0]) + rng.normal(0, 0.15, len(p)), np.ones(len(p)), 0.3 + 0 * p[:, 0]], 1)
    d -= n * (d * n).sum(1, keepdims=True)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    C, Nm = h.grow(S, u, v, d, 0.026 * rng.uniform(0.7, 1.2, len(p)), 3, 0.10, 0.0, 0.0022, seed=81, jitter=0.06)
    x, m = cap
    k = cKDTree(x).query(C)[1]
    ok = (((C - x[k]) * m[k]).sum(-1) < -0.0035).all(1)
    return C[ok], Nm[ok], (0.0100 * rng.uniform(0.7, 1.2, len(p)))[ok]


def cover(H, x):
    """The points of the head that nobody sees under the cap."""
    h = Cap(H)
    az = np.arctan2(x[:, 0] - h.mid[0], -(x[:, 1] - h.mid[1]))
    edge = np.interp(az, h.az, h.edge[:, 2])
    near = (np.abs(np.degrees(az)) < ARCH + 12) & (x[:, 2] < h.crown(np.zeros(1), HIGH)[0, 2] + 0.014)
    return (x[:, 2] > edge + 0.016) & ~near


def cloth(t):
    """Cotton twill, washed until it went pale at the seams, with a few rusty specks."""
    k = Ink(t, PAL, "twill", PAL["cap"])
    f, _, r = st.c_(t.P, 420, 901)
    k.tint("#8a5f34", 0.35 * step(0.22, 0.08, f) * (r > 0.80))
    k.tint(PAL["pale"], 0.16 * np.clip(st.n_(t.P, 55, 902, 3) + 0.2, 0, 1))
    k.dim(0.07 * np.clip(st.n_(t.P, 22, 903, 3), 0, 1))
    return k


def rows(k, d, s, at, much=0.75):
    """Stitches at these distances from a line, and the cloth puckered by them."""
    for q in at:
        k.sew(d, s, q, 0.0034, 0.0008, much)
        k.up(0.00025 * np.exp(-((d - q) / 0.0018) ** 2) * np.sin(s * 2 * np.pi / 0.0075))
    return k


def p_crown(h):
    eye = np.array([h.crown(np.radians(np.array([q])), 56.0)[0] for q in range(30, 360, 60)])

    def paint(t):
        import hunters.detective.headgear as dh
        k = cloth(t)
        dh.CUT["hat"] = h
        _, seam, r = _panel(t.P)
        v = t.get("up") * 0.00205
        seam = np.where(r > 0.010, seam, 9)
        k.cut(seam, 0.0011, 0.0009, 0.45)
        rows(k, seam, v, (0.0036,))
        k.up(0.0007 * step(0.0052, 0.0030, seam)).tint(PAL["pale"], 0.22 * step(0.0024, 0.0008, np.abs(seam - 0.0016)))
        e = t.hem
        rows(k, e, st.run(t.P), (0.0022, 0.0098))  # the edge is bound
        k.cut(np.abs(e - 0.0108), 0.0010, 0.0007, 0.35).tint(PAL["pale"], 0.28 * step(0.0022, 0.0, e)).dim(0.10 * step(0.011, 0.004, e))
        d = cKDTree(eye).query(t.P)[0].astype(np.float32)
        a_ = np.sin(st.run(t.P) * 2 * np.pi / 0.0011)
        ring = step(0.0044, 0.0038, d) * step(0.0015, 0.0019, d)
        k.tint(PAL["thread"], 0.45 * ring * (0.7 + 0.3 * a_)).up(0.0008 * ring).hole(d - 0.0015, 0.0016, 0.85)
        k.dim(0.25 * step(0.0056, 0.0044, d) * (1 - ring))
        k.up(0.0006 * st.n_(t.P, 38, 904, 2))
        return k.done()
    return paint


def p_bill(h):
    s = np.linspace(-1, 1, 400)
    rim = cKDTree(h.bill(s, np.ones(400)))

    def paint(t):
        k = cloth(t)
        e = rim.query(t.P, workers=4)[0].astype(np.float32)
        rows(k, e, t.P[:, 0] * 1.2, (0.0028, 0.0085, 0.0142, 0.0199, 0.0256, 0.0313), 0.65)
        k.tint(PAL["pale"], 0.35 * step(0.0026, 0.0, e) * (0.6 + 0.5 * st.n_(t.P, 120, 905, 2)))
        low = t.N[:, 2] < -0.1
        return k.dim(0.10 * low).done()
    return paint


def cap(H):
    """Game pieces of the cap."""
    h = Cap(H)
    hx, hF, haz, hup = h.mesh(260, 90, 0.0034)
    x, F, az, up = h.mesh(40, 15, 0.0215)
    hi = a.hi(hx, hF, up=hup.astype(np.float32))
    m = x[F].mean(1)
    lab = ((np.degrees(np.arctan2(m[:, 0], -m[:, 1])) + 360) % 360 // 120).astype(int)
    out = [a.Piece("cap", x, F, hi, lab, p_crown(h), 1.0, bone="head")]
    ex, eF = sew.rim(x, F, c.normals(x, F), 0.0034)
    out.append(a.Piece("cap edge", ex, a.tris(eF), a.hi(ex, eF), np.zeros(2 * len(eF), int), lambda t: cloth(t).tint(PAL["pale"], 0.20).done(), 0.7, bone="head"))
    # the bill: top, rim and underside in one strip
    n = 17
    s = np.sin(np.linspace(-1, 1, n) * np.pi / 2 * 0.96) / np.sin(np.pi / 2 * 0.96)

    def strip(s, us, ud):
        x = np.concatenate([h.bill(s, np.full(len(s), u)) for u in us] + [h.bill(s, np.full(len(s), u), True) for u in ud])
        F = shapes.grid(len(s), len(us) + len(ud), closed=False)
        if c.normals(x, F)[len(s) + len(s) // 2, 2] < 0:
            F = F[:, ::-1]
        return x, F
    x, F = strip(s, (-0.06, 0.5, 1.0), (1.0, 0.5, -0.06))
    hx, hF = strip(np.sin(np.linspace(-1, 1, 121) * np.pi / 2 * 0.96) / np.sin(np.pi / 2 * 0.96), np.linspace(-0.06, 1, 26), np.linspace(1, -0.06, 26))
    row = np.arange(5).repeat(n - 1)
    T = a.tris(F)
    lab = np.tile(np.array([0, 0, 1, 2, 2])[row], 2)
    out.append(a.Piece("bill", x, T, a.hi(hx, hF), lab, p_bill(h), 1.0, bone="head"))
    # the button
    v, f = sew.lathe([(0.0074, -0.0016), (0.0078, 0.0010), (0.0058, 0.0036), (0.0006, 0.0048)], 10)
    top = h.crown(np.zeros(1), 90.0)[0]
    out.append(sew.solid("button", v + top, sew.outward(v, f), lambda t: cloth(t).worn(np.abs(t.P[:, 2] - top[2] - 0.0038), 0.25, 0.002).done(), 1.0, "head"))
    # the strap across his forehead, and its buckle
    q = np.radians(np.linspace(-ARCH - 3, ARCH + 3, 11))
    lo, up_ = h.crown(q, 0.0, 0.0006), h.crown(q, 9.0, 0.0006)
    w = up_ - lo
    lo, up_ = lo, lo + w / np.linalg.norm(w, axis=1, keepdims=True) * TAPE
    P = (lo + up_) / 2
    N = np.cross(sew.along(P), up_ - lo)
    N *= np.sign((N * (P - h.o)).sum(1, keepdims=True))
    N /= np.linalg.norm(N, axis=1, keepdims=True)

    def p_strap(t):
        k = cloth(t)
        e = TAPE / 2 * (1 - np.abs(t.a))
        rows(k, e, t.s, (0.0022,))
        return k.worn(e, 0.35, 0.0022).done()
    out.append(mt.strip("cap strap", P, N, TAPE, 0.0018, p_strap, bone="head"))
    i = 8  # on his left
    f = mt.Flat(P[i] + N[i] * 0.0016, N[i])
    brass = lambda t: Ink(t, PAL, "polymer", "#7d6c4e", rough=0.45).hole(slab(t.u, t.v, 0.0085, 0.0135, 0.001, (-0.0010, 0)), 0.0016, 0.45).worn(t.e, 0.4, 0.0016).done()
    out.append(mt.pad("cap buckle", f, mt.box(0.0140, 0.0195, 0.0025, 2), [(0, -0.002), (0, 0.0016), (0.0010, 0.0026)], brass, bone="head"))
    return out


# ---------------------------------------------------------------- the glasses

RIM = np.array([(0.0, 0.0078), (0.0095, 0.0118), (0.0250, 0.0158), (0.0480, 0.0162), (0.0660, 0.0140), (0.0745, 0.0095), (0.0740, 0.0020), (0.0675, -0.0085), (0.0560, -0.0165), (0.0400, -0.0205), (0.0240, -0.0195), (0.0140, -0.0140), (0.0085, -0.0050), (0.0045, 0.0010), (0.0, 0.0022)])
LENS = np.array([(0.0085, 0.0030), (0.0120, 0.0078), (0.0270, 0.0114), (0.0470, 0.0116), (0.0610, 0.0092), (0.0655, 0.0040), (0.0615, -0.0062), (0.0520, -0.0135), (0.0390, -0.0172), (0.0255, -0.0163), (0.0165, -0.0112), (0.0110, -0.0035)])


def glasses(H):
    """Two dark lenses in one black frame that wraps round the face, and arms as high as a finger is wide."""
    eyes, lay = eyes_of(H), Skull(H).lay
    R = 0.080
    bend = lambda u, v: R - np.sqrt(np.maximum(R * R - np.clip(u, -0.077, 0.077) ** 2, 1e-6)) + 0.12 * -v
    half = RIM
    ring = np.concatenate([half, (half * (-1, 1))[1:-1][::-1]])
    g = np.stack(np.meshgrid(np.radians(np.linspace(-50, 50, 41)), np.radians(np.linspace(-24, 14, 25))), -1).reshape(-1, 2)
    P = np.concatenate([lay(g, 0.0020), c.surface(H, 1)[0]])
    p = P - eyes
    on = shell.inside(p[:, [0, 2]], ring) & (p[:, 1] < 0.05)
    ahead = (p[on, 1] - bend(p[on, 0], p[on, 2])).min()
    m = mt.Front(eyes + (0, ahead - 0.0030, 0), (0, -1, 0), bend)
    pal = PAL

    lens = shell.closed(LENS, 400)
    line = cKDTree(lens)

    def front(t):
        """The lenses lie a little deeper than the frame round them and shine."""
        q = np.stack([np.abs(t.u), t.v], 1)
        d = line.query(q, workers=4)[0].astype(np.float32) * np.where(shell.inside(q, lens), -1, 1)
        k = Ink(t, pal, "polymer", "#17181a", rough=0.38)
        on = step(0.0003, -0.0003, d)
        k.tint("#07080a", on).tint("#15171b", 0.7 * on * step(-0.012, 0.010, t.v))
        k.h = (0 * k.h).astype(np.float32) + (0.0007 * step(-0.0002, 0.0007, d)).astype(np.float32)
        k.r = (k.r * (1 - on) + 0.085 * on).astype(np.float32)
        return k.tint("#55565a", 0.22 * step(0.0012, 0.0, np.abs(d - 0.0007)) + 0.18 * step(0.0016, 0.0, t.e)).done()
    out = [mt.pad("glasses", m, mt.dense(mt.round_off(ring, 0.004, 2), 0.0050), [(0, -0.0034), (0, 0.0014), (0.0013, 0.0027)], front, bone="head", grid=0.016, scale=1.6, fine=0.0014)]
    a0 = m(np.array(0.0715), np.array(0.0060), np.array(-0.0034))
    far = np.array([0.079, eyes[1] + 0.082, eyes[2] + 0.009])
    L = a0 + (far - a0) * np.linspace(0, 1, 9)[:, None]
    skin = np.array([lay(around(H, q[None]), 0.0035)[0] for q in L])
    L[:, 0] = np.minimum(np.maximum(L[:, 0], skin[:, 0]), 0.082)
    L[1:-1] = (L[:-2] + 2 * L[1:-1] + L[2:]) / 4
    N = np.cross(sew.along(L), UP)
    N *= np.sign(N[:, :1])

    def p_arm(t):
        k = Ink(t, pal, "polymer", "#17181a", rough=0.36)
        return k.cut(np.abs(t.s - 0.012), 0.0008, 0.0006, 0.5).tint("#4b4b4a", 0.16 * step(0.75, 1.0, np.abs(t.a))).done()
    arm = mt.strip("arm", L, N, (0.0150, 0.0135, 0.0115, 0.0095, 0.0075, 0.0060), 0.0040, p_arm, bone="head", parts=1)
    # the hinge: it closes the front end of the arm beside the frame
    hinge = mt.pad("hinge", mt.Flat((L[1, 0] - 0.0012, L[0, 1] + 0.0035, L[0, 2] + 0.0006), (0.42, -1, 0), UP), mt.box(0.0125, 0.0172, 0.004, 2), [(0, -0.0060), (0, 0.0004), (0.0016, 0.0018)],
                   lambda t: Ink(t, pal, "polymer", "#17181a", rough=0.36).done(), bone="head", scale=1.2)
    return out + [arm, mt.mirrored(arm), hinge, mt.mirrored(hinge)]


def pieces(H):
    """Everything on his head."""
    return [*cap(H), *glasses(H)]
