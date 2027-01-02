"""Blackbeard: a sea captain of about fifty-five, burnt by sun and salt. The type is known from the engravings of 1724 to 1734; the face is our own."""
import numpy as np

from face import LR, moves
from girth import sized
from skinpaint import step

BODY = dict(tall=1.87, gender=1.0, age=0.80, muscle=0.96, weight=0.70, ideal=0.75, height=0.68, race={"caucasian": 1.0})
# round each part in centimetres, relaxed (girth.py shows them next to people of the real world)
SIZE = {"neck": 45, "shoulders": 57.5, "chest": 119, "waist": 97, "hips": 106, "upper arm": 41, "forearm": 34.5, "wrist": 19.6, "palm": 9.7, "hand": 20,
        "thigh": 64, "knee": 41.5, "calf": 42.5, "ankle": 25.5}
SHAPE = {
    "head/head-rectangular": 0.35, "head/head-oval": 0.10, "head/head-fat": -0.25, "head/head-scale-vert": 0.05,
    "forehead/forehead-trans": -0.10, "forehead/forehead-temple": -0.30,
    "eyebrows/eyebrows-trans-forward": 0.55, "eyebrows/eyebrows-trans-down": 0.40, "eyebrows/eyebrows-angle-down": 0.25,
    "eyes/*-eye-eyefold-angle-down": 0.25, "eyes/*-eye-bag": 0.35, "eyes/*-eye-push1-in": 0.30, "eyes/*-eye-height1": 0.10, "eyes/*-eye-height2": 0.20, "eyes/*-eye-height3": 0.10,
    "nose/nose-hump": 0.55, "nose/nose-scale-vert": 0.25, "nose/nose-scale-horiz": 0.20, "nose/nose-point-down": 0.25, "nose/nose-volume": 0.15,
    "cheek/*-cheek-bones": 0.65, "cheek/*-cheek-inner": -0.50, "cheek/*-cheek-volume": -0.50,
    "chin/chin-width": 0.30, "chin/chin-bones": 0.30, "chin/chin-prominent": 0.15,
    "mouth/mouth-laugh-lines-in": 0.45, "mouth/mouth-scale-horiz": 0.10, "mouth/mouth-upperlip-volume": -0.20,
    "ears/*-ear-scale": 0.10, "neck/neck-scale-horiz": 0.15,
    # a nose that was broken once, and one brow lower than the other
    "asym/asym-nose-1-r": 0.55, "asym/asym-brown-1-l": 0.35, "asym/asym-jaw-1-l": 0.20,
}


# He glares even when he is calm, as in the old engravings: the brows pulled down and together, the upper lids up, the nose wrinkled.
GLARE = {**LR(browDown=0.95, eyeWide=0.80, noseSneer=0.50, eyeSquint=0.10, mouthFrown=0.35), "jawForward": 0.15}
# how much of that is gone when he makes another face: the lids have to close all the way, and nobody laughs with such brows
LESS = dict(blink=LR(eyeWide=0.80), happy=LR(browDown=0.45, noseSneer=0.35, mouthFrown=0.35), laugh=LR(browDown=0.55, noseSneer=0.30, mouthFrown=0.35, eyeWide=0.45), surprised=LR(browDown=0.95, noseSneer=0.50, eyeWide=0.40),
            angry=LR(browDown=0.60, noseSneer=0.25), suspicious=LR(browDown=0.50, eyeWide=0.30))


def person():
    H = sized({k: v for k, v in SHAPE.items() if v}, BODY, SIZE)
    H.x = H.x + moves(H, GLARE)
    return H


SKIN = dict(arms=(0.72, 1.02), base="#a06b4c", like="#b98a6c", age=1.15, red=0.5, sun=1.0, freckles=0.60, stubble=0, lips="#85503f", scar=True, frown=1.0, grime=0.80, soot=0.75, folds="#5e2c20",
            white="#3a2a20", scalp="#33271f",
            scalp_hair=(("#1d1713", 26000, 0.80), ("#57483a", 12000, 0.60), ("#a59a8a", 3500, 0.60)))
EYES = dict(dark="#0d1211", mid="#2c3a38", light="#5d7770", amber=0.22, white="#a39482")
EYE_WET = 0.30
HAIR = dict(dark="#0d0a09", light="#3a2e25", grey="#8d8275", greys=0.13, roots=0.05, waves=0.115, plait=True, paler=((3, 4, 5, 6), "#2a211a", "#7c6a55"))  # the long hair is bleached by the sun, the beard is darker
HAIR_ROUGH = 0.50
END = 0.300  # how far below the eyes the long hair reaches
BRAIDS = (  # where each braid of the beard leaves the chin (sideways), how long it is, and how far to the side it swings: metres
    (-0.040, 0.215, -0.022), (-0.020, 0.262, -0.008), (0.004, 0.285, 0.004), (0.024, 0.250, 0.010), (0.043, 0.205, 0.024))


class Solid:
    """What hair falls on: the body, and the coat once it is made."""

    def __init__(self, H):
        import cloth
        import where
        from scipy.spatial import cKDTree
        x, F, _ = cloth.surface(H, 1)
        X, N = [x], [cloth.normals(x, F)]
        for k in ("coat", "collar", "shirt"):
            d = where.load("blackbeard", k)
            if d is not None:
                X.append(d["x"]), N.append(cloth.normals(d["x"], d["F"]))
        self.X = np.concatenate(X)
        self.N = np.concatenate(N)
        self.part = [(cKDTree(q), q, n) for q, n in zip(X, N)]

    def outside(self, p, gap):
        """Points moved out until they are `gap` from everything, and the way out there."""
        p, out = np.array(p, float), np.zeros_like(p)
        out[:, 1] = -1
        near = np.full(len(p), 9.0)
        for tree, q, n in self.part:
            d, i = tree.query(p, k=4)
            w = 1 / (d + 0.002) ** 2
            w /= w.sum(1, keepdims=True)
            m = np.einsum("nk,nkj->nj", w, n[i])
            m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
            h = ((p - np.einsum("nk,nkj->nj", w, q[i])) * m).sum(1)
            on = d[:, 0] < 0.06
            p = p + m * (np.maximum(gap - h, 0) * on)[:, None]
            better = on & (h < near)
            near[better], out[better] = h[better], m[better]
        return p, out


def falling(solid, root, way, length, lay, lean, wave, seed, seg, metre=0.0065, pull=0.34, end=None, slow=0.035):
    """Locks that leave the skin at `root` in the direction `way` and hang down over whatever is there. lay = how far each stays off it, lean = where a
    lock goes on a flat shoulder, wave = how strong its waves are. Returns centre lines and the way out at each point."""
    rng = np.random.default_rng(seed)
    n = len(root)
    path, d = [root], way / np.linalg.norm(way, axis=1, keepdims=True)
    left = np.ones(n, bool)
    ph, freq = rng.uniform(0, 6.28, (n, 2)), rng.uniform(65, 105, (n, 2))
    far = np.zeros(n)
    nr = [solid.outside(root, np.zeros(n))[1]]
    for i in range(int(length.max() / metre) + 1):
        q = path[-1]
        s = (i + 1) * metre
        k = min(1, s / 0.05)
        d = d * (1 - pull) + np.array([0, 0, -1.0]) * pull
        side = np.cross(d, nr[-1])
        side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-6)
        w = wave * k
        v = d + side * (w * np.sin(ph[:, 0] + s * freq[:, 0]))[:, None] + nr[-1] * (0.6 * w * np.sin(ph[:, 1] + s * freq[:, 1]))[:, None]
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        g, m = solid.outside(q + v * metre, lay * min(1, 0.15 + s / slow))
        flat = np.clip(m[:, 2], 0, 1)[:, None]
        d = d - m * np.minimum((d * m).sum(1, keepdims=True), 0) + lean * flat * 0.5
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        left = left & (s < length)
        if end is not None:
            left &= g[:, 2] > end
        path.append(np.where(left[:, None], g, q))
        nr.append(np.where(left[:, None], m, nr[-1]))
    X, M = np.stack(path, 1), np.stack(nr, 1)
    L = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(X, axis=1), axis=2), 1)], 1)
    C, O = np.zeros((n, seg + 1, 3)), np.zeros((n, seg + 1, 3))
    for i in range(n):
        m = np.r_[True, np.diff(L[i]) > 1e-7]
        t = np.linspace(0, L[i, -1], seg + 1)
        for j in range(3):
            C[i, :, j], O[i, :, j] = np.interp(t, L[i, m], X[i, m, j]), np.interp(t, L[i, m], M[i, m, j])
    return C, O / np.maximum(np.linalg.norm(O, axis=2, keepdims=True), 1e-9), L[:, -1]


def long_hair(H, S, solid, eyes, n=300, seg=6, width=0.0212, seed=3, brim=0.050):
    """Grey-brown hair to below the shoulders, in waves, from under the hat."""
    import hair as h
    import skinpaint
    sheet = skinpaint.Sheet(S.P, S.N, S.mask)
    z = S.P[..., 2] - eyes[2]
    dens = np.maximum(skinpaint.hair_area(sheet, eyes, LINE), 0) * step(brim + 0.014, brim + 0.004, z)
    a = np.abs(np.arctan2(S.P[..., 0], eyes[1] + 0.09 - S.P[..., 1]))
    dens = dens * (0.55 + 0.9 * step(1.9, 1.3, a))  # more of it beside the face, where it is seen
    u, v = h.scatter(S, dens, n, seed)
    rng = np.random.default_rng(seed)
    p, nr, *_ = S.at(u, v)
    a = np.arctan2(p[:, 0], eyes[1] + 0.09 - p[:, 1])
    s = np.sign(a)
    front = step(1.75, 1.35, np.abs(a) + rng.normal(0, 0.12, n))  # this part falls in front of the shoulder
    way = np.stack([0.10 * s, 0.75 - 0.75 * front, np.full(n, -0.80)], 1) + nr * 0.3 + rng.normal(0, 0.10, (n, 3))
    lay = 0.005 + 0.030 * rng.random(n) ** 1.1
    lean = np.stack([0.02 * s, 1.0 - 2.0 * front, np.full(n, -0.3)], 1)
    length = rng.uniform(0.24, 0.40, n)
    end = eyes[2] - END + rng.uniform(-0.03, 0.075, n) + 0.02 * (1 - front)
    C, O, L = falling(solid, p + nr * 0.0005, way, length, lay, lean, rng.uniform(0.25, 0.55, n), seed, seg, end=end, slow=0.14)
    ok = (L > 0.06) & (np.abs(C[:, :, 0]).max(1) < 0.155)  # none goes over the side of a shoulder
    way = np.diff(C, axis=1)
    way /= np.linalg.norm(way, axis=2, keepdims=True) + 1e-9
    ok &= ((way[:, 1:] * way[:, :-1]).sum(2).min(1) > 0.74) & (way[:, 1:, 2].max(1) < -0.30)  # none lies flat on it or bends sharply
    return C[ok], O[ok], (width * rng.uniform(0.65, 1.25, n))[ok]


def long_beard(H, S, solid, eyes, n=205, seg=5, width=0.0175, seed=15):
    """The part of the beard that hangs down on the chest."""
    import hair as h
    import skinpaint
    sheet = skinpaint.Sheet(S.P, S.N, S.mask)
    area = skinpaint.beard_area(sheet, eyes) * step(0.215, 0.120, sheet.w) * step(0.50, 0.57, sheet.u)
    u, v = h.scatter(S, area, n, seed)
    rng = np.random.default_rng(seed)
    p, nr, *_ = S.at(u, v)
    mid = step(0.085, 0.0, np.abs(p[:, 0]))
    way = np.stack([1.1 * p[:, 0] / 0.07, np.full(n, -0.75), np.full(n, -0.65)], 1) + nr * 0.4 + rng.normal(0, 0.10, (n, 3))
    lay = 0.008 + 0.046 * rng.random(n) ** 0.9 * (0.55 + 0.45 * mid)
    lean = np.tile([0, -1.0, -0.2], (n, 1))
    C, O, L = falling(solid, p + nr * 0.0005, way, rng.uniform(0.11, 0.205, n) * (0.66 + 0.34 * mid), lay, lean, rng.uniform(0.22, 0.55, n), seed, seg)
    O = O + (0, -0.8, 0)
    return C, O / np.linalg.norm(O, axis=2, keepdims=True), width * rng.uniform(0.6, 1.2, n)


def braid_lines(H, solid, eyes, seg=40):
    """The middle line of every braid, from the chin down over the chest, and the way out along it."""
    from mathutils import Vector

    import cloth
    x, F, _ = cloth.surface(H, 1)
    tree = cloth.bvh(x, F)
    low = x[(np.abs(x[:, 0]) < 0.02) & (x[:, 1] < eyes[1] + 0.03) & (x[:, 2] > eyes[2] - 0.16) & (x[:, 2] < eyes[2] - 0.09)]
    chin = low[low[:, 1].argmin()]
    out = []
    for i, (at, long, swing) in enumerate(BRAIDS):
        z = chin[2] - 0.006 + 0.35 * abs(at)
        q, n, *_ = tree.ray_cast(Vector((at, -1, z)), Vector((0, 1, 0)))
        root = np.array(q)[None]
        way = np.array([[swing * 8 + at * 3, -0.9, -0.55]])
        C, O, _ = falling(solid, root, way, np.array([long]), np.array([0.046]), np.array([[0, -1.0, 0]]), np.array([0.05]), 40 + i, seg, metre=0.005, pull=0.20)
        C, O = C[0], O[0]
        C[:, 0] += swing * np.linspace(0, 1, seg + 1) ** 1.5
        for _ in range(10):
            C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4
            O[1:-1] = (O[:-2] + 2 * O[1:-1] + O[2:]) / 4
        O = O + (0, -0.6, 0)
        out.append((C, O / np.linalg.norm(O, axis=1, keepdims=True)))
    return out


def braid(C, O, r=0.0080, k=6):
    """A plait along the line C: a flattened tube with a bulge for every lock, and the locks themselves from the hair's picture. Returns points, normals, faces and places on that picture."""
    import hair as h
    T = np.gradient(C, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    A = np.cross(T, O)
    A /= np.linalg.norm(A, axis=1, keepdims=True)
    B = np.cross(A, T)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    one = L[-1] / round(L[-1] / 0.0250)  # length of one pair of locks
    rings = int(round(L[-1] / one)) * 2 + 1
    s = np.linspace(0, L[-1], rings)
    at = lambda Q: np.stack([np.interp(s, L, Q[:, j]) for j in range(3)], 1)
    P, A, B = at(C), at(A), at(B)
    thick = r * np.interp(s / L[-1], [0, 0.12, 0.85, 1], [1.20, 1.05, 0.80, 0.55])
    sway = np.where(np.arange(rings) % 2, 1.0, -1.0) * 0.16 * thick
    th = np.linspace(0, 2 * np.pi, k + 1)
    nrm = A[:, None] * np.cos(th)[None, :, None] + B[:, None] * np.sin(th)[None, :, None]
    V = P[:, None] + A[:, None] * sway[:, None, None] + (A[:, None] * np.cos(th)[None, :, None] + B[:, None] * (0.72 * np.sin(th))[None, :, None]) * thick[:, None, None]
    i = np.arange(rings - 1)[:, None] * (k + 1) + np.arange(k)[None]
    F = np.stack([i, i + 1, i + k + 2, i + k + 1], -1).reshape(-1, 4)
    c = h.SOLID
    u = 0.5 + 0.5 * np.cos(th)  # the same on both sides
    v = np.mod(np.arange(rings), 2 * h.PLAITS + 1) / (2 * h.PLAITS)
    UV = np.stack(np.broadcast_arrays(c[0] + (c[2] - c[0]) * u[None], c[3] + (c[1] - c[3]) * v[:, None]), -1).reshape(-1, 2)
    V, M = V.reshape(-1, 3), nrm.reshape(-1, 3)
    a, b, d = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    if (np.cross(b - a, d - a) * M[F[:, 0]]).sum() < 0:
        F = F[:, ::-1]
    return V, M, F, UV


def sag(eyes, x, names):
    """Bone weights for long hair and a long beard: they go with the head where they grow, and further down they lie on the chest."""
    f = step(eyes[2] - 0.125, eyes[2] - 0.30, np.asarray(x)[:, 2])
    W = np.zeros((len(x), len(names)))
    W[:, names.index("head")] = 1 - 0.80 * f
    W[:, names.index("neck_01")] = 0.25 * f
    W[:, names.index("spine_03")] = 0.55 * f
    return W


def hangs(H, x, names):
    """build.py asks this for hair that reaches below the chin."""
    return sag((H.joint("l-eye") + H.joint("r-eye")) / 2, x, names)


def matches(H, eyes):
    """Slow matches: cords that burn slowly for hours, such as gunners used. He stuck them under his hat, so that his face was in smoke. Two on each side, from under the brim to the end that glows."""
    out = []
    for s, (y, long, far, turn) in ((1, (0.034, 0.120, 0.030, 0.9)), (1, (0.074, 0.090, 0.038, 2.2)), (-1, (0.038, 0.105, 0.032, 1.7)), (-1, (0.078, 0.125, 0.036, 0.2))):
        t = np.linspace(0, 1, 9)
        x = 0.088 + far * np.sin(np.pi * 0.55 * t) + 0.006 * np.sin(7 * t + turn)
        out.append(np.stack([s * x, eyes[1] + y - 0.020 * t + 0.007 * np.sin(6 * t + turn), eyes[2] + 0.052 - long * t + 0.012 * t ** 3], 1))
    return out


LINE = ((0, 0.070), (24, 0.068), (40, 0.060), (52, 0.040), (64, 0.004), (74, -0.030), (86, -0.034), (92, 0.010), (112, 0.006), (117, -0.030), (128, -0.072), (180, -0.090))
SKIN["hairline"] = LINE
BROW = dict(arch=((0.221, 0.022), (0.202, 0.050), (0.192, 0.085), (0.198, 0.114), (0.214, 0.134)), thick=(0.0120, 0.0132, 0.0112, 0.0080, 0.0040))
SKIN["rim"] = ("#120b09", 0.0016, 0.0030, 0.0035)
SKIN["brow"] = ("#1a1310", 0.48, BROW["arch"], BROW["thick"])


def hair(H, P, N, mask, hat=None):
    """Every hair mesh of Blackbeard."""
    import hair as h
    S = h.Head(P, N, mask)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    solid = Solid(H)
    out = [h.ribbons("brows", *h.brows(S, n=130, length=0.0195, width=0.0042, **BROW), h.BROW, seed=1, twist=0.9),
           h.ribbons("beard", *h.beard(S, eyes, n=250, chin=0.085, cheek=0.056, width=0.0150, thick=0.027, wave=0.34), h.DENSE[:3] + h.DENSE[:3] + h.THIN[:2] + h.DENSE[3:4], seed=5, twist=0.35, puff=0.6),
           h.ribbons("chest", *long_beard(H, S, solid, eyes), h.DENSE[:3] + h.DENSE[:3] + h.THIN[:3] + h.DENSE[3:4], seed=6, twist=0.35, taper=0.65, puff=0.6),
           h.ribbons("moustache", *h.moustache(S, n=170, length=0.036, half=0.072, width=0.0060, thick=0.012, droop=1.5), h.DENSE[:2] + h.THIN[:3] + h.THIN[:3], seed=2, twist=0.45),
           h.ribbons("hair", *long_hair(H, S, solid, eyes), h.DENSE[2:7] + h.DENSE[3:7] + h.THIN[3:7], seed=3, twist=0.28, taper=0.55, puff=0.65),
           h.ribbons("lashes", *h.lashes(H, n=14), h.LASH, seed=4, twist=0.1, taper=0.2, puff=0.2)]
    rng = np.random.default_rng(9)
    for i, (C, O) in enumerate(braid_lines(H, solid, eyes)):
        V, M, F, UV = braid(C, O)
        q = h.solid(f"braid{i}", V, M, F, UV)
        q["per"] = len(V)
        out.append(q)
        tip, d = C[-1], C[-1] - C[-4]  # a tuft where the plait ends
        d /= np.linalg.norm(d)
        t = np.linspace(0, 1, 4)[None, :, None]
        way = d + rng.normal(0, 0.16, (5, 3))
        K = tip - d * 0.006 + rng.normal(0, 0.0016, (5, 3))[:, None] + way[:, None] * t * 0.042 * rng.uniform(0.7, 1.1, (5, 1, 1))
        out.append(h.ribbons(f"tuft{i}", K, np.repeat(np.tile(O[-1], (5, 1))[:, None], 4, 1), np.full(5, 0.013), h.DENSE[:7], seed=20 + i, twist=1.2, puff=0.6))
    return out
