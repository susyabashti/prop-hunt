"""What the Detective wears on his head: a knitted balaclava with holes for the eyes and the mouth, a checked deerstalker and a bent pipe."""
import numpy as np
from mathutils import Vector
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import human
import sew
import shapes
import shell
import stuff as st
from skinpaint import step

K = 0.110  # metres on the flat drawing per radian
# the openings, in degrees from the middle of an eye (outwards, up) and from the middle of the mouth
EYE = np.array([(-10.0, -3.0), (-8.5, 4.2), (-2.0, 9.0), (6.0, 10.0), (13.0, 7.0), (15.0, 1.5), (12.5, -4.5), (5.0, -8.2), (-3.5, -7.8)])
MOUTH = np.array([(-15.0, -0.5), (-11.0, 5.0), (0.0, 6.6), (11.0, 5.0), (15.0, -0.5), (12.0, -7.0), (0.0, -10.0), (-12.0, -7.0)])
TOP = 58.0  # the knit ends here, under the hat
CHARCOAL, WINE, OAT, BROWN, MOSS, RUST = "#24272b", "#5a1f2b", "#a78c62", "#4b3625", "#5b603b", "#a2492b"


def turn(az):
    """How far down the knit follows the head, in degrees. Below that it goes straight down the neck, 1.9 mm for every degree."""
    return np.interp(np.abs(np.degrees(az)), [0, 40, 75, 105, 140, 180], [-71, -67, -57, -53, -47, -45])


def bottom(az):
    return np.interp(np.abs(np.degrees(az)), [0, 45, 90, 140, 180], [-103, -92, -74, -66, -64])


def places(H):
    """The middles of the eyes and the mouth, as (round, up) in degrees from the middle of the head."""
    o = (H.joint("l-eye") + H.joint("r-eye")) / 2 + (0, 0.095, 0.010)
    up, low = (H.x[np.unique(np.concatenate(human.part(f"helper-{k}-teeth")[0]))][:, 2] for k in ("upper", "lower"))
    e = H.joint("l-eye") + (0, -0.013, 0) - o
    m = np.array([0, -0.140, (up.min() + low.max()) / 2]) - (0, 0, o[2]) + (0, 0, 0)
    m[1] = H.joint("l-eye")[1] - 0.016 - o[1]
    deg = lambda d: np.degrees([np.arctan2(d[0], -d[1]), np.arctan2(d[2], np.hypot(d[0], d[1]))])
    return deg(e), deg(m)


def openings(H, n=(26, 30), wide=1.0):
    e, m = places(H)
    return [np.radians(shell.closed(EYE * (k, 1) * wide + e * (k, 1), n[0])) for k in (1, -1)] + [np.radians(shell.closed(MOUTH * wide + m, n[1]))]


def knit_mesh(H, head, fine):
    """The balaclava, cut from a flat sheet and laid on the head. Returns points, triangles, the openings and the place of every point on the sheet."""
    grid, side, along = (0.0046, 40, 150) if fine else (0.0175, 11, 34)
    holes = openings(H, (60, 72) if fine else (18, 20))
    az = np.linspace(-np.pi, np.pi, along)
    low, top = np.radians(bottom(az)), np.radians(TOP)
    up = np.linspace(low[0], top, side)
    edge = np.concatenate([np.stack([az, low], 1), np.stack([0 * up + np.pi, up], 1)[1:], np.stack([az[::-1], 0 * az + top], 1)[1:], np.stack([0 * up - np.pi, up[::-1]], 1)[1:-1]])
    p = shell.lattice((-np.pi * K, np.pi * K), (np.radians(-104) * K, top * K), grid)
    if not fine:  # the face needs more points than the back of the head
        q = shell.lattice((-1.15 * K, 1.15 * K), (np.radians(-50) * K, np.radians(38) * K), grid * 0.62)
        p = np.concatenate([p[~((np.abs(p[:, 0]) < 1.22 * K) & (np.abs(p[:, 1] - np.radians(-6) * K) < np.radians(47) * K))], q])
        q = shell.lattice((-0.58 * K, 0.58 * K), (np.radians(-68) * K, np.radians(12) * K), grid * 0.40)  # the nose, the mouth and the chin
        p = np.concatenate([p[~((np.abs(p[:, 0]) < 0.62 * K) & (np.abs(p[:, 1] - np.radians(-28) * K) < np.radians(42) * K))], q])
    v, f = shell.cut_out(edge * K, [h * K for h in holes], p, grid * (0.5 if fine else 0.24))
    ae = v / K
    x = head.lay(ae)
    # sew the two sides together at the back
    i = np.arange(len(x))
    l, r = np.nonzero(ae[:, 0] < -np.pi + 1e-6)[0], np.nonzero(ae[:, 0] > np.pi - 1e-6)[0]
    i[r] = l[cKDTree(x[l]).query(x[r])[1]]
    return x, i[f], holes, ae


class Skull:
    """The head with its face and the neck below it, as wool sees them."""

    def __init__(self, H):
        self.o, R = shell.hull(H, 2.0, True)
        self.R = tight(R)
        eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
        x, F, _ = c.surface(H, 1, lambda p, q: eyes[2] - 0.30 < p[2] < eyes[2] - 0.05 and abs(p[0]) < 0.13)
        tree = c.bvh(*c.compact(x, F))
        self.az, self.z = np.radians(np.arange(-180, 181, 6.0)), np.linspace(eyes[2] - 0.20, eyes[2] - 0.070, 27)
        N = np.zeros((len(self.z), len(self.az)))
        for i, z in enumerate(self.z):
            for j, q in enumerate(self.az):  # from the middle of the neck outwards
                h = tree.ray_cast(Vector((0, self.o[1] + 0.024, z)), Vector((np.sin(q), -np.cos(q), 0)), 0.14)[0]
                N[i, j] = np.hypot(h[0], h[1] - self.o[1] - 0.024) if h is not None else 0.075
        N = np.minimum(N, 0.092)
        self.N = RegularGridInterpolator((self.z, self.az), gaussian_filter(N, (1.0, 1.0), mode=("nearest", "wrap")), bounds_error=False, fill_value=None)

    def lay(self, ae, lift=0.0032):
        """Points of the drawing (round, up) on the head."""
        az, el = ae[:, 0], ae[:, 1]
        t = np.radians(turn(az))
        e = np.maximum(el, t)
        p = self.o + shell.ways(az, e) * (self.R(np.stack([e, az], 1)) + lift)[:, None]
        z = p[:, 2] - np.degrees(np.maximum(t - el, 0)) * 0.0019
        r = self.N(np.stack([z, az], 1)) + lift
        q = np.stack([np.sin(az) * r, self.o[1] + 0.024 - np.cos(az) * r, z], 1)
        k = step(0, 7, np.degrees(t - el))[:, None]
        return p * (1 - k) + q * k


def tight(R):
    """The face as wool sees it: hollows partly filled."""
    soft = lambda s: gaussian_filter(R.values, s, mode=("nearest", "wrap"))
    return RegularGridInterpolator(R.grid, np.maximum(soft(0.7), soft(3.0) - 0.0016), bounds_error=False, fill_value=None)


def balaclava(H, weights):
    """Game pieces of the balaclava. weights(points) gives the bones."""
    head = Skull(H)
    o = AT[:] = head.o
    hx, hF, _, _ = knit_mesh(H, head, True)
    x, F, holes, _ = knit_mesh(H, head, False)
    x, F = c.compact(x, F)
    hx, hF = c.compact(hx, hF)
    m = x[F].mean(1) - o
    out = [a.Piece("balaclava", x, F, a.hi(hx, hF), (np.abs(np.arctan2(m[:, 0], -m[:, 1])) > 1.75).astype(int), knit, 1.0, W=weights(x))]
    for i, h in enumerate(holes):  # a rolled, bound edge
        q = h[::1]
        v, f = shapes.tube(head.lay(q, 0.0026), 0.0018, 5, closed=True, up=np.array([0, -1.0, 0.2]))
        T = a.tris(f)
        lab, glue = sew.slit(T, 5, len(q), 2)
        out.append(a.Piece(f"bound edge {i}", v, T, a.hi(v, f), lab, binding, 0.8, glue, W=weights(v)))
    return out


def angles(H, x):
    """Points of the head as angles, the way the openings are drawn."""
    d = x - (H.joint("l-eye") + H.joint("r-eye")) / 2 - (0, 0.095, 0.010)
    return np.stack([np.arctan2(d[:, 0], -d[:, 1]), np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))], 1)


def away(H, x):
    """Metres to the nearest edge of an opening."""
    p = angles(H, x)
    return np.min([np.linalg.norm(p - q, axis=1) for h in openings(H) for q in h], 0) * K


def seen(H, x, more=0.0):
    """Which points of the head show in the openings. more = metres around them that count too."""
    p = angles(H, x)
    ok = np.any([shell.inside(p, h) for h in openings(H)], 0)
    return ok | (away(H, x) < more) if more > 0 else ok


def cover(H, x):
    """The points of the head that nobody sees under the knit and the hat."""
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    d = x - eyes - (0, 0.095, 0.010)
    az, el = np.arctan2(d[:, 0], -d[:, 1]), np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1])))
    under = (np.abs(d[:, 0]) < 0.12) & (x[:, 2] > eyes[2] - np.interp(np.abs(np.degrees(az)), [0, 60, 100, 180], [0.188, 0.142, 0.100, 0.078]))
    return under & ~seen(H, x, 0.0055)  # any more would come through the wool when his face moves


def tuck(H, x):
    """Press the skin behind the edge of the openings in, away from the wool."""
    d = x - (H.joint("l-eye") + H.joint("r-eye")) / 2 - (0, 0.095, 0.010)
    near = step(0.0030, 0.0055, np.where(seen(H, x), 0, away(H, x))) * (np.abs(d[:, 0]) < 0.10) * (d[:, 1] < 0) * (d[:, 2] > -0.155)
    return x - d / np.linalg.norm(d, axis=1, keepdims=True) * 0.0035 * near[:, None]


def calm(H, x=None):
    """How far each point follows the face. The wool holds the skin at the edge of the openings, or skin comes through when he talks."""
    x = H.x if x is None else x
    return 0.25 + 0.75 * step(0.001, 0.010, np.where(seen(H, x), away(H, x), 0))


# ---------------------------------------------------------------- the deerstalker

class Hat:
    """Six panels sewn into a crown, a brim that grows into a bill in front and behind, and two flaps tied together on top."""

    def __init__(self, H):
        self.o, self.R = shell.hull(H)
        self.eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
        self.az = np.linspace(-np.pi, np.pi, 145)
        self.edge = shell.ring(self.o, self.R, self.az, self.eyes[2] + self.height(self.az), 0.0085)
        for _ in range(8):
            q = self.edge[:-1]
            q = (np.roll(q, 1, 0) + 2 * q + np.roll(q, -1, 0)) / 4
            self.edge = np.concatenate([q, q[:1]])
        self.mid = np.array([0, (self.edge[:, 1].min() + self.edge[:, 1].max()) / 2])
        self.top = self.eyes[2] + 0.1375

    def height(self, az):
        return 0.0215 + 0.0285 * np.cos(az) - 0.004 * np.cos(2 * az)

    def base(self, az):
        return np.stack([np.interp(az, self.az, self.edge[:, j]) for j in range(3)], -1)

    def crown(self, az, up, lift=0.0):
        """up = degrees from the edge (0) to the top (90)."""
        az = (np.asarray(az, float) + np.pi) % (2 * np.pi) - np.pi
        b, u = self.base(az), np.radians(np.broadcast_to(up, az.shape))
        puff = 1 + 0.016 * np.abs(np.cos(3 * az)) ** 0.6 * np.sin(2 * u) + 0.030 * np.sin(2 * u) ** 2
        s = np.cos(u) ** 0.78 * puff
        p = np.concatenate([self.mid + (b[..., :2] - self.mid) * s[..., None], (b[..., 2] + (self.top - b[..., 2]) * np.sin(u) ** 1.12)[..., None]], -1)
        d = p - self.o
        r = np.linalg.norm(d, axis=-1)
        need = self.R(np.stack([np.arcsin(np.clip(d[..., 2] / r, -1, 1)), np.arctan2(d[..., 0], -d[..., 1])], -1)) + 0.0075
        return self.o + d * (np.maximum(r, need) + lift)[..., None] / r[..., None]

    def brim(self, az, u, under=False):
        """u = 0 at the crown, 1 at the edge."""
        b = self.base(az)
        out = np.stack([np.sin(az), -np.cos(az), 0 * az], -1)
        front = np.cos(az)
        ahead = np.stack([0 * az, -np.sign(front), 0 * az], -1) * np.abs(front)[..., None] ** 2
        d = out * 0.75 + ahead * 0.55
        d /= np.linalg.norm(d, axis=-1, keepdims=True)
        long = 0.016 + np.where(front > 0, 0.046, 0.038) * np.abs(front) ** 1.35
        drop = np.where(front > 0, 0.36, 0.62) * long * u ** 1.15 + 0.0065 * np.sin(az) ** 2 * u
        p = b + d * (long * u)[..., None]
        p[..., 2] -= drop
        p[..., 2] -= 0.0042 * under
        return p


def hat(H):
    """Game pieces of the hat."""
    h = Hat(H)
    CUT.update(hat=h)
    out = []

    def rows(n, ups, fine):
        az = np.linspace(0, 2 * np.pi, n, endpoint=False)
        x = np.concatenate([h.crown(az, u) for u in ups])
        return x, np.repeat(ups, n).astype(np.float32)
    # crown
    hu = np.linspace(0, 89.0, 34)
    hx, hup = rows(180, hu, True)
    hF = shapes.grid(180, len(hu))
    lu = np.array([0, 12, 26, 40, 54, 67, 79, 89.0])
    x, _ = rows(36, lu, False)
    F = a.tris(shapes.grid(36, len(lu)))
    e = 36 * (len(lu) - 1)
    F = np.concatenate([F, [[e, e + i, e + i + 1] for i in range(1, 35)]])
    F = out_from(x, F, h.o)
    m = x[F].mean(1)
    lab = ((np.degrees(np.arctan2(m[:, 0], -m[:, 1])) + 360) % 360 // 120).astype(int)
    out.append(a.Piece("hat", x, F, a.hi(hx, out_from(hx, hF, h.o), up=hup), lab, tweed_crown, 1.0, bone="head"))
    # brim: top, edge and underside in one strip
    n = 44
    az = np.linspace(-np.pi, np.pi, n, endpoint=False)
    parts = [h.brim(az, np.full(n, u)) for u in (0, 0.5, 1.0)] + [h.brim(az, np.full(n, u), True) for u in (1.0, 0.45, 0.0)]
    inner = h.base(az) + (0, 0, 0.004)
    inner[:, :2] = h.mid + (inner[:, :2] - h.mid) * 0.90
    parts.append(inner)
    x = np.concatenate(parts)
    F = shapes.grid(n, 7)
    if c.normals(x, F)[n + n // 2, 2] < 0:
        F = F[:, ::-1]
    row = np.arange(6).repeat(n)
    T = np.concatenate([np.concatenate([F[row == k][:, [0, 1, 2]], F[row == k][:, [0, 2, 3]]]) for k in range(6)])
    kind = np.repeat([0, 0, 1, 2, 2, 2], 2 * n)
    half = (x[T].mean(1)[:, 1] > h.mid[1]).astype(int)
    out.append(a.Piece("brim", x, T, a.hi(x, F), kind * 2 + half, tweed_brim, 0.95, bone="head"))
    # flaps, folded up over the crown
    aa, bb = np.array([-1, -0.965, -0.6, -0.2, 0.2, 0.6, 0.965, 1.0]), np.array([0, 0.03, 0.22, 0.42, 0.62, 0.80, 0.94, 1.0])
    for s, k in (("l", 1), ("r", -1)):
        P, uu = [], []
        for b in bb:
            w = np.radians(50 * np.sqrt(1 - 0.80 * b ** 3.2))
            az_ = k * np.radians(90) + aa * w
            flat = (np.abs(aa) > 0.99) | (b > 0.99) | (b < 0.01)
            P.append(np.stack([h.crown(np.array([q]), 1.5 + 72 * b, 0.0008 if e_ else 0.0058)[0] for q, e_ in zip(az_, flat)]))
            uu.append(np.full(8, 1.5 + 72 * b))
        x = np.concatenate(P)
        F = out_from(x, shapes.grid(8, 8, closed=False), h.o)
        out.append(a.Piece("flap " + s, x, F, a.hi(x, F, up=np.concatenate(uu).astype(np.float32)), np.zeros(len(a.tris(F)), int), tweed_flap, 1.0, bone="head"))
    # the ribbon: over the crown from flap to flap, and a bow
    top = h.crown(np.array([0.0]), 90.0)[0]
    q = np.linspace(-1, 1, 9)
    P = np.array([h.crown(np.array([np.pi / 2 * (1 if v > 0 else -1)]), 90 - 21 * abs(v), 0.0072)[0] for v in q])
    P[4] = top + (0, 0, 0.0075)
    v, f = sew.strap(P, np.tile([0, 0, 1.0], (9, 1)), 0.013, 0.0012)
    out.append(a.Piece("hat ribbon", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), ribbon, 0.9, bone="head"))
    top = top + (0, 0, 0.0085)
    y = np.array([0, 1.0, 0])
    for i, s in enumerate((1, -1)):
        t = np.linspace(0, 2 * np.pi, 13)
        d = np.array([s * 0.95, -0.22, 0.0])
        P = top + d * (0.0235 * (1 - np.cos(t)))[:, None] + np.array([0, 0, 1.0]) * (0.0115 * np.sin(t) * (1 - 0.15 * s) + 0.0060 * (1 - np.cos(t)) / 2)[:, None]
        w = (0.0035 + 0.0035 * np.sin(t / 2))[:, None] * (y + np.array([0, 0, 0.2 * s]))
        v = np.concatenate([P - w, P + w])
        j = np.arange(12)
        out.append(a.Piece(f"bow {i}", v, np.stack([j, j + 1, j + 14, j + 13], 1), a.hi(v, np.stack([j, j + 1, j + 14, j + 13], 1)), np.zeros(24, int), ribbon, 0.9, bone="head"))
        t = np.linspace(0, 1, 7)
        az_ = np.array([0.42 * s] * 7) + 0.25 * s * t
        P = np.concatenate([h.crown(az_[j:j + 1], 88 - 33 * t[j] - 4 * i, 0.0080 - 0.003 * t[j]) for j in range(7)])
        P[0] = top
        T_ = sew.along(P)
        w = np.cross(T_, P - h.o)
        w = w / np.linalg.norm(w, axis=1, keepdims=True) * np.interp(t, [0, 0.3, 1], [0.0035, 0.0062, 0.0062])[:, None]
        v = np.concatenate([P - w, P + w])
        j = np.arange(6)
        f = np.stack([j, j + 1, j + 8, j + 7], 1)
        out.append(a.Piece(f"bow end {i}", v, out_from(v, f, h.o), a.hi(v, out_from(v, f, h.o)), np.zeros(12, int), ribbon, 0.9, bone="head"))
    v, f = sew.lathe([(0.0006, -0.0065), (0.0050, -0.0050), (0.0066, 0.0), (0.0050, 0.0050), (0.0006, 0.0065)], 8)
    out.append(sew.solid("bow knot", v[:, [0, 2, 1]] * (1.15, 1, 0.9) + top + (0, 0, 0.001), sew.outward(v[:, [0, 2, 1]], f), ribbon, 0.9, "head"))
    return out


def out_from(x, F, o):
    """Faces turned so that they look away from o."""
    F = np.asarray(F)
    m = x[F].mean(1) - o
    n = np.cross(x[F[:, 1]] - x[F[:, 0]], x[F[:, 2]] - x[F[:, 0]])
    return F if (n * m).sum() > 0 else F[:, ::-1]


# ---------------------------------------------------------------- the pipe

def pipe(H):
    """A bent briar pipe in the left corner of his mouth."""
    m = places(H)[1]
    lip = Skull(H).lay(np.radians([[8.5, m[1] - 0.6]]), 0.0)[0]
    P0 = lip + (0, 0.006, 0)
    way = np.array([(0, 0, 0), (0.0065, -0.0155, -0.001), (0.0145, -0.032, -0.0045), (0.0240, -0.048, -0.013), (0.0330, -0.062, -0.026), (0.0395, -0.073, -0.0385)])
    P = P0 + st.smooth(way, 3)
    s = np.linspace(0, 1, len(P))
    r = np.interp(s, [0, 0.05, 0.25, 0.60, 0.63, 0.66, 1], [0.0042, 0.0036, 0.0034, 0.0046, 0.0064, 0.0066, 0.0088])
    v, f = shapes.tube(P, r, 8, up=np.array([0, 0, 1.0]))
    flat = np.interp(np.repeat(s, 8), [0, 0.22, 0.5], [0.52, 0.62, 1.0])  # the mouthpiece is flat
    v[:, 2] = np.repeat(P[:, 2], 8) + (v[:, 2] - np.repeat(P[:, 2], 8)) * flat
    T = a.tris(sew.outward(v, f))
    lab, glue = sew.slit(a.tris(f), 8, len(P), 2)
    out = [a.Piece("pipe stem", v, a.tris(f) if (T == a.tris(f)).all() else a.tris(f)[:, ::-1], a.hi(v, f, s=np.repeat(s, 8).astype(np.float32)), lab, stem, 1.2, glue, bone="head")]
    lean = np.array([0.14, -0.20, 0.97])
    lean /= np.linalg.norm(lean)
    M = sew.frame(lean)
    at = P[-1] + lean * 0.006 + (0.0008, -0.004, 0)
    prof = [(0.0006, -0.0135), (0.0075, -0.0125), (0.0138, -0.0075), (0.0172, 0.002), (0.0180, 0.013), (0.0170, 0.026), (0.0158, 0.0345), (0.0148, 0.0360), (0.0112, 0.0355), (0.0104, 0.0325), (0.0100, 0.0260), (0.0006, 0.0268)]
    prof = np.array(prof) * 0.88
    v, f = sew.lathe(prof, 14)
    o_ = sew.solid("pipe bowl", v @ M.T + at, f, None, 1.3, "head")
    o_.paint = lambda t: bowl(t, ((t.P - at) @ M / 0.88).astype(np.float32))
    return [*out, o_]


# ---------------------------------------------------------------- how it is painted

def around(P):
    d = P - AT
    return np.arctan2(d[:, 0], -d[:, 1]), np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))


def knit(t):
    """Fine ribbed wool: two plain, one sunken."""
    az, el = around(t.P)
    U, V = az * 0.108, el * 0.110
    yarn, row, col = st.knit(U, V, 0.0034, 0.0030)
    rib = np.cos(2 * np.pi * U / 0.0102)
    big, fluff = st.n_(t.P, 18, 201, 3), st.n_(t.P, 1200, 202, 2)
    y = yarn * (0.62 + 0.38 * step(-0.7, 0.1, rib))
    C = st.shade(st.base(t, CHARCOAL), 0.62 + 0.62 * y + 0.10 * fluff + 0.08 * big)
    C = st.mix(C, "#5a5c5c", np.clip(0.10 + 0.10 * big + 0.12 * step(0.004, 0.0, t.hem), 0, 0.4) * (0.4 + 0.6 * y))  # rubbed pale, with pills
    f1, _, rr = st.c_(t.P, 170, 203)
    pill = step(0.16, 0.08, f1) * (rr > 0.86)
    C = st.mix(C, "#6b6d6c", 0.45 * pill)
    seam = np.abs(np.abs(az) - 1.75) * 0.108
    k = step(0.0022, 0.0004, seam)
    return dict(color=st.shade(C, 1 - 0.35 * k), rough=np.full(len(az), 0.95, np.float32), height=0.00085 * y + 0.0004 * pill + 0.00045 * rib - 0.0008 * k)


def binding(t):
    """The edges of the holes, whipped with wine-red wool."""
    az, el = around(t.P)
    s = (az * 0.9 + el * 1.1) * 0.108
    w = np.abs(np.sin(s * np.pi / 0.0024))
    C = st.shade(st.base(t, WINE), 0.62 + 0.50 * w + 0.08 * st.n_(t.P, 900, 211, 2))
    return dict(color=C, rough=np.full(len(az), 0.93, np.float32), height=0.0008 * w)


def tweed(t, U, V):
    """Our own check: broad bands of brown and moss on oat, with a rust thread."""
    P = 0.034
    TW = 0.0032
    tw = np.mod((U + V) / TW, 1)
    clear = step(0.42, 0.27, np.median(np.linalg.norm(np.diff(t.P, axis=0), axis=1)) / TW)  # a small picture can't show every thread
    slub, big = st.n_(t.P, 900, 221, 2), st.n_(t.P, 14, 222, 3)
    ground = st.shade(st.base(t, OAT), 1 + 0.10 * slub + 0.05 * big + 0.10 * clear * np.sin(2 * np.pi * tw))

    def bands(q, warp):
        q = np.mod(q / P, 1)
        broad = step(0.02, 0.0, np.abs(q - 0.30) - 0.155)
        slim = step(0.02, 0.0, np.abs(q - 0.72) - 0.045)
        thread = step(0.016, 0.004, np.abs(q - 0.30) - 0.012)
        on = 0.5 + clear * np.clip((1 if warp else -1) * 1.6 * np.sin(2 * np.pi * tw), -0.5, 0.5)
        return broad * on, slim * on, thread * on
    C = ground
    for q, warp in ((U, True), (V, False)):
        b, s_, th = bands(q, warp)
        C = st.mix(C, BROWN, 0.86 * b)
        C = st.mix(C, MOSS, 0.80 * s_)
        C = st.mix(C, RUST, 0.85 * th)
    f1, _, rr = st.c_(t.P, 260, 223)
    C = st.mix(C, "#dcc9a0", 0.55 * step(0.14, 0.05, f1) * (rr > 0.82))  # flecks
    C = st.mix(C, "#7f6c4e", 0.10 + 0.10 * np.clip(big, -1, 1))
    return C, 0.00016 * clear * np.sin(2 * np.pi * tw) + 0.00008 * slub, np.full(len(U), 0.94, np.float32)


def sewn(t, C, h, d, along, at, thread="#cdb88c"):
    k, g = st.stitch(d, along, at, 0.0036, 0.0009)
    return st.mix(st.shade(C, 1 - 0.18 * g), thread, 0.60 * k), h - 0.0004 * g


def panel(P):
    """Where a point of the crown is on its panel: across, and how far to the nearest seam."""
    h = CUT["hat"]
    q = P[:, :2] - h.mid
    r, az = np.hypot(*q.T), np.degrees(np.arctan2(q[:, 0], -q[:, 1])) + 360
    off = np.mod(az, 60) - 30
    return r * np.sin(np.radians(off)), r * np.abs(np.radians(30 - np.abs(off))), r


def tweed_crown(t):
    up = t.get("up")
    U, seam, r = panel(t.P)
    V = up * 0.00205
    C, h, rough = tweed(t, U, V)
    for at in (0.0030,):
        C, h = sewn(t, C, h, seam, V, at)
    k = step(0.0018, 0.0003, seam)
    C, h = st.shade(C, 1 - 0.40 * k), h - 0.0010 * k
    low = step(0.020, 0.0, np.abs(V - 0.008))  # sweat at the edge
    C = st.shade(C, 1 - 0.14 * low)
    return dict(color=C, rough=rough, height=h)


def tweed_brim(t):
    h_ = CUT["hat"]
    x, y = t.P[:, 0], t.P[:, 1]
    C, h, rough = tweed(t, x, y * 1.15)
    under = t.N[:, 2] < -0.15
    C = st.mix(C, "#4d3b2a", 0.55 * under)
    q = t.P[:, :2] - h_.mid
    e = np.where(np.abs(t.N[:, 2]) > 0.2, t.seam, 0)
    for at in (0.0060, 0.0150, 0.0240):  # rows of stitches keep the bills stiff
        C, h = sewn(t, C, h, e, np.arctan2(q[:, 0], -q[:, 1]) * 0.12, at)
    C = st.mix(C, "#d7c49b", 0.22 * step(0.0025, 0.0, e))
    return dict(color=C, rough=rough, height=h)


def tweed_flap(t):
    up = t.get("up")
    U, _, r = panel(t.P)
    q = t.P[:, :2] - CUT["hat"].mid
    az = np.arctan2(q[:, 0], -q[:, 1])
    C, h, rough = tweed(t, r * np.sin(np.abs(az) - np.pi / 2) + 0.012, up * 0.00205 + 0.006)
    C, h = sewn(t, C, h, t.hem, st.run(t.P), 0.0052)
    C, h = sewn(t, C, h, t.hem, st.run(t.P), 0.0100)
    C = st.shade(C, 1 - 0.22 * step(0.0020, 0.0, t.hem))
    return dict(color=C, rough=rough, height=h)


def ribbon(t):
    w = np.sin(st.run(t.P) * 2 * np.pi / 0.0015)
    C = st.shade(st.base(t, WINE), 1 + 0.14 * w + 0.08 * st.n_(t.P, 60, 231, 3))
    C = st.mix(C, "#a05a5c", 0.35 * step(0.0014, 0.0, t.hem))
    return dict(color=C, rough=np.full(len(w), 0.62, np.float32), height=0.00012 * w)


def stem(t):
    """Black ebonite, a brass ring, then briar."""
    s = t.get("s")
    wood = briar(t)
    brass = st.metal(t, "#b08a48", "#4a3317", 0.26, 1, 0.45)
    C = st.mix(st.base(t, "#17161a"), "#4d4a45", 0.35 * step(0.18, 0.0, s) * (0.6 + 0.4 * st.n_(t.P, 200, 241, 2)))
    ring, bri = (s > 0.615) & (s < 0.665), s >= 0.665
    pick = lambda e, b, w: np.where(bri.reshape(-1, *[1] * (np.ndim(e) - 1)), w, np.where(ring.reshape(-1, *[1] * (np.ndim(e) - 1)), b, e)).astype(np.float32)
    n = np.zeros(len(s), np.float32)
    return dict(color=pick(C, brass["color"], wood["color"]), rough=pick(np.full(len(s), 0.24, np.float32), brass["rough"], wood["rough"]), metal=pick(n, brass["metal"], n), height=n)


def briar(t):
    grain = st.n_(t.P * (1, 1, 0.16), 420, 242, 3)
    eye, _, rr = st.c_(t.P, 260, 243)
    C = st.shade(st.base(t, "#4a2415"), 1 + 0.24 * grain)
    C = st.mix(C, "#2f130a", 0.40 * step(0.16, 0.06, eye) * (rr > 0.6))
    C = st.mix(C, "#7d4525", 0.22 * step(0.2, 1.2, st.n_(t.P, 60, 244, 3)))
    return dict(color=C, rough=np.clip(0.27 + 0.05 * grain, 0.18, 0.5).astype(np.float32), height=0.00004 * grain)


def bowl(t, own):
    r_ = briar(t)
    r, z = np.hypot(own[:, 0], own[:, 1]), own[:, 2]
    hole = (r < 0.0112) & (z > 0.022)
    ash = hole & (z < 0.0285)
    ember = ash & (st.n_(t.P, 420, 245, 2) > 0.35)
    C = st.mix(r_["color"], "#1a100a", 0.75 * step(0.0325, 0.0358, z))  # charred rim
    C = np.where(hole[:, None], st.base(t, "#17120f"), C)
    C = np.where(ash[:, None], st.shade(st.base(t, "#6a625a"), 1 + 0.3 * st.n_(t.P, 700, 246, 2)), C)
    C = np.where(ember[:, None], st.base(t, "#8a2f12"), C).astype(np.float32)
    return dict(color=C, rough=np.where(hole, 0.95, r_["rough"]).astype(np.float32), height=np.where(ash, 0.0004 * st.n_(t.P, 500, 247, 2), 0).astype(np.float32))


AT, CUT = np.zeros(3), {}


def pieces(H, _=None):
    """Everything on his head, for tools/bust.py."""
    x, F, W = c.surface(H, 1)
    return [*balaclava(H, lambda p: W[cKDTree(x).query(p)[1]]), *hat(H), *pipe(H)]
